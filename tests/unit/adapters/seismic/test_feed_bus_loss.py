"""Gap 277: the bus accepts records and then loses them. Servers, clocks and losses are made up."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from tests.unit.adapters.seismic.test_feed_memory import DiesError, _rings, open_memory
from tests.unit.adapters.seismic.test_seedlink import EVN, KKN, RingClient

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.feed_memory import read_life
from serac.adapters.seismic.feed_numbers import LONGEST_PAUSE_S, LOST_CHECK_S, TOO_OLD_S
from serac.adapters.seismic.seedlink import SeedLinkFeed
from serac.domain.seismic import SeismicTrace
from serac.ports.bus import BusError
from serac.ports.clock import VirtualClock

T0 = datetime(2026, 1, 1, tzinfo=UTC)


class Bus:
    """Numbers what it takes and can lose the newest of it."""

    def __init__(self) -> None:
        self.held: dict[str, tuple[str, int]] = {}
        self.count = 0
        self.away = False

    def take(self, chunk: SeismicTrace) -> str:
        self.count += 1
        number = int((chunk.start_time_utc - T0).total_seconds() // 10)
        self.held[str(self.count)] = (chunk.sncl.key, number)
        return str(self.count)

    def crash(self, last: int) -> None:
        for number in list(self.held)[-last:]:
            del self.held[number]

    def missing(self, numbers: Sequence[str]) -> list[str]:
        if self.away:
            raise BusError("made up: away")
        return [n for n in numbers if n not in self.held]

    def of(self, key: str) -> list[int]:
        return [number for name, number in self.held.values() if name == key]


class Life:
    """A feed on one file and one bus, which dies at a time and can be started again."""

    def __init__(self, path: Path, clock: VirtualClock, ring: Any) -> None:
        self.path, self.clock, self.ring, self.bus = path, clock, ring, Bus()
        self.wanted = [KKN, EVN]
        self.crashes: dict[float, int] = {}
        """At which second how many of the last records are lost."""
        self.feed: SeedLinkFeed

    def seconds(self) -> float:
        return (self.clock.now() - T0).total_seconds()

    def live(self, until: float) -> None:
        def factory(_server: str) -> Any:
            if self.seconds() >= until:
                raise DiesError
            return RingClient(self.ring)

        def take(chunk: SeismicTrace) -> str:
            if self.seconds() >= until:
                raise DiesError
            number = self.bus.take(chunk)
            for when in [w for w in self.crashes if w <= self.seconds()]:
                self.bus.crash(self.crashes.pop(when))
            return number

        memory = open_memory(self.path, self.clock.now())
        self.feed = SeedLinkFeed(
            "a:1",
            client_factory=factory,
            clock=self.clock,
            chance=lambda: 0.0,
            memory=memory,
            lost=self.bus.missing,
        )
        self.feed.subscribe(self.wanted)
        try:
            with pytest.raises(DiesError):
                self.feed.run(take, max_chunks=None)
        finally:
            memory.close()

    def whole(self) -> None:
        """Every record lies on the bus once, from the first to the last."""
        for key in (KKN.key, EVN.key):
            numbers = sorted(self.bus.of(key))
            assert numbers == list(range(numbers[0], numbers[-1] + 1)), key


@pytest.fixture(autouse=True)
def _no_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seedlink, "addresses_of", lambda host, _port: [host])


@pytest.fixture
def life(tmp_path: Path) -> Life:
    clock = VirtualClock(T0)
    return Life(tmp_path / "feed", clock, _rings(clock, a=[(0, 1e9)])["a:1"])


@pytest.mark.parametrize("lost", [1, 7, 60])
def test_what_the_bus_lost_while_the_feed_was_away_comes_again(life: Life, lost: int) -> None:
    life.live(1000)
    life.bus.crash(lost)
    life.live(2000)
    life.whole()
    assert len(life.ring.asked) == 2, "asked for before the first connection, not after it"
    found = read_life(life.path)
    assert found.lost_later == lost == life.feed.lost_later
    assert all(s is not None and s.gaps == 0 for s in found.streams.values())


@pytest.mark.parametrize("lost", [1, 7, 60])
def test_a_bus_that_crashes_while_the_feed_goes_on_is_noticed(life: Life, lost: int) -> None:
    """The connection to the bus came back by itself, so that no record failed."""
    life.crashes = {1000.0: lost}
    life.live(2000)
    life.whole()
    assert life.feed.lost_later == lost and life.feed.reconnects == 0
    assert sum(life.feed.gaps.values()) == 0


def test_many_are_lost_and_it_goes_back_until_one_is_there(
    life: Life, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "LOST_CHECK_RECORDS", 3)
    life.live(1500)
    life.bus.crash(200)
    life.live(2500)
    life.whole()


def test_what_no_server_has_any_more_is_counted(life: Life) -> None:
    life.live(1000)
    life.ring.keeps = 100.0
    life.bus.crash(60)  # thirty records, five minutes, of each stream
    life.clock.advance(60)
    life.live(2000)
    found = read_life(life.path)
    for key in (KKN.key, EVN.key):
        numbers = sorted(life.bus.of(key))
        gone = len(set(range(numbers[0], numbers[-1])) - set(numbers))
        stream = found.streams[key]
        assert gone > 20 and stream is not None and stream.gaps == 1
        assert stream.missing_s == pytest.approx(10 * gone, abs=1)


def test_a_gap_before_a_record_that_the_bus_still_has_is_counted(life: Life) -> None:
    """The bus crashed and took a few more, and the server goes back to those only."""
    life.ring.keeps = 15.0
    life.crashes = {1000.0: 20}
    life.live(1500)
    for key in (KKN.key, EVN.key):
        numbers = sorted(life.bus.of(key))
        gone = len(set(range(numbers[0], numbers[-1])) - set(numbers))
        assert gone > 5 and life.feed.missing_s[key] == pytest.approx(10 * gone, abs=1)


def test_a_loss_that_is_found_after_a_hole_is_counted_too(life: Life) -> None:
    life.live(1000)
    life.bus.crash(20)
    life.clock.advance(TOO_OLD_S + 3600)
    ring = life.ring
    began = int(life.seconds() // 10)
    ring.content = lambda _until: [
        (10.0 * (n + 1), key, n)
        for n in range(began - 5, began + 200)
        for key in (KKN.key, EVN.key)
    ]
    life.live(life.seconds() + 500)
    found = read_life(life.path)
    assert found.lost_later == 20 and len(found.holes) == 1
    stream = found.streams[KKN.key]
    assert stream is not None and stream.gaps == 2, "the hole, and what was lost before it"


@pytest.mark.parametrize("number", [-630, -145_000_000, 8640], ids=["old", "1980", "tomorrow"])
def test_a_lost_record_with_a_wrong_date_spoils_nothing(life: Life, number: int) -> None:
    ring, content = life.ring, life.ring.content
    ring.content = lambda until: sorted([*content(until), (905.0, KKN.key, number)])
    life.live(920)
    before = dict(life.feed.missing_s)
    life.bus.crash(6)
    life.live(1500)
    real = [n for n in life.bus.of(KKN.key) if 0 <= n < 2000]
    assert sorted(real) == list(range(min(real), max(real) + 1))
    assert life.feed.missing_s[KKN.key] - before.get(KKN.key, 0.0) == pytest.approx(10, abs=1)
    due = life.feed._due[KKN.key]
    assert abs((due - life.clock.now()).total_seconds()) < 60


def test_what_was_lost_of_a_stream_that_is_no_longer_wanted_is_counted(life: Life) -> None:
    life.live(1000)
    life.bus.crash(20)
    life.wanted = [KKN]
    life.live(1500)
    assert life.feed.lost_later == 20
    assert life.feed.missing_s[EVN.key] == pytest.approx(100, abs=2)
    assert life.feed.gaps[KKN.key] == 0


def test_a_bus_that_empties_itself_now_and_then_is_not_filled_for_ever(life: Life) -> None:
    life.crashes = {float(t): 10**9 for t in range(1000, 6000, 200)}
    life.live(6000)
    pauses = [b[0] - a[0] for a, b in pairwise(life.ring.asked)]
    assert max(pauses[-5:]) > 0.7 * LONGEST_PAUSE_S
    assert life.feed._losses > 5, "a few calm minutes do not make it forget"


def test_a_bus_that_loses_all_the_time_does_not_burden_the_server(life: Life) -> None:
    life.crashes = {float(t): 1 for t in range(100, 4000, 10)}
    life.live(4000)
    assert len(life.ring.asked) < 30


def test_a_bus_that_does_not_answer_the_question_stops_the_feed(life: Life) -> None:
    life.live(100)
    life.bus.away = True
    with pytest.raises(BusError):
        life.live(200)

    class Dies(Bus):
        def missing(self, numbers: Sequence[str]) -> list[str]:
            if life.seconds() > 300:
                raise BusError("made up")
            return super().missing(numbers)

    held = life.bus.held
    life.bus = Dies()
    life.bus.held, life.bus.count = held, len(held)
    with pytest.raises(BusError):
        life.live(1000)
    assert life.seconds() < 300 + 3 * LOST_CHECK_S
    assert life.feed.reconnects == 0, "and a server is not blamed for it"


def test_a_file_from_before_there_were_numbers_still_serves(life: Life) -> None:
    life.live(500)
    with sqlite3.connect(life.path) as db:
        db.execute("DROP TABLE receipt")
        db.execute("DELETE FROM fact WHERE name = 'lost_later'")
    db.close()
    assert read_life(life.path).lost_later == 0
    life.live(1000)
    life.whole()


def test_no_number_is_kept_for_a_record_that_is_forgotten(
    life: Life, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "REMEMBERED", 20)
    life.live(1000)
    assert len(life.feed._receipts) == 40, "nor in memory"
    memory = open_memory(life.path, life.clock.now() + timedelta(seconds=1))
    assert memory.recalled is not None and len(memory.recalled.receipts) == 40
    memory.close()
    with sqlite3.connect(life.path) as db:
        assert db.execute("SELECT count(*) FROM receipt").fetchone() == (40,)
    db.close()
