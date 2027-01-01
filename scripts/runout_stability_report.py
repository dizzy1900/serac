"""Run the current solver on the 60 m corridor bed for stability, mass balance and step cost.

Writes `reports/runout/corridor_stability_v<solver version>.json`: for each friction and bed, the
steps taken, the mass error, every numerical flag and the wall time per step. **No arrival time
and no reach is read, printed or written.** These runs are too short to say anything about the
event, and the solver may not be chosen on what it gives there.

    python scripts/runout_stability_report.py [--repo .] [--dem path/to/glo30_crop.tif]

`--dem` is as in `runout_connectivity_report.py`, which has to be in the same directory.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from runout_connectivity_report import ground_to_run_on

from serac.models.runout.connectivity import array_sha256
from serac.models.runout.params import (
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.solver import VoellmySolver
from serac.models.runout.terrain import DEFAULT_AOI, CorridorTerrain

RESOLUTION_M = 60.0
RUNS = [
    # bed, mu, simulated seconds
    ("filled", 0.002, 600.0),
    ("filled", 0.01, 1200.0),
    ("filled", 0.1, 600.0),
    ("filled", 0.3, 600.0),
    ("carved", 0.01, 600.0),
    ("raw", 0.01, 300.0),
]


def run(ground: CorridorTerrain, mu: float, seconds: float) -> dict[str, Any]:
    parameters = VoellmyParameters(
        release_volume_m3=5.6e7,
        ice_fraction=0.4,
        release_elevation_band_m=(4000.0, 4500.0),
        entrainment_coefficient=0.0,
        mu=mu,
        xi_m_s2=1000.0,
        critical_shear_pa=0.0,
    )
    solver = VoellmySolver(
        bed=np.asarray(ground.elevation, dtype=np.float64),
        domain_mask=ground.domain_mask,
        outflow_mask=ground.outflow_mask,
        erodible_depth=np.zeros(ground.shape),
        parameters=parameters,
        settings=SolverSettings(
            resolution_m=RESOLUTION_M,
            max_time_s=seconds,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )
    result = solver.run(emplace_release(ground, parameters).depth)
    flags = result.flags
    return {
        "mu": mu,
        "xi_m_s2": parameters.xi_m_s2,
        "release_volume_m3": parameters.release_volume_m3,
        "simulated_s": round(result.time_s, 3),
        "steps": result.steps,
        "ms_per_step": round(1000.0 * result.wall_time_s / result.steps, 2),
        "mass_error_relative": flags.mass_error_relative,
        "negative_depth_repairs": flags.negative_depth_repairs,
        "velocity_clipped_steps": flags.velocity_clipped_steps,
        "dt_floor_steps": flags.dt_floor_steps,
        "least_depth_m": float(result.final_depth.min()),
        "all_finite": bool(
            np.isfinite(result.final_depth).all() and np.isfinite(result.max_speed).all()
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path)
    args = parser.parse_args()
    filled = ground_to_run_on(args.repo, args.dem, RESOLUTION_M, "links")
    beds = {
        "filled": filled,
        "carved": ground_to_run_on(args.repo, args.dem, RESOLUTION_M, "carve"),
        "raw": replace(filled, elevation=filled.elevation_raw),
    }
    rows = []
    for name, mu, seconds in RUNS:
        ground = beds[name]
        bed = np.where(ground.domain_mask, ground.elevation, np.float32(0.0))
        rows.append({"bed": name, "bed_sha256": array_sha256(bed), **run(ground, mu, seconds)})
        print(json.dumps(rows[-1]), flush=True)  # noqa: T201
    out = {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_stability_report.py",
        "aoi_id": DEFAULT_AOI,
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "resolution_m": RESOLUTION_M,
        "dem_sha256": filled.dem_sha256,
        "provenance": "simulated",
        "note": (
            "Stability, mass balance and step cost only. No arrival time or reach was read. Wall "
            "times are from a laptop shared with other jobs."
        ),
        "runs": rows,
    }
    path = args.repo / "reports" / "runout" / f"corridor_stability_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
