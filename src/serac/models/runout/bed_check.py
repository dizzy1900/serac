"""What the conditioned bed is, and how much of it was made up by filling.

The solver runs on an elevation model whose closed basins have been filled to their rims. Two kinds
of basin are not real: a side valley cut off by the edge of the corridor, which has no outlet inside
it, and a gorge narrower than a cell, where the elevation model shows a wall across the river.
Filled ground is nearly flat (1 mm per cell), and flat ground stops a flow.

`fingerprint` names a bed by every array the solver reads. A volume of fill does not name one: two
different beds can share it. `measure` says how much false ground is left, against limits fixed in
the pre-registration before any member ran. `alternative` is the second bed of the paired block.

Nothing here changes the bed. `terrain.py` builds it.
"""

from __future__ import annotations

import functools
import hashlib
import heapq
import json
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.terrain import (
    FILL_EPSILON_M,
    CorridorTerrain,
    corridor_terrain,
    priority_flood_fill,
)

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

BED_SHA256 = "d33c0ab7b35c069eda7e2a9104f584d9396d87ad5ce6daafc5491be5ed7a3660"
"""`fingerprint` of the 60 m bed that `terrain.py` builds in this tree. **That bed does not meet the
limits below**, so no ensemble may run on it. Whoever changes the bed changes this constant, and
every library of the old bed is then refused. `validate-runout` works it out again wherever the
corridor elevation model is on disk."""

EDGE_FILL_MAX_M3 = 5.0e5
"""5 % of the smallest release in the design: what cut-off side valleys may still hold."""
RIVER_FILL_MAX_M = 10.0
"""The lower end of the flow depths the priors assume (10 to 20 m). A flat reach made by a deeper
fill than that is as large as the flow itself."""
RIVER_HALF_WIDTH_M = 90.0
"""How far from the mapped centreline a cell still counts as the river: 1.5 cells of 60 m."""
FILLED_M = 0.01
"""Fill shallower than this is the drainage gradient, not a basin."""

NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))


OPENING_NAMES = ("side_outlet", "lateral", "extension")
UNACCOUNTED = (
    "this code cannot count it. A flow in a side valley would be recorded as an arrival on the "
    "river, and what leaves by a side outlet would not be told apart from outflow at the end"
)


class UnaccountedOpeningError(ValueError):
    """A terrain or a run has side outlets or added ground that this code does not account for."""


def declared_openings(thing: object) -> dict[str, Any]:
    """What a terrain, the bed it carries, or a run says of side outlets and of added ground.

    Beds with both are made on another branch (`terrain.bed.side_outlet_mask`, `extension_mask`).
    They are looked for by name, so this works before and after that branch is merged. An empty
    mask, a zero and None declare nothing. A dictionary is searched by its keys.
    """
    out: dict[str, Any] = {}
    for prefix, part in (("", thing), ("bed.", getattr(thing, "bed", None))):
        entries = part if isinstance(part, dict) else getattr(part, "__dict__", {})
        for name, value in entries.items():
            if any(n in name for n in OPENING_NAMES) and value is not None and np.any(value):
                out[prefix + name] = value
    return out


def refuse_unaccounted_openings(thing: object) -> None:
    """Raise unless `thing` has one way out, at the downstream end, and no ground was added."""
    found = declared_openings(thing)
    if found:
        raise UnaccountedOpeningError(f"{', '.join(sorted(found))} is set, and {UNACCOUNTED}")


def fingerprint(terrain: CorridorTerrain) -> str:
    """sha256 over the grid and the bytes of every array of the bed that the solver reads.

    Side outlets and added ground are part of it where a bed has them, and so is the connectivity
    of a bed that was carved. A bed that was only filled has the hash it always had.
    """
    digest = hashlib.sha256()
    digest.update(json.dumps(terrain.grid.model_dump(mode="json"), sort_keys=True).encode())
    for name in ("elevation", "domain_mask", "outflow_mask", "erodible_depth", "chainage_m"):
        array = np.ascontiguousarray(getattr(terrain, name))
        # outside the corridor nothing is read, and the elevation there may be a NaN of any kind
        inside = np.where(terrain.domain_mask, array, np.zeros((), dtype=array.dtype))
        digest.update(f"{name} {inside.dtype.str} {inside.shape}\n".encode())
        digest.update(inside.tobytes())
    for name, text in sorted(terrain.connectivity_identity().items()):
        digest.update(f"{name} {text}\n".encode())
    for name, value in sorted(declared_openings(terrain).items()):
        digest.update(f"{name}\n".encode() + np.ascontiguousarray(value).tobytes())
    return digest.hexdigest()


@functools.lru_cache(maxsize=4)
def tree_bed(repo: Path, resolution_m: float) -> CorridorTerrain:
    """The bed the tree builds. Raises `FileNotFoundError` without the corridor elevation model."""
    return corridor_terrain(repo, resolution_m=resolution_m)


@dataclass(frozen=True)
class BedMeasurement:
    """The false ground of one bed. Numbers only."""

    fingerprint: str
    fill_volume_m3: float
    edge_fill_volume_m3: float
    """Fill in basins that touch the edge of the corridor."""
    river_fill_max_m: float
    """Deepest fill within `RIVER_HALF_WIDTH_M` of the centreline."""
    river_cut_max_m: float
    """Deepest cut there, if the bed was carved. Reported, and not limited."""
    unaccounted: tuple[str, ...] = ()
    """Side outlets and added ground that the bed has and this code cannot count."""

    @property
    def acceptable(self) -> bool:
        return (
            not self.unaccounted
            and self.edge_fill_volume_m3 <= EDGE_FILL_MAX_M3
            and self.river_fill_max_m <= RIVER_FILL_MAX_M
        )


def _touching_edge(filled: BOOL, mask: BOOL) -> BOOL:
    """The filled cells of every basin that has a cell beside the edge of `mask`."""
    height, width = mask.shape
    padded = np.pad(mask, 1, constant_values=False)
    beside = np.zeros_like(mask)
    for dr, dc in NEIGHBOURS:
        beside |= ~padded[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width]
    out = filled & beside
    waiting = list(zip(*np.nonzero(out), strict=True))
    while waiting:
        r, c = waiting.pop()
        for dr, dc in NEIGHBOURS:
            nr, nc = r + dr, c + dc
            inside = 0 <= nr < height and 0 <= nc < width
            if inside and filled[nr, nc] and not out[nr, nc]:
                out[nr, nc] = True
                waiting.append((nr, nc))
    return out


def measure(terrain: CorridorTerrain) -> BedMeasurement:
    """How far the bed the solver runs on was raised above the elevation model, and where."""
    mask = terrain.domain_mask
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    change = np.where(mask, np.asarray(terrain.elevation, dtype=np.float64) - raw, 0.0)
    fill = np.where(change > FILLED_M, change, 0.0)
    edge = _touching_edge(fill > 0.0, mask)
    river = mask & (np.abs(np.asarray(terrain.offset_m)) <= RIVER_HALF_WIDTH_M)
    if not river.any():
        raise ValueError("no cell of the corridor lies on its centreline")
    return BedMeasurement(
        fingerprint=fingerprint(terrain),
        fill_volume_m3=float(fill.sum() * terrain.cell_area_m2),
        edge_fill_volume_m3=float(fill[edge].sum() * terrain.cell_area_m2),
        river_fill_max_m=float(fill[river].max()),
        river_cut_max_m=float(max(0.0, -change[river].min())),
        unaccounted=tuple(sorted(declared_openings(terrain))),
    )


def breach(elevation: F64, mask: BOOL, seeds: BOOL, epsilon: float) -> F64:
    """The bed drained by cutting through what stands in the way instead of filling up to it.

    The flood of `priority_flood_fill`, but a cell found lower than the one it drains to is left as
    it is, and the path from there to an outlet is cut down until it descends by `epsilon` a step.
    No cell is raised.
    """
    if not (seeds & mask).any():
        raise ValueError("no seed cell lies inside the mask")
    height, width = elevation.shape
    bed = elevation.copy()
    onward: dict[tuple[int, int], tuple[int, int] | None] = {}
    heap: list[tuple[float, int, int]] = []
    for r, c in zip(*np.nonzero(seeds & mask), strict=True):
        cell = (int(r), int(c))
        onward[cell] = None
        heapq.heappush(heap, (float(bed[cell]), *cell))
    while heap:
        _, r, c = heapq.heappop(heap)
        for dr, dc in NEIGHBOURS:
            cell = (r + dr, c + dc)
            if not (0 <= cell[0] < height and 0 <= cell[1] < width) or not mask[cell]:
                continue
            if cell in onward:
                continue
            onward[cell] = (r, c)
            heapq.heappush(heap, (float(elevation[cell]), *cell))
            here, below = cell, onward[cell]
            while below is not None and bed[below] > bed[here] - epsilon:
                bed[below] = bed[here] - epsilon
                here, below = below, onward[below]
    return bed


def alternative(terrain: CorridorTerrain) -> CorridorTerrain:
    """The other bed of the paired block: carved, or filled if the bed in use is itself carved.

    Only the elevation differs. The corridor, its outlet and the erodible layer stay the same. The
    release is placed by elevation, so where the two beds differ in its band a few of its cells do.
    """
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    mask, outflow = terrain.domain_mask, terrain.outflow_mask
    carved = np.asarray(breach(raw, mask, outflow, FILL_EPSILON_M), dtype=np.float32)
    other = replace(terrain, elevation=np.where(mask, carved, terrain.elevation))
    if fingerprint(other) == fingerprint(terrain):
        filled, _ = priority_flood_fill(raw, mask, outflow, FILL_EPSILON_M)
        other = replace(
            terrain, elevation=np.where(mask, filled.astype(np.float32), terrain.elevation)
        )
    change = np.where(mask, np.asarray(other.elevation, dtype=np.float64) - raw, 0.0)
    raised = np.where(change > 0.0, change, 0.0)
    return replace(
        other,
        fill_cells=int(np.count_nonzero(raised > 10.0 * FILL_EPSILON_M)),
        fill_volume_m3=float(math.fsum(raised.ravel()) * terrain.cell_area_m2),
    )
