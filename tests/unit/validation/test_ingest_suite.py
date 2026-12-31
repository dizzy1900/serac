"""validate-ingest: passes on the committed tree; corrupted ledgers fail the right rule."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.runout.terrain import ENSEMBLE_DEM_SHA256
from serac.validation.ingest import run_suite
from serac.validation.result import Severity, SuiteResult


def failed(result: SuiteResult) -> set[str]:
    return {c.name for c in result.checks if c.failed}


def names(result: SuiteResult) -> set[str]:
    return {c.name for c in result.checks}


def copy_tree(repo_root: Path, tmp_path: Path) -> Path:
    fake = tmp_path / "repo"
    shutil.copytree(repo_root / "data" / "fixtures", fake / "data" / "fixtures")
    # Every committed, non-DVC path the ledger references has to exist in the fake tree, or
    # `ingest.committed_files_present` fails for a reason the test is not about. `data/regions`
    # holds the discriminator's stratification artefact.
    shutil.copytree(repo_root / "data" / "regions", fake / "data" / "regions")
    shutil.copy(repo_root / "data" / "manifest.jsonl", fake / "data" / "manifest.jsonl")
    shutil.copytree(repo_root / "tests" / "fixtures", fake / "tests" / "fixtures")
    shutil.copytree(repo_root / "contracts", fake / "contracts")  # vendored CAP schemas
    # The published-reference file for the force-history gate is ledgered like any other
    # artefact under data/, so the copied tree needs it or `committed_files_present` fails on
    # a path the real repository has.
    shutil.copytree(repo_root / "data" / "references", fake / "data" / "references")
    shutil.copytree(repo_root / "data" / "benchmark", fake / "data" / "benchmark")
    return fake


def nisar_row(aoi: str, level: str, path: str, sha: str) -> ManifestEntry:
    return ManifestEntry(
        source=DataSource.nisar_asf,
        product_id=f"NISAR_{level}_{path[-6:]}",
        product_level=level,
        aoi_id=aoi,
        path=path,
        url="https://example.invalid/nisar",
        sha256=sha,
        size_bytes=2,
        retrieved_at=datetime(2026, 9, 3, tzinfo=UTC),
        licence="NASA open",
        provenance=Provenance.real,
        status=ManifestStatus.fetched,
        adapter="test",
        adapter_version="0",
    )


def test_passes_on_committed_tree(repo_root: Path) -> None:
    result = run_suite(repo_root)
    assert result.passed, [c for c in result.checks if c.failed]
    expected = {
        "ingest.ledger_parses",
        "ingest.fetched_rows_rehash",
        "ingest.committed_files_present",
        "ingest.not_fetched_rows_have_no_file",
        "ingest.fetched_rows_carry_provenance",
        "ingest.no_real_row_under_synthetic_dir",
        "ingest.no_synthetic_under_data",
        "ingest.synthetic_rows_labelled",
        "ingest.synthetic_files_recorded",
        "ingest.nisar_levels_not_mixed",
        "ingest.fixture_files_recorded",
    }
    assert expected <= names(result)
    rehash = next(c for c in result.checks if c.name == "ingest.fetched_rows_rehash")
    assert "re-hashed" in rehash.details


def test_ledgered_files_that_are_not_on_disk_are_a_warning(repo_root: Path, tmp_path: Path) -> None:
    """It used to be an info line about "DVC-tracked" paths, in a tree where DVC tracks nothing."""
    result = run_suite(copy_tree(repo_root, tmp_path))
    check = next(c for c in result.checks if c.name == "ingest.dvc_paths_not_pulled")
    assert not check.ok and check.severity is Severity.warning and not check.failed
    assert "not verified" in check.details and "no dvc.lock" in check.details


def test_missing_ledger(tmp_path: Path) -> None:
    assert failed(run_suite(tmp_path)) == {"ingest.ledger_exists"}


def test_unparseable_ledger(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    with (fake / "data" / "manifest.jsonl").open("a") as fh:
        fh.write('{"not": "a manifest entry"}\n')
    assert failed(run_suite(fake)) == {"ingest.ledger_parses"}


def test_tampered_fixture_fails_rehash(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    target = fake / "data" / "fixtures" / "asf" / "chamoli_s1_2021-01-01_2021-02-28.geojson"
    target.write_bytes(target.read_bytes() + b"\n")
    assert failed(run_suite(fake)) == {"ingest.fetched_rows_rehash"}


def test_unrecorded_fixture_file(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    (fake / "data" / "fixtures" / "stray.bin").write_bytes(b"stray")
    assert failed(run_suite(fake)) == {"ingest.fixture_files_recorded"}
    (fake / "data" / "fixtures" / "stray.bin").unlink()
    (fake / "tests" / "fixtures" / "synthetic" / "stray.tif").write_bytes(b"stray")
    assert failed(run_suite(fake)) == {"ingest.synthetic_files_recorded"}


def test_synthetic_under_data_and_real_under_synthetic(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    ledger_path = fake / "data" / "manifest.jsonl"
    rows = [
        json.loads(line) for line in ledger_path.read_text("utf-8").splitlines() if line.strip()
    ]
    synthetic = next(r for r in rows if r["provenance"] == "synthetic")
    real = next(
        r for r in rows if r["status"] == "fetched" and r["path"].startswith("data/fixtures/")
    )
    # bypass the pydantic guard on purpose: the suite must catch what a hand-edited ledger says
    tampered_real = dict(real, path="tests/fixtures/synthetic/hyp3/x.tif", entry_id="a" * 32)
    tampered_synth = dict(synthetic, path="data/fixtures/fake.tif", entry_id="b" * 32)
    with ledger_path.open("a") as fh:
        fh.write(json.dumps(tampered_real) + "\n")
    result = run_suite(fake)
    assert "ingest.no_real_row_under_synthetic_dir" in failed(result)
    with ledger_path.open("a") as fh:
        fh.write(json.dumps(tampered_synth) + "\n")
    result = run_suite(fake)
    # the manifest contract itself refuses synthetic paths under data/: the ledger stops parsing
    assert failed(result) == {"ingest.ledger_parses"}


def test_nisar_level_mixing_is_caught(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    raw = fake / "data" / "raw" / "nisar_asf" / "lhende-khola-trishuli"
    raw.mkdir(parents=True)
    import hashlib

    sha = hashlib.sha256(b"h5").hexdigest()
    ledger = JsonlManifestLedger(fake / "data" / "manifest.jsonl")
    for level, name in (("BETA", "a.h5"), ("PROVISIONAL", "b.h5")):
        (raw / name).write_bytes(b"h5")
        ledger.append(
            nisar_row(
                "lhende-khola-trishuli",
                level,
                f"data/raw/nisar_asf/lhende-khola-trishuli/{name}",
                sha,
            )
        )
    result = run_suite(fake)
    assert failed(result) == {"ingest.nisar_levels_not_mixed"}
    detail = next(c for c in result.checks if c.name == "ingest.nisar_levels_not_mixed").details
    assert "lhende-khola-trishuli" in detail and "beta" in detail and "provisional" in detail


def test_not_fetched_row_pointing_at_a_file(repo_root: Path, tmp_path: Path) -> None:
    fake = copy_tree(repo_root, tmp_path)
    ledger = JsonlManifestLedger(fake / "data" / "manifest.jsonl")
    ledger.append(
        ManifestEntry(
            source=DataSource.era5_cds,
            product_id="era5-x",
            aoi_id="chamoli-rishiganga",
            path="data/fixtures/FIXTURES.md",
            licence="x",
            provenance=Provenance.real,
            status=ManifestStatus.not_fetched,
            adapter="test",
            adapter_version="0",
        )
    )
    assert failed(run_suite(fake)) == {"ingest.not_fetched_rows_have_no_file"}


# -- one path, two requests ---------------------------------------------------------------------

LHENDE = "lhende-khola-trishuli"
CROP_PATH = f"data/raw/dem_glo30/{LHENDE}/glo30_crop_{LHENDE}/glo30_crop.tif"
T0 = datetime(2026, 9, 3, 19, 22, tzinfo=UTC)
SHARED = "ingest.paths_shared_by_requests"
REHASH = "ingest.fetched_rows_rehash"


def crop_row(content: bytes, minutes: int, path: str = CROP_PATH, **params: Any) -> ManifestEntry:
    return ManifestEntry(
        source=DataSource.dem_glo30,
        product_id=f"glo30_crop_{LHENDE}",
        aoi_id=LHENDE,
        path=path,
        url="https://example.invalid/dem",
        params=params,
        sha256=sha256(content).hexdigest(),
        size_bytes=len(content),
        recorded_at=T0 + timedelta(minutes=minutes),
        retrieved_at=T0,
        licence="test",
        provenance=Provenance.real,
        status=ManifestStatus.fetched,
        adapter="test",
        adapter_version="0",
    )


def ledger_repo(root: Path, on_disk: bytes, *rows: ManifestEntry) -> Path:
    """A repository holding these ledger rows and one file at the first row's path."""
    assert rows[0].path is not None
    target = root / rows[0].path
    target.parent.mkdir(parents=True)
    target.write_bytes(on_disk)
    ledger = JsonlManifestLedger(root / "data" / "manifest.jsonl")
    for row in rows:
        ledger.append(row)
    return root


def detail(result: SuiteResult, name: str) -> str:
    return next(c.details for c in result.checks if c.name == name)


def test_the_committed_ledger_holds_two_requests_for_the_lhende_dem(repo_root: Path) -> None:
    """The case below is real: these rows are why the frozen ensemble's DEM used to fail."""
    rows = [
        e
        for e in JsonlManifestLedger(repo_root / "data" / "manifest.jsonl").entries()
        if e.path == CROP_PATH
    ]
    by_buffer = {e.params["request"]["buffer_m"]: e for e in rows}
    assert set(by_buffer) == {1000.0, 2000.0} and len(rows) == 2
    assert by_buffer[1000.0].sha256 == ENSEMBLE_DEM_SHA256
    assert by_buffer[1000.0].recorded_at < by_buffer[2000.0].recorded_at
    terrain = json.loads((repo_root / "reports" / "runout" / "terrain.json").read_text("utf-8"))
    assert {r["dem_sha256"] for r in terrain["resolutions"]} == {ENSEMBLE_DEM_SHA256}
    assert CROP_PATH in detail(run_suite(repo_root), SHARED)


@pytest.mark.parametrize("on_disk", [b"narrow", b"wide crop"])
def test_either_request_that_shares_a_path_is_accepted_and_named(
    tmp_path: Path, on_disk: bytes
) -> None:
    narrow = crop_row(b"narrow", 0, request={"buffer_m": 1000.0})
    wide = crop_row(b"wide crop", 2, request={"buffer_m": 2000.0})
    repo = ledger_repo(tmp_path, on_disk, wide, narrow)
    result = run_suite(repo)
    assert REHASH not in failed(result)
    found = sha256(on_disk).hexdigest()
    assert f"on disk: {found[:8]}" in detail(result, SHARED)


def test_bytes_neither_request_recorded_still_fail(tmp_path: Path) -> None:
    repo = ledger_repo(
        tmp_path,
        b"tampered",
        crop_row(b"narrow", 0, request={"buffer_m": 1000.0}),
        crop_row(b"wide crop", 2, request={"buffer_m": 2000.0}),
    )
    result = run_suite(repo)
    assert REHASH in failed(result)
    assert "on disk: none of them" in detail(result, SHARED)


@pytest.mark.parametrize(
    ("path", "old", "new"),
    [
        # A repeat of the same request supersedes the earlier row.
        (CROP_PATH, {"request": {"buffer_m": 1000.0}}, {"request": {"buffer_m": 1000.0}}),
        # Rows that record no request cannot claim to be a different one.
        (CROP_PATH, {"mode": "a"}, {"mode": "b"}),
        # A committed file has one right version, whatever was asked for.
        (
            "data/fixtures/dem/crop.tif",
            {"request": {"buffer_m": 1000.0}},
            {"request": {"buffer_m": 2000.0}},
        ),
    ],
)
def test_a_superseded_version_still_fails(
    tmp_path: Path, path: str, old: dict[str, Any], new: dict[str, Any]
) -> None:
    repo = ledger_repo(
        tmp_path,
        b"old bytes",
        crop_row(b"old bytes", 0, path, **old),
        crop_row(b"new bytes", 2, path, **new),
    )
    assert REHASH in failed(run_suite(repo))
