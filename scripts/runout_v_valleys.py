"""Why flow is late in smooth V-shaped valleys that cross the grid (gap 109), one cause at a time.

On made-up valleys. Each part writes `reports/v_valleys/<part>.json`:

- `pits`: the drawn bed alone, no flow. How deep the false pits of its thalweg are at each angle,
  and whether `side * tan(angle to the nearest axis or diagonal) > slope` says where they are;
- `causes`: the published cases again, then with one thing changed: the bed, the water in its pits,
  how cells get their height, the place of the axis on the grid, friction, the dry threshold;
- `scheme`: one thing changed in the solver. The change is made in a copy of `solver.py` held in
  memory (`changed_solver`), never in `src/`. The copy takes the plain step, which is slow;
- `shapes`: which valleys are slow, by slope, sides, floor, angle and cell size;
- `remedies`: finer cells and conditioned beds, and valleys with real drops, which arrive early.

An arrival is compared with the same solver along the grid at finer cells, 10 m where the published
reference is used and 20 m elsewhere. That shows what the drawing and the angle do, not whether the
arrival is right. Null is "nothing arrived in time". **No event is run and no Langtang arrival or
reach is read.** One process. Arrivals are kept in the work folder, so a stopped part goes on
where it was. `scheme` takes about ten minutes, the others one to three.

    python scripts/runout_v_valleys.py pits causes scheme shapes remedies --work DIR
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
import types
from collections.abc import Callable
from datetime import UTC, datetime
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parent))

from runout_oblique_channels import VALLEYS, frame

from serac.models.runout import solver as shipped
from serac.models.runout.connectivity import CORNERS, FACES, flood
from serac.models.runout.params import (
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)

ROOT = Path(__file__).resolve().parents[1]
F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
LENGTH, HALF, STATION = 6000.0, 420.0, 4500.0
LOW_FRICTION = {"mu": 0.005, "xi": 1000.0}
GENTLE, STEEP = "V, sides 0.3, slope 5%", "V, sides 1.0, slope 5%"
SIDES = {GENTLE: 0.3, STEEP: 1.0}


MAPPED: dict[str, tuple[float, float, Callable[[F64], F64]]] = {
    f"slope {slope}, sides {side}, floor {floor:.0f} m": (
        slope,
        24.0 if floor == 0.0 else 16.0,
        lambda d, side=side, floor=floor: side * np.maximum(d - floor / 2.0, 0.0),  # type: ignore[misc]
    )
    for slope in (0.03, 0.08)
    for side in (0.3, 0.6)
    for floor in (0.0, 60.0, 120.0)
}
"""Round numbers that span mountain valleys. Not Langtang's."""

# -- beds -------------------------------------------------------------------------------------


class Valley:
    """One valley of `runout_oblique_channels.py` on one grid. `bed` may be changed after."""

    def __init__(
        self, name: str, angle: float, dx: float, shift: float = 0.0, averaged: bool = False
    ) -> None:
        """`shift` moves the axis across the grid by that share of a cell. `averaged` gives each
        cell the mean of the ground in it, as real terrain has, and not the height at its centre.
        """
        self.name, self.angle, self.dx = name, angle, dx
        self.slope, self.depth, self.side = (VALLEYS | MAPPED)[name]
        self.along, across, c, s = frame(angle, LENGTH, HALF, dx, 2)
        across = across - shift * dx
        self.away = np.abs(across)
        self.mask = self.away < HALF + 2 * dx
        self.smooth = (LENGTH - self.along) * self.slope + self.side(self.away)
        self.bed = self.smooth.copy()
        if averaged:
            inside = (np.arange(10) + 0.5) / 10 - 0.5
            self.bed = np.mean(
                [
                    (LENGTH - self.along - (i * c + j * s) * dx) * self.slope
                    + self.side(np.abs(across + (j * c - i * s) * dx))
                    for i in inside
                    for j in inside
                ],
                axis=0,
            )
        released = (self.along > 200) & (self.along < 1200)
        self.pool = np.where(released, np.maximum(self.depth - self.side(self.away), 0.0), 0.0)

    @property
    def station(self) -> BOOL:
        across = self.away < max(60.0, self.dx * 0.8)
        return (np.abs(self.along - STATION) < self.dx) & across

    def seeds(self) -> BOOL:
        """The valley's lower end, at its axis."""
        return self.mask & (self.along > LENGTH - 3 * self.dx) & (self.away < self.dx)

    def filled(self, epsilon: float = 0.0, neighbours: int = 8) -> F64:
        """The bed with its pits filled to the lip. Without `epsilon` other ground is kept."""
        return flood(self.bed, self.mask, self.seeds(), epsilon, neighbours=neighbours)[0]

    def pits(self, neighbours: int = 8) -> tuple[float, float]:
        """Deepest pit, m, and the volume of all of them over that of the release, on the way."""
        way = self.mask & (self.along > 1200) & (self.along < STATION)
        depth = np.where(way, self.filled(neighbours=neighbours) - self.bed, 0.0)
        return float(depth.max()), float(depth.sum() / self.pool.sum())


# -- the solver, and copies of it with one thing changed ---------------------------------------

_VISCOUS = (
    """def _with_viscosity(share, hl, unl, utl, hr, unr, utr, flux):
    """
    + '"""The HLL flux with `share` of what it adds to the mean of the two sides."""'
    + """
    mean = 0.5 * (hl * unl + hr * unr)
    along = 0.5 * (hl * unl * unl + hr * unr * unr)
    across = 0.5 * (hl * unl * utl + hr * unr * utr)
    means = (mean, along, across)
    return (*(m + share * (f - m) for m, f in zip(means, flux, strict=False)), flux[3])


def _pressure_left_out("""
)
_HLL = "return give_l + give_r, give_l * unl + give_r * unr, give_l * utl + give_r * utr, lean"
_SLOPE = "slope = _slope_part(planar_steps[axis], surface, wet, at_rest, yield_step, axis)"


def _viscosity(share: float) -> list[tuple[str, str]]:
    flux = "(" + _HLL.removeprefix("return ") + ")"
    new = f"return _with_viscosity({share}, hl, unl, utl, hr, unr, utr, {flux})"
    return [(_HLL, new), ("def _pressure_left_out(", _VISCOUS)]


CHANGES: dict[str, list[tuple[str, str]]] = {
    "plain step, nothing changed": [],
    # numerical diffusion
    "flux viscosity x 0.7": _viscosity(0.7),
    "flux viscosity x 1.5": _viscosity(1.5),
    "depth without slopes in a cell": [("jump * gradual > 0.0,", "jump * gradual > np.inf,")],
    # hydrostatic reconstruction
    "every fall of the bed is a step": [(_SLOPE, _SLOPE + " * 0.0")],
    "every fall under water is slope": [
        (_SLOPE, _SLOPE.replace("planar_steps[axis]", "wall_bed[right] - wall_bed[left]"))
    ],
    "no climb by the velocity head": [
        (
            "(h, wall_bed, open_faces[axis], axis, slope, lift)",
            "(h, wall_bed, open_faces[axis], axis, slope)",
        ),
        (" + towards_nb**2 / (2.0 * weight[me])", ""),
        (" + towards_me**2 / (2.0 * weight[nb])", ""),
    ],
    # what v0.4.0 and v0.7.0 added for channels that cross the grid
    "no corner links": [
        ("_Link(me, nb, side, weight, hl, hr)", "_Link(me, nb, side, weight * 0.0, hl, hr)")
    ],
    "no staircase rule": [
        (
            "widths, ways = _bank_widths(h, exchanged)",
            "widths = [np.ones_like(hl) for hl, _ in exchanged]; "
            "ways = {s: (np.full_like(h[1:, 1:], 0.5),) * 2 for s in (1.0, -1.0)}",
        )
    ],
    "cos(theta) = 1": [
        ("cosine: F64 = 1.0 / np.sqrt(1.0 + square)", "cosine: F64 = np.ones_like(square)")
    ],
}


@cache
def changed_solver(change: str) -> Any:
    """`solver.py` as a module of its own, with the replacements of `change` made in its text."""
    text = Path(str(shipped.__file__)).read_text(encoding="utf-8")
    for old, new in CHANGES[change]:
        if (count := text.count(old)) != 1:
            raise ValueError(f"{change}: {old!r} is in solver.py {count} times, not once")
        text = text.replace(old, new)
    module = types.ModuleType(f"solver_changed_{list(CHANGES).index(change)}")
    sys.modules[module.__name__] = module
    exec(compile(text, f"solver.py [{change}]", "exec"), module.__dict__)
    return module


VOELLMY = {"mu": 0.03, "xi": 800.0}
FRICTIONLESS = {"mu": 1e-9, "xi": 1e12}


def arrival(
    bed: F64,
    water: F64,
    mask: BOOL,
    station: BOOL,
    dx: float,
    *,
    change: str | None = None,
    friction: dict[str, float] = VOELLMY,
    dry: float = 0.02,
    rise: float | None = None,
    until: float = 900.0,
) -> float | None:
    """When water first stands at the station, or first stands `rise` higher there than at first."""
    module: Any = shipped if change is None else changed_solver(change)
    solver = module.VoellmySolver(
        bed=bed,
        domain_mask=mask,
        outflow_mask=np.zeros(bed.shape, dtype=bool),
        erodible_depth=np.zeros(bed.shape),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e7,
            ice_fraction=0.4,
            release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=0.0,
            mu=friction["mu"],
            xi_m_s2=friction["xi"],
            critical_shear_pa=0.0,
        ),
        settings=SolverSettings(
            resolution_m=dx,
            cfl=0.45,
            max_time_s=until,
            dry_depth_m=dry,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
        compiled=change is None,
    )

    class ArrivedError(Exception):
        """Raised out of the run: nothing after the arrival is needed."""

    risen: list[float] = []

    def look(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        there = h[station]
        if ((there > dry) if rise is None else (there - water[station] >= rise)).any():
            risen.append(t)
            raise ArrivedError

    try:
        solver.run(water, observers=[look])
    except ArrivedError:
        return risen[0]
    return None


class Runs:
    """Arrivals already computed, kept in the work folder under what was run."""

    def __init__(self, work: Path) -> None:
        work.mkdir(parents=True, exist_ok=True)
        self.path = work / f"v_valley_runs_v{SOLVER_VERSION}.json"
        self.known: dict[str, float | None] = {}
        if self.path.exists():
            self.known = json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, key: str, compute: Callable[[], float | None]) -> float | None:
        if key not in self.known:
            self.known[key] = compute()
            self.path.write_text(json.dumps(self.known, indent=1), encoding="utf-8")
        return self.known[key]


# -- beds with one thing changed ---------------------------------------------------------------


def least_way(v: Valley) -> list[tuple[int, int]]:
    """Cells from the head of the valley to its end over the lowest passes, by faces and corners.

    As a priority flood from the end finds them. Of the valley's axis it uses the two ends only.
    """
    bed, mask = v.bed, v.mask
    height, width = bed.shape
    came: dict[tuple[int, int], tuple[int, int] | None] = {}
    heap: list[tuple[float, int, int]] = []
    for r, c in zip(*np.nonzero(v.seeds()), strict=True):
        came[(int(r), int(c))] = None
        heapq.heappush(heap, (float(bed[r, c]), int(r), int(c)))
    while heap:
        z, r, c = heapq.heappop(heap)
        for dr, dc in FACES + CORNERS:
            to = r + dr, c + dc
            if not (0 <= to[0] < height and 0 <= to[1] < width) or to in came or not mask[to]:
                continue
            came[to] = r, c
            heapq.heappush(heap, (max(float(bed[to]), z), *to))
    top = mask & (v.along > 0) & (v.along < 3 * v.dx) & (v.away < v.dx)
    at = np.unravel_index(int(np.argmin(np.where(top, bed, np.inf))), bed.shape)
    cell: tuple[int, int] | None = (int(at[0]), int(at[1]))
    way = []
    while cell is not None:
        way.append(cell)
        cell = came[cell]
    return way


def with_cut_way(v: Valley, fall: float = 1e-3) -> F64:
    """Every sill on the way down cut to the level of the pit above it. No ground is raised."""
    cut = v.bed.copy()
    way = least_way(v)
    for above, below in pairwise(way):
        cut[below] = min(cut[below], cut[above] - fall)
    return cut


def with_even_thalweg(v: Valley) -> F64:
    """The cells the axis runs through, one a column, at the height of the axis itself.

    The least a drawing of the valley needs to have no false pit. It uses the true axis, which a
    real terrain does not give, so it is a yardstick and not a remedy.
    """
    c = math.cos(math.radians(v.angle))
    drawn = v.away < 0.5 * v.dx * c + 1e-9
    return np.where(drawn & v.mask, (LENGTH - v.along) * v.slope, v.bed)


def finer(a: F64, times: int, straight: bool) -> F64:
    """The same cells cut in `times` each way: as blocks, or `straight` between cell centres."""
    if not straight:
        return np.kron(a, np.ones((times, times)))
    at = (np.arange(a.shape[0] * times) + 0.5) / times - 0.5
    across = (np.arange(a.shape[1] * times) + 0.5) / times - 0.5
    rows = np.array([np.interp(across, np.arange(a.shape[1]), row) for row in a])
    return np.array([np.interp(at, np.arange(a.shape[0]), col) for col in rows.T]).T


def at_finer_cells(v: Valley, dx: float, straight: bool = True) -> Valley:
    """The bed the grid of `v` drew, taken for the real ground and solved on cells of `dx`."""
    times = round(v.dx / dx)
    fine = Valley(v.name, v.angle, v.dx)
    fine.dx = dx
    fine.bed = finer(v.bed, times, straight)
    fine.along, fine.away = (finer(a, times, straight) for a in (v.along, v.away))
    fine.mask = finer(v.mask.astype(float), times, False) > 0.5
    fine.pool = finer(v.pool, times, False)
    return fine


# -- the parts ---------------------------------------------------------------------------------


def effect(found: float | None, reference: float | None) -> float | None:
    """How late, as a share of the reference. Null where either never arrived."""
    return None if found is None or reference is None else round(found / reference - 1.0, 3)


def solve(v: Valley, bed: F64 | None = None, water: F64 | None = None, **how: Any) -> float | None:
    ground, pool = v.bed if bed is None else bed, v.pool if water is None else water
    return arrival(ground, pool, v.mask, v.station, v.dx, **how)


def published(runs: Runs, name: str) -> float | None:
    """The reference of `runout_oblique_channels.py`: along the grid at 10 m cells."""
    return runs.get(f"10 m|{name}", lambda: solve(Valley(name, 0.0, 10.0)))


def pits(runs: Runs) -> dict[str, Any]:
    rows, agree = [], 0
    for name, side in SIDES.items():
        for dx in (60.0, 30.0, 20.0):
            for angle in range(0, 46, 3):
                turn = math.radians(min(angle, 45 - angle))
                v = Valley(name, float(angle), dx)
                deepest, volume = v.pits()
                expected = side * math.tan(turn) > v.slope
                agree += (deepest > 0.01) == expected
                rows.append(
                    {
                        "side": side,
                        "cells_m": dx,
                        "angle_deg": angle,
                        "deepest_m": round(deepest, 2),
                        "volume_over_release": round(volume, 3),
                        "rule_says_pits": expected,
                        "deepest_if_averaged_m": round(
                            Valley(name, float(angle), dx, averaged=True).pits()[0], 2
                        ),
                    }
                )
    return {"slope": 0.05, "rule_agrees": agree, "of": len(rows), "drawn_beds": rows}


CASES = [(GENTLE, a, 60.0) for a in (0.0, 6.0, 14.0, 20.0, 31.0, 45.0)]
CASES += [(GENTLE, 20.0, 30.0)]
CASES += [(STEEP, a, 30.0) for a in (0.0, 6.0, 14.0, 20.0, 31.0, 45.0)]
CASES += [(STEEP, a, 60.0) for a in (0.0, 20.0, 45.0)]


def causes(runs: Runs) -> dict[str, Any]:
    recorded = json.loads(
        (ROOT / "reports" / "runout" / "oblique_channels_v0.7.0.json").read_text(encoding="utf-8")
    )
    was = {
        (r["valley"], r["cells_m"], r["angle_deg"]): r["effect"]
        for r in recorded["valleys_arrival_effect"]
    }
    beds = []
    for name, angle, dx in CASES:
        v, reference = Valley(name, angle, dx), published(runs, name)
        key = f"{name}|{angle}|{dx}"
        fine = at_finer_cells(v, 15.0)
        brim = v.pool + np.where(v.along > 1200, v.filled() - v.bed, 0.0)
        found = {
            "as_drawn": runs.get(key, lambda v=v: solve(v)),
            "pits_filled": runs.get(f"{key}|filled", lambda v=v: solve(v, v.filled())),
            "sills_cut": runs.get(f"{key}|cut", lambda v=v: solve(v, with_cut_way(v))),
            "thalweg_at_axis_height": runs.get(
                f"{key}|even", lambda v=v: solve(v, with_even_thalweg(v))
            ),
            "same_bed_solved_at_15m": runs.get(f"{key}|at 15 m", lambda fine=fine: solve(fine)),
            "water_rises_half_a_metre": runs.get(f"{key}|rise", lambda v=v: solve(v, rise=0.5)),
            "the_same_with_pits_full_of_still_water": runs.get(
                f"{key}|brim", lambda v=v, brim=brim: solve(v, water=brim, rise=0.5)
            ),
        }
        beds.append(
            {
                "valley": name,
                "angle_deg": angle,
                "cells_m": dx,
                "published": was[(name, dx, angle)],
                "deepest_pit_m": round(v.pits()[0], 2),
                **{what: effect(t, reference) for what, t in found.items()},
            }
        )
    drawing = []
    for name, dx in ((GENTLE, 60.0), (STEEP, 30.0)):
        for averaged in (False, True):
            for angle in (0.0, 6.0, 14.0, 20.0, 31.0, 40.0):
                for shift in (0.0, 0.25, 0.5):
                    v = Valley(name, angle, dx, shift, averaged)
                    key = f"{name}|{angle}|{dx}|{shift}|{averaged}"
                    raw = runs.get(key, lambda v=v: solve(v))
                    mended = runs.get(f"{key}|filled", lambda v=v: solve(v, v.filled()))
                    drawing.append(
                        {
                            "valley": name,
                            "cells_m": dx,
                            "cells_hold": "their mean"
                            if averaged
                            else "the height at their centre",
                            "angle_deg": angle,
                            "axis_shifted_by_cells": shift,
                            "deepest_pit_m": round(v.pits()[0], 2),
                            "as_drawn": effect(raw, published(runs, name)),
                            "pits_filled": effect(mended, published(runs, name)),
                        }
                    )
    physics = []
    settings: dict[str, dict[str, Any]] = {
        "as published": {},
        "no friction": {"friction": FRICTIONLESS},
        "only mu = 0.03": {"friction": {"mu": 0.03, "xi": 1e12}},
        "only xi = 800": {"friction": {"mu": 1e-9, "xi": 800.0}},
        "xi = 300": {"friction": {"mu": 0.03, "xi": 300.0}},
        "xi = 2000": {"friction": {"mu": 0.03, "xi": 2000.0}},
        "dry below 0.002 m": {"dry": 0.002},
        "dry below 0.2 m": {"dry": 0.2},
        "dry below 1 m": {"dry": 1.0},
    }
    for what, how in settings.items():
        for name, angle, dx in ((GENTLE, 20.0, 60.0), (STEEP, 14.0, 30.0)):
            key = f"{what}|{name}"
            reference = runs.get(
                f"{key}|20 m", lambda name=name, how=how: solve(Valley(name, 0.0, 20.0), **how)
            )
            row: dict[str, Any] = {"changed": what, "valley": name, "cells_m": dx}
            for a in (0.0, angle):
                v = Valley(name, a, dx)
                t = runs.get(f"{key}|{a}", lambda v=v, how=how: solve(v, **how))
                row["along_the_grid" if a == 0.0 else f"at_{a:.0f}_deg"] = effect(t, reference)
            t = runs.get(f"{key}|filled", lambda v=v, how=how: solve(v, v.filled(), **how))
            row[f"at_{angle:.0f}_deg_pits_filled"] = effect(t, reference)
            physics.append(row)
    return {"beds": beds, "drawing": drawing, "friction_and_drying": physics}


def scheme(runs: Runs) -> dict[str, Any]:
    rows = []
    along, across, steep = (
        Valley(GENTLE, 0.0, 60.0),
        Valley(GENTLE, 20.0, 60.0),
        Valley(STEEP, 6.0, 30.0),
    )
    cases = {
        "sides_0.3_60m_along_the_grid": (along, along.bed),
        "sides_0.3_60m_at_20_deg": (across, across.bed),
        "sides_0.3_60m_at_20_deg_pits_filled": (across, across.filled()),
        "sides_0.3_60m_at_20_deg_thalweg_at_axis_height": (across, with_even_thalweg(across)),
        "sides_1.0_30m_at_6_deg": (steep, steep.bed),
    }
    for change in CHANGES:
        row: dict[str, Any] = {"changed": change}
        for what, (v, bed) in cases.items():
            t = runs.get(
                f"scheme|{change}|{what}",
                lambda v=v, bed=bed, change=change: solve(v, bed, change=change),
            )
            row[what] = effect(t, published(runs, v.name))
        rows.append(row)
    return {"rows": rows}


def shapes(runs: Runs) -> dict[str, Any]:
    friction = {"mu": 0.01, "xi": 800.0}
    rows = []
    for name in MAPPED:
        reference = runs.get(
            f"{name}|20 m",
            lambda name=name: solve(Valley(name, 0.0, 20.0, averaged=True), friction=friction),
        )
        for dx in (60.0, 30.0):
            for angle in (0.0, 10.0, 20.0, 30.0, 45.0):
                v = Valley(name, angle, dx, averaged=True)
                key = f"{name}|{angle}|{dx}"
                raw = runs.get(key, lambda v=v: solve(v, friction=friction))
                full = runs.get(
                    f"{key}|filled", lambda v=v: solve(v, v.filled(), friction=friction)
                )
                rows.append(
                    {
                        "valley": name,
                        "cells_m": dx,
                        "angle_deg": angle,
                        "deepest_pit_m": round(v.pits()[0], 2),
                        "as_drawn": effect(raw, reference),
                        "pits_filled": effect(full, reference),
                    }
                )
    return {"friction": friction, "cells_hold": "their mean", "rows": rows}


def with_drops(v: Valley, drop: float, every: float) -> Valley:
    """The same valley with a level floor broken by drops in place of its even slope."""
    v.bed = v.bed + drop * np.ceil((LENGTH - v.along) / every) - (LENGTH - v.along) * v.slope
    return v


def remedies(runs: Runs) -> dict[str, Any]:
    finer_cells = []
    for name in (GENTLE, STEEP):
        for averaged in (False, True):
            for dx in (60.0, 30.0, 20.0, 15.0):
                for angle in (0.0, 14.0, 20.0, 31.0):
                    v = Valley(name, angle, dx, averaged=averaged)
                    key = f"{name}|{angle}|{dx}|0.0|{averaged}"
                    raw = runs.get(key, lambda v=v: solve(v))
                    full = runs.get(f"{key}|filled", lambda v=v: solve(v, v.filled()))
                    finer_cells.append(
                        {
                            "valley": name,
                            "cells_hold": "their mean"
                            if averaged
                            else "the height at their centre",
                            "cells_m": dx,
                            "angle_deg": angle,
                            "as_drawn": effect(raw, published(runs, name)),
                            "pits_filled": effect(full, published(runs, name)),
                        }
                    )
    drops = []
    for friction, falls in (
        (LOW_FRICTION, ((12.0, 300.0), (30.0, 600.0), (100.0, 900.0))),
        (VOELLMY, ((12.0, 300.0),)),
    ):
        for name in (GENTLE, STEEP) if friction is LOW_FRICTION else (GENTLE,):
            for drop, every in falls:
                how: dict[str, Any] = {"friction": friction, "until": 1500.0}
                key = f"drops|{friction['mu']}|{name}|{drop}|{every}"
                reference = runs.get(
                    f"{key}|20 m",
                    lambda name=name, drop=drop, every=every, how=how: solve(
                        with_drops(Valley(name, 0.0, 20.0), drop, every), **how
                    ),
                )
                for dx in (60.0, 30.0):
                    for angle in (0.0, 14.0, 20.0, 31.0, 45.0):
                        v = with_drops(Valley(name, angle, dx), drop, every)
                        at = f"{key}|{dx}|{angle}"
                        found = {
                            "as_drawn": runs.get(at, lambda v=v, how=how: solve(v, **how)),
                            "pits_filled": runs.get(
                                f"{at}|filled", lambda v=v, how=how: solve(v, v.filled(), **how)
                            ),
                            "sills_cut": runs.get(
                                f"{at}|cut", lambda v=v, how=how: solve(v, with_cut_way(v), **how)
                            ),
                        }
                        drops.append(
                            {
                                "valley": name,
                                "mu": friction["mu"],
                                "drop_m": drop,
                                "every_m": every,
                                "cells_m": dx,
                                "angle_deg": angle,
                                **{what: effect(t, reference) for what, t in found.items()},
                            }
                        )
    return {"finer_cells": finer_cells, "valleys_with_drops": drops}


PARTS: dict[str, Callable[[Runs], dict[str, Any]]] = {
    f.__name__: f for f in (pits, causes, scheme, shapes, remedies)
}


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("parts", nargs="+", choices=PARTS)
    parser.add_argument("--work", type=Path, required=True)
    options = parser.parse_args()
    runs = Runs(options.work)
    for name in options.parts:
        report = {
            "provenance": "simulated",
            "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "generator": f"scripts/runout_v_valleys.py {name}",
            "solver": SOLVER_NAME,
            "solver_version": SOLVER_VERSION,
            "note": "Made-up valleys. Effects are arrival / reference - 1; null: no arrival.",
            **PARTS[name](runs),
        }
        path = ROOT / "reports" / "v_valleys" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {path}", flush=True)  # noqa: T201


if __name__ == "__main__":
    main()
