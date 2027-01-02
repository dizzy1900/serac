"""A second look at the gorge scan at three places, sharing no code with the first (PLAN A4.7).

    uv run --with lazrs==0.9.0 python scripts/bed_evidence_scan_check.py

It reads the file again from its source into memory, checks it against the sha256 in the ledger,
takes the LAS header apart by hand, lays points on the river line with its own geometry, takes the
geoid height from the EGM2008 grid by its own interpolation and prints, for one 60 m piece at each
place, the lowest believable height within 90 m of the line. Then it prints what
`reports/bed_evidence/scan.json` says there. It writes nothing. An AI agent wrote both programs.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import urllib.request
from pathlib import Path

import numpy as np

NAME = "trisuli_lidar_full_scene_UTM_45N"
PIECES_KM = {"48.18 to 48.36": 48.24, "45.84 to 46.44": 46.14, "47.40 to 47.58": 47.46}
"""The 60 m piece that holds the middle of each place, by where it begins."""


def utm45(lon_deg: float, lat_deg: float) -> tuple[float, float]:
    """Transverse Mercator on WGS84, central meridian 87 E, by Snyder's series."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    p, d = math.radians(lat_deg), math.radians(lon_deg - 87.0)
    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    t, c, v = math.tan(p) ** 2, ep2 * math.cos(p) ** 2, d * math.cos(p)
    m = a * (
        (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * p
        - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * p)
        + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * p)
        - (35 * e2**3 / 3072) * math.sin(6 * p)
    )
    x = v + (1 - t + c) * v**3 / 6 + (5 - 18 * t + t**2 + 72 * c - 58 * ep2) * v**5 / 120
    y = v**2 / 2 + (5 - t + 9 * c + 4 * c**2) * v**4 / 24
    y += (61 - 58 * t + t**2 + 600 * c - 330 * ep2) * v**6 / 720
    return 500000.0 + k0 * n * x, k0 * (m + n * math.tan(p) * y)


def geoid_height(lon: float, lat: float) -> float:
    """EGM2008 above the ellipsoid, bilinear between cell centres of the committed window."""
    import rasterio

    with rasterio.open("data/fixtures/geoid/us_nga_egm08_25_window.tif") as src:
        grid, t = src.read(1), src.transform
    c, r = (lon - t.c) / t.a - 0.5, (lat - t.f) / t.e - 0.5
    i, j = int(r), int(c)
    u, w = r - i, c - j
    top = (1 - w) * grid[i, j] + w * grid[i, j + 1]
    low = (1 - w) * grid[i + 1, j] + w * grid[i + 1, j + 1]
    return float((1 - u) * top + u * low)


def read_points(body: bytes) -> np.ndarray:
    """x, y, z of every point, from the header fields and the three whole numbers of each record."""
    import lazrs  # type: ignore  # not in the lock file: see the top

    header_size, at, vlrs = struct.unpack_from("<HII", body, 94)
    length, count = struct.unpack_from("<HI", body, 105)
    scale = np.array(struct.unpack_from("<3d", body, 131))
    offset = np.array(struct.unpack_from("<3d", body, 155))
    recipe, p = b"", header_size
    for _ in range(vlrs):
        number, size = struct.unpack_from("<HH", body, p + 18)
        if number == 22204:
            recipe = body[p + 54 : p + 54 + size]
        p += 54 + size
    source = io.BytesIO(body)
    source.seek(at)
    reader = lazrs.LasZipDecompressor(source, recipe)
    out = np.empty((count, 3), dtype=np.float64)
    step = 1_000_000
    for start in range(0, count, step):
        n = min(step, count - start)
        raw = np.zeros(n * length, dtype=np.uint8)
        reader.decompress_many(raw)
        whole = raw.reshape(n, length)[:, :12].copy().view("<i4")
        out[start : start + n] = whole * scale + offset
    return out


def main() -> None:
    rows = [json.loads(v) for v in Path("data/manifest.jsonl").read_text().splitlines()]
    row = next(r for r in reversed(rows) if r["product_id"] == f"bed_evidence/scan/{NAME}")
    with urllib.request.urlopen(row["url"], timeout=120) as answer:
        body = answer.read()
    assert hashlib.sha256(body).hexdigest() == row["sha256"], "not the file in the ledger"
    cloud = read_points(body)
    del body
    print(len(cloud), "points")
    line = json.loads(Path("data/aoi/lhende-khola-trishuli/river_centreline.geojson").read_text())
    lonlat = line["features"][0]["geometry"]["coordinates"]
    knots = np.array([utm45(c[0], c[1]) for c in lonlat])
    leg = np.diff(knots, axis=0)
    size = np.hypot(leg[:, 0], leg[:, 1])
    far = np.r_[0.0, np.cumsum(size)]
    scans = json.loads(Path("reports/bed_evidence/scan.json").read_text())["scans"]
    first = next(s for s in scans if s["scan"] == NAME)["readings"]
    for place, km in PIECES_KM.items():
        here = (far[1:] > km * 1000 - 400) & (far[:-1] < km * 1000 + 460)
        box = np.r_[knots[:-1][here], knots[1:][here]]
        near = np.all((cloud[:, :2] > box.min(0) - 110) & (cloud[:, :2] < box.max(0) + 110), axis=1)
        some = cloud[near & (cloud[:, 2] > 0) & (cloud[:, 2] < 9000)]
        cells: dict[tuple[int, int], list[float]] = {}
        for x, y, z in some:
            cells.setdefault((math.floor(x / 8), math.ceil(y / 8)), []).append(z)
        level = {}
        for key, heights in cells.items():
            h = np.array(heights)
            company = np.array([(np.abs(h - v) <= 1.5).sum() for v in h]) >= 3
            if company.any():
                level[key] = float(np.median(h[company]))
        found = []
        for (i, j), z in level.items():
            x, y = i * 8 + 4.0, j * 8 - 4.0
            along = np.clip(
                ((x - knots[:-1, 0]) * leg[:, 0] + (y - knots[:-1, 1]) * leg[:, 1])
                / np.maximum(size, 1e-9) ** 2, 0, 1,
            )  # fmt: skip
            foot = knots[:-1] + along[:, None] * leg
            d = np.hypot(x - foot[:, 0], y - foot[:, 1])
            k = int(d.argmin())
            s = far[k] + along[k] * size[k]
            friends = sum(
                abs(level.get((i + a, j + b), math.inf) - z) <= 3
                for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b
            )  # fmt: skip
            if d[k] < 90 and km * 1000 <= s < km * 1000 + 60 and friends >= 2:
                found.append((z, float(d[k]), i, j))
        said = next((r for r in first if abs(r["km"] - km - 0.03) < 0.001), None)
        if not found:
            print(f"km {place}, piece from {km}: nothing believable; the first program: {said}")
            continue
        z, off, i, j = min(found)
        k = int(np.argmin(np.hypot(knots[:, 0] - i * 8, knots[:, 1] - j * 8)))
        up = z - geoid_height(lonlat[k][0], lonlat[k][1])
        print(
            f"km {place}, piece from {km}: lowest {z:.2f} m above the ellipsoid, {up:.2f} m above "
            f"EGM2008, {off:.0f} m from the line, {len(cells[(i, j)])} points in the cell; the "
            f"first program: {None if said is None else (said['fine'], said['offset_m'])}"
        )


if __name__ == "__main__":
    main()
