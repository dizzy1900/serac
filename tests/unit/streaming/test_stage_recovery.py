"""A crash in a stage must redeliver, not strand, the batch it had already read.

`StageRunner` promises at-least-once delivery. Until this file existed nothing in the tree ever
read a pending entry back, so every message a crashed batch had been handed stayed pending for
good and a restart did not recover it. Both buses are exercised: the Redis one on `fakeredis`,
because that is the lane where a process really can die and come back.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

import fakeredis
import pytest
from pydantic import BaseModel

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.envelope import Envelope
from serac.domain.seismic import SeismicTrace
from serac.ports.bus import BusError, MessageBus, Received
from serac.ports.clock import VirtualClock
from serac.streaming.stage import Stage, StageRunner
from serac.streaming.synthetic import synthetic_chunks

T0 = datetime(2026, 8, 26, 2, 50, tzinfo=UTC)


@pytest.fixture(params=["in_memory", "redis_streams"])
def bus(request: pytest.FixtureRequest) -> Iterator[MessageBus]:
    instance: MessageBus
    if request.param == "in_memory":
        instance = InMemoryBus()
    else:
        instance = RedisStreamsBus(fakeredis.FakeRedis(server=fakeredis.FakeServer()))
    yield instance
    instance.close()


class Recorder(Stage):
    """Records what it finished; raises on the sequence numbers it was told to choke on."""

    name = "recorder"
    input_topic = topics.WAVEFORMS
    group = "recorder"

    def __init__(self, fail_on: dict[int, int] | None = None, error: type[BaseException] = OSError):
        self.done: list[int] = []
        self.attempts: list[int] = []
        self.fail_on = dict(fail_on or {})  # sequence -> how many more times it fails
        self.error = error

    def process(self, received: Received) -> list[Envelope[BaseModel]]:
        payload = received.envelope.payload
        assert isinstance(payload, SeismicTrace)
        self.attempts.append(payload.sequence)
        if self.fail_on.get(payload.sequence, 0) > 0:
            self.fail_on[payload.sequence] -= 1
            raise self.error(f"cannot process {payload.sequence}")
        self.done.append(payload.sequence)
        return []


def publish(bus: MessageBus, n: int, start: int = 0) -> None:
    chunks = list(synthetic_chunks(start_utc=T0, n_chunks=start + n, chunk_seconds=1))
    for chunk in chunks[start:]:
        bus.publish(
            wrap(chunk, topic=topics.WAVEFORMS, producer="t", stream_time_utc=chunk.start_time_utc)
        )


def drain(runner: StageRunner) -> None:
    for _ in range(50):
        if runner.step() == 0:
            return
    raise AssertionError("the runner never went idle")


def test_a_restarted_runner_finishes_the_batch_the_crashed_one_was_handed(bus: MessageBus) -> None:
    """The reviewer's case: a process kill on message 2 of 5 used to strand messages 2 to 5."""
    crashed = Recorder(fail_on={1: 1}, error=KeyboardInterrupt)
    runner = StageRunner(bus, crashed)
    publish(bus, 5)
    with pytest.raises(KeyboardInterrupt):
        runner.step()
    assert crashed.done == [0]

    restarted = Recorder()
    drain(StageRunner(bus, restarted))
    assert restarted.done == [1, 2, 3, 4], "the undelivered batch was lost, or came out of order"
    assert bus.pending(topics.WAVEFORMS, "recorder") == 0


def test_recovered_messages_are_handled_before_new_ones(bus: MessageBus) -> None:
    runner = StageRunner(bus, Recorder(fail_on={0: 1}))
    publish(bus, 2)
    with pytest.raises(OSError):
        runner.step()
    publish(bus, 1, start=2)
    restarted = Recorder()
    drain(StageRunner(bus, restarted))
    assert restarted.done == [0, 1, 2]


def test_a_poison_message_is_dead_lettered_and_its_neighbours_are_not(bus: MessageBus) -> None:
    publish(bus, 5)
    stage = Recorder(fail_on={1: 10_000})
    for _ in range(10):  # a supervisor restarting the process each time it dies
        try:
            drain(StageRunner(bus, stage, max_deliveries=3))
        except OSError:
            continue
        break
    assert stage.done == [0, 2, 3, 4]
    assert stage.attempts.count(1) == 3
    assert bus.pending(topics.WAVEFORMS, "recorder") == 0
    letters = bus.dead_letters(topics.WAVEFORMS)
    assert len(letters) == 1
    assert "3 deliveries" in letters[0].reason


def test_run_forever_survives_a_poison_message(
    bus: MessageBus, caplog: pytest.LogCaptureFixture
) -> None:
    publish(bus, 3)
    stage = Recorder(fail_on={0: 10_000})
    runner = StageRunner(bus, stage, max_deliveries=2)
    clock = VirtualClock(T0)
    processed = runner.run_forever(
        clock=clock,
        block_ms=0,
        should_stop=lambda: clock.now().timestamp() > T0.timestamp() + 30,
    )
    assert stage.done == [1, 2]
    assert processed == 2
    assert runner.dead_lettered == 1
    assert "cannot process 0" in caplog.text, "a swallowed failure must at least be logged"


def test_run_forever_does_not_swallow_a_dead_bus() -> None:
    bus = InMemoryBus()
    runner = StageRunner(bus, Recorder())
    bus.close()
    with pytest.raises(BusError, match="closed"):
        runner.run_forever(clock=VirtualClock(T0), should_stop=lambda: False)


def test_another_live_consumers_messages_are_left_alone_until_they_go_idle(
    bus: MessageBus,
) -> None:
    publish(bus, 2)
    bus.ensure_group(topics.WAVEFORMS, "recorder")
    bus.read(topics.WAVEFORMS, "recorder", "gone")

    patient = Recorder()
    drain(StageRunner(bus, patient, consumer="here", claim_idle_ms=60_000))
    assert patient.done == []

    eager = Recorder()
    drain(StageRunner(bus, eager, consumer="here", claim_idle_ms=0))
    assert eager.done == [0, 1]


def test_an_undecodable_entry_cannot_block_the_lane() -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    stage = Recorder()
    runner = StageRunner(bus, stage, max_deliveries=2)
    client.xadd(topics.WAVEFORMS, {b"other": b"x"})
    client.xadd(topics.WAVEFORMS, {b"envelope": b"not json"})
    publish(bus, 1)
    clock = VirtualClock(T0)
    runner.run_forever(
        clock=clock,
        block_ms=0,
        should_stop=lambda: clock.now().timestamp() > T0.timestamp() + 30,
    )
    assert stage.done == [0]
    assert runner.dead_lettered == 2
    assert len(bus.dead_letters(topics.WAVEFORMS)) == 2
