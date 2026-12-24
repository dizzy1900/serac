"""The v2 gates: green on a synthetic library whose answers are known, red on every corruption.

SYNTHETIC. The library here is `tests/unit/models/runout_synthetic.py`, generated and labelled as
such, in a temporary directory. A gate that cannot fail is worth nothing (AG-5), so most of this
file breaks one thing at a time (G-mutate).
"""

from __future__ import annotations

import dataclasses
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import library, paired_blocks

from serac.domain.manifest import Provenance
from serac.models.runout import calibration_v2, orderstats
from serac.models.runout.design_v2 import DESIGN_V2_DIR
from serac.models.runout.ensemble_forecast import EnsembleForecaster
from serac.models.runout.library import Library, MemberTable, Status, grid_sensitivity
from serac.validation import runout_v2
from serac.validation.result import Suite, SuiteResult

EXPECTED_UNMET = {"v2.inundation_iou", "v2.arrival_mae"}
"""The pre-registration says these two will be unmet: a forecast does not know the friction."""

STORED = ("library.json", "calibration.json", "reference_forecast.json")


def _publish(directory: Path, lib: Library, blocks: dict[str, MemberTable]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    forecaster = EnsembleForecaster(lib, allow_superseded=True)
    calibration_v2.write_reference(forecaster, directory)
    lib.save(directory, blocks)
    report = calibration_v2.build(directory, allow_superseded=True)
    (directory / "calibration.json").write_text(json.dumps(report), encoding="utf-8")


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("v2")
    _publish(directory, library(640), paired_blocks())
    return directory


@pytest.fixture
def copy(published: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(published, tmp_path / "v2"))


def _judge(repo_root: Path, directory: Path, **kwargs: Any) -> SuiteResult:
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(
        suite, repo_root, directory, **{"provenance": Provenance.synthetic, **kwargs}
    )
    return suite.result()


def _broken(result: SuiteResult) -> set[str]:
    return {c.name for c in result.checks if c.failed} - EXPECTED_UNMET


def test_a_sound_library_passes_everything_but_the_two_emulator_gates(
    repo_root: Path, published: Path
) -> None:
    result = _judge(repo_root, published)
    failed = {c.name: c.details for c in result.checks if c.failed}
    # With 24 synthetic members at the last transect the grid pairs are too few to resolve it.
    assert set(result.unmet_criteria) - {"v2.grid_resolves_arrival"} == EXPECTED_UNMET, failed
    assert not {c.name for c in result.checks if c.failed} - set(result.unmet_criteria), failed
    assert len(result.checks) >= 20


def test_without_a_library_it_says_the_gates_are_unscored(repo_root: Path, tmp_path: Path) -> None:
    result = _judge(repo_root, tmp_path)
    missing = next(c for c in result.checks if c.name == "v2.library_present")
    assert not missing.ok and "unscored" in missing.details
    assert not _broken(result)


def test_a_synthetic_library_may_not_be_published(repo_root: Path, published: Path) -> None:
    assert "v2.provenance" in _broken(_judge(repo_root, published, provenance=Provenance.derived))


# -- G-mutate: the calibration report ------------------------------------------------------------


def _leaves(node: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    if isinstance(node, dict):
        return [leaf for k, v in node.items() for leaf in _leaves(v, (*path, k))]
    if isinstance(node, list):
        return [leaf for k, v in enumerate(node) for leaf in _leaves(v, (*path, k))]
    return [path] if isinstance(node, int | float) else []


def test_every_number_in_the_report_is_checked(published: Path) -> None:
    """Move each number in turn, by a little, and the report no longer matches the tables."""
    report = json.loads((published / "calibration.json").read_text(encoding="utf-8"))
    manifest = Library.load(published).manifest
    ids = manifest.transect_ids
    tables = {
        name: runout_v2._read(published / entry.file, ids)
        for name, entry in manifest.blocks.items()
    }
    found = runout_v2.recompute(manifest, tables)
    leaves = _leaves(report)
    assert len(leaves) > 250
    assert not runout_v2.report_problems(tables["library"], ids, found, report)
    unnoticed = []
    for leaf in leaves:
        node = report
        for key in leaf[:-1]:
            node = node[key]
        before = node[leaf[-1]]
        node[leaf[-1]] = before + 1 if isinstance(before, int) else before * 1.001 + 1e-4
        if not runout_v2.report_problems(tables["library"], ids, found, report):
            unnoticed.append(leaf)
        node[leaf[-1]] = before
    assert not unnoticed


def test_a_verdict_written_into_the_report_changes_nothing(repo_root: Path, copy: Path) -> None:
    path = copy / "calibration.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    report["scores"]["default"]["gate_pass"] = True
    path.write_text(json.dumps(report), encoding="utf-8")
    result = _judge(repo_root, copy)
    assert set(result.unmet_criteria) >= EXPECTED_UNMET
    assert "v2.report_is_what_the_tables_say" in _broken(result)


@pytest.mark.parametrize("name", ["library.parquet", "verification.parquet", "grid30.parquet"])
def test_a_changed_table_does_not_load(repo_root: Path, copy: Path, name: str) -> None:
    path = copy / name
    path.write_bytes(path.read_bytes() + b"\0")
    assert _broken(_judge(repo_root, copy)) == {"v2.library_loads"}


@pytest.mark.parametrize("name", STORED)
def test_a_missing_file_is_not_a_pass(repo_root: Path, copy: Path, name: str) -> None:
    (copy / name).unlink()
    result = _judge(repo_root, copy)
    if name == "library.json":
        assert any(c.name == "v2.library_present" and not c.ok for c in result.checks)
    else:
        assert _broken(result) == {"v2.library_loads"}


def test_an_edited_reference_forecast_is_noticed(repo_root: Path, copy: Path) -> None:
    path = copy / "reference_forecast.json"
    path.write_text(path.read_text(encoding="utf-8").replace("Late:", "Later:"), encoding="utf-8")
    assert "v2.library_loads" in _broken(_judge(repo_root, copy))


def test_another_solver_version_is_reported(repo_root: Path, tmp_path: Path) -> None:
    for version, criterion in (("0.2.0", True), ("9.9.9", False)):
        directory = tmp_path / version
        _publish(directory, library(640, solver_version=version), paired_blocks())
        result = _judge(repo_root, directory)
        assert "v2.solver_is_current" in _broken(result)
        assert ("v2.solver_is_current" in result.unmet_criteria) is criterion


def test_a_forecaster_that_accepts_another_solver_is_noticed(
    repo_root: Path, published: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "serac.models.runout.ensemble_forecast.superseded_notice", lambda version: None
    )
    monkeypatch.setattr(
        "serac.models.runout.ensemble_forecast.solver_source_sha256", lambda: "0" * 64
    )
    assert "v2.refuses_another_solver" in _broken(_judge(repo_root, published))


# -- G-mutate: the members -----------------------------------------------------------------------


def _with(name: str, rows: int, value: float) -> Callable[[MemberTable], MemberTable]:
    def change(members: MemberTable) -> MemberTable:
        array = getattr(members, name).copy()
        array[:rows] = value
        return dataclasses.replace(members, **{name: array})

    return change


def _another_draw(members: MemberTable) -> MemberTable:
    mu = members.parameters["mu"].copy()
    mu[0] = 0.05
    return dataclasses.replace(members, parameters={**members.parameters, "mu": mu})


def _everywhere_at_once(members: MemberTable) -> MemberTable:
    arrived = members.status == Status.arrived
    return dataclasses.replace(
        members, arrival_s=np.where(arrived, members.arrival_s[:, :1], np.nan)
    )


BAD_MEMBERS: list[tuple[str, Callable[[MemberTable], MemberTable]]] = [
    ("v2.members_are_the_design", _another_draw),
    ("v2.members_are_the_design", lambda members: members.take(np.arange(639))),
    ("v2.members_trustworthy", _with("mass_error", 40, 1e-6)),
    ("v2.members_trustworthy", _with("last_clip_s", 40, 400.0)),
    ("v2.members_trustworthy", _everywhere_at_once),
]


@pytest.mark.parametrize(
    ("gate", "change"),
    BAD_MEMBERS,
    ids=["another draw", "one dropped", "mass", "late clipping", "no travel time"],
)
def test_members_that_cannot_be_trusted_are_noticed(
    repo_root: Path, tmp_path: Path, gate: str, change: Callable[[MemberTable], MemberTable]
) -> None:
    lib = library(640)
    _publish(tmp_path / "v2", Library(lib.manifest, change(lib.members)), paired_blocks())
    assert gate in _broken(_judge(repo_root, tmp_path / "v2"))


def test_too_many_failures_are_noticed(repo_root: Path, tmp_path: Path) -> None:
    lib = library(640, failed=tuple(range(20)))
    _publish(tmp_path / "v2", lib, paired_blocks())
    assert "v2.few_members_failed" in _broken(_judge(repo_root, tmp_path / "v2"))


def _blocks_with(name: str, factor: float, column: str = "arrival_s") -> dict[str, MemberTable]:
    blocks = paired_blocks()
    changed = getattr(blocks[name], column) * factor
    blocks[name] = dataclasses.replace(blocks[name], **{column: changed})
    return blocks


@pytest.mark.parametrize(
    ("gate", "name", "factor"),
    [
        ("v2.solver_repeats_itself", "repeat", 1.0 + 1e-12),
        ("v2.step_and_dry_depth_do_not_matter", "half_cfl", 1.1),
        ("v2.step_and_dry_depth_do_not_matter", "dry_5mm", 0.9),
        ("v2.fresh_members_agree", "verification", 0.4),
        ("v2.grid_factor_is_the_measured_one", "grid30", 1.3),
        ("v2.conditioning_keeps_coverage", "verification", 0.4),
    ],
)
def test_a_block_that_disagrees_is_noticed(
    repo_root: Path, tmp_path: Path, gate: str, name: str, factor: float
) -> None:
    blocks = _blocks_with(name, factor)
    if gate == "v2.conditioning_keeps_coverage":
        # the first transect as before, everything downstream far too early
        sound = paired_blocks()[name].arrival_s
        times = blocks[name].arrival_s.copy()
        times[:, 0] = sound[:, 0]
        blocks[name] = dataclasses.replace(blocks[name], arrival_s=times)
    _publish(tmp_path / "v2", library(640), blocks)
    assert gate in _broken(_judge(repo_root, tmp_path / "v2"))


def test_a_grid_that_does_not_resolve_arrival_is_noticed(repo_root: Path, tmp_path: Path) -> None:
    lib, blocks = library(640), _blocks_with("grid30", 1.3)
    grid = grid_sensitivity(lib.members, blocks["grid30"], lib.manifest.transect_ids)
    lib = Library(lib.manifest.model_copy(update={"grid": grid}), lib.members)
    _publish(tmp_path / "v2", lib, blocks)
    result = _judge(repo_root, tmp_path / "v2")
    check = next(c for c in result.checks if c.name == "v2.grid_resolves_arrival")
    assert check.failed and "rasuwagadhi-gyirong: median 0.2" in check.details


# -- G-mutate: the forecast itself ---------------------------------------------------------------


def _shift_rank(known: int, failed: int = 0) -> int:
    return (known + failed + 1) // 20 + 1


def test_an_off_by_one_in_the_rank_is_noticed(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(orderstats, "tail_rank", _shift_rank)
    _publish(tmp_path / "v2", library(640), paired_blocks())
    broken = _broken(_judge(repo_root, tmp_path / "v2"))
    assert {"v2.bounds_are_order_statistics", "v2.report_is_what_the_tables_say"} <= broken


def _published_with(copy: Path, **changes: Any) -> Any:
    """What `predict` would have to publish for one bound to be wrong."""
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    first = forecast.transect_arrivals[0]
    window = first.arrival_time_min.model_copy(update=changes)
    arrivals = [
        first.model_copy(update={"arrival_time_min": window}),
        *forecast.transect_arrivals[1:],
    ]
    return forecast.model_copy(update={"transect_arrivals": arrivals})


def test_a_zero_lower_bound_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M4-1. v0 published 0 minutes at Rasuwagadhi and every gate passed."""
    dead = _published_with(copy, low=0.0)
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: dead)
    broken = _broken(_judge(repo_root, copy))
    assert {"v2.bounds_are_order_statistics", "v2.bounds_are_possible"} <= broken


@pytest.mark.parametrize("missing", ["No model-error term.", "NOT r.avaflow", "Horizon:", "Prior"])
def test_a_forecast_that_leaves_something_unsaid_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    kept = [a for a in forecast.assumptions if missing not in a]
    assert len(kept) < len(forecast.assumptions)
    silent = forecast.model_copy(update={"assumptions": kept})
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: silent)
    assert "v2.forecast_says_what_it_is" in _broken(_judge(repo_root, copy))


# -- before launch -------------------------------------------------------------------------------


@pytest.fixture
def repo(repo_root: Path, tmp_path: Path) -> Path:
    shutil.copytree(repo_root / DESIGN_V2_DIR, tmp_path / DESIGN_V2_DIR)
    shutil.copytree(repo_root / "reports/runout", tmp_path / "reports/runout")
    return tmp_path


def test_filling_in_the_launch_record_is_the_only_edit_allowed(repo: Path) -> None:
    path = repo / DESIGN_V2_DIR / "PREREGISTRATION.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("| `SOLVER_VERSION` | `__________` |", "| `SOLVER_VERSION` | `0.4.0` |"),
        encoding="utf-8",
    )
    assert not _broken(_judge(repo, repo / DESIGN_V2_DIR))
    path.write_text(text.replace("in [0.02, 0.08]", "in [0.00, 0.08]"), encoding="utf-8")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.preregistration_unchanged"}


def test_rewritten_evidence_is_noticed(repo: Path) -> None:
    path = repo / "reports/runout/surrogate.pt"
    path.write_bytes(path.read_bytes() + b"\0")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.v020_evidence_unchanged"}


def test_a_design_edited_by_hand_is_noticed(repo: Path) -> None:
    path = repo / DESIGN_V2_DIR / "design.json"
    path.write_text(path.read_text(encoding="utf-8").replace("0.3", "0.2"), encoding="utf-8")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.design_matches_code"}
