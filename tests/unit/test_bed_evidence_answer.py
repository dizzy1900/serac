"""`scripts/bed_evidence_answer.py`: the steps exist, are named rightly and come in order."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture(scope="module")
def answer(repo_root: Path) -> Any:
    path = repo_root / "scripts" / "bed_evidence_answer.py"
    spec = importlib.util.spec_from_file_location("bed_evidence_answer", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_step_is_a_script_that_knows_its_stage(
    answer: Any, repo_root: Path, tmp_path: Path
) -> None:
    laser = tmp_path / answer.RAW / "atl03"
    laser.mkdir(parents=True)
    (laser / "x.h5").touch()
    todo = answer.steps(tmp_path, tmp_path / "work", tmp_path / "dem.tif")
    assert [s[0] for s in todo][-3:] == [
        "river_levels_report.py", "bed_evidence_points.py", "bed_evidence_report.py",
    ]  # fmt: skip
    for step in todo:
        text = (repo_root / "scripts" / step[0]).read_text()
        for word in step[1:]:
            if word.startswith("--"):
                assert f'"{word}"' in text, (step[0], word)
        if step[1] in ("layers", "beds", "heights", "floors", "results"):
            assert f"def stage_{step[1]}(" in text
    assert len(answer.steps(tmp_path / "none", tmp_path, tmp_path)) == 6  # no laser file


def test_the_named_files_are_in_the_ledger(answer: Any, repo_root: Path) -> None:
    with (repo_root / "data" / "manifest.jsonl").open() as handle:
        rows = [json.loads(line) for line in handle]
    fetched = {r["path"] for r in rows if r["status"] == "fetched" and r.get("path")}
    for prefix in answer.TILES:
        assert any(p.startswith(prefix + "/") for p in fetched), prefix


def test_without_windows_it_stops_before_any_step(repo_root: Path, tmp_path: Path) -> None:
    script = str(repo_root / "scripts" / "bed_evidence_answer.py")
    run = [sys.executable, script, "--repo", str(tmp_path), "--work", str(tmp_path / "w")]
    done = subprocess.run(run, capture_output=True, text=True, check=False)
    assert done.returncode != 0 and "no 8 m window is held" in done.stderr
    assert not (tmp_path / "w").exists()
    dry = subprocess.run([*run, "--dry-run"], capture_output=True, text=True, check=True)
    assert "bed_evidence_report.py heights" in dry.stdout
