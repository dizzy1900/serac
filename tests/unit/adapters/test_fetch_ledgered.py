"""`scripts/fetch_ledgered.py`, with a stand-in for the network. The files are made up."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).parents[3]
BODY = b"synthetic bytes"


@pytest.fixture(scope="module")
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "fetch_ledgered", ROOT / "scripts" / "fetch_ledgered.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _repo(tmp_path: Path, **change: Any) -> Path:
    """A real ledger row, moved to a made-up path with made-up bytes."""
    rows = (ROOT / "data" / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    row = next(r for r in map(json.loads, rows) if "dem_aw3d30/" in (r.get("path") or ""))
    row |= {
        "path": "data/raw/one/a.tif",
        "sha256": hashlib.sha256(BODY).hexdigest(),
        "size_bytes": len(BODY),
        **change,
    }
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "manifest.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    return tmp_path


def _gives(body: bytes) -> Any:
    def download(url: str) -> Iterator[bytes]:
        yield body[:4]
        yield body[4:]

    return download


def _run(script: ModuleType, repo: Path, *more: str, body: bytes = BODY) -> int:
    return int(script.main(["data/raw/one", "--repo", str(repo), *more], _gives(body)))


def test_a_file_is_kept_only_with_the_recorded_hash(script: ModuleType, tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    path = repo / "data/raw/one/a.tif"
    assert _run(script, repo) == 0 and not path.exists(), "without --yes nothing is downloaded"
    assert _run(script, repo, "--yes", body=b"other bytes") == 1
    assert not path.exists() and not list(path.parent.iterdir())
    assert _run(script, repo, "--yes") == 0 and path.read_bytes() == BODY


def test_a_file_that_is_already_there_is_never_overwritten(
    script: ModuleType, tmp_path: Path
) -> None:
    repo = _repo(tmp_path)
    path = repo / "data/raw/one/a.tif"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"mine")
    assert _run(script, repo, "--yes") == 1 and path.read_bytes() == b"mine"


@pytest.mark.parametrize(
    "change", [{"url": None}, {"params": {"mode": "window"}}, {"url": "http://example.org/a.tif"}]
)
def test_what_the_url_cannot_give_is_said_and_not_tried(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, Any]
) -> None:
    repo = _repo(tmp_path, **change)
    assert _run(script, repo, "--yes") == 1
    assert "cannot fetch data/raw/one/a.tif" in capsys.readouterr().out
    assert not (repo / "data/raw/one").exists()


def test_more_than_5_gb_is_refused(script: ModuleType, tmp_path: Path) -> None:
    repo = _repo(tmp_path, size_bytes=5_000_000_001)
    assert _run(script, repo, "--yes") == 1 and not (repo / "data/raw/one").exists()


def test_a_prefix_is_a_whole_folder_name(script: ModuleType, tmp_path: Path) -> None:
    repo = _repo(tmp_path, path="data/raw/one_more/a.tif")
    assert _run(script, repo, "--yes") == 1 and not (repo / "data/raw").exists()


def test_the_ledger_holds_every_tile_of_the_river_beds(script: ModuleType) -> None:
    ledger = script.JsonlManifestLedger(ROOT / "data" / "manifest.jsonl")
    found = script.wanted(
        ledger.entries(), ["data/raw/dem_aw3d30", "data/raw/dem_srtm_gl1", "data/raw/dem_glo30_aux"]
    )
    assert len(found) == 24 and all(script.why_not(row) is None for row in found)
