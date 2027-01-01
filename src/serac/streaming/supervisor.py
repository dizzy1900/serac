"""Starts the live feed, the detector stage and the alert stage again when they die or hang, and
says so when it cannot.

`serac stream supervise` runs `serac stream run seedlink` as a child, and listens to nothing itself.
The design, with every way the feed can stop, is docs/UNATTENDED_FEED.md; the numbers are in
`feed_numbers.py` and are guesses.

`serac stream supervise-stage` does the same for a stage (`StageSupervisor`). A stage writes a
byte into a pipe from the loop that does its work: that needs neither the disk, nor the bus, nor a
clock, and one that hangs is silent.

**It learns from the state file whether the feed lives**, not from what the child says. It asks only
whether a sign of life has *changed*, and counts by its own steps, so a clock that jumps or a
computer that sleeps does not look like a hang.

**Two kinds of ending.** A full disk, a bus that is gone or a wrong clock pass without serac: it
looks every `CHECK_S` and never gives up for them. Any other ending counts, and after `TRIES` in a
row it gives up. A feed that refuses its file as foreign needs a person, and it gives up at once.

**What it leaves for `feed-status`** is a note beside the state file. If the disk is full, the note
gets old, and an old note means that nobody watches: silence is never good news.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from serac.adapters.seismic.feed_memory import FeedLife, FeedMemoryError, read_life
from serac.adapters.seismic.feed_numbers import (
    AHEAD_S,
    BEAT_S,
    CHECK_S,
    CLOCK_WAIT_S,
    FIRST_PAUSE_S,
    GOOD_RUN_S,
    LONGEST_PAUSE_S,
    NO_BEAT_S,
    SAY_AGAIN_S,
    STOP_S,
    STUCK_S,
    TRIES,
)

# How the feed's program ends. 1 is any crash of Python and 2 a wrong command line.
REFUSED = 5
"""Its state file is not for it. A person has to look."""
BLOCKED = 75
"""The disk, the bus or a clock. The number is the usual one for "try again later"."""

# How the supervisor ends. 0: it was told to stop.
GAVE_UP = 6


class Child(Protocol):
    """What the supervisor needs of `subprocess.Popen`."""

    pid: int

    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def kill(self) -> None: ...


@dataclass(frozen=True)
class Note:
    """What the supervisor last wrote about itself."""

    beat: str
    state: str
    """`watches`, `waits` (for a cause to pass), `pauses` (before the next start), `gave up` or
    `stopped`."""
    why: str
    failures: int
    starts: int
    pid: int = 0
    """Of the program that runs now, and 0 if none does."""

    def fresh(self, now: datetime) -> bool:
        try:
            age = (now - datetime.fromisoformat(self.beat)).total_seconds()
        except (ValueError, TypeError):
            return False
        return -AHEAD_S <= age <= 3 * BEAT_S

    @property
    def at_work(self) -> bool:
        return self.state in {"watches", "waits", "pauses"}


def note_path(state: Path) -> Path:
    return state.with_name(state.name + ".supervisor")


def read_note(state: Path) -> Note | None:
    """None if no supervisor ever worked on this file. One that cannot be read is an old one."""
    try:
        return Note(**json.loads(note_path(state).read_text(encoding="utf-8")))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError):
        return Note(beat="", state="watches", why="its note cannot be read", failures=0, starts=0)


def tell_host(word: str) -> None:
    """Tell systemd, if it asked: `READY=1`, and `WATCHDOG=1` as a sign of life."""
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return
    with contextlib.suppress(OSError), socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as out:
        out.sendto(word.encode(), "\0" + address[1:] if address.startswith("@") else address)


@dataclass(frozen=True)
class _Ending:
    why: str
    code: int | None
    good_s: float
    """How long the feed had been in order."""


class Supervisor:
    """One feed, one state file. Everything of the world comes in by the constructor."""

    what = "the feed"

    def __init__(
        self,
        state: Path,
        start: Callable[[bool], Child],
        *,
        obstacle: Callable[[], str | None],
        say: Callable[[str], None],
        wait: Callable[[float], bool],
        steady: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    ) -> None:
        """`start(despite_clock)` starts the feed. `obstacle` says what keeps it from running, a
        full disk for example. `wait` sleeps and returns True once the supervisor has to stop."""
        self.state = state
        self._start = start
        self._obstacle = obstacle
        self._say = say
        self._wait = wait
        self._steady = steady
        self._now = now
        self.failures = 0
        self.starts = 0
        self._row = 0  # endings in a row, also for a cause that passes: only for the pause
        self._age = 0.0  # of this supervisor, without the time in which it stood still itself
        self._looked = steady()
        self._clock_wrong_since: float | None = None
        self._despite_clock = False
        self._said: tuple[str, float] = ("", 0.0)
        self._noted: tuple[str, str, float] = ("", "", 0.0)
        self._cannot_note = False
        self._pid = 0

    def run(self) -> int:
        """Until told to stop (0), or until it gives up (`GAVE_UP`)."""
        tell_host("READY=1")
        while self._way_is_clear():
            ending = self._one_feed()
            if ending is None:
                break
            if ending.good_s >= GOOD_RUN_S:
                self.failures = self._row = 0
            self._row += 1
            if ending.code != BLOCKED:
                self.failures += 1
            if ending.code == REFUSED or self.failures >= TRIES:
                why = f"{ending.why}; {self.failures} failures in a row"
                self._note("gave up", why)
                self._say(f"GIVES UP. NOBODY IS LISTENING, and a person has to look: {why}")
                return GAVE_UP
            pause = min(LONGEST_PAUSE_S, FIRST_PAUSE_S * 2.0 ** min(self._row - 1, 30))
            why = f"{ending.why}; failure {self.failures} of {TRIES} in a row"
            self._say(f"NOBODY IS LISTENING: {why}. Starts again in {pause:.0f} s")
            if self._sleep("pauses", why, pause):
                break
        self._note("stopped", "was told to stop")
        self._say("stopped, as it was told. NOBODY IS LISTENING")
        return 0

    # ------------------------------------------------------------ waiting

    def _tick(self) -> float:
        """This supervisor's age. A step in which it stood still itself counts as a short one: the
        feed stood still, too, if the computer slept."""
        now = self._steady()
        self._age += min(max(now - self._looked, 0.0), 3 * CHECK_S)
        self._looked = now
        return self._age

    def _sleep(self, state: str, why: str, seconds: float) -> bool:
        """True once it has to stop."""
        end = self._tick() + seconds
        while (left := end - self._tick()) > 0:
            self._note(state, why)
            if self._wait(min(CHECK_S, left)):
                return True
        return False

    def _way_is_clear(self) -> bool:
        """Wait for what keeps the feed from running, as long as it takes. False: has to stop."""
        waited = False
        while why := self._clock_is_wrong() or self._obstacle():
            waited = True
            self._say_now_and_then(f"NOBODY IS LISTENING, waits: {why}")
            if self._sleep("waits", why, CHECK_S):
                return False
        if waited:
            self._said = ("", 0.0)
            self._say("what it waited for has passed")
        return not self._wait(0)

    def _clock_is_wrong(self) -> str | None:
        life = self._life()
        if (
            life is None
            or life.last_beat is None
            or (life.last_beat - self._now()).total_seconds() <= AHEAD_S
        ):
            self._clock_wrong_since = None
            return None
        if self._clock_wrong_since is None:
            self._clock_wrong_since = self._tick()
        if self._tick() - self._clock_wrong_since < CLOCK_WAIT_S:
            return f"a clock is wrong: {self.state} was written at {life.last_beat}"
        self._despite_clock = True
        return None

    # ------------------------------------------------------------ one life of the feed

    def _one_feed(self) -> _Ending | None:
        """Start it and watch it to its end. None: has to stop, and the feed has ended."""
        self.starts += 1
        despite, self._despite_clock = self._despite_clock, False
        try:
            child = self._start(despite)
        except OSError as exc:
            return _Ending(f"{self.what} could not be started: {exc}", None, 0.0)
        self._say(f"started {self.what}, process {child.pid}")
        self._pid = child.pid
        try:
            return self._watch(child)
        finally:
            self._pid = 0
            self._end(child)  # also if this program itself fails: nothing runs unsupervised

    def _watch(self, child: Child) -> _Ending | None:
        began = self._tick()
        seen: dict[str, tuple[object, float]] = {}

        def unchanged_s(name: str, value: object) -> float:
            if name not in seen or seen[name][0] != value:
                seen[name] = (value, self._tick())
            return self._tick() - seen[name][1]

        while True:
            code = child.poll()
            if code is not None:
                how = f"signal {-code}" if code < 0 else f"exit code {code}"
                return _Ending(f"{self.what} ended with {how}", code, self._tick() - began)
            for name, value, limit, what in self._signs(child, seen):
                still = unchanged_s(name, value)
                if still > limit and not (name == "handing" and value is None):
                    good = self._tick() - still - began
                    return _Ending(f"{self.what} {what} for {still:.0f} s", None, good)
            if why := self._obstacle():
                self._say_now_and_then(f"{self.what} still runs, but: {why}")
            self._note("watches", "")
            if self._wait(CHECK_S):
                return None

    def _signs(
        self, child: Child, seen: dict[str, tuple[object, float]]
    ) -> tuple[tuple[str, object, float, str], ...]:
        """Of each sign of life: its name, its value now, how long it may stay unchanged, and what
        it means if it does."""
        life = self._life()
        facts: tuple[tuple[str, object, float, str], ...] = (
            ("beat", life and life.last_beat, NO_BEAT_S, "gives no sign of life"),
            ("turned", life and life.turned, STUCK_S, "hangs in its own code"),
            ("handing", life and life.handing_since, NO_BEAT_S, "hangs on one record"),
        )
        # A file that cannot be read is no sign of life.
        return tuple(
            (name, seen[name][0] if life is None and name in seen else value, limit, what)
            for name, value, limit, what in facts
        )

    def _end(self, child: Child) -> None:
        if child.poll() is not None:
            return
        child.terminate()
        end = self._steady() + STOP_S
        while child.poll() is None and self._steady() < end:
            time.sleep(0.05)
        if child.poll() is None:
            self._say(f"process {child.pid} does not end; killed")
            child.kill()
            while child.poll() is None and self._steady() < end + STOP_S:
                time.sleep(0.05)

    def _life(self) -> FeedLife | None:
        """None if the file cannot be read. That is then no sign of life."""
        try:
            return read_life(self.state)
        except (FeedMemoryError, OSError):
            return None

    # ------------------------------------------------------------ telling

    def _say_now_and_then(self, text: str) -> None:
        said, when = self._said
        if text != said or self._tick() - when >= SAY_AGAIN_S:
            self._said = (text, self._tick())
            self._say(text)

    def _note(self, state: str, why: str) -> None:
        tell_host("WATCHDOG=1")
        before, reason, when = self._noted
        state_why = f"{why} {self._pid}"
        if (state, state_why) == (before, reason) and self._tick() - when < BEAT_S:
            return
        note = Note(self._now().isoformat(), state, why, self.failures, self.starts, pid=self._pid)
        path = note_path(self.state)
        try:
            part = path.with_name(path.name + ".part")
            part.write_text(json.dumps(asdict(note)), encoding="utf-8")
            part.replace(path)
        except OSError as exc:
            if not self._cannot_note:
                self._say(f"cannot write {path}: {exc}")
            self._cannot_note = True
            return
        self._cannot_note = False
        self._noted = (state, state_why, self._tick())


class Beating(Child, Protocol):
    """A stage as its supervisor sees it."""

    def beats(self) -> int:
        """How many signs of life it has given."""
        ...

    def close(self) -> None: ...


class StageSupervisor(Supervisor):
    """One stage. It has no state file: `state` only names its note and its lock."""

    what = "the detector stage"

    def __init__(
        self,
        state: Path,
        start: Callable[[bool], Beating],
        *,
        obstacle: Callable[[], str | None],
        say: Callable[[str], None],
        wait: Callable[[float], bool],
        steady: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    ) -> None:
        super().__init__(
            state, start, obstacle=obstacle, say=say, wait=wait, steady=steady, now=now
        )
        if state.name == "cap":
            self.what = "the alert stage"

    def _signs(
        self, child: Child, seen: dict[str, tuple[object, float]]
    ) -> tuple[tuple[str, object, float, str], ...]:
        assert hasattr(child, "beats")
        return (("beat", child.beats(), NO_BEAT_S, "gives no sign of life"),)

    def _clock_is_wrong(self) -> str | None:
        return None  # it asks nobody for what it missed, so a wrong clock costs nothing here

    def _end(self, child: Child) -> None:
        super()._end(child)
        assert hasattr(child, "close")
        child.close()
