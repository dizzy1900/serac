"""Does the compiled step give what the plain step gives, on whole members of the v2 design?

Condition L4 of `reports/runout_v2/PREREGISTRATION.md` (section 5.6) asks for at least eight members
on which the reach agrees within one cell and the arrival within 1 %. This runs the first members of
the library with both steps, on the bed, the grid and the horizon of the launcher, one at a time.

**Only differences are kept: no arrival and no reach is written, printed or returned.** Both runs of
a member are made in one go for that reason, so nothing about the flow has to be stored between
them. If the process is stopped, the member it was on is lost and the finished ones are not.

    python scripts/runout_kernel_check.py measure --work DIR [--members 8] [--minutes M]
    python scripts/runout_kernel_check.py report --work DIR [--members 8]

`measure` skips members that are in DIR and were compared with the same code, bed and inputs, so the
same command goes on where it stopped. It exits with 3 when `--minutes` ran out first. `report`
writes `reports/runout/kernel_check_v<solver version>.json`. Its `launch_evidence` holds the parts
of `launch_evidence_template` that L4 reads. **A person copies them** into `launch_evidence.json`;
this never touches that file.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.bed_check import fingerprint
from serac.models.runout.design_v2 import LIBRARY_RESOLUTION_M, block, member
from serac.models.runout.launch import _store_at, launch_evidence_template
from serac.models.runout.library import (
    ARRIVAL_DEPTH_M,
    MAIN_BLOCK,
    RUNOUT_DEPTH_M,
    recording_source_sha256,
    solver_source_sha256,
)
from serac.models.runout.member_outcome import CorridorRecorder
from serac.models.runout.member_run import MemberStore
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION
from serac.models.runout.release import emplace_release
from serac.models.runout.solver import RunResult

F64 = NDArray[np.float64]

NEEDED = 8
FIELDS = ("max_depth", "max_speed", "arrival_time_s", "final_depth")
NUMBERS = (
    "steps",
    "time_s",
    "entrained_volume_m3",
    "outflow_volume_m3",
    "lateral_outflow_volume_m3",
    "final_volume_m3",
)
EVIDENCE_KEYS = ("index", "reach_difference_m", "arrival_relative_difference")

SolverError = (ArithmeticError, ValueError, RuntimeError)
"""What `member_run` counts as the solver failing a member."""


def _largest(differences: F64) -> float | None:
    """The one of greatest size, with its sign. None if there is none, or one is not finite."""
    if differences.size == 0 or not np.isfinite(differences).all():
        return None
    return float(differences[np.argmax(np.abs(differences))])


def arrival_difference(fast: F64, slow: F64) -> float | None:
    """The largest `(compiled - plain) / plain` over the places that water reached.

    None if one step reaches a place that the other does not, or if no place was reached: then no
    single number is the difference, and L4 does not hold.
    """
    if not np.array_equal(np.isnan(fast), np.isnan(slow)):
        return None
    reached = ~np.isnan(slow)
    a, b = fast[reached], slow[reached]
    apart = a != b
    with np.errstate(divide="ignore"):
        # a place that is wet from the start is reached at 0 by both, and then they do not differ
        relative = np.divide(a - b, b, out=np.zeros_like(b), where=apart)
    return _largest(relative)


def reach_difference(store: MemberStore, fast: RunResult, slow: RunResult) -> float | None:
    """The larger difference, at 0.5 m and at 1 m of depth, of the furthest river cell reached."""
    chainage = np.asarray(store.terrain.chainage_m, dtype=np.float64)

    def furthest(result: RunResult, depth_m: float) -> float:
        deep = store.terrain.river_mask & (result.max_depth > depth_m)
        return float(chainage[deep].max()) if deep.any() else math.nan

    return _largest(
        np.asarray(
            [furthest(fast, d) - furthest(slow, d) for d in (ARRIVAL_DEPTH_M, RUNOUT_DEPTH_M)]
        )
    )


def _arrivals(recorder: CorridorRecorder) -> F64:
    """At every transect for each of the recorded depths, and in every corridor bin."""
    return np.concatenate([recorder.first_s.ravel(), recorder.bin_first_s])


def _same(fast: RunResult, slow: RunResult) -> bool:
    return (
        all(np.array_equal(getattr(fast, n), getattr(slow, n), equal_nan=True) for n in FIELDS)
        and all(getattr(fast, n) == getattr(slow, n) for n in NUMBERS)
        and fast.flags == slow.flags
    )


def compare(store: MemberStore, index: int) -> dict[str, Any]:
    """Run one member with both steps. What is returned says nothing about where the flow went."""
    _, parameters, settings = member(block(MAIN_BLOCK), index)
    release = emplace_release(store.terrain, parameters)
    runs: dict[str, tuple[RunResult, CorridorRecorder]] = {}
    row: dict[str, Any] = {
        "index": index,
        "reach_difference_m": None,
        "arrival_relative_difference": None,
        "equal_in_every_value": False,
        "errors": {},
    }
    for name, compiled in (("compiled", True), ("plain", False)):
        solver, recorder = store._set_up(parameters, settings, release)
        solver.compiled = compiled
        began = time.process_time()
        try:
            runs[name] = solver.run(release.depth, observers=[recorder]), recorder
        except SolverError as exc:
            row["errors"][name] = type(exc).__name__
        else:
            if runs[name][0].flags.hit_step_limit:
                row["errors"][name] = "Incomplete"  # two halves that agree are no whole member
        row[f"{name}_processor_s"] = round(time.process_time() - began, 2)
    if not row["errors"]:
        (fast, fast_seen), (slow, slow_seen) = runs["compiled"], runs["plain"]
        row["reach_difference_m"] = reach_difference(store, fast, slow)
        row["arrival_relative_difference"] = arrival_difference(
            _arrivals(fast_seen), _arrivals(slow_seen)
        )
        row["equal_in_every_value"] = _same(fast, slow)
    return row


def identity(store: MemberStore, index: int) -> str:
    """Of everything that can change a result. A stored comparison with another one is stale."""
    _, parameters, settings = member(block(MAIN_BLOCK), index)
    return store.input_hash(parameters, settings)


def _path(work: Path, index: int) -> Path:
    return work / f"kernel_{index:04d}.json"


def _stored(path: Path, expected: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    row: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return row if row["identity"] == expected else None


def write_whole(path: Path, text: str) -> None:
    """In one step, so that a run that is cut off leaves no half file behind."""
    unfinished = path.with_name(path.name + ".unfinished")
    unfinished.write_text(text, encoding="utf-8")
    os.replace(unfinished, path)


def measure(
    store: MemberStore,
    work: Path,
    members: int,
    minutes: float | None,
    compare_one: Callable[[MemberStore, int], dict[str, Any]] = compare,
) -> bool:
    """Compare the members that are not in `work` yet. False if `minutes` ran out before the end."""
    until = math.inf if minutes is None else time.monotonic() + 60.0 * minutes
    for index in range(members):
        path, expected = _path(work, index), identity(store, index)
        if _stored(path, expected) is not None:
            continue
        if time.monotonic() >= until:
            return False
        row = {**compare_one(store, index), "identity": expected}
        write_whole(path, json.dumps(row) + "\n")
        sys.stdout.write(json.dumps(row) + "\n")
        sys.stdout.flush()
    return True


def launch_evidence(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The parts of `launch_evidence_template` that L4 reads, with **every** member compared."""
    template = launch_evidence_template()
    filled = {
        "solver_version": SOLVER_VERSION,
        "solver_source_sha256": solver_source_sha256(),
        "kernel_against_solver": [{key: row[key] for key in EVIDENCE_KEYS} for row in rows],
    }
    if not filled.keys() <= template.keys() or set(EVIDENCE_KEYS) != set(
        template["kernel_against_solver"][0]
    ):
        raise SystemExit("launch_evidence_template has changed; this script has to follow it")
    return filled


def document(store: MemberStore, work: Path, members: int) -> dict[str, Any]:
    """The record. Refuses fewer than eight members, or one that is missing or stale."""
    if members < NEEDED:
        raise SystemExit(f"L4 needs at least {NEEDED} members, not {members}")
    found = {i: _stored(_path(work, i), identity(store, i)) for i in range(members)}
    missing = [i for i, row in found.items() if row is None]
    if missing:
        raise SystemExit(f"not compared with this code and bed: {missing}; run `measure` again")
    rows = [row for row in found.values() if row is not None]
    return {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_kernel_check.py",
        "solver": SOLVER_NAME,
        "recording_source_sha256": recording_source_sha256(),
        "bed_sha256": fingerprint(store.terrain),
        "resolution_m": store.terrain.grid.resolution_m,
        "note": (
            "Compiled less plain, on whole members. Reach: the furthest river cell deeper than "
            f"{ARRIVAL_DEPTH_M:g} m and {RUNOUT_DEPTH_M:g} m, the larger difference of the two. "
            "Arrival: the largest relative difference at any transect, for each recorded depth, or "
            "in any corridor bin. Null where no number can be given, and then L4 does not hold. No "
            "arrival and no reach was kept."
        ),
        "equal_in_every_value": sum(bool(row["equal_in_every_value"]) for row in rows),
        "launch_evidence": launch_evidence(rows),
        "runs": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("measure", "report"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, required=True, help="folder for one file per member")
    parser.add_argument("--members", type=int, default=NEEDED, help="library members from 0 on")
    parser.add_argument(
        "--minutes", type=float, help="start no further member after this wall time"
    )
    args = parser.parse_args()
    store: MemberStore = _store_at(args.repo, LIBRARY_RESOLUTION_M, False)
    if args.what == "measure":
        args.work.mkdir(parents=True, exist_ok=True)
        if not measure(store, args.work, args.members, args.minutes):
            sys.stdout.write("time is up; run the same command again to go on\n")
            raise SystemExit(3)
        return
    record = document(store, args.work, args.members)
    path = args.repo / "reports" / "runout" / f"kernel_check_v{SOLVER_VERSION}.json"
    write_whole(path, json.dumps(record, indent=2) + "\n")
    sys.stdout.write(
        f"{record['equal_in_every_value']} of {len(record['runs'])} members are equal in every "
        f"value\nwrote {path}; copy its `launch_evidence` into launch_evidence.json by hand\n"
    )


if __name__ == "__main__":
    main()
