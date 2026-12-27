"""What the registered design costs, from the cost of a member (section 13 of the protocol).

The times come from `scripts/runout_benchmark_cost.py`, which measures them on synthetic valleys.
Here they are added up over the members the protocol asks for, and compared with its budget. Above
the budget every event alike drops to the registered smaller design. Nothing here chooses anything.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from serac.benchmark.protocol import TARGET_EVENT
from serac.domain.common import SHA256_PATTERN
from serac.errors import SeracError

BOUNDS = ("low", "central", "high")


class CostError(SeracError):
    """There is no usable measurement of what the benchmark costs."""


def cost_path(solver_version: str) -> Path:
    return Path(f"reports/runout_benchmark/cost_v{solver_version}.json")


class Seconds(BaseModel):
    """Processor seconds of a mean member."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    low: float = Field(ge=0)
    central: float = Field(gt=0)
    high: float = Field(gt=0)


class EventCost(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    member_s: Seconds
    half_cell_member_s: Seconds


class CostRecord(BaseModel):
    """What a freeze needs of the cost report. The rest of the file is for readers."""

    model_config = ConfigDict(extra="allow", frozen=True)

    provenance: Literal["synthetic"]
    solver_version: str
    solver_code_sha256: str = Field(pattern=SHA256_PATTERN)
    events: dict[str, EventCost]
    projection: dict[str, Any]
    """What `project_design` made of `events` when the record was written."""

    def costs(self) -> dict[str, dict[str, dict[str, float]]]:
        """`events` in the form `project_design` takes."""
        return {
            name: one.model_dump(include={"member_s", "half_cell_member_s"})
            for name, one in self.events.items()
        }


def load_cost(root: Path, solver_version: str) -> CostRecord:
    path = root / cost_path(solver_version)
    try:
        return CostRecord.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CostError(f"no cost record for solver v{solver_version} at {path}") from exc
    except ValueError as exc:
        raise CostError(f"{path} is not a cost record: {exc}") from exc


Row = Mapping[str, Any]
SHARES = (0.05, 0.1, 0.25, 0.5)
"""How far along a run is, in steps, when the extrapolation is tried on runs that did finish."""
LEAST_STEPS = 500
"""Shorter runs are sampled too seldom to try it on."""


@dataclass(frozen=True)
class Guide:
    """What the same member at a larger cell size says: the steps to expect and the cost curve."""

    steps: float
    curve: Sequence[float]
    """Share of the processor time used at each twentieth of the steps."""
    finished: bool

    def used_at(self, steps: float) -> float:
        n = len(self.curve)
        return float(
            np.interp(min(steps / self.steps, 1.0), np.arange(n + 1) / n, [0, *self.curve])
        )


def step_ratio(rows: Sequence[Row], larger: float) -> float:
    """Steps at half of a cell size over steps at that size, over the pairs that both finished."""
    at = {(r["event"], r["ground"], r["member"], r["refinement"]): r for r in rows}
    pairs = [
        (at[*key[:3], 2 * larger]["steps"], r["steps"])
        for key, r in at.items()
        if key[3] == larger and r["finished"] and at.get((*key[:3], 2 * larger), {}).get("finished")
    ]
    if not pairs:
        raise CostError("no member finished at both cell sizes, so their steps cannot be compared")
    return float(sum(fine for fine, _ in pairs) / sum(coarse for _, coarse in pairs))


def _guides(rows: Sequence[Row]) -> dict[int, Guide]:
    """The guide of every run that has one, by its place in `rows`.

    It is the nearest larger cell size that finished, or else the largest there is, which is then
    taken to go on to its time limit.
    """
    at = {(r["event"], r["ground"], r["member"], r["refinement"]): r for r in rows}
    ratios = {0.5: step_ratio(rows, 0.5), 1: step_ratio(rows, 1)}
    out = {}
    for place, r in enumerate(rows):
        size, ratio = r["refinement"], 1.0
        while size > 0.5:
            size = size / 2
            ratio *= ratios[size]
            other = at[r["event"], r["ground"], r["member"], size]
            if other["finished"] or size == 0.5:
                out[place] = Guide(
                    ratio * other["to_the_end_steps"], other["curve"], bool(other["finished"])
                )
                break
    return out


def extrapolation_errors(rows: Sequence[Row], guides: Mapping[int, Guide]) -> dict[float, Any]:
    """Actual cost over extrapolated cost, had the runs that finished been stopped part way.

    `low` and `high` are the mean ratio less and plus two standard errors, and never on the wrong
    side of 1. What is wanted is the error of a sum over many members, so the mean counts and not
    the median or the worst case, which are reported beside it. `of_the_sum` is the same error with
    each run weighted by its cost. Only runs that finished can be tried, which leaves out the long
    ones the rule is used on. How many of them were at half the cell size is reported too.
    """
    found: dict[float, Any] = {}
    for share in SHARES:
        ratios, actual, half = [], [], 0
        for place, guide in guides.items():
            r = rows[place]
            if r["finished"] and guide.finished and r["steps"] >= LEAST_STEPS:
                own = Guide(r["steps"], r["curve"], True)
                part = own.used_at(share * r["steps"])
                ratios.append(guide.used_at(share * r["steps"]) / part)
                actual.append(float(r["processor_s"]))
                half += r["refinement"] == 2
        if len(ratios) < 2:
            raise CostError("no run that finished can show how good the extrapolation is")
        mean = statistics.fmean(ratios)
        two = 2 * statistics.stdev(ratios) / math.sqrt(len(ratios))
        found[share] = {
            "low": min(1.0, mean - two),
            "high": max(1.0, mean + two),
            "mean": mean,
            "median": statistics.median(ratios),
            "lowest": min(ratios),
            "highest": max(ratios),
            "of_the_sum": sum(actual) / sum(a / r for a, r in zip(actual, ratios, strict=True)),
            "runs": len(ratios),
            "runs_at_half_the_cell_size": half,
        }
    return found


def whole_run_s(
    row: Row, guide: Guide | None, errors: Mapping[float, Any], *, correct: bool = True
) -> dict[str, float]:
    """Processor seconds of a whole run. A run that finished has one value.

    One that was stopped is extrapolated: what it used, over the share of the cost that its guide
    had used at the same share of the steps. In the mean that comes out too low, so the central
    value is raised by the mean error of the rule, and never lowered. Without `correct` it is left
    as it is. The ends come from the errors too, all at the nearest share tried that is no larger.
    Where the guide did not finish either, or there is none, the run is taken to go on to its time
    limit, and `low` is only what was used. With no guide the rule was not used, so its mean error
    does not apply: a run cannot be expected to cost more than going on to the limit.
    """
    used = float(row["processor_s"])
    if row["finished"]:
        return dict.fromkeys(BOUNDS, used)
    steps = row["to_the_end_steps"] if guide is None else guide.steps
    share = row["steps"] / steps
    error = errors[max([s for s in SHARES if s <= share], default=SHARES[0])]
    whole = float(row["to_the_end_s"]) if guide is None else used / guide.used_at(row["steps"])
    known = guide is not None and guide.finished
    raised = max(error["mean"], 1.0) if correct and guide is not None else 1.0
    return {
        "low": max(used, whole * error["low"]) if known else used,
        "central": max(used, whole * raised),
        "high": max(used, whole * error["high"]),
    }


def _mean_member(
    runs: Sequence[Row], seconds: Sequence[Mapping[str, float]]
) -> tuple[dict[str, float], dict[str, float], dict[str, float]]:
    """A mean member of one event at its own and at half cell size, and how the grounds compare."""
    cost: dict[tuple[str, float], dict[int, Mapping[str, float]]] = {}
    for r, taken in zip(runs, seconds, strict=True):
        cost.setdefault((str(r["ground"]), float(r["refinement"])), {})[int(r["member"])] = taken
    first = str(runs[0]["ground"])

    def ratio(top: tuple[str, float], below: tuple[str, float], which: str) -> float:
        """Over the members of `top`. The lower group enters at its central value."""
        some, under = cost[top], cost[below]
        return sum(c[which] for c in some.values()) / sum(under[k]["central"] for k in some)

    large = cost[first, 0.5]
    mean = {b: statistics.fmean(c[b] for c in large.values()) for b in BOUNDS}
    error = statistics.stdev(c["central"] for c in large.values()) / math.sqrt(len(large))
    mean["low"], mean["high"] = max(mean["low"] - 2 * error, 0.0), mean["high"] + 2 * error
    grounds = {g: ratio((g, 1.0), (first, 1.0), "central") for g, size in cost if size == 1.0}
    ends = {
        "low": min(grounds.values()),
        "central": statistics.fmean(grounds.values()),
        "high": max(grounds.values()),
    }
    full = {b: mean[b] * ratio((first, 1.0), (first, 0.5), b) * ends[b] for b in BOUNDS}
    half = {b: full[b] * ratio((first, 2.0), (first, 1.0), b) for b in BOUNDS}
    return full, half, grounds


def summarise(
    rows: Sequence[Row], *, correct: bool = True
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Processor seconds of a mean member of each event, and how good the extrapolation is.

    The mean over the design comes from the runs at twice the cell size on the first ground, of
    which there are most. It is carried to the event's cell size by the ratio over the members run
    at both, and from there in the same way to half the cell size. The other ground is compared with
    the first at the event's cell size. The ends of the range add up everything in one direction:
    two standard errors of the mean over the members, the ends of every extrapolated run, and the
    cheaper or the dearer ground. They carry the errors of the extrapolation themselves, so raising
    the central value by its mean error, which is what `correct` asks for, does not move them.
    """
    guides = _guides(rows)
    errors = extrapolation_errors(rows, guides)
    out: dict[str, dict[str, Any]] = {}
    for event in dict.fromkeys(str(r["event"]) for r in rows):
        mine = [(place, r) for place, r in enumerate(rows) if r["event"] == event]

        def whole(corrected: bool) -> list[dict[str, float]]:
            return [
                whole_run_s(r, guides.get(place), errors, correct=corrected)
                for place, r in mine  # noqa: B023
            ]

        plain = _mean_member([r for _, r in mine], whole(False))
        full, half, grounds = _mean_member([r for _, r in mine], whole(correct))
        for which in ("low", "high"):
            full[which], half[which] = plain[0][which], plain[1][which]
        out[event] = {
            "cells": next(r["cells"] for _, r in mine if r["refinement"] == 1),
            "runs": len(mine),
            "stopped": sum(not r["finished"] for _, r in mine),
            "member_s": {b: round(full[b], 1) for b in BOUNDS},
            "half_cell_member_s": {b: round(half[b], 1) for b in BOUNDS},
            "relative_to_first_ground": {g: round(v, 2) for g, v in grounds.items()},
        }
    rule = {
        "steps_at_half_the_cell_size": [step_ratio(rows, 0.5), step_ratio(rows, 1)],
        "actual_over_extrapolated_when_stopped_at": {
            f"{s:g}": {k: round(v, 3) for k, v in e.items()} for s, e in errors.items()
        },
    }
    return out, rule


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
                        coarse * events[event]["member_s"][which]
                        + fine * events[event]["half_cell_member_s"][which]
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
