"""Finer elevation models against the river beds: coverage, readings and verdicts.

`reports/bed_evidence/PLAN.md` fixes every rule used here; it was committed before any height of
a finer model was read. Stages:

    register   do the preview pictures lie where their outlines say? Against GLO-30's shading
    beds       the floor profiles of today's bed, `patch-breach` and `lower-of-two`, read from
               the repository's unchanged code, with their fingerprints checked; and the places
               that are judged, from the beds alone
    coverage   where each 8 m file has data at all, from its preview picture (no heights)
    heights    tie each held 8 m window on open ground, read floors, judge each place.
               With no window held it writes `null` with the reason
    results    one `results.json`

    uv run python scripts/bed_evidence_report.py register --dem <GLO-30 crop>
    uv run python scripts/bed_evidence_report.py beds --dem <GLO-30 crop> --work <scratch>

`beds` and `heights` need `scripts/runout_bed_report.py layers` for 60 and 30 m in the same
`--work`. No bed is changed or built anew, no flow model is run, and nothing here reads an arrival
time or a reach.

**`heights` has never read a real 8 m window:** none can be had without a login. Its rules are
tested on made-up ground only (`tests/unit/test_bed_evidence_report.py`).

Elevation data of `lower-of-two`: ALOS World 3D-30m (AW3D30) v3.2, original data provided by JAXA.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
import warnings
from collections import defaultdict
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

AOI = "lhende-khola-trishuli"
EPSG = 32645
RAW = "data/raw/bed_evidence"
OUT = "reports/bed_evidence"
MOSAIC_CRS = "+proj=aea +lat_1=25 +lat_2=47 +lat_0=36 +lon_0=85 +x_0=0 +y_0=0 +datum=WGS84 +units=m"
"""The mosaics' own projection, as their NSIDC user guide gives it (Table 2)."""

BELT_M = 90.0
BIN_M = 60.0
BINS = 1667
LIMIT_M = 15.0
AGREE_M = 5.0
ERROR_M = 14.1
MERGE_M = 180.0
SUPPORT_NEIGHBOURS = 2
"""PLAN.md Amendment 1: two, not three. A floor one cell wide has only two close neighbours."""
SUPPORT_M = 3.0
SEEN_NEAR_M = 24.0
INNER_M = 30.0
INNER_SHARE = 0.8
BELT_SHARE = 0.9
"""PLAN.md Amendment 2: a gap anywhere in the belt may hide the channel."""
RUN_BINS = 5
HOLE_BINS = 3
ABOVE_BINS = 10
"""600 m: how far up the river of a place or a rise the floor is looked at (Amendment 3)."""
WIDTH_SLICE_M = 20.0
WIDTH_UP_M = 10.0
NARROWER = 0.8
LEVEL_SHARE = 0.25
FLAT_BINS = 4
FLAT_M = 2.5
"""PLAN.md Amendment 3: level water is four pieces in a row within 2.5 m, not two within 0.5 m."""
SIDE_RISE_M = 3.0
COARSE_M = 30.0
COARSE_SHARE = 0.75
COPY_SPREAD_M = 0.5
COPY_CELLS = 100
TIE_A_MIN = 30
TIE_B_MIN = 60
"""PLAN.md Amendment 3: 60 cells, not 200, spread over at least 3 km of river."""
SHIFT_MAX_M = 30.0
SPREAD_MAX_M = 5.0
SIDEWAYS_MAX_M = 16.0
CROSS_CHECK_M = 3.0
OPEN_OFF_RIVER_M = 300.0
OPEN_BELOW_M = 3800.0
PREVIEW_NEAR_M = 250.0
HAS_DATA_SHARE = 0.5
"""A file "has data" at a place if half of its preview pixels near the river are not gaps. This
summary figure was chosen after the plan; the plan asks only for the shares, which are all given."""
BARRIERS_KM = (5.7, 11.1, 11.9, 15.2, 24.3, 35.1, 36.3, 38.8, 42.3)
DECIDING = ((12.3, 14.2), (17.1, 18.3), (21.9, 23.2), (50.7, 51.3))
BEDS = ("patch-breach", "lower-of-two")
GRIDS = (60, 30)


def say(*parts: Any) -> None:
    print(" ".join(str(p) for p in parts), flush=True)


def script(repo: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        f"{name}_for_bed_evidence", repo / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="") as handle:
        if rows:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def spread(values: np.ndarray) -> float:
    """1.4826 times the median absolute deviation."""
    return float(1.4826 * np.median(np.abs(values - np.median(values))))


# --- the rules of the plan, as plain functions ----------------------------------------------------


def supported(z: np.ndarray) -> np.ndarray:
    """Cells with at least 2 of 8 neighbours valid and within 3 m of them (PLAN Amendment 1)."""
    padded = np.pad(z, 1, constant_values=np.nan)
    count = np.zeros(z.shape, dtype=np.int64)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr or dc:
                other = padded[1 + dr : 1 + dr + z.shape[0], 1 + dc : 1 + dc + z.shape[1]]
                with np.errstate(invalid="ignore"):
                    count += np.abs(other - z) <= SUPPORT_M
    return np.isfinite(z) & (count >= SUPPORT_NEIGHBOURS)


def coarse_floor(
    z: np.ndarray, col: np.ndarray, row: np.ndarray, full: float
) -> dict[tuple[int, int], float]:
    """The unit averaged to 30 m cells: mean of the fine cells under each, if enough are valid.

    `col`, `row` number the 30 m cell each fine cell falls in; `full` is how many fine cells a
    30 m cell holds.
    """
    total: dict[tuple[int, int], list[float]] = defaultdict(list)
    ok = supported(z)  # Amendment 2: a lone wrong cell must not pull a 30 m mean down
    for c, r, value in zip(col[ok], row[ok], z[ok], strict=True):
        total[(int(c), int(r))].append(float(value))
    need = COARSE_SHARE * full
    return {key: float(np.mean(v)) for key, v in total.items() if len(v) >= need}


def floor_width(z: np.ndarray, s: np.ndarray, cell_m: float) -> float:
    """How wide the valley is 10 m above its floor: the middle of slices of 20 m of river."""
    wide = []
    for k in np.unique(s // WIDTH_SLICE_M):
        here = z[s // WIDTH_SLICE_M == k]
        if here.size:
            wide.append(float((here <= here.min() + WIDTH_UP_M).sum()) * cell_m**2 / WIDTH_SLICE_M)
    return float(np.median(wide))


def read_bins(
    z: np.ndarray,
    s: np.ndarray,
    n: np.ndarray,
    cell_m: float,
    coarse: list[tuple[float, float, float]] | None = None,
) -> list[dict[str, Any]]:
    """One unit's floor reading per 60 m of river (PLAN section 6).

    `z` holds heights above EGM2008 with NaN in gaps; `s` and `n` are each cell's distance along
    the river and offset from it. `coarse` lists the unit's 30 m means as (s, n, height).
    """
    good = supported(z)
    finite = np.isfinite(z)
    bins = np.where(np.isfinite(s), np.floor(s / BIN_M), -1).astype(np.int64)
    reach = round(SEEN_NEAR_M / cell_m)
    coarse_low: dict[int, float] = {}
    for cs, cn, cz in coarse or []:
        if abs(cn) < BELT_M and np.isfinite(cs):
            b = int(cs // BIN_M)
            coarse_low[b] = min(coarse_low.get(b, np.inf), cz)
    out = []
    for b in np.unique(bins[(bins >= 0) & (np.abs(n) < BELT_M)]):
        here = (bins == b) & (np.abs(n) < BELT_M)
        pick = here & good
        if not pick.any():
            continue
        flat = np.flatnonzero(pick)
        low = flat[np.argmin(z.ravel()[flat])]
        r, c = np.unravel_index(low, z.shape)
        fine = float(z[r, c])
        around = finite[max(0, r - reach) : r + reach + 1, max(0, c - reach) : c + reach + 1]
        whole = around.size == (2 * reach + 1) ** 2 and bool(around.all())
        inner = here & (np.abs(n) < INNER_M)
        inner_share = float(finite[inner].mean()) if inner.any() else 0.0
        belt_share = float(finite[here].mean())
        higher = here & finite & (z >= fine + SIDE_RISE_M)
        both = bool((higher & (n < n[r, c])).any() and (higher & (n > n[r, c])).any())
        out.append(
            {
                "bin": int(b),
                "km": round((b + 0.5) * BIN_M / 1000.0, 3),
                "fine": round(fine, 2),
                "coarse": round(coarse_low[int(b)], 2) if int(b) in coarse_low else None,
                "offset_m": round(float(n[r, c]), 1),
                "width_m": round(floor_width(z[pick], s[pick], cell_m), 1),
                "inner_share": round(inner_share, 2),
                "belt_share": round(belt_share, 2),
                "seen": bool(
                    whole and inner_share >= INNER_SHARE and belt_share >= BELT_SHARE and both
                ),
            }
        )
    return out


def judge_bin(reading: dict[str, Any], bed: float, unit_spread: float) -> str | None:
    """`too_high`, `too_deep`, `within`, or None where the reading cannot say (PLAN section 6)."""
    coarse, fine, seen = reading["coarse"], reading["fine"], reading["seen"]
    if coarse is not None and bed - coarse > LIMIT_M:
        return "too_high"
    if seen and fine - bed > LIMIT_M + 3.0 * unit_spread:
        return "too_deep"
    if seen and coarse is not None:
        return "within"
    return None


def needed_bins(place_bins: int) -> int:
    """A witness needs a reading in half the bins of a place, and in 3 where it has 6 or more.

    Amendment 2: half the bins for every place. The plan's 3 let two days that read 180 m each,
    kilometres apart, speak for a stretch of 7 km.
    """
    return max(3 if place_bins >= 6 else 1, -(-place_bins // 2))


def has_run(rows: list[dict[str, Any]], marks: list[bool]) -> bool:
    """Whether `RUN_BINS` neighbouring bins in a row are all marked (Amendment 2)."""
    marked = {r["bin"] for r, m in zip(rows, marks, strict=True) if m}
    return any(all(b + k in marked for k in range(RUN_BINS)) for b in marked)


def witness(
    readings: list[dict[str, Any]], floor: np.ndarray, first: int, last: int, unit_spread: float
) -> dict[str, Any] | None:
    """One unit's value for one bed at a place covering bins `first` to `last` (PLAN section 7)."""
    rows = [r for r in readings if first <= r["bin"] <= last and np.isfinite(floor[r["bin"]])]
    need = needed_bins(last - first + 1)
    if len(rows) < need:
        return None
    high = [floor[r["bin"]] - r["coarse"] for r in rows if r["coarse"] is not None]
    seen = [r for r in rows if r["seen"]]
    deep = [r["fine"] - floor[r["bin"]] for r in seen]
    seen_high = [floor[r["bin"]] - r["coarse"] for r in seen if r["coarse"] is not None]
    out: dict[str, Any] = {
        "bins": len(rows),
        "seen_bins": len(seen),
        "bed_minus_coarse_m": round(float(np.median(high)), 1) if len(high) >= need else None,
        "fine_minus_bed_m": round(float(np.median(deep)), 1) if len(deep) >= need else None,
    }
    each = [judge_bin(r, float(floor[r["bin"]]), unit_spread) for r in rows]
    value = out["bed_minus_coarse_m"]
    out["too_high"] = (value is not None and value > LIMIT_M) or has_run(
        rows, [e == "too_high" for e in each]
    )
    depth = out["fine_minus_bed_m"]
    out["too_deep"] = (depth is not None and depth > LIMIT_M + 3.0 * unit_spread) or has_run(
        rows, [e == "too_deep" for e in each]
    )
    out["within"] = bool(
        len(seen_high) >= need
        and float(np.median(seen_high)) <= LIMIT_M
        and not out["too_deep"]
        and not out["too_high"]
    )
    return out


def one_per_day(found: dict[str, dict[str, Any]], days: dict[str, str | None]) -> dict[str, Any]:
    """Witnesses by day: strips of one day are one witness, and a mosaic only stands in alone."""
    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for unit, value in found.items():
        day = days[unit]
        if day is not None:
            by_day[day].append(value)
    if not by_day:
        alone = [v for u, v in found.items() if days[u] is None]
        return {"mosaic": alone[0]} if alone else {}
    merged = {}
    for day, values in by_day.items():
        merged[day] = {
            key: any(v[key] for v in values) for key in ("too_high", "too_deep", "within")
        }
        merged[day]["seen_bins"] = max(v["seen_bins"] for v in values)
    return merged


def snow_free(day: str) -> bool:
    """June to November. Amendment 3: avalanche snow, and the slides of spring 2015, can lie
    across a stream from December to May."""
    return str(day)[5:7] in ("06", "07", "08", "09", "10", "11")


def verdict_bed(by_day: dict[str, Any]) -> tuple[str | None, str]:
    """The finding for a bed at a place, and the reason where there is none (PLAN section 8)."""
    if not by_day:
        return None, "no unit has a reading here"
    if set(by_day) == {"mosaic"}:
        return None, "only a mosaic or a scan, which has no day and is one witness"
    seen_within = [d for d, v in by_day.items() if v["within"]]
    high = [d for d, v in by_day.items() if v["too_high"]]
    deep = [d for d, v in by_day.items() if v["too_deep"]]
    if high and deep:
        return None, "the witnesses disagree: too high on one day and too deep on another"
    if len(high) >= 2 and not seen_within:
        return "against: too high", ""
    if len(deep) >= 2 and not seen_within:
        if not any(snow_free(d) for d in deep):
            return None, "too deep on days from December to May only: it may be snow or debris"
        return "against: too deep", ""
    if len(seen_within) >= 2 and not high and not deep:
        return "agrees", ""
    if len(by_day) == 1:
        return None, "one day only"
    if (high or deep) and seen_within:
        return None, "the witnesses disagree"
    return None, "too few witnesses saw the floor"


def climbs_out_of_a_hole(
    readings: list[dict[str, Any]], foot: dict[str, Any], climb: float
) -> bool:
    """Whether a rise starts from a hole and not from ordinary river floor (Amendment 3).

    Up the river of a wall the floor comes down gently. A wrong match has an edge: somewhere in
    the 600 m above the foot the floor drops by half the rise or more within 180 m. With nothing
    seen just above the foot nobody knows, and the rise is not believed either.
    """
    seen = {r["bin"]: r["fine"] for r in readings if r["seen"]}
    foot_bin = foot["bin"]
    if not any(foot_bin - k in seen for k in range(1, HOLE_BINS + 1)):
        return True
    return any(
        seen[b - k] - seen[b] >= 0.5 * climb
        for b in range(foot_bin - ABOVE_BINS, foot_bin + 1)
        for k in range(1, HOLE_BINS + 1)
        if b in seen and b - k in seen
    )


def in_holes(readings: list[dict[str, Any]]) -> set[int]:
    """Pieces that lie in a hole of the model: 15 m or more below the floor further down the
    river, within 600 m, and entered over an edge. They say nothing about a bed."""

    def trapped(rows: list[dict[str, Any]]) -> set[int]:
        out = set()
        for r in rows:
            later = [q["fine"] for q in rows if 0 < q["bin"] - r["bin"] <= ABOVE_BINS]
            climb = max(later, default=-np.inf) - r["fine"]
            if climb >= LIMIT_M and climbs_out_of_a_hole(rows, r, climb):
                out.add(int(r["bin"]))
        return out

    seen = {r["bin"] for r in readings if r["seen"]}
    every = trapped([{**r, "seen": True} for r in readings])
    return trapped([r for r in readings if r["seen"]]) | (every - seen)


def level_water(rows: list[dict[str, Any]]) -> bool:
    """Whether the floor lies level somewhere, as a lake behind a dam does (Amendment 3).

    Either 240 m within 2.5 m, or any stretch that falls by less than a quarter of what the
    river falls there on the whole, where that is 5 m short or more.
    """
    if len(rows) < 2 or rows[-1]["bin"] == rows[0]["bin"]:
        return False
    fall = (rows[0]["fine"] - rows[-1]["fine"]) / (rows[-1]["bin"] - rows[0]["bin"])
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            steps = b["bin"] - a["bin"]
            part = [r["fine"] for r in rows if a["bin"] <= r["bin"] <= b["bin"]]
            if steps >= FLAT_BINS - 1 and max(part) - min(part) < FLAT_M:
                return True
            usual, found = fall * steps, a["fine"] - b["fine"]
            if found <= LEVEL_SHARE * usual and usual - found >= AGREE_M:
                return True
    return False


def rise(readings: list[dict[str, Any]], first: int, last: int) -> dict[str, Any]:
    """How far the seen floor climbs going down the river within a place (PLAN section 8)."""
    rows = sorted(
        (r for r in readings if first <= r["bin"] <= last and r["seen"]), key=lambda r: r["bin"]
    )
    have = {r["bin"] for r in rows}
    total = last - first + 1
    missing = [b for b in range(first, last + 1) if b not in have]
    pair = any(b + 1 in missing for b in missing)
    upstream = sorted(
        (r for r in readings if first - ABOVE_BINS <= r["bin"] < first and r["seen"]),
        key=lambda r: r["bin"],
    )
    climb, low = 0.0, None
    foot = top = None
    for r in rows:
        if low is None or r["fine"] < low["fine"]:
            low = r
        if r["fine"] - low["fine"] > climb:
            climb, foot, top = r["fine"] - low["fine"], low, r
    narrower = (
        foot is not None
        and top is not None
        and top.get("width_m") is not None
        and foot.get("width_m") is not None
        and top["width_m"] < NARROWER * foot["width_m"]
    )
    return {
        "seen_bins": len(rows),
        "enough": len(rows) >= needed_bins(total),
        "level_water": level_water([*upstream, *rows]),
        "above_seen": len(upstream) >= 0.5 * min(ABOVE_BINS, first),
        "valley_narrows": narrower,
        "from_a_hole": foot is not None and climbs_out_of_a_hole(readings, foot, climb),
        "bins": total,
        "right_through": len(rows) >= 0.8 * total and not pair,
        "rise_m": round(float(climb), 1) if rows else None,
    }


def verdict_barrier(
    units: dict[str, dict[str, Any]], days: dict[str, str | None]
) -> tuple[str, str]:
    """`false`, `real` or `unknown` with its reason, from each unit's rise (PLAN section 8)."""
    dated = {
        u: v
        for u, v in units.items()
        if days[u] is not None and v["rise_m"] is not None and v["enough"]
    }
    if not dated:
        return "unknown", "no strip saw the floor here"
    flat = {days[u] for u, v in dated.items() if v["right_through"] and v["rise_m"] <= AGREE_M}
    steep = {days[u] for u, v in dated.items() if v["rise_m"] >= LIMIT_M}
    if flat and any(v["level_water"] for v in dated.values()):
        return "unknown", "level water: it may be a lake behind a real dam, which shows no rise"
    if len(flat) >= 2 and not steep:
        clear = {days[u] for u, v in dated.items() if days[u] in flat and v["above_seen"]}
        if len(clear) < 2:
            return "unknown", "the river above was not seen: a lake behind a real dam may lie there"
        return "false", ""
    believed = {
        days[u]
        for u, v in dated.items()
        if v["rise_m"] >= LIMIT_M and not v["from_a_hole"] and not v["valley_narrows"]
    }
    if steep and not flat and not believed and any(v["valley_narrows"] for v in dated.values()):
        return "unknown", "the floor rises where the valley narrows: smoothing may have raised it"
    if steep and not flat and not believed:
        return "unknown", "the rise starts from a hole in the model, not from the river's floor"
    years = {str(d)[:4] for d in believed}
    winter_only = bool(believed) and not any(snow_free(str(d)) for d in believed)
    if len(years) >= 2 and not flat and not winter_only:
        return "real", ""
    if steep and flat:
        return "unknown", "the witnesses disagree: the valley may have changed between them"
    if winter_only:
        return "unknown", "a rise on days from December to May only: it may be snow or debris"
    if steep:
        return "unknown", "a rise in one year only"
    if flat:
        return "unknown", "the floor falls through on one day only"
    return "unknown", "a rise between 5 and 15 m, or gaps at the river"


def stretches(flag: np.ndarray) -> list[tuple[int, int]]:
    """Runs of flagged bins, merged when less than 180 m apart, each at least 180 m long."""
    gap = int(MERGE_M / BIN_M)
    idx = np.flatnonzero(flag)
    out: list[list[int]] = []
    for i in idx:
        if out and i - out[-1][1] <= gap:
            out[-1][1] = int(i)
        else:
            out.append([int(i), int(i)])
    grown = []
    for first, last in out:
        while last - first + 1 < gap:
            first, last = max(0, first - 1), min(len(flag) - 1, last + 1)
        grown.append((first, last))
    return grown


def tie(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """The unit's vertical shift from its differences to the laser (a) and the radar (b)."""
    out: dict[str, Any] = {
        "laser_points": int(a.size),
        "radar_cells": int(b.size),
        "laser_median_m": round(float(np.median(a)), 2) if a.size else None,
        "radar_median_m": round(float(np.median(b)), 2) if b.size else None,
    }
    if a.size >= TIE_A_MIN:
        used, by = a, "laser"
    elif b.size >= TIE_B_MIN:
        used, by = b, "radar"
    else:
        return {**out, "tied": False, "why": "too little open ground: not tied"}
    shift = float(np.median(used))
    width = spread(used)
    out.update(tied_by=by, shift_m=round(shift, 2), spread_m=round(width, 2))
    if abs(shift) > SHIFT_MAX_M:
        return {**out, "tied": False, "stop": True, "why": "shift over 30 m: a reference mixed up?"}
    if width > SPREAD_MAX_M:
        return {**out, "tied": False, "why": "spread over 5 m after the shift"}
    cross = None
    if by == "laser" and b.size >= TIE_B_MIN:
        cross = round(float(np.median(b)) - shift, 2)
    return {
        **out,
        "tied": True,
        "radar_minus_laser_m": cross,
        "marked": cross is not None and abs(cross) > CROSS_CHECK_M,
    }


# --- previews -------------------------------------------------------------------------------------


def shading(z: np.ndarray, cell_m: float) -> np.ndarray:
    """Shaded relief lit from the north-west at 45 degrees; rows run south."""
    d_row, d_col = np.gradient(z, cell_m)
    east, north = d_col, -d_row
    norm = np.sqrt(east**2 + north**2 + 1.0)
    return (0.5 * east - 0.5 * north + np.sqrt(0.5)) / norm


def preview_grid(entry: dict[str, Any]) -> tuple[Any, Any, np.ndarray]:
    """A preview's projection, its affine transform from the file's outline, and its pixels."""
    import rasterio
    from pyproj import CRS, Transformer
    from rasterio.transform import from_bounds

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # a plain picture carries no georeference: that is known
        with rasterio.open(entry["preview_path"]) as src:
            pixels = src.read(1)
    crs = CRS.from_string(MOSAIC_CRS) if entry["day"] is None else CRS.from_epsg(EPSG)
    values = [float(v) for v in entry["outline_lat_lon"].split()]
    x, y = Transformer.from_crs(4326, crs, always_xy=True).transform(values[1::2], values[0::2])
    transform = from_bounds(min(x), min(y), max(x), max(y), pixels.shape[1], pixels.shape[0])
    return crs, transform, pixels


def held_previews(repo: Path) -> list[dict[str, Any]]:
    files = json.loads((repo / OUT / "files.json").read_text())
    out = []
    for f in files:
        if f["preview"] and (repo / f["preview"]).exists():
            out.append({**f, "preview_path": str(repo / f["preview"])})
    return out


def stage_register(args: argparse.Namespace) -> None:
    """Each preview against GLO-30's own shading: which shift of whole pixels fits best?"""
    import rasterio
    from rasterio.warp import Resampling, reproject

    repo: Path = args.repo
    with rasterio.open(args.dem / "glo30_crop.tif" if args.dem.is_dir() else args.dem) as src:
        dem, dem_transform, dem_crs = src.read(1).astype(np.float64), src.transform, src.crs
    rows = []
    for entry in held_previews(repo):
        crs, transform, pixels = preview_grid(entry)
        ground = np.full(pixels.shape, np.nan)
        reproject(
            dem, ground, src_transform=dem_transform, src_crs=dem_crs, dst_transform=transform,
            dst_crs=crs, resampling=Resampling.average, dst_nodata=np.nan,
        )  # fmt: skip
        shade = shading(ground, abs(transform.a))
        best: tuple[float, int, int] = (-2.0, 0, 0)
        at_zero = None
        for dr in range(-4, 5):
            for dc in range(-4, 5):
                moved = np.roll(pixels, (dr, dc), axis=(0, 1)).astype(np.float64)
                ok = (moved > 0) & np.isfinite(shade)
                if ok.sum() < 500:
                    continue
                r = float(np.corrcoef(moved[ok], shade[ok])[0, 1])
                if dr == 0 and dc == 0:
                    at_zero = r
                if r > best[0]:
                    best = (r, dr, dc)
        rows.append(
            {
                "file": entry["file"],
                "pixel_m": round(abs(transform.a), 1),
                "correlation_as_laid": None if at_zero is None else round(at_zero, 3),
                "best_correlation": round(best[0], 3) if best[0] > -2 else None,
                "best_shift_pixels_rows_cols": [best[1], best[2]] if best[0] > -2 else None,
                "share_of_pixels_that_are_0": round(float((pixels == 0).mean()), 3),
                "share_of_pixels_that_are_1_to_3": round(
                    float(((pixels >= 1) & (pixels <= 3)).mean()), 4
                ),
            }
        )
        say(rows[-1])
    (repo / OUT / "preview_check.json").write_text(json.dumps(rows, indent=1) + "\n")


def stage_coverage(args: argparse.Namespace) -> None:
    """Per judged place and per file: the share of preview pixels near the river with data."""
    from pyproj import Transformer
    from scipy.spatial import cKDTree

    from serac.models.runout.corridor import load_frame

    repo: Path = args.repo
    frame = load_frame(repo / "data" / "aoi" / AOI, EPSG)
    tree = cKDTree(np.asarray(frame.points))
    places = json.loads((repo / OUT / "places.json").read_text())["places"]
    check = {r["file"]: r for r in json.loads((repo / OUT / "preview_check.json").read_text())}
    per_file = []
    by_km: dict[int, dict[str, Any]] = {
        k: {"km": k, "mosaic_share": None, "strips": 0, "days": set()} for k in range(100)
    }
    for entry in held_previews(repo):
        crs, transform, pixels = preview_grid(entry)
        rr, cc = np.indices(pixels.shape)
        x = transform.c + transform.a * (cc + 0.5)
        y = transform.f + transform.e * (rr + 0.5)
        ux, uy = Transformer.from_crs(crs, EPSG, always_xy=True).transform(x.ravel(), y.ravel())
        dist, _ = tree.query(np.column_stack([ux, uy]), distance_upper_bound=PREVIEW_NEAR_M + 30.0)
        near = np.flatnonzero(np.isfinite(dist))
        s, n = frame.inverse(np.asarray(ux)[near], np.asarray(uy)[near])
        keep = np.abs(n) <= PREVIEW_NEAR_M
        s, data = np.asarray(s)[keep], pixels.ravel()[near][keep] > 0
        shifted = check[entry["file"]]["best_shift_pixels_rows_cols"] not in ([0, 0], None)
        row = {
            "file": entry["file"],
            "day": entry["day"],
            "pixel_m": round(abs(transform.a), 1),
            "laid_as_outline_says": not shifted,
            "places": {},
        }
        for p in places:
            inside = (s >= p["km_from"] * 1000.0) & (s <= p["km_to"] * 1000.0)
            if inside.sum():
                row["places"][p["id"]] = {
                    "pixels": int(inside.sum()),
                    "share_with_data": round(float(data[inside].mean()), 2),
                }
        for k in range(100):
            inside = (s >= k * 1000.0) & (s < (k + 1) * 1000.0)
            if not inside.sum():
                continue
            share = float(data[inside].mean())
            if entry["day"] is None:
                by_km[k]["mosaic_share"] = round(share, 2)
            elif share >= HAS_DATA_SHARE:
                by_km[k]["strips"] += 1
                by_km[k]["days"].add(entry["day"])
        per_file.append(row)
    table = []
    for p in places:
        strips = [
            (f["day"], f["places"][p["id"]]["share_with_data"])
            for f in per_file
            if f["day"] is not None and p["id"] in f["places"]
        ]
        mosaic = [
            f["places"][p["id"]]["share_with_data"]
            for f in per_file
            if f["day"] is None and p["id"] in f["places"]
        ]
        days = sorted({d for d, share in strips if share >= HAS_DATA_SHARE})
        table.append(
            {
                "id": p["id"],
                "kind": p["kind"],
                "km_from": p["km_from"],
                "km_to": p["km_to"],
                "mosaic_share_with_data": max(mosaic) if mosaic else None,
                "strips_reaching": len(strips),
                "strips_with_data": sum(share >= HAS_DATA_SHARE for _, share in strips),
                "days_with_data": days,
                "days_with_any_data": sorted({d for d, share in strips if share > 0}),
                "years_with_data": sorted({d[:4] for d in days}),
            }
        )
    out = {
        "what": "Where the 8 m files have data at all near the river, from their public preview "
        "pictures. A preview holds no height. A pixel is about 53 m wide for a strip and 162 m "
        "for a mosaic, so a gap at the gorge floor does not show: these are upper bounds on "
        "what an account would add, and no verdict.",
        "near_m": PREVIEW_NEAR_M,
        "has_data_share": HAS_DATA_SHARE,
        "places": table,
        "files": per_file,
    }
    (repo / OUT / "coverage.json").write_text(json.dumps(out, indent=1) + "\n")
    write_csv(
        repo / OUT / "coverage_by_km.csv",
        [
            {
                "km": v["km"],
                "mosaic_share_with_data": v["mosaic_share"],
                "strips_with_data": v["strips"],
                "days_with_data": len(v["days"]),
                "years_with_data": len({d[:4] for d in v["days"]}),
            }
            for v in by_km.values()
        ],
    )
    for t in table:
        say(t["id"], t["mosaic_share_with_data"], t["strips_with_data"], t["years_with_data"])


# --- beds and places ------------------------------------------------------------------------------


def floor_of(z: np.ndarray, s: np.ndarray, belt: np.ndarray) -> np.ndarray:
    out = np.full(BINS, np.inf)
    ok = belt & np.isfinite(z) & np.isfinite(s)
    np.minimum.at(out, np.clip((s[ok] / BIN_M).astype(int), 0, BINS - 1), z[ok])
    return np.where(np.isfinite(out), out, np.nan)


def place_list(floors: dict[str, np.ndarray]) -> list[dict[str, Any]]:
    """Every place that is judged, from the beds alone (PLAN section 8)."""

    def km(b: int, end: bool = False) -> float:
        return round((b + (1 if end else 0)) * BIN_M / 1000.0, 2)

    places: list[dict[str, Any]] = []
    for k in BARRIERS_KM:
        places.append(
            {"id": f"barrier km {k}", "kind": "barrier", "km_from": k - 0.3, "km_to": k + 0.3}
        )
    for a, b in DECIDING:
        places.append({"id": f"km {a} to {b}", "kind": "deciding", "km_from": a, "km_to": b})
    differ = np.zeros(BINS, dtype=bool)
    gap = np.zeros(BINS)
    for g in GRIDS:
        d = np.abs(floors[f"patch-breach_{g}"] - floors[f"lower-of-two_{g}"])
        differ |= np.nan_to_num(d) > LIMIT_M
        gap = np.fmax(gap, np.nan_to_num(d))
    for first, last in stretches(differ):
        places.append(
            {
                "id": f"beds differ km {km(first)} to {km(last, True)}",
                "kind": "beds differ",
                "km_from": km(first),
                "km_to": km(last, True),
                "largest_difference_m": round(float(gap[first : last + 1].max()), 1),
            }
        )
    for bed in BEDS:
        cut = np.zeros(BINS, dtype=bool)
        depth = np.zeros(BINS)
        for g in GRIDS:
            d = floors[f"today_{g}"] - floors[f"{bed}_{g}"]
            cut |= np.nan_to_num(d) > ERROR_M
            depth = np.fmax(depth, np.nan_to_num(d))
        for first, last in stretches(cut):
            places.append(
                {
                    "id": f"cut of {bed} km {km(first)} to {km(last, True)}",
                    "kind": f"cut of {bed}",
                    "km_from": km(first),
                    "km_to": km(last, True),
                    "deepest_below_todays_floor_m": round(float(depth[first : last + 1].max()), 1),
                }
            )
    for p in places:
        p["km_from"], p["km_to"] = round(p["km_from"], 2), round(p["km_to"], 2)
    return places


def stage_beds(args: argparse.Namespace) -> None:
    """Floor profiles of the three beds, fingerprints checked; then the judged places."""
    repo: Path = args.repo
    from serac.models.runout import bed as bedlib

    l11 = script(repo, "runout_bed_l11")
    report = script(repo, "runout_bed_report")
    check = l11.bed_check(repo)
    record = json.loads((repo / "reports" / "runout_bed" / "l11.json").read_text())["beds"]
    floors: dict[str, np.ndarray] = {}
    prints = {}
    for res in GRIDS:
        args.res = float(res)
        for bed in ("today", *BEDS):
            inputs = None
            if bed != "today":
                layers, _ = report.cached_layers(args, args.res)
                inputs = bedlib.BedInputs(
                    l11.bed_spec(bed), layers, l11.structures_on(args, report)
                )
            t = report.terrain_on(args, args.res, inputs)
            found = check.fingerprint(t)
            want = record[bed][f"{res}m"]["bed_sha256"]
            if found != want:
                raise SystemExit(f"{bed} at {res} m is not the bed on record: {found} != {want}")
            prints[f"{bed}_{res}"] = found
            belt = t.river_mask & (np.abs(np.asarray(t.offset_m, dtype=np.float64)) < BELT_M)
            floors[f"{bed}_{res}"] = floor_of(
                np.asarray(t.elevation, dtype=np.float64),
                np.asarray(t.chainage_m, dtype=np.float64),
                belt,
            )
            say(bed, res, "is the bed on record;", int(np.isfinite(floors[f"{bed}_{res}"]).sum()))
    np.savez_compressed(args.work / "bed_evidence_floors.npz", **floors)
    places = place_list(floors)
    out = {
        "what": "The places that are judged, computed from the beds alone before any finer "
        "height was read (PLAN.md section 8).",
        "bed_fingerprints_match_l11_json": prints,
        "places": places,
    }
    (repo / OUT / "places.json").write_text(json.dumps(out, indent=1) + "\n")
    kinds: dict[str, int] = defaultdict(int)
    for p in places:
        kinds[p["kind"]] += 1
    say(dict(kinds))


# --- heights --------------------------------------------------------------------------------------


def held_scans(repo: Path) -> list[Path]:
    """Ground scans: cells left by `scripts/bed_evidence_scan.py`, or text files of points."""
    folder = repo / RAW / "scan"
    return sorted([*folder.glob("*.cells.npz"), *folder.glob("*.xyz")])


def stage_heights(args: argparse.Namespace) -> None:
    """Read every held 8 m window by the plan. With none held, say so and write `null`."""
    repo: Path = args.repo
    windows = sorted((repo / RAW / "hma8m").glob("*.tif"))
    places = json.loads((repo / OUT / "places.json").read_text())["places"]
    scans = held_scans(repo)
    if not windows and not scans:
        reason = (
            "no height of a finer model is held: the 8 m models need an Earthdata login; the one "
            "open product made from them fails the plan's date rule; the open lidar scans are "
            "one witness at most and were not fetched (SOURCES.md)"
        )
        out = {
            "windows_held": 0,
            "places": [
                {
                    "id": p["id"],
                    "kind": p["kind"],
                    "km_from": p["km_from"],
                    "km_to": p["km_to"],
                    **{bed: {"verdict": None, "reason": reason} for bed in BEDS},
                    **(
                        {"barrier": {"verdict": "unknown", "reason": reason}}
                        if p["kind"] == "barrier"
                        else {}
                    ),
                }
                for p in places
            ],
            "not_r3a": None,
            "recommended_bed": None,
            "why_no_bed_is_recommended": "PLAN.md section 9: R3a, as evaluated on 1 January "
            "2027, passes for no bed at both grids in all three variants; and no finer height "
            "is held.",
        }
        (repo / OUT / "heights.json").write_text(json.dumps(out, indent=1) + "\n")
        say("no 8 m window is held:", len(places), "places are null")
        return
    out = script(repo, "bed_evidence_windows").run(args, windows, scans, places)
    out["why_no_bed_is_recommended"] = (
        "PLAN.md section 9: R3a, as evaluated on 1 January 2027, passes for no bed at both grids "
        "in all three variants, so no finer model can lead to a recommendation."
    )
    if windows:
        out["before_this_file_is_committed"] = (
            "The record of the 8 m models points to the NextView licence guidance. Whether figures "
            "derived from them may be published is for the owner to settle first (BED_EVIDENCE.md)."
        )
    (repo / OUT / "heights.json").write_text(json.dumps(out, indent=1) + "\n")
    for p in out["places"]:
        said = [p[bed]["verdict"] for bed in BEDS]
        say(p["id"], *said, p.get("barrier", {}).get("verdict", ""))


def stage_results(args: argparse.Namespace) -> None:
    repo: Path = args.repo
    out = {
        name: json.loads((repo / OUT / f"{name}.json").read_text())
        for name in ("places", "preview_check", "coverage", "heights")
    }
    out["coverage"].pop("files")
    (repo / OUT / "results.json").write_text(json.dumps(out, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("stage", choices=("register", "beds", "coverage", "heights", "results"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, help="scratch directory")
    parser.add_argument("--window", default="aoi")
    args = parser.parse_args()
    getattr(sys.modules[__name__], f"stage_{args.stage}")(args)


if __name__ == "__main__":
    main()
