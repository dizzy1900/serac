"""How late live seismic records arrive, and how often they stop (gap 193).

`run` listens with serac's own client (`SeedLinkFeed`), one connection for each server, and
writes one line of times per record. It keeps no sample and ends by itself. Started again with the
same log after a crash, it goes on and writes the interruption down.

    python scripts/live_reception.py run --seconds 604800 --out LOG.csv
    python scripts/live_reception.py look --log LOG.csv
    python scripts/live_reception.py week --log LOG.csv --out reports/live_reception/week

`week` makes the figures that `reports/live_reception/PLAN_WEEK.md` fixed before the week began.
`sum` and `live` read the log of the four hours of 31 December 2026, which had another form:
`sum` made `reports/live_reception/summary.json` by the rules of `PLAN.md`, and `live` asks those
hours whether a station is live by the week's stricter rule (gap 197).

It is a measurement, no detector, and it proves no 180 s.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import fcntl
import hashlib
import json
import logging
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from array import array
from collections import Counter, defaultdict, deque
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy.ndimage import maximum_filter1d

from serac.adapters.seismic import seedlink
from serac.adapters.seismic.seedlink import SeedLinkFeed
from serac.domain.seismic import SeismicTrace, Sncl

SERVERS = {
    "rtserve.earthscope.org:18000": [
        "NK.KKN..BHZ",
        "IO.EVN..HHZ",
        "IN.SHL..HHZ",
        "II.NIL.10.BHZ",
        "II.NIL.10.LHZ",
        "II.AAK.00.BHZ",
        "II.AAK.00.LHZ",
        "KR.FRU1..BHZ",
        "KR.ARLS.00.HHZ",
        "KR.BOOM..BHZ",
        "KR.DRK.00.HHZ",
        "TJ.MANEM.00.HHZ",
        "TJ.MURGB.00.HHZ",
        "QZ.SHLS.00.HHZ",
        "QZ.SHLS.00.LHZ",
        "IU.ANMO.10.HHZ",
    ],
    "geofon.gfz.de:18000": ["IO.EVN..HHZ", "IO.EVN..BHZ", "GE.WLF..HHZ", "GE.WLF..LHZ"],
    "rtserve.resif.fr:18000": ["G.SSB.10.HHZ", "G.SSB.10.LHZ"],
}
EARTHSCOPE = "rtserve.earthscope.org:18000"
YARDSTICK = ("IU.ANMO", "GE.WLF", "G.SSB")
GROUPS = {
    "northern Kyrgyzstan": ("II.AAK.00.BHZ", "KR.FRU1..BHZ", "KR.ARLS.00.HHZ"),
    "Nepal": ("NK.KKN..BHZ", "IO.EVN..HHZ", "IN.SHL..HHZ"),
}
MAIN = (
    *("NK.KKN..BHZ", "IO.EVN..HHZ", "IN.SHL..HHZ", "II.NIL.10.BHZ", "II.AAK.00.BHZ"),
    *("KR.FRU1..BHZ", "KR.ARLS.00.HHZ", "KR.BOOM..BHZ", "KR.DRK.00.HHZ"),
    *("TJ.MANEM.00.HHZ", "TJ.MURGB.00.HHZ", "QZ.SHLS.00.HHZ"),
)
"""The main streams of the twelve Asian stations, all through EarthScope."""
WEEK_GROUPS = GROUPS | {"HHZ only": ("KR.ARLS.00.HHZ", "KR.DRK.00.HHZ", "QZ.SHLS.00.HHZ")}

# Listening
FIRST_LINE = "# serac live reception log 2: times of records and no sample"
FLUSH_S = 30.0
BEAT_S = 60.0
CLOCK_EVERY_S = 1800.0
CLOCK_AGAIN_S = 300.0
CLOCK_SERVER = "time.apple.com"
JUMP_S = 0.5
STALL_S = 5.0
LARGEST_LOG = 290_000_000
LEAST_DISK = 5_000_000_000
RESTART_S = (30.0, 300.0)
"""Pause after an error in serac's own code: the first, and the longest it doubles to."""

# Summing up
WARM_UP_S = 600
SETTLE_S = 300
LONGEST_WAIT_S = {"HHZ": 600, "BHZ": 600, "LHZ": 3600}
LINE_DEAD_S = 30
DAY_S = 86_400
SIGNAL_S = 60
LATE_S = 60
LIVE_SHARE = 0.95
TAIL_S = 600
QUIET_S = {"HHZ": 60, "BHZ": 60, "LHZ": 600}
COLUMNS = ("kind", "at", "server", "stream", "first_sample", "last_sample", "samples", "rate")

MINUTE_COLUMNS = (
    "server",
    "stream",
    "minute_utc",
    "records",
    "delay_min_s",
    "delay_median_s",
    "delay_max_s",
    "seconds_of_signal",
    "oldest_age_s",
    "seconds_at_most_60_s_old",
)


# ---------------------------------------------------------------- listening


def steady() -> float:
    """Seconds that no setting of the clock changes and that go on while the computer sleeps."""
    boot = getattr(time, "CLOCK_BOOTTIME", None)  # Linux; there RAW stops in sleep
    return time.clock_gettime(time.CLOCK_MONOTONIC_RAW if boot is None else boot)


class Log:
    """One CSV for everything, so that records and events keep their order.

    Only whole lines count: what a crash left of the last one is cut off when the log is opened
    again. The lock lets no second program write, or connect, for the same log.
    """

    def __init__(self, path: Path) -> None:
        self._file = path.open("a+b")
        try:
            fcntl.flock(self._file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"{path}: another program is writing this log") from None
        self._lock = threading.Lock()
        # Before anything is cut: is it ours at all?
        self._file.seek(0)
        head = self._file.read(4096)
        ours = FIRST_LINE.encode() + b"\n"
        if not (head.startswith(ours) or ours.startswith(head)):
            raise SystemExit(f"{path}: not a log of this program")
        size, back = self._file.seek(0, os.SEEK_END), 65536
        while True:
            self._file.seek(max(0, size - back))
            tail = self._file.read()
            if back >= size or tail.count(b"\n") > 1:
                break
            back *= 8
        self.cut = len(tail) - (tail.rfind(b"\n") + 1)
        if self.cut:
            self._file.truncate(size - self.cut)
        self._file.seek(0)
        self.first_rows = [self._file.readline().decode(errors="replace") for _ in range(2)]
        lines = [x for x in tail[: len(tail) - self.cut].split(b"\n") if x.count(b",") >= 1]
        self.last_at = float(lines[-1].split(b",")[1]) if lines else None
        self.new = not self.first_rows[1].endswith("\n")
        if self.new:  # nothing yet, or a crash before the plan was written
            self._file.truncate(0)
            self._file.write(ours)

    def write(self, kind: str, at: float, *rest: object) -> None:
        cells = [" ".join(str(x).split()) for x in rest]
        cells = ['"' + x.replace('"', "'") + '"' if "," in x or '"' in x else x for x in cells]
        with self._lock:
            self._file.write(",".join([kind, f"{at:.3f}", *cells]).encode() + b"\n")

    def flush(self) -> int:
        """To the disk, so that a crash loses at most what came since. Gives the size."""
        with self._lock:
            self._file.flush()
            size = self._file.tell()
        os.fsync(self._file.fileno())
        if hasattr(fcntl, "F_FULLFSYNC"):  # macOS: also out of the disk's own memory
            with contextlib.suppress(OSError):
                fcntl.fcntl(self._file.fileno(), fcntl.F_FULLFSYNC)
        return size


class Messages(logging.Handler):
    """What the feed and ObsPy warn of."""

    def __init__(self, log: Log) -> None:
        super().__init__(logging.WARNING)
        self._log = log

    def emit(self, record: logging.LogRecord) -> None:
        self._log.write("message", record.created, record.threadName or "", record.getMessage())


def watched(log: Log, number: int, lost: threading.Event) -> Callable[[str], Any]:
    """ObsPy's client, with a row for each try, each open connection and each lost one."""

    def factory(server: str) -> Any:
        log.write("try", time.time(), number)
        client: Any = seedlink.obspy_client_factory(server)
        plain = client.run

        def run() -> None:
            log.write("open", time.time(), number)
            why = "the server ended the stream"
            try:
                plain()
            except BaseException as error:
                why = repr(error)
                raise
            finally:
                log.write("lost", time.time(), number, why)
                lost.set()

        client.run = run
        return client

    return factory


def listen(number: int, log: Log, lost: threading.Event) -> None:
    """Never returns. An error in serac's own code is written down, and a new feed begins."""
    server, streams = list(SERVERS.items())[number]
    numbers = {key: i for i, (_, key) in enumerate(asked_streams()) if _ == server}

    def keep(chunk: SeismicTrace) -> None:
        at = time.time()
        first = f"{chunk.start_time_utc.timestamp():.3f}"
        log.write(
            "r", at, numbers[chunk.sncl.key], first, chunk.npts, f"{chunk.sampling_rate_hz:g}"
        )

    pause = RESTART_S[0]
    while True:
        feed = SeedLinkFeed(server, client_factory=watched(log, number, lost))
        feed.subscribe([Sncl.from_key(key) for key in streams])
        began = steady()
        try:
            feed.run(keep, max_chunks=None)
            why = "the feed returned"
        except Exception as error:
            why = repr(error)
        log.write("failed", time.time(), number, why)
        pause = RESTART_S[0] if steady() - began > 3600 else pause
        time.sleep(pause)
        pause = min(2 * pause, RESTART_S[1])


def asked_streams() -> list[tuple[str, str]]:
    return [(server, key) for server, keys in SERVERS.items() for key in keys]


def read_time_server() -> tuple[str, str]:
    """Offset of this computer's clock and its uncertainty. Without -s or -S, sntp sets nothing."""
    try:
        done = subprocess.run(
            ["/usr/bin/sntp", CLOCK_SERVER], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return "", ""
    found = re.search(r"([+-]\d+\.\d+) \+/- (\d+\.\d+)", done.stdout)
    return (found[1], found[2]) if found else ("", "")


class Clocks:
    """Notices, once a second, a clock that was set and a computer that stood still."""

    def __init__(self, log: Log) -> None:
        self._log = log
        self.apart = time.time() - steady()
        self.seen_at = time.time()
        self.latest = 0.0
        self.asked = -math.inf
        self.wanted = True
        self._asking: threading.Thread | None = None

    def tick(self) -> None:
        """Sleeps for a second and looks what happened meanwhile."""
        before = steady()
        time.sleep(1.0)
        now, wall = steady(), time.time()
        late = now - before - 1.0
        self.latest = max(self.latest, late)
        if late > STALL_S:
            self._log.write("stall", wall, f"{self.seen_at:.3f}", f"{late:.1f}")
        if abs(wall - now - self.apart) > JUMP_S:
            self._log.write("jump", wall, f"{self.seen_at:.3f}", f"{wall - now - self.apart:.3f}")
            self.wanted, self.asked = True, -math.inf
        self.apart, self.seen_at = wall - now, wall

    def ask(self) -> None:
        """At most one question at a time, and at most one in `CLOCK_AGAIN_S` but for a jump."""
        since = steady() - self.asked
        if self._asking is not None and self._asking.is_alive():
            return
        if since >= CLOCK_EVERY_S or (self.wanted and since >= CLOCK_AGAIN_S):
            self.wanted, self.asked = False, steady()
            self._asking = threading.Thread(target=self._answer, daemon=True)
            self._asking.start()

    def _answer(self) -> None:
        offset, unsure = read_time_server()
        if abs(time.time() - steady() - self.apart) > JUMP_S / 2:
            offset = unsure = ""  # the clock was set meanwhile: `tick` asks again
        self._log.write("clock", time.time(), offset, unsure)


def run(seconds: float, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    log = Log(out)
    start = time.time()
    plan = {
        "seconds": seconds,
        "streams": asked_streams(),
        "code_sha256": {p.name: sha256(p) for p in (Path(__file__), Path(seedlink.__file__))},
    }
    if log.new:
        log.write("run", start, json.dumps(plan).replace('"', "'"))
    else:
        begun, before = read_plan(log.first_rows[1])
        if before["seconds"] != seconds or before["streams"] != [list(x) for x in plan["streams"]]:
            raise SystemExit(f"{out}: this log was begun with another length or other streams")
        if start >= begun + seconds:
            raise SystemExit(f"{out}: the time of this log is over")
        log.write("resume", start, f"{log.last_at:.3f}", log.cut, json.dumps(plan["code_sha256"]))
        # Never longer than planned, also if this clock stands before the log's last row.
        seconds = min(seconds, begun + seconds - max(start, log.last_at or start))
    stopped = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stopped.set())
    signal.signal(signal.SIGHUP, signal.SIG_IGN)  # the terminal may go
    for name in ("obspy.clients.seedlink", "serac.adapters.seismic.seedlink"):
        logger = logging.getLogger(name)
        logger.addHandler(Messages(log))
        logger.setLevel(logging.WARNING)
        logger.propagate = False
    until, lost, clocks = steady() + seconds, threading.Event(), Clocks(log)
    log.flush()
    for number, server in enumerate(SERVERS):
        threading.Thread(target=listen, args=(number, log, lost), name=server, daemon=True).start()
    flushed = beat = steady()
    size, why = 0, ""
    while not why:
        clocks.tick()
        if lost.is_set():
            lost.clear()
            clocks.wanted = True
        clocks.ask()
        now = steady()
        if now - beat >= BEAT_S:
            used = f"{time.process_time():.1f}"
            log.write("beat", time.time(), f"{now:.1f}", f"{clocks.latest:.2f}", used)
            beat, clocks.latest = now, 0.0
        if now - flushed >= FLUSH_S:
            size, flushed = log.flush(), now
        if now >= until:
            why = "the time is over"
        elif stopped.is_set():
            why = "stopped by a signal"
        elif size >= LARGEST_LOG:
            why = "the log is as large as it may be"
        elif shutil.disk_usage(out.parent).free < LEAST_DISK:
            why = "less than 5 GB of disk are free"
    log.write("end", time.time(), why, f"{time.process_time():.1f}")
    log.flush()
    # The listeners are blocked in a read. Ending the process closes their connections.
    os._exit(0)


def read_plan(line: str) -> tuple[float, dict[str, Any]]:
    kind, at, text = next(csv.reader([line]))
    if kind != "run":
        raise SystemExit("not a log of this program: it does not say how it began")
    return float(at), json.loads(text.replace("'", '"'))


def look(path: Path) -> int:
    """For a person: does the run live? Exit code 0 if it does, 1 if not."""
    with path.open("rb") as file:
        begun, plan = read_plan([file.readline() for _ in range(2)][1].decode())
        file.seek(max(0, path.stat().st_size - 2_000_000))
        rows = [r for r in csv.reader(file.read().decode(errors="replace").split("\n")[1:-1]) if r]
        try:
            fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
            runs = False
        except BlockingIOError:
            runs = True

    def say(text: str) -> None:
        sys.stdout.write(text + "\n")

    now = time.time()
    servers = list(dict.fromkeys(server for server, _ in plan["streams"]))
    names = [server for server, _ in plan["streams"]]
    say("the program runs" if runs else "THE PROGRAM DOES NOT RUN")
    ends = datetime.fromtimestamp(begun + plan["seconds"], UTC)
    say(f"ends at {ends:%Y-%m-%dT%H:%M:%SZ}; the log has {path.stat().st_size / 1e6:.1f} MB")
    for server in servers:
        last = [float(r[1]) for r in rows if r[0] == "r" and names[int(r[2])] == server]
        say(f"{server}: last record {f'{now - last[-1]:.0f} s ago' if last else 'long ago'}")
    for row in [r for r in rows if r[0] in ("end", "resume", "failed", "jump", "stall")][-5:]:
        say(" ".join([datetime.fromtimestamp(float(row[1]), UTC).isoformat(), row[0], *row[2:]]))
    fresh = bool(rows) and now - float(rows[-1][1]) < 3 * BEAT_S
    return 0 if runs and fresh else 1


# ---------------------------------------------------------------- summing up


def percentiles(values: np.ndarray) -> dict[str, float | None]:
    """Linear between sorted values. None where the percentile is something that never came."""
    ordered = np.sort(values)
    found: dict[str, float | None] = {}
    for p in (50, 90, 99):
        if not len(ordered):
            found[f"p{p}"] = None
            continue
        place = (len(ordered) - 1) * p / 100
        low, high = ordered[math.floor(place)], ordered[math.ceil(place)]
        value = low if low == high else low + (high - low) * (place % 1)
        found[f"p{p}"] = round(float(value), 1) if math.isfinite(value) else None
    return found


def stretches(bad: np.ndarray) -> list[tuple[int, int]]:
    """Start and end (not included) of each unbroken run of True."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], bad.astype(np.int8), [0]))))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def first_arrival(records: np.ndarray, begin: int, seconds: int) -> np.ndarray:
    """For each whole second from `begin`, when the first record that covers it arrived."""
    arrived = np.full(seconds, np.inf)
    for at, first, last, _samples, rate in records:
        # A record speaks for the time up to its next sample.
        a = max(0, math.ceil(first - begin))
        b = min(seconds, math.ceil(last + 1 / rate - begin))
        if a < b:
            arrived[a:b] = np.minimum(arrived[a:b], at)
    return arrived


def newest(records: np.ndarray, begin: int, seconds: int) -> np.ndarray:
    """Age of the newest sample at each whole second from `begin`."""
    now = begin + np.arange(seconds)
    best = np.concatenate(([-np.inf], np.maximum.accumulate(records[:, 2])))
    return now - best[np.searchsorted(records[:, 0], now, side="right")]


def quiet_server(rows: dict, server: str, begin: int, seconds: int) -> np.ndarray:
    """True at each second at which no stream of the server had sent anything for 60 s."""
    at = np.sort(np.concatenate([[], *(r[:, 0] for (s, _), r in rows.items() if s == server)]))
    now = begin + np.arange(seconds)
    last = np.concatenate(([-np.inf], at))[np.searchsorted(at, now, side="right")]
    return now - last > 60


def one_stream(records: np.ndarray, channel: str, dead: np.ndarray, begin: int, seconds: int):
    end = begin + seconds
    seen = records[(records[:, 0] >= begin) & (records[:, 0] < end)]
    known = records[records[:, 0] < end]
    at, first, last, samples, rate = seen.T
    age = newest(known, begin, seconds)
    late = first_arrival(known, begin, seconds - TAIL_S) - (begin + np.arange(seconds - TAIL_S))
    out = [
        {
            "seconds": b - a,
            "at_s": a,
            "of_the_connection": bool(dead[a:b].any()),
        }
        for a, b in stretches(age > QUIET_S[channel])
    ]
    before = np.maximum.accumulate(np.concatenate(([-np.inf], known[:, 2])))[:-1]
    return {
        "records": len(seen),
        "delay_of_a_record_s": percentiles(at - last),
        "wait_for_oldest_sample_s": percentiles(at - first),
        "record_length_s": round(float(np.median(samples / rate)), 1) if len(seen) else None,
        "wait_for_a_sample_s": percentiles(late),
        "age_of_newest_sample_s": percentiles(age),
        "share_of_time_at_most_60_s": round(float(np.mean(age <= 60)), 4),
        "share_of_time_at_most_20_s": round(float(np.mean(age <= 20)), 4),
        "longest_gap_s": round(float(np.max(np.diff(np.concatenate(([begin], at, [end]))))), 1),
        "outage_means_older_than_s": QUIET_S[channel],
        "outages": out,
        "lost_seconds": int(np.isinf(late).sum()),
        "records_twice": len(known) - len({(r[1], r[2]) for r in known}),
        "records_older_than_one_before": int(np.sum(known[:, 2] < before)),
        "records_ending_in_the_future": int(np.sum(at < last)),
    }


def reach_km(feed: float | None) -> float | None:
    return None if feed is None else round((180 - 60 - 27 - feed) * 3.0)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_log(path: Path) -> tuple[dict, list[list[str]]]:
    rows, events = defaultdict(list), []
    with path.open(newline="") as file:
        for row in csv.reader(file):
            if row[0] == "record":
                rows[row[2], row[3]].append([float(row[i]) for i in (1, 4, 5, 6, 7)])
            elif row[0] != "kind":
                events.append(row)
    if not any(e[0] == "run_start" for e in events):
        raise SystemExit(f"{path}: not the log of the four hours; `week` reads the newer ones")
    ordered = {key: np.array(sorted(r, key=lambda x: x[0])) for key, r in rows.items()}
    return ordered, events


def add_up(log: Path, out: Path) -> None:
    rows, events = read_log(log)
    start = next(float(e[1]) for e in events if e[0] == "run_start")
    stop = next(float(e[1]) for e in events if e[0] == "run_end")
    begin = math.ceil(start) + WARM_UP_S
    seconds = math.floor(stop) - begin
    asked = [(server, key) for server, keys in SERVERS.items() for key in keys]
    nothing = np.empty((0, 5))
    streams, minutes = {}, []
    dead = {server: quiet_server(rows, server, begin, seconds) for server in SERVERS}
    for server, key in asked:
        records = rows.get((server, key), nothing)
        streams[f"{key} from {server}"] = one_stream(
            records, key[-3:], dead[server], begin, seconds
        )
        age = newest(records, begin, seconds)
        for minute in range(math.ceil(seconds / 60)):
            a = begin + 60 * minute
            part = records[(records[:, 0] >= a) & (records[:, 0] < a + 60)]
            delay = part[:, 0] - part[:, 2]
            minutes.append(
                [
                    server.split(":")[0],
                    key,
                    datetime.fromtimestamp(a, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    len(part),
                    *(
                        [f"{f(delay):.2f}" for f in (np.min, np.median, np.max)]
                        if len(part)
                        else [""] * 3
                    ),
                    f"{np.sum(part[:, 3] / part[:, 4]):.1f}",
                    f"{np.max(age[60 * minute : 60 * minute + 60]):.1f}",
                    int(np.sum(age[60 * minute : 60 * minute + 60] <= 60)),
                ]
            )
    groups = {}
    for name, keys in GROUPS.items():
        size = seconds - TAIL_S
        last = np.max(
            [first_arrival(rows.get((EARTHSCOPE, k), nothing), begin, size) for k in keys], axis=0
        )
        wait = percentiles(last - (begin + np.arange(size)))
        groups[name] = {
            "streams": keys,
            "wait_until_all_three_have_a_sample_s": wait,
            "reach_km": {p: reach_km(v) for p, v in wait.items()},
        }
    offsets = [float(e[4]) for e in events if e[0] == "clock" and e[4]]
    beats = [e for e in events if e[0] == "beat"]
    drift = [float(e[1]) - float(e[4]) for e in beats]
    result = {
        "what_this_is": "Times of arrival of live seismic records on one day at one computer. "
        "No detector, no waveform. Proves no 180 s.",
        "log_sha256": sha256(log),
        "log_bytes": log.stat().st_size,
        "started_utc": datetime.fromtimestamp(start, UTC).isoformat(timespec="seconds"),
        "window_begins_utc": datetime.fromtimestamp(begin, UTC).isoformat(timespec="seconds"),
        "window_s": seconds,
        "streams": streams,
        "groups": groups,
        "records_not_asked_for": sum(len(r) for k, r in rows.items() if k not in asked),
        "client_events": dict(Counter(f"{e[0]} {e[2]}" for e in events if e[0].startswith("feed"))),
        "failed_connects": dict(
            Counter(e[2] for e in events if e[0] == "message" and "did not answer" in e[4])
        ),
        "connection_messages": [
            [round(float(e[1]) - start, 1), e[2], e[4]]
            for e in events
            if e[0] == "message"
            and not any(x in e[4] for x in ("requesting next", "did not answer", "in a row"))
        ],
        "clock_offsets_s": offsets,
        "clock_queries_without_answer": sum(e[0] == "clock" and not e[4] for e in events),
        "wall_clock_against_monotonic_s": round(max(drift) - min(drift), 3) if drift else None,
        "latest_wake_up_s": max((float(e[5]) for e in beats), default=None),
        "computing_s": float(next(e[4] for e in events if e[0] == "run_end")),
    }
    out.mkdir(parents=True, exist_ok=True)
    table = out / "minutes.csv"
    with table.open("w", newline="") as file:
        rows_out = csv.writer(file, lineterminator="\n")
        rows_out.writerow(MINUTE_COLUMNS)
        rows_out.writerows(minutes)
    result["minutes_sha256"] = sha256(table)
    (out / "summary.json").write_text(json.dumps(result, indent=1) + "\n")


# ---------------------------------------------------------------- the week


def covered(arrived: np.ndarray) -> np.ndarray:
    """For each second: had the 60 s of signal that begin there all arrived 60 s after their end?"""
    last = maximum_filter1d(
        arrived, SIGNAL_S, origin=-(SIGNAL_S // 2), mode="constant", cval=np.inf
    )
    good: np.ndarray = last <= np.arange(len(arrived)) + SIGNAL_S + LATE_S
    return good


def is_live(good: np.ndarray, counts: np.ndarray) -> dict[str, Any]:
    """The rule of gap 197. `counts` leaves out what is ours."""
    n = len(good) - SIGNAL_S - LATE_S  # later moments had no time to be covered
    good, counts = good[:n], counts[:n]
    whole = share(good, counts)
    days = [share(good[a : a + DAY_S], counts[a : a + DAY_S]) for a in range(0, n, DAY_S)]
    days = [d for i, d in enumerate(days) if min(n - i * DAY_S, DAY_S) >= DAY_S / 2]
    short = sum(d is not None and d < LIVE_SHARE for d in days)
    return {
        "live": whole is not None and whole >= LIVE_SHARE and short <= 1,
        "provisional": n < 2 * DAY_S,
        "share_of_moments_covered": whole,
        "by_day": days,
    }


def share(good: np.ndarray, counts: np.ndarray) -> float | None:
    return round(float(np.mean(good[counts])), 4) if counts.any() else None


def spread(mask: np.ndarray, before: int = 0, after: int = 0) -> np.ndarray:
    """The mask, with each stretch made longer."""
    out = mask.copy()
    for a, b in stretches(mask):
        out[max(0, a - before) : b + after] = True
    return out


class WeekLog:
    """A log of `run`, with what cannot be trusted left out and counted.

    A stretch lies between two jumps of the clock or two starts of the program. If the time server
    says that the clock was wrong in it, or gave no answer after the jump or the new start, its
    records are left out and its time is ours. The time between two good stretches is ours, too.
    """

    def __init__(self, path: Path) -> None:
        self.bad_lines = 0
        self.events: list[list[str]] = []
        self.offsets: list[float] = []
        pieces: list[dict[str, Any]] = []
        with path.open(encoding="utf-8", errors="replace", newline="\n") as file:
            if file.readline().strip() != FIRST_LINE:
                raise SystemExit(f"{path}: not a log of `run`")
            self.begun, self.plan = read_plan(file.readline())
            streams = [tuple(x) for x in self.plan["streams"]]
            pieces.append(self._piece("run", self.begun))
            latest: deque[tuple[float, array[float] | list[str]]] = deque(maxlen=1000)
            for line in file:
                try:
                    if not line.endswith("\n"):
                        raise ValueError("half a line")
                    row = line.rstrip("\n").split(",") if line[0] == "r" and line[1] == "," else []
                    if row:
                        _, at, number, first, samples, rate = row
                        cells = (float(at), float(first), float(samples), float(rate))
                        if int(number) not in range(len(streams)) or min(cells[2:]) <= 0:
                            raise ValueError("no such record")
                        pieces[-1]["records"][int(number)].extend(cells)
                        latest.append((cells[0], pieces[-1]["records"][int(number)]))
                        pieces[-1]["to"] = cells[0]
                        continue
                    row = next(csv.reader([line]))
                    at_ = float(row[1])
                    if row[0] in ("jump", "resume"):
                        pieces.append(self._piece(row[0], at_))
                        pieces[-2]["to"] = float(row[2])
                        if row[0] == "jump":
                            self._drop_the_last_second(latest, float(row[2]), at_)
                        latest.clear()
                    elif row[0] == "clock" and row[2]:
                        pieces[-1]["offsets"].append((float(row[2]), float(row[3])))
                    if row[0] not in ("message", "beat"):
                        pieces[-1]["events"].append(row)
                        if row[0] in ("open", "lost", "failed", "try"):
                            latest.append((at_, row))
                    pieces[-1]["to"] = at_
                except (ValueError, IndexError, StopIteration, csv.Error):
                    self.bad_lines += 1
        self.wrong_clock = 0
        self.ours: list[tuple[float, float]] = []
        trusted = True
        kept: dict[int, list[np.ndarray]] = defaultdict(list)
        end = self.begun
        for piece in pieces:
            answers = piece["offsets"]
            if answers:
                middle = sorted(answers, key=lambda x: x[0])[len(answers) // 2]
                trusted = abs(middle[0]) - middle[1] <= JUMP_S
                self.offsets += [x[0] for x in answers]
            elif piece["kind"] != "run":
                trusted = False
            if not trusted:
                self.wrong_clock += 1
                continue
            if piece["kind"] != "run" or piece["from"] > end:
                self.ours.append((end, max(end, piece["from"])))
            end = max(end, piece["to"])
            self.events += piece["events"]
            for number, cells in piece["records"].items():
                kept[number].append(np.frombuffer(cells).reshape(-1, 4))
        self.end = end
        if not trusted:  # nobody can say when it ended
            self.ours.append((end, math.inf))
        self.rows: dict[tuple[str, str], np.ndarray] = {}
        for number, name in enumerate(streams):
            table = np.concatenate(kept[number]) if number in kept else np.empty((0, 4))
            at, first, samples, rate = table[np.argsort(table[:, 0], kind="stable")].T
            self.rows[name] = np.stack([at, first, first + (samples - 1) / rate, samples, rate], 1)
        for row in self.events:
            if row[0] == "stall":
                # Not up to the row's own time: the clock may have been set in the same moment.
                self.ours.append((float(row[2]), float(row[2]) + float(row[3]) + 1))

    @staticmethod
    def _drop_the_last_second(
        latest: deque[tuple[float, array[float] | list[str]]], seen: float, jumped: float
    ) -> None:
        """A jump is noticed up to a second late. What was written meanwhile has the new time."""
        while latest and (latest[-1][0] > seen or abs(latest[-1][0] - jumped) < 2):
            _, cells = latest.pop()
            if isinstance(cells, list):
                cells[1] = f"{seen:.3f}"
            else:
                del cells[-4:]

    @staticmethod
    def _piece(kind: str, at: float) -> dict[str, Any]:
        records: dict[int, array[float]] = defaultdict(lambda: array("d"))
        return {
            "kind": kind,
            "from": at,
            "to": at,
            "offsets": [],
            "events": [],
            "records": records,
        }

    def server_times(self, server: str) -> np.ndarray:
        return np.sort(np.concatenate([r[:, 0] for (s, _), r in self.rows.items() if s == server]))

    def of(self, kind: str, number: int | None = None) -> list[float]:
        return [
            float(e[1])
            for e in self.events
            if e[0] == kind and (number is None or e[2] == str(number))
        ]


def line_worked(log: WeekLog, a: float, b: float) -> bool | None:
    """What the time server said first between two times. None if it was not asked."""
    asked = [bool(e[2]) for e in log.events if e[0] == "clock" and a <= float(e[1]) <= b]
    return asked[0] if asked else None


def dead_line(log: WeekLog, times: dict[str, np.ndarray], end: float) -> list[tuple[float, float]]:
    """Stretches in which no server sent anything, though two had shortly before.

    None in which the time server answered when it was first asked: then the line worked.
    """
    every = np.append(np.sort(np.concatenate(list(times.values()))), end)
    found = []
    for i in np.flatnonzero(np.diff(every) > LINE_DEAD_S):
        a, b = float(every[i]), float(every[i + 1])
        before = sum(
            bool(np.searchsorted(t, a, "right") - np.searchsorted(t, a - 600))
            for t in times.values()
        )
        if before >= 2 and not line_worked(log, a, b):
            found.append((a, b))
    return found


def breaks_of(log: WeekLog, number: int, times: np.ndarray) -> list[dict[str, Any]]:
    """Breaks of one server's connection: from its last record to the opening that brought more."""
    opened = log.of("open", number)
    failed = log.of("failed", number)
    # A connection may also have gone in time that is ours and of which no row is left.
    lost_rows = log.of("lost", number)
    after_ours = {b for _, b in log.ours if b <= log.end}
    ends = sorted([log.begun, *after_ours, *lost_rows])
    found: list[dict[str, Any]] = []
    for lost in ends:
        i = int(np.searchsorted(times, lost, "right"))
        a = float(times[i - 1]) if i else log.begun
        if i < len(times):
            b = max([x for x in opened if lost <= x <= times[i]], default=float(times[i]))
        else:
            b = log.end
        if lost in after_ours and not any(a <= x <= b for x in [*opened, *lost_rows]):
            continue  # the connection lived through it
        own = any(a <= x <= b for x in failed)
        if found and a <= found[-1]["to"]:
            found[-1]["to"] = max(b, found[-1]["to"])
            found[-1]["failed"] |= own
        else:
            found.append({"from": a, "to": b, "failed": own})
    return found


def marked(spans: list[tuple[float, float]], begin: int, seconds: int) -> np.ndarray:
    out = np.zeros(seconds, dtype=bool)
    for a, b in spans:
        low = min(max(math.floor(a - begin), 0), seconds)
        high = seconds if b == math.inf else min(max(math.ceil(b - begin), 0), seconds)
        out[low:high] = True
    return out


def whose(
    log: WeekLog, begin: int, seconds: int
) -> dict[str, tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]]:
    """For each server: the seconds that are ours, those of a break, and the breaks."""
    servers = list(dict.fromkeys(server for server, _ in log.rows))
    times = {server: log.server_times(server) for server in servers}
    general = log.ours + dead_line(log, times, log.end)
    base = marked(general, begin, seconds)
    found = {}
    for number, server in enumerate(servers):
        ours = spread(base, after=SETTLE_S)
        broken = np.zeros(seconds, dtype=bool)
        breaks = breaks_of(log, number, times[server])
        for each in breaks:
            a, b = each["from"], each["to"]
            # Only what is seen as the break begins speaks for the line. Later it may be back.
            soon = min(b, a + LINE_DEAD_S)
            others = any(
                np.searchsorted(t, soon, "right") > np.searchsorted(t, a, "right")
                for s, t in times.items()
                if s != server
            )
            if each["failed"] or any(x <= a + LINE_DEAD_S and a <= y for x, y in general):
                each["whose"] = "ours"
            elif a <= log.begun and b - a <= WARM_UP_S:
                each["whose"] = "the start"
            elif others or line_worked(log, a, b):
                each["whose"] = "the server's"
            else:
                each["whose"] = "unclear"
            stretch = marked([(a, b + SETTLE_S)], begin, seconds)
            broken |= stretch
            if each["whose"] in ("ours", "unclear"):
                ours |= stretch
        found[server] = (ours, broken, breaks)
    return found


def week_stream(
    log: WeekLog,
    name: tuple[str, str],
    ours: np.ndarray,
    broken: np.ndarray,
    begin: int,
    seconds: int,
) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    records, channel = log.rows[name], name[1][-3:]
    longest = LONGEST_WAIT_S[channel]
    known = records[records[:, 0] < begin + seconds]
    now = np.arange(seconds)
    arrived = first_arrival(known, begin, seconds) - begin
    wait = arrived - now
    wait[wait > longest] = np.inf
    # Set aside: each second whose longest wait touches a break or time that is ours.
    counts = ~spread(ours | broken, before=longest)
    counts[max(0, seconds - longest) :] = False
    age = newest(known, begin, seconds)
    at, first, last, samples, rate = known.T
    second = np.floor(last - begin).astype(int)
    inside = (second >= 0) & (second < seconds)
    inside[inside] = counts[second[inside]]
    delay, oldest = at - last, at - first
    oldest[delay > longest] = np.inf
    delay[delay > longest] = np.inf

    def figures(a: int, b: int) -> dict[str, Any]:
        part = inside & (second >= a) & (second < b)
        good, fresh = counts[a:b], ~ours[a:b]
        return {
            "records_that_count": int(part.sum()),
            "delay_of_a_record_s": percentiles(delay[part]),
            "wait_for_oldest_sample_s": percentiles(oldest[part]),
            "wait_for_a_sample_s": percentiles(wait[a:b][good]),
            "age_of_newest_sample_s": percentiles(age[a:b][fresh]),
            "share_of_time_at_most_60_s": share(age[a:b] <= 60, fresh),
            "share_of_time_at_most_20_s": share(age[a:b] <= 20, fresh),
            "seconds_that_count": int(good.sum()),
            "seconds_not_within_the_longest_wait": int(np.isinf(wait[a:b][good]).sum()),
        }

    own = stretches((age > QUIET_S[channel]) & ~broken & ~ours)
    seen = at[at >= begin]
    before = np.maximum.accumulate(np.concatenate(([-np.inf], known[:, 2])))[:-1]
    server = list(dict.fromkeys(s for s, _ in log.rows)).index(name[0])
    opened = np.array([0.0, *log.of("open", server)])
    # Which run of the program opened it: only its first connection asks for nothing older.
    program = np.searchsorted([log.begun, *log.of("resume")], opened, "right")
    later = np.append(False, program[1:] == program[:-1])
    place = np.searchsorted(opened, at, "right") - 1
    again = later[place] & (last < opened[place])
    result = figures(0, seconds) | {
        "records": int((at >= begin).sum()),
        "record_length_s": round(float(np.median(samples / rate)), 1) if len(at) else None,
        "longest_wait_looked_at_s": longest,
        "longest_gap_s": round(
            float(np.max(np.diff(np.concatenate(([begin], seen, [begin + seconds]))))), 1
        ),
        "breaks_of_the_station": {
            "number": len(own),
            "longest_s": max((b - a for a, b in own), default=0),
            "together_s": sum(b - a for a, b in own),
        },
        "records_asked_again": int(again.sum()),
        "asked_again_and_later_than_the_margin": int(
            np.sum(again & (at > opened[place] + SETTLE_S))
        ),
        "records_twice": len(known) - len({(r[1], r[2]) for r in known}),
        "records_older_than_one_before": int(np.sum(last < before)),
        "records_ending_in_the_future": int(np.sum(at < last)),
        "days": [figures(a, min(a + DAY_S, seconds)) for a in range(0, seconds, DAY_S)],
        "live": is_live(covered(arrived), ~spread(ours, before=SIGNAL_S + LATE_S)),
    }
    return result, {"wait": wait, "counts": counts, "age": age, "ours": ours, "at": at}


def by_hour_of_day(
    wait: np.ndarray, counts: np.ndarray, begin: int, fresh: np.ndarray | None, age: np.ndarray
) -> list[dict[str, Any]]:
    """For each hour of the day (UTC), if at least 4 days have at least half of it."""
    clock = begin + np.arange(len(wait))
    hour, day = (clock // 3600) % 24, clock // DAY_S
    out = []
    for h in range(24):
        here = (hour == h) & counts
        days = sum(np.count_nonzero(here & (day == d)) >= 1800 for d in np.unique(day))
        row: dict[str, Any] = {"hour_utc": h, "days": int(days)}
        if days >= 4:
            found = percentiles(wait[here])
            row |= {"wait_p50_s": found["p50"], "wait_p90_s": found["p90"]}
            if fresh is not None:
                row["at_most_60_s"] = share(age[hour == h] <= 60, fresh[hour == h])
                row["at_most_20_s"] = share(age[hour == h] <= 20, fresh[hour == h])
        out.append(row)
    return out


HOUR_COLUMNS = (
    "server",
    "stream",
    "hour_utc",
    "records",
    "seconds_that_count",
    "wait_p50_s",
    "wait_p90_s",
    "seconds_that_are_ours",
    "at_most_60_s",
    "at_most_20_s",
)


def sum_week(path: Path, out: Path) -> dict[str, Any]:
    log = WeekLog(path)
    begin = math.ceil(log.begun) + WARM_UP_S
    seconds = min(math.floor(log.end), math.ceil(log.begun + log.plan["seconds"])) - begin
    if seconds <= max(LONGEST_WAIT_S.values()):
        raise SystemExit("too short for a figure")
    owners = whose(log, begin, seconds)
    streams, series, table = {}, {}, []
    for name in log.rows:
        ours, broken, _ = owners[name[0]]
        streams[name], series[name] = week_stream(log, name, ours, broken, begin, seconds)
        s = series[name]
        streams[name]["by_hour_of_day"] = by_hour_of_day(
            s["wait"], s["counts"], begin, ~s["ours"], s["age"]
        )
        first = (3600 - begin % 3600) % 3600
        for a in sorted({0, *range(first, seconds, 3600)}):
            b = min(seconds, a + 3600 if a or not first else first)
            good, mine = s["counts"][a:b], s["ours"][a:b]
            found = percentiles(s["wait"][a:b][good])
            row = [
                name[0].split(":")[0],
                name[1],
                f"{datetime.fromtimestamp(begin + a, UTC):%Y-%m-%dT%H:%M:%SZ}",
                int(np.sum((s["at"] >= begin + a) & (s["at"] < begin + b))),
                int(good.sum()),
                found["p50"],
                found["p90"],
                int(mine.sum()),
                share(s["age"][a:b] <= 60, ~mine),
                share(s["age"][a:b] <= 20, ~mine),
            ]
            table.append(["" if x is None else x for x in row])
    groups = {}
    for title, keys in WEEK_GROUPS.items():
        parts = [series[EARTHSCOPE, k] for k in keys]
        wait = np.max([p["wait"] for p in parts], axis=0)
        counts = np.logical_and.reduce([p["counts"] for p in parts])
        hours = by_hour_of_day(wait, counts, begin, None, wait)
        worst = [h["wait_p90_s"] for h in hours if "wait_p90_s" in h]
        not_live = [k for k in keys if not streams[EARTHSCOPE, k]["live"]["live"]]
        usable = len(worst) >= 20 and None not in worst and not not_live
        feed = 5 * math.ceil(max(worst) / 5) if usable else None
        groups[title] = {
            "streams": keys,
            "wait_until_all_three_have_a_sample_s": percentiles(wait[counts]),
            "by_hour_of_day": hours,
            "not_live": not_live,
            "feed_s": feed,
            "reach_km": reach_km(feed),
        }

    def holds(name: tuple[str, str]) -> bool:
        def one(x: dict[str, Any]) -> bool:
            p90 = x["wait_for_a_sample_s"]["p90"]
            return p90 is not None and p90 <= 15

        # A last day of a few hours is not asked, nor a day of which nothing counts.
        days = [
            d
            for i, d in enumerate(streams[name]["days"])
            if d["seconds_that_count"] and seconds - i * DAY_S >= DAY_S / 2
        ]
        return one(streams[name]) and sum(not one(d) for d in days) <= 1

    mine = {server: round(float(np.mean(o[0])), 4) for server, o in owners.items()}
    unclear = {}
    for server, (_, _, breaks) in owners.items():
        spans = [(b["from"], b["to"] + SETTLE_S) for b in breaks if b["whose"] == "unclear"]
        unclear[server] = round(float(np.mean(marked(spans, begin, seconds))), 4)
    main = [(EARTHSCOPE, k) for k in MAIN if (EARTHSCOPE, k) in streams]
    result = {
        "what_this_is": "Times of arrival of live seismic records at one computer. No detector, "
        "no waveform. Proves no 180 s. Rules: reports/live_reception/PLAN_WEEK.md.",
        "log_sha256": sha256(path),
        "log_bytes": path.stat().st_size,
        "started_utc": datetime.fromtimestamp(log.begun, UTC).isoformat(timespec="seconds"),
        "window_begins_utc": datetime.fromtimestamp(begin, UTC).isoformat(timespec="seconds"),
        "window_s": seconds,
        "ended_because": [e[2] for e in log.events if e[0] == "end"],
        "counts_as_a_week": seconds >= 6 * DAY_S and mine.get(EARTHSCOPE, 1.0) <= 0.1,
        "share_ours_or_unclear": mine,
        "share_unclear": unclear,
        "breaks_of_the_connection": {
            server: [
                {
                    "at_s": round(b["from"] - begin),
                    "seconds": round(b["to"] - b["from"], 1),
                    "whose": b["whose"],
                }
                for b in o[2]
                if b["to"] >= begin
            ]
            for server, o in owners.items()
        },
        "tries": {s: len(log.of("try", i)) for i, s in enumerate(owners)},
        "groups": groups,
        "live": [k for _, k in main if streams[_, k]["live"]["live"]],
        "not_live": [k for _, k in main if not streams[_, k]["live"]["live"]],
        "within_15_s": [name[1] for name in main if holds(name)],
        "streams": {f"{key} from {server}": v for (server, key), v in streams.items()},
        "interruptions_of_the_program": len(log.of("resume")),
        "stretches_with_a_wrong_clock": log.wrong_clock,
        "largest_clock_offset_s": max((abs(x) for x in log.offsets), default=None),
        "unreadable_lines": log.bad_lines,
    }
    out.mkdir(parents=True, exist_ok=True)
    with (out / "hours.csv").open("w", newline="") as file:
        rows_out = csv.writer(file, lineterminator="\n")
        rows_out.writerow(HOUR_COLUMNS)
        rows_out.writerows(table)
    result["hours_sha256"] = sha256(out / "hours.csv")
    (out / "summary.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def live_in_the_four_hours(path: Path) -> dict[str, Any]:
    """The first half of the week's rule on the older log. Its breaks all count: none was ours."""
    rows, events = read_log(path)
    start = next(float(e[1]) for e in events if e[0] == "run_start")
    stop = next(float(e[1]) for e in events if e[0] == "run_end")
    begin = math.ceil(start) + WARM_UP_S
    seconds = math.floor(stop) - begin
    found = {}
    for key in MAIN:
        records = rows[EARTHSCOPE, key]
        arrived = first_arrival(records[records[:, 0] < stop], begin, seconds) - begin
        found[key] = is_live(covered(arrived), np.ones(seconds, dtype=bool))
    return {
        "what_this_is": "The stricter rule of PLAN_WEEK.md for a live station, applied to the four "
        "hours of 31 December 2026. Provisional: the rule asks for days.",
        "log_sha256": sha256(path),
        "streams": found,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listening = commands.add_parser("run")
    listening.add_argument("--seconds", type=float, required=True)
    listening.add_argument("--out", type=Path, required=True)
    for name in ("look", "week", "sum", "live"):
        command = commands.add_parser(name)
        command.add_argument("--log", type=Path, required=True)
        if name != "look":
            command.add_argument("--out", type=Path, required=True)
    given = parser.parse_args()
    if given.command == "run":
        run(given.seconds, given.out)
    elif given.command == "look":
        sys.exit(look(given.log))
    elif given.command == "week":
        sum_week(given.log, given.out)
    elif given.command == "sum":
        add_up(given.log, given.out)
    else:
        given.out.write_text(json.dumps(live_in_the_four_hours(given.log), indent=1) + "\n")
