"""Read one window of one remote cloud-optimised GeoTIFF onto a stated grid.

The hindcast benchmark needs terrain from three providers (Copernicus GLO-30, NASADEM, ArcticDEM
strips) over windows of 10 to 40 km. None is worth downloading whole: an ArcticDEM strip is
several gigabytes. This module reads only the blocks a window touches, resamples them onto the
grid asked for, and returns the array with everything needed to repeat the read.

What it deliberately does not do is decide whether a surface may be used. That is a property of
the event (a surface acquired after the event is barred), and it is enforced where the event is
known, in `serac.benchmark.packs`.
"""

from __future__ import annotations

import json
import math
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

USER_AGENT = "research-client/1.0"
"""Generic on purpose: no project or personal name is sent to a data host."""

PLANETARY_COMPUTER_TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/{}"

TokenReader = Callable[[str], str]


@dataclass(frozen=True)
class GridWindow:
    """A north-up grid: the west and north edges, the cell size and the shape."""

    epsg: int
    west: float
    north: float
    cell: float
    width: int
    height: int

    @classmethod
    def covering(
        cls, epsg: int, bounds: tuple[float, float, float, float], cell: float
    ) -> GridWindow:
        """The smallest grid of `cell` that covers (west, south, east, north), snapped outward."""
        w, s, e, n = bounds
        if not (w < e and s < n and cell > 0):
            raise ValueError(f"not a window: {bounds} at {cell}")
        west = math.floor(w / cell) * cell
        north = math.ceil(n / cell) * cell
        return cls(
            epsg=epsg,
            west=west,
            north=north,
            cell=cell,
            width=math.ceil((e - west) / cell - 1e-9),
            height=math.ceil((north - s) / cell - 1e-9),
        )

    @property
    def transform(self) -> Any:
        return rasterio.Affine(self.cell, 0.0, self.west, 0.0, -self.cell, self.north)


def planetary_computer_token(collection: str) -> str:
    """An anonymous, short-lived read token. No account is involved."""
    request = urllib.request.Request(
        PLANETARY_COMPUTER_TOKEN_URL.format(collection), headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return str(json.loads(response.read())["token"])


def read_window(
    urls: list[str], window: GridWindow, *, resampling: Resampling = Resampling.bilinear
) -> NDArray[np.float32]:
    """Read and mosaic `urls` onto `window`; cells no source covers are NaN.

    Later sources fill only what earlier ones left empty, so the order is a preference order.
    """
    out = np.full((window.height, window.width), np.nan, dtype=np.float32)
    with rasterio.Env(
        GDAL_HTTP_USERAGENT=USER_AGENT,
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
        GDAL_HTTP_MULTIPLEX="YES",
    ):
        for url in urls:
            with (
                rasterio.open(url) as src,
                WarpedVRT(
                    src,
                    crs=f"EPSG:{window.epsg}",
                    transform=window.transform,
                    width=window.width,
                    height=window.height,
                    resampling=resampling,
                    src_nodata=src.nodata,
                    nodata=-9999.0,
                    dtype="float32",
                ) as vrt,
            ):
                data = vrt.read(1).astype(np.float32)
            data[data == -9999.0] = np.nan
            empty = np.isnan(out)
            out[empty] = data[empty]
    return out


def write_grid(path: Path, data: NDArray[Any], window: GridWindow, tags: dict[str, str]) -> None:
    """Write a float32 GeoTIFF (deflate, floating-point predictor), NaN as nodata."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        dtype="float32",
        count=1,
        width=window.width,
        height=window.height,
        crs=f"EPSG:{window.epsg}",
        transform=window.transform,
        nodata=float("nan"),
        compress="deflate",
        predictor=3,
        zlevel=9,
        tiled=True,
        blockxsize=256,
        blockysize=256,
    ) as dst:
        dst.write(np.asarray(data, dtype=np.float32), 1)
        dst.update_tags(**tags)


def read_grid(path: Path) -> tuple[NDArray[np.float64], GridWindow]:
    """Read a north-up single-band grid written by `write_grid`."""
    with rasterio.open(path) as src:
        t = src.transform
        if t.b or t.d or abs(t.a + t.e) > 1e-9 * abs(t.a):
            raise ValueError(f"{path}: not a north-up grid of square cells")
        data = src.read(1).astype(np.float64)
        if src.nodata is not None and not math.isnan(src.nodata):
            data[data == src.nodata] = np.nan
        epsg = src.crs.to_epsg() if src.crs else None
        if epsg is None:
            raise ValueError(f"{path}: no EPSG code")
        return data, GridWindow(int(epsg), t.c, t.f, t.a, src.width, src.height)
