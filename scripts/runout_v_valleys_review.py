"""Independent review of ADR-0032: the pit rule and the filling, on beds its author did not choose.

Made-up valleys only. None of them is a case that ADR-0032 holds out for its tests T1 to T5: the
sides, slopes and angles differ, and the bend turns by 35 degrees and not 20. **No event is run and
no Langtang file is read.** Writes `reports/v_valleys/review.json`:

- `rule`: does `side * tan(turn) > slope` say where the pits are, in straight valleys drawn at
  random, in valleys that bend and where the slope changes, for cells that hold the height at their
  centre and cells that hold the mean? How deep are the pits against the proposed limit?
- `filling`: straight and bent valleys with friction well below the slope;
- `near_the_friction_limit`: the same filling where friction nearly holds the flow;
- `real_hollows`: a valley along the grid, which has no false pits, with closed hollows that are
  really there and just shallower than the proposed limit, so that the step fills them.

An arrival is the first moment with 0.5 m of water, as the benchmark defines it. The reference is
the same solver at 15 m cells, along the grid or in the same bend, with real hollows left in.

    python scripts/runout_v_valleys_review.py      # one process, about a minute
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import label
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

from runout_v_valleys import arrival, effect

from serac.models.runout.connectivity import flood
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

ROOT = Path(__file__).resolve().parents[1]
F64 = NDArray[np.float64]
STEP = 2.0
"""Spacing of the points of a valley's axis, m."""


def turn(angle: Any) -> Any:
    """Angle to the nearest grid axis or diagonal, degrees."""
    from_axis = np.abs((np.asarray(angle) + 45.0) % 90.0 - 45.0)
    return np.minimum(from_axis, 45.0 - from_axis)


@dataclass
class Drawn:
    """A valley along any line, drawn in cells."""

    bed: F64
    mask: NDArray[np.bool_]
    along: F64
    away: F64
    dx: float
    end: float

    def filled(self, limit: float = math.inf) -> F64:
        """Closed hollows filled to the lip, but for those deeper than `limit`."""
        seeds = self.mask & (self.along > self.end - 3 * self.dx) & (self.away < self.dx)
        full = flood(self.bed, self.mask, seeds, 0.0, neighbours=8)[0]
        depth = np.where(self.mask, full - self.bed, 0.0)
        names, n = label(depth > 1e-9, np.ones((3, 3)))
        out = self.bed.copy()
        for k in range(1, n + 1):
            here = names == k
            if depth[here].max() <= limit:
                out[here] = full[here]
        return out


def draw(
    heading: F64,
    level: F64,
    side: float,
    dx: float,
    half: float,
    *,
    place: tuple[float, float] = (0.0, 0.0),
    averaged: bool = False,
    hollow: tuple[float, float, float] | None = None,
) -> Drawn:
    """The valley whose axis has these headings and levels every `STEP`.

    `hollow` is `(depth, length, every)`: closed hollows in the floor from 1500 to 4300 m.
    """
    s = np.arange(heading.size) * STEP
    a = np.radians(heading)
    line = np.c_[np.cumsum(np.cos(a)), np.cumsum(np.sin(a))] * STEP
    ahead = np.c_[np.cos(a), np.sin(a)]
    tree, fall = cKDTree(line), np.gradient(level, s)
    west, south = line.min(axis=0) - half - dx + np.array(place) * dx
    cells = ((line.max(axis=0) + half + 2 * dx - (west, south)) / dx).astype(int) + 1
    x, y = np.meshgrid(
        west + (np.arange(cells[0]) + 0.5) * dx, south + (np.arange(cells[1]) + 0.5) * dx
    )

    def ground(px: F64, py: F64) -> tuple[F64, F64, F64]:
        points = np.c_[px.ravel(), py.ravel()]
        i = tree.query(points)[1]
        off = points - line[i]
        across = np.abs(ahead[i, 0] * off[:, 1] - ahead[i, 1] * off[:, 0])
        past = (ahead[i] * off).sum(axis=1)
        along = s[i] + past
        floor = level[i] + fall[i] * past
        if hollow is not None:
            depth, length, every = hollow
            phase = (along - 1500.0) % every
            inside = (along > 1500.0) & (along < 4300.0) & (phase < length)
            lip = floor + fall[i] * (length - phase)
            floor = np.where(inside, lip - depth, floor)
        return tuple(q.reshape(px.shape) for q in (floor + side * across, across, along))  # type: ignore[return-value]

    bed, away, along = ground(x, y)
    if averaged:
        parts = (np.arange(5) + 0.5) / 5 - 0.5
        bed = np.mean([ground(x + i * dx, y + j * dx)[0] for i in parts for j in parts], axis=0)
    return Drawn(bed, away < half, along, away, dx, float(s[-1]))


def rule() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for averaged in (False, True):
        rng = np.random.default_rng(20261230)
        agree = missed = extra = 0
        deepest = 0.0
        for _ in range(120):
            dx, side = float(rng.choice([20.0, 30.0, 60.0, 90.0])), rng.uniform(0.15, 1.4)
            angle, slope = rng.uniform(0.0, 90.0), math.exp(rng.uniform(-4.6, -1.9))
            s = np.arange(0.0, 60 * dx, STEP)
            place = (rng.uniform(), rng.uniform())
            v = draw(
                np.full(s.size, angle),
                (s[-1] - s) * slope,
                side,
                dx,
                8 * dx,
                place=place,
                averaged=averaged,
            )
            way = v.mask & (v.along > 5 * dx) & (v.along < v.end - 6 * dx)
            pit = float((v.filled() - v.bed)[way].max())
            says = side * math.tan(math.radians(float(turn(angle)))) > slope
            agree += (pit > 0.01) == says
            missed += pit > 0.01 and not says
            extra += says and pit <= 0.01
            deepest = max(deepest, pit / (0.5 * dx * side))
        out["straight, " + ("mean" if averaged else "centre")] = {
            "beds": 120,
            "agree": agree,
            "pits_the_rule_misses": missed,
            "no_pits_where_the_rule_says_so": extra,
            "deepest_pit_over_the_limit": round(deepest, 2),
        }
        for what in ("bend", "slope changes"):
            rng = np.random.default_rng(20261231)
            both = neither = missed = extra = 0
            deepest = 0.0
            for _ in range(40):
                dx, side = float(rng.choice([30.0, 60.0])), rng.uniform(0.2, 1.2)
                s = np.arange(0.0, 80 * dx, STEP)
                if what == "bend":
                    swing = np.sin(2 * np.pi * s / (rng.uniform(25, 60) * dx))
                    heading = rng.uniform(0, 90) + rng.uniform(15, 40) * swing
                    slope = np.full(s.size, rng.uniform(0.01, 0.12))
                else:
                    heading = np.full(s.size, rng.uniform(2, 43))
                    slope = 0.15 * np.exp(-2.7 * s / s[-1])
                level = np.cumsum(slope[::-1])[::-1] * STEP
                v = draw(
                    heading,
                    level,
                    side,
                    dx,
                    6 * dx,
                    place=(rng.uniform(), rng.uniform()),
                    averaged=averaged,
                )
                pits = np.where(v.mask, v.filled() - v.bed, 0.0)
                says_there = side * np.tan(np.radians(turn(heading))) > slope
                for first in range(5, 70, 5):  # reaches of five cells
                    lo, hi = first * dx, (first + 5) * dx
                    share = says_there[(s >= lo) & (s < hi)].mean()
                    if 0.1 < share < 0.9:
                        continue
                    here = pits[(v.along >= lo) & (v.along < hi)].max()
                    deepest = max(deepest, here / (0.5 * dx * side))
                    both += here > 0.01 and share > 0.5
                    neither += here <= 0.01 and share < 0.5
                    missed += here > 0.01 and share < 0.5
                    extra += here <= 0.01 and share > 0.5
            out[f"{what}, " + ("mean" if averaged else "centre")] = {
                "reaches": int(both + neither + missed + extra),
                "agree": int(both + neither),
                "pits_the_rule_misses": int(missed),
                "no_pits_where_the_rule_says_so": int(extra),
                "deepest_pit_over_the_limit": round(float(deepest), 2),
            }
    return out


LENGTH, STATION, HALF = 6000.0, 4500.0, 420.0


def flow_valley(
    shape: str | float,
    side: float,
    slope: float,
    dx: float,
    hollow: tuple[float, float, float] | None = None,
) -> Drawn:
    s = np.arange(0.0, LENGTH, STEP)
    heading = (
        11.0 + 35.0 * np.sin(2 * np.pi * np.maximum(s - 1200.0, 0.0) / 2400.0)
        if shape == "bend"
        else np.full(s.size, float(shape))
    )
    return draw(heading, (LENGTH - s) * slope, side, dx, HALF, hollow=hollow)


def run(v: Drawn, bed: F64, side: float, release: float, friction: dict[str, float]) -> Any:
    held = v.mask & (v.along > 200) & (v.along < 1200)
    pool = np.where(held, np.maximum(release - side * v.away, 0.0), 0.0)
    station = v.mask & (np.abs(v.along - STATION) < v.dx) & (v.away < max(60.0, 0.8 * v.dx))
    return arrival(bed, pool, v.mask, station, v.dx, friction=friction, rise=0.5, until=1500.0)


def filling(near_limit: bool) -> list[dict[str, Any]]:
    rows = []
    cases: list[tuple[str | float, float, float, float]] = (
        [(a, 0.03, mu, 24.0) for mu in (0.03, 0.025, 0.02) for a in (0.0, 11.0)]
        if near_limit
        else [(a, 0.05, 0.01, r) for r in (24.0, 36.0) for a in (0.0, 11.0, 28.0, "bend")]
    )
    side = 0.5
    for shape, slope, mu, release in cases:
        friction = {"mu": mu, "xi": 800.0}
        fine = flow_valley(shape if shape == "bend" else 0.0, side, slope, 15.0)
        limit = 0.5 * 15.0 * side
        reference = run(fine, fine.filled(limit), side, release, friction)
        for dx in (30.0, 60.0):
            v = flow_valley(shape, side, slope, dx)
            rows.append(
                {
                    "valley": shape if shape == "bend" else f"straight, {shape:.0f} degrees",
                    "side": side,
                    "slope": slope,
                    "mu": mu,
                    "release_m": release,
                    "cells_m": dx,
                    "as_drawn": effect(run(v, v.bed, side, release, friction), reference),
                    "pits_filled": effect(
                        run(v, v.filled(0.5 * dx * side), side, release, friction), reference
                    ),
                }
            )
    return rows


def real_hollows() -> list[dict[str, Any]]:
    rows = []
    friction = {"mu": 0.01, "xi": 800.0}
    for side, slope, release in ((0.5, 0.08, 30.0), (0.8, 0.08, 40.0)):
        for every, count in ((1400.0, 2), (700.0, 4)):
            for dx in (30.0, 60.0):
                limit = 0.5 * dx * side
                hollow = (0.95 * limit, 200.0, every)
                fine = flow_valley(0.0, side, slope, 15.0, hollow)
                reference = run(fine, fine.bed, side, release, friction)
                v = flow_valley(0.0, side, slope, dx, hollow)
                rows.append(
                    {
                        "hollows": count,
                        "depth_m": round(hollow[0], 1),
                        "side": side,
                        "slope": slope,
                        "cells_m": dx,
                        "hollows_kept": effect(run(v, v.bed, side, release, friction), reference),
                        "hollows_filled": effect(
                            run(v, v.filled(limit), side, release, friction), reference
                        ),
                    }
                )
    return rows


def main() -> None:
    report = {
        "provenance": "simulated",
        "generator": "scripts/runout_v_valleys_review.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": "Made-up valleys. Effects are arrival / reference - 1; null: no arrival in 1500 s.",
        "rule": rule(),
        "filling": filling(near_limit=False),
        "near_the_friction_limit": filling(near_limit=True),
        "real_hollows": real_hollows(),
    }
    path = ROOT / "reports" / "v_valleys" / "review.json"
    path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
