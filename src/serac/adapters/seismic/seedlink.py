"""SeedLink live feed (`WaveformFeed`) over ObsPy's `EasySeedLinkClient`.

Each SeedLink packet arrives as one ObsPy trace (one 512-byte MiniSEED record); it is
re-encoded through `obspy_codec.trace_to_chunk` so a live record and a replay chunk look the
same downstream. Sequence numbers count per SNCL from zero for the lifetime of the feed.

The servers come from settings (`SERAC_SEEDLINK_SERVER`, `host:port`, more than one with commas, in
order). **They are configuration, not verified facts.** On 2026-12-31 one of them served this client
for 35 minutes and then did not answer for the rest of a four-hour run (docs/LIVE_RECEPTION.md;
RELEASE_STATUS.md Known gaps 193 to 195). `describe()` is the dry run and checks nothing.

**After a lost connection.** Only the loop in `SeedLinkFeed.run` reconnects; ObsPy's own way back is
closed, because it hides refusals, never waits longer and knows one server. The loop goes on until
it is stopped, unless `max_reconnects` is given. The pause doubles from `FIRST_PAUSE_S` to
`LONGEST_PAUSE_S`, less up to a fifth by chance, and starts again
once new records arrive on a connection that has lasted `STEADY_S`. One that breaks sooner counts as
a failure in a row, records or not.

**Which server.** After `TRIES_PER_SERVER` failures in a row the feed turns to the next one, and
after the last to the first. A failure is: no connection, a connection that breaks, or no byte from
the server for `SILENT_AFTER_S`, or nothing new for `NOTHING_NEW_S` though it sends, or garbage. One
quiet station among others is none.

**The way back.** While a later server is in use, the feed looks at one before it from time to time,
on a second connection beside the first (`better_server.py`). Only if that one sends the same
streams as fresh for `PROVEN_S` does the feed go over to it, and asks it for what is missing. If
some have been silent for `STREAM_QUIET_AFTER_S`, it looks at the later servers in the same way.

**What was missed** is asked for by time, for each station from its last record on. Sequence numbers
are used only when a server refuses that, and only with the server that gave them: ringserver, which
EarthScope runs, starts at the newest record when a number is no longer valid, and its numbers begin
again after 16.7 million records of all stations. So a server sends some records again. A record
with the same stream, time and samples is handed over once; servers that cut records differently
would give some samples twice. What no server has any more is counted in `gaps`.

**After a restart of the program** the same holds if the feed was given a `FeedMemory`, a file that
notes every record handed over (`feed_memory.py`). Without one a new process starts at the newest
record, and nothing counts what it missed.

**What the consumer loses later.** If the code that takes the records returns a number for each and
`lost` is given, the feed asks at each start, after each break and every `LOST_CHECK_S` whether
these are still there. Those that are not are no longer known as handed over, and the server is
asked for them again; what it has no more is counted in `gaps`.

An error in the code that takes the records is not a lost connection and is raised. A record that
cannot be read is left out, said and counted: raised, it would end the program at every new start,
because the server would send it again. The numbers and what they rest on are in `feed_numbers.py`.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import random
import socket
import sqlite3
import threading
import time
import traceback
from collections import Counter, deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from urllib.parse import urlsplit

from lxml.etree import XMLSyntaxError
from obspy import Trace, UTCDateTime
from obspy.clients.seedlink.client.seedlinkconnection import SeedLinkConnection
from obspy.clients.seedlink.client.slstate import SLState
from obspy.clients.seedlink.easyseedlink import (
    EasySeedLinkClient,
    EasySeedLinkClientException,
)
from obspy.clients.seedlink.seedlinkexception import SeedLinkException

from serac.adapters.seismic.better_server import Look, Waited
from serac.adapters.seismic.feed_memory import (
    FeedFileBlockedError,
    FeedMemory,
    Receipt,
    StreamMemory,
)
from serac.adapters.seismic.feed_numbers import (
    AHEAD_S,
    ANSWER_S,
    ASKING_S,
    BAD_PACKETS,
    BEAT_S,
    CONNECT_TIMEOUT_S,
    FIRST_LOOK_S,
    FIRST_PAUSE_S,
    LONGEST_LOOK_S,
    LONGEST_PAUSE_S,
    LOOK_BACK_S,
    LOST_CALM_S,
    LOST_CHECK_RECORDS,
    LOST_CHECK_S,
    MARGIN_S,
    NOTHING_NEW_S,
    OLD_AFTER_S,
    REMEMBERED,
    SAY_AGAIN_S,
    SETTLED_S,
    SILENT_AFTER_S,
    SPARSE_S,
    STEADY_S,
    STREAM_QUIET_AFTER_S,
    TOO_OLD_S,
    TRIES_PER_SERVER,
)
from serac.adapters.seismic.obspy_codec import sncl_of, trace_to_chunk
from serac.domain.seismic import SeismicTrace, Sncl, TraceProvenance, TraceSource
from serac.errors import SeracError
from serac.ports.clock import Clock, WallClock
from serac.ports.seismic import WaveformFeed
from serac.settings import get_settings

logger = logging.getLogger(__name__)

ADAPTER_NAME = "SeedLinkFeed"
ADAPTER_VERSION = "0.4.0"
LOST_CONNECTION = (OSError, SeedLinkException, EasySeedLinkClientException, XMLSyntaxError)
Station = tuple[str, str]
UNVERIFIED_NOTE = (
    "SeedLink server hostname is configuration (SERAC_SEEDLINK_SERVER); no run of serac has "
    "shown that it delivers steadily or on time. Try it with `make smoke-online`."
)


class SeedLinkFeedError(SeracError):
    """The feed could not subscribe or stream."""


class SeedLinkClientLike(Protocol):
    """What the feed needs from a client: ObsPy's `EasySeedLinkClient` or a test fake."""

    on_data: Callable[[Trace], None]
    on_bytes: Callable[[], None]
    """Called whenever the server sent anything, also what is no record."""

    def select_stream(self, net: str, station: str, selector: str | None = None) -> None: ...

    def go_on(self, since: Mapping[Station, datetime], after: Mapping[Station, int]) -> None:
        """Ask each station for its records since a time, or if refused after a number."""

    def numbers(self) -> dict[Station, int]:
        """The sequence number of the last record of each station."""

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
    """`SeedLinkConnection` that connects once, without a time limit on the stream.

    ObsPy 1.5 uses one `timeout` for two things. Left at None, `connect()` compares a number with
    None and always fails, on every server. Set for good, `collect()` ends the stream when no
    packet comes for that long. So it is set only while connecting.

    ObsPy also tries only the first address of a name. Here each is tried in turn.

    Whatever goes wrong later, ObsPy calls `connect()` again, for ever and at a fixed pace, also
    when the server refuses every station. Here the second call raises, so that the feed decides.
    """

    timeout: float | None
    sladdr: str

    def __init__(self) -> None:
        super().__init__()
        self.netto = SILENT_AFTER_S
        self.netdly = 0.25  # what ObsPy waits before the call that raises
        self.since: dict[Station, datetime] = {}
        self.accepted: set[Station] = set()
        self.on_bytes: Callable[[], None] = lambda: None
        self._bad_packets = 0
        self._was_connected = False
        self._asking_since = 0.0

    def connect(self) -> None:
        if self._was_connected:
            raise SeedLinkException(
                f"{self.sladdr}: the connection broke, was refused, or was silent for "
                f"{SILENT_AFTER_S:g} s"
            )
        name = self.sladdr
        host, _, port = name.rpartition(":")
        failure: Exception | None = None
        self.timeout, self.netto = CONNECT_TIMEOUT_S, ANSWER_S
        try:
            for address in addresses_of(host, int(port)):
                self.sladdr = f"{address}:{port}"
                try:
                    super().connect()
                except (SeedLinkException, OSError) as exc:
                    if isinstance(exc.__context__, TypeError):
                        raise exc.__context__ from None  # a fault in the code, as gap 58 was
                    logger.warning("%s at %s did not answer: %s", name, address, exc)
                    # ObsPy leaves the socket open, and the error keeps hold of it. A server that
                    # is dead for days would use up the files that a program may have open.
                    for error in (exc, exc.__context__):
                        traceback.clear_frames(error.__traceback__ if error else None)
                    failure = exc
                else:
                    logger.info("%s answered at %s", name, address)
                    self._was_connected = True
                    return
        finally:
            self.timeout, self.netto = None, SILENT_AFTER_S
            self.sladdr = name
        raise failure or SeedLinkException(f"{name} has no address")

    def negotiate_station(self, curstream: Any) -> None:
        """Go on by time. A server that refuses is asked by number, or for what comes next."""
        station = (curstream.net, curstream.station)
        if time.monotonic() - self._asking_since > ASKING_S:
            self.disconnect()  # else ObsPy would go on without this station
            raise TimeoutError(f"{self.sladdr} took longer than {ASKING_S:g} s to answer for all")
        since = self.since.get(station)
        number, self.begin_time = curstream.seqnum, None
        try:
            if since is not None:
                self.begin_time, curstream.seqnum = UTCDateTime(since), -1
                try:
                    super().negotiate_station(curstream)
                    self.accepted.add(station)
                    return
                except SeedLinkException as exc:
                    name = f"{curstream.net}.{curstream.station}"
                    logger.warning("%s: %s not sent since a time: %s", self.sladdr, name, exc)
                    self.begin_time, curstream.seqnum = None, number
            super().negotiate_station(curstream)
            self.accepted.add(station)
        except OSError:
            # ObsPy would leave out this station and go on listening without it.
            self.disconnect()
            raise

    def config_link(self) -> None:
        self._asking_since = time.monotonic()
        super().config_link()
        if self.socket is not None:
            self.socket.settimeout(SILENT_AFTER_S)
        for stream in self.streams:
            if (stream.net, stream.station) not in self.accepted:
                logger.warning(
                    "%s refuses %s.%s: NOTHING WILL COME from it on this connection",
                    self.sladdr,
                    stream.net,
                    stream.station,
                )

    def receive_data(self, maxbytes: int, code: Any) -> bytes:
        """No bytes mean that the server hung up. ObsPy waits for more, up to two minutes.

        Once records flow, a broken connection is raised from here. ObsPy would wait a quarter of a
        second by the computer's clock, and if that is set back just then, until it has caught up.
        """
        try:
            data: bytes = super().receive_data(maxbytes, code)
            if not data:
                raise ConnectionResetError("the server closed the connection")
        except OSError as exc:
            if self.state.state != SLState.SL_DATA:
                raise
            self.disconnect()
            silent = isinstance(exc, TimeoutError)
            why = f"silent for {SILENT_AFTER_S:g} s" if silent else str(exc)
            raise SeedLinkException(f"{self.sladdr}: {why}") from None
        if self.state.state == SLState.SL_DATA:
            self.on_bytes()
        return data

    def update_stream(self, slpacket: Any) -> None:
        """ObsPy skips a packet that is no record, and the next one, for ever."""
        try:
            super().update_stream(slpacket)
        except SeedLinkException:
            self._bad_packets += 1
            if self._bad_packets >= BAD_PACKETS:
                raise ConnectionError(
                    f"{self.sladdr}: {BAD_PACKETS} packets in a row were no records"
                ) from None
            raise
        self._bad_packets = 0


class _ObsPyClient(EasySeedLinkClient):  # type: ignore[misc]
    """`EasySeedLinkClient` whose `on_data` is an instance attribute the feed replaces."""

    def __init__(self, server: str) -> None:
        super().__init__(server, autoconnect=False)
        self.conn = _Connection()
        self.conn.set_sl_address(f"{self.server_hostname}:{self.server_port}")
        self.connect()
        self.on_data: Callable[[Trace], None] = lambda _trace: None

    @property
    def on_bytes(self) -> Callable[[], None]:
        return self.conn.on_bytes

    @on_bytes.setter
    def on_bytes(self, call: Callable[[], None]) -> None:
        self.conn.on_bytes = call

    def go_on(self, since: Mapping[Station, datetime], after: Mapping[Station, int]) -> None:
        self.conn.since = dict(since)
        for stream in self.conn.streams:
            # ObsPy asks for the number plus one, and the highest is FFFFFF.
            stream.seqnum = min(after.get((stream.net, stream.station), -1), 0xFFFFFE)

    def numbers(self) -> dict[Station, int]:
        return {(s.net, s.station): s.seqnum for s in self.conn.streams if s.seqnum != -1}

    def terminate(self) -> None:
        self.conn.terminate()

    def close(self) -> None:
        """Wakes another thread that waits for this server; closing alone does not on Linux."""
        with contextlib.suppress(Exception):
            self.conn.socket.shutdown(socket.SHUT_RDWR)
        super().close()


def obspy_client_factory(server: str) -> SeedLinkClientLike:
    """Default factory: connects immediately (network)."""
    return _ObsPyClient(server)


class _StopStreamingError(Exception):
    """Raised inside `on_data` to leave `client.run()` once `max_chunks` is reached."""


class _NothingNewError(SeedLinkException):  # type: ignore[misc]
    """This server sends, but nothing that helps. Trying it again would not mend that."""


class _BetterServerError(Exception):
    """Raised between two records: a server before this one has proved itself."""


class _LostLaterError(Exception):
    """Raised between two records: the consumer has lost some that it had taken."""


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


@dataclass(frozen=True)
class FeedStatus:
    """What the one who runs the feed can ask at any time, also from another thread."""

    server: str
    connected: bool
    """A connection is open. That alone does not mean that records come."""
    no_record_since: datetime | None
    """When the last new record arrived; the start of the run if none has; None before it."""
    last_record: dict[str, datetime | None]
    """The same for each stream asked for; None if it never sent one."""
    failures_in_a_row: int
    reconnects: int
    """New tries after a failure, also those that failed."""
    switches: int
    gaps: dict[str, int]
    missing_s: dict[str, float]
    repeated: int
    last_error: str | None
    unusable: int = 0
    """Records left out because they could not be read."""
    lost_later: int = 0
    """Records that the consumer took and then lost, in this run. Each was asked for
    again or is counted as a gap."""
    newest_sample: dict[str, datetime | None] = field(default_factory=dict)
    """For each stream the end of its newest record that was handed over."""

    def line(self, now: datetime) -> str:
        """One line for an operator."""

        def ago(when: datetime | None) -> str:
            return "never" if when is None else f"{(now - when).total_seconds():.0f} s ago"

        quiet = sorted(
            self.last_record.items(), key=lambda i: i[1] or datetime.min.replace(tzinfo=UTC)
        )
        return (
            f"{'connected to' if self.connected else 'NOT CONNECTED, last tried'} {self.server}; "
            f"no new record since {self.no_record_since:%Y-%m-%dT%H:%M:%SZ} "
            f"({ago(self.no_record_since)}); "
            if self.no_record_since is not None
            else f"not started; {self.server}; "
        ) + (
            f"{self.failures_in_a_row} failures in a row, {self.reconnects} new tries, "
            f"{self.switches} changes of server, {sum(self.gaps.values())} gaps "
            f"({sum(self.missing_s.values()):.0f} s), {self.repeated} repeated records left out, "
            f"{self.unusable} unreadable, {self.lost_later} lost by the bus later; "
            f"last record of each stream: {', '.join(f'{k} {ago(v)}' for k, v in quiet)}"
        )


def server_list(servers: str) -> list[str]:
    """`host:port`, or several with commas, in the order in which they are tried."""
    found = list(dict.fromkeys(name.strip() for name in servers.split(",") if name.strip()))
    if not found:
        raise SeedLinkFeedError("no SeedLink server is named")
    for name in found:  # now, and not at the first switch, perhaps weeks later
        try:
            parts = urlsplit(name if "://" in name else f"//{name}")
            usable = bool(parts.hostname) and parts.port != 0
        except ValueError:
            usable = False
        if not usable:
            raise SeedLinkFeedError(f"not a SeedLink server: {name!r}; expected host:port")
    return found


def _in_a_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="feed-look", daemon=True).start()


class SeedLinkFeed(WaveformFeed):
    """Live chunks from SeedLink servers, one at a time, delivered to a callback."""

    def __init__(
        self,
        server: str | None = None,
        *,
        client_factory: Callable[[str], SeedLinkClientLike] = obspy_client_factory,
        clock: Clock | None = None,
        max_reconnects: int | None = None,
        reconnect_delay_s: float = FIRST_PAUSE_S,
        longest_delay_s: float = LONGEST_PAUSE_S,
        chance: Callable[[], float] = random.random,
        memory: FeedMemory | None = None,
        beside: Callable[[Callable[[], None]], None] = _in_a_thread,
        lost: Callable[[Sequence[str]], list[str]] | None = None,
    ) -> None:
        """`max_reconnects=None` never gives up. With a number, that many failures in a row are
        forgiven, over all servers together, and a server that ends the stream ends the run. With
        fewer than `TRIES_PER_SERVER` the second server is never asked. Whoever opened `memory`
        closes it. `lost` says which of some numbers, which the consumer gave, it has no more."""
        self.servers = server_list(server or get_settings().serac_seedlink_server)
        self.server = self.servers[0]
        """The one in use."""
        self._factory = client_factory
        self._clock = clock or WallClock()
        self.max_reconnects = max_reconnects
        self.reconnect_delay_s = reconnect_delay_s
        self.longest_delay_s = longest_delay_s
        self._chance = chance
        self._sncls: list[Sncl] = []
        self._client: SeedLinkClientLike | None = None
        self._closing = threading.Event()
        self._sequence: dict[str, int] = {}
        self._delivered = 0
        self._failures = 0
        self._last_error: str | None = None
        self.reconnects = 0
        self.switches = 0
        self.unasked: Counter[str] = Counter()
        """Records left out because their stream was not subscribed, for each stream."""
        self.repeated: Counter[str] = Counter()
        """Records left out because they had been handed over before, for each stream."""
        self.unusable: Counter[str] = Counter()
        """Records left out because they could not be read, for each stream."""
        self.gaps: Counter[str] = Counter()
        """How often a record began later than the one before ended, with or without a break. A
        record that comes late may fill it, and a clock of this computer that was set back for a
        while makes one up, so this is an upper limit."""
        self.missing_s: dict[str, float] = {}

        self._started: datetime | None = None
        self._streaming_since: datetime | None = None
        self._arrived: dict[str, datetime] = {}
        self._due: dict[str, datetime] = {}  # when the next sample of a stream is due
        self._first: dict[str, datetime] = {}  # start of the first record of a stream
        self._opened: datetime | None = None  # when the connection in use began to stream
        self._came_back = False  # a connection has ended before the one in use
        self._listened_s = 0.0  # over connections that broke before the server had settled
        self._silent = False
        self._reached: dict[str, datetime] = {}  # newest sample from each settled server
        self._handed_over: dict[str, dict[bytes, datetime]] = {}
        self._forgotten: datetime | None = None  # no record that ended later was forgotten
        self._numbers: dict[Station, int] = {}  # of the server in use
        self._lost = lost
        self._receipts: dict[tuple[str, bytes], Receipt] = {}  # in the order of handing over
        self._unasked = LOST_CHECK_RECORDS  # so many of the last ones were never asked for
        self._since_asked = Waited(self._clock)
        self._losses = 0  # in a row
        self._since_lost = Waited(self._clock)
        self.lost_later = 0
        self._handing_since: datetime | None = None  # when the consumer got what it still has
        self._turned: datetime | None = None  # when the loop last did anything
        self._without_news = Waited(self._clock)  # since fresh signal last went further
        self._patience_s = NOTHING_NEW_S
        self._warned: dict[str, Waited] = {}  # of records from the future, for each stream
        self._missing: deque[tuple[datetime, dict[str, float]]] = deque()  # of the last hour
        self._beside = beside
        self._look: Look | None = None  # at a server before the one in use
        self._looks = 0
        self._look_after_s = FIRST_LOOK_S
        self._without_look = Waited(self._clock)
        self._memory = memory
        self._recall()

    def _recall(self) -> None:
        """Go on where an earlier run of the program stopped, as after a break."""
        old = self._memory.recalled if self._memory else None
        if old is None:
            return
        for key, stream in old.streams.items():
            self._arrived[key] = stream.arrived
            self._sequence[key] = stream.records
            self._handed_over[key] = dict(stream.marks)
            if stream.due is not None:
                self._due[key] = stream.due
            if stream.first is not None:
                self._first[key] = stream.first
            if stream.gaps:
                self.gaps[key] = stream.gaps
                self.missing_s[key] = stream.missing_s
        self._receipts = dict(old.receipts)
        self._streaming_since = old.streaming_since
        if old.server in self.servers:
            self.server = old.server  # else each restart would try a dead first server again
            if old.hung:  # perhaps because of that server
                place = self.servers.index(old.server) + 1
                self.server = self.servers[place % len(self.servers)]
        self._reached = dict(old.reached)
        self._forgotten = old.forgotten
        self._numbers = dict(old.numbers.get(self.server, {}))
        self._came_back = old.hole is None
        if old.hole is not None:
            logger.error(
                "NOBODY WAS LISTENING from %s to %s, and nobody will ask for it: %s",
                old.hole.since or "an unknown time",
                old.hole.until,
                old.hole.why,
            )
            return
        logger.warning(
            "the feed goes on after a restart; NOBODY WAS LISTENING since about %s", old.last_beat
        )

    def subscribe(self, sncls: Sequence[Sncl]) -> None:
        if not sncls:
            raise SeedLinkFeedError("subscribe needs at least one SNCL")
        self._sncls = list(sncls)

    def describe(self) -> FeedDescription:
        """What `run` would subscribe to; touches no network."""
        return FeedDescription(server=",".join(self.servers), streams=[s.key for s in self._sncls])

    def status(self) -> FeedStatus:
        """Since when no record has come, from which server, and what happened so far."""
        arrived = dict(self._arrived)
        return FeedStatus(
            server=self.server,
            connected=self._client is not None,
            no_record_since=max(arrived.values(), default=self._started),
            last_record={sncl.key: arrived.get(sncl.key) for sncl in self._sncls},
            failures_in_a_row=self._failures,
            reconnects=self.reconnects,
            switches=self.switches,
            gaps=dict(self.gaps),
            missing_s=dict(self.missing_s),
            repeated=sum(dict(self.repeated).values()),
            last_error=self._last_error,
            unusable=sum(dict(self.unusable).values()),
            lost_later=self.lost_later,
            newest_sample={sncl.key: self._due.get(sncl.key) for sncl in self._sncls},
        )

    def _provenance(self) -> TraceProvenance:
        return TraceProvenance(
            source=TraceSource.seedlink,
            server=self.server,
            retrieved_at=datetime.now(tz=UTC),
            notes=UNVERIFIED_NOTE,
        )

    def _chunk(self, trace: Trace) -> SeismicTrace:
        sequence = self._sequence.get(sncl_of(trace).key, 0)
        return trace_to_chunk(trace, provenance=self._provenance(), sequence=sequence)

    def _began(self) -> datetime:
        """When the feed began to listen, or if the computer's clock was wrong then by more than
        a day, a time near the newest sample. Else a server would be asked for 1970 or for 2100."""
        began = self._streaming_since or self._clock.now()
        newest = max(self._due.values(), default=None)
        if newest is None:
            return min(began, self._clock.now())
        day = timedelta(seconds=TOO_OLD_S)
        return newest if began > newest + day else max(began, newest - day)

    def _missed_since(self) -> dict[Station, datetime]:
        """From when on to ask each station. Empty for the first connection."""
        if self._streaming_since is None:
            return {}
        now, start = self._clock.now(), self._began()
        newest = self._reached.get(self.server) or max(self._reached.values(), default=start)
        oldest: dict[Station, datetime] = {}
        first: dict[Station, datetime] = {}
        for sncl in self._sncls:
            station = (sncl.network, sncl.station)
            due = self._due.get(sncl.key, start)
            oldest[station] = min(due, oldest.get(station, now))
            began = self._first.get(sncl.key, start)
            first[station] = min(began, first.get(station, now))
        margin = timedelta(seconds=MARGIN_S)
        # Limits get a second more, because a request is cut to whole seconds.
        second = timedelta(seconds=1)
        floor = newest - timedelta(seconds=LOOK_BACK_S) - margin
        if self._forgotten is not None:
            floor = max(floor, self._forgotten + second)
        return {s: max(due - margin, floor, first[s] + second) for s, due in oldest.items()}

    def _open(self) -> SeedLinkClientLike:
        client = self._client = self._factory(self.server)
        for sncl in self._sncls:
            # Without a location code the server sends the channel of every sensor. An empty
            # code cannot be asked for in a way all servers know, so `run` leaves out the rest.
            client.select_stream(sncl.network, sncl.station, sncl.location + sncl.channel)
        client.on_bytes = self._turn
        client.go_on(self._missed_since(), self._numbers)
        return client

    def _turn(self) -> None:
        """The loop did something. Raises if this server has brought nothing new for too long."""
        self._turned = self._clock.now()
        if self._opened is not None and self._without_news.seconds() > self._patience_s:
            raise _NothingNewError(
                f"{self.server} sends, but for {self._patience_s:g} s no fresh signal"
            )

    def _look_at_a_better_server(self) -> None:
        """Between two records: begin a look, or go over to a server that has proved itself."""
        better = self.servers[: self.servers.index(self.server)]
        silent = self._silent_streams()
        if silent:
            better = [name for name in self.servers if name != self.server]
        if not better:
            if self._lasted_s() >= self._look_after_s:
                self._look_after_s = FIRST_LOOK_S  # it held for longer than it was away
            return
        look = self._look
        if look is None:
            if self._without_look.seconds() >= self._look_after_s:
                server = better[self._looks % len(better)]
                self._looks += 1
                logger.info("looking at %s beside %s", server, self.server)
                later = self.servers.index(server) > self.servers.index(self.server)
                self._look = look = Look(
                    server, self._sncls, self._factory, self._clock, silent if later else ()
                )
                self._beside(lambda: look.run(lambda: dict(self._due)))
        elif look.over:
            self._end_look()
            self._look_after_s = min(2 * self._look_after_s, LONGEST_LOOK_S)
            if look.proven:
                raise _BetterServerError(look.server)
            logger.warning("stays with %s: %s %s", self.server, look.server, look.why)

    def _silent_streams(self) -> list[str]:
        """Those without signal for long, while others go on."""
        begin = self._clock.now() - timedelta(seconds=STREAM_QUIET_AFTER_S)
        start = self._began()
        return [s.key for s in self._sncls if self._due.get(s.key, start) < begin]

    def _end_look(self) -> None:
        look, self._look = self._look, None
        if look is not None:
            look.stop()
        self._without_look.again()

    def _use(self, server: str) -> None:
        self._end_look()  # perhaps at that very server, which shall have one connection
        self.server = server
        self.switches += 1
        self._numbers.clear()  # they belong to one server
        self._listened_s = 0.0

    # ------------------------------------------------------------ what the consumer lost later

    def _look_for_losses(self) -> bool:
        """Ask the consumer for its last records, and take back what it has lost."""
        if self._lost is None:
            return False
        known = list(self._receipts)
        lost: list[tuple[str, bytes]] = []
        end, size = len(known), self._unasked + 1
        while end > 0:
            block = known[max(0, end - size) : end]
            gone = set(self._lost([self._receipts[name].number for name in block]))
            lost += [name for name in block if self._receipts[name].number in gone]
            if block[0] not in lost:
                break  # a crash takes the last ones, so what came before is there, too
            end, size = end - size, 2 * size
        self._since_asked.again()
        self._unasked = 0
        if lost:
            self._take_back(lost)
        elif self._since_lost.seconds() >= LOST_CALM_S:
            self._losses = 0
        return bool(lost)

    def _take_back(self, lost: list[tuple[str, bytes]]) -> None:
        self.lost_later += len(lost)
        self._losses += 1
        self._since_lost.again()
        asked_for = {sncl.key for sncl in self._sncls}
        counted = 0
        marks: dict[str, list[bytes]] = {}
        for_good: dict[str, float] = {}
        for key, mark in lost:
            receipt = self._receipts.pop((key, mark))
            marks.setdefault(key, []).append(mark)
            known = self._handed_over.get(key, {}).pop(mark, None) is not None  # else before a hole
            if not (known and receipt.moved and key in asked_for):
                seconds = (receipt.end - receipt.start).total_seconds()
                for_good[key] = for_good.get(key, 0.0) + seconds
                counted += 1
            else:
                self._due[key] = min(receipt.start, self._due.get(key, receipt.start))
        for key, seconds in for_good.items():  # nobody asks for these again
            self.gaps[key] += 1
            self.missing_s[key] = self.missing_s.get(key, 0.0) + seconds
        logger.error(
            "THE BUS HAS LOST %d records that it had accepted, of %s; %d are asked for again, "
            "%d are counted as gaps",
            len(lost),
            ", ".join(sorted(marks)),
            len(lost) - counted,
            counted,
        )
        if self._memory is not None:
            with _memory_errors(self._memory):
                self._memory.take_back({k: (self._stream(k), gone) for k, gone in marks.items()})

    def _stream(self, key: str) -> StreamMemory:
        return StreamMemory(
            arrived=self._arrived.get(key) or self._began(),
            first=self._first.get(key),
            due=self._due.get(key),
            records=self._sequence[key],
            gaps=self.gaps[key],
            missing_s=self.missing_s.get(key, 0.0),
        )

    def _go_past(self, trace: Trace) -> None:
        """A record that is known, but lies behind one that was taken back. In any other case
        `_due` is later than its end."""
        key = sncl_of(trace).key
        start = trace.stats.starttime.datetime.replace(tzinfo=UTC)
        sample = timedelta(seconds=float(trace.stats.delta))
        end = trace.stats.endtime.datetime.replace(tzinfo=UTC) + sample
        due = self._due.get(key)
        if due is None or end <= due or end > self._clock.now() + timedelta(seconds=AHEAD_S):
            return
        self._count_gap(key, due, start, sample)
        self._due[key] = end

    def _count_gap(self, key: str, due: datetime, start: datetime, sample: timedelta) -> None:
        if start - due > sample:
            self.gaps[key] += 1
            self.missing_s[key] = self.missing_s.get(key, 0) + (start - due).total_seconds()
            logger.info("%s: nothing between %s and %s", key, due, start)

    def _note(self, trace: Trace, mark: bytes, number: object = None) -> None:
        """Remember a record that was handed over. `number` is what the consumer returned."""
        key, now = sncl_of(trace).key, self._clock.now()
        start = trace.stats.starttime.datetime.replace(tzinfo=UTC)
        sample = timedelta(seconds=float(trace.stats.delta))
        end = trace.stats.endtime.datetime.replace(tzinfo=UTC) + sample
        long = end - start
        future = end > now + timedelta(seconds=AHEAD_S)
        moved = not future and (key not in self._due or end > self._due[key])
        fresh = not future and end > now - timedelta(seconds=OLD_AFTER_S)
        if fresh and (key not in self._due or end > self._due[key]):
            self._without_news.again()
            self._patience_s = NOTHING_NEW_S
        if future:
            self._warn_of_the_future(key, end)
            end = now
        else:
            # A stream first heard after a break may have lost records in it.
            began = self._began() if self._came_back else None
            due = self._due.get(key, began or start)
            self._count_gap(key, due, start, sample)
            self._due[key] = max(end, due)
            self._first.setdefault(key, start)
            if self._listened_s + self._lasted_s() >= SETTLED_S:
                self._reached[self.server] = max(end, self._reached.get(self.server, end))
        marks = self._handed_over.setdefault(key, {})
        marks[mark] = end
        receipt = None
        if self._lost is not None and isinstance(number, str):
            receipt = self._receipts[key, mark] = Receipt(number, end - long, end, moved)
            self._unasked += 1
        dropped = None
        if len(marks) > REMEMBERED:
            dropped = next(iter(marks))
            gone = marks.pop(dropped)
            self._receipts.pop((key, dropped), None)
            self._forgotten = max(gone, self._forgotten or gone)
        if not future:  # its clock is wrong, or ours: no news that an operator can rely on
            self._arrived[key] = now
        self._sequence[key] = self._sequence.get(key, 0) + 1
        if self._silent:
            logger.warning("SeedLink %s: new records again", self.server)
            self._silent = False
        if self._lasted_s() >= STEADY_S:
            self._failures = 0
        if self._memory is not None:
            self._write_down(self._memory, trace, key, mark, dropped, receipt)

    def _warn_of_the_future(self, key: str, end: datetime) -> None:
        waited = self._warned.get(key)
        if waited is None:
            self._warned[key] = Waited(self._clock)
        elif waited.seconds() < SAY_AGAIN_S:
            return
        else:
            waited.again()
        logger.warning(
            "%s: a record ends in the future, at %s. The station's clock is wrong, or ours",
            key,
            end,
        )

    def _sparse(self, now: datetime) -> list[str]:
        """Streams that lost much of the last hour."""
        log = self._missing
        if log and now < log[-1][0]:
            log.clear()  # the clock was set back
        log.append((now, dict(self.missing_s)))
        while (now - log[0][0]).total_seconds() > 3600:
            log.popleft()
        before = log[0][1]
        return [k for k, lost in log[-1][1].items() if lost - before.get(k, 0.0) > SPARSE_S]

    def _write_down(
        self,
        memory: FeedMemory,
        trace: Trace,
        key: str,
        mark: bytes,
        dropped: bytes | None,
        receipt: Receipt | None,
    ) -> None:
        station = (str(trace.stats.network), str(trace.stats.station))
        number = None
        with contextlib.suppress(Exception):  # `close` may have taken the client away
            number = self._client.numbers().get(station) if self._client else None
        reached = self._reached.get(self.server)
        with _memory_errors(memory):
            memory.note(
                key,
                self._stream(key),
                mark,
                self._handed_over[key][mark],
                dropped=dropped,
                forgotten=self._forgotten if dropped is not None else None,
                reached=None if reached is None else (self.server, reached),
                number=None if number is None else (self.server, *station, number),
                receipt=receipt,
            )

    def _beat(self) -> None:
        if self._memory is not None:
            now = self._clock.now()
            self._memory.beat(
                now,
                connected=self._client is not None,
                server=self.server,
                last_error=self._last_error,
                handing_since=self._handing_since,
                turned=self._turned,
                sparse=self._sparse(now),
            )

    @contextlib.contextmanager
    def _signs_of_life(self) -> Iterator[None]:
        """While the feed runs, tell the file so from a thread: the feed itself may be waiting."""
        memory = self._memory
        if memory is None:
            yield
            return
        ended = threading.Event()

        def go_on() -> None:
            while not ended.wait(BEAT_S):
                try:
                    self._beat()
                except sqlite3.Error as exc:
                    logger.warning("%s: no sign of life could be written: %s", memory.path, exc)

        with _memory_errors(memory):
            self._beat()
        thread = threading.Thread(target=go_on, name="feed-life", daemon=True)
        thread.start()
        try:
            yield
        finally:
            ended.set()
            thread.join()

    def _lasted_s(self) -> float:
        """How long the connection in use has been streaming."""
        return (self._clock.now() - self._opened).total_seconds() if self._opened else 0.0

    def run(self, on_chunk: Callable[[SeismicTrace], object], *, max_chunks: int | None) -> int:
        with self._signs_of_life():
            return self._run(on_chunk, max_chunks)

    def _run(self, on_chunk: Callable[[SeismicTrace], object], max_chunks: int | None) -> int:
        if not self._sncls:
            raise SeedLinkFeedError("call subscribe() before run()")
        if max_chunks is not None and max_chunks < 1:
            raise SeedLinkFeedError("max_chunks must be positive or None")
        start_count = self._delivered
        wanted = {sncl.key for sncl in self._sncls}
        self._closing.clear()
        self._failures = 0
        self._started = self._started or self._clock.now()

        def handle(trace: Trace) -> None:
            if self._closing.is_set():
                raise _StopStreamingError
            self._turn()
            self._look_at_a_better_server()
            if self._since_asked.seconds() >= LOST_CHECK_S:
                try:
                    lost = self._look_for_losses()
                except Exception as exc:  # the bus or the disk, but never the server
                    raise _RecordError from exc
                if lost:
                    raise _LostLaterError
            try:
                key, mark, chunk = sncl_of(trace).key, _mark(trace), self._chunk(trace)
            except Exception:
                name = str(getattr(trace, "id", "a record without a name"))
                if name not in self.unusable:
                    logger.exception("%s: %s sends what cannot be read", self.server, name)
                self.unusable[name] += 1
                return
            if key not in wanted:
                if key not in self.unasked:
                    logger.warning("%s sends %s, which was not asked for", self.server, key)
                self.unasked[key] += 1
                return
            if mark in self._handed_over.get(key, {}):
                self.repeated[key] += 1
                self._go_past(trace)
                return
            self._handing_since = self._clock.now()
            try:
                number = on_chunk(chunk)
            except Exception as exc:
                raise _RecordError from exc
            finally:
                self._handing_since = None
            try:
                self._note(trace, mark, number)
            except Exception as exc:  # the disk, or serac itself, but never the server
                raise _RecordError from exc
            self._delivered += 1
            if max_chunks is not None and self._delivered - start_count >= max_chunks:
                raise _StopStreamingError

        while True:
            streams = False
            self._turned = self._clock.now()
            self._look_for_losses()
            try:
                client = self._open()
                client.on_data = handle
                self._turned = self._opened = self._clock.now()
                self._without_news.again()
                self._streaming_since = self._streaming_since or self._opened
                streams = True
                client.run()
                if self.max_reconnects is None and not self._closing.is_set():
                    raise SeedLinkException(f"{self.server} ended the stream")
                self._drop()
                return self._delivered - start_count
            except _StopStreamingError:
                self._drop()
                return self._delivered - start_count
            except _BetterServerError as better:
                self._drop()
                logger.warning("SeedLink: back from %s to %s", self.server, better)
                self._use(str(better))
            except _LostLaterError:
                self._drop()
                # A bus that loses all the time must not burden the server.
                self._clock.sleep(
                    min(
                        self.longest_delay_s,
                        self.reconnect_delay_s * 2.0 ** min(self._losses - 1, 30),
                    )
                )
            except _RecordError as failed:
                self._drop()
                self._numbers.clear()  # they count the record that was not taken
                raise failed.__cause__ or failed from None
            except LOST_CONNECTION as exc:
                self._drop()
                if self._closing.is_set():
                    return self._delivered - start_count
                self._failed(exc)
                if self._closing.is_set():
                    return self._delivered - start_count
            except Exception as exc:
                self._drop()
                if self._closing.is_set():  # the socket was closed under ObsPy's hands
                    return self._delivered - start_count
                if not streams:
                    raise
                # ObsPy stumbled over what this server sent. Raised, it would do so again at every
                # new start, and the other servers would never be asked.
                logger.exception("SeedLink %s: what it sent could not be read", self.server)
                self._failed(exc)
                if self._closing.is_set():
                    return self._delivered - start_count

    def _failed(self, exc: Exception) -> None:
        """Count a failure, choose the server for the next try, and wait; or give up."""
        self._failures += 1
        self._last_error = f"{self.server}: {exc}"
        if self.max_reconnects is not None and self._failures > self.max_reconnects:
            raise SeedLinkFeedError(
                f"SeedLink {self.server}: gave up after {self.max_reconnects} reconnects: {exc}"
            ) from exc
        self.reconnects += 1
        self._silent = True
        failed = self.server
        useless = isinstance(exc, _NothingNewError)
        if useless:
            self._patience_s = min(2 * self._patience_s, LONGEST_LOOK_S)
        if len(self.servers) > 1 and (useless or self._failures % TRIES_PER_SERVER == 0):
            self._use(self.servers[(self.servers.index(self.server) + 1) % len(self.servers)])
        # The exponent has a limit because 2.0**1024 is an error, months into an outage.
        pause = min(
            self.longest_delay_s, self.reconnect_delay_s * 2.0 ** min(self._failures - 1, 30)
        )
        pause *= 1 - 0.2 * self._chance()
        logger.warning(
            "SeedLink %s: failure %d in a row: %s. NOBODY IS LISTENING; no new record since %s. "
            "Next try in %.0f s at %s",
            failed,
            self._failures,
            exc,
            self.status().no_record_since,
            pause,
            self.server,
        )
        self._turned = self._clock.now()
        self._clock.sleep(pause)

    def _drop(self) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        if self._opened is not None:
            listened = self._listened_s + self._lasted_s()
            self._listened_s = 0.0 if listened >= SETTLED_S else listened
            self._opened, self._came_back = None, True
        # closing a half-open connection must not mask the real error
        with contextlib.suppress(Exception):
            self._numbers.update(client.numbers())
        with contextlib.suppress(Exception):
            client.close()

    def close(self) -> None:
        """Disconnect and let `run` end. From another thread that takes until the next record, the
        end of a pause or `SILENT_AFTER_S`."""
        self._closing.set()
        self._end_look()
        self._drop()


@contextlib.contextmanager
def _memory_errors(memory: FeedMemory) -> Iterator[None]:
    """A feed that cannot write down what it handed over stops: a restart would not know it."""
    try:
        yield
    except sqlite3.Error as exc:
        raise FeedFileBlockedError(f"{memory.path}: cannot be written: {exc}") from exc


def _mark(trace: Trace) -> bytes:
    """The same for the same record from any server: its time, its rate and its samples."""
    stats = trace.stats
    head = f"{stats.starttime.ns} {stats.npts} {stats.sampling_rate}".encode()
    return hashlib.blake2b(head + trace.data.tobytes(), digest_size=8).digest()
