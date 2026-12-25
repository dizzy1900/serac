"""`validate-watch`, exercised on throwaway git repositories built inside the test.

The ancestry check is the one that matters, so it is tested against real `git` history rather
than against a mock: a repo where the pre-registration lands first must pass, and a repo where
it lands afterwards or is edited afterwards must fail.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from serac.validation.result import Severity, Suite
from serac.validation.watch import (
    BACKTEST_JSON,
    BACKTEST_MD,
    LANGTANG_MD,
    MODEL_CARD,
    PREREGISTRATION_PATH,
    PREREGISTRATION_V2_PATH,
    V2_BACKTEST_JSON,
    check_no_failure_date_anywhere,
    run_suite,
)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _write(repo: Path, relative: str, text: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


BACKTEST_PAYLOAD = {
    "summary": {
        "n_steps": 3,
        "n_units_total": 5,
        "reached_watch": True,
        "lead_time_days_to_first_watch": 61.0,
        "concurrent_other_watch_units_at_first_watch": 2,
        "median_watch_units_per_step": 1.0,
        "steps_by_target_tier": {"quiet": 1, "elevated": 1, "watch": 1},
        "disclaimer": (
            "The tier is ordinal. It is not a calibrated failure probability and it is never a "
            "prediction of a failure date."
        ),
    },
    "steps": [
        {"step": "2020-11-01", "target_tier": "quiet", "target_reason": None},
        {"step": "2020-12-01", "target_tier": "elevated", "target_reason": None},
        {"step": "2021-01-01", "target_tier": "watch", "target_reason": None},
    ],
}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "test")
    _write(root, "data/manifest.jsonl", "")
    _write(
        root,
        MODEL_CARD,
        "not a time-of-failure predictor\ndecorrelation layover brittle monsoon\n"
        "The segmentation is not `r.slopeunits`; the tracker is not autoRIFT and its numbers "
        "are not comparable with ITS_LIVE.\n"
        "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n"
        "The v1 results are superseded; see PREREGISTRATION_v2.md.\n",
    )
    _write(
        root,
        LANGTANG_MD,
        "## We could not have seen it\n\n## There was no precursor\n"
        "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n",
    )
    _write(root, BACKTEST_MD, "backtest\nMIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n")
    _write(root, "tests/unit/watch/test_no_hindsight.py", "x\n")
    _write(
        root,
        "tests/unit/watch/test_anomaly.py",
        "def test_appending_future_samples_then_truncating_leaves_scores_identical():\n    pass\n",
    )
    _write(
        root,
        "tests/unit/watch/test_aggregate.py",
        "def test_a_cube_built_from_a_truncated_stack_is_the_start_of_the_full_cube():\n    pass\n",
    )
    _write(
        root,
        "reports/watch/track_selection_x.json",
        json.dumps(
            {"aoi_id": "x", "selected_path": 56, "rule_sha256": "a" * 64, "selected_reason": "r"}
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "scaffold")
    return root


def _commit_prereg(repo: Path, text: str = "thresholds 2.0 / 3.0\n") -> None:
    _write(repo, PREREGISTRATION_PATH, text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "prereg")


V2_TEXT = (
    "Written after the v1 outcomes were known. The v1 reports are superseded.\n\n"
    "Registered track: `chamoli-rishiganga` path **129**\n"
    "Registered track: `lhende-khola-trishuli` path **121**\n"
)


def _v2_payload(path_number: int | None) -> str:
    payload = json.loads(json.dumps(BACKTEST_PAYLOAD))
    payload["summary"] |= {"aoi_id": "chamoli-rishiganga", "path_number": path_number}
    return json.dumps(payload)


def _commit_backtest(repo: Path, *, v2_text: str | None = V2_TEXT) -> None:
    """The v1 backtest and then, as in the real history, the document that supersedes it."""
    _write(repo, BACKTEST_JSON, json.dumps(BACKTEST_PAYLOAD, indent=1))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "backtest")
    if v2_text is not None:
        _commit_v2(repo, v2_text)


def _commit_v2(repo: Path, text: str = V2_TEXT) -> None:
    _write(repo, PREREGISTRATION_V2_PATH, text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "v2 rules")


def _named(result: object, name: str) -> object:
    return next(c for c in result.checks if c.name == name)  # type: ignore[attr-defined]


def test_the_suite_passes_when_the_preregistration_lands_first(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert _named(result, "preregistration_precedes_backtest").ok  # type: ignore[attr-defined]
    assert _named(result, "preregistration_unmodified_after_commit").ok  # type: ignore[attr-defined]
    assert result.passed, [c.name for c in result.checks if c.failed]


def test_the_suite_fails_when_the_preregistration_lands_after_the_backtest(repo: Path) -> None:
    _commit_backtest(repo)
    _commit_prereg(repo)
    result = run_suite(repo)
    assert not _named(result, "preregistration_precedes_backtest").ok  # type: ignore[attr-defined]
    assert not result.passed


def test_the_suite_fails_when_the_preregistration_is_edited_after_the_backtest(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    _commit_prereg(repo, "thresholds 1.0 / 1.5 (edited to fit the result)\n")
    result = run_suite(repo)
    assert not _named(result, "preregistration_unmodified_after_commit").ok  # type: ignore[attr-defined]
    assert not result.passed


def test_the_suite_fails_when_the_backtest_and_preregistration_share_a_commit(repo: Path) -> None:
    """Landing both together proves nothing about which came first."""
    _write(repo, PREREGISTRATION_PATH, "thresholds\n")
    _write(repo, BACKTEST_JSON, json.dumps(BACKTEST_PAYLOAD))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "both at once")
    result = run_suite(repo)
    assert not _named(result, "preregistration_precedes_backtest").ok  # type: ignore[attr-defined]


def test_the_suite_fails_without_a_langtang_writeup(repo: Path) -> None:
    (repo / LANGTANG_MD).unlink()
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(result, "langtang_result_written").ok  # type: ignore[attr-defined]


def test_the_suite_fails_when_langtang_does_not_separate_the_two_negatives(repo: Path) -> None:
    _write(repo, LANGTANG_MD, "Nothing was found.\n")
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(  # type: ignore[attr-defined]
        result, "langtang_separates_observability_from_absence_of_precursor"
    ).ok


def test_the_suite_fails_when_a_step_reports_a_reason_but_a_measurable_tier(repo: Path) -> None:
    payload = json.loads(json.dumps(BACKTEST_PAYLOAD))
    payload["steps"][0]["target_reason"] = "low_coherence"
    payload["steps"][0]["target_tier"] = "quiet"
    _commit_prereg(repo)
    _write(repo, BACKTEST_JSON, json.dumps(payload))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "backtest")
    result = run_suite(repo)
    assert not _named(result, "insufficient_data_honoured").ok  # type: ignore[attr-defined]


def test_the_suite_fails_without_the_model_card_disclaimer(repo: Path) -> None:
    _write(repo, MODEL_CARD, "a model card with no disclaimer\n")
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(result, "model_card_disclaimer_present").ok  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "offender",
    ["failure_date", "days_to_failure", "failure_probability", "predicted_failure_window"],
)
def test_a_predicted_date_or_probability_field_fails_the_gate(
    tmp_path: Path, offender: str
) -> None:
    (tmp_path / "reports" / "watch").mkdir(parents=True)
    (tmp_path / "reports" / "watch" / "x.json").write_text(
        json.dumps({offender: "2021-02-07"}), encoding="utf-8"
    )
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert not suite.checks[0].ok
    assert offender in suite.checks[0].details


def test_recording_the_observed_time_of_a_past_event_is_allowed(tmp_path: Path) -> None:
    """`failure_time_utc` is a fact about history, not a prediction, and must not trip the gate."""
    (tmp_path / "reports" / "watch").mkdir(parents=True)
    (tmp_path / "reports" / "watch" / "x.json").write_text(
        json.dumps({"failure_time_utc": "2021-02-07T04:51:00Z"}), encoding="utf-8"
    )
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert suite.checks[0].ok


# -- negative labels ------------------------------------------------------------------------


def test_a_deleted_method_disclaimer_fails_the_gate(tmp_path: Path) -> None:
    """The `NOT r.slopeunits` / `NOT autoRIFT` labels are checked, not trusted."""
    from serac.validation.watch import check_negative_labels

    card = tmp_path / MODEL_CARD
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_text(
        "Delineated by an aspect-elevation segmentation. Tracking by NCC.\n", encoding="utf-8"
    )
    suite = Suite("watch", tmp_path)
    check_negative_labels(suite, tmp_path)
    assert all(not c.ok for c in suite.checks)


def test_a_disclaimer_flipped_into_a_positive_claim_fails_the_gate(tmp_path: Path) -> None:
    """Mentioning the method without negating it is the failure mode that matters."""
    from serac.validation.watch import check_negative_labels

    card = tmp_path / MODEL_CARD
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_text(
        "Slope units follow r.slopeunits half-basins. Displacements come from autoRIFT and are "
        "comparable with ITS_LIVE.\n",
        encoding="utf-8",
    )
    suite = Suite("watch", tmp_path)
    check_negative_labels(suite, tmp_path)
    assert all(not c.ok for c in suite.checks), [c.details for c in suite.checks]


def test_properly_negated_disclaimers_pass(tmp_path: Path) -> None:
    from serac.validation.watch import check_negative_labels

    card = tmp_path / MODEL_CARD
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_text(
        "The segmentation is **Not `r.slopeunits`** and not a half-basin delineation. The "
        "tracker is not autoRIFT and its numbers are not comparable with ITS_LIVE.\n",
        encoding="utf-8",
    )
    suite = Suite("watch", tmp_path)
    check_negative_labels(suite, tmp_path)
    assert all(c.ok for c in suite.checks), [c.details for c in suite.checks]


def test_negation_near_looks_only_backwards_within_the_window() -> None:
    from serac.validation.watch import negation_near

    assert negation_near("this is not autoRIFT", "autoRIFT")
    assert not negation_near("autoRIFT is not mentioned again", "autoRIFT")
    assert not negation_near("we use autoRIFT" + "x" * 500 + " not really", "autoRIFT")


# -- source-zone quantifier -----------------------------------------------------------------


def _zone_payload(rows: list[dict[str, object]], reported_ever: int) -> dict[str, object]:
    payload = json.loads(json.dumps(BACKTEST_PAYLOAD))
    payload["summary"]["source_zone_neighbourhood"] = rows
    payload["summary"]["source_zone_summary"] = {"units_ever_measurable": reported_ever}
    return payload


def test_a_source_zone_count_that_contradicts_its_own_rows_fails(tmp_path: Path) -> None:
    """The exact defect that shipped: 0 reported next to a unit measurable at 38 of 122 steps."""
    from serac.validation.watch import check_source_zone_quantifiers

    rows = [
        {"unit_id": "su-1", "steps_measurable": 38, "steps_total": 122},
        {"unit_id": "su-2", "steps_measurable": 0, "steps_total": 122},
    ]
    (tmp_path / "reports" / "watch").mkdir(parents=True)
    (tmp_path / BACKTEST_JSON).write_text(json.dumps(_zone_payload(rows, 0)), encoding="utf-8")
    suite = Suite("watch", tmp_path)
    check_source_zone_quantifiers(suite, tmp_path)
    failed = [c for c in suite.checks if c.name.startswith("source_zone_ever_measurable")]
    assert failed and not failed[0].ok
    assert "recomputed 1" in failed[0].details


def test_a_source_zone_count_that_matches_its_rows_passes(tmp_path: Path) -> None:
    from serac.validation.watch import check_source_zone_quantifiers

    rows = [
        {"unit_id": "su-1", "steps_measurable": 38, "steps_total": 122},
        {"unit_id": "su-2", "steps_measurable": 0, "steps_total": 122},
    ]
    (tmp_path / "reports" / "watch").mkdir(parents=True)
    (tmp_path / BACKTEST_JSON).write_text(json.dumps(_zone_payload(rows, 1)), encoding="utf-8")
    suite = Suite("watch", tmp_path)
    check_source_zone_quantifiers(suite, tmp_path)
    assert all(c.ok for c in suite.checks)


# -- un-pre-registered thresholds -----------------------------------------------------------


def test_reports_must_disclose_the_unpreregistered_measurability_thresholds(repo: Path) -> None:
    """`MIN_PIXEL_TEMPORAL_COHERENCE` decides measurability and is not in the pre-registration."""
    from serac.validation.watch import check_unpreregistered_thresholds_disclosed

    _commit_prereg(repo)
    # Strip the disclosure the scaffold provides: an undisclosed report must fail.
    _write(repo, MODEL_CARD, "not a time-of-failure predictor\n")
    _write(repo, BACKTEST_MD, "backtest\n")
    _write(repo, LANGTANG_MD, "## We could not have seen it\n\n## There was no precursor\n")
    suite = Suite("watch", repo)
    check_unpreregistered_thresholds_disclosed(suite, repo)
    named = [c for c in suite.checks if c.name.startswith("unpreregistered_thresholds_disclosed")]
    assert named and all(not c.ok for c in named), [c.details for c in named]

    disclosure = "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n"
    _write(repo, MODEL_CARD, "not a time-of-failure predictor\n" + disclosure)
    _write(repo, BACKTEST_MD, "backtest\n" + disclosure)
    _write(
        repo,
        LANGTANG_MD,
        "## We could not have seen it\n\n## There was no precursor\n" + disclosure,
    )
    suite = Suite("watch", repo)
    check_unpreregistered_thresholds_disclosed(suite, repo)
    named = [c for c in suite.checks if c.name.startswith("unpreregistered_thresholds_disclosed")]
    assert named and all(c.ok for c in named), [c.details for c in named]


def test_a_shallow_clone_says_ancestry_is_undecidable_not_that_it_was_violated(
    repo: Path, tmp_path: Path
) -> None:
    """The CI failure this test exists for.

    `git log -- <path>` on a shallow clone returns the grafted tip for every path, so the
    pre-registration and the backtest both resolve to HEAD and the ancestry test used to report
    "pre-registration X is NOT an ancestor of backtest X" -- an accusation of hindsight, which
    is the gravest finding this suite can make, caused by nothing worse than a truncated clone.
    """
    _commit_prereg(repo)
    _commit_backtest(repo)
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--quiet", "--depth", "1", f"file://{repo}", str(shallow)],
        check=True,
        capture_output=True,
    )

    result = run_suite(shallow)

    complete = _named(result, "git_history_is_complete")
    assert not complete.ok  # type: ignore[attr-defined]
    assert "shallow" in complete.details  # type: ignore[attr-defined]
    assert "NOT a finding about the pre-registration" in complete.details  # type: ignore[attr-defined]
    # The accusation must not be made at all when it cannot be evaluated.
    assert not any(c.name == "preregistration_precedes_backtest" for c in result.checks)
    assert not result.passed


def test_a_full_clone_still_decides_ancestry(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert _named(result, "git_history_is_complete").ok  # type: ignore[attr-defined]


# -- v1 is superseded evidence ---------------------------------------------------------------


def test_v1_must_be_labelled_superseded_by_a_committed_v2_document(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo, v2_text=None)
    result = run_suite(repo)
    assert not _named(result, "v1_superseded_by_v2_rules").ok  # type: ignore[attr-defined]
    assert not result.passed

    _commit_v2(repo, "Corrected rules, written blind.\n")
    assert not _named(run_suite(repo), "v1_superseded_by_v2_rules").ok  # type: ignore[attr-defined]


def test_the_model_card_must_say_v1_is_superseded(repo: Path) -> None:
    card = (repo / MODEL_CARD).read_text(encoding="utf-8")
    _write(repo, MODEL_CARD, card.replace("superseded", "final"))
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(result, "model_card_labels_v1_superseded").ok  # type: ignore[attr-defined]


@pytest.mark.parametrize("committed", [True, False])
def test_rewriting_v1_evidence_after_the_v2_rules_is_caught(repo: Path, committed: bool) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    assert _named(run_suite(repo), "v1_evidence_unmodified").ok  # type: ignore[attr-defined]
    _write(repo, BACKTEST_MD, "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered. Better now.\n")
    if committed:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "tidy")
    result = run_suite(repo)
    assert not _named(result, "v1_evidence_unmodified").ok  # type: ignore[attr-defined]
    assert not result.passed


def test_a_v2_backtest_must_come_after_the_v2_rules_and_freeze_them(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    assert _named(run_suite(repo), "v2_backtest_status").severity is Severity.info  # type: ignore[attr-defined]

    _write(repo, V2_BACKTEST_JSON, _v2_payload(129))
    uncommitted = _named(run_suite(repo), "v2_rules_precede_v2_backtest")
    assert not uncommitted.ok  # type: ignore[attr-defined]
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "v2 backtest")
    assert _named(run_suite(repo), "v2_rules_precede_v2_backtest").ok  # type: ignore[attr-defined]

    _commit_v2(repo, V2_TEXT + "The threshold is now 1.5.\n")
    result = run_suite(repo)
    assert not _named(result, "v2_rules_precede_v2_backtest").ok  # type: ignore[attr-defined]
    assert not result.passed


@pytest.mark.parametrize(
    ("claim", "ok"),
    [
        ("Causality proved mechanically.", False),
        ("The test proves causality by appending samples.", False),
        ("0 of 780 source-zone units were measurable.", False),
        ("The Langtang noise floor is 0.0 m.", False),
        ("In v1, now superseded, 0 of 780 source-zone units were measurable.", True),
        ("The v1 Langtang floor of 0.0 m counted missing imagery as stable ground.", True),
        ("| v1 row | ok |\n| **0 / 780** | 0.0 m |", False),
        ("The arrival error is 0.0 min.", True),
        ("The reference pixel moved 0.0 m.", True),
        ("The test does not by itself prove causality.", True),
        ("The causality test does not prove causality.", True),
        ("This doesn't prove causality.", True),
        ("The test not only proves causality, it is fast.", False),
        ("This is not a toy; it proves causality.", False),
        ("It is not in doubt that causality is proved.", False),
        ("There is no doubt: it can not only prove causality, it is fast.", False),
        ("Causality is not proved.", True),
        ("The test never proves causality.", True),
        ("0 of 780 units were measurable, unlike what v1 of the card said.", False),
        ("Unlike v1, 0 of 780 units were measurable.", False),
    ],
)
def test_invalidated_claims_may_not_survive_in_the_ledger(repo: Path, claim: str, ok: bool) -> None:
    _write(repo, "RELEASE_STATUS.md", f"# Ledger\n\n### M3\n\nIntro about v1.\n\n{claim}\n")
    _commit_prereg(repo)
    _commit_backtest(repo)
    check = _named(run_suite(repo), "no_invalidated_v1_claim_stated_as_current")
    assert check.ok is ok, check.details  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("ledger", "ok"),
    [
        ("## M4\n\nThe test proves causality.\n", True),
        ("## M3 slope watch\n\nText.\n\n## M4\n\nThe test proves causality.\n", True),
        ("## M3 slope watch\n\n### Tiers\n\nThe test proves causality.\n", False),
        ("## Known gaps\n\n80. The M3 test proves causality.\n", False),
        ("| `validate-watch` | proves causality |\n", False),
    ],
)
def test_only_the_m3_entries_of_the_ledger_are_checked(repo: Path, ledger: str, ok: bool) -> None:
    _write(repo, "RELEASE_STATUS.md", f"# Ledger\n\n{ledger}")
    _commit_prereg(repo)
    _commit_backtest(repo)
    check = _named(run_suite(repo), "no_invalidated_v1_claim_stated_as_current")
    assert check.ok is ok, check.details  # type: ignore[attr-defined]


@pytest.mark.parametrize(("path_number", "ok"), [(129, True), (56, False), (None, False)])
def test_a_v2_backtest_must_have_run_on_the_registered_track(
    repo: Path, path_number: int | None, ok: bool
) -> None:
    """A fresh listing can make `select-track` prefer another path; commit order cannot see it."""
    _commit_prereg(repo)
    _commit_backtest(repo)
    _write(repo, V2_BACKTEST_JSON, _v2_payload(path_number))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "v2 backtest")
    result = run_suite(repo)
    check = _named(result, "v2_backtest_ran_on_the_registered_track")
    assert check.ok is ok, check.details  # type: ignore[attr-defined]
    assert result.passed is ok


def test_the_v2_rules_and_the_planner_must_name_the_same_tracks(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo, v2_text=V2_TEXT.replace("**121**", "**19**"))
    check = _named(run_suite(repo), "v2_registered_tracks_match_the_planner")
    assert not check.ok  # type: ignore[attr-defined]
    assert "lhende-khola-trishuli" in check.details  # type: ignore[attr-defined]


def test_v1_track_selections_are_labelled_superseded(repo: Path) -> None:
    _commit_prereg(repo)
    _commit_backtest(repo)
    details = _named(run_suite(repo), "track_selection_x").details  # type: ignore[attr-defined]
    assert details.startswith("v1, superseded")


def test_the_cube_causality_test_must_exist(repo: Path) -> None:
    _write(repo, "tests/unit/watch/test_aggregate.py", "x\n")
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(result, "cube_causality_test_recorded").ok  # type: ignore[attr-defined]


def test_v2_reports_are_scanned_for_a_predicted_date(repo: Path) -> None:
    _write(repo, V2_BACKTEST_JSON, json.dumps({"summary": {"failure_date": "2026-08-26"}}))
    suite = Suite("watch", repo)
    check_no_failure_date_anywhere(suite, repo)
    assert not suite.result().passed
