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
from serac.ports.bus import MessageBus
from serac.streaming.cap_stage import CapStage
from serac.streaming.detector_stub import DetectorStub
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
