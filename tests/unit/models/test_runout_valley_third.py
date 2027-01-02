"""The third program for valleys with sides: at rest, and against its record and the second one."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / "scripts/runout_valley_third.py"
spec = importlib.util.spec_from_file_location("runout_valley_third", PATH)
assert spec is not None and spec.loader is not None
third: Any = importlib.util.module_from_spec(spec)
spec.loader.exec_module(third)
RECORD = json.loads(third.RECORD.read_text())


def test_water_at_rest_stays_at_rest() -> None:
    x, bed, cos, _ = third.grid("B", 2.0)
    bed = bed - bed[:, :1]  # level along the valley, sides of 1.0 across it
    inside = (x > 1000.0) & (x < 2000.0)
    bed[~inside] += 100.0  # dry walls at both ends of a lake 20 m deep with dry banks
    still = np.where(inside[:, None], np.maximum(20.0 - bed, 0.0), 0.0)
    lake = still.copy()
    assert third._march(lake, bed, cos, 8.0, 2.0, 20.0, np.full(len(x), np.nan)) > 0
    assert np.abs(lake - still).max() < 1e-9


def test_a_coarse_run_gives_the_record_again() -> None:
    made = third.run("A", 4.0)
    kept = next(r for r in RECORD["runs"] if r["valley"] == "A" and r["across_m"] == 4.0)
    assert made["arrival_s"] == pytest.approx(kept["arrival_s"], abs=0.02)
    assert abs(made["mass_error"]) < 1e-12


def test_it_confirms_the_second_program_and_not_the_solver() -> None:
    """Near the second program from the early side; the solver on its finest cells is later."""
    runs = json.loads(third.SECOND.read_text())["solver_runs"]
    for row in RECORD["at_4500_m"]:
        assert -1.5 < row["finest_over_second_percent"] < 0.0
        coarse, middle, fine = row["third_program_s"]
        assert coarse < middle < fine and fine - middle < middle - coarse
        solver = next(
            r["arrival_s"]["0.02"][-1]
            for r in runs
            if (r["valley"], r["angle_deg"], r["cells_m"]) == (row["valley"], 0.0, 3.75)
        )
        assert solver > 1.03 * row["on_an_endless_mesh_s"]


def test_it_shares_no_code_with_the_other_two() -> None:
    assert "serac.models" not in PATH.read_text()
    assert "import valley_reference" not in PATH.read_text()
