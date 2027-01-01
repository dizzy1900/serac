"""How small the runout solver's cells must be for flow over drops to arrive on time.

Writes `reports/runout/grid_convergence_v<solver version>.json`: the error in arrival on the seven
beds of `runout_independent_1d.py`, from 60 m cells to 5 m, against the independent scheme there at
3.75 m. Down to 10 m each bed is also run with the grid moved along it, each place against its own
reference, because that alone moves the error by several points.

The beds are level floors joined by drops, one row of flow, with exact cell averages. They show the
error of the numbers only. The elevation model of the corridor has 30 m cells, so finer cells there
would not add a single feature of the valley. **No Langtang arrival or reach is read or used.**

The independent scheme has a wall at both ends of its grid since 31 December 2026 (gap 211). The
records of v0.6.0 and older were made without one; such a solver now writes a file with `walled` in
its name. `reports/runout/DROP_REFERENCE.md` compares the two.

    python scripts/runout_grid_convergence.py [--workers 4]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path

from runout_independent_1d import BEDS, flight_of_flats, independent_arrival, record_path

from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

CELLS_M = (60.0, 30.0, 20.0, 15.0, 10.0, 7.5, 5.0)
MOVED_DOWN_TO_M = 10.0
OFFSETS_M = (0.0, 15.0, 30.0, 45.0)
REFERENCE_M = 3.75
BOUND = 0.10

Case = tuple[str, float, float]


def reference(case: Case) -> tuple[Case, float]:
    name, offset, dx = case
    return case, independent_arrival(name, dx, offset)


def solver(case: tuple[Case, float]) -> tuple[Case, float, float]:
    """`(case, arrival, processor seconds)`. The run stops well after the flow is due."""
    (name, offset, dx), due = case
    flight, start = BEDS[name]
    began = time.process_time()
    arrival = flight_of_flats(dx, *flight, 1.25 * due, offset=offset, **start)  # type: ignore[arg-type]
    if not math.isfinite(arrival):
        raise RuntimeError(f"nothing arrived on {name} at {dx:g} m, moved {offset:g} m")
    return (name, offset, dx), arrival, time.process_time() - began


def coarsest_within(errors: dict[float, list[float]], bound: float) -> float | None:
    """The largest cell from which every finer one, at every place, is within `bound`."""
    best = None
    for dx in sorted(errors):
        if max(abs(e) for e in errors[dx]) > bound:
            break
        best = dx
    return best


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/runout"))
    options = parser.parse_args()
    places = [(name, offset) for name in BEDS for offset in OFFSETS_M]
    checks = [(name, 0.0, 2.0 * REFERENCE_M) for name in BEDS]
    with Pool(options.workers) as pool:
        due = dict(
            pool.imap_unordered(reference, [(n, o, REFERENCE_M) for n, o in places] + checks)
        )
        cases = [
            ((name, offset, dx), due[name, offset, REFERENCE_M])
            for dx in reversed(CELLS_M)
            for name, offset in places
            if offset == 0.0 or dx >= MOVED_DOWN_TO_M
        ]
        found = {case: (t, cpu) for case, t, cpu in pool.imap_unordered(solver, cases)}
    beds = {}
    every: dict[float, list[float]] = {dx: [] for dx in CELLS_M}
    for name in BEDS:
        errors = {
            dx: [
                found[name, o, dx][0] / due[name, o, REFERENCE_M] - 1.0
                for o in OFFSETS_M
                if (name, o, dx) in found
            ]
            for dx in CELLS_M
        }
        for dx in CELLS_M:
            every[dx] += errors[dx]
        beds[name] = {
            "reference_s": round(due[name, 0.0, REFERENCE_M], 1),
            "reference_at_twice_the_cell": round(
                due[name, 0.0, 2 * REFERENCE_M] / due[name, 0.0, REFERENCE_M] - 1.0, 4
            ),
            "error_by_cell_and_place": {
                f"{dx:g} m": [round(e, 3) for e in errors[dx]] for dx in CELLS_M
            },
            "coarsest_cell_within_10_percent_m": coarsest_within(errors, BOUND),
        }
    report = {
        "provenance": "simulated",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_grid_convergence.py",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "what_it_is": " ".join((__doc__ or "").split("\n\n")[1].split()),
        "limits": " ".join((__doc__ or "").split("\n\n")[2].split()),
        "reference": f"the independent scheme at {REFERENCE_M:g} m cells",
        "reference_has_a_wall_at_both_ends": True,
        "grid_moved_by_m": list(OFFSETS_M),
        "grid_moved_only_for_cells_of_at_least_m": MOVED_DOWN_TO_M,
        "bound": BOUND,
        "beds": beds,
        "all_beds": {
            f"{dx:g} m": {
                "earliest": round(min(every[dx]), 3),
                "latest": round(max(every[dx]), 3),
                "within_bound": sum(abs(e) <= BOUND for e in every[dx]),
                "of": len(every[dx]),
            }
            for dx in CELLS_M
        },
        "coarsest_cell_within_10_percent_everywhere_m": coarsest_within(every, BOUND),
    }
    path = record_path(options.out, "grid_convergence")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(report["all_beds"], indent=1) + f"\nwrote {path}\n")


if __name__ == "__main__":
    main()
