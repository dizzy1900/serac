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
from scipy.signal import butter, sosfiltfilt

from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.acceptance import bearing_difference, upper_bound_95
from serac.models.lfh.config import config_for_version
from serac.models.lfh.mass import dem_trajectory_estimate, seismic_impulse_estimate
from serac.models.lfh.references import load_references
from serac.models.lfh.trajectory import momentum_axis_bearing
from serac.ports.greens import EarthModel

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
    truth = {"true_bearing_deg": round(momentum_axis_bearing(force, dt=1.0), 1)}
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
CONFIG = config_for_version("0.4.0")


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


def review_force(
    place: int, window: int, number: int, slope: float, later_s: float = 0.0
) -> tuple[np.ndarray, dict[str, Any]]:
    """SYNTHETIC. A case of `diagnose_lfh_v05.py random`, with the same seed."""
    kind, duration = list(product(v04.SHAPES, v04.DURATIONS_S[1:]))[number]
    rng = np.random.default_rng([20261231, place, window, number])
    azimuth, start = float(rng.uniform(0.0, 360.0)), float(rng.uniform(-20.0, 30.0))
    clock = CONFIG.model_copy(update={"source_lead_s": 40.0 + start + later_s})
    unit = v04.shaped_force(kind, duration, 1.0, azimuth, clock)
    head = {"kind": kind, "duration_s": duration, "starts_s": round(start, 1)}
    return v05.slide(unit, azimuth, (slope, slope)), head


def run_review(event: str) -> None:
    """SYNTHETIC. The cases of `diagnose_lfh_v05.py random`, with the forces kept this time."""
    for _, rows, index, _, case in _windows(event, "review"):
        for number, (kind, duration) in enumerate(product(v04.SHAPES, v04.DURATIONS_S[1:])):
            for slope in (0.5, 0.25):
                force, drawn = review_force(SETS.index(event), index, number, slope)
                head = {"event": event, "window": index, "family": "review", **drawn}
                key = f"{event}/{index}/{kind}/{duration:.0f}/{slope}"
                head["slope"] = [slope, slope]
                _add(rows, case, force, head, forces_for(event), key)


def run_explain(event: str) -> None:
    """SYNTHETIC. The reviewer's reversed cases at the plan's forces, one change at a time."""
    strong = max(forces_for(event))
    asked = [
        c
        for c in judged(_read("review"), "spectral 210", all_inverted=False)
        if c["event"] == event and c["error"] >= 135 and c["true_peak_n"] == strong
    ]
    place, order = SETS.index(event), list(product(v04.SHAPES, v04.DURATIONS_S[1:]))

    def error(case: v05.Case, force: np.ndarray, *, quiet: bool = False) -> dict[str, Any] | None:
        signal = {c.key: strong * case.ground(c, force) for c in case.noise}
        if quiet:  # the weights and the gate keep the noise blocks, the data have none
            signal = {c.key: signal[c.key] - c.data for c in case.noise}
        found = solve(case, signal, PRIORS)
        if found is None:
            return None
        row = found["spectral 210"]
        off = bearing_difference(row["momentum_deg"], momentum_axis_bearing(force, dt=1.0))
        return {"error_deg": round(off), "computed": row["computed"]}

    for bench, rows, index, noise, case in _windows(event, "explain"):
        for c in asked:
            number, slope = order.index((c["kind"], c["duration_s"])), c["slope"][0]
            force, _ = review_force(place, c["window"], number, slope)
            name = f"{c['key']}/noise of window {index}"
            if name not in rows.done:
                rows.add(
                    name, {"of": c["key"], "change": "noise window", "result": error(case, force)}
                )
            if index != c["window"]:
                continue
            for later in (-10.0, -5.0, 5.0, 10.0):
                moved, _ = review_force(place, index, number, slope, later)
                what = {"of": c["key"], "change": "start", "later_s": later}
                rows.add(f"{c['key']}/start {later:+.0f}", what | {"result": error(case, moved)})
            what = {"of": c["key"], "change": "no noise in the data"}
            rows.add(f"{c['key']}/quiet", what | {"result": error(case, force, quiet=True)})
            if event == v04.CHAMOLI:
                case.truth = bench.truth(noise, EarthModel.prem_a_20s)
                what = {"of": c["key"], "change": "truth in PREM"}
                rows.add(f"{c['key']}/prem", what | {"result": error(case, force)})
                case.truth = bench.truth(noise, v05._truth_model(event))


def run_events(_: str) -> None:
    """The development events at their published place. Not blind. Run after the choice."""
    rows = Rows(WORK / "events.all.jsonl")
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


def true_force(row: dict[str, Any]) -> np.ndarray:
    """SYNTHETIC. The force of a stored case, every second, drawn again from its seed. Peak 1."""
    place, window = SETS.index(row["event"]), row["window"]
    if row["family"] == "review":
        number = list(product(v04.SHAPES, v04.DURATIONS_S[1:])).index(
            (row["kind"], row["duration_s"])
        )
        return review_force(place, window, number, row["slope"][0])[0]
    number, last = FAMILIES.index(row["family"]), int(row["key"].split("/")[3])
    rng = np.random.default_rng([20261232, place, window, number, last])
    duration = 0.0 if row["family"] == "outlasts" else v04.DURATIONS_S[1:][last]
    return np.asarray(draw(row["family"], duration, rng, CONFIG)[0])


def on_the_truth(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """The lowest value of each candidate on the true, noise-free force, by family.

    On the force every second. Every 5 s is too coarse for a drop that takes a few seconds: the
    running sum of such samples is not the momentum, and it made `drop` negative on paths that only
    go down. That was a fault of the check, found when it contradicted the physics.
    """
    found = [(r["family"], candidates(true_force(r))) for r in rows]
    return {
        family: {
            name: round(min(c[name] for f, c in found if f == family), 3) for name in CANDIDATES
        }
        for family in FAMILIES
    }


def _every_second(coarse: Any) -> np.ndarray:
    values = np.asarray(coarse, dtype=float)
    knots = np.arange(values.shape[1]) * DT
    return np.vstack([np.interp(np.arange(CONFIG.n_source_samples), knots, v) for v in values])


def masses(cases: list[dict[str, Any]], method: str) -> list[dict[str, float]]:
    """Force and impulse mass over those of the true force. The estimator is 0.4.0's for both.

    `covers` says whether the estimator's own 5-95 % interval holds the value of the true force.
    """
    out = []
    for c in cases:
        found = _every_second(c["methods"][method]["forces"]) * c["peak_n"]
        got, true = (
            seismic_impulse_estimate(f, dt=1.0, config=CONFIG.mass, half_rise=True)
            for f in (found, true_force(c) * c["true_peak_n"])
        )
        out.append(
            {
                "force": c["ratio"],
                "mass": got.mass_kg_p50 / true.mass_kg_p50,
                "covers": float(got.mass_kg_p05 <= true.mass_kg_p50 <= got.mass_kg_p95),
                "width": got.mass_kg_p95 / got.mass_kg_p05,
                "line": min(c["error"], 180.0 - c["error"]),
            }
        )
    return out


def sizes(cases: list[dict[str, Any]], method: str) -> dict[str, Any]:
    """What a result without a direction would still say, over all cases and by group."""
    rows = masses(cases, method)
    names = {
        "all": lambda c: True,
        "reversed": lambda c: c["error"] >= 135,
        **{f: lambda c, f=f: c["family"] == f for f in sorted({c["family"] for c in cases})},
        **{f"{d} s": lambda c, d=d: c["duration_s"] == d for d in v04.DURATIONS_S[1:]},
        **{e: lambda c, e=e: c["event"] == e for e in SETS},
    }
    out = {}
    for name, pick in names.items():
        some = [r for r, c in zip(rows, cases, strict=True) if pick(c)]
        if not some:
            continue
        force, mass = (np.array([r[k] for r in some]) for k in ("force", "mass"))
        out[name] = {
            "cases": len(some),
            "force_2.5_50_97.5": [
                round(float(v), 2) for v in np.percentile(force, (2.5, 50, 97.5))
            ],
            "force_over_1.5": int(np.sum(force > 1.5)),
            "force_under_1/1.5": int(np.sum(force < 1 / 1.5)),
            "mass_2.5_50_97.5": [round(float(v), 2) for v in np.percentile(mass, (2.5, 50, 97.5))],
            "mass_outside_a_factor_2": int(np.sum((mass > 2) | (mass < 0.5))),
            "mass_outside_a_factor_3": int(np.sum((mass > 3) | (mass < 1 / 3))),
            "mass_interval_holds_the_truth": round(float(np.mean([r["covers"] for r in some])), 3),
            "median_interval_p95_over_p05": round(float(np.median([r["width"] for r in some])), 2),
            "line_over_20_deg": sum(r["line"] > 20 for r in some),
        }
    return out


def length_test(cases: list[dict[str, Any]]) -> dict[str, str]:
    """R7: how often it refuses a slide that ends inside the window, over the plan's R3 floor."""
    groups: dict[str, list[bool]] = defaultdict(list)
    for c in cases:
        if c["prediction"] >= 0.3:
            for name in ("all", c["family"], c["event"]):
                groups[name].append(c["longer"] > 1.25)
    return {k: f"{sum(v)} of {len(v)}" for k, v in sorted(groups.items())}


def verdict(payload: dict[str, Any]) -> dict[str, Any]:
    """The rule in the module docstring, applied. `adopted` is None when no candidate meets it."""
    truth = payload["candidates_on_the_true_force"]
    tables = [payload[f"drawn, {m}, computed"]["tests"] for m in ("spectral 210", "flat 300")]
    out: dict[str, Any] = {}
    for name in CANDIDATES:
        groups = [
            int(a) / int(b)
            for a, b in (v.split(" of ") for v in tables[0][name]["by_group"].values())
        ]
        out[name] = {
            "1 positive on every path that never climbs": all(truth[f][name] > 0 for f in DOWNHILL),
            "2 catches 95 % for both settings": all(
                t[name]["caught"] >= 0.95 * t["reversed"] for t in tables
            ),
            "3 refuses few right cases": tables[0][name]["right_refused_share"] <= 0.05
            and max(groups) <= 0.15,
        }
    meets = [name for name, checks in out.items() if all(checks.values())]
    return {**out, "meets_all": meets, "adopted": meets or None}


def event_sizes(row: dict[str, Any]) -> dict[str, Any]:
    """Force in the band of Luo et al. (2023), 20-70 s, and the two mass estimates of 0.4.0.

    Estimator A takes the published fall and runout, as 0.4.0 does where there is no terrain file.
    """
    event = row["key"].split("/")[0]
    target = next(t for t in load_references(Path(".")).targets if t.target_id == event)
    found = row["methods"]["spectral 210"]
    force = _every_second(found["forces"]) * found["peak_n"]
    taps = butter(4, (1 / 70, 1 / 20), "bandpass", fs=1.0, output="sos")
    narrow = sosfiltfilt(taps, np.pad(force, ((0, 0), (600, 600))))
    out = {"peak_20_70_s_n": float(f"{v05.peak(narrow):.3g}")}
    a = dem_trajectory_estimate(
        force,
        dt=1.0,
        config=CONFIG.mass,
        profile=None,
        published_drop_m=target.fall_height_m,
        published_runout_m=target.runout_m,
        published_source=target.geometry_source_ref,
    ).mass_kg_p50
    b = seismic_impulse_estimate(force, dt=1.0, config=CONFIG.mass, half_rise=True).mass_kg_p50
    both = math.sqrt(a * b)
    centre = v04.PUBLISHED_MASS_KG[event]
    return out | {
        "mass_kg": float(f"{both:.3g}"),
        "mass_over_published_centre": round(both / centre, 2),
        "estimator_a_over_b": round(a / b, 2),
    }


def explained() -> dict[str, Any]:
    """The 13 cases, one line each: the error in degrees after each change."""
    out: dict[str, dict[str, Any]] = defaultdict(lambda: {"in the ten noise windows": [None] * 10})
    for row in _read("explain"):
        error = row["result"] and row["result"]["error_deg"]
        label = row["key"][len(row["of"]) + 1 :]
        if row["change"] == "noise window":
            out[row["of"]]["in the ten noise windows"][int(label.split()[-1])] = error
        else:
            out[row["of"]][label] = error
    return dict(out)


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
    drawn, review, events = _read("drawn"), _read("review"), _read("events")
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
        # The plan's floor for R3 and its R7: what a config without a direction test lets through.
        planned = [
            c
            for c in judged(rows, "spectral 210", all_inverted=False)
            if c["prediction"] >= 0.3 and c["longer"] <= 1.25
        ]
        payload[f"{name}, spectral 210, as 0.6.0 would let through"] = {
            "bearings": bearings(planned),
            "tests": compare(planned),
            "sizes": sizes(planned, "spectral 210"),
            "refused_by_r7": length_test(judged(rows, "spectral 210", all_inverted=False)),
        }
    payload["verdict_on_the_candidates"] = verdict(payload)
    payload["reversed_cases"] = {
        name: listing(judged(rows, "spectral 210", all_inverted=False))
        for name, rows in (("review", review), ("drawn", inside))
    }
    payload["the_13_cases_of_the_review"] = explained()
    payload["events"] = {
        r["key"]: {
            m: {k: v for k, v in found.items() if k != "forces"}
            | {"tests": {k: round(v, 3) for k, v in candidates(np.array(found["forces"])).items()}}
            for m, found in r["methods"].items()
        }
        for r in events
        if r["methods"]
    }
    payload["event_sizes"] = {
        r["key"]: event_sizes(r)
        for r in events
        if r["methods"] and r["methods"]["spectral 210"]["computed"]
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
    "explain": run_explain,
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
