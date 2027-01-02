"""Read laser points against the river beds: GEDI, the original ICESat-2 photons, a ground scan.

The rules are in Amendment 3 of `reports/bed_evidence/PLAN.md`, written before any such file was
held. **No real GEDI file and no original ICESat-2 file has been read with this.** A ground scan
comes through `scripts/bed_evidence_scan.py`.

    uv run python scripts/bed_evidence_points.py --work <scratch>

It reads what `scripts/bed_evidence_earthdata.py` put into `data/raw/bed_evidence/atl03` and
`gedi`, compares it with the bed floors that `scripts/river_levels_report.py floors` left in
`--work`, and writes `reports/bed_evidence/laser.json`. It changes nothing under
`reports/river_levels/`. A ground scan goes through `scripts/bed_evidence_report.py heights`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]

GEDI_RANGE_FAULT_BEAMS = ("BEAM0000", "BEAM0001")
GEDI_RANGE_FAULT_UNTIL = "2020-02-06"
GEDI_SENSITIVITY = 0.95
GEDI_SHOTS, GEDI_DAYS, GEDI_WITHIN_M = 3, 2, 300.0
GEDI_FAVOUR_M = 90.0
"""The bed gets its lowest floor within this distance: a shot is placed to about 10 m."""
PHOTON_GOOD = (0, 10, 20)
"""`quality_ph`: nominal, or in a nearly or fully saturated pulse. Everything else is an
afterpulse, an impulse response, the transmitter's own echo, a burst or a streak."""
PHOTON_SPLIT_M = 200.0
GEOID_AGREES_M = 1.0
SCAN_GROUP, SCAN_GROUP_M = 3, 1.5
SCAN_CELL_M = 8.0


def load(name: str) -> ModuleType:
    """A script beside this one, as a module."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


lib: Any = load("bed_evidence_windows")
levels: Any = load("river_levels_report")


def day_in(name: str) -> str:
    """The acquisition day in a file name; refuses a name without one, or after the event."""
    from datetime import datetime

    atl = re.search(r"ATL03_(\d{8})", name)
    gedi = re.search(r"GEDI02_A_(\d{7})", name)
    if atl:
        day = f"{datetime.strptime(atl[1], '%Y%m%d'):%Y-%m-%d}"
    elif gedi:
        day = f"{datetime.strptime(gedi[1], '%Y%j'):%Y-%m-%d}"
    else:
        raise SystemExit(f"{name}: no acquisition day in the name")
    if day >= lib.EVENT_DAY:
        raise SystemExit(f"{name}: dated {day}, not before the event")
    return day


# --- GEDI -----------------------------------------------------------------------------------------


def gedi_shots(path: Path, geoid: Any, frame: Any, to_utm: Any) -> list[dict[str, Any]]:
    """Every usable shot of one file within 90 m of the river line, above EGM2008."""
    import h5py  # type: ignore[import-untyped]

    day = day_in(path.name)
    out = []
    with h5py.File(path) as src:
        for beam in sorted(k for k in src if k.startswith("BEAM")):
            if beam in GEDI_RANGE_FAULT_BEAMS and day < GEDI_RANGE_FAULT_UNTIL:
                continue
            g = src[beam]
            h, lat, lon = (
                np.asarray(g[k], dtype=np.float64)
                for k in ("elev_lowestmode", "lat_lowestmode", "lon_lowestmode")
            )
            ok = (
                (np.asarray(g["quality_flag"]) == 1)
                & (np.asarray(g["degrade_flag"]) == 0)
                & (np.asarray(g["sensitivity"]) >= GEDI_SENSITIVITY)
                & (np.asarray(g["sensitivity"]) <= 1.0)
                & (h > lib.LOWEST_M)
                & (h < lib.HIGHEST_M)
            )
            if not ok.any():
                continue
            x, y = to_utm.transform(lon[ok], lat[ok])
            s, n = frame.inverse(np.asarray(x), np.asarray(y))
            belt = np.abs(n) <= lib.rules.BELT_M
            if not belt.any():
                continue
            up = lib.to_egm2008(h[ok], "ellipsoid", geoid.height(lat[ok], lon[ok]))
            for i in np.flatnonzero(belt):
                out.append(
                    {"day": day, "beam": beam, "s": float(s[i]), "n": float(n[i]),
                     "level_m": float(up[i])}
                )  # fmt: skip
    return out


def gedi_says(
    shots: list[dict[str, Any]], floor: F64, km_from: float, km_to: float
) -> dict[str, Any]:
    """Whether GEDI speaks against a bed at a place. It can only ever say "too high".

    A footprint is 25 m wide and placed to about 10 m, and its height is the middle of the lowest
    echo: on steep ground that lies above the lowest ground in it, by an unknown amount. So a
    shot bounds the river from above and can never show that a bed is too deep or right. One
    false low echo must not condemn a bed: it takes three shots of two days within 300 m.
    """
    middle = (np.arange(floor.size) + 0.5) * lib.rules.BIN_M
    below = []
    here = [s for s in shots if km_from * 1000.0 <= s["s"] <= km_to * 1000.0]
    for shot in here:
        near = floor[
            (np.abs(middle - shot["s"]) <= GEDI_FAVOUR_M + lib.rules.BIN_M / 2) & np.isfinite(floor)
        ]
        if near.size and float(near.min()) - shot["level_m"] > lib.rules.LIMIT_M:
            below.append(shot)
    below.sort(key=lambda s: float(s["s"]))
    against = any(
        len(group) >= GEDI_SHOTS and len({g["day"] for g in group}) >= GEDI_DAYS
        for group in ([b for b in below if 0.0 <= b["s"] - a["s"] <= GEDI_WITHIN_M] for a in below)
    )
    return {
        "verdict": "against: too high" if against else None,
        "shots": len(here),
        "days": len({s["day"] for s in here}),
        "shots_over_15_m_below_the_bed": len(below),
    }


# --- the original ICESat-2 photons ----------------------------------------------------------------


def photon_blocks(path: Path, geoid: Any) -> list[dict[str, Any]]:
    """One original file as the blocks that the river levels plan's own code reads.

    Classes are the higher of the file's confidence for land and for inland water. Photons that
    `quality_ph` marks as an artefact are dropped first: an afterpulse lies *below* the ground.
    The file's own geoid height is compared with the grid used here; over 1 m apart stops the run.
    """
    import h5py

    names = {v: k for k, v in levels.CLASSES.items()}
    out = []
    with h5py.File(path) as src:
        for beam in sorted(k for k in src if re.fullmatch(r"gt[123][lr]", k)):
            if "heights" not in src[beam] or not len(src[beam]["heights/h_ph"]):
                continue
            g = src[beam]["heights"]
            h, lat, lon = (np.asarray(g[k], np.float64) for k in ("h_ph", "lat_ph", "lon_ph"))
            time = np.asarray(g["delta_time"], np.float64)
            conf = np.asarray(g["signal_conf_ph"], dtype=np.int64)
            cls = np.maximum(conf[:, 0], conf[:, 4])
            tep = (conf == -2).any(axis=1)
            ok = np.isin(np.asarray(g["quality_ph"]), PHOTON_GOOD) & (cls >= 0) & ~tep
            check_geoid(src[beam], time, lat, lon, geoid, path.name)
            order = np.flatnonzero(ok)[np.argsort(time[ok], kind="stable")]
            if not order.size:
                continue
            jump = np.abs(np.diff(lat[order])) * 111_000.0 > PHOTON_SPLIT_M
            for part in np.split(order, np.flatnonzero(jump) + 1):
                rows = np.column_stack([lat[part], lon[part], h[part]])
                out.append(
                    {
                        "beam_name": beam,
                        "series": [
                            {"name": names[c], "data": rows[cls[part] == c].tolist()}
                            for c in np.unique(cls[part])
                            if c in names
                        ],
                    }
                )
    return out


def check_geoid(beam: Any, time: F64, lat: F64, lon: F64, geoid: Any, name: str) -> None:
    """The file's own EGM2008 height against the grid's, at the same places."""
    g = beam.get("geophys_corr")
    if g is None or "geoid" not in g or "delta_time" not in g:
        raise SystemExit(f"{name}: no geoid height with its time in the file; it cannot be checked")
    theirs, when = np.asarray(g["geoid"], np.float64), np.asarray(g["delta_time"], np.float64)
    ok = np.abs(theirs) < 200.0
    order = np.argsort(time)
    at = [np.interp(when[ok], time[order], v[order]) for v in (lat, lon)]
    inside = (when[ok] >= time.min()) & (when[ok] <= time.max())
    if not inside.any():
        raise SystemExit(f"{name}: the geoid heights in the file belong to no photon")
    apart = geoid.height(at[0][inside], at[1][inside]) - theirs[ok][inside]
    if float(np.median(np.abs(apart))) > GEOID_AGREES_M:
        raise SystemExit(f"{name}: its geoid and ours differ by {np.median(apart):.1f} m: stop")


def photon_levels(
    path: Path, geoid: Any, frame: Any, to_utm: Any, works: list[Any]
) -> list[dict[str, Any]]:
    """Levels of one original file, by the river levels plan as it stands."""
    day = day_in(path.name)
    track = re.search(r"ATL03_\d{14}_(\d{4})\d{4}", path.name)
    if track is None:
        raise SystemExit(f"{path.name}: no ground track number in the name")
    out = []
    for block in photon_blocks(path, geoid):
        for c in levels.beam_crossings(block, frame, to_utm):
            if c["level"] is None:
                continue
            x, y = to_utm.transform(c["lon"], c["lat"])
            s, n = frame.inverse(np.asarray([x]), np.asarray([y]))
            under = float(geoid.height(np.asarray([c["lat"]]), np.asarray([c["lon"]]))[0])
            km = float(s[0]) / 1000.0
            out.append(
                {
                    "source": "icesat2_atl03",
                    "date": day,
                    "pass": f"rgt{track[1]}",
                    "beam": block["beam_name"],
                    "km": round(km, 3),
                    "offset_m": round(float(n[0]), 1),
                    "level_m": round(c["level"] - under, 2),
                    "two_sided": bool(c["two_sided"]),
                    "ground_rule": c["ground_rule"],
                    "works": levels.near_works(km, works),
                }
            )
    return out


def one_witness_per_pass(
    held: list[dict[str, Any]], original: list[dict[str, Any]], read: set[tuple[str, str]]
) -> list[dict[str, Any]]:
    """Where a pass exists in both forms the original is used and the other copy is dropped."""
    kept = [
        r for r in held if not (r["source"] == "icesat2_atl03" and (r["date"], r["pass"]) in read)
    ]
    return kept + original


# --- a scan from the ground -----------------------------------------------------------------------


def scan_cells(blocks: Iterable[F64], name: str) -> dict[str, Any]:
    """Blocks of points (UTM east, north, height above the ellipsoid) as 8 m cells (A3.13).

    A cell takes the median of those points that have at least two others within 1.5 m of height
    in the same cell. A lone wrong point, however low, gives nothing. No point, no height: a scan
    shadow or water stays a gap. The cells lie on whole multiples of 8 m, so it does not matter
    in which blocks a file of 61 million points arrives.
    """
    cols, rows, heights = [], [], []
    for block in blocks:
        p = np.asarray(block, dtype=np.float64)
        p = p[np.isfinite(p).all(axis=1)]
        p = p[(p[:, 2] > lib.LOWEST_M) & (p[:, 2] < lib.HIGHEST_M)]
        cols.append(np.floor(p[:, 0] / SCAN_CELL_M).astype(np.int32))
        rows.append(np.floor(-p[:, 1] / SCAN_CELL_M).astype(np.int32))
        heights.append(p[:, 2])
    h = np.concatenate(heights) if heights else np.zeros(0)
    del heights
    if not h.size:
        raise SystemExit(f"{name}: no point with a height")
    col, row = np.concatenate(cols), np.concatenate(rows)
    del cols, rows
    west, north = int(col.min()), int(row.min())
    shape = (int(row.max()) - north + 1, int(col.max()) - west + 1)
    if shape[0] * shape[1] > 20_000_000:
        raise SystemExit(f"{name}: the points spread over too large an area; is it UTM 45N?")
    cell = (row - north) * shape[1] + (col - west)
    del row, col
    order = np.lexsort((h, cell))
    h, cell = h[order], cell[order]
    del order
    starts = np.flatnonzero(np.r_[True, np.diff(cell) != 0])
    z = np.full(shape[0] * shape[1], np.nan)
    count = np.zeros(z.size, dtype=np.int32)
    for a, b in zip(starts, np.r_[starts[1:], h.size], strict=True):
        part = h[a:b]
        count[cell[a]] = part.size
        if part.size < SCAN_GROUP:
            continue
        near = np.searchsorted(part, part + SCAN_GROUP_M, "right") - np.searchsorted(
            part, part - SCAN_GROUP_M
        )
        good = part[near >= SCAN_GROUP]
        if good.size:
            z[cell[a]] = float(np.median(good))
    return {
        "z": z.reshape(shape),
        "count": count.reshape(shape),
        "west": west * SCAN_CELL_M,
        "north": -north * SCAN_CELL_M,
        "points": int(h.size),
    }


def window_of_cells(cells: Mapping[str, Any], name: str, geoid: Any, *, epsg: int) -> Any:
    """Scan cells above the ellipsoid as a window above EGM2008. It has no day: one witness."""
    from pyproj import Transformer

    z = np.asarray(cells["z"], dtype=np.float64)
    xx, yy = np.meshgrid(
        float(cells["west"]) + (np.arange(z.shape[1]) + 0.5) * SCAN_CELL_M,
        float(cells["north"]) - (np.arange(z.shape[0]) + 0.5) * SCAN_CELL_M,
    )
    lon, lat = Transformer.from_crs(epsg, 4326, always_xy=True).transform(xx, yy)
    z = lib.to_egm2008(z, "ellipsoid", geoid.height(lat, lon))
    return lib.Window(name, None, 0.0, 1.0e6, z, xx, yy, SCAN_CELL_M)


def scan_window(points: F64, name: str, geoid: Any, *, epsg: int) -> Any:
    """A whole cloud held in memory as a window of 8 m cells."""
    return window_of_cells(scan_cells([points], name), name, geoid, epsg=epsg)


def read_scan(path: Path, geoid: Any, *, epsg: int) -> Any:
    """A scan as `scripts/bed_evidence_scan.py` left it (cells), or a small text file of points."""
    if path.suffix == ".npz":
        with np.load(path) as held:
            return window_of_cells(held, path.name.removesuffix(".cells.npz"), geoid, epsg=epsg)
    return scan_window(np.loadtxt(path, usecols=(0, 1, 2), ndmin=2), path.stem, geoid, epsg=epsg)


# --- the real run ---------------------------------------------------------------------------------


def beside_beds(
    rows: list[dict[str, Any]], floors: dict[str, F64]
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Each level beside each bed, and the plan's three variants (`river_levels_report compare`)."""
    points = []
    for r in rows:
        p = dict(r)
        length = levels.SWOT_NODE_M if r["source"] == "swot_node" else 0.0
        for name in levels.surfaces():
            at = levels.floor_at(floors[name], r["km"], length)
            p[name] = None if at is None else round(at - r["level_m"], 1)
            span = levels.floor_range(floors[name], r["km"])
            p[f"{name}_second"] = (
                None if span is None else round(levels.outside(r["level_m"], *span), 1)
            )
        raw = [p[f"{s}_30"] for s in levels.SOURCES if p[f"{s}_30"] is not None]
        p["sane"] = bool(raw) and min(abs(v) for v in raw) <= levels.SANITY_M
        points.append(p)
    backed = [p for p in points if p["ground_rule"] != "plan_only"]
    return points, {
        "as_planned": [p for p in points if p["ground_rule"] != "supported_only"],
        "supported_ground": backed,
        "supported_and_sane": [p for p in backed if p["sane"]],
    }


def held_levels(repo: Path) -> list[dict[str, Any]]:
    return [
        {**r, "km": float(r["km"]), "offset_m": float(r["offset_m"]),
         "level_m": float(r["level_m"]), "two_sided": r["two_sided"] == "True"}
        for r in levels.read_csv(repo / levels.OUT / "levels.csv")
    ]  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    repo: Path = args.repo
    raw = repo / lib.rules.RAW
    photons = sorted((raw / "atl03").glob("*.h5"))
    gedi = sorted((raw / "gedi").glob("*.h5"))
    if not photons and not gedi:
        raise SystemExit("no original laser file is held: scripts/bed_evidence_earthdata.py first")
    floors = dict(
        np.load(lib.need(args.work / "river_level_floors.npz", "scripts/bed_evidence_answer.py"))
    )
    frame, to_utm, _, works = levels.setting(repo)
    geoid = lib.Geoid.of(repo)
    original: list[dict[str, Any]] = []
    read = set()
    for path in photons:
        original += photon_levels(path, geoid, frame, to_utm, works)
        read.add((day_in(path.name), f"rgt{path.name.split('_')[2][:4]}"))
    rows = one_witness_per_pass(held_levels(repo), original, read)
    _, variants = beside_beds(rows, floors)
    found = {name: levels.analyse(chosen) for name, chosen in variants.items()}
    shots = [s for path in gedi for s in gedi_shots(path, geoid, frame, to_utm)]
    places = json.loads((repo / lib.rules.OUT / "places.json").read_text())["places"]
    by_day: dict[str, int] = defaultdict(int)
    for s in shots:
        by_day[s["day"]] += 1
    out = {
        "what": "Original laser data beside the beds (PLAN.md section 12 and Amendment 3).",
        "original_photon_files": len(photons),
        "levels_from_them": len(original),
        "river_levels_again": found,
        "what_the_river_levels_plan_alone_would_say": levels.combined(found),
        "recommended_bed": None,
        "why_no_bed_is_recommended": "PLAN.md section 9 asks for more than that finding: two "
        "thirds of the places seen, and nothing against the bed there.",
        "gedi_shots_by_day": dict(by_day),
        "gedi": [
            {
                "id": p["id"],
                **{
                    f"{bed}_{g}": gedi_says(shots, floors[f"{bed}_{g}"], p["km_from"], p["km_to"])
                    for bed in lib.rules.BEDS
                    for g in lib.rules.GRIDS
                },
            }
            for p in places
        ],
    }
    (repo / lib.rules.OUT / "laser.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
