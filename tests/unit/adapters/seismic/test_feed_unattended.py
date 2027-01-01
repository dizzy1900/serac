"""The live feed without a person: old and damaged state files, servers that lie, clocks that jump,
full disks, and the way back to a better server. Everything is made up (`Ring`, `VirtualClock`).
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from tests.unit.adapters.seismic.test_feed_memory import (
    DiesError,
    Program,
    _rings,
    ask,
    noted,
    open_memory,
)
from tests.unit.adapters.seismic.test_seedlink import (
    EVN,
    KKN,
    Ring,
    RingClient,
    _feed_of_made_up_server,
    _MadeUpServer,
    _record,
    _records,
    _utc,
)

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.better_server import Look, Waited, compare
from serac.adapters.seismic.feed_memory import (
    FeedFileBlockedError,
    FeedFileDamagedError,
    FeedFileFutureError,
    FeedMemory,
    FeedMemoryError,
    StreamMemory,
    open_unattended,
    read_life,
)
from serac.adapters.seismic.feed_numbers import (
    BAD_PACKETS,
    FIRST_LOOK_S,
    LONGEST_LOOK_S,
    NOTHING_NEW_S,
    PROVEN_S,
    SILENT_AFTER_S,
    TOO_OLD_S,
)
from serac.adapters.seismic.obspy_codec import encode_mseed
from serac.adapters.seismic.seedlink import SeedLinkFeed
from serac.domain.seismic import SeismicTrace
from serac.ports.clock import VirtualClock

T0 = datetime(2026, 1, 1, tzinfo=UTC)
KEYS = [KKN.key, EVN.key]


@pytest.fixture(autouse=True)
def _no_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seedlink, "addresses_of", lambda host, _port: [host])


def listen(
    rings: dict[str, Any],
    clock: VirtualClock,
    until: float,
    *,
    client: Callable[[Any], Any] = RingClient,
    beside: Callable[[Callable[[], None]], None] = lambda work: work(),
    **options: Any,
) -> tuple[SeedLinkFeed, dict[str, list[int]]]:
    """A feed that lives until `until`. Its looks at other servers run at once, not in a thread."""

    def seconds() -> float:
        return (clock.now() - T0).total_seconds()

    def factory(server: str) -> Any:
        if seconds() >= until:
            raise DiesError
        return client(rings[server])

    feed = SeedLinkFeed(
        ",".join(rings),
        client_factory=factory,
        clock=clock,
        chance=lambda: 0.0,
        beside=beside,
        **options,
    )
    feed.subscribe([KKN, EVN])
    got: dict[str, list[int]] = {key: [] for key in KEYS}

    def keep(chunk: SeismicTrace) -> None:
        if seconds() >= until:
            raise DiesError
        got[chunk.sncl.key].append(int((chunk.start_time_utc - T0).total_seconds() // 10))

    with pytest.raises(DiesError):
        feed.run(keep, max_chunks=None)
    return feed, got


# ---------------------------------------------------------------- the state file


def test_a_file_that_is_too_old_listens_from_now_and_says_what_was_lost(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    rings = _rings(clock, a=[(0, 1e9)])
    path = tmp_path / "feed"
    program = Program(path, clock, rings)
    program.live(1000)
    stopped = clock.now()
    memory = open_memory(path, stopped)  # the signs of life go by true time, not by this clock
    memory.beat(stopped, connected=True, server="a:1", last_error=None)
    memory.close()
    clock.advance(TOO_OLD_S + 3600)
    # A ring of its own: RingClient looks at 2000 records of a stream only.
    rings["a:1"].content = lambda until: [
        (10.0 * (n + 1), key, n) for n in range(8900, 9400) for key in KEYS
    ]
    began = (clock.now() - T0).total_seconds()
    program.live(began + 1000)
    assert rings["a:1"].asked[-1][1] == {}, "no server is asked for more than a day"
    life = read_life(path)
    (hole,) = life.holes
    assert hole.since is not None and abs((hole.since - stopped).total_seconds()) < 60
    assert hole.until == T0 + timedelta(seconds=began) and "days old" in hole.why
    stream = life.streams[KKN.key]
    assert stream is not None and stream.gaps == 1
    numbers = program.got[KKN.key]
    lost = len(set(range(numbers[0], numbers[-1])) - set(numbers))
    assert lost > 8000 and stream.missing_s == pytest.approx(10 * lost, abs=30)
    assert len(numbers) == len(set(numbers)) and stream.records == len(numbers)
    clock.advance(100)
    program.live((clock.now() - T0).total_seconds() + 500)
    assert len(read_life(path).holes) == 1, "an ordinary restart makes no hole"
    assert rings["a:1"].asked[-1][1], "and asks for what it missed"


def test_a_program_that_dies_at_once_does_not_count_the_hole_twice(tmp_path: Path) -> None:
    path = tmp_path / "feed"
    memory = open_memory(path, T0)
    noted(memory, 0)
    memory.close()
    later = T0 + timedelta(seconds=2 * TOO_OLD_S)
    for _ in range(3):
        open_memory(path, later).close()
        later += timedelta(seconds=10)
    life = read_life(path)
    stream = life.streams[KKN.key]
    assert len(life.holes) == 1 and stream is not None and stream.gaps == 1


def test_a_file_written_before_there_were_holes_still_serves(tmp_path: Path) -> None:
    path = tmp_path / "feed"
    memory = open_memory(path, T0)
    noted(memory, 0)
    memory.close()
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE hole")
        db.execute("DELETE FROM fact WHERE name = 'turned'")
    db.close()
    assert read_life(path).holes == ()
    memory = open_memory(path, T0 + timedelta(seconds=100))
    assert memory.recalled is not None and memory.recalled.streams[KKN.key].records == 1
    memory.close()


def test_a_damaged_file_is_put_aside_and_a_foreign_one_is_left(tmp_path: Path) -> None:
    from tests.unit.adapters.seismic.test_feed_memory import damaged, text

    asked: dict[str, Any] = {"servers": ["a:1"], "streams": KEYS}
    path = tmp_path / "feed"
    memory = open_memory(path, T0)
    noted(memory, 0)
    memory.close()
    damaged(path)
    spoiled = path.read_bytes()
    with pytest.raises(FeedFileDamagedError):
        open_memory(path, T0)
    memory, aside = open_unattended(path, now=T0, **asked)
    assert memory.recalled is None
    memory.close()
    assert aside is not None and aside.read_bytes() == spoiled, "nothing is deleted"
    (hole,) = read_life(path).holes
    assert hole.since is None and "lost" in hole.why

    path = tmp_path / "another"
    text(path)
    foreign = path.read_bytes()
    with pytest.raises(FeedMemoryError) as refused:
        open_unattended(path, now=T0, **asked)
    assert not isinstance(refused.value, FeedFileDamagedError | FeedFileBlockedError)
    assert path.read_bytes() == foreign


@pytest.mark.parametrize("spoil", ["emptied", "deleted", "beginning lost"])
def test_a_file_of_ours_that_is_gone_or_has_lost_its_beginning_makes_a_hole(
    tmp_path: Path, spoil: str
) -> None:
    """After a power cut. Without a beginning it looks like a foreign file."""
    asked: dict[str, Any] = {"servers": ["a:1"], "streams": KEYS}
    path = tmp_path / "feed"
    memory, _ = open_unattended(path, now=T0, **asked)
    noted(memory, 0)
    memory.close()
    assert read_life(path).holes == (), "the very first start makes none"
    if spoil == "deleted":
        path.unlink()
    else:
        path.write_bytes(b"" if spoil == "emptied" else b"\0" * 4096 + path.read_bytes()[4096:])
    memory, aside = open_unattended(path, now=T0 + timedelta(seconds=60), **asked)
    memory.close()
    assert len(read_life(path).holes) == 1
    assert (aside is not None) == (spoil == "beginning lost")


def test_a_file_from_the_future_needs_a_word_and_then_makes_a_hole(tmp_path: Path) -> None:
    path = tmp_path / "feed"
    open_memory(path, T0 + timedelta(days=400)).close()
    with pytest.raises(FeedFileFutureError):
        open_memory(path, T0)
    memory = open_memory(path, T0, despite_clock=True)
    assert memory.recalled is not None and memory.recalled.hole is not None
    memory.close()
    open_memory(path, T0 + timedelta(seconds=10)).close()
    assert "a clock was wrong" in read_life(path).holes[0].why


def test_a_disk_that_fills_stops_the_feed_and_nothing_is_lost(tmp_path: Path) -> None:
    """SQLite's own "disk is full", at each of many places. The feed must stop: a restart would not
    know what it had handed over. After that it must lose nothing."""
    clock = VirtualClock(T0)
    ring = Ring(clock, [(0, 20_000)])
    path = tmp_path / "feed"
    got: list[tuple[str, int]] = []
    stops = 0
    for extra in (0, 1, 2, 3, 0, 1, 2, 3, None):
        memory = open_memory(path, clock.now())
        if extra is not None:
            (pages,) = memory._db.execute("PRAGMA page_count").fetchone()
            memory._db.execute(f"PRAGMA max_page_count = {pages + extra}")
        feed = SeedLinkFeed(
            "a:1", client_factory=lambda _s: RingClient(ring), clock=clock, memory=memory
        )
        feed.subscribe([KKN, EVN])

        def keep(chunk: SeismicTrace) -> None:
            number = int((chunk.start_time_utc - T0).total_seconds() // 10)
            got.append((chunk.sncl.key, number))

        try:
            feed.run(keep, max_chunks=3000 if extra is not None else 200)
        except FeedFileBlockedError as full:
            assert "full" in str(full)
            stops += 1
        memory.close()
        clock.advance(100)
    assert stops >= 4
    for key in KEYS:
        numbers = [n for k, n in got if k == key]
        assert set(numbers) == set(range(max(numbers) + 1)), "nothing is lost"
    assert len(got) - len(set(got)) <= stops, "at most the record in hand comes twice"


# ---------------------------------------------------------------- servers that lie


class Liar(RingClient):
    """Takes the connection and sends bytes every second, but never a record."""

    on_bytes: Callable[[], None] = staticmethod(lambda: None)

    def run(self) -> None:
        while True:
            self.ring.clock.advance(1)
            self.on_bytes()


class Parrot(RingClient):
    """Sends the same record again and again."""

    def run(self) -> None:
        while True:
            self.ring.clock.advance(10)
            self.on_data(_record(KKN, 1))


class Yesterday(RingClient):
    """Sends records nobody has seen, each older than the one before."""

    step = -1

    def run(self) -> None:
        number = 0
        while True:
            self.ring.clock.advance(10)
            number += self.step
            self.on_data(_record(KKN, number))


class SixHoursLate(Yesterday):
    """Each record newer than the one before, and all of them old."""

    step = 1

    def run(self) -> None:
        number = -2160
        while True:
            self.ring.clock.advance(10)
            number += 1
            self.on_data(_record(KKN, number))


class From2040(Yesterday):
    step = 10_000_000


@pytest.mark.parametrize("kind", [Liar, Parrot, Yesterday, SixHoursLate, From2040])
def test_a_server_that_sends_nothing_new_is_left_for_the_next(kind: type[RingClient]) -> None:
    clock = VirtualClock(T0)
    rings = {"a:1": Ring(clock, [(0, 1e9)]), "b:1": Ring(clock, [(0, 20_000)])}

    def client(ring: Any) -> Any:
        return (kind if ring is rings["a:1"] else RingClient)(ring)

    feed, got = listen(rings, clock, 6000, client=client)
    assert feed.server == "b:1" and feed.switches == 1
    first_from_b = rings["b:1"].asked[0][0]
    assert NOTHING_NEW_S < first_from_b < NOTHING_NEW_S + 50
    good = [n for n in got[EVN.key] if n >= 2]
    assert good and good == list(range(good[0], good[-1] + 1))


def test_a_server_that_sends_garbage_is_a_failure_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With ObsPy's real client, which skips one bad packet after the other for ever."""
    garbage = bytes(range(256)) * 3
    packet = (b"SL" + b"00000A" + garbage)[:520]
    clock = VirtualClock(T0)
    monkeypatch.setattr(_MadeUpServer, "then_silent_s", 20.0)
    records = [(packet * (BAD_PACKETS + 5))[8:]] * 2
    feed = _feed_of_made_up_server(monkeypatch, records, clock, max_reconnects=1)
    feed.subscribe([KKN])
    began = time.monotonic()
    with pytest.raises(seedlink.SeedLinkFeedError, match="in a row were no records"):
        feed.run(lambda _c: None, max_chunks=1)
    assert time.monotonic() - began < 15


def test_one_record_that_cannot_be_read_is_left_out_and_the_rest_goes_on(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Raised, it would end the program, and at each new start the server would send it again."""
    clock = VirtualClock(T0)
    plain = seedlink.trace_to_chunk

    def picky(trace: Any, **options: Any) -> Any:
        if _utc(trace.stats.starttime) == T0 + timedelta(seconds=500.5):
            raise ValueError("made-up fault in a record")
        return plain(trace, **options)

    monkeypatch.setattr(seedlink, "trace_to_chunk", picky)
    feed, got = listen({"a:1": Ring(clock, [(0, 20_000)])}, clock, 3000)
    assert set(range(299)) - set(got[KKN.key]) == {50}
    assert feed.status().unusable == 2 and "2 unreadable" in feed.status().line(clock.now())
    assert feed.gaps[KKN.key] == 1 and "cannot be read" in caplog.text


def test_what_obspy_stumbles_over_is_the_servers_failure_and_not_the_end() -> None:
    class Trips(RingClient):
        def run(self) -> None:
            raise IndexError("made-up: a length that lies")

    clock = VirtualClock(T0)
    rings = {"a:1": Ring(clock, [(0, 1e9)]), "b:1": Ring(clock, [(0, 20_000)])}

    def client(ring: Any) -> Any:
        return (Trips if ring is rings["a:1"] else RingClient)(ring)

    feed, got = listen(rings, clock, 1000, client=client)
    assert feed.server == "b:1" and len(got[KKN.key]) > 90


def test_a_clock_set_back_just_after_a_break_does_not_hold_the_feed(
    fixtures_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a break ObsPy waits a quarter of a second by the computer's clock. Set back by an hour
    just then, it would wait for an hour. The feed does not let it wait at all."""
    from obspy.clients.seedlink.client import seedlinkconnection

    traces = _records(fixtures_dir)[3:5]
    clock = VirtualClock(_utc(traces[1].stats.endtime))
    records = [encode_mseed(t)[0][:512] for t in traces]
    feed = _feed_of_made_up_server(monkeypatch, records, clock)
    feed.subscribe([EVN])
    back = [0.0]

    class Clock:
        @staticmethod
        def time() -> float:
            return time.time() - back[0]

        @staticmethod
        def sleep(seconds: float) -> None:
            back[0] += 3600
            time.sleep(seconds)

    monkeypatch.setattr(seedlinkconnection, "time", Clock)
    began = time.monotonic()
    assert feed.run(lambda _c: None, max_chunks=2) == 2
    assert time.monotonic() - began < 15


# ---------------------------------------------------------------- time that jumps


@pytest.mark.parametrize("jump", [-5 * 86_400.0, -3600.0, 3600.0, 5 * 86_400.0])
@pytest.mark.parametrize("comes_back", [True, False])
def test_a_clock_that_jumps_loses_nothing(jump: float, comes_back: bool) -> None:
    """The server goes by true time, the feed by a clock that jumps at 1000 s, and is perhaps put
    right at 3000 s. The connection breaks at 2000 s and at 4000 s."""
    true = VirtualClock(T0)

    class Wrong(VirtualClock):
        def now(self) -> datetime:
            seconds = (true.now() - T0).total_seconds()
            off = jump if 1000 <= seconds < (3000 if comes_back else 1e9) else 0.0
            return true.now() + timedelta(seconds=off)

        def sleep(self, seconds: float) -> None:
            true.sleep(seconds)

    ring = Ring(true, [(0, 2001), (2300, 4001), (4300, 20_000)])
    got: dict[str, list[int]] = {key: [] for key in KEYS}

    def factory(_server: str) -> Any:
        if ring.now() >= 6000:
            raise DiesError
        return RingClient(ring)

    feed = SeedLinkFeed("a:1", client_factory=factory, clock=Wrong(T0), chance=lambda: 0.0)
    feed.subscribe([KKN, EVN])

    def keep(chunk: SeismicTrace) -> None:
        if ring.now() >= 6000:
            raise DiesError
        got[chunk.sncl.key].append(int((chunk.start_time_utc - T0).total_seconds() // 10))

    with pytest.raises(DiesError):
        feed.run(keep, max_chunks=None)
    for key in KEYS:
        assert got[key] == list(range(len(got[key]))) and len(got[key]) > 590


@pytest.mark.parametrize("wrong", [datetime(1970, 1, 1, tzinfo=UTC), T0 + timedelta(days=900)])
def test_a_clock_that_was_wrong_at_the_start_does_not_ask_for_1970(
    tmp_path: Path, wrong: datetime
) -> None:
    """A small computer without a battery starts in 1970. A station silent until then must not make
    a server send all it has, nor nothing because it is asked for a time to come."""
    clock = VirtualClock(T0 + timedelta(seconds=700))
    memory = open_memory(tmp_path / "feed", wrong)
    end = clock.now()
    memory.note(KKN.key, StreamMemory(arrived=end, first=T0, due=end, records=1), b"1", end)
    memory.beat(end, connected=True, server="a:1", last_error=None)
    memory.close()
    memory = open_memory(tmp_path / "feed", clock.now())
    ring = Ring(clock, [(0, 20_000)])
    listen({"a:1": ring}, clock, 1500, memory=memory)
    memory.close()
    for since in ring.asked[0][1].values():
        assert 700 - TOO_OLD_S - 300 <= since <= 701


def test_waiting_is_not_fooled_by_a_jump() -> None:
    clock = VirtualClock(T0)
    waited = Waited(clock)
    clock.advance(50)
    assert waited.seconds() == 50
    clock.advance(1e6)
    assert waited.seconds() == 50 + SILENT_AFTER_S
    clock._now = T0
    assert waited.seconds() == 50 + SILENT_AFTER_S
    clock.advance(10)
    assert waited.seconds() == 60 + SILENT_AFTER_S


# ---------------------------------------------------------------- the way back


def test_it_goes_back_to_the_first_server_once_that_has_proved_itself() -> None:
    clock = VirtualClock(T0)
    a = Ring(clock, [(0, 1001), (1500, 20_000)])
    b = Ring(clock, [(0, 20_000)])
    feed, got = listen({"a:1": a, "b:1": b}, clock, 9000)
    assert feed.server == "a:1" and feed.switches == 2
    for key in KEYS:
        assert got[key] == list(range(len(got[key]))) and len(got[key]) > 890
    back = [at for at, _ in a.asked if at > 1500]
    assert len(back) == 2, "one look, and one connection after it"
    assert back[0] >= 1000 + FIRST_LOOK_S and back[1] >= back[0] + PROVEN_S


@pytest.mark.parametrize("fault", ["dead", "lacks a station", "late", "silent", "breaks"])
def test_it_stays_where_it_is_if_the_first_server_is_no_better(
    fault: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = VirtualClock(T0)
    # A look runs here while the feed stands still, so what the feed gets meanwhile is made up.
    run = Look.run
    fresh = {KKN.key: clock.now, EVN.key: clock.now}
    monkeypatch.setattr(
        Look, "run", lambda look, _in_use: run(look, lambda: {k: now() for k, now in fresh.items()})
    )
    up = {
        "dead": [(0, 1001)],
        "breaks": [(0, 1001), *((t, t + 300) for t in range(1500, 60_000, 310))],
    }
    a = Ring(clock, up.get(fault, [(0, 1001), (1500, 1e9)]))  # type: ignore[arg-type]
    b = Ring(clock, [(0, 1e9)])
    if fault == "lacks a station":
        a.lacks = {(EVN.key, n) for n in range(150, 2000)}
    if fault == "late":
        a.late = {EVN.key: 200.0}

    def client(ring: Any) -> Any:
        return (Liar if fault == "silent" and ring is a and ring.now() > 1500 else RingClient)(ring)

    with caplog.at_level(logging.WARNING):
        feed, got = listen({"a:1": a, "b:1": b}, clock, 19_000, client=client)
    assert feed.server == "b:1" and feed.switches == 1
    assert "stays with b:1" in caplog.text
    for key in KEYS:
        assert got[key] == list(range(len(got[key]))) and len(got[key]) > 1890
    looks = [at for at, _ in a.asked if at > 1500]
    gaps = [y - x for x, y in pairwise(looks)]
    assert 2 <= len(looks) <= 4 and gaps[0] > 2 * FIRST_LOOK_S - 20, "longer from look to look"
    assert gaps == sorted(gaps) and max(gaps) < LONGEST_LOOK_S


def test_a_look_ends_before_the_feed_itself_asks_that_server() -> None:
    """One connection for each server. Here the look hangs while the second server dies."""
    clock = VirtualClock(T0)
    a = Ring(clock, [(0, 1001), (1500, 1e9)])
    b = Ring(clock, [(0, 4001)])
    opened: list[RingClient] = []
    open_at_once: list[int] = []

    def client(ring: Any) -> Any:
        new = RingClient(ring)
        if ring is a:
            opened.append(new)
            open_at_once.append(sum(not c.closed for c in opened))
        return new

    def never_ends(work: Callable[[], None]) -> None:
        look = work.__closure__
        assert look is not None
        (found,) = [c.cell_contents for c in look if hasattr(c.cell_contents, "stop")]
        found._client = found._factory("a:1")

    feed, _ = listen({"a:1": a, "b:1": b}, clock, 6000, client=client, beside=never_ends)
    assert feed.server == "a:1" and len(opened) >= 3
    assert max(open_at_once) == 1


def test_what_counts_as_better() -> None:
    old, new = T0, T0 + timedelta(seconds=600)
    assert compare({"x": old}, {"x": new}, {"x": new}) == ""
    assert "does not send x" in compare({"x": old}, {"x": new}, {"y": new})
    assert "behind with x" in compare({"x": old}, {"x": new}, {"x": new - timedelta(seconds=61)})
    assert "nothing new" in compare({"x": old}, {"x": old}, {"x": old - timedelta(hours=1)})
    assert compare({"x": old}, {"x": old}, {"x": new}) == "", "the one in use sends nothing"
    assert "nothing new" in compare({}, {}, {})


def test_a_restart_goes_on_with_the_server_that_was_in_use(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 1001)], b=[(0, 20_000)]))
    program.live(1500)
    memory = FeedMemory(tmp_path / "feed", servers=["a:1", "b:1"], streams=KEYS, now=clock.now())
    memory.beat(clock.now(), connected=True, server="b:1", last_error=None)
    memory.close()
    asked = len(program.rings["a:1"].asked)
    program.live(2500)
    assert len(program.rings["a:1"].asked) == asked, "the dead one is not tried first"


def test_a_server_that_sends_what_the_first_one_lacks_is_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = VirtualClock(T0)
    run = Look.run

    def beside_it(look: Look, _in_use: object) -> None:
        sends = [KKN.key] if look.server == "b:1" else KEYS  # what the one in use sends meanwhile
        run(look, lambda: dict.fromkeys(sends, clock.now()))

    monkeypatch.setattr(Look, "run", beside_it)
    a = Ring(clock, [(0, 1e9)], lacks={(EVN.key, n) for n in range(2000)})
    b = Ring(clock, [(0, 1e9)])
    feed, got = listen({"a:1": a, "b:1": b}, clock, 15_000)
    assert feed.server == "b:1" and len(got[EVN.key]) > 700
    assert got[KKN.key] == list(range(len(got[KKN.key])))
    assert len(b.asked) == 2, "one look, and one connection after it"


def test_a_station_that_no_server_has_makes_it_change_nothing() -> None:
    clock = VirtualClock(T0)
    lacks = {(EVN.key, n) for n in range(2000)}
    a, b = (Ring(clock, [(0, 1e9)], lacks=lacks) for _ in range(2))
    feed, _ = listen({"a:1": a, "b:1": b}, clock, 19_000)
    assert feed.server == "a:1" and feed.switches == 0 and 1 <= len(b.asked) <= 3


def test_a_server_slow_to_answer_for_each_station_is_an_ordinary_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Many stations, each answered just in time: the supervisor took that for a hang, and the
    second server was never asked."""
    monkeypatch.setattr(seedlink, "ASKING_S", 0.3)
    clock = VirtualClock(T0)
    feed = _feed_of_made_up_server(monkeypatch, [], clock, max_reconnects=0)
    plain = seedlink._Connection.send_data

    def slow(self: Any, *args: Any) -> Any:
        time.sleep(0.15)
        return plain(self, *args)

    monkeypatch.setattr(seedlink._Connection, "send_data", slow)
    feed.subscribe([KKN, EVN, *(KKN.model_copy(update={"station": f"S{n}"}) for n in range(20))])
    began = time.monotonic()
    with pytest.raises(seedlink.SeedLinkFeedError, match="gave up"):
        feed.run(lambda _c: None, max_chunks=1)
    assert time.monotonic() - began < 3


def test_after_a_hang_the_next_server_is_tried(tmp_path: Path) -> None:
    path = tmp_path / "feed"
    asked: dict[str, Any] = {"servers": ["a:1", "b:1"], "streams": KEYS}
    memory = FeedMemory(path, now=T0, **asked)
    now = T0 + timedelta(seconds=900)
    memory.beat(now, connected=False, server="a:1", last_error=None, turned=T0)
    memory.close()
    memory = FeedMemory(path, now=now, **asked)
    assert SeedLinkFeed("a:1,b:1", memory=memory).server == "b:1"
    memory.close()


# ---------------------------------------------------------------- what a watcher is told


def test_a_clock_ahead_at_the_first_start_hides_no_silent_station(tmp_path: Path) -> None:
    path, now = tmp_path / "feed", datetime.now(tz=UTC)
    memory = open_memory(path, now + timedelta(days=5))
    begun = now - timedelta(hours=2)
    memory.beat(begun, connected=True, server="a:1", last_error=None)  # the clock is right again
    stream = StreamMemory(arrived=now, due=now, records=1)
    memory.note(KKN.key, stream, b"k", now)
    memory.beat(now, connected=True, server="a:1", last_error=None)
    assert ask(path)[0] == 8
    memory.close()


def test_a_stream_that_loses_most_of_its_signal_is_named(tmp_path: Path) -> None:
    path, now = tmp_path / "feed", datetime.now(tz=UTC)
    memory = open_memory(path, now)
    clock = VirtualClock(now - timedelta(hours=1))
    feed = SeedLinkFeed("a:1", clock=clock, memory=memory)
    feed.subscribe([KKN, EVN])
    for key in KEYS:
        stream = StreamMemory(arrived=now, due=now, records=1)
        memory.note(key, stream, key.encode(), now)
    for minute in range(60):
        feed.missing_s[KKN.key] = 50.0 * minute
        feed._turned = clock.now()
        feed._beat()
        clock.advance(60)
    code, said = ask(path)
    assert code == 8 and "1 STREAMS ARE SILENT" in said
    memory.close()


def test_quiet_old_and_partly_silent_are_told_apart(tmp_path: Path) -> None:
    path, now = tmp_path / "feed", datetime.now(tz=UTC)
    memory = open_memory(path, now - timedelta(hours=5))

    def note(key: str, arrived_s: float, due_s: float) -> None:
        stream = StreamMemory(
            arrived=now - timedelta(seconds=arrived_s),
            due=now - timedelta(seconds=due_s),
            records=1,
        )
        memory.note(key, stream, f"{key}{arrived_s}{due_s}".encode(), now)
        memory.beat(now, connected=True, server="a:1", last_error=None)

    note(KKN.key, 5, 10)
    code, said = ask(path)
    assert code == 8 and "1 STREAMS ARE SILENT" in said and "never, none so far  SILENT" in said
    assert ask(path, "--may-be-quiet", "1")[0] == 0
    note(EVN.key, 5, 10)
    assert ask(path)[0] == 0
    note(EVN.key, 5, 4000)
    assert ask(path)[0] == 8, "it sends, but what it sends is an hour old"
    note(KKN.key, 5, 2000)
    code, said = ask(path)
    assert code == 3 and "ONLY OLD SIGNAL" in said

    memory.beat(
        now,
        connected=True,
        server="a:1",
        last_error=None,
        turned=now - timedelta(seconds=1000),
    )
    code, said = ask(path)
    assert code == 4 and "HANGS in its own code" in said, "its signs of life come from a thread"
    memory.close()
