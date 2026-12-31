"""An alternative river bed for the runout model: extend the domain, breach, then fill.

`terrain.py` fills every depression inside the corridor mask from the downstream end only. Two
things go wrong (`reports/runout_bed/DESIGN.md`): ground that drains out of the corridor is dammed
by the mask edge, and noise on the river itself becomes ponds and lips. This module builds a bed
that does neither, and records every cell it changes. It is **off by default** and imports nothing
from the solver.

Order of work in `condition_bed` (as amended, DESIGN.md Amendments 1, 3 and 4):

1. **Edge.** Lower ground beyond the corridor is followed downhill. Where it returns to the
   corridor, those cells join the domain. Only where it never returns, within the ground supplied,
   does the edge cell become a side outlet.
2. **Channel floor.** Within `belt_half_width_m` of the river line, a cell takes the lowest native
   value under it, but only if that value is within `channel_height_m` of the local floor. Banks
   keep their average. In the `multi-source` bed, native cells that the Copernicus filling mask
   says were patched from ASTER or SRTM first take the optical AW3D30 value, less a locally
   measured datum offset. In the `lower-of-two` bed they take the lower of the two instead, so
   that ground AW3D30 does not show is not believed, and every place where that lowers the river
   by more than the error is named.
3. **Breach.** Each remaining low point is cut to lower ground along the path that removes the
   least volume, across cell faces only (after Lindsay 2016, doi:10.1002/hyp.10648). A cut longer
   or deeper than the limits is not made. The `kept-barriers` bed leaves depressions that every
   elevation source shows as open basins. The `patch-breach` bed then cuts the lows on the river
   that are left, at any length and depth, but lowers by more than the error only ground that
   GLO-30 patched from ASTER or SRTM. Each such cut is named.
4. **Fill.** What is left is filled from all outlets across cell faces (priority flood, Barnes et
   al. 2014, doi:10.1016/j.cageo.2013.04.024).

Cutting a real barrier and filling the basin behind it both let a flow pass too early. Only
`kept-barriers` holds material back. Every bed says so in `assumptions`.

What it cannot know stays unknown: the geometry of a mapped dam or intake is `None`, never
inferred, and a bed with such a structure near a cut says so in `assumptions`.
"""

from __future__ import annotations

import heapq
import math
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
I64 = NDArray[np.int64]

FLM_EDITED = 1
FLM_TANDEMX = 2
FLM_ASTER = 3
FLM_SRTM90 = 4
FLM_SRTM30 = 5
FLM_AW3D30 = 9
"""Copernicus filling-mask classes: which product a GLO-30 cell was patched from."""

SUBSTITUTED_FLM = (FLM_ASTER, FLM_SRTM90, FLM_SRTM30)

REASONS = ("native_floor", "source_substitution", "breach", "fill", "gradient")

DRAINS_NOWHERE = 0
DRAINS_DOWNSTREAM = 1
DRAINS_SIDEWAYS = 2

_FACES = ((-1, 0), (1, 0), (0, -1), (0, 1))
_ALL = (*_FACES, (-1, -1), (-1, 1), (1, -1), (1, 1))

EVIDENCE_MIN_DEPTH_M = 10.0
EVIDENCE_ABSENT_RATIO = 0.25
EVIDENCED = "present_in_every_source"
NO_POND_M = 1.0
"""DESIGN.md calls a patch a pond when the fill raises it by more than this."""


@dataclass(frozen=True)
class BedSpec:
    """Which bed, and every number that shapes it. All were set before any bed was built."""

    bed_id: str
    native_floor: bool
    breach: bool
    substitute_sources: bool = False
    never_raise: bool = False
    """With `substitute_sources`: take AW3D30 only where it is the lower of the two."""
    keep_evidenced: bool = False
    """Neither cut nor fill a depression that every elevation source shows."""
    long_cuts: bool = False
    """Cut lows on the river beyond both limits, through patched ground only."""
    belt_half_width_m: float = 90.0
    channel_height_m: float = 4.7
    """How far above the local floor the native value may lie and still be channel, not bank."""
    floor_bin_m: float = 60.0
    max_cut_length_m: float = 1200.0
    max_cut_depth_m: float = 80.0
    fill_gradient_m: float = 1.0e-3
    min_breach_slope: float = 1.0e-4
    """Least slope of a cut. Also how much lower the ground at its far end must be."""
    max_flat_lowering_m: float = 2.0
    """How far a cut may lower the flat it starts on: the tolerance rule R3c allows on water."""
    record_threshold_m: float = 0.01
    default_error_m: float = 4.7
    """Vertical error where GLO-30 gives none: the GLO-30 to AW3D30 floor-profile spread."""
    structural_factor: float = 3.0
    structure_upstream_m: float = 600.0
    structure_downstream_m: float = 900.0
    structure_offset_m: float = 600.0
    datum_window_m: float = 5000.0
    datum_min_cells: int = 30
    reach_gap_m: float = 180.0
    """Lowered cells farther apart along the river than this are listed as separate reaches."""

    @property
    def structural_error_m(self) -> float:
        """More than this is not error, where GLO-30 gives none of its own."""
        return self.structural_factor * self.default_error_m


BEDS: dict[str, BedSpec] = {
    "fill-open": BedSpec("fill-open", native_floor=False, breach=False),
    "glo-breach": BedSpec("glo-breach", native_floor=True, breach=True),
    "multi-source": BedSpec(
        "multi-source", native_floor=True, breach=True, substitute_sources=True
    ),
    "kept-barriers": BedSpec("kept-barriers", native_floor=True, breach=True, keep_evidenced=True),
    "lower-of-two": BedSpec(
        "lower-of-two", native_floor=True, breach=True, substitute_sources=True, never_raise=True
    ),
    "patch-breach": BedSpec("patch-breach", native_floor=True, breach=True, long_cuts=True),
}


@dataclass(frozen=True)
class NativeLayers:
    """Source-resolution layers on a grid with the coarse grid's corner and a whole-number ratio.

    `glo` and `aw3d` must be resampled the way the coarse bed is, so that at equal cell size the
    channel-floor step changes nothing.
    """

    resolution_m: float
    glo: F64
    flm: NDArray[np.uint8] | None = None
    hem: F64 | None = None
    aw3d: F64 | None = None
    pond_depth: dict[str, F64] = field(default_factory=dict)
    """Per source (`glo`, `srtm`, `aw3d`): depth of the unmasked flood, for evidence classes."""


@dataclass(frozen=True)
class Structure:
    """A mapped dam, weir or hydropower works. Its crest and pond level are not known here."""

    structure_id: str
    name: str
    kind: str
    chainage_m: float
    offset_m: float


@dataclass(frozen=True)
class BedInputs:
    """What `build_terrain(bed=...)` takes."""

    spec: BedSpec
    native: NativeLayers | None = None
    structures: tuple[Structure, ...] = ()


@dataclass(frozen=True)
class Depression:
    """One closed low (or undrained flat) of the surface left by step 2, and what was done."""

    depression_id: int
    action: str
    """`cut`, `fill`, `cut_and_fill`, `kept` (left as an open basin), or `none` where nothing
    moved by more than the threshold."""
    chainage_m: float
    chainage_min_m: float
    chainage_max_m: float
    offset_m: float
    depth_m: float
    volume_m3: float
    max_cut_m: float
    cut_length_m: float
    cut_volume_m3: float
    max_fill_m: float
    fill_volume_m3: float
    limit_exceeded: str | None
    evidence: str
    structure_present: bool
    structure_ids: tuple[str, ...]
    structure_geometry: None = None


@dataclass(frozen=True)
class LoweredReach:
    """A stretch of river that step 2 lowered by more than the error, because AW3D30 is lower.

    No cut is recorded there, so this is the only trace of a barrier that vanished in step 2.
    """

    from_m: float
    to_m: float
    deepest_at_m: float
    max_lowering_m: float
    cells: int
    evidence: str
    """Class of the deepest pond within `reach_gap_m` of the reach before the change, or `no_pond`.
    A pond lies upstream of its barrier, so it is not under the lowered cells themselves."""
    structure_ids: tuple[str, ...]


@dataclass(frozen=True)
class LongCut:
    """A cut from a low on the river that the limits had left (`BedSpec.long_cuts`).

    Most go beyond a limit. One can be short, where an earlier long cut has come near.
    """

    chainage_m: float
    offset_m: float
    to_chainage_m: float
    """Where the ground the cut reaches lies."""
    length_m: float
    max_cut_m: float
    """Deepest below the surface step 2 left."""
    max_lowering_m: float
    """Deepest below today's ground."""
    volume_m3: float
    """What this cut alone took away."""
    cells_over_error: int
    """Cells that this cut alone lowers by more than the default error. All must be patches."""
    cells_beyond_belt: int
    depression_id: int
    evidence: str
    structure_ids: tuple[str, ...]


@dataclass(frozen=True)
class StandingPond:
    """A pond near the river that the bed with long cuts still fills by more than 1 m."""

    from_m: float
    to_m: float
    deepest_at_m: float
    max_fill_m: float
    """Counted from the surface after all cuts."""
    volume_m3: float


@dataclass(frozen=True)
class ConditionedBed:
    """The bed, its outlets, and a record of every change."""

    spec: BedSpec
    resolution_m: float
    elevation: F64
    surface_before: F64
    """The surface after step 2 and before any cut or fill."""
    domain_mask: BOOL
    outflow_mask: BOOL
    side_outlet_mask: BOOL
    """Edge cells whose lower ground outside never returns, within the ground supplied."""
    extension_mask: BOOL
    """Domain cells outside the corridor. They carry flow back to it and are never release cells;
    their chainage is that of the nearest river point, so binned profiles must leave them out."""
    unknown_edge_mask: BOOL
    """Domain-edge cells with no data beyond them, which therefore stayed closed."""
    channel_mask: BOOL
    """Belt cells that step 2 treats as channel, not bank."""
    kept_mask: BOOL
    """Cells of basins left open. The bed there has no path to an outlet until they fill."""
    spill_surface: F64
    """The bed with every kept basin filled to its lip: what decides where water goes next."""
    breach_mask: BOOL
    alterations: NDArray[Any]
    depressions: tuple[Depression, ...]
    lowered_reaches: tuple[LoweredReach, ...]
    """Only in a bed that takes the lower of two sources."""
    cut_surface: F64
    """The surface after every cut and before any filling."""
    long_cut_mask: BOOL
    """Cells on the path of a long cut."""
    long_cuts: tuple[LongCut, ...]
    standing_ponds: tuple[StandingPond, ...]
    assumptions: tuple[str, ...]
    dropped_cells: int
    unconnected_cells: int
    """Ground that belongs to the domain but touches it only at a corner, and is left out."""

    @property
    def bed_id(self) -> str:
        return self.spec.bed_id

    def destination(self) -> NDArray[np.int8]:
        """Where each cell's steepest descent path leaves: downstream, sideways or nowhere."""
        return drainage_destination(
            self.spill_surface, self.domain_mask, self.outflow_mask, self.side_outlet_mask
        )

    def summary(self) -> dict[str, Any]:
        area = self.resolution_m**2
        table = self.alterations
        change = table["new_m"] - table["original_m"]
        cut = np.where(self.domain_mask, self.surface_before - self.elevation, 0.0)
        by_reason = {}
        for reason in REASONS:
            sel = table["reason"] == reason
            by_reason[reason] = {
                "cells": int(sel.sum()),
                "lowered_m3": float(-np.minimum(change[sel], 0.0).sum() * area),
                "raised_m3": float(np.maximum(change[sel], 0.0).sum() * area),
            }
        return {
            "bed_id": self.bed_id,
            "resolution_m": self.resolution_m,
            "domain_cells": int(self.domain_mask.sum()),
            "dropped_cells": self.dropped_cells,
            "extension_cells": int(self.extension_mask.sum()),
            "channel_cells": int(self.channel_mask.sum()),
            "kept_cells": int(self.kept_mask.sum()),
            "kept_storage_m3": float((self.spill_surface - self.elevation)[self.kept_mask].sum())
            * area,
            "side_outlet_cells": int(self.side_outlet_mask.sum()),
            "unknown_edge_cells": int(self.unknown_edge_mask.sum()),
            "altered_cells": len(table),
            "lowered_m3": float(-np.minimum(change, 0.0).sum() * area),
            "raised_m3": float(np.maximum(change, 0.0).sum() * area),
            "breach_cut_m3": float(np.maximum(cut, 0.0).sum() * area),
            "fill_m3": float(np.maximum(-cut, 0.0).sum() * area),
            "by_reason": by_reason,
            "depressions": len(self.depressions),
            "depressions_by_action": {
                a: sum(d.action == a for d in self.depressions)
                for a in ("cut", "fill", "cut_and_fill", "kept", "none")
            },
        }


ALTERATION_DTYPE = np.dtype(
    [
        ("row", np.int64),
        ("col", np.int64),
        ("chainage_m", np.float64),
        ("offset_m", np.float64),
        ("original_m", np.float64),
        ("before_cut_or_fill_m", np.float64),
        ("new_m", np.float64),
        ("reason", "U20"),
        ("depression_id", np.int64),  # 0: none
        ("evidence", "U24"),
        ("structural", np.bool_),
        ("error_m", np.float64),
        ("flm_class", np.int64),  # 0: not supplied
        ("source", "U8"),
    ]
)


def classify_evidence(glo: float | None, srtm: float | None, aw3d: float | None) -> str:
    """How far three elevation sources agree that a pond is there, from its depth in each.

    The design document gives classes for 33 ponds but no formula. This rule was read back from
    that table and reproduces all 33; it adds no evidence of its own.
    """
    if glo is None or srtm is None or aw3d is None:
        return "not_evaluated"
    if min(glo, srtm, aw3d) >= EVIDENCE_MIN_DEPTH_M:
        return EVIDENCED
    if aw3d < EVIDENCE_ABSENT_RATIO * glo:
        return "absent_from_aw3d30"
    return "weaker_in_aw3d30"


def flood(
    elevation: F64, mask: BOOL, seeds: BOOL, epsilon: float, *, corners: bool = False
) -> tuple[F64, BOOL]:
    """Priority flood from `seeds` inside `mask`, across faces (or also corners).

    Returns the filled surface and the cells reached. A cell not reached keeps its value.
    """
    height, width = elevation.shape
    stride = width + 2
    z: list[float] = np.pad(elevation, 1, constant_values=np.nan).ravel().tolist()
    todo: list[bool] = np.pad(mask, 1).ravel().tolist()
    steps = [dr * stride + dc for dr, dc in (_ALL if corners else _FACES)]
    heap: list[tuple[float, int]] = []
    for i in np.flatnonzero(np.pad(seeds & mask, 1).ravel()).tolist():
        heap.append((z[i], i))
        todo[i] = False
    heapq.heapify(heap)
    raised: deque[tuple[float, int]] = deque()
    while heap or raised:
        # cells raised to the current level need no sorting; take them while they are lowest
        if raised and (not heap or raised[0] <= heap[0]):
            level, i = raised.popleft()
        else:
            level, i = heapq.heappop(heap)
        lifted = level + epsilon
        for step in steps:
            j = i + step
            if not todo[j]:
                continue
            todo[j] = False
            if z[j] <= lifted:
                z[j] = lifted
                raised.append((lifted, j))
            else:
                heapq.heappush(heap, (z[j], j))
    out = np.asarray(z, dtype=np.float64).reshape(height + 2, width + 2)[1:-1, 1:-1]
    left = np.asarray(todo, dtype=bool).reshape(height + 2, width + 2)[1:-1, 1:-1]
    return np.where(mask & ~left, out, elevation), mask & ~left


def _neighbour(values: NDArray[Any], dr: int, dc: int, fill: Any) -> NDArray[Any]:
    """`values` shifted so each cell holds its neighbour's value; `fill` past the grid."""
    padded = np.pad(values, 1, constant_values=fill)
    height, width = values.shape
    return padded[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width]


def side_outlets(raw: F64, mask: BOOL, outflow: BOOL) -> tuple[BOOL, BOOL]:
    """`(open, unknown)`: edge cells that drain out of the mask, and those we cannot tell about."""
    outside = np.where(~mask, raw, np.nan)
    lower = np.zeros_like(mask)
    missing = np.zeros_like(mask)
    for dr, dc in _ALL:
        beyond = _neighbour(outside, dr, dc, np.nan)
        lower |= beyond < raw
        missing |= ~_neighbour(mask, dr, dc, False) & ~np.isfinite(beyond)
    opened = mask & lower & ~outflow
    return opened, mask & missing & ~opened & ~outflow


def _receivers(elevation: F64, domain: BOOL) -> I64:
    """The flat index of each cell's steepest lower neighbour of eight, or -1."""
    height, width = elevation.shape
    best = np.zeros(elevation.shape)
    receiver = np.full(elevation.shape, -1, dtype=np.int64)
    index = np.arange(height * width).reshape(height, width)
    walled = np.where(domain, elevation, np.inf)
    for dr, dc in _ALL:
        drop = (elevation - _neighbour(walled, dr, dc, np.inf)) / math.hypot(dr, dc)
        better = domain & (drop > best)
        best = np.where(better, drop, best)
        receiver = np.where(better, index + dr * width + dc, receiver)
    return receiver


def extend_domain(raw: F64, mask: BOOL, outflow: BOOL) -> tuple[BOOL, BOOL]:
    """`(domain, side outlets)`: add the ground outside `mask` that leads back into it.

    The smallest set that holds `mask` and, for each of its cells, every lower neighbour whose free
    descent returns to `mask`, with that descent and a cell beside each corner it crosses. "Free"
    is over the filled surface of all the ground supplied, which may only drain at the limit of the
    data. A cell with lower ground beyond the domain that never returns becomes a side outlet.
    """
    height, width = raw.shape
    valid = np.isfinite(raw)
    interior = np.ones_like(valid)
    for dr, dc in _ALL:
        interior &= _neighbour(valid, dr, dc, False)
    limit = valid & ~interior
    level, reached = flood(raw, valid, limit, 1.0e-4, corners=True)
    down = _receivers(level, reached).ravel()
    exits = limit.ravel()
    returns = mask.ravel().copy()
    fixed = returns | exits
    for i in np.argsort(np.where(reached, level, np.inf), axis=None)[: int(reached.sum())].tolist():
        if not fixed[i] and down[i] >= 0:
            returns[i] = returns[down[i]]

    stride = width + 2
    z: list[float] = (
        np.pad(np.where(valid, raw, np.inf), 1, constant_values=np.inf).ravel().tolist()
    )
    back: list[bool] = np.pad(returns.reshape(height, width), 1).ravel().tolist()
    row, col = np.divmod(down, width)
    padded = np.where(down < 0, 0, (row + 1) * stride + col + 1).reshape(height, width)
    follow: list[int] = np.pad(padded, 1).ravel().tolist()  # 0 is a rim cell, never part of `back`
    inside: list[bool] = np.pad(mask, 1).ravel().tolist()
    stack = np.flatnonzero(np.pad(mask, 1).ravel()).tolist()
    steps = [dr * stride + dc for dr, dc in _ALL]
    between = {dr * stride + dc: (dr * stride, dc) for dr, dc in _ALL if dr and dc}
    while stack:
        i = stack.pop()
        for j in (*(i + s for s in steps if z[i + s] < z[i]), follow[i]):
            if not back[j] or inside[j]:
                continue
            inside[j] = True
            stack.append(j)
            # water that leaves across a corner needs a way round it: the fill uses faces only
            beside = [i + s for s in between.get(j - i, ())]
            if beside and not any(inside[k] for k in beside):
                k = min((k for k in beside if back[k]), key=lambda k: z[k], default=0)
                if k:
                    inside[k] = True
                    stack.append(k)
    domain = np.asarray(inside, dtype=bool).reshape(height + 2, stride)[1:-1, 1:-1]
    side, _ = side_outlets(raw, domain, outflow)
    return domain, side


def drainage_destination(
    elevation: F64, domain: BOOL, outflow: BOOL, side: BOOL
) -> NDArray[np.int8]:
    """Follow steepest descent over eight neighbours from every cell to the outlet it reaches."""
    height, width = elevation.shape
    receiver = _receivers(elevation, domain)
    out = np.zeros(height * width, dtype=np.int8)
    out[side.ravel()] = DRAINS_SIDEWAYS
    out[outflow.ravel()] = DRAINS_DOWNSTREAM
    fixed = (side | outflow).ravel()
    down = receiver.ravel()
    for i in np.argsort(elevation, axis=None).tolist():
        if not fixed[i] and down[i] >= 0:
            out[i] = out[down[i]]
    return np.where(domain, out.reshape(height, width), DRAINS_NOWHERE).astype(np.int8)


def _blocks(values: NDArray[Any], factor: int) -> NDArray[Any]:
    """`(rows, cols, factor * factor)`: the native cells under each coarse cell."""
    height, width = values.shape[0] // factor, values.shape[1] // factor
    split = values.reshape(height, factor, width, factor).swapaxes(1, 2)
    return split.reshape(height, width, factor * factor)


def aw3d_offset(native: NativeLayers, chainage: F64, belt: BOOL, spec: BedSpec) -> F64:
    """AW3D30 minus GLO-30 along the river, measured in belt cells that are TanDEM-X data.

    One value per coarse cell: the median over genuine cells within `datum_window_m` of chainage,
    the window doubling until it holds `datum_min_cells`.
    """
    if native.aw3d is None or native.flm is None:
        raise ValueError(f"bed {spec.bed_id!r} needs the AW3D30 layer and the filling mask")
    factor = native.glo.shape[0] // chainage.shape[0]
    genuine = _blocks(native.flm, factor) == FLM_TANDEMX
    difference = _blocks(native.aw3d - native.glo, factor)
    usable = genuine & np.isfinite(difference) & belt[..., None]
    if not usable.any():
        raise ValueError("no genuine TanDEM-X cell near the river to measure the datum offset in")
    where = np.broadcast_to(chainage[..., None], usable.shape)[usable]
    values = difference[usable]
    order = np.argsort(where, kind="stable")
    where, values = where[order], values[order]
    need = min(spec.datum_min_cells, values.size)
    knots = np.arange(0.0, float(np.nanmax(chainage)) + 1000.0, 500.0)
    medians = np.empty(knots.size)
    for k, s in enumerate(knots):
        window = spec.datum_window_m
        while True:
            lo, hi = np.searchsorted(where, (s - window, s + window))
            if hi - lo >= need:
                break
            window *= 2.0
        medians[k] = np.median(values[lo:hi])
    return np.asarray(np.interp(chainage, knots, medians), dtype=np.float64)


@dataclass
class _Floor:
    surface: F64
    channel: BOOL
    substituted: BOOL
    flm: I64
    error: F64


def _channel_floor(
    raw: F64, mask: BOOL, chainage: F64, belt: BOOL, spec: BedSpec, native: NativeLayers | None
) -> _Floor:
    """Step 2: the lowest native value under each channel cell, and where it came from."""
    nowhere = np.zeros(raw.shape, dtype=bool)
    flm = np.zeros(raw.shape, dtype=np.int64)
    error = np.full(raw.shape, spec.default_error_m)
    substituted = np.zeros(raw.shape, dtype=bool)
    if native is None:
        if spec.native_floor:
            raise ValueError(f"bed {spec.bed_id!r} needs native layers")
        return _Floor(raw.copy(), nowhere, substituted, flm, error)
    factor = native.glo.shape[0] // raw.shape[0]
    if native.glo.shape != (raw.shape[0] * factor, raw.shape[1] * factor):
        raise ValueError("native layers must cover the grid with a whole number of cells each")
    glo = _blocks(native.glo, factor)
    base = raw
    replaced = np.zeros(glo.shape, dtype=bool)
    if spec.substitute_sources:
        if native.aw3d is None or native.flm is None:
            raise ValueError(f"bed {spec.bed_id!r} needs the AW3D30 layer and the filling mask")
        optical = _blocks(native.aw3d, factor)
        patched = np.isin(_blocks(native.flm, factor), SUBSTITUTED_FLM)
        replaced = patched & belt[..., None] & np.isfinite(optical)
        if replaced.any():
            offset = aw3d_offset(native, chainage, belt, spec)
            optical = optical - offset[..., None]
            if spec.never_raise:
                replaced &= optical < glo
            patched_floor = np.where(replaced, optical, glo)
            shift = np.nan_to_num(patched_floor - glo).mean(axis=2)
            base, glo = raw + shift, patched_floor
    pick = np.argmin(np.where(np.isfinite(glo), glo, np.inf), axis=2)[..., None]
    lowest = np.take_along_axis(glo, pick, axis=2)[..., 0]
    if native.flm is not None:
        flm = np.take_along_axis(_blocks(native.flm, factor), pick, axis=2)[..., 0].astype(np.int64)
    if native.hem is not None:
        hem = np.take_along_axis(_blocks(native.hem, factor), pick, axis=2)[..., 0]
        error = np.where(np.isfinite(hem), hem, spec.default_error_m)
    if not spec.native_floor:
        return _Floor(raw.copy(), nowhere, substituted, flm, error)
    use = mask & belt & np.isfinite(lowest)
    channel = np.zeros(raw.shape, dtype=bool)
    channel[use] = lowest[use] <= (
        local_floor(lowest[use], chainage[use], spec.floor_bin_m) + spec.channel_height_m
    )
    substituted = mask & belt & replaced.any(axis=2)
    surface = np.where(channel, np.minimum(base, lowest), np.where(mask & belt, base, raw))
    return _Floor(surface, channel, substituted, flm, error)


def unpatched_error(native: NativeLayers | None, shape: tuple[int, int], spec: BedSpec) -> F64:
    """How far a long cut may lower each cell: without limit (inf) if all native cells under it are
    patches from ASTER or SRTM, else three times the least error value under it."""
    if native is None or native.flm is None:
        raise ValueError(f"bed {spec.bed_id!r} needs the filling mask")
    factor = native.glo.shape[0] // shape[0]
    patched = np.isin(_blocks(native.flm, factor), SUBSTITUTED_FLM).all(axis=2)
    error = np.full(shape, spec.default_error_m)
    if native.hem is not None:
        hem = _blocks(native.hem, factor)
        least = np.where(np.isfinite(hem), hem, np.inf).min(axis=2)
        error = np.where(np.isfinite(least), least, error)
    return np.where(patched, np.inf, spec.structural_factor * error)


def lowered_reaches(
    raw: F64,
    floor: _Floor,
    chainage: F64,
    belt: BOOL,
    spec: BedSpec,
    source_depths: dict[str, F64],
    structures: Sequence[Structure],
) -> tuple[LoweredReach, ...]:
    """Where step 2 lowers the river by more than the error on the word of AW3D30."""
    drop = np.where(floor.substituted, raw - floor.surface, 0.0)
    cells = np.flatnonzero(drop > spec.structural_error_m)
    if not cells.size:
        return ()
    cells = cells[np.argsort(chainage.ravel()[cells], kind="stable")]
    along = chainage.ravel()[cells]
    out = []
    for part in np.split(cells, np.flatnonzero(np.diff(along) > spec.reach_gap_m) + 1):
        s, fall = chainage.ravel()[part], drop.ravel()[part]
        first, last = float(s.min()), float(s.max())
        near = belt & (chainage >= first - spec.reach_gap_m) & (chainage <= last + spec.reach_gap_m)
        depths = {name: float(d[near].max()) for name, d in source_depths.items()}
        pond = depths.get("glo")
        out.append(
            LoweredReach(
                from_m=first,
                to_m=last,
                deepest_at_m=float(s[np.argmax(fall)]),
                max_lowering_m=float(fall.max()),
                cells=int(part.size),
                evidence="no_pond"
                if pond is not None and pond <= NO_POND_M
                else classify_evidence(*(depths.get(k) for k in ("glo", "srtm", "aw3d"))),
                structure_ids=tuple(
                    t.structure_id
                    for t in structures
                    if abs(t.offset_m) < spec.structure_offset_m
                    and first - spec.structure_upstream_m
                    < t.chainage_m
                    < last + spec.structure_downstream_m
                ),
            )
        )
    return tuple(out)


def local_floor(lowest: F64, chainage: F64, bin_m: float) -> F64:
    """The river floor beside each cell: the lowest value per `bin_m` of chainage, interpolated.

    Never below the cell's own bin, so each bin keeps at least one channel cell.
    """
    index = (chainage // bin_m).astype(np.int64)
    bins = np.full(int(index.max()) + 1, np.inf)
    np.minimum.at(bins, index, lowest)
    held = np.flatnonzero(np.isfinite(bins))
    between = np.interp(chainage, (held + 0.5) * bin_m, bins[held])
    return np.asarray(np.maximum(between, bins[index]), dtype=np.float64)


@dataclass
class _Cut:
    path: list[int]  # padded flat indices, start and far end excluded
    start: int
    limit: str | None  # why no cut was made
    end: int = -1
    long: bool = False
    taken: tuple[float, ...] = ()  # how far this cut lowered each cell of its path


def _breach(
    surface: F64,
    raw: F64,
    mask: BOOL,
    outlets: BOOL,
    resolution_m: float,
    spec: BedSpec,
    kept: BOOL,
    spill: F64,
    river: BOOL,
    may_lower: F64 | None,
) -> tuple[F64, BOOL, BOOL, list[_Cut]]:
    """Step 3. Returns the cut surface, the cells on a path, those only graded, and the cuts.

    Low points are taken lowest first, so the ground a cut reaches has already been dealt with.
    `kept` cells are never cut. A cut from below their `spill` level may not touch them or the
    ring around them, or it would open the barrier from the far side.

    With `may_lower`, the lows on `river` cells that the limits left are then taken again, lowest
    first and without limits. No long cut lowers a cell by more than `may_lower` below the surface
    that the cuts within the limits left.
    """
    height, width = surface.shape
    stride = width + 2
    z: list[float] = np.pad(surface, 1, constant_values=np.inf).ravel().tolist()
    # the depth limit holds against today's ground and against the surface being cut
    highest = np.maximum(raw, surface)
    original: list[float] = np.pad(highest, 1, constant_values=np.inf).ravel().tolist()
    inside: list[bool] = np.pad(mask, 1).ravel().tolist()
    outlet: list[bool] = np.pad(outlets & mask, 1).ravel().tolist()
    steps = [dr * stride + dc for dr, dc in _FACES]
    fall = spec.min_breach_slope * resolution_m
    held = np.where(kept, spill, -np.inf)
    held = np.max([held, *(_neighbour(held, dr, dc, -np.inf) for dr, dc in _ALL)], axis=0)
    keep: list[bool] = np.pad(kept, 1).ravel().tolist()
    barred: list[float] = np.pad(held, 1, constant_values=-np.inf).ravel().tolist()
    longest = int(spec.max_cut_length_m / resolution_m + 1e-9)

    walled = np.where(mask, surface, np.inf)
    lowest = np.min([_neighbour(walled, dr, dc, np.inf) for dr, dc in _FACES], axis=0)
    lows = np.flatnonzero(np.pad(mask & ~outlets & ~kept & (lowest >= surface), 1).ravel()).tolist()
    lows.sort(key=lambda i: (z[i], i))

    def cheapest(
        start: int, max_depth_m: float, most: float, least: list[float]
    ) -> tuple[list[int], int, bool]:
        """`(path between, far end or -1, whether the length limit was met)`."""
        level0 = z[start]
        best: dict[int, tuple[float, int]] = {start: (0.0, 0)}
        parent: dict[int, int] = {}
        heap = [(0.0, 0, start)]
        met_limit = False
        while heap:
            cost, count, i = heapq.heappop(heap)
            if best[i] != (cost, count):
                continue
            if count and z[i] < level0 - fall * count:
                path = []
                end = i
                i = parent[i]
                while i != start:
                    path.append(i)
                    i = parent[i]
                return path[::-1], end, met_limit
            if count >= most + 1:  # `count` cells would already be cut to get this far
                met_limit = True
                continue
            level = level0 - fall * (count + 1)
            for s in steps:
                j = i + s
                if not inside[j] or level0 < barred[j]:
                    continue
                excess = z[j] - level
                if excess > 0.0 and (
                    outlet[j] or original[j] - level > max_depth_m or level < least[j]
                ):
                    # lowering an outlet would claim to know the ground beyond it, and lowering
                    # the rim of a kept basin would open it
                    continue
                candidate = (cost + max(excess, 0.0), count + 1)
                if j not in best or candidate < best[j]:
                    best[j] = candidate
                    parent[j] = i
                    heapq.heappush(heap, (*candidate, j))
        return [], -1, met_limit

    def graded_cut(start: int, path: list[int], end: int, least: list[float]) -> list[float]:
        """The levels of a cut along `path`: an even fall, never below `least`."""
        level0 = z[start]
        foot = max(z[end], barred[end]) if keep[end] else z[end]  # a full basin's surface
        grade = max((level0 - foot) / (len(path) + 1), fall)
        profile: list[float] = []
        on_flat = True
        for k, i in enumerate(path, start=1):
            on_flat = on_flat and z[i] <= level0
            value = level0 - grade * k
            if on_flat:
                value = max(value, level0 - spec.max_flat_lowering_m - fall * k)
            profile.append(value)
        # The even grade can pass below a kept basin's rim, though the search kept the least
        # one above it. Hold the rim, and lift the cut before it so that it still falls.
        rim = [min(least[i], z[i]) for i in path]
        if any(low > v for low, v in zip(rim, profile, strict=True)):
            after = -math.inf
            for k in reversed(range(len(path))):
                after = profile[k] = max(profile[k], rim[k], after + fall)
        return profile

    on_path: set[int] = set()
    graded: set[int] = set()
    cuts: list[_Cut] = []

    def dig(start: int, path: list[int], end: int, profile: list[float], long: bool) -> None:
        level0, taken = z[start], []
        for i, value in zip(path, profile, strict=True):
            if z[i] <= level0:
                graded.add(i)
            else:
                graded.discard(i)
            on_path.add(i)
            taken.append(z[i] - value)
            z[i] = value
        cuts.append(_Cut(path, start, None, end, long, tuple(taken)))

    def drained(start: int) -> bool:
        return any(inside[start + s] and z[start + s] < z[start] for s in steps)

    for start in lows:
        if drained(start):
            continue  # an earlier cut already drained it
        path, end, met_limit = cheapest(start, spec.max_cut_depth_m, longest, barred)
        profile: list[float] = []
        if path:
            profile = graded_cut(start, path, end, barred)
            if any(
                original[i] - v > spec.max_cut_depth_m for i, v in zip(path, profile, strict=True)
            ):
                path = []
        if not path:
            if end >= 0 or cheapest(start, math.inf, longest, barred)[1] >= 0:
                limit = "depth"
            else:
                limit = "length" if met_limit else "no_lower_ground"
            cuts.append(_Cut([], start, limit))
            continue
        dig(start, path, end, profile, long=False)

    if may_lower is not None:
        near: list[bool] = np.pad(river, 1).ravel().tolist()
        room = np.pad(may_lower, 1, constant_values=0.0).ravel()
        level = np.asarray(z) - np.where(np.isfinite(room), room, 0.0)
        least = np.maximum(np.where(np.isfinite(room), level, -np.inf), barred).tolist()
        for refused in [c for c in cuts if c.limit is not None and near[c.start]]:
            start = refused.start
            if not drained(start):
                path, end, _ = cheapest(start, math.inf, math.inf, least)
                if not path:
                    continue
                dig(start, path, end, graded_cut(start, path, end, least), long=True)
            cuts.remove(refused)

    def as_mask(cells: set[int]) -> BOOL:
        flat = np.zeros((height + 2) * stride, dtype=bool)
        flat[list(cells)] = True
        return flat.reshape(height + 2, stride)[1:-1, 1:-1]

    cut = np.asarray(z, dtype=np.float64).reshape(height + 2, stride)[1:-1, 1:-1]
    return np.where(mask, cut, surface), as_mask(on_path), as_mask(graded), cuts


def _label(cells: BOOL) -> tuple[I64, int]:
    """Number the face-connected patches of `cells` from 1."""
    height, width = cells.shape
    stride = width + 2
    todo: list[bool] = np.pad(cells, 1).ravel().tolist()
    labels = np.zeros((height + 2) * stride, dtype=np.int64)
    count = 0
    for seed in np.flatnonzero(np.pad(cells, 1).ravel()).tolist():
        if not todo[seed]:
            continue
        count += 1
        todo[seed] = False
        stack = [seed]
        while stack:
            i = stack.pop()
            labels[i] = count
            for j in (i - stride, i + stride, i - 1, i + 1):
                if todo[j]:
                    todo[j] = False
                    stack.append(j)
    return labels.reshape(height + 2, stride)[1:-1, 1:-1], count


def _pond_depths(native: NativeLayers | None, shape: tuple[int, int]) -> dict[str, F64]:
    """The deepest unmasked pond under each coarse cell, per source."""
    if native is None:
        return {}
    factor = native.glo.shape[0] // shape[0]
    return {name: _blocks(d, factor).max(axis=2) for name, d in native.pond_depth.items()}


def _evidence(labels: I64, count: int, source_depths: dict[str, F64]) -> list[str]:
    """The evidence class of each numbered depression; entry 0 is "no depression"."""
    deepest = {}
    for name, depth in source_depths.items():
        deepest[name] = np.zeros(count + 1)
        np.maximum.at(deepest[name], labels.ravel(), depth.ravel())
    return [""] + [
        classify_evidence(
            *(float(deepest[k][n]) if k in deepest else None for k in ("glo", "srtm", "aw3d"))
        )
        for n in range(1, count + 1)
    ]


@dataclass(frozen=True)
class LowCells:
    """The arrays a long cut is described from."""

    raw: F64
    before: F64
    final: F64
    chainage: F64
    offset: F64
    belt: BOOL
    labels: I64


def _long_cuts(
    cuts: Sequence[_Cut],
    at: LowCells,
    depressions: Sequence[Depression],
    structures: Sequence[Structure],
    spec: BedSpec,
    resolution_m: float,
) -> tuple[BOOL, tuple[LongCut, ...]]:
    """The cells of every long cut, and one record of each, in order of chainage."""
    mask = np.zeros(at.raw.shape, dtype=bool)
    stride = at.raw.shape[1] + 2
    out = []
    for cut in cuts:
        rows, cols = np.divmod(np.asarray(cut.path), stride)
        on = (rows - 1, cols - 1)
        mask[on] = True
        r, c = divmod(cut.start, stride)
        low = (r - 1, c - 1)
        r, c = divmod(cut.end, stride)
        depth = (at.before - at.final)[on]
        along = np.append(at.chainage[on], at.chainage[low])
        number = int(at.labels[low])
        out.append(
            LongCut(
                chainage_m=float(at.chainage[low]),
                offset_m=float(at.offset[low]),
                to_chainage_m=float(at.chainage[r - 1, c - 1]),
                length_m=len(cut.path) * resolution_m,
                max_cut_m=float(depth.max()),
                max_lowering_m=float((at.raw - at.final)[on].max()),
                volume_m3=sum(cut.taken) * resolution_m**2,
                cells_over_error=sum(v > spec.structural_error_m for v in cut.taken),
                cells_beyond_belt=int((~at.belt[on]).sum()),
                depression_id=number,
                evidence=depressions[number - 1].evidence,
                structure_ids=tuple(
                    t.structure_id
                    for t in structures
                    if abs(t.offset_m) < spec.structure_offset_m
                    and along.min() - spec.structure_upstream_m
                    < t.chainage_m
                    < along.max() + spec.structure_downstream_m
                ),
            )
        )
    return mask, tuple(sorted(out, key=lambda x: x.chainage_m))


def _standing_ponds(
    fill: F64, chainage: F64, belt: BOOL, spec: BedSpec, area: float
) -> tuple[StandingPond, ...]:
    """Ponds over 1 m that reach the river, wherever their lowest point lies."""
    labels, count = _label(fill > spec.record_threshold_m)
    out = []
    for number in np.unique(labels[belt & (labels > 0)]).tolist() if count else []:
        cells = np.flatnonzero(labels == number)
        depth, s = fill.ravel()[cells], chainage.ravel()[cells]
        if depth.max() > NO_POND_M:
            out.append(
                StandingPond(
                    from_m=float(s.min()),
                    to_m=float(s.max()),
                    deepest_at_m=float(s[np.argmax(depth)]),
                    max_fill_m=float(depth.max()),
                    volume_m3=float(depth.sum() * area),
                )
            )
    return tuple(sorted(out, key=lambda x: x.from_m))


def condition_bed(
    raw: F64,
    mask: BOOL,
    outflow: BOOL,
    chainage: F64,
    offset: F64,
    spec: BedSpec,
    *,
    resolution_m: float,
    native: NativeLayers | None = None,
    structures: Sequence[Structure] = (),
) -> ConditionedBed:
    """Build one bed. `raw` must extend past `mask`: what lies beyond decides the domain.

    Supply as much ground as is held. A path that leaves it counts as never returning.
    """
    raw = np.asarray(raw, dtype=np.float64)
    if not (raw.shape == mask.shape == outflow.shape == chainage.shape == offset.shape):
        raise ValueError("raw, mask, outflow, chainage and offset must have the same shape")
    mask = mask & np.isfinite(raw)
    outflow = outflow & mask
    if not outflow.any():
        raise ValueError("no downstream outlet cell lies inside the mask")
    area = resolution_m**2
    corridor = mask
    belt = corridor & (np.abs(offset) < spec.belt_half_width_m)
    mask, side = extend_domain(raw, corridor, outflow)
    _, unknown = side_outlets(raw, mask, outflow)
    outlets = outflow | side

    floor = _channel_floor(raw, mask, chainage, belt, spec, native)
    before = floor.surface
    level, _ = flood(before, mask, outlets, 0.0)
    labels, count = _label(mask & (level - before > spec.record_threshold_m))
    source_depths = _pond_depths(native, raw.shape)
    kept: BOOL = np.zeros_like(mask)
    if spec.keep_evidenced:
        if set(source_depths) != {"glo", "srtm", "aw3d"}:
            raise ValueError(f"bed {spec.bed_id!r} needs the pond depth of all three sources")
        found = np.asarray([v == EVIDENCED for v in _evidence(labels, count, source_depths)])
        kept = np.asarray(found[labels], dtype=bool)

    lowered: tuple[LoweredReach, ...] = ()
    if spec.never_raise:
        lowered = lowered_reaches(raw, floor, chainage, belt, spec, source_depths, structures)

    if spec.breach:
        cut_surface, on_path, graded, cuts = _breach(
            before,
            raw,
            mask,
            outlets,
            resolution_m,
            spec,
            kept,
            level,
            belt,
            unpatched_error(native, raw.shape, spec) if spec.long_cuts else None,
        )
    else:
        cut_surface, cuts = before, []
        on_path = graded = np.zeros_like(mask)
    spill, reached = flood(cut_surface, mask, outlets, spec.fill_gradient_m)
    final = np.where(kept, before, spill)
    level_after, _ = flood(cut_surface, mask, outlets, 0.0)
    dropped = int((corridor & ~reached).sum())
    domain = reached

    # a cut runs on past the pond it drains: those cells carry the pond's number too
    stride = raw.shape[1] + 2
    for item in cuts:
        r, c = divmod(item.start, stride)
        if item.path and not labels[r - 1, c - 1]:
            count += 1  # a flat with no depth still has to be cut to drain, and is recorded
            labels[r - 1, c - 1] = count
    owner = labels.copy()
    limits: dict[int, str] = {}
    lengths: dict[int, float] = {}
    for item in cuts:
        r, c = divmod(item.start, stride)
        number = int(labels[r - 1, c - 1])
        if not number:
            continue
        if item.limit is not None:
            limits.setdefault(number, item.limit)
            continue
        lengths[number] = max(lengths.get(number, 0.0), len(item.path) * resolution_m)
        for i in item.path:
            pr, pc = divmod(i, stride)
            if not owner[pr - 1, pc - 1]:
                owner[pr - 1, pc - 1] = number

    cut_depth = np.where(domain, np.maximum(before - final, 0.0), 0.0)
    fill_depth = np.where(domain, np.maximum(final - before, 0.0), 0.0)
    pond = np.where(mask, level - before, 0.0)
    order = np.argsort(owner, axis=None, kind="stable")
    bounds = np.searchsorted(owner.ravel()[order], np.arange(1, count + 2))
    depressions: list[Depression] = []
    evidence = np.asarray(_evidence(labels, count, source_depths), dtype="U24")
    for number in range(1, count + 1):
        cells = order[bounds[number - 1] : bounds[number]]
        body = cells[labels.ravel()[cells] == number]
        s = chainage.ravel()[body]
        deepest = int(body[np.argmax(pond.ravel()[body])])
        lower_end = float(s.max())
        near = [
            t
            for t in structures
            if abs(t.offset_m) < spec.structure_offset_m
            and -spec.structure_upstream_m < t.chainage_m - lower_end < spec.structure_downstream_m
        ]
        max_cut = float(cut_depth.ravel()[cells].max())
        max_fill = float(fill_depth.ravel()[cells].max())
        was_cut = max_cut > spec.record_threshold_m
        was_filled = max_fill > spec.record_threshold_m
        depressions.append(
            Depression(
                depression_id=number,
                action="kept"
                if kept.ravel()[deepest]
                else {
                    (True, True): "cut_and_fill",
                    (True, False): "cut",
                    (False, True): "fill",
                    (False, False): "none",
                }[was_cut, was_filled],
                chainage_m=float(chainage.ravel()[deepest]),
                chainage_min_m=float(s.min()),
                chainage_max_m=lower_end,
                offset_m=float(offset.ravel()[deepest]),
                depth_m=float(pond.ravel()[body].max()),
                volume_m3=float(pond.ravel()[body].sum() * area),
                max_cut_m=max_cut,
                cut_length_m=lengths.get(number, 0.0),
                cut_volume_m3=float(cut_depth.ravel()[cells].sum() * area),
                max_fill_m=max_fill,
                fill_volume_m3=float(fill_depth.ravel()[cells].sum() * area),
                limit_exceeded=limits.get(number),
                evidence=evidence[number],
                structure_present=was_cut and bool(near),
                structure_ids=tuple(t.structure_id for t in near) if was_cut else (),
            )
        )

    long_mask, long_cuts = _long_cuts(
        [c for c in cuts if c.long],
        LowCells(raw, before, final, chainage, offset, belt, labels),
        depressions,
        structures,
        spec,
        resolution_m,
    )
    standing: tuple[StandingPond, ...] = ()
    if spec.long_cuts:
        standing = _standing_ponds(
            np.where(domain, level_after - cut_surface, 0.0), chainage, belt, spec, area
        )

    changed = domain & (np.abs(final - raw) > spec.record_threshold_m)
    reason = np.full(raw.shape, "native_floor", dtype="U20")
    reason[floor.substituted] = "source_substitution"
    reason[on_path & (cut_depth > 0.0)] = "breach"
    reason[on_path & graded & (cut_depth > 0.0)] = "gradient"
    raised = ~kept & (final > cut_surface)
    reason[raised] = "gradient"
    reason[raised & (level_after - cut_surface > spec.record_threshold_m)] = "fill"
    source = np.full(raw.shape, "glo30", dtype="U8")
    source[floor.substituted] = "aw3d30"
    structural = np.abs(final - before) > spec.structural_factor * floor.error
    rows, cols = np.nonzero(changed)
    table = np.zeros(rows.size, dtype=ALTERATION_DTYPE)
    columns: dict[str, NDArray[Any]] = {
        "chainage_m": chainage,
        "offset_m": offset,
        "original_m": raw,
        "before_cut_or_fill_m": before,
        "new_m": final,
        "reason": reason,
        "depression_id": owner,
        "evidence": evidence[owner],
        "structural": structural,
        "error_m": floor.error,
        "flm_class": floor.flm,
        "source": source,
    }
    table["row"], table["col"] = rows, cols
    for name, values in columns.items():
        table[name] = values[rows, cols]

    return ConditionedBed(
        spec=spec,
        resolution_m=resolution_m,
        elevation=final,
        surface_before=before,
        domain_mask=domain,
        outflow_mask=outflow & domain,
        side_outlet_mask=side & domain,
        extension_mask=domain & ~corridor,
        unknown_edge_mask=unknown & domain,
        channel_mask=floor.channel & domain,
        kept_mask=kept & domain,
        spill_surface=spill,
        breach_mask=on_path & domain,
        alterations=table,
        depressions=tuple(depressions),
        lowered_reaches=lowered,
        cut_surface=cut_surface,
        long_cut_mask=long_mask,
        long_cuts=long_cuts,
        standing_ponds=standing,
        assumptions=_assumptions(spec, structures, depressions, lowered, long_cuts, standing),
        dropped_cells=dropped,
        unconnected_cells=int((mask & ~corridor & ~reached).sum()),
    )


def _assumptions(
    spec: BedSpec,
    structures: Sequence[Structure],
    depressions: Sequence[Depression],
    lowered: Sequence[LoweredReach],
    long_cuts: Sequence[LongCut],
    standing: Sequence[StandingPond],
) -> tuple[str, ...]:
    """What a run on this bed must say about it."""
    river = {
        "fill-open": "every closed low on the river is filled to its lip with solid ground",
        "glo-breach": (
            "the channel takes the lowest native GLO-30 value and closed lows are cut through, as "
            "if every barrier were an artefact of the elevation model"
        ),
        "multi-source": (
            "as glo-breach, with river cells GLO-30 patched from ASTER or SRTM taken from AW3D30"
        ),
        "lower-of-two": (
            "as glo-breach, with river cells GLO-30 patched from ASTER or SRTM taken from AW3D30 "
            "wherever that is lower"
        ),
        "kept-barriers": (
            "as glo-breach, but closed lows that every elevation source shows stay open basins"
        ),
        "patch-breach": (
            "as glo-breach, and closed lows on the river that its limits leave are cut at any "
            "length and depth through ground GLO-30 patched from ASTER or SRTM, as if every wall "
            "in such ground were false"
        ),
    }.get(spec.bed_id, "a custom treatment of the river")
    out = [
        f"Bed {spec.bed_id}: the model domain reaches past the corridor wherever the ground there "
        f"drains back into it; {river}.",
        "Not in this bed: canopy, the bed under water, change since the elevation data were "
        "acquired (including the 2026 deposits), and any channel narrower than 30 m.",
    ]
    if spec.keep_evidenced:
        out.append(
            "Arrival bias: depressions seen in fewer than all sources are still cut or filled, so "
            "arrivals are too early where one of those is a real barrier, and too late where a "
            "kept basin is an artefact. This bed is not an upper limit on arrival time."
        )
    else:
        out.append(
            "Arrival bias: where a barrier is real, cutting it and filling the basin behind it "
            "both let the flow pass too early. This bed holds nothing back, so its arrivals are "
            "biased early there. Only the kept-barriers bed samples the slow side."
        )
    cut = sorted(
        (d for d in depressions if d.evidence == EVIDENCED and "cut" in d.action),
        key=lambda d: d.chainage_m,
    )
    if cut:
        named = "; ".join(
            f"km {d.chainage_m / 1000.0:.1f} ({d.max_cut_m:.1f} m deep, {d.offset_m:+.0f} m off "
            "the river line)"
            for d in cut
        )
        out.append(
            "Possible real barriers, seen in every elevation source, that this bed cuts through: "
            f"{named}."
        )
    if long_cuts:
        names = {t.structure_id: f"{t.name or 'unnamed'} ({t.structure_id})" for t in structures}
        listed = []
        for x in long_cuts:
            near = "".join(f", near {names[i]}" for i in x.structure_ids)
            listed.append(
                f"km {x.chainage_m / 1000.0:.1f} to {x.to_chainage_m / 1000.0:.1f} "
                f"({x.length_m:.0f} m long, {x.max_cut_m:.1f} m deep, {x.evidence}{near})"
            )
        out.append(
            "Cuts from lows that the limits of glo-breach had left, through ground that is "
            "doubtful and not shown to be false. A real barrier there is gone from this bed, and "
            "the river may run too low, at the level of a pit that is itself too deep: "
            f"{'; '.join(listed)}."
        )
    if standing:
        listed = [
            f"km {x.from_m / 1000.0:.1f} to {x.to_m / 1000.0:.1f} ({x.max_fill_m:.1f} m)"
            for x in standing
        ]
        out.append(f"Ponds at the river that stay filled in this bed: {'; '.join(listed)}.")
    if lowered:
        names = {t.structure_id: f"{t.name or 'unnamed'} ({t.structure_id})" for t in structures}
        listed = []
        for r in lowered:
            near = "".join(f", near {names[i]}" for i in r.structure_ids)
            listed.append(
                f"km {r.from_m / 1000.0:.1f} to {r.to_m / 1000.0:.1f} ({r.max_lowering_m:.1f} m "
                f"at km {r.deepest_at_m / 1000.0:.1f}, {r.evidence}{near})"
            )
        out.append(
            "River ground lowered by more than the error because AW3D30 is lower there. A real "
            "barrier that AW3D30 does not show is gone from this bed there, and so is a "
            f"deposit that formed between the dates of the two sources: {'; '.join(listed)}."
        )
    if spec.never_raise:
        deep = sorted(
            (d for d in depressions if d.max_cut_m > spec.structural_error_m),
            key=lambda d: d.chainage_m,
        )
        if deep:
            named = "; ".join(f"km {d.chainage_m / 1000.0:.1f} ({d.max_cut_m:.1f} m)" for d in deep)
            out.append(
                f"Cuts that go more than the error below the lower of the two sources: {named}."
            )
    if structures:
        named = "; ".join(f"{t.name or 'unnamed'} ({t.structure_id})" for t in structures)
        out.append(
            "Mapped river structures whose crest and pond levels are unknown and which this bed "
            f"does not contain: {named}."
        )
    flagged = {i for d in depressions if d.structure_present for i in d.structure_ids}
    if flagged:
        named = "; ".join(
            f"{t.name or 'unnamed'} ({t.structure_id})"
            for t in structures
            if t.structure_id in flagged
        )
        out.append(f"The bed was cut within reach of these mapped structures: {named}.")
    return tuple(out)
