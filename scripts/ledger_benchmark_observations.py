"""Append ledger rows for the files under data/benchmark/observations/.

Run after `scripts/freeze_benchmark_observations.py`. A file whose current hash is already the
latest row for its path is skipped, so running this twice adds nothing.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance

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
    if rel.startswith(("outlines/", "images/")):
        return (
            "Made by scripts/freeze_benchmark_observations.py from the two tracings under the rule "
            "in FREEZE_RULE.md; " + SENTINEL + "."
        )
    return "Part of the frozen benchmark observations; see README.md in the same folder."


def main() -> None:
    ledger = JsonlManifestLedger(ROOT / "data" / "manifest.jsonl")
    latest = {e.path: e.sha256 for e in ledger.entries() if e.path}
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
    print(f"{added} row(s) added")


if __name__ == "__main__":
    main()
