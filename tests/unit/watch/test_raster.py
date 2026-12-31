"""Which elevation crop the slope watch reads when several sit side by side. Files are fictional."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from serac.models.watch.raster import (
    REGISTERED_DEM_SHA256,
    DemNotFetchedError,
    find_dem_crop,
    sha256_of,
)


def _crop(data_dir: Path, aoi_id: str, product: str, content: bytes) -> Path:
    path = data_dir / "raw" / "dem_glo30" / aoi_id / product / "glo30_crop.tif"
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    return path


def test_the_registered_crop_is_chosen_over_a_larger_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wanted = _crop(tmp_path, "a", "glo30_crop_a_b2000", b"registered")
    larger = _crop(tmp_path, "a", "glo30_crop_a_b5000", b"registered, and then some")
    monkeypatch.setitem(REGISTERED_DEM_SHA256, "a", sha256_of(wanted))
    assert find_dem_crop(tmp_path, "a") == (wanted, sha256_of(wanted))

    wanted.unlink()
    with pytest.raises(DemNotFetchedError, match=sha256_of(larger)):
        find_dem_crop(tmp_path, "a")


def test_an_area_without_a_registered_crop_never_picks_between_two(tmp_path: Path) -> None:
    """Gap 75: it used to take the larger one without a word."""
    only = _crop(tmp_path, "b", "glo30_crop_b_b0", b"small")
    assert find_dem_crop(tmp_path, "b") == (only, sha256_of(only))
    larger = _crop(tmp_path, "b", "glo30_crop_b_b2000", b"much larger")
    with pytest.raises(DemNotFetchedError, match="REGISTERED_DEM_SHA256") as stopped:
        find_dem_crop(tmp_path, "b")
    assert sha256_of(only) in str(stopped.value) and sha256_of(larger) in str(stopped.value)


def test_the_registered_crops_are_the_ones_the_slope_units_record(repo_root: Path) -> None:
    ledger = (repo_root / "data/manifest.jsonl").read_text(encoding="utf-8")
    assert set(REGISTERED_DEM_SHA256) == {"chamoli-rishiganga", "lhende-khola-trishuli"}
    for aoi_id, sha256 in REGISTERED_DEM_SHA256.items():
        report = repo_root / "reports" / "watch" / f"slope_units_{aoi_id}.json"
        assert json.loads(report.read_text(encoding="utf-8"))["dem_source_sha256"] == sha256
        assert f'"sha256":"{sha256}"' in ledger.replace('": "', '":"')
