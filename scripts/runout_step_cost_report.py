"""Time a step of the current solver against earlier ones, on the 60 m corridor bed.

Writes `reports/runout/step_cost_v<solver version>.json`: milliseconds per step over the first
`SECONDS` of one run, for the solver in the tree and for `solver.py` as each `--revision` had it.
The runs take turns, and the least of `REPEATS` counts, because other jobs on the machine only ever
add time. **No arrival time and no reach is read, printed or written.**

    python scripts/runout_step_cost_report.py --revision v0.3.0=deb5e57 [--repo .] [--dem ...]

`--dem` is as in `runout_connectivity_report.py`, which has to be in the same directory.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import numpy as np
from runout_connectivity_report import ground_to_run_on
from runout_stability_report import RESOLUTION_M

from serac.models.runout import solver as current
from serac.models.runout.params import (
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.terrain import DEFAULT_AOI, CorridorTerrain

SOURCE = "src/serac/models/runout/solver.py"
SECONDS = 200.0
REPEATS = 5


def solver_at(repo: Path, revision: str) -> ModuleType:
    """`solver.py` as it was at a git revision, as a module of its own."""
    source = subprocess.run(
        ["git", "-C", str(repo), "show", f"{revision}:{SOURCE}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    module = ModuleType(f"solver_at_{revision}")
    sys.modules[module.__name__] = module
    exec(compile(source, f"{revision}:{SOURCE}", "exec"), module.__dict__)
    return module


def ms_per_step(module: ModuleType, ground: CorridorTerrain) -> tuple[float, int]:
    parameters = VoellmyParameters(
        release_volume_m3=5.6e7,
        ice_fraction=0.4,
        release_elevation_band_m=(4000.0, 4500.0),
        entrainment_coefficient=0.0,
        mu=0.01,
        xi_m_s2=1000.0,
        critical_shear_pa=0.0,
    )
    result = module.VoellmySolver(
        bed=np.asarray(ground.elevation, dtype=np.float64),
        domain_mask=ground.domain_mask,
        outflow_mask=ground.outflow_mask,
        erodible_depth=np.zeros(ground.shape),
        parameters=parameters,
        settings=SolverSettings(
            resolution_m=RESOLUTION_M,
            max_time_s=SECONDS,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    ).run(emplace_release(ground, parameters).depth)
    return 1000.0 * result.wall_time_s / result.steps, result.steps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path)
    parser.add_argument("--revision", action="append", default=[], metavar="NAME=REVISION")
    args = parser.parse_args()
    named = dict(item.split("=", 1) for item in args.revision)
    solvers = {name: solver_at(args.repo, revision) for name, revision in named.items()}
    solvers["current"] = current
    ground = ground_to_run_on(args.repo, args.dem, RESOLUTION_M, "links")
    times: dict[str, list[float]] = {name: [] for name in solvers}
    steps: dict[str, int] = {}
    for _ in range(REPEATS):
        for name, module in solvers.items():
            took, steps[name] = ms_per_step(module, ground)
            times[name].append(took)
    least = {name: min(values) for name, values in times.items()}
    out = {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_step_cost_report.py",
        "aoi_id": DEFAULT_AOI,
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "resolution_m": RESOLUTION_M,
        "dem_sha256": ground.dem_sha256,
        "provenance": "simulated",
        "simulated_s": SECONDS,
        "repeats": REPEATS,
        "note": (
            "Wall time per step only, on a laptop shared with other jobs; the least of the repeats "
            "counts. No arrival time or reach was read."
        ),
        "solvers": {
            name: {
                "revision": named.get(name, "the tree"),
                "steps": steps[name],
                "ms_per_step": round(least[name], 2),
                "ms_per_step_all": [round(value, 2) for value in times[name]],
                "current_over_this": round(least["current"] / least[name], 2),
            }
            for name in solvers
        },
    }
    path = args.repo / "reports" / "runout" / f"step_cost_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out["solvers"], indent=1))  # noqa: T201
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
