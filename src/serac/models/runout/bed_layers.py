"""Load what `bed.py` needs from disk: native-resolution elevation layers and mapped structures.

Every raster is looked up in `data/manifest.jsonl` and re-hashed before use. The SRTM, AW3D30 and
GLO-30 mask tiles are gitignored under `data/raw/`; when they are absent this raises, it does not
fall back to a simpler bed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import reproject

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.geo import GridSpec
from serac.domain.manifest import DataSource, ManifestStatus
from serac.models.runout.bed import F64, NativeLayers, Structure, flood
from serac.models.runout.corridor import CorridorFrame
from serac.models.runout.terrain import reproject_dem
from serac.pipelines.grid import to_affine

NATIVE_RESOLUTION_M = 30.0
OSM_FIXTURE = "data/fixtures/osm/lhende-khola-trishuli_overpass_2026-09-03.json"


def native_grid(grid: GridSpec) -> GridSpec:
    """The 30 m grid with the same outer edges as `grid`."""
    factor = round(grid.resolution_m / NATIVE_RESOLUTION_M)
    if abs(factor * NATIVE_RESOLUTION_M - grid.resolution_m) > 1e-9:
        raise ValueError("the grid must be a whole multiple of 30 m")
    return grid.model_copy(
        update={
            "resolution_m": NATIVE_RESOLUTION_M,
            "width": grid.width * factor,
            "height": grid.height * factor,
        }
    )


def ledgered_tiles(repo: Path, source: DataSource, aoi_id: str, suffix: str = "") -> list[Path]:
    """The fetched tiles of `source` whose name ends in `suffix`, each checked against its hash."""
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    out = []
    for entry in ledger.entries():
        if entry.source != source or entry.status != ManifestStatus.fetched:
            continue
        if entry.aoi_id != aoi_id or entry.path is None or not entry.path.startswith("data/raw/"):
            continue
        if not Path(entry.path).stem.endswith(suffix):
            continue
        path = repo / entry.path
        if not path.exists():
            raise FileNotFoundError(f"{entry.path} is in the ledger but not on disk; fetch it")
        if sha256_of_file(path) != entry.sha256:
            raise ValueError(f"{entry.path} does not match its ledger hash")
        out.append(path)
    if not out:
        raise FileNotFoundError(f"no fetched {source} tile for {aoi_id} in data/manifest.jsonl")
    return sorted(out)


def _resample(
    paths: list[Path],
    grid: GridSpec,
    dtype: Any,
    nodata: float,
    method: Resampling = Resampling.nearest,
) -> NDArray[Any]:
    """One raster, or a mosaic of tiles, resampled onto `grid`."""
    sources = [rasterio.open(p) for p in paths]
    try:
        first = sources[0]
        if len(sources) == 1:
            values, transform = first.read(1), first.transform
        else:
            mosaic, transform = merge(sources)
            values = mosaic[0]
        out = np.full((grid.height, grid.width), nodata, dtype=dtype)
        reproject(
            source=values,
            destination=out,
            src_transform=transform,
            src_crs=first.crs,
            src_nodata=first.nodata,
            dst_transform=to_affine(grid),
            dst_crs=f"EPSG:{grid.epsg}",
            dst_nodata=nodata,
            resampling=method,
        )
    finally:
        for source in sources:
            source.close()
    return out


def unmasked_pond_depth(elevation: F64) -> F64:
    """Depth of the depressions of `elevation` when water may leave only at the grid's edge."""
    valid = np.isfinite(elevation)
    edge = np.zeros(valid.shape, dtype=bool)
    edge[[0, -1], :] = True
    edge[:, [0, -1]] = True
    filled, _ = flood(elevation, valid, edge & valid, 0.0, corners=True)
    return np.where(valid, filled - elevation, 0.0)


def load_native_layers(
    repo: Path, grid: GridSpec, dem_path: Path, *, aoi_id: str
) -> tuple[NativeLayers, dict[str, NDArray[Any]]]:
    """`(layers for bed.py, extra layers)` under `grid`.

    The two elevation layers that shape the bed are resampled as `terrain.reproject_dem` does. The
    extras hold nearest-neighbour copies (`glo_nearest`, `aw3d_nearest`, `srtm`), which the
    diagnosis and the evidence classes rest on. `pond_depth` is left empty: it takes a flood per
    source, so the caller decides.
    """
    fine = native_grid(grid)

    def mask(name: str) -> list[Path]:
        return ledgered_tiles(repo, DataSource.dem_glo30, aoi_id, f"_{name}")

    optical = ledgered_tiles(repo, DataSource.dem_aw3d30, aoi_id)
    layers = NativeLayers(
        resolution_m=NATIVE_RESOLUTION_M,
        glo=np.asarray(reproject_dem(dem_path, fine), dtype=np.float64),
        flm=_resample(mask("FLM"), fine, np.uint8, 255),
        hem=_resample(mask("HEM"), fine, np.float64, np.nan),
        aw3d=_resample(optical, fine, np.float64, np.nan, Resampling.bilinear),
    )
    extra = {
        "glo_nearest": _resample([dem_path], fine, np.float64, np.nan),
        "aw3d_nearest": _resample(optical, fine, np.float64, np.nan),
        "srtm": _resample(
            ledgered_tiles(repo, DataSource.dem_srtm_gl1, aoi_id), fine, np.float64, np.nan
        ),
        "wbm": _resample(mask("WBM"), fine, np.uint8, 255),
        "edm": _resample(mask("EDM"), fine, np.uint8, 255),
    }
    return layers, extra


def load_structures(
    path: Path, frame: CorridorFrame, *, max_offset_m: float = 1600.0
) -> tuple[Structure, ...]:
    """Dams, weirs and hydropower works in a committed Overpass response, placed on the river."""
    transformer = Transformer.from_crs(4326, frame.epsg, always_xy=True)
    out = []
    for element in json.loads(path.read_text(encoding="utf-8"))["elements"]:
        tags = element.get("tags", {})
        name = str(tags.get("name:en") or tags.get("name") or "")
        water = tags.get("waterway")
        if water not in ("dam", "weir", "construction") and not (
            tags.get("man_made") == "dam" or "Dam" in name or "headworks" in name
        ):
            continue
        box = element.get("bounds")
        if box is not None:
            lat = (box["minlat"] + box["maxlat"]) / 2.0
            lon = (box["minlon"] + box["maxlon"]) / 2.0
        elif "lat" in element:
            lat, lon = element["lat"], element["lon"]
        else:
            continue
        x, y = transformer.transform(lon, lat)
        s, n = frame.inverse(np.asarray([x]), np.asarray([y]))
        if abs(float(n[0])) < max_offset_m:
            out.append(
                Structure(
                    structure_id=f"{element['type']}/{element['id']}",
                    name=name,
                    kind=str(water or tags.get("man_made") or "named"),
                    chainage_m=float(s[0]),
                    offset_m=float(n[0]),
                )
            )
    return tuple(sorted(out, key=lambda t: t.chainage_m))
