"""Acceptance cases for solver v0.4: slopes, run-up, oblique channels, corners, sills.

Written, with their tolerances, before the v0.4 scheme was in the tree; each case that v0.3.0
missed was first committed as a strict xfail with the number v0.3.0 gave. The expected values come
from the governing equations. The tolerances were set by a design study that had already run a
prototype, so they are not blind: a reader should treat a case met by a wide margin as evidence and
one met narrowly as a regression guard.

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

from serac.models.runout.params import GRAVITY
from serac.models.runout.solver import RunResult, VoellmySolver, terminal_velocity

# fmt: off
UNMET: dict[str, str] = {
    "test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]": "0.803",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid[36.87-120.0]": "0.872",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid[14.036-240.0]": "0.902",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid[14.036-120.0]": "0.844",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid[5.711-240.0]": "0.867",
    "test_a_channel_has_the_same_speed_at_any_angle_to_the_grid[5.711-120.0]": "0.854",
    "test_a_front_follows_a_channel_carved_through_faces[EED]": "0.785",
    "test_a_front_follows_a_channel_carved_through_faces[EEEED]": "0.799",
    "test_v13_discharge_over_a_sill[5.0]": "0.848",
    "test_v13_discharge_over_a_sill[2.5]": "0.836",
    "test_v13_discharge_over_a_sill_does_not_fall_under_refinement": "0.888, 0.862, 0.848, 0.836",
    "test_the_error_does_not_grow_under_refinement[run-up, 10%]": "0.010, 0.056, 0.070",
    "test_the_error_does_not_grow_under_refinement[front at 45 degrees]": "0.007, 0.018, 0.014",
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


# -- symmetry and convergence ----------------------------------------------------------------------


def _staircase_slug() -> tuple[np.ndarray, ...]:
    channel, angle = chain("ED", carved=False, length=24)
    y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
    along = (x * math.cos(angle) + y * math.sin(angle)) * 60.0
    bed = (along.max() - along) * SLOPE + np.where(channel, 0.0, 150.0)
    h0 = np.where(channel & (along < 600.0), DEPTH, 0.0)
    return bed, h0, h0 * U_T * math.cos(angle), h0 * U_T * math.sin(angle)


def _chessboard_dam_break() -> tuple[np.ndarray, ...]:
    bed, pit = chessboard()
    rng = np.random.default_rng(3)
    h0 = np.where(pit, rng.uniform(1.0, 9.0, pit.shape), 0.0)
    return bed, h0, np.zeros(h0.shape), np.zeros(h0.shape)


@pytest.mark.parametrize("image", ["fliplr", "flipud", "transpose"])
@pytest.mark.parametrize("case", [_staircase_slug, _chessboard_dam_break])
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
