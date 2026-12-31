"""Arrivals over level floors broken by drops: the runout solver against an independent 1-D scheme.

Writes `reports/runout/independent_1d_v<solver version>.json`. The tests measure these beds
against the runout solver's own answer on a fine grid, which cannot show that the answer is right.
The scheme here shares no code with it: hydrostatic reconstruction (Audusse et al. 2004) with the
pressure in the HLL flux, minmod slopes and Heun's method. The friction law is the same.

It is not a second model of an event, and it is not r.avaflow. The equations differ in one thing:
here gravity carries no `cos(theta)`. That matters on the ramps of 12 degrees and more, so only the
first three beds test the numbers closely. **No Langtang arrival or reach is read or used.**

Since 31 December 2026 the grid has a wall at both ends. Without one, water that ran back to the
upper end stayed in the first cell and the rest arrived late, by up to 12 % on these beds (gap 211).
The records of v0.6.0 and older were made without it and are kept. A run of such a solver now writes
`independent_1d_walled_v<version>.json`; `reports/runout/DROP_REFERENCE.md` compares the two.

    python scripts/runout_independent_1d.py [--workers 6]

The solver of another version needs the test beds of its own time. Copy this file and
`runout_grid_convergence.py` into `scripts/` of a checkout TREE of that version, and there:

    PYTHONPATH=TREE/src python TREE/scripts/runout_independent_1d.py --out DIR
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from test_runout_solver_acceptance import FLIGHTS, OTHER_FLIGHTS, flight_of_flats

from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION

F64 = NDArray[np.float64]
CELLS_M = (7.5, 15.0, 30.0, 60.0)
DRY_M = 1e-3
XI = 500.0
FIRST = {"depth": 15.0, "release": (300.0, 1140.0)}
OTHER = {"depth": 10.0, "release": (240.0, 960.0)}
BEDS = {name: (flight, FIRST) for name, (flight, _) in FLIGHTS.items()} | {
    name: (flight, OTHER) for name, flight in OTHER_FLIGHTS.items()
}
T_END_S = 2000.0
WALL_CELLS = 2
WALL_M = 1000.0
"""How far a wall stands above the last cell of the bed. `rates` treats ground as high as that as
closed; the end of its arrays it does not, and water that touches it never comes back."""
FIRST_WITH_A_WALL = (0, 7, 0)


def slopes(a: F64) -> F64:
    """Minmod differences per cell."""
    out = np.zeros_like(a)
    behind, ahead = a[1:-1] - a[:-2], a[2:] - a[1:-1]
    size = np.minimum(np.abs(behind), np.abs(ahead))
    out[1:-1] = np.where(behind * ahead > 0.0, np.copysign(size, behind), 0.0)
    return out


def velocity(h: F64, q: F64) -> F64:
    u: F64 = np.where(h > DRY_M, q / np.maximum(h, DRY_M), 0.0)
    return u


def rates(h: F64, q: F64, bed: F64, dx: float) -> tuple[F64, F64]:
    u, w = velocity(h, q), h + bed
    dh, dw, du = slopes(h), slopes(w), slopes(u)
    h_west, h_east = h - dh / 2.0, h + dh / 2.0
    b_west, b_east = w - dw / 2.0 - h_west, w + dw / 2.0 - h_east
    hl, ul, bl = h_east[:-1], (u + du / 2.0)[:-1], b_east[:-1]
    hr, ur, br = h_west[1:], (u - du / 2.0)[1:], b_west[1:]
    top = np.maximum(bl, br)
    sl, sr = np.maximum(hl + bl - top, 0.0), np.maximum(hr + br - top, 0.0)
    cl, cr = np.sqrt(GRAVITY * sl), np.sqrt(GRAVITY * sr)
    slow = np.minimum(np.minimum(ul - cl, ur - cr), 0.0)
    fast = np.maximum(np.maximum(ul + cl, ur + cr), 0.0)
    span = np.maximum(fast - slow, 1e-12)
    push_l, push_r = GRAVITY * sl**2 / 2.0, GRAVITY * sr**2 / 2.0
    mass = (fast * sl * ul - slow * sr * ur + slow * fast * (sr - sl)) / span
    along = (fast * (sl * ul**2 + push_l) - slow * (sr * ur**2 + push_r)) / span + slow * fast * (
        sr * ur - sl * ul
    ) / span
    out_h, out_q = np.zeros_like(h), -GRAVITY * (h_west + h_east) / 2.0 * (b_east - b_west)
    out_h[:-1] -= mass
    out_h[1:] += mass
    out_q[:-1] -= along + GRAVITY * hl**2 / 2.0 - push_l
    out_q[1:] += along + GRAVITY * hr**2 / 2.0 - push_r
    return out_h / dx, out_q / dx


def advance(h: F64, q: F64, bed: F64, dx: float, dt: float, mu: float) -> tuple[F64, F64]:
    """One Euler step, then Voellmy friction: Coulomb subtracted, the turbulent part implicit."""
    rate_h, rate_q = rates(h, q, bed, dx)
    h, q = np.maximum(h + dt * rate_h, 0.0), q + dt * rate_q
    u = velocity(h, q)
    left = np.maximum(np.abs(u) - dt * mu * GRAVITY, 0.0)
    k = dt * GRAVITY / (XI * np.maximum(h, DRY_M))
    return h, h * np.sign(u) * 2.0 * left / (1.0 + np.sqrt(1.0 + 4.0 * k * left))


def between_walls(bed: F64, *water: F64) -> tuple[F64, ...]:
    """The bed with a wall at each end, and the depth and momentum with none on the walls."""
    walled = np.pad(bed, WALL_CELLS, mode="edge")
    walled[:WALL_CELLS] += WALL_M
    walled[-WALL_CELLS:] += WALL_M
    return walled, *(np.pad(w, WALL_CELLS) for w in water)


class Flow(NamedTuple):
    """What `independent_flow` ends with."""

    arrival_s: float
    released: F64
    """Depth in each cell of the bed at the start."""
    depth: F64
    """Depth in each cell of the bed when the flow arrives."""
    on_the_walls: float
    """Greatest depth on a wall. Not zero would mean that a wall let water in."""


def independent_arrival(name: str, dx: float, offset: float = 0.0) -> float:
    """`flight_of_flats`, with the scheme of this file."""
    return independent_flow(name, dx, offset).arrival_s


def independent_flow(name: str, dx: float, offset: float = 0.0) -> Flow:
    (drop, spacing, ramp, station, mu), start = BEDS[name]
    fine = 8
    edge = (np.arange(int(9000 / dx) * fine) + 0.5) * dx / fine + offset
    into = np.maximum(edge % spacing - (spacing - ramp), 0.0) / ramp
    bed = 1000.0 - drop * (np.floor(edge / spacing) + into).reshape(-1, fine).mean(axis=1)
    x = (np.arange(bed.size) + 0.5) * dx
    low, high = start["release"]  # type: ignore[misc]
    h = np.where((x > low) & (x < high), start["depth"], 0.0).astype(np.float64)
    released, first = h, WALL_CELLS + int(np.searchsorted(x, station))
    bed, h, q = between_walls(bed, h, np.zeros_like(h))
    inside, t, arrival = slice(WALL_CELLS, -WALL_CELLS), 0.0, math.nan
    while t < T_END_S:
        dt = 0.2 * dx / float(np.max(np.abs(velocity(h, q)) + np.sqrt(GRAVITY * h)))
        h1, q1 = advance(h, q, bed, dx, dt, mu)
        h2, q2 = advance(h1, q1, bed, dx, dt, mu)
        h, q, t = (h + h2) / 2.0, (q + q2) / 2.0, t + dt
        if (h[first:] > 0.3).any():
            arrival = t
            break
    ends = max(float(h[:WALL_CELLS].max()), float(h[-WALL_CELLS:].max()))
    return Flow(arrival, released, h[inside], ends)


def measure(case: tuple[str, float, str]) -> tuple[tuple[str, float, str], float]:
    name, dx, scheme = case
    if scheme == "independent":
        return case, independent_arrival(name, dx)
    flight, start = BEDS[name]
    return case, flight_of_flats(dx, *flight, T_END_S, **start)  # type: ignore[arg-type]


def record_path(out: Path, kind: str, version: str = SOLVER_VERSION) -> Path:
    """Where a record goes. The older names are taken by records made without a wall."""
    walled = tuple(map(int, version.split("."))) < FIRST_WITH_A_WALL
    return out / f"{kind}{'_walled' if walled else ''}_v{version}.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out", type=Path, default=Path("reports/runout"))
    options = parser.parse_args()
    cases = [(name, dx, s) for dx in CELLS_M for name in BEDS for s in ("independent", "solver")]
    with Pool(options.workers) as pool:
        found = dict(pool.imap_unordered(measure, cases))
    beds = {}
    for name in BEDS:
        reference = found[name, CELLS_M[0], "independent"]
        beds[name] = {"independent_arrival_s_at_7.5_m": round(reference, 1)} | {
            scheme: {
                f"{dx:g} m": {
                    "arrival_s": round(found[name, dx, scheme], 1),
                    "error": round(found[name, dx, scheme] / reference - 1.0, 3),
                }
                for dx in CELLS_M
            }
            for scheme in ("solver", "independent")
        }
    report = {
        "provenance": "simulated",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_independent_1d.py",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "what_it_is": " ".join((__doc__ or "").split("\n\n")[1].split()),
        "limits": " ".join((__doc__ or "").split("\n\n")[2].split()),
        "reference_has_a_wall_at_both_ends": True,
        "beds": beds,
    }
    path = record_path(options.out, "independent_1d")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {path}\n")


if __name__ == "__main__":
    main()
