"""Beds held back for the mend of the runout solver: section 6.3 of `SOLVER_MEND_PLAN.md`.

**Every bed here is made up.** They were designed by an AI agent that knew no candidate mend of the
solver, because none existed when it started, and they were held back from the measuring agent
until a candidate was frozen by a commit. No person has reviewed them.
**No Langtang arrival or reach is read or used**, no run is made on the corridor or on an event of
the benchmark, and the solver is not changed. It is not r.avaflow, and nothing is taken from it.

The four faults are those of section 1 of the plan: P, a pass higher than the flow's head; W,
pools; D, level floors broken by drops; S, a slab at rest beside a drop. A family of several
letters has those faults one after another on the way to the station.

    nice -n 19 python scripts/runout_mend_held_back.py check

`check` runs every reference and every bed at 60 and 30 m cells and prints, per family, how many
beds ran without an exception. It prints no arrival.

What the designing agent did and did not do. For every arrival bed it ran the independent scheme
(`runout_independent_1d.py`, through `ae.reference_row`) at 3.75 and 7.5 m cells and kept the bed
only if both arrive and differ by less than 5 %, or if neither arrives, which the bed's note then
says. Arrival beds were changed on what the reference gave and on nothing else. For the rest beds
there is no independent reference: the agent ran solver v0.7.0 at 7.5 and 3.75 m cells on each
slab on its slope without a drop, along the grid, put the drop where that slump ended or up to
about 15 m beyond (the two cell sizes put the end up to 11 m apart), and read the trough of each
rest bed at 7.5 m cells.

Solver v0.7.0 was also run on every bed at 60 and 30 m cells, on the beds along the grid at 7.5 m
and on those in two dimensions at 15 m. Of those runs the agent saw that each ended, how long it
took, and for the arrival beds at 60 and 30 m whether there was an arrival at all; it saw no
arrival time and no trough at those cell sizes. No bed was changed after any of those runs.

The solver is reached only through `ae.march`, `ae.solver_row`, `ae.watched` and `ae.run_slanted`,
looked up on the module `ae` at the time of the call, so that another step can be put behind them.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_l2_evidence as l2  # noqa: E402

from serac.models.runout.params import GRAVITY  # noqa: E402

F64 = NDArray[np.float64]
Ground = Callable[[F64], F64]
REFERENCE_M = (3.75, 7.5)
CHECK_M = (60.0, 30.0)
HOUR_S = 3600.0
NO_ARRIVAL = "no arrival in the reference"


@dataclass(frozen=True)
class Bed:
    family: str
    """"P", "W", "D", "S", or several letters for faults in a row."""
    kind: str
    """"arrival" or "rest"."""
    solve: Callable[[float], dict[str, Any]]
    """`solve(dx)` runs the solver at cell size `dx`."""
    reference: Callable[[], dict[str, Any]] | None
    note: str


# -- arrivals along the grid -----------------------------------------------------------------------


def along_the_grid(row: ae.Row) -> Callable[[float], dict[str, Any]]:
    return lambda dx: {"arrival_s": ae.solver_row(row, dx)["arrival_s"]}


def independent_of(row: Callable[[], ae.Row]) -> Callable[[], dict[str, Any]]:
    """The independent scheme on the bed along the flow, at 3.75 and 7.5 m cells."""

    def reference() -> dict[str, Any]:
        found = {f"{dx:g}": ae.reference_row(row(), dx)["arrival_s"] for dx in REFERENCE_M}
        arrives = all(arrival is not None for arrival in found.values())
        return {"arrival_s": found, "arrives": arrives} | ({} if arrives else {"note": NO_ARRIVAL})

    return reference


def arrival_bed(family: str, row: ae.Row, note: str) -> Bed:
    return Bed(family, "arrival", along_the_grid(row), independent_of(lambda: row), note)


def head_of(depth: float, speed: float) -> float:
    return depth + speed**2 / (2.0 * GRAVITY)


def repeated(knots: tuple[tuple[float, float], ...], top: float = 400.0) -> Ground:
    """Ground drawn through `knots`, `(distance, height)`, and again from the last of them."""
    at, height = (np.array(values) for values in zip(*knots, strict=True))

    def ground(x: F64) -> F64:
        turn = np.floor(x / at[-1])
        return np.asarray(top + turn * height[-1] + np.interp(x - turn * at[-1], at, height))

    return ground


def flight(drop: float, spacing: float, ramp: float) -> Ground:
    """Level floors, each ending in a ramp that falls `drop`."""
    return repeated(((0.0, 0.0), (spacing - ramp, 0.0), (spacing, -drop)))


# -- P: passes -------------------------------------------------------------------------------------


def hump_row() -> ae.Row:
    """A rounded pass that falls again to the level it rose from."""
    toe, width, rise = 1600.0, 900.0, 1.0 * head_of(6.0, 32.0)

    def ground(x: F64) -> F64:
        on = (x > toe) & (x < toe + width)
        return np.where(on, rise / 2.0 * (1.0 - np.cos(2.0 * math.pi * (x - toe) / width)), 0.0)

    return ae.Row(ground, 3900.0, ((400.0, 1300.0, 6.0, 32.0),), 3000.0, 0.005, 2.0e4, 600.0)


SLANT_M = 60.0 * math.sqrt(2.0)
SLANTED_CLIMB = (6 * SLANT_M, 16 * SLANT_M, 6.0, 28.0, 1700.0, 0.15, 900.0)
"""Block from, to, depth, speed; toe; slope; station beyond the crest, as `ae.CLIMBS` has them.
The block ends on corners of 60 m cells, so that cells of any size tried hold the same water."""
SLANTED_SHARE = 1.05


def slanted_solve(dx: float) -> dict[str, Any]:
    with mock.patch.dict(ae.CLIMBS, {"run-up": SLANTED_CLIMB}):
        return {"arrival_s": ae.run_slanted("run-up", dx, share=SLANTED_SHARE)["arrival_s"]}


def slanted_row() -> ae.Row:
    with mock.patch.dict(ae.CLIMBS, {"run-up": SLANTED_CLIMB}):
        return ae.slanted("run-up", 60.0, SLANTED_SHARE)


def passes() -> dict[str, Bed]:
    deep = l2.climb_row(
        slope=0.15, depth=8.0, speed=25.0, share=1.1, low=600.0, high=1300.0, toe=1600.0,
        beyond=800.0,
    )  # fmt: skip
    rough = l2.climb_row(
        slope=0.18, depth=6.0, speed=30.0, share=0.95, low=400.0, high=1300.0, toe=1500.0,
        beyond=300.0, mu=0.01, xi=1.0e5,
    )  # fmt: skip
    long = l2.climb_row(
        slope=0.07, depth=12.0, speed=18.0, share=1.25, low=300.0, high=1500.0, toe=1800.0,
        beyond=800.0,
    )  # fmt: skip
    short = l2.climb_row(
        slope=0.25, depth=4.0, speed=30.0, share=1.3, low=1060.0, high=1300.0, toe=1500.0,
        beyond=900.0,
    )  # fmt: skip
    return {
        "pass at 1.1, 8 m at 25 m/s": arrival_bed(
            "P",
            replace(deep, give_up_s=900.0),
            "8 m at 25 m/s, 700 m long, climbs 15 % to a pass at 1.1 of its head and runs level: "
            "catches a pass above the head that is crossed too early.",
        ),
        "pass at 0.95 under friction": arrival_bed(
            "P",
            replace(rough, give_up_s=900.0),
            "6 m at 30 m/s, 900 m long, climbs 18 % under mu 0.01 to a pass at 0.95 of the head it "
            "would have without friction, read 300 m beyond: catches an early crossing of a pass "
            "that friction puts about level with the head.",
        ),
        "pass at 1.25, deep and slow": arrival_bed(
            "P",
            replace(long, give_up_s=1500.0),
            "12 m at 18 m/s, 1,200 m long, climbs 7 % to a pass at 1.25 of its head: catches an "
            "early crossing where only the thin tip of the run-up should pass.",
        ),
        "pass at 1.3, short release": arrival_bed(
            "P",
            replace(short, give_up_s=900.0),
            "4 m at 30 m/s, only 240 m long, climbs 25 % to a pass at 1.3 of its head: catches an "
            "arrival beyond a pass that should let almost nothing through; no arrival in the "
            "reference within 900 s.",
        ),
        "rounded pass at the head": arrival_bed(
            "P",
            hump_row(),
            "6 m at 32 m/s under mu 0.005 crosses a rounded pass 900 m through, as high as its "
            "head, and runs down its far side: catches an early crossing of a crest without a "
            "level top.",
        ),
        "pass at 1.05 in a diagonal channel": Bed(
            "P",
            "arrival",
            slanted_solve,
            independent_of(slanted_row),
            "Two dimensions: 6 m at 28 m/s in a channel one cell wide at 45 degrees climbs 15 % "
            "to a pass at 1.05 of its head: catches an early crossing where the flow is not along "
            "the grid.",
        ),
    }


# -- W: pools --------------------------------------------------------------------------------------

BASINS = ((0.0, 0.0), (140.0, -18.1), (440.0, -18.1), (480.0, -15.6), (520.0, -15.6))
"""A chute, a level basin 300 m long, and a sill 2.5 m high with a level top."""


def basin_row() -> ae.Row:
    return ae.Row(
        repeated(BASINS),
        ae.pools.LENGTH_M,
        ((120.0, 720.0, 12.0, 0.0),),
        3 * 520.0 + 290.0,
        0.01,
        600.0,
        4000.0,
        line=True,
    )


def in_a_channel(row: ae.Row) -> Callable[[float], dict[str, Any]]:
    """`row` in the channel of the pool tests: two cells wide at 45 degrees, banks of 150 m."""

    def solve(dx: float) -> dict[str, Any]:
        channel, along = ae.pool_channel(dx)
        inside = np.argsort(along[channel], kind="stable")
        line = along[channel][inside]
        h0 = np.zeros(along.shape)
        for low, high, depth, _ in row.blocks:
            h0 += np.where(channel & (along > low) & (along < high), depth, 0.0)
        watch: list[ae.Watch] = [ae.Line(line, np.ones(line.size, dtype=bool), row.station)]
        found = ae.watched(
            row.ground(along) + np.where(channel, 0.0, 150.0),
            h0,
            dx,
            watch,
            row.give_up_s,
            show=lambda h: np.asarray(h[channel][inside]),
            mu=row.mu,
            xi=row.xi,
        )
        return {"arrival_s": found["arrival_s"]}

    return solve


def bells(fall: float, height: float, every: float, width: float, length: float) -> Ground:
    """An even slope with a rounded sill `width` through at the end of each `every` metres."""

    def ground(x: F64) -> F64:
        into = x % every - (every - width)
        sill = height / 2.0 * (1.0 - np.cos(2.0 * math.pi * np.maximum(into, 0.0) / width))
        return np.asarray((length - x) * fall + sill)

    return ground


def pooled() -> dict[str, Bed]:
    saw = ae.Row(
        repeated(((0.0, 0.0), (270.0, -22.2), (320.0, -19.2))),
        4800.0,
        ((160.0, 1060.0, 6.0, 0.0),),
        9 * 320.0 + 240.0,
        0.04,
        1000.0,
        4000.0,
    )
    sills = ae.Row(
        bells(0.025, 4.0, 380.0, 120.0, 4200.0),
        4200.0,
        ((120.0, 820.0, 9.0, 0.0),),
        7 * 380.0 + 200.0,
        0.01,
        300.0,
        5000.0,
    )
    return {
        "level basins behind sills, diagonal": Bed(
            "W",
            "arrival",
            in_a_channel(basin_row()),
            independent_of(basin_row),
            "Two dimensions: 12 m released at rest in a channel two cells wide at 45 degrees runs "
            "down chutes into level basins 300 m long behind sills of 2.5 m, mu 0.01: catches "
            "basins that are crossed before they have filled.",
        ),
        "saw-tooth pools": arrival_bed(
            "W",
            saw,
            "6 m released at rest over 900 m on a floor of 6 % that rises 3 m within 50 m every "
            "320 m, mu 0.04: catches short deep pools with a steep far side crossed too early.",
        ),
        "rounded sills on a gentle slope": arrival_bed(
            "W",
            sills,
            "9 m released at rest over 700 m on a floor of 2.5 % with a rounded sill of 4 m every "
            "380 m, mu 0.01 and xi 300: catches long wedge-shaped pools crossed too early.",
        ),
    }


# -- D: drops --------------------------------------------------------------------------------------

UNEVEN = (
    (0.0, 0.0),
    (225.0, 0.0),
    (250.0, -5.0),
    (700.0, -5.0),
    (770.0, -19.0),
    (1065.0, -19.0),
    (1100.0, -28.0),
)
"""Drops of 5, 14 and 9 m after floors of 225, 450 and 295 m, with ramps of 25, 70 and 35 m."""


def dropped() -> dict[str, Bed]:
    return {
        "8 m every 400 m": arrival_bed(
            "D",
            ae.Row(
                flight(8.0, 400.0, 40.0), 6000.0, ((300.0, 900.0, 12.0, 0.0),), 3660.0,
                0.006, 400.0, 4000.0,
            ),
            "12 m released at rest over 600 m on level floors that fall 8 m over 40 m every "
            "400 m, mu 0.006 and xi 400: catches flow over drops that arrives early.",
        ),
        "20 m every 450 m, long ramps": arrival_bed(
            "D",
            ae.Row(
                flight(20.0, 450.0, 90.0), 5400.0, ((200.0, 700.0, 6.0, 0.0),), 2760.0,
                0.005, 800.0, 4000.0,
            ),
            "6 m released at rest over 500 m on level floors that fall 20 m over 90 m every "
            "450 m, mu 0.005: catches a small release over high drops with ramps longer than a "
            "cell.",
        ),
        "30 m every 150 m, mu 0.1": arrival_bed(
            "D",
            ae.Row(
                flight(30.0, 150.0, 45.0), 3600.0, ((150.0, 750.0, 15.0, 0.0),), 2860.0,
                0.1, 1000.0, 3000.0,
            ),
            "15 m released at rest over 600 m on floors 105 m long that fall 30 m over 45 m, "
            "mu 0.1: catches drops a cell or two apart under friction that stops slow flow.",
        ),
        "uneven drops": arrival_bed(
            "D",
            ae.Row(repeated(UNEVEN), 5400.0, ((100.0, 700.0, 14.0, 0.0),), 3380.0,
                   0.003, 600.0, 4000.0),
            "14 m released at rest over 600 m on level floors of 225, 450 and 295 m with drops "
            "of 5, 14 and 9 m between, mu 0.003: catches drops that no cell size fits evenly.",
        ),
    }  # fmt: skip


# -- several faults in a row -----------------------------------------------------------------------

DROPS_AND_SILLS = (
    (0.0, 0.0),
    (260.0, 0.0),
    (280.0, 1.5),
    (300.0, 0.0),
    (330.0, -10.0),
)
"""A level floor, a sill of 1.5 m at its end, and a drop of 10 m over 30 m."""


def pass_then_drops() -> ae.Row:
    toe, slope, rise = 1600.0, 0.12, 1.0 * head_of(7.0, 30.0)
    first = 2300.0
    stairs = flight(10.0, 350.0, 35.0)

    def ground(x: F64) -> F64:
        climb = np.clip((x - toe) * slope, 0.0, rise)
        return np.asarray(climb + stairs(np.maximum(x - first, 0.0)) - stairs(np.zeros(1))[0])

    return ae.Row(
        ground, 4200.0, ((500.0, 1300.0, 7.0, 30.0),), first + 3 * 350.0 + 60.0, 0.001, 2.0e4,
        900.0,
    )  # fmt: skip


def in_a_row() -> dict[str, Bed]:
    sills = ae.Row(
        repeated(DROPS_AND_SILLS), 3300.0, ((90.0, 690.0, 10.0, 0.0),), 6 * 330.0 + 120.0,
        0.01, 500.0, 5000.0,
    )  # fmt: skip
    return {
        "drops onto floors behind sills": arrival_bed(
            "DW",
            sills,
            "10 m released at rest over 600 m on level floors 260 m long, each with a sill of "
            "1.5 m at its end and a drop of 10 m behind it, mu 0.01: catches drops and pools "
            "one after the other.",
        ),
        "a pass at the head, then drops": arrival_bed(
            "PD",
            pass_then_drops(),
            "7 m at 30 m/s under mu 0.001 climbs 12 % to a pass as high as its head, then runs "
            "over three drops of 10 m every 350 m: catches an early crossing that the drops "
            "beyond make earlier.",
        ),
    }


# -- S: slabs at rest beside a drop ----------------------------------------------------------------


def bench(slope: float, brink: float, drop: float, trough: float) -> Ground:
    """An even slope down to `brink`; there a fall of `drop`, a level trough and a wall."""

    def ground(x: F64) -> F64:
        below = np.where(x < brink + trough, 0.0, drop + 60.0)
        return np.where(x < brink, (brink - x) * slope + drop, below)

    return ground


def at_rest(
    *,
    height: float,
    slab: tuple[float, float],
    slope: float,
    gap: float,
    drop: float,
    trough: float,
    mu: float,
    length: float,
    xi: float = l2.XI_AT_REST,
) -> Callable[[float], dict[str, Any]]:
    """A slab laid at rest that ends `gap` metres above the brink; what is in the trough after an
    hour, in m2 per metre of width."""
    brink = slab[1] + gap
    ground = bench(slope, brink, drop, trough)

    def solve(dx: float) -> dict[str, Any]:
        x, bed = l2.cell_means(ground, length, dx)
        h0 = height * l2.covered(x, dx, *slab)
        rows = np.ones((3, 1))
        result, _, _, _ = ae.march(bed * rows, h0 * rows, t_end=HOUR_S, dx=dx, mu=mu, xi=xi)
        caught = result.final_depth[1] * l2.covered(x, dx, brink, brink + trough)
        return {"in_the_trough_m2": float(caught.sum() * dx)}

    return solve


OBLIQUE_SIDE_M = 1080.0
OBLIQUE_SLAB_M = (450.0, 700.0)
OBLIQUE_BRINK_M = 730.0
OBLIQUE_BAND_M = 480.0
"""The trough is read over this length of the brink, in the middle, far from the walls."""


def oblique_rest(dx: float) -> dict[str, Any]:
    """A slab 6 m high on a level floor whose edge, brink and trough lie at 45 degrees to the grid.
    Bed and water are means over each cell."""
    n, fine = round(OBLIQUE_SIDE_M / dx), max(4, round(dx / 3.75))
    centre = (np.arange(n * fine) + 0.5) * dx / fine
    x, y = np.meshgrid(centre, centre)
    s, t = (x + y) / math.sqrt(2.0), (y - x) / math.sqrt(2.0)

    def mean(field: Any) -> F64:
        return np.asarray(field.astype(np.float64).reshape(n, fine, n, fine).mean(axis=(1, 3)))

    low, high = OBLIQUE_SLAB_M
    trough = (s >= OBLIQUE_BRINK_M) & (s < OBLIQUE_BRINK_M + 60.0)
    h0 = 6.0 * mean((s > low) & (s < high))
    result, _, _, _ = ae.march(
        mean(bench(0.0, OBLIQUE_BRINK_M, 40.0, 60.0)(s)), h0, t_end=HOUR_S, dx=dx, mu=0.3,
        xi=l2.XI_AT_REST,
    )  # fmt: skip
    share = mean(trough & (np.abs(t) < OBLIQUE_BAND_M / 2.0))
    caught = float((result.final_depth * share).sum()) * dx * dx
    return {"in_the_trough_m2": caught / OBLIQUE_BAND_M}


def slabs() -> dict[str, Bed]:
    def rest_bed(note: str, **bed: Any) -> Bed:
        return Bed("S", "rest", at_rest(**bed), None, note)

    return {
        "8 m on a level floor": rest_bed(
            "A slab 8 m high at rest on a level floor under mu 0.2 ends 45 m before a drop of "
            "30 m: catches a slab that slumps over a drop which its own slump should not reach.",
            height=8.0, slab=(380.0, 695.0), slope=0.0, gap=45.0, drop=30.0, trough=90.0, mu=0.2,
            length=1080.0,
        ),
        "3 m close to a high drop": rest_bed(
            "A slab 3 m high at rest on a slope of 10 % under mu 0.25 ends 28 m above a drop of "
            "80 m: catches a thin slab and a brink that share a coarse cell.",
            height=3.0, slab=(300.0, 640.0), slope=0.1, gap=28.0, drop=80.0, trough=60.0, mu=0.25,
            length=960.0,
        ),
        "4 m under mu 0.1": rest_bed(
            "A slab 4 m high at rest on a slope of 3 % under mu 0.1 ends 60 m above a drop of "
            "20 m: catches the slump over a low drop under weak friction.",
            height=4.0, slab=(250.0, 810.0), slope=0.03, gap=60.0, drop=20.0, trough=120.0, mu=0.1,
            length=1200.0,
        ),
        "2.5 m on a slope that friction barely holds": rest_bed(
            "A slab 2.5 m high at rest on a slope of 22 % under mu 0.28 ends 45 m above a drop "
            "of 45 m: catches the slump over a drop on a slope close to what friction holds.",
            height=2.5, slab=(420.0, 700.0), slope=0.22, gap=45.0, drop=45.0, trough=60.0, mu=0.28,
            length=1020.0,
        ),
        "6 m beside a drop at 45 degrees": Bed(
            "S",
            "rest",
            oblique_rest,
            None,
            "Two dimensions: a slab 6 m high at rest on a level floor under mu 0.3, its edge at "
            "45 degrees to the grid and 30 m from a drop of 40 m: catches the slump over a brink "
            "that the cells draw as a staircase.",
        ),
    }  # fmt: skip


BEDS: dict[str, Bed] = passes() | pooled() | dropped() | in_a_row() | slabs()


# -- check -----------------------------------------------------------------------------------------


def ran(bed: Bed) -> bool:
    """Every reference and the solver at 60 and 30 m, with nothing shown of what they give."""
    try:
        if bed.reference is not None:
            bed.reference()
        for dx in CHECK_M:
            bed.solve(dx)
    except Exception:
        return False
    return True


def main() -> None:
    if sys.argv[1:] != ["check"]:
        sys.exit("usage: python scripts/runout_mend_held_back.py check")
    tally: dict[str, list[bool]] = {}
    for bed in BEDS.values():
        tally.setdefault(bed.family, []).append(ran(bed))
    for family, outcomes in tally.items():
        sys.stdout.write(f"{family}: {sum(outcomes)} of {len(outcomes)} beds ran\n")
    sys.exit(0 if all(all(outcomes) for outcomes in tally.values()) else 1)


if __name__ == "__main__":
    main()
