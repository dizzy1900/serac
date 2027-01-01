"""The small cases of the search for r.avaflow's water: offline, no container is started."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from serac.models.runout.comparison_cases import all_runs
from serac.models.runout.comparison_ravaflow import command
from serac.models.runout.comparison_reader import Zeta


@pytest.fixture(scope="module")
def study(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "ravaflow_volume_study", repo_root / "scripts" / "ravaflow_volume_study.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_base_case_is_told_what_the_plan_tells_its_case_a1(study: ModuleType) -> None:
    run = next(r for r in all_runs() if r.name == "A1-60m")
    of_the_plan = {a.partition("=")[0]: a.partition("=")[2] for a in command(run, Zeta.XI)}
    here = {a.partition("=")[0]: a.partition("=")[2] for a in study.CASES["K0"]().command()}
    differ = {k for k in of_the_plan.keys() | here.keys() if of_the_plan.get(k) != here.get(k)}
    assert differ == {"prefix", "cellsize", "time"}


def test_a_case_is_a_copy_and_changing_it_changes_no_other(study: ModuleType) -> None:
    one = study.CASES["MD"]()
    one.bed += 1000.0
    one.options["limiter"] = "3"
    again = study.CASES["MD"]()
    assert float(again.bed.max()) < 1000.0
    assert "limiter" not in again.options
    assert "limiter=3" not in study.CASES["MD-wide-rim"]().command()


def test_the_wide_rim_changes_nothing_inside(study: ModuleType) -> None:
    for name in ("MA", "MB", "MD"):
        narrow, wide = study.CASES[name](), study.CASES[f"{name}-wide-rim"]()
        assert np.array_equal(wide.bed[6:-6, 6:-6], narrow.bed)
        assert np.array_equal(wide.depth[6:-6, 6:-6], narrow.depth)
        assert wide.command() == narrow.command()
        assert float(wide.depth.sum()) == float(narrow.depth.sum())


def test_every_row_names_a_case_that_the_script_still_builds(
    study: ModuleType, repo_root: Path
) -> None:
    rows = repo_root / "reports" / "ravaflow_comparison" / "volume" / "rows.jsonl"
    for line in rows.read_text().splitlines():
        row = json.loads(line)
        one = study.CASES[row["case"]]()
        assert row["command"] == one.command(), row["case"]
        assert row["cells"] == list(one.bed.shape), row["case"]
        assert "one phase, made-up ground" in row["program"]


def test_the_table_is_the_one_the_rows_give(
    study: ModuleType, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo_root)
    assert (study.OUT / "TABLE.md").read_text() == study.table()


def test_no_run_of_the_search_is_in_the_rows_of_the_registered_comparison(repo_root: Path) -> None:
    registered = repo_root / "reports" / "ravaflow_comparison" / "rows.jsonl"
    assert "ravaflow-volume" not in registered.read_text()
