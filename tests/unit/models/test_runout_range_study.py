"""The low-friction study runs only with a kernel that was checked against the frozen ensemble."""

from __future__ import annotations

import importlib.util
import json
import shutil
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_pipeline import _ramp_terrain

from serac.models.runout.terrain import ENSEMBLE_DEM_SHA256


@pytest.fixture
def study(repo_root: Path) -> ModuleType:
    """`scripts/` is not a package, so the script is loaded from its file."""
    path = repo_root / "scripts" / "runout_range_study.py"
    spec = importlib.util.spec_from_file_location("runout_range_study_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_verification_covers_the_committed_kernel(study: ModuleType) -> None:
    study.require_verified_kernel()
    design = json.loads((study.OUT / "design.json").read_text(encoding="utf-8"))
    assert design["dem_sha256"] == study.DEM_SHA256 == ENSEMBLE_DEM_SHA256


def test_the_study_refuses_a_bed_with_side_outlets_or_added_ground(
    study: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """It takes arrivals from the whole domain and gives the solver no side outlets."""
    closed = _ramp_terrain(tmp_path)
    cells = np.zeros(closed.shape, dtype=bool)
    cells[14, 40] = True
    monkeypatch.setattr(study, "corridor_terrain", lambda *_args, **_more: closed)
    assert study.terrain(60.0) is closed
    for name in ("side_outlet_mask", "extension_mask"):
        opened = replace(closed, **{name: cells})
        monkeypatch.setattr(study, "corridor_terrain", lambda *_args, _bed=opened, **_more: _bed)
        with pytest.raises(ValueError, match="cannot use a bed with side outlets"):
            study.terrain(60.0)


def _missing(_record: dict[str, Any]) -> None:
    return None


def _other_kernel(record: dict[str, Any]) -> dict[str, Any]:
    return {**record, "kernel_sha256": "0" * 64}


def _no_members(record: dict[str, Any]) -> dict[str, Any]:
    return {**record, "frozen_members": []}


def _reach_off_by_a_metre(record: dict[str, Any]) -> dict[str, Any]:
    record["frozen_members"][0]["reach_km"][0] += 0.001
    return record


def _steps_off(record: dict[str, Any]) -> dict[str, Any]:
    record["frozen_members"][-1]["steps"][0] *= 1.002
    return record


def _time_off(record: dict[str, Any]) -> dict[str, Any]:
    record["frozen_members"][-1]["simulated_time_s"][0] *= 1.006
    return record


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_missing, "is missing"),
        (_other_kernel, "another kernel"),
        (_no_members, "no frozen member"),
        (_reach_off_by_a_metre, "reach_km"),
        (_steps_off, "steps"),
        (_time_off, "simulated_time_s"),
    ],
)
def test_run_refuses_without_a_passing_verification(
    study: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: Any,
    message: str,
) -> None:
    def no_pool(*_args: Any) -> None:
        raise AssertionError("the study started without a verified kernel")

    record = json.loads((study.OUT / "kernel_verification.json").read_text(encoding="utf-8"))
    shutil.copy(study.OUT / "design.json", tmp_path)
    monkeypatch.setattr(study, "OUT", tmp_path)
    monkeypatch.setattr(study, "ProcessPoolExecutor", no_pool)
    # The design check has its own message; this test is about the kernel's record.
    monkeypatch.setattr(study, "stable_hash", lambda _design: _frozen_hash(tmp_path))
    changed = change(record)
    if changed is not None:
        (tmp_path / "kernel_verification.json").write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SystemExit, match=message):
        study.run(1)


def _frozen_hash(directory: Path) -> str:
    frozen = json.loads((directory / "design.json").read_text(encoding="utf-8"))
    return str(frozen["design_hash"])
