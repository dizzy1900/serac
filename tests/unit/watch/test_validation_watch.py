"""`validate-watch`, exercised on throwaway git repositories built inside the test.

The ancestry check is the one that matters, so it is tested against real `git` history rather
than against a mock: a repo where the pre-registration lands first must pass, and a repo where
it lands afterwards or is edited afterwards must fail.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from serac.validation.result import Suite
from serac.validation.reviewed_names import REVIEWED_NAMES
from serac.validation.watch import (
    BACKTEST_JSON,
    BACKTEST_MD,
    LANGTANG_MD,
    MODEL_CARD,
    PREREGISTRATION_PATH,
    check_insufficient_data_honoured,
    check_no_failure_date_anywhere,
    forbidden_names,
    run_suite,
    undeclared_time_names,
)

LANGTANG_JSON = "reports/watch/backtest_langtang.json"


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
        "source_zone_neighbourhood": [
            {"unit_id": "a", "steps_measurable": 3, "steps_total": 3},
        ],
        "source_zone_summary": {"units_ever_measurable": 1},
        "disclaimer": (
            "The tier is ordinal. It is not a calibrated failure probability and it is never a "
            "prediction of a failure date."
        ),
    },
    "steps": [
        {
            "step": step,
            "target_tier": tier,
            "target_reason": None,
            "target_score": score,
            "target_velocity_mm_yr": velocity,
        }
        for step, tier, score, velocity in (
            ("2020-11-01", "quiet", 0.4, 3.0),
            ("2020-12-01", "elevated", 2.2, 9.0),
            ("2021-01-01", "watch", 3.5, 21.0),
        )
    ],
}

LANGTANG_PAYLOAD = {
    "summary": {
        "source_zone_neighbourhood": [
            {"unit_id": "a", "steps_measurable": 1, "steps_total": 3},
            {"unit_id": "b", "steps_measurable": 0, "steps_total": 3},
        ],
        "source_zone_summary": {"units_ever_measurable": 1},
    }
}
"""Stands in for `reports/watch/backtest_langtang.json`: shape only, no real unit."""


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
        "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n",
    )
    _write(
        root,
        LANGTANG_MD,
        "## We could not have seen it\n\n## There was no precursor\n"
        "MIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n",
    )
    _write(root, LANGTANG_JSON, json.dumps(LANGTANG_PAYLOAD))
    _write(root, BACKTEST_MD, "backtest\nMIN_PIXEL_TEMPORAL_COHERENCE is not pre-registered.\n")
    _write(root, "tests/unit/watch/test_no_hindsight.py", "x\n")
    _write(
        root,
        "tests/unit/watch/test_anomaly.py",
        "def test_appending_future_samples_then_truncating_leaves_scores_identical():\n    pass\n",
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


def _commit_backtest(repo: Path) -> None:
    _write(repo, BACKTEST_JSON, json.dumps(BACKTEST_PAYLOAD, indent=1))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "backtest")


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
    [
        "failure_date",
        "days_to_failure",
        "failure_probability",
        "predicted_failure_window",
        # The repository's own naming convention puts a unit or a zone on the end, and a
        # trailing word boundary in the pattern let every one of these through.
        "failure_date_utc",
        "time_to_failure_days",
        "days_to_failure_p50",
        "failure_probability_30d",
        "estimated_failure_date",
        "failure_eta_utc",
        "p_failure_30d",
        "failureDate",
        "failure-date-utc",
        "time_of_failure_utc",
        "forecast_failure_time_utc",
        "failure_time_forecast_utc",
        "failure_time_p50_utc",
        "collapse_date_utc",
        "days_until_collapse",
        "collapse_probability",
        # A predicted window is the most natural way to publish the forbidden claim.
        "failure_window_start_utc",
        "failure_window_end_utc",
        "time_to_slope_failure_days",
        "failure_timestamp",
        "failure_datetime_utc",
        "failure_at_utc",
        "failure_utc",
        "failure_week",
        "failure_deadline",
        "days_before_failure",
        "days_until_slope_collapse",
        "onset_of_failure_utc",
        "p_fail_30d",
        "pfail_30d",
        "ttf_days",
        "detachment_date",
        "time_to_detachment_h",
        "rupture_date",
        "failure.window",
        "failure_type_eta",
    ],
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


@pytest.mark.parametrize("file", ["reports/watch/x.json", "reports/watch/x.md"])
@pytest.mark.parametrize(
    "offender",
    [
        "predicted_date_utc",
        "predicted_window_start_utc",
        "days_to_event",
        "time_to_release_days",
        "release_date_utc",
        "days_to_avalanche",
        "avalanche_date_forecast",
        "breakoff_date",
        "time_to_detach_days",
        "detaches_on_utc",
        "failing_date",
        "fails_on_utc",
        "failure_date",
        "slip_date_utc",
        "icefall_eta_utc",
        "inverse_velocity_intercept_utc",
        "calibrated_probability",
        "event_probability_30d",
    ],
)
def test_a_time_or_probability_needs_no_word_for_failure_to_be_caught(
    tmp_path: Path, offender: str, file: str
) -> None:
    text = json.dumps({offender: 1}) if file.endswith("json") else f"The {offender} column.\n"
    _write(tmp_path, file, text)
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert not suite.checks[0].ok
    assert offender in suite.checks[0].details


@pytest.mark.parametrize("name", ["it_goes_at", "collapse", "failuredate"])
def test_a_model_output_may_only_have_fields_somebody_reviewed(tmp_path: Path, name: str) -> None:
    _write(tmp_path, BACKTEST_JSON, json.dumps({"summary": {name: "2027-01-01"}}))
    schema = {"$schema": "x", "properties": {"tier": {}, name: {"type": "string"}}}
    _write(tmp_path, "contracts/slope-watch-state.v0.json", json.dumps(schema))
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert not suite.checks[0].ok
    for file in (BACKTEST_JSON, "contracts/slope-watch-state.v0.json"):
        assert f"{file}: {name}" in suite.checks[0].details


def _scan(root: Path) -> tuple[bool, str]:
    suite = Suite("watch", root)
    check_no_failure_date_anywhere(suite, root)
    return suite.checks[0].ok, suite.checks[0].details


def test_recording_the_observed_time_of_a_past_event_is_allowed(tmp_path: Path) -> None:
    """`failure_time_utc` is a fact about history, not a prediction, and must not trip the gate."""
    _write(tmp_path, BACKTEST_JSON, json.dumps({"failure_time_utc": "2021-02-07T04:51:00Z"}))
    ok, details = _scan(tmp_path)
    assert ok, details


@pytest.mark.parametrize(
    "innocent",
    [
        "failure",
        "failure_type",
        "n_pairs_failed",
        "hanging_glacier_collapse",
        "failed_pass",
        "p_failed_reads",
        "glacier_detachment",
        "moraine_collapse_glof",
    ],
)
def test_ordinary_field_names_do_not_mention_a_failure(innocent: str) -> None:
    assert forbidden_names(json.dumps({innocent: 1}), is_json=True) == []


# -- an unknown name fails, in every contract and every watch report ------------------------------

HARMLESS_LOOKING = (
    "breakoff_year",
    "release_year",
    "countdown_s",
    "seconds_remaining",
    "p_event",
    "calibrated_risk",
    "tte_s",
    "tf_julian",
    "hazard_rate",
    "odds_of_release",
    "minutes_left",
    "pof",
    "it_goes_at",
)
"""None of these mentions a slope failure, and most went through every version of the word rules."""


@pytest.fixture
def published(tmp_path: Path, repo_root: Path) -> Path:
    """The real contracts and watch reports, in a place where they can be changed."""
    root = tmp_path / "published"
    shutil.copytree(repo_root / "contracts", root / "contracts")
    shutil.copytree(repo_root / "reports" / "watch", root / "reports" / "watch")
    shutil.copy(repo_root / MODEL_CARD, root / MODEL_CARD)
    return root


def _published_files() -> list[str]:
    root = Path(__file__).resolve().parents[3]
    files = [*root.glob("contracts/*.json"), *root.glob("reports/watch/*.json")]
    return sorted(p.relative_to(root).as_posix() for p in files)


def test_everything_published_today_has_been_reviewed(published: Path) -> None:
    ok, details = _scan(published)
    assert ok, details


@pytest.mark.parametrize("relative", _published_files())
def test_a_new_name_fails_in_every_contract_and_every_watch_report(
    published: Path, relative: str
) -> None:
    path = published / relative
    payload = json.loads(path.read_text(encoding="utf-8"))
    fields = payload["properties"] if relative.startswith("contracts/") else payload
    fields.update({name: {"type": "string"} for name in HARMLESS_LOOKING})
    path.write_text(json.dumps(payload), encoding="utf-8")
    ok, details = _scan(published)
    assert not ok
    through = [n for n in HARMLESS_LOOKING if f"{relative}: {n}" not in details]
    assert not through


@pytest.mark.parametrize(
    "relative",
    [
        "contracts/slope-outlook.v0.json",
        "contracts/slope-unit.v1.json",
        "contracts/draft/slope-outlook.v0.json",
        "reports/watch/outlook.json",
        "reports/watch/2027/outlook.json",
    ],
)
def test_a_file_nobody_reviewed_fails_whatever_is_in_it(published: Path, relative: str) -> None:
    schema = {"$schema": "x", "type": "object", "properties": {"tier": {"type": "string"}}}
    _write(published, relative, json.dumps(schema if "contracts" in relative else {"tier": 1}))
    ok, details = _scan(published)
    assert not ok
    assert relative in details


@pytest.mark.parametrize("relative", ["reports/watch/outlook.csv", "reports/watch/outlook.jsonl"])
def test_a_watch_report_this_check_cannot_read_fails(published: Path, relative: str) -> None:
    _write(published, relative, "tier\n")
    ok, details = _scan(published)
    assert not ok and relative in details


@pytest.mark.parametrize(
    "smuggle",
    [
        {"$defs": {"Inner": {"type": "object", "properties": {"breakoff_year": {}}}}},
        {"patternProperties": {"^breakoff_year$": {"type": "integer"}}},
        {"breakoff_year": 2027},
        {"anyOf": [{"properties": {"breakoff_year": {"type": "integer"}}}]},
        {"default": {"breakoff_year": 2027}},
    ],
)
def test_a_contract_has_no_corner_where_a_new_name_goes_unread(
    published: Path, smuggle: dict[str, Any]
) -> None:
    path = published / "contracts" / "slope-watch-state.v0.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | smuggle), encoding="utf-8")
    ok, details = _scan(published)
    assert not ok and "breakoff_year" in details


@pytest.mark.parametrize(
    "opened",
    [
        {"type": "object"},
        {"type": "object", "additionalProperties": {"type": "number"}},
        {"title": "Notes"},
        {"type": "array"},
    ],
)
def test_a_contract_field_that_admits_any_name_has_to_be_reviewed(
    published: Path, opened: dict[str, Any]
) -> None:
    """`{"notes": {"breakoff_year": 2027}}` would satisfy such a schema."""
    path = published / "contracts" / "slope-watch-state.v0.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["properties"]["notes"] = opened
    path.write_text(json.dumps(payload), encoding="utf-8")
    ok, details = _scan(published)
    assert not ok and "notes:*" in details


def test_the_reviewed_list_of_a_watch_file_holds_no_prediction() -> None:
    """The word rules check the reviewers: adding `breakoff_year` to the list is caught here."""
    watch = {
        pattern: names
        for pattern, names in REVIEWED_NAMES.items()
        if pattern.startswith(("reports/watch/", "contracts/slope-", "contracts/watch-"))
    }
    assert len(watch) >= 9
    for pattern, names in watch.items():
        listed = json.dumps(dict.fromkeys(sorted(names)))
        assert forbidden_names(listed, is_json=True) == [], pattern
        assert undeclared_time_names(listed, is_json=True) == [], pattern


@pytest.mark.parametrize("name", [n for n in HARMLESS_LOOKING if n not in ("it_goes_at", "pof")])
def test_the_word_rules_for_prose_know_the_names_that_went_through(
    tmp_path: Path, name: str
) -> None:
    _write(tmp_path, "reports/watch/notes.md", f"See the {name} column.\n")
    ok, details = _scan(tmp_path)
    assert not ok and name in details


def test_a_forbidden_schema_property_fails_the_gate(tmp_path: Path) -> None:
    (tmp_path / "contracts").mkdir()
    (tmp_path / "contracts" / "slope-watch-state.v0.json").write_text(
        json.dumps({"properties": {"tier": {}, "time_to_failure_days": {"type": "number"}}})
    )
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert not suite.checks[0].ok


def test_scanning_nothing_is_not_a_clean_scan(tmp_path: Path) -> None:
    suite = Suite("watch", tmp_path)
    check_no_failure_date_anywhere(suite, tmp_path)
    assert not suite.checks[0].ok
    assert "0 file(s)" in suite.checks[0].details


# -- unmeasured is never reported as quiet ----------------------------------------------------


def _insufficient(payload: dict[str, Any]) -> tuple[bool, str]:
    suite = Suite("watch")
    check_insufficient_data_honoured(suite, payload)
    check = next(c for c in suite.checks if c.name == "insufficient_data_honoured")
    return check.ok, check.details


def _unmeasured_payload() -> dict[str, Any]:
    return {
        "summary": {"steps_by_target_tier": {"insufficient_data": 2}},
        "steps": [
            {
                "step": step,
                "target_tier": "insufficient_data",
                "target_reason": "low_los_sensitivity",
                "target_score": None,
                "target_velocity_mm_yr": None,
            }
            for step in ("2020-11-01", "2020-12-01")
        ],
    }


def test_an_honest_unmeasured_backtest_passes() -> None:
    ok, details = _insufficient(_unmeasured_payload())
    assert ok, details


def test_relabelling_unmeasured_steps_quiet_fails_even_without_a_reason() -> None:
    """Dropping the reason used to remove the row from the check that guards it."""
    payload = _unmeasured_payload()
    for step in payload["steps"]:
        step.update(target_tier="quiet", target_reason=None)
    payload["summary"]["steps_by_target_tier"] = {"quiet": 2}
    ok, details = _insufficient(payload)
    assert not ok
    assert "no score" in details


@pytest.mark.parametrize("missing", ["target_score", "target_velocity_mm_yr"])
def test_a_step_that_omits_its_measurement_is_unmeasured(missing: str) -> None:
    payload = json.loads(json.dumps(BACKTEST_PAYLOAD))
    del payload["steps"][0][missing]
    ok, _ = _insufficient(payload)
    assert not ok


def test_an_insufficient_step_must_say_why() -> None:
    payload = _unmeasured_payload()
    payload["steps"][0]["target_reason"] = None
    ok, details = _insufficient(payload)
    assert not ok
    assert "no reason" in details


def test_the_tier_histogram_must_agree_with_the_steps() -> None:
    payload = _unmeasured_payload()
    payload["summary"]["steps_by_target_tier"] = {"quiet": 1, "insufficient_data": 1}
    ok, details = _insufficient(payload)
    assert not ok
    assert "steps_by_target_tier" in details


@pytest.mark.parametrize("empty", [False, True])
def test_a_missing_langtang_backtest_fails_its_check(repo: Path, empty: bool) -> None:
    """The recomputed source-zone count used to disappear along with the file it reads."""
    if empty:
        _write(repo, LANGTANG_JSON, json.dumps({"summary": {}}))
    else:
        (repo / LANGTANG_JSON).unlink()
    _commit_prereg(repo)
    _commit_backtest(repo)
    result = run_suite(repo)
    assert not _named(result, "source_zone_ever_measurable_count_langtang").ok  # type: ignore[attr-defined]
    assert not result.passed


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
    (tmp_path / LANGTANG_JSON).write_text(json.dumps(LANGTANG_PAYLOAD), encoding="utf-8")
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
