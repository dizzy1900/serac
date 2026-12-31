"""SeedLink feed driven by a fake client whose `run` replays fixture traces (offline)."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest
from obspy import Trace, read
from obspy.clients.seedlink.client import seedlinkconnection
from obspy.clients.seedlink.easyseedlink import EasySeedLinkClient

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.obspy_codec import encode_mseed
from serac.adapters.seismic.seedlink import (
    CONNECT_TIMEOUT_S,
    UNVERIFIED_NOTE,
    SeedLinkClientLike,
    SeedLinkFeed,
    SeedLinkFeedError,
    obspy_client_factory,
)
from serac.domain.seismic import SeismicTrace, Sncl, TraceEncoding, TraceSource
from serac.ports.clock import VirtualClock

KKN = Sncl(network="NK", station="KKN", location="", channel="BHZ")
EVN = Sncl(network="IO", station="EVN", location="", channel="BHZ")


def _records(fixtures_dir: Path) -> list[Trace]:
    """Fixture traces cut into 512-sample pieces, standing in for SeedLink packets."""
    out: list[Trace] = []
    for name in ("NK.KKN..BHZ.mseed", "IO.EVN..BHZ.mseed"):
        trace = read(str(fixtures_dir / "seismic" / "langtang-2026" / name))[0]
        for i in range(3):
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


def test_run_delivers_chunks_with_per_sncl_sequence(fixtures_dir: Path) -> None:
    traces = _records(fixtures_dir)
    feed = SeedLinkFeed("example.invalid:18000", client_factory=_factory(traces))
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
    )
    feed.subscribe([KKN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=1) == 1
    assert feed.reconnects == 2
    assert clock.sleeps == [5.0, 5.0]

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


def test_the_real_client_connects_and_reconnects(monkeypatch: pytest.MonkeyPatch) -> None:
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

    # ObsPy calls connect() again by itself when a stream is lost.
    connection.disconnect()
    connection.connect()
    assert len(_SocketToNowhere.connects) == 2 and connection.timeout is None
    client.close()


def test_a_station_with_two_sensors_sends_only_the_one_asked_for(fixtures_dir: Path) -> None:
    """Gap 193: `II.AAK` sent `00` and `10` when serac asked for `00`."""
    other = [trace.copy() for trace in _records(fixtures_dir)[:3]]
    for trace in other:
        trace.stats.location = "10"
    traces = other + _records(fixtures_dir)
    feed = SeedLinkFeed("x:1", client_factory=_factory(traces))
    feed.subscribe([KKN, EVN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=None) == 6
    assert {c.sncl for c in got} == {KKN, EVN}
    assert feed.unasked == {"NK.KKN.10.BHZ": 3}

    feed = SeedLinkFeed("x:1", client_factory=_factory(traces))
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
    records = _records(fixtures_dir)[:1]

    class BreaksAfterEachRecord(FakeClient):
        def run(self) -> None:
            super().run()
            if len(FakeClient.instances) < 9:
                raise OSError("connection reset")

    feed = SeedLinkFeed(
        "x:1",
        client_factory=lambda server: BreaksAfterEachRecord(server, records, failures=[0]),
        clock=VirtualClock(),
        max_reconnects=3,
    )
    feed.subscribe([KKN])
    got: list[SeismicTrace] = []
    assert feed.run(got.append, max_chunks=None) == 9
    assert feed.reconnects == 8


class _MadeUpServer:
    """Speaks enough SeedLink over a local pair: sends one record, then hangs up."""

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
                elif word != b"END\r":
                    peer.sendall(b"OK\r\n")
            peer.sendall(f"SL{turn + 1:06X}".encode() + self.records[turn])

    def setsockopt(self, *_: object) -> None:
        pass

    def connect(self, _address: tuple[str, int]) -> None:
        pass

    def __getattr__(self, name: str) -> object:
        return getattr(self._end, name)


def test_a_server_that_hangs_up_is_asked_again_for_what_was_missed(
    fixtures_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the mend ObsPy polls the dead connection for two minutes before it notices."""
    traces = _records(fixtures_dir)[3:5]
    monkeypatch.setattr(_MadeUpServer, "heard", [])
    monkeypatch.setattr(_MadeUpServer, "records", [encode_mseed(t)[0][:512] for t in traces])
    fake = SimpleNamespace(**{**vars(socket), "socket": _MadeUpServer})
    monkeypatch.setattr(seedlinkconnection, "socket", fake)
    monkeypatch.setattr(EasySeedLinkClient, "has_capability", lambda *_: True)

    def factory(server: str) -> SeedLinkClientLike:
        client = obspy_client_factory(server)
        client.conn.netdly = 0.01  # type: ignore[attr-defined]
        return client

    feed = SeedLinkFeed("example.invalid:18000", client_factory=factory)
    feed.subscribe([EVN])
    got: list[SeismicTrace] = []
    began = time.monotonic()
    assert feed.run(got.append, max_chunks=2) == 2
    assert time.monotonic() - began < 30
    assert got[0].start_time_utc < got[1].start_time_utc
    assert feed.reconnects == 0, "ObsPy came back by itself"
    first, second = _MadeUpServer.heard[:2]
    assert first == ["HELLO", "STATION  EVN IO", "SELECT BHZ", "DATA", "END"]
    assert second[3] == "DATA 0x2", "it goes on after the last record it had"


def test_every_address_of_a_server_is_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    """On 2026-12-31 one of the two addresses of EarthScope's server did not answer."""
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
