"""How deep a false pit can be in cells that hold mean heights (ADR-0032, revision): geometry only.

A valley with a sharp floor and sides that rise by `s1` and `s2`, drawn in cells of `dx`. Its lowest
cells follow the axis in steps. Along the grid nearly, the lip between two steps is where the axis
runs on the edge between two rows, and the pit is where it runs through the lowest cell. That gives

    heights at the centre of a cell   dx * s1 * s2 / (s1 + s2)      (half a cell times the side)
    means over the cell               half of that                  (a quarter)

on a level floor, and less on any slope. The first holds for any two sides. The second is exact for
equal sides and a little low for unequal ones, where `exact_for_means` has the true value: the limit
then leaves a few false pits alone, which makes flow late and not early. This checks both on beds
drawn at random, with the steepness read off the cells as the step would have to, and looks at two
more things: how much shallower the pits are on steeper floors, and which hollows the half-cell
rerun of a filled ground has.

**No flow is run and no event's terrain is read.** The beds are random, so none of them is a valley
that ADR-0032 holds out. Writes `reports/v_valleys/depth_limit.json`.

    python scripts/runout_pit_depth_limit.py      # one process, under a minute
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import label

from serac.benchmark.simulate import _refine_surface
from serac.models.runout.connectivity import flood

ROOT = Path(__file__).resolve().parents[1]
F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
SEED, BEDS = 32, 300
LONG, WIDE = 60, 9
"""Length and half width of a drawn valley, cells."""
WAYS = ((0, 1), (1, 0), (1, 1), (1, -1))
SLOPE_OVER_SIDE = (0.0, 0.02, 0.05, 0.1, 0.2, 0.42)


def harmonic(s1: Any, s2: Any) -> Any:
    """What stands for the steepness of a valley whose two sides differ. 0 if one does not rise."""
    s1, s2 = np.maximum(s1, 0.0), np.maximum(s2, 0.0)
    return 2.0 * s1 * s2 / np.maximum(s1 + s2, 1e-12)


def limit(steepness: float, dx: float, *, averaged: bool) -> float:
    """The deepest false pit that cells of `dx` can make, m."""
    return (0.25 if averaged else 0.5) * dx * steepness


def exact_for_means(s1: float, s2: float) -> float:
    """The deepest false pit in means over cells of 1 m on a level floor, for any two sides.

    Across a cell the mean of the two sides is a parabola with its lowest point at
    `s1 * s2 / (2 * (s1 + s2))`. The lip is where two neighbouring rows are equally high, which is
    on the gentler side of the edge between them.
    """
    low, high = min(s1, s2), max(s1, s2)
    return low * (1.5 - math.sqrt(2.0 * low / (low + high)) - high / (2.0 * (low + high)))


def draw(
    angle: float, slope: float, sides: tuple[float, float], place: float, *, averaged: bool
) -> tuple[F64, BOOL, F64]:
    """Bed in cells of 1 m, the cells that count, and the distance along the valley."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    n = LONG + 2 * WIDE
    y, x = np.meshgrid(np.arange(n) - WIDE, np.arange(n) - WIDE, indexing="ij")

    def ground(px: F64, py: F64) -> F64:
        across = py * c - px * s
        rise = np.where(across > 0, sides[0] * across, -sides[1] * across)
        return slope * (n - px * c - py * s) + rise

    fine = (np.arange(16) + 0.5) / 16 - 0.5 if averaged else np.zeros(1)
    bed = np.mean([ground(x + i, y + place + j) for i in fine for j in fine], axis=0)
    along = x * c + (y + place) * s
    away = np.abs((y + place) * c - x * s)
    return bed, (away < WIDE - 1) & (along > -2) & (along < LONG - 4), along


def fill(bed: F64, mask: BOOL, along: F64) -> F64:
    """Every closed hollow filled to its lip, faces and corners. The valley drains at its end."""
    seeds = mask & (along > along[mask].max() - 2)
    return flood(bed, mask, seeds, 0.0, neighbours=8)[0]


def read_steepness(bed: F64, cells: BOOL) -> float:
    """The steepness of the ground beside a hollow, from the grid of heights alone.

    At each of its cells, the rise from one to three cells away on both sides, in the direction of
    the four in which the two rise most together; then the median over the cells.
    """
    found = []
    for r, c in zip(*np.nonzero(cells), strict=True):
        best = (-np.inf, 0.0)
        for dr, dc in WAYS:
            ends = [(r + k * dr, c + k * dc) for k in (-3, -1, 1, 3)]
            if any(not (0 <= a < bed.shape[0] and 0 <= b < bed.shape[1]) for a, b in ends):
                continue
            z = [float(bed[at]) for at in ends]
            run = 2.0 * math.hypot(dr, dc)
            left, right = (z[0] - z[1]) / run, (z[3] - z[2]) / run
            best = max(best, (left + right, float(harmonic(left, right))))
        found.append(best[1])
    return float(np.median(found))


def random_beds(averaged: bool) -> dict[str, Any]:
    rng = np.random.default_rng(SEED)
    pits = over_true = over_read = over_exact = 0
    true_share, read_share, read_well, refined_share = [0.0], [0.0], [], [0.0]
    by_slope = [0.0] * (len(SLOPE_OVER_SIDE) - 1)
    for _ in range(BEDS):
        s1, s2 = rng.uniform(0.15, 1.4, 2)
        side = float(harmonic(s1, s2))
        angle, slope = rng.uniform(0.0, 90.0), side * math.exp(rng.uniform(-6.0, -0.9))
        bed, mask, along = draw(angle, slope, (s1, s2), rng.uniform(), averaged=averaged)
        full = fill(bed, mask, along)
        depth = np.where(mask & (along > 4) & (along < LONG - 10), full - bed, 0.0)
        names, count = label(depth > 1e-6, np.ones((3, 3)))
        for k in range(1, count + 1):
            here = names == k
            deep, steep = float(depth[here].max()), read_steepness(bed, here)
            pits += 1
            read_well.append(steep / side)
            true_share.append(deep / limit(side, 1.0, averaged=averaged))
            over_true += true_share[-1] > 1.0
            over_exact += int(averaged and deep > exact_for_means(s1, s2))
            read_share.append(deep / max(limit(steep, 1.0, averaged=averaged), 1e-12))
            over_read += read_share[-1] > 1.0
            i = int(np.searchsorted(SLOPE_OVER_SIDE, slope / side, side="right")) - 1
            if i < len(by_slope):
                by_slope[i] = max(by_slope[i], true_share[-1])
        if averaged:  # the filled ground at half the cell size, as the harness makes it
            half, inside = _refine_surface(full, 2), np.kron(mask, np.ones((2, 2))) > 0.5
            way = _refine_surface(along, 2)
            left = np.where((way > 4) & (way < LONG - 10), fill(half, inside, way) - half, 0.0)
            refined_share.append(float(left.max()) / limit(side, 1.0, averaged=True))
    out: dict[str, Any] = {
        "beds": BEDS,
        "false_pits": pits,
        "deepest_over_the_limit": round(max(true_share), 2),
        "deeper_than_the_limit": over_true,
        "steepness_read_over_true_min_median_max": [
            round(float(q), 2) for q in np.quantile(read_well, (0.0, 0.5, 1.0))
        ],
        "deepest_over_the_limit_as_read": round(max(read_share), 2),
        "deeper_than_the_limit_as_read": over_read,
        "deepest_over_the_limit_by_slope_over_side": {
            f"{a} to {b}": round(top, 2)
            for a, b, top in zip(SLOPE_OVER_SIDE, SLOPE_OVER_SIDE[1:], by_slope, strict=False)
        },
    }
    if averaged:
        out["deeper_than_the_exact_value"] = int(over_exact)
        out["exact_value_over_the_limit_by_ratio_of_the_sides"] = {
            str(k): round(
                exact_for_means(1.0, k) / limit(float(harmonic(1.0, k)), 1.0, averaged=True), 2
            )
            for k in (1, 1.5, 2, 4, 8)
        }
        out["filled_then_halved_deepest_hollow_over_the_limit"] = round(max(refined_share), 2)
    return out


def main() -> None:
    report = {
        "provenance": "simulated",
        "generator": "scripts/runout_pit_depth_limit.py",
        "note": "Made-up beds, geometry only. A limit is that of the cell size and sides of a bed.",
        "heights_at_the_centre": random_beds(averaged=False),
        "means_over_the_cell": random_beds(averaged=True),
    }
    path = ROOT / "reports" / "v_valleys" / "depth_limit.json"
    path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
