"""No dead chain may look healthy. Links, clocks and the bus are made up; no socket is opened.

`World` runs a feed, a detector stage and the real alert stage on one in-memory bus, second by
second. Each has its own clock, and each can be killed, made to hang or made to lie.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from itertools import combinations
from pathlib import Path

import fakeredis
import pytest
from pydantic import BaseModel
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import SIGNS_KEPT, RedisStreamsBus
from serac.cli_stream import app
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.detection import DetectionCandidate
from serac.domain.envelope import Envelope
from serac.domain.life import ChainCondition, ChainState, SignOfLife
from serac.domain.seismic import (
    SeismicTrace,
    Sncl,
    TraceProvenance,
    TraceSource,
    sha256_of_bytes,
)
from serac.ports.bus import BusError, Received
from serac.ports.clock import VirtualClock
from serac.streaming.cap_stage import CapStage
from serac.streaming.chain import AlertReader, Answer, ChainWatch, NotQuietError, Plan
from serac.streaming.life import Teller, feed_speaks
from serac.streaming.life_numbers import (
    GONE_S,
    GOOD_FOR_S,
    LATE_S,
    LOSS_TOLD_S,
    SIGN_EVERY_S,
    SIGNAL_OLD_S,
    STARTS_S,
    UNBROKEN_S,
)
from serac.streaming.stage import Stage, StageRunner, UnusableMessageError, _Retry
from serac.streaming.synthetic import synthetic_chunks

T0 = datetime(2026, 1, 1, tzinfo=UTC)
KKN, EVN = "NK.KKN..BHZ", "IO.EVN..HHZ"
VALLEYS = {"upper": [KKN], "lower": [KKN, EVN]}
PLAN = Plan.of(valleys=VALLEYS)
LISTENING = ChainCondition.listening
PARTLY = ChainCondition.partly_blind
NOBODY = ChainCondition.nobody_is_listening


def record(key: str, start: datetime, source: TraceSource = TraceSource.seedlink) -> SeismicTrace:
    """Ten seconds of made-up signal that says where it pretends to come from."""
    (chunk,) = synthetic_chunks(start_utc=start, n_chunks=1, chunk_seconds=10, sampling_rate_hz=20)
    provenance = TraceProvenance(source=source, notes="made up for a test")
    return chunk.model_copy(update={"sncl": Sncl.from_key(key), "provenance": provenance})


def detection(name: str, when: datetime) -> DetectionCandidate:
    return DetectionCandidate(
        detection_id=name,
        sncl=Sncl.from_key(KKN),
        detector="made-up",
        detector_version="0",
        window_start_utc=when,
        window_end_utc=when,
        detected_at_stream_utc=when,
        score=2.0,
        threshold=1.0,
        is_stub=True,
    )


class Ear(Stage):
    """A detector stage that takes signal. `fires` names the detection that it makes next."""

    name = "ear"
    input_topic = topics.WAVEFORMS
    group = "detector"

    def __init__(self) -> None:
        self.fires: str | None = None
        self.fails: Callable[[SeismicTrace], bool] = lambda _chunk: False

    def process(self, received: Received) -> list[Envelope[BaseModel]]:
        chunk = received.envelope.payload
        assert isinstance(chunk, SeismicTrace)
        if self.fails(chunk):
            raise UnusableMessageError("made up: it fails on this")
        name, self.fires = self.fires, None
        if name is None:
            return []
        found = detection(name, chunk.end_time_utc)
        when = found.detected_at_stream_utc
        return [wrap(found, topic=topics.DETECTIONS, producer="ear", stream_time_utc=when)]


class ShakyBus(InMemoryBus):
    """It can be away, and it can come back empty."""

    away = False

    def _check_open(self) -> None:
        if self.away:
            raise BusError("made up: away")
        super()._check_open()


class World:
    def __init__(self, repo_root: Path, plan: Plan = PLAN) -> None:
        self.seconds = 0.0
        self.steady_off = 0.0
        self.bus = ShakyBus()
        self.off: dict[str, float] = dict.fromkeys(
            ["feed", "detector", "cap", "reader", "station"], 0.0
        )
        """By how many seconds the clock of each is wrong."""
        self.dead: set[str] = set()
        self.silent: set[str] = set()
        """Streams that send nothing."""
        self.behind = T0
        self.asked = [KKN, EVN]
        self.ear = Ear()
        xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
        self.cap = CapStage(xsd_path=xsd, load_key_from_env=False)
        self.start("feed", "detector", "cap")
        self.states: list[ChainState] = []
        self.answers: list[Answer] = []
        self.new_reader(plan)

    def now(self, who: str) -> datetime:
        return T0 + timedelta(seconds=self.seconds + self.off[who])

    def steady(self) -> float:
        return self.seconds + self.steady_off

    def new_reader(self, plan: Plan = PLAN) -> None:
        clock = {"now": lambda: self.now("reader"), "steady": self.steady}
        self.watch = ChainWatch(self.bus, plan, **clock)  # type: ignore[arg-type]
        self.reader = AlertReader(self.bus, plan, **clock)  # type: ignore[arg-type]

    def teller(self, who: str, check: Callable[[], str | None] = lambda: None) -> Teller:
        return Teller(
            self.bus,
            who,  # type: ignore[arg-type]
            check=check,
            now=lambda: self.now(who),
            steady=lambda: self.seconds,
        )

    def start(self, *links: str) -> None:
        for link in links:
            self.dead.discard(link)
            if link == "feed":
                self.feed = self.teller("feed")
                self.sent: dict[str, datetime | None] = dict.fromkeys(self.asked)
            if link == "detector":
                teller = self.teller("detector", self.ear.trouble)
                self.detector_runner = StageRunner(self.bus, self.ear, teller=teller)
            if link == "cap":
                teller = self.teller("cap", self.cap.trouble)
                self.cap_runner = StageRunner(self.bus, self.cap, teller=teller)

    def second(self) -> None:
        self.seconds += 1
        if "feed" not in self.dead and not self.bus.away:
            if self.seconds % 10 == 0:
                for key in self.asked:
                    if key not in self.silent:
                        self.send(key)
            for key, newest in self.sent.items():
                self.feed.heard(key, newest)
            self.feed.tell_if_due()
        for who in ("detector", "cap"):
            if who not in self.dead and not self.bus.away:
                runner = self.detector_runner if who == "detector" else self.cap_runner
                assert runner._teller is not None
                runner._teller.tell_if_due()
                runner._step(0, _Retry(VirtualClock(T0 + timedelta(seconds=self.seconds)), 1.0))

    def send(self, key: str, *, run: str | None = None, **options: TraceSource) -> None:
        chunk = record(key, self.now("station") - timedelta(seconds=10), **options)
        self.bus.publish(
            wrap(
                chunk,
                topic=topics.WAVEFORMS,
                producer="feed",
                stream_time_utc=chunk.start_time_utc,
                replay_run_id=run,
            )
        )
        if run is None:
            self.sent[key] = chunk.end_time_utc

    def run(self, seconds: float, *, asks: bool = True) -> ChainState:
        """Let time pass; the last state that was seen. Without `asks` nobody looks."""
        for _ in range(int(seconds)):
            self.second()
            if asks:
                self.states.append(self.watch.look())
                self.answers.append(self.reader.ask())
                self.consistent(self.states[-1], self.answers[-1])
        return self.states[-1] if self.states else self.watch.look()

    @staticmethod
    def consistent(state: ChainState, answer: Answer) -> None:
        if state.condition is not LISTENING:
            assert state.why
            with pytest.raises(NotQuietError):
                _ = answer.quiet_since

    def kill(self, *what: str) -> None:
        for name in what:
            if name == "bus":
                self.bus.away = True
            elif name == "stations":
                self.silent = {KKN, EVN}
            else:
                self.dead.add(name)

    def revive(self, *what: str) -> None:
        self.bus.away = False
        self.silent = set()
        self.start(*(name for name in what if name in ("feed", "detector", "cap")))


@pytest.fixture
def world(repo_root: Path) -> World:
    return World(repo_root)


def healthy(world: World, seconds: float = 90) -> World:
    assert world.run(seconds).condition is LISTENING, world.states[-1].why
    return world


# ---------------------------------------------------------------- in order, and dead


def test_nobody_is_listening_until_each_link_was_seen_to_speak(world: World) -> None:
    world.second()
    first = world.watch.look()
    assert first.condition is NOBODY, "signs that lay on the bus before prove nothing"
    assert [link.alive for link in first.links] == [False] * 3
    assert {b.stream for b in first.blind_streams} == {KKN, EVN}
    assert [v.valley for v in first.blind_valleys] == ["upper", "lower"]
    state = world.run(UNBROKEN_S + 2 * SIGN_EVERY_S)
    assert state.condition is LISTENING and state.why == [] and state.blind_valleys == []
    assert "not safety" in state.caution
    assert state.heard_until_utc is not None
    assert 0 <= (world.now("reader") - state.heard_until_utc).total_seconds() <= 20
    assert (state.good_until_utc - state.worked_out_at_utc).total_seconds() == GOOD_FOR_S


PARTS = ["feed", "detector", "cap", "stations", "bus"]


@pytest.mark.parametrize("parts", [*((p,) for p in PARTS), *combinations(PARTS, 2)], ids="+".join)
def test_kill_each_part_alone_and_in_pairs(world: World, parts: tuple[str, ...]) -> None:
    healthy(world)
    world.kill(*parts)
    limit = SIGNAL_OLD_S + 20 if parts == ("stations",) else GONE_S + 1
    world.run(limit)
    assert world.states[-1].condition is NOBODY
    world.run(1000)
    assert {s.condition for s in world.states[-1000:]} == {NOBODY}, "and it stays so"
    if "stations" not in parts and "bus" not in parts:
        named = {link.link for link in world.states[-1].links if not link.alive}
        assert named == set(parts)
    world.revive(*parts)
    healthy(world)


def test_a_program_that_says_that_it_stops_is_dead_at_once(world: World) -> None:
    healthy(world)
    world.dead.add("cap")
    assert world.cap_runner._teller is not None
    world.cap_runner._teller.end()
    assert world.run(1).condition is NOBODY


def test_a_silent_station_is_named_with_the_valleys_that_need_it(world: World) -> None:
    healthy(world)
    world.silent = {EVN}
    state = world.run(SIGNAL_OLD_S + 20)
    assert state.condition is PARTLY
    assert [b.stream for b in state.blind_streams] == [EVN]
    assert [(v.valley, v.missing, v.expected) for v in state.blind_valleys] == [("lower", [EVN], 2)]
    assert state.heard_until_utc is None


def test_a_feed_that_asks_for_too_few_stations_does_not_look_whole(world: World) -> None:
    world.asked = [KKN]
    world.start("feed")
    state = world.run(90)
    assert state.condition is PARTLY and [b.stream for b in state.blind_streams] == [EVN]


def test_a_plan_has_to_name_a_stream() -> None:
    for streams, valleys in (([], {}), ([], {"upper": []}), ([], {" ": [KKN]}), (["KKN"], {})):
        with pytest.raises(ValueError):
            Plan.of(streams, valleys)


# ---------------------------------------------------------------- links that lie


def test_a_detector_that_runs_and_takes_nothing_is_deaf(world: World) -> None:
    healthy(world)
    world.ear.fails = lambda chunk: chunk.sncl.key == EVN
    assert world.run(SIGNAL_OLD_S + 20).condition is PARTLY
    world.ear.fails = lambda _chunk: True
    assert world.run(SIGNAL_OLD_S + 20).condition is NOBODY


def test_the_alert_stage_tries_itself_before_it_is_needed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    healthy(world)
    before = world.cap.rendered
    monkeypatch.setattr(
        world.cap.validator, "errors", lambda _xml: ["made up: the schema file is damaged"]
    )
    state = world.run(SIGN_EVERY_S + 1)
    assert state.condition is NOBODY and "cannot make a message" in state.why[0]
    assert world.bus.log(topics.ALERTS) == [], "what it makes for the trial is never published"
    assert world.cap.rendered == before


def test_old_signs_that_come_again_are_no_life(world: World) -> None:
    healthy(world)
    old = [e for e in world.bus.log(topics.LIFE) if e.producer == "cap"][-3:]
    world.kill("cap")
    for _ in range(int(GONE_S) + 1):
        world.bus.publish(old[-1])
        world.run(1)
    assert world.states[-1].condition is NOBODY
    for n in range(100):
        world.bus.publish(old[n % 3])
        world.run(1)
    assert world.states[-1].condition is NOBODY


def test_signs_of_a_replay_and_signal_that_is_made_up_do_not_count(world: World) -> None:
    healthy(world)
    world.silent = {KKN, EVN}
    for _ in range(int(SIGNAL_OLD_S / 10) + 3):
        world.send(KKN, run="a-replay")
        world.send(EVN, source=TraceSource.synthetic)
        world.run(10)
    assert world.states[-1].condition is NOBODY
    world.kill("cap")
    world.silent = set()
    for n in range(1, 100):
        sign = [e for e in world.bus.log(topics.LIFE) if e.producer == "cap"][-1]
        assert isinstance(sign.payload, SignOfLife)
        newer = {"number": sign.payload.number + n, "said_at_utc": world.now("cap")}
        lie = sign.model_copy(
            update={"payload": sign.payload.model_copy(update=newer), "replay_run_id": "a-replay"}
        )
        world.bus.publish(lie)
        world.run(1)
    assert world.states[-1].condition is NOBODY


def test_the_detector_counts_and_not_what_the_feed_says_it_sent(world: World) -> None:
    """The feed hands on to a bus from which the detector never gets anything."""
    healthy(world)
    world.detector_runner.bus.read = lambda *_a, **_k: []  # type: ignore[method-assign]
    world.cap_runner._step = lambda *_a: 0  # type: ignore[method-assign]
    state = world.run(SIGNAL_OLD_S + 20)
    assert all(link.alive for link in state.links) and state.condition is NOBODY


def test_a_second_detector_that_is_deaf_hides_nothing_and_spoils_nothing(world: World) -> None:
    other = world.teller("detector")
    for _ in range(90):
        other.tell_if_due()
        world.run(1)
    assert world.states[-1].condition is LISTENING
    world.kill("detector")
    for _ in range(int(GONE_S) + 2):
        other.tell_if_due()
        world.run(1)
    assert world.states[-1].condition is NOBODY


def test_a_detection_that_waits_or_is_lost_is_not_quiet(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    healthy(world)
    found = detection("one", world.now("detector"))

    def fail(*_args: object, **_options: object) -> None:
        raise OSError("made up")

    monkeypatch.setattr(world.cap, "process", fail)
    world.bus.publish(
        wrap(found, topic=topics.DETECTIONS, producer="ear", stream_time_utc=world.now("detector"))
    )
    world.run(1)
    with pytest.raises(NotQuietError, match="not yet turned into an alert"):
        _ = world.answers[-1].quiet_since
    world.run(40)
    assert world.cap_runner.dead_lettered == 1
    state = world.run(SIGN_EVERY_S)
    assert state.condition is PARTLY and "cap lost a message" in state.why[0]
    world.start("cap")  # a new run does not know of it, but its predecessor said so
    world.new_reader()
    assert world.run(30).condition is PARTLY
    assert world.run(LOSS_TOLD_S).condition is LISTENING


def test_an_alert_stage_that_speaks_but_does_not_work_is_late(world: World) -> None:
    healthy(world)
    world.cap_runner._step = lambda *_a: 0  # type: ignore[method-assign]
    when = world.now("detector")
    world.bus.publish(
        wrap(detection("one", when), topic=topics.DETECTIONS, producer="ear", stream_time_utc=when)
    )
    state = world.run(LATE_S + 2)
    assert state.condition is NOBODY and "waited" in state.why[0]
    world.new_reader()
    assert world.run(25).condition is NOBODY, "a new reader has not seen it finish either"


# ---------------------------------------------------------------- what a fresh agent found


def conditions(world: World, last: int) -> set[ChainCondition]:
    return {state.condition for state in world.states[-last:]}


@pytest.mark.parametrize("other_speaks", [True, False])
def test_two_that_share_the_signal_hear_nothing_whole(world: World, other_speaks: bool) -> None:
    """A second detector "for safety", or a replay on the same bus, which gives no sign at all."""
    healthy(world)
    other = world.teller("detector")
    for n in range(300):
        if n % 20 == 9:  # every second pair of records goes to the other one
            world.send(KKN)
            world.send(EVN)
            for taken in world.bus.read(topics.WAVEFORMS, "detector", "other", count=2):
                world.bus.ack(topics.WAVEFORMS, "detector", [taken.message_id])
                if other_speaks:
                    other.took(taken.envelope)
            world.silent = {KKN, EVN}
        else:
            world.silent = set()
        if other_speaks:
            other.tell_if_due()
        world.run(1)
    assert conditions(world, 200) == {NOBODY}


def test_signal_that_is_mostly_missing_is_not_heard(world: World) -> None:
    healthy(world)
    for n in range(1200):
        world.silent = set() if n % 240 < 20 else {KKN, EVN}
        world.run(1)
    assert conditions(world, 900) == {NOBODY}


def test_quiet_does_not_reach_back_over_a_hole_that_nobody_saw(world: World) -> None:
    """It came and was over between two questions."""
    healthy(world)
    world.silent = {EVN}
    world.run(20)
    world.silent = set()
    healthy(world)
    world.reader._whole_since = T0  # as if it had seen nothing of this
    answer = world.reader.ask()
    assert answer.quiet_since == answer.chain.unbroken_since_utc
    assert answer.quiet_since > T0 + timedelta(seconds=90)


def test_a_record_that_waits_for_another_try_is_not_quiet(world: World) -> None:
    """The alert comes from a record that later ones have overtaken."""
    healthy(world)
    tries = {"left": 4, "trace": ""}

    def fails(chunk: SeismicTrace) -> bool:
        if chunk.sncl.key == KKN and tries["trace"] in ("", chunk.trace_id) and tries["left"]:
            tries.update(left=int(tries["left"]) - 1, trace=chunk.trace_id)
            world.behind = chunk.end_time_utc
            raise OSError("made up: for a while")
        return False

    world.ear.fails = fails
    for _ in range(40):
        world.run(1)
        until = world.states[-1].heard_until_utc
        if tries["trace"] and until is not None and until > world.behind:
            raise AssertionError("it says that it has heard what still waits")
    assert tries["left"] == 0
    healthy(world)


@pytest.mark.parametrize(
    ("who", "lives", "worst"), [("cap", 1, NOBODY), ("cap", 12, PARTLY), ("detector", 12, NOBODY)]
)
def test_a_link_that_dies_again_and_again(
    world: World, who: str, lives: int, worst: ChainCondition
) -> None:
    healthy(world)
    for n in range(1200):
        if n % 20 == 0:
            world.start(who)
        if n % 20 == lives:
            world.dead.add(who)
        world.run(1)
    assert conditions(world, 900) == {worst}
    world.start(who)
    world.run(STARTS_S + 90)
    assert world.states[-1].condition is LISTENING


def test_the_feed_says_that_the_bus_lost_records() -> None:
    bus = InMemoryBus()
    with feed_speaks(Teller(bus, "feed"), lambda: {KKN: T0}, lambda: 3):
        pass
    for envelope in bus.log(topics.LIFE):
        assert isinstance(envelope.payload, SignOfLife)
        assert envelope.payload.last_loss_at_utc is not None


def test_a_loss_is_told_at_once_because_the_link_may_not_live_for_another_sign(
    world: World,
) -> None:
    healthy(world)
    teller = world.teller("cap")
    teller.tell_if_due()
    teller.lost()
    before = len(world.bus.log(topics.LIFE))
    teller.tell_if_due()
    assert len(world.bus.log(topics.LIFE)) == before + 1


@pytest.mark.parametrize("topic", [topics.DETECTIONS, topics.ALERTS])
def test_a_topic_that_was_emptied_takes_no_alert_with_it_unnoticed(
    world: World, topic: str
) -> None:
    healthy(world)
    world.ear.fires = "one"
    if topic == topics.DETECTIONS:
        world.dead.add("cap")
    world.run(12, asks=False)
    missing = world.bus.missing

    def emptied(asked: str, numbers: Sequence[str]) -> list[str]:
        return list(numbers) if asked == topic else missing(asked, numbers)

    read_after = world.bus.read_after
    world.bus.missing = emptied  # type: ignore[method-assign, assignment]
    world.bus.read_after = lambda asked, *a, **k: (  # type: ignore[method-assign]
        [] if asked == topic else read_after(asked, *a, **k)
    )
    world.bus.unfinished = lambda *_a: 0  # type: ignore[method-assign]
    world.start("cap")
    world.cap_runner._step = lambda *_a: 0  # type: ignore[method-assign]
    state = world.run(60)
    assert state.condition is PARTLY and any(topic in why for why in state.why)
    with pytest.raises(NotQuietError, match="has lost a message"):
        _ = world.answers[-1].quiet_since


def test_a_sensor_that_sends_one_value_for_ever_is_not_heard(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    healthy(world)
    real = record

    def flat(key: str, start: datetime, source: TraceSource = TraceSource.seedlink) -> SeismicTrace:
        chunk = real(key, start, source)
        data = b"\x00\x00\x80\x3f" * chunk.npts
        return chunk.model_copy(update={"data": data, "data_sha256": sha256_of_bytes(data)})

    monkeypatch.setitem(globals(), "record", flat)
    assert world.run(SIGN_EVERY_S * 2 + 1).condition is NOBODY


def test_one_record_that_is_dated_far_ahead_does_not_blind_for_ever(world: World) -> None:
    healthy(world)
    world.off["station"] = 50 * 365 * 86_400
    world.send(KKN)
    world.off["station"] = 0
    assert world.run(SIGN_EVERY_S + 1).condition is PARTLY
    healthy(world, 120)


# ---------------------------------------------------------------- clocks


@pytest.mark.parametrize("who", ["feed", "detector", "cap", "reader"])
@pytest.mark.parametrize("jump", [-86_400, -3600, 3600, 86_400])
def test_a_clock_that_jumps_is_not_hidden(world: World, who: str, jump: float) -> None:
    healthy(world)
    world.off[who] = jump
    assert world.run(SIGN_EVERY_S + 1).condition is NOBODY
    world.off[who] = 0
    healthy(world)


@pytest.mark.parametrize("wrong", [-1000, 1000])
def test_signal_that_comes_but_is_old_or_from_the_future_is_not_heard(
    world: World, wrong: float
) -> None:
    """A server that sends the past, and a station whose clock is ahead. Both move on all right."""
    world.off["station"] = wrong
    state = world.run(60)
    assert all(link.alive for link in state.links) and state.condition is NOBODY


@pytest.mark.parametrize("part", ["feed", "detector", "cap", "stations"])
def test_a_clock_set_back_by_just_the_time_that_a_link_was_dead(world: World, part: str) -> None:
    """Each later sign and sample looks as fresh as on the day before, by any clock on the wall."""
    healthy(world)
    world.kill(part)
    dead_for = 600
    world.run(dead_for)
    for who in world.off:
        world.off[who] = -dead_for
    world.new_reader()
    assert {world.run(1).condition for _ in range(200)} == {NOBODY}


def test_a_reader_that_slept_begins_anew(world: World) -> None:
    healthy(world)
    before = world.answers[-1].quiet_since
    world.run(600, asks=False)
    world.steady_off -= 600  # the steady clock stands still while a computer sleeps
    world.run(1)
    with pytest.raises(NotQuietError):
        _ = world.answers[-1].quiet_since
    healthy(world)
    assert world.answers[-1].quiet_since > before + timedelta(seconds=600)


def test_a_reader_that_looked_away_begins_anew(world: World) -> None:
    healthy(world)
    before = world.answers[-1].quiet_since
    world.run(GONE_S + 1, asks=False)
    healthy(world)
    assert world.answers[-1].quiet_since > before + timedelta(seconds=GONE_S)


# ---------------------------------------------------------------- the reader


def test_quiet_is_said_only_since_the_chain_was_whole(world: World) -> None:
    healthy(world, 130)
    since = world.answers[-1].quiet_since
    assert T0 < since < T0 + timedelta(seconds=UNBROKEN_S + 25)
    world.silent = {EVN}
    world.run(SIGNAL_OLD_S + 20)
    world.silent = set()
    healthy(world)
    assert world.answers[-1].quiet_since > since + timedelta(seconds=SIGNAL_OLD_S)


def test_an_alert_is_handed_on_once_and_it_is_not_quiet_while_it_is_in_force(world: World) -> None:
    healthy(world)
    world.ear.fires = "one"
    seen = len(world.answers)
    world.run(20)
    given = [alert for answer in world.answers[seen:] for alert in answer.new_alerts]
    assert len(given) == 1 and "serac-detection-one" in str(given[0].payload)
    with pytest.raises(NotQuietError, match="in force"):
        _ = world.answers[-1].quiet_since
    world.new_reader()
    world.run(30)
    with pytest.raises(NotQuietError, match="in force"):
        _ = world.answers[-1].quiet_since


def test_an_alert_is_handed_on_though_the_chain_is_dead(world: World) -> None:
    healthy(world)
    world.ear.fires = "one"
    world.run(20, asks=False)
    world.kill("feed", "detector", "cap")
    world.run(100, asks=False)
    answer = world.reader.ask()
    assert len(answer.new_alerts) == 1 and answer.chain.condition is NOBODY


def test_a_bus_that_comes_back_empty_is_noticed(world: World) -> None:
    healthy(world)
    world.ear.fires = "one"
    world.run(20)
    world.bus.reset()
    world.start("detector", "cap")
    world.run(1)
    assert world.states[-1].condition is NOBODY
    healthy(world)
    world.ear.fires = "two"
    seen = len(world.answers)
    world.run(20)
    given = [alert for answer in world.answers[seen:] for alert in answer.new_alerts]
    assert len(given) == 1 and "serac-detection-two" in str(given[0].payload)


def test_after_the_bus_was_away_each_link_has_to_speak_anew(world: World) -> None:
    healthy(world)
    world.bus.away = True
    assert world.run(1).condition is NOBODY
    world.bus.away = False
    assert world.states[-1].condition is NOBODY
    state = world.watch.look()
    assert state.condition is NOBODY and not any(link.alive for link in state.links)
    healthy(world)


def test_an_alert_that_cannot_be_read_is_not_quiet(world: World) -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    client.xadd(topics.ALERTS, {b"envelope": b"damaged"})
    reader = AlertReader(RedisStreamsBus(client), PLAN)
    answer = reader.ask()
    assert answer.new_alerts == ()
    with pytest.raises(NotQuietError, match="unreadable"):
        _ = answer.quiet_since


# ---------------------------------------------------------------- who speaks


def test_a_stage_speaks_from_the_loop_that_works_and_says_when_it_ends() -> None:
    """Also in the middle of a batch, and never while it hangs."""
    clock, bus = VirtualClock(T0), InMemoryBus()

    def steady() -> float:
        return (clock.now() - T0).total_seconds()

    class Slow(Ear):
        def process(self, received: Received) -> list[Envelope[BaseModel]]:
            clock.advance(15)
            return super().process(received)

    runner = StageRunner(bus, Slow(), teller=Teller(bus, "detector", now=clock.now, steady=steady))
    for n in range(4):
        chunk = record(KKN, T0 + timedelta(seconds=10 * n))
        when = chunk.start_time_utc
        bus.publish(wrap(chunk, topic=topics.WAVEFORMS, producer="t", stream_time_utc=when))
    runner.run_forever(clock=clock, block_ms=0, should_stop=lambda: steady() > 70)
    signs = [e.payload for e in bus.log(topics.LIFE)]
    assert all(isinstance(s, SignOfLife) for s in signs)
    said = [(s.said_at_utc - T0).total_seconds() for s in signs]  # type: ignore[attr-defined]
    assert said[:4] == [0, 15, 30, 45]
    assert [s.ending for s in signs] == [False] * (len(signs) - 1) + [True]  # type: ignore[attr-defined]


def test_the_feed_speaks_while_it_waits_and_says_when_it_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    from serac.streaming import life

    monkeypatch.setattr(life, "SIGN_EVERY_S", 0.02)
    bus = InMemoryBus()
    with feed_speaks(Teller(bus, "feed"), lambda: {KKN: T0, EVN: None}):
        end = time.monotonic() + 5
        while len(bus.log(topics.LIFE)) < 4 and time.monotonic() < end:
            time.sleep(0.01)
    *signs, last = (e.payload for e in bus.log(topics.LIFE))
    assert len(signs) >= 4 and isinstance(last, SignOfLife) and last.ending
    newest = {s.stream: s.newest_sample_utc for s in last.streams}
    assert newest == {KKN: T0, EVN: None}


def test_the_bus_keeps_few_signs_and_a_reader_is_not_misled_by_that() -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    teller = Teller(bus, "cap")
    teller.tell()
    first = bus.read_after(topics.LIFE, None)[0].message_id
    for _ in range(SIGNS_KEPT + 300):
        teller.tell()
    assert client.xlen(topics.LIFE) < SIGNS_KEPT + 200
    assert bus.missing(topics.LIFE, [first]) == []


# ---------------------------------------------------------------- the command


def ask(world: World, monkeypatch: pytest.MonkeyPatch, *options: str) -> tuple[int, str]:
    """`serac stream chain-status` in this world: while it sleeps, the world goes on."""

    class Time:
        @staticmethod
        def monotonic() -> float:
            return world.steady()

        @staticmethod
        def sleep(seconds: float) -> None:
            world.run(seconds, asks=False)

    def watch(bus: object, plan: Plan) -> ChainWatch:
        del bus
        return ChainWatch(world.bus, plan, now=lambda: world.now("reader"), steady=world.steady)

    monkeypatch.setattr(cli_stream, "_bus", lambda *_a: InMemoryBus())
    monkeypatch.setattr(cli_stream, "ChainWatch", watch)
    monkeypatch.setattr(cli_stream, "time", Time)
    result = CliRunner().invoke(app, ["chain-status", *options])
    return result.exit_code, result.output


def test_the_command_says_who_listens(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    both = ("--valley", f"lower={KKN},{EVN}", "--stream", KKN)
    world.run(90, asks=False)
    code, said = ask(world, monkeypatch, *both)
    assert code == 0 and "SOMEBODY IS LISTENING" in said and "not safety" in said
    code, said = ask(world, monkeypatch, *both, "--stream", "NK.NEW..BHZ")
    assert code == 3 and "PARTLY BLIND" in said and "NK.NEW..BHZ" in said
    world.silent = {EVN}
    world.run(SIGNAL_OLD_S + 20, asks=False)
    code, said = ask(world, monkeypatch, *both)
    assert code == 3 and "NOT COVERED: lower, 1 of 2" in said
    world.kill("cap")
    code, said = ask(world, monkeypatch, *both, "--json")
    state = ChainState.model_validate_json(said)
    assert code == 4 and state.condition is NOBODY
    world.kill("bus")
    code, said = ask(world, monkeypatch, *both)
    assert code == 4 and "the bus does not answer" in said


def test_the_command_leaves_its_answer_in_a_file(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = tmp_path / "chain-state.json"
    options = ("--stream", KKN, "--write", str(answer))
    world.run(90, asks=False)
    assert ask(world, monkeypatch, *options)[0] == 0
    assert ChainState.model_validate_json(answer.read_text()).condition is LISTENING
    assert answer.stat().st_mode & 0o044 == 0o044, "another user has to be able to read it"
    world.kill("bus")  # bad news is written, too: an old good one must not stay
    assert ask(world, monkeypatch, *options)[0] == 4
    assert ChainState.model_validate_json(answer.read_text()).condition is NOBODY
    assert list(tmp_path.iterdir()) == [answer]


def test_an_answer_that_cannot_be_written_is_a_failure(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.run(90, asks=False)
    code, said = ask(
        world, monkeypatch, "--stream", KKN, "--write", str(tmp_path / "no" / "folder" / "f")
    )
    assert code == 1 and "cannot write" in said


def test_the_command_does_not_guess_what_should_be_heard() -> None:
    for options in ([], ["--valley", "upper"], ["--stream", "KKN"]):
        assert CliRunner().invoke(app, ["chain-status", *options]).exit_code == 2
