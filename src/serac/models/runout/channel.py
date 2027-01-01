"""Flow along the line of a valley, with a cross-section in every cell. Research code.

**Nothing in the pipeline calls this.** It was tried on made-up ground only, never on an event, and
no person has reviewed it. Plan, equations and limits: `reports/runout/CHANNEL_MODEL_PLAN.md`. What
came out: ADR-0037.

One velocity and one level surface per section, Voellmy friction taken strip by strip, one phase:

    dA/dt + dQ/dx = 0
    dQ/dt + d(Q U)/dx = -g Ac d(eta)/dx - sign(Q) (mu g Ac + g Ac Q^2 / (xi K^2))

It cannot spread over a fan, climb the outside of a bend, leave its valley or start a slide.

Finite volumes with hydrostatic reconstruction (Audusse et al. 2004, doi:10.1137/s1064827503431090)
carried over to sections. At a face the higher bed counts, both sides use the section of the face,
and what the pressure does on the step goes back to the cell. So level water stays at rest over any
bed and any sections, as long as it does not touch the open lower end.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

import numba
import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
CFL = 0.4
DRY_M = 1e-3
"""Below this depth water has no speed."""
LOWEST_M, RATIO = 1e-3, 1.08
"""First depth of the tables and the step from one to the next."""
AREA, SURFACE_WIDTH, WEIGHT, PRESSURE, CONVEYANCE = range(5)
Friction = Literal["strips", "mean depth"]


# -- sections -----------------------------------------------------------------------------------


def _power(x: F64, power: float) -> F64:
    """`x ** power` for halves and whole numbers, several times faster than NumPy's own."""
    out: F64 = np.asarray(np.sqrt(x) if power % 1.0 else np.ones_like(x), dtype=np.float64)
    for _ in range(int(power)):
        out = np.asarray(out * x, dtype=np.float64)
    return out


def _over_segments(depth: F64, width: F64, power: float, weight: F64) -> F64:
    """Sum over the segments of `weight` times the integral of `depth ** power`, exactly.

    `depth` is that at the points of the polygon, `(..., points)`, negative where the ground is dry.
    """
    a, b = depth[..., :-1], depth[..., 1:]
    wet_a, wet_b = np.maximum(a, 0.0), np.maximum(b, 0.0)
    difference = b - a
    level = np.abs(difference) < 1e-9 * np.maximum(1.0, np.abs(a))
    rising = (_power(wet_b, power + 1.0) - _power(wet_a, power + 1.0)) / np.where(
        level, 1.0, difference
    )
    mean = np.where(level, np.where(a > 0.0, _power(wet_a, power), 0.0), rising / (power + 1.0))
    total: F64 = (mean * width * weight).sum(axis=-1)
    return total


def section_tables(
    y: F64, z: F64, along: F64, highest_m: float, friction: Friction, side_slope: bool
) -> F64:
    """Logarithms of the five integrals, `(sections, depths, 5)`.

    `z` is height above the lowest point, `(sections, points)`; `along` the slope of the valley.
    Beyond the last point on each side stands a wall.
    """
    depths = LOWEST_M * RATIO ** np.arange(math.ceil(math.log(highest_m / LOWEST_M, RATIO)) + 1)
    width = np.diff(y)
    # sections that are the same, to a micrometre, are worked out once
    every = np.asarray(np.round(np.c_[z, along], 6), dtype=np.float64)
    kinds, which = np.unique(every, axis=0, return_inverse=True)
    z, along = np.asarray(kinds[:, :-1]), np.asarray(kinds[:, -1])
    out = np.empty((len(z), len(depths), 5))
    for at in range(0, len(z), 200):  # a few at a time, or a long valley fills the memory
        part = slice(at, at + 200)
        rise = np.diff(z[part], axis=1) / width if side_slope else np.zeros((1, len(width)))
        c = (1.0 / np.sqrt(1.0 + rise**2 + along[part, None] ** 2))[:, None, :]
        depth = depths[None, :, None] - z[part][:, None, :]
        one = np.ones_like(c)
        area = _over_segments(depth, width, 1.0, one)
        # the width at the depth itself, so that a flat floor counts as soon as it is wet
        surface = _over_segments(depth, width, 0.0, one)
        weight = _over_segments(depth, width, 1.0, c)
        out[part, :, AREA], out[part, :, SURFACE_WIDTH], out[part, :, WEIGHT] = (
            area,
            surface,
            weight,
        )
        out[part, :, PRESSURE] = _over_segments(depth, width, 2.0, c) / 2.0
        out[part, :, CONVEYANCE] = (
            _over_segments(depth, width, 1.5, np.sqrt(c))
            if friction == "strips"
            else area * np.sqrt(weight / surface)
        )
    return np.asarray(np.log(out)[which.ravel()], dtype=np.float64)


@dataclass(frozen=True)
class Channel:
    """A valley cut into cells of `dx` metres along its line."""

    dx: float
    bed: F64
    """The lowest point of the section in each cell, from the top down the valley."""
    cells: F64
    faces: F64
    """Tables of `section_tables`, for the cells and for the faces between them."""

    @classmethod
    def build(
        cls,
        dx: float,
        bed: F64,
        y: F64,
        z: F64,
        *,
        highest_m: float = 200.0,
        friction: Friction = "strips",
        side_slope: bool = True,
    ) -> Channel:
        """`z`: heights of the ground above `bed` at the distances `y` from the line."""
        if z.shape != (len(bed), len(y)) or len(bed) < 3:
            raise ValueError(f"{len(bed)} beds and {len(y)} points do not fit heights {z.shape}")
        if not (np.isfinite(bed).all() and np.isfinite(z).all()):
            raise ValueError("the ground has gaps")
        if not (np.diff(y) > 0.0).all() or np.abs(z.min(axis=1)).max() > 1e-9:
            raise ValueError("`y` must grow, and the lowest height of each section must be 0")
        fall = np.diff(bed) / dx
        before, after = np.r_[0.0, fall], np.r_[fall, 0.0]
        gentler = np.where(before * after > 0, np.minimum(np.abs(before), np.abs(after)), 0.0)
        between = (z[:-1] + z[1:]) / 2.0
        between -= between.min(axis=1, keepdims=True)
        between = np.vstack([z[:1], between, z[-1:]])
        slope = np.r_[gentler[0], (gentler[:-1] + gentler[1:]) / 2.0, gentler[-1]]
        make = (highest_m, friction, side_slope)
        return cls(
            dx=dx,
            bed=bed.astype(np.float64),
            cells=section_tables(y, z, gentler, *make),
            faces=section_tables(y, between, slope, *make),
        )

    def of_depth(self, which: int, depth: F64) -> F64:
        """One integral of the section in every cell, at the depth there."""
        values = [_read(self.cells[i], *_place(h, self.cells), which) for i, h in enumerate(depth)]
        return np.array(values, dtype=np.float64)

    @property
    def x(self) -> F64:
        return np.asarray((np.arange(len(self.bed)) + 0.5) * self.dx, dtype=np.float64)


# -- the scheme ---------------------------------------------------------------------------------


def _njit[F: Callable[..., Any]](function: F) -> F:
    """Compiled at the first call, and kept on disk where there is a place for it."""
    njit: Any = numba.njit
    try:
        return cast(F, njit(cache=True, error_model="numpy")(function))
    except RuntimeError:
        return cast(F, njit(error_model="numpy")(function))


_STEP = math.log(RATIO)
_LOWEST = math.log(LOWEST_M)


@_njit
def _place(depth: float, tables: Any) -> tuple[int, float]:
    """The row of a table below `depth`, and how far on; -1 where it is dry."""
    if depth <= 0.0:
        return -1, 0.0
    place = (math.log(depth) - _LOWEST) / _STEP
    k = min(max(int(place), 0), tables.shape[1] - 2)
    return k, place - k


@_njit
def _read(table: Any, k: int, part: float, which: int) -> float:
    """One integral at a place: straight on logarithms, beyond the ends of the table too."""
    if k < 0:
        return 0.0
    return math.exp(table[k, which] + part * (table[k + 1, which] - table[k, which]))


@_njit
def _depth(table: Any, area: float) -> float:
    """The depth at which the section holds `area`: the inverse of `_read`."""
    if area <= 0.0:
        return 0.0
    wanted, low, high = math.log(area), 0, len(table) - 1
    while high - low > 1:
        middle = (low + high) // 2
        if table[middle, AREA] <= wanted:
            low = middle
        else:
            high = middle
    place = low + (wanted - table[low, AREA]) / (table[low + 1, AREA] - table[low, AREA])
    return math.exp(_LOWEST + place * _STEP)


@_njit
def _minmod(a: float, b: float) -> float:
    """The smaller of two slopes, 0 where they differ in sign.

    A steeper choice, the mean of the two up to twice the smaller, brought the front of a dam break
    nearer to the exact one and flow over drops of 60 m half as late again: ADR-0037.
    """
    if a * b <= 0.0:
        return 0.0
    return a if abs(a) < abs(b) else b


@_njit
def _celerity(table: Any, k: int, part: float) -> float:
    """`sqrt(g Ac / width)`, the speed of long waves in a section."""
    if k < 0:
        return 0.0
    ratio = table[k, WEIGHT] - table[k, SURFACE_WIDTH]
    ahead = table[k + 1, WEIGHT] - table[k + 1, SURFACE_WIDTH]
    return math.sqrt(GRAVITY * math.exp(ratio + part * (ahead - ratio)))


@_njit
def _state(area: Any, flow: Any, cells: Any, h: Any, u: Any) -> None:
    for i in range(len(area)):
        h[i] = _depth(cells[i], area[i])
        u[i] = flow[i] / area[i] if h[i] > DRY_M else 0.0


@_njit
def _euler(
    area: Any,
    flow: Any,
    h: Any,
    u: Any,
    bed: Any,
    cells: Any,
    faces: Any,
    dx: float,
    dt: float,
    mu: float,
    xi: float,
) -> tuple[Any, Any, Any, Any, float]:
    """One step of flow, then friction. Also what left at the lower end; the upper is a wall."""
    n, g = len(area), GRAVITY
    dh, dw, du = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(1, n - 1):
        if h[i] <= DRY_M:
            continue
        above = h[i] - h[i - 1] + bed[i] - bed[i - 1]
        below = h[i + 1] - h[i] + bed[i + 1] - bed[i]
        wet_above, wet_below = h[i - 1] > DRY_M, h[i + 1] > DRY_M
        if (wet_above or above >= 0.0) and (wet_below or below <= 0.0):  # not beside a dry bank
            dh[i] = _minmod(h[i] - h[i - 1], h[i + 1] - h[i])
            dw[i] = _minmod(above, below)
            if wet_above and wet_below:
                du[i] = _minmod(u[i] - u[i - 1], u[i + 1] - u[i])
    mass, push_up, push_down = np.zeros(n + 1), np.zeros(n + 1), np.zeros(n + 1)
    for f in range(1, n):  # the face between the cells f - 1 and f
        a, b = f - 1, f
        h_a, h_b = h[a] + dh[a] / 2.0, h[b] - dh[b] / 2.0
        w_a, w_b = h[a] + bed[a] + dw[a] / 2.0, h[b] + bed[b] - dw[b] / 2.0
        top = max(w_a - h_a, w_b - h_b)
        s_a = min(max(w_a - top, 0.0), h_a)
        s_b = min(max(w_b - top, 0.0), h_b)
        if s_a <= 0.0 and s_b <= 0.0:
            continue
        table = faces[f]
        at_a, at_b = _place(s_a, faces), _place(s_b, faces)
        u_a, u_b = u[a] + du[a] / 2.0, u[b] - du[b] / 2.0
        area_a, area_b = _read(table, *at_a, AREA), _read(table, *at_b, AREA)
        p_a, p_b = g * _read(table, *at_a, PRESSURE), g * _read(table, *at_b, PRESSURE)
        c_a, c_b = _celerity(table, *at_a), _celerity(table, *at_b)
        slow, fast = min(u_a - c_a, u_b - c_b, 0.0), max(u_a + c_a, u_b + c_b, 0.0)
        if fast - slow <= 0.0:
            continue
        q_a, q_b, both = area_a * u_a, area_b * u_b, slow * fast
        span = fast - slow
        mass[f] = (fast * q_a - slow * q_b + both * (area_b - area_a)) / span
        along = (fast * (q_a * u_a + p_a) - slow * (q_b * u_b + p_b) + both * (q_b - q_a)) / span
        push_up[f], push_down[f] = along - p_a, along - p_b
    mass[n] = max(flow[n - 1], 0.0)
    push_up[n] = mass[n] * max(u[n - 1], 0.0)
    share = np.ones(n)
    for i in range(n):  # no cell gives more than it holds
        out = (max(mass[i + 1], 0.0) - min(mass[i], 0.0)) * dt / dx
        if out > area[i]:
            share[i] = area[i] / out
    for f in range(1, n + 1):
        giver = f - 1 if mass[f] > 0.0 else min(f, n - 1)
        if share[giver] < 1.0:
            mass[f] *= share[giver]
            push_up[f] *= share[giver]
            push_down[f] *= share[giver]
    new_area, new_flow = np.empty(n), np.zeros(n)
    new_h, new_u = np.empty(n), np.zeros(n)
    for i in range(n):
        new_area[i] = max(area[i] + dt / dx * (mass[i] - mass[i + 1]), 0.0)
        change = push_down[i] - push_up[i + 1]
        if dw[i] != 0.0:
            low, high = h[i] - dh[i] / 2.0, h[i] + dh[i] / 2.0
            weight = _read(cells[i], *_place(low, cells), WEIGHT)
            weight = (weight + _read(cells[i], *_place(high, cells), WEIGHT)) / 2.0
            change -= g * weight * dw[i]
        q = flow[i] + dt / dx * change
        depth = _depth(cells[i], new_area[i])
        new_h[i] = depth
        if depth <= DRY_M:
            continue
        at = _place(depth, cells)
        speed, weight = q / new_area[i], _read(cells[i], *at, WEIGHT)
        left = max(abs(speed) - dt * mu * g * weight / new_area[i], 0.0)
        drag = dt * g * weight * new_area[i] / (xi * _read(cells[i], *at, CONVEYANCE) ** 2)
        slowed = 2.0 * left / (1.0 + math.sqrt(1.0 + 4.0 * drag * left))
        new_u[i] = math.copysign(slowed, speed)
        new_flow[i] = new_u[i] * new_area[i]
    return new_area, new_flow, new_h, new_u, mass[n] * dt


@_njit
def _march(
    area: Any,
    flow: Any,
    bed: Any,
    cells: Any,
    faces: Any,
    dx: float,
    t_end: float,
    mu: float,
    xi: float,
    levels: Any,
    arrival: Any,
    greatest: Any,
) -> tuple[Any, Any, float, int]:
    n, t, left, steps = len(area), 0.0, 0.0, 0
    h, u = np.empty(n), np.empty(n)
    while True:
        _state(area, flow, cells, h, u)
        fastest, first, last = 0.0, n, -1
        for i in range(n):
            greatest[i] = max(greatest[i], h[i])
            for k in range(len(levels)):
                if h[i] >= levels[k] and math.isnan(arrival[k, i]):
                    arrival[k, i] = t
            if area[i] > 0.0:
                first, last = min(first, i), i
            if h[i] > DRY_M:
                fastest = max(fastest, abs(u[i]) + _celerity(cells[i], *_place(h[i], cells)))
        if t >= t_end or last < 0:
            return area, flow, left, steps
        dt = min(CFL * dx / fastest if fastest > 0.0 else t_end, t_end - t)
        # only where there is water, and the cells it can reach in the two stages of a step
        a, b = max(first - 3, 0), min(last + 4, n)
        if b - a < 4:
            a, b = max(b - 4, 0), min(a + 4, n)
        ground = (bed[a:b], cells[a:b], faces[a : b + 1], dx, dt, mu, xi)
        one, q_one, h_one, u_one, out_one = _euler(area[a:b], flow[a:b], h[a:b], u[a:b], *ground)
        two, q_two, _, _, out_two = _euler(one, q_one, h_one, u_one, *ground)
        area[a:b] = (area[a:b] + two) / 2.0
        flow[a:b] = (flow[a:b] + q_two) / 2.0
        left += (out_one + out_two) / 2.0
        t += dt
        steps += 1


@dataclass(frozen=True)
class ChannelResult:
    """`arrival_s` has one row for each depth asked for; NaN where it was never reached."""

    depth_m: F64
    speed_m_s: F64
    arrival_s: F64
    greatest_depth_m: F64
    start_m3: float
    end_m3: float
    left_m3: float
    steps: int

    @property
    def mass_error(self) -> float:
        return abs(self.end_m3 + self.left_m3 - self.start_m3) / self.start_m3


def run_channel(
    channel: Channel,
    depth: F64,
    *,
    mu: float,
    xi: float,
    t_end: float,
    speed: F64 | None = None,
    arrival_depths: Sequence[float] = (0.3,),
) -> ChannelResult:
    """March from `depth` at the deepest point of each section to `t_end` seconds."""
    if depth.shape != channel.bed.shape or not (depth >= 0.0).all() or not (depth > 0.0).any():
        raise ValueError("one depth for each cell, none negative and not all zero")
    area = channel.of_depth(AREA, depth)
    flow = area * (0.0 if speed is None else speed)
    start = float(area.sum()) * channel.dx
    arrival = np.full((len(arrival_depths), len(area)), np.nan)
    greatest = np.zeros_like(area)
    area, flow, left, steps = _march(
        area,
        flow,
        channel.bed,
        channel.cells,
        channel.faces,
        channel.dx,
        t_end,
        mu,
        xi,
        np.array(arrival_depths, dtype=np.float64),
        arrival,
        greatest,
    )
    h, u = np.empty_like(area), np.empty_like(area)
    _state(area, flow, channel.cells, h, u)
    return ChannelResult(
        depth_m=h,
        speed_m_s=u,
        arrival_s=arrival,
        greatest_depth_m=greatest,
        start_m3=start,
        end_m3=float(area.sum()) * channel.dx,
        left_m3=left,
        steps=steps,
    )


# -- from an elevation grid to a line and its sections ------------------------------------------

LINE_POINTS = 7
"""Points in the running mean of the line, and sections in the mean of a shape."""


def drain_path(ground: F64, start: tuple[int, int], end: tuple[int, int]) -> NDArray[np.int_]:
    """The cells by which water at `start` drains to `end` when all hollows are full.

    A flood from `end` that always enters the lowest cell beside it; each cell drains to the one it
    was entered from. Cells without a height are left out.
    """
    parent: dict[tuple[int, int], tuple[int, int]] = {end: end}
    heap = [(float(ground[end]), 0, end)]
    order = 0
    while heap and start not in parent:
        level, _, (r, c) = heapq.heappop(heap)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                cell = (r + dr, c + dc)
                inside = 0 <= cell[0] < ground.shape[0] and 0 <= cell[1] < ground.shape[1]
                if inside and cell not in parent and math.isfinite(ground[cell]):
                    parent[cell] = (r, c)
                    order += 1
                    heapq.heappush(heap, (max(level, float(ground[cell])), order, cell))
    if start not in parent:
        raise ValueError("no way over the grid from the start to the end")
    path = [start]
    while path[-1] != end:
        path.append(parent[path[-1]])
    return np.array(path)


def _running_mean(values: F64) -> F64:
    """Over `LINE_POINTS`, fewer towards the ends, so that the ends stay where they are."""
    n, half = len(values), LINE_POINTS // 2
    out = np.empty_like(values)
    for i in range(n):
        reach = min(half, i, n - 1 - i)
        out[i] = values[i - reach : i + reach + 1].mean(axis=0)
    return out


def _falling(bed: F64) -> F64:
    """The nearest profile that never rises, in least squares (pool adjacent violators)."""
    pools: list[list[float]] = []
    for height in bed:
        pools.append([float(height), 1.0])
        while len(pools) > 1 and pools[-2][0] < pools[-1][0]:
            mean, count = pools.pop()
            total = pools[-1][1] + count
            pools[-1] = [(pools[-1][0] * pools[-1][1] + mean * count) / total, total]
    return np.concatenate([np.full(int(count), mean) for mean, count in pools])


def _bilinear(ground: F64, row: F64, column: F64) -> F64:
    """Between cell centres; NaN beyond them."""
    r, c = np.floor(row).astype(int), np.floor(column).astype(int)
    inside = (r >= 0) & (c >= 0) & (r < ground.shape[0] - 1) & (c < ground.shape[1] - 1)
    r, c = np.where(inside, r, 0), np.where(inside, c, 0)
    a, b = row - r, column - c
    upper = ground[r, c] * (1.0 - b) + ground[r, c + 1] * b
    lower = ground[r + 1, c] * (1.0 - b) + ground[r + 1, c + 1] * b
    out: F64 = np.where(inside, upper * (1.0 - a) + lower * a, np.nan)
    return out


@dataclass(frozen=True)
class CutValley:
    """Sections read from a grid, one each `step` metres along the line."""

    line: F64
    """`(x, y)` in metres from the outer corner of the first cell."""
    along: F64
    bed_as_read: F64
    bed: F64
    """Made to fall all the way. **Real pools are gone from it.**"""
    y: F64
    z: F64

    def channel(self, dx: float, *, levelled: bool = True) -> Channel:
        """Cells of `dx` metres, read between the sections."""
        x = (np.arange(int(self.along[-1] / dx)) + 0.5) * dx
        z = np.stack([np.interp(x, self.along, column) for column in self.z.T], axis=1)
        z -= z.min(axis=1, keepdims=True)
        bed = self.bed if levelled else self.bed_as_read
        return Channel.build(dx, np.interp(x, self.along, bed), self.y, z)


def valley_line(ground: F64, dx: float, start: tuple[int, int], end: tuple[int, int]) -> F64:
    """`(x, y)` of a smooth line down the valley, a point every `dx` metres."""
    path = drain_path(ground, start, end)
    line = np.asarray((path[:, ::-1] + 0.5) * dx, dtype=np.float64)
    return evenly(_running_mean(_running_mean(line)), dx)


def evenly(line: F64, step: float) -> F64:
    """The same line with a point every `step` metres."""
    length = np.r_[0.0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    at = np.arange(0.0, length[-1], step)
    return np.stack([np.interp(at, length, line[:, k]) for k in (0, 1)], axis=1)


def cut_sections(ground: F64, dx: float, line: F64, half_m: float = 420.0) -> CutValley:
    """Sections at right angles to `line`, whose points lie `dx` metres apart."""
    reach = LINE_POINTS // 2
    points = round(3 * half_m / dx)
    y = np.asarray(np.arange(-points, points + 1) * dx / 3.0, dtype=np.float64)
    n, bed = len(line), np.empty(len(line))
    shapes = np.empty((n, len(y)))
    for i in range(n):
        ahead = line[min(i + reach, n - 1)] - line[max(i - reach, 0)]
        ahead = ahead / np.hypot(*ahead)
        px, py = line[i, 0] - y * ahead[1], line[i, 1] + y * ahead[0]
        z = _bilinear(ground, py / dx - 0.5, px / dx - 0.5)
        if not np.isfinite(z).any():
            raise ValueError(f"the section at {i * dx:.0f} m along the line has no ground")
        low = int(np.nanargmin(z))
        bed[i] = z[low]
        above = np.where(np.isfinite(z), z, np.inf) - bed[i]
        right = np.maximum.accumulate(above[low:])
        left = np.maximum.accumulate(above[low::-1])
        highest = max(right[np.isfinite(right)].max(), left[np.isfinite(left)].max())
        shapes[i] = np.minimum(np.r_[left[:0:-1], right], highest)
    shapes = _running_mean(shapes)
    # where the lowest point wanders across the line, the mean shape has its bottom above 0
    lowest = shapes.min(axis=1)
    bed += lowest
    return CutValley(
        line=line,
        along=np.arange(n, dtype=np.float64) * dx,
        bed_as_read=bed,
        bed=_falling(bed),
        y=y,
        z=shapes - lowest[:, None],
    )
