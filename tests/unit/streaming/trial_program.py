"""Not a test: `serac stream trial` with a made-up SeedLink server. Everything else is the real
program: the supervisors, the feed, both stages, the question and the judgement.

    python trial_program.py trial OUT REPO DURATION FIRST_KILL BETWEEN ASK_EVERY   (seconds)
    python trial_program.py resume OUT    go on with the trial in OUT
    python trial_program.py supervise-feed STATE   what the trial starts for the feed
    python trial_program.py feed OPTIONS...        `serac stream run seedlink` on the made-up server

The server lives in the feed's process and opens no socket. Its records are 5 s of the synthetic
signal of `made_up_signal`, each there once its time has come, and it keeps them all. With
`MADE_UP_BEFORE_S` it begins that long before the first connection. `SERAC_REDIS_URL` names the bus.

`MADE_UP_DISTURB` is `name:at:for,...` (seconds), and does these to a made-up chain:
- `feed-hangs`: SIGSTOP and later SIGCONT of the feed;
- `line-lost`: the server sends nothing at all, while the file that `MADE_UP_LINE` names is there;
- `bus-gone`: SIGSTOP and SIGCONT of the made-up bus, whose process number is `MADE_UP_BUS_PID`.
"""

from __future__ import annotations

import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

RECORD_S = 5


def feed(options: list[str]) -> None:
    import numpy as np
    from made_up_signal import KEYS, RATE_HZ, samples
    from obspy import Trace, UTCDateTime

    from serac import cli_stream
    from serac.adapters.seismic.seedlink import SeedLinkFeed

    size = round(RECORD_S * RATE_HZ)

    class Client:
        on_data: Any = None
        on_bytes: Any = None

        def __init__(self, _server: str) -> None:
            before = float(os.environ.get("MADE_UP_BEFORE_S", "0"))
            self.next = int((time.time() - before) // RECORD_S)

        def select_stream(self, *_: object) -> None: ...

        def go_on(self, since: Any, _after: object) -> None:
            if since:
                oldest = min(when.timestamp() for when in since.values())
                self.next = int(oldest // RECORD_S)

        def numbers(self) -> dict[Any, int]:
            return {}

        def terminate(self) -> None: ...

        def close(self) -> None: ...

        def run(self) -> None:
            line = os.environ.get("MADE_UP_LINE")
            while True:
                while line and Path(line).exists():
                    time.sleep(0.1)  # not a byte, as from a line that is gone
                while (self.next + 1) * RECORD_S > time.time():
                    time.sleep(0.1)
                    self.on_bytes()
                for key in KEYS:
                    network, station, location, channel = key.split(".")
                    header = {"network": network, "station": station, "location": location}
                    header |= {"channel": channel, "sampling_rate": RATE_HZ}
                    header |= {"starttime": UTCDateTime(ns=self.next * RECORD_S * 10**9)}
                    data = np.round(samples(self.next * size, size)).astype(np.int32)
                    self.on_data(Trace(data, header))
                self.next += 1

    defaults = SeedLinkFeed.__init__.__kwdefaults__
    assert defaults is not None
    defaults["client_factory"] = Client
    cli_stream.app(["run", "seedlink", *options])


def supervise_feed(state: Path) -> int:
    from made_up_signal import KEYS

    from serac import cli_stream

    command = [sys.executable, __file__, "feed", "--supervised", "--bus", "redis"]
    command += ["--server", "made-up:1", "--state", str(state)]
    for key in KEYS:
        command += ["--stream", key]
    return cli_stream.supervise_command(
        command, state, lambda: cli_stream._obstacle(state, "redis"), with_parent=True
    )


SERVERS = "a made-up server in the feed's own process"


def trial(
    out: Path,
    repo: Path,
    duration: float,
    first: float,
    between: float,
    ask: float,
    *,
    resume: bool = False,
) -> None:
    from made_up_signal import KEYS

    from serac import cli_stream
    from serac.streaming.trial import Commands, TrialPlan

    plan = TrialPlan(
        streams=KEYS,
        duration_s=duration,
        first_kill_s=first,
        between_s=between,
        ask_every_s=ask,
    )
    py = [sys.executable, "-P", "-m", "serac.cli_stream"]
    each = [word for key in KEYS for word in ("--stream", key)]
    state = str(out / "feed.sqlite")
    stages = ["--run-dir", str(out), "--repo", str(repo), "--with-parent"]
    commands = Commands(
        supervisors={
            "feed": [sys.executable, __file__, "supervise-feed", state],
            "detector": [*py, "supervise-stage", "detector", *stages],
            "cap": [*py, "supervise-stage", "cap", *stages],
        },
        ask=[*py, "chain-status", "--json", *each],
        feed_status=[*py, "feed-status", state],
    )
    cli_stream._run_trial(
        plan, out, commands, SERVERS, resume=resume, disturbances=disturbances(out)
    )


def disturbances(out: Path) -> list[Any]:
    """What `MADE_UP_DISTURB` asks for."""
    from serac.streaming.supervisor import read_note
    from serac.streaming.trial import Disturbance

    def feed(sig: int) -> Any:
        def send(_trial: object) -> None:
            note = read_note(out / "feed.sqlite")
            assert note is not None and note.pid
            os.kill(note.pid, sig)

        return send

    def bus(sig: int) -> Any:
        return lambda _trial: os.kill(int(os.environ["MADE_UP_BUS_PID"]), sig)

    def line(there: bool) -> Any:
        def put(_trial: object) -> None:
            path = Path(os.environ["MADE_UP_LINE"])
            path.touch() if there else path.unlink(missing_ok=True)

        return put

    kinds: dict[str, dict[str, Any]] = {
        # The chain calls a link dead after a minute, a station silent after five.
        "feed-hangs": {"begin": feed(signal.SIGSTOP), "end": feed(signal.SIGCONT), "seen": 90.0},
        "line-lost": {"begin": line(True), "end": line(False), "seen": 375.0},
        "bus-gone": {"begin": bus(signal.SIGSTOP), "end": bus(signal.SIGCONT), "seen": 90.0},
    }
    found = []
    for word in filter(None, os.environ.get("MADE_UP_DISTURB", "").split(",")):
        name, at_s, for_s = word.split(":")
        kind = kinds[name]
        # A stage ends when the bus does not answer it, and is started again.
        again = {"feed": 1, "detector": 1, "cap": 1} if name == "bus-gone" else {}
        found.append(
            Disturbance(
                name,
                float(at_s),
                float(for_s),
                kind["begin"],
                kind["end"],
                seen_within_s=kind["seen"],
                restarts=again,
            )
        )
    return found


def resumed(out: Path) -> None:
    """Go on with the trial in `out`, as `serac stream trial --resume` does."""
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    times = (plan[k] for k in ("duration_s", "first_kill_s", "between_s", "ask_every_s"))
    trial(out, Path(__file__).resolve().parents[3], *times, resume=True)


if __name__ == "__main__":
    role, rest = sys.argv[1], sys.argv[2:]
    if role == "feed":
        feed(rest)
    elif role == "supervise-feed":
        raise SystemExit(supervise_feed(Path(rest[0])))
    else:
        import typer

        try:
            if role == "resume":
                resumed(Path(rest[0]).resolve())
            else:
                trial(Path(rest[0]).resolve(), Path(rest[1]).resolve(), *map(float, rest[2:6]))
        except typer.Exit as ended:  # as the command line would take it
            raise SystemExit(ended.exit_code) from ended
