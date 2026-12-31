"""The grids of the planned comparison with r.avaflow, and the numbers of its plan.

No solver runs here."""

from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

from serac.models.runout.comparison_cases import (
    CASES,
    FLIGHTS,
    FULL_SPEED,
    PLACES,
    PROBES,
    Run,
    all_runs,
    build,
    from_grass_ascii,
    speed_from_rest,
    time_scale,
    to_grass_ascii,
)
from serac.models.runout.comparison_reader import (
    ARRIVAL_LIMIT,
    FRONT_TRUTH_S,
    Zeta,
    dam_break_error,
    drop_margin,
    probe_speed,
)
from serac.models.runout.params import GRAVITY
from serac.models.runout.solver import ritter_solution, terminal_velocity

REPO = Path(__file__).resolve().parents[3]
for folder in (REPO, REPO / "scripts", REPO / "tests" / "unit" / "models"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as effects  # noqa: E402
import runout_comparison_grids as maker  # noqa: E402
import test_runout_solver_acceptance as acceptance  # noqa: E402

PLAN = (REPO / "reports" / "ravaflow_comparison" / "PREREGISTRATION.md").read_text(encoding="utf-8")
MINUS = "\N{MINUS SIGN}"
SCORED_RUNS = [run for run in all_runs() if run.case.family != "P"]


def inside(a: np.ndarray) -> np.ndarray:
    return a[2:-2, 2:-2]


# -- the list of runs ------------------------------------------------------------------------------


def test_the_runs_are_those_of_the_plan() -> None:
    names = [run.name for run in all_runs()]
    assert len(set(names)) == len(names)
    assert len(SCORED_RUNS) == 86 and "86 runs" in PLAN
    assert len(CASES) == 15 and "15 cases at 30 m" in PLAN
    assert all(30 in case.cells_m for case in CASES.values())
    assert len(PROBES) == 4


def test_the_work_is_what_the_plan_says() -> None:
    cells = {run.name: build(run).bed.size for run in SCORED_RUNS}
    assert 90_000 < max(cells.values()) < 100_000
    steps = sum(cells[run.name] * run.end_s / (0.4 * run.dx) for run in SCORED_RUNS)
    assert 15.0 * steps < 3.8e9 < 40.0 * steps


# -- the grids -------------------------------------------------------------------------------------


def test_every_grid_is_the_one_whose_checksum_is_committed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert maker.main(["check"]) == 0, capsys.readouterr().out


def test_the_maker_writes_what_it_lists_and_sees_a_change(tmp_path: Path) -> None:
    names = ["--only", "F-60m", "A2-60m"]
    assert maker.main(["write", *names], home=tmp_path) == 1  # nothing is listed there
    (tmp_path / "grids.sha256").write_text((maker.HOME / "grids.sha256").read_text())
    assert maker.main(["write", *names], home=tmp_path) == 0
    made = sorted(p.relative_to(tmp_path / "grids") for p in tmp_path.rglob("*.asc"))
    assert len(made) == 8
    depth, dx = from_grass_ascii((tmp_path / "grids" / "F-60m" / "depth.asc").read_bytes())
    assert dx == 60.0
    assert np.array_equal(depth, build(Run(CASES["F"], 60, "")).depth)
    (tmp_path / "grids.sha256").write_text("0  F-60m/bed.asc\n")
    with mock.patch.object(maker, "all_runs", lambda: [Run(CASES["F"], 60, "")]):
        assert maker.main(["write"], home=tmp_path) == 1  # a wrong list is seen and stays
        assert (tmp_path / "grids.sha256").read_text().startswith("0 ")
        assert maker.main(["write", "--new-list"], home=tmp_path) == 0
    (tmp_path / "grids.sha256").write_text("0  F-60m/bed.asc\n")
    assert maker.main(["check", "--only", "F-60m"], home=tmp_path) == 1


def test_git_ignores_the_grids() -> None:
    assert "reports/ravaflow_comparison/grids/" in (REPO / ".gitignore").read_text().splitlines()


@pytest.mark.parametrize("run", all_runs(), ids=lambda run: run.name)
def test_every_bed_is_closed_and_every_start_is_as_described(run: Run) -> None:
    grids = build(run)
    rim = np.ones(grids.bed.shape, dtype=bool)
    rim[2:-2, 2:-2] = False
    assert (grids.bed[rim] == inside(grids.bed).max() + 100.0).all()
    assert not grids.depth[rim].any() and not grids.channel[rim].any()
    assert np.isnan(grids.along[rim]).all() and np.isfinite(inside(grids.along)).all()
    wet = grids.depth > 0.0
    assert wet.any() and not (wet & ~grids.channel).any()
    speed = np.hypot(grids.speed_x, grids.speed_y)
    assert not speed[~wet].any()
    expected = {"B": FULL_SPEED, "C": FULL_SPEED}.get(run.case.family, 0.0)
    expected = 10.0 if run.case.name == "P4" else expected
    assert speed[wet] == pytest.approx(expected)


def test_north_is_the_first_row_of_a_file_and_positive_y() -> None:
    grid = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, -1e-9]])
    text = to_grass_ascii(grid, 30.0)
    assert text.decode().splitlines() == [
        "north: 60",
        "south: 0",
        "east: 90",
        "west: 0",
        "rows: 2",
        "cols: 3",
        "4.000000 5.000000 0.000000",
        "1.000000 2.000000 3.000000",
    ]
    back, dx = from_grass_ascii(text)
    assert dx == 30.0 and np.allclose(back, grid, atol=1e-6)
    assert np.isnan(from_grass_ascii(text.replace(b"4.000000", b"*"))[0][1, 0])
    with pytest.raises(ValueError, match="header"):
        from_grass_ascii(text.replace(b"rows: 2", b"rows: 3"))
    north = build(Run(PROBES["P4"], 60, "north"))
    assert north.speed_y.max() == 10.0 and not north.speed_x.any()


@pytest.mark.parametrize("name", ["B1", "B2", "B3", "C1", "C2", "C3", "C4"])
@pytest.mark.parametrize("dx", [60, 30, 15])
def test_channels_are_those_of_the_arrival_study(name: str, dx: int) -> None:
    case = CASES[name]
    channel, along, _ = effects.straight_channel(case.angle_deg, case.width_m, float(dx))
    grids = build(Run(case, dx, "S"))
    assert np.array_equal(inside(grids.channel), channel)
    assert np.allclose(inside(grids.along), along)
    bed = (6000.0 - along) * 0.03 + np.where(channel, 0.0, 30.0)
    assert np.allclose(inside(grids.bed), bed)
    assert np.array_equal(inside(grids.depth), np.where(channel, 8.0, 0.0))
    front = build(Run(case, dx, "R"))
    assert np.array_equal(front.bed, grids.bed)
    assert np.array_equal(inside(front.depth) > 0.0, channel & (along < 1800.0))


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("name", ["D1", "D2", "D3"])
def test_drops_are_those_of_the_tests(name: str, place: str) -> None:
    """The bed that the test hands to the solver, caught before the solver sees it."""
    caught: list[np.ndarray] = []

    class CaughtError(Exception):
        pass

    def catch(bed: np.ndarray, *_: object, **__: object) -> None:
        caught.append(bed)
        raise CaughtError

    flight = FLIGHTS[name]
    with mock.patch.object(acceptance, "run", catch), pytest.raises(CaughtError):
        acceptance.flight_of_flats(
            30.0,
            flight.drop_m,
            flight.every_m,
            flight.over_m,
            flight.station_m,
            0.004,
            1.0,
            offset=flight.begins_m + int(place) * 7.5,
        )
    grids = build(Run(CASES[name], 30, place))
    row = inside(grids.bed)[inside(grids.channel).any(axis=1)]
    assert row.shape[0] == 8 and np.allclose(row, caught[0][1])
    assert inside(grids.bed).shape[0] == 14


@pytest.mark.parametrize("name", ["D1", "D2", "D3"])
def test_moving_the_grid_moves_neither_water_nor_ground(name: str) -> None:
    flight = FLIGHTS[name]
    length = flight.release_m[1] - flight.release_m[0]
    for dx in CASES[name].cells_m:
        for place in PLACES:
            grids = build(Run(CASES[name], dx, place))
            assert grids.depth.sum() * dx**2 == pytest.approx(flight.depth_m * length * 240.0)
            wet = grids.depth > 0.0
            middle = float((grids.along * grids.depth)[wet].sum() / grids.depth.sum())
            assert middle == pytest.approx(sum(flight.release_m) / 2.0)


@pytest.mark.parametrize("dx", [60, 30, 15])
def test_the_four_places_of_the_grid_are_four_different_beds(dx: int) -> None:
    """Places 0, 15, 30 and 45 m, as first planned, are only two beds at 30 m cells."""
    beds = [inside(build(Run(CASES["D1"], dx, place)).bed)[5] for place in PLACES]
    for a, b in itertools.permutations(beds, 2):
        assert not np.allclose(a, b) and not np.allclose(a[:-1], b[1:])


def test_the_truths_of_the_drops_are_the_stored_ones() -> None:
    """At the station, and with the grid where, the stored reference was computed."""
    stored = json.loads((REPO / "reports/runout/arrival_effects_v0.6.0.json").read_text())["cases"]
    keys = {
        "D1": "4 m every 240 m",
        "D2": "12 m every 600 m",
        "D3": "60 m every 600 m",
    }
    for name, bed in keys.items():
        (case,) = [v for k, v in stored.items() if f"[{bed}-" in k]
        at, flight = case["at"]["60 m"], FLIGHTS[name]
        assert at["reference_s"] == flight.truth_s and str(flight.truth_s) in PLAN.replace(",", "")
        assert round(at["reference_uncertainty"], 3) == flight.truth_within
        assert at["grid_moved_by_m"] == flight.begins_m
        row = effects.flight_bed(bed, flight.begins_m)
        assert row.station == flight.station_m
        assert row.blocks == ((*flight.release_m, flight.depth_m, 0.0),)
        at_points = (np.arange(4000) + 0.5) * 1.875
        assert np.allclose(row.ground(at_points), flight.ground(at_points))
        assert f"{flight.station_m:,.0f} m" in PLAN


def test_the_v_valley_is_that_of_the_study_of_slanting_channels() -> None:
    """`frame` and `valley` of `scripts/runout_oblique_channels.py`, pull request 40."""
    dx, half = 30.0, 420.0
    c, s = math.cos(math.radians(20.0)), math.sin(math.radians(20.0))
    nx = int((6000.0 * c + 2 * half * s) / dx) + 2
    ny = int((6000.0 * s + 2 * half * c) / dx) + 2
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx - half * s, (np.arange(ny) + 0.5) * dx - half * c)
    along, across = x * c + y * s, y * c - x * s
    side = 0.3 * np.abs(across)
    pool = np.where((along > 200) & (along < 1200), np.maximum(24.0 - side, 0.0), 0.0)
    grids = build(Run(CASES["G"], 30, "20"))
    assert np.allclose(inside(grids.bed), (6000.0 - along) * 0.05 + side)
    assert np.allclose(inside(grids.depth), pool)


def test_the_winding_valley_follows_its_axis() -> None:
    grids = build(Run(CASES["H"], 15, ""))
    x = inside(grids.along)[0]
    lowest = (inside(grids.bed).argmin(axis=0) + 0.5) * 15.0 - 900.0
    assert np.abs(lowest - 300.0 * np.sin(2.0 * np.pi * x / 2400.0)).max() <= 15.0
    assert inside(grids.bed).shape == (120, 400)
    assert 23.0 < grids.depth.max() <= 24.0


# -- the numbers of the plan -----------------------------------------------------------------------


def test_exact_speeds_and_times() -> None:
    a1, a2 = CASES["A1"], CASES["A2"]
    for case, speed, scale in ((a1, "14.139", "57.70"), (a2, "9.902", "10.30")):
        assert case.xi is not None
        law = (case.slope, case.depth_m, case.mu, case.xi)
        found = terminal_velocity(case.depth_m, math.atan(case.slope), case.mu, case.xi)
        assert f"{found:.3f}" == speed and f"{time_scale(*law):.2f}" == scale
        assert f"exact: {speed} tanh(t / {scale}) m/s" in PLAN
        assert speed_from_rest(1e5, *law) == pytest.approx(found)
    assert f"{FULL_SPEED:.3f}" == "14.139"


def test_exact_speeds_of_the_probes() -> None:
    assert f"{probe_speed('P3', 0.0, Zeta.XI):.2f}" == "15.61"
    assert f"{probe_speed('P1', 500.0, Zeta.XI):.2f}" == "12.62"
    assert f"{probe_speed('P1', 500.0, Zeta.XI_OVER_G):.0f}" == "38"
    assert f"{probe_speed('P2', 500.0, Zeta.XI):.2f}" == "8.92"
    assert f"{probe_speed('P2', 500.0, Zeta.XI_OVER_G):.0f}" == "25"
    for text in ("15.61 m/s", "12.62 m/s", "about 38 m/s", "8.92 m/s, or about 25"):
        assert text in PLAN
    # entering xi / g under the second reading is the same physics as xi under the first
    assert probe_speed("P1", 500.0 / GRAVITY, Zeta.XI_OVER_G) == pytest.approx(
        probe_speed("P1", 500.0, Zeta.XI)
    )


def test_translations() -> None:
    assert f"{math.degrees(math.atan(0.005)):.4f}" == "0.2865"
    assert f"{math.degrees(math.atan(0.1)):.4f}" == "5.7106"
    assert f"{math.sqrt(GRAVITY):.2f}" == "3.13"
    for text in ("0.2865°", "5.7106°", "3.13"):
        assert text in PLAN
    # what the slope can hide, as sqrt(cos) times cos, in per cent
    for slope, percent in ((0.03, 0.1), (0.1, 0.7), (0.2, 3.0)):
        cos = math.cos(math.atan(slope))
        assert 100.0 * (1.0 - cos**1.5) == pytest.approx(percent, abs=0.11)


def test_limits_of_the_drops_and_the_length_of_the_fan() -> None:
    right = [f"{100 * (ARRIVAL_LIMIT - drop_margin(n)):.1f}" for n in ("D1", "D2")]
    assert right == ["9.3", "9.2"]
    assert f"{100 * (ARRIVAL_LIMIT + drop_margin('D3')):.1f}" == "11.4"
    assert "limits 9.3, 9.2, 11.4 %" in PLAN
    wave = math.sqrt(GRAVITY * 10.0) * 72.0
    assert f"{wave:.0f}" == "713" and "713 m" in PLAN
    assert round(3.0 * wave / 15.0) == 143 and "143 cells long" in PLAN


def test_wrong_translations_that_would_be_caught_and_errors_that_would_not() -> None:
    def off(name: str, t: float, **changed: float) -> float:
        case = CASES[name]
        law = {"mu": case.mu, "xi": case.xi} | changed
        found = speed_from_rest(t, case.slope, case.depth_m, law["mu"], law["xi"])  # type: ignore[arg-type]
        return found / speed_from_rest(t, case.slope, case.depth_m, case.mu, case.xi) - 1.0

    degrees = [off("A1", t, mu=math.tan(math.radians(0.005))) for t in (150.0, 58.0)]
    assert [round(100 * d) for d in degrees] == [10, 15]
    assert min(off("A2", t, mu=0.0) for t in (10.0, 40.0)) == pytest.approx(0.41, abs=0.006)
    assert max(off(n, t, xi=CASES[n].xi * 1.1) for n in ("A1", "A2") for t in (150.0,)) < 0.05  # type: ignore[operator]
    assert max(abs(off("A2", t, mu=0.106)) for t in (10.0, 40.0)) < 0.05


@pytest.mark.parametrize(("wrong", "percent"), [(1.1, 3.0), (1.2, 5.4)])
def test_what_wrong_gravity_does_to_the_dam_break(wrong: float, percent: float) -> None:
    grids = build(Run(CASES["F"], 15, ""))
    depth = np.zeros_like(grids.depth)
    x = grids.along[grids.channel] - 3000.0
    depth[grids.channel] = ritter_solution(x, 72.0, 10.0, g=GRAVITY * wrong)[0]
    assert 100 * dam_break_error(grids, depth, 72.0) == pytest.approx(percent, abs=0.4)


def test_neither_end_is_felt_where_and_when_speeds_are_read() -> None:
    for case in (CASES["A1"], CASES["A2"], *PROBES.values()):
        if case.name == "P4":
            continue
        speed = case.slope and speed_from_rest(
            case.ends_s[0], case.slope, case.depth_m, case.mu, case.xi
        )
        t = np.linspace(0.0, case.ends_s[0], 2001)
        u = [speed_from_rest(float(s), case.slope, case.depth_m, case.mu, case.xi) for s in t]
        gone = float(np.trapezoid(u, t)) + math.sqrt(GRAVITY * case.depth_m) * case.ends_s[0]
        assert speed > 0.0 and gone < case.read_at_m - 90.0
    assert (FULL_SPEED + math.sqrt(GRAVITY * 8.0)) * 150.0 < 4500.0 - 90.0
    # the surge that the lower wall sends back up a level channel, which is faster than up a slope
    low, high = 8.0, 100.0
    while high - low > 1e-9:
        h = (low + high) / 2.0
        back = 8.0 * FULL_SPEED / (h - 8.0) if h > 8.0 else math.inf
        push = GRAVITY * (h**2 - 64.0) / 2.0 - 8.0 * FULL_SPEED * (FULL_SPEED + back)
        low, high = (h, high) if push < 0.0 else (low, h)
    for name in ("B1", "C1", "C2", "C3", "C4"):
        grids = build(Run(CASES[name], 60, "S"))
        ends = min(
            float(np.nanmin(edge[grid_edge]))
            for edge, grid_edge in (
                (inside(grids.along)[:, -1], inside(grids.channel)[:, -1]),
                (inside(grids.along)[-1], inside(grids.channel)[-1]),
            )
            if grid_edge.any()
        )
        assert ends - back * 150.0 > 4500.0 + 90.0


def test_stored_results_quoted_in_section_7() -> None:
    stored = json.loads((REPO / "reports/runout/arrival_effects_v0.6.0.json").read_text())["cases"]
    verified = json.loads((REPO / "reports/runout/verification_v0.6.0.json").read_text())
    speeds = verified["unmet_acceptance_cases"]
    stem = "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid"
    fronts, slow = [], []
    for at in ("5.711-240.0", "14.036-240.0", "14.036-120.0"):
        fronts.append([100 * stored[f"{stem}[{at}]"]["at"][c]["effect"] for c in ("60 m", "30 m")])
        assert stored[f"{stem}[{at}]"]["at"]["60 m"]["reference_s"] == FRONT_TRUTH_S
        slow.append(100 * (float(speeds[f"{stem}[{at}]"]) - 1.0))
    assert ", ".join(f"{s:.1f}".replace("-", MINUS) for s in slow) in PLAN
    for column in range(2):
        assert ", ".join(f"{f[column]:+.1f}" for f in fronts) in PLAN
    medians = []
    for bed in ("4 m every 240 m", "12 m every 600 m", "60 m every 600 m"):
        (case,) = [v for k, v in stored.items() if f"[{bed}-" in k]
        medians.append(
            100 * float(np.median([r["effect"] for r in case["at"]["30 m"]["every_run"]]))
        )
    assert ", ".join(f"{m:.1f}".replace("-", MINUS) for m in medians) in PLAN
    errors = [100 * row["l1_relative"] for row in verified["ritter_dam_break"]]
    assert errors == pytest.approx([8.5, 4.9, 2.7], abs=0.06)
