"""The mesh that follows the valley against solver 0.7.0 and against fine square cells.

Writes `reports/runout/valley_mesh_v<solver version>.json`. The plan is
`reports/runout/VALLEY_MESH_PLAN.md`. **Every bed is made up. No Langtang arrival or reach is read
or used, no event is run, and nothing here is r.avaflow.** The prototype is
`serac.models.runout.valley_mesh`, research code that nothing else uses.

Jobs are kept one line each in a scratch folder, so a run that is stopped goes on where it was:

    python scripts/runout_valley_mesh.py checks  --scratch DIR
    python scripts/runout_valley_mesh.py run     --scratch DIR --group finest --part 0/2
    python scripts/runout_valley_mesh.py write   --scratch DIR

Groups: finest (first, its times set the window of the others), mesh, square, calibrate, solver,
extra, wander, held back (one part only), long.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections.abc import Callable
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

import runout_square_cells as squares

from serac.models.runout import valley_mesh as vm
from serac.models.runout import valley_mesh_cases as cases
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION, VoellmyParameters
from serac.models.runout.solver import SolverSettings, VoellmySolver

F64 = NDArray[np.float64]
ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "reports" / "runout" / f"valley_mesh_v{SOLVER_VERSION}.json"
MARKS = (0.02, 0.5)
FINEST = (4.0, 1.25)
WORKING = (30.0, 10.0)
MESHES = ((60.0, 20.0), (60.0, 10.0), (30.0, 10.0), (30.0, 5.0), (15.0, 5.0), (8.0, 2.5))
SOLVER_RUNS = (
    *((60.0, a) for a in (0.0, 14.0, 31.0, 45.0)),
    *((30.0, a) for a in (0.0, 14.0, 31.0, 45.0)),
    *((15.0, a) for a in (0.0, 31.0)),
    (7.5, 31.0),
)
GROUPS = (
    "finest", "mesh", "extra", "wander", "solver", "calibrate", "square", "held back", "clock",
    "long",
)  # fmt: skip
EXTRAS: dict[str, dict[str, Any]] = {
    "line 7 m beside": {"shift": 7.0},
    "line 12 m beside": {"shift": 12.0},
    "ground in the middle": {"centres": True},
    "half step": {"cfl": 0.4},
}
DEEP_M = 0.1


def say(*words: Any) -> None:
    sys.stdout.write(" ".join(str(word) for word in words) + "\n")
    sys.stdout.flush()


def _rounded(values: list[float | None]) -> list[float | None]:
    return [None if v is None else round(v, 3) for v in values]


def snapshot(
    valley: cases.Valley, h: F64, peak: F64, area: F64, place: F64, away: F64, which: Any
) -> dict[str, Any]:
    """What the flow looks like at the end of the window (the finest mesh's last arrival)."""
    deep = h > DEEP_M
    found: dict[str, Any] = {
        "peak_depth_m": [
            round(
                float(
                    np.max(
                        peak[(which == r) & (np.abs(place - s) < 35.0) & (np.abs(away) < 40.0)],
                        initial=0.0,
                    )
                ),
                3,
            )
            for r, s in valley.stations[:3]
        ]
    }
    if valley.key == "BANK":
        bench = (away < -35.0) & (which == 0)
        found["on_the_bench_m3"] = round(float((h * area)[bench].sum()), 1)
        found["farthest_from_the_line_m"] = round(float(np.max(-away[deep], initial=0.0)), 1)
    if valley.key == "SIDE":
        main = deep & (which == 0) & (np.abs(away) < 30.0)
        found["farthest_up_the_main_valley_m"] = round(
            float(valley.join_at_m - np.min(place[main], initial=valley.join_at_m)), 1
        )
    return found


def mesh_job(
    key: str, along: float, across: float, window: float | None, *, shift: float = 0.0,
    wander: float = 0.0,
    centres: bool = False, join: bool = True, cfl: float = 0.8,
) -> dict[str, Any]:  # fmt: skip
    """The prototype: one run for the arrivals, one to the end of the window for the cost."""
    valley = cases.VALLEYS[key]
    begun = time.process_time()
    mesh = valley.mesh(along, across, shift_m=shift, wander_m=wander, join=join)
    built = time.process_time() - begun
    if centres:
        import dataclasses

        release = valley.released(mesh.x, mesh.y)
        mesh = dataclasses.replace(mesh, bed=valley.ground(mesh.x, mesh.y))
    else:
        release = mesh.mean(valley.released)
    place, away, which = valley.look(mesh.x, mesh.y)[1:]

    def arrivals(out: vm.Outcome) -> dict[str, list[float | None]]:
        return {
            str(m): _rounded(cases.arrivals(valley, place, away, which, out.arrival_s[m], along))
            for m in MARKS
        }

    def done(t: float, q: F64) -> bool:
        reach, last = valley.stations[-1]
        beyond = (which == reach) & (place > last + 1.5 * along) & (np.abs(away) < valley.near_m)
        return bool((q[beyond, 0] > MARKS[-1]).any())

    kinds: dict[str, Any] = {"mu": cases.MU, "xi": cases.XI, "marks": MARKS, "cfl": cfl}
    begun = time.process_time()
    out = vm.run(mesh, release, t_end=valley.t_end, every_s=5.0, watch=done, **kinds)
    cpu = time.process_time() - begun
    times = arrivals(out)
    window = window or times[str(MARKS[0])][-1] or valley.t_end
    begun = time.process_time()
    cost = vm.run(mesh, release, t_end=window, **kinds)
    return {
        "valley": key,
        "along_m": along,
        "across_m": across,
        "line_drawn_beside_by_m": shift,
        "line_wanders_by_m": wander,
        "ground_read_in_the_middle_only": centres,
        "rows_joined_where_wide": join,
        "cells": mesh.cells,
        "smallest_cell_m2": round(float(mesh.area.min()), 2),
        "arrival_s": times,
        "window_s": window,
        "steps": cost.steps,
        "cell_steps": cost.cell_steps,
        "cpu_to_window_s": round(time.process_time() - begun, 2),
        "cpu_all_s": round(cpu, 2),
        "cpu_mesh_s": round(built, 2),
        "release_m3": round(out.volume_start_m3, 1),
        "mass_error": max(out.mass_error, cost.mass_error, key=abs),
        "clipped_m3": out.volume_clipped_m3 + cost.volume_clipped_m3,
        "touched_a_side": out.touched_a_side,
        "at_the_window": snapshot(valley, cost.h, cost.peak_depth, mesh.area, place, away, which),
    }


def square_job(key: str, dx: float, angle: float, window: float) -> dict[str, Any]:
    valley = cases.VALLEYS[key]
    got = squares.run(valley, dx, angle, at_s=window)
    grid, h, peak = got.pop("state")
    on = grid.near
    got["arrival_s"] = {m: _rounded(v) for m, v in got["arrival_s"].items()}
    got["release_m3"], got["cpu_s"] = round(got["release_m3"], 1), round(got["cpu_s"], 1)
    got["at_the_window"] = snapshot(
        valley, h[on], peak[on], np.full(int(on.sum()), dx * dx), grid.place[on], grid.away[on],
        grid.which[on],
    )  # fmt: skip
    return {"valley": key, "cells_m": dx, "angle_deg": angle, **got}


LOOK_LONGER = 8.0
"""A solver run whose flow has not come by twice the window is made again to this many windows."""


def bare(grid: Any, dx: float, end: float, mu: float) -> tuple[Any, float]:
    """Solver 0.7.0 with nobody watching, which would cost it time: the result and the seconds."""
    shape = grid.bed.T.shape
    solver = VoellmySolver(
        bed=grid.bed.T.copy(), domain_mask=grid.near.T.copy(),
        outflow_mask=np.zeros(shape, dtype=bool), erodible_depth=np.zeros(shape),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e7, ice_fraction=0.4, release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=0.0, mu=mu, xi_m_s2=cases.XI, critical_shear_pa=0.0,
        ),
        settings=SolverSettings(
            resolution_m=dx, cfl=0.45, max_time_s=end, dry_depth_m=0.02, stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )  # fmt: skip
    release = grid.release.T.copy()
    begun = time.process_time()
    result = solver.run(release)
    return result, time.process_time() - begun


def clock_job(key: str, window: float) -> dict[str, Any]:
    """Seconds to the window of the mesh and of v0.7.0 at 30 m, one after the other, best of 5."""
    valley = cases.VALLEYS[key]
    found: dict[str, float] = {}
    grids = {a: squares.Squares(valley, 30.0, a) for a in (0.0, 31.0)}
    meshes = {f"{a:g}x{c:g}": valley.mesh(a, c) for a, c in ((60, 20), (60, 10), (30, 10))}
    for _ in range(5):
        for a, grid in grids.items():
            name = f"v0.7.0 30 m at {a:g}"
            found[name] = min(found.get(name, math.inf), bare(grid, 30.0, window, cases.MU)[1])
        for name, mesh in meshes.items():
            release = mesh.mean(valley.released)
            begun = time.process_time()
            vm.run(mesh, release, t_end=window, mu=cases.MU, xi=cases.XI)
            found[name] = min(found.get(name, math.inf), time.process_time() - begun)
    return {"valley": key, "window_s": window,
            "seconds": {k: round(v, 4) for k, v in found.items()},
            "load": [round(v, 1) for v in os.getloadavg()]}  # fmt: skip


def solver_job(
    key: str, dx: float, angle: float, window: float, means: bool = False
) -> dict[str, Any]:
    """Solver 0.7.0 as it ships, the map turned against its grid."""
    from test_runout_solver_channels import march

    valley = cases.VALLEYS[key]
    grid = squares.Squares(valley, dx, angle)
    bed, release = grid.means() if means else (grid.bed, grid.release)
    half = np.full(grid.x.shape, np.nan)
    count = {"steps": 0.0, "cells": 0.0, "cpu": 0.0}
    kept: dict[str, F64] = {}
    peak = release.copy()
    common = {
        "valley": key, "cells_m": dx, "angle_deg": angle, "means_over_the_cell": means,
        "release_m3": round(float(release.sum()) * dx * dx, 1),
    }  # fmt: skip
    begun = time.process_time()

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        depth = h.T
        half[(depth > MARKS[1]) & np.isnan(half)] = t
        if "h" in kept:
            return
        np.maximum(peak, depth, out=peak)
        count["steps"] += 1.0
        count["cells"] += float(np.count_nonzero(depth > 0.02))
        if t >= window:
            kept["h"] = depth.copy()
            count["cpu"] = time.process_time() - begun

    def go(end: float, watch: Any) -> Any:
        return march(
            bed.T.copy(), release.T.copy(), dx=dx, mask=grid.near.T.copy(),
            t_end=end, mu=cases.MU, xi=cases.XI, probe=watch,
        )[0]  # fmt: skip

    end = max(2.0 * window, 1.2 * window + 60.0)
    result = go(end, probe)
    if None in _rounded(grid.arrivals(result.arrival_time_s.T)):  # late, or stopped? look longer
        end, half[:] = LOOK_LONGER * window, np.nan

        def later(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
            half[(MARKS[1] < h.T) & np.isnan(half)] = t

        result = go(end, later)
    on = grid.near
    return common | {
        "arrival_s": {
            str(MARKS[0]): _rounded(grid.arrivals(result.arrival_time_s.T)),
            str(MARKS[1]): _rounded(grid.arrivals(half)),
        },
        "window_s": window,
        "followed_to_s": round(end, 1),
        "steps": int(count["steps"]),
        "cell_steps": count["cells"],
        "cpu_to_window_s": round(count["cpu"], 2),
        "mass_error": float(result.flags.mass_error_relative),
        "at_the_window": snapshot(
            valley, kept["h"][on], peak[on], np.full(int(on.sum()), dx * dx), grid.place[on],
            grid.away[on], grid.which[on],
        ),
    }  # fmt: skip


LONG: dict[str, tuple[float, float]] = {
    "30 million m3, mu 0.03": (3e7, 0.03),
    "30 million m3, mu 0.005": (3e7, 0.005),
    "5 million m3, mu 0.005": (5e6, 0.005),
}
"""Releases and frictions of the run over 100 km. Only what it costs is kept, and no arrival."""


def long_mesh_job(name: str, along: float, across: float, window: float | None) -> dict[str, Any]:
    """Six simulated hours over a made-up valley of 100 km: cells, steps and seconds."""
    volume, mu = LONG[name]
    valley = cases.long_valley(volume)
    begun = time.process_time()
    mesh = valley.mesh(along, across)
    built = time.process_time() - begun
    release = mesh.mean(valley.released)
    vm.run(mesh, release, t_end=0.5, mu=mu, xi=cases.XI)  # compiled before the clock starts
    begun = time.process_time()
    out = vm.run(mesh, release, t_end=valley.t_end, mu=mu, xi=cases.XI)
    cpu = time.process_time() - begun
    return {
        "case": name, "along_m": along, "across_m": across, "cells": mesh.cells,
        "steps": out.steps, "cell_steps": out.cell_steps, "cpu_s": round(cpu, 1),
        "cpu_mesh_s": round(built, 1), "nanoseconds_a_cell_step": round(cpu / out.cell_steps * 1e9),
        "mass_error": out.mass_error, "clipped_m3": out.volume_clipped_m3,
        "touched_a_side": out.touched_a_side, "let_out_share": round(
            out.volume_out_m3 / out.volume_start_m3, 3),
        "load": [round(v, 1) for v in os.getloadavg()],
    }  # fmt: skip


def long_solver_job(name: str, dx: float, window: float | None) -> dict[str, Any]:
    """The same with solver 0.7.0 as it ships. The clock runs with nobody watching; the wet cells
    are counted in a second run."""
    from test_runout_solver_channels import march

    volume, mu = LONG[name]
    grid = squares.Squares(cases.long_valley(volume), dx, half_m=590.0)
    given = np.isfinite(grid.bed)  # the formula gives no ground in corners over 600 m from a piece
    grid.near &= given
    grid.bed[~given], grid.release[~given] = 1e5, 0.0
    bare(grid, dx, 0.5, mu)  # compiled before the clock starts
    result, cpu = bare(grid, dx, 21_600.0, mu)
    load = [round(v, 1) for v in os.getloadavg()]
    count = {"steps": 0, "cells": 0.0}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        count["steps"] += 1
        if count["steps"] % 20 == 0:
            count["cells"] += 20.0 * np.count_nonzero(h > 0.02)

    march(
        grid.bed.T.copy(), grid.release.T.copy(), dx=dx, mask=grid.near.T.copy(),
        outflow=None, t_end=21_600.0, mu=mu, xi=cases.XI, probe=probe,
    )  # fmt: skip
    return {
        "case": name, "cells_m": dx, "cells": int(grid.bed.size),
        "cells_that_are_ground": int(grid.near.sum()), "steps": count["steps"],
        "cell_steps": count["cells"], "cpu_s": round(cpu, 1),
        "nanoseconds_a_cell_step": round(cpu / count["cells"] * 1e9),
        "mass_error": float(result.flags.mass_error_relative), "load": load,
    }  # fmt: skip


# -- jobs ------------------------------------------------------------------------------------------


Job = Callable[..., dict[str, Any]]


def jobs(group: str) -> list[tuple[str, Job]]:
    """Name and call of every job; the call gets `window`, the end of the valley's window."""
    found: list[tuple[str, Job]] = []
    for key in cases.HELD_BACK if group == "held back" else (*cases.STRAIGHT, *cases.NEW):
        if group == "held back":
            found.append((f"{key} finest", partial(mesh_job, key, *FINEST)))
            for along, across in ((60.0, 20.0), (30.0, 20.0), (40.0, 15.0)):
                name = f"{key} {along:g}x{across:g}"
                found.append((name, partial(mesh_job, key, along, across)))
            for d in (2.5, 1.25):
                found.append((f"{key} squares {d:g}", partial(square_job, key, d, 0.0)))
            for a in (0.0, 14.0, 31.0, 45.0):
                found.append((f"{key} solver 30 at {a:g}", partial(solver_job, key, 30.0, a)))
        if group == "wander":
            for along, across in ((60.0, 20.0), WORKING):
                job = partial(mesh_job, key, along, across, wander=10.0)
                found.append((f"{key} {along:g}x{across:g}", job))
                # added after the 10 m were seen: how good would the line have to be?
                job = partial(mesh_job, key, along, across, wander=5.0)
                found.append((f"{key} {along:g}x{across:g}, 5 m", job))
        if group == "finest":
            found.append((key, partial(mesh_job, key, *FINEST)))
        if group == "mesh":
            found += [(f"{key} {a:g}x{c:g}", partial(mesh_job, key, a, c)) for a, c in MESHES]
        if group == "square" and key in cases.NEW:
            found += [(f"{key} {d:g}", partial(square_job, key, d, 0.0)) for d in (5.0, 2.5, 1.25)]
        if group == "calibrate" and key in cases.STRAIGHT:
            for d, a in ((5.0, 0.0), (2.5, 0.0), (5.0, 31.0), (2.5, 31.0), (1.25, 31.0)):
                found.append((f"{key} {d:g} at {a:g}", partial(square_job, key, d, a)))
        if group == "solver":
            found += [
                (f"{key} {d:g} at {a:g}", partial(solver_job, key, d, a)) for d, a in SOLVER_RUNS
            ]
            for d, a in ((30.0, 0.0), (30.0, 31.0), (60.0, 0.0), (60.0, 31.0)):
                job = partial(solver_job, key, d, a, means=True)
                found.append((f"{key} {d:g} at {a:g}, means", job))
        if group == "clock":
            found.append((key, partial(clock_job, key)))
        if group == "extra":
            for name, more in EXTRAS.items():
                found.append((f"{key} {name}", partial(mesh_job, key, *WORKING, **more)))
    if group == "long":
        first = next(iter(LONG))
        for name in LONG:
            for a, c in ((60.0, 20.0), (60.0, 10.0), *([WORKING] if name == first else [])):
                found.append((f"{name}, {a:g}x{c:g}", partial(long_mesh_job, name, a, c)))
            found.append((f"{name}, solver 60", partial(long_solver_job, name, 60.0)))
        found.append((f"{first}, solver 30", partial(long_solver_job, first, 30.0)))
    return found


def kept(scratch: Path) -> dict[tuple[str, str], dict[str, Any]]:
    found = {}
    for path in sorted(scratch.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            found[entry["group"], entry["name"]] = entry["result"]
    return found


def work(scratch: Path, group: str, part: str, only: str | None) -> None:
    mine, of = (int(v) for v in part.split("/"))
    done = kept(scratch)
    for n, (name, call) in enumerate(jobs(group)):
        if n % of != mine or (group, name) in done or (only and only not in name.split()):
            continue
        window = None
        if group not in ("finest", "long"):
            key = name.split()[0]
            finest = done.get(
                ("held back", f"{key} finest") if group == "held back" else ("finest", key)
            )
            if finest is None and not name.endswith("finest"):
                raise SystemExit("run the group `finest` first: it sets the window of the others")
            window = None if finest is None else float(finest["window_s"])
        begun = time.process_time()
        result = call(window=window)
        entry = {"group": group, "name": name, "result": result}
        done[group, name] = result
        with (scratch / f"{group}-{mine}-{of}.jsonl").open("a") as out:
            out.write(json.dumps(entry) + "\n")
        say(
            group,
            name,
            result.get("arrival_s", {}).get("0.02", result.get("cpu_s")),
            f"{time.process_time() - begun:.0f} s",
        )


def checks() -> dict[str, Any]:
    """C1 to C7 of the plan. Each has what was found and whether it met its mark."""
    found: dict[str, Any] = {}

    def put(name: str, what: str, mark: str, met: bool, values: Any) -> None:
        found[name] = {"case": what, "mark": mark, "met": bool(met), "found": values}
        say(name, "met" if met else "MISSED")

    rests = {key: cases.rest(key) for key in ("R100", "R50", "WIDE", "SIDE", "POOL")}
    still = all(r["largest_speed_m_s"] < 1e-10 and r["clipped_m3"] == 0 for r in rests.values())
    put("C1", "water at rest with dry banks", "speeds below 1e-10 m/s", still, rests)
    heap = cases.deposit()
    put("C3", "a heap that friction holds, in a winding valley", "nothing moves",
        heap["held: largest change of depth, m"] == 0.0, heap)  # fmt: skip
    even = [
        cases.uniform(side, a, c)
        for side in (0.3, 1.0)
        for a, c in ((60.0, 10.0), (30.0, 10.0), (30.0, 5.0), (15.0, 5.0), (10.0, 2.5))
    ]
    close = [(r["across_m"] <= 5, abs(r["discharge_over_exact"] - 1) < 0.01) for r in even]
    put("C4", "flow in a V, the same all along, after 60 s, on every size tried",
        "discharge within 1 %", all(ok for _, ok in close), even)  # fmt: skip
    put("C4, fine", "the same, on cells 5 m across or less", "discharge within 1 %",
        all(ok for fine, ok in close if fine), [])  # fmt: skip
    dams = [
        cases.dam_break(side, a, c)
        for side in (0.3, 1.0)
        for a, c in ((30.0, 10.0), (15.0, 5.0), (10.0, 2.5))
    ]
    put("C5", "dam break in a dry level V without friction",
        "no mark in the plan; 3 % is the limit that the model along a line missed (ADR-0037). "
        "Judged on cells 2.5 m across",
        all(
            abs(r[name] - 1) < 0.03
            for r in dams
            if r["across_m"] == 2.5
            for name in ("upstream_wave_over_exact", "place_of_10_percent_depth_over_exact")
        ), dams)  # fmt: skip
    bowls = [cases.bowl(n) for n in (40, 80, 160)]
    orders = [math.log2(a["l1_error"] / b["l1_error"]) for a, b in pairwise(bowls)]
    put("C6", "Thacker's bowl on square cells", "order above 1.5", min(orders) > 1.5,
        {"runs": bowls, "orders": orders})  # fmt: skip
    wound = cases.winding_mesh()
    put("C7", "a straight V on a straight and on a winding mesh", "arrival the same within 1 %",
        abs(wound["ratio"] - 1) < 0.01, wound)  # fmt: skip
    return found


def write(scratch: Path) -> None:
    """The record, from the kept jobs and the checks."""
    import subprocess

    done = kept(scratch)
    groups: dict[str, dict[str, Any]] = {}
    for (group, name), result in done.items():
        groups.setdefault(group, {})[name] = result
    for group in GROUPS:
        missing = [name for name, _ in jobs(group) if name not in groups.get(group, {})]
        if missing:
            say("missing", group, missing)
    every = [r for group in groups.values() for r in group.values()]
    ours = ("finest", "mesh", "extra", "wander", "held back", "long")
    mine = [r for group in ours for r in groups.get(group, {}).values() if "along_m" in r]
    tested = checks()
    worst, clipped = max(abs(r["mass_error"]) for r in mine), sum(r["clipped_m3"] for r in mine)
    tested["C2"] = {
        "case": "mass in every run of the prototype",
        "mark": "relative change within 1e-12, nothing clipped",
        "met": worst < 1e-12 and clipped == 0.0,
        "found": {"runs": len(mine), "largest_relative_change": worst, "clipped_m3": clipped},
    }
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=ROOT
    ).stdout.strip()
    record = {
        "provenance": "simulated",
        "what_it_is": "Arrivals and costs on made-up valleys. No Langtang arrival or reach was "
        "read or computed, no event was run, and nothing is r.avaflow. AI agents wrote the "
        "programs; no person has reviewed them.",
        "generated_by": "scripts/runout_valley_mesh.py write",
        "plan": "reports/runout/VALLEY_MESH_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "commit_the_record_was_written_at": commit,
        "friction": {"mu": cases.MU, "xi": cases.XI},
        "marks_m": MARKS,
        "working_mesh_m": WORKING,
        "finest_mesh_m": FINEST,
        "valleys": {
            key: {"what": v.what, "stations": cases.stations_text(v.stations)}
            for key, v in cases.VALLEYS.items()
        },
        "checks": dict(sorted(tested.items())),
        "processor_hours_of_the_kept_runs": round(
            sum(
                r.get("cpu_s", 0.0) + r.get("cpu_all_s", 0.0) + r.get("cpu_to_window_s", 0.0)
                for r in every
            )
            / 3600.0,
            2,
        ),
        "runs": {g: dict(sorted(groups[g].items())) for g in GROUPS if g in groups},
    }
    RECORD.write_text(json.dumps(record, indent=1) + "\n")
    say("written", RECORD.name, RECORD.stat().st_size)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("what", choices=("checks", "run", "write"))
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--group", default="mesh")
    parser.add_argument("--part", default="0/1")
    parser.add_argument("--only", help="one valley")
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    if args.what == "run":
        work(args.scratch, args.group, args.part, args.only)
    elif args.what == "checks":
        say(json.dumps(checks(), indent=1))
    else:
        write(args.scratch)


if __name__ == "__main__":
    main()
