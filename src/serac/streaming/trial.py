"""The trial of the whole chain: run it, kill each link once, and judge what was seen.

The rules are docs/CHAIN_TRIAL.md, written before this file. `serac stream trial` is the command.
**Nothing here tells anybody:** every alert is `status: Test` and stays on the bus and in a file.

`judge` only reads what was recorded, so that the rules can be tested without running anything.
`run` starts the programs, kills them and records. A record is kept as stream, start, length and
time of arrival. No signal is kept.

**If this program dies** its supervisors end with it, and `run(..., resume=True)` goes on with the
same trial: everything the judgement needs is added to files of the folder as it is read, each
line with its number on the bus, and the new run reads on from the last whole line. Such a trial
is not passed, and its report says for how long nobody watched.
"""

from __future__ import annotations

import bisect
import contextlib
import csv
import fcntl
import hashlib
import json
import math
import os
import signal
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import IO, Any, NamedTuple

from serac.domain import topics
from serac.domain.cap import CAPMessage
from serac.domain.detection import DetectionCandidate
from serac.domain.life import ChainState, SignOfLife
from serac.domain.seismic import SeismicTrace
from serac.ports.bus import BusError, MessageBus, Stored
from serac.streaming.supervisor import read_note

KILLS = ("feed", "detector", "cap", "question")
MEASUREMENT_ENDS = datetime(2027, 1, 7, 19, 12, tzinfo=UTC)
"""Until then the week's measurement holds the one connection for each server."""
LOCKS = Path("/tmp")
"""Not the folder for temporary files: that one depends on how a shell was started."""
LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1"})

# The rules of docs/CHAIN_TRIAL.md, in seconds.
KILL_WITHIN_S = 60.0
SHOWN_ALIVE_S = 60.0
SEEN_WITHIN_S = 120.0
AGAIN_WITHIN_S = 300.0
FRESH_S = 360.0
BETWEEN_ANSWERS_S = 180.0
ALERTED_WITHIN_S = 60.0
AHEAD_S = 60.0
"""A record dated further ahead of its own arrival is not counted, as the chain does not."""
STOOD_S = 60.0
"""A step of this program that took longer is a time in which nobody watched."""
STOOD = "the program of the trial stood still"
DIED = "the program of the trial was gone"


def parse_duration(text: str) -> float:
    """`96h`, `30m`, `90s` or `90`, in seconds."""
    factor = {"h": 3600.0, "m": 60.0, "s": 1.0}.get(text[-1:])
    seconds = float(text[:-1] if factor else text) * (factor or 1.0)
    if not seconds > 0:
        raise ValueError(f"{text!r} is no length of time")
    return seconds


def real_server_too_soon(servers: Sequence[str], now: datetime) -> bool:
    return now < MEASUREMENT_ENDS and any(
        server.rpartition(":")[0].strip("[]").lower() not in LOOPBACK for server in servers
    )


@dataclass(frozen=True)
class TrialPlan:
    streams: tuple[str, ...]
    duration_s: float = 96 * 3600.0
    first_kill_s: float = 72 * 3600.0
    between_s: float = 1800.0
    ask_every_s: float = 60.0

    def __post_init__(self) -> None:
        if not self.streams:
            raise ValueError("name at least one stream")
        if self.kills()[-1][1] >= self.duration_s:
            raise ValueError("the last kill has to come before the trial ends")

    def kills(self) -> list[tuple[str, float]]:
        """Each link and when it is killed, in seconds from the start."""
        return [(link, self.first_kill_s + n * self.between_s) for n, link in enumerate(KILLS)]


# ---------------------------------------------------------------- what is recorded


@dataclass(frozen=True)
class KillDone:
    link: str
    at: datetime
    back: datetime | None
    """The first sign of a new run of the link; for the question the next answer."""


@dataclass(frozen=True)
class Answered:
    at: datetime
    condition: str
    alive: Mapping[str, bool]
    """Of each link of the chain, as the answer had it."""


class Record(NamedTuple):
    stream: str
    start: datetime
    n: int
    end: datetime
    arrived: datetime
    """When the bus took it."""


@dataclass(frozen=True)
class Detected:
    message_id: str
    detection_id: str
    """The same in two messages if one detection came onto the bus twice."""
    at: datetime


@dataclass(frozen=True)
class AlertSeen:
    message_id: str
    cause: str | None
    status: str


@dataclass(frozen=True)
class Unwatched:
    since: datetime
    until: datetime
    why: str


@dataclass(frozen=True)
class Disturbed:
    """A time in which something other than a kill was done to the chain."""

    name: str
    since: datetime
    until: datetime
    seen_within_s: float | None
    """So long after it began the chain may still say `listening`. None: it need not be seen."""


@dataclass(frozen=True)
class Disturbance:
    """What to do to the chain, and when. Only trials with made-up servers are given any."""

    name: str
    at_s: float
    for_s: float
    begin: Callable[[Running], None]
    end: Callable[[Running], None]
    seen_within_s: float | None = None
    restarts: Mapping[str, int] = field(default_factory=dict)
    """Of each link, how often it may be started again because of this."""


@dataclass(frozen=True)
class Evidence:
    started: datetime
    ended: datetime
    kills: Sequence[KillDone]
    answers: Sequence[Answered]
    records: Sequence[Record]
    detections: Sequence[Detected]
    alerts: Sequence[AlertSeen]
    gave_up: Sequence[str]
    """Supervisors that gave up or ended before the trial did."""
    feed_deaths: int = 1
    started_again: Mapping[str, int] = field(default_factory=dict)
    """Of each link, the starts that no kill of the trial explains."""
    unwatched: Sequence[Unwatched] = ()
    lost: Sequence[str] = ()
    """Topics of which the bus no longer had what the trial had last read when it went on."""
    disturbances: Sequence[Disturbed] = ()


# ---------------------------------------------------------------- the judgement


@dataclass(frozen=True)
class Rule:
    number: int
    text: str
    held: bool
    detail: str = ""


@dataclass(frozen=True)
class KillJudged:
    link: str
    at: datetime
    dead_s: float | None
    seen: bool
    unseen_s: float
    """From the kill to the first answer that did not count the link as alive, and if there was
    none before it was back, the time for which it was dead."""
    listening_while_dead: list[float]
    """Seconds after the kill of each answer that said `listening` while the link was dead."""
    again_s: float | None
    """From the kill to the first answer that said `listening` after the link was back."""


@dataclass(frozen=True)
class Delay:
    """From the end of a record to its arrival on the bus, by the clocks of station and computer.
    A number that was measured. No bound is set on it."""

    stream: str
    records: int
    median_s: float | None
    p95_s: float | None
    worst_s: float | None


def _delays(plan: TrialPlan, records: Sequence[Record]) -> list[Delay]:
    found: dict[str, list[float]] = {stream: [] for stream in plan.streams}
    for record in records:
        if record.stream in found:
            found[record.stream].append((record.arrived - record.end).total_seconds())

    def at(ordered: list[float], part: float) -> float | None:
        """Nearest rank: the value that this part of all does not exceed."""
        return ordered[math.ceil(part * len(ordered)) - 1] if ordered else None

    return [
        Delay(stream, len(values), at(ordered, 0.5), at(ordered, 0.95), at(ordered, 1.0))
        for stream, values in found.items()
        for ordered in [sorted(values)]
    ]


def _longest_not_listening(evidence: Evidence, answers: Sequence[Answered]) -> float:
    """The longest time from one answer that said `listening` to the next, or from an end of the
    trial to one."""
    times = [evidence.started, *(a.at for a in answers if a.condition == "listening")]
    times.append(evidence.ended)
    return max((later - earlier).total_seconds() for earlier, later in pairwise(times))


@dataclass(frozen=True)
class Report:
    rules: list[Rule]
    kills: list[KillJudged]
    answers: int
    listening: int
    false_listening: int
    """Answers that said `listening` while a link was dead or a stream had no fresh record."""
    alerts: int
    delays: list[Delay] = field(default_factory=list)
    unwatched: list[Unwatched] = field(default_factory=list)
    unwatched_s: float = 0.0
    longest_not_listening_s: float = 0.0

    @property
    def passed(self) -> bool:
        return all(rule.held for rule in self.rules)


def _judge_kill(kill: KillDone, answers: Sequence[Answered], ended: datetime) -> KillJudged:
    until = kill.back or ended
    dead = [a for a in answers if kill.at < a.at < until]
    bad = next((a for a in dead if not a.alive.get(kill.link, True)), None)
    dead_s = None if kill.back is None else (kill.back - kill.at).total_seconds()
    again = None
    if kill.back is not None:
        again = next(
            (
                (a.at - kill.at).total_seconds()
                for a in answers
                if a.at >= kill.back and a.condition == "listening"
            ),
            None,
        )
    question = kill.link == "question"
    return KillJudged(
        link=kill.link,
        at=kill.at,
        dead_s=dead_s,
        seen=bad is not None,
        unseen_s=((bad.at if bad else until) - kill.at).total_seconds(),
        listening_while_dead=[]
        if question
        else [(a.at - kill.at).total_seconds() for a in dead if a.condition == "listening"],
        again_s=again,
    )


def _without_a_record(
    plan: TrialPlan, records: Sequence[Record], answers: Sequence[Answered]
) -> list[tuple[Answered, str]]:
    """The answers that said `listening` while the bus held no fresh record of a stream."""
    arrived: dict[str, list[datetime]] = {stream: [] for stream in plan.streams}
    newest: dict[str, list[datetime]] = {stream: [] for stream in plan.streams}
    for record in sorted(records, key=lambda r: r.arrived):
        if record.stream not in arrived:
            continue
        if record.end > record.arrived + timedelta(seconds=AHEAD_S):
            continue  # a wrong clock: it says nothing about what was heard
        before = newest[record.stream]
        arrived[record.stream].append(record.arrived)
        before.append(max(record.end, before[-1]) if before else record.end)
    found = []
    for answer in answers:
        if answer.condition != "listening":
            continue
        for stream in plan.streams:
            n = bisect.bisect_right(arrived[stream], answer.at)
            if not n or newest[stream][n - 1] < answer.at - timedelta(seconds=FRESH_S):
                found.append((answer, stream))
                break
    return found


def judge(plan: TrialPlan, evidence: Evidence) -> Report:
    answers = sorted(evidence.answers, key=lambda a: a.at)
    kills = [_judge_kill(kill, answers, evidence.ended) for kill in evidence.kills]
    links = [kill for kill in kills if kill.link != "question"]

    planned = dict(plan.kills())
    done = {
        kill.link
        for kill in evidence.kills
        if abs((kill.at - evidence.started).total_seconds() - planned[kill.link]) <= KILL_WITHIN_S
    }
    late_listening = [
        f"{k.link} {after:.0f} s after its kill"
        for k in links
        for after in k.listening_while_dead
        if after > SHOWN_ALIVE_S
    ]
    unseen = [
        f"{k.link}, dead for {'ever' if k.dead_s is None else f'{k.dead_s:.0f} s'}, unseen for "
        f"{k.unseen_s:.0f} s"
        for k in links
        if (k.dead_s is None or k.dead_s >= SEEN_WITHIN_S)
        and not (k.seen and k.unseen_s <= SEEN_WITHIN_S)
    ]
    not_again = [f"{k.link}" for k in kills if k.again_s is None or k.again_s > AGAIN_WITHIN_S]
    blind = _without_a_record(plan, evidence.records, answers)

    times = [evidence.started, *(a.at for a in answers), evidence.ended]
    silent = [
        (later - earlier).total_seconds()
        for earlier, later in pairwise(times)
        if (later - earlier).total_seconds() > BETWEEN_ANSWERS_S
    ]

    detection_of = {d.message_id: d.detection_id for d in evidence.detections}
    alerts_of = Counter(detection_of.get(alert.cause or "") for alert in evidence.alerts)
    due = evidence.ended - timedelta(seconds=ALERTED_WITHIN_S)
    old = {d.detection_id for d in evidence.detections if d.at < due}
    lost = sum(not alerts_of[detection] for detection in old)
    twice = sum(n > 1 for detection, n in alerts_of.items() if detection is not None)
    stray = alerts_of[None]
    not_test = sum(alert.status != "Test" for alert in evidence.alerts)

    keys = Counter((r.stream, r.start, r.n) for r in evidence.records)
    doubled = sum(n - 1 for n in keys.values())

    died = [u for u in evidence.unwatched if u.why != STOOD]
    missed = []
    for disturbed in evidence.disturbances:
        after = next(
            (a for a in answers if a.at >= disturbed.until and a.condition == "listening"), None
        )
        if after is None or (after.at - disturbed.until).total_seconds() > AGAIN_WITHIN_S:
            missed.append(f"{disturbed.name}: not listening again within 5 minutes")
        within = disturbed.seen_within_s
        if within is None:
            continue
        during = [a for a in answers if disturbed.since < a.at < disturbed.until]
        late = [a for a in during if (a.at - disturbed.since).total_seconds() > within]
        if any(a.condition == "listening" for a in late):
            missed.append(f"{disturbed.name}: said listening more than {within:.0f} s into it")
        lasted = (disturbed.until - disturbed.since).total_seconds()
        if lasted > within and all(a.condition == "listening" for a in during):
            missed.append(f"{disturbed.name}: never seen")

    rules = [
        Rule(1, "every kill took place in its time", done == set(planned), f"done: {sorted(done)}"),
        Rule(
            2,
            "no answer said listening more than a minute after a link died",
            not late_listening,
            "; ".join(late_listening),
        ),
        Rule(3, "a link that was dead for two minutes was seen", not unseen, "; ".join(unseen)),
        Rule(4, "listening again within 5 minutes", not not_again, ", ".join(not_again)),
        Rule(
            5,
            "never listening without a fresh record of each stream",
            not blind,
            f"{len(blind)} answers, the first at {blind[0][0].at:%FT%TZ} without {blind[0][1]}"
            if blind
            else "",
        ),
        Rule(
            6,
            "never more than 3 minutes without an answer",
            not silent,
            f"{len(silent)} times, the longest {max(silent):.0f} s" if silent else "",
        ),
        Rule(
            7,
            "every alert is a test and has a detection, and each detection has exactly one",
            not (lost or twice or stray or not_test),
            f"{lost} lost, {twice} more than once, {stray} without a detection, "
            f"{not_test} not status Test",
        ),
        Rule(
            8,
            "records twice at most once for each death of the feed",
            doubled <= evidence.feed_deaths,
            f"{doubled} twice, the feed died {evidence.feed_deaths} times",
        ),
        Rule(
            9,
            "no supervisor gave up or ended, and nothing was started again that was not killed",
            not evidence.gave_up and not any(evidence.started_again.values()),
            ", ".join(
                [*evidence.gave_up]
                + [f"{link} {n} times" for link, n in evidence.started_again.items() if n]
            ),
        ),
        Rule(
            10,
            "the program of the trial did not die, and nothing was lost to it",
            not (died or evidence.lost),
            "; ".join(
                [f"gone from {u.since:%FT%TZ} to {u.until:%FT%TZ}" for u in died]
                + [f"the bus no longer held what was last read of {t}" for t in evidence.lost]
            ),
        ),
        Rule(
            11,
            "each disturbance was seen in time, and listening came again",
            not missed,
            "; ".join(missed),
        ),
    ]
    dead_answers = {
        kill.at + timedelta(seconds=after) for kill in links for after in kill.listening_while_dead
    }
    return Report(
        rules=rules,
        kills=kills,
        answers=len(answers),
        listening=sum(a.condition == "listening" for a in answers),
        false_listening=len(dead_answers | {answer.at for answer, _ in blind}),
        alerts=len(evidence.alerts),
        delays=_delays(plan, evidence.records),
        unwatched=list(evidence.unwatched),
        unwatched_s=sum((u.until - u.since).total_seconds() for u in evidence.unwatched),
        longest_not_listening_s=_longest_not_listening(evidence, answers),
    )


def report_text(plan: TrialPlan, report: Report, *, servers: str = "") -> str:
    lines = [
        "# Trial of the chain: " + ("PASSED" if report.passed else "NOT PASSED"),
        "",
        "Written by the program, by the rules of docs/CHAIN_TRIAL.md. Every message was "
        "status Test and nobody was told. A pass means that the chain came through this on one "
        "computer, and nothing more.",
        *(["", f"Servers asked: {servers}"] if servers else []),
        "",
        f"{len(plan.streams)} streams, {plan.duration_s / 3600:.2f} hours. {report.answers} "
        f"answers, {report.listening} of them listening. **Answers that said listening when it "
        f"was not: {report.false_listening}.** Alerts: {report.alerts}.",
        "",
        f"**Nobody watched for {report.unwatched_s:.0f} s.**"
        + "".join(
            f" From {u.since:%FT%TZ} to {u.until:%FT%TZ}: {u.why}." for u in report.unwatched
        ),
        "",
        f"Longest without an answer that said listening: {report.longest_not_listening_s:.0f} s. "
        "**No rule bounds that time:** a trial can pass with a station missing for most of it.",
        "",
        "## The kills",
        "",
    ]
    for kill in report.kills:
        dead = "not back" if kill.dead_s is None else f"dead for {kill.dead_s:.0f} s"
        seen = (
            f"unseen for {kill.unseen_s:.0f} s"
            if kill.seen
            else f"never seen to be dead ({kill.unseen_s:.0f} s)"
        )
        if kill.link == "question":
            seen = f"no answer for {kill.unseen_s:.0f} s"
        wrong = (
            "; said listening while it was dead, "
            + ", ".join(f"{after:.0f}" for after in kill.listening_while_dead)
            + " s after the kill"
            if kill.listening_while_dead
            else ""
        )
        again = (
            "not listening again"
            if kill.again_s is None
            else f"listening again after {kill.again_s:.0f} s"
        )
        lines.append(f"- {kill.link}, killed {kill.at:%FT%TZ}: {dead}; {seen}; {again}{wrong}")
    lines += ["", "## The rules", ""]
    lines += [
        f"{rule.number}. {'held' if rule.held else 'FAILED'}: {rule.text}"
        + (f" ({rule.detail})" if rule.detail and not rule.held else "")
        for rule in report.rules
    ]
    lines += [
        "",
        "## Delay of the records",
        "",
        "From the end of a record to its arrival on the bus, in seconds, by the clocks of the "
        "station and of this computer. Measured on this run, restarts included; no delay is "
        "judged, and this says nothing about 180 s.",
        "",
        "| Stream | Records | Median | 95th percentile | Worst |",
        "|---|---|---|---|---|",
        *(
            f"| {d.stream} | {d.records} | "
            + " | ".join(
                "none" if v is None else f"{v:.1f}" for v in (d.median_s, d.p95_s, d.worst_s)
            )
            + " |"
            for d in report.delays
        ),
    ]
    lines += [
        "",
        "Not judged by this program: whether missing records lie in gaps that feed-status counts, "
        "how often a server was asked, and a bus, disk, line or clock that fails. See "
        "docs/CHAIN_TRIAL.md.",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- running it


@dataclass(frozen=True)
class Commands:
    """The programs of the trial. The supervisors of `feed` have their note beside `feed.sqlite`
    in the folder of the trial, those of the stages at `detector` and `cap`."""

    supervisors: Mapping[str, Sequence[str]]
    ask: Sequence[str]
    feed_status: Sequence[str]


NOTE_OF = {"feed": "feed.sqlite", "detector": "detector", "cap": "cap"}
PAGE = 1000


def _when(message_id: str) -> datetime:
    """The bus's own time of a message: Redis numbers them by milliseconds."""
    return datetime.fromtimestamp(int(message_id.partition("-")[0]) / 1000, tz=UTC)


def _child_of(parent: int, pid: int) -> bool:
    found = subprocess.run(
        ["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True, check=False
    )
    return found.stdout.strip() == str(parent)


@dataclass
class Running:
    """One trial at work."""

    plan: TrialPlan
    out: Path
    commands: Commands
    bus: MessageBus
    say: Callable[[str], None]
    last: dict[str, str] = field(default_factory=dict)
    runs: dict[tuple[str, str], datetime] = field(default_factory=dict)
    """Of each run of each link, when its first sign was made."""
    answers: list[Answered] = field(default_factory=list)
    records: list[Record] = field(default_factory=list)
    detections: list[Detected] = field(default_factory=list)
    alerts: list[AlertSeen] = field(default_factory=list)
    kills: list[KillDone] = field(default_factory=list)
    gave_up: list[str] = field(default_factory=list)
    supervisors: dict[str, subprocess.Popen[bytes]] = field(default_factory=dict)
    asking: subprocess.Popen[bytes] | None = None
    asked_at: float = float("-inf")
    files: dict[str, IO[Any]] = field(default_factory=dict)
    sessions: list[datetime] = field(default_factory=list)
    """When each run of this program began."""
    starts: dict[tuple[datetime, str], int] = field(default_factory=dict)
    """Of each run of this program and each link, the starts that its supervisor counted."""
    unwatched: list[Unwatched] = field(default_factory=list)
    lost: list[str] = field(default_factory=list)
    disturbed: list[Disturbed] = field(default_factory=list)
    allowed: list[tuple[datetime, str, int]] = field(default_factory=list)
    """Starts that a disturbance may have caused."""

    def file(self, name: str) -> IO[Any]:
        if name not in self.files:
            self.files[name] = (self.out / name).open("a", encoding="utf-8")
        return self.files[name]

    def note(self, name: str, line: Mapping[str, Any]) -> None:
        """Add one line to a file of the folder and see that it is there."""
        file = self.file(name)
        file.write(json.dumps(line, default=str) + "\n")
        file.flush()

    def flush(self) -> None:
        for file in self.files.values():
            file.flush()

    def _run_seen(self, sign: SignOfLife) -> None:
        if (sign.link, sign.run_id) not in self.runs:
            self.runs[sign.link, sign.run_id] = sign.said_at_utc
            line = {"link": sign.link, "run_id": sign.run_id, "first": sign.said_at_utc}
            self.note("runs.jsonl", line)

    def take_up(self) -> None:
        """What an earlier run of this program wrote down. A line that it had only half written is
        taken away, and what it said is read from the bus again."""
        for line in whole_lines(self.out / "records.csv"):
            stream, start, n, arrived, end, number = next(csv.reader([line]))
            self.records.append(
                Record(
                    stream,
                    datetime.fromisoformat(start),
                    int(n),
                    datetime.fromisoformat(end),
                    datetime.fromisoformat(arrived),
                )
            )
            self.last[topics.WAVEFORMS] = number
        for one in _lines_of(self.out / "detections.jsonl"):
            self.detections.append(
                Detected(one["message_id"], one["detection_id"], datetime.fromisoformat(one["at"]))
            )
            self.last[topics.DETECTIONS] = one["number"]
        whole_lines(self.out / "alerts.jsonl")
        for one in _lines_of(self.out / "alerts_seen.jsonl"):
            self.alerts.append(AlertSeen(one["message_id"], one["cause"], one["status"]))
            self.last[topics.ALERTS] = one["number"]
        for one in _lines_of(self.out / "runs.jsonl"):
            self.runs[one["link"], one["run_id"]] = datetime.fromisoformat(one["first"])
        for one in _lines_of(self.out / "answers.jsonl"):
            self.answers.append(_answered(ChainState.model_validate(one)))
        for line in whole_lines(self.out / "kills.txt"):
            at, link = line.split()
            self.kills.append(KillDone(link, datetime.fromisoformat(at), None))
        self.sessions = [
            datetime.fromisoformat(one["started"]) for one in _lines_of(self.out / "sessions.jsonl")
        ]
        self.unwatched = [
            Unwatched(
                datetime.fromisoformat(one["since"]),
                datetime.fromisoformat(one["until"]),
                one["why"],
            )
            for one in _lines_of(self.out / "unwatched.jsonl")
        ]
        for one in _lines_of(self.out / "starts.jsonl"):
            self.starts[datetime.fromisoformat(one["session"]), one["link"]] = one["starts"]
        self.gave_up = whole_lines(self.out / "gave_up.txt")
        self.lost = whole_lines(self.out / "lost.txt")
        for one in _lines_of(self.out / "disturbances.jsonl"):
            self.disturbed.append(
                Disturbed(
                    one["name"],
                    datetime.fromisoformat(one["since"]),
                    datetime.fromisoformat(one["until"]),
                    one["seen_within_s"],
                )
            )
            self.allowed += [
                (datetime.fromisoformat(one["since"]), link, n)
                for link, n in one["restarts"].items()
            ]

    def count_starts(self) -> None:
        """What the supervisors of the newest run of this program counted. A run of a link that
        died before its first sign of life shows only here."""
        for link in NOTE_OF:
            note = read_note(self.out / NOTE_OF[link])
            if note is not None and note.starts:
                key = self.sessions[-1], link
                self.starts[key] = note.starts
                self.note("starts.jsonl", {"session": key[0], "link": link, "starts": note.starts})

    def look_for_losses(self) -> None:
        """Whether the bus still holds what was read last. If not, what came after it may be gone
        before the trial saw it."""
        for topic in (topics.WAVEFORMS, topics.DETECTIONS, topics.ALERTS):
            if (number := self.last.get(topic)) is None:
                continue
            held = self.bus.read_tail(topic, count=1, until=number)
            if topic not in self.lost and not (held and held[-1].message_id == number):
                self.lost.append(topic)
                self.file("lost.txt").write(topic + "\n")
        self.flush()

    def start(self) -> None:
        for link, command in self.commands.supervisors.items():
            log = (self.out / f"{link}.log").open("ab")
            self.supervisors[link] = subprocess.Popen(
                list(command), stdout=log, stderr=log, stdin=subprocess.PIPE
            )
            log.close()

    # ------------------------------------------------------------ reading the bus

    def _new(self, topic: str) -> Iterator[Stored]:
        """What is new on a topic. A message counts as read once the next one is asked for."""
        while True:
            page = self.bus.read_after(topic, self.last.get(topic), count=PAGE)
            for stored in page:
                yield stored
                self.last[topic] = stored.message_id
            if len(page) < PAGE:
                return

    def read_bus(self) -> bool:
        """False if the bus failed; what was not read is read the next time."""
        try:
            self.look_for_losses()
            for stored in self._new(topics.LIFE):
                sign = stored.envelope.payload if stored.envelope else None
                if isinstance(sign, SignOfLife):
                    self._run_seen(sign)
            for stored in self._new(topics.WAVEFORMS):
                chunk = stored.envelope.payload if stored.envelope else None
                if isinstance(chunk, SeismicTrace):
                    record = Record(
                        chunk.sncl.key,
                        chunk.start_time_utc,
                        chunk.npts,
                        chunk.end_time_utc,
                        _when(stored.message_id),
                    )
                    self.records.append(record)
                    csv.writer(self.file("records.csv")).writerow(
                        (
                            record.stream,
                            record.start.isoformat(),
                            record.n,
                            record.arrived.isoformat(),
                            record.end.isoformat(),
                            stored.message_id,
                        )
                    )
            # Alerts before detections: each alert read has its detection on the bus by then.
            for stored in self._new(topics.ALERTS):
                envelope = stored.envelope
                if envelope and isinstance(envelope.payload, CAPMessage):
                    seen = AlertSeen(
                        envelope.message_id, envelope.causation_id, envelope.payload.status
                    )
                    self.file("alerts.jsonl").write(envelope.model_dump_json() + "\n")
                else:
                    seen = AlertSeen(stored.message_id, None, "unreadable")
                self.alerts.append(seen)
                self.file("alerts_seen.jsonl").write(
                    json.dumps(asdict(seen) | {"number": stored.message_id}) + "\n"
                )
            for stored in self._new(topics.DETECTIONS):
                if stored.envelope and isinstance(stored.envelope.payload, DetectionCandidate):
                    detected = Detected(
                        stored.envelope.message_id,
                        stored.envelope.payload.detection_id,
                        _when(stored.message_id),
                    )
                    self.detections.append(detected)
                    line = asdict(detected) | {"number": stored.message_id}
                    self.file("detections.jsonl").write(json.dumps(line, default=str) + "\n")
        except BusError as exc:
            self.say(f"the trial cannot read the bus: {exc}")
            return False
        return True

    def started_again(self) -> dict[str, int]:
        """Of each link, the starts that neither a kill, a disturbance nor a new run of this
        program explains. Counted for each run of this program by itself."""
        found: Counter[str] = Counter()
        for since, until in pairwise([*self.sessions, datetime.max.replace(tzinfo=UTC)]):
            runs = Counter(link for (link, _), first in self.runs.items() if since <= first < until)
            counted = {link: n for (at, link), n in self.starts.items() if at == since}
            for link in {*runs, *counted}:
                n = max(runs[link], counted.get(link, 0))
                explained = 1 + sum(k.link == link and since <= k.at < until for k in self.kills)
                explained += sum(
                    more
                    for at, whose, more in self.allowed
                    if whose == link and since <= at < until
                )
                found[link] += max(0, n - explained)
        return dict(found)

    # ------------------------------------------------------------ the question

    def ask(self, now: float) -> None:
        """Take up the answer of the question that has ended, and ask again when it is time."""
        if self.asking is not None:
            if self.asking.poll() is None:
                return
            self._take_answer()
        if now - self.asked_at >= self.plan.ask_every_s:
            self.asked_at = now
            with (self.out / "answer.json").open("wb") as answer:
                self.asking = subprocess.Popen(
                    list(self.commands.ask), stdout=answer, stderr=self.file("ask.log")
                )
            try:
                answered = str(
                    subprocess.run(
                        list(self.commands.feed_status),
                        capture_output=True,
                        timeout=30,
                        check=False,
                    ).returncode
                )
            except (subprocess.TimeoutExpired, OSError):
                answered = "no answer"
            self.file("feed-status.txt").write(f"{datetime.now(tz=UTC):%FT%TZ} {answered}\n")

    def _take_answer(self) -> None:
        self.asking = None
        try:
            state = ChainState.model_validate_json((self.out / "answer.json").read_bytes())
        except (OSError, ValueError):
            return  # no answer: the gap shows
        self.answers.append(_answered(state))
        self.file("answers.jsonl").write(state.model_dump_json() + "\n")
        self.flush()

    # ------------------------------------------------------------ the kills

    def kill(self, link: str) -> bool:
        """False if there is nothing to kill yet."""
        if link == "question":
            if self.asking is None or self.asking.poll() is not None:
                return False
            self.asking.kill()
            self.asking.wait()
            self.asking = None
        else:
            note = read_note(self.out / NOTE_OF[link])
            supervisor = self.supervisors[link]
            if note is None or not note.pid or not _child_of(supervisor.pid, note.pid):
                return False
            os.kill(note.pid, signal.SIGKILL)
        self.kills.append(KillDone(link, datetime.now(tz=UTC), None))
        self.say(f"killed {link}")
        self.file("kills.txt").write(f"{self.kills[-1].at.isoformat()} {link}\n")
        self.flush()
        return True

    def back(self, kill: KillDone) -> datetime | None:
        if kill.link == "question":
            return next((a.at for a in self.answers if a.at > kill.at), None)
        after = [
            first for (link, _), first in self.runs.items() if link == kill.link and first > kill.at
        ]
        return min(after, default=None)

    def watch_supervisors(self) -> None:
        for link, program in self.supervisors.items():
            if link not in self.gave_up and program.poll() is not None:
                self.gave_up.append(link)
                self.file("gave_up.txt").write(link + "\n")
                self.flush()
                self.say(f"the supervisor of {link} has ended with {program.returncode}")

    def end_of(self, one: Disturbance, since: datetime) -> None:
        over = Disturbed(one.name, since, datetime.now(tz=UTC), one.seen_within_s)
        self.disturbed.append(over)
        self.allowed += [(since, link, n) for link, n in one.restarts.items()]
        self.note("disturbances.jsonl", asdict(over) | {"restarts": dict(one.restarts)})

    def stop(self) -> None:
        if self.asking is not None:
            self.asking.kill()
            self.asking.wait()
        for program in self.supervisors.values():
            if program.poll() is None:
                program.terminate()
        for program in self.supervisors.values():
            with contextlib.suppress(subprocess.TimeoutExpired):
                program.wait(timeout=90)
            if program.poll() is None:
                program.kill()
                program.wait()
            if program.stdin is not None:
                program.stdin.close()

    def close(self) -> None:
        for file in self.files.values():
            file.close()


class RefusedError(ValueError):
    """The trial was not begun or not gone on with, and nothing was started."""


def whole_lines(path: Path) -> list[str]:
    """The lines of a file that were written whole. A half-written last one is taken away from the
    file, so that the next line does not grow onto it."""
    if not path.exists():
        return []
    data = path.read_bytes()
    whole = data[: data.rfind(b"\n") + 1]
    if whole != data:
        with path.open("r+b") as file:
            file.truncate(len(whole))
    return whole.decode("utf-8").splitlines()


def _lines_of(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in whole_lines(path)]


def _answered(state: ChainState) -> Answered:
    return Answered(
        state.worked_out_at_utc,
        state.condition.value,
        {link.link: link.alive for link in state.links},
    )


def _hold(out: Path, wait_s: float) -> IO[Any]:
    """The lock of the folder, once no program of an earlier run of the trial holds anything."""
    mine = (out / "trial.lock").open("a")
    try:
        fcntl.flock(mine, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        mine.close()
        raise RefusedError(f"the trial in {out} is still running") from exc
    end = time.monotonic() + wait_s
    for name in NOTE_OF.values():
        with (out / f"{name}.supervisor.lock").open("a") as theirs:
            while True:
                try:
                    fcntl.flock(theirs, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    if time.monotonic() > end:
                        mine.close()
                        raise RefusedError(
                            f"the supervisor of the earlier run still works on {name}"
                        ) from exc
                    time.sleep(1.0)
                else:
                    break
    return mine


def _hold_bus(bus_name: str) -> IO[Any]:
    """The lock of the bus on this computer. Two trials that start within some seconds both find
    the bus empty. Then two detectors share the signal, and neither trial is worth anything."""
    host, colon, rest = bus_name.rpartition(":")
    if colon and (host.strip("[]") in LOOPBACK or host.startswith("127.")):
        host = "127.0.0.1"
    name = hashlib.blake2b(f"{host}{colon}{rest}".encode(), digest_size=8).hexdigest()
    path = LOCKS / f"serac-trial-{os.getuid()}-{name}.lock"
    try:
        mine = path.open("a")
    except OSError as exc:
        raise RefusedError(f"cannot tell whether another trial runs on {bus_name}: {exc}") from exc
    try:
        fcntl.flock(mine, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        mine.close()
        raise RefusedError(f"another trial runs on the bus {bus_name}") from exc
    return mine


def _write_now(path: Path) -> None:
    """When this program last looked, for the run that may have to go on after it."""
    new = path.with_name(path.name + ".new")
    new.write_text(datetime.now(tz=UTC).isoformat(), encoding="utf-8")
    new.replace(path)


def run(
    plan: TrialPlan,
    out: Path,
    commands: Commands,
    bus: MessageBus,
    say: Callable[[str], None],
    *,
    servers: str = "",
    bus_name: str = "",
    resume: bool = False,
    disturbances: Sequence[Disturbance] = (),
) -> Report:
    """`_run`, as the only trial on this bus of this computer."""
    with _hold_bus(bus_name) if bus_name else contextlib.nullcontext():
        return _run(
            plan,
            out,
            commands,
            bus,
            say,
            servers=servers,
            bus_name=bus_name,
            resume=resume,
            disturbances=disturbances,
        )


def _run(
    plan: TrialPlan,
    out: Path,
    commands: Commands,
    bus: MessageBus,
    say: Callable[[str], None],
    *,
    servers: str,
    bus_name: str,
    resume: bool,
    disturbances: Sequence[Disturbance],
) -> Report:
    """Run the whole trial and write `report.md` into `out`. Every program it started is ended,
    also if it fails itself. `out` has to be a new or empty folder, or with `resume` the folder of
    a trial whose program died: then `plan` is the one of `plan.json`. `bus_name` is written down,
    and a trial is not gone on with on another bus, which may be somebody else's."""
    used = (topics.LIFE, topics.WAVEFORMS, topics.DETECTIONS, topics.ALERTS)
    if resume:
        if not (out / "plan.json").exists():
            raise RefusedError(f"there is no trial in {out}")
        if (out / "report.md").exists():
            raise RefusedError(f"the trial in {out} has ended; its report is there")
        begun_on = json.loads((out / "plan.json").read_text(encoding="utf-8")).get("bus", "")
        if begun_on != bus_name:
            raise RefusedError(
                f"the trial in {out} was begun on the bus {begun_on or '(not written down)'}, and "
                f"this is {bus_name or '(without a name)'}: set SERAC_REDIS_URL as it was"
            )
    else:
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            raise RefusedError(f"{out} is not empty; a trial needs a folder of its own")
    try:
        if not resume and (full := [t for t in used if bus.read_tail(t, count=1)]):
            raise RefusedError(f"the bus has to be empty, and holds messages on {', '.join(full)}")
        bus.read_tail(topics.LIFE, count=1)
    except BusError as exc:
        raise RefusedError(f"the bus cannot be read: {exc}") from exc

    lock = _hold(out, 120.0 if resume else 0.0)
    trial = Running(plan, out, commands, bus, say)
    now_utc = datetime.now(tz=UTC)
    if resume:
        trial.take_up()
        started = datetime.fromisoformat(
            json.loads((out / "plan.json").read_text(encoding="utf-8"))["started"]
        )
        watched = out / "watched"
        since = datetime.fromisoformat(watched.read_text()) if watched.exists() else started
        over = started + timedelta(seconds=plan.duration_s)
        gone = Unwatched(since, max(since, min(now_utc, over)), DIED)
        trial.unwatched.append(gone)
        trial.note("unwatched.jsonl", asdict(gone))
        say(f"goes on with the trial; nobody watched since {since:%FT%TZ}")
        try:
            trial.count_starts()
            trial.look_for_losses()
        except BusError as exc:
            lock.close()
            raise RefusedError(f"the bus cannot be read: {exc}") from exc
    else:
        started = now_utc
        (out / "plan.json").write_text(
            json.dumps(
                asdict(plan)
                | {
                    "servers": servers,
                    "bus": bus_name,
                    "started": started.isoformat(),
                    "kills": plan.kills(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    trial.sessions.append(now_utc)
    trial.note("sessions.jsonl", {"started": now_utc})

    elapsed = (now_utc - started).total_seconds()
    done = {kill.link for kill in trial.kills}
    due = [(link, at) for link, at in plan.kills() if link not in done]
    begun: list[tuple[Disturbance, datetime]] = []
    waiting = [d for d in disturbances if d.at_s >= elapsed]
    start = time.monotonic() - elapsed
    read_at = float("-inf")
    stepped = time.monotonic(), time.time()
    try:
        if elapsed < plan.duration_s:
            trial.start()
        while (now := time.monotonic() - start) < plan.duration_s:
            # The steady clock stops while a computer sleeps; then the other one shows it.
            if (stood := max(time.monotonic() - stepped[0], time.time() - stepped[1])) > STOOD_S:
                until = datetime.now(tz=UTC)
                still = Unwatched(until - timedelta(seconds=stood), until, STOOD)
                trial.unwatched.append(still)
                trial.note("unwatched.jsonl", asdict(still))
            stepped = time.monotonic(), time.time()
            trial.ask(now)
            if due and now >= due[0][1] and now < due[0][1] + KILL_WITHIN_S:
                if trial.kill(due[0][0]):
                    due.pop(0)
            elif due and now >= due[0][1] + KILL_WITHIN_S:
                say(f"{due[0][0]} could not be killed in its time")
                due.pop(0)
            for one in [d for d in waiting if now >= d.at_s]:
                waiting.remove(one)
                say(f"disturbance: {one.name}")
                one.begin(trial)
                begun.append((one, datetime.now(tz=UTC)))
            for one, since in [b for b in begun if now >= b[0].at_s + b[0].for_s]:
                begun.remove((one, since))
                one.end(trial)
                trial.end_of(one, since)
            trial.watch_supervisors()
            if now - read_at >= 2.0:
                read_at = now
                trial.read_bus()
                trial.flush()
                _write_now(out / "watched")
            time.sleep(0.2)
        # Gone on with after its end, a trial lasts until its end and no longer.
        ended = min(datetime.now(tz=UTC), started + timedelta(seconds=plan.duration_s))
        for one, since in begun:
            one.end(trial)
            trial.end_of(one, since)
        begun = []
        trial.stop()
        if elapsed < plan.duration_s:
            trial.count_starts()
        for _ in range(10):  # what lies on the bus after the programs have ended
            if trial.read_bus():
                break
            time.sleep(3)
        else:
            trial.gave_up.append("the trial, which could not read the bus at its end")
    finally:
        for one, _ in begun:
            with contextlib.suppress(Exception):
                one.end(trial)
        trial.stop()
        trial.close()
        lock.close()
    feed_runs = sum(link == "feed" for link, _ in trial.runs)
    evidence = Evidence(
        started=started,
        ended=ended,
        kills=[KillDone(k.link, k.at, trial.back(k)) for k in trial.kills],
        answers=trial.answers,
        records=trial.records,
        detections=trial.detections,
        alerts=trial.alerts,
        gave_up=trial.gave_up,
        feed_deaths=max(0, feed_runs - 1),
        started_again=trial.started_again(),
        unwatched=trial.unwatched,
        lost=trial.lost,
        disturbances=trial.disturbed,
    )
    report = judge(plan, evidence)
    (out / "report.md").write_text(report_text(plan, report, servers=servers), encoding="utf-8")
    (out / "report.json").write_text(
        json.dumps(asdict(report) | {"passed": report.passed}, indent=2, default=str),
        encoding="utf-8",
    )
    return report
