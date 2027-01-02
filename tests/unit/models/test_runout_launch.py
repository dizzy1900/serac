"""The v2 ensemble does not start until every pre-registered condition holds.

Each condition is tried on its own: a repository in which all of them hold, then one thing taken
away. Everything here that looks like a measurement or a decision is SYNTHETIC, written into a
temporary repository by the test.
"""

from __future__ import annotations

import dataclasses
import json
import math
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import IDS, before_launch, table
from typer.testing import CliRunner

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.cli_runout import app
from serac.models.runout import launch as launcher
from serac.models.runout.bed_check import (
    BedMeasurement,
    UnaccountedOpeningError,
    fingerprint,
)
from serac.models.runout.bed_choice import BED_SHA256
from serac.models.runout.design_v2 import DESIGN_V2_DIR, LIBRARY_SEED, block, design_hash
from serac.models.runout.launch import (
    CONDITIONS,
    LaunchRefusedError,
    check_conditions,
    launch,
    launch_evidence_template,
    projection,
    require_launch,
    statistics_source_sha256,
)
from serac.models.runout.library import RECORDING_SOURCES, solver_source_sha256
from serac.models.runout.member_run import (
    ChangedMemberError,
    MemberStore,
    StoredMember,
    record_digest,
)
from serac.models.runout.params import SOLVER_VERSION
from serac.models.runout.preregistration import (
    PREREGISTRATION_SHA256,
    RECORD_VALUES,
    _blanked,
    blanked_sha256,
    launch_record,
)
from serac.models.runout.solver import RunResult, VoellmySolver

VERSION = SOLVER_VERSION
RECORD = Path("data/events/langtang-lhende-2026.json")


def _git(repo: Path, *arguments: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    return subprocess.run(
        ["git", "-C", str(repo), *identity, *arguments], check=True, capture_output=True, text=True
    ).stdout.strip()


def _write(path: Path, document: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def _evidence() -> dict[str, Any]:
    return {
        "solver_version": VERSION,
        "solver_source_sha256": solver_source_sha256(),
        "solver_verification": {
            "creep_cells_in_six_hours": 0.0,
            "mass_error": 1e-14,
            "dry_bank_channel_speed_ratio": 0.97,
            "diagonal_channel_loss": 0.4,
        },
        "missed_criteria_effect_on_arrival": {},
        "kernel_against_solver": [
            {"index": i, "reach_difference_m": 0.0, "arrival_relative_difference": 0.001}
            for i in range(8)
        ],
        "pilot": [
            {"index": i, "core_s": 60.0, "size_bytes": 200_000, "release_entry_m": 400.0}
            for i in range(8)
        ],
    }


def _event() -> dict[str, Any]:
    volumes = [("a", 1.0e7, 1.0e8), ("b", 1.52e8, 1.52e8), ("park-2026-eartharxiv", 2e8, 4.9e8)]
    return {
        "field_notes": {
            "source_volume_m3": {
                "public_estimates": [
                    {"source_ref": ref, "low": low, "high": high} for ref, low, high in volumes
                ]
            }
        },
        "rock_fraction": {"low": 0.65, "high": 0.9},
    }


DECISIONS = {
    "decided_by": "A Person",
    "decided_on": "2027-01-01",
    "contract_change_accepted": True,
    "iou_and_mae_stay_promotion_criteria": True,
    "release_volume_m3": [1.0e7, 2.0e8],
    "bed": {"sha256": BED_SHA256, "may_carry_the_ensemble": True},
}


def _fill(text: str, values: dict[str, str]) -> str:
    out = []
    for line in text.splitlines(keepends=True):
        for key, value in values.items():
            if line.startswith(f"| {key}") and "`__________`" in line:
                line = line.replace("`__________`", f"`{value}`")
        out.append(line)
    return "".join(out)


GOOD_BED = BedMeasurement(
    fingerprint=BED_SHA256,
    fill_volume_m3=1.0e6,
    edge_fill_volume_m3=1.0e5,
    river_fill_max_m=4.0,
    river_cut_max_m=0.0,
)
"""SYNTHETIC. The bed in the tree is not like this."""


@pytest.fixture(autouse=True)
def no_real_ensemble(monkeypatch: pytest.MonkeyPatch) -> None:
    """A test that gets past the conditions fails here, and does not start the solver."""

    def refuse(*args: object) -> None:
        raise AssertionError("a test reached the store of the real ensemble")

    monkeypatch.setattr(launcher, "_store_at", refuse)


@pytest.fixture
def not_ready(tmp_path: Path, repo_root: Path) -> Path:
    """A repository with the committed design and nothing else done."""
    before_launch(repo_root, tmp_path)
    return tmp_path


@pytest.fixture
def ready(tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A synthetic repository in which every condition holds."""
    return _make_ready(repo_root, tmp_path, monkeypatch)


def _make_ready(source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Built from the design of `source` alone, whatever has been launched or decided there."""
    monkeypatch.setattr(launcher, "SOLVER_VERSION", VERSION)
    # its git history is not the real one; `test_runout_preregistration.py` tests that part
    monkeypatch.setattr(launcher, "history_problems", lambda repo, directory, text: [])
    monkeypatch.setattr(launcher, "_beds", lambda repo: [GOOD_BED, GOOD_BED])
    directory = before_launch(source, tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("x = 1\n", encoding="utf-8")
    for name in launcher.SOLVER_TESTS:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("UNMET: dict[str, str] = {}\n", encoding="utf-8")
    _write(tmp_path / RECORD, _event())
    _write(directory / "launch_evidence.json", _evidence())
    _write(directory / "owner_decisions.json", DECISIONS)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "code")
    path = directory / "PREREGISTRATION.md"
    path.write_text(
        _fill(
            path.read_text(encoding="utf-8"),
            {
                "`SOLVER_VERSION`": VERSION,
                "Solver source sha256": solver_source_sha256(),
                "Launch commit": _git(tmp_path, "rev-parse", "HEAD"),
                "Forecast statistics": statistics_source_sha256(),
                "sha256 of this file": PREREGISTRATION_SHA256,
                "Design hash, library": design_hash("library"),
                "Design hash, verification": design_hash("verification"),
                "Corridor elevation": BED_SHA256,
                "v0.4 verification": "none",
                "Timing pilot": "19.67 core-hours, 196000000 bytes",
                "Launch date": "2027-01-02",
            },
        ),
        encoding="utf-8",
    )
    _git(tmp_path, "commit", "-qam", "launch record")
    return tmp_path


def _unmet(repo: Path) -> set[str]:
    return {c.name for c in check_conditions(repo) if not c.holds}


# -- before anything has been done ---------------------------------------------------------------
#
# None of these may use the real repository. On the day its conditions hold, a refusal is all that
# stands between such a test and 640 members of the solver.


def test_the_ensemble_cannot_be_started_from_the_design_alone(not_ready: Path) -> None:
    unmet = _unmet(not_ready)
    assert {"record", "L1", "L2", "L3", "L4", "L5", "L6", "L8", "L9", "L11"} <= unmet
    for name, pilot in (("library", True), ("library", False), ("verification", False)):
        with pytest.raises(LaunchRefusedError, match="no member is run"):
            launch(not_ready, name, pilot=pilot)
    assert not (not_ready / "data").exists()


def test_the_command_refuses_and_says_which_conditions(not_ready: Path) -> None:
    refused = CliRunner().invoke(app, ["launch-v2", "--repo", str(not_ready)])
    assert refused.exit_code == 1
    assert "L1:" in refused.output and "L9:" in refused.output
    checked = CliRunner().invoke(app, ["launch-v2", "--check", "--repo", str(not_ready)])
    assert checked.exit_code == 1
    assert checked.output.count("\n") == len(CONDITIONS)


def test_past_the_conditions_a_test_is_stopped_before_the_solver(ready: Path) -> None:
    with pytest.raises(AssertionError, match="store of the real ensemble"):
        launch(ready, "library")
    with pytest.raises(AssertionError, match="store of the real ensemble"):
        launcher.assemble(ready)


def test_these_tests_mean_the_same_after_the_real_launch(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SYNTHETIC: a repository in which the record is filled in, decisions made, a library built."""
    directory = before_launch(repo_root, tmp_path / "launched")
    path = directory / "PREREGISTRATION.md"
    other = {"`SOLVER_VERSION`": "0.9.0", "Library outcome table": "1" * 64, "Launch date": "x"}
    path.write_text(_fill(path.read_text(encoding="utf-8"), other), encoding="utf-8")
    for name in ("owner_decisions.json", "launch_evidence.json", "library.json"):
        _write(directory / name, {"decided_by": "somebody else"})
    repo = _make_ready(tmp_path / "launched", tmp_path / "copy", monkeypatch)
    assert not _unmet(repo), check_conditions(repo)
    assert not (repo / DESIGN_V2_DIR / "library.json").exists()


def test_committed_decisions_and_evidence_have_their_form(repo_root: Path) -> None:
    """Only a person decides and only a measurement fills the evidence. Neither file need exist."""
    directory = repo_root / DESIGN_V2_DIR
    if (directory / "owner_decisions.json").exists():
        decisions = json.loads((directory / "owner_decisions.json").read_text(encoding="utf-8"))
        assert set(decisions) == set(DECISIONS) and str(decisions["decided_by"]).strip()
    if (directory / "launch_evidence.json").exists():
        evidence = json.loads((directory / "launch_evidence.json").read_text(encoding="utf-8"))
        assert set(evidence) == set(launch_evidence_template())


# -- one condition at a time ---------------------------------------------------------------------


def test_with_every_condition_met_nothing_is_refused(ready: Path) -> None:
    assert not _unmet(ready), check_conditions(ready)
    require_launch(ready, "library")


def _edit(repo: Path, name: str, change: Callable[[dict[str, Any]], None]) -> None:
    path = repo / (RECORD if name == "event" else DESIGN_V2_DIR / name)
    document = json.loads(path.read_text(encoding="utf-8"))
    change(document)
    _write(path, document)


def _evidence_with(condition: str, *path: Any, value: Any) -> Any:
    def change(document: dict[str, Any]) -> None:
        node: Any = document
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value

    return pytest.param("launch_evidence.json", change, condition, id=f"{condition} {path}")


def _decision_with(key: str, value: Any) -> Any:
    def change(document: dict[str, Any]) -> None:
        document[key] = value

    return pytest.param("owner_decisions.json", change, "L9", id=f"L9 {key}")


def _add_estimate(document: dict[str, Any]) -> None:
    document["field_notes"]["source_volume_m3"]["public_estimates"].append(
        {"source_ref": "new", "low": 1.0e8, "high": 2.5e8}
    )


def _drop_estimates(document: dict[str, Any]) -> None:
    document["field_notes"] = {}


def _more_ice(document: dict[str, Any]) -> None:
    document["rock_fraction"]["low"] = 0.5


@pytest.mark.parametrize(
    ("file", "change", "condition"),
    [
        _evidence_with("L2", "solver_verification", "creep_cells_in_six_hours", value=3.0),
        _evidence_with("L2", "solver_verification", "mass_error", value=1e-6),
        _evidence_with("L2", "solver_verification", "dry_bank_channel_speed_ratio", value=0.9),
        _evidence_with("L2", "solver_verification", "diagonal_channel_loss", value=None),
        _evidence_with("L2", "solver_verification", "mass_error", value=True),
        _evidence_with("L3", "pilot", 3, "release_entry_m", value=None),
        _evidence_with("L4", "kernel_against_solver", 0, "reach_difference_m", value=61.0),
        _evidence_with(
            "L4", "kernel_against_solver", 7, "arrival_relative_difference", value=-0.011
        ),
        _evidence_with("L5", "pilot", 0, "core_s", value=None),
        _evidence_with("L5", "pilot", 0, "core_s", value=2000.0),
        _evidence_with("L5", "pilot", 0, "size_bytes", value=10_000_000),
        _decision_with("decided_by", " "),
        _decision_with("contract_change_accepted", None),
        _decision_with("iou_and_mae_stay_promotion_criteria", "yes"),
        _decision_with("release_volume_m3", [1.0e7, 1.6e8]),
        _decision_with("bed", None),
        _decision_with("bed", {"sha256": BED_SHA256, "may_carry_the_ensemble": False}),
        _decision_with("bed", {"sha256": BED_SHA256, "may_carry_the_ensemble": "yes"}),
        _decision_with("bed", {"sha256": "0" * 64, "may_carry_the_ensemble": True}),
        pytest.param("event", _add_estimate, "L6", id="L6 an estimate outside the range"),
        pytest.param("event", _drop_estimates, "L6", id="L6 no estimates"),
        pytest.param("event", _more_ice, "L6", id="L6 ice"),
    ],
)
def test_one_missing_thing_stops_the_launch(
    ready: Path, file: str, change: Callable[[dict[str, Any]], None], condition: str
) -> None:
    _edit(ready, file, change)
    assert _unmet(ready) == {condition}
    with pytest.raises(LaunchRefusedError, match=rf"1 of 12.*\n  {condition}: "):
        launch(ready, "library")


def test_a_missed_criterion_may_be_launched_with_its_measured_effect(ready: Path) -> None:
    def miss(document: dict[str, Any]) -> None:
        document["solver_verification"]["dry_bank_channel_speed_ratio"] = 0.9
        document["missed_criteria_effect_on_arrival"]["dry_bank_channel_speed_ratio"] = 0.07

    _edit(ready, "launch_evidence.json", miss)
    assert _unmet(ready) == {"L2"}  # the launch record still says that none was missed
    _rewrite(ready, "`none`", "`dry_bank_channel_speed_ratio=0.07`")
    assert not _unmet(ready)
    _rewrite(ready, "ratio=0.07`", "ratio=0.01`")
    assert _unmet(ready) == {"L2"}


def test_every_case_the_solver_misses_needs_its_effect_on_arrival(ready: Path) -> None:
    case = "test_flow_down_a_flight[4 m every 240 m-60.0]"
    path = ready / launcher.SOLVER_TESTS[0]
    path.write_text(f'UNMET: dict[str, str] = {{"{case}": "539 s for 665 s"}}\n', "utf-8")
    assert _unmet(ready) == {"L2"}  # not committed, so it is no record
    _git(ready, "commit", "-qam", "a miss")
    assert f"1 have none and stay refused (first {case})" in _found(ready, "L2")
    _effects(ready, {case: -0.19})
    assert "of 1 verification cases missed, 1 have a measured effect" in _found(ready, "L2")
    _edit(
        ready,
        "launch_evidence.json",
        lambda d: d["missed_criteria_effect_on_arrival"].update({case: -0.19}),
    )
    assert _unmet(ready) == {"L2"}  # the launch record does not name it
    _rewrite(ready, "`none`", f"`{case}=-0.19`")
    assert not _unmet(ready)


def _found(repo: Path, condition: str) -> str:
    [found] = [c.found for c in check_conditions(repo) if c.name == condition]
    return found


def _effects(repo: Path, known: dict[str, float | None], **changes: Any) -> None:
    """SYNTHETIC: the report on what each missed case does to an arrival."""
    cases = {name: {"for_l2_60m": value, "for_l2_30m": 0.5} for name, value in known.items()}
    document = {"solver_source_sha256": solver_source_sha256(), "cases": cases, **changes}
    _write(repo / launcher.ARRIVAL_EFFECTS, document)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "effects")


def test_a_case_without_a_measured_effect_stays_refused_whatever_the_evidence_says(
    ready: Path,
) -> None:
    """No arrival carries its fault, says the report. A number written elsewhere is no answer."""
    names = {"test_a": -0.19, "test_b": 0.05}
    misses = dict.fromkeys(names, "SYNTHETIC")
    (ready / launcher.SOLVER_TESTS[0]).write_text(f"UNMET = {misses!r}\n", encoding="utf-8")
    _effects(ready, names)
    _edit(
        ready,
        "launch_evidence.json",
        lambda d: d["missed_criteria_effect_on_arrival"].update(names),
    )
    _rewrite(ready, "`none`", "`test_a=-0.19, test_b=0.05`")
    assert not _unmet(ready)

    _effects(ready, {**names, "test_b": None})
    assert _unmet(ready) == {"L2"}
    said = _found(ready, "L2")
    assert "of 2 verification cases missed, 1 have a measured effect on arrival at 60 m" in said
    assert "1 have none and stay refused (first test_b); 1 are in the launch evidence" in said

    _effects(ready, {**names, "test_b": 0.06})  # another number than the evidence gives
    assert _unmet(ready) == {"L2"}
    _effects(ready, names, solver_source_sha256="0" * 64)  # of another solver
    assert _unmet(ready) == {"L2"}
    _effects(ready, names)
    assert not _unmet(ready)
    (ready / launcher.ARRIVAL_EFFECTS).unlink()
    assert _unmet(ready) == {"L2"}


def test_the_effects_in_this_tree_are_those_of_its_solver(repo_root: Path) -> None:
    """Every missed case is in the report. Which of them have a number is for the report to say."""
    misses = launcher.verification_misses(repo_root)
    report = json.loads((repo_root / launcher.ARRIVAL_EFFECTS).read_text(encoding="utf-8"))
    assert misses is not None and set(misses) == set(report["cases"])
    found = launcher._arrival_effects(repo_root, 60.0)
    assert found.usable and 0 < len(found.known) < len(misses)


@pytest.mark.parametrize("text", ["", "UNMET = misses()\n", "UNMET = 3\n", "UNMET = {\n"])
def test_a_list_of_misses_that_cannot_be_read_stops_the_launch(ready: Path, text: str) -> None:
    (ready / launcher.SOLVER_TESTS[1]).write_text(text, encoding="utf-8")
    _git(ready, "commit", "-qam", "unreadable")
    assert _unmet(ready) == {"L2"}


def test_the_launcher_reads_the_misses_of_the_solver_in_this_tree(repo_root: Path) -> None:
    from tests.unit.models import (
        test_runout_solver_acceptance,
        test_runout_solver_channels,
        test_runout_solver_pools,
    )

    misses = launcher.verification_misses(repo_root)
    assert misses == [
        *test_runout_solver_acceptance.UNMET,
        *test_runout_solver_channels.UNMET,
        *test_runout_solver_pools.UNMET,
    ]
    written = ", ".join(f"{name}=-0.1" for name in misses)
    assert re.fullmatch(RECORD_VALUES["v0.4 verification criteria missed"], written)
    assert launcher._missed_criteria(written) == dict.fromkeys(misses, -0.1)


def test_no_file_with_missed_cases_of_the_solver_is_left_out(repo_root: Path) -> None:
    """The pools had a list of their own for a day, which no condition read (gap 212)."""
    folder = repo_root / "tests" / "unit" / "models"
    files = folder.glob("test_runout_solver*.py")
    holding = {p for p in files if re.search(r"^UNMET\b", p.read_text("utf-8"), re.MULTILINE)}
    assert {repo_root / name for name in launcher.SOLVER_TESTS} == holding


def _rewrite(repo: Path, old: str, new: str) -> None:
    path = repo / DESIGN_V2_DIR / "PREREGISTRATION.md"
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1
    path.write_text(text.replace(old, new), encoding="utf-8")
    _git(repo, "commit", "-qam", "launch record")


@pytest.mark.parametrize(
    ("old", "new", "condition"),
    [
        ("`none`", "`none; explained elsewhere`", "L2"),
        ("`none`", "`mass_error=small`", "L2"),
        ("19.67 core-hours", "1.9.67 core-hours", "L5"),
        ("19.67 core-hours, 196000000 bytes", "about 20", "L5"),
    ],
)
def test_a_malformed_launch_record_is_a_refusal_and_not_a_traceback(
    ready: Path, old: str, new: str, condition: str
) -> None:
    _rewrite(ready, old, new)
    assert _unmet(ready) == {"record", condition}


def test_malformed_evidence_is_a_refusal_and_not_a_traceback(ready: Path) -> None:
    for key in ("solver_verification", "pilot", "kernel_against_solver"):
        _edit(ready, "launch_evidence.json", lambda d, k=key: d.update({k: 7}))
    _edit(ready, "event", _null_estimate)
    assert _unmet(ready) == {"L2", "L3", "L4", "L5", "L6"}


def _null_estimate(document: dict[str, Any]) -> None:
    document["field_notes"]["source_volume_m3"]["public_estimates"].append(
        {"source_ref": "new", "low": None, "high": 2.0e7}
    )


@pytest.mark.parametrize(
    ("name", "conditions"),
    [
        ("launch_evidence.json", {"L2", "L3", "L4", "L5"}),
        ("owner_decisions.json", {"L9"}),
        ("event", {"L6"}),
    ],
)
def test_a_file_with_a_syntax_error_is_not_called_missing(
    ready: Path, name: str, conditions: set[str]
) -> None:
    path = ready / (RECORD if name == "event" else DESIGN_V2_DIR / name)
    path.write_text(path.read_text(encoding="utf-8")[:-1] + ",}", encoding="utf-8")
    unmet = [c for c in check_conditions(ready) if not c.holds]
    assert {c.name for c in unmet} == conditions
    assert all(f"{path.name} is there and cannot be read" in c.found for c in unmet)
    path.unlink()
    assert not any("cannot be read" in c.found for c in check_conditions(ready))


def test_a_library_that_cannot_be_read_refuses_the_verification_block(ready: Path) -> None:
    for text in ("{", "{}"):
        (ready / DESIGN_V2_DIR / "library.json").write_text(text, encoding="utf-8")
        with pytest.raises(LaunchRefusedError, match="the library cannot be read"):
            require_launch(ready, "verification")


def test_no_measured_effect_excuses_a_layer_that_creeps(ready: Path) -> None:
    def creep(document: dict[str, Any]) -> None:
        document["solver_verification"]["creep_cells_in_six_hours"] = 2.0
        document["missed_criteria_effect_on_arrival"]["creep_cells_in_six_hours"] = 0.001

    _edit(ready, "launch_evidence.json", creep)
    _rewrite(ready, "`none`", "`creep_cells_in_six_hours=0.001`")
    assert _unmet(ready) == {"L2"}


def test_the_recorded_projection_must_be_the_pilots(ready: Path) -> None:
    _rewrite(ready, "19.67 core-hours", "12.0 core-hours")
    assert _unmet(ready) == {"L5"}


@pytest.mark.parametrize(
    "beds",
    [
        [dataclasses.replace(GOOD_BED, edge_fill_volume_m3=8.5e7), GOOD_BED],
        [dataclasses.replace(GOOD_BED, river_fill_max_m=10.1), GOOD_BED],
        [GOOD_BED, dataclasses.replace(GOOD_BED, edge_fill_volume_m3=7.6e7)],
        [dataclasses.replace(GOOD_BED, fingerprint="0" * 64), GOOD_BED],
        [GOOD_BED, dataclasses.replace(GOOD_BED, problems=("SYNTHETIC",))],
    ],
    ids=["fill at the edge", "fill in the river", "the 30 m bed", "another bed", "a side outlet"],
)
def test_the_wrong_bed_stops_it(
    ready: Path, monkeypatch: pytest.MonkeyPatch, beds: list[BedMeasurement]
) -> None:
    monkeypatch.setattr(launcher, "_beds", lambda repo: beds)
    assert _unmet(ready) == {"L11"}
    with pytest.raises(LaunchRefusedError, match="L11"):
        require_launch(ready, "library", pilot=True)


def test_a_bed_that_does_not_declare_its_openings_is_refused_without_a_number(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bed = dataclasses.replace(GOOD_BED, problems=("SYNTHETIC one", "SYNTHETIC two"))
    monkeypatch.setattr(launcher, "_beds", lambda repo: [bed, GOOD_BED])
    said = _found(ready, "L11")
    assert said.startswith("60 m: refused and not measured: SYNTHETIC one; SYNTHETIC two; 30 m: ")
    assert said.count("m3 of fill in basins") == 1


def test_a_bed_that_declares_its_openings_may_meet_the_condition(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bed = dataclasses.replace(GOOD_BED, side_outlet_cells=31, added_cells=900, links_shut=2)
    monkeypatch.setattr(launcher, "_beds", lambda repo: [bed, bed])
    assert not _unmet(ready)
    said = "31 side outlets that shut 2 corner links, 900 cells of added ground"
    assert _found(ready, "L11").count(said) == 2


def test_the_beds_are_judged_with_the_map_and_the_second_bed_with_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.unit.models.test_runout_bed_check import with_side_valley
    from tests.unit.models.test_runout_pipeline import _ramp_terrain

    ramp = _ramp_terrain(tmp_path)
    ground = with_side_valley(
        dataclasses.replace(ramp, offset_m=np.full(ramp.shape, 500.0, dtype=np.float32))
    )
    silent = dataclasses.replace(ground, extension_mask=None, side_outlet_mask=None)
    centre = ground.offset_m.copy()
    centre[20] = 0.0
    beds = {60.0: dataclasses.replace(ground, offset_m=centre)}
    beds[30.0] = dataclasses.replace(silent, offset_m=centre)
    monkeypatch.setattr(launcher, "tree_bed", lambda repo, resolution: beds[resolution])
    monkeypatch.setattr(launcher, "mapped_corridor", lambda repo, bed: ramp.domain_mask)
    monkeypatch.setattr(launcher, "map_problems", lambda repo, bed: [])
    coarse, fine = launcher._beds(tmp_path)
    assert coarse.problems == () and coarse.side_outlet_cells == 5
    assert "outside the mapped corridor" in fine.problems[0]
    monkeypatch.setattr(launcher, "alternative", lambda bed: beds[30.0])
    monkeypatch.setattr(launcher, "opening_problems", lambda bed: ["SYNTHETIC"])
    assert launcher._beds(tmp_path)[0].problems == ("the second bed: SYNTHETIC",)
    monkeypatch.setattr(launcher, "map_problems", lambda repo, bed: ["SYNTHETIC map"])
    coarse, fine = launcher._beds(tmp_path)
    assert coarse.problems[0] == fine.problems[0] == "SYNTHETIC map" and not coarse.acceptable


def test_a_bed_that_was_cut_says_how_deep(ready: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said = "the river was cut by up to 52.0 m, where fill above the cut is not counted"
    assert said not in _found(ready, "L11")
    bed = dataclasses.replace(GOOD_BED, river_cut_max_m=52.0)
    monkeypatch.setattr(launcher, "_beds", lambda repo: [GOOD_BED, bed])
    assert not _unmet(ready) and _found(ready, "L11").count(said) == 1


def test_a_bed_that_cannot_be_measured_stops_it(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(repo: Path) -> None:
        raise FileNotFoundError("no elevation model")

    monkeypatch.setattr(launcher, "_beds", missing)
    assert _unmet(ready) == {"L11"}


def test_a_launch_record_naming_another_bed_stops_it(ready: Path) -> None:
    row = "| Corridor elevation model sha256 | `{}` |"
    _rewrite(ready, row.format(BED_SHA256), row.format("0" * 64))
    assert _unmet(ready) == {"L11"}


def test_evidence_of_another_solver_counts_for_nothing(ready: Path) -> None:
    _edit(ready, "launch_evidence.json", lambda d: d.update(solver_source_sha256="0" * 64))
    assert _unmet(ready) == {"L2", "L3", "L4", "L5"}


def test_the_present_solver_is_not_good_enough(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launcher, "SOLVER_VERSION", "0.3.0")
    assert "L1" in _unmet(ready)


def test_code_changed_since_the_launch_commit_stops_it(ready: Path) -> None:
    (ready / "src" / "code.py").write_text("x = 2\n", encoding="utf-8")
    assert _unmet(ready) == {"L8"}


@pytest.mark.parametrize("name", ["src/late.py", "src/serac/_kernel.c", "src/notes for me.txt"])
def test_a_file_nobody_committed_stops_it(ready: Path, name: str) -> None:
    """`git diff` says nothing about it, and Python would import it."""
    (ready / name).parent.mkdir(parents=True, exist_ok=True)
    (ready / name).write_text("x = 1\n", encoding="utf-8")
    assert _unmet(ready) == {"L8"}
    found = next(c.found for c in check_conditions(ready) if c.name == "L8")
    assert found.endswith(f"files under src that git does not hold: {name}")
    _git(ready, "add", "-A")
    assert _unmet(ready) == {"L8"}  # added, and still not what the launch commit holds
    _git(ready, "commit", "-qm", "late")
    assert _unmet(ready) == {"L8"}


def test_an_ignored_file_stops_it_only_if_python_would_import_it(ready: Path) -> None:
    (ready / ".git/info/exclude").write_text(
        "*.so\n__pycache__/\n.DS_Store\nold.py\n*.pyc\n", encoding="utf-8"
    )
    (ready / "src/__pycache__").mkdir()
    for name in ("__pycache__/code.cpython-312.pyc", ".DS_Store"):
        (ready / "src" / name).write_bytes(b"\0")
    (ready / "elsewhere.py").write_text("x = 1\n", encoding="utf-8")
    assert not _unmet(ready), check_conditions(ready)
    for name in ("_kernel.so", "old.py", "gone.pyc"):
        (ready / "src" / name).write_bytes(b"\0")
        assert _unmet(ready) == {"L8"}, name
        (ready / "src" / name).unlink()
    assert not _unmet(ready)


def test_statistics_that_are_not_the_recorded_ones_stop_it(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launcher, "statistics_source_sha256", lambda: "f" * 64)
    assert _unmet(ready) == {"L8"}


def test_a_full_disk_stops_it(ready: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    usage = shutil.disk_usage(ready)._replace(free=10**9)
    monkeypatch.setattr(launcher.shutil, "disk_usage", lambda path: usage)
    assert _unmet(ready) == {"L10"}


def test_an_edited_preregistration_stops_it(ready: Path) -> None:
    path = ready / DESIGN_V2_DIR / "PREREGISTRATION.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nOne more thing.\n", encoding="utf-8")
    _git(ready, "commit", "-qam", "edit")
    assert _unmet(ready) == {"record"}


def test_a_history_that_cannot_be_checked_stops_it(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for found in (None, ["an amendment was changed"]):
        monkeypatch.setattr(launcher, "history_problems", lambda *_, answer=found: answer)
        assert _unmet(ready) == {"record"}


def test_without_git_nothing_is_launched(ready: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(ready / "nothing-here"))
    assert _unmet(ready) == {"record", "L2", "L8"}


def test_the_pilot_needs_everything_but_its_own_result(ready: Path) -> None:
    _edit(ready, "launch_evidence.json", lambda d: d.update(pilot=[]))
    assert _unmet(ready) == {"L3", "L5"}
    require_launch(ready, "library", pilot=True)
    with pytest.raises(LaunchRefusedError, match="the pilot is members of"):
        require_launch(ready, "verification", pilot=True)
    _edit(ready, "launch_evidence.json", lambda d: d.update(kernel_against_solver=[]))
    with pytest.raises(LaunchRefusedError, match="L4"):
        require_launch(ready, "library", pilot=True)


def test_the_verification_block_waits_for_a_committed_library(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(LaunchRefusedError, match="library committed"):
        launch(ready, "verification")
    directory = ready / DESIGN_V2_DIR
    (directory / "library.parquet").write_bytes(b"SYNTHETIC")
    sha = sha256_of_file(directory / "library.parquet")
    from tests.unit.models.runout_synthetic import library

    manifest = library(40).manifest.model_dump(mode="json")
    manifest["blocks"] = {"library": {"file": "library.parquet", "sha256": sha, "rows": 40}}
    _write(directory / "library.json", manifest)
    path = directory / "PREREGISTRATION.md"
    path.write_text(
        _fill(path.read_text(encoding="utf-8"), {"Library outcome table": sha}), encoding="utf-8"
    )
    with pytest.raises(LaunchRefusedError, match="committed: False"):
        launch(ready, "verification")
    _git(ready, "add", "-A")
    _git(ready, "commit", "-qm", "library")
    require_launch(ready, "verification")
    with pytest.raises(LaunchRefusedError, match="names the library's hash, so it is closed"):
        monkeypatch.setattr(launcher, "_store", lambda repo, which: None)
        launch(ready, "library")


def test_the_second_verification_block_waits_for_a_failure_of_the_first(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def judge(*failures: str) -> launcher.Judge:
        return lambda directory: list(failures)

    monkeypatch.setattr(
        launcher,
        "_library_is_committed",
        lambda repo: launcher.Condition("library committed", True, "SYNTHETIC"),
    )
    with pytest.raises(LaunchRefusedError, match="first verification block committed: False"):
        require_launch(ready, "verification2", judge=judge("G-ver"))
    (ready / DESIGN_V2_DIR / "verification.parquet").write_bytes(b"SYNTHETIC")
    _git(ready, "add", "-A")
    _git(ready, "commit", "-qm", "first verification block")
    with pytest.raises(LaunchRefusedError, match="failed in it: nothing"):
        require_launch(ready, "verification2", judge=judge())
    with pytest.raises(LaunchRefusedError, match="nothing was given to judge"):
        require_launch(ready, "verification2")
    require_launch(ready, "verification2", judge=judge("G-ver"))


def test_a_first_block_that_cannot_be_judged_refuses_the_second(
    ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The paired blocks have not been run, so the bounds of the first block are not known."""
    from tests.unit.models.runout_synthetic import library, paired_blocks

    from serac.validation.runout_v2 import first_verification_failures

    monkeypatch.setattr(launcher, "_recorded_library", lambda repo: sha)
    directory = ready / DESIGN_V2_DIR
    library(640).save(directory, {"verification": paired_blocks()["verification"]})
    sha = sha256_of_file(directory / "library.parquet")
    _git(ready, "add", "-A")
    _git(ready, "commit", "-qm", "library and first verification block")
    with pytest.raises(LaunchRefusedError, match=r"cannot be judged: LibraryError.*bed_alt"):
        require_launch(ready, "verification2", judge=first_verification_failures)


def test_the_command_judges_the_first_block_with_the_gates(
    not_ready: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.validation.runout_v2 import first_verification_failures

    given = dict[str, Any]()

    def start(repo: Path, block_name: str, **options: Any) -> None:
        given.update(options)
        raise LaunchRefusedError("SYNTHETIC")

    monkeypatch.setattr(launcher, "launch", start)
    CliRunner().invoke(app, ["launch-v2", "--block", "verification2", "--repo", str(not_ready)])
    assert given["judge"] is first_verification_failures


def test_no_model_imports_a_gate(repo_root: Path) -> None:
    for path in (repo_root / "src/serac/models").rglob("*.py"):
        lines = path.read_text(encoding="utf-8").splitlines()
        found = [n for n in lines if n.strip().startswith(("from serac.val", "import serac.val"))]
        assert not found, path


# -- the pieces ----------------------------------------------------------------------------------


def test_the_launch_record_reads_back_and_blanks_again(repo_root: Path) -> None:
    text = _blanked((repo_root / DESIGN_V2_DIR / "PREREGISTRATION.md").read_text(encoding="utf-8"))
    assert launch_record(text) == {}
    filled = _fill(text, {"`SOLVER_VERSION`": "0.4.0", "Launch date": "2027-01-02"})
    assert launch_record(filled) == {
        "SOLVER_VERSION": "0.4.0",
        "Launch date (UTC)": "2027-01-02",
    }
    assert blanked_sha256(filled) == blanked_sha256(text)


def test_the_frozen_statistics_include_everything_that_makes_a_member() -> None:
    frozen = {Path(name).name for name in launcher.STATISTICS_FILES}
    assert {*RECORDING_SOURCES, "params.py", "library.py"} <= frozen


def test_the_evidence_template_holds_no_number() -> None:
    template = launch_evidence_template()
    assert all(v is None for row in template["pilot"] for k, v in row.items() if k != "index")
    assert all(v is None for v in template["solver_verification"].values())


def test_the_projection_adds_up_the_design() -> None:
    pilot = [{"index": i, "core_s": 36.0, "size_bytes": 1000} for i in range(8)]
    hours, size = projection(pilot)
    # 640 + 128 + 32 + 32 + 8 + 4 at one, 8 at half the step, 32 at ten times the cost. The second
    # verification block is not planned for.
    assert hours == pytest.approx((844 + 2 * 8 + 10 * 32) / 100)
    assert size == pytest.approx(1000 * (852 + 4 * 32))
    assert math.isnan(projection([])[0])


class _Store:
    """Stands in for `MemberStore`: counts what is run and takes a made-up time over it."""

    def __init__(self, root: Path, core_s: float) -> None:
        self.root, self.core_s, self.ran = root, core_s, list[int]()

    def load(self, which: Any, index: int) -> StoredMember | None:
        return self._member(index) if index in self.ran else None

    def run(self, which: Any, index: int) -> StoredMember:
        self.ran.append(index)
        return self._member(index)

    def _member(self, index: int) -> StoredMember:
        return StoredMember(table(LIBRARY_SEED, [index]), self.core_s, 100, cached=False)


def test_members_run_one_at_a_time_and_resume(tmp_path: Path) -> None:
    store = _Store(tmp_path, core_s=60.0)
    which = block("grid30")
    first = launcher._run(store, which, list(range(32)), limit=3)
    assert (first.done, store.ran) == (3, [0, 1, 2])
    second = launcher._run(store, which, list(range(32)), limit=2)
    assert (second.done, store.ran) == (5, [0, 1, 2, 3, 4])
    assert second.total == 32


def test_the_budget_stops_the_ensemble(tmp_path: Path) -> None:
    store = _Store(tmp_path, core_s=15 * 3600.0)
    with pytest.raises(LaunchRefusedError, match=r"45\.0 core-hours spent"):
        launcher._run(store, block("library"), list(range(640)))
    assert store.ran == [0, 1, 2]


def test_time_spent_on_other_blocks_counts(tmp_path: Path) -> None:
    spent = {"core_s": 41 * 3600.0}
    spent["digest"] = record_digest(spent)  # type: ignore[assignment]
    _write(tmp_path / "library" / "library-0000" / "run.json", spent)
    store = _Store(tmp_path, core_s=1.0)
    with pytest.raises(LaunchRefusedError, match="budget"):
        launcher._run(store, block("verification"), [0])


def test_a_member_that_does_not_say_what_it_cost_stops_the_ensemble(tmp_path: Path) -> None:
    path = tmp_path / "library" / "library-0000" / "run.json"
    for text in ("{", "{}", '{"core_s": null}'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        with pytest.raises(LaunchRefusedError, match="does not say how long"):
            launcher._run(_Store(tmp_path, core_s=1.0), block("verification"), [0])


# -- one real run on a synthetic slope -----------------------------------------------------------


@pytest.fixture
def slope_store(tmp_path: Path) -> MemberStore:
    from tests.unit.models.test_runout_pipeline import _ramp_terrain

    from serac.models.runout.library import TransectRef

    transects = [
        TransectRef(transect_id=t, chainage_m=s) for t, s in (("a", 1500.0), ("b", 3300.0))
    ]
    return MemberStore(tmp_path, _ramp_terrain(tmp_path), transects, aoi_id="test-aoi")


def _slope_member(store: MemberStore, *, volume_m3: float = 2.0e5, **settings: Any) -> StoredMember:
    from serac.models.runout.params import SolverSettings, VoellmyParameters

    drawn = {k: float(v[0]) for k, v in table(1, [0]).parameters.items()}
    return store.run_with(
        "library",
        "library-0000",
        VoellmyParameters(
            release_volume_m3=volume_m3,
            ice_fraction=0.2,
            release_elevation_band_m=(3900.0, 4000.0),
            entrainment_coefficient=0.0,
            mu=0.05,
            xi_m_s2=1500.0,
        ),
        SolverSettings(
            **{"resolution_m": 30.0, "max_time_s": 240.0, "stop_kinetic_fraction": 0.0} | settings
        ),
        seed=1,
        index=0,
        drawn=drawn,
    )


def test_a_member_is_run_stored_ledgered_and_not_run_twice(slope_store: MemberStore) -> None:
    first = _slope_member(slope_store)
    assert not first.cached and first.row.end_status[0] != "failed"
    assert first.row.status[0, 0] == "arrived"
    directory = slope_store.root / "library" / "library-0000"
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    assert run["solver"]["source"] == solver_source_sha256()
    assert len(run["hydrograph_m3s"]["a"]) == len(run["hydrograph_s"]) >= 8
    assert max(run["hydrograph_m3s"]["a"]) <= first.row.peak_discharge_m3s[0, 0]
    assert abs(run["mass_balance"]["relative_error"]) < 1e-9
    listed = (slope_store.repo / "data" / "manifest.jsonl").read_text(encoding="utf-8")
    assert all(f.name in listed for f in directory.iterdir())

    again = _slope_member(slope_store)
    assert again.cached
    for f in dataclasses.fields(first.row):
        if f.name != "parameters":
            np.testing.assert_array_equal(getattr(again.row, f.name), getattr(first.row, f.name))
    assert not _slope_member(slope_store, cfl=0.3).cached


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("solver_source_sha256", lambda: "0" * 64),
        ("recording_source_sha256", lambda: "0" * 64),
        ("ARRIVAL_DEPTH_M", 0.4),
    ],
)
def test_a_member_recorded_by_other_code_is_not_used_again(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch, name: str, value: Any
) -> None:
    """Members recorded before and after a fix would otherwise end up in one library."""
    _slope_member(slope_store)
    monkeypatch.setattr(f"serac.models.runout.member_run.{name}", value)
    changed = MemberStore(
        slope_store.repo, slope_store.terrain, slope_store.transects, aoi_id=slope_store.aoi_id
    )
    assert not _slope_member(changed).cached
    assert _slope_member(changed).cached


def test_a_member_keeps_when_each_bin_of_the_corridor_was_reached(
    slope_store: MemberStore,
) -> None:
    row = _slope_member(slope_store).row
    times, depths = row.arrival_bins_s[0], row.max_depth_bins_m[0]
    np.testing.assert_array_equal(np.isfinite(times), depths > 0.5)
    reached = times[np.isfinite(times)]
    assert reached[0] == 0.0 and (np.diff(reached) >= 0.0).all() and reached[-1] > 30.0


# -- side outlets and added ground ---------------------------------------------------------------


@pytest.mark.parametrize("which", ["side", "extended"])
def test_no_member_is_run_on_a_bed_that_hides_an_opening(
    slope_store: MemberStore, which: str
) -> None:
    from tests.unit.models.test_runout_bed_check import opened

    def store(terrain: Any) -> MemberStore:
        return MemberStore(slope_store.repo, terrain, slope_store.transects, aoi_id="test-aoi")

    with pytest.raises(UnaccountedOpeningError, match="recorded as an arrival on the river"):
        store(opened(slope_store.terrain, **{which: True}))
    # one that opens nothing is taken, under its own name
    named = opened(slope_store.terrain)
    assert store(named).terrain_hash == fingerprint(named) != slope_store.terrain_hash


@pytest.fixture
def open_store(slope_store: MemberStore) -> MemberStore:
    """The slope with a side valley as in `test_runout_side_outflow.py`: no wall stands between the
    two, so the release spills over, runs down the side valley and leaves at its end."""
    from tests.unit.models.test_runout_side_outflow import _with_side_valley

    ground = _with_side_valley(slope_store.repo)
    rows = np.arange(ground.shape[0], dtype=np.float32)[:, None]
    offset = np.broadcast_to((rows - 18.0) * 30.0, ground.shape).copy()
    ground = dataclasses.replace(ground, offset_m=offset)
    return MemberStore(slope_store.repo, ground, slope_store.transects, aoi_id="test-aoi")


def _run_json(store: MemberStore) -> dict[str, Any]:
    path = store.root / "library" / "library-0000" / "run.json"
    return dict(json.loads(path.read_text(encoding="utf-8")))


def test_a_flow_in_a_side_valley_is_no_arrival_on_the_river(
    open_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wall stands across the river at 800 m, and the water runs down the side valley instead."""
    ground = open_store.terrain
    assert ground.extension_mask is not None
    wall = ground.river_mask & (ground.chainage_m > 800.0) & (ground.chainage_m < 900.0)
    bed = np.where(wall, ground.elevation + 200.0, ground.elevation).astype(np.float32)
    walled = dataclasses.replace(ground, elevation=bed)
    store = MemberStore(open_store.repo, walled, open_store.transects, aoi_id="test-aoi")
    row = _slope_member(store, volume_m3=1.0e6, max_time_s=600.0).row
    assert row.lateral_outflow_m3[0] > 2.0e5, "the control: it did run down the side valley"
    assert "arrived" not in row.status
    assert row.outflow_m3[0] == 0.0 and row.end_status[0] != "left_corridor"
    assert row.runout_m[0] < 900.0
    assert np.isnan(row.arrival_bins_s[0][np.arange(400) * 3570.0 / 400 > 900.0]).all()
    assert max(_run_json(store)["front_m"]) < 900.0

    # with the same water and nothing declared, the side valley speaks for the river
    monkeypatch.setattr(
        "serac.models.runout.member_run.refuse_unaccounted_openings", lambda terrain: None
    )
    hidden = dataclasses.replace(walled, extension_mask=None)
    fooled = MemberStore(open_store.repo, hidden, open_store.transects, aoi_id="test-aoi")
    assert (_slope_member(fooled, volume_m3=1.0e6, max_time_s=600.0).row.status == "arrived").all()


def test_the_volumes_of_a_member_on_an_open_bed_close(open_store: MemberStore) -> None:
    row = _slope_member(open_store, volume_m3=1.0e6).row
    run = _run_json(open_store)
    balance, volumes = run["mass_balance"], run["volumes"]
    supplied = sum(balance[f"{k}_volume_m3"] for k in ("initial", "entrained", "repaired"))
    stored = (
        volumes["on_the_river_m3"]
        + row.added_ground_m3[0]
        + row.outflow_m3[0]
        + row.lateral_outflow_m3[0]
    )
    assert stored == pytest.approx(supplied, rel=1e-9)
    assert row.added_ground_m3[0] == volumes["on_added_ground_m3"] > 0.0
    assert row.lateral_outflow_m3[0] == balance["lateral_outflow_volume_m3"] > 0.0
    assert run["openings"] == {
        "side_outlet_cells": 10,
        "added_cells": 1200,
        "corner_links_shut_by_side_outlets": 0,
    }
    assert _slope_member(open_store, volume_m3=1.0e6).cached


def test_a_member_on_a_closed_bed_says_null(slope_store: MemberStore) -> None:
    row = _slope_member(slope_store).row
    run = _run_json(slope_store)
    assert np.isnan(row.lateral_outflow_m3[0]) and np.isnan(row.added_ground_m3[0])
    assert run["mass_balance"]["lateral_outflow_volume_m3"] is None
    assert run["volumes"]["on_added_ground_m3"] is None
    assert row.outflow_m3[0] == run["mass_balance"]["outflow_volume_m3"]
    assert run["openings"]["side_outlet_cells"] == run["openings"]["added_cells"] == 0


@pytest.mark.parametrize("name", ["side_outlet_mask", "extension_mask"])
def test_a_release_that_starts_off_the_river_stops_the_ensemble(
    open_store: MemberStore, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """The bed is refused before this can happen. This is the guard behind that."""
    from serac.models.runout import member_run

    place = member_run.emplace_release

    def elsewhere(terrain: Any, parameters: Any) -> Any:
        release = place(terrain, parameters)
        only = np.where(getattr(terrain, name), 1.0, 0.0)
        return dataclasses.replace(release, depth=only)

    monkeypatch.setattr(member_run, "emplace_release", elsewhere)
    # the outlets of this bed lie on its added ground, so either mask may be named first
    with pytest.raises(UnaccountedOpeningError, match="the release covers 10 cells of the side"):
        _slope_member(open_store)
    assert not list(open_store.root.rglob("run.json"))


@pytest.mark.parametrize("named", [True, False], ids=["a term named so", "a term with any name"])
def test_volume_that_no_stored_term_explains_stops_the_ensemble(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch, named: bool
) -> None:
    """SYNTHETIC: a solver that closes its balance with a term that this bed cannot have."""
    advance = VoellmySolver.run
    term = "lateral_outflow_volume_m3" if named else "seepage_m3"

    class Open(RunResult):
        @property
        def mass_balance(self) -> Any:
            return {**super().mass_balance, term: 5.0e3, "relative_error": 0.0}

    def leaky(self: VoellmySolver, *args: Any, **kwargs: Any) -> RunResult:
        done = advance(self, *args, **kwargs)
        known = {f.name: getattr(done, f.name) for f in dataclasses.fields(done)}
        return Open(**{**known, "final_volume_m3": done.final_volume_m3 - 5.0e3})

    monkeypatch.setattr(VoellmySolver, "run", leaky)
    with pytest.raises(UnaccountedOpeningError, match=term if named else "unnamed"):
        _slope_member(slope_store)
    assert not list(slope_store.root.rglob("run.json"))


def test_water_that_is_neither_on_the_river_nor_on_added_ground_stops_the_ensemble(
    open_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    advance = VoellmySolver.run

    def misplaced(self: VoellmySolver, *args: Any, **kwargs: Any) -> RunResult:
        done = advance(self, *args, **kwargs)
        return dataclasses.replace(done, final_depth=0.5 * done.final_depth)

    monkeypatch.setattr(VoellmySolver, "run", misplaced)
    with pytest.raises(UnaccountedOpeningError, match="neither on the river nor on added ground"):
        _slope_member(open_store)


def test_a_member_that_breaks_once_is_run_again_at_half_the_step(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    advance, tried = VoellmySolver.run, list[float]()

    def once(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        tried.append(self.s.cfl)
        if len(tried) == 1:
            raise FloatingPointError("overflow")
        return advance(self, *args, **kwargs)

    monkeypatch.setattr(VoellmySolver, "run", once)
    member = _slope_member(slope_store)
    assert tried == [0.45, 0.225]
    assert not member.row.failed.any() and member.row.cfl[0] == 0.225
    path = slope_store.root / "library" / "library-0000" / "run.json"
    run = json.loads(path.read_text(encoding="utf-8"))
    assert [a["cfl"] for a in run["attempts"]] == tried
    assert run["attempts"][0]["error"] == "FloatingPointError: overflow"
    assert "error" not in run["attempts"][1]
    assert _slope_member(slope_store).cached and len(tried) == 2


def test_a_member_that_breaks_is_kept_as_failed(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*args: Any, **kwargs: Any) -> None:
        raise FloatingPointError("overflow")

    monkeypatch.setattr(VoellmySolver, "run", explode)
    member = _slope_member(slope_store)
    assert member.row.failed.all() and member.row.cfl[0] == 0.225
    run = slope_store.root / "library" / "library-0000" / "run.json"
    attempts = json.loads(run.read_text(encoding="utf-8"))["attempts"]
    assert [a["error"] for a in attempts] == ["FloatingPointError: overflow"] * 2


def test_a_mistake_in_the_configuration_is_not_an_outcome(slope_store: MemberStore) -> None:
    """A transect off the corridor used to be stored as a member that failed, for good."""
    far = slope_store.transects[1].model_copy(update={"chainage_m": 90_000.0})
    store = MemberStore(
        slope_store.repo, slope_store.terrain, [slope_store.transects[0], far], aoi_id="test-aoi"
    )
    with pytest.raises(ValueError, match="no corridor cell within"):
        _slope_member(store)
    assert not list(store.root.rglob("run.json"))
    assert not store.ledger.path.exists()


@pytest.mark.parametrize("name", ["emplace_release", "reduce_to_corridor", "write_raster"])
def test_a_mistake_in_the_code_around_the_solver_is_not_an_outcome(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    def broken(*args: Any, **kwargs: Any) -> None:
        raise ValueError("a bug")

    monkeypatch.setattr(f"serac.models.runout.member_run.{name}", broken)
    with pytest.raises(ValueError, match="a bug"):
        _slope_member(slope_store)
    assert not list(slope_store.root.rglob("run.json"))


def test_a_member_interrupted_at_the_last_step_is_ledgered_and_run_again(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def killed(*args: Any) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("serac.models.runout.member_run.os.replace", killed)
        with pytest.raises(KeyboardInterrupt):
            _slope_member(slope_store)
    directory = slope_store.root / "library" / "library-0000"
    assert not (directory / "run.json").exists()
    listed = {Path(e.path or "").name for e in slope_store.ledger.entries()}
    assert {"run.json", "outcome.parquet", "max_depth.tif"} <= listed
    assert not any(name.endswith("unfinished") for name in listed)

    assert not _slope_member(slope_store).cached
    assert _slope_member(slope_store).cached
    assert {p.name for p in directory.iterdir()} <= listed
    latest = {e.path: e.sha256 for e in slope_store.ledger.entries()}
    for path in directory.iterdir():
        assert latest[path.relative_to(slope_store.repo).as_posix()] == sha256_of_file(path)


def test_a_member_that_could_not_be_ledgered_does_not_count_as_finished(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def killed(*args: Any) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(MemberStore, "_ledger", killed)
    with pytest.raises(KeyboardInterrupt):
        _slope_member(slope_store)
    assert not list(slope_store.root.rglob("run.json"))


def _thin_until(enough: int) -> Callable[[Any], list[int]]:
    return lambda members: [] if len(members) >= enough else [3]


@pytest.mark.parametrize(("enough", "size"), [(640, 640), (700, 768), (10_000, 1280)])
def test_the_library_grows_by_the_rule_and_stops(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, enough: int, size: int
) -> None:
    """In steps of 128 while a transect is thin, to at most twice its size."""
    everything = table(LIBRARY_SEED, list(range(1300)))

    class Disk(_Store):
        def _member(self, index: int) -> StoredMember:
            return StoredMember(everything.take(np.asarray([index])), 1.0, 1, cached=True)

    store = Disk(tmp_path, 1.0)
    monkeypatch.setattr(launcher, "thin_transects", _thin_until(enough))
    assert launcher.library_block(store) == (640, None)
    store.ran = list(range(1300))
    found, members = launcher.library_block(store)
    assert found == size and members is not None and len(members) == size


def test_the_finished_blocks_become_a_library_that_passes_its_gates(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Members in, library, allowance, reference forecast and calibration report out."""
    from tests.unit.models.runout_synthetic import library, paired_blocks

    from serac.domain.manifest import Provenance
    from serac.validation import runout_v2
    from serac.validation.result import Suite

    made_up = library(640)
    tables = {"library": made_up.members, **paired_blocks()}

    class Finished:
        """SYNTHETIC members in place of finished solver runs."""

        provenance = Provenance.synthetic
        aoi_id = made_up.manifest.aoi_id
        ids = made_up.manifest.transect_ids
        transects = made_up.manifest.transects
        terrain_hash = made_up.manifest.bed_sha256
        openings = {"side_outlet_cells": 0, "added_cells": 0}

        class terrain:  # noqa: N801
            chainage_m = np.array([[0.0, 100_000.0, 170_000.0]])
            river_mask = np.array([[True, True, False]])

        def load(self, which: Any, index: int) -> StoredMember | None:
            if which.name not in tables:
                return None
            rows = np.flatnonzero(tables[which.name].index == index)
            return StoredMember(tables[which.name].take(rows), 1.0, 1, cached=True)

    monkeypatch.setattr(launcher, "_store", lambda repo, which: Finished())
    monkeypatch.setattr(launcher, "require_launch", lambda repo, block_name: None)
    record = list[str | None]([None])
    monkeypatch.setattr(launcher, "_recorded_library", lambda repo: record[0])
    verification = tables.pop("verification")
    assert launcher.assemble(tmp_path, tmp_path).name == "library.json"
    first = sha256_of_file(tmp_path / "library.parquet")
    assert not (tmp_path / "calibration.json").exists()
    assert not (tmp_path / "calibration.md").exists()

    tables["verification"] = verification
    launcher.assemble(tmp_path, tmp_path)
    assert sha256_of_file(tmp_path / "library.parquet") == first
    record[0] = first
    launcher.assemble(tmp_path, tmp_path)
    record[0] = "0" * 64
    with pytest.raises(LaunchRefusedError, match="the launch record names 0000"):
        launcher.assemble(tmp_path, tmp_path)
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(suite, repo_root, tmp_path, provenance=Provenance.synthetic)
    result = suite.result()
    broken = {c.name for c in result.checks if c.failed} - set(result.unmet_criteria)
    assert not broken, [c.details for c in result.checks if c.failed]


def test_assembling_needs_the_conditions_of_the_launch(not_ready: Path) -> None:
    with pytest.raises(LaunchRefusedError, match="pre-registered conditions do not hold"):
        launcher.assemble(not_ready)
    done = CliRunner().invoke(app, ["assemble-v2", "--repo", str(not_ready)])
    assert done.exit_code == 1 and "L11:" in done.output


def test_assembling_nothing_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Empty:
        ids = IDS

        def load(self, which: Any, index: int) -> None:
            return None

    monkeypatch.setattr(launcher, "_store", lambda repo, which: Empty())
    monkeypatch.setattr(launcher, "require_launch", lambda repo, block_name: None)
    with pytest.raises(LaunchRefusedError, match="not complete"):
        launcher.assemble(tmp_path)


@pytest.mark.parametrize("bed", ["closed", "open"])
def test_a_run_that_loses_water_and_says_so_stops_the_ensemble(
    slope_store: MemberStore,
    open_store: MemberStore,
    monkeypatch: pytest.MonkeyPatch,
    bed: str,
) -> None:
    """SYNTHETIC: amendments 11 and 12. Every term has a name, and together they do not close."""
    store = open_store if bed == "open" else slope_store
    lost = "lateral_outflow_volume_m3" if bed == "open" else "entrained_volume_m3"
    advance = VoellmySolver.run
    found = []

    def lossy(self: VoellmySolver, *args: Any, **kwargs: Any) -> RunResult:
        done = advance(self, *args, **kwargs)
        off = getattr(done, lost) + 1.0e-8 * done.initial_volume_m3
        found.append(dataclasses.replace(done, **{lost: off}))
        return found[-1]

    monkeypatch.setattr(VoellmySolver, "run", lossy)
    with pytest.raises(UnaccountedOpeningError, match="does not close"):
        _slope_member(store, volume_m3=1.0e6)
    [run] = found  # it is not tried again with a smaller step: that is for a run that broke off
    assert 5.0e-9 < abs(run.mass_balance["relative_error"]) < 2.0e-8
    assert not list(store.root.rglob("run.json"))


def test_a_run_whose_numbers_are_not_finite_is_a_failed_member_and_no_leak(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    advance = VoellmySolver.run

    def broken(self: VoellmySolver, *args: Any, **kwargs: Any) -> RunResult:
        return dataclasses.replace(advance(self, *args, **kwargs), final_volume_m3=math.nan)

    monkeypatch.setattr(VoellmySolver, "run", broken)
    assert _slope_member(slope_store).row.failed.all()


# -- faults that the dress rehearsal on a made-up valley looked for ------------------------------


def test_a_second_launcher_is_refused_while_one_runs(tmp_path: Path) -> None:
    """It would delete the folder of the member that the first one is running."""
    refused = []

    class Store(_Store):
        def run(self, which: Any, index: int) -> StoredMember:
            with pytest.raises(LaunchRefusedError, match="another launcher is at work"):
                launcher._run(_Store(tmp_path, 1.0), block("verification"), [0])
            refused.append(index)
            return super().run(which, index)

    store = Store(tmp_path, core_s=1.0)
    assert launcher._run(store, block("library"), [0, 1]).done == 2
    assert refused == [0, 1]
    # the lock goes with the launcher, also when that one ends in an error
    with pytest.raises(LaunchRefusedError, match="budget"):
        launcher._run(_Store(tmp_path, core_s=41 * 3600.0), block("library"), [5, 6])
    assert launcher._run(_Store(tmp_path, core_s=1.0), block("library"), [7]).done == 1


@pytest.mark.parametrize("closed", ["folder", "ledger"])
def test_a_member_that_could_not_be_stored_is_not_started(tmp_path: Path, closed: str) -> None:
    """It was found out when the member had been run, after minutes or an hour."""
    root = tmp_path / "members"
    store = _Store(root, core_s=1.0)
    ledger = tmp_path / "manifest.jsonl"
    ledger.write_text("{}\n", encoding="utf-8")
    store.ledger = SimpleNamespace(path=ledger)  # type: ignore[attr-defined]
    (root / "library").mkdir(parents=True)
    shut = root / "library" if closed == "folder" else ledger
    mode = shut.stat().st_mode
    shut.chmod(0o500 if closed == "folder" else 0o400)
    try:
        with pytest.raises(LaunchRefusedError, match="may not be written to"):
            launcher._run(store, block("library"), [0])
    finally:
        shut.chmod(mode)
    assert store.ran == [] and ledger.read_text(encoding="utf-8") == "{}\n"
    assert launcher._run(store, block("library"), [0]).done == 1


def test_a_disk_that_fills_up_stops_the_block_before_the_next_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _Store(tmp_path, core_s=1.0)
    monkeypatch.setattr(
        "serac.models.runout.launch.shutil.disk_usage",
        lambda path: SimpleNamespace(free=launcher.MIN_FREE_BYTES - (len(store.ran) >= 2)),
    )
    with pytest.raises(LaunchRefusedError, match="free on the disk"):
        launcher._run(store, block("library"), [0, 1, 2])
    assert store.ran == [0, 1]


@pytest.mark.parametrize("name", ["outcome.parquet", "max_depth.tif"])
@pytest.mark.parametrize("how", ["changed", "gone"])
def test_a_stored_member_whose_files_changed_is_refused_and_kept(
    slope_store: MemberStore, name: str, how: str
) -> None:
    _slope_member(slope_store)
    path = slope_store.root / "library" / "library-0000" / name
    if how == "gone":
        path.unlink()
    else:
        held = bytearray(path.read_bytes())
        held[len(held) // 2] ^= 1
        path.write_bytes(bytes(held))
    with pytest.raises(ChangedMemberError, match=name):
        _slope_member(slope_store)
    assert (path.parent / "run.json").exists(), "a person looks at it; nothing is deleted"


def test_pilot_rows_without_a_number_are_not_counted_as_timed(ready: Path) -> None:
    path = ready / DESIGN_V2_DIR / launcher.EVIDENCE_FILENAME
    evidence = json.loads(path.read_text(encoding="utf-8"))
    evidence["pilot"] = launch_evidence_template()["pilot"]
    path.write_text(json.dumps(evidence), encoding="utf-8")
    found = {c.name: c for c in check_conditions(ready)}["L5"]
    assert not found.holds and found.found.startswith("0 of 8 pilot members timed")


def test_the_finished_pilot_becomes_the_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / DESIGN_V2_DIR
    template = launch_evidence_template() | {"solver_version": "kept as it was"}
    _write(directory / launcher.EVIDENCE_FILENAME, template)
    store = _Store(tmp_path / "members", core_s=3600.0)
    monkeypatch.setattr(launcher, "_store", lambda repo, which: store)
    store.ran = list(range(7))
    with pytest.raises(LaunchRefusedError, match=r"pilot is not finished.*\[7\]"):
        launcher.record_pilot(tmp_path)
    store.ran = list(range(8))
    hours, size = launcher.record_pilot(tmp_path)
    written = json.loads((directory / launcher.EVIDENCE_FILENAME).read_text(encoding="utf-8"))
    assert written["solver_version"] == "kept as it was"
    assert [r["index"] for r in written["pilot"]] == list(range(8))
    assert {r["core_s"] for r in written["pilot"]} == {3600.0}
    assert all(r["size_bytes"] == 100 for r in written["pilot"])
    entries = table(LIBRARY_SEED, list(range(8))).release_entry_m
    assert [r["release_entry_m"] for r in written["pilot"]] == pytest.approx(entries.tolist())
    assert (hours, size) == projection(written["pilot"])


# -- what a second agent got past ----------------------------------------------------------------


def _edit_run(store: MemberStore, **changes: Any) -> Path:
    path = store.root / "library" / "library-0000" / "run.json"
    path.write_text(json.dumps(_run_json(store) | changes), encoding="utf-8")
    return path


def test_a_changed_cost_of_a_stored_member_is_refused(slope_store: MemberStore) -> None:
    """The budget is counted from it."""
    _slope_member(slope_store)
    path = _edit_run(slope_store, core_s=0.001)
    with pytest.raises(ChangedMemberError, match=r"run\.json"):
        _slope_member(slope_store)
    with pytest.raises(LaunchRefusedError, match="changed since it was stored"):
        launcher._core_s(path)
    _write(path, {k: v for k, v in _run_json(slope_store).items() if k != "digest"})
    with pytest.raises(LaunchRefusedError, match="holds no hash"):
        launcher._core_s(path)


@pytest.mark.parametrize("spent", [-1.0e12, 0.0])
def test_a_member_that_cost_nothing_stops_the_ensemble(tmp_path: Path, spent: float) -> None:
    path = tmp_path / "library" / "library-0000" / "run.json"
    _write(path, {"core_s": spent})
    with pytest.raises(LaunchRefusedError, match="does not say how long"):
        launcher._core_s(path)


def test_finished_members_of_other_code_are_refused_and_kept(slope_store: MemberStore) -> None:
    """They were deleted without a word, and run again."""
    _slope_member(slope_store)
    path = _edit_run(slope_store, recording={"source": "0" * 64})
    with pytest.raises(LaunchRefusedError, match="by other code"):
        launcher._refuse_members_of_another_bed(slope_store, block("library"))
    path.write_text("{", encoding="utf-8")
    with pytest.raises(LaunchRefusedError, match="cannot be read"):
        launcher._refuse_members_of_another_bed(slope_store, block("library"))
    assert path.exists() and (path.parent / "outcome.parquet").exists()


def test_the_lock_holds_although_somebody_empties_the_folder(tmp_path: Path) -> None:
    with launcher._only_launcher(tmp_path):
        for path in tmp_path.iterdir():
            path.unlink()
        with (
            pytest.raises(LaunchRefusedError, match="another launcher"),
            launcher._only_launcher(tmp_path),
        ):
            pass


@pytest.fixture
def finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Callable[[str, int], None]]:
    """A folder with an assembled library, and a way to take stored members away."""
    from tests.unit.models.runout_synthetic import library, paired_blocks

    from serac.domain.manifest import Provenance

    made_up = library(640)
    tables = {"library": made_up.members, **paired_blocks()}
    gone = set[tuple[str, int]]()

    class Finished:
        """SYNTHETIC members in place of finished solver runs."""

        provenance = Provenance.synthetic
        aoi_id = made_up.manifest.aoi_id
        ids = made_up.manifest.transect_ids
        transects = made_up.manifest.transects
        terrain_hash = made_up.manifest.bed_sha256
        openings = {"side_outlet_cells": 0, "added_cells": 0}

        class terrain:  # noqa: N801
            chainage_m = np.array([[0.0, 100_000.0, 170_000.0]])
            river_mask = np.array([[True, True, False]])

        def load(self, which: Any, index: int) -> StoredMember | None:
            if which.name not in tables or (which.name, index) in gone:
                return None
            rows = np.flatnonzero(tables[which.name].index == index)
            return StoredMember(tables[which.name].take(rows), 1.0, 1, cached=True)

    def away(name: str, count: int) -> None:
        gone.update((name, int(i)) for i in tables[name].index[:count])

    monkeypatch.setattr(launcher, "_store", lambda repo, which: Finished())
    monkeypatch.setattr(launcher, "require_launch", lambda repo, block_name: None)
    monkeypatch.setattr(launcher, "_recorded_library", lambda repo: None)
    launcher.assemble(tmp_path, tmp_path)
    return tmp_path, away


@pytest.mark.parametrize("name", ["half_cfl", "verification"])
def test_a_block_that_is_half_there_is_not_left_out_in_silence(
    finished: tuple[Path, Callable[[str, int], None]], name: str
) -> None:
    """A second verification block that failed went away like this, and its verdict with it."""
    directory, away = finished
    before = (directory / "library.json").read_bytes()
    away(name, 1)
    with pytest.raises(LaunchRefusedError, match=f"{name!r} .* 1 of "):
        launcher.assemble(directory, directory)
    away(name, 1000)
    with pytest.raises(LaunchRefusedError, match=f"{name!r} is in the library"):
        launcher.assemble(directory, directory)
    assert (directory / "library.json").read_bytes() == before


@pytest.mark.parametrize("how", ["hole", "other seed", "half an extension"])
def test_a_forecast_says_that_its_members_are_not_those_of_the_design(how: str) -> None:
    from tests.unit.models.runout_synthetic import library

    from serac.models.runout.ensemble_forecast import EnsembleForecaster

    good = library(640)
    assert not any("first members" in s for s in EnsembleForecaster(good).unchecked)
    members = library(700).members.take(np.arange(700 if how == "half an extension" else 640))
    if how == "hole":
        members.index[5] = 9000
    elif how == "other seed":
        members.seed[5] += 1
    bad = EnsembleForecaster(dataclasses.replace(good, members=members))
    assert any("first members" in s for s in bad.unchecked)
