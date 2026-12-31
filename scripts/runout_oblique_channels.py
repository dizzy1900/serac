"""Channels that run across the grid, where the solver's tests and gates do not look.

Writes `reports/runout/oblique_channels_v<solver version>.json`, on made-up beds:

- `low_banks`: discharge speed over the analytic one, in a straight channel between banks 4 to 30 m
  high on 8 m of water. The gate for such channels (G5) has banks of 150 m;
- `valleys`: arrival 3.3 km down a smooth valley at eight angles to the grid, against the same
  valley along the grid at 10 m cells, by the same solver;
- `corner_drops`: arrival down a channel one cell wide, joined at corners only, over level floors
  broken by drops, against the same profile along the grid at 7.5 m cells, by the same solver;
- `cliffs`: the greatest rise of energy, over what the water can release, at drops of 20 and 150 m
  in level staircase channels one to four cells wide, with thin films and with fast water.

A reference by the same solver shows what the angle does and not whether the arrival is right. **No
Langtang arrival or reach is read or used, and no event is run.** For an older solver, copy this
file into a checkout of it.

    python scripts/runout_oblique_channels.py [--workers 6]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from test_runout_solver_acceptance import staircase
from test_runout_solver_channels import FRICTIONLESS, U_T, march

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION

F64 = NDArray[np.float64]


def frame(angle: float, length: float, half: float, dx: float, pad: int) -> tuple[Any, ...]:
    """`(along, across, cos, sin)` of a strip at `angle` degrees to the grid."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    nx = int((length * c + 2 * half * s) / dx) + pad
    ny = int((length * s + 2 * half * c) / dx) + pad
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx - half * s, (np.arange(ny) + 0.5) * dx - half * c)
    return x * c + y * s, y * c - x * s, c, s


def low_banks(angle: float, width: float, bank: float) -> float:
    """8 m of water on a 3% slope, at 60 m cells, started at the analytic speed."""
    dx, length = 60.0, 6000.0
    along, across, c, s = frame(angle, length, width / 2 + 3 * dx, dx, 2)
    channel = (np.abs(across) < width / 2 - 1e-6) & (along > 0)
    outlet = np.zeros_like(channel)
    outlet[-1] = outlet[:, -1] = True
    h = np.where(channel, 8.0, 0.0)
    result, u, v, _ = march(
        (length - along) * 0.03 + np.where(channel, 0.0, bank),
        h,
        dx=dx,
        t_end=150.0,
        outflow=outlet,
        hu=h * U_T * c,
        hv=h * U_T * s,
    )
    at = channel & (np.abs(along - 0.75 * length) < 1.5 * dx)
    depth = result.final_depth[at]
    return float((depth * (u[at] * c + v[at] * s)).sum() / depth.sum() / U_T)


VALLEYS: dict[str, tuple[float, float, Callable[[F64], F64]]] = {
    # slope along the valley, depth of the release, height of the side at a distance from the axis
    "V, sides 0.3, slope 5%": (0.05, 24.0, lambda d: 0.3 * d),
    "V, sides 1.0, slope 5%": (0.05, 36.0, lambda d: 1.0 * d),
    "trough 120 m wide, sides 1.0, slope 10%": (0.1, 12.0, lambda d: np.maximum(d - 60.0, 0.0)),
    "trough 200 m wide, sides 3.0, slope 5%": (
        0.05,
        12.0,
        lambda d: 3.0 * np.maximum(d - 100.0, 0.0),
    ),
    "parabola, slope 10%": (0.1, 24.0, lambda d: d * d / 400.0),
}


def valley(name: str, angle: float, dx: float) -> float | None:
    slope, depth, side = VALLEYS[name]
    length, half = 6000.0, 420.0
    along, across, _, _ = frame(angle, length, half, dx, 2)
    away = np.abs(across)
    pool = np.where((along > 200) & (along < 1200), np.maximum(depth - side(away), 0.0), 0.0)
    result, _, _, _ = march(
        (length - along) * slope + side(away),
        pool,
        dx=dx,
        mask=away < half + 2 * dx,
        t_end=900.0,
        mu=0.03,
        xi=800.0,
    )
    at = (np.abs(along - 4500.0) < dx) & (away < max(60.0, dx * 0.8))
    times = result.arrival_time_s[at]
    return float(np.nanmin(times)) if np.isfinite(times).any() else None


def corner_drops(drop: float, every: float, dx: float, diagonal: bool) -> float:
    step = dx * math.sqrt(2.0) if diagonal else dx
    n = int(4800.0 / step)
    s = (np.arange(n) + 0.5) * step
    floor = drop * np.ceil((4800.0 - s) / every)
    water = np.where((s > 240) & (s < 960), 15.0, 0.0)
    if diagonal:
        at = (np.arange(n) + 1, np.arange(n) + 1)
        bed, h = np.full((n + 2, n + 2), floor.max() + 300.0), np.zeros((n + 2, n + 2))
        bed[at], h[at] = floor, water
    else:
        at = (np.ones(n, dtype=int), np.arange(n))
        bed, h = np.tile(floor, (3, 1)), np.tile(water, (3, 1))
    result, _, _, _ = march(bed, h, dx=dx, t_end=2500.0, mu=0.005, xi=1000.0)
    return float(result.arrival_time_s[at][np.argmin(np.abs(s - 2700.0))])


WATER = {
    # above the cliff, in the pool below it, speed towards the edge
    "film at rest": ((0.03, 1.0, 0.0), (0.03, 8.0, 0.0)),
    "1 to 5 m at rest": ((1.0, 0.0, 0.0), (1.0, 8.0, 0.0), (5.0, 0.0, 0.0)),
    "5 m at 30 m/s": ((5.0, 0.0, 30.0), (5.0, 8.0, 30.0)),
}


def cliff(over: int, cells: int, drop: float, water: str, dx: float) -> float:
    """The worst of five places of the edge along the treads. Water at rest lies on the lip only."""
    channel, a = staircase(over, cells, columns=30)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    s, worst = x * math.cos(a) + y * math.sin(a), -math.inf
    for shift in (0.0, 0.6, 1.3, 2.1, 3.0):
        top = channel & (s < np.median(s[channel]) + shift)
        foot = channel & ~top
        bed = np.where(channel, np.where(top, drop, 0.0), drop + 300.0)
        below = np.pad(foot, 1)
        lip = np.zeros_like(channel)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                lip |= np.roll(below, (i, j), (0, 1))[1:-1, 1:-1]

        def energy(h: F64, squared: F64, bed: F64 = bed) -> float:
            return float((h * (0.5 * squared + GRAVITY * (bed + 0.5 * h))).sum())

        for film, pool, speed in WATER[water]:
            h = np.where(foot, pool, 0.0)
            h[top if speed else top & lip] = film
            u = np.where(top, speed, 0.0)
            start = energy(h, u * u)
            rest = energy(np.where(foot, h.sum() / foot.sum(), 0.0), np.zeros_like(h))
            _, _, _, trace = march(
                bed,
                h,
                t_end=max(10.0, dx),
                dx=dx,
                hu=h * u * math.cos(a),
                hv=h * u * math.sin(a),
                probe=lambda t, dt, h, u, v, energy=energy: energy(h, u * u + v * v),
                **FRICTIONLESS,
            )
            worst = max(worst, (max(trace) - start) / (start - rest))
    return worst


ANGLES = (0.0, 6.0, 11.0, 14.0, 20.0, 31.0, 37.0, 45.0)
DROPS = ((12.0, 600.0), (30.0, 600.0), (100.0, 900.0))
RUNS: dict[str, tuple[Callable[..., Any], list[tuple[Any, ...]]]] = {
    "low_banks": (
        low_banks,
        [
            (a, w, b)
            for a, w in ((5.711, 240.0), (14.036, 120.0), (14.036, 240.0), (36.87, 120.0))
            for b in (4.0, 8.0, 12.0, 16.0, 20.0, 30.0)
        ],
    ),
    "valleys": (
        valley,
        [(n, 0.0, 10.0) for n in VALLEYS]
        + [(n, a, dx) for n in VALLEYS for dx in (60.0, 30.0) for a in ANGLES],
    ),
    "corner_drops": (
        corner_drops,
        [(*d, 7.5, False) for d in DROPS]
        + [(*d, dx, way) for d in DROPS for way in (True, False) for dx in (60.0, 30.0, 15.0)],
    ),
    "cliffs": (
        cliff,
        [
            (over, cells, drop, water, dx)
            for over in (2, 3, 4, 6)
            for cells in (1, 2, 3, 4)
            for drop in (20.0, 150.0)
            for water in WATER
            for dx in (60.0, 15.0)
        ],
    ),
}


def effect(found: float | None, reference: float | None) -> float | None:
    return None if found is None or reference is None else round(found / reference - 1.0, 4)


def one(run: tuple[str, tuple[Any, ...]]) -> Any:
    return RUNS[run[0]][0](*run[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--workers", type=int, default=5)
    options = parser.parse_args()
    runs = [(kind, args) for kind, (_, many) in RUNS.items() for args in many]
    with Pool(options.workers) as pool:
        found = dict(zip(runs, pool.map(partial(one), runs, chunksize=2), strict=True))
    get = {kind: partial(lambda k, *args: found[(k, args)], kind) for kind in RUNS}
    report = {
        "provenance": "simulated",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "scripts/runout_oblique_channels.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": "Made-up beds. No Langtang arrival or reach was read. See the script.",
        "low_banks_speed_ratio": [
            {
                "angle_deg": a,
                "width_m": w,
                "bank_m": b,
                "ratio": round(get["low_banks"](a, w, b), 4),
            }
            for a, w, b in RUNS["low_banks"][1]
        ],
        "valleys_arrival_effect": [
            {
                "valley": n,
                "cells_m": dx,
                "angle_deg": a,
                "effect": effect(get["valleys"](n, a, dx), get["valleys"](n, 0.0, 10.0)),
            }
            for n, a, dx in RUNS["valleys"][1][len(VALLEYS) :]
        ],
        "valleys_null_is": "nothing arrived within 900 s",
        "corner_drops_arrival_effect": [
            {
                "drop_m": d,
                "every_m": e,
                "cells_m": dx,
                "joined_at": "corners" if way else "faces",
                "effect": effect(
                    get["corner_drops"](d, e, dx, way), get["corner_drops"](d, e, 7.5, False)
                ),
            }
            for d, e, dx, way in RUNS["corner_drops"][1][len(DROPS) :]
        ],
        "cliffs_energy_rise": [
            {
                "columns_to_a_step": over,
                "cells_wide": cells,
                "drop_m": drop,
                "water": water,
                "cells_m": dx,
                "rise": round(get["cliffs"](over, cells, drop, water, dx), 4),
            }
            for over, cells, drop, water, dx in RUNS["cliffs"][1]
        ],
    }
    root = Path(__file__).resolve().parents[1]
    path = root / "reports" / "runout" / f"oblique_channels_v{SOLVER_VERSION}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
