"""One scoreboard for a scheme of the runout solver: v0.7.0, or v0.7.0 with a set of switches.

    nice -n 19 python scripts/runout_scoreboard.py run --scheme v0.7.0 --part screen --work DIR
    nice -n 19 python scripts/runout_scoreboard.py run --scheme start --part valleys --work DIR
    nice -n 19 python scripts/runout_scoreboard.py tests --scheme start --which lost --work DIR
    python scripts/runout_scoreboard.py table --scheme start --part screen --work DIR

Plan, committed before this file existed: `reports/runout/CANDIDATE_PLAN.md`. A scheme is a name of
`SCHEMES` or switches of `serac.models.runout.solver_mend` joined by `+`. The parts are `valleys`
(valleys with sides against the second program, and a closed answer), `rises` (sills, pools and
passes against the independent scheme), `flood` (Malpasset 1959 with the friction other modellers
use), `harm` (rest, stopping, noise, drops, slabs, strips), `cost`, and `screen`, a cut of all of
them that takes about a minute for v0.7.0 and 7 to 13 minutes under switches. `--group` is
`building` (the default) or `held`, the beds that the
plan holds back. `tests` runs the solver's own tests under the scheme. Runs are kept in the work
folder, one line each, so a part can be stopped and taken up again.

Every bed is made up, but for the flood, whose ground `scripts/measured_flows_fetch.py malpasset`
fetches. Nothing here runs on the Langtang corridor or on an event of the benchmark. v0.7.0 is run
by its compiled step as it ships; a scheme with switches by the reference step, as every switch is.
**It is NOT r.avaflow.** An AI agent wrote this; no person has reviewed it.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from multiprocessing import Pool
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts", REPO / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import measured_flows_run as mf  # noqa: E402
import runout_arrival_effects as ae  # noqa: E402
import runout_first_steps as first_steps  # noqa: E402
import runout_l2_evidence as ev  # noqa: E402
import runout_sill_core as core  # noqa: E402
import runout_sill_mend as sm  # noqa: E402
import runout_solver_mend as older  # noqa: E402
import runout_valley_reference as vrs  # noqa: E402
import test_runout_solver_acceptance as acceptance  # noqa: E402
import test_runout_solver_channels as channels  # noqa: E402

from serac.models.runout import valley_reference_cases as cases  # noqa: E402
from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402
from serac.models.runout.solver_mend import switched  # noqa: E402

Result = dict[str, Any]
Job = tuple[str, str, str]
REPORTS = REPO / "reports" / "runout"
SEED = 2027010207
"""Section 5 of the plan. `drawn` uses it in the plan's order."""

V070 = "v0.7.0"
SCHEMES: dict[str, tuple[str, ...]] = {
    V070: (),
    "start": ("velocity slopes", "slopes at rest", "wide slopes"),
    "candidate": ("velocity slopes", "carried momentum"),
}
"""`start` is the setting that `reports/runout/SILL_MEND.md` refused. `candidate` is the one that
was frozen after the screens: both velocities with a limited slope, and the momentum along a face
carried by the water that crosses it (`reports/runout/CANDIDATE.md`)."""


def switches_of(scheme: str) -> list[str]:
    return list(SCHEMES[scheme]) if scheme in SCHEMES else [s.strip() for s in scheme.split("+")]


# -- what the seed draws ---------------------------------------------------------------------------

SILL_BEDS = ("P1", "P2", "P3", "S1", "S2", "S3", "S4", "W1", "W2", "W3")
FLIGHT_MU, FLIGHT_STATION_M = 0.004, 2850.0


def drawn() -> Result:
    """Everything the plan draws, in its order: valleys, rises, flights, slabs, the noise."""
    rng = np.random.default_rng(SEED)
    building = sorted(str(k) for k in rng.choice(sorted("ABCDEFGH"), 4, replace=False))
    valleys = {}
    for n in (1, 2, 3):
        side, fall = float(rng.uniform(0.3, 1.0)), float(rng.uniform(0.04, 0.07))
        valleys[f"HV{n}"] = {
            "side": round(side, 2), "fall": round(fall, 3),
            "release_m": round(float(rng.uniform(20.0, 36.0)), 0),
            "bend_m": 60.0 if rng.random() < 0.5 else 0.0,
        }  # fmt: skip
    rises: Result = {}
    for n in range(1, 5):
        fall = float(rng.uniform(0.005, 0.03))
        rises[f"NS{n}"] = {
            "kind": "sill", "fall": round(fall, 4), "mu": round(fall * rng.uniform(1.5, 3.0), 4),
            "xi": round(float(rng.uniform(800.0, 1500.0)), 0),
            "rise": round(float(rng.uniform(5.0, 15.0)), 1),
            "climb": round(float(rng.uniform(60.0, 300.0)), 0),
            "crest": round(float(rng.uniform(30.0, 240.0)), 0),
            "back": round(float(rng.uniform(1000.0, 2000.0)), 0),
        }  # fmt: skip
    for n in range(1, 4):
        rises[f"NP{n}"] = {
            "kind": "pass", "slope": round(float(rng.uniform(0.08, 0.25)), 3),
            "depth": round(float(rng.uniform(4.0, 8.0)), 1),
            "speed": round(float(rng.uniform(25.0, 45.0)), 0),
        }  # fmt: skip
    for n in range(1, 4):
        fall = float(rng.uniform(0.03, 0.05))
        height, wavelength = float(rng.uniform(2.0, 5.0)), float(rng.uniform(200.0, 600.0))
        height = max(height, 1.05 * fall * wavelength / (2.0 * math.pi))  # so that it has hollows
        rises[f"NW{n}"] = {
            "kind": "pools", "fall": round(fall, 4), "mu": round(fall * rng.uniform(0.6, 0.9), 4),
            "xi": round(float(rng.uniform(600.0, 1000.0)), 0), "height": round(height, 2),
            "wavelength": round(wavelength, 0),
        }  # fmt: skip
    flights = {}
    for _ in range(3):
        drop, spacing = round(float(rng.uniform(5.0, 80.0)), 0), round(float(rng.uniform(300, 900)))
        flights[f"drawn: {drop:g} m every {spacing:g} m"] = (drop, float(spacing), 60.0)
    slabs = [
        (round(float(rng.uniform(4.0, 20.0)), 0), round(float(rng.uniform(0.15, 0.3)), 2), 0.3,
         round(float(rng.uniform(-30.0, 30.0)), 0), 1)
        for _ in range(4)
    ]  # fmt: skip
    return {
        "building_valleys": building,
        "held_back_valleys": sorted(set("ABCDEFGH") - set(building)) + list(valleys),
        "drawn_valleys": valleys, "rises": rises, "flights": flights, "slabs": slabs,
        "noise_seed": int(rng.integers(2, 10_000)),
    }  # fmt: skip


DRAWN = drawn()
_bed_of = sm.bed_of


def register() -> None:
    """Make the drawn beds known to the programs that run them. They are added to the lists of
    other modules, so a test that imports this file must call `unregister` when it is done."""
    for key, of in DRAWN["drawn_valleys"].items():
        cases.VALLEYS[key] = cases.Valley(
            key,
            f"V, sides {of['side']}, fall {100 * of['fall']:.1f} %"
            + (", bends of 60 m" if of["bend_m"] else ""),
            of["fall"],
            of["release_m"],
            (lambda side: lambda d: side * d)(of["side"]),
            of["release_m"] / of["side"],
            of["bend_m"],
        )
    for name, (drop, spacing, ramp) in DRAWN["flights"].items():
        acceptance.OTHER_FLIGHTS[name] = (drop, spacing, ramp, FLIGHT_STATION_M, FLIGHT_MU)
        ae.OTHER_FLIGHTS[name] = acceptance.OTHER_FLIGHTS[name]
    sm.bed_of = lambda name: (  # type: ignore[assignment]
        sm.held_bed(DRAWN["rises"][name]) if name in DRAWN["rises"] else _bed_of(name)
    )


def unregister() -> None:
    for key in DRAWN["drawn_valleys"]:
        cases.VALLEYS.pop(key, None)
    for name in DRAWN["flights"]:
        acceptance.OTHER_FLIGHTS.pop(name, None)
        ae.OTHER_FLIGHTS.pop(name, None)
    sm.bed_of = _bed_of


register()

BUILDING = {
    "valleys": tuple(DRAWN["building_valleys"]),
    "rises": SILL_BEDS,
    "flights": tuple(older.FLIGHT_NAMES),
    "slabs": tuple(ev.SLAB_TRAPS),
}
HELD = {
    "valleys": tuple(DRAWN["held_back_valleys"]),
    "rises": tuple(DRAWN["rises"]),
    "earlier": tuple(sm.HELD_NAMES),
    "flights": tuple(DRAWN["flights"]),
    "slabs": tuple(tuple(each) for each in DRAWN["slabs"]),
}

# -- runs that the earlier programs do not have ----------------------------------------------------


def _under(switches: list[str]) -> Any:
    return switched(*switches) if switches else nullcontext()


def run_sides(
    key: str, angle: float, dx: float, moved: float, t_end: float, switches: list[str]
) -> Result:
    """A valley with sides at `angle` to the grid, the grid moved across by `moved` of a cell."""
    with _under(switches), mock.patch.object(vrs, "HALF_M", vrs.HALF_M + moved * dx):
        found = vrs.solver_job(key, angle, dx, t_end)
    return {
        "arrival_s": found["arrival_s"][str(vrs.MARKS[0])],
        "steps": found.get("steps"), "mass_error": found.get("mass_error", 0.0),
        "repaired_m3": found.get("repaired_m3", 0.0),
    }  # fmt: skip


def run_canal(side: float, dx: float, switches: list[str]) -> Result:
    with _under(switches):
        found = vrs.solver_canal(side, dx)
    return {
        "discharge_over_exact": found["discharge_over_exact"],
        "deepest_over_exact": found["speed_of_the_deepest_cell_over_exact"],
    }


def run_vref(key: str, across_m: float) -> Result:
    """The second program, form `ground`, on a mesh `across_m` wide: the reference of a valley."""
    found = vrs.reference_job(key, "ground", across_m, 1.05)
    return {"arrival_s": found["arrival_s"][str(vrs.MARKS[0])], "cells": found["cells"]}


def run_flood(dx: float, strickler: float, degrees: float, switches: list[str]) -> Result:
    """Malpasset 1959: the seconds from transformer A to B and to C, and the highest water."""
    with _under(switches):
        run = mf.malpasset_run(dx, strickler, 10.0, degrees)
    points = run["points"]

    def after_a(name: str, mark: str) -> float | None:
        a, there = points["A"][mark], points[name][mark]
        return None if a is None or there is None else round(there - a, 1)

    return {
        "A_to_B_s": after_a("B", "arrival_s"), "A_to_C_s": after_a("C", "arrival_s"),
        "A_to_B_at_half_a_metre_s": after_a("B", "arrival_above_0.5m_s"),
        "A_to_C_at_half_a_metre_s": after_a("C", "arrival_above_0.5m_s"),
        "highest_m": {k: points[k]["highest_depth_m"] for k in mf.MEASURED_DEPTH_M},
        "mass_error": run.get("mass_error_relative", 0.0), "steps": run.get("steps"),
    }  # fmt: skip


def run_noise(froude: float, dx: float, seed: int, switches: list[str]) -> Result:
    """`test_noise_on_a_uniform_flow_decays` with its window: the share of the noise in the depth
    that is left at the end, and the greatest share at any step."""
    nx = 400
    celerity = math.sqrt(GRAVITY * channels.DEPTH)
    speed = froude * celerity
    h0 = channels.DEPTH + 0.1 * np.random.default_rng(seed).uniform(-1.0, 1.0, (8, nx))
    window = (slice(None), slice(180, 260))
    start = float(h0[window].std())
    shares: list[float] = []

    def probe(t: float, dt: float, h: Any, u: Any, v: Any) -> None:
        shares.append(float(h[window].std()) / start)

    with _under(switches):
        result, u, v, _ = channels.march(
            np.zeros(h0.shape), h0, t_end=120 * dx / (speed + celerity), dx=dx, hu=h0 * speed,
            cfl=0.5, probe=probe, **channels.FRICTIONLESS,
        )  # fmt: skip
    return {
        "left": float(result.final_depth[window].std()) / start, "greatest": max(shares),
        "u_std": float(u[window].std()), "v_std": float(v[window].std()),
        "mass_error": float(result.flags.mass_error_relative),
    }  # fmt: skip


def run_noise_reference(froude: float, dx: float, seed: int) -> Result:
    """The first row of `run_noise`'s field by the independent scheme, which has slopes and two
    stages a step: what a scheme of second order leaves of the same noise."""
    celerity = math.sqrt(GRAVITY * channels.DEPTH)
    speed = froude * celerity
    h0 = channels.DEPTH + 0.1 * np.random.default_rng(seed).uniform(-1.0, 1.0, (8, 400))[0]
    window = slice(180, 260)
    start, shares = float(h0[window].std()), []

    def see(t: float, h: Any, q: Any) -> bool:
        shares.append(float(h[window].std()) / start)
        return False

    core.run_reference(np.zeros_like(h0), h0, h0 * speed, dx, 1e-9, 1e12, see, cfl=0.5,
                       t_end=120 * dx / (speed + celerity))  # fmt: skip
    return {"left": shares[-1], "greatest": max(shares)}


LONG = 5
"""How many lengths of the noise test the long noise case runs for."""
LONG_WINDOW = slice(800, 880)


def _long_field(froude: float, seed: int, rows: int) -> tuple[Any, float, float]:
    """A field four times as long as the test's, so that neither end reaches the window in five
    of the test's lengths. `rows` 1 is one row of noise repeated in eight rows."""
    celerity = math.sqrt(GRAVITY * channels.DEPTH)
    noise = np.random.default_rng(seed).uniform(-1.0, 1.0, (rows, 1600))
    return channels.DEPTH + 0.1 * np.repeat(noise, 8 // rows, axis=0), froude * celerity, celerity


def _at_lengths(seen: list[tuple[float, float]], length_s: float) -> list[float]:
    return [
        [share for t, share in seen if t <= k * length_s * (1.0 + 1e-9)][-1]
        for k in range(1, LONG + 1)
    ]


def run_long_noise(
    froude: float, dx: float, seed: int, rows: int, cfl: float, switches: list[str]
) -> Result:
    """The noise case over five of the test's lengths: the share of the noise in the depth that
    is left after each length, and the greatest at any step. Found wanting by the second agent:
    at one length a scheme can still look as if its noise dies."""
    h0, speed, celerity = _long_field(froude, seed, rows)
    window = (slice(None), LONG_WINDOW)
    start, seen = float(h0[window].std()), []
    length_s = 120 * dx / (speed + celerity)

    def probe(t: float, dt: float, h: Any, u: Any, v: Any) -> None:
        seen.append((t, float(h[window].std()) / start))

    with _under(switches):
        result, _, _, _ = channels.march(
            np.zeros(h0.shape), h0, t_end=LONG * length_s, dx=dx, hu=h0 * speed, cfl=cfl,
            probe=probe, **channels.FRICTIONLESS,
        )  # fmt: skip
    return {
        "left": _at_lengths(seen, length_s), "greatest": max(share for _, share in seen),
        "mass_error": float(result.flags.mass_error_relative),
    }  # fmt: skip


def run_long_noise_reference(froude: float, dx: float, seed: int) -> Result:
    """One row of `run_long_noise`'s field by the independent scheme."""
    field, speed, celerity = _long_field(froude, seed, 1)
    h0 = field[0]
    start, seen = float(h0[LONG_WINDOW].std()), []
    length_s = 120 * dx / (speed + celerity)

    def see(t: float, h: Any, q: Any) -> bool:
        seen.append((t, float(h[LONG_WINDOW].std()) / start))
        return False

    core.run_reference(np.zeros_like(h0), h0, h0 * speed, dx, 1e-9, 1e12, see, cfl=0.5,
                       t_end=LONG * length_s)  # fmt: skip
    return {"left": _at_lengths(seen, length_s), "greatest": max(share for _, share in seen)}


def run_deposit(dx: float, switches: list[str]) -> Result:
    """`test_the_deposit_of_a_stopped_flow_does_not_creep`: what the deposit below the break of
    slope does in the second half hour."""
    with _under(switches):
        x, earlier, final, u = channels.run_onto_a_gentler_slope(dx)
    deposit = x > 3000.0
    return {
        "speed_m_s": float(np.abs(u[:, deposit]).max()),
        "change_m": float(np.abs(earlier[deposit] - final[deposit]).max()),
        "reach_m": float(x[final > 0.5].max()),
    }


LONG_NOISE = (
    (0.6, 1, 0.5), (0.6, 8, 0.5), (2.0, 1, 0.5), (2.0, 8, 0.5), (4.0, 1, 0.5), (4.0, 8, 0.5),
    (4.0, 1, 0.45), (4.0, 1, 0.25),
)  # fmt: skip
"""Froude number, rows of different noise and the step's CFL number of each long noise case. 0.5
is the test's, 0.45 the solver's default."""

JOBS: dict[str, Callable[..., Result]] = dict(sm.JOBS) | {
    "sides": run_sides, "canal": run_canal, "vref": run_vref, "flood": run_flood,
    "noise": run_noise, "deposit": run_deposit, "noise_reference": run_noise_reference,
    "long_noise": run_long_noise, "long_noise_reference": run_long_noise_reference,
}  # fmt: skip
job, key_of = sm.job, sm.key_of

# -- what is known already -------------------------------------------------------------------------

_KEPT: dict[str, Any] = {}


def _earlier_references() -> dict[str, Result]:
    """Runs of the independent scheme that `sill_mend_v0.7.0.json` holds: they are not run again."""
    if "sill" not in _KEPT:
        record = json.loads((REPORTS / "sill_mend_v0.7.0.json").read_text(encoding="utf-8"))
        _KEPT["sill"] = {
            key_of((r["part"], r["kind"], json.dumps(r["options"], sort_keys=True))): r["result"]
            for r in record["runs"]
            if r["options"].get("scheme") == "reference"
        }
    found: dict[str, Result] = _KEPT["sill"]
    return found


def stored(work: Path, this: Job) -> Result | None:
    found = sm.stored(work, this)
    if found is None and json.loads(this[2]).get("scheme") == "reference":
        found = _earlier_references().get(key_of(this))
    return found


VALLEY_MESHES = ((0.45, (4.0, 2.0)), (0.8, (3.0, 1.5)), (9.9, (2.0, 1.0)))
"""For a drawn valley, by its sides: the two meshes of the second program, as the coarse and the
middle one of `VALLEY_REFERENCE.md`."""


def meshes_of(key: str) -> tuple[float, float]:
    side = DRAWN["drawn_valleys"][key]["side"]
    return next(meshes for below, meshes in VALLEY_MESHES if side < below)


def valley_reference(work: Path, key: str) -> list[float | None] | None:
    """Arrivals of the second program at the four stations: its finest stored mesh for A to H,
    the finer of two meshes of the work folder for a drawn valley."""
    if key in DRAWN["drawn_valleys"]:
        found = stored(work, job("valleys", "vref", key=key, across_m=meshes_of(key)[1]))
        return None if found is None else found["arrival_s"]
    if "valley" not in _KEPT:
        record = json.loads((REPORTS / "valley_reference_v0.7.0.json").read_text(encoding="utf-8"))
        _KEPT["valley"] = {}
        for run in record["reference_runs"]:
            plain = not run["plain_hll"] and not run["velocities_constant_in_a_cell"]
            if run["form"] == "ground" and plain:
                best = _KEPT["valley"].get(run["valley"])
                if best is None or run["across_m"] < best[0]:
                    _KEPT["valley"][run["valley"]] = (run["across_m"], run["arrival_s"]["0.02"])
    known: list[float | None] = _KEPT["valley"][key][1]
    return known


def reference_limit(work: Path, bed: str, surge: str = "any") -> float | None:
    found = stored(
        work, job("ref", "limit", bed=bed, scheme="reference", dx=sm.REFERENCE_M, surge=surge)
    )
    return None if found is None else found.get("limit")


def usable(work: Path, bed: str) -> bool:
    """A bed whose reference has a limit above nothing: P4 of the earlier study had none."""
    limit = reference_limit(work, bed)
    return limit is not None and limit > 0.0


AMOUNTS = (1.05, 1.10, 1.25)
PASS_STEPS = (-0.10, -0.05, 0.05)


def amounts(work: Path, bed: str) -> list[tuple[str, float]]:
    limit = reference_limit(work, bed)
    if limit is None:
        return []
    if sm.bed_of(bed).kind == "pass":
        return [(f"{step:+.2f} of the head", round(limit + step, 4)) for step in PASS_STEPS]
    return [(f"{factor:.2f} times", round(limit * factor, 4)) for factor in AMOUNTS]


def around(work: Path, bed: str, surge: str) -> list[float] | None:
    limit = reference_limit(work, bed, surge)
    if limit is None:
        return None
    if sm.bed_of(bed).kind == "pass":
        return [round(limit - 0.15, 4), round(limit + 0.15, 4)]
    return [round(0.85 * limit, 4), round(1.15 * limit, 4)]


# -- the parts -------------------------------------------------------------------------------------

ANGLES = ((0.0, 0.0), (0.0, 0.5), (14.0, 0.0), (31.0, 0.0), (45.0, 0.0))
"""Degrees to the grid, and how far the grid is moved across the valley, in cells."""
SCREEN_ANGLES = ((0.0, 0.0), (31.0, 0.0), (45.0, 0.0))
VALLEY_CELLS_M = (30.0, 15.0)
CANALS = tuple((side, dx) for side in (0.3, 0.6, 1.0) for dx in (15.0, 7.5))
PLACES = (0.0, 0.5)
RESTS = ("lake", "sheet at 0.5", "sheet at 0.99", "slab at 0.5")
FROUDES = (0.0, 0.6, 1.2, 2.0, 4.0)
HELD_FROUDES = (0.8, 1.6, 3.0)
TEST_NOISE_SEED = 1
SCREEN_RISES = ("S1", "S3", "W1", "W3", "P2")


def valley_jobs(
    work: Path, s: list[str], keys: tuple[str, ...], cells: tuple[float, ...], angles: Any
) -> Iterator[Job]:
    for key in keys:
        if key in DRAWN["drawn_valleys"]:
            for across in meshes_of(key):
                yield job("valleys", "vref", key=key, across_m=across)
        reference = valley_reference(work, key)
        if reference is None or reference[-1] is None:
            continue
        t_end = round(min(vrs.WINDOW * reference[-1], vrs.HARD_END_S), 1)
        for dx in cells:
            for angle, moved in angles:
                yield job("valleys", "sides", key=key, angle=angle, dx=dx, moved=moved,
                          t_end=t_end, switches=s)  # fmt: skip


def rise_jobs(
    work: Path, s: list[str], beds: tuple[str, ...], places: tuple[float, ...],
    limits: bool = True, at: bool = True, fine: tuple[float, ...] = (),
) -> Iterator[Job]:  # fmt: skip
    for bed in beds:
        for surge in sm.surges(bed):
            for dx in fine:
                yield job("ref", "limit", bed=bed, scheme="reference", dx=dx, surge=surge)
            between = around(work, bed, surge)
            if between is None or not limits or not usable(work, bed):
                continue
            for dx in sm.CELLS_M:
                for place in places:
                    if place and dx == 30.0 and bed.startswith("H"):
                        continue  # the earlier study's held-back beds: one place at 30 m
                    yield job("rises", "limit", bed=bed, scheme="solver", dx=dx, place=place,
                              switches=s, surge=surge, to=0.01, between=between)  # fmt: skip
        if not at or not usable(work, bed):
            continue
        for _, amount in amounts(work, bed):
            yield job("at", "at", bed=bed, amount=amount, scheme="reference", dx=sm.REFERENCE_M)
            for dx in sm.CELLS_M:
                for place in places:
                    yield job("rises", "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                              place=place, switches=s)  # fmt: skip


def flight_jobs(s: list[str], names: tuple[str, ...], cells: Any, places: Any) -> Iterator[Job]:
    for name in names:
        yield job("harm", "flight", name=name, dx=sm.REFERENCE_M, scheme="reference", switches=[],
                  place=0.0)  # fmt: skip
        for dx in cells:
            for place in places:
                yield job("harm", "flight", name=name, dx=dx, scheme="solver", switches=s,
                          place=place)  # fmt: skip


def trap_jobs(s: list[str], traps: Any) -> Iterator[Job]:
    for height, slope, mu, offset, count in traps:
        yield job("harm", "trap", height=height, slope=slope, mu=mu, offset=offset, slabs=count,
                  switches=s)  # fmt: skip


def jobs_of(work: Path, part: str, group: str, s: list[str]) -> Iterator[Job]:
    held = group == "held"
    if part == "screen":
        yield from valley_jobs(work, s, BUILDING["valleys"][:2], (30.0,), SCREEN_ANGLES)
        yield from rise_jobs(work, s, SCREEN_RISES, (0.0,), limits=False)
        yield job("flood", "flood", dx=60.0, strickler=30.0, degrees=0.0, switches=s)
        for what in RESTS[:2]:
            yield job("harm", "rest", what=what, dx=60.0, switches=s)
        yield job("harm", "deposit", dx=60.0, switches=s)
        for froude in (0.6, 4.0):
            yield job("harm", "noise", froude=froude, dx=60.0, seed=TEST_NOISE_SEED, switches=s)
        yield from flight_jobs(s, BUILDING["flights"][:1], (60.0,), (0.0,))
        yield from trap_jobs(s, BUILDING["slabs"][:2])
        yield job("cost", "time", cells=60, switches=s or ["plain"])
    if part == "valleys":
        keys = HELD["valleys"] if held else BUILDING["valleys"]
        yield from valley_jobs(work, s, keys, VALLEY_CELLS_M, ANGLES)
        if not held:
            for side, dx in CANALS:
                yield job("valleys", "canal", side=side, dx=dx, switches=s)
    if part == "rises":
        if held:
            yield from rise_jobs(work, s, HELD["rises"], PLACES, fine=(7.5, sm.REFERENCE_M))
            yield from rise_jobs(work, s, HELD["earlier"], PLACES, at=False)
        else:
            yield from rise_jobs(work, s, BUILDING["rises"], PLACES)
    if part == "flood":
        if held:
            yield job("flood", "flood", dx=30.0, strickler=30.0, degrees=0.0, switches=s)
            yield job("flood", "flood", dx=60.0, strickler=30.0, degrees=30.0, switches=s)
        else:
            for strickler in (30.0, 40.0):
                yield job("flood", "flood", dx=60.0, strickler=strickler, degrees=0.0, switches=s)
    if part == "harm" and held:
        for froude in HELD_FROUDES:
            for dx in sm.CELLS_M:
                yield job("harm", "noise", froude=froude, dx=dx, seed=DRAWN["noise_seed"],
                          switches=s)  # fmt: skip
        yield from flight_jobs(s, HELD["flights"], sm.CELLS_M, PLACES)
        yield from trap_jobs(s, HELD["slabs"])
    if part == "harm" and not held:
        for dx in sm.CELLS_M:
            for what in RESTS:
                yield job("harm", "rest", what=what, dx=dx, switches=s)
            yield job("harm", "stop", scheme="solver", dx=dx, switches=s)
            for name in first_steps.VALLEY_NAMES:
                yield job("harm", "valley", name=name, dx=dx, switches=s)
        for dx in (90.0, 60.0, 30.0):
            yield job("harm", "deposit", dx=dx, switches=s)
        for froude in FROUDES:
            yield job("harm", "noise", froude=froude, dx=60.0, seed=TEST_NOISE_SEED, switches=s)
            yield job("harm", "noise_reference", froude=froude, dx=60.0, seed=TEST_NOISE_SEED)
        for froude, rows, cfl in LONG_NOISE:
            yield job("harm", "long_noise", froude=froude, dx=60.0, seed=TEST_NOISE_SEED,
                      rows=rows, cfl=cfl, switches=s)  # fmt: skip
        for froude in sorted({froude for froude, _, _ in LONG_NOISE}):
            yield job("harm", "long_noise_reference", froude=froude, dx=60.0, seed=TEST_NOISE_SEED)
        yield from flight_jobs(s, BUILDING["flights"], sm.CELLS_M, PLACES)
        yield from trap_jobs(s, BUILDING["slabs"])
    if part == "cost":
        for cells in (60, 200):
            yield job("cost", "time", cells=cells, switches=s or ["plain"])
            yield job("cost", "time", cells=cells, switches=["plain"])


PARTS = ("screen", "valleys", "rises", "flood", "harm", "cost")


def carry_out(this: Job) -> tuple[Job, Result, float]:
    started = time.process_time()
    try:
        result = JOBS[this[1]](**json.loads(this[2]))
    except Exception as error:  # a switch can break a run; that is a result, and it is kept
        result = {"failed": f"{type(error).__name__}: {error}"}
    return this, result, time.process_time() - started


def run(work: Path, workers: int, part: str, group: str, scheme: str, only: str = "") -> int:
    """Run what is not in the work folder yet. Twice over, because the jobs of a bed whose
    reference was just made can only be named afterwards."""
    work.mkdir(parents=True, exist_ok=True)
    done = 0
    for _ in range(3):
        wanted = dict.fromkeys(jobs_of(work, part, group, switches_of(scheme)))
        waiting = [this for this in wanted if stored(work, this) is None and only in this[2]]
        if not waiting:
            break
        waiting.sort(key=sm.cost_of)
        with Pool(workers) as pool:
            for this, result, seconds in pool.imap_unordered(carry_out, waiting):
                record = {
                    "key": key_of(this), "part": this[0], "kind": this[1],
                    "options": json.loads(this[2]), "result": result,
                    "processor_s": round(seconds, 1), "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
                }  # fmt: skip
                while not sm.room_to_write(work):
                    time.sleep(30.0)
                with (work / sm.RUNS).open("a", encoding="utf-8") as lines:
                    lines.write(json.dumps(record) + "\n")
                done += 1
                sys.stdout.write(f"{done} {this[1]} {this[2][:140]} {seconds:.0f} s\n")
                sys.stdout.flush()
    return done


# -- the solver's own tests under a scheme ---------------------------------------------------------

LOST_BY_THE_START = (
    "test_corners_do_not_lower_a_dam or test_a_film_ahead_does_not_change_a_front_going_uphill "
    "or test_noise_on_a_uniform_flow_decays or test_the_deposit_of_a_stopped_flow_does_not_creep "
    "or test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0 "
    "or test_water_crosses_pools_in_a_diagonal_channel_on_time"
)
TEST_FILES = sorted(
    str(p.relative_to(REPO))
    for p in (REPO / "tests" / "unit" / "models").glob("test_runout_solver*.py")
    if p.name not in ("test_runout_solver_compiled.py", "test_runout_solver_mend.py")
)
"""The solver's tests. Not the two files that compare the compiled step with the reference step
or test the switches themselves: under a switch they mean nothing."""


def tests_file(work: Path, scheme: str, which: str) -> Path:
    name = "".join(c if c.isalnum() else "_" for c in scheme)
    return work / f"tests_{which}_{name}.xml"


def run_tests(work: Path, scheme: str, which: str, workers: int) -> Path:
    out = tests_file(work, scheme, which)
    command = [
        "nice", "-n", "19", sys.executable, "-m", "pytest", "-q", "--runxfail", "-p",
        "no:cacheprovider", "-p", "runout_mend_pytest_plugin", f"--basetemp={work / 'pytest'}",
        f"--junitxml={out}", "-o", "junit_family=xunit1", "-n", str(workers), *TEST_FILES,
    ]  # fmt: skip
    if which == "lost":
        command += ["-k", LOST_BY_THE_START]
    env = os.environ | {
        "SERAC_MEND_SWITCHES": json.dumps(switches_of(scheme)),
        "PYTHONPATH": str(REPO / "scripts"),
    }
    subprocess.run(command, cwd=REPO, env=env, check=False)
    return out


def outcomes(path: Path) -> dict[str, bool]:
    """Each test of a junit file: met or not."""
    found = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        if case.find("skipped") is None:
            name = f"{case.get('classname', '').split('.')[-1]}::{case.get('name')}"
            found[name] = case.find("failure") is None and case.find("error") is None
    return found


def tests_against(work: Path, scheme: str, which: str) -> Result | None:
    here, base = tests_file(work, scheme, which), tests_file(work, V070, which)
    if not here.exists() or not base.exists():
        return None
    now, before = outcomes(here), outcomes(base)
    lost = sorted(t for t, met in now.items() if not met and before.get(t, False))
    return {
        "tests": len(now), "missed": sum(not met for met in now.values()),
        "lost": lost,
        "gained": sorted(t for t, met in now.items() if met and not before.get(t, True)),
        "said": {t: said for t, said in sayings(here).items() if t in lost},
    }  # fmt: skip


def sayings(path: Path) -> dict[str, str]:
    """The first line of what each missed test of a junit file said."""
    found = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        failure = case.find("failure")
        if failure is None:
            failure = case.find("error")
        if failure is not None:
            name = f"{case.get('classname', '').split('.')[-1]}::{case.get('name')}"
            said = (failure.get("message") or "").split("\n")[0].split("  +  ")[0]
            found[name] = said.replace("np.float64(", "").replace(")", "").replace("|", "/")[:160]
    return found


# -- one table -------------------------------------------------------------------------------------

Row = tuple[str, str, float | None, str]
"""Part, what was measured, its value (`None` if it has none) and the value as it is printed."""


def _last(arrival: list[float | None] | None) -> float | None:
    return None if not arrival else arrival[-1]


def _late(t: float | None, reference: float | None) -> tuple[float | None, str]:
    if reference is None:
        return (None, "the reference never arrives") if t is None else (None, "arrives, wrongly")
    if t is None:
        return None, "never"
    value = 100.0 * (t / reference - 1.0)
    return value, f"{value:+.1f} %"


def rows_of(work: Path, part: str, group: str, scheme: str) -> list[Row]:
    """Every run of `part` for `scheme` that the work folder holds, as rows. Plus is late."""
    rows: list[Row] = []
    s = switches_of(scheme)
    masses: list[float] = []
    for this in dict.fromkeys(jobs_of(work, part, group, s)):
        found = stored(work, this)
        kind, options = this[1], json.loads(this[2])
        if found is None or options.get("scheme") == "reference" or kind == "vref":
            continue
        if "failed" in found:
            rows.append((this[0], f"{kind} {this[2][:80]}", None, "failed: " + found["failed"]))
            continue
        masses += [abs(v) for k, v in found.items() if k == "mass_error" and v is not None]
        dx = options.get("dx")
        if kind == "sides":
            reference = _last(valley_reference(work, options["key"]))
            where = f"{options['angle']:g} degrees" + (", grid moved" if options["moved"] else "")
            mark = " (two errors offset)" if options["key"] in ("B", "F") else ""
            label = f"valley {options['key']}{mark}, {dx:g} m, {where}"
            rows.append((this[0], label, *_late(_last(found["arrival_s"]), reference)))
        elif kind == "canal":
            value = found["discharge_over_exact"]
            label = f"uniform flow in a V, sides {options['side']}, {dx:g} m: discharge over exact"
            rows.append((this[0], label, value, f"{value:.3f}"))
        elif kind == "limit":
            bed, surge = options["bed"], options["surge"]
            reference = reference_limit(work, bed, surge)
            label = f"{bed}{', first surge' if surge == 'first' else ''}: limit, {dx:g} m, grid at"
            label += f" {options['place']:g}"
            if found.get("limit") is None or reference is None:
                rows.append((this[0], label, None, "no limit found"))
                continue
            if sm.bed_of(bed).kind == "pass":
                value = 100.0 * (reference - found["limit"])
            else:
                value = 100.0 * (found["limit"] / reference - 1.0)
            rows.append((this[0], label, value, f"{value:+.1f}"))
        elif kind == "at":
            bed = options["bed"]
            name = next(n for n, a in amounts(work, bed) if a == options["amount"])
            judge = stored(work, job("at", "at", bed=bed, amount=options["amount"],
                                     scheme="reference", dx=sm.REFERENCE_M))  # fmt: skip
            if judge is None:
                continue
            station = found["decides"]
            label = f"{bed}: arrival at {name}, {dx:g} m, grid at {options['place']:g}"
            got, wanted = found["arrival_s"][station], judge["arrival_s"][station]
            if wanted is None and got is None:
                rows.append((this[0], label, 0.0, "does not arrive, rightly"))
            else:
                rows.append((this[0], label, *_late(got, wanted)))
        elif kind == "flood":
            where = f"Malpasset, K {options['strickler']:g}, {dx:g} m"
            where += f", grid turned {options['degrees']:g} degrees" if options["degrees"] else ""
            for name, key in (("A to B", "A_to_B_s"), ("A to C", "A_to_C_s")):
                rows.append((this[0], f"{where}: {name}",
                             *_late(found[key], mf.MEASURED_INTERVAL_S[name])))  # fmt: skip
            for name in ("A to B", "A to C"):
                at_half = found[f"{name.replace(' ', '_')}_at_half_a_metre_s"]
                rows.append((this[0], f"{where}: {name}, both read at 0.5 m of water",
                             *_late(at_half, mf.MEASURED_INTERVAL_S[name])))  # fmt: skip
            errors = [abs(found["highest_m"][k] / m - 1.0) for k, m in mf.MEASURED_DEPTH_M.items()]
            value = 100.0 * float(np.mean(errors))
            rows.append((this[0], f"{where}: highest water at nine gauges, mean size of the error",
                         value, f"{value:.1f} %"))  # fmt: skip
        elif kind == "rest":
            speed, change = found["fastest_m_s"], found["largest_change_m"]
            label = f"rest, {options['what']}, {dx:g} m: greatest speed, change of depth"
            rows.append((this[0], label, max(speed, change), f"{speed:.1e} m/s, {change:.1e} m"))
        elif kind == "stop":
            value = found["stops_s"]
            text = "does not stop" if value is None else f"{value:.1f} s"
            label = f"a sheet under Coulomb friction, {dx:g} m: stops after"
            rows.append((this[0], f"{label} (exact {found['exact_stops_s']:.1f} s)", value, text))
        elif kind == "deposit":
            value = 1000.0 * found["change_m"]
            text = f"{value:.3g} mm, {found['speed_m_s']:.2g} m/s"
            label = f"a stopped deposit, {dx:g} m: greatest change in half an hour, speed"
            rows.append((this[0], label, value, text))
        elif kind == "noise":
            label = f"noise, Froude {options['froude']:g}, {dx:g} m"
            label += "" if options["seed"] == TEST_NOISE_SEED else ", other noise"
            text = f"{100 * found['left']:.1f} %, {100 * found['greatest']:.1f} %"
            rows.append((this[0], f"{label}: left at the end, greatest at any step",
                         100.0 * found["left"], text))  # fmt: skip
        elif kind in ("long_noise", "long_noise_reference"):
            label = f"noise over five lengths of the test, Froude {options['froude']:g}, {dx:g} m, "
            if kind == "long_noise":
                label += "one row repeated" if options["rows"] == 1 else "eight rows"
                label += f", step at {options['cfl']:g}"
            else:
                label += "one row, by the independent scheme (the same for every scheme)"
            text = ", ".join(f"{100 * share:.0f}" for share in found["left"])
            text += f" %; {100 * found['greatest']:.0f} %"
            rows.append((this[0], f"{label}: left after each length; greatest at any step",
                         100.0 * found["left"][-1], text))  # fmt: skip
        elif kind == "noise_reference":
            label = f"noise, Froude {options['froude']:g}, {dx:g} m, one row, by the independent"
            text = f"{100 * found['left']:.1f} %, {100 * found['greatest']:.1f} %"
            rows.append((this[0], f"{label} scheme (the same for every scheme)",
                         100.0 * found["left"], text))  # fmt: skip
        elif kind == "flight":
            judge = stored(work, job("harm", "flight", name=options["name"], dx=sm.REFERENCE_M,
                                     scheme="reference", switches=[], place=0.0))  # fmt: skip
            if judge is None:
                continue
            label = f"drops, {options['name']}, {dx:g} m, grid at {options['place']:g}"
            rows.append((this[0], label, *_late(found["arrival_s"], judge["arrival_s"])))
        elif kind == "trap":
            what = f"slab {options['height']:g} m, slope {options['slope']:g}, drop moved"
            what += f" {options['offset']:g} m, {options['slabs']} in a row"
            for cells in ("60", "30"):
                for n, (_, bed) in enumerate(sorted(found.items())):
                    value = bed[cells]
                    rows.append((this[0], f"{what}, placing {n + 1}, {cells} m: below the drop",
                                 value, f"{value:.0f} m2"))  # fmt: skip
        elif kind == "valley":
            judge = stored(work, job("harm", "valley", name=options["name"], dx=dx, switches=[]))
            if judge is None:
                continue
            moves = [100.0 * (a / b - 1.0) for a, b in zip(found["arrival_s"], judge["arrival_s"],
                                                           strict=True)]  # fmt: skip
            value = max(moves, key=abs)
            label = f"strip without sides, {options['name']}, {dx:g} m: against v0.7.0"
            rows.append((this[0], label, value, f"{value:+.2f} %"))
        elif kind == "time" and options["switches"] == (s or ["plain"]):
            plain = stored(work, job("cost", "time", cells=options["cells"], switches=["plain"]))
            value = float(np.median(found["ms_per_step"]))
            text = f"{value:.1f} ms"
            if plain is not None and s:
                ratio = value / float(np.median(plain["ms_per_step"]))
                value, text = ratio, f"{text}, {ratio:.2f} times the plain step"
            label = f"a step on {options['cells']} cells a side"
            rows.append((this[0], label, value, text))
    if masses:
        rows.append((part, "mass: greatest relative change over these runs", max(masses),
                     f"{max(masses):.1e}"))  # fmt: skip
    return rows


def table(work: Path, part: str, group: str, scheme: str) -> str:
    """One table: the rows of `scheme` beside those of v0.7.0."""
    base = {row[1]: row[3] for row in rows_of(work, part, group, V070)}
    lines = [f"| Part | What | {V070} | {scheme} |", "|---|---|---|---|"]
    lines += [
        f"| {row[0]} | {row[1]} | {base.get(row[1], '')} | {row[3]} |"
        for row in rows_of(work, part, group, scheme)
    ]
    for which in ("lost", "all"):
        found = tests_against(work, scheme, which)
        if found is not None and part in ("screen", "tests"):
            lines.append(
                f"| tests | the solver's tests ({which}): tests, missed, lost, gained | | "
                f"{found['tests']}, {found['missed']}, {len(found['lost'])}, "
                f"{len(found['gained'])} |"
            )
            lines += [f"| tests | lost: `{name}` | met | missed |" for name in found["lost"]]
    return "\n".join(lines) + "\n"


# -- the record, the verdict and the page ----------------------------------------------------------

RECORD = REPORTS / f"candidate_v{SOLVER_VERSION}.json"
PAGE = REPORTS / "CANDIDATE.md"
JUDGED = "candidate"
FULL = (V070, JUDGED)
SCREENED = (
    V070,
    "start",
    "carried momentum",
    "velocity slopes+carried momentum",
    "steady slopes+carried momentum",
    "steady slopes+carried momentum+slopes beside rest",
    "steady slopes+carried momentum+slopes beside rest+wide slopes",
    "velocity slopes+carried momentum+gravity before+two stages",
)
"""What was tried on the screen while building, in the order it was tried."""
TABLES = tuple(
    (group, part)
    for group in ("building", "held")
    for part in ("valleys", "rises", "flood", "harm", "cost")
    if (group, part) != ("held", "cost")
)
CLASSES: dict[str, tuple[str, str]] = {
    "test_noise_on_a_uniform_flow_decays": (
        "a",
        "first classed as a limit that only smearing meets; the second agent showed that over "
        "five lengths of the test the noise grows at Froude numbers of 2 and 4",
    ),
    "test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0": (
        "a",
        "the candidate is earlier than v0.7.0 on a bed where v0.7.0 is already early",
    ),
    "test_run_up_lifts_the_centre_of_mass_by_its_velocity_head": (
        "a",
        "a front that runs up a slope of 0.1 at 60 m lifts its centre of mass to 0.90 of the "
        "velocity head, where v0.7.0 gives 0.93 and the test allows 0.90 to 1.10",
    ),
    "test_v16_the_centre_of_mass_moves_at_momentum_over_mass": (
        "a",
        "counted as a fault by the plan's rule, though the drift is less than half of v0.7.0's at "
        "both cell sizes (0.35 and 0.24 % against 0.83 and 0.51 %; 5 % allowed): the test also "
        "asks that it falls by 35 % from 60 to 30 m, and it falls by 33 %",
    ),
    "test_pools_that_should_hold_water_back_do_not_let_it_through_sooner": (
        "a",
        "behind pools of 4 m every 560 m at 60 m the candidate is 3.2 % earlier than v0.7.0, "
        "whose own arrival is the test's limit",
    ),
}
"""The class of a lost test by section 4 of the plan, H1: (a) a fault of the scheme, (b) a limit
that only a scheme that smears can meet. A lost test that is not named here counts as (a)."""


def class_of(test: str) -> tuple[str, str]:
    name = test.split("::")[-1].split("[")[0]
    return CLASSES.get(name, ("a", "not looked into: it counts as a fault of the scheme"))


def references(work: Path) -> list[Result]:
    """The references of the drawn beds on their two meshes or cell sizes, and how far apart."""
    out: list[Result] = []
    for key in DRAWN["drawn_valleys"]:
        runs = [stored(work, job("valleys", "vref", key=key, across_m=m)) for m in meshes_of(key)]
        if None in runs:
            continue
        coarse, fine = (run["arrival_s"][-1] for run in runs if run is not None)
        out.append({
            "bed": key, "what": cases.VALLEYS[key].what,
            "coarser": f"{coarse:.1f} s on {meshes_of(key)[0]:g} m",
            "finer": f"{fine:.1f} s on {meshes_of(key)[1]:g} m",
            "apart_per_cent": round(100.0 * abs(coarse / fine - 1.0), 2),
        })  # fmt: skip
    for bed in DRAWN["rises"]:
        for surge in sm.surges(bed):
            found = [
                stored(work, job("ref", "limit", bed=bed, scheme="reference", dx=dx, surge=surge))
                for dx in (7.5, sm.REFERENCE_M)
            ]
            if None in found or None in [f["limit"] for f in found if f is not None]:
                continue
            coarse, fine = (f["limit"] for f in found if f is not None)
            is_pass = sm.bed_of(bed).kind == "pass"
            apart = 100.0 * abs(coarse - fine) if is_pass else 100.0 * abs(coarse / fine - 1.0)
            out.append({
                "bed": bed + (", first surge" if surge == "first" else ""),
                "what": ", ".join(f"{k} {v}" for k, v in DRAWN["rises"][bed].items()),
                "coarser": f"{coarse:.4g} on 7.5 m", "finer": f"{fine:.4g} on 3.75 m",
                "apart_per_cent": round(apart, 2),
            })  # fmt: skip
    return out


def make_tables(work: Path) -> Result:
    """Every table of runs, from the runs of the work folder."""
    tables: Result = {}
    for group, part in (("building", "screen"), *TABLES):
        schemes = SCREENED if part == "screen" else FULL
        found: dict[str, Result] = {}
        for scheme in schemes:
            for _, what, value, text in rows_of(work, part, group, scheme):
                row = found.setdefault(what, {"what": what, "values": {}, "texts": {}})
                row["values"][scheme], row["texts"][scheme] = value, text
        tables[f"{group} {part}"] = {"schemes": list(schemes), "rows": list(found.values())}
    return tables


def make_record(work: Path, frozen_by: str) -> Result:
    """Everything the page shows, from the runs of the work folder."""
    tables = make_tables(work)
    tests = {
        f"{scheme}, {which}": against
        for scheme in (*SCREENED, JUDGED)
        for which in ("lost", "all")
        if (against := tests_against(work, scheme, which)) is not None and scheme != V070
    }
    runs = sorted(sm.every_run(work).values(), key=lambda run: str(run["key"]))
    record = {
        "provenance": "simulated",
        "generated_by": "scripts/runout_scoreboard.py",
        "plan": "reports/runout/CANDIDATE_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "what_it_is": "Solver v0.7.0, and the same solver with switches of solver_mend.py, on "
        "made-up beds and on the Malpasset flood of 1959. Nothing ran on the Langtang corridor or "
        "on an event of the benchmark. Written by AI agents; no person has reviewed it. It is "
        "NOT r.avaflow. No switch is a solver version.",
        "seed": SEED,
        "drawn": DRAWN,
        "schemes": {name: switches_of(name) for name in dict.fromkeys(SCREENED + FULL)},
        "candidate_frozen_by_commit": frozen_by,
        "references_of_drawn_beds": references(work),
        "tables": tables,
        "tests": tests,
        "classes_of_lost_tests": {
            test: list(class_of(test)) for found in tests.values() for test in found["lost"]
        },
        "runs": len(runs),
        "runs_that_failed": sum("failed" in run["result"] for run in runs),
        "processor_hours": round(sum(run["processor_s"] for run in runs) / 3600.0, 2),
    }
    record["verdict"] = verdict(record)
    record["runs_made"] = runs
    return record


def written(record: Result) -> str:
    """The record as it is stored: one run to a line."""
    body = json.dumps({**record, "runs_made": "@runs@"}, indent=1)
    runs = ",\n".join("  " + json.dumps(run) for run in record["runs_made"])
    return body.replace('"@runs@"', "[\n" + runs + "\n ]") + "\n"


def unpack(record: Result, work: Path) -> None:
    """The runs of a record as a work folder, so that its tables can be made again."""
    work.mkdir(parents=True, exist_ok=True)
    with (work / sm.RUNS).open("w", encoding="utf-8") as out:
        for run in record["runs_made"]:
            out.write(json.dumps(run) + "\n")


def faults_of(record: Result, page: str, work: Path) -> list[str]:
    """What is wrong between the runs, the tables, the verdict and the page. `work` is an empty
    folder to unpack the runs into."""
    found = []
    unpack(record, work)
    again = json.loads(json.dumps(make_tables(work)))
    for name, table in record["tables"].items():
        if again.get(name) != table:
            found.append(f"the table '{name}' is not what the record's runs give")
    if record["references_of_drawn_beds"] != references(work):
        found.append("the references of the drawn beds are not what the record's runs give")
    if record["verdict"] != verdict(record):
        found.append("the verdict is not what the record's tables give")
    if record["drawn"] != json.loads(json.dumps(DRAWN)) or record["seed"] != SEED:
        found.append("the drawn beds are not those the seed gives")
    for name, made in page_tables(record).items():
        if f"<!-- table {name} -->\n{made}<!-- end -->" not in page:
            found.append(f"the page's table '{name}' is missing or is not the record's")
    return found


def _pairs(record: Result, group: str, part: str, starts: str = "", holds: str = "") -> list[Any]:
    """`(what, v0.7.0's value and text, the candidate's value and text)` of matching rows that
    both schemes have."""
    out = []
    for row in record["tables"].get(f"{group} {part}", {"rows": []})["rows"]:
        named = row["what"].startswith(starts) and holds in row["what"]
        if named and JUDGED in row["texts"] and V070 in row["texts"]:
            out.append(
                (
                    row["what"],
                    row["values"][V070],
                    row["texts"][V070],
                    row["values"][JUDGED],
                    row["texts"][JUDGED],
                )
            )
    return out


def _sizes(pairs: list[Any], cells: str) -> list[Any]:
    return [pair for pair in pairs if f", {cells} m" in pair[0]]


def _bed(what: str) -> str:
    return what.split(":")[0].split(",")[0]


def judge(record: Result, group: str) -> dict[str, tuple[bool | None, str]]:
    """Each limit of section 4 of the plan on one group of beds: whether it holds (`None`: not
    measured) and the numbers that say so."""
    out: dict[str, tuple[bool | None, str]] = {}

    def put(name: str, ok: list[bool], words: list[str]) -> None:
        out[name] = (all(ok) if ok else None, "; ".join(words) if words else "not measured")

    ok, words = [], []
    valleys = _pairs(record, group, "valleys", "valley ")
    for cells in ("30", "15"):
        rows = _sizes(valleys, cells)
        both = [r for r in rows if r[1] is not None and r[3] is not None]
        if not rows:
            continue
        before = float(np.mean([abs(r[1]) for r in both])) if both else 0.0
        after = float(np.mean([abs(r[3]) for r in both])) if both else 0.0
        worst = [max((r[k] for r in both), default=0.0) for k in (1, 3)]
        anywhere = max((r[3] for r in rows if r[3] is not None), default=0.0)
        never = [sum(r[k] == "never" for r in rows) for k in (2, 4)]
        ok += [after <= before * 2.0 / 3.0, worst[1] <= worst[0], never[1] <= never[0]]
        words.append(
            f"{cells} m, in the {len(both)} runs where both arrive: mean size {before:.1f} to "
            f"{after:.1f} %, worst late {worst[0]:+.1f} to {worst[1]:+.1f} %; never {never[0]} to "
            f"{never[1]} of {len(rows)}; the candidate's worst late in any run {anywhere:+.1f} %"
        )
    put("B1 valleys", ok, words)

    limits = _pairs(record, group, "rises", holds=": limit,")
    sills = [r for r in limits if _bed(r[0]).lstrip("NH").startswith("S")]
    ok, words = [], []
    for cells, bound in (("60", 5.0), ("30", 3.0)):
        rows = [r for r in _sizes(sills, cells) if r[3] is not None]
        if rows:
            worst_now = max(abs(r[3]) for r in rows)
            worst_was = max((abs(r[1]) for r in rows if r[1] is not None), default=float("nan"))
            ok.append(worst_now <= bound)
            words.append(f"limit at {cells} m: worst {worst_was:.1f} to {worst_now:.1f} %")
    at = [r for r in _pairs(record, group, "rises", holds="1.10 times") if _bed(r[0])[-2] == "S"]
    if at:
        late = [abs(r[3]) if r[3] is not None else float("inf") for r in at]
        was = [abs(r[1]) if r[1] is not None else float("inf") for r in at]
        ok.append(max(late) <= 15.0)
        words.append(f"arrival at 1.10 times: worst {max(was):.1f} to {max(late):.1f} %")
    put("B2 sills", ok, words)

    pools = [r for r in limits if _bed(r[0]).lstrip("NH").startswith("W")]
    ok, words = [], []
    for cells in ("60", "30"):
        rows = [r for r in _sizes(pools, cells) if r[1] is not None and r[3] is not None]
        beds = sorted({_bed(r[0]) for r in rows})
        halved = 0
        for bed in beds:
            mine = [r for r in rows if _bed(r[0]) == bed]
            halved += np.mean([abs(r[3]) for r in mine]) <= 0.5 * np.mean([abs(r[1]) for r in mine])
        if beds:
            ok.append(3 * halved >= 2 * len(beds))
            worst = max(abs(r[3]) for r in rows)
            words.append(f"{cells} m: halved on {halved} of {len(beds)} beds, worst {worst:.1f} %")
    put("B3 pools", ok, words)

    passes = [r for r in limits if _bed(r[0]).lstrip("NH").startswith("P")]
    rows = [r for r in passes if "first surge" not in r[0] and None not in (r[1], r[3])]
    moved = [r[3] - r[1] for r in rows]
    put(
        "B4 passes",
        [max(moved) <= 2.0 + 1e-9] if rows else [],
        [
            f"the limit for arriving at all moves by {min(moved):+.1f} to {max(moved):+.1f} "
            f"hundredths of the head on {len(rows)} rows"
        ]
        if rows
        else [],
    )

    harm = _pairs(record, group, "harm")
    rest = [r for r in harm if r[0].startswith("rest,")]
    deposit = [r for r in harm if r[0].startswith("a stopped deposit")]
    bad = [r[0] for r in rest if r[3] > 1e-9 and r[1] <= 1e-9] + [r[0] for r in deposit if r[3] > 1]
    put(
        "H2 rest",
        [not bad] if rest or deposit else [],
        [
            f"{len(rest)} cases at rest and {len(deposit)} deposits: "
            + ("nothing moves" if not bad else "moves: " + ", ".join(bad))
        ]
        if rest or deposit
        else [],
    )

    masses = [
        r
        for part in ("valleys", "rises", "flood", "harm")
        for r in _pairs(record, group, part, "mass:")
    ]
    put(
        "H3 mass",
        [max(r[3] for r in masses) <= 1e-12] if masses else [],
        [f"greatest relative change {max(r[3] for r in masses):.1e}"] if masses else [],
    )

    noise = [r for r in harm if r[0].startswith("noise,") and "independent" not in r[0]]
    shares = [[float(x.strip(" %")) for x in r[4].split(",")] for r in noise]
    long = [r for r in harm if r[0].startswith("noise over") and "independent" not in r[0]]
    series = [
        ([float(x) for x in r[4].split(" %")[0].split(",")], float(r[4].split(";")[1].strip(" %")))
        for r in long
    ]
    grows = [r[0].split(": ")[0][37:] for r, (left, most) in zip(long, series, strict=True)
             if most > 100.0 or left[-1] > 50.0]  # fmt: skip
    was = [[float(x) for x in r[2].split(" %")[0].split(",")] for r in long]
    put(
        "H4 noise",
        [all(left <= 50.0 and most <= 100.0 for left, most in shares), not grows] if noise else [],
        [
            f"left at the end {min(s[0] for s in shares):.1f} to {max(s[0] for s in shares):.1f} % "
            f"(v0.7.0: up to {max(float(r[2].split(',')[0].strip(' %')) for r in noise):.1f} %), "
            f"greatest at any step {max(s[1] for s in shares):.1f} %"
        ]
        + (
            [
                f"over five lengths {len(grows)} of {len(long)} cases grow or leave more than "
                f"half, up to {max(max(left) for left, _ in series):.0f} % (v0.7.0: up to "
                f"{max(max(left) for left in was):.0f} %): " + "; ".join(grows)
            ]
            if long
            else []
        )
        if noise
        else [],
    )

    drops = [r for r in harm if r[0].startswith("drops,") and None not in (r[1], r[3])]
    worse = []
    for name in sorted({r[0].rsplit(", grid at", 1)[0] for r in drops}):
        mine = [r for r in drops if r[0].startswith(name + ", grid at")]
        change = abs(np.mean([r[3] for r in mine])) - abs(np.mean([r[1] for r in mine]))
        worse.append((float(change), name))
    put(
        "H5 drops",
        [max(worse)[0] <= 2.0] if worse else [],
        [
            f"the mean error of a flight changes by {min(worse)[0]:+.1f} to {max(worse)[0]:+.1f} "
            f"points ({max(worse)[1]})"
        ]
        if worse
        else [],
    )

    slabs = [r for r in harm if r[0].startswith("slab ")]
    more = [r for r in slabs if r[3] > r[1] + 10.0 and r[3] > 1.25 * r[1]]
    put(
        "H6 slabs",
        [not more] if slabs else [],
        [
            f"{len(more)} of {len(slabs)} rows send over a quarter and 10 m2 more"
            + "".join(f"; {r[0].split(':')[0]}: {r[1]:.0f} to {r[3]:.0f} m2" for r in more)
        ]
        if slabs
        else [],
    )

    arrivals = valleys + _pairs(record, group, "rises") + [r for r in harm if r[0][:5] == "drops"]
    arrivals = [r for r in arrivals if not r[0].startswith("mass")]
    early = [
        r
        for r in arrivals
        if r[3] is not None
        and r[3] < -5.0
        and ((r[1] is not None and r[1] >= -5.0) or r[2] == "never")
    ]
    put(
        "H7 the other side",
        [not early] if arrivals else [],
        [
            f"{len(early)} of {len(arrivals)} rows become more than 5 % early"
            + "".join(f"; {r[0]}: {r[2]} to {r[4]}" for r in early[:6])
        ]
        if arrivals
        else [],
    )

    strips = [r for r in harm if r[0].startswith("strip without sides")]
    put(
        "H8 strips without sides",
        [max(abs(r[3]) for r in strips) <= 1.0] if strips else [],
        [f"an arrival moves by at most {max(abs(r[3]) for r in strips):.2f} %"] if strips else [],
    )

    flood = [
        r
        for r in _pairs(record, group, "flood", "Malpasset")
        if ": A to " in r[0] and "read at" not in r[0]
    ]
    grows = [abs(r[3]) - abs(r[1]) for r in flood if None not in (r[1], r[3])]
    put(
        "H9 the flood",
        [max(grows) <= 3.0] if grows else [],
        [
            f"the error of an interval grows by {min(grows):+.1f} to {max(grows):+.1f} points"
            + "".join(f"; {r[0].split(', ', 1)[1]}: {r[2]} to {r[4]}" for r in flood)
        ]
        if grows
        else [],
    )

    steps = _pairs(record, group, "cost", "a step on")
    put(
        "H10 cost",
        [max(r[3] for r in steps) <= 2.2] if steps else [],
        ["; ".join(f"{r[0]}: {r[4]}" for r in steps)] if steps else [],
    )
    return out


def verdict(record: Result) -> Result:
    limits = {group: judge(record, group) for group in ("building", "held")}
    rows = []
    for name in limits["building"]:
        row = {"limit": name}
        for group in ("building", "held"):
            holds, words = limits[group][name]
            says = {
                True: "holds" if name[0] == "B" else "none",
                False: "FAILS" if name[0] == "B" else "HARM",
                None: "not measured",
            }[holds]
            row[group] = says if holds is None else f"{says}: {words}"
        rows.append(row)
    tests = record["tests"].get(f"{JUDGED}, all")
    if tests is not None:
        faults = [t for t in tests["lost"] if class_of(t)[0] == "a"]
        rows.append(
            {
                "limit": "H1 tests",
                "held": "the tests are not held back",
                "building": ("HARM" if faults else "none") + f": {len(tests['lost'])} lost, "
                f"{len(faults)} of them a fault of the scheme; {len(tests['gained'])} gained",
            }
        )
    failed = [
        f"{row['limit']} ({group})"
        for row in rows
        for group in ("building", "held")
        if row[group].startswith(("FAILS", "HARM")) and not row["limit"].startswith(("B3", "B4"))
    ]
    # The plan says "B3 or B4 does not fail". Read here as: both failing stands in the way.
    for group in ("building", "held"):
        if all(limits[group][name][0] is False for name in ("B3 pools", "B4 passes")):
            failed.append(f"B3 and B4 both ({group})")
    failed += [
        f"{row['limit']} (building: not measured)"
        for row in rows
        if row["building"] == "not measured"
    ]
    if tests is None:
        failed.append("H1 tests (not run)")
    return {"rows": rows, "stands_in_the_way": failed, "ready": not failed}


def _table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows]) + "\n"


def page_tables(record: Result) -> dict[str, str]:
    """Every table of the page, by the name between its marks."""
    out = {}
    for name, found in record["tables"].items():
        schemes = found["schemes"]
        head = ["What", *schemes]
        if name == "building screen":
            head = ["What", *(f"({n})" if n else V070 for n in range(len(schemes)))]
        out[name] = _table(
            head,
            [
                [row["what"], *(row["texts"].get(scheme, "") for scheme in schemes)]
                for row in found["rows"]
            ],
        )
    out["schemes"] = _table(
        ["", "Scheme", "Switches"],
        [
            [
                f"({n})" if n else "",
                name,
                ", ".join(f"`{s}`" for s in record["schemes"][name]) or "none",
            ]
            for n, name in enumerate(SCREENED)
        ],
    )
    out["references"] = _table(
        ["Bed", "What it is", "Coarser", "Finer", "Apart, % (a pass: hundredths)", "Settled"],
        [
            [r["bed"], r["what"], r["coarser"], r["finer"], f"{r['apart_per_cent']:.2f}",
             "yes" if r["apart_per_cent"] < 1.0 else "**no**"]
            for r in record["references_of_drawn_beds"]
        ],
    )  # fmt: skip
    out["verdict"] = _table(
        ["Limit", "Building beds", "Held-back beds"],
        [[row["limit"], row["building"], row["held"]] for row in record["verdict"]["rows"]],
    )
    out["tests"] = _table(
        ["Scheme, tests run", "Tests", "Missed", "Lost", "Gained"],
        [
            [name, str(t["tests"]), str(t["missed"]), str(len(t["lost"])), str(len(t["gained"]))]
            for name, t in record["tests"].items()
        ],
    )
    judged = record["tests"].get(f"{JUDGED}, all", {"lost": [], "gained": [], "said": {}})
    out["lost"] = _table(
        ["", "Test", "What it said", "Class", "Why"],
        [
            [
                "lost",
                f"`{test}`",
                judged["said"].get(test, ""),
                *record["classes_of_lost_tests"][test],
            ]
            for test in judged["lost"]
        ]
        + [["gained", f"`{test}`", "", "", ""] for test in judged["gained"]],
    )
    out["cost of the work"] = _table(
        ["", ""],
        [
            ["Runs in the record", str(record["runs"])],
            ["Runs that failed", str(record["runs_that_failed"])],
            ["Processor time of those runs, hours", f"{record['processor_hours']:.1f}"],
        ],
    )
    return out


def write_page(record: Result, text: str) -> str:
    """`text` with every marked table replaced by the record's."""
    for name, made in page_tables(record).items():
        start, end = f"<!-- table {name} -->\n", "<!-- end -->"
        if start in text:
            head, rest = text.split(start, 1)
            text = head + start + made + end + rest.split(end, 1)[1]
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "table", "tests", "drawn", "record", "page", "check"):
        one = sub.add_parser(name)
        one.add_argument("--work", type=Path, required=name in ("run", "table", "tests", "record"))
        one.add_argument("--frozen-by", default="", help="the commit that froze the candidate")
        one.add_argument("--scheme", default=V070)
        one.add_argument("--part", choices=(*PARTS, "tests"), default="screen")
        one.add_argument("--group", choices=("building", "held"), default="building")
        one.add_argument("--workers", type=int, default=3)
        one.add_argument("--which", choices=("lost", "all"), default="lost")
        one.add_argument("--only", default="", help="run only jobs whose options hold this")
    options = parser.parse_args()
    if options.command == "drawn":
        sys.stdout.write(json.dumps(DRAWN, indent=1) + "\n")
    elif options.command == "record":
        record = make_record(options.work, options.frozen_by)
        RECORD.write_text(written(record), encoding="utf-8")
        sys.stdout.write(_table(["Limit", "Building", "Held back"], [
            [row["limit"], row["building"], row["held"]] for row in record["verdict"]["rows"]
        ]))  # fmt: skip
    elif options.command in ("page", "check"):
        record = json.loads(RECORD.read_text(encoding="utf-8"))
        now = PAGE.read_text(encoding="utf-8")
        made = write_page(record, now)
        if options.command == "page":
            PAGE.write_text(made, encoding="utf-8")
        else:
            with tempfile.TemporaryDirectory() as scratch:
                faults = faults_of(record, now, Path(scratch))
            if faults:
                raise SystemExit("\n".join(faults))
            sys.stdout.write("the runs, the tables, the verdict and the page agree\n")
    elif options.command == "run":
        done = run(
            options.work, options.workers, options.part, options.group, options.scheme, options.only
        )
        sys.stdout.write(f"{done} runs made\n")
    elif options.command == "tests":
        run_tests(options.work, options.scheme, options.which, min(options.workers, 2))
        sys.stdout.write(table(options.work, "tests", options.group, options.scheme))
    else:
        sys.stdout.write(table(options.work, options.part, options.group, options.scheme))


if __name__ == "__main__":
    main()
