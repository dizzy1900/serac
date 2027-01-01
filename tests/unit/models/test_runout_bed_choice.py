"""Which river bed the ensemble runs on: built by name, and accepted by three acts or not at all.

The repositories here are made up and committed with git in a temporary folder. The solver never
runs: every test that gets past the gate meets a stand-in.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import re
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_made_up_beds import made_up_terrain
from tests.unit.models.runout_synthetic import before_launch
from tests.unit.models.test_runout_launch import _git, _write

from serac.cli import app
from serac.models.runout import bed_choice, launch
from serac.models.runout.bed_check import fingerprint
from serac.models.runout.bed_choice import (
    ACCEPTING,
    NAMED_BEDS,
    TODAY,
    BedNotAcceptedError,
    NamedBed,
    WrongBedError,
    acceptance_problems,
    accepting_sentence,
    build_bed,
    plan_problems,
    require_accepted_bed,
)
from serac.models.runout.design_v2 import DESIGN_V2_DIR
from serac.models.runout.preregistration import _split, text_problems

CANDIDATES = ("lower-of-two", "patch-breach")
ACTS = ("code", "plan", "owner")


def _script(repo_root: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def runs(repo_root: Path) -> ModuleType:
    return _script(repo_root, "runout_bed_runs")


def _decisions(name: str) -> dict[str, Any]:
    return {
        "decided_by": "A Person",
        "decided_on": "2027-01-02",
        "bed": {"sha256": NAMED_BEDS[name].sha256_60m, "may_carry_the_ensemble": True},
    }


def _commit(repo: Path) -> None:
    if not (repo / ".git").exists():
        _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "state", "--allow-empty")


def _plan(repo: Path) -> Path:
    return repo / DESIGN_V2_DIR / "PREREGISTRATION.md"


def _amend(repo: Path, runs: ModuleType, root: Path, name: str) -> None:
    """Add the committed draft to the plan of a made-up repository, as a person would."""
    draft = runs.draft_path(repo, name)
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(runs.draft_path(root, name).read_text(encoding="utf-8"), encoding="utf-8")
    plan = _plan(repo)
    text = plan.read_text(encoding="utf-8")
    added = runs.filled_amendment(repo, name, "2027-01-02")
    plan.write_text(runs.with_amendment(text, added), encoding="utf-8")


@pytest.fixture
def nobody_chose(tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The design as it was before any bed was accepted, whatever has been accepted here since."""
    monkeypatch.setattr(bed_choice, "IN_FORCE", TODAY)
    before_launch(repo_root, tmp_path)
    plan = _plan(tmp_path)
    before, entries, after = _split(plan.read_text(encoding="utf-8"))
    kept = itertools.takewhile(lambda entry: not ACCEPTING.search(entry), entries)
    plan.write_text(before + "".join(kept) + after, encoding="utf-8")
    return tmp_path


@pytest.fixture
def act(
    nobody_chose: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch, runs: ModuleType
) -> Any:
    """`act(name, {"code", "plan", "owner"})`: a repository in which those acts were done."""
    monkeypatch.setattr(bed_choice, "history_problems", lambda repo, directory, text: [])
    tmp_path = nobody_chose

    def do(name: str, acts: set[str]) -> Path:
        if "code" in acts:
            monkeypatch.setattr(bed_choice, "IN_FORCE", name)
        if "plan" in acts:
            _amend(tmp_path, runs, repo_root, name)
        if "owner" in acts:
            _write(tmp_path / DESIGN_V2_DIR / "owner_decisions.json", _decisions(name))
        _commit(tmp_path)
        return tmp_path

    return do


# -- three acts, or nothing ------------------------------------------------------------------------

SOME = [set(c) for n in range(3) for c in itertools.combinations(ACTS, n)]


@pytest.mark.parametrize("name", CANDIDATES)
@pytest.mark.parametrize("acts", SOME, ids=lambda acts: "+".join(sorted(acts)) or "none")
def test_a_bed_is_refused_while_one_act_is_missing(act: Any, name: str, acts: set[str]) -> None:
    repo = act(name, acts)
    assert acceptance_problems(repo, name)
    for asked in (name, None):
        with pytest.raises(BedNotAcceptedError):
            require_accepted_bed(repo, asked)
    with pytest.raises(BedNotAcceptedError):
        launch._store_at(repo, 60.0, False)


@pytest.mark.parametrize("name", CANDIDATES)
def test_with_all_three_acts_the_bed_is_accepted_and_no_other(act: Any, name: str) -> None:
    repo = act(name, set(ACTS))
    assert acceptance_problems(repo, name) == []
    require_accepted_bed(repo)
    for other in set(NAMED_BEDS) - {name}:
        with pytest.raises(BedNotAcceptedError, match="the bed in force"):
            require_accepted_bed(repo, other)


@pytest.mark.parametrize("name", CANDIDATES)
@pytest.mark.parametrize("which", ["PREREGISTRATION.md", "owner_decisions.json"])
def test_an_act_that_is_not_committed_does_not_count(act: Any, name: str, which: str) -> None:
    repo = act(name, set(ACTS))
    path = repo / DESIGN_V2_DIR / which
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert any("not committed" in p for p in acceptance_problems(repo, name))


@pytest.mark.parametrize(
    "change",
    [
        {"decided_by": " "},
        {"decided_by": 7},
        {"decided_on": None},
        {"decided_on": "not yet"},
        {"bed": {"sha256": "0" * 64, "may_carry_the_ensemble": True}},
        {"bed": {"sha256": NAMED_BEDS["lower-of-two"].sha256_60m}},
        {"bed": {"sha256": NAMED_BEDS["lower-of-two"].sha256_60m, "may_carry_the_ensemble": "yes"}},
        {"bed": {"sha256": NAMED_BEDS["patch-breach"].sha256_60m, "may_carry_the_ensemble": True}},
    ],
)
def test_an_incomplete_entry_of_the_owner_is_no_acceptance(act: Any, change: Any) -> None:
    repo = act("lower-of-two", {"code", "plan"})
    entry = {**_decisions("lower-of-two"), **change}
    _write(repo / DESIGN_V2_DIR / "owner_decisions.json", entry)
    _commit(repo)
    assert acceptance_problems(repo, "lower-of-two")


def test_the_owners_entry_alone_does_not_open_todays_bed(act: Any) -> None:
    """The plan and the code mean it already, so one act would have been enough."""
    repo = act(TODAY, {"owner"})
    with pytest.raises(BedNotAcceptedError, match="no amendment of the plan accepts a bed"):
        require_accepted_bed(repo)


@pytest.mark.parametrize("quoted", ["in the text", "first line"])
def test_a_bed_that_an_amendment_only_mentions_is_not_accepted(act: Any, quoted: str) -> None:
    repo = act("patch-breach", set(ACTS))
    plan = _plan(repo)
    text = plan.read_text(encoding="utf-8")
    real, other = accepting_sentence("patch-breach"), accepting_sentence("lower-of-two")
    if quoted == "in the text":
        text = text.replace(real, f"{real}\n\n```\n{other}\n```")
    else:
        text = text.replace(real, f"Turned down:\n\n{real}")
    plan.write_text(text, encoding="utf-8")
    _commit(repo)
    assert any("not clear which one" in p for p in acceptance_problems(repo, "patch-breach"))


def test_an_answer_that_is_there_twice_is_no_answer(act: Any) -> None:
    repo = act("patch-breach", set(ACTS))
    path = repo / DESIGN_V2_DIR / "owner_decisions.json"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("{", '{"bed": {"may_carry_the_ensemble": false}, ', 1))
    _commit(repo)
    assert any("twice" in p for p in acceptance_problems(repo, "patch-breach"))


def test_an_answer_behind_a_symbolic_link_is_no_answer(act: Any) -> None:
    """git would keep the place the link points to, and not the words that stand there."""
    repo = act("patch-breach", set(ACTS))
    path = repo / DESIGN_V2_DIR / "owner_decisions.json"
    elsewhere = repo / "elsewhere.json"
    path.rename(elsewhere)
    path.symlink_to(elsewhere)
    _commit(repo)
    assert any("symbolic link" in p for p in acceptance_problems(repo, "patch-breach"))


@pytest.mark.parametrize("name", CANDIDATES)
def test_other_hashes_in_the_plan_are_no_acceptance(
    act: Any, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """Whoever changes the hash in the code alone has changed the bed and not the plan."""
    repo = act(name, set(ACTS))
    other = replace(NAMED_BEDS[name], sha256_30m="0" * 64)
    monkeypatch.setitem(NAMED_BEDS, name, other)
    assert any("other hashes" in p for p in acceptance_problems(repo, name))


def test_todays_bed_is_in_force_and_refused_in_this_repository(repo_root: Path) -> None:
    """Until the owner answers. Whoever carries out the answer changes this test with it."""
    assert bed_choice.IN_FORCE == TODAY
    assert plan_problems(_plan(repo_root).read_text(encoding="utf-8")) == []
    if not (repo_root / DESIGN_V2_DIR / "owner_decisions.json").exists():
        for name in NAMED_BEDS:
            assert acceptance_problems(repo_root, name)


def test_no_option_and_no_environment_variable_chooses_or_accepts_a_bed(repo_root: Path) -> None:
    import typer

    for module in ("bed_choice", "launch", "member_run", "terrain", "bed"):
        text = (repo_root / f"src/serac/models/runout/{module}.py").read_text(encoding="utf-8")
        assert not re.search(r"os\.environ|getenv", text), module
    group: Any = typer.main.get_command(app)
    for command in ("launch-v2", "assemble-v2"):
        parameters = group.commands["runout"].commands[command].params
        names = {p.name for p in parameters}
        assert not {n for n in names if "bed" in n or "force" in n or "accept" in n}, names


# -- a name stands for one ground ------------------------------------------------------------------


def test_the_named_hashes_are_the_ones_l11_was_measured_on(repo_root: Path) -> None:
    text = (repo_root / "reports/runout_bed/l11.json").read_text(encoding="utf-8")
    for name, bed in NAMED_BEDS.items():
        assert bed.name == name
        for resolution_m in (60, 30):
            assert bed.sha256(resolution_m) in text, (name, resolution_m)
    assert NAMED_BEDS[bed_choice.IN_FORCE].sha256_60m == bed_choice.BED_SHA256
    with pytest.raises(ValueError, match="no recorded hash"):
        NAMED_BEDS[TODAY].sha256(90.0)


@pytest.mark.parametrize("name", CANDIDATES)
@pytest.mark.parametrize("resolution_m", [60.0, 30.0])
def test_other_ground_cannot_be_built_under_a_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, resolution_m: float
) -> None:
    ground = made_up_terrain(name, 60.0)
    monkeypatch.setattr(bed_choice, "_conditioned", lambda repo, name, resolution_m: ground)
    with pytest.raises(WrongBedError, match="nothing may run on it under this name"):
        build_bed(tmp_path / f"{resolution_m:g}", name, resolution_m)


def test_ground_with_the_recorded_hash_is_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ground = made_up_terrain("patch-breach", 60.0)
    known = NamedBed("patch-breach", fingerprint(ground), "0" * 64)
    monkeypatch.setitem(NAMED_BEDS, "patch-breach", known)
    monkeypatch.setattr(bed_choice, "_conditioned", lambda repo, name, resolution_m: ground)
    assert build_bed(tmp_path, "patch-breach", 60.0) is ground


def test_a_name_that_is_not_on_the_list_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no bed is named"):
        build_bed(tmp_path, "glo-breach", 60.0)
    assert acceptance_problems(tmp_path, "glo-breach")


# -- the drafts ------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", CANDIDATES)
def test_a_draft_becomes_an_amendment_that_the_plan_accepts(
    nobody_chose: Path,
    repo_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    runs: ModuleType,
    name: str,
) -> None:
    _amend(nobody_chose, runs, repo_root, name)
    text = _plan(nobody_chose).read_text(encoding="utf-8")
    assert text_problems(text) == []
    assert accepting_sentence(name) in text
    assert plan_problems(text), "the code still builds today's bed"
    monkeypatch.setattr(bed_choice, "IN_FORCE", name)
    assert plan_problems(text) == []


def test_a_draft_follows_a_plan_whose_launch_record_is_filled_in(
    nobody_chose: Path, repo_root: Path, runs: ModuleType
) -> None:
    plan = _plan(nobody_chose)
    row = "| Corridor elevation model sha256 | `{}` |"
    text = plan.read_text(encoding="utf-8")
    assert row.format("_" * 10) in text
    plan.write_text(text.replace(row.format("_" * 10), row.format("0" * 64)), encoding="utf-8")
    _amend(nobody_chose, runs, repo_root, "patch-breach")
    text = plan.read_text(encoding="utf-8")
    assert text_problems(text) == [] and row.format("0" * 64) in text


@pytest.mark.parametrize("name", CANDIDATES)
def test_a_draft_says_what_it_has_to(repo_root: Path, runs: ModuleType, name: str) -> None:
    text = runs.draft_path(repo_root, name).read_text(encoding="utf-8")
    assert text.startswith("# Draft, not part of the plan")
    for needed in ("What the bed fails", "What had been seen", "300 simulated seconds", "R11b"):
        assert needed in text
    assert text.count("PREVIOUS") == 1 and text.count("NUMBER (DATE)") == 1


# -- the script of the first runs ------------------------------------------------------------------


@pytest.mark.parametrize("name", list(NAMED_BEDS))
@pytest.mark.parametrize("what", ["stability", "timing"])
def test_the_first_runs_refuse_without_the_owner(
    tmp_path: Path,
    repo_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    runs: ModuleType,
    name: str,
    what: str,
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("got past the gate")

    monkeypatch.setattr(runs, "other_script", refuse)
    monkeypatch.setattr(runs, "build_bed", refuse)
    before_launch(repo_root, tmp_path)
    _commit(tmp_path)
    arguments = ["x", what, "--bed", name, "--repo", str(tmp_path), "--work", str(tmp_path / "w")]
    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises(SystemExit, match="refused"):
        runs.main()
    assert not (tmp_path / "w").exists()


def test_the_short_runs_of_the_bed_report_refuse_too(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import argparse

    report = _script(repo_root, "runout_bed_report")

    def refuse(*args: Any) -> None:
        raise AssertionError("got past the gate")

    monkeypatch.setattr(report, "load_terrain", refuse)
    for name in (*NAMED_BEDS, "glo-breach"):
        with pytest.raises(BedNotAcceptedError):
            report.stage_short(argparse.Namespace(repo=tmp_path, bed=name, work=tmp_path))


def test_the_older_reports_that_run_the_solver_refuse_too(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(repo_root / "scripts"))
    shared = _script(repo_root, "runout_connectivity_report")
    with pytest.raises(BedNotAcceptedError):
        shared.ground_to_run_on(tmp_path, None, 60.0, "links")
    for name in ("compiled_report", "stability_report", "step_cost_report", "grid_cost_report"):
        text = (repo_root / f"scripts/runout_{name}.py").read_text(encoding="utf-8")
        assert "VoellmySolver(" in text and "ground_to_run_on(args" in text
    for name in ("compiled_report", "stability_report", "step_cost_report", "solver_checks"):
        text = (repo_root / f"scripts/runout_{name}.py").read_text(encoding="utf-8")
        assert not re.search(r"(?<!\w)(corridor_)?terrain\(", text), name


def test_an_accepted_bed_gets_its_stability_run(
    act: Any, monkeypatch: pytest.MonkeyPatch, runs: ModuleType
) -> None:
    """On made-up ground, with a stand-in for the two runs."""
    repo = act("patch-breach", set(ACTS))
    ground = made_up_terrain("patch-breach", 60.0)
    run = {
        "all_finite": True,
        "flags": dict.fromkeys(runs.BAD_FLAGS, 0),
        "residual_over_initial": 1e-14,
        "peak_speed_m_s": 1.0,
    }

    class Report:
        def short_runs(self, t: Any) -> Any:
            assert t is ground
            return {"release": dict(run), "river_sheet": dict(run), "note": "x"}

    monkeypatch.setattr(runs, "other_script", lambda name: Report())
    monkeypatch.setattr(runs, "build_bed", lambda repo, name, resolution_m: ground)
    assert runs.stability(repo, "patch-breach", 60, repo / "w")
    text = (repo / "w" / "stability_patch-breach_60m.json").read_text(encoding="utf-8")
    assert "speed_m_s" not in text and json.loads(text)["problems"]["release"] == []
    for key, bad in (("all_finite", False), ("residual_over_initial", np.nan)):
        run[key], kept = bad, run[key]
        assert not runs.stability(repo, "patch-breach", 60, repo / "w")
        run[key] = kept
    run["flags"]["hit_step_limit"] = True
    assert not runs.stability(repo, "patch-breach", 60, repo / "w")


def test_the_estimate_counts_every_registered_run(runs: ModuleType) -> None:
    for name in NAMED_BEDS:
        for grid in (60, 30):
            found = runs.estimate(name, grid)
            low, central, high = found["core_hours"]
            assert found["runs"] == 884 and 0 < low < central < high
    assert (
        runs.estimate("patch-breach", 60)["core_hours"][0]
        == (runs.estimate(TODAY, 60)["core_hours"][0])
    )
