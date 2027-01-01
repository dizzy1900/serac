"""The rehearsal with made-up strips stays out of the repository and counts mistakes rightly."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rehearsal() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bed_evidence_rehearsal", REPO / "scripts" / "bed_evidence_rehearsal.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_in(rehearsal: ModuleType, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(folder)
    monkeypatch.setattr(sys, "argv", ["x", "--work", "w", "--truth", "patch-breach"])
    rehearsal.main()


def test_it_refuses_the_repository_itself(
    rehearsal: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(SystemExit, match="may not lie in the repository"):
        run_in(rehearsal, tmp_path / "serac", monkeypatch)
    assert not list((tmp_path / "serac").iterdir())


def test_it_refuses_a_copy_that_holds_real_windows(
    rehearsal: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = tmp_path / "rehearsal-a/data/raw/bed_evidence/hma8m"
    held.mkdir(parents=True)
    (held / "HMA_DEM8m_AT_20151103_0530_A_B_km000.0.tif").write_bytes(b"real")
    with pytest.raises(SystemExit, match="not made up"):
        run_in(rehearsal, tmp_path / "rehearsal-a", monkeypatch)
    assert [p.name for p in held.iterdir()] == ["HMA_DEM8m_AT_20151103_0530_A_B_km000.0.tif"]


@pytest.mark.parametrize(
    ("verdict", "error", "expected"),
    [
        (None, 40.0, False),
        ("agrees", 2.0, False),
        ("agrees", 30.0, True),
        ("agrees", -30.0, True),
        ("against: too high", 30.0, False),
        ("against: too high", -30.0, True),
        ("against: too deep", -30.0, False),
        ("against: too deep", 30.0, True),
        ("against: too deep", 0.0, True),
    ],
)
def test_what_counts_as_wrong(
    rehearsal: ModuleType, verdict: str | None, error: float, expected: bool
) -> None:
    assert rehearsal.wrong(verdict, [np.full(5, error)] * 2, 17.0) is expected


def test_the_record_is_labelled_and_has_no_wrong_verdict() -> None:
    record = json.loads((REPO / "reports/bed_evidence/rehearsal.json").read_text())
    assert record["provenance"] == "synthetic"
    assert len(record["runs"]) == 3
    assert all(run["wrong"] == [] for run in record["runs"])
    assert {b["verdict"] for run in record["runs"] for b in run["barriers"]} == {"unknown"}
