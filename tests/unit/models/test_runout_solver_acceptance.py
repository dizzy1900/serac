"""Acceptance cases for solver v0.4: slopes, run-up, oblique channels, corners, sills.

Written, with their tolerances, before the v0.4 scheme was in the tree; each case that v0.3.0
missed was first committed as a strict xfail with the number v0.3.0 gave. The expected values come
from the governing equations. The tolerances were set by a design study that had already run a
prototype, so they are not blind: a reader should treat a case met by a wide margin as evidence and
one met narrowly as a regression guard. The cases under "raised ground, drops and barriers" came
later, from two independent reviews of the first v0.4.0, and state what that gave.

Every run here also has to be clean (`run`): mass closed to 1e-12, no negative depth repaired, no
velocity clipped, no step at the `dt` floor.

A case the scheme misses is listed in `UNMET` with what it measures, in the units of its assertion,
and `conftest.py` turns each entry into a **strict** xfail: it fails the suite if the case starts
passing. None of these cases uses Langtang terrain or arrivals.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_solver_channels import (
    DEPTH,
    FRICTIONLESS,
    SLOPE,
    U_T,
    adverse_run_up,
    channel_speed,
    front_speed,
    march,
    oblique_channel,
    ritter_in_a_channel,
    slab_creep,
)

from serac.models.runout.connectivity import flood
from serac.models.runout.params import GRAVITY
from serac.models.runout.solver import (
    RunResult,
    VoellmySolver,
    _bank_widths,
    _bare_share,
    _depths_at_face,
    _hll_flux,
    _pressure_left_out,
    _sides,
    terminal_velocity,
)

# fmt: off
UNMET: dict[str, str] = {
    "test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid": "front 90 m, bound 30 m",
    "test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water": "4.49 m",
    "test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]": "0.823",
    "test_a_front_follows_a_channel_carved_through_faces[EED]": "0.900",
    "test_a_front_follows_a_channel_carved_through_faces[EEEED]": "0.890",
    "test_v13_discharge_over_a_sill[20.0]": "0.829",
    "test_v13_discharge_over_a_sill[10.0]": "0.826",
    "test_v13_discharge_over_a_sill[5.0]": "0.824",
    "test_v13_discharge_over_a_sill[2.5]": "0.824",
    "test_v13_discharge_over_a_sill_does_not_fall_under_refinement": "0.829, 0.826, 0.824, 0.824",
    "test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-60.0]": "970 s for 1080 s",
    "test_flow_down_a_flight_of_flats_arrives_on_time[4 m every 240 m-60.0]": "555 s for 665 s",
    "test_a_dam_holds_a_pond_at_four_fifths_of_its_height[0.0-60.0]": "leaks up to 0.112",
    "test_a_dam_holds_a_pond_at_four_fifths_of_its_height[20.0-60.0]": "leaks up to 0.043",
    "test_a_dam_holds_a_pond_at_four_fifths_of_its_height[45.0-60.0]": "leaks up to 0.026",
    "test_a_diagonal_wall_one_cell_thick_holds_water": "leaks 0.233",
    "test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]": "+2.7% of what falls",
    "test_the_error_does_not_grow_under_refinement[front at 45 degrees]": "0.2, 1.6, 1.1%",
    "test_climbing_an_even_slope_never_adds_energy[0.1]": "+0.5%",
    "test_climbing_an_even_slope_never_adds_energy[0.2]": "+2.6%",
    "test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]": "+4.2%",
    "test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]": "+11.8%",
    "test_flow_down_higher_drops_arrives_on_time[30 m every 600 m-467.0]": "387 s for 467 s",
    "test_flow_down_higher_drops_arrives_on_time[60 m every 600 m-526.0]": "322 s for 526 s",
    "test_flow_down_higher_drops_arrives_on_time[100 m every 900 m-866.0]": "518 s for 866 s",
    "test_a_side_branch_does_not_hold_up_the_valley[3]": "7% later",
    "test_a_side_branch_does_not_hold_up_the_valley[14]": "39% later",
    "test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed": "0.2, 0.07, 0.15, 0.13%",
    "test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]": "1.0513",
    "test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]": "0.861",
}
# fmt: on
"""Cases the solver in this tree misses, by test name, with the number it gives instead."""


def clean(result: RunResult) -> None:
    flags = result.flags
    assert abs(flags.mass_error_relative) < 1e-12
    assert flags.negative_depth_repairs == 0
    assert flags.velocity_clipped_steps == 0
    assert flags.dt_floor_steps == 0


def run(*args: Any, **options: Any) -> tuple[RunResult, np.ndarray, np.ndarray, list[Any]]:
    """`march`, and the run has to be clean."""
    out = march(*args, **options)
    clean(out[0])
    return out


def peak_speed(t: float, dt: float, h: np.ndarray, u: np.ndarray, v: np.ndarray) -> float:
    return float(np.hypot(u, v).max())


# -- rest ------------------------------------------------------------------------------------------


def random_lake(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """`(bed, depth)`: a lake at 60% of the relief of random ground with islands and dry banks."""
    rng = np.random.default_rng(100 + seed)
    relief = (5.0, 100.0, 300.0)[seed % 3]
    bed = relief * rng.random((30, 30))
    bed[rng.random((30, 30)) < 0.1] += relief
    return bed, np.maximum(0.6 * relief - bed, 0.0)


def chessboard(n: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """`(bed, pit)`: 50 m blocks and pits in a chessboard. Two pits touch only at a corner."""
    y, x = np.mgrid[:n, :n]
    pit = (x + y) % 2 == 0
    return np.where(pit, 0.0, 50.0), pit


@pytest.mark.parametrize("friction", [FRICTIONLESS, {"mu": 0.3, "xi": 1000.0}])
@pytest.mark.parametrize("seed", range(6))
def test_a_lake_between_dry_banks_does_not_change_at_all(
    seed: int, friction: dict[str, float]
) -> None:
    bed, h0 = random_lake(seed)
    result, _, _, speeds = run(bed, h0, t_end=200.0, probe=peak_speed, **friction)
    assert np.array_equal(result.final_depth, h0)
    assert max(speeds) == 0.0


def test_a_lake_whose_cells_touch_only_at_corners_does_not_change_at_all() -> None:
    bed, pit = chessboard()
    h0 = np.where(pit, 5.0, 0.0)
    result, _, _, speeds = run(bed, h0, t_end=200.0, probe=peak_speed, **FRICTIONLESS)
    assert np.array_equal(result.final_depth, h0)
    assert max(speeds) == 0.0


@pytest.mark.parametrize("dx", [90.0, 60.0])
def test_a_slab_below_yield_does_not_move_at_all(dx: float) -> None:
    """At 30 m its own front face is steeper than mu; `test_v18_...` bounds that slump."""
    centroid, front = slab_creep(dx)
    assert centroid == 0.0
    assert front == 0.0


def test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid() -> None:
    centroid, front = slab_creep(30.0)
    assert abs(centroid) <= 1.5
    assert front <= 30.0


# -- uniform flow on a slope -----------------------------------------------------------------------

SHEETS = [
    # slope, depth, mu, xi
    (0.005, 8.0, 0.001, 1000.0),
    (0.005, 2.0, 0.002, 300.0),
    (0.02, 4.0, 0.01, 300.0),
    (0.05, 2.0, 0.04, 300.0),
    (0.1, 3.0, 0.05, 1000.0),
    (0.3, 3.0, 0.1, 300.0),
    (0.5, 3.0, 0.1, 300.0),
    (0.5, 10.0, 0.3, 2000.0),
]


def uniform_sheet(
    slope: float, depth: float, mu: float, xi: float, dx: float, *, from_rest: bool
) -> float:
    """Speed half way down a long sheet over the analytic speed at that time."""
    n = 240
    x = (np.arange(n) + 0.5) * dx
    bed = np.repeat(((n * dx - x) * slope)[None, :], 3, axis=0)
    theta = math.atan(slope)
    speed = terminal_velocity(depth, theta, mu, xi)
    tau = speed / (GRAVITY * (math.sin(theta) - mu * math.cos(theta)))
    celerity = math.sqrt(GRAVITY * math.cos(theta) * depth)
    t_end = 0.3 * n * dx / (speed + celerity)
    if from_rest:
        t_end = min(t_end, 3.0 * tau)
    h0 = np.full(bed.shape, depth)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = True
    launch = 0.0 if from_rest else speed
    result, u, _, _ = run(
        bed, h0, t_end=t_end, dx=dx, hu=h0 * launch, mu=mu, xi=xi, outflow=outflow
    )
    expected = speed * math.tanh(result.time_s / tau) if from_rest else speed
    return float(u[1, n // 2] / expected)


@pytest.mark.parametrize("dx", [60.0, 30.0])
@pytest.mark.parametrize(("slope", "depth", "mu", "xi"), SHEETS)
def test_uniform_flow_holds_the_terminal_speed(
    slope: float, depth: float, mu: float, xi: float, dx: float
) -> None:
    ratio = uniform_sheet(slope, depth, mu, xi, dx, from_rest=False)
    assert ratio == pytest.approx(1.0, abs=1e-3)


@pytest.mark.parametrize(("dx", "tolerance"), [(60.0, 0.015), (30.0, 0.005)])
@pytest.mark.parametrize(("slope", "depth", "mu", "xi"), SHEETS)
def test_flow_from_rest_follows_the_analytic_tanh(
    slope: float, depth: float, mu: float, xi: float, dx: float, tolerance: float
) -> None:
    ratio = uniform_sheet(slope, depth, mu, xi, dx, from_rest=True)
    assert ratio == pytest.approx(1.0, abs=tolerance)


# -- does the mass move with the flow? -------------------------------------------------------------


def mass_drift(slope: float, depth: float, mu: float, xi: float, dx: float, t_end: float) -> float:
    """How much further a slug's centroid travels than its own mean velocity takes it."""
    n = int(6000 / dx)
    x = (np.arange(n) + 0.5) * dx
    bed = np.repeat(((6000.0 - x) * slope)[None, :], 3, axis=0)
    h0 = np.where((x > 1200.0) & (x < 2700.0), depth, 0.0) * np.ones((3, 1))
    launch = terminal_velocity(depth, math.atan(slope), mu, xi)
    _, _, _, trace = run(
        bed,
        h0,
        t_end=t_end,
        dx=dx,
        hu=h0 * launch,
        mu=mu,
        xi=xi,
        probe=lambda t, dt, h, u, v: (
            dt,
            float((h * x).sum() / h.sum()),
            float((h * u).sum() / h.sum()),
        ),
    )
    dt, centroid, speed = (np.array(column) for column in zip(*trace, strict=True))
    travelled = (0.5 * (np.r_[launch, speed[:-1]] + speed) * dt).sum()
    return float((centroid[-1] - (h0 * x).sum() / h0.sum()) / travelled - 1.0)


STEPPED = (0.05, 2.0, 0.04, 300.0)
"""Froude number 0.55; the bed drops 3 m per 60 m cell under 2 m of flow."""

GENTLE = [(0.01, 3.0, 0.005, 300.0), (0.01, 6.0, 0.005, 300.0)]
GENTLE += [(0.02, 4.0, 0.01, 300.0), (0.005, 6.0, 0.002, 500.0)]
"""Subcritical flow where the drop per cell is *below* the depth."""


def test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed() -> None:
    drifts = [abs(mass_drift(*STEPPED, dx, 60.0)) for dx in (90.0, 60.0, 30.0, 15.0)]
    assert max(drifts) < 0.05, drifts
    assert all(fine <= coarse for coarse, fine in itertools.pairwise(drifts)), drifts


@pytest.mark.parametrize(("dx", "tolerance"), [(60.0, 0.05), (30.0, 0.03)])
@pytest.mark.parametrize(("slope", "depth", "mu", "xi"), GENTLE)
def test_subcritical_flow_on_a_gentle_slope(
    slope: float, depth: float, mu: float, xi: float, dx: float, tolerance: float
) -> None:
    assert abs(mass_drift(slope, depth, mu, xi, dx, 120.0)) < tolerance


# -- adverse slopes --------------------------------------------------------------------------------


def uphill_travel(
    slope: float, depth: float, speed: float, dx: float, t_end: float
) -> tuple[float, float]:
    """`(centroid travel, ballistic travel)` in metres of a frictionless slug going up a plane."""
    n = int(6000 / dx)
    x = (np.arange(n) + 0.5) * dx
    h0 = np.where((x > 1200.0) & (x < 2700.0), depth, 0.0) * np.ones((3, 1))
    result, _, _, _ = run(
        np.repeat((x * slope)[None, :], 3, axis=0),
        h0,
        t_end=t_end,
        dx=dx,
        hu=h0 * speed,
        **FRICTIONLESS,
    )
    h, t = result.final_depth, result.time_s
    travel = float((h * x).sum() / h.sum() - (h0 * x).sum() / h0.sum())
    return travel, speed * t - 0.5 * GRAVITY * math.sin(math.atan(slope)) * t * t


@pytest.mark.parametrize(("dx", "tolerance"), [(60.0, 0.1), (15.0, 0.05)])
@pytest.mark.parametrize(("slope", "depth", "speed"), [(0.05, 2.0, 10.0), (0.1, 5.0, 20.0)])
def test_a_slug_going_up_a_plane_is_ballistic(
    slope: float, depth: float, speed: float, dx: float, tolerance: float
) -> None:
    """Internal pressure cannot move a free slug's centre of mass."""
    travel, ballistic = uphill_travel(slope, depth, speed, dx, 10.0)
    assert travel == pytest.approx(ballistic, rel=tolerance)


@pytest.mark.parametrize("dx", [60.0, 15.0])
def test_a_slow_slug_going_up_a_plane_is_ballistic(dx: float) -> None:
    """It travels 8 m, a fraction of a cell, so the error is judged against the cell."""
    travel, ballistic = uphill_travel(0.05, 2.0, 3.0, dx, 4.0)
    assert abs(travel - ballistic) < 0.05 * dx


def run_up_centroid(slope: float, dx: float) -> float:
    """Greatest height of the centre of mass over `u0^2 / 2g`: 5 m at 30 m/s, from a flat."""
    speed = 30.0
    n = int(6000 / dx)
    x = (np.arange(n) + 0.5) * dx
    bed = np.maximum((x - 2000.0) * slope, 0.0)
    h0 = np.where((x > 500.0) & (x < 1500.0), 5.0, 0.0) * np.ones((3, 1))
    _, _, _, heights = run(
        np.repeat(bed[None, :], 3, axis=0),
        h0,
        t_end=100.0,
        dx=dx,
        hu=h0 * speed,
        probe=lambda t, dt, h, u, v: float((h[1] * bed).sum() / h[1].sum()),
        **FRICTIONLESS,
    )
    return max(heights) / (speed**2 / (2.0 * GRAVITY))


@pytest.mark.parametrize(
    ("dx", "tolerance"), [(90.0, 0.15), (60.0, 0.10), (30.0, 0.10), (15.0, 0.10)]
)
@pytest.mark.parametrize("slope", [0.05, 0.1])
def test_run_up_lifts_the_centre_of_mass_by_its_velocity_head(
    slope: float, dx: float, tolerance: float
) -> None:
    assert run_up_centroid(slope, dx) == pytest.approx(1.0, abs=tolerance)


@pytest.mark.parametrize("dx", [60.0, 15.0])
def test_the_run_up_tip_stays_below_the_ballistic_shoreline(dx: float) -> None:
    """`(u0 + 2 c0)^2 / 2g = 98.7 m`, the highest a shoreline fed by this flow can go (Shen &
    Meyer 1963, doi:10.1017/S0022112063000628)."""
    bound = (30.0 + 2.0 * math.sqrt(GRAVITY * 5.0)) ** 2 / (2.0 * GRAVITY)
    assert adverse_run_up(0.1, dx) <= bound


# -- channels oblique to the grid ------------------------------------------------------------------

ANGLES = (45.0, 36.870, 26.565, 14.036, 5.711)


@pytest.mark.parametrize("width", [240.0, 120.0])
@pytest.mark.parametrize("angle", ANGLES)
def test_a_channel_has_the_same_speed_at_any_angle_to_the_grid(angle: float, width: float) -> None:
    speed, on_bank = oblique_channel(angle, width, "open")
    assert speed == pytest.approx(1.0, abs=0.05)
    assert on_bank < 1e-6


Cells = list[tuple[int, int]]


def chain(pattern: str, *, carved: bool, length: int = 80) -> tuple[np.ndarray, float]:
    """`(channel, angle)`: one cell wide, following `pattern` of E (east) and D (diagonal) steps.

    Diagonal steps join cells that share only a corner. `carved` adds one of the two cells beside
    each such corner, which makes the channel continuous through faces.
    """
    cells: Cells = [(2, 2)]
    for move in itertools.islice(itertools.cycle(pattern), length - 1):
        row, col = cells[-1]
        cells.append((row + (move == "D"), col + 1))
    channel = np.zeros((cells[-1][0] + 3, cells[-1][1] + 3), dtype=bool)
    for row, col in cells:
        channel[row, col] = True
    if carved:
        for (row, _), (next_row, next_col) in itertools.pairwise(cells):
            channel[row, next_col] |= next_row != row
    return channel, math.atan2(pattern.count("D"), len(pattern))


def staircase(run_length: int, cells: int, columns: int = 94) -> tuple[np.ndarray, float]:
    """`(channel, angle)`: `cells` wide, one row up every `run_length` columns, joined by faces."""
    channel = np.zeros((columns // run_length + cells + 6, columns), dtype=bool)
    for col in range(columns):
        row = 2 + col // run_length
        channel[row : row + cells + (col % run_length == run_length - 1), col] = True
    return channel, math.atan2(1, run_length)


def staircase_front_speed(channel: np.ndarray, angle: float, dx: float = 60.0) -> float:
    """Speed of the front along the channel's axis over `U_T`, between 0.45 and 0.85 of its length.

    The channel starts 30% full at `U_T`. Zero if the front has not arrived in twice the time it
    should need.
    """
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    along = ((x + 0.5) * cos_a + (y + 0.5) * sin_a) * dx - 2.0 * dx * (cos_a + sin_a)
    length = float(along[channel].max())
    h0 = np.where(channel & (along < 0.3 * length), DEPTH, 0.0)
    result, _, _, _ = run(
        (length - along) * SLOPE + np.where(channel, 0.0, 150.0),
        h0,
        dx=dx,
        t_end=2.0 * 0.55 * length / U_T,
        hu=h0 * U_T * cos_a,
        hv=h0 * U_T * sin_a,
    )

    def first_arrival(share: float) -> float:
        band = channel & (np.abs(along - share * length) < 0.75 * dx)
        arrivals = result.arrival_time_s[band & np.isfinite(result.arrival_time_s)]
        return float(arrivals.min()) if arrivals.size else math.inf

    end = first_arrival(0.85)
    return 0.4 * length / (end - first_arrival(0.45)) / U_T if math.isfinite(end) else 0.0


@pytest.mark.parametrize("pattern", ["E", "D", "ED", "EED", "EEEED"])
def test_a_front_follows_a_channel_whose_cells_touch_at_corners(pattern: str) -> None:
    """What an 8-neighbour drainage fill leaves on a diagonal reach. 60 m wide, 60 m cells."""
    assert staircase_front_speed(*chain(pattern, carved=False)) == pytest.approx(1.0, abs=0.1)


@pytest.mark.parametrize("pattern", ["D", "ED", "EED", "EEEED"])
def test_a_front_follows_a_channel_carved_through_faces(pattern: str) -> None:
    assert staircase_front_speed(*chain(pattern, carved=True)) == pytest.approx(1.0, abs=0.1)


def chain_release(
    pattern: str, bank: float, film: float = 0.0, probe: Any = None
) -> tuple[RunResult, np.ndarray, np.ndarray, list[Any]]:
    """`(result, along, channel, probes)`: 8 m released at `U_T` into the upper 30% of a corner-only
    chain with `film` lying on its banks, for 1.2 times what the front needs to reach the end."""
    channel, angle = chain(pattern, carved=False)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    along = ((x - 1.5) * cos_a + (y - 1.5) * sin_a) * 60.0
    length = float(along[channel].max())
    release = np.where(channel & (along < 0.3 * length), DEPTH, 0.0)
    result, _, _, probes = run(
        (length - along) * SLOPE + np.where(channel, 0.0, bank),
        np.where(channel, release, film),
        t_end=1.2 * 0.55 * length / U_T,
        hu=release * U_T * cos_a,
        hv=release * U_T * sin_a,
        probe=None if probe is None else lambda t, dt, h, u, v: probe(h, channel),
    )
    return result, along / length, channel, probes


def passed_half_way(pattern: str, bank: float, film: float = 0.0) -> float:
    """Depth past the middle of the chain over the depth released."""
    result, along, channel, _ = chain_release(pattern, bank, film)
    released = DEPTH * (channel & (along < 0.3)).sum()
    return float(result.final_depth[along > 0.5].sum() / released)


@pytest.mark.parametrize("pattern", ["D", "EED"])
def test_a_wet_bank_takes_no_water_from_the_channel_below_it(pattern: str) -> None:
    """Added with the corner links. A 150 m bank with 3 cm on it can only lose water. A link that
    took the whole step across a corner for slope let 8 m of channel climb it."""
    _, _, _, on_bank = chain_release(
        pattern, 150.0, 0.03, probe=lambda h, channel: float(h[~channel].sum())
    )
    assert np.diff(on_bank).max() <= 1e-9 * on_bank[0]


@pytest.mark.parametrize("film", [1e-6, 0.01])
@pytest.mark.parametrize("pattern", ["D", "EED"])
def test_a_film_on_the_banks_does_not_shut_a_corner(pattern: str, film: float) -> None:
    """Added with the corner links; not in the design study, whose prototype passed 0.000 to 0.001
    here against 0.82 with dry banks. The film adds its own water, so only a loss counts."""
    assert passed_half_way(pattern, 150.0, film) > 0.95 * passed_half_way(pattern, 150.0)


@pytest.mark.parametrize("pattern", ["D", "EED"])
def test_a_higher_bank_never_lets_less_through_a_corner(pattern: str) -> None:
    """Added with the corner links. The flow is 8 m deep with 18 m of head. The study's prototype
    shut the link as soon as the head topped the bank: 0.000 at 6 to 12 m, 0.82 at 30 m."""
    shares = [passed_half_way(pattern, bank) for bank in (4.0, 7.8, 8.2, 12.0, 18.0, 30.0, 150.0)]
    assert shares[0] > 0.1, shares
    for lower, higher in itertools.pairwise(shares):
        assert higher >= lower - 1e-3, shares


@pytest.mark.parametrize("cells", [2, 4])
@pytest.mark.parametrize("run_length", [1, 2, 3])
def test_a_front_follows_a_wider_staircase(run_length: int, cells: int) -> None:
    assert staircase_front_speed(*staircase(run_length, cells)) == pytest.approx(1.0, abs=0.1)


@pytest.mark.parametrize("cells", [1, 4])
def test_a_straight_channel_keeps_the_terminal_speed(cells: int) -> None:
    """The run ends at 3.5 TAU, where the exact speed is 0.998 `U_T`."""
    assert channel_speed(cells, "open") == pytest.approx(1.0, abs=0.005)


@pytest.mark.parametrize("slope", [0.03, 0.1, 0.2])
def test_a_front_on_an_open_slope_keeps_the_terminal_speed(slope: float) -> None:
    assert front_speed(slope, 60.0) == pytest.approx(1.0, abs=0.02)


# -- sills and high ground -------------------------------------------------------------------------


def sill_discharge(dx: float) -> float:
    """Discharge of a 16 m dam break over a 12 m sill, over the energy-conserving critical-flow
    value of 9.794 m^2/s."""
    n = int(2000 / dx)
    x = (np.arange(n) + 0.5) * dx
    plateau = x > 1000.0
    _, _, _, trace = run(
        np.where(plateau, 12.0, 0.0) * np.ones((3, 1)),
        np.where(plateau, 0.0, 16.0) * np.ones((3, 1)),
        t_end=60.0,
        dx=dx,
        probe=lambda t, dt, h, u, v: (t, float(h[1, plateau].sum() * dx)),
        **FRICTIONLESS,
    )
    t, volume = np.array(trace).T
    late = t > 30.0
    return float(np.polyfit(t[late], volume[late], 1)[0] / 9.794)


@pytest.mark.parametrize("dx", [20.0, 10.0, 5.0, 2.5])
def test_v13_discharge_over_a_sill(dx: float) -> None:
    assert sill_discharge(dx) == pytest.approx(1.0, abs=0.15)


def test_v13_discharge_over_a_sill_does_not_fall_under_refinement() -> None:
    rates = [sill_discharge(dx) for dx in (20.0, 10.0, 5.0, 2.5)]
    assert all(fine >= coarse for coarse, fine in itertools.pairwise(rates)), rates


@pytest.fixture
def reference_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every solver takes the reference step. A test that replaces a function of `solver.py` needs
    this: the compiled step never calls it, and the test would pass without testing anything."""
    build = VoellmySolver.__init__

    def without_compiling(self: VoellmySolver, **given: Any) -> None:
        build(self, **{**given, "compiled": False})

    monkeypatch.setattr(VoellmySolver, "__init__", without_compiling)


@pytest.mark.usefixtures("reference_step")
def test_cos_theta_does_not_depend_on_a_film_on_the_bank(monkeypatch: pytest.MonkeyPatch) -> None:
    """8 m of water on a flat floor, a dry 150 m bank on one side, a film on the other."""
    seen: list[float] = []
    friction = VoellmySolver._friction

    def record(self: VoellmySolver, h: Any, u: Any, v: Any, dt: float, cos_theta: Any) -> Any:
        seen.append(float(cos_theta[2, 2]))
        return friction(self, h, u, v, dt, cos_theta)

    monkeypatch.setattr(VoellmySolver, "_friction", record)
    bed = np.full((5, 5), 150.0)
    bed[:, 2] = 0.0
    first = []
    for film in (0.0, 0.03, 0.3, 1.0):
        h0 = np.zeros(bed.shape)
        h0[:, 2], h0[:, 3] = DEPTH, film
        seen.clear()
        march(bed, h0, t_end=1.0)
        first.append(seen[0])
    assert first == [1.0] * 4


# -- raised ground, drops and barriers (from the reviews of the first v0.4.0) ----------------------


def climb_over(
    height: float, cells: int, dx: float, *, wall: bool = False
) -> tuple[float, float, float]:
    """5 m of frictionless flow at 30 m/s (45.9 m of head) meets ground `height` metres higher.

    The rise takes `cells` cells; a `wall` is one cell thick with the floor level again behind it.
    Returns `(greatest rise of total energy over the energy at the start, share of the water past
    the rise after 70 s, its mean speed)`.
    """
    speed, depth = 30.0, 5.0
    x = (np.arange(int(6000 / dx)) + 0.5) * dx
    rise = np.clip((np.floor((x - 3000.0) / dx) + 1.0) / cells, 0.0, 1.0)
    if wall:
        rise = np.where(x < 3000.0 + dx, rise, 0.0)
    bed = height * rise
    h0 = np.where((x > 800.0) & (x < 2600.0), depth, 0.0) * np.ones((3, 1))
    past = x > 3000.0 + dx * (1 if wall else cells - 1)

    def probe(t: float, dt: float, h: np.ndarray, u: np.ndarray, v: np.ndarray) -> Any:
        energy = (h[1] * (u[1] ** 2 / 2.0 + GRAVITY * (bed + h[1] / 2.0))).sum()
        return energy, h[1, past].sum(), (h * u)[1, past].sum()

    _, _, _, trace = run(
        bed * np.ones((3, 1)), h0, t_end=70.0, dx=dx, hu=h0 * speed, probe=probe, **FRICTIONLESS
    )
    energy, volume, momentum = np.array(trace).T
    start = h0[1].sum() * (speed**2 + GRAVITY * depth) / 2.0
    return (
        float(energy.max() / start - 1.0),
        float(volume[-1] / h0[1].sum()),
        float(momentum[-1] / volume[-1]) if volume[-1] > 0.0 else 0.0,
    )


RISES = [(height, cells) for height in (10.0, 20.0, 40.0) for cells in (1, 2, 4)]


@pytest.fixture
def plain_shallow_water(monkeypatch: pytest.MonkeyPatch) -> None:
    """`cos(theta) = 1`. With the bed's own, the governing equations lift water `u^2 / 2g cos`
    up a slope, so `g z` is not what they conserve: 2% of it on a 53 degree ramp."""
    monkeypatch.setattr(
        "serac.models.runout.solver._bed_cos_theta", lambda bed, mask, dx: np.ones_like(bed)
    )


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize("dx", [60.0, 30.0, 15.0])
@pytest.mark.parametrize(("height", "cells"), RISES)
def test_climbing_never_adds_energy(height: float, cells: int, dx: float) -> None:
    """The first v0.4.0 gained up to 47% at a 40 m step: beside water at least as deep as its own
    a cell did not feel the ground it was climbing."""
    rise, _, _ = climb_over(height, cells, dx)
    assert rise < 1e-6


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize("dx", [60.0, 30.0, 15.0])
@pytest.mark.parametrize("height", [20.0, 40.0])
def test_a_wall_one_cell_thick_never_adds_energy(height: float, dx: float) -> None:
    rise, _, _ = climb_over(height, 1, dx, wall=True)
    assert rise < 1e-6


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize("height", [10.0, 20.0, 40.0])
@pytest.mark.parametrize("angle", [0.0, 20.0, 45.0])
@pytest.mark.parametrize("up", [True, False])
def test_an_edge_oblique_to_the_grid_never_adds_energy(
    up: bool, angle: float, height: float
) -> None:
    """A block of 5 m at 30 m/s goes up, or down, a straight edge, spreading freely. Corner links
    carry part of it."""
    a, middle, dx = math.radians(angle), np.arange(60) * 60.0 - 1770.0, 60.0
    x, y = np.meshgrid(middle, middle)
    along, across = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
    bed = np.where((along > 0.0) == up, height, 0.0)
    h0 = np.where((np.abs(along + 800.0) < 500.0) & (np.abs(across) < 500.0), 5.0, 0.0)

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    _, _, _, trace = run(
        bed,
        h0,
        t_end=40.0,
        dx=dx,
        hu=h0 * 30.0 * math.cos(a),
        hv=h0 * 30.0 * math.sin(a),
        probe=lambda t, dt, h, u, v: energy(h, u * u + v * v),
        **FRICTIONLESS,
    )
    assert max(trace) <= energy(h0, 900.0)


@pytest.mark.parametrize("dx", [60.0, 30.0, 15.0])
@pytest.mark.parametrize(("height", "cells"), [(h, n) for h, n in RISES if h < 40.0])
def test_flow_on_a_step_has_paid_for_the_climb(height: float, cells: int, dx: float) -> None:
    """The bulk of the flow gets up, no faster than `sqrt(u^2 - 2 g z)`. 5% is for the front, which
    has more than its share of the energy. The first v0.4.0 ran at 28.6 and 26.6 m/s on steps of
    10 and 20 m, where these are 26.5 and 22.5."""
    _, past, speed = climb_over(height, cells, dx)
    assert past > 0.7
    assert speed < 1.05 * math.sqrt(30.0**2 - 2.0 * GRAVITY * height)


DIAGONALS: dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
    "one cell": lambda x, y: x == y,
    "staircase": lambda x, y: (x == y) | (x == y + 1),
    "three cells": lambda x, y: np.abs(x - y) <= 1,
    "five cells": lambda x, y: np.abs(x - y) <= 2,
}
"""Channels at 45 degrees. The first is joined only at corners, the others through faces too."""


def climb_along_a_diagonal(
    kind: str, height: float, *, film: float = 0.0, gap: int = 5, turned: bool = False
) -> tuple[float, float, float, float]:
    """`climb_over` in a channel at 45 degrees between banks 450 m high, 60 m cells.

    `film` is water at rest on top of the step, `gap` the cells between the block and the step.
    The block goes down the rows, or up them if `turned`. Returns `(greatest rise of total energy
    over the energy at the start, the same over the least energy so far, share of the moving water
    past the step after 70 s, mean speed there)`.
    """
    y, x = np.mgrid[:72, :72]
    channel, along = DIAGONALS[kind](x, y), (x + y) / 2.0
    top = channel & (along >= 32)
    bed = np.where(channel, np.where(top, height, 0.0), height + 450.0)
    moving = channel & (along >= 11 - gap) & (along < 32 - gap)
    h0 = np.where(moving, 5.0, np.where(top, film, 0.0))
    launch = np.where(moving, 5.0 * 30.0 * math.sqrt(0.5), 0.0)
    if turned:
        bed, h0, launch, top, moving = (
            np.ascontiguousarray(a[::-1, ::-1]) for a in (bed, h0, -launch, top, moving)
        )

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    result, u, v, trace = run(
        bed,
        h0,
        t_end=70.0,
        hu=launch,
        hv=launch,
        probe=lambda t, dt, h, u, v: energy(h, u * u + v * v),
        **FRICTIONLESS,
    )
    h = result.final_depth
    start = energy(h0, 900.0 * moving)
    energies = np.array([start, *trace])
    return (
        max(trace) / start - 1.0,
        float((energies - np.minimum.accumulate(energies)).max() / start),
        float((h[top].sum() - h0[top].sum()) / h0[moving].sum()),
        float((h * np.hypot(u, v))[top].sum() / max(h[top].sum(), 1e-9)),
    )


@pytest.mark.parametrize("turned", [False, True])
@pytest.mark.parametrize("film", [0.0, 1.0])
@pytest.mark.parametrize("height", [10.0, 20.0, 40.0])
@pytest.mark.parametrize("kind", ["one cell", "staircase", "three cells"])
def test_climbing_through_corners_never_adds_energy(
    kind: str, height: float, film: float, turned: bool
) -> None:
    """A corner link charged nothing for a step: up to 9.4% on a 40 m one in the staircase."""
    rise, _, _, _ = climb_along_a_diagonal(kind, height, film=film, turned=turned)
    assert rise < 1e-6


def test_climbing_a_corner_from_close_by_never_adds_energy() -> None:
    """The highest step in a one-cell channel, from two cells off: less energy is lost before."""
    assert climb_along_a_diagonal("one cell", 40.0, gap=2)[0] < 1e-6


@pytest.mark.parametrize(
    ("kind", "height", "film"),
    [
        *itertools.product(["staircase", "five cells"], [10.0, 20.0], [0.0, 0.1]),
        ("one cell", 40.0, 0.0),
    ],
)
def test_energy_only_falls_while_water_climbs_beside_a_bank(
    kind: str, height: float, film: float
) -> None:
    """At any time, and not only against the start. The flux through a corner charges for the
    share of a step that the water on top does not touch, the source for the rest: a cell that
    climbs has to feel the bare part of the step too, or this rises by up to 0.3%."""
    assert climb_along_a_diagonal(kind, height, film=film)[1] < 1e-6


@pytest.mark.parametrize("height", [10.0, 20.0])
@pytest.mark.parametrize("kind", ["one cell", "staircase", "three cells"])
def test_flow_on_a_step_in_a_diagonal_channel_has_paid_for_the_climb(
    kind: str, height: float
) -> None:
    """The bound of `test_flow_on_a_step_has_paid_for_the_climb`."""
    _, _, past, speed = climb_along_a_diagonal(kind, height)
    assert past > 0.7
    assert speed < 1.05 * math.sqrt(30.0**2 - 2.0 * GRAVITY * height)


@pytest.mark.parametrize("slope", [0.05, 0.1])
def test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane(
    slope: float,
) -> None:
    """`run_up_centroid` in a one-cell channel at 45 degrees. An even slope is not a step: when
    the links charged the whole fall between two cells for one, this gave 0.81 on 10%."""
    y, x = np.mgrid[:75, :75]
    along = (x + 0.5) * 60.0 * math.sqrt(2.0)
    rise = np.maximum((along - 2000.0) * slope, 0.0)
    h0 = np.where((x == y) & (along > 500.0) & (along < 1500.0), 5.0, 0.0)
    launch = h0 * 30.0 * math.sqrt(0.5)
    _, _, _, heights = run(
        np.where(x == y, rise, rise + 450.0),
        h0,
        t_end=100.0,
        hu=launch,
        hv=launch,
        probe=lambda t, dt, h, u, v: float((h * rise).sum() / h.sum()),
        **FRICTIONLESS,
    )
    assert max(heights) / (900.0 / (2.0 * GRAVITY)) == pytest.approx(1.0, abs=0.1)


def ramp_energy_rise(slope: float, depth: float, speed: float, dx: float) -> float:
    """Greatest rise of total energy, over the energy at the start, when a block of `depth` at
    `speed` runs off a flat up a plane longer than it can climb."""
    x = (np.arange(int(3900 / dx)) + 0.5) * dx
    bed = np.maximum((x - 1800.0) * slope, 0.0)
    h0 = np.where((x > 600.0) & (x < 1500.0), depth, 0.0) * np.ones((3, 1))
    _, _, _, trace = run(
        bed * np.ones((3, 1)),
        h0,
        t_end=min(60.0, 2.2 * speed / (GRAVITY * slope) + 30.0),
        dx=dx,
        hu=h0 * speed,
        probe=lambda t, dt, h, u, v: float(
            (h[1] * (u[1] ** 2 / 2.0 + GRAVITY * (bed + h[1] / 2.0))).sum()
        ),
        **FRICTIONLESS,
    )
    return max(trace) / (h0[1].sum() * (speed**2 + GRAVITY * depth) / 2.0) - 1.0


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize("slope", [0.1, 0.2, 0.3])
def test_climbing_an_even_slope_never_adds_energy(slope: float) -> None:
    """At 60 m cells, with `cos(theta) = 1`: this is the scheme's own error. It shrinks with dx."""
    assert ramp_energy_rise(slope, 5.0, 40.0, 60.0) < 1e-6


@pytest.mark.parametrize(("slope", "dx"), [(0.6, 30.0), (1.0, 15.0)])
def test_climbing_a_long_steep_ramp_never_adds_energy(slope: float, dx: float) -> None:
    """With the `cos(theta)` that ships. The equations then lift water `u^2 / (2 g cos(theta))`, so
    most of this is theirs: with `cos(theta) = 1` it is 1.2 and 0.4%."""
    assert ramp_energy_rise(slope, 10.0, 40.0, dx) < 1e-6


# -- water at an edge it is moving away from (from the third review of v0.4.0) ---------------------


@pytest.mark.parametrize("away", [1e-3, 0.5])
@pytest.mark.parametrize("dx", [60.0, 15.0])
@pytest.mark.parametrize("drop", [10.0, 50.0, 150.0])
def test_water_moving_away_from_an_edge_does_not_feel_the_drop(
    drop: float, dx: float, away: float
) -> None:
    """2 m on a plateau creeps back from a cliff. Nothing came up it, so nothing is owed for a
    climb: the edge starts to drain like a dam break, whose front is `2 sqrt(g h)` fast. The whole
    drop used to pull on it: 97.7 m/s after one step at 150 m, and energy from nothing."""
    plateau = np.arange(60) < 30
    bed = np.where(plateau, drop, 0.0) * np.ones((3, 1))
    h0 = np.where(plateau, 2.0, 0.0) * np.ones((3, 1))

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    _, _, _, trace = run(
        bed,
        h0,
        t_end=20.0,
        dx=dx,
        hu=-h0 * away,
        probe=lambda t, dt, h, u, v: (energy(h, u * u + v * v), abs(float(u[1, 29]))),
        **FRICTIONLESS,
    )
    energies, at_the_edge = np.array(trace).T
    assert np.diff(np.r_[energy(h0, away**2), energies]).max() <= 0.0
    assert at_the_edge.max() < 2.0 * math.sqrt(GRAVITY * 2.0)


def jet_onto_a_plateau(drop: float, depth: float, spare: float) -> tuple[float, float]:
    """Water 600 m long and `depth` deep runs at a cliff with `spare` m/s more, or less, than takes
    it up. 5 cm lie still on top.

    Returns `(greatest speed back over the edge, over that of a dam break of the greatest depth the
    edge has held; greatest rise of total energy over the start)`.
    """
    x = np.arange(60)
    speed = math.sqrt(2.0 * GRAVITY * drop) + spare
    bed = np.where(x >= 30, drop, 0.0) * np.ones((3, 1))
    jet = (x >= 20) & (x < 30)
    h0 = np.where(jet, depth, np.where(x >= 30, 0.05, 0.0)) * np.ones((3, 1))

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    _, _, _, trace = run(
        bed,
        h0,
        t_end=20.0,
        hu=h0 * speed * jet,
        probe=lambda t, dt, h, u, v: (u[1, 30], h[1, 30], energy(h, u * u + v * v)),
        **FRICTIONLESS,
    )
    at_edge, held, energies = np.array(trace).T
    dam_break = 2.0 * math.sqrt(GRAVITY * max(0.05, float(held.max())))
    return (
        float(-at_edge.min() / dam_break),
        float(energies.max() / energy(h0, jet * speed**2) - 1.0),
    )


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize(
    ("drop", "depth", "spare"), [(50.0, 1.0, -0.3), (50.0, 2.0, -1.0), (150.0, 1.0, -0.3)]
)
def test_a_trickle_that_tops_an_edge_is_not_dragged_back(
    drop: float, depth: float, spare: float
) -> None:
    """What comes up pays for the climb out of its motion away from the edge. Once it moves back,
    it is water at an edge like any other. If any flux from below let the whole drop pull, this was
    2.7 at 150 m; it was 3.2 when any motion away did."""
    back, _ = jet_onto_a_plateau(drop, depth, spare)
    assert back < 1.0


@pytest.mark.usefixtures("plain_shallow_water")
def test_a_jet_that_just_clears_an_edge_never_adds_energy() -> None:
    assert jet_onto_a_plateau(150.0, 1.0, 0.3)[1] < 1e-6


def flight_of_flats(
    dx: float,
    drop: float,
    spacing: float,
    ramp: float,
    station: float,
    mu: float,
    t_end: float,
    *,
    depth: float = 15.0,
    release: tuple[float, float] = (300.0, 1140.0),
    offset: float = 0.0,
) -> float:
    """When 0.3 m of flow reaches `station` down level floors joined by a ramp every `spacing`.

    What a drainage fill leaves of a valley floor. Exact cell averages of one piecewise linear bed.
    `offset` moves the grid along it.
    """
    fine = 8
    edge = (np.arange(int(9000 / dx) * fine) + 0.5) * dx / fine + offset
    phase = edge % spacing
    down = np.floor(edge / spacing) + np.maximum(phase - (spacing - ramp), 0.0) / ramp
    bed = 1000.0 - drop * down.reshape(-1, fine).mean(axis=1)
    x = (np.arange(bed.size) + 0.5) * dx
    h0 = np.where((x > release[0]) & (x < release[1]), depth, 0.0) * np.ones((3, 1))
    first = int(np.searchsorted(x, station))
    _, _, _, trace = run(
        bed * np.ones((3, 1)),
        h0,
        t_end=t_end,
        dx=dx,
        mu=mu,
        xi=500.0,
        probe=lambda t, dt, h, u, v: (t, bool((h[1, first:] > 0.3).any())),
    )
    return next((float(t) for t, there in trace if there), math.inf)


FLIGHTS = {
    # drop, spacing, ramp, station, mu; arrival (s) at 3.75 m cells
    "12 m every 600 m": ((12.0, 600.0, 60.0, 5000.0, 0.004), 1080.0),
    "4 m every 240 m": ((4.0, 240.0, 60.0, 5000.0, 0.004), 665.0),
    "6 m every 600 m": ((6.0, 600.0, 60.0, 5000.0, 0.002), 992.0),
}


@pytest.mark.parametrize("dx", [60.0, 30.0, 15.0])
@pytest.mark.parametrize("name", list(FLIGHTS))
def test_flow_down_a_flight_of_flats_arrives_on_time(name: str, dx: float) -> None:
    """Against v0.4.0's own answer at 3.75 m cells, which still moved by 2 to 3% from 7.5 m and was
    kept when v0.5.0 gave later ones: this is a test of convergence and not of truth. v0.3.0
    has the same error."""
    flight, expected = FLIGHTS[name]
    assert flight_of_flats(dx, *flight, 1.5 * expected) == pytest.approx(expected, rel=0.1)


OTHER_FLIGHTS = {
    # drop, spacing, ramp, station, mu
    "40 m every 300 m": (40.0, 300.0, 150.0, 2850.0, 0.02),
    "30 m every 600 m": (30.0, 600.0, 60.0, 2850.0, 0.004),
    "60 m every 600 m": (60.0, 600.0, 30.0, 2850.0, 0.004),
    "100 m every 900 m": (100.0, 900.0, 30.0, 2850.0, 0.004),
}
"""Beds of the third review, with 10 m of flow released over 720 m."""


def other_flight(name: str, dx: float, offset: float) -> float:
    return flight_of_flats(
        dx, *OTHER_FLIGHTS[name], 1200.0, depth=10.0, release=(240.0, 960.0), offset=offset
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("40 m every 300 m", 123.0),
        ("30 m every 600 m", 467.0),
        ("60 m every 600 m", 526.0),
        ("100 m every 900 m", 866.0),
    ],
)
def test_flow_down_higher_drops_arrives_on_time(name: str, expected: float) -> None:
    """The case above on other beds, against v0.4.0 at 7.5 m cells: how early it is grows with the
    drop, and depends on where the grid falls. Here the grid is shifted by 45 m."""
    assert other_flight(name, 60.0, 45.0) == pytest.approx(expected, rel=0.1)


@pytest.mark.parametrize("dx", [60.0, 30.0])
def test_an_even_slope_with_the_same_mean_fall_arrives_on_time(dx: float) -> None:
    """The control for the case above: 2%, no lips."""
    slope = (12.0, 600.0, 600.0, 5000.0, 0.004)
    reference = flight_of_flats(15.0, *slope, 900.0)
    assert flight_of_flats(dx, *slope, 900.0) == pytest.approx(reference, rel=0.03)


@pytest.mark.parametrize("dx", [60.0, 30.0])
def test_a_smooth_bed_steeper_than_it_is_deep_arrives_on_time(dx: float) -> None:
    """A 30% slope that waves between 6 and 54% every 300 m, 8 m of flow. At 60 m cells most faces
    stand clear of the water below, and what falls must keep its speed: with none, 40% late."""

    def arrival(dx: float) -> float:
        x = (np.arange(int(7200.0 / 3.75)) + 0.5) * 3.75
        wave = 0.8 * 300.0 / (2.0 * math.pi) * np.cos(2.0 * math.pi * x / 300.0)
        bed = (0.3 * (7200.0 - x + wave)).reshape(-1, round(dx / 3.75)).mean(axis=1)
        x = (np.arange(bed.size) + 0.5) * dx
        first = int(np.searchsorted(x, 6000.0))
        _, _, _, trace = run(
            bed * np.ones((3, 1)),
            np.where((x > 300.0) & (x < 1500.0), 8.0, 0.0) * np.ones((3, 1)),
            t_end=400.0,
            dx=dx,
            mu=0.1,
            xi=500.0,
            probe=lambda t, dt, h, u, v: (t, bool((h[1, first:] > 0.3).any())),
        )
        return next((float(t) for t, there in trace if there), math.inf)

    assert arrival(dx) == pytest.approx(arrival(15.0), rel=0.1)


def oblique_dam(angle: float, offset: float, dx: float = 60.0) -> tuple[np.ndarray, np.ndarray]:
    """`(bed, distance downstream of the crest)`: 30 m high, flanks of 1:2, cell averages."""
    fine, n = 6, int(1800 / dx)
    edge = (np.arange(n * fine) + 0.5) * dx / fine - 900.0
    x, y = np.meshgrid(edge, edge)
    a = math.radians(angle)
    beyond = x * math.cos(a) + y * math.sin(a) - offset

    def average(field: np.ndarray) -> np.ndarray:
        return np.asarray(field.reshape(n, fine, n, fine).mean(axis=(1, 3)))

    return average(np.maximum(30.0 - np.abs(beyond) / 2.0, 0.0)), average(beyond)


def dam_leak(angle: float, offset: float, level: float, dx: float = 60.0) -> float:
    """Share of a still pond, `level` metres deep against the dam, found behind it after 200 s."""
    bed, beyond = oblique_dam(angle, offset, dx)
    h0 = np.where(beyond < 0.0, np.maximum(level - bed, 0.0), 0.0)
    result, _, _, _ = run(bed, h0, t_end=200.0, dx=dx, mu=0.005, xi=500.0)
    return float(result.final_depth[beyond > 90.0].sum() / h0.sum())


@pytest.mark.usefixtures("reference_step")
@pytest.mark.parametrize("offset", [0.0, 15.0, 30.0])
@pytest.mark.parametrize("angle", [20.0, 45.0])
def test_corners_do_not_lower_a_dam(
    angle: float, offset: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The dam holds what its faces hold. The first v0.4.0 let water through at the height of the
    flank: 10 to 16 m at 45 degrees, where the faces hold 20 to 24 m."""
    levels = [float(level) for level in range(10, 28, 2)]
    held = [dam_leak(angle, offset, level) < 0.005 for level in levels]
    monkeypatch.setattr("serac.models.runout.solver._corner_links", lambda *args: [])
    by_faces = [dam_leak(angle, offset, level) < 0.005 for level in levels]
    assert held == by_faces


@pytest.mark.parametrize("dx", [60.0, 30.0])
@pytest.mark.parametrize("angle", [0.0, 20.0, 45.0])
def test_a_dam_holds_a_pond_at_four_fifths_of_its_height(angle: float, dx: float) -> None:
    """Whatever its angle and where it falls on the grid. A cell average cuts a crest 120 m wide
    at the base, so this is a limit of the resolution and not of the corner links."""
    leaks = [dam_leak(angle, share * dx, 24.0, dx) for share in (0.0, 0.25, 0.5)]
    assert max(leaks) < 0.005, leaks


def test_a_diagonal_wall_one_cell_thick_holds_water() -> None:
    """A wall of cells that touch only at corners, across a floor falling 2% along both axes, is to
    the scheme the same thing as a valley floor of such cells: the links open."""
    y, x = np.mgrid[:30, :30]
    bed = np.where(x == y, 150.0, 0.0) + 1.2 * (30 + y - x)
    behind = x < y
    level = bed[behind].min() + 8.0
    h0 = np.where(behind, np.maximum(level - bed, 0.0), 0.0)
    result, _, _, _ = run(bed, h0, t_end=600.0, mu=0.05, xi=1000.0)
    assert result.final_depth[x > y].sum() / h0.sum() < 0.005


def rough_box(seed: int, relief: float) -> tuple[np.ndarray, np.ndarray]:
    """`(bed, depth)`: smoothed random ground with 5 m of water standing on 30% of its cells."""
    rng = np.random.default_rng(seed)
    bed = rng.normal(size=(36, 36))
    for _ in range(2):
        bed = sum((np.roll(bed, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))), bed) / 5.0
    bed = (bed - bed.min()) / np.ptp(bed) * relief
    return bed, np.where(rng.random(bed.shape) < 0.3, 5.0, 0.0)


@pytest.mark.parametrize("relief", [20.0, 100.0])
@pytest.mark.parametrize("seed", range(4))
def test_a_cell_that_empties_keeps_no_more_speed_than_the_fall_gives(
    seed: int, relief: float
) -> None:
    """The first v0.4.0 drove the film left in a drained cell with the weight of the whole column,
    and reached the 120 m/s clip on the first step, on 20 m of relief."""
    bed, h0 = rough_box(seed, relief)
    result, _, _, _ = run(bed, h0, t_end=120.0, **FRICTIONLESS)
    assert result.max_speed.max() < math.sqrt(2.0 * GRAVITY * (relief + 5.0))


def energy_rise(bed: np.ndarray, h0: np.ndarray, t_end: float) -> float:
    """Greatest rise of total energy without friction, over the energy the water holds at first."""

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    _, _, _, trace = run(
        bed, h0, t_end=t_end, probe=lambda t, dt, h, u, v: energy(h, u * u + v * v), **FRICTIONLESS
    )
    return max(trace) / energy(h0, 0.0) - 1.0


@pytest.mark.parametrize("relief", [20.0, 100.0, 300.0])
@pytest.mark.parametrize("seed", range(3))
def test_total_energy_never_rises_on_rough_ground(seed: int, relief: float) -> None:
    """Water falls over bare faces and corners in every direction. If a corner link did not know a
    bare step from a slope, this failed on 300 m of relief."""
    bed, h0 = rough_box(seed, relief)
    for depth in (0.2, 1.0):
        assert energy_rise(bed, h0 * depth, 120.0) < 0.0


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize("dx", [60.0, 30.0])
@pytest.mark.parametrize("seed", range(3, 11))
def test_moving_water_on_rough_ground_never_gains_energy(seed: int, dx: float) -> None:
    """Every cell its own height, 300 m of relief, in five levels where the seed is odd; half of
    them hold water, each with a random velocity. Before an edge asked whether anything had come up
    it, energy rose on four of these seeds, by up to 1.9%, and two more reached the 120 m/s clip."""
    rng = np.random.default_rng(seed)
    bed = rng.random((14, 14)) * 300.0
    if seed % 2:
        bed = np.round(bed / 75.0) * 75.0
    h0 = np.where(rng.random(bed.shape) < 0.5, rng.random(bed.shape) * 8.0, 0.0)
    u0, v0 = (rng.normal(size=bed.shape) * 3.0 for _ in range(2))

    def energy(h: np.ndarray, speed_squared: Any) -> float:
        return float((h * (speed_squared / 2.0 + GRAVITY * (bed + h / 2.0))).sum())

    _, _, _, trace = run(
        bed,
        h0,
        t_end=30.0,
        dx=dx,
        hu=h0 * u0,
        hv=h0 * v0,
        probe=lambda t, dt, h, u, v: energy(h, u * u + v * v),
        **FRICTIONLESS,
    )
    assert max(trace) < energy(h0, u0 * u0 + v0 * v0)


def side_branch(length: int) -> float:
    """How much later a front comes down a filled one-cell diagonal valley if a side branch joins.

    The branch leaves by a face, 2 mm lower than the valley floor there, and comes back `length`
    cells further down. Arrival over arrival with every corner open, less 1.
    """
    n = 50
    y, x = np.mgrid[:n, :n]
    valley = x == y
    bed = np.where(valley, 100.0, 300.0) - 1.8 * x
    top, foot = bed[25, 25] - 0.002, bed[25 + length, 25 + length] + 0.01
    path = [(25 + k, 24) for k in range(length + 1)]
    path += [(25 + length, 24 + k) for k in range(1, length + 1)]
    for k, cell in enumerate(path):
        bed[cell] = top + (foot - top) * k / len(path)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[-1, -1] = True
    bed, _ = flood(bed, np.ones(bed.shape, dtype=bool), outflow, 1e-3, neighbours=8)
    h0 = np.where(valley & (x >= 2) & (x < 12), 6.0, 0.0)

    def arrival() -> float:
        _, _, _, trace = run(
            bed,
            h0,
            t_end=700.0,
            outflow=outflow,
            mu=0.005,
            xi=1000.0,
            probe=lambda t, dt, h, u, v: (t, bool(h[40, 40] > 0.3)),
        )
        return next((float(t) for t, there in trace if there), math.inf)

    with_rule = arrival()
    with pytest.MonkeyPatch.context() as patch:
        every = np.ones((n - 1, n - 1), dtype=bool)
        patch.setattr(
            "serac.models.runout.solver.draining_corners",
            lambda *args: ({1.0: every, -1.0: every}, 0),
        )
        return with_rule / arrival() - 1.0


@pytest.mark.parametrize("length", [3, 14])
def test_a_side_branch_does_not_hold_up_the_valley(length: int) -> None:
    """The corner of the valley is then taken for one on a ridge, because the ground above it
    drains through a face as well, and the water has to go round by the branch."""
    assert side_branch(length) < 0.05


def test_total_energy_never_rises_at_a_cliff_in_a_diagonal_channel() -> None:
    """Up to v0.6.0 the whole fall along a channel of cells that touch only at corners was taken for
    slope, and a cliff in one pulled on the pool below it."""
    y, x = np.mgrid[:16, :16]
    bed = np.where(x == y, np.where(x < 8, 150.0, 0.0), 450.0)
    h0 = np.where((x == y) & (x >= 8), 8.0, 0.0)
    h0[7, 7] = 1.0
    assert energy_rise(bed, h0, 60.0) < 0.0


def staircase_cliff(
    run_length: int, cells: int, dx: float, film: float, pool: float, speed: float, shift: float
) -> float:
    """Greatest rise of energy over what the water can release, at a 150 m cliff across a level
    staircase channel. `film` lies on all of the upper part, and `shift` moves the cliff."""
    channel, angle = staircase(run_length, cells, columns=30)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    along = x * math.cos(angle) + y * math.sin(angle)
    top = channel & (along < np.median(along[channel]) + shift)
    foot = channel & ~top
    bed = np.where(channel, np.where(top, 150.0, 0.0), 450.0)
    h0 = np.where(top, film, np.where(foot, pool, 0.0))
    u0 = np.where(top, speed, 0.0)

    def energy(h: np.ndarray, squared: Any) -> float:
        return float((h * (0.5 * squared + GRAVITY * (bed + 0.5 * h))).sum())

    start = energy(h0, u0 * u0)
    available = start - energy(np.where(foot, h0.sum() / foot.sum(), 0.0), 0.0)
    _, _, _, trace = march(
        bed,
        h0,
        t_end=max(10.0, dx),
        dx=dx,
        hu=h0 * u0 * math.cos(angle),
        hv=h0 * u0 * math.sin(angle),
        probe=lambda t, dt, h, u, v: energy(h, u * u + v * v),
        **FRICTIONLESS,
    )
    return (max(trace) - start) / available


@pytest.mark.parametrize("cells", [1, 2, 3])
@pytest.mark.parametrize("run_length", [1, 2, 3, 6])
def test_a_film_above_a_cliff_in_a_staircase_gains_no_energy(run_length: int, cells: int) -> None:
    """Added with v0.7.0: 3 cm of water at rest above a pool. v0.6.0 gained up to 109%."""
    for shift, dx, pool in itertools.product((0.0, 1.3, 2.1), (60.0, 15.0), (1.0, 8.0)):
        assert staircase_cliff(run_length, cells, dx, 0.03, pool, 0.0, shift) < 0.0


@pytest.mark.parametrize("dx", [60.0, 15.0])
@pytest.mark.parametrize("run_length", [1, 2, 3, 6])
def test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy(run_length: int, dx: float) -> None:
    """Added with v0.7.0: 5 m at 30 m/s, one cell wide, against the 2% of the hindcast benchmark.
    The miss is not of the corners. A cell between a bank and the cliff falls both ways alike, so
    `_bed_cos_theta` takes it for a steep slope, and the water climbs the bank."""
    for shift in (0.0, 0.6, 1.3, 2.1, 3.0):
        assert staircase_cliff(run_length, 1, dx, 5.0, 0.0, 30.0, shift) < 0.02


def test_widths_along_a_staircase_bank_leave_the_discharge_alone() -> None:
    """Added with v0.7.0. On treads of four cells the faces are 0.75, 1 and 1.25 wide against the
    lower bank and the reverse against the upper one; two cells need nothing, nor does a bank along
    the grid or water with no bank."""
    for run_length, expected in ((4, [0.75, 1.0, 1.25]), (2, [1.0]), (40, [1.0])):
        channel, _ = staircase(run_length, 3, columns=36)
        h = np.where(channel, DEPTH, 0.0)
        exchanged = []
        for axis in (0, 1):
            left, right = _sides(2, axis)
            both = channel[left] & channel[right]
            exchanged.append((np.where(both, DEPTH, 0.0), np.where(both, DEPTH, 0.0)))
        (_, along), ways = _bank_widths(h, exchanged)
        inner = channel[:, :-1] & channel[:, 1:]
        inner[:, : 2 * run_length] = inner[:, -2 * run_length :] = False
        found = sorted(set(np.round(along[inner], 12)))
        assert found == (expected if inner.any() else [])
        if inner.any():
            period = (slice(None), slice(2 * run_length, 4 * run_length))
            assert along[period][inner[period]].mean() == pytest.approx(1.0)
        whole = slice(2 * run_length, -2 * run_length)  # the treads at the ends are cut short
        for share in itertools.chain(*ways.values()):
            assert share[:, whole] == pytest.approx(0.5)
    open_water = np.full((6, 9), DEPTH)
    full = [(open_water[_sides(2, a)[0]], open_water[_sides(2, a)[1]]) for a in (0, 1)]
    for widths in _bank_widths(open_water, full)[0]:
        assert np.array_equal(widths[1:-1, 1:-1], np.ones_like(widths[1:-1, 1:-1]))


def test_water_swinging_in_a_smooth_bowl_gains_little_energy() -> None:
    """Thacker's planar oscillation (radius 1500 m, 20 m deep), ten periods with no friction. The
    exact solution keeps its energy. The first v0.4.0 gained 19% and was still gaining."""
    radius, depth, shift, dx = 1500.0, 20.0, 500.0, 60.0
    edge = (np.arange(90) + 0.5) * dx - 2700.0
    x, y = np.meshgrid(edge, edge)
    bed = depth * ((x**2 + y**2) / radius**2 - 1.0)
    h0 = np.maximum(shift * depth / radius**2 * (2.0 * x - shift) - bed, 0.0)
    period = 2.0 * math.pi * radius / math.sqrt(2.0 * GRAVITY * depth)
    rest = np.maximum(-bed, 0.0)

    def potential(h: np.ndarray) -> float:
        return float((GRAVITY * h * (bed + h / 2.0)).sum())

    _, _, _, energy = run(
        bed,
        h0,
        t_end=10.0 * period,
        probe=lambda t, dt, h, u, v: potential(h) + float((0.5 * h * (u * u + v * v)).sum()),
        **FRICTIONLESS,
    )
    least = potential(rest) * h0.sum() / rest.sum()
    assert (max(energy) - least) / (potential(h0) - least) < 1.1


# -- symmetry and convergence ----------------------------------------------------------------------


def _staircase_slug() -> tuple[np.ndarray, ...]:
    channel, angle = chain("ED", carved=False, length=24)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    along = (x * math.cos(angle) + y * math.sin(angle)) * 60.0
    bed = (along.max() - along) * SLOPE + np.where(channel, 0.0, 150.0)
    h0 = np.where(channel & (along < 600.0), DEPTH, 0.0)
    return bed, h0, h0 * U_T * math.cos(angle), h0 * U_T * math.sin(angle)


def _long_treads_slug() -> tuple[np.ndarray, ...]:
    channel, angle = staircase(4, 2, columns=26)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    along = (x * math.cos(angle) + y * math.sin(angle)) * 60.0
    bed = (along.max() - along) * SLOPE + np.where(channel, 0.0, 12.0)
    h0 = np.where(channel & (along < 600.0), DEPTH, 0.0)
    return bed, h0, h0 * U_T * math.cos(angle), h0 * U_T * math.sin(angle)


def _chessboard_dam_break() -> tuple[np.ndarray, ...]:
    bed, pit = chessboard()
    rng = np.random.default_rng(3)
    h0 = np.where(pit, rng.uniform(1.0, 9.0, pit.shape), 0.0)
    return bed, h0, np.zeros(h0.shape), np.zeros(h0.shape)


def _rough_ground_in_motion() -> tuple[np.ndarray, ...]:
    rng = np.random.default_rng(7)
    bed = np.round(rng.random((14, 14)) * 4.0) * 75.0
    h0 = np.where(rng.random(bed.shape) < 0.5, rng.random(bed.shape) * 8.0, 0.0)
    return bed, h0, h0 * rng.normal(size=bed.shape) * 10.0, h0 * rng.normal(size=bed.shape) * 10.0


@pytest.mark.parametrize("image", ["fliplr", "flipud", "transpose"])
@pytest.mark.parametrize(
    "case", [_staircase_slug, _long_treads_slug, _chessboard_dam_break, _rough_ground_in_motion]
)
def test_mirror_images_agree_where_water_moves_through_corners(
    case: Callable[[], tuple[np.ndarray, ...]], image: str
) -> None:
    """Exact under reflection. A transpose may differ by rounding."""
    images: dict[str, tuple[Callable[..., np.ndarray], Callable[..., Any]]] = {
        "fliplr": (np.fliplr, lambda a, b: (-a, b)),
        "flipud": (np.flipud, lambda a, b: (a, -b)),
        "transpose": (np.transpose, lambda a, b: (b, a)),
    }
    field, vector = images[image]
    bed, h0, hu, hv = case()
    result, u, v, _ = run(bed, h0, t_end=120.0, hu=hu, hv=hv)
    assert result.final_depth[h0 == 0.0].max() > 0.0 or case is _chessboard_dam_break
    hu_i, hv_i = (np.ascontiguousarray(a) for a in vector(field(hu), field(hv)))
    result_i, u_i, v_i, _ = run(
        np.ascontiguousarray(field(bed)),
        np.ascontiguousarray(field(h0)),
        t_end=120.0,
        hu=hu_i,
        hv=hv_i,
    )
    expected = (field(result.final_depth), *vector(field(u), field(v)))
    for got, want in zip((result_i.final_depth, u_i, v_i), expected, strict=True):
        if image == "transpose":
            assert np.abs(got - want).max() <= 1e-12 * max(1.0, np.abs(want).max())
        else:
            assert np.array_equal(got, want)


@pytest.mark.usefixtures("reference_step")
def test_flow_along_one_axis_never_uses_a_corner(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dam break over a sill, a cliff and a slope, uniform across the flow: bit for bit the same
    with the corner links taken out."""
    x = np.arange(60)
    profile = np.where(x < 20, 40.0, 0.0) + np.where((x > 30) & (x < 34), 5.0, 0.0)
    profile = np.where(x > 45, (60.0 - x) * 0.5, profile + 7.5)
    bed = np.repeat(profile[None, :], 4, axis=0)
    h0 = np.where(x < 15, 12.0, 0.0) * np.ones((4, 1))
    with_links, *_ = run(bed, h0, t_end=300.0)
    monkeypatch.setattr("serac.models.runout.solver._corner_links", lambda *args: [])
    without, *_ = run(bed, h0, t_end=300.0)
    assert np.array_equal(with_links.final_depth, without.final_depth)
    assert np.array_equal(with_links.max_speed, without.max_speed)


def test_a_chessboard_dam_break_drains_through_the_corners() -> None:
    """Every pit reaches every other one of its colour through corners alone."""
    bed, h0, _, _ = _chessboard_dam_break()
    result, _, _, _ = run(bed, h0, t_end=1800.0, mu=1e-9, xi=50.0)
    pit = bed == 0.0
    assert np.ptp(result.final_depth[pit]) < 0.1 * np.ptp(h0[pit])
    assert result.final_depth[~pit].max() == 0.0


def test_ritter_error_falls_by_thirty_per_cent_per_doubling() -> None:
    errors = [ritter_in_a_channel("open", 50.0, n=n) for n in (100, 200, 400)]
    for coarse, fine in itertools.pairwise(errors):
        assert fine <= 0.7 * coarse, errors


CONVERGENCE: dict[str, Callable[[float], float]] = {
    "drift, stepped bed": lambda dx: mass_drift(*STEPPED, dx, 60.0),
    "drift, 1% slope": lambda dx: mass_drift(*GENTLE[0], dx, 120.0),
    "slug, 5% up": lambda dx: _ratio(uphill_travel(0.05, 2.0, 10.0, dx, 10.0)) - 1.0,
    "slug, 10% up": lambda dx: _ratio(uphill_travel(0.1, 5.0, 20.0, dx, 10.0)) - 1.0,
    "run-up, 5%": lambda dx: run_up_centroid(0.05, dx) - 1.0,
    "run-up, 10%": lambda dx: run_up_centroid(0.1, dx) - 1.0,
    "channel at 45 degrees": lambda dx: oblique_channel(45.0, 240.0, "open", dx=dx)[0] - 1.0,
    "channel at 26.6 degrees": lambda dx: oblique_channel(26.565, 240.0, "open", dx=dx)[0] - 1.0,
    "front at 45 degrees": lambda dx: _wide_front(1, dx) - 1.0,
    "front at 26.6 degrees": lambda dx: _wide_front(2, dx) - 1.0,
}


def _wide_front(run_length: int, dx: float) -> float:
    """The same channel, 240 m wide and 3.8 km of grid long, drawn on a finer grid each time.

    Splitting the 60 m steps instead would keep them as 60 m corrugations in the wall, and those
    have a drag of their own that is not an error of the scheme.
    """
    split = round(60.0 / dx)
    channel, angle = staircase(run_length, 4 * split, columns=64 * split)
    return staircase_front_speed(channel, angle, dx)


def _ratio(pair: tuple[float, float]) -> float:
    return pair[0] / pair[1]


@pytest.mark.parametrize("name", list(CONVERGENCE))
def test_the_error_does_not_grow_under_refinement(name: str) -> None:
    """At 60, 30 and 15 m, with one percentage point of slack per halving."""
    errors = [abs(CONVERGENCE[name](dx)) for dx in (60.0, 30.0, 15.0)]
    for coarse, fine in itertools.pairwise(errors):
        assert fine <= coarse + 0.01, errors


@pytest.mark.usefixtures("plain_shallow_water")
@pytest.mark.parametrize(
    ("relief", "depth"), [(300.0, 1.0), (300.0, 0.3), (300.0, 0.1), (100.0, 0.3), (20.0, 0.03)]
)
def test_energy_never_peaks_above_the_start_on_rough_ground(relief: float, depth: float) -> None:
    """Twelve beds with `cos(theta) = 1` and thinner water than the case above. v0.4.0 rose in
    the first step on every bed at 300 m and 0.3 m or less, by up to 56%."""
    rises = []
    for seed in range(12):
        bed, h0 = rough_box(seed, relief)
        rises.append(energy_rise(bed, h0 * depth / 5.0, 120.0))
    assert max(rises) < 0.0, rises


def test_the_pressure_passed_at_a_face_makes_hll_of_the_centred_source() -> None:
    """The source gives both cells what `g hl hr / 2` at the face would. With what is passed there
    it is HLL's own pressure, whatever the depths and speeds. Between equal depths at rest nothing
    is passed, exactly, even where the bed is steeper on one side."""
    rng = np.random.default_rng(3)
    hl, hr = rng.uniform(0.0, 20.0, (2, 500))
    ul, ur = rng.uniform(-30.0, 30.0, (2, 500))
    cl, cr = np.sqrt(GRAVITY * hl), np.sqrt(GRAVITY * hr)
    *_, lean = _hll_flux(hl, ul, ul, cl, hr, ur, ur, cr)
    slow = np.minimum(np.minimum(ul - cl, ur - cr), 0.0)
    fast = np.maximum(np.maximum(ul + cl, ur + cr), 0.0)
    pressure = GRAVITY / 2.0 * (fast * hl**2 - slow * hr**2) / (fast - slow)
    passed = _pressure_left_out(hl, GRAVITY * np.ones(500), hr, GRAVITY * np.ones(500), lean)
    assert passed + GRAVITY * hl * hr / 2.0 == pytest.approx(pressure)

    steep, still = 0.7 * GRAVITY * np.ones(500), np.zeros(500)
    *_, lean = _hll_flux(hl, still, still, cl, hl, still, still, cl)
    assert not _pressure_left_out(hl, GRAVITY * np.ones(500), hl, steep, lean).any()


def test_the_share_of_a_drop_that_is_bare() -> None:
    """None where the step is under water, half where it is as high as the water above is deep."""
    share = _bare_share(np.array([-3.0, 0.0, 1e-9, 2.0, 98.0]), np.full(5, 2.0))
    assert share == pytest.approx([0.0, 0.0, 5e-10, 0.5, 0.98])


def test_depths_at_a_face_close_the_jump_and_no_more() -> None:
    """A slope that runs against the jump is ignored, and one steeper than the jump stops at it."""
    ones = np.ones((1, 2))
    for slope, expected in ((-1.0, (2.0, 3.0)), (0.4, (2.2, 2.8)), (5.0, (2.5, 2.5))):
        left, right = _depths_at_face(np.array([[2.0]]), np.array([[3.0]]), slope * ones, 1)
        assert (left[0, 0], right[0, 0]) == pytest.approx(expected)


# -- rules that must not act as switches (from the review of the first v0.5.0) ---------------------


def test_a_film_on_a_cliff_does_not_change_the_channel_below() -> None:
    """A dam break between 60 m cliffs, with and without 1e-9 m of water on them. The first v0.5.0
    asked only whether anything fell in, and the film moved the bore by 2 m of depth."""
    x = np.arange(200)
    bed = np.full((5, 200), 60.0)
    bed[2] = 0.0
    h0 = np.zeros((5, 200))
    h0[2] = np.where(x < 60, 10.0, 1.0)
    film = h0.copy()
    film[[1, 3]] = 1e-9
    bare, filmed = (
        run(bed, h, t_end=300.0, dx=60.0, **FRICTIONLESS)[0].final_depth[2] for h in (h0, film)
    )
    assert np.abs(bare - filmed).max() < 1e-6


@pytest.mark.parametrize("slope", [0.1, 0.2])
def test_rounding_in_the_bed_does_not_change_a_surge(slope: float) -> None:
    """A 5 m surge onto 1 m on a plane, whose bed is then disturbed by 1e-12 m. The first v0.5.0
    took each such fall for a cliff, and depth changed by up to 1.5 m."""
    x = np.arange(200)
    bed = np.repeat((x[::-1] * 60.0 * slope)[None, :], 5, axis=0)
    h0 = np.where(x < 40, 5.0, 1.0) * np.ones((5, 1))
    noise = np.random.default_rng(1).normal(size=bed.shape) * 1e-12
    plain, noisy = (
        run(b, h0, t_end=200.0, dx=60.0, mu=0.05, xi=1000.0)[0].final_depth
        for b in (bed, bed + noise)
    )
    assert np.abs(plain - noisy).max() < 0.05


def test_a_bore_on_level_ground_keeps_the_depth_momentum_gives_it() -> None:
    """Stoker's dam break, 10 m onto 1 m: the level between the waves is exact."""
    x = np.arange(400)
    h0 = np.where(x < 200, 10.0, 1.0) * np.ones((3, 1))
    result, _, _, _ = run(np.zeros((3, 400)), h0, t_end=300.0, dx=30.0, **FRICTIONLESS)
    # exact: c_m from u_m = 2 (c_l - c_m) and the jump conditions of a bore into still water
    low, high = 1.0, 10.0
    for _ in range(60):
        h = (low + high) / 2.0
        behind = 2.0 * (math.sqrt(GRAVITY * 10.0) - math.sqrt(GRAVITY * h))
        jump = (h - 1.0) * math.sqrt(GRAVITY * (h + 1.0) / (2.0 * h))
        low, high = (h, high) if behind > jump else (low, h)
    speed = 2.0 * (math.sqrt(GRAVITY * 10.0) - math.sqrt(GRAVITY * low)) * low / (low - 1.0)
    middle = 200 + int(0.75 * speed * 300.0 / 30.0)
    assert result.final_depth[1, middle] == pytest.approx(low, rel=0.01)


def test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water() -> None:
    """The case above on an oblique plane in a closed box, at any time and not only at the end. The
    slope of the depth is off beside a cell at exactly zero speed, and rounding decides which cells
    those are. v0.4.0 misses this too, by less (0.3 to 0.4 m)."""
    y, x = np.mgrid[:40, :40]
    bed = 18.0 * (39 - x) + 9.0 * (39 - y)
    h0 = np.where((abs(x - 8) < 4) & (abs(y - 12) < 4), 8.0, 0.0) + 1.0
    noise = np.random.default_rng(0).uniform(-1.0, 1.0, bed.shape) * 1e-12
    plain, noisy = (
        run(b, h0, t_end=80.0, probe=lambda t, dt, h, u, v: h.copy(), mu=0.05, xi=1000.0)[3]
        for b in (bed, bed + noise)
    )
    assert max(np.abs(a - b).max() for a, b in zip(plain, noisy, strict=True)) < 0.05
