"""The live feed's file: what a restart of the program gets back, and what is refused.

The servers are made up (`Ring` in test_seedlink.py); a "restart" is a new feed and a new
`FeedMemory` on the same file, after the old ones were dropped without a word.
"""

from __future__ import annotations

import dis
import shutil
import sqlite3
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.feed_memory import (
    BEAT_S,
    FeedMemory,
    FeedMemoryError,
    StreamMemory,
    read_life,
    set_aside,
)
from serac.adapters.seismic.seedlink import SeedLinkClientLike, SeedLinkFeed
from serac.cli_stream import app
from serac.domain.seismic import SeismicTrace, Sncl
from serac.ports.clock import VirtualClock

T0 = datetime(2026, 1, 1, tzinfo=UTC)
KKN = Sncl(network="NK", station="KKN", location="", channel="BHZ")
EVN = Sncl(network="IO", station="EVN", location="", channel="BHZ")
KEYS = [KKN.key, EVN.key]


class DiesError(BaseException):
    """The program is killed. Not an Exception, so that nothing in the feed catches it."""


def open_memory(path: Path, now: datetime, **other: Any) -> FeedMemory:
    asked: dict[str, Any] = {"servers": ["a:1"], "streams": KEYS} | other
    return FeedMemory(path, now=now, **asked)


class Program:
    """A program that is killed and started again on one file, and all it handed over."""

    def __init__(self, path: Path, clock: VirtualClock, rings: dict[str, Any]) -> None:
        self.path, self.clock, self.rings = path, clock, rings
        self.got: dict[str, list[int]] = {key: [] for key in KEYS}
        self.feed: SeedLinkFeed

    def live(self, until: float, *, dies_before_noting: bool = False) -> None:
        def seconds() -> float:
            return (self.clock.now() - T0).total_seconds()

        def factory(server: str) -> SeedLinkClientLike:
            from tests.unit.adapters.seismic.test_seedlink import RingClient

            if seconds() >= until:
                raise DiesError
            return RingClient(self.rings[server])

        memory = open_memory(self.path, self.clock.now(), servers=list(self.rings))
        self.feed = SeedLinkFeed(
            ",".join(self.rings),
            client_factory=factory,
            clock=self.clock,
            chance=lambda: 0.0,
            memory=memory,
        )
        self.feed.subscribe([KKN, EVN])

        def keep(chunk: SeismicTrace) -> None:
            if seconds() >= until and not dies_before_noting:
                raise DiesError
            number = int((chunk.start_time_utc - T0).total_seconds() // 10)
            self.got[chunk.sncl.key].append(number)
            if seconds() >= until:
                raise DiesError

        try:
            with pytest.raises(DiesError):
                self.feed.run(keep, max_chunks=None)
        finally:
            memory.close()  # no `now`: the file is left as a killed program leaves it


def _rings(clock: VirtualClock, **up: Any) -> dict[str, Any]:
    from tests.unit.adapters.seismic.test_seedlink import Ring

    return {f"{name}:1": Ring(clock, stretches) for name, stretches in up.items()}


def test_after_a_restart_every_record_comes_once(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 10_000)]))
    program.live(1000)
    clock.advance(1500)
    program.live(3000)
    clock.advance(700)
    program.live(5000)
    for key in KEYS:
        assert program.got[key] == list(range(len(program.got[key])))
        assert len(program.got[key]) >= 499
    assert not program.feed.gaps
    assert program.rings["a:1"].asked[1][1][("NK", "KKN")] < 1000, "from before the crash"
    with_numbers = program.rings["a:1"].after[1]
    assert with_numbers == {("NK", "KKN"): 7}, "for a server that refuses to be asked by time"


def test_without_the_file_a_restart_forgets(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    rings = _rings(clock, a=[(0, 10_000)])
    program = Program(tmp_path / "feed", clock, rings)
    program.live(1000)
    clock.advance(1500)
    Program(tmp_path / "another", clock, rings).live(3000)
    assert rings["a:1"].asked[1][1] == {}


def test_a_program_that_dies_with_a_record_in_its_hands_gets_only_that_one_twice(
    tmp_path: Path,
) -> None:
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 10_000)]))
    program.live(1000, dies_before_noting=True)
    program.live(2000)
    everything = [n for key in KEYS for n in program.got[key]]
    assert len(everything) - len({(k, n) for k in KEYS for n in program.got[k]}) == 1
    for key in KEYS:
        assert sorted(set(program.got[key])) == list(range(max(program.got[key]) + 1))


def test_a_loss_over_a_restart_is_counted_and_the_count_survives(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    rings = _rings(clock, a=[(0, 20_000)])
    rings["a:1"].keeps = 500.0
    program = Program(tmp_path / "feed", clock, rings)
    program.live(1000)
    clock.advance(3000)
    program.live(5000)
    lost = len(set(range(max(program.got[KKN.key]))) - set(program.got[KKN.key]))
    assert lost > 200
    for _ in range(2):
        stream = read_life(tmp_path / "feed").streams[KKN.key]
        assert stream is not None and stream.gaps == 1
        assert stream.missing_s == pytest.approx(10 * lost)
        clock.advance(100)
        program.live((clock.now() - T0).total_seconds() + 500)
    assert program.feed.status().gaps[KKN.key] == 1


def test_a_restart_during_a_switch_to_the_second_server(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 1001)], b=[(0, 20_000)]))
    program.live(3000)
    assert program.feed.server == "b:1"
    clock.advance(500)
    program.live(6000)
    for key in KEYS:
        assert (
            program.got[key] == list(range(len(program.got[key]))) and len(program.got[key]) > 590
        )


def test_the_numbering_of_records_goes_on(tmp_path: Path) -> None:
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 10_000)]))
    program.live(1000)
    program.live(2000)
    stream = read_life(tmp_path / "feed").streams[KKN.key]
    assert stream is not None and stream.records == len(program.got[KKN.key])


def test_it_keeps_no_more_records_than_the_feed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "REMEMBERED", 20)
    clock = VirtualClock(T0)
    program = Program(tmp_path / "feed", clock, _rings(clock, a=[(0, 10_000)]))
    program.live(1000)
    memory = open_memory(tmp_path / "feed", clock.now())
    old = memory.recalled
    memory.close()
    assert old is not None and {len(s.marks) for s in old.streams.values()} == {20}
    assert old.forgotten is not None and old.forgotten == program.feed._forgotten


# ---------------------------------------------------------------- the file


def noted(memory: FeedMemory, number: int) -> None:
    end = T0 + timedelta(seconds=10 * (number + 1))
    stream = StreamMemory(arrived=end, first=T0, due=end, records=number + 1)
    memory.note(KKN.key, stream, number.to_bytes(8, "big"), end, reached=("a:1", end))


def test_a_file_cut_anywhere_is_whole_and_holds_what_came_before(tmp_path: Path) -> None:
    """A crash leaves the write-ahead log at any length. The last whole record counts."""
    memory = open_memory(tmp_path / "feed", T0)
    for number in range(8):
        noted(memory, number)
    crash = tmp_path / "crash"
    crash.mkdir()
    wal = (tmp_path / "feed-wal").read_bytes()
    seen = []
    for length in [*range(0, len(wal), 1021), len(wal)]:
        for old in crash.iterdir():
            old.unlink()
        shutil.copy(tmp_path / "feed", crash / "feed")
        (crash / "feed-wal").write_bytes(wal[:length])
        again = open_memory(crash / "feed", T0 + timedelta(minutes=5))
        old_streams = again.recalled.streams if again.recalled else {}
        again.close()
        stream = old_streams.get(KKN.key)
        records = stream.records if stream else 0
        assert len(stream.marks if stream else {}) == records, "all of a record or nothing"
        seen.append(records)
    memory.close()
    assert seen == sorted(seen) and seen[0] == 0 and seen[-1] == 8 and len(set(seen)) == 9


def test_a_program_that_is_killed_leaves_a_whole_file(tmp_path: Path) -> None:
    code = """
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from serac.adapters.seismic.feed_memory import FeedMemory, StreamMemory
T0 = datetime(2026, 1, 1, tzinfo=UTC)
memory = FeedMemory(Path(sys.argv[1]), servers=["a:1"], streams=["S"], now=T0)
for n in range(10**9):
    end = T0 + timedelta(seconds=n + 1)
    memory.note("S", StreamMemory(arrived=end, due=end, records=n + 1), n.to_bytes(8, "big"), end)
    print(n, flush=True)
"""
    path = tmp_path / "feed"
    child = subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE)
    assert child.stdout is not None
    for line in child.stdout:
        if int(line) >= 300:
            break
    child.kill()
    written = [int(x) for x in child.stdout.read().split()]
    child.wait()
    child.stdout.close()
    last = max([300, *written[:-1]])  # the last line may be cut
    with FeedMemoryContext(path) as memory:
        assert memory.recalled is not None
        stream = memory.recalled.streams["S"]
        assert stream.records >= last + 1 and len(stream.marks) == stream.records


LOOKS_FOR_SIGNALS = ("RESUME", "CALL", "CALL_FUNCTION_EX", "JUMP_BACKWARD")
"""After these instructions Python runs the handler of a signal that has come, and nowhere else."""


def test_a_stop_at_any_step_leaves_a_file_that_can_say_that_the_feed_ended(tmp_path: Path) -> None:
    """Gap 337. Python raises the `SystemExit` of a stop after a call, at the beginning of a
    function or at a turn of a loop. Here it is raised at each such place of a record and a sign
    of life in turn, also in the library that both use."""

    def stopped_at(step: int, path: Path) -> bool:
        """False if there are fewer steps than that."""
        left = step
        before: dict[Any, str] = {}

        def trace(frame: Any, event: str, _arg: object) -> Any:
            nonlocal left
            frame.f_trace_opcodes, frame.f_trace_lines = True, False
            if event == "opcode":
                last = before.get(frame)
                before[frame] = dis.opname[frame.f_code.co_code[frame.f_lasti]]
                left -= last in LOOKS_FOR_SIGNALS
                if left == 0:
                    raise DiesError
            return trace

        memory = open_memory(path, T0)
        sys._getframe().f_trace_opcodes = True  # else Python 3.12 gives no opcodes at all
        try:
            sys.settrace(trace)
            try:
                noted(memory, 1)
                memory.beat(T0, connected=True, server="a:1", last_error=None)
            finally:
                sys.settrace(None)
        except DiesError:
            pass
        assert memory._write.acquire(timeout=1), f"step {step}: the lock is not free"
        memory._write.release()
        memory.close(T0 + timedelta(seconds=1))
        assert read_life(path).ended == T0 + timedelta(seconds=1), f"step {step}"
        return left <= 0

    was = sys.gettrace()
    try:
        steps = next(n for n in range(1, 1000) if not stopped_at(n, tmp_path / f"{n}.sqlite"))
    finally:
        sys.settrace(was)
    assert steps > 30


class FeedMemoryContext:
    def __init__(self, path: Path) -> None:
        now = T0 + timedelta(hours=1)
        self.memory = FeedMemory(path, servers=["a:1"], streams=["S"], now=now)

    def __enter__(self) -> FeedMemory:
        return self.memory

    def __exit__(self, *_: object) -> None:
        self.memory.close()


def other_version(path: Path) -> None:
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version = 2")


def another_program(path: Path) -> None:
    path.unlink()
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE cookies (a)")


def text(path: Path) -> None:
    path.write_text("not a database, but long enough to be read as one\n" * 100)


def damaged(path: Path) -> None:
    data = bytearray(path.read_bytes())
    for page in range(1, len(data) // 4096):
        data[page * 4096 : page * 4096 + 200] = b"\xff" * 200
    path.write_bytes(data)


@pytest.mark.parametrize(
    ("spoil", "why"),
    [
        (other_version, "another version"),
        (another_program, "not a file of serac"),
        (text, "not a file of serac"),
        (damaged, "damaged"),
    ],
)
def test_a_foreign_or_damaged_file_is_refused_and_left_as_it_is(
    tmp_path: Path, spoil: Callable[[Path], None], why: str
) -> None:
    path = tmp_path / "feed"
    memory = open_memory(path, T0)
    noted(memory, 0)
    memory.close()
    spoil(path)
    before = path.read_bytes()
    with pytest.raises(FeedMemoryError, match=why):
        open_memory(path, T0)
    if spoil is not damaged:  # it can still be asked for its kind
        with pytest.raises(FeedMemoryError, match=why):
            read_life(path)
    assert path.read_bytes() == before
    aside = set_aside(path, T0)
    assert aside is not None and aside.read_bytes() == before
    fresh = open_memory(path, T0)
    assert fresh.recalled is None
    fresh.close()


def test_a_file_for_other_servers_or_streams_or_from_the_future_is_refused(
    tmp_path: Path,
) -> None:
    path = tmp_path / "feed"
    memory = open_memory(path, T0)
    noted(memory, 0)
    with pytest.raises(FeedMemoryError, match="another program"):
        open_memory(path, T0)
    with pytest.raises(FeedMemoryError, match="another program"):
        set_aside(path, T0)
    memory.close()
    with pytest.raises(FeedMemoryError, match="other servers or streams: server a:1, server b:1"):
        open_memory(path, T0, servers=["b:1"])
    with pytest.raises(FeedMemoryError, match=r"other servers or streams: stream IO.EVN..BHZ"):
        open_memory(path, T0, streams=[KKN.key])
    with pytest.raises(FeedMemoryError, match="a clock is wrong"):
        open_memory(path, T0 - timedelta(hours=1))
    memory = open_memory(path, T0 + timedelta(hours=1))
    assert memory.recalled is not None and memory.recalled.streams[KKN.key].records == 1
    memory.close()


def test_a_feed_that_cannot_write_its_file_stops_and_says_so(tmp_path: Path) -> None:
    from tests.unit.adapters.seismic.test_seedlink import RingClient

    clock = VirtualClock(T0)
    ring = _rings(clock, a=[(0, 1000)])["a:1"]
    memory = open_memory(tmp_path / "feed", T0)
    feed = SeedLinkFeed("a:1", client_factory=lambda _s: RingClient(ring), memory=memory)
    feed._clock = clock
    feed.subscribe([KKN, EVN])

    def no_disk(_chunk: SeismicTrace) -> None:
        memory._db.execute("PRAGMA query_only = ON")

    with pytest.raises(FeedMemoryError, match="cannot be written"):
        feed.run(no_disk, max_chunks=None)
    memory.close()


def test_a_clock_that_was_ahead_for_a_while_does_not_spoil_the_file(tmp_path: Path) -> None:
    path, now = tmp_path / "feed", datetime.now(tz=UTC)
    memory = open_memory(path, now)
    ahead = now + timedelta(days=365)
    memory.note(EVN.key, StreamMemory(arrived=ahead, due=now, records=1), b"e", now)
    memory.note(KKN.key, StreamMemory(arrived=now, due=now, records=1), b"k", now)
    memory.beat(now, connected=True, server="a:1", last_error=None)
    code, said = ask(path)
    assert code == 0 and "alive" in said
    memory.close()
    memory = open_memory(path, now + timedelta(hours=1))
    assert memory.recalled is not None and memory.recalled.streams[EVN.key].arrived == now
    memory.close()


def test_only_the_numbers_of_the_server_in_use_are_kept(tmp_path: Path) -> None:
    memory = open_memory(tmp_path / "feed", T0)
    stream = StreamMemory(arrived=T0, due=T0, records=1)
    memory.note(KKN.key, stream, b"1", T0, number=("a:1", "NK", "KKN", 5))
    memory.note(KKN.key, stream, b"2", T0, number=("b:1", "NK", "KKN", 9))
    memory.close()
    memory = open_memory(tmp_path / "feed", T0)
    assert memory.recalled is not None
    assert memory.recalled.numbers == {"b:1": {("NK", "KKN"): 9}}
    memory.close()


def test_a_crash_while_a_file_is_set_aside_leaves_no_half_of_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    memory = open_memory(tmp_path / "live", T0)
    noted(memory, 0)
    for end in ("", "-wal"):
        shutil.copy(tmp_path / f"live{end}", tmp_path / f"feed{end}")
    memory.close()
    plain, done = Path.rename, []

    def once(self: Path, target: Path) -> Path:
        if done:
            raise DiesError
        done.append(self)
        return plain(self, target)

    monkeypatch.setattr(Path, "rename", once)
    with pytest.raises(DiesError):
        set_aside(tmp_path / "feed", T0)
    assert not (tmp_path / "feed").exists() and done == [tmp_path / "feed"]
    fresh = open_memory(tmp_path / "feed", T0)
    assert fresh.recalled is None
    fresh.close()
    again = open_memory(tmp_path / "feed", T0 + timedelta(minutes=1))
    assert again.recalled is not None and not again.recalled.streams
    again.close()


# ---------------------------------------------------------------- the command


def ask(path: Path, *options: str) -> tuple[int, str]:
    result = CliRunner().invoke(app, ["feed-status", str(path), *options])
    return result.exit_code, result.output


def test_the_operator_learns_whether_the_feed_lives(tmp_path: Path) -> None:
    path, now = tmp_path / "feed", datetime.now(tz=UTC)
    assert ask(path)[0] == 5 and not path.exists(), "asking makes no file"
    began = now - timedelta(seconds=1000)
    memory = open_memory(path, began)
    memory.beat(now, connected=True, server="a:1", last_error="a:1: reset")
    code, said = ask(path)
    assert code == 3 and "ALIVE, BUT NOTHING COMES" in said and "a:1: reset" in said
    assert "no new record since: " + f"{began:%Y-%m-%dT%H:%M:%SZ}" in said
    assert ask(path, "--quiet-after", "2000")[0] == 0
    stream = StreamMemory(arrived=now, due=now, records=1, gaps=2, missing_s=61.0)
    memory.note(KKN.key, stream, b"m", now)
    code, said = ask(path)
    assert code == 0 and said.startswith("alive\n")
    assert "2 gaps (61 s)" in said and f"{EVN.key}: last record never" in said

    memory.beat(now - timedelta(seconds=4 * BEAT_S), connected=True, server="a:1", last_error=None)
    code, said = ask(path)
    assert code == 4 and "NOT ALIVE" in said and "not connected" in said
    busy = now - timedelta(seconds=4 * BEAT_S)
    memory.beat(now, connected=True, server="a:1", last_error=None, handing_since=busy)
    code, said = ask(path)
    assert code == 4 and "HANGS on one record since" in said
    memory.beat(now, connected=True, server="a:1", last_error=None)
    memory.close(now)
    code, said = ask(path)
    assert code == 4 and "STOPPED at" in said

    memory = open_memory(path, now)
    memory.beat(now + timedelta(hours=1), connected=True, server="a:1", last_error=None)
    code, said = ask(path)
    assert code == 5 and "still to come" in said
    memory.close()


def test_signs_of_life_are_written_while_the_feed_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(seedlink, "BEAT_S", 0.01)
    clock = VirtualClock(T0)
    memory = open_memory(tmp_path / "feed", T0)
    beats: list[str] = []
    plain = memory.beat

    def count(now: datetime, **facts: Any) -> None:
        plain(now, **facts)
        beats.append(facts["server"])

    monkeypatch.setattr(memory, "beat", count)

    class Waits:
        on_data: Any = None

        def select_stream(self, *_: object) -> None: ...
        def go_on(self, *_: object) -> None: ...
        def close(self) -> None: ...

        def run(self) -> None:
            while len(beats) < 5:
                pass
            feed.close()

    feed = SeedLinkFeed("a:1", client_factory=lambda _s: Waits(), clock=clock, memory=memory)  # type: ignore[arg-type, return-value]
    feed.subscribe([KKN])
    assert feed.run(lambda _c: None, max_chunks=None) == 0
    assert len(beats) >= 5
    memory.close(clock.now())


def test_the_command_refuses_and_begins_anew_only_when_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.streaming.seedlink_ingestor import IngestSummary, SeedLinkIngestor

    monkeypatch.setattr(SeedLinkIngestor, "run", lambda *_a, **_k: IngestSummary(0, ()))
    path = tmp_path / "feed"
    text_file = b"something else, of somebody else"
    path.write_bytes(text_file)
    command = ["run", "seedlink", "--stream", KKN.key, "--server", "a:1", "--state", str(path)]
    result = CliRunner().invoke(app, command)
    assert result.exit_code == 5 and "REFUSED, nothing is listening" in result.output
    assert path.read_bytes() == text_file
    result = CliRunner().invoke(app, [*command, "--start-anew"])
    assert result.exit_code == 0, result.output
    assert "will not be asked for" in result.output
    (aside,) = tmp_path.glob("feed.*.old")
    assert aside.read_bytes() == text_file
    result = CliRunner().invoke(app, command)
    assert result.exit_code == 0, result.output
    assert "goes on; the last sign of life" in result.output
    result = CliRunner().invoke(app, command[:-2])
    assert "a restart will not ask for what it missed" in result.output
