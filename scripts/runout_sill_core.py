"""Strips with a rise in the floor, run by the solver and by the independent scheme: the tools.

Used by `scripts/runout_sill_mend.py`; the plan is `reports/runout/SILL_MEND_PLAN.md`. A strip is a
bed along the grid, uniform across it, three cells wide and closed by walls. Every cell holds the
mean of the ground over it.

**Every bed is made up. No Langtang arrival or reach is read or used**, nothing runs on the corridor
or on an event of the benchmark, and the solver's own files are not changed. It is not r.avaflow.
An AI agent wrote this, and no person has reviewed it.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from contextlib import nullcontext, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_independent_1d as independent  # noqa: E402
from test_runout_solver_channels import march  # noqa: E402

from serac.models.runout.params import GRAVITY  # noqa: E402
from serac.models.runout.solver_mend import switched  # noqa: E402

F64 = NDArray[np.float64]
Ground = Callable[[F64], F64]
See = Callable[[float, F64, F64], bool]
"""Called after every step with the time, the depth and the discharge per metre along the strip.
True ends the run."""

GIVE_UP_S = 6000.0
SLAB_M = 60.0
THRESHOLD_M = 0.5
REFERENCE_CFL = 0.2


class Stop(Exception):  # noqa: N818
    """Raised inside a probe to end a run of the solver."""


@dataclass(frozen=True)
class Strip:
    """A made-up bed along the flow and the water on it at the start."""

    ground: Ground
    length: float
    release: tuple[float, float]
    depth: float
    speed: float
    mu: float
    xi: float
    stations: tuple[float, ...]
    marks: dict[str, float] = field(default_factory=dict)
    """Places with a name: the foot of a rise, its crest."""


def cells(strip: Strip, dx: float, shift: float = 0.0, rule: str = "mean") -> tuple[F64, ...]:
    """`(x, bed, depth, discharge)` on cells of `dx`. `shift` moves ground and water together
    along the grid, in metres, so that the cells fall elsewhere on them. `rule` says what the
    ground of a cell is: its `mean`, its `centre` or its `top`."""
    fine = max(4, round(dx / 3.75) * 4)
    n = round((60.0 * math.ceil(strip.length / 60.0)) / dx)
    x = (np.arange(n) + 0.5) * dx
    ground = strip.ground((np.arange(n * fine) + 0.5) * dx / fine - shift).reshape(n, fine)
    if rule == "mean":
        bed = ground.mean(axis=1)
    elif rule == "top":
        bed = ground.max(axis=1)
    elif rule == "centre":
        bed = strip.ground(x - shift)
    else:
        raise KeyError(rule)
    low, high = strip.release[0] + shift, strip.release[1] + shift
    share = np.clip(np.minimum(x + dx / 2, high) - np.maximum(x - dx / 2, low), 0.0, None) / dx
    return x, bed, share * strip.depth, share * strip.depth * strip.speed


class Slab:
    """The mean depth over the 60 m that start at `station` passes `threshold`: an arrival."""

    def __init__(self, x: F64, dx: float, station: float, threshold: float = THRESHOLD_M) -> None:
        overlap = np.minimum(x + dx / 2.0, station + SLAB_M) - np.maximum(x - dx / 2.0, station)
        share = np.maximum(overlap, 0.0)
        self.cells = np.flatnonzero(share)
        self.share = share[self.cells] / SLAB_M
        self.threshold = threshold
        self.before = (0.0, 0.0)
        self.arrival: float | None = None
        self.peak = 0.0
        """The greatest mean depth seen: it does not depend on a threshold."""

    def see(self, t: float, h: F64) -> None:
        depth = float((h[self.cells] * self.share).sum())
        if self.arrival is None and depth > self.threshold:
            t0, d0 = self.before
            self.arrival = t0 + (t - t0) * max(0.0, (self.threshold - d0) / (depth - d0))
        self.before = (t, depth)
        self.peak = max(self.peak, depth)


class Beyond:
    """Some cell centred at or beyond `station` is deeper than `threshold`: the rule of the pool
    and drop tests."""

    def __init__(self, x: F64, station: float, threshold: float) -> None:
        self.first, self.threshold = int(np.searchsorted(x, station)), threshold
        self.arrival: float | None = None
        self.peak = 0.0

    def see(self, t: float, h: F64) -> None:
        depth = float(h[self.first :].max()) if self.first < h.size else 0.0
        if self.arrival is None and depth > self.threshold:
            self.arrival = t
        self.peak = max(self.peak, depth)


def run_solver(
    bed: F64,
    h0: F64,
    q0: F64,
    dx: float,
    mu: float,
    xi: float,
    see: See,
    *,
    switches: tuple[str, ...] = (),
    cfl: float = 0.45,
    dry: float = 0.02,
    t_end: float = GIVE_UP_S,
    reference_step: bool = False,
) -> dict[str, Any]:
    """The solver on a strip three cells wide until `see` says stop or `t_end`.

    Without switches it is v0.7.0 with its compiled step, unless `reference_step`.
    """
    rows = np.ones((3, 1))
    last = {"t": 0.0, "steps": 0, "volume": float(h0.sum())}

    def probe(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        last["t"], last["steps"], last["volume"] = t, last["steps"] + 1, float(h[1].sum())
        if see(t, h[1], h[1] * u[1]):
            raise Stop

    names = switches or (("plain",) if reference_step else ())
    result = None
    with switched(*names) if names else nullcontext(), suppress(Stop):
        result, *_ = march(
            bed * rows, h0 * rows, t_end=t_end, dx=dx, hu=q0 * rows, mu=mu, xi=xi, cfl=cfl,
            dry=dry, probe=probe,
        )  # fmt: skip
    out: dict[str, Any] = {
        "t_s": last["t"],
        "steps": int(last["steps"]),
        "mass_error": last["volume"] / max(float(h0.sum()), 1e-300) - 1.0,
    }
    if result is not None:
        out["repairs"] = int(result.flags.negative_depth_repairs)
    return out


def run_reference(
    bed: F64,
    h0: F64,
    q0: F64,
    dx: float,
    mu: float,
    xi: float,
    see: See,
    *,
    cfl: float = REFERENCE_CFL,
    t_end: float = GIVE_UP_S,
    inflow: tuple[F64, float] | None = None,
) -> dict[str, Any]:
    """`scripts/runout_independent_1d.py` between walls until `see` says stop or `t_end`.

    `inflow` is `(share, q)`: `q` m2/s let in, spread over the cells by `share`, which adds to 1.
    """
    ground, h, q = independent.between_walls(bed, h0, q0)
    start = float(h0.sum())
    t, steps = 0.0, 0
    source = None if inflow is None else np.pad(inflow[0] * inflow[1] / dx, independent.WALL_CELLS)
    inside = slice(independent.WALL_CELLS, -independent.WALL_CELLS)
    with mock.patch.object(independent, "XI", xi):
        while t < t_end:
            fastest = float(np.max(np.abs(independent.velocity(h, q)) + np.sqrt(GRAVITY * h)))
            dt = min(cfl * dx / max(fastest, 1e-9), 5.0, t_end - t)
            h1, q1 = independent.advance(h, q, ground, dx, dt, mu)
            h2, q2 = independent.advance(h1, q1, ground, dx, dt, mu)
            h, q, t, steps = (h + h2) / 2.0, (q + q2) / 2.0, t + dt, steps + 1
            if source is not None:
                h = h + dt * source
                start += dt * float(source.sum())
            if see(t, h[inside], q[inside]):
                break
    return {
        "t_s": t,
        "steps": steps,
        "mass_error": float(h[inside].sum()) / max(start, 1e-300) - 1.0,
        "on_the_walls_m": max(float(h[:2].max()), float(h[-2:].max())),
    }


def run_strip(
    strip: Strip,
    scheme: str,
    dx: float,
    shift: float = 0.0,
    *,
    rule: str = "mean",
    arrival: tuple[str, float] = ("slab", THRESHOLD_M),
    marks: tuple[float, ...] = (),
    start: tuple[F64, F64] | None = None,
    t_end: float = GIVE_UP_S,
    to_the_end: bool = False,
    beyond: float | None = None,
    **options: Any,
) -> dict[str, Any]:
    """Arrivals at the stations of a strip, by `scheme`: `solver` or `reference`.

    `arrival` is the rule and its depth: `slab`, the mean over 60 m, or `beyond`, any cell at or
    past the station. `marks` are further places at which the time of the first 0.3 m in a cell at
    or beyond is noted. `start` replaces the water of the strip: depth and discharge on the same
    cells. `to_the_end` runs on after the last arrival, so that the peaks are those of the whole
    run. `beyond` is a place past which the volume at the end is given.
    """
    x, bed, h0, q0 = cells(strip, dx, shift, rule)
    if start is not None:
        h0, q0 = start
    kind, depth = arrival
    watches: list[Slab | Beyond] = [
        Slab(x, dx, s + shift, depth) if kind == "slab" else Beyond(x, s + shift, depth)
        for s in strip.stations
    ]
    passed = [Beyond(x, mark + shift, 0.3) for mark in marks]
    last: dict[str, F64] = {}

    def see(t: float, h: F64, q: F64) -> bool:
        for watch in (*watches, *passed):
            watch.see(t, h)
        last["h"] = h
        return not to_the_end and all(watch.arrival is not None for watch in watches)

    run = run_solver if scheme == "solver" else run_reference
    out = run(bed, h0, q0, dx, strip.mu, strip.xi, see, t_end=t_end, **options)
    out["arrival_s"] = [watch.arrival for watch in watches]
    out["peak_m"] = [round(watch.peak, 4) for watch in watches]
    if marks:
        out["marks_s"] = [watch.arrival for watch in passed]
    if beyond is not None and "h" in last:
        out["beyond_m2"] = float(last["h"][x > beyond + shift].sum() * dx)
    return out


def reference_state(
    strip: Strip, dx: float, moment: tuple[str, float], t_end: float = GIVE_UP_S
) -> tuple[float, F64, F64] | None:
    """Time, depth and discharge of the independent scheme at a moment: `("time", seconds)`, or
    `("front", x)`, the first step at which a cell beyond `x` holds more than 0.05 m."""
    x, bed, h0, q0 = cells(strip, dx)
    found: dict[str, tuple[float, F64, F64]] = {}
    kind, value = moment

    def see(t: float, h: F64, q: F64) -> bool:
        if (t >= value) if kind == "time" else bool((h[x > value] > 0.05).any()):
            found["state"] = (t, h.copy(), q.copy())
        return bool(found)

    run_reference(bed, h0, q0, dx, strip.mu, strip.xi, see, t_end=t_end)
    return found.get("state")


def coarsened(h: F64, q: F64, fine_dx: float, dx: float) -> tuple[F64, F64]:
    """Depth and discharge of a fine run as means over coarse cells: volume and momentum kept."""
    k = round(dx / fine_dx)
    if abs(k * fine_dx - dx) > 1e-9 or h.size % k:
        raise ValueError("the coarse cells must be whole numbers of fine ones")
    return h.reshape(-1, k).mean(axis=1), q.reshape(-1, k).mean(axis=1)


def halved(
    arrives: Callable[[float], bool], low: float, high: float, to: float, *, grow: float = 1.3
) -> dict[str, Any]:
    """The least value in `low..high` at which `arrives` is true, to `to` of itself, by halving.

    The bracket is widened by `grow` if it does not hold the limit. It assumes that more water
    always arrives where less does; the runs at fixed amounts are there to show where it does not.
    """
    tried: list[tuple[float, bool]] = []

    def ask(value: float) -> bool:
        tried.append((value, arrives(value)))
        return tried[-1][1]

    widened, known_high = 0, False
    while ask(low):
        high, low, widened, known_high = low, low / grow, widened + 1, True
        if widened > 6:
            return {"limit": None, "why": "arrives at every amount tried", "tried": tried}
    while not known_high and not ask(high):
        low, high, widened = high, high * grow, widened + 1
        if widened > 8:
            return {"limit": None, "why": "never arrives", "tried": tried}
    while high - low > to * high:
        middle = 0.5 * (low + high)
        if ask(middle):
            high = middle
        else:
            low = middle
    return {"limit": high, "below": low, "tried": tried}
