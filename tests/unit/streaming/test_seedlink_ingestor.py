"""SeedLink ingestor with a fake feed: every chunk lands on serac.waveforms."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

import pytest
from typer.testing import CliRunner

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.seismic.seedlink import SeedLinkClientLike, SeedLinkFeed
from serac.cli_stream import app
from serac.domain import topics
from serac.domain.seismic import SeismicTrace, Sncl
from serac.ports.clock import VirtualClock
from serac.ports.seismic import WaveformFeed
from serac.streaming.seedlink_ingestor import SeedLinkIngestor
from serac.streaming.synthetic import synthetic_chunks

T0 = datetime(2026, 1, 1, tzinfo=UTC)


class FakeFeed(WaveformFeed):
    def __init__(self, chunks: list[SeismicTrace]) -> None:
        self.chunks = chunks
        self.subscribed: list[Sncl] = []
        self.closed = False

    def subscribe(self, sncls: Sequence[Sncl]) -> None:
        self.subscribed = list(sncls)

    def run(self, on_chunk: Callable[[SeismicTrace], None], *, max_chunks: int | None) -> int:
        n = 0
        for chunk in self.chunks:
            if max_chunks is not None and n >= max_chunks:
                break
            on_chunk(chunk)
            n += 1
        return n

    def close(self) -> None:
        self.closed = True


def test_ingestor_publishes_every_chunk_and_closes_the_feed() -> None:
    chunks = list(synthetic_chunks(start_utc=T0, n_chunks=4))
    feed = FakeFeed(chunks)
    bus = InMemoryBus()
    summary = SeedLinkIngestor(feed, bus).run([chunks[0].sncl], max_chunks=3)
    assert summary.chunks_published == 3
    assert summary.sncls == ("XX.SYNTH..BHZ",)
    assert feed.subscribed == [chunks[0].sncl]
    assert feed.closed
    log = bus.log(topics.WAVEFORMS)
    assert len(log) == 3
    assert all(e.producer == "seedlink-ingestor" and e.schema_name == "seismic-trace" for e in log)
    assert [e.stream_time_utc for e in log] == [c.start_time_utc for c in chunks[:3]]


def test_the_command_says_on_stderr_since_when_nobody_listens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An operator who looks at the terminal must see a silence (gap 194)."""

    class Dead:
        def __init__(
            self, server: str | None, *, max_reconnects: int | None, **_options: object
        ) -> None:
            clock = VirtualClock()

            def no_answer(_server: str) -> SeedLinkClientLike:
                time.sleep(0.4)
                raise OSError("no answer")

            self.feed = SeedLinkFeed(
                server, client_factory=no_answer, clock=clock, max_reconnects=max_reconnects
            )

        def __getattr__(self, name: str) -> object:
            return getattr(self.feed, name)

    monkeypatch.setattr("serac.adapters.seismic.seedlink.SeedLinkFeed", Dead)
    arguments = ["run", "seedlink", "--stream", "NK.KKN..BHZ", "--server", "a:1,b:2"]
    result = CliRunner().invoke(app, [*arguments, "--max-reconnects", "4", "--status-every", "1"])
    assert result.exit_code == 1
    lines = [line for line in result.stderr.splitlines() if "NOT CONNECTED" in line]
    assert len(lines) >= 2, "one while it runs, one at the end"
    assert "no new record since" in lines[-1] and "4 new tries" in lines[-1]
