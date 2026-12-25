"""Writes the synthetic benchmark cases. Nothing here is an observation of anything.

A plane falling at a known slope onto a flat is the simplest ground on which reach, arrival and
area have answers that can be worked out by hand. Run from the repository root:

    python tests/fixtures/synthetic/runout_benchmark/make_cases.py
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np

from serac.adapters.eo.cog_window import GridWindow, write_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark.packs import EventInputs, EventObservations, dump_pack
from serac.benchmark.profile import drainage, trace, write_path

HERE = Path("tests/fixtures/synthetic/runout_benchmark")
CELL = 30.0
SLOPE = 0.5
FLAT_FROM_M = 2100.0
SOURCE = {
    "key": "synthetic",
    "url": "https://example.org/synthetic",
    "sha256": "0" * 64,
    "quote": "made up for a test",
}


def interval(low: float, high: float, unit: str) -> dict[str, object]:
    return {"low": low, "high": high, "unit": unit, "basis": "published", "sources": [SOURCE]}


def main() -> None:
    """A valley 41 cells wide: 2.1 km at a slope of 0.5, then 4.2 km falling 1 in 1,000."""
    folder = HERE / "plane"
    window = GridWindow(32632, 500_000.0, 5_000_000.0, CELL, 41, 210)
    y = (np.arange(window.height) + 0.5) * CELL
    across = np.abs(np.arange(window.width) - 20) * 2.0
    centre = np.where(y < FLAT_FROM_M, SLOPE * (FLAT_FROM_M - y), -0.001 * (y - FLAT_FROM_M))
    surface = 1000.0 + centre[:, None] + across[None, :]
    terrain = folder / "terrain.tif"
    write_grid(terrain, surface, window, {"provenance": "synthetic"})
    release = np.zeros_like(surface)
    release[4:10, 17:24] = 10.0
    grid = folder / "release.tif"
    write_grid(grid, release, window, {"provenance": "synthetic"})
    traced = trace(drainage(surface), (4, 20), CELL)
    path = folder / "path.csv"
    write_path(path, traced, window.west, window.north, CELL)
    volume = float(release.sum()) * CELL**2
    inputs = {
        "provenance": "synthetic",
        "site": "SYN",
        "event_id": "plane",
        "name": "Synthetic plane",
        "event_date": date(2020, 1, 1).isoformat(),
        "terrain": {
            "product": "synthetic plane",
            "urls": ["https://example.org/synthetic"],
            "acquired_from": "2019-01-01",
            "acquired_to": "2019-01-01",
            "acquired_source": SOURCE,
            "path": terrain.as_posix(),
            "sha256": sha256_of_file(terrain),
            "committed": True,
            "epsg": window.epsg,
            "cell_m": CELL,
            "bounds": [
                window.west,
                window.north - 210 * CELL,
                window.west + 41 * CELL,
                window.north,
            ],
            "resampling": "none",
            "vertical_datum": "none",
            "includes_release": False,
            "licence": "Apache-2.0",
        },
        "release": {
            "volume_m3": interval(0.9 * volume, 1.1 * volume, "m3"),
            "rock_fraction": None,
            "top_elevation_m": interval(float(surface[4, 20]), float(surface[4, 20]), "m"),
            "grid": {
                "path": grid.as_posix(),
                "sha256": sha256_of_file(grid),
                "committed": True,
                "slope_normal": False,
                "source": SOURCE,
                "integrated_volume_m3": volume,
            },
        },
        "flow_path": {
            "path": path.as_posix(),
            "sha256": sha256_of_file(path),
            "epsg": window.epsg,
            "length_km": round(traced.profile.length_m / 1000, 3),
            "traced_on": "the synthetic plane",
            "start_rule": "top of the release",
            "start_cell": None,
        },
        "transects": [
            {"id": "toe", "name": "Foot of the plane", "chainage_km": interval(1.9, 1.9, "km")}
        ],
        "regions": [{"id": "flat", "rule": "the flat", "max_elevation_m": 1042.0}],
        "time_limit_s": 120.0,
        "notes": ["Synthetic: invented to test the harness, and describes no real event."],
    }
    observations = {
        "provenance": "synthetic",
        "site": "SYN",
        "event_id": "plane",
        "endpoints": [
            {
                "id": "reach",
                "quantity": "reach_km",
                "role": "primary",
                "low": 2.4,
                "high": 2.6,
                "value_basis": "published",
                "uncertainty_basis": "design",
                "uncertainty_note": "invented",
                "sources": [SOURCE],
            }
        ],
        "fall": {
            "drop_m": interval(1000, 1000, "m"),
            "length_km": interval(2.5, 2.5, "km"),
            "volume_m3": interval(volume, volume, "m3"),
            "stopped_naturally": True,
        },
        "mean_front_speed_m_s": interval(30, 30, "m/s"),
        "notes": ["Synthetic: invented to test the harness, and describes no real event."],
    }
    for name, model, document in (
        ("inputs.json", EventInputs, inputs),
        ("observations.json", EventObservations, observations),
    ):
        pack = model.model_validate_json(json.dumps(document))
        (folder / name).write_text(dump_pack(pack), encoding="utf-8")


if __name__ == "__main__":
    main()
