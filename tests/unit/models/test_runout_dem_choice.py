"""One rule chooses the corridor DEM: by checksum, never by size or age."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from typer.testing import CliRunner

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.cli_runout import app
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.runout import driver, terrain
from serac.models.runout.ensemble import EnsembleDesign
from serac.models.runout.retired import FLAG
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
    product_id: str = "crop",
) -> ManifestEntry:
    return ManifestEntry(
        source=DataSource.dem_glo30,
        product_id=product_id,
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


def test_a_quality_mask_is_not_an_elevation_model(repo: Path) -> None:
    """GLO-30's masks carry the same source and area, and are the newest rows for Langtang."""
    mask = b"a height error mask"
    JsonlManifestLedger(repo / "data" / "manifest.jsonl").append(
        row(mask, "data/raw/aux/HEM.tif", 99, product_id="dem_glo30_aux/tile_HEM")
    )
    named = write(repo, "data/raw/aux/HEM.tif", mask)
    with pytest.raises(ValueError, match="unknown provenance"):
        find_corridor_dem(repo, path=named)
    with pytest.raises(FileNotFoundError, match="no fetched GLO-30 row"):
        find_corridor_dem(repo, sha256=digest(mask))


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


CHAMOLI = "chamoli-rishiganga"
CHAMOLI_FIXTURE = f"data/fixtures/dem_glo30/{CHAMOLI}/glo30_crop.tif"


def test_another_area_has_no_default_and_is_told_its_own_crops(repo: Path) -> None:
    """The ensemble's checksum belongs to Lhende, so it must not be asked of another area."""
    other = write(repo, "data/raw/other.tif", ELSEWHERE)
    with pytest.raises(ValueError, match="no default DEM") as error:
        find_corridor_dem(repo, CHAMOLI)
    assert digest(ELSEWHERE) in str(error.value)
    assert digest(NARROW) not in str(error.value)
    chosen = (other, digest(ELSEWHERE))
    assert find_corridor_dem(repo, CHAMOLI, sha256=digest(ELSEWHERE)) == chosen
    assert find_corridor_dem(repo, CHAMOLI, path=other) == chosen
    with pytest.raises(ValueError, match="none"):
        find_corridor_dem(repo, "blatten-lotschental")


@pytest.mark.parametrize("option", ["--dem-sha256", "--dem"])
def test_the_terrain_command_runs_for_chamoli_on_its_fixture(repo_root: Path, option: str) -> None:
    """Real data. The fixture covers the source zone only, and the summary has to say so."""
    fixture = repo_root / CHAMOLI_FIXTURE
    sha = digest(fixture.read_bytes())
    value = sha if option == "--dem-sha256" else str(fixture)
    args = ["terrain", "--repo", str(repo_root), "--aoi", CHAMOLI, "--resolution-m", "90"]
    result = CliRunner().invoke(app, [*args, option, value])
    assert result.exit_code == 0, result.output
    summary = json.loads(result.stdout)
    assert summary["dem_sha256"] == sha
    assert summary["corridor_cells_without_dem"] > summary["cells_active"] > 0


def test_study_and_run_pass_the_choice_on(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, object]] = []

    def record(*_: object, **kwargs: object) -> tuple[Path, Path]:
        seen.append(kwargs)
        return tmp_path, tmp_path

    monkeypatch.setattr("serac.models.runout.study.run_study", record)
    monkeypatch.setattr(driver, "run_ensemble", record)
    choice = ["--dem", "x.tif", "--dem-sha256", "ab", FLAG]
    for command in ("study", "run"):
        result = CliRunner().invoke(app, [command, "--repo", str(repo_root), *choice])
        assert result.exit_code == 0, result.output
    assert [(k["dem"], k["dem_sha256"]) for k in seen] == [(Path("x.tif"), "ab")] * 2


def test_run_checks_the_dem_before_it_writes_to_the_index(repo: Path) -> None:
    """A missing DEM must not become one crashed row per member, and one index holds one DEM."""
    design = EnsembleDesign(n_members=2, seed=1, resolutions=((90.0, 2),), settings_template={})
    index = repo / "reports" / "runout" / driver.INDEX_FILENAME
    with pytest.raises(FileNotFoundError, match="not available"):
        driver.run_ensemble(repo, design)
    assert not index.exists()

    write(repo, path_of(2000), WIDE)
    # No dem_sha256, as in the frozen ensemble's rows; of this solver, or it is refused for that.
    before = json.dumps({"index": 0, "solver_version": driver.SOLVER_VERSION}) + "\n"
    index.write_text(before, encoding="utf-8")
    with pytest.raises(ValueError, match="already holds members run on DEM"):
        driver.run_ensemble(repo, design, dem_sha256=digest(WIDE))
    assert index.read_text(encoding="utf-8") == before
