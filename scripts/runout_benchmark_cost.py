"""What will the hindcast benchmark cost? Timed on synthetic valleys, never on an event.

Section 13 of `reports/runout_benchmark/PREREGISTRATION.md` asks for the cost to be measured "on the
idealised cases before the freeze", and section 12 bars a run of any benchmark event until the
solver's gates hold. So no event's terrain, release or path file is opened here. For each event a
valley is made up with that event's grid, cell size, time limit and volume, and with the ends, the
length and the drop of its path, typed in below. Its bends, its slopes and its side walls are
invented. The harness's own set-up of a member (`serac.benchmark.simulate.prepare`) is then run on
it, with members from the registered design.

**What is kept of a run is processor time, steps and counts of wet cells on the invented
ground.** No map, depth, reach, arrival or duration is kept, printed or returned.

A run is stopped once it has used about two minutes of processor time (`CAP_S`), and the rest is
extrapolated by steps. The guide is the same member on the same valley at twice the cell size, which
costs about an eighth and mostly finishes: it says how many steps a whole run takes and how the cost
grows along the way (`serac.benchmark.cost`). It is also run for more members than the others, so
that the mean over the design rests on 32 of them.

    python scripts/runout_benchmark_cost.py measure --work DIR [--event ID ...]
    python scripts/runout_benchmark_cost.py report [--work DIR]

`measure` writes one small file for each run into DIR and skips those that are there and were made
with the same solver code, so it can be stopped and started again. `report` writes
`reports/runout_benchmark/cost_v<solver version>.json`. The record holds every run with its cost
curve, so without DIR `report` adds the record's own runs up again, for example after an amendment
to the design.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import gaussian_filter
from scipy.optimize import brentq

from serac.adapters.eo.cog_window import GridWindow
from serac.benchmark.cost import cost_path, project_design, summarise
from serac.benchmark.emplace import refine
from serac.benchmark.inference import Box, Members, design_members
from serac.benchmark.packs import PACKS_DIR, EventInputs, load_inputs
from serac.benchmark.protocol import TARGET_EVENT, load_protocol
from serac.benchmark.runner import SHAKEDOWN_EVENT, solver_code_sha256
from serac.benchmark.simulate import FirstWet, Site, _refine_surface, along_path, prepare
from serac.benchmark.target import target_box
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION
from serac.models.runout.terrain import (
    EROSION_MAX_DEPTH_M,
    EROSION_OFFSET_SCALE_M,
    EROSION_SLOPE_CUTOFF_DEG,
    slope_degrees,
)

F64 = NDArray[np.float64]

REFINEMENTS = (0.5, 1, 2)
"""Twice the event's cell size, its own, and half of it."""
CAP_S = {0.5: 120.0, 1: 90.0, 2: 90.0}
MEMBERS: dict[str, tuple[int, int, int]] = {"confined": (32, 8, 3), "open": (4, 4, 0)}
"""Members timed on each ground, for each of `REFINEMENTS`: the first points of the registered
sequence. The first 8, and the first 32, put as many members in each eighth of the range of every
parameter, so their mean stands for the mean over the box."""
SHAPES = tuple(MEMBERS)
"""`confined`: 30 degree walls all the way. `open`: from half way down the walls fall to 1 degree,
like a fan, so that the flow can spread."""
OPEN_FROM = 0.5
FLOOR_HALF_WIDTH_M = 60.0
RELEASE_THICKNESS_M = 40.0
PROFILE_DECAY = 4.0
"""The long profile is exp(-4 s): steep at the top, about 1/55 of that at the end."""
ROUGHNESS_M = 2.0
SAMPLE_STEPS = 50
YARDSTICK_S = 30.0
"""Simulated seconds of the fixed small run that is timed before every member."""


class CapReachedError(Exception):
    """The run has used its processor time."""


@dataclass(frozen=True)
class Shape:
    """All that is taken from an event: sizes, the two ends of its path, and its total drop."""

    rows: int
    cols: int
    cell_m: float
    start: tuple[float, float]
    end: tuple[float, float]
    """Where the valley begins and ends, as shares of the window from its west and north sides."""
    length_m: float
    drop_m: float


# start, end and drop are those of each pack's path, rounded; the course between them is invented
SHAPES_OF: dict[str, Shape] = {
    "chamoli-2021": Shape(970, 717, 30.0, (0.67, 0.87), (0.0, 0.14), 32_200.0, 4_200.0),
    "blatten-2025": Shape(1100, 1113, 8.0, (0.88, 0.41), (0.15, 1.0), 12_600.0, 1_900.0),
    "piz-cengalo-bondo-2017": Shape(412, 671, 30.0, (0.77, 0.68), (0.0, 0.45), 19_600.0, 2_900.0),
    "kolka-karmadon-2002": Shape(1523, 717, 30.0, (0.25, 0.9), (0.43, 0.0), 51_000.0, 3_800.0),
    "aru-co-2016-07": Shape(678, 932, 30.0, (0.5, 0.51), (0.67, 0.0), 13_000.0, 900.0),
    "flat-creek-2015": Shape(1178, 936, 20.0, (0.34, 0.79), (0.83, 0.39), 18_200.0, 1_650.0),
    # No pack exists. The window is the 60 m one of reports/runout/terrain.json, the length that of
    # its centreline, and the ends are a guess.
    TARGET_EVENT: Shape(1024, 879, 60.0, (0.9, 0.05), (0.05, 0.95), 100_000.0, 5_100.0),
}
SAME_AS = {SHAKEDOWN_EVENT: "aru-co-2016-07", "flat-creek-2013": "flat-creek-2015"}
"""Events on the grid of another, whose volume is within a factor of 2.1 of it: not timed again."""


def inputs_of(root: Path, event_id: str) -> EventInputs:
    """Volume, density and time limit. For Langtang, those that the protocol fixes for it."""
    if event_id != TARGET_EVENT:
        return load_inputs(root / PACKS_DIR, event_id)
    stand_in = load_inputs(root / PACKS_DIR, "aru-co-2016-07")
    volume = stand_in.release.volume_m3.model_copy(update={"low": 1.0e7, "high": 4.9e8})
    release = stand_in.release.model_copy(update={"volume_m3": volume, "rock_fraction": None})
    horizon = load_protocol(root)["target"]["horizon_s"]
    return stand_in.model_copy(update={"release": release, "time_limit_s": horizon})


def centreline(shape: Shape) -> F64:
    """A course of the given length between the two ends: a bow or a few bends inside the window."""
    width, height = shape.cols * shape.cell_m, shape.rows * shape.cell_m
    a = np.array([shape.start[0] * width, -shape.start[1] * height])
    b = np.array([shape.end[0] * width, -shape.end[1] * height])
    chord = b - a
    span = float(np.hypot(*chord))
    across = np.array([-chord[1], chord[0]]) / span
    u = np.linspace(0.0, 1.0, 2001)[:, None]

    def bent(half_waves: int, amplitude: float) -> F64:
        out: F64 = a + u * chord + amplitude * np.sin(half_waves * math.pi * u) * across
        return out

    def length(line: F64) -> float:
        return float(np.hypot(*np.diff(line, axis=0).T).sum())

    for half_waves in range(1, 13):
        amplitude = brentq(lambda x, n=half_waves: length(bent(n, x)) - shape.length_m, 0.0, span)
        for sign in (1.0, -1.0):
            line = bent(half_waves, sign * amplitude)
            if (
                line[:, 0].min() >= -1.0
                and line[:, 0].max() <= width + 1.0
                and line[:, 1].max() <= 1.0
                and line[:, 1].min() >= -height - 1.0
            ):
                return line
    raise ValueError("no course of that length fits in the window")


def _halve(z: F64) -> F64:
    """The mean of every block of two by two cells; an odd last row or column is dropped."""
    rows, cols = z.shape[0] // 2, z.shape[1] // 2
    out: F64 = z[: 2 * rows, : 2 * cols].reshape(rows, 2, cols, 2).mean(axis=(1, 3))
    return out


def valley(inputs: EventInputs, shape: Shape, form: str, refinement: float = 1) -> Site:
    """Made-up ground with the size of an event, laid out as the harness lays out a real one."""
    line = centreline(shape)
    chainage = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    rows, cols = np.indices((shape.rows, shape.cols))
    centres = np.stack(
        [(cols.ravel() + 0.5) * shape.cell_m, -(rows.ravel() + 0.5) * shape.cell_m], axis=1
    )
    offset, along = along_path(line, chainage, centres)
    offset, along = offset.reshape(rows.shape), along.reshape(rows.shape)
    share = along / shape.length_m
    profile = (np.exp(-PROFILE_DECAY * share) - math.exp(-PROFILE_DECAY)) / (
        1.0 - math.exp(-PROFILE_DECAY)
    )
    wall = np.full(rows.shape, math.tan(math.radians(30.0)))
    if form == "open":
        opening = np.clip((share - OPEN_FROM) / 0.1, 0.0, 1.0)
        wall += opening * (math.tan(math.radians(1.0)) - wall)
    noise = gaussian_filter(np.random.default_rng(20261224).standard_normal(rows.shape), 2.0)
    bed = shape.drop_m * profile + wall * np.maximum(offset - FLOOR_HALF_WIDTH_M, 0.0)
    bed += ROUGHNESS_M * noise / noise.std()
    # a round patch near the top, at one thickness, as for the events with only an outline
    radius = math.sqrt(inputs.release.volume_m3.middle / RELEASE_THICKNESS_M / math.pi)
    middle = line[np.searchsorted(chainage, radius + 3.0 * shape.cell_m)]
    away = np.hypot(centres[:, 0] - middle[0], centres[:, 1] - middle[1]).reshape(rows.shape)
    patch = np.where(away <= radius, RELEASE_THICKNESS_M, 0.0)
    cell = shape.cell_m / refinement
    if refinement > 1:
        factor = int(refinement)
        bed, offset, along = (_refine_surface(z, factor) for z in (bed, offset, along))
        patch = refine(patch, factor)
    elif refinement < 1:
        bed, offset, along, patch = (_halve(z) for z in (bed, offset, along, patch))
    edge = np.zeros(bed.shape, dtype=bool)
    edge[[0, -1], :] = edge[:, [0, -1]] = True
    patch = np.where(edge, 0.0, patch)
    mantle = (
        EROSION_MAX_DEPTH_M
        * np.clip(1.0 - slope_degrees(bed, cell) / EROSION_SLOPE_CUTOFF_DEG, 0.0, 1.0)
        * np.exp(-0.5 * (offset / EROSION_OFFSET_SCALE_M) ** 2)
    )
    return Site(
        inputs=inputs,
        window=GridWindow(32633, 0.0, 0.0, cell, bed.shape[1], bed.shape[0]),
        bed=bed,
        domain=np.ones(bed.shape, dtype=bool),
        edge=edge,
        lake=np.zeros(bed.shape, dtype=bool),
        erodible=mantle,
        release_shape=patch,
        chainage_m=along,
        offset_m=offset,
    )


class Clock:
    """Solver observer: processor time, steps and wet cells, and nothing else about the flow."""

    def __init__(self, limit_s: float, dry_m: float, cap_s: float) -> None:
        self.limit_s, self.dry_m, self.cap_s = limit_s, dry_m, cap_s
        self.steps = 0
        self.aside = 0.0
        """Processor time of this observer's own counting, which no benchmark run has."""
        self.samples: list[tuple[int, float, float]] = []
        """Steps, processor seconds and simulated seconds. Never written anywhere."""
        self.wet_cells: list[int] = []
        self.began = time.process_time()

    def spent(self) -> float:
        return time.process_time() - self.began - self.aside

    def __call__(self, t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        self.steps += 1
        if self.steps % SAMPLE_STEPS:
            return
        spent = self.spent()
        began = time.process_time()
        self.samples.append((self.steps, spent, t))
        self.wet_cells.append(int(np.count_nonzero(h > self.dry_m)))
        self.aside += time.process_time() - began
        # one sample cannot say how fast a run goes
        if spent > self.cap_s and len(self.samples) > 1:
            raise CapReachedError


def project_at(samples: list[tuple[int, float, float]], k: int, limit_s: float) -> dict[str, float]:
    """What a run stopped at sample `k` would need to reach its time limit.

    The recent part is the last quarter of the samples up to `k`. A run that would have come to rest
    sooner costs less, so this is what it costs if it does not.
    """
    now, then = np.array(samples[k]), np.array(samples[max(k - max(k // 4, 1), 0)])
    steps, seconds, simulated = now - then
    left = (limit_s - now[2]) / simulated * steps
    return {"steps": now[0] + left, "processor_s": now[1] + left * seconds / steps}


def cost_curve(
    samples: list[tuple[int, float, float]], steps: float, seconds: float
) -> list[float]:
    """Share of the processor time used at each twentieth of the steps of a whole run."""
    done = [0.0, *(s[0] / steps for s in samples if s[0] < steps), 1.0]
    used = [0.0, *(s[1] / seconds for s in samples if s[0] < steps), 1.0]
    return [round(float(x), 4) for x in np.interp(np.arange(1, 21) / 20, done, used)]


def yardstick(site: Site, members: Members) -> float:
    """Processor time of one fixed small run: how fast this machine is at this moment."""
    solver, initial = prepare(site, members, 0)
    began = time.process_time()
    solver.run(initial)
    return time.process_time() - began


def small_site(root: Path) -> tuple[Site, Members]:
    inputs = inputs_of(root, "piz-cengalo-bondo-2017").model_copy(
        update={"time_limit_s": YARDSTICK_S}
    )
    site = valley(inputs, SHAPES_OF["piz-cengalo-bondo-2017"], "confined")
    one = np.zeros(1)
    return site, Members(one + math.log(0.05), one + math.log(1000.0), one, one, one)


def measure_one(site: Site, members: Members, index: int, cap_s: float) -> dict[str, Any]:
    """Time one member. What it returns says nothing about where the flow went."""
    solver, initial = prepare(site, members, index)
    limit = site.inputs.time_limit_s
    clock = Clock(limit, solver.s.dry_depth_m, cap_s)
    first_wet = FirstWet(initial)
    finished = True
    try:
        solver.run(initial, observers=[first_wet, clock])
    except CapReachedError:
        finished = False
    spent = clock.spent()
    row: dict[str, Any] = {
        "finished": finished,
        "steps": clock.steps,
        "processor_s": round(spent, 3),
        "wet_cells_mean": round(float(np.mean(clock.wet_cells))) if clock.wet_cells else None,
        "wet_cells_most": max(clock.wet_cells, default=None),
    }
    whole = {"steps": float(clock.steps), "processor_s": spent}
    if not finished:
        whole = project_at(clock.samples, len(clock.samples) - 1, limit)
    row["to_the_end_s"] = round(whole["processor_s"], 3)
    row["to_the_end_steps"] = round(whole["steps"])
    row["curve"] = cost_curve(clock.samples, whole["steps"], whole["processor_s"])
    return row


def measure(root: Path, work: Path, events: list[str], forms: list[str], minutes: float) -> bool:
    """Time every member that is not in `work` yet. False if `minutes` ran out before the end."""
    until = time.monotonic() + 60.0 * minutes
    protocol = load_protocol(root)
    box = Box.from_protocol(protocol)
    seed = protocol["design"]["seed"]
    code = solver_code_sha256()
    small, one = small_site(root)
    yardstick(small, one)  # loads the compiled code
    for event_id in events:
        inputs = inputs_of(root, event_id)
        drawn = target_box(box, inputs.release) if event_id == TARGET_EVENT else box
        members = design_members(drawn, max(max(counts) for counts in MEMBERS.values()), seed)
        for form in forms:
            for refinement, count in zip(REFINEMENTS, MEMBERS[form], strict=True):
                site: Site | None = None
                for index in range(count):
                    path = work / f"{event_id}_{form}_x{refinement:g}_{index:02d}.json"
                    if path.is_file():
                        old = json.loads(path.read_text(encoding="utf-8"))
                        if old["solver_code_sha256"] == code and "curve" in old:
                            continue
                    if time.monotonic() > until:
                        return False
                    if site is None:
                        site = valley(inputs, SHAPES_OF[event_id], form, refinement)
                    row = {
                        "event": event_id,
                        "ground": form,
                        "refinement": refinement,
                        "member": index,
                        "cells": int(site.bed.size),
                        "cell_m": site.cell_m,
                        "solver_code_sha256": code,
                        "yardstick_s": round(yardstick(small, one), 3),
                        **measure_one(site, members, index, CAP_S[refinement]),
                        "load_average": round(os.getloadavg()[0], 1),
                    }
                    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
                    sys.stdout.write(json.dumps(row) + "\n")
                    sys.stdout.flush()
    return True


def add_up(rows: list[dict[str, Any]], protocol: dict[str, Any]) -> dict[str, Any]:
    """Everything of the record that follows from its runs.

    A freeze goes by `projection`, in which the runs that were stopped are raised by the mean error
    of their extrapolation. The other projection leaves that out, for comparison.
    """

    def with_twins(events: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        twins = {t: {**events[sibling], "timed_as": sibling} for t, sibling in SAME_AS.items()}
        return {**events, **twins}

    events, extrapolation = summarise(rows)
    plain, _ = summarise(rows, correct=False)
    return {
        "extrapolation": extrapolation,
        "events": with_twins(events),
        "projection": project_design(protocol, with_twins(events)),
        "projection_without_the_mean_error": project_design(protocol, with_twins(plain)),
    }


def runs_to_report(root: Path, work: Path | None, code: str) -> list[dict[str, Any]]:
    """The runs of a work folder, or those of the record that is there already."""
    if work is not None:
        rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("*_x*_*.json"))]
        if not rows or any(r.pop("solver_code_sha256") != code for r in rows):
            raise SystemExit(f"{work} has no runs, or has runs of other solver code")
        return rows
    path = root / cost_path(SOLVER_VERSION)
    if not path.is_file():
        raise SystemExit(f"there is no {path} to add up again; name a folder with --work")
    record = json.loads(path.read_text(encoding="utf-8"))
    if record["solver_code_sha256"] != code:
        raise SystemExit(f"{path} was measured with other solver code")
    runs: list[dict[str, Any]] = record["runs"]
    return runs


def conditions(rows: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    """How busy the machine was, in words, and the small runs that say so.

    `runout_benchmark_cost_quiet.py` times the small run after each member as well, and keeps only
    the members with a quiet machine on both sides. `measure` keeps every member.
    """
    after = [r["yardstick_after_s"] for r in rows if "yardstick_after_s" in r]
    if after and len(after) != len(rows):
        raise SystemExit("some of these runs were timed by the rule for a quiet machine, some not")
    before = [r["yardstick_s"] for r in rows]
    if after:
        words = (
            "Each run counts only because a fixed small run was fast just before and just after "
            "it, by rule D21 of reports/runout_benchmark/AMENDMENTS.md; runs that did not meet "
            "the rule were timed again and are not in this record. The machine was quiet by that "
            "rule and not idle: other programs were running too."
        )
        what = "one fixed small run: the median of five before every member, and of five after it"
    else:
        words = (
            "The machine was busy with other jobs, which makes processor time longer, not shorter."
        )
        what = "one fixed small run, timed before every member"
    yard = before + after
    return words, {
        "what": what,
        "fastest": min(yard),
        "median": round(float(np.median(yard)), 3),
        "slowest": max(yard),
    }


def report(root: Path, work: Path | None) -> None:
    code = solver_code_sha256()
    rows = runs_to_report(root, work, code)
    wanted = len(SHAPES_OF) * sum(sum(counts) for counts in MEMBERS.values())
    if len(rows) != wanted:
        raise SystemExit(f"{len(rows)} runs of {wanted} are there; run `measure` again")
    machine, yardsticks = conditions(rows)
    document = {
        "provenance": "synthetic",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_benchmark_cost.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "solver_code_sha256": code,
        "note": (
            "Processor time on made-up valleys with the size of each event. No event terrain was "
            "opened. Of the flow only counts of wet cells on the invented ground were kept: no "
            f"map, depth, reach, arrival or duration. {machine} Building a site, "
            "saving a run and scoring are not included."
        ),
        "stopped_after_processor_s": {f"{k:g}": v for k, v in CAP_S.items()},
        "yardstick_s": yardsticks,
        "load_average": [
            min(r["load_average"] for r in rows),
            max(r["load_average"] for r in rows),
        ],
        **add_up(rows, load_protocol(root)),
        "runs": rows,
    }
    path = root / cost_path(SOLVER_VERSION)
    # one line for each run, or the curves would take 20 lines each
    runs = ",\n".join("  " + json.dumps(row) for row in rows)
    text = json.dumps({**document, "runs": []}, indent=1).removesuffix("[]\n}")
    path.write_text(f"{text}[\n{runs}\n ]\n}}\n", encoding="utf-8")
    sys.stdout.write(f"wrote {path}\n{json.dumps(document['projection'], indent=1)}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("measure", "report"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, help="folder for one file per run")
    parser.add_argument("--event", action="append", choices=sorted(SHAPES_OF))
    parser.add_argument("--ground", action="append", choices=SHAPES)
    parser.add_argument("--minutes", type=float, default=15.0, help="stop after this wall time")
    args = parser.parse_args()
    if args.what == "measure":
        if args.work is None:
            parser.error("measure needs --work")
        args.work.mkdir(parents=True, exist_ok=True)
        forms = args.ground or list(SHAPES)
        events = args.event or list(SHAPES_OF)
        if not measure(args.repo, args.work, events, forms, args.minutes):
            sys.stdout.write("time is up; run the same command again to go on\n")
            raise SystemExit(3)
    else:
        report(args.repo, args.work)


if __name__ == "__main__":
    main()
