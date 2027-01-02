"""A third program for a flow in a straight valley with sides, to check the second one.

Research code, used by nothing. **NOT r.avaflow.** Made-up valleys only. An AI agent wrote it while
it reviewed `reports/runout/VALLEY_REFERENCE.md`, after it had read that page: the third program
named there was deleted and nobody can look at it. No person has reviewed this one either.

Same equations as the solver (the factor `ground`), but none of the means of the two others: speeds
stand on the faces of the cells and depths in the middle; the drive is the fall of the level from
cell to cell; speeds are carried upwind in the form that keeps momentum (after Stelling and
Duinmeijer 2003, from memory, the paper was not opened). There is no Riemann solver, no slope
within a cell and no reconstruction of the bed. It is of first order, so it comes to its answer
slowly. It runs one half of a valley, with a wall along the line, and imports nothing of the
solver or of the second program: the four valleys are typed in again.

    uv run python scripts/runout_valley_third.py run --valley A
    uv run python scripts/runout_valley_third.py all    # about four minutes, writes the record
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numba
import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]
ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "reports/runout/valley_third_program.json"
SECOND = ROOT / "reports/runout/valley_reference_v0.7.0.json"
G = 9.80665
MU, XI = 0.03, 800.0
MARK_M = 0.02
WET_M = 1e-6
STATIONS_M = (1800.0, 2700.0, 3600.0, 4500.0)


def _v(side: float) -> Callable[[F64], tuple[F64, F64]]:
    return lambda d: (side * d, np.full_like(d, side))


def _gorge(d: F64) -> tuple[F64, F64]:
    return np.maximum(d - 10.0, 0.0), np.where(d > 10.0, 1.0, 0.0)


VALLEYS: dict[str, tuple[float, float, Any, float, tuple[float, ...]]] = {
    "A": (0.05, 24.0, _v(0.3), 120.0, (4.0, 2.0, 1.0)),
    "B": (0.05, 36.0, _v(1.0), 54.0, (2.0, 1.0, 0.5)),
    "C": (0.05, 30.0, _v(0.6), 75.0, (3.0, 1.5, 0.75)),
    "D": (0.06, 20.0, _gorge, 45.0, (2.0, 1.0, 0.5)),
}
"""Fall, depth of the release, height and slope of the side by distance from the line, half-width of
the mesh, and the widths of cell to run."""


@numba.njit(cache=False)  # type: ignore[untyped-decorator]
def _faces(
    h: F64, b: F64, cos: F64, u: F64, v: F64, qu: F64, qv: F64, hu: F64, du: float, dv: float,
    dt: float, last: int, out: F64,
) -> None:  # fmt: skip
    """New speeds `out` on the faces between `(i - 1, j)` and `(i, j)`. `u` is the speed through
    them and `v` the one through the other faces; `qu`, `qv` are the discharges. For the faces
    across the valley the caller hands over everything turned."""
    nj = h.shape[1]
    for i in range(1, last + 1):
        for j in range(nj):
            out[i, j] = 0.0
            left, right = h[i - 1, j], h[i, j]
            level_l, level_r = left + b[i - 1, j], right + b[i, j]
            if (
                hu[i, j] <= WET_M
                or (right <= WET_M and level_l <= b[i, j])
                or (left <= WET_M and level_r <= b[i - 1, j])
            ):
                continue
            here = u[i, j]
            q = 0.5 * (qu[i, j] + qu[i + 1, j])
            carried = q * ((here if q > 0.0 else u[i + 1, j]) - here) / du
            q = 0.5 * (qu[i - 1, j] + qu[i, j])
            carried -= q * ((u[i - 1, j] if q > 0.0 else here) - here) / du
            if j < nj - 1:
                q = 0.5 * (qv[i - 1, j + 1] + qv[i, j + 1])
                carried += q * ((here if q > 0.0 else u[i, j + 1]) - here) / dv
            if j > 0:
                q = 0.5 * (qv[i - 1, j] + qv[i, j])
                carried -= q * ((u[i, j - 1] if q > 0.0 else here) - here) / dv
            k = 0.5 * (cos[i - 1, j] + cos[i, j])
            speed = here - dt * carried / max(0.5 * (left + right), WET_M)
            speed -= dt * G * k * (level_r - level_l) / du
            other = 0.25 * (v[i - 1, j] + v[i, j] + v[i - 1, j + 1] + v[i, j + 1])
            size, before = math.hypot(speed, other), math.hypot(here, other)
            if size > 0.0:
                hold = max(0.0, 1.0 - dt * MU * G * k / size)
                drag = 1.0 + dt * G * max(before, 0.5 * size) / (XI * hu[i, j])
                out[i, j] = speed * hold / drag


@numba.njit(cache=False)  # type: ignore[untyped-decorator]
def _march(h: F64, b: F64, cos: F64, dx: float, dy: float, t_end: float, arrival: F64) -> int:
    """Runs until the flow nears the end of the mesh. Returns the steps, negative on a fault."""
    ni, nj = h.shape
    u, v = np.zeros((ni + 1, nj)), np.zeros((nj + 1, ni))
    new_u, new_v = np.zeros_like(u), np.zeros_like(v)
    qu, qv, hu, hv = np.zeros_like(u), np.zeros_like(v), np.zeros_like(u), np.zeros_like(v)
    t, steps, wet = 0.0, 0, 0
    for i in range(ni):
        if h[i].max() > WET_M:
            wet = i
        if h[i].max() > MARK_M:
            arrival[i] = 0.0
    while t < t_end and wet < ni - 4:
        last = min(wet + 3, ni - 2)
        rate = 1e-9
        for i in range(last + 1):
            for j in range(nj):
                if h[i, j] > WET_M:
                    c = math.sqrt(G * h[i, j])
                    along = max(abs(u[i, j]), abs(u[i + 1, j])) + c
                    across = max(abs(v[j, i]), abs(v[j + 1, i])) + c
                    rate = max(rate, along / dx + across / dy)
        dt = 0.45 / rate
        for turn in range(2):  # depths and discharges with the old speeds, then with the new
            for i in range(1, last + 1):
                for j in range(nj):
                    s = u[i, j]
                    down = h[i - 1, j] + b[i - 1, j] > h[i, j] + b[i, j]
                    hu[i, j] = h[i - 1, j] if s > 0.0 or (s == 0.0 and down) else h[i, j]
                    qu[i, j] = hu[i, j] * s
            for i in range(last + 1):
                for j in range(1, nj):
                    s = v[j, i]
                    down = h[i, j - 1] + b[i, j - 1] > h[i, j] + b[i, j]
                    hv[j, i] = h[i, j - 1] if s > 0.0 or (s == 0.0 and down) else h[i, j]
                    qv[j, i] = hv[j, i] * s
            if turn == 0:
                _faces(h, b, cos, u, v.T, qu, qv.T, hu, dx, dy, dt, last, new_u)
                _faces(h.T, b.T, cos.T, v, u.T, qv, qu.T, hv, dy, dx, dt, nj - 1, new_v)
                u, new_u = new_u, u
                v, new_v = new_v, v
        t += dt
        steps += 1
        for i in range(last + 1):
            for j in range(nj):
                h[i, j] -= dt * ((qu[i + 1, j] - qu[i, j]) / dx + (qv[j + 1, i] - qv[j, i]) / dy)
                if h[i, j] < -1e-9:
                    return -steps
                h[i, j] = max(h[i, j], 0.0)
                if h[i, j] > MARK_M and math.isnan(arrival[i]):
                    arrival[i] = t
                if h[i, j] > WET_M:
                    wet = max(wet, i)
    return steps


def grid(key: str, across_m: float) -> tuple[F64, F64, F64, F64]:
    """Places along the line, ground, cosine of its steepest slope, and the release at rest."""
    fall, deep, side, half, _ = VALLEYS[key]
    x = (np.arange(round(4700.0 / (4.0 * across_m))) + 0.5) * 4.0 * across_m
    y = (np.arange(round(half / across_m)) + 0.5) * across_m
    height, slope = side(y)
    bed = fall * (6000.0 - x)[:, None] + height[None, :]
    cos = np.broadcast_to(1.0 / np.sqrt(1.0 + fall**2 + slope**2), bed.shape).copy()
    inside = (x > 200.0) & (x < 1200.0)
    return x, bed, cos, np.where(inside[:, None], np.maximum(deep - height, 0.0)[None, :], 0.0)


def run(key: str, across_m: float, t_end: float = 400.0) -> dict[str, Any]:
    x, bed, cos, h = grid(key, across_m)
    start, arrival = float(h.sum()), np.full(len(x), np.nan)
    steps = _march(h, bed, cos, 4.0 * across_m, across_m, t_end, arrival)
    if steps < 0:
        raise SystemExit(f"{key} at {across_m} m: a depth fell below zero")
    reached = np.minimum.accumulate(np.where(np.isnan(arrival), np.inf, arrival)[::-1])[::-1]
    times = [float(np.interp(s, x, reached)) for s in STATIONS_M]
    return {
        "valley": key,
        "across_m": across_m,
        "along_m": 4.0 * across_m,
        "arrival_s": [round(t, 2) if math.isfinite(t) else None for t in times],
        "steps": steps,
        "mass_error": float(h.sum()) / start - 1.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("stage", choices=("run", "all"))
    parser.add_argument("--valley", choices=tuple(VALLEYS), default="A")
    args = parser.parse_args()
    runs = []
    for key in VALLEYS if args.stage == "all" else (args.valley,):
        for across_m in VALLEYS[key][4]:
            runs.append(run(key, across_m))
            print(runs[-1], flush=True)
    if args.stage == "run":
        return
    second = json.loads(SECOND.read_text())["reference_runs"]
    compared = []
    for key in VALLEYS:
        mine = [r["arrival_s"][-1] for r in runs if r["valley"] == key]
        theirs = [r for r in second if r["valley"] == key and r["form"] == "ground"]
        finest = min(theirs, key=lambda r: float(r["across_m"]))["arrival_s"]["0.02"][-1]
        ratio = (mine[1] - mine[2]) / (mine[0] - mine[1])
        compared.append(
            {
                "valley": key,
                "third_program_s": mine,
                "second_program_finest_s": finest,
                "finest_over_second_percent": round(100.0 * (mine[2] / finest - 1.0), 2),
                "on_an_endless_mesh_s": round(
                    mine[2] + (mine[2] - mine[1]) * ratio / (1 - ratio), 1
                ),
            }
        )
        print(compared[-1])
    record = {
        "provenance": "simulated",
        "generator": "scripts/runout_valley_third.py",
        "note": "Made-up valleys; no Langtang arrival or reach was read, no event was run, and "
        "nothing is r.avaflow. An AI agent wrote the program during a review; no person has "
        "reviewed it. 'on_an_endless_mesh_s' goes on from three meshes as if each halving "
        "shrank the change by the same share: an estimate and no result.",
        "stations_m": STATIONS_M,
        "runs": runs,
        "at_4500_m": compared,
    }
    RECORD.write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
