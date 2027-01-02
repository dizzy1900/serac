"""Measure a trial of the chain while it runs, and work out what four days of it would take.

    python scripts/chain_rehearsal.py watch OUT_DIR TABLE.csv REDIS_PORT REDIS_DIR
    python scripts/chain_rehearsal.py table TABLE.csv [MINUTES [UNTIL]]
    python scripts/chain_rehearsal.py harms HARMS.csv

`watch` adds a line of numbers each minute until the folder has a `report.md`: the memory of each
program of the trial in OUT_DIR, of Redis, the length of each topic and the size of every file. It
only looks. `table` leaves out the first MINUTES (30) and what came after UNTIL, lays a straight
line through the rest, and multiplies its growth up to the records of four days of the real trial.
So what grows with time and not with records comes out too large if the run had fewer records an
hour than the trial will have.

On a Mac memory is what `top` calls MEM: the resident size leaves out what the system
has compressed, and is far too small on a busy computer.

`harms` reads one line for each answer of chain-status after a harm was begun, and says for each
harm when it was last "listening" before it was not, and when it was so again.

Made for docs/CHAIN_REHEARSAL.md, and written by an AI agent. Run with a made-up server only.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

EVERY_S = 60.0
RECORDS_A_SECOND = 29_327 / 13_800
"""Of the twelve main streams in the four hours of reports/live_reception/summary.json."""
FOUR_DAYS = 96 * 3600 * RECORDS_A_SECOND
RECORDS = "serac.waveforms.length"
TOPICS = ("serac.waveforms", "serac.detections", "serac.alerts", "serac.life")
PROGRAMS = {
    "trial": "stream trial --out {out}",
    "feed": "run seedlink .*--state {out}/feed.sqlite",
    "detector": "run detector ",
    "cap": "run cap ",
    "supervise_feed": "cli_stream supervise .*--state {out}/feed.sqlite",
    "supervise_detector": "supervise-stage detector --run-dir {out}",
    "supervise_cap": "supervise-stage cap --run-dir {out}",
}
FILES = (
    "records.csv",
    "answers.jsonl",
    "alerts.jsonl",
    "alerts_seen.jsonl",
    "detections.jsonl",
    "feed.log",
    "detector.log",
    "cap.log",
    "feed.sqlite",
    "feed.sqlite-wal",
)


def _said(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=False).stdout


def _bytes(text: str) -> int:
    found = re.match(r"(\d+)([BKMG]?)", text)
    if not found:
        return 0
    return int(found[1]) * {"": 1, "B": 1, "K": 2**10, "M": 2**20, "G": 2**30}[found[2]]


def _memory() -> dict[int, int]:
    """Of every process, in bytes."""
    if sys.platform == "darwin":
        lines = _said("top", "-l", "1", "-stats", "pid,mem").splitlines()
        found = (re.match(r"(\d+)\s+(\d+[BKMG])", line) for line in lines)
        return {int(m[1]): _bytes(m[2]) for m in found if m}
    lines = _said("ps", "-axo", "pid=,rss=").splitlines()
    return {int(pid): int(kb) * 1024 for pid, kb in (line.split() for line in lines)}


def _redis(port: str, *command: str) -> str:
    return _said("redis-cli", "-p", port, *command).strip()


def look(out: Path, port: str, redis_dir: Path) -> dict[str, object]:
    line: dict[str, object] = {"utc": f"{datetime.now(tz=UTC):%Y-%m-%dT%H:%M:%SZ}"}
    memory = _memory()
    lines = [x.split(None, 2) for x in _said("ps", "-axo", "pid=,ppid=,command=").splitlines()]
    running = [(x[0], x[2]) for x in lines if len(x) == 3]
    parent = {x[0]: x[1] for x in lines}
    parents: dict[str, int] = {}  # of a stage: its supervisor, which names this folder
    for name, pattern in sorted(PROGRAMS.items(), key=lambda p: not p[0].startswith("supervise_")):
        wanted = re.compile(pattern.format(out=re.escape(str(out))))
        mine = [
            int(pid)
            for pid, command in running
            if "ython" in command.split()[0]
            and wanted.search(command)
            and (name not in ("detector", "cap") or parent[pid] == str(parents.get(name)))
        ]
        if name.startswith("supervise_") and len(mine) == 1:
            parents[name.removeprefix("supervise_")] = mine[0]
        line[name] = sum(memory.get(pid, 0) for pid in mine) if len(mine) == 1 else ""
    pid = _redis(port, "info", "server").partition("process_id:")[2].split("\r")[0].split("\n")[0]
    line["redis"] = memory.get(int(pid), "") if pid.strip().isdigit() else ""
    used = re.search(r"used_memory:(\d+)", _redis(port, "info", "memory"))
    line["redis_used_memory"] = int(used[1]) if used else ""
    for topic in TOPICS:
        line[f"{topic}.length"] = _redis(port, "xlen", topic)
        line[f"{topic}.bytes"] = _redis(port, "memory", "usage", topic)
    line["redis_files"] = sum(p.stat().st_size for p in redis_dir.rglob("*") if p.is_file())
    for name in FILES:
        line[name] = (out / name).stat().st_size if (out / name).exists() else 0
    return line


def watch(out: Path, table: Path, port: str, redis_dir: Path) -> None:
    while True:
        line = look(out, port, redis_dir)
        new = not table.exists()
        with table.open("a", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(line), lineterminator="\n")
            if new:
                writer.writeheader()
            writer.writerow(line)
        if (out / "report.md").exists():
            return
        time.sleep(EVERY_S)


def table(path: Path, skip_minutes: float = 30.0, until: float = float("inf")) -> str:
    """As Markdown. Megabytes are millions of bytes."""
    with path.open(encoding="utf-8", newline="") as file:
        lines = list(csv.DictReader(file))
    times = [datetime.fromisoformat(line["utc"]) for line in lines]
    hours = [(t - times[0]).total_seconds() / 3600 for t in times]
    kept = [i for i, h in enumerate(hours) if skip_minutes <= h * 60 <= until]
    if len(kept) < 3 or hours[kept[-1]] <= hours[kept[0]]:
        raise SystemExit(f"{path}: not enough samples after the first {skip_minutes:g} minutes")

    def growth(name: str) -> tuple[float, float, float]:
        """First and last value and the slope for an hour, of the samples that have one."""
        known = [(hours[i], float(lines[i][name])) for i in kept if lines[i][name]]
        middle = sum(h for h, _ in known) / len(known)
        slope = sum((h - middle) * v for h, v in known) / sum((h - middle) ** 2 for h, _ in known)
        return known[0][1], known[-1][1], slope

    first, last, rate = growth(RECORDS)
    out = [
        f"{len(kept)} samples over {hours[kept[-1]] - hours[kept[0]]:.2f} h, after the first "
        f"{skip_minutes:g} minutes; {rate:.0f} records an hour. Four days of the trial: "
        f"{FOUR_DAYS:.0f} records.",
        "",
        "| | Samples | First, MB | Last, MB | Growth, MB an hour | Bytes a record | "
        "Grown in four days, MB |",
        "|---|---|---|---|---|---|---|",
    ]
    names = [*PROGRAMS, "redis", "redis_used_memory", *(f"{t}.bytes" for t in TOPICS)]
    for name in [*names, "redis_files", *FILES]:
        samples = sum(bool(lines[i].get(name)) for i in kept)
        if samples < 3:
            continue
        first, last, slope = growth(name)
        each = slope / rate
        out.append(
            f"| `{name}` | {samples} | {first / 1e6:.2f} | {last / 1e6:.2f} | "
            f"{slope / 1e6:.3f} | {each:.0f} | {max(0.0, each * FOUR_DAYS / 1e6):.0f} |"
        )
    return "\n".join(out)


def harms(path: Path) -> str:
    """The answers after each harm, in Markdown. All times are seconds after the harm began."""
    with path.open(encoding="utf-8", newline="") as text:
        lines = list(csv.DictReader(text))
    out = [
        "| Harm | Ended after, s | Last `listening`, s | First answer that was not, s | "
        "First `listening` again, s |",
        "|---|---|---|---|---|",
    ]
    for harm in dict.fromkeys(line["harm"] for line in lines):
        said = [(float(x["answer_s"]), x["condition"]) for x in lines if x["harm"] == harm]
        ended = next(x["ended_s"] for x in lines if x["harm"] == harm)
        not_so = [at for at, condition in said if condition != "listening"]
        first = min(not_so, default=float("inf"))
        before = [at for at, condition in said if condition == "listening" and at < first]
        again = [at for at, condition in said if condition == "listening" and at > first]
        shown = [f"{x[0]:.0f}" if x else "none" for x in (before[-1:], not_so[:1], again[:1])]
        out.append(f"| {harm} | {float(ended):.0f} | {' | '.join(shown)} |")
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["watch"] and len(sys.argv) == 6:
        watch(Path(sys.argv[2]).resolve(), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]))
    elif sys.argv[1:2] == ["table"] and len(sys.argv) in (3, 4, 5):
        sys.stdout.write(table(Path(sys.argv[2]), *map(float, sys.argv[3:])) + "\n")
    elif sys.argv[1:2] == ["harms"] and len(sys.argv) == 3:
        sys.stdout.write(harms(Path(sys.argv[2])) + "\n")
    else:
        raise SystemExit(__doc__)
