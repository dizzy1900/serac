"""Not a test: the live feed or its supervisor as real programs, with a made-up server and bus.

    python feed_program.py supervise STATE     what `serac stream supervise` runs, with short pauses
    python feed_program.py feed STATE ...      what it starts: the real command on a made-up server

The server is made up in this process and opens no socket. It has one record of 0.1 s for each tenth
of a second since the time in the file `began`, and keeps them all. The bus appends each record's
number to the file `bus`. Each start takes one line of the file `deaths` and dies at that stage by
SIGKILL, as a program does that runs out of memory.
"""

from __future__ import annotations

import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

KEY = "NK.KKN..BHZ"


def supervise(state: Path) -> int:
    from serac import cli_stream
    from serac.streaming import supervisor

    supervisor.CHECK_S = 0.1  # type: ignore[misc]
    supervisor.FIRST_PAUSE_S = supervisor.LONGEST_PAUSE_S = 0.05  # type: ignore[misc]
    command = [sys.executable, __file__, "feed", str(state)]
    return cli_stream.supervise_command(command, state, lambda: None)


def feed(state: Path, options: list[str]) -> None:
    import numpy as np
    from obspy import Trace, UTCDateTime

    from serac import cli_stream
    from serac.adapters.seismic.feed_memory import FeedMemory
    from serac.adapters.seismic.seedlink import SeedLinkFeed
    from serac.ports.bus import BusError

    folder = state.parent
    began = float((folder / "began").read_text())
    deaths = (folder / "deaths").read_text().split()
    # In one step: the test reads this file, and an empty one means that no death is left.
    (folder / "deaths.new").write_text("\n".join(deaths[1:]))
    (folder / "deaths.new").replace(folder / "deaths")
    stage, _, count = (deaths[0] if deaths else "never:0").partition(":")
    left = [int(count)]

    def die_at(here: str) -> None:
        if here == "before-publishing" and stage == "bus-gone":
            left[0] -= 1
            if left[0] <= 0:
                raise BusError("made up: the bus refuses")
        if here == stage:
            left[0] -= 1
            if left[0] <= 0:
                os.kill(os.getpid(), signal.SIGKILL)

    def around(owner: Any, name: str, before: str, after: str) -> None:
        plain = getattr(owner, name)

        def call(*args: Any, **options: Any) -> Any:
            die_at(before)
            result = plain(*args, **options)
            die_at(after)
            return result

        setattr(owner, name, call)

    class Client:
        on_data: Any = None
        on_bytes: Any = None

        def __init__(self, _server: str) -> None:
            die_at("connecting")
            self.next = int((time.time() - began) * 10)

        def select_stream(self, *_: object) -> None: ...

        def go_on(self, since: Any, _after: object) -> None:
            for when in since.values():
                self.next = max(0, int((when.timestamp() - began) * 10))

        def numbers(self) -> dict[Any, int]:
            return {}

        def close(self) -> None: ...

        def run(self) -> None:
            while True:
                while (self.next + 1) / 10 > time.time() - began:
                    time.sleep(0.01)
                start = UTCDateTime(ns=int(began * 10) * 10**8 + self.next * 10**8)
                header = {"network": "NK", "station": "KKN", "channel": "BHZ"}
                header |= {"sampling_rate": 100.0, "starttime": start}
                number, self.next = self.next, self.next + 1
                self.on_data(Trace(np.arange(10, dtype=np.int32) + number, header))

    class Bus:
        def publish(self, envelope: Any) -> str:
            if envelope.topic == "serac.life":
                return "0-1"
            die_at("before-publishing")
            number = round((envelope.payload.start_time_utc.timestamp() - began) * 10)
            with (folder / "bus").open("a") as out:
                out.write(f"{number}\n")
            die_at("after-publishing")
            return f"{number}-0"

        def missing(self, _topic: str, _numbers: Any) -> list[str]:
            return []

        def close(self) -> None: ...

    around(FeedMemory, "_open", "before-opening", "after-opening")
    around(FeedMemory, "_put", "writing-nothing", "half-written")
    around(FeedMemory, "note", "before-noting", "after-noting")
    around(FeedMemory, "close", "closing", "closed")
    defaults = SeedLinkFeed.__init__.__kwdefaults__
    assert defaults is not None
    defaults["client_factory"] = Client
    cli_stream._bus = lambda _name: Bus()  # type: ignore[assignment, return-value]
    command = ["run", "seedlink", "--supervised", "--stream", KEY, "--server", "a:1"]
    cli_stream.app([*command, "--state", str(state), *options])


if __name__ == "__main__":
    if sys.argv[1] == "supervise":
        raise SystemExit(supervise(Path(sys.argv[2])))
    feed(Path(sys.argv[2]), sys.argv[3:])
