"""Run solver 0.7.0 on three flows that somebody measured, and write what came out.

    nice -n 19 python scripts/measured_flows_run.py laboratory
    nice -n 19 python scripts/measured_flows_run.py flume
    nice -n 19 python scripts/measured_flows_run.py flume plan      # by the plan's rule of arrival
    nice -n 19 python scripts/measured_flows_run.py flume tradeoff  # not in the plan
    nice -n 19 python scripts/measured_flows_run.py malpasset 60 30     # cell sizes in metres

Plan, committed before this file existed: `reports/runout/MEASURED_FLOWS_PLAN.md`. Each case writes
its own record under `reports/runout/measured_flows/`. The measurements come from
`scripts/measured_flows_fetch.py`; Malpasset's ground is not in the repository (no licence was
found), so that case needs the fetch first.

The solver is used as it ships: `VoellmySolver` with its defaults, and only the settings that a
caller is meant to set (cell size, duration, the depth that counts as dry, the shortest step).
**It is NOT r.avaflow. No Langtang arrival or reach is read or used. Nothing here shows that the
solver is validated.** Written by an AI agent; no person has reviewed it.
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import struct
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from serac.models.runout.params import (  # noqa: E402
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.solver import RunResult, VoellmySolver  # noqa: E402

F64 = NDArray[np.float64]
OUT = REPO / "reports" / "runout" / "measured_flows"
FIXTURES = REPO / "data" / "fixtures" / "measured_flows"
RAW = REPO / "data" / "raw" / "measured_flows"
WATER_MU = 1.0e-6
"""The parameter model refuses zero. This holds a slope of 1 mm in a kilometre."""

Observer = Callable[[float, float, F64, F64, F64], None]


def solve(
    bed: F64,
    mask: NDArray[np.bool_],
    outflow: NDArray[np.bool_],
    depth: F64,
    *,
    dx: float,
    mu: float,
    xi: float,
    seconds: float,
    dry: float,
    min_dt: float = 1.0e-4,
    observer: Observer | None = None,
) -> RunResult:
    """One run of the solver as it ships, never stopped early."""
    volume = float(depth.sum() * dx * dx)
    solver = VoellmySolver(
        bed=bed,
        domain_mask=mask,
        outflow_mask=outflow,
        erodible_depth=np.zeros_like(bed),
        parameters=VoellmyParameters(
            release_volume_m3=volume,
            ice_fraction=0.0,
            release_elevation_band_m=(0.0, 1.0),
            entrainment_coefficient=0.0,
            mu=mu,
            xi_m_s2=xi,
        ),
        settings=SolverSettings(
            resolution_m=dx,
            max_time_s=seconds,
            max_steps=5_000_000,
            dry_depth_m=dry,
            min_dt_s=min_dt,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )
    return solver.run(depth, observers=None if observer is None else [observer])


def run_facts(result: RunResult) -> dict[str, Any]:
    return {
        "steps": result.steps,
        "simulated_s": round(result.time_s, 4),
        "wall_s": round(result.wall_time_s, 1),
        "mass_error_relative": result.flags.mass_error_relative,
        "flags": result.flags.reasons,
    }


def first_lasting(times: F64, values: F64, above: float, lasting: float) -> float | None:
    """The first time from which `values` stays above `above` for `lasting` seconds."""
    over = values > above
    if lasting <= 0.0:
        return float(times[np.argmax(over)]) if over.any() else None
    i = 0
    n = len(times)
    while i < n:
        if not over[i]:
            i += 1
            continue
        j = i
        # the slack is for rounding: 8.535 - 8.485 is a hair less than 0.05
        while j < n and over[j] and times[j] - times[i] < lasting - 1e-9:
            j += 1
        if j < n and over[j]:
            return float(times[i])
        if j >= n:
            return None
        i = j + 1
    return None


def write(name: str, record: dict[str, Any]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    record = {
        "solver": f"serac-swe-voellmy v{SOLVER_VERSION}",
        "not_ravaflow": True,
        "written_by": "an AI agent; no person has reviewed it",
        "plan": "reports/runout/MEASURED_FLOWS_PLAN.md",
        **record,
    }
    (OUT / f"{name}.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {name}.json\n")


# -- W2: laboratory dam break ---------------------------------------------------------------------

LAB_RESERVOIR_M, LAB_DEPTH_M, LAB_LENGTH_M = 1.52, 0.30, 6.0
LAB_MARKS_M = (1.52, 2.52, 3.52, 4.52, 5.52)


def lab_measured() -> dict[str, Any]:
    with (FIXTURES / "vosoughi_2021" / "front_speed_dry_bed.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.reader(fh) if r and not r[0].startswith("#")]
    speeds = [float(v) for v in rows[1][1:]]
    with (FIXTURES / "vosoughi_2021" / "levels_clear_water_dry_bed.csv").open(
        encoding="utf-8"
    ) as fh:
        rows = [r for r in csv.reader(fh) if r and not r[0].startswith("#")]
    times = [float(v) for v in rows[0][1:]]
    places = [float(r[0]) / 100.0 for r in rows[1:]]
    levels = [[float(v) / 100.0 for v in r[1:]] for r in rows[1:]]
    return {"front_speed_m_s": speeds, "times_s": times, "places_m": places, "levels_m": levels}


def lab_run(dx: float, xi: float, scale: float = 1.0, dry: float = 0.001) -> dict[str, Any]:
    """The strip at `scale` times its size. Everything is given back at laboratory size."""
    measured = lab_measured()
    n = round(LAB_LENGTH_M / dx)
    cell = dx * scale
    x = (np.arange(n) + 0.5) * dx
    bed = np.zeros((3, n))
    mask = np.ones((3, n), dtype=bool)
    outflow = np.zeros((3, n), dtype=bool)
    outflow[:, -1] = True
    depth = np.where(x < LAB_RESERVOIR_M, LAB_DEPTH_M * scale, 0.0)[None, :].repeat(3, axis=0)
    columns = [min(int(p / dx), n - 1) for p in measured["places_m"]]
    seen_t: list[float] = []
    seen_h: list[F64] = []
    fronts: dict[float, list[float]] = {0.001: [], 0.002: [], 0.005: []}

    def observe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        row = h[1] / scale
        seen_t.append(t / math.sqrt(scale))
        seen_h.append(row[columns].copy())
        for limit, track in fronts.items():
            wet = np.nonzero(row > limit)[0]
            track.append(float(x[wet[-1]] + dx / 2) if len(wet) else 0.0)

    result = solve(
        bed, mask, outflow, depth, dx=cell, mu=WATER_MU, xi=xi,
        seconds=6.0 * math.sqrt(scale), dry=dry * scale, min_dt=1.0e-6 * math.sqrt(scale),
        observer=observe,
    )  # fmt: skip
    t = np.array(seen_t)
    out: dict[str, Any] = {
        "cell_m": dx, "xi": xi, "scale": scale, "dry_depth_m": dry, **run_facts(result)
    }  # fmt: skip
    for limit, track in fronts.items():
        reach = np.maximum.accumulate(np.array(track))
        crossed = [
            float(t[np.argmax(reach >= m)]) if (reach >= m).any() else None for m in LAB_MARKS_M
        ]
        crossed[0] = 0.0
        speeds = [
            None if a is None or b is None or b <= a else round(1.0 / (b - a), 3)
            for a, b in itertools.pairwise(crossed)
        ]
        out[f"front_speed_m_s_above_{limit * 1000:g}mm"] = speeds
        out[f"front_time_s_above_{limit * 1000:g}mm"] = [
            None if c is None else round(c, 4) for c in crossed
        ]
    series = np.array(seen_h)
    out["levels_m"] = [
        [round(float(np.interp(when, t, series[:, k])), 4) for when in measured["times_s"]]
        for k in range(len(columns))
    ]
    return out


def laboratory() -> None:
    runs = [lab_run(dx, xi) for xi in (1.0e6, 4000.0, 1000.0) for dx in (0.04, 0.02, 0.01)]
    check = [lab_run(0.02, xi, scale=100.0) for xi in (1.0e6, 1000.0)]
    thinner = [lab_run(dx, 1.0e6, dry=dry) for dx in (0.02, 0.01) for dry in (1.0e-4, 1.0e-5)]
    write(
        "laboratory",
        {
            "case": "W2, dam break on a dry level bed (Vosoughi et al. 2021), CC BY 4.0",
            "measured": lab_measured(),
            "ritter_front_m_s": round(2.0 * math.sqrt(9.80665 * LAB_DEPTH_M), 3),
            "runs": runs,
            "scale_check_100_times_larger": check,
            "not_in_the_plan_thinner_dry_depth": thinner,
        },
    )


# -- D1: the USGS flume ---------------------------------------------------------------------------

STEEP, FLAT = math.radians(31.0), math.radians(3.0)
EVEN_M, ARC_M = 78.0, 7.0
"""From the foot of the gate: 78 m at 31 degrees, then 7 m of arc down to 3 degrees (Major 1997:
31 degrees over the upper 88 m of 95, the gate 10 m below the head). The arc's shape is design."""
HEAD_M, PAD_M, PAD_WIDTH_M, CHANNEL_M = 10.0, 25.0, 10.0, 2.0
STATIONS_M = (2.5, 31.7, 65.4, 80.0, 89.8)
FLUME_DAYS = {
    "2016_06_14": 8.0, "2016_06_15": 8.0, "2016_06_16": 8.0,
    "2016_06_21": 8.0, "2016_06_22": 10.0, "2016_06_23": 10.0,
}  # fmt: skip
"""Cubic metres, from the list of videos of USGS Open-File Report 2007-1315."""
THICK_M, LASTING_S = 0.02, 0.05
"""An arrival is the first thickness above 2 cm. The plan asked that it stay there for 0.05 s.
The lasers drop to zero between readings in a rough flow, so that rule gave times that differ by
seconds between like days. It was given up after the measured series were seen and before any
run of the flume; the times by the plan's rule are kept beside the others."""


def flume_angle(s: F64, even_m: float = EVEN_M) -> F64:
    """The bed's angle at distance `s` along it from the foot of the gate."""
    along = np.clip((s - even_m) / ARC_M, 0.0, 1.0)
    angle: F64 = STEEP + (FLAT - STEEP) * along
    return angle


def flume_profile(dx: float, reading: str, even_m: float = EVEN_M) -> dict[str, Any]:
    """Bed height, bed distance and angle at the cell centres along the flume, for one reading.

    `map`: `x` is horizontal. `slope`: `x` is the distance along the bed, and the bed falls by
    `tan(angle)` per metre of it, which is what the solver's equations take a plane to be."""
    fine = np.linspace(-HEAD_M, even_m + ARC_M + PAD_M, 200_001)
    angle = flume_angle(fine, even_m)
    step = np.diff(fine)
    mid = 0.5 * (angle[1:] + angle[:-1])
    if reading == "map":
        x_of_s = np.concatenate([[0.0], np.cumsum(np.cos(mid) * step)])
        z_of_s = -np.concatenate([[0.0], np.cumsum(np.sin(mid) * step)])
    elif reading == "slope":
        x_of_s = fine - fine[0]
        z_of_s = -np.concatenate([[0.0], np.cumsum(np.tan(mid) * step)])
    else:
        raise ValueError(reading)
    gate_x = float(np.interp(0.0, fine, x_of_s))
    x_of_s = x_of_s - gate_x
    n = int((x_of_s[-1] - x_of_s[0]) / dx)
    x = x_of_s[0] + (np.arange(n) + 0.5) * dx
    s = np.interp(x, x_of_s, fine)
    return {
        "x": x,
        "s": s,
        "z": np.interp(x, x_of_s, z_of_s),
        "angle": flume_angle(s, even_m),
        "station_x": [float(np.interp(p, fine, x_of_s)) for p in STATIONS_M],
        "end_x": float(np.interp(even_m + ARC_M, fine, x_of_s)),
    }


def flume_release(profile: dict[str, Any], dx: float, volume: float, reading: str) -> F64:
    """Depth along the flume of a wedge with a level top behind the gate, holding `volume`."""
    x, z = profile["x"], profile["z"]
    height = math.sqrt(2.0 * volume * math.tan(STEEP) / CHANNEL_M)
    if reading == "map":
        gate_z = float(np.interp(0.0, x, z))
        depth = np.where(x < 0.0, np.maximum(0.0, gate_z + height - z), 0.0)
    else:
        length = height / math.sin(STEEP)
        thick = 2.0 * volume / (length * CHANNEL_M)
        depth = np.where(x < 0.0, np.maximum(0.0, thick * (1.0 + x / length)), 0.0)
    held = float(depth.sum() * dx * CHANNEL_M)
    out: F64 = depth * (volume / held)
    return out


def flume_run(
    dx: float,
    reading: str,
    volume: float,
    mu: float,
    xi: float,
    seconds: float = 40.0,
    dry: float = 0.005,
    even_m: float = EVEN_M,
) -> dict[str, Any]:
    profile = flume_profile(dx, reading, even_m)
    x = profile["x"]
    n = len(x)
    rows = round(PAD_WIDTH_M / dx)
    channel = round(CHANNEL_M / dx)
    first = (rows - channel) // 2
    bed = np.repeat(profile["z"][None, :], rows, axis=0)
    mask = np.zeros((rows, n), dtype=bool)
    mask[first : first + channel, :] = True
    mask[:, x > profile["end_x"]] = True
    outflow = np.zeros_like(mask)
    outflow[:, -1] = True
    depth = np.zeros((rows, n))
    depth[first : first + channel, :] = flume_release(profile, dx, volume, reading)[None, :]
    columns = [int(np.argmin(np.abs(x - p))) for p in profile["station_x"]]
    middle = [rows // 2 - 1, rows // 2]
    normal = [math.cos(float(profile["angle"][c])) if reading == "map" else 1.0 for c in columns]
    seen_t: list[float] = []
    seen_h: list[list[float]] = []

    def observe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        seen_t.append(t)
        seen_h.append(
            [float(h[middle, c].mean()) * k for c, k in zip(columns, normal, strict=True)]
        )

    result = solve(
        bed, mask, outflow, depth, dx=dx, mu=mu, xi=xi, seconds=seconds, dry=dry,
        min_dt=1.0e-5, observer=observe,
    )  # fmt: skip
    t, series = np.array(seen_t), np.array(seen_h)
    arrival = [first_lasting(t, series[:, k], THICK_M, 0.0) for k in range(len(columns))]
    deposit = np.nonzero(result.final_depth[rows // 2] > 0.01)[0]
    return {
        "cell_m": dx,
        "dry_depth_m": dry, "channel_ends_m": even_m + ARC_M,
        "reading": reading, "volume_m3": volume, "mu": mu, "xi": xi,
        "arrival_s": [None if a is None else round(a, 3) for a in arrival],
        "highest_thickness_m": [round(float(series[:, k].max()), 4) for k in range(len(columns))],
        "deposit_reaches_bed_distance_m": (
            round(float(profile["s"][deposit[-1]]), 2) if len(deposit) else None
        ),
        "left_by_the_outlet_m3": round(result.outflow_volume_m3, 3),
        **run_facts(result),
    }  # fmt: skip


def flume_measured() -> dict[str, Any]:
    """Arrival and highest thickness at each station on each day, and how long the gate took."""
    days: dict[str, Any] = {}
    for day, volume in FLUME_DAYS.items():
        path = FIXTURES / "usgs_flume_2016" / f"{day}_thickness_100hz.csv"
        with path.open(encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        names = rows[0]
        table = np.array([[float(v) if v else np.nan for v in r] for r in rows[1:]])
        t = table[:, 0]
        gate = table[:, names.index("GateAngle(deg)")]
        opened = t[np.argmax(gate >= 0.95 * gate.max())]
        arrival: list[float | None] = []
        by_plan: list[float | None] = []
        highest: list[float | None] = []
        offset: list[float | None] = []
        for place in STATIONS_M:
            raw = table[:, names.index(f"Thickness_{place:g}m(m)")]
            if np.isnan(raw).all():  # 14 June: the sensor at 2.5 m gave nothing
                arrival.append(None)
                by_plan.append(None)
                highest.append(None)
                offset.append(None)
                continue
            zero = float(np.nanmedian(raw[t < 0.0]))
            series = np.nan_to_num(raw - zero, nan=0.0)
            found = first_lasting(t, series, THICK_M, 0.0)
            arrival.append(None if found is None else round(found, 3))
            planned = first_lasting(t, series, THICK_M, LASTING_S)
            by_plan.append(None if planned is None else round(planned, 3))
            highest.append(round(float(series[t > 0.0].max()), 4))
            offset.append(round(zero, 4))
        days[day] = {
            "volume_m3": volume,
            "gate_open_s": round(float(opened), 3),
            "arrival_s": arrival,
            "arrival_by_the_rule_of_the_plan_s": by_plan,
            "highest_thickness_m": highest,
            "level_before_the_gate_opened_m": offset,
        }
    return days


def flume_fit(reading: str, targets: tuple[float, float], dx: float = 0.25) -> dict[str, Any]:
    """`mu` and `xi` that give the two measured arrivals of 14 June at 31.7 and 65.4 m.

    The search may not leave `mu` 0.005 to 0.95 and `xi` 20 to 50,000: a result at one of
    these edges is the edge and not a fit."""
    from scipy.optimize import least_squares

    tried: list[list[float]] = []

    def miss(p: F64) -> F64:
        mu, xi = float(p[0]), float(math.exp(p[1]))
        run = flume_run(dx, reading, 8.0, mu, xi, seconds=1.6 * targets[1] + 4.0)
        got = [run["arrival_s"][1], run["arrival_s"][2]]
        out = np.array(
            [(99.0 if g is None else g) - want for g, want in zip(got, targets, strict=True)]
        )
        tried.append([mu, xi, float(out[0]), float(out[1])])
        return out

    best = least_squares(
        miss, x0=np.array([0.15, math.log(300.0)]),
        bounds=([0.005, math.log(20.0)], [0.95, math.log(50000.0)]),
        diff_step=0.05, xtol=1e-3, ftol=1e-4, max_nfev=40,
    )  # fmt: skip
    return {
        "mu": round(float(best.x[0]), 4),
        "xi": round(float(math.exp(best.x[1])), 1),
        "left_over_s": [round(float(v), 3) for v in best.fun],
        "runs": len(tried),
        "cell_m": dx,
    }


def flume(rule: str = "arrival_s") -> None:
    """`rule`: which reading of the measured series the fit takes its two arrivals from."""
    measured = flume_measured()
    first = measured["2016_06_14"][rule]
    targets = (float(first[1]), float(first[2]))
    record: dict[str, Any] = {
        "case": "D1, USGS debris-flow flume, June 2016 (Iverson and Logan 2017), public domain",
        "stations_m_from_the_gate": list(STATIONS_M),
        "measured": measured,
        "measured_arrival_used": rule,
        "fitted_to": "arrivals at 31.7 and 65.4 m on 2016_06_14, and nothing else",
        "fits": {},
        "runs": [],
    }
    name = "flume" if rule == "arrival_s" else "flume_by_the_rule_of_the_plan"
    for reading in ("map", "slope"):
        fit = flume_fit(reading, targets)
        record["fits"][reading] = fit
        for volume in (8.0, 10.0):
            for dx in (0.5, 0.25, 0.125):
                record["runs"].append(
                    {"friction": f"fitted in the {reading} reading",
                     **flume_run(dx, reading, volume, fit["mu"], fit["xi"])}
                )  # fmt: skip
        write(name, record)
    other = record["fits"]["slope"]
    for volume in (8.0, 10.0):
        record["runs"].append(
            {"friction": "fitted in the slope reading",
             **flume_run(0.25, "map", volume, other["mu"], other["xi"])}
        )  # fmt: skip
    if rule == "arrival_s":
        record["not_in_the_plan_thinner_dry_depth"] = [
            {
                "friction": f"fitted in the {reading} reading with a dry depth of 5 mm",
                **flume_run(0.25, reading, 8.0, fit["mu"], fit["xi"], dry=0.001),
            }
            for reading, fit in record["fits"].items()
        ]
        # The maps of the deposits show the channel's walls ending near 82.5 m, not at 85 m.
        record["not_in_the_plan_channel_ends_at_82.5_m"] = [
            {
                "friction": f"fitted in the {reading} reading with the channel ending at 85 m",
                **flume_run(0.25, reading, volume, fit["mu"], fit["xi"], even_m=75.5),
            }
            for reading, fit in record["fits"].items()
            for volume in (8.0, 10.0)
        ]
    write(name, record)


def flume_tradeoff() -> None:
    """Not in the plan. For several `mu`, the `xi` that gives the arrival of 14 June at 65.4 m.

    Two arrivals on the steep part were fitted with two numbers. This shows how well those
    arrivals tell `mu` from `xi`, and what the choice does on the pad, where nothing was fitted."""
    from scipy.optimize import brentq

    measured = flume_measured()
    want = measured["2016_06_14"]["arrival_s"]
    record: dict[str, Any] = {
        "case": "D1, USGS flume, June 2016: the trade of mu against xi. NOT IN THE PLAN",
        "stations_m_from_the_gate": list(STATIONS_M),
        "fitted_to": "the arrival at 65.4 m on 2016_06_14 alone, with mu held",
        "measured_2016_06_14_arrival_s": want,
        "runs": [],
    }
    for reading in ("map", "slope"):
        for mu in (0.01, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35):

            def miss(log_xi: float, mu: float = mu, reading: str = reading) -> float:
                got = flume_run(0.25, reading, 8.0, mu, math.exp(log_xi), seconds=20.0)
                at = got["arrival_s"][2]
                return (99.0 if at is None else at) - float(want[2])

            low, high = math.log(20.0), math.log(1.0e6)
            if miss(low) * miss(high) > 0.0:
                record["runs"].append(
                    {"reading": reading, "mu": mu, "xi": None,
                     "why": "no xi between 20 and 1,000,000 gives the arrival at 65.4 m"}
                )  # fmt: skip
                continue
            xi = math.exp(brentq(miss, low, high, xtol=0.01))
            for volume in (8.0, 10.0):
                record["runs"].append(flume_run(0.25, reading, volume, mu, round(xi, 1)))
        write("flume_tradeoff_not_in_the_plan", record)


# -- W1: Malpasset --------------------------------------------------------------------------------

DAM = ((4701.18, 4143.10), (4655.50, 4392.10))
POINTS = {
    "A": (5550.0, 4400.0), "B": (11900.0, 3250.0), "C": (13000.0, 2700.0),
    "S6": (4947.0, 4289.0), "S7": (5717.0, 4407.0), "S8": (6775.0, 3869.0),
    "S9": (7128.0, 3162.0), "S10": (8585.0, 3443.0), "S11": (9674.0, 3085.0),
    "S12": (10939.0, 3044.0), "S13": (11724.0, 2810.0), "S14": (12723.0, 2485.0),
}  # fmt: skip
"""Places in the mesh's own frame, from TELEMAC's validation text and script."""
MEASURED_DEPTH_M = {
    "S6": 40.3, "S7": 14.6, "S8": 24.0, "S9": 12.8, "S10": 11.8,
    "S11": 8.3, "S12": 10.1, "S13": 6.8, "S14": 5.4,
}  # fmt: skip
MEASURED_INTERVAL_S = {"A to B": 1140.0, "A to C": 1320.0}
MEASURED_A_S = 100.0
RESERVOIR_M = 100.0


def read_selafin(path: Path) -> tuple[F64, F64, F64, NDArray[np.int64]]:
    """`x`, `y`, bed height and triangles of a Selafin file (big-endian, single precision)."""
    with path.open("rb") as fh:

        def record() -> bytes:
            (size,) = struct.unpack(">i", fh.read(4))
            data = fh.read(size)
            if struct.unpack(">i", fh.read(4))[0] != size:
                raise ValueError("a record of the Selafin file is broken")
            return data

        record()
        variables = sum(struct.unpack(">2i", record()))
        names = [record().decode("latin-1")[:16].strip() for _ in range(variables)]
        if struct.unpack(">10i", record())[9] == 1:
            record()
        elements, points, corners, _ = struct.unpack(">4i", record())
        triangles = np.frombuffer(record(), ">i4").reshape(elements, corners).astype(np.int64) - 1
        record()
        x = np.frombuffer(record(), ">f4").astype(np.float64)
        y = np.frombuffer(record(), ">f4").astype(np.float64)
        record()
        fields = [np.frombuffer(record(), ">f4").astype(np.float64) for _ in range(variables)]
    if len(x) != points:
        raise ValueError("the Selafin file does not hold the points it announces")
    return x, y, fields[names.index("BOTTOM")], triangles


def turned(x: Any, y: Any, degrees: float, about: tuple[float, float]) -> tuple[Any, Any]:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    dx, dy = x - about[0], y - about[1]
    return about[0] + c * dx - s * dy, about[1] + s * dx + c * dy


def malpasset_ground(dx: float, degrees: float) -> dict[str, Any]:
    from matplotlib.tri import LinearTriInterpolator, Triangulation

    x, y, z, triangles = read_selafin(RAW / "malpasset" / "geo_malpasset-small.slf")
    about = (float(x.mean()), float(y.mean()))
    x, y = turned(x, y, degrees, about)
    surface = LinearTriInterpolator(Triangulation(x, y, triangles), z)
    west, south = float(x.min()), float(y.min())
    nx, ny = int((x.max() - west) / dx), int((y.max() - south) / dx)
    cx, cy = np.meshgrid(west + (np.arange(nx) + 0.5) * dx, south + (np.arange(ny) + 0.5) * dx)
    total, count = np.zeros((ny, nx)), np.zeros((ny, nx))
    for ox in (-1 / 3, 0.0, 1 / 3):
        for oy in (-1 / 3, 0.0, 1 / 3):
            part = surface(cx + ox * dx, cy + oy * dx)
            inside = ~np.ma.getmaskarray(part)
            total[inside] += np.asarray(part.filled(0.0))[inside]
            count[inside] += 1
    centre = ~np.ma.getmaskarray(surface(cx, cy))
    mask = centre & (count > 0)
    bed = np.where(mask, total / np.maximum(count, 1), 0.0)

    def cell(p: tuple[float, float]) -> tuple[int, int]:
        px, py = turned(p[0], p[1], degrees, about)
        return int((py - south) / dx), int((px - west) / dx)

    d1, d2 = (turned(p[0], p[1], degrees, about) for p in DAM)
    ax, ay = turned(*POINTS["A"], degrees, about)
    across = (d2[1] - d1[1], -(d2[0] - d1[0]))
    if (ax - d1[0]) * across[0] + (ay - d1[1]) * across[1] < 0.0:
        across = (-across[0], -across[1])  # now it points downstream, towards transformer A
    upstream = (cx - d1[0]) * across[0] + (cy - d1[1]) * across[1] < 0.0
    may_hold = mask & upstream & (bed < RESERVOIR_M)
    length = math.hypot(*across)
    seed_x = 0.5 * (d1[0] + d2[0]) - 300.0 * across[0] / length
    seed_y = 0.5 * (d1[1] + d2[1]) - 300.0 * across[1] / length
    from scipy.ndimage import label

    joined, _ = label(may_hold)
    seed = joined[int((seed_y - south) / dx), int((seed_x - west) / dx)]
    if seed == 0:
        raise RuntimeError("the point 300 m above the dam is not in the reservoir")
    reservoir = joined == seed
    depth = np.where(reservoir, RESERVOIR_M - bed, 0.0)
    sea = mask & (bed < 0.0) & ~reservoir
    depth = np.where(sea, -bed, depth)
    return {
        "bed": bed, "mask": mask, "depth": depth, "cells": {k: cell(p) for k, p in POINTS.items()},
        "mesh_height_at_points": {
            k: round(float(surface(*turned(p[0], p[1], degrees, about))), 2)
            for k, p in POINTS.items()
        },
        "reservoir_volume_m3": float(depth[reservoir].sum() * dx * dx),
    }  # fmt: skip


def malpasset_run(
    dx: float, strickler: float, at_depth_m: float, degrees: float, dry: float = 0.02
) -> dict[str, Any]:
    ground = malpasset_ground(dx, degrees)
    bed, mask, depth = ground["bed"], ground["mask"], ground["depth"]
    xi = strickler**2 * at_depth_m ** (1.0 / 3.0)
    names = list(POINTS)
    rows, cols = [], []
    for name in names:
        r, c = ground["cells"][name]
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rows.append(min(max(r + dr, 0), bed.shape[0] - 1))
                cols.append(min(max(c + dc, 0), bed.shape[1] - 1))
    ri, ci = np.array(rows), np.array(cols)
    first = {0.1: np.full(len(ri), np.nan), 0.5: np.full(len(ri), np.nan)}
    highest = np.zeros(len(ri))
    highest_at = np.zeros(len(ri))

    def observe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        here = h[ri, ci]
        for limit, when in first.items():
            when[np.isnan(when) & (here > limit)] = t
        higher = here > highest
        highest[higher] = here[higher]
        highest_at[higher] = t

    started = time.perf_counter()
    result = solve(
        bed, mask, np.zeros_like(mask), depth, dx=dx, mu=WATER_MU, xi=xi, seconds=2400.0,
        dry=dry, observer=observe,
    )  # fmt: skip

    def number(v: float) -> float | None:
        return None if math.isnan(v) else round(float(v), 1)

    points: dict[str, Any] = {}
    for k, name in enumerate(names):
        block = slice(9 * k, 9 * k + 9)
        centre = 9 * k + 4
        around = first[0.1][block]
        points[name] = {
            "arrival_s": number(first[0.1][centre]),
            "arrival_above_0.5m_s": number(first[0.5][centre]),
            "earliest_and_latest_arrival_around_s": [
                number(np.nanmin(around)) if not np.isnan(around).all() else None,
                None if np.isnan(around).any() else number(np.max(around)),
            ],
            "highest_depth_m": round(float(highest[centre]), 2),
            "highest_depth_around_m": [
                round(float(highest[block].min()), 2), round(float(highest[block].max()), 2)
            ],
            "time_of_highest_s": round(float(highest_at[centre]), 1),
            "cell_ground_m": round(float(bed[ri[centre], ci[centre]]), 2),
            "mesh_ground_m": ground["mesh_height_at_points"][name],
        }  # fmt: skip
    return {
        "cell_m": dx, "strickler": strickler, "at_depth_m": at_depth_m, "xi": round(xi, 1),
        "grid_turned_degrees": degrees, "dry_depth_m": dry, "cells": int(mask.sum()),
        "reservoir_volume_m3": round(ground["reservoir_volume_m3"]),
        "points": points, "wall_with_setup_s": round(time.perf_counter() - started, 1),
        **run_facts(result),
    }  # fmt: skip


def malpasset(arguments: list[str]) -> None:
    """`malpasset 60 30` runs the primary pair at those cells; `malpasset 30 bracket` the two
    bracket frictions; `malpasset 60 turned` the grid turned by 30 degrees with K = 30;
    `malpasset 15 k30` K = 30 alone; `malpasset 30 thin` K = 30 with a dry depth of 2 mm."""
    sizes = [float(a) for a in arguments if a.replace(".", "").isdigit()]
    kinds = [a for a in arguments if not a.replace(".", "").isdigit()] or ["primary"]
    for dx in sizes:
        for kind in kinds:
            if kind == "primary":
                cases = [(30.0, 10.0, 0.0), (40.0, 10.0, 0.0)]
            elif kind == "bracket":
                cases = [(30.0, 3.0, 0.0), (40.0, 30.0, 0.0)]
            elif kind == "turned":
                cases = [(30.0, 10.0, 30.0)]
            elif kind in ("k30", "thin"):  # `thin` is not in the plan: dry depth of 2 mm
                cases = [(30.0, 10.0, 0.0)]
            else:
                raise SystemExit(f"unknown kind {kind!r}")
            for strickler, at_depth, degrees in cases:
                dry = 0.002 if kind == "thin" else 0.02
                run = malpasset_run(dx, strickler, at_depth, degrees, dry)
                name = f"malpasset_{dx:g}m_K{strickler:g}_h{at_depth:g}_turned{degrees:g}"
                name += "_dry2mm_not_in_the_plan" if kind == "thin" else ""
                write(
                    name,
                    {
                        "case": "W1, Malpasset 1959. Ground: TELEMAC's example mesh, not committed",
                        "measured": {
                            "interval_s": MEASURED_INTERVAL_S,
                            "A_s": MEASURED_A_S,
                            "highest_depth_m": MEASURED_DEPTH_M,
                        },
                        "run": run,
                    },
                )


def main(argv: list[str]) -> int:
    if not argv:
        raise SystemExit(__doc__)
    if argv[0] == "laboratory":
        laboratory()
    elif argv[0] == "flume" and "tradeoff" in argv[1:]:
        flume_tradeoff()
    elif argv[0] == "flume":
        flume("arrival_by_the_rule_of_the_plan_s" if "plan" in argv[1:] else "arrival_s")
    elif argv[0] == "malpasset":
        malpasset(argv[1:])
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
