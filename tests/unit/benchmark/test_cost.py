"""What the benchmark costs, and what a freeze refuses to go ahead without. All synthetic."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from tests.unit.benchmark.conftest import (
    NEW,
    PACKS,
    add_target,
    cost_events,
    edit,
    git,
    one_arrival_less,
    shut_gates,
    write_cost,
)
from typer.testing import CliRunner

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark import runner as runner_module
from serac.benchmark.cost import (
    SHARES,
    CostError,
    Guide,
    cost_path,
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
from serac.models.runout.params import SOLVER_VERSION


def _load_script() -> ModuleType:
    """By path: GitHub runs plain `pytest`, where `scripts` cannot be imported as a package."""
    path = Path(__file__).resolve().parents[3] / "scripts" / "runout_benchmark_cost.py"
    spec = importlib.util.spec_from_file_location("runout_benchmark_cost_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


script = _load_script()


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
        "to_the_end_s": seconds,
        "to_the_end_steps": changes.get("steps", 1000),
        "curve": EVEN,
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
    found = project_design(protocol, cost_events(protocol, 180.0))
    one = found["registered_design"]["section_13_table"]
    assert one["core_hours"]["central"] == pytest.approx((1504 + 8 * 100) * 180 / 3600, abs=0.1)
    assert one["over_budget"] == {"low": False, "central": False, "high": True}
    assert found["fallback_design"]["section_13_table"]["core_hours"]["high"] < 230.4
    without = {k: v for k, v in cost_events(protocol, 1.0).items() if k != TARGET_EVENT}
    with pytest.raises(CostError, match=r"no cost was measured for .*langtang"):
        project_design(protocol, without)


EVEN = [k / 20 for k in range(1, 21)]
"""A run whose steps all cost the same."""
EXACT = {share: {"low": 1.0, "mean": 1.0, "high": 1.0} for share in SHARES}


def test_a_run_that_was_stopped_is_extrapolated_by_steps() -> None:
    stopped = run(0, 90.0, finished=False, steps=500, to_the_end_s=900.0)
    # the guide expects 2000 steps, and that the first quarter of them take half of the time
    dear_start = [min(2 * x, 0.5 + 2 / 3 * (x - 0.25)) for x in EVEN]
    guide = Guide(2000.0, dear_start, finished=True)
    assert whole_run_s(stopped, guide, EXACT)["central"] == pytest.approx(180.0)
    errors = {**EXACT, 0.25: {"low": 0.4, "mean": 1.2, "high": 1.5}}
    ends = whole_run_s(stopped, guide, errors)
    # never less than what it had already used
    assert (ends["low"], ends["high"]) == (90.0, pytest.approx(270.0))
    # the rule is 20% too low in the mean, so the central value is raised by that, never lowered
    assert ends["central"] == pytest.approx(1.2 * 180.0)
    assert whole_run_s(stopped, guide, errors, correct=False)["central"] == pytest.approx(180.0)
    kind = {**EXACT, 0.25: {"low": 0.4, "mean": 0.8, "high": 1.0}}
    assert whole_run_s(stopped, guide, kind)["central"] == pytest.approx(180.0)
    # with no guide it is taken to go on to its time limit, and nothing is known of the low end
    alone = whole_run_s(stopped, None, errors)
    assert (alone["low"], alone["central"]) == (90.0, 900.0)
    assert set(whole_run_s(run(0, 7.0), guide, errors).values()) == {7.0}


def valley_runs() -> list[dict[str, Any]]:
    """Eight times the cost and twice the steps for every halving of the cell size."""
    rows = [run(k, 1.0 * (k + 1), refinement=0.5, steps=500) for k in range(8)]
    rows += [run(k, 8.0 * (k + 1)) for k in range(4)]
    rows += [run(k, 64.0 * (k + 1), refinement=2, steps=2000) for k in range(2)]
    rows += [run(k, 1.0 * (k + 1), refinement=0.5, steps=500, ground="open") for k in range(2)]
    return rows + [run(k, 16.0 * (k + 1), ground="open") for k in range(2)]


def test_the_mean_member_carries_its_uncertainty() -> None:
    rows = valley_runs()
    assert step_ratio(rows, 0.5) == step_ratio(rows, 1) == 2.0
    events, rule = summarise(rows)
    found = events["a-valley"]
    # 4.5 s at twice the cell size, 36 s at its own, and the other ground costs twice that
    assert found["member_s"]["central"] == pytest.approx(36.0 * 1.5)
    assert found["half_cell_member_s"]["central"] == pytest.approx(8 * 36.0 * 1.5)
    error = 8 * np.std(np.arange(8), ddof=1) / np.sqrt(8)
    assert found["member_s"]["high"] == pytest.approx(2 * (36.0 + 2 * error), abs=0.1)
    assert found["member_s"]["low"] == pytest.approx(36.0 - 2 * error, abs=0.1)
    tried = rule["actual_over_extrapolated_when_stopped_at"]["0.25"]
    assert (tried["low"], tried["high"], tried["highest"]) == (1.0, 1.0, 1.0)
    # one of the dear members is stopped early: the central value does not move
    rows[11] |= {"finished": False, "steps": 400, "processor_s": 12.8, "to_the_end_s": 500.0}
    again = summarise(rows)[0]["a-valley"]
    assert again["stopped"] == 1
    assert again["member_s"]["central"] == pytest.approx(36.0 * 1.5)
    with pytest.raises(CostError, match="no member finished at both cell sizes"):
        step_ratio([run(0, 1.0)], 1)


def test_the_rule_is_tried_on_runs_that_finished() -> None:
    """At full size the first half costs three times what the guide leads one to expect."""
    rows = valley_runs()
    slow_start = [min(1.5 * x, 0.5 + 0.5 * x) for x in EVEN]
    for row in rows:
        if row["refinement"] == 1:
            row["curve"] = slow_start
    tried = summarise(rows)[1]["actual_over_extrapolated_when_stopped_at"]
    # it had used 0.375 of its cost a quarter of the way, and the guide says 0.25
    lowest, highest = 0.25 / 0.375, 0.375 / 0.25  # the second at half size, guided by full
    assert tried["0.25"]["lowest"] == pytest.approx(lowest, abs=1e-3)
    assert tried["0.25"]["highest"] == pytest.approx(highest, abs=1e-3)
    ratios = [lowest] * 6 + [highest] * 2
    assert (tried["0.25"]["runs"], tried["0.25"]["runs_at_half_the_cell_size"]) == (8, 2)
    # weighted by cost: four runs at 80 s and two at 48 s in all, and two at half size of 192 s
    took = [8.0, 16.0, 24.0, 32.0, 16.0, 32.0, 64.0, 128.0]
    said = [seconds / ratio for seconds, ratio in zip(took, ratios, strict=True)]
    assert tried["0.25"]["of_the_sum"] == pytest.approx(sum(took) / sum(said), abs=1e-3)
    two = 2 * np.std(ratios, ddof=1) / np.sqrt(8)
    assert tried["0.25"]["low"] == pytest.approx(np.mean(ratios) - two, abs=1e-3)
    assert tried["0.25"]["high"] == pytest.approx(np.mean(ratios) + two, abs=1e-3)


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
        for refinement in script.REFINEMENTS:
            site = script.valley(inputs, shape, form, refinement)
            assert site.bed.shape == (80 * refinement, 100 * refinement)
            assert site.cell_m * refinement == shape.cell_m
            row = script.measure_one(site, members, 0, 60.0)
            assert row["finished"] and row["steps"] > 0
            assert set(row) == {
                "finished",
                "steps",
                "processor_s",
                "wet_cells_mean",
                "wet_cells_most",
                "to_the_end_s",
                "to_the_end_steps",
                "curve",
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
    assert row["to_the_end_steps"] > row["steps"]
    assert row["to_the_end_s"] > row["processor_s"]


def test_a_projection_keeps_the_recent_pace() -> None:
    # 10 steps and 1 s for every simulated second, then twice as dear
    samples = [(10 * k, 1.0 * k, 1.0 * k) for k in range(1, 9)]
    assert script.project_at(samples, 7, 20.0) == {
        "steps": pytest.approx(200.0),
        "processor_s": pytest.approx(20.0),
    }
    assert script.cost_curve(samples, 80, 8.0) == pytest.approx(EVEN)
    assert script.cost_curve(samples, 160, 16.0) == pytest.approx(EVEN)


def test_the_committed_record_follows_from_its_own_runs(
    repo_root: Path, protocol: dict[str, Any]
) -> None:
    """The runs it was made from lie in a scratch folder, so the record has to carry them."""
    record = json.loads((repo_root / cost_path(SOLVER_VERSION)).read_text())
    again = script.add_up(record["runs"], protocol)
    for part, found in again.items():
        assert record[part] == json.loads(json.dumps(found)), part
    stopped = [r for r in record["runs"] if not r["finished"]]
    assert stopped and all(len(r["curve"]) == 20 for r in record["runs"])
    # what a freeze goes by is never the kinder of the two
    ours, plain = (
        record[name]["registered_design"]["section_13_table"]["core_hours"]["central"]
        for name in ("projection", "projection_without_the_mean_error")
    )
    assert ours >= plain
    # and the correction leaves the ends of the range where they were
    for name, one in record["projection"]["registered_design"].items():
        other = record["projection_without_the_mean_error"]["registered_design"][name]
        for end in ("low", "high"):
            assert one["core_hours"][end] == other["core_hours"][end]


def test_a_record_can_be_added_up_again_without_its_folder(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(script, "SOLVER_VERSION", NEW)
    path = admitted / cost_path(NEW)
    code = runner_module.solver_code_sha256()
    rows = [
        {**row, "event": event, "yardstick_s": 0.1, "load_average": 1.0}
        for event in script.SHAPES_OF
        for row in valley_runs()
    ]
    monkeypatch.setattr(script, "MEMBERS", {"all": (len(valley_runs()), 0, 0)})
    path.write_text(json.dumps({"solver_code_sha256": code, "runs": rows}))
    script.report(admitted, None)
    written = json.loads(path.read_text())
    assert written["runs"] == rows and written["projection"]["budget_core_hours"] == 120.0
    freeze_it(admitted)
    path.write_text(json.dumps({"solver_code_sha256": "0" * 64, "runs": rows}))
    with pytest.raises(SystemExit, match="other solver code"):
        script.report(admitted, None)
    path.unlink()
    with pytest.raises(SystemExit, match="name a folder with --work"):
        script.report(admitted, None)


def test_the_record_says_how_busy_the_machine_was() -> None:
    busy = [{"yardstick_s": 0.09}, {"yardstick_s": 0.12}]
    words, small = script.conditions(busy)
    assert "was busy" in words and small["slowest"] == 0.12
    quiet = [{"yardstick_s": 0.06, "yardstick_after_s": 0.067}] * 2
    words, small = script.conditions(quiet)
    assert "D21" in words and "not idle" in words and "busy" not in words
    assert (small["fastest"], small["slowest"]) == (0.06, 0.067)
    with pytest.raises(SystemExit, match="some not"):
        script.conditions([*busy, *quiet])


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


def test_no_freeze_of_a_design_that_is_over_the_budget(admitted: Path) -> None:
    """Section 13 then registers a smaller one. Whether top-ups count it does not say."""
    write_cost(admitted, 190.0)  # 2,304 members' worth of runs: 121.6 core-hours
    with pytest.raises(FreezeError, match="the measured cost is over the budget"):
        freeze_it(admitted)
    write_cost(admitted, 130.0)  # 83.2 for the table, and 124.8 with the top-ups expected
    stops, without = not_ready(admitted, PACKS)
    assert stops == [] and "a decision on the top-ups" in without[0]
    freeze_it(admitted)


def test_the_totals_in_the_cost_record_are_not_taken_on_trust(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The freeze adds them up again from the cost of a member and the protocol's own budget."""
    path = admitted / cost_path(NEW)
    good = write_cost(admitted, 1.0)

    def refused(match: str) -> None:
        with pytest.raises(FreezeError, match=match):
            freeze_it(admitted)

    def write(**changes: Any) -> None:
        path.write_text(json.dumps({**good, **changes}))

    # dear members under totals, or a budget, that would let them through
    write(events=cost_events(load_protocol(admitted), 2000.0))
    refused("over the budget")
    write(projection={**good["projection"], "budget_core_hours": 1e9})
    refused("not those of the registered design")
    write(events={})
    refused("no cost was measured for")
    write(events={k: v for k, v in good["events"].items() if k != "blatten-2025"})
    refused("no cost was measured for blatten-2025")
    write(events={**good["events"], "blatten-2025": {"stopped": 3}})
    refused("is not a cost record")
    write()
    freeze_it(admitted)
    # the protocol is amended to the smaller design, and the record still describes the larger one
    smaller = copy.deepcopy(load_protocol(admitted))
    smaller["design"] |= smaller["design"]["fallback_if_over_budget"]
    monkeypatch.setattr(runner_module, "load_protocol", lambda _: smaller)
    refused("not those of the registered design")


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


def test_no_freeze_with_a_file_that_is_not_the_one_its_pack_names(admitted: Path) -> None:
    """Inputs and scoring files alike. They are hashed, and nothing in them is read."""
    pack = admitted / PACKS / "blatten-2025"
    good = {name: (pack / name).read_text() for name in ("inputs.json", "observations.json")}

    def refused(match: str) -> None:
        with pytest.raises(FreezeError, match=match):
            freeze_it(admitted)
        for name, text in good.items():
            (pack / name).write_text(text)

    for part in ("terrain", "path_terrain", "flow_path"):
        if part in json.loads(good["inputs.json"]):
            edit(pack / "inputs.json", lambda d, part=part: d[part].update(sha256="0" * 64))
            refused(r"blatten-2025: .*not the file the pack was built on")
    edit(pack / "inputs.json", lambda d: d["release"]["grid"].update(sha256="0" * 64))
    refused(r"not the file the pack was built on: .*release\.tif")

    where = (PACKS / "blatten-2025/scored.bin").as_posix()
    source = {"key": "s", "url": "https://example.org", "sha256": "0" * 64}
    named = {"path": where, "sha256": "1" * 64, "committed": False, "source": source}
    deposit = {**named, "error_m": 1.0, "error_share": 0.2}
    outline = {**named, "kind": "polygon", "epsg": 32632}
    for part, described in (("deposit", deposit), ("outline", outline)):
        (admitted / where).unlink(missing_ok=True)
        edit(pack / "observations.json", lambda d, p=part, v=described: d.update({p: v}))
        refused(r"not on this machine: .*scored\.bin")
        (admitted / where).write_bytes(b"not a raster, and nobody looks")
        edit(pack / "observations.json", lambda d, p=part, v=described: d.update({p: v}))
        refused(r"not the file the pack was built on: .*scored\.bin")
        right = {**described, "sha256": sha256_of_file(admitted / where)}
        edit(pack / "observations.json", lambda d, p=part, v=right: d.update({p: v}))
        freeze_it(admitted)
        (pack / "observations.json").write_text(good["observations.json"])


def test_a_pack_for_langtang_that_cannot_give_r8_does_not_pass_in_silence(
    admitted: Path, repo_root: Path
) -> None:
    """The evaluation finds each of these out after all six sites have run. Then it is too late."""
    add_target(admitted, repo_root)
    folder = admitted / PACKS / TARGET_EVENT
    record = admitted / "data/events" / f"{TARGET_EVENT}.json"
    gates = admitted / "reports/runout_benchmark/solver_gates.json"
    good = {path: path.read_text() for path in (folder / "inputs.json", record, gates)}
    assert not_ready(admitted, PACKS) == ([], [])
    freeze_it(admitted)

    def restore() -> None:
        for path, text in good.items():
            path.write_text(text)

    # a pack that is wrong can be mended, so it stops the freeze
    for change, says in (
        (
            lambda d: d["release"]["volume_m3"].update(low=1e8, high=2e8),
            "not the record's public range",
        ),
        (lambda d: d.update(time_limit_s=7200.0), "before the 21600 s of R8"),
        (
            lambda d: d.update(
                transects=[t for t in d["transects"] if t["id"] != "rasuwagadhi_gyirong"]
            ),
            "rasuwagadhi_gyirong",
        ),
    ):
        edit(folder / "inputs.json", change)
        with pytest.raises(FreezeError, match=rf"{TARGET_EVENT}: .*{says}"):
            freeze_it(admitted)
        restore()

    # what cannot be mended there and then is named, and the freeze goes ahead
    def without() -> str:
        stops, lines = not_ready(admitted, PACKS)
        assert stops == []
        freeze_it(admitted)
        restore()
        (line,) = (one for one in lines if one.startswith(TARGET_EVENT))
        assert "not evaluated" in line
        return line

    record.unlink()
    assert "is not in the event library" in without()
    edit(record, one_arrival_less)
    assert "the event record has 3 arrivals, not 4" in without()
    shut_gates(admitted, "G7")
    assert "gate G7: rasuwagadhi_gyirong" in without()


def test_a_freeze_names_the_sites_that_a_gate_makes_a_miss(admitted: Path) -> None:
    """R8 needs the population from all six sites, so it goes with them."""
    assert [line.split(":")[0] for line in not_ready(admitted, PACKS)[1]] == [TARGET_EVENT]
    shut_gates(admitted, "G5")
    stops, without = not_ready(admitted, PACKS)
    assert stops == []
    assert [line.split(":")[0] for line in without] == [
        "chamoli-2021",
        "kolka-karmadon-2002",
        TARGET_EVENT,
    ]
    assert "gate G5 is not met" in without[0] and "counts as a miss" in without[0]
    assert "CHA is stopped by gate G5, KOL is stopped by gate G5" in without[2]


def test_status_says_what_would_stop_a_freeze_and_what_is_not_checked(repo_root: Path) -> None:
    result = CliRunner().invoke(app, ["status", "--root", str(repo_root)])
    assert result.exit_code == 0, result.output
    assert "freeze: refused" in result.output
    assert "a freeze would go ahead without langtang-lhende-2026" in result.output
    assert "freeze does not check that Aru-2, the shakedown, was run" in result.output
