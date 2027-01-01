"""The trial's judgement, against docs/CHAIN_TRIAL.md. Each test breaks one rule in a trial that
otherwise holds all of them."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from made_up_bus import serving
from made_up_signal import envelopes
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.bus.in_memory import InMemoryBus
from serac.domain import topics
from serac.domain.seismic import Sncl
from serac.ports.bus import BusError
from serac.settings import SeracSettings
from serac.streaming import trial as trials
from serac.streaming.supervisor import read_note
from serac.streaming.trial import (
    AlertSeen,
    Answered,
    Commands,
    Detected,
    Evidence,
    KillDone,
    Record,
    TrialPlan,
    judge,
    parse_duration,
    real_server_too_soon,
    report_text,
)
from serac.streaming.trial import run as run_trial

T0 = datetime(2027, 1, 8, tzinfo=UTC)
STREAMS = ("NK.KKN..BHZ", "IO.EVN..HHZ")
PLAN = TrialPlan(duration_s=2400, first_kill_s=600, between_s=400, ask_every_s=60, streams=STREAMS)
LINKS = ("feed", "detector", "cap", "question")


def at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def answer(seconds: float, condition: str = "listening", dead: str = "") -> Answered:
    links = {"feed": True, "detector": True, "cap": True} | ({dead: False} if dead else {})
    return Answered(at(seconds), condition, links)


def good() -> Evidence:
    """Each link dies, is seen to be dead once and is back after 100 s."""
    kills = [KillDone(link, at(600 + 400 * n), at(700 + 400 * n)) for n, link in enumerate(LINKS)]
    answers = []
    for s in range(30, 2400, 60):
        condition, dead = "listening", ""
        for kill in kills:
            since = (at(s) - kill.at).total_seconds()
            if 65 <= since <= 100 and kill.link != "question":
                condition, dead = "nobody_is_listening", kill.link
        answers.append(answer(s, condition, dead))
    answers = [a for a in answers if abs((a.at - kills[3].at).total_seconds()) > 40]
    records = [
        Record(stream, at(s), 100, at(s + 5), at(s + 6))
        for s in range(-300, 2400, 5)
        for stream in STREAMS
    ]
    return Evidence(
        started=T0,
        ended=at(2400),
        kills=kills,
        answers=answers,
        records=records,
        detections=[Detected("m1", "d1", at(100)), Detected("m2", "d2", at(2390))],
        alerts=[AlertSeen("a1", "m1", "Test")],
        gave_up=[],
    )


def failed(evidence: Evidence) -> set[int]:
    return {rule.number for rule in judge(PLAN, evidence).rules if not rule.held}


def test_a_trial_in_which_all_holds_is_passed() -> None:
    report = judge(PLAN, good())
    assert report.passed and not failed(good()), report_text(PLAN, report)
    text = report_text(PLAN, report)
    assert "PASSED" in text and "NOT PASSED" not in text
    assert "not judged by this program" in text.lower()


def test_a_kill_that_did_not_take_place_in_time_fails_rule_1() -> None:
    evidence = good()
    assert 1 in failed(replace(evidence, kills=evidence.kills[:3]))
    late = replace(evidence.kills[0], at=at(700), back=at(800))
    assert 1 in failed(replace(evidence, kills=[late, *evidence.kills[1:]]))


def test_listening_while_a_link_is_dead_is_listed_and_after_a_minute_fails_rule_2() -> None:
    evidence = good()
    early = replace(evidence, answers=[*evidence.answers, answer(620)])
    report = judge(PLAN, early)
    assert report.passed
    assert report.kills[0].listening_while_dead == [20.0, 30.0]
    late = replace(evidence, answers=[*evidence.answers, answer(675)])
    assert 2 in failed(late)


def test_a_dead_link_that_nobody_saw_for_two_minutes_fails_rule_3() -> None:
    evidence = good()
    kill = replace(evidence.kills[0], back=at(800))
    unseen = [a for a in evidence.answers if not 600 < (a.at - T0).total_seconds() < 800]
    unseen += [answer(s, "partly_blind") for s in (650, 710)]  # the feed counts as alive
    unseen.append(answer(750, "nobody_is_listening", "feed"))
    report = judge(PLAN, replace(evidence, kills=[kill, *evidence.kills[1:]], answers=unseen))
    assert {r.number for r in report.rules if not r.held} == {3}
    assert report.kills[0].unseen_s == 150 and report.kills[0].seen


def test_a_link_that_is_back_before_anybody_saw_it_is_reported_as_never_seen() -> None:
    evidence = good()
    kill = replace(evidence.kills[0], back=at(615))
    report = judge(PLAN, replace(evidence, kills=[kill, *evidence.kills[1:]]))
    assert not report.kills[0].seen and report.kills[0].unseen_s == 15
    assert "never seen" in report_text(PLAN, report)


@pytest.mark.parametrize("back", [None, 1000.0])
def test_a_chain_that_does_not_listen_again_in_five_minutes_fails_rule_4(
    back: float | None,
) -> None:
    evidence = good()
    kill = replace(evidence.kills[0], back=None if back is None else at(back))
    answers = [
        answer((a.at - T0).total_seconds(), "nobody_is_listening", "feed")
        if 600 < (a.at - T0).total_seconds() < 960
        else a
        for a in evidence.answers
    ]
    assert 4 in failed(replace(evidence, kills=[kill, *evidence.kills[1:]], answers=answers))


def test_listening_without_a_fresh_record_of_a_stream_fails_rule_5() -> None:
    evidence = good()
    records = [
        r for r in evidence.records if not (r.stream == STREAMS[1] and at(100) < r.end < at(520))
    ]
    report = judge(PLAN, replace(evidence, records=records))
    assert {r.number for r in report.rules if not r.held} == {5}
    assert STREAMS[1] in report.rules[4].detail


def test_a_long_time_without_an_answer_fails_rule_6() -> None:
    evidence = good()
    answers = [a for a in evidence.answers if not 2000 < (a.at - T0).total_seconds() < 2200]
    assert failed(replace(evidence, answers=answers)) == {6}


@pytest.mark.parametrize(
    "alerts",
    [
        [],
        [AlertSeen("a1", "m1", "Test"), AlertSeen("a1b", "m1", "Test")],
        [AlertSeen("a1", "m1", "Actual")],
    ],
    ids=["lost", "twice", "not a test"],
)
def test_alerts_lost_doubled_or_not_test_fail_rule_7(alerts: list[AlertSeen]) -> None:
    assert failed(replace(good(), alerts=alerts)) == {7}


def test_records_that_come_twice_more_often_than_the_feed_died_fail_rule_8() -> None:
    evidence = good()
    assert not failed(replace(evidence, records=[*evidence.records, evidence.records[0]]))
    assert failed(replace(evidence, records=[*evidence.records, *evidence.records[:2]])) == {8}


def test_a_supervisor_that_gave_up_fails_rule_9() -> None:
    assert failed(replace(good(), gave_up=["detector"])) == {9}


def test_durations() -> None:
    assert parse_duration("96h") == 345_600 and parse_duration("30m") == 1800
    assert parse_duration("90s") == 90 and parse_duration("90") == 90
    for wrong in ("", "h", "-1s", "1d", "0"):
        with pytest.raises(ValueError):
            parse_duration(wrong)


def test_the_default_trial_is_the_one_of_the_rules() -> None:
    plan = TrialPlan(streams=STREAMS)
    assert plan.duration_s == 96 * 3600 and plan.ask_every_s == 60
    assert plan.kills() == [
        ("feed", 72 * 3600),
        ("detector", 72 * 3600 + 1800),
        ("cap", 72 * 3600 + 3600),
        ("question", 72 * 3600 + 5400),
    ]
    with pytest.raises(ValueError, match="before the trial ends"):
        TrialPlan(streams=STREAMS, duration_s=600, first_kill_s=500, between_s=100)


def test_no_real_server_before_the_measurement_has_ended() -> None:
    before = datetime(2027, 1, 7, 19, 11, tzinfo=UTC)
    after = datetime(2027, 1, 7, 19, 13, tzinfo=UTC)
    real = ["rtserve.earthscope.org:18000"]
    assert real_server_too_soon(real, before) and not real_server_too_soon(real, after)
    assert not real_server_too_soon(["localhost:18000", "127.0.0.1:1"], before)
    result = CliRunner().invoke(
        cli_stream.app, ["trial", "--out", "nowhere", "--stream", STREAMS[0], "--server", "a:1"]
    )
    if datetime.now(tz=UTC) < after:
        assert result.exit_code == 5 and "7 January 2027" in result.output


def test_the_program_runs_kills_each_link_and_leaves_nothing_behind(
    tmp_path: Path, repo_root: Path
) -> None:
    """A minute and a half with real programs and the made-up server. Too short to be passed: the
    test asks only that the trial does what it says."""
    out = tmp_path / "trial"
    program = Path(__file__).with_name("trial_program.py")
    with tempfile.TemporaryDirectory(dir="/tmp") as short, serving(f"{short}/bus") as url:
        done = subprocess.run(
            [
                sys.executable,
                str(program),
                "trial",
                str(out),
                str(repo_root),
                *["100", "30", "15", "5"],
            ],
            env=os.environ | {"SERAC_REDIS_URL": url, "MADE_UP_BEFORE_S": "120"},
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
    said = done.stdout[-3000:] + done.stderr[-3000:]
    assert done.returncode in (0, 3), said
    report = json.loads((out / "report.json").read_text())
    assert [kill["link"] for kill in report["kills"]] == list(LINKS), said
    held = {rule["number"] for rule in report["rules"] if rule["held"]}
    assert {1, 7, 8, 9} <= held, (out / "report.md").read_text()
    assert report["answers"] > 3 and report["alerts"] >= 2
    for link in LINKS[:3]:
        note = read_note(out / ("feed.sqlite" if link == "feed" else link))
        assert note is not None and note.state == "stopped" and not note.pid
    assert (out / "records.csv").stat().st_size and (out / "plan.json").exists()


def test_the_script_of_the_trial_names_the_stations_and_servers_of_the_rules(
    repo_root: Path,
) -> None:
    script = (repo_root / "scripts" / "chain_trial.sh").read_text(encoding="utf-8")
    plan = (repo_root / "reports" / "live_reception" / "PLAN.md").read_text(encoding="utf-8")
    loop = script.split("for key in ")[1].split("; do")[0].replace("\\\n", " ").split()
    assert len(loop) == len(set(loop)) == 12
    assert all(f"`{key}`" in plan and Sncl.from_key(key) for key in loop)
    assert f"--server {SeracSettings.model_fields['serac_seedlink_server'].default}" in script


def test_a_detection_that_is_on_the_bus_twice_needs_one_alert_and_may_not_have_two() -> None:
    evidence = good()
    twice = [*evidence.detections, Detected("m1-again", "d1", at(101))]
    assert not failed(replace(evidence, detections=twice))
    second = [*evidence.alerts, AlertSeen("a2", "m1-again", "Test")]
    assert failed(replace(evidence, detections=twice, alerts=second)) == {7}


@pytest.mark.parametrize("cause", [None, "of-nothing"])
def test_an_alert_without_a_detection_or_that_cannot_be_read_fails_rule_7(
    cause: str | None,
) -> None:
    evidence = good()
    extra = AlertSeen("a9", cause, "Test" if cause else "unreadable")
    assert failed(replace(evidence, alerts=[*evidence.alerts, extra])) == {7}


def test_a_record_dated_in_the_future_hides_no_silent_stream() -> None:
    evidence = good()
    records = [r for r in evidence.records if not (r.stream == STREAMS[1] and r.end > at(100))]
    records.append(Record(STREAMS[1], at(86_400), 100, at(86_405), at(100)))
    assert 5 in failed(replace(evidence, records=records))


def test_a_link_that_died_without_being_killed_fails_rule_9() -> None:
    assert failed(replace(good(), started_again={"cap": 2})) == {9}


def test_a_bus_that_was_used_before_is_refused(tmp_path: Path) -> None:
    bus = InMemoryBus()
    for envelope in envelopes(T0, 1):
        bus.publish(envelope)
    with pytest.raises(ValueError, match="empty"):
        run_trial(PLAN, tmp_path / "t", Commands({}, [], []), bus, print)


def test_a_message_is_not_passed_over_when_the_bus_fails_while_the_trial_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailsOnce(InMemoryBus):
        calls = 0

        def read_after(self, topic: str, message_id: str | None, *, count: int = 1000) -> Any:
            if topic == topics.WAVEFORMS:
                self.calls += 1
                if self.calls == 2:
                    raise BusError("made up")
            return super().read_after(topic, message_id, count=count)

    bus = FailsOnce()
    for envelope in envelopes(T0, 20):
        bus.publish(envelope)
    monkeypatch.setattr(trials, "PAGE", 10)
    monkeypatch.setattr(trials, "_when", lambda _id: T0)
    reading = trials.Running(PLAN, tmp_path, Commands({}, [], []), bus, lambda _text: None)
    assert not reading.read_bus()
    assert reading.read_bus()
    assert len(reading.records) == 40
    for file in reading.files.values():
        file.close()


def test_a_supervisor_of_the_trial_ends_when_the_trial_is_gone(tmp_path: Path) -> None:
    with tempfile.TemporaryDirectory(dir="/tmp") as short, serving(f"{short}/bus") as url:
        program = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "serac.cli_stream",
                "supervise-stage",
                "detector",
                "--run-dir",
                str(tmp_path),
                "--with-parent",
            ],
            env=os.environ | {"SERAC_REDIS_URL": url},
            stdin=subprocess.PIPE,
        )
        try:
            end = time.monotonic() + 120
            while not ((note := read_note(tmp_path / "detector")) and note.pid):
                assert time.monotonic() < end
                time.sleep(0.2)
            assert program.stdin is not None
            program.stdin.close()  # what the end of the trial does, also by SIGKILL
            assert program.wait(timeout=120) == 0
        finally:
            if program.poll() is None:
                program.kill()
                program.wait()
