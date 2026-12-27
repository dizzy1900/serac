"""An alarm before the origin is a failure, and a missing false-alarm rate is an unmet criterion."""

from __future__ import annotations

import importlib.util
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from tests.conftest import REPO_ROOT

from serac.models.discriminator import false_alarms as fa
from serac.models.discriminator import latency as lat
from serac.models.discriminator import model_card
from serac.validation.discriminator import STREAMED_EVENTS, check_streaming, check_v2
from serac.validation.result import Suite

ORIGIN = datetime(2021, 2, 7, 4, 51, 18, tzinfo=UTC)
SHA = "a" * 64


def _script(name: str) -> ModuleType:
    """`scripts/` is not a package, so a script is loaded from its file."""
    path = REPO_ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _ScriptedDetector:
    """Alarms at the stream times it is told to; stands in for the model, not for data."""

    def __init__(self, alarm_at_s: list[float]) -> None:
        self.pending = sorted(alarm_at_s)
        self.windows_scored = 0
        self.chunks_seen = 0

    def reset(self) -> None:
        self.chunks_seen = 0

    def ingest(self, chunk: Any) -> None:
        self.chunks_seen += 1

    def poll(self, now: datetime) -> list[Any]:
        self.windows_scored += 1
        out = []
        while self.pending and (now - ORIGIN).total_seconds() >= self.pending[0]:
            self.pending.pop(0)
            out.append(
                SimpleNamespace(
                    detected_at_stream_utc=now, probability=0.6, class_label="mass_movement"
                )
            )
        return out


def _chunks(start_s: float, end_s: float, step: float = 10.0) -> list[Any]:
    out, t = [], start_s
    while t < end_s:
        begin = ORIGIN + timedelta(seconds=t)
        out.append(
            SimpleNamespace(
                start_time_utc=begin,
                end_time_utc=begin + timedelta(seconds=step),
                sncl=SimpleNamespace(key="XX.SYN..BHZ"),
            )
        )
        t += step
    return out


def _run(alarms: list[float], start_s: float = -3600.0) -> lat.ModeLatency:
    detector = _ScriptedDetector(alarms)
    return lat.measure(detector, _chunks(start_s, 900.0), ORIGIN, mode="sliding_180s")  # type: ignore[arg-type]


def test_an_alarm_before_the_origin_means_there_is_no_detection_and_no_latency() -> None:
    result = _run([-570.0, 210.0])
    assert result.fired
    assert [a.seconds_after_origin for a in result.alarms] == [-570.0, 210.0]
    assert not result.clean_detection
    assert result.stream_latency_s is None
    report = lat.build_report("x", ORIGIN, [result], n_receivers=5)
    assert "Not a detection" in report.verdict
    assert "-570 s" in report.verdict


def test_the_run_does_not_stop_at_the_first_alarm() -> None:
    assert len(_run([-3000.0, -1000.0, 300.0]).alarms) == 3


def test_a_quiet_hour_and_then_an_alarm_is_a_clean_detection() -> None:
    result = _run([210.0])
    assert result.clean_detection
    assert result.stream_latency_s == pytest.approx(210.0)


def test_a_stream_that_starts_a_minute_before_the_origin_cannot_show_a_detection() -> None:
    """The configuration that produced the withdrawn 210 s."""
    result = _run([210.0], start_s=-60.0)
    assert result.fired and not result.clean_detection
    assert result.stream_latency_s is None
    report = lat.build_report("x", ORIGIN, [result], n_receivers=5)
    assert "could not have been seen" in report.verdict


def test_replay_streams_start_an_hour_before_the_origin_by_default() -> None:
    import inspect

    default = inspect.signature(lat.chunk_stream_from_miniseed).parameters["pre_origin_s"].default
    assert default >= lat.MIN_PRE_ORIGIN_S


# --- the gate ----------------------------------------------------------------------------------


def _write(repo: Path, event_id: str, result: lat.ModeLatency) -> None:
    directory = repo / "reports" / "m1"
    directory.mkdir(parents=True, exist_ok=True)
    report = lat.build_report(event_id, ORIGIN, [result], n_receivers=5)
    (directory / f"latency_{event_id}.json").write_text(report.model_dump_json(), "utf-8")


def _gate(repo: Path) -> dict[str, bool]:
    suite = Suite("t", repo)
    check_streaming(suite, repo, SHA)
    return {c.name: c.ok for c in suite.checks}


def test_the_gate_fails_on_a_pre_origin_alarm_even_with_a_later_one(tmp_path: Path) -> None:
    _write(tmp_path, STREAMED_EVENTS[0], _run([-570.0, 210.0]))
    _write(tmp_path, STREAMED_EVENTS[1], _run([210.0]))
    outcome = _gate(tmp_path)
    assert outcome[f"no_alarm_before_origin[{STREAMED_EVENTS[0]}]"] is False
    assert outcome[f"no_alarm_before_origin[{STREAMED_EVENTS[1]}]"] is True


def test_the_gate_does_not_credit_a_stream_that_could_not_show_an_early_alarm(
    tmp_path: Path,
) -> None:
    _write(tmp_path, STREAMED_EVENTS[0], _run([], start_s=-60.0))
    assert _gate(tmp_path)[f"no_alarm_before_origin[{STREAMED_EVENTS[0]}]"] is False


def test_a_missing_false_alarm_rate_is_an_unmet_criterion_not_a_pass(tmp_path: Path) -> None:
    suite = Suite("t", tmp_path)
    check_streaming(suite, tmp_path, SHA)
    result = suite.result()
    assert "false_alarm_rate_published" in result.unmet_criteria
    assert "false_alarm_rate_acceptable" in result.unmet_criteria
    assert not result.passed


@pytest.mark.parametrize(("sha", "met"), [(SHA, True), ("b" * 64, False)])
def test_a_rate_counts_only_for_the_model_it_was_measured_on(
    tmp_path: Path, sha: str, met: bool
) -> None:
    rate = fa.summarise(
        measured_at_utc=ORIGIN,
        detector="d",
        mode="sliding_180s",
        threshold=0.5,
        model_sha256=sha,
        exposure_days=1.0,
        n_alarms=80,
        streams=["synthetic"],
    )
    path = tmp_path / fa.FALSE_ALARM_RATE_PATH
    path.parent.mkdir(parents=True)
    path.write_text(rate.model_dump_json(), "utf-8")
    assert _gate(tmp_path)["false_alarm_rate_published"] is met


@pytest.mark.parametrize(("n_alarms", "days", "met"), [(3, 120.0, True), (7, 120.0, False)])
def test_a_published_rate_is_also_held_to_a_limit(
    tmp_path: Path, n_alarms: int, days: float, met: bool
) -> None:
    """v0's 116 per day was published, which used to be the only thing asked of a rate."""
    rate = fa.summarise(
        measured_at_utc=ORIGIN,
        detector="d",
        mode="sliding_180s",
        threshold=0.5,
        model_sha256=SHA,
        exposure_days=days,
        n_alarms=n_alarms,
        streams=["synthetic"],
    )
    path = tmp_path / fa.FALSE_ALARM_RATE_PATH
    path.parent.mkdir(parents=True)
    path.write_text(rate.model_dump_json(), "utf-8")
    outcome = _gate(tmp_path)
    assert outcome["false_alarm_rate_published"] is True
    assert outcome["false_alarm_rate_acceptable"] is met


def test_the_interval_never_passes_what_the_cooldown_allows() -> None:
    committed = fa.FalseAlarmRate.model_validate_json(
        (REPO_ROOT / fa.FALSE_ALARM_RATE_PATH).read_text("utf-8")
    )
    assert committed.ceiling_per_day == 144.0 and committed.interval_is_nominal
    assert committed.per_day <= committed.per_day_high_95_two_sided <= committed.ceiling_per_day


def test_a_derived_report_does_not_state_a_measurement_time() -> None:
    for event_id in STREAMED_EVENTS:
        document = json.loads((REPO_ROOT / f"reports/m1/latency_{event_id}.json").read_text())
        assert document["measured_at_utc"] is None


def test_poisson_bounds_match_known_values() -> None:
    assert fa.poisson_upper(0) == pytest.approx(2.9957, abs=1e-3)
    assert fa.poisson_upper(6) == pytest.approx(11.842, abs=1e-2)
    assert fa.poisson_lower(0) == 0.0
    # The textbook two-sided 95% interval for ten events.
    assert fa.poisson_lower(10, 0.975) == pytest.approx(4.795, abs=1e-2)
    assert fa.poisson_upper(10, 0.975) == pytest.approx(18.39, abs=1e-2)


def _v2(tmp_path: Path, name: str, document: dict[str, object]) -> str:
    path = tmp_path / "reports/m1/v2" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), "utf-8")
    suite = Suite("t", tmp_path)
    check_v2(suite, tmp_path)
    return ",".join(suite.result().unmet_criteria)


def test_stopping_in_development_is_unmet_and_only_a_full_pass_is_met(tmp_path: Path) -> None:
    stopped = {
        "grid": [{"feasible": True, "groups_detected": 2}],
        "chosen": None,
        "groups_scored": {str(i): "x" for i in range(6)},
    }
    assert _v2(tmp_path, "development.json", stopped) == "v2_met_its_registered_targets"
    assert _v2(tmp_path, "results.json", {"rules": {"G1": True, "G5": False}})
    assert not _v2(tmp_path, "results.json", {"rules": {"G1": True, "G5": True}})


def test_v2_ran_with_the_constants_it_registered() -> None:
    """Any later change to a detector constant, a scoring rule or the split shows up here."""
    registration = _script("m1v2_registration_2")
    text = json.dumps(registration.build(REPO_ROOT), indent=2, sort_keys=True, ensure_ascii=False)
    assert (REPO_ROOT / registration.OUTPUT).read_text("utf-8") == text + "\n"


def test_no_v2_test_stream_was_opened() -> None:
    """The stop rule fired, so nothing may exist that needed the test set."""
    folder = REPO_ROOT / "reports/m1/v2"
    assert json.loads((folder / "development.json").read_text("utf-8"))["chosen"] is None
    assert not (folder / "seal.json").exists() and not (folder / "streams_test.json").exists()
    ledger = (REPO_ROOT / "data/manifest.jsonl").read_text("utf-8")
    assert '"m1v2/development/' in ledger and '"m1v2/test/' not in ledger


# --- the committed record ------------------------------------------------------------------------


def test_the_withdrawn_figures_are_not_presented_as_a_detection() -> None:
    chamoli = json.loads((REPO_ROOT / "reports/m1/latency_chamoli-2021.json").read_text("utf-8"))
    assert all(not m["clean_detection"] for m in chamoli["modes"])
    assert all(m["stream_latency_s"] is None for m in chamoli["modes"])


def test_the_committed_latency_reports_are_their_registered_derivation() -> None:
    review = _script("m1_apply_streaming_review")
    for event_id in STREAMED_EVENTS:
        committed = (REPO_ROOT / f"reports/m1/latency_{event_id}.json").read_text("utf-8")
        assert committed == review.build(REPO_ROOT, event_id)


def test_superseded_latency_reports_are_kept() -> None:
    kept = sorted(p.name for p in (REPO_ROOT / "reports/m1/superseded").glob("latency_*.json"))
    assert len(kept) == 2


def test_the_model_card_is_what_the_committed_reports_render_to() -> None:
    committed = (REPO_ROOT / model_card.CARD_PATH).read_text(encoding="utf-8")
    assert committed == model_card.render(REPO_ROOT), "run `serac models write-model-card`"


def test_ci_excuses_only_the_criteria_the_owner_accepted() -> None:
    """Four from the brief; ten the owner accepted by name on 2026-12-26, and two on 2026-12-27."""
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    lists = re.findall(r"--allow-unmet '([^']*)'", workflow)
    assert len(lists) == 1
    assert sorted(lists[0].split(",")) == [
        "arrival_interval_coverage",
        "class_stable_under_window_shift",
        "each_side_of_the_intervals_is_missed_as_stated",
        "ensemble_solver_version_matches",
        "false_alarm_rate_acceptable",
        "forced_groups_detected[loro_hma]",
        "forced_groups_detected[time_forward]",
        "frozen_solver_version_matches",
        "lfh.duration_within_stated_uncertainty",
        "lfh.reproductions_within_stated_uncertainty",
        "no_alarm_before_origin[chamoli-2021]",
        "no_alarm_before_origin[langtang-lhende-2026]",
        "no_source_shared_across_folds[loro_hma]",
        "no_source_shared_across_folds[time_forward]",
        "surrogate_solver_version_matches",
        "v2_met_its_registered_targets",
    ]
