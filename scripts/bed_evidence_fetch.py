"""Fetch what NASA serves of the 8 m elevation models WITHOUT a login: the lists and the previews.

`reports/bed_evidence/PLAN.md`, section 10, says what a preview may be used for: where a file has
data at all, and nothing else. A preview is a small shaded picture and holds no height.

    uv run python scripts/bed_evidence_fetch.py

Fetched, each with a row in `data/manifest.jsonl`, into `data/raw/bed_evidence/` (not in git):

- the list of files of each of the three collections over the corridor's box, from NASA's public
  catalogue (CMR);
- the preview picture of every file whose outline touches the river line.

The elevation files themselves need an Earthdata login and are not asked for here
(`scripts/bed_evidence_earthdata.py` is for that). Nothing acquired on or after 26 August 2026 is
asked for. A file that is already on disk is not fetched again.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance

ADAPTER = "scripts/bed_evidence_fetch.py"
ADAPTER_VERSION = "0.1.0"
OUT = "reports/bed_evidence"
LIMIT_BYTES = 100_000_000
"""Far above what the previews need, far below the 500 MB of the plan."""


def earthdata(repo: Path) -> ModuleType:
    """The account-ready command: its constants and catalogue helpers are used, not its token."""
    spec = importlib.util.spec_from_file_location(
        "bed_evidence_earthdata_for_fetch", repo / "scripts" / "bed_evidence_earthdata.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def keep(
    repo: Path,
    ledger: JsonlManifestLedger,
    client: httpx.Client,
    ed: ModuleType,
    url: str,
    path: str,
    *,
    product_id: str,
    level: str,
    licence: str,
    licence_url: str | None,
    zipped: bool,
    spent: list[int],
) -> bytes | None:
    """The answer of `url`: from disk if held, else fetched, stored and given a ledger row."""
    file = repo / path
    if file.exists():
        return gzip.decompress(file.read_bytes()) if zipped else file.read_bytes()
    if shutil.disk_usage(repo).free < ed.MIN_FREE_BYTES:
        raise SystemExit("stopped: less than 6 GB free on this disk")
    if spent[0] > LIMIT_BYTES:
        raise SystemExit("stopped at the byte limit")
    response = client.get(url)
    for _ in range(3):
        # NASA's public store answers with a redirect to a signed address. It is followed, but
        # never to the login page, and the signed address is not kept.
        target = response.next_request
        if response.status_code not in (302, 303, 307) or target is None:
            break
        if target.url.host == ed.LOGIN_HOST:
            break
        response = client.get(target.url)
    common = {
        "source": DataSource.source_document,
        "product_id": product_id,
        "product_level": level,
        "aoi_id": ed.AOI,
        "url": url,
        "licence": licence,
        "licence_source_url": licence_url,
        "provenance": Provenance.real,
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
    }
    if response.status_code != 200:
        ledger.append(
            ManifestEntry(
                **common,
                status=ManifestStatus.failed,
                params={"http_status": response.status_code},
                notes="No usable answer (a redirect not followed, a login page or an error): "
                "not held.",
            )
        )
        print("no answer", response.status_code, product_id, flush=True)
        return None
    body = response.content
    stored = gzip.compress(body, 6, mtime=0) if zipped else body
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(stored)
    spent[0] += len(body)
    ledger.append(
        ManifestEntry(
            **common,
            path=path,
            sha256=hashlib.sha256(stored).hexdigest(),
            size_bytes=len(stored),
            retrieved_at=datetime.now(tz=UTC),
            status=ManifestStatus.fetched,
            bbox_4326=ed.BOX,
            params={"stored": "gzip of the answer, mtime 0" if zipped else "as received"},
        )
    )
    time.sleep(0.3)
    return body


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    repo: Path = parser.parse_args().repo
    ed = earthdata(repo)
    from pyproj import Transformer
    from shapely.geometry import LineString
    from shapely.ops import transform

    points, _ = ed.river(repo)
    to_lonlat = Transformer.from_crs(ed.EPSG, 4326, always_xy=True).transform
    line = transform(to_lonlat, LineString(points))
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    spent = [0]
    files: list[dict[str, Any]] = []
    with httpx.Client(
        headers={"User-Agent": ed.USER_AGENT}, timeout=120, follow_redirects=False
    ) as client:
        for short_name, concept in ed.HMA.items():
            url = (
                f"{ed.CMR}/granules.json?collection_concept_id={concept}"
                f"&bounding_box={','.join(str(v) for v in ed.BOX)}"
                f"&temporal=2000-01-01T00:00:00Z,{ed.BEFORE}&page_size=2000&sort_key=start_date"
            )
            body = keep(
                repo, ledger, client, ed, url, f"{ed.RAW}/cmr/{short_name}_granules.json.gz",
                product_id=f"bed_evidence/cmr/{short_name}",
                level=f"CMR granule list, {short_name} version 1",
                licence=ed.LICENCE_CMR, licence_url=None, zipped=True, spent=spent,
            )  # fmt: skip
            assert body is not None, "NASA's catalogue did not answer"
            for entry in json.loads(body)["feed"]["entry"]:
                name = entry["title"]
                mosaic = short_name.endswith("MOS")
                day = entry["time_end"][:10] if mosaic else ed.day_of(name)
                assert ed.before_the_event(day), name
                outline = ed.footprint(entry)
                row = {
                    "collection": short_name,
                    "file": name,
                    "day": None if mosaic else day,
                    "span": [entry["time_start"][:10], entry["time_end"][:10]],
                    "size_mb": round(float(entry["granule_size"]), 1),
                    "outline_lat_lon": entry["polygons"][0][0],
                    "touches_river_line": bool(outline.intersects(line)),
                    "preview": None,
                }
                files.append(row)
                if not row["touches_river_line"]:
                    continue
                pictures = [
                    x["href"]
                    for x in entry["links"]
                    if x["rel"].endswith("/browse#") and x["href"].startswith("https://")
                ]
                if not pictures:
                    continue
                path = f"{ed.RAW}/previews/{pictures[0].rsplit('/', 1)[-1]}"
                got = keep(
                    repo, ledger, client, ed, pictures[0], path,
                    product_id=f"bed_evidence/preview/{name.removesuffix('.tif')}",
                    level=f"{short_name} version 1, shaded preview picture (no heights)",
                    licence=ed.LICENCE_HMA,
                    licence_url=f"{ed.CMR}/collections.umm_json?concept_id={concept}",
                    zipped=False, spent=spent,
                )  # fmt: skip
                row["preview"] = path if got is not None else None
    (repo / OUT).mkdir(parents=True, exist_ok=True)
    (repo / OUT / "files.json").write_text(json.dumps(files, indent=1) + "\n")
    held = sum(1 for f in files if f["preview"])
    print(len(files), "files listed;", held, "previews held;", spent[0], "bytes fetched now")


if __name__ == "__main__":
    main()
