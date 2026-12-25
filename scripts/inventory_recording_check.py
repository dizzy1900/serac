"""Does the inventory test read "large failures get recorded" as "relief predicts failure"?

SYNTHETIC terrain only: no real slope, event or factor value is read. The numbers quoted in
`reports/inventory/PREREGISTRATION.md` under "The size limit" come from this script.

The Alaska inventory records an event only if source plus deposit cover 0.1 km2. A failure with
more height below it runs further and is recorded more often, so relief can look predictive when
failure has nothing to do with it. For each made-up terrain this prints A, the mean share of
comparison ground ranked below the event's face, computed exactly (no events are sampled):

* against plain area, and against area weighted by the chance that a failure there is recorded;
* for failure rates that are equal everywhere, follow slope alone, or follow relief.

Faces are touching slope units of one aspect octant; streams are not modelled.
Run: `python scripts/inventory_recording_check.py` (about half a minute on one core).
"""

from __future__ import annotations

import sys
from statistics import NormalDist

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage
from scipy.stats import norm

from serac.domain.geo import GridSpec
from serac.models.watch.raster import GriddedDem
from serac.models.watch.slope_units import delineate

Array = NDArray[np.float64]

SIZE = 360
RES_M = 30.0
TERRAINS = 10
SEEDS_PER_TERRAIN = 8000
MAX_PATH_STEPS = 200
FRICTION_MEDIANS = (0.25, 0.40, 0.55)
FRICTION_LOG_SD = 0.35
WIDTH_MEDIANS_M = (150.0, 250.0, 400.0)
WIDTH_LOG_SD = 0.5
LIMIT_M2 = 1e5
SLOPE_BAND_DEG = 2.5
CENTRAL = (0.40, 250.0)


def make_dem(rng: np.random.Generator) -> Array:
    """Band-limited random surface with a median slope of 30 degrees."""
    k = np.hypot(np.fft.fftfreq(SIZE)[:, None], np.fft.rfftfreq(SIZE)[None])
    k[0, 0] = 1.0
    keep = (k < 0.12) & (k > 1 / 250)
    z = np.fft.irfft2(
        np.fft.rfft2(rng.standard_normal((SIZE, SIZE))) * k**-2.0 * keep, s=(SIZE, SIZE)
    )
    gy, gx = np.gradient(z, RES_M)
    return np.asarray(z * np.tan(np.radians(30)) / np.median(np.hypot(gx, gy)) + 4000.0)


def faces_of(labels: NDArray[np.int32], aspect_deg: Array) -> tuple[NDArray[np.int64], int]:
    ids = np.arange(1, labels.max() + 1)
    rad = np.radians(aspect_deg)
    mean = np.arctan2(
        ndimage.mean(np.sin(rad), labels, ids), ndimage.mean(np.cos(rad), labels, ids)
    )
    octant = np.floor((np.degrees(mean) + 22.5) % 360 / 45)
    cell_octant = np.r_[-1, octant].astype(int)[labels]
    faces = np.zeros(labels.shape, dtype=np.int64)
    count = 0
    for value in range(8):
        comp, n = ndimage.label((cell_octant == value) & (labels > 0), np.ones((3, 3)))
        faces = np.where(comp > 0, comp + count, faces)
        count += n
    return faces, count


def drop_profiles(z: Array, cells: NDArray[np.int64]) -> Array:
    """Height lost after each step down the steepest slope; constant once a pit is reached."""
    gy, gx = np.gradient(z, RES_M)
    pos = cells.astype(float)
    alive = np.ones(len(cells), dtype=bool)
    top = z[cells[:, 0], cells[:, 1]]
    drop = np.full((len(cells), MAX_PATH_STEPS + 1), -np.inf)
    drop[:, 0] = 0.0
    for step in range(1, MAX_PATH_STEPS + 1):
        i, j = np.clip(pos.round().astype(int), 0, SIZE - 1).T
        grad = np.stack([gy[i, j], gx[i, j]], axis=1)
        new = pos - grad / (np.hypot(*grad.T)[:, None] + 1e-9)
        i2, j2 = np.clip(new.round().astype(int), 0, SIZE - 1).T
        alive &= z[i2, j2] <= z[i, j]
        pos = np.where(alive[:, None], new, pos)
        drop[alive, step] = (top - z[i2, j2])[alive]
    return drop


def recorded_chance(drop: Array, friction: float, width_m: float, limit_m2: float) -> Array:
    """Chance that length x width reaches the limit, over spreads of friction and width."""
    length = np.arange(drop.shape[1]) * RES_M
    chance = np.zeros(len(drop))
    quantiles = (np.arange(9) + 0.5) / 9
    for q in quantiles:
        f = friction * np.exp(FRICTION_LOG_SD * NormalDist().inv_cdf(float(q)))
        reach = np.where(drop >= f * length, length, 0.0).max(axis=1)
        with np.errstate(divide="ignore"):
            chance += norm.cdf(np.log(reach * width_m / limit_m2) / WIDTH_LOG_SD)
    return np.asarray(chance / len(quantiles))


def share_below(order: Array, weight: Array) -> Array:
    rank = np.argsort(order, kind="stable")
    cum = np.cumsum(weight[rank]) - weight[rank] / 2
    out = np.empty(len(order))
    out[rank] = cum / weight.sum()
    return out


def share_below_in_band(order: Array, weight: Array, slope: Array) -> Array:
    """As `share_below`, against faces whose mean slope is within the band only."""
    out = np.empty(len(order))
    for f in range(len(order)):
        near = np.abs(slope - slope[f]) <= SLOPE_BAND_DEG
        if weight[near].sum() == 0:  # no sampled cell on any such face, so no event either
            out[f] = 0.5
            continue
        below = weight[near & (order < order[f])].sum() + weight[f] / 2
        out[f] = below / weight[near].sum()
    return out


def one_terrain(seed: int) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    z = make_dem(rng)
    grid = GridSpec(
        aoi_id="synthetic",
        epsg=32645,
        resolution_m=RES_M,
        x_min=0,
        y_min=3_000_000,
        x_max=SIZE * RES_M,
        y_max=3_000_000 + SIZE * RES_M,
        width=SIZE,
        height=SIZE,
    )
    delin = delineate(GriddedDem(grid, z, "synthetic", "0" * 64, "none"))
    faces, n = faces_of(delin.labels, delin.aspect_deg)
    ids = np.arange(1, n + 1)
    yy, xx = np.mgrid[-33:34, -33:34]
    lowest = ndimage.minimum_filter(z, footprint=np.hypot(yy, xx) * RES_M <= 1000, mode="nearest")
    top = np.array(ndimage.maximum_position(z, faces, ids))
    highest = z[top[:, 0], top[:, 1]]
    relief = highest - lowest[top[:, 0], top[:, 1]]
    relief_any = highest - ndimage.minimum(lowest, faces, ids)
    slope = np.asarray(ndimage.mean(delin.slope_deg, faces, ids))
    area = np.bincount(faces.ravel(), minlength=n + 1)[1:].astype(float)

    steep = np.argwhere(faces > 0)
    inside = ((steep > 40) & (steep < SIZE - 41)).all(axis=1)
    cells = steep[inside]
    cells = cells[rng.choice(len(cells), min(SEEDS_PER_TERRAIN, len(cells)), replace=False)]
    face = faces[cells[:, 0], cells[:, 1]] - 1
    drop = drop_profiles(z, cells)
    chance = {
        (f, w): recorded_chance(drop, f, w, LIMIT_M2)
        for f in FRICTION_MEDIANS
        for w in WIDTH_MEDIANS_M
    }

    def ground(p: Array) -> Array:
        """Comparison ground per face: sampled cells, each counted by its recorded chance."""
        return np.bincount(face, weights=p, minlength=n)

    def score(rate: Array, truth: Array, per_face: Array) -> float:
        w = rate * truth
        return float((w * per_face[face]).sum() / w.sum())

    even = np.ones(len(cells))
    local = delin.slope_deg[cells[:, 0], cells[:, 1]]
    by_slope = np.exp((local - 30.0) / 8.0)
    z_relief = (relief - np.average(relief, weights=area)) / relief.std()
    by_relief = np.exp(0.6 * z_relief[face])
    true = chance[CENTRAL]
    plain = share_below(relief, ground(even))
    out = {
        "log-area correlation, lowest ground near any cell": float(
            np.corrcoef(relief_any, np.log(area))[0, 1]
        ),
        "log-area correlation, lowest ground near the top": float(
            np.corrcoef(relief, np.log(area))[0, 1]
        ),
        "equal rate, all recorded, plain area": score(even, even, plain),
        "equal rate, 0.1 km2 limit, plain area": score(even, true, plain),
        "equal rate, 0.3 km2 limit, plain area": score(
            even, recorded_chance(drop, *CENTRAL, 3e5), plain
        ),
    }
    nulls = [score(even, p, plain) for p in chance.values()]
    out["equal rate, plain area, lowest of nine settings"] = min(nulls)
    out["equal rate, plain area, highest of nine settings"] = max(nulls)
    for name, rate in (("equal", even), ("slope-only", by_slope), ("relief", by_relief)):
        weighted = [score(rate, true, share_below(relief, ground(p))) for p in chance.values()]
        out[f"{name} rate, weighted ground, right setting"] = score(
            rate, true, share_below(relief, ground(true))
        )
        out[f"{name} rate, weighted ground, lowest of nine settings"] = min(weighted)
        out[f"{name} rate, weighted ground, highest of nine settings"] = max(weighted)
        out[f"{name} rate, weighted ground, order by slope instead"] = score(
            rate, true, share_below(slope, ground(true))
        )
        out[f"{name} rate, weighted ground, same-slope faces only"] = score(
            rate, true, share_below_in_band(relief, ground(true), slope)
        )
    return out


def main() -> None:
    rows = [one_terrain(seed) for seed in range(TERRAINS)]
    for key in rows[0]:
        v = np.array([r[key] for r in rows])
        sys.stdout.write(f"{key:62s} {v.mean():.2f}  ({v.min():.2f} to {v.max():.2f})\n")


if __name__ == "__main__":
    main()
