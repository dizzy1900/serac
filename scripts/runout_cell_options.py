"""Ways of paying less for fine cells, each tried small: section 6 of `CELL_SIZE_PLAN.md`.

- `Blocks`: the compiled step of the solver on pieces of one grid, each with a shared edge, in
  one thread or several, with the sums taken only where there is water (options b and d).
- `nested`: cells of two sizes along the grid, the fine ones with their own shorter steps, and the
  volume at the seam corrected (option a).
- `tables`: a small scheme along the grid whose cells keep a table of volume against level, beside
  the same scheme with the mean of the ground (option c). **It is a trial and not a model.**
- `members`: the same draw of friction and volume at four cell sizes on a made-up valley (option e).

Nothing here changes the solver or is called by it. **Every bed is made up. No Langtang arrival or
reach is read or used.** It is not r.avaflow.

    nice -n 19 python scripts/runout_cell_options.py TRIAL --work DIR [--workers 2]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from itertools import pairwise
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numba
import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parent))

import runout_arrival_effects as ae
import runout_cell_cost as cost
import runout_cell_size as size
import runout_l2_evidence as l2

from serac.models.runout.design_v2 import HORIZON_S, LIBRARY_SEED, member_values
from serac.models.runout.params import GRAVITY, SolverSettings, VoellmyParameters
from serac.models.runout.solver import VoellmySolver, _active_window
from serac.models.runout.solver_kernel import WORK_FIELDS, CompiledWindow, start_spans

F64 = NDArray[np.float64]
HALO = 8
"""Rows that two blocks share on either side. A step reads fewer; `blocks` checks it, because its
values have to be those of one grid."""


@numba.njit(nogil=True, cache=True)
def _sum_within(a: F64, spans: NDArray[np.int64], first: int, last: int) -> float:
    total = 0.0
    for r in range(first, last):
        for c in range(spans[r, 2], spans[r, 3] + 1):
            total += a[r, c]
    return total


@numba.njit(nogil=True, cache=True)
def _wet_by_row(h: F64, spans: NDArray[np.int64]) -> F64:
    out = np.zeros(h.shape[0])
    for r in range(h.shape[0]):
        for c in range(max(spans[r, 0], 0), spans[r, 1] + 1):
            out[r] += h[r, c] > 0.0
    return out


@numba.njit(nogil=True, cache=True)
def _record(
    h: F64, speed: F64, spans: NDArray[np.int64], first: int, last: int,
    bins: NDArray[np.int64], reached: F64, t: float,
) -> float:  # fmt: skip
    """What the recorder of the ensemble does at every step, where there is water: the largest
    speed, and when each stretch of the valley was first 0.5 m deep."""
    fastest = 0.0
    for r in range(first, last):
        for c in range(max(spans[r, 2], 0), spans[r, 3] + 1):
            fastest = max(fastest, speed[r, c])
            if h[r, c] > 0.5 and bins[r, c] >= 0 and math.isnan(reached[bins[r, c]]):
                reached[bins[r, c]] = t
    return fastest


class Blocks:
    """The solver's compiled step on `count` blocks of rows, in as many threads.

    Every block has its own copy of the water and of the shared rows, which are copied from their
    owner after each step. The static ground is shared. `h`, `hu` and `hv` of the whole grid are
    put together only when asked for.
    """

    def __init__(
        self,
        solver: VoellmySolver,
        h: F64,
        hu: F64,
        hv: F64,
        count: int,
        bins: Any = None,
        everywhere: bool = False,
    ) -> None:
        self.everywhere = everywhere  # the whole grid as the window; nested regions start dry
        self.solver, self.count, self.bins = solver, count, bins
        self.state = tuple(np.array(a) for a in (h, hu, hv, solver.erodible0))
        self.pool = ThreadPoolExecutor(count) if count > 1 else None
        self.reached = np.full((count, 400), np.nan)
        self.entrained = self.left = 0.0
        self.t, self.steps = 0.0, 0
        self.cut()

    def cut(self) -> None:
        """Blocks with about equally many wet cells, inside the window that the solver would take.

        The window matters for more than speed: a film too thin to count as wet that lies outside
        it stands still, and inside it moves.
        """
        s = self.solver.s
        rows, cols = self.state[0].shape
        found = (slice(0, rows), slice(0, cols)) if self.everywhere else None
        if found is None:
            found = _active_window(self.state[0], s.dry_depth_m, 2 * s.window_refresh_steps + 4)
        assert found is not None
        begin, rows, across = found[0].start, found[0].stop, found[1]
        wet = np.cumsum((self.state[0][found] > 0.0).sum(axis=1)).astype(float)
        edges = [begin]
        for k in range(1, self.count):
            at = begin + int(np.searchsorted(wet, wet[-1] * k / self.count))
            # a block thinner than the shared rows could not fill its neighbours'
            edges.append(int(np.clip(at, edges[-1] + HALO, rows - HALO * (self.count - k))))
        self.edges = [*edges, rows]
        self.blocks: list[tuple[CompiledWindow, tuple[slice, slice], slice, Any]] = []
        for first, last in pairwise(self.edges):
            top, bottom = max(first - HALO, begin), min(last + HALO, rows)
            window = (slice(top, bottom), across)
            ground = self.solver._ground(window)
            own = tuple(a[window].copy() for a in self.state)
            shape = own[0].shape
            kernel = self.solver._compiled_window(
                ground,
                own,  # type: ignore[arg-type]
                (np.zeros(shape), np.zeros(shape), np.full(shape, np.nan)),
                np.empty((*shape, WORK_FIELDS)),
            )
            bins = None if self.bins is None else self.bins[window]
            own_rows = slice(first - top, last - top)
            self.blocks.append((kernel, window, own_rows, bins))

    def _each(self, what: Callable[[int], Any]) -> list[Any]:
        if self.pool is None:
            return [what(k) for k in range(self.count)]
        return list(self.pool.map(what, range(self.count)))

    def _numbers(self, dt: float) -> tuple[float, ...]:
        p, s = self.solver.p, self.solver.s
        return (
            dt, self.t + dt, self.solver.dx, self.solver.g, s.dry_depth_m, p.mu, p.xi_m_s2,
            p.bulk_density, p.entrainment_coefficient, p.critical_shear_pa, s.max_velocity_m_s,
        )  # fmt: skip

    def share(self) -> None:
        for k in range(self.count - 1):
            (above, _, own_above, _), (below, _, own_below, _) = self.blocks[k], self.blocks[k + 1]
            up = slice(own_above.stop - HALO, own_above.stop)
            down = slice(own_below.start, own_below.start + HALO)
            for a, b in (
                *zip(above.state, below.state, strict=True),
                (above.spans[:, :2], below.spans[:, :2]),
            ):
                b[: own_below.start] = a[up]
                a[own_above.stop :] = b[down]

    def step(self, limit_s: float) -> float:
        solver, s = self.solver, self.solver.s
        if not self.everywhere and self.steps and self.steps % s.window_refresh_steps == 0:
            self.whole()
            self.cut()
        fastest = max(self._each(lambda k: self.blocks[k][0].fastest(s.dry_depth_m)))
        dt = solver._cfl_limit(fastest)
        if self.steps == 0:
            dt = min(dt, math.sqrt(s.cfl * solver.dx / solver.g))
        dt = min(max(dt, s.min_dt_s), limit_s - self.t)
        numbers = self._numbers(dt)

        def one(k: int) -> tuple[float, float]:
            kernel, _, own, bins = self.blocks[k]
            kernel.step(numbers)
            if bins is not None:
                _record(
                    kernel.state[0], kernel.speed, kernel.spans, own.start, own.stop, bins,
                    self.reached[k], self.t + dt,
                )  # fmt: skip
            return (
                _sum_within(kernel.taken, kernel.spans, own.start, own.stop),
                _sum_within(kernel.leaving, kernel.spans, own.start, own.stop),
            )

        for taken, leaving in self._each(one):
            self.entrained += taken * solver.cell_area
            self.left += leaving * solver.cell_area
        if self.count > 1:
            self.share()
        self.t += dt
        self.steps += 1
        return dt

    def whole(self) -> tuple[F64, ...]:
        for kernel, (rows, across), own, _ in self.blocks:
            at = (slice(rows.start + own.start, rows.start + own.stop), across)
            for whole, part in zip(self.state, kernel.state, strict=True):
                whole[at] = part[own]
        return self.state


def bins_of(site: Any) -> NDArray[np.int64]:
    """The stretch of the valley each cell belongs to, one of 400; -1 outside what is recorded."""
    share = site.chainage_m / float(site.chainage_m.max())
    inside = site.offset_m <= cost.CORRIDOR_HALF_WIDTH_M
    return np.where(inside, np.clip((share * 400).astype(np.int64), 0, 399), -1)


def same(a: Sequence[F64], b: Sequence[F64]) -> bool:
    return all(np.array_equal(x, y) for x, y in zip(a, b, strict=True))


def blocks(work: Path, states: Path, cells_m: float, index: int, moment: int, steps: int) -> Any:
    """From a state of a cost run: `steps` steps by the solver as it ships, and by `Blocks` in 1,
    2 and 3 threads. Are the values equal, and what does a step take?"""
    site = cost.corridor(Path("."), cells_m, "confined")
    found = [
        p
        for kind in ("state", "settled")
        if (p := states / f"{kind}_confined_{cells_m:g}_{index:03d}_{moment}.npz").exists()
    ]
    h, hu, hv = cost.load_state(found[0])
    solver, _, recorder = cost.set_up(site, index, HORIZON_S)
    bins = bins_of(site)
    row: dict[str, Any] = {"cells_m": cells_m, "member": index, "moment": moment, "steps": steps}
    row["wet_cells"] = int((h > 0.02).sum())

    # the solver as it ships, with the recorder of the ensemble
    marks: list[tuple[float, float, float]] = []
    last: list[F64] = []

    class Done(Exception):  # noqa: N818
        pass

    def see(t: float, dt: float, depth: F64, u: F64, v: F64) -> None:
        recorder(t, dt, depth, u, v)
        marks.append((time.process_time(), time.perf_counter(), t))
        if len(marks) == steps + 1:
            last.extend((np.array(depth), depth * u, depth * v))
            raise Done

    with suppress(Done):
        solver.run(h, initial_hu=hu, initial_hv=hv, observers=[see])
    row["as_it_ships"] = {
        "processor_ms_a_step": 1e3 * (marks[-1][0] - marks[0][0]) / steps,
        "clock_ms_a_step": 1e3 * (marks[-1][1] - marks[0][1]) / steps,
    }
    first: tuple[F64, ...] = ()
    for count in (1, 2, 3):
        run = Blocks(solver, h, hu, hv, count, bins)
        run.step(HORIZON_S)
        began = time.process_time(), time.perf_counter()
        for _ in range(steps):
            run.step(HORIZON_S)
        took = time.process_time() - began[0], time.perf_counter() - began[1]
        whole = tuple(a.copy() for a in run.whole())
        first = first or whole
        row[f"{count} block{'s' * (count > 1)}"] = {
            "processor_ms_a_step": 1e3 * took[0] / steps,
            "clock_ms_a_step": 1e3 * took[1] / steps,
            "equal_to_the_solver": bool(
                np.array_equal(whole[0], last[0]) and run.t == marks[-1][2]
            ),
            "equal_to_one_block": same(whole, first),
        }
    row["load_average"] = round(os.getloadavg()[0], 1)
    return row


# -- cells of two sizes along the grid -------------------------------------------------------------

COARSE_M, FINE_M, RATIO = 60.0, 15.0, 4
EDGE_M = 480.0
"""Ground beyond its seam that each region computes as well, and throws away after each step."""


@dataclass
class Region:
    low: float
    high: float
    dx: float
    grid: Blocks
    x: F64
    own: NDArray[np.bool_]

    def volume(self, where: NDArray[np.bool_]) -> float:
        return float(self.water[0][1][where].sum()) * self.dx

    @property
    def water(self) -> tuple[F64, ...]:
        return self.grid.blocks[0][0].state


def plain_solver(bed: F64, dx: float, mu: float, xi: float) -> VoellmySolver:
    """The solver as `ae.march` sets it up."""
    return VoellmySolver(
        bed=bed,
        domain_mask=np.ones(bed.shape, dtype=bool),
        outflow_mask=np.zeros(bed.shape, dtype=bool),
        erodible_depth=np.zeros(bed.shape),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e7,
            ice_fraction=0.4,
            release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=0.0,
            mu=mu,
            xi_m_s2=xi,
            critical_shear_pa=0.0,
        ),
        settings=SolverSettings(
            resolution_m=dx,
            max_time_s=size.GIVE_UP_S,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )


def nested(bed: str, fine: list[tuple[float, float]]) -> dict[str, Any]:
    """Arrivals on a bed of `runout_cell_size.py` with 15 m cells in the intervals `fine` and 60 m
    cells elsewhere. The limits of the intervals are multiples of 60 m."""
    ground, length, stations, (low, high, depth), mu, xi = size.strip_of(bed)
    length = 60.0 * math.ceil((length + 60.0) / 60.0)
    cuts = sorted({0.0, length, *(x for span in fine for x in span)})
    regions: list[Region] = []
    for a, b in pairwise(cuts):
        dx = FINE_M if any(p <= a and b <= q for p, q in fine) else COARSE_M
        start, end = max(a - EDGE_M, 0.0), min(b + EDGE_M, length)
        x, z = l2.cell_means(lambda s, start=start: ground(s + start), end - start, dx)  # type: ignore[misc]
        x = x + start
        h = depth * l2.covered(x, dx, low, high) * np.ones((3, 1))
        solver = plain_solver(z * np.ones((3, 1)), dx, mu, xi)
        regions.append(
            Region(
                a, b, dx, Blocks(solver, h, 0 * h, 0 * h, 1, everywhere=True), x, (x > a) & (x < b)
            )
        )
    watches = [ae.Slab((np.arange(round(length / 15.0)) + 0.5) * 15.0, 15.0, s) for s in stations]
    began, cell_steps, t = time.process_time(), 0, 0.0
    start_volume = sum(r.volume(r.own) for r in regions)
    unpaid = [0.0] * max(len(regions) - 1, 1)
    while t < size.GIVE_UP_S and any(w.arrival is None for w in watches):
        # one step of the coarse cells, or as many short ones as the fine cells need
        limits = []
        for r in regions:
            kernel = r.grid.blocks[0][0]
            # water put into the edge may lie outside the columns the kernel knows to be wet
            start_spans(*kernel.state[:3], kernel.spans)
            fastest = kernel.fastest(r.grid.solver.s.dry_depth_m)
            limits.append(r.grid.solver._cfl_limit(fastest) * (RATIO if r.dx == FINE_M else 1))
        dt = min(*limits, size.GIVE_UP_S - t, math.sqrt(0.45 * 15.0 / GRAVITY) if t == 0.0 else 1e9)
        crossed: list[dict[float, float]] = []
        for r in regions:
            beyond = {r.low: r.x < r.low, r.high: r.x > r.high}
            before = {at: r.volume(where) for at, where in beyond.items()}
            parts = RATIO if r.dx == FINE_M else 1
            kernel = r.grid.blocks[0][0]
            for k in range(parts):
                if k:
                    kernel.fastest(r.grid.solver.s.dry_depth_m)
                kernel.step(r.grid._numbers(dt / parts))
                cell_steps += int((kernel.state[0][1] > 0.0).sum())
            crossed.append(
                {
                    at: (r.volume(where) - before[at]) * (1.0 if at == r.high else -1.0)
                    for at, where in beyond.items()
                }
            )
        for k in range(len(regions) - 1):
            left, right = regions[k], regions[k + 1]
            at = left.high
            by = crossed[k][at], crossed[k + 1][at]
            # the finer side is believed; the coarse cell at the seam takes the difference
            if left.dx >= right.dx:
                cell, r, due = int(np.flatnonzero(left.own)[-1]), left, by[0] - by[1]
            else:
                cell, r, due = int(np.flatnonzero(right.own)[0]), right, by[0] - by[1]
            due += unpaid[k]
            old = float(r.water[0][1, cell])
            new = max(old + due / r.dx, 0.0)
            unpaid[k] = due - (new - old) * r.dx
            for a in r.water[1:3]:
                a[:, cell] *= new / old if old > 0.0 else 0.0
            r.water[0][:, cell] = new
        for r in regions:
            for other in regions:
                into = (r.x > other.low) & (r.x < other.high)
                if other is r or not into.any():
                    continue
                for a, b in zip(r.water[:3], other.water[:3], strict=True):
                    given = b[1][other.own]
                    x = other.x[other.own]
                    if r.dx >= other.dx:
                        m = round(r.dx / other.dx)
                        first = round((float(r.x[into][0]) - r.dx / 2 - other.low) / other.dx)
                        count = int(into.sum())
                        a[:, into] = given[first : first + count * m].reshape(count, m).mean(axis=1)
                    else:
                        a[:, into] = given[
                            np.clip(np.searchsorted(x + other.dx / 2, r.x[into]), 0, x.size - 1)
                        ]
        t += dt
        line = np.concatenate(
            [np.repeat(r.water[0][1][r.own], round(r.dx / FINE_M)) for r in regions]
        )
        for watch in watches:
            watch.see(t, line)
    end = sum(r.volume(r.own) for r in regions)
    return {
        "arrival_s": [w.arrival for w in watches],
        "volume_error": (end + sum(unpaid)) / start_volume - 1.0,
        "volume_not_yet_given_back": sum(unpaid) / start_volume,
        "wet_cell_steps": cell_steps,
        "processor_s": round(time.process_time() - began, 2),
    }


def fine_everywhere_but_the_release(bed: str) -> list[tuple[float, float]]:
    _, length, *_ = size.strip_of(bed)
    return [(1440.0, 60.0 * math.ceil((length + 60.0) / 60.0))]


def fine_where_faults_are(bed: str, kinds: str = "DP") -> list[tuple[float, float]]:
    """The stretches with drops and pools, from 120 m before to 120 m after."""
    family, order, *_ = size.VALLEYS[bed]
    long = size.STRETCHES[family]["length"]
    spans: list[tuple[float, float]] = []
    for i, kind in enumerate(order):
        if kind not in kinds:
            continue
        a, b = l2.HEAD_M + i * long - 120.0, l2.HEAD_M + (i + 1) * long + 120.0
        if spans and spans[-1][1] >= a:
            spans[-1] = (spans[-1][0], b)
        else:
            spans.append((a, b))
    return spans


# -- ground inside a cell as a table ---------------------------------------------------------------


@numba.njit(cache=True)
def _level(volume: float, low: F64) -> float:
    """The level at which a cell with the sub-heights `low`, in rising order, holds `volume`, in m2
    per metre of cell."""
    n, held = low.size, 0.0
    for k in range(1, n):
        more = (low[k] - low[k - 1]) * k / n
        if held + more >= volume:
            return float(low[k - 1] + (volume - held) * n / k)
        held += more
    return float(low[n - 1] + volume - held)


@numba.njit(cache=True)
def _march_tables(
    low: F64, tilt: F64, face: F64, v: F64, dx: float, mu: float, xi: float, t_end: float,
    first: NDArray[np.int64], share: F64, threshold: float, arrival: F64,
) -> float:  # fmt: skip
    """Volumes in cells, speeds at faces (Stelling & Duinmeijer's form of the momentum equation).

    `low`: sub-heights of each cell above its own tilted line, sorted. `tilt`: the height of that
    line at the middle of the cell. `face`: the highest ground between two middles, measured from
    the line of the cell above and of the cell below.
    """
    n = v.size
    u, level = np.zeros(n + 1), np.zeros(n)
    hf, q = np.zeros(n + 1), np.zeros(n + 1)
    start = v.sum()
    t = 0.0
    while t < t_end:
        fastest = 1e-9
        for i in range(n):
            level[i] = _level(v[i], low[i])
            deep = level[i] - low[i, 0]
            fastest = max(fastest, max(abs(u[i]), abs(u[i + 1])) + math.sqrt(GRAVITY * deep))
        dt = min(0.3 * dx / fastest, 5.0, t_end - t)
        for i in range(1, n):
            left = max(level[i - 1] - face[i, 0], 0.0) if v[i - 1] > 0.0 else 0.0
            right = max(level[i] - face[i, 1], 0.0) if v[i] > 0.0 else 0.0
            hf[i] = left if u[i] > 0.0 else right if u[i] < 0.0 else max(left, right)
            q[i] = hf[i] * u[i]
        new = np.zeros(n + 1)
        for i in range(1, n):
            mean = 0.5 * (v[i - 1] + v[i])
            if hf[i] <= 1e-3 or mean <= 1e-3:
                continue
            ql, qr = 0.5 * (q[i - 1] + q[i]), 0.5 * (q[i] + q[i + 1])
            ul = u[i - 1] if ql > 0.0 else u[i]
            ur = u[i] if qr > 0.0 else u[i + 1]
            carried = (qr * ur - ql * ul - u[i] * (qr - ql)) / (dx * mean)
            above, below = tilt[i - 1] + level[i - 1], tilt[i] + level[i]
            # a dry neighbour whose ground is higher is a wall and not a push
            if v[i] <= 0.0:
                below = min(tilt[i] + low[i, 0], above)
            if v[i - 1] <= 0.0:
                above = min(tilt[i - 1] + low[i - 1, 0], below)
            s = u[i] - dt * (carried + GRAVITY * (below - above) / dx)
            s = math.copysign(max(abs(s) - dt * mu * GRAVITY, 0.0), s)
            k = dt * GRAVITY / (xi * max(mean, 1e-3))
            new[i] = 2.0 * s / (1.0 + math.sqrt(1.0 + 4.0 * k * abs(s)))
        u[:] = new
        for i in range(1, n):
            left = max(level[i - 1] - face[i, 0], 0.0) if v[i - 1] > 0.0 else 0.0
            right = max(level[i] - face[i, 1], 0.0) if v[i] > 0.0 else 0.0
            q[i] = (left if u[i] > 0.0 else right) * u[i]
        for i in range(n):  # no cell gives more than it has
            out = max(q[i + 1], 0.0) - min(q[i], 0.0)
            if out * dt > v[i] * dx:
                cut = v[i] * dx / (out * dt)
                if q[i + 1] > 0.0:
                    q[i + 1] *= cut
                if q[i] < 0.0:
                    q[i] *= cut
        for i in range(n):
            v[i] = max(v[i] - dt * (q[i + 1] - q[i]) / dx, 0.0)
        t += dt
        done = True
        for j in range(first.size):
            if math.isnan(arrival[j]):
                deep = 0.0
                for k in range(share.shape[1]):
                    if first[j] + k < n:
                        deep += share[j, k] * v[first[j] + k]
                if deep > threshold:
                    arrival[j] = t
                else:
                    done = False
        if done:
            break
    return float(v.sum() / start - 1.0)


def tables(bed: str, dx: float, how: str, data: str = "true") -> dict[str, Any]:
    """`how`: "mean", "table" or "table, no false dam". The sub-heights are 3.75 m long.

    "table" was the first trial and is badly built, as the independent check found: it takes the top
    of a cliff that only falls for a dam, and the fall across a cell for a hollow. "no false dam"
    gives no table to a cell whose ground never climbs, and counts a crest only where the ground
    climbs to it on the way down the valley.
    """
    ground, length, stations, (low, high, depth), mu, xi = size.strip_of(bed)
    length = 60.0 * math.ceil((length + 60.0) / 60.0)
    k, n = round(dx / 3.75), round(length / dx)
    _, fine = size.bed_cells(ground, length, 3.75, data)
    sub = fine.reshape(n, k)
    mean = sub.mean(axis=1)
    slope = np.gradient(mean, dx)
    away = ((np.arange(k) + 0.5) / k - 0.5) * dx
    x = (np.arange(n) + 0.5) * dx
    if how == "mean":
        sub = mean[:, None] + slope[:, None] * away
    above = sub - mean[:, None] - slope[:, None] * away
    mended = how == "table, no false dam"
    if mended:
        ends = np.append(sub[1:, 0], sub[-1, -1])
        falls = (np.diff(np.column_stack([sub, ends]), axis=1) <= 1e-9).all(axis=1)
        above = np.where(falls[:, None], 0.0, above)
    line = sub.ravel() if how == "mean" else fine
    face = np.full((n + 1, 2), 1e9)
    half = k // 2
    for i in range(1, n):
        reach = slice(i * k - max(half, 1), i * k + max(half, 1))
        for side, cell in ((0, i - 1), (1, i)):
            own = np.arange(reach.start, reach.stop)
            own = own[own // k == cell]
            over = np.zeros(own.size) if how == "mean" else above.ravel()[own]
            face[i, side] = over.max() if own.size else 0.0
    # a crest in the other half cell stops water too
    for i in range(1, 1 if how == "mean" else n):
        near = line[i * k - max(half, 1) : i * k + max(half, 1)]
        crest = float(near.max())
        for side, cell, other in ((0, i - 1, i), (1, i, i - 1)):
            at = mean[cell] + slope[cell] * (dx / 2 if side == 0 else -dx / 2)
            if mended and (side == 1 or crest <= near[0] + 1e-9):
                continue
            if crest > max(at, mean[other]):
                face[i, side] = max(face[i, side], crest - at)
    watches = [ae.Slab(x, dx, s) for s in stations]
    first = np.array([w.cells[0] for w in watches])
    wide = max(w.cells.size for w in watches)
    share = np.zeros((len(watches), wide))
    for j, w in enumerate(watches):
        share[j, : w.cells.size] = w.share
    arrival = np.full(len(watches), np.nan)
    v = depth * l2.covered(x, dx, low, high)
    error = _march_tables(
        np.sort(above, axis=1),
        mean,
        face,
        v,
        dx,
        mu,
        xi,
        size.GIVE_UP_S,
        first,
        share,
        0.5,
        arrival,
    )
    return {
        "arrival_s": [None if math.isnan(a) else float(a) for a in arrival],
        "volume_error": error,
    }


# -- few fine members and many coarse ones ---------------------------------------------------------

MEMBERS = 200
MEMBER_BED = "C PDES, 30 m"


def one_member(index: int, dx: float) -> dict[str, Any]:
    """A member of the registered range on a made-up valley. The depth of the release goes with the
    volume, 30 m at the middle of the range; release band, ice and erosion are left out."""
    drawn = member_values(LIBRARY_SEED, index)
    depth = 30.0 * drawn["release_volume_m3"] / math.sqrt(1.0e7 * 2.0e8)
    name = f"member {index}"
    size.VALLEYS[name] = ("C", "PDES", drawn["mu"], drawn["xi_m_s2"], depth)
    return size.run_strip(name, "solver", dx, "true", 0.0)


# -- the runs --------------------------------------------------------------------------------------

TABLE_BEDS = (*size.POOL_BEDS, *size.DROP_BEDS, *(n for n in size.VALLEYS if n[0] in "BC"))
NEST_BEDS = tuple(n for n in size.VALLEYS if n[0] in "BC")


def work_list(trial: str) -> Iterator[tuple[str, dict[str, Any]]]:
    if trial == "nested":
        for bed in NEST_BEDS:
            _, length, *_ = size.strip_of(bed)
            whole = [(0.0, 60.0 * math.ceil((length + 60.0) / 60.0))]
            for name, fine in (
                ("15 m everywhere", whole),
                ("60 m everywhere", []),
                ("15 m but for the release", fine_everywhere_but_the_release(bed)),
                ("15 m at drops and pools", fine_where_faults_are(bed)),
            ):
                yield "nested", {"bed": bed, "name": name, "fine": fine}
    if trial == "tables":
        for bed in TABLE_BEDS:
            for dx in (60.0, 30.0, 15.0, 7.5):
                for how in ("table", "mean"):
                    yield "tables", {"bed": bed, "dx": dx, "how": how}
        for bed in TABLE_BEDS:
            for dx in (60.0, 30.0, 15.0, 7.5):
                yield "tables", {"bed": bed, "dx": dx, "how": "table, no false dam"}
    if trial == "members":
        for dx in size.CELLS_M:
            for index in range(MEMBERS):
                yield "members", {"index": index, "dx": dx}


def do(task: tuple[str, dict[str, Any], str]) -> str:
    kind, options, path = task
    began = time.process_time()
    try:
        if kind == "nested":
            result = nested(options["bed"], [tuple(s) for s in options["fine"]])
        elif kind == "tables":
            result = tables(options["bed"], options["dx"], options["how"])
        else:
            result = one_member(options["index"], options["dx"])
    except Exception as failure:
        result = {"failed": f"{type(failure).__name__}: {failure}"}
    took = round(time.process_time() - began, 2)
    row = {"trial": kind, "options": options, "result": result, "processor_s": took}
    Path(path).write_text(json.dumps(row) + "\n", encoding="utf-8")
    return json.dumps(row)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", choices=("blocks", "nested", "tables", "members"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--states", type=Path, help="the folder of runout_cell_cost.py")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    if args.trial == "blocks":
        ten = cost.chosen()
        for cells_m, steps in ((60.0, 400), (30.0, 150), (15.0, 50)):
            for index in (ten[0], ten[4], ten[8]):
                for moment in (2, 4):
                    path = args.work / f"blocks_{cells_m:g}_{index:03d}_{moment}.json"
                    if not path.exists():
                        row = blocks(args.work, args.states, cells_m, index, moment, steps)
                        path.write_text(json.dumps({"trial": "blocks", **row}) + "\n")
                        sys.stdout.write(json.dumps(row) + "\n")
                        sys.stdout.flush()
        return
    left = []
    for i, (kind, options) in enumerate(work_list(args.trial)):
        path = args.work / f"{kind}_{i:04d}.json"
        if not path.exists():
            left.append((kind, options, str(path)))
    with Pool(args.workers) as pool:
        for line in pool.imap_unordered(do, left):
            sys.stdout.write(line + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
