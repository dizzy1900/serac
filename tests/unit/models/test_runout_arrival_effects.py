"""Every case the solver misses has a defined effect on arrival, and the measurement can be wrong.

The script is `scripts/runout_arrival_effects.py`. Its beds are made up; none is Langtang.
"""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from tests.unit.models import test_runout_solver_acceptance as acceptance
from tests.unit.models import test_runout_solver_channels as channels
from tests.unit.models import test_runout_solver_pools as pools

from serac.models.runout.params import SOLVER_VERSION


@pytest.fixture(scope="module")
def effects() -> ModuleType:
    """`scripts/` is not a package, so the script is loaded from its file."""
    path = Path(__file__).resolve().parents[3] / "scripts" / "runout_arrival_effects.py"
    spec = importlib.util.spec_from_file_location("runout_arrival_effects_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def committed(effects: ModuleType) -> dict[str, Any]:
    path = effects.REPO / "reports" / "runout" / f"arrival_effects_v{SOLVER_VERSION}.json"
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return found


# -- the list of cases -----------------------------------------------------------------------------


def test_the_cases_are_those_of_the_tests(effects: ModuleType) -> None:
    assert set(effects.missed_cases()) == {*acceptance.UNMET, *channels.UNMET, *pools.UNMET}


def test_the_ids_are_those_pytest_gives(effects: ModuleType) -> None:
    """In a process of its own: a name in `UNMET` that pytest does not use marks nothing."""
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
    found = subprocess.run(
        [*command, *effects.TESTS], cwd=effects.REPO, capture_output=True, text=True, check=True
    )
    ids = {f"{file}::{case}" for case, file in effects.missed_cases().items()}
    assert ids <= set(found.stdout.splitlines())


def test_every_missed_case_has_a_definition(effects: ModuleType) -> None:
    for case in effects.missed_cases():
        this = effects.definition(case)
        assert this.family and this.own_cells, case
        assert (this.pairs is None) == bool(this.why_null), case
        assert this.why_null is None or this.facts, case
        if this.pairs is not None:
            assert (this.control is None) == bool(this.all_of_it), case
            assert this.fault in ("early", "late", "either"), case


@pytest.mark.parametrize(
    "case",
    [
        "test_something_new",
        "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid",
        "test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-15.0]",
        "test_flow_down_higher_drops_arrives_on_time[no such bed-1.0]",
        "test_climbing_an_even_slope_never_adds_energy[0.3]",
        "test_water_crosses_pools_in_a_diagonal_channel_on_time[low-2 m every 250 m]",
        "test_v18_a_slab_below_yield_stays_put_on_a_slope[60.0]",
    ],
)
def test_a_case_without_a_definition_is_an_error(effects: ModuleType, case: str) -> None:
    with pytest.raises(KeyError, match="no definition"):
        effects.definition(case)


def test_the_page_names_every_family(effects: ModuleType) -> None:
    page = (effects.REPO / "reports" / "runout" / "ARRIVAL_EFFECTS.md").read_text(encoding="utf-8")
    families = {effects.definition(case).family for case in effects.missed_cases()}
    assert {f for f in families if f.lower() not in page.lower()} == set()


# -- is an arrival measured rightly? ---------------------------------------------------------------


@pytest.mark.parametrize("dx", [60.0, 30.0, 15.0])
def test_a_known_shift_is_recovered(effects: ModuleType, dx: float) -> None:
    """8 m at Fr = 1 onto dry level ground is exact: `h = (u + 2c - x/t)^2 / 9g`. A station 10%
    further away is reached 10% later, so against the nearer one the effect has to grow by that."""
    due = effects.exact("noise")
    on_time = effects.run_noise(dx, 0.0)["arrival_s"]
    row = effects.Row(
        lambda x: 0.0 * x,
        6600.0,
        ((600.0, 3600.0, 8.0, effects.CRITICAL_SPEED),),
        3600.0 + 2200.0,
        1e-9,
        1e12,
        600.0,
    )
    late = effects.solver_row(row, dx)["arrival_s"]
    further = effects.fan_arrival(3.0 * effects.CRITICAL_SPEED, 2200.0)
    assert late / due - on_time / due == pytest.approx(further / due - 1.0, abs=0.01)


def test_the_reference_scheme_agrees_with_the_exact_front(effects: ModuleType) -> None:
    row = effects.Row(
        lambda x: 0.0 * x,
        6600.0,
        ((600.0, 3600.0, 8.0, effects.CRITICAL_SPEED),),
        5600.0,
        1e-9,
        1e12,
        600.0,
    )
    found = effects.reference_row(row, 15.0)["arrival_s"]
    assert found == pytest.approx(effects.exact("noise"), rel=0.02)


def test_the_reference_scheme_has_walls_at_its_ends(effects: ModuleType) -> None:
    """Without them the water at the end stays there: a lake that fills was 1.3 km deep in its
    first cell and overflowed 40% late. A 30 m dam holds 35,100 m^2, 1,755 s of inflow."""
    found = effects.reference_row(effects.lake_bed(1200.0), 30.0)["arrival_s"]
    assert 1755.0 < found < 2200.0


def test_every_cell_size_reads_the_same_ground(effects: ModuleType) -> None:
    """A front that is a step 1 m deep, moving at 10 m/s, is half way over the slab at the time."""
    for dx in (90.0, 60.0, 30.0, 7.5):
        x = (np.arange(round(3600.0 / dx)) + 0.5) * dx
        watch = effects.Slab(x, dx, 1500.0, 0.5)
        for step in range(1, 400):
            t = 0.5 * step
            watch.see(t, np.clip((10.0 * t - (x - dx / 2.0)) / dx, 0.0, 1.0))
        assert watch.arrival == pytest.approx(153.0, abs=1.0), dx


def test_an_oblique_channel_is_read_along_its_axis(effects: ModuleType) -> None:
    channel, along, _ = effects.straight_channel(36.87, 120.0, 60.0)
    watch = effects.Line(along, channel, 3000.0)
    for t in np.arange(0.5, 400.0, 0.5):
        watch.see(float(t), np.where(along < 10.0 * t, 1.0, 0.0))
    assert watch.arrival == pytest.approx(300.0, abs=0.5)


def test_the_pools_are_those_of_the_test(effects: ModuleType) -> None:
    """The channel, floor and water of `pool_arrival`, so both give its arrival by its own rule."""
    for name in ("2 m, 250 m", "3 m, 400 m"):
        due = pools.pool_arrival(60.0, *pools.BEDS[name])
        assert effects.run_pools(name, 60.0)["also_s"] == pytest.approx(due, rel=1e-9)
    coarse, _ = effects.pool_channel(60.0)
    fine, _ = effects.pool_channel(30.0, 5)
    assert fine.sum() * 30.0**2 == pytest.approx(coarse.sum() * 60.0**2, rel=0.03)


def test_a_finer_drawing_covers_the_same_ground(effects: ModuleType) -> None:
    """One 60 m cell across a diagonal strip, or two of 30 m joined by faces."""
    coarse, _ = effects.diagonal_strip(40, False)
    fine, _ = effects.diagonal_strip(80, True)
    assert fine.sum() * 30.0**2 == pytest.approx(coarse.sum() * 60.0**2, rel=0.02)
    assert (fine[:-1] & fine[1:]).any() and not (coarse[:-1] & coarse[1:]).any()
    for shape in ("3-2", "EED", "EEEED"):
        ground = []
        for dx, finer in ((60.0, False), (30.0, True)):
            channel, along, _ = effects.drawn_channel(shape, dx, finer)
            middle = channel & (along > 1500.0) & (along < 4500.0)
            ground.append(middle.sum() * dx * dx / 3000.0)
        assert ground[1] == pytest.approx(ground[0], rel=0.15), shape


# -- does the arrival carry the fault? -------------------------------------------------------------


def judged(effects: ModuleType, arrival: float, control: float, fault: str) -> dict[str, Any]:
    """A case whose flow is due after 100 s, with a control due then as well."""
    exact = effects.Reference(exact_s=100.0)
    run, without = (effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0))
    this = effects.Definition(
        "made up",
        "",
        lambda dx: [(run, exact)],
        control=lambda dx: [(without, exact)],
        control_is="none of it",
        fault=fault,
    )
    results = {run: {"arrival_s": arrival}, without: {"arrival_s": control}}
    found: dict[str, Any] = effects.at_cells(this, 60.0, results.__getitem__)["fault"]
    return found


@pytest.mark.parametrize(
    ("arrival", "control", "fault", "carried"),
    [
        (120.0, 102.0, "late", True),
        (80.0, 101.0, "early", True),
        (108.0, 109.0, "early", False),  # late, although the fault makes it early
        (110.0, 105.0, "early", False),  # late, and so is what is left
        (110.0, 109.5, "late", False),  # half a point is left
        (92.0, 95.0, "late", False),
        (109.0, 109.0, "either", False),
        (109.0, 101.0, "either", True),
    ],
)
def test_an_arrival_carries_the_fault_only_if_the_fault_can_be_seen_in_it(
    effects: ModuleType, arrival: float, control: float, fault: str, carried: bool
) -> None:
    found = judged(effects, arrival, control, fault)
    assert found["carried"] is carried
    assert found["left"] == pytest.approx((arrival - control) / 100.0)


def test_what_is_left_has_to_be_more_than_the_reference_can_move(effects: ModuleType) -> None:
    run, best, check = (effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0, 15.0))
    results = {run: {"arrival_s": 104.0}, best: {"arrival_s": 100.0}, check: {"arrival_s": 106.0}}
    this = effects.Definition(
        "made up",
        "",
        lambda dx: [(run, effects.Reference(best, (check,)))],
        control=lambda dx: [(best, effects.Reference(best, (best,)))],
        fault="late",
    )
    assert effects.at_cells(this, 60.0, results.__getitem__)["fault"]["carried"] is False


@pytest.mark.parametrize(
    ("solver", "reference", "check", "outcome"),
    [
        (50.0, 40.0, 41.0, "both arrive"),
        (50.0, None, None, "arrives where the reference never does"),
        (None, 40.0, 41.0, "never arrives where the reference does"),
        (None, None, None, "neither arrives"),
        (50.0, 40.0, None, "the reference is not settled"),
        (50.0, 270.0, 65.0, "the reference is not settled"),
    ],
)
def test_an_arrival_where_nothing_arrives_has_no_number(
    effects: ModuleType,
    solver: float | None,
    reference: float | None,
    check: float | None,
    outcome: str,
) -> None:
    run, best, other = (effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0, 15.0))
    results = {
        run: {"arrival_s": solver},
        best: {"arrival_s": reference},
        other: {"arrival_s": check},
    }
    this = effects.Definition(
        "made up", "", passes=lambda share, dx: (run, run, effects.Reference(best, (other,)))
    )
    found = effects.near_the_top(this, 60.0, results.__getitem__)["1.2 of the head"]["as_shipped"]
    assert found["outcome"] == outcome
    assert (found["effect"] is not None) == (outcome == "both arrive")


def test_the_worst_place_of_the_grid_is_beside_the_headline(effects: ModuleType) -> None:
    runs = [effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0)]
    results = dict(zip(runs, ({"arrival_s": 90.0}, {"arrival_s": 70.0}), strict=True))
    exact = effects.Reference(exact_s=100.0)
    found = effects.measured([(run, exact) for run in runs], results.__getitem__, "first")
    assert (found["effect"], found["worst_place"]) == (-0.1, -0.3)


def test_the_controls_differ_from_their_beds_in_one_thing(effects: ModuleType) -> None:
    x = np.arange(0.0, 9000.0, 600.0)
    bed, even = effects.flight_bed("12 m every 600 m"), effects.even_bed("12 m every 600 m")
    assert bed.ground(x) == pytest.approx(even.ground(x))
    assert (bed.blocks, bed.station, bed.mu) == (even.blocks, even.station, even.mu)
    half, high = effects.pass_bed("even 20%"), effects.pass_bed("even 20%", 1.2)
    assert high.ground(np.array([1e5]))[0] == pytest.approx(2.4 * half.ground(np.array([1e5]))[0])
    assert high.station > half.station and half.give_up_s == 1000.0
    # still water in front of a sill is level, whatever the ground under it
    for rise_over in (0.0, 60.0, 240.0):
        _, ground, depth, _ = effects.cells_of(effects.sill_bed(rise_over), 7.5)
        assert (ground + depth)[depth > 0.0] == pytest.approx(16.0)
        assert ground[-1] == 12.0


# -- what is not known stays unknown ---------------------------------------------------------------


def test_a_flow_that_never_arrives_is_null_and_not_zero(effects: ModuleType) -> None:
    run = effects.Run.of("sill", dx=60.0)
    never = {"arrival_s": None, "also_s": None, "ran_to_s": 900.0}
    found = effects.measured([(run, effects.Reference(exact_s=100.0))], lambda _: never, "largest")
    assert found["effect"] is None
    assert "900 s" in found["why_null"]


def test_one_place_that_never_arrives_makes_the_case_null(effects: ModuleType) -> None:
    first, second = (effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0))
    results = {
        first: {"arrival_s": 90.0, "ran_to_s": 90.0},
        second: {"arrival_s": None, "ran_to_s": 900.0},
    }
    exact = effects.Reference(exact_s=100.0)
    found = effects.measured([(first, exact), (second, exact)], results.__getitem__, "largest")
    assert found["effect"] is None


def test_early_is_negative_and_the_largest_is_taken_by_size(effects: ModuleType) -> None:
    runs = [effects.Run.of("sill", dx=dx) for dx in (60.0, 30.0)]
    results = dict(zip(runs, ({"arrival_s": 104.0}, {"arrival_s": 88.0}), strict=True))
    exact = effects.Reference(exact_s=100.0)
    found = effects.measured([(run, exact) for run in runs], results.__getitem__, "largest")
    assert found["effect"] == pytest.approx(-0.12)
    assert effects.sign(found["effect"]) == "early"
    assert effects.sign(None) is None


def test_a_stored_run_of_other_source_is_not_used(
    effects: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """So a new solver is measured again. The reference does not depend on it and is kept."""
    solver, reference = (
        effects.Run.of("sill", dx=60.0),
        effects.Run.of("reference", bed="step", args=[], dx=60.0),
    )
    for run in (solver, reference):
        record = {"source": effects.source_of(run), "result": {"arrival_s": 1.0}}
        (tmp_path / f"{run.key}.json").write_text(json.dumps(record), encoding="utf-8")
        assert effects.stored(tmp_path, run) == {"arrival_s": 1.0}
    monkeypatch.setattr(effects, "solver_source_sha256", lambda: "another solver")
    assert effects.stored(tmp_path, solver) is None
    assert effects.stored(tmp_path, reference) == {"arrival_s": 1.0}


# -- the committed measurement ---------------------------------------------------------------------


def test_the_committed_file_has_every_missed_case(
    effects: ModuleType, committed: dict[str, Any]
) -> None:
    assert committed["solver_version"] == SOLVER_VERSION
    assert set(committed["cases"]) == set(effects.missed_cases())
    for name, row in committed["cases"].items():
        for field in ("effect_60m", "effect_30m"):
            value = row[field]
            if value is None:
                at = row.get("at", {}).get(field.removeprefix("effect_").replace("m", " m"), {})
                assert row.get("why_null") or at.get("why_null"), name
            else:
                assert math.isfinite(value), name


def test_l2_gets_a_number_only_where_the_arrival_carries_the_fault(
    committed: dict[str, Any],
) -> None:
    for size in ("60m", "30m"):
        carried = 0
        for name, row in committed["cases"].items():
            value = row[f"for_l2_{size}"]
            if row[f"arrival_carries_the_fault_{size}"]:
                assert value == row[f"effect_{size}"] is not None, name
                carried += 1
            else:
                assert value is None and (row.get("why_null") or row[f"why_not_for_l2_{size}"])
        counts = committed["summary"][size.replace("m", " m")]
        assert counts["arrival_carries_the_fault"] == carried
        assert carried + counts["fault_not_isolated"] + counts["null"] == len(committed["cases"])


def test_creep_is_not_called_met_where_the_two_readings_differ(committed: dict[str, Any]) -> None:
    creep = committed["criteria"]["creep_cells_in_six_hours"]
    for size, bodies in creep["from"].items():
        cells = [row["cells"] for row in (*bodies["held"], *bodies["edge_too_steep"])]
        differ = min(cells) < 1.0 <= max(cells)
        assert (creep["value"][size] is None) == differ == (size in creep["why_null"])
    assert creep["value"]["30 m"] is None


def test_no_reference_is_given_as_certain_where_the_answer_is_not_unique(
    committed: dict[str, Any],
) -> None:
    for name, row in committed["cases"].items():
        if row["family"] == "sills":
            assert row["at"]["60 m"]["reference_uncertainty"] is None, name
            assert "smooth bed" in row["at"]["60 m"]["reference_is"], name


def test_the_committed_file_holds_what_its_solver_gives(
    effects: ModuleType, committed: dict[str, Any]
) -> None:
    """One quick case again, so that the file cannot be left behind by the solver unnoticed."""
    row = committed["cases"]["test_v13_discharge_over_a_sill[20.0]"]
    again = effects.run_sill(60.0)["arrival_s"] / effects.exact("sill") - 1.0
    assert again == pytest.approx(row["effect_60m"], abs=2e-3)


def test_the_table_of_the_page_is_that_of_the_file(
    effects: ModuleType, committed: dict[str, Any]
) -> None:
    page = (effects.REPO / "reports" / "runout" / "ARRIVAL_EFFECTS.md").read_text(encoding="utf-8")
    assert effects.table(committed) in page
