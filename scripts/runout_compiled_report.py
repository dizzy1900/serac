"""Does the compiled step give the reference's result on the corridor bed, and what does it save?

Writes `reports/runout/compiled_v<solver version>.json`. The first `SECONDS` are run at 60 and 30 m
with both, and every field and number of the two results is compared, with no tolerance. So are
`LATE_S` from `LATE_FROM_S` on, when the water is strung out along the valley. The compiled step
alone runs `WHOLE_RUN_S`, to say what a member of an ensemble costs. **Only equality, steps and
processor time are printed or written: no arrival time and no reach.**

    python scripts/runout_compiled_report.py [--repo .] [--dem ...]

`--dem` is as in `runout_connectivity_report.py`, which has to be in the same directory.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from runout_connectivity_report import ground_to_run_on

from serac.models.runout.params import (
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.solver import RunResult, VoellmySolver
from serac.models.runout.terrain import DEFAULT_AOI, CorridorTerrain

SECONDS = 300.0
WHOLE_RUN_S = 4 * 3600.0
LATE_FROM_S = 2 * 3600.0
LATE_S = 30.0
CELLS_M = (60.0, 30.0)
MU = 0.05
EROSION = 1e-4
FIELDS = ("max_depth", "max_speed", "arrival_time_s", "final_depth")
NUMBERS = ("steps", "time_s", "entrained_volume_m3", "outflow_volume_m3", "final_volume_m3")


Start = tuple[Any, Any, Any]


def solve(
    ground: CorridorTerrain,
    dx: float,
    seconds: float,
    compiled: bool,
    start: Start | None = None,
    keep: list[Start] | None = None,
) -> tuple[RunResult, float]:
    """One run and its processor time. `keep` receives the state it ended in, to `start` another."""
    parameters = VoellmyParameters(
        release_volume_m3=5.6e7,
        ice_fraction=0.4,
        release_elevation_band_m=(4000.0, 4500.0),
        entrainment_coefficient=EROSION,
        mu=MU,
        xi_m_s2=1000.0,
        critical_shear_pa=1000.0,
    )
    solver = VoellmySolver(
        bed=np.asarray(ground.elevation, dtype=np.float64),
        domain_mask=ground.domain_mask,
        outflow_mask=ground.outflow_mask,
        erodible_depth=np.asarray(ground.erodible_depth, dtype=np.float64),
        parameters=parameters,
        settings=SolverSettings(
            resolution_m=dx,
            max_time_s=seconds,
            max_steps=10_000_000,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
        compiled=compiled,
    )
    h, hu, hv = start or (emplace_release(ground, parameters).depth, None, None)
    last: list[Any] = [None]

    def watch(t: float, dt: float, depth: Any, u: Any, v: Any) -> None:
        last[0] = depth, u, v

    began = time.process_time()
    result = solver.run(
        h, initial_hu=hu, initial_hv=hv, observers=[watch] if keep is not None else None
    )
    spent = time.process_time() - began
    if keep is not None:
        depth, u, v = last[0]
        keep.append((depth.copy(), depth * u, depth * v))
    return result, spent


def compare(
    ground: CorridorTerrain, dx: float, seconds: float, start: Start | None = None
) -> dict[str, Any]:
    fast, fast_s = solve(ground, dx, seconds, True, start)
    slow, slow_s = solve(ground, dx, seconds, False, start)
    same = all(
        np.array_equal(getattr(fast, name), getattr(slow, name), equal_nan=True) for name in FIELDS
    ) and all(getattr(fast, name) == getattr(slow, name) for name in NUMBERS)
    return {
        "equal_in_every_value": same and fast.flags == slow.flags,
        "reference": cost(slow, slow_s),
        "compiled": cost(fast, fast_s),
        "times_faster": round(slow_s / fast_s, 1),
    }


def cost(result: RunResult, spent: float) -> dict[str, float]:
    return {
        "processor_s": round(spent, 2),
        "steps": result.steps,
        "ms_per_step": round(1000.0 * spent / result.steps, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path)
    args = parser.parse_args()
    rows: dict[str, Any] = {}
    for dx in CELLS_M:
        ground = ground_to_run_on(args.repo, args.dem, dx, "links")
        solve(ground, dx, 5.0, True)  # load the compiled code before the clock starts
        kept: list[Start] = []
        solve(ground, dx, LATE_FROM_S, True, keep=kept)
        whole, whole_s = solve(ground, dx, WHOLE_RUN_S, True)
        rows[f"{dx:g} m"] = {
            "at_the_start": compare(ground, dx, SECONDS),
            "late": compare(ground, dx, LATE_S, kept[0]),
            "whole_run_compiled": cost(whole, whole_s),
        }
        sys.stdout.write(f"{dx:g} m: {json.dumps(rows[f'{dx:g} m'])}\n")
        sys.stdout.flush()
    out = {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_compiled_report.py",
        "aoi_id": DEFAULT_AOI,
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "dem_sha256": ground.dem_sha256,
        "mu": MU,
        "entrainment_coefficient": EROSION,
        "start_s": SECONDS,
        "late_from_s": LATE_FROM_S,
        "late_s": LATE_S,
        "whole_run_s": WHOLE_RUN_S,
        "note": (
            "Processor time of single runs on a laptop busy with other jobs. The whole run is one "
            "member that is not allowed to stop early. No arrival time or reach was read."
        ),
        "cells": rows,
    }
    path = args.repo / "reports" / "runout" / f"compiled_v{SOLVER_VERSION}.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {path}\n")


if __name__ == "__main__":
    main()
