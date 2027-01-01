"""The ledger row of a file that the slope watch makes itself (gap 192).

Only single files. What a row of a folder should hash is not decided (ADR-0045), so the MintPy work
folder and the watch cube have no row.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.watch import WATCH_VERSION

DEM_AND_OUTLINES_LICENCE = (
    "derived from Copernicus DEM GLO-30 (see the DEM rows) and, where it holds glacier cover, "
    "from RGI 7.0 (CC-BY-4.0)"
)
SENTINEL_LICENCE = "derived from listings and jobs of Copernicus Sentinel-1 data (see their rows)"


def _inside(data_dir: Path, path: Path) -> Path:
    """`path` from `data_dir`, with `..` worked out. Links are not followed."""
    return Path(os.path.abspath(path)).relative_to(os.path.abspath(data_dir))


def _ledger_path(data_dir: Path, relative: Path) -> str:
    return (Path(data_dir.resolve().name) / relative).as_posix()


def is_recorded(data_dir: Path, path: Path) -> bool:
    """Do the bytes of `path` match its newest ledger row?"""
    name = _ledger_path(data_dir, _inside(data_dir, path))
    newest = None
    for entry in JsonlManifestLedger(data_dir / "manifest.jsonl").entries():
        if entry.path == name:
            newest = entry.sha256
    return newest == sha256_of_file(path)


def record_written_file(
    data_dir: Path,
    path: Path,
    *,
    product_id: str,
    aoi_id: str,
    licence: str,
    notes: str | None = None,
) -> ManifestEntry:
    """Append the row of `path` to the ledger of `data_dir`, after the file was written.

    The row's path starts with the name of the data folder, as every ledger row does. Writing a file
    again appends a new row, and `validate-ingest` holds the file to the newest one. A path outside
    `data_dir` is refused.
    """
    relative = _inside(data_dir, path)
    now = datetime.now(tz=UTC)
    return JsonlManifestLedger(data_dir / "manifest.jsonl").append(
        ManifestEntry(
            recorded_at=now,
            source=DataSource.serac_artefact,
            product_id=product_id,
            aoi_id=aoi_id,
            path=_ledger_path(data_dir, relative),
            sha256=sha256_of_file(path),
            size_bytes=path.stat().st_size,
            retrieved_at=now,
            licence=licence,
            provenance=Provenance.derived,
            status=ManifestStatus.fetched,
            adapter="slope_watch",
            adapter_version=WATCH_VERSION,
            notes=notes,
        )
    )
