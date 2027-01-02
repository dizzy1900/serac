"""Made-up valleys for `valley_mesh`: bends, widenings, a side valley, a bank, a sill, a drop.

**Research code that nothing uses. NOT r.avaflow.** Every bed here is made up and given by a
formula; none is real ground and none is a bed of the Langtang corridor. An AI agent wrote it. The
plan is `reports/runout/VALLEY_MESH_PLAN.md`, section 3.

The ground is `z(X) = min over the pieces of every line of [floor(s) + side(distance, s)]`, `s` the
place on the piece that is nearest to `X`. It is continuous everywhere.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, cast

import numba
import numpy as np
from numpy.typing import NDArray

from serac.models.runout import valley_mesh as vm
from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
Profile = Callable[[F64], F64]

MU, XI, FALL = 0.03, 800.0, 0.05
TABLE_M = 1.0


def _compiled[F: Callable[..., Any]](function: F) -> F:
    return cast(F, cast(Any, numba.njit)(cache=True)(function))


def step_between(s: F64, begin: float, end: float) -> F64:
    """0 before `begin`, 1 after `end`, smooth between."""
    x = np.clip((s - begin) / (end - begin), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


@dataclass(frozen=True)
class Line:
    """Straight stretches and arcs. `parts`: `(length, turn in radians)`, no turn is straight."""

    parts: tuple[tuple[float, float], ...]
    at: tuple[float, float] = (0.0, 0.0)
    heading: float = 0.0

    @property
    def length(self) -> float:
        return sum(p[0] for p in self.parts)

    def points(self, s: F64) -> F64:
        """Places on the line, `(n, 2)`."""
        out = np.zeros((len(s), 2))
        x, y = self.at
        angle, begin = self.heading, 0.0
        for n, (long, turn) in enumerate(self.parts):
            last = n == len(self.parts) - 1
            here = (s >= begin - 1e-9) & ((s < begin + long) | last)
            d = s[here] - begin
            if turn == 0.0:
                out[here, 0], out[here, 1] = x + d * math.cos(angle), y + d * math.sin(angle)
                x, y = x + long * math.cos(angle), y + long * math.sin(angle)
            else:
                r = long / turn
                out[here, 0] = x + r * (np.sin(angle + d / r) - math.sin(angle))
                out[here, 1] = y - r * (np.cos(angle + d / r) - math.cos(angle))
                x += r * (math.sin(angle + turn) - math.sin(angle))
                y -= r * (math.cos(angle + turn) - math.cos(angle))
            angle, begin = angle + turn, begin + long
        return out

    def knots(self, arc_m: float) -> F64:
        """Places along the line that draw it: the ends of straight stretches, arcs in bits."""
        found, begin = [0.0], 0.0
        for long, turn in self.parts:
            bits = 1 if turn == 0.0 else max(1, math.ceil(long / arc_m))
            found += [begin + long * (i + 1) / bits for i in range(bits)]
            begin += long
        return np.asarray(found)


@_compiled
def _lowest(
    x: F64, y: F64, ends: F64, tables: F64, step: float, z: F64, place: F64, away: F64
) -> None:
    """Height, and the place on the line and the distance from it of the piece that gives it.

    `tables` rows: floor, half-width of the floor, slope of the side, height of the bank to the
    left and to the right (a bench 150 m wide stands behind it, then the side goes on).
    """
    for n in range(len(x)):
        for m in range(len(ends)):
            x0, y0, x1, y1, s0, s1 = ends[m]
            dx, dy = x1 - x0, y1 - y0
            # a piece more than 600 m off gives no height that is the lowest: its side is too high
            fx, fy = abs(x[n] - 0.5 * (x0 + x1)), abs(y[n] - 0.5 * (y0 + y1))
            if fx > 600.0 + abs(dx) or fy > 600.0 + abs(dy):
                continue
            size = dx * dx + dy * dy
            f = min(1.0, max(0.0, ((x[n] - x0) * dx + (y[n] - y0) * dy) / size))
            ox, oy = x[n] - x0 - f * dx, y[n] - y0 - f * dy
            d = math.sqrt(ox * ox + oy * oy)
            s = s0 + f * (s1 - s0)
            at = min(s / step, tables.shape[1] - 1.000001)
            i = int(at)
            r = at - i
            floor = (1.0 - r) * tables[0, i] + r * tables[0, i + 1]
            if floor >= z[n]:
                continue
            half = (1.0 - r) * tables[1, i] + r * tables[1, i + 1]
            lean = (1.0 - r) * tables[2, i] + r * tables[2, i + 1]
            left = dx * oy - dy * ox > 0.0
            row = 3 if left else 4
            bank = (1.0 - r) * tables[row, i] + r * tables[row, i + 1]
            up = max(0.0, d - half) * lean
            if up > bank:
                up = max(bank, (d - half - bank / lean - 150.0) * lean)
            if floor + up < z[n]:
                z[n], place[n], away[n] = floor + up, s, d if left else -d


@dataclass(frozen=True)
class Reach:
    """One valley line with its floor and sides."""

    line: Line
    floor: Profile
    half: Profile = lambda s: np.full_like(s, 20.0)
    lean: Profile = lambda s: np.full_like(s, 0.7)
    bank_left: Profile = lambda s: np.full_like(s, 1e4)
    bank_right: Profile = lambda s: np.full_like(s, 1e4)


@dataclass(frozen=True)
class Valley:
    """A made-up valley. The first reach is the main one; a second ends on the first."""

    key: str
    what: str
    reaches: tuple[Reach, ...]
    release: tuple[int, float, float, float]
    """Reach, from, to along it, depth above the floor."""
    stations: tuple[tuple[int, float], ...]
    """Reach and place along it."""
    left_m: float = 80.0
    right_m: float = 80.0
    """How far the mesh goes to each side."""
    join_at_m: float = 0.0
    """Where the second reach meets the first."""
    t_end: float = 600.0
    near_m: float = 30.0
    """Arrival is read within this distance of the line."""
    wide: tuple[float, float, int] | None = None
    """Between these places rows further than 20 m from the line are joined by so many."""
    notes: dict[str, float] = field(default_factory=dict)

    @cached_property
    def _pieces(self) -> list[tuple[F64, F64]]:
        found = []
        for reach in self.reaches:
            s = reach.line.knots(5.0)
            p = reach.line.points(s)
            ends = np.column_stack([p[:-1], p[1:], s[:-1], s[1:]])
            count = math.ceil(reach.line.length / TABLE_M) + 2
            at = np.minimum(np.arange(count) * TABLE_M, reach.line.length)
            table = np.stack(
                [
                    reach.floor(at),
                    reach.half(at),
                    reach.lean(at),
                    reach.bank_left(at),
                    reach.bank_right(at),
                ]
            )
            found.append((np.ascontiguousarray(ends), np.ascontiguousarray(table)))
        return found

    def look(self, x: F64, y: F64) -> tuple[F64, F64, F64, NDArray[np.int64]]:
        """Height, place along the line, distance from it (left positive), and which reach."""
        px, py = np.ravel(x).astype(np.float64), np.ravel(y).astype(np.float64)
        z, s, d = np.full(px.size, np.inf), np.zeros(px.size), np.zeros(px.size)
        which = np.zeros(px.size, dtype=np.int64)
        for n, (ends, table) in enumerate(self._pieces):
            before = z.copy()
            _lowest(px, py, ends, table, TABLE_M, z, s, d)
            which[z < before] = n
        shape = np.shape(x)
        return z.reshape(shape), s.reshape(shape), d.reshape(shape), which.reshape(shape)

    def ground(self, x: F64, y: F64) -> F64:
        return self.look(x, y)[0]

    def released(self, x: F64, y: F64) -> F64:
        """Depth of the release: an even depth above the floor at each place along the line."""
        z, s, _, which = self.look(x, y)
        reach, begin, end, depth = self.release
        floor = np.interp(
            s, np.arange(self._pieces[reach][1].shape[1]) * TABLE_M, self._pieces[reach][1][0]
        )
        inside = (which == reach) & (s > begin) & (s < end)
        return np.where(inside, np.maximum(floor + depth - z, 0.0), 0.0)

    def mesh(
        self,
        along_m: float,
        across_m: float,
        *,
        shift_m: float = 0.0,
        wander_m: float = 0.0,
        join: bool = True,
    ) -> vm.Mesh:
        """Cells about `along_m` long and `across_m` wide; `shift_m` draws the line beside the true
        one, and `wander_m` to either side of it every 350 m."""

        def rows(out: float) -> list[float]:
            return [across_m * (i + 1) for i in range(math.ceil(out / across_m - 1e-9))]

        made = []
        for n, reach in enumerate(self.reaches):
            count = max(3, round(reach.line.length / along_m))
            s = np.linspace(0.0, reach.line.length, count + 1)
            p = reach.line.points(s)
            if shift_m or wander_m:
                t = np.gradient(p, axis=0)
                t /= np.hypot(t[:, 0], t[:, 1])[:, None]
                beside = shift_m + wander_m * np.sin(2.0 * np.pi * s / 350.0)
                p = p + beside[:, None] * np.stack([-t[:, 1], t[:, 0]], axis=1)
            width = (self.left_m, self.right_m) if n == 0 else (80.0, 80.0)
            made.append(vm.strips(p, rows(width[0]), rows(width[1]), branch=n))
        pieces = made[0]
        for more in made[1:]:
            pieces = vm.join_side_valley(pieces, more)
        labels = None
        if join and self.wide is not None:
            begin, end, by = self.wide
            strip, row = np.asarray(pieces.strip), np.asarray(pieces.row)
            away, s_at = np.asarray(pieces.away), np.asarray(pieces.along)
            left = row >= 0
            steps = np.where(left, row, -1 - row)
            fixed = math.ceil(20.0 / across_m - 1e-9)
            loose = (np.abs(away) > 20.0) & (s_at > begin) & (s_at < end)
            grouped = np.where(loose, fixed + (steps - fixed) // by, steps + 10_000)
            labels = (strip * 100_000 + grouped) * 2 + left
        return vm.mesh_of(pieces, self.ground, join=labels)


def falling(top: float, fall: float = FALL) -> Profile:
    return lambda s: top - fall * s


def winding(radius: float, degrees: float, bends: int = 4, between: float = 150.0) -> Line:
    """1,000 m straight, then bends to one side and the other, then 900 m straight."""
    turn = math.radians(degrees)
    parts: list[tuple[float, float]] = [(1000.0, 0.0)]
    for n in range(bends):
        # the first and the last turn by half, so that the valley keeps its direction
        share = 0.5 if n in (0, bends - 1) else 1.0
        parts.append((radius * turn * share, turn * share * (1 if n % 2 == 0 else -1)))
        parts.append((between, 0.0))
    parts.append((900.0, 0.0))
    return Line(tuple(parts))


def _bends(key: str, radius: float, degrees: float) -> Valley:
    line = winding(radius, degrees)
    end = line.length
    first, last = 1000.0, end - 900.0
    return Valley(
        key,
        f"four bends, radius {radius:.0f} m, {degrees:.0f} degrees from side to side",
        (Reach(line, falling(FALL * end)),),
        (0, 150.0, 850.0, 20.0),
        tuple((0, s) for s in (first, 0.5 * (first + last), last, last + 500.0)),
    )


def _straight(
    key: str, lean: float, half: float, fall: float, depth: float, reach: float
) -> Valley:
    """Valleys A to D of `valley_reference_cases`, in the words of this module."""
    line = Line(((6000.0, 0.0),))
    return Valley(
        key,
        f"straight, floor {2 * half:.0f} m wide, sides {lean:g}, fall {100 * fall:g} %",
        (
            Reach(
                line,
                falling(6000.0 * fall, fall),
                half=lambda s: np.full_like(s, half),
                lean=lambda s: np.full_like(s, lean),
            ),
        ),
        (0, 200.0, 1200.0, depth),
        tuple((0, s) for s in (1800.0, 2700.0, 3600.0, 4500.0)),
        left_m=1.5 * reach,
        right_m=1.5 * reach,
        t_end=400.0,
    )


def _wide() -> Valley:
    def half(s: F64) -> F64:
        return 10.0 + 90.0 * (step_between(s, 1300.0, 1600.0) - step_between(s, 2100.0, 2400.0))

    return Valley(
        "WIDE",
        "floor 20 m wide, then 200 m, then 20 m, sides 1.0",
        (
            Reach(
                Line(((3600.0, 0.0),)),
                falling(3600.0 * FALL),
                half=half,
                lean=lambda s: np.full_like(s, 1.0),
            ),
        ),
        (0, 150.0, 850.0, 20.0),
        tuple((0, s) for s in (1300.0, 1850.0, 2400.0, 3000.0)),
        left_m=130.0,
        right_m=130.0,
        wide=(1350.0, 2350.0, 3),
        t_end=900.0,
    )


def _side() -> Valley:
    main = Line(((3400.0, 0.0),))
    angle = math.radians(60.0)
    long, join = 1700.0, 1500.0
    # the side valley runs down to the main one from the left
    begin = (join - long * math.cos(angle), long * math.sin(angle))
    low = (3400.0 - join) * FALL
    return Valley(
        "SIDE",
        "a side valley joins at 60 degrees, the release is in the side valley",
        (
            Reach(main, falling(3400.0 * FALL)),
            Reach(Line(((long, 0.0),), begin, -angle), falling(low + long * FALL)),
        ),
        (1, 150.0, 850.0, 20.0),
        ((1, 1300.0), (0, 1700.0), (0, 2100.0), (0, 2700.0)),
        join_at_m=join,
    )


def _bank() -> Valley:
    turn = math.radians(90.0)
    line = Line(((1200.0, 0.0), (150.0 * turn, turn), (1300.0, 0.0)))
    first, last = 1200.0, 1200.0 + 150.0 * turn

    def low(s: F64) -> F64:
        return (
            6.0
            + 94.0 * (1.0 - step_between(s, first - 250.0, first - 50.0))
            + 94.0 * (step_between(s, last + 150.0, last + 350.0))
        )

    return Valley(
        "BANK",
        "a bend of 90 degrees, radius 150 m, whose outer bank is 6 m high with a bench behind it",
        (Reach(line, falling(line.length * FALL), bank_right=low),),
        (0, 150.0, 850.0, 20.0),
        tuple((0, s) for s in (first, last, last + 400.0, last + 900.0)),
        right_m=220.0,
    )


def _floored(key: str, what: str, extra: Profile) -> Valley:
    return Valley(
        key,
        what,
        (
            Reach(
                Line(((3200.0, 0.0),)),
                lambda s: FALL * (3200.0 - s) + extra(s),
            ),
        ),
        (0, 150.0, 850.0, 20.0),
        tuple((0, s) for s in (1300.0, 1900.0, 2300.0, 2700.0)),
    )


VALLEYS: dict[str, Valley] = {
    v.key: v
    for v in (
        _straight("A", 0.3, 0.0, 0.05, 24.0, 80.0),
        _straight("B", 1.0, 0.0, 0.05, 36.0, 36.0),
        _straight("C", 0.6, 0.0, 0.05, 30.0, 50.0),
        _straight("D", 1.0, 10.0, 0.06, 20.0, 30.0),
        _bends("R200", 200.0, 90.0),
        _bends("R100", 100.0, 120.0),
        _bends("R50", 50.0, 150.0),
        _wide(),
        _side(),
        _bank(),
        _floored(
            "SILL",
            "a rise of 6 m in the floor",
            lambda s: 6.0 * np.exp(-(((s - 1600.0) / 60.0) ** 2)),
        ),
        _floored(
            "DROP",
            "30 m lost over 30 m",
            lambda s: 30.0 * (1.0 - np.clip((s - 1600.0) / 30.0, 0, 1)),
        ),
        _floored(
            "POOL",
            "a hollow 10 m deep and 400 m long",
            lambda s: -10.0 * (step_between(s, 1400.0, 1500.0) - step_between(s, 1700.0, 1800.0)),
        ),
    )
}


def _held_back() -> dict[str, Valley]:
    """Four valleys that were written down before they were run, for the coarse mesh only."""

    def even(value: float) -> Profile:
        return lambda s: np.full_like(s, value)

    def made(
        key: str, what: str, line: Line, floor: Profile, half: Profile, lean: float, depth: float,
        wide_m: float = 80.0,
    ) -> Valley:  # fmt: skip
        end = line.length
        places = (1000.0, 0.5 * (100.0 + end), end - 900.0, end - 400.0)
        return Valley(
            key, what, (Reach(line, floor, half=half, lean=even(lean)),), (0, 150.0, 850.0, depth),
            tuple((0, s) for s in places), left_m=wide_m, right_m=wide_m,
        )  # fmt: skip

    h1, h2 = winding(80.0, 110.0), winding(250.0, 100.0)
    h3, h4 = winding(150.0, 90.0, between=350.0), winding(120.0, 90.0, 2, 500.0)
    middle = np.cumsum([p[0] for p in h3.parts])  # ends of the parts: 1, 3, 5 follow the bends

    def rough(s: F64) -> F64:
        rise, drop, pool = (float(middle[i]) for i in (1, 3, 5))
        up = 5.0 * np.exp(-(((s - rise - 175.0) / 60.0) ** 2))
        down = 20.0 * (1.0 - np.clip((s - drop - 160.0) / 30.0, 0.0, 1.0))
        hollow = step_between(s, pool + 20.0, pool + 80.0) - step_between(
            s, pool + 270.0, pool + 330.0
        )
        return FALL * (h3.length - s) + up + down - 6.0 * hollow

    def widening(s: F64) -> F64:
        end = h4.length
        return 15.0 + 45.0 * (
            step_between(s, 1000.0, 1200.0) - step_between(s, end - 1100.0, end - 900.0)
        )

    return {
        v.key: v
        for v in (
            made("H1", "a gorge with bends of 80 m radius, fall 8 %", h1,
                 falling(0.08 * h1.length, 0.08), even(10.0), 1.0, 15.0),
            made("H2", "a wide valley with bends of 250 m radius, fall 4 %", h2,
                 falling(0.04 * h2.length, 0.04), even(40.0), 0.4, 25.0, 160.0),
            made("H3", "bends of 150 m radius, between them a rise, a drop and a hollow", h3,
                 rough, even(20.0), 0.7, 20.0),
            made("H4", "a widening with two bends of 120 m radius in it", h4,
                 falling(FALL * h4.length), widening, 0.8, 20.0, 120.0),
        )
    }  # fmt: skip


VALLEYS |= _held_back()
HELD_BACK = ("H1", "H2", "H3", "H4")
NEW = ("R200", "R100", "R50", "WIDE", "SIDE", "BANK", "SILL", "DROP", "POOL")
STRAIGHT = ("A", "B", "C", "D")


def arrivals(
    valley: Valley, place: F64, away: F64, which: NDArray[np.int64], times: F64, cell_m: float
) -> list[float | None]:
    """When the flow reached each station, from the first time in each cell.

    Cells near the line are put in bins of a quarter of a cell along it; a bin is reached when the
    first of its cells is. The flow is at or beyond a place once any place at or beyond it has been
    reached. A station between two bins is read in between. Without bins a station could be read
    from a bank cell of the column before (the fault of `VALLEY_REFERENCE.md`, section 9).
    """
    found: list[float | None] = []
    within = np.abs(away) <= max(valley.near_m, 0.8 * cell_m)
    for reach, station in valley.stations:
        here = within & (which == reach)
        bins = np.floor(place[here] / (0.25 * cell_m) + 1e-6).astype(np.int64)
        kinds, member = np.unique(bins, return_inverse=True)
        s = np.bincount(member, place[here]) / np.bincount(member)
        t = np.full(len(kinds), np.inf)
        np.minimum.at(t, member, np.where(np.isnan(times[here]), np.inf, times[here]))
        beyond = np.minimum.accumulate(t[::-1])[::-1]
        at = int(np.searchsorted(s, station))
        if at == 0 or at >= len(s) or not math.isfinite(beyond[at]):
            found.append(None)
        elif not math.isfinite(beyond[at - 1]):
            found.append(float(beyond[at]))
        else:
            share = (station - s[at - 1]) / (s[at] - s[at - 1])
            found.append(float(beyond[at - 1] + share * (beyond[at] - beyond[at - 1])))
    return found


def stations_text(stations: Sequence[tuple[int, float]]) -> list[str]:
    return [f"{'side' if reach else 'main'} {place:.0f}" for reach, place in stations]


# -- cases with known answers (the plan, section 5) ------------------------------------------------

G = GRAVITY


def rest(key: str, along_m: float = 30.0, across_m: float = 10.0) -> dict[str, float]:
    """C1: a lake in a made-up valley with dry banks. The lower end of the valley is a wall.

    The fall of the valley is taken down to a tenth, so that the lake reaches far up the line: over
    all bends, the widening, the pool and the mouth of the side valley."""
    valley = VALLEYS[key]
    mesh = valley.mesh(along_m, across_m)
    low = np.where(mesh.branch == 0, mesh.along, valley.join_at_m + 0.0 * mesh.along)
    if valley.join_at_m:
        end = mesh.along[mesh.branch == 1].max()
        low = np.where(mesh.branch == 1, valley.join_at_m - (end - mesh.along), low)
    mesh = dataclasses.replace(
        mesh,
        bed=mesh.bed + 0.9 * FALL * low,
        b=np.where(mesh.b == vm.OUTLET, vm.WALL, mesh.b),
    )
    level = float(mesh.bed[mesh.branch == 0].min()) + 25.0
    out = vm.run(mesh, np.maximum(level - mesh.bed, 0.0), t_end=60.0)
    u, v = vm.speeds(out.h, out.hu, out.hv)
    return {
        "steps": float(out.steps),
        "wet_cells": float((out.h > vm.DRY_M).sum()),
        "largest_depth_m": float(out.h.max()),
        "largest_speed_m_s": float(np.hypot(u, v).max()),
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
    }


def deposit(along_m: float = 30.0, across_m: float = 10.0) -> dict[str, float]:
    """C3: a heap in a winding valley, level across it, 4 m deep at most. Along the valley its level
    falls by 0.02 to 0.08. With `mu = 0.2` friction holds it and nothing may move; with `mu = 0.01`
    it must.

    The first heap had sides 4 m high and upright, which no friction of that size holds: the case
    was wrong, not the program, and the heap was drawn again."""
    valley = VALLEYS["R100"]
    mesh = valley.mesh(along_m, across_m)
    place = mesh.along
    deep = 4.0 * step_between(place, 1000.0, 1200.0) * (1.0 - step_between(place, 1600.0, 1800.0))
    heap = np.where(deep > 0.0, np.maximum(FALL * (valley.reaches[0].line.length - place) + deep
                                           - mesh.bed, 0.0), 0.0)  # fmt: skip
    found = {}
    for name, mu in (("held", 0.2), ("not held", 0.01)):
        out = vm.run(mesh, heap, t_end=60.0, mu=mu, xi=XI)
        found[f"{name}: largest change of depth, m"] = float(np.abs(out.h - heap).max())
        found[f"{name}: mass_error"] = out.mass_error
    return found


def _canal(
    lean: float, fall: float, length: float, depth: float, along_m: float, across_m: float
) -> tuple[vm.Mesh, F64]:
    """A straight V and the distance of its cells from the line."""

    def ground(x: F64, y: F64) -> F64:
        return fall * (length - x) + lean * np.abs(y)

    half = math.ceil(1.25 * depth / lean / across_m)
    rows = [across_m * (i + 1) for i in range(half)]
    xs = np.linspace(0.0, length, round(length / along_m) + 1)
    pieces = vm.strips(np.column_stack([xs, np.zeros_like(xs)]), rows, rows)
    mesh = vm.mesh_of(pieces, ground)
    return mesh, np.abs(mesh.y)


def uniform(lean: float, along_m: float, across_m: float) -> dict[str, float]:
    """C4: flow 20 m deep in a V that falls by 5 %, the same all along, after 60 s.

    Each column follows `dV/dt = a - B V^2` (as `uniform_v` in `valley_reference_cases`)."""
    fall, depth, length, t = 0.05, 20.0, 7000.0, 60.0
    mesh, d = _canal(lean, fall, length, depth, along_m, across_m)
    h = np.maximum(depth - lean * d, 0.0)
    cos = 1.0 / math.sqrt(1.0 + fall * fall + lean * lean)
    gain = G * cos * (fall - MU)
    out = vm.run(
        mesh, h, t_end=t, mu=MU, xi=XI, hu0=0.5 * h * np.sqrt(XI * gain / G * h),
        cos=np.full(mesh.cells, cos),
    )  # fmt: skip
    strip = np.abs(mesh.x - 0.5 * length) < 0.5 * along_m + 1e-6
    strip &= mesh.x > 0.5 * length - 0.5 * along_m + 1e-6
    found = float((out.hu[strip] * across_m).sum())
    strips_ = depth * (np.arange(20000) + 0.5) / 20000.0
    drag = G / (XI * strips_)
    speed = np.sqrt(gain / drag) * np.tanh(np.sqrt(gain * drag) * t + math.atanh(0.5))
    exact = 2.0 * float((strips_ * speed).sum()) * (depth / 20000.0) / lean
    return {
        "sides": lean, "along_m": along_m, "across_m": across_m,
        "discharge_over_exact": found / exact, "mass_error": out.mass_error,
    }  # fmt: skip


def dam_break(lean: float, along_m: float, across_m: float, t: float = 60.0) -> dict[str, float]:
    """C5: 20 m behind a dam in a level dry V, no friction, factor 1, after `t` seconds.

    Exact for the section when the wave is long against the width: `c = (4 c0 - x / t) / 5`,
    `c0 = sqrt(g h / 2)`. The front stands at `4 c0 t`, and a depth of 5 % at `3.16 c0 t`."""
    depth, length, x0 = 20.0, 140.0 * t, 50.0 * t
    mesh, d = _canal(lean, 0.0, length, depth, along_m, across_m)
    h = np.where(mesh.x < x0, np.maximum(depth - lean * d, 0.0), 0.0)
    out = vm.run(mesh, h, t_end=t, cos=np.ones(mesh.cells))
    row = (mesh.away > 0.0) & (mesh.away < across_m)
    x, line = mesh.x[row], out.h[row]
    line = np.where(line > 0.0, line + 0.5 * lean * across_m, 0.0)
    order = np.argsort(x)
    x, line = x[order], line[order]
    c0 = math.sqrt(G * depth / 2.0)

    def crossing(mark: float) -> float:
        i = int(np.flatnonzero(line > mark)[-1])
        return float(x[i] + (line[i] - mark) / (line[i] - line[i + 1]) * (x[i + 1] - x[i]))

    def exact(mark: float) -> float:
        return x0 + (4.0 * c0 - 5.0 * math.sqrt(G * mark / 2.0)) * t

    return {
        "sides": lean, "along_m": along_m, "across_m": across_m,
        "upstream_wave_over_exact": (x0 - crossing(0.9 * depth)) / (x0 - exact(0.9 * depth)),
        "place_of_10_percent_depth_over_exact": (crossing(0.1 * depth) - x0)
        / (exact(0.1 * depth) - x0),
        "depth_at_the_dam_over_exact": float(np.interp(x0, x, line)) / (0.64 * depth),
        "mass_error": out.mass_error,
    }  # fmt: skip


def bowl(cells: int, periods: float = 2.0) -> dict[str, float]:
    """C6: Thacker's planar flow in a bowl `z = D (r/a)^2`, on square cells of this program."""
    a, deep, moved, half = 300.0, 10.0, 60.0, 450.0
    omega = math.sqrt(2.0 * G * deep) / a
    xs = np.linspace(-half, half, cells + 1)
    rows = list(half * (np.arange(cells // 2) + 1) / (cells // 2))
    pieces = vm.strips(np.column_stack([xs, np.zeros_like(xs)]), rows, rows)
    mesh = vm.mesh_of(pieces, lambda x, y: deep * (x * x + y * y) / (a * a))

    def depth(x: F64, y: F64, t: float) -> F64:
        cx, cy = moved * math.cos(omega * t), moved * math.sin(omega * t)
        level = deep + deep / (a * a) * (2.0 * (x * cx + y * cy) - moved * moved)
        return np.maximum(level - deep * (x * x + y * y) / (a * a), 0.0)

    t = periods * 2.0 * math.pi / omega
    h0 = mesh.mean(lambda x, y: depth(x, y, 0.0))
    out = vm.run(mesh, h0, t_end=t, hv0=h0 * moved * omega, cos=np.ones(mesh.cells))
    exact = mesh.mean(lambda x, y: depth(x, y, t))
    error = float((np.abs(out.h - exact) * mesh.area).sum() / (exact * mesh.area).sum())
    return {"cells_across": float(cells), "l1_error": error, "mass_error": out.mass_error}


def winding_mesh(across_m: float = 2.5, along_m: float = 15.0) -> dict[str, float]:
    """C7: a straight V, sides 0.6, on a straight mesh and on one that winds by 12 m under it."""
    found = {}
    for name, size in (("straight", 0.0), ("winding", 12.0)):
        x = np.linspace(0.0, 1700.0, round(1700.0 / along_m) + 1)
        line = np.column_stack([x, size * np.sin(2.0 * np.pi * x / 500.0)])
        rows = [across_m * (i + 1) for i in range(round(60.0 / across_m))]
        mesh = vm.mesh_of(
            vm.strips(line, rows, rows), lambda x, y: 0.05 * (1700.0 - x) + 0.6 * np.abs(y)
        )
        start = mesh.mean(
            lambda x, y: np.where((x > 100) & (x < 500), np.maximum(15 - 0.6 * np.abs(y), 0), 0.0)
        )
        out = vm.run(mesh, start, t_end=150.0, mu=MU, xi=XI)
        valley = Valley("t", "", (), (0, 0, 0, 0), ((0, 1500.0),), near_m=20.0)
        at = arrivals(valley, mesh.x, mesh.y, mesh.branch, out.arrival_s[0.02], along_m)[0]
        found[name] = math.nan if at is None else at
    return found | {"ratio": found["winding"] / found["straight"]}


# -- a valley of 100 km, for its cost only (the plan, section 8) -----------------------------------

LONG_M = 100_000.0


def long_line() -> Line:
    """Made up: bends of 120 to 600 m radius, straights between them, and three wide turns."""
    parts: list[tuple[float, float]] = [(4500.0, 0.0)]
    radii, turns, straights = (400.0, 200.0, 600.0, 120.0), (60.0, 85.0, 45.0, 100.0, 70.0), (
        300.0, 700.0, 450.0,
    )  # fmt: skip
    n, done, heading = 0, 4500.0, 0.0
    while done < LONG_M - 2500.0:
        share = done / LONG_M
        aim = 0.9 if share < 0.35 else -0.5 if share < 0.7 else 0.4
        side = 1.0 if n % 2 == 0 else -1.0
        turn = aim + 0.5 * side * math.radians(turns[n % 5]) - heading
        if abs(turn) > 0.05:
            arc = radii[n % 4] * abs(turn)
            parts.append((arc, turn))
            done, heading = done + arc, heading + turn
        parts.append((straights[n % 3], 0.0))
        done += straights[n % 3]
        n += 1
    parts.append((LONG_M - done, 0.0))
    return Line(tuple(parts))


def long_valley(volume_m3: float) -> Valley:
    """4,000 m of fall, steep above and nearly level below; a floor 60 to 120 m wide, sides of 0.58.

    The release stands over 3 km of the line, as deep as its volume asks for."""
    line = long_line()

    def floor(s: F64) -> F64:
        return 4000.0 * (np.exp(-4.0 * s / LONG_M) - math.exp(-4.0)) / (1.0 - math.exp(-4.0))

    section = volume_m3 / 3000.0
    half, lean = 30.0, 0.577
    depth = lean * (-half + math.sqrt(half * half + section / lean))
    return Valley(
        "LONG",
        f"100 km, {volume_m3 / 1e6:g} million m3",
        (
            Reach(
                line,
                floor,
                half=lambda s: 30.0 + 30.0 * step_between(s, 0.3 * LONG_M, 0.7 * LONG_M),
                lean=lambda s: np.full_like(s, lean),
            ),
        ),
        (0, 500.0, 3500.0, depth),
        ((0, 20_000.0),),
        left_m=600.0,
        right_m=600.0,
        t_end=21_600.0,
    )
