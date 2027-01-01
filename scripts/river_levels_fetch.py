"""Fetch measured river and ground levels along the Langtang corridor, each file with a ledger row.

`reports/river_levels/PLAN.md` says what is fetched and why. Nothing here needs an account:

- ICESat-2 segment heights (ATL08), inland water (ATL13) and photons (ATL03), from OpenAltimetry;
- which ICESat-2 passes exist, from NASA's granule search (CMR), which answers without a login;
- SWOT river node heights from Hydrocron. Its reaches are found by walking upstream in its own
  numbering (SWORD 17b); PO.DAAC's feature service lists another version and is not used for that;
- the EGM96 and EGM2008 geoid grids of the PROJ project.

Only passes **before 26 August 2026** are asked for. Stages, run in this order:

    passes     the list of ICESat-2 passes over the corridor's box
    atl08      segment heights and inland-water heights of every pass
    windows    where each beam pair crosses the river belt (no network; writes into reports/)
    atl03      every photon in each window, oldest pass first, until the byte limit
    swot       reaches, nodes and node heights
    geoid      the two geoid grids

    uv run python scripts/river_levels_fetch.py passes

A file that is already on disk is not fetched again, so a stage can be run twice. Answers are kept
gzipped with no time stamp, so the same answer gives the same sha256. Raw files go to
`data/raw/river_levels/`, which git ignores.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from pyproj import Transformer

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.runout.corridor import load_frame

AOI = "lhende-khola-trishuli"
EPSG = 32645
BOX = (84.95, 27.78, 85.49, 28.35)
"""West, south, east, north: the river line with about 2 km to spare."""
BEFORE = "2026-08-25T23:59:59Z"
"""Nothing acquired on or after 26 August 2026 is asked for (PLAN.md section 3)."""
RAW = "data/raw/river_levels"
OUT = "reports/river_levels"
USER_AGENT = "research-client/1.0"
ADAPTER = "scripts/river_levels_fetch.py"
ADAPTER_VERSION = "0.1.0"
ATL03_LIMIT_BYTES = 200_000_000
"""Below the plan's 250 MB, to leave room for the printed papers within 300 MB in all."""
MIN_FREE_BYTES = 7_000_000_000
"""The machine is shared: nothing is written when less than this is free."""
BELT_M = 90.0
REACH_M = 150.0
"""A window covers the track wherever it is within this distance of the river line."""
ATL08_NEAR_M = 2000.0
PAD_DEG = 0.0012

CMR = "https://cmr.earthdata.nasa.gov/search"
OA = "https://openaltimetry.earthdatacloud.nasa.gov/data/api/icesat2"
FTS = "https://fts.podaac.earthdata.nasa.gov/v1"
HYDROCRON = "https://soto.podaac.earthdatacloud.nasa.gov/hydrocron/v1/timeseries"
PROJ_CDN = "https://cdn.proj.org"

LICENCE_ICESAT2 = (
    "As the CMR collection records of ATL03, ATL08 and ATL13 version 007 state (read 2026-12-31): "
    "free and open to use without restrictions, provided the data are cited as NSIDC recommends. "
    "Fetched through OpenAltimetry, whose answers do not name the data version."
)
LICENCE_CMR = "NASA CMR search metadata; no licence is stated in the answer"
LICENCE_SWOT = (
    "NOT STATED in the CMR collection record of SWOT_L2_HR_RiverSP_D (read 2026-12-31). Understood "
    "to be open NASA and CNES data; not verified at source."
)
LICENCE_PROJ = "Public Domain, as us_nga_README.txt on cdn.proj.org states (read 2026-12-31)"
SWORD_NOTE = "The `wse` of these records is SWORD's own, read off MERIT Hydro. It is not used."
SWOT_FIELDS = (
    "node_id,reach_id,time_str,wse,wse_u,wse_r_u,width,node_q,node_q_b,dark_frac,xtrk_dist,"
    "n_good_pix,lat,lon,geoid_hght,cycle_id,pass_id,crid,sword_version"
)


def say(*parts: Any) -> None:
    print(" ".join(str(p) for p in parts), flush=True)


def git_sha(repo: Path) -> str | None:
    out = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=False
    )
    return out.stdout.strip() or None


class NoAnswerError(RuntimeError):
    """The service gave no usable answer; a `failed` ledger row says so."""


class Fetcher:
    """One request at a time. Every kept answer gets a ledger row."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self.ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=240, follow_redirects=True
        )
        self.sha = git_sha(repo)
        self.bytes_fetched = 0

    def get(
        self,
        url: str,
        path: str,
        *,
        product_id: str,
        level: str,
        licence: str,
        licence_url: str | None,
        params: dict[str, Any],
        notes: str | None = None,
        keep_plain: bool = False,
    ) -> bytes:
        """The answer of `url`, from disk if it is there, else fetched, stored and ledgered."""
        file = self.repo / path
        if file.exists():
            return file.read_bytes() if keep_plain else gzip.decompress(file.read_bytes())
        free = shutil.disk_usage(self.repo).free
        if free < MIN_FREE_BYTES:
            raise SystemExit(f"stopped: only {free / 1e9:.1f} GB free on this disk")
        response = None
        for attempt in range(3):
            try:
                response = self.client.get(url)
                if response.status_code not in (429, 500, 502, 503, 504):
                    break
            except httpx.TransportError:
                response = None
            time.sleep(5 * (attempt + 1))
        if response is None or response.status_code != 200:
            status = None if response is None else response.status_code
            self.ledger.append(
                ManifestEntry(
                    source=DataSource.source_document,
                    product_id=product_id,
                    product_level=level,
                    aoi_id=AOI,
                    url=url,
                    params={**params, "http_status": status, "attempts": 3},
                    licence=licence,
                    licence_source_url=licence_url,
                    provenance=Provenance.real,
                    status=ManifestStatus.failed,
                    adapter=ADAPTER,
                    adapter_version=ADAPTER_VERSION,
                    serac_git_sha=self.sha,
                    notes="No answer in three attempts (time-out or server error): not held.",
                )
            )
            raise NoAnswerError(f"{product_id}: no answer ({status})")
        body = response.content
        stored = body if keep_plain else gzip.compress(body, 6, mtime=0)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(stored)
        self.bytes_fetched += len(body)
        self.ledger.append(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=product_id,
                product_level=level,
                aoi_id=AOI,
                path=path,
                url=url,
                params={
                    **params,
                    "http_status": response.status_code,
                    "stored": "as received" if keep_plain else "gzip of the answer, mtime 0",
                    "answer_bytes": len(body),
                    "answer_sha256": hashlib.sha256(body).hexdigest(),
                },
                sha256=hashlib.sha256(stored).hexdigest(),
                size_bytes=len(stored),
                retrieved_at=datetime.now(tz=UTC),
                licence=licence,
                licence_source_url=licence_url,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                bbox_4326=params.get("bbox"),
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
                serac_git_sha=self.sha,
                notes=notes,
            )
        )
        time.sleep(0.25)
        return body


def box_query(box: tuple[float, float, float, float]) -> str:
    return f"minx={box[0]:.5f}&miny={box[1]:.5f}&maxx={box[2]:.5f}&maxy={box[3]:.5f}"


# --- passes ---------------------------------------------------------------------------------------


def stage_passes(repo: Path) -> None:
    fetch = Fetcher(repo)
    passes: dict[tuple[str, int], dict[str, Any]] = {}
    for product in ("ATL03", "ATL08"):
        url = (
            f"{CMR}/granules.json?short_name={product}&version=007"
            f"&bounding_box={','.join(str(v) for v in BOX)}"
            f"&temporal=2018-10-01T00:00:00Z,{BEFORE}&page_size=2000&sort_key=start_date"
        )
        body = fetch.get(
            url,
            f"{RAW}/cmr/{product.lower()}_granules.json.gz",
            product_id=f"river_levels/cmr/{product}",
            level=f"CMR granule list, {product} version 007",
            licence=LICENCE_CMR,
            licence_url=None,
            params={"bbox": BOX, "before": BEFORE},
        )
        for entry in json.loads(body)["feed"]["entry"]:
            match = re.match(
                rf"{product}_(\d{{8}})\d{{6}}_(\d{{4}})(\d{{2}})\d{{2}}_", entry["title"]
            )
            assert match, entry["title"]
            day = f"{match[1][:4]}-{match[1][4:6]}-{match[1][6:]}"
            assert entry["time_start"] < "2026-08-26", entry["title"]
            key = (day, int(match[2]))
            row = passes.setdefault(
                key, {"date": day, "rgt": key[1], "cycle": int(match[3]), "products": []}
            )
            if product not in row["products"]:
                row["products"].append(product)
    rows = [passes[key] for key in sorted(passes)]
    (repo / OUT).mkdir(parents=True, exist_ok=True)
    (repo / OUT / "passes.json").write_text(json.dumps(rows, indent=1) + "\n")
    say(len(rows), "passes;", sum("ATL08" in r["products"] for r in rows), "with an ATL08 granule")


def load_passes(repo: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads((repo / OUT / "passes.json").read_text())
    return rows


# --- ATL08 and ATL13 ------------------------------------------------------------------------------


def atl08_path(row: dict[str, Any], product: str = "atl08") -> str:
    return f"{RAW}/icesat2_{product}/{product}_{row['date']}_rgt{row['rgt']:04d}.json.gz"


def stage_atl08(repo: Path) -> None:
    fetch = Fetcher(repo)
    for row in load_passes(repo):
        for product in ("atl08", "atl13"):
            url = (
                f"{OA}/{product}?date={row['date']}&{box_query(BOX)}"
                f"&trackId={row['rgt']}&outputFormat=json"
            )
            try:
                body = fetch.get(
                    url,
                    atl08_path(row, product),
                    product_id=f"river_levels/{product}/{row['date']}_rgt{row['rgt']:04d}",
                    level=f"ICESat-2 {product.upper()} as served by OpenAltimetry",
                    licence=LICENCE_ICESAT2,
                    licence_url=f"{CMR}/collections.umm_json?short_name={product.upper()}&version=007",
                    params={"bbox": BOX, "date": row["date"], "rgt": row["rgt"]},
                )
            except NoAnswerError as error:
                say(error)
                continue
            series = json.loads(body).get("series", [])
            count = sum(
                len(v) for s in series for k, v in s.items() if isinstance(v, list) and k != "beam"
            )
            say(product, row["date"], row["rgt"], count, "points")


# --- windows --------------------------------------------------------------------------------------


def stage_windows(repo: Path) -> None:
    """Where each beam pair's track comes within `REACH_M` of the river line.

    A beam's track is a straight line fitted to its ATL08 points in the box. That is good to a few
    tens of metres over 60 km, and the windows are padded by more.
    """
    frame = load_frame(repo / "data" / "aoi" / AOI, EPSG)
    to_utm = Transformer.from_crs(4326, EPSG, always_xy=True)
    windows: list[dict[str, Any]] = []
    skipped = {"beam_without_atl08": 0, "no_atl08_within_2km": 0, "pass_without_atl08": 0}
    skipped["pass_not_answered"] = 0
    for row in load_passes(repo):
        if not (repo / atl08_path(row)).exists():
            skipped["pass_not_answered"] += 1
            continue
        series = json.loads(gzip.decompress((repo / atl08_path(row)).read_bytes()))["series"]
        points = {
            s["beam"]: np.asarray(s["lat_lon_elev_canopy"], dtype=np.float64).reshape(-1, 4)
            for s in series
        }
        if not any(len(p) for p in points.values()):
            skipped["pass_without_atl08"] += 1
            continue
        for pair in ("gt1", "gt2", "gt3"):
            boxes: list[list[float]] = []
            for beam in (pair + "l", pair + "r"):
                p = points.get(beam, np.empty((0, 4)))
                if len(p) < 2 or np.ptp(p[:, 0]) < 0.01:
                    skipped["beam_without_atl08"] += 1
                    continue
                slope, intercept = np.polyfit(p[:, 0], p[:, 1], 1)
                lat = np.arange(BOX[1], BOX[3], 0.00018)  # about 20 m
                lon = intercept + slope * lat
                inside = (lon > BOX[0]) & (lon < BOX[2])
                x, y = to_utm.transform(lon, lat)
                s, n = frame.inverse(np.asarray(x), np.asarray(y))
                near = inside & (np.abs(n) <= REACH_M) & (s > 0) & (s < 100_000.0)
                px, py = to_utm.transform(p[:, 1], p[:, 0])
                edges = np.flatnonzero(np.diff(np.concatenate([[0], near.astype(int), [0]])))
                for start, stop in zip(edges[::2], edges[1::2], strict=True):
                    mid = (start + stop) // 2
                    if np.min(np.hypot(px - x[mid], py - y[mid])) > ATL08_NEAR_M:
                        other = points.get(pair + ("r" if beam.endswith("l") else "l"))
                        ox, oy = (
                            to_utm.transform(other[:, 1], other[:, 0]) if len(other) else ([], [])
                        )
                        if not len(ox) or np.min(np.hypot(ox - x[mid], oy - y[mid])) > ATL08_NEAR_M:
                            skipped["no_atl08_within_2km"] += 1
                            continue
                    boxes.append(
                        [
                            float(lon[start:stop].min()) - PAD_DEG,
                            float(lat[start]) - PAD_DEG,
                            float(lon[start:stop].max()) + PAD_DEG,
                            float(lat[stop - 1]) + PAD_DEG,
                            float(s[start:stop].min()),
                            float(s[start:stop].max()),
                        ]
                    )
            boxes.sort(key=lambda b: b[1])
            merged: list[list[float]] = []
            for b in boxes:
                if (
                    merged
                    and b[1] <= merged[-1][3]
                    and b[0] <= merged[-1][2]
                    and b[2] >= merged[-1][0]
                ):
                    m = merged[-1]
                    merged[-1] = [
                        min(m[0], b[0]), m[1], max(m[2], b[2]), max(m[3], b[3]),
                        min(m[4], b[4]), max(m[5], b[5]),
                    ]  # fmt: skip
                else:
                    merged.append(b)
            for k, b in enumerate(merged):
                windows.append(
                    {
                        "date": row["date"],
                        "rgt": row["rgt"],
                        "pair": pair,
                        "k": k,
                        "box": [round(v, 5) for v in b[:4]],
                        "km_from": round(b[4] / 1000.0, 2),
                        "km_to": round(b[5] / 1000.0, 2),
                    }
                )
    out = {
        "windows": windows,
        "left_out": skipped,
        "reach_m": REACH_M,
        "atl08_near_m": ATL08_NEAR_M,
    }
    (repo / OUT / "crossing_windows.json").write_text(json.dumps(out, indent=1) + "\n")
    track_km = sum((w["box"][3] - w["box"][1]) * 111.0 for w in windows)
    say(len(windows), "windows,", round(track_km, 1), "km of latitude;", skipped)


# --- ATL03 ----------------------------------------------------------------------------------------


def atl03_path(w: dict[str, Any]) -> str:
    return f"{RAW}/icesat2_atl03/atl03_{w['date']}_rgt{w['rgt']:04d}_{w['pair']}_{w['k']}.json.gz"


def stage_atl03(repo: Path) -> None:
    fetch = Fetcher(repo)
    windows = json.loads((repo / OUT / "crossing_windows.json").read_text())["windows"]
    windows.sort(key=lambda w: (w["date"], w["rgt"], w["pair"], w["k"]))
    held = sum(
        json.loads(line)["params"].get("answer_bytes", 0)
        for line in (repo / "data" / "manifest.jsonl").read_text().splitlines()
        if '"river_levels/atl03/' in line
    )
    for i, w in enumerate(windows):
        if held + fetch.bytes_fetched > ATL03_LIMIT_BYTES:
            say("STOPPED at the byte limit before", w["date"], "window", i, "of", len(windows))
            break
        box = tuple(w["box"])
        url = (
            f"{OA}/atl03?date={w['date']}&{box_query(box)}&trackId={w['rgt']}"
            "&photonConfidence=noise,buffer,low,medium,high&sampling=false&outputFormat=json"
        )
        try:
            body = fetch.get(
                url,
                atl03_path(w),
                product_id=f"river_levels/atl03/{w['date']}_rgt{w['rgt']:04d}_{w['pair']}_{w['k']}",
                level="ICESat-2 ATL03 photons as served by OpenAltimetry",
                licence=LICENCE_ICESAT2,
                licence_url=f"{CMR}/collections.umm_json?short_name=ATL03&version=007",
                params={"bbox": box, "date": w["date"], "rgt": w["rgt"], "pair": w["pair"]},
            )
        except NoAnswerError as error:
            say(error)
            continue
        if i % 20 == 0:
            say(i, "of", len(windows), w["date"], len(body), "bytes;", held + fetch.bytes_fetched)
    say("fetched now:", fetch.bytes_fetched, "bytes; held before:", held)


# --- SWOT -----------------------------------------------------------------------------------------


SWOT_START_REACH = "45243601321"
"""A reach west of the corridor in SWORD version 17b, which Hydrocron uses. The walk through
neighbouring reaches, up and down, starts here and keeps those inside `SWOT_REGION`. The feature service lists version 16,
whose numbers mean other reaches."""
SWOT_REACH_FIELDS = (
    "reach_id,time_str,p_lat,p_lon,p_n_nodes,rch_id_up,rch_id_dn,p_dist_out,wse,wse_u,reach_q"
)
SWOT_REGION = (84.25, 27.55, 85.55, 28.45)
SWOT_MAX_REACHES = 150


def hydrocron_csv(body: bytes) -> list[dict[str, str]]:
    text = (json.loads(body).get("results") or {}).get("csv") or ""
    return list(csv.DictReader(io.StringIO(text)))


def stage_swot(repo: Path) -> None:
    """Walk the river network reach by reach in Hydrocron's own numbering, then fetch every node."""
    fetch = Fetcher(repo)
    span = f"start_time=2023-01-01T00:00:00Z&end_time={BEFORE}&output=csv"
    queue, seen, reaches = [SWOT_START_REACH], set(), []
    while queue and len(seen) < SWOT_MAX_REACHES:
        reach_id = queue.pop(0)
        if reach_id in seen:
            continue
        seen.add(reach_id)
        try:
            body = fetch.get(
                f"{HYDROCRON}?feature=Reach&feature_id={reach_id}&{span}&fields={SWOT_REACH_FIELDS}",
                f"{RAW}/swot/hydrocron_reach_{reach_id}.json.gz",
                product_id=f"river_levels/swot/hydrocron_reach_{reach_id}",
                level="SWOT L2 HR RiverSP reach time series as served by Hydrocron",
                licence=LICENCE_SWOT,
                licence_url=f"{CMR}/collections.umm_json?short_name=SWOT_L2_HR_RiverSP_D",
                params={"reach_id": reach_id, "before": BEFORE},
            )
        except NoAnswerError as error:
            say(error)
            continue
        rows = hydrocron_csv(body)
        if not rows:
            continue
        lat, lon = float(rows[0]["p_lat"]), float(rows[0]["p_lon"])
        if not (
            SWOT_REGION[0] <= lon <= SWOT_REGION[2] and SWOT_REGION[1] <= lat <= SWOT_REGION[3]
        ):
            continue
        in_box = BOX[0] <= lon <= BOX[2] and BOX[1] <= lat <= BOX[3]
        reaches.append(
            {
                "reach_id": reach_id,
                "lat": lat,
                "lon": lon,
                "nodes": int(float(rows[0]["p_n_nodes"])),
                "in_box": in_box,
            }
        )
        say("reach", reach_id, lat, lon, rows[0]["p_n_nodes"], "nodes", "in box" if in_box else "")
        for column in ("rch_id_up", "rch_id_dn"):
            queue.extend(r.strip() for r in rows[0][column].split(",") if r.strip().isdigit())
    nodes = [
        {"node_id": f"{r['reach_id'][:10]}{i:03d}{r['reach_id'][10]}", "reach_id": r["reach_id"]}
        for r in reaches
        if r["in_box"]
        for i in range(1, r["nodes"] + 1)
    ]
    (repo / OUT / "swot_nodes.json").write_text(
        json.dumps({"sword_version": "17b", "reaches": reaches, "nodes": nodes}, indent=1) + "\n"
    )
    say(len(reaches), "reaches walked,", len(nodes), "nodes in the box")
    for i, node in enumerate(nodes):
        try:
            fetch.get(
                f"{HYDROCRON}?feature=Node&feature_id={node['node_id']}&{span}&fields={SWOT_FIELDS}",
                f"{RAW}/swot/hydrocron_node_{node['node_id']}.json.gz",
                product_id=f"river_levels/swot/hydrocron_node_{node['node_id']}",
                level="SWOT L2 HR RiverSP node time series as served by Hydrocron",
                licence=LICENCE_SWOT,
                licence_url=f"{CMR}/collections.umm_json?short_name=SWOT_L2_HR_RiverSP_D",
                params={"node_id": node["node_id"], "before": BEFORE},
            )
        except NoAnswerError as error:
            say(error)
        if i % 25 == 0:
            say(i, "of", len(nodes), "nodes")


# --- geoid ----------------------------------------------------------------------------------------


def stage_geoid(repo: Path) -> None:
    """EGM96 whole (2.7 MB). Of EGM2008 (81 MB) only the cells over the box, read by byte range."""
    import rasterio
    from rasterio.windows import from_bounds

    fetch = Fetcher(repo)
    fetch.get(
        f"{PROJ_CDN}/us_nga_egm96_15.tif",
        f"{RAW}/geoid/us_nga_egm96_15.tif",
        product_id="river_levels/geoid/us_nga_egm96_15.tif",
        level="geoid height grid, PROJ-data",
        licence=LICENCE_PROJ,
        licence_url=f"{PROJ_CDN}/us_nga_README.txt",
        params={},
        keep_plain=True,
    )
    path = f"{RAW}/geoid/us_nga_egm08_25_window.tif"
    if (repo / path).exists():
        say("geoid grids held")
        return
    url = f"{PROJ_CDN}/us_nga_egm08_25.tif"
    bounds = (BOX[0] - 0.25, BOX[1] - 0.25, BOX[2] + 0.25, BOX[3] + 0.25)
    with rasterio.Env(GDAL_HTTP_USERAGENT=USER_AGENT), rasterio.open(f"/vsicurl/{url}") as src:
        window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
        data = src.read(1, window=window)
        profile = {
            "driver": "GTiff",
            "dtype": data.dtype,
            "count": 1,
            "height": data.shape[0],
            "width": data.shape[1],
            "crs": src.crs,
            "transform": src.window_transform(window),
        }
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(repo / path, "w", **profile) as dst:
        dst.write(data, 1)
    stored = (repo / path).read_bytes()
    fetch.ledger.append(
        ManifestEntry(
            source=DataSource.source_document,
            product_id="river_levels/geoid/us_nga_egm08_25_window.tif",
            product_level="geoid height grid, PROJ-data; a window read by byte range",
            aoi_id=AOI,
            path=path,
            url=url,
            params={"mode": "window", "bbox": bounds, "shape": list(data.shape)},
            sha256=hashlib.sha256(stored).hexdigest(),
            size_bytes=len(stored),
            retrieved_at=datetime.now(tz=UTC),
            licence=LICENCE_PROJ,
            licence_source_url=f"{PROJ_CDN}/us_nga_README.txt",
            provenance=Provenance.real,
            status=ManifestStatus.fetched,
            bbox_4326=bounds,
            adapter=ADAPTER,
            adapter_version=ADAPTER_VERSION,
            serac_git_sha=fetch.sha,
            notes="The sha256 is of the window as written here, not of the remote file.",
        )
    )
    say("EGM2008 window", data.shape, float(data.min()), float(data.max()))


STAGES = {
    "passes": stage_passes,
    "atl08": stage_atl08,
    "windows": stage_windows,
    "atl03": stage_atl03,
    "swot": stage_swot,
    "geoid": stage_geoid,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=sorted(STAGES))
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    STAGES[args.stage](args.repo)


if __name__ == "__main__":
    main()
