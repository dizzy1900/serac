"""Read a pack's terrain again from where it came from, and trace its path again.

Some surfaces may not be committed, so a new checkout has to fetch them, and anyone may want to
check a committed one against its source. Everything needed is in the pack: the files, the grid
and the resampling. A grid that comes back different from the one the pack was built on is
refused, because the path, the regions and every recorded hash belong to that one.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from rasterio.enums import Resampling

from serac.adapters.eo.cog_window import (
    GridWindow,
    planetary_computer_token,
    read_grid,
    read_window,
    write_grid,
)
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark.packs import EventInputs, PackError, Terrain
from serac.benchmark.profile import drainage, trace, write_path

STEP_M = 1.0 / 16.0
"""Heights are rounded to this. It is well under any product's error and halves the files."""

_NASADEM_HOST = "https://nasademeuwest.blob.core.windows.net/"


def read_source(
    terrain: Terrain, token: Callable[[str], str] = planetary_computer_token
) -> tuple[NDArray[Any], GridWindow]:
    """The pack's window, read from the provider. Uses the network."""
    if terrain.resampling == "none" or not all(url.endswith(".tif") for url in terrain.urls):
        raise PackError(
            f"{terrain.path}: comes from inside an archive and cannot be read as a window. "
            f"Fetch {terrain.urls[0]} and regrid it as the pack's notes say"
        )
    urls = []
    for url in terrain.urls:
        signed = f"{url}?{token('nasadem')}" if url.startswith(_NASADEM_HOST) else url
        urls.append(f"/vsicurl/{signed}" if signed.startswith("https://") else signed)
    window = GridWindow.covering(terrain.epsg, terrain.bounds, terrain.cell_m)
    data = read_window(urls, window, resampling=Resampling[terrain.resampling])
    return np.round(data / STEP_M) * STEP_M, window


def fetch_terrain(
    root: Path, terrain: Terrain, token: Callable[[str], str] = planetary_computer_token
) -> str:
    """Write a missing grid, or compare one that is there. Returns what happened, in words."""
    data, window = read_source(terrain, token)
    path = root / terrain.path
    if path.exists():
        kept, _ = read_grid(path)
        if kept.shape != data.shape or (np.isnan(kept) != np.isnan(data)).any():
            raise PackError(f"{terrain.path}: the source now covers different cells")
        worst = float(np.nanmax(np.abs(kept - data)))
        if worst > STEP_M:
            raise PackError(f"{terrain.path}: the source now differs by up to {worst:.2f} m")
        return f"{terrain.path}: agrees with its source to {worst:.4f} m"
    write_grid(path, data, window, {"source": terrain.product, "step_m": str(STEP_M)})
    if sha256_of_file(path) != terrain.sha256:
        path.unlink()
        raise PackError(f"{terrain.path}: what was fetched is not the grid the pack was built on")
    return f"{terrain.path}: fetched"


def retrace_path(root: Path, inputs: EventInputs) -> str:
    """Write a missing path file from the terrain on disk. It carries the terrain's licence."""
    spec = inputs.flow_path
    path = root / spec.path
    if path.exists():
        return f"{spec.path}: present"
    if spec.start_cell is None:
        raise PackError(f"{spec.path}: was joined from two surfaces and cannot be traced again")
    dem, window = read_grid(root / inputs.path_terrain.path)
    traced = trace(drainage(dem), spec.start_cell, window.cell)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_path(path, traced, window.west, window.north, window.cell)
    if sha256_of_file(path) != spec.sha256:
        path.unlink()
        raise PackError(f"{spec.path}: the new trace is not the path the pack was built on")
    return f"{spec.path}: traced"
