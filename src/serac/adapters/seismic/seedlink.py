"""SeedLink live feed (`WaveformFeed`) over ObsPy's `EasySeedLinkClient`.

Each SeedLink packet arrives as one ObsPy trace (one 512-byte MiniSEED record); it is
re-encoded through `obspy_codec.trace_to_chunk` so a live record and a replay chunk look the
same downstream. Sequence numbers count per SNCL from zero for the lifetime of the feed.

The server hostname comes from settings (`SERAC_SEEDLINK_SERVER`, default
`geofon.gfz.de:18000`). **That endpoint is configuration, not a verified fact.** On 2026-12-31
this client received four records of one station from it, and that is all that was ever tried
(RELEASE_STATUS.md Known gaps 58). `describe()` is the dry run and checks nothing.

Two things reconnect. ObsPy itself comes back 30 s after it lost a stream, and asks for what it
missed. If that fails, the loop in `run` opens a new client, which starts at the newest record.
It gives up after `max_reconnects` failures in a row; a record that arrives starts the count
again. An error in the code that takes the records is not a lost connection and is raised.
"""

from __future__ import annotations

import contextlib
import logging
import socket
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from obspy import Trace
from obspy.clients.seedlink.client.seedlinkconnection import SeedLinkConnection
from obspy.clients.seedlink.easyseedlink import EasySeedLinkClient
from obspy.clients.seedlink.seedlinkexception import SeedLinkException

from serac.adapters.seismic.obspy_codec import sncl_of, trace_to_chunk
from serac.domain.seismic import SeismicTrace, Sncl, TraceProvenance, TraceSource
from serac.errors import SeracError
from serac.ports.clock import Clock, WallClock
from serac.ports.seismic import WaveformFeed
from serac.settings import get_settings

logger = logging.getLogger(__name__)

ADAPTER_NAME = "SeedLinkFeed"
ADAPTER_VERSION = "0.1.0"
CONNECT_TIMEOUT_S = 10.0
UNVERIFIED_NOTE = (
    "SeedLink server hostname is configuration (SERAC_SEEDLINK_SERVER); no run of serac has "
    "shown that it delivers steadily or on time. Try it with `make smoke-online`."
)


class SeedLinkFeedError(SeracError):
    """The feed could not subscribe or stream."""


class SeedLinkClientLike(Protocol):
    """What the feed needs from a client: ObsPy's `EasySeedLinkClient` or a test fake."""

    on_data: Callable[[Trace], None]

    def select_stream(self, net: str, station: str, selector: str | None = None) -> None: ...

    def run(self) -> None: ...

    def terminate(self) -> None: ...

    def close(self) -> None: ...


def addresses_of(host: str, port: int) -> list[str]:
    """Every IPv4 address of a host (ObsPy speaks no IPv6), or the name if it is not found."""
    try:
        found = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return [host]
    return list(dict.fromkeys(str(entry[4][0]) for entry in found))


class _Connection(SeedLinkConnection):  # type: ignore[misc]
    """`SeedLinkConnection` that can connect without a time limit on the stream.

    ObsPy 1.5 uses one `timeout` for two things. Left at None, `connect()` compares a number with
    None and always fails, on every server. Set for good, `collect()` ends the stream when no
    packet comes for that long. So it is set only while connecting, also when ObsPy reconnects.

    ObsPy also tries only the first address of a name. A server behind two of them, one of which
    does not answer, is then lost half of the time. Here each is tried in turn.
    """

    timeout: float | None
    sladdr: str

    def connect(self) -> None:
        name = self.sladdr
        host, _, port = name.rpartition(":")
        failure: Exception | None = None
        self.timeout = CONNECT_TIMEOUT_S
        try:
            for address in addresses_of(host, int(port)):
                self.sladdr = f"{address}:{port}"
                try:
                    super().connect()
                except (SeedLinkException, OSError) as exc:
                    logger.warning("%s at %s did not answer: %s", name, address, exc)
                    failure = exc
                else:
                    logger.info("%s answered at %s", name, address)
                    return
        finally:
            self.timeout = None
            self.sladdr = name
        raise failure or SeedLinkException(f"{name} has no address")

    def receive_data(self, maxbytes: int, code: Any) -> bytes:
        """No bytes mean that the server hung up. ObsPy waits for more, up to two minutes."""
        data: bytes = super().receive_data(maxbytes, code)
        if not data:
            raise ConnectionResetError("the server closed the connection")
        return data


class _ObsPyClient(EasySeedLinkClient):  # type: ignore[misc]
    """`EasySeedLinkClient` whose `on_data` is an instance attribute the feed replaces."""

    def __init__(self, server: str) -> None:
        super().__init__(server, autoconnect=False)
        self.conn = _Connection()
        self.conn.set_sl_address(f"{self.server_hostname}:{self.server_port}")
        self.connect()
        self.on_data: Callable[[Trace], None] = lambda _trace: None

    def terminate(self) -> None:
        self.conn.terminate()


def obspy_client_factory(server: str) -> SeedLinkClientLike:
    """Default factory: connects immediately (network)."""
    return _ObsPyClient(server)


class _StopStreamingError(Exception):
    """Raised inside `on_data` to leave `client.run()` once `max_chunks` is reached."""


class _RecordError(Exception):
    """Wraps what went wrong with a record, so that it is not taken for a lost connection."""


@dataclass
class FeedDescription:
    """Dry-run description of what `run` would do."""

    server: str
    streams: list[str]
    verified_live: bool = False
    notes: list[str] = field(default_factory=lambda: [UNVERIFIED_NOTE])

    def as_dict(self) -> dict[str, Any]:
        return {
            "adapter": ADAPTER_NAME,
            "server": self.server,
            "streams": list(self.streams),
            "verified_live": self.verified_live,
            "notes": list(self.notes),
        }


class SeedLinkFeed(WaveformFeed):
    """Live chunks from a SeedLink server, delivered to a callback."""

    def __init__(
        self,
        server: str | None = None,
        *,
        client_factory: Callable[[str], SeedLinkClientLike] = obspy_client_factory,
        clock: Clock | None = None,
        max_reconnects: int = 3,
        reconnect_delay_s: float = 5.0,
    ) -> None:
        self.server = server or get_settings().serac_seedlink_server
        self._factory = client_factory
        self._clock = clock or WallClock()
        self.max_reconnects = max_reconnects
        self.reconnect_delay_s = reconnect_delay_s
        self._sncls: list[Sncl] = []
        self._client: SeedLinkClientLike | None = None
        self._sequence: dict[str, int] = {}
        self._delivered = 0
        self.reconnects = 0
        self.unasked: Counter[str] = Counter()
        """Records left out because their stream was not subscribed, for each stream."""

    def subscribe(self, sncls: Sequence[Sncl]) -> None:
        if not sncls:
            raise SeedLinkFeedError("subscribe needs at least one SNCL")
        self._sncls = list(sncls)

    def describe(self) -> FeedDescription:
        """What `run` would subscribe to; touches no network."""
        return FeedDescription(server=self.server, streams=[s.key for s in self._sncls])

    def _provenance(self) -> TraceProvenance:
        return TraceProvenance(
            source=TraceSource.seedlink,
            server=self.server,
            retrieved_at=datetime.now(tz=UTC),
            notes=UNVERIFIED_NOTE,
        )

    def _chunk(self, trace: Trace) -> SeismicTrace:
        stats = trace.stats
        key = f"{stats.network}.{stats.station}.{stats.location}.{stats.channel}"
        sequence = self._sequence.get(key, 0)
        self._sequence[key] = sequence + 1
        return trace_to_chunk(trace, provenance=self._provenance(), sequence=sequence)

    def _open(self) -> SeedLinkClientLike:
        client = self._factory(self.server)
        for sncl in self._sncls:
            # Without a location code the server sends the channel of every sensor. An empty
            # code cannot be asked for in a way all servers know, so `run` leaves out the rest.
            client.select_stream(sncl.network, sncl.station, sncl.location + sncl.channel)
        self._client = client
        return client

    def run(self, on_chunk: Callable[[SeismicTrace], None], *, max_chunks: int | None) -> int:
        if not self._sncls:
            raise SeedLinkFeedError("call subscribe() before run()")
        if max_chunks is not None and max_chunks < 1:
            raise SeedLinkFeedError("max_chunks must be positive or None")
        start_count = self._delivered
        wanted = {sncl.key for sncl in self._sncls}
        attempts = 0

        def handle(trace: Trace) -> None:
            nonlocal attempts
            attempts = 0
            key = sncl_of(trace).key
            if key not in wanted:
                if key not in self.unasked:
                    logger.warning("%s sends %s, which was not asked for", self.server, key)
                self.unasked[key] += 1
                return
            try:
                on_chunk(self._chunk(trace))
            except Exception as exc:
                raise _RecordError from exc
            self._delivered += 1
            if max_chunks is not None and self._delivered - start_count >= max_chunks:
                raise _StopStreamingError

        while True:
            try:
                client = self._open()
                client.on_data = handle
                client.run()
                return self._delivered - start_count  # server ended the stream
            except _StopStreamingError:
                self.close()
                return self._delivered - start_count
            except _RecordError as failed:
                self.close()
                raise failed.__cause__ or failed from None
            except Exception as exc:
                self.close()
                attempts += 1
                if attempts > self.max_reconnects:
                    raise SeedLinkFeedError(
                        f"SeedLink {self.server}: gave up after {attempts - 1} reconnects: {exc}"
                    ) from exc
                self.reconnects += 1
                logger.warning("SeedLink %s: failure %d in a row: %s", self.server, attempts, exc)
                self._clock.sleep(self.reconnect_delay_s)

    def close(self) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        # closing a half-open connection must not mask the real error
        with contextlib.suppress(Exception):
            client.close()
