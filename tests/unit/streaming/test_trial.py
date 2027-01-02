"""The trial's judgement, against docs/CHAIN_TRIAL.md. Each test breaks one rule in a trial that
otherwise holds all of them."""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import typer
from made_up_bus import serving
from made_up_signal import envelopes
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.bus.in_memory import InMemoryBus
from serac.domain import topics
from serac.domain.seismic import Sncl
from serac.ports.bus import BusError
from serac.settings import SeracSettings, get_settings
from serac.streaming import trial as trials
from serac.streaming.supervisor import read_note
from serac.streaming.trial import (
    STOOD,
    AlertSeen,
    Answered,
    Commands,
    Detected,
    Disturbed,
    Evidence,
    KillDone,
    Record,
    TrialPlan,
    Unwatched,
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
    default = SeracSettings.model_fields["serac_seedlink_server"].default
    assert f'--server "${{SERAC_TRIAL_SERVERS:-{default}}}"' in script


def test_the_page_for_the_start_can_be_pasted_into_the_shell_of_a_mac(repo_root: Path) -> None:
    """Typed into zsh a `#` begins no comment, so its words went to the command as well, and a `*`
    that fits no file ends the command. And no Redis may be meant that could be another's."""
    page = (repo_root / "docs" / "CHAIN_TRIAL_START.md").read_text(encoding="utf-8")
    blocks = [part.split("```")[0] for part in page.split("```bash\n")[1:]]
    assert len(blocks) >= 5
    for line in "".join(blocks).splitlines():
        words = shlex.split(line)
        assert not any(word.startswith("#") for word in words), line
        bare = re.sub(r"'[^']*'|\"[^\"]*\"", "", line)
        assert not re.search(r"[*?\[]", bare.replace("$?", "")), line
        assert "6379" not in line and "localhost" not in line, line
    for line in "".join(blocks).splitlines():
        # The other way round the end of the terminal ends caffeinate, and the computer may sleep.
        assert "caffeinate" not in line or line.startswith("nohup caffeinate -i "), line
    for name in re.findall(r"(?:scripts|tests)/[\w/]+\.(?:sh|py)", "".join(blocks)):
        assert (repo_root / name).is_file(), name


def test_the_script_hands_everything_on_and_needs_the_name_of_a_redis(
    repo_root: Path, tmp_path: Path
) -> None:
    """In a folder of its own, where the program of the trial only says what it was given."""
    (tmp_path / "scripts").mkdir()
    script = tmp_path / "scripts" / "chain_trial.sh"
    script.write_bytes((repo_root / "scripts" / "chain_trial.sh").read_bytes())
    program = tmp_path / ".venv" / "bin" / "serac"
    program.parent.mkdir(parents=True)
    program.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    program.chmod(0o755)

    def said(*options: str, **env: str) -> list[str]:
        done = subprocess.run(
            ["sh", str(script), *options],
            env={"PATH": os.environ["PATH"]} | env,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.stdout.splitlines()

    assert said("a folder") == [], "the default is port 6379, which may be somebody else's"
    plain = said("a folder", SERAC_REDIS_URL="redis://h/0")
    assert plain[:4] == ["stream", "trial", "--out", "a folder"] and plain.count("--stream") == 12
    assert plain[5].startswith("geofon.gfz.de")
    short = said("x", "--duration", "9m", SERAC_REDIS_URL="r", SERAC_TRIAL_SERVERS="127.0.0.1:1")
    assert short[5] == "127.0.0.1:1" and short[6:8] == ["--duration", "9m"]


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


# ---------------------------------------------------------------- gap 302


def test_the_report_gives_the_delay_of_each_stream_and_no_verdict() -> None:
    evidence = good()
    slow = Record(STREAMS[0], at(1000), 100, at(1005), at(1105))
    report = judge(PLAN, replace(evidence, records=[*evidence.records, slow]))
    first, second = report.delays
    assert (first.stream, first.median_s, first.p95_s, first.worst_s) == (STREAMS[0], 1, 1, 100)
    assert second.worst_s == 1 and second.records == first.records - 1
    text = report_text(PLAN, report)
    assert f"| {STREAMS[0]} |" in text and "no delay is judged" in text
    assert report.passed, "a delay is a number, not a fault"


def test_a_stream_without_a_record_has_no_delay() -> None:
    evidence = good()
    records = [r for r in evidence.records if r.stream == STREAMS[0]]
    assert judge(PLAN, replace(evidence, records=records)).delays[1].median_s is None


def test_a_trial_whose_own_program_died_is_not_passed_and_says_how_long() -> None:
    evidence = replace(good(), unwatched=[Unwatched(at(1300), at(1420), "the program died")])
    report = judge(PLAN, evidence)
    assert {r.number for r in report.rules if not r.held} == {10}
    assert report.unwatched_s == 120
    assert "Nobody watched for 120 s" in report_text(PLAN, report)
    stood = replace(good(), unwatched=[Unwatched(at(1300), at(1370), STOOD)])
    assert judge(PLAN, stood).passed, "a program that stood for a minute did not die"
    assert failed(replace(good(), lost=["serac.waveforms"])) == {10}


def test_a_disturbance_has_to_be_seen_and_got_over() -> None:
    seen = Disturbed("feed-hangs", at(1500), at(1650), seen_within_s=120)
    answers = [
        answer((a.at - T0).total_seconds(), "nobody_is_listening", "feed")
        if 1560 <= (a.at - T0).total_seconds() < 1680
        else a
        for a in good().answers
    ]
    assert not failed(replace(good(), disturbances=[seen], answers=answers))
    assert failed(replace(good(), disturbances=[seen])) == {11}, "nobody saw it"
    late = [
        answer((a.at - T0).total_seconds(), "partly_blind")
        if 1650 <= (a.at - T0).total_seconds() < 2000
        else a
        for a in answers
    ]
    assert 11 in failed(replace(good(), disturbances=[seen], answers=late))


def dies_and_goes_on(tmp_path: Path, repo_root: Path, env: dict[str, str]) -> tuple[Path, str]:
    """Run the program, kill it while it works, and let a second run go on with the trial."""
    out = tmp_path / "trial"
    program = Path(__file__).with_name("trial_program.py")
    words = [sys.executable, str(program), "trial", str(out), str(repo_root)]
    words += ["150", "90", "10", "5"]
    first = subprocess.Popen(words, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        end = time.monotonic() + 120
        records = out / "records.csv"
        while not (records.exists() and records.stat().st_size > 2000):
            assert time.monotonic() < end and first.poll() is None
            time.sleep(0.5)
    finally:
        first.kill()
        first.wait()
    assert not (out / "report.md").exists()
    done = subprocess.run(
        [*words[:2], "resume", str(out)],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    return out, done.stdout[-3000:] + done.stderr[-3000:]


def test_the_program_dies_and_goes_on_with_the_same_trial(tmp_path: Path, repo_root: Path) -> None:
    with tempfile.TemporaryDirectory(dir="/tmp") as short, serving(f"{short}/bus") as url:
        env = os.environ | {"SERAC_REDIS_URL": url, "MADE_UP_BEFORE_S": "120"}
        out, said = dies_and_goes_on(tmp_path, repo_root, env)
        from serac.adapters.bus.redis_streams import RedisStreamsBus

        bus = RedisStreamsBus.from_url(url)
        on_bus = [s.message_id for s in bus.read_after(topics.WAVEFORMS, None, count=100_000)]
        bus.close()
    report = json.loads((out / "report.json").read_text())
    rules = {rule["number"]: rule["held"] for rule in report["rules"]}
    assert not rules[10] and not report["passed"], said
    assert rules[7] and rules[8] and rules[9], (out / "report.md").read_text()
    assert report["unwatched_s"] > 0 and "Nobody watched" in (out / "report.md").read_text()
    read = [line.split(",")[5] for line in (out / "records.csv").read_text().splitlines()]
    assert read == on_bus, "every record of the bus once, none made up"
    assert [kill["link"] for kill in report["kills"]] == list(LINKS), said
    assert "the program that started this one is gone" in (out / "feed.log").read_text()


def test_only_a_trial_that_was_begun_and_not_ended_can_be_gone_on_with(tmp_path: Path) -> None:
    for out in (tmp_path / "none", tmp_path):
        with pytest.raises(ValueError, match="no trial"):
            trials.run(PLAN, out, Commands({}, [], []), InMemoryBus(), print, resume=True)
    (tmp_path / "plan.json").write_text("{}", encoding="utf-8")
    (tmp_path / "report.md").write_text("done", encoding="utf-8")
    with pytest.raises(ValueError, match="has ended"):
        trials.run(PLAN, tmp_path, Commands({}, [], []), InMemoryBus(), print, resume=True)


def test_a_trial_is_not_gone_on_with_on_another_bus(tmp_path: Path) -> None:
    """In a new terminal SERAC_REDIS_URL is not set, and the default may be somebody else's."""
    (tmp_path / "plan.json").write_text('{"bus": "127.0.0.1:6399/0"}', encoding="utf-8")
    with pytest.raises(trials.RefusedError, match="begun on the bus 127"):
        trials.run(
            PLAN,
            tmp_path,
            Commands({}, [], []),
            InMemoryBus(),
            print,
            bus_name="localhost:6379/0",
            resume=True,
        )
    assert [p.name for p in tmp_path.iterdir()] == ["plan.json"]


def test_the_command_line_says_which_bus_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without it neither another trial nor another bus is noticed."""
    told: list[str] = []

    def run(*_: object, bus_name: str, **__: object) -> None:
        told.append(bus_name)
        raise trials.RefusedError("enough")

    monkeypatch.setenv("SERAC_REDIS_URL", "redis://127.0.0.1:1/3")
    monkeypatch.setattr(trials, "run", run)
    monkeypatch.setattr(signal, "signal", lambda *_: None)
    get_settings.cache_clear()
    try:
        with pytest.raises(typer.Exit):
            cli_stream._run_trial(PLAN, tmp_path, Commands({}, [], []), "")
    finally:
        get_settings.cache_clear()
    assert told == ["127.0.0.1:1/3"]


def test_two_trials_on_one_bus_are_refused_though_it_is_still_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Started twice within a second. Both found the bus empty, and both went on."""
    monkeypatch.setattr(trials, "LOCKS", tmp_path)
    nothing = Commands({}, [], [])
    with (
        trials._hold_bus("127.0.0.1:6399/0"),
        pytest.raises(trials.RefusedError, match="another trial runs"),
    ):
        trials.run(PLAN, tmp_path / "t", nothing, InMemoryBus(), print, bus_name="localhost:6399/0")
    assert not (tmp_path / "t").exists()
    for other in ("[::1]:6399/0", "127.1:6399/0"):
        with trials._hold_bus("127.0.0.1:6399/0"), pytest.raises(trials.RefusedError):
            trials._hold_bus(other)
    trials._hold_bus("127.0.0.1:6399/0").close()  # it is free again
    trials._hold_bus("127.0.0.1:6399/1").close()
    monkeypatch.setattr(trials, "LOCKS", tmp_path / "none")
    with pytest.raises(trials.RefusedError, match="cannot tell whether another trial"):
        trials._hold_bus("127.0.0.1:6399/0")


@pytest.mark.parametrize(
    ("url", "name"),
    [
        ("redis://somebody:secret@127.0.0.1:6399/2", "127.0.0.1:6399/2"),
        ("redis://localhost", "localhost:6379/0"),
        ("unix:///tmp/bus?db=1", "/tmp/bus/1"),
    ],
)
def test_the_bus_is_written_down_without_a_password(
    monkeypatch: pytest.MonkeyPatch, url: str, name: str
) -> None:
    monkeypatch.setenv("SERAC_REDIS_URL", url)
    get_settings.cache_clear()
    try:
        assert cli_stream._bus_name() == name
    finally:
        get_settings.cache_clear()


def test_a_half_written_line_is_taken_away_before_the_trial_goes_on(tmp_path: Path) -> None:
    path = tmp_path / "records.csv"
    path.write_text("a,b\nc,d\ne,", encoding="utf-8")
    assert trials.whole_lines(path) == ["a,b", "c,d"]
    assert path.read_text(encoding="utf-8") == "a,b\nc,d\n"


def test_the_program_does_its_disturbances_and_writes_them_down(
    tmp_path: Path, repo_root: Path
) -> None:
    """Too short for the chain to see any of them; that is what the judgement's tests are for."""
    out = tmp_path / "trial"
    program = Path(__file__).with_name("trial_program.py")
    with tempfile.TemporaryDirectory(dir="/tmp") as short:
        bus = subprocess.Popen(
            [sys.executable, str(program.with_name("made_up_bus.py")), f"{short}/bus"]
        )
        try:
            end = time.monotonic() + 60
            while not Path(f"{short}/bus").exists():
                assert time.monotonic() < end and bus.poll() is None
                time.sleep(0.1)
            env = os.environ | {
                "SERAC_REDIS_URL": f"unix://{short}/bus",
                "MADE_UP_BEFORE_S": "120",
                "MADE_UP_BUS_PID": str(bus.pid),
                "MADE_UP_LINE": f"{short}/line-lost",
                "MADE_UP_DISTURB": "feed-hangs:60:15,line-lost:80:10,bus-gone:95:8",
            }
            done = subprocess.run(
                [
                    sys.executable,
                    str(program),
                    "trial",
                    str(out),
                    str(repo_root),
                    "125",
                    "20",
                    "10",
                    "5",
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
            )
        finally:
            bus.send_signal(signal.SIGCONT)
            bus.kill()
            bus.wait()
    said = done.stdout[-3000:] + done.stderr[-3000:]
    assert done.returncode in (0, 3), said
    noted = [json.loads(x) for x in (out / "disturbances.jsonl").read_text().splitlines()]
    assert [one["name"] for one in noted] == ["feed-hangs", "line-lost", "bus-gone"], said
    report = json.loads((out / "report.json").read_text())
    held = {rule["number"] for rule in report["rules"] if rule["held"]}
    assert {7, 8, 9, 10} <= held, (out / "report.md").read_text()


def test_a_start_that_nobody_explains_is_seen_though_the_run_gave_no_sign(tmp_path: Path) -> None:
    """A run that dies while it reads the bus back never says that it lives. Its supervisor
    counted it."""
    running = trials.Running(PLAN, tmp_path, Commands({}, [], []), InMemoryBus(), lambda _: None)
    running.sessions = [T0]
    running.kills = [KillDone("detector", at(600), None)]
    running.starts = {(T0, "detector"): 3, (T0, "cap"): 1}
    assert running.started_again() == {"detector": 1, "cap": 0}


def test_what_the_bus_loses_while_the_trial_runs_is_noticed(tmp_path: Path) -> None:
    class Loses(InMemoryBus):
        def empty(self, topic: str) -> None:
            self._logs[topic] = []

    bus = Loses()
    for envelope in envelopes(T0, 3):
        bus.publish(envelope)
    running = trials.Running(PLAN, tmp_path, Commands({}, [], []), bus, lambda _: None)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(trials, "_when", lambda _id: T0)
        assert running.read_bus() and not running.lost
        bus.empty(topics.WAVEFORMS)
        assert running.read_bus() and running.lost == [topics.WAVEFORMS]
    running.close()


def test_a_trial_gone_on_with_after_its_end_counts_no_time_after_it(tmp_path: Path) -> None:
    started = datetime.now(tz=UTC) - timedelta(days=7)
    (tmp_path / "plan.json").write_text(json.dumps({"started": started.isoformat()}))
    (tmp_path / "watched").write_text((started + timedelta(seconds=2000)).isoformat())
    report = run_trial(PLAN, tmp_path, Commands({}, [], []), InMemoryBus(), print, resume=True)
    assert report.unwatched_s == pytest.approx(PLAN.duration_s - 2000)
    silent = next(rule for rule in report.rules if rule.number == 6)
    assert "the longest 2400 s" in silent.detail


def test_the_report_says_how_long_the_chain_did_not_listen() -> None:
    answers = [
        answer((a.at - T0).total_seconds(), "partly_blind")
        if (a.at - T0).total_seconds() < 300
        else a
        for a in good().answers
    ]
    report = judge(PLAN, replace(good(), answers=answers))
    assert report.longest_not_listening_s == 330
    assert "Longest without an answer that said listening: 330 s" in report_text(PLAN, report)
