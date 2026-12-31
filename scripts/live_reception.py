"""How late live seismic records arrive, and how often they stop (gap 193).

`run` listens with serac's own client (`SeedLinkFeed`), one connection for each server, and
writes one line of times per record. It keeps no sample and ends by itself. `sum` turns the
log into the figures that `reports/live_reception/PLAN.md` fixed before any measurement.

    python scripts/live_reception.py run --seconds 14400 --out LOG.csv
    python scripts/live_reception.py sum --log LOG.csv --out reports/live_reception

It is a measurement, no detector, and it proves no 180 s.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
import re
import subprocess
import threading
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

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
RESTART_AFTER_S = 30.0
CLOCK_EVERY_S = 1800.0
CLOCK_SERVER = "time.apple.com"
WARM_UP_S = 600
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


class Log:
    """One CSV for everything, so that records and events keep their order."""

    def __init__(self, path: Path) -> None:
        self._file = path.open("x", newline="")
        self._rows = csv.writer(self._file)
        self._lock = threading.Lock()
        self._rows.writerow(COLUMNS)

    def write(
        self, kind: str, at: float, server: str = "", stream: str = "", *rest: object
    ) -> None:
        with self._lock:
            self._rows.writerow([kind, f"{at:.3f}", server, stream, *rest])
            if kind != "record":
                self._file.flush()

    def close(self) -> None:
        with self._lock:
            self._file.flush()
            os.fsync(self._file.fileno())


class Messages(logging.Handler):
    """ObsPy and the feed say in their logs, and nowhere else, that they lost a connection."""

    def __init__(self, log: Log) -> None:
        super().__init__(logging.INFO)
        self._log = log

    def emit(self, record: logging.LogRecord) -> None:
        self._log.write("message", record.created, record.threadName or "", "", record.getMessage())


def listen(server: str, streams: list[str], log: Log, until: float) -> None:
    def keep(chunk: SeismicTrace) -> None:
        at = time.time()
        log.write(
            "record",
            at,
            server,
            chunk.sncl.key,
            f"{chunk.start_time_utc.timestamp():.4f}",
            f"{chunk.end_time_utc.timestamp():.4f}",
            chunk.npts,
            f"{chunk.sampling_rate_hz:g}",
        )

    while time.time() < until:
        # As on 2026-12-31: four failures in a row end a feed, and this loop starts a new one. What
        # was missed in a break is asked for since then, but not across that restart.
        feed = SeedLinkFeed(server, max_reconnects=3)
        feed.subscribe([Sncl.from_key(key) for key in streams])
        log.write("feed_start", time.time(), server)
        try:
            count = feed.run(keep, max_chunks=None)
            log.write("feed_returned", time.time(), server, "", count, feed.reconnects)
        except Exception as error:
            log.write("feed_raised", time.time(), server, "", repr(error), feed.reconnects)
        time.sleep(RESTART_AFTER_S)


def ask_clock(log: Log) -> None:
    """Reads the offset of this computer's clock. Without -s or -S, sntp sets nothing."""
    try:
        done = subprocess.run(
            ["/usr/bin/sntp", CLOCK_SERVER], capture_output=True, text=True, timeout=30, check=False
        )
        found = re.search(r"([+-]\d+\.\d+) \+/- (\d+\.\d+)", done.stdout)
        answer = found.groups() if found else ("", "")
    except (OSError, subprocess.TimeoutExpired):
        answer = ("", "")
    log.write("clock", time.time(), CLOCK_SERVER, "", *answer)


def run(seconds: float, out: Path) -> None:
    log = Log(out)
    for name in ("obspy.clients.seedlink", "serac.adapters.seismic.seedlink"):
        logger = logging.getLogger(name)
        logger.addHandler(Messages(log))
        logger.setLevel(logging.INFO)
        logger.propagate = False
    start = time.time()
    log.write("run_start", start, "", "", seconds, f"nice {os.getpriority(os.PRIO_PROCESS, 0)}")
    ask_clock(log)
    for server, streams in SERVERS.items():
        threading.Thread(
            target=listen, args=(server, streams, log, start + seconds), name=server, daemon=True
        ).start()
    beat, asked, latest = time.monotonic(), time.monotonic(), 0.0
    while (now := time.monotonic()) and time.time() < start + seconds:
        time.sleep(1.0)
        latest = max(latest, time.monotonic() - now - 1.0)
        if now - beat >= 60:
            used = time.process_time()
            log.write("beat", time.time(), "", "", f"{now:.3f}", f"{latest:.3f}", f"{used:.2f}")
            beat, latest = now, 0.0
        if now - asked >= CLOCK_EVERY_S:
            ask_clock(log)
            asked = now
    ask_clock(log)
    log.write("run_end", time.time(), "", "", f"{time.process_time():.2f}")
    log.close()
    # The listeners are blocked in a read. Ending the process closes their connections.
    os._exit(0)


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listening = commands.add_parser("run")
    listening.add_argument("--seconds", type=float, required=True)
    listening.add_argument("--out", type=Path, required=True)
    summing = commands.add_parser("sum")
    summing.add_argument("--log", type=Path, required=True)
    summing.add_argument("--out", type=Path, required=True)
    given = parser.parse_args()
    if given.command == "run":
        run(given.seconds, given.out)
    else:
        add_up(given.log, given.out)
