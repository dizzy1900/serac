"""Rebuild the benchmark grids that are made from more than one file or from an archive.

`serac benchmark fetch-terrain` repeats a plain window read. Two packs need more than that:

* Blatten: the 2024 swissALTI3D crop of Kang et al. 2026 (2 m, Zenodo 21511788) joined to
  Copernicus GLO-30 further down the Lonza, and the published release put on that grid.
* Chamoli: the r.avaflow release (Zenodo 4751059, no licence stated, never committed) read from the
  package's 2 m GRASS rasters, averaged to 20 m, then moved to the 30 m grid of GLO-30.

Run from the repository root, with the archive members already unpacked:

    python scripts/build_benchmark_terrain.py blatten DIR_WITH_THE_ZENODO_MEMBERS
    python scripts/build_benchmark_terrain.py chamoli DIR_WITH_CH_ELEV_AND_CH_HRELEASE
    python scripts/build_benchmark_terrain.py chamoli      (once the 20 m grids are there)

For Chamoli the directory is `chamoli/PERMANENT/fcell` of the GRASS location in the package. The
trimlines, `ch_trimlines.*`, are copied by hand into `data/raw/runout_benchmark/chamoli-2021/`.
It prints what it measured. The hashes it must reproduce are in each pack's `inputs.json`. It
reads no observation and runs no model.
"""

# ruff: noqa: T201  (a script; what it measured goes to stdout)
from __future__ import annotations

import itertools
import sys
import warnings
from pathlib import Path

import numpy as np
import pyarrow as pa
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

from serac.adapters.eo.cog_window import GridWindow, read_grid, read_window, write_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark.emplace import vertical_depth
from serac.benchmark.profile import drainage, trace, write_path
from serac.benchmark.terrain import join_surfaces

PACKS = Path("data/benchmark/runout")
RAW = Path("data/raw/runout_benchmark")
GLO30_BLATTEN = (
    "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N46_00_E007_00_DEM/"
    "Copernicus_DSM_COG_10_N46_00_E007_00_DEM.tif"
)
BLATTEN = GridWindow(epsg=2056, west=2623199.0, north=1142377.0, cell=8.0, width=1113, height=1100)
"""A rectangle on the nodes of the published 8 m grid. Its south edge is 12 km down the path."""
BLEND_CELLS = 20
STEP_M = 1.0 / 64.0
SOURCE = "Kang et al. 2026, Zenodo 21511788, CC-BY-4.0, regridded by serac"


def blatten(members: Path) -> None:
    folder = PACKS / "blatten-2025"
    shape = (BLATTEN.height, BLATTEN.width)
    fine = np.full(shape, np.nan)
    with rasterio.open(members / "DEM_swissalt3d2024_cropped.tif") as src:
        reproject(
            src.read(1).astype(np.float64),
            fine,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=BLATTEN.transform,
            dst_crs=src.crs,
            dst_nodata=np.nan,
            resampling=Resampling.average,
        )
    coarse = read_window([f"/vsicurl/{GLO30_BLATTEN}"], BLATTEN).astype(np.float64)
    surface, shift = join_surfaces(fine, coarse, BLEND_CELLS)
    surface = np.round(surface / STEP_M) * STEP_M
    left = (fine - coarse - shift)[np.isfinite(fine)]
    print(f"GLO-30 raised by {shift:.2f} m; spread of the rest {1.4826 * np.median(abs(left)):.2f}")
    write_grid(folder / "terrain.tif", surface, BLATTEN, {"source": f"{SOURCE}; GLO-30"})

    # The published thickness is normal to the failure surface, so it is turned upright on that
    # surface. Nothing else in the benchmark reads the failure surface.
    normal, small = read_grid(folder / "release_normal.tif")
    failure, _ = read_grid(folder / "failure_surface.tif")
    upright = vertical_depth(normal, failure, small.cell)
    row = round((BLATTEN.north - small.north) / BLATTEN.cell)
    col = round((small.west - BLATTEN.west) / BLATTEN.cell)
    release = np.zeros(shape)
    release[row : row + small.height, col : col + small.width] = upright
    write_grid(folder / "release.tif", release, BLATTEN, {"source": SOURCE})
    surface, _ = read_grid(folder / "terrain.tif")
    _path(folder / "path.csv", surface, release, BLATTEN)
    lost = np.where(release > 0, surface, np.nan)[
        row : row + small.height, col : col + small.width
    ] - np.where(normal > 0, failure, np.nan)
    print(f"2024 surface above the failure surface under the release: {np.nanmean(lost):.1f} m")
    print(f"release {release.sum() * 64:.0f} m3 over {(release > 0).sum() * 64 / 1e6:.3f} km2")


CHAMOLI_ROWS, CHAMOLI_COLS, CHAMOLI_BLOCK = 9100, 8800, 10
CHAMOLI_20M = GridWindow(
    epsg=32644, west=365800.0, north=3376900.0, cell=20.0, width=880, height=910
)


def read_fcell(path: Path, rows: int, cols: int) -> np.ndarray:
    """A GRASS floating-point raster: one pointer per row, then rows that zstd may have packed."""
    raw = path.read_bytes()
    size = raw[0]
    starts = [
        int.from_bytes(raw[1 + i * size : 1 + (i + 1) * size], "big") for i in range(rows + 1)
    ]
    codec = pa.Codec("zstd")
    out = np.zeros((rows, cols), dtype=np.float32)
    for row, (first, last) in enumerate(itertools.pairwise(starts)):
        packed = raw[first:last]
        if not packed:
            continue
        if packed[0] == 0:
            line = packed[1:]
        else:
            try:
                line = codec.decompress(packed[1:], cols * 4).to_pybytes()
            except OSError:
                line = codec.decompress(packed[1:], cols * 8).to_pybytes()
        out[row] = np.frombuffer(line, ">f8" if len(line) == cols * 8 else ">f4")
    return out


def chamoli_20m(members: Path) -> None:
    """`ravaflow_elev20.tif` and `ravaflow_release20.tif` from the 2 m rasters of the package."""
    shape = (CHAMOLI_ROWS, CHAMOLI_COLS)
    elevation = read_fcell(members / "ch_elev", *shape)
    release = np.nan_to_num(read_fcell(members / "ch_hrelease", *shape))
    elevation[~(elevation > 0)] = np.nan
    n = CHAMOLI_BLOCK
    blocks = (CHAMOLI_ROWS // n, n, CHAMOLI_COLS // n, n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # a block with no ground in it
        ground = np.nanmean(elevation.reshape(blocks), axis=(1, 3))
    ground[np.isfinite(elevation).reshape(blocks).mean(axis=(1, 3)) < 0.5] = np.nan
    depth = np.where(np.isfinite(ground), release.reshape(blocks).mean(axis=(1, 3)), 0.0)
    folder = RAW / "chamoli-2021"
    folder.mkdir(parents=True, exist_ok=True)
    write_grid(folder / "ravaflow_elev20.tif", ground, CHAMOLI_20M, {})
    write_grid(folder / "ravaflow_release20.tif", depth, CHAMOLI_20M, {})
    for name in ("ravaflow_elev20.tif", "ravaflow_release20.tif"):
        print(name, sha256_of_file(folder / name))


def chamoli() -> None:
    folder = RAW / "chamoli-2021"
    surface, window = read_grid(PACKS / "chamoli-2021/terrain_glo30.tif")
    kept, small = read_grid(folder / "ravaflow_release20.tif")
    release = np.zeros(surface.shape)
    reproject(
        kept,
        release,
        src_transform=small.transform,
        src_crs=f"EPSG:{small.epsg}",
        dst_transform=window.transform,
        dst_crs=f"EPSG:{window.epsg}",
        resampling=Resampling.average,
    )
    print(f"release {kept.sum() * small.cell**2:.0f} m3 at 20 m")
    print(f"release {release.sum() * window.cell**2:.0f} m3 at 30 m")
    write_grid(folder / "ravaflow_release30.tif", release, window, {})
    top = np.where(release > 0, surface, -np.inf)
    row, col = np.unravel_index(int(top.argmax()), top.shape)
    print(f"highest release cell {row}, {col} at {surface[row, col]:.1f} m")
    print(sha256_of_file(folder / "ravaflow_release30.tif"))


def _path(path: Path, surface: np.ndarray, release: np.ndarray, window: GridWindow) -> None:
    top = np.where(release > 0, surface, -np.inf)
    row, col = np.unravel_index(int(top.argmax()), top.shape)
    traced = trace(drainage(surface), (int(row), int(col)), window.cell)
    write_path(path, traced, window.west, window.north, window.cell)
    print(f"start {row}, {col} at {surface[row, col]:.1f} m; {traced.profile.length_m:.0f} m long")


if __name__ == "__main__":
    if sys.argv[1:2] == ["blatten"]:
        blatten(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["chamoli"]:
        if sys.argv[2:]:
            chamoli_20m(Path(sys.argv[2]))
        chamoli()
    else:
        raise SystemExit(__doc__)
