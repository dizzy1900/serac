"""The v2 ensemble does not start until every pre-registered condition holds.

Each condition is tried on its own: a repository in which all of them hold, then one thing taken
away. Everything here that looks like a measurement or a decision is SYNTHETIC, written into a
temporary repository by the test.
"""

from __future__ import annotations

import dataclasses
import json
import math
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import IDS, table
from typer.testing import CliRunner

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.cli_runout import app
from serac.models.runout import launch as launcher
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
from serac.models.runout.library import solver_source_sha256
from serac.models.runout.member_run import MemberStore, StoredMember
from serac.models.runout.preregistration import (
    PREREGISTRATION_SHA256,
    blanked_sha256,
    launch_record,
)

VERSION = "0.4.0"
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
    "release_volume_m3": [1.0e7, 1.6e8],
}


def _fill(text: str, values: dict[str, str]) -> str:
    out = []
    for line in text.splitlines(keepends=True):
        for key, value in values.items():
            if line.startswith(f"| {key}") and "`__________`" in line:
                line = line.replace("`__________`", f"`{value}`")
        out.append(line)
    return "".join(out)


@pytest.fixture
def ready(tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A synthetic repository in which every condition holds."""
    monkeypatch.setattr(launcher, "SOLVER_VERSION", VERSION)
    # its git history is not the real one; `test_runout_preregistration.py` tests that part
    monkeypatch.setattr(launcher, "history_problems", lambda repo, directory, text: [])
    directory = tmp_path / DESIGN_V2_DIR
    shutil.copytree(repo_root / DESIGN_V2_DIR, directory)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("x = 1\n", encoding="utf-8")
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
                "Corridor elevation": "0" * 64,
                "v0.4 verification": "none",
                "Timing pilot": "15.7 core-hours, 200000000 bytes",
                "Launch date": "2027-01-02",
            },
        ),
        encoding="utf-8",
    )
    _git(tmp_path, "commit", "-qam", "launch record")
    return tmp_path


def _unmet(repo: Path) -> set[str]:
    return {c.name for c in check_conditions(repo) if not c.holds}


# -- today ---------------------------------------------------------------------------------------


def test_the_ensemble_cannot_be_started_from_this_tree(repo_root: Path) -> None:
    unmet = _unmet(repo_root)
    assert {"record", "L1", "L2", "L3", "L4", "L5", "L6", "L8", "L9"} <= unmet
    before = set((repo_root / "data").rglob("runout_v2*"))
    for name, pilot in (("library", True), ("library", False), ("verification", False)):
        with pytest.raises(LaunchRefusedError, match="no member is run"):
            launch(repo_root, name, pilot=pilot)
    assert set((repo_root / "data").rglob("runout_v2*")) == before


def test_the_command_refuses_and_says_which_conditions(repo_root: Path) -> None:
    refused = CliRunner().invoke(app, ["launch-v2", "--repo", str(repo_root)])
    assert refused.exit_code == 1
    assert "L1:" in refused.output and "L9:" in refused.output
    checked = CliRunner().invoke(app, ["launch-v2", "--check", "--repo", str(repo_root)])
    assert checked.exit_code == 1
    assert checked.output.count("\n") == len(CONDITIONS)


def test_no_decision_and_no_evidence_is_committed(repo_root: Path) -> None:
    """Nobody has decided and nothing has been measured. Such a file would be a fabrication."""
    directory = repo_root / DESIGN_V2_DIR
    assert not (directory / "owner_decisions.json").exists()
    assert not (directory / "launch_evidence.json").exists()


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
        {"source_ref": "new", "low": 1.0e8, "high": 2.0e8}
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
        _decision_with("release_volume_m3", [1.8e7, 1.2e8]),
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
    with pytest.raises(LaunchRefusedError, match=rf"1 of 11.*\n  {condition}: "):
        launch(ready, "library")


def test_a_missed_criterion_may_be_launched_with_its_measured_effect(ready: Path) -> None:
    def miss(document: dict[str, Any]) -> None:
        document["solver_verification"]["dry_bank_channel_speed_ratio"] = 0.9
        document["missed_criteria_effect_on_arrival"]["dry_bank_channel_speed_ratio"] = 0.07

    _edit(ready, "launch_evidence.json", miss)
    assert not _unmet(ready)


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


def test_the_pilot_needs_everything_but_its_own_result(ready: Path) -> None:
    _edit(ready, "launch_evidence.json", lambda d: d.update(pilot=[]))
    assert _unmet(ready) == {"L3", "L5"}
    require_launch(ready, "library", pilot=True)
    with pytest.raises(LaunchRefusedError, match="the pilot is members of"):
        require_launch(ready, "verification", pilot=True)
    _edit(ready, "launch_evidence.json", lambda d: d.update(kernel_against_solver=[]))
    with pytest.raises(LaunchRefusedError, match="L4"):
        require_launch(ready, "library", pilot=True)


def test_the_verification_block_waits_for_a_committed_library(ready: Path) -> None:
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


# -- the pieces ----------------------------------------------------------------------------------


def test_the_launch_record_reads_back_and_blanks_again(repo_root: Path) -> None:
    text = (repo_root / DESIGN_V2_DIR / "PREREGISTRATION.md").read_text(encoding="utf-8")
    assert launch_record(text) == {}
    filled = _fill(text, {"`SOLVER_VERSION`": "0.4.0", "Launch date": "2027-01-02"})
    assert launch_record(filled) == {
        "SOLVER_VERSION": "0.4.0",
        "Launch date (UTC)": "2027-01-02",
    }
    assert blanked_sha256(filled) == blanked_sha256(text)


def test_the_evidence_template_holds_no_number() -> None:
    template = launch_evidence_template()
    assert all(v is None for row in template["pilot"] for k, v in row.items() if k != "index")
    assert all(v is None for v in template["solver_verification"].values())


def test_the_projection_adds_up_the_design() -> None:
    pilot = [{"index": i, "core_s": 36.0, "size_bytes": 1000} for i in range(8)]
    hours, size = projection(pilot)
    # 640 + 128 + 32 + 8 + 4 at one, 8 at half the step, 32 at ten times the cost
    assert hours == pytest.approx((812 + 2 * 8 + 10 * 32) / 100)
    assert size == pytest.approx(1000 * (820 + 4 * 32))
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
    _write(tmp_path / "library" / "library-0000" / "run.json", {"core_s": 41 * 3600.0})
    store = _Store(tmp_path, core_s=1.0)
    with pytest.raises(LaunchRefusedError, match="budget"):
        launcher._run(store, block("verification"), [0])


# -- one real run on a synthetic slope -----------------------------------------------------------


@pytest.fixture
def slope_store(tmp_path: Path) -> MemberStore:
    from tests.unit.models.test_runout_pipeline import _ramp_terrain

    from serac.models.runout.library import TransectRef

    transects = [
        TransectRef(transect_id=t, chainage_m=s) for t, s in (("a", 1500.0), ("b", 3300.0))
    ]
    return MemberStore(tmp_path, _ramp_terrain(tmp_path), transects, aoi_id="test-aoi")


def _slope_member(store: MemberStore, **settings: Any) -> StoredMember:
    from serac.models.runout.params import SolverSettings, VoellmyParameters

    drawn = {k: float(v[0]) for k, v in table(1, [0]).parameters.items()}
    return store.run_with(
        "library",
        "library-0000",
        VoellmyParameters(
            release_volume_m3=2.0e5,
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


def test_a_member_that_breaks_is_kept_as_failed(
    slope_store: MemberStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*args: Any, **kwargs: Any) -> None:
        raise FloatingPointError("overflow")

    monkeypatch.setattr("serac.models.runout.member_run.emplace_release", explode)
    member = _slope_member(slope_store)
    assert member.row.failed.all()
    run = slope_store.root / "library" / "library-0000" / "run.json"
    assert "FloatingPointError: overflow" in run.read_text(encoding="utf-8")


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

        class terrain:  # noqa: N801
            chainage_m = np.array([[0.0, 100_000.0]])
            domain_mask = np.array([[True, True]])

        def load(self, which: Any, index: int) -> StoredMember | None:
            if which.name not in tables:
                return None
            rows = np.flatnonzero(tables[which.name].index == index)
            return StoredMember(tables[which.name].take(rows), 1.0, 1, cached=True)

    monkeypatch.setattr(launcher, "_store", lambda repo, which: Finished())
    verification = tables.pop("verification")
    assert launcher.assemble(tmp_path, tmp_path).name == "library.json"
    first = sha256_of_file(tmp_path / "library.parquet")
    assert not (tmp_path / "calibration.json").exists()

    tables["verification"] = verification
    launcher.assemble(tmp_path, tmp_path)
    assert sha256_of_file(tmp_path / "library.parquet") == first
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(suite, repo_root, tmp_path, provenance=Provenance.synthetic)
    result = suite.result()
    broken = {c.name for c in result.checks if c.failed} - set(result.unmet_criteria)
    assert not broken, [c.details for c in result.checks if c.failed]


def test_assembling_nothing_is_refused(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Empty:
        ids = IDS

        def load(self, which: Any, index: int) -> None:
            return None

    monkeypatch.setattr(launcher, "_store", lambda repo, which: Empty())
    with pytest.raises(LaunchRefusedError, match="not complete"):
        launcher.assemble(repo_root)
