"""Steep valley sides and the factor on gravity: what the solver does, with and without switches.

The plan, with the derivation and every definition, is `reports/runout/SIDE_SLOPE_PLAN.md`; it was
committed before this program existed. This runs its sections 5.1 (exact cases E1 to E8) and 7
(arrival in V-shaped valleys), each by solver v0.7.0 as it ships and by the reference step with
switches of `serac.models.runout.solver_mend`, and writes one small file per run into a work
folder. `report` makes `reports/runout/side_slope_v<solver version>.json` of them.

**Every bed here is made up. No Langtang arrival or reach is read or used**, no run is made on the
corridor or on an event of the benchmark, and the solver's own files are not changed. It is not
r.avaflow. An AI agent wrote this, and no person has reviewed it.

    nice -n 19 python scripts/runout_side_slope.py run --work DIR [--workers 2] [--only PART]
    python scripts/runout_side_slope.py report --work DIR [--tests FILE]

`run` skips the jobs already in DIR, so it can be stopped and started again.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import sys
import time
from collections.abc import Callable
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from runout_oblique_channels import VALLEYS, frame  # noqa: E402
from test_runout_solver_channels import march  # noqa: E402

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402
from serac.models.runout.solver_mend import switched  # noqa: E402

F64 = NDArray[np.float64]
G = GRAVITY
NO_FRICTION = {"mu": 1.0e-9, "xi": 1.0e12}
"""The solver asks for a `mu` above zero; this one changes nothing that can be printed."""

FORMS: dict[str, tuple[str, ...]] = {
    "v0.7.0": (),
    "v0.7.0, reference step": ("plain",),
    "no cosine": ("no cosine",),
    "surface cosine": ("surface cosine",),
    "surface cosine, side friction": ("surface cosine", "side friction"),
    "path cosine": ("path cosine",),
}
"""A name for each setting of the switches. The first is the compiled step, as it ships."""

SECTIONS: dict[str, tuple[Callable[[F64], F64], float]] = {
    # name: (height of the bed at a distance from the axis, power m of the area as depth^m)
    "rectangle 120 m": (lambda d: np.where(d <= 60.0, 0.0, 400.0), 1.0),
    "V, sides 1.0": (lambda d: 1.0 * d, 2.0),
    "V, sides 0.3": (lambda d: 0.3 * d, 2.0),
    "parabola": (lambda d: d * d / 160.0, 1.5),
    "trough 60 m, sides 1.0": (lambda d: np.maximum(d - 30.0, 0.0), math.nan),
}
DEPTH_M = 40.0
CELLS_M = (30.0, 15.0, 7.5, 3.75)


def run_with(form: str, *args: Any, **options: Any) -> tuple[Any, F64, F64]:
    with switched(*FORMS[form]) if FORMS[form] else _Nothing():
        result, u, v, _ = march(*args, **options)
    return result, u, v


class _Nothing:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *_: object) -> None:
        return None


def canal(name: str, dx: float, length: float, fall: float = 0.0) -> tuple[F64, F64, F64]:
    """`(bed, x, distance from the axis)` of a straight canal along the columns.

    The axis lies on the face between two rows. Each cell holds the ground at its centre.
    """
    side, _ = SECTIONS[name]
    reach = 60.0 if name.startswith("rectangle") else float(_half_width(name, DEPTH_M)) + 2 * dx
    rows = 2 * math.ceil(reach / dx) + (2 if name.startswith("rectangle") else 0)
    away = np.abs((np.arange(rows) + 0.5) * dx - rows * dx / 2.0)
    x = (np.arange(round(length / dx)) + 0.5) * dx
    bed = side(away)[:, None] + (length - x)[None, :] * fall
    return bed, x, away


def _half_width(name: str, depth: float) -> float:
    side, _ = SECTIONS[name]
    d = np.linspace(0.0, 2000.0, 200001)
    return float(d[side(d) < depth].max())


def section_of(name: str, depth: float, away: F64 | None = None) -> dict[str, float]:
    """Area over surface width: of the true section, or of the section as the cells hold it."""
    side, _ = SECTIONS[name]
    if away is None:
        d = (np.arange(400000) + 0.5) * 0.005
        deep = np.maximum(depth - side(d), 0.0)
        return {"mean_depth_m": float(deep.sum() / (deep > 0.0).sum())}
    deep = np.maximum(depth - side(away), 0.0)
    return {"mean_depth_m": float(deep.sum() / (deep > 0.02).sum())}


# -- E1 to E4: still water, a small wave, a swing, a dam break -------------------------------------


def still_water(name: str, dx: float, form: str) -> dict[str, Any]:
    bed, _, _ = canal(name, dx, 1200.0)
    h = np.maximum(DEPTH_M - bed, 0.0)
    result, u, v = run_with(form, bed, h, t_end=600.0, dx=dx, **NO_FRICTION)
    return {
        "fastest_m_s": float(np.hypot(u, v).max()),
        "depth_moved_m": float(np.abs(result.final_depth - h).max()),
    }


def small_wave(name: str, dx: float, form: str) -> dict[str, Any]:
    """A hump of 1 % of the depth, 600 m long, on still water: where its right half is at 100 s."""
    length, t_end = 6000.0, 100.0
    bed, x, away = canal(name, dx, length)
    hump = 0.4 * np.cos(np.pi * (x - 3000.0) / 600.0) ** 2 * (np.abs(x - 3000.0) < 300.0)
    h = np.maximum(DEPTH_M + hump[None, :] - bed, 0.0)
    result, _, _ = run_with(form, bed, h, t_end=t_end, dx=dx, **NO_FRICTION)
    wet = np.maximum(DEPTH_M - bed, 0.0) > 0.02
    rise = ((result.final_depth + bed - DEPTH_M) * wet).sum(axis=0) / wet.sum(axis=0)
    right = (x > 3000.0) & (rise > 0.0)
    centre = float((x[right] * rise[right]).sum() / rise[right].sum())
    speed = (centre - 3000.0) / t_end
    exact = math.sqrt(G * section_of(name, DEPTH_M)["mean_depth_m"])
    cells = math.sqrt(G * section_of(name, DEPTH_M, away)["mean_depth_m"])
    return {
        "speed_m_s": speed,
        "exact_m_s": exact,
        "error": speed / exact - 1.0,
        "exact_for_the_section_on_cells_m_s": cells,
        "error_against_the_section_on_cells": speed / cells - 1.0,
    }


def swing(name: str, dx: float, form: str) -> dict[str, Any]:
    """A closed canal 3 km long, its surface tilted by 0.2 m end to end: the period of its swing."""
    length = 3000.0
    bed, x, away = canal(name, dx, length)
    exact = 2.0 * length / math.sqrt(G * section_of(name, DEPTH_M)["mean_depth_m"])
    h = np.maximum(DEPTH_M + 0.1 * np.cos(np.pi * x / length)[None, :] - bed, 0.0)
    row, seen = bed.shape[0] // 2, []

    def level(t: float, dt: float, depth: F64, u: F64, v: F64) -> tuple[float, float]:
        return t, float(depth[row, 0] + bed[row, 0] - DEPTH_M)

    with switched(*FORMS[form]) if FORMS[form] else _Nothing():
        _, _, _, seen = march(bed, h, t_end=2.6 * exact, dx=dx, probe=level, **NO_FRICTION)
    t, rise = np.array(seen).T
    down = np.flatnonzero((rise[:-1] > 0.0) & (rise[1:] <= 0.0))
    cross = t[down] + (t[down + 1] - t[down]) * rise[down] / (rise[down] - rise[down + 1])
    period = float((cross[-1] - cross[0]) / (len(cross) - 1)) if len(cross) >= 2 else math.nan
    cells = 2.0 * length / math.sqrt(G * section_of(name, DEPTH_M, away)["mean_depth_m"])
    return {
        "period_s": period,
        "exact_s": exact,
        "error": period / exact - 1.0,
        "exact_for_the_section_on_cells_s": cells,
        "error_against_the_section_on_cells": period / cells - 1.0,
    }


def dam_break(name: str, dx: float, form: str) -> dict[str, Any]:
    """40 m of water behind a dam at 3 km, dry ahead, level floor, at 60 s."""
    length, t_end = 6000.0, 60.0
    bed, x, _ = canal(name, dx, length)
    _, power = SECTIONS[name]
    h = np.where(x[None, :] < 3000.0, np.maximum(DEPTH_M - bed, 0.0), 0.0)
    result, _, _ = run_with(form, bed, h, t_end=t_end, dx=dx, **NO_FRICTION)
    # the surface is level across the canal, so its height over the lowest point is the depth
    final = result.final_depth
    wet = final > 0.02
    deepest = ((final + bed) * wet).sum(axis=0) / np.maximum(wet.sum(axis=0), 1)
    at_dam = float(np.interp(3000.0, x, deepest)) / DEPTH_M
    behind = x < 3000.0
    # the place upstream where the depth has fallen by 5 %: the depth rises monotonically upstream
    place = float(np.interp(0.95 * DEPTH_M, deepest[behind][::-1], x[behind][::-1]))
    out: dict[str, Any] = {
        "depth_at_dam_over_depth_behind": at_dam,
        "where_depth_is_95_percent_m": place,
    }
    if not math.isnan(power):
        c0 = math.sqrt(G * DEPTH_M / power)
        exact_place = 3000.0 + (2.0 * power - (2.0 * power + 1.0) * math.sqrt(0.95)) * c0 * t_end
        exact_dam = (2.0 * power / (2.0 * power + 1.0)) ** 2
        out |= {
            "exact_depth_at_dam": exact_dam,
            "error_depth_at_dam": at_dam / exact_dam - 1.0,
            "exact_where_m": exact_place,
            # as a speed of the wave that runs upstream: distance from the dam over the exact one
            "error": (3000.0 - place) / (3000.0 - exact_place) - 1.0,
        }
    return out


# -- E5 to E7: a slug in a V on a slope ------------------------------------------------------------


def slug(name: str, dx: float, form: str, mu: float, xi: float, t_end: float) -> dict[str, Any]:
    """A long slug 24 m deep on a fall of 5 %, from rest: the speed of its middle at `t_end`."""
    fall, depth = 0.05, 24.0
    long = 3000.0 if xi > 1.0e6 else 6000.0
    length = long + 1500.0 + (400.0 if xi > 1.0e6 else 3000.0)
    side, _ = SECTIONS[name]
    reach = _half_width(name, depth) + 2 * dx
    rows = 2 * math.ceil(reach / dx)
    away = np.abs((np.arange(rows) + 0.5) * dx - rows * dx / 2.0)
    x = (np.arange(round(length / dx)) + 0.5) * dx
    bed = side(away)[:, None] + (length - x)[None, :] * fall
    deep = np.maximum(depth - side(away), 0.0)
    h = deep[:, None] * ((x > 500.0) & (x < 500.0 + long))[None, :]
    result, u, _ = run_with(form, bed, h, t_end=t_end, dx=dx, mu=max(mu, 1.0e-9), xi=xi)
    final = result.final_depth
    mass = final.sum(axis=0)
    centre = float((x * mass).sum() / mass.sum())
    near = np.abs(x - centre) < 150.0
    speed = float((final * u)[:, near].sum() / final[:, near].sum())
    sin_a, cos_a = fall / math.hypot(1.0, fall), 1.0 / math.hypot(1.0, fall)
    out: dict[str, Any] = {
        "speed_m_s": speed,
        "deepest_in_the_middle_m": float(final[:, near].max()),
        "rows_wet_at_the_start": int((deep > 0.02).sum()),
    }
    if xi > 1.0e6:
        exact = G * sin_a * t_end
        return out | {"exact_m_s": exact, "error": speed / exact - 1.0}
    # steady speeds by column, weighted by depth, on the true section: no drag between columns
    d = (np.arange(200000) + 0.5) * 0.002
    col = np.maximum(depth - side(d), 0.0)
    wet = col > 0.0
    steep = np.gradient(side(d), d)
    cos_psi = 1.0 / np.sqrt(1.0 + fall * fall + steep * steep)

    def mean(square: F64) -> float:
        speeds = np.sqrt(np.maximum(xi * col * square, 0.0))
        return float((col * speeds)[wet].sum() / col[wet].sum())

    forms = {
        "v0.7.0 where the side counts: cos(psi) (S - mu)": mean(cos_psi * (fall - mu)),
        "hydraulic radius, Coulomb by the valley's fall: cos(psi) (sin - mu cos)": mean(
            cos_psi * (sin_a - mu * cos_a)
        ),
        "plan (9): cos(psi) sin - mu cos^2": mean(cos_psi * sin_a - mu * cos_a * cos_a),
        "drive whole, friction of v0.7.0: sin - mu cos(psi)": mean(sin_a - mu * cos_psi),
        "no cosine anywhere: S - mu": mean(np.full_like(col, fall - mu)),
    }
    out["steady_speed_by_form_m_s"] = forms
    if mu == 0.0:
        exact = forms["plan (9): cos(psi) sin - mu cos^2"]
        out |= {"exact_m_s": exact, "error": speed / exact - 1.0}
    return out


# -- E8: a slab sent along the contour of an open plane --------------------------------------------


def slab(dx: float, form: str) -> dict[str, Any]:
    """2 m thick and 300 m square on a plane of 30 degrees, sent along the contour at 10 m/s."""
    theta, t_end = math.radians(30.0), 10.0
    y, x = np.meshgrid(
        (np.arange(round(900 / dx)) + 0.5) * dx,
        (np.arange(round(1200 / dx)) + 0.5) * dx,
        indexing="ij",
    )
    bed = (1200.0 - x) * math.tan(theta)
    h = 2.0 * ((np.abs(x - 300.0) < 150.0) & (np.abs(y - 300.0) < 150.0))
    result, _, _ = run_with(form, bed, h, t_end=t_end, dx=dx, hv=h * 10.0, **NO_FRICTION)
    final = result.final_depth
    fell = float((final * x).sum() / final.sum() - (h * x).sum() / h.sum())
    along = float((final * y).sum() / final.sum() - (h * y).sum() / h.sum())
    exact = 0.5 * G * math.sin(theta) * t_end**2
    return {
        "fell_m": fell,
        "exact_in_the_solvers_convention_m": exact,
        "error": fell / exact - 1.0,
        "on_the_map_it_should_fall_m": exact * math.cos(theta),
        "went_along_the_contour_m": along,
        "exact_along_the_contour_m": 10.0 * t_end,
    }


# -- arrival in valleys, as gap 109 measured them --------------------------------------------------


def filled(bed: F64, mask: NDArray[np.bool_]) -> F64:
    """Closed hollows of the bed filled to their lip, through faces and corners."""
    out = np.where(mask, np.inf, -np.inf)
    rows, cols = bed.shape
    heap: list[tuple[float, int, int]] = []
    edge = np.zeros_like(mask)
    edge[[0, -1], :] = edge[:, [0, -1]] = True
    inner = mask.copy()
    inner[1:-1, 1:-1] &= mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
    for r, c in zip(*np.nonzero(mask & (edge | ~inner)), strict=True):
        out[r, c] = bed[r, c]
        heapq.heappush(heap, (float(bed[r, c]), int(r), int(c)))
    while heap:
        level, r, c = heapq.heappop(heap)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = r + dr, c + dc
                if 0 <= rr < rows and 0 <= cc < cols and out[rr, cc] == np.inf:
                    out[rr, cc] = max(float(bed[rr, cc]), level)
                    heapq.heappush(heap, (float(out[rr, cc]), rr, cc))
    return np.where(mask, out, bed)


DEEP = "V, sides 1.0, slope 5%, release 90 m deep"
"""Not a valley of gap 109: the steep V with a release 90 m deep, three to six cells across at
60 and 30 m. Added after the independent check."""


def valley(name: str, angle: float, dx: float, form: str, fill: bool) -> dict[str, Any]:
    """`scripts/runout_oblique_channels.py::valley`, with a form and with the pits filled or not."""
    slope, depth, side = VALLEYS["V, sides 1.0, slope 5%" if name == DEEP else name]
    depth = 90.0 if name == DEEP else depth
    length, half = 6000.0, 420.0
    along, across, _, _ = frame(angle, length, half, dx, 2)
    away = np.abs(across)
    mask = away < half + 2 * dx
    bed = (length - along) * slope + side(away)
    pool = np.where((along > 200) & (along < 1200), np.maximum(depth - side(away), 0.0), 0.0)
    raised = 0.0
    if fill:
        level = filled(bed, mask)
        raised = float((level - bed).max())
        bed = level
    result, _, _ = run_with(form, bed, pool, dx=dx, mask=mask, t_end=900.0, mu=0.03, xi=800.0)
    at = (np.abs(along - 4500.0) < dx) & (away < max(60.0, dx * 0.8))
    times = result.arrival_time_s[at]
    return {
        "arrival_s": float(np.nanmin(times)) if np.isfinite(times).any() else None,
        "deepest_pit_filled_m": raised,
        "release_m3": float(pool.sum() * dx * dx),
    }


def across(depth: float, angle: float, dx: float, form: str) -> dict[str, Any]:
    """E5 at an angle to the grid and for deeper flows: a slug in a V with sides of 1.0 on a fall
    of 5 %, from rest, no friction; its speed along the valley at 12 s against `g sin(alpha) t`.

    The independent check asked for this: along the grid the cells beside the lowest line do not
    count the sides, across it they do, and a deep flow has many cells on its sides at any size.
    """
    fall, t_end, length = 0.05, 12.0, 2400.0
    half = depth + 4 * dx
    along, away, c, s = frame(angle, length, half, dx, 2)
    away = np.abs(away)
    mask = away < half
    bed = (length - along) * fall + away
    h = np.where((along > 400) & (along < 2000) & mask, np.maximum(depth - away, 0.0), 0.0)
    result, u, v = run_with(form, bed, h, dx=dx, mask=mask, t_end=t_end, **NO_FRICTION)
    final = result.final_depth
    centre = float((final * along).sum() / final.sum())
    near = np.abs(along - centre) < 150.0
    speed = float((final * (u * c + v * s))[near].sum() / final[near].sum())
    exact = G * fall / math.hypot(1.0, fall) * t_end
    return {
        "speed_m_s": speed,
        "exact_m_s": exact,
        "error": speed / exact - 1.0,
        "cells_across_the_surface": 2.0 * depth / dx,
    }


# -- the jobs --------------------------------------------------------------------------------------

V_NAMES = ("V, sides 0.3, slope 5%", "V, sides 1.0, slope 5%")
ANGLES = (0.0, 14.0, 31.0, 45.0)
MAIN = ("v0.7.0", "v0.7.0, reference step", "no cosine", "surface cosine")
FRICTION = ("surface cosine, side friction",)

Job = tuple[str, tuple[Any, ...]]


def jobs() -> list[Job]:
    out: list[Job] = []
    for name in SECTIONS:
        for dx in CELLS_M:
            for form in (*MAIN, *FRICTION):
                if dx <= 7.5:
                    out.append(("still", (name, dx, form)))
            for form in MAIN:
                out.append(("wave", (name, dx, form)))
                out.append(("dam", (name, dx, form)))
                if dx >= 15.0:
                    out.append(("swing", (name, dx, form)))
    for name in ("V, sides 1.0", "V, sides 0.3", "parabola", "trough 60 m, sides 1.0"):
        for dx in CELLS_M:
            for form in (*MAIN, "path cosine"):
                out.append(("slug", (name, dx, form, 0.0, 1.0e12, 20.0)))
            if dx >= 7.5:
                for form in (*MAIN, *FRICTION):
                    out.append(("slug", (name, dx, form, 0.0, 800.0, 150.0)))
                    out.append(("slug", (name, dx, form, 0.03, 800.0, 150.0)))
    for dx in (30.0, 15.0, 7.5):
        for form in (*MAIN, *FRICTION, "path cosine"):
            out.append(("slab", (dx, form)))
    valley_forms = ("v0.7.0", "surface cosine", "surface cosine, side friction")
    for name in V_NAMES:
        for form in valley_forms:
            out.append(("valley", (name, 0.0, 10.0, form, False)))
            for dx in (60.0, 30.0, 15.0):
                for angle in ANGLES:
                    out.append(("valley", (name, angle, dx, form, False)))
        for form in ("v0.7.0", "surface cosine"):
            for dx in (60.0, 30.0):
                for angle in ANGLES:
                    out.append(("valley", (name, angle, dx, form, True)))
    # Added after the results above were seen, and not in the plan: the steep V along the grid on
    # finer cells, to see whether the three forms go on parting as the sides are drawn better.
    for form in valley_forms:
        for dx in (7.5, 5.0):
            out.append(("valley", ("V, sides 1.0, slope 5%", 0.0, dx, form, False)))
    # Added after the independent check, and not in the plan: the drive across the grid and for
    # deeper flows, and the valleys at 60 and 30 m by the reference step without a switch.
    for dx, depth in (
        (60.0, 90.0),
        (60.0, 180.0),
        (30.0, 36.0),
        (30.0, 90.0),
        (15.0, 36.0),
        (7.5, 36.0),
    ):
        for angle in ANGLES:
            for form in ("v0.7.0", "surface cosine", "no cosine"):
                out.append(("across", (depth, angle, dx, form)))
    for name in V_NAMES:
        for dx in (60.0, 30.0):
            for angle in ANGLES:
                out.append(("valley", (name, angle, dx, "v0.7.0, reference step", False)))
    for dx in (60.0, 30.0, 15.0):
        for angle in ANGLES if dx > 15.0 else (0.0,):
            for form in valley_forms:
                out.append(("valley", (DEEP, angle, dx, form, False)))
    return out


RUNNERS: dict[str, Callable[..., dict[str, Any]]] = {
    "still": still_water,
    "wave": small_wave,
    "swing": swing,
    "dam": dam_break,
    "slug": slug,
    "slab": slab,
    "valley": valley,
    "across": across,
}


def cost(job: Job) -> float:
    """A rough order for the runs: the cheap ones first."""
    kind, args = job
    dx = (
        args[2]
        if kind == "across"
        else next(a for a in args if isinstance(a, float) and a in (*CELLS_M, 60.0, 10.0, 5.0))
    )
    return (1.0 / dx) ** 3 * (5.0 if kind == "valley" else 1.0) * (3.0 if kind == "swing" else 1.0)


def key(job: Job) -> str:
    return hashlib.sha256(json.dumps(job).encode()).hexdigest()[:16]


def one(packed: tuple[Job, str]) -> str:
    job, work = packed
    kind, args = job
    began = time.perf_counter()
    try:
        found: dict[str, Any] = RUNNERS[kind](*args)
    except Exception as error:  # a run that fails is a result, and the report counts it
        found = {"failed": f"{type(error).__name__}: {error}"}
    found = {
        "kind": kind,
        "args": list(args),
        "took_s": round(time.perf_counter() - began, 1),
    } | found
    Path(work, key(job) + ".json").write_text(json.dumps(found), encoding="utf-8")
    return kind


def run(work: Path, workers: int, only: str) -> None:
    work.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs() if not Path(work, key(j) + ".json").exists() and only in j[0]]
    todo.sort(key=cost)
    with Pool(workers) as pool:
        for done, _ in enumerate(pool.imap_unordered(one, [(j, str(work)) for j in todo]), 1):
            if done % 25 == 0 or done == len(todo):
                sys.stderr.write(f"{done} of {len(todo)}\n")


def report(work: Path, out: Path, tests: Path | None) -> None:
    rows, missing, failed = [], 0, 0
    for job in jobs():
        path = Path(work, key(job) + ".json")
        if not path.exists():
            missing += 1
            continue
        row = json.loads(path.read_text(encoding="utf-8"))
        failed += "failed" in row
        rows.append({k: (round(v, 5) if isinstance(v, float) else v) for k, v in row.items()})
    record = {
        "what": "exact cases and valley arrivals with the factor on gravity by four forms; "
        "reports/runout/SIDE_SLOPE_PLAN.md, sections 5.1 and 7",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "not": "NOT r.avaflow",
        "provenance": "simulated",
        "ground": "every bed is made up; no event, no corridor, no Langtang arrival or reach",
        "written_by": "an AI agent; no person has reviewed it",
        "forms": {name: list(switches) for name, switches in FORMS.items()},
        "runs_planned": len(jobs()),
        "runs_missing": missing,
        "runs_that_failed": failed,
        "processor_seconds": round(sum(r["took_s"] for r in rows)),
        "the solver's tests": {
            "what": "tests/unit/models/test_runout_solver{,_acceptance,_channels,_pools}.py with "
            "--runxfail under each setting (scripts/runout_mend_pytest_plugin.py); met and missed "
            "against v0.7.0 by the compiled step",
            "settings": json.loads(tests.read_text(encoding="utf-8")) if tests else None,
        },
        "runs": rows,
    }
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("what", choices=("run", "report", "count"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", default="")
    parser.add_argument("--tests", type=Path, help="met and missed tests by setting, as JSON")
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO / "reports" / "runout" / f"side_slope_v{SOLVER_VERSION}.json",
    )
    asked = parser.parse_args()
    if asked.what == "run":
        run(asked.work, min(asked.workers, 2), asked.only)
    elif asked.what == "report":
        report(asked.work, asked.out, asked.tests)
    else:
        sys.stderr.write(f"{len(jobs())} runs\n")


if __name__ == "__main__":
    main()
