"""One rule chooses the corridor DEM: by checksum, never by size or age."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.runout import terrain
from serac.models.runout.terrain import DEFAULT_AOI, corridor_terrain, find_corridor_dem

NARROW = b"narrow"
WIDE = b"a wider and newer crop"
ELSEWHERE = b"another area"
T0 = datetime(2026, 9, 3, 19, 22, tzinfo=UTC)
OLD_PATH = f"data/raw/dem_glo30/{DEFAULT_AOI}/glo30_crop_{DEFAULT_AOI}/glo30_crop.tif"


def digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def path_of(buffer_m: int) -> str:
    return f"data/raw/dem_glo30/{DEFAULT_AOI}/glo30_crop_{DEFAULT_AOI}_b{buffer_m}/glo30_crop.tif"


def row(
    content: bytes,
    path: str,
    minutes: int,
    aoi_id: str = DEFAULT_AOI,
    status: ManifestStatus = ManifestStatus.fetched,
) -> ManifestEntry:
    return ManifestEntry(
        source=DataSource.dem_glo30,
        product_id="crop",
        aoi_id=aoi_id,
        path=path,
        url="https://example.invalid/dem",
        params={"request": {"buffer_m": 1000.0 + minutes}},
        sha256=digest(content),
        size_bytes=len(content),
        recorded_at=T0 + timedelta(minutes=minutes),
        retrieved_at=T0,
        licence="test",
        provenance=Provenance.real,
        status=status,
        adapter="test",
        adapter_version="0",
    )


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Two crops of one AOI at the old shared path and at a path each; no file on disk yet."""
    monkeypatch.setattr(terrain, "ENSEMBLE_DEM_SHA256", digest(NARROW))
    ledger = JsonlManifestLedger(tmp_path / "data" / "manifest.jsonl")
    for entry in (
        row(NARROW, OLD_PATH, 0),
        row(WIDE, OLD_PATH, 2),
        row(NARROW, path_of(1000), 3),
        row(WIDE, path_of(2000), 4),
        row(ELSEWHERE, "data/raw/other.tif", 5, aoi_id="chamoli-rishiganga"),
    ):
        ledger.append(entry)
    return tmp_path


def write(repo: Path, path: str, content: bytes) -> Path:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target


def test_the_ensemble_crop_wins_over_a_larger_and_newer_one(repo: Path) -> None:
    write(repo, path_of(2000), WIDE)
    narrow = write(repo, path_of(1000), NARROW)
    assert find_corridor_dem(repo) == (narrow, digest(NARROW))
    assert find_corridor_dem(repo, sha256=digest(WIDE)) == (
        repo / path_of(2000),
        digest(WIDE),
    )


def test_another_crop_at_the_shared_path_is_refused_not_used(repo: Path) -> None:
    shared = write(repo, OLD_PATH, WIDE)
    with pytest.raises(FileNotFoundError, match=digest(WIDE)):
        find_corridor_dem(repo)
    shared.write_bytes(NARROW)
    assert find_corridor_dem(repo) == (shared, digest(NARROW))


def test_a_named_file_is_hashed_and_must_be_ledgered_for_the_aoi(repo: Path) -> None:
    named = write(repo, "elsewhere/dem.tif", WIDE)
    assert find_corridor_dem(repo, path=named) == (named, digest(WIDE))
    with pytest.raises(ValueError, match="not the requested"):
        find_corridor_dem(repo, path=named, sha256=digest(NARROW))
    for unledgered in (b"tampered", ELSEWHERE):
        named.write_bytes(unledgered)
        with pytest.raises(ValueError, match="unknown provenance"):
            find_corridor_dem(repo, path=named)


def test_only_a_fetched_row_vouches_for_a_file(repo: Path) -> None:
    listed = b"listed only"
    JsonlManifestLedger(repo / "data" / "manifest.jsonl").append(
        row(listed, "data/raw/listed.tif", 6, status=ManifestStatus.listed)
    )
    named = write(repo, "data/raw/listed.tif", listed)
    with pytest.raises(ValueError, match="unknown provenance"):
        find_corridor_dem(repo, path=named)
    with pytest.raises(FileNotFoundError, match="no fetched GLO-30 row"):
        find_corridor_dem(repo, sha256=digest(listed))


def test_corridor_terrain_does_not_take_a_checksum_on_trust(
    repo_root: Path, tmp_path: Path
) -> None:
    """The caller names a file and may say which crop it must be; it cannot supply the stamp."""
    tampered = write(tmp_path, "dem.tif", b"tampered")
    with pytest.raises(ValueError, match="unknown provenance"):
        corridor_terrain(
            repo_root, resolution_m=60.0, dem=tampered, dem_sha256=terrain.ENSEMBLE_DEM_SHA256
        )
