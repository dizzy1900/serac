"""What a smaller cell costs on the corridor bed: processor time for one simulated stretch.

Writes `reports/runout/grid_cost_v<solver version>.json`. The solver in the tree, and `solver.py`
as `--revision` had it, run the first `SECONDS` at 60 and 30 m. The earlier solver is there because
the timings of whole runs in `reports/runout/timing.json` are its. The corridor cannot be built on
smaller cells than 30 m, the elevation model's own. Costs below that are worked out, not measured:
cells go as `1 / dx**2` and steps as `1 / dx`. **No arrival time and no reach is read or written.**

    python scripts/runout_grid_cost_report.py --revision v0.2.0=<commit> [--repo .] [--dem ...]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import numpy as np
from runout_connectivity_report import ground_to_run_on
from runout_step_cost_report import solver_at

from serac.models.runout import solver as current
from serac.models.runout.params import (
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.terrain import CorridorTerrain

SECONDS = 300.0
CELLS_M = (60.0, 30.0)
BELOW_M = (20.0, 15.0, 10.0, 7.5, 5.0)
MU = 0.05


def cost(module: ModuleType, ground: CorridorTerrain, dx: float) -> dict[str, float]:
    parameters = VoellmyParameters(
        release_volume_m3=5.6e7,
        ice_fraction=0.4,
        release_elevation_band_m=(4000.0, 4500.0),
        entrainment_coefficient=0.0,
        mu=MU,
        xi_m_s2=1000.0,
        critical_shear_pa=0.0,
    )
    release = emplace_release(ground, parameters).depth
    solver = module.VoellmySolver(
        bed=np.asarray(ground.elevation, dtype=np.float64),
        domain_mask=ground.domain_mask,
        outflow_mask=ground.outflow_mask,
        erodible_depth=np.zeros(ground.shape),
        parameters=parameters,
        settings=SolverSettings(
            resolution_m=dx, max_time_s=SECONDS, stop_when_dry=False, stop_kinetic_fraction=0.0
        ),
    )
    began = time.process_time()
    steps = solver.run(release).steps
    spent = time.process_time() - began
    return {
        "processor_s": round(spent, 1),
        "steps": steps,
        "ms_per_step": round(1000 * spent / steps, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path)
    parser.add_argument("--revision", required=True, metavar="NAME=COMMIT")
    args = parser.parse_args()
    name, revision = args.revision.split("=", 1)
    solvers = {name: solver_at(args.repo, revision), f"v{SOLVER_VERSION}": current}
    measured: dict[str, dict[str, dict[str, float]]] = {n: {} for n in solvers}
    for dx in CELLS_M:
        ground = ground_to_run_on(args.repo, args.dem, dx, "links")
        for n, module in solvers.items():
            measured[n][f"{dx:g} m"] = cost(module, ground, dx)
    now = measured[f"v{SOLVER_VERSION}"]
    at_30, old_30 = now["30 m"]["processor_s"], measured[name]["30 m"]["processor_s"]
    out = {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_grid_cost_report.py",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "earlier_solver": {"name": name, "commit": revision},
        "simulated_s": SECONDS,
        "mu": MU,
        "note": "Processor time of single runs on a laptop shared with other jobs: good to perhaps "
        "a quarter. No arrival time or reach was read.",
        "measured": measured,
        "cost_at_30_m_over_earlier_solver": round(at_30 / old_30, 2),
        "cost_at_30_m_over_60_m": round(at_30 / now["60 m"]["processor_s"], 1),
        "worked_out_cost_over_30_m": {f"{dx:g} m": round((30.0 / dx) ** 3, 1) for dx in BELOW_M},
    }
    path = args.repo / "reports" / "runout" / f"grid_cost_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(out, indent=1) + f"\nwrote {path}\n")


if __name__ == "__main__":
    main()
