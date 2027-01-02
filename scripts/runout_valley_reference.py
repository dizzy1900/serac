"""Solver 0.7.0 in made-up valleys with sides, against a second program on a mesh along the valley.

Writes `reports/runout/valley_reference_checks.json` (the second program against cases with known
answers) and `reports/runout/valley_reference_v<solver version>.json` (the comparison). The plan is
`reports/runout/VALLEY_REFERENCE_PLAN.md`. **Every bed is made up. No Langtang arrival or reach is
read or used, no event is run, and nothing here is r.avaflow.** The second program is
`serac.models.runout.valley_reference`, research code that nothing else uses.

The work is cut into jobs whose results are kept, one line each, in a scratch folder, so a run
that is stopped goes on where it was. One process does one part:

    python scripts/runout_valley_reference.py checks
    python scripts/runout_valley_reference.py reference --scratch DIR --part 0/3   (and 1/3, 2/3)
    python scripts/runout_valley_reference.py solver    --scratch DIR --part 0/3   (and 1/3, 2/3)
    python scripts/runout_valley_reference.py write     --scratch DIR
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from serac.models.runout import valley_reference as vr
from serac.models.runout import valley_reference_cases as cases
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

F64 = NDArray[np.float64]
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "runout"
CHECKS = REPORTS / "valley_reference_checks.json"
G = cases.G


def say(*words: Any) -> None:
    sys.stdout.write(" ".join(str(word) for word in words) + "\n")
    sys.stdout.flush()


MARKS = (0.02, 0.5)
DESIGNED_AGAIN = [
    "No pass mark was moved and the program was not changed to meet a test. Three cases were "
    "designed again after they first missed; the misses are kept under 'found' and do not count "
    "in 'met'.",
    "T6: the plan asked for uniform flow. After 160 s the flow was still 1 to 2 % below the "
    "steady value, so the case compares with the exact solution in time for each column after "
    "60 s, from half the steady speed. That is a transient, not the plan's steady flow.",
    "T8: a hump 300 m long is 1.3 % slow in the gentle V, because the formula is for a wave long "
    "against the width; 'met' is judged on a hump of 900 m. With sides of 1.0 it misses on cells "
    "of 2 m (1.2 %) and is met on 1 m.",
    "T9: with sides of 0.3 after 30 s the depth at the dam is 5 % high and the upstream wave 5 % "
    "short, which misses the mark of 2 %; 'met' is judged after 120 s. With sides of 1.0 the "
    "result does not come nearer on finer meshes: the formula is an approximation for long waves, "
    "so this case checks an approximation and not convergence.",
    "No case has a closed answer with both a difference of speed between columns and water "
    "crossing between them, which is the state at a front in a V.",
]
FORMS = ("ground", "surface")
ACROSS_M: dict[str, tuple[float, ...]] = {
    "A": (4.0, 2.0, 1.0),
    "E": (4.0, 2.0, 1.0),
    "C": (3.0, 1.5, 0.75),
    "G": (3.0, 1.5, 0.75),
    "H": (3.0, 1.5, 0.75),
    "B": (2.0, 1.0, 0.5),
    "D": (2.0, 1.0, 0.5),
    "F": (2.0, 1.0, 0.5),
}
"""Width of a cell across the valley on the three meshes: finer where the sides are steeper, so
that the finest mesh rises by 0.3 to 0.5 m from cell to cell. The plan named 2, 1 and 0.5 m for
all "where the cost allows"; it did not allow it."""
BY_AREA = "surface, side friction"
"""Added after the first runs, as a control on the coarse and the middle mesh: the surface factor
with the friction by the area of ground that `SIDE_SLOPE_PLAN.md` derives. Which friction holds on
a steep side is open (gap 273); this form and `surface` stand either side of that question."""
MIXING = ("A", "B", "C", "D")
"""Added after the first runs: for these valleys the second program is also run with plain HLL,
which lets columns drag each other, on square cells and on its own coarse and middle mesh. A
diagnostic of why the solver is late along the grid; never called a reference."""
SQUARE_M = (30.0, 15.0, 7.5)
"""Added after the first runs: the second program on square cells as coarse as the solver's, to
tell what any scheme loses on such cells from what this solver loses."""
FINER_M = 3.75
"""Added after the first runs: the solver along the grid on cells finer than the plan named."""
FINEST_ENDS_AT = 1.05
"""The finest mesh stops at this many times its arrival at the last station, to save its cost; the
largest sections are then read from the middle mesh."""
CELLS_M = (60.0, 30.0, 15.0, 7.5)
ANGLES = (0.0, 14.0, 31.0, 45.0)
HALF_M = 300.0
"""Half-width of the strip of ground that the grid solver is given."""
WINDOW = 2.5
"""A solver run ends at this many times the reference's arrival at the last station."""
PEAK_WINDOW = 1.5
"""The largest section is looked for up to this many times the run's own last arrival."""
HARD_END_S = 1500.0


def _peaks(series: list[list[float]], last_arrival: float | None) -> list[dict[str, Any]]:
    """Largest section at each station, its time and the mean speed then."""
    table = np.asarray(series)
    end = math.inf if last_arrival is None else PEAK_WINDOW * last_arrival
    table = table[table[:, 0] <= end]
    found = []
    for n in range(len(cases.STATIONS_M)):
        area, speed = table[:, 1 + 2 * n], table[:, 2 + 2 * n]
        at = int(np.argmax(area))
        found.append(
            {
                "section_m2": round(float(area[at]), 3),
                "at_s": round(float(table[at, 0]), 2),
                "speed_m_s": round(float(speed[at]), 3),
                "at_the_end_of_the_window": bool(at == len(area) - 1),
            }
        )
    return found


def _rounded(values: list[float | None]) -> list[float | None]:
    return [None if v is None else round(v, 3) for v in values]


def reference_job(
    key: str,
    form: str,
    across_m: float,
    ends_at: float = PEAK_WINDOW,
    square: bool = False,
    contact: bool = True,
    speed_slopes: bool = True,
) -> dict[str, Any]:  # `form` may be BY_AREA: the surface factor with friction by area of ground
    """One run of the second program: arrivals, sections and its own books."""
    valley = cases.VALLEYS[key]
    mesh = cases.reference_mesh(valley, across_m, along_m=across_m if square else None)
    along = mesh.x
    near = np.abs(mesh.y - valley.line(mesh.x)) < 60.0
    columns = mesh.x[:, 0]
    bands = [
        (
            int(np.searchsorted(columns, s - cases.BAND_M / 2)),
            int(np.searchsorted(columns, s + cases.BAND_M / 2)),
        )
        for s in cases.STATIONS_M
    ]
    last = int(np.searchsorted(columns, cases.STATIONS_M[-1]))
    series: list[list[float]] = []
    seen: dict[str, float] = {}

    def watch(t: float, h: F64, hu: F64, hv: F64) -> bool:
        row = [t]
        for a, b in bands:
            volume = float((h[a:b] * mesh.area[a:b]).sum())
            mx = float((hu[a:b] * mesh.area[a:b]).sum())
            my = float((hv[a:b] * mesh.area[a:b]).sum())
            row += [volume / cases.BAND_M, math.hypot(mx, my) / volume if volume > 0.0 else 0.0]
        series.append(row)
        if "arrived" not in seen and float(h[last:].max()) > MARKS[0]:
            seen["arrived"] = t
        return "arrived" in seen and t >= ends_at * seen["arrived"] + 2.0

    begun = time.process_time()
    out = vr.run(
        mesh,
        valley.release(mesh.x, mesh.y),
        t_end=HARD_END_S,
        mu=cases.MU,
        xi=cases.XI,
        form="surface" if form == BY_AREA else form,
        side_friction=form == BY_AREA,
        contact=contact,
        speed_slopes=speed_slopes,
        marks=MARKS,
        every_s=1.0,
        watch=watch,
    )
    arrivals = {
        str(mark): _rounded(
            cases.arrival_at(along[near], out.arrival_s[mark][near], cases.STATIONS_M)
        )
        for mark in MARKS
    }
    return {
        "valley": key,
        "form": form,
        "across_m": across_m,
        "along_m": across_m if square else 4.0 * across_m,
        "plain_hll": not contact,
        "velocities_constant_in_a_cell": not speed_slopes,
        "cells": int(mesh.area.size),
        "arrival_s": arrivals,
        "release_volume_m3": round(out.volume_start_m3, 1),
        "ends_at_times_the_last_arrival": ends_at,
        "peaks": _peaks(series, arrivals[str(MARKS[0])][-1]),
        "largest_cell_depth_m": [round(float(out.peak_depth[a:b].max()), 3) for a, b in bands],
        "ended_s": round(out.time_s, 2),
        "steps": out.steps,
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
        "touched_a_side": out.touched_a_side,
        "cpu_s": round(time.process_time() - begun, 1),
    }


def solver_canal(side: float, dx: float) -> dict[str, Any]:
    """The grid solver as it ships on the plan's T6: flow in a V, the same all along, after 60 s.

    Added after a second agent ran this: it sets the solver against a closed answer and needs no
    second program. Each column follows `dV/dt = a - B V^2` (see `cases.uniform_v`); the solver
    starts, as the second program does there, at half the steady speed of each cell. The valley
    line is on cell edges, as in the comparison along the grid.
    """
    from test_runout_solver_channels import march

    fall, depth, length, t_end = 0.05, 20.0, 7000.0, 60.0
    half = math.ceil(1.25 * depth / side / dx) * dx
    x, y = np.meshgrid(
        (np.arange(int(length / dx)) + 0.5) * dx, (np.arange(int(2 * half / dx)) + 0.5) * dx - half
    )
    h0 = np.maximum(depth - side * np.abs(y), 0.0)
    cos = 1.0 / math.sqrt(1.0 + fall * fall + side * side)
    gain = G * (cos * fall - cases.MU * cos)
    mid = x.shape[1] // 2
    kept: dict[str, Any] = {}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        kept["h"], kept["u"] = h[:, mid].copy(), u[:, mid].copy()

    begun = time.process_time()
    march(
        fall * (length - x) + side * np.abs(y),
        h0,
        dx=dx,
        t_end=t_end,
        hu=0.5 * h0 * np.sqrt(cases.XI * gain / G * h0),
        hv=np.zeros_like(h0),
        mu=cases.MU,
        xi=cases.XI,
        probe=probe,
    )

    def exact_speed(h: F64) -> F64:
        drag = G / (cases.XI * np.maximum(h, 1e-9))
        return cast(
            F64, np.sqrt(gain / drag) * np.tanh(np.sqrt(gain * drag) * t_end + math.atanh(0.5))
        )

    strips = depth * (np.arange(20000) + 0.5) / 20000.0
    exact = 2.0 * float((strips * exact_speed(strips)).sum()) * (depth / 20000.0) / side
    deepest = int(np.argmax(h0[:, mid]))
    return {
        "sides": side,
        "cells_m": dx,
        "wet_cells_across": int((h0[:, mid] > 0.0).sum()),
        "section_on_these_cells_over_true": float(h0[:, mid].sum()) * dx / (depth * depth / side),
        "discharge_over_exact": float((kept["h"] * kept["u"]).sum()) * dx / exact,
        "speed_of_the_deepest_cell_over_exact": float(kept["u"][deepest])
        / float(exact_speed(kept["h"][deepest : deepest + 1])[0]),
        "cpu_s": round(time.process_time() - begun, 1),
    }


def solver_job(key: str, angle: float, dx: float, t_end: float) -> dict[str, Any]:
    """One run of the grid solver as it ships, the valley at `angle` degrees to its grid."""
    from test_runout_solver_channels import march

    valley = cases.VALLEYS[key]
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    nx = int((cases.LENGTH_M * c + 2 * HALF_M * s) / dx) + 2
    ny = int((cases.LENGTH_M * s + 2 * HALF_M * c) / dx) + 2
    x, y = np.meshgrid(
        (np.arange(nx) + 0.5) * dx - HALF_M * s, (np.arange(ny) + 0.5) * dx - HALF_M * c
    )
    along, across = x * c + y * s, y * c - x * s
    away = np.abs(across - valley.line(along))
    mask = away < HALF_M + 2 * dx
    near = mask & (away < max(60.0, 0.8 * dx))
    near_at = np.flatnonzero(near)
    bands = [
        np.flatnonzero(mask & (np.abs(along - st) < cases.BAND_M / 2)) for st in cases.STATIONS_M
    ]
    second = np.full(near_at.size, np.nan)
    series: list[list[float]] = []
    clock = {"next": 0.0}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        deep = h.ravel()[near_at] > MARKS[1]
        second[deep & np.isnan(second)] = t
        if t < clock["next"]:
            return
        clock["next"] = t + 1.0
        row = [t]
        for band in bands:
            depth = h.ravel()[band]
            volume = float(depth.sum())
            mx, my = float((depth * u.ravel()[band]).sum()), float((depth * v.ravel()[band]).sum())
            row += [
                volume * dx * dx / cases.BAND_M,
                math.hypot(mx, my) / volume if volume > 0.0 else 0.0,
            ]
        series.append(row)

    released = valley.release(along, across) * mask
    common = {
        "valley": key,
        "angle_deg": angle,
        "cells_m": dx,
        "window_s": round(t_end, 1),
        "release_volume_m3": round(float(released.sum()) * dx * dx, 1),
        "wet_cells_across_at_release": round(2.0 * valley.reach_m / dx, 2),
    }
    if not released.any():
        nothing: list[float | None] = [None] * len(cases.STATIONS_M)
        return common | {
            "arrival_s": {str(mark): nothing for mark in MARKS},
            "arrival_by_the_older_rule_s": None,
            "peaks": [],
            "note": "the release holds no water at the centres of these cells, so nothing was run",
            "cpu_s": 0.0,
        }
    begun = time.process_time()
    result, _, _, _ = march(
        valley.bed(along, across),
        valley.release(along, across),
        dx=dx,
        mask=mask,
        t_end=t_end,
        mu=cases.MU,
        xi=cases.XI,
        probe=probe,
    )
    first = result.arrival_time_s.ravel()[near_at]
    arrivals = {
        str(MARKS[0]): _rounded(cases.arrival_at(along.ravel()[near_at], first, cases.STATIONS_M)),
        str(MARKS[1]): _rounded(cases.arrival_at(along.ravel()[near_at], second, cases.STATIONS_M)),
    }
    stored = result.arrival_time_s[(np.abs(along - cases.STATIONS_M[-1]) < dx) & near]
    return common | {
        "arrival_s": arrivals,
        "arrival_by_the_older_rule_s": round(float(np.nanmin(stored)), 3)
        if np.isfinite(stored).any()
        else None,
        "peaks": _peaks(series, arrivals[str(MARKS[0])][-1]),
        "steps": int(result.steps),
        "mass_error": float(result.flags.mass_error_relative),
        "repaired_m3": float(result.flags.repaired_volume_m3),
        "cpu_s": round(time.process_time() - begun, 1),
    }


# -- the checks of the plan's section 4 ----------------------------------------------------------


def _t8() -> tuple[str, str, str, bool, Any]:
    """T8. With sides of 1.0 it is run on 1 m cells too: on 2 m cells it misses (see the page)."""
    hum = {
        f"sides {side}, {form}": [cases.hump(side, form, dn, 900.0) for dn in meshes]
        for side, meshes in ((0.3, (2.0,)), (1.0, (4.0, 2.0, 1.0)))
        for form in vr.FORMS
    }
    hum["sides 0.3, surface, a hump a third as long: not long against the width"] = [
        cases.hump(0.3, "surface", 2.0, 300.0)
    ]
    return (
        "T8",
        "a small hump, long against the width, in a level V-shaped canal",
        "speed within 1 % of sqrt(g k A / B), on the finest mesh",
        all(
            abs(r[-1]["speed_ratio"] - 1.0) < 0.01 for name, r in hum.items() if "third" not in name
        ),
        hum,
    )


def checks() -> dict[str, Any]:
    """T1 to T12 at the sizes of the record. Each entry has what was found and whether it met."""
    found: dict[str, Any] = {}

    def put(name: str, what: str, mark: str, met: bool, values: Any) -> None:
        found[name] = {"case": what, "pass_mark": mark, "met": bool(met), "found": values}
        say(name, "met" if met else "MISSED")

    rests = {
        f"{form}, {'bent' if bent else 'straight'} mesh": cases.rest(form, bent)
        for form in vr.FORMS
        for bent in (False, True)
    }
    put(
        "T1",
        "water at rest over a V, dry banks",
        "speed below 1e-10 m/s",
        all(r["largest_speed_m_s"] < 1e-10 and r["mass_error"] == 0.0 for r in rests.values()),
        rests,
    )
    rit = [cases.ritter(n) for n in (250, 500, 1000, 2000)]
    put(
        "T2",
        "dam break on a level dry floor (Ritter)",
        "L1 falls with the mesh; 5 % depth within 1 % on the finest",
        all(a["l1_depth_m"] > b["l1_depth_m"] for a, b in pairwise(rit))
        and abs(rit[-1]["place_of_5_percent_error"]) < 0.01,
        rit,
    )
    sto = [cases.stoker(n) for n in (500, 1000, 2000)]
    put(
        "T3",
        "dam break onto still water (Stoker)",
        "bore speed and height within 1 %",
        abs(sto[-1]["bore_speed_error"]) < 0.01 and abs(sto[-1]["bore_height_error"]) < 0.01,
        sto,
    )
    slo = [cases.slope_dam_break(n) for n in (500, 1000, 2000)]
    put(
        "T4",
        "dam break on a 20 % plane with Coulomb friction",
        "front and upper edge within 1 % of the run",
        abs(slo[-1]["front_error_of_run"]) < 0.01
        and abs(slo[-1]["upper_edge_error_of_run"]) < 0.01,
        slo,
    )
    bow = [cases.bowl(n) for n in (50, 100, 200)]
    orders = [math.log2(a["l1_depth_m"] / b["l1_depth_m"]) for a, b in pairwise(bow)]
    put(
        "T5",
        "Thacker's bowl, three periods",
        "L1 falls at an order above 1; mass kept",
        min(orders) > 1.0 and all(abs(b["mass_error"]) < 1e-12 for b in bow),
        {"runs": bow, "orders": orders},
    )
    uni = {
        f"sides {side}, {form}": [cases.uniform_v(side, form, dn) for dn in (2.0, 1.0)]
        for side in (0.3, 1.0)
        for form in ("ground", "valley")
    }
    put(
        "T6",
        "flow in a V, the same all along, 60 s from half its steady speed",
        "discharge within 1 % of the exact one on the finest mesh",
        all(abs(r[-1]["discharge_ratio"] - 1.0) < 0.01 for r in uni.values()),
        uni,
    )
    slu = {
        f"sides {side}, {form}": [cases.slug(side, form, dn) for dn in (2.0, 1.0)]
        for side in (0.3, 1.0)
        for form in vr.FORMS
    }
    put(
        "T7",
        "a slug from rest in a V, no friction",
        "speed within 1 % of g k S t",
        all(abs(r[-1]["speed_ratio"] - 1.0) < 0.01 for r in slu.values()),
        slu,
    )
    put(*_t8())
    vdb = {
        "sides 1.0, after 30 s": [cases.v_dam_break(1.0, dn, 30.0) for dn in (2.0, 1.0, 0.5)],
        "sides 0.3, after 120 s": [cases.v_dam_break(0.3, dn, 120.0) for dn in (4.0, 2.0)],
        "sides 0.3, after 30 s: the wave is not yet long against the width": [
            cases.v_dam_break(0.3, dn, 30.0) for dn in (2.0, 1.0)
        ],
    }
    put(
        "T9",
        "dam break in a dry level V",
        "upstream wave and depth at the dam within 2 %",
        all(
            abs(r[-1]["depth_at_the_dam_ratio"] - 1.0) < 0.02
            and abs(r[-1]["upstream_wave_ratio"] - 1.0) < 0.02
            for name, r in vdb.items()
            if "not yet" not in name
        ),
        vdb,
    )
    order = cases.measured_order(40)
    put(
        "T11",
        "a smooth wave over a smooth bed on a bent mesh",
        "order above 1.5 in L1",
        order["order_fine"] > 1.5,
        order,
    )
    bent = [cases.bent_mesh_arrival(dn) for dn in (2.0, 1.0)]
    put(
        "T12",
        "a straight V on a straight and on a bent mesh",
        "arrival within 1 %",
        abs(bent[-1]["ratio"] - 1.0) < 0.01,
        bent,
    )
    return found


def strip() -> dict[str, Any]:
    """Added after the plan: the front on an even strip, where a third program exists.

    A 5 % slope without sides, the release 24 m deep from 200 to 1,200 m, `mu = 0.03`, `xi = 500`:
    the second program, the strip scheme of `scripts/runout_independent_1d.py` (another agent's,
    no cosine) and the grid solver, each to the first time a depth of 0.3 m is at or beyond
    4,500 m. It asks whether the two programs that are not the solver agree where there are no
    sides, so that a difference in a valley can be laid to the sides.
    """
    import runout_independent_1d as other
    from test_runout_solver_channels import march

    fall, station, mark, length = 0.05, 4500.0, 0.3, 5200.0
    found: dict[str, Any] = {"mark_m": mark, "station_m": station, "xi_m_s2": other.XI}
    for cell in (4.0, 2.0, 1.0):
        mesh = vr.mesh_along(
            cases.straight,
            lambda x, y: fall * (length - x),
            length=length,
            half_width=cell,
            along_m=cell,
            across_m=cell,
        )
        h0 = np.where((mesh.x > 200.0) & (mesh.x < 1200.0), 24.0, 0.0)
        out = vr.run(
            mesh, h0, t_end=600.0, mu=cases.MU, xi=other.XI, form=np.ones_like(h0), marks=(mark,)
        )
        found[f"second program, {cell:g} m"] = cases.arrival_at(
            mesh.x, out.arrival_s[mark], (station,)
        )[0]
        x = (np.arange(int(length / cell)) + 0.5) * cell
        bed, h, q = other.between_walls(
            fall * (length - x), np.where((x > 200.0) & (x < 1200.0), 24.0, 0.0), np.zeros_like(x)
        )
        first, t, before = other.WALL_CELLS + int(np.searchsorted(x, station)), 0.0, 0.0
        while t < 600.0:
            dt = (
                0.2
                * cell
                / float(np.max(np.abs(other.velocity(h, q)) + np.sqrt(other.GRAVITY * h)))
            )
            h1, q1 = other.advance(h, q, bed, cell, dt, cases.MU)
            h2, q2 = other.advance(h1, q1, bed, cell, dt, cases.MU)
            h, q, before, t = (h + h2) / 2.0, (q + q2) / 2.0, t, t + dt
            if (h[first:] > mark).any():
                break
        found[f"strip scheme, {cell:g} m"] = 0.5 * (before + t)
    for dx in CELLS_M:
        x = (np.arange(int(length / dx)) + 0.5) * dx
        at = int(np.searchsorted(x, station))
        seen: list[float] = []

        def probe(
            t: float, dt: float, h: F64, u: F64, v: F64, at: int = at, seen: list[float] = seen
        ) -> None:
            if not seen and (h[1, at:] > mark).any():
                seen.append(t - 0.5 * dt)

        march(
            np.tile(fall * (length - x), (3, 1)),
            np.tile(np.where((x > 200.0) & (x < 1200.0), 24.0, 0.0), (3, 1)),
            dx=dx,
            t_end=600.0,
            mu=cases.MU,
            xi=other.XI,
            probe=probe,
        )
        found[f"solver, {dx:g} m"] = seen[0] if seen else None
    return found


STORED = {"A": "V, sides 0.3, slope 5%", "B": "V, sides 1.0, slope 5%"}
"""The valleys here that are valleys of `oblique_channels_v0.7.0.json`, by its names."""


def stored_job(key: str) -> dict[str, Any]:
    """The arrival that the stored rows of `SOLVER_ERRORS.md` were divided by, in seconds.

    The stored record holds ratios only. This runs its reference again, by its own function: the
    grid solver along the grid at 10 m cells. Nothing stored is changed.
    """
    import runout_oblique_channels as stored

    begun = time.process_time()
    found = stored.valley(STORED[key], 0.0, 10.0)
    return {
        "valley": key,
        "stored_name": STORED[key],
        "arrival_s": {str(MARKS[0]): [None, None, None, found]},
        "solver_along_the_grid_at_10_m_s": found,
        "cpu_s": round(time.process_time() - begun, 1),
    }


# -- jobs, parts and the scratch folder ----------------------------------------------------------


def _done(scratch: Path) -> dict[str, dict[str, Any]]:
    done: dict[str, dict[str, Any]] = {}
    for path in sorted(scratch.glob("jobs-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                done[row["job"]] = row["result"]
    return done


def _reference_jobs() -> list[tuple[str, tuple[Any, ...]]]:
    jobs: list[tuple[str, tuple[Any, ...]]] = []
    for key in cases.VALLEYS:
        coarse, middle, fine = ACROSS_M[key]
        for form in FORMS:
            jobs += [
                (f"reference {key} {form} {coarse}", (key, form, coarse, PEAK_WINDOW)),
                (f"reference {key} {form} {middle}", (key, form, middle, PEAK_WINDOW)),
                (f"reference {key} {form} {fine}", (key, form, fine, FINEST_ENDS_AT)),
            ]
        jobs.append((f"reference {key} valley {middle}", (key, "valley", middle, PEAK_WINDOW)))
        jobs += [
            (f"reference {key} {BY_AREA} {across}", (key, BY_AREA, across, PEAK_WINDOW))
            for across in (coarse, middle)
        ]
        jobs += [
            (f"square {key} ground {cell}", (key, "ground", cell, PEAK_WINDOW, True))
            for cell in SQUARE_M
        ]
        if key in MIXING:
            jobs += [
                (f"mixing {key} ground square {cell}", (key, "ground", cell, 1.0, True, False))
                for cell in SQUARE_M
            ] + [
                (f"mixing {key} ground {across}", (key, "ground", across, 1.0, False, False))
                for across in (coarse, middle)
            ]
            jobs += [
                (
                    f"mixing {key} ground square {cell} flat speeds",
                    (key, "ground", cell, 1.0, True, False, False),
                )
                for cell in SQUARE_M
            ] + [
                (
                    f"mixing {key} ground {across} flat speeds",
                    (key, "ground", across, 1.0, False, False, False),
                )
                for across in ACROSS_M[key]
            ]
            # asked for by the second agent: constant velocities with the momentum along a face
            # still carried by the mass, to see which of the two switches does the harm
            jobs += [
                (
                    f"mixing {key} ground square {cell} flat speeds only",
                    (key, "ground", cell, 1.0, True, True, False),
                )
                for cell in SQUARE_M
            ] + [
                (
                    f"mixing {key} ground {across} flat speeds only",
                    (key, "ground", across, 1.0, False, True, False),
                )
                for across in (coarse, middle)
            ]
    cost = {name: cases.VALLEYS[args[0]].reach_m / args[2] ** 3 for name, args in jobs}
    return sorted(jobs, key=lambda job: cost[job[0]])


def _solver_jobs(done: dict[str, dict[str, Any]]) -> list[tuple[str, tuple[Any, ...]]]:
    jobs = []
    for key in cases.VALLEYS:
        judge = done.get(f"reference {key} ground {ACROSS_M[key][1]}")
        if judge is None or judge["arrival_s"][str(MARKS[0])][-1] is None:
            continue
        t_end = WINDOW * judge["arrival_s"][str(MARKS[0])][-1]
        jobs += [
            (f"solver {key} {angle} {dx}", (key, angle, dx, t_end))
            for dx in CELLS_M
            for angle in ANGLES
        ]
        jobs.append((f"solver {key} 0.0 {FINER_M}", (key, 0.0, FINER_M, 0.6 * t_end)))
    return sorted(jobs, key=lambda job: (-job[1][2], job[1][1], job[0]))


def _work(kind: str, scratch: Path, part: str, only: str | None) -> None:
    index, parts = (int(n) for n in part.split("/"))
    scratch.mkdir(parents=True, exist_ok=True)
    done = _done(scratch)
    if kind == "stored":
        jobs = [(f"stored {key}", (key,)) for key in STORED]
    else:
        jobs = _reference_jobs() if kind == "reference" else _solver_jobs(done)
    if only:
        jobs = [job for job in jobs if only in job[0]]
    mine = [job for n, job in enumerate(jobs) if n % parts == index and job[0] not in done]
    run: Any = {"reference": reference_job, "solver": solver_job, "stored": stored_job}[kind]
    with (scratch / f"jobs-{kind}-{index}.jsonl").open("a", encoding="utf-8") as book:
        for name, args in mine:
            result = run(*args)
            book.write(json.dumps({"job": name, "result": result}) + "\n")
            book.flush()
            say(name, result["arrival_s"], result["cpu_s"])


def _write(scratch: Path) -> None:
    done = _done(scratch)
    record = {
        "provenance": "simulated",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "scripts/runout_valley_reference.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": (
            "Made-up valleys. No Langtang arrival or reach was read, no event was run, and nothing "
            "is r.avaflow. 'reference' is serac.models.runout.valley_reference, research code by "
            "an AI agent that no person has reviewed; see reports/runout/VALLEY_REFERENCE.md for "
            "where it may be called a reference."
        ),
        "setup": {
            "valleys": {key: valley.what for key, valley in cases.VALLEYS.items()},
            "release_between_m": cases.RELEASE_M,
            "release_depth_m": {key: valley.release_m for key, valley in cases.VALLEYS.items()},
            "release_volume_m3": {
                key: round(cases.release_volume(valley), 1) for key, valley in cases.VALLEYS.items()
            },
            "stations_m": cases.STATIONS_M,
            "mu": cases.MU,
            "xi_m_s2": cases.XI,
            "arrival_marks_m": MARKS,
            "band_m": cases.BAND_M,
            "solver_window": (
                f"{WINDOW} times the reference's arrival (ground, middle mesh) at the last station"
            ),
            "peak_window": f"up to {PEAK_WINDOW} times the run's own arrival at the last station",
            "null_is": "not within the window",
        },
        "stored_references": [done[name] for name in sorted(done) if name.startswith("stored ")],
        "reference_runs": [done[name] for name in sorted(done) if name.startswith("reference ")],
        "second_program_with_switches": [
            done[name] for name in sorted(done) if name.startswith("mixing ")
        ],
        "reference_on_square_cells": [
            done[name] for name in sorted(done) if name.startswith("square ")
        ],
        "solver_runs": [done[name] for name in sorted(done) if name.startswith("solver ")],
    }
    path = REPORTS / f"valley_reference_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    counts = f"{len(record['reference_runs'])} + {len(record['solver_runs'])} runs"
    say(f"wrote {path.relative_to(ROOT)}: {counts}")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument(
        "stage",
        choices=("checks", "t8", "strip", "canal", "reference", "solver", "stored", "write"),
    )
    parser.add_argument("--scratch", type=Path, default=ROOT / "build" / "valley_reference")
    parser.add_argument("--part", default="0/1")
    parser.add_argument("--only", default=None, help="run only jobs whose name holds this text")
    options = parser.parse_args()
    if options.stage == "checks":
        record = {
            "provenance": "simulated",
            "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "generator": "scripts/runout_valley_reference.py checks",
            "note": (
                "The second program against cases with known answers. Made-up beds; not r.avaflow."
            ),
            "designed_again_after_a_miss": DESIGNED_AGAIN,
            "checks": checks(),
        }
        path = REPORTS / "valley_reference_checks.json"
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    elif options.stage == "t8":
        path = REPORTS / "valley_reference_checks.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        name, what, mark, met, values = _t8()
        record["checks"][name] = {"case": what, "pass_mark": mark, "met": met, "found": values}
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        say(name, "met" if met else "MISSED")
    elif options.stage == "canal":
        record = json.loads(CHECKS.read_text(encoding="utf-8"))
        record["checks"]["the solver on T6, added after the plan"] = {
            "case": "the grid solver v0.7.0 on flow in a V, the same all along, after 60 s",
            "pass_mark": "none: this is the solver, not the second program",
            "met": None,
            "found": [
                solver_canal(side, dx) for side in (0.3, 0.6, 1.0) for dx in (15.0, 7.5, 3.75)
            ],
        }
        CHECKS.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    elif options.stage == "strip":
        path = REPORTS / "valley_reference_checks.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        record["checks"]["T13, added after the plan"] = {
            "case": "the front on an even strip of 5 %, three programs",
            "pass_mark": "none was set beforehand",
            "found": strip(),
        }
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    elif options.stage == "write":
        _write(options.scratch)
    else:
        _work(options.stage, options.scratch, options.part, options.only)


if __name__ == "__main__":
    main()
