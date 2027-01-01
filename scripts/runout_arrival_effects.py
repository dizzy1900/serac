"""What each verification case that the runout solver misses does to an arrival time.

Writes `reports/runout/arrival_effects_v<solver version>.json`. The definitions, and why each bed
was chosen, are in `reports/runout/ARRIVAL_EFFECTS.md`, which was committed before the solver was
run on any of them. The effect is `(arrival - reference) / reference`: negative is early. A case
with no honest bed has `null` and a reason, never 0.

The cases are read from the `UNMET` lists of the tests, not copied, and a case without a definition
stops the program. **No Langtang arrival or reach is read or used**: every bed here is made up.

    python scripts/runout_arrival_effects.py run --work DIR [--part 1/2] [--minutes 18]
    python scripts/runout_arrival_effects.py write --work DIR

`run` leaves one small file per run in DIR and skips those already there for the same source, so it
can be stopped, split into parts, and repeated for another solver. `write` needs all of them.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import inspect
import json
import math
import re
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import nullcontext, suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_independent_1d as independent  # noqa: E402
from test_runout_solver_acceptance import (  # noqa: E402
    FLIGHTS,
    OTHER_FLIGHTS,
    chain,
    staircase,
    staircase_front_speed,
)
from test_runout_solver_channels import (  # noqa: E402
    DEPTH,
    SLOPE,
    U_T,
    WIDTHS,
    XI,
    channel_speed,
    march,
)
from test_runout_solver_channels import MU as MU_CHANNEL  # noqa: E402
from tests.unit.models import test_runout_solver_pools as pools  # noqa: E402

from serac.models.runout.connectivity import flood  # noqa: E402
from serac.models.runout.launch import SOLVER_TESTS as TESTS  # noqa: E402
from serac.models.runout.params import (  # noqa: E402
    GRAVITY,
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.solver import VoellmySolver, terminal_velocity  # noqa: E402

F64 = NDArray[np.float64]
GRIDS_M = (60.0, 30.0)
REFERENCE_M = (3.75, 7.5)
"""Cells of the reference, and of the run that shows how far it still moves."""
STEEP_REFERENCE_M = 1.875
THRESHOLD_M = 0.5
"""Depth at which the flow has arrived: section 5.4 of the ensemble's pre-registration."""
SLAB_M = 60.0
SMOOTH = {"mu": 1e-9, "xi": 1e12}
SIX_HOURS_S = 21600.0


# -- when has it arrived? --------------------------------------------------------------------------


class Arrived(Exception):  # noqa: N818
    """Raised by a probe to end a run: every station has been reached."""


class Slab:
    """Mean depth over the 60 m that start at `station` passes `threshold`."""

    def __init__(self, x: F64, dx: float, station: float, threshold: float = THRESHOLD_M) -> None:
        overlap = np.minimum(x + dx / 2.0, station + SLAB_M) - np.maximum(x - dx / 2.0, station)
        share = np.maximum(overlap, 0.0)
        self.cells = np.flatnonzero(share)
        self.share = share[self.cells] / SLAB_M
        self.threshold = threshold
        self.before = (0.0, 0.0)
        self.arrival: float | None = None

    def see(self, t: float, h: F64) -> None:
        depth = float((h.reshape(-1)[self.cells] * self.share).sum())
        if self.arrival is None and depth > self.threshold:
            t0, d0 = self.before
            self.arrival = t0 + (t - t0) * max(0.0, (self.threshold - d0) / (depth - d0))
        self.before = (t, depth)


class AnyBeyond:
    """The rule of `flight_of_flats`: some cell centred at or beyond `station` is deeper."""

    def __init__(self, x: F64, station: float, threshold: float) -> None:
        self.first, self.threshold = int(np.searchsorted(x, station)), threshold
        self.arrival: float | None = None

    def see(self, t: float, h: F64) -> None:
        if self.arrival is None and (h.reshape(-1)[self.first :] > self.threshold).any():
            self.arrival = t


class Line:
    """For flow that is not along the grid. Each cell of the channel within 120 m of `station` has
    its own arrival; the straight line through them, against distance, is read at `station`."""

    def __init__(self, along: F64, channel: Any, station: float) -> None:
        near = channel & (np.abs(along - station) <= 120.0)
        self.cells = np.flatnonzero(near)
        self.off = along.reshape(-1)[self.cells] - station
        self.times = np.full(self.cells.size, np.nan)
        self.before = (0.0, np.zeros(self.cells.size))
        self.arrival: float | None = None

    def see(self, t: float, h: F64) -> None:
        depth = h.reshape(-1)[self.cells]
        t0, d0 = self.before
        now = np.isnan(self.times) & (depth > THRESHOLD_M)
        if now.any():
            part = np.clip((THRESHOLD_M - d0[now]) / (depth[now] - d0[now]), 0.0, 1.0)
            self.times[now] = t0 + (t - t0) * part
        self.before = (t, depth)
        there = np.isfinite(self.times)
        if self.arrival is None and (
            there.all() or (there.mean() >= 0.8 and t > 1.5 * float(np.nanmin(self.times)))
        ):
            if np.ptp(self.off[there]) > 0.0:
                self.arrival = float(np.polyfit(self.off[there], self.times[there], 1)[1])
            else:
                self.arrival = float(self.times[there].mean())


Watch = Slab | AnyBeyond | Line


# -- beds in one dimension -------------------------------------------------------------------------


@dataclass(frozen=True)
class Row:
    """A bed along the flow, uniform across it, and the water on it."""

    ground: Callable[[F64], F64]
    length: float
    blocks: tuple[tuple[float, float, float, float], ...]
    """`(from, to, depth, speed)` of each body of water at the start."""
    station: float
    mu: float
    xi: float
    give_up_s: float
    inflow: float = 0.0
    """m^2/s, spread over the first 240 m."""
    also: tuple[float, float] | None = None
    """A second station and depth, by the rule of the drop tests, for comparison with them."""
    line: bool = False
    """Read the arrival as `Line` does, because the solver's bed is not along the grid."""
    level: float | None = None
    """The water of `blocks` lies still with its surface at this height, whatever the ground."""


def cells_of(row: Row, dx: float, *, tops: bool = False) -> tuple[F64, F64, F64, F64]:
    """`(x, bed, depth, momentum)`, averages over each cell. `tops` takes the highest ground."""
    fine = max(4, round(dx / 3.75) * 4)
    n = round(row.length / dx)
    x = (np.arange(n) + 0.5) * dx
    bed = row.ground((np.arange(n * fine) + 0.5) * dx / fine).reshape(n, fine)
    bed = bed.max(axis=1) if tops else bed.mean(axis=1)
    h, q = np.zeros(n), np.zeros(n)
    for low, high, depth, speed in row.blocks:
        share = np.clip(np.minimum(x + dx / 2, high) - np.maximum(x - dx / 2, low), 0.0, None) / dx
        h += share * depth
        q += share * depth * speed
    if row.level is not None:
        h = np.where(h > 0.0, np.maximum(row.level - bed, 0.0), 0.0)
    return x, bed, h, q


def watches_of(row: Row, x: F64, dx: float) -> list[Watch]:
    first: Watch = Line(x, x > 0.0, row.station) if row.line else Slab(x, dx, row.station)
    return [first] + ([AnyBeyond(x, *row.also)] if row.also else [])


def seen(watches: list[Watch], t: float) -> dict[str, Any]:
    return {
        "arrival_s": watches[0].arrival,
        "also_s": watches[1].arrival if len(watches) > 1 else None,
        "ran_to_s": t,
    }


def reference_row(row: Row, dx: float) -> dict[str, Any]:
    """The independent scheme of `runout_independent_1d.py` on `row`.

    `advance` has no wall at the end of its arrays: water that touches the end stays there. So the
    bed goes `between_walls`, two dry cells 1,000 m higher at each end.
    A lake is given the full height of its dam, which an average over the crest would cut.
    """
    x, bed, h, q = cells_of(row, dx, tops=row.inflow > 0.0)
    watches, t = watches_of(row, x, dx), 0.0
    bed, h, q = independent.between_walls(bed, h, q)
    source = slice(2, 2 + round(240.0 / dx))
    with mock.patch.object(independent, "XI", row.xi):
        while t < row.give_up_s and any(w.arrival is None for w in watches):
            fastest = float(np.max(np.abs(independent.velocity(h, q)) + np.sqrt(GRAVITY * h)))
            dt = min(0.2 * dx / max(fastest, 1e-9), 5.0)
            h1, q1 = independent.advance(h, q, bed, dx, dt, row.mu)
            h2, q2 = independent.advance(h1, q1, bed, dx, dt, row.mu)
            h, q, t = (h + h2) / 2.0, (q + q2) / 2.0, t + dt
            h[source] += dt * row.inflow / 240.0
            for watch in watches:
                watch.see(t, h[2:-2])
    return seen(watches, t)


def no_cosine() -> Any:
    """The solver with `cos(theta) = 1`, the equations of the reference."""
    return mock.patch(
        "serac.models.runout.solver._bed_cos_theta", lambda bed, mask, dx: np.ones_like(bed)
    )


def watched(
    bed: F64,
    h0: F64,
    dx: float,
    watches: list[Watch],
    give_up_s: float,
    show: Callable[[F64], F64] = lambda h: h,
    **options: Any,
) -> dict[str, Any]:
    """The solver in a closed box until every watch has its arrival."""
    last = {"t": 0.0, "volume": float(h0.sum())}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        last["t"], last["volume"] = t, float(h.sum())
        for watch in watches:
            watch.see(t, show(h))
        if all(watch.arrival is not None for watch in watches):
            raise Arrived

    with suppress(Arrived):
        march(bed, h0, t_end=give_up_s, dx=dx, probe=probe, **options)
    error = last["volume"] / float(h0.sum()) - 1.0
    return seen(watches, last["t"]) | {"mass_error": error}


def solver_row(row: Row, dx: float, *, cosine: bool = True) -> dict[str, Any]:
    x, bed, h, q = cells_of(row, dx)
    rows = np.ones((3, 1))
    with nullcontext() if cosine else no_cosine():
        return watched(
            bed * rows,
            h * rows,
            dx,
            watches_of(row, x, dx),
            row.give_up_s,
            show=lambda depth: depth[1],
            hu=q * rows,
            mu=row.mu,
            xi=row.xi,
        )


# -- the beds --------------------------------------------------------------------------------------


def flight_bed(name: str, offset: float = 0.0) -> Row:
    """Level floors joined by drops: the bed and the release of the test."""
    if name in FLIGHTS:
        (drop, spacing, ramp, _, mu), block = FLIGHTS[name][0], (300.0, 1140.0, 15.0, 0.0)
        station, tested = 4980.0, 5000.0
    else:
        (drop, spacing, ramp, _, mu), block = OTHER_FLIGHTS[name], (240.0, 960.0, 10.0, 0.0)
        station, tested = 2820.0, 2850.0

    def ground(x: F64) -> F64:
        into = np.maximum((x + offset) % spacing - (spacing - ramp), 0.0) / ramp
        return 1000.0 - drop * (np.floor((x + offset) / spacing) + into)

    return Row(ground, 9000.0, (block,), station, mu, 500.0, 2500.0, also=(tested, 0.3))


def even_bed(name: str) -> Row:
    """The control of `flight_bed`: the same water on an even slope with the same mean fall."""
    drop, spacing = (FLIGHTS[name][0] if name in FLIGHTS else OTHER_FLIGHTS[name])[:2]
    return replace(flight_bed(name), ground=lambda x: 1000.0 - x * drop / spacing, also=None)


CLIMBS = {
    # block from, to, depth, speed; toe; slope; station beyond the crest
    "run-up": (500.0, 1500.0, 5.0, 30.0, 2000.0, 0.1, 1000.0),
    "even 10%": (600.0, 1500.0, 5.0, 40.0, 1800.0, 0.1, 1000.0),
    "even 20%": (600.0, 1500.0, 5.0, 40.0, 1800.0, 0.2, 1000.0),
    "ramp 60%": (600.0, 1500.0, 10.0, 40.0, 1800.0, 0.6, 1000.0),
    "ramp 100%": (600.0, 1500.0, 10.0, 40.0, 1800.0, 1.0, 1000.0),
    "slow": (1200.0, 2700.0, 2.0, 3.0, 2700.0, 0.05, 300.0),
}


def pass_bed(name: str, share: float = 0.5) -> Row:
    """Flow climbs an even slope to `share` of its head, `depth + u^2 / 2g`, then runs level."""
    low, high, depth, speed, toe, slope, beyond = CLIMBS[name]
    rise = share * (depth + speed**2 / (2.0 * GRAVITY))
    station = toe + rise / slope + beyond
    return Row(
        lambda x: np.clip((x - toe) * slope, 0.0, rise),
        60.0 * math.ceil((station + 600.0) / 60.0),
        ((low, high, depth, speed),),
        station,
        SMOOTH["mu"],
        SMOOTH["xi"],
        1000.0 if share == 0.5 or name == "slow" else 300.0,
    )


def level_bed(bed: str, *args: Any) -> Row:
    """The same water and station with nothing to climb."""
    return replace(reference_bed(bed, *args), ground=lambda x: 0.0 * x)


def step_bed() -> Row:
    """`climb_over(20, 2, 15)`: 20 m up within 30 m."""
    return Row(
        lambda x: np.clip((x - 2992.5) / 30.0, 0.0, 1.0) * 20.0,
        4800.0,
        ((800.0, 2600.0, 5.0, 30.0),),
        4020.0,
        SMOOTH["mu"],
        SMOOTH["xi"],
        400.0,
    )


def plane_bed(slope: float, depth: float, mu: float, xi: float, *, line: bool) -> Row:
    """1,800 m of flow launched at its terminal speed, and a station 3,000 m ahead of it."""
    speed = terminal_velocity(depth, math.atan(slope), mu, xi)
    return Row(
        lambda x: (6000.0 - x) * slope,
        6000.0,
        ((0.0, 1800.0, depth, speed),),
        4800.0,
        mu,
        xi,
        3.0 * 3000.0 / speed,
        line=line,
    )


CHANNEL = (SLOPE, DEPTH, MU_CHANNEL, XI)
STEPPED = (0.05, 2.0, 0.04, 300.0)


def lake_bed(crest: float) -> Row:
    """A level floor behind a dam 30 m high with flanks of 1:2, filled from empty."""
    return Row(
        lambda x: np.maximum(30.0 - np.abs(x - crest) / 2.0, 0.0),
        LAKE_LENGTH_M,
        (),
        crest + 120.0,
        0.005,
        500.0,
        6000.0,
        inflow=20.0,
    )


LAKE_LENGTH_M = 1680.0
WALL_SLOPE = 1.2 / (60.0 / math.sqrt(2.0))
"""The floor of `test_a_diagonal_wall_one_cell_thick_holds_water`: 2% along both axes."""


def wall_bed(thick: float) -> Row:
    """A floor that falls 2.8% towards a wall 30 m high and `thick` metres through."""
    return Row(
        lambda x: (
            (LAKE_LENGTH_M - x) * WALL_SLOPE + np.where(np.abs(x - 1200.0) < thick / 2.0, 30.0, 0.0)
        ),
        LAKE_LENGTH_M,
        (),
        1320.0,
        0.005,
        500.0,
        6000.0,
        inflow=20.0,
    )


def slanted(name: str, dx: float, share: float = 0.5, film: float = 1.0) -> Row:
    """The bed of a diagonal channel one cell wide, with the water where its cells put it. `share`
    is the height of the pass as in `pass_bed`, `film` the depth on the lip of the cliff."""
    step = dx * math.sqrt(2.0)

    def edges(low: float, high: float) -> tuple[float, float]:
        k = np.arange(400)
        inside = k[((k + 0.5) * step > low) & ((k + 0.5) * step < high)]
        return float(inside[0] * step), float((inside[-1] + 1) * step)

    if name == "run-up":
        bed = pass_bed("run-up", share)
        ((low, high, depth, speed),) = bed.blocks
        blocks: tuple[tuple[float, float, float, float], ...] = ((*edges(low, high), depth, speed),)
        return Row(
            bed.ground, 5400.0, blocks, bed.station, bed.mu, bed.xi, bed.give_up_s, line=True
        )
    edge, pool = 8 * CORNER_M, 16 * CORNER_M
    return Row(
        lambda x: np.where(x < edge, 150.0, 0.0),
        3000.0,
        ((edge - CORNER_M, edge, film, 0.0), (edge, pool, 8.0, 0.0)),
        pool + 1000.0,
        SMOOTH["mu"],
        SMOOTH["xi"],
        600.0,
        line=True,
    )


CORNER_M = 60.0 * math.sqrt(2.0)


def cliff_as_a_ramp(film: float = 1.0) -> Row:
    """The same cliff, spread over 60 m: the film keeps the speed that the fall gives it."""
    row, edge = slanted("cliff", 60.0, film=film), 8 * CORNER_M
    return Row(
        lambda x: 150.0 * np.clip((edge + 30.0 - x) / 60.0, 0.0, 1.0),
        row.length,
        row.blocks,
        row.station,
        row.mu,
        row.xi,
        row.give_up_s,
        line=True,
    )


def fast_cliff_bed(over: float = 0.0) -> Row:
    """5 m at 30 m/s on a level floor that ends in a drop of 150 m, at once or `over` metres."""
    return Row(
        lambda x: 150.0 * np.clip((FAST_EDGE_M + over / 2 - x) / max(over, 1e-9), 0.0, 1.0),
        4200.0,
        ((600.0, FAST_EDGE_M, 5.0, 30.0),),
        FAST_EDGE_M + 1500.0,
        SMOOTH["mu"],
        SMOOTH["xi"],
        400.0,
        line=True,
    )


FAST_EDGE_M = 1800.0


def valley_bed() -> Row:
    """The filled diagonal valley of `side_branch`, without the branch. Release at rest."""
    return Row(
        lambda x: (50 * CORNER_M - x) * 1.8 / CORNER_M,
        50 * CORNER_M,
        ((2 * CORNER_M, 12 * CORNER_M, 6.0, 0.0),),
        40.5 * CORNER_M,
        0.005,
        1000.0,
        900.0,
        line=True,
    )


def sill_bed(rise_over: float) -> Row:
    """The dam break of `run_sill`, with the 12 m rise at once or over `rise_over` metres."""
    return Row(
        lambda x: 12.0 * np.clip((x - SILL_CREST_M + rise_over) / max(rise_over, 1e-9), 0.0, 1.0),
        5400.0,
        ((0.0, SILL_CREST_M, 16.0, 0.0),),
        SILL_CREST_M + 1800.0,
        SMOOTH["mu"],
        SMOOTH["xi"],
        900.0,
        level=16.0,
    )


def pool_bed(name: str) -> Row:
    """The floor of the pool tests, an even slope that carries waves, or `no waves`."""
    height, wavelength = pools.BEDS.get(name, (0.0, 400.0))
    return Row(
        lambda x: pools.floor(x, height, wavelength),
        pools.LENGTH_M,
        ((*pools.RELEASE_M, pools.DEPTH_M, 0.0),),
        pools.STATION_M,
        *pools.FRICTION["high"],
        3000.0,
        also=(pools.STATION_M, pools.FRONT_M),
        line=True,
    )


def reference_bed(bed: str, *args: Any) -> Row:
    beds: dict[str, Callable[..., Row]] = {
        "flight": flight_bed,
        "even": even_bed,
        "sill": sill_bed,
        "pass": pass_bed,
        "step": step_bed,
        "channel": lambda: plane_bed(*CHANNEL, line=True),
        "stepped": lambda: plane_bed(*STEPPED, line=False),
        "lake": lake_bed,
        "wall": wall_bed,
        "slanted": slanted,
        "cliff as a ramp": cliff_as_a_ramp,
        "fast cliff": fast_cliff_bed,
        "valley": valley_bed,
        "level": level_bed,
        "pools": pool_bed,
    }
    return beds[bed](*args)


# -- exact arrivals --------------------------------------------------------------------------------


def fan_arrival(front: float, distance: float) -> float:
    """When the mean depth of `(front - x/t)^2 / 9g` over 60 m from `distance` passes 0.5 m."""

    def mean(t: float) -> float:
        low, high = distance / t, min((distance + SLAB_M) / t, front)
        if low >= front:
            return 0.0
        return ((front - low) ** 3 - (front - high) ** 3) * t / (27.0 * GRAVITY * SLAB_M)

    early, late = distance / front, 100.0 * distance / front
    for _ in range(80):
        middle = (early + late) / 2.0
        early, late = (early, middle) if mean(middle) > THRESHOLD_M else (middle, late)
    return late


SILL_DISCHARGE = 9.794
"""m^2/s: energy-conserving critical flow over the 12 m sill, from `sill_discharge`."""
SILL_CREST_M = 2400.0
SURGE_FROM_M = 3600.0
CRITICAL_SPEED = math.sqrt(GRAVITY * DEPTH)


def exact(which: str) -> float:
    if which == "sill":
        # over the sill u = c, and on the level plateau beyond it a fan centred on the edge
        return fan_arrival(3.0 * (SILL_DISCHARGE * GRAVITY) ** (1.0 / 3.0), 1800.0)
    return fan_arrival(3.0 * CRITICAL_SPEED, 2000.0)


# -- runs of the solver ----------------------------------------------------------------------------


def run_row(bed: str, args: list[Any], dx: float, cosine: bool = True) -> dict[str, Any]:
    return solver_row(reference_bed(bed, *args), dx, cosine=cosine)


def run_reference(bed: str, args: list[Any], dx: float) -> dict[str, Any]:
    return reference_row(reference_bed(bed, *args), dx)


def run_sill(dx: float) -> dict[str, Any]:
    n = round(5400.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    rows, past = np.ones((3, 1)), x > SILL_CREST_M
    watch: list[Watch] = [Slab(x, dx, SILL_CREST_M + 1800.0)]
    return watched(
        np.where(past, 12.0, 0.0) * rows,
        np.where(past, 0.0, 16.0) * rows,
        dx,
        watch,
        1500.0,
        show=lambda h: h[1],
        **SMOOTH,
    )


def run_flat(dx: float) -> dict[str, Any]:
    """The sill's fan with no sill: the same critical flow set moving on level ground."""
    n = round(5400.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    speed = (SILL_DISCHARGE * GRAVITY) ** (1.0 / 3.0)
    h = np.where(x < SILL_CREST_M, speed**2 / GRAVITY, 0.0) * np.ones((3, 1))
    watch: list[Watch] = [Slab(x, dx, SILL_CREST_M + 1800.0)]
    return watched(
        np.zeros(h.shape), h, dx, watch, 1500.0, show=lambda d: d[1], hu=h * speed, **SMOOTH
    )


def run_noise(dx: float, size: float) -> dict[str, Any]:
    n = round(6600.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    noise = size * np.random.default_rng(1).uniform(-1.0, 1.0, (8, n))
    h = np.where((x > 600.0) & (x < SURGE_FROM_M), DEPTH + noise, 0.0)
    watch: list[Watch] = [Slab(x, dx, SURGE_FROM_M + 2000.0)]
    return watched(
        np.zeros(h.shape),
        h,
        dx,
        watch,
        600.0,
        show=lambda d: np.asarray(d.mean(axis=0)),
        hu=h * CRITICAL_SPEED,
        **SMOOTH,
    )


def straight_channel(angle: float, width: float, dx: float) -> tuple[Any, F64, float]:
    """`(channel, distance along it, angle)`: `oblique_channel`, 6 km long."""
    a, length = math.radians(angle), 6000.0
    cos_a, sin_a = math.cos(a), math.sin(a)
    pad = width / 2.0 + 3.0 * dx
    nx = int((length * cos_a + 2.0 * pad * sin_a + 2.0 * dx) / dx)
    ny = int((length * sin_a + 2.0 * pad * cos_a + 2.0 * dx) / dx)
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx, (np.arange(ny) + 0.5) * dx)
    x, y = x - pad * sin_a, y - pad * cos_a
    along = x * cos_a + y * sin_a
    channel = (np.abs(y * cos_a - x * sin_a) < width / 2.0 - 1e-6) & (along > 0.0)
    return channel, along, a


FINER = {"3-2": (3, 4), "EED": (3, 2), "EEEED": (5, 2)}
"""The channel that each pattern stands for, drawn with cells half as wide: `(columns to a step up,
cells across)`, as `_wide_front` does in the tests."""


def drawn_channel(shape: str, dx: float, finer: bool) -> tuple[Any, F64, float]:
    """The test's pattern of cells 6 km long, or with `finer` the channel it stands for."""
    if finer or shape == "3-2":
        columns_up, across = FINER[shape] if finer else (3, 2)
        a = math.atan2(1, columns_up)
        channel, a = staircase(columns_up, across, columns=math.ceil(6000.0 * math.cos(a) / dx) + 2)
    else:
        a = math.atan2(shape.count("D"), len(shape))
        length = math.ceil(6000.0 * math.cos(a) / dx) + 2
        channel, a = chain(shape, carved=True, length=length)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    along = ((x + 0.5) * math.cos(a) + (y + 0.5) * math.sin(a)) * dx
    return channel, along - float(along[channel].min()), a


def run_channel(
    shape: str, dx: float, angle: float = 0.0, width: float = 0.0, finer: bool = False
) -> dict[str, Any]:
    if shape == "straight":
        channel, along, a = straight_channel(angle, width, dx)
        front = 1800.0
    else:
        channel, along, a = drawn_channel(shape, dx, finer)
        inside = along[channel]
        front = float(inside[inside < 1800.0].max() + inside[inside >= 1800.0].min()) / 2.0
    h = np.where(channel & (along < front), DEPTH, 0.0)
    watch: list[Watch] = [Line(along, channel, front + 3000.0)]
    return watched(
        (6000.0 - along) * SLOPE + np.where(channel, 0.0, 150.0),
        h,
        dx,
        watch,
        3.0 * 3000.0 / U_T,
        hu=h * U_T * math.cos(a),
        hv=h * U_T * math.sin(a),
    )


def diagonal_strip(n: int, finer: bool) -> tuple[Any, F64]:
    """`(strip, distance along it in cells)` at 45 degrees: one cell wide and joined at corners, or
    with `finer` two cells half as wide, which cover the same ground as a strip."""
    y, x = np.mgrid[:n, :n]
    return (x == y) | (finer & (x == y + 1)), (x + y + 1.0) / 2.0


def run_slanted(
    name: str,
    dx: float,
    finer: bool = False,
    share: float = 0.5,
    film: float = 1.0,
    climb: bool = True,
    cosine: bool = True,
) -> dict[str, Any]:
    """A channel at 45 degrees between banks 450 m high, one cell wide or drawn finer."""
    row = slanted(name, 2.0 * dx if finer else dx, share, film)
    step = dx * math.sqrt(2.0)
    channel, cells = diagonal_strip(math.ceil(row.length / step), finer)
    along = cells * step
    ground = row.ground(along + 1e-6) * climb
    h, q = np.zeros(ground.shape), np.zeros(ground.shape)
    for low, high, depth, speed in row.blocks:
        inside = channel & (along > low - 1e-6) & (along < high - 1e-6)
        h[inside], q[inside] = depth, depth * speed * math.sqrt(0.5)
    watch: list[Watch] = [Line(along, channel, row.station)]
    with nullcontext() if cosine else no_cosine():
        return watched(
            np.where(channel, ground, ground + 450.0),
            h,
            dx,
            watch,
            row.give_up_s,
            hu=q,
            hv=q,
            **SMOOTH,
        )


def pool_channel(dx: float, across: int = 2) -> tuple[Any, F64]:
    """`(channel, distance along it)` of the pool tests: at 45 degrees, `across` cells wide."""
    columns = math.ceil(pools.LENGTH_M / (dx * math.sqrt(2.0)))
    channel, _ = staircase(1, across, columns=columns)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    return channel, (x + y - 1.0 - across / 2.0) * dx / math.sqrt(2.0)


def run_pools(name: str, dx: float, moved: float = 0.0, finer: bool = False) -> dict[str, Any]:
    """`pool_arrival` of the tests, read by the rule of this page and by its own. `moved` is a share
    of the way from one step of the channel to the next. With `finer` the cells are half as wide as
    those the test's channel is drawn with, and cover the same ground."""
    row = pool_bed(name)
    channel, along = pool_channel(dx, 5 if finer else 2)
    along = along + moved * dx * math.sqrt(2.0)
    ((low, high, depth, _),) = row.blocks
    inside = np.argsort(along[channel], kind="stable")
    line, (tested, front) = along[channel][inside], row.also or (0.0, 0.0)
    watch: list[Watch] = [
        Line(line, np.ones(line.size, dtype=bool), row.station),
        AnyBeyond(line, tested, front),
    ]
    return watched(
        row.ground(along) + np.where(channel, 0.0, 150.0),
        np.where(channel & (along > low) & (along < high), depth, 0.0),
        dx,
        watch,
        row.give_up_s,
        show=lambda h: np.asarray(h[channel][inside]),
        mu=row.mu,
        xi=row.xi,
    )


def run_fast_cliff(dx: float, cosine: bool = True) -> dict[str, Any]:
    """`fast_cliff_bed` in the test's channel, one cell wide and one row up in six. The drop is at
    the column of a tread at which the test misses, with a bank on one side of the cell above it."""

    def cut(columns: int) -> tuple[Any, F64, float]:
        channel, a = staircase(6, 1, columns=columns)
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        return channel, x * math.cos(a) + y * math.sin(a), a

    channel, along, _ = cut(30)
    top = channel & (along < np.median(along[channel]) + 2.1)
    column = int(np.nonzero(top)[1][np.argmax(along[top])]) % 6
    row = fast_cliff_bed()
    channel, along, a = cut(math.ceil((row.length + 720.0) / dx))
    r, c = np.nonzero(channel & (np.arange(channel.shape[1]) % 6 == column))
    ends = np.sort(along[r, c])
    last = ends[ends * dx > FAST_EDGE_M][0]
    top = channel & (along <= last)
    lip = (last + along[channel & ~top].min()) / 2.0
    along = (along - lip) * dx + FAST_EDGE_M
    ((low, _, depth, speed),) = row.blocks
    h = np.where(top & (along > low), depth, 0.0)
    watch: list[Watch] = [Line(along, channel, row.station)]
    with nullcontext() if cosine else no_cosine():
        return watched(
            np.where(channel, np.where(top, 150.0, 0.0), 450.0),
            h,
            dx,
            watch,
            row.give_up_s,
            hu=h * speed * math.cos(a),
            hv=h * speed * math.sin(a),
            **SMOOTH,
        )


def run_branch(
    length: int, dx: float, corners: str = "rule", finer: bool = False
) -> dict[str, Any]:
    """`side_branch` with 60 m or 30 m cells. `length` 0 draws no branch; `corners="open"` opens
    every corner. `finer` draws the valley and the branch of 60 m cells with cells of 30 m."""
    split = 2 if finer else 1
    half = round(60.0 / (dx * split))
    n, at = 50 * half, 25 * half
    y, x = np.mgrid[: n * split, : n * split]
    valley, cells = diagonal_strip(n * split, finer)
    distance = cells * dx * math.sqrt(2.0)
    fall = 1.8 / CORNER_M
    eastward = (x + 0.5) * dx * math.sqrt(2.0)
    bed = np.where(valley, 100.0 - fall * distance, 300.0 - fall * eastward)
    if length:

        def floor(cell: int) -> float:
            return 100.0 - fall * (cell + 0.5) * CORNER_M / half

        top, foot = floor(at) - 0.002, floor(at + length) + 0.01
        path = [(at + k, at - 1) for k in range(length + 1)]
        path += [(at + length, at - 1 + k) for k in range(1, length + 1)]
        for k, (r, c) in enumerate(path):
            bed[(y // split == r) & (x // split == c)] = top + (foot - top) * k / len(path)
    outlet = np.zeros(bed.shape, dtype=bool)
    outlet[-1, -1] = True
    bed, _ = flood(bed, np.ones(bed.shape, dtype=bool), outlet, 1e-3, neighbours=8)
    h = np.where(valley & (distance > 2 * CORNER_M) & (distance < 12 * CORNER_M - 1e-6), 6.0, 0.0)
    watch: list[Watch] = [Line(distance, valley, 40.5 * CORNER_M)]
    size = bed.shape[0] - 1
    every = np.ones((size, size), dtype=bool)
    opened = mock.patch(
        "serac.models.runout.solver.draining_corners",
        lambda *args: ({1.0: every, -1.0: every}, 0),
    )
    with opened if corners == "open" else nullcontext():
        return watched(bed, h, dx, watch, 900.0, mu=0.005, xi=1000.0)


def run_lake(angle: float, share: float, dx: float, tops: bool = False) -> dict[str, Any]:
    """A strip 600 m wide across the dam, at `angle` to the grid, between walls. `tops` gives each
    cell its highest ground and not the mean, so that the dam keeps its height."""
    a, crest, fine = math.radians(angle), 1200.0 + share * dx, 6
    cos_a, sin_a, half = math.cos(a), math.sin(a), 300.0
    nx = math.ceil((LAKE_LENGTH_M * cos_a + 2.0 * half * sin_a) / dx) + 2
    ny = math.ceil((LAKE_LENGTH_M * sin_a + 2.0 * half * cos_a) / dx) + 2
    if angle == 0.0:
        nx, ny = round(LAKE_LENGTH_M / dx), round(2.0 * half / dx)
    edge_x = (np.arange(nx * fine) + 0.5) * dx / fine - half * sin_a
    edge_y = (np.arange(ny * fine) + 0.5) * dx / fine
    x, y = np.meshgrid(edge_x, edge_y)
    along, across = x * cos_a + y * sin_a, y * cos_a - x * sin_a - half

    def average(field: F64) -> F64:
        return np.asarray(field.reshape(ny, fine, nx, fine).mean(axis=(1, 3)))

    s = average(along)
    mask = (np.abs(average(across)) < half) & (s > 0.0) & (s < LAKE_LENGTH_M)
    ground = lake_bed(crest).ground(along)
    bed = ground.reshape(ny, fine, nx, fine).max(axis=(1, 3)) if tops else average(ground)
    return filled(bed, s, mask, crest, dx, lake_bed(crest))


def run_wall(dx: float, finer: bool = False) -> dict[str, Any]:
    """The diagonal wall: cells that touch only at corners, or the same ground drawn finer."""
    reach, half = LAKE_LENGTH_M, 300.0
    n = 2 * math.ceil((reach + half) / math.sqrt(2.0) / dx) + 2
    y, x = np.mgrid[:n, :n]
    wall, _ = diagonal_strip(n, finer)
    s = (x - y - 0.5 * finer) * dx / math.sqrt(2.0) + 1200.0
    across = (x + y + 1.0 - n) * dx / math.sqrt(2.0)
    mask = (np.abs(across) < half) & (s > 0.0) & (s < reach)
    bed = (LAKE_LENGTH_M - s) * WALL_SLOPE + np.where(wall, 30.0, 0.0)
    thick = dx * (2.0 if finer else 1.0) / math.sqrt(2.0)
    return filled(bed, s, mask, 1200.0, dx, wall_bed(thick))


PULSE_S = 5.0


def filled(bed: F64, s: F64, mask: Any, crest: float, dx: float, row: Row) -> dict[str, Any]:
    """Water is added every 5 s, at rest, to the first 240 m. The rate is per metre of the *true*
    width, corrected for the area that the cells of the lake really cover."""
    source = mask & (s < 240.0)
    lake = float((mask & (s < crest)).sum()) * dx * dx
    pulse = PULSE_S * row.inflow * lake / crest / (float(source.sum()) * dx * dx)
    x = s.reshape(-1)
    slab = np.flatnonzero(mask.reshape(-1) & (x >= row.station) & (x < row.station + SLAB_M))
    h, hu, hv, t, before = np.zeros(bed.shape), None, None, 0.0, 0.0
    worst, added = 0.0, 0.0
    arrival = None
    while t < row.give_up_s and arrival is None:
        h = h + np.where(source, pulse, 0.0)
        added += pulse * float(source.sum())
        result, u, v, _ = march(
            bed, h, t_end=PULSE_S, dx=dx, mask=mask, hu=hu, hv=hv, mu=row.mu, xi=row.xi
        )
        h = result.final_depth.copy()
        hu, hv = h * u, h * v
        worst = max(worst, abs(float(h.sum()) / added - 1.0))
        depth = float(h.reshape(-1)[slab].mean())
        if depth > THRESHOLD_M:
            arrival = t + PULSE_S * (THRESHOLD_M - before) / (depth - before)
        before, t = depth, t + PULSE_S
    return {"arrival_s": arrival, "also_s": None, "ran_to_s": t, "mass_error": worst}


SURGE_STATIONS = {
    "in its path": (1800.0, 1380.0, 60.0, 1.5),
    "low corner": (2280.0, 2280.0, 120.0, 4.0),
}
"""`(x, y, side, depth)`: the mean depth over this square passes `depth`."""


def run_surge(dx: float, seed: int) -> dict[str, Any]:
    """8 m of water runs down a 34% plane into 1 m of still water in a closed box. `seed` 0 leaves
    the bed alone, any other disturbs it by 1e-12 m."""
    n = round(2400.0 / dx)
    x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(n) + 0.5) * dx)
    bed = 0.3 * (2370.0 - x) + 0.15 * (2370.0 - y)
    if seed:
        bed = bed + np.random.default_rng(seed).uniform(-1.0, 1.0, bed.shape) * 1e-12
    h = np.where((x > 300) & (x < 720) & (y > 540) & (y < 960), 8.0, 0.0) + 1.0
    found: dict[str, float] = {}
    before = dict.fromkeys(SURGE_STATIONS, 1.0)
    last = {"t": 0.0, "volume": float(h.sum())}

    def probe(t: float, dt: float, d: F64, u: F64, v: F64) -> None:
        last["volume"] = float(d.sum())
        for name, (x0, y0, side, threshold) in SURGE_STATIONS.items():
            rows, cols = (slice(round(a / dx), round((a + side) / dx)) for a in (y0, x0))
            depth = float(d[rows, cols].mean())
            if name not in found and depth > threshold:
                part = (threshold - before[name]) / (depth - before[name])
                found[name] = t - dt + dt * max(0.0, part)
            before[name] = depth
        last["t"] = t
        if len(found) == len(SURGE_STATIONS):
            raise Arrived

    start = float(h.sum())
    with suppress(Arrived):
        march(bed, h, t_end=300.0, dx=dx, mu=0.05, xi=1000.0, probe=probe)
    return {
        "arrival_s": None,
        "stations": {name: found.get(name) for name in SURGE_STATIONS},
        "ran_to_s": last["t"],
        "mass_error": last["volume"] / start - 1.0,
    }


def run_rounding(dx: float) -> dict[str, Any]:
    """The box of `run_surge`: how far 1e-12 m in the bed moves the arrival in a single cell, the
    first time that it is 1.5 m deep, over five draws. The station of a run is wider than a cell."""
    n = round(2400.0 / dx)
    x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(n) + 0.5) * dx)
    plane = 0.3 * (2370.0 - x) + 0.15 * (2370.0 - y)
    h = np.where((x > 300) & (x < 720) & (y > 540) & (y < 960), 8.0, 0.0) + 1.0

    def arrivals(seed: int) -> F64:
        noise = np.random.default_rng(seed).uniform(-1.0, 1.0, plane.shape) * 1e-12
        first = np.full(plane.shape, np.nan)

        def probe(t: float, dt: float, d: F64, u: F64, v: F64) -> None:
            first[np.isnan(first) & (d > 1.5)] = t

        march(plane + noise * (seed > 0), h, t_end=80.0, dx=dx, mu=0.05, xi=1000.0, probe=probe)
        first[h > 1.5] = np.nan
        return first

    plain = arrivals(0)
    shifts, only_one = [], 0
    for seed in range(1, 6):
        noisy = arrivals(seed)
        both = np.isfinite(plain) & np.isfinite(noisy)
        only_one = max(only_one, int((np.isfinite(plain) != np.isfinite(noisy)).sum()))
        shifts.append(np.abs(noisy[both] / plain[both] - 1.0))
    every = np.concatenate(shifts)
    return {
        "arrival_s": None,
        "cells_that_arrive": int(np.isfinite(plain).sum()),
        "largest_shift_in_one_cell": float(every.max()),
        "share_of_cells_moved_by_more_than_1_percent": float((every > 0.01).mean()),
        "cells_that_arrive_in_only_one_of_two_runs": only_one,
    }


# -- cases with no arrival, and the four criteria --------------------------------------------------


def run_slab(dx: float, hours: float) -> dict[str, Any]:
    """`slab_creep`, for any time: 5 m at rest on a 20% slope with mu = 0.3."""
    n = round(9000.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    rows = np.ones((3, 1))
    h = np.where((x > 900.0) & (x < 1500.0), 5.0, 0.0)
    return at_rest(x, (9000.0 - x) * 0.2 * rows, h * rows, dx, 0.3, hours)


def run_layer(dx: float, mu: float, hours: float) -> dict[str, Any]:
    """A layer that friction holds everywhere: 5 m on a 20% slope, thinning to nothing at both
    ends so gently that no surface is steeper than 0.95 mu."""
    n = round(6000.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    taper = 0.95 * mu - 0.2
    h = np.clip(taper * np.minimum(x - 900.0, 2400.0 - x), 0.0, 5.0)
    rows = np.ones((3, 1))
    return at_rest(x, (6000.0 - x) * 0.2 * rows, h * rows, dx, mu, hours)


def at_rest(x: F64, bed: F64, h0: F64, dx: float, mu: float, hours: float) -> dict[str, Any]:
    half: dict[str, float] = {}

    def where(h: F64) -> tuple[float, float]:
        return float(x[h[1] > 0.02].max()), float((h[1] * x).sum() / h[1].sum())

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        if t >= 1800.0 and not half:
            half["front"], half["centroid"] = where(h)

    result, _, _, _ = march(bed, h0, t_end=hours * 3600.0, dx=dx, mu=mu, probe=probe)
    front, centroid = where(result.final_depth)
    front0, centroid0 = where(h0)
    half = half or {"front": front, "centroid": centroid}
    return {
        "arrival_s": None,
        "front_travel_m": front - front0,
        "centroid_travel_m": centroid - centroid0,
        "front_travel_after_half_an_hour_m": front - half["front"],
        "centroid_travel_after_half_an_hour_m": centroid - half["centroid"],
        "ran_to_s": result.time_s,
        "mass_error": result.flags.mass_error_relative,
    }


def run_stopped(dx: float) -> dict[str, Any]:
    """`run_onto_a_gentler_slope` for six hours: does what has stopped arrive anywhere later?"""
    n = round(15000.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    bed = np.where(x < 3000.0, (3000.0 - x) * 0.2 + 600.0, (15000.0 - x) * 0.05)
    h0 = np.where((x > 300.0) & (x < 1500.0), 20.0, 0.0)
    half: list[F64] = []

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        if t >= 1800.0 and not half:
            half.append(h[1].copy())

    rows = np.ones((3, 1))
    result, _, _, _ = march(
        bed * rows, h0 * rows, t_end=SIX_HOURS_S, dx=dx, mu=0.1, xi=500.0, probe=probe
    )
    final = result.final_depth[1]
    reaches = [float(x[h > 0.5].max()) for h in (half[0], final)]
    fresh = (final > THRESHOLD_M) & (half[0] <= THRESHOLD_M)
    return {
        "arrival_s": None,
        "reach_after_half_an_hour_m": reaches[0],
        "reach_after_six_hours_m": reaches[1],
        "cells_that_pass_0.5_m_later": int(fresh.sum()),
        "furthest_of_them_m": float(x[fresh].max()) if fresh.any() else None,
        "ran_to_s": result.time_s,
        "mass_error": result.flags.mass_error_relative,
    }


def run_dry_banks(dx: float) -> dict[str, Any]:
    return {
        "arrival_s": None,
        "speed_ratio": {str(cells): channel_speed(cells, "open", dx=dx) for cells in WIDTHS},
    }


def run_diagonal(dx: float) -> dict[str, Any]:
    return {
        "arrival_s": None,
        "speed_ratio": staircase_front_speed(*chain("D", carved=False), dx=dx),
    }


def run_eroding(dx: float) -> dict[str, Any]:
    """Mass with everything on: 20 m released on a 10% valley with rough sides, eroding, and
    leaving through an outlet."""
    ny, nx = round(900.0 / dx), round(3600.0 / dx)
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx, (np.arange(ny) + 0.5) * dx)
    rough = np.random.default_rng(11).uniform(0.0, 4.0, x.shape)
    bed = (3600.0 - x) * 0.1 + np.abs(y - 450.0) * 0.4 + rough
    outlet = np.zeros(bed.shape, dtype=bool)
    outlet[:, -1] = True
    solver = VoellmySolver(
        bed=bed,
        domain_mask=np.ones(bed.shape, dtype=bool),
        outflow_mask=outlet,
        erodible_depth=np.full(bed.shape, 2.0),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e6,
            ice_fraction=0.4,
            release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=1e-3,
            mu=0.05,
            xi_m_s2=1000.0,
            critical_shear_pa=1000.0,
        ),
        settings=SolverSettings(resolution_m=dx, max_time_s=1200.0, stop_kinetic_fraction=0.0),
    )
    result = solver.run(np.where((x < 600.0) & (np.abs(y - 450.0) < 200.0), 20.0, 0.0))
    return {
        "arrival_s": None,
        "eroded_over_released": result.entrained_volume_m3 / result.initial_volume_m3,
        "left_over_released": result.outflow_volume_m3 / result.initial_volume_m3,
        "mass_error": result.flags.mass_error_relative,
    }


RUNS: dict[str, Callable[..., dict[str, Any]]] = {
    "reference": run_reference,
    "row": run_row,
    "sill": run_sill,
    "flat": run_flat,
    "noise": run_noise,
    "channel": run_channel,
    "slanted": run_slanted,
    "fast cliff": run_fast_cliff,
    "pools": run_pools,
    "branch": run_branch,
    "lake": run_lake,
    "wall": run_wall,
    "surge": run_surge,
    "rounding": run_rounding,
    "slab": run_slab,
    "layer": run_layer,
    "stopped": run_stopped,
    "dry banks": run_dry_banks,
    "diagonal": run_diagonal,
    "eroding": run_eroding,
}


# -- definitions: which bed carries each fault to an arrival ---------------------------------------


@dataclass(frozen=True)
class Run:
    kind: str
    options: str
    """Canonical JSON, so that a run can be a key."""

    @staticmethod
    def of(kind: str, **options: Any) -> Run:
        return Run(kind, json.dumps(options, sort_keys=True))

    @property
    def key(self) -> str:
        return hashlib.sha256(f"{self.kind} {self.options}".encode()).hexdigest()[:20]

    def do(self) -> dict[str, Any]:
        return RUNS[self.kind](**json.loads(self.options))


@dataclass(frozen=True)
class Reference:
    """What the arrival should be: the independent scheme, a finer grid of the solver, or exact."""

    best: Run | None = None
    checks: tuple[Run, ...] = ()
    exact_s: float | None = None
    station: str | None = None
    not_unique: str | None = None
    """Why an exact value is only one of the possible ones, so that no uncertainty is given."""
    another: Run | None = None
    """A scheme that gives another of them."""

    @staticmethod
    def of_bed(
        bed: str, *args: Any, checks: tuple[Run, ...] = (), steep: bool = False
    ) -> Reference:
        """With `steep`, the scheme is also run at 1.875 m: 3.75 m can still be 3% off there."""
        best, coarser = (Run.of("reference", bed=bed, args=list(args), dx=dx) for dx in REFERENCE_M)
        finer = Run.of("reference", bed=bed, args=list(args), dx=STEEP_REFERENCE_M)
        return Reference(best, (coarser, *((finer,) if steep else ()), *checks))

    @property
    def runs(self) -> tuple[Run, ...]:
        return tuple(run for run in (self.best, *self.checks, self.another) if run is not None)


Pair = tuple[Run, Reference]


@dataclass(frozen=True)
class Definition:
    family: str
    method: str
    pairs: Callable[[float], list[Pair]] | None = None
    """For a cell size: runs of the solver, each with its own reference."""
    own_cells: tuple[float, ...] = ()
    """The cell sizes at which the test itself misses."""
    reference: str = ""
    headline: str = "largest"
    """`largest` of the pairs in size, or the `first`, with the others as places of the grid."""
    same_feature: Callable[[], list[Pair]] | None = None
    """The ground that is one cell wide at 60 m, drawn with cells of 30 m."""
    beside: Callable[[float], dict[str, Run | Pair]] | None = None
    """Runs that say how much of the effect is the fault, some with a reference of their own."""
    finer_cells: tuple[float, ...] = ()
    """Cells at which the same is measured to see whether the error goes away."""
    facts: tuple[Run, ...] = ()
    """Runs that measure something other than an arrival at the station."""
    fault: str = "either"
    """The sign that the fault of the test would give an arrival: `early`, `late` or `either`."""
    control: Callable[[float], list[Pair]] | None = None
    """The same without what triggers the fault: one pair for all, or one for each of `pairs`."""
    control_is: str = ""
    all_of_it: str | None = None
    """Why the whole arrival error is what the test misses, where no control is possible."""
    passes: Callable[[float, float], tuple[Run, Run, Reference]] | None = None
    """For a share of the head and a cell size: the solver, the same with `cos(theta) = 1`, and
    the reference, for a pass near the greatest height that the flow can reach."""
    why_null: str | None = None


INDEPENDENT = "independent 1-D scheme at 3.75 m cells; uncertainty: its change from 7.5 m"
STEEP = INDEPENDENT + " or to 1.875 m, the larger"
HEAD_SHARES = (0.8, 1.0, 1.2)
CARRIED_FROM = 0.01
"""What is left of an effect without its control has to be more than this to count."""


def drops(name: str, own_offset: float) -> Definition:
    offsets = [own_offset, *(o for o in (0.0, 15.0, 30.0, 45.0) if o != own_offset)]
    return Definition(
        "drops",
        "the test's own bed and release; the front reaches a station 3.8 km (15 m deep) or 1.9 km "
        "(10 m deep) ahead of the release",
        lambda dx: [
            (
                Run.of("row", bed="flight", args=[name, o], dx=dx),
                Reference.of_bed("flight", name, o, steep=o == own_offset),
            )
            for o in offsets
        ],
        (60.0,),
        STEEP,
        headline="first",
        fault="early",
        control=lambda dx: [
            (Run.of("row", bed="even", args=[name], dx=dx), Reference.of_bed("even", name))
        ],
        control_is="an even slope with the same mean fall",
        beside=lambda dx: {
            "with_cos_theta_1": Run.of(
                "row", bed="flight", args=[name, own_offset], dx=dx, cosine=False
            )
        },
    )


def climb(family: str, name: str, own: float, *, bed: str = "pass", fault: str) -> Definition:
    args = [name] if bed == "pass" else []

    def level(dx: float) -> Pair:
        run = Run.of("row", bed="level", args=[bed, *args], dx=dx)
        return run, Reference.of_bed("level", bed, *args)

    def near_the_top(share: float, dx: float) -> tuple[Run, Run, Reference]:
        higher = [name, share]
        return (
            Run.of("row", bed=bed, args=higher, dx=dx),
            Run.of("row", bed=bed, args=higher, dx=dx, cosine=False),
            Reference.of_bed(bed, *higher, steep=True),
        )

    return Definition(
        family,
        "the test's block and slope, the slope cut off at half the total head of the flow and "
        "level beyond; the front reaches a station past the crest",
        lambda dx: [
            (Run.of("row", bed=bed, args=args, dx=dx), Reference.of_bed(bed, *args, steep=True))
        ],
        (own,),
        STEEP,
        beside=lambda dx: {
            "with_cos_theta_1": Run.of("row", bed=bed, args=args, dx=dx, cosine=False),
            "with_nothing_to_climb": level(dx),
        },
        finer_cells=(15.0, 7.5),
        fault=fault,
        control=lambda dx: [level(dx)],
        control_is="nothing to climb",
        passes=near_the_top if bed == "pass" else None,
    )


def along_the_grid(width: float) -> Callable[[float], list[Pair]]:
    return lambda dx: [
        (
            Run.of("channel", shape="straight", dx=dx, angle=0.0, width=width),
            Reference.of_bed("channel"),
        )
    ]


def angle(
    degrees: float,
    width: float,
    own: tuple[float, ...] = (60.0,),
    family: str = "shallow angles",
    all_of_it: str | None = None,
) -> Definition:
    return Definition(
        family,
        "the test's channel made 6 km long; 1,800 m of it start full at the terminal speed and the "
        "front reaches a station 3,000 m ahead",
        lambda dx: [
            (
                Run.of("channel", shape="straight", dx=dx, angle=degrees, width=width),
                Reference.of_bed("channel"),
            )
        ],
        own,
        INDEPENDENT,
        fault="either" if all_of_it else "late",
        control=None if all_of_it else along_the_grid(width),
        control_is="" if all_of_it else "a straight channel as wide, along the grid",
        all_of_it=all_of_it,
    )


def stairs(shape: str) -> Definition:
    return Definition(
        "staircases",
        "the test's pattern of cells made 6 km long; 1,800 m start full at the terminal speed and "
        "the front reaches a station 3,000 m ahead, measured along the axis",
        lambda dx: [(Run.of("channel", shape=shape, dx=dx), Reference.of_bed("channel"))],
        (60.0,),
        INDEPENDENT,
        same_feature=lambda: [
            (Run.of("channel", shape=shape, dx=30.0, finer=True), Reference.of_bed("channel"))
        ],
        fault="late",
        control=along_the_grid(120.0),
        control_is="a straight channel 120 m wide, along the grid",
    )


SILL_REFERENCES = tuple(
    Run.of("reference", bed="sill", args=[rise_over], dx=dx)
    for rise_over in (0.0, 60.0, 240.0)
    for dx in REFERENCE_M
)
SMOOTH_LIMIT = (
    "the limit of a smooth bed as it gets steeper; at a vertical step the equations have no single "
    "answer, and the independent scheme gives another: see also_measured"
)


def sill(*own: float) -> Definition:
    due = Reference(exact_s=exact("sill"), not_unique=SMOOTH_LIMIT, another=SILL_REFERENCES[0])
    return Definition(
        "sills",
        "the test's dam break over a 12 m sill, on a longer bed; the front on the plateau reaches "
        "a station 1,800 m past the sill",
        lambda dx: [(Run.of("sill", dx=dx), due)],
        own,
        "exact for a smooth bed: critical flow over the sill, then a centred fan on level ground",
        beside=lambda dx: {"without_the_sill": Run.of("flat", dx=dx)},
        facts=SILL_REFERENCES,
        fault="late",
        control=lambda dx: [(Run.of("flat", dx=dx), due)],
        control_is="no sill",
    )


def lake(degrees: float) -> Definition:
    return Definition(
        "dams and leaks",
        "a level valley behind the test's dam fills from empty at 20 m^2/s; the overflow reaches "
        "the 60 m that begin 60 m past the toe. The worst of the test's three places",
        lambda dx: [
            (
                Run.of("lake", angle=degrees, share=share, dx=dx),
                Reference.of_bed("lake", 1200.0 + share * dx),
            )
            for share in (0.0, 0.25, 0.5)
        ],
        (60.0,),
        INDEPENDENT,
        fault="early",
        control=lambda dx: [
            (
                Run.of("lake", angle=degrees, share=share, dx=dx, tops=True),
                Reference.of_bed("lake", 1200.0 + share * dx),
            )
            for share in (0.0, 0.25, 0.5)
        ],
        control_is="the same lake at the same place, each cell at its highest ground",
    )


def branch(length: int) -> Definition:
    def beside(dx: float) -> dict[str, Run | Pair]:
        return {
            "every_corner_open": Run.of("branch", length=length, dx=dx, corners="open"),
            "no_branch": Run.of("branch", length=0, dx=dx),
        }

    return Definition(
        "side branches",
        "the test's valley, release and station (cell 40, 2.4 km ahead of the release)",
        lambda dx: [(Run.of("branch", length=length, dx=dx), Reference.of_bed("valley"))],
        (60.0,),
        INDEPENDENT + ". It has no branch, so water that the branch truly takes is in the effect",
        beside=beside,
        same_feature=lambda: [
            (Run.of("branch", length=length, dx=30.0, finer=True), Reference.of_bed("valley"))
        ],
        fault="late",
        control=lambda dx: [
            (
                Run.of("branch", length=length, dx=dx, corners="open"),
                Reference.of_bed("valley"),
            )
        ],
        control_is="every corner open",
    )


ONLY_REFINEMENT = (
    "the test misses because the error of the speed does not fall at every refinement, so all of "
    "the arrival error is what it is about"
)


def stepped(*own: float) -> Definition:
    return Definition(
        "refinement only",
        "the test's bed and depth; 1,800 m of flow start at the terminal speed and the front "
        "reaches a station 3,000 m ahead",
        lambda dx: [(Run.of("row", bed="stepped", args=[], dx=dx), Reference.of_bed("stepped"))],
        own,
        INDEPENDENT,
        all_of_it=ONLY_REFINEMENT,
    )


def slab() -> Definition:
    return Definition(
        "slab edges",
        "none: see why_null",
        own_cells=(30.0,),
        facts=tuple(Run.of("slab", dx=dx, hours=0.5) for dx in (60.0, 30.0, 15.0, 7.5)),
        why_null=(
            "The layer rests before and after. Its edge slumps too far by some tens of metres "
            "within seconds, and truly nothing ever arrives there or further down: the reference "
            "arrival does not exist, so there is nothing to divide by. A flow that crosses the "
            "slab arrives by its own motion and does not carry this fault."
        ),
    )


def surge() -> Definition:
    def pairs(dx: float, noise: bool = True) -> list[Pair]:
        return [
            (
                Run.of("surge", dx=dx, seed=seed * noise),
                Reference(
                    Run.of("surge", dx=5.0, seed=0),
                    (Run.of("surge", dx=10.0, seed=0),),
                    station=name,
                ),
            )
            for name in SURGE_STATIONS
            for seed in range(6)
        ]

    return Definition(
        "surge into still water",
        "the test's bed and water; the surge deepens a 60 m square in its path to 1.5 m, and water "
        "gathers 4 m deep in the lowest 120 m square. Without noise in the bed and with five "
        "draws of it",
        pairs,
        (60.0,),
        "this solver at 5 m cells; uncertainty: its change from 10 m",
        facts=tuple(Run.of("rounding", dx=dx) for dx in GRIDS_M),
        control=lambda dx: pairs(dx, noise=False),
        control_is="the same station with no noise in the bed",
    )


def pooled(name: str) -> Definition:
    due = Reference.of_bed("pools", name)
    return Definition(
        "pools",
        "the test's floor, water and friction in its channel, two cells wide at 45 degrees; the "
        "front reaches the test's station, 2.1 km past the release",
        lambda dx: [
            (Run.of("pools", name=name, dx=dx, moved=moved), due)
            for moved in (0.0, 0.25, 0.5, 0.75)
        ],
        (60.0,),
        INDEPENDENT + ". It runs along the grid",
        headline="first",
        same_feature=lambda: [(Run.of("pools", name=name, dx=30.0, finer=True), due)],
        beside=lambda dx: {
            "along_the_grid": (Run.of("row", bed="pools", args=[name], dx=dx), due),
        },
        fault="early",
        control=lambda dx: [
            (Run.of("pools", name="no waves", dx=dx), Reference.of_bed("pools", "no waves"))
        ],
        control_is="the same channel without waves in its floor",
    )


def slanted_case(family: str, name: str) -> Definition:
    checks = (Run.of("reference", bed="cliff as a ramp", args=[], dx=REFERENCE_M[0]),)
    more = checks if name == "cliff" else ()

    def pair(dx: float, finer: bool) -> list[Pair]:
        run = Run.of("slanted", name=name, dx=dx, finer=finer)
        drawn = 2.0 * dx if finer else dx
        return [(run, Reference.of_bed("slanted", name, drawn, checks=more))]

    def control(dx: float) -> list[Pair]:
        if name == "cliff":
            more = Run.of("reference", bed="cliff as a ramp", args=[0.0], dx=REFERENCE_M[0])
            run = Run.of("slanted", name=name, dx=dx, film=0.0)
            return [(run, Reference.of_bed("slanted", name, dx, 0.5, 0.0, checks=(more,)))]
        run = Run.of("slanted", name=name, dx=dx, climb=False)
        return [(run, Reference.of_bed("level", "slanted", name, dx))]

    def near_the_top(share: float, dx: float) -> tuple[Run, Run, Reference]:
        return (
            Run.of("slanted", name=name, dx=dx, share=share),
            Run.of("slanted", name=name, dx=dx, share=share, cosine=False),
            Reference.of_bed("slanted", name, dx, share, steep=True),
        )

    method = {
        "run-up": "the test's channel and block, the slope cut off at half the total head of the "
        "flow and level beyond; the front reaches a station 1,000 m past the crest",
        "cliff": "the test's cliff, film and pool, with a dry level floor below the pool; the "
        "front reaches a station 1,000 m beyond the pool",
    }[name]
    return Definition(
        family,
        method,
        lambda dx: pair(dx, False),
        (60.0,),
        INDEPENDENT + ("; and from the cliff spread over 60 m" if more else ""),
        same_feature=lambda: pair(30.0, True),
        fault="early" if name == "cliff" else "late",
        control=control,
        control_is="no film on the lip" if name == "cliff" else "nothing to climb",
        passes=None if name == "cliff" else near_the_top,
    )


def fast_cliff() -> Definition:
    def pair(dx: float, cosine: bool) -> list[Pair]:
        ramp = Run.of("reference", bed="fast cliff", args=[60.0], dx=REFERENCE_M[0])
        run = Run.of("fast cliff", dx=dx, cosine=cosine)
        return [(run, Reference.of_bed("fast cliff", checks=(ramp,)))]

    return Definition(
        "energy on climbs",
        "the test's channel and flow, 1,200 m of it, over the 150 m cliff onto a dry level floor; "
        "the front reaches a station 1,500 m past the foot, measured along the axis",
        lambda dx: pair(dx, True),
        (15.0,),
        INDEPENDENT + "; and from the cliff spread over 60 m",
        finer_cells=(15.0,),
        fault="early",
        control=lambda dx: pair(dx, False),
        control_is="`cos(theta)` = 1, with which the test's energy does not rise",
    )


def wall() -> Definition:
    def pair(dx: float, finer: bool) -> list[Pair]:
        thick = dx * (2.0 if finer else 1.0) / math.sqrt(2.0)
        return [(Run.of("wall", dx=dx, finer=finer), Reference.of_bed("wall", thick))]

    return Definition(
        "dams and leaks",
        "the test's floor and wall, the wall 30 m high; the valley behind it fills from empty at "
        "20 m^2/s and the overflow reaches the 60 m that begin 120 m past the wall",
        lambda dx: pair(dx, False),
        (60.0,),
        INDEPENDENT,
        same_feature=lambda: pair(30.0, True),
        fault="early",
        control=lambda dx: pair(dx, True),
        control_is="a wall two cells thick, joined through faces",
    )


def noise() -> Definition:
    return Definition(
        "noise",
        "3 km of water 8 m deep, disturbed as in the test, runs at Fr = 1 onto dry level ground; "
        "the front reaches a station 2,000 m ahead",
        lambda dx: [(Run.of("noise", dx=dx, size=0.1), Reference(exact_s=exact("noise")))],
        (60.0,),
        "exact: a centred fan",
        beside=lambda dx: {"without_noise": Run.of("noise", dx=dx, size=0.0)},
        finer_cells=(15.0, 7.5, 3.75),
        control=lambda dx: [(Run.of("noise", dx=dx, size=0.0), Reference(exact_s=exact("noise")))],
        control_is="no noise in the water",
    )


def stopped() -> Definition:
    return Definition(
        "stopped flow",
        "none: see why_null",
        own_cells=(90.0,),
        facts=tuple(Run.of("stopped", dx=dx) for dx in (90.0, 60.0, 30.0)),
        why_null=(
            "The motion this case finds starts after the flow has passed and stopped, in a cell "
            "at the foot of the slope behind the front. An arrival on this bed comes before the "
            "fault, so it would not measure it, and nothing arrives later. Whether anything does "
            "in six hours is measured beside it."
        ),
    )


def definition(case: str) -> Definition:
    """The definition of one missed case, by the name pytest gives it. KeyError if there is none."""
    name, _, rest = case.partition("[")
    given = rest.removesuffix("]")
    angles = re.fullmatch(r"([\d.]+)-([\d.]+)", given)
    table: dict[str, Callable[[], Definition]] = {
        "test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid": slab,
        "test_v18_a_slab_below_yield_stays_put_on_a_slope[30.0]": slab,
        "test_a_front_follows_a_wider_staircase[3-2]": lambda: stairs("3-2"),
        "test_a_front_follows_a_channel_carved_through_faces": lambda: stairs(given),
        "test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water": surge,
        "test_a_slow_slug_going_up_a_plane_is_ballistic": lambda: climb(
            "run-up", "slow", float(given), fault="early"
        ),
        "test_v13_discharge_over_a_sill": lambda: sill(float(given)),
        "test_v13_discharge_over_a_sill_does_not_fall_under_refinement": lambda: sill(
            20.0, 10.0, 5.0, 2.5
        ),
        "test_a_dam_holds_a_pond_at_four_fifths_of_its_height": lambda: lake(
            float(given.split("-")[0])
        ),
        "test_a_diagonal_wall_one_cell_thick_holds_water": wall,
        "test_total_energy_never_rises_at_a_cliff_in_a_diagonal_channel": lambda: slanted_case(
            "energy on climbs", "cliff"
        ),
        "test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]": fast_cliff,
        "test_the_error_does_not_grow_under_refinement[front at 45 degrees]": lambda: angle(
            45.0, 240.0, (60.0, 30.0, 15.0), "refinement only", ONLY_REFINEMENT
        ),
        "test_climbing_an_even_slope_never_adds_energy[0.1]": lambda: climb(
            "energy on climbs", "even 10%", 60.0, fault="early"
        ),
        "test_climbing_an_even_slope_never_adds_energy[0.2]": lambda: climb(
            "energy on climbs", "even 20%", 60.0, fault="early"
        ),
        "test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]": lambda: climb(
            "energy on climbs", "ramp 60%", 30.0, fault="early"
        ),
        "test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]": lambda: climb(
            "energy on climbs", "ramp 100%", 15.0, fault="early"
        ),
        "test_a_side_branch_does_not_hold_up_the_valley": lambda: branch(int(given)),
        "test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed": lambda: stepped(
            90.0, 60.0, 30.0, 15.0
        ),
        "test_v16_in_subcritical_flow_down_a_stepped_bed": lambda: stepped(60.0, 30.0),
        "test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]": lambda: climb(
            "energy on climbs", "step", 15.0, bed="step", fault="early"
        ),
        "test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]": (
            lambda: slanted_case("run-up", "run-up")
        ),
        "test_run_up_does_not_depend_on_the_cell_size": lambda: climb(
            "run-up", "run-up", 60.0, fault="late"
        ),
        "test_a_flow_that_stops_stays_where_it_stopped": stopped,
        "test_noise_on_a_uniform_flow_decays[1.0]": noise,
        "test_an_oblique_channel_converges_at_fixed_width": lambda: angle(
            45.0, 170.0, (60.0, 30.0, 15.0), "refinement only", ONLY_REFINEMENT
        ),
    }
    if angles and name == "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid":
        return angle(float(angles[1]), float(angles[2]))
    if name == "test_flow_down_a_flight_of_flats_arrives_on_time" and given.endswith("-60.0"):
        bed = given.removesuffix("-60.0")
        if bed in FLIGHTS:
            return drops(bed, 0.0)
    if name == "test_flow_down_higher_drops_arrives_on_time":
        bed = given.rpartition("-")[0]
        if bed in OTHER_FLIGHTS:
            return drops(bed, 45.0)
    if name == "test_water_crosses_pools_in_a_diagonal_channel_on_time":
        friction, _, floor = given.partition("-")
        bed = floor.replace(" every ", ", ")
        if friction == "high" and bed in pools.BEDS:
            return pooled(bed)
    found = table.get(case) or table.get(name)
    if found is None:
        raise KeyError(f"no definition of the effect on arrival for the missed case {case}")
    return found()


def missed_cases(repo: Path = REPO) -> dict[str, str]:
    """Case to file, from the literal `UNMET` of each test module, as the launch program does."""
    cases: dict[str, str] = {}
    for relative in TESTS:
        tree = ast.parse((repo / relative).read_text(encoding="utf-8"))
        [literal] = [
            node.value
            for node in tree.body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "UNMET"
            and node.value is not None
        ]
        cases |= dict.fromkeys(ast.literal_eval(literal), relative)
    return cases


CRITERIA: dict[str, list[Run]] = {
    "creep_cells_in_six_hours": [
        *(Run.of("layer", dx=dx, mu=mu, hours=6.0) for dx in GRIDS_M for mu in (0.3, 0.25)),
        *(Run.of("slab", dx=dx, hours=6.0) for dx in GRIDS_M),
    ],
    "mass_error": [Run.of("eroding", dx=dx) for dx in GRIDS_M],
    "dry_bank_channel_speed_ratio": [Run.of("dry banks", dx=dx) for dx in GRIDS_M],
    "diagonal_channel_loss": [Run.of("diagonal", dx=dx) for dx in GRIDS_M],
}


def cells_measured(this: Definition) -> list[float]:
    return list(dict.fromkeys((*GRIDS_M, *this.own_cells, *this.finer_cells)))


def runs_of(this: Definition) -> Iterator[Run]:
    yield from this.facts
    if this.pairs is None:
        return
    for dx in cells_measured(this):
        for run, reference in (*this.pairs(dx), *(this.control(dx) if this.control else ())):
            yield run
            yield from reference.runs
        if this.passes:
            for share in HEAD_SHARES:
                shipped, plain, reference = this.passes(share, dx)
                yield from (shipped, plain, *reference.runs)
        for beside in this.beside(dx).values() if this.beside else ():
            if isinstance(beside, Run):
                yield beside
            else:
                yield beside[0]
                yield from beside[1].runs
    if this.same_feature:
        for run, reference in this.same_feature():
            yield run
            yield from reference.runs


def every_run(cases: dict[str, str]) -> list[Run]:
    runs = [run for case in cases for run in runs_of(definition(case))]
    return list(dict.fromkeys([*runs, *(run for group in CRITERIA.values() for run in group)]))


# -- running, stopping and starting again ----------------------------------------------------------


def solver_source_sha256() -> str:
    """The recipe of `library.py` on the ensemble's branch, which is used once it is merged."""
    try:
        from serac.models.runout import library  # type: ignore[attr-defined]
    except ImportError:
        root = REPO / "src" / "serac" / "models" / "runout"
        names = set(SOLVER_FILES)
        names |= {p.name for p in root.glob("*kernel*") if p.suffix == ".py"}
        digest = hashlib.sha256()
        for name in sorted(names):
            inner = hashlib.sha256((root / name).read_bytes()).hexdigest()
            digest.update(f"{name}\n{inner}\n".encode())
        return digest.hexdigest()
    return str(library.solver_source_sha256())


def solver_files() -> dict[str, str]:
    """The hash of each file of the solver, which any two records can compare."""
    root = REPO / "src" / "serac" / "models" / "runout"
    return {
        f"models/runout/{path.name}": hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.glob("*.py"))
        if path.name in SOLVER_FILES or "kernel" in path.name
    }


SOLVER_FILES = (
    "bed.py",
    "connectivity.py",
    "params.py",
    "release.py",
    "solver.py",
    "terrain.py",
)


def source_of(run: Run) -> str:
    """What a stored result depends on: this file as far as the definitions, which only choose
    among the runs, and the schemes. A run of the reference does not depend on the solver, so a
    new solver does not repeat it. The tests hold beds and `march`, so they count for the others."""
    beds, marker, _ = Path(__file__).read_text(encoding="utf-8").partition("# -- definitions:")
    assert marker
    digest = hashlib.sha256(beds.encode())
    digest.update(inspect.getsource(independent).encode())
    if run.kind != "reference":
        digest.update(solver_source_sha256().encode())
        for relative in TESTS:
            digest.update((REPO / relative).read_bytes())
    return digest.hexdigest()


def stored(work: Path, run: Run) -> dict[str, Any] | None:
    path = work / f"{run.key}.json"
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    return record["result"] if record["source"] == source_of(run) else None


def carry_out(work: Path, part: tuple[int, int], minutes: float) -> int:
    """Do the runs of one part that are not stored yet. Returns how many are left in it."""
    work.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    mine = every_run(missed_cases())[part[0] - 1 :: part[1]]
    left = [run for run in mine if stored(work, run) is None]
    for done, run in enumerate(left):
        if time.monotonic() - began > 60.0 * minutes:
            return len(left) - done
        cpu = time.process_time()
        result = run.do()
        record = {
            "run": run.kind,
            "options": json.loads(run.options),
            "source": source_of(run),
            "cpu_s": round(time.process_time() - cpu, 2),
            "result": result,
        }
        path = work / f"{run.key}.json"
        path.with_suffix(".part").write_text(json.dumps(record), encoding="utf-8")
        path.with_suffix(".part").replace(path)
        sys.stdout.write(f"{record['cpu_s']:8.1f} s  {run.kind} {run.options} {result}\n")
        sys.stdout.flush()
    return 0


# -- what the runs say -----------------------------------------------------------------------------


Results = Callable[[Run], dict[str, Any]]


def arrival_of(result: dict[str, Any], station: str | None) -> float | None:
    value = result["stations"][station] if station else result["arrival_s"]
    return None if value is None else float(value)


def reference_arrival(reference: Reference, results: Results) -> tuple[float | None, float | None]:
    """`(arrival, uncertainty as a fraction)`: how far the check runs lie from the best one."""
    if reference.exact_s is not None:
        return reference.exact_s, None if reference.not_unique else 0.0
    assert reference.best is not None
    best = arrival_of(results(reference.best), reference.station)
    others = [arrival_of(results(run), reference.station) for run in reference.checks]
    if best is None or any(value is None for value in others):
        return best, None
    return best, max(abs(value / best - 1.0) for value in others if value is not None)


def rounded(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def measured(pairs: list[Pair], results: Results, headline: str) -> dict[str, Any]:
    """The effect from one set of runs. None, with what happened, if either never arrives."""
    rows = []
    for run, reference in pairs:
        due, uncertainty = reference_arrival(reference, results)
        found = results(run)
        there = arrival_of(found, reference.station)
        effect = None if due is None or there is None else there / due - 1.0
        row: dict[str, Any] = {
            "effect": rounded(effect),
            "arrival_s": rounded(there, 1),
            "reference_s": rounded(due, 1),
            "reference_uncertainty": rounded(uncertainty),
        }
        given = json.loads(run.options)
        row |= {"station": reference.station} if reference.station else {}
        if reference.not_unique and reference.another:
            row["reference_is"] = reference.not_unique
            other = arrival_of(results(reference.another), None)
            row["another_answer_s"] = rounded(other, 1)
            if there is not None and other is not None:
                row["effect_against_the_other_answer"] = rounded(there / other - 1.0)
        row |= {k: given[k] for k in ("seed", "share", "moved") if k in given}
        if given.get("bed") == "flight":
            row["grid_moved_by_m"] = given["args"][1]
        if effect is None:
            row["why_null"] = (
                "the reference never arrives"
                if due is None
                else f"nothing had arrived after {found['ran_to_s']:.0f} s"
            )
        also = found.get("also_s")
        due_also = results(reference.best).get("also_s") if reference.best else None
        if also is not None and due_also is not None:
            row["effect_by_the_rule_of_the_test"] = round(also / due_also - 1.0, 4)
        rows.append(row)
    if any(row["effect"] is None for row in rows):
        chosen = next(i for i, row in enumerate(rows) if row["effect"] is None)
    elif headline == "first":
        chosen = 0
    else:
        chosen = max(range(len(rows)), key=lambda i: abs(rows[i]["effect"]))
    out = dict(rows[chosen]) | {"which": chosen}
    if len(rows) > 1:
        if out["effect"] is not None:
            out["worst_place"] = max((row["effect"] for row in rows), key=abs)
        out["every_run"] = [
            {k: v for k, v in row.items() if "_s" not in k and "reference" not in k} for row in rows
        ]
    return out


def sign(effect: float | None) -> str | None:
    if effect is None:
        return None
    return "early" if effect < 0.0 else "late" if effect > 0.0 else "neither"


def fault_in(
    this: Definition, dx: float, found: dict[str, Any], results: Results
) -> dict[str, Any]:
    """Whether the arrival carries the fault of the test: section 5.2, item 2, of the page."""
    effect = found["effect"]
    if this.all_of_it:
        return {"carried": effect is not None, "why": this.all_of_it}
    assert this.control is not None
    controls = this.control(dx)
    pair = controls[found["which"] if len(controls) > 1 else 0]
    without = measured([pair], results, "first")["effect"]
    out = {"control": this.control_is, "effect_of_the_control": without, "sign": this.fault}
    if effect is None or without is None:
        return out | {"left": None, "carried": False, "why": "no arrival to compare"}
    left = effect - without
    due = found["reference_uncertainty"] or 0.0
    signs = {sign(effect), sign(left)}
    if len(signs) > 1 or this.fault not in ("either", sign(effect)):
        why = f"the arrival is {sign(effect)} and what is left without the control {sign(left)}"
        why += "" if this.fault == "either" else f"; the fault would make it {this.fault}"
        carried = False
    else:
        carried = abs(left) > max(CARRIED_FROM, due)
        why = f"what is left is {'more' if carried else 'not more'} than 1% and the uncertainty"
    return out | {"left": rounded(left), "carried": carried, "why": why}


def near_the_top(this: Definition, dx: float, results: Results) -> dict[str, Any]:
    """What arrives beyond a pass near the greatest height the flow can reach. An arrival of which
    only one side exists is an outcome of its own, and has no number."""
    assert this.passes is not None
    out = {}
    for share in HEAD_SHARES:
        shipped, plain, reference = this.passes(share, dx)
        due, uncertainty = reference_arrival(reference, results)
        checks = [arrival_of(results(run), None) for run in reference.checks]
        moves = any((value is None) != (due is None) for value in checks)
        moves |= uncertainty is not None and uncertainty > UNSETTLED_FROM
        row: dict[str, Any] = {
            "reference_s": rounded(due, 1),
            "reference_uncertainty": rounded(uncertainty),
            "reference_s_by_cells": {
                f"{json.loads(run.options)['dx']:g} m": rounded(arrival_of(results(run), None), 1)
                for run in reference.runs
            },
        }
        for name, run in (("as_shipped", shipped), ("with_cos_theta_1", plain)):
            there = arrival_of(results(run), None)
            effect = None
            if moves:
                outcome = UNSETTLED
            elif due is None:
                outcome = "neither arrives" if there is None else ONLY_SOLVER
            elif there is None:
                outcome = ONLY_REFERENCE
            else:
                outcome, effect = "both arrive", there / due - 1.0
            row[name] = {
                "outcome": outcome,
                "arrival_s": rounded(there, 1),
                "effect": rounded(effect),
            }
        out[f"{share:g} of the head"] = row
    return out


UNSETTLED_FROM = 0.2
"""A reference that moves by more than this has no number to compare with: section 5.3."""
ONLY_SOLVER = "arrives where the reference never does"
ONLY_REFERENCE = "never arrives where the reference does"
UNSETTLED = "the reference is not settled"


def at_cells(this: Definition, dx: float, results: Results) -> dict[str, Any]:
    assert this.pairs is not None
    out = measured(this.pairs(dx), results, this.headline)
    out["fault"] = fault_in(this, dx, out, results)
    del out["which"]
    if this.passes:
        out["pass_near_the_top"] = near_the_top(this, dx, results)
    if this.beside:
        due = reference_arrival(this.pairs(dx)[0][1], results)[0]
        out["beside"] = {}
        for name, other in this.beside(dx).items():
            if not isinstance(other, Run):
                out["beside"][name] = measured([other], results, "first")["effect"]
                continue
            there = results(other)["arrival_s"]
            known = there is not None and due is not None
            out["beside"][name] = round(there / due - 1.0, 4) if known else None
    return out


def described(case: str, file: str, results: Results) -> dict[str, Any]:
    this = definition(case)
    out: dict[str, Any] = {
        "test": f"{file}::{case}",
        "family": this.family,
        "method": this.method,
        "reference": this.reference or None,
        "own_cells_m": list(this.own_cells),
        "effect_60m": None,
        "effect_30m": None,
        "sign_60m": None,
        "sign_30m": None,
        "effect_own_cells": None,
        "arrival_carries_the_fault_60m": False,
        "arrival_carries_the_fault_30m": False,
        "for_l2_60m": None,
        "for_l2_30m": None,
    }
    if this.facts:
        out["also_measured"] = [
            json.loads(run.options) | {k: v for k, v in results(run).items() if v is not None}
            for run in this.facts
        ]
    if this.pairs is None:
        out["why_null"] = this.why_null
        return out
    cells = {dx: at_cells(this, dx, results) for dx in cells_measured(this)}
    for dx in GRIDS_M:
        out[f"effect_{dx:g}m"] = cells[dx]["effect"]
        out[f"sign_{dx:g}m"] = sign(cells[dx]["effect"])
        carried = cells[dx]["fault"]["carried"]
        out[f"arrival_carries_the_fault_{dx:g}m"] = carried
        if carried:
            out[f"for_l2_{dx:g}m"] = cells[dx]["effect"]
        elif cells[dx]["effect"] is None:
            out[f"why_not_for_l2_{dx:g}m"] = "no effect on this bed: " + cells[dx]["why_null"]
        else:
            out[f"why_not_for_l2_{dx:g}m"] = (
                "an arrival error on this bed, with the fault of the test not isolated: "
                + cells[dx]["fault"]["why"]
            )
            for share, row in cells[dx].get("pass_near_the_top", {}).items():
                if row["as_shipped"]["outcome"] == ONLY_SOLVER:
                    out[f"why_not_for_l2_{dx:g}m"] += (
                        f". With the pass at {share} the solver {ONLY_SOLVER}, which has no number"
                    )
    own = [cells[dx]["effect"] for dx in this.own_cells]
    out["effect_own_cells"] = None if None in own else max(own, key=abs)
    if this.same_feature:
        out["same_feature_30m"] = measured(this.same_feature(), results, this.headline)
        del out["same_feature_30m"]["which"]
    out["at"] = {f"{dx:g} m": found for dx, found in cells.items()}
    return out


def criteria(results: Results, worst_mass: float) -> dict[str, Any]:
    """The four criteria of condition L2, at each cell size, with what they were taken from."""
    creep: dict[str, Any] = {}
    for run in CRITERIA["creep_cells_in_six_hours"]:
        options, found = json.loads(run.options), results(run)
        cell = creep.setdefault(f"{options['dx']:g} m", {"held": [], "edge_too_steep": []})
        moved = max(abs(found["front_travel_m"]), abs(found["centroid_travel_m"])) / options["dx"]
        later = (
            max(
                abs(found["front_travel_after_half_an_hour_m"]),
                abs(found["centroid_travel_after_half_an_hour_m"]),
            )
            / options["dx"]
        )
        row = {
            "body": run.kind,
            "mu": options.get("mu", 0.3),
            "cells": moved,
            "cells_after_half_an_hour": later,
        }
        # the slab ends in a face 5 m high: friction holds it only if that is gentle enough
        held = run.kind == "layer" or 0.2 + 5.0 / options["dx"] < 0.3
        cell["held" if held else "edge_too_steep"].append(row)
    dry = {
        f"{json.loads(run.options)['dx']:g} m": results(run)["speed_ratio"]
        for run in CRITERIA["dry_bank_channel_speed_ratio"]
    }
    diagonal = {
        f"{json.loads(run.options)['dx']:g} m": 1.0 - results(run)["speed_ratio"]
        for run in CRITERIA["diagonal_channel_loss"]
    }
    value: dict[str, float | None] = {}
    unsettled = {}
    for size, bodies in creep.items():
        value[size] = max(row["cells"] for row in bodies["held"])
        slab = max((row["cells"] for row in bodies["edge_too_steep"]), default=0.0)
        if (slab < 1.0) != (value[size] < 1.0):
            unsettled[size] = (
                f"not settled: {value[size]:.0f} cells for a layer that friction holds everywhere, "
                f"{slab:.0f} for the slab of the tests. Both fit the words of L2. An amendment or "
                "the owner has to say which counts, not the program that measures"
            )
            value[size] = None
    return {
        "creep_cells_in_six_hours": {
            "bound": "below 1",
            "value": value,
            "why_null": unsettled,
            "from": creep,
        },
        "mass_error": {
            "bound": "at most 1e-9",
            "value": worst_mass,
            "from": [json.loads(run.options) | results(run) for run in CRITERIA["mass_error"]],
        },
        "dry_bank_channel_speed_ratio": {
            "bound": "at least 0.95",
            "value": {k: min(v.values()) for k, v in dry.items()},
            "from": dry,
        },
        "diagonal_channel_loss": {"bound": "measured", "value": diagonal},
    }


def summary(cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for dx in GRIDS_M:
        field = f"effect_{dx:g}m"
        known = {name: row[field] for name, row in cases.items() if row[field] is not None}
        early = {n: e for n, e in known.items() if e < 0.0}
        late = {n: e for n, e in known.items() if e > 0.0}
        out[f"{dx:g} m"] = {
            "early": len(early),
            "late": len(late),
            "neither": len(known) - len(early) - len(late),
            "null": len(cases) - len(known),
            "arrival_carries_the_fault": sum(
                row[f"arrival_carries_the_fault_{dx:g}m"] for row in cases.values()
            ),
            "fault_not_isolated": sum(
                not row[f"arrival_carries_the_fault_{dx:g}m"]
                for n, row in cases.items()
                if n in known
            ),
            "within_5_percent": sum(abs(e) <= 0.05 for e in known.values()),
            "within_10_percent": sum(abs(e) <= 0.10 for e in known.values()),
            "earliest": min(early.items(), key=lambda item: item[1], default=None),
            "latest": max(late.items(), key=lambda item: item[1], default=None),
        }
    return out


START, END = "<!-- the table is written by the script -->", "<!-- end of the table -->"


def percent(value: float | None) -> str:
    return "null" if value is None else f"{100.0 * value:+.1f}"


def table(found: dict[str, Any]) -> str:
    """The effects for the page, in per cent, so that no number there is typed by hand."""
    show = percent
    rows = sorted(found["cases"].items(), key=lambda item: item[1]["family"])
    lines = [
        "| Family | Case | 60 m | 30 m | Worst place, 60 and 30 m | Own cells "
        "| Same feature at 30 m | Reference |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, row in rows:
        at = row.get("at", {})
        due = "none"
        if at:
            first = at["60 m"]
            there = first["reference_s"]
            due = "never arrives" if there is None else f"{there:.0f} s"
            if first["reference_uncertainty"] is not None:
                due += f" ± {100.0 * first['reference_uncertainty']:.1f} %"
            elif "reference_is" in first:
                due += (
                    f" on a smooth bed; {first['another_answer_s']:.0f} s by the independent "
                    "scheme on the step"
                )
        same = show(row["same_feature_30m"]["effect"]) if "same_feature_30m" in row else ""
        places = [at.get(f"{dx:g} m", {}) for dx in GRIDS_M]
        worst = ", ".join(show(p["worst_place"]) for p in places if "worst_place" in p)
        shown = [show(row[k]) for k in ("effect_60m", "effect_30m")]
        cells = [f"`{name}`", *shown, worst, show(row["effect_own_cells"]), same, due]
        lines.append(f"| {row['family']} | {' | '.join(cells)} |")
    lines += [
        "",
        "**Does the arrival carry the fault of the test?** Left: the effect less "
        "that of the control.",
        "",
        "| Family | Case | Fault makes it | Control | Left at 60 m | Left at 30 m "
        "| Carried at 60 m | Carried at 30 m |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, row in rows:
        if "at" not in row:
            continue
        faults = [row["at"][f"{dx:g} m"]["fault"] for dx in GRIDS_M]
        if "control" in faults[0]:
            cells = [faults[0]["sign"], faults[0]["control"], *(show(f["left"]) for f in faults)]
        else:
            cells = ["either", "none: all of it is the error", "all", "all"]
        cells += ["yes" if fault["carried"] else "**no**" for fault in faults]
        lines.append(f"| {row['family']} | `{name}` | {' | '.join(cells)} |")
    lines += [
        "",
        "**A pass near the greatest height.** The effect where both arrive; otherwise which one "
        "does. In brackets: the solver with `cos(theta) = 1`.",
        "",
        "| Case | Pass, share of the head | Reference | 60 m | 30 m | 15 m | 7.5 m |",
        "|---|---|---|---|---|---|---|",
    ]
    short = {
        ONLY_SOLVER: "**only the solver**, {arrival_s:.0f} s",
        ONLY_REFERENCE: "only the reference",
        "neither arrives": "neither",
        UNSETTLED: "not settled; the solver at {arrival_s:.0f} s",
    }
    for name, row in rows:
        at = {
            size: a["pass_near_the_top"]
            for size, a in row.get("at", {}).items()
            if "pass_near_the_top" in a
        }
        for share in HEAD_SHARES if at else ():
            key = f"{share:g} of the head"
            cells = []
            for size in ("60 m", "30 m", "15 m", "7.5 m"):
                if size not in at:
                    cells.append("")
                    continue
                both = [
                    show(one["effect"])
                    if one["effect"] is not None
                    else "not settled; the solver never"
                    if one["outcome"] == UNSETTLED and one["arrival_s"] is None
                    else short[one["outcome"]].format(**one)
                    for one in (at[size][key]["as_shipped"], at[size][key]["with_cos_theta_1"])
                ]
                cells.append(f"{both[0]} ({both[1]})")
            due = at["60 m"][key]["reference_s"]
            sizes = at["60 m"][key]["reference_s_by_cells"]
            if at["60 m"][key]["as_shipped"]["outcome"] == UNSETTLED:
                arrives = "; ".join(
                    f"{'never' if s is None else f'{s:.0f} s'} at {size}"
                    for size, s in sizes.items()
                )
            elif due is None:
                arrives = "never"
            else:
                arrives = f"{due:.0f} s ± {100.0 * at['60 m'][key]['reference_uncertainty']:.0f} %"
            lines.append(f"| `{name}` | {share:g} | {arrives} | {' | '.join(cells)} |")
    return "\n".join(lines)


def report(work: Path) -> dict[str, Any]:
    cases = missed_cases()
    records: dict[Run, dict[str, Any]] = {}
    absent = []
    for run in every_run(cases):
        result = stored(work, run)
        if result is None:
            absent.append(f"{run.kind} {run.options}")
        else:
            records[run] = result
    if absent:
        raise SystemExit(f"{len(absent)} runs are missing or stale, first {absent[0]}")
    results = records.__getitem__
    worst = max((abs(r.get("mass_error", 0.0)) for r in records.values()), default=0.0)
    found = {case: described(case, file, results) for case, file in cases.items()}
    return {
        "provenance": "simulated",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_arrival_effects.py",
        "definitions": "reports/runout/ARRIVAL_EFFECTS.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "solver_version": SOLVER_VERSION,
        "solver_source_sha256": solver_source_sha256(),
        "solver_source_sha256_is": "one hash over the names and hashes of the files below, by the "
        "recipe of library.py, which L2 compares. solver_gates_v*.json has a hash over fewer files "
        "by another recipe, so the two differ for the same solver: compare the files",
        "solver_files_sha256": solver_files(),
        "effect": "(arrival - reference) / reference; negative is early; null is not measured",
        "for_l2": "for_l2_60m and for_l2_30m are the only fields that L2 may take. They are null "
        "unless the arrival carries the fault of the test. at.*.worst_place goes with them",
        "arrival_depth_m": THRESHOLD_M,
        "limits": "Made-up beds. **No Langtang arrival or reach is read or used.**",
        "runs": len(records),
        "summary": summary(found),
        "criteria": criteria(results, worst),
        "cases": found,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("what", choices=("run", "write"))
    parser.add_argument("--work", type=Path, required=True, help="where the finished runs are kept")
    parser.add_argument("--part", default="1/1", help="i/n: every n-th run, from the i-th")
    parser.add_argument("--minutes", type=float, default=18.0, help="start no run after this")
    parser.add_argument("--out", type=Path, default=REPO / "reports" / "runout")
    options = parser.parse_args()
    if options.what == "run":
        i, n = (int(value) for value in options.part.split("/"))
        left = carry_out(options.work, (i, n), options.minutes)
        sys.stdout.write(f"part {i}/{n}: {left} runs left\n")
        raise SystemExit(3 if left else 0)
    found = report(options.work)
    path = options.out / f"arrival_effects_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    page = options.out / "ARRIVAL_EFFECTS.md"
    before, _, rest = page.read_text(encoding="utf-8").partition(START)
    _, marker, after = rest.partition(END)
    if not marker:
        raise SystemExit(f"{page} has no place for the table")
    page.write_text(f"{before}{START}\n{table(found)}\n{END}{after}", encoding="utf-8")
    sys.stdout.write(f"wrote {path} and the table of {page}. Its prose is not rewritten\n")


if __name__ == "__main__":
    main()
