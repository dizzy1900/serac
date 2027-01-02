"""What a new run of a stage takes back, and what it does with a record that comes twice (gap 301).

Made-up signal on made-up buses, as in test_stage_restart.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import fakeredis
import pytest
from made_up_signal import KEYS, RATE_HZ, envelopes
from test_stage_restart import T0, Died, kill_at, on, run, stages, told

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.domain.detection import DetectionCandidate
from serac.domain.life import SignOfLife
from serac.ports.bus import MessageBus
from serac.streaming import detector_stub, stage
from serac.streaming.detector_stub import DetectorStub
from serac.streaming.life import Teller
from serac.streaming.stage import StageRunner

A, B = KEYS


@pytest.fixture(params=["in_memory", "redis_streams"])
def bus(request: pytest.FixtureRequest) -> Iterator[MessageBus]:
    instance: MessageBus
    if request.param == "in_memory":
        instance = InMemoryBus()
    else:
        instance = RedisStreamsBus(fakeredis.FakeRedis(server=fakeredis.FakeServer()))
    yield instance
    instance.close()


def publish(to: MessageBus, what: Any) -> None:
    for envelope in what:
        to.publish(envelope)


def detections(of: MessageBus) -> list[DetectionCandidate]:
    return [d for d in on(of, topics.DETECTIONS) if isinstance(d, DetectionCandidate)]


def copy(envelope: Any, n: int) -> Any:
    return envelope.model_copy(update={"message_id": f"copy-{n}"})


def test_a_burst_of_late_records_of_one_station_does_not_push_another_out(
    bus: MessageBus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B has 55 s, so its next record is the one it fires on. Then A sends 400 old records."""
    monkeypatch.setattr(detector_stub, "RECALL_CHUNKS", 100, raising=False)
    publish(bus, envelopes(T0, 11, first=1000))
    publish(bus, envelopes(T0, 400, keys=(A,)))
    run(bus, DetectorStub())
    before = len(detections(bus))
    publish(bus, envelopes(T0, 1, keys=(B,), first=1011))
    run(bus, DetectorStub())
    assert [d.sncl.key for d in detections(bus)[before:]] == [B]


def test_a_record_that_comes_twice_does_not_empty_the_buffer(bus: MessageBus) -> None:
    sent = list(envelopes(T0, 12, keys=(A,)))
    publish(bus, [*sent[:11], copy(sent[5], 1), sent[11]])
    run(bus, DetectorStub())
    assert len(detections(bus)) == 1


@pytest.mark.parametrize("restarted", [False, True])
def test_a_long_record_that_comes_twice_gives_one_detection(
    bus: MessageBus, restarted: bool
) -> None:
    (long_one,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    detector = DetectorStub()
    publish(bus, [long_one])
    run(bus, detector)
    publish(bus, [copy(long_one, 1)])
    run(bus, DetectorStub() if restarted else detector)
    assert len(detections(bus)) == 1


def test_a_copy_that_comes_long_after_a_restart_gives_no_second_detection(
    bus: MessageBus,
) -> None:
    """Too old to be among what the new run takes back: its detection is found on the bus."""
    (long_one,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    publish(bus, [long_one])
    run(bus, DetectorStub())
    publish(bus, envelopes(T0, 400, keys=(A,), first=200))
    run(bus, DetectorStub())
    before = len(detections(bus))
    publish(bus, [copy(long_one, 1)])
    run(bus, DetectorStub())
    assert len(detections(bus)) == before


def test_a_new_run_knows_that_a_copy_fired_although_nothing_was_sent(bus: MessageBus) -> None:
    """A late record empties the buffer, then a copy of the newest one fires again. Its detection
    is on the bus already, so none is sent, but the five minutes of quiet begin anew."""
    newest, following = envelopes(T0, 2, record_s=90.0, keys=(A,), first=10)
    (late,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    publish(bus, [newest, late, copy(newest, 1)])
    run(bus, DetectorStub())
    before = [d.detection_id for d in detections(bus)]
    assert len(before) == 2  # the first record and the late one; the copy says nothing new
    publish(bus, [following])
    run(bus, DetectorStub())
    assert [d.detection_id for d in detections(bus)] == before


@pytest.mark.parametrize("restarted", [False, True])
def test_a_copy_that_only_touches_the_buffer_is_taken_alike_by_an_old_and_a_new_run(
    bus: MessageBus, restarted: bool
) -> None:
    """The old record is still held, beside the window: a copy of it is known by both runs."""
    older, newer = envelopes(T0, 2, record_s=90.0, keys=(A,), first=10)
    (late,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    detector = DetectorStub()
    publish(bus, [older, newer, late, copy(newer, 1)])
    run(bus, detector)
    publish(bus, [copy(older, 2)])
    last = DetectorStub() if restarted else detector
    before = last.repeated
    run(bus, last)
    assert last.repeated == before + 1


def test_the_same_message_handled_again_says_the_same(bus: MessageBus) -> None:
    """A try that fails after the detector has decided may not lose the detection at the next."""
    publish(bus, envelopes(T0, 12, keys=(A,)))
    detector = DetectorStub()
    bus.ensure_group(topics.WAVEFORMS, "detector")
    said = [
        (received, detector.process(received))
        for received in bus.read(topics.WAVEFORMS, "detector", "c0", count=12)
    ]
    fired = [(received, out) for received, out in said if out]
    assert len(fired) == 1
    received, out = fired[0]
    assert [e.payload for e in detector.process(received)] == [out[0].payload]


def others(n: int) -> Iterator[Any]:
    """Detections of another, made-up station."""
    scratch = InMemoryBus()
    publish(scratch, envelopes(T0, 12, keys=("XX.OTHER..BHZ",)))
    run(scratch, DetectorStub())
    one = next(s.envelope for s in scratch.read_after(topics.DETECTIONS, None) if s.envelope)
    for number in range(n):
        payload = one.payload.model_copy(update={"detection_id": f"other/{number}"})
        yield one.model_copy(
            update={
                "message_id": f"other-{number}",
                "causation_id": f"other-{number}",
                "payload": payload,
            }
        )


@pytest.mark.parametrize("step", ["after-publish", "before-ack"])
def test_what_a_stage_published_is_found_however_much_came_since(
    bus: MessageBus, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    for name, module in (("WRITTEN_LOOK", stage), ("RECALL_DETECTIONS", detector_stub)):
        monkeypatch.setattr(module, name, 5, raising=False)
    (long_one,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    publish(bus, [long_one])
    with monkeypatch.context() as patch:
        kill_at(bus, patch, step, 1)
        with pytest.raises(Died):
            run(bus, DetectorStub())
    publish(bus, others(20))
    run(bus, DetectorStub())
    assert len([d for d in detections(bus) if d.sncl.key == A]) == 1


def test_an_alert_is_found_after_more_than_a_thousand_others(repo_root: Path) -> None:
    bus = InMemoryBus()
    publish(bus, envelopes(T0, 12, keys=(A,)))
    run(bus, DetectorStub())
    first = next(s.envelope for s in bus.read_after(topics.DETECTIONS, None) if s.envelope)
    cap = stages(repo_root)["cap"]
    run(bus, cap())
    (message,) = [s.envelope for s in bus.read_after(topics.ALERTS, None) if s.envelope]
    for number in range(1001):
        bus.publish(
            message.model_copy(
                update={
                    "message_id": f"alert-{number}",
                    "causation_id": f"alert-{number}",
                    "payload": message.payload.model_copy(
                        update={"identifier": f"serac-detection-other-{number}"}
                    ),
                }
            )
        )
    bus.publish(copy(first, 1))
    run(bus, cap())
    assert len([i for i in told(bus)[1] if i == message.payload.identifier]) == 1


def test_an_alert_that_the_bus_has_lost_is_sent_again(repo_root: Path) -> None:
    class Forgets(InMemoryBus):
        def lose_alerts(self) -> None:
            self._logs[topics.ALERTS] = []

    bus = Forgets()
    publish(bus, envelopes(T0, 12, keys=(A,)))
    run(bus, DetectorStub())
    first = next(s.envelope for s in bus.read_after(topics.DETECTIONS, None) if s.envelope)
    cap = stages(repo_root)["cap"]()
    run(bus, cap)
    bus.lose_alerts()
    bus.publish(copy(first, 1))
    run(bus, cap)
    assert len(told(bus)[1]) == 1


# ---------------------------------------------------------------- what an independent agent found


def held_s(detector: DetectorStub, key: str) -> float:
    """Of the window that ends with the newest piece."""
    channel = detector._channels[(None, key, RATE_HZ)]
    return channel.pieces[-1].held / RATE_HZ


@pytest.mark.parametrize("restarted", [False, True])
def test_a_copy_that_bridges_a_filled_hole_is_taken(bus: MessageBus, restarted: bool) -> None:
    """A record came before the hole in front of it was filled, and comes again after it."""
    sent = list(envelopes(T0, 42, keys=(A,)))
    publish(bus, [*sent[:12], sent[31], *sent[12:31]])
    detector = DetectorStub()
    run(bus, detector)
    publish(bus, [copy(sent[31], 1), *sent[32:]])
    if restarted:
        detector = DetectorStub()
    run(bus, detector)
    assert held_s(detector, A) == 120


def test_a_replay_does_not_make_the_same_record_unheard_later(bus: MessageBus) -> None:
    (long_one,) = envelopes(T0, 1, record_s=90.0, keys=(A,))
    detector = DetectorStub()
    publish(bus, [long_one.model_copy(update={"replay_run_id": "made-up"}), copy(long_one, 1)])
    run(bus, detector)
    assert len(detections(bus)) == 2, "the replayed one and the one that came live"


def test_the_sign_claims_no_more_than_the_detector_holds() -> None:
    """A clock that runs fast by two samples a record: none fits on the one before it."""
    bus = InMemoryBus()
    late = timedelta(milliseconds=100)
    for number, envelope in enumerate(envelopes(T0, 100, keys=(A,))):
        chunk = envelope.payload
        moved = chunk.model_copy(
            update={
                "start_time_utc": chunk.start_time_utc + number * late,
                "end_time_utc": chunk.end_time_utc + number * late,
            }
        )
        bus.publish(envelope.model_copy(update={"payload": moved}))
    detector = DetectorStub()
    teller = Teller(bus, "detector", now=lambda: T0 + timedelta(seconds=501))
    runner = StageRunner(bus, detector, teller=teller)
    while runner.step():
        pass
    assert detector.gap_resets > 0, "the drift has to be enough for this test to say anything"
    teller.tell()
    sign = bus.log(topics.LIFE)[-1].payload
    assert isinstance(sign, SignOfLife)
    channel = detector._channels[(None, A, RATE_HZ)]
    assert sign.streams[0].unbroken_since_utc == channel.pieces[-1].since_utc
