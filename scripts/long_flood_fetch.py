"""Fetch what the comparison with the Teton Dam flood of 1976 needs, and ledger every file.

    python scripts/long_flood_fetch.py reports   # four reports of the agencies
    python scripts/long_flood_fetch.py ground    # two USGS elevation tiles, 95 MB
    python scripts/long_flood_fetch.py bed       # the 60 m bed that the runs read, from the tiles

Plan: `reports/runout/LONG_FLOOD_PLAN.md`. Needs the network and no account. The reports and tiles
go to `data/raw/long_flood/`, which git ignores; a file that is already there is hashed and not
fetched again. Two things are committed, in `data/fixtures/long_flood/`:

* `teton_1976.json`: the measurements, copied out by hand from page images of the reports;
* `bed_60m.tif`: the mean of the USGS 1 arc-second elevation over each 60 m cell of the corridor,
  in centimetres above 1,300 m (NAVD 88, UTM zone 12 N). Nothing else was done to it.

All of it is the work of U.S. Government agencies and in the public domain. Written by an AI agent;
no person has reviewed it.
"""

from __future__ import annotations

import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import rasterio
from numpy.typing import NDArray
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file  # noqa: E402
from serac.domain.manifest import (  # noqa: E402
    DataSource,
    ManifestEntry,
    ManifestStatus,
    Provenance,
)

ADAPTER = "scripts/long_flood_fetch.py"
VERSION = "0.1.0"
AGENT = "serac-long-flood/0.1"
RAW = "data/raw/long_flood"
FIXTURES = "data/fixtures/long_flood"
LICENCE = "Public domain (work of the U.S. Government)"

REPORTS = {
    "usgs_ofr_77-765.pdf": (
        "https://pubs.usgs.gov/of/1977/0765/report.pdf",
        "Ray and Kjelstrom (1978): arrivals, gauge records, peaks, cross-sections, reservoir",
    ),
    "hec_rd-5.pdf": (
        "https://www.hec.usace.army.mil/publications/ResearchDocuments/RD-5.pdf",
        "Gundlach and Thomas (1977): outflow at the dam from the observed reservoir stages",
    ),
    "usgs_wri_80-44.pdf": (
        "https://pubs.usgs.gov/wri/1980/0044/report.pdf",
        "Land (1980): four dam-break models against the first 9 miles of the flood",
    ),
    "usbr_flood_travel_time.pdf": (
        "https://www.usbr.gov/pn/snakeriver/dams/uppersnake/teton/4_Flood%20Travel%20Time_508.pdf",
        "U.S. Bureau of Reclamation: a display panel with arrival times",
    ),
}
TILE = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/{0}/USGS_1_{0}.tif"
TILES = ("n44w112", "n44w113")

CRS = "EPSG:26912"
CELL_M = 60
WEST_M, NORTH_M, COLUMNS, ROWS = 370320, 4871880, 1440, 1700
"""The box: 86.4 by 102 km, a whole number of cells at 60 and at 120 m."""
BASE_M, NO_GROUND = 1300.0, 65535
CORRIDOR = (
    (456480, 4861200), (455000, 4860400), (453300, 4860800), (450500, 4857500), (445000, 4855500),
    (439500, 4851500), (437500, 4848000), (436500, 4842000), (428000, 4838000), (421500, 4833000),
    (419500, 4822000), (417500, 4814000), (413500, 4806000), (410500, 4797000), (405500, 4789000),
    (398000, 4783500), (389500, 4777000), (383000, 4773000), (377000, 4770500), (370500, 4770500),
    (370500, 4777500), (376000, 4782500), (383000, 4788500), (391000, 4793000), (398500, 4800500),
    (401000, 4808500), (404500, 4816500), (407500, 4824000), (404500, 4832000), (402000, 4838000),
    (401500, 4848000), (408000, 4855500), (418000, 4858000), (424000, 4863000), (434000, 4868500),
    (446000, 4871500), (452500, 4869500), (454800, 4864500), (456480, 4862600),
)  # fmt: skip
"""Drawn by hand, wide of the flooded area on plate 1 of the report. It begins just below what is
left of the dam and ends about 6 km beyond the gauge near Blackfoot, in the south-west."""


def ledger(
    path: str, url: str, what: str, *, source: DataSource, params: dict[str, object]
) -> None:
    target = REPO / path
    entry = ManifestEntry(
        source=source,
        product_id=f"long_flood/{target.name}",
        product_level=what,
        path=path,
        url=url,
        params=params,
        sha256=sha256_of_file(target),
        size_bytes=target.stat().st_size,
        retrieved_at=datetime.fromtimestamp(target.stat().st_mtime, tz=UTC),
        licence=LICENCE,
        provenance=Provenance.real,
        status=ManifestStatus.fetched,
        adapter=ADAPTER,
        adapter_version=VERSION,
    )
    JsonlManifestLedger(REPO / "data" / "manifest.jsonl").append(entry)
    sys.stdout.write(f"ledgered {path} {entry.sha256} {entry.size_bytes} B\n")


def have(path: str, url: str) -> None:
    """Fetch `url` to `path` unless a file is there."""
    target = REPO / path
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=300) as response:
        target.write_bytes(response.read())


def fetch_reports() -> None:
    for name, (url, what) in REPORTS.items():
        path = f"{RAW}/reports/{name}"
        have(path, url)
        ledger(path, url, what, source=DataSource.source_document, params={"stored": "as received"})
    ledger(
        f"{FIXTURES}/teton_1976.json",
        REPORTS["usgs_ofr_77-765.pdf"][0],
        "Arrivals, peaks, gauge records, reservoir stages and cross-sections of the 1976 flood",
        source=DataSource.source_document,
        params={"stored": "copied out by hand from page images", "pages": "4, 5, 7, 11, 13, 33-36"},
    )


def fetch_ground() -> None:
    for tile in TILES:
        path = f"{RAW}/ground/USGS_1_{tile}.tif"
        have(path, TILE.format(tile))
        ledger(
            path,
            TILE.format(tile),
            "USGS 3D Elevation Program, 1 arc-second, GeoTIFF, metres NAVD 88",
            source=DataSource.source_document,
            params={"stored": "as received", "path": "current, which moves"},
        )


def build_bed() -> tuple[NDArray[np.uint16], rasterio.Affine]:
    """Centimetres above `BASE_M` of every 60 m cell in the corridor; `NO_GROUND` outside it."""
    transform = from_origin(WEST_M, NORTH_M, CELL_M, CELL_M)
    height = np.full((ROWS, COLUMNS), np.nan, dtype=np.float32)
    for tile in TILES:
        part = np.full_like(height, np.nan)
        with rasterio.open(REPO / RAW / "ground" / f"USGS_1_{tile}.tif") as source:
            reproject(
                rasterio.band(source, 1),
                part,
                dst_transform=transform,
                dst_crs=CRS,
                dst_nodata=np.nan,
                resampling=Resampling.average,
            )
        height = np.where(np.isnan(height), part, height)
    ring = {"type": "Polygon", "coordinates": [[*CORRIDOR, CORRIDOR[0]]]}
    inside = rasterize([(ring, 1)], out_shape=height.shape, transform=transform) == 1
    if np.isnan(height[inside]).any():
        raise ValueError("the tiles leave holes in the corridor")
    bed = np.full(height.shape, NO_GROUND, dtype=np.uint16)
    bed[inside] = np.round((height[inside].astype(np.float64) - BASE_M) * 100.0).astype(np.uint16)
    return bed, transform


def write_bed() -> None:
    bed, transform = build_bed()
    path = f"{FIXTURES}/bed_60m.tif"
    with rasterio.open(
        REPO / path, "w", driver="GTiff", width=COLUMNS, height=ROWS, count=1, dtype="uint16",
        crs=CRS, transform=transform, nodata=NO_GROUND, compress="deflate", predictor=2, zlevel=9,
        tiled=True,
    ) as out:  # fmt: skip
        out.write(bed, 1)
    ledger(
        path,
        TILE.format(TILES[0]),
        "Mean elevation of 60 m cells in the corridor of the 1976 flood, cm above 1,300 m NAVD 88",
        source=DataSource.source_document,
        params={"from": [f"{RAW}/ground/USGS_1_{t}.tif" for t in TILES], "step": "cell means"},
    )


def main(argv: list[str]) -> int:
    steps = {"reports": fetch_reports, "ground": fetch_ground, "bed": write_bed}
    for name in argv or list(steps):
        steps[name]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
