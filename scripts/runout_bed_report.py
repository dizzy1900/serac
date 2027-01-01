"""Measure the conditioned river beds against `reports/runout_bed/DESIGN.md` and its amendments.

Run in stages, each about a minute, with intermediates in a scratch directory (`--work`):

    layers RES        load the elevation sources at 30 m under the RES grid, and flood each
                      (`--window corridor` for the diagnosis, the AOI grid otherwise)
    diagnose          regenerate the diagnosis of DESIGN.md sections 2.1 to 2.3 (rule R0)
    limits BED RES    what the ponds left by the cut limits would have needed
    bed BED RES       build one bed with `build_terrain` and measure rules R1 to R4, R7h, R9, R10
    release RES       where v0.2.0 members put their release (rule R5b, R5c, section 2.2)
    short BED         two short solver runs for stability and mass balance only
    compile           judge every rule and write results.json and the altered-cell tables

No stage reports an arrival time or a reach, and none compares a run with an observation.

Readings of the rules, fixed before any corridor bed was built
--------------------------------------------------------------
- Rules are judged at 60 m, the grid their "today" values refer to. 30 m values are reported too.
- R1a, R1b: "the unmasked flood" is the design's own: raw 60 m ground, eight neighbours. The beds
  are filled across faces only, which needs more fill, so a face-only flood is reported beside it.
- R2c: a depression is "cut by more than 14 m" when the cut below the surface left by the
  native-floor step exceeds 14 m.
- R3b, R3c: the native floor and the water surface are the lowest native values under a cell.
- R4 uses the design's trace: steepest descent over eight neighbours from the lowest cell between
  2 and 3 km. The flat threshold is 2 mm.
- R4c: "drops more than 5 m further than the native floor does" compares with the native floor's
  drop, or with zero where the native floor rises.
- R4d: the monotone native floor is the least-squares non-increasing fit to the 60 m chainage
  bins of the native 30 m floor.
- R6c: "cut volume" is what breaching removed, not what the native-floor step removed.
- Today's bed is measured on the corridor window it has always had. The conditioned beds are built
  on the whole AOI grid (Amendment A1). Elevation models are warped again for it, so raw values
  differ slightly between the two.
- Fill and drainage of `kept-barriers` leave its kept basins out; its thalweg is traced on the
  surface with those basins full.
- R9a is checked by walking down from every lower neighbour outside the domain, not by asking the
  code that built the domain.
- R11: the local floor is the lowest belt cell per 60 m of chainage; only corridor cells count.
- Bed B (`multi-source`) rests on AW3D30, whose licence was accepted after this was built. Only its
  pass/fail outcomes and aggregate measures are written to the repository: no cell and no profile.
  Of bed L (`lower-of-two`) only the outcomes are written (Amendment 2, B7).
- L is judged by every rule that applies to B, and by R13. R13c: "below the lower of the two
  sources" is counted from the surface step 2 leaves. R13b takes both quantities of launch
  condition L11 from `scripts/runout_bed_l11.py measure`, which must have run in the same `--work`.
- P (`patch-breach`) is judged by every rule that applies to A, and by R14. R14a and R14b compare it
  with the `glo-breach` of the same grid, so that one must be built first. The stability runs of
  `short` were not made on P: the owner allowed no run on the corridor. The runs of the older beds
  are taken from the committed `results.json` where `--work` does not hold them.
- Known gap 104 d: a corner link is "shut by a side outlet" when it is open with the downstream
  outlets only and shut with both.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import pickle
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import numpy as np

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.models.runout import bed as bedlib
from serac.models.runout import bed_layers
from serac.models.runout import terrain as corridor_bed
from serac.models.runout.corridor import CorridorFrame, load_frame
from serac.models.runout.params import SOLVER_VERSION, SolverSettings, VoellmyParameters
from serac.models.runout.release import emplace_release
from serac.models.runout.solver import draining_corners
from serac.pipelines.grid import grid_path, load_grid

AOI = corridor_bed.DEFAULT_AOI
BED_IDS = (
    "fill-open",
    "glo-breach",
    "multi-source",
    "kept-barriers",
    "lower-of-two",
    "patch-breach",
)
OPTICAL = ("multi-source", "lower-of-two")
"""Beds that hold AW3D30 heights. No cell, profile or per-depression record of them is committed."""
WITHHELD = "lower-of-two"
"""And of this one no number at all: only whether a rule is met."""
LONG = "patch-breach"
"""The bed with long cuts (Amendment 4). It holds no AW3D30 height, so all of it is committed."""
NO_SHORT_RUN = (LONG,)
"""No solver run was allowed on it (Q3, 31 December 2026)."""
CUTTING = ("glo-breach", *OPTICAL, LONG)
LOWERING = (*CUTTING, "kept-barriers")
COMMITTED = ("fill-open", "glo-breach", "kept-barriers", LONG)
FLAT_SLOPE = 5.0e-4
REACHES = ((0, 6), (6, 20), (20, 45), (45, 60), (60, 101))
NB8 = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
FLAT_M = 0.002

BASE = "5b564fc"
"""R8b: the last commit of `main` that is merged here. Work merged from `main` changes
`reports/runout/` (new solver versions); the river beds may not. A change of `bed.py` alone breaks
the rule by its letter: `arrival_effects_v0.7.0.json` names the hash of that file and has to be
measured again."""
TODAY_SHA256 = {
    60.0: "df7f9293",
    30.0: "933d579e",
}
"""Leading digits of the elevation hashes in DESIGN.md R8a; the full digests go in results.json."""


def say(*parts: Any) -> None:
    sys.stdout.write(" ".join(str(p) for p in parts) + "\n")


# --- set-up ---------------------------------------------------------------------------------------


def grid_and_frame(
    repo: Path, res: float, *, corridor_window: bool = True
) -> tuple[Any, CorridorFrame, list[dict[str, Any]]]:
    aoi_dir = repo / "data" / "aoi" / AOI
    base = load_grid(grid_path(repo / "data", AOI))
    grid = corridor_bed.coarsen_grid(base, round(res / base.resolution_m))
    geoms = corridor_bed.read_corridor_polygons(aoi_dir)
    if corridor_window:
        grid = corridor_bed.crop_grid_to_mask(grid, corridor_bed.rasterise_mask(grid, geoms))
    return grid, load_frame(aoi_dir, grid.epsg), geoms


def terrain_on(
    args: argparse.Namespace, res: float, bed: bedlib.BedInputs | None
) -> corridor_bed.CorridorTerrain:
    grid, frame, geoms = grid_and_frame(args.repo, res, corridor_window=bed is None)
    dem, digest = corridor_bed.find_corridor_dem(args.repo, path=args.dem)
    return corridor_bed.build_terrain(
        dem_path=dem,
        dem_sha256=digest,
        grid=grid,
        corridor_geoms_4326=geoms,
        frame=frame,
        bed=bed,
    )


def stage_layers(args: argparse.Namespace) -> None:
    narrow = args.window == "corridor"
    grid, frame, geoms = grid_and_frame(args.repo, args.res, corridor_window=narrow)
    dem, _ = corridor_bed.find_corridor_dem(args.repo, path=args.dem)
    layers, extra = bed_layers.load_native_layers(args.repo, grid, dem, aoi_id=AOI)
    fine = bed_layers.native_grid(grid)
    xs = fine.x_min + fine.resolution_m * (np.arange(fine.width) + 0.5)
    ys = fine.y_max - fine.resolution_m * (np.arange(fine.height) + 0.5)
    mask = corridor_bed.rasterise_mask(fine, geoms)
    xx, yy = np.meshgrid(xs, ys)
    s = np.full(mask.shape, np.nan)
    n = np.full(mask.shape, np.nan)
    s[mask], n[mask] = frame.inverse(xx[mask], yy[mask])
    ponds = {
        "glo": bed_layers.unmasked_pond_depth(extra["glo_nearest"]),
        "srtm": bed_layers.unmasked_pond_depth(extra["srtm"]),
        "aw3d": bed_layers.unmasked_pond_depth(extra["aw3d_nearest"]),
    }
    arrays = {
        "glo": layers.glo,
        "flm": layers.flm,
        "hem": layers.hem,
        "aw3d": layers.aw3d,
        **extra,
        "mask": mask,
        "s": s,
        "n": n,
        **{f"pond_{k}": v for k, v in ponds.items()},
    }
    np.savez_compressed(
        layer_file(args, args.res, narrow),
        **{
            k: v.astype(np.float32) if v.dtype == np.float64 and k not in ("s", "n") else v
            for k, v in arrays.items()
        },
    )
    say("layers", args.res, mask.sum())


def layer_file(args: argparse.Namespace, res: float, corridor_window: bool) -> Path:
    path: Path = args.work / f"layers_{'corridor_' if corridor_window else ''}{int(res)}.npz"
    return path


def cached_layers(
    args: argparse.Namespace, res: float, *, corridor_window: bool = False
) -> tuple[bedlib.NativeLayers, Any]:
    z = np.load(layer_file(args, res, corridor_window))
    layers = bedlib.NativeLayers(
        resolution_m=30.0,
        glo=z["glo"].astype(np.float64),
        flm=z["flm"],
        hem=z["hem"].astype(np.float64),
        aw3d=z["aw3d"].astype(np.float64),
        pond_depth={k: z[f"pond_{k}"].astype(np.float64) for k in ("glo", "srtm", "aw3d")},
    )
    return layers, z


# --- shared measures ------------------------------------------------------------------------------


def trace(z: np.ndarray, mask: np.ndarray, out: np.ndarray, ch: np.ndarray) -> np.ndarray:
    """The thalweg: steepest descent from the lowest cell between 2 and 3 km."""
    start = np.where(mask & (ch > 2000) & (ch < 3000), z, np.inf)
    r, c = np.unravel_index(int(np.argmin(start)), z.shape)
    path = [(int(r), int(c))]
    while not out[r, c]:
        best: tuple[float, int, int] | None = None
        for dr, dc in NB8:
            i, j = r + dr, c + dc
            if 0 <= i < z.shape[0] and 0 <= j < z.shape[1] and mask[i, j]:
                slope = (z[r, c] - z[i, j]) / math.hypot(dr, dc)
                if slope > 0 and (best is None or slope > best[0]):
                    best = (slope, i, j)
        if best is None:
            break
        r, c = best[1], best[2]
        path.append((int(r), int(c)))
    return np.asarray(path)


def step_statistics(p: np.ndarray, z: np.ndarray, res: float) -> dict[str, Any]:
    along = z[p[:, 0], p[:, 1]]
    drop = -np.diff(along)
    slope = drop / (np.hypot(*np.diff(p, axis=0).T) * res)
    return {
        "steps": int(drop.size),
        "flat": int((drop <= FLAT_M).sum()),
        "under_5_in_10000": int((slope < FLAT_SLOPE).sum()),
        "over_5m": int((drop > 5).sum()),
        "over_10m": int((drop > 10).sum()),
        "over_20m": int((drop > 20).sum()),
        "over_5m_after_flat": int(((drop[1:] > 5) & (drop[:-1] <= FLAT_M)).sum()),
        "rises": int((drop < 0).sum()),
        "total_drop_m": float(along[0] - along[-1]),
    }


def belt_floor(z: np.ndarray, s: np.ndarray, belt: np.ndarray, bins: int) -> np.ndarray:
    """Lowest belt value in each 60 m of chainage."""
    out = np.full(bins, np.inf)
    index = np.clip((s[belt] / 60.0).astype(int), 0, bins - 1)
    np.minimum.at(out, index, z[belt])
    return out


def monotone(y: np.ndarray) -> np.ndarray:
    """Least-squares non-increasing fit (pool adjacent violators)."""
    blocks: list[list[float]] = []
    for value in y.tolist():
        blocks.append([value, 1.0])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            b, a = blocks.pop(), blocks.pop()
            weight = a[1] + b[1]
            blocks.append([(a[0] * a[1] + b[0] * b[1]) / weight, weight])
    return np.concatenate([np.full(int(w), v) for v, w in blocks])


def obstacles(y: np.ndarray, threshold: float = 15.0) -> int:
    """Places where the floor stands more than `threshold` above a point upstream of it."""
    above = y - np.minimum.accumulate(y)
    count, i = 0, 0
    while i < above.size:
        if above[i] > threshold:
            count += 1
            while i < above.size and above[i] > 1.0:
                i += 1
        else:
            i += 1
    return count


def slope_index(p: np.ndarray, z: np.ndarray, res: float) -> float:
    """Sum of ds / sqrt(S) over 500 m stretches: how slow the profile is. Not an arrival time."""
    hop = np.hypot(*np.diff(p, axis=0).T) * res
    n = round(500.0 / res)
    length = np.add.reduceat(hop, np.arange(0, hop.size, n))
    drop = np.maximum(-np.diff(z[p[:, 0], p[:, 1]][::n]), 0.0)
    length = length[: drop.size]
    return float((length / np.sqrt(np.maximum(drop / length, 1.0e-4))).sum())


def edge_seeds(valid: np.ndarray) -> np.ndarray:
    """Valid cells at the limit of the data."""
    from scipy import ndimage

    interior = ndimage.binary_erosion(np.pad(valid, 1), np.ones((3, 3)))[1:-1, 1:-1]
    return valid & ~interior


def cross_section(
    z: np.ndarray, corridor: np.ndarray, ch: np.ndarray, off: np.ndarray, res: float, depth: float
) -> np.ndarray:
    """Mean area (m2) below the local floor plus `depth`, per 500 m of chainage from 2 to 98 km."""
    floor = belt_floor(z, ch, corridor & (np.abs(off) < 90.0), 1800)
    near = corridor & (np.abs(off) < 300.0)
    held = floor[np.clip((ch[near] / 60.0).astype(int), 0, 1799)]
    water = np.where(np.isfinite(held), np.clip(held + depth - z[near], 0.0, None), 0.0)
    volume = np.bincount((ch[near] / 500.0).astype(int), water, minlength=202) * res**2
    return np.asarray(volume[4:196] / 500.0)


def returning_neighbours(
    raw: np.ndarray, level: np.ndarray, domain: np.ndarray, corridor: np.ndarray, out: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """R9a by walking: edge cells with lower ground outside the domain, and where it returns."""
    valid = np.isfinite(raw)
    stop = edge_seeds(valid)
    height, width = raw.shape
    lower_outside = np.zeros_like(domain)
    returns = np.zeros_like(domain)
    padded = np.pad(domain, 1, constant_values=True)
    beside = np.zeros_like(domain)
    for dr, dc in NB8:
        beside |= ~padded[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width]
    for r0, c0 in zip(*np.nonzero(domain & beside & ~out), strict=True):
        lower = [
            (r0 + dr, c0 + dc)
            for dr, dc in NB8
            if 0 <= r0 + dr < height
            and 0 <= c0 + dc < width
            and not domain[r0 + dr, c0 + dc]
            and raw[r0 + dr, c0 + dc] < raw[r0, c0]
        ]
        lower_outside[r0, c0] = bool(lower)
        back = False
        for r, c in lower:
            while not (back or stop[r, c]):
                slope, r, c = max(
                    ((level[r, c] - level[r + dr, c + dc]) / math.hypot(dr, dc), r + dr, c + dc)
                    for dr, dc in NB8
                )
                assert slope > 0.0
                back = bool(corridor[r, c])
        returns[r0, c0] = back
    return lower_outside, returns


# --- R0: the diagnosis ----------------------------------------------------------------------------


def stage_diagnose(args: argparse.Namespace) -> None:
    out: dict[str, Any] = {}
    t = terrain_on(args, 60.0, None)
    raw = np.asarray(t.elevation_raw, dtype=np.float64)
    z = np.asarray(t.elevation, dtype=np.float64)
    m, ch, off = t.domain_mask, np.asarray(t.chainage_m), np.asarray(t.offset_m)
    d = np.where(m, z - raw, 0.0)
    valid = np.isfinite(raw)
    level, _ = bedlib.flood(raw, valid, edge_seeds(valid), 1e-4, corners=True)
    free = np.where(m, level - raw, 0.0)
    path = trace(z, m, t.outflow_mask, ch)
    thalweg = np.zeros(m.shape, dtype=bool)
    thalweg[path[:, 0], path[:, 1]] = True
    out["thalweg_today"] = step_statistics(path, z, 60.0)
    out["slope_index_today"] = slope_index(path, z, 60.0)
    raw_along = raw[path[:, 0], path[:, 1]]
    out["raw_total_drop_m"] = float(raw_along[0] - raw_along[-1])
    out["fill_m3"] = float(d.sum() * 3600)
    out["unmasked_fill_m3"] = float(free.sum() * 3600)
    from scipy import ndimage  # already required by obspy

    labels, count = ndimage.label(d > 1.0, structure=np.ones((3, 3)))
    index = np.arange(1, count + 1)
    volume = ndimage.sum(d, labels, index) * 3600
    unmasked = ndimage.sum(free, labels, index) * 3600
    rim = ndimage.binary_dilation(~m, structure=np.ones((3, 3)))
    touches = ndimage.maximum(rim, labels, index) > 0
    on_river = ndimage.maximum(thalweg, labels, index) > 0
    wall = touches & (unmasked < 0.1 * volume)
    out["ponds"] = {
        "all": int(count),
        "wall": int(wall.sum()),
        "wall_m3": float(volume[wall].sum()),
        "river": int((~wall & on_river).sum()),
        "river_m3": float(volume[~wall & on_river].sum()),
        "off_river": int((~wall & ~on_river).sum()),
        "off_river_m3": float(volume[~wall & ~on_river].sum()),
        "wall_with_zero_unmasked_fill": int((wall & (unmasked < 1.0)).sum()),
    }

    # sources at 30 m, on the 30 m corridor grid
    layers, c = cached_layers(args, 30.0, corridor_window=True)
    glo, aw3d = c["glo_nearest"].astype(np.float64), c["aw3d_nearest"].astype(np.float64)
    mask, s, n = c["mask"], c["s"], c["n"]
    belt = mask & (np.abs(n) < 90.0)
    grid30, _, _ = grid_and_frame(args.repo, 30.0)
    grid60 = t.grid
    xs = grid30.x_min + 30.0 * (np.arange(grid30.width) + 0.5)
    ys = grid30.y_max - 30.0 * (np.arange(grid30.height) + 0.5)
    cc = np.clip(((xs - grid60.x_min) / 60).astype(int), 0, grid60.width - 1)
    rr = np.clip(((grid60.y_max - ys) / 60).astype(int), 0, grid60.height - 1)
    at = np.ix_(rr, cc)
    persists = (free[at] > 0.5 * d[at]) & (d[at] > 1) & mask
    total = free[at][persists].sum()
    flm = layers.flm
    out["flm_share"] = {
        str(k): {
            "of_persisting_fill": float(free[at][persists & (flm == k)].sum() / total),
            "of_belt_cells": float((flm[belt] == k).mean()),
        }
        for k in (1, 2, 3, 4, 5, 9)
    }
    out["belt_infilled_by_reach"] = {
        f"{a}-{b}": float((c["edm"][belt & (s >= a * 1e3) & (s < b * 1e3)] == 2).mean())
        for a, b in REACHES
    }
    bins = int(np.nanmax(s[mask]) // 60) + 1
    offset_aw3d = float(np.median((aw3d - glo)[belt]))
    out["aw3d_minus_glo_belt_median_m"] = offset_aw3d
    profiles = {
        "today_60m": belt_floor(raw, ch, m & (np.abs(off) < 90.0), bins),
        "glo_30m": belt_floor(glo, s, belt, bins),
        "srtm_30m": belt_floor(c["srtm"].astype(np.float64), s, belt, bins),
        "aw3d_30m": belt_floor(aw3d, s, belt, bins),
        "lower_of_glo_aw3d": belt_floor(np.minimum(glo, aw3d - 2.35), s, belt, bins),
    }
    ok = np.all([np.isfinite(p) for p in profiles.values()], axis=0)
    ok[:10] = False
    table = {}
    for name, p in profiles.items():
        y = p[ok]
        carve = y - np.minimum.accumulate(y)
        table[name] = {
            "total_rise_m": float(np.clip(np.diff(y), 0, None).sum()),
            "rises_over_5m": int((np.diff(y) > 5).sum()),
            "obstacles_over_15m": obstacles(y),
            "largest_m": float(carve.max()),
            "bins_over_20m": int((carve > 20).sum()),
        }
    out["floor_profiles"] = table
    out["floor_bins"] = int(ok.sum())

    # evidence classes of the 33 ponds
    classes = {"absent_from_aw3d30": 0, "weaker_in_aw3d30": 0, "present_in_every_source": 0}
    deepest = ndimage.maximum(d, labels, index)
    inside = (xs >= grid60.x_min) & (xs < grid60.x_max)
    below = (ys > grid60.y_min) & (ys <= grid60.y_max)
    label30 = np.where(inside[None, :] & below[:, None], labels[at], 0)
    examined = 0
    depth = {k: ndimage.maximum(v, label30, index) for k, v in layers.pond_depth.items()}
    for k in range(count):
        if wall[k] or not (volume[k] >= 2.5e5 or (on_river[k] and deepest[k] > 10)):
            continue
        examined += 1
        verdict = bedlib.classify_evidence(depth["glo"][k], depth["srtm"][k], depth["aw3d"][k])
        classes[verdict] += 1
    out["examined_ponds"] = {"count": examined, **classes}

    t30 = terrain_on(args, 30.0, None)
    out["fill_30m_m3"] = t30.fill_volume_m3
    a, b = (
        [
            cross_section(
                np.asarray(x.elevation, np.float64),
                x.domain_mask,
                np.asarray(x.chainage_m, np.float64),
                np.asarray(x.offset_m, np.float64),
                x.grid.resolution_m,
                h,
            )
            for h in (10.0, 20.0)
        ]
        for x in (t, t30)
    )
    out["cross_section_60_over_30_today"] = [
        float(np.median(p / q)) for p, q in zip(a, b, strict=True)
    ]
    out["today_sha256"] = {
        "60": hashlib.sha256(np.ascontiguousarray(t.elevation).tobytes()).hexdigest(),
        "30": hashlib.sha256(np.ascontiguousarray(t30.elevation).tobytes()).hexdigest(),
    }
    (args.work / "diagnose.json").write_text(json.dumps(out, indent=1))
    say(json.dumps(out, indent=1))


def stage_limits(args: argparse.Namespace) -> None:
    """What the ponds the limits left standing would have needed. A diagnostic, not a bed."""
    layers, _ = cached_layers(args, args.res)
    free = replace(bedlib.BEDS[args.bed], max_cut_depth_m=1.0e6, max_cut_length_m=1.0e5)
    kept = json.loads((args.work / f"bed_{args.bed}_{int(args.res)}.json").read_text())
    unlimited = terrain_on(args, args.res, bedlib.BedInputs(free, layers)).bed
    assert unlimited is not None
    raw = unlimited.alterations["original_m"] - unlimited.alterations["new_m"]
    owner = unlimited.alterations["depression_id"]
    out = []
    for d in kept["depressions"]:
        if d["limit_exceeded"] is None:
            continue
        k = d["depression_id"]
        twin = unlimited.depressions[k - 1]
        assert abs(twin.chainage_m - d["chainage_m"]) < 1.0
        out.append(
            {
                "depression_id": k,
                "chainage_m": d["chainage_m"],
                "offset_m": d["offset_m"],
                "limit_exceeded": d["limit_exceeded"],
                "filled_m3": d["fill_volume_m3"],
                "evidence": d["evidence"],
                "needs_cut_m": twin.max_cut_m,
                "needs_lowering_below_today_m": float(raw[owner == k].max()),
                "needs_length_m": twin.cut_length_m,
            }
        )
    (args.work / f"limits_{args.bed}_{int(args.res)}.json").write_text(json.dumps(out, indent=1))
    say(json.dumps(out, indent=1))


# --- R1 to R4 -------------------------------------------------------------------------------------


def stage_bed(args: argparse.Namespace) -> None:
    layers, extra = cached_layers(args, args.res)
    _, frame, _ = grid_and_frame(args.repo, args.res)
    structures = bed_layers.load_structures(args.repo / bed_layers.OSM_FIXTURE, frame)
    if args.bed == "today":
        t = terrain_on(args, args.res, None)
    else:
        t = terrain_on(args, args.res, bedlib.BedInputs(bedlib.BEDS[args.bed], layers, structures))
    with gzip.open(args.work / f"terrain_{args.bed}_{int(args.res)}.pkl.gz", "wb", 1) as handle:
        pickle.dump(t, handle)
    if t.bed is None:
        return
    b = t.bed
    res, area = args.res, args.res**2
    raw = np.asarray(t.elevation_raw, dtype=np.float64)
    z, before, dom = b.elevation, b.surface_before, b.domain_mask
    ch, off = np.asarray(t.chainage_m, np.float64), np.asarray(t.offset_m, np.float64)
    corridor, kept = dom & ~b.extension_mask, b.kept_mask
    belt = corridor & (np.abs(off) < 90.0)
    out: dict[str, Any] = {"summary": b.summary(), "assumptions": list(b.assumptions)}

    # R1
    valid = np.isfinite(raw)
    fill = np.where(dom, np.maximum(z - before, 0.0), 0.0)
    for name, corners in (("eight", True), ("face", False)):
        level, _ = bedlib.flood(raw, valid, edge_seeds(valid), 1e-4, corners=corners)
        if corners:
            free_level = level
        free = np.where(dom & ~kept, level - raw, 0.0)
        excess = fill - free
        out[f"R1_{name}"] = {
            "cells_over_1m_above_unmasked": int((excess > 1.0).sum()),
            "largest_excess_m": float(excess.max()),
            "unmasked_fill_m3": float(free.sum() * area),
            "fill_ratio": float(fill.sum() / free.sum()),
        }
    where = b.destination()
    leads_out, returns = returning_neighbours(raw, free_level, dom, corridor, b.outflow_mask)
    wrongly = bedlib.drainage_destination(
        b.spill_surface, dom, b.outflow_mask | (b.side_outlet_mask & ~returns), returns
    )
    out["R9"] = {
        "edge_cells_with_lower_ground": int(leads_out.sum()),
        "of_which_it_returns": int(returns.sum()),
        "corridor_cells_draining_sideways": int(
            (corridor & (where == bedlib.DRAINS_SIDEWAYS)).sum()
        ),
        "of_which_would_return": int((corridor & (wrongly == bedlib.DRAINS_SIDEWAYS)).sum()),
        "added_cells_not_connected": int(b.unconnected_cells),
        "added_area_m2": float(b.extension_mask.sum() * area),
        "added_cells": int(b.extension_mask.sum()),
        "added_cells_by_reach": {
            f"{lo}-{min(hi, 100)}": int(
                (b.extension_mask & (ch >= lo * 1e3) & (ch < hi * 1e3)).sum()
            )
            for lo, hi in REACHES
        },
        "side_outlet_chainage_min_m": float(ch[b.side_outlet_mask].min())
        if b.side_outlet_mask.any()
        else None,
        "fill_outside_the_corridor_m3": float(fill_outside(z, before, b, area)),
    }
    near = dom & (np.abs(off) <= 300.0)
    wrong = 0
    for r, c in zip(*np.nonzero(b.side_outlet_mask), strict=True):
        window = np.s_[max(r - 1, 0) : r + 2, max(c - 1, 0) : c + 2]
        rasterised = ~t.domain_mask[window] & np.isfinite(raw[window])
        wrong += not (raw[window][rasterised] < raw[r, c]).any()
    out["R1cd"] = {
        "near_river_cells": int(near.sum()),
        "near_river_draining_sideways": int((near & (where == bedlib.DRAINS_SIDEWAYS)).sum()),
        "downstream_fraction": float((where[corridor] == bedlib.DRAINS_DOWNSTREAM).mean()),
        "undrained_cells": int((where[dom] == bedlib.DRAINS_NOWHERE).sum()),
        "side_outlets": int(b.side_outlet_mask.sum()),
        "side_outlets_without_lower_ground": wrong,
        "unknown_edge_cells": int(b.unknown_edge_mask.sum()),
        "side_outlet_length_m": float(b.side_outlet_mask.sum() * res),
    }

    # R2
    change = np.where(dom, z - raw, 0.0)
    lowered = change < -0.01
    table = b.alterations
    out["R2"] = {
        "lowered_outside_belt_and_paths": int((lowered & ~belt & ~b.breach_mask).sum()),
        "altered_m3": float(np.abs(change).sum() * area),
        "cut_over_14m": sum(d.max_cut_m > 14.0 for d in b.depressions),
        "cut_over_14m_without_class": sum(
            d.max_cut_m > 14.0 and d.evidence in ("", "not_evaluated") for d in b.depressions
        ),
        "max_lowering_m": float(-change.min()),
        "cells_lowered_over_80m": int((change < -80.0).sum()),
        "longest_cut_m": max((d.cut_length_m for d in b.depressions), default=0.0),
        "deepest_cut_m": max((d.max_cut_m for d in b.depressions), default=0.0),
        "over_limit_depressions": {
            k: sum(d.limit_exceeded == k for d in b.depressions)
            for k in ("length", "depth", "no_lower_ground")
        },
        "changed_cells": int((np.abs(change) > 0.01).sum()),
        "table_rows": len(table),
        "rows_without_reason": int((table["reason"] == "").sum()),
        "structural_rows": int(table["structural"].sum()),
        "structural_rows_without_depression": int(
            (table["structural"] & (table["depression_id"] == 0)).sum()
        ),
        "structures": [asdict(s) for s in structures],
    }
    missed = 0
    evidenced = [d for d in b.depressions if d.evidence == bedlib.EVIDENCED]
    sentence = " ".join(a for a in b.assumptions if a.startswith("Possible real barriers"))
    cut_evidenced = [d for d in evidenced if d.max_cut_m > 0.01]
    held = (b.spill_surface - z)[kept].sum() * area
    intended = sum(d.volume_m3 for d in b.depressions if d.action == "kept")
    out["R12"] = {
        "evidenced_depressions": len(evidenced),
        "evidenced_cut": len(cut_evidenced),
        "evidenced_cut_not_named": sum(
            f"km {d.chainage_m / 1000.0:.1f} ({d.max_cut_m:.1f} m deep" not in sentence
            for d in cut_evidenced
        ),
        "evidenced_cut_m3": float(sum(d.cut_volume_m3 for d in cut_evidenced)),
        "evidenced_kept": sum(d.action == "kept" for d in b.depressions),
        "kept_storage_m3": float(held),
        "storage_before_m3": float(intended),
        "smallest_kept_fraction": smallest_kept_fraction(b, area),
        "bias_stated": any(a.startswith("Arrival bias") for a in b.assumptions),
    }
    flagged = []
    for d in b.depressions:
        if d.max_cut_m <= 0.01:
            continue
        expect = [
            s.structure_id
            for s in structures
            if abs(s.offset_m) < 600 and -600 < s.chainage_m - d.chainage_max_m < 900
        ]
        named = all(any(i in a for a in b.assumptions) for i in expect)
        missed += bool(expect) and not (d.structure_present and named)
        if d.structure_present:
            flagged.append(d.depression_id)
    # a low that drains across a corner needs no cut at all if corners may carry flow
    open_level, _ = bedlib.flood(
        before, dom, b.outflow_mask | b.side_outlet_mask, 0.0, corners=True
    )
    pond_with_corners = open_level - before
    owner = np.zeros(dom.shape, dtype=np.int64)
    owner[table["row"], table["col"]] = table["depression_id"]
    deep = {d.depression_id for d in b.depressions if d.max_cut_m > 14.0}
    out["R2"]["cut_over_14m_on_river"] = sum(
        d.max_cut_m > 14.0 and abs(d.offset_m) < 90.0 for d in b.depressions
    )
    out["R2"]["cut_over_14m_that_drain_across_corners"] = sum(
        bool(pond_with_corners[owner == k].max() <= 1.0) for k in deep
    )
    out["R2"]["cuts_near_a_structure"] = len(flagged)
    out["R2"]["cuts_near_a_structure_not_flagged"] = missed

    # R3
    factor = round(res / 30.0)

    def under(values: np.ndarray) -> np.ndarray:
        h, w = values.shape[0] // factor, values.shape[1] // factor
        return values.reshape(h, factor, w, factor).swapaxes(1, 2).reshape(h, w, -1)

    glo = under(layers.glo)
    native = glo.min(axis=2)
    lowest_class = np.take_along_axis(under(layers.flm), glo.argmin(axis=2)[..., None], axis=2)
    genuine = belt & (lowest_class[..., 0] == bedlib.FLM_TANDEMX)
    gap = np.abs(z - native)
    channel = genuine & b.channel_mask
    step = np.where(belt, raw - before, 0.0)
    lowest = native
    if args.bed in OPTICAL:
        optical = under(layers.aw3d) - bedlib.aw3d_offset(layers, ch, belt, b.spec)[..., None]
        swapped = np.isin(under(layers.flm), bedlib.SUBSTITUTED_FLM) & np.isfinite(optical)
        if b.spec.never_raise:
            swapped &= optical < glo
        lowest = np.where(swapped, optical, glo).min(axis=2)
    height = np.full(dom.shape, np.nan)
    height[belt] = lowest[belt] - bedlib.local_floor(lowest[belt], ch[belt], 60.0)
    source = np.zeros(dom.shape, dtype=bool)
    if args.bed in OPTICAL:  # there a bank cell may move with its source, not by the floor
        source = np.isin(under(layers.flm), bedlib.SUBSTITUTED_FLM).any(axis=2)
    lowered_by_floor = belt & (step > 0.01) & ~(source & ~b.channel_mask)
    out["R10"] = {
        "channel_cells": int(b.channel_mask.sum()),
        "belt_cells": int(belt.sum()),
        "floor_step_changed_cells": int((np.abs(step) > 0.01).sum()),
        "floor_step_lowered_m3": float(np.maximum(step, 0.0).sum() * area),
        "floor_step_raised_m3": float(np.maximum(-step, 0.0).sum() * area),
        "bank_cells_lowered_by_the_floor": int(
            (lowered_by_floor & (~b.channel_mask | (height > 4.7 + 1e-6))).sum()
        ),
        "largest_floor_lowering_m": float(step.max()),
    }
    out["R13"] = {
        "cells_raised_by_step_2": int((dom & (before - raw > 0.01)).sum()),
        "reaches_lowered_over_the_error": [asdict(r) for r in b.lowered_reaches],
        "reaches_not_named": sum(
            not any(
                f"km {r.from_m / 1000.0:.1f} to {r.to_m / 1000.0:.1f} ({r.max_lowering_m:.1f} m"
                in a
                for a in b.assumptions
            )
            for r in b.lowered_reaches
        ),
        "deep_cuts": sum(d.max_cut_m > b.spec.structural_error_m for d in b.depressions),
        "deep_cuts_not_named": sum(
            d.max_cut_m > b.spec.structural_error_m
            and not any(
                a.startswith("Cuts that go more than the error")
                and f"km {d.chainage_m / 1000.0:.1f} ({d.max_cut_m:.1f} m)" in a
                for a in b.assumptions
            )
            for d in b.depressions
        ),
    }
    if args.bed == LONG:
        out["R14"] = long_cut_measures(args, t, under(layers.flm), under(layers.hem))
    out["corner_links"] = links_shut_by_side_outlets(t)
    water = np.where(under(extra["wbm"]) == 3, under(extra["glo_nearest"]), np.inf).min(axis=2)
    flow = b.spill_surface  # equals the bed except over kept basins
    path = trace(flow, corridor, t.outflow_mask, ch)
    if not t.outflow_mask[path[-1, 0], path[-1, 1]]:
        path = trace(flow, dom, t.outflow_mask, ch)
    on = (path[:, 0], path[:, 1])
    wet = np.isfinite(water[on])
    below = flow[on][wet] - water[on][wet]
    out["R3"] = {
        "tandemx_belt_cells": int(genuine.sum()),
        "tandemx_channel_cells": int(channel.sum()),
        # a bed without a channel step (fill-open) has no channel cells: judge it on the belt
        "median_gap_to_native_m": float(np.median(gap[channel if channel.any() else genuine])),
        "median_gap_over_the_whole_belt_m": float(np.median(gap[genuine])),
        "thalweg_water_cells": int(wet.sum()),
        "max_gap_to_water_m": float(np.abs(below).max()),
        "water_cells_over_2m": int((np.abs(below) > 2.0).sum()),
        "water_cells_cut_over_2m": int((below < -2.0).sum()),
    }

    # R4
    reference = np.where(belt, before, native) if args.bed in OPTICAL else native
    along, floor_along = flow[on], reference[on]
    drop, floor_drop = -np.diff(along), np.maximum(-np.diff(floor_along), 0.0)
    out["R4"] = step_statistics(path, flow, res)
    out["R4"]["under_5_in_10000_fraction"] = out["R4"]["under_5_in_10000"] / out["R4"]["steps"]
    out["R4"]["slope_index"] = slope_index(path, flow, res)
    out["R4"]["cells_outside_the_corridor"] = int((~corridor[on]).sum())
    out["R4"]["flat_fraction"] = out["R4"]["flat"] / out["R4"]["steps"]
    out["R4"]["steps_over_floor_by_5m"] = int((drop - floor_drop > 5.0).sum())
    out["R4"]["reached_outlet"] = bool(t.outflow_mask[path[-1, 0], path[-1, 1]])
    hop = np.hypot(*np.diff(path, axis=0).T) * res
    out["R4"]["length_m"] = float(hop.sum())
    out["R4"]["leaves_belt_cells"] = int((~belt[on]).sum())
    bins = int(np.nanmax(extra["s"][extra["mask"]]) // 60) + 1
    if args.bed in OPTICAL and res == 30.0:
        np.save(args.work / f"floor_{args.bed}.npy", belt_floor(before, ch, belt, bins))
    fine_belt = extra["mask"] & (np.abs(extra["n"]) < 90.0)
    np.save(
        args.work / f"floor_glo_{int(res)}.npy",
        belt_floor(extra["glo_nearest"].astype(np.float64), extra["s"], fine_belt, bins),
    )
    centres = (np.arange(bins) + 0.5) * 60.0
    profile = np.full(bins, np.inf)
    np.minimum.at(profile, np.clip((ch[on] / 60).astype(int), 0, bins - 1), along)
    np.savez(
        args.work / f"profile_{args.bed}_{int(res)}.npz",
        centres=centres,
        thalweg=profile,
        path=path,
        s=ch[on],
        z=along,
        raw=raw[on],
        before=before[on],
    )

    # R7h on the array the solver would be given
    seen = b.outflow_mask | b.side_outlet_mask
    single = np.asarray(t.elevation)
    lower = np.zeros(dom.shape, dtype=bool)
    walled = np.pad(np.where(dom, single, np.inf), 1, constant_values=np.inf)
    h, w = dom.shape
    for dr, dc in NB8[:4]:
        lower |= walled[1 + dr : 1 + dr + h, 1 + dc : 1 + dc + w] < single
    # a strictly lower face neighbour everywhere means a face path that never rises everywhere
    out["R7h"] = {"cells_without_a_lower_face_neighbour": int((dom & ~kept & ~seen & ~lower).sum())}

    out["depressions"] = [asdict(d) for d in b.depressions]
    (args.work / f"bed_{args.bed}_{int(res)}.json").write_text(json.dumps(out, indent=1))
    keep = {k: v for k, v in out.items() if k not in ("depressions", "assumptions")}
    keep["R2"] = {k: v for k, v in out["R2"].items() if k != "structures"}
    say(json.dumps(keep, indent=1))


def long_cut_measures(
    args: argparse.Namespace, t: corridor_bed.CorridorTerrain, flm: np.ndarray, hem: np.ndarray
) -> dict[str, Any]:
    """R14a, b and d, measured against `glo-breach` and the native layers, not by asking the bed."""
    from scipy import ndimage

    b, a = t.bed, load_terrain(args, "glo-breach", args.res).bed
    assert b is not None and a is not None
    dom = b.domain_mask
    changed = dom & (np.abs(b.elevation - a.elevation) > 0.01)
    was_filled = a.elevation - a.cut_surface > 0.01
    lowered = np.where(dom, a.cut_surface - b.cut_surface, 0.0)
    patched = np.isin(flm, bedlib.SUBSTITUTED_FLM).all(axis=2)
    least = np.where(np.isfinite(hem), hem, np.inf).min(axis=2)
    error = np.where(np.isfinite(least), least, 4.7)
    level, _ = bedlib.flood(b.cut_surface, dom, b.outflow_mask | b.side_outlet_mask, 0.0)
    standing = np.where(dom, level - b.cut_surface, 0.0)
    labels, count = ndimage.label(standing > 0.01)
    river = np.abs(np.asarray(t.offset_m, np.float64)) < 90.0
    index = np.arange(1, count + 1)
    deepest = np.asarray(ndimage.maximum(standing, labels, index))
    at_river = np.asarray(ndimage.maximum(river & ~b.extension_mask, labels, index)) > 0
    ponds = int(((deepest > 1.0) & at_river).sum())
    cuts_said = " ".join(x for x in b.assumptions if x.startswith("Cuts from lows"))
    ponds_said = " ".join(x for x in b.assumptions if x.startswith("Ponds at the river"))
    return {
        "cells_changed_against_glo_breach": int(changed.sum()),
        "changed_off_a_long_cut_and_off_a_filled_pond": int(
            (changed & ~b.long_cut_mask & ~was_filled).sum()
        ),
        "long_cut_cells": int(b.long_cut_mask.sum()),
        "lowered_by_long_cuts_m3": float(lowered.sum() * args.res**2),
        "cells_that_are_no_patch": int((b.long_cut_mask & ~patched).sum()),
        "no_patch_lowered_over_its_error": int((~patched & (lowered > 3.0 * error + 1e-6)).sum()),
        "largest_lowering_of_no_patch_m": float(np.where(patched, 0.0, lowered).max()),
        "long_cuts": [asdict(c) for c in b.long_cuts],
        "long_cuts_not_named": sum(
            f"km {c.chainage_m / 1000.0:.1f} to {c.to_chainage_m / 1000.0:.1f} "
            f"({c.length_m:.0f} m long, {c.max_cut_m:.1f} m deep, {c.evidence}" not in cuts_said
            for c in b.long_cuts
        ),
        "ponds_over_1m_at_the_river": ponds,
        "standing_ponds": [asdict(p) for p in b.standing_ponds],
        "ponds_not_named": abs(ponds - len(b.standing_ponds))
        + sum(
            f"km {p.from_m / 1000.0:.1f} to {p.to_m / 1000.0:.1f} ({p.max_fill_m:.1f} m)"
            not in ponds_said
            for p in b.standing_ponds
        ),
    }


def links_shut_by_side_outlets(t: corridor_bed.CorridorTerrain) -> dict[str, Any]:
    """Corners a link may open with the downstream outlets only, and not once the side ones count.

    A side outlet level with the river can take all of it that way (ADR-0029, known gap 104 d).
    """
    ground = np.asarray(t.elevation, np.float64)
    closed, _ = draining_corners(ground, t.domain_mask, t.outflow_mask)
    outlets = t.outflow_mask if t.side_outlet_mask is None else t.outflow_mask | t.side_outlet_mask
    opened, _ = draining_corners(ground, t.domain_mask, outlets)
    off = np.abs(np.asarray(t.offset_m, np.float64))
    lost = np.zeros(ground.shape, dtype=bool)
    for side, may in closed.items():
        lost[:-1, :-1] |= may & ~opened[side]
    return {
        "shut_by_side_outlets": int(lost.sum()),
        "within_300_m_of_the_river": int((lost & (off <= 300.0)).sum()),
        "side_outlets_within_300_m_of_the_river": 0
        if t.side_outlet_mask is None
        else int((t.side_outlet_mask & (off <= 300.0)).sum()),
    }


def fill_outside(z: np.ndarray, before: np.ndarray, b: bedlib.ConditionedBed, area: float) -> float:
    return float(np.maximum(z - before, 0.0)[b.extension_mask].sum() * area)


def smallest_kept_fraction(b: bedlib.ConditionedBed, area: float) -> float | None:
    """The least share of a kept basin's volume that still lies below the finished bed's lip."""
    level, _ = bedlib.flood(b.elevation, b.domain_mask, b.outflow_mask | b.side_outlet_mask, 0.0)
    labels, count = bedlib._label(b.kept_mask)
    if not count:
        return None
    now = np.bincount(labels.ravel(), np.where(b.kept_mask, level - b.elevation, 0.0).ravel())
    then = np.asarray([d.volume_m3 for d in b.depressions if d.action == "kept"])
    assert then.size == count  # both are numbered in raster order
    return float(np.min(now[1:] * area / then))


def by_reach(table: np.ndarray, area: float) -> list[dict[str, Any]]:
    """Altered cells by reach and by the last step to touch them.

    The two steps are kept apart: a cell can be lowered by the native floor and then cut or filled.
    """
    rows = []
    floor = table["before_cut_or_fill_m"] - table["original_m"]
    then = table["new_m"] - table["before_cut_or_fill_m"]
    for a, b in REACHES:
        for reason in bedlib.REASONS:
            sel = (table["chainage_m"] >= a * 1e3) & (table["chainage_m"] < b * 1e3)
            sel &= table["reason"] == reason
            if sel.any():
                rows.append(
                    {
                        "reach_km": f"{a}-{min(b, 100)}",
                        "reason": reason,
                        "cells": int(sel.sum()),
                        "floor_step_net_m3": float(floor[sel].sum() * area),
                        "cut_m3": float(-np.minimum(then[sel], 0).sum() * area),
                        "filled_m3": float(np.maximum(then[sel], 0).sum() * area),
                        "deepest_cut_m": float(max(-then[sel].min(), 0.0)),
                        "deepest_fill_m": float(max(then[sel].max(), 0.0)),
                    }
                )
    return rows


# --- R5 -------------------------------------------------------------------------------------------


def load_terrain(args: argparse.Namespace, bed: str, res: float) -> corridor_bed.CorridorTerrain:
    with gzip.open(args.work / f"terrain_{bed}_{int(res)}.pkl.gz", "rb") as handle:
        terrain: corridor_bed.CorridorTerrain = pickle.load(handle)  # written by stage_bed
    return terrain


def emplaced_outside(t: corridor_bed.CorridorTerrain) -> bool:
    """Whether a release over every elevation in the head reach touches cells added to it."""
    assert t.bed is not None
    parameters = VoellmyParameters(
        release_volume_m3=1.0e6,
        ice_fraction=0.4,
        release_elevation_band_m=(0.0, 9000.0),
        entrainment_coefficient=0.0,
        mu=0.05,
        xi_m_s2=1000.0,
    )
    return bool(emplace_release(t, parameters).depth[t.bed.extension_mask].any())


def stage_release(args: argparse.Namespace) -> None:
    from scipy import ndimage

    index = args.repo / "reports" / "runout" / "ensemble_index.jsonl"
    members: dict[int, dict[str, Any]] = {}
    for line in index.read_text().splitlines():
        row = json.loads(line)
        if abs(row["resolution_m"] - args.res) < 1e-6:
            members[row["index"]] = row["parameters"]
    fields = set(VoellmyParameters.model_fields)
    out: dict[str, Any] = {"members": len(members)}
    today = load_terrain(args, "today", args.res)
    raw = np.asarray(today.elevation_raw, np.float64)
    d = np.where(today.domain_mask, np.asarray(today.elevation, np.float64) - raw, 0.0)
    valid = np.isfinite(raw)
    level, _ = bedlib.flood(raw, valid, edge_seeds(valid), 1e-4, corners=True)
    false = (d > 1.0) & (level - raw < 0.1 * d)
    labels, count = ndimage.label(false & (np.asarray(today.chainage_m) <= 6000.0), np.ones((3, 3)))
    sizes = ndimage.sum(d, labels, np.arange(1, count + 1))
    basin = labels == int(np.argmax(sizes)) + 1
    r, c = np.unravel_index(int(np.where(basin, d, -1.0).argmax()), d.shape)
    out["basin_0p5km"] = {
        "deepest_m": float(d[basin].max()),
        "volume_m3": float(d[basin].sum() * args.res**2),
        "chainage_m": float(np.asarray(today.chainage_m)[r, c]),
    }
    near = (
        ndimage.binary_dilation(false, np.ones((3, 3)), iterations=2) & today.domain_mask & ~false
    )
    head = today.domain_mask & (np.asarray(today.chainage_m) <= 6000.0)

    def on_grid_of(t: corridor_bed.CorridorTerrain, values: np.ndarray) -> np.ndarray:
        """`values` of today's window placed on the wider window of `t`."""
        res = args.res
        r0 = round((t.grid.y_max - today.grid.y_max) / res)
        c0 = round((today.grid.x_min - t.grid.x_min) / res)
        placed = np.zeros(t.domain_mask.shape, dtype=values.dtype)
        placed[r0 : r0 + values.shape[0], c0 : c0 + values.shape[1]] = values
        return placed

    z = np.asarray(today.elevation, np.float64)
    band = head & (z >= 4000.0) & (z <= 4500.0)
    raw_band = head & (raw >= 4000.0) & (raw <= 4500.0)
    out["band_4000_4500_today"] = {
        "cells": int(band.sum()),
        "cells_on_a_false_wall": int((band & false).sum()),
        "cells_beside_one": int((band & near).sum()),
        "raw_band_cells": int(raw_band.sum()),
        "raw_band_cells_lifted_out": int((raw_band & ~band & false).sum()),
    }
    for name in ("today", *BED_IDS):
        t = load_terrain(args, name, args.res)
        if t.bed is None:
            filled = d
            sideways = np.zeros(d.shape, dtype=bool)
        else:
            filled = np.where(t.domain_mask, t.bed.elevation - t.bed.surface_before, 0.0)
            assert not emplaced_outside(t)
            sideways = t.bed.destination() == bedlib.DRAINS_SIDEWAYS
        here_basin, here_false = on_grid_of(t, basin), on_grid_of(t, false)
        shares: dict[str, list[float]] = {
            "on_fill": [],
            "on_basin": [],
            "on_any_false_wall": [],
            "sideways": [],
        }
        for parameters in members.values():
            p = VoellmyParameters(**{k: v for k, v in parameters.items() if k in fields})
            depth = emplace_release(t, p).depth
            total = depth.sum()
            shares["on_fill"].append(float(depth[filled > 1.0].sum() / total))
            shares["on_basin"].append(float(depth[here_basin].sum() / total))
            shares["on_any_false_wall"].append(float(depth[here_false].sum() / total))
            shares["sideways"].append(float(depth[sideways].sum() / total))
        out[name] = {
            k: {
                "members_above_zero": int((np.asarray(v) > 0).sum()),
                "members_above_1pct": int((np.asarray(v) > 0.01).sum()),
                "median": float(np.median(v)),
                "p90": float(np.quantile(v, 0.9)),
                "max": float(np.max(v)),
            }
            for k, v in shares.items()
        }
        if name == "today":
            out[name].pop("sideways")
            out["member_shares_on_basin"] = dict(
                zip(map(str, members), (round(x, 5) for x in shares["on_basin"]), strict=True)
            )
        elif name not in OPTICAL:
            out[name]["sideways_share_by_member"] = dict(
                zip(map(str, members), (round(x, 5) for x in shares["sideways"]), strict=True)
            )
    (args.work / f"release_{int(args.res)}.json").write_text(json.dumps(out, indent=1))
    say(json.dumps({k: v for k, v in out.items() if "member_" not in k}, indent=1)[:6000])


def stage_short(args: argparse.Namespace) -> None:
    """Kept for the record of how the older beds were run. It is a run on the corridor, so it needs
    what every such run needs: the plan, the code and the owner all naming this bed."""
    from serac.models.runout.bed_check import fingerprint
    from serac.models.runout.bed_choice import NAMED_BEDS, require_accepted_bed

    require_accepted_bed(args.repo, args.bed)
    t = load_terrain(args, args.bed, 60.0)
    if fingerprint(t) != NAMED_BEDS[args.bed].sha256(60.0):
        raise SystemExit(f"the ground in {args.work} is not the bed {args.bed!r} on record")
    out = short_runs(t)
    (args.work / f"short_{args.bed}.json").write_text(json.dumps(out, indent=1))
    say(json.dumps(out, indent=1))


def short_runs(t: Any) -> dict[str, Any]:
    """Two runs of 300 simulated seconds: is the solver stable on `t`, and is its volume kept?

    Nothing of where the flow went is returned. Whoever calls this asks first whether it may run.
    """
    from serac.models.runout.solver import VoellmySolver

    resolution_m = t.grid.resolution_m
    settings = SolverSettings(
        resolution_m=resolution_m, max_time_s=300.0, stop_kinetic_fraction=0.0
    )
    out: dict[str, Any] = {}
    for case, entrain in (("release", 0.01), ("river_sheet", 0.0)):
        parameters = VoellmyParameters(
            release_volume_m3=2.0e7,
            ice_fraction=0.4,
            release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=entrain,
            mu=0.05,
            xi_m_s2=1000.0,
        )
        if case == "release":
            depth = emplace_release(t, parameters).depth
        else:
            depth = np.where(t.domain_mask & (np.abs(np.asarray(t.offset_m)) < 90.0), 3.0, 0.0)
        steps: list[float] = []
        result = VoellmySolver(
            bed=np.asarray(t.elevation, np.float64),
            domain_mask=t.domain_mask,
            outflow_mask=t.outflow_mask,
            side_outlet_mask=t.side_outlet_mask,
            erodible_depth=np.asarray(t.erodible_depth, np.float64),
            parameters=parameters,
            settings=settings,
        ).run(depth, observers=[lambda time, dt, *_, log=steps: log.append(dt)])
        out[case] = {
            "simulated_s": result.time_s,
            "steps": result.steps,
            "min_dt_s": float(min(steps[:-1])),  # the last step is cut to end on time
            "median_dt_s": float(np.median(steps)),
            "peak_speed_m_s": float(result.max_speed.max()),
            "flags": result.flags.as_dict(),
            "mass_balance": result.mass_balance,
            "residual_over_initial": result.mass_balance["residual_m3"] / result.initial_volume_m3,
            "all_finite": bool(np.isfinite(result.final_depth).all()),
            "volume_outside_the_corridor_m3": float(
                result.final_depth[t.bed.extension_mask].sum() * resolution_m**2
            )
            if t.bed is not None
            else None,
            "lateral_outflow_volume_m3": result.lateral_outflow_volume_m3,
        }
    out["note"] = (
        "outflow_volume_m3 is what left downstream; lateral_outflow_volume_m3 is what left by side "
        "outlets, null where the bed has none"
    )
    return out


# --- the verdicts ---------------------------------------------------------------------------------


def close(got: float, want: float, tolerance: float = 0.01) -> bool:
    return abs(got - want) <= tolerance * abs(want)


def judge_r0(d: dict[str, Any]) -> dict[str, Any]:
    today, ponds = d["thalweg_today"], d["ponds"]
    pairs: list[tuple[str, float, float]] = [
        ("thalweg steps", today["steps"], 1368),
        ("flat steps", today["flat"], 705),
        ("steps over 5 m", today["over_5m"], 167),
        ("steps over 10 m", today["over_10m"], 86),
        ("steps over 20 m", today["over_20m"], 20),
        ("steps over 5 m after a flat", today["over_5m_after_flat"], 40),
        ("fill inside the mask, m3", d["fill_m3"], 1.174e8),
        ("unmasked fill in the same cells, m3", d["unmasked_fill_m3"], 3.43e7),
        ("fill at 30 m, m3", d["fill_30m_m3"], 1.098e8),
        ("ponds", ponds["all"], 236),
        ("wall ponds", ponds["wall"], 36),
        ("wall pond volume, m3", ponds["wall_m3"], 8.41e7),
        ("river ponds", ponds["river"], 131),
        ("river pond volume, m3", ponds["river_m3"], 2.66e7),
        ("other ponds", ponds["off_river"], 69),
        ("other pond volume, m3", ponds["off_river_m3"], 6.0e6),
        ("floor bins", d["floor_bins"], 1657),
        ("examined ponds", d["examined_ponds"]["count"], 33),
        ("absent from AW3D30", d["examined_ponds"]["absent_from_aw3d30"], 15),
        ("weaker in AW3D30", d["examined_ponds"]["weaker_in_aw3d30"], 9),
        ("present in every source", d["examined_ponds"]["present_in_every_source"], 9),
    ]
    stated = {
        "today_60m": (2840, 164, None, 171, 73),
        "glo_30m": (1268, 83, 23, 78, 51),
        "srtm_30m": (2358, 111, 21, 188, 74),
        "aw3d_30m": (637, 23, 4, 67, 6),
        "lower_of_glo_aw3d": (585, 30, 6, 67, 6),
    }
    columns = ("total_rise_m", "rises_over_5m", "obstacles_over_15m", "largest_m", "bins_over_20m")
    for source, row in stated.items():
        for column, want in zip(columns, row, strict=True):
            if want is not None:
                pairs.append((f"{source} {column}", d["floor_profiles"][source][column], want))
    rows = [
        {"figure": name, "regenerated": got, "design": want, "within_1pct": close(got, want)}
        for name, got, want in pairs
    ]
    # a figure printed to the metre or to three digits can differ by its rounding
    return {"outcome": all(r["within_1pct"] for r in rows), "figures": rows}


def ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def refinement(args: argparse.Namespace, bed: str, m60: Any, m30: Any) -> dict[str, Any]:
    bins = {}
    for res in (60, 30):
        p = np.load(args.work / f"profile_{bed}_{res}.npz")
        index = (p["s"] // 500).astype(int)
        total = np.bincount(index, p["z"], minlength=201)
        number = np.bincount(index, minlength=201)
        bins[res] = np.where(number > 0, total / np.maximum(number, 1), np.nan)
    gap = np.abs(bins[60] - bins[30])
    gap = gap[np.isfinite(gap)]
    s60, s30 = m60["summary"], m30["summary"]
    sections = {}
    for res in (60, 30):
        t = load_terrain(args, bed, res)
        assert t.bed is not None
        sections[res] = [
            cross_section(
                t.bed.elevation,
                t.domain_mask & ~t.bed.extension_mask,
                np.asarray(t.chainage_m, np.float64),
                np.asarray(t.offset_m, np.float64),
                float(res),
                h,
            )
            for h in (10.0, 20.0)
        ]

    return {
        "cross_section_60_over_30": [
            float(np.median(a / b)) for a, b in zip(sections[60], sections[30], strict=True)
        ],
        "median_cross_section_m2": {
            str(res): [float(np.median(a)) for a in v] for res, v in sections.items()
        },
        "altered_60_over_30": ratio(m60["R2"]["altered_m3"], m30["R2"]["altered_m3"]),
        "added_area_60_over_30": ratio(m60["R9"]["added_area_m2"], m30["R9"]["added_area_m2"]),
        "bins": int(gap.size),
        "median_m": float(np.median(gap)),
        "within_10m": float((gap <= 10.0).mean()),
        "p95_m": float(np.quantile(gap, 0.95)),
        "fill_60_over_30": ratio(s60["fill_m3"], s30["fill_m3"]),
        "breach_60_over_30": ratio(s60["breach_cut_m3"], s30["breach_cut_m3"]),
        "all_lowering_60_over_30": ratio(s60["lowered_m3"], s30["lowered_m3"]),
        "length_60_over_30": ratio(m60["R4"]["length_m"], m30["R4"]["length_m"]),
        "side_outlet_length_60_over_30": ratio(
            m60["R1cd"]["side_outlet_length_m"], m30["R1cd"]["side_outlet_length_m"]
        ),
    }


def slope_windows(args: argparse.Namespace, bed: str, res: int) -> dict[str, float]:
    p = np.load(args.work / f"profile_{bed}_{res}.npz")
    floor = np.load(args.work / (f"floor_{bed}.npy" if bed in OPTICAL else "floor_glo_30.npy"))
    size = min(p["thalweg"].size, floor.size)
    centres = p["centres"][:size]
    use = (centres > 2000.0) & np.isfinite(floor[:size])
    smooth = np.interp(centres, centres[use], monotone(floor[:size][use]))
    have = np.isfinite(p["thalweg"][:size])
    ours = np.interp(centres, centres[have], p["thalweg"][:size][have])
    lo = int(np.argmax(have & (centres > 2000.0)))
    span = 33  # bins: 1,980 m
    a = (ours[lo:-span] - ours[lo + span :]) / (span * 60.0)
    b = (smooth[lo:-span] - smooth[lo + span :]) / (span * 60.0)
    gap = np.abs(a - b)
    return {
        "windows": int(gap.size),
        "within_0p01": float((gap <= 0.01).mean()),
        "largest": float(gap.max()),
    }


def rule(
    rid: str, bed: str | None, passed: bool | None, value: Any, limit: str, **more: Any
) -> Any:
    outcome = "not_evaluated" if passed is None else ("pass" if passed else "fail")
    return {"rule": rid, "bed": bed, "outcome": outcome, "value": value, "limit": limit, **more}


def judge_bed(
    args: argparse.Namespace, bed: str, m: dict[int, Any], diag: Any, release: dict[int, Any]
) -> list[dict[str, Any]]:
    a, b = m[60], m[30]
    fill_bed = json.loads((args.work / "bed_fill-open_60.json").read_text())
    f_total = fill_bed["summary"]["fill_m3"]
    out = []

    def both(rid: str, get: Any, test: Any, limit: str) -> None:
        out.append(
            rule(
                rid,
                bed,
                bool(test(get(a))),
                get(a),
                limit,
                value_30m=get(b),
                outcome_30m="pass" if test(get(b)) else "fail",
            )
        )

    both(
        "R1a", lambda x: x["R1_eight"]["cells_over_1m_above_unmasked"], lambda v: v == 0, "0 cells"
    )
    out[-1]["against_face_only_flood"] = a["R1_face"]
    both("R1b", lambda x: x["R1_eight"]["fill_ratio"], lambda v: v <= 1.05, "<= 1.05")
    both(
        "R1c",
        lambda x: [x["R1cd"]["near_river_draining_sideways"], x["R1cd"]["downstream_fraction"]],
        lambda v: v[0] == 0 and v[1] >= 0.9,
        "0 cells within 300 m; >= 90 % downstream",
    )
    both(
        "R1d",
        lambda x: x["R1cd"]["side_outlets_without_lower_ground"],
        lambda v: v == 0,
        "0 outlets",
    )
    if bed in LOWERING:
        most = 6 if bed in OPTICAL else 23
        both(
            "R2a", lambda x: x["R2"]["lowered_outside_belt_and_paths"], lambda v: v == 0, "0 cells"
        )
        both(
            "R2b",
            lambda x: x["R2"]["altered_m3"],
            lambda v: v < 2.9e7 and v < f_total,
            f"< 2.9e7 m3 and < bed F fill ({f_total:.3g} m3)",
        )
        both(
            "R2c",
            lambda x: [x["R2"]["cut_over_14m"], x["R2"]["cut_over_14m_without_class"]],
            lambda v: v[0] <= most and v[1] == 0,
            f"<= {most} depressions, each with a class",
        )
        both("R2d", lambda x: x["R2"]["max_lowering_m"], lambda v: v <= 80.0, "<= 80 m")
        both(
            "R2e",
            lambda x: [x["R2"]["longest_cut_m"], x["R2"]["deepest_cut_m"]],
            lambda v: v[0] <= 1200.0 and v[1] <= 80.0,
            "no cut over 1,200 m or 80 m",
        )
    both(
        "R2f",
        lambda x: [
            x["R2"]["table_rows"] - x["R2"]["changed_cells"],
            x["R2"]["rows_without_reason"],
            x["R2"]["structural_rows_without_depression"],
        ],
        lambda v: v == [0, 0, 0],
        "rows = changed cells; all with a reason; structural ones with a depression",
    )
    if bed in LOWERING:
        both(
            "R2g",
            lambda x: x["R2"]["cuts_near_a_structure_not_flagged"],
            lambda v: v == 0,
            "0 cuts",
        )
        out[-1]["cuts_near_a_structure"] = a["R2"]["cuts_near_a_structure"]
    out.append(
        rule(
            "R3a",
            bed,
            None,
            None,
            "median <= 5 m, 90 % within 15 m",
            note="no independent river levels are held",
        )
    )
    both("R3b", lambda x: x["R3"]["median_gap_to_native_m"], lambda v: v <= 1.0, "<= 1 m")
    both(
        "R3c",
        lambda x: [x["R3"]["max_gap_to_water_m"], x["R3"]["water_cells_over_2m"]],
        lambda v: v[0] <= 2.0,
        "every water cell within 2 m",
    )
    out[-1]["thalweg_water_cells"] = a["R3"]["thalweg_water_cells"]
    flats = bed in CUTTING
    stands = bed == "kept-barriers"  # R4a to R4d assume no barrier is left standing
    if not stands:
        both(
            "R4a",
            lambda x: [
                x["R4"]["rises"],
                x["R4"]["flat_fraction"],
                x["R4"]["under_5_in_10000_fraction"],
            ],
            lambda v: v[0] == 0 and (not flats or max(v[1:]) <= 0.05),
            "0 rises" + ("; flat steps <= 5 %, as 2 mm and as 5 in 10,000" if flats else ""),
        )
    if flats:
        both("R4b", lambda x: x["R4"]["over_5m_after_flat"], lambda v: v == 0, "0 steps")
    if not stands:
        both("R4c", lambda x: x["R4"]["steps_over_floor_by_5m"], lambda v: v == 0, "0 steps")
    w60, w30 = slope_windows(args, bed, 60), slope_windows(args, bed, 30)
    if not stands:
        out.append(
            rule(
                "R4d",
                bed,
                w60["within_0p01"] >= 0.95,
                w60["within_0p01"],
                ">= 95 % of windows",
                value_30m=w30["within_0p01"],
                outcome_30m="pass" if w30["within_0p01"] >= 0.95 else "fail",
            )
        )
    raw_drop = diag["raw_total_drop_m"]
    both(
        "R4e",
        lambda x: x["R4"]["total_drop_m"] - raw_drop,
        lambda v: abs(v) <= 15.0,
        f"within 15 m of the raw drop ({raw_drop:.1f} m)",
    )
    on = {res: r[bed]["on_fill"] for res, r in release.items()}
    out.append(
        rule(
            "R5b",
            bed,
            on[60]["max"] == 0.0,
            on[60]["max"],
            "0 of release volume",
            members_60m=on[60]["members_above_zero"],
            value_30m=on[30]["max"],
            outcome_30m="pass" if on[30]["max"] == 0.0 else "fail",
        )
    )
    side = release[60][bed]["sideways"]
    out.append(
        rule(
            "R5c",
            bed,
            True,
            side["max"],
            "reported per member, flagged above 1 %",
            members_flagged=side["members_above_1pct"],
            median=side["median"],
            members=release[60]["members"],
            value_30m=release[30][bed]["sideways"]["max"],
        )
    )
    g = refinement(args, bed, a, b)
    out.append(
        rule(
            "R6a",
            bed,
            g["median_m"] <= 3.0 and g["within_10m"] >= 0.95,
            [g["median_m"], g["within_10m"]],
            "median <= 3 m; 95 % within 10 m",
        )
    )
    out.append(
        rule(
            "R6b",
            bed,
            abs(g["fill_60_over_30"] - 1) <= 0.25,
            g["fill_60_over_30"],
            "fill within 25 %",
        )
    )
    breach = g["breach_60_over_30"]
    length_ok = abs(g["length_60_over_30"] - 1) <= 0.03
    out.append(
        rule(
            "R6c",
            bed,
            length_ok and (breach is None or 1 / 1.5 <= breach <= 1.5),
            [breach, g["length_60_over_30"]],
            "cut volume within a factor of 1.5; thalweg length within 3 %",
        )
    )
    out.append(
        rule(
            "R6d",
            bed,
            abs(g["side_outlet_length_60_over_30"] - 1) <= 0.3,
            g["side_outlet_length_60_over_30"],
            "within 30 %",
        )
    )
    both(
        "R9a",
        lambda x: x["R9"]["of_which_it_returns"],
        lambda v: v == 0,
        "0 edge cells with lower ground outside that returns",
    )
    sideways = {res: r[bed]["sideways"]["max"] for res, r in release.items()}
    out.append(
        rule(
            "R9b",
            bed,
            a["R9"]["of_which_would_return"] == 0 and sideways[60] == 0.0,
            [a["R9"]["of_which_would_return"], sideways[60]],
            "0 corridor cells drain out that would return; 0 of any member's release drains out",
            value_30m=[b["R9"]["of_which_would_return"], sideways[30]],
            outcome_30m="pass"
            if b["R9"]["of_which_would_return"] == 0 and sideways[30] == 0.0
            else "fail",
            corridor_cells_draining_sideways=a["R9"]["corridor_cells_draining_sideways"],
        )
    )
    out.append(
        rule(
            "R9c",
            bed,
            abs(g["added_area_60_over_30"] - 1) <= 0.3,
            g["added_area_60_over_30"],
            "added area within 30 %",
        )
    )
    if bed in LOWERING:
        both(
            "R10a",
            lambda x: x["R10"]["bank_cells_lowered_by_the_floor"],
            lambda v: v == 0,
            "0 cells over 4.7 m above the local floor",
        )
    if bed in LOWERING and bed not in OPTICAL:
        out.append(
            rule(
                "R10b",
                bed,
                b["R10"]["floor_step_changed_cells"] == 0,
                b["R10"]["floor_step_changed_cells"],
                "0 cells changed by the floor step at 30 m",
            )
        )
    sections = g["cross_section_60_over_30"]
    out.append(
        rule(
            "R11a",
            bed,
            all(0.8 <= x <= 1.25 for x in sections),
            sections,
            "median 60/30 ratio of cross-section 0.8 to 1.25 at 10 m and 20 m",
        )
    )
    altered = g["altered_60_over_30"]
    out.append(
        rule(
            "R11b",
            bed,
            1 / 1.5 <= altered <= 1.5,
            altered,
            "altered volume within a factor of 1.5",
        )
    )
    if bed in LOWERING:
        both(
            "R12a",
            lambda x: x["R12"]["evidenced_cut_not_named"],
            lambda v: v == 0,
            "0 evidenced barriers cut without being named",
        )
        out[-1]["evidenced_cut"] = a["R12"]["evidenced_cut"]
    if stands:
        both(
            "R12b",
            lambda x: x["R12"]["smallest_kept_fraction"],
            lambda v: v is not None and v >= 0.95,
            ">= 95 % of each kept basin's volume",
        )
    if bed == WITHHELD:
        both(
            "R13a", lambda x: x["R13"]["cells_raised_by_step_2"], lambda v: v == 0, "0 cells raised"
        )
        out += judge_l11(args, bed, "R13b")
        both(
            "R13c",
            lambda x: x["R13"]["deep_cuts_not_named"],
            lambda v: v == 0,
            "0 cuts more than the error below both sources left unnamed",
        )
        both(
            "R13e",
            lambda x: x["R13"]["reaches_not_named"],
            lambda v: v == 0,
            "0 reaches lowered by more than the error in step 2 left unnamed",
        )
    if bed == LONG:
        both(
            "R14a",
            lambda x: x["R14"]["changed_off_a_long_cut_and_off_a_filled_pond"],
            lambda v: v == 0,
            "0 cells differ from glo-breach off a long cut and off a pond it had filled",
        )
        both(
            "R14b",
            lambda x: x["R14"]["no_patch_lowered_over_its_error"],
            lambda v: v == 0,
            "0 cells that are no patch lowered by a long cut by more than their error",
        )
        out += judge_l11(args, bed, "R14c")
        both(
            "R14d",
            lambda x: [x["R14"]["long_cuts_not_named"], x["R14"]["ponds_not_named"]],
            lambda v: v == [0, 0],
            "0 long cuts and 0 ponds over 1 m at the river left unnamed",
        )
    both("R12d", lambda x: x["R12"]["bias_stated"], lambda v: bool(v), "bias stated")
    both(
        "R7h",
        lambda x: x["R7h"]["cells_without_a_lower_face_neighbour"],
        lambda v: v == 0,
        "0 cells",
    )
    return [without_numbers(r) for r in out] if bed == WITHHELD else out


def judge_l11(args: argparse.Namespace, bed: str, rid: str) -> list[dict[str, Any]]:
    """Both quantities of L11, from raw ground and from the surface the channel step leaves."""
    l11 = {r: json.loads((args.work / f"l11_{bed}_{r}.json").read_text()) for r in (60, 30)}
    out = []
    for part, met in (
        (
            f"{rid} as L11 counts",
            {r: x["edge_limit_met"] and x["river_limit_met"] for r, x in l11.items()},
        ),
        (
            f"{rid} above the bed's own ground",
            {r: x["above_the_beds_own_ground"]["both_limits_met"] for r, x in l11.items()},
        ),
    ):
        out.append(
            rule(
                part,
                bed,
                met[60] and met[30],
                [met[60], met[30]],
                "both quantities of L11 within its limits at 60 m and at 30 m",
                value_30m=met[30],
                outcome_30m="pass" if met[30] else "fail",
                outcome_60m_alone="pass" if met[60] else "fail",
            )
        )
    return out


def without_numbers(judged: dict[str, Any]) -> dict[str, Any]:
    """An outcome with every measured number taken out."""
    kept = ("rule", "bed", "outcome", "outcome_30m", "outcome_60m_alone", "limit", "note")
    return {
        **{k: v for k, v in judged.items() if k in kept},
        "value": None,
        "withheld": "this bed holds AW3D30 heights; built before that licence was accepted",
    }


def judge_cases(junit: Path) -> list[dict[str, Any]]:
    """R5a, R7a to R7g: read from the pytest report of tests/unit/models/test_runout_bed.py."""
    groups: dict[str, list[tuple[str, str]]] = {}
    for case in ElementTree.parse(junit).getroot().iter("testcase"):
        name = case.attrib["name"]
        if "test_runout_bed" not in case.attrib["classname"] or not name.startswith("test_r"):
            continue
        token = name.split("_")[1]
        rid = "R" + token[1:]
        state = "pass"
        if case.find("skipped") is not None or case.find("failure") is not None:
            state = "fail"  # the only skips in that file are strict expected failures
        groups.setdefault(rid, []).append((name, state))
    out = []
    for rid in (
        "R5a",
        "R7a",
        "R7b",
        "R7c",
        "R7d",
        "R7e",
        "R7f",
        "R7g",
        "R7h",
        "R9",
        "R10",
        "R12",
        "R13",
        "R14",
    ):
        cases = groups[rid]
        failed = [n for n, s in cases if s == "fail"]
        out.append(
            rule(
                f"{rid} (idealised)",
                None,
                not failed,
                f"{len(cases) - len(failed)} of {len(cases)} cases",
                "all cases",
                failed_cases=failed,
            )
        )
    return out


def write_table(t: corridor_bed.CorridorTerrain, path: Path) -> dict[str, Any]:
    """The alteration table as a gzipped CSV with a fixed timestamp, so the hash is stable."""
    assert t.bed is not None
    grid, table = t.grid, t.bed.alterations
    names = list(table.dtype.names or ())
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow([*names[:2], "x_m", "y_m", *names[2:]])
    digits = {"chainage_m": 0, "offset_m": 0, "error_m": 2}
    for row in table.tolist():
        cells = [
            round(v, digits.get(k, 3)) if isinstance(v, float) else v
            for k, v in zip(names, row, strict=True)
        ]
        x = grid.x_min + grid.resolution_m * (row[1] + 0.5)
        y = grid.y_max - grid.resolution_m * (row[0] + 0.5)
        writer.writerow([*cells[:2], x, y, *cells[2:]])
    path.write_bytes(gzip.compress(text.getvalue().encode(), 9, mtime=0))
    return {"file": path.name, "rows": len(table), "sha256": sha256_of_file(path)}


def river_profile(args: argparse.Namespace, path: Path) -> list[dict[str, Any]]:
    """Mean thalweg elevation per kilometre, for today and the committed beds, kept basins full."""
    columns: dict[str, np.ndarray] = {}
    for name in ("today", *COMMITTED):
        t = load_terrain(args, name, 60.0)
        z = np.asarray(t.elevation if t.bed is None else t.bed.spill_surface, np.float64)
        ch = np.asarray(t.chainage_m, np.float64)
        inside = t.domain_mask if t.bed is None else t.domain_mask & ~t.bed.extension_mask
        p = trace(z, inside, t.outflow_mask, ch)
        km = (ch[p[:, 0], p[:, 1]] // 1000).astype(int)
        along = z[p[:, 0], p[:, 1]]
        flat = np.append(-np.diff(along) <= FLAT_M, False)
        number = np.maximum(np.bincount(km, minlength=100), 1)
        columns[name] = np.bincount(km, along, minlength=100)[:100] / number[:100]
        columns[f"{name}_flat_fraction"] = np.bincount(km, flat, minlength=100)[:100] / number[:100]
        if name == "today":
            ground = np.asarray(t.elevation_raw, np.float64)[p[:, 0], p[:, 1]]
            columns["raw_under_todays_path"] = (
                np.bincount(km, ground, minlength=100)[:100] / number[:100]
            )
    rows = [
        {"km": k, **{name: round(float(v[k]), 3) for name, v in columns.items()}}
        for k in range(2, 100)
    ]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def stage_compile(args: argparse.Namespace) -> None:
    reports = args.repo / "reports" / "runout_bed"
    diag = json.loads((args.work / "diagnose.json").read_text())
    release = {r: json.loads((args.work / f"release_{r}.json").read_text()) for r in (60, 30)}
    beds = {
        b: {r: json.loads((args.work / f"bed_{b}_{r}.json").read_text()) for r in (60, 30)}
        for b in BED_IDS
    }
    r0 = judge_r0(diag)
    rules = [
        rule(
            "R0",
            None,
            r0["outcome"],
            f"{sum(r['within_1pct'] for r in r0['figures'])} of {len(r0['figures'])} figures",
            "within 1 %",
        )
    ]
    for b in BED_IDS:
        rules += judge_bed(args, b, beds[b], diag, release)
    rules += judge_cases(args.junit)
    sha = diag["today_sha256"]
    rules.append(
        rule(
            "R8a",
            None,
            all(sha[str(int(k))].startswith(v) for k, v in TODAY_SHA256.items()),
            sha,
            "elevation hashes of DESIGN.md",
        )
    )
    changed = subprocess.run(
        ["git", "-C", str(args.repo), "diff", "--stat", BASE, "--", "reports/runout"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    rules.append(
        rule(
            "R8b",
            None,
            changed == "",
            changed or "no file changed",
            f"reports/runout as at commit {BASE} of main",
        )
    )
    tables = {}
    for b in COMMITTED:
        tables[b] = write_table(load_terrain(args, b, 60.0), reports / f"altered_{b}_60m.csv.gz")
    river_profile(args, reports / "profile_60m.csv")
    detail: dict[str, Any] = {}
    for b in BED_IDS:
        if b == WITHHELD:
            detail[b] = {"withheld": "every number; the outcomes are under `rules`"}
            continue
        entry: dict[str, Any] = {"refinement": refinement(args, b, beds[b][60], beds[b][30])}
        for r in (60, 30):
            x = beds[b][r]
            built = load_terrain(args, b, r).bed
            assert built is not None
            x["by_reach"] = by_reach(built.alterations, r * r)
            entry[f"{r}m"] = {
                k: x[k]
                for k in (
                    "summary",
                    "R1_eight",
                    "R1_face",
                    "R1cd",
                    "R3",
                    "R4",
                    "R7h",
                    "R9",
                    "R10",
                    "R12",
                    "corner_links",
                    "by_reach",
                )
            }
            if "R14" in x:
                entry[f"{r}m"]["R14"] = x["R14"]
            entry[f"{r}m"]["R2"] = {k: v for k, v in x["R2"].items() if k != "structures"}
            z = np.load(args.work / f"profile_{b}_{r}.npz")["z"]
            entry[f"{r}m"]["R4"]["at_most_1cm"] = int((-np.diff(z) <= 0.01).sum())
            entry[f"{r}m"]["R4"]["at_most_5cm"] = int((-np.diff(z) <= 0.05).sum())
            entry[f"{r}m"]["slope_windows"] = slope_windows(args, b, r)
            if b not in OPTICAL and r == 60:
                entry["60m"]["depressions_cut_over_14m_or_filled_over_10m"] = [
                    d for d in x["depressions"] if d["max_cut_m"] > 14 or d["max_fill_m"] > 10
                ]
                entry["60m"]["depressions_present_in_every_source"] = [
                    d for d in x["depressions"] if d["evidence"] == bedlib.EVIDENCED
                ]
        entry["assumptions"] = beds[b][60]["assumptions"]
        if b == "glo-breach":
            entry["ponds_left_by_the_limits_60m"] = json.loads(
                (args.work / f"limits_{b}_60.json").read_text()
            )
        detail[b] = entry
    before = json.loads((reports / "results.json").read_text())
    short: dict[str, Any] = {}
    short_version = before.get("short_runs_solver_version", before["solver_version"])
    made = [b for b in ("today", *BED_IDS) if b != WITHHELD and b not in NO_SHORT_RUN]
    if all((args.work / f"short_{b}.json").exists() for b in made):
        short = {b: json.loads((args.work / f"short_{b}.json").read_text()) for b in made}
        short_version = SOLVER_VERSION
    else:
        short = {b: before["short_runs"][b] for b in made}
    for b in NO_SHORT_RUN:
        short[b] = {"not_run": "the owner allowed no run of the solver on the corridor"}
    for r in release.values():
        r.pop(WITHHELD)
    doc = {
        "generator": "scripts/runout_bed_report.py",
        "design": "reports/runout_bed/DESIGN.md",
        "design_note": "judged after Amendment 4; the first beds' results are in git at da4d720, "
        "the second build's at dfb518a",
        "judged_at_resolution_m": 60.0,
        "dem_sha256": corridor_bed.find_corridor_dem(args.repo, path=args.dem)[1],
        "solver_version": SOLVER_VERSION,
        "short_runs_solver_version": short_version,
        "spec": {b: asdict(bedlib.BEDS[b]) for b in BED_IDS},
        "counts": {
            o: sum(r["outcome"] == o for r in rules) for o in ("pass", "fail", "not_evaluated")
        },
        "rules": rules,
        "r0_figures": r0["figures"],
        "diagnosis": diag,
        "beds": detail,
        "structures": beds["glo-breach"][60]["R2"]["structures"],
        "release": release,
        "short_runs": short,
        "altered_cell_tables": tables,
        "withheld": "Bed multi-source: altered cells, per-depression records and profile are not "
        "committed, because they were built before the AW3D30 licence was accepted. The evidence "
        "class of a depression (all beds) compares pond depths in GLO-30, SRTM and AW3D30; the "
        "class is committed here, and the depths for 33 ponds are in DESIGN.md section 2. Floor "
        "statistics from AW3D30 are committed as well. Bed lower-of-two: every number; only its "
        "outcomes are given here. comparison.json has some of its totals, published after the "
        "licence was accepted on 27 December 2026.",
    }
    (reports / "results.json").write_text(json.dumps(doc, indent=1, sort_keys=False) + "\n")
    for r in rules:
        say(
            r["rule"],
            r["bed"] or "-",
            r["outcome"],
            r["value"],
            "|",
            r["limit"],
            "|",
            r.get("value_30m"),
            r.get("outcome_30m"),
        )
    say(doc["counts"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "stage", choices=("layers", "diagnose", "bed", "limits", "release", "short", "compile")
    )
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, required=True, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, required=True, help="scratch directory")
    parser.add_argument("--bed", choices=("today", *BED_IDS), default="glo-breach")
    parser.add_argument("--res", type=float, default=60.0)
    parser.add_argument("--window", choices=("corridor", "aoi"), default="aoi")
    parser.add_argument("--junit", type=Path, help="pytest --junitxml of test_runout_bed.py")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    getattr(sys.modules[__name__], f"stage_{args.stage}")(args)


if __name__ == "__main__":
    main()
