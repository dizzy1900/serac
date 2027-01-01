"""Turn fetched photons and node heights into river levels, and compare them with the river beds.

`reports/river_levels/PLAN.md` and its Amendment 1 fix every rule used here. Stages:

    check     the height conversion, on open ground against raw GLO-30 (Amendment 1, A3)
    levels    a level per crossing (ICESat-2) and per node and pass (SWOT). No bed is read
    floors    the floor profile of each bed and of each raw elevation source, into `--work`
    compare   every level beside every bed; witnesses, deciding places and R3a

    uv run python scripts/river_levels_report.py levels
    uv run python scripts/river_levels_report.py floors --dem <GLO-30 crop> --work <scratch>
    uv run python scripts/river_levels_report.py compare --work <scratch>

`floors` needs `scripts/runout_bed_report.py layers 60` and `layers 30` in the same `--work`.
No flow model is run, and nothing here reads an arrival time or a reach.

Elevation data of `lower-of-two` and of the AW3D30 column: ALOS World 3D-30m (AW3D30) v3.2,
original data provided by JAXA.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import io
import json
from collections import defaultdict
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator
from scipy.stats import poisson

from serac.models.runout import bed as bedlib
from serac.models.runout import bed_layers
from serac.models.runout.corridor import CorridorFrame, load_frame

AOI = "lhende-khola-trishuli"
EPSG = 32645
RAW = "data/raw/river_levels"
OUT = "reports/river_levels"
BEFORE = "2026-08-26"
BELT_M = 90.0
BOX_LAT = (27.0, 29.0)
PIECE_M = 10.0
GROUP_M = 1.5
MIN_GROUP = 3
CHANCE = 1.0e-3
MIN_NOISE = 50
GAP_PIECES = 3
SUPPORT_M = 30.0
SANITY_M = 100.0
INNER_M = 60.0
WORKS_UP_M = 1000.0
WORKS_DOWN_M = 300.0
SWOT_MAX_U_M = 1.0
SWOT_MAX_OFF_M = 300.0
SWOT_NODE_M = 200.0
AGREE_M = 5.0
LIMIT_M = 15.0
PRINTED_LIMIT_M = 20.0
BIN_M = 60.0
BINS = 1667
BEDS = ("today", "glo-breach", "patch-breach", "lower-of-two")
SOURCES = ("glo30", "srtm", "aw3d30")
GRIDS = (60, 30)
REACHES_KM = ((0, 6), (6, 20), (20, 45), (45, 60), (60, 100))
DECIDING = (
    ("km 12.3 to 14.2", 12.3, 14.2),
    ("km 17.1 to 18.3", 17.1, 18.3),
    ("km 21.9 to 23.2", 21.9, 23.2),
    ("km 50.7 to 51.3", 50.7, 51.3),
    *(
        (f"barrier at km {k}", k - 0.3, k + 0.3)
        for k in (5.7, 11.1, 11.9, 15.2, 24.3, 35.1, 36.3, 38.8, 42.3)
    ),
)
OFF_RIVER_BASIN = {"km": 14.8, "offset_m": 428.0, "radius_m": 250.0}
CLASSES = {"Noise": 0, "Buffer": 1, "Low": 2, "Medium": 3, "High": 4}


def say(*parts: Any) -> None:
    print(" ".join(str(p) for p in parts), flush=True)


def script(repo: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        f"{name}_for_river_levels", repo / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_gz(path: Path) -> Any:
    return json.loads(gzip.decompress(path.read_bytes()))


class Geoid:
    """Geoid heights above the WGS84 ellipsoid, from the two PROJ grids. Bilinear."""

    def __init__(self, repo: Path) -> None:
        self.grids = {}
        for key, name in (
            ("egm96", "us_nga_egm96_15.tif"),
            ("egm2008", "us_nga_egm08_25_window.tif"),
        ):
            with rasterio.open(repo / RAW / "geoid" / name) as src:
                data = src.read(1).astype(np.float64)
                t = src.transform
                lon = t.c + t.a * (np.arange(src.width) + 0.5)
                lat = t.f + t.e * (np.arange(src.height) + 0.5)
            self.grids[key] = RegularGridInterpolator(
                (lat[::-1], lon), data[::-1], bounds_error=True
            )

    def height(self, key: str, lat: Any, lon: Any) -> np.ndarray:
        points = np.column_stack([np.atleast_1d(lat), np.atleast_1d(lon)]).astype(np.float64)
        out = np.asarray(self.grids[key](points))
        assert np.all((out > -60.0) & (out < -20.0)), (key, float(out.min()), float(out.max()))
        return out


def setting(repo: Path) -> tuple[CorridorFrame, Transformer, Geoid, list[bedlib.Structure]]:
    frame = load_frame(repo / "data" / "aoi" / AOI, EPSG)
    works = list(
        bed_layers.load_structures(repo / bed_layers.OSM_FIXTURE, frame, max_offset_m=600.0)
    )
    return frame, Transformer.from_crs(4326, EPSG, always_xy=True), Geoid(repo), works


def near_works(km: float, works: list[bedlib.Structure]) -> str:
    """The mapped works that a point lies up to 1 km above or 300 m below, or an empty string."""
    hit = [
        w.name or w.structure_id
        for w in works
        if -WORKS_UP_M <= km * 1000.0 - w.chainage_m <= WORKS_DOWN_M
    ]
    return "; ".join(sorted(set(hit)))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open() as handle:
        return list(csv.DictReader(handle))


# --- check ----------------------------------------------------------------------------------------


def atl08_points(repo: Path) -> list[tuple[str, int, str, bool, np.ndarray]]:
    out = []
    for p in json.loads((repo / OUT / "passes.json").read_text()):
        path = repo / RAW / "icesat2_atl08" / f"atl08_{p['date']}_rgt{p['rgt']:04d}.json.gz"
        if not path.exists():
            continue
        for s in read_gz(path)["series"]:
            pts = np.asarray(s["lat_lon_elev_canopy"], dtype=np.float64).reshape(-1, 4)
            out.append((p["date"], p["rgt"], s["beam"], bool(s["isStrongBeam"]), pts))
    return out


def stage_check(args: argparse.Namespace) -> None:
    """ATL08 ground on open, gentle ground against raw GLO-30 where it is TanDEM-X data."""
    repo: Path = args.repo
    _, to_utm, geoid, _ = setting(repo)
    report = script(repo, "runout_bed_report")
    grid, _, _ = report.grid_and_frame(repo, 30.0, corridor_window=False)
    z = np.load(args.work / "layers_30.npz")
    glo, flm, hem = z["glo_nearest"].astype(np.float64), z["flm"], z["hem"].astype(np.float64)
    gy, gx = np.gradient(glo, 30.0)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    diffs: list[float] = []
    wider: list[float] = []
    for _, _, _, _, pts in atl08_points(repo):
        if not len(pts):
            continue
        ok = pts[:, 2] < 9000.0
        lat, lon, h, canopy = pts[ok, 0], pts[ok, 1], pts[ok, 2], pts[ok, 3]
        x, y = to_utm.transform(lon, lat)
        col = np.floor((np.asarray(x) - grid.x_min) / 30.0).astype(int)
        row = np.floor((grid.y_max - np.asarray(y)) / 30.0).astype(int)
        inside = (row >= 1) & (row < glo.shape[0] - 1) & (col >= 1) & (col < glo.shape[1] - 1)
        row, col, lat, lon = row[inside], col[inside], lat[inside], lon[inside]
        h, canopy = h[inside], canopy[inside]
        gentle = (flm[row, col] == bedlib.FLM_TANDEMX) & (slope[row, col] < 10.0)
        good = gentle & (hem[row, col] <= 2.0) & (canopy < 2.0)
        diff = glo[row, col] - (h - geoid.height("egm2008", lat, lon))
        diffs.extend(diff[good].tolist())
        wider.extend(diff[gentle].tolist())
    d, w = np.asarray(diffs), np.asarray(wider)

    def spread(v: np.ndarray) -> float:
        return round(float(1.4826 * np.median(np.abs(v - np.median(v)))), 2)

    out = {
        "what": "raw GLO-30 minus ATL08 ground height converted to EGM2008, on open gentle ground",
        "points": int(d.size),
        "median_m": round(float(np.median(d)), 2) if d.size else None,
        "spread_m": spread(d) if d.size else None,
        "within_2_m_of_zero": bool(d.size and abs(np.median(d)) <= 2.0),
        "conditions": "FLM is TanDEM-X, height error at most 2 m, slope under 10 degrees, "
        "canopy under 2 m",
        "outside_the_plan_for_information": {
            "conditions": "FLM is TanDEM-X, slope under 10 degrees; any canopy, any height error",
            "points": int(w.size),
            "median_m": round(float(np.median(w)), 2) if w.size else None,
            "spread_m": spread(w) if w.size else None,
        },
    }
    (repo / OUT / "conversion_check.json").write_text(json.dumps(out, indent=1) + "\n")
    say(out)
    if not out["within_2_m_of_zero"]:
        raise SystemExit("the height conversion fails its check: stop")


# --- levels ---------------------------------------------------------------------------------------


def lowest_group(heights: np.ndarray, need: int) -> tuple[float, int] | None:
    """Median and size of the lowest group of at least `need` photons within `GROUP_M` of height."""
    h = np.sort(heights)
    upto = np.searchsorted(h, h + GROUP_M, side="right")
    count = upto - np.arange(h.size)
    first = np.flatnonzero(count >= need)
    if not first.size:
        return None
    i = int(first[0])
    return float(np.median(h[i : upto[i]])), int(count[i])


def supported(ground: np.ndarray, i: int) -> bool:
    """Amendment 2: ground within 20 m along the track lies within 30 m of height of piece `i`."""
    near = [j for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < ground.size]
    return any(np.isfinite(ground[j]) and abs(ground[j] - ground[i]) <= SUPPORT_M for j in near)


def beam_crossings(
    block: dict[str, Any], frame: CorridorFrame, to_utm: Transformer
) -> list[dict[str, Any]]:
    """Every crossing of the river belt by one beam in one window, with its level if it has one."""
    parts = [
        np.column_stack(
            [
                np.asarray(s["data"], dtype=np.float64).reshape(-1, 3),
                np.full(len(s["data"]), CLASSES[s["name"]]),
            ]
        )
        for s in block["series"]
        if s["name"] in CLASSES and s["data"]
    ]
    if not parts:
        return []
    p = np.vstack(parts)
    lat, lon, h, cls = p[:, 0], p[:, 1], p[:, 2], p[:, 3]
    x, y = (np.asarray(v) for v in to_utm.transform(lon, lat))
    if x.size < 10 or np.ptp(y) < 2 * PIECE_M:
        return []
    centre = np.array([x.mean(), y.mean()])
    _, _, vt = np.linalg.svd(np.column_stack([x, y]) - centre, full_matrices=False)
    along = vt[0] if vt[0, 1] > 0 else -vt[0]
    t = (np.column_stack([x, y]) - centre) @ along
    kept = cls >= CLASSES["Low"]
    noise = cls == CLASSES["Noise"]
    density = None
    if noise.sum() >= MIN_NOISE:
        span = float(np.diff(np.percentile(h[noise], [1, 99]))[0]) / 0.98
        length = float(np.ptp(t[noise]))
        if span > 0 and length > 0:
            density = float(noise.sum()) / (span * length)
    need = MIN_GROUP
    if density is not None:
        need = max(MIN_GROUP, int(poisson.isf(CHANCE, density * GROUP_M * PIECE_M)) + 1)
    first = int(np.floor(t.min() / PIECE_M))
    count = int(np.floor(t.max() / PIECE_M)) - first + 1
    piece = np.floor(t / PIECE_M).astype(int) - first
    mid = centre + np.outer((first + np.arange(count) + 0.5) * PIECE_M, along)
    s_mid, n_mid = frame.inverse(mid[:, 0], mid[:, 1])
    ground = np.full(count, np.nan)
    size = np.zeros(count, dtype=int)
    for i in np.unique(piece[kept]):
        found = lowest_group(h[kept & (piece == i)], need)
        if found is not None:
            ground[i], size[i] = found
    in_belt = (np.abs(n_mid) <= BELT_M) & (s_mid > 0.0) & (s_mid < 100_000.0)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], in_belt.astype(int), [0]])))
    out = []
    for start, stop in zip(edges[::2], edges[1::2], strict=True):
        run = np.arange(start, stop)
        has = np.isfinite(ground[run])
        row: dict[str, Any] = {
            "pieces": int(run.size),
            "pieces_with_ground": int(has.sum()),
            "noise_per_m2": None if density is None else round(density, 6),
            "photons_needed": need,
            "km_mid": round(float(np.median(s_mid[run])) / 1000.0, 3),
        }
        if not has.any():
            out.append({**row, "level": None})
            continue
        inner = run[np.abs(n_mid[run]) <= INNER_M]
        gap = longest = 0
        for i in inner:
            gap = 0 if np.isfinite(ground[i]) else gap + 1
            longest = max(longest, gap)
        sides = np.sign(n_mid[run][has])
        two_sided = bool((sides < 0).any() and (sides > 0).any() and longest <= GAP_PIECES)
        order = run[has][np.argsort(ground[run][has])]
        low = int(order[0])
        backed = [int(i) for i in order if supported(ground, int(i))]
        picks = {low: "plan_only"}
        if backed:
            picks[backed[0]] = "both" if backed[0] == low else "supported_only"
        for piece_index, rule in picks.items():
            members = kept & (piece == piece_index) & (np.abs(h - ground[piece_index]) <= GROUP_M)
            out.append(
                {
                    **row,
                    "level": float(ground[piece_index]),
                    "ground_rule": rule,
                    "two_sided": two_sided,
                    "longest_gap_m": longest * PIECE_M,
                    "lat": float(lat[members].mean()),
                    "lon": float(lon[members].mean()),
                    "photons_in_group": int(size[piece_index]),
                    "next_pieces": [
                        None
                        if not (0 <= piece_index + d < count)
                        or not np.isfinite(ground[piece_index + d])
                        else round(float(ground[piece_index + d] - ground[piece_index]), 1)
                        for d in (-2, -1, 1, 2)
                    ],
                }
            )
    return out


def stage_levels(args: argparse.Namespace) -> None:
    repo: Path = args.repo
    frame, to_utm, geoid, works = setting(repo)
    strong: dict[tuple[str, int, str], bool] = {}
    segments: dict[tuple[str, int, str], np.ndarray] = {}
    for date, rgt, beam, is_strong, pts in atl08_points(repo):
        strong[(date, rgt, beam)] = is_strong
        segments[(date, rgt, beam)] = pts
    windows = json.loads((repo / OUT / "crossing_windows.json").read_text())["windows"]
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str, int, str]] = set()
    missing = without = 0
    for w in windows:
        path = (
            repo
            / RAW
            / "icesat2_atl03"
            / f"atl03_{w['date']}_rgt{w['rgt']:04d}_{w['pair']}_{w['k']}.json.gz"
        )
        if not path.exists():
            missing += 1
            continue
        assert w["date"] < BEFORE
        for block in read_gz(path):
            beam = block["beam_name"]
            for c in beam_crossings(block, frame, to_utm):
                if c["level"] is None:
                    without += 1
                    continue
                x, y = to_utm.transform(c["lon"], c["lat"])
                s, n = frame.inverse(np.asarray([x]), np.asarray([y]))
                key = (w["date"], w["rgt"], beam, round(float(s[0]) / 50.0), c["ground_rule"])
                if key in seen:  # two windows of one pass can overlap
                    continue
                seen.add(key)
                undulation = float(geoid.height("egm2008", c["lat"], c["lon"])[0])
                near = segments.get((w["date"], w["rgt"], beam), np.empty((0, 4)))
                seg_h = seg_canopy = None
                if len(near):
                    sx, sy = to_utm.transform(near[:, 1], near[:, 0])
                    d = np.hypot(np.asarray(sx) - x, np.asarray(sy) - y)
                    j = int(np.argmin(d))
                    if d[j] <= 150.0 and near[j, 2] < 9000.0:
                        seg_h = round(float(near[j, 2]) - undulation, 1)
                        seg_canopy = round(float(near[j, 3]), 1) if near[j, 3] < 1000.0 else None
                km = float(s[0]) / 1000.0
                rows.append(
                    {
                        "source": "icesat2_atl03",
                        "date": w["date"],
                        "pass": f"rgt{w['rgt']:04d}",
                        "beam": beam,
                        "strong_beam": strong.get((w["date"], w["rgt"], beam), ""),
                        "km": round(km, 3),
                        "offset_m": round(float(n[0]), 1),
                        "lat": round(c["lat"], 6),
                        "lon": round(c["lon"], 6),
                        "level_m": round(c["level"] - undulation, 2),
                        "height_above_ellipsoid_m": round(c["level"], 2),
                        "geoid_egm2008_m": round(undulation, 2),
                        "two_sided": c["two_sided"],
                        "ground_rule": c["ground_rule"],
                        "longest_gap_m": c["longest_gap_m"],
                        "photons_in_group": c["photons_in_group"],
                        "photons_needed": c["photons_needed"],
                        "noise_measured": c["noise_per_m2"] is not None,
                        "pieces_with_ground": f"{c['pieces_with_ground']} of {c['pieces']}",
                        "next_pieces_m": " ".join(
                            "-" if v is None else str(v) for v in c["next_pieces"]
                        ),
                        "atl08_ground_m": seg_h,
                        "atl08_canopy_m": seg_canopy,
                        "works": near_works(km, works),
                    }
                )
    swot, swot_counts = swot_levels(repo, frame, to_utm, works)
    rows.extend(swot)
    water = atl13_levels(repo, frame, to_utm, works, geoid)
    rows.extend(water)
    rows.sort(key=lambda r: (r["km"], r["date"], r["beam"]))
    write_csv(repo / OUT / "levels.csv", rows)
    counts = {
        "windows": len(windows),
        "windows_not_fetched": missing,
        "icesat2_crossings_with_a_level": sum(
            r["source"] == "icesat2_atl03" and r["ground_rule"] != "supported_only" for r in rows
        ),
        "icesat2_crossings_without_ground": without,
        "icesat2_two_sided": sum(
            r["source"] == "icesat2_atl03"
            and r["two_sided"]
            and r["ground_rule"] != "supported_only"
            for r in rows
        ),
        "icesat2_crossings_whose_lowest_piece_stands_alone": sum(
            r["ground_rule"] == "plan_only" for r in rows
        ),
        "icesat2_crossings_with_a_supported_level": sum(
            r["source"] == "icesat2_atl03" and r["ground_rule"] != "plan_only" for r in rows
        ),
        "icesat2_atl13_water_levels": len(water),
        "swot": swot_counts,
    }
    (repo / OUT / "levels_counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    say(counts)


def swot_levels(
    repo: Path, frame: CorridorFrame, to_utm: Transformer, works: list[bedlib.Structure]
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Node heights that pass the plan's filter. The product's heights are above EGM2008."""
    counts = {
        "nodes": 0,
        "node_passes": 0,
        "with_a_height": 0,
        "quality_ok": 0,
        "uncertainty_ok": 0,
        "kept": 0,
    }
    rows = []
    for path in sorted((repo / RAW / "swot").glob("hydrocron_node_*.json.gz")):
        counts["nodes"] += 1
        answer = read_gz(path)
        text = (answer.get("results") or {}).get("csv") or ""
        for r in csv.DictReader(io.StringIO(text)):
            counts["node_passes"] += 1
            wse = float(r["wse"])
            if r["time_str"] in ("no_data", "") or wse < -1000.0 or r["time_str"][:10] >= BEFORE:
                continue
            counts["with_a_height"] += 1
            if int(float(r["node_q"])) > 1:
                continue
            counts["quality_ok"] += 1
            if not 0.0 <= float(r["wse_u"]) <= SWOT_MAX_U_M:
                continue
            counts["uncertainty_ok"] += 1
            if not (BOX_LAT[0] < float(r["lat"]) < BOX_LAT[1]):
                continue
            x, y = to_utm.transform(float(r["lon"]), float(r["lat"]))
            s, n = frame.inverse(np.asarray([x]), np.asarray([y]))
            if abs(float(n[0])) > SWOT_MAX_OFF_M or not 0.0 < float(s[0]) < 100_000.0:
                continue
            counts["kept"] += 1
            km = float(s[0]) / 1000.0
            rows.append(
                {
                    "source": "swot_node",
                    "date": r["time_str"][:10],
                    "pass": "cycle{:03d}_pass{:03d}".format(
                        int(float(r["cycle_id"])), int(float(r["pass_id"]))
                    ),
                    "beam": r["node_id"],
                    "strong_beam": "",
                    "km": round(km, 3),
                    "offset_m": round(float(n[0]), 1),
                    "lat": round(float(r["lat"]), 6),
                    "lon": round(float(r["lon"]), 6),
                    "level_m": round(wse, 2),
                    "height_above_ellipsoid_m": None,
                    "geoid_egm2008_m": round(float(r["geoid_hght"]), 2),
                    "two_sided": True,
                    "ground_rule": "both",
                    "longest_gap_m": None,
                    "photons_in_group": None,
                    "photons_needed": None,
                    "noise_measured": None,
                    "pieces_with_ground": (
                        f"width {r['width']} m; dark {r['dark_frac']}; "
                        f"across {r['xtrk_dist']} m; q {r['node_q']}; u {r['wse_u']} m"
                    ),
                    "next_pieces_m": "",
                    "atl08_ground_m": None,
                    "atl08_canopy_m": None,
                    "works": near_works(km, works),
                }
            )
    return rows, counts


def atl13_levels(
    repo: Path,
    frame: CorridorFrame,
    to_utm: Transformer,
    works: list[bedlib.Structure],
    geoid: Geoid,
) -> list[dict[str, Any]]:
    """The inland-water product's own water heights inside the belt: one per beam, pass and km.

    OpenAltimetry serves them above the EGM2008 geoid already. That was tested, not assumed: on
    the same pass and beam they lie a median of 2 m above the photon level found here, and 50 m
    off if the geoid is taken away a second time.
    """
    groups: dict[tuple[str, int, str, int], list[tuple[float, float, float, float, float]]] = (
        defaultdict(list)
    )
    for p in json.loads((repo / OUT / "passes.json").read_text()):
        path = repo / RAW / "icesat2_atl13" / f"atl13_{p['date']}_rgt{p['rgt']:04d}.json.gz"
        if not path.exists():
            continue
        assert p["date"] < BEFORE
        for series in read_gz(path).get("series", []):
            pts = np.asarray(series.get("lat_lon_elev", []), dtype=np.float64).reshape(-1, 3)
            if not len(pts):
                continue
            x, y = to_utm.transform(pts[:, 1], pts[:, 0])
            s, n = frame.inverse(np.asarray(x), np.asarray(y))
            for i in np.flatnonzero((np.abs(n) <= BELT_M) & (s > 0.0) & (s < 100_000.0)):
                key = (p["date"], p["rgt"], series["beam"], int(s[i] // 1000.0))
                groups[key].append((s[i], n[i], pts[i, 0], pts[i, 1], pts[i, 2]))
    rows = []
    for (date, rgt, beam, _), members in sorted(groups.items()):
        a = np.asarray(members)
        mid = a[np.argsort(a[:, 4])[len(a) // 2]]
        km = float(mid[0]) / 1000.0
        rows.append(
            {
                "source": "icesat2_atl13",
                "date": date,
                "pass": f"rgt{rgt:04d}",
                "beam": beam,
                "strong_beam": "",
                "km": round(km, 3),
                "offset_m": round(float(mid[1]), 1),
                "lat": round(float(mid[2]), 6),
                "lon": round(float(mid[3]), 6),
                "level_m": round(float(mid[4]), 2),
                "height_above_ellipsoid_m": None,
                "geoid_egm2008_m": round(float(geoid.height("egm2008", mid[2], mid[3])[0]), 2),
                "two_sided": True,
                "ground_rule": "both",
                "longest_gap_m": None,
                "photons_in_group": None,
                "photons_needed": None,
                "noise_measured": None,
                "pieces_with_ground": f"{len(a)} water heights; the middle one is given",
                "next_pieces_m": "",
                "atl08_ground_m": None,
                "atl08_canopy_m": None,
                "works": near_works(km, works),
            }
        )
    return rows


# --- floors ---------------------------------------------------------------------------------------


def floor_of(z: np.ndarray, s: np.ndarray, belt: np.ndarray) -> np.ndarray:
    out = np.full(BINS, np.inf)
    ok = belt & np.isfinite(z) & np.isfinite(s)
    np.minimum.at(out, np.clip((s[ok] / BIN_M).astype(int), 0, BINS - 1), z[ok])
    return np.where(np.isfinite(out), out, np.nan)


def stage_floors(args: argparse.Namespace) -> None:
    """Lowest value within 90 m of the river line per 60 m of river: each bed, each raw source."""
    repo: Path = args.repo
    frame, _, geoid, _ = setting(repo)
    l11 = script(repo, "runout_bed_l11")
    report = script(repo, "runout_bed_report")
    floors: dict[str, np.ndarray] = {}
    for res in GRIDS:
        args.res = float(res)
        for bed in BEDS:
            inputs = None
            if bed != "today":
                layers, _ = report.cached_layers(args, args.res)
                inputs = bedlib.BedInputs(
                    l11.bed_spec(bed), layers, l11.structures_on(args, report)
                )
            t = report.terrain_on(args, args.res, inputs)
            belt = t.river_mask & (np.abs(np.asarray(t.offset_m, dtype=np.float64)) < BELT_M)
            floors[f"{bed}_{res}"] = floor_of(
                np.asarray(t.elevation, dtype=np.float64),
                np.asarray(t.chainage_m, dtype=np.float64),
                belt,
            )
            say(bed, res, "floor bins:", int(np.isfinite(floors[f"{bed}_{res}"]).sum()))
    z = np.load(args.work / "layers_30.npz")
    s, n, mask = z["s"], z["n"], z["mask"]
    belt = mask & (np.abs(n) < BELT_M)
    mid_s = (np.arange(BINS) + 0.5) * BIN_M
    # Points on the river line itself: read off the line's own vertices, no offset involved.
    x = np.interp(mid_s, frame.chainage, frame.points[:, 0])
    y = np.interp(mid_s, frame.chainage, frame.points[:, 1])
    lon, lat = Transformer.from_crs(EPSG, 4326, always_xy=True).transform(x, y)
    shift = geoid.height("egm96", lat, lon) - geoid.height("egm2008", lat, lon)
    floors["glo30_30"] = floor_of(z["glo_nearest"].astype(np.float64), s, belt)
    floors["srtm_30"] = floor_of(z["srtm"].astype(np.float64), s, belt) + shift
    floors["aw3d30_30"] = floor_of(z["aw3d_nearest"].astype(np.float64), s, belt) + shift
    np.savez_compressed(args.work / "river_level_floors.npz", **floors)
    say(
        "EGM96 to EGM2008 shift along the river, m:",
        round(float(shift.min()), 2),
        "to",
        round(float(shift.max()), 2),
    )


# --- compare --------------------------------------------------------------------------------------


def floor_at(floor: np.ndarray, km: float, length_m: float = 0.0) -> float | None:
    """The floor at a place: interpolated between bin middles, or its mean over `length_m`."""
    mid = (np.arange(BINS) + 0.5) * BIN_M
    ok = np.isfinite(floor)
    at = km * 1000.0 + (np.linspace(-0.5, 0.5, 9) * length_m if length_m else np.zeros(1))
    if at.min() < mid[ok][0] - BIN_M or at.max() > mid[ok][-1] + BIN_M:
        return None
    return float(np.mean(np.interp(at, mid[ok], floor[ok])))


def floor_range(floor: np.ndarray, km: float, reach_m: float = 90.0) -> tuple[float, float] | None:
    mid = (np.arange(BINS) + 0.5) * BIN_M
    pick = np.isfinite(floor) & (np.abs(mid - km * 1000.0) <= reach_m + BIN_M / 2.0)
    return (float(floor[pick].min()), float(floor[pick].max())) if pick.any() else None


def outside(value: float, low: float, high: float) -> float:
    """How far `value` lies outside `[low, high]`; the sign is that of bed minus level."""
    return low - value if value < low else (high - value if value > high else 0.0)


def median(values: list[float]) -> float | None:
    return float(np.median(values)) if values else None


def surfaces() -> list[str]:
    return [f"{b}_{g}" for g in GRIDS for b in BEDS] + [f"{s}_30" for s in SOURCES]


def witnesses(points: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """One row per pass and kilometre of river: the median difference of its points."""
    groups: dict[tuple[str, str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for p in points:
        if p.get(key) is not None:
            family = "icesat2" if p["source"].startswith("icesat2") else p["source"]
            groups[(family, p["date"], p["pass"], int(p["km"]))].append(p)
    out = []
    for (source, date, name, place), members in sorted(groups.items(), key=lambda kv: kv[0][3]):
        two = [m[key] for m in members if m["two_sided"]]
        out.append(
            {
                "source": source,
                "date": date,
                "pass": name,
                "place_km": place,
                "points": len(members),
                "km_from": min(m["km"] for m in members),
                "km_to": max(m["km"] for m in members),
                "diff_any": median([m[key] for m in members]),
                "diff_two_sided": median(two),
                "works": any(m["works"] for m in members),
            }
        )
    return out


def verdict(
    found: list[dict[str, Any]], other: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """PLAN.md section 7 for one bed at one deciding place."""
    high = {w["date"] for w in found if w["diff_any"] is not None and w["diff_any"] > LIMIT_M}
    low = {
        w["date"]
        for w in found
        if w["diff_two_sided"] is not None and w["diff_two_sided"] < -LIMIT_M
    }
    within = [
        w for w in found if w["diff_two_sided"] is not None and abs(w["diff_two_sided"]) <= LIMIT_M
    ]
    out: dict[str, Any] = {
        "witnesses": len(found),
        "days": len({w["date"] for w in found}),
        "two_sided_witnesses": sum(w["diff_two_sided"] is not None for w in found),
        "days_too_high": len(high),
        "days_too_low": len(low),
        "two_sided_within_15_m": len(within),
    }
    if not found:
        out["says"] = "there is none"
    elif (len(high) >= 2 or len(low) >= 2) and not within:
        out["says"] = "speaks against this bed: too " + ("high" if len(high) >= 2 else "low")
    else:
        out["says"] = "settles nothing"
    if other is not None:
        theirs = {
            (w["source"], w["date"], w["pass"], w["place_km"]): w["diff_two_sided"] for w in other
        }
        days = {
            w["date"]
            for w in within
            if (d := theirs.get((w["source"], w["date"], w["pass"], w["place_km"]))) is not None
            and abs(d) > LIMIT_M
        }
        out["days_within_while_the_other_misses"] = len(days)
        out["favoured_over_the_other"] = len(days) >= 2
    return out


def r3a(found: list[dict[str, Any]], *, with_works: bool = True) -> dict[str, Any]:
    """PLAN.md section 8. `value` is None unless all four conditions hold."""
    use = [w for w in found if w["diff_two_sided"] is not None and (with_works or not w["works"])]
    places: dict[int, list[float]] = defaultdict(list)
    for w in use:
        places[w["place_km"]].append(w["diff_two_sided"])
    per_place = {k: float(np.median(v)) for k, v in places.items()}
    passes = {(w["source"], w["date"], w["pass"]) for w in use}
    in_reach = [sum(a <= k < b for k in per_place) for a, b in REACHES_KM]
    conditions = {
        "at_least_30_places": len(per_place) >= 30,
        "at_least_10_passes": len(passes) >= 10,
        "at_least_10_places_km_6_to_45": sum(6 <= k < 45 for k in per_place) >= 10,
        "at_least_3_places_in_each_reach": min(in_reach) >= 3,
    }
    a = np.abs(np.asarray(list(per_place.values())))
    out: dict[str, Any] = {
        "places": len(per_place),
        "passes": len(passes),
        "places_km_6_to_45": sum(6 <= k < 45 for k in per_place),
        "places_per_reach": dict(
            zip((f"km {a_}-{b_}" for a_, b_ in REACHES_KM), in_reach, strict=True)
        ),
        "conditions": conditions,
        "median_abs_m": round(float(np.median(a)), 2) if a.size else None,
        "share_within_15_m": round(float((a <= LIMIT_M).mean()), 3) if a.size else None,
        "median_signed_m": round(float(np.median(list(per_place.values()))), 2) if a.size else None,
    }
    met = all(conditions.values())
    out["evaluated"] = met
    out["r3a"] = bool(np.median(a) <= AGREE_M and (a <= LIMIT_M).mean() >= 0.9) if met else None
    return out


def analyse(points: list[dict[str, Any]]) -> dict[str, Any]:
    """Witnesses, deciding places, R3a and the recommendation test for one set of points."""
    result: dict[str, Any] = {
        "points": len(points),
        "points_two_sided": sum(p["two_sided"] for p in points),
        "points_by_source": {
            s: sum(p["source"] == s for p in points)
            for s in ("icesat2_atl03", "icesat2_atl13", "swot_node")
        },
        "surfaces": {},
        "deciding_places": [],
    }
    found = {name: witnesses(points, name) for name in surfaces()}
    second = {name: witnesses(points, f"{name}_second") for name in surfaces()}
    some = found[surfaces()[0]]
    result["witnesses"] = len(some)
    result["witnesses_two_sided"] = sum(w["diff_two_sided"] is not None for w in some)
    result["passes"] = len({(w["source"], w["date"], w["pass"]) for w in some})
    for name in surfaces():
        f = found[name]
        result["surfaces"][name] = {
            "r3a": r3a(f),
            "not_r3a_without_places_at_works": r3a(f, with_works=False),
            "not_r3a_icesat2_only": r3a([w for w in f if w["source"] == "icesat2"]),
            "not_r3a_swot_only": r3a([w for w in f if w["source"] == "swot_node"]),
            "not_r3a_second_reading": r3a(second[name]),
            "witnesses_too_high_by_over_15_m": sum(
                w["diff_any"] is not None and w["diff_any"] > LIMIT_M for w in f
            ),
            "two_sided_witnesses_too_low_by_over_15_m": sum(
                w["diff_two_sided"] is not None and w["diff_two_sided"] < -LIMIT_M for w in f
            ),
        }
    for label, a, b in DECIDING:
        inside = [p for p in points if a <= p["km"] <= b]

        def here(name: str, inside: list[dict[str, Any]] = inside) -> list[dict[str, Any]]:
            """Witnesses from the points inside the place only, as section 7 says ("there")."""
            return witnesses(inside, name)

        place: dict[str, Any] = {"place": label, "from_km": a, "to_km": b, "beds": {}}
        for grid in GRIDS:
            for bed in BEDS:
                rival = {"patch-breach": "lower-of-two", "lower-of-two": "patch-breach"}.get(bed)
                place["beds"][f"{bed}_{grid}"] = verdict(
                    here(f"{bed}_{grid}"), here(f"{rival}_{grid}") if rival else None
                )
            gap = [
                abs(p[f"patch-breach_{grid}"] - p[f"lower-of-two_{grid}"])
                for p in points
                if a <= p["km"] <= b
                and p[f"patch-breach_{grid}"] is not None
                and p[f"lower-of-two_{grid}"] is not None
            ]
            place[f"largest_gap_between_the_two_at_a_level_{grid}_m"] = (
                round(max(gap), 1) if gap else None
            )
        for source in SOURCES:
            place["beds"][f"{source}_30"] = verdict(here(f"{source}_30"))
        place["points"] = [
            {
                k: p[k]
                for k in (
                    "source",
                    "date",
                    "pass",
                    "beam",
                    "km",
                    "offset_m",
                    "level_m",
                    "two_sided",
                    "works",
                    *surfaces(),
                )
            }
            for p in points
            if a <= p["km"] <= b
        ]
        result["deciding_places"].append(place)

    both = [
        result["surfaces"][f"{bed}_{g}"]["r3a"]
        for bed in ("patch-breach", "lower-of-two")
        for g in GRIDS
    ]
    result["recommendation"] = recommendation(result, both)
    return result


def stage_compare(args: argparse.Namespace) -> None:
    repo: Path = args.repo
    frame, to_utm, _, _ = setting(repo)
    floors = dict(np.load(args.work / "river_level_floors.npz"))
    points: list[dict[str, Any]] = []
    for r in read_csv(repo / OUT / "levels.csv"):
        km, level = float(r["km"]), float(r["level_m"])
        p: dict[str, Any] = {
            "source": r["source"],
            "date": r["date"],
            "pass": r["pass"],
            "beam": r["beam"],
            "km": km,
            "offset_m": float(r["offset_m"]),
            "lat": r["lat"],
            "lon": r["lon"],
            "level_m": level,
            "two_sided": r["two_sided"] == "True",
            "ground_rule": r["ground_rule"],
            "works": r["works"],
        }
        length = SWOT_NODE_M if r["source"] == "swot_node" else 0.0
        for name in surfaces():
            at = floor_at(floors[name], km, length)
            p[name] = None if at is None else round(at - level, 1)
            span = floor_range(floors[name], km)
            p[f"{name}_second"] = None if span is None else round(outside(level, *span), 1)
        raw = [p[f"{source}_30"] for source in SOURCES if p[f"{source}_30"] is not None]
        p["sane"] = bool(raw) and min(abs(v) for v in raw) <= SANITY_M
        points.append(p)
    points.sort(key=lambda p: (p["km"], p["date"]))
    write_csv(
        repo / OUT / "comparison.csv",
        [{k: v for k, v in p.items() if not k.endswith("_second")} for p in points],
    )

    variants = {
        "as_planned": [p for p in points if p["ground_rule"] != "supported_only"],
        "supported_ground": [p for p in points if p["ground_rule"] != "plan_only"],
        "supported_and_sane": [p for p in points if p["ground_rule"] != "plan_only" and p["sane"]],
    }
    out: dict[str, Any] = {
        "what": "bed minus measured level, in metres; see reports/river_levels/PLAN.md",
        "credit": "lower-of-two and the AW3D30 column: ALOS World 3D-30m (AW3D30) v3.2, "
        "original data provided by JAXA",
        "variants_explained": {
            "as_planned": "the plan and Amendment 1 to the letter",
            "supported_ground": "Amendment 2, written after the first comparison: the lowest "
            "piece that has ground within 20 m along the track and 30 m of height",
            "supported_and_sane": "the same, without levels more than 100 m above or below "
            "all three raw elevation sources",
        },
        "variants": {name: analyse(chosen) for name, chosen in variants.items()},
        "not_the_plans_test_without_swot": {
            name: analyse([p for p in chosen if p["source"] != "swot_node"])["recommendation"]
            for name, chosen in variants.items()
        },
        "printed_levels": printed(repo, frame, to_utm, floors),
    }
    out["recommendation"] = combined(out["variants"])
    (repo / OUT / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    say("recommendation", out["recommendation"])
    say("without SWOT, not the plan's test", out["not_the_plans_test_without_swot"])
    for variant, result in out["variants"].items():
        say("==", variant, "points", result["points"], "witnesses", result["witnesses"])
        say("   passes", result["passes"], "recommendation", result["recommendation"])
        for name in surfaces():
            r = result["surfaces"][name]["r3a"]
            say(
                f"   {name}: places {r['places']} {r['places_per_reach']}",
                f"median abs {r['median_abs_m']} within 15 m {r['share_within_15_m']}",
                f"R3a {r['r3a']}",
            )
        for place in result["deciding_places"]:
            says = {k: v["says"] for k, v in place["beds"].items() if "breach" in k or "two" in k}
            say("  ", place["place"], says)


def combined(variants: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Amendment 2, B3: a bed is recommended only if every variant singles out the same one."""
    beds = {name: v["recommendation"]["bed"] for name, v in variants.items()}
    same = len(set(beds.values())) == 1 and next(iter(beds.values())) is not None
    return {
        "bed": next(iter(beds.values())) if same else None,
        "by_variant": beds,
        "why": "every variant singles out this bed"
        if same
        else "the variants do not all single out the same bed",
    }


def recommendation(result: dict[str, Any], both: list[dict[str, Any]]) -> dict[str, Any]:
    """PLAN.md section 8, last paragraph."""
    if not all(r["evaluated"] for r in both):
        return {"bed": None, "why": "R3a could not be evaluated for both beds at both grids"}
    passes = {
        bed: all(result["surfaces"][f"{bed}_{g}"]["r3a"]["r3a"] for g in GRIDS)
        for bed in ("patch-breach", "lower-of-two")
    }
    if sum(passes.values()) != 1:
        return {"bed": None, "why": f"R3a does not single one out: {passes}"}
    bed = next(b for b, ok in passes.items() if ok)
    against = [
        p["place"]
        for p in result["deciding_places"]
        for g in GRIDS
        if p["beds"][f"{bed}_{g}"]["says"].startswith("speaks against")
    ]
    if against:
        return {
            "bed": None,
            "why": f"{bed} passes R3a, but levels speak against it at {sorted(set(against))}",
        }
    return {
        "bed": bed,
        "why": "it alone passes R3a at both grids, and no deciding place speaks against it",
    }


def printed(
    repo: Path, frame: CorridorFrame, to_utm: Transformer, floors: dict[str, np.ndarray]
) -> list[dict[str, Any]]:
    """Printed levels that have a position, beside each bed. Limit 20 m; never part of R3a."""
    path = repo / OUT / "printed_levels.json"
    if not path.exists():
        return []
    out = []
    for level in json.loads(path.read_text())["levels"]:
        where = level.get("position")
        if where is None:
            continue
        ends = []
        for lat, lon in where["points"]:
            x, y = to_utm.transform(lon, lat)
            s, n = frame.inverse(np.asarray([x]), np.asarray([y]))
            ends.append((float(s[0]) / 1000.0, float(n[0])))
        low_km = min(e[0] for e in ends) - where["uncertain_m"] / 1000.0
        high_km = max(e[0] for e in ends) + where["uncertain_m"] / 1000.0
        mid = (np.arange(BINS) + 0.5) * BIN_M / 1000.0
        row: dict[str, Any] = {
            "works": level["works"],
            "what": level["what"],
            "value_m": level["value_m"],
            "bound": level["bound"],
            "km_from": round(low_km, 2),
            "km_to": round(high_km, 2),
            "offset_m": [round(e[1]) for e in ends],
            "beds": {},
        }
        for name in surfaces():
            pick = np.isfinite(floors[name]) & (mid >= low_km) & (mid <= high_km)
            if not pick.any():
                row["beds"][name] = None
                continue
            span = (float(floors[name][pick].min()), float(floors[name][pick].max()))
            off = outside(level["value_m"], *span)
            says = "within 20 m"
            if level["bound"] == "none":
                says = "shown, not judged"
            elif off > PRINTED_LIMIT_M:
                says = "bed above the printed level by more than 20 m"
            elif off < -PRINTED_LIMIT_M and level["bound"] == "two-sided":
                says = "bed below the printed level by more than 20 m"
            elif off < -PRINTED_LIMIT_M:
                says = "bed below an upper bound: says nothing"
            row["beds"][name] = {
                "floor_from_m": round(span[0], 1),
                "floor_to_m": round(span[1], 1),
                "outside_m": round(off, 1),
                "says": says,
            }
        out.append(row)
    return out


STAGES = {
    "check": stage_check,
    "levels": stage_levels,
    "floors": stage_floors,
    "compare": stage_compare,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=sorted(STAGES))
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dem", type=Path, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, help="scratch directory")
    args = parser.parse_args()
    STAGES[args.stage](args)


if __name__ == "__main__":
    main()
