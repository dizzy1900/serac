"""Copy one earthquake record out of the path study into `data/fixtures/lfh_paths/record/`.

    python scripts/record_lfh_path_fixture.py

II.NIL for us6000b26j (M 6.3, 11.4 degrees): the bytes EarthScope sent, its StationXML gzipped,
and the ten elementary Syngine traces at that distance. One ledger row each, append-only.
A second modelled file, requested by hand, shows the direction in which waves from Langtang
arrive at TJ.MANEM.
"""
# ruff: noqa: T201

from __future__ import annotations

import gzip
import hashlib
import json
from typing import Any

import measure_lfh_paths as raw
import numpy as np

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import ManifestEntry

EVENT, STATION = "us6000b26j", "II.NIL"
ARRIVAL = "prem_force_langtang_to_manem.NERT.mseed"
FOLDER = raw.REPO / "data/fixtures/lfh_paths/record"


def main() -> None:
    ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
    rows = [
        json.loads(line)
        for line in (raw.REPO / "data/manifest.jsonl").read_text().splitlines()
        if '"data/raw/lfh_paths/' in line or '"data/interim/greens_tensor/' in line
    ]
    by_path = {r["path"]: r for r in rows if r["status"] == "fetched"}
    nominal = raw.nominal_product(EVENT)
    event = raw.EVENTS[EVENT]
    source = by_path[f"data/raw/lfh_paths/{EVENT}/{STATION}.LH.mseed"]
    station = by_path[f"data/raw/lfh_paths/stations/{STATION}.xml"]
    greens = next(
        r for r in by_path.values()
        if f"mt_prem_a_20s_z{nominal['depth_km'] * 1000:.0f}_" in r["path"]
        and _has_distance(r, event)
    )  # fmt: skip
    FOLDER.mkdir(parents=True, exist_ok=True)
    distance, elementary = _nearest(greens, event)
    outputs = [
        (f"{EVENT}.{STATION}.LH.mseed", (raw.REPO / source["path"]).read_bytes(), source),
        (f"{STATION}.xml.gz", gzip.compress((raw.REPO / station["path"]).read_bytes(), mtime=0),
         station),
    ]  # fmt: skip
    path = FOLDER / f"{EVENT}.{STATION}.prem_a_20s.npz"
    np.savez_compressed(
        path, elementary=elementary.astype(np.float32), distance_deg=distance,
        source_depth_m=nominal["depth_km"] * 1000.0,
    )  # fmt: skip
    outputs.append((path.name, path.read_bytes(), greens))
    for name, blob, origin in outputs:
        (FOLDER / name).write_bytes(blob)
        entry = {
            **{k: v for k, v in origin.items() if k not in ("entry_id", "recorded_at")},
            "path": f"data/fixtures/lfh_paths/record/{name}",
            "product_id": f"lfh_paths/record/{name}",
            "sha256": hashlib.sha256(blob).hexdigest(),
            "size_bytes": len(blob),
            "params": {**origin["params"], "copied_from": origin["path"],
                       "fetched_sha256": origin["sha256"]},
            "adapter": "record_lfh_path_fixture", "adapter_version": "1.0.0",
        }  # fmt: skip
        ledger.append(ManifestEntry.model_validate(entry))
        print(name, len(blob))
    ledger.append(ManifestEntry.model_validate(arrival_direction_row(greens)))


def arrival_direction_row(like: dict[str, Any]) -> dict[str, Any]:
    """The row for one Syngine request made by hand: N, E, R and T together at TJ.MANEM."""
    blob = (FOLDER / ARRIVAL).read_bytes()
    query = {
        "model": "prem_a_20s", "format": "miniseed", "components": "NERT",
        "units": "displacement", "dt": "1", "starttime": "0", "endtime": "900",
        "receiverlatitude": "37.542", "receiverlongitude": "71.68",
        "sourcelatitude": "28.271", "sourcelongitude": "85.515", "sourcedepthinmeters": "1000",
        "sourceforce": "0,1e12,1e12",
    }  # fmt: skip
    return {
        **{k: v for k, v in like.items() if k not in ("entry_id", "recorded_at")},
        "path": f"data/fixtures/lfh_paths/record/{ARRIVAL}",
        "product_id": f"lfh_paths/record/{ARRIVAL}",
        "product_level": "miniseed-modelled",
        "url": "https://service.earthscope.org/irisws/syngine/1/query",
        "params": {**query, "modelled": True, "fetched_sha256": hashlib.sha256(blob).hexdigest()},
        "sha256": hashlib.sha256(blob).hexdigest(),
        "size_bytes": len(blob),
        "retrieved_at": "2026-12-25T01:43:24Z",
        "adapter": "record_lfh_path_fixture",
        "adapter_version": "1.0.0",
    }


def _distances(row: dict[str, object]) -> np.ndarray:
    with np.load(raw.REPO / str(row["path"]), allow_pickle=False) as payload:
        return np.asarray(payload["distances_deg"], dtype=float)


def _wanted(event: dict[str, object]) -> float:
    from serac.adapters.seismic.syngine import geocentric_distance_azimuth

    # II.NIL, from the committed station list of the Langtang run of config 0.2.1.
    run = raw.REPO / "reports/m2/v0.2.1/multiband/langtang-lhende-2026.json"
    listed = json.loads(run.read_text())
    place = next(s for s in listed["stations"] if s["key"].startswith(STATION))
    return geocentric_distance_azimuth(
        float(str(event["latitude"])), float(str(event["longitude"])),
        place["latitude"], place["longitude"],
    )[0]  # fmt: skip


def _has_distance(row: dict[str, object], event: dict[str, object]) -> bool:
    return bool(np.abs(_distances(row) - _wanted(event)).min() < 0.002)


def _nearest(row: dict[str, object], event: dict[str, object]) -> tuple[float, np.ndarray]:
    distances = _distances(row)
    index = int(np.abs(distances - _wanted(event)).argmin())
    with np.load(raw.REPO / str(row["path"]), allow_pickle=False) as payload:
        return float(distances[index]), np.asarray(payload["samples"][index], dtype=float)


if __name__ == "__main__":
    main()
