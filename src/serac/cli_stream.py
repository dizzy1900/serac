"""`serac stream ...` and `serac replay ...`: the real-time lane from the command line.

Exposes:

* `app` — Typer with `run seedlink|detector|cap [--bus in_memory|redis]`, `golden`, and
  `replay`; mount as `serac stream`.
* `replay` — the command function, so `serac.cli` can also mount it at the top level as
  `serac replay` (`app.command("replay")(cli_stream.replay)`).
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import select
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal

import typer

from serac.adapters.bus.in_memory import InMemoryBus
from serac.adapters.seismic.feed_numbers import (
    AHEAD_S,
    CHECK_S,
    ENOUGH_DISK,
    OLD_AFTER_S,
    QUIET_AFTER_S,
    STOP_AGAIN_S,
    STOP_S,
    STREAM_QUIET_AFTER_S,
)
from serac.domain import topics
from serac.domain.life import ChainCondition, ChainState, Link
from serac.domain.seismic import Sncl
from serac.pipelines.replay import ReplayConfig, parse_speed, run_replay
from serac.ports.bus import BusError, MessageBus
from serac.ports.seismic import StationRef
from serac.settings import get_settings
from serac.streaming.cap_stage import build_cap_stage, cap_lane_banner, parse_cap_kind
from serac.streaming.chain import ChainWatch, Plan
from serac.streaming.detector_stub import DetectorStub, DetectorStubConfig
from serac.streaming.golden import (
    DEFAULT_EVENT,
    compute_golden,
    diff_golden,
    golden_path,
    load_golden,
    write_golden,
)
from serac.streaming.life import Teller, feed_speaks
from serac.streaming.life_numbers import BUS_ANSWER_S, GONE_S, LOOK_EVERY_S
from serac.streaming.replay_source import FixtureNotFetchedError
from serac.streaming.stage import DEFAULT_CONSUMER, Stage, StageRunner
from serac.streaming.supervisor import (
    BLOCKED,
    GAVE_UP,
    REFUSED,
    StageSupervisor,
    Supervisor,
    read_note,
    tell_host,
)

if TYPE_CHECKING:
    from serac.streaming.trial import Commands, Disturbance, TrialPlan

BusName = Literal["in_memory", "redis"]

# Exit codes of `feed-status`. 1 is any crash of Python and 2 a wrong command line.
FEED_QUIET, FEED_DEAD, FEED_FILE_UNUSABLE = 3, 4, REFUSED
FEED_NEEDS_A_PERSON, FEED_UNWATCHED, FEED_PARTLY_QUIET = GAVE_UP, 7, 8

# Exit codes of `chain-status`, besides 0, 1 and 2.
CHAIN_PARTLY_BLIND, CHAIN_NOBODY = 3, 4

app = typer.Typer(
    name="stream", help="Real-time lane: run stages, replay, golden.", no_args_is_help=True
)
run_app = typer.Typer(name="run", help="Run one stage against a bus.", no_args_is_help=True)
app.add_typer(run_app, name="run")

BusOption = Annotated[
    str, typer.Option("--bus", help="in_memory (single process) or redis (SERAC_REDIS_URL).")
]
RepoOption = Annotated[Path, typer.Option("--repo", help="Repository root.")]


def _consumer_name(value: str) -> str:
    if not value.strip():
        raise typer.BadParameter("a consumer needs a name")
    return value


ConsumerOption = Annotated[
    str,
    typer.Option(
        "--consumer",
        callback=_consumer_name,
        help=(
            "This process's name in the stage's consumer group. Only one live process may use a "
            "name: a second one with the same name takes the messages the first is still "
            "handling. Keep the name across restarts, so that a restart recovers its own work."
        ),
    ),
]


@app.callback()
def _group() -> None:
    """Real-time seismic lane (Test-only CAP; not an alert system)."""


def _bus(name: str, timeout_s: float | None = None) -> MessageBus:
    if name == "in_memory":
        return InMemoryBus()
    if name == "redis":
        from serac.adapters.bus.redis_streams import RedisStreamsBus

        return RedisStreamsBus.from_url(get_settings().serac_redis_url, timeout_s=timeout_s)
    raise typer.BadParameter(f"unknown bus {name!r}; use in_memory or redis")


def _beat_into(fd: int | None) -> Callable[[], None]:
    """A sign of life for the supervisor: a byte into its pipe, at most one a second."""
    if fd is None:
        return lambda: None
    os.set_blocking(fd, False)
    last = [float("-inf")]

    def beat() -> None:
        if (now := time.monotonic()) - last[0] >= 1.0:
            last[0] = now
            with contextlib.suppress(OSError):  # a full pipe, or no reader any more
                os.write(fd, b".")

    return beat


def _run_stage(
    stage: Stage,
    bus: MessageBus,
    max_seconds: float | None,
    consumer: str = DEFAULT_CONSUMER,
    *,
    supervised: bool = False,
    beat_fd: int | None = None,
) -> None:
    """Run until stopped. Exits 1 when any message was dead-lettered or lost, and says how many,
    and 75 when the bus fails."""
    if supervised:
        stop_in_order(with_parent=True)
    beat = _beat_into(beat_fd)
    beat()
    link: Link = "cap" if stage.input_topic == topics.DETECTIONS else "detector"
    try:
        teller = Teller(bus, link, check=stage.trouble)
        runner = StageRunner(bus, stage, consumer=consumer, teller=teller, beat=beat)
        deadline = None if max_seconds is None else time.monotonic() + max_seconds
        try:
            processed = runner.run_forever(
                should_stop=lambda: deadline is not None and time.monotonic() >= deadline
            )
        except KeyboardInterrupt:
            processed = runner.processed
    except BusError as exc:
        _say(f"serac stream run {link}: STOPS, nothing is listening: {exc}")
        raise typer.Exit(BLOCKED) from exc
    finally:
        if supervised:
            ending_in_order()
        with contextlib.suppress(Exception):  # must not hide why the stage ended
            bus.close()
    typer.echo(f"{stage.name}: processed {processed}, published {runner.published}")
    if runner.dead_lettered:
        typer.secho(
            f"{stage.name}: {runner.dead_lettered} message(s) DEAD-LETTERED; "
            f"see {stage.input_topic}.dead for each one and why",
            fg=typer.colors.RED,
            err=True,
        )
    if runner.lost_unread:
        typer.secho(
            f"{stage.name}: {runner.lost_unread} message(s) LOST: trimmed from "
            f"{stage.input_topic} before this stage read them",
            fg=typer.colors.RED,
            err=True,
        )
    if runner.dead_lettered or runner.lost_unread:
        raise typer.Exit(1)


def _say(text: str) -> None:
    """To the error output, which may be a file on a full disk or a pipe that nobody reads."""
    with contextlib.suppress(OSError):
        typer.echo(text, err=True)


def stop_in_order(*, with_parent: bool) -> None:
    """Let SIGTERM end the program as Ctrl-C does, so that the feed can write that it ended. With
    `with_parent` the end of the standard input does the same: a supervisor that was killed must
    not leave a feed behind that nobody watches and that holds the state file.

    Python swallows an exception that is raised while it clears up a dead object, and so it may
    swallow this one. Until `ending_in_order` is called it is therefore raised again and again."""

    def again(*_: object) -> None:
        raise SystemExit(0)

    def stop(*_: object) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGALRM, again)
        signal.setitimer(signal.ITIMER_REAL, STOP_AGAIN_S, STOP_AGAIN_S)
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)

    def end_with_parent() -> None:
        with contextlib.suppress(OSError, ValueError):
            # Not `sys.stdin.read()`: Python aborts at its end while a thread is in that, and the
            # supervisor would never see the exit code.
            while os.read(0, 1):
                pass
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(STOP_S)
        os._exit(1)

    if with_parent:
        threading.Thread(target=end_with_parent, name="feed-parent", daemon=True).start()


def ending_in_order() -> None:
    """The feed has begun to end, and nothing may disturb it now: also not a stop that comes while
    it ends for another reason. Whoever told it to stop kills it if it does not end."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.setitimer(signal.ITIMER_REAL, 0)


@run_app.command("seedlink")
def run_seedlink(
    stream: Annotated[
        list[str], typer.Option("--stream", help="NET.STA.LOC.CHA to subscribe (repeatable).")
    ],
    bus: BusOption = "in_memory",
    server: Annotated[
        str | None,
        typer.Option(
            "--server",
            help="host:port, or several with commas, in order; default from settings.",
        ),
    ] = None,
    max_chunks: Annotated[
        int | None, typer.Option("--max-chunks", help="Stop after N chunks.")
    ] = None,
    max_reconnects: Annotated[
        int | None,
        typer.Option(
            "--max-reconnects", help="Give up after more than N failures in a row; default never."
        ),
    ] = None,
    status_every: Annotated[
        float, typer.Option("--status-every", min=1, help="Seconds between status lines (stderr).")
    ] = 300.0,
    state: Annotated[
        Path | None,
        typer.Option(
            "--state",
            help=(
                "File in which the feed notes what it handed over, so that a restart asks for "
                "what was missed. Without it a restart forgets. One file for one program."
            ),
        ),
    ] = None,
    start_anew: Annotated[
        bool,
        typer.Option(
            "--start-anew",
            help="Rename an existing --state file and begin without a memory. For a person to "
            "decide; not for a supervisor.",
        ),
    ] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Describe; do not connect.")] = False,
    supervised: Annotated[
        bool,
        typer.Option(
            "--supervised",
            hidden=True,
            help="For `serac stream supervise`: nobody is there to decide about a damaged "
            "--state file, and the program ends when its standard input does.",
        ),
    ] = False,
    despite_clock: Annotated[
        bool,
        typer.Option(
            "--despite-clock", hidden=True, help="Also go on with a --state file from the future."
        ),
    ] = False,
) -> None:
    """Ingest a SeedLink feed onto serac.waveforms (endpoint unverified; see RELEASE_STATUS).

    Runs until stopped. A lost connection is tried again, also at the next server. Nothing starts
    this program again if it dies: for that there is `serac stream supervise`.

    Exit code 5: the --state file is not for this feed, and a person has to look. 75: the disk,
    the bus or a clock keeps it from running, which may pass.
    """
    from serac.adapters.seismic.feed_memory import (
        FeedFileBlockedError,
        FeedFileFutureError,
        FeedMemory,
        FeedMemoryError,
        open_unattended,
        set_aside,
    )
    from serac.adapters.seismic.seedlink import SeedLinkFeed
    from serac.domain.seismic import Sncl
    from serac.streaming.seedlink_ingestor import SeedLinkIngestor

    sncls = [Sncl.from_key(key) for key in stream]
    feed = SeedLinkFeed(server, max_reconnects=max_reconnects)
    feed.subscribe(sncls)
    if dry_run:
        for key, value in feed.describe().as_dict().items():
            typer.echo(f"{key}: {value}")
        return
    stop_in_order(with_parent=supervised)
    message_bus = _bus(bus)
    memory = None
    if state is None:
        typer.echo("no --state file: a restart will not ask for what it missed", err=True)
    else:
        try:
            if start_anew and (aside := set_aside(state, datetime.now(tz=UTC))):
                typer.echo(f"starting anew; the old state is in {aside}", err=True)
            now = datetime.now(tz=UTC)
            if supervised:
                memory, aside = open_unattended(
                    state,
                    servers=feed.servers,
                    streams=stream,
                    now=now,
                    despite_clock=despite_clock,
                )
                if aside:
                    _say(f"{state} WAS DAMAGED and is now {aside}; the feed begins anew")
            else:
                memory = FeedMemory(
                    state,
                    servers=feed.servers,
                    streams=stream,
                    now=now,
                    despite_clock=despite_clock,
                )
        except (FeedMemoryError, OSError) as exc:
            message_bus.close()
            typer.secho(
                f"serac stream run seedlink: REFUSED, nothing is listening: {exc}. "
                "--start-anew puts the file aside and begins without it",
                fg=typer.colors.RED,
                err=True,
            )
            passes = isinstance(exc, FeedFileBlockedError | FeedFileFutureError | OSError)
            raise typer.Exit(BLOCKED if passes else FEED_FILE_UNUSABLE) from exc
        recalled = memory.recalled
        _say(
            f"{state}: "
            + (
                "new; what came before now will not be asked for"
                if recalled is None
                else f"listens from now on, NOT for what it missed: {recalled.hole.why}"
                if recalled.hole
                else f"goes on; the last sign of life was at {recalled.last_beat}"
            )
        )
    feed = SeedLinkFeed(
        server,
        max_reconnects=max_reconnects,
        memory=memory,
        lost=lambda numbers: message_bus.missing(topics.WAVEFORMS, numbers),
    )
    feed.subscribe(sncls)
    ended = threading.Event()

    def say_status() -> None:
        while not ended.wait(status_every):
            _say(feed.status().line(datetime.now(tz=UTC)))

    threading.Thread(target=say_status, name="feed-status", daemon=True).start()
    try:
        with feed_speaks(
            Teller(message_bus, "feed"),
            lambda: feed.status().newest_sample,
            lambda: feed.status().lost_later,
        ):
            summary = SeedLinkIngestor(feed, message_bus).run(sncls, max_chunks=max_chunks)
    except (BusError, FeedFileBlockedError) as exc:
        _say(f"serac stream run seedlink: STOPS, nothing is listening: {exc}")
        raise typer.Exit(BLOCKED) from exc
    finally:
        ending_in_order()
        ended.set()
        with contextlib.suppress(Exception):  # must not hide why the feed ended
            message_bus.close()
        if memory is not None:
            with contextlib.suppress(sqlite3.Error):  # the disk may be full
                memory.close(datetime.now(tz=UTC))
        _say(feed.status().line(datetime.now(tz=UTC)))
    typer.echo(f"published {summary.chunks_published} chunks from {feed.server}")


def _obstacle(state: Path, bus: str) -> str | None:
    """What keeps the feed from running and may pass without serac."""
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(state.parent).free
    except OSError as exc:
        return f"the folder of {state} cannot be used: {exc.strerror}"
    if free < ENOUGH_DISK:
        return f"the disk is full, less than {ENOUGH_DISK / 1e6:.0f} MB are free"
    return _bus_obstacle(bus)


def _bus_name() -> str:
    """Host, port and number of the Redis, or its socket: without a user or a password."""
    import redis

    try:  # this connects to nothing
        client = redis.Redis.from_url(get_settings().serac_redis_url)
    except ValueError as exc:
        raise typer.BadParameter(f"SERAC_REDIS_URL: {exc}") from exc
    found = client.connection_pool.connection_kwargs
    where = found.get("path") or f"{found.get('host', 'localhost')}:{found.get('port', 6379)}"
    return f"{where}/{found.get('db', 0)}"


def _bus_obstacle(bus: str) -> str | None:
    if bus == "redis":
        import redis

        try:
            client = redis.Redis.from_url(
                get_settings().serac_redis_url, socket_timeout=5, socket_connect_timeout=5
            )
            with contextlib.closing(client):
                try:
                    client.ping()
                except redis.ResponseError as exc:  # as when it cannot write on its disk
                    return f"the bus answers with an error: {exc}"
                try:
                    return _refuses(client.info("memory"))
                except redis.ResponseError:
                    return None  # it answers and may not be asked this: the stage will find out
        except redis.RedisError as exc:
            return f"the bus does not answer: {type(exc).__name__}"
    return None


def _refuses(memory: Mapping[str, Any]) -> str | None:
    """Why a Redis that answers would take no message, by what it says of itself, or None. A
    program that is started on one ends at once, and each time the next start waits longer."""
    limit = int(memory.get("maxmemory", 0))
    counted = int(memory.get("used_memory", 0)) - int(memory.get("mem_not_counted_for_evict", 0))
    policy = str(memory.get("maxmemory_policy"))  # volatile: serac's messages never expire
    if limit and counted > limit and policy.startswith(("noeviction", "volatile-")):
        return f"the bus is full: its limit is {limit / 1e6:.0f} MB"
    return None


@app.command("supervise")
def supervise(
    stream: Annotated[
        list[str], typer.Option("--stream", help="NET.STA.LOC.CHA to subscribe (repeatable).")
    ],
    state: Annotated[
        Path, typer.Option("--state", help="The feed's state file. Its folder has to be writable.")
    ],
    bus: Annotated[
        str,
        typer.Option(
            "--bus",
            help="redis, or in_memory for a trial: that one keeps every record in memory, where "
            "nobody can read it.",
        ),
    ] = "redis",
    server: Annotated[
        str | None,
        typer.Option("--server", help="host:port, or several with commas; default from settings."),
    ] = None,
    status_every: Annotated[
        float, typer.Option("--status-every", min=1, help="Seconds between status lines (stderr).")
    ] = 300.0,
    with_parent: Annotated[
        bool,
        typer.Option(
            "--with-parent", hidden=True, help="Stop when the standard input ends: for the trial."
        ),
    ] = False,
) -> None:
    """Run the live feed and start it again whenever it dies. Meant for a service, see
    docs/UNATTENDED_FEED.md. Never tried at a real server.

    Exit code 0: it was told to stop. 5: the command or the state file is not usable. 6: it gave
    up, nobody is listening, and a person has to look. 75: another
    supervisor works on the file. Ask `serac stream feed-status` how it is.
    """
    from serac.adapters.seismic.seedlink import SeedLinkFeed, SeedLinkFeedError

    if bus not in ("in_memory", "redis"):
        raise typer.BadParameter(f"unknown bus {bus!r}; use in_memory or redis")
    try:
        servers = SeedLinkFeed(server).servers
        for key in stream:
            Sncl.from_key(key)
    except (SeedLinkFeedError, ValueError) as exc:
        _say(f"serac stream supervise: REFUSED, nothing is listening: {exc}")
        raise typer.Exit(REFUSED) from exc
    command = [sys.executable, "-P", "-m", "serac.cli_stream", "run", "seedlink", "--supervised"]
    command += ["--bus", bus, "--server", ",".join(servers), "--state", str(state)]
    command += ["--status-every", str(status_every)]
    for key in stream:
        command += ["--stream", key]
    raise typer.Exit(
        supervise_command(command, state, lambda: _obstacle(state, bus), with_parent=with_parent)
    )


def supervise_command(
    command: list[str],
    state: Path,
    obstacle: Callable[[], str | None],
    *,
    with_parent: bool = False,
) -> int:
    """Supervise one command on one state file until SIGTERM or SIGINT."""

    def start(despite_clock: bool) -> subprocess.Popen[bytes]:
        # The pipe is never written to. It ends when this program does, and then the feed ends.
        return subprocess.Popen(
            [*command, *(["--despite-clock"] if despite_clock else [])], stdin=subprocess.PIPE
        )

    return _supervise(
        state,
        obstacle,
        lambda say, wait: Supervisor(state, start, obstacle=obstacle, say=say, wait=wait),
        with_parent=with_parent,
    )


class _StageChild(subprocess.Popen[bytes]):
    """A stage with the pipe into which it writes its signs of life."""

    def __init__(self, command: list[str]) -> None:
        read, write = os.pipe()
        try:
            super().__init__(
                [*command, "--supervised", "--beat-fd", str(write)],
                stdin=subprocess.PIPE,
                pass_fds=(write,),
            )
        except BaseException:
            os.close(read)
            raise
        finally:
            os.close(write)
        os.set_blocking(read, False)
        self._beats, self._pipe = 0, read

    def beats(self) -> int:
        with contextlib.suppress(OSError):  # nothing to read
            while self._pipe >= 0 and (got := os.read(self._pipe, 4096)):
                self._beats += len(got)
        return self._beats

    def close(self) -> None:
        if self._pipe >= 0:
            os.close(self._pipe)
            self._pipe = -1
        if self.stdin is not None:
            self.stdin.close()


def supervise_stage_command(
    stage: str, command: list[str], run_dir: Path, bus: str, *, with_parent: bool = False
) -> int:
    """Supervise one stage until SIGTERM or SIGINT. Its note and lock lie in `run_dir`."""
    run_dir.mkdir(parents=True, exist_ok=True)
    state = run_dir / stage

    def obstacle() -> str | None:
        return _bus_obstacle(bus)  # a stage needs nothing else: a full disk does not stop it

    return _supervise(
        state,
        obstacle,
        lambda say, wait: StageSupervisor(
            state, lambda _: _StageChild(command), obstacle=obstacle, say=say, wait=wait
        ),
        with_parent=with_parent,
    )


def _supervise(
    state: Path,
    obstacle: Callable[[], str | None],
    make: Callable[[Callable[[str], None], Callable[[float], bool]], Supervisor],
    *,
    with_parent: bool = False,
) -> int:
    # A pipe and not a `threading.Event`: a signal that comes while the program waits for an event
    # would wait for the event's own lock, for ever.
    told, tell = os.pipe()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: os.write(tell, b"."))

    parent = [0] if with_parent else []  # the standard input, which ends with whoever holds it

    def wait(seconds: float) -> bool:
        ready = select.select([told, *parent], [], [], seconds)[0]
        if 0 in ready and not os.read(0, 1024):
            say("the program that started this one is gone; this one stops")
            parent.clear()
            os.write(tell, b".")  # so that every later wait says it, too
            return True
        return told in ready

    def say(text: str) -> None:
        _say(f"{datetime.now(tz=UTC):%Y-%m-%dT%H:%M:%SZ} supervisor: {text}")

    said = None
    while why := obstacle():  # before the first file is made
        if why != said:
            say(f"NOBODY IS LISTENING, waits: {why}")
        said = why
        tell_host("READY=1\nWATCHDOG=1")
        if wait(CHECK_S):
            return 0
    with state.with_name(state.name + ".supervisor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say(f"REFUSED: another supervisor works on {state}")
            return BLOCKED  # it may end
        return make(say, wait).run()


@app.command("supervise-stage")
def supervise_stage(
    stage: Annotated[str, typer.Argument(help="detector (the stub) or cap.")],
    run_dir: Annotated[
        Path, typer.Option("--run-dir", help="Writable folder for the supervisor's note and lock.")
    ],
    bus: Annotated[str, typer.Option("--bus", help="redis (SERAC_REDIS_URL).")] = "redis",
    repo: RepoOption = Path("."),
    with_parent: Annotated[
        bool,
        typer.Option(
            "--with-parent", hidden=True, help="Stop when the standard input ends: for the trial."
        ),
    ] = False,
) -> None:
    """Run the detector stage or the alert stage and start it again when it dies or hangs. Meant
    for a service, see docs/UNATTENDED_FEED.md. Every alert is status=Test; nobody is told.

    Exit code 0: it was told to stop. 5: the command is not usable. 6: it gave up, nobody is
    listening, and a person has to look. 75: another supervisor does this already.

    \b
    The detector is the stub. The trained one is not offered: a new run of it would begin with
    empty buffers.
    """
    xsd = repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    wrong = (
        f"unknown stage {stage!r}; use detector or cap"
        if stage not in ("detector", "cap")
        else "the bus of a service has to be redis: nothing else is shared between programs"
        if bus != "redis"
        else f"{xsd} is not there; give --repo"
        if stage == "cap" and not xsd.is_file()
        else None
    )
    if wrong:
        _say(f"serac stream supervise-stage: REFUSED, nothing is listening: {wrong}")
        raise typer.Exit(REFUSED)
    command = [sys.executable, "-P", "-m", "serac.cli_stream", "run", stage, "--bus", bus]
    command += ["--repo", str(repo.resolve())]
    raise typer.Exit(supervise_stage_command(stage, command, run_dir, bus, with_parent=with_parent))


@app.command("feed-status")
def feed_status(
    state: Annotated[
        Path, typer.Argument(help="The --state file of `supervise` or `run seedlink`.")
    ],
    quiet_after: Annotated[
        float,
        typer.Option("--quiet-after", min=1, help="Seconds without any new record that are bad."),
    ] = QUIET_AFTER_S,
    old_after: Annotated[
        float,
        typer.Option("--old-after", min=1, help="Age in seconds of the newest sample that is bad."),
    ] = OLD_AFTER_S,
    stream_quiet_after: Annotated[
        float,
        typer.Option(
            "--stream-quiet-after", min=1, help="The same for one stream while others go on."
        ),
    ] = STREAM_QUIET_AFTER_S,
    may_be_quiet: Annotated[
        int,
        typer.Option("--may-be-quiet", min=0, help="So many quiet streams are accepted."),
    ] = 0,
) -> None:
    """Say from its state file whether the live feed is alive, and since when nothing came.

    \b
    0  alive, and every stream brings records
    3  alive, but nothing new comes from any stream, or only old signal
    4  not alive, or it hangs. A supervisor, if there is one, is at work on it
    5  nobody can tell: the file is missing, damaged or foreign, or a clock is wrong
    6  the supervisor gave up: nobody listens until a person has looked
    7  alive, but its supervisor is not: if the feed dies now, nothing starts it again
    8  alive, but some streams have been silent for long

    Only 0 is good. Without a supervisor, start the program again on 4 only: on 3 the servers or
    the line are at fault, and the feed goes on trying by itself.
    """
    from serac.adapters.seismic.feed_memory import FeedMemoryError, read_life

    now = datetime.now(tz=UTC)
    note = read_note(state)
    watched = note is not None and note.at_work and note.fresh(now)
    gave_up = note is not None and note.state == "gave up"
    if note is None:
        about = "no supervisor"
    elif note.at_work and not watched:
        about = f"THE SUPERVISOR GIVES NO SIGN OF LIFE, last at {note.beat or 'an unknown time'}"
    else:
        about = f"supervisor {note.state}" + (f": {note.why}" if note.why else "")
        about += f" ({note.starts} starts, {note.failures} failures in a row)"
    try:
        life = read_life(state)
    except (FeedMemoryError, OSError) as exc:
        typer.echo(f"CANNOT TELL: {exc}\n{about}", err=True)
        raise typer.Exit(FEED_NEEDS_A_PERSON if gave_up else FEED_FILE_UNUSABLE) from exc

    def at(when: datetime | None) -> str:
        if when is None:
            return "never"
        return f"{when:%Y-%m-%dT%H:%M:%SZ} ({(now - when).total_seconds():.0f} s ago)"

    ahead = [t for t in (life.last_beat, life.no_record_since) if t is not None and t > now]
    if ahead and (max(ahead) - now).total_seconds() > AHEAD_S:
        typer.echo(
            f"CANNOT TELL: the file was written at {max(ahead)}, still to come\n{about}", err=True
        )
        raise typer.Exit(FEED_NEEDS_A_PERSON if gave_up else FEED_FILE_UNUSABLE)
    down = watched and note is not None and note.state != "watches"
    alive, newest = life.alive(now) and not down, life.newest_sample()
    quiet = life.silent_s(now) > quiet_after
    old = newest is not None and (now - newest).total_seconds() > old_after
    silent = life.quiet_streams(now, stream_quiet_after)
    if not alive:
        code = FEED_NEEDS_A_PERSON if gave_up else FEED_DEAD
        said = (
            "STOPPED at " + at(life.ended)
            if life.ended
            else "HANGS on one record since " + at(life.handing_since)
            if life.hangs and life.handing_since
            else "HANGS in its own code since " + at(life.turned)
            if life.hangs
            else "NOT ALIVE"
            if not down
            else "NOT ALIVE, the supervisor waits before it starts the feed"
        )
        if gave_up:
            said += ". THE SUPERVISOR GAVE UP: a person has to look"
    elif quiet or old:
        code = FEED_QUIET
        said = "ALIVE, BUT NOTHING COMES" if quiet else "ALIVE, BUT ONLY OLD SIGNAL COMES"
    elif len(silent) > may_be_quiet:
        code, said = FEED_PARTLY_QUIET, f"ALIVE, BUT {len(silent)} STREAMS ARE SILENT"
    elif note is not None and not watched:
        code, said = FEED_UNWATCHED, "ALIVE, BUT NOBODY WOULD START IT AGAIN"
    else:
        code, said = 0, "alive"
    typer.echo(said)
    typer.echo(about)
    typer.echo(f"last sign of life: {at(life.last_beat)}")
    typer.echo(f"no new record since: {at(life.no_record_since)}; newest sample: {at(newest)}")
    typer.echo(
        f"{'connected to' if alive and life.connected else 'not connected; last used'} "
        f"{life.server or 'no server yet'}"
        + (f"; last error: {life.last_error}" if life.last_error else "")
    )
    for name, heard in sorted(life.streams.items()):
        typer.echo(
            f"  {name}: last record {at(heard.arrived if heard else None)}, "
            + (f"{heard.gaps} gaps ({heard.missing_s:.0f} s)" if heard else "none so far")
            + ("  SILENT" if name in silent else "")
        )
    for hole in life.holes:
        since = f"{hole.since:%Y-%m-%dT%H:%M:%SZ}" if hole.since else "an unknown time"
        typer.echo(
            f"  HOLE: nobody listened from {since} to {hole.until:%Y-%m-%dT%H:%M:%SZ}: {hole.why}"
        )
    if life.lost_later:
        typer.echo(
            f"  THE BUS LOST {life.lost_later} records that it had accepted. They were asked for "
            "again or are counted as gaps"
        )
    if code:
        raise typer.Exit(code)


def _valley(text: str) -> tuple[str, list[str]]:
    name, _, streams = text.partition("=")
    return name.strip(), [key.strip() for key in streams.split(",") if key.strip()]


def _chain_lines(state: ChainState) -> list[str]:
    """What a person is told. The first line says it all."""
    said = {
        ChainCondition.listening: "SOMEBODY IS LISTENING, to every expected stream",
        ChainCondition.partly_blind: "PARTLY BLIND",
        ChainCondition.nobody_is_listening: "NOBODY IS LISTENING, as far as can be seen",
    }[state.condition]
    lines = [f"{said} ({state.worked_out_at_utc:%Y-%m-%dT%H:%M:%SZ})"]
    lines += [f"  {why}" for why in state.why]
    lines += [
        f"  NOT COVERED: {v.valley}, {len(v.missing)} of {v.expected} streams are missing"
        for v in state.blind_valleys
    ]
    for link in state.links:
        last = f"{link.last_sign_utc:%H:%M:%SZ}" if link.last_sign_utc else "never"
        took = f"{link.last_input_at_utc:%Y-%m-%dT%H:%M:%SZ}" if link.last_input_at_utc else "never"
        lines.append(
            f"  {link.link}: {'alive' if link.alive else 'NOT ALIVE'}; last sign {last}"
            + ("" if link.link == "feed" else f"; last took a message: {took}")
        )
    return [*lines, state.caution]


@app.command("chain-status")
def chain_status(
    stream: Annotated[
        list[str] | None,
        typer.Option("--stream", help="NET.STA.LOC.CHA that has to be heard (repeatable)."),
    ] = None,
    valley: Annotated[
        list[str] | None,
        typer.Option(
            "--valley", help="NAME=STREAM,STREAM: a valley and what has to be heard for it."
        ),
    ] = None,
    bus: Annotated[str, typer.Option("--bus", help="redis (SERAC_REDIS_URL).")] = "redis",
    wait: Annotated[
        float,
        typer.Option("--wait", min=0, help="Seconds after which a link that is silent is dead."),
    ] = GONE_S,
    as_json: Annotated[
        bool, typer.Option("--json", help="Print one chain-state.v0.json document.")
    ] = False,
    write: Annotated[
        Path | None,
        typer.Option(
            "--write",
            help="Also keep the answer, as chain-state.v0.json, in this file, in place of the last "
            "one. It holds until its good_until_utc and no longer.",
        ),
    ] = None,
) -> None:
    """Watch the bus until each link has given a new sign of life, and say who listens.

    \b
    0  somebody is listening: each link lives, and every expected stream reaches the detector
    3  partly blind: some streams do not, or a message was lost within the last hour
    4  nobody is listening, as far as can be seen

    Only 0 is good, and no answer within two minutes is bad. Takes some ten seconds if all is
    well and a minute if not. This is no alert and no all-clear: the detector is a stub.
    See docs/SILENCE.md.
    """
    try:
        named = [_valley(text) for text in valley or []]
        if len({name for name, _ in named}) < len(named):
            raise ValueError("a valley is named twice")
        plan = Plan.of(stream or [], dict(named))
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    message_bus = _bus(bus, BUS_ANSWER_S)
    watch = ChainWatch(message_bus, plan)
    end = time.monotonic() + wait
    try:
        state = watch.look()
        while not all(link.alive for link in state.links) and time.monotonic() < end:
            time.sleep(LOOK_EVERY_S)
            state = watch.look()
    finally:
        with contextlib.suppress(Exception):
            message_bus.close()
    typer.echo(state.model_dump_json(indent=2) if as_json else "\n".join(_chain_lines(state)))
    if write is not None:
        try:
            part = write.with_name(write.name + ".part")
            part.write_text(state.model_dump_json(indent=2), encoding="utf-8")
            part.chmod(0o644)
            part.replace(write)
        except OSError as exc:
            _say(f"serac stream chain-status: cannot write {write}: {exc}")
            raise typer.Exit(1) from exc
    code = {ChainCondition.listening: 0, ChainCondition.partly_blind: CHAIN_PARTLY_BLIND}.get(
        state.condition, CHAIN_NOBODY
    )
    if code:
        raise typer.Exit(code)


@run_app.command("detector")
def run_detector(
    bus: BusOption = "in_memory",
    consumer: ConsumerOption = DEFAULT_CONSUMER,
    max_seconds: Annotated[float | None, typer.Option("--max-seconds")] = None,
    allow_synthetic: Annotated[bool, typer.Option("--allow-synthetic")] = False,
    detector: Annotated[
        str,
        typer.Option(
            "--detector",
            help=(
                "stub (default) or discriminator. The stub stays the default while "
                "validate-discriminator reports an unmet criterion; the same rule the replay "
                "lane follows."
            ),
        ),
    ] = "stub",
    supervised: Annotated[bool, typer.Option("--supervised", hidden=True)] = False,
    beat_fd: Annotated[int | None, typer.Option("--beat-fd", hidden=True)] = None,
    repo: RepoOption = Path("."),
    inventory: Annotated[
        Path | None,
        typer.Option(
            "--inventory",
            help="StationXML for instrument response. Required by the trained detector.",
        ),
    ] = None,
) -> None:
    """Run the detector stage (serac.waveforms -> serac.detections).

    Until 2026-09-10 this command could only run the stub, so the live lane and the replay lane
    disagreed about what serac could do: `serac replay --detector discriminator` mounted the
    trained model and `serac stream run detector` had no way to. Both now call the same factory.

    Selecting `discriminator` mounts a real model and **does not** make this an alert system: the
    CAP stage downstream still emits `status=Test` (research output, not an operational alert),
    and the model itself has never been promoted.
    """
    if detector not in {"stub", "discriminator"}:
        typer.echo(
            f"serac stream run detector: unknown detector {detector!r}; use stub or discriminator",
            err=True,
        )
        raise typer.Exit(1)
    if detector == "stub":
        _run_stage(
            DetectorStub(DetectorStubConfig(allow_synthetic=allow_synthetic)),
            _bus(bus),
            max_seconds,
            consumer,
            supervised=supervised,
            beat_fd=beat_fd,
        )
        return

    from serac.pipelines.replay import ReplayError, build_trained_detector
    from serac.streaming.detector_stage import DetectorStage

    try:
        trained = build_trained_detector("discriminator", repo_root=repo, inventory_path=inventory)
    except ReplayError as exc:
        # A missing artifact is an error, never a quiet fall back to the stub: a lane that says
        # it ran the trained model must have run it.
        typer.echo(f"serac stream run detector: {exc}", err=True)
        raise typer.Exit(1) from exc
    info = trained.info()
    typer.echo(
        f"detector={info.name} version={info.version} is_stub={info.is_stub}; the CAP stage "
        "downstream emits status=Test (research output, not an alert system)"
    )
    _run_stage(
        DetectorStage(trained),
        _bus(bus),
        max_seconds,
        consumer,
        supervised=supervised,
        beat_fd=beat_fd,
    )


@run_app.command("cap")
def run_cap(
    bus: BusOption = "in_memory",
    consumer: ConsumerOption = DEFAULT_CONSUMER,
    max_seconds: Annotated[float | None, typer.Option("--max-seconds")] = None,
    supervised: Annotated[bool, typer.Option("--supervised", hidden=True)] = False,
    beat_fd: Annotated[int | None, typer.Option("--beat-fd", hidden=True)] = None,
    repo: RepoOption = Path("."),
    cap: Annotated[
        str,
        typer.Option(
            "--cap",
            help=(
                "xsd (default): real CAP 1.2 generator via serac.adapters.cap.cap12.render. "
                "stub: CapStub, for golden fixtures that pin stub XML."
            ),
        ),
    ] = "xsd",
) -> None:
    """Render detections to CAP 1.2 (status=Test). This is not an alert system."""
    try:
        kind = parse_cap_kind(cap)
    except ValueError as exc:
        typer.echo(f"serac stream run cap: {exc}", err=True)
        raise typer.Exit(1) from exc
    xsd = repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
    typer.echo(cap_lane_banner(kind))
    _run_stage(
        build_cap_stage(kind, xsd_path=xsd),
        _bus(bus),
        max_seconds,
        consumer,
        supervised=supervised,
        beat_fd=beat_fd,
    )


TRIAL_NOT_PASSED = 3


@app.command("trial")
def trial(
    out: Annotated[Path, typer.Option("--out", help="A new or empty folder for what is recorded.")],
    stream: Annotated[
        list[str] | None,
        typer.Option("--stream", help="NET.STA.LOC.CHA to listen to (repeatable)."),
    ] = None,
    server: Annotated[
        str | None, typer.Option("--server", help="host:port, or several with commas.")
    ] = None,
    resume: Annotated[
        bool,
        typer.Option(
            "--resume",
            help="Go on with the trial in --out, whose program died. Streams, servers and times "
            "are those of that trial. Such a trial is not passed.",
        ),
    ] = False,
    duration: Annotated[str, typer.Option("--duration", help="96h, 30m or 90s.")] = "96h",
    first_kill: Annotated[str, typer.Option("--first-kill")] = "72h",
    between: Annotated[str, typer.Option("--between", help="From one kill to the next.")] = "30m",
    ask_every: Annotated[str, typer.Option("--ask-every")] = "60s",
    repo: RepoOption = Path("."),
) -> None:
    """The trial of the whole chain, by docs/CHAIN_TRIAL.md: run feed, detector stage, alert stage
    and the question for the chain, kill each once, and write a report. Redis has to run
    (SERAC_REDIS_URL). Every alert is status=Test and nobody is told.

    Exit code 0: passed. 3: not passed, see report.md. 5: refused, nothing was started.
    """
    import json

    from serac.adapters.seismic.seedlink import SeedLinkFeed, SeedLinkFeedError
    from serac.streaming import trial as trials

    try:
        if resume:
            if stream or server:
                raise ValueError("--resume takes streams and servers from the trial: give none")
            if not (out / "plan.json").is_file():
                raise ValueError(f"there is no trial in {out}")
            written = json.loads((out / "plan.json").read_text(encoding="utf-8"))
            stream, server = written["streams"], written["servers"]
        if not stream or not server:
            raise ValueError("give --stream and --server")
        servers = SeedLinkFeed(server).servers
        for key in stream:
            Sncl.from_key(key)
        plan = trials.TrialPlan(
            streams=tuple(stream),
            duration_s=written["duration_s"] if resume else trials.parse_duration(duration),
            first_kill_s=written["first_kill_s"] if resume else trials.parse_duration(first_kill),
            between_s=written["between_s"] if resume else trials.parse_duration(between),
            ask_every_s=written["ask_every_s"] if resume else trials.parse_duration(ask_every),
        )
        if trials.real_server_too_soon(servers, datetime.now(tz=UTC)):
            raise ValueError(
                "no real server before 7 January 2027 19:12 UTC: the week's measurement holds "
                "the one connection for each"
            )
        xsd = repo / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
        if not xsd.is_file():
            raise ValueError(f"{xsd} is not there; give --repo")
        if why := _bus_obstacle("redis"):
            raise ValueError(why)
    except (SeedLinkFeedError, ValueError, KeyError) as exc:
        _say(f"serac stream trial: REFUSED, nothing was started: {exc}")
        raise typer.Exit(REFUSED) from exc

    out = out.resolve()
    py = [sys.executable, "-P", "-m", "serac.cli_stream"]
    each = [word for key in stream for word in ("--stream", key)]
    state = str(out / "feed.sqlite")
    stages = ["--run-dir", str(out), "--repo", str(repo.resolve()), "--with-parent"]
    commands = trials.Commands(
        supervisors={
            "feed": [
                *py,
                "supervise",
                "--with-parent",
                "--state",
                state,
                "--server",
                ",".join(servers),
                *each,
            ],
            "detector": [*py, "supervise-stage", "detector", *stages],
            "cap": [*py, "supervise-stage", "cap", *stages],
        },
        ask=[*py, "chain-status", "--json", *each],
        feed_status=[*py, "feed-status", state],
    )
    _run_trial(plan, out, commands, ",".join(servers), resume=resume)


def _run_trial(
    plan: TrialPlan,
    out: Path,
    commands: Commands,
    servers: str,
    *,
    resume: bool = False,
    disturbances: Sequence[Disturbance] = (),
) -> None:
    from serac.streaming import trial as trials

    def end(*_: object) -> None:
        raise SystemExit(1)  # so that every program it started is ended

    signal.signal(signal.SIGTERM, end)

    def say(text: str) -> None:
        _say(f"{datetime.now(tz=UTC):%Y-%m-%dT%H:%M:%SZ} trial: {text}")

    bus = _bus("redis", BUS_ANSWER_S)
    try:
        report = trials.run(
            plan,
            out,
            commands,
            bus,
            say,
            servers=servers,
            bus_name=_bus_name(),
            resume=resume,
            disturbances=disturbances,
        )
    except trials.RefusedError as exc:
        _say(f"serac stream trial: REFUSED, nothing was started: {exc}")
        raise typer.Exit(REFUSED) from exc
    finally:
        bus.close()
    typer.echo((out / "report.md").read_text(encoding="utf-8"))
    if not report.passed:
        raise typer.Exit(TRIAL_NOT_PASSED)


@app.command("golden")
def golden(
    event: Annotated[str, typer.Option("--event")] = DEFAULT_EVENT,
    update: Annotated[bool, typer.Option("--update", help="Rewrite the golden file.")] = False,
    repo: RepoOption = Path("."),
) -> None:
    """Check (or --update) the detector stub's golden ratio record for a real fixture."""
    path = golden_path(repo, event)
    actual = compute_golden(repo, event)
    if update:
        write_golden(actual, path)
        typer.echo(f"wrote {path} ({actual['n_ratios']} ratios, {actual['n_fired']} fired)")
        return
    if not path.exists():
        typer.echo(f"{path} missing; run with --update", err=True)
        raise typer.Exit(code=1)
    diff = diff_golden(load_golden(path), actual)
    if diff:
        for line in diff:
            typer.echo(line, err=True)
        raise typer.Exit(code=1)
    typer.echo(f"golden matches {path}")


@app.command("replay")
def replay(
    event: Annotated[str, typer.Option("--event", help="Fixture event id or synthetic-lp-burst.")],
    speed: Annotated[str, typer.Option("--speed", help="1.0 (paced) or max.")] = "max",
    chunk_seconds: Annotated[float, typer.Option("--chunk-seconds")] = 5.0,
    detector: Annotated[
        str,
        typer.Option(
            "--detector",
            help=(
                "stub (default) or discriminator. The stub remains the default while "
                "validate-discriminator reports an unmet criterion."
            ),
        ),
    ] = "stub",
    cap: Annotated[
        str,
        typer.Option(
            "--cap",
            help=(
                "xsd (default): real CAP 1.2 generator. stub: CapStub, for fixtures that "
                "pin stub XML."
            ),
        ),
    ] = "xsd",
    bus: BusOption = "in_memory",
    report_dir: Annotated[Path | None, typer.Option("--report-dir")] = None,
    online: Annotated[
        bool, typer.Option("--online", help="Fetch from FDSN if no fixture.")
    ] = False,
    repo: RepoOption = Path("."),
) -> None:
    """Replay an event window through the lane and write reports/replay/<event>.json.

    CAP messages are status=Test. This is not an alert system.
    """
    if bus not in ("in_memory", "redis"):
        raise typer.BadParameter(f"unknown bus {bus!r}; use in_memory or redis")
    try:
        cap_kind = parse_cap_kind(cap)
    except ValueError as exc:
        typer.echo(f"serac replay: {exc}", err=True)
        raise typer.Exit(1) from exc
    config = ReplayConfig(
        event_id=event,
        speed=parse_speed(speed),
        chunk_seconds=chunk_seconds,
        bus="redis" if bus == "redis" else "in_memory",
        detector_kind="discriminator" if detector == "discriminator" else "stub",
        cap_kind=cap_kind,
        report_dir=report_dir,
        online=online,
        repo_root=repo,
    )
    try:
        report = run_replay(config, fetch_online=_fetch_online if online else None)
    except FixtureNotFetchedError as exc:
        typer.echo(f"not fetched: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    out = (report_dir or repo / "reports" / "replay") / f"{event}.json"
    c = report.counts
    typer.echo(
        f"{event}: {report.status}; chunks {c.chunks_published}/{c.chunks_consumed} "
        f"(published/consumed), pending {c.pending_after_drain}, detections "
        f"{c.detections_emitted}, cap {c.cap_messages_emitted}; "
        f"detector={report.detector.name} stub={report.detector.is_stub} -> {out}"
    )
    typer.echo(cap_lane_banner(cap_kind))
    if report.status != "completed":
        typer.echo(f"error: {report.error}", err=True)
        raise typer.Exit(code=1)


REPLAY_MAX_SITES = 6


def nearest_site_channels(stations: Sequence[StationRef], *, max_sites: int) -> list[Sncl]:
    """All components of one sensor at each of the nearest `max_sites` sites.

    A site is `network.station`. Slicing the channel list instead returned four channels, which
    can be a single station, and the discriminator needs three.
    """
    sites: dict[str, list[StationRef]] = {}
    for ref in sorted(stations, key=lambda r: (r.distance_km or 0.0, r.sncl.key)):
        sites.setdefault(f"{ref.sncl.network}.{ref.sncl.station}", []).append(ref)
    chosen: list[Sncl] = []
    for refs in list(sites.values())[:max_sites]:
        sensor = min((r.sncl.channel[:1], r.sncl.location) for r in refs)
        chosen += sorted(
            {
                r.sncl.key: r.sncl for r in refs if (r.sncl.channel[:1], r.sncl.location) == sensor
            }.values(),
            key=lambda s: s.key,
        )
    return chosen


def _fetch_online(config: ReplayConfig) -> Path:
    """FDSN fetch for a replay with no fixture: needs an event record for time and place."""
    from datetime import timedelta

    from serac.adapters.seismic.fdsn import FdsnWaveformArchive
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
    from serac.pipelines.replay import ReplayError, load_origin
    from serac.ports.seismic import StationQuery, WaveformRequest

    origin = load_origin(config.repo_root, config.event_id)
    if origin.origin_time_utc is None or origin.latitude is None or origin.longitude is None:
        raise ReplayError(
            f"--online needs data/events/{config.event_id}.json with time and source_location"
        )
    archive = FdsnWaveformArchive(repo_root=config.repo_root)
    start = origin.origin_time_utc - timedelta(minutes=2)
    end = origin.origin_time_utc + timedelta(minutes=6)
    stations = archive.search_stations(
        StationQuery(
            latitude=origin.latitude,
            longitude=origin.longitude,
            max_radius_km=500,
            channels=["BH?", "HH?"],
            start_utc=start,
            end_utc=end,
        )
    )
    if not stations:
        raise ReplayError("no open broadband channels within 500 km for the window")
    request = WaveformRequest(
        event_id=config.event_id,
        sncls=nearest_site_channels(stations, max_sites=REPLAY_MAX_SITES),
        start_utc=start,
        end_utc=end,
    )
    plan = archive.plan(request)
    typer.echo(
        f"fetching ~{plan.estimated_bytes} B from {plan.data_centre} ({plan.estimate_basis})"
    )
    dest = config.repo_root / "data" / "raw" / "fdsn_waveforms" / config.event_id
    ledger = JsonlManifestLedger(config.repo_root / "data" / "manifest.jsonl")
    archive.fetch(plan, dest, ledger)
    return dest


if __name__ == "__main__":  # pragma: no cover
    app()
