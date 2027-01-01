"""A made-up valley with everything that a conditioned river bed brings, at 60 m and at 30 m.

SYNTHETIC. It is no place, and nothing measured here says anything about Langtang. It has

* a wall across the river that is longer than the cut limits, in ground marked as an ASTER patch;
* a side valley that leaves the corridor and never comes back, so the bed opens side outlets;
* a gully that leaves the corridor and returns further down, so the bed adds ground.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from tests.unit.models.test_runout_bed import Valley, corridor, native_like, valley

from serac.models.runout import bed
from serac.models.runout.terrain import CorridorTerrain

LENGTH_M = 9600.0
HALF_WIDTH_M = 900.0


def made_up_valley(resolution_m: float) -> Valley:
    rows, cols = round(LENGTH_M / resolution_m), round(3660.0 / resolution_m) | 1
    v = valley(rows=rows, cols=cols, res=resolution_m, slope=0.03, side=0.3)
    s, n = v.chainage, v.offset
    natural = v.raw.copy()
    # the side valley: over a ridge at 600 m it falls away from the river for good
    away = (n > 600.0) & (s > 7800.0) & (s < 8460.0)
    v.raw[away] = (natural - 0.6 * (n - 600.0))[away]
    # the gully: out at 2.4 km on the other side, down beside the corridor, back at 3.6 km
    left = -n
    out = (np.abs(s - 2430.0) <= resolution_m / 2 + 30.0) & (left > 600.0) & (left <= 1140.0)
    down = (s > 2370.0) & (s < 3660.0) & (left > 1020.0) & (left <= 1140.0)
    back = (np.abs(s - 3630.0) <= resolution_m / 2 + 30.0) & (left > 0.0) & (left <= 1140.0)
    ridge = 3000.0 - 0.03 * 2430.0 + 0.3 * 600.0
    v.raw[out] = (ridge - 1.0 - 0.05 * (left - 600.0))[out]
    v.raw[down] = (ridge - 30.0 - 0.02 * (s - 2370.0))[down]
    v.raw[back] = np.minimum(natural, 3000.0 - 0.03 * 3630.0 + 0.08 * left)[back]
    # the false wall, 1.5 km long and 40 m high, over the river and its banks
    wall = (s > 5100.0) & (s < 6600.0) & (np.abs(n) < 300.0)
    v.raw[wall] = np.maximum(v.raw, 3000.0 - 0.03 * 5100.0 + 40.0)[wall]
    v.mask = np.abs(n) <= HALF_WIDTH_M
    v.outflow &= v.mask & (np.abs(n) <= 300.0)
    native = native_like(v.raw, resolution_m)
    assert native.flm is not None and native.aw3d is not None
    native.flm[wall] = bed.FLM_ASTER
    native.aw3d[wall] = natural[wall]  # the optical source does not show the wall
    v.native = native
    return v


def made_up_terrain(bed_id: str, resolution_m: float) -> CorridorTerrain:
    """The valley under one of the two candidates, as `build_terrain` hands it to a run."""
    v = made_up_valley(resolution_m)
    terrain = corridor(v, v.condition(bed_id))
    return replace(
        terrain,
        erodible_depth=np.where(terrain.domain_mask, 1.0, 0.0).astype(np.float32),
    )
