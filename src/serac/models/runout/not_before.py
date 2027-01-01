"""Candidate ways for a forecast to carry the measured error of its own solver. Used by nothing.

A forecast gives the spread of arrival times over its runs and no allowance for the solver being
wrong (`ensemble_forecast.py`). This module holds what was tried in its place, by the plan
`reports/runout/NOT_BEFORE_PLAN.md`, which was committed before any of it was computed:

* `read_ground` and `strip_ground` read the ground along a path, and `kinds_of` finds drops, pools
  and sills, passes, reaches across the grid, narrow reaches and low banks by the plan's rules;
* `allowance` looks up what the table of measured errors (`scripts/runout_solver_errors.py`) holds
  for those kinds of ground;
* `not_before` and `widened_band` make a statement from a forecast's bounds, or say that none can
  be given and why.

**No forecast calls any of this, and none may until a person has decided so.** What the test of
the plan found is in `reports/runout/NOT_BEFORE.md`. Every number behind an allowance comes from
made-up beds, which are not a sample of valleys. Every reference is a run on finer cells and not a
measured flow, so the most that a statement here can mean is "by this model's equations and this
run's parameters". It never means that a place or a time is without danger. Written by an AI
agent; no person has reviewed it.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import map_coordinates

F64 = NDArray[np.float64]

DROP_M = 4.0
"""The smallest drop in the table."""
RISE_M = 0.5
"""The depth at which a flow has arrived: a rise below it is no obstacle."""
PASS_M = 12.0
"""The highest sill in the table. A higher rise is a pass."""
RISE_WITHIN_M = 1200.0
LOW_BANK_M = 30.0
"""The highest bank in the table's channels between low banks."""
ACROSS_M = 300.0
WIDTH_ABOVE_FLOOR_M = 10.0
ALONG_BELOW_DEG = 3.0
DIAGONAL_ABOVE_DEG = 42.0
NARROW_BELOW_CELLS = 2.0
WIDE_FROM_CELLS = 5.0
COUNTS_FROM_M = 300.0
"""A direction or a width counts when this much of the path has it."""
STEEP_START = 0.2
TREND_CELLS = 10
MIN_RUNS = 5
"""A kind of ground with fewer compared runs than this carries no allowance."""
FORECAST_CELLS_M = (60.0, 30.0)

BASE = "any path"
DROP = "drop"
POOL = "pool or sill"
PASS = "pass"
LOW_BANKS = "low banks"
STEEP = "steep start"
DIRECTIONS = ("along the grid", "oblique", "diagonal")
WIDTHS = ("narrow", "medium", "wide")

TABLE_WIDTH_M: dict[str, float] = {
    "V, sides 0.3": 2 * WIDTH_ABOVE_FLOOR_M / 0.3,
    "V, sides 1.0": 2 * WIDTH_ABOVE_FLOOR_M / 1.0,
    "trough 120 m": 120.0 + 2 * WIDTH_ABOVE_FLOOR_M / 1.0,
    "trough 200 m": 200.0 + 2 * WIDTH_ABOVE_FLOOR_M / 3.0,
    "parabola": 2 * math.sqrt(400.0 * WIDTH_ABOVE_FLOOR_M),
    "a slot with a flat floor": 40.0,
}
"""Width, 10 m above the floor, of the smooth valleys of the table, by the start of a row's
`ground`. The gorges are 20 and 40 m wide in one row; the wider one is taken, and both are narrow
at 60 and at 30 m."""


@dataclass(frozen=True)
class PathGround:
    """The ground along a path, one point for each cell."""

    cells_m: float
    floor_m: F64
    angle_deg: F64
    """Between the path and the nearer grid axis, 0 to 45."""
    width_m: F64
    """Of the valley 10 m above the floor. Infinite where the bed is uniform across."""
    bank_m: F64
    """The lower of the two sides above the floor within 300 m across."""


def width_class(width_m: float, cells_m: float) -> str:
    cells = width_m / cells_m
    return (
        "narrow" if cells < NARROW_BELOW_CELLS else "medium" if cells < WIDE_FROM_CELLS else "wide"
    )


def direction_class(angle_deg: float) -> str:
    if angle_deg < ALONG_BELOW_DEG:
        return "along the grid"
    return "diagonal" if angle_deg > DIAGONAL_ABOVE_DEG else "oblique"


def strip_ground(floor_m: F64, cells_m: float) -> PathGround:
    """A bed along the grid that is uniform across, such as one row of flow."""
    n = floor_m.size
    return PathGround(
        cells_m, np.asarray(floor_m, float), np.zeros(n), np.full(n, np.inf), np.full(n, np.inf)
    )


def read_ground(bed: F64, cells_m: float, line_xy: F64) -> PathGround:
    """Read `bed` along the line through `line_xy`, points `(x, y)` in metres from the corner of
    cell `[0, 0]`, with `x` along the second axis of `bed`.

    The ground between cell middles is taken as straight. The floor is the lowest ground within
    one and a half cells of the line, so a line that is a cell off the lowest line still reads it.
    """
    steps = np.hypot(*np.diff(line_xy, axis=0).T)
    along = np.concatenate([[0.0], np.cumsum(steps)])
    s = np.arange(0.0, along[-1] + 1e-9, cells_m)
    x, y = np.interp(s, along, line_xy[:, 0]), np.interp(s, along, line_xy[:, 1])
    tx, ty = np.gradient(x), np.gradient(y)
    norm = np.maximum(np.hypot(tx, ty), 1e-12)
    tx, ty = tx / norm, ty / norm
    angle = np.degrees(np.arctan2(np.abs(ty), np.abs(tx)))
    angle = np.minimum(angle, 90.0 - angle)
    step = cells_m / 4.0
    offsets = np.arange(-ACROSS_M, ACROSS_M + 1e-9, step)
    px = x[:, None] - ty[:, None] * offsets[None, :]
    py = y[:, None] + tx[:, None] * offsets[None, :]
    z = map_coordinates(bed, [py / cells_m - 0.5, px / cells_m - 0.5], order=1, mode="nearest")
    near = np.abs(offsets) <= 1.5 * cells_m
    lowest = np.where(near[None, :], z, np.inf).argmin(axis=1)
    floor = z[np.arange(s.size), lowest]
    width, bank = np.empty(s.size), np.empty(s.size)
    for i in range(s.size):
        above = z[i] - floor[i]
        left, right = above[: lowest[i] + 1][::-1], above[lowest[i] :]
        width[i] = _reach(left, step) + _reach(right, step)
        bank[i] = min(float(left.max()), float(right.max()))
    return PathGround(cells_m, floor, angle, width, bank)


def _reach(above: F64, step: float) -> float:
    """Distance from the lowest point to where the ground is 10 m above it, or infinite."""
    over = np.flatnonzero(above >= WIDTH_ABOVE_FLOOR_M)
    if over.size == 0:
        return math.inf
    k = int(over[0])
    if k == 0:
        return 0.0
    low, high = float(above[k - 1]), float(above[k])
    return step * (k - 1 + (WIDTH_ABOVE_FLOOR_M - low) / (high - low))


def upto(ground: PathGround, cells: int) -> PathGround:
    """The first `cells` points of a path: the ground as far as a station."""
    return PathGround(
        ground.cells_m,
        ground.floor_m[:cells],
        ground.angle_deg[:cells],
        ground.width_m[:cells],
        ground.bank_m[:cells],
    )


def kinds_of(ground: PathGround) -> tuple[str, ...]:
    """The kinds of ground on the path, by section 3 of the plan. Sorted, and never empty."""
    z, dx = ground.floor_m, ground.cells_m
    found = {BASE}
    fall = z[:-1] - z[1:]
    for i in range(fall.size - 1):
        trend = float(np.median(fall[max(0, i - TREND_CELLS) : i + TREND_CELLS + 1]))
        if fall[i] + fall[i + 1] - 2.0 * trend >= DROP_M:
            found.add(DROP)
            break
    ahead = max(1, round(RISE_WITHIN_M / dx))
    rises = [float(z[i + 1 : i + 1 + ahead].max() - z[i]) for i in range(z.size - 1)]
    if any(RISE_M <= rise <= PASS_M for rise in rises):
        found.add(POOL)
    if any(rise > PASS_M for rise in rises):
        found.add(PASS)
    start = max(1, round(COUNTS_FROM_M / dx))
    if z.size > start and (z[0] - z[start]) / (start * dx) >= STEEP_START:
        found.add(STEEP)
    metres: dict[str, float] = {}
    for angle, width, bank in zip(ground.angle_deg, ground.width_m, ground.bank_m, strict=True):
        direction = direction_class(float(angle))
        names = [direction, f"{direction}, {width_class(float(width), dx)}"]
        if direction == "oblique" and bank < LOW_BANK_M:
            names.append(LOW_BANKS)
        for name in names:
            metres[name] = metres.get(name, 0.0) + dx
    found |= {name for name, length in metres.items() if length >= COUNTS_FROM_M}
    return tuple(sorted(found))


# -- what the table holds for a kind of ground ------------------------------------------------


@dataclass(frozen=True)
class Allowance:
    """What the table holds for one kind of ground at one cell size."""

    kind: str
    late: float | None
    """The largest late error, as a fraction. None: the table gives no allowance."""
    early: float | None
    """The largest early error. None: no allowance, or the solver arrived where nothing should."""
    runs: int
    reason: str
    """Why there is no allowance; empty if there is one."""


def load_table(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(path.read_text())["rows"]
    return rows


def _rows_of(kind: str, found: Sequence[str]) -> list[tuple[str, str | None]]:
    """`(kind of a table row, width class or None)` for a kind of ground, by section 4."""
    off_the_grid = any(d in found for d in ("oblique", "diagonal"))
    if kind == BASE:
        return [("several features in a row, along the grid", None)]
    if kind == DROP:
        rows: list[tuple[str, str | None]] = [("drops, along the grid", None)]
        return [*rows, ("drops, at 45 degrees", None)] if off_the_grid else rows
    if kind == POOL:
        rows = [
            ("pools, along the grid", None),
            ("missed test: sills", None),
            ("pass below the head", None),
            ("pass below the head, with friction", None),
        ]
        return [*rows, ("pools, at 45 degrees", None)] if off_the_grid else rows
    if kind == LOW_BANKS:
        return [("channel between low banks, at 6 to 37 degrees", None)]
    direction, _, width = kind.partition(", ")
    if direction == "diagonal" and width:
        return [
            ("smooth valley, at 45 degrees", width),
            ("gorge 20 or 40 m wide, at 45 degrees", width),
            ("several features in a row, in a channel at 45 degrees", None),
        ]
    if direction == "oblique" and width:
        return [
            ("smooth valley, at 6 to 37 degrees", width),
            ("gorge 20 or 40 m wide, at 6 to 37 degrees", width),
        ]
    if direction == "along the grid" and width in ("narrow", "medium"):
        return [
            ("smooth valley, along the grid", width),
            ("gorge 20 or 40 m wide, along the grid", width),
        ]
    return []


def _width_of_row(row: Mapping[str, Any]) -> str | None:
    for start, width in TABLE_WIDTH_M.items():
        if row["ground"].startswith(start):
            return width_class(width, float(row["cells_m"]))
    return None


def carries(kind: str) -> bool:
    """Whether a kind of ground is looked up at all. A bare direction and a wide reach along the
    grid add nothing to the base."""
    return kind not in DIRECTIONS and kind != "along the grid, wide"


def allowance(
    kind: str, found: Sequence[str], cells_m: float, table: Sequence[Mapping[str, Any]]
) -> Allowance:
    """The allowance of one kind of ground, or the reason why it has none."""
    if kind in (PASS, STEEP):
        why = (
            "a pass: how high it is against the head of the flow cannot be read from the ground"
            if kind == PASS
            else "a steep start: its error is not measured as an arrival"
        )
        return Allowance(kind, None, None, 0, why)
    wanted = _rows_of(kind, found)
    rows = [
        row
        for row in table
        if row["cells_m"] == f"{cells_m:g}"
        for name, width in wanted
        if row["kind"] == name and (width is None or _width_of_row(row) == width)
    ]
    runs = sum(int(row["measured"]) for row in rows)
    never = sum(int(row["solver_never_arrives"]) for row in rows)
    if not rows:
        return Allowance(kind, None, None, 0, f"{kind}: the table has no row at {cells_m:g} m")
    if never:
        return Allowance(
            kind, None, None, runs, f"{kind}: the solver never arrived in {never} runs of the table"
        )
    if runs < MIN_RUNS:
        return Allowance(kind, None, None, runs, f"{kind}: only {runs} runs in the table")
    late = max(0.0, *(float(row["latest"]) for row in rows if row["latest"] is not None))
    early = max(0.0, *(-float(row["earliest"]) for row in rows if row["earliest"] is not None))
    only_solver = sum(int(row["solver_arrives_where_the_reference_never_does"]) for row in rows)
    return Allowance(kind, late, None if only_solver else early, runs, "")


def allowances(
    ground: PathGround, table: Sequence[Mapping[str, Any]]
) -> tuple[tuple[str, ...], list[Allowance]]:
    found = kinds_of(ground)
    return found, [allowance(k, found, ground.cells_m, table) for k in found if carries(k)]


def flat_late(cells_m: float, table: Sequence[Mapping[str, Any]]) -> float:
    """The largest late error of the table at this cell size, whatever the ground: for the
    comparison S1-flat of the plan. Rows in which the solver never arrived have no per cent."""
    late = [
        float(row["latest"])
        for row in table
        if row["cells_m"] == f"{cells_m:g}" and row["latest"] is not None
    ]
    return max(0.0, *late)


# -- the statements ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Statement:
    """What a forecast could say about one station."""

    not_before_s: float | None
    """None: no time can be given."""
    not_after_s: float | None
    """None: no latest time. Only `widened_band` fills it."""
    late_allowance: float | None
    early_allowance: float | None
    kinds: tuple[str, ...]
    reasons: tuple[str, ...]
    """Why no time is given. Empty when one is."""
    wording: str


CONDITION = (
    "by this model's equations and this run's parameters, with an allowance for the measured "
    "error of its cells on made-up ground; it is not a measured time and not a promise"
)
NO_BAND = "No time can be given for this place: "


def _combine(values: Sequence[float], rule: str) -> float:
    if rule == "max":
        return max(values)
    if rule == "sum":
        return float(sum(values))
    raise ValueError(f"unknown rule {rule!r}: 'max' or 'sum'")


def not_before(
    t_low_s: float, ground: PathGround, table: Sequence[Mapping[str, Any]], rule: str = "max"
) -> Statement:
    """S1 of the plan: `t_low / (1 + L)`, or no time and the reasons (S3)."""
    if ground.cells_m not in FORECAST_CELLS_M:
        raise ValueError("allowances exist for cells of 60 and 30 m only")
    found, each = allowances(ground, table)
    reasons = tuple(a.reason for a in each if a.late is None)
    if reasons:
        return Statement(None, None, None, None, found, reasons, NO_BAND + "; ".join(reasons))
    late = _combine([a.late for a in each if a.late is not None], rule)
    time = t_low_s / (1.0 + late)
    wording = f"Not before {time / 60.0:.0f} min after the start, {CONDITION}."
    return Statement(time, None, late, None, found, (), wording)


def widened_band(
    t_low_s: float,
    t_high_s: float,
    ground: PathGround,
    table: Sequence[Mapping[str, Any]],
    rule: str = "max",
) -> Statement:
    """S2 of the plan: `[t_low / (1 + L), t_high / (1 - E)]`. The upper end is None where the
    early allowance is 1 or more, or where the solver arrived though its reference never did."""
    lower = not_before(t_low_s, ground, table, rule)
    if lower.not_before_s is None:
        return lower
    _, each = allowances(ground, table)
    if any(a.early is None for a in each):
        early = None
    else:
        early = _combine([a.early for a in each if a.early is not None], rule)
    upper = None if early is None or early >= 1.0 else t_high_s / (1.0 - early)
    last = "no latest time can be given" if upper is None else f"{upper / 60.0:.0f} min"
    wording = (
        f"Between {lower.not_before_s / 60.0:.0f} min and {last} after the start, {CONDITION}."
    )
    return Statement(
        lower.not_before_s, upper, lower.late_allowance, early, lower.kinds, (), wording
    )
