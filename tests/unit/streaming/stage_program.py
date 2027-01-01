"""Not a test: a stage or its supervisor as real programs on the made-up bus.

    python stage_program.py supervise STAGE DIR    what `serac stream supervise-stage` runs, with
                                                   short waits
    python stage_program.py run STAGE DIR ...      what it starts: the real command

Each start takes one line of `DIR/deaths-STAGE`, `step:n`, and dies at the n-th passing of that
step by SIGKILL, as a program does that runs out of memory. With `hang-` before the step it stops
instead and does nothing more, as one does that hangs.
"""

from __future__ import annotations

import os
import signal
import sys
from pathlib import Path
from typing import Any

HUNG_AFTER_S = 30.0
"""Longer than a start of Python takes on a busy computer."""


def supervise(stage: str, folder: Path) -> int:
    from serac import cli_stream
    from serac.streaming import supervisor

    supervisor.CHECK_S = 0.2  # type: ignore[misc]
    supervisor.NO_BEAT_S = HUNG_AFTER_S  # type: ignore[misc]
    supervisor.STOP_S = 2.0  # type: ignore[misc]
    supervisor.FIRST_PAUSE_S = supervisor.LONGEST_PAUSE_S = 0.05  # type: ignore[misc]
    command = [sys.executable, __file__, "run", stage, str(folder)]
    return cli_stream.supervise_stage_command(stage, command, folder, "redis")


def run(stage: str, folder: Path, options: list[str]) -> None:
    from serac import cli_stream
    from serac.adapters.bus.redis_streams import RedisStreamsBus
    from serac.domain import topics

    plan = folder / f"deaths-{stage}"
    deaths = plan.read_text().split() if plan.exists() else []
    # In one step: the test reads this file, and an empty one means that no death is left.
    (folder / f"deaths-{stage}.new").write_text("\n".join(deaths[1:]))
    (folder / f"deaths-{stage}.new").replace(plan)
    step, _, count = (deaths[0] if deaths else "never:0").partition(":")
    hang = step.startswith("hang-")
    step = step.removeprefix("hang-")
    left = [int(count)]

    def die_at(here: str) -> None:
        if here == step:
            left[0] -= 1
            if left[0] == 0:
                os.kill(os.getpid(), signal.SIGSTOP if hang else signal.SIGKILL)

    def around(name: str) -> None:
        plain = getattr(RedisStreamsBus, name)

        def call(bus: Any, *args: Any, **options: Any) -> Any:
            if name == "publish" and args[0].topic == topics.LIFE:
                return plain(bus, *args, **options)
            die_at(f"before-{name}")
            result = plain(bus, *args, **options)
            if result or name != "read":
                die_at(f"after-{name}")
            return result

        setattr(RedisStreamsBus, name, call)

    for name in ("read", "publish", "ack"):
        around(name)
    cli_stream.app(["run", stage, "--bus", "redis", *options])


if __name__ == "__main__":
    if sys.argv[1] == "supervise":
        raise SystemExit(supervise(sys.argv[2], Path(sys.argv[3])))
    run(sys.argv[2], Path(sys.argv[3]), sys.argv[4:])
