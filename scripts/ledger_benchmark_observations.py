"""Append ledger rows for data/benchmark/observations/ and the image windows behind it.

Run after `scripts/freeze_benchmark_observations.py`. A file whose current hash is already the
latest row for its path is skipped, so running this twice adds nothing.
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
SENTINEL = "contains modified Copernicus Sentinel data 2016-2017"
LICENCE = "Apache-2.0"


def event_of(name: str) -> str | None:
    return next((event for key, event in EVENTS.items() if key in name), None)


def note_for(rel: str) -> str:
    if rel.startswith("tracings/"):
        tracer = rel.split("/")[1]
        return (
            f"Written by {tracer} before the freeze and copied unchanged. Traced by an automated "
            "agent from open Landsat (USGS, public domain) and Sentinel-2 scenes; " + SENTINEL + "."
        )
    if rel.startswith("images/"):
        return "Preview of both tracings over the satellite scenes, for people; " + SENTINEL + "."
    if rel == "number_check.csv":
        return (
            "Each figure of section 7 of the pre-registration beside what its source says, with "
            "the source's URL and hash. Quotes are at most 15 words and belong to their publishers."
        )
    if rel.startswith(("outlines/", "lines/")):
        return (
            "Made by scripts/freeze_benchmark_observations.py from the two tracings under the rule "
            "in FREEZE_RULE.md; " + SENTINEL + "."
        )
    return "Part of the frozen benchmark observations; see README.md in the same folder."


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
    latest = {e.path: e.sha256 for e in before if e.path}
    known = {e.product_id for e in before}
    scenes = [e for e in scene_entries() if e.product_id not in known]
    for entry in scenes:
        ledger.append(entry)
    print(f"{len(scenes)} scene row(s) added")
    added = 0
    for path in sorted(p for p in OBS.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        rel = path.relative_to(ROOT).as_posix()
        digest = sha256_of_file(path)
        if latest.get(rel) == digest:
            continue
        inner = path.relative_to(OBS).as_posix()
        ledger.append(
            ManifestEntry(
                source=DataSource.serac_artefact,
                product_id=f"benchmark_observations/{inner}",
                event_id=event_of(path.name),
                path=rel,
                sha256=digest,
                size_bytes=path.stat().st_size,
                retrieved_at=datetime.fromtimestamp(path.stat().st_mtime, tz=UTC),
                licence=LICENCE,
                provenance=Provenance.derived,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version="0.1.0",
                notes=note_for(inner),
            )
        )
        added += 1
    print(f"{added} file row(s) added")


if __name__ == "__main__":
    main()
