"""Live Redis Streams check. Needs `SERAC_REDIS_URL`; skipped otherwise (see conftest)."""

from __future__ import annotations

import os
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import redis

from serac.adapters.bus.redis_streams import RedisStreamsBus
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.life import ChainCondition, Link
from serac.domain.seismic import Sncl, TraceProvenance, TraceSource
from serac.streaming import chain, life
from serac.streaming.cap_stage import CapStage
from serac.streaming.detector_stub import DetectorStub
from serac.streaming.stage import Stage, StageRunner
from serac.streaming.synthetic import synthetic_chunks

pytestmark = pytest.mark.redis
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def test_publish_read_ack_on_live_server() -> None:
    url = os.environ["SERAC_REDIS_URL"]
    topic = f"serac.test.{uuid.uuid4().hex}"
    client = redis.Redis.from_url(url)
    bus = RedisStreamsBus(client, maxlen=100)
    try:
        bus.ensure_group(topic, "g")
        chunks = list(
            synthetic_chunks(
                start_utc=datetime(2026, 1, 1, tzinfo=UTC), n_chunks=3, chunk_seconds=1
            )
        )
        for chunk in chunks:
            bus.publish(
                wrap(chunk, topic=topic, producer="live-test", stream_time_utc=chunk.start_time_utc)
            )
        got = bus.read(topic, "g", "c0", count=10, block_ms=500)
        assert [r.envelope.payload for r in got] == chunks
        assert bus.pending(topic, "g") == 3
        assert bus.ack(topic, "g", [r.message_id for r in got]) == 3
        assert bus.pending(topic, "g") == 0
    finally:
        client.delete(topic)
        bus.close()


@pytest.fixture
def client() -> Iterator[redis.Redis]:
    """A server of its own may be emptied; any other is left as it was found."""
    found = redis.Redis.from_url(os.environ["SERAC_REDIS_URL"])
    if found.dbsize():
        pytest.skip("this Redis is not empty, and these tests use the real topics")
    yield found
    found.flushdb()
    found.close()


def test_the_questions_of_one_who_only_looks_on_a_live_server(client: redis.Redis) -> None:
    bus, topic = RedisStreamsBus(client, maxlen=1000), topics.WAVEFORMS
    assert bus.unfinished(topic, "g") is None and bus.read_after(topic, None) == []
    bus.ensure_group(topic, "g")
    assert bus.unfinished(topic, "g") == 0
    chunk = next(synthetic_chunks(start_utc=datetime(2026, 1, 1, tzinfo=UTC), n_chunks=1))

    def publish() -> str:
        return bus.publish(wrap(chunk, topic=topic, producer="t", stream_time_utc=T0))

    ids = [publish() for _ in range(1500)]
    assert bus.missing(topic, ids) == [] and client.xlen(topic) < 1500, "trimmed is not lost"
    assert [s.message_id for s in bus.read_after(topic, ids[-3])] == ids[-2:]
    assert bus.unfinished(topic, "g")
    while got := bus.read(topic, "g", "c0", count=500):
        bus.ack(topic, "g", [r.message_id for r in got])
    assert bus.unfinished(topic, "g") == 0
    client.delete(topic)
    assert bus.missing(topic, [*ids[-5:], publish()]) == ids[-5:]


def test_a_whole_chain_on_a_live_server_lives_and_dies(
    client: redis.Redis, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real detector stub and alert stage in threads, a made-up feed, and short times."""
    for module in (life, chain):
        for name, seconds in (
            ("SIGN_EVERY_S", 0.2),
            ("GONE_S", 2.0),
            ("LATE_S", 2.0),
            ("UNBROKEN_S", 2.5),
        ):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, seconds)
    key = "NK.KKN..BHZ"
    url = os.environ["SERAC_REDIS_URL"]
    dead: set[str] = set()
    xsd = repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"

    def stage(made: Stage, link: Link) -> None:
        bus = RedisStreamsBus.from_url(url)
        runner = StageRunner(bus, made, teller=life.Teller(bus, link, check=made.trouble))
        runner.run_forever(block_ms=50, should_stop=lambda: bool(dead & {link, "all"}))
        bus.close()

    def feed() -> None:
        bus = RedisStreamsBus.from_url(url)
        teller = life.Teller(bus, "feed")
        start = datetime.now(tz=UTC) - timedelta(seconds=1)
        while not dead & {"feed", "all"}:
            (made,) = synthetic_chunks(start_utc=start, n_chunks=1, chunk_seconds=1)
            told = TraceProvenance(source=TraceSource.seedlink, notes="made up for a test")
            chunk = made.model_copy(update={"sncl": Sncl.from_key(key), "provenance": told})
            bus.publish(wrap(chunk, topic=topics.WAVEFORMS, producer="t", stream_time_utc=start))
            teller.heard(key, chunk.end_time_utc)
            teller.tell_if_due()
            start += timedelta(seconds=1)
            time.sleep(1)
        bus.close()

    threads = [
        threading.Thread(target=feed),
        threading.Thread(target=stage, args=(DetectorStub(), "detector")),
        threading.Thread(target=stage, args=(CapStage(xsd_path=xsd), "cap")),
    ]
    reader = chain.ChainWatch(RedisStreamsBus.from_url(url), chain.Plan.of([key]))

    def until(wanted: ChainCondition, seconds: float) -> None:
        end = time.monotonic() + seconds
        while (state := reader.look()).condition is not wanted:
            assert time.monotonic() < end, state.why
            time.sleep(0.1)

    try:
        for thread in threads:
            thread.start()
        until(ChainCondition.listening, 15)
        dead.add("feed")  # without a last word
        until(ChainCondition.nobody_is_listening, 5)
    finally:
        dead.add("all")
        for thread in threads:
            thread.join(timeout=10)
