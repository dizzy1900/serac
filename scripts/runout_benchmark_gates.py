"""Measure the solver conditions G1 to G14 of the hindcast benchmark for the solver in this tree.

    uv run python scripts/runout_benchmark_gates.py            # repeat until it says "complete"
    uv run python scripts/runout_benchmark_gates.py --part 1/2 # half of G13 only; run 2/2 beside it

Section 12 of `reports/runout_benchmark/PREREGISTRATION.md` lists conditions that must hold before
any benchmark event is run. This script writes two files:

* `reports/runout_benchmark/solver_gates.json`, in the form `serac.benchmark.protocol` reads;
* `reports/runout_benchmark/evidence/solver_gates_v<version>.json`, with every measured value, its
  bound, the registered words, the solver's source hash and commit.

**No benchmark event is run here, and no observation is read.** Every flow is on made-up ground:
the set-ups of the solver's own verification tests, one cliff in more shapes, and for G13 a
synthetic valley. For G12 the release of an event is put on its own grid and its volume summed;
nothing moves. For G8 the terrain of each event is searched for the shape the solver gets wrong.

A bound is never changed here. A condition holds only if its number keeps the bound **and** no test
behind it is an expected failure (G14, and C5 of `AMENDMENTS.md`). `BELONGS` says which test is
behind which condition. A missed case that is not listed there stops the script.

Work is kept in `build/solver_gates/<key>/`, where the key covers the solver's source, the set-ups,
the harness, and the packs with every file they name, or its absence. So a changed solver or a new
source outline never meets old results. An interrupted run goes on where it stopped.
G13 takes about an hour of processor time; `--minutes` limits one call. Until it is finished G13 is
written as `not_measured`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parents[1]
SETUPS = HERE / "tests" / "unit" / "models"
for folder in (HERE, SETUPS):  # one of the two files imports the other as `tests.unit.models`
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import test_runout_solver_acceptance as acceptance  # noqa: E402
import test_runout_solver_channels as channels  # noqa: E402
from tests.unit.models import test_runout_solver_pools as pools  # noqa: E402

from serac.adapters.eo.cog_window import GridWindow, read_grid  # noqa: E402
from serac.benchmark import twin as twin_module  # noqa: E402
from serac.benchmark.emplace import (  # noqa: E402
    MAX_VOLUME_ERROR,
    scale_to_volume,
    uniform_release,
    vertical_depth,
)
from serac.benchmark.inference import Members  # noqa: E402
from serac.benchmark.packs import (  # noqa: E402
    PACKS_DIR,
    Basis,
    EventInputs,
    Interval,
    PackError,
    Quantity,
    load_inputs,
)
from serac.benchmark.protocol import (  # noqa: E402
    GATE_IDS,
    GATES_PATH,
    PROTOCOL_SHA256,
    GateReport,
    load_protocol,
)
from serac.benchmark.runner import HARNESS_CODE, PACKAGE, SOLVER_CODE, code_changes  # noqa: E402
from serac.benchmark.scoring import skill  # noqa: E402
from serac.benchmark.simulate import (  # noqa: E402
    Site,
    along_path,
    build_site,
    load_path,
    predict,
    simulate,
)
from serac.models.runout.launch import SOLVER_TESTS  # noqa: E402
from serac.models.runout.params import GRAVITY, SOLVER_VERSION  # noqa: E402
from serac.models.runout.solver import draining_corners  # noqa: E402

PREREGISTRATION = Path("reports/runout_benchmark/PREREGISTRATION.md")
EVIDENCE = Path("reports/runout_benchmark/evidence")
DCLAW = Path("reports/runout_range/dclaw.json")
SYNTHETIC_PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
HARNESS_OF_THE_TWIN = (
    "benchmark/simulate.py",
    "benchmark/emplace.py",
    "benchmark/inference.py",
    "benchmark/scoring.py",
    "benchmark/twin.py",
)

BOUNDS: dict[str, dict[str, float]] = {
    "G1": {"relative mass error": 1e-10, "movement of a lake, m and m/s": 1e-10},
    "G2": {"distance from the terminal speed": 0.02},
    "G3": {"travel in 30 minutes, cells": 1.0},
    "G4": {"distance from the analytic speed": 0.05},
    "G5": {"least share of the analytic speed": 0.90},
    "G6": {"distance from the analytic speed": 0.05},
    "G7": {"drift": 0.05},
    "G8": {"rise over what is available": 0.02},
    "G9": {"distance from the value at half the cell size": 0.10},
    "G10": {"distance from the critical-flow value at 10 m": 0.15},
    "G11": {"distance from D-Claw": 0.10},
    "G12": {"relative volume error": MAX_VOLUME_ERROR},
    "G13": {"least coverage": 0.85, "greatest coverage": 0.95, "benchmarks": 200},
}
"""Section 12's limits. The first of G1's two is registered; "at rest" is read as in the tests."""

REGISTERED_CELLS_M = (90.0, 60.0, 30.0)
CLIFF_M = 150.0
FILMS_M = (0.03, 0.3, 1.0, 3.0, 20.0)
POOLS_M = (0.0, 1.0, 8.0, 40.0)
DROPS_M = (5.0, 10.0, 20.0, 40.0, 80.0, 150.0)
DEEP_M = 1.0
"""Films from here on are also reported alone: a thinner one is no rock-ice avalanche."""
NEAR_PATH_M = 1000.0

NOT_BEHIND_ANY = "no condition of section 12 names this"
BELONGS: dict[str, str] = {
    "test_v18_a_slab_below_yield_stays_put_on_a_slope": "G3",
    "test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid": "G3",
    "test_an_oblique_channel_converges_at_fixed_width": "G5",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid": "G5",
    "test_a_front_follows_a_wider_staircase": "G5",
    "test_the_error_does_not_grow_under_refinement": "G5",
    # G5 is about channels like this one. Its number is a least speed, and here the water is too
    # early. It counts all the same: where the reading is in doubt, it goes against the solver
    "test_water_crosses_pools_in_a_diagonal_channel_on_time": "G5",
    "test_v16_in_subcritical_flow_down_a_stepped_bed": "G7",
    "test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed": "G7",
    "test_total_energy_never_rises_at_a_cliff_in_a_diagonal_channel": "G8",
    "test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy": "G8",
    "test_run_up_does_not_depend_on_the_cell_size": "G9",
    "test_v13_discharge_over_a_sill": "G10",
    "test_v13_discharge_over_a_sill_does_not_fall_under_refinement": "G10",
    # behind none of them, and why
    "test_a_flow_that_stops_stays_where_it_stopped": "G3 is about a slab below its yield slope; "
    "here a film drains off a slope above it",
    "test_noise_on_a_uniform_flow_decays": NOT_BEHIND_ANY,
    "test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water": NOT_BEHIND_ANY,
    "test_a_slow_slug_going_up_a_plane_is_ballistic": "G9 compares run-up at two cell sizes; this "
    "compares a position with theory",
    "test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane": "G9 compares "
    "run-up at two cell sizes; this compares it with a plane",
    "test_a_front_follows_a_channel_carved_through_faces": "G5 asks for two or more cells; this "
    "channel is one cell wide",
    "test_flow_down_a_flight_of_flats_arrives_on_time": NOT_BEHIND_ANY
    + ", although the flow arrives early: G7 is about subcritical drift",
    "test_flow_down_higher_drops_arrives_on_time": NOT_BEHIND_ANY
    + ", although the flow arrives early: G7 is about subcritical drift",
    "test_a_dam_holds_a_pond_at_four_fifths_of_its_height": NOT_BEHIND_ANY,
    "test_a_diagonal_wall_one_cell_thick_holds_water": NOT_BEHIND_ANY,
    "test_climbing_an_even_slope_never_adds_energy": "G8 is about a cliff; this is a ramp",
    "test_climbing_a_long_steep_ramp_never_adds_energy": "G8 is about a cliff; this is a ramp",
    "test_a_side_branch_does_not_hold_up_the_valley": NOT_BEHIND_ANY,
    "test_flow_on_a_step_has_paid_for_the_climb": NOT_BEHIND_ANY,
}
"""Which condition each test that may be an expected failure is behind, or why it is behind none.
A reading of C5, made by an AI agent on 26 December 2026; the pools were added on 31 December."""

Numbers = dict[str, Any]


class GateError(RuntimeError):
    """The conditions cannot be written down as they are."""


def digest(paths: Sequence[Path], *more: str) -> str:
    out = hashlib.sha256()
    for path in paths:
        out.update(f"{path.name}\0".encode())
        out.update(path.read_bytes())
    for text in more:
        out.update(f"\0{text}".encode())
    return out.hexdigest()


def solver_source_sha256() -> str:
    """One hash over the files that decide what the solver computes."""
    return digest([PACKAGE / name for name in SOLVER_CODE])


def solver_files() -> dict[str, str]:
    """The hash of each file of the solver, which any two records can compare."""
    return {
        f"models/runout/{path.name}": hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (PACKAGE / name for name in SOLVER_CODE)
    }


SOURCE_HASH_IS = (
    "one hash over the names and bytes of the files below. arrival_effects_v*.json has a hash over "
    "more files by the recipe of library.py, so the two differ for the same solver: compare the "
    "files"
)


def named_files(value: Any) -> set[str]:
    """Every file that a pack names, by the keys `path` and `*_path`."""
    if isinstance(value, list):
        return set().union(*map(named_files, value))
    if not isinstance(value, dict):
        return set()
    here = {v for k, v in value.items() if k.endswith("path") and isinstance(v, str)}
    return here.union(*map(named_files, value.values()))


def inputs_sha256(root: Path, folder: Path) -> str:
    """One hash over the packs in `folder` and the files they name. An absent file counts as such,
    so that a condition is measured again once it is there. No observation file is opened."""
    out = hashlib.sha256()
    names = {file.relative_to(root).as_posix() for file in (root / folder).glob("*/inputs.json")}
    for name in sorted(names):
        names |= named_files(json.loads((root / name).read_text(encoding="utf-8")))
    names |= {(PACKS_DIR / BLATTEN / name).as_posix() for name in BLATTEN_GRIDS}
    for name in sorted(names):
        file = root / name
        found = hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "not here"
        out.update(f"{name}\n{found}\n".encode())
    return out.hexdigest()


BLATTEN = "blatten-2025"
BLATTEN_GRIDS = ("failure_surface.tif", "release_normal.tif", "release.tif")
"""What G12 turns upright. The pack itself names only the last."""


# -- what is registered, and what the test suite owns up to --------------------------------------


def registered_conditions(root: Path) -> dict[str, str]:
    """The words of section 12's table."""
    text = (root / PREREGISTRATION).read_text(encoding="utf-8")
    rows = re.findall(r"^\| (G\d+) \| (.+?) \|", text, flags=re.MULTILINE)
    if [name for name, _ in rows] != list(GATE_IDS):
        raise GateError(f"section 12 of {PREREGISTRATION} does not list {GATE_IDS[0]} to G14")
    return dict(rows)


TEST_MODULES = {Path(m.__file__ or "").name: m for m in (acceptance, channels, pools)}


def missed_cases() -> dict[str, str]:
    """Every strict expected failure of the solver's tests, with the number it gives instead. The
    files are those that launch condition L2 reads. One that is not imported here is a KeyError."""
    modules = [TEST_MODULES[Path(name).name] for name in SOLVER_TESTS]
    return {case: value for module in modules for case, value in module.UNMET.items()}


def sort_missed(missed: Mapping[str, str]) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """`(by condition, behind none with the reason)`. An unlisted test is an error, not a pass."""
    behind: dict[str, dict[str, str]] = {}
    apart: dict[str, str] = {}
    for case, value in missed.items():
        where = BELONGS.get(case.partition("[")[0])
        if where is None:
            raise GateError(f"{case} is an expected failure; add it to BELONGS and say where")
        if where in GATE_IDS:
            behind.setdefault(where, {})[case] = value
        else:
            apart[case] = f"{value}; {where}"
    return behind, apart


# -- the events, as far as they decide what to measure ---------------------------------------------


def registered_events(root: Path) -> list[EventInputs]:
    """The inputs of every event that is scored. Observation files are never opened."""
    sites = load_protocol(root)["sites"].values()
    return [load_inputs(root / PACKS_DIR, event) for site in sites for event in site["events"]]


def cells_used(root: Path) -> list[float]:
    """The cell size of every event and half of it, which is what its fine pairs run at."""
    coarse = {event.terrain.cell_m for event in registered_events(root)}
    return sorted(coarse | {0.5 * cell for cell in coarse}, reverse=True)


def spread(values: Mapping[str, float]) -> tuple[float, float]:
    return min(values.values()), max(values.values())


def off_one(values: Mapping[str, float]) -> float:
    """How far the worst of these ratios is from one. NaN counts as infinitely far."""
    return max(abs(v - 1.0) if math.isfinite(v) else math.inf for v in values.values())


# -- G1 to G7, G9 to G11: runs on made-up beds -----------------------------------------------------


def g1(root: Path) -> Numbers:
    mass, lake = {}, {}
    for slope in (0.0, 0.03):
        mass[f"open outlet, slope {slope:g}"] = channels.outflow_rate(slope)[1]
    for seed in range(3):
        bed, h0 = acceptance.rough_box(seed, 100.0)
        result, _, _, _ = channels.march(bed, h0, t_end=120.0, mu=0.05, xi=800.0)
        mass[f"closed rough box {seed}"] = abs(result.mass_balance["relative_error"])
    for seed in range(6):
        bed, h0 = acceptance.random_lake(seed)
        result, _, _, _ = channels.march(bed, h0, t_end=200.0, **channels.FRICTIONLESS)
        wet = h0 > 0.0
        level = float((bed + h0)[wet].max())
        off = np.abs((result.final_depth + bed)[wet] - level).max()
        lake[f"lake {seed}"] = float(
            max(off, result.max_speed.max(), result.final_depth[~wet].max())
        )
    worst_mass, worst_lake = max(mass.values()), max(lake.values())
    limits = list(BOUNDS["G1"].values())
    return {
        "kept": worst_mass <= limits[0] and worst_lake <= limits[1],
        "says": f"mass closes to {worst_mass:.1e} (1e-10 allowed); six lakes on rough ground move "
        f"by {worst_lake:.1e} m or m/s",
        "relative_mass_error": mass,
        "greatest_change_of_a_lake_m_or_m_s": lake,
    }


def g2(root: Path) -> Numbers:
    sheets = {
        f"slope {slope:g}, {depth:g} m deep, {dx:g} m cells": channels.sheet_speed(
            slope, depth, mu, xi, dx
        )
        for slope, depth, mu, xi in channels.THIN_FLOWS
        for dx in REGISTERED_CELLS_M
    }
    fronts = {
        f"slope {slope:g}, {dx:g} m cells": channels.front_speed(slope, dx)
        for slope in (0.03, 0.1, 0.2)
        for dx in REGISTERED_CELLS_M
    }
    low, high = spread(fronts)
    return {
        "kept": max(off_one(sheets), off_one(fronts)) <= 0.02,
        "says": f"thin flow within {off_one(sheets):.2%} of the terminal speed at 30, 60 and 90 m; "
        f"fronts {low:.3f} to {high:.3f} (2% allowed)",
        "thin_flow_over_terminal_speed": sheets,
        "front_over_terminal_speed": fronts,
    }


def g3(root: Path) -> Numbers:
    """The registration's own figures (0, 0, 1.4 m) are the travel of the centre of mass."""
    cells = sorted({*REGISTERED_CELLS_M, *cells_used(root)}, reverse=True)
    travel = {f"{dx:g} m": channels.slab_creep(dx) for dx in cells}
    centre = {name: abs(t[0]) / float(name.split()[0]) for name, t in travel.items()}
    front = {name: t[1] / float(name.split()[0]) for name, t in travel.items()}
    return {
        "kept": max(centre.values()) < 1.0,
        "says": f"the centre of a slab below yield moves by {max(centre.values()):.2f} cells at "
        f"most at {', '.join(centre)} (under one allowed); its steep front edge spreads by up to "
        f"{max(front.values()):.0f} cells",
        "setup": "5 m slab at rest on a 20% slope, mu 0.3, 30 minutes",
        "centre_travel_m": {name: t[0] for name, t in travel.items()},
        "front_travel_m": {name: t[1] for name, t in travel.items()},
        "centre_travel_cells": centre,
        "front_travel_cells": front,
    }


def g4(root: Path) -> Numbers:
    speeds = {
        f"{cells} cells of {dx:g} m, {kind}": channels.channel_speed(cells, kind, dx=dx)
        for dx in (60.0, *event_cells(root))
        for cells in channels.WIDTHS
        for kind in ("wall", "open")
    }
    low, high = spread(speeds)
    return {
        "kept": off_one(speeds) <= 0.05,
        "says": f"straight channels one to ten cells wide run at {low:.3f} to {high:.3f} of the "
        "analytic speed (5% allowed)",
        "speed_over_analytic": speeds,
    }


def event_cells(root: Path) -> list[float]:
    return sorted({event.terrain.cell_m for event in registered_events(root)}, reverse=True)


def g5(root: Path) -> Numbers:
    speeds = {
        f"{angle:g} deg, {cells} cells of {dx:g} m, {kind}": channels.oblique_channel(
            angle, cells * dx, kind, dx=dx
        )[0]
        for dx, kinds in ((60.0, ("open", "wall")), (30.0, ("open",)))
        for angle in acceptance.ANGLES
        for cells in (2, 4)
        for kind in kinds
    }
    fronts = {
        f"{cells} cells wide, one up in {over}": acceptance.staircase_front_speed(
            *acceptance.staircase(over, cells)
        )
        for cells in (2, 4)
        for over in (1, 2, 3)
    }
    both = {**speeds, **fronts}
    worst = min(both, key=lambda name: both[name])
    slow = sum(value < 0.90 for value in both.values())
    return {
        "kept": all(value >= 0.90 for value in both.values()),
        "says": f"oblique channels two or more cells wide run at {both[worst]:.2f} to "
        f"{max(both.values()):.2f} of the analytic speed; {slow} of {len(both)} are under 0.90, "
        f"the slowest at {worst}",
        "speed_over_analytic": speeds,
        "front_over_analytic": fronts,
    }


def g6(root: Path) -> Numbers:
    speeds = {
        f"{cells} cells of {dx:g} m": channels.channel_speed(cells, "open", dx=dx, bank=150.0)
        for dx in (60.0, *event_cells(root))
        for cells in (1, 2, 5)
    }
    low, high = spread(speeds)
    return {
        "kept": off_one(speeds) <= 0.05,
        "says": f"a straight channel between dry 150 m banks runs at {low:.3f} to {high:.3f} of "
        "the analytic speed (5% allowed; 0.77 in the range study)",
        "speed_over_analytic": speeds,
    }


def g7(root: Path) -> Numbers:
    drift = {}
    for dx in (90.0, 60.0, 30.0, 15.0):
        drift[f"{dx:g} m, launched at the terminal speed"] = channels.centroid_drift(
            dx=dx, **channels.SUBCRITICAL
        )
        drift[f"{dx:g} m, against its own mean speed"] = acceptance.mass_drift(
            *acceptance.STEPPED, dx, 60.0
        )
    worst = max(abs(value) for value in drift.values())
    return {
        "kept": worst < 0.05,
        "says": f"subcritical flow on a stepped bed drifts by {worst:.2%} at most (5% allowed)",
        "drift": drift,
    }


def g9(root: Path) -> Numbers:
    pairs = sorted({60.0, *event_cells(root)}, reverse=True)
    slopes = (0.05, 0.1, 0.3)
    sizes = sorted({size for dx in pairs for size in (dx, 0.5 * dx)}, reverse=True)
    height = {s: {dx: channels.adverse_run_up(s, dx) for dx in sizes} for s in slopes}
    ratio = {
        f"{dx:g} m over {0.5 * dx:g} m, slope {s:g}": height[s][dx] / height[s][0.5 * dx]
        for dx in pairs
        for s in slopes
    }
    six = {name: value for name, value in ratio.items() if not name.startswith("60 m")}
    low, high = spread(six)
    return {
        # 60 m counts: it is Langtang's design cell in section 13, and G9's own row is about it
        "kept": off_one(ratio) <= 0.10,
        "says": f"at the cell sizes of the six sites run-up is {low:.2f} to {high:.2f} of its "
        f"value at half the size (10% allowed); at 60 m, which only Langtang uses, down to "
        f"{spread(ratio)[0]:.2f}",
        "setup": "5 m of frictionless flow at 30 m/s climbing a plane",
        "run_up_m": {
            f"slope {s:g}": {f"{dx:g} m": value for dx, value in height[s].items()} for s in slopes
        },
        "ratio": ratio,
    }


def g10(root: Path) -> Numbers:
    ratio = {f"{dx:g} m": acceptance.sill_discharge(dx) for dx in (20.0, 10.0, 5.0, 2.5)}
    error = [abs(ratio[name] - 1.0) for name in ("10 m", "5 m", "2.5 m")]
    return {
        "kept": error[0] <= 0.15 and error[1] <= error[0] and error[2] <= error[0],
        "says": f"discharge over a sill is {ratio['10 m']:.3f} of the critical-flow value at 10 m "
        f"(15% allowed), {ratio['5 m']:.3f} at 5 m and {ratio['2.5 m']:.3f} at 2.5 m",
        "discharge_over_critical_flow": ratio,
    }


def g11(root: Path) -> Numbers:
    """D-Claw's own numbers are read back; it is not run again.

    The channel is the range study's: 10 m of water, Manning n 0.03, on a slope of 1%, which is the
    slope its analytic 15.47 m/s belongs to. Manning's law at that depth is Voellmy's with
    `xi = h^(1/3) / n^2` and no Coulomb friction.
    """
    depth, slope, dx, seconds = 10.0, 0.01, 60.0, 600.0
    xi = depth ** (1.0 / 3.0) / 0.03**2
    recorded = json.loads((root / DCLAW).read_text(encoding="utf-8"))
    rows = {}
    for row in recorded["channels"]:
        if row["channel"] != "straight":
            continue
        cells, there = row["cells_wide"], row["speed_m_s"]
        channel = np.zeros((cells + 4, 600), dtype=bool)
        channel[2 : 2 + cells] = True
        x = np.arange(600) * dx
        outflow = np.zeros_like(channel)
        outflow[:, -1] = True
        h0 = np.where(channel, depth, 0.0)
        bed = np.where(channel, 0.0, 200.0) + (x[-1] - x) * slope
        result, u, _, _ = channels.march(
            bed, h0, t_end=seconds, dx=dx, outflow=outflow, mu=1e-9, xi=xi
        )
        at = (slice(2, 2 + cells), 300)
        speed = float((result.final_depth[at] * u[at]).sum() / result.final_depth[at].sum())
        rows[f"{cells} cells"] = {
            "serac_m_s": speed,
            "dclaw_m_s": there["dclaw"],
            "analytic_m_s": there["analytic"],
            "serac_over_dclaw": speed / there["dclaw"],
            "serac_over_analytic": speed / there["analytic"],
        }
    ratio = {name: row["serac_over_dclaw"] for name, row in rows.items()}
    return {
        "kept": off_one(ratio) <= 0.10,
        "says": "; ".join(
            f"{name}: {row['serac_m_s']:.1f} m/s against D-Claw's {row['dclaw_m_s']:.1f} and an "
            f"analytic {row['analytic_m_s']:.1f}"
            for name, row in rows.items()
        )
        + " (10% allowed)",
        "speeds": rows,
    }


# -- G8: a cliff in every shape --------------------------------------------------------------------

SHAPES = (
    "straight",
    "oblique 20",
    "oblique 45",
    "corners",
    "corners ED",
    "2 cells wide",
    "3 cells wide",
    "one up in 6",
)
"""An edge along the grid or across it on open ground; channels that run diagonally: one cell wide
and joined only at corners, the same with every other step through a face, two and three wide.
The last, a one-cell channel that steps up a row every six columns, was added with solver v0.7.0,
because it is where a search over staircases found energy to rise most. Its cliff is where the
search found it."""


def cliff_ground(shape: str) -> tuple[Any, Any, Any, tuple[float, float]]:
    """`(channel, upper part, cells at its edge, unit vector of flow over it)`."""
    if shape == "straight":
        channel = np.ones((3, 20), dtype=bool)
        top = np.zeros_like(channel)
        top[:, :6] = True
        along = (1.0, 0.0)
    elif shape.startswith("oblique"):
        angle = math.radians(float(shape.split()[1]))
        along = (math.cos(angle), math.sin(angle))
        y, x = np.mgrid[:20, :20] - 9.7
        channel = np.ones((20, 20), dtype=bool)
        top = x * along[0] + y * along[1] < 0.0
    elif shape == "one up in 6":
        channel, angle = acceptance.staircase(6, 1, columns=30)
        along = (math.cos(angle), math.sin(angle))
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        distance = x * along[0] + y * along[1]
        top = channel & (distance < np.median(distance[channel]) + 2.1)
    else:
        if shape == "corners ED":
            channel, angle = acceptance.chain("ED", carved=False, length=16)
        else:
            y, x = np.mgrid[:16, :16]
            width = 1 if shape == "corners" else int(shape.split()[0])
            channel, angle = np.abs(x - y) < width, math.pi / 4.0
        along = (math.cos(angle), math.sin(angle))
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        distance = x * along[0] + y * along[1]
        top = channel & (distance < np.median(distance[channel]))
    beside = np.zeros_like(top)
    low = np.pad(channel & ~top, 1)
    for row in (-1, 0, 1):
        for col in (-1, 0, 1):
            beside |= np.roll(low, (row, col), axis=(0, 1))[1:-1, 1:-1]
    return channel, top, top & beside, along


def cliff_energy(
    shape: str, dx: float, film: float, pool: float, *, drop: float = CLIFF_M, speed: float = 0.0
) -> tuple[float, int]:
    """`(greatest rise of total energy over what the water can release, steps at the speed limit)`.

    A closed box without friction. `film` metres lie at the edge of a cliff above a still pool, or
    run at it with `speed`. What is available is the energy at the start less that of the same water
    level at the foot, as in the test this condition was registered from.
    """
    channel, top, edge, along = cliff_ground(shape)
    foot = channel & ~top
    bed = np.where(channel, np.where(top, drop, 0.0), drop + 300.0)
    h0 = np.where(foot, pool, 0.0)
    h0[top if speed else edge] = film
    u0 = np.where(top, speed, 0.0)

    def energy(h: Any, squared: Any) -> float:
        return float((h * (0.5 * squared + GRAVITY * (bed + 0.5 * h))).sum())

    start = energy(h0, u0 * u0)
    available = start - energy(np.where(foot, h0.sum() / foot.sum(), 0.0), 0.0)
    result, _, _, trace = channels.march(
        bed,
        h0,
        t_end=max(10.0, dx),
        dx=dx,
        hu=h0 * u0 * along[0],
        hv=h0 * u0 * along[1],
        probe=lambda t, dt, h, u, v: energy(h, u * u + v * v),
        **channels.FRICTIONLESS,
    )
    return (max(trace) - start) / available, result.flags.velocity_clipped_steps


def notches(root: Path, event: EventInputs, refinement: int) -> Numbers:
    """The drops of the terrain at corners the solver takes for a valley one cell wide.

    That is the shape in which energy rises. Terrain and path are inputs; no flow is run.
    """
    from serac.benchmark.simulate import _next_to, _path_window, _refine_surface

    surface, window = read_grid(root / event.terrain.path)
    if refinement > 1:
        surface = _refine_surface(surface, refinement)
    dx = window.cell / refinement
    inside = np.isfinite(surface)
    rim = _next_to(~np.pad(inside, 1))[1:-1, 1:-1] & inside
    bed = np.where(inside, surface, np.nanmax(surface) + 1000.0)
    may_open, _ = draining_corners(bed, inside, rim)
    first, second = slice(None, -1), slice(1, None)
    drops, places = [], []
    for side, open_here in may_open.items():
        near, far = (first, second) if side > 0.0 else (second, first)
        ends = np.maximum(bed[first, near], bed[second, far])
        notch = np.minimum(bed[first, far], bed[second, near]) > ends
        notch &= open_here & inside[first, near] & inside[second, far]
        rows, cols = np.nonzero(notch)
        drops.append(np.abs(bed[first, near] - bed[second, far])[rows, cols])
        places.append(
            np.stack([window.west + (cols + 1.0) * dx, window.north - (rows + 1.0) * dx], axis=1)
        )
    drop, place = np.concatenate(drops), np.concatenate(places)
    traced, frame = load_path(root, event), _path_window(event)
    line = np.stack(
        [
            frame.west + (traced.x_cells + 0.5) * frame.cell,
            frame.north - (traced.y_cells + 0.5) * frame.cell,
        ],
        axis=1,
    )

    def near(points: Any) -> Any:
        if not len(points):
            return np.zeros(0, dtype=bool)
        return along_path(line, traced.profile.chainage_m, points)[0] <= NEAR_PATH_M

    greatest, cliffs, cliffs_near = 0.0, 0, 0
    for axis in (0, 1):
        face = np.abs(np.diff(bed, axis=axis))
        face[~(np.delete(inside, 0, axis=axis) & np.delete(inside, -1, axis=axis))] = 0.0
        rows, cols = np.nonzero(face >= CLIFF_M)
        at = np.stack([window.west + (cols + 0.5) * dx, window.north - (rows + 0.5) * dx], axis=1)
        greatest = max(greatest, float(face.max()))
        cliffs += int(rows.size)
        cliffs_near += int(near(at).sum())
    beside_path = drop[near(place)]
    return {
        "cell_m": dx,
        "corners_joined_like_a_channel": int(drop.size),
        "their_greatest_drop_m": float(drop.max(initial=0.0)),
        "their_greatest_drop_near_the_path_m": float(beside_path.max(initial=0.0)),
        "of_them_near_the_path_dropping_at_least": {
            f"{least:g} m": int((beside_path >= least).sum()) for least in DROPS_M
        },
        "greatest_fall_between_two_cells_m": greatest,
        "falls_of_150_m_between_two_cells": cliffs,
        "of_those_near_the_path": cliffs_near,
    }


def g8(root: Path) -> Numbers:
    """Every shape at every cell size a benchmark run would use, and at the 60 m of the tests."""
    cells = sorted({60.0, *cells_used(root)}, reverse=True)
    limit = BOUNDS["G8"]["rise over what is available"]
    still: dict[str, dict[str, float]] = {}
    deep: dict[str, dict[str, float]] = {}
    moving: dict[str, dict[str, float]] = {}
    worst_case: dict[str, str] = {}
    clipped = 0
    for shape in SHAPES:
        still[shape], deep[shape], moving[shape] = {}, {}, {}
        for dx in cells:
            name = f"{dx:g} m"
            found = {
                (film, pool): cliff_energy(shape, dx, film, pool)
                for film in FILMS_M
                for pool in POOLS_M
            }
            fast = [cliff_energy(shape, dx, 5.0, pool, speed=30.0) for pool in POOLS_M]
            worst = max(found, key=lambda case: found[case][0])
            still[shape][name] = found[worst][0]
            worst_case[f"{shape}, {name}"] = "film {:g} m, pool {:g} m".format(*worst)
            thick = [rise for (film, _), (rise, _) in found.items() if film >= DEEP_M]
            deep[shape][name] = max(thick)
            moving[shape][name] = max(rise for rise, _ in fast)
            clipped += sum(steps > 0 for _, steps in (*found.values(), *fast))
    by_shape = {s: max(*still[s].values(), *moving[s].values()) for s in SHAPES}
    by_drop = {
        shape: {
            f"{dx:g} m": {
                f"{drop:g} m": max(
                    cliff_energy(shape, dx, film, 0.0, drop=drop)[0]
                    for film in FILMS_M
                    if DEEP_M <= film < drop
                )
                for drop in DROPS_M
            }
            for dx in cells
        }
        for shape in ("corners", "corners ED")
    }
    events: dict[str, Any] = {}
    for event in registered_events(root):
        if not (root / event.terrain.path).is_file() or not (root / event.flow_path.path).is_file():
            events[event.event_id] = f"not looked at: {event.terrain.path} is not here"
            continue
        rows = [notches(root, event, refinement) for refinement in (1, 2)]
        events[event.event_id] = {f"{row['cell_m']:g} m": row for row in rows}
    bad = [shape for shape in SHAPES if by_shape[shape] > limit]
    good = [shape for shape in SHAPES if shape not in bad]
    says = "over a 150 m cliff total energy never rises by more than the 2% allowed"
    if bad:
        rises = ", ".join(
            f"{max(0.0, *(deep[s][name] for s in bad), *(moving[s][name] for s in bad)):.1%} at "
            f"{name} cells"
            for name in ("60 m", "30 m", "15 m")
        )
        rest = max(0.0, *(by_shape[s] for s in good))
        says = (
            "over a 150 m cliff energy rises by more than the 2% allowed of what is available in "
            f"channels oblique to the grid ({', '.join(bad)}): up to {rises} where the water is "
            f"1 m deep or more, and up to {max(by_shape.values()):.1%} with thinner films and "
            f"smaller cells; elsewhere ({', '.join(good)}) by {rest:.1%} at most"
        )
    return {
        "kept": not bad,
        "says": says,
        "worst_by_shape": by_shape,
        "water_at_rest_at_the_edge": still,
        "worst_water_at_rest": worst_case,
        "water_at_rest_1_m_deep_or_more": deep,
        "flow_5_m_deep_at_30_m_s": moving,
        "runs_that_met_the_120_m_s_limit": clipped,
        "by_drop_1_m_deep_or_more_no_pool": by_drop,
        "terrain_of_the_events": events,
    }


# -- G12: the release on the grid ------------------------------------------------------------------


def flat_members(factor: float, *, mu: float = 0.15, xi: float = 1000.0) -> Members:
    """One member without entrainment, with a volume `factor` times the published middle."""
    one = np.zeros(1)
    return Members(one + math.log(mu), one + math.log(xi), one, one + math.log(factor), one)


def g12(root: Path) -> Numbers:
    factors = (0.25, 1.0, 4.0)
    placed: dict[str, dict[str, float]] = {}
    waiting: dict[str, str] = {}
    for event in registered_events(root):
        try:
            sites = [build_site(root, event, refinement=refinement) for refinement in (1, 2)]
        except PackError as exc:
            waiting[event.event_id] = str(exc)
            continue
        errors = {}
        for site in sites:
            for factor in factors:
                volume = event.release.volume_m3.middle * factor
                depth = scale_to_volume(
                    site.release_shape, volume, site.cell_m, site.domain & ~site.edge
                )
                name = f"{site.cell_m:g} m cells, {factor:g} times the published volume"
                errors[name] = float(depth.sum()) * site.cell_m**2 / volume - 1.0
        assert event.release.grid is not None
        raw = float(sites[0].release_shape.sum()) * sites[0].cell_m ** 2
        errors["the grid as published, before scaling"] = (
            raw / event.release.grid.integrated_volume_m3 - 1.0
        )
        placed[event.event_id] = errors
    grids = [read_grid(root / PACKS_DIR / BLATTEN / name) for name in BLATTEN_GRIDS]
    (failure, window), (normal, _), (upright, _) = grids
    turned = vertical_depth(np.nan_to_num(normal), failure, window.cell)
    slope_normal = float(turned.sum() / np.nan_to_num(upright).sum()) - 1.0
    pack = load_inputs(root / SYNTHETIC_PACKS, "plane")
    solver = {}
    for refinement in (1, 2):
        site = build_site(root, pack, refinement=refinement)
        for factor in factors:
            volume = pack.release.volume_m3.middle * factor
            result = simulate(site, flat_members(factor), 0)
            held = float(result.final_depth.astype(np.float64).sum()) * site.cell_m**2
            solver[f"{site.cell_m:g} m cells, {factor:g} times the volume"] = held / volume - 1.0
        outline = site.release_shape > 0.0
        depth = uniform_release(outline, 1.0e6, site.cell_m, site.domain & ~site.edge)
        solver[f"an outline at one thickness, {site.cell_m:g} m cells"] = (
            float(depth.sum()) * site.cell_m**2 / 1.0e6 - 1.0
        )
    every = [slope_normal, *solver.values(), *(e for row in placed.values() for e in row.values())]
    worst = max(abs(error) for error in every)
    return {
        "kept": None if waiting and worst <= MAX_VOLUME_ERROR else worst <= MAX_VOLUME_ERROR,
        "says": f"volumes are within {worst:.3%} (0.5% allowed) for "
        f"{' and '.join(placed) or 'no event'}, for a slope-normal grid turned upright, "
        "and in runs of this solver on synthetic ground; "
        f"{len(waiting)} of {len(placed) + len(waiting)} events have no release that can be put on "
        "the grid yet",
        "emplaced_release_of_real_events_nothing_run": placed,
        "events_that_cannot_be_measured": waiting,
        "slope_normal_grid_turned_upright": slope_normal,
        "left_on_the_grid_after_a_run_on_synthetic_ground": solver,
    }


# -- G13: the twin test, with the solver as the forward model --------------------------------------

VALLEY = {
    "cell_m": 250.0,
    "columns": 400,
    "rows": 4,
    "head_m": 1000.0,
    "e_folding_m": 700.0,
    "release_cells": 4,
    "level_until_m": 60_000.0,
    "adverse_slope_after": 0.05,
    "time_limit_s": 14_400.0,
}
"""Synthetic: a straight valley 1 km wide whose floor falls as an exponential, from 50 degrees to
level, and rises again after 60 km. Steep enough at the top for every friction of the design, long
enough for no flow to leave. The cells are coarse so that some 250,000 runs are affordable; the
test asks whether the harness recovers what this solver was given, not whether the flow is right."""


def valley_site(root: Path) -> Site:
    v = VALLEY
    dx, shape = v["cell_m"], (int(v["rows"]), int(v["columns"]))
    x = (np.arange(shape[1]) + 0.5) * dx
    floor = v["head_m"] * np.exp(-x / v["e_folding_m"])
    floor += np.maximum(x - v["level_until_m"], 0.0) * v["adverse_slope_after"]
    domain = np.ones(shape, dtype=bool)
    edge = np.zeros_like(domain)
    edge[:, -1] = True
    release = np.zeros(shape)
    release[:, : int(v["release_cells"])] = 1.0
    pack = load_inputs(root / SYNTHETIC_PACKS, "plane")
    middle = Interval(low=1e7, high=1e7, unit="m3", basis=Basis.design)
    pack = pack.model_copy(
        update={
            "time_limit_s": v["time_limit_s"],
            "release": pack.release.model_copy(update={"volume_m3": middle}),
        }
    )
    nothing = np.zeros(shape)
    return Site(
        inputs=pack,
        window=GridWindow(pack.terrain.epsg, 0.0, shape[0] * dx, dx, shape[1], shape[0]),
        bed=np.repeat(floor[None, :], shape[0], axis=0),
        domain=domain,
        edge=edge,
        lake=np.zeros_like(domain),
        erodible=nothing,
        release_shape=release,
        chainage_m=np.repeat(x[None, :], shape[0], axis=0),
        offset_m=nothing,
    )


class SolverForward:
    """The solver on the synthetic valley, run and read by the benchmark's own code."""

    def __init__(self, root: Path) -> None:
        self.site = valley_site(root)
        self.known: dict[tuple[float, float, float], tuple[float, float]] = {}
        self.runs = 0

    def one(self, ln_mu: float, ln_xi: float, volume: float) -> tuple[float, float]:
        key = (ln_mu, ln_xi, volume)
        if key not in self.known:
            factor = volume / self.site.inputs.release.volume_m3.middle
            members = flat_members(factor, mu=math.exp(ln_mu), xi=math.exp(ln_xi))
            result = simulate(self.site, members, 0)
            reach = predict(self.site, result, Quantity.reach_km)[0]
            duration = predict(self.site, result, Quantity.duration_s)[0]
            self.known[key] = float(reach), float(duration)
            self.runs += 1
        return self.known[key]

    def __call__(self, ln_mu: Any, ln_xi: Any, volume: Any) -> tuple[Any, Any]:
        rows = [self.one(*map(float, row)) for row in zip(ln_mu, ln_xi, volume, strict=True)]
        reach, duration = np.array(rows, dtype=np.float64).T
        if len(rows) == 1 and not (np.isfinite(reach).all() and np.isfinite(duration).all()):
            # this one is an observation to be, and an observation is a number
            raise GateError(f"a flow never moved, never stopped or left the valley: {rows[0]}")
        return reach, duration


def twin_benchmark(protocol: Mapping[str, Any], index: int, forward: Any) -> Numbers:
    """One synthetic benchmark of six sites, by the harness's own `twin_test`.

    One at a time, so that an interrupted run loses little. The score totals are kept because a mean
    skill is a ratio of totals, which cannot be put together from the ratios of the parts.
    """
    scores: list[float] = []
    own = twin_module.windowed_crps

    def noted(*args: Any, **kwargs: Any) -> float:
        value = own(*args, **kwargs)
        scores.append(float(value))
        return value

    twin_module.windowed_crps = noted
    try:
        seed = int(protocol["design"]["seed"]) * 1000 + index
        result = twin_module.twin_test(protocol, benchmarks=1, seed=seed, forward=forward)
    finally:
        twin_module.windowed_crps = own
    sites = len(twin_module.SITE_VOLUMES_M3)
    if len(scores) != 2 * sites:
        raise GateError("the twin test no longer scores the model and then B6 at each site")
    return {
        "seed": seed,
        "sites": sites,
        "inside": round(result.coverage * sites),
        "score": sum(scores[0::2]),
        "score_of_b6": sum(scores[1::2]),
        "wins": round(result.wins_over_flat * sites),
        "least_effective_sample_size": result.min_final_ess,
    }


def twin_summary(done: Sequence[Mapping[str, Any]]) -> Numbers:
    limits = BOUNDS["G13"]
    wanted = int(limits["benchmarks"])
    if not done:
        return {"kept": None, "says": f"0 of {wanted} synthetic benchmarks run", "benchmarks": 0}
    sites = sum(row["sites"] for row in done)
    coverage = sum(row["inside"] for row in done) / sites
    gain = skill(sum(row["score"] for row in done), sum(row["score_of_b6"] for row in done))
    passes = limits["least coverage"] <= coverage <= limits["greatest coverage"] and gain > 0.0
    enough = len(done) >= wanted
    return {
        "kept": passes if enough else None,
        "says": f"twin test with this solver as the forward model, on a synthetic valley: "
        f"{len(done)} of {wanted} benchmarks, 90% intervals cover {coverage:.1%} (85 to 95% "
        f"allowed), skill over B6 {gain:.2f} (above 0 needed)",
        "provenance": "synthetic",
        "benchmarks": len(done),
        "forecasts": sites,
        "coverage": coverage,
        "mean_skill_over_b6": gain,
        "wins_over_b6": sum(row["wins"] for row in done) / sites,
        "least_effective_sample_size": min(row["least_effective_sample_size"] for row in done),
        "valley": VALLEY,
    }


def g13(root: Path, folder: Path, part: tuple[int, int], deadline: float) -> Numbers:
    folder.mkdir(parents=True, exist_ok=True)
    protocol = load_protocol(root)
    forward = None
    which, parts = part
    for index in range(int(BOUNDS["G13"]["benchmarks"])):
        file = folder / f"{index:04d}.json"
        if index % parts != which - 1 or file.is_file():
            continue
        if time.monotonic() >= deadline:
            break
        forward = forward or SolverForward(root)
        _write(file, twin_benchmark(protocol, index, forward))
    done = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]
    return twin_summary(done)


# -- putting it together ---------------------------------------------------------------------------

MEASURES: dict[str, Callable[[Path], Numbers]] = {
    "G1": g1,
    "G2": g2,
    "G3": g3,
    "G4": g4,
    "G5": g5,
    "G6": g6,
    "G7": g7,
    "G8": g8,
    "G9": g9,
    "G10": g10,
    "G11": g11,
    "G12": g12,
}


def _write(path: Path, content: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(_rounded(content), indent=2) + "\n", encoding="utf-8")
    partial.replace(path)


def _rounded(value: Any) -> Any:
    """Plain JSON with six significant digits, enough to check a bound by hand."""
    if isinstance(value, Mapping):
        return {str(key): _rounded(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_rounded(item) for item in value]
    if isinstance(value, bool | np.bool_):
        return bool(value)
    if isinstance(value, float | np.floating):
        return float(f"{float(value):.6g}")
    return value


def solver_commit(root: Path) -> str:
    """The last commit that changed the solver, which has to be the solver that ran."""
    paths = [f"src/serac/{name}" for name in SOLVER_CODE]
    done = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%H", "--", *paths],
        capture_output=True,
        text=True,
        check=True,
    )
    commit = done.stdout.strip()
    problems = code_changes(root, commit, SOLVER_CODE, "the last solver commit")
    if problems:
        raise GateError("; ".join(problems) + ". Commit the solver before measuring it")
    return commit


def assemble(
    measured: Mapping[str, Numbers],
    missed: Mapping[str, str],
    conditions: Mapping[str, str],
    *,
    commit: str,
    source_sha256: str,
    version: str = SOLVER_VERSION,
) -> tuple[Numbers, Numbers]:
    """`(the report for the reader, the evidence behind it)`.

    A condition with an expected failure behind it is `not_met` even where its own number keeps the
    bound (C5). One that could not be decided is `not_measured`.
    """
    behind, apart = sort_missed(missed)
    evidence_path = EVIDENCE / f"solver_gates_v{version}.json"
    gates: dict[str, Numbers] = {}
    for gate in GATE_IDS[:-1]:
        numbers = dict(measured[gate])
        kept, says = numbers.pop("kept"), numbers.pop("says")
        cases = behind.get(gate, {})
        status = "met" if kept and not cases else "not_met"
        if kept is None:
            status = "not_measured"
        if cases:
            says += (
                f"; {'the number keeps the bound, but ' if kept else ''}{len(cases)} "
                f"test{'s' if len(cases) > 1 else ''} behind it "
                f"{'are expected failures' if len(cases) > 1 else 'is an expected failure'}"
            )
        gates[gate] = {
            "condition": conditions[gate],
            "bound": BOUNDS[gate],
            "status": status,
            "number_keeps_the_bound": kept,
            "expected_failures_behind_it": cases,
            "says": says,
            "numbers": numbers,
        }
    failing = [gate for gate in GATE_IDS[:10] if gate in behind]
    count = sum(len(cases) for cases in behind.values())
    gates["G14"] = {
        "condition": conditions["G14"],
        "bound": {"expected failures behind G1 to G10": 0},
        "status": "not_met" if failing else "met",
        "number_keeps_the_bound": not failing,
        "expected_failures_behind_it": {},
        "says": f"{count} of {len(missed)} expected failures are behind {', '.join(failing)}"
        if failing
        else f"none of {len(missed)} expected failures is behind G1 to G10",
        "numbers": {},
    }
    report = {
        "solver_version": version,
        "solver_commit": commit,
        "expected_failures": failing,
        "gates": [
            {
                "id": gate,
                "status": row["status"],
                "measured": row["says"],
                "evidence": f"{evidence_path}, gates.{gate}; solver source {source_sha256[:16]}",
            }
            for gate, row in gates.items()
        ],
    }
    GateReport.model_validate(report)
    evidence = {
        "generator": "scripts/runout_benchmark_gates.py",
        "generated_utc": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "provenance": "simulated on made-up ground; no benchmark event was run",
        "solver_version": version,
        "solver_commit": commit,
        "solver_source_sha256": source_sha256,
        "solver_source_sha256_is": SOURCE_HASH_IS,
        "solver_files_sha256": solver_files(),
        "protocol_sha256": PROTOCOL_SHA256,
        "gates": gates,
        "expected_failures_behind_no_condition": apart,
    }
    return report, evidence


def measure(root: Path, work: Path, names: Sequence[str]) -> dict[str, Numbers]:
    """Each condition once. One already measured with all of this the same is read back."""
    setups = [HERE / name for name in SOLVER_TESTS]
    code = [PACKAGE / part for part in HARNESS_CODE]
    harness = sorted(f for part in code for f in (part.rglob("*.py") if part.is_dir() else [part]))
    key = digest(
        [Path(__file__), *setups, *harness],
        solver_source_sha256(),
        PROTOCOL_SHA256,
        inputs_sha256(root, PACKS_DIR),
        inputs_sha256(root, SYNTHETIC_PACKS),
        digest([root / DCLAW]) if (root / DCLAW).is_file() else "not here",
    )
    out = {}
    for name in names:
        file = work / key[:16] / f"{name}.json"
        if not file.is_file():
            began = time.monotonic()
            _write(file, MEASURES[name](root))
            print(f"{name}: {time.monotonic() - began:.0f} s", flush=True)  # noqa: T201
        out[name] = json.loads(file.read_text(encoding="utf-8"))
    return out


def twin_folder(work: Path, root: Path = HERE) -> Path:
    """Where the twin's benchmarks are kept. This script's own text does not enter the key, so a
    change here must not touch what a synthetic benchmark is without changing `VALLEY` as well."""
    harness = digest([PACKAGE / name for name in HARNESS_OF_THE_TWIN], PROTOCOL_SHA256)
    packs = inputs_sha256(root, SYNTHETIC_PACKS)
    key = digest([], solver_source_sha256(), harness, packs, json.dumps(VALLEY, sort_keys=True))
    return work / f"twin-{key[:16]}"


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--root", type=Path, default=HERE)
    parser.add_argument("--work", type=Path, help="default: build/solver_gates")
    parser.add_argument("--minutes", type=float, default=15.0, help="when to stop starting twins")
    parser.add_argument("--part", default="", help="k/n: only these twins, and write no report")
    options = parser.parse_args()
    root: Path = options.root.resolve()
    work: Path = options.work or root / "build" / "solver_gates"
    deadline = time.monotonic() + 60.0 * options.minutes
    if options.part:
        which, parts = (int(number) for number in options.part.split("/"))
        if not 1 <= which <= parts:
            raise SystemExit("--part is k/n with k from 1 to n")
        print(g13(root, twin_folder(work, root), (which, parts), deadline)["says"])  # noqa: T201
        return
    commit = solver_commit(root)
    measured = measure(root, work, list(MEASURES))
    measured["G13"] = g13(root, twin_folder(work, root), (1, 1), deadline)
    report, evidence = assemble(
        measured,
        missed_cases(),
        registered_conditions(root),
        commit=commit,
        source_sha256=solver_source_sha256(),
    )
    _write(root / EVIDENCE / f"solver_gates_v{SOLVER_VERSION}.json", evidence)
    _write(root / GATES_PATH, report)
    for gate in report["gates"]:
        print(f"{gate['id']:>3} {gate['status']:<12} {gate['measured']}")  # noqa: T201
    finished = measured["G13"]["kept"] is not None
    print("complete" if finished else "G13 is not finished: run this again")  # noqa: T201


if __name__ == "__main__":
    main()
