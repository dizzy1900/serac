"""What the conditioned bed is, and how much of it was made up by filling.

The solver runs on an elevation model whose closed basins have been filled to their rims. Two kinds
of basin are not real: a side valley cut off by the edge of the corridor, which has no outlet inside
it, and a gorge narrower than a cell, where the elevation model shows a wall across the river.
Filled ground is nearly flat (1 mm per cell), and flat ground stops a flow.

`fingerprint` names a bed by every array the solver reads. A volume of fill does not name one: two
different beds can share it. `measure` says how much false ground is left, against limits fixed in
the pre-registration before any member ran. `alternative` is the second bed of the paired block.

A bed may let water out at its edge and add ground beside the corridor. `opening_problems` says what
is wrong with how it declares them (amendment 11), and whether it leaves out part of the mapped
corridor (amendment 12). Such a bed is not fit for an ensemble, whatever its fill.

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

from serac.models.runout.corridor import CENTRELINE_FILENAME, TRANSECTS_FILENAME
from serac.models.runout.solver import draining_corners
from serac.models.runout.terrain import (
    CORRIDOR_FILENAME,
    DEFAULT_AOI,
    FILL_EPSILON_M,
    CorridorTerrain,
    corridor_terrain,
    priority_flood_fill,
    rasterise_mask,
    read_corridor_polygons,
)

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

BED_SHA256 = "d33c0ab7b35c069eda7e2a9104f584d9396d87ad5ce6daafc5491be5ed7a3660"
"""`fingerprint` of the 60 m bed that `terrain.py` builds in this tree. **That bed does not meet the
limits below**, so no ensemble may run on it. Whoever changes the bed changes this constant, and
every library of the old bed is then refused. `validate-runout` works it out again wherever the
corridor elevation model is on disk."""

MAP_FILES = (CORRIDOR_FILENAME, CENTRELINE_FILENAME, TRANSECTS_FILENAME)
MAP_SHA256 = "f8c4e993a2b03b23963f90ad9ffedef0e42fbcef791ce403aba2ebe0b1dd005e"
"""`map_sha256` of the map that says what is river, what is added ground and where an arrival is
read. Amendment 12 names it. Condition L8 freezes this file and not `data/aoi`."""

EDGE_FILL_MAX_M3 = 5.0e5
"""5 % of the smallest release in the design: what cut-off side valleys may still hold."""
RIVER_FILL_MAX_M = 10.0
"""The lower end of the flow depths the priors assume (10 to 20 m). A flat reach made by a deeper
fill than that is as large as the flow itself."""
RIVER_HALF_WIDTH_M = 90.0
"""How far from the mapped centreline a cell still counts as the river: 1.5 cells of 60 m."""
RELEASE_HEAD_M = 6000.0
"""How far down the river a release may start: the default of `release.emplace_release`."""
OUTLET_REACH_CELLS = 3.0
"""How far from the end of the river a downstream outlet may lie. `terrain.py` puts them within two
cells of the end of the centreline."""
FILLED_M = 0.01
"""Fill shallower than this is the drainage gradient, not a basin."""

NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))


OPENING_NAMES = ("side_outlet", "lateral", "extension")
COUNTED = ("side_outlet_mask", "extension_mask")
"""The two masks of `CorridorTerrain` that the solver and everything read along the river use."""
UNACCOUNTED = (
    "the masks that the solver reads do not hold it. A flow in a side valley would be recorded as "
    "an arrival on the river, and what leaves by a side outlet would not be told apart from "
    "outflow at the end"
)


class UnaccountedOpeningError(ValueError):
    """Water would not be counted rightly: a terrain has an opening that nothing accounts for, or
    the volumes of a run do not add up."""


def declared_openings(thing: object) -> dict[str, Any]:
    """What a terrain, the bed it carries, or a run says of side outlets and of added ground.

    The conditioned river beds (`bed.py`) have both, and their terrain also carries the bed it came
    from (`terrain.bed`). They are looked for by name, so a new kind of opening is not missed. An
    empty mask, a zero and None declare nothing. A dictionary is searched by its keys.
    """
    out: dict[str, Any] = {}
    for prefix, part in (("", thing), ("bed.", getattr(thing, "bed", None))):
        entries = part if isinstance(part, dict) else getattr(part, "__dict__", {})
        for name, value in entries.items():
            if any(n in name for n in OPENING_NAMES) and value is not None and np.any(value):
                out[prefix + name] = value
    return out


def river_strip(terrain: CorridorTerrain) -> BOOL:
    """The river cells within `RIVER_HALF_WIDTH_M` of the mapped centreline."""
    near: BOOL = np.abs(np.asarray(terrain.offset_m)) <= RIVER_HALF_WIDTH_M
    return terrain.river_mask & near


def links_shut_by_side_outlets(terrain: CorridorTerrain) -> tuple[int, int]:
    """`(all, those with an end in the river strip)`: corner links that the side outlets shut.

    A link is open only where the upper cell has no way down through a face, and an outlet is a way
    down. So an outlet level with the river can shut the link that the river drains through, and
    then takes all of it (ADR-0029).
    """
    side_outlets = terrain.side_outlet_mask
    if side_outlets is None:
        return 0, 0
    bed = np.asarray(terrain.elevation, dtype=np.float64)
    without, _ = draining_corners(bed, terrain.domain_mask, terrain.outflow_mask)
    with_them, _ = draining_corners(bed, terrain.domain_mask, terrain.outflow_mask | side_outlets)
    strip = river_strip(terrain)
    shut = beside = 0
    for side, may_open in without.items():
        lost = may_open & ~with_them[side]
        upper, lower = (
            (strip[:-1, :-1], strip[1:, 1:]) if side > 0.0 else (strip[:-1, 1:], strip[1:, :-1])
        )
        shut += int(lost.sum())
        beside += int((lost & (upper | lower)).sum())
    return shut, beside


def opening_problems(terrain: CorridorTerrain, corridor: BOOL | None = None) -> list[str]:
    """What is wrong with how a bed declares its side outlets and its added ground (amendment 11).

    `corridor` are the cells of the mapped corridor on this grid. Without it nobody can tell ground
    that was added and not declared, or left out (amendment 12), so whoever judges a bed for the
    ensemble has to pass it.
    """
    problems = []
    for name, value in sorted(declared_openings(terrain).items()):
        if name in COUNTED:
            continue
        mask = getattr(terrain, name.removeprefix("bed."), None)
        held = np.zeros(terrain.shape, dtype=bool) if mask is None else mask
        named = name.removeprefix("bed.") in COUNTED and np.shape(value) == terrain.shape
        if not named or not np.array_equal(np.asarray(value) & terrain.domain_mask, held):
            problems.append(f"{name} is set, and {UNACCOUNTED}")
    chainage = np.asarray(terrain.chainage_m, dtype=np.float64)
    river, strip = terrain.river_mask, river_strip(terrain)
    # the end of the river on the map: a bed that was cut short would end at its own outlets
    known = river if corridor is None else river | corridor
    end = float(chainage[known].max()) - OUTLET_REACH_CELLS * terrain.grid.resolution_m
    none = np.zeros(terrain.shape, dtype=bool)
    side = none if terrain.side_outlet_mask is None else terrain.side_outlet_mask
    added = none if terrain.extension_mask is None else terrain.extension_mask
    found = {
        "downstream outlets are not at the end of the river, so what leaves there has not passed "
        "it": terrain.outflow_mask & (chainage < end),
        "side outlets are not at the edge of the domain": side & ~_beside_edge(terrain.domain_mask),
        f"side outlets lie within {RIVER_HALF_WIDTH_M:g} m of the centreline, so they are outlets "
        "of the river": side & strip,
        f"side outlets lie in the first {RELEASE_HEAD_M / 1000:g} km of the river, where a release "
        "may start": side & river & (chainage <= RELEASE_HEAD_M),
    }
    if corridor is not None:
        found[
            "cells of the domain lie outside the mapped corridor and are not declared as added"
        ] = terrain.domain_mask & ~corridor & ~added
        found["cells of the mapped corridor are declared as added ground"] = added & corridor
        found["cells of the mapped corridor are not in the domain, so nothing is known of them"] = (
            corridor & ~terrain.domain_mask
        )
    problems += [f"{int(cells.sum())} {what}" for what, cells in found.items() if cells.any()]
    beside = links_shut_by_side_outlets(terrain)[1]
    if beside:
        problems.append(
            f"{beside} corner links beside the centreline are shut by side outlets, so the river "
            "could leave there"
        )
    return problems


def refuse_unaccounted_openings(terrain: CorridorTerrain) -> None:
    """Raise if side outlets or added ground of `terrain` would not be counted rightly."""
    if problems := opening_problems(terrain):
        raise UnaccountedOpeningError("; ".join(problems))


def fingerprint(terrain: CorridorTerrain) -> str:
    """sha256 over the grid and the bytes of every array of the bed that the solver reads.

    Side outlets and added ground are part of it where a bed has them, and so is the connectivity
    of a bed that was carved, and the name of a conditioned river bed. A bed that was only filled
    has the hash it always had.
    """
    digest = hashlib.sha256()
    digest.update(json.dumps(terrain.grid.model_dump(mode="json"), sort_keys=True).encode())
    for name in ("elevation", "domain_mask", "outflow_mask", "erodible_depth", "chainage_m"):
        array = np.ascontiguousarray(getattr(terrain, name))
        # outside the corridor nothing is read, and the elevation there may be a NaN of any kind
        inside = np.where(terrain.domain_mask, array, np.zeros((), dtype=array.dtype))
        digest.update(f"{name} {inside.dtype.str} {inside.shape}\n".encode())
        digest.update(inside.tobytes())
    identity = {**terrain.connectivity_identity(), **terrain.bed_identity()}
    for name, text in sorted(identity.items()):
        digest.update(f"{name} {text}\n".encode())
    for name, value in sorted(declared_openings(terrain).items()):
        digest.update(f"{name}\n".encode() + np.ascontiguousarray(value).tobytes())
    return digest.hexdigest()


@functools.lru_cache(maxsize=4)
def tree_bed(repo: Path, resolution_m: float) -> CorridorTerrain:
    """The bed the tree builds. Raises `FileNotFoundError` without the corridor elevation model."""
    return corridor_terrain(repo, resolution_m=resolution_m)


def mapped_corridor(repo: Path, terrain: CorridorTerrain) -> BOOL:
    """The cells of the mapped corridor on the grid of `terrain`, as `terrain.py` rasterises it."""
    return rasterise_mask(terrain.grid, read_corridor_polygons(repo / "data" / "aoi" / DEFAULT_AOI))


def map_sha256(repo: Path) -> str:
    """One hash over the names and the contents of `MAP_FILES` in the working tree."""
    digest = hashlib.sha256()
    for name in MAP_FILES:
        content = (repo / "data" / "aoi" / DEFAULT_AOI / name).read_bytes()
        digest.update(f"{name}\0".encode() + hashlib.sha256(content).digest())
    return digest.hexdigest()


def map_problems(repo: Path, terrain: CorridorTerrain) -> list[str]:
    """Why the map on disk cannot say what is missing from this bed (amendment 12)."""
    problems = []
    if (found := map_sha256(repo)) != MAP_SHA256:
        problems.append(f"the map in data/aoi is {found[:12]} and the code names {MAP_SHA256[:12]}")
    grid = terrain.grid
    wider = grid.model_copy(
        update={
            "x_min": grid.x_min - grid.resolution_m,
            "x_max": grid.x_max + grid.resolution_m,
            "y_min": grid.y_min - grid.resolution_m,
            "y_max": grid.y_max + grid.resolution_m,
            "width": grid.width + 2,
            "height": grid.height + 2,
        }
    )
    # one polygon, so it cannot be off the grid without crossing the ring of cells around it
    ring = rasterise_mask(wider, read_corridor_polygons(repo / "data" / "aoi" / DEFAULT_AOI))
    ring[1:-1, 1:-1] = False
    if ring.any():
        problems.append("the mapped corridor runs off the grid of the bed")
    return problems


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
    problems: tuple[str, ...] = ()
    """What is wrong with how it declares its openings: `opening_problems`."""
    side_outlet_cells: int = 0
    added_cells: int = 0
    links_shut: int = 0
    """Corner links that its side outlets shut."""

    @property
    def acceptable(self) -> bool:
        return (
            not self.problems
            and self.edge_fill_volume_m3 <= EDGE_FILL_MAX_M3
            and self.river_fill_max_m <= RIVER_FILL_MAX_M
        )


def _beside_edge(mask: BOOL) -> BOOL:
    """The cells that have a neighbour outside `mask`, or off the grid."""
    height, width = mask.shape
    padded = np.pad(mask, 1, constant_values=False)
    beside = np.zeros_like(mask)
    for dr, dc in NEIGHBOURS:
        beside |= ~padded[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width]
    return beside


def _touching_edge(filled: BOOL, mask: BOOL) -> BOOL:
    """The filled cells of every basin that has a cell beside the edge of `mask`."""
    height, width = mask.shape
    out = filled & _beside_edge(mask)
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


def measure(terrain: CorridorTerrain, corridor: BOOL | None = None) -> BedMeasurement:
    """How far the bed the solver runs on was raised above the elevation model, and where.

    Added ground counts like the rest, and the edge is that of the whole domain, so fill cannot be
    hidden by declaring it added. `corridor` is for `opening_problems`.
    """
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
        problems=tuple(opening_problems(terrain, corridor)),
        side_outlet_cells=_count(terrain.side_outlet_mask),
        added_cells=_count(terrain.extension_mask),
        links_shut=links_shut_by_side_outlets(terrain)[0],
    )


def _count(mask: BOOL | None) -> int:
    return 0 if mask is None else int(mask.sum())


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

    Only the elevation differs. The domain, its outlets and the erodible layer stay the same. A bed
    with side outlets is cut to drain to those as well. The
    release is placed by elevation, so where the two beds differ in its band a few of its cells do.
    """
    raw = np.asarray(terrain.elevation_raw, dtype=np.float64)
    mask, outflow = terrain.domain_mask, terrain.outflow_mask
    if terrain.side_outlet_mask is not None:
        outflow = outflow | terrain.side_outlet_mask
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
