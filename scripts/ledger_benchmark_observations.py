"""Append ledger rows for data/benchmark/observations/ and the image windows behind it.

Run after `scripts/freeze_benchmark_observations.py`. A file is skipped when the latest row for its
path already has its hash, licence and note, so running this twice adds nothing. A row that changes
only the licence or the note is a correction, and says so in `params`.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance, Retention

ROOT = Path(__file__).resolve().parents[1]
OBS = ROOT / "data" / "benchmark" / "observations"
ADAPTER = "scripts/ledger_benchmark_observations.py"

EVENTS = {
    "bondo": "piz-cengalo-bondo-2017",
    "kolka": "kolka-karmadon-2002",
    "aru-1": "aru-co-2016-07",
    "aru1": "aru-co-2016-07",
    "aru-2": "aru-co-2016-09",
    "aru2": "aru-co-2016-09",
    "flat-creek-2013": "flat-creek-2013",
    "flat_creek_2013": "flat-creek-2013",
    "flat-creek-2015": "flat-creek-2015",
    "flat_creek_2015": "flat-creek-2015",
}
LICENCE = "Apache-2.0"
LANDSAT = (
    "USGS Landsat Collection 2: public domain, no restrictions",
    "https://www.usgs.gov/landsat-missions/landsat-data-access",
)
SENTINEL = (
    "Copernicus Sentinel data: free, full and open access under the Legal Notice on the use of "
    "Copernicus Sentinel Data and Service Information",
    "https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice",
)


def event_of(name: str) -> str | None:
    return next((event for key, event in EVENTS.items() if key in name), None)


def imagery_of(name: str) -> tuple[str, str, str]:
    """Licence, its URL and the credit line of the scenes behind one traced object.

    Kolka and Flat Creek were traced from Landsat alone and Bondo from Sentinel-2 alone. Aru used
    both.
    """
    landsat = "Landsat images courtesy of the U.S. Geological Survey"
    if name.startswith(("kolka", "flat")):
        return *LANDSAT, landsat
    if "bondo" in name:
        return *SENTINEL, "contains modified Copernicus Sentinel data 2017"
    if name.startswith("aru"):
        both = "contains modified Copernicus Sentinel data 2016; " + landsat
        return f"{SENTINEL[0]}. {LANDSAT[0]}", SENTINEL[1], both
    raise ValueError(f"no imagery recorded for {name}")


def terms_for(rel: str) -> tuple[str, str | None, str]:
    """Licence, licence URL and note for one file under data/benchmark/observations/."""
    name = rel.rsplit("/", 1)[-1]
    if rel.startswith("images/"):
        licence, url, credit = imagery_of(name)
        note = f"Preview of the tracings over the satellite scenes, for people; {credit}."
        return licence, url, note
    if rel.startswith("tracings/"):
        tracer = rel.split("/")[1]
        note = f"Written by {tracer} before the freeze and copied unchanged."
        if name.endswith(".geojson"):
            credit = imagery_of(name)[2]
            note += f" Traced by an automated agent from open satellite scenes; {credit}."
        return LICENCE, None, note
    if rel.startswith(("outlines/", "lines/")):
        note = (
            "Made by scripts/freeze_benchmark_observations.py from the two tracings under the rule "
            f"in FREEZE_RULE.md; {imagery_of(name)[2]}."
        )
        return LICENCE, None, note
    if rel == "number_check.csv":
        note = (
            "Each figure of section 7 of the pre-registration beside what its source says, with "
            "the source's URL and hash. Quotes are at most 15 words and belong to their publishers."
        )
        return LICENCE, None, note
    note = "Part of the frozen benchmark observations; see README.md in the same folder."
    return LICENCE, None, note


def scene_entries() -> list[ManifestEntry]:
    """One row for each image window a tracer read. The windows are not kept, only their hashes."""
    return [
        ManifestEntry(
            source=DataSource.source_document,
            product_id=f"benchmark_observations/{scene['tracer']}/{scene['site']}/{scene['scene']}",
            url=scene["stac_item"],
            params={"kind": "satellite_scene", "band_urls": scene["band_urls"]},
            sha256=scene["window_sha256"],
            size_bytes=scene["window_size_bytes"],
            retrieved_at=scene["retrieved_at"],
            licence=scene["licence"],
            licence_source_url=scene["licence_source_url"],
            provenance=Provenance.real,
            status=ManifestStatus.listed,
            retention=Retention.transient,
            time_start=scene["acquired"],
            time_end=scene["acquired"],
            bbox_4326=scene["window_bbox_4326"],
            adapter=ADAPTER,
            adapter_version="0.1.0",
            notes=(
                "Hash and size are of the window the tracer cut to the site from the listed bands. "
                f"Retrieval time: {scene['retrieved_at_basis']}."
            ),
        )
        for scene in json.loads((OBS / "scenes.json").read_text())["scenes"]
    ]


def main() -> None:
    ledger = JsonlManifestLedger(ROOT / "data" / "manifest.jsonl")
    before = list(ledger.entries())
    latest = {e.path: e for e in before if e.path}
    known = {e.product_id for e in before}
    scenes = [e for e in scene_entries() if e.product_id not in known]
    for entry in scenes:
        ledger.append(entry)
    print(f"{len(scenes)} scene row(s) added")
    added = 0
    for path in sorted(p for p in OBS.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        rel = path.relative_to(ROOT).as_posix()
        digest = sha256_of_file(path)
        inner = path.relative_to(OBS).as_posix()
        licence, licence_url, note = terms_for(inner)
        old = latest.get(rel)
        same_bytes = old is not None and old.sha256 == digest
        if old is not None and same_bytes and (old.licence, old.notes) == (licence, note):
            continue
        ledger.append(
            ManifestEntry(
                source=DataSource.serac_artefact,
                product_id=f"benchmark_observations/{inner}",
                event_id=event_of(path.name),
                path=rel,
                params={"corrects": "licence and attribution; same bytes"} if same_bytes else {},
                sha256=digest,
                size_bytes=path.stat().st_size,
                retrieved_at=datetime.fromtimestamp(path.stat().st_mtime, tz=UTC),
                licence=licence,
                licence_source_url=licence_url,
                provenance=Provenance.derived,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version="0.1.0",
                notes=note,
            )
        )
        added += 1
    print(f"{added} file row(s) added")


if __name__ == "__main__":
    main()
