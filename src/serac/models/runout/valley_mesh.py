"""A prototype that computes the runout solver's equations on cells that follow the valley.

**Research code that nothing uses. It is NOT r.avaflow and it is not `serac-swe-voellmy`.** It was
written to find out whether cells that are long along a valley and short across it would serve serac
better than square ones. The plan is `reports/runout/VALLEY_MESH_PLAN.md`; what was found is in
`reports/runout/VALLEY_MESH.md`. An AI agent wrote it and no person has reviewed it.

Equations: those of `solver.py` without entrainment, as in the second program (ADR-0050):

    d(h)/dt  + div(h U)   = 0
    d(hU)/dt + div(h U U) = - g k h grad(h + b) - h (mu g k + g |U|^2 / (xi h)) U / |U|

with `k` the cosine of the ground's steepest slope.

**The mesh.** A valley line is a chain of straight pieces. Rows of cells run parallel to it. Two
pieces that follow each other are parted by the line that halves the angle between them. On the
inside of a bend such lines meet: the strip between them ends there in a point, and its two
neighbours touch along a halving line of their own from there on (the "straight skeleton" of the
line). So cells never overlap and leave no hole. Short cells are then joined to a neighbour. A side
valley has a line of its own, and its cells are cut off at the edge of the main valley's.

**The scheme** is the one of the second program for valleys, written
again for a list of edges, so that a cell may have any number of neighbours:

* what crosses an edge leaves one cell and enters the other, so mass is exact on any mesh;
* every edge is in balance by itself when the level is even, so water at rest stays so on any mesh;
* slopes in a cell are taken along the valley and across it, from the neighbours on each side;
* added: a cell at rest stays so while the drive is below the Coulomb friction.

Known limits: one step for all cells, set by the quickest and smallest; a halving line exists
only between pieces that turn by less than a half turn; and where the ground is steep across long
cells, the cell holds one level only. The slopes of the speed are limited in the directions of the
map, so turning the map moves an arrival a little (under 1 %; `VALLEY_MESH.md`, section 10b).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, cast

import numba
import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
I64 = NDArray[np.int64]
Ground = Callable[[F64, F64], F64]

DRY_M = 1e-6
"""A cell with less water than this is dry: it has no speed and no slopes."""
FILM_M = 1e-3
"""Below this depth the speed is a desingularised quotient, not `hU / h`."""
WALL, OUTLET = -1, -2
"""What stands behind an edge that has no second cell."""
BACK, FRONT, RIGHT, LEFT = 0, 1, 2, 3
"""The four sides of a cell: up the valley, down it, and across it."""


def _compiled[F: Callable[..., Any]](function: F) -> F:
    njit: Any = numba.njit
    return cast(F, njit(cache=True, fastmath=False, nogil=True)(function))


# -- the mesh ----------------------------------------------------------------------------------


@dataclass
class _Edge:
    """A straight edge from `p` to `q`; cell `b` lies to the left of it and `a` to the right."""

    p: tuple[float, float]
    q: tuple[float, float]
    a: int
    b: int
    side_a: int
    side_b: int


@dataclass
class Pieces:
    """Cells as they come from the lines, before any are joined."""

    polygons: list[list[tuple[float, float]]] = field(default_factory=list)
    more: dict[int, list[list[tuple[float, float]]]] = field(default_factory=dict)
    """Further parts of a cell that the edge of another mesh has cut in two."""
    along: list[float] = field(default_factory=list)
    """Distance along the line of the middle of the cell's piece."""
    away: list[float] = field(default_factory=list)
    """Distance from the line, to the left positive."""
    tangent: list[tuple[float, float]] = field(default_factory=list)
    branch: list[int] = field(default_factory=list)
    strip: list[int] = field(default_factory=list)
    """Number of the piece of the line."""
    row: list[int] = field(default_factory=list)
    """0, 1, ... to the left and -1, -2, ... to the right."""
    edges: list[_Edge] = field(default_factory=list)
    nominal: list[float] = field(default_factory=list)
    """Area of the cell if the line were straight."""


def _meet(
    p: F64, t: F64, n: F64, a: int, b: int, side: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Where the lines `side * away` beside pieces `a` and `b` meet, as `start + away * rate`."""
    ax, ay, bx, by = float(t[a, 0]), float(t[a, 1]), float(t[b, 0]), float(t[b, 1])
    turn = ax * by - ay * bx
    if abs(turn) < 1e-9:
        # one line, or as good as one: the common end, straight out
        end = p[b] if b == a + 1 else 0.5 * (p[a + 1] + p[b])
        nx, ny = 0.5 * side * float(n[a, 0] + n[b, 0]), 0.5 * side * float(n[a, 1] + n[b, 1])
        return (float(end[0]), float(end[1])), (nx, ny)
    # X . n_a = P_a . n_a + side d, X . n_b = P_b . n_b + side d; n is t turned to the left
    ca, cb = float(p[a] @ n[a]), float(p[b] @ n[b])

    def solve(ra: float, rb: float) -> tuple[float, float]:
        return (ra * bx - rb * ax) / turn, (ra * by - rb * ay) / turn

    return solve(ca, cb), solve(side, side)


def strips(
    line: F64, left: Sequence[float], right: Sequence[float], *, branch: int = 0, start: float = 0.0
) -> Pieces:
    """Cells beside the chain of points `line` `(pieces + 1, 2)`.

    `left` and `right` are the outer edges of the rows, as distances from the line, rising.
    """
    p = np.asarray(line, dtype=np.float64)
    d = np.diff(p, axis=0)
    size = np.hypot(d[:, 0], d[:, 1])
    if (size <= 0.0).any():
        raise ValueError("two points of the line are the same")
    t = d / size[:, None]
    n = np.stack([-t[:, 1], t[:, 0]], axis=1)
    if ((t[1:] * t[:-1]).sum(axis=1) < -0.98).any():
        raise ValueError("the line turns back on itself between two pieces")
    count = len(t)
    middle = start + np.concatenate([[0.0], np.cumsum(size)])
    middle = 0.5 * (middle[1:] + middle[:-1])
    out = Pieces()

    def new_cell(k: int, m: int, side: float, near: float, far: float) -> int:
        out.polygons.append([])
        out.along.append(float(middle[k]))
        out.away.append(side * 0.5 * (near + far))
        out.tangent.append((float(t[k, 0]), float(t[k, 1])))
        out.branch.append(branch)
        out.strip.append(k)
        out.row.append(m if side > 0 else -1 - m)
        out.nominal.append(float(size[k]) * (far - near))
        return len(out.polygons) - 1

    first_row: dict[float, list[int]] = {}
    for side, rows in ((1.0, left), (-1.0, right)):
        levels = [0.0, *[float(r) for r in rows]]
        if any(b <= a for a, b in pairwise(levels)):
            raise ValueError("the edges of the rows must rise")
        live = list(range(count))
        # the corner between two live pieces, as a function of the distance; the ends stand square
        corner: dict[tuple[int, int], tuple[tuple[float, float], tuple[float, float]]] = {}

        def at(
            a: int, b: int, away: float, side: float = side, corner: Any = corner
        ) -> tuple[float, float]:
            if (a, b) not in corner:
                if a < 0:
                    foot, rate = p[0], side * n[0] if b == 0 else side * n[b]
                    if b != 0:
                        foot = p[b]
                    corner[a, b] = (
                        (float(foot[0]), float(foot[1])),
                        (float(rate[0]), float(rate[1])),
                    )
                elif b >= count:
                    foot, rate = p[a + 1], side * n[a]
                    corner[a, b] = (
                        (float(foot[0]), float(foot[1])),
                        (float(rate[0]), float(rate[1])),
                    )
                else:
                    corner[a, b] = _meet(p, t, n, a, b, side)
            (x0, y0), (rx, ry) = corner[a, b]
            return x0 + away * rx, y0 + away * ry

        def room(i: int, away: float, live: list[int] = live, at: Any = at) -> tuple[float, float]:
            """Length of live piece `i` at this distance, and how fast it grows with distance."""
            k = live[i]
            before = live[i - 1] if i > 0 else -1
            after = live[i + 1] if i + 1 < len(live) else count
            lo, hi = at(before, k, away), at(k, after, away)
            lo1, hi1 = at(before, k, away + 1.0), at(k, after, away + 1.0)
            tx, ty = float(t[k, 0]), float(t[k, 1])
            long = (hi[0] - lo[0]) * tx + (hi[1] - lo[1]) * ty
            long1 = (hi1[0] - lo1[0]) * tx + (hi1[1] - lo1[1]) * ty
            return long, long1 - long

        below: dict[int, int] = {}
        for m, (near, far) in enumerate(pairwise(levels)):
            cell = {k: new_cell(k, m, side, near, far) for k in live}
            rights: dict[int, list[tuple[float, float]]] = {k: [] for k in live}
            lefts: dict[int, list[tuple[float, float]]] = {k: [] for k in live}
            opened: dict[tuple[int, int], tuple[float, float]] = {}
            pairs = [(-1, live[0]), *pairwise(live), (live[-1], count)]
            for a, b in pairs:
                spot = at(a, b, near)
                opened[a, b] = spot
                if a >= 0:
                    rights[a].append(spot)
                if b < count:
                    lefts[b].append(spot)
            for i, k in enumerate(live):  # the edge towards the line
                before = live[i - 1] if i > 0 else -1
                after = live[i + 1] if i + 1 < len(live) else count
                lo, hi = opened[before, k], opened[k, after]
                if m == 0:
                    first_row.setdefault(side, [-1] * count)[k] = cell[k]
                elif side > 0:
                    out.edges.append(_Edge(lo, hi, below[k], cell[k], LEFT, RIGHT))
                else:
                    out.edges.append(_Edge(lo, hi, cell[k], below[k], LEFT, RIGHT))

            def close(
                a: int, b: int, spot: tuple[float, float], side: float = side,
                opened: Any = opened, cell: Any = cell,
            ) -> None:  # fmt: skip
                """Write down the edge between pieces `a` and `b` that began lower and ends here."""
                begin = opened.pop((a, b))
                ends = (begin, spot) if side < 0 else (spot, begin)
                # drawn from left to right, so that the cell down the valley is `b` (see `_Edge`)
                if a < 0:
                    out.edges.append(_Edge(ends[1], ends[0], cell[b], WALL, BACK, FRONT))
                elif b >= count:
                    out.edges.append(_Edge(ends[0], ends[1], cell[a], OUTLET, FRONT, BACK))
                else:
                    out.edges.append(_Edge(ends[0], ends[1], cell[a], cell[b], FRONT, BACK))

            here = near
            while len(live) > 2:
                gone, spot_at = -1, far
                for i in range(len(live)):
                    long, grows = room(i, here)
                    if grows < -1e-12:
                        ends_at = here + max(long, 0.0) / -grows
                        if ends_at < spot_at:
                            gone, spot_at = i, ends_at
                if gone < 0:
                    break
                if gone in (0, len(live) - 1):
                    raise ValueError("a bend runs into the end of the line: begin it further off")
                here = spot_at
                k, before, after = live[gone], live[gone - 1], live[gone + 1]
                spot = at(before, k, here)
                close(before, k, spot)
                close(k, after, spot)
                lefts[k].append(spot)
                rights[before].append(spot)
                lefts[after].append(spot)
                del live[gone]
                opened[before, after] = spot
            for i, k in enumerate(live):
                before = live[i - 1] if i > 0 else -1
                after = live[i + 1] if i + 1 < len(live) else count
                rights[k].append(at(k, after, far))
                lefts[k].append(at(before, k, far))
            for a, b in [(-1, live[0]), *pairwise(live), (live[-1], count)]:
                close(a, b, at(a, b, far))
            for k, c in cell.items():
                ring = rights[k] + lefts[k][::-1]
                out.polygons[c] = ring if side > 0 else ring[::-1]
            below = cell
        for i, k in enumerate(live):  # the outer side of the mesh is a wall
            before = live[i - 1] if i > 0 else -1
            after = live[i + 1] if i + 1 < len(live) else count
            lo, hi = at(before, k, levels[-1]), at(k, after, levels[-1])
            if side > 0:
                out.edges.append(_Edge(lo, hi, below[k], WALL, LEFT, RIGHT))
            else:
                out.edges.append(_Edge(hi, lo, below[k], WALL, RIGHT, LEFT))
    for k in range(count):  # the line itself
        lo, hi = (float(p[k, 0]), float(p[k, 1])), (float(p[k + 1, 0]), float(p[k + 1, 1]))
        out.edges.append(_Edge(lo, hi, first_row[-1.0][k], first_row[1.0][k], LEFT, RIGHT))
    _covered_once(out.polygons)
    return out


def _covered_once(polygons: Sequence[Sequence[tuple[float, float]]]) -> None:
    """Refuse a mesh that covers ground twice, as one does where the valley loops back."""
    import shapely

    total, shapes = 0.0, []
    for ring in polygons:
        q = np.asarray(ring, dtype=np.float64)
        q = q - q[0]
        x, y = q[:, 0], q[:, 1]
        total += 0.5 * float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())
        shapes.append(shapely.Polygon(ring))
    ground = float(shapely.union_all(shapely.make_valid(np.asarray(shapes, dtype=object))).area)
    if abs(total - ground) > 1e-6 * ground:
        raise ValueError(
            f"the mesh has {total:.0f} m2 of cells on {ground:.0f} m2 of ground: the valley comes "
            "back on itself, or a bend is too sharp for the width of the mesh"
        )


def join_side_valley(main: Pieces, side: Pieces) -> Pieces:
    """The cells of `side`, cut off at the edge of `main`, joined to it edge by edge.

    `side` must end inside `main`. What of it lies within the cells of `main` is taken away.
    """
    import shapely
    from shapely.geometry import LineString, MultiPolygon, Polygon
    from shapely.geometry.polygon import orient

    shapes = [Polygon(ring) for ring in main.polygons]
    whole = shapely.union_all([shape.buffer(1e-7, join_style="mitre") for shape in shapes])
    out = Pieces(
        polygons=list(main.polygons),
        more=dict(main.more),
        along=list(main.along),
        away=list(main.away),
        tangent=list(main.tangent),
        branch=list(main.branch),
        strip=list(main.strip),
        row=list(main.row),
        edges=[],
        nominal=list(main.nominal),
    )
    number: dict[int, int] = {}
    border: list[tuple[tuple[float, float], tuple[float, float], int]] = []
    for c, ring in enumerate(side.polygons):
        rest = Polygon(ring).difference(whole)
        parts = [orient(g) for g in getattr(rest, "geoms", [rest]) if g.area > 1e-4]
        if not parts:
            continue
        number[c] = len(out.polygons)
        rings = [[(float(x), float(y)) for x, y in g.exterior.coords[:-1]] for g in parts]
        out.polygons.append(rings[0])
        if len(rings) > 1:
            out.more[number[c]] = rings[1:]
        for name in ("along", "away", "tangent", "branch", "strip", "row", "nominal"):
            getattr(out, name).append(getattr(side, name)[c])
        if MultiPolygon(parts).area < Polygon(ring).area - 1e-3:
            border += [(r[i], r[(i + 1) % len(r)], number[c]) for r in rings for i in range(len(r))]
    for e in side.edges:
        a, b = number.get(e.a, WALL), number.get(e.b, WALL) if e.b >= 0 else e.b
        if a == WALL and b < 0:
            continue
        rest = LineString([e.p, e.q]).difference(whole)
        for part in getattr(rest, "geoms", [rest]):
            if part.length < 1e-6:
                continue
            ends = [(float(x), float(y)) for x, y in (part.coords[0], part.coords[-1])]
            if a == WALL:  # of that cell next to nothing was left: a wall for the other one
                out.edges.append(_Edge(ends[1], ends[0], b, WALL, e.side_b, e.side_a))
                continue
            out.edges.append(_Edge(ends[0], ends[1], a, b, e.side_a, e.side_b))
    for e in main.edges:
        if e.b != WALL:
            out.edges.append(e)
            continue
        px, py, qx, qy = *e.p, *e.q
        long = math.hypot(qx - px, qy - py)
        tx, ty = (qx - px) / long, (qy - py) / long
        taken: list[tuple[float, float, int]] = []
        for u, v, c in border:
            su, sv = (u[0] - px) * tx + (u[1] - py) * ty, (v[0] - px) * tx + (v[1] - py) * ty
            du, dv = (u[1] - py) * tx - (u[0] - px) * ty, (v[1] - py) * tx - (v[0] - px) * ty
            lo, hi = max(min(su, sv), 0.0), min(max(su, sv), long)
            if max(abs(du), abs(dv)) < 1e-5 and hi - lo > 1e-5:
                taken.append((lo, hi, c))
        taken.sort()
        done = 0.0
        for lo, hi, c in taken:
            lo = max(lo, done)
            if hi <= lo:
                continue
            if lo - done > 1e-5:
                out.edges.append(
                    _Edge(
                        (px + done * tx, py + done * ty), (px + lo * tx, py + lo * ty),
                        e.a, WALL, e.side_a, e.side_b,
                    )
                )  # fmt: skip
            out.edges.append(
                _Edge(
                    (px + lo * tx, py + lo * ty), (px + hi * tx, py + hi * ty),
                    e.a, c, e.side_a, FRONT,
                )
            )  # fmt: skip
            done = hi
        if long - done > 1e-5:
            out.edges.append(
                _Edge((px + done * tx, py + done * ty), e.q, e.a, WALL, e.side_a, e.side_b)
            )
    return out


@dataclass(frozen=True)
class Mesh:
    """Cells and edges. An edge goes from cell `a` to cell `b`; `b < 0` is a wall or an outlet."""

    x: F64
    y: F64
    area: F64
    bed: F64
    """Mean height of the ground in the cell."""
    cos_ground: F64
    """`1 / sqrt(1 + |grad b|^2)`, the gradient by the theorem of Gauss over the cell's edges."""
    along: F64
    away: F64
    branch: I64
    block: I64
    """Rising number of the strip; cells stand in this order."""
    atoms: I64
    """How many pieces were joined into the cell."""
    a: I64
    b: I64
    normal: F64
    """`(edges, 3)`: unit normal from `a` to `b`, and the length."""
    sides: I64
    """`(edges, 2)`: which side of `a` and of `b` the edge is on."""
    arm: F64
    """`(edges, 5)`: middle of the edge seen from `a` and from `b` (along, across), and the way
    from centre to centre through it."""
    spin: F64
    """`(cells, 2)`: direction of the valley."""
    span: I64
    """`(blocks + 1)`: the first cell of every block."""
    edge_span: I64
    """`(blocks + 1)`: the first edge of every block; an edge stands with its lower block."""
    reach: int
    """The most blocks that an edge within one valley reaches over."""
    forked: bool
    """A side valley is joined on: its blocks stand far from those that they touch."""
    outer: NDArray[np.bool_]
    """Cells at a side of the mesh, where a wall stands that the valley does not have."""
    points: F64
    """`(atoms, 7, 2)`: places at which the ground was read, with their weights in `weights`."""
    weights: F64
    owner: I64
    """The cell of each atom."""

    @property
    def cells(self) -> int:
        return len(self.x)

    def mean(self, of: Ground) -> F64:
        """Mean over each cell of a function of the map."""
        values = of(self.points[..., 0], self.points[..., 1]) * self.weights
        total: F64 = np.bincount(self.owner, values.sum(axis=1), minlength=self.cells)
        return total / self.area


def _spread(rings: list[list[tuple[float, float]]]) -> tuple[float, float, float, F64, F64]:
    """Area, centre and 16 places with weights (area) of a cell of one or more rings."""
    area = cx = cy = 0.0
    fans: list[tuple[float, float, float]] = []
    for ring in rings:
        x0, y0 = ring[0]
        for (x1, y1), (x2, y2) in pairwise(ring[1:]):
            part = 0.5 * ((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0))
            area += part
            cx += part * (x0 + x1 + x2) / 3.0
            cy += part * (y0 + y1 + y2) / 3.0
            # the three-point rule, exact for squares
            for a, b, c in ((4, 1, 1), (1, 4, 1), (1, 1, 4)):
                fans.append(
                    ((a * x0 + b * x1 + c * x2) / 6, (a * y0 + b * y1 + c * y2) / 6, part / 3.0)
                )
    table = np.asarray(fans)
    return area, cx / area, cy / area, table[:, :2], table[:, 2]


def mesh_of(pieces: Pieces, ground: Ground, *, join: I64 | None = None, least: float = 0.5) -> Mesh:
    """Numbers for the scheme from cells as shapes.

    `join` gives every cell a label; cells with one label become one. After that every cell
    smaller than `least` of its area on a straight line is joined to the neighbour up or down the
    valley with which it shares the longest edge.
    """
    count = len(pieces.polygons)
    spreads = [_spread([ring, *pieces.more.get(c, [])]) for c, ring in enumerate(pieces.polygons)]
    area = np.asarray([s[0] for s in spreads])
    if not (area > 0.0).all():
        raise ValueError("a cell has no area, or its corners run the wrong way")
    most = max(len(s[4]) for s in spreads)
    points, weights = np.zeros((count, most, 2)), np.zeros((count, most))
    for c, s in enumerate(spreads):
        points[c, : len(s[4])], points[c, len(s[4]) :] = s[3], s[3][0]
        weights[c, : len(s[4])] = s[4]
    centre = np.asarray([[s[1], s[2]] for s in spreads])
    branch, strip = np.asarray(pieces.branch), np.asarray(pieces.strip)
    nominal = np.asarray(pieces.nominal)

    label = np.arange(count) if join is None else np.unique(join, return_inverse=True)[1]
    label = np.asarray(label, dtype=np.int64).copy()
    touching = [
        (e.a, e.b, math.hypot(e.q[0] - e.p[0], e.q[1] - e.p[1]), e.side_a in (BACK, FRONT))
        for e in pieces.edges
        if e.b >= 0
    ]
    for _ in range(50):
        size = np.bincount(label, area)
        usual = np.bincount(label, nominal)
        parts = np.bincount(label)
        small = size < least * usual / np.maximum(parts, 1)
        if not small.any():
            break
        shared: dict[int, dict[int, float]] = {}
        for a, b, long, up_or_down in touching:
            la, lb = int(label[a]), int(label[b])
            if la == lb:
                continue
            worth = long if up_or_down else 1e-6 * long
            for me, other in ((la, lb), (lb, la)):
                if small[me]:
                    shared.setdefault(me, {}).setdefault(other, 0.0)
                    shared[me][other] += worth
        moved: set[int] = set()
        for me in sorted(shared, key=lambda c: float(size[c])):
            other = max(shared[me], key=lambda c: shared[me][c])
            if me in moved or other in moved:
                continue
            label[label == me] = other
            moved |= {me, other}
        if not moved:
            break
        label = np.unique(label, return_inverse=True)[1]
    label = np.unique(label, return_inverse=True)[1]
    cells = int(label.max()) + 1

    # cells in the order of their blocks: all of the first branch, then the next
    step = np.zeros(int(branch.max()) + 2, dtype=np.int64)
    for br in range(int(branch.max()) + 1):
        step[br + 1] = step[br] + int(strip[branch == br].max()) + 1
    atom_block = step[branch] + strip
    block = np.full(cells, np.iinfo(np.int64).max)
    np.minimum.at(block, label, atom_block)
    row = np.full(cells, np.iinfo(np.int64).max)
    np.minimum.at(row, label, np.asarray(pieces.row, dtype=np.int64))
    order = np.lexsort((row, block))
    place = np.empty(cells, dtype=np.int64)
    place[order] = np.arange(cells)
    label, block = place[label], block[order]

    total = np.bincount(label, area)

    def by_area(values: F64) -> F64:
        found: F64 = np.bincount(label, values * area) / total
        return found

    x, y = by_area(centre[:, 0]), by_area(centre[:, 1])
    spin = np.stack(
        [by_area(np.asarray(pieces.tangent)[:, 0]), by_area(np.asarray(pieces.tangent)[:, 1])], 1
    )
    spin /= np.hypot(spin[:, 0], spin[:, 1])[:, None]
    heights = ground(points[..., 0], points[..., 1])
    bed = np.bincount(label, (heights * weights).sum(axis=1)) / total

    # edges: those between the same two cells on the same sides become one
    ends = np.asarray([[*e.p, *e.q] for e in pieces.edges])
    mids = 0.5 * (ends[:, :2] + ends[:, 2:])
    mean_height = (
        ground(ends[:, 0], ends[:, 1]) + 4.0 * ground(mids[:, 0], mids[:, 1])
        + ground(ends[:, 2], ends[:, 3])
    ) / 6.0  # fmt: skip
    merged: dict[tuple[int, int, int, int], list[float]] = {}
    slope = np.zeros((cells, 2))
    for i, e in enumerate(pieces.edges):
        a, b = int(label[e.a]), int(label[e.b]) if e.b >= 0 else e.b
        if a == b:
            continue
        sa, sb = e.side_a, e.side_b
        if 0 <= b < a:
            a, b, sa, sb, turn = b, a, sb, sa, -1.0
        else:
            turn = 1.0
        # from p to q the cell b lies to the left: the normal is the direction turned to the left
        nx, ny = -turn * (e.q[1] - e.p[1]), turn * (e.q[0] - e.p[0])
        long = math.hypot(nx, ny)
        slope[a] += mean_height[i] * np.array([nx, ny])
        if b >= 0:
            slope[b] -= mean_height[i] * np.array([nx, ny])
        got = merged.setdefault((a, b, sa, sb), [0.0, 0.0, 0.0, 0.0, 0.0])
        for n, value in enumerate((nx, ny, long, long * mids[i, 0], long * mids[i, 1])):
            got[n] += value
    slope /= total[:, None]
    keys = sorted(
        merged, key=lambda k: (min(block[k[0]], block[k[1]] if k[1] >= 0 else block[k[0]]), k)
    )
    keys = [k for k in keys if math.hypot(merged[k][0], merged[k][1]) > 1e-9]
    a_ = np.asarray([k[0] for k in keys], dtype=np.int64)
    b_ = np.asarray([k[1] for k in keys], dtype=np.int64)
    sides = np.asarray([[k[2], k[3]] for k in keys], dtype=np.int64)
    table = np.asarray([merged[k] for k in keys])
    size_ = np.hypot(table[:, 0], table[:, 1])
    normal = np.stack([table[:, 0] / size_, table[:, 1] / size_, size_], axis=1)
    middle = table[:, 3:5] / table[:, 2:3]
    arm = np.zeros((len(keys), 5))
    for n, cell in ((0, a_), (2, np.where(b_ >= 0, b_, a_))):
        dx, dy = middle[:, 0] - x[cell], middle[:, 1] - y[cell]
        arm[:, n] = dx * spin[cell, 0] + dy * spin[cell, 1]
        arm[:, n + 1] = -dx * spin[cell, 1] + dy * spin[cell, 0]
        arm[:, 4] += np.hypot(dx, dy)
    blocks = int(step[-1])
    low = np.minimum(block[a_], np.where(b_ >= 0, block[np.maximum(b_, 0)], block[a_]))
    high = np.maximum(block[a_], np.where(b_ >= 0, block[np.maximum(b_, 0)], block[a_]))
    of_branch = np.asarray(np.searchsorted(step, block, side="right") - 1, dtype=np.int64)
    within = (b_ < 0) | (of_branch[a_] == of_branch[np.maximum(b_, 0)])
    outer = np.zeros(cells, dtype=bool)
    at_side = (b_ == WALL) & (sides[:, 0] >= RIGHT)
    outer[a_[at_side]] = True
    return Mesh(
        x=x,
        y=y,
        area=total,
        bed=bed,
        cos_ground=1.0 / np.sqrt(1.0 + slope[:, 0] ** 2 + slope[:, 1] ** 2),
        along=by_area(np.asarray(pieces.along)),
        away=by_area(np.asarray(pieces.away)),
        branch=of_branch,
        block=block,
        atoms=np.bincount(label).astype(np.int64),
        a=a_,
        b=b_,
        normal=normal,
        sides=sides,
        arm=arm,
        spin=spin,
        span=np.searchsorted(block, np.arange(blocks + 1)).astype(np.int64),
        edge_span=np.searchsorted(low, np.arange(blocks + 1)).astype(np.int64),
        reach=int((high - low)[within].max()),
        forked=bool((~within).any()),
        outer=outer,
        points=points,
        weights=weights,
        owner=label,
    )


# -- the scheme --------------------------------------------------------------------------------


@_compiled
def _limited(behind: float, ahead: float, sharp: float) -> float:
    """The minmod of the mean and `sharp` times each of two one-sided slopes."""
    if behind * ahead <= 0.0:
        return 0.0
    size = min(sharp * abs(behind), sharp * abs(ahead), 0.5 * abs(behind + ahead))
    return size if behind > 0.0 else -size


@_compiled
def _flux(
    hl: float, unl: float, utl: float, hr: float, unr: float, utr: float, g: float
) -> tuple[float, float, float]:
    """HLL for mass and the momentum through the edge; momentum along it goes with the mass."""
    if hl <= 0.0 and hr <= 0.0:
        return 0.0, 0.0, 0.0
    cl, cr = math.sqrt(g * hl), math.sqrt(g * hr)
    if hr <= 0.0:
        slow, fast = unl - cl, unl + 2.0 * cl
    elif hl <= 0.0:
        slow, fast = unr - 2.0 * cr, unr + cr
    else:
        slow, fast = min(unl - cl, unr - cr), max(unl + cl, unr + cr)
    mass_l, mass_r = hl * unl, hr * unr
    push_l = mass_l * unl + 0.5 * g * hl * hl
    push_r = mass_r * unr + 0.5 * g * hr * hr
    if slow >= 0.0:
        mass, push = mass_l, push_l
    elif fast <= 0.0:
        mass, push = mass_r, push_r
    else:
        span = fast - slow
        mass = (fast * mass_l - slow * mass_r + slow * fast * (hr - hl)) / span
        push = (fast * push_l - slow * push_r + slow * fast * (mass_r - mass_l)) / span
    return mass, push, mass * (utl if mass >= 0.0 else utr)


@_compiled
def _rates(
    q: F64, bed: F64, area: F64, cos: F64, spin: F64, a: I64, b: I64, normal: F64, sides: I64,
    arm: F64, mu: float, sharp: float, c0: int, c1: int, e0: int, e1: int,
    near: NDArray[np.bool_], held: NDArray[np.bool_], state: F64, lean: F64, slope: F64, flow: F64,
    out: F64,
) -> float:  # fmt: skip
    """Rates of depth and momentum of the cells `c0 <= c < c1` into `out`; returns the outflow.

    Each cell takes from an edge `own = push - g k h*^2 / 2` and
    `lean = g k (h_f + h)(w_f - w) / 2`, `h_f` and `w_f` its own depth and level at the edge: both
    are nothing when the level is even.

    A cell at rest whose drive is no more than the Coulomb friction can bear is held. Nothing
    crosses an edge between two held cells, or between a held and a dry one: the flux of HLL would
    let a step in depth seep away though nothing moves.
    """
    g = GRAVITY
    for c in range(c0, c1):
        if not near[c]:
            continue
        depth = q[c, 0]
        state[c, 0], state[c, 1] = depth, bed[c] + depth
        out[c, 0], out[c, 1], out[c, 2] = 0.0, 0.0, 0.0
        if depth > DRY_M:
            d4 = depth**4
            scale = math.sqrt(2.0) * depth / math.sqrt(d4 + max(d4, FILM_M**4))
            state[c, 2], state[c, 3] = scale * q[c, 1], scale * q[c, 2]
        else:
            state[c, 2], state[c, 3] = 0.0, 0.0
        for s in range(4):
            for n in range(6):
                lean[c, s, n] = 0.0
    # differences to the neighbours on each of the four sides, weighted by the length of the edge
    for e in range(e0, e1):
        i, j = a[e], b[e]
        if j < 0 or not (near[i] and near[j]):
            continue
        wet_i, wet_j = q[i, 0] > DRY_M, q[j, 0] > DRY_M
        if not wet_i and not wet_j:
            continue
        weight = normal[e, 2]
        per = weight / arm[e, 4]
        dh, dw = (state[j, 0] - state[i, 0]) * per, (state[j, 1] - state[i, 1]) * per
        du, dv = (state[j, 2] - state[i, 2]) * per, (state[j, 3] - state[i, 3]) * per
        for cell, side, sign in ((i, sides[e, 0], 1.0), (j, sides[e, 1], -1.0)):
            if side in (BACK, RIGHT):
                sign = -sign
            lean[cell, side, 0] += weight
            lean[cell, side, 1] += sign * dh
            lean[cell, side, 2] += sign * dw
            if wet_i and wet_j:
                lean[cell, side, 3] += weight
                lean[cell, side, 4] += sign * du
                lean[cell, side, 5] += sign * dv
    for c in range(c0, c1):
        if not near[c]:
            continue
        for s in range(2):
            for n in range(4):
                slope[c, s, n] = 0.0
            lo, hi = 2 * s, 2 * s + 1
            if q[c, 0] <= DRY_M:
                continue
            if lean[c, lo, 0] > 0.0 and lean[c, hi, 0] > 0.0:
                for n in range(2):
                    slope[c, s, n] = _limited(
                        lean[c, lo, 1 + n] / lean[c, lo, 0], lean[c, hi, 1 + n] / lean[c, hi, 0],
                        sharp,
                    )  # fmt: skip
            if lean[c, lo, 3] > 0.0 and lean[c, hi, 3] > 0.0:
                for n in range(2):
                    slope[c, s, 2 + n] = _limited(
                        lean[c, lo, 4 + n] / lean[c, lo, 3], lean[c, hi, 4 + n] / lean[c, hi, 3],
                        sharp,
                    )  # fmt: skip
    outflow = 0.0
    for e in range(e0, e1):
        i, j = a[e], b[e]
        flow[e] = 0.0
        if not near[i] or (j >= 0 and not near[j]):
            continue
        if q[i, 0] <= DRY_M and (j < 0 or q[j, 0] <= DRY_M):
            continue
        nx, ny, long = normal[e, 0], normal[e, 1], normal[e, 2]
        da, db = arm[e, 0], arm[e, 1]
        hl = max(0.0, state[i, 0] + slope[i, 0, 0] * da + slope[i, 1, 0] * db)
        wl = state[i, 1] + slope[i, 0, 1] * da + slope[i, 1, 1] * db
        ul = state[i, 2] + slope[i, 0, 2] * da + slope[i, 1, 2] * db
        vl = state[i, 3] + slope[i, 0, 3] * da + slope[i, 1, 3] * db
        unl, utl = ul * nx + vl * ny, vl * nx - ul * ny
        if j >= 0:
            da, db = arm[e, 2], arm[e, 3]
            hr = max(0.0, state[j, 0] + slope[j, 0, 0] * da + slope[j, 1, 0] * db)
            wr = state[j, 1] + slope[j, 0, 1] * da + slope[j, 1, 1] * db
            ur = state[j, 2] + slope[j, 0, 2] * da + slope[j, 1, 2] * db
            vr = state[j, 3] + slope[j, 0, 3] * da + slope[j, 1, 3] * db
            unr, utr = ur * nx + vr * ny, vr * nx - ur * ny
            gf = 0.5 * g * (cos[i] + cos[j])
        else:
            hr, wr, unr, utr = hl, wl, -unl if j == WALL else unl, utl
            gf = g * cos[i]
        top = max(wl - hl, wr - hr)
        cut_l, cut_r = max(0.0, wl - top), max(0.0, wr - top)
        mass, push, slide = _flux(cut_l, unl, utl, cut_r, unr, utr, gf)
        own = push - 0.5 * gf * cut_l * cut_l
        own += 0.5 * g * cos[i] * (hl + state[i, 0]) * (wl - state[i, 1])
        flow[e] = long * mass
        out[i, 1] -= long * (own * nx - slide * ny)
        out[i, 2] -= long * (own * ny + slide * nx)
        if j >= 0:
            own = push - 0.5 * gf * cut_r * cut_r
            own += 0.5 * g * cos[j] * (hr + state[j, 0]) * (wr - state[j, 1])
            out[j, 1] += long * (own * nx - slide * ny)
            out[j, 2] += long * (own * ny + slide * nx)
    for c in range(c0, c1):
        if not near[c]:
            continue
        out[c, 1] /= area[c]
        out[c, 2] /= area[c]
        held[c] = False
        if mu > 0.0 and q[c, 1] == 0.0 and q[c, 2] == 0.0:
            if q[c, 0] <= DRY_M:
                held[c] = True  # for the edges only: what a moving neighbour hands over is kept
            elif math.hypot(out[c, 1], out[c, 2]) <= mu * g * cos[c] * q[c, 0]:
                held[c] = True
                out[c, 1], out[c, 2] = 0.0, 0.0
    for e in range(e0, e1):
        i, j = a[e], b[e]
        if flow[e] == 0.0 or (held[i] and (j < 0 or held[j])):
            continue
        out[i, 0] -= flow[e] / area[i]
        if j >= 0:
            out[j, 0] += flow[e] / area[j]
        else:
            outflow += flow[e]
    return outflow


@_compiled
def _rub(q: F64, cos: F64, mu: float, xi: float, dt: float, c0: int, c1: int) -> None:
    """Voellmy friction over `dt` by the exact solution of `dV/dt = -(A + B V^2)`."""
    for c in range(c0, c1):
        depth = q[c, 0]
        if depth <= DRY_M:
            q[c, 1], q[c, 2] = 0.0, 0.0
            continue
        speed = math.hypot(q[c, 1], q[c, 2]) / depth
        if speed <= 0.0:
            continue
        hold = mu * GRAVITY * cos[c]
        drag = GRAVITY / (xi * depth) if math.isfinite(xi) else 0.0
        if hold > 0.0 and drag > 0.0:
            angle = math.atan(speed * math.sqrt(drag / hold)) - math.sqrt(hold * drag) * dt
            after = math.sqrt(hold / drag) * math.tan(angle) if angle > 0.0 else 0.0
        elif drag > 0.0:
            after = speed / (1.0 + drag * speed * dt)
        else:
            after = max(0.0, speed - hold * dt)
        q[c, 1] *= after / speed
        q[c, 2] *= after / speed


@_compiled
def _advance(
    q: F64, bed: F64, area: F64, cos: F64, spin: F64, a: I64, b: I64, normal: F64, sides: I64,
    arm: F64, block: I64, span: I64, edge_span: I64, reach: int, forked: bool, mu: float, xi: float,
    cfl: float, sharp: float, t: float, t_stop: float, marks: F64, arrival: F64, peak: F64,
    state: F64, lean: F64, slope: F64, rate: F64, first: F64, q1: F64, limit: F64,
    near: NDArray[np.bool_], mark: NDArray[np.bool_], held: NDArray[np.bool_], flow: F64,
    counts: F64, window: I64,
) -> float:  # fmt: skip
    """Steps until `t_stop`. `counts`: steps, wet cells times steps, let out, clipped."""
    blocks = len(span) - 1
    g = GRAVITY
    while t < t_stop:
        # the cells to work on: the wet ones and two cells to each side, however far those reach
        margin = 2 * max(reach, 1) + 1
        lo, hi = max(window[0] - margin, 0), min(window[1] + margin, blocks)
        if forked:
            lo, hi = 0, blocks
        c0, c1, e0, e1 = span[lo], span[hi], edge_span[lo], edge_span[hi]
        if lo > 0:
            e0 = edge_span[max(lo - max(reach, 1), 0)]
        for c in range(c0, c1):
            near[c], mark[c], limit[c] = False, q[c, 0] > DRY_M, 0.0
        for _ in range(2):  # the wet cells and two rings around them
            for e in range(e0, e1):
                i, j = a[e], b[e]
                if j < 0 or i < c0 or j >= c1:
                    continue
                if mark[i] or mark[j]:
                    near[i], near[j] = True, True
            for c in range(c0, c1):
                mark[c] = mark[c] or near[c]
        for c in range(c0, c1):
            near[c] = mark[c]
        fastest = 0.0
        for e in range(e0, e1):
            i, j = a[e], b[e]
            if i < c0 or i >= c1 or j >= c1:
                continue
            for c in (i, j):
                if c < 0 or q[c, 0] <= DRY_M:
                    continue
                depth = q[c, 0]
                d4 = depth**4
                scale = math.sqrt(2.0) * depth / math.sqrt(d4 + max(d4, FILM_M**4))
                through = abs(scale * (q[c, 1] * normal[e, 0] + q[c, 2] * normal[e, 1]))
                limit[c] += 0.5 * normal[e, 2] * (through + math.sqrt(g * depth)) / area[c]
        wet = 0
        for c in range(c0, c1):
            if q[c, 0] > DRY_M:
                wet += 1
                fastest = max(fastest, limit[c])
        if fastest <= 0.0:
            return t_stop
        dt = min(cfl / fastest, t_stop - t)
        _rub(q, cos, mu, xi, 0.5 * dt, c0, c1)
        out0 = _rates(
            q, bed, area, cos, spin, a, b, normal, sides, arm, mu, sharp, c0, c1, e0, e1, near,
            held, state, lean, slope, flow, first,
        )  # fmt: skip
        for c in range(c0, c1):
            if not near[c]:
                q1[c, 0], q1[c, 1], q1[c, 2] = q[c, 0], q[c, 1], q[c, 2]
                continue
            for n in range(3):
                q1[c, n] = q[c, n] + dt * first[c, n]
            if q1[c, 0] < 0.0:
                counts[3] -= q1[c, 0] * area[c]
                q1[c, 0] = 0.0
            if q1[c, 0] <= DRY_M:
                q1[c, 1], q1[c, 2] = 0.0, 0.0
        out1 = _rates(
            q1, bed, area, cos, spin, a, b, normal, sides, arm, mu, sharp, c0, c1, e0, e1, near,
            held, state, lean, slope, flow, rate,
        )  # fmt: skip
        for c in range(c0, c1):
            if not near[c]:
                continue
            for n in range(3):
                q[c, n] += 0.5 * dt * (first[c, n] + rate[c, n])
            if q[c, 0] < 0.0:
                counts[3] -= q[c, 0] * area[c]
                q[c, 0] = 0.0
            if q[c, 0] <= DRY_M:
                q[c, 1], q[c, 2] = 0.0, 0.0
        _rub(q, cos, mu, xi, 0.5 * dt, c0, c1)
        t += dt
        counts[0] += 1.0
        counts[1] += wet
        counts[2] += 0.5 * dt * (out0 + out1)
        for c in range(c0, c1):
            depth = q[c, 0]
            if depth > peak[c]:
                peak[c] = depth
                for m in range(len(marks)):
                    if depth > marks[m] and math.isnan(arrival[m, c]):
                        arrival[m, c] = t
            if depth > DRY_M:
                window[0], window[1] = min(window[0], block[c]), max(window[1], block[c] + 1)
    return t


@dataclass
class Outcome:
    """What a run ends with."""

    time_s: float
    h: F64
    hu: F64
    hv: F64
    arrival_s: dict[float, F64]
    """First time the depth passed each mark, by cell; NaN where it never did."""
    peak_depth: F64
    steps: int
    cell_steps: float
    """Wet cells, added up over the steps."""
    volume_start_m3: float
    volume_end_m3: float
    volume_out_m3: float
    volume_clipped_m3: float
    """Water made up by setting a negative depth to zero. Anything but zero is a fault."""
    touched_a_side: bool
    """Water reached a side of the mesh, where a wall stands that the valley does not have."""

    @property
    def mass_error(self) -> float:
        return (self.volume_end_m3 + self.volume_out_m3 - self.volume_start_m3) / max(
            self.volume_start_m3, 1e-300
        )


def run(
    mesh: Mesh,
    h0: F64,
    *,
    t_end: float,
    mu: float = 0.0,
    xi: float = math.inf,
    hu0: F64 | None = None,
    hv0: F64 | None = None,
    cos: F64 | None = None,
    cfl: float = 0.8,
    sharp: float = 1.3,
    marks: Sequence[float] = (0.02,),
    every_s: float | None = None,
    watch: Callable[[float, F64], bool | None] | None = None,
) -> Outcome:
    """Run from `h0` (and a momentum, if given) to `t_end`.

    `cfl` bounds the sum of the two directions. At 0.5 a depth cannot fall below zero in theory; 0.8
    gave the same answers as 0.2 on the check cases, with nothing clipped, and is used everywhere.

    `cos` replaces the factor on gravity. `watch` is called with `(t, q)`, `q` the depth and the
    momentum `(cells, 3)`, every `every_s` seconds; the run ends early if it returns True.
    """
    cells = mesh.cells
    q = np.zeros((cells, 3))
    q[:, 0] = h0
    if (q[:, 0] < 0.0).any():
        raise ValueError("a depth is negative")
    if hu0 is not None:
        q[:, 1] = hu0
    if hv0 is not None:
        q[:, 2] = hv0
    levels = np.asarray(marks, dtype=np.float64)
    arrival = np.full((len(levels), cells), np.nan)
    for m, level in enumerate(levels):
        arrival[m][q[:, 0] > level] = 0.0
    peak = q[:, 0].copy()
    counts = np.zeros(4)
    wet = np.flatnonzero(q[:, 0] > DRY_M)
    if wet.size == 0:
        raise ValueError("there is no water to run")
    window = np.asarray([mesh.block[wet].min(), mesh.block[wet].max() + 1], dtype=np.int64)
    factor = mesh.cos_ground if cos is None else np.ascontiguousarray(cos, dtype=np.float64)
    work = (
        np.zeros((cells, 4)), np.zeros((cells, 4, 6)), np.zeros((cells, 2, 4)),
        np.zeros((cells, 3)), np.zeros((cells, 3)), np.zeros((cells, 3)), np.zeros(cells),
        np.zeros(cells, dtype=np.bool_), np.zeros(cells, dtype=np.bool_),
        np.zeros(cells, dtype=np.bool_), np.zeros(len(mesh.a)),
    )  # fmt: skip
    start = math.fsum(q[:, 0] * mesh.area)
    t = 0.0
    if watch is not None:
        watch(t, q)
    while t < t_end:
        t_stop = t_end if every_s is None else min(t_end, t + every_s)
        t = _advance(
            q, mesh.bed, mesh.area, factor, mesh.spin, mesh.a, mesh.b, mesh.normal, mesh.sides,
            mesh.arm, mesh.block, mesh.span, mesh.edge_span, mesh.reach, mesh.forked, mu, xi,
            cfl, sharp, t,
            t_stop, levels, arrival, peak, *work, counts, window,
        )  # fmt: skip
        if watch is not None and watch(t, q):
            break
    return Outcome(
        time_s=t,
        h=q[:, 0].copy(),
        hu=q[:, 1].copy(),
        hv=q[:, 2].copy(),
        arrival_s={float(level): arrival[m] for m, level in enumerate(levels)},
        peak_depth=peak,
        steps=int(counts[0]),
        cell_steps=float(counts[1]),
        volume_start_m3=start,
        volume_end_m3=math.fsum(q[:, 0] * mesh.area),
        volume_out_m3=float(counts[2]),
        volume_clipped_m3=float(counts[3]),
        touched_a_side=bool((peak[mesh.outer] > DRY_M).any()),
    )


def speeds(h: F64, hu: F64, hv: F64) -> tuple[F64, F64]:
    """The velocity as the scheme reads it from depth and momentum."""
    d4 = h**4
    scale = np.where(h > DRY_M, math.sqrt(2.0) * h / np.sqrt(d4 + np.maximum(d4, FILM_M**4)), 0.0)
    return scale * hu, scale * hv
