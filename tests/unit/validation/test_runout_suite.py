"""`validate-runout` must fail loudly on the things it exists to catch."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from serac.models.runout.ensemble import EnsembleDesign, design_from_payload, write_frozen
from serac.models.runout.langtang import render
from serac.models.runout.params import SOLVER_VERSION, SUPERSEDED_SOLVER_VERSIONS
from serac.validation.result import EXIT_CRITERION_UNMET, EXIT_ERROR, SuiteResult
from serac.validation.runout import ALLOWED_VOCABULARY, run_suite


def _design() -> EnsembleDesign:
    return EnsembleDesign(
        n_members=8,
        seed=3,
        resolutions=((30.0, 8),),
        settings_template={"cfl": 0.45, "max_time_s": 600.0},
    )


def _metrics(**overrides: Any) -> dict[str, Any]:
    """The flags say "pass" throughout. The suite works out the verdicts from the numbers."""
    base: dict[str, Any] = {
        "solver": {"name": "serac-swe-voellmy", "version": SOLVER_VERSION},
        "inundation": {
            "threshold_m": 1.0,
            "median_iou": 0.81,
            "members_scored": 35,
            "gate_pass": True,
        },
        "arrival_mae_worst_s": 42.0,
        "arrival_gate_pass": True,
        "latency": {"p95_s": 0.02, "gate_pass": True, "device": "cpu"},
        "coverage": _coverage(),
        "transects": {
            "rasuwagadhi-gyirong": {"reached_members": 3, "arrival_mae_s": 42.0},
            "syabrubesi": {"reached_members": 0, "arrival_mae_s": None},
        },
        "split": {"train": ["a", "b"], "val": ["c"], "test": ["d"]},
    }
    base.update(overrides)
    return base


def _coverage(**overrides: Any) -> dict[str, Any]:
    return {
        "max_depth_5_95": 0.9,
        "wet_bins_scored": 1934,
        "arrival_5_95": 0.9,
        "depth_gate_pass": True,
        "arrival_gate_pass": True,
        "max_depth_miss_rates": {"below_low": 0.05, "above_high": 0.05},
        "arrival_miss_rates": {"below_low": 0.05, "above_high": 0.05},
        **overrides,
    }


def _summary(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "n_valid": 210,
        "n_members_recorded": 230,
        "n_flagged_but_retained": 180,
        "bytes_on_disk": 1000,
        "bytes_cap": 3 * 1024**3,
        "bytes_within_cap": True,
        "frozen_solver_version": SOLVER_VERSION,
    }
    base.update(overrides)
    return base


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository laid out well enough for the suite to pass, so tests can break one thing."""
    reports = tmp_path / "reports" / "runout"
    reports.mkdir(parents=True)
    write_frozen(_design(), reports, "sized against the measured per-member cost")
    (reports / "surrogate_metrics.json").write_text(json.dumps(_metrics()), encoding="utf-8")
    (reports / "ensemble_summary.json").write_text(json.dumps(_summary()), encoding="utf-8")
    (reports / "ensemble_index.jsonl").write_text("", encoding="utf-8")
    (reports / "langtang_sanity.md").write_text(
        "# Langtang\n\nNOT r.avaflow. This is a comparison, not an adjustment. "
        "Frozen design hash `abc`.\n",
        encoding="utf-8",
    )
    (tmp_path / "reports" / "MODEL_CARD_runout.md").write_text(
        f"NOT r.avaflow; cross-validation outstanding. serac-swe-voellmy v{SOLVER_VERSION}.\n",
        encoding="utf-8",
    )
    return tmp_path


def _check(result: Any, name: str) -> Any:
    return next(c for c in result.checks if c.name == name)


def test_a_well_formed_repository_passes(repo: Path) -> None:
    result = run_suite(repo, reports_dir=repo / "reports" / "runout")
    assert result.passed, [c.name for c in result.checks if c.failed]


def test_a_changed_design_hash_fails_the_gate(repo: Path) -> None:
    """The whole point of freezing: the recomputed hash must match what is written down."""
    reports = repo / "reports" / "runout"
    payload = json.loads((reports / "ensemble_design.json").read_text(encoding="utf-8"))
    payload["dimensions"][0]["high"] = 9.9e8  # a bound moved after the freeze
    (reports / "ensemble_design.json").write_text(json.dumps(payload), encoding="utf-8")

    result = run_suite(repo, reports_dir=reports)

    assert not result.passed
    assert _check(result, "frozen_design_hash_matches").failed


def test_a_changed_solver_version_fails_the_gate(repo: Path) -> None:
    reports = repo / "reports" / "runout"
    payload = json.loads((reports / "ensemble_design.json").read_text(encoding="utf-8"))
    payload["solver_version"] = "9.9.9"
    (reports / "ensemble_design.json").write_text(json.dumps(payload), encoding="utf-8")

    result = run_suite(repo, reports_dir=reports)

    assert _check(result, "frozen_solver_version_matches").failed


def _freeze_as(repo: Path, version: str) -> Path:
    """Make the fixture's ensemble one that `version` froze: consistent, but not current."""
    reports = repo / "reports" / "runout"
    path = reports / "ensemble_design.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    old_hash = design_from_payload(payload).design_hash
    payload["solver_version"] = version
    path.write_text(json.dumps(payload), encoding="utf-8")
    frozen = reports / "ENSEMBLE_FROZEN.md"
    frozen.write_text(
        frozen.read_text(encoding="utf-8")
        .replace(old_hash, design_from_payload(payload).design_hash)
        .replace(SOLVER_VERSION, version),
        encoding="utf-8",
    )
    (reports / "ensemble_summary.json").write_text(
        json.dumps(_summary(frozen_solver_version=version)), encoding="utf-8"
    )
    for name in ("langtang_sanity.md", "../MODEL_CARD_runout.md"):
        doc = reports / name
        doc.write_text(
            doc.read_text(encoding="utf-8") + f"\nSUPERSEDED: the ensemble is v{version}.\n",
            encoding="utf-8",
        )
    return reports


def test_a_superseded_ensemble_is_an_unmet_criterion_not_a_pass(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its hash still verifies and its results are labelled, and the suite is still red."""
    monkeypatch.setitem(SUPERSEDED_SOLVER_VERSIONS, "0.0.9", "A written-down defect.")

    result = run_suite(repo, reports_dir=_freeze_as(repo, "0.0.9"))

    assert _check(result, "frozen_design_hash_matches").ok
    assert _check(result, "superseded_results_are_labelled").ok
    assert not result.passed
    assert result.unmet_criteria == [
        "frozen_solver_version_matches",
        "ensemble_solver_version_matches",
    ]
    assert result.exit_code == EXIT_CRITERION_UNMET
    assert "A written-down defect." in _check(result, "frozen_solver_version_matches").details


def test_a_surrogate_of_a_superseded_solver_is_an_unmet_criterion(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Like the ensemble it learned from: nothing is broken, and there is no current one."""
    monkeypatch.setitem(SUPERSEDED_SOLVER_VERSIONS, "0.0.9", "A written-down defect.")
    reports = repo / "reports" / "runout"
    metrics = _metrics(solver={"name": "serac-swe-voellmy", "version": "0.0.9"})
    (reports / "surrogate_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    result = run_suite(repo, reports_dir=reports)

    assert result.unmet_criteria == ["surrogate_solver_version_matches"]
    assert result.exit_code == EXIT_CRITERION_UNMET


def test_an_unexplained_solver_mismatch_is_an_error(repo: Path) -> None:
    """Only a version whose defect is written down may be reported as merely unmet."""
    result = run_suite(repo, reports_dir=_freeze_as(repo, "0.0.9"))

    assert result.exit_code == EXIT_ERROR


@pytest.mark.parametrize("report", ["langtang_sanity.md", "SUMMARY.md", "CASCADE_V0.md"])
def test_superseded_results_that_do_not_say_so_fail_the_gate(
    repo: Path, monkeypatch: pytest.MonkeyPatch, report: str
) -> None:
    """`CASCADE_V0.md` tabulated v0.2.0 breach peaks, named v0.2.0, and never said it was wrong."""
    monkeypatch.setitem(SUPERSEDED_SOLVER_VERSIONS, "0.0.9", "A written-down defect.")
    reports = _freeze_as(repo, "0.0.9")
    (reports / report).write_text(
        "NOT r.avaflow. This is a comparison, not an adjustment. Design hash `abc`, v0.0.9.\n",
        encoding="utf-8",
    )

    result = run_suite(repo, reports_dir=reports)

    labelled = _check(result, "superseded_results_are_labelled")
    assert labelled.failed
    assert f"{report} (no SUPERSEDED notice)" in labelled.details
    assert result.exit_code == EXIT_ERROR


def test_the_disclaimer_is_read_from_what_a_forecast_would_state(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It used to compare two constants, one of which forecasts had stopped carrying."""
    name = "forecast_assumptions_disclaim_ravaflow"
    reports = repo / "reports" / "runout"
    (reports / "surrogate_metrics.json").write_text(
        json.dumps(_metrics(solver={"name": "serac-swe-voellmy", "version": "0.2.0"})),
        encoding="utf-8",
    )
    passing = _check(run_suite(repo, reports_dir=reports), name)
    assert passing.ok and "v0.2.0" in passing.details

    module = "serac.models.runout.assumptions"
    monkeypatch.setattr(f"{module}.superseded_notice", lambda version: None)
    assert "SUPERSEDED" in _check(run_suite(repo, reports_dir=reports), name).details

    monkeypatch.setattr(f"{module}.not_ravaflow", lambda version: "r.avaflow")
    assert _check(run_suite(repo, reports_dir=reports), name).failed


def test_the_suite_never_opens_a_checkpoint(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`serac validate all` hung for good on macOS when it did: LightGBM has run by then, and its
    OpenMP runtime and torch's do not coexist. Tests pin one thread, so they cannot show the hang.
    """

    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("validate-runout must not run torch")

    monkeypatch.setattr("torch.load", refuse)
    result = run_suite(repo_root)
    assert _check(result, "forecast_assumptions_disclaim_ravaflow").ok


def test_metrics_that_name_no_solver_leave_the_disclaimer_unchecked(repo: Path) -> None:
    result = _suite_with(repo, solver={})
    check = _check(result, "forecast_assumptions_disclaim_ravaflow")
    assert not check.ok
    assert check.severity == "warning"
    assert _check(result, "surrogate_solver_version_matches").severity == "error"
    assert result.exit_code == EXIT_ERROR


@pytest.mark.parametrize("word", ["calibrated", "tuning", "best-fit", "fitted to"])
def test_calibration_language_in_a_report_fails_the_gate(repo: Path, word: str) -> None:
    """The Langtang comparison must not be describable as calibration."""
    reports = repo / "reports" / "runout"
    path = reports / "langtang_sanity.md"
    path.write_text(
        path.read_text(encoding="utf-8") + f"\nThe member was {word} the timings.\n",
        encoding="utf-8",
    )

    result = run_suite(repo, reports_dir=reports)

    assert not result.passed
    assert _check(result, "no_calibration_language").failed


def test_a_report_without_the_disclaimer_fails_the_gate(repo: Path) -> None:
    reports = repo / "reports" / "runout"
    (reports / "extra_report.md").write_text(
        "# Something\n\nNo disclaimer here.\n", encoding="utf-8"
    )

    result = run_suite(repo, reports_dir=reports)

    assert _check(result, "reports_disclaim_ravaflow").failed


def test_a_model_card_without_the_disclaimer_fails_the_gate(repo: Path) -> None:
    (repo / "reports" / "MODEL_CARD_runout.md").write_text(
        "Nothing to declare.\n", encoding="utf-8"
    )

    result = run_suite(repo, reports_dir=repo / "reports" / "runout")

    assert _check(result, "model_card_disclaims_ravaflow").failed


def test_overlapping_splits_fail_the_gate(repo: Path) -> None:
    """A run_id in two splits is leakage, and the suite must not take the metrics' word for it."""
    reports = repo / "reports" / "runout"
    metrics = _metrics(split={"train": ["a", "b"], "val": ["b"], "test": ["d"]})
    (reports / "surrogate_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    result = run_suite(repo, reports_dir=reports)

    assert _check(result, "splits_disjoint_by_run_id").failed


def _suite_with(repo: Path, **overrides: Any) -> Any:
    reports = repo / "reports" / "runout"
    (reports / "surrogate_metrics.json").write_text(
        json.dumps(_metrics(**overrides)), encoding="utf-8"
    )
    return run_suite(repo, reports_dir=reports)


def _transect(mae: float | None) -> dict[str, Any]:
    return {"rasuwagadhi-gyirong": {"arrival_mae_s": mae, "arrival_gate_pass": True}}


MISSED: list[tuple[dict[str, Any], str]] = [
    ({"inundation": {"median_iou": 0.4, "threshold_m": 1.0, "gate_pass": True}},
     "inundation_iou_gate"),
    ({"transects": _transect(400.0), "arrival_mae_worst_s": 42.0, "arrival_gate_pass": True},
     "arrival_time_mae_gate"),
    ({"transects": _transect(None), "arrival_gate_pass": True}, "arrival_time_mae_gate"),
    ({"latency": {"p95_s": 9.0, "gate_pass": True}}, "inference_latency_gate"),
    ({"coverage": _coverage(max_depth_5_95=0.99, depth_gate_pass=True)},
     "depth_interval_coverage"),
    ({"coverage": _coverage(arrival_5_95=0.79, arrival_gate_pass=True)},
     "arrival_interval_coverage"),
]  # fmt: skip


@pytest.mark.parametrize(("overrides", "check"), MISSED)
def test_a_missed_gate_fails_whatever_the_file_says_about_it(
    repo: Path, overrides: dict[str, Any], check: str
) -> None:
    """AG-5: the suite read `gate_pass: true` out of the file it was supposed to be judging."""
    result = _suite_with(repo, **overrides)

    assert _check(result, check).failed
    assert not result.passed


@pytest.mark.parametrize("value", [None, float("nan"), "0.99", True])
def test_a_number_that_is_not_one_fails_the_gate(repo: Path, value: Any) -> None:
    result = _suite_with(repo, inundation={"median_iou": value, "gate_pass": True})
    assert _check(result, "inundation_iou_gate").failed


def test_a_surrogate_of_an_unexplained_solver_is_an_error(repo: Path) -> None:
    """AG-5: nothing compared the surrogate's solver with the one in the tree."""
    name = "surrogate_solver_version_matches"
    assert _check(run_suite(repo, reports_dir=repo / "reports" / "runout"), name).ok
    assert _suite_with(repo, solver={"version": "9.9.9"}).exit_code == EXIT_ERROR
    assert _suite_with(repo, solver={}).exit_code == EXIT_ERROR


@pytest.mark.parametrize(
    "rates",
    [None, {"below_low": 0.0, "above_high": 0.08}, {"below_low": 0.05, "above_high": 0.2}],
    ids=["not recorded", "a dead lower bound", "a loose upper bound"],
)
def test_m4_1_each_side_of_an_interval_is_judged_on_its_own(
    repo: Path, rates: dict[str, float] | None
) -> None:
    """A lower bound of 0 m is never missed. Two-sided coverage of 0.914 passed with it."""
    result = _suite_with(repo, coverage=_coverage(max_depth_miss_rates=rates))
    assert _check(result, "depth_interval_coverage").ok
    assert "each_side_of_the_intervals_is_missed_as_stated" in result.unmet_criteria


def test_the_committed_surrogate_is_reported_for_what_it_is(repo_root: Path) -> None:
    unmet = run_suite(repo_root).unmet_criteria
    assert {
        "surrogate_solver_version_matches",
        "arrival_interval_coverage",
        "each_side_of_the_intervals_is_missed_as_stated",
    } <= set(unmet)


def test_too_few_valid_members_fails_the_gate(repo: Path) -> None:
    reports = repo / "reports" / "runout"
    (reports / "ensemble_summary.json").write_text(
        json.dumps(_summary(n_valid=17)), encoding="utf-8"
    )

    result = run_suite(repo, reports_dir=reports)

    assert _check(result, "ensemble_has_enough_valid_members").failed
    assert "17" in _check(result, "ensemble_has_enough_valid_members").details


def test_missing_inputs_warn_rather_than_pass_silently(tmp_path: Path) -> None:
    """A fresh clone with no ensemble must say so, not quietly report success."""
    reports = tmp_path / "reports" / "runout"
    reports.mkdir(parents=True)
    (tmp_path / "reports" / "MODEL_CARD_runout.md").write_text("NOT r.avaflow\n", encoding="utf-8")

    result = run_suite(tmp_path, reports_dir=reports)

    names = {c.name: c for c in result.checks}
    assert not names["ensemble_frozen_present"].ok
    assert not names["surrogate_metrics_present"].ok
    assert names["ensemble_frozen_present"].severity == "warning"
    assert names["langtang_sanity_present"].failed, (
        "a missing comparison is an error, not a warning"
    )


def test_a_model_card_naming_a_stale_solver_version_fails_the_gate(repo: Path) -> None:
    """The card credited v0.1.0 through the bump to v0.2.0, and the gate passed anyway.

    It only ever grepped for the disclaimer, so a card describing a different solver satisfied
    it. A model card that names the wrong version is documenting a different model.
    """
    (repo / "reports" / "MODEL_CARD_runout.md").write_text(
        "NOT r.avaflow. Simulator: serac-swe-voellmy v0.1.0.\n", encoding="utf-8"
    )

    result = run_suite(repo, reports_dir=repo / "reports" / "runout")

    assert _check(result, "model_card_names_the_current_solver_version").failed


def _page_says(repo: Path, name: str, sentence: str) -> SuiteResult:
    reports = repo / "reports" / "runout"
    (reports / name).write_text(f"NOT r.avaflow\n\n{sentence}\n", encoding="utf-8")
    return run_suite(repo, reports_dir=reports)


def test_the_owner_allowed_the_words_in_three_pages_and_no_more() -> None:
    """Q25, answered on 1 January 2027. Another page or word needs the owner again."""
    words = {"calibrat", "calibration", "tuned", "fitted"}
    assert {name: set(allowed) for name, allowed in ALLOWED_VOCABULARY.items()} == {
        "MEASURED_FLOWS.md": words,
        "MEASURED_FLOWS_PLAN.md": words,
        "MEASURED_FLOWS_TABLES.md": words,
    }


@pytest.mark.parametrize("name", sorted(ALLOWED_VOCABULARY))
def test_a_page_the_owner_allowed_may_say_fitted_and_the_suite_says_so(
    repo: Path, name: str
) -> None:
    check = _check(
        _page_says(repo, name, "Friction was fitted, not tuned; no calibration."),
        "no_calibration_language",
    )
    assert not check.failed
    assert f"{name}: 'fitted'" in check.details
    assert "allowed by the owner (Q25)" in check.details


@pytest.mark.parametrize(
    ("name", "sentence"),
    [
        ("MEASURED_FLOWS_2.md", "Friction was fitted."),
        ("MEASURED_FLOWS.md", "This is the best fit."),
        ("MEASURED_FLOWS.md", "It was matched to the arrivals."),
    ],
)
def test_the_allowance_reaches_no_other_page_and_no_other_word(
    repo: Path, name: str, sentence: str
) -> None:
    assert _check(_page_says(repo, name, sentence), "no_calibration_language").failed


def test_calibration_language_in_the_model_card_fails_the_gate(repo: Path) -> None:
    """The vocabulary grep covers the model card, not only `reports/runout/*.md`."""
    card = repo / "reports" / "MODEL_CARD_runout.md"
    card.write_text(
        card.read_text(encoding="utf-8") + "\nThe parameters fitted the observed arrivals.\n",
        encoding="utf-8",
    )

    result = run_suite(repo, reports_dir=repo / "reports" / "runout")

    assert _check(result, "no_calibration_language").failed


@pytest.mark.parametrize("word", ["fitted", "fit to", "matched to"])
def test_bare_fitting_vocabulary_is_caught(repo: Path, word: str) -> None:
    """Mutation check: a list holding only `fitted to` let `parameters fitted the arrivals` past."""
    path = repo / "reports" / "runout" / "langtang_sanity.md"
    path.write_text(
        path.read_text(encoding="utf-8") + f"\nThe parameters {word} the observed arrivals.\n",
        encoding="utf-8",
    )

    result = run_suite(repo, reports_dir=repo / "reports" / "runout")

    assert _check(result, "no_calibration_language").failed


def test_a_missing_frozen_solver_version_fails_the_gate(repo: Path) -> None:
    """A *missing* version used to satisfy the version gate, because `None` was allowed."""
    reports = repo / "reports" / "runout"
    summary = _summary()
    del summary["frozen_solver_version"]
    (reports / "ensemble_summary.json").write_text(json.dumps(summary), encoding="utf-8")

    result = run_suite(repo, reports_dir=reports)

    assert _check(result, "ensemble_solver_version_matches").failed


# -- the comparison targets must be the event record's ----------------------------------------
#
# M4 used to hold four transect timings as a literal in its own source, two of which the event
# record explicitly refuses (no retrievable source states them) and one of which is a stage-rise
# window rather than an arrival. Nothing in the suite could see that, because nothing compared
# the artifact with the record. These two gates do.


@pytest.fixture
def repo_with_record(repo: Path, repo_root: Path) -> Path:
    """The passing repository plus the committed event record and its committed comparison.

    The comparison is made to state this repository's own design, as it would after a run here.
    """
    events = repo / "data" / "events"
    events.mkdir(parents=True)
    shutil.copy(repo_root / "data" / "events" / "langtang-lhende-2026.json", events)
    payload = json.loads(
        (repo_root / "reports" / "runout" / "langtang_sanity.json").read_text(encoding="utf-8")
    )
    payload["frozen_design_hash"] = _design().design_hash
    payload["frozen_solver_version"] = payload["solver"]["version"] = SOLVER_VERSION
    _write_comparison(repo, payload)
    return repo


def _write_comparison(repo: Path, payload: dict[str, Any]) -> None:
    reports = repo / "reports" / "runout"
    (reports / "langtang_sanity.json").write_text(json.dumps(payload), encoding="utf-8")
    (reports / "langtang_sanity.md").write_text(render(payload), encoding="utf-8")


def test_a_comparison_that_matches_its_record_passes(repo_with_record: Path) -> None:
    result = run_suite(repo_with_record, reports_dir=repo_with_record / "reports" / "runout")

    assert _check(result, "langtang_targets_come_from_the_event_record").ok
    assert _check(result, "langtang_sanity_md_renders_from_its_json").ok
    assert _check(result, "langtang_sanity_is_of_the_frozen_ensemble").ok
    assert result.passed, [c.name for c in result.checks if c.failed]


@pytest.mark.parametrize("wrong", ["version", "solver_block", "hash", "members"])
def test_a_comparison_of_another_ensemble_fails_the_gate(
    repo_with_record: Path, wrong: str
) -> None:
    """Rendered again, so the prose agrees with the payload: only the ensemble can tell."""
    reports = repo_with_record / "reports" / "runout"
    payload = json.loads((reports / "langtang_sanity.json").read_text(encoding="utf-8"))
    if wrong == "version":
        payload["frozen_solver_version"] = payload["solver"]["version"] = "0.3.0"
    elif wrong == "solver_block":
        payload["solver"]["version"] = "0.3.0"
    elif wrong == "hash":
        payload["frozen_design_hash"] = "0" * 64
    else:
        (reports / "ensemble_index.jsonl").write_text(
            json.dumps({"index": 0, "valid": True, "solver_version": "0.3.0"}) + "\n",
            encoding="utf-8",
        )
    _write_comparison(repo_with_record, payload)

    result = run_suite(repo_with_record, reports_dir=reports)

    assert _check(result, "langtang_sanity_md_renders_from_its_json").ok
    assert _check(result, "langtang_sanity_is_of_the_frozen_ensemble").failed
    assert result.exit_code == EXIT_ERROR


def test_a_target_the_record_refuses_fails_the_gate(repo_with_record: Path) -> None:
    """The original defect: ~7.5 min at Rasuwagadhi, which the record records as unattributed."""
    reports = repo_with_record / "reports" / "runout"
    payload = json.loads((reports / "langtang_sanity.json").read_text(encoding="utf-8"))
    payload["transect_targets"].append(
        {
            "transect_id": "rasuwagadhi-gyirong",
            "is_comparison_target": True,
            "arrival_low_min": 7.5,
            "arrival_high_min": 7.5,
            "arrival_best_min": None,
            "arrival_unit": "min",
            "arrival_source_refs": ["kp-2026-08-27-what-happened"],
            "arrival_notes": None,
            "absent_reason": None,
            "other_observations": [],
        }
    )
    (reports / "langtang_sanity.json").write_text(json.dumps(payload), encoding="utf-8")

    result = run_suite(repo_with_record, reports_dir=reports)

    assert not result.passed
    failed = _check(result, "langtang_targets_come_from_the_event_record")
    assert failed.failed
    assert "rasuwagadhi-gyirong" in failed.details


def test_prose_that_drifts_from_the_artifact_fails_the_gate(repo_with_record: Path) -> None:
    """The write-up is a pure function of the payload, so any hand-edit is caught."""
    path = repo_with_record / "reports" / "runout" / "langtang_sanity.md"
    path.write_text(
        path.read_text(encoding="utf-8")
        + "\nThe four timings above are press-attributed figures.\n",
        encoding="utf-8",
    )

    result = run_suite(repo_with_record, reports_dir=repo_with_record / "reports" / "runout")

    assert not result.passed
    assert _check(result, "langtang_sanity_md_renders_from_its_json").failed


def test_an_artifact_in_the_old_shape_fails_the_gate(repo_with_record: Path) -> None:
    """An artifact with no `transect_targets` block cannot show where its figures came from."""
    reports = repo_with_record / "reports" / "runout"
    payload = json.loads((reports / "langtang_sanity.json").read_text(encoding="utf-8"))
    payload.pop("transect_targets")
    payload["public_timings_min"] = {"rasuwagadhi-gyirong": 7.5, "syabrubesi": 13.5}
    (reports / "langtang_sanity.json").write_text(json.dumps(payload), encoding="utf-8")

    result = run_suite(repo_with_record, reports_dir=reports)

    assert _check(result, "langtang_targets_come_from_the_event_record").failed


def test_a_repository_without_the_event_record_warns_rather_than_passing(repo: Path) -> None:
    """No record means nothing to check the comparison against, and the suite must say so."""
    result = run_suite(repo, reports_dir=repo / "reports" / "runout")

    warning = _check(result, "langtang_event_record_present")
    assert not warning.ok
    assert warning.severity == "warning"


@pytest.mark.parametrize(
    ("path", "value", "gate"),
    [
        (("inundation", "median_iou"), 0.01, "inundation_iou_gate"),
        (("arrival_mae_worst_s",), 99999.0, "arrival_time_mae_gate"),
        (("transects",), {"t": {"arrival_mae_s": 400.0}}, "arrival_time_mae_gate"),
        (("latency", "p95_s"), 500.0, "inference_latency_gate"),
        (("coverage", "max_depth_5_95"), 0.02, "depth_interval_coverage"),
        (("inundation", "median_iou"), None, "inundation_iou_gate"),
        (("latency", "p95_s"), "fast", "inference_latency_gate"),
        (("coverage", "depth_gate_pass"), False, "depth_interval_coverage"),
        (("solver", "version"), "0.0.1", "surrogate_solver_version_matches"),
        # The evidence behind the number: another depth, no members, no transects, not a number.
        (("inundation", "threshold_m"), 0.01, "inundation_iou_gate"),
        (("inundation", "threshold_m"), None, "inundation_iou_gate"),
        (("inundation", "members_scored"), 0, "inundation_iou_gate"),
        (("inundation", "members_scored"), None, "inundation_iou_gate"),
        (("transects",), {}, "arrival_time_mae_gate"),
        (("transects",), None, "arrival_time_mae_gate"),
        (("transects", "rasuwagadhi-gyirong", "arrival_mae_s"), None, "arrival_time_mae_gate"),
        (("transects", "rasuwagadhi-gyirong", "arrival_mae_s"), "99999", "arrival_time_mae_gate"),
        (("transects", "rasuwagadhi-gyirong", "arrival_mae_s"), 30.0, "arrival_time_mae_gate"),
        (("transects", "syabrubesi", "reached_members"), 2, "arrival_time_mae_gate"),
        (("arrival_mae_worst_s",), 40.0, "arrival_time_mae_gate"),
        (("coverage", "wet_bins_scored"), 0, "depth_interval_coverage"),
    ],
)
def test_a_gate_judges_the_number_not_the_flag_beside_it(
    repo: Path, path: tuple[str, ...], value: Any, gate: str
) -> None:
    """Every `gate_pass` stays true here: a suite that reads the flags calls all of these a pass."""
    metrics = _metrics()
    block = metrics
    for key in path[:-1]:
        block = block[key]
    block[path[-1]] = value
    reports = repo / "reports" / "runout"
    (reports / "surrogate_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    assert _check(run_suite(repo, reports_dir=reports), gate).failed
