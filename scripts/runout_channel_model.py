"""The cases of `reports/runout/CHANNEL_MODEL_PLAN.md`: the model along the valley, and references.

Writes `reports/runout/channel_model.json`. Everything is made-up ground. **No event is run and no
Langtang ground, arrival or reach is read or used.** The limits are those of the plan and stand in
`LIMITS`; a case is met if its error plus the uncertainty of its reference is within the limit.

The runs are kept one a line in `--runs`, so that a stopped measurement goes on where it was. Delete
that file after any change to the model or the solver.

    nice -n 19 python scripts/runout_channel_model.py run --runs <file> [--workers 3] [--only S,B]
    python scripts/runout_channel_model.py report --runs <file>
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import cache
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "unit" / "models"))

from serac.models.runout.channel import (
    AREA,
    CONVEYANCE,
    Channel,
    CutValley,
    cut_sections,
    evenly,
    run_channel,
    valley_line,
)
from serac.models.runout.params import GRAVITY, SOLVER_NAME, SOLVER_VERSION

F64 = NDArray[np.float64]
ROOT = Path(__file__).resolve().parents[1]
DEEP_M = (0.3, 0.02)
"""An arrival is the first of these; the second is that of the older records."""
CELL_M = 10.0
LENGTH_M, STATION_M, RELEASE_M = 6000.0, 4500.0, (200.0, 1200.0)
LIMITS = {
    "E3": 0.03,
    "E4": 0.03,
    "E5": 0.01,
    "E6": 0.01,
    "S": 0.10,
    "B": 0.15,
    "D": 0.15,
    "P": 0.15,
    "W": 0.15,
    "X": 0.20,
}
REFERENCE_MAY_MOVE = 0.03
ACROSS = np.r_[np.arange(-420.0, -120.0, 10.0), np.arange(-120.0, 121.0, 2.0)]
ACROSS = np.r_[ACROSS, np.arange(130.0, 421.0, 10.0)]


# -- made-up valleys ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Valley:
    floor: Callable[[F64], F64]
    """Height of the valley line at a distance along it."""
    side: Callable[[F64, F64], F64]
    """Height above the floor at a distance along and across (left is positive)."""
    depth: float
    turns: tuple[tuple[float, float, float], ...] = ()
    """`(start, degrees to the left, radius)` of each bend."""
    mu: float = 0.03
    xi: float = 800.0
    t_end: float = 900.0
    half: float = 420.0


def _slope(s: float) -> Callable[[F64], F64]:
    return lambda x: (LENGTH_M - x) * s


def _v(s: float) -> Callable[[F64, F64], F64]:
    return lambda x, y: s * np.abs(y)


def _trough(width: float, s: float) -> Callable[[F64, F64], F64]:
    return lambda x, y: s * np.maximum(np.abs(y) - width / 2.0, 0.0)


def _drops(drop: float, every: float) -> Callable[[F64], F64]:
    def floor(x: F64) -> F64:
        into = np.maximum(x % every - (every - 30.0), 0.0) / 30.0
        return 1000.0 - drop * (np.floor(x / every) + into)

    return floor


def _widening(x: F64, y: F64) -> F64:
    half = 60.0 + 120.0 * np.interp(x, [2500.0, 2800.0, 3300.0, 3600.0], [0.0, 1.0, 1.0, 0.0])
    return np.maximum(np.abs(y) - half, 0.0)


def _side_valley(x: F64, y: F64) -> F64:
    main = np.maximum(np.abs(y) - 60.0, 0.0)
    floor = 0.05 * (x - 3000.0) + 0.02 * np.maximum(y - 60.0, 0.0)  # level across the side valley
    walls = np.maximum(np.abs(x - 3000.0) - 60.0, 0.0) + np.maximum(y - 660.0, 0.0)
    return np.where(y > 0.0, np.minimum(main, np.maximum(floor + walls, 0.0)), main)


GENTLE = ((1500.0, 20.0, 600.0), (2690.0, -40.0, 600.0), (4091.0, 20.0, 600.0))
SHARP = ((1500.0, 90.0, 200.0), (3986.0, -90.0, 200.0))
WEAK = {"mu": 0.005, "xi": 1000.0, "t_end": 1500.0}
POOL = {"mu": 0.01, "xi": 1000.0}


def _waves(x: F64) -> F64:
    return (LENGTH_M - x) * 0.04 + 4.0 * np.sin(2.0 * np.pi * x / 300.0)


def _hollow(x: F64) -> F64:
    inside = np.clip((x - 2500.0) / 600.0, 0.0, 1.0)
    return (LENGTH_M - x) * 0.04 - 15.0 * np.sin(np.pi * inside) ** 2


VALLEYS: dict[str, Valley] = {
    "S1 V, sides 0.3": Valley(_slope(0.05), _v(0.3), 24.0),
    "S2 V, sides 1.0": Valley(_slope(0.05), _v(1.0), 36.0),
    "S3 trough 120 m": Valley(_slope(0.1), _trough(120.0, 1.0), 12.0),
    "S4 trough 200 m": Valley(_slope(0.05), _trough(200.0, 3.0), 12.0),
    "S5 parabola": Valley(_slope(0.1), lambda x, y: y * y / 400.0, 24.0),
    "D8 V 0.3, 20 m every 450 m": Valley(_drops(20.0, 450.0), _v(0.3), 24.0, **WEAK),
    "D9 trough, 20 m every 450 m": Valley(_drops(20.0, 450.0), _trough(120.0, 1.0), 12.0, **WEAK),
    "D10 V 0.3, 50 m every 750 m": Valley(_drops(50.0, 750.0), _v(0.3), 24.0, **WEAK),
    "P1 V 0.3, waves": Valley(_waves, _v(0.3), 24.0, **POOL),
    "P2 trough, waves": Valley(_waves, _trough(120.0, 1.0), 12.0, **POOL),
    "P3 trough, one hollow": Valley(_hollow, _trough(120.0, 1.0), 12.0, **POOL),
    "W1 widening": Valley(_slope(0.05), _widening, 12.0),
    "W2 side valley": Valley(_slope(0.05), _side_valley, 12.0, half=720.0),
}
for _i, (_name, _turns) in enumerate((("gentle bends", GENTLE), ("sharp bends", SHARP))):
    for _j, _of in enumerate(("S1 V, sides 0.3", "S2 V, sides 1.0", "S3 trough 120 m")):
        VALLEYS[f"B{2 * _j + _i + 1} {_of[3:]}, {_name}"] = replace(VALLEYS[_of], turns=_turns)
STRAIGHT = [n for n in VALLEYS if n[0] == "S"]
ANGLES = (0.0, 6.0, 11.0, 14.0, 20.0, 31.0, 37.0, 45.0)


@cache
def true_line(name: str, angle: float) -> F64:
    """`(x, y)` of the valley line at each whole metre, turned by `angle` degrees."""
    s = np.arange(int(LENGTH_M) + 1, dtype=np.float64)
    bend = np.zeros_like(s)
    for start, degrees, radius in VALLEYS[name].turns:
        bend += np.clip((s - start) / radius, 0.0, math.radians(abs(degrees))) * np.sign(degrees)
    heading = math.radians(angle) + bend
    steps = np.stack([np.cos(heading), np.sin(heading)], axis=1)
    return np.vstack([[0.0, 0.0], np.cumsum((steps[:-1] + steps[1:]) / 2.0, axis=0)])


def locate(name: str, angle: float, x: F64, y: F64) -> tuple[F64, F64]:
    """Along and across the valley. In a bent valley the nearest point of its line counts."""
    if not VALLEYS[name].turns:
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return x * c + y * s, y * c - x * s
    from scipy.spatial import cKDTree

    line = true_line(name, angle)
    before, after = line[0] - (line[1] - line[0]) * 1000, line[-1] + (line[-1] - line[-2]) * 1000
    ends = np.linspace(0.0, 1.0, 1001)[:, None]
    whole = np.vstack(
        [before + (line[0] - before) * ends[:-1], line, line[-1] + (after - line[-1]) * ends[1:]]
    )
    _, k = cKDTree(whole).query(np.stack([x.ravel(), y.ravel()], axis=1))
    k = np.clip(k, 1, len(whole) - 2)
    ahead = whole[k + 1] - whole[k - 1]
    ahead /= np.hypot(ahead[:, 0], ahead[:, 1])[:, None]
    dx, dy = x.ravel() - whole[k, 0], y.ravel() - whole[k, 1]
    along = k - 1000.0 + dx * ahead[:, 0] + dy * ahead[:, 1]
    # the distance itself, or the inside of a bend has a height of its own at each point of the arc
    across = np.copysign(np.hypot(dx, dy), dy * ahead[:, 0] - dx * ahead[:, 1])
    return along.reshape(x.shape), across.reshape(x.shape)


@dataclass(frozen=True)
class Grid:
    dx: float
    x0: float
    y0: float
    bed: F64
    water: F64
    along: F64
    across: F64

    def cell(self, point: F64) -> tuple[int, int]:
        return int((point[1] - self.y0) / self.dx), int((point[0] - self.x0) / self.dx)


def make_grid(name: str, angle: float, dx: float, means: bool) -> Grid:
    """The ground at the centre of each cell, or its mean over the cell from 25 points."""
    valley, line = VALLEYS[name], true_line(name, angle)
    # the outer corner lies `half` from the axis, as in scripts/runout_oblique_channels.py
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    if valley.turns:
        x0, y0 = line.min(axis=0) - valley.half
        x1, y1 = line.max(axis=0) + valley.half
    else:
        x0, y0 = -valley.half * s, -valley.half * c
        x1, y1 = LENGTH_M * c + valley.half * s, LENGTH_M * s + valley.half * c
    nx, ny = int((x1 - x0) / dx) + 2, int((y1 - y0) / dx) + 2
    parts = (np.arange(5) - 2) / 5.0 * dx if means else np.zeros(1)
    bed, water = np.zeros((ny, nx)), np.zeros((ny, nx))
    x, y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * dx, y0 + (np.arange(ny) + 0.5) * dx)
    for a in parts:
        for b in parts:
            along, across = locate(name, angle, x + a, y + b)
            above = valley.side(along, across)
            bed += valley.floor(along) + above
            held = (along > RELEASE_M[0]) & (along < RELEASE_M[1])
            water += np.where(held, np.maximum(valley.depth - above, 0.0), 0.0)
    along, across = locate(name, angle, x, y)
    n = len(parts) ** 2
    return Grid(dx, x0, y0, bed / n, water / n, along, across)


def on_grid(name: str, angle: float, dx: float, means: bool) -> dict[str, Any]:
    """The grid solver, read at the station."""
    from test_runout_solver_channels import march

    valley, grid = VALLEYS[name], make_grid(name, angle, dx, means)
    away = np.abs(grid.across)
    at = (np.abs(grid.along - STATION_M) < dx) & (away < max(60.0, dx * 0.8))
    first = [math.nan, math.nan]
    deepest = [0.0]

    def watch(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        now = float(h[at].max())
        deepest[0] = max(deepest[0], now)
        for k, level in enumerate(DEEP_M):
            if math.isnan(first[k]) and now >= level:
                first[k] = t

    began = time.perf_counter()
    march(
        grid.bed,
        grid.water,
        dx=dx,
        mask=away < valley.half + 2 * dx,
        t_end=valley.t_end,
        mu=valley.mu,
        xi=valley.xi,
        probe=watch,
    )
    return {
        "arrival_s": first[0],
        "arrival_at_0.02_m_s": first[1],
        "greatest_depth_m": deepest[0],
        "volume_m3": float(grid.water.sum()) * dx * dx,
        "took_s": time.perf_counter() - began,
    }


# -- the model along the valley -----------------------------------------------------------------


def _read_channel(
    channel: Channel, valley: Valley, release: tuple[float, float], station: float
) -> dict[str, Any]:
    x = channel.x
    depth = np.where((x > release[0]) & (x < release[1]), valley.depth, 0.0)
    began = time.perf_counter()
    result = run_channel(
        channel, depth, mu=valley.mu, xi=valley.xi, t_end=valley.t_end, arrival_depths=DEEP_M
    )
    at = int(np.searchsorted(x, station))
    return {
        "arrival_s": float(result.arrival_s[0, at]),
        "arrival_at_0.02_m_s": float(result.arrival_s[1, at]),
        "greatest_depth_m": float(result.greatest_depth_m[at]),
        "volume_m3": result.start_m3,
        "mass_error": result.mass_error,
        "took_s": time.perf_counter() - began,
    }


def along_valley(name: str, dx: float = CELL_M, form: str = "plan") -> dict[str, Any]:
    """With the true line and the true sections."""
    valley = VALLEYS[name]
    y = ACROSS
    if valley.half > 420.0:
        y = np.r_[-valley.half, y, np.arange(430.0, valley.half + 1.0, 10.0)]
    x = (np.arange(int(LENGTH_M / dx)) + 0.5) * dx
    began = time.perf_counter()
    z = valley.side(x[:, None], y[None, :]) + np.zeros((len(x), len(y)))
    if form == "side valley left out":
        z = np.maximum(np.abs(y)[None, :] - 60.0, 0.0) + np.zeros((len(x), 1))
    channel = Channel.build(
        dx,
        valley.floor(x),
        y,
        z,
        friction="mean depth" if form == "mean depth" else "strips",
        side_slope=form != "no side slope",
    )
    made = time.perf_counter() - began
    return _read_channel(channel, valley, RELEASE_M, STATION_M) | {"making_sections_s": made}


def from_grid(
    name: str, angle: float, dx: float, line_from: str, levelled: bool, same_volume: bool = False
) -> dict[str, Any]:
    """With sections cut from a grid of means, along the true line or one found on the grid."""
    valley, grid, true = VALLEYS[name], make_grid(name, angle, dx, True), true_line(name, angle)
    began = time.perf_counter()
    corner = np.array([grid.x0, grid.y0])
    if line_from == "true":
        line = evenly(true[100:5901] - corner, dx)
    else:
        line = valley_line(grid.bed, dx, grid.cell(true[100]), grid.cell(true[5900]))
    cut: CutValley = cut_sections(grid.bed, dx, line)

    fine = evenly(line, 1.0)

    def nearest(s: float) -> float:
        return float(np.hypot(*(fine - (true[int(s)] - corner)).T).argmin())

    channel = cut.channel(CELL_M, levelled=levelled)
    made = time.perf_counter() - began
    places = [nearest(s) for s in (*RELEASE_M, STATION_M)]
    if same_volume:  # the depth at which the valley as read holds what lies on the grid
        wanted, low, high = float(grid.water.sum()) * dx * dx, 0.0, 200.0
        held = (channel.x > places[0]) & (channel.x < places[1])
        for _ in range(40):
            depth = (low + high) / 2.0
            volume = channel.of_depth(AREA, np.where(held, depth, 0.0)).sum() * CELL_M
            low, high = (depth, high) if volume < wanted else (low, depth)
        valley = replace(valley, depth=depth)
    found = _read_channel(channel, valley, (places[0], places[1]), places[2])
    path = (places[2] - places[1]) / (STATION_M - RELEASE_M[1])
    return found | {"path_length_ratio": path, "making_sections_s": made}


def flat_flight(name: str, how: str, dx: float) -> dict[str, Any]:
    """D1 to D7: one row wide, by the solver, the independent scheme or this model."""
    from runout_independent_1d import BEDS, T_END_S, XI, independent_arrival
    from test_runout_solver_acceptance import flight_of_flats

    flight, start = BEDS[name]
    began = time.perf_counter()
    if how == "independent":
        found = independent_arrival(name, dx)
    elif how == "grid":
        found = flight_of_flats(dx, *flight, T_END_S, **start)  # type: ignore[arg-type]
    else:
        drop, spacing, ramp, station, mu = flight
        edge = (np.arange(int(9000 / dx) * 8) + 0.5) * dx / 8
        into = np.maximum(edge % spacing - (spacing - ramp), 0.0) / ramp
        bed = 1000.0 - drop * (np.floor(edge / spacing) + into).reshape(-1, 8).mean(axis=1)
        channel = Channel.build(dx, bed, np.array([0.0, 60.0]), np.zeros((len(bed), 2)))
        low, high = start["release"]  # type: ignore[misc]
        x = channel.x
        depth = np.where((x > low) & (x < high), start["depth"], 0.0).astype(np.float64)
        result = run_channel(channel, depth, mu=mu, xi=XI, t_end=T_END_S)
        found = float(np.nanmin(result.arrival_s[0, int(np.searchsorted(x, station)) :]))
        return {
            "arrival_s": found,
            "mass_error": result.mass_error,
            "took_s": time.perf_counter() - began,
        }
    return {"arrival_s": float(found), "took_s": time.perf_counter() - began}


# -- exact answers ------------------------------------------------------------------------------

FINE = np.r_[
    np.arange(-420.0, -40.0, 5.0), np.arange(-40.0, 40.5, 0.5), np.arange(45.0, 421.0, 5.0)
]
SHAPES: dict[str, tuple[F64, F64, float]] = {
    # points across, heights, and the exponent m of the area `~ H^m`
    "rectangle": (np.array([-60.0, 60.0]), np.zeros(2), 1.0),
    "V": (np.array([-420.0, 0.0, 420.0]), np.array([126.0, 0.0, 126.0]), 2.0),
    "parabola": (FINE, FINE**2 / 400.0, 1.5),
    "trough": (
        np.array([-160.0, -60.0, 60.0, 160.0]),
        np.array([100.0, 0.0, 0.0, 100.0]),
        math.nan,
    ),
}


def level_channel(
    shape: str, dx: float, length: float, fall: float = 0.0, sides: bool = False
) -> Channel:
    """`sides`: whether the slope of the sides counts in `c`, as in the valleys."""
    y, z, _ = SHAPES[shape]
    n = int(length / dx)
    bed = (length - (np.arange(n) + 0.5) * dx) * fall
    return Channel.build(dx, bed, y, np.tile(z, (n, 1)), side_slope=sides)


def dam_break(shape: str, dx: float, below: float = 0.0) -> dict[str, Any]:
    """20 m of water let go; the time when the front is read 1000 m on, against the exact one."""
    m = SHAPES[shape][2]
    channel = level_channel(shape, dx, 4000.0)
    x, g = channel.x, GRAVITY
    began = time.perf_counter()
    level = DEEP_M[0] if below == 0.0 else 0.0
    if below > 0.0:  # Stoker: the depth between the wave and the shock, by bisection
        low, high, h = below, 20.0, 20.0
        for _ in range(80):
            h = (low + high) / 2.0
            left = 2.0 * (math.sqrt(g * 20.0) - math.sqrt(g * h))
            right = (h - below) * math.sqrt(g * (h + below) / (2.0 * h * below))
            low, high = (h, high) if left > right else (low, h)
        speed = h * 2.0 * (math.sqrt(g * 20.0) - math.sqrt(g * h)) / (h - below)
        level = (h + below) / 2.0
    else:
        c0, c = math.sqrt(g * 20.0 / m), math.sqrt(g * level / m)
        speed = 2.0 * m * c0 - (2.0 * m + 1.0) * c
    result = run_channel(
        channel,
        np.where(x < 2000.0, 20.0, below),
        mu=0.0,
        xi=1e12,
        t_end=1.6 * 1000.0 / speed,
        arrival_depths=(level,),
    )
    at = int(np.searchsorted(x, 3000.0))
    return {
        "arrival_s": float(result.arrival_s[0, at]),
        "exact_s": (float(x[at]) - 2000.0) / speed,
        "error": float(result.arrival_s[0, at]) * speed / (float(x[at]) - 2000.0) - 1.0,
        "mass_error": result.mass_error,
        "took_s": time.perf_counter() - began,
    }


def uniform_flow(shape: str, sides: bool = True) -> dict[str, Any]:
    """10 m deep on 5 %, from half its speed, against `K sqrt(xi (S - mu))`."""
    fall, mu, xi, depth = 0.05, 0.03, 800.0, 10.0
    channel = level_channel(shape, CELL_M, 9000.0, fall, sides)
    h = np.full(len(channel.bed), depth)
    speed = (
        channel.of_depth(CONVEYANCE, h) * math.sqrt(xi * (fall - mu)) / channel.of_depth(AREA, h)
    )
    result = run_channel(channel, h, mu=mu, xi=xi, t_end=200.0, speed=speed / 2.0)
    at = int(np.searchsorted(channel.x, 7000.0))
    found = float(result.speed_m_s[at])
    y, z, _ = SHAPES[shape]
    fine = np.linspace(y[0], y[-1], 200001)
    deep = np.maximum(depth - np.interp(fine, y, z), 0.0)
    steep = np.gradient(np.interp(fine, y, z), fine) if sides else np.zeros_like(fine)
    root = (1.0 + fall**2 + steep**2) ** -0.25
    exact = float((deep**1.5 * root).sum() / deep.sum()) * math.sqrt(xi * (fall - mu))
    drift = float(result.depth_m[at]) / depth - 1.0
    return {"error": found / exact - 1.0, "depth_error": drift, "mass_error": result.mass_error}


def narrowing() -> dict[str, Any]:
    """120 m of width go down to 80 m and back; 10 m deep at 3 m/s above, no friction."""
    n = 400
    x = (np.arange(n) + 0.5) * CELL_M
    half = 60.0 - 20.0 * np.exp(-(((x - 2000.0) / 300.0) ** 2))
    y = np.linspace(-60.0, 60.0, 481)
    # walls of 100 m within a quarter of a metre, so the widths are those of the polygon
    z = 100.0 * np.clip((np.abs(y)[None, :] - half[:, None]) / 0.25, 0.0, 1.0)
    channel = Channel.build(CELL_M, np.zeros(n), y, z, side_slope=False)
    deep = np.full(n, 10.0)
    wide = channel.of_depth(AREA, deep) / 10.0
    q, g = 3.0 * wide[0] * 10.0, GRAVITY
    head = 10.0 + 9.0 / (2.0 * g)
    for i in range(n):
        h = 10.0
        for _ in range(50):
            h = head - (q / (wide[i] * h)) ** 2 / (2.0 * g)
        deep[i] = h
    speed = q / channel.of_depth(AREA, deep)
    result = run_channel(channel, deep, mu=0.0, xi=1e12, t_end=60.0, speed=speed)
    # the ends are not held, so only what their waves cannot have reached is compared
    inner = (x > 1200.0) & (x < 2800.0)
    worst = float(np.abs(result.depth_m / deep - 1.0)[inner].max())
    return {
        "error": worst,
        "narrowest_depth_m": float(deep.min()),
        "mass_error": result.mass_error,
    }


def at_rest() -> dict[str, Any]:
    """A lake over an uneven bed with changing sections, a dry island and dry shores, for 1 h."""
    n = 300
    x = (np.arange(n) + 0.5) * CELL_M
    y = np.arange(-420.0, 421.0, 10.0)
    half = 40.0 + 30.0 * np.sin(x / 300.0)
    steep = 0.3 + 0.3 * np.sin(x / 200.0) ** 2
    z = np.maximum(np.abs(y)[None, :] - half[:, None], 0.0) * steep[:, None]
    bed = 10.0 * np.sin(x / 150.0) + np.random.default_rng(1).normal(0.0, 1.0, n)
    bed[150:160], bed[-3:] = 30.0, 40.0
    channel = Channel.build(CELL_M, bed, y, z)
    depth = np.maximum(12.0 - bed, 0.0)
    result = run_channel(channel, depth, mu=0.0, xi=1e12, t_end=3600.0)
    return {
        "fastest_m_s": float(np.abs(result.speed_m_s).max()),
        "depth_moved_m": float(np.abs(result.depth_m - depth).max()),
        "mass_error": result.mass_error,
    }


def long_valley() -> dict[str, Any]:
    """100 km of trough on 2 %, 4 km of it filled 25 m deep, for 3 h."""
    began, n = time.perf_counter(), 10000
    x, y = (np.arange(n) + 0.5) * CELL_M, np.arange(-420.0, 421.0, 10.0)
    half = 60.0 + 20.0 * np.sin(x / 700.0)  # no two sections alike, as in a real valley
    z = np.maximum(np.abs(y)[None, :] - half[:, None], 0.0)
    channel = Channel.build(CELL_M, (1e5 - x) * 0.02, y, z)
    made = time.perf_counter() - began
    depth = np.where((x > 200.0) & (x < 4200.0), 25.0, 0.0)
    result = run_channel(channel, depth, mu=0.005, xi=1000.0, t_end=10800.0)
    return {
        "took_s": time.perf_counter() - began,
        "making_sections_s": made,
        "steps": result.steps,
        "mass_error": result.mass_error,
    }


# -- the list of runs ---------------------------------------------------------------------------

KINDS: dict[str, Callable[..., dict[str, Any]]] = {
    "rest": at_rest,
    "dam": dam_break,
    "uniform": uniform_flow,
    "narrowing": narrowing,
    "channel": along_valley,
    "grid": on_grid,
    "cut": from_grid,
    "flight": flat_flight,
    "long": long_valley,
}
Run = tuple[Any, ...]
CROSSING = [(n, a) for n in STRAIGHT for a in ANGLES] + [
    (n, 0.0) for n in VALLEYS if n[:2] in ("B1", "B3")
]
CROSSING += [(n, 20.0) for n in VALLEYS if n[:2] in ("D8", "P1")]


def flights() -> list[str]:
    from runout_independent_1d import BEDS

    return list(BEDS)


OTHER_CELLS_M = (7.5, 8.0, 9.0, 11.0, 12.0, 13.0, 14.0, 15.0)
"""The drops lie at multiples of 10 m, as the cells do. These show how much that flatters."""


def all_runs() -> list[Run]:
    runs: list[Run] = [("rest",), ("narrowing",), ("long",)]
    runs += [("dam", s, dx) for s in ("rectangle", "V", "parabola") for dx in (20.0, 10.0, 5.0)]
    runs += [("dam", "rectangle", dx, 2.0) for dx in (20.0, 10.0, 5.0)]
    runs += [
        ("uniform", s, w) for s in ("rectangle", "V", "trough", "parabola") for w in (True, False)
    ]
    runs += [("channel", n, dx) for n in VALLEYS for dx in (20.0, 10.0, 5.0)]
    runs += [("channel", n, CELL_M, f) for n in VALLEYS for f in ("mean depth", "no side slope")]
    runs += [("channel", "W2 side valley", CELL_M, "side valley left out")]
    runs += [("channel", n, dx) for n in VALLEYS for dx in OTHER_CELLS_M]
    for name in flights():
        runs += [("flight", name, "channel", dx) for dx in (20.0, 10.0, 5.0, *OTHER_CELLS_M)]
        runs += [("flight", name, "grid", dx) for dx in (60.0, 30.0, 7.5, 3.75, 1.875)]
        runs += [("flight", name, "independent", dx) for dx in (7.5, 3.75)]
    for dx in (30.0, 60.0):
        for n, a in CROSSING:
            runs += [("grid", n, a, dx, True), ("cut", n, a, dx, "true", True)]
            runs += [("cut", n, a, dx, "grid", True), ("cut", n, a, dx, "grid", False)]
            runs += [("cut", n, a, dx, "grid", True, True)]
    runs += [("grid", n, 0.0, dx, False) for dx in (60.0, 30.0, 20.0, 10.0, 5.0) for n in VALLEYS]
    return runs


def one(run: Run) -> tuple[Run, dict[str, Any]]:
    return run, KINDS[run[0]](*run[1:])


def measured(path: Path) -> dict[Run, dict[str, Any]]:
    if not path.exists():
        return {}
    lines = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    return {tuple(line["run"]): line["found"] for line in lines}


def shift(fine: float, coarse: float) -> float:
    return abs(coarse / fine - 1.0) if math.isfinite(fine) and math.isfinite(coarse) else math.inf


def measure(path: Path, workers: int, only: str) -> None:
    kinds = set(only.split(",")) if only else set(KINDS)
    found = measured(path)
    todo = [run for run in all_runs() if run[0] in kinds and run not in found]
    if (
        "grid" in kinds
    ):  # the plan: 2.5 m cells where the last halving moves the arrival by over 2 %
        for n in VALLEYS:
            ten, five = (found.get(("grid", n, 0.0, dx, False)) for dx in (10.0, 5.0))
            finest = ("grid", n, 0.0, 2.5, False)
            if not (ten and five) or finest in found:
                continue
            if shift(five["arrival_s"], ten["arrival_s"]) > 0.02:
                todo.append(finest)
    with Pool(workers) as pool, path.open("a", encoding="utf-8") as out:
        for run, result in pool.imap_unordered(one, todo):
            out.write(json.dumps({"run": run, "found": result}) + "\n")
            out.flush()
            sys.stdout.write(f"{run} {result.get('arrival_s', '')} {result.get('took_s', '')}\n")
            sys.stdout.flush()


# -- the report ---------------------------------------------------------------------------------


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None or not math.isfinite(value) else round(value, digits)


def against(found: float, reference: float, moved: float, limit: float) -> dict[str, Any]:
    """The error, and `met`, `missed` or `not decided` by the rule of the plan."""
    error = found / reference - 1.0
    if not math.isfinite(reference) or moved > REFERENCE_MAY_MOVE:
        verdict = "not decided"
    else:
        verdict = "met" if abs(error) + moved <= limit else "missed"  # NaN is a miss
    return {"error": _round(error), "verdict": verdict}


def reference(found: dict[Run, dict[str, Any]], name: str) -> dict[str, Any]:
    """The finest run of the grid solver along the grid, and how far the last halving moved it."""
    cells = [dx for dx in (20.0, 10.0, 5.0, 2.5) if ("grid", name, 0.0, dx, False) in found]
    runs = [found["grid", name, 0.0, dx, False] for dx in cells]
    return {
        "cells_m": cells[-1],
        "arrival_s": runs[-1]["arrival_s"],
        "arrival_at_0.02_m_s": runs[-1]["arrival_at_0.02_m_s"],
        "greatest_depth_m": runs[-1]["greatest_depth_m"],
        "moved": shift(runs[-1]["arrival_s"], runs[-2]["arrival_s"]),
        "arrival_by_cell_s": {
            f"{dx:g} m": _round(r["arrival_s"], 1) for dx, r in zip(cells, runs, strict=True)
        },
        "took_s": round(runs[-1]["took_s"], 1),
    }


def spread(found: dict[Run, dict[str, Any]], ref: float, *key: Any) -> dict[str, Any]:
    """The errors of the model between 7.5 and 15 m cells. Not judged."""
    errors = {
        dx: found[(*key, dx)]["arrival_s"] / ref - 1.0 for dx in sorted((CELL_M, *OTHER_CELLS_M))
    }
    return {
        "lowest": _round(min(errors.values())),
        "highest": _round(max(errors.values())),
        "by_cell": {f"{dx:g} m": _round(e) for dx, e in errors.items()},
    }


def valley_rows(found: dict[Run, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for name in VALLEYS:
        ref, model = reference(found, name), found["channel", name, CELL_M]
        other = {
            form: _round(found["channel", name, CELL_M, form]["arrival_s"] / ref["arrival_s"] - 1)
            for form in ("mean depth", "no side slope", "side valley left out")
            if ("channel", name, CELL_M, form) in found
        }
        judged = against(model["arrival_s"], ref["arrival_s"], ref["moved"], LIMITS[name[0]])
        grid = {f"{dx:g} m": found["grid", name, 0.0, dx, False] for dx in (60.0, 30.0)}
        rows.append(
            {
                "case": name,
                **judged,
                "limit": LIMITS[name[0]],
                "arrival_s": _round(model["arrival_s"], 1),
                "reference": {k: _round(v) if isinstance(v, float) else v for k, v in ref.items()},
                "error_at_0.02_m": _round(
                    model["arrival_at_0.02_m_s"] / ref["arrival_at_0.02_m_s"] - 1
                ),
                "error_of_greatest_depth": _round(
                    model["greatest_depth_m"] / ref["greatest_depth_m"] - 1
                ),
                "arrival_by_cell_s": {
                    f"{dx:g} m": _round(found["channel", name, dx]["arrival_s"], 1)
                    for dx in (20.0, 10.0, 5.0)
                },
                "other_forms_error": other,
                "error_at_7.5_to_15_m_cells": spread(found, ref["arrival_s"], "channel", name),
                "took_s": round(model["took_s"] + model["making_sections_s"], 1),
                "grid_solver": {
                    dx: {
                        "error": _round(r["arrival_s"] / ref["arrival_s"] - 1),
                        "took_s": round(r["took_s"], 1),
                    }
                    for dx, r in grid.items()
                },
            }
        )
    return rows


def flight_rows(found: dict[Run, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for i, name in enumerate(flights()):
        model = found["flight", name, "channel", CELL_M]
        sides = {}
        for how, cells in (("grid", (3.75, 1.875)), ("independent", (7.5, 3.75))):
            coarse, fine = (found["flight", name, how, dx]["arrival_s"] for dx in cells)
            sides[how] = {"cells_m": cells[1], "arrival_s": round(fine, 1)} | {
                "moved": _round(shift(fine, coarse)),
                **against(model["arrival_s"], fine, shift(fine, coarse), LIMITS["D"]),
            }
        order = ("met", "not decided", "missed")
        worse = max(sides.values(), key=lambda r: (order.index(r["verdict"]), abs(r["error"] or 9)))
        rows.append(
            {
                "case": f"D{i + 1} {name}",
                "error": worse["error"],
                "verdict": worse["verdict"],
                "limit": LIMITS["D"],
                "arrival_s": _round(model["arrival_s"], 1),
                "references": sides,
                "error_at_7.5_to_15_m_cells": spread(
                    found, sides["grid"]["arrival_s"], "flight", name, "channel"
                ),
                "arrival_by_cell_s": {
                    f"{dx:g} m": _round(found["flight", name, "channel", dx]["arrival_s"], 1)
                    for dx in (20.0, 10.0, 5.0)
                },
                "took_s": round(model["took_s"], 1),
                "grid_solver": {
                    f"{dx:g} m": {
                        "error": _round(
                            found["flight", name, "grid", dx]["arrival_s"]
                            / sides["independent"]["arrival_s"]
                            - 1
                        ),
                        "took_s": round(found["flight", name, "grid", dx]["took_s"], 1),
                    }
                    for dx in (60.0, 30.0)
                },
            }
        )
    return rows


def cut_rows(found: dict[Run, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for dx in (30.0, 60.0):
        for name, angle in CROSSING:
            ref = reference(found, name)
            time_s = ref["arrival_s"]
            full = found["cut", name, angle, dx, "grid", True]
            near = found["cut", name, angle, dx, "true", True]
            read = found["cut", name, angle, dx, "grid", False]
            rows.append(
                {
                    "case": name,
                    "angle_deg": angle,
                    "grid_cells_m": dx,
                    "judged": dx == 30.0,
                    **against(full["arrival_s"], time_s, ref["moved"], LIMITS["X"]),
                    "error_with_true_line_and_sections": _round(
                        found["channel", name, CELL_M]["arrival_s"] / time_s - 1
                    ),
                    "error_with_true_line_only": _round(near["arrival_s"] / time_s - 1),
                    "error_with_bed_as_read": _round(read["arrival_s"] / time_s - 1),
                    "error_with_the_true_volume": _round(
                        found["cut", name, angle, dx, "grid", True, True]["arrival_s"] / time_s - 1
                    ),
                    "error_of_grid_solver_on_this_grid": _round(
                        found["grid", name, angle, dx, True]["arrival_s"] / time_s - 1
                    ),
                    "error_at_0.02_m": _round(
                        full["arrival_at_0.02_m_s"] / ref["arrival_at_0.02_m_s"] - 1
                    ),
                    "error_of_greatest_depth": _round(
                        full["greatest_depth_m"] / ref["greatest_depth_m"] - 1
                    ),
                    "path_length_ratio": _round(full["path_length_ratio"], 3),
                    "volume_ratio": _round(
                        full["volume_m3"] / found["channel", name, CELL_M]["volume_m3"], 3
                    ),
                    "reading_the_grid_took_s": round(full["making_sections_s"], 1),
                }
            )
    return rows


def exact_rows(found: dict[Run, dict[str, Any]]) -> dict[str, Any]:
    rest, narrow = found["rest",], found["narrowing",]
    out: dict[str, Any] = {
        "E1 rest": rest | {"verdict": "met" if rest["fastest_m_s"] < 1e-6 else "missed"}
    }
    worst = max(r["mass_error"] for r in found.values() if "mass_error" in r)
    out["E2 mass"] = {"worst_error": worst, "verdict": "met" if worst <= 1e-9 else "missed"}
    for shape, *below in (("rectangle",), ("V",), ("parabola",), ("rectangle", 2.0)):
        errors = [found["dam", shape, dx, *below]["error"] for dx in (20.0, 10.0, 5.0)]
        falls = abs(errors[0]) > abs(errors[1]) > abs(errors[2])
        case = f"E4 {shape}, 2 m of water below" if below else f"E3 {shape}, dry below"
        out[case] = {
            "error_at_20_10_5_m": [round(e, 4) for e in errors],
            "verdict": "met" if abs(errors[1]) <= LIMITS["E3"] and falls else "missed",
        }
    for shape in ("rectangle", "V", "trough", "parabola"):
        run, plain = found["uniform", shape, True], found["uniform", shape, False]
        met = abs(run["error"]) <= LIMITS["E5"]
        out[f"E5 {shape}"] = {
            "error": _round(run["error"], 5),
            "error_without_side_slope": _round(plain["error"], 5),
            "depth_error": _round(run["depth_error"], 5),
            "verdict": "met" if met else "missed",
        }
    met = narrow["error"] <= LIMITS["E6"]
    out["E6 narrowing"] = narrow | {"verdict": "met" if met else "missed"}
    return out


def verdicts(record: dict[str, Any]) -> dict[str, Any]:
    """The limits L1 to L6 of the plan, and what they say together."""

    def count(rows: list[dict[str, Any]]) -> dict[str, Any]:
        met = sum(r["verdict"] == "met" for r in rows)
        undecided = sum(r["verdict"] == "not decided" for r in rows)
        return {"met": met, "not_decided": undecided, "of": len(rows)}

    valleys, cuts = record["valleys"], record["from_a_grid"]
    out = {
        "L1": count(list(record["exact"].values())),
        "L2": count([r for r in valleys if r["case"][0] == "S"]),
        "L3": count([r for r in valleys if r["case"][0] != "S"] + record["flights"]),
        "L4": count([r for r in cuts if r["judged"] and r["case"][0] == "S"]),
    }
    near = [
        r for r in cuts if r["judged"] and r["case"][:2] in ("S1", "S2") and r["angle_deg"] > 0.0
    ]

    def size(error: float | None) -> float:
        return math.inf if error is None else abs(error)

    better = sum(size(r["error"]) < size(r["error_of_grid_solver_on_this_grid"]) for r in near)
    out["L5"] = {"smaller_error": better, "of": len(near), "needed": 12}
    out["L6"] = {"took_s": round(record["long_valley"]["took_s"], 1), "limit_s": 600}
    whole = {k: out[k]["met"] == out[k]["of"] for k in ("L1", "L2", "L3", "L4")}
    whole |= {"L5": better >= 12, "L6": out["L6"]["took_s"] < 600}
    most = {k: out[k]["met"] >= 0.75 * out[k]["of"] for k in ("L3", "L4")}
    if all(whole.values()):
        answer = "useful in place of the grid solver in the valley"
    elif all(whole[k] for k in ("L1", "L2", "L5", "L6")) and all(most.values()):
        answer = "useful beside it"
    else:
        answer = "does not help"
    for k, met in whole.items():
        out[k]["all_met"] = met
    return out | {"by_the_plan": answer}


def write(path: Path, out: Path) -> None:
    found = measured(path)
    record: dict[str, Any] = {
        "provenance": "simulated",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "scripts/runout_channel_model.py",
        "plan": "reports/runout/CHANNEL_MODEL_PLAN.md",
        "grid_solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "note": "Made-up ground only. No event was run and no Langtang arrival or reach was read. "
        "Times are of one process on a busy machine. null: nothing arrived.",
        "exact": exact_rows(found),
        "valleys": valley_rows(found),
        "flights": flight_rows(found),
        "from_a_grid": cut_rows(found),
        "long_valley": found["long",],
    }
    record["verdict"] = verdicts(record)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(record["verdict"], indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("what", choices=("run", "report"))
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--only", default="", help="kinds of run, separated by commas")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/runout/channel_model.json")
    options = parser.parse_args()
    if options.what == "run":
        measure(options.runs, options.workers, options.only)
    else:
        write(options.runs, options.out)


if __name__ == "__main__":
    main()
