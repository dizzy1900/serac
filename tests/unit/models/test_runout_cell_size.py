"""The programs of the cell size study, and the record and pages they led to."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "scripts"))

import runout_cell_options as options  # noqa: E402
import runout_cell_report as report  # noqa: E402
import runout_cell_size as size  # noqa: E402

from serac.models.runout.design_v2 import BLOCKS  # noqa: E402


def wavy(x: np.ndarray) -> np.ndarray:
    return np.asarray(50.0 - 0.02 * x + 3.0 * np.sin(x / 40.0))


# --- what 30 m data hold ------------------------------------------------------------------------


def test_cells_of_30_and_60_m_are_the_same_from_the_data_as_from_the_ground() -> None:
    """The samples are means over squares of 30 m, so cells that large lose nothing by them."""
    for dx in (30.0, 60.0):
        _, true = size.bed_cells(wavy, 1200.0, dx, "true")
        _, data = size.bed_cells(wavy, 1200.0, dx, "30 m")
        assert np.allclose(true, data, atol=1e-9)


def test_finer_cells_of_the_data_add_nothing_but_straight_lines() -> None:
    x, z = size.bed_cells(wavy, 1200.0, 7.5, "30 m")
    _, true = size.bed_cells(wavy, 1200.0, 7.5, "true")
    inside = x > 30.0
    assert np.abs(z - true)[inside].max() > 0.05
    bends = np.abs(np.diff(z[inside], 2)) > 1e-9
    assert bends.mean() < 0.52


# --- blocks, nested cells, tables ----------------------------------------------------------------


def test_nested_regions_that_are_all_fine_give_the_same_arrivals_as_one_grid() -> None:
    bed = "C PDES, 60 m"
    one = size.run_strip(bed, "solver", 15.0, "true", 0.0)["arrival_s"]
    nest = options.nested(bed, [(0.0, 7200.0)])
    assert np.allclose(nest["arrival_s"], one, rtol=5e-3)
    assert abs(nest["volume_error"]) < 1e-9


def test_a_seam_between_60_and_15_m_cells_loses_no_volume() -> None:
    bed = "C PDES, 60 m"
    nest = options.nested(bed, options.fine_where_faults_are(bed))
    assert abs(nest["volume_error"]) < 1e-9


def test_the_level_of_a_table_gives_back_its_volume() -> None:
    low = np.array([0.0, 0.5, 1.5, 4.0])
    for volume in (0.01, 0.3, 1.0, 5.0):
        level = options._level(volume, low)
        assert np.maximum(level - low, 0.0).mean() == pytest.approx(volume)


# --- adding up -----------------------------------------------------------------------------------


def test_the_limits_are_those_of_the_registered_gate() -> None:
    text = (_REPO / "reports/runout_v2/PREREGISTRATION.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| **G-grid**"))
    assert f"at most {report.MEDIAN_LIMIT:.2f}" in row
    assert f"at most {report.P90_LIMIT:.2f}" in row
    assert "at most 3 of 32" in row
    assert pytest.approx(3 / 32) == report.DISAGREE_LIMIT


def test_a_size_is_judged_by_all_three_limits() -> None:
    assert report.judged([(1.05, 1.0)] * 32)["within_the_limits"]
    assert not report.judged([(1.15, 1.0)] * 32)["within_the_limits"]
    assert not report.judged([(1.0, 1.0)] * 28 + [(1.5, 1.0)] * 4)["within_the_limits"]
    assert report.judged([(1.0, 1.0)] * 29 + [(None, 1.0)] * 3)["within_the_limits"]
    assert not report.judged([(1.0, 1.0)] * 28 + [(None, 1.0)] * 4)["within_the_limits"]


def test_every_registered_run_is_in_the_cost() -> None:
    blocks = report.runs_by_block("60")
    assert sum(n for _, n, _, _ in blocks) == 884
    assert sum(b.size for b in BLOCKS if not b.only_after_failure) == 884
    assert {c for *_, c in blocks} == {"60", "30"}
    assert [dear for name, _, dear, _ in blocks if "cfl" in name] == [pytest.approx(2.0)]


def test_pieces_are_joined_over_the_whole_six_hours() -> None:
    at = [0.0, 300.0, 1200.0, 3600.0, 7200.0, 14400.0, 20700.0]
    same = [{"moment_s": t, "rate": 0.5} for t in at]
    assert report.over_six_hours(same, "rate") == pytest.approx(10_800.0)


def test_a_coarse_twin_that_says_the_same_makes_few_fine_members_as_good_as_many() -> None:
    rng = np.random.default_rng(1)
    last = [float(v) if v < 900 else None for v in rng.uniform(100, 1200, 200)]
    grid = {i: [None, None, None, v] for i, v in enumerate(last)}
    found = report.same_money({"60": grid, "30": grid}, "60", "30", 7.0)
    assert found["fine and coarse"][0] < found["fine alone"][0]
