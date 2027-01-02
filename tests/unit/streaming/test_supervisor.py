"""The feed's supervisor: on made-up feeds, clocks and disks, and once with real programs.

What the supervisor must never do is stand still without `feed-status` saying so. So most tests end
by asking that command, as a watcher would.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from serac import cli_stream
from serac.adapters.seismic.feed_memory import FeedMemory
from serac.adapters.seismic.feed_numbers import (
    BEAT_S,
    CLOCK_WAIT_S,
    ENOUGH_DISK,
    LONGEST_PAUSE_S,
    NO_BEAT_S,
    STUCK_S,
    TRIES,
)
from serac.cli_stream import app
from serac.streaming import supervisor as module
from serac.streaming.supervisor import (
    BLOCKED,
    GAVE_UP,
    REFUSED,
    Supervisor,
    note_path,
    read_note,
    tell_host,
)

PROGRAM = Path(__file__).with_name("feed_program.py")


class World:
    """Made-up time, disk and feeds. `lives` says for each start what the feed does."""

    def __init__(self, folder: Path, lives: list[Callable[[World, FakeFeed], int | None]]) -> None:
        self.state = folder / "feed"
        self.lives = lives
        self.seconds = 0.0  # steady
        self.wall = datetime.now(tz=UTC)
        self.trouble: Callable[[float], str | None] = lambda _t: None
        self.until = 1e6
        self.said: list[str] = []
        self.started: list[float] = []
        self.despite: list[bool] = []
        self.feeds: list[FakeFeed] = []
        self.supervisor = Supervisor(
            self.state,
            self.start,
            obstacle=lambda: self.trouble(self.seconds),
            say=self.said.append,
            wait=self.wait,
            steady=lambda: self.seconds,
            now=lambda: self.wall,
        )

    def wait(self, seconds: float) -> bool:
        self.pass_time(seconds)
        return self.seconds >= self.until

    def pass_time(self, seconds: float) -> None:
        self.seconds += seconds
        self.wall += timedelta(seconds=seconds)

    def start(self, despite_clock: bool) -> FakeFeed:
        self.started.append(self.seconds)
        self.despite.append(despite_clock)
        life = self.lives[min(len(self.started), len(self.lives)) - 1]
        self.feeds.append(FakeFeed(self, life))
        return self.feeds[-1]

    def status(self) -> tuple[int, str]:
        """What a watcher is told at this world's time."""

        class Clock(datetime):
            @classmethod
            def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
                return self.wall

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(cli_stream, "datetime", Clock)
            result = CliRunner().invoke(app, ["feed-status", str(self.state)])
        return result.exit_code, result.output


class FakeFeed:
    pid = 4711

    def __init__(self, world: World, life: Callable[[World, FakeFeed], int | None]) -> None:
        self.world, self.life = world, life
        self.born = world.seconds
        self.memory: FeedMemory | None = None
        self.code: int | None = None
        self.killed = False

    @property
    def age(self) -> float:
        return self.world.seconds - self.born

    def beat(self, *, turned: bool = True, handing: datetime | None = None) -> None:
        world = self.world
        if self.memory is None:
            self.memory = FeedMemory(
                world.state,
                servers=["a:1"],
                streams=["S"],
                now=world.wall,
                despite_clock=world.despite[-1],
            )
            self.turned = world.wall
        if turned:
            self.turned = world.wall
        self.memory.beat(
            world.wall,
            connected=True,
            server="a:1",
            last_error=None,
            turned=self.turned,
            handing_since=handing,
        )

    def poll(self) -> int | None:
        if self.code is None:
            self.code = self.life(self.world, self)
        if self.code is not None and self.memory is not None:
            self.memory.close()
            self.memory = None
        return self.code

    def terminate(self) -> None:
        self.code = 0

    def kill(self) -> None:
        self.killed = True
        self.code = -9


def well(_world: World, feed: FakeFeed) -> None:
    feed.beat()


def dies_at_once(_world: World, _feed: FakeFeed) -> int:
    return 1


def lives_for(seconds: float, code: int = 1) -> Callable[[World, FakeFeed], int | None]:
    def life(_world: World, feed: FakeFeed) -> int | None:
        feed.beat()
        return code if feed.age >= seconds else None

    return life


def test_it_waits_longer_from_start_to_start_and_gives_up_loudly(tmp_path: Path) -> None:
    world = World(tmp_path, [dies_at_once])
    assert world.supervisor.run() == GAVE_UP
    assert len(world.started) == TRIES
    pauses = [b - a for a, b in zip(world.started, world.started[1:], strict=False)]
    assert pauses[:4] == [5, 10, 20, 40] and pauses[-1] == LONGEST_PAUSE_S
    assert 2 * 3600 < world.seconds < 4 * 3600, "the page says about three hours"
    assert "GIVES UP" in world.said[-1] and "exit code 1" in world.said[-1]
    code, said = world.status()
    assert code == GAVE_UP, said
    world.pass_time(30 * 86_400)
    assert world.status()[0] == GAVE_UP, "a month later it still needs a person"


def test_a_feed_that_ran_well_for_a_while_starts_the_count_anew(tmp_path: Path) -> None:
    world = World(tmp_path, [lives_for(700)])
    world.until = 100 * 700
    assert world.supervisor.run() == 0
    assert len(world.started) > TRIES and world.supervisor.failures <= 1


def test_a_full_disk_is_waited_for_and_never_given_up(tmp_path: Path) -> None:
    """On 1 January 2027 a measurement stopped for a moment's full disk and stayed down."""
    world = World(tmp_path, [lives_for(50, BLOCKED), well])
    days = 86_400.0
    world.trouble = lambda t: "the disk is full" if 40 <= t < days else None
    world.until = days + 300
    while_full: list[int] = []
    plain = world.wait

    def wait(seconds: float) -> bool:
        if 200 < world.seconds < 300:
            while_full.append(world.status()[0])
        return plain(seconds)

    world.supervisor._wait = wait
    assert world.supervisor.run() == 0
    assert set(while_full) == {4}, "a watcher sees it all the time"
    assert days <= world.started[1] <= days + 10, "and it goes on by itself within ten seconds"
    told = [s for s in world.said if "waits: the disk is full" in s]
    assert days / 600 - 2 < len(told) < days / 600 + 2, "said again every ten minutes"
    assert world.supervisor.failures == 0


def test_an_ending_that_may_pass_never_uses_up_the_limit(tmp_path: Path) -> None:
    """The bus refuses records but answers a greeting: the looks beforehand see nothing."""
    world = World(tmp_path, [lambda _w, _f: BLOCKED])
    world.until = 3 * 86_400
    assert world.supervisor.run() == 0
    assert len(world.started) > 3 * TRIES
    assert world.started[-1] - world.started[-2] == LONGEST_PAUSE_S


def test_a_foreign_state_file_needs_a_person_at_once(tmp_path: Path) -> None:
    world = World(tmp_path, [lambda _w, _f: REFUSED])
    assert world.supervisor.run() == GAVE_UP and len(world.started) == 1
    assert world.status()[0] == GAVE_UP


def silent(_world: World, feed: FakeFeed) -> None:
    if feed.age < 30:
        feed.beat()


def stuck(_world: World, feed: FakeFeed) -> None:
    feed.beat(turned=feed.age < 30)


def holds_a_record(world: World, feed: FakeFeed) -> None:
    feed.beat(handing=world.wall - timedelta(seconds=feed.age))


@pytest.mark.parametrize(
    ("life", "after", "why"),
    [
        (silent, NO_BEAT_S, "no sign of life"),
        (stuck, STUCK_S, "hangs in its own code"),
        (holds_a_record, NO_BEAT_S, "hangs on one record"),
    ],
)
def test_a_feed_that_hangs_is_ended_and_started_again(
    tmp_path: Path, life: Callable[[World, FakeFeed], None], after: float, why: str
) -> None:
    world = World(tmp_path, [life, well])
    world.until = after + 200
    assert world.supervisor.run() == 0
    assert after < world.started[1] <= after + 60
    assert any(why in s for s in world.said)


def test_a_feed_that_hangs_at_every_start_is_given_up(tmp_path: Path) -> None:
    """It lives for 15 minutes each time. That is no good run."""
    world = World(tmp_path, [stuck])
    world.until = 20 * 3600
    assert world.supervisor.run() == GAVE_UP and len(world.started) == TRIES
    world.feeds[-1].poll()
    world.pass_time(600)
    code, said = world.status()
    assert code == GAVE_UP and "a person has to look" in said


@pytest.mark.parametrize("jump", [-86_400 * 3.0, -3600.0, 3600.0, 86_400 * 3.0])
def test_a_clock_that_jumps_does_not_look_like_a_hang(tmp_path: Path, jump: float) -> None:
    done: list[bool] = []

    def life(world: World, feed: FakeFeed) -> None:
        if feed.age >= 500 and not done:
            done.append(True)
            world.wall += timedelta(seconds=jump)
        if int(feed.age) % int(BEAT_S) == 0:
            feed.beat()

    world = World(tmp_path, [life])
    world.until = 2000
    assert world.supervisor.run() == 0
    assert done and len(world.started) == 1


def test_a_computer_that_slept_does_not_look_like_a_hang(tmp_path: Path) -> None:
    """On a steady clock that goes on in sleep. The feed beats once it is awake, but later."""
    world = World(tmp_path, [well])
    slept: list[float] = []

    def life(_world: World, feed: FakeFeed) -> None:
        if feed.age < 500 or feed.age > 8 * 3600 + 530:
            feed.beat()
        elif not slept:
            slept.append(feed.age)
            world.pass_time(8 * 3600)

    world.lives = [life]
    world.until = 9 * 3600
    assert world.supervisor.run() == 0 and len(world.started) == 1


def test_a_state_from_the_future_is_used_after_an_hour(tmp_path: Path) -> None:
    world = World(tmp_path, [well])
    ahead = world.wall + timedelta(days=365)
    memory = FeedMemory(world.state, servers=["a:1"], streams=["S"], now=ahead)
    memory.beat(ahead, connected=True, server="a:1", last_error=None)
    memory.close()
    assert world.status()[0] == 5
    world.until = CLOCK_WAIT_S + 300
    assert world.supervisor.run() == 0
    assert CLOCK_WAIT_S <= world.started[0] <= CLOCK_WAIT_S + 20 and world.despite == [True]
    memory = FeedMemory(world.state, servers=["a:1"], streams=["S"], now=world.wall)
    memory.close()


def test_a_clock_that_is_put_right_loses_nothing(tmp_path: Path) -> None:
    world = World(tmp_path, [well])
    FeedMemory(world.state, servers=["a:1"], streams=["S"], now=world.wall).close()
    world.wall -= timedelta(days=30)
    plain = world.wait

    def wait(seconds: float) -> bool:
        if 300 <= world.seconds < 305 and world.wall.timestamp() < time.time() - 86_400:
            world.wall += timedelta(days=30)
        return plain(seconds)

    world.supervisor._wait = wait
    world.until = 1000
    assert world.supervisor.run() == 0
    assert 300 <= world.started[0] <= 320 and world.despite == [False]


def test_a_watcher_learns_that_the_supervisor_is_gone(tmp_path: Path) -> None:
    world = World(tmp_path, [well])
    world.until = 100
    plain_end = world.supervisor._end
    world.supervisor._end = lambda _child: None  # type: ignore[method-assign]
    world.supervisor.run()
    feed = world.feeds[0]
    feed.beat()
    code, said = world.status()
    assert code == 7 and "NOBODY WOULD START IT AGAIN" in said
    plain_end(feed)

    note_path(world.state).write_text("")  # as a power cut may leave it
    note = read_note(world.state)
    assert note is not None and not note.fresh(world.wall)
    feed.code = None
    feed.beat()
    assert world.status()[0] == 7
    feed.terminate()
    feed.poll()


def test_a_note_that_cannot_be_written_stops_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(tmp_path, [well])
    world.until = 1000

    def full(*_: object, **__: object) -> int:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", full)
    assert world.supervisor.run() == 0
    assert len([s for s in world.said if "cannot write" in s]) == 1


def test_a_feed_that_cannot_be_started_is_a_failure(tmp_path: Path) -> None:
    world = World(tmp_path, [well])

    def no_process(_despite: bool) -> FakeFeed:
        raise BlockingIOError(35, "Resource temporarily unavailable")

    world.supervisor._start = no_process
    assert world.supervisor.run() == GAVE_UP
    assert "could not be started" in world.said[-1]


def test_the_look_at_the_disk_and_the_bus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    state = tmp_path / "new" / "feed"
    usage = SimpleNamespace(free=ENOUGH_DISK - 1)
    monkeypatch.setattr(cli_stream.shutil, "disk_usage", lambda _p: usage)
    assert "disk is full" in str(cli_stream._obstacle(state, "in_memory"))
    usage.free = ENOUGH_DISK
    assert cli_stream._obstacle(state, "in_memory") is None
    import redis

    def refuses(*_: object, **__: object) -> None:
        raise redis.ConnectionError("no")

    monkeypatch.setattr(redis.Redis, "ping", refuses)
    assert "bus does not answer" in str(cli_stream._obstacle(state, "redis"))


def test_systemd_hears_that_it_lives(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket
    import tempfile

    tell_host("WATCHDOG=1")  # nobody asked: nothing happens
    with (
        tempfile.TemporaryDirectory(dir="/tmp") as short,
        socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as host,
    ):
        host.bind(f"{short}/s")
        host.settimeout(5)
        monkeypatch.setenv("NOTIFY_SOCKET", f"{short}/s")
        world = World(tmp_path, [well])
        world.until = 20
        world.supervisor.run()
        assert host.recv(100) == b"READY=1" and host.recv(100) == b"WATCHDOG=1"


# ---------------------------------------------------------------- real programs


def test_the_real_programs_exit_codes_reach_the_supervisor(tmp_path: Path) -> None:
    """A thread that reads the supervisor's pipe made Python abort at its end, so each of these
    codes arrived as signal 6, and a cause that passes used up the limit."""
    (tmp_path / "began").write_text(str(float(int(time.time()) - 5)))
    command = [sys.executable, str(PROGRAM), "feed"]
    states = {name: tmp_path / name for name in ("bus-gone", "foreign", "future")}
    states["foreign"].write_text("something else, of somebody else\n" * 200)
    ahead = datetime.now(tz=UTC) + timedelta(days=9)
    FeedMemory(states["future"], servers=["a:1"], streams=["NK.KKN..BHZ"], now=ahead).close()
    codes = {}
    for name, state in states.items():
        (tmp_path / "deaths").write_text("bus-gone:3" if name == "bus-gone" else "")
        with subprocess.Popen(
            [*command, str(state)], stdin=subprocess.PIPE, stderr=subprocess.PIPE
        ) as child:
            codes[name] = child.wait(timeout=60)
    assert codes == {"bus-gone": BLOCKED, "foreign": REFUSED, "future": BLOCKED}


def test_while_the_supervisor_waits_a_fresh_sign_of_life_counts_for_nothing(
    tmp_path: Path,
) -> None:
    """A feed that dies 15 s after each start always leaves one that is fresh."""
    world = World(tmp_path, [lives_for(15)])
    world.until = 400
    seen: dict[str, set[int]] = {}
    plain = world.wait

    def wait(seconds: float) -> bool:
        if note := read_note(world.state):
            seen.setdefault(note.state, set()).add(world.status()[0])
        return plain(seconds)

    world.supervisor._wait = wait
    world.supervisor.run()
    assert seen["pauses"] == {4}


def test_a_bus_that_comes_and_goes_does_not_burden_the_servers(tmp_path: Path) -> None:
    """Each start connects anew. The pause may not begin at 5 s again after each wait."""
    world = World(tmp_path, [lives_for(5, BLOCKED)])
    world.trouble = lambda t: "the bus" if int(t) % 60 >= 40 else None
    world.until = 6 * 3600
    world.supervisor.run()
    assert len(world.started) < 6 * 15


def test_a_file_that_cannot_be_read_now_and_then_hides_no_hang(tmp_path: Path) -> None:
    world = World(tmp_path, [stuck, well])
    plain = world.supervisor._life
    world.supervisor._life = lambda: (  # type: ignore[method-assign]
        None if int(world.seconds) % 300 < 10 else plain()
    )
    world.until = STUCK_S + 300
    world.supervisor.run()
    assert len(world.started) == 2


STAGES = [
    "before-opening:1",
    "after-opening:1",
    "connecting:1",
    "before-publishing:5",
    "after-publishing:5",
    "before-noting:5",
    "half-written:5",
    "after-noting:5",
]
CAN_DOUBLE = ["after-publishing:5", "before-noting:5", "half-written:5"]


@pytest.fixture
def programs() -> Iterator[list[subprocess.Popen[bytes]]]:
    running: list[subprocess.Popen[bytes]] = []
    yield running
    for program in running:
        if program.poll() is None:
            program.kill()
        program.wait()


def _until(what: Callable[[], bool], seconds: float = 60.0) -> None:
    end = time.monotonic() + seconds
    while not what():
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.05)


def test_killed_at_every_stage_nothing_is_lost(
    tmp_path: Path, programs: list[subprocess.Popen[bytes]]
) -> None:
    """Real processes and SIGKILL. At most the one record in hand comes twice."""
    state = tmp_path / "feed"
    (tmp_path / "began").write_text(str(float(int(time.time()) - 5)))
    (tmp_path / "deaths").write_text("\n".join(["after-noting:20", *STAGES]))
    bus = tmp_path / "bus"

    def got() -> list[int]:
        return [int(x) for x in bus.read_text().split()] if bus.exists() else []

    def supervise() -> subprocess.Popen[bytes]:
        log = (tmp_path / "log").open("ab")
        command = [sys.executable, str(PROGRAM), "supervise", str(state)]
        programs.append(subprocess.Popen(command, stdout=log, stderr=log))
        log.close()
        return programs[-1]

    first = supervise()
    # Each death is a new start of Python, 2 to 5 s on a busy computer, one after the other.
    _until(lambda: not (tmp_path / "deaths").read_text(), seconds=240.0)
    newest = max(got())
    _until(lambda: max(got()) > newest + 10)

    # Now the supervisor itself is killed. The feed must not go on without one.
    first.kill()
    first.wait()
    size = 0

    def ended() -> bool:
        nonlocal size
        before, size = size, bus.stat().st_size
        time.sleep(0.5)
        return before == size

    _until(ended)
    second = supervise()
    newest = max(got())
    _until(lambda: max(got()) > newest + 20)
    second.send_signal(signal.SIGTERM)
    assert second.wait(timeout=30) == 0
    note = read_note(state)
    assert note is not None and note.state == "stopped"
    result = CliRunner().invoke(app, ["feed-status", str(state)])
    assert result.exit_code == 4 and "STOPPED at" in result.output

    counts = Counter(got())
    lost = set(range(min(counts), max(counts) + 1)) - set(counts)
    doubled = {number for number, n in counts.items() if n > 1}
    log_text = (tmp_path / "log").read_text()
    assert not lost, log_text[-3000:]
    assert 1 <= len(doubled) <= len(CAN_DOUBLE) + 1, sorted(doubled)
    assert max(counts.values()) == 2
    assert log_text.count("signal 9") == len(STAGES) + 1


def test_a_stop_that_python_swallows_is_told_again() -> None:
    """It came while a dead object was cleared up. The feed went on until it was killed."""
    program = """
import os, signal, time, weakref
from serac import cli_stream
cli_stream.STOP_AGAIN_S = 0.2
cli_stream.stop_in_order(with_parent=False)
class Thing: pass
thing = Thing()
watcher = weakref.ref(thing, lambda _: (os.kill(os.getpid(), signal.SIGTERM), time.sleep(0.01)))
del thing
print("swallowed", flush=True)
try:
    time.sleep(5)
    print("nobody stopped it")
finally:
    cli_stream.ending_in_order()
    time.sleep(0.5)
    print("ended in order")
"""
    done = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, timeout=60, check=False
    )
    assert done.returncode == 0 and "SystemExit" in done.stderr
    assert done.stdout.split("\n")[:2] == ["swallowed", "ended in order"]


STOPPED_WHILE = """
import os, signal, sqlite3, sys, threading, time
from datetime import UTC, datetime
from pathlib import Path
from serac import cli_stream
from serac.adapters.seismic.feed_memory import FeedMemory

def stop(): os.kill(os.getpid(), signal.SIGTERM)
def now(): return datetime.now(tz=UTC)
path = Path(sys.argv[1])
cli_stream.stop_in_order(with_parent=False)
memory = FeedMemory(path, servers=["a"], streams=["b"], now=now())
"""


@pytest.mark.parametrize("when", ["sqlite begins", "it ends"])
def test_a_stop_at_a_bad_moment_is_written_down_all_the_same(tmp_path: Path, when: str) -> None:
    """Gap 337: the feed had ended in order and read as alive, because it was told to stop while
    SQLite began a transaction. Another program that writes makes that moment long here. And a feed
    that ends for another reason is not disturbed by a stop."""
    program = {
        "sqlite begins": """
other = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
other.execute("BEGIN IMMEDIATE")
def meanwhile():
    time.sleep(0.3); stop(); time.sleep(0.2); other.execute("ROLLBACK")
threading.Thread(target=meanwhile).start()
try:
    memory.beat(now(), connected=True, server="a", last_error=None)
    time.sleep(0.5)
    print("nobody stopped it")
finally:
    cli_stream.ending_in_order()
    memory.close(now())
""",
        "it ends": """
cli_stream.ending_in_order()
stop()
memory.close(now())
""",
    }[when]
    state = tmp_path / "feed"
    done = subprocess.run(
        [sys.executable, "-c", STOPPED_WHILE + program, str(state)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0 and not done.stdout, done.stderr
    result = CliRunner().invoke(app, ["feed-status", str(state)])
    assert result.exit_code == 4 and "STOPPED at" in result.output


FULL = {"maxmemory": 100, "used_memory": 130, "maxmemory_policy": "noeviction"}


@pytest.mark.parametrize(
    ("memory", "misconf", "why"),
    [
        (FULL, False, "the bus is full"),
        (FULL | {"maxmemory_policy": "volatile-lru"}, False, "the bus is full"),
        (FULL | {"mem_not_counted_for_evict": 40}, False, None),
        (FULL | {"maxmemory": 0}, False, None),
        (FULL | {"maxmemory_policy": "allkeys-lru"}, False, None),
        ({}, True, "MISCONF Errors writing to the AOF file"),
        ({}, False, None),
        (None, False, None),
    ],
)
def test_a_bus_that_answers_and_takes_nothing_is_waited_for(
    monkeypatch: pytest.MonkeyPatch,
    memory: dict[str, Any] | None,
    misconf: bool,
    why: str | None,
) -> None:
    """A real Redis at its limit answers a PING. Each start on it ended at once, and the pauses
    grew to five minutes, which then also passed after it had room again. It is asked every 10 s."""
    import redis

    class Client:
        def ping(self) -> bool:
            if misconf:  # a real one whose file cannot grow answers a PING so
                raise redis.ResponseError("MISCONF Errors writing to the AOF file: File too large")
            return True

        def info(self, section: str) -> dict[str, Any]:
            if memory is None:
                raise redis.ResponseError("unknown command")
            return memory

        def close(self) -> None: ...

    monkeypatch.setattr(redis.Redis, "from_url", lambda *_args, **_options: Client())
    found = cli_stream._bus_obstacle("redis")
    assert (found is None) if why is None else (found is not None and why in found)


def test_a_second_supervisor_on_one_file_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import fcntl

    monkeypatch.setattr(signal, "signal", lambda *_: None)
    state = tmp_path / "feed"
    with (tmp_path / "feed.supervisor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert cli_stream.supervise_command(["false"], state, lambda: None) == BLOCKED
    assert not note_path(state).exists(), "the first one's note stays"


def test_the_command_refuses_what_it_could_never_run(tmp_path: Path) -> None:
    state = str(tmp_path / "feed")
    for wrong in (["--stream", "no-stream", "--server", "a:1"], ["--stream", "NK.KKN..BHZ"]):
        server = [] if "--server" in wrong else ["--server", "a:notaport"]
        result = CliRunner().invoke(app, ["supervise", *wrong, *server, "--state", state])
        assert result.exit_code in (2, REFUSED), result.output
    assert not os.listdir(tmp_path)


def test_the_numbers_fit_each_other() -> None:
    from serac.adapters.seismic import feed_numbers as n

    assert n.STUCK_S > n.LONGEST_PAUSE_S + n.SILENT_AFTER_S, "a pause is no hang"
    assert n.NO_BEAT_S > 3 * n.BEAT_S and n.CHECK_S < n.BEAT_S
    assert n.GOOD_RUN_S > n.NO_BEAT_S
    assert module.TRIES == n.TRIES
