"""A scheme on fine square cells that knows nothing of the valley, to judge `valley_mesh`.

Research code, used by nothing. **NOT r.avaflow.** Made-up valleys only. An AI agent wrote it and no
person has reviewed it. It is the scheme of `runout_valley_third.py` in two dimensions: speeds
stand on the faces of the cells and depths in the middle, the drive is the fall of the level from
cell to cell, speeds are
carried upwind in the form that keeps momentum (after Stelling and Duinmeijer 2003, from
memory, the paper was not opened). There is no Riemann solver, no slope within a cell and no
reconstruction of the bed. Plain, it is of first order; `sloped` carries the speeds with a limited
slope, which the older program does not. It shares with the prototype the equations, the
formula of the ground and the reading of arrivals, and no part of the scheme.

Used by `scripts/runout_valley_mesh.py`; see `reports/runout/VALLEY_MESH_PLAN.md`, section 4.
"""

from __future__ import annotations

import math
import time
from typing import Any

import numba
import numpy as np
from numpy.typing import NDArray

from serac.models.runout import valley_mesh_cases as cases

F64 = NDArray[np.float64]
I64 = NDArray[np.int64]
G = 9.80665
WET_M = 1e-6


@numba.njit(cache=True)  # type: ignore[untyped-decorator]
def _carried(q: float, far: float, here: float, there: float, past: float, sloped: bool) -> float:
    """The speed that the discharge `q` carries through a face between `here` and `there`.

    Upwind, and with `sloped` a limited half step further: `far` and `past` are one place beyond."""
    if q > 0.0:
        value, back, on = here, here - far, there - here
    else:
        value, back, on = there, there - past, here - there
    if sloped and back * on > 0.0:
        value += 0.5 * math.copysign(min(abs(back), abs(on)), on)
    return value


@numba.njit(cache=True)  # type: ignore[untyped-decorator]
def _march(
    h: F64, b: F64, cos: F64, u: F64, v: F64, dx: float, mu: float, xi: float, t: float,
    t_stop: float, lo: I64, hi: I64, marks: F64, arrival: F64, peak: F64, work: F64, counts: F64,
    sloped: bool,
) -> float:  # fmt: skip
    """`u[i, j]` stands between `(i - 1, j)` and `(i, j)`, `v[i, j]` between
    `(i, j - 1)` and `(i, j)`.
    `lo`, `hi`: the wet cells of each row, with a margin."""
    ni, nj = h.shape
    qu, qv, hu, hv, un, vn = work[0], work[1], work[2], work[3], work[4], work[5]
    while t < t_stop:
        rate = 1e-9
        for i in range(1, ni - 1):
            for j in range(lo[i], hi[i]):
                if h[i, j] > WET_M:
                    c = math.sqrt(G * h[i, j])
                    a = max(abs(u[i, j]), abs(u[i + 1, j])) + max(abs(v[i, j]), abs(v[i, j + 1]))
                    rate = max(rate, (a + 2.0 * c) / dx)
        dt = min(0.45 / rate, t_stop - t)
        for turn in range(2):  # discharges with the old speeds, then with the new
            for i in range(1, ni - 1):
                for j in range(min(lo[i], lo[i - 1]), max(hi[i], hi[i - 1])):
                    s = u[i, j]
                    down = h[i - 1, j] + b[i - 1, j] > h[i, j] + b[i, j]
                    hu[i, j] = h[i - 1, j] if s > 0.0 or (s == 0.0 and down) else h[i, j]
                    qu[i, j] = hu[i, j] * s
                for j in range(lo[i], hi[i] + 1):
                    s = v[i, j]
                    down = h[i, j - 1] + b[i, j - 1] > h[i, j] + b[i, j]
                    hv[i, j] = h[i, j - 1] if s > 0.0 or (s == 0.0 and down) else h[i, j]
                    qv[i, j] = hv[i, j] * s
            if turn == 1:
                break
            for i in range(1, ni - 1):
                for j in range(min(lo[i], lo[i - 1]), max(hi[i], hi[i - 1])):
                    un[i, j] = 0.0
                    left, right = h[i - 1, j], h[i, j]
                    wl, wr = left + b[i - 1, j], right + b[i, j]
                    if (
                        hu[i, j] <= WET_M
                        or (right <= WET_M and wl <= b[i, j])
                        or (left <= WET_M and wr <= b[i - 1, j])
                    ):
                        continue
                    here = u[i, j]
                    q = 0.5 * (qu[i, j] + qu[i + 1, j])
                    a, c, d, e, f = u[i - 1, j], u[i + 1, j], u[i, j - 1], u[i, j + 1], here
                    far = u[min(i + 2, ni), j]
                    carried = q * (_carried(q, a, here, c, far, sloped) - here)
                    q = 0.5 * (qu[i - 1, j] + qu[i, j])
                    carried -= q * (_carried(q, u[max(i - 2, 0), j], a, here, c, sloped) - here)
                    q = 0.5 * (qv[i - 1, j + 1] + qv[i, j + 1])
                    far = u[i, min(j + 2, nj)]
                    carried += q * (_carried(q, d, here, e, far, sloped) - here)
                    q = 0.5 * (qv[i - 1, j] + qv[i, j])
                    carried -= q * (_carried(q, u[i, max(j - 2, 0)], d, f, e, sloped) - here)
                    k = 0.5 * (cos[i - 1, j] + cos[i, j])
                    speed = here - dt / dx * carried / max(0.5 * (left + right), WET_M)
                    speed -= dt * G * k * (wr - wl) / dx
                    other = 0.25 * (v[i - 1, j] + v[i, j] + v[i - 1, j + 1] + v[i, j + 1])
                    size, before = math.hypot(speed, other), math.hypot(here, other)
                    if size > 0.0:
                        hold = max(0.0, 1.0 - dt * mu * G * k / size)
                        drag = 1.0 + dt * G * max(before, 0.5 * size) / (xi * hu[i, j])
                        un[i, j] = speed * hold / drag
                for j in range(lo[i], hi[i] + 1):
                    vn[i, j] = 0.0
                    left, right = h[i, j - 1], h[i, j]
                    wl, wr = left + b[i, j - 1], right + b[i, j]
                    if (
                        hv[i, j] <= WET_M
                        or (right <= WET_M and wl <= b[i, j])
                        or (left <= WET_M and wr <= b[i, j - 1])
                    ):
                        continue
                    here = v[i, j]
                    q = 0.5 * (qv[i, j] + qv[i, j + 1])
                    a, c, d, e, f = v[i, j - 1], v[i, j + 1], v[i - 1, j], v[i + 1, j], here
                    far = v[i, min(j + 2, nj)]
                    carried = q * (_carried(q, a, here, c, far, sloped) - here)
                    q = 0.5 * (qv[i, j - 1] + qv[i, j])
                    carried -= q * (_carried(q, v[i, max(j - 2, 0)], a, here, c, sloped) - here)
                    q = 0.5 * (qu[i + 1, j - 1] + qu[i + 1, j])
                    far = v[min(i + 2, ni), j]
                    carried += q * (_carried(q, d, here, e, far, sloped) - here)
                    q = 0.5 * (qu[i, j - 1] + qu[i, j])
                    carried -= q * (_carried(q, v[max(i - 2, 0), j], d, f, e, sloped) - here)
                    k = 0.5 * (cos[i, j - 1] + cos[i, j])
                    speed = here - dt / dx * carried / max(0.5 * (left + right), WET_M)
                    speed -= dt * G * k * (wr - wl) / dx
                    other = 0.25 * (u[i, j - 1] + u[i, j] + u[i + 1, j - 1] + u[i + 1, j])
                    size, before = math.hypot(speed, other), math.hypot(here, other)
                    if size > 0.0:
                        hold = max(0.0, 1.0 - dt * mu * G * k / size)
                        drag = 1.0 + dt * G * max(before, 0.5 * size) / (xi * hv[i, j])
                        vn[i, j] = speed * hold / drag
            for i in range(1, ni - 1):
                for j in range(min(lo[i], lo[i - 1]), max(hi[i], hi[i - 1])):
                    u[i, j] = un[i, j]
                for j in range(lo[i], hi[i] + 1):
                    v[i, j] = vn[i, j]
        t += dt
        counts[0] += 1.0
        for i in range(1, ni - 1):
            for j in range(lo[i], hi[i]):
                before = h[i, j]
                out = (qu[i + 1, j] - qu[i, j] + qv[i, j + 1] - qv[i, j]) * dt / dx
                if out == 0.0 and before == 0.0:
                    continue
                depth = before - out
                if depth < 0.0:
                    counts[2] -= depth
                    depth = 0.0
                h[i, j] = depth
                if depth > WET_M:
                    counts[1] += 1.0
                if depth > peak[i, j]:
                    peak[i, j] = depth
                    for m in range(len(marks)):
                        if depth > marks[m] and math.isnan(arrival[m, i, j]):
                            arrival[m, i, j] = t
        for i in range(1, ni - 1):  # the margin: three cells around what is wet
            if hi[i] <= lo[i]:
                continue
            first, last = -1, -1
            for j in range(lo[i], hi[i]):
                if h[i, j] > 0.0:
                    if first < 0:
                        first = j
                    last = j
            if first < 0:
                continue
            for n in range(max(i - 2, 1), min(i + 3, ni - 1)):
                near, far = max(first - 3, 1), min(last + 4, nj - 1)
                if hi[n] <= lo[n]:
                    lo[n], hi[n] = near, far
                else:
                    lo[n], hi[n] = min(lo[n], near), max(hi[n], far)
    return t


class Squares:
    """A valley on square cells, the map turned by `angle` degrees against them."""

    def __init__(self, valley: cases.Valley, dx: float, angle: float = 0.0, half_m: float = 250.0):
        self.valley, self.dx, self.angle = valley, dx, angle
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        places = []
        for reach in valley.reaches:
            knots = np.arange(0.0, reach.line.length + 1.0, 20.0)
            places.append(reach.line.points(knots))
        p = np.concatenate(places)
        turned = np.column_stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c])
        low, high = turned.min(axis=0) - half_m, turned.max(axis=0) + half_m
        nx, ny = (int(v) + 1 for v in (high - low) / dx)
        # the middle of a cell never lies on the line by design: the corner is not moved to fit it
        self.gx, self.gy = np.meshgrid(
            low[0] + (np.arange(nx) + 0.5) * dx, low[1] + (np.arange(ny) + 0.5) * dx, indexing="ij"
        )
        self.x, self.y = self.gx * c + self.gy * s, -self.gx * s + self.gy * c
        near = np.zeros(self.x.shape, dtype=bool)
        reach_m = half_m + 2 * dx
        for q in turned[:: max(1, int(half_m / 80.0))]:
            i0, i1 = (int((q[0] + side * reach_m - low[0]) / dx) for side in (-1, 1))
            j0, j1 = (int((q[1] + side * reach_m - low[1]) / dx) for side in (-1, 1))
            near[max(i0, 0) : i1 + 1, max(j0, 0) : j1 + 1] = True
        self.near = near
        shape = self.x.shape
        self.bed = np.full(shape, 1e5)
        self.place, self.away = np.zeros(shape), np.full(shape, 1e9)
        self.which = np.full(shape, -1, dtype=np.int64)
        z, place, away, which = valley.look(self.x[near], self.y[near])
        self.bed[near], self.place[near], self.away[near], self.which[near] = z, place, away, which
        self.release = np.zeros(shape)
        self.release[near] = valley.released(self.x[near], self.y[near])

    def means(self, across: int = 4) -> tuple[F64, F64]:
        """Ground and release as means over the cell instead of their values in its middle."""
        c, s = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        bed, release = np.zeros_like(self.bed), np.zeros_like(self.bed)
        gx, gy = self.gx[self.near], self.gy[self.near]
        for i in range(across):
            for j in range(across):
                px = gx + self.dx * ((i + 0.5) / across - 0.5)
                py = gy + self.dx * ((j + 0.5) / across - 0.5)
                x, y = px * c + py * s, -px * s + py * c
                bed[self.near] += self.valley.ground(x, y) / across**2
                release[self.near] += self.valley.released(x, y) / across**2
        bed[~self.near] = 1e5
        return bed, release

    def arrivals(self, times: F64) -> list[float | None]:
        on = self.near
        return cases.arrivals(
            self.valley, self.place[on], self.away[on], self.which[on], times[on], self.dx
        )


def run(
    valley: cases.Valley, dx: float, angle: float = 0.0, *, t_end: float | None = None,
    marks: tuple[float, ...] = (0.02, 0.5), after: float = 1.02, mu: float = cases.MU,
    xi: float = cases.XI, limit_s: float = 3600.0, sloped: bool = True,
    at_s: float | None = None,
) -> dict[str, Any]:  # fmt: skip
    """One run until a little after the last arrival. `state` is the flow at `at_s`, if given."""
    grid = Squares(valley, dx, angle)
    gx, gy = np.gradient(np.where(grid.near, grid.bed, np.nan), dx)
    cos = np.nan_to_num(1.0 / np.sqrt(1.0 + gx * gx + gy * gy), nan=1.0)
    h = grid.release.copy()
    ni, nj = h.shape
    lo, hi = np.zeros(ni, dtype=np.int64), np.zeros(ni, dtype=np.int64)
    for i in np.flatnonzero((h > 0.0).any(axis=1)):
        wet = np.flatnonzero(h[i] > 0.0)
        for n in range(max(i - 2, 1), min(i + 3, ni - 1)):
            a, b = max(wet[0] - 3, 1), min(wet[-1] + 4, nj - 1)
            lo[n], hi[n] = (a, b) if hi[n] <= lo[n] else (min(lo[n], a), max(hi[n], b))
    levels = np.asarray(marks)
    arrival = np.full((len(marks), ni, nj), np.nan)
    for m, level in enumerate(marks):
        arrival[m][h > level] = 0.0
    peak, work, counts = h.copy(), np.zeros((6, ni + 1, nj + 1)), np.zeros(3)
    u, v = np.zeros((ni + 1, nj + 1)), np.zeros((ni + 1, nj + 1))
    volume = math.fsum(h.ravel()) * dx * dx
    begun, t, last = time.process_time(), 0.0, None
    end = valley.t_end if t_end is None else t_end
    stopped, seen = False, None
    while t < end:
        stop = min(t + 5.0, end)
        if at_s is not None and t < at_s:
            stop = min(stop, at_s)
        t = _march(h, grid.bed, cos, u, v, dx, mu, xi, t, stop, lo, hi, levels,
                   arrival, peak, work, counts, sloped)  # fmt: skip
        if at_s is not None and seen is None and t >= at_s:
            seen = h.copy(), peak.copy()
        if t_end is None and last is None:
            last = grid.arrivals(arrival[-1])[-1]
        if t_end is None and last is not None and t > max(after * last + 5.0, at_s or 0.0):
            break
        if time.process_time() - begun > limit_s:
            stopped = True
            break
    return {
        "arrival_s": {str(m): grid.arrivals(arrival[n]) for n, m in enumerate(marks)},
        "steps": int(counts[0]),
        "cell_steps": float(counts[1]),
        "release_m3": volume,
        "mass_error": (math.fsum(h.ravel()) * dx * dx - volume) / volume,
        "clipped_m3": float(counts[2]) * dx * dx,
        "ended_s": t,
        "stopped_by_its_time_limit": stopped,
        "cpu_s": time.process_time() - begun,
        "state": (grid, *(seen or (h, peak))),
    }
