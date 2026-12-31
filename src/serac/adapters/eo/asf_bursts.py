"""ASF `SLC-BURST` search: the granule listing the watch layer plans its network from.

Sentinel-1 burst granules are the input vocabulary of HyP3's burst InSAR jobs, and the search
is public — no credential is needed to discover them, only to process them. As elsewhere in
serac the library call sits behind a Protocol so tests read a committed listing instead.

Listings are cached under `data/interim/watch/bursts/<aoi>_<start>_<end>.json`, because a
five-year listing is several megabytes of JSON that the planner, the submitter and the poller
all re-read, and because the network plan is only reproducible if the listing it was derived
from is on disk with a checksum.

`fetch_listing` is the one way to write a listing, and it appends the ledger row with it. The
listings of 2026-09-03 have no row: a row written later would claim a checksum of bytes that
nobody holds (`RELEASE_STATUS.md`, known gap 71).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Protocol

from serac.adapters.eo._http import sha256_and_size
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.ports.ledger import ManifestLedger

ASF_SEARCH_DOCS: Final[str] = "https://docs.asf.alaska.edu/asf_search/basics/"
BURST_LICENCE: Final[str] = (
    "Copernicus Sentinel data, free and open under the Sentinel Data Legal Notice; burst "
    "extraction and hosting by ASF DAAC"
)
BURST_LICENCE_URL: Final[str] = (
    "https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice"
)
BURST_DATASET: Final[str] = "SLC-BURST"
ASF_PAGE_LIMIT: Final[int] = 1000
LISTING_LEVEL: Final[str] = "burst-listing"
"""Not a product level. It keeps a listing from counting as a Sentinel-1 scene in the coverage
report, which reads "SLC" and "GRD" out of this field."""


class BurstSearchClient(Protocol):
    """One call: burst granules intersecting a polygon in a time window, as GeoJSON features."""

    def search(
        self, *, wkt: str, start: datetime, end: datetime, max_results: int | None
    ) -> list[dict[str, Any]]: ...


class AsfBurstSearchClient:
    """`BurstSearchClient` over `asf_search.geo_search(dataset="SLC-BURST")`."""

    def search(
        self, *, wkt: str, start: datetime, end: datetime, max_results: int | None
    ) -> list[dict[str, Any]]:
        import asf_search

        results = asf_search.geo_search(
            intersectsWith=wkt,
            dataset=BURST_DATASET,
            start=start,
            end=end,
            **({"maxResults": max_results} if max_results is not None else {}),
        )
        features: list[dict[str, Any]] = list(results.geojson()["features"])
        return features


def bbox_wkt(bbox: tuple[float, float, float, float]) -> str:
    w, s, e, n = bbox
    return f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"


def listing_path(data_dir: Path, aoi_id: str, start: datetime, end: datetime) -> Path:
    return data_dir / "interim" / "watch" / "bursts" / f"{aoi_id}_{start:%Y%m%d}_{end:%Y%m%d}.json"


def write_listing(path: Path, features: Sequence[dict[str, Any]]) -> Path:
    """Write a listing deterministically (sorted by scene name) so its sha256 is stable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(features, key=lambda f: str((f.get("properties") or {}).get("sceneName", "")))
    path.write_text(json.dumps(ordered, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_listing(path: Path) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def search_in_chunks(
    client: BurstSearchClient,
    *,
    wkt: str,
    start: datetime,
    end: datetime,
    chunk_days: int = 180,
) -> list[dict[str, Any]]:
    """Search a long window in slices, because ASF caps a single response.

    Slices are half-open on the right, so a granule on a boundary is returned exactly once;
    duplicates are removed on `sceneName` regardless, since the boundary handling is ASF's.
    """
    from datetime import timedelta

    seen: dict[str, dict[str, Any]] = {}
    cursor = start
    while cursor < end:
        stop = min(cursor + timedelta(days=chunk_days), end)
        for feature in client.search(wkt=wkt, start=cursor, end=stop, max_results=None):
            name = str((feature.get("properties") or {}).get("sceneName", ""))
            if name:
                seen[name] = feature
        cursor = stop
    return [seen[k] for k in sorted(seen)]


def fetch_listing(
    client: BurstSearchClient,
    *,
    data_dir: Path,
    aoi_id: str,
    bbox: tuple[float, float, float, float],
    start: datetime,
    end: datetime,
    ledger: ManifestLedger,
) -> tuple[Path, list[dict[str, Any]]]:
    """Search ASF, write the listing under `data_dir` and append its ledger row."""
    features = search_in_chunks(client, wkt=bbox_wkt(bbox), start=start, end=end)
    path = listing_path(data_dir, aoi_id, start, end)
    # Worked out before anything is written, and without following a link inside `data/`: a file
    # whose row then fails would lie there unrecorded and be read by the next run.
    ledger_path = (Path(data_dir.resolve().name) / path.relative_to(data_dir)).as_posix()
    write_listing(path, features)
    sha256, size = sha256_and_size(path)
    now = datetime.now(tz=UTC)
    ledger.append(
        ManifestEntry(
            recorded_at=now,
            source=DataSource.sentinel1_asf,
            product_id=f"{BURST_DATASET}-listing/{path.stem}",
            product_level=LISTING_LEVEL,
            aoi_id=aoi_id,
            path=ledger_path,
            url=ASF_SEARCH_DOCS,
            params={
                "dataset": BURST_DATASET,
                "intersects_with": bbox_wkt(bbox),
                "start": start.isoformat(),
                "end": end.isoformat(),
                "n_granules": len(features),
            },
            sha256=sha256,
            size_bytes=size,
            retrieved_at=now,
            licence=BURST_LICENCE,
            licence_source_url=BURST_LICENCE_URL,
            provenance=Provenance.real,
            status=ManifestStatus.fetched,
            time_start=start,
            time_end=end,
            bbox_4326=bbox,
            adapter="asf_bursts",
            adapter_version="0.1.0",
            notes=(
                "a search result, not a product; the checksum is of the listing as serac wrote it "
                "(merged and sorted), and `url` documents the search"
            ),
        )
    )
    return path, features
