"""What will the v2 ensemble cost, at 60 m, at 30 m, or at a mix of the two?

Times a few library members across the plan's range of friction, each to the plan's horizon of six
simulated hours, at both grids, **one at a time**. Then adds up every block of the design
(`reports/runout_v2/PREREGISTRATION.md`, sections 5.3 and 5.5) against the stop at 40 core-hours.

**What is kept of a run is processor time and steps, with the load of the machine.** No arrival, no
reach, no depth and no status of a member is kept, printed or returned. The recorder that a member
of the ensemble carries runs along, because it costs time too, and is then thrown away.

The members are not chosen by hand. The logarithm of friction is cut into equal parts, which are
equally likely under the prior, and each part gives its most ordinary library member: the one whose
other parameters, and whose friction within the part, are nearest the middle of their ranges.

    python scripts/runout_timing_sweep.py measure --work DIR [--members 5] [--minutes M]
    python scripts/runout_timing_sweep.py report --work DIR [--members 5]

`measure` writes one small file for each run into DIR and skips those that are there and were made
with the same code, bed and inputs, so it can be stopped and started again. It exits with 3 when
`--minutes` ran out first. `report` writes `reports/runout/timing_sweep_v<solver version>.json`.

It writes no launch evidence, and it is not the pilot of condition L5.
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

from serac.models.runout.bed_check import fingerprint
from serac.models.runout.design_v2 import (
    BLOCKS,
    EXTENSION_MAX,
    GRID_RESOLUTION_M,
    HORIZON_S,
    LIBRARY_RESOLUTION_M,
    PRIORS,
    REGIME_SPLIT_MU,
    SETTINGS,
    Block,
    block,
    block_indices,
    member,
    member_values,
    regime_of,
)
from serac.models.runout.launch import MAX_BYTES, MAX_CORE_HOURS, _store_at
from serac.models.runout.library import (
    MAIN_BLOCK,
    recording_source_sha256,
    solver_source_sha256,
)
from serac.models.runout.member_run import MemberStore
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION, stable_hash
from serac.models.runout.release import emplace_release

COARSE, FINE = LIBRARY_RESOLUTION_M, GRID_RESOLUTION_M
GRIDS_M = (COARSE, FINE)
MEMBERS = 5
WARM_UP_S = 5.0
BUSY_LOAD = 1.0
"""Load of other programs before a run. Above it the machine was doing something else."""
PLANNED_MB = {COARSE: 0.4, FINE: 1.5}
"""Of one stored member, at most (section 5.5). Planned, and not measured here."""

SolverError = (ArithmeticError, ValueError, RuntimeError)
"""What `member_run` counts as the solver failing a member."""

Costs = dict[float, dict[int, float]]
"""Processor seconds by grid, then by library index."""
Plan = Callable[[str], float]
"""The grid that a member of the main blocks runs on, by its friction regime."""

PLANS: dict[str, tuple[str, Plan]] = {
    "60 m": ("every member at 60 m, as registered", lambda regime: COARSE),
    "30 m": ("every member at 30 m", lambda regime: FINE),
    "mix, low friction at 30 m": (
        f"regime A (mu below {REGIME_SPLIT_MU:g}) at 30 m, regime B at 60 m",
        lambda regime: FINE if regime == "A" else COARSE,
    ),
    "mix, high friction at 30 m": (
        f"regime B (mu from {REGIME_SPLIT_MU:g}) at 30 m, regime A at 60 m",
        lambda regime: FINE if regime == "B" else COARSE,
    ),
}


# -- which members ---------------------------------------------------------------------------------


def _unit(values: dict[str, float]) -> dict[str, float]:
    """Where each parameter lies in its range, 0 to 1, on the scale it is drawn on."""
    out = {}
    for p in PRIORS:
        x, low, high = values[p.name], p.low, p.high
        if p.log:
            x, low, high = math.log(x), math.log(low), math.log(high)
        out[p.name] = (x - low) / (high - low)
    return out


def chosen_members(count: int) -> list[int]:
    """The most ordinary library member of each of `count` equal parts of the friction range."""
    if count < 2:
        raise ValueError("at least 2 members are needed to span the friction range")
    which = block(MAIN_BLOCK)
    nearest: dict[int, tuple[float, int]] = {}
    for index in block_indices(which):
        place = _unit(member_values(which.seed, index))
        within = place.pop("mu") * count
        part = min(int(within), count - 1)
        away = sum((x - 0.5) ** 2 for x in (within - part, *place.values()))
        nearest[part] = min(nearest.get(part, (math.inf, -1)), (away, index))
    return [nearest[part][1] for part in range(count)]


# -- timing ----------------------------------------------------------------------------------------


def run_once(store: MemberStore, index: int, resolution_m: float, seconds: float) -> dict[str, Any]:
    """One member as the ensemble would run it. What is returned says nothing about the flow."""
    _, parameters, settings = member(block(MAIN_BLOCK), index)
    settings = settings.model_copy(update={"resolution_m": resolution_m, "max_time_s": seconds})
    began = time.process_time()
    release = emplace_release(store.terrain, parameters)
    solver, recorder = store._set_up(parameters, settings, release)
    recording = 0.0
    steps = 0

    def watch(*state: Any) -> None:
        nonlocal recording, steps
        at = time.process_time()
        recorder(*state)
        steps += 1
        recording += time.process_time() - at

    error = None
    try:
        result = solver.run(release.depth, observers=[watch])
    except SolverError as exc:
        error = type(exc).__name__
    else:
        # `outcome` calls such a member failed, and it is then run again at another cost
        if result.flags.hit_step_limit or not math.isfinite(result.mass_balance["relative_error"]):
            error = "Incomplete"
    return {
        "processor_s": round(time.process_time() - began, 3),
        "of_which_recording_s": round(recording, 3),
        "steps": steps,
        "error": error,
    }


def identity(store: MemberStore, index: int, resolution_m: float) -> str:
    """Of everything that can change what a run costs. A stored time with another one is stale."""
    _, parameters, settings = member(block(MAIN_BLOCK), index)
    return stable_hash(
        {
            "solver": store.source,
            "recording": recording_source_sha256(),
            "bed": fingerprint(store.terrain),
            "transects": [t.model_dump(mode="json") for t in store.transects],
            "parameters": parameters.model_dump(mode="json"),
            "settings": {
                **settings.model_dump(mode="json"),
                "resolution_m": resolution_m,
                "max_time_s": HORIZON_S,
            },
        }
    )


def _path(work: Path, index: int, resolution_m: float) -> Path:
    return work / f"timing_{resolution_m:g}m_{index:04d}.json"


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


StoreAt = Callable[[float], MemberStore]


def launcher_store(repo: Path) -> StoreAt:
    """The bed, transects and set-up of the launcher itself, whichever bed that is."""

    def at(resolution_m: float) -> MemberStore:
        store: MemberStore = _store_at(repo, resolution_m, False)
        return store

    return at


def measure(store_at: StoreAt, work: Path, members: list[int], minutes: float | None) -> bool:
    """Time what is not in `work` yet, one run after another. False if `minutes` ran out."""
    until = math.inf if minutes is None else time.monotonic() + 60.0 * minutes
    own_load = 0.0  # a run before this one, in this process, leaves a load of about 1 behind
    for resolution_m in GRIDS_M:
        store = store_at(resolution_m)
        warm = False
        for index in members:
            path, expected = _path(work, index, resolution_m), identity(store, index, resolution_m)
            if _stored(path, expected) is not None:
                continue
            if time.monotonic() >= until:
                return False
            if not warm:  # load the compiled code before the clock starts
                run_once(store, index, resolution_m, WARM_UP_S)
                warm = True
            before, wall = os.getloadavg()[0], time.perf_counter()
            busy = before - own_load > BUSY_LOAD
            timed = run_once(store, index, resolution_m, HORIZON_S)
            own_load = 1.0
            row = {
                "index": index,
                "resolution_m": resolution_m,
                "mu": member_values(block(MAIN_BLOCK).seed, index)["mu"],
                **timed,
                "load_average_before": round(before, 2),
                "load_average_after": round(os.getloadavg()[0], 2),
                "machine_was_busy": busy,
                "share_of_a_core": round(
                    timed["processor_s"] / max(time.perf_counter() - wall, 1e-9), 2
                ),
                "bed_sha256": fingerprint(store.terrain),
                "identity": expected,
            }
            write_whole(path, json.dumps(row) + "\n")
            sys.stdout.write(json.dumps(row) + "\n")
            sys.stdout.flush()
            if busy:
                sys.stdout.write(f"  the machine was busy (load {before:.1f}): not a final time\n")
    return True


# -- adding up -------------------------------------------------------------------------------------


def cost_s(costs: Costs, resolution_m: float, mu: float) -> float:
    """Processor seconds of a member: between the timed ones by log friction, flat beyond them."""
    seed = block(MAIN_BLOCK).seed
    points = sorted(
        (math.log(member_values(seed, i)["mu"]), s) for i, s in costs[resolution_m].items()
    )
    return float(np.interp(math.log(mu), [p[0] for p in points], [p[1] for p in points]))


def block_cost(which: Block, plan: Plan, costs: Costs) -> dict[str, Any]:
    """Core-hours of one block. The grid block runs on the grid its library members do not."""
    settings = member(which, block_indices(which)[0])[2]
    slower = float(SETTINGS["cfl"]) / settings.cfl
    pairs_grids = "resolution_m" in which.settings
    hours = dearest = 0.0
    fine = 0
    for index in block_indices(which):
        mu = member_values(which.seed, index)["mu"]
        resolution_m = plan(regime_of(mu))
        if pairs_grids:
            resolution_m = FINE if resolution_m == COARSE else COARSE
        fine += resolution_m == FINE
        hours += slower * cost_s(costs, resolution_m, mu) / 3600.0
        dearest += slower * max(costs[resolution_m].values()) / 3600.0
    return {
        "runs": which.size,
        "runs_at_30m": fine,
        "core_hours": round(hours, 2),
        "core_hours_if_all_cost_the_dearest": round(dearest, 2),
    }


def project(plan: Plan, costs: Costs) -> dict[str, Any]:
    """Every block that is always run, and apart from them what may be added later."""
    always = {b.name: block_cost(b, plan, costs) for b in BLOCKS if not b.only_after_failure}
    held_back = {b.name: block_cost(b, plan, costs) for b in BLOCKS if b.only_after_failure}
    library = always[MAIN_BLOCK]
    total = {
        key: round(sum(row[key] for row in always.values()), 2)
        for key in ("runs", "runs_at_30m", "core_hours", "core_hours_if_all_cost_the_dearest")
    }
    planned_mb = (
        total["runs_at_30m"] * PLANNED_MB[FINE]
        + (total["runs"] - total["runs_at_30m"]) * PLANNED_MB[COARSE]
    )
    return {
        "blocks": always,
        "total": total,
        "planned_storage_mb_at_most": round(planned_mb, 1),
        "planned_storage_within_the_cap": planned_mb * 1e6 <= MAX_BYTES,
        "within_the_stop": total["core_hours"] <= MAX_CORE_HOURS,
        "within_the_stop_if_all_cost_the_dearest": (
            total["core_hours_if_all_cost_the_dearest"] <= MAX_CORE_HOURS
        ),
        "not_in_the_total": {
            "library_grown_to_its_maximum_core_hours": round(
                library["core_hours"] * EXTENSION_MAX / library["runs"], 2
            ),
            **{f"{name}_core_hours": row["core_hours"] for name, row in held_back.items()},
        },
    }


def add_up(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Everything in the record that follows from its runs."""
    costs: Costs = {grid: {} for grid in GRIDS_M}
    for row in rows:
        costs[row["resolution_m"]][row["index"]] = row["processor_s"]
    plans = {name: {"what": what, **project(plan, costs)} for name, (what, plan) in PLANS.items()}
    coarse, fine = (plans[name]["total"]["core_hours"] for name in ("60 m", "30 m"))
    share = (MAX_CORE_HOURS - coarse) / (fine - coarse) if fine > coarse else 1.0
    return {
        "stop_core_hours": MAX_CORE_HOURS,
        "storage_cap_mb": round(MAX_BYTES / 1e6, 1),
        "plans": plans,
        "share_at_30m_that_fits_the_stop": round(min(max(share, 0.0), 1.0), 3),
    }


def rows_of(store_at: StoreAt, work: Path, members: list[int]) -> list[dict[str, Any]]:
    """Every run the report needs. Refuses if one is missing, stale or was broken off."""
    rows, missing = [], []
    for resolution_m in GRIDS_M:
        store = store_at(resolution_m)
        for index in members:
            row = _stored(_path(work, index, resolution_m), identity(store, index, resolution_m))
            if row is None:
                missing.append(f"{index} at {resolution_m:g} m")
            else:
                rows.append(row)
    if missing:
        raise SystemExit(
            f"not timed with this code and bed: {', '.join(missing)}; run `measure` again"
        )
    broken = [f"{r['index']} at {r['resolution_m']:g} m ({r['error']})" for r in rows if r["error"]]
    if broken:
        raise SystemExit(f"the solver raised, so the cost is not known: {', '.join(broken)}")
    return rows


def document(rows: list[dict[str, Any]]) -> dict[str, Any]:
    before = [r["load_average_before"] for r in rows]
    return {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_timing_sweep.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "solver_source_sha256": solver_source_sha256(),
        "horizon_s": HORIZON_S,
        "machine": {
            "cores": os.cpu_count(),
            "load_average_before_a_run": [min(before), max(before)],
            "busy": any(r["machine_was_busy"] for r in rows),
        },
        "note": (
            "Processor time and steps of single runs. No arrival, reach, depth or status was kept. "
            "Between the timed members the cost follows the logarithm of friction; volume, xi and "
            "entrainment are near the middle of their ranges, so their effect on cost is not in "
            "it. A finer CFL number costs in proportion. A smaller dry depth, the second bed and "
            "no entrainment are taken to change no cost. None of the four was timed. Building the "
            "terrain and writing a member are not included. Storage is the plan's own upper figure "
            "for each member and was not measured; the share that fits the stop looks at "
            "core-hours alone. If the main members run at 30 m, the "
            "grid block is taken to run at 60 m; that, and any grid but 60 m, needs an amendment."
        ),
        **add_up(rows),
        "runs": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("measure", "report"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, required=True, help="folder for one file per run")
    parser.add_argument("--members", type=int, default=MEMBERS, help="how many frictions to time")
    parser.add_argument("--minutes", type=float, help="start no further run after this wall time")
    args = parser.parse_args()
    store_at, members = launcher_store(args.repo), chosen_members(args.members)
    if args.what == "measure":
        args.work.mkdir(parents=True, exist_ok=True)
        if not measure(store_at, args.work, members, args.minutes):
            sys.stdout.write("time is up; run the same command again to go on\n")
            raise SystemExit(3)
        return
    record = document(rows_of(store_at, args.work, members))
    path = args.repo / "reports" / "runout" / f"timing_sweep_v{SOLVER_VERSION}.json"
    write_whole(path, json.dumps(record, indent=2) + "\n")
    for name, plan in record["plans"].items():
        total = plan["total"]
        sys.stdout.write(
            f"{name}: {total['core_hours']} core-hours for {total['runs']} runs, "
            f"{total['core_hours_if_all_cost_the_dearest']} if all cost the dearest "
            f"(stop {MAX_CORE_HOURS:g}); storage planned at most "
            f"{plan['planned_storage_mb_at_most']:.0f} MB (cap {record['storage_cap_mb']:.0f})\n"
        )
    sys.stdout.write(f"wrote {path}\n")


if __name__ == "__main__":
    main()
