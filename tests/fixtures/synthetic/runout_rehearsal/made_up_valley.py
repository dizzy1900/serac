"""A MADE-UP valley for the dress rehearsal of the runout ensemble. SYNTHETIC: it is no place.

No number here was taken from the ground at Langtang. What it shares with the registered corridor is
its size: about 100 km of river, a strip 1.5 km to each side, and 1,203,579 cells of 60 m, or
4,812,210 of 30 m. Everything else is invented: the course, the heights, the widths, and where the
gorges, drops, side valleys and false walls are. It lies in the sea off West Africa, where there is
no valley.

It has features of the kinds that a repaired river bed brings:

* gorges narrower than a cell, and a wide flat stretch near the end;
* drops of 20 to 60 m;
* side valleys that drain into the river;
* side valleys that leave the corridor for good, so that the bed opens side outlets;
* a gully that leaves the corridor and comes back, so that the bed adds ground;
* false walls across the river, marked as patched, so that the repair has to cut through them.

`write_aoi` writes the map. The other functions take the place of those that read elevation data in
`serac.models.runout.bed_choice`. **The rehearsal uses this file in a scratch copy of the repository
only.** There it is `serac.models.runout.made_up_valley`.
"""

from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray
from pyproj import Transformer
from scipy.ndimage import gaussian_filter
from scipy.optimize import brentq
from shapely.geometry import LineString, mapping

from serac.domain.geo import GridSpec
from serac.models.runout.bed import FLM_ASTER, FLM_TANDEMX, NativeLayers, Structure
from serac.models.runout.corridor import CorridorFrame, load_frame
from serac.pipelines.grid import to_affine

F64 = NDArray[np.float64]

AOI_ID = "made-up-valley-rehearsal"
BED_NAME = "made-up-valley"
WHERE = Path("tests/fixtures/synthetic") / AOI_ID
DEM_NAME = "made-up-valley-elevation.tif"
SAID = "SYNTHETIC: a made-up valley for a rehearsal. It is no place."

EPSG = 32631
ROWS, COLS, CELL_M = 2285, 2106, 30.0
X_MIN, Y_MIN = 300_000.0, 120_000.0
LENGTH_M = 100_000.0
HALF_WIDTH_M = 1500.0

WALL = 0.6
GORGES_M = ((18_000.0, 21_000.0), (42_500.0, 45_500.0), (69_500.0, 73_000.0))
WIDE_M = (88_500.0, 96_000.0)
DROPS = ((9_400.0, 45.0), (27_200.0, 30.0), (52_500.0, 60.0), (83_000.0, 20.0))
DRAIN_IN = ((13_000.0, 1), (34_000.0, -1), (58_000.0, 1), (77_500.0, -1))
LEAVE = ((48_000.0, 1), (64_500.0, -1))
GULLY = (37_500.0, 39_500.0, 1)
FALSE_WALLS = ((18_600.0, 1500.0, 40.0), (43_600.0, 600.0, 70.0), (70_400.0, 1600.0, 55.0))
REAL_BUMP = (31_000.0, 240.0, 15.0)
TRANSECTS = {"made-up-one": 15.5, "made-up-two": 36.0, "made-up-three": 61.0, "made-up-four": 92.0}
"""Where an arrival is read, in km along the river."""


def grid() -> GridSpec:
    return GridSpec(
        aoi_id=AOI_ID,
        epsg=EPSG,
        resolution_m=CELL_M,
        x_min=X_MIN,
        y_min=Y_MIN,
        x_max=X_MIN + COLS * CELL_M,
        y_max=Y_MIN + ROWS * CELL_M,
        width=COLS,
        height=ROWS,
    )


def course() -> F64:
    """The river line: a swinging line from the north-east corner to the south-west one."""
    a = np.array([X_MIN + 0.90 * COLS * CELL_M, Y_MIN + 0.93 * ROWS * CELL_M])
    b = np.array([X_MIN + 0.12 * COLS * CELL_M, Y_MIN + 0.08 * ROWS * CELL_M])
    t = np.linspace(0.0, 1.0, 4001)
    along = (b - a) / np.linalg.norm(b - a)
    across = np.array([-along[1], along[0]])
    swing = np.sin(3.0 * np.pi * t) + 0.35 * np.sin(11.0 * np.pi * t + 0.6) * np.sin(np.pi * t)

    def line(size: float) -> F64:
        out: F64 = a + t[:, None] * (b - a) + size * swing[:, None] * across
        return out

    def excess(size: float) -> float:
        return float(np.hypot(*np.diff(line(size), axis=0).T).sum()) - LENGTH_M

    return line(float(brentq(excess, 100.0, 15_000.0)))


def write_aoi(repo: Path) -> Path:
    """The map: corridor, river line, transects and grid, under `data/aoi/` of a scratch copy."""
    folder = repo / "data" / "aoi" / AOI_ID
    folder.mkdir(parents=True, exist_ok=True)
    back = Transformer.from_crs(EPSG, 4326, always_xy=True)
    river = LineString(course()[::4])

    def degrees(shape: Any) -> dict[str, Any]:
        from shapely.ops import transform

        return dict(mapping(transform(back.transform, shape)))

    def write(name: str, features: list[dict[str, Any]]) -> None:
        document = {"type": "FeatureCollection", "name": SAID, "features": features}
        (folder / name).write_text(json.dumps(document) + "\n", encoding="utf-8")

    def feature(shape: Any, **properties: Any) -> dict[str, Any]:
        return {
            "type": "Feature",
            "properties": {"provenance": "synthetic", **properties},
            "geometry": degrees(shape),
        }

    write("river_centreline.geojson", [feature(river)])
    write("corridor.geojson", [feature(river.buffer(HALF_WIDTH_M))])
    write(
        "transects.geojson",
        [
            feature(river.interpolate(1000.0 * km), id=name, chainage_km=km)
            for name, km in TRANSECTS.items()
        ],
    )
    (folder / "grid.json").write_text(grid().model_dump_json(indent=2) + "\n", encoding="utf-8")
    return folder


def river_level(s: F64) -> F64:
    """Height of the valley floor, without roughness: steep at the top, with the drops."""
    level = 250.0 + 4050.0 * np.exp(-s / 24_000.0) + 0.0012 * (LENGTH_M - s)
    for at, height in DROPS:
        level = level + height / (1.0 + np.exp(np.clip((s - at) / 20.0, -50.0, 50.0)))
    return np.asarray(level, dtype=np.float64)


def _trough(z: F64, x: F64, y: F64, line: F64, heights: F64, side: float = 0.7) -> None:
    """Lower `z` in place to a trough along `line`, whose floor has `heights` at its corners."""
    for (x0, y0), (x1, y1), h0, h1 in zip(
        line[:-1], line[1:], heights[:-1], heights[1:], strict=True
    ):
        length = float(np.hypot(x1 - x0, y1 - y0))
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        d = (x - x0) * ux + (y - y0) * uy
        e = np.abs(-(x - x0) * uy + (y - y0) * ux)
        near = (d >= -60.0) & (d <= length + 60.0) & (e < 2000.0)
        floor = h0 + (h1 - h0) * np.clip(d / length, 0.0, 1.0) + side * np.maximum(e - 60.0, 0.0)
        z[near] = np.minimum(z, floor)[near]


@functools.lru_cache(maxsize=1)
def ground(repo: Path) -> dict[str, Any]:
    """`true` ground, and `seen`: the same with false walls across the river, `patched` there."""
    frame = load_frame(repo / "data" / "aoi" / AOI_ID, EPSG)
    g = grid()
    x, y = np.meshgrid(
        g.x_min + CELL_M * (np.arange(COLS) + 0.5), g.y_max - CELL_M * (np.arange(ROWS) + 0.5)
    )
    s, n = frame.inverse(x, y)
    off = np.abs(n)
    level = river_level(s)
    half = np.full_like(s, 60.0)
    wall = np.full_like(s, WALL)
    for low, high in GORGES_M:
        here = (s > low) & (s < high)
        half[here], wall[here] = 20.0, 1.4
    here = (s > WIDE_M[0]) & (s < WIDE_M[1])
    half[here] = 400.0
    up = np.maximum(off - half, 0.0)
    steep = np.minimum(up, 150.0)
    z = level + steep * wall + np.minimum(up - steep, 2400.0) * WALL
    z += 0.05 * np.maximum(up - 2550.0, 0.0)

    def place(at: float, out_m: float) -> F64:
        px, py = frame.forward(np.asarray([at]), np.asarray([out_m]))
        return np.array([float(px[0]), float(py[0])])

    def floor(at: float) -> float:
        return float(river_level(np.asarray([at]))[0])

    for at, hand in DRAIN_IN:
        line = np.array([place(at, 0.0), place(at, hand * 6000.0)])
        _trough(z, x, y, line, np.array([floor(at) + 2.0, floor(at) + 2.0 + 0.12 * 6000.0]))
    for at, hand in LEAVE:
        crest = floor(at) + WALL * 940.0 - 8.0
        line = np.array([place(at, hand * 1000.0), place(at, hand * 60_000.0)])
        _trough(z, x, y, line, np.array([crest, crest - 0.03 * 59_000.0]))
    first, last, hand = GULLY
    crest = floor(first) + WALL * 940.0 - 8.0
    line = np.array(
        [
            place(first, hand * 1000.0),
            place(first, hand * 1900.0),
            place(last, hand * 1900.0),
            place(last, 0.0),
        ]
    )
    _trough(z, x, y, line, np.array([crest, crest - 40.0, crest - 120.0, floor(last) + 2.0]))
    rough = gaussian_filter(np.random.default_rng(20270101).normal(size=z.shape), 1.5)
    z += 1.2 * rough / rough.std()
    at, long, high = REAL_BUMP
    bump = (s > at) & (s < at + long) & (off < 300.0)
    z[bump] = np.maximum(z, floor(at) + high)[bump]
    seen, patched = z.copy(), np.zeros(z.shape, dtype=bool)
    for at, long, high in FALSE_WALLS:
        here = (s > at) & (s < at + long) & (off < 500.0)
        seen[here] = np.maximum(z, floor(at) + high)[here]
        patched |= here
    return {"true": np.round(z), "seen": np.round(seen, 1), "patched": patched}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_elevation(repo: Path) -> Path:
    """The elevation file, with the false walls in it, and its sha256 beside it."""
    path = repo / WHERE / DEM_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path, "w", driver="GTiff", dtype="float32", count=1, width=COLS, height=ROWS,
        crs=f"EPSG:{EPSG}", transform=to_affine(grid()), nodata=float("nan"),
        compress="zstd", predictor=3, tiled=True,
    ) as out:  # fmt: skip
        out.write(ground(repo)["seen"].astype(np.float32), 1)
        out.update_tags(description=SAID, provenance="synthetic")
    path.with_suffix(".sha256").write_text(sha256_of(path) + "\n", encoding="utf-8")
    return path


# -- in place of the functions that read elevation data --------------------------------------------


def find_corridor_dem(repo: Path) -> tuple[Path, str]:
    """The made-up file, if its bytes are those that were written down."""
    path = repo / WHERE / DEM_NAME
    found, wanted = sha256_of(path), path.with_suffix(".sha256").read_text("utf-8").strip()
    if found != wanted:
        raise FileNotFoundError(f"{path.name} hashes to {found[:12]}, not {wanted[:12]}")
    return path, found


def load_native_layers(
    repo: Path, grid: GridSpec, dem_path: Path, *, aoi_id: str
) -> tuple[NativeLayers, dict[str, NDArray[Any]]]:
    """What `bed_layers.load_native_layers` gives, on the 30 m grid that lies under `grid`."""
    from serac.models.runout.bed_layers import native_grid
    from serac.models.runout.terrain import reproject_dem

    fine = native_grid(grid)
    made = ground(repo)
    down = round((fine.y_max - (Y_MIN + ROWS * CELL_M)) / CELL_M)
    right = round((X_MIN - fine.x_min) / CELL_M)

    def on_it(values: NDArray[Any], nothing: float) -> NDArray[Any]:
        out = np.full((fine.height, fine.width), nothing, dtype=np.float64)
        out[down : down + ROWS, right : right + COLS] = values
        return out

    seen = np.asarray(reproject_dem(dem_path, fine), dtype=np.float64)
    true = on_it(made["true"], np.nan)
    flm = on_it(np.where(made["patched"], FLM_ASTER, FLM_TANDEMX), 255).astype(np.uint8)
    layers = NativeLayers(
        resolution_m=CELL_M,
        glo=seen,
        flm=flm,
        hem=np.where(np.isfinite(true), 1.0, np.nan),
        aw3d=true,
    )
    return layers, {"glo_nearest": seen, "aw3d_nearest": true, "srtm": true}


def load_structures(path: Path, frame: CorridorFrame) -> tuple[Structure, ...]:
    return (Structure("made-up/1", "Made-up weir", "weir", 43_900.0, 0.0),)
