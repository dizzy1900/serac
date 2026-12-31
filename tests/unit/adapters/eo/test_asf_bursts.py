"""Burst listings: every one written under `data/` gets a ledger row. The granules are made up."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from serac import cli_watch
from serac.adapters.eo._http import sha256_and_size
from serac.adapters.eo.asf_bursts import fetch_listing, listing_path, read_listing
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestStatus
from serac.pipelines.coverage import column_matches

START, END = datetime(2022, 1, 1, tzinfo=UTC), datetime(2022, 3, 1, tzinfo=UTC)
BBOX = (85.0, 28.0, 85.5, 28.5)


class _Client:
    def search(self, **_: Any) -> list[dict[str, Any]]:
        return [{"properties": {"sceneName": name}} for name in ("B", "A")]


def test_a_listing_is_written_with_its_ledger_row(tmp_path: Path) -> None:
    """Gap 71: listings lay under `data/` and nothing recorded their checksum."""
    data = tmp_path / "data"
    ledger = JsonlManifestLedger(data / "manifest.jsonl")
    path, features = fetch_listing(
        _Client(), data_dir=data, aoi_id="x", bbox=BBOX, start=START, end=END, ledger=ledger
    )
    assert path == listing_path(data, "x", START, END) and read_listing(path) == features
    (row,) = ledger.entries()
    assert row.status is ManifestStatus.fetched and row.source is DataSource.sentinel1_asf
    assert row.path == "data/interim/watch/bursts/x_20220101_20220301.json"
    assert (row.sha256, row.size_bytes) == sha256_and_size(path)
    assert row.params["n_granules"] == 2 and row.licence_source_url
    # A list of scenes is not a scene: the coverage report must not count it as one.
    assert not column_matches("s1_slc", row) and not column_matches("s1_grd", row)


def test_a_linked_folder_does_not_leave_a_listing_without_a_row(tmp_path: Path) -> None:
    data, disk = tmp_path / "data", tmp_path / "other-disk"
    data.mkdir(), disk.mkdir()
    (data / "interim").symlink_to(disk)
    ledger = JsonlManifestLedger(data / "manifest.jsonl")
    fetch_listing(
        _Client(), data_dir=data, aoi_id="x", bbox=BBOX, start=START, end=END, ledger=ledger
    )
    (row,) = ledger.entries()
    assert row.path == "data/interim/watch/bursts/x_20220101_20220301.json"


def test_the_command_writes_no_listing_past_the_ledger() -> None:
    source = inspect.getsource(cli_watch.select_track_cmd)
    assert "fetch_listing(" in source and "write_listing(" not in source
