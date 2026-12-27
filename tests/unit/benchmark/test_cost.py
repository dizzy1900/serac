"""What the benchmark costs, and what a freeze refuses to go ahead without. All synthetic."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scripts import runout_benchmark_cost as script
from tests.unit.benchmark.conftest import NEW, PACKS, git
from typer.testing import CliRunner

from serac.benchmark import runner as runner_module
from serac.benchmark.cost import (
    CostError,
    cost_path,
    extrapolation_factor,
    planned_runs,
    project_design,
    step_ratio,
    summarise,
    whole_run_s,
)
from serac.benchmark.inference import Box, design_members
from serac.benchmark.protocol import TARGET_EVENT, load_protocol, unwritten_analyses
from serac.benchmark.runner import FreezeError, freeze, not_ready
from serac.cli_benchmark import app


@pytest.fixture(scope="module")
def protocol(repo_root: Path) -> dict[str, Any]:
    return load_protocol(repo_root)


def run(member: int, seconds: float, **changes: Any) -> dict[str, Any]:
    row = {
        "event": "a-valley",
        "ground": "confined",
        "refinement": 1,
        "member": member,
        "cells": 100,
        "finished": True,
        "steps": 1000,
        "processor_s": seconds,
        "whole_run_s": seconds,
        "projected_early_s": {},
    }
    return {**row, **changes}


# -- adding it up ----------------------------------------------------------------------------------


def test_the_members_counted_are_those_of_the_protocol(protocol: dict[str, Any]) -> None:
    plans = planned_runs(protocol)
    table = plans["section_13_table"]
    # the total that section 13 prints: 1,504 and 100
    assert sum(c for c, _ in table.values()) == 1504
    assert sum(f for _, f in table.values()) == 100
    scored = [spec["events"][0] for spec in protocol["sites"].values()]
    expected = plans["with_the_top_ups_expected"]
    assert sum(expected[event][0] for event in scored) == 2304  # D7: 384 for each site
    more = plans["with_the_new_analyses_at_most"]
    assert sum(more[event][0] - expected[event][0] for event in scored) == 2176  # D17
    assert more[TARGET_EVENT] == (256, 12)
    most = plans["every_permitted_top_up"]
    # first stage, likelihood with two batches, and two batches for each of nine forecasts
    assert most["chamoli-2021"][0] == 128 + 64 + 128 + 9 * 128
    assert most["kolka-karmadon-2002"][0] == most["chamoli-2021"][0] - 128  # alone in its class
    small = planned_runs(protocol, fallback=True)["section_13_table"]
    assert small["chamoli-2021"] == (96, 8) and small[TARGET_EVENT] == (64, 8)
    assert small["aru-co-2016-09"] == table["aru-co-2016-09"] == (32, 4)


def test_core_hours_are_set_against_the_budget(protocol: dict[str, Any]) -> None:
    def events(seconds: float) -> dict[str, Any]:
        cost = {"low": seconds / 2, "central": seconds, "high": seconds * 2}
        each = {"coarse_member_s": cost, "fine_member_s": {k: 8 * v for k, v in cost.items()}}
        return dict.fromkeys(planned_runs(protocol)["section_13_table"], each)

    found = project_design(protocol, events(180.0))
    one = found["registered_design"]["section_13_table"]
    assert one["core_hours"]["central"] == pytest.approx((1504 + 8 * 100) * 180 / 3600, abs=0.1)
    assert one["over_budget"] == {"low": False, "central": False, "high": True}
    assert found["fallback_design"]["section_13_table"]["core_hours"]["high"] < 230.4
    with pytest.raises(CostError, match=r"no cost was measured for .*langtang"):
        project_design(protocol, {k: v for k, v in events(1.0).items() if k != TARGET_EVENT})


def test_a_run_that_was_stopped_is_extrapolated_by_steps() -> None:
    stopped = run(
        0,
        90.0,
        refinement=2,
        finished=False,
        steps=2000,
        whole_run_s=400.0,
        recent_s_per_step=0.05,
    )
    # the same member took 1500 steps at full size, so 3000 here: another 1000 at 50 ms
    known = whole_run_s(stopped, run(0, 10.0, steps=1500), factor=1.2, ratio=2.0)
    assert known == {"low": 90.0, "central": pytest.approx(140.0), "high": pytest.approx(480.0)}
    # without that, it is taken to go on to its time limit
    other = run(0, 90.0, finished=False)
    assert whole_run_s(stopped, other, 1.2, 2.0)["central"] == 400.0
    assert whole_run_s(run(0, 7.0), None, 1.2, 2.0) == {"low": 7.0, "central": 7.0, "high": 7.0}


def test_the_mean_member_carries_its_uncertainty() -> None:
    rows = [run(k, 10.0 * (k + 1), projected_early_s={"0.5": 10.0 * k + 8.0}) for k in range(4)]
    rows += [run(k, 80.0 * (k + 1), refinement=2, steps=2200) for k in range(2)]
    rows += [run(k, 20.0 * (k + 1), ground="open") for k in range(2)]
    assert extrapolation_factor(rows) == pytest.approx(10.0 / 8.0)
    assert step_ratio(rows) == pytest.approx(2.2)
    found = summarise(rows)["a-valley"]
    # mean 25 s on the first ground, twice that on the other
    assert found["coarse_member_s"]["low"] == 25.0
    assert found["coarse_member_s"]["central"] == 37.5
    error = np.std([10, 20, 30, 40], ddof=1) / 2
    assert found["coarse_member_s"]["high"] == pytest.approx(2 * (25 + 2 * error), abs=0.1)
    assert found["fine_member_s"]["central"] == pytest.approx(8 * 37.5)
    with pytest.raises(CostError, match="no member finished at both cell sizes"):
        step_ratio([run(0, 1.0)])


# -- the timing script -----------------------------------------------------------------------------


@pytest.mark.parametrize("event", sorted(script.SHAPES_OF))
def test_a_made_up_valley_has_the_size_of_the_event_it_stands_for(
    repo_root: Path, event: str
) -> None:
    """The grid is the pack's. The course between the two ends is invented and stays inside."""
    shape = script.SHAPES_OF[event]
    line = script.centreline(shape)
    assert np.hypot(*np.diff(line, axis=0).T).sum() == pytest.approx(shape.length_m, rel=1e-3)
    if event == TARGET_EVENT:
        return
    inputs = script.inputs_of(repo_root, event)
    west, south, east, north = inputs.terrain.bounds
    assert shape.cell_m == inputs.terrain.cell_m
    assert shape.cols == round((east - west) / shape.cell_m)
    assert shape.rows == round((north - south) / shape.cell_m)
    assert shape.length_m == pytest.approx(1000 * inputs.flow_path.length_km, rel=0.01)


def test_the_timing_opens_no_ground_and_keeps_no_outcome(
    repo_root: Path, protocol: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("a file of an event's ground was opened")

    monkeypatch.setattr("serac.benchmark.simulate.read_grid", refuse)
    monkeypatch.setattr("serac.benchmark.simulate.read_path", refuse)
    inputs = script.inputs_of(repo_root, "piz-cengalo-bondo-2017")
    inputs = inputs.model_copy(update={"time_limit_s": 4.0})
    shape = script.Shape(80, 100, 60.0, (0.8, 0.2), (0.1, 0.8), 6500.0, 1500.0)
    members = design_members(Box.from_protocol(protocol), 2, 1)
    for form in script.SHAPES:
        for refinement in (1, 2):
            site = script.valley(inputs, shape, form, refinement)
            assert site.bed.shape == (80 * refinement, 100 * refinement)
            row = script.measure_one(site, members, 0, 60.0)
            assert row["finished"] and row["steps"] > 0
            assert set(row) == {
                "finished",
                "steps",
                "processor_s",
                "wet_cells_mean",
                "wet_cells_most",
                "projected_early_s",
                "whole_run_s",
                "whole_run_steps",
            }


def test_a_run_past_its_processor_time_is_stopped_and_extrapolated(
    repo_root: Path, protocol: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(script, "SAMPLE_STEPS", 2)
    inputs = script.inputs_of(repo_root, "piz-cengalo-bondo-2017")
    shape = script.Shape(80, 100, 60.0, (0.8, 0.2), (0.1, 0.8), 6500.0, 1500.0)
    site = script.valley(inputs, shape, "confined")
    row = script.measure_one(site, design_members(Box.from_protocol(protocol), 1, 1), 0, 1e-9)
    assert row["steps"] == 4  # two samples: one is not enough to see how fast it goes
    assert not row["finished"]
    assert row["whole_run_steps"] > row["steps"]
    assert row["whole_run_s"] > row["processor_s"] and row["recent_s_per_step"] > 0


def test_a_projection_keeps_the_recent_pace() -> None:
    # 10 steps and 1 s for every simulated second, then twice as dear
    samples = [(10 * k, 1.0 * k, 1.0 * k) for k in range(1, 9)]
    assert script.project_at(samples, 7, 20.0) == {
        "steps": pytest.approx(200.0),
        "processor_s": pytest.approx(20.0),
        "s_per_step": pytest.approx(0.1),
    }


# -- the freeze ------------------------------------------------------------------------------------


def freeze_it(root: Path) -> None:
    freeze(root, commit=git(root, "rev-parse", "HEAD"), packs_dir=PACKS)


def test_every_registered_analysis_is_written(protocol: dict[str, Any]) -> None:
    assert unwritten_analyses(protocol) == []
    longer = copy.deepcopy(protocol)
    longer["inference"]["sensitivity_to_something"] = "registered later"
    longer["acceptance"]["R9_more"] = {}
    longer["definitions"]["another"] = {"role": "secondary"}
    longer["volume_tiers"]["G"] = {}
    assert unwritten_analyses(longer) == [
        "acceptance.R9_more",
        "definitions.another",
        "inference.sensitivity_to_something",
        "volume_tiers.G",
    ]


def test_no_freeze_while_a_registered_analysis_is_not_written(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze_it(admitted)
    monkeypatch.setattr(runner_module, "unwritten_analyses", lambda _: ["acceptance.R9_more"])
    with pytest.raises(FreezeError, match=r"registers acceptance\.R9_more, which the harness"):
        freeze_it(admitted)


def test_no_freeze_without_a_cost_record_for_this_solver(admitted: Path) -> None:
    path = admitted / cost_path(NEW)
    good = json.loads(path.read_text())
    for change in ({"solver_version": "0.3.9"}, {"solver_code_sha256": "0" * 64}):
        path.write_text(json.dumps({**good, **change}))
        with pytest.raises(FreezeError, match="measured with other solver code"):
            freeze_it(admitted)
    path.write_text("{}")
    with pytest.raises(FreezeError, match="is not a cost record"):
        freeze_it(admitted)
    path.unlink()
    with pytest.raises(FreezeError, match=r"no cost record for solver v0\.4\.0"):
        freeze_it(admitted)
    path.write_text(json.dumps(good))
    freeze_it(admitted)


def test_no_freeze_with_an_incomplete_pack_unless_the_protocol_allows_it(admitted: Path) -> None:
    def change(event: str, **changes: Any) -> None:
        path = admitted / PACKS / event / "inputs.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    # no rule depends on the twin, and Langtang has no pack at all
    change("flat-creek-2013", blockers=["no outline"])
    stops, without = not_ready(admitted, PACKS)
    assert stops == []
    assert [line.split(":")[0] for line in without] == ["flat-creek-2013", TARGET_EVENT]
    assert "R8" in without[1]
    freeze_it(admitted)
    change("flat-creek-2015", blockers=["no outline"])
    with pytest.raises(FreezeError, match=r"flat-creek-2015: the pack is incomplete \(no outline"):
        freeze_it(admitted)
    change("flat-creek-2015", blockers=[])
    (admitted / PACKS / "blatten-2025/path.csv").unlink()
    (admitted / PACKS / "chamoli-2021/observations.json").unlink()
    stops, _ = not_ready(admitted, PACKS)
    assert any("chamoli-2021" in s and "there are no observations" in s for s in stops)


def test_status_says_what_would_stop_a_freeze_and_what_is_not_checked(repo_root: Path) -> None:
    result = CliRunner().invoke(app, ["status", "--root", str(repo_root)])
    assert result.exit_code == 0, result.output
    assert "freeze: refused" in result.output
    assert "a freeze would go ahead without langtang-lhende-2026" in result.output
    assert "freeze does not check that Aru-2, the shakedown, was run" in result.output
