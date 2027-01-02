"""The switches of `solver_mend.py` are off unless asked for, and leave v0.7.0 as it was.

Every bed is made up. These tests say nothing about whether a switch mends anything: that is
`reports/runout/SOLVER_MEND.md`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_solver_channels import march

from serac.models.runout import solver
from serac.models.runout.comparison_cases import full_speed, speed_from_rest, time_scale
from serac.models.runout.solver_mend import (
    SWITCHES,
    bed_slopes,
    exact_speed,
    flow_cosine,
    switched,
)

PATCHED = (
    "_bed_cos_theta", "_reconstructed_depths", "_climb_toll", "_slope_part", "_pressure_left_out",
    "_limited_slope", "_fall_gain", "_bare_step", "_hll_flux",
)  # fmt: skip


def run(dx: float = 30.0) -> np.ndarray:
    """10 m of water at 20 m/s over a 20 m drop, up a slope and onto a level floor."""
    x = (np.arange(80) + 0.5) * dx
    bed = np.where(x < 600.0, 20.0, 0.0) + np.clip((x - 1200.0) * 0.1, 0.0, 25.0)
    h = np.where((x > 120.0) & (x < 480.0), 10.0, 0.0)
    rows = np.ones((3, 1))
    result, _, _, _ = march(bed * rows, h * rows, t_end=60.0, dx=dx, hu=h * 20.0 * rows, mu=0.02)
    return np.asarray(result.final_depth)


def functions() -> dict[str, object]:
    kept: dict[str, object] = {name: getattr(solver, name) for name in PATCHED}
    kept["__init__"] = solver.VoellmySolver.__init__
    for name in ("_surface_gradient", "_ground", "_stage", "_friction", "entrainment_depth",
                 "run", "_cfl_limit"):  # fmt: skip
        kept[name] = getattr(solver.VoellmySolver, name)
    kept["_celerity"] = solver.VoellmySolver._celerity
    return kept


def asked(name: str) -> tuple[str, ...]:
    """A switch as it can be asked for by itself: two of them need a word more."""
    if name in ("dry", "growth", "early", "viscosity"):
        number = {"dry": 0.001, "growth": 0.1, "early": 10, "viscosity": 0.5}[name]
        return (f"{name} {number}",)
    return ("surface cosine", name) if name == "side friction" else (name,)


def test_the_default_solver_is_the_same_before_and_after_every_switch() -> None:
    before, kept = run(), functions()
    for name in SWITCHES:
        with switched(*asked(name)):
            run(60.0)
        assert functions() == kept, name
    assert run().tobytes() == before.tobytes()


def test_a_switch_is_put_back_when_a_run_fails() -> None:
    kept = functions()
    with pytest.raises(RuntimeError), switched("no fall gain", "velocity slopes", "dry 0.001"):
        raise RuntimeError
    assert functions() == kept


def test_the_plain_switch_is_the_reference_step_of_the_same_solver() -> None:
    with switched("plain"):
        plain = run()
    assert np.allclose(plain, run(), rtol=1e-9, atol=1e-12)


def test_a_switch_changes_the_run_it_is_on_for() -> None:
    with switched("no fall gain"):
        changed = run()
    assert not np.allclose(changed, run(), atol=1e-3)


def test_an_unknown_switch_is_refused() -> None:
    with pytest.raises(KeyError), switched("fitted constant"):
        pass


# --- the cosines of reports/runout/SIDE_SLOPE_PLAN.md -------------------------------------------


def _valley(sides: float = 1.0, fall: float = 0.05, dx: float = 5.0) -> tuple[Any, ...]:
    """A V along the columns that falls with them, its lowest line between two rows."""
    y, x = np.meshgrid((np.arange(24) - 11.5) * dx, np.arange(30) * dx, indexing="ij")
    bed = sides * np.abs(y) - fall * x
    return bed, np.ones(bed.shape, dtype=bool), bed_slopes(bed, np.ones(bed.shape, dtype=bool), dx)


def test_the_signed_slopes_square_to_the_cosine_of_the_solver() -> None:
    bed, mask, (rows, columns) = _valley()
    own = solver._bed_cos_theta(bed, mask, 5.0)
    assert np.array_equal(1.0 / np.sqrt(1.0 + rows * rows + columns * columns), own)
    assert own[5, 5] == pytest.approx(1.0 / np.sqrt(1.0 + 1.0 + 0.05**2))
    # beside the lowest line one of the two slopes across is level, so the side does not count
    assert own[11, 5] == pytest.approx(1.0 / np.sqrt(1.0 + 0.05**2))


def test_the_surface_cosine_under_a_sheet_and_under_a_level_surface() -> None:
    """The ground's `cos(theta)` under a sheet, the valley's under a surface level across it."""
    bed, mask, along = _valley()
    still = np.zeros_like(bed)
    own = solver._bed_cos_theta(bed, mask, 5.0)
    sheet = np.full(bed.shape, 2.0)
    k = flow_cosine("surface cosine", sheet, still, still, bed, sheet > 0.0, along, 5.0)
    assert np.allclose(k[1:-1, 1:-1], own[1:-1, 1:-1])
    # filled to a surface that is level across and falls with the valley: the sides are gone
    x = np.arange(30) * 5.0
    filled = np.maximum(40.0 - 0.05 * x - bed, 0.0)
    wet = filled > 0.02
    k = flow_cosine("surface cosine", filled, still, still, bed, wet, along, 5.0)
    inside = wet.copy()
    inside[:, [0, -1]] = False
    assert np.allclose(k[inside], 1.0 / np.sqrt(1.0 + 0.05**2))
    # a lake: no cosine at all
    lake = np.maximum(bed.min() + 30.0 - bed, 0.0)
    k = flow_cosine("surface cosine", lake, still, still, bed, lake > 0.02, along, 5.0)
    assert np.allclose(k[lake > 0.02], 1.0)


def test_the_path_cosine_is_the_grounds_along_the_velocity() -> None:
    bed, mask, along = _valley()
    h = np.full(bed.shape, 2.0)
    still, fast = np.zeros_like(bed), np.full(bed.shape, 5.0)
    down_valley = flow_cosine("path cosine", h, fast, still, bed, h > 0.0, along, 5.0)
    assert np.allclose(down_valley[:, 1:-1], 1.0 / np.sqrt(1.0 + 0.05**2))
    at_rest = flow_cosine("path cosine", h, still, still, bed, h > 0.0, along, 5.0)
    assert np.array_equal(at_rest, solver._bed_cos_theta(bed, mask, 5.0))


def test_a_sheet_on_an_open_plane_runs_the_same_with_the_surface_cosine_and_side_friction() -> None:
    """On a plane under an even sheet `k` is the ground's `cos(theta)`, so nothing may change but
    the time step, which the switches take with `k = 1`: the speeds agree to 0.1 %."""
    x = (np.arange(60) + 0.5) * 30.0
    bed = (1800.0 - x) * 0.3 * np.ones((3, 1))
    h = np.full(bed.shape, 3.0)
    runs = []
    for names in (("plain",), ("surface cosine",), ("surface cosine", "side friction")):
        with switched(*names):
            _, u, _, _ = march(bed, h, t_end=5.0, dx=30.0, mu=0.1)
        runs.append(u[1, 25:35])
    assert np.allclose(runs[0], runs[1], rtol=1e-3) and np.allclose(runs[0], runs[2], rtol=1e-3)
    assert runs[0].min() > 5.0


def test_side_friction_needs_a_cosine_and_two_cosines_are_refused() -> None:
    with pytest.raises(ValueError, match="needs"), switched("side friction"):
        pass
    with pytest.raises(ValueError, match="one of"), switched("surface cosine", "path cosine"):
        pass


# --- the slow start: reports/runout/FIRST_STEPS_PLAN.md ------------------------------------------

MENDED = ("exact friction", "centred drive")


@pytest.mark.parametrize("push", [1.3, 1e-9, 0.0, -1e-9, -0.8])
def test_the_exact_speed_is_what_ten_thousand_small_steps_give(push: float) -> None:
    drag, start, dt = 0.02, 9.0, 2.5
    u = start
    for _ in range(10_000):
        half = u + 0.5 * dt / 1e4 * (push - drag * u * u)
        u += dt / 1e4 * (push - drag * half * half)
    found = exact_speed(np.array(start), np.array(push), np.array(drag), dt)
    assert float(found) == pytest.approx(u, rel=1e-7)


def test_the_exact_speed_stops_for_good_and_keeps_the_full_speed() -> None:
    drag = np.array(0.02)
    stops = np.arctan(5.0 * np.sqrt(0.02 / 0.8)) / np.sqrt(0.8 * 0.02)
    just = [float(exact_speed(np.array(5.0), np.array(-0.8), drag, stops + d)) for d in (-0.01, 0)]
    assert 0.0 < just[0] < 0.01
    assert just[1] == pytest.approx(0.0, abs=1e-9)
    for dt in (stops + 1e-6, 20.0, 500.0):
        assert float(exact_speed(np.array(5.0), np.array(-0.8), drag, dt)) == 0.0
    full = np.sqrt(1.3 / 0.02)
    assert float(exact_speed(full, np.array(1.3), drag, 40.0)) == pytest.approx(full, rel=1e-12)
    assert float(exact_speed(np.array(0.0), np.array(0.0), drag, 5.0)) == 0.0


def _sheet(names: tuple[str, ...], dx: float = 60.0) -> tuple[float, float]:
    """Speed after 10 s over the formula, and metres behind it, on the slope of case A2."""
    slope, depth, mu, xi, length = 0.2, 2.0, 0.1, 500.0, 6000.0
    x = (np.arange(round(length / dx)) + 0.5) * dx
    h = np.full((3, x.size), depth)
    middle = x.size // 2
    with switched(*names):
        result, u, _, _ = march(
            (length - x) * slope * np.ones((3, 1)), h, t_end=10.0, dx=dx, mu=mu, xi=xi
        )
    scale = time_scale(slope, depth, mu, xi)
    gone = float((result.final_depth[1, middle:] - depth).sum()) * dx / depth
    far = full_speed(slope, depth, mu, xi) * scale * np.log(np.cosh(10.0 / scale))
    return float(u[1, middle]) / speed_from_rest(10.0, slope, depth, mu, xi) - 1.0, gone - far


def test_the_slow_start_of_gap_218_and_what_the_switches_do_to_it() -> None:
    speed, behind = _sheet(("plain",))
    assert speed == pytest.approx(-0.0685, abs=5e-4)
    assert behind < -8.0
    speed, behind_still = _sheet(("exact friction",))
    assert abs(speed) < 1e-9
    assert behind_still < -5.0, "the fluxes still carry mass with the speed of the step before"
    speed, behind = _sheet(MENDED)
    assert abs(speed) < 1e-9
    assert abs(behind) < 1.0


def test_the_growth_limit_shortens_the_first_steps_and_leaves_the_step_compiled() -> None:
    with switched("growth 0.1"):
        built = march(np.zeros((3, 9)), np.ones((3, 9)), t_end=1.0, dx=30.0)[0]
    assert built.steps > march(np.zeros((3, 9)), np.ones((3, 9)), t_end=1.0, dx=30.0)[0].steps
    assert abs(_sheet(("growth 0.1",))[0]) < 0.5 * abs(_sheet(("plain",))[0])


def test_water_and_slabs_at_rest_stay_so_with_drive_and_friction_switched() -> None:
    x = (np.arange(60) + 0.5) * 60.0
    rows = np.ones((3, 1))
    bed = 8.0 * np.cos(x / 400.0)
    lake = np.maximum(3.0 - bed, 0.0)
    slope = (3600.0 - x) * 0.2
    slab = np.where((x > 900.0) & (x < 2000.0), 5.0, 0.0)
    for names in (("exact friction",), ("centred drive",), MENDED):
        with switched(*names):
            still = march(bed * rows, lake * rows, t_end=600.0, dx=60.0, mu=1e-9, xi=1e12)[0]
            held = march(slope * rows, slab * rows, t_end=600.0, dx=60.0, mu=0.3)[0]
        assert np.abs(still.final_depth[1] - lake).max() < 1e-9, names
        assert np.array_equal(held.final_depth[1, 20:30], slab[20:30]), names


def test_a_cosine_is_refused_beside_drive_or_friction() -> None:
    with pytest.raises(ValueError, match="no cosine"), switched("surface cosine", *MENDED):
        pass


# --- the record and the page of the experiments -------------------------------------------------

_REPO = Path(__file__).resolve().parents[3]
_RECORD = _REPO / "reports" / "runout" / "solver_mend_v0.7.0.json"
_PAGES = (
    _REPO / "reports" / "runout" / "SOLVER_MEND.md",
    _REPO / "reports" / "runout" / "SOLVER_MEND_PLAN.md",
    _REPO / "docs" / "adr" / "ADR-0040-whether-the-solver-can-be-mended.md",
)


def _record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(_RECORD.read_text(encoding="utf-8"))
    return found


def test_the_record_is_simulated_whole_and_names_no_machine() -> None:
    record = _record()
    assert record["provenance"] == "simulated"
    assert record["runs_that_failed"] == 0
    assert record["solver"].endswith("v0.7.0")
    text = _RECORD.read_text(encoding="utf-8")
    assert "/Users/" not in text and "/home/" not in text and "hostname" not in text


def test_both_measured_switches_miss_a_test_that_v0_7_0_meets_so_none_is_a_candidate() -> None:
    """The plan refuses a candidate that makes a met test missed. The record has to show that
    for each switch that was measured, and that nothing was frozen."""
    record = _record()
    tests = record["the solver's tests"]
    assert tests["v070 compiled"]["met_in_v0.7.0_and_missed_here"] == []
    for switch in ("no fall gain", "dry 0.001"):
        assert tests[switch]["met_in_v0.7.0_and_missed_here"], switch
    assert record["beds held back"]["status_of_the_other_setting"].startswith("not a frozen")


def test_the_pages_say_what_they_are_and_never_the_forbidden_word() -> None:
    for page in _PAGES:
        text = page.read_text(encoding="utf-8")
        assert "validated" not in text.lower(), page.name
        assert "No person has reviewed" in text or "no person has reviewed" in text, page.name
    assert "NOT r.avaflow" in _PAGES[0].read_text(encoding="utf-8")
    assert "Proposed" in _PAGES[2].read_text(encoding="utf-8")


# --- the record and the pages of the slow start -------------------------------------------------

_FIRST_STEPS = _REPO / "reports" / "runout" / "first_steps_v0.7.0.json"
_FIRST_STEPS_PAGES = (
    _REPO / "reports" / "runout" / "FIRST_STEPS.md",
    _REPO / "reports" / "runout" / "FIRST_STEPS_PLAN.md",
    _REPO / "docs" / "adr" / "ADR-0047-whether-to-cure-the-slow-start.md",
)


def test_the_record_of_the_slow_start_is_simulated_whole_and_names_no_machine() -> None:
    text = _FIRST_STEPS.read_text(encoding="utf-8")
    record = json.loads(text)
    assert record["provenance"] == "simulated"
    assert record["runs_that_failed"] == 0
    assert record["solver"].endswith("v0.7.0")
    assert "/Users/" not in text and "/home/" not in text and "hostname" not in text


def test_every_mend_of_the_slow_start_that_was_tested_lost_a_test() -> None:
    """The reason for which none is recommended. One that loses nothing would need another look."""
    tests = json.loads(_FIRST_STEPS.read_text(encoding="utf-8"))["the solver's tests"]
    mends = set(tests) - {"v070 compiled", "plain"}
    assert len(mends) == 6
    assert tests["plain"]["met_in_v0.7.0_and_missed_here"] == []
    for name in mends:
        assert tests[name]["met_in_v0.7.0_and_missed_here"], name


def test_the_pages_of_the_slow_start_say_what_they_are() -> None:
    for page in _FIRST_STEPS_PAGES:
        text = page.read_text(encoding="utf-8")
        assert "validated" not in text.lower(), page.name
        assert "No person has reviewed" in text, page.name
    assert "NOT r.avaflow" in _FIRST_STEPS_PAGES[0].read_text(encoding="utf-8")
    assert "Proposed" in _FIRST_STEPS_PAGES[2].read_text(encoding="utf-8")


# -- a rise in the floor: reports/runout/SILL_MEND_PLAN.md ----------------------------------------

AT_A_RISE = ("viscosity 0.5", "no hold", "two stages", "wide slopes", "slopes at rest")


def _lake(names: tuple[str, ...]) -> tuple[float, float]:
    """The greatest speed and change of depth of a lake over uneven ground in ten minutes."""
    x = np.arange(60.0)
    bed = 8.0 * np.cos(x / 3.0) + 5.0 * (x % 7 == 0) + 0.1 * x
    h = np.maximum(3.0 - bed, 0.0) * np.ones((3, 1))
    fastest: list[float] = []
    with switched(*names):
        result, _, _, _ = march(
            bed * np.ones((3, 1)), h, t_end=600.0, dx=30.0, mu=0.02,
            probe=lambda t, dt, depth, u, v: fastest.append(float(np.abs(u).max())),
        )  # fmt: skip
    return max(fastest), float(np.abs(result.final_depth - h).max())


@pytest.mark.parametrize("name", [*AT_A_RISE, "velocity slopes"])
def test_a_lake_stays_at_rest_with_each_switch_for_a_rise(name: str) -> None:
    assert _lake((name,)) == (0.0, 0.0)


def test_a_lake_stays_at_rest_with_the_slopes_together() -> None:
    assert _lake(("velocity slopes", "slopes at rest", "wide slopes", "two stages")) == (0.0, 0.0)


def test_the_whole_viscosity_is_the_plain_step() -> None:
    with switched("plain"):
        plain = run()
    with switched("viscosity 1"):
        whole = run()
    assert np.array_equal(plain, whole)


@pytest.mark.parametrize("name", AT_A_RISE)
def test_each_switch_for_a_rise_keeps_the_volume(name: str) -> None:
    with switched(name):
        end = run()
    assert end.sum() == pytest.approx(3.0 * 360.0 / 30.0 * 10.0, rel=1e-12)
    assert (end >= 0.0).all()


def test_the_order_in_which_the_slopes_are_asked_for_does_not_matter() -> None:
    names = ("velocity slopes", "slopes at rest", "wide slopes")
    with switched(*names):
        one = run()
    with switched(*reversed(names)):
        other = run()
    with switched("slopes at rest", "wide slopes"):
        without = run()
    assert np.array_equal(one, other)
    assert not np.array_equal(one, without), "the velocity's slope was lost on the way"


def test_the_wide_slope_is_van_leers_and_never_more_than_twice_a_difference() -> None:
    a = np.array([[0.0, 1.0, 4.0, 9.0, 9.5, 9.0, 2.0]])
    wet = np.ones_like(a, dtype=bool)
    own = solver._limited_slope(a, wet, 1)
    with switched("wide slopes"):
        wide = solver._limited_slope(a, wet, 1)
    assert own.tolist() == [[0.0, 1.0, 3.0, 0.5, 0.0, -0.5, 0.0]]
    assert wide.tolist() == [[0.0, 2.0, 4.0, 1.0, 0.0, -1.0, 0.0]]


def test_slopes_at_rest_are_zero_only_beside_a_cell_without_water() -> None:
    a = np.array([[0.0, 1.0, 2.0, 3.0, 4.0]])
    moving = np.array([[False, True, False, True, True]])
    assert solver._limited_slope(a, moving, 1).tolist() == [[0.0, 0.0, 0.0, 0.0, 0.0]]
    with switched("slopes at rest"):
        assert solver._limited_slope(a, moving, 1).tolist() == [[0.0, 0.0, 1.0, 1.0, 0.0]]


def test_two_stages_cannot_be_asked_for_beside_drive_or_friction() -> None:
    with pytest.raises(ValueError, match="two stages"), switched("two stages", "centred drive"):
        pass
