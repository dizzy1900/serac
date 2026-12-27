"""Valley geometry read off the 2-D terrain: bank relief across the river, and lake storage.

A thalweg profile alone cannot say how deep a channel is. On a descending river, any comparison
of the bed with the bed upstream measures the river's own drop. So both quantities here come from
the terrain on either side of the river:

* **bank relief** is measured on cross-sections perpendicular to the centreline: the height of
  the *lower* of the two banks above the lowest point of the section. A slope with no channel has
  one bank below the river, so its relief is zero whatever its gradient;
* **lake volume** is the water held behind a dam when the actual bed upstream is filled level to
  the crest, cell by cell. No width, slope or shape is assumed.

What the numbers depend on
--------------------------
This is a V-shaped mountain valley, so relief keeps growing with the distance searched for a
bank. `BANK_HALF_WIDTH_M` is a stated choice, not a property of the river, and
`BANK_SENSITIVITY_M` exists so that a report shows how much the choice matters. For the same
reason a deposit deeper than the near bank does not simply spill round it: the valley side goes
on rising. `VALLEY_HALF_WIDTH_M` is where the height at which it would spill is measured.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.corridor import CorridorFrame
from serac.models.runout.terrain import CorridorTerrain

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

BANK_HALF_WIDTH_M = 150.0
"""How far from the river, on each side, a bank is looked for. Five 30 m cells. Stated."""

BANK_SENSITIVITY_M: tuple[float, ...] = (150.0, 300.0, 600.0)
"""Half-widths a report evaluates side by side, because the answer depends on the choice."""

VALLEY_HALF_WIDTH_M = 600.0
"""How far out the valley's own depth is measured, which caps how high a dam can stand."""

CHANNEL_SEARCH_M = 150.0
"""The mapped centreline and the DEM's own valley floor disagree by up to a few cells, so the
river is taken as the lowest point within this distance of the centreline."""

REACH_HALF_M = 125.0
"""Relief is the median over a 250 m reach, the length of one corridor bin."""

_NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))


@dataclass(frozen=True)
class LakeFill:
    """The water behind a dam, filled level to one crest elevation."""

    volume_m3: float
    backwater_m: float
    """How far upstream of the dam the lake reaches, along the corridor."""
    truncated: bool
    """The lake reaches the edge of the modelled corridor, so `volume_m3` is a lower bound."""


@dataclass(frozen=True)
class LakeBasin:
    """The terrain upstream of one dam site, ready to be filled."""

    elevation_m: F64
    domain_mask: BOOL
    chainage_m: F64
    cell_area_m2: float
    seed: tuple[int, int]
    """The river cell immediately upstream of the dam."""
    dam_chainage_m: float
    river_mask: BOOL | None = None
    """The cells whose chainage says how far up the river the lake reaches. None: all of them."""
    side_outlet_mask: BOOL | None = None
    """Cells where water leaves the corridor sideways. None: there are none."""

    def fill(self, crest_elevation_m: float) -> LakeFill:
        """Flood every upstream cell that lies below the crest and connects to the dam.

        An unknown crest is refused: no cell lies below NaN, so it would read as an empty lake.
        So is a lake that would stand over a side outlet. It would drain there, so the volume up to
        the crest is too high, and how high the water does stand is not worked out.
        """
        if not math.isfinite(crest_elevation_m):
            raise ValueError(f"the crest elevation must be finite, got {crest_elevation_m}")
        height, width = self.elevation_m.shape
        if not self.elevation_m[self.seed] < crest_elevation_m:
            return LakeFill(volume_m3=0.0, backwater_m=0.0, truncated=False)
        seen = {self.seed}
        stack = [self.seed]
        depth_sum = 0.0
        furthest = self.dam_chainage_m
        truncated = False
        while stack:
            r, c = stack.pop()
            if self.side_outlet_mask is not None and self.side_outlet_mask[r, c]:
                raise ValueError(
                    f"a lake filled to {crest_elevation_m:.1f} m behind the dam at chainage "
                    f"{self.dam_chainage_m:.0f} m stands over a side outlet at row {r}, column "
                    f"{c}, where it would drain: its volume is not known (known gap 104)"
                )
            depth_sum += crest_elevation_m - float(self.elevation_m[r, c])
            if self.river_mask is None or self.river_mask[r, c]:
                furthest = min(furthest, float(self.chainage_m[r, c]))
            for dr, dc in _NEIGHBOURS:
                cell = (r + dr, c + dc)
                if cell in seen:
                    continue
                if not (0 <= cell[0] < height and 0 <= cell[1] < width):
                    truncated = True
                    continue
                if self.chainage_m[cell] > self.dam_chainage_m:
                    continue
                if not self.domain_mask[cell]:
                    # beyond the modelled corridor: a lake only if the ground there is known
                    # to be above the crest does it stop here
                    if not self.elevation_m[cell] >= crest_elevation_m:
                        truncated = True
                    continue
                if self.elevation_m[cell] < crest_elevation_m:
                    seen.add(cell)
                    stack.append(cell)
        return LakeFill(
            volume_m3=depth_sum * self.cell_area_m2,
            backwater_m=self.dam_chainage_m - furthest,
            truncated=truncated,
        )


def _bilinear(z: F64, row: F64, col: F64) -> F64:
    """Bilinear sample of `z` at fractional cell-centre indices; NaN outside the grid."""
    height, width = z.shape
    inside = (row >= 0) & (row <= height - 1) & (col >= 0) & (col <= width - 1)
    r0 = np.clip(np.floor(row), 0, max(height - 2, 0)).astype(np.int64)
    c0 = np.clip(np.floor(col), 0, max(width - 2, 0)).astype(np.int64)
    fr = row - r0
    fc = col - c0
    r1 = np.minimum(r0 + 1, height - 1)
    c1 = np.minimum(c0 + 1, width - 1)
    top = z[r0, c0] * (1.0 - fc) + z[r0, c1] * fc
    bottom = z[r1, c0] * (1.0 - fc) + z[r1, c1] * fc
    out: F64 = np.where(inside, top * (1.0 - fr) + bottom * fr, np.nan)
    return out


@dataclass(frozen=True)
class ValleyGeometry:
    """Cross-sections of the corridor at every centreline sample."""

    terrain: CorridorTerrain
    section_chainage_m: F64
    section_offsets_m: F64
    sections_m: F64
    """Elevation, `(section, offset)`; NaN where the terrain has no value."""

    def _relief(self, section: int, half_width_m: float) -> float:
        """Height of the lower bank above the river on one section; NaN where a side is missing."""
        z = self.sections_m[section]
        n = self.section_offsets_m
        candidates = np.where((np.abs(n) <= CHANNEL_SEARCH_M) & np.isfinite(z), z, np.inf)
        river = int(np.argmin(candidates))
        if not math.isfinite(candidates[river]):
            return math.nan
        offset = n - n[river]
        left = z[(offset >= 0.0) & (offset <= half_width_m)]
        right = z[(offset <= 0.0) & (offset >= -half_width_m)]
        # a NaN on either side propagates: that bank was not measured
        return float(np.minimum(left.max(), right.max()) - z[river])

    def bank_relief_at(self, chainage_m: F64, half_width_m: float = BANK_HALF_WIDTH_M) -> F64:
        """Bank relief at each chainage: the median of the sections within `REACH_HALF_M` of it."""
        out = np.full(len(chainage_m), np.nan)
        for i, s in enumerate(chainage_m):
            near = np.flatnonzero(np.abs(self.section_chainage_m - s) <= REACH_HALF_M)
            here = np.asarray([self._relief(int(k), half_width_m) for k in near])
            here = here[np.isfinite(here)]
            if here.size:
                out[i] = float(np.median(here))
        return out

    def basin_at(self, chainage_m: float) -> LakeBasin | None:
        """The basin upstream of a dam at `chainage_m`; None where no river cell is found."""
        s = np.asarray(self.terrain.chainage_m, dtype=np.float64)
        n = np.asarray(self.terrain.offset_m, dtype=np.float64)
        z = np.asarray(self.terrain.elevation, dtype=np.float64)
        reach = 2.0 * self.terrain.grid.resolution_m
        at_dam = (
            self.terrain.river_mask
            & (s <= chainage_m)
            & (s > chainage_m - reach)
            & (np.abs(n) <= CHANNEL_SEARCH_M)
        )
        if not at_dam.any():
            return None
        row, col = np.unravel_index(int(np.where(at_dam, z, np.inf).argmin()), z.shape)
        return LakeBasin(
            elevation_m=z,
            domain_mask=self.terrain.domain_mask,
            chainage_m=s,
            cell_area_m2=self.terrain.cell_area_m2,
            seed=(int(row), int(col)),
            dam_chainage_m=chainage_m,
            river_mask=self.terrain.river_mask,
            side_outlet_mask=self.terrain.side_outlet_mask,
        )


def measure_valley(terrain: CorridorTerrain, frame: CorridorFrame) -> ValleyGeometry:
    """Sample cross-sections of `terrain` perpendicular to the centreline of `frame`."""
    res = terrain.grid.resolution_m
    step = res / 2.0
    count = math.ceil((max(BANK_SENSITIVITY_M) + CHANNEL_SEARCH_M) / step)
    offsets = step * np.arange(-count, count + 1, dtype=np.float64)
    x = frame.points[:, :1] + offsets * frame.normal[:, :1]
    y = frame.points[:, 1:] + offsets * frame.normal[:, 1:]
    row = (terrain.grid.y_max - y) / res - 0.5
    col = (x - terrain.grid.x_min) / res - 0.5
    return ValleyGeometry(
        terrain=terrain,
        section_chainage_m=frame.chainage,
        section_offsets_m=offsets,
        sections_m=_bilinear(np.asarray(terrain.elevation, dtype=np.float64), row, col),
    )
