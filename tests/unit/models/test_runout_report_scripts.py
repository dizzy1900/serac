"""The scripts that give the solver no side outlets refuse a bed that has them (gap 104 f)."""

from __future__ import annotations

import importlib.util
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
from tests.unit.models.test_runout_pipeline import _ramp_terrain

SHARED = "runout_connectivity_report"
IMPORTERS = ("compiled", "grid_cost", "stability", "step_cost")


@pytest.fixture
def report(repo_root: Path) -> ModuleType:
    """`scripts/` is not a package, so the script is loaded from its file."""
    path = repo_root / "scripts" / f"{SHARED}.py"
    spec = importlib.util.spec_from_file_location(f"{SHARED}_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_bed_with_side_outlets_or_added_ground_is_refused(
    report: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    closed = _ramp_terrain(tmp_path)
    cells = np.zeros(closed.shape, dtype=bool)
    cells[14, 40] = True
    monkeypatch.setattr(report, "corridor_terrain", lambda *_args, **_more: closed)
    assert report.terrain(tmp_path, None, 60.0, "links") is closed
    for name in ("side_outlet_mask", "extension_mask"):
        opened = replace(closed, **{name: cells})
        monkeypatch.setattr(report, "corridor_terrain", lambda *_args, _bed=opened, **_more: _bed)
        with pytest.raises(ValueError, match="cannot use a bed with side outlets"):
            report.terrain(tmp_path, None, 60.0, "links")


@pytest.mark.parametrize("name", IMPORTERS)
def test_the_four_reports_take_their_corridor_from_there(repo_root: Path, name: str) -> None:
    text = (repo_root / "scripts" / f"runout_{name}_report.py").read_text(encoding="utf-8")
    assert f"from {SHARED} import ground_to_run_on" in text
    assert "corridor_terrain(" not in text and "build_terrain(" not in text
