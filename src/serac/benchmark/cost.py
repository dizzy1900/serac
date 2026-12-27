"""What the registered design costs, from the cost of a member (section 13 of the protocol).

The times come from `scripts/runout_benchmark_cost.py`, which measures them on synthetic valleys.
Here they are added up over the members the protocol asks for, and compared with its budget. Above
the budget every event alike drops to the registered smaller design. Nothing here chooses anything.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from serac.benchmark.protocol import TARGET_EVENT
from serac.domain.common import SHA256_PATTERN
from serac.errors import SeracError

BOUNDS = ("low", "central", "high")


class CostError(SeracError):
    """There is no usable measurement of what the benchmark costs."""


def cost_path(solver_version: str) -> Path:
    return Path(f"reports/runout_benchmark/cost_v{solver_version}.json")


class CostRecord(BaseModel):
    """What a freeze needs of the cost report. The rest of the file is for readers."""

    model_config = ConfigDict(extra="allow", frozen=True)

    provenance: Literal["synthetic"]
    solver_version: str
    solver_code_sha256: str = Field(pattern=SHA256_PATTERN)
    events: dict[str, Any]
    projection: dict[str, Any]


def load_cost(root: Path, solver_version: str) -> CostRecord:
    path = root / cost_path(solver_version)
    try:
        return CostRecord.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CostError(f"no cost record for solver v{solver_version} at {path}") from exc
    except ValueError as exc:
        raise CostError(f"{path} is not a cost record: {exc}") from exc


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def extrapolation_factor(rows: Sequence[Mapping[str, Any]]) -> float:
    """By how much a run that finished cost more than was projected half way through, at worst.

    At least 1. Applied to the high end of every run that was stopped at the cap.
    """
    ratios = [
        float(r["processor_s"] / r["projected_early_s"]["0.5"])
        for r in rows
        if r["finished"] and "0.5" in r.get("projected_early_s", {})
    ]
    return max([1.0, *ratios])


def step_ratio(rows: Sequence[Mapping[str, Any]]) -> float:
    """Steps at half the cell size over steps at full size, over the pairs that both finished."""
    pairs = _pairs(rows)
    done = [(f["steps"], c["steps"]) for f, c in pairs if f["finished"] and c["finished"]]
    if not done:
        raise CostError("no member finished at both cell sizes, so their steps cannot be compared")
    return float(sum(f for f, _ in done) / sum(c for _, c in done))


def _pairs(
    rows: Sequence[Mapping[str, Any]],
) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    def key(r: Mapping[str, Any]) -> tuple[Any, ...]:
        return r["event"], r["ground"], r["member"]

    coarse = {key(r): r for r in rows if r["refinement"] == 1}
    return [(r, coarse[key(r)]) for r in rows if r["refinement"] == 2]


def whole_run_s(
    row: Mapping[str, Any], full_size: Mapping[str, Any] | None, factor: float, ratio: float
) -> dict[str, float]:
    """Processor seconds of a whole run. A run that finished has one value.

    One that was stopped at the cap is extrapolated by steps. `low` is what it had used. `high` is
    what it costs to go on to the time limit, times `factor`. `central` is the same without the
    factor. Where the member finished at full cell size, `central` takes that run's steps times
    `ratio` instead.
    """
    used, limit = float(row["processor_s"]), float(row["whole_run_s"])
    if row["finished"]:
        return dict.fromkeys(BOUNDS, used)
    central = limit
    if full_size is not None and full_size["finished"]:
        left = max(ratio * full_size["steps"] - row["steps"], 0.0)
        central = min(used + left * row["recent_s_per_step"], limit)
    return {"low": used, "central": central, "high": limit * factor}


def summarise(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Processor seconds of a mean member of each event, at its cell size and at half of it.

    The first ground carries most of the members. Another ground, and half the cell size, are
    measured on a few of the same members: their mean is the ratio to those, times the mean of all.
    `central` is the mean over the grounds, `low` the cheapest and `high` the dearest ground with
    two standard errors of the mean over the members added.
    """
    factor, ratio = extrapolation_factor(rows), step_ratio(rows)
    out: dict[str, dict[str, Any]] = {}
    for event in dict.fromkeys(str(r["event"]) for r in rows):
        mine = [r for r in rows if r["event"] == event]
        full_size = {(r["ground"], r["member"]): r for r in mine if r["refinement"] == 1}
        cost: dict[tuple[str, int], dict[int, dict[str, float]]] = {}
        for r in mine:
            other = full_size[r["ground"], r["member"]] if r["refinement"] == 2 else None
            place = cost.setdefault((str(r["ground"]), int(r["refinement"])), {})
            place[int(r["member"])] = whole_run_s(r, other, factor, ratio)
        grounds = list(dict.fromkeys(ground for ground, _ in cost))
        main = cost[grounds[0], 1]
        mean = {b: _mean([c[b] for c in main.values()]) for b in BOUNDS}
        spread = sum((c["high"] - mean["high"]) ** 2 for c in main.values()) / (len(main) - 1)
        mean["high"] += 2.0 * math.sqrt(spread / len(main))

        def relative(
            some: Mapping[int, Mapping[str, float]],
            which: str,
            main: Mapping[int, Mapping[str, float]] = main,
        ) -> float:
            return sum(c[which] for c in some.values()) / sum(main[k][which] for k in some)

        by_ground = {g: {b: relative(cost[g, 1], b) for b in BOUNDS} for g in grounds}
        half = {b: relative(cost[grounds[0], 2], b) for b in BOUNDS}
        coarse = {
            "low": mean["low"] * min(g["low"] for g in by_ground.values()),
            "central": mean["central"] * _mean([g["central"] for g in by_ground.values()]),
            "high": mean["high"] * max(g["high"] for g in by_ground.values()),
        }
        out[event] = {
            "cells": full_size[grounds[0], min(main)]["cells"],
            "runs": len(mine),
            "stopped_at_the_cap": sum(not r["finished"] for r in mine),
            "coarse_member_s": {b: round(coarse[b], 1) for b in BOUNDS},
            "fine_member_s": {b: round(coarse[b] * half[b], 1) for b in BOUNDS},
            "half_cell_over_full": round(half["central"], 1),
            "dearest_member_s": round(max(c["central"] for c in main.values()), 1),
            "relative_to_first_ground": {g: round(v["central"], 2) for g, v in by_ground.items()},
        }
    return out


def planned_runs(
    protocol: Mapping[str, Any], *, fallback: bool = False
) -> dict[str, dict[str, tuple[int, int]]]:
    """Members at full and at half cell size, by event, for four readings of "the whole design".

    1. `section_13_table`: the table of section 13, with no top-up.
    2. `with_the_top_ups_expected`: also what D7 found a scored site to need, two batches for its
       likelihood and one for its forecast.
    3. `with_the_new_analyses_at_most`: also every top-up of the analyses of A36, A37 and A40, and
       of rule R8 (D17).
    4. `every_permitted_top_up`: also those of the other sensitivities, and the second batch of the
       primary forecast. No run of the harness can need more.
    """
    design, rule = protocol["design"], protocol["inference"]
    sizes = design["fallback_if_over_budget"] if fallback else design
    first, second, pairs = (sizes[k] for k in ("stage1_members", "stage2_members", "fine_pairs"))
    batch = rule["top_up_members"]
    most = rule["max_top_ups"] * batch
    classes = [spec["class"] for spec in protocol["sites"].values()]
    others = [event for event in protocol["other_events"] if "shakedown" in _role(protocol, event)]
    # Spread halved and doubled, tier F, and the two other wet depths, each with its own top-ups
    earlier = len(protocol["population_model"]["sensitivity_scale_multipliers"]) + 1
    earlier += len(protocol["definitions"]["wet_depth_sensitivity_m"])
    out: dict[str, dict[str, tuple[int, int]]] = {}
    for name in SCENARIOS:
        runs: dict[str, tuple[int, int]] = {}
        level = SCENARIOS.index(name)
        for spec in protocol["sites"].values():
            for place, event in enumerate(spec["events"]):
                members = first + second
                if place == 0:  # a twin is run and never scored, so nothing tops it up (C7)
                    members += (most + batch) if level >= 1 else 0
                    if level >= 2:
                        # without zero entrainment, with Langtang's friction, and within its class
                        members += most * (2 + (classes.count(spec["class"]) > 1))
                    if level >= 3:
                        members += (most - batch) + most * earlier
                runs[event] = (members, pairs)
        for event in others:
            runs[event] = (design["shakedown_members"], design["shakedown_fine_pairs"])
        runs[TARGET_EVENT] = (first + (most if level >= 2 else 0), pairs)
        out[name] = runs
    return out


SCENARIOS = (
    "section_13_table",
    "with_the_top_ups_expected",
    "with_the_new_analyses_at_most",
    "every_permitted_top_up",
)


def _role(protocol: Mapping[str, Any], event: str) -> str:
    return str(protocol["other_events"][event])


def project_design(
    protocol: Mapping[str, Any], events: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """Core-hours of the registered design and of its fallback, against the budget."""
    budget = float(protocol["design"]["budget_core_hours"])
    out: dict[str, Any] = {"budget_core_hours": budget}
    for name, fallback in (("registered_design", False), ("fallback_design", True)):
        block: dict[str, Any] = {}
        for scenario, runs in planned_runs(protocol, fallback=fallback).items():
            missing = sorted(set(runs) - set(events))
            if missing:
                raise CostError("no cost was measured for " + ", ".join(missing))
            hours = {
                which: sum(
                    (
                        coarse * events[event]["coarse_member_s"][which]
                        + fine * events[event]["fine_member_s"][which]
                    )
                    / 3600.0
                    for event, (coarse, fine) in runs.items()
                )
                for which in BOUNDS
            }
            block[scenario] = {
                "runs": sum(coarse for coarse, _ in runs.values()),
                "runs_at_half_cell": sum(fine for _, fine in runs.values()),
                "core_hours": {which: round(value, 1) for which, value in hours.items()},
                "over_budget": {which: value > budget for which, value in hours.items()},
            }
        out[name] = block
    return out
