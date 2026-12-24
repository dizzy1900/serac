"""Record the solver verification cases for the solver version in the tree.

Writes `reports/runout/verification_v<SOLVER_VERSION>.json`. One file per version: the
unversioned `verification.json` is v0.2.0's, belongs to the frozen ensemble that solver ran, and is
never rewritten. Every case here is asserted in `tests/unit/models/test_runout_solver.py` or
`tests/unit/models/test_runout_solver_channels.py`; this script records the numbers, the tests
gate them. The dam break over a sill is the exception: it is a diagnostic and nothing gates it.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from test_runout_solver import (
    PRODUCTION_CFL,
    _terminal_velocity_error,
    make_parameters,
)
from test_runout_solver_channels import (
    FRICTIONLESS,
    REFLECTED_DEPTH,
    WIDTHS,
    bore_against_a_step,
    centroid_drift,
    channel_speed,
    march,
    oblique_channel,
    outflow_rate,
    ritter_in_a_channel,
)

from serac.models.runout.langtang import verification_path
from serac.models.runout.params import (
    GRAVITY,
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
)
from serac.models.runout.solver import VoellmySolver, ritter_solution

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
CFL_GRID = (PRODUCTION_CFL, 0.4, 0.2, 0.1, 0.05)


def ritter(n_cells: int) -> dict[str, float]:
    length, depth, t_end = 1000.0, 10.0, 12.0
    dx = length / n_cells
    shape = (3, n_cells)
    solver = VoellmySolver(
        bed=np.zeros(shape),
        domain_mask=np.ones(shape, dtype=bool),
        outflow_mask=np.zeros(shape, dtype=bool),
        erodible_depth=np.zeros(shape),
        parameters=make_parameters(mu=1e-9, xi_m_s2=1e12),
        settings=SolverSettings(
            resolution_m=dx,
            cfl=0.45,
            max_time_s=t_end,
            dry_depth_m=1e-4,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )
    centres = (np.arange(n_cells) + 0.5) * dx - length / 2.0
    h0 = np.where(centres < 0.0, depth, 0.0)[None, :] * np.ones((shape[0], 1))
    result = solver.run(h0)
    analytic, _ = ritter_solution(centres, result.time_s, depth)
    c0 = math.sqrt(GRAVITY * depth)
    inside = (centres > -0.9 * c0 * result.time_s) & (centres < 2.2 * c0 * result.time_s)
    numeric = result.final_depth[1]
    l1 = float(np.abs(numeric[inside] - analytic[inside]).sum() * dx)
    scale = float(np.abs(analytic[inside]).sum() * dx)
    return {
        "cells": n_cells,
        "dx_m": dx,
        "l1_m2": round(l1, 4),
        "l1_relative": round(l1 / scale, 5),
    }


def mass_conservation() -> dict[str, float]:
    shape = (24, 48)
    rng = np.random.default_rng(11)
    bed = 0.02 * np.arange(shape[1])[None, :] * np.ones((shape[0], 1))
    solver = VoellmySolver(
        bed=bed,
        domain_mask=np.ones(shape, dtype=bool),
        outflow_mask=np.zeros(shape, dtype=bool),
        erodible_depth=np.zeros(shape),
        parameters=make_parameters(),
        settings=SolverSettings(resolution_m=10.0, cfl=0.45, max_time_s=40.0, stop_when_dry=False),
    )
    h0 = np.zeros(shape)
    h0[8:16, 4:12] = 3.0 + rng.uniform(0.0, 0.5, size=(8, 8))
    expected = float(h0.sum() * solver.cell_area)
    result = solver.run(h0)
    # signed, so the direction of the residual is not lost
    return {
        "expected_m3": expected,
        "final_m3": result.final_volume_m3,
        "signed_relative_error": (result.final_volume_m3 - expected) / expected,
        "absolute_relative_error": abs(result.final_volume_m3 - expected) / expected,
    }


def lake_at_rest() -> dict[str, float]:
    shape = (20, 40)
    bed = np.random.default_rng(3).uniform(0.0, 4.0, size=shape)
    level = 6.0
    h0 = np.maximum(level - bed, 0.0)
    solver = VoellmySolver(
        bed=bed,
        domain_mask=np.ones(shape, dtype=bool),
        outflow_mask=np.zeros(shape, dtype=bool),
        erodible_depth=np.zeros(shape),
        parameters=make_parameters(),
        settings=SolverSettings(resolution_m=25.0, cfl=0.45, max_time_s=200.0, stop_when_dry=False),
    )
    result = solver.run(h0)
    wet = result.final_depth > 1e-9
    return {
        "steps": result.steps,
        "max_surface_deviation_m": float(np.abs((result.final_depth + bed)[wet] - level).max()),
        "max_speed_m_s": float(result.max_speed.max()),
    }


SILL_DISCHARGE = 9.794
"""m^2/s. Simple wave upstream, energy conserved over the lip, critical flow on the plateau.
Conserving energy across a step is an assumption beyond the differential equations, and
well-balanced schemes are known to differ there, so the ratio below is reported and not gated."""


def dam_break_over_a_sill(dx: float) -> float:
    """Discharge onto a dry plateau 12 m high from still water 16 m deep, over the estimate."""
    nx = int(2000 / dx)
    x = (np.arange(nx) + 0.5) * dx
    plateau = x > 1000.0
    _, _, _, trace = march(
        np.where(plateau, 12.0, 0.0) * np.ones((3, 1)),
        np.where(plateau, 0.0, 16.0) * np.ones((3, 1)),
        t_end=60.0,
        dx=dx,
        probe=lambda t, dt, h, u, v: (t, float(h[1, plateau].sum() * dx)),
        **FRICTIONLESS,
    )
    t, volume = (np.array(column) for column in zip(*trace, strict=True))
    late = t > 30.0
    return float(np.polyfit(t[late], volume[late], 1)[0] / SILL_DISCHARGE)


def confined_channels() -> dict[str, object]:
    """Speeds as a fraction of the analytic Voellmy value; see the channel tests for the setups."""

    def straight(kind: str, bank: float) -> dict[str, float]:
        return {
            f"{60 * cells} m": round(channel_speed(cells, kind, bank=bank), 4) for cells in WIDTHS
        }

    oblique = {}
    for angle, width in ((45.0, 240.0), (26.565, 240.0), (26.565, 120.0)):
        for kind in ("wall", "open"):
            speed, on_bank = oblique_channel(angle, width, kind)
            oblique[f"{angle:g} deg, {width:g} m, {kind}"] = {
                "speed_ratio": round(speed, 4),
                "peak_share_of_release_on_banks": on_bank,
            }
    bore = {}
    for dx in (20.0, 10.0):
        climbed, foot, speed = bore_against_a_step(1.4 * REFLECTED_DEPTH, dx)
        bore[f"{dx:g} m"] = {
            "share_of_inflow_on_step": climbed,
            "foot_depth_ratio": round(foot, 4),
            "bore_speed_ratio": round(speed, 4),
        }
    return {
        "setup": "slope 3%, depth 8 m, mu 0.005, xi 1000 m/s2, 60 m cells, from rest, 200 s",
        "straight_dry_banks_150_m": straight("open", 150.0),
        "straight_mask_walls_level_bed_outside": straight("wall", 0.0),
        "straight_mask_walls_bed_outside_raised_150_m": straight("wall", 150.0),
        "oblique": oblique,
        "bore_on_a_step_it_cannot_reach": bore,
        "ritter_l1_relative_200_cells": {
            "mask walls, level bed outside": round(ritter_in_a_channel("wall", 0.0), 5),
            "mask walls, bed outside +50 m": round(ritter_in_a_channel("wall", 50.0), 5),
            "dry banks +50 m": round(ritter_in_a_channel("open", 50.0), 5),
        },
    }


def mass_transport() -> dict[str, object]:
    """Where mass moves faster than the reported velocity. Zero is exact; 0.05 is the criterion."""
    return {
        "centroid_drift_by_slope_and_cell": {
            f"slope {slope:g}": {
                f"{dx:g} m": round(centroid_drift(slope, dx), 4) for dx in (60, 30)
            }
            for slope in (0.0, 0.03)
        },
        "outlet_discharge_ratio_by_slope": {
            f"slope {slope:g}": round(outflow_rate(slope)[0], 4) for slope in (0.0, 0.03)
        },
        "criterion_met": False,
        "note": (
            "Unmet on the 3% slope at 60 m cells (test_v16, strict xfail): the viscous mass flux "
            "adds to h u. First order in the cell size. A pile below its yield slope also "
            "flattens at zero reported speed (test_v18, strict xfail)."
        ),
    }


def main() -> None:
    errors = {f"{c:g}": round(_terminal_velocity_error(c), 5) for c in CFL_GRID}
    payload = {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_verification_report.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": (
            "Every case here except dam_break_over_a_sill is also asserted in "
            "tests/unit/models/test_runout_solver.py or test_runout_solver_channels.py; this file "
            "records the numbers, the tests gate them."
        ),
        "mass_conservation_closed_domain": mass_conservation(),
        "lake_at_rest": lake_at_rest(),
        "ritter_dam_break": [ritter(n) for n in (100, 200, 400)],
        "confined_channels": confined_channels(),
        "mass_transport": mass_transport(),
        "dam_break_over_a_sill": {
            "note": "diagnostic, not a gate: discharge over an energy-conserving estimate",
            "discharge_ratio": {
                f"{dx:g} m": round(dam_break_over_a_sill(dx), 4) for dx in (20.0, 10.0, 5.0)
            },
        },
        "production_cfl": PRODUCTION_CFL,
        "voellmy_terminal_velocity_relative_error_by_cfl": errors,
        "voellmy_terminal_velocity_at_production_cfl": errors[f"{PRODUCTION_CFL:g}"],
        "voellmy_terminal_velocity_note": (
            "Gravity and friction are applied as separate operators within a step, so the "
            f"balance is recovered only to first order in dt. At the production CFL of "
            f"{PRODUCTION_CFL:g} the settled speed sits "
            f"{errors[f'{PRODUCTION_CFL:g}'] * 100:.1f}% below the analytic value, which biases "
            "every modelled arrival time late. Reported, not removed."
        ),
    }
    path = verification_path(REPO / "reports" / "runout", SOLVER_VERSION)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201
    summary = {
        k: payload[k]
        for k in ("solver_version", "production_cfl", "voellmy_terminal_velocity_at_production_cfl")
    }
    print(json.dumps(summary, indent=1))  # noqa: T201


if __name__ == "__main__":
    main()
