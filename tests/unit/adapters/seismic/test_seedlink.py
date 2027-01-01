"""SeedLink feed driven by a fake client whose `run` replays fixture traces (offline)."""

from __future__ import annotations

import gc
import math
import socket
import threading
import time
import weakref
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from obspy import Trace, UTCDateTime, read
from obspy.clients.seedlink.client import seedlinkconnection
from obspy.clients.seedlink.easyseedlink import EasySeedLinkClient

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.obspy_codec import encode_mseed
from serac.adapters.seismic.seedlink import (
    CONNECT_TIMEOUT_S,
    LONGEST_PAUSE_S,
    MARGIN_S,
    STEADY_S,
    UNVERIFIED_NOTE,
    SeedLinkClientLike,
    SeedLinkFeed,
    SeedLinkFeedError,
    Station,
    obspy_client_factory,
)
from serac.domain.seismic import SeismicTrace, Sncl, TraceEncoding, TraceSource
from serac.ports.clock import VirtualClock

KKN = Sncl(network="NK", station="KKN", location="", channel="BHZ")
EVN = Sncl(network="IO", station="EVN", location="", channel="BHZ")


def _records(fixtures_dir: Path, pieces: int = 3) -> list[Trace]:
    """Fixture traces cut into 512-sample pieces, standing in for SeedLink packets."""
    out: list[Trace] = []
    for name in ("NK.KKN..BHZ.mseed", "IO.EVN..BHZ.mseed"):
        trace = read(str(fixtures_dir / "seismic" / "langtang-2026" / name))[0]
        for i in range(pieces):
            piece = trace.slice(
                trace.stats.starttime + i * 10,
                trace.stats.starttime + (i + 1) * 10 - trace.stats.delta,
            )
            out.append(piece)
    return out


class FakeClient:
    instances: list[FakeClient] = []

    def __init__(self, server: str, traces: list[Trace], *, failures: list[int]) -> None:
        self.server = server
        self.traces = traces
        self.failures = failures  # shared counter across reconnects: [remaining failures]
        self.selected: list[tuple[str, str, str | None]] = []
        self.closed = False
        self.on_data: Callable[[Trace], None] = lambda _t: None
        FakeClient.instances.append(self)

    def select_stream(self, net: str, station: str, selector: str | None = None) -> None:
        self.selected.append((net, station, selector))

    def go_on(self, since: Mapping[Station, datetime], after: Mapping[Station, int]) -> None:
        pass

    def numbers(self) -> dict[Station, int]:
        return {}

    def run(self) -> None:
        if self.failures[0] > 0:
            self.failures[0] -= 1
            raise OSError("connection reset")
        for trace in self.traces:
            self.on_data(trace)

    def terminate(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def _reset_instances(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seedlink, "addresses_of", lambda host, _port: [host])  # no DNS query
    FakeClient.instances.clear()


def _factory(traces: list[Trace], *, fail_first: int = 0) -> Callable[[str], SeedLinkClientLike]:
    failures = [fail_first]

    def make(server: str) -> SeedLinkClientLike:
        return FakeClient(server, traces, failures=failures)

    return make


def test_describe_is_a_dry_run_that_flags_the_endpoint_unverified() -> None:
    feed = SeedLinkFeed("example.invalid:18000", client_factory=_factory([]))
    feed.subscribe([KKN, EVN])
    described = feed.describe().as_dict()
    assert described["server"] == "example.invalid:18000"
    assert described["streams"] == ["NK.KKN..BHZ", "IO.EVN..BHZ"]
    assert described["verified_live"] is False
    assert UNVERIFIED_NOTE in described["notes"]
    assert FakeClient.instances == []  # nothing connected


def test_server_defaults_to_settings() -> None:
    feed = SeedLinkFeed(client_factory=_factory([]))
    assert feed.server == "geofon.gfz.de:18000"
    assert feed.servers == ["geofon.gfz.de:18000", "rtserve.earthscope.org:18000"]
    assert SeedLinkFeed(" a:1, b:2 ,a:1,").servers == ["a:1", "b:2"]
    with pytest.raises(SeedLinkFeedError, match="no SeedLink server"):
        SeedLinkFeed(" , ")
    for wrong in ("a:1,b:notaport", "a:1,b:99999", "a:1,:18000"):
        with pytest.raises(SeedLinkFeedError, match="not a SeedLink server"):
            SeedLinkFeed(wrong)


def test_run_delivers_chunks_with_per_sncl_sequence(fixtures_dir: Path) -> None:
    traces = _records(fixtures_dir)
    feed = SeedLinkFeed("example.invalid:18000", client_factory=_factory(traces), max_reconnects=0)
    feed.subscribe([KKN, EVN])
    got: list[SeismicTrace] = []
    delivered = feed.run(got.append, max_chunks=None)
    assert delivered == 6 == len(got)
    client = FakeClient.instances[0]
    assert client.selected == [("NK", "KKN", "BHZ"), ("IO", "EVN", "BHZ")]
    assert [c.sequence for c in got if c.sncl == KKN] == [0, 1, 2]
    assert [c.sequence for c in got if c.sncl == EVN] == [0, 1, 2]
    for chunk in got:
        assert chunk.encoding == TraceEncoding.miniseed
        assert chunk.provenance.source == TraceSource.seedlink
        assert chunk.provenance.server == "example.invalid:18000"
        assert chunk.provenance.notes == UNVERIFIED_NOTE
        assert chunk.npts == 500 or chunk.npts == 200  # 10 s at 50 Hz / 20 Hz


def test_max_chunks_stops_the_stream_and_closes(fixtures_dir: Path) -> None:
    feed = SeedLinkFeed("x:1", client_factory=_factory(_records(fixtures_dir)))
    feed.subscribe([KKN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=2) == 2
    assert len(got) == 2
    assert FakeClient.instances[0].closed


def test_reconnects_then_gives_up(fixtures_dir: Path) -> None:
    clock = VirtualClock()
    feed = SeedLinkFeed(
        "x:1",
        client_factory=_factory(_records(fixtures_dir), fail_first=2),
        clock=clock,
        max_reconnects=3,
        reconnect_delay_s=5.0,
        chance=lambda: 0.0,
    )
    feed.subscribe([KKN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=1) == 1
    assert feed.reconnects == 2
    assert clock.sleeps == [5.0, 10.0]

    feed2 = SeedLinkFeed(
        "x:1", client_factory=_factory([], fail_first=10), clock=clock, max_reconnects=1
    )
    feed2.subscribe([KKN])
    with pytest.raises(SeedLinkFeedError, match="gave up after 1 reconnects"):
        feed2.run(got.append, max_chunks=None)


def test_run_requires_subscription() -> None:
    feed = SeedLinkFeed("x:1", client_factory=_factory([]))
    with pytest.raises(SeedLinkFeedError, match="subscribe"):
        feed.run(lambda _c: None, max_chunks=None)
    with pytest.raises(SeedLinkFeedError):
        feed.subscribe([])


class _SocketToNowhere:
    """Stands in for an internet socket: one end of a local pair whose peer has said hello."""

    connects: list[tuple[str, int]] = []
    time_limits: list[float | None] = []

    def __init__(self, *_: object) -> None:
        self._end, self._peer = socket.socketpair()
        self._peer.sendall(b"SeedLink v3.1 (made up) :: SLPROTO:3.1\r\nNobody\r\n")

    def setsockopt(self, *_: object) -> None:
        pass

    def settimeout(self, value: float | None) -> None:
        self.time_limits.append(value)
        self._end.settimeout(value)

    def connect(self, address: tuple[str, int]) -> None:
        self.connects.append(address)

    def close(self) -> None:
        self._end.close()
        self._peer.close()

    def __getattr__(self, name: str) -> object:
        return getattr(self._end, name)


def test_the_real_client_connects_and_leaves_reconnecting_to_the_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gap 58: every test used a fake client, and the real one could not connect to any server."""
    monkeypatch.setattr(_SocketToNowhere, "connects", [])
    monkeypatch.setattr(_SocketToNowhere, "time_limits", [])
    fake = SimpleNamespace(**{**vars(socket), "socket": _SocketToNowhere})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    client = obspy_client_factory("example.invalid:18000")
    connection = client.conn  # type: ignore[attr-defined]
    assert _SocketToNowhere.connects == [("example.invalid", 18000)]
    assert _SocketToNowhere.time_limits[0] == CONNECT_TIMEOUT_S
    assert connection.timeout is None, "a time limit left behind would end a quiet stream"

    # ObsPy calls connect() again by itself when a stream is lost. The feed decides instead.
    connection.disconnect()
    with pytest.raises(Exception, match="the connection broke"):
        connection.connect()
    assert len(_SocketToNowhere.connects) == 1 and connection.timeout is None


def test_a_station_with_two_sensors_sends_only_the_one_asked_for(fixtures_dir: Path) -> None:
    """Gap 193: `II.AAK` sent `00` and `10` when serac asked for `00`."""
    other = [trace.copy() for trace in _records(fixtures_dir)[:3]]
    for trace in other:
        trace.stats.location = "10"
    traces = other + _records(fixtures_dir)
    feed = SeedLinkFeed("x:1", client_factory=_factory(traces), max_reconnects=0)
    feed.subscribe([KKN, EVN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=None) == 6
    assert {c.sncl for c in got} == {KKN, EVN}
    assert feed.unasked == {"NK.KKN.10.BHZ": 3}

    feed = SeedLinkFeed("x:1", client_factory=_factory(traces), max_reconnects=0)
    ten = Sncl(network="NK", station="KKN", location="10", channel="BHZ")
    feed.subscribe([ten])
    got.clear()
    assert feed.run(got.append, max_chunks=None) == 3
    assert {c.sncl for c in got} == {ten}
    assert FakeClient.instances[-1].selected == [("NK", "KKN", "10BHZ")]


def test_an_error_of_the_consumer_is_raised_and_not_taken_for_a_lost_connection(
    fixtures_dir: Path,
) -> None:
    feed = SeedLinkFeed(
        "x:1", client_factory=_factory(_records(fixtures_dir)), clock=VirtualClock()
    )
    feed.subscribe([KKN, EVN])

    def broken(_chunk: SeismicTrace) -> None:
        raise ZeroDivisionError("a fault in the detector")

    with pytest.raises(ZeroDivisionError, match="a fault in the detector"):
        feed.run(broken, max_chunks=None)
    assert feed.reconnects == 0 and len(FakeClient.instances) == 1
    assert FakeClient.instances[0].closed


def test_only_failures_in_a_row_count_towards_giving_up(fixtures_dir: Path) -> None:
    """A feed that runs for weeks loses its connection more than three times."""
    records = _records(fixtures_dir, 9)[:9]
    clock = VirtualClock()

    class BreaksAfterEachRecord(FakeClient):
        def run(self) -> None:
            clock.advance(STEADY_S)
            self.on_data(records[len(FakeClient.instances) - 1])
            if len(FakeClient.instances) < 9:
                raise OSError("connection reset")

    feed = SeedLinkFeed(
        "x:1",
        client_factory=lambda server: BreaksAfterEachRecord(server, records, failures=[0]),
        clock=clock,
        max_reconnects=3,
    )
    feed.subscribe([KKN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=None) == 9
    assert feed.reconnects == 8


class _MadeUpServer:
    """Speaks enough SeedLink over a local pair: sends one record, then hangs up."""

    refuses: tuple[str, ...] = ()
    then_silent_s = 0.0

    heard: list[list[str]] = []
    records: list[bytes] = []

    def __init__(self, *_: object) -> None:
        self._end, peer = socket.socketpair()
        turn = len(self.heard)
        self.heard.append([])
        threading.Thread(target=self._serve, args=(peer, turn), daemon=True).start()

    def _serve(self, peer: socket.socket, turn: int) -> None:
        with peer, peer.makefile("rb") as lines:
            word = b""
            while not word.endswith(b"END\r"):
                word = b""
                while not word.endswith(b"\r"):
                    byte = lines.read(1)
                    if not byte:
                        return
                    word += byte
                self.heard[turn].append(word.decode().strip())
                if word == b"HELLO\r":
                    peer.sendall(b"SeedLink v3.1 (made up) :: SLPROTO:3.1\r\nNobody\r\n")
                elif self.heard[turn][-1].startswith(self.refuses):
                    peer.sendall(b"ERROR\r\n")
                elif word != b"END\r":
                    peer.sendall(b"OK\r\n")
            if turn < len(self.records):
                peer.sendall(f"SL{turn + 1:06X}".encode() + self.records[turn])
            time.sleep(self.then_silent_s)

    def setsockopt(self, *_: object) -> None:
        pass

    def connect(self, _address: tuple[str, int]) -> None:
        pass

    def __getattr__(self, name: str) -> object:
        return getattr(self._end, name)


def _feed_of_made_up_server(
    monkeypatch: pytest.MonkeyPatch, records: list[bytes], clock: VirtualClock, **options: Any
) -> SeedLinkFeed:
    monkeypatch.setattr(_MadeUpServer, "heard", [])
    monkeypatch.setattr(_MadeUpServer, "records", records)
    fake = SimpleNamespace(**{**vars(socket), "socket": _MadeUpServer})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    monkeypatch.setattr(EasySeedLinkClient, "has_capability", lambda *_: True)
    return SeedLinkFeed("example.invalid:18000", clock=clock, **options)


@pytest.mark.parametrize("refuses", [(), ("TIME",), ("TIME", "DATA 0x")])
def test_a_server_that_hangs_up_is_asked_again_for_what_was_missed(
    fixtures_dir: Path, monkeypatch: pytest.MonkeyPatch, refuses: tuple[str, ...]
) -> None:
    """With ObsPy's real client. Without the mend it polls the dead connection for two minutes."""
    traces = _records(fixtures_dir)[3:5]
    due = _utc(traces[0].stats.endtime + traces[0].stats.delta)
    clock = VirtualClock(due)
    monkeypatch.setattr(_MadeUpServer, "refuses", refuses)
    records = [encode_mseed(t)[0][:512] for t in traces]
    limit = 5 if refuses else None
    feed = _feed_of_made_up_server(monkeypatch, records, clock, max_reconnects=limit)
    feed.subscribe([EVN])
    got: list[SeismicTrace] = []
    began = time.monotonic()
    if len(refuses) == 2:
        with pytest.raises(SeedLinkFeedError, match="gave up after 5"):
            feed.run(got.append, max_chunks=2)
    else:
        assert feed.run(got.append, max_chunks=2) == 2
        assert got[0].start_time_utc < got[1].start_time_utc
        assert feed.reconnects == 1
    assert time.monotonic() - began < 30
    first, second = _MadeUpServer.heard[:2]
    assert first == ["HELLO", "STATION  EVN IO", "SELECT BHZ", "DATA", "END"]
    since = got[0].start_time_utc + timedelta(seconds=1)  # not before the first record of all
    asked = (
        f"TIME {since.year},{since.month},{since.day},{since.hour},{since.minute},{since.second}"
    )
    assert second[3] == asked
    if refuses:
        assert second[4:6] == ["SELECT BHZ", "DATA 0x2"], "it goes on after the last record it had"


def test_a_server_that_only_falls_silent_is_a_failure_too(
    fixtures_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "SILENT_AFTER_S", 0.5)
    monkeypatch.setattr(_MadeUpServer, "then_silent_s", 20.0)
    traces = _records(fixtures_dir)[3:5]
    clock = VirtualClock(_utc(traces[1].stats.endtime))
    records = [encode_mseed(t)[0][:512] for t in traces]
    feed = _feed_of_made_up_server(monkeypatch, records, clock)
    feed.subscribe([EVN])
    began = time.monotonic()
    assert feed.run(lambda _c: None, max_chunks=2) == 2
    assert feed.reconnects == 1 and time.monotonic() - began < 15
    assert "silent for 0.5 s" in str(feed.status().last_error)


def test_a_server_that_refuses_every_station_is_a_failure_of_the_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ObsPy asked such a server again every 30 s for ever, and nobody heard of it."""
    monkeypatch.setattr(_MadeUpServer, "refuses", ("STATION",))
    clock = VirtualClock()
    feed = _feed_of_made_up_server(monkeypatch, [], clock, max_reconnects=1)
    feed.subscribe([EVN])
    with pytest.raises(SeedLinkFeedError, match="gave up after 1"):
        feed.run(lambda _c: None, max_chunks=1)
    assert len(clock.sleeps) == 1 and len(_MadeUpServer.heard) == 2


def test_a_refused_station_is_named(
    monkeypatch: pytest.MonkeyPatch, fixtures_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(_MadeUpServer, "refuses", ("STATION  KKN",))
    trace = _records(fixtures_dir)[3]
    clock = VirtualClock(_utc(trace.stats.endtime))
    feed = _feed_of_made_up_server(monkeypatch, [encode_mseed(trace)[0][:512]], clock)
    feed.subscribe([KKN, EVN])
    assert feed.run(lambda _c: None, max_chunks=1) == 1
    assert "refuses NK.KKN: NOTHING WILL COME" in caplog.text


def test_a_time_out_while_asking_for_a_station_ends_the_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ObsPy would go on listening without that station."""
    fake = SimpleNamespace(**{**vars(socket), "socket": _SocketToNowhere})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    client = obspy_client_factory("example.invalid:18000")
    connection = client.conn  # type: ignore[attr-defined]
    connection.add_stream("NK", "KKN", "BHZ", -1, None)
    client.go_on({}, {("NK", "KKN"): 0xFFFFFF})
    assert connection.streams[0].seqnum + 1 == 0xFFFFFF, "the highest number a server knows"

    def no_answer(*_: object) -> bytes:
        raise TimeoutError("timed out")

    monkeypatch.setattr(connection, "send_data", no_answer)
    with pytest.raises(TimeoutError):
        connection.negotiate_station(connection.streams[0])
    assert connection.socket is None


def test_close_from_another_thread_ends_a_silent_connection(
    fixtures_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "SILENT_AFTER_S", 1.0)
    monkeypatch.setattr(_MadeUpServer, "then_silent_s", 10.0)
    trace = _records(fixtures_dir)[3]
    clock = VirtualClock(_utc(trace.stats.endtime))
    feed = _feed_of_made_up_server(monkeypatch, [encode_mseed(trace)[0][:512]], clock)
    feed.subscribe([EVN])

    def close_soon(_chunk: SeismicTrace) -> None:
        threading.Timer(0.2, feed.close).start()

    assert feed.run(close_soon, max_chunks=None) == 1
    assert feed.reconnects == 0 and not feed.status().connected


def test_a_fault_in_the_code_is_not_taken_for_a_dead_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gap 58: a TypeError while connecting looked like a server that does not answer."""
    monkeypatch.setattr(seedlink, "CONNECT_TIMEOUT_S", None)
    fake = SimpleNamespace(**{**vars(socket), "socket": _SocketToNowhere})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    feed = SeedLinkFeed("example.invalid:18000", clock=VirtualClock())
    feed.subscribe([EVN])
    with pytest.raises(TypeError):
        feed.run(lambda _c: None, max_chunks=1)
    assert feed.reconnects == 0


# ---------------------------------------------------------------- breaks, on made-up servers


T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _utc(when: Any) -> datetime:
    return when.datetime.replace(tzinfo=UTC)  # type: ignore[no-any-return]


def _record(sncl: Sncl, number: int) -> Trace:
    """Made up in memory: ten seconds of one stream, beginning `number` x 10 s after T0."""
    header = {
        "network": sncl.network,
        "station": sncl.station,
        "location": sncl.location,
        "channel": sncl.channel,
        "sampling_rate": 1.0,
        "starttime": UTCDateTime(T0) + number * 10 + 0.5,
    }
    return Trace(np.arange(10, dtype=np.int32) + number, header)


class Ring:
    """A server that keeps records in the order in which they came, like ringserver.

    `up` are the stretches (seconds after T0) in which it answers. It sends a record as soon as
    that is complete, or `late[key]` seconds later, and keeps it for `keeps` seconds.
    """

    def __init__(self, clock: VirtualClock, up: list[tuple[float, float]], **options: Any) -> None:
        self.clock = clock
        self.up = up
        self.streams: list[Sncl] = options.get("streams", [KKN, EVN])
        self.late: dict[str, float] = options.get("late", {})
        self.keeps: float = options.get("keeps", 1e9)
        self.lacks: set[tuple[str, int]] = options.get("lacks", set())
        self.asked: list[tuple[float, dict[Station, float]]] = []
        self.after: list[dict[Station, int]] = []

    def now(self) -> float:
        return (self.clock.now() - T0).total_seconds()

    def content(self, until: int) -> list[tuple[float, str, int]]:
        found = [
            (10.0 * (n + 1) + self.late.get(s.key, 0.0), s.key, n)
            for s in self.streams
            for n in range(until)
            if (s.key, n) not in self.lacks
        ]
        return sorted(found)


class RingClient:
    def __init__(self, ring: Ring) -> None:
        self.ring = ring
        self.on_data: Callable[[Trace], None] = lambda _t: None
        self.begin: float | None = None
        self.closed = False
        self.end = next((b for a, b in ring.up if a <= ring.now() < b), None)
        if self.end is None:
            ring.asked.append((ring.now(), {}))
            raise OSError("no answer")

    def select_stream(self, net: str, station: str, selector: str | None = None) -> None:
        pass

    def go_on(self, since: Mapping[Station, datetime], after: Mapping[Station, int]) -> None:
        seconds = {k: (v - T0).total_seconds() for k, v in since.items()}
        self.ring.asked.append((self.ring.now(), seconds))
        self.ring.after.append(dict(after))
        # A real request is cut to whole seconds, and records seldom begin on one.
        self.begin = min((math.floor(x) for x in seconds.values()), default=None)

    def numbers(self) -> dict[Station, int]:
        return {("NK", "KKN"): 7}

    def run(self) -> None:
        assert self.end is not None
        opened = self.ring.now()
        sending = self.begin is None
        for arrives, key, number in self.ring.content(2000):
            if arrives >= self.end:
                break
            if self.begin is None:
                sending = arrives > opened
            elif arrives >= opened - self.ring.keeps and 10.0 * (number + 1) + 0.5 > self.begin:
                sending = True  # and all that came after it, of every stream
            if sending:
                self.ring.clock.advance(max(0.0, arrives - self.ring.now()))
                self.on_data(_record(Sncl.from_key(key), number))
        self.ring.clock.advance(max(0.0, self.end - self.ring.now()))
        raise OSError("connection reset")

    def terminate(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


def _listen(
    rings: dict[str, Ring], clock: VirtualClock, *, until: float, sncls: list[Sncl] | None = None
) -> tuple[SeedLinkFeed, dict[str, list[int]]]:
    """Run a feed without a limit of tries until `until`, and give the records for each stream."""

    class TimeIsUpError(Exception):
        pass

    def factory(server: str) -> SeedLinkClientLike:
        if rings[server].now() >= until:
            raise TimeIsUpError
        return RingClient(rings[server])

    feed = SeedLinkFeed(
        ",".join(rings),
        client_factory=factory,
        clock=clock,
        chance=lambda: 0.0,
        beside=lambda _look: None,  # looks at other servers: test_feed_unattended.py
    )
    feed.subscribe(sncls or [KKN, EVN])
    got: dict[str, list[int]] = {}

    def keep(chunk: SeismicTrace) -> None:
        number = int((chunk.start_time_utc - T0).total_seconds() // 10)
        got.setdefault(chunk.sncl.key, []).append(number)

    with pytest.raises(TimeIsUpError):
        feed.run(keep, max_chunks=None)
    return feed, got


def test_a_feed_never_gives_up_and_waits_longer_from_try_to_try() -> None:
    clock = VirtualClock(T0)
    dead = Ring(clock, [])
    feed, got = _listen({"a:1": dead}, clock, until=12_300)
    assert got == {} and feed.reconnects > 3
    assert clock.sleeps[:7] == [5, 10, 20, 40, 80, 160, LONGEST_PAUSE_S]
    assert set(clock.sleeps[6:]) == {LONGEST_PAUSE_S}
    assert len(dead.asked) < 60, "in 3 h 25 min; on 2026-12-31 it was 572"
    assert feed.switches == 0

    # A year and more of it: the pause must not overflow. Chance only makes it shorter.
    feed._failures, feed._chance = 5000, lambda: 1.0
    feed._failed(OSError("no answer"))
    assert clock.sleeps[-1] == pytest.approx(0.8 * LONGEST_PAUSE_S)


def test_the_pause_starts_again_once_new_records_arrive_and_not_for_old_ones() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 100), (400, 600), (610, 900)])
    feed, _ = _listen({"a:1": ring}, clock, until=900)
    assert clock.sleeps[:8] == [5, 10, 20, 40, 80, 160, 5, 10]
    assert feed.repeated["NK.KKN..BHZ"] > 0


def test_after_a_break_every_record_comes_once_also_the_late_ones() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 1000), (2000, 3000), (3500, 4001)], late={EVN.key: 700.0})
    feed, got = _listen({"a:1": ring}, clock, until=4001)
    assert got[KKN.key] == list(range(400))
    assert got[EVN.key] == list(range(330))
    assert not feed.gaps and feed.repeated


def test_what_the_server_no_longer_has_is_counted() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 1001), (3000, 4001)], keeps=500.0)
    feed, got = _listen({"a:1": ring}, clock, until=4001)
    lost = sorted(set(range(400)) - set(got[KKN.key]))
    assert len(got[KKN.key]) == len(set(got[KKN.key])) and lost
    assert feed.status().gaps == {KKN.key: 1, EVN.key: 1}
    assert feed.status().missing_s[KKN.key] == pytest.approx(10 * len(lost))


def test_a_silent_or_dead_server_is_left_for_the_next_and_nothing_comes_twice() -> None:
    clock = VirtualClock(T0)
    a = Ring(clock, [(0, 1001)])
    b = Ring(clock, [(0, 5000)], late={KKN.key: 30.0})
    feed, got = _listen({"a:1": a, "b:2": b}, clock, until=5000)
    assert got[KKN.key] == list(range(496)) and got[EVN.key] == list(range(499))
    assert not feed.gaps and feed.repeated
    status = feed.status()
    assert (status.server, status.switches, feed.reconnects) == ("b:2", 1, 3)
    assert a.asked[1] == (1006.0, {}), "one more try where it was"
    assert b.asked[0][0] == 1016.0 and b.asked[0][1][("NK", "KKN")] == 1000.5 - MARGIN_S
    assert b.after[0] == {}, "a number of the first server means nothing to the second"


def test_a_station_that_only_the_first_server_has_is_complete_after_coming_back() -> None:
    clock = VirtualClock(T0)
    a = Ring(clock, [(0, 1001), (12_000, 15_001)])
    b = Ring(clock, [(0, 12_000)], streams=[KKN])
    _, got = _listen({"a:1": a, "b:2": b}, clock, until=15_001)
    assert got[KKN.key] == got[EVN.key] == list(range(1500))


def test_it_does_not_ask_for_records_it_can_no_longer_recognise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Else the first server would send again what the second had sent, and it would pass as new."""
    monkeypatch.setattr(seedlink, "REMEMBERED", 50)
    clock = VirtualClock(T0)
    a = Ring(clock, [(0, 1001), (3000, 4001)])
    b = Ring(clock, [(0, 3000)], streams=[KKN])
    feed, got = _listen({"a:1": a, "b:2": b}, clock, until=4001)
    assert got[KKN.key] == list(range(400))
    assert len(got[EVN.key]) == len(set(got[EVN.key])) < 400
    assert feed.gaps == {EVN.key: 1}, "what that costs is counted"


def test_a_break_while_it_catches_up_loses_nothing() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 1001), (12_000, 12_400), (12_500, 13_001)])
    whole = ring.content

    def station_by_station(until: int) -> list[tuple[float, str, int]]:
        # As a server does that serves one station after the other: the second is cut off.
        found = whole(until)
        if 12_000 <= ring.now() < 12_400:
            return [x for x in found if x[1] == KKN.key]
        return found

    ring.content = station_by_station  # type: ignore[method-assign]
    _, got = _listen({"a:1": ring}, clock, until=13_001)
    assert got[KKN.key] == got[EVN.key] == list(range(1300))


def test_a_server_that_sends_a_little_and_hangs_up_is_not_hammered_but_left() -> None:
    clock = VirtualClock(T0)
    a = Ring(clock, [(t, t + 14) for t in range(0, 20_000, 15)])
    b = Ring(clock, [(0, 20_000)])
    feed, got = _listen({"a:1": a, "b:2": b}, clock, until=20_000, sncls=[KKN])
    assert feed.server == "b:2" and feed.reconnects < 5
    assert got[KKN.key] == list(range(len(got[KKN.key])))

    clock = VirtualClock(T0)
    a = Ring(clock, [(t, t + 14) for t in range(0, 20_000, 15)])
    feed, _ = _listen({"a:1": a}, clock, until=5_000, sncls=[KKN])
    assert max(clock.sleeps) == LONGEST_PAUSE_S and feed.reconnects < 30


def test_breaks_and_a_dead_station_do_not_make_it_ask_further_and_further_back() -> None:
    clock = VirtualClock(T0)
    silent = {(EVN.key, n) for n in range(10, 2000)}
    ring = Ring(clock, [(t, t + 500) for t in range(0, 12_000, 510)], lacks=silent)
    _, got = _listen({"a:1": ring}, clock, until=12_000)
    back = [at - min(since.values()) for at, since in ring.asked if since]
    assert max(back) < 3600 + MARGIN_S + 2 * 510
    assert got[KKN.key] == list(range(len(got[KKN.key])))


def test_a_stream_first_heard_after_a_break_is_asked_for_and_its_loss_is_counted() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 5), (3000, 4001)])
    feed, got = _listen({"a:1": ring}, clock, until=4001, sncls=[KKN])
    assert got[KKN.key] == list(range(400)) and not feed.gaps

    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 5), (1000, 1002), (3000, 4001)], keeps=500.0)
    feed, got = _listen({"a:1": ring}, clock, until=4001, sncls=[KKN])
    assert got[KKN.key][0] > 200
    assert feed.gaps == {KKN.key: 1} and feed.missing_s[KKN.key] == 10 * got[KKN.key][0] + 0.5


def test_it_does_not_ask_for_the_time_before_it_began() -> None:
    clock = VirtualClock(T0 + timedelta(seconds=1000))
    ring = Ring(clock, [(1000, 1101), (1130, 1500)])
    _, got = _listen({"a:1": ring}, clock, until=1500, sncls=[KKN])
    assert got[KKN.key] == list(range(100, 149))


def test_a_server_that_ends_the_stream_does_not_end_a_live_feed() -> None:
    clock = VirtualClock(T0)
    records = [_record(KKN, n) for n in range(3)]

    class SaysEnd(FakeClient):
        def run(self) -> None:
            self.on_data(records[len(FakeClient.instances) - 1])

    feed = SeedLinkFeed("a:1", client_factory=lambda s: SaysEnd(s, [], failures=[0]), clock=clock)
    feed.subscribe([KKN])
    assert feed.run(lambda _c: None, max_chunks=3) == 3
    assert feed.reconnects == 2 and "ended the stream" in str(feed.status().last_error)


def test_a_quiet_station_is_no_reason_to_switch_nor_to_ask_for_days_again() -> None:
    clock = VirtualClock(T0)
    silent = {(EVN.key, n) for n in range(10, 2000)}
    a = Ring(clock, [(0, 15_001), (15_004, 16_000)], lacks=silent)
    b = Ring(clock, [(0, 16_000)])
    feed, got = _listen({"a:1": a, "b:2": b}, clock, until=16_000)
    assert feed.switches == 0 and not b.asked
    assert got[EVN.key] == list(range(10))
    assert min(a.asked[1][1].values()) >= 15_000 - 3600 - MARGIN_S
    last = feed.status().last_record
    assert last[EVN.key] == T0 + timedelta(seconds=100), "the operator sees which one is quiet"


def test_a_record_from_the_future_does_not_hide_what_follows() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 1001), (2000, 3001)])
    sent = ring.content

    def with_a_wrong_clock(until: int) -> list[tuple[float, str, int]]:
        wrong = [(995.0, KKN.key, 9_000_000)] if ring.now() < 1000 else []
        return sorted([*sent(until), *wrong])

    ring.content = with_a_wrong_clock  # type: ignore[method-assign]
    _, got = _listen({"a:1": ring}, clock, until=3001, sncls=[KKN])
    assert sorted(got[KKN.key])[:-1] == list(range(300))


def test_records_with_the_same_time_and_other_samples_are_both_handed_over() -> None:
    """A clock that is set back must not make serac throw away what is new."""
    one, other = _record(KKN, 0), _record(KKN, 0)
    other.data = other.data + 1
    feed = SeedLinkFeed("x:1", client_factory=_factory([one, other, one]), max_reconnects=0)
    feed.subscribe([KKN])
    assert feed.run(lambda _c: None, max_chunks=None) == 2
    assert feed.repeated == {KKN.key: 1}


def test_a_record_the_consumer_refused_is_asked_for_again() -> None:
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 10_000)])
    feed = SeedLinkFeed("a:1", client_factory=lambda _s: RingClient(ring), clock=clock)
    feed.subscribe([KKN])
    got: list[int] = []

    def full_at_five(chunk: SeismicTrace) -> None:
        if len(got) == 5 and not feed.status().last_error and clock.now() < T0 + timedelta(hours=1):
            clock.advance(3600)
            raise OSError("the bus is full")
        got.append(int((chunk.start_time_utc - T0).total_seconds() // 10))

    with pytest.raises(OSError, match="the bus is full"):
        feed.run(full_at_five, max_chunks=None)
    assert feed.reconnects == 0
    assert ring.after == [{}] and feed._numbers == {}, "it counts the record that was not taken"
    sequences: list[int] = []

    def keep(chunk: SeismicTrace) -> None:
        sequences.append(chunk.sequence)
        full_at_five(chunk)

    feed.run(keep, max_chunks=10)
    assert sequences == list(range(5, 15))
    assert got == list(range(15))


def test_the_operator_sees_that_nobody_is_listening(caplog: pytest.LogCaptureFixture) -> None:
    clock = VirtualClock(T0)
    feed = SeedLinkFeed("a:1,b:2", client_factory=_factory([]), clock=clock)
    feed.subscribe([KKN])
    assert feed.status().no_record_since is None
    assert feed.status().line(clock.now()).startswith("not started; a:1")
    feed, _ = _listen(
        {"a:1": Ring(clock, [(0, 105)]), "b:2": Ring(clock, [])}, clock, until=4000, sncls=[KKN]
    )
    status = feed.status()
    assert not status.connected
    assert status.no_record_since == T0 + timedelta(seconds=100)
    assert status.failures_in_a_row == feed.reconnects > 5 and status.switches >= 2
    assert status.last_error is not None and "no answer" in status.last_error
    line = status.line(clock.now())
    assert "NOT CONNECTED" in line and "no new record since 2026-01-01T00:01:40Z" in line
    warnings = [r.getMessage() for r in caplog.records if "NOBODY IS LISTENING" in r.getMessage()]
    assert len(warnings) == feed.reconnects, "one for each failure"


def test_close_ends_a_feed_that_would_go_on_for_ever() -> None:
    clock = VirtualClock(T0)
    feed = SeedLinkFeed("a:1", client_factory=_factory([], fail_first=99), clock=clock)
    feed.subscribe([KKN])

    class ClosesWhileItWaits(VirtualClock):
        def sleep(self, seconds: float) -> None:
            super().sleep(seconds)
            if len(self.sleeps) == 4:
                feed.close()

    feed._clock = ClosesWhileItWaits(T0)
    assert feed.run(lambda _c: None, max_chunks=None) == 0
    assert feed.reconnects == 4

    class IsClosedWhileItConnects(FakeClient):
        def run(self) -> None:
            feed.close()
            super().run()

    feed._factory = lambda s: IsClosedWhileItConnects(s, [_record(KKN, 0)], failures=[0])
    assert feed.run(lambda _c: None, max_chunks=None) == 0, "no record after close()"


def test_every_address_of_a_server_is_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    """EarthScope's server has two addresses, and ObsPy tried only the first."""
    monkeypatch.setattr(seedlink, "addresses_of", lambda *_: ["192.0.2.1", "192.0.2.2"])

    class OneIsDead(_SocketToNowhere):
        connects: list[tuple[str, int]] = []
        time_limits: list[float | None] = []
        dead = {"192.0.2.1"}

        def connect(self, address: tuple[str, int]) -> None:
            super().connect(address)
            if address[0] in self.dead:
                raise TimeoutError("timed out")

    fake = SimpleNamespace(**{**vars(socket), "socket": OneIsDead})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    client = obspy_client_factory("example.invalid:18000")
    connection = client.conn  # type: ignore[attr-defined]
    assert [host for host, _ in OneIsDead.connects] == ["192.0.2.1", "192.0.2.2"]
    assert connection.sladdr == "example.invalid:18000" and connection.timeout is None
    client.close()

    OneIsDead.dead = {"192.0.2.1", "192.0.2.2"}
    with pytest.raises(Exception, match="timed out"):
        obspy_client_factory("example.invalid:18000")


def test_a_try_that_fails_leaves_no_socket_open(monkeypatch: pytest.MonkeyPatch) -> None:
    """On 2026-12-31 every try at a dead server left one: some 2,000 in a week."""
    left: list[weakref.ref[Any]] = []

    class Dead(_SocketToNowhere):
        def __init__(self, *args: object) -> None:
            super().__init__(*args)
            left.append(weakref.ref(self))

        def connect(self, address: tuple[str, int]) -> None:
            raise TimeoutError("timed out")

    fake = SimpleNamespace(**{**vars(socket), "socket": Dead})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    gc.disable()
    try:
        with pytest.raises(Exception, match="timed out") as caught:
            obspy_client_factory("example.invalid:18000")
        assert caught.value is not None and len(left) == 1
        assert left[0]() is None, "it waits for the garbage collector"
    finally:
        gc.enable()
