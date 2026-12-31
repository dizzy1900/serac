"""From the grids of two programs to the verdicts of the planned comparison with r.avaflow.

The rules are sections 3 to 6 of `reports/ravaflow_comparison/PREREGISTRATION.md`, and that text
wins over this file. Pure functions: nothing here runs a solver, and nothing comes from r.avaflow.
The same code reads both programs. The only places that ask which program it is are the
ones the plan names: a miss by r.avaflow in D3 or, on the slow side, in A2, and the recommendation.
An AI agent wrote it and no person has reviewed it.

`read_run` turns the output of one run into a `Reading`, `judge` gives step 1 for one program,
`pair_verdict` and `winding_valley` give step 2, and `compare` puts it all together.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal

import numpy as np

from serac.models.runout.comparison_cases import (
    CASES,
    DAM_AT_M,
    DAM_DEPTH_M,
    F64,
    FLIGHTS,
    FULL_SPEED,
    G_STATION_M,
    H_STATIONS_M,
    OUTPUT_EVERY_S,
    PUSH_M_S,
    Case,
    Grids,
    Mask,
    Run,
    from_grass_ascii,
    overlap,
    runs_of,
    speed_from_rest,
)
from serac.models.runout.params import GRAVITY
from serac.models.runout.solver import ritter_solution

Program = Literal["serac", "r.avaflow"]

ARRIVED_M = 0.5
VOLUME_LIMIT = 0.02
SPEED_LIMIT = 0.05
ARRIVAL_LIMIT = 0.10
OUTPUT_ERROR_S = OUTPUT_EVERY_S / 2.0
FRONT_TRUTH_S = 201.2
FRONT_STATION_M = 4800.0
FRONT_SHARE = 0.8
SLAB_M = 60.0
TIME_SLACK_S = 0.01
READ_WITHIN_S = OUTPUT_EVERY_S
"""How far from an asked time an output may lie. It is compared with the formula at its own time."""
LONGEST_GAP_S = 4.0
SLOWER_BY_EQUATION = 0.03
"""Section 3, "Slope": what r.avaflow's equations may take off the speed in A2."""


# -- reading one run -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Frame:
    """The output of a program at one time, on the grid it was given (rim included)."""

    time_s: float
    depth: F64
    speed_x: F64 | None = None
    speed_y: F64 | None = None


class Status(StrEnum):
    OK = "ok"
    CRASHED = "crashed"
    TIME_LIMIT = "time limit"
    NOT_RUN = "not run"
    VOLUME = "more than 2 % of the volume lost or gained"


@dataclass(frozen=True)
class Reading:
    """What is kept of one run. A value of None is an arrival that did not happen by the end."""

    status: Status
    values: Mapping[str, float | None] = field(default_factory=dict)
    volume_error: float | None = None
    """The largest departure from the volume of the given depth grid, at any output."""


NOT_RUN = Reading(Status.NOT_RUN)


def read_frames(folder: Path) -> Iterator[Frame]:
    """`depth_<seconds>.asc`, and `speed_x_`, `speed_y_` where there are any, in order of time."""

    def grid(path: Path) -> F64:
        return from_grass_ascii(path.read_bytes())[0]

    found = {float(p.stem.removeprefix("depth_")): p for p in folder.glob("depth_*.asc")}
    for time in sorted(found):
        stamp = found[time].name.removeprefix("depth_")
        x, y = folder / f"speed_x_{stamp}", folder / f"speed_y_{stamp}"
        speeds = (grid(x), grid(y)) if x.exists() and y.exists() else (None, None)
        yield Frame(time, grid(found[time]), *speeds)


def on_output_times(steps: Iterable[Frame], end_s: float) -> Iterator[Frame]:
    """Frames at 0, 2, 4 ... s, straight between the two steps around each of those times.

    For a program whose steps do not stop there. `steps` is every step it took, from time 0 on.
    """
    last: Frame | None = None
    count = 0
    for step in steps:
        while count * OUTPUT_EVERY_S <= min(step.time_s, end_s + TIME_SLACK_S):
            t = count * OUTPUT_EVERY_S
            if last is None or step.time_s == t:
                if step.time_s > t:
                    raise ValueError(f"the first step is at {step.time_s:g} s, not at 0")
                yield step
            else:
                part = (t - last.time_s) / (step.time_s - last.time_s)
                yield between(last, step, t, part)
            count += 1
        last = step


def between(a: Frame, b: Frame, t: float, part: float) -> Frame:
    def mix(old: F64 | None, new: F64 | None) -> F64 | None:
        return None if old is None or new is None else old + part * (new - old)

    depth = a.depth + part * (b.depth - a.depth)
    return Frame(t, depth, mix(a.speed_x, b.speed_x), mix(a.speed_y, b.speed_y))


def section(run: Run, grids: Grids) -> Mask:
    """The cells over which A, S and the probes P1 to P3 take their speed."""
    station = run.case.read_at_m if run.case.family in ("A", "P") else 4500.0
    here = grids.channel & (np.abs(grids.along - station) < 1.5 * grids.dx)
    if run.case.family in ("A", "P"):
        here &= np.abs(grids.across - run.case.size_m[1] / 2.0) <= 250.0
    out: Mask = here
    return out


def mean_speed(run: Run, grids: Grids, frame: Frame) -> float:
    """Speed down the channel or slope, weighted by depth; 0 where there is no water."""
    if frame.speed_x is None or frame.speed_y is None:
        raise ValueError(f"{run.name} needs speed grids at {frame.time_s:g} s")
    here = section(run, grids)
    a = math.radians(run.case.angle_deg)
    h = frame.depth[here]
    down = frame.speed_x[here] * math.cos(a) + frame.speed_y[here] * math.sin(a)
    return float((h * down).sum() / h.sum()) if h.sum() > 0.0 else 0.0


def dam_break_error(grids: Grids, depth: F64, time_s: float) -> float:
    """Sum of |h - exact| over sum of exact, 0.9 wave lengths behind the dam to 2.2 ahead."""
    x, wave = grids.along - DAM_AT_M, math.sqrt(GRAVITY * DAM_DEPTH_M) * time_s
    fan = grids.channel & (x > -0.9 * wave) & (x < 2.2 * wave)
    exact, _ = ritter_solution(x[fan], time_s, DAM_DEPTH_M)
    return float(np.abs(depth[fan] - exact).sum() / exact.sum())


def block_moved(grids: Grids, depth: F64) -> tuple[float, float]:
    """How far the centre of the water of P4 has moved, east and north, m."""

    def centre(h: F64) -> tuple[float, float]:
        here = grids.channel
        weight = h[here] / h[here].sum()
        return float((weight * grids.along[here]).sum()), float((weight * grids.across[here]).sum())

    (x, y), (x0, y0) = centre(depth), centre(grids.depth)
    return x - x0, y - y0


def first_deeper(times: list[float], depths: F64) -> F64:
    """For each column, the middle of the output interval in which it passed 0.5 m; NaN if never."""
    deep = depths > ARRIVED_M
    first = deep.argmax(axis=0)
    t = np.asarray(times)
    middle = (t[first] + t[np.maximum(first - 1, 0)]) / 2.0
    out: F64 = np.where(deep.any(axis=0), middle, np.nan)
    return out


def line_arrival(off: F64, times: F64) -> float | None:
    """The straight line through the arrivals of cells, read at the station (`off` 0).

    None if fewer than four fifths of the cells have one.
    """
    there = np.isfinite(times)
    if there.mean() < FRONT_SHARE:
        return None
    if np.ptp(off[there]) == 0.0:
        return float(times[there].mean())
    return float(np.polyfit(off[there], times[there], 1)[1])


@dataclass(frozen=True)
class _Station:
    """Cells to watch. `weights` None: each cell by itself. Else their weighted mean depth."""

    cells: Mask
    weights: F64 | None = None

    def see(self, depth: F64) -> F64:
        h = depth[self.cells]
        return h if self.weights is None else np.array([(h * self.weights).sum()])


def stations(run: Run, grids: Grids) -> dict[str, _Station]:
    """Where the arrivals of a run are read."""
    family, dx = run.case.family, grids.dx
    if family in ("B", "C") and run.kind == "R":
        near = np.abs(grids.along - FRONT_STATION_M) <= 120.0
        return {"R": _Station(grids.channel & near)}
    if family == "D":
        low = FLIGHTS[run.case.name].station_m
        share = np.where(grids.channel, overlap(grids.along, dx, low, low + SLAB_M), 0.0)
        cells: Mask = share > 0.0
        return {"arrival": _Station(cells, share[cells] / share[cells].sum())}
    if family == "G":
        return {"arrival": _Station(np.abs(grids.along - G_STATION_M) < dx)}
    if family == "H":
        return {f"{s:.0f}": _Station(np.abs(grids.along - s) < dx) for s in H_STATIONS_M}
    return {}


def read_run(
    run: Run, grids: Grids, frames: Iterable[Frame], status: Status = Status.OK
) -> Reading:
    """The measures of one run. `status` is what the program or the clock said about it.

    Frames are used one at a time. Output that stops early, holds a value that is not a number or
    loses the volume makes the run failed. Output that lacks a time that is asked for is an error of
    whoever made the files, not a result, and raises.
    """
    if status is not Status.OK:
        return Reading(status)
    given = float(grids.depth.sum())
    watched = stations(run, grids)
    times: list[float] = []
    seen: dict[str, list[F64]] = {name: [] for name in watched}
    values: dict[str, float | None] = {}
    worst = 0.0
    read_s = run.case.read_s or ((run.end_s,) if run.kind == "S" else ())
    for frame in frames:
        if frame.depth.shape != grids.depth.shape:
            raise ValueError(f"{run.name}: output {frame.depth.shape}, grid {grids.depth.shape}")
        if times and frame.time_s <= times[-1]:
            raise ValueError(f"{run.name}: the outputs are not in order of time")
        gap = frame.time_s - (times[-1] if times else 0.0)
        if watched and gap > LONGEST_GAP_S + TIME_SLACK_S:
            raise ValueError(f"{run.name}: no output for more than 4 s before {frame.time_s:g} s")
        if frame.time_s > run.end_s + READ_WITHIN_S:
            break
        grids_of_it = (frame.depth, frame.speed_x, frame.speed_y)
        if not all(g is None or np.isfinite(g).all() for g in grids_of_it):
            return Reading(Status.CRASHED)
        if watched and not times and frame.time_s > 0.0:
            times.append(0.0)
            for name, station in watched.items():
                seen[name].append(station.see(grids.depth))
        times.append(frame.time_s)
        error = float(frame.depth.sum()) / given - 1.0
        worst = max(worst, error, key=abs)
        for name, station in watched.items():
            seen[name].append(station.see(frame.depth))
        for wanted in read_s:
            away, before = abs(frame.time_s - wanted), values.get(f"time@{wanted:g}")
            if away <= READ_WITHIN_S and (before is None or away < abs(before - wanted)):
                values |= {f"time@{wanted:g}": frame.time_s} | _at(run, grids, frame, wanted)
    if not times or times[-1] < run.end_s - READ_WITHIN_S + TIME_SLACK_S:
        return Reading(Status.CRASHED, volume_error=worst)
    # Section 5 has this limit for the cases. Section 3 asks no such thing of a probe
    if abs(worst) > VOLUME_LIMIT and run.case.family != "P":
        return Reading(Status.VOLUME, volume_error=worst)
    for name, station in watched.items():
        depths = np.array(seen[name])
        passed = first_deeper(times, depths)
        if name == "R":
            values["R"] = line_arrival(grids.along[station.cells] - FRONT_STATION_M, passed)
        else:
            there = np.isfinite(passed).any()
            key = "arrival" if name == "arrival" else f"arrival {name}"
            values[key] = float(np.nanmin(passed)) if there else None
            if name != "arrival":
                values[f"depth {name}"] = float(depths.max())
    lacking = [f"{t:g} s" for t in read_s if not any(k.endswith(f"@{t:g}") for k in values)]
    if lacking:
        raise ValueError(f"{run.name}: no output at {', '.join(lacking)}")
    return Reading(Status.OK, values, worst)


def _at(run: Run, grids: Grids, frame: Frame, t: float) -> dict[str, float | None]:
    if run.case.name == "P4":
        east, north = block_moved(grids, frame.depth)
        return {f"east@{t:g}": east, f"north@{t:g}": north}
    if run.case.family == "F":
        return {f"error@{t:g}": dam_break_error(grids, frame.depth, frame.time_s)}
    return {f"speed@{t:g}": mean_speed(run, grids, frame)}


# -- the probes ------------------------------------------------------------------------------------


class Zeta(StrEnum):
    """What r.avaflow's third friction value means."""

    XI = "xi"
    XI_OVER_G = "xi / g"


def probe_speed(name: str, entered: float, zeta: Zeta, t: float | None = None) -> float:
    """The exact speed of P1, P2 or P3 at `t` or its end; `entered` is the third friction value."""
    mu, end = {"P1": (0.02, 100.0), "P2": (0.06, 100.0), "P3": (0.02, 20.0)}[name]
    xi = entered if zeta is Zeta.XI else entered * GRAVITY
    return speed_from_rest(end if t is None else t, 0.1, 4.0, mu, None if name == "P3" else xi)


def probes_say(readings: Mapping[str, Reading], entered: float = 500.0) -> Zeta | None:
    """The one reading that all probes fit within 5 %, or None: stop. Keys are names of runs."""

    def value(run: str, key: str) -> float:
        reading = readings.get(run, NOT_RUN)
        found = reading.values.get(key) if reading.status is Status.OK else None
        return math.nan if found is None else found

    def near(found: float, exact: float) -> bool:
        return abs(found / exact - 1.0) <= SPEED_LIMIT

    p3 = probe_speed("P3", 0.0, Zeta.XI, value("P3-60m", "time@20"))
    if not near(value("P3-60m", "speed@20"), p3):
        return None
    for run, (e, n) in (("P4-east-60m", (1.0, 0.0)), ("P4-north-60m", (0.0, 1.0))):
        way = PUSH_M_S * value(run, "time@20")
        goal = (e * way, n * way)
        east, north = value(run, "east@20"), value(run, "north@20")
        if not math.hypot(east - goal[0], north - goal[1]) <= SPEED_LIMIT * way:
            return None
    for zeta in Zeta:
        if all(
            near(
                value(f"{p}-60m", "speed@100"),
                probe_speed(p, entered, zeta, value(f"{p}-60m", "time@100")),
            )
            for p in ("P1", "P2")
        ):
            return zeta
    return None


# -- step 1: each program alone --------------------------------------------------------------------


class Verdict(StrEnum):
    RIGHT = "right"
    WRONG = "wrong"
    UNCLEAR = "unclear"
    FAILED = "failed"


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    why: str
    off: float | None = None
    """The departure that decides, as a fraction: + is fast in A and S, late in R, D and G."""
    excused: bool = False
    """A miss by r.avaflow that its equations may explain."""


Rows = Mapping[str, Reading]
"""The readings of one program (one version), by the name of the run."""


def _is(right: bool, wrong: bool) -> Verdict:
    return Verdict.RIGHT if right else Verdict.WRONG if wrong else Verdict.UNCLEAR


def judge(case: Case, dx: int, rows: Rows, program: Program) -> Judgement:
    """Step 1 for one case at one cell size. Sizes that are only printed must not be asked for."""
    if dx not in case.scored_m or case.family == "H":
        raise ValueError(f"{case.name} at {dx} m has no verdict in step 1")
    return _judge(case, dx, rows, program)


def _judge(case: Case, dx: int, rows: Rows, program: Program) -> Judgement:
    own = {run.kind: rows.get(run.name, NOT_RUN) for run in runs_of(case, dx)}
    bad = [f"{kind or 'run'}: {r.status.value}" for kind, r in own.items() if r.status != Status.OK]
    if bad:
        return Judgement(Verdict.FAILED, "; ".join(bad))
    if case.family == "A":
        return _judge_slope(case, own[""], program)
    if case.family in ("B", "C"):
        return _judge_channel(own["S"], own["R"])
    if case.family == "D":
        return _judge_drops(case, own, program)
    if case.family == "F":
        return _judge_dam(rows)
    return _judge_turned(own["0"], own["20"])


def _judge_slope(case: Case, reading: Reading, program: Program) -> Judgement:
    offs = []
    for t in case.read_s:
        found, when = reading.values[f"speed@{t:g}"], reading.values[f"time@{t:g}"]
        assert found is not None and when is not None
        exact = speed_from_rest(when, case.slope, case.depth_m, case.mu, case.xi)
        offs.append(found / exact - 1.0)
    worst = max(offs, key=abs)
    fine = abs(worst) <= SPEED_LIMIT
    said = " and ".join(f"{o:+.1%} at {t:g} s" for o, t in zip(offs, case.read_s, strict=True))
    a_little_slow = max(offs) <= SPEED_LIMIT and min(offs) >= -SPEED_LIMIT - SLOWER_BY_EQUATION
    if not fine and a_little_slow and case.name == "A2" and program == "r.avaflow":
        said += "; slow, but its equations may differ by 3 % here"
        return Judgement(Verdict.UNCLEAR, f"speed {said}", worst, excused=True)
    return Judgement(_is(fine, not fine), f"speed {said}", worst)


def _judge_channel(steady: Reading, front: Reading) -> Judgement:
    speed, arrival = steady.values["speed@150"], front.values["R"]
    assert speed is not None
    s = speed / FULL_SPEED - 1.0
    if arrival is None:
        return Judgement(Verdict.WRONG, f"late: no front by 400 s (S {s:+.1%})", math.inf)
    r = arrival / FRONT_TRUTH_S - 1.0
    off = s if abs(s) > SPEED_LIMIT or abs(r) <= SPEED_LIMIT else r
    verdict = _is(abs(s) <= SPEED_LIMIT and abs(r) <= SPEED_LIMIT, abs(s) > SPEED_LIMIT)
    return Judgement(verdict, f"S {s:+.1%}, R {r:+.1%}", off)


def drop_margin(name: str) -> float:
    """e of case D: how uncertain the truth is, and 1 s of output."""
    return FLIGHTS[name].truth_within + OUTPUT_ERROR_S / FLIGHTS[name].truth_s


def _judge_drops(case: Case, own: Mapping[str, Reading], program: Program) -> Judgement:
    truth, e = FLIGHTS[case.name].truth_s, drop_margin(case.name)
    found = [r.values["arrival"] for r in own.values()]
    middle = statistics.median(math.inf if a is None else a for a in found)
    off = middle / truth - 1.0
    each = ", ".join("none" if a is None else f"{a / truth - 1.0:+.1%}" for a in found)
    verdict = _is(abs(off) <= ARRIVAL_LIMIT - e, abs(off) > ARRIVAL_LIMIT + e)
    said = "late: no median arrival" if math.isinf(off) else f"median {off:+.1%}"
    said += f" ({each})"
    if verdict is Verdict.WRONG and case.name == "D3" and program == "r.avaflow":
        return Judgement(
            Verdict.UNCLEAR, f"{said}; a miss, but its equations differ here", off, True
        )
    return Judgement(verdict, said, off)


def _judge_dam(rows: Rows) -> Judgement:
    errors: list[float | None] = []
    for dx in (60, 30, 15):
        reading = rows.get(f"F-{dx}m", NOT_RUN)
        errors.append(reading.values["error@72"] if reading.status is Status.OK else None)
    coarse, middle, fine = errors
    assert fine is not None
    said = ", ".join("failed" if e is None else f"{e:.1%}" for e in errors)
    if fine > SPEED_LIMIT:
        return Judgement(Verdict.WRONG, f"depth error {said}", fine)
    if (middle is not None and middle <= fine) or (
        coarse is not None and middle is not None and coarse <= middle
    ):
        return Judgement(Verdict.WRONG, f"depth error {said}: not falling", fine)
    if coarse is None or middle is None:
        return Judgement(Verdict.UNCLEAR, f"depth error {said}: cannot see it fall", fine)
    return Judgement(Verdict.RIGHT, f"depth error {said}", fine)


def _judge_turned(straight: Reading, turned: Reading) -> Judgement:
    own, across = straight.values["arrival"], turned.values["arrival"]
    if own is None:
        return Judgement(Verdict.UNCLEAR, "no arrival at 0 degrees")
    if across is None:
        return Judgement(Verdict.WRONG, "late: no arrival at 20 degrees", math.inf)
    off, e = across / own - 1.0, 2.0 * OUTPUT_ERROR_S / own
    verdict = _is(abs(off) <= ARRIVAL_LIMIT - e, abs(off) > ARRIVAL_LIMIT + e)
    return Judgement(verdict, f"20 degrees against 0: {off:+.1%}", off)


# -- step 2: the pair ------------------------------------------------------------------------------


class Pair(StrEnum):
    AGREE = "serac's solver agrees here"
    SERAC_WRONG = "serac's is wrong here"
    RAVAFLOW_WRONG = "r.avaflow is wrong here"
    BOTH_WRONG = "both are wrong here"
    CANNOT_TELL = "cannot tell"


def pair_verdict(serac: Verdict, ravaflow: Verdict) -> Pair:
    return {
        (Verdict.RIGHT, Verdict.RIGHT): Pair.AGREE,
        (Verdict.WRONG, Verdict.RIGHT): Pair.SERAC_WRONG,
        (Verdict.RIGHT, Verdict.WRONG): Pair.RAVAFLOW_WRONG,
        (Verdict.WRONG, Verdict.WRONG): Pair.BOTH_WRONG,
    }.get((serac, ravaflow), Pair.CANNOT_TELL)


class Winding(StrEnum):
    AGREES = "they agree"
    SERAC_WRONG = "serac's is wrong"
    RAVAFLOW_WRONG = "r.avaflow is wrong"
    CANNOT_TELL = "cannot tell"


def blamed(a: tuple[float, float], b: tuple[float, float]) -> Literal["a", "b", "neither"] | None:
    """One reading of H, `(at 30 m, at 15 m)` of each program. None: they agree at 15 m."""
    apart = abs(a[1] - b[1])
    if apart <= ARRIVAL_LIMIT * (a[1] + b[1]) / 2.0:
        return None

    def to_blame(own: tuple[float, float], other: tuple[float, float]) -> bool:
        towards = (own[1] - own[0]) * (1.0 if other[1] > own[1] else -1.0)
        return towards >= apart / 2.0 and abs(other[1] - other[0]) < apart / 4.0

    return "a" if to_blame(a, b) else "b" if to_blame(b, a) else "neither"


def winding_valley(
    serac: Rows, ravaflow: Rows, turns_badly: frozenset[Program] = frozenset()
) -> tuple[Winding, str]:
    """Case H, which has no truth: six readings at 15 m, and how each program moves from 30 m.

    `turns_badly`: the programs that are wrong in C or G at 30 m. Such an error need not shrink with
    the cells, so standing still in H does not clear them, and the other is not found wrong.
    """
    sizes = [rows.get(f"H-{dx}m", NOT_RUN) for rows in (serac, ravaflow) for dx in (30, 15)]
    if any(r.status is not Status.OK for r in sizes):
        return Winding.CANNOT_TELL, "a run failed"
    keys = [f"{what} {s:.0f}" for what in ("arrival", "depth") for s in H_STATIONS_M]
    said: list[str | None] = []
    for key in keys:
        four = [r.values[key] for r in sizes]
        if any(v is None for v in four):
            return Winding.CANNOT_TELL, f"no {key}"
        s30, s15, r30, r15 = (v for v in four if v is not None)
        said.append(blamed((s30, s15), (r30, r15)))
    against = (said.count("a"), said.count("b"))
    words = f"{said.count(None)} of 6 agree; {against[0]} blame serac, {against[1]} r.avaflow"
    if said.count(None) == len(keys):
        return Winding.AGREES, words
    for own, other, verdict in (
        (0, "r.avaflow", Winding.SERAC_WRONG),
        (1, "serac", Winding.RAVAFLOW_WRONG),
    ):
        if against[own] >= 4 and against[1 - own] == 0:
            if other in turns_badly:
                return Winding.CANNOT_TELL, f"{words}, but {other} is wrong in C or G"
            return verdict, words
    return Winding.CANNOT_TELL, words


# -- everything together ---------------------------------------------------------------------------


class Advice(StrEnum):
    NOT_DONE = "comparison not done"
    DROP = "recommend dropping serac's own solver"
    KEEP = "recommend keeping serac's own solver"
    REFERENCE = "no recommendation to drop it; r.avaflow is advised as the reference"
    NONE = "no recommendation"


@dataclass(frozen=True)
class Line:
    """One case at one cell size."""

    case: Case
    dx: int
    serac: Judgement
    ravaflow: Judgement
    pair: Pair
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Comparison:
    """The result for one version of serac's solver."""

    lines: tuple[Line, ...]
    winding: Winding
    winding_why: str
    advice: Advice
    remarks: tuple[str, ...]
    printed: tuple[str, ...]
    """The sizes that are run and have no verdict."""

    def sentences(self) -> dict[str, str]:
        """One sentence for each of A, B, C, D, F, G and H."""
        out = {}
        for family in "ABCDFG":
            parts = []
            for line in (row for row in self.lines if row.case.family == family):
                notes = f"; {'; '.join(line.notes)}" if line.notes else ""
                parts.append(
                    f"{line.case.name} at {line.dx} m: {line.pair.value} (serac "
                    f"{line.serac.verdict.value}, {line.serac.why}; r.avaflow "
                    f"{line.ravaflow.verdict.value}, {line.ravaflow.why}{notes})"
                )
            out[family] = "; ".join(parts) + "."
        out["H"] = f"H at 15 m: {self.winding.value} ({self.winding_why}); there is no truth here."
        return out


def _notes(
    case: Case, dx: int, s: Judgement, r: Judgement, banks: Mapping[str, set[str]]
) -> list[str]:
    notes = []
    if case.family == "C":
        for program, own in (("serac", s), ("r.avaflow", r)):
            if own.verdict is Verdict.WRONG and f"{case.width_m:g}/{dx}" in banks[program]:
                notes.append(f"{program}: the banks may be why")
    if case.family == "D" and s.off is not None and r.off is not None:
        same = (s.off > 0.0) == (r.off > 0.0)
        if s.verdict is Verdict.WRONG and r.verdict is Verdict.WRONG and same:
            notes.append("both miss to the same side, so the truth may share the blame")
    return notes


def compare(
    serac: Rows, ravaflow: Rows, serac_time_s: float | None, ravaflow_time_s: float | None
) -> Comparison:
    """Steps 1 and 2 and the recommendation, for one version of serac.

    The times are processor seconds of H at 15 m with one output at the end, both on the same
    machine and not emulated. None: not known.
    """
    judged: dict[tuple[str, int], tuple[Judgement, Judgement]] = {
        (case.name, dx): (
            judge(case, dx, serac, "serac"),
            judge(case, dx, ravaflow, "r.avaflow"),
        )
        for case in CASES.values()
        if case.family != "H"
        for dx in case.scored_m
    }
    banks: dict[str, set[str]] = {"serac": set(), "r.avaflow": set()}
    good_banks: set[str] = set()
    for (name, dx), (s, r) in judged.items():
        if CASES[name].family == "B":
            at = f"{CASES[name].width_m:g}/{dx}"
            if s.verdict is Verdict.WRONG:
                banks["serac"].add(at)
            if r.verdict is Verdict.WRONG:
                banks["r.avaflow"].add(at)
            if r.verdict is Verdict.RIGHT:
                good_banks.add(at)
    lines = tuple(
        Line(
            CASES[name],
            dx,
            s,
            r,
            pair_verdict(s.verdict, r.verdict),
            tuple(_notes(CASES[name], dx, s, r, banks)),
        )
        for (name, dx), (s, r) in judged.items()
    )
    turning = [line for line in lines if line.case.family in "CG" and line.dx == 30]
    turns_badly: set[Program] = set()
    if any(line.serac.verdict is Verdict.WRONG for line in turning):
        turns_badly.add("serac")
    if any(line.ravaflow.verdict is Verdict.WRONG for line in turning):
        turns_badly.add("r.avaflow")
    winding, why = winding_valley(serac, ravaflow, frozenset(turns_badly))
    advice, remarks = _advise(
        lines, winding, serac, ravaflow, good_banks, serac_time_s, ravaflow_time_s
    )
    return Comparison(lines, winding, why, advice, remarks, _printed(serac, ravaflow))


def _printed(serac: Rows, ravaflow: Rows) -> tuple[str, ...]:
    """C and D at the sizes without a verdict, and every reading of H. F says all three itself."""
    out = []
    programs: tuple[tuple[Program, Rows], ...] = (("serac", serac), ("r.avaflow", ravaflow))
    for case in CASES.values():
        for dx in case.cells_m:
            for program, rows in programs:
                if case.family in ("C", "D") and dx not in case.scored_m:
                    said = _judge(case, dx, rows, program).why
                elif case.family == "H":
                    reading = rows.get(f"H-{dx}m", NOT_RUN)
                    said = ", ".join(
                        f"{k} {'none' if v is None else f'{v:.1f}'}"
                        for k, v in reading.values.items()
                    )
                    said = said or reading.status.value
                else:
                    continue
                out.append(f"{case.name} at {dx} m, {program}, no verdict: {said}")
    return tuple(out)


def _same_along_the_grid(serac: Rows, ravaflow: Rows, dx: int) -> bool:
    """Whether the two arrive together in G at 0 degrees, within 10 % of their mean."""
    a, b = (rows[f"G-0-{dx}m"].values["arrival"] for rows in (serac, ravaflow))
    return a is not None and b is not None and abs(a - b) <= ARRIVAL_LIMIT * (a + b) / 2.0


def _advise(
    lines: tuple[Line, ...],
    winding: Winding,
    serac: Rows,
    ravaflow: Rows,
    good_banks: set[str],
    serac_time_s: float | None,
    ravaflow_time_s: float | None,
) -> tuple[Advice, tuple[str, ...]]:
    def failed(rows: Rows, sizes: tuple[int, ...]) -> list[str]:
        return [
            case.name
            for case in CASES.values()
            if any(
                rows.get(run.name, NOT_RUN).status is not Status.OK
                for dx in sizes
                if dx in case.cells_m
                for run in runs_of(case, dx)
            )
        ]

    for name, rows in (("r.avaflow", ravaflow), ("serac", serac)):
        at_30 = failed(rows, (30,))
        if len(at_30) > 3:
            return Advice.NOT_DONE, (f"{name} failed at 30 m in {', '.join(at_30)}",)
    serac_failed, ravaflow_failed = (failed(rows, (60, 30, 15)) for rows in (serac, ravaflow))
    counted = [line for line in lines if line.case.name != "D3"]
    better = any(
        line.pair is Pair.SERAC_WRONG
        and (
            line.case.family in "CD"
            or (line.case.family == "G" and _same_along_the_grid(serac, ravaflow, line.dx))
        )
        for line in counted
    )
    as_good = (
        all(
            line.ravaflow.verdict is Verdict.RIGHT or line.ravaflow.excused
            for line in counted
            if line.serac.verdict is Verdict.RIGHT
        )
        and winding is not Winding.RAVAFLOW_WRONG
        and not ravaflow_failed
    )
    remarks: list[str] = []
    if serac_failed:
        remarks.append(f"serac failed in {', '.join(serac_failed)}")
    if as_good and not better:
        ahead = sorted({ln.case.name for ln in lines if ln.pair is Pair.SERAC_WRONG})
        ahead += ["H"] if winding is Winding.SERAC_WRONG else []
        if ahead:
            remarks.append(f"r.avaflow is better in {', '.join(ahead)}, which does not decide")
        elif not serac_failed:
            remarks.append("r.avaflow is as good and no better")
    if serac_time_s is None or ravaflow_time_s is None:
        return Advice.NONE, (*remarks, "the time is not known, so nothing is recommended")
    if as_good and better:
        if ravaflow_time_s <= 10.0 * serac_time_s:
            return Advice.DROP, tuple(remarks)
        return Advice.REFERENCE, (*remarks, "only the time of r.avaflow is too long")

    def own_fault(line: Line) -> bool:
        """Not already counted as bad banks."""
        if line.case.family not in ("C", "D"):
            return True
        return f"{line.case.width_m:g}/{line.dx}" in good_banks

    families = {
        line.case.family
        for line in counted
        if line.pair is Pair.RAVAFLOW_WRONG and line.case.family in "ABCDF" and own_fault(line)
    }
    if len(families) >= 2:
        found = f"r.avaflow is wrong where serac is right in {', '.join(sorted(families))}"
        if not better and winding is not Winding.SERAC_WRONG and not serac_failed:
            return Advice.KEEP, (*remarks, found)
        remarks.append(f"{found}, but serac is wrong or failed elsewhere")
    return Advice.NONE, tuple(remarks)
