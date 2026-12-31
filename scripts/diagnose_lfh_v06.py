"""Which test tells a slide that is read backwards? Looked at BEFORE config 0.6.0 was planned.

    python scripts/diagnose_lfh_v06.py drawn taan-fiord-2015    # SYNTHETIC; about a minute each
    python scripts/diagnose_lfh_v06.py review taan-fiord-2015   # the reviewer's 13 reversed cases
    python scripts/diagnose_lfh_v06.py events                   # only after the test is chosen
    python scripts/diagnose_lfh_v06.py summary

The solver, the noise windows and the station sets are those of `diagnose_lfh_v05.py`. New are the
paths, which are meant to break a slope test, and the candidate tests.

**The physics.** The force on the ground is minus the mass times its acceleration, so its running
sum is minus the momentum, and the sum of that is the displacement. A slide starts at rest, ends at
rest and ends lower. On a path that never climbs, the vertical momentum is therefore downward at
every moment, whatever the slope does. The vertical FORCE is not tied to the horizontal one in that
way: a mass that drops and then runs level brakes its fall while it still speeds up along the
glacier. 0.5.0's R6 compares forces. It is right only for one constant slope.

A reversed solution carries a slow cycle along the whole line of force, which turns the vertical
momentum over together with the horizontal one. So it should end higher than it started.

**Candidates**, each positive when the slide passes. Written down before any was computed:

    force        0.5.0's R6: upward force against force opposite to the runout
    velocity     downward momentum against momentum along the runout: it falls while it goes out
    drop         net vertical displacement: it ends lower. Uses the vertical force alone
    fastest      vertical momentum when the horizontal one is largest: it is falling then
    early        vertical displacement up to that moment: the drop comes first
    early_force  0.5.0's R6, only up to that moment
    drop_and_out the lesser of `drop` and the net displacement along the runout
    either       the greater of `force` and `velocity`: refuse only if both point uphill
    both         the lesser of `force` and `velocity`: refuse if one points uphill

**How one is chosen**, also written before any was computed. The limit is 0 for all, so no size is
tuned. A candidate must (1) be positive on the TRUE force of every path here that never climbs;
(2) catch at least 95 % of the reversed cases, for the 210 s window and for 0.4.0's settings, which
reverse more; (3) refuse at most 5 % of the right cases over all, and at most 15 % in any family of
paths and on any station set. Among those that do, the one that misses the fewest reversals wins,
then the one that refuses the fewest right cases. It is clearly better than `force` if it also
refuses at most half as many right cases that drop first, and misses no larger share of reversals.
If none does all that, none is adopted.

SYNTHETIC forces in recorded noise that 0.4.0 has already used. Langtang, Blatten, the ten
validation events and the records held out for 0.6.0 are not opened.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from collections.abc import Callable
from itertools import product
from pathlib import Path
from typing import Any

import diagnose_lfh_v05 as v05
import numpy as np
from run_lfh_acceptance import Rows, read_rows
from run_lfh_acceptance_v04 import HeldOut

from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.acceptance import bearing_difference, upper_bound_95
from serac.models.lfh.trajectory import momentum_axis_bearing

WORK = Path("data/interim/lfh_v06")
OUT = Path("reports/m2/v0.6.0/diagnosis.json")
SETS = (*v04.NEAR, *v04.FAR)
DT = float(v05.STRIDE)
#: Weights and window. The plan's own, the long window of R7, and 0.4.0's settings.
METHODS = (("spectral", "210"), ("spectral", "300"), ("flat", "300"))
FAMILIES = ("straight", "drop", "gentler", "curved", "rise", "outlasts")
#: Families whose path never climbs. `rise` climbs at the end, but always ends lower.
DOWNHILL = ("straight", "drop", "gentler", "curved", "outlasts")
CANDIDATES = (
    "force",
    "velocity",
    "drop",
    "fastest",
    "early",
    "early_force",
    "drop_and_out",
    "either",
    "both",
)


# --- the candidate tests ------------------------------------------------------------------------


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    size = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / size if size > 0 else 0.0


def candidates(forces: np.ndarray) -> dict[str, float]:
    """Every candidate on one force history `(3, n)`, up, north, east. Positive passes."""
    bearing = math.radians(momentum_axis_bearing(forces, dt=DT))
    along = math.cos(bearing) * forces[1] + math.sin(bearing) * forces[2]
    out, down = -np.cumsum(along), np.cumsum(forces[0])  # momentum along the runout and downward
    level = np.linalg.norm(np.cumsum(forces[1:], axis=1), axis=0)
    last = int(np.argmax(level)) + 1

    def share(values: np.ndarray) -> float:
        size = float(np.abs(values).sum())
        return float(values.sum()) / size if size > 0 else 0.0

    force, velocity = _cosine(-forces[0], along), _cosine(down, out)
    return {
        "force": force,
        "velocity": velocity,
        "drop": share(down),
        "fastest": float(down[last - 1]) / max(float(np.abs(down).max()), 1e-30),
        "early": share(down[:last]),
        "early_force": _cosine(-forces[0][:last], along[:last]),
        "drop_and_out": min(share(down), share(out)),
        "either": max(force, velocity),
        "both": min(force, velocity),
    }


# --- synthetic slides ---------------------------------------------------------------------------


def moving_mass(
    push: np.ndarray,
    heading_deg: float,
    tangent: Callable[[np.ndarray], np.ndarray],
    turn_deg: Callable[[np.ndarray], np.ndarray],
) -> np.ndarray:
    """SYNTHETIC. The force of a mass on a path given by its slope and heading. Peak 1.

    `push` is the along-path force of a straight slide and sets the speed. `tangent` (positive goes
    down) and `turn_deg` are functions of the share of the way travelled.
    """
    speed = np.maximum(np.cumsum(push), 0.0)
    way = np.cumsum(speed) / speed.sum()
    heading = np.radians(heading_deg + turn_deg(way))
    momentum = np.vstack([-speed * tangent(way), speed * np.cos(heading), speed * np.sin(heading)])
    force = -np.diff(momentum, axis=1, prepend=0.0)
    return np.asarray(force / v05.peak(force))


def _step(way: np.ndarray, at: float, width: float) -> np.ndarray:
    return np.asarray(0.5 * (1.0 + np.tanh((way - at) / width)))


def draw(family: str, duration_s: float, rng: np.random.Generator, config: Any) -> tuple[Any, ...]:
    """One drawn slide: its force every second, and what was drawn."""
    kind = v04.SHAPES[int(rng.integers(3))]
    heading, start = float(rng.uniform(0.0, 360.0)), float(rng.uniform(-30.0, 30.0))
    first, last, at, width, turn = float(rng.uniform(0.1, 0.8)), 0.0, 0.0, 1.0, 0.0
    if family == "drop":
        first, last = float(rng.uniform(0.5, 1.0)), float(rng.uniform(0.0, 0.05))
        at, width = float(rng.uniform(0.05, 0.25)), 0.05
    elif family == "gentler":
        first, last = float(rng.uniform(0.5, 0.9)), float(rng.uniform(0.1, 0.3))
        at, width = float(rng.uniform(0.2, 0.6)), 0.1
    elif family == "curved":
        turn = float(rng.uniform(30.0, 100.0) * rng.choice([-1.0, 1.0]))
    elif family == "rise":
        first, last = float(rng.uniform(0.4, 0.8)), -float(rng.uniform(0.1, 0.3))
        at, width = float(rng.uniform(0.7, 0.9)), 0.05
    elif family == "outlasts":  # the force window ends 180 s after the given origin
        duration_s = float(rng.uniform(150.0, 240.0))
        start = float(rng.uniform(max(-30.0, 190.0 - duration_s), 40.0))

    def tangent(way: np.ndarray) -> np.ndarray:
        if family in ("straight", "curved", "outlasts"):
            return np.full_like(way, first)
        return first + (last - first) * _step(way, at, width)

    clock = config.model_copy(update={"source_lead_s": 40.0 + start})
    push = v04.shaped_force(kind, duration_s, 1.0, 0.0, clock)[1]
    force = moving_mass(push, heading, tangent, lambda way: turn * way)
    return force, {
        "family": family,
        "kind": kind,
        "duration_s": round(duration_s, 1),
        "starts_s": round(start, 1),
        "heading_deg": round(heading, 1),
        "slope": [
            round(first, 3),
            round(last if family in ("drop", "gentler", "rise") else first, 3),
        ],
        "slope_changes_at": round(at, 3),
        "turn_deg": round(turn, 1),
    }


def solve(case: v05.Case, signal: Any, priors: dict[str, v05.Prior]) -> dict[str, Any] | None:
    channels = case.gated(signal)
    if channels is None:
        return None
    share = case.config.independent_share
    assert share is not None
    systems = {w: case.parts(channels, w) for w in ("flat", "spectral")}
    out = {}
    for weighting, window in METHODS:
        solved, row, _ = v05.judge(
            channels, systems[weighting], priors[window], share, systems["flat"]
        )
        row["peak_n"] = float(f"{v05.peak(solved.forces):.4g}")
        row["momentum_deg"] = round(momentum_axis_bearing(solved.forces, dt=DT), 1)
        size = v05.peak(solved.forces)
        row["forces"] = [[round(float(v) / size, 4) for v in line] for line in solved.forces]
        out[f"{weighting} {window}"] = row
    return out


def _windows(event: str, suite: str) -> Any:
    bench = HeldOut(Path(".").resolve(), event)
    stream, inventory = bench.synthetic_noise()
    rows = Rows(WORK / f"{suite}.{event}.jsonl")
    for index, trial in enumerate(v04.synthetic_origins(event, bench.origin)):
        noise = v05.in_range(bench, bench.prepare(stream, inventory, trial))
        yield bench, rows, index, noise, v05.Case(bench, noise, truth=True)
        print(f"{suite} {event} window {index}", flush=True)


def _add(
    rows: Any, case: v05.Case, force: np.ndarray, head: dict[str, Any], peaks: Any, key: str
) -> None:
    clean = {c.key: case.ground(c, force) for c in case.noise}
    coarse = force[:, :: v05.STRIDE]
    truth = {
        "true_bearing_deg": round(momentum_axis_bearing(force, dt=1.0), 1),
        "true_candidates": {k: round(v, 3) for k, v in candidates(coarse).items()},
    }
    for force_n in peaks:
        name = f"{key}/{force_n:.0e}"
        if name in rows.done:
            continue
        found = solve(case, {k: force_n * v for k, v in clean.items()}, PRIORS)
        rows.add(
            name,
            {"provenance": "synthetic", **head, **truth, "true_peak_n": force_n, "methods": found},
        )


PRIORS = {window: v05.Prior(window) for window in ("210", "300")}


def forces_for(event: str) -> tuple[float, float]:
    return (5e11, 3e12) if event in v04.FAR else (1e11, 2e11)


def run_drawn(event: str) -> None:
    """SYNTHETIC. Paths, directions, slopes and starts drawn; two forces for each."""
    for bench, rows, index, _, case in _windows(event, "drawn"):
        for number, family in enumerate(FAMILIES):
            lengths = (0.0,) if family == "outlasts" else v04.DURATIONS_S[1:]
            for place, duration in enumerate(lengths):
                rng = np.random.default_rng([20261232, SETS.index(event), index, number, place])
                force, drawn = draw(family, duration, rng, bench.config)
                head = {"event": event, "window": index, **drawn}
                key = f"{event}/{index}/{family}/{place}"
                _add(rows, case, force, head, forces_for(event), key)


def run_review(event: str) -> None:
    """SYNTHETIC. The cases of `diagnose_lfh_v05.py random`, with the forces kept this time."""
    for bench, rows, index, _, case in _windows(event, "review"):
        for number, (kind, duration) in enumerate(product(v04.SHAPES, v04.DURATIONS_S[1:])):
            rng = np.random.default_rng([20261231, SETS.index(event), index, number])
            azimuth, start = float(rng.uniform(0.0, 360.0)), float(rng.uniform(-20.0, 30.0))
            clock = bench.config.model_copy(update={"source_lead_s": 40.0 + start})
            unit = v04.shaped_force(kind, duration, 1.0, azimuth, clock)
            for slope in (0.5, 0.25):
                head = {
                    "event": event, "window": index, "family": "review", "kind": kind,
                    "duration_s": duration, "starts_s": round(start, 1), "slope": [slope, slope],
                }  # fmt: skip
                key = f"{event}/{index}/{kind}/{duration:.0f}/{slope}"
                force = v05.slide(unit, azimuth, (slope, slope))
                _add(rows, case, force, head, forces_for(event), key)


def run_events(_: str) -> None:
    """The development events at their published place. Not blind. Run after the choice."""
    rows = Rows(WORK / "events.jsonl")
    for event in (*v04.NEAR, v04.CHAMOLI):
        bench = HeldOut(Path(".").resolve(), event)
        for station_set in ("multiband",) if event == v04.CHAMOLI else ("multiband", "lh"):
            records = v05.in_range(bench, v05.event_records(bench, station_set))
            case = v05.Case(bench, records, truth=False)
            rows.add(f"{event}/{station_set}", {"methods": solve(case, None, PRIORS)})
    print("events done")


# --- the summary ---------------------------------------------------------------------------------


def _read(suite: str) -> list[dict[str, Any]]:
    return read_rows(sorted(WORK.glob(f"{suite}.*.jsonl")))


def judged(rows: list[dict[str, Any]], method: str, *, all_inverted: bool) -> list[dict[str, Any]]:
    """One flat record per case that computes (or that reached an inversion)."""
    out = []
    for row in rows:
        found = (row["methods"] or {}).get(method)
        if found is None or not (all_inverted or found["computed"]):
            continue
        longer = row["methods"]["spectral 300"]["peak_n"] / found["peak_n"]
        out.append(
            row
            | {k: found[k] for k in ("fit", "prediction", "peak_n", "peak_to_noise", "lambda")}
            | {
                "error": bearing_difference(found["momentum_deg"], row["true_bearing_deg"]),
                "ratio": found["peak_n"] / row["true_peak_n"],
                "longer": longer,
                "tests": candidates(np.array(found["forces"])),
            }
        )
    return out


def bearings(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Reversals per case and per noise window: the cases of one window are not independent."""
    windows: dict[tuple[str, int], int] = defaultdict(int)
    for c in cases:
        windows[c["event"], c["window"]] += int(c["error"] >= 135)
    hit = sum(v > 0 for v in windows.values())
    return {
        "cases": len(cases),
        "median_error_deg": round(float(np.median([c["error"] for c in cases])), 1),
        "between_45_and_135": sum(45 < c["error"] < 135 for c in cases),
        "reversed": sum(c["error"] >= 135 for c in cases),
        "windows": len(windows),
        "windows_with_a_reversal": hit,
        "upper_95_of_the_share_of_windows": round(upper_bound_95(hit, len(windows)), 3),
    }


def compare(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Per candidate: reversed cases refused, right cases refused, and where the worst are."""
    back = [c for c in cases if c["error"] >= 135]
    right = [c for c in cases if c["error"] <= 45]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in right:
        groups[c["family"]].append(c)
        groups[c["event"]].append(c)
    out: dict[str, Any] = {"reversed": len(back), "right": len(right)}
    for name in CANDIDATES:

        def refused(some: list[dict[str, Any]], name: str = name) -> int:
            return sum(c["tests"][name] <= 0 for c in some)

        out[name] = {
            "caught": refused(back),
            "right_refused": refused(right),
            "right_refused_share": round(refused(right) / max(len(right), 1), 4),
            "by_group": {k: f"{refused(v)} of {len(v)}" for k, v in sorted(groups.items())},
        }
    return out


def on_the_truth(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """The lowest value of each candidate on the true, noise-free force, by family."""
    return {
        family: {
            name: min(r["true_candidates"][name] for r in rows if r["family"] == family)
            for name in CANDIDATES
        }
        for family in FAMILIES
    }


def listing(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keep = ("event", "window", "family", "kind", "duration_s", "starts_s", "slope", "true_peak_n")
    return [
        {k: c[k] for k in keep}
        | {
            "error_deg": round(c["error"]),
            "peak_over_truth": round(c["ratio"], 2),
            "peak_300_s_over_peak": round(c["longer"], 2),
            "fit": c["fit"],
            "leave_one_out": c["prediction"],
            "peak_to_noise": c["peak_to_noise"],
            "tests": {k: round(v, 2) for k, v in c["tests"].items()},
        }
        for c in cases
        if c["error"] >= 135
    ]


def run_summary(_: str) -> None:
    drawn, review, events = _read("drawn"), _read("review"), read_rows([WORK / "events.jsonl"])
    inside = [r for r in drawn if r["family"] != "outlasts"]
    beyond = [r for r in drawn if r["family"] == "outlasts"]
    payload: dict[str, Any] = {
        "what": "Exploratory. Looked at before PREREGISTRATION_v06.md was written; not blind.",
        "script": "scripts/diagnose_lfh_v06.py",
        "provenance": "synthetic forces in recorded noise, except `events`",
        "candidates_on_the_true_force": on_the_truth(drawn),
    }
    for name, rows in (("drawn", inside), ("outlasting", beyond), ("review", review)):
        for method in ("spectral 210", "flat 300"):
            for label, every in (("computed", False), ("inverted", True)):
                cases = judged(rows, method, all_inverted=every)
                payload[f"{name}, {method}, {label}"] = {
                    "bearings": bearings(cases),
                    "by_family": {
                        f: bearings([c for c in cases if c["family"] == f])
                        for f in sorted({c["family"] for c in cases})
                    },
                    "tests": compare(cases),
                }
    payload["reversed_cases"] = {
        name: listing(judged(rows, "spectral 210", all_inverted=False))
        for name, rows in (("review", review), ("drawn", inside))
    }
    payload["events"] = {
        r["key"]: {
            m: {k: v for k, v in found.items() if k != "forces"}
            | {"tests": {k: round(v, 3) for k, v in candidates(np.array(found["forces"])).items()}}
            for m, found in r["methods"].items()
        }
        for r in events
        if r["methods"]
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1)
    text = re.sub(r"\{[^{}]*\}", lambda m: " ".join(m.group(0).split()), text)
    text = re.sub(r"\[[^\[\]{}]*\]", lambda m: " ".join(m.group(0).split()), text)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"{OUT}: {OUT.stat().st_size / 1e3:.0f} kB")


PARTS = {
    "drawn": run_drawn,
    "review": run_review,
    "events": run_events,
    "summary": run_summary,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("event", nargs="?", default="")
    args = parser.parse_args()
    PARTS[args.part](args.event)


if __name__ == "__main__":
    main()
