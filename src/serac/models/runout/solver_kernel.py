"""The time step of `serac-swe-voellmy`, compiled.

**This is NOT r.avaflow**, and it is not a second solver. It is `VoellmySolver._stage` in
`solver.py` written as loops over the cells near water, for Numba to compile. `solver.py` stays the
reference: it holds the equations, the reasons for each term and the limits of the scheme, and any
change is made there first.

**Every operation is done in the order the reference does it**, so the two give equal
values with no tolerance (a zero may differ in sign), and `SOLVER_VERSION` covers both.
`tests/unit/models/test_runout_solver_compiled.py` holds them to that.
It is why no loop here is simplified in a way that would be harmless only on paper, why `fastmath`
is off, and why sums over many cells are left to NumPy, which adds in pairs.

What makes it fast is mostly what it leaves out. The reference evaluates the bounding box of the
water, and in a winding valley almost all of that box is dry.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any, cast

import numba
import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
INT = NDArray[np.int64]

Terrain = tuple[BOOL, F64, F64, F64, BOOL, tuple[BOOL, BOOL], tuple[F64, F64]]
"""mask, bed with walls, cos(theta), g cos(theta), outlets, open faces and planar steps by axis.

The outlets are those at the downstream end and those at the side together. Both empty a cell in the
same way, so the step does not tell them apart: it records what each cell let out, and
`VoellmySolver._let_out` adds the two up apart, for this step and for the reference."""
Corners = tuple[tuple[F64, F64], tuple[F64, F64], tuple[BOOL, BOOL]]
"""Slopes, planes and which may open, each for `side` +1 and then -1."""


def _compiled[F: Callable[..., Any]](function: F, signature: Any = None) -> F:
    njit: Any = numba.njit
    options: dict[str, Any] = {"error_model": "numpy", "fastmath": False, "nogil": True}
    try:
        return cast(F, njit(signature, cache=True, **options)(function))
    except RuntimeError:  # nowhere to keep the compiled code: compile it in every process
        return cast(F, njit(signature, **options)(function))


_types: Any = numba.types

# Both entry points take any memory layout, so that a window over the whole grid, which NumPy then
# calls contiguous, does not have everything compiled a second time.
_GRID, _FLAGS = _types.Array(_types.float64, 2, "A"), _types.Array(_types.boolean, 2, "A")
_OWN = _types.Array(_types.float64, 2, "C")
_SPANS, _WORK = _types.Array(_types.int64, 2, "C"), _types.Array(_types.float64, 3, "A")


def _several(kind: Any, count: int) -> Any:
    return _types.UniTuple(kind, count)


def _entry(*arguments: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return lambda function: _compiled(function, _types.Tuple(arguments).types)


# What is kept for each cell during a step. `FACE + 9 * axis` starts the face between a cell and
# the next one along `axis`; `LINK + 8 * k` the corner link whose upper left cell this is, k = 0 for
# side +1 and k = 1 for side -1.
_SURFACE, _LEVEL, _DH, _DHU, _DHV, _LIMIT = range(6)
_FACE = 6
_HL, _HR, _MASS, _NORMAL_OUT, _ACROSS, _NORMAL_IN, _BARE, _RUN, _LEAN = range(9)
# `_RUN` is the part of the bed's step that the water runs down. `_LEAN` belongs to the cell and not
# to the face: it is the slope of the depth in the cell along the same axis
_LINK = _FACE + 2 * 9
_WEIGHT, _LINK_HL, _LINK_HR, _FLUX = range(4)
# `_SHUT` is how far the cell is shut towards higher and lower rows, then higher and lower columns,
# `_CLEAR` how open its faces are along each axis, `_WIDE` two parts of what banks add to the width
# of each, `_WAY` what they add for each way round the corner links of side +1 and -1, and
# `_TREAD` what `_treads` keeps for one turn.
_SHUT = _LINK + 2 * 8
_CLEAR = _SHUT + 4
_WIDE = _CLEAR + 2
_WAY = _WIDE + 4
_TREAD = _WAY + 4
_BEFORE, _AFTER, _FROM, _TO, _LEANS, _LEAN_BEHIND, _LEAN_AHEAD = range(_TREAD, _TREAD + 7)
WORK_FIELDS = _TREAD + 7


@_compiled
def _speed_in(momentum: float, h: float, dry: float) -> float:
    return momentum * (1.0 / max(h, dry)) if h > dry else momentum * 0.0


@_compiled
def _share(part: float, whole: float, if_empty: bool) -> float:
    """`_column_share`."""
    if whole > 0.0:
        return part / max(whole, 1e-300)
    return 1.0 if if_empty else 0.0


@_compiled
def _follows(planar: float, fall: float, wet: bool, resting: bool, held_fall: float) -> float:
    """`_slope_part` and `_corner_slope_part`."""
    follows = abs(fall)
    if resting:
        follows = min(follows, held_fall)
    follows = min(follows, abs(planar))
    if not (planar * fall > 0.0 and wet):
        follows = 0.0
    return math.copysign(follows, planar)


@_compiled
def _hll(
    hl: float, unl: float, utl: float, cl: float, hr: float, unr: float, utr: float, cr: float
) -> tuple[float, float, float, float]:
    """`_hll_flux`."""
    slow = min(min(unl - cl, unr - cr), 0.0)
    fast = max(max(unl + cl, unr + cr), 0.0)
    span = max(fast - slow, 1e-12)
    give_l = hl * (fast * (unl - slow) / span)
    give_r = hr * (slow * (fast - unr) / span)
    lean = 0.5 * (fast + slow) / span
    return give_l + give_r, give_l * unl + give_r * unr, give_l * utl + give_r * utr, lean


@_compiled
def _bare(bed_me: float, bed_nb: float, w_me: float, w_nb: float, slope: float) -> float:
    """`_bare_step`."""
    step = bed_nb - bed_me - slope
    up = min(max(bed_nb - w_me, 0.0), max(step, 0.0))
    down = min(max(bed_me - w_nb, 0.0), max(-step, 0.0))
    return up - down


@_compiled
def _bare_part(bare: float, donor: float) -> float:
    """`_bare_share`."""
    clear = max(bare, 0.0)
    return clear / max(clear + donor, 1e-300)


@_compiled
def _gain(un: float, bare: float, given: float, weight: float) -> float:
    """`_fall_gain`."""
    before = max(un, 0.0)
    after = math.sqrt(before * before + weight * max(bare, 0.0))
    return max(given, 0.0) * (after - before)


@_compiled
def _toll(
    un: float, depth: float, beyond: float, step: float, given: float, weight: float, dry: float
) -> float:
    """`_climb_toll`."""
    if not (step > depth and un > 0.0 and given > 0.0):
        return 0.0
    share = min(beyond, depth) / max(depth, 1e-12) if beyond > dry else 0.0
    left = math.sqrt(max(un * un - 2.0 * weight * step * (1.0 - share), 0.0))
    return given * (un - left)


@_compiled
def _depth_slope(
    h: F64, u: F64, v: F64, mask: BOOL, dry: float, r: int, c: int, axis: int
) -> float:
    """`_limited_slope` of the depth in one cell, between cells that are wet and moving."""
    dr, dc = (1, 0) if axis == 0 else (0, 1)
    if not (h[r, c] > dry and mask[r, c] and not (u[r, c] == 0.0 and v[r, c] == 0.0)):
        return 0.0
    behind = ahead = 0.0
    i, j = r - dr, c - dc
    if (
        i >= 0
        and j >= 0
        and h[i, j] > dry
        and mask[i, j]
        and not (u[i, j] == 0.0 and v[i, j] == 0.0)
    ):
        behind = h[r, c] - h[i, j]
    i, j = r + dr, c + dc
    if (
        i < h.shape[0]
        and j < h.shape[1]
        and h[i, j] > dry
        and mask[i, j]
        and not (u[i, j] == 0.0 and v[i, j] == 0.0)
    ):
        ahead = h[i, j] - h[r, c]
    if behind * ahead > 0.0:
        return math.copysign(min(abs(behind), abs(ahead)), ahead)
    return 0.0


@_compiled
def _widening(u: float, v: float) -> float:
    """1 for flow along a diagonal, 2 along an axis."""
    across, along = abs(u), abs(v)
    larger = max(across, along)
    ratio = min(across, along) / max(larger, 1e-300) if larger > 0.0 else 1.0
    return 2.0 / (1.0 + ratio)


@_compiled
def _pull(
    fit: F64,
    k: int,
    first: bool,
    h_here: float,
    h_there: float,
    w_here: float,
    w_there: float,
    bed_here: float,
    bed_there: float,
    dry: float,
    open_there: bool,
    weight: float,
    slope: float,
    away: float,
    arrives: float,
    bare: float,
) -> None:
    """One end of `_Fit.add`: what the neighbour says about the slope of the surface here.

    `first` where this cell is the first of the pair, `bare` already seen from here.
    """
    climb = w_there - w_here if first else -(w_here - w_there)
    if bed_here > bed_there and not (away > 0.0 and arrives > 0.0):
        climb = max(climb, -(h_here + abs(slope)))
    climb = climb - max(bare, 0.0)
    step = climb if first else -climb
    above = bed_there > w_here
    usable = h_there > dry and open_there
    solid = weight if (not above and (climb <= 0.0 or usable)) else 0.0
    film = weight if (above and usable) else 0.0
    share = min(h_there, h_here) / max(h_here, 1e-12)
    fit[k, 0] += solid * step
    fit[k, 1] += solid
    fit[k, 2] += film * share * step
    fit[k, 3] += film
    fit[k, 4] += film * (1.0 - share)


@_compiled
def _solve(fit: F64, any_links: bool, second: bool, gx: float, gy: float) -> tuple[float, float]:
    """`_solve_fit` for one cell. `fit` holds x, y, then the diagonals of side +1 and -1."""
    rx, a = fit[0, 0], fit[0, 1]
    ry, c = fit[1, 0], fit[1, 1]
    if second:
        rx, a = rx + (fit[0, 2] + fit[0, 4] * gx), a + fit[0, 3]
        ry, c = ry + (fit[1, 2] + fit[1, 4] * gy), c + fit[1, 3]
    if not any_links:
        return rx / max(a, 1.0), ry / max(c, 1.0)
    ahead = behind = part = b = 0.0
    for k in range(2):
        side = 1.0 - 2.0 * k
        total, count = fit[2 + k, 0], fit[2 + k, 1]
        if second:
            total = total + (fit[2 + k, 2] + fit[2 + k, 4] * (side * gx + gy))
            count = count + fit[2 + k, 3]
        ahead += side * total
        behind += total
        part += count
        b += side * count
    rx, ry, a, c = rx + ahead, ry + behind, a + part, c + part
    determinant, trace = a * c - b * b, a + c
    if determinant > 1e-9 * trace * trace:
        return (c * rx - b * ry) / determinant, (a * ry - b * rx) / determinant
    scale = max(trace * trace, 1e-300)
    return (a * rx + b * ry) / scale, (b * rx + c * ry) / scale


@_entry(_GRID, _GRID, _GRID, _SPANS)
def start_spans(h: F64, hu: F64, hv: F64, spans: INT) -> None:
    """The columns of each row, first to last, that hold anything at all."""
    rows, cols = h.shape
    for r in range(rows):
        first, last = cols, -1
        for c in range(cols):
            if h[r, c] != 0.0 or hu[r, c] != 0.0 or hv[r, c] != 0.0:
                first = min(first, c)
                last = c
        spans[r, 0], spans[r, 1] = first, last


@_compiled
def _grow(spans: INT, source: int, target: int, cols: int) -> None:
    """Spans that reach one cell further than `source` in every direction, diagonals too."""
    rows = spans.shape[0]
    for r in range(rows):
        first, last = cols, -1
        for i in range(max(r - 1, 0), min(r + 2, rows)):
            if spans[i, source + 1] >= 0:
                first = min(first, spans[i, source])
                last = max(last, spans[i, source + 1])
        spans[r, target] = max(first - 1, 0) if last >= 0 else cols
        spans[r, target + 1] = min(last + 1, cols - 1) if last >= 0 else -1


@_entry(_GRID, _GRID, _GRID, _OWN, _OWN, _FLAGS, _GRID, _types.float64, _SPANS)
def fastest_wave(
    h: F64, hu: F64, hv: F64, u: F64, v: F64, mask: BOOL, weight: F64, dry: float, spans: INT
) -> float:
    """Set the velocities and the spans of this step; return the largest `|U| + sqrt(g h cos)`.

    Columns 0 and 1 of `spans` are where there is water, 2 and 3 what a step can reach, 4 and 5
    what it reads. They only grow until the window is chosen again, so nothing left behind outside
    them can be read.
    """
    rows, cols = h.shape
    for r in range(rows):
        if spans[r, 5] >= 0:
            first, last = spans[r, 0], spans[r, 1]
            for c in range(spans[r, 2], spans[r, 3] + 1):
                if h[r, c] != 0.0:
                    first, last = min(first, c), max(last, c)
            spans[r, 0], spans[r, 1] = first, last
    _grow(spans, 0, 2, cols)
    _grow(spans, 2, 4, cols)
    fastest = 0.0
    for r in range(rows):
        for c in range(spans[r, 4], spans[r, 5] + 1):
            u[r, c] = _speed_in(hu[r, c], h[r, c], dry)
            v[r, c] = _speed_in(hv[r, c], h[r, c], dry)
            if h[r, c] > dry and mask[r, c]:
                wave = math.hypot(u[r, c], v[r, c]) + math.sqrt(weight[r, c] * max(h[r, c], 0.0))
                fastest = max(fastest, wave)
    return fastest


@_compiled
def _depths(
    h: F64, u: F64, v: F64, terrain: Terrain, spans: INT, work: F64, dry: float, held_fall: float
) -> None:
    """The depths on either side of every face, and how much of each step is bare."""
    mask, bed, _, weight, _, open_faces, planar = terrain
    rows, cols = h.shape
    for axis in range(2):
        dr, dc = (1, 0) if axis == 0 else (0, 1)
        at = _FACE + 9 * axis
        normal = v if axis == 0 else u
        for r in range(rows):
            for c in range(spans[r, 0], spans[r, 1] + 1):
                work[r, c, at + _LEAN] = _depth_slope(h, u, v, mask, dry, r, c, axis)
        for r in range(rows - dr):
            for c in range(spans[r, 4], min(spans[r, 5], cols - 1 - dc) + 1):
                i, j = r + dr, c + dc
                cell = work[r, c]
                w_l, w_r = h[r, c] + bed[r, c], h[i, j] + bed[i, j]
                cell[at + _BARE] = _bare(bed[r, c], bed[i, j], w_l, w_r, planar[axis][r, c])
                cell[at + _HL] = cell[at + _HR] = 0.0
                if h[r, c] == 0.0 and h[i, j] == 0.0:
                    continue
                wet = h[r, c] > dry and mask[r, c] and h[i, j] > dry and mask[i, j]
                resting = (u[r, c] == 0.0 and v[r, c] == 0.0) or (u[i, j] == 0.0 and v[i, j] == 0.0)
                slope = _follows(planar[axis][r, c], w_r - w_l, wet, resting, held_fall)
                cell[at + _RUN] = slope
                if not open_faces[axis][r, c]:
                    continue
                step = bed[i, j] - bed[r, c] - slope
                forward, backward = max(normal[r, c], 0.0), min(normal[i, j], 0.0)
                lift_l = forward * forward / (2.0 * weight[r, c])
                lift_r = backward * backward / (2.0 * weight[i, j])
                cell[at + _HL] = min(max(h[r, c] - max(step, 0.0) + lift_l, 0.0), h[r, c])
                cell[at + _HR] = min(max(h[i, j] - max(-step, 0.0) + lift_r, 0.0), h[i, j])


@_compiled
def _tread_turn(
    h: F64, work: F64, bank_cells: INT, count: int, transpose: bool, bank: int, on: int
) -> None:
    """`_treads` for one turn of the grid, added to `_WIDE` and `_WAY`.

    The bank lies `bank` rows away (columns with `transpose`) and `on` is the way along it, both +1
    or -1. Only the cells in `bank_cells` are shut towards anything, and only those shut towards
    this bank count: every term of the reference has the share of such a cell as a factor.
    """
    rows, cols = h.shape
    br, bc, ar, ac = (0, bank, on, 0) if transpose else (bank, 0, 0, on)
    axis = 0 if transpose else 1
    towards = _SHUT + (2 if transpose else 0) + (0 if bank > 0 else 1)
    behind = _SHUT + (0 if transpose else 2) + (1 if on > 0 else 0)
    # a face is kept by the cell with the lower index
    back_r, back_c, on_r, on_c = (ar, ac, 0, 0) if on > 0 else (0, 0, ar, ac)
    any_bank = any_lean = False
    for k in range(count):
        cell = work[bank_cells[k, 0], bank_cells[k, 1]]
        if cell[towards] > 0.0:
            any_bank = True
        for f in range(_TREAD, _TREAD + 7):
            cell[f] = 0.0
    if not any_bank:
        return
    for k in range(count):
        r, c = bank_cells[k if on > 0 else count - 1 - k]
        cell = work[r, c]
        up = cell[towards]
        if not up > 0.0:
            continue
        before, from_riser = up, cell[behind]
        i, j = r - ar, c - ac
        if i >= 0 and j >= 0 and i < rows and j < cols and h[i, j] > 0.0:
            last, clear = work[i, j], work[r - back_r, c - back_c, _CLEAR + axis]
            if last[towards] > 0.0:
                before += up * clear * last[_BEFORE]
                from_riser += clear * last[towards] * last[_FROM]
        cell[_BEFORE], cell[_FROM] = before, from_riser
    for k in range(count):
        r, c = bank_cells[count - 1 - k if on > 0 else k]
        cell = work[r, c]
        up = cell[towards]
        if not up > 0.0:
            continue
        after = up
        i, j = r + ar, c + ac
        if i >= 0 and j >= 0 and i < rows and j < cols and h[i, j] > 0.0:
            ahead, clear = work[i, j], work[r + on_r, c + on_c, _CLEAR + axis]
            riser = 0.0
            m, n = i + br, j + bc
            if m >= 0 and n >= 0 and m < rows and n < cols and h[m, n] > 0.0:
                riser = clear * (1.0 - ahead[towards]) * work[m, n, behind]
            further = 0.0
            if ahead[towards] > 0.0:
                after += up * clear * ahead[_AFTER]
                further = clear * ahead[towards] * ahead[_TO]
            cell[_TO] = riser + further
            cell[_LEANS] = riser
        cell[_AFTER] = after
    for k in range(count):
        r, c = bank_cells[k, 0], bank_cells[k, 1]
        cell = work[r, c]
        riser = cell[_LEANS]
        if not riser > 0.0:
            continue
        beyond = work[r + ar + br, c + ac + bc]
        cell[_LEANS] = 0.0
        if not beyond[towards] > 0.0:
            continue
        n1, n2 = cell[_BEFORE], beyond[_AFTER]
        lean = riser * cell[towards] * beyond[towards]
        lean *= 0.5 * (n1 - n2) / max(n1 + n2, 1e-300)
        if lean == 0.0:
            continue
        any_lean = True
        cell[_LEANS] = lean
        # the cell of the bank is beside the upper end of the corner, or below it
        k_side = 0 if (ar + br) * (ac + bc) > 0 else 1
        way = 0 if (ar + br > 0) == (br == 0) else 1
        work[min(r, r + ar + br), min(c, c + ac + bc), _WAY + 2 * k_side + way] += lean
    if any_lean:
        for k in range(count):
            r, c = bank_cells[k if on > 0 else count - 1 - k]
            cell = work[r, c]
            if not cell[towards] > 0.0:
                continue
            total = 0.0
            i, j = r - ar, c - ac
            if i >= 0 and j >= 0 and i < rows and j < cols and h[i, j] > 0.0:
                last = work[i, j]
                if last[towards] > 0.0:
                    clear = work[r - back_r, c - back_c, _CLEAR + axis]
                    total = clear * last[towards] * last[_LEAN_BEHIND]
            i, j = i - br, j - bc
            inside = i >= 0 and j >= 0 and i < rows and j < cols
            if inside and h[i, j] > 0.0 and work[i, j, towards] > 0.0:
                total += work[i, j, _LEANS]
            cell[_LEAN_BEHIND] = total
        for k in range(count):
            r, c = bank_cells[count - 1 - k if on > 0 else k]
            cell = work[r, c]
            if not cell[towards] > 0.0:
                continue
            total = 0.0
            i, j = r + ar, c + ac
            if i >= 0 and j >= 0 and i < rows and j < cols and h[i, j] > 0.0:
                ahead = work[i, j]
                if ahead[towards] > 0.0:
                    clear = work[r + on_r, c + on_c, _CLEAR + axis]
                    total = clear * ahead[towards] * ahead[_LEAN_AHEAD]
            cell[_LEAN_AHEAD] = total + cell[_LEANS]
    part = _WIDE + 2 * axis + (0 if (bank > 0) == (on > 0) else 1)
    for k in range(count):
        r, c = bank_cells[k, 0], bank_cells[k, 1]
        cell = work[r, c]
        i, j = r + ar, c + ac
        if not cell[towards] > 0.0 or i < 0 or j < 0 or i >= rows or j >= cols:
            continue
        ahead = work[i, j]
        if not (h[i, j] > 0.0 and ahead[towards] > 0.0):
            continue
        clear = work[r + on_r, c + on_c, _CLEAR + axis]
        n1, n2 = cell[_BEFORE], ahead[_AFTER]
        share = n1 / max(n1 + n2, 1e-300)
        wider = cell[_FROM] * ahead[_TO] * (share - 0.5)
        wider += cell[_LEAN_BEHIND] * ahead[_TO] * (1.0 - share)
        wider += cell[_FROM] * ahead[_LEAN_AHEAD] * share
        work[r + on_r, c + on_c, part] += clear * cell[towards] * ahead[towards] * wider


@_compiled
def _banks(h: F64, spans: INT, work: F64) -> None:
    """`_bank_widths`, less the 1 of a face and the 1/2 of a way round a corner."""
    rows, cols = h.shape
    most = 0
    for r in range(rows):
        for c in range(spans[r, 4], spans[r, 5] + 1):
            for f in range(_SHUT, _TREAD):
                work[r, c, f] = 0.0
        most += max(spans[r, 1] - spans[r, 0] + 1, 0)
    bank_cells = np.empty((most, 2), dtype=np.int64)
    count = 0
    first, second = _FACE, _FACE + 9
    for r in range(rows):
        for c in range(spans[r, 0], spans[r, 1] + 1):
            depth = h[r, c]
            if not depth > 0.0:
                continue
            cell = work[r, c]
            down = up = right = left = 1.0
            if r + 1 < rows:
                down = 1.0 - _share(cell[first + _HL], depth, False)
            if r > 0:
                up = 1.0 - _share(work[r - 1, c, first + _HR], depth, False)
            if c + 1 < cols:
                right = 1.0 - _share(cell[second + _HL], depth, False)
            if c > 0:
                left = 1.0 - _share(work[r, c - 1, second + _HR], depth, False)
            cell[_SHUT], cell[_SHUT + 1] = down, up
            cell[_SHUT + 2], cell[_SHUT + 3] = right, left
            if r > 0 and h[r - 1, c] > 0.0:
                work[r - 1, c, _CLEAR] = (1.0 - work[r - 1, c, _SHUT]) * (1.0 - up)
            if c > 0 and h[r, c - 1] > 0.0:
                work[r, c - 1, _CLEAR + 1] = (1.0 - work[r, c - 1, _SHUT + 2]) * (1.0 - left)
            if down > 0.0 or up > 0.0 or right > 0.0 or left > 0.0:
                bank_cells[count, 0], bank_cells[count, 1] = r, c
                count += 1
    if count == 0:
        return
    for transpose in (False, True):
        for bank in (1, -1):
            for on in (1, -1):
                _tread_turn(h, work, bank_cells, count, transpose, bank, on)


@_compiled
def _faces(
    h: F64, u: F64, v: F64, terrain: Terrain, spans: INT, work: F64, dry: float, held_fall: float
) -> None:
    """What each face passes: mass, momentum along the face, and across it as given and as got."""
    _, bed, _, weight, _, _, _ = terrain
    rows, cols = h.shape
    for axis in range(2):
        dr, dc = (1, 0) if axis == 0 else (0, 1)
        at = _FACE + 9 * axis
        normal, transverse = (v, u) if axis == 0 else (u, v)
        for r in range(rows - dr):
            for c in range(spans[r, 4], min(spans[r, 5], cols - 1 - dc) + 1):
                i, j = r + dr, c + dc
                cell = work[r, c]
                cell[at + _MASS] = cell[at + _NORMAL_OUT] = 0.0
                cell[at + _ACROSS] = cell[at + _NORMAL_IN] = 0.0
                h_l, h_r = h[r, c], h[i, j]
                if h_l == 0.0 and h_r == 0.0:
                    continue
                hl, hr = cell[at + _HL], cell[at + _HR]
                g_l, g_r = weight[r, c], weight[i, j]
                bed_l, bed_r = bed[r, c], bed[i, j]
                # each side's depth at the face itself, along its slope in the cell
                slope_l = cell[at + _LEAN] if h_l != 0.0 else 0.0
                slope_r = work[i, j, at + _LEAN] if h_r != 0.0 else 0.0
                jump, gradual = hr - hl, 0.5 * (slope_l + slope_r)
                share = 0.0
                if jump * gradual > 0.0:
                    share = min(abs(jump) / max(abs(gradual), 1e-300), 1.0)
                face_l = max(hl + 0.5 * share * slope_l, 0.0)
                face_r = max(hr - 0.5 * share * slope_r, 0.0)
                un_l, un_r = normal[r, c], normal[i, j]
                f_h, f_n, f_t, lean = _hll(
                    face_l,
                    un_l,
                    transverse[r, c],
                    math.sqrt(g_l * face_l),
                    face_r,
                    un_r,
                    transverse[i, j],
                    math.sqrt(g_r * face_r),
                )
                wide = max(1.0 + (cell[_WIDE + 2 * axis] + cell[_WIDE + 2 * axis + 1]), 0.0)
                f_h, f_n, f_t = f_h * wide, f_n * wide, f_t * wide
                # `_pressure_left_out`, by `_room`
                difference = g_l * face_l * face_l - g_r * face_r * face_r
                apart = face_l - face_r
                left_out = 0.5 * lean * difference + 0.125 * (g_l + g_r) * (apart * apart)
                behind = ahead = 0.0
                if r - dr >= 0 and c - dc >= 0:
                    bed_far = bed[r - dr, c - dc]
                    behind = _share(work[r - dr, c - dc, at + _HR], h_l, bed_l >= bed_far)
                if i + dr < rows and j + dc < cols:
                    ahead = _share(work[i, j, at + _HL], h_r, bed_r >= bed[i + dr, j + dc])
                passed_on = min(behind, ahead) * left_out
                fall = (h_r + bed_r) - (h_l + bed_l)
                rest_l = u[r, c] == 0.0 and v[r, c] == 0.0
                rest_r = u[i, j] == 0.0 and v[i, j] == 0.0
                if rest_l and rest_r and abs(fall) <= held_fall:
                    f_h = passed_on = 0.0
                f_n += passed_on
                rise = bed_r - bed_l - cell[at + _RUN]
                bare = cell[at + _BARE]
                to_right = _toll(un_l, h_l, h_r, rise, f_h, g_l, dry)
                to_left = _toll(-un_r, h_r, h_l, -rise, -f_h, g_r, dry)
                to_right -= _gain(un_l, -bare, f_h, g_l)
                to_left -= _gain(-un_r, bare, -f_h, g_r)
                cell[at + _MASS] = f_h
                cell[at + _NORMAL_OUT] = f_n - to_left
                cell[at + _ACROSS] = f_t
                cell[at + _NORMAL_IN] = f_n - to_right


@_compiled
def _links(
    h: F64,
    u: F64,
    v: F64,
    terrain: Terrain,
    corners: Corners,
    spans: INT,
    work: F64,
    dry: float,
    held_fall: float,
) -> bool:
    """The corner links (`_corner_links`) and what they pass (`_corner_flux`). True if any."""
    mask, bed, _, weight, _, _, _ = terrain
    slopes, planes, may_open = corners
    rows, cols = h.shape
    half = math.sqrt(0.5)
    first, second = _FACE, _FACE + 9
    found = False
    for r in range(rows - 1):
        for c in range(spans[r, 4], min(spans[r, 5], cols - 2) + 1):
            for k in range(2):
                side = 1.0 - 2.0 * k
                at = _LINK + 8 * k
                work[r, c, at + _WEIGHT] = 0.0
                near, far = (c, c + 1) if k == 0 else (c + 1, c)
                n = r + 1
                if not (h[r, near] > 0.0 or h[n, far] > 0.0):
                    continue
                if not (may_open[k][r, c] and mask[r, near] and mask[n, far]):
                    continue
                # how much of each column clears the four faces round the corner
                down_near = _share(
                    work[r, near, first + _HL], h[r, near], bed[r, near] >= bed[n, near]
                )
                down_far = _share(work[r, far, first + _HL], h[r, far], bed[r, far] >= bed[n, far])
                up_near = _share(
                    work[r, near, first + _HR], h[n, near], bed[n, near] >= bed[r, near]
                )
                up_far = _share(work[r, far, first + _HR], h[n, far], bed[n, far] >= bed[r, far])
                ahead, back = (_HL, _HR) if k == 0 else (_HR, _HL)
                ahead_top = _share(
                    work[r, c, second + ahead], h[r, near], bed[r, near] >= bed[r, far]
                )
                back_top = _share(work[r, c, second + back], h[r, far], bed[r, far] >= bed[r, near])
                ahead_low = _share(
                    work[n, c, second + ahead], h[n, near], bed[n, near] >= bed[n, far]
                )
                back_low = _share(work[n, c, second + back], h[n, far], bed[n, far] >= bed[n, near])
                beside = max(min(ahead_top, down_far), min(up_far, back_top))
                below = max(min(down_near, ahead_low), min(back_low, up_near))
                if not (beside < 1.0 or below < 1.0):
                    continue
                found = True

                # `_corner_depths`
                h_me, h_nb = h[r, near], h[n, far]
                bed_me, bed_nb = bed[r, near], bed[n, far]
                g_me, g_nb = weight[r, near], weight[n, far]
                u_me, v_me, u_nb, v_nb = u[r, near], v[r, near], u[n, far], v[n, far]
                fall = (h_nb + bed_nb) - (h_me + bed_me)
                wet = h_me > dry and h_nb > dry
                rest_me, rest_nb = u_me == 0.0 and v_me == 0.0, u_nb == 0.0 and v_nb == 0.0
                resting = rest_me or rest_nb
                part = _follows(slopes[k][r, c], fall, wet, resting, held_fall * math.sqrt(2.0))
                step = bed_nb - bed_me - part
                un_l, un_r = (side * u_me + v_me) * half, (side * u_nb + v_nb) * half
                ut_l, ut_r = (side * v_me - u_me) * half, (side * v_nb - u_nb) * half
                to_nb, to_me = max(un_l, 0.0), min(un_r, 0.0)
                hl = h_me - max(step, 0.0) + to_nb * to_nb / (2.0 * g_me)
                hr = h_nb - max(-step, 0.0) + to_me * to_me / (2.0 * g_nb)
                hl, hr = min(max(hl, 0.0), h_me), min(max(hr, 0.0), h_nb)
                there = _share(hl, h_me, bed_me >= bed_nb)
                and_back = _share(hr, h_nb, bed_nb >= bed_me)
                direct = max(max(there, and_back), 1e-300)
                by_beside = min(max(0.5 + work[r, c, _WAY + 2 * k], 0.0), 1.0)
                by_below = min(max(0.5 + work[r, c, _WAY + 2 * k + 1], 0.0), 1.0)
                link = by_beside * (1.0 - min(beside / direct, 1.0)) + by_below * (
                    1.0 - min(below / direct, 1.0)
                )
                work[r, c, at + _WEIGHT] = link
                if not link > 0.0:
                    continue
                work[r, c, at + _LINK_HL], work[r, c, at + _LINK_HR] = hl, hr

                # `_corner_flux`
                f_h, f_n, f_t, _ = _hll(
                    hl, un_l, ut_l, math.sqrt(g_me * hl), hr, un_r, ut_r, math.sqrt(g_nb * hr)
                )
                if rest_me and rest_nb and abs(fall) <= held_fall * math.sqrt(2.0):
                    f_h = 0.0
                upwind = float(np.sign(un_l + un_r))
                wide = 0.5 * (
                    (1.0 + upwind) * _widening(u_me, v_me) + (1.0 - upwind) * _widening(u_nb, v_nb)
                )
                size = half * link * wide
                f_h, f_n, f_t = f_h * size, f_n * size, f_t * size
                part = _follows(planes[k][r, c], fall, wet, resting, held_fall * math.sqrt(2.0))
                rise = bed_nb - bed_me - part
                nb_pays = _toll(un_l, h_me, h_nb, rise, f_h, g_me, dry)
                me_pays = _toll(-un_r, h_nb, h_me, -rise, -f_h, g_nb, dry)
                bare = _bare(bed_me, bed_nb, h_me + bed_me, h_nb + bed_nb, slopes[k][r, c])
                nb_pays -= _gain(un_l, -bare, f_h, g_me)
                me_pays -= _gain(-un_r, bare, -f_h, g_nb)
                given, got = f_n - me_pays, f_n - nb_pays
                work[r, c, at + _FLUX] = f_h
                work[r, c, at + _FLUX + 1] = (side * given - f_t) * half
                work[r, c, at + _FLUX + 2] = (given + side * f_t) * half
                work[r, c, at + _FLUX + 3] = (side * got - f_t) * half
                work[r, c, at + _FLUX + 4] = (got + side * f_t) * half
    return found


@_compiled
def _corner_sum(work: F64, r: int, c: int, given: int, got: int, outgoing: bool) -> float:
    """What a cell gives away through its corners, side +1 and then side -1 (`_total`)."""
    rows, cols, _ = work.shape
    out = 0.0
    for k in range(2):
        at = _LINK + 8 * k
        total = 0.0
        # as the upper cell of a link, then as the lower one
        me_c = c if k == 0 else c - 1
        if r + 1 < rows and 0 <= me_c < cols - 1 and work[r, me_c, at + _WEIGHT] > 0.0:
            flux = work[r, me_c, at + _FLUX + given]
            total = max(flux, 0.0) if outgoing else flux
        nb_c = c - 1 if k == 0 else c
        if r > 0 and 0 <= nb_c < cols - 1 and work[r - 1, nb_c, at + _WEIGHT] > 0.0:
            flux = work[r - 1, nb_c, at + _FLUX + got]
            total -= min(flux, 0.0) if outgoing else flux
        out += total
    return out


@_compiled
def _face_sum(work: F64, r: int, c: int, axis: int, given: int, got: int, outgoing: bool) -> float:
    """What a cell gives away through its two faces along `axis`."""
    rows, cols, _ = work.shape
    dr, dc = (1, 0) if axis == 0 else (0, 1)
    at = _FACE + 9 * axis
    total = 0.0
    if r + dr < rows and c + dc < cols:
        flux = work[r, c, at + given]
        total = max(flux, 0.0) if outgoing else flux
    if r - dr >= 0 and c - dc >= 0:
        flux = work[r - dr, c - dc, at + got]
        total -= min(flux, 0.0) if outgoing else flux
    return total


@_compiled
def _limit(h: F64, spans: INT, work: F64, scale: float) -> None:
    """The positivity limiter: no cell gives away more than it holds."""
    rows, cols = h.shape
    over_drawn = False
    for r in range(rows):
        for c in range(spans[r, 4], spans[r, 5] + 1):
            work[r, c, _LIMIT] = 1.0
        for c in range(spans[r, 2], spans[r, 3] + 1):
            outgoing = _face_sum(work, r, c, 0, _MASS, _MASS, True) + _face_sum(
                work, r, c, 1, _MASS, _MASS, True
            )
            outgoing += _corner_sum(work, r, c, 0, 0, True)
            outgoing *= scale
            available = max(h[r, c], 0.0)
            if outgoing > available:
                over_drawn = True
                work[r, c, _LIMIT] = available * (1.0 - 1e-15) / max(outgoing, 1e-300)
    if not over_drawn:
        return
    for r in range(rows):
        for c in range(spans[r, 4], spans[r, 5] + 1):
            for axis in range(2):
                i, j = (r + 1, c) if axis == 0 else (r, c + 1)
                if i >= rows or j >= cols:
                    continue
                at = _FACE + 9 * axis
                mass = work[r, c, at + _MASS]
                if h[r, c] == 0.0 and h[i, j] == 0.0:
                    continue
                donor = work[r, c, _LIMIT] if mass >= 0.0 else work[i, j, _LIMIT]
                for f in (_MASS, _NORMAL_OUT, _ACROSS, _NORMAL_IN):
                    work[r, c, at + f] *= donor
            if r + 1 >= rows or c + 1 >= cols:
                continue
            for k in range(2):
                at = _LINK + 8 * k
                if not work[r, c, at + _WEIGHT] > 0.0:
                    continue
                near, far = (c, c + 1) if k == 0 else (c + 1, c)
                mass = work[r, c, at + _FLUX]
                donor = work[r, near, _LIMIT] if mass >= 0.0 else work[r + 1, far, _LIMIT]
                for f in range(5):
                    work[r, c, at + _FLUX + f] *= donor


@_compiled
def _gradient(
    u: F64,
    v: F64,
    terrain: Terrain,
    corners: Corners,
    work: F64,
    fit: F64,
    r: int,
    c: int,
    dry: float,
    any_links: bool,
) -> tuple[float, float]:
    """`_surface_gradient` in one cell, per cell width."""
    mask, bed, _, _, _, _, planar = terrain
    slopes = corners[0]
    rows, cols = u.shape
    fit[:, :] = 0.0
    here = work[r, c]
    level, w, ground = here[_LEVEL], here[_LEVEL] + bed[r, c], bed[r, c]
    for k in range(2):  # along x, then along y
        axis = 1 - k
        dr, dc = (1, 0) if axis == 0 else (0, 1)
        at = _FACE + 9 * axis
        normal = v[r, c] if axis == 0 else u[r, c]
        for first in (True, False):
            i, j = (r + dr, c + dc) if first else (r - dr, c - dc)
            if i < 0 or j < 0 or i >= rows or j >= cols:
                continue
            fr, fc = (r, c) if first else (i, j)
            passed, bare = work[fr, fc, at + _MASS], work[fr, fc, at + _BARE]
            if passed * bare > 0.0:
                bare = 0.0
            there = work[i, j, _LEVEL]
            _pull(
                fit,
                k,
                first,
                level,
                there,
                w,
                there + bed[i, j],
                ground,
                bed[i, j],
                dry,
                mask[i, j],
                1.0,
                planar[axis][fr, fc],
                -normal if first else normal,
                -passed if first else passed,
                bare if first else -bare,
            )
    for k in range(2):
        side = 1.0 - 2.0 * k
        at = _LINK + 8 * k
        along = side * u[r, c] + v[r, c]
        for first in (True, False):
            i = r + 1 if first else r - 1
            j = c + 1 if first == (k == 0) else c - 1
            if i < 0 or j < 0 or i >= rows or j >= cols:
                continue
            fr, fc = min(r, i), min(c, j)
            weight = work[fr, fc, at + _WEIGHT]
            if not weight > 0.0:
                continue
            there = work[i, j, _LEVEL]
            w_there, slope = there + bed[i, j], slopes[k][fr, fc]
            if first:
                bare = _bare(ground, bed[i, j], w, w_there, slope)
            else:
                bare = _bare(bed[i, j], ground, w_there, w, slope)
            passed = work[fr, fc, at + _FLUX]
            if passed * bare > 0.0:
                bare = 0.0
            _pull(
                fit,
                2 + k,
                first,
                level,
                there,
                w,
                w_there,
                ground,
                bed[i, j],
                dry,
                mask[i, j],
                weight,
                slope,
                -along if first else along,
                -passed if first else passed,
                bare if first else -bare,
            )
    gx, gy = _solve(fit, any_links, False, 0.0, 0.0)
    if fit[0, 3] + fit[1, 3] + fit[2, 3] + fit[3, 3] != 0.0:
        gx, gy = _solve(fit, any_links, True, gx, gy)
    return gx, gy


@_compiled
def _fallen(h: F64, work: F64, r: int, c: int, scale: float) -> float:
    """The depth of water that has come in over bare steps during this step."""
    rows, cols = h.shape
    fallen = 0.0
    for axis in range(2):
        dr, dc = (1, 0) if axis == 0 else (0, 1)
        at = _FACE + 9 * axis
        from_right = from_left = 0.0
        i, j = r + dr, c + dc
        if i < rows and j < cols:
            bare = work[r, c, at + _BARE]
            from_right = max(-work[r, c, at + _MASS], 0.0) * _bare_part(bare, h[i, j])
        i, j = r - dr, c - dc
        if i >= 0 and j >= 0:
            bare = work[i, j, at + _BARE]
            from_left = max(work[i, j, at + _MASS], 0.0) * _bare_part(-bare, h[i, j])
        fallen += scale * (from_right + from_left)
    return fallen


@_compiled
def _stuck(h: F64, work: F64, r: int, c: int, axis: int) -> bool:
    """Whether the water of this cell can leave neither way along `axis`, nor by a corner."""
    rows, cols = h.shape
    dr, dc = (1, 0) if axis == 0 else (0, 1)
    at = _FACE + 9 * axis
    dry = h[r, c] <= 0.0
    if r + dr < rows and c + dc < cols:
        hl, hr = work[r, c, at + _HL], work[r, c, at + _HR]
        if not (hl <= 0.0 and (not dry or hr <= 0.0)):
            return False
    if r - dr >= 0 and c - dc >= 0:
        hl, hr = work[r - dr, c - dc, at + _HL], work[r - dr, c - dc, at + _HR]
        if not (hr <= 0.0 and (not dry or hl <= 0.0)):
            return False
    for k in range(2):
        at = _LINK + 8 * k
        for first in (True, False):
            i = r + 1 if first else r - 1
            j = c + 1 if first == (k == 0) else c - 1
            if i < 0 or j < 0 or i >= rows or j >= cols:
                continue
            fr, fc = min(r, i), min(c, j)
            if not work[fr, fc, at + _WEIGHT] > 0.0:
                continue
            hl, hr = work[fr, fc, at + _LINK_HL], work[fr, fc, at + _LINK_HR]
            own, other = (hl, hr) if first else (hr, hl)
            if own > 0.0 or (dry and other > 0.0):
                return False
    return True


@_entry(
    _several(_GRID, 4),
    _several(_OWN, 3),
    _several(_OWN, 4),
    _several(_GRID, 3),
    _types.Tuple(
        (_FLAGS, _GRID, _GRID, _GRID, _FLAGS, _several(_FLAGS, 2), _several(_GRID, 2)),
    ),
    _types.Tuple((_several(_GRID, 2), _several(_GRID, 2), _several(_FLAGS, 2))),
    _SPANS,
    _WORK,
    _several(_types.float64, 11),
)
def advance(
    state: tuple[F64, F64, F64, F64],
    velocity: tuple[F64, F64, F64],
    totals: tuple[F64, F64, F64, F64],
    records: tuple[F64, F64, F64],
    terrain: Terrain,
    corners: Corners,
    spans: INT,
    work: F64,
    numbers: tuple[float, ...],
) -> tuple[int, bool, bool]:
    """One step of `dt`, in place, after `fastest_wave`. `VoellmySolver._stage`, then its records.

    `totals` receives per cell what NumPy then sums: kinetic energy, bed entrained, water let out
    and, one after the other from its start, the depths of cells that came out below zero.
    Returns how many of those there were, whether a speed was clipped and whether any cell is wet.
    """
    h, hu, hv, erodible = state
    u, v, speeds = velocity
    kinetic, taken, leaving, repaired = totals
    max_depth, max_speed, arrival = records
    mask, _, cos_theta, weight, outflow, _, _ = terrain
    dt, ends_at, dx, g, dry, mu, xi, density, erosion, critical, top_speed = numbers
    rows = h.shape[0]
    scale = dt / dx
    held_fall = mu * dx
    _depths(h, u, v, terrain, spans, work, dry, held_fall)
    _banks(h, spans, work)
    _faces(h, u, v, terrain, spans, work, dry, held_fall)
    any_links = _links(h, u, v, terrain, corners, spans, work, dry, held_fall)
    _limit(h, spans, work, scale)

    for r in range(rows):
        for c in range(spans[r, 4], spans[r, 5] + 1):
            work[r, c, _LEVEL] = 0.0
        for c in range(spans[r, 2], spans[r, 3] + 1):
            cell = work[r, c]
            out = _face_sum(work, r, c, 0, _MASS, _MASS, False) + _face_sum(
                work, r, c, 1, _MASS, _MASS, False
            )
            cell[_DH] = -scale * (out + _corner_sum(work, r, c, 0, 0, False))
            out = _face_sum(work, r, c, 0, _ACROSS, _ACROSS, False) + _face_sum(
                work, r, c, 1, _NORMAL_OUT, _NORMAL_IN, False
            )
            cell[_DHU] = -scale * (out + _corner_sum(work, r, c, 1, 3, False))
            out = _face_sum(work, r, c, 0, _NORMAL_OUT, _NORMAL_IN, False) + _face_sum(
                work, r, c, 1, _ACROSS, _ACROSS, False
            )
            cell[_DHV] = -scale * (out + _corner_sum(work, r, c, 2, 4, False))
            if mask[r, c]:
                cell[_LEVEL] = max(h[r, c] + cell[_DH], 0.0)

    fit = np.zeros((4, 5))
    for r in range(rows):
        for c in range(spans[r, 2], spans[r, 3] + 1):
            cell = work[r, c]
            level = cell[_LEVEL]
            if level == 0.0:
                continue
            gx, gy = _gradient(u, v, terrain, corners, work, fit, r, c, dry, any_links)
            share = min(_fallen(h, work, r, c, scale) / max(level, dry), 1.0)
            drive = weight[r, c] * (level - share * max(level - h[r, c], 0.0))
            cell[_DHU] -= dt * drive * (gx / dx)
            cell[_DHV] -= dt * drive * (gy / dx)

    # what is left needs no neighbour, except `_stuck`, which reads the old depth of this cell only
    below_zero = 0
    clipped = any_wet = False
    for r in range(rows):
        for c in range(spans[r, 2], spans[r, 3] + 1):
            cell = work[r, c]
            stuck_y, stuck_x = _stuck(h, work, r, c, 0), _stuck(h, work, r, c, 1)
            depth = h[r, c] + cell[_DH]
            qx = 0.0 if stuck_x else hu[r, c] + cell[_DHU]
            qy = 0.0 if stuck_y else hv[r, c] + cell[_DHV]
            if depth < 0.0:
                repaired.flat[below_zero] = depth
                below_zero += 1
                depth = qx = qy = 0.0
            if not mask[r, c]:
                depth = qx = qy = 0.0
            uu, vv = _speed_in(qx, depth, dry), _speed_in(qy, depth, dry)
            if erosion > 0.0:
                tau = density * g * max(depth, 0.0) * cos_theta[r, c]
                active = max(0.0, 1.0 - critical / max(tau, 1e-9)) if tau > 0.0 else 0.0
                rate = erosion * math.hypot(uu, vv) * active if depth > dry else 0.0
                bed_in = min(min(rate * dt, erodible[r, c]), max(depth, 0.0))
                taken[r, c] = bed_in
                depth += bed_in
                erodible[r, c] -= bed_in
                uu, vv = _speed_in(qx, depth, dry), _speed_in(qy, depth, dry)
            speed = math.hypot(uu, vv)
            factor = 0.0
            if depth > dry and speed > 1e-12:
                left_over = max(0.0, speed - dt * mu * g * cos_theta[r, c])
                drag = dt * g / (xi * max(depth, dry))
                slowed = 2.0 * left_over / (1.0 + math.sqrt(1.0 + 4.0 * drag * left_over))
                factor = slowed / max(speed, 1e-12)
            uu, vv = uu * factor, vv * factor
            speed = math.hypot(uu, vv)
            if speed > top_speed:
                clipped = True
                clip = top_speed / max(speed, 1e-12)
                uu, vv = uu * clip, vv * clip
                speed = math.hypot(uu, vv)
            qx, qy = depth * uu, depth * vv
            if outflow[r, c]:
                leaving[r, c] = depth
                depth = depth - depth
                qx = qy = 0.0
            h[r, c], hu[r, c], hv[r, c] = depth, qx, qy
            u[r, c], v[r, c], speeds[r, c] = uu, vv, speed
            kinetic[r, c] = 0.5 * depth * speed * speed
            max_depth[r, c] = max(max_depth[r, c], depth)
            max_speed[r, c] = max(max_speed[r, c], speed)
            if depth > dry:
                any_wet = True
                if math.isnan(arrival[r, c]):
                    arrival[r, c] = ends_at
    return below_zero, clipped, any_wet


class CompiledWindow:
    """The arrays of one active window, and the steps taken on them."""

    def __init__(
        self,
        *,
        state: tuple[F64, F64, F64, F64],
        records: tuple[F64, F64, F64],
        terrain: Terrain,
        corners: Corners,
        work: F64,
    ) -> None:
        shape = state[0].shape
        self.state, self.records, self.terrain, self.corners = state, records, terrain, corners
        self.work = work
        self.u, self.v, self.speed = (np.zeros(shape) for _ in range(3))
        self.kinetic, self.taken, self.leaving = (np.zeros(shape) for _ in range(3))
        self.repaired = np.empty(shape)
        self.spans = np.full((shape[0], 6), -1, dtype=np.int64)
        start_spans(*state[:3], self.spans)

    def fastest(self, dry: float) -> float:
        """The largest `|U| + sqrt(g h cos(theta))` where wet. Call it before every `step`."""
        mask, weight = self.terrain[0], self.terrain[3]
        return float(fastest_wave(*self.state[:3], self.u, self.v, mask, weight, dry, self.spans))

    def step(self, numbers: tuple[float, ...]) -> tuple[int, bool, bool]:
        """`advance` on this window. `numbers` are its last argument."""
        negative, clipped, any_wet = advance(
            self.state,
            (self.u, self.v, self.speed),
            (self.kinetic, self.taken, self.leaving, self.repaired),
            self.records,
            self.terrain,
            self.corners,
            self.spans,
            self.work,
            numbers,
        )
        return int(negative), bool(clipped), bool(any_wet)
