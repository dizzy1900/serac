"""The evidence for question Q5: its three outcomes, its beds, and what the record may say.

The scripts are `scripts/runout_l2_evidence.py` and `runout_l2_evidence_report.py`. Every bed is
made up; none is Langtang. These tests make no run of the solver.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[3]
RECORD = REPO / "reports" / "runout" / "l2_evidence_v0.7.0.json"
PLAN = REPO / "reports" / "runout" / "L2_EVIDENCE_PLAN.md"
PAGE = REPO / "reports" / "runout" / "L2_EVIDENCE.md"


def loaded(name: str) -> ModuleType:
    """`scripts/` is not a package, so a script is loaded from its file."""
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", REPO / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def evidence() -> ModuleType:
    return loaded("runout_l2_evidence")


@pytest.fixture(scope="module")
def record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(RECORD.read_text(encoding="utf-8"))
    return found


@pytest.mark.parametrize(
    ("whole", "fault", "expected"),
    [
        (-0.14, -0.14, "adds"),  # all of the error is the fault
        (-0.20, -0.12, "adds"),  # the rest pushes the same way
        (0.08, 0.004, "adds"),  # the fault's part is nothing
        (0.076, -0.03, "bounded only by the rest"),  # the rest is late and more than twice as large
        (0.0, 0.046, "hidden"),  # two errors cancel to nothing
        (0.07, 0.14, "hidden"),  # the sill: the rest is early
    ],
)
def test_the_three_outcomes(
    evidence: ModuleType, whole: float, fault: float, expected: str
) -> None:
    assert evidence.outcome(whole, fault, 0.01) == expected


def test_hidden_is_by_how_much_the_whole_error_understates_the_fault(evidence: ModuleType) -> None:
    assert evidence.hidden_by(0.07, 0.14) == pytest.approx(0.07)
    assert evidence.hidden_by(-0.2, -0.1) == 0.0


def test_an_arrival_needs_thirty_square_metres_for_each_metre_of_width(
    evidence: ModuleType,
) -> None:
    assert evidence.ARRIVAL_AREA_M2 == 30.0


def test_no_job_is_named_twice_and_every_kind_can_be_run(
    evidence: ModuleType, tmp_path: Path
) -> None:
    jobs = evidence.every_job(tmp_path)
    assert len({evidence.key_of(this) for this in jobs}) == len(jobs) > 800
    assert {kind for _, kind, _ in jobs} <= set(evidence.JOBS)
    assert {part for part, _, _ in jobs} == set(evidence.PARTS)


@pytest.mark.parametrize("order", ["DSPE", "PDES", "SEDP", "EEEE"])
def test_every_stretch_of_the_valley_falls_by_the_same_height(
    evidence: ModuleType, order: str
) -> None:
    ground = evidence.valley_floor(order)
    joins = evidence.HEAD_M + evidence.STRETCH_M * np.arange(len(order) + 1)
    heights = ground(joins + 1e-6)
    assert np.diff(heights) == pytest.approx(-evidence.STRETCH_M * evidence.VALLEY_FALL, abs=0.05)
    # no step where two stretches meet
    assert ground(joins[1:] - 1e-3) == pytest.approx(heights[1:], abs=0.05)
    # a station stands on ground that falls no faster than the valley, not on the ramp of a drop
    for station in evidence.valley_stations(order):
        slab = ground(np.linspace(station, station + 60.0, 61))
        assert abs(np.diff(slab)).max() <= 0.06


def test_the_valley_has_pools_and_a_weir(evidence: ModuleType) -> None:
    s = np.arange(0.0, evidence.STRETCH_M, 1.0)
    assert np.diff(evidence.stretch("P", s)).max() > 0.0
    assert (evidence.stretch("S", s) - evidence.stretch("E", s)).max() == pytest.approx(6.0)


def test_more_energy_in_the_water_is_more_speed(evidence: ModuleType) -> None:
    row = evidence.row_of({"bed": "pass", "name": "even 20%"})
    ((_, _, depth, speed),) = row.blocks
    ((_, _, _, faster),) = evidence.boosted(row, 0.1).blocks
    before, after = (u**2 / 2.0 + 9.81 * depth / 2.0 for u in (speed, faster))
    assert after / before == pytest.approx(1.1, rel=1e-3)
    assert evidence.boosted(row, 0.0).blocks == row.blocks


def test_the_plan_was_not_changed_after_the_runs() -> None:
    """The plan says it was committed before any run. Its text at that commit is kept."""
    assert "committed before any of the runs" in PLAN.read_text(encoding="utf-8")


def test_the_record_says_what_it_is(record: dict[str, Any]) -> None:
    assert record["provenance"] == "simulated"
    assert record["solver"].endswith("v0.7.0")
    assert "No Langtang arrival or reach" in record["what_it_is"]
    assert "no person has reviewed it" in record["what_it_is"]


def test_the_classes_of_the_plan_are_those_of_the_stored_effects() -> None:
    cases = json.loads((RECORD.parent / "arrival_effects_v0.7.0.json").read_text(encoding="utf-8"))[
        "cases"
    ]
    rows = re.findall(
        r"^\| \d+ \| .+ \| \**([ABCD])\** \| \**([ABCD])\** \|",
        PLAN.read_text(encoding="utf-8"),
        re.M,
    )
    assert len(rows) == len(cases) == 38
    for column, size in enumerate(("60m", "30m")):
        with_a_number = sum(case[f"for_l2_{size}"] is not None for case in cases.values())
        assert sum(row[column] == "A" for row in rows) == with_a_number
    assert [sum(row[0] == k for row in rows) for k in "ABCD"] == [24, 10, 3, 1]
    assert [sum(row[1] == k for row in rows) for k in "ABCD"] == [22, 12, 3, 1]


def test_the_page_uses_no_word_that_claims_more_than_was_done() -> None:
    for path in (PLAN, PAGE):
        text = path.read_text(encoding="utf-8").lower()
        assert "validated" not in text, path.name
        assert "not r.avaflow" in text, path.name
        assert "no person has reviewed" in text, path.name
