"""Time the benchmark's cost again, counting only runs made while the machine was quiet.

The rule is D21 of `reports/runout_benchmark/AMENDMENTS.md`, written before any run it governs. The
runs, members and caps are those of `runout_benchmark_cost.py`. What is new is which run counts: the
fixed small run (the yardstick) is timed five times before and five times after each member, and the
member counts only if both medians are at most `QUIET_S`. A member that does not count is timed
again, whatever its own time was. The rule never looks at the time of a member, and no cost is
printed, so whoever watches the log cannot steer the result.

    python scripts/runout_benchmark_cost_quiet.py --work DIR [--hours 72]

It can be stopped and started again. Exit 0: every run is there. Exit 3: the time ran out.
Then `runout_benchmark_cost.py report --work DIR` adds the runs up.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import runout_benchmark_cost as cost

QUIET_S = 0.067
"""The most that the median yardstick may take. The fastest of the first 357 was 0.058 s."""
REPEATS = 5
PAUSE_S = 60.0
FREE_BYTES = 1_500_000_000


def is_quiet(before: float, after: float) -> bool:
    """Whether a run between these two yardsticks counts."""
    return max(before, after) <= QUIET_S


def say(text: str) -> None:
    now = datetime.now(tz=UTC).strftime("%m-%d %H:%M:%S")
    sys.stdout.write(f"{now} load {os.getloadavg()[0]:.1f} {text}\n")
    sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--hours", type=float, default=72.0)
    args = parser.parse_args()
    set_aside = args.work / "not_quiet"
    set_aside.mkdir(parents=True, exist_ok=True)
    until = time.monotonic() + 3600.0 * args.hours
    protocol = cost.load_protocol(args.repo)
    box = cost.Box.from_protocol(protocol)
    code = cost.solver_code_sha256()
    small, one = cost.small_site(args.repo)
    cost.yardstick(small, one)  # loads the compiled code

    def speed() -> float:
        return statistics.median(cost.yardstick(small, one) for _ in range(REPEATS))

    def wait() -> float:
        said = 0.0
        while (now := speed()) > QUIET_S:
            if time.monotonic() > until:
                say("time is up; run the same command again to go on")
                raise SystemExit(3)
            if time.monotonic() - said > 1800.0:
                say(f"waiting for a quiet machine, yardstick {now:.3f} s")
                said = time.monotonic()
            time.sleep(PAUSE_S)
        return now

    done = refused = 0
    for event_id, shape in cost.SHAPES_OF.items():
        inputs = cost.inputs_of(args.repo, event_id)
        drawn = cost.target_box(box, inputs.release) if event_id == cost.TARGET_EVENT else box
        most = max(max(counts) for counts in cost.MEMBERS.values())
        members = cost.design_members(drawn, most, protocol["design"]["seed"])
        for form in cost.SHAPES:
            for refinement, count in zip(cost.REFINEMENTS, cost.MEMBERS[form], strict=True):
                site = None
                for index in range(count):
                    name = f"{event_id}_{form}_x{refinement:g}_{index:02d}.json"
                    path = args.work / name
                    if path.is_file():
                        if (
                            json.loads(path.read_text(encoding="utf-8"))["solver_code_sha256"]
                            != code
                        ):
                            raise SystemExit(f"{path} is of other solver code; use a new folder")
                        done += 1
                        continue
                    if site is None:
                        site = cost.valley(inputs, shape, form, refinement)
                    while True:
                        if shutil.disk_usage(args.work).free < FREE_BYTES:
                            raise SystemExit("under 1.5 GB of disk is free")
                        before = wait()
                        row = cost.measure_one(site, members, index, cost.CAP_S[refinement])
                        after = speed()
                        row = {
                            "event": event_id,
                            "ground": form,
                            "refinement": refinement,
                            "member": index,
                            "cells": int(site.bed.size),
                            "cell_m": site.cell_m,
                            "solver_code_sha256": code,
                            "yardstick_s": round(before, 3),
                            "yardstick_after_s": round(after, 3),
                            **row,
                            "load_average": round(os.getloadavg()[0], 1),
                        }
                        text = json.dumps(row) + "\n"
                        if is_quiet(before, after):
                            path.write_text(text, encoding="utf-8")
                            done += 1
                            say(f"{done} counted, {refused} not, {name}")
                            break
                        refused += 1
                        (set_aside / f"{time.time_ns()}_{name}").write_text(text, encoding="utf-8")
                        say(
                            f"{done} counted, {refused} not, again: {name}"
                            f" ({before:.3f}, {after:.3f})"
                        )
    say(f"every run is there: {done}, and {refused} did not count")


if __name__ == "__main__":
    main()
