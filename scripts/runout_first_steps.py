"""The slow start of the solver: what it does to an arrival, and the mends that were tried.

Writes small files into a work folder; `report` makes
`reports/runout/first_steps_v<solver version>.json` of them. The plan, with every definition and
limit, is `reports/runout/FIRST_STEPS_PLAN.md`; it was committed before this program existed.

**Every bed here is made up. No Langtang arrival or reach is read or used**, and no run is made on
the corridor or on an event of the benchmark. The solver's own files are not changed: a mend is a
switch of `serac.models.runout.solver_mend`. It is not r.avaflow. An AI agent wrote this, and no
person has reviewed it.

    nice -n 19 python scripts/runout_first_steps.py run --work DIR [--workers 3] [--only PART]
    python scripts/runout_first_steps.py report --work DIR [--tests DIR]

`run` skips the jobs already in DIR, so it can be stopped and started again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, suppress
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_independent_1d as independent  # noqa: E402
import runout_solver_mend as mend  # noqa: E402
from runout_solver_mend_report import tests_of  # noqa: E402

from serac.models.runout.comparison_cases import (  # noqa: E402
    CASES,
    Run,
    build,
    full_speed,
    speed_from_rest,
    time_scale,
)
from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION  # noqa: E402
from serac.models.runout.solver_mend import switched  # noqa: E402

F64 = NDArray[np.float64]
Result = dict[str, Any]
RECORD = f"reports/runout/first_steps_v{SOLVER_VERSION}.json"
CELLS_M = (60.0, 30.0)
NO_XI = 1e12
"""`xi` so large that the turbulent friction is nothing."""
EXACT, CENTRED = "exact friction", "centred drive"
MENDS: tuple[list[str], ...] = (
    [EXACT],
    [CENTRED],
    [EXACT, CENTRED],
    ["growth 0.45"],
    ["growth 0.1"],
    ["growth 0.05"],
    [EXACT, "growth 0.1"],
    [EXACT, CENTRED, "growth 0.1"],
)
"""The mends of section 4 of the plan. Short steps throughout are a CFL number and no switch."""


def setting(switches: list[str]) -> Any:
    """No switch is the compiled v0.7.0 as it ships."""
    return switched(*switches) if switches else ExitStack()


def sloping(slope: float, mu: float) -> tuple[float, float]:
    """`cos(theta)`, and what gravity has left after the Coulomb part, m/s2."""
    theta = math.atan(slope)
    return math.cos(theta), GRAVITY * (math.sin(theta) - mu * math.cos(theta))


# -- one column: E1 to E4 --------------------------------------------------------------------------

SHEET_M = 9000.0
READ_AT_M = 6000.0


def sheet(
    slope: float, depth: float, speed: float, dx: float, t_end: float, mu: float, xi: float,
    cfl: float, switches: list[str], see: Any,
) -> Any:  # fmt: skip
    """A wide sheet on an even slope. `see(t, speed in the middle, metres it has gone there)`.

    The ground is closed below, so what has passed the middle is what the lower part has gained.
    """
    x = (np.arange(round(SHEET_M / dx)) + 0.5) * dx
    rows = np.ones((3, 1))
    at = int(np.searchsorted(x, READ_AT_M))
    h = depth * np.ones_like(x) * rows
    below = float(h[1, at:].sum())

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        see(t, float(u[1, at]), (float(water[1, at:].sum()) - below) * dx / depth)

    with setting(switches):
        return ae.march(
            (SHEET_M - x) * slope * rows, h, t_end=t_end, dx=dx, hu=h * speed, mu=mu, xi=xi,
            cfl=cfl, probe=probe,
        )[0]  # fmt: skip


def run_start(
    slope: float, mu: float, xi: float, depth: float, dx: float, cfl: float, switches: list[str]
) -> Result:
    """From rest: speed after 10, 20 and 40 s against the formula at the time of the output, and
    how far the sheet has gone by then."""
    found: Result = {}
    turbulent = xi < NO_XI

    def see(t: float, u: float, gone: float) -> None:
        for want in (10.0, 20.0, 40.0):
            if t >= want and f"{want:g}" not in found:
                exact = speed_from_rest(t, slope, depth, mu, xi if turbulent else None)
                if turbulent:
                    scale = time_scale(slope, depth, mu, xi)
                    far = full_speed(slope, depth, mu, xi) * scale * math.log(math.cosh(t / scale))
                else:
                    far = exact * t / 2.0
                found[f"{want:g}"] = {
                    "t_s": t, "speed_error_percent": 100.0 * (u / exact - 1.0),
                    "gone_error_m": gone - far, "gone_exact_m": far,
                }  # fmt: skip

    end = sheet(slope, depth, 0.0, dx, 46.0, mu, xi, cfl, switches, see)
    # the last step is cut to end at 46 s, so a long step after 40 s is still seen
    return found | {"steps": end.steps}


def run_stop(
    slope: float, mu: float, speed: float, dx: float, cfl: float, switches: list[str]
) -> Result:
    """2 m deep and slower than friction lets it go: when it stops and how far it has gone."""
    depth, xi = 2.0, 500.0
    _, push = sloping(slope, mu)
    drag = GRAVITY / (xi * depth)
    own, scale = math.sqrt(-push / drag), 1.0 / math.sqrt(-push * drag)
    stops = scale * math.atan(speed / own)
    far = math.log(1.0 + (speed / own) ** 2) / (2.0 * drag)
    found: Result = {"stops_s": None}

    def see(t: float, u: float, gone: float) -> None:
        if found["stops_s"] is None:
            found["gone_m"] = gone
            if u == 0.0:
                found["stops_s"] = t

    end = sheet(slope, depth, speed, dx, stops * 1.5 + 20.0, mu, xi, cfl, switches, see)
    return found | {"stops_exact_s": stops, "gone_exact_m": far, "steps": end.steps}


# -- arrival down smooth valleys -------------------------------------------------------------------

HEAD_M = (300.0, 1300.0)
RELEASE_DEPTH_M = 20.0
DOWN_M = (2000.0, 5000.0, 10000.0, 20000.0, 40000.0)
XI = 500.0
VALLEYS = {"3 %": (0.03, 0.01), "5 %": (0.05, 0.02), "10 %": (0.1, 0.05), "20 %": (0.2, 0.1)}
"""Slope and `mu`."""
FLATTENS = "20 % flattening to 2.5 %"
FLATTENS_OVER_M = 10000.0
FLATTENS_MU = 0.02
VALLEY_NAMES = (*VALLEYS, FLATTENS)
GIVE_UP_S = 30000.0


def flattening(x: F64) -> F64:
    """The slope falls evenly from 0.2 to 0.025 over 10 km and stays there."""
    near = np.minimum(x, FLATTENS_OVER_M)
    return np.asarray(3000.0 - 0.025 * x - 0.175 * (near - near**2 / (2.0 * FLATTENS_OVER_M)))


def valley(name: str) -> ae.Row:
    slope, mu = VALLEYS.get(name, (0.0, FLATTENS_MU))
    length = HEAD_M[1] + DOWN_M[-1] + 1200.0
    ground = flattening if name == FLATTENS else (lambda x: (length - x) * slope)
    block = (*HEAD_M, RELEASE_DEPTH_M, 0.0)
    return ae.Row(ground, length, (block,), HEAD_M[1] + DOWN_M[0], mu, XI, GIVE_UP_S)


def run_valley(
    name: str, dx: float, scheme: str, cfl: float = 0.45, switches: list[str] | None = None,
    release_m: float = RELEASE_DEPTH_M, threshold_m: float = ae.THRESHOLD_M,
) -> Result:  # fmt: skip
    """Arrival at each station. On the valley that flattens there is no `cos(theta)` in either
    scheme; on an even slope the independent scheme is given it exactly."""
    row = valley(name)
    x, bed, h, q = ae.cells_of(row, dx)
    h = h * release_m / RELEASE_DEPTH_M
    watches = [ae.Slab(x, dx, HEAD_M[1] + far, threshold_m) for far in DOWN_M]
    count = {"steps": 0, "t": 0.0, "first_60_s": 0}

    def see(t: float, water: F64) -> bool:
        count["steps"] += 1
        count["first_60_s"] += t <= 60.0
        count["t"] = t
        for watch in watches:
            watch.see(t, water)
        return all(watch.arrival is not None for watch in watches)

    started = time.process_time()
    if scheme == "independent":
        slope = VALLEYS[name][0] if name in VALLEYS else 0.0
        cos = sloping(slope, 0.0)[0]
        with (
            mock.patch.object(independent, "XI", row.xi * cos),
            mock.patch.object(independent, "GRAVITY", GRAVITY * cos),
        ):
            march_independent(bed, h, q, dx, row.mu, see)
    else:
        rows = np.ones((3, 1))

        def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
            if see(t, water[1]):
                raise ae.Arrived

        with ExitStack() as stack:
            if name == FLATTENS:
                stack.enter_context(ae.no_cosine())
            stack.enter_context(setting(switches or []))
            with suppress(ae.Arrived):
                ae.march(bed * rows, h * rows, t_end=GIVE_UP_S, dx=dx, mu=row.mu, xi=row.xi,
                         cfl=cfl, probe=probe)  # fmt: skip
    return {
        "arrival_s": [watch.arrival for watch in watches],
        "steps": count["steps"],
        "steps_in_the_first_60_s": count["first_60_s"],
        "ran_to_s": count["t"],
        "processor_s": round(time.process_time() - started, 2),
    }


def run_reading(name: str, dx: float, station: int) -> Result:
    """Added after the plan. What it costs to read an arrival between two outputs a long step apart.

    One run with a CFL number of 0.025, seen at every output and at every 18th, which is as far
    apart as with 0.45. Each of the 18 places to begin gives an arrival; the flow is the same.
    """
    row, every = valley(name), 18
    x, bed, h, _ = ae.cells_of(row, dx)
    place = HEAD_M[1] + DOWN_M[station]
    whole, thinned = ae.Slab(x, dx, place), [ae.Slab(x, dx, place) for _ in range(every)]
    steps = {"n": 0}

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        whole.see(t, water[1])
        thinned[steps["n"] % every].see(t, water[1])
        steps["n"] += 1
        if all(watch.arrival is not None for watch in (whole, *thinned)):
            raise ae.Arrived

    rows = np.ones((3, 1))
    with ExitStack() as stack:
        if name == FLATTENS:
            stack.enter_context(ae.no_cosine())
        with suppress(ae.Arrived):
            ae.march(bed * rows, h * rows, t_end=GIVE_UP_S, dx=dx, mu=row.mu, xi=row.xi,
                     cfl=0.025, probe=probe)  # fmt: skip
    assert whole.arrival is not None
    later = [watch.arrival - whole.arrival for watch in thinned if watch.arrival is not None]
    return {
        "arrival_s": whole.arrival,
        "read_later_s": {"mean": float(np.mean(later)), "least": min(later), "most": max(later)},
    }


def march_independent(bed: F64, h: F64, q: F64, dx: float, mu: float, see: Any) -> None:
    """The steps of `ae.reference_row`, on the cells near water only: a wave crosses less than one
    cell a step, and the range is chosen again every 40 steps with 100 cells to spare."""
    bed, h, q = independent.between_walls(bed, h, q)
    t, steps, near = 0.0, 0, slice(0, h.size)
    while t < GIVE_UP_S:
        if steps % 40 == 0:
            wet = np.flatnonzero(h)
            near = slice(max(0, wet[0] - 100), min(h.size, wet[-1] + 101))
        b, h0, q0 = bed[near], h[near], q[near]
        root = np.sqrt(independent.GRAVITY * h0)
        fastest = float(np.max(np.abs(independent.velocity(h0, q0)) + root))
        dt = min(0.2 * dx / max(fastest, 1e-9), 5.0)
        h1, q1 = independent.advance(h0, q0, b, dx, dt, mu)
        h2, q2 = independent.advance(h1, q1, b, dx, dt, mu)
        h[near], q[near], t, steps = (h0 + h2) / 2.0, (q0 + q2) / 2.0, t + dt, steps + 1
        if see(t, h[2:-2]):
            return


# -- harm: rest, stopping, films, a bowl -----------------------------------------------------------


def line_run(
    bed: F64, h: F64, u: F64, dx: float, t_end: float, mu: float, xi: float, cfl: float,
    switches: list[str], probe: Any = None,
) -> Any:  # fmt: skip
    rows = np.ones((3, 1))
    with setting(switches):
        return ae.march(bed * rows, h * rows, t_end=t_end, dx=dx, hu=h * u * rows, mu=mu, xi=xi,
                        cfl=cfl, probe=probe)[0]  # fmt: skip


def run_rest(what: str, dx: float, switches: list[str]) -> Result:
    """An hour of water or a slab that should not move: the greatest speed and change of depth."""
    x = (np.arange(100) + 0.5) * dx
    length = 100 * dx
    if what == "lake":
        bed = 10.0 * np.cos(2.0 * np.pi * x / (23.0 * dx)) + 6.0 * np.sin(2.0 * np.pi * x / length)
        bed = bed + 3.0 * (np.arange(100) % 7 == 0)
        h, mu, xi = np.maximum(4.0 - bed, 0.0), 1e-9, 1e12
    else:
        # held at the share of `mu` that the name gives, on a slope of 20 %
        bed, mu, xi = (length - x) * 0.2, 0.2 / float(what.split()[-1]), 500.0
        h = np.where((x > 0.3 * length) & (x < 0.6 * length), 5.0, 0.0)
        if what.startswith("sheet"):
            h = np.full_like(x, 5.0)
    fastest = {"speed": 0.0}

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        inner = np.abs(u[1, 2:-2]) if what.startswith("sheet") else np.abs(u[1])
        fastest["speed"] = max(fastest["speed"], float(inner.max()))

    end = line_run(bed, h, np.zeros_like(h), dx, 3600.0, mu, xi, 0.45, switches, probe)
    change = np.abs(end.final_depth[1] - h)
    if what.startswith("sheet"):
        change = change[2:-2]
    return {"fastest_m_s": fastest["speed"], "largest_change_m": float(change.max())}


def run_out(
    slope: float, mu: float, depth: float, dx: float, cfl: float, switches: list[str]
) -> Result:
    """A slab released on a slope 1,800 m long runs out on level ground and stops there."""
    n = round(9000.0 / dx)
    x = (np.arange(n) + 0.5) * dx
    bed = np.maximum(1800.0 - x, 0.0) * slope
    h = np.where((x > 300.0) & (x < 900.0), depth, 0.0)
    last = {"moves_s": 0.0}

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        if float((water[1] * np.abs(u[1])).sum()) > 1e-6 * float(h.sum()):
            last["moves_s"] = t

    end = line_run(bed, h, np.zeros_like(h), dx, 3600.0, mu, XI, cfl, switches, probe)
    left = end.final_depth[1]
    wet = x[left > 0.1]
    return last | {
        "front_m": float(wet.max() + dx / 2.0),
        "tail_m": float(wet.min() - dx / 2.0),
        "centre_m": float((left * x).sum() / left.sum()),
        "deepest_m": float(left.max()),
        "mass_error": end.mass_balance["relative_error"],
        "steps": end.steps,
    }


def run_film(slope: float, depth: float, speed: float, dx: float, switches: list[str]) -> Result:
    """A film with a front, dry ground below it: how fast it ever goes, against the larger of its
    start and the full speed of its own depth. The plan said from 1 cm, but the
    solver moves nothing thinner than 2 cm, whatever is switched, so the thinnest is 2.5 cm."""
    x = (np.arange(100) + 0.5) * dx
    h = np.where(x < 50 * dx, depth, 0.0)
    mu = slope / 4.0
    fastest = {"speed": 0.0, "deepest": depth}

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        fastest["speed"] = max(fastest["speed"], float(np.abs(u[1]).max()))
        fastest["deepest"] = max(fastest["deepest"], float(water[1].max()))

    bed = (100 * dx - x) * slope
    end = line_run(bed, h, np.full_like(x, speed), dx, 300.0, mu, XI, 0.45, switches, probe)
    full = full_speed(slope, fastest["deepest"], mu, XI)
    return {
        "fastest_m_s": fastest["speed"],
        "allowed_m_s": max(speed, full),
        "clipped_steps": end.flags.velocity_clipped_steps,
        "mass_error": end.mass_balance["relative_error"],
    }


def run_bowl(dx: float, switches: list[str]) -> Result:
    """Water without friction that swings in a parabola, for ten periods: energy above the least
    it can have, as a share of what it had at the start."""
    length, deep, across = 120 * dx, 10.0, 30 * dx
    x = (np.arange(120) + 0.5) * dx - length / 2.0
    bed = deep * (x / across) ** 2
    # the exact surface of a planar swing (Thacker 1981), at rest at the turning point
    shift = across / 4.0
    h = np.maximum(deep + deep * (2.0 * shift * x - shift**2) / across**2 - bed, 0.0)
    still = np.maximum(deep - bed, 0.0)
    least = float((GRAVITY * (still * bed + still**2 / 2.0)).sum())
    first = float((GRAVITY * (h * bed + h**2 / 2.0)).sum())
    seen = {"most": first}
    period = 2.0 * math.pi / math.sqrt(2.0 * GRAVITY * deep / across**2)
    passes: list[float] = []
    before = [0.0, 1.0]

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        d = water[1]
        now = float((GRAVITY * (d * bed + d**2 / 2.0) + d * u[1] ** 2 / 2.0).sum())
        seen["most"] = max(seen["most"], now)
        seen["last"] = now
        centre = float((d * x).sum() / d.sum())
        if before[1] > 0.0 >= centre:
            passes.append(before[0] + (t - before[0]) * before[1] / (before[1] - centre))
        before[:] = [t, centre]

    with ae.no_cosine():
        line_run(bed, h, np.zeros_like(h), dx, 10.0 * period, 1e-9, 1e12, 0.45, switches, probe)
    span = (passes[-1] - passes[0]) / (len(passes) - 1)
    return {
        "most_energy": (seen["most"] - least) / (first - least),
        "energy_at_the_end": (seen["last"] - least) / (first - least),
        "period_error_percent": 100.0 * (span / period - 1.0),
    }


# -- the tests that a mend lost, by v0.7.0 with shorter steps (added after the plan) ---------------

LOST: dict[str, tuple[str, str, Result]] = {
    "pools that should hold": (
        "test_runout_solver_pools",
        "test_pools_that_should_hold_water_back_do_not_let_it_through_sooner",
        {},
    ),
    "steep smooth bed": (
        "test_runout_solver_acceptance",
        "test_a_smooth_bed_steeper_than_it_is_deep_arrives_on_time",
        {"dx": 60.0},
    ),
    "stopped deposit": (
        "test_runout_solver_channels",
        "test_the_deposit_of_a_stopped_flow_does_not_creep",
        {},
    ),
    "terminal speed": (
        "test_runout_solver_channels",
        "test_v04_terminal_speed_converges_at_fixed_channel_width",
        {"kind": "open"},
    ),
    "a cell that empties": (
        "test_runout_solver_acceptance",
        "test_a_cell_that_empties_keeps_no_more_speed_than_the_fall_gives",
        {"seed": 0, "relief": 20.0},
    ),
}


def run_lost(test: str, cfl: float, switches: list[str]) -> Result:
    """One test, with the CFL number that it does not name set to `cfl`. Its message if missed."""
    import importlib

    module, name, options = LOST[test]
    function = getattr(importlib.import_module(module), name)
    message = ""
    # the module of `march` may be loaded under two names, and each has its own
    names = [name for name in sys.modules if name.endswith("test_runout_solver_channels")]
    with ExitStack() as stack:
        for each in names:
            kept = sys.modules[each].march.__kwdefaults__
            stack.enter_context(mock.patch.dict(kept, {"cfl": cfl}))
        stack.enter_context(setting(switches))
        try:
            function(**options)
        except AssertionError as error:
            message = " ".join(str(error).split())[:200] or "missed"
        if test == "pools that should hold":
            pools = importlib.import_module(module)
            arrival = pools.pool_arrival(60.0, *pools.BEDS["4 m, 560 m"])
            return {"met": not message, "message": message, "arrival_s": arrival}
    return {"met": not message, "message": message}


# -- what the second agent found, run again here (added after the plan) ----------------------------


def run_known(dx: float, cfl: float, switches: list[str]) -> Result:
    """The known error that had to come back first: case A2 after 10 s, against the formula."""
    row = CASES["A2"]
    ground = build(Run(row, round(dx), ""))
    middle = ground.bed.shape[0] // 2
    at = int(np.nanargmin(np.abs(ground.along[middle] - row.read_at_m)))
    with setting(switches):
        result, u, _, _ = ae.march(
            ground.bed, ground.depth, t_end=10.0, dx=dx, mu=row.mu, xi=row.xi, cfl=cfl,
            mask=ground.channel,
        )  # fmt: skip
    exact = speed_from_rest(10.0, row.slope, row.depth_m, row.mu, row.xi)
    return {"steps": result.steps, "speed_error_pct": 100.0 * (float(u[middle, at]) / exact - 1.0)}


def run_moved_pools(moved_m: float, cfl: float, switches: list[str]) -> Result:
    """The bed of the lost test of the pools, with the grid laid elsewhere, and run for an hour."""
    import importlib

    pools = importlib.import_module("test_runout_solver_pools")
    # the module of `march` may be loaded under two names, and each has its own
    names = [name for name in sys.modules if name.endswith("test_runout_solver_channels")]
    with ExitStack() as stack:
        for each in names:
            kept = sys.modules[each].march.__kwdefaults__
            stack.enter_context(mock.patch.dict(kept, {"cfl": cfl}))
        stack.enter_context(setting(switches))
        arrival = pools.pool_arrival(60.0, *pools.BEDS["4 m, 560 m"], moved=moved_m, t_end=3600.0)
    return {"arrival_s": arrival if math.isfinite(arrival) else None}


def run_depths(name: str, dx: float, cfl: float, switches: list[str]) -> Result:
    """Arrival 2 km down by the depth that counts as one. The plan's is 0.5 m."""
    row = valley(name)
    x, bed, h, _ = ae.cells_of(row, dx)
    watches = [ae.Slab(x, dx, HEAD_M[1] + DOWN_M[0], depth) for depth in DEPTHS_M]
    rows = np.ones((3, 1))

    def probe(t: float, dt: float, water: F64, u: F64, v: F64) -> None:
        for watch in watches:
            watch.see(t, water[1])
        if all(watch.arrival is not None for watch in watches):
            raise ae.Arrived

    with ExitStack() as stack:
        if name == FLATTENS:
            stack.enter_context(ae.no_cosine())
        stack.enter_context(setting(switches))
        with suppress(ae.Arrived):
            ae.march(
                bed * rows, h * rows, t_end=900.0, dx=dx, mu=row.mu, xi=row.xi, cfl=cfl, probe=probe
            )
    return {"depths_m": list(DEPTHS_M), "arrival_s": [watch.arrival for watch in watches]}


DEPTHS_M = (0.03, 0.5, 2.0, 4.0)


# -- cost ------------------------------------------------------------------------------------------


def run_time(cells: int, switches: list[str]) -> Result:
    """Processor time a step on a square of `cells` cells a side, all wet, by the reference step."""
    dx = 30.0
    y, x = np.mgrid[:cells, :cells] * dx
    bed = (cells * dx - x) * 0.1 + 0.05 * np.abs(y - cells * dx / 2.0)
    rng = np.random.default_rng(0)
    h = 5.0 + rng.random(bed.shape)
    costs = []
    for _ in range(3):
        with setting(switches or ["plain"]):
            started = time.process_time()
            end = ae.march(bed, h, t_end=60.0, dx=dx, mu=0.05, xi=500.0)[0]
            costs.append((time.process_time() - started) / end.steps)
    return {"ms_per_step": [round(1e3 * each, 3) for each in sorted(costs)], "steps": end.steps}


# -- jobs ------------------------------------------------------------------------------------------

JOBS: dict[str, Any] = {
    "start": run_start,
    "stop": run_stop,
    "valley": run_valley,
    "reading": run_reading,
    "rest": run_rest,
    "run out": run_out,
    "film": run_film,
    "bowl": run_bowl,
    "time": run_time,
    "lost": run_lost,
    "known": run_known,
    "moved pools": run_moved_pools,
    "depths": run_depths,
    "pass": mend.run_pass,
    "pool": mend.run_pool,
    "flight": mend.run_flight,
    "trap": mend.run_trap,
}
Job = tuple[str, str, str]


def job(part: str, kind: str, /, **options: Any) -> Job:
    return part, kind, json.dumps(options, sort_keys=True)


def key_of(this: Job) -> str:
    return hashlib.sha256(f"{this[1]} {this[2]}".encode()).hexdigest()[:20]


Setting = tuple[float, list[str]]
SETTINGS: tuple[Setting, ...] = (
    (0.45, []),
    (0.2, []),
    (0.1, []),
    (0.05, []),
    (0.025, []),
    *((0.45, names) for names in MENDS),
)


def columns() -> Iterator[Job]:
    for cfl, switches in SETTINGS:
        for dx in CELLS_M:
            same: Result = {"dx": dx, "cfl": cfl, "switches": switches}
            for slope in (0.03, 0.05, 0.1, 0.2, 0.3):
                for share in (0.1, 0.5):
                    for depth in (2.0, 10.0):
                        yield job("E1", "start", slope=slope, mu=round(slope * share, 6), xi=XI,
                                  depth=depth, **same)  # fmt: skip
            yield job("E2", "start", slope=0.2, mu=0.1, xi=NO_XI, depth=2.0, **same)
            for speed in (5.0, 15.0):
                for slope, mu in ((0.0, 0.05), (0.0, 0.2), (0.05, 0.1)):
                    yield job("E3", "stop", slope=slope, mu=mu, speed=speed, **same)
            for mu in (0.1, 0.02):
                yield job("E4", "start", slope=0.2, mu=mu, xi=XI, depth=0.05, **same)


SHORT_FOR_S = (30, 60, 120)


def valleys() -> Iterator[Job]:
    for name in VALLEY_NAMES:
        for dx in CELLS_M:
            for cfl, switches in SETTINGS:
                yield job("V", "valley", name=name, dx=dx, scheme="solver", cfl=cfl,
                          switches=switches)  # fmt: skip
            yield job("V", "reading", name=name, dx=dx, station=0)
            for seconds in SHORT_FOR_S:
                yield job("V", "valley", name=name, dx=dx, scheme="solver", cfl=0.45,
                          switches=[f"early {seconds}"])  # fmt: skip


def references() -> Iterator[Job]:
    for name in VALLEY_NAMES:
        for dx, cfl in ((15.0, 0.05), (7.5, 0.05), (3.75, 0.1)):
            yield job("R", "valley", name=name, dx=dx, scheme="solver", cfl=cfl, switches=[])
        for dx in (7.5, 3.75, 1.875):
            yield job("R", "valley", name=name, dx=dx, scheme="independent")


HARM: tuple[list[str], ...] = ([], *MENDS)


def harms() -> Iterator[Job]:
    for switches in HARM:
        for dx in CELLS_M:
            for what in ("lake", "slab at 0.5", "slab at 0.99", "sheet at 0.5", "sheet at 0.99"):
                yield job("H rest", "rest", what=what, dx=dx, switches=switches)
            for slope in (0.05, 0.3):
                for depth in (0.025, 0.05, 0.1):
                    for speed in (0.0, 20.0):
                        yield job("H film", "film", slope=slope, depth=depth, speed=speed, dx=dx,
                                  switches=switches)  # fmt: skip
            yield job("H bowl", "bowl", dx=dx, switches=switches)
    for cfl, switches in (*((0.45, s) for s in HARM), (0.025, [])):
        for dx in (60.0, 30.0, 7.5):
            if dx == 7.5 and switches:
                continue
            for slope, mu in ((0.2, 0.05), (0.2, 0.1), (0.5, 0.2)):
                for depth in (2.0, 10.0):
                    yield job("H stop", "run out", slope=slope, mu=mu, depth=depth, dx=dx, cfl=cfl,
                              switches=switches)  # fmt: skip


FAULT_SHARES = (0.0, 0.5, *mend.NEAR_THE_TOP, 1.2)


def faults() -> Iterator[Job]:
    for name in mend.PASS_NAMES:
        for share in FAULT_SHARES:
            yield job("F", "pass", name=name, share=share, dx=3.75, scheme="reference", switches=[])
    for name in (mend.POOL, "no waves"):
        yield job("F", "pool", name=name, dx=3.75, scheme="reference", switches=[])
    for name in mend.FLIGHT_NAMES:
        for even in (False, True):
            yield job("F", "flight", name=name, dx=3.75, scheme="reference", switches=[],
                      even=even)  # fmt: skip
    for switches in HARM:
        for dx in CELLS_M:
            same: Result = {"dx": dx, "scheme": "solver", "switches": switches}
            for name in mend.PASS_NAMES:
                for share in FAULT_SHARES:
                    yield job("F", "pass", name=name, share=share, **same)
            for name in (mend.POOL, "no waves"):
                yield job("F", "pool", name=name, **same)
            for name in mend.FLIGHT_NAMES:
                for even in (False, True):
                    yield job("F", "flight", name=name, even=even, **same)


TRAP_MENDS: tuple[list[str], ...] = ([], [EXACT], [EXACT, CENTRED], ["growth 0.1"])


def traps() -> Iterator[Job]:
    for height, slope, mu, offset, count in mend.ev.SLAB_TRAPS:
        for switches in TRAP_MENDS:
            yield job("S", "trap", height=height, slope=slope, mu=mu, offset=offset, slabs=count,
                      switches=switches)  # fmt: skip


def times() -> Iterator[Job]:
    for cells in (60, 200):
        for switches in ([], [EXACT], [CENTRED], [EXACT, CENTRED], ["plain", "growth 0.1"]):
            yield job("T", "time", cells=cells, switches=switches)


def lost() -> Iterator[Job]:
    for test in LOST:
        for cfl in (0.45, 0.3, 0.2, 0.1, 0.05):
            yield job("L", "lost", test=test, cfl=cfl, switches=[])


def checks() -> Iterator[Job]:
    exact, centred = ["exact friction"], ["centred drive"]
    for dx in (60.0, 30.0):
        for cfl in (0.45, 0.2, 0.1, 0.05):
            yield job("C", "known", dx=dx, cfl=cfl, switches=[])
        for name in VALLEY_NAMES:
            for cfl in (0.45, 0.2, 0.025):
                yield job("C", "depths", name=name, dx=dx, cfl=cfl, switches=[])
            for mended in (exact, centred, exact + centred):
                yield job("C", "depths", name=name, dx=dx, cfl=0.45, switches=mended)
    for until in (60, 70, 75, 78, 80):
        yield job("C", "depths", name="20 %", dx=60.0, cfl=0.45, switches=[f"early {until}"])
    for moved in (0.0, 15.0, 30.0, 45.0):
        for cfl in (0.45, 0.3, 0.2, 0.1):
            yield job("C", "moved pools", moved_m=moved, cfl=cfl, switches=[])
        for mended in (exact, centred, exact + centred):
            yield job("C", "moved pools", moved_m=moved, cfl=0.45, switches=mended)


PARTS = {
    "E": columns, "V": valleys, "R": references, "H": harms, "F": faults, "S": traps, "T": times,
    "L": lost, "C": checks,
}  # fmt: skip


def every_job(only: str | None = None) -> list[Job]:
    found: dict[str, Job] = {}
    for part, jobs in PARTS.items():
        if only is None or part == only:
            for this in jobs():
                found.setdefault(key_of(this), this)
    return list(found.values())


def carry_out(this: Job) -> tuple[Job, Result, float]:
    started = time.process_time()
    try:
        result = JOBS[this[1]](**json.loads(this[2]))
    except Exception as error:  # a switch can break a run; that is a result, and it is kept
        result = {"failed": f"{type(error).__name__}: {error}"}
    return this, result, time.process_time() - started


def run(work: Path, workers: int, only: str | None) -> int:
    work.mkdir(parents=True, exist_ok=True)
    waiting = [this for this in every_job(only) if not (work / f"{key_of(this)}.json").exists()]
    waiting.sort(key=lambda this: -float(json.loads(this[2]).get("dx", 7.5)))
    done = 0
    with Pool(workers) as pool:
        for this, result, seconds in pool.imap_unordered(carry_out, waiting):
            record = {
                "part": this[0], "kind": this[1], "options": json.loads(this[2]),
                "result": result, "processor_s": round(seconds, 1),
                "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
            }  # fmt: skip
            path = work / f"{key_of(this)}.json"
            path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
            done += 1
            sys.stdout.write(f"{done}/{len(waiting)} {this[1]} {this[2][:120]} {seconds:.0f} s\n")
            sys.stdout.flush()
    return done


# -- the record ------------------------------------------------------------------------------------


def small(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.6g}")
    if isinstance(value, dict):
        return {k: small(v) for k, v in value.items()}
    if isinstance(value, list):
        return [small(v) for v in value]
    return value


def name_of(options: Result) -> str:
    """A setting by what differs from v0.7.0."""
    parts = list(options.get("switches") or [])
    if options.get("cfl", 0.45) != 0.45:
        parts.append(f"CFL {options['cfl']:g}")
    return ", ".join(parts) or "v0.7.0"


NOT_OF_THE_CASE = ("switches", "cfl", "dx", "scheme")


def gathered(runs: list[Result], kind: str) -> Result:
    """`case -> cells -> setting -> result`."""
    found: Result = {}
    for this in runs:
        if this["kind"] != kind:
            continue
        options = this["options"]
        rest = {k: v for k, v in sorted(options.items()) if k not in NOT_OF_THE_CASE}
        case = ", ".join(f"{k} {v}" for k, v in rest.items())
        cells = f"{options['dx']:g} m" if "dx" in options else "all cells"
        who = "independent scheme" if options.get("scheme") in ("independent", "reference") else ""
        found.setdefault(case, {}).setdefault(cells, {})[who or name_of(options)] = this["result"]
    return dict(sorted(found.items()))


def report(work: Path, tests: Path | None) -> Result:
    runs = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(work.glob("*.json"))]
    record: Result = {
        "provenance": "simulated",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_first_steps.py",
        "plan": "reports/runout/FIRST_STEPS_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "solver_source_sha256": ae.solver_source_sha256(),
        "what_it_is": "Runs on made-up ground that measure the slow start of the solver, what it "
        "does to an arrival, and mends that were tried as switches "
        "(src/serac/models/runout/solver_mend.py). No switch is a solver version. Not r.avaflow. "
        "No Langtang arrival or reach was read or used. AI agents made it; no person has reviewed "
        "it.",
        "stations_m_below_the_release": list(DOWN_M),
        "runs": len(runs),
        "runs_that_failed": sum(1 for this in runs if "failed" in this["result"]),
        "processor_minutes": round(sum(this["processor_s"] for this in runs) / 60.0, 1),
    }
    for kind in JOBS:
        record[kind] = small(gathered(runs, kind))
    record["the solver's tests"] = tests_of(tests)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "list", "report"])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--only", choices=list(PARTS))
    parser.add_argument("--tests", type=Path)
    parser.add_argument("--out", type=Path, default=REPO / RECORD)
    options = parser.parse_args()
    if options.command == "report":
        found = report(options.work, options.tests)
        options.out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
        sys.stdout.write(f"wrote {options.out}\n")
        return
    if options.command == "list":
        waiting = every_job(options.only)
        left = [t for t in waiting if not (options.work / f"{key_of(t)}.json").exists()]
        sys.stdout.write(f"{len(waiting)} jobs, {len(left)} of them not yet run\n")
        return
    sys.stdout.write(f"{run(options.work, options.workers, options.only)} jobs run\n")


if __name__ == "__main__":
    main()
