"""Flow paths over terrain, and the simple models that live on them.

A path is the line of steepest descent from the top of the release, traced on **pre-event**
terrain. It is computed, never drawn: a hand-drawn line follows the valley the event is known to
have taken, which is an outcome. Chainage is horizontal distance along that line from the top.

Three baselines need nothing more than a path:

* the energy line (B1, B2): a straight line falling from the top of the release at slope
  `tan(alpha)`; the avalanche is predicted to stop where the line meets the ground;
* the sliding block (B4): the height of that line above the ground is the block's kinetic energy,
  which gives a speed at every point and so an arrival time;
* area filling (B3): a constant cross-section filled down the path until a constant planimetric
  area is used up, after Griswold and Iverson (2008).
"""

from __future__ import annotations

import csv
import heapq
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from serac.errors import SeracError
from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

_NEIGHBOURS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


class ProfileError(SeracError):
    """A flow path could not be traced or read."""


@dataclass(frozen=True)
class FlowPath:
    """Chainage (m, from the top of the release) and ground elevation (m) along a flow path."""

    chainage_m: F64
    elevation_m: F64

    def __post_init__(self) -> None:
        s, z = self.chainage_m, self.elevation_m
        if s.ndim != 1 or s.shape != z.shape or s.size < 2:
            raise ProfileError("a path needs two matching one-dimensional arrays")
        if not (np.isfinite(s).all() and np.isfinite(z).all()):
            raise ProfileError("a path may not contain gaps")
        if s[0] != 0.0 or not (np.diff(s) > 0).all():
            raise ProfileError("chainage must start at zero and increase")

    @property
    def length_m(self) -> float:
        return float(self.chainage_m[-1])

    @property
    def top_m(self) -> float:
        return float(self.elevation_m[0])

    def elevation_at(self, chainage_m: float) -> float:
        if not 0.0 <= chainage_m <= self.length_m:
            raise ProfileError(f"chainage {chainage_m:.0f} m is off the {self.length_m:.0f} m path")
        return float(np.interp(chainage_m, self.chainage_m, self.elevation_m))


# -- tracing ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Drainage:
    """Where every cell drains to, with depressions filled."""

    filled: F64
    receiver: NDArray[np.int64]
    """Flat index of the next cell downstream; -1 at an outlet and on empty cells."""


def drainage(dem: F64) -> Drainage:
    """Priority-flood drainage: each cell drains to the neighbour that first flooded it.

    Outlets are the grid edge and any cell next to an empty (NaN) one. Water is let in at the
    outlets, lowest first; the neighbour that reaches a cell is its lowest, so on sloping ground
    this is steepest descent and in a depression it is the way out over the lowest lip.
    """
    rows, cols = dem.shape
    z = dem.copy()
    receiver = np.full(dem.size, -1, dtype=np.int64)
    empty = np.isnan(z)
    seen = empty.copy()
    edge = np.zeros_like(seen)
    edge[[0, -1], :] = True
    edge[:, [0, -1]] = True
    near_empty = np.zeros_like(seen)
    padded = np.pad(empty, 1)
    for dr, dc in _NEIGHBOURS:
        near_empty |= padded[1 + dr : 1 + dr + rows, 1 + dc : 1 + dc + cols]
    heap: list[tuple[float, int]] = []
    for cell in np.flatnonzero((edge | near_empty) & ~empty):
        r, c = divmod(int(cell), cols)
        seen[r, c] = True
        heap.append((float(z[r, c]), int(cell)))
    heapq.heapify(heap)
    while heap:
        level, flat = heapq.heappop(heap)
        r, c = divmod(flat, cols)
        for dr, dc in _NEIGHBOURS:
            rr, cc = r + dr, c + dc
            if 0 <= rr < rows and 0 <= cc < cols and not seen[rr, cc]:
                seen[rr, cc] = True
                if z[rr, cc] < level:
                    z[rr, cc] = level
                k = rr * cols + cc
                receiver[k] = flat
                heapq.heappush(heap, (float(z[rr, cc]), k))
    return Drainage(z, receiver)


@dataclass(frozen=True)
class TracedPath:
    """A path on a grid: the cells it crosses and its smoothed line."""

    rows: NDArray[np.int64]
    cols: NDArray[np.int64]
    x_cells: F64
    """Smoothed column coordinate, in cells."""
    y_cells: F64
    profile: FlowPath


SMOOTHING_M = 200.0
"""Length over which a traced line is averaged before it is measured (design).

A line of grid steps is longer than the line it stands for, and by how much depends on the cell
size, so chainages from different grids would not be comparable. Measured on the Chamoli reach
between the Ronti Gad and Tapovan, the 2 m staircase line supplied with the r.avaflow package is
19.1 km long as drawn and 16.2 km when resampled at 200 m; this tracer gives 16.1 km.
"""


def trace(
    drain: Drainage, start: tuple[int, int], cell_m: float, *, smoothing_m: float = SMOOTHING_M
) -> TracedPath:
    """Follow the drainage from `start` to an outlet, and measure the smoothed line."""
    smooth = 2 * round(0.5 * smoothing_m / cell_m) + 1
    cols = drain.filled.shape[1]
    flat = start[0] * cols + start[1]
    if math.isnan(drain.filled[start]):
        raise ProfileError(f"the start cell {start} is empty")
    cells = [flat]
    while drain.receiver[cells[-1]] >= 0:
        cells.append(int(drain.receiver[cells[-1]]))
    if len(cells) < smooth + 1:
        raise ProfileError("the path leaves the grid almost at once")
    r, c = np.divmod(np.array(cells, dtype=np.int64), cols)
    x, y = _running_mean(c.astype(np.float64), smooth), _running_mean(r.astype(np.float64), smooth)
    step = np.hypot(np.diff(x), np.diff(y)) * cell_m
    keep = np.concatenate([[True], step > 0])
    s = np.concatenate([[0.0], np.cumsum(step)])[keep]
    z = drain.filled[r, c][keep]
    return TracedPath(r[keep], c[keep], x[keep], y[keep], FlowPath(s, z))


PATH_COLUMNS = ("chainage_m", "elevation_m", "x_m", "y_m", "row", "col")


def write_path(path: Path, traced: TracedPath, west: float, north: float, cell_m: float) -> None:
    """Commit a traced path: chainage, filled elevation, the smoothed line, the cell crossed."""
    rows = zip(
        np.round(traced.profile.chainage_m, 2),
        np.round(traced.profile.elevation_m, 2),
        np.round(west + (traced.x_cells + 0.5) * cell_m, 1),
        np.round(north - (traced.y_cells + 0.5) * cell_m, 1),
        traced.rows,
        traced.cols,
        strict=True,
    )
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(PATH_COLUMNS)
        writer.writerows(rows)


def read_path(path: Path, west: float, north: float, cell_m: float) -> TracedPath:
    """Read a path written by `write_path` for a grid with this corner and cell size."""
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or tuple(rows[0]) != PATH_COLUMNS:
        raise ProfileError(f"{path}: not a path file")
    column = {name: np.array([float(row[name]) for row in rows]) for name in PATH_COLUMNS}
    return TracedPath(
        column["row"].astype(np.int64),
        column["col"].astype(np.int64),
        (column["x_m"] - west) / cell_m - 0.5,
        (north - column["y_m"]) / cell_m - 0.5,
        FlowPath(column["chainage_m"], column["elevation_m"]),
    )


def _running_mean(values: F64, window: int) -> F64:
    """Centred mean that shrinks towards the ends, so both end points stay where they are."""
    half = window // 2
    total = np.concatenate([[0.0], np.cumsum(values)])
    n = values.size
    i = np.arange(n)
    reach = np.minimum(np.minimum(i, n - 1 - i), half)
    return np.asarray((total[i + reach + 1] - total[i - reach]) / (2 * reach + 1), dtype=np.float64)


# -- energy line and sliding block -----------------------------------------------------------------


@dataclass(frozen=True)
class EnergyLineStop:
    """Where an energy line meets the ground."""

    chainage_m: float
    beyond_path: bool
    """True when the line was still above the ground at the end of the known path, so the
    chainage is only a lower bound."""


def _head(path: FlowPath, tan_alpha: float) -> F64:
    if not tan_alpha > 0:
        raise ProfileError("tan_alpha must be positive")
    head: F64 = path.top_m - tan_alpha * path.chainage_m - path.elevation_m
    return head


def energy_line_stop(path: FlowPath, tan_alpha: float) -> EnergyLineStop:
    """First point where the line, having been above the ground, meets it.

    A path that leaves the top more gently than the line starts with the line below the ground;
    those first metres are skipped, because the released mass does not begin at a single point.
    """
    head = _head(path, tan_alpha)
    above = np.flatnonzero(head > 0)
    if above.size == 0:
        return EnergyLineStop(0.0, False)
    first = int(above[0])
    below = np.flatnonzero(head[first:] <= 0)
    if below.size == 0:
        return EnergyLineStop(path.length_m, True)
    k = first + int(below[0])
    h0, h1 = head[k - 1], head[k]
    s0, s1 = path.chainage_m[k - 1], path.chainage_m[k]
    return EnergyLineStop(float(s0 + (s1 - s0) * h0 / (h0 - h1)), False)


def sliding_block_arrival_s(path: FlowPath, tan_alpha: float, chainage_m: float) -> float:
    """Seconds for a block on the energy line to reach `chainage_m`; infinity if it stops first.

    Between points the acceleration is uniform, so a segment takes its slope length over the mean
    of the end speeds. That is exact on a plane and has no trouble with the start from rest.
    """
    if not 0.0 <= chainage_m <= path.length_m:
        raise ProfileError(f"chainage {chainage_m:.0f} m is off the {path.length_m:.0f} m path")
    s = np.append(path.chainage_m[path.chainage_m < chainage_m], chainage_m)
    z = np.interp(s, path.chainage_m, path.elevation_m)
    head = path.top_m - tan_alpha * s - z
    above = np.flatnonzero(head > 0)
    if s.size < 2 or above.size == 0:
        return 0.0 if chainage_m == 0.0 else math.inf
    first = max(int(above[0]) - 1, 0)
    if (head[first + 1 :] <= 0).any():
        return math.inf
    speed = np.sqrt(2.0 * GRAVITY * np.maximum(head[first:], 0.0))
    length = np.hypot(np.diff(s[first:]), np.diff(z[first:]))
    return float(np.sum(2.0 * length / (speed[1:] + speed[:-1])))


# -- area filling ----------------------------------------------------------------------------------


def fill_order(
    dem: F64,
    traced: TracedPath,
    cell_m: float,
    *,
    cross_section_m2: float,
    max_half_width_m: float = 2000.0,
) -> F64:
    """Area (m2) already flooded upstream when a constant cross-section reaches each cell.

    At each path cell a section is cut at right angles to the path and filled from the path
    outwards to the level at which it holds `cross_section_m2`. Sections are added downstream to
    the end of the path. A flow with planimetric area `B` covers the cells with a value below
    `B`; cells no section reaches are infinite.
    """
    rows, cols = dem.shape
    before = np.full(dem.shape, np.inf)
    count = 0
    offsets = np.arange(0.0, max_half_width_m / cell_m, 0.5)
    tx, ty = np.gradient(traced.x_cells), np.gradient(traced.y_cells)
    norm = np.maximum(np.hypot(tx, ty), 1e-12)
    for k in range(traced.rows.size):
        nx, ny = -ty[k] / norm[k], tx[k] / norm[k]
        r0, c0 = int(traced.rows[k]), int(traced.cols[k])
        sides = []
        for sign in (1.0, -1.0):
            rr = np.rint(r0 + sign * offsets * ny).astype(np.int64)
            cc = np.rint(c0 + sign * offsets * nx).astype(np.int64)
            inside = (rr >= 0) & (rr < rows) & (cc >= 0) & (cc < cols)
            stop = int(np.argmin(inside)) if not inside.all() else inside.size
            z = dem[rr[:stop], cc[:stop]]
            gap = np.isnan(z)
            stop = int(np.argmax(gap)) if gap.any() else stop
            sides.append((rr[:stop], cc[:stop], np.maximum.accumulate(z[:stop])))
        level = _section_level([side[2] for side in sides], 0.5 * cell_m, cross_section_m2)
        for rr, cc, lip in sides:
            flooded = lip < level
            rf, cf = rr[flooded], cc[flooded]
            new = np.isinf(before[rf, cf])
            before[rf[new], cf[new]] = count * cell_m**2
        count = int(np.isfinite(before).sum())
    return before


def _section_level(lips: list[F64], spacing_m: float, area_m2: float) -> float:
    """Water level at which the section holds `area_m2`.

    `lips` are running maxima outward from the path, so ground behind a ridge stays dry until
    the ridge is overtopped. The path cell is in both halves and counts once.
    """
    ground = np.concatenate([lips[0], lips[1][1:]])
    if ground.size == 0:
        return -math.inf
    ground = np.sort(ground)
    held = np.concatenate([[0.0], np.cumsum(np.diff(ground) * np.arange(1, ground.size))])
    held *= spacing_m
    k = int(np.searchsorted(held, area_m2, side="right"))
    return float(ground[k - 1] + (area_m2 - held[k - 1]) / (k * spacing_m))
