"""Pools in channels that run diagonally: what solver v0.7.0 made worse, and by how much.

ADR-0030, item 7: water in a diagonal channel two cells wide crosses pools too early, and earlier
than with v0.6.0. No other test looks at that. The beds here are made up, and were fixed before the
solver was run on any of them (`reports/runout/SOLVER_CHECKS.md`, part 4).
"""

from __future__ import annotations

import math

import numpy as np
from tests.unit.models.test_runout_solver_acceptance import run, staircase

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
    dx: float, height: float, wavelength: float, *, friction: str = "high", diagonal: bool = True
) -> float:
    """Seconds until water released at rest reaches the station. Infinite if not in 25 minutes.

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
    beyond = channel & (s >= STATION_M)
    mu, xi = FRICTION[friction]
    _, _, _, trace = run(
        floor(s, height, wavelength) + np.where(channel, 0.0, 150.0),
        np.where(channel & (s > RELEASE_M[0]) & (s < RELEASE_M[1]), DEPTH_M, 0.0),
        dx=dx,
        t_end=1500.0,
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
