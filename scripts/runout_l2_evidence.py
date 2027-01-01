"""Evidence for question Q5: the solver faults whose effect on arrival could not be measured.

Writes `reports/runout/l2_evidence_v<solver version>.json`. The plan, with every definition and
what counts as a broken bound, is `reports/runout/L2_EVIDENCE_PLAN.md`; it was committed before
this program made a run. The lists of beds below were committed before the runs as well.

**Every bed here is made up. No Langtang arrival or reach is read or used**, no run is made on the
corridor or on an event of the benchmark, and the solver is not changed. It is not r.avaflow.

    nice -n 19 python scripts/runout_l2_evidence.py run --work DIR [--workers 2] [--only PART]
    python scripts/runout_l2_evidence.py write --work DIR

`run` leaves one small file per job in DIR and skips those already there, so it can be stopped and
started again. Some jobs are known only once others are done (a station chosen from the reference,
a fault's size put into the reference), so `run` goes round until nothing is left.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext, suppress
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
from test_runout_solver_acceptance import staircase  # noqa: E402
from test_runout_solver_channels import adverse_run_up  # noqa: E402
from tests.unit.models import test_runout_solver_pools as pools  # noqa: E402

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402

F64 = NDArray[np.float64]
GRIDS_M = (60.0, 30.0)
FINE_M = 7.5
"""Cells of this solver as its own reference (the second way of the plan)."""
FINER_M = 3.75
"""Its own check, for bodies at rest, where the independent scheme cannot be the reference."""
FINE_CHANNEL_M = 15.0
"""The same where the bed is a two-dimensional channel."""
REFERENCE_M = (3.75, 7.5)
ARRIVAL_AREA_M2 = ae.THRESHOLD_M * ae.SLAB_M
"""Flow per metre of width that an arrival needs: 0.5 m over 60 m."""
HALF_HOUR_S = 1800.0
SIX_HOURS_S = 21600.0
RECORD = f"reports/runout/l2_evidence_v{SOLVER_VERSION}.json"


# -- the three outcomes of the plan ----------------------------------------------------------------


def outcome(whole: float, fault: float, nothing: float) -> str:
    """`adds`, `bounded only by the rest` or `hidden`, for one estimate of the fault's part.

    `whole` is E, `fault` is F, and the rest is E - F. `nothing` is z: what counts as zero.
    """
    rest = whole - fault
    if abs(fault) <= nothing or abs(rest) <= nothing or fault * rest > 0.0:
        return "adds"
    return "hidden" if abs(fault) > abs(whole) + nothing else "bounded only by the rest"


def hidden_by(whole: float, fault: float) -> float:
    """By how much the whole error understates the fault's part; zero if it does not."""
    return max(0.0, abs(fault) - abs(whole))


# -- runs along the grid ---------------------------------------------------------------------------


def climb_row(
    *,
    slope: float,
    depth: float,
    speed: float,
    mu: float = ae.SMOOTH["mu"],
    xi: float = ae.SMOOTH["xi"],
    share: float = 0.5,
    low: float = 600.0,
    high: float = 1500.0,
    toe: float = 1800.0,
    beyond: float = 1000.0,
) -> ae.Row:
    """`ae.pass_bed` for any block, slope and friction. The pass is at `share` of the head the
    block would have without friction."""
    rise = share * (depth + speed**2 / (2.0 * GRAVITY))
    station = toe + rise / slope + beyond
    return ae.Row(
        lambda x: np.clip((x - toe) * slope, 0.0, rise),
        60.0 * math.ceil((station + 600.0) / 60.0),
        ((low, high, depth, speed),),
        station,
        mu,
        xi,
        400.0,
    )


def boosted(row: ae.Row, surplus: float) -> ae.Row:
    """The same water with `surplus` times its total energy more, as speed. Heights count from the
    lowest ground of the bed, as in the tests that measure the energy."""
    x = np.linspace(0.0, row.length, 2001)
    floor = float(row.ground(x).min())
    blocks = []
    for low, high, depth, speed in row.blocks:
        height = float(row.ground(np.array([(low + high) / 2.0]))[0]) - floor
        energy = speed**2 / 2.0 + GRAVITY * (height + depth / 2.0)
        blocks.append((low, high, depth, math.sqrt(max(speed**2 + 2.0 * surplus * energy, 0.0))))
    return replace(row, blocks=tuple(blocks))


def row_of(spec: dict[str, Any]) -> ae.Row:
    """The bed and water a job names. `level` takes the climb away, `boost` and `head` put the
    size of a fault into the water: more energy, or a share of its velocity head."""
    kind = spec["bed"]
    if kind == "pass":
        row = ae.pass_bed(spec["name"], spec.get("share", 0.5))
        row = replace(row, give_up_s=1000.0 if spec["name"] == "slow" else 400.0)
    elif kind == "sweep":
        row = climb_row(**spec["args"])
    elif kind == "step":
        row = ae.step_bed()
    elif kind == "slanted":
        climb = (500.0, 1500.0, 5.0, 30.0, 2000.0, spec.get("slope", 0.1), 1000.0)
        with mock.patch.dict(ae.CLIMBS, {"run-up": climb}):
            row = ae.slanted("run-up", spec["drawn"], spec.get("share", 0.5))
    elif kind == "fast cliff":
        row = ae.fast_cliff_bed(spec.get("over", 0.0))
        ((low, high, _, speed),) = row.blocks
        row = replace(row, blocks=((low, high, spec.get("depth", 5.0), speed),))
    else:
        raise KeyError(kind)
    if spec.get("level"):
        row = replace(row, ground=lambda x: 0.0 * x)
    if spec.get("boost"):
        row = boosted(row, spec["boost"])
    if spec.get("head"):
        row = replace(
            row, blocks=tuple((a, b, d, u * math.sqrt(spec["head"])) for a, b, d, u in row.blocks)
        )
    return row


def energy_of(h: F64, speed_squared: F64 | float, bed: F64) -> float:
    """Total energy over `rho`, as the tests count it: heights from the zero of the bed."""
    return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())


def run_row(spec: dict[str, Any], scheme: str, dx: float, cosine: bool = True) -> dict[str, Any]:
    """An arrival along the grid. The solver's run also says how far its energy rose."""
    row = row_of(spec)
    if scheme == "reference":
        return ae.reference_row(row, dx)
    x, bed, h, q = ae.cells_of(row, dx)
    rows, watches, energy = np.ones((3, 1)), ae.watches_of(row, x, dx), []
    ground = bed - bed.min()

    def probe(t: float, dt: float, depth: F64, u: F64, v: F64) -> None:
        energy.append(energy_of(depth[1], u[1] ** 2, ground))
        for watch in watches:
            watch.see(t, depth[1])
        if all(watch.arrival is not None for watch in watches):
            raise ae.Arrived

    with nullcontext() if cosine else ae.no_cosine(), suppress(ae.Arrived):
        ae.march(
            bed * rows, h * rows, t_end=row.give_up_s, dx=dx, probe=probe, hu=q * rows,
            mu=row.mu, xi=row.xi,
        )  # fmt: skip
    start = energy_of(h, (q / np.maximum(h, 1e-12)) ** 2, ground)
    rise = max(energy) / start - 1.0 if energy and start > 0.0 else None
    return {"arrival_s": watches[0].arrival, "energy_rise": rise}


@contextmanager
def energy_watch() -> Iterator[dict[str, float]]:
    """While open, every run that `ae.watched` starts also says how far its energy rose."""
    found: dict[str, float] = {}
    real = ae.march

    def wrapped(bed: F64, h0: F64, *, probe: Any = None, **options: Any) -> Any:
        ground = np.where(bed - bed.min() > 400.0, 0.0, bed - bed.min())
        hu, hv = (options.get(k) for k in ("hu", "hv"))
        momentum = (0.0 if hu is None else hu) ** 2 + (0.0 if hv is None else hv) ** 2
        start = energy_of(h0, momentum / np.maximum(h0, 1e-12) ** 2, ground)
        found["energy_rise"] = -1.0

        def both(t: float, dt: float, h: F64, u: F64, v: F64) -> Any:
            rise = energy_of(h, u * u + v * v, ground) / start - 1.0
            found["energy_rise"] = max(found["energy_rise"], rise)
            return probe(t, dt, h, u, v)

        return real(bed, h0, probe=both, **options)

    with mock.patch.object(ae, "march", wrapped):
        yield found


def run_slanted(
    dx: float,
    slope: float = 0.1,
    share: float = 0.5,
    climb: bool = True,
    cosine: bool = True,
) -> dict[str, Any]:
    """Case 31: the run-up in a channel one cell wide at 45 degrees, on a slope of any steepness."""
    climbs = (500.0, 1500.0, 5.0, 30.0, 2000.0, slope, 1000.0)
    with mock.patch.dict(ae.CLIMBS, {"run-up": climbs}), energy_watch() as found:
        result = ae.run_slanted("run-up", dx, share=share, climb=climb, cosine=cosine)
    return {"arrival_s": result["arrival_s"], "energy_rise": found.get("energy_rise")}


def run_diagonal_centroid(dx: float, slope: float = 0.1) -> dict[str, Any]:
    """The test of case 31 at any cell size: the greatest height of the centre of mass over the
    velocity head, in a one-cell channel at 45 degrees."""
    n = round(75 * 60.0 / dx)
    y, x = np.mgrid[:n, :n]
    along = (x + 0.5) * dx * math.sqrt(2.0)
    rise = np.maximum((along - 2000.0) * slope, 0.0)
    h0 = np.where((x == y) & (along > 500.0) & (along < 1500.0), 5.0, 0.0)
    launch = h0 * 30.0 * math.sqrt(0.5)
    _, _, _, heights = ae.march(
        np.where(x == y, rise, rise + 450.0), h0, t_end=100.0, dx=dx, hu=launch, hv=launch,
        probe=lambda t, dt, h, u, v: float((h * rise).sum() / h.sum()), **ae.SMOOTH,
    )  # fmt: skip
    return {"head_reached": max(heights) / (900.0 / (2.0 * GRAVITY))}


def run_tip(dx: float) -> dict[str, Any]:
    """The test of case 30: the height the tip of the run-up reaches on a 10% slope."""
    return {"height_m": adverse_run_up(0.1, dx)}


def run_fast_cliff(
    dx: float, tread: int = 6, depth: float = 5.0, cosine: bool = True
) -> dict[str, Any]:
    """Case 32, `ae.run_fast_cliff` for any tread of the staircase and any depth of the flow."""

    def cut(columns: int) -> tuple[Any, F64, float]:
        channel, a = staircase(tread, 1, columns=columns)
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        return channel, x * math.cos(a) + y * math.sin(a), a

    channel, along, _ = cut(5 * tread)
    top = channel & (along < np.median(along[channel]) + 2.1)
    column = int(np.nonzero(top)[1][np.argmax(along[top])]) % tread
    row = ae.fast_cliff_bed()
    channel, along, a = cut(math.ceil((row.length + 720.0) / dx))
    r, c = np.nonzero(channel & (np.arange(channel.shape[1]) % tread == column))
    ends = np.sort(along[r, c])
    last = ends[ends * dx > ae.FAST_EDGE_M][0]
    top = channel & (along <= last)
    lip = (last + along[channel & ~top].min()) / 2.0
    along = (along - lip) * dx + ae.FAST_EDGE_M
    ((low, _, _, speed),) = row.blocks
    h = np.where(top & (along > low), depth, 0.0)
    watch: list[ae.Watch] = [ae.Line(along, channel, row.station)]
    with nullcontext() if cosine else ae.no_cosine(), energy_watch() as found:
        result = ae.watched(
            np.where(channel, np.where(top, 150.0, 0.0), 450.0), h, dx, watch, row.give_up_s,
            hu=h * speed * math.cos(a), hv=h * speed * math.sin(a), **ae.SMOOTH,
        )  # fmt: skip
    return {"arrival_s": result["arrival_s"], "energy_rise": found.get("energy_rise")}


# -- noise and rounding ----------------------------------------------------------------------------


def run_noise(
    dx: float, froude: float, size: float, seed: int, mu: float, xi: float
) -> dict[str, Any]:
    """Case 33, `ae.run_noise` at any Froude number, size and draw of the noise, and friction."""
    n = round(6600.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    noise = size * np.random.default_rng(seed).uniform(-1.0, 1.0, (8, n))
    h = np.where((x > 600.0) & (x < ae.SURGE_FROM_M), ae.DEPTH + noise, 0.0)
    watch: list[ae.Watch] = [ae.Slab(x, dx, ae.SURGE_FROM_M + 2000.0)]
    result = ae.watched(
        np.zeros(h.shape), h, dx, watch, 1500.0, show=lambda d: np.asarray(d.mean(axis=0)),
        hu=h * froude * ae.CRITICAL_SPEED, mu=mu, xi=xi,
    )  # fmt: skip
    return {"arrival_s": result["arrival_s"]}


SURGE_WIDTHS_M = (0.0, 60.0, 120.0, 240.0)
"""Sides of the squares over which an arrival is read. Zero is one cell."""


def run_rounding(dx: float, slope: float, still: float, size: float) -> dict[str, Any]:
    """Case 34, `ae.run_rounding` on a plane of any steepness with any depth of still water: how
    far noise of `size` metres in the bed moves the arrival, read over squares of several widths.
    The flow has arrived where the water is 0.5 m deeper than it lay."""
    n = round(2400.0 / dx)
    x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(n) + 0.5) * dx)
    plane = (0.3 * (2370.0 - x) + 0.15 * (2370.0 - y)) * slope / math.hypot(0.3, 0.15)
    block = (x > 300) & (x < 720) & (y > 540) & (y < 960)
    h = np.where(block, 8.0, 0.0) + still
    sides = [max(1, round(width / dx)) for width in SURGE_WIDTHS_M]
    t_end = 80.0 * math.sqrt(math.hypot(0.3, 0.15) / slope)

    def mean(d: F64, k: int) -> F64:
        return np.asarray(d.reshape(n // k, k, n // k, k).mean(axis=(1, 3)))

    def arrivals(seed: int) -> list[F64]:
        noise = np.random.default_rng(seed).uniform(-1.0, 1.0, plane.shape) * size
        first = [np.full((n // k, n // k), np.nan) for k in sides]

        def probe(t: float, dt: float, d: F64, u: F64, v: F64) -> None:
            for k, times in zip(sides, first, strict=True):
                times[np.isnan(times) & (mean(d, k) > still + ae.THRESHOLD_M)] = t

        ae.march(plane + noise * (seed > 0), h, t_end=t_end, dx=dx, mu=0.05, xi=1000.0, probe=probe)
        for k, times in zip(sides, first, strict=True):
            times[mean(h, k) > still + ae.THRESHOLD_M] = np.nan
        return first

    plain = arrivals(0)
    shifts: list[list[F64]] = [[] for _ in sides]
    only_one = [0 for _ in sides]
    for seed in range(1, 6):
        for i, (clean, noisy) in enumerate(zip(plain, arrivals(seed), strict=True)):
            both = np.isfinite(clean) & np.isfinite(noisy)
            only_one[i] = max(only_one[i], int((np.isfinite(clean) != np.isfinite(noisy)).sum()))
            shifts[i].append(np.abs(noisy[both] / clean[both] - 1.0))
    by_width = {}
    for width, clean, moved, single in zip(SURGE_WIDTHS_M, plain, shifts, only_one, strict=True):
        every = np.concatenate(moved)
        by_width[f"{width:g}"] = {
            "places_that_arrive": int(np.isfinite(clean).sum()),
            "largest_shift": float(every.max()) if every.size else None,
            "share_moved_by_more_than_1_percent": float((every > 0.01).mean())
            if every.size
            else None,
            "places_that_arrive_in_only_one_of_two_runs": single,
        }
    return {"by_width_m": by_width}


# -- pools in a diagonal channel -------------------------------------------------------------------

POOL_HOLLOWS_M = (2764.5, 3164.5)
"""The lowest points of the floor "3 m, 400 m" either side of the test's station."""
POOL_STATIONS = {
    "the test's station": pools.STATION_M,
    "hollow downstream": POOL_HOLLOWS_M[1],
    "hollow upstream": POOL_HOLLOWS_M[0],
    "1 wave upstream": pools.STATION_M - 400.0,
    "2 waves upstream": pools.STATION_M - 800.0,
    "3 waves upstream": pools.STATION_M - 1200.0,
    "4 waves upstream": pools.STATION_M - 1600.0,
}
"""The candidates of section 6 of the plan, in its order."""


def pool_row(name: str, station: float) -> ae.Row:
    return replace(ae.pool_bed(name), station=station, also=(station, pools.FRONT_M))


def run_pool_reference(name: str, dx: float, stations: list[float]) -> dict[str, Any]:
    """The independent scheme on a floor of the pool tests, read at several stations by the rule
    of `ARRIVAL_EFFECTS.md` for channels and by that of the test, and how deep it ever gets."""
    row = ae.pool_bed(name)
    x, bed, h, q = ae.cells_of(row, dx)
    lines = [ae.Line(x, x > 0.0, station) for station in stations]
    tests = [ae.AnyBeyond(x, station, pools.FRONT_M) for station in stations]
    peak = np.zeros(x.size)

    def see(t: float, depth: F64, momentum: F64) -> bool:
        np.maximum(peak, depth, out=peak)
        for watch in (*lines, *tests):
            watch.see(t, depth)
        return all(watch.arrival is not None for watch in lines)

    independent_march(bed, h, q, dx, row.mu, row.xi, 6000.0, see)
    deep = x[peak > ae.THRESHOLD_M]
    return {
        "arrival_s": [watch.arrival for watch in lines],
        "by_the_rule_of_the_test_s": [watch.arrival for watch in tests],
        "furthest_0.5_m_deep_m": float(deep.max()) if deep.size else None,
        "greatest_depth_within_120_m_of_each_station_m": [
            float(peak[np.abs(x - station) <= 120.0].max()) for station in stations
        ],
        "least_of_the_greatest_depths_within_120_m_m": [
            float(peak[np.abs(x - station) <= 120.0].min()) for station in stations
        ],
    }


def run_pools(
    name: str, dx: float, stations: list[float], moved: float = 0.0, diagonal: bool = True
) -> dict[str, Any]:
    """`ae.run_pools`, read at several stations. Not diagonal: the same floor along the grid."""
    row = ae.pool_bed(name)
    if diagonal:
        channel, along = ae.pool_channel(dx, 2)
        along = along + moved * dx * math.sqrt(2.0)
        ((low, high, depth, _),) = row.blocks
        inside = np.argsort(along[channel], kind="stable")
        line = along[channel][inside]
        bed = row.ground(along) + np.where(channel, 0.0, 150.0)
        h0 = np.where(channel & (along > low) & (along < high), depth, 0.0)

        def show(h: F64) -> F64:
            return np.asarray(h[channel][inside])
    else:
        line, ground, depth0, _ = ae.cells_of(row, dx)
        rows = np.ones((3, 1))
        bed, h0 = ground * rows, depth0 * rows

        def show(h: F64) -> F64:
            return np.asarray(h[1])

    lines: list[ae.Watch] = [ae.Line(line, np.ones(line.size, dtype=bool), s) for s in stations]
    tests: list[ae.Watch] = [ae.AnyBeyond(line, s, pools.FRONT_M) for s in stations]
    ae.watched(bed, h0, dx, [*lines, *tests], row.give_up_s, show=show, mu=row.mu, xi=row.xi)
    return {
        "arrival_s": [watch.arrival for watch in lines],
        "by_the_rule_of_the_test_s": [watch.arrival for watch in tests],
    }


# -- the independent scheme on any bed -------------------------------------------------------------


def independent_march(
    bed: F64,
    h: F64,
    q: F64,
    dx: float,
    mu: float,
    xi: float,
    t_end: float,
    see: Callable[[float, F64, F64], bool] | None = None,
) -> tuple[F64, F64, float]:
    """`runout_independent_1d` between walls until `t_end`, or until `see` says stop."""
    bed, h, q = independent.between_walls(bed, h, q)
    t = 0.0
    with mock.patch.object(independent, "XI", xi):
        while t < t_end:
            fastest = float(np.max(np.abs(independent.velocity(h, q)) + np.sqrt(GRAVITY * h)))
            dt = min(0.2 * dx / max(fastest, 1e-9), 5.0)
            h1, q1 = independent.advance(h, q, bed, dx, dt, mu)
            h2, q2 = independent.advance(h1, q1, bed, dx, dt, mu)
            h, q, t = (h + h2) / 2.0, (q + q2) / 2.0, t + dt
            if see is not None and see(t, h[2:-2], q[2:-2]):
                break
    return h[2:-2], q[2:-2], t


def cell_means(ground: Callable[[F64], F64], length: float, dx: float) -> tuple[F64, F64]:
    """`(x, bed)`: cell centres, and the mean of `ground` over each cell."""
    fine = max(4, round(dx / 3.75) * 4)
    n = round(length / dx)
    x = (np.arange(n) + 0.5) * dx
    return x, ground((np.arange(n * fine) + 0.5) * dx / fine).reshape(n, fine).mean(axis=1)


def covered(x: F64, dx: float, low: float, high: float) -> F64:
    """The share of each cell that lies between `low` and `high`."""
    return np.clip(np.minimum(x + dx / 2, high) - np.maximum(x - dx / 2, low), 0.0, None) / dx


# -- bodies at rest: slabs and layers --------------------------------------------------------------

SLAB_FROM_M, SLAB_TO_M = 900.0, 1500.0
XI_AT_REST = 1000.0
"""`xi` of the slab tests, which leave it at the default of their `march`."""


def front_of(x: F64, h: F64) -> float:
    wet = x[h > 0.02]
    return float(wet.max()) if wet.size else math.nan


def rest_run(
    ground: Callable[[F64], F64],
    length: float,
    depth: Callable[[F64, float], F64],
    dx: float,
    mu: float,
    scheme: str,
    hours: float,
    xi: float = XI_AT_REST,
) -> dict[str, Any]:
    """Water laid at rest, with the solver or the independent scheme. The state after half an hour
    and at the end, so that both the slump and what moves afterwards can be read."""
    x, bed = cell_means(ground, length, dx)
    h0 = depth(x, dx)
    half: list[F64] = []
    if scheme == "independent":

        def see(t: float, h: F64, q: F64) -> bool:
            if t >= HALF_HOUR_S and not half:
                half.append(h.copy())
            return False

        final, _, _ = independent_march(bed, h0, np.zeros(x.size), dx, mu, xi, hours * 3600.0, see)
    else:
        rows = np.ones((3, 1))

        def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
            if t >= HALF_HOUR_S and not half:
                half.append(h[1].copy())

        result, _, _, _ = ae.march(
            bed * rows, h0 * rows, t_end=hours * 3600.0, dx=dx, mu=mu, xi=xi, probe=probe
        )
        final = result.final_depth[1]
    early = half[0] if half else final
    wet = np.flatnonzero(np.maximum(early, final) > 1e-6)
    keep = slice(int(wet.min()), int(wet.max()) + 1) if wet.size else slice(0, 0)

    def centre(h: F64) -> float:
        return float((h * x).sum() / h.sum())

    return {
        "dx": dx,
        "first_x_m": float(x[keep][0]) if wet.size else None,
        "after_half_an_hour_m": [round(float(v), 5) for v in early[keep]],
        "at_the_end_m": [round(float(v), 5) for v in final[keep]],
        "front_at_the_start_m": front_of(x, h0),
        "front_after_half_an_hour_m": front_of(x, early),
        "front_at_the_end_m": front_of(x, final),
        "centre_travel_m": centre(final) - centre(h0),
        "centre_travel_after_half_an_hour_m": centre(final) - centre(early),
        "largest_change_after_half_an_hour_m": float(np.abs(final - early).max()),
        "volume_m2": float(final.sum() * dx),
    }


def slab_ground(slope: float, length: float) -> Callable[[F64], F64]:
    return lambda x: (length - x) * slope


def slab_length(height: float, slope: float, mu: float) -> float:
    """Room for a slump several times as long as `height / (mu - slope)`."""
    return 60.0 * math.ceil((SLAB_TO_M + 600.0 + 6.0 * height / max(mu - slope, 0.02)) / 60.0)


def run_slab(
    height: float, slope: float, mu: float, dx: float, scheme: str, hours: float = 0.5
) -> dict[str, Any]:
    """A slab `height` metres deep laid at rest on a slope that friction holds."""
    length = slab_length(height, slope, mu)
    return rest_run(
        slab_ground(slope, length),
        length,
        lambda x, cell: height * covered(x, cell, SLAB_FROM_M, SLAB_TO_M),
        dx, mu, scheme, hours,
    )  # fmt: skip


def run_layer(
    held: float, mu: float, dx: float, scheme: str = "solver", bumped: bool = False
) -> dict[str, Any]:
    """A layer whose surface is nowhere steeper than `held` times what friction holds, for six
    hours. The slope is 0.4 `mu`. With `bumped`, 2 m of flow at 10 m/s runs into its upper end."""
    slope, length = 0.4 * mu, 6000.0
    taper = held * mu - slope

    def depth(x: F64, cell: float) -> F64:
        return np.clip(taper * np.minimum(x - 900.0, 2400.0 - x), 0.0, 5.0)

    if not bumped:
        return rest_run(slab_ground(slope, length), length, depth, dx, mu, scheme, 6.0)
    x, bed = cell_means(slab_ground(slope, length), length, dx)
    layer, rows, half = depth(x, dx), np.ones((3, 1)), []
    flow = 2.0 * covered(x, dx, 660.0, 900.0)

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        if t >= HALF_HOUR_S and not half:
            half.append(h[1].copy())

    result, _, _, _ = ae.march(
        bed * rows, (layer + flow) * rows, t_end=SIX_HOURS_S, dx=dx, mu=mu, xi=XI_AT_REST,
        hu=flow * 10.0 * rows, probe=probe,
    )  # fmt: skip
    final = result.final_depth[1]
    return {
        "front_at_the_start_m": front_of(x, layer),
        "front_after_half_an_hour_m": front_of(x, half[0]),
        "front_at_the_end_m": front_of(x, final),
        "largest_change_after_half_an_hour_m": float(np.abs(final - half[0]).max()),
    }


TROUGH_M = 60.0
TROUGH_DROP_M = 50.0


def trapped(ground: Callable[[F64], F64], at: float) -> Callable[[F64], F64]:
    """`ground` down to `at`; there a drop of 50 m, a level trough 60 m long, and a wall."""

    def bed(x: F64) -> F64:
        floor = float(ground(np.array([at]))[0]) - TROUGH_DROP_M
        below = np.where(x < at + TROUGH_M, floor, floor + 2.0 * TROUGH_DROP_M)
        return np.where(x < at, ground(x), below)

    return bed


def in_the_trough(x: F64, h: F64, dx: float, at: float) -> float:
    """Flow in the trough, in m2 per metre of width."""
    return float((h * covered(x, dx, at, at + TROUGH_M)).sum() * dx)


def run_slab_trap(
    height: float, slope: float, mu: float, offset: float, slabs: int = 1
) -> dict[str, Any]:
    """A bed built to break the bound of section 5.1: a drop and a trough where the right slump
    ends (`offset` 0), or `offset` metres from there. With several slabs, 240 m long and 120 m
    apart, the trough is below the last. An hour.

    The independent scheme has no rule for water at rest: a slab that friction holds spreads in
    it. So "the right slump" is that of this solver on fine cells, at 7.5 and at 3.75 m."""
    length = slab_length(height, slope, mu)
    ground = slab_ground(slope, length)
    spans = [(SLAB_TO_M - 240.0 - 360.0 * k, SLAB_TO_M - 360.0 * k) for k in range(slabs)]

    def depth(x: F64, cell: float) -> F64:
        return height * sum(covered(x, cell, low, high) for low, high in spans)

    ends = {
        f"this solver at {cell:g} m": rest_run(ground, length, depth, cell, mu, "solver", 0.5)[
            "front_after_half_an_hour_m"
        ]
        for cell in (FINE_M, FINER_M)
    }
    found: dict[str, Any] = {"right_slump_ends_m": ends, "beds": {}}
    for name, end in ends.items():
        at = end + float(name.split()[-2]) / 2.0 + offset
        bed = trapped(ground, at)
        runs = {}
        for scheme, dx in (("solver", FINE_M), ("solver", 60.0), ("solver", 30.0)):
            x, _ = cell_means(bed, length, dx)
            result = rest_run(bed, length, depth, dx, mu, scheme, 1.0)
            first = result["first_x_m"]
            h = np.zeros(x.size)
            if first is not None:
                start = int(np.searchsorted(x, first - 1e-6))
                h[start : start + len(result["at_the_end_m"])] = result["at_the_end_m"]
            runs[f"{scheme} at {dx:g} m"] = {
                "in_the_trough_m2": in_the_trough(x, h, dx, at),
                "arrives": in_the_trough(x, h, dx, at) > ARRIVAL_AREA_M2,
                "still_changing_m": result["largest_change_after_half_an_hour_m"],
            }
        found["beds"][f"drop where the slump ends by {name}"] = {"drop_at_m": at, "runs": runs}
    return found


def run_slab_funnel(dx: float, height: float = 5.0) -> dict[str, Any]:
    """Section 5.1 in two dimensions: the slab 480 m wide above a funnel that narrows to 120 m over
    120 m, then a drop and a trough. The drop is where this solver's slump ends at 7.5 m cells in
    the same funnel with no drop. An hour."""
    slope, mu, length, wide, narrow = 0.2, 0.3, 2400.0, 480.0, 120.0

    def build(cell: float, at: float | None) -> tuple[F64, F64, F64, Any]:
        nx, ny = round(length / cell), round((wide + 240.0) / cell)
        x, y = np.meshgrid((np.arange(nx) + 0.5) * cell, (np.arange(ny) + 0.5) * cell)
        across = np.abs(y - (wide + 240.0) / 2.0)
        half = np.interp(x, [SLAB_TO_M, SLAB_TO_M + 120.0], [wide / 2.0, narrow / 2.0])
        channel = across < half
        ground = (length - x) * slope
        if at is not None:
            floor = (length - at) * slope - TROUGH_DROP_M
            below = np.where(x < at + TROUGH_M, floor, floor + 2.0 * TROUGH_DROP_M)
            ground = np.where(x < at, ground, below)
        h0 = np.where(channel & (x > SLAB_FROM_M) & (x < SLAB_TO_M), height, 0.0)
        return x, np.where(channel, ground, ground + 200.0), h0, channel

    x, bed, h0, channel = build(FINE_M, None)
    result, _, _, _ = ae.march(bed, h0, t_end=HALF_HOUR_S, dx=FINE_M, mu=mu, xi=XI_AT_REST)
    wet = result.final_depth > 0.02
    at = float(x[wet].max()) + FINE_M / 2.0
    x, bed, h0, channel = build(dx, at)
    result, _, _, _ = ae.march(bed, h0, t_end=3600.0, dx=dx, mu=mu, xi=XI_AT_REST)
    trough = channel & (x > at) & (x < at + TROUGH_M)
    area = float(trough.sum()) * dx * dx
    volume = float(result.final_depth[trough].sum()) * dx * dx
    return {
        "right_slump_ends_m": at,
        "mean_depth_in_the_trough_m": volume / area if area else None,
        "in_the_trough_m2_per_metre_of_its_width": volume / narrow,
        "arrives": bool(area and volume / area > ae.THRESHOLD_M),
    }


SURGE_STATIONS_M = (SLAB_TO_M + 150.0, SLAB_TO_M + 600.0)


def run_slab_surge(dx: float, surge: float) -> dict[str, Any]:
    """Step 6 of section 5.1: a flow crosses the slab ten minutes after it was laid. The slab is
    5 m on a 10% slope with `mu` 0.15; the surge, `surge` metres deep at 45 m/s, starts above it.
    Once over the edge as this cell size slumps it, once over the edge as 7.5 m cells slump it,
    laid on the same cells. Beside them, this solver at 7.5 m over its own slump."""
    slope, mu, xi, length = 0.1, 0.15, 1.0e4, 3600.0
    ground = slab_ground(slope, length)

    def slab(x: F64, cell: float) -> F64:
        return 5.0 * covered(x, cell, SLAB_FROM_M, SLAB_TO_M)

    def settled(cell: float, scheme: str) -> tuple[F64, F64, F64]:
        x, bed = cell_means(ground, length, cell)
        if scheme == "independent":
            h, _, _ = independent_march(bed, slab(x, cell), np.zeros(x.size), cell, mu, xi, 600.0)
        else:
            rows = np.ones((3, 1))
            result, _, _, _ = ae.march(
                bed * rows, slab(x, cell) * rows, t_end=600.0, dx=cell, mu=mu, xi=xi
            )
            h = result.final_depth[1]
        return x, bed, h

    def crossed(x: F64, bed: F64, h: F64, cell: float, scheme: str) -> list[float | None]:
        flow = surge * covered(x, cell, 300.0, 700.0)
        watches: list[ae.Watch] = [ae.Slab(x, cell, station) for station in SURGE_STATIONS_M]
        if scheme == "independent":

            def see(t: float, depth: F64, q: F64) -> bool:
                for watch in watches:
                    watch.see(t, depth)
                return all(w.arrival is not None for w in watches)

            independent_march(bed, h + flow, flow * 45.0, cell, mu, xi, 300.0, see)
        else:
            rows = np.ones((3, 1))
            ae.watched(
                bed * rows, (h + flow) * rows, cell, watches, 300.0, show=lambda d: d[1],
                hu=flow * 45.0 * rows, mu=mu, xi=xi,
            )  # fmt: skip
        return [watch.arrival for watch in watches]

    x, bed, own = settled(dx, "solver")
    _, _, fine = settled(FINE_M, "solver")
    k = round(dx / FINE_M)
    right = fine.reshape(-1, k).mean(axis=1)
    fine_x, fine_bed, _ = settled(FINE_M, "solver")
    return {
        "stations_m": list(SURGE_STATIONS_M),
        "over_its_own_slump_s": crossed(x, bed, own, dx, "solver"),
        "over_the_slump_of_7.5_m_cells_s": crossed(x, bed, right, dx, "solver"),
        "this_solver_at_7.5_m_s": crossed(fine_x, fine_bed, fine, FINE_M, "solver"),
        "front_of_its_own_slump_m": front_of(x, own),
        "front_of_the_slump_of_7.5_m_cells_m": front_of(x, right),
    }


# -- the flow that stops ---------------------------------------------------------------------------

STOP_TIMES_S = (1800.0, 3600.0, 7200.0, 14400.0, 21600.0)


def stopped_ground(kind: str, steep: float, brink: float | None = None) -> Callable[[F64], F64]:
    """`ae.run_stopped`: 20% down to `steep`, then 5% for 12 km. `kind` changes the gentler part."""
    end = steep + 12000.0

    def ground(x: F64) -> F64:
        gentle = (end - x) * 0.05
        if kind == "hollow":
            gentle = gentle - 15.0 * np.exp(-(((x - steep - 1500.0) / 600.0) ** 2))
        if kind == "brink at the foot":
            gentle = np.where(x < steep + TROUGH_M, 600.0 - TROUGH_DROP_M, gentle - TROUGH_DROP_M)
        if brink is not None:
            floor = (end - brink) * 0.05 - TROUGH_DROP_M
            below = np.where(x < brink + TROUGH_M, floor, floor + 2.0 * TROUGH_DROP_M)
            gentle = np.where(x < brink, gentle, below)
        return np.where(x < steep, (steep - x) * 0.2 + 600.0, gentle)

    return ground


def run_stopped(
    dx: float, kind: str = "plain", steep: float = 3000.0, mu: float = 0.1, release: float = 20.0
) -> dict[str, Any]:
    """Section 5.2: flow runs off a 20% slope onto a 5% one and stops. Six hours; what still moves,
    what it carries, and whether any ground gets 0.5 m deep after the first half hour.

    `brink at the front` runs the plain bed for half an hour first, and then the same bed with a
    drop and a trough one cell beyond where the deposit ended.
    """
    length, brink = steep + 12000.0, None
    if kind == "brink at the front":
        first = run_stopped(dx, "plain", steep, mu, release)
        brink = first["front_after_half_an_hour_m"] + 1.5 * dx
    ground = stopped_ground(kind, steep, brink)
    x, bed = cell_means(ground, length, dx)
    h0 = release * covered(x, dx, 300.0, 1500.0)
    rows, seen = np.ones((3, 1)), []
    due = list(STOP_TIMES_S)
    stop = {"t": None}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        below_the_foot = x > steep + 2.0 * dx
        if (
            stop["t"] is None
            and float(h[1][below_the_foot].max()) > ae.THRESHOLD_M
            and float(np.abs(u[1][below_the_foot]).max()) == 0.0
        ):
            stop["t"] = t
        if due and t >= due[0]:
            seen.append((due.pop(0), h[1].copy(), u[1].copy()))

    result, _, _, _ = ae.march(
        bed * rows, h0 * rows, t_end=SIX_HOURS_S, dx=dx, mu=mu, xi=500.0, probe=probe
    )
    (_, early, _), (_, final, _) = seen[0], seen[-1]
    below = x > steep + 2.0 * dx
    fresh = (final > ae.THRESHOLD_M) & (early <= ae.THRESHOLD_M)
    film = early[x < steep]
    level = early + bed
    too_steep = np.zeros(x.size, dtype=bool)
    too_steep[:-1] = (level[:-1] - level[1:] > mu * dx) & (early[:-1] > 0.02)
    fastest = []
    for t, h, u in seen:
        cell = int(np.argmax(np.abs(u)))
        fastest.append(
            {
                "after_s": t,
                "speed_m_s": float(np.abs(u[cell])),
                "at_m": float(x[cell]),
                "depth_there_m": float(h[cell]),
                "fastest_below_the_foot_m_s": float(np.abs(u[below]).max()),
            }
        )
    found = {
        "the_deposit_below_the_foot_stops_moving_at_s": stop["t"],
        "front_after_half_an_hour_m": front_of(x, early),
        "front_after_six_hours_m": front_of(x, final),
        "reach_0.5_m_after_half_an_hour_m": float(x[early > 0.5].max()),
        "reach_0.5_m_after_six_hours_m": float(x[final > 0.5].max()),
        "film_on_the_steep_slope_after_half_an_hour_m2": float(film.sum() * dx),
        "of_it_deeper_than_2_cm_m2": float(film[film > 0.02].sum() * dx),
        "water_whose_surface_is_steeper_than_friction_holds_m2": float(early[too_steep].sum() * dx),
        "volume_that_changes_place_after_half_an_hour_m2": float(
            np.abs(final - early).sum() * dx / 2.0
        ),
        "deposit_below_the_foot_equal_at_half_an_hour_and_six_hours": bool(
            np.array_equal(early[below], final[below])
        ),
        "largest_change_below_the_foot_m": float(np.abs(final[below] - early[below]).max()),
        "largest_change_anywhere_m": float(np.abs(final - early).max()),
        "cells_that_pass_0.5_m_after_half_an_hour": int(fresh.sum()),
        "furthest_of_them_m": float(x[fresh].max()) if fresh.any() else None,
        "fastest_cell": fastest,
        "mass_error": result.flags.mass_error_relative,
    }
    if brink is not None:
        found["brink_at_m"] = brink
        found["in_the_trough_after_half_an_hour_m2"] = in_the_trough(x, early, dx, brink)
        found["in_the_trough_after_six_hours_m2"] = in_the_trough(x, final, dx, brink)
    return found


# -- a valley with several faults at once ----------------------------------------------------------

STRETCH_M = 1200.0
HEAD_M = 1200.0
TAIL_M = 600.0
VALLEY_FALL = 0.02
VALLEY_RELEASE = (300.0, 1140.0, 15.0)
VALLEY_FRICTION = {"low": (0.004, 500.0), "high": (0.004, 200.0)}
"""`mu`, `xi`: that of the drop tests, and one that slows the flow. `mu` stays: with 0.01 the
water does not leave the level floors at all."""
VALLEY_ORDERS = ("DSPE", "PDES", "SEDP")
"""D drops of 12 m every 600 m; S a weir 6 m high; P waves of 1.5 m every 240 m; E an even slope.
Every stretch falls 24 m over 1,200 m."""


def stretch(kind: str, s: F64) -> F64:
    """Height above the end of a stretch, `s` metres into it."""
    even = (STRETCH_M - s) * VALLEY_FALL
    if kind == "D":
        into = np.maximum(s % 600.0 - 540.0, 0.0) / 60.0
        return STRETCH_M * VALLEY_FALL - 12.0 * (np.floor(s / 600.0) + into)
    if kind == "S":
        return even + np.where((s >= 540.0) & (s < 660.0), 6.0, 0.0)
    if kind == "P":
        return even + 1.5 * np.sin(2.0 * math.pi * s / 240.0)
    return even


def valley_floor(order: str) -> Callable[[F64], F64]:
    fall = STRETCH_M * VALLEY_FALL
    top = len(order) * fall + TAIL_M * VALLEY_FALL

    def ground(x: F64) -> F64:
        s = x - HEAD_M
        k = np.clip(np.floor(s / STRETCH_M), 0, len(order) - 1).astype(int)
        out = np.full(x.shape, top)
        for i, kind in enumerate(order):
            here = (k == i) & (s >= 0.0) & (s < len(order) * STRETCH_M)
            out = np.where(here, top - (i + 1) * fall + stretch(kind, s - i * STRETCH_M), out)
        tail = s >= len(order) * STRETCH_M
        return np.where(tail, (HEAD_M + len(order) * STRETCH_M + TAIL_M - x) * VALLEY_FALL, out)

    return ground


def valley_length(order: str) -> float:
    return HEAD_M + len(order) * STRETCH_M + TAIL_M


def valley_stations(order: str) -> list[float]:
    """60 m past the end of each stretch, so that none stands on the ramp of a drop."""
    return [HEAD_M + (i + 1) * STRETCH_M + ae.SLAB_M for i in range(len(order))]


def run_valley(
    order: str, friction: str, scheme: str, dx: float, diagonal: bool = False
) -> dict[str, Any]:
    """Section 8: arrivals after each stretch of a made-up valley. Along the grid they are read
    over 60 m; beside them, as `ARRIVAL_EFFECTS.md` reads a channel that is not along the grid."""
    mu, xi = VALLEY_FRICTION[friction]
    ground, length, stations = valley_floor(order), valley_length(order), valley_stations(order)
    low, high, depth = VALLEY_RELEASE
    if diagonal:
        columns = math.ceil(length / (dx * math.sqrt(2.0)))
        channel, _ = staircase(1, 2, columns=columns)
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        along = (x + y - 2.0) * dx / math.sqrt(2.0)
        inside = np.argsort(along[channel], kind="stable")
        line = along[channel][inside]
        lines: list[ae.Watch] = [ae.Line(line, np.ones(line.size, dtype=bool), s) for s in stations]
        ae.watched(
            ground(along) + np.where(channel, 0.0, 150.0),
            np.where(channel & (along > low) & (along < high), depth, 0.0),
            dx, lines, 6000.0, show=lambda h: np.asarray(h[channel][inside]), mu=mu, xi=xi,
        )  # fmt: skip
        return {"as_a_channel_s": [watch.arrival for watch in lines]}
    x, bed = cell_means(ground, length, dx)
    h0 = depth * covered(x, dx, low, high)
    slabs: list[ae.Watch] = [ae.Slab(x, dx, s) for s in stations]
    lines = [ae.Line(x, x > 0.0, s) for s in stations]
    if scheme == "reference":

        def see(t: float, h: F64, q: F64) -> bool:
            for watch in (*slabs, *lines):
                watch.see(t, h)
            return all(watch.arrival is not None for watch in (*slabs, *lines))

        independent_march(bed, h0, np.zeros(x.size), dx, mu, xi, 6000.0, see)
    else:
        rows = np.ones((3, 1))
        ae.watched(
            bed * rows, h0 * rows, dx, [*slabs, *lines], 6000.0, show=lambda h: h[1], mu=mu, xi=xi
        )
    return {
        "arrival_s": [watch.arrival for watch in slabs],
        "as_a_channel_s": [watch.arrival for watch in lines],
    }


# -- the jobs --------------------------------------------------------------------------------------

JOBS: dict[str, Callable[..., dict[str, Any]]] = {
    "row": run_row,
    "slanted": run_slanted,
    "diagonal centroid": run_diagonal_centroid,
    "tip": run_tip,
    "fast cliff": run_fast_cliff,
    "noise": run_noise,
    "rounding": run_rounding,
    "pool reference": run_pool_reference,
    "pools": run_pools,
    "slab": run_slab,
    "layer": run_layer,
    "slab trap": run_slab_trap,
    "slab funnel": run_slab_funnel,
    "slab surge": run_slab_surge,
    "stopped": run_stopped,
    "valley": run_valley,
}

Job = tuple[str, str, str]
"""`(part of the plan, kind, options as canonical JSON)`."""


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def key_of(this: Job) -> str:
    return hashlib.sha256(f"{this[1]} {this[2]}".encode()).hexdigest()[:20]


def stored(work: Path, this: Job) -> dict[str, Any] | None:
    path = work / f"{key_of(this)}.json"
    if not path.exists():
        return None
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["result"]
    return result


# The beds of the cases of section 4.2, by their number in the plan.
CLIMB_CASES: dict[int, dict[str, Any]] = {
    25: {"bed": "pass", "name": "even 10%"},
    26: {"bed": "pass", "name": "even 20%"},
    27: {"bed": "pass", "name": "ramp 60%"},
    28: {"bed": "pass", "name": "ramp 100%"},
    29: {"bed": "step"},
    30: {"bed": "pass", "name": "run-up"},
    23: {"bed": "pass", "name": "slow"},
}
NEAR_THE_TOP = (1.05, 1.1, 1.15)
"""Shares of the head at which the pass is put, beside the stored 0.8, 1.0 and 1.2."""
NEAR_THE_TOP_CASES = (25, 26, 30)
NEAR_THE_TOP_CELLS_M = (60.0, 30.0, 15.0, 7.5)

BASE = {"slope": 0.2, "depth": 5.0, "speed": 40.0}
FRICTIONS = ((0.005, 3.0e4), (0.01, 1.0e4), (0.02, 1.0e4))
"""A block cannot be sent up a pass at a set share of its head against ordinary friction: it
would stop on the way. So friction is varied from none to `mu` 0.02 only."""
CLIMB_SWEEP: dict[str, dict[str, Any]] = (
    {f"slope {s:g}": BASE | {"slope": s} for s in (0.05, 0.1, 0.2, 0.4, 0.6, 1.0)}
    | {f"depth {d:g} m": BASE | {"depth": d} for d in (2.5, 10.0, 20.0)}
    | {f"speed {u:g} m/s": BASE | {"speed": u} for u in (20.0, 30.0, 60.0)}
    | {f"mu {mu:g}, xi {xi:g}": BASE | {"mu": mu, "xi": xi} for mu, xi in FRICTIONS}
    | {
        f"slope 0.6, mu {mu:g}, xi {xi:g}": BASE | {"slope": 0.6, "mu": mu, "xi": xi}
        for mu, xi in FRICTIONS
    }
    | {
        "slope 0.4, 2.5 m, 30 m/s, mu 0.01": {
            "slope": 0.4, "depth": 2.5, "speed": 30.0, "mu": 0.01, "xi": 1.0e4,
        },
        "slope 0.1, 10 m, 20 m/s, mu 0.005": {
            "slope": 0.1, "depth": 10.0, "speed": 20.0, "mu": 0.005, "xi": 3.0e4,
        },
        "slope 1, 2.5 m, 60 m/s": {"slope": 1.0, "depth": 2.5, "speed": 60.0},
    }
)  # fmt: skip

SLANTED_SLOPES = (0.05, 0.1, 0.2)
CLIFF_SWEEP = ((6, 5.0), (4, 5.0), (8, 5.0), (6, 2.5), (6, 10.0))
"""`(tread of the staircase in cells, depth of the flow)`; the first is the case."""

NOISE_SWEEP = (
    [(1.0, size, seed, 0.0) for size in (0.02, 0.1, 0.5, 1.0) for seed in range(1, 6)]
    + [(fr, size, seed, 0.0) for fr in (0.6, 1.2) for size in (0.1, 1.0) for seed in (1, 2)]
    + [(1.0, size, seed, 0.005) for size in (0.1, 1.0) for seed in (1, 2)]
    + [(1.0, 0.0, 0, 0.0), (0.6, 0.0, 0, 0.0), (1.2, 0.0, 0, 0.0), (1.0, 0.0, 0, 0.005)]
)
"""`(Froude number, size of the noise in m, draw, mu)`; size 0 is the run without noise."""

ROUNDING_SWEEP = (
    [(math.hypot(0.3, 0.15), 1.0, size) for size in (1e-12, 1e-9, 1e-6)]
    + [(slope, 1.0, 1e-12) for slope in (0.1, 0.2)]
    + [(math.hypot(0.3, 0.15), still, 1e-12) for still in (0.5, 2.0)]
)
"""`(slope of the plane, depth of the still water, size of the noise in the bed)`."""

SLAB_SWEEP = [
    (height, slope, 0.3)
    for height in (2.0, 5.0, 10.0, 20.0, 40.0)
    for slope in (0.0, 0.1, 0.2, 0.28)
] + [(5.0, 0.1, 0.15), (10.0, 0.1, 0.15)]
"""`(height of the face, slope, mu)`."""
SLAB_TRAPS = (
    # height, slope, mu, offset of the drop from the end of the right slump, slabs
    (5.0, 0.2, 0.3, 0.0, 1),
    (5.0, 0.2, 0.3, -15.0, 1),
    (5.0, 0.29, 0.3, 0.0, 1),
    (5.0, 0.2, 0.3, 0.0, 4),
    (20.0, 0.2, 0.3, 0.0, 1),
)
SURGES_M = (2.0, 5.0, 10.0)

LAYERS = [(held, mu) for held in (0.5, 0.95, 0.99) for mu in (0.1, 0.3, 0.5)]
CREEP_CELLS_M = (60.0, 30.0, 15.0)
CREEP_SLABS_M = (2.0, 5.0, 10.0, 20.0)

STOPPED_BEDS: dict[str, dict[str, Any]] = {
    "the bed of the test": {},
    "steep slope 9 km long": {"steep": 9000.0},
    "brink at the foot": {"kind": "brink at the foot"},
    "mu 0.055": {"mu": 0.055},
    "release of 60 m": {"release": 60.0},
    "hollow": {"kind": "hollow"},
    # added after the plan: see section 5.2 of the result page
    "brink at the front": {"kind": "brink at the front"},
}
STOPPED_CELLS_M = (90.0, 60.0, 30.0)

POOL_1 = "2 m, 250 m"
POOL_2 = "3 m, 400 m"
PLACES = (0.0, 0.25, 0.5, 0.75)


def climbs(work: Path) -> Iterator[Job]:
    part = "4.2"
    for number, spec in CLIMB_CASES.items():
        for level in (False, True):
            bed = spec | {"level": level}
            for dx in (*GRIDS_M, FINE_M):
                yield job(part, "row", spec=bed, scheme="solver", dx=dx)
            for dx in (*REFERENCE_M, ae.STEEP_REFERENCE_M):
                yield job(part, "row", spec=bed, scheme="reference", dx=dx)
        # the third way: the size of the fault in the arrival run, put into the reference
        for dx in GRIDS_M:
            if number == 30:
                tips = [stored(work, job(part, "tip", dx=cell)) for cell in (dx, 15.0)]
                yield job(part, "tip", dx=dx)
                yield job(part, "tip", dx=15.0)
                if None not in tips:
                    head = round(tips[0]["height_m"] / tips[1]["height_m"], 4)  # type: ignore[index]
                    yield job(part, "row", spec=spec | {"head": head}, scheme="reference", dx=3.75)
                continue
            run = stored(
                work, job(part, "row", spec=spec | {"level": False}, scheme="solver", dx=dx)
            )
            if run is not None and run["energy_rise"] is not None:
                boost = round(max(run["energy_rise"], 0.0), 5)
                yield job(part, "row", spec=spec | {"boost": boost}, scheme="reference", dx=3.75)
    for number in NEAR_THE_TOP_CASES:
        for share in NEAR_THE_TOP:
            bed = CLIMB_CASES[number] | {"share": share}
            for dx in NEAR_THE_TOP_CELLS_M:
                for cosine in (True, False):
                    yield job(part, "row", spec=bed, scheme="solver", dx=dx, cosine=cosine)
            for dx in (*REFERENCE_M, ae.STEEP_REFERENCE_M):
                yield job(part, "row", spec=bed, scheme="reference", dx=dx)
    for args in CLIMB_SWEEP.values():
        for level in (False, True):
            bed = {"bed": "sweep", "args": args, "level": level}
            for dx in GRIDS_M:
                yield job(part, "row", spec=bed, scheme="solver", dx=dx)
            for dx in REFERENCE_M:
                yield job(part, "row", spec=bed, scheme="reference", dx=dx)


def channels(work: Path) -> Iterator[Job]:
    part = "4.3"
    for slope in SLANTED_SLOPES:
        for dx in (*GRIDS_M, FINE_CHANNEL_M):
            if slope != 0.1 and dx == FINE_CHANNEL_M:
                continue
            for climb in (True, False):
                yield job(part, "slanted", dx=dx, slope=slope, climb=climb)
            if dx == FINE_CHANNEL_M:
                continue
            for level in (False, True):
                bed = {"bed": "slanted", "drawn": dx, "slope": slope, "level": level}
                for cell in REFERENCE_M:
                    yield job(part, "row", spec=bed, scheme="reference", dx=cell)
    for dx in GRIDS_M:
        yield job(part, "diagonal centroid", dx=dx)
        reached = stored(work, job(part, "diagonal centroid", dx=dx))
        if reached is not None:
            bed = {"bed": "slanted", "drawn": dx, "head": round(reached["head_reached"], 4)}
            yield job(part, "row", spec=bed, scheme="reference", dx=3.75)
    for tread, depth in CLIFF_SWEEP:
        for dx in (*GRIDS_M, FINE_CHANNEL_M):
            if (tread, depth) != CLIFF_SWEEP[0] and dx == FINE_CHANNEL_M:
                continue
            for cosine in (True, False):
                yield job(part, "fast cliff", dx=dx, tread=tread, depth=depth, cosine=cosine)
        for over in (0.0, 60.0):
            bed = {"bed": "fast cliff", "depth": depth, "over": over}
            for cell in REFERENCE_M if over == 0.0 else REFERENCE_M[:1]:
                yield job(part, "row", spec=bed, scheme="reference", dx=cell)
    for dx in GRIDS_M:
        run = stored(work, job(part, "fast cliff", dx=dx, tread=6, depth=5.0, cosine=True))
        if run is not None:
            boost = round(max(run["energy_rise"], 0.0), 5)
            bed = {"bed": "fast cliff", "depth": 5.0, "over": 0.0, "boost": boost}
            yield job(part, "row", spec=bed, scheme="reference", dx=3.75)


def noises(work: Path) -> Iterator[Job]:
    for froude, size, seed, mu in NOISE_SWEEP:
        for dx in GRIDS_M:
            xi = 1000.0 if mu else ae.SMOOTH["xi"]
            yield job(
                "4.4", "noise", dx=dx, froude=froude, size=size, seed=seed,
                mu=mu or ae.SMOOTH["mu"], xi=xi,
            )  # fmt: skip


def roundings(work: Path) -> Iterator[Job]:
    for slope, still, size in ROUNDING_SWEEP:
        for dx in GRIDS_M:
            yield job("4.5", "rounding", dx=dx, slope=slope, still=still, size=size)


def first_pool(work: Path) -> Iterator[Job]:
    part, station = "4.6", [pools.STATION_M]
    for name in (POOL_1, "no waves"):
        for dx in REFERENCE_M:
            yield job(part, "pool reference", name=name, dx=dx, stations=station)
        yield job(part, "pools", name=name, dx=FINE_M, stations=station, diagonal=False)
        for dx in GRIDS_M:
            yield job(part, "pools", name=name, dx=dx, stations=station, diagonal=False)
            for moved in PLACES:
                yield job(part, "pools", name=name, dx=dx, stations=station, moved=moved)


def slabs(work: Path) -> Iterator[Job]:
    part = "5.1"
    for height, slope, mu in SLAB_SWEEP:
        for dx in GRIDS_M:
            yield job(
                part, "slab", height=height, slope=slope, mu=mu, dx=dx, scheme="solver", hours=6.0
            )
        for dx in (FINE_M, FINER_M):
            yield job(part, "slab", height=height, slope=slope, mu=mu, dx=dx, scheme="solver")
        yield job(part, "slab", height=height, slope=slope, mu=mu, dx=3.75, scheme="independent")
    for height, slope, mu, offset, count in SLAB_TRAPS:
        yield job(part, "slab trap", height=height, slope=slope, mu=mu, offset=offset, slabs=count)
    for dx in (*GRIDS_M, FINE_M):
        yield job(part, "slab funnel", dx=dx)
    for surge in SURGES_M:
        for dx in GRIDS_M:
            yield job(part, "slab surge", dx=dx, surge=surge)


def stops(work: Path) -> Iterator[Job]:
    for options in STOPPED_BEDS.values():
        for dx in STOPPED_CELLS_M:
            yield job("5.2", "stopped", dx=dx, **options)


def second_pool(work: Path) -> Iterator[Job]:
    part, stations = "6", list(POOL_STATIONS.values())
    for name in (POOL_2, "no waves"):
        for dx in REFERENCE_M:
            yield job(part, "pool reference", name=name, dx=dx, stations=stations)
        for dx in GRIDS_M:
            yield job(part, "pools", name=name, dx=dx, stations=stations, diagonal=False)
            for moved in PLACES if name == POOL_2 else PLACES[:1]:
                yield job(part, "pools", name=name, dx=dx, stations=stations, moved=moved)


def creeps(work: Path) -> Iterator[Job]:
    part = "7"
    for held, mu in LAYERS:
        for dx in CREEP_CELLS_M:
            yield job(part, "layer", held=held, mu=mu, dx=dx)
    for dx in CREEP_CELLS_M:
        yield job(part, "layer", held=0.95, mu=0.3, dx=dx, bumped=True)
        yield job(part, "layer", held=0.95, mu=0.3, dx=3.75, scheme="independent")
    for height in CREEP_SLABS_M:
        for dx in CREEP_CELLS_M:
            yield job(
                part, "slab", height=height, slope=0.2, mu=0.3, dx=dx, scheme="solver", hours=6.0
            )
        yield job(part, "slab", height=height, slope=0.2, mu=0.3, dx=FINE_M, scheme="solver")
        yield job(part, "slab", height=height, slope=0.2, mu=0.3, dx=3.75, scheme="independent")


def valleys_of(order: str) -> list[str]:
    """The valley itself, each of its stretches alone in its place, and the even valley."""
    alone = ["".join(k if j == i else "E" for j in range(len(order))) for i, k in enumerate(order)]
    return [order, *(v for v in alone if v != "E" * len(order)), "E" * len(order)]


def valleys(work: Path) -> Iterator[Job]:
    part = "8"
    for friction in VALLEY_FRICTION:
        for order in VALLEY_ORDERS:
            for valley in valleys_of(order):
                for dx in GRIDS_M:
                    yield job(
                        part, "valley", order=valley, friction=friction, scheme="solver", dx=dx
                    )
                for dx in REFERENCE_M:
                    yield job(
                        part, "valley", order=valley, friction=friction, scheme="reference", dx=dx
                    )
            for valley in (order, "EEEE"):
                for dx in GRIDS_M:
                    yield job(
                        part, "valley", order=valley, friction=friction, scheme="solver", dx=dx,
                        diagonal=True,
                    )  # fmt: skip


PARTS: dict[str, Callable[[Path], Iterator[Job]]] = {
    "4.2": climbs,
    "4.3": channels,
    "4.4": noises,
    "4.5": roundings,
    "4.6": first_pool,
    "5.1": slabs,
    "5.2": stops,
    "6": second_pool,
    "7": creeps,
    "8": valleys,
}


def every_job(work: Path, only: str | None = None) -> list[Job]:
    """Every job that can be named now, once each. More appear as results come in."""
    found: dict[str, Job] = {}
    for part, jobs in PARTS.items():
        if only is None or part == only:
            for this in jobs(work):
                found.setdefault(key_of(this), this)
    return list(found.values())


def carry_out(this: Job) -> tuple[Job, dict[str, Any], float]:
    started = time.process_time()
    result = JOBS[this[1]](**json.loads(this[2]))
    return this, result, time.process_time() - started


def run(work: Path, workers: int, only: str | None) -> int:
    work.mkdir(parents=True, exist_ok=True)
    done = 0
    while True:
        waiting = [this for this in every_job(work, only) if stored(work, this) is None]
        if not waiting:
            return done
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
                sys.stdout.write(f"{done} {this[0]} {this[1]} {this[2][:110]} {seconds:.0f} s\n")
                sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "list"])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", choices=list(PARTS))
    options = parser.parse_args()
    if options.command == "list":
        waiting = every_job(options.work, options.only)
        left = [this for this in waiting if stored(options.work, this) is None]
        sys.stdout.write(f"{len(waiting)} jobs can be named now, {len(left)} of them not yet run\n")
        return
    done = run(options.work, options.workers, options.only)
    sys.stdout.write(f"{done} jobs run\n")


if __name__ == "__main__":
    main()
