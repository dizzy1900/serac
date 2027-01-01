"""Whether four faults of solver v0.7.0 can be mended: the experiments and the candidates.

Writes small files into a work folder; `scripts/runout_solver_mend_report.py` makes
`reports/runout/solver_mend_v<solver version>.json` of them. The plan, with every definition and
limit, is `reports/runout/SOLVER_MEND_PLAN.md`; it was committed before this program existed.

**Every bed here is made up. No Langtang arrival or reach is read or used**, no run is made on the
corridor or on an event of the benchmark, and the solver's own files are not changed. A "switch"
takes one rule of the step away for the length of a run (`serac.models.runout.solver_mend`). It is
not r.avaflow. An AI agent wrote this, and no person has reviewed it.

    nice -n 19 python scripts/runout_solver_mend.py run --work DIR [--workers 2] [--only PART]

`run` skips the jobs already in DIR, so it can be stopped and started again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_independent_1d as independent  # noqa: E402
import runout_l2_evidence as ev  # noqa: E402
import test_runout_solver_acceptance as acceptance  # noqa: E402

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402
from serac.models.runout.solver_mend import switched  # noqa: E402

F64 = NDArray[np.float64]
CELLS_M = (60.0, 30.0, 15.0, 7.5)
SWITCH_CELLS_M = (60.0, 30.0, 15.0)
"""Cells for the switches on pools and drops: the reference step is slow at 7.5 m there."""
V070 = "v0.7.0"
"""The name of a run with no switch: the compiled step, as it ships."""


# -- what is switched for a run --------------------------------------------------------------------


@contextmanager
def bed_rule(rule: str) -> Iterator[None]:
    """The ground on cells by another rule than the mean: its value at the cell centre (`centre`)
    or the highest ground in the cell (`tops`). This is not a change of the solver."""
    if rule == "mean":
        yield
        return
    cells_of, cell_means = ae.cells_of, ev.cell_means

    def row_cells(row: ae.Row, dx: float, *, tops: bool = False) -> tuple[F64, F64, F64, F64]:
        x, bed, h, q = cells_of(row, dx, tops=rule == "tops")
        return x, (row.ground(x) if rule == "centre" else bed), h, q

    def means(ground: Any, length: float, dx: float) -> tuple[F64, F64]:
        x, _ = cell_means(ground, length, dx)
        if rule == "centre":
            return x, ground(x)
        fine = max(4, round(dx / 3.75) * 4)
        points = (np.arange(x.size * fine) + 0.5) * dx / fine
        return x, ground(points).reshape(x.size, fine).max(axis=1)

    with mock.patch.object(ae, "cells_of", row_cells), mock.patch.object(ev, "cell_means", means):
        yield


@contextmanager
def setting(
    switches: list[str], rule: str = "mean", threshold: float | None = None
) -> Iterator[None]:
    """A run as named: no switch is the compiled v0.7.0, any switch the reference step with it."""
    with ExitStack() as stack:
        if switches:
            stack.enter_context(switched(*switches))
        stack.enter_context(bed_rule(rule))
        if threshold is not None:
            stack.enter_context(mock.patch.object(ae, "THRESHOLD_M", threshold))
        yield


# -- P: the pass -----------------------------------------------------------------------------------

PASS_T_END_S = 400.0
PASS_READ_S = 100.0
"""When the volume beyond the crest is read. The first surge is over on every bed by then."""


def pass_row(name: str, share: float, mu: float | None, xi: float | None) -> tuple[ae.Row, float]:
    """The bed of the evidence page, and where its crest is. `share` 0 is the level control."""
    beyond = ae.CLIMBS[name][-1]
    row = ae.pass_bed(name, share if share > 0.0 else 0.5)
    crest = row.station - beyond
    if share == 0.0:
        row = replace(row, ground=lambda x: 0.0 * x)
    if mu is not None and xi is not None:
        row = replace(row, mu=mu, xi=xi)
    return replace(row, give_up_s=PASS_T_END_S), crest


def run_pass(
    name: str,
    share: float,
    dx: float,
    scheme: str,
    switches: list[str],
    mu: float | None = None,
    xi: float | None = None,
) -> dict[str, Any]:
    """Arrival 1,000 m beyond the crest, and the flow beyond the crest after 100 s, which does
    not depend on a threshold. Also how far the 0.5 m front and the wet tip are then."""
    row, crest = pass_row(name, share, mu, xi)
    x, bed, h, q = ae.cells_of(row, dx)
    watch = ae.Slab(x, dx, row.station)
    read: dict[str, Any] = {}

    def see(t: float, depth: F64) -> None:
        watch.see(t, depth)
        if not read and t >= PASS_READ_S:
            past = x > crest
            deep, wet = x[past & (depth > ae.THRESHOLD_M)], x[past & (depth > 1e-3)]
            read["beyond_the_crest_m2"] = float(depth[past].sum() * dx)
            read["front_0.5_m_past_the_crest_m"] = float(deep.max() - crest) if deep.size else None
            read["tip_past_the_crest_m"] = float(wet.max() - crest) if wet.size else None

    def done() -> bool:
        return bool(read) and watch.arrival is not None

    if scheme == "reference":
        ground, h, q = independent.between_walls(bed, h, q)
        t = 0.0
        with mock.patch.object(independent, "XI", row.xi):
            while t < row.give_up_s and not done():
                fastest = float(np.max(np.abs(independent.velocity(h, q)) + np.sqrt(GRAVITY * h)))
                dt = min(0.2 * dx / max(fastest, 1e-9), 5.0)
                h1, q1 = independent.advance(h, q, ground, dx, dt, row.mu)
                h2, q2 = independent.advance(h1, q1, ground, dx, dt, row.mu)
                h, q, t = (h + h2) / 2.0, (q + q2) / 2.0, t + dt
                see(t, h[2:-2])
    else:
        rows = np.ones((3, 1))

        def probe(t: float, dt: float, depth: F64, u: F64, v: F64) -> None:
            see(t, depth[1])
            if done():
                raise ae.Arrived

        with setting(switches), suppress(ae.Arrived):
            ae.march(
                bed * rows, h * rows, t_end=row.give_up_s, dx=dx, probe=probe, hu=q * rows,
                mu=row.mu, xi=row.xi,
            )  # fmt: skip
    return {"arrival_s": watch.arrival} | read


# -- W: the pools ----------------------------------------------------------------------------------

POOL = ev.POOL_2
POOL_STATION_M = ev.POOL_HOLLOWS_M[1]
"""The station that the evidence page took."""


def run_pool(
    name: str,
    dx: float,
    scheme: str,
    switches: list[str],
    rule: str = "mean",
    threshold: float | None = None,
    wave: list[float] | None = None,
) -> dict[str, Any]:
    """The floor of the pool tests along the grid, read at the hollow 105 m below the test's
    station by the rule of the evidence page. `wave` is another height and wavelength for the
    floor, read at its own hollow nearest to that place."""
    station, floors = POOL_STATION_M, {}
    if wave is not None:
        station, floors = hollow_near(POOL_STATION_M, wave[1]), {name: (wave[0], wave[1])}
    with setting(switches, rule, threshold), mock.patch.dict(ev.pools.BEDS, floors):
        if scheme == "reference":
            found = ev.run_pool_reference(name, dx, [station])
        else:
            found = ev.run_pools(name, dx, [station], diagonal=False)
    return {"arrival_s": found["arrival_s"][0], "station_m": station}


def hollow_near(place: float, wavelength: float) -> float:
    """The lowest point of a pool of `ev.pools.floor` nearest to `place`. The waves of the pool
    tests all have the same steepness, so the hollow is at the same phase of every wavelength:
    where the slope of the wave equals the fall of the floor and the floor curves upwards."""
    height = WAVE_STEEPNESS * wavelength
    phase = -math.acos(ev.pools.FALL * wavelength / (2.0 * math.pi * height)) / (2.0 * math.pi)
    return wavelength * (round(place / wavelength - phase) + phase)


WAVE_STEEPNESS = 3.0 / 400.0
"""Height over wavelength of the floor "3 m, 400 m"."""


# -- D: the drops ----------------------------------------------------------------------------------

FLIGHT_NAMES = (*acceptance.FLIGHTS, *acceptance.OTHER_FLIGHTS)


@contextmanager
def ramp_times(factor: float) -> Iterator[None]:
    """Every flight with its ramp `factor` times as long: the reference's own choice at a drop."""
    flights = {
        name: ((drop, spacing, ramp * factor, station, mu), t)
        for name, ((drop, spacing, ramp, station, mu), t) in acceptance.FLIGHTS.items()
    }
    others = {
        name: (drop, spacing, ramp * factor, station, mu)
        for name, (drop, spacing, ramp, station, mu) in acceptance.OTHER_FLIGHTS.items()
    }
    with (
        mock.patch.dict(acceptance.FLIGHTS, flights),
        mock.patch.dict(acceptance.OTHER_FLIGHTS, others),
    ):
        yield


def run_flight(
    name: str,
    dx: float,
    scheme: str,
    switches: list[str],
    rule: str = "mean",
    offset: float = 0.0,
    ramp: float = 1.0,
    even: bool = False,
) -> dict[str, Any]:
    """Level floors joined by drops, or with `even` the even slope of the same fall."""
    with ramp_times(ramp):
        row = ae.even_bed(name) if even else ae.flight_bed(name, offset * dx)
        with setting(switches, rule):
            found = ae.reference_row(row, dx) if scheme == "reference" else ae.solver_row(row, dx)
    return {"arrival_s": found["arrival_s"]}


# -- S: the slab beside a drop ---------------------------------------------------------------------


def run_trap(
    height: float,
    slope: float,
    mu: float,
    offset: float,
    slabs: int,
    switches: list[str],
    rule: str = "mean",
) -> dict[str, Any]:
    """`ev.run_slab_trap`: what collects in a trough below a drop next to a slab at rest, at 7.5,
    60 and 30 m cells. `offset` moves the drop, in metres."""
    with setting(switches, rule):
        found = ev.run_slab_trap(height, slope, mu, offset, slabs)
    beds = found["beds"]
    return {
        where.split()[-2] + " m": {
            run.split()[-2]: round(values["in_the_trough_m2"], 2)
            for run, values in bed["runs"].items()
        }
        | {"drop_at_m": bed["drop_at_m"]}
        for where, bed in beds.items()
    }


def run_trap_on_a_face(
    dx: float, height: float, clear: float, rule: str = "mean"
) -> dict[str, Any]:
    """The slab of the tests with a drop `clear` metres below its lower edge, the edge and the
    brink both on cell faces of the `dx` grid or both moved by `shift` of a cell.

    This takes apart what a coarse cell does: with everything on faces no cell holds the slab's
    edge together with the top of the drop."""
    slope, mu = 0.2, 0.3
    length = ev.slab_length(height, slope, mu)
    ground = ev.slab_ground(slope, length)
    found = {}
    for shift in (0.0, 0.25, 0.5, 0.75):
        edge = ev.SLAB_TO_M + shift * dx
        at = edge + clear
        bed = ev.trapped(ground, at)

        def depth(x: F64, cell: float, edge: float = edge) -> F64:
            return np.asarray(height * ev.covered(x, cell, edge - 600.0, edge))

        with setting([], rule):
            x, _ = ev.cell_means(bed, length, dx)
            result = ev.rest_run(bed, length, depth, dx, mu, "solver", 1.0)
        h = np.zeros(x.size)
        if result["first_x_m"] is not None:
            start = int(np.searchsorted(x, result["first_x_m"] - 1e-6))
            h[start : start + len(result["at_the_end_m"])] = result["at_the_end_m"]
        found[f"{shift:g}"] = round(ev.in_the_trough(x, h, dx, at), 2)
    return {"in_the_trough_m2_by_shift_of_a_cell": found}


# -- the valley ------------------------------------------------------------------------------------


def run_valley(order: str, friction: str, dx: float, switches: list[str]) -> dict[str, Any]:
    with setting(switches):
        found: dict[str, Any] = ev.run_valley(order, friction, "solver", dx)
    return found


# -- jobs ------------------------------------------------------------------------------------------

JOBS: dict[str, Any] = {
    "pass": run_pass,
    "pool": run_pool,
    "flight": run_flight,
    "trap": run_trap,
    "trap on a face": run_trap_on_a_face,
    "valley": run_valley,
}
Job = tuple[str, str, str]


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def key_of(this: Job) -> str:
    return hashlib.sha256(f"{this[1]} {this[2]}".encode()).hexdigest()[:20]


PASS_NAMES = ("even 10%", "even 20%", "run-up")
NEAR_THE_TOP = (1.05, 1.1, 1.15)
PASS_SHARES = (0.0, 0.5, *NEAR_THE_TOP, 1.2)
REFERENCE_M = (7.5, 3.75, 1.875, 0.9375)
CAUSES = (["plain"], ["no cosine"], ["dry 0.005"], ["dry 0.001"], ["dry 0.0001"],
          ["no cosine", "dry 0.001"])  # fmt: skip
"""Found in the first look: the cosine and the dry depth. Run on every pass bed."""
RULES_P = (["no lift"], ["no toll"], ["toll always"], ["no slope part"], ["all slope"],
           ["no pressure left out"], ["first order"], ["gravity before"])  # fmt: skip
"""P2 to P4 of the plan, on the beds at 1.05 and 1.15 of the head."""
PASS_FRICTIONS = ((0.005, 3.0e4), (0.02, 1.0e4), (0.02, 2000.0), (0.05, 1000.0), (0.1, 500.0))
"""Added after the plan (P6). The first two are of the evidence page; the others are thicker."""
PASS_FRICTION_SHARES = (0.5, 0.8, 1.0)


def passes() -> Iterator[Job]:
    for name in PASS_NAMES:
        for share in PASS_SHARES:
            for dx in REFERENCE_M:
                yield job(
                    "P", "pass", name=name, share=share, dx=dx, scheme="reference", switches=[]
                )
            for dx in (*CELLS_M, 3.75):
                yield job("P", "pass", name=name, share=share, dx=dx, scheme="solver", switches=[])
            for switches in CAUSES:
                for dx in CELLS_M:
                    yield job("P", "pass", name=name, share=share, dx=dx, scheme="solver",
                              switches=switches)  # fmt: skip
        for share in (1.05, 1.15):
            for switches in RULES_P:
                for dx in CELLS_M:
                    yield job("P", "pass", name=name, share=share, dx=dx, scheme="solver",
                              switches=switches)  # fmt: skip
    for name in PASS_NAMES[:2]:
        for mu, xi in PASS_FRICTIONS:
            for share in PASS_FRICTION_SHARES:
                for dx in (7.5, 3.75):
                    yield job("P6", "pass", name=name, share=share, dx=dx, scheme="reference",
                              switches=[], mu=mu, xi=xi)  # fmt: skip
                for switches in ([], ["dry 0.001"], ["no cosine", "dry 0.001"]):
                    for dx in CELLS_M:
                        yield job("P6", "pass", name=name, share=share, dx=dx, scheme="solver",
                                  switches=switches, mu=mu, xi=xi)  # fmt: skip


RULES_W = (["plain"], ["dry 0.001"], ["no cosine"], ["no lift"], ["no toll"], ["no slope part"],
           ["all slope"], ["first order"], ["no pressure left out"], ["no bare step"],
           ["no fall gain"], ["whole fall gain"], ["velocity slopes"])  # fmt: skip
THRESHOLDS_M = (0.1, 0.3, 1.0)


def pools() -> Iterator[Job]:
    for name in (POOL, "no waves"):
        for dx in (7.5, 3.75, 1.875):
            yield job("W", "pool", name=name, dx=dx, scheme="reference", switches=[])
        for dx in CELLS_M:
            yield job("W", "pool", name=name, dx=dx, scheme="solver", switches=[])
    for dx in SWITCH_CELLS_M:
        for switches in RULES_W:
            yield job("W", "pool", name=POOL, dx=dx, scheme="solver", switches=switches)
        for rule in ("tops", "centre"):
            yield job("W", "pool", name=POOL, dx=dx, scheme="solver", switches=[], rule=rule)
        for threshold in THRESHOLDS_M:
            yield job(
                "W", "pool", name=POOL, dx=dx, scheme="solver", switches=[], threshold=threshold
            )
    for threshold in THRESHOLDS_M:
        yield job(
            "W", "pool", name=POOL, dx=3.75, scheme="reference", switches=[], threshold=threshold
        )


FLIGHTS_TAKEN_APART = ("60 m every 600 m", "12 m every 600 m")
"""The two drop beds on which every switch is tried: a high drop and a low one."""
OFFSETS = tuple(k / 8.0 for k in range(8))
CANDIDATES_D = (["no fall gain"],)


def flights() -> Iterator[Job]:
    for name in FLIGHT_NAMES:
        for even in (False, True):
            for dx in (7.5, 3.75):
                yield job(
                    "D", "flight", name=name, dx=dx, scheme="reference", switches=[], even=even
                )
            for dx in CELLS_M:
                yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=[], even=even)
                for switches in CANDIDATES_D:
                    yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=switches,
                              even=even)  # fmt: skip
        for dx in SWITCH_CELLS_M:
            for rule in ("tops", "centre"):
                yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=[], rule=rule)
                yield job("D", "flight", name=name, dx=dx, scheme="solver",
                          switches=["no fall gain"], rule=rule)  # fmt: skip
        for factor in (0.5, 2.0):
            yield job(
                "D", "flight", name=name, dx=3.75, scheme="reference", switches=[], ramp=factor
            )
    for name in FLIGHTS_TAKEN_APART:
        for dx in SWITCH_CELLS_M:
            for switches in RULES_W:
                yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=switches)
        for dx in (60.0, 30.0):
            for offset in OFFSETS:
                for switches in ([], ["no fall gain"]):
                    yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=switches,
                              offset=offset)  # fmt: skip
                for rule in ("tops", "centre"):
                    yield job("D", "flight", name=name, dx=dx, scheme="solver", switches=[],
                              offset=offset, rule=rule)  # fmt: skip


def slabs() -> Iterator[Job]:
    for height, slope, mu, offset, count in ev.SLAB_TRAPS:
        for rule in ("mean", "centre", "tops"):
            yield job("S", "trap", height=height, slope=slope, mu=mu, offset=offset, slabs=count,
                      switches=[], rule=rule)  # fmt: skip
    for dx in (60.0, 30.0, 7.5):
        for clear in (0.0, 15.0, 45.0, 60.0, 120.0):
            for rule in ("mean", "centre", "tops") if dx > 7.5 else ("mean",):
                yield job("S", "trap on a face", dx=dx, height=5.0, clear=clear, rule=rule)


def valleys() -> Iterator[Job]:
    for order in ev.VALLEY_ORDERS:
        for friction in ev.VALLEY_FRICTION:
            for dx in (60.0, 30.0):
                for switches in (
                    [],
                    ["no fall gain"],
                    ["dry 0.001"],
                    ["no fall gain", "dry 0.001"],
                ):
                    yield job("valley", "valley", order=order, friction=friction, dx=dx,
                              switches=switches)  # fmt: skip


SCALED_WAVES = ((200.0, (30.0, 15.0, 7.5)), (400.0, CELLS_M), (800.0, (120.0, 60.0, 30.0, 15.0)))
"""Added after the plan (W5): the same floor at half and at twice the size, at the cell sizes
that give as many cells to a wave."""


def scaled_pools() -> Iterator[Job]:
    for wavelength, cells in SCALED_WAVES:
        wave = [WAVE_STEEPNESS * wavelength, wavelength]
        name = f"{wave[0]:g} m, {wavelength:g} m, same steepness"
        for dx in (7.5, 3.75):
            yield job("W2", "pool", name=name, dx=dx, scheme="reference", switches=[], wave=wave)
        for dx in cells:
            yield job("W2", "pool", name=name, dx=dx, scheme="solver", switches=[], wave=wave)


PARTS = {"W2": scaled_pools, "P": passes, "W": pools, "D": flights, "S": slabs, "valley": valleys}


def every_job(only: str | None = None) -> list[Job]:
    found: dict[str, Job] = {}
    for part, jobs in PARTS.items():
        if only is None or part == only:
            for this in jobs():
                found.setdefault(key_of(this), this)
    return list(found.values())


def carry_out(this: Job) -> tuple[Job, dict[str, Any], float]:
    started = time.process_time()
    try:
        result = JOBS[this[1]](**json.loads(this[2]))
    except Exception as error:  # a switch can break a run; that is a result, and it is kept
        result = {"failed": f"{type(error).__name__}: {error}"}
    return this, result, time.process_time() - started


def run(work: Path, workers: int, only: str | None) -> int:
    work.mkdir(parents=True, exist_ok=True)
    waiting = [this for this in every_job(only) if not (work / f"{key_of(this)}.json").exists()]
    # the longest last, so that a run that is cut off has the most jobs done
    waiting.sort(key=lambda this: -float(json.loads(this[2]).get("dx", 7.5)))
    done = 0
    with Pool(workers) as pool:
        for this, result, seconds in pool.imap_unordered(carry_out, waiting):
            record = {
                "part": this[0], "kind": this[1], "options": json.loads(this[2]),
                "result": result, "processor_s": round(seconds, 1),
                "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
            }  # fmt: skip
            path = work / f"{key_of(this)}.json"
            path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
            done += 1
            sys.stdout.write(f"{done}/{len(waiting)} {this[1]} {this[2][:120]} {seconds:.0f} s\n")
            sys.stdout.flush()
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "list"])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", choices=list(PARTS))
    options = parser.parse_args()
    if options.command == "list":
        waiting = every_job(options.only)
        left = [t for t in waiting if not (options.work / f"{key_of(t)}.json").exists()]
        sys.stdout.write(f"{len(waiting)} jobs, {len(left)} of them not yet run\n")
        return
    sys.stdout.write(f"{run(options.work, options.workers, options.only)} jobs run\n")


if __name__ == "__main__":
    main()
