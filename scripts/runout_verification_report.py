"""Record the solver verification cases for the solver version in the tree.

Writes `reports/runout/verification_v<SOLVER_VERSION>.json`. One file per version: the
unversioned `verification.json` is v0.2.0's, belongs to the frozen ensemble that solver ran, and is
never rewritten. Every case here is asserted in `tests/unit/models/test_runout_solver.py`,
`test_runout_solver_channels.py` or `test_runout_solver_acceptance.py`; this script records the
numbers, the tests gate them. Cases the solver does not meet are recorded with
`criterion_met: false` or under `unmet_acceptance_cases`; the tests carry them as strict expected
failures.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from test_runout_solver import (
    PRODUCTION_CFL,
    _terminal_velocity_error,
    make_parameters,
)
from test_runout_solver_acceptance import (
    ANGLES,
    DIAGONALS,
    FLIGHTS,
    OTHER_FLIGHTS,
    RISES,
    STEPPED,
    UNMET,
    chain,
    climb_along_a_diagonal,
    climb_over,
    dam_leak,
    flight_of_flats,
    jet_onto_a_plateau,
    mass_drift,
    other_flight,
    ramp_energy_rise,
    run_up_centroid,
    side_branch,
    sill_discharge,
    staircase,
    staircase_front_speed,
)
from test_runout_solver_channels import (
    REFLECTED_DEPTH,
    SUBCRITICAL,
    SUPERCRITICAL,
    THIN_FLOWS,
    WIDTHS,
    adverse_run_up,
    bore_against_a_step,
    centroid_drift,
    channel_speed,
    film_over_a_cliff,
    front_speed,
    oblique_channel,
    outflow_rate,
    ritter_in_a_channel,
    run_onto_a_gentler_slope,
    sheet_speed,
    slab_creep,
)

from serac.models.runout import solver as solver_module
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


def sill_before() -> dict[str, object]:
    """The same case on earlier solvers, read back from v0.3.0's own record."""
    path = verification_path(REPO / "reports" / "runout", "0.3.0")
    recorded = json.loads(path.read_text(encoding="utf-8"))["dam_break_over_a_sill"]
    return {
        "0.2.0": recorded["discharge_ratio_solver_v0.2.0"],
        "0.3.0": recorded["discharge_ratio"],
    }


def sill() -> dict[str, object]:
    ratio = {f"{dx:g} m": round(sill_discharge(dx), 4) for dx in (20.0, 10.0, 5.0, 2.5)}
    values = list(ratio.values())
    return {
        "discharge_ratio": ratio,
        "discharge_ratio_by_earlier_solver": sill_before(),
        "tolerance": 0.15,
        "criterion_met_by_cell": {k: abs(v - 1.0) <= 0.15 for k, v in ratio.items()},
        "does_not_fall_under_refinement": values == sorted(values),
        "note": (
            "Discharge of a 16 m dam break onto a dry 12 m plateau over 9.794 m2/s, which assumes "
            "that energy is conserved over the lip and the flow is critical on the plateau. That "
            "is more than the differential equations say, and well-balanced schemes are known to "
            "differ there."
        ),
    }


def corners() -> dict[str, object]:
    """Fronts along channels that turn corners, 60 m cells, over the analytic speed."""

    def oblique(width: float) -> dict[str, float]:
        return {
            f"{angle:g} deg": round(oblique_channel(angle, width, "open")[0], 4) for angle in ANGLES
        }

    return {
        "tolerance": 0.1,
        "one_cell_wide_joined_only_at_corners": {
            pattern: round(staircase_front_speed(*chain(pattern, carved=False)), 4)
            for pattern in ("E", "D", "ED", "EED", "EEEED")
        },
        "one_cell_wide_carved_through_faces": {
            pattern: round(staircase_front_speed(*chain(pattern, carved=True)), 4)
            for pattern in ("D", "ED", "EED", "EEEED")
        },
        "staircases": {
            f"{cells} cells wide, one up in {run_length}": round(
                staircase_front_speed(*staircase(run_length, cells)), 4
            )
            for cells in (2, 4)
            for run_length in (1, 2, 3)
        },
        "speed_in_oblique_channels": {
            "tolerance": 0.05,
            "240 m": oblique(240.0),
            "120 m": oblique(120.0),
        },
    }


def mass_transport() -> dict[str, object]:
    """Does mass move at the speed the solver reports, and only then? Zero is exact."""
    stepped = {f"{dx:g} m": round(mass_drift(*STEPPED, dx, 60.0), 4) for dx in (90, 60, 30, 15)}
    return {
        "centroid_drift_by_slope_and_cell": {
            f"slope {slope:g}": {
                f"{dx:g} m": round(centroid_drift(slope, dx, **friction), 4) for dx in (90, 60, 30)
            }
            for slope, friction in SUPERCRITICAL.items()
        },
        "centroid_drift_subcritical": {
            "setup": "slope 5%, depth 2 m, mu 0.04, xi 300 m/s2: Froude number 0.55",
            "against_the_terminal_speed_by_cell": {
                f"{dx:g} m": round(centroid_drift(dx=dx, **SUBCRITICAL), 4)
                for dx in (90, 60, 30, 15)
            },
            "against_the_mean_reported_speed_by_cell": stepped,
            "criterion": 0.05,
            "criterion_met": max(abs(value) for value in stepped.values()) < 0.05,
        },
        "front_speed_over_terminal_speed": {
            f"slope {slope:g}": {f"{dx:g} m": round(front_speed(slope, dx), 4) for dx in (90, 60)}
            for slope in (0.03, 0.1, 0.2)
        },
        "outlet_discharge_ratio_by_slope": {
            f"slope {slope:g}": round(outflow_rate(slope)[0], 4) for slope in (0.0, 0.03)
        },
        "slab_below_yield_after_30_min": {
            "setup": "5 m slab at rest on a 20% slope, mu 0.3; the exact answer is no motion",
            "by_cell": {
                f"{dx:g} m": dict(
                    zip(
                        ("centroid_travel_m", "front_travel_m"),
                        (round(value, 2) for value in slab_creep(dx)),
                        strict=True,
                    )
                )
                for dx in (90.0, 60.0, 30.0)
            },
        },
    }


def thin_flow() -> dict[str, float]:
    """Sheets launched at the analytic terminal speed: what fraction of it they hold."""
    return {
        f"slope {slope:g}, h {depth:g} m, mu {mu:g}, xi {xi:g}, {dx:g} m cells": round(
            sheet_speed(slope, depth, mu, xi, dx), 4
        )
        for slope, depth, mu, xi in THIN_FLOWS
        for dx in (90.0, 60.0)
    }


def energy_and_run_up() -> dict[str, object]:
    cliff = {}
    for pool in (8.0, 40.0):
        for film in (0.03, 0.3, 1.0, 3.0):
            kinetic, rise = film_over_a_cliff(pool, film)
            cliff[f"pool {pool:g} m, film {film:g} m"] = {
                "peak_kinetic_over_available": round(kinetic, 3),
                "peak_total_energy_rise_over_available": round(rise, 3),
            }
    tips = {
        f"slope {slope:g}": {
            f"{dx:g} m": round(adverse_run_up(slope, dx), 1) for dx in (90.0, 60.0, 30.0, 15.0, 7.5)
        }
        for slope in (0.05, 0.1, 0.3)
    }
    return {
        "film_over_a_150_m_cliff": {
            "cases": cliff,
            "criterion": "total energy never rises in a closed frictionless box",
            "criterion_met": all(
                case["peak_total_energy_rise_over_available"] <= 0.0 for case in cliff.values()
            ),
        },
        "run_up_on_an_adverse_slope_m": {
            "setup": "5 m of frictionless flow at 30 m/s climbing a plane",
            "by_slope_and_cell": tips,
            "criterion": "60 m cells within 10% of 15 m cells, on the 10% slope",
            "criterion_met": abs(tips["slope 0.1"]["60 m"] / tips["slope 0.1"]["15 m"] - 1) <= 0.1,
        },
        "run_up_of_the_centre_of_mass_over_velocity_head": {
            f"slope {slope:g}": {
                f"{dx:g} m": round(run_up_centroid(slope, dx), 4) for dx in (90.0, 60.0, 30.0, 15.0)
            }
            for slope in (0.05, 0.1)
        },
    }


def raised_ground() -> dict[str, object]:
    """Steps to climb, lips to fall over and dams to hold, from the reviews of the first v0.4.0."""
    cells = (60.0, 30.0, 15.0)
    climbs = {}
    for height, over in RISES:
        for dx in cells:
            rise, past, speed = climb_over(height, over, dx)
            climbs[f"{height:g} m over {over} cells, {dx:g} m cells"] = {
                "greatest_energy_rise": round(rise, 4),
                "share_past": round(past, 3),
                "speed_past_over_energy_speed": round(
                    speed / math.sqrt(900.0 - 2.0 * GRAVITY * height), 3
                ),
            }
    flights = {}
    for name, (flight, expected) in FLIGHTS.items():
        arrivals = {dx: flight_of_flats(dx, *flight, 1.5 * expected) for dx in cells}
        flights[name] = {
            f"{dx:g} m": {"arrival_s": round(at), "error": round(at / expected - 1.0, 3)}
            for dx, at in arrivals.items()
        }
    held = {}
    for angle in (0.0, 20.0, 45.0):
        for dx in (60.0, 30.0):
            held[f"{angle:g} deg, {dx:g} m cells"] = [
                next(
                    (float(level) for level in range(30, 8, -2) if holds(angle, share, level, dx)),
                    None,
                )
                for share in (0.0, 0.25, 0.5)
            ]
    return {
        "climb_of_5_m_at_30_m_s_without_friction": {
            "cases": climbs,
            "cases_with_a_rise": sum(c["greatest_energy_rise"] > 0.0 for c in climbs.values()),
            "note": (
                "With the bed's own cos(theta) in the equations, as shipped. They lift water "
                "u^2 / 2g cos(theta), so part of a rise on a ramp is theirs and not the scheme's. "
                "The tests of these cases set it to 1, and then there is none."
            ),
        },
        "flight_of_flats_arrival_at_5_km": {
            "tolerance": 0.1,
            "reference": "the same solver at 3.75 m cells; negative is early",
            "cases": flights,
        },
        "greatest_pond_a_30_m_dam_holds_m": {
            "setup": (
                "flanks 1:2; still water, levels tried every 2 m, 0.5% leaked in 200 s; the dam "
                "shifted by 0, 1/4 and 1/2 of a cell"
            ),
            "cases": held,
        },
    }


def corners_and_edges() -> dict[str, object]:
    """Climbs through corners, long ramps, jets over an edge, more flats: from the third review."""

    def diagonals() -> dict[str, object]:
        diagonal = {}
        for kind in DIAGONALS:
            for height in (10.0, 20.0, 40.0):
                rise, late, past, speed = climb_along_a_diagonal(kind, height)
                diagonal[f"{kind}, {height:g} m"] = {
                    "greatest_energy_rise": round(rise, 5),
                    "greatest_energy_rise_over_the_least_so_far": round(late, 6),
                    "share_past": round(past, 3),
                    "speed_past_over_energy_speed": round(
                        speed / math.sqrt(900.0 - 2.0 * GRAVITY * height), 3
                    ),
                }
        return diagonal

    def ramps() -> dict[str, float]:
        return {
            f"slope {slope:g}, {depth:g} m deep, {dx:g} m cells": round(
                ramp_energy_rise(slope, depth, 40.0, dx), 4
            )
            for slope in (0.1, 0.2, 0.3, 0.6, 1.0)
            for depth in (5.0, 10.0)
            for dx in (60.0, 30.0, 15.0)
        }

    shipped = (diagonals(), ramps())
    own_cosine = solver_module._bed_cos_theta
    solver_module._bed_cos_theta = lambda bed, mask, dx: np.ones_like(bed)
    try:
        plain = (diagonals(), ramps())
        jets = {
            f"{drop:g} m, {depth:g} m deep, {spare:+g} m/s": dict(
                zip(
                    ("speed_back_over_dam_break", "greatest_energy_rise"),
                    (round(value, 5) for value in jet_onto_a_plateau(drop, depth, spare)),
                    strict=True,
                )
            )
            for drop, depth, spare in (
                (50.0, 1.0, -0.3),
                (50.0, 2.0, -1.0),
                (150.0, 1.0, -0.3),
                (150.0, 1.0, 0.3),
            )
        }
    finally:
        solver_module._bed_cos_theta = own_cosine
    flats = {}
    for name in OTHER_FLIGHTS:
        for offset in (0.0, 15.0, 30.0, 45.0):
            reference = other_flight(name, 7.5, offset)
            flats[f"{name}, grid shifted {offset:g} m"] = {
                "reference_s": round(reference),
                **{
                    f"{dx:g} m": round(other_flight(name, dx, offset) / reference - 1.0, 3)
                    for dx in (60.0, 30.0)
                },
            }
    return {
        "climb_along_a_channel_at_45_degrees": {
            "setup": "5 m at 30 m/s without friction, five cells before the step, 60 m cells",
            "as_shipped": shipped[0],
            "with_cos_theta_1": plain[0],
        },
        "energy_rise_on_a_ramp_too_long_to_climb": {
            "setup": "40 m/s without friction",
            "as_shipped": shipped[1],
            "with_cos_theta_1": plain[1],
        },
        "jet_with_just_enough_speed_for_a_cliff": jets,
        "flight_of_flats_on_other_beds_error_in_arrival": {
            "reference": "the same solver at 7.5 m cells; negative is early",
            "cases": flats,
        },
        "delay_by_a_side_branch_of_a_filled_diagonal_valley": {
            f"{length} cells long": round(side_branch(length), 3) for length in (3, 6, 10, 14)
        },
    }


def foot_of_a_slope() -> dict[str, object]:
    """Cells over 0.5 m deep that still move an hour after a flow stopped where a 20% slope ends."""
    out: dict[str, object] = {}
    for dx in (90.0, 60.0, 30.0):
        x, _, final, u = run_onto_a_gentler_slope(dx)
        speed = np.abs(u[1])
        moving = (x < 3000.0) & (final > 0.5) & (speed > 0.0)
        out[f"{dx:g} m"] = {
            "cells": int(moving.sum()),
            "fastest_mm_s": round(1000.0 * float(speed[moving].max(initial=0.0)), 2),
            "fastest_below_the_break_mm_s": round(1000.0 * float(speed[x > 3000.0].max()), 2),
        }
    return out


def holds(angle: float, share: float, level: float, dx: float) -> bool:
    return dam_leak(angle, share * dx, float(level), dx) < 0.005


def main() -> None:
    errors = {f"{c:g}": round(_terminal_velocity_error(c), 5) for c in CFL_GRID}
    payload = {
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_verification_report.py",
        "provenance": "simulated",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": (
            "Every case here is also asserted in tests/unit/models/test_runout_solver*.py; this "
            "file records the numbers, the tests gate them."
        ),
        "mass_conservation_closed_domain": mass_conservation(),
        "lake_at_rest": lake_at_rest(),
        "ritter_dam_break": [ritter(n) for n in (100, 200, 400)],
        "confined_channels": confined_channels(),
        "mass_transport": mass_transport(),
        "thin_flow_speed_over_terminal_speed": thin_flow(),
        "energy_and_run_up": energy_and_run_up(),
        "channels_that_turn_corners": corners(),
        "raised_ground_and_drops": raised_ground(),
        "corners_and_edges": corners_and_edges(),
        "still_moving_at_the_foot_of_a_slope": foot_of_a_slope(),
        "dam_break_over_a_sill": sill(),
        "unmet_acceptance_cases": UNMET,
        "production_cfl": PRODUCTION_CFL,
        "voellmy_terminal_velocity_relative_error_by_cfl": errors,
        "voellmy_terminal_velocity_at_production_cfl": errors[f"{PRODUCTION_CFL:g}"],
        "voellmy_terminal_velocity_note": (
            "The turbulent resistance is implicit, so the analytic terminal speed is a fixed "
            "point of the step at any dt. Solver v0.2.0 applied it explicitly and sat 8.7% low "
            "on this sheet at the production CFL, and far lower on thinner flow."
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
