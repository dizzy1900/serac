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
the future, because then a clock is wrong; one that is older than `TOO_OLD_S`; and one that another
program is using. `set_aside` puts a file out of the way for whoever decides to begin anew.
"""

from __future__ import annotations

import contextlib
import fcntl
import sqlite3
import threading
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from serac.errors import SeracError

APPLICATION_ID = 0x73657261  # "sera"
VERSION = 1
BEAT_S = 30.0
TOO_OLD_S = 86_400.0
"""A judgement. After more than a day, what was missed is a matter for an archive, and asking a live
server for days of every stream would burden it."""
AHEAD_S = 60.0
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


class FeedMemoryError(SeracError):
    """The file cannot be used, or not by this feed. What it holds was not changed. SQLite may
    have moved the last entries of its write-ahead log into it."""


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


@dataclass
class Recalled:
    """What a feed gets back from an earlier run."""

    streaming_since: datetime
    last_beat: datetime
    forgotten: datetime | None
    streams: dict[str, StreamMemory]
    reached: dict[str, datetime]
    numbers: dict[str, dict[tuple[str, str], int]]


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

    def alive(self, now: datetime) -> bool:
        """A sign of life within three beats, and none after which it ended."""
        if self.last_beat is None or self.ended is not None:
            return False
        return -AHEAD_S <= (now - self.last_beat).total_seconds() <= 3 * BEAT_S and not self.hangs

    @property
    def hangs(self) -> bool:
        """The feed cannot go on, because what takes its records does not come back."""
        if self.last_beat is None or self.handing_since is None:
            return False
        return (self.last_beat - self.handing_since).total_seconds() > 3 * BEAT_S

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
        raise FeedMemoryError(f"{path}: not a file of serac's live feed")
    if version != VERSION:
        raise FeedMemoryError(
            f"{path}: written by another version of serac (file {version}, here {VERSION})"
        )


@contextlib.contextmanager
def _readable(path: Path) -> Iterator[None]:
    try:
        yield
    except (sqlite3.Error, ValueError, TypeError, KeyError, OverflowError) as exc:
        raise FeedMemoryError(
            f"{path}: damaged, or not a file of serac's live feed: {exc}"
        ) from exc


class FeedMemory:
    """The file, open for the one feed that writes it. Safe to use from two threads."""

    def __init__(
        self, path: Path, *, servers: Iterable[str], streams: Iterable[str], now: datetime
    ) -> None:
        self.path = path
        self._write = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        # A file of its own: closing any other handle of a database drops SQLite's locks on it.
        self._lock = path.with_name(path.name + ".lock").open("a")
        try:
            try:
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise FeedMemoryError(f"{path}: another program is using it") from None
            asked = {("server", s) for s in servers} | {("stream", s) for s in streams}
            with _readable(path):
                self._db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
            try:
                with _readable(path):
                    self.recalled = self._open(asked, now)
            except BaseException:
                self._db.close()
                raise
        except BaseException:
            self._lock.close()
            raise

    def _open(self, asked: set[tuple[str, str]], now: datetime) -> Recalled | None:
        db, path = self._db, self.path
        (tables,) = db.execute("SELECT count(*) FROM sqlite_master").fetchone()
        (kind,) = db.execute("PRAGMA application_id").fetchone()
        (version,) = db.execute("PRAGMA user_version").fetchone()
        new = (tables, kind, version) == (0, 0, 0)
        if not new:
            _check_kind(db, path)
            ((state,),) = db.execute("PRAGMA quick_check(1)").fetchall()
            if state != "ok":
                raise FeedMemoryError(f"{path}: damaged: {state}")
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
                raise FeedMemoryError(
                    f"{path}: written at {newest}, which is still to come: a clock is wrong"
                )
            if age > TOO_OLD_S:
                raise FeedMemoryError(
                    f"{path}: too old: last written at {newest}, {age / 86_400:.1f} days ago"
                )
        # Set only now, because it writes to the file.
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        if new:
            with self._transaction():  # all of it or nothing: half a file would be refused
                for statement in SCHEMA.split(";"):
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                db.execute(f"PRAGMA user_version = {VERSION}")
                db.executemany("INSERT INTO asked VALUES (?, ?)", sorted(asked))
                self._facts(streaming_since=str(_us(now)), beat=str(_us(now)))
        with self._transaction():
            self._facts(started=str(_us(now)))
            db.execute("DELETE FROM fact WHERE name = 'ended'")
        return None if new else recalled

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
        )

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[None]:
        with self._write:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._db.execute("COMMIT")

    def _facts(self, **facts: str) -> None:
        self._db.executemany("INSERT OR REPLACE INTO fact VALUES (?, ?)", list(facts.items()))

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
    ) -> None:
        """One record that was handed over, all of it or nothing."""
        db = self._db
        with self._transaction():
            db.execute(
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
            db.execute(
                "INSERT OR REPLACE INTO record (stream, mark, until) VALUES (?, ?, ?)",
                (name, mark, _us(until)),
            )
            if dropped is not None:
                db.execute("DELETE FROM record WHERE stream = ? AND mark = ?", (name, dropped))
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

    def beat(
        self,
        now: datetime,
        *,
        connected: bool,
        server: str,
        last_error: str | None,
        handing_since: datetime | None = None,
    ) -> None:
        """A sign of life, also when no record comes. `handing_since` is when the consumer got the
        record that it has not given back yet."""
        with self._transaction():
            self._facts(
                beat=str(_us(now)),
                connected=str(int(connected)),
                server=server,
                last_error=last_error or "",
                handing_since="" if handing_since is None else str(_us(handing_since)),
            )

    def close(self, now: datetime | None = None) -> None:
        """`now` says that the feed ended in order. Without it the file just stops."""
        if self._lock.closed:
            return
        try:
            if now is not None:
                with self._transaction():
                    self._facts(ended=str(_us(now)), connected="0")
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
            raise FeedMemoryError(f"{path}: another program is using it") from None
        if not path.exists():
            return None
        aside = path.with_name(f"{path.name}.{now:%Y%m%dT%H%M%S%f}Z.old")
        for end in ("", "-wal", "-shm"):
            part = path.with_name(path.name + end)
            if part.exists():
                part.rename(aside.with_name(aside.name + end))
        return aside
