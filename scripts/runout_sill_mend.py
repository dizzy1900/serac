"""Where a flow meets a rise in the valley floor: causes, mends and harm, on made-up strips.

Writes small files into a work folder; `scripts/runout_sill_mend_report.py` makes
`reports/runout/sill_mend_v<solver version>.json` of them and the tables of
`reports/runout/SILL_MEND.md`. The plan, with every bed, limit and prediction, is
`reports/runout/SILL_MEND_PLAN.md`; it was committed and pushed before this program existed.

**Every bed here is made up. No Langtang arrival or reach is read or used**, no run is made on the
corridor or on an event of the benchmark, and the solver's own files are not changed. A "switch"
changes one rule of the step for the length of a run (`serac.models.runout.solver_mend`); none is
a solver version. It is not r.avaflow. An AI agent wrote this, and no person has reviewed it.

    nice -n 19 python scripts/runout_sill_mend.py run --work DIR [--workers 2] [--only PART]

`run` skips the jobs already in DIR, so it can be stopped and started again. The parts `at`,
`steps` and `handed` need the reference limits of part `ref` in DIR, and `held` needs a frozen
candidate: see `PARTS`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_first_steps as first_steps  # noqa: E402
import runout_l2_evidence as ev  # noqa: E402
import runout_not_before as not_before  # noqa: E402
import runout_not_before_refuted as refuted  # noqa: E402
import runout_sill_core as core  # noqa: E402
import runout_solver_mend as older  # noqa: E402
import test_runout_solver_pools as pools  # noqa: E402

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402

F64 = NDArray[np.float64]
Result = dict[str, Any]
CELLS_M = (60.0, 30.0)
PLACES = (0.0, 0.25, 0.5, 0.75)
"""Where the grid lies: ground and water are moved by this share of a cell."""
REFERENCE_M = 3.75
REFERENCE_CELLS_M = (15.0, 7.5, 3.75, 1.875)
SMOOTH = {"mu": 1e-9, "xi": 1e12}

A, B, C, TWO = "velocity slopes", "slopes at rest", "wide slopes", "two stages"
SOUND = "velocity, at rest, wide, gravity before, two stages"
"""Added after the second agent found that `two stages` is a sound step only with `gravity
before`. Run in the part `sound`, at one place."""
SETTINGS: dict[str, tuple[str, ...]] = {
    "v0.7.0": (),
    "velocity": (A,),
    "at rest": (B,),
    "wide": (C,),
    "velocity, at rest": (A, B),
    "velocity, at rest, wide": (A, B, C),
    "velocity, at rest, wide, two stages": (A, B, C, TWO),
    SOUND: (A, B, C, "gravity before", TWO),
}
"""What is measured as a mend. `v0.7.0` is the solver as it ships, with its compiled step."""
CANDIDATES = tuple(name for name in SETTINGS if name != "v0.7.0")
MEASURED = ("v0.7.0", "velocity, at rest, wide")
"""Settings whose limits are found at four places of the grid. The others at one, in the part
`screen`, which ran first: these were chosen by it (`reports/runout/SILL_MEND.md`, section 5)."""
COARSE_TO = 0.01
"""How closely a limit is found on 60 and 30 m cells; the reference's own is each bed's `to`."""

ONE_AT_A_TIME: tuple[tuple[str, ...], ...] = (
    ("plain",), ("dry 0.001",), ("no cosine",), ("no lift",), ("no toll",), ("toll always",),
    ("no slope part",), ("all slope",), ("no pressure left out",), ("first order",),
    ("no fall gain",), ("no bare step",), ("exact friction", "centred drive"), ("no hold",),
    ("viscosity 0.5",), ("viscosity 0.25",), (A,), (B,), (C,), (TWO,),
)  # fmt: skip
"""Section 3 of the plan: one suspect switched at a time."""
CFLS = (0.45, 0.3, 0.2, 0.1, 0.05)


# -- beds ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Bed:
    """A made-up strip whose water is set by one amount: a depth of release, or for a pass its
    height as a share of the head of the flow."""

    kind: str
    make: Callable[[float], core.Strip]
    base: float
    bracket: tuple[float, float]
    to: float
    """How closely the limit is found, as a share of itself."""
    arrival: tuple[str, float] = ("slab", core.THRESHOLD_M)
    station: int = 0
    """The station whose arrival decides that the flow has crossed."""
    give_up_s: float = core.GIVE_UP_S
    first_surge_s: Callable[[float], float] | None = None
    marks: dict[str, float] = field(default_factory=dict)


def sill_bed(made_of: dict[str, Any], marks: dict[str, float]) -> Bed:
    """A strip of `runout_not_before_refuted.py`, with the depth of its release left open."""
    ground, length, stations = not_before.strip_floor(made_of)

    def make(depth: float) -> core.Strip:
        return core.Strip(
            ground, length + 60.0, not_before.RELEASE_M, depth, 0.0, made_of["mu"],
            made_of["xi"], tuple(stations), marks,
        )  # fmt: skip

    low = made_of["depth"]
    return Bed("sill", make, low, (0.85 * low, 1.15 * low), 0.005, station=1, marks=marks)


def pass_bed(
    block: tuple[float, float, float, float], toe: float, slope: float, beyond: float,
    mu: float = SMOOTH["mu"], xi: float = SMOOTH["xi"], bracket: tuple[float, float] = (0.9, 1.5),
) -> Bed:  # fmt: skip
    """`ae.pass_bed`: a block sent up an even slope to a share of its head, then level ground."""
    low, high, depth, speed = block
    head = depth + speed**2 / (2.0 * GRAVITY)

    def make(share: float) -> core.Strip:
        rise = share * head
        crest = toe + rise / slope
        return core.Strip(
            lambda x: np.clip((x - toe) * slope, 0.0, rise), crest + beyond + 600.0,
            (low, high), depth, speed, mu, xi, (crest + beyond,), {"toe": toe, "crest": crest},
        )  # fmt: skip

    def first_surge_s(share: float) -> float:
        """Twice the time the block's own speed needs from its front to the station."""
        return 2.0 * (toe + share * head / slope + beyond - high) / speed

    return Bed("pass", make, 1.0, bracket, 0.003, give_up_s=400.0, first_surge_s=first_surge_s)


def pool_bed(height: float, wavelength: float, fall: float = pools.FALL, mu: float = 0.03,
             xi: float = 800.0) -> Bed:  # fmt: skip
    """A wavy floor of `tests/unit/models/test_runout_solver_pools.py`, along the grid."""

    def ground(s: F64) -> F64:
        return np.asarray(
            (pools.LENGTH_M - s) * fall + height * np.sin(2.0 * math.pi * s / wavelength)
        )

    def make(depth: float) -> core.Strip:
        return core.Strip(
            ground, pools.LENGTH_M, pools.RELEASE_M, depth, 0.0, mu, xi, (pools.STATION_M,)
        )

    marks = {f"{x:g} m": float(x) for x in np.arange(1000.0, 3100.0, 300.0)}
    return Bed(
        "pools", make, pools.DEPTH_M, (0.6 * pools.DEPTH_M, 1.5 * pools.DEPTH_M), 0.01,
        arrival=("beyond", pools.FRONT_M), marks=marks,
    )  # fmt: skip


def _climb(name: str) -> Bed:
    low, high, depth, speed, toe, slope, beyond = ae.CLIMBS[name]
    return pass_bed((low, high, depth, speed), toe, slope, beyond)


_SILL_MARKS = {
    "500 m before the foot": not_before.HEAD_M + 1000.0,
    "foot": not_before.HEAD_M + 1500.0,
    "crest": not_before.HEAD_M + 1650.0,
}


def beds() -> dict[str, Bed]:
    made = refuted.BEDS
    return {
        "P1": _climb("even 10%"),
        "P2": _climb("even 20%"),
        "P3": _climb("run-up"),
        "P4": pass_bed((600.0, 1500.0, 10.0, 40.0), 1800.0, 0.2, 1000.0, 0.05, 1000.0, (0.2, 0.9)),
        "S1": sill_bed(made["sill of 7 m, fall 0.5 %, depth 34.4 m"], _SILL_MARKS),
        "S2": sill_bed(made["sill of 10 m, fall 2 %, depth 46.4 m"], _SILL_MARKS),
        "S3": sill_bed(made["drawn shapes, sill of 13 m, depth 75.3 m"], {}),
        "S4": sill_bed(made["drawn shapes, sill of 12 m, depth 59.7 m"], {}),
        "W1": pool_bed(4.0, 560.0),
        "W2": pool_bed(3.0, 400.0),
        "W3": pool_bed(2.0, 250.0),
    }


BED_NAMES = ("P1", "P2", "P3", "P4", "S1", "S2", "S3", "S4", "W1", "W2", "W3")
USED = tuple(name for name in BED_NAMES if name != "P4")
"""P4 has a reference and nothing more: its flow does not reach the station over any pass."""
HELD_SEED = 2027010103


def held_back() -> dict[str, dict[str, Any]]:
    """The held-back beds of section 2 of the plan, drawn from its ranges with its seed."""
    rng = np.random.default_rng(HELD_SEED)
    drawn: dict[str, dict[str, Any]] = {}
    for n in range(1, 7):
        fall = float(rng.uniform(0.005, 0.03))
        drawn[f"HS{n}"] = {
            "kind": "sill", "fall": round(fall, 4), "mu": round(fall * rng.uniform(1.5, 3.0), 4),
            "xi": round(float(rng.uniform(800.0, 1500.0)), 0),
            "rise": round(float(rng.uniform(5.0, 15.0)), 1),
            "climb": round(float(rng.uniform(60.0, 300.0)), 0),
            "crest": round(float(rng.uniform(30.0, 240.0)), 0),
            "back": round(float(rng.uniform(1000.0, 2000.0)), 0),
        }  # fmt: skip
    for n in range(1, 5):
        drawn[f"HP{n}"] = {
            "kind": "pass", "slope": round(float(rng.uniform(0.08, 0.25)), 3),
            "depth": round(float(rng.uniform(4.0, 8.0)), 1),
            "speed": round(float(rng.uniform(25.0, 45.0)), 0),
        }  # fmt: skip
    for n in range(1, 5):
        fall = float(rng.uniform(0.03, 0.05))
        height, wavelength = float(rng.uniform(2.0, 5.0)), float(rng.uniform(200.0, 600.0))
        # every bed has hollows: the wave is steeper than the fall somewhere
        height = max(height, 1.05 * fall * wavelength / (2.0 * math.pi))
        drawn[f"HW{n}"] = {
            "kind": "pools", "fall": round(fall, 4), "mu": round(fall * rng.uniform(0.6, 0.9), 4),
            "xi": round(float(rng.uniform(600.0, 1000.0)), 0), "height": round(height, 2),
            "wavelength": round(wavelength, 0),
        }  # fmt: skip
    return drawn


def held_bed(of: dict[str, Any]) -> Bed:
    if of["kind"] == "pass":
        return pass_bed((600.0, 1500.0, of["depth"], of["speed"]), 1800.0, of["slope"], 1000.0)
    if of["kind"] == "pools":
        return pool_bed(of["height"], of["wavelength"], of["fall"], of["mu"], of["xi"])
    head, fall, back, rise = not_before.HEAD_M, of["fall"], of["back"], of["rise"]
    x, z = head + back + of["climb"], -fall * back + rise
    points = [(0.0, fall * head), (head + back, -fall * back), (x, z), (x + of["crest"], z)]
    end = x + of["crest"]
    points += [(end + 240.0, z - 9.0), (end + 1140.0, z - 9.0 - fall * 900.0)]
    made = {"points": points, "stations": [end, end + 240.0], "mu": of["mu"], "xi": of["xi"],
            "depth": 40.0}  # fmt: skip
    marks = {"foot": head + back, "crest": x}
    bed = sill_bed(made, marks)
    return Bed("sill", bed.make, 40.0, (10.0, 90.0), 0.005, station=1, marks=marks)


def bed_of(name: str) -> Bed:
    return held_bed(held_back()[name]) if name.startswith("H") else beds()[name]


# -- runs ------------------------------------------------------------------------------------------


def run_at(
    bed: str, amount: float, scheme: str, dx: float, place: float = 0.0,
    switches: list[str] | None = None, cfl: float | None = None, depth: float | None = None,
    to_the_end: bool = False, rule: str = "mean", give_up_s: float | None = None,
) -> Result:  # fmt: skip
    """Arrivals at the stations of a bed with a set amount of water, or a set height of the pass."""
    this = bed_of(bed)
    strip = this.make(amount)
    options: dict[str, Any] = {}
    if scheme == "solver":
        options = {"switches": tuple(switches or ()), "cfl": 0.45 if cfl is None else cfl}
    elif cfl is not None:
        options = {"cfl": cfl}
    arrival = this.arrival if depth is None else (this.arrival[0], depth)
    found = core.run_strip(
        strip, scheme, dx, place * dx, rule=rule, arrival=arrival,
        marks=tuple(this.marks.values()) if this.kind == "pools" else (),
        t_end=this.give_up_s if give_up_s is None else give_up_s, to_the_end=to_the_end,
        beyond=strip.marks.get("crest"), **options,
    )  # fmt: skip
    if this.first_surge_s is not None:
        found["first_surge_s"] = this.first_surge_s(amount)
    found["decides"] = this.station
    return found


def run_limit(
    bed: str, scheme: str, dx: float, place: float = 0.0, switches: list[str] | None = None,
    cfl: float | None = None, surge: str = "any", to: float | None = None,
    between: list[float] | None = None,
) -> Result:  # fmt: skip
    """The amount at which the flow only just arrives, by halving (`core.halved`), to `to` of
    itself, starting `between` two amounts; both default to the bed's own.

    For a pass the amount is its height as a share of the head, and the limit is the greatest
    share that is still crossed: `surge` `first` counts only an arrival within the first surge.
    """
    this = bed_of(bed)
    is_pass = this.kind == "pass"
    times: dict[float, float | None] = {}

    def arrives(amount: float) -> bool:
        real = 2.5 - amount if is_pass else amount
        give_up = this.give_up_s
        if surge == "first" and this.first_surge_s is not None:
            give_up = this.first_surge_s(real)
        found = run_at(bed, real, scheme, dx, place, switches, cfl, give_up_s=give_up)
        times[real] = found["arrival_s"][this.station]
        return times[real] is not None

    low, high = this.bracket if between is None else between
    if is_pass:
        low, high = 2.5 - high, 2.5 - low
    found = core.halved(arrives, low, high, this.to if to is None else to, grow=1.15)
    tried = [(2.5 - a if is_pass else a, yes) for a, yes in found["tried"]]
    out: Result = {"tried": [(round(a, 5), yes, times[a]) for a, yes in tried]}
    if found["limit"] is None:
        return out | {"limit": None, "why": found["why"]}
    limit, below = found["limit"], found["below"]
    if is_pass:
        limit, below = 2.5 - limit, 2.5 - below
    return out | {"limit": limit, "does_not_arrive_at": below}


def run_handed(
    bed: str, amount: float, dx: float, moment: list[Any], scheme: str = "solver",
    switches: list[str] | None = None, beyond: bool = False,
) -> Result:  # fmt: skip
    """The fine reference up to a moment, then `scheme` on coarse cells from its state.

    `moment` is `["time", seconds]` or `["front", name of a mark]`. Times count from the release.
    With `beyond` the volume that lies beyond the crest at the end is given too.
    """
    this = bed_of(bed)
    strip = this.make(amount)
    kind, value = moment
    where = (kind, float(strip.marks[value]) if kind == "front" else float(value))
    state = core.reference_state(strip, REFERENCE_M, where, this.give_up_s)
    if state is None:
        return {"moment_s": None}
    t0, h, q = state
    options = {"switches": tuple(switches or ())} if scheme == "solver" else {}
    found = core.run_strip(
        strip, scheme, dx, arrival=this.arrival, start=core.coarsened(h, q, REFERENCE_M, dx),
        t_end=this.give_up_s - t0, to_the_end=True,
        beyond=strip.marks.get("crest") if beyond else None, **options,
    )  # fmt: skip
    found["arrival_s"] = [None if each is None else each + t0 for each in found["arrival_s"]]
    return found | {"moment_s": t0}


# -- exact values: section 4 of the plan -----------------------------------------------------------

POOL_M, OVER_CREST_M, SILL_M = 3000.0, 4.0, 7.0
CRITICAL_WINDOW_S = (200.0, 400.0)


def _sill_ground(shape: str) -> Callable[[F64], F64]:
    foot = POOL_M

    def ground(x: F64) -> F64:
        if shape == "step":
            up = np.where(x >= foot + 150.0, SILL_M, 0.0)
        elif shape == "hump":
            inside = (x > foot) & (x < foot + 510.0)
            return np.asarray(
                np.where(inside, 0.5 * SILL_M * (1.0 - np.cos(2.0 * np.pi * (x - foot) / 510.0)), 0)
            )
        else:
            up = np.clip((x - foot) / 150.0, 0.0, 1.0) * SILL_M
        return np.asarray(up - np.clip((x - foot - 270.0) / 240.0, 0.0, 1.0) * 9.0 * (up > 0))

    return ground


def run_critical(shape: str, scheme: str, dx: float, switches: list[str] | None = None) -> Result:
    """A pool at rest 4 m above a sill, no friction: the discharge over the crest against
    `sqrt(g) (2 E / 3)^(3/2)`, `E` being the head above the crest 200 m before the rise.

    The pool falls slowly, so the flow is steady only nearly: discharge and head are means over
    the same 200 s, and the head is read 20 s of wave travel upstream.
    """
    ground = _sill_ground(shape)
    length = POOL_M + 1200.0
    strip = core.Strip(ground, length, (0.0, POOL_M), 0.0, 0.0, SMOOTH["mu"], SMOOTH["xi"], ())
    x, bed, _, _ = core.cells(strip, dx)
    top = SILL_M
    h0 = np.where(x < POOL_M, np.maximum(top + OVER_CREST_M - bed, 0.0), 0.0)
    crest_x = POOL_M + (255.0 if shape == "hump" else 210.0)
    section = int(np.searchsorted(x, POOL_M - 200.0))
    over = x > crest_x
    trace: list[tuple[float, float, float]] = []

    def see(t: float, h: F64, q: F64) -> bool:
        if t >= CRITICAL_WINDOW_S[0]:
            speed = q[section] / max(h[section], 1e-9)
            head = h[section] + bed[section] - top + speed**2 / (2.0 * GRAVITY)
            trace.append((t, float(h[over].sum() * dx), head))
        return t >= CRITICAL_WINDOW_S[1]

    if scheme == "solver":
        core.run_solver(bed, h0, 0.0 * h0, dx, SMOOTH["mu"], SMOOTH["xi"], see,
                        switches=tuple(switches or ()),
                        t_end=CRITICAL_WINDOW_S[1] + 10.0)  # fmt: skip
    else:
        core.run_reference(bed, h0, 0.0 * h0, dx, SMOOTH["mu"], SMOOTH["xi"], see,
                           t_end=CRITICAL_WINDOW_S[1] + 10.0)  # fmt: skip
    t, volume, head = np.array(trace).T
    discharge = float((volume[-1] - volume[0]) / (t[-1] - t[0]))
    mean_head = float(np.trapezoid(head, t) / (t[-1] - t[0]))
    exact = math.sqrt(GRAVITY) * (2.0 * mean_head / 3.0) ** 1.5
    return {"discharge_m2_s": discharge, "head_m": mean_head, "exact_m2_s": exact,
            "over_exact": discharge / exact}  # fmt: skip


def run_climb(scheme: str, dx: float, switches: list[str] | None = None) -> Result:
    """A long sheet sent up an even slope of 10 % to half its head, no friction: depth and speed
    on the level top, where the flow is steady, against `h + u^2 / 2g = E - rise` at the same
    discharge. The solver runs with `cos(theta) = 1`, the equations of the formula."""
    depth, speed, toe, slope = 5.0, 40.0, 1800.0, 0.1
    rise = 0.5 * (depth + speed**2 / (2.0 * GRAVITY))
    crest = toe + rise / slope
    strip = core.Strip(
        lambda x: np.clip((x - toe) * slope, 0.0, rise), crest + 1500.0, (300.0, 1700.0), depth,
        speed, SMOOTH["mu"], SMOOTH["xi"], (),
    )  # fmt: skip
    x, bed, h0, q0 = core.cells(strip, dx)
    at = int(np.searchsorted(x, crest + 300.0))
    trace: list[tuple[float, float, float]] = []

    def see(t: float, h: F64, q: F64) -> bool:
        trace.append((t, float(h[at]), float(q[at])))
        return t >= 60.0

    if scheme == "solver":
        core.run_solver(bed, h0, q0, dx, SMOOTH["mu"], SMOOTH["xi"], see,
                        switches=("no cosine", *(switches or ())), t_end=61.0)  # fmt: skip
    else:
        core.run_reference(bed, h0, q0, dx, SMOOTH["mu"], SMOOTH["xi"], see, t_end=61.0)
    t, h, q = np.array(trace).T
    wet = np.flatnonzero(h > 1.0)
    first, last = t[wet[0]], t[wet[-1]]
    middle = (t > first + (last - first) / 3.0) & (t < first + 2.0 * (last - first) / 3.0)
    energy, flow = depth + speed**2 / (2.0 * GRAVITY) - rise, depth * speed
    low, high = 1e-3, (flow**2 / GRAVITY) ** (1.0 / 3.0)  # the shooting root lies below critical
    for _ in range(80):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if mid + flow**2 / (2 * GRAVITY * mid**2) > energy else (low, mid)
    return {
        "depth_m": float(np.median(h[middle])), "exact_depth_m": high,
        "speed_m_s": float(np.median(q[middle] / h[middle])), "exact_speed_m_s": flow / high,
        "discharge_m2_s": float(np.median(q[middle])), "exact_discharge_m2_s": flow,
    }  # fmt: skip


TIP_DEPTHS_M = (0.1, 0.5, 1.0)


def run_tip(scheme: str, dx: float, slope: float, switches: list[str] | None = None,
            cosine: bool = True) -> Result:  # fmt: skip
    """How high water of a given depth climbs: a block sent up an endless even slope, no friction.

    On an even slope the equations are those of a level floor seen from a frame that is slowed by
    the pull along the slope, so the front of the block is the fan of a dam break that is carried
    along. Water `d` deep is found at most `(u + 2 c - 3 sqrt(g d))^2 / 2g` above the front of the
    block at the start, with `c = sqrt(g h)`; that holds until the fans of front and rear meet,
    which is later than the highest moment here. The solver's equations weigh `g` by
    `cos(theta)`, so its own exact value is the same with `g cos(theta)`; with `cosine` false the
    solver runs with `cos(theta) = 1`. Heights are given as shares of the head `h + u^2 / 2g`.
    """
    depth, speed, low, high = 5.0, 40.0, 600.0, 1500.0
    head = depth + speed**2 / (2.0 * GRAVITY)
    strip = core.Strip(lambda x: slope * x, 3900.0, (low, high), depth, speed, SMOOTH["mu"],
                       SMOOTH["xi"], ())  # fmt: skip
    x, bed, h0, q0 = core.cells(strip, dx)
    reached = dict.fromkeys(TIP_DEPTHS_M, -math.inf)
    t_end = 1.3 * (speed + 2.0 * math.sqrt(GRAVITY * depth)) / (GRAVITY * slope)

    def see(t: float, h: F64, q: F64) -> bool:
        for d in TIP_DEPTHS_M:
            deep = np.flatnonzero(h >= d)
            if deep.size:
                reached[d] = max(reached[d], float(x[deep[-1]]))
        return t >= t_end

    if scheme == "solver":
        names = (*(() if cosine else ("no cosine",)), *(switches or ()))
        core.run_solver(bed, h0, q0, dx, SMOOTH["mu"], SMOOTH["xi"], see, switches=names,
                        t_end=t_end + 1.0)  # fmt: skip
    else:
        core.run_reference(bed, h0, q0, dx, SMOOTH["mu"], SMOOTH["xi"], see, t_end=t_end + 1.0)

    def exact(d: float, weight: float) -> float:
        g = GRAVITY * weight
        return float((speed + 2.0 * math.sqrt(g * depth) - 3.0 * math.sqrt(g * d)) ** 2 / (2 * g))

    cos_theta = 1.0 / math.sqrt(1.0 + slope**2)
    return {
        "share_reached": {f"{d:g}": slope * (reached[d] - high) / head for d in TIP_DEPTHS_M},
        "exact_share": {f"{d:g}": exact(d, 1.0) / head for d in TIP_DEPTHS_M},
        "exact_share_with_cosine": {f"{d:g}": exact(d, cos_theta) / head for d in TIP_DEPTHS_M},
        "half_a_cell_is_a_share_of": 0.5 * dx * slope / head,
    }


def run_stop(scheme: str, dx: float, switches: list[str] | None = None) -> Result:
    """A long sheet sent up an even slope of 10 % with Coulomb friction alone (`mu` 0.15): the
    speed of its middle after 10 s and when it stops, against `u - a t`. In the reference `a` is
    `g (slope + mu)`; in the solver `g cos(theta) (slope + mu)`."""
    depth, speed, slope, mu = 5.0, 30.0, 0.1, 0.15
    strip = core.Strip(lambda x: x * slope, 6000.0, (600.0, 4200.0), depth, speed, mu, 1e12, ())
    x, bed, h0, q0 = core.cells(strip, dx)
    at = int(np.searchsorted(x, 2400.0))
    trace: list[tuple[float, float]] = []

    def see(t: float, h: F64, q: F64) -> bool:
        trace.append((t, float(q[at] / max(h[at], 1e-9))))
        return t >= 25.0

    if scheme == "solver":
        core.run_solver(bed, h0, q0, dx, mu, 1e12, see, switches=tuple(switches or ()), t_end=26.0)
        pull = GRAVITY * (slope + mu) / math.sqrt(1.0 + slope**2)
    else:
        core.run_reference(bed, h0, q0, dx, mu, 1e12, see, t_end=26.0)
        pull = GRAVITY * (slope + mu)
    t, u = np.array(trace).T
    stopped = t[np.flatnonzero(u <= 1e-9)]
    return {
        "speed_after_8_s": float(np.interp(8.0, t, u)), "exact_speed_after_8_s": speed - 8 * pull,
        "stops_s": float(stopped[0]) if stopped.size else None, "exact_stops_s": speed / pull,
    }  # fmt: skip


def run_wedge(scheme: str, dx: float, share: float = 0.8, switches: list[str] | None = None,
              bed: str = "S1", hours: float = 6000.0 / 3600.0) -> Result:  # fmt: skip
    """Material at rest behind a sill, its surface falling by `share` of `mu` to the crest. What
    rests must pass nothing: the volume beyond the start of the crest is zero for ever."""
    this = beds()[bed]
    strip = this.make(this.base)
    x, ground, _, _ = core.cells(strip, dx)
    crest = this.marks["crest"]
    surface = float(strip.ground(np.array([crest + 30.0]))[0]) + share * strip.mu * (crest - x)
    h0 = np.where(x < crest, np.maximum(surface - ground, 0.0), 0.0)
    beyond = x > crest + 30.0
    seen = {"speed": 0.0, "over": 0.0, "first": math.nan}

    def see(t: float, h: F64, q: F64) -> bool:
        seen["speed"] = max(seen["speed"], float(np.abs(q / np.maximum(h, 0.02)).max()))
        seen["over"] = float(h[beyond].sum() * dx)
        if seen["over"] > 3.0 and math.isnan(seen["first"]):
            seen["first"] = t
        return False

    run = core.run_solver if scheme == "solver" else core.run_reference
    options = {"switches": tuple(switches or ())} if scheme == "solver" else {}
    run(ground, h0, 0.0 * h0, dx, strip.mu, strip.xi, see, t_end=3600.0 * hours, **options)
    return {
        "over_the_crest_m2": seen["over"], "fastest_m_s": seen["speed"],
        "3_m2_over_after_s": None if math.isnan(seen["first"]) else seen["first"],
        "held_m2": float(h0.sum() * dx),
    }  # fmt: skip


def run_frictionless_energy(bed: str, dx: float, cfl: float, switches: list[str] | None = None,
                            seconds: float = 300.0) -> Result:  # fmt: skip
    """The twin of a wavy floor without friction: total energy at the end over that at the start.
    It can fall, in a bore. It cannot rise."""
    this = beds()[bed]
    made = this.make(this.base)
    strip = core.Strip(made.ground, made.length, made.release, made.depth, 0.0, SMOOTH["mu"],
                       SMOOTH["xi"], made.stations)  # fmt: skip
    _, ground, h0, q0 = core.cells(strip, dx)
    floor = float(ground.min())
    seen = {"most": 0.0, "last": 0.0}

    def energy(h: F64, q: F64) -> float:
        kinetic = 0.5 * q * q / np.maximum(h, 1e-9) * (h > 0.02)
        return float((kinetic + GRAVITY * h * (ground - floor + 0.5 * h)).sum())

    start = energy(h0, q0)

    def see(t: float, h: F64, q: F64) -> bool:
        seen["last"] = energy(h, q) / start
        seen["most"] = max(seen["most"], seen["last"])
        return False

    core.run_solver(ground, h0, q0, dx, SMOOTH["mu"], SMOOTH["xi"], see,
                    switches=tuple(switches or ()), cfl=cfl, t_end=seconds)  # fmt: skip
    return {"energy_at_the_end": seen["last"], "greatest_energy": seen["most"]}


# -- harm: runs of the earlier studies, with the switches of this one ------------------------------


def run_valley(name: str, dx: float, switches: list[str]) -> Result:
    found = first_steps.run_valley(name, dx, "solver", 0.45, switches)
    return {"arrival_s": found["arrival_s"][:3], "steps": found["steps"]}


def run_flight(name: str, dx: float, scheme: str, switches: list[str], place: float) -> Result:
    found: Result = older.run_flight(name, dx, scheme, switches, "mean", place)
    return found


JOBS: dict[str, Callable[..., Result]] = {
    "at": run_at,
    "limit": run_limit,
    "handed": run_handed,
    "critical": run_critical,
    "climb": run_climb,
    "tip": run_tip,
    "stop": run_stop,
    "wedge": run_wedge,
    "energy": run_frictionless_energy,
    "valley": run_valley,
    "rest": first_steps.run_rest,
    "trap": older.run_trap,
    "flight": run_flight,
    "time": first_steps.run_time,
}
Job = tuple[str, str, str]


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def key_of(this: Job) -> str:
    return hashlib.sha256(f"{this[1]} {this[2]}".encode()).hexdigest()[:20]


RUNS = "runs.jsonl"
_SEEN: dict[Path, tuple[int, dict[str, Result]]] = {}


def every_run(work: Path) -> dict[str, Result]:
    """Every record of the work folder by its key; the last of a key counts."""
    path = work / RUNS
    if not path.exists():
        return {}
    size = path.stat().st_size
    if _SEEN.get(path, (-1, {}))[0] != size:
        found: dict[str, Result] = {}
        with path.open(encoding="utf-8") as lines:
            for line in lines:
                record = json.loads(line)
                found[record["key"]] = record
        _SEEN[path] = (size, found)
    return _SEEN[path][1]


def stored(work: Path, this: Job) -> Result | None:
    record = every_run(work).get(key_of(this))
    return None if record is None else record["result"]


def reference_limit(work: Path, bed: str, surge: str = "any") -> float | None:
    """The limit of the independent scheme on 3.75 m cells, if part `ref` has found it."""
    found = stored(work, job("ref", "limit", bed=bed, scheme="reference", dx=REFERENCE_M,
                             surge=surge))  # fmt: skip
    return None if found is None else found.get("limit")


# -- the parts -------------------------------------------------------------------------------------

AMOUNTS = (0.95, 1.05, 1.10, 1.25)
PASS_STEPS = (0.05, -0.05, -0.10, -0.25)
"""For a pass the same four, as steps of the share: above the limit nothing should arrive."""


def amounts(work: Path, bed: str) -> list[tuple[str, float]]:
    """The fixed amounts of section 3 of the plan, from the reference's limit."""
    limit = reference_limit(work, bed)
    if limit is None:
        return []
    if bed_of(bed).kind == "pass":
        return [(f"{step:+.2f}", round(limit + step, 4)) for step in PASS_STEPS]
    return [(f"{factor:.2f}", round(limit * factor, 4)) for factor in AMOUNTS]


def surges(bed: str) -> tuple[str, ...]:
    return ("first", "any") if bed_of(bed).kind == "pass" else ("any",)


def ref(work: Path, names: tuple[str, ...] = BED_NAMES) -> Iterator[Job]:
    for bed in names:
        for surge in surges(bed):
            for dx in REFERENCE_CELLS_M:
                yield job("ref", "limit", bed=bed, scheme="reference", dx=dx, surge=surge)
            for dx in (60.0, 30.0):  # the cells, and not this scheme?
                yield job("ref", "limit", bed=bed, scheme="reference", dx=dx, surge=surge,
                          to=COARSE_TO)  # fmt: skip
            for dx in (15.0, 7.5, *((REFERENCE_M,) if bed_of(bed).kind == "pass" else ())):
                yield job("ref", "limit", bed=bed, scheme="solver", dx=dx, surge=surge,
                          to=COARSE_TO)  # fmt: skip


def exact(work: Path) -> Iterator[Job]:
    for scheme in ("reference", "solver"):
        for dx in (60.0, 30.0, 15.0, 7.5, 3.75):
            for shape in ("sill", "step", "hump"):
                yield job("exact", "critical", shape=shape, scheme=scheme, dx=dx)
            yield job("exact", "climb", scheme=scheme, dx=dx)
            yield job("exact", "stop", scheme=scheme, dx=dx)
            if dx > 3.75 or scheme == "reference":
                for share in (0.8, 0.5):
                    yield job("exact", "wedge", scheme=scheme, dx=dx, share=share)
    for names in (SETTINGS[name] for name in MEASURED[1:]):
        for dx in CELLS_M:
            for shape in ("sill", "step", "hump"):
                yield job("exact", "critical", shape=shape, scheme="solver", dx=dx,
                          switches=list(names))  # fmt: skip
            yield job("exact", "climb", scheme="solver", dx=dx, switches=list(names))
            yield job("exact", "stop", scheme="solver", dx=dx, switches=list(names))
            yield job("exact", "wedge", scheme="solver", dx=dx, share=0.8, switches=list(names))


def tip(work: Path) -> Iterator[Job]:
    """The exact climb of water of a given depth, added after the plan (section 4, check 2)."""
    for slope in (0.2, 0.1):
        for dx in (60.0, 30.0, 15.0, 7.5, 3.75):
            yield job("tip", "tip", scheme="reference", dx=dx, slope=slope)
            for cosine in (True, False):
                yield job("tip", "tip", scheme="solver", dx=dx, slope=slope, cosine=cosine)
        for name in MEASURED[1:]:
            for dx in CELLS_M:
                yield job("tip", "tip", scheme="solver", dx=dx, slope=slope,
                          switches=list(SETTINGS[name]))  # fmt: skip


def cause(work: Path) -> Iterator[Job]:
    """One suspect at a time, at one place of the grid, at amounts near the reference's limit.

    A run on a pass or a sill goes on after the arrival, a sill for 1,500 s, so that the most
    that stood at the station is seen. A run on a wavy floor ends when it arrives."""
    for bed in ("P2", "S1", "W2"):
        kind = bed_of(bed).kind
        more: dict[str, Any] = {"to_the_end": True} if kind != "pools" else {}
        if kind == "sill":
            more["give_up_s"] = 1500.0
        for label, amount in amounts(work, bed):
            if label not in ("1.05", "1.25", "+0.05", "-0.05"):
                continue
            yield job("cause", "at", bed=bed, amount=amount, scheme="reference", dx=REFERENCE_M,
                      **more)  # fmt: skip
            for dx in CELLS_M:
                yield job("cause", "at", bed=bed, amount=amount, scheme="reference", dx=dx, **more)
                yield job("cause", "at", bed=bed, amount=amount, scheme="solver", dx=dx, **more)
                for names in ONE_AT_A_TIME:
                    yield job("cause", "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                              switches=list(names), **more)  # fmt: skip
                for rule in ("centre", "top"):
                    yield job("cause", "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                              rule=rule, **more)  # fmt: skip
                for cfl in (0.2, 0.1):
                    yield job("cause", "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                              cfl=cfl, **more)  # fmt: skip
                for depth in (0.1, 1.0):
                    for scheme, at in (("solver", dx), ("reference", REFERENCE_M)):
                        yield job("cause", "at", bed=bed, amount=amount, scheme=scheme, dx=at,
                                  depth=depth, **more)  # fmt: skip
    for bed in ("W1", "W2"):
        for dx in CELLS_M:
            for cfl in (0.45, 0.1):
                for names in ((), (TWO,)):
                    yield job("cause", "energy", bed=bed, dx=dx, cfl=cfl, switches=list(names))


MOMENTS: dict[str, tuple[list[Any], ...]] = {
    "sill": (["time", 5.0], ["time", 10.0], ["time", 20.0], ["time", 30.0], ["time", 45.0],
             ["front", "500 m before the foot"], ["front", "foot"], ["front", "crest"]),
    "pass": (["time", 5.0], ["front", "toe"], ["front", "crest"], ["time", 30.0], ["time", 40.0],
             ["time", 50.0], ["time", 60.0]),
}  # fmt: skip


def handed(work: Path) -> Iterator[Job]:
    for bed in ("P2", "S1"):
        kind = bed_of(bed).kind
        for label, amount in amounts(work, bed):
            if label not in ("1.05", "-0.05", "+0.05"):
                continue
            for dx in CELLS_M:
                for moment in MOMENTS[kind]:
                    for scheme in ("solver", "reference"):
                        more = {"beyond": True} if kind == "pass" else {}
                        yield job("handed", "handed", bed=bed, amount=amount, dx=dx,
                                  moment=moment, scheme=scheme, **more)  # fmt: skip


def around(work: Path, bed: str, surge: str) -> list[float] | None:
    """Where the search for a limit on coarse cells starts: 15 % either side of the reference's,
    or for a pass 0.15 of a share."""
    limit = reference_limit(work, bed, surge)
    if limit is None:
        return None
    if bed_of(bed).kind == "pass":
        return [round(limit - 0.15, 4), round(limit + 0.15, 4)]
    return [round(0.85 * limit, 4), round(1.15 * limit, 4)]


def limits(work: Path, names: tuple[str, ...], settings: tuple[str, ...],
           places: tuple[float, ...], part: str) -> Iterator[Job]:  # fmt: skip
    for bed in names:
        for surge in surges(bed):
            between = around(work, bed, surge)
            if between is None:
                continue
            for dx in CELLS_M:
                for name in settings:
                    for place in places:
                        yield job(part, "limit", bed=bed, scheme="solver", dx=dx, place=place,
                                  switches=list(SETTINGS[name]), surge=surge, to=COARSE_TO,
                                  between=between)  # fmt: skip


SCREENED = tuple(name for name in SETTINGS if name not in ("wide", SOUND))


def screen(work: Path) -> Iterator[Job]:
    """The limit of every setting but one at 60 and 30 m, with the grid at one place."""
    yield from limits(work, USED, SCREENED, PLACES[:1], "screen")


def sound(work: Path) -> Iterator[Job]:
    """After the review: two stages a step with gravity read before the fluxes, alone on S1 and
    on top of the measured setting, with the grid at one place; 30 m cells on S1 and W2 only."""
    for names in (["gravity before"], ["gravity before", TWO]):
        wanted = [value for label, value in amounts(work, "S1") if label == "1.05"]
        for amount in wanted:
            for dx in CELLS_M:
                yield job("sound", "at", bed="S1", amount=amount, scheme="solver", dx=dx,
                          switches=names, to_the_end=True, give_up_s=1500.0)  # fmt: skip
    for this in limits(work, USED, (SOUND,), PLACES[:1], "sound"):
        options = json.loads(this[2])
        if options["dx"] == 60.0 or options["bed"] in ("S1", "W2"):
            yield this


def mend(work: Path) -> Iterator[Job]:
    """The limits of the settings of `MEASURED` with the grid at the other three places."""
    yield from limits(work, USED, MEASURED, PLACES[1:], "mend")


def at(work: Path, names: tuple[str, ...] = USED, places: tuple[float, ...] = PLACES,
       part: str = "at") -> Iterator[Job]:  # fmt: skip
    """Arrivals just beyond the reference's limit, the settings of `MEASURED`."""
    for bed in names:
        for label, amount in amounts(work, bed):
            if label not in ("1.05", "1.10", "-0.05", "-0.10", "+0.05"):
                continue
            yield job(part, "at", bed=bed, amount=amount, scheme="reference", dx=REFERENCE_M)
            for dx in CELLS_M:
                for place in places:
                    for name in MEASURED:
                        yield job(part, "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                                  place=place, switches=list(SETTINGS[name]))  # fmt: skip


def far(work: Path) -> Iterator[Job]:
    """Harm 6 of the plan: far from the limit, at 1.25 times the reference's depth and on a pass
    at half the head, the settings of `MEASURED` at four places."""
    for bed in USED:
        if bed_of(bed).kind == "pass":
            amount = 0.5
        else:
            wanted = [value for label, value in amounts(work, bed) if label == "1.25"]
            if not wanted:  # no reference yet: the part `ref` comes first
                continue
            amount = wanted[0]
        yield job("far", "at", bed=bed, amount=amount, scheme="reference", dx=REFERENCE_M)
        for dx in CELLS_M:
            for place in PLACES:
                for name in MEASURED:
                    yield job("far", "at", bed=bed, amount=amount, scheme="solver", dx=dx,
                              place=place, switches=list(SETTINGS[name]))  # fmt: skip


def steps(work: Path) -> Iterator[Job]:
    """The arrival at 1.10 times the reference's limit under shorter steps."""
    for bed in ("W1", "W2", "W3", "S1"):
        wanted = [amount for label, amount in amounts(work, bed) if label == "1.10"]
        for amount in wanted:
            for dx in CELLS_M:
                for place in PLACES[::2]:
                    for name in MEASURED:
                        for cfl in (0.225, 0.1):
                            yield job("steps", "at", bed=bed, amount=amount, scheme="solver",
                                      dx=dx, place=place, cfl=cfl,
                                      switches=list(SETTINGS[name]))  # fmt: skip


def harm(work: Path) -> Iterator[Job]:
    for switches in (list(SETTINGS[name]) for name in MEASURED):
        for dx in CELLS_M:
            for name in first_steps.VALLEY_NAMES:
                yield job("harm", "valley", name=name, dx=dx, switches=switches)
            for what in ("lake", "sheet at 0.5", "sheet at 0.99", "slab at 0.5"):
                yield job("harm", "rest", what=what, dx=dx, switches=switches)
            for name in older.FLIGHT_NAMES:
                for place in PLACES:
                    yield job("harm", "flight", name=name, dx=dx, scheme="solver",
                              switches=switches, place=place)  # fmt: skip
        for height, slope, mu, offset, count in ev.SLAB_TRAPS:
            yield job("harm", "trap", height=height, slope=slope, mu=mu, offset=offset,
                      slabs=count, switches=switches)  # fmt: skip
        for cells in (60, 200):
            yield job("harm", "time", cells=cells, switches=switches or ["plain"])
    for name in older.FLIGHT_NAMES:
        yield job("harm", "flight", name=name, dx=REFERENCE_M, scheme="reference", switches=[],
                  place=0.0)  # fmt: skip


HELD_NAMES = tuple(held_back())


def held_ref(work: Path) -> Iterator[Job]:
    for bed in HELD_NAMES:
        for surge in surges(bed):
            for dx in (7.5, REFERENCE_M):
                yield job("ref", "limit", bed=bed, scheme="reference", dx=dx, surge=surge)


HELD_PLACES = PLACES[::2]


def held(work: Path) -> Iterator[Job]:
    """The held-back beds: v0.7.0 and the last setting of `MEASURED`, the grid at two places on
    60 m cells and at one on 30 m cells."""
    for this in limits(work, HELD_NAMES, (MEASURED[0], MEASURED[-1]), HELD_PLACES, "held"):
        options = json.loads(this[2])
        if options["dx"] == 60.0 or options["place"] == 0.0:
            yield this


PARTS: dict[str, Callable[[Path], Iterator[Job]]] = {
    "ref": ref, "exact": exact, "cause": cause, "handed": handed, "screen": screen, "mend": mend,
    "at": at, "far": far, "tip": tip, "sound": sound,
    "steps": steps, "harm": harm, "held ref": held_ref, "held": held,
}  # fmt: skip
"""`held ref` and `held` are run only when named with `--only`: the held-back beds come last."""


def every_job(work: Path, only: str | None = None) -> list[Job]:
    found: dict[Job, None] = {}
    for name, part in PARTS.items():
        if (only is None and not name.startswith("held")) or only == name:
            for this in part(work):
                found.setdefault(this)
    return list(found)


def carry_out(this: Job) -> tuple[Job, Result, float]:
    started = time.process_time()
    try:
        result = JOBS[this[1]](**json.loads(this[2]))
    except Exception as error:  # a switch can break a run; that is a result, and it is kept
        result = {"failed": f"{type(error).__name__}: {error}"}
    return this, result, time.process_time() - started


def cost_of(this: Job) -> float:
    options = json.loads(this[2])
    return -float(options.get("dx", 30.0)) + (50.0 if options.get("scheme") == "reference" else 0)


DISK = Path("/System/Volumes/Data")
LEAST_FREE_KB = 5_000_000
"""The machine is shared and short of disk: below this nothing is written, and results wait in
memory until there is room again."""


def room_to_write(work: Path) -> bool:
    where = DISK if DISK.exists() else work
    return shutil.disk_usage(where).free // 1024 > LEAST_FREE_KB


def run(work: Path, workers: int, only: str | None) -> int:
    work.mkdir(parents=True, exist_ok=True)
    waiting = [this for this in every_job(work, only) if stored(work, this) is None]
    waiting.sort(key=cost_of)
    done = 0
    with Pool(workers) as pool:
        for this, result, seconds in pool.imap_unordered(carry_out, waiting):
            record = {
                "part": this[0], "kind": this[1], "options": json.loads(this[2]),
                "result": result, "processor_s": round(seconds, 1),
                "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
            }  # fmt: skip
            while not room_to_write(work):
                time.sleep(30.0)
            with (work / RUNS).open("a", encoding="utf-8") as lines:
                lines.write(json.dumps({"key": key_of(this)} | record) + "\n")
            done += 1
            sys.stdout.write(f"{done}/{len(waiting)} {this[1]} {this[2][:150]} {seconds:.0f} s\n")
            sys.stdout.flush()
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    running = sub.add_parser("run")
    running.add_argument("--work", type=Path, required=True)
    running.add_argument("--workers", type=int, default=2)
    running.add_argument("--only", choices=sorted(PARTS))
    counting = sub.add_parser("count")
    counting.add_argument("--work", type=Path, required=True)
    counting.add_argument("--only", choices=sorted(PARTS))
    options = parser.parse_args()
    if options.command == "count":
        jobs = every_job(options.work, options.only)
        left = sum(stored(options.work, this) is None for this in jobs)
        sys.stdout.write(f"{len(jobs)} jobs, {left} not yet run\n")
        return
    done = run(options.work, options.workers, options.only)
    sys.stdout.write(f"{done} jobs run\n")


if __name__ == "__main__":
    main()
