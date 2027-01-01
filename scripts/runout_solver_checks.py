"""What was not measured when solver v0.7.0 was accepted: four checks on made-up water.

The plan, and how each is judged, is in `reports/runout/SOLVER_CHECKS.md`, committed before any
result.

- `step`: the plain and the compiled step on the ground of the corridor, compared at every step.
  Only depths and velocities are compared. The arrival field is not opened, and no arrival, reach or
  place is printed or written. Writes `step_equality_v<version>.json`.
- `speeds`: speed in straight channels that cross the grid, at 60 and 30 m cells (gap 180). Writes
  `oblique_speeds_v<version>.json`.
- `places`: the seven beds with drops, moved by quarters of a cell (gap 186). Writes
  `drop_places_v<version>.json`.
- `walls`: the reference of the stored errors over drops with and without a wall at its upper end.
  Not planned: `places` found it. Writes `drop_reference_wall_v<version>.json`.
- `pools`: pools in a channel at 45 degrees (ADR-0030, item 7). Writes
  `diagonal_pools_v<version>.json`. `more` adds longer runs and other places of the grid, which
  the review asked for: `diagonal_pools_more_v<version>.json`.

    python scripts/runout_solver_checks.py CHECK [--workers 3] [--tree DIR]

`--tree` names another checkout, whose solver and test beds are then used in place of this one's. It
is how v0.6.0 is measured: `git archive 917f30d src tests | tar -x -C DIR`, outside this repository.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import math
import queue
import statistics
import sys
import threading
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "runout"


def use(tree: Path) -> None:
    """Import the solver and the test beds of `tree`. Has to come before any import of either."""
    for folder in (REPO / "scripts", tree / "tests" / "unit" / "models", tree, tree / "src"):
        sys.path.insert(0, str(folder))
    # now, because the other scripts put this repository's test beds first on the path
    importlib.import_module("test_runout_solver_acceptance")
    importlib.import_module("tests.unit.models.test_runout_solver_acceptance")
    solver = importlib.import_module("serac.models.runout.solver")

    if not Path(solver.__file__).is_relative_to(tree):
        raise RuntimeError(f"the solver was imported from {solver.__file__}, not from {tree}")


def write(name: str, content: Mapping[str, Any]) -> None:
    from serac.models.runout import solver, solver_kernel
    from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

    head = {
        "provenance": "simulated",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "scripts/runout_solver_checks.py",
        "plan": "reports/runout/SOLVER_CHECKS.md",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "solver_files_sha256": {
            Path(module.__file__).name: hashlib.sha256(
                Path(module.__file__).read_bytes()
            ).hexdigest()
            for module in (solver, solver_kernel)
        },
    }
    path = OUT / f"{name}_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps({**head, **content}, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {path.relative_to(REPO)}\n")


# -- 1. the plain and the compiled step on the corridor --------------------------------------------

STEPS = {
    ("scattered water", 30.0): 30,
    ("scattered debris", 30.0): 30,
    ("scattered water", 60.0): 200,
    ("scattered debris", 60.0): 200,
    ("one mass", 30.0): 150,
    ("one mass", 60.0): 200,
}
PATCHES = 400
SEED = 20261231


def scattered(ground: Any, dx: float, films: bool) -> tuple[Any, Any, Any]:
    """Patches of moving water over the whole domain, so that every kind of ground is under some."""
    draw = np.random.default_rng(SEED)
    cells = np.argwhere(ground.domain_mask)
    h = np.zeros(ground.domain_mask.shape)
    hu, hv = np.zeros_like(h), np.zeros_like(h)
    for row, col in cells[draw.choice(len(cells), PATCHES, replace=False)]:
        radius, depth = draw.uniform(120.0, 600.0), 10.0 ** draw.uniform(0.0, 1.5)
        if films and draw.random() < 0.4:
            depth = 10.0 ** draw.uniform(-3.0, -0.5)
        speed, way = draw.uniform(0.0, 25.0), draw.uniform(0.0, 2.0 * math.pi)
        far = math.ceil(radius / dx)
        rows = slice(max(row - far, 0), row + far + 1)
        cols = slice(max(col - far, 0), col + far + 1)
        y, x = np.mgrid[rows, cols][:, : h[rows, cols].shape[0], : h[rows, cols].shape[1]]
        patch = np.hypot(y - row, x - col) * dx <= radius
        h[rows, cols][patch] = depth
        hu[rows, cols][patch] = depth * speed * math.cos(way)
        hv[rows, cols][patch] = depth * speed * math.sin(way)
    inside = ground.domain_mask
    return h * inside, hu * inside, hv * inside


def lockstep(kind: str, dx: float, steps: int, *, nudge: bool = False) -> dict[str, Any]:
    """Both steps from one start, side by side, every depth and velocity compared after each step.

    `nudge` moves one depth of the compiled start by its last digit: a comparison that calls that
    equal is worth nothing.
    """
    from runout_connectivity_report import ground_to_run_on

    from serac.models.runout import solver as module
    from serac.models.runout.params import SolverSettings, VoellmyParameters
    from serac.models.runout.release import emplace_release

    ground = ground_to_run_on(REPO, None, dx, "links")
    debris = kind != "scattered water"
    parameters = VoellmyParameters(
        release_volume_m3=5.6e7,
        ice_fraction=0.4,
        release_elevation_band_m=(4000.0, 4500.0),
        entrainment_coefficient=1e-4 if debris else 0.0,
        mu=0.05 if debris else 0.005,
        xi_m_s2=1000.0,
        critical_shear_pa=1000.0,
    )
    if kind == "one mass":
        h = np.array(emplace_release(ground, parameters).depth, dtype=np.float64)
        hu, hv = np.zeros_like(h), np.zeros_like(h)
    else:
        h, hu, hv = scattered(ground, dx, films=not debris)

    def solver(compiled: bool) -> Any:
        return module.VoellmySolver(
            bed=np.asarray(ground.elevation, dtype=np.float64),
            domain_mask=ground.domain_mask,
            outflow_mask=ground.outflow_mask,
            erodible_depth=np.asarray(ground.erodible_depth, dtype=np.float64),
            parameters=parameters,
            settings=SolverSettings(
                resolution_m=dx,
                max_time_s=1e6,
                max_steps=steps,
                stop_when_dry=False,
                stop_kinetic_fraction=0.0,
            ),
            compiled=compiled,
        )

    plain, fast = solver(False), solver(True)
    calls = {"plain": 0, "compiled": 0}

    def counted(name: str, real: Any) -> Any:
        def call(*args: Any) -> Any:
            calls[name] += 1
            return real(*args)

        return call

    # each may take only its own step, or the two would agree for no reason
    plain._stage = counted("plain", plain._stage)
    fast._compiled_stage = counted("compiled", fast._compiled_stage)
    plain._compiled_stage = fast._stage = None

    start = h.copy()
    if nudge:
        cell = np.unravel_index(np.argmax(start), start.shape)
        start[cell] = np.nextafter(start[cell], np.inf)
    states: queue.Queue[Any] = queue.Queue(maxsize=2)
    given_up = threading.Event()
    ended: dict[str, Any] = {}

    def hand_over(item: Any) -> None:
        while not given_up.is_set():
            try:
                return states.put(item, timeout=1.0)
            except queue.Full:
                continue

    def run_fast() -> None:
        try:
            ended["result"] = fast.run(
                start,
                initial_hu=hu,
                initial_hv=hv,
                observers=[lambda t, dt, h, u, v: hand_over((t, dt, h.copy(), u, v))],
            )
        except Exception as error:
            ended["error"] = error
        hand_over(None)

    whole = {s: module._corner_slope(plain.wall_bed, plain.planar_steps, s) for s in (1.0, -1.0)}
    uneven = {
        s: plain.may_open[s] & (np.abs(plain.corner_slopes[s]) < np.abs(whole[s]) - 1e-9)
        for s in whole
    }
    seen: dict[str, Any] = dict.fromkeys(("steps", "values", "wet", "bank", "uneven"), 0)
    seen |= {"largest": 0.0, "first": None}

    def compare(t: float, dt: float, h: Any, u: Any, v: Any) -> None:
        other = states.get(timeout=600.0)
        if other is None:
            raise RuntimeError("the compiled run ended first") from ended.get("error")
        seen["steps"] += 1
        same = (t, dt) == other[:2]
        for mine, its in zip((h, u, v), other[2:], strict=True):
            seen["values"] += mine.size
            if not np.array_equal(mine, its):
                same = False
                seen["largest"] = max(seen["largest"], float(np.abs(mine - its).max()))
        if not same and seen["first"] is None:
            seen["first"] = seen["steps"]
        wet = h > 0.0
        seen["wet"] += int(wet.sum())
        for side, cells in uneven.items():
            upper, lower = (
                (wet[:-1, :-1], wet[1:, 1:]) if side > 0.0 else (wet[:-1, 1:], wet[1:, :-1])
            )
            seen["uneven"] += int((cells & (upper | lower)).sum())

    real_widths = module._bank_widths

    def widths(h: Any, exchanged: Any) -> Any:
        found = real_widths(h, exchanged)
        away = np.zeros(h.shape, dtype=bool)
        away[:-1] |= np.abs(found[0][0] - 1.0) > 1e-9
        away[:, :-1] |= np.abs(found[0][1] - 1.0) > 1e-9
        seen["bank"] += int((away & (h > 0.0)).sum())
        return found

    thread = threading.Thread(target=run_fast, daemon=True)
    thread.start()
    module._bank_widths = widths
    try:
        slow = plain.run(h, initial_hu=hu, initial_hv=hv, observers=[compare])
    finally:
        module._bank_widths = real_widths
        given_up.set()
    thread.join()
    if "error" in ended:
        raise ended["error"]
    result = ended["result"]
    ends = {
        name: bool(np.array_equal(getattr(slow, name), getattr(result, name)))
        for name in ("final_depth", "max_depth", "max_speed")
    } | {
        name: getattr(slow, name) == getattr(result, name)
        for name in (
            "steps",
            "entrained_volume_m3",
            "outflow_volume_m3",
            "final_volume_m3",
            "flags",
        )
    }
    if calls != {"plain": slow.steps, "compiled": slow.steps}:
        raise RuntimeError(f"stages taken: {calls} in {slow.steps} steps")
    return {
        "water": kind,
        "cells_m": dx,
        "grid": list(h.shape),
        "one_depth_nudged": nudge,
        "steps": seen["steps"],
        "values_compared": seen["values"],
        "equal_at_every_step": seen["first"] is None,
        "first_step_that_differs": seen["first"],
        "largest_difference_m_or_m_s": seen["largest"],
        "equal_at_the_end": ends,
        "wet_cells_mean": round(seen["wet"] / seen["steps"]),
        "bank_rule_acts_on_cells_mean": round(seen["bank"] / seen["steps"]),
        "wet_corners_with_an_uneven_fall_mean": round(seen["uneven"] / seen["steps"]),
    }


def step(workers: int) -> None:
    from runout_connectivity_report import ground_to_run_on

    cases = [(kind, dx, steps, False) for (kind, dx), steps in STEPS.items()]
    cases.append(("scattered debris", 60.0, 20, True))
    rows = many(_lockstep, cases, workers)
    write(
        "step_equality",
        {
            "note": "Water made up, on the elevation of the corridor. Depths and velocities only: "
            "the arrival field was not opened, and no arrival, reach or place is here.",
            "dem_sha256": ground_to_run_on(REPO, None, 60.0, "links").dem_sha256,
            "seed": SEED,
            "patches": PATCHES,
            "runs": [row for row in rows if not row["one_depth_nudged"]],
            "a_start_that_differs_in_one_last_digit": rows[-1],
        },
    )


def _lockstep(case: tuple[str, float, int, bool]) -> dict[str, Any]:
    return lockstep(*case[:3], nudge=case[3])


# -- 2. speed in channels that cross the grid ------------------------------------------------------

ANGLES = (45.0, 36.87, 26.565, 14.036, 5.711)
WIDTHS_M = (240.0, 120.0)


def _speed(case: tuple[float, float, float]) -> tuple[float, float]:
    from test_runout_solver_channels import oblique_channel

    angle, width, dx = case
    return oblique_channel(angle, width, "open", dx=dx)


def speeds(workers: int) -> None:
    cases = [(a, w, dx) for dx in (60.0, 30.0) for w in WIDTHS_M for a in ANGLES]
    found = dict(zip(cases, many(_speed, cases, workers), strict=True))
    write(
        "oblique_speeds",
        {
            "setup": "slope 3%, 8 m deep, mu 0.005, xi 1000 m/s2, banks of 150 m, started at the "
            "analytic speed, read after 150 s: oblique_channel() of the solver's tests",
            "speed_in_oblique_channels_over_the_analytic": {
                f"{dx:g} m cells": {
                    f"{w:g} m": {f"{a:g} deg": round(found[a, w, dx][0], 4) for a in ANGLES}
                    for w in WIDTHS_M
                }
                for dx in (60.0, 30.0)
            },
            "greatest_share_of_the_water_on_a_bank": max(bank for _, bank in found.values()),
        },
    )


# -- 3. beds with drops, moved by quarters of a cell -----------------------------------------------

OLD_PLACES_M = (0.0, 15.0, 30.0, 45.0)
REFERENCE_M = 3.75


def quarters(dx: float) -> tuple[float, ...]:
    return tuple(k * dx / 4.0 for k in range(4))


def _drop(case: tuple[str, float, float]) -> dict[str, Any]:
    """`dx` 3.75 and 7.5 are the independent scheme, the others the solver."""
    import runout_arrival_effects as effects

    name, offset, dx = case
    row = effects.flight_bed(name, offset)
    return (effects.reference_row if dx < 15.0 else effects.solver_row)(row, dx)


def places(workers: int) -> None:
    import test_runout_solver_acceptance as acceptance

    names = [*acceptance.FLIGHTS, *acceptance.OTHER_FLIGHTS]
    moved = {dx: sorted({*OLD_PLACES_M, *quarters(dx)}) for dx in (60.0, 30.0)}
    every = sorted({o for offsets in moved.values() for o in offsets})
    cases = [(n, o, r) for n in names for o in every for r in (REFERENCE_M, 2.0 * REFERENCE_M)]
    cases += [(n, o, dx) for n in names for dx, offsets in moved.items() for o in offsets]
    found = dict(zip(cases, many(_drop, cases, workers), strict=True))

    def error(name: str, offset: float, dx: float, rule: str) -> float:
        arrival, due = found[name, offset, dx][rule], found[name, offset, REFERENCE_M][rule]
        if arrival is None or due is None:
            raise RuntimeError(f"nothing arrived on {name}, moved {offset:g} m, at {dx:g} m")
        return float(arrival / due - 1.0)

    def summary(name: str, dx: float, offsets: Iterable[float], rule: str) -> dict[str, Any]:
        errors = {f"{o:g} m": error(name, o, dx, rule) for o in offsets}
        return {
            "error_by_place": {k: round(e, 4) for k, e in errors.items()},
            "median": round(statistics.median(errors.values()), 4),
            "worst": round(max(errors.values(), key=abs), 4),
        }

    rules = {"mean_0.5_m_over_60_m": "arrival_s", "any_cell_0.3_m": "also_s"}
    write(
        "drop_places",
        {
            "note": "Error of the arrival against the independent scheme at 3.75 m cells on the "
            "bed at the same place; minus is early. The bed is moved; water and station stay.",
            "rules": {
                "mean_0.5_m_over_60_m": "that of ARRIVAL_EFFECTS.md and arrival_effects_v*.json",
                "any_cell_0.3_m": "that of the tests and grid_convergence_v0.6.0.json",
            },
            "reference_moves_at_twice_the_cell_by_at_most": {
                label: round(
                    max(abs(error(n, o, 2.0 * REFERENCE_M, r)) for n in names for o in every), 4
                )
                for label, r in rules.items()
            },
            "beds": {
                n: {
                    f"{dx:g} m cells": {
                        label: {
                            "places_of_the_old_record": summary(n, dx, OLD_PLACES_M, r),
                            "quarters_of_a_cell": summary(n, dx, quarters(dx), r),
                        }
                        for label, r in rules.items()
                    }
                    for dx in (60.0, 30.0)
                }
                for n in names
            },
        },
    )


def _wall(name: str) -> dict[str, float]:
    """The independent scheme as `runout_independent_1d.py` ran it until 31 December 2026, straight
    to the end of its arrays, and with a wall at each end, as it does now."""
    import runout_arrival_effects as effects
    import runout_independent_1d as independent

    row, dx = effects.flight_bed(name), REFERENCE_M
    x, bed, h, q = effects.cells_of(row, dx)
    released, t = float(h.sum()), 0.0
    station, depth = row.also
    first = int(np.searchsorted(x, station))
    while not (h[first:] > depth).any():
        fastest = float(np.max(np.abs(independent.velocity(h, q)) + np.sqrt(9.80665 * h)))
        dt = 0.2 * dx / fastest
        h1, q1 = independent.advance(h, q, bed, dx, dt, row.mu)
        h2, q2 = independent.advance(h1, q1, bed, dx, dt, row.mu)
        h, q, t = (h + h2) / 2.0, (q + q2) / 2.0, t + dt
    return {
        "without_a_wall_s": t,
        "with_a_wall_s": effects.reference_row(row, dx)["also_s"],
        "share_of_the_water_in_the_first_cell": float(h[0]) / released,
        "depth_there_m": float(h[0]),
    }


def walls(workers: int) -> None:
    """What the missing wall does to the errors stored in `grid_convergence_v0.6.0.json`."""
    path = OUT / "grid_convergence_v0.6.0.json"
    stored = json.loads(path.read_text(encoding="utf-8"))["beds"]
    beds = {}
    for name, found in zip(stored, many(_wall, list(stored), workers), strict=True):
        old = {k: v[0] for k, v in stored[name]["error_by_cell_and_place"].items()}
        late = found["without_a_wall_s"] / found["with_a_wall_s"]
        beds[name] = {k: round(v, 4) for k, v in found.items()} | {
            "reference_in_the_stored_file_s": stored[name]["reference_s"],
            "stored_error_at_the_first_place": old,
            "the_same_against_the_reference_with_a_wall": {
                k: round((1.0 + v) * late - 1.0, 3) for k, v in old.items()
            },
        }
    write(
        "drop_reference_wall",
        {
            "note": "The independent scheme has no wall at the ends of its grid: water that "
            "touches the upper end stays in the first cell. Found while checking gap 186.",
            "reference_cells_m": REFERENCE_M,
            "beds": beds,
        },
    )


# -- 4. pools in a diagonal channel ----------------------------------------------------------------


def pools_module() -> Any:
    """From this repository whatever the tree: v0.6.0 has no such test."""
    path = REPO / "tests" / "unit" / "models" / "test_runout_solver_pools.py"
    spec = importlib.util.spec_from_file_location("pools_under_measurement", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pool(case: tuple[str, str, str, float]) -> float | None:
    module = pools_module()
    friction, name, how, dx = case
    height, wavelength = module.BEDS.get(name, (0.0, 400.0))
    if how != "independent":
        found = module.pool_arrival(
            dx, height, wavelength, friction=friction, diagonal=how == "diagonal"
        )
        return float(found) if math.isfinite(found) else None
    import runout_arrival_effects as effects

    mu, xi = module.FRICTION[friction]
    row = effects.Row(
        lambda s: module.floor(s, height, wavelength),
        module.LENGTH_M,
        ((*module.RELEASE_M, module.DEPTH_M, 0.0),),
        module.STATION_M,
        mu,
        xi,
        1500.0,
        also=(module.STATION_M, module.FRONT_M),
    )
    arrival: float | None = effects.reference_row(row, dx)["also_s"]
    return arrival


def pools(workers: int) -> None:
    module = pools_module()
    names, sizes = [*module.BEDS, "no waves"], (60.0, 30.0, 15.0)
    ways = [("along the grid", 7.5), ("independent", 3.75)]
    ways += [(how, dx) for how in ("diagonal", "along the grid") for dx in sizes]
    cases = [(f, n, *way) for f in module.FRICTION for way in ways for n in names]
    found = dict(zip(cases, many(_pool, cases, workers), strict=True))

    def bed(friction: str, name: str) -> dict[str, Any]:
        due = found[friction, name, "along the grid", 7.5]

        def error(how: str, dx: float) -> float | None:
            arrival = found[friction, name, how, dx]
            return None if arrival is None or due is None else round(arrival / due - 1.0, 4)

        return {
            "reference_s": None if due is None else round(due, 2),
            "independent_scheme_at_3.75_m_against_the_reference": error("independent", 3.75),
            "arrives_at_all": {
                f"{h}, {dx:g} m": found[friction, name, h, dx] is not None for h, dx in ways
            },
        } | {
            f"error_{how.replace(' ', '_')}": {f"{dx:g} m": error(how, dx) for dx in sizes}
            for how in ("diagonal", "along the grid")
        }

    write(
        "diagonal_pools",
        {
            "setup": "tests/unit/models/test_runout_solver_pools.py: 8 m of water at rest, 4% fall "
            "with waves, a channel two cells wide at 45 degrees, station 2.1 km on",
            "reference": "this solver on the same floor along the grid at 7.5 m cells",
            "null_is": "nothing arrived within 1500 s, in the run or in its reference",
            "friction_mu_xi": module.FRICTION,
            "beds": {f"{f} friction": {n: bed(f, n) for n in names} for f in module.FRICTION},
        },
    )


PATIENCE_S = 6000.0


def _more(case: tuple[str, str, float, float]) -> float | None:
    module = pools_module()
    name, how, dx, moved = case
    height, wavelength = module.BEDS[name]
    if how == "independent":
        import runout_arrival_effects as effects

        row = effects.Row(
            lambda s: module.floor(s, height, wavelength),
            module.LENGTH_M,
            ((*module.RELEASE_M, module.DEPTH_M, 0.0),),
            module.STATION_M,
            *module.FRICTION["high"],
            PATIENCE_S,
            also=(module.STATION_M, module.FRONT_M),
        )
        arrival: float | None = effects.reference_row(row, dx)["also_s"]
        return arrival
    found = module.pool_arrival(
        dx, height, wavelength, diagonal=how == "diagonal", moved=moved, t_end=PATIENCE_S
    )
    return float(found) if math.isfinite(found) else None


def more(workers: int) -> None:
    """High friction again: the bed that was cut off at 1,500 s, and other places of the grid."""
    third = "4 m, 560 m"
    ways = [("along the grid", 7.5), ("independent", 7.5)]
    ways += [(how, dx) for how in ("along the grid", "diagonal") for dx in (15.0, 30.0, 60.0)]
    # a quarter of the way from one step of the diagonal channel to the next
    moves = [k * 60.0 * math.sqrt(2.0) / 4.0 for k in range(4)]
    placed = ["2 m, 250 m", "3 m, 400 m"]
    cases = [(third, how, dx, 0.0) for how, dx in ways]
    cases += [(n, "along the grid", 7.5, 0.0) for n in placed]
    cases += [(n, "diagonal", 60.0, m) for n in placed for m in moves]
    found = dict(zip(cases, many(_more, cases, workers), strict=True))
    write(
        "diagonal_pools_more",
        {
            "note": "Asked for by the review of the first results. Friction 0.03, 800 m/s2. "
            f"Null is nothing within {PATIENCE_S:g} s.",
            f"arrival_s_on_{third}": {f"{h}, {dx:g} m": found[third, h, dx, 0.0] for h, dx in ways},
            "error_at_60_m_diagonal_at_four_places": {
                n: [
                    round(
                        found[n, "diagonal", 60.0, m] / found[n, "along the grid", 7.5, 0.0] - 1, 4
                    )
                    for m in moves
                ]
                for n in placed
            },
        },
    )


def many(work: Any, cases: list[Any], workers: int) -> list[Any]:
    """`work` on each case, in processes that import the same solver as this one."""
    if workers == 1:
        return [work(case) for case in cases]
    tree = Path(sys.modules["serac"].__path__[0]).parents[1]
    with get_context("spawn").Pool(workers, initializer=use, initargs=(tree,)) as pool:
        return list(pool.imap(work, cases))


CHECKS = {
    "step": step,
    "speeds": speeds,
    "places": places,
    "walls": walls,
    "pools": pools,
    "more": more,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("check", choices=list(CHECKS))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--tree", type=Path, default=REPO)
    options = parser.parse_args()
    use(options.tree.resolve())
    CHECKS[options.check](options.workers)


if __name__ == "__main__":
    main()
