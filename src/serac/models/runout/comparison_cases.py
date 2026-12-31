"""The cases and grids of the planned comparison of serac's runout solver with r.avaflow.

The rules are in `reports/ravaflow_comparison/PREREGISTRATION.md`, and that text wins over this
file. Everything here is made-up ground: no event, no real valley. Nothing here runs a solver, and
nothing here comes from r.avaflow. An AI agent wrote it and no person has reviewed it.

`all_runs()` lists every run, `build(run)` makes its grids, and `to_grass_ascii` and
`from_grass_ascii` write and read the plain text that both programs are given. Rows of an
array go from south to north and columns from west to east; a file has its northern row first, as
GRASS GIS wants it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from io import BytesIO
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
Mask = NDArray[np.bool_]
Family = Literal["A", "B", "C", "D", "F", "G", "H", "P"]

RIM_CELLS = 2
RIM_ABOVE_M = 100.0
BANK_CELLS = 3
"""Dry cells on each side of a channel, as `straight_channel` of the arrival study has them."""
OUTPUT_EVERY_S = 2.0
CHANNEL_SLOPE = 0.03
CHANNEL_DEPTH_M = 8.0
CHANNEL_LENGTH_M = 6000.0
DAM_AT_M = 3000.0
DAM_DEPTH_M = 10.0
PLACES = ("0", "1", "2", "3")
"""Case D: how far down the ground the grid begins, in quarters of a cell."""


def full_speed(slope: float, depth: float, mu: float, xi: float) -> float:
    """The steady speed of the Voellmy law on an even slope (rise over run)."""
    theta = math.atan(slope)
    return math.sqrt(xi * depth * (math.sin(theta) - mu * math.cos(theta)))


def time_scale(slope: float, depth: float, mu: float, xi: float) -> float:
    """Seconds in which flow from rest reaches tanh(1) of its full speed."""
    theta = math.atan(slope)
    push = GRAVITY * (math.sin(theta) - mu * math.cos(theta))
    return full_speed(slope, depth, mu, xi) / push


def speed_from_rest(t: float, slope: float, depth: float, mu: float, xi: float | None) -> float:
    """The exact speed at `t`. `xi` None: no turbulent friction."""
    if xi is None:
        theta = math.atan(slope)
        return GRAVITY * (math.sin(theta) - mu * math.cos(theta)) * t
    return full_speed(slope, depth, mu, xi) * math.tanh(t / time_scale(slope, depth, mu, xi))


FULL_SPEED = full_speed(CHANNEL_SLOPE, CHANNEL_DEPTH_M, 0.005, 1000.0)
"""14.139 m/s, the speed at which cases B and C start and which S is divided by."""


@dataclass(frozen=True)
class Flight:
    """Level floors joined by drops (case D). Distances are along the ground, not the grid."""

    drop_m: float
    every_m: float
    over_m: float
    begins_m: float
    """How far into its first floor the bed is at distance 0."""
    depth_m: float
    release_m: tuple[float, float]
    station_m: float
    truth_s: float
    truth_within: float

    def ground(self, s: F64) -> F64:
        at = s + self.begins_m
        ramp = np.maximum(at % self.every_m - (self.every_m - self.over_m), 0.0) / self.over_m
        out: F64 = 1000.0 - self.drop_m * (np.floor(at / self.every_m) + ramp)
        return out


FLIGHTS = {
    "D1": Flight(4.0, 240.0, 60.0, 0.0, 15.0, (300.0, 1140.0), 4980.0, 688.1, 0.006),
    "D2": Flight(12.0, 600.0, 60.0, 0.0, 15.0, (300.0, 1140.0), 4980.0, 1140.3, 0.007),
    "D3": Flight(60.0, 600.0, 30.0, 45.0, 10.0, (240.0, 960.0), 2820.0, 586.6, 0.012),
}


@dataclass(frozen=True)
class Case:
    name: str
    family: Family
    cells_m: tuple[int, ...]
    scored_m: tuple[int, ...]
    """The cell sizes at which step 1 gives a verdict. The others are only printed."""
    mu: float
    xi: float | None
    """None: no turbulent friction."""
    kinds: tuple[str, ...]
    """The runs of the case at each cell size: what differs is the start, the place or the angle."""
    ends_s: tuple[float, ...]
    """When each of `kinds` ends."""
    angle_deg: float = 0.0
    width_m: float = 0.0
    slope: float = 0.0
    depth_m: float = 0.0
    size_m: tuple[float, float] = (0.0, 0.0)
    read_at_m: float = 0.0
    read_s: tuple[float, ...] = ()


def _channel(name: str, angle: float, width: float) -> Case:
    family: Family = "B" if name.startswith("B") else "C"
    return Case(
        name,
        family,
        (60, 30) if family == "B" else (60, 30, 15),
        (60, 30),
        0.005,
        1000.0,
        ("S", "R"),
        (150.0, 400.0),
        angle_deg=angle,
        width_m=width,
        slope=CHANNEL_SLOPE,
        depth_m=CHANNEL_DEPTH_M,
    )


def _drops(name: str, end: float) -> Case:
    return Case(name, "D", (60, 30, 15), (30,), 0.004, 500.0, PLACES, (end,) * 4, width_m=240.0)


def _slope(name: str, **given: float) -> Case:
    """A probe on an even slope of 10 %."""
    xi = given.get("xi")
    return Case(
        name,
        "P",
        (60,),
        (),
        given["mu"],
        xi,
        ("",),
        (given["end"],),
        slope=0.1,
        depth_m=4.0,
        size_m=(6000.0, 1200.0),
        read_at_m=4500.0,
        read_s=(given["end"],),
    )


CASES: dict[str, Case] = {
    case.name: case
    for case in (
        Case(
            "A1",
            "A",
            (60, 30),
            (60, 30),
            0.005,
            1000.0,
            ("",),
            (150.0,),
            slope=0.03,
            depth_m=8.0,
            size_m=(7200.0, 1500.0),
            read_at_m=3600.0,
            read_s=(58.0, 150.0),
        ),
        Case(
            "A2",
            "A",
            (60, 30),
            (60, 30),
            0.1,
            500.0,
            ("",),
            (40.0,),
            slope=0.2,
            depth_m=2.0,
            size_m=(3000.0, 1500.0),
            read_at_m=1500.0,
            read_s=(10.0, 40.0),
        ),
        _channel("B1", 0.0, 60.0),
        _channel("B2", 0.0, 120.0),
        _channel("B3", 0.0, 240.0),
        _channel("C1", 5.711, 240.0),
        _channel("C2", 14.036, 240.0),
        _channel("C3", 14.036, 120.0),
        _channel("C4", 45.0, 240.0),
        _drops("D1", 1400.0),
        _drops("D2", 2300.0),
        _drops("D3", 1200.0),
        Case(
            "F",
            "F",
            (60, 30, 15),
            (15,),
            0.0,
            None,
            ("",),
            (72.0,),
            depth_m=DAM_DEPTH_M,
            size_m=(6000.0, 300.0),
            read_s=(72.0,),
        ),
        Case("G", "G", (60, 30), (60, 30), 0.03, 800.0, ("0", "20"), (900.0, 900.0)),
        Case("H", "H", (60, 30, 15), (15,), 0.005, 800.0, ("",), (900.0,)),
    )
}
"""The 15 cases of section 4."""

PROBES: dict[str, Case] = {
    case.name: case
    for case in (
        _slope("P1", mu=0.02, xi=500.0, end=100.0),
        _slope("P2", mu=0.06, xi=500.0, end=100.0),
        _slope("P3", mu=0.02, end=20.0),
        Case(
            "P4",
            "P",
            (60,),
            (),
            0.0,
            None,
            ("east", "north"),
            (20.0, 20.0),
            depth_m=4.0,
            size_m=(3600.0, 3600.0),
            read_s=(20.0,),
        ),
    )
}

H_STATIONS_M = (2400.0, 3600.0, 4800.0)
G_STATION_M = 4500.0
G_SIDE = 0.3
G_HALF_WIDTH_M = 420.0
PUSH_M_S = 10.0
"""The speed that the block of P4 is given."""


@dataclass(frozen=True)
class Run:
    case: Case
    dx: int
    kind: str

    @property
    def name(self) -> str:
        return "-".join(part for part in (self.case.name, self.kind, f"{self.dx}m") if part)

    @property
    def end_s(self) -> float:
        return self.case.ends_s[self.case.kinds.index(self.kind)]


def runs_of(case: Case, dx: int) -> list[Run]:
    return [Run(case, dx, kind) for kind in case.kinds]


def all_runs() -> list[Run]:
    """The probes, then the cases in the order of the plan, coarse cells first."""
    return [
        run
        for case in (*PROBES.values(), *CASES.values())
        for dx in case.cells_m
        for run in runs_of(case, dx)
    ]


@dataclass(frozen=True)
class Grids:
    """What both programs are given, and what the reader needs to find its stations."""

    dx: float
    bed: F64
    depth: F64
    speed_x: F64
    """Towards the east, m/s."""
    speed_y: F64
    """Towards the north, m/s."""
    along: F64
    """Distance of the cell centre down the ground, m. NaN in the rim."""
    across: F64
    """Distance from the southern edge (A, F, P) or from the axis (the others). NaN in the rim."""
    channel: Mask
    """Cells that can carry flow: the channel where there is one, else all but the rim."""


def _centres(size_x: float, size_y: float, dx: float) -> tuple[F64, F64]:
    x, y = np.meshgrid(
        (np.arange(round(size_x / dx)) + 0.5) * dx, (np.arange(round(size_y / dx)) + 0.5) * dx
    )
    return x, y


def _strip(angle: float, half: float, dx: float) -> tuple[F64, F64]:
    """`(along, across)` of a rectangle that holds 6 km of a strip at `angle` to the grid."""
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    nx = int((CHANNEL_LENGTH_M * c + 2.0 * half * s + 2.0 * dx) / dx)
    ny = int((CHANNEL_LENGTH_M * s + 2.0 * half * c + 2.0 * dx) / dx)
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx - half * s, (np.arange(ny) + 0.5) * dx - half * c)
    return x * c + y * s, y * c - x * s


def overlap(centre: F64, dx: float, low: float, high: float) -> F64:
    """The share of each cell that lies between `low` and `high`."""
    inside = np.minimum(centre + dx / 2.0, high) - np.maximum(centre - dx / 2.0, low)
    share: F64 = np.clip(inside, 0.0, None) / dx
    return share


def _finish(
    dx: float,
    bed: F64,
    depth: F64,
    along: F64,
    across: F64,
    *,
    speed: tuple[float, float] = (0.0, 0.0),
    channel: Mask | None = None,
) -> Grids:
    """Put the rim round it: two cells, all at 100 m above the highest ground of the case."""
    wet = depth > 0.0

    def rimmed(a: F64, value: float) -> F64:
        return np.pad(a, RIM_CELLS, constant_values=value)

    inside = np.ones(bed.shape, dtype=bool) if channel is None else channel
    return Grids(
        dx=dx,
        bed=rimmed(bed, float(bed.max()) + RIM_ABOVE_M),
        depth=rimmed(depth, 0.0),
        speed_x=rimmed(np.where(wet, speed[0], 0.0), 0.0),
        speed_y=rimmed(np.where(wet, speed[1], 0.0), 0.0),
        along=rimmed(along, math.nan),
        across=rimmed(across, math.nan),
        channel=np.pad(inside, RIM_CELLS, constant_values=False),
    )


def _even_slope(case: Case, dx: float) -> Grids:
    x, y = _centres(*case.size_m, dx)
    bed = (case.size_m[0] - x) * case.slope
    return _finish(dx, bed, np.full_like(x, case.depth_m), x, y)


def _straight(case: Case, dx: float, kind: str) -> Grids:
    along, across = _strip(case.angle_deg, case.width_m / 2.0 + BANK_CELLS * dx, dx)
    channel = (np.abs(across) < case.width_m / 2.0 - 1e-6) & (along > 0.0)
    full = channel if kind == "S" else channel & (along < 1800.0)
    a = math.radians(case.angle_deg)
    return _finish(
        dx,
        (CHANNEL_LENGTH_M - along) * case.slope + np.where(channel, 0.0, 30.0),
        np.where(full, case.depth_m, 0.0),
        along,
        across,
        speed=(FULL_SPEED * math.cos(a), FULL_SPEED * math.sin(a)),
        channel=channel,
    )


def _drop_bed(case: Case, dx: float, place: float) -> Grids:
    """The grid starts `place` metres down the ground; ground, water and station stay."""
    flight, fine = FLIGHTS[case.name], 8
    columns = round(9000.0 / dx)
    points = (np.arange(columns * fine) + 0.5) * dx / fine + place
    floor = flight.ground(points).reshape(columns, fine).mean(axis=1)
    rows = round(case.width_m / dx) + 2 * BANK_CELLS
    x, y = np.meshgrid((np.arange(columns) + 0.5) * dx + place, (np.arange(rows) + 0.5) * dx)
    across = y - rows * dx / 2.0
    channel = np.abs(across) < case.width_m / 2.0
    water = flight.depth_m * overlap(x, dx, *flight.release_m)
    return _finish(
        dx,
        floor + np.where(channel, 0.0, 150.0),
        np.where(channel, water, 0.0),
        x,
        across,
        channel=channel,
    )


def _dam(case: Case, dx: float) -> Grids:
    x, y = _centres(*case.size_m, dx)
    return _finish(dx, np.zeros_like(x), np.where(x < DAM_AT_M, case.depth_m, 0.0), x, y)


def _pool(along: F64, side: F64) -> F64:
    """24 m on the axis from 200 to 1,200 m, level across the valley, parallel to the axis."""
    out: F64 = np.where((along > 200.0) & (along < 1200.0), np.maximum(24.0 - side, 0.0), 0.0)
    return out


def _v_valley(dx: float, angle: float) -> Grids:
    along, across = _strip(angle, G_HALF_WIDTH_M, dx)
    side = G_SIDE * np.abs(across)
    return _finish(dx, (CHANNEL_LENGTH_M - along) * 0.05 + side, _pool(along, side), along, across)


def _winding_valley(dx: float) -> Grids:
    x, y = _centres(CHANNEL_LENGTH_M, 1800.0, dx)
    y = y - 900.0
    turn = 2.0 * math.pi / 2400.0
    steep = 300.0 * turn * np.cos(turn * x)
    across = (y - 300.0 * np.sin(turn * x)) / np.sqrt(1.0 + steep**2)
    side = across**2 / 400.0
    return _finish(dx, (CHANNEL_LENGTH_M - x) * 0.05 + side, _pool(x, side), x, across)


def _block(case: Case, dx: float, way: str) -> Grids:
    x, y = _centres(*case.size_m, dx)
    middle = case.size_m[0] / 2.0
    block = (np.abs(x - middle) < 300.0) & (np.abs(y - middle) < 300.0)
    speed = (PUSH_M_S, 0.0) if way == "east" else (0.0, PUSH_M_S)
    return _finish(dx, np.zeros_like(x), np.where(block, case.depth_m, 0.0), x, y, speed=speed)


def build(run: Run) -> Grids:
    """The grids of one run, rim included."""
    case, dx = run.case, float(run.dx)
    if case.family in ("B", "C"):
        return _straight(case, dx, run.kind)
    if case.family == "D":
        return _drop_bed(case, dx, int(run.kind) * dx / 4.0)
    if case.family == "F":
        return _dam(case, dx)
    if case.family == "G":
        return _v_valley(dx, float(run.kind))
    if case.family == "H":
        return _winding_valley(dx)
    return _block(case, dx, run.kind) if case.name == "P4" else _even_slope(case, dx)


# -- files -----------------------------------------------------------------------------------------


def to_grass_ascii(grid: F64, dx: float) -> bytes:
    """The text that `r.in.ascii` of GRASS GIS reads: six decimals, the northern row first.

    The south-western corner of the rim is at (0, 0), so no coordinate is negative.
    """
    rows, columns = grid.shape
    out = BytesIO()
    out.write(
        f"north: {rows * dx:g}\nsouth: 0\neast: {columns * dx:g}\nwest: 0\n"
        f"rows: {rows}\ncols: {columns}\n".encode()
    )
    np.savetxt(out, np.round(grid[::-1], 6) + 0.0, fmt="%.6f")
    return out.getvalue()


def from_grass_ascii(text: bytes) -> tuple[F64, float]:
    """`(grid, dx)` from `to_grass_ascii` or `r.out.ascii`. `*`, an empty cell, is read as NaN."""
    lines = text.decode("ascii").splitlines()
    head: dict[str, float] = {}
    while lines and ":" in lines[0]:
        key, _, value = lines.pop(0).partition(":")
        head[key.strip().lower()] = float(value)
    grid = np.array([[math.nan if v == "*" else float(v) for v in line.split()] for line in lines])
    if grid.shape != (int(head["rows"]), int(head["cols"])):
        raise ValueError(f"the header says {head}, the grid is {grid.shape}")
    dx = (head["east"] - head["west"]) / head["cols"]
    if not math.isclose(dx, (head["north"] - head["south"]) / head["rows"]):
        raise ValueError("the cells are not square")
    return grid[::-1].astype(np.float64), dx
