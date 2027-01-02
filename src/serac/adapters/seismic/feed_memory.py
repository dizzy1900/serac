"""What the live feed keeps on disk, so that a restart of the program loses as little as a break.

One SQLite file for one program, its servers and its streams. It holds, for each stream, how far
its records reached and by what each of the last records is known; for each server, how far it had
sent everything; and a sign of life every `BEAT_S`. No sample is in it. It is private to serac: no
published contract, and another version of serac may refuse it.

**A crash.** Every record is one transaction in SQLite's write-ahead log, made after the record was
handed over. So a program that dies leaves a whole file, and at most one record, the one that was
being handed over, comes a second time. After a power cut some more of the last may.

**What is refused**, with a reason and never by starting afresh in silence: a file that is damaged,
of another program or another version; one that was written for other servers or streams; one from
the future, because then a clock is wrong; and one that another program is using. `set_aside` puts a
file out of the way for whoever decides to begin anew.

**A file older than `TOO_OLD_S`** is not refused, because then nobody would listen until a person
came. The feed listens from now on, keeps its counts, and the file says since when nothing was heard
and that it was not asked for: a hole. `open_unattended` does the same for a damaged file, which it
puts aside, and if told to for one from the future.
"""

from __future__ import annotations

import contextlib
import fcntl
import sqlite3
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from serac.adapters.seismic.feed_numbers import (
    AHEAD_S,
    BEAT_S,
    LONGEST_PAUSE_S,
    SILENT_AFTER_S,
    STUCK_S,
    TOO_OLD_S,
)
from serac.errors import SeracError

APPLICATION_ID = 0x73657261  # "sera"
VERSION = 1
HUNG_S = SILENT_AFTER_S + LONGEST_PAUSE_S
"""The feed's loop never stands still for longer if it is in order."""
OURS = "serac live feed\n"
"""In the lock file, once the file beside it was opened as a file of this feed."""
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

SCHEMA = """
CREATE TABLE fact (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE asked (kind TEXT, name TEXT, PRIMARY KEY (kind, name)) WITHOUT ROWID;
CREATE TABLE stream (
    name TEXT PRIMARY KEY, first INTEGER, due INTEGER, arrived INTEGER NOT NULL,
    records INTEGER NOT NULL, gaps INTEGER NOT NULL, missing_s REAL NOT NULL
) WITHOUT ROWID;
CREATE TABLE server (name TEXT PRIMARY KEY, reached INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE number (
    server TEXT, network TEXT, station TEXT, number INTEGER NOT NULL,
    PRIMARY KEY (server, network, station)
) WITHOUT ROWID;
CREATE TABLE record (
    place INTEGER PRIMARY KEY, stream TEXT NOT NULL, mark BLOB NOT NULL, until INTEGER NOT NULL
);
CREATE UNIQUE INDEX record_mark ON record (stream, mark);
"""
HOLES = """
CREATE TABLE IF NOT EXISTS hole (
    place INTEGER PRIMARY KEY, since INTEGER, until INTEGER NOT NULL, why TEXT NOT NULL
)
"""
"""Not in `SCHEMA`, because files of version 1 that were written before have none."""
RECEIPTS = """
CREATE TABLE IF NOT EXISTS receipt (
    stream TEXT, mark BLOB, number TEXT NOT NULL, start INTEGER NOT NULL,
    moved INTEGER NOT NULL,
    PRIMARY KEY (stream, mark)
) WITHOUT ROWID
"""
"""By what number the consumer knows a record that it took. Not in `SCHEMA`, as `HOLES`."""


class FeedMemoryError(SeracError):
    """The file cannot be used, or not by this feed. What it holds was not changed. SQLite may
    have moved the last entries of its write-ahead log into it."""


class FeedFileDamagedError(FeedMemoryError):
    """It was a file of serac's feed, or could have been, and cannot be read any more."""


class FeedFileForeignError(FeedMemoryError):
    """Not a file of serac's feed, as far as can be seen. Perhaps of somebody else."""


class FeedFileFutureError(FeedMemoryError):
    """Written at a time still to come."""


class FeedFileBlockedError(FeedMemoryError):
    """Nothing is known to be wrong with the file, but it cannot be read or written now: the disk
    is full or fails, or another program holds the file. This may pass."""


@dataclass(frozen=True)
class Hole:
    """A time in which nobody listened, and that no server was asked for afterwards."""

    since: datetime | None
    """None if the file that knew it was lost."""
    until: datetime
    why: str


@dataclass
class StreamMemory:
    """How far one stream came."""

    arrived: datetime
    """When its last record arrived."""
    first: datetime | None = None
    """Start of its first record of all."""
    due: datetime | None = None
    """When its next sample is due."""
    records: int = 0
    gaps: int = 0
    missing_s: float = 0.0
    marks: dict[bytes, datetime] = field(default_factory=dict)
    """The records by which a repeated one is known, and when each ended; oldest first."""


@dataclass(frozen=True)
class Receipt:
    """A record that the consumer took."""

    number: str
    """By which the consumer knows it."""
    start: datetime
    end: datetime
    moved: bool
    """It was newer than all before it. Else nobody can ask for it by time."""


@dataclass
class Recalled:
    """What a feed gets back from an earlier run."""

    streaming_since: datetime | None
    last_beat: datetime
    forgotten: datetime | None
    streams: dict[str, StreamMemory]
    reached: dict[str, datetime]
    numbers: dict[str, dict[tuple[str, str], int]]
    server: str = ""
    """The one in use at the last sign of life."""
    hung: bool = False
    """The feed's loop had stood still for long at the last sign of life."""
    receipts: dict[tuple[str, bytes], Receipt] = field(default_factory=dict)
    """By stream and mark, in the order in which they were handed over. Kept over a hole, so that
    what the consumer has lost of them can still be counted."""
    hole: Hole | None = None
    """What came before is given up: nothing is to be asked for."""


@dataclass(frozen=True)
class FeedLife:
    """What the file says to somebody who runs the feed."""

    started: datetime | None
    last_beat: datetime | None
    ended: datetime | None
    """The feed stopped by itself or was stopped, and could still say so."""
    connected: bool
    server: str
    last_error: str
    no_record_since: datetime | None
    """When the last new record of all arrived, else when the feed began. Kept over restarts."""
    handing_since: datetime | None
    """The consumer had been busy with one record since then at the last sign of life."""
    streams: dict[str, StreamMemory | None]
    """None for one that never sent a record."""
    turned: datetime | None = None
    """When the feed's own loop last did anything, at the last sign of life. The signs of life come
    from a thread of their own and would go on while that loop hangs."""
    holes: tuple[Hole, ...] = ()
    lost_later: int = 0
    """Records that the consumer had taken and then lost. Each was asked for again or is counted in
    the gaps of its stream."""
    streaming_since: datetime | None = None
    sparse: frozenset[str] = frozenset()
    """Streams that lost much of the last hour."""

    def alive(self, now: datetime) -> bool:
        """A sign of life within three beats, and none after which it ended."""
        if self.last_beat is None or self.ended is not None:
            return False
        return -AHEAD_S <= (now - self.last_beat).total_seconds() <= 3 * BEAT_S and not self.hangs

    @property
    def hangs(self) -> bool:
        """The feed cannot go on, because what takes its records does not come back."""
        if self.last_beat is None:
            return False
        if self.handing_since is not None:
            return (self.last_beat - self.handing_since).total_seconds() > 3 * BEAT_S
        turned = self.turned
        return turned is not None and (self.last_beat - turned).total_seconds() > STUCK_S

    def newest_sample(self) -> datetime | None:
        """The end of the newest record of all streams."""
        return max((s.due for s in self.streams.values() if s and s.due), default=None)

    def quiet_streams(self, now: datetime, after_s: float) -> list[str]:
        """Those that have brought nothing, or nothing newer than that, for so long."""
        begin = self.streaming_since or now

        def heard(stream: StreamMemory | None) -> datetime:
            if stream is None or stream.due is None:
                return begin
            return min(stream.arrived, stream.due)

        return sorted(
            name
            for name, stream in self.streams.items()
            if name in self.sparse or (now - heard(stream)).total_seconds() > after_s
        )

    def silent_s(self, now: datetime) -> float:
        since = self.no_record_since
        return float("inf") if since is None else (now - since).total_seconds()


def _us(when: datetime) -> int:
    return (when - EPOCH) // timedelta(microseconds=1)


def _time(value: int | str | None) -> datetime | None:
    return None if value is None else EPOCH + timedelta(microseconds=int(value))


def _known(value: int | str | None) -> datetime:
    found = _time(value)
    if found is None:
        raise ValueError("a time is missing")
    return found


def _check_kind(db: sqlite3.Connection, path: Path) -> None:
    (kind,) = db.execute("PRAGMA application_id").fetchone()
    (version,) = db.execute("PRAGMA user_version").fetchone()
    if kind != APPLICATION_ID:
        raise FeedFileForeignError(f"{path}: not a file of serac's live feed")
    if version != VERSION:
        raise FeedMemoryError(
            f"{path}: written by another version of serac (file {version}, here {VERSION})"
        )


@contextlib.contextmanager
def _readable(path: Path) -> Iterator[None]:
    try:
        yield
    except sqlite3.OperationalError as exc:
        raise FeedFileBlockedError(f"{path}: cannot be used now: {exc}") from exc
    except (sqlite3.Error, ValueError, TypeError, KeyError, OverflowError) as exc:
        foreign = getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_NOTADB
        kind = FeedFileForeignError if foreign else FeedFileDamagedError
        raise kind(f"{path}: damaged, or not a file of serac's live feed: {exc}") from exc


class FeedMemory:
    """The file, open for the one feed that writes it. Safe to use from two threads."""

    def __init__(
        self,
        path: Path,
        *,
        servers: Iterable[str],
        streams: Iterable[str],
        now: datetime,
        despite_clock: bool = False,
        lost: str | None = None,
    ) -> None:
        """`despite_clock` takes a file from the future for one that is too old. `lost` says why
        an older file is gone, which makes a hole in a new one."""
        self.path = path
        self._despite_clock = despite_clock
        self._lost = lost
        self._write = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        # A file of its own: closing any other handle of a database drops SQLite's locks on it.
        self._lock = path.with_name(path.name + ".lock").open("a")
        try:
            try:
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise FeedFileBlockedError(f"{path}: another program is using it") from None
            asked = {("server", s) for s in servers} | {("stream", s) for s in streams}
            with _readable(path):
                self._db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
            try:
                with _readable(path):
                    self.recalled = self._open(asked, now)
                self._mark_as_ours()
            except BaseException:
                self._db.close()
                raise
        except BaseException:
            self._lock.close()
            raise

    def _mark_as_ours(self) -> None:
        """So that `open_unattended` knows later that a file it cannot read was not another's."""
        with contextlib.suppress(OSError):  # the disk may be full
            if not self._lock.tell():
                self._lock.write(OURS)
                self._lock.flush()

    def _open(self, asked: set[tuple[str, str]], now: datetime) -> Recalled | None:
        db, path = self._db, self.path
        (tables,) = db.execute("SELECT count(*) FROM sqlite_master").fetchone()
        (kind,) = db.execute("PRAGMA application_id").fetchone()
        (version,) = db.execute("PRAGMA user_version").fetchone()
        new = (tables, kind, version) == (0, 0, 0)
        hole: Hole | None = None
        if not new:
            _check_kind(db, path)
            ((state,),) = db.execute("PRAGMA quick_check(1)").fetchall()
            if state != "ok":
                raise FeedFileDamagedError(f"{path}: damaged: {state}")
            before = {(k, n) for k, n in db.execute("SELECT kind, name FROM asked")}
            if before != asked:
                differ = ", ".join(sorted(f"{k} {n}" for k, n in before ^ asked))
                raise FeedMemoryError(f"{path}: written for other servers or streams: {differ}")
            recalled = self._read()
            newest = max(
                [recalled.last_beat, *(s.arrived for s in recalled.streams.values())],
            )
            age = (now - newest).total_seconds()
            if age < -AHEAD_S:
                why = f"the state was written at {newest}, still to come: a clock was wrong"
                if not self._despite_clock:
                    raise FeedFileFutureError(
                        f"{path}: written at {newest}, which is still to come: a clock is wrong"
                    )
                hole = Hole(None, now, why)
            elif age > TOO_OLD_S:
                hole = Hole(newest, now, f"the state was {age / 86_400:.1f} days old")
        elif self._lost is not None:
            hole = Hole(None, now, self._lost)
        # Set only now, because it writes to the file.
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        if new:

            def make() -> None:  # all of it or nothing: half a file would be refused
                for statement in SCHEMA.split(";"):
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                db.execute(f"PRAGMA user_version = {VERSION}")
                db.executemany("INSERT INTO asked VALUES (?, ?)", sorted(asked))
                self._facts(streaming_since=str(_us(now)), beat=str(_us(now)))

            self._in_one(make)

        def write() -> None:
            db.execute(HOLES)
            db.execute(RECEIPTS)
            self._facts(started=str(_us(now)))
            db.execute("DELETE FROM fact WHERE name IN ('ended', 'handing_since')")
            if hole is not None:
                self._facts(beat=str(_us(now)))  # else the next start finds the same hole again
                db.execute(
                    "INSERT INTO hole (since, until, why) VALUES (?, ?, ?)",
                    (None if hole.since is None else _us(hole.since), _us(hole.until), hole.why),
                )
                if not new:
                    self._forget(recalled, hole)

        self._in_one(write)
        return None if new else recalled

    def _forget(self, recalled: Recalled, hole: Hole) -> None:
        """Keep the counts, and nothing that says where to go on."""
        for name, stream in recalled.streams.items():
            if stream.due is not None and hole.since is not None and hole.until > stream.due:
                stream.gaps += 1
                stream.missing_s += (hole.until - stream.due).total_seconds()
            stream.arrived = min(stream.arrived, hole.until)
            stream.first = stream.due = None
            stream.marks = {}
            self._put(name, stream)
        for table in ("record", "server", "number", "receipt"):
            self._db.execute(f"DELETE FROM {table}")
        self._db.execute("DELETE FROM fact WHERE name = 'forgotten'")
        self._facts(streaming_since=str(_us(hole.until)))
        recalled.streaming_since = recalled.forgotten = None
        recalled.reached, recalled.numbers, recalled.hole = {}, {}, hole

    def _read(self) -> Recalled:
        db = self._db
        facts = dict(db.execute("SELECT name, value FROM fact"))
        streams = _streams(db)
        beat = _known(facts["beat"])
        for stream in streams.values():  # noted while the clock was ahead; it is right again
            if (stream.arrived - beat).total_seconds() > AHEAD_S:
                stream.arrived = beat
        for name, mark, until in db.execute(
            "SELECT stream, mark, until FROM record ORDER BY place"
        ):
            streams[name].marks[mark] = _known(until)
        (known,) = db.execute(
            "SELECT count(*) FROM sqlite_master WHERE name = 'receipt'"
        ).fetchone()
        receipts: dict[tuple[str, bytes], Receipt] = {}
        if known:
            for name, mark, number, start, moved, until in db.execute(
                "SELECT stream, mark, number, start, moved, until FROM receipt "
                "JOIN record USING (stream, mark) ORDER BY place"
            ):
                receipts[name, mark] = Receipt(number, _known(start), _known(until), bool(moved))
        numbers: dict[str, dict[tuple[str, str], int]] = {}
        for server, network, station, number in db.execute("SELECT * FROM number"):
            numbers.setdefault(server, {})[network, station] = number
        return Recalled(
            streaming_since=_known(facts["streaming_since"]),
            last_beat=beat,
            forgotten=_time(facts.get("forgotten")),
            streams=streams,
            reached={s: _known(r) for s, r in db.execute("SELECT name, reached FROM server")},
            numbers=numbers,
            receipts=receipts,
            server=facts.get("server", ""),
            hung=not facts.get("handing_since")
            and _us(beat) - int(facts.get("turned", _us(beat))) > HUNG_S * 1_000_000,
        )

    def _in_one(self, work: Callable[[], None]) -> None:
        """All that `work` writes, or nothing. Afterwards no transaction is open and the lock is
        free, whatever ended it.

        Not a context manager. A program that is told to stop gets its `SystemExit` between any two
        steps of Python, so also just after BEGIN, or while a generator has given its turn to the
        body. Both left the transaction open. Then `close` could not write that the feed had ended,
        and it read as alive (gap 337)."""
        with self._write:
            try:
                self._db.execute("BEGIN IMMEDIATE")
                work()
                self._db.execute("COMMIT")
            except BaseException:
                # SQLite has ended it itself if the disk is full. Left open, no later record could
                # be written.
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def _facts(self, **facts: str) -> None:
        self._db.executemany("INSERT OR REPLACE INTO fact VALUES (?, ?)", list(facts.items()))

    def _put(self, name: str, stream: StreamMemory) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO stream VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                name,
                None if stream.first is None else _us(stream.first),
                None if stream.due is None else _us(stream.due),
                _us(stream.arrived),
                stream.records,
                stream.gaps,
                stream.missing_s,
            ),
        )

    def note(
        self,
        name: str,
        stream: StreamMemory,
        mark: bytes,
        until: datetime,
        *,
        dropped: bytes | None = None,
        forgotten: datetime | None = None,
        reached: tuple[str, datetime] | None = None,
        number: tuple[str, str, str, int] | None = None,
        receipt: Receipt | None = None,
    ) -> None:
        """One record that was handed over, all of it or nothing."""
        db = self._db

        def write() -> None:
            self._put(name, stream)
            db.execute(
                "INSERT OR REPLACE INTO record (stream, mark, until) VALUES (?, ?, ?)",
                (name, mark, _us(until)),
            )
            if receipt is not None:
                db.execute(
                    "INSERT OR REPLACE INTO receipt VALUES (?, ?, ?, ?, ?)",
                    (name, mark, receipt.number, _us(receipt.start), receipt.moved),
                )
            if dropped is not None:
                db.execute("DELETE FROM record WHERE stream = ? AND mark = ?", (name, dropped))
                db.execute("DELETE FROM receipt WHERE stream = ? AND mark = ?", (name, dropped))
            if forgotten is not None:
                self._facts(forgotten=str(_us(forgotten)))
            if reached is not None:
                db.execute(
                    "INSERT OR REPLACE INTO server VALUES (?, ?)", (reached[0], _us(reached[1]))
                )
            if number is not None:
                # Of the server in use only: later the numbers of another mean nothing.
                db.execute("DELETE FROM number WHERE server != ?", (number[0],))
                db.execute("INSERT OR REPLACE INTO number VALUES (?, ?, ?, ?)", number)

        self._in_one(write)

    def take_back(self, lost: Mapping[str, tuple[StreamMemory, list[bytes]]]) -> None:
        """The consumer has lost these records: they are not known any more, and their streams go
        on from before them. All of it or nothing."""

        def write() -> None:
            for name, (stream, marks) in lost.items():
                self._put(name, stream)
                for table in ("record", "receipt"):
                    self._db.executemany(
                        f"DELETE FROM {table} WHERE stream = ? AND mark = ?",
                        [(name, mark) for mark in marks],
                    )
            count = sum(len(marks) for _, marks in lost.values())
            self._db.execute("INSERT OR IGNORE INTO fact VALUES ('lost_later', '0')")
            self._db.execute(
                "UPDATE fact SET value = CAST(value AS INTEGER) + ? WHERE name = 'lost_later'",
                (count,),
            )

        self._in_one(write)

    def beat(
        self,
        now: datetime,
        *,
        connected: bool,
        server: str,
        last_error: str | None,
        handing_since: datetime | None = None,
        turned: datetime | None = None,
        sparse: Iterable[str] = (),
    ) -> None:
        """A sign of life, also when no record comes. `handing_since` is when the consumer got the
        record that it has not given back yet, `turned` when the feed's loop last did anything."""

        def write() -> None:
            self._facts(
                beat=str(_us(now)),
                connected=str(int(connected)),
                server=server,
                last_error=last_error or "",
                handing_since="" if handing_since is None else str(_us(handing_since)),
                turned=str(_us(turned or now)),
                sparse="\n".join(sorted(sparse)),
            )
            # Written while the clock was ahead. Left, a stream that never sent would be missed
            # only when that time has come.
            self._db.execute(
                "UPDATE fact SET value = ? WHERE name = 'streaming_since' "
                "AND CAST(value AS INTEGER) > ?",
                (str(_us(now)), _us(now)),
            )

        self._in_one(write)

    def close(self, now: datetime | None = None) -> None:
        """`now` says that the feed ended in order. Without it the file just stops."""
        if self._lock.closed:
            return
        try:
            if now is not None:

                def write() -> None:
                    self._facts(ended=str(_us(now)), connected="0")

                self._in_one(write)
        finally:
            with self._write:
                self._db.close()
            self._lock.close()


def _streams(db: sqlite3.Connection) -> dict[str, StreamMemory]:
    return {
        name: StreamMemory(
            first=_time(first),
            due=_time(due),
            arrived=_known(arrived),
            records=records,
            gaps=gaps,
            missing_s=missing_s,
        )
        for name, first, due, arrived, records, gaps, missing_s in db.execute(
            "SELECT name, first, due, arrived, records, gaps, missing_s FROM stream"
        )
    }


def read_life(path: Path) -> FeedLife:
    """What the file says now. Changes nothing in it, and may be asked while the feed runs. SQLite
    may leave its own two files beside one that nobody uses."""
    if not path.is_file():
        raise FeedMemoryError(f"{path}: no such file")
    with _readable(path):
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            db.execute("BEGIN")  # one state, and not one for each question
            _check_kind(db, path)
            facts: Mapping[str, str] = dict(db.execute("SELECT name, value FROM fact"))
            asked = [n for (n,) in db.execute("SELECT name FROM asked WHERE kind = 'stream'")]
            streams = _streams(db)
            (has_holes,) = db.execute(
                "SELECT count(*) FROM sqlite_master WHERE name = 'hole'"
            ).fetchone()
            holes = (
                db.execute("SELECT since, until, why FROM hole ORDER BY place").fetchall()
                if has_holes
                else []
            )
        finally:
            db.close()
        beat = _known(facts["beat"])
        # A time far after the last sign of life was noted while the clock was ahead.
        arrived = [
            s.arrived for s in streams.values() if (s.arrived - beat).total_seconds() <= AHEAD_S
        ]
        return FeedLife(
            started=_time(facts.get("started")),
            last_beat=beat,
            handing_since=_time(facts.get("handing_since") or None),
            ended=_time(facts.get("ended")),
            connected=facts.get("connected") == "1",
            server=facts.get("server", ""),
            last_error=facts.get("last_error", ""),
            no_record_since=max(arrived, default=_time(facts.get("streaming_since"))),
            streams={name: streams.get(name) for name in asked},
            turned=_time(facts.get("turned")),
            holes=tuple(Hole(_time(since), _known(until), why) for since, until, why in holes),
            streaming_since=_time(facts.get("streaming_since")),
            sparse=frozenset(facts.get("sparse", "").split("\n")) - {""},
            lost_later=int(facts.get("lost_later", "0")),
        )


def set_aside(path: Path, now: datetime) -> Path | None:
    """Rename the file, so that the next feed begins without a memory. Deletes nothing.

    The files beside it that SQLite keeps go with it: they hold its last records. The file itself
    goes first, so that a crash in between leaves no half of it under the old name.
    """
    with path.with_name(path.name + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FeedFileBlockedError(f"{path}: another program is using it") from None
        if not path.exists():
            return None
        aside = path.with_name(f"{path.name}.{now:%Y%m%dT%H%M%S%f}Z.old")
        for end in ("", "-wal", "-shm"):
            part = path.with_name(path.name + end)
            if part.exists():
                part.rename(aside.with_name(aside.name + end))
        return aside


def open_unattended(
    path: Path,
    *,
    servers: Iterable[str],
    streams: Iterable[str],
    now: datetime,
    despite_clock: bool = False,
) -> tuple[FeedMemory, Path | None]:
    """Open the file when no person is there to decide. A damaged one is put aside, and where it
    went is the second thing returned. What is foreign stays as it is and is refused, unless this
    feed has worked on a file of that name before: then it is that file, spoiled at its beginning.
    A file that is gone or empty, though there was one, makes a hole too."""
    servers, streams = list(servers), list(streams)
    try:
        ours = path.with_name(path.name + ".lock").read_text(encoding="utf-8") == OURS
    except (OSError, ValueError):
        ours = False
    gone = ours and (not path.exists() or path.stat().st_size == 0)

    def begin(lost: str | None, despite: bool) -> FeedMemory:
        return FeedMemory(
            path, servers=servers, streams=streams, now=now, despite_clock=despite, lost=lost
        )

    try:
        return begin("the state file was gone or empty" if gone else None, despite_clock), None
    except (FeedFileDamagedError, FeedFileForeignError) as exc:
        if isinstance(exc, FeedFileForeignError) and not ours:
            raise
        aside = set_aside(path, now)
        return begin(f"the state was lost: {exc}", False), aside
