"""Pools in channels that run diagonally: what solver v0.7.0 made worse, and by how much.

ADR-0030, item 7: water in a diagonal channel two cells wide crosses pools too early, and earlier
than with v0.6.0. No other test looks at that. The beds here are made up, and were fixed before the
solver was run on any of them; the higher friction was chosen afterwards, because it shows the fault
(`reports/runout/SOLVER_CHECKS.md`, sections 4 and 4a).

A strict expected failure says that a bound is missed, and stays silent if the miss grows. So each
bed has a second test, which passes today and fails if the error grows by more than one point.

Launch condition L2 of the ensemble and the solver conditions of the benchmark read the `UNMET` list
here, as they do those of the two older files (`SOLVER_TESTS` in `launch.py`).
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from tests.unit.models.test_runout_solver_acceptance import run, staircase

# fmt: off
UNMET: dict[str, str] = {
    "test_water_crosses_pools_in_a_diagonal_channel_on_time[high-2 m every 250 m]":
        "389 s for 705 s",
    "test_water_crosses_pools_in_a_diagonal_channel_on_time[high-3 m every 400 m]":
        "804 s for 1252 s",
}
# fmt: on
"""Cases the solver in this tree misses; `conftest.py` makes each a strict xfail."""

FALL = 0.04
LENGTH_M = 4500.0
RELEASE_M = (240.0, 960.0)
DEPTH_M = 8.0
STATION_M = 3060.0
"""2.1 km past the release."""
FRONT_M = 0.3
"""The flow has arrived when a cell at or beyond the station is deeper: the rule of the drops."""

BEDS = {
    # height of the wave above and below the even slope, wavelength
    "2 m, 250 m": (2.0, 250.0),
    "3 m, 400 m": (3.0, 400.0),
    "4 m, 560 m": (4.0, 560.0),
    "4 m, 250 m": (4.0, 250.0),
}
FRICTION = {"low": (0.005, 1000.0), "high": (0.03, 800.0)}
"""`mu`, `xi` in m/s2: that of the channels in the other tests, and one that slows the flow so that
the pools hold it up. Only `high` shows the fault of item 7, which was found after `low` was run."""


def floor(s: np.ndarray, height: float, wavelength: float) -> np.ndarray:
    """An even slope of 4% that carries waves. Every bed of `BEDS` has pools."""
    return np.asarray((LENGTH_M - s) * FALL + height * np.sin(2.0 * math.pi * s / wavelength))


def pool_arrival(
    dx: float,
    height: float,
    wavelength: float,
    *,
    friction: str = "high",
    diagonal: bool = True,
    moved: float = 0.0,
    t_end: float = 1500.0,
) -> float:
    """Seconds until water released at rest reaches the station. Infinite if not by `t_end`.
    `moved` shifts floor, water and station together along the grid, in metres.

    Diagonal: a channel two cells wide at 45 degrees, joined by faces, between banks of 150 m.
    Otherwise the same floor along the grid, uniform across it.
    """
    if diagonal:
        channel, _ = staircase(1, 2, columns=math.ceil(LENGTH_M / (dx * math.sqrt(2.0))))
        y, x = np.mgrid[: channel.shape[0], : channel.shape[1]]
        s = (x + y - 2.0) * dx / math.sqrt(2.0)
    else:
        channel = np.ones((3, round(LENGTH_M / dx)), dtype=bool)
        s = (np.arange(channel.shape[1]) + 0.5) * dx * np.ones((3, 1))
    s = s + moved
    beyond = channel & (s >= STATION_M)
    mu, xi = FRICTION[friction]
    _, _, _, trace = run(
        floor(s, height, wavelength) + np.where(channel, 0.0, 150.0),
        np.where(channel & (s > RELEASE_M[0]) & (s < RELEASE_M[1]), DEPTH_M, 0.0),
        dx=dx,
        t_end=t_end,
        mu=mu,
        xi=xi,
        probe=lambda t, dt, h, u, v: (t, bool((h[beyond] > FRONT_M).any())),
    )
    return next((float(t) for t, there in trace if there), math.inf)


def test_every_bed_has_pools() -> None:
    """The floor rises somewhere on the way, or the beds would only be rough slopes."""
    s = np.arange(0.0, LENGTH_M, 1.0)
    for height, wavelength in BEDS.values():
        assert np.diff(floor(s, height, wavelength)).max() > 0.0


ARRIVALS = {
    # friction, bed: due (s), this solver along the grid at 7.5 m cells; error of v0.7.0 at 60 m
    ("low", "2 m, 250 m"): (171.46, -0.0230),
    ("low", "3 m, 400 m"): (184.39, 0.0467),
    ("low", "4 m, 560 m"): (185.38, 0.0601),
    ("low", "4 m, 250 m"): (729.54, 0.0623),
    ("high", "2 m, 250 m"): (705.43, -0.4484),
    ("high", "3 m, 400 m"): (1252.15, -0.3583),
}
"""From `diagonal_pools_v0.7.0.json`, at one place of the grid. The other two beds have no settled
reference at high friction: nothing arrives there within 25 minutes, in either scheme."""

NAMES = [f"{friction}-{bed.replace(', ', ' every ')}" for friction, bed in ARRIVALS]
"""Without a comma: the launch record of the ensemble lists missed cases with commas between."""

THIRD_BED_S = 1303.0
"""Bed "4 m, 560 m" at high friction and 60 m cells. The later the better: this solver needs over an
hour at 7.5 m cells along the grid, and the independent scheme lets nothing through."""


@pytest.mark.parametrize(("friction", "bed"), list(ARRIVALS), ids=NAMES)
def test_water_crosses_pools_in_a_diagonal_channel_on_time(friction: str, bed: str) -> None:
    due, _ = ARRIVALS[friction, bed]
    assert pool_arrival(60.0, *BEDS[bed], friction=friction) == pytest.approx(due, rel=0.1)


@pytest.mark.parametrize(("friction", "bed"), list(ARRIVALS), ids=NAMES)
def test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0(friction: str, bed: str) -> None:
    due, today = ARRIVALS[friction, bed]
    error = pool_arrival(60.0, *BEDS[bed], friction=friction) / due - 1.0
    low, high = min(today, 0.0) - 0.01, max(today, 0.0) + 0.01
    assert low <= error <= high, f"{error:+.4f}, and v0.7.0 gave {today:+.4f}"


def test_pools_that_should_hold_water_back_do_not_let_it_through_sooner() -> None:
    assert pool_arrival(60.0, *BEDS["4 m, 560 m"]) >= 0.99 * THIRD_BED_S
