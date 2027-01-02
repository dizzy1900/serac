"""Bridges, weirs and dams on the river, from OpenStreetMap as it stood before the event.

`reports/bed_evidence/PLAN.md` flags readings near mapped works. The extract the beds use has
dams and hydropower sites but no bridges. This asks the public Overpass service, which needs no
login, for the map **as it stood on 25 August 2026**, keeps what lies within 600 m of the river
line, and writes one small file. No user name and no free text of a mapper is kept.

    uv run python scripts/bed_evidence_works.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np

AOI = "lhende-khola-trishuli"
EPSG = 32645
AS_OF = "2026-08-25T00:00:00Z"
BEFORE_DAY = "2026-08-26"
BOX = (27.78, 84.95, 28.35, 85.49)
NEAR_M = 600.0
ENDPOINT = "https://overpass-api.de/api/interpreter"
FIXTURE = f"data/fixtures/osm/{AOI}_works_as_of_2026-08-25.json"
WATER = ("dam", "weir", "lock_gate")
KEEP_TAGS = ("bridge", "man_made", "waterway", "highway")
LICENCE = "ODbL-1.0 (© OpenStreetMap contributors)"


def query() -> str:
    box = ",".join(str(v) for v in BOX)
    return (
        f'[out:json][timeout:60][date:"{AS_OF}"];(way["bridge"]({box});'
        f'way["man_made"="bridge"]({box});nwr["waterway"~"^({"|".join(WATER)})$"]({box}););'
        "out meta geom;"
    )


def nearest(element: dict[str, Any], frame: Any, to_utm: Any) -> tuple[float, float] | None:
    """Where an element comes closest to the river line: distance along it, and offset."""
    line = element.get("geometry") or (
        [{"lat": element["lat"], "lon": element["lon"]}] if "lat" in element else []
    )
    if not line:
        return None
    x, y = (
        np.asarray(v, dtype=np.float64)
        for v in to_utm.transform([p["lon"] for p in line], [p["lat"] for p in line])
    )
    if x.size > 1:
        along = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
        every = np.linspace(0.0, along[-1], int(along[-1] / 5.0) + 2)
        x, y = np.interp(every, along, x), np.interp(every, along, y)
    s, n = frame.inverse(x, y)
    i = int(np.argmin(np.abs(n)))
    return float(s[i]), float(n[i])


def reduce(answer: dict[str, Any], frame: Any, to_utm: Any) -> dict[str, Any]:
    """The elements near the river, stripped. Refuses an answer that holds any later edit."""
    late = [e["id"] for e in answer["elements"] if e["timestamp"][:10] >= BEFORE_DAY]
    if late:
        raise SystemExit(f"the service returned {len(late)} edits from {BEFORE_DAY} or later")
    rows = []
    for e in answer["elements"]:
        at = nearest(e, frame, to_utm)
        if at is None or abs(at[1]) > NEAR_M:
            continue
        tags = {k: v for k, v in e["tags"].items() if k in KEEP_TAGS}
        kind = tags["waterway"] if tags.get("waterway") in WATER else "bridge"
        rows.append(
            {
                "osm": f"{e['type']}/{e['id']}",
                "kind": kind,
                "chainage_m": round(at[0]),
                "offset_m": round(at[1]),
                "last_edit": e["timestamp"][:10],
                "tags": tags,
            }
        )
    rows.sort(key=lambda r: (r["chainage_m"], r["osm"]))
    return {
        "what": "Mapped bridges, weirs and dams within 600 m of the river line, from "
        "OpenStreetMap as it stood before 26 August 2026. Derived: position along serac's river "
        "line and a few tags; not the raw answer.",
        "as_of": AS_OF,
        "credit": "© OpenStreetMap contributors, ODbL 1.0",
        "query": query(),
        "works": rows,
    }


def main() -> None:
    from pyproj import Transformer

    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
    from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
    from serac.models.runout.corridor import load_frame

    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    repo: Path = parser.parse_args().repo
    answer = httpx.get(
        ENDPOINT,
        params={"data": query()},
        headers={"User-Agent": "research-client/1.0"},
        timeout=120,
    )
    answer.raise_for_status()
    frame = load_frame(repo / "data" / "aoi" / AOI, EPSG)
    found = reduce(answer.json(), frame, Transformer.from_crs(4326, EPSG, always_xy=True))
    body = (json.dumps(found, indent=1, ensure_ascii=False) + "\n").encode()
    (repo / FIXTURE).write_bytes(body)
    JsonlManifestLedger(repo / "data" / "manifest.jsonl").append(
        ManifestEntry(
            source=DataSource.osm_overpass,
            product_id=f"overpass/{AOI}/works-as-of-2026-08-25",
            aoi_id=AOI,
            path=FIXTURE,
            url=ENDPOINT,
            params={"data": query()},
            sha256=hashlib.sha256(body).hexdigest(),
            size_bytes=len(body),
            retrieved_at=datetime.now(tz=UTC),
            licence="ODbL-1.0",
            licence_source_url="https://www.openstreetmap.org/copyright",
            provenance=Provenance.real,
            status=ManifestStatus.fetched,
            bbox_4326=(BOX[1], BOX[0], BOX[3], BOX[2]),
            adapter="scripts/bed_evidence_works.py",
            adapter_version="0.1.0",
            notes="The sha256 is of the reduced file as written here, not of the service's answer.",
        )
    )


if __name__ == "__main__":
    main()
