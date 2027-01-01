"""Each single file that the slope watch writes under `data/` gets a ledger row (gap 192).

Everything here is fictional and lives under `tmp_path`.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.geo import GridSpec
from serac.domain.manifest import ManifestEntry, ManifestStatus, Provenance
from serac.models.watch import glaciers, insar_jobs, plan, slope_units
from serac.models.watch.ledger import record_written_file
from serac.models.watch.raster import GriddedDem


def _ridge(size: int = 60) -> GriddedDem:
    """A fictional north-south ridge, steep enough on both flanks to have slope units."""
    profile = 30.0 * (size / 2 - np.abs(np.arange(size, dtype=np.float64) - size / 2))
    grid = GridSpec(
        aoi_id="test-aoi",
        epsg=32644,
        resolution_m=30.0,
        x_min=300_000.0,
        y_min=3_000_000.0,
        x_max=300_000.0 + size * 30.0,
        y_max=3_000_000.0 + size * 30.0,
        width=size,
        height=size,
    )
    return GriddedDem(
        grid=grid,
        elevation_m=np.tile(profile, (size, 1)) + 3000.0,
        source_path="tests/fictional.tif",
        source_sha256="0" * 64,
        resampling="bilinear",
    )


def _rows(data_dir: Path) -> dict[str, ManifestEntry]:
    """The newest row of each path, as `validate-ingest` reads the ledger."""
    return {
        entry.path: entry
        for entry in JsonlManifestLedger(data_dir / "manifest.jsonl").entries()
        if entry.path is not None
    }


def _assert_recorded(data_dir: Path, path: Path) -> ManifestEntry:
    entry = _rows(data_dir)[f"{data_dir.name}/{path.relative_to(data_dir).as_posix()}"]
    assert entry.status is ManifestStatus.fetched
    assert entry.provenance is Provenance.derived
    assert (entry.sha256, entry.size_bytes) == (sha256_of_file(path), path.stat().st_size)
    return entry


def test_a_row_names_the_file_from_the_data_folder_and_hashes_it(tmp_path: Path) -> None:
    data = tmp_path / "data"
    path = data / "interim" / "watch" / "one.json"
    path.parent.mkdir(parents=True)
    path.write_text("first\n", encoding="utf-8")
    record_written_file(data, path, product_id="one", aoi_id="test-aoi", licence="fictional")
    path.write_text("second, written again\n", encoding="utf-8")
    record_written_file(data, path, product_id="one", aoi_id="test-aoi", licence="fictional")
    _assert_recorded(data, path)
    assert len(list(JsonlManifestLedger(data / "manifest.jsonl").entries())) == 2


def test_a_file_outside_the_data_folder_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        record_written_file(
            tmp_path / "data", other, product_id="x", aoi_id="test-aoi", licence="fictional"
        )
    assert not (tmp_path / "data" / "manifest.jsonl").exists()


def test_the_slope_units_their_records_and_the_label_raster_are_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    outlines = gpd.GeoDataFrame({"geometry": [box(0, 0, 1, 1)]}, crs="EPSG:4326")
    monkeypatch.setattr(slope_units, "aoi_dem", lambda *_: _ridge())
    monkeypatch.setattr(
        glaciers,
        "fetch_rgi7",
        lambda **_: glaciers.GlacierOutlines(
            available=True, geometries=outlines, source_refs=["fictional-outlines"]
        ),
    )
    slope_units.build_slope_units(
        data_dir=data,
        reports_dir=tmp_path / "reports",
        aoi_dir=data / "aoi" / "test-aoi",
        aoi_id="test-aoi",
        min_area_m2=9000.0,
    )
    for path in (
        slope_units.slope_units_path(data, "test-aoi"),
        slope_units.labels_path(data, "test-aoi"),
        data / "interim" / "watch" / "slope_units_test-aoi.jsonl",
    ):
        _assert_recorded(data, path)


def test_the_network_plan_is_recorded(tmp_path: Path) -> None:
    data = tmp_path / "data"
    fake: Any = SimpleNamespace(
        aoi_id="test-aoi", model_dump=lambda **_: {"aoi_id": "test-aoi", "pairs": []}
    )
    path = plan.write_network_plan(data, fake)
    assert path == plan.network_plan_path(data, "test-aoi")
    assert json.loads(path.read_text(encoding="utf-8"))["aoi_id"] == "test-aoi"
    _assert_recorded(data, path)


def test_the_clipped_outlines_and_their_note_are_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    aoi_dir = data / "aoi" / "test-aoi"
    aoi_dir.mkdir(parents=True)
    (aoi_dir / "aoi.json").write_text(
        json.dumps({"cube_extent_bbox_4326": [85.0, 28.0, 85.1, 28.1]}), encoding="utf-8"
    )
    outlines = gpd.GeoDataFrame({"geometry": [box(85.0, 28.0, 85.05, 28.05)]}, crs="EPSG:4326")

    def _fictional_archive(url: str, dest: Path) -> tuple[str, int]:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fictional")
        return sha256_of_file(dest), dest.stat().st_size

    monkeypatch.setattr(glaciers, "_download", _fictional_archive)
    monkeypatch.setattr(glaciers, "_read_region", lambda *_: outlines)
    glaciers.fetch_rgi7(data_dir=data, aoi_dir=aoi_dir, aoi_id="test-aoi", online=True)
    clipped = data / "interim" / "watch" / "glaciers_rgi7_test-aoi.parquet"
    _assert_recorded(data, clipped)
    _assert_recorded(data, clipped.with_suffix(".json"))


def _job(pair_id: str) -> insar_jobs.PairJob:
    now = datetime(2000, 1, 1, tzinfo=UTC)
    return insar_jobs.PairJob(
        pair_id=pair_id,
        job_id="fictional",
        job_name="fictional",
        status="PENDING",
        submitted_at=now,
        updated_at=now,
        manifest_entry_ids=[],
    )


def test_the_jobs_file_gets_one_row_per_run_that_changed_it_even_a_broken_one(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    path = insar_jobs.jobs_ledger_path(data, "test-aoi")
    with pytest.raises(RuntimeError), insar_jobs.recording_jobs_file(data, "test-aoi"):
        insar_jobs.append_job(path, _job("a"))
        insar_jobs.append_job(path, _job("b"))
        raise RuntimeError("the run broke off")
    _assert_recorded(data, path)
    with insar_jobs.recording_jobs_file(data, "test-aoi"):
        pass
    assert len(list(JsonlManifestLedger(data / "manifest.jsonl").entries())) == 1


def test_a_later_run_records_a_jobs_file_that_a_killed_run_left_without_a_row(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    path = insar_jobs.jobs_ledger_path(data, "test-aoi")
    with insar_jobs.recording_jobs_file(data, "test-aoi"):
        insar_jobs.append_job(path, _job("a"))
    insar_jobs.append_job(path, _job("b"))  # a killed run: written, and no row
    with insar_jobs.recording_jobs_file(data, "test-aoi"):
        pass
    _assert_recorded(data, path)


def test_a_path_that_climbs_out_of_the_data_folder_is_refused(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (tmp_path / "out.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        record_written_file(
            data, data / ".." / "out.json", product_id="x", aoi_id="test-aoi", licence="f"
        )
