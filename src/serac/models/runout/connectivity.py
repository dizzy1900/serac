"""How a depression-filled bed lets water through where two cells share only a corner (gap 83).

`priority_flood_fill` drains through eight neighbours. A solver that moved mass only through the
four faces met a dam wherever the filled valley floor steps diagonally. There are two answers, and
`build_terrain(connectivity=...)` chooses:

* `links` (the default) leaves the bed alone. `VoellmySolver` passes water through such a
  corner itself. The report lists the corners that depend on it, and counts those that look the
  same but lie on a ridge, which the solver keeps shut (`draining_corners`).
* `carve` lowers the bed until every cell drains through faces. It is there for comparison, and as
  the fallback should the solver's corner links be withdrawn. It makes the bed worse in two ways:
  it digs trenches the terrain does not have, and a carved channel is longer than the diagonal one
  it replaces.

**What carving does and does not promise.** The eight-neighbour spill level of every cell is kept,
and one cell is cut at each corner on the tree along which the flood grows, the lower of the two
that share it. That is the fewest cuts for that tree. It is not the least-cost mix of carving and
filling over all possible trees, which is what Soille (2004, doi:10.1029/2004WR003060) and Lindsay
(2016, doi:10.1002/hyp.10648) address. The flood itself is Barnes, Lehman & Mulla (2014,
doi:10.1016/j.cageo.2013.04.024).
"""

from __future__ import annotations

import hashlib
import heapq
from dataclasses import asdict, dataclass
from typing import Any, Literal, get_args

import numpy as np
from numpy.typing import NDArray

from serac.domain.geo import GridSpec
from serac.models.runout.solver import draining_corners

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

Connectivity = Literal["links", "carve"]
CONNECTIVITIES: tuple[str, ...] = get_args(Connectivity)

FACES = ((-1, 0), (1, 0), (0, -1), (0, 1))
CORNERS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


@dataclass(frozen=True)
class CornerCut:
    """One cell lowered so that the cell `above` drains through faces to the cell `below`."""

    row: int
    col: int
    original_m: float
    """Elevation in the DEM."""
    filled_m: float
    """Elevation after the eight-neighbour fill; the cut is measured from here."""
    carved_m: float
    above: tuple[int, int]
    below: tuple[int, int]

    @property
    def depth_m(self) -> float:
        return self.filled_m - self.carved_m


@dataclass(frozen=True)
class CornerSaddle:
    """A cell whose only lower neighbour is across a corner."""

    row: int
    col: int
    elevation_m: float
    below: tuple[int, int]
    rise_m: float
    """How far the lower of the two cells beside the corner stands above this one."""


def flood(
    elevation: F64, mask: BOOL, seeds: BOOL, epsilon: float, *, neighbours: int
) -> tuple[F64, BOOL]:
    """Priority-flood fill through 4 or 8 neighbours: `(filled, reached)`."""
    if neighbours not in (4, 8):
        raise ValueError("neighbours must be 4 or 8")
    around = FACES if neighbours == 4 else FACES + CORNERS
    height, width = elevation.shape
    filled = elevation.copy()
    closed = np.zeros(mask.shape, dtype=bool)
    heap: list[tuple[float, int, int]] = []
    for r, c in zip(*np.nonzero(seeds & mask), strict=True):
        heapq.heappush(heap, (float(filled[r, c]), int(r), int(c)))
        closed[r, c] = True
    while heap:
        z, r, c = heapq.heappop(heap)
        for dr, dc in around:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width):
                continue
            if closed[nr, nc] or not mask[nr, nc]:
                continue
            closed[nr, nc] = True
            filled[nr, nc] = max(float(filled[nr, nc]), z + epsilon)
            heapq.heappush(heap, (float(filled[nr, nc]), nr, nc))
    return filled, closed & mask


def carve_corners(
    elevation: F64,
    mask: BOOL,
    seeds: BOOL,
    epsilon: float,
    *,
    fill_tolerance_m: float = 0.0,
) -> tuple[F64, BOOL, list[CornerCut]]:
    """`(bed, reached, cuts)`: `elevation` filled and cut until it drains through faces alone.

    Every reached cell ends with a path to a seed through faces, falling by `epsilon` a step. A
    cell keeps the level the eight-neighbour fill gives it. Where its only way down at that level
    is across a corner, the lower of the two cells beside the corner is cut to that level. With
    `fill_tolerance_m`, a cell that a four-neighbour fill would raise by no more than that is
    filled instead, so no cell then stands above the eight-neighbour fill by more than it. A cut
    of no more than ten `epsilon` is never made: on level ground the cell above the corner is
    raised by that instead.

    Two cells whose corner has both its other cells outside `mask` cannot be joined this way. Such
    a cell is reached the long way round, however high that is, or not at all: `reached` can be
    smaller than what the eight-neighbour fill reaches.
    """
    if elevation.shape != mask.shape or mask.shape != seeds.shape:
        raise ValueError("elevation, mask and seeds must have the same shape")
    if fill_tolerance_m < 0.0:
        raise ValueError("fill_tolerance_m must be >= 0")
    if not (seeds & mask).any():
        raise ValueError("no seed cell lies inside the mask")
    height, width = elevation.shape
    reference, _ = flood(elevation, mask, seeds, epsilon, neighbours=8)
    through_faces = (
        flood(elevation, mask, seeds, epsilon, neighbours=4)[0] if fill_tolerance_m > 0.0 else None
    )
    bed = elevation.copy()
    closed = np.zeros(mask.shape, dtype=bool)
    cuts: list[CornerCut] = []

    # (level, is it a corner candidate, serial, cell, the cell it would drain to). A cell reached
    # through a face goes before a corner candidate at the same level: `late` keeps rounding from
    # reversing the two, which would cut ground that already drains
    heap: list[tuple[float, int, int, int, int, int, int]] = []
    serial = 0
    late = 1e-3 * epsilon

    def push(level: float, corner: int, r: int, c: int, to_r: int = -1, to_c: int = -1) -> None:
        nonlocal serial
        heapq.heappush(heap, (level + late * corner, corner, serial, r, c, to_r, to_c))
        serial += 1

    for r, c in zip(*np.nonzero(seeds & mask), strict=True):
        closed[r, c] = True
        push(float(bed[r, c]), 0, int(r), int(c))

    while heap:
        level, corner, _, r, c, to_r, to_c = heapq.heappop(heap)
        if corner:
            if closed[r, c]:
                continue
            if through_faces is not None and (
                through_faces[r, c] - reference[r, c] <= fill_tolerance_m
            ):
                continue  # a face will reach it, within the tolerance
            beside = [cell for cell in ((r, to_c), (to_r, c)) if mask[cell]]
            if not beside:
                continue
            cut = min(beside, key=lambda cell: float(bed[cell]))
            floor = max(float(bed[r, c]) - epsilon, float(bed[to_r, to_c]) + epsilon)
            before = float(bed[cut])
            if before > floor + 10.0 * epsilon:
                cuts.append(
                    CornerCut(
                        row=cut[0],
                        col=cut[1],
                        original_m=float(elevation[cut]),
                        filled_m=max(before, float(reference[cut])),
                        carved_m=floor,
                        above=(r, c),
                        below=(to_r, to_c),
                    )
                )
                bed[cut] = floor
            closed[cut] = closed[r, c] = True
            push(float(bed[cut]), 0, *cut)
            bed[r, c] = max(float(bed[r, c]), float(bed[cut]) + epsilon)
            push(float(bed[r, c]), 0, r, c)
            continue
        if bed[r, c] != level:
            continue  # it was cut after it was pushed, and is in the heap again at its new level
        for dr, dc in FACES:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width) or closed[nr, nc] or not mask[nr, nc]:
                continue
            closed[nr, nc] = True
            bed[nr, nc] = max(float(bed[nr, nc]), level + epsilon)
            push(float(bed[nr, nc]), 0, nr, nc)
        for dr, dc in CORNERS:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width) or closed[nr, nc] or not mask[nr, nc]:
                continue
            push(max(float(bed[nr, nc]) - epsilon, level + epsilon), 1, nr, nc, r, c)
    return bed, closed & mask, cuts


def undrained_through_faces(bed: F64, reached: BOOL, seeds: BOOL, *, climb_m: float = 0.0) -> int:
    """How many cells of the domain have no path to a seed through faces that never climbs more
    than `climb_m` in one step.

    Found by growing upstream from the seeds, independently of how `bed` was made.
    """
    height, width = bed.shape
    drains = seeds & reached
    stack = [(int(r), int(c)) for r, c in zip(*np.nonzero(drains), strict=True)]
    while stack:
        r, c = stack.pop()
        for dr, dc in FACES:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width):
                continue
            if reached[nr, nc] and not drains[nr, nc] and bed[nr, nc] >= bed[r, c] - climb_m:
                drains[nr, nc] = True
                stack.append((nr, nc))
    return int((reached & ~drains).sum())


def corner_saddles(
    bed: F64, reached: BOOL, seeds: BOOL, *, least_rise_m: float = 0.01
) -> list[CornerSaddle]:
    """The cells that drain only across a corner: where a run depends on the solver's links.

    The steps the fill leaves on level ground, a few millimetres, are not counted.
    """
    height, width = bed.shape
    ground = np.pad(np.where(reached, bed, np.inf), 1, constant_values=np.inf)
    centre = ground[1:-1, 1:-1]

    def beside(steps: tuple[tuple[int, int], ...]) -> F64:
        around = [ground[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width] for dr, dc in steps]
        lowest: F64 = np.min(around, axis=0)
        return lowest

    dammed = beside(FACES) > centre + least_rise_m
    only_corner = reached & ~seeds & dammed & (beside(CORNERS) < centre)
    out: list[CornerSaddle] = []
    for row, col in zip(*np.nonzero(only_corner), strict=True):
        r, c = int(row), int(col)
        dr, dc = min(CORNERS, key=lambda s: float(ground[1 + r + s[0], 1 + c + s[1]]))
        rise = min(float(ground[1 + r + dr, 1 + c]), float(ground[1 + r, 1 + c + dc]))
        out.append(
            CornerSaddle(
                row=r,
                col=c,
                elevation_m=float(bed[r, c]),
                below=(r + dr, c + dc),
                rise_m=rise - float(bed[r, c]),
            )
        )
    return out


def notch_rises(bed: F64, mask: BOOL, outflow: BOOL) -> dict[str, list[float]]:
    """How far the ground beside each notch stands above the two cells that share it, in metres.

    `open` are the notches the solver's links may pass, `shut` those it takes for a ridge.
    """
    ground = np.where(mask, bed, np.inf)
    a, b, c, d = ground[:-1, :-1], ground[:-1, 1:], ground[1:, :-1], ground[1:, 1:]
    may_open, _ = draining_corners(bed, mask, outflow)
    out: dict[str, list[float]] = {"open": [], "shut": []}
    for side, ends, others in ((1.0, (a, d), (b, c)), (-1.0, (b, c), (a, d))):
        floor = np.maximum(*ends)
        inside = np.isfinite(floor)
        rise = np.minimum(*others)[inside] - floor[inside]
        passes = may_open[side][inside]
        out["open"] += [float(v) for v in rise[passes & (rise > 0.0)]]
        out["shut"] += [float(v) for v in rise[~passes]]
    return out


def array_sha256(values: NDArray[Any]) -> str:
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def _spread(values: list[float]) -> dict[str, float | int | None]:
    finite = np.array([v for v in values if np.isfinite(v)])
    if finite.size == 0:
        return {"median_m": None, "p90_m": None, "max_m": None}
    return {
        "median_m": float(np.median(finite)),
        "p90_m": float(np.quantile(finite, 0.9)),
        "max_m": float(finite.max()),
        **{f"over_{limit}_m": int((finite > limit).sum()) for limit in (1, 5, 20)},
    }


def connectivity_report(
    *,
    connectivity: str,
    grid: GridSpec,
    elevation_raw: F64,
    bed: F64,
    mask: BOOL,
    outflow: BOOL,
    cuts: list[CornerCut],
    chainage_m: F64,
    offset_m: F64,
    dem_sha256: str,
    river: BOOL | None = None,
) -> dict[str, Any]:
    """Everything the conditioning changed, cell by cell, and the corners left to the solver.

    `river` are the cells counted per 10 km of chainage, all of `mask` by default.
    """
    area = grid.resolution_m**2

    def place(row: int, col: int) -> dict[str, float | int]:
        return {
            "row": row,
            "col": col,
            "x_m": grid.x_min + (col + 0.5) * grid.resolution_m,
            "y_m": grid.y_max - (row + 0.5) * grid.resolution_m,
            "chainage_m": round(float(chainage_m[row, col]), 1),
        }

    along = mask if river is None else river

    def by_chainage(rows: list[int], cols: list[int]) -> list[int]:
        edges = np.arange(0.0, float(np.nanmax(chainage_m[along])) + 10_000.0, 10_000.0)
        counted = np.where(along, chainage_m, np.nan)[rows, cols]
        counted = counted[np.isfinite(counted)]
        return [int(n) for n in np.histogram(counted, bins=edges)[0]]

    raised = np.where(mask, np.maximum(bed - elevation_raw, 0.0), 0.0)
    order = np.argsort(raised, axis=None)[::-1][:10]
    largest = [np.unravel_index(int(i), raised.shape) for i in order]
    saddles = corner_saddles(bed, mask, outflow)
    notches = notch_rises(bed, mask, outflow)
    report: dict[str, Any] = {
        "connectivity": connectivity,
        "resolution_m": grid.resolution_m,
        "epsg": grid.epsg,
        "dem_sha256": dem_sha256,
        "bed_sha256": array_sha256(np.where(mask, bed, 0.0)),
        "active_cells": int(mask.sum()),
        "cells_undrained_through_faces": undrained_through_faces(bed, mask, outflow),
        "cells_behind_a_sill_over_1_m": undrained_through_faces(bed, mask, outflow, climb_m=1.0),
        "fill": {
            "cells_over_1_cm": int((raised > 0.01).sum()),
            "volume_m3": float(raised.sum() * area),
            "max_m": float(raised.max()),
            "largest": [
                {**place(int(r), int(c)), "raised_m": float(raised[r, c])}
                for r, c in largest
                if raised[r, c] > 0.0
            ],
        },
        "cuts": {
            "count": len(cuts),
            "volume_m3": float(sum(cut.depth_m for cut in cuts) * area),
            "within_120_m_of_centreline": sum(
                abs(float(offset_m[cut.row, cut.col])) < 120.0 for cut in cuts
            ),
            "per_10_km_of_chainage": by_chainage([c.row for c in cuts], [c.col for c in cuts]),
            **_spread([cut.depth_m for cut in cuts]),
            "cells": [
                {**place(cut.row, cut.col), **asdict(cut), "depth_m": cut.depth_m} for cut in cuts
            ],
        },
        "notches": {
            kind: {"count": len(rises), "rise": _spread(rises)} for kind, rises in notches.items()
        },
        "corner_saddles": {
            "count": len(saddles),
            "within_120_m_of_centreline": sum(
                abs(float(offset_m[s.row, s.col])) < 120.0 for s in saddles
            ),
            "per_10_km_of_chainage": by_chainage(
                [s.row for s in saddles], [s.col for s in saddles]
            ),
            "rise": _spread([s.rise_m for s in saddles]),
            "cells": [
                {
                    **place(s.row, s.col),
                    "elevation_m": s.elevation_m,
                    "below": s.below,
                    "rise_m": s.rise_m if np.isfinite(s.rise_m) else None,
                }
                for s in saddles
            ],
        },
    }
    return report
