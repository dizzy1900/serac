"""A stage that dies and is started again: nothing is lost and nothing is alerted twice.

Each test runs the two real stages over made-up signal, lets one die at one step, starts a new one
as the supervisor would, and compares what lies on the bus with a run in which nothing died.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import fakeredis
import pytest
from made_up_signal import KEYS, envelopes

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.domain.cap import CAPMessage
from serac.domain.detection import DetectionCandidate
from serac.domain.life import SignOfLife
from serac.ports.bus import BusError, MessageBus
from serac.ports.clock import VirtualClock
from serac.streaming.cap_stage import CapStage
from serac.streaming.detector_stub import DetectorStub
from serac.streaming.life import Teller
from serac.streaming.stage import Stage, StageRunner

T0 = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
RECORDS = 80
"""Of 5 s each: 400 s of each stream. The stub fires at 60 s and at 360 s."""


@pytest.fixture(params=["in_memory", "redis_streams"])
def bus(request: pytest.FixtureRequest) -> Iterator[MessageBus]:
    instance: MessageBus
    if request.param == "in_memory":
        instance = InMemoryBus()
    else:
        instance = RedisStreamsBus(fakeredis.FakeRedis(server=fakeredis.FakeServer()))
    yield instance
    instance.close()


class Died(BaseException):
    """As a kill: nothing in the program may catch it."""


def stages(repo_root: Path) -> dict[str, Callable[[], Stage]]:
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    return {
        "detector": DetectorStub,
        "cap": lambda: CapStage(xsd_path=xsd, load_key_from_env=False),
    }


def run(bus: MessageBus, stage: Stage, batch: int = 30) -> None:
    """Until nothing is left, as `run_forever` does, with its recall first."""
    runner = StageRunner(bus, stage, batch=batch, claim_idle_ms=10**9)
    runner.recall()
    while runner.step():
        pass


def on(bus: MessageBus, topic: str) -> list[Any]:
    return [s.envelope.payload for s in bus.read_after(topic, None, count=10_000) if s.envelope]


def told(bus: MessageBus) -> tuple[list[tuple[str, datetime]], list[str]]:
    detections = [
        (d.sncl.key, d.detected_at_stream_utc)
        for d in on(bus, topics.DETECTIONS)
        if isinstance(d, DetectionCandidate)
    ]
    alerts = [a for a in on(bus, topics.ALERTS) if isinstance(a, CAPMessage)]
    assert all(a.status == "Test" for a in alerts)
    return sorted(detections), sorted(a.identifier for a in alerts)


def never_died(bus_of: Callable[[], MessageBus], repo_root: Path) -> Any:
    bus = bus_of()
    for envelope in envelopes(T0, RECORDS):
        bus.publish(envelope)
    for make in stages(repo_root).values():
        run(bus, make())
    return told(bus)


def kill_at(bus: MessageBus, monkeypatch: pytest.MonkeyPatch, step: str, which: int) -> None:
    """The next `which`-th passing of `step` is the last thing that happens."""
    left = [which]
    side, name = step.split("-", 1)
    plain = getattr(bus, name)

    def call(*args: Any, **options: Any) -> Any:
        if side == "before":
            left[0] -= 1
            if left[0] == 0:
                raise Died
        result = plain(*args, **options)
        if side == "after":
            left[0] -= 1
            if left[0] == 0:
                raise Died
        return result

    monkeypatch.setattr(bus, name, call)


@pytest.mark.parametrize("stage", ["detector", "cap"])
@pytest.mark.parametrize(
    "step", ["after-read", "before-publish", "after-publish", "before-ack", "after-ack"]
)
def test_a_stage_that_dies_at_any_step_loses_and_doubles_nothing(
    bus: MessageBus,
    repo_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    step: str,
) -> None:
    expected = never_died(InMemoryBus, repo_root)
    assert len(expected[0]) == 2 * len(KEYS) and len(expected[1]) == 2 * len(KEYS)
    for envelope in envelopes(T0, RECORDS):
        bus.publish(envelope)
    make = stages(repo_root)
    if stage == "cap":
        run(bus, make["detector"]())
    # At a publish: the second one, so that the stage has something to remember. At a read or an
    # ack: around the record on which the detector fires for the second time.
    which = 2 if "publish" in step else 1
    if "ack" in step:
        which = 143 if stage == "detector" else 2
    with monkeypatch.context() as patch:
        kill_at(bus, patch, step, which)
        with pytest.raises(Died):
            run(bus, make[stage]())
    run(bus, make[stage]())
    if stage == "detector":
        run(bus, make["cap"]())
    assert told(bus) == expected


@pytest.mark.parametrize("record", range(140, 148))
def test_a_detector_that_dies_in_the_middle_of_its_work_still_sees_what_it_would_have(
    repo_root: Path, record: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The detector holds 60 s and more of each stream. A new one that begins with an empty memory
    would see nothing in the record that it finds on its desk."""
    expected = never_died(InMemoryBus, repo_root)
    bus = InMemoryBus()
    for envelope in envelopes(T0, RECORDS):
        bus.publish(envelope)
    stage = DetectorStub()
    plain = stage.process
    seen = [0]

    def process(received: Any) -> Any:
        seen[0] += 1
        if seen[0] == record:
            raise Died
        return plain(received)

    monkeypatch.setattr(stage, "process", process)
    with pytest.raises(Died):
        run(bus, stage)
    run(bus, DetectorStub())
    run(bus, stages(repo_root)["cap"]())
    assert told(bus) == expected


def test_the_bus_says_what_a_group_was_handed_and_gives_its_newest_messages(
    bus: MessageBus,
) -> None:
    assert bus.last_delivered(topics.WAVEFORMS, "g") is None
    assert bus.read_tail(topics.WAVEFORMS, count=5) == []
    bus.ensure_group(topics.WAVEFORMS, "g")
    assert bus.last_delivered(topics.WAVEFORMS, "g") is None
    ids = [bus.publish(e) for e in envelopes(T0, 4, keys=KEYS[:1])]
    got = bus.read(topics.WAVEFORMS, "g", "c0", count=3)
    assert bus.last_delivered(topics.WAVEFORMS, "g") == got[-1].message_id == ids[2]
    tail = bus.read_tail(topics.WAVEFORMS, count=2)
    assert [s.message_id for s in tail] == ids[2:]
    upto = bus.read_tail(topics.WAVEFORMS, count=10, until=ids[2])
    assert [s.message_id for s in upto] == ids[:3]
    assert bus.pending(topics.WAVEFORMS, "g") == 3, "looking takes nothing"


def test_a_new_detector_is_not_killed_by_a_record_that_was_given_up(
    bus: MessageBus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nor by one that it cannot take back for a reason that nobody thought of."""
    sent = list(envelopes(T0, 30))
    for envelope in sent[:40]:
        bus.publish(envelope)
    run(bus, DetectorStub())
    for envelope in sent[40:]:
        bus.publish(envelope)
    bus.read(topics.WAVEFORMS, "detector", "c0", count=1)
    given_up = bus.pending_entries(topics.WAVEFORMS, "detector")[0].message_id
    bus.dead_letter(topics.WAVEFORMS, "detector", given_up, reason="made up")
    plain = DetectorStub._append

    def append(stage: DetectorStub, chunk: Any, samples: Any) -> Any:
        if chunk.trace_id in (sent[40].payload.trace_id, sent[3].payload.trace_id):
            raise OverflowError("made up")
        return plain(stage, chunk, samples)

    monkeypatch.setattr(DetectorStub, "_append", append)
    run(bus, DetectorStub())
    assert bus.unfinished(topics.WAVEFORMS, "detector") == 0


def test_a_burst_of_late_records_does_not_push_a_stream_out_of_the_memory(
    repo_root: Path,
) -> None:
    from serac.streaming import detector_stub

    assert detector_stub.RECALL_CHUNKS >= 50_000


def test_an_alert_is_not_sent_a_second_time_for_the_same_detection(
    bus: MessageBus, repo_root: Path
) -> None:
    for envelope in envelopes(T0, 20, keys=KEYS[:1]):
        bus.publish(envelope)
    run(bus, DetectorStub())
    again = next(s.envelope for s in bus.read_after(topics.DETECTIONS, None) if s.envelope)
    run(bus, stages(repo_root)["cap"]())
    bus.publish(again.model_copy(update={"message_id": "a-second-copy"}))
    run(bus, stages(repo_root)["cap"]())
    assert len(told(bus)[1]) == 1


class RefusesAlerts(InMemoryBus):
    """As a full Redis, or a user who may not write there: it takes signs, and no alert."""

    refusals = 0

    def publish(self, envelope: Any) -> str:
        if envelope.topic == topics.ALERTS and self.refusals:
            self.refusals -= 1
            raise BusError("made up: may not write there")
        return super().publish(envelope)


def test_an_alert_that_the_bus_refuses_is_tried_again_and_not_given_up(repo_root: Path) -> None:
    bus = RefusesAlerts()
    for envelope in envelopes(T0, 20, keys=KEYS[:1]):
        bus.publish(envelope)
    run(bus, DetectorStub())
    bus.refusals = 8  # more often than a message may be delivered
    clock = VirtualClock(T0)
    teller = Teller(bus, "cap", steady=lambda: clock.now().timestamp())
    runner = StageRunner(bus, stages(repo_root)["cap"](), teller=teller)
    runner.run_forever(
        clock=clock, should_stop=lambda: bus.unfinished(topics.DETECTIONS, "cap") == 0
    )
    assert len(told(bus)[1]) == 1 and not bus.dead_letters(topics.DETECTIONS)
    said = [e.payload.trouble for e in bus.log(topics.LIFE) if isinstance(e.payload, SignOfLife)]
    assert any(t and "cannot write" in t for t in said), "the chain has to learn of it"
    assert said[-1] is None
