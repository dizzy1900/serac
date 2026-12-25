"""A crash in a stage must redeliver, not strand, the batch it had already read.

`StageRunner` promises at-least-once delivery. Until this file existed nothing in the tree ever
read a pending entry back, so every message a crashed batch had been handed stayed pending for
good and a restart did not recover it. Both buses are exercised: the Redis one on `fakeredis`,
because that is the lane where a process really can die and come back.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import fakeredis
import pytest
from pydantic import BaseModel

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.envelope import Envelope
from serac.domain.force_history import ForceHistory
from serac.domain.seismic import SeismicTrace
from serac.ports.bus import BusError, MessageBus, Received
from serac.ports.clock import VirtualClock
from serac.streaming.cap_stage import CapStage
from serac.streaming.cap_stub import CapStub
from serac.streaming.detector_port import StubDetector
from serac.streaming.detector_stage import DetectorStage
from serac.streaming.detector_stub import DetectorStub
from serac.streaming.stage import Stage, StageRunner, UnusableMessageError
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
    assert "not seen by this process" in letters[0].reason  # each restart forgot the error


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
    (letter,) = bus.dead_letters(topics.WAVEFORMS)
    assert "2 deliveries" in letter.reason
    assert "OSError: cannot process 0" in letter.reason, "an operator cannot see why it failed"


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


def test_two_channels_that_never_decode_do_not_delay_a_third(bus: MessageBus) -> None:
    """They used to cost about 4 s a chunk, so two of them starved every other station."""
    chunk_s, n = 5, 60
    arrived: dict[int, float] = {}
    clock = VirtualClock(T0)

    class Lane(Recorder):
        def process(self, received: Received) -> list[Envelope[BaseModel]]:
            payload = received.envelope.payload
            assert isinstance(payload, SeismicTrace)
            if payload.sequence % 3:
                raise ValueError("junk")
            arrived[payload.sequence // 3] = (clock.now() - T0).total_seconds()
            return []

    runner = StageRunner(bus, Lane())
    chunks = list(synthetic_chunks(start_utc=T0, n_chunks=3 * n, chunk_seconds=1))
    published = 0

    def feed() -> bool:
        nonlocal published
        elapsed = (clock.now() - T0).total_seconds()
        while published < n and published * chunk_s <= elapsed:
            for chunk in chunks[3 * published : 3 * published + 3]:
                bus.publish(wrap(chunk, topic=topics.WAVEFORMS, producer="t", stream_time_utc=T0))
            published += 1
        return elapsed > n * chunk_s + 60

    runner.run_forever(clock=clock, block_ms=0, should_stop=feed)
    assert len(arrived) == n
    assert max(at - i * chunk_s for i, at in arrived.items()) < 1.0
    assert runner.dead_lettered == 2 * n


def test_a_message_that_cannot_ever_work_is_set_aside_on_the_first_failure(
    bus: MessageBus,
) -> None:
    publish(bus, 2)
    stage = Recorder(fail_on={0: 10_000}, error=UnusableMessageError)
    clock = VirtualClock(T0)
    runner = StageRunner(bus, stage)
    runner.run_forever(
        clock=clock, block_ms=0, should_stop=lambda: (clock.now() - T0).total_seconds() > 30
    )
    assert stage.attempts.count(0) == 1
    assert stage.done == [1]
    assert "unusable" in bus.dead_letters(topics.WAVEFORMS)[0].reason


def test_a_strict_step_also_remembers_why_a_message_failed(bus: MessageBus) -> None:
    publish(bus, 1)
    runner = StageRunner(bus, Recorder(fail_on={0: 10_000}), max_deliveries=2)
    for _ in range(2):
        with pytest.raises(OSError):
            runner.step()
    runner.step()
    assert "OSError: cannot process 0" in bus.dead_letters(topics.WAVEFORMS)[0].reason


@pytest.mark.parametrize("name", ["cap", "cap-stub", "detector", "detector-stub"])
def test_a_payload_of_the_wrong_type_is_set_aside_on_its_first_delivery(
    name: str, bus: MessageBus, repo_root: Path
) -> None:
    """It used to be retried for 15 s and then dead-lettered without its cause."""
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    stage: Stage = {
        "cap": lambda: CapStage(xsd_path=xsd, load_key_from_env=False),
        "cap-stub": lambda: CapStub(xsd_path=xsd),
        "detector": lambda: DetectorStage(StubDetector()),
        "detector-stub": DetectorStub,
    }[name]()
    runner = StageRunner(bus, stage)
    bus.publish(wrap(ForceHistory(), topic=stage.input_topic, producer="t", stream_time_utc=T0))
    steps = 0

    def after_one_step() -> bool:
        nonlocal steps
        steps += 1
        return steps > 1

    runner.run_forever(clock=VirtualClock(T0), block_ms=0, should_stop=after_one_step)
    (letter,) = bus.dead_letters(stage.input_topic)
    assert "unusable" in letter.reason and "got ForceHistory" in letter.reason
    assert bus.pending(stage.input_topic, stage.group) == 0


def test_messages_trimmed_while_pending_are_counted_and_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    crashed = StageRunner(bus, Recorder(fail_on={0: 1}, error=KeyboardInterrupt))
    publish(bus, 5)
    with pytest.raises(KeyboardInterrupt):
        crashed.step()
    client.xtrim(topics.WAVEFORMS, maxlen=1, approximate=False)
    stage = Recorder()
    runner = StageRunner(bus, stage)
    drain(runner)
    assert stage.done == [4]
    assert runner.dead_lettered == 4
    assert "message lost" in caplog.text


def test_messages_trimmed_before_anybody_read_them_are_counted_and_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    stage = Recorder()
    runner = StageRunner(bus, stage)
    publish(bus, 5)
    client.xtrim(topics.WAVEFORMS, maxlen=1, approximate=False)
    drain(runner)
    assert stage.done == [4]
    assert runner.lost_unread == 4
    assert "4 message(s) were trimmed" in caplog.text


def test_trimming_what_was_already_handled_is_not_a_loss() -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    runner = StageRunner(bus, Recorder())
    publish(bus, 5)
    drain(runner)
    client.xtrim(topics.WAVEFORMS, maxlen=1, approximate=False)
    drain(runner)
    publish(bus, 1, start=5)
    drain(runner)
    assert runner.lost_unread == 0


@pytest.mark.parametrize(("kept", "lost"), [(0, 5), (1, 4)])
def test_a_loss_is_counted_once_however_often_the_stage_looks(
    kept: int, lost: int, caplog: pytest.LogCaptureFixture
) -> None:
    """An idle stage steps ten times a second, and an emptied stream stays empty."""
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    runner = StageRunner(bus, Recorder())
    publish(bus, 5)
    client.xtrim(topics.WAVEFORMS, maxlen=kept, approximate=False)
    for _ in range(6):
        runner.step()
    assert runner.lost_unread == lost
    assert caplog.text.count("were trimmed") == 1

    # A second loss is added to the first, not hidden by it.
    publish(bus, 3, start=5)
    drain(runner)
    assert runner.lost_unread == lost
    publish(bus, 2, start=8)
    client.xtrim(topics.WAVEFORMS, maxlen=0, approximate=False)
    for _ in range(3):
        runner.step()
    assert runner.lost_unread == lost + 2


def test_a_loss_that_grows_before_the_stage_reads_again_counts_the_growth() -> None:
    client = fakeredis.FakeRedis(server=fakeredis.FakeServer())
    bus = RedisStreamsBus(client)
    runner = StageRunner(bus, Recorder())
    for start in (0, 5):
        publish(bus, 5, start=start)
        client.xtrim(topics.WAVEFORMS, maxlen=0, approximate=False)
        runner.step()
    assert runner.lost_unread == 10
