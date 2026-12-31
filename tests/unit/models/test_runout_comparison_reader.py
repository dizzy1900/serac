"""The reader of the planned comparison with r.avaflow, on exact and on spoiled fields.

The "programs" here are formulas. No solver runs, and no result of either program exists.
"""

from __future__ import annotations

import inspect
import itertools
import math
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from serac.models.runout import comparison_reader as reader
from serac.models.runout.comparison_cases import (
    CASES,
    FLIGHTS,
    FULL_SPEED,
    PROBES,
    Grids,
    Run,
    build,
    runs_of,
    speed_from_rest,
    to_grass_ascii,
)
from serac.models.runout.comparison_reader import (
    FRONT_TRUTH_S,
    Advice,
    Frame,
    Judgement,
    Pair,
    Program,
    Reading,
    Status,
    Verdict,
    Winding,
    Zeta,
    blamed,
    compare,
    judge,
    on_output_times,
    pair_verdict,
    probe_speed,
    probes_say,
    read_frames,
    read_run,
    winding_valley,
)
from serac.models.runout.solver import ritter_solution

BOTH: tuple[Program, Program] = ("serac", "r.avaflow")

# -- fields made from formulas ---------------------------------------------------------------------


def flowing(run: Run, grids: Grids, speed: Callable[[float], float]) -> Iterator[Frame]:
    """The depth that was given, moving at `speed(t)`."""
    a = math.radians(run.case.angle_deg)
    wet = grids.depth > 0.0
    for t in np.arange(2.0, run.end_s + 1.0, 2.0).tolist():
        u = np.where(wet, speed(t), 0.0)
        yield Frame(t, grids.depth, u * math.cos(a), u * math.sin(a))


def resting(run: Run, grids: Grids, last: np.ndarray) -> Iterator[Frame]:
    """The depth that was given, until `last` at the end."""
    for t in np.arange(2.0, run.end_s, 2.0).tolist():
        yield Frame(t, grids.depth)
    yield Frame(run.end_s, last)


def arriving(run: Run, grids: Grids, when: np.ndarray) -> Iterator[Frame]:
    """Each cell gets water at its time `when`; the volume is shared by all cells that have some."""
    start, volume = grids.depth > 0.0, grids.depth.sum()
    for t in np.arange(0.0, run.end_s + 1.0, 2.0):
        wet = start | (when <= t)
        yield Frame(float(t), np.where(wet, volume / wet.sum(), 0.0))


def read_arrival(run: Run, at_s: float, station: float, speed: float = 20.0) -> Reading:
    grids = build(run)
    when = np.where(grids.channel, at_s + (grids.along - station) / speed, np.inf)
    near = np.abs(grids.along - station) <= 200.0
    return read_run(run, grids, arriving(run, grids, np.where(near, when, np.inf)))


def read_slope(name: str, dx: int, spoil: float = 1.0) -> Reading:
    case = CASES.get(name) or PROBES[name]
    run = Run(case, dx, "")
    exact = lambda t: speed_from_rest(t, case.slope, case.depth_m, case.mu, case.xi)  # noqa: E731
    return read_run(run, build(run), flowing(run, build(run), lambda t: exact(t) * spoil))


def read_channel(name: str, dx: int, s: float = 1.0, r: float = 1.0) -> dict[str, Reading]:
    steady, front = runs_of(CASES[name], dx)
    grids = build(steady)
    return {
        steady.name: read_run(steady, grids, flowing(steady, grids, lambda t: FULL_SPEED * s)),
        front.name: read_arrival(front, FRONT_TRUTH_S * r, 4800.0, FULL_SPEED),
    }


def read_dam(dx: int, spoil: float) -> Reading:
    """The exact depth, too high and too low by `spoil` in turn, so that the volume is kept."""
    run = Run(CASES["F"], dx, "")
    grids = build(run)
    exact = np.zeros_like(grids.depth)
    inside = grids.channel
    exact[inside] = ritter_solution(grids.along[inside] - 3000.0, 72.0, 10.0)[0]
    sign = np.where(np.arange(exact.shape[1]) % 2 == 0, 1.0, -1.0)
    return read_run(run, grids, resting(run, grids, exact * (1.0 + spoil * sign)))


# -- step 1 on fields ------------------------------------------------------------------------------


@pytest.mark.parametrize("program", BOTH)
@pytest.mark.parametrize(
    ("spoil", "verdict"),
    [
        (1.0, Verdict.RIGHT),
        (1.04, Verdict.RIGHT),
        (0.96, Verdict.RIGHT),
        (1.06, Verdict.WRONG),
        (0.94, Verdict.WRONG),
    ],
)
def test_speeds_five_per_cent(spoil: float, verdict: Verdict, program: Program) -> None:
    for name, dx in itertools.product(("A1", "A2"), (60, 30)):
        found = judge(CASES[name], dx, {f"{name}-{dx}m": read_slope(name, dx, spoil)}, program)
        excused = name == "A2" and program == "r.avaflow" and spoil == 0.94
        assert found.verdict is (Verdict.UNCLEAR if excused else verdict), (name, dx, found)
        assert found.excused is excused
        assert found.off == pytest.approx(spoil - 1.0, abs=1e-9)
    for name, dx in itertools.product(("B1", "B2", "B3", "C1", "C2", "C3", "C4"), (60, 30)):
        found = judge(CASES[name], dx, read_channel(name, dx, s=spoil), program)
        assert found.verdict is verdict, (name, dx, found)


def test_a_wrong_front_can_only_withhold_right() -> None:
    for name in ("B1", "C1", "C4"):
        for r, verdict in ((1.04, "right"), (0.96, "right"), (1.06, "unclear"), (0.94, "unclear")):
            found = judge(CASES[name], 60, read_channel(name, 60, r=r), "serac")
            assert found.verdict.value == verdict, (name, r, found)
    found = judge(CASES["B1"], 60, read_channel("B1", 60, r=3.0), "serac")
    assert found.verdict is Verdict.WRONG and "late" in found.why


@pytest.mark.parametrize(("fine", "verdict"), [(0.0, "right"), (0.04, "right"), (0.06, "wrong")])
def test_dam_break(fine: float, verdict: str) -> None:
    rows = {"F-60m": read_dam(60, 0.09), "F-30m": read_dam(30, 0.07), "F-15m": read_dam(15, fine)}
    assert judge(CASES["F"], 15, rows, "serac").verdict.value == verdict


def test_dam_break_must_fall_and_be_seen_to_fall() -> None:
    fine, middle, coarse = read_dam(15, 0.03), read_dam(30, 0.04), read_dam(60, 0.05)
    names = ("F-15m", "F-30m", "F-60m")

    def verdict(*three: Reading) -> Verdict:
        return judge(CASES["F"], 15, dict(zip(names, three, strict=True)), "r.avaflow").verdict

    crash = Reading(Status.CRASHED)
    assert verdict(fine, middle, coarse) is Verdict.RIGHT
    assert verdict(middle, middle, coarse) is Verdict.WRONG
    assert verdict(fine, coarse, middle) is Verdict.WRONG
    assert verdict(fine, middle, crash) is Verdict.UNCLEAR
    assert verdict(fine, crash, coarse) is Verdict.UNCLEAR
    assert verdict(middle, fine, crash) is Verdict.WRONG
    assert verdict(crash, middle, coarse) is Verdict.FAILED


@pytest.mark.parametrize("name", ["D1", "D2", "D3"])
def test_drops(name: str) -> None:
    flight = FLIGHTS[name]
    case = CASES[name]

    def rows(*offs: float) -> dict[str, Reading]:
        return {
            run.name: read_arrival(run, flight.truth_s * (1.0 + off), flight.station_m)
            for run, off in zip(runs_of(case, 30), offs, strict=True)
        }

    for program in BOTH:
        for off in (0.0, 0.04, 0.08, -0.08):
            assert judge(case, 30, rows(*[off] * 4), program).verdict is Verdict.RIGHT
        assert judge(case, 30, rows(*[0.10] * 4), program).verdict is Verdict.UNCLEAR
        missed = judge(case, 30, rows(*[-0.12] * 4), program)
        excused = name == "D3" and program == "r.avaflow"
        assert missed.verdict is (Verdict.UNCLEAR if excused else Verdict.WRONG)
        # the median counts, and a missing arrival is later than any other
        assert judge(case, 30, rows(0.0, 0.0, 0.02, 9.0), program).verdict is Verdict.RIGHT
        late = judge(case, 30, rows(0.0, 0.0, 9.0, 9.0), program)
        assert late.verdict is (Verdict.UNCLEAR if excused else Verdict.WRONG)
        assert "late" in late.why
        broken = rows(0.0, 0.0, 0.0, 0.0) | {f"{name}-3-30m": Reading(Status.TIME_LIMIT)}
        assert judge(case, 30, broken, program).verdict is Verdict.FAILED


def test_turned_valley() -> None:
    case = CASES["G"]
    straight, turned = runs_of(case, 60)

    def verdict(own: float, across: float) -> Verdict:
        rows = {
            straight.name: read_arrival(straight, own, 4500.0),
            turned.name: read_arrival(turned, across, 4500.0),
        }
        return judge(case, 60, rows, "serac").verdict

    assert verdict(400.0, 400.0) is Verdict.RIGHT
    assert verdict(400.0, 430.0) is Verdict.RIGHT
    assert verdict(400.0, 440.0) is Verdict.UNCLEAR
    assert verdict(400.0, 460.0) is Verdict.WRONG
    assert verdict(400.0, 2000.0) is Verdict.WRONG
    assert verdict(2000.0, 400.0) is Verdict.UNCLEAR
    assert verdict(2000.0, 2000.0) is Verdict.UNCLEAR
    failed = {straight.name: read_arrival(straight, 400.0, 4500.0)}
    assert judge(case, 60, failed, "serac").verdict is Verdict.FAILED


def test_an_arrival_is_known_to_one_second() -> None:
    run = Run(CASES["D1"], 60, "0")
    for true in (600.0, 600.1, 601.0, 601.9):
        found = read_arrival(run, true, FLIGHTS["D1"].station_m, speed=1e9).values["arrival"]
        assert found is not None and abs(found - true) <= 1.0 + 1e-9


def test_sizes_that_are_only_printed_have_no_verdict() -> None:
    for name, dx in (("D1", 60), ("D1", 15), ("C1", 15), ("F", 30), ("H", 15)):
        with pytest.raises(ValueError, match="no verdict"):
            judge(CASES[name], dx, {}, "serac")


# -- what makes a run fail -------------------------------------------------------------------------


def test_failed_runs() -> None:
    run = Run(CASES["A2"], 60, "")
    grids = build(run)
    frames = list(flowing(run, grids, lambda t: 1.0))

    def status(changed: list[Frame], given: Status = Status.OK) -> Status:
        return read_run(run, grids, changed, given).status

    def with_depth(factor: float) -> list[Frame]:
        """Wrong at 18 s, when nothing is read."""
        return [*frames[:8], replace(frames[8], depth=grids.depth * factor), *frames[9:]]

    assert status(frames) is Status.OK
    assert status(with_depth(1.019)) is Status.OK
    assert status(with_depth(1.021)) is status(with_depth(0.979)) is Status.VOLUME
    assert read_run(run, grids, with_depth(0.9)).volume_error == pytest.approx(-0.1)
    assert status(with_depth(math.nan)) is Status.CRASHED
    assert status(frames[:-1]) is status([]) is Status.CRASHED
    hole = grids.depth.copy()
    hole[0, 0] = math.nan  # one empty cell, in the rim
    assert status([*frames[:8], replace(frames[8], speed_x=hole), *frames[9:]]) is Status.CRASHED
    assert status(frames, Status.TIME_LIMIT) is Status.TIME_LIMIT
    assert judge(CASES["A2"], 60, {}, "serac").verdict is Verdict.FAILED
    with pytest.raises(ValueError, match="no output at 10 s"):
        status([f for f in frames if not 7.0 < f.time_s < 13.0])
    with pytest.raises(ValueError, match="order"):
        status(frames[1::-1])
    with pytest.raises(ValueError, match="speed grids"):
        status(list(resting(run, grids, grids.depth)))
    with pytest.raises(ValueError, match="grid"):
        status([Frame(2.0, grids.depth[1:])])
    front = Run(CASES["B1"], 60, "R")
    depth = build(front).depth
    with pytest.raises(ValueError, match="more than 4 s"):
        read_run(front, build(front), [Frame(6.0, depth)])  # an arrival would be too vague


def test_an_output_is_compared_with_the_formula_at_its_own_time() -> None:
    """Outputs that come 0.7 s late are not a fault of the speed."""
    case = CASES["A2"]
    run = Run(case, 60, "")
    grids = build(run)

    def late(by: float) -> Iterator[Frame]:
        for frame in flowing(run, grids, lambda t: 0.0):
            t = frame.time_s + by
            u = speed_from_rest(t, case.slope, case.depth_m, case.mu, case.xi)
            yield replace(frame, time_s=t, speed_x=np.full_like(grids.depth, u))

    found = judge(case, 60, {run.name: read_run(run, grids, late(0.7))}, "serac")
    assert found.off == pytest.approx(0.0, abs=1e-9)


# -- fields that vary from cell to cell, with answers worked out by hand ---------------------------


def test_speed_is_weighted_by_depth_over_the_right_cells() -> None:
    run = Run(CASES["A1"], 60, "")
    grids = build(run)
    # by hand: columns 59 and 60 lie within 90 m of 3,600 m; rows 8 to 16 within 250 m of 750 m
    depth, speed = np.zeros_like(grids.depth), np.full_like(grids.depth, 99.0)
    depth[2:-2, 2:-2] = 1.0
    here = (slice(2 + 8, 2 + 17), slice(2 + 59, 2 + 61))
    speed[here] = 10.0
    depth[here[0], 2 + 60], speed[here[0], 2 + 60] = 3.0, 20.0
    frame = Frame(58.0, depth, speed, np.zeros_like(speed))
    assert reader.mean_speed(run, grids, frame) == pytest.approx((10.0 + 3.0 * 20.0) / 4.0)


def test_an_arrival_needs_more_than_half_a_metre() -> None:
    depths = np.array([[0.0, 0.0, 0.0], [0.4, 0.5, 0.6], [0.6, 0.5, 0.0]])
    found = reader.first_deeper([0.0, 2.0, 4.0], depths)
    assert found[0] == 3.0 and math.isnan(found[1]) and found[2] == 1.0


def test_drops_are_read_over_sixty_metres_from_the_station() -> None:
    run = Run(CASES["D1"], 30, "2")  # the grid begins 15 m down the ground
    grids = build(run)
    station = reader.stations(run, grids)["arrival"]
    # by hand: 4,980 to 5,040 m is half of cell 165, all of 166 and half of 167, in 8 rows
    depth = np.full_like(grids.depth, 50.0)
    depth[2 + 3 : 2 + 11, 2 + 165 : 2 + 168] = [4.0, 1.0, 2.0]
    assert station.see(depth) == pytest.approx([(0.5 * 4.0 + 1.0 + 0.5 * 2.0) / 2.0])


def test_valleys_are_read_within_one_cell_of_the_station() -> None:
    for name, kind, key, where in (("G", "0", "arrival", 4500.0), ("H", "", "3600", 3600.0)):
        run = Run(CASES[name], 60, kind)
        grids = build(run)
        cells = reader.stations(run, grids)[key].cells
        assert sorted(set(grids.along[cells])) == [where - 30.0, where + 30.0]


def test_greatest_depth_in_h_is_that_of_the_whole_run() -> None:
    run = Run(CASES["H"], 60, "")
    grids = build(run)
    column = 2 + 40  # its centre is at 2,430 m

    def frames() -> Iterator[Frame]:
        for t in np.arange(2.0, 901.0, 2.0).tolist():
            depth = grids.depth.copy()
            depth[10, column] = 7.0 if t == 400.0 else 0.0
            yield Frame(t, depth)

    values = read_run(run, grids, frames()).values
    assert values["depth 2400"] == 7.0 and values["arrival 2400"] == 399.0
    assert values["depth 3600"] == 0.0 and values["arrival 3600"] is None


def test_the_front_is_a_line_through_four_fifths_of_the_cells() -> None:
    run = Run(CASES["B1"], 60, "R")
    cells = reader.stations(run, build(run))["R"].cells
    assert sorted(build(run).along[cells]) == [4710.0, 4770.0, 4830.0, 4890.0]
    off = np.array([-90.0, -30.0, 30.0, 90.0, 110.0])
    times = 200.0 + off / 10.0
    assert reader.line_arrival(off, times) == pytest.approx(200.0)
    times[4] = math.nan
    assert reader.line_arrival(off, times) == pytest.approx(200.0)
    times[3] = math.nan
    assert reader.line_arrival(off, times) is None


def test_steps_between_the_output_times() -> None:
    def frame(t: float) -> Frame:
        return Frame(t, np.full((2, 2), 3.0 * t), np.full((2, 2), t), None)

    out = list(on_output_times(map(frame, (0.0, 1.5, 2.0, 5.0, 8.7, 10.0, 11.0)), 10.0))
    assert [f.time_s for f in out] == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    for f in out:
        assert f.depth[0, 0] == pytest.approx(3.0 * f.time_s)
        assert f.speed_x is not None and f.speed_x[1, 1] == pytest.approx(f.time_s)
        assert f.speed_y is None
    with pytest.raises(ValueError, match="not at 0"):
        list(on_output_times([frame(1.0)], 10.0))


def test_frames_from_files(tmp_path: Path) -> None:
    grid = np.arange(6.0).reshape(2, 3)
    for name in ("depth_10", "depth_8", "speed_x_10", "speed_y_10"):
        (tmp_path / f"{name}.asc").write_bytes(to_grass_ascii(grid, 60.0))
    early, late = read_frames(tmp_path)
    assert (early.time_s, late.time_s) == (8.0, 10.0)
    assert early.speed_x is None and np.array_equal(late.depth, grid)
    assert late.speed_y is not None and np.array_equal(late.speed_y, grid)


# -- probes ----------------------------------------------------------------------------------------


def probe_rows(entered: float, zeta: Zeta, spoil: float = 1.0) -> dict[str, Reading]:
    rows = {}
    for name in ("P1", "P2", "P3"):
        run = Run(PROBES[name], 60, "")
        grids = build(run)
        speed = probe_speed(name, entered, zeta) * spoil
        rows[run.name] = read_run(run, grids, flowing(run, grids, lambda t, u=speed: u))
    for way, (north, east) in {"east": (0, 1), "north": (1, 0)}.items():
        run = Run(PROBES["P4"], 60, way)
        grids = build(run)
        # 200 m is three cells of 60 m and a third of a cell
        three, four = (np.roll(grids.depth, (n * north, n * east), (0, 1)) for n in (3, 4))
        moved = (2.0 * three + four) / 3.0
        rows[run.name] = read_run(run, grids, resting(run, grids, moved))
    return rows


def test_probes_find_the_meaning_of_the_third_friction_value() -> None:
    for zeta in Zeta:
        assert probes_say(probe_rows(500.0, zeta)) is zeta
        assert probes_say(probe_rows(500.0, zeta, 1.04)) is zeta
        assert probes_say(probe_rows(500.0, zeta, 0.94)) is None
    again = 500.0 / 9.80665
    assert probes_say(probe_rows(again, Zeta.XI_OVER_G), again) is Zeta.XI_OVER_G
    assert probes_say(probe_rows(again, Zeta.XI), again) is Zeta.XI
    first, second = probe_rows(500.0, Zeta.XI), probe_rows(500.0, Zeta.XI_OVER_G)
    assert probes_say(first | {"P2-60m": second["P2-60m"]}) is None
    assert probes_say(first | {"P4-east-60m": first["P4-north-60m"]}) is None
    assert probes_say(first | {"P3-60m": Reading(Status.CRASHED)}) is None
    assert probes_say({}) is None


def test_p4_moves_the_way_it_was_pushed() -> None:
    values = probe_rows(500.0, Zeta.XI)["P4-north-60m"].values
    assert values["north@20"] == pytest.approx(200.0)
    assert values["east@20"] == pytest.approx(0.0, abs=1e-6)


# -- step 2 ----------------------------------------------------------------------------------------


def test_every_pair_of_verdicts() -> None:
    right, wrong = Verdict.RIGHT, Verdict.WRONG
    table = {
        (right, right): Pair.AGREE,
        (wrong, right): Pair.SERAC_WRONG,
        (right, wrong): Pair.RAVAFLOW_WRONG,
        (wrong, wrong): Pair.BOTH_WRONG,
    }
    for pair in itertools.product(Verdict, Verdict):
        assert pair_verdict(*pair) is table.get(pair, Pair.CANNOT_TELL)


def test_who_is_to_blame() -> None:
    # (at 30 m, at 15 m); 100 and 120 differ by 18 % of their mean
    assert blamed((90.0, 100.0), (112.0, 110.0)) is None
    assert blamed((90.0, 100.0), (121.0, 120.0)) == "a"
    assert blamed((121.0, 120.0), (90.0, 100.0)) == "b"
    assert blamed((130.0, 120.0), (100.0, 100.0)) == "a"
    assert blamed((110.0, 100.0), (120.0, 120.0)) == "neither"  # it moves away
    assert blamed((91.0, 100.0), (120.0, 120.0)) == "neither"  # it moves too little
    assert blamed((90.0, 100.0), (125.0, 120.0)) == "neither"  # the other moves too
    # 10 % of the mean of the two, whichever comes first
    assert blamed((90.0, 100.0), (110.4, 110.4)) is None
    assert blamed((110.4, 110.4), (90.0, 100.0)) is None
    assert blamed((90.0, 100.0), (110.6, 110.6)) == "a"


def winding_rows(at_30: list[float | None], at_15: list[float | None]) -> dict[str, Reading]:
    keys = [f"{what} {s}" for what in ("arrival", "depth") for s in (2400, 3600, 4800)]
    return {
        f"H-{dx}m": Reading(Status.OK, dict(zip(keys, values, strict=True)), 0.0)
        for dx, values in ((60, at_30), (30, at_30), (15, at_15))
    }


STEADY = winding_rows([120.0] * 6, [120.0] * 6)
MOVING = winding_rows([90.0] * 6, [100.0] * 6)


def test_winding_valley() -> None:
    def said(a: dict[str, Reading], b: dict[str, Reading]) -> Winding:
        return winding_valley(a, b)[0]

    assert said(STEADY, STEADY) is Winding.AGREES
    assert said(MOVING, STEADY) is Winding.SERAC_WRONG
    assert said(STEADY, MOVING) is Winding.RAVAFLOW_WRONG
    four = winding_rows([90.0] * 4 + [120.0] * 2, [100.0] * 4 + [120.0] * 2)
    three = winding_rows([90.0] * 3 + [120.0] * 3, [100.0] * 3 + [120.0] * 3)
    assert said(four, STEADY) is Winding.SERAC_WRONG
    assert said(STEADY, three) is Winding.CANNOT_TELL
    mixed = winding_rows([90.0] * 5 + [120.0], [100.0] * 5 + [120.0])
    other = winding_rows([120.0] * 5 + [90.0], [120.0] * 5 + [100.0])
    assert said(mixed, other) is Winding.CANNOT_TELL
    missing = winding_rows([120.0] * 6, [None] + [120.0] * 5)
    assert said(STEADY, missing) is said(missing, STEADY) is Winding.CANNOT_TELL
    assert said(STEADY, {}) is Winding.CANNOT_TELL


def test_standing_still_in_h_does_not_clear_a_program_that_turns_badly() -> None:
    def winding(serac: dict[str, Reading], ravaflow: dict[str, Reading]) -> Winding:
        return compare(serac, ravaflow, 1.0, 1.0).winding

    assert winding(GOOD, program_rows((), MOVING)) is Winding.RAVAFLOW_WRONG
    assert winding(program_rows(("G",)), program_rows((), MOVING)) is Winding.CANNOT_TELL
    assert winding(program_rows((), MOVING), GOOD) is Winding.SERAC_WRONG
    assert winding(program_rows((), MOVING), program_rows(("C1",))) is Winding.CANNOT_TELL
    assert winding(program_rows(("G",), MOVING), GOOD) is Winding.SERAC_WRONG


def test_winding_valley_is_read_from_fields() -> None:
    run = Run(CASES["H"], 30, "")
    grids = build(run)
    when = np.where(np.abs(grids.across) < 60.0, 20.0 + grids.along / 10.0, np.inf)
    values = read_run(run, grids, arriving(run, grids, when)).values
    # the earliest cell within one cell of the station is half a cell before it
    for s in (2400, 3600, 4800):
        assert values[f"arrival {s}"] == pytest.approx(20.0 + (s - 15.0) / 10.0, abs=1.0)
        depth = values[f"depth {s}"]
        assert depth is not None and depth > 0.5
    dry = read_run(run, grids, arriving(run, grids, np.full_like(when, np.inf))).values
    assert dry["arrival 2400"] is None


# -- the recommendation ----------------------------------------------------------------------------


def program_rows(wrong: tuple[str, ...] = (), h: dict[str, Reading] = STEADY) -> dict[str, Reading]:
    """Readings that are right everywhere but in the cases named `wrong`, at every cell size."""
    rows = dict(h)
    for case in CASES.values():
        bad = case.name in wrong
        for dx in case.cells_m:
            for run in runs_of(case, dx):
                values: dict[str, float | None] = {}
                if case.family == "A":
                    for t in case.read_s:
                        exact = speed_from_rest(t, case.slope, case.depth_m, case.mu, case.xi)
                        values[f"time@{t:g}"] = t
                        values[f"speed@{t:g}"] = exact * (0.8 if bad else 1.0)
                elif case.family in ("B", "C"):
                    values = {"speed@150": FULL_SPEED * (0.8 if bad else 1.0), "R": 201.2}
                elif case.family == "D":
                    values = {"arrival": FLIGHTS[case.name].truth_s * (0.8 if bad else 1.0)}
                elif case.family == "F":
                    values = {"error@72": 0.001 * dx * (4.0 if bad else 1.0)}
                elif case.family == "G":
                    values = {"arrival": 500.0 if bad and run.kind == "20" else 400.0}
                else:
                    continue
                rows[run.name] = Reading(Status.OK, values, 0.0)
    return rows


def advice(
    serac: dict[str, Reading],
    ravaflow: dict[str, Reading],
    times: tuple[float | None, float | None] = (100.0, 900.0),
) -> Advice:
    return compare(serac, ravaflow, *times).advice


def without(rows: dict[str, Reading], *runs: str) -> dict[str, Reading]:
    return {k: v for k, v in rows.items() if k not in runs}


GOOD = program_rows()
SLANT = ("C1", "C2", "C3", "D3", "G")


def test_dropping() -> None:
    today = program_rows(SLANT)
    assert advice(today, GOOD) is Advice.DROP
    assert advice(program_rows(("G",)), program_rows(("G",))) is Advice.NONE
    assert advice(program_rows(("C1",)), program_rows(("A1",))) is Advice.NONE
    assert advice(program_rows(("D1",)), program_rows((), MOVING)) is Advice.NONE
    assert advice(program_rows(SLANT, MOVING), GOOD) is Advice.DROP
    assert advice(today, without(GOOD, "D1-1-15m")) is Advice.NONE  # one run failed
    assert advice(today, GOOD, (100.0, 1000.0)) is Advice.DROP
    assert advice(today, GOOD, (100.0, 1001.0)) is Advice.REFERENCE
    assert advice(today, GOOD, (100.0, None)) is advice(today, GOOD, (None, 1.0)) is Advice.NONE


def test_what_cannot_decide_to_drop() -> None:
    def remarks(serac: dict[str, Reading], ravaflow: dict[str, Reading]) -> str:
        found = compare(serac, ravaflow, 1.0, 1.0)
        assert found.advice is Advice.NONE
        return "; ".join(found.remarks)

    assert "better in A1, F" in remarks(program_rows(("A1", "F")), GOOD)
    # D3, where a miss by r.avaflow would be excused
    assert "better in D3" in remarks(program_rows(("D3",)), GOOD)
    # G, if the two do not even agree along the grid
    slow = {
        name: replace(GOOD[name], values={"arrival": 600.0})
        for name in ("G-0-60m", "G-20-60m", "G-0-30m", "G-20-30m")
    }
    assert "better in G" in remarks(program_rows(("G",)), GOOD | slow)
    assert advice(program_rows(("G",)), GOOD) is Advice.DROP
    # H alone, and a serac run that failed: neither is "no better"
    assert "better in H" in remarks(program_rows((), MOVING), GOOD)
    said = remarks(without(GOOD, "C1-S-60m"), GOOD)
    assert "serac failed in C1" in said and "no better" not in said


def test_an_excused_miss_does_not_stop_dropping() -> None:
    today = program_rows(("C1",))
    assert advice(today, program_rows(("D3",))) is Advice.DROP
    a2 = GOOD["A2-60m"]
    slow = {k: v and v * (0.93 if "speed" in k else 1.0) for k, v in a2.values.items()}
    assert advice(today, GOOD | {"A2-60m": replace(a2, values=slow)}) is Advice.DROP
    assert advice(today, program_rows(("A2",))) is Advice.NONE  # 20 % is no matter of equations


def test_as_good_and_no_better() -> None:
    found = compare(GOOD, GOOD, 100.0, 100.0)
    assert found.advice is Advice.NONE and found.remarks == ("r.avaflow is as good and no better",)
    assert all(line.pair is Pair.AGREE for line in found.lines)


def test_keeping() -> None:
    assert advice(GOOD, program_rows(("A1", "F"))) is Advice.KEEP
    assert advice(GOOD, program_rows(("A1", "A2"))) is Advice.NONE  # one family
    assert advice(GOOD, program_rows(("D1", "F"))) is Advice.KEEP
    assert advice(GOOD, program_rows(("D3", "F"))) is Advice.NONE  # a miss in D3 is excused
    assert advice(GOOD, program_rows(("G", "F"))) is Advice.NONE  # G does not count
    assert advice(GOOD, program_rows(("B3", "C1", "C2", "C4"))) is Advice.NONE  # bad banks, once
    assert advice(GOOD, program_rows(("B3", "D1"))) is Advice.NONE  # the same
    assert advice(GOOD, program_rows(("B3", "C3"))) is Advice.KEEP  # another width
    bad = program_rows(("A1", "F"))
    assert advice(bad, bad) is Advice.NONE
    assert advice(GOOD, bad, (100.0, None)) is Advice.NONE
    # what stops dropping on one side stops keeping on the other
    assert advice(program_rows(("C1",)), bad) is Advice.NONE
    assert advice(program_rows((), MOVING), bad) is Advice.NONE
    assert advice(without(GOOD, "D1-1-15m"), bad) is Advice.NONE


def test_a_comparison_that_was_not_done() -> None:
    three = without(GOOD, "A1-30m", "D2-3-30m", "H-30m")
    assert advice(GOOD, three) is Advice.NONE
    assert advice(GOOD, without(three, "G-20-30m")) is Advice.NOT_DONE
    assert advice(without(three, "G-20-30m"), GOOD) is Advice.NOT_DONE
    assert advice(GOOD, without(GOOD, "A1-60m", "A2-60m", "B1-S-60m", "B2-S-60m")) is Advice.NONE


def test_notes_and_sentences() -> None:
    found = compare(program_rows(("B3", "C1", "C3", "D1")), program_rows(("D1",)), 1.0, 1.0)
    at = {(line.case.name, line.dx): line for line in found.lines}
    assert at["C1", 60].notes == ("serac: the banks may be why",)
    assert at["C3", 60].notes == ()
    assert at["D1", 30].pair is Pair.BOTH_WRONG
    assert "the truth may share the blame" in at["D1", 30].notes[0]
    said = found.sentences()
    assert list(said) == list("ABCDFGH")
    assert all(text.endswith(".") for text in said.values())
    assert "serac's is wrong here" in said["C"]
    shown = [text.split(", ")[0] for text in found.printed]
    assert {"C1 at 15 m", "D1 at 60 m", "D3 at 15 m", "H at 60 m"} <= set(shown)
    assert len(shown) == 2 * (4 + 3 * 2 + 3)


def test_the_two_programs_are_judged_alike() -> None:
    """Swapping them swaps every verdict, but for the two misses that the plan excuses (A2, D3)."""
    swapped = {
        Pair.SERAC_WRONG: Pair.RAVAFLOW_WRONG,
        Pair.RAVAFLOW_WRONG: Pair.SERAC_WRONG,
    }
    one, two = program_rows(("A1", "C1", "D1", "G"), MOVING), program_rows(("A1", "B2", "F"))
    forth, back = compare(one, two, 1.0, 1.0), compare(two, one, 1.0, 1.0)
    for a, b in zip(forth.lines, back.lines, strict=True):
        assert b.pair is swapped.get(a.pair, a.pair)
    assert (forth.winding, back.winding) == (Winding.SERAC_WRONG, Winding.RAVAFLOW_WRONG)
    # the program's name reaches the slopes and the drops only, and is asked once in each
    assert inspect.getsource(reader._judge).count("program") == 3
    assert inspect.getsource(reader).count('== "r.avaflow"') == 2


def test_a_judgement_says_why() -> None:
    found = judge(CASES["A1"], 60, program_rows(("A1",)), "serac")
    assert isinstance(found, Judgement)
    assert found.why == "speed -20.0% at 58 s and -20.0% at 150 s"
