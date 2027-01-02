"""A second program for the runout solver's equations, on a mesh that follows the valley.

**Research code that nothing uses. It is NOT r.avaflow, it is not a second model of an event, and
it is not `serac-swe-voellmy`.** It exists so that the grid solver has something other than itself
on finer cells to be compared with in a valley with sides (gap 208). The plan, with the reasons
and the pass marks, is `reports/runout/VALLEY_REFERENCE_PLAN.md`; what was found is in
`reports/runout/VALLEY_REFERENCE.md`. An AI agent wrote it and no person has reviewed it.

Equations: those of `solver.py` without entrainment,

    d(h)/dt  + div(h U)   = 0
    d(hU)/dt + div(h U U) = - g k h grad(h + b) - h (mu g cos(theta) + g |U|^2 / (xi h)) U / |U|

with `k` the factor on gravity and pressure in one of three forms: `ground` (the cosine of the
ground's steepest slope, what `solver.py` means to solve), `surface`
(`1 / sqrt(1 + max(0, grad s . grad b))`, ADR-0042) and `valley` (the cosine of the fall along the
mesh lines that run down the valley). The friction is the same in all three.

Scheme, none of it shared with or copied from `solver.py`, whose only part used here is the
constant of gravity:

* cells with four sides between lines along the valley and lines across it, so a straight valley
  has no angle to the mesh; unknowns are cell means of `h` and `hU`, `U` in map components;
* limited linear reconstruction (van Leer 1979, doi:10.1016/0021-9991(79)90145-1) of depth, level
  and both velocities along both families of mesh lines;
* hydrostatic reconstruction with the pressure inside the flux (Audusse et al. 2004,
  doi:10.1137/s1064827503431090; for general cells Audusse and Bristeau 2005,
  doi:10.1016/j.jcp.2004.12.016), written edge by edge so that every edge is in balance at rest
  for any `k`: see `_rates`;
* the HLL flux (Harten, Lax and van Leer 1983, doi:10.1137/1025002), the momentum along an edge
  carried by the mass flux (Toro, Spruce and Speares 1994, doi:10.1007/bf01414629);
* two stages a step (Gottlieb, Shu and Tadmor 2001, doi:10.1137/s003614450036757x);
* friction apart from the flux (Strang 1968, doi:10.1137/0705041), each half step by the exact
  solution of `dV/dt = -(A + B V^2)`;
* speeds of thin films by the quotient of Kurganov and Petrova (2007,
  doi:10.4310/cms.2007.v5.n1.a6).

The DOIs were resolved through Crossref on 1 January 2027. The papers were not opened in that
session: the scheme is written from the author's knowledge of them, and it is the tests in
`tests/unit/models/test_runout_valley_reference.py` that show what it does.

Known limits: it has no rule for material that friction holds, so a deposit creeps; a bed that
falls by more than the depth within one cell is under-driven; at a front the order is one.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import numba
import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]

DRY_M = 1e-6
"""A cell with less water than this is dry: it has no speed and no slopes."""
FILM_M = 1e-3
"""Below this depth the speed is the desingularised quotient, not `hU / h`."""
FORMS = ("ground", "surface", "valley")


def _compiled[F: Callable[..., Any]](function: F) -> F:
    njit: Any = numba.njit
    return cast(F, njit(cache=True, fastmath=False, nogil=True)(function))


@dataclass(frozen=True)
class Mesh:
    """Cells `(i, j)`: `i` along the valley, `j` across. Edges carry a unit normal and a length."""

    x: F64
    """Cell centres, `(ni, nj)`."""
    y: F64
    area: F64
    bed: F64
    """The ground at the cell centres."""
    cos_ground: F64
    """`1 / sqrt(1 + |grad b|^2)`, the gradient from the cell's own four corners."""
    cos_valley: F64
    """The cosine of the fall along the cell's own `i` direction."""
    grad_bed: F64
    """`(2, ni, nj)`."""
    inverse: F64
    """`(4, ni, nj)`: map gradient from differences along `i` and `j`."""
    edge_i: F64
    """`(3, ni + 1, nj)`: normal (towards larger `i`) and length of the edges across the valley."""
    edge_j: F64
    """`(3, ni, nj + 1)`: the same for the edges along the valley, towards larger `j`."""
    size: F64
    """`(2, ni, nj)`: the cell's width along `i` and along `j`, area over edge length."""

    @property
    def shape(self) -> tuple[int, int]:
        return self.x.shape[0], self.x.shape[1]


def mesh_from_nodes(xn: F64, yn: F64, bed: Callable[[F64, F64], F64]) -> Mesh:
    """A mesh from its corner points `(ni + 1, nj + 1)` and the ground as a function of the map."""
    bn = bed(xn, yn)
    x = 0.25 * (xn[:-1, :-1] + xn[1:, :-1] + xn[:-1, 1:] + xn[1:, 1:])
    y = 0.25 * (yn[:-1, :-1] + yn[1:, :-1] + yn[:-1, 1:] + yn[1:, 1:])
    area = 0.5 * (
        (xn[1:, 1:] - xn[:-1, :-1]) * (yn[:-1, 1:] - yn[1:, :-1])
        - (xn[:-1, 1:] - xn[1:, :-1]) * (yn[1:, 1:] - yn[:-1, :-1])
    )
    if not (area > 0.0).all():
        raise ValueError("the mesh folds: a cell has no area, or its corners run the wrong way")
    # edges across the valley: from corner (i, j) to (i, j + 1); normal towards larger i
    tx, ty = xn[:, 1:] - xn[:, :-1], yn[:, 1:] - yn[:, :-1]
    length_i = np.hypot(tx, ty)
    edge_i = np.stack([ty / length_i, -tx / length_i, length_i])
    mid_i = 0.5 * (bn[:, 1:] + bn[:, :-1])
    # edges along the valley: from corner (i, j) to (i + 1, j); normal towards larger j
    sx, sy = xn[1:, :] - xn[:-1, :], yn[1:, :] - yn[:-1, :]
    length_j = np.hypot(sx, sy)
    edge_j = np.stack([-sy / length_j, sx / length_j, length_j])
    mid_j = 0.5 * (bn[1:, :] + bn[:-1, :])
    # the gradient of the ground in a cell, by the theorem of Gauss over its own four edges
    gx = (
        mid_i[1:] * edge_i[0, 1:] * edge_i[2, 1:]
        - mid_i[:-1] * edge_i[0, :-1] * edge_i[2, :-1]
        + mid_j[:, 1:] * edge_j[0, :, 1:] * edge_j[2, :, 1:]
        - mid_j[:, :-1] * edge_j[0, :, :-1] * edge_j[2, :, :-1]
    ) / area
    gy = (
        mid_i[1:] * edge_i[1, 1:] * edge_i[2, 1:]
        - mid_i[:-1] * edge_i[1, :-1] * edge_i[2, :-1]
        + mid_j[:, 1:] * edge_j[1, :, 1:] * edge_j[2, :, 1:]
        - mid_j[:, :-1] * edge_j[1, :, :-1] * edge_j[2, :, :-1]
    ) / area
    # how the map moves along i and along j within a cell
    xi_x, xi_y = 0.5 * (sx[:, 1:] + sx[:, :-1]), 0.5 * (sy[:, 1:] + sy[:, :-1])
    eta_x, eta_y = 0.5 * (tx[1:] + tx[:-1]), 0.5 * (ty[1:] + ty[:-1])
    det = xi_x * eta_y - xi_y * eta_x
    inverse = np.stack([eta_y / det, -xi_y / det, -eta_x / det, xi_x / det])
    along = (mid_i[1:] - mid_i[:-1]) / np.hypot(xi_x, xi_y)
    size = np.stack(
        [
            area / (0.5 * (length_i[1:] + length_i[:-1])),
            area / (0.5 * (length_j[:, 1:] + length_j[:, :-1])),
        ]
    )
    return Mesh(
        x=x,
        y=y,
        area=area,
        bed=np.ascontiguousarray(bed(x, y), dtype=np.float64),
        cos_ground=1.0 / np.sqrt(1.0 + gx * gx + gy * gy),
        cos_valley=1.0 / np.sqrt(1.0 + along * along),
        grad_bed=np.stack([gx, gy]),
        inverse=inverse,
        edge_i=np.ascontiguousarray(edge_i),
        edge_j=np.ascontiguousarray(edge_j),
        size=size,
    )


def mesh_along(
    line: Callable[[F64], F64],
    bed: Callable[[F64, F64], F64],
    *,
    length: float,
    half_width: float,
    along_m: float,
    across_m: float,
    start: float = 0.0,
) -> Mesh:
    """Cells between the lines `y = line(x) + n`: they follow the line `y = line(x)`.

    The number of cells across is even, so the line itself is a row of edges.
    """
    ni = round((length - start) / along_m)
    nj = 2 * max(1, round(half_width / across_m))
    xs = start + (length - start) * np.arange(ni + 1) / ni
    ns = half_width * (2.0 * np.arange(nj + 1) / nj - 1.0)
    xn = np.repeat(xs[:, None], nj + 1, axis=1)
    yn = line(xs)[:, None] + ns[None, :]
    return mesh_from_nodes(xn, yn, bed)


@_compiled
def _flux(
    hl: float, unl: float, utl: float, hr: float, unr: float, utr: float, g: float, contact: bool
) -> tuple[float, float, float]:
    """HLL for mass and normal momentum; momentum along the edge goes with the mass.

    Without `contact` the momentum along the edge is averaged by HLL like the rest. That is
    plain HLL, which lets neighbouring columns drag each other where no water crosses: a
    diagnostic, off in every run that is called a reference.
    """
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
        if not contact:
            side_l, side_r = mass_l * utl, mass_r * utr
            return (
                mass,
                push,
                (fast * side_l - slow * side_r + slow * fast * (hr * utr - hl * utl)) / span,
            )
    return mass, push, mass * (utl if mass >= 0.0 else utr)


@_compiled
def _limited(behind: float, ahead: float, sharp: float) -> float:
    """The minmod of the centred difference and `sharp` times each one-sided difference."""
    if behind * ahead <= 0.0:
        return 0.0
    size = min(sharp * abs(behind), sharp * abs(ahead), 0.5 * abs(behind + ahead))
    return size if behind > 0.0 else -size


@_compiled
def _one_sided(minus: float, here: float, plus: float, has_minus: bool, has_plus: bool) -> float:
    if has_minus and has_plus:
        return 0.5 * (plus - minus)
    if has_plus:
        return plus - here
    if has_minus:
        return here - minus
    return 0.0


@_compiled
def _surface_factor(h: F64, bed: F64, grad_bed: F64, inverse: F64, i: int, j: int) -> float:
    """`1 / sqrt(1 + max(0, grad s . grad b))` in a wet cell, from its wet neighbours."""
    ni, nj = h.shape
    here = bed[i, j] + h[i, j]
    wet_m, wet_p = i > 0 and h[i - 1, j] > DRY_M, i < ni - 1 and h[i + 1, j] > DRY_M
    wet_b, wet_a = j > 0 and h[i, j - 1] > DRY_M, j < nj - 1 and h[i, j + 1] > DRY_M
    along = _one_sided(
        bed[i - 1, j] + h[i - 1, j] if wet_m else 0.0,
        here,
        bed[i + 1, j] + h[i + 1, j] if wet_p else 0.0,
        wet_m,
        wet_p,
    )
    across = _one_sided(
        bed[i, j - 1] + h[i, j - 1] if wet_b else 0.0,
        here,
        bed[i, j + 1] + h[i, j + 1] if wet_a else 0.0,
        wet_b,
        wet_a,
    )
    sx = inverse[0, i, j] * along + inverse[1, i, j] * across
    sy = inverse[2, i, j] * along + inverse[3, i, j] * across
    dot = sx * grad_bed[0, i, j] + sy * grad_bed[1, i, j]
    return 1.0 / math.sqrt(1.0 + max(0.0, dot))


@_compiled
def _rates(
    h: F64,
    hu: F64,
    hv: F64,
    bed: F64,
    area: F64,
    edge_i: F64,
    edge_j: F64,
    k_fixed: F64,
    grad_bed: F64,
    inverse: F64,
    surface_form: bool,
    contact: bool,
    speed_slopes: bool,
    sharp: float,
    i0: int,
    i1: int,
    work: F64,
    out: F64,
) -> float:
    """Rates of `h`, `hu`, `hv` into `out[0:3]` for columns `i0 <= i < i1`; returns the outflow.

    For cell `a`, edge with outward normal `n` and length `L`, cut depth `h*`, edge values
    `h_f`, `s_f` of the cell's own reconstruction and flux `(F_h, F_n, F_t)`:

        d(hU)_a = - L [ (F_n - g k_f h*^2 / 2) n + F_t t ] - L g k_a (h_f + h_a)(s_f - s_a) n / 2

    Both brackets vanish at rest whatever `k` is. For constant `k` the sum over a closed cell is
    the second-order scheme of Audusse and Bristeau (2005).
    """
    ni, nj = h.shape
    g = GRAVITY
    u, v, w, k = work[0], work[1], work[2], work[3]
    shi, swi, sui, svi = work[4], work[5], work[6], work[7]
    shj, swj, suj, svj = work[8], work[9], work[10], work[11]
    lo, hi = max(i0 - 2, 0), min(i1 + 2, ni)
    for i in range(lo, hi):
        for j in range(nj):
            depth = h[i, j]
            w[i, j] = bed[i, j] + depth
            if depth > DRY_M:
                d4 = depth**4
                scale = math.sqrt(2.0) * depth / math.sqrt(d4 + max(d4, FILM_M**4))
                u[i, j], v[i, j] = scale * hu[i, j], scale * hv[i, j]
            else:
                u[i, j], v[i, j] = 0.0, 0.0
    for i in range(lo, hi):
        for j in range(nj):
            out[0, i, j], out[1, i, j], out[2, i, j] = 0.0, 0.0, 0.0
            shi[i, j], swi[i, j], sui[i, j], svi[i, j] = 0.0, 0.0, 0.0, 0.0
            shj[i, j], swj[i, j], suj[i, j], svj[i, j] = 0.0, 0.0, 0.0, 0.0
            k[i, j] = k_fixed[i, j]
            if h[i, j] <= DRY_M:
                continue
            wet_m, wet_p = i > 0 and h[i - 1, j] > DRY_M, i < ni - 1 and h[i + 1, j] > DRY_M
            if 0 < i < ni - 1:
                shi[i, j] = _limited(h[i, j] - h[i - 1, j], h[i + 1, j] - h[i, j], sharp)
                swi[i, j] = _limited(w[i, j] - w[i - 1, j], w[i + 1, j] - w[i, j], sharp)
                if speed_slopes and wet_m and wet_p:
                    sui[i, j] = _limited(u[i, j] - u[i - 1, j], u[i + 1, j] - u[i, j], sharp)
                    svi[i, j] = _limited(v[i, j] - v[i - 1, j], v[i + 1, j] - v[i, j], sharp)
            wet_b, wet_a = j > 0 and h[i, j - 1] > DRY_M, j < nj - 1 and h[i, j + 1] > DRY_M
            if 0 < j < nj - 1:
                shj[i, j] = _limited(h[i, j] - h[i, j - 1], h[i, j + 1] - h[i, j], sharp)
                swj[i, j] = _limited(w[i, j] - w[i, j - 1], w[i, j + 1] - w[i, j], sharp)
                if speed_slopes and wet_b and wet_a:
                    suj[i, j] = _limited(u[i, j] - u[i, j - 1], u[i, j + 1] - u[i, j], sharp)
                    svj[i, j] = _limited(v[i, j] - v[i, j - 1], v[i, j + 1] - v[i, j], sharp)
            if surface_form:
                k[i, j] = _surface_factor(h, bed, grad_bed, inverse, i, j)
    outflow = 0.0
    # edges across the valley, between (i - 1, j) and (i, j); i = 0 is a wall, i = ni lets out
    for i in range(lo, hi + 1):
        for j in range(nj):
            a, b = i - 1, i
            if i == 0:
                if h[0, j] <= DRY_M:
                    continue
            elif i == ni:
                if h[ni - 1, j] <= DRY_M:
                    continue
            elif h[a, j] <= DRY_M and h[b, j] <= DRY_M:
                continue
            nx, ny, length = edge_i[0, i, j], edge_i[1, i, j], edge_i[2, i, j]
            if i > 0:
                hl, wl = h[a, j] + 0.5 * shi[a, j], w[a, j] + 0.5 * swi[a, j]
                ul, vl = u[a, j] + 0.5 * sui[a, j], v[a, j] + 0.5 * svi[a, j]
                unl, utl = ul * nx + vl * ny, vl * nx - ul * ny
            if i < ni:
                hr, wr = h[b, j] - 0.5 * shi[b, j], w[b, j] - 0.5 * swi[b, j]
                ur, vr = u[b, j] - 0.5 * sui[b, j], v[b, j] - 0.5 * svi[b, j]
                unr, utr = ur * nx + vr * ny, vr * nx - ur * ny
            if i == 0:
                hl, wl, unl, utl = hr, wr, -unr, utr
                gf = g * k[b, j]
            elif i == ni:
                hr, wr, unr, utr = hl, wl, unl, utl
                gf = g * k[a, j]
            else:
                gf = 0.5 * g * (k[a, j] + k[b, j])
            top = max(wl - hl, wr - hr)
            cut_l, cut_r = max(0.0, wl - top), max(0.0, wr - top)
            mass, push, slide = _flux(cut_l, unl, utl, cut_r, unr, utr, gf, contact)
            if i > 0:
                own = push - 0.5 * gf * cut_l * cut_l
                lean = 0.5 * g * k[a, j] * (hl + h[a, j]) * (wl - w[a, j])
                out[0, a, j] -= length * mass
                out[1, a, j] -= length * ((own + lean) * nx - slide * ny)
                out[2, a, j] -= length * ((own + lean) * ny + slide * nx)
            if i < ni:
                own = push - 0.5 * gf * cut_r * cut_r
                lean = 0.5 * g * k[b, j] * (hr + h[b, j]) * (wr - w[b, j])
                out[0, b, j] += length * mass
                out[1, b, j] += length * ((own + lean) * nx - slide * ny)
                out[2, b, j] += length * ((own + lean) * ny + slide * nx)
            else:
                outflow += length * mass
    # edges along the valley, between (i, j - 1) and (i, j); both sides of the mesh are walls
    for i in range(lo, hi):
        for j in range(nj + 1):
            a, b = j - 1, j
            if j == 0:
                if h[i, 0] <= DRY_M:
                    continue
            elif j == nj:
                if h[i, nj - 1] <= DRY_M:
                    continue
            elif h[i, a] <= DRY_M and h[i, b] <= DRY_M:
                continue
            nx, ny, length = edge_j[0, i, j], edge_j[1, i, j], edge_j[2, i, j]
            if j > 0:
                hl, wl = h[i, a] + 0.5 * shj[i, a], w[i, a] + 0.5 * swj[i, a]
                ul, vl = u[i, a] + 0.5 * suj[i, a], v[i, a] + 0.5 * svj[i, a]
                unl, utl = ul * nx + vl * ny, vl * nx - ul * ny
            if j < nj:
                hr, wr = h[i, b] - 0.5 * shj[i, b], w[i, b] - 0.5 * swj[i, b]
                ur, vr = u[i, b] - 0.5 * suj[i, b], v[i, b] - 0.5 * svj[i, b]
                unr, utr = ur * nx + vr * ny, vr * nx - ur * ny
            if j == 0:
                hl, wl, unl, utl = hr, wr, -unr, utr
                gf = g * k[i, b]
            elif j == nj:
                hr, wr, unr, utr = hl, wl, -unl, utl
                gf = g * k[i, a]
            else:
                gf = 0.5 * g * (k[i, a] + k[i, b])
            top = max(wl - hl, wr - hr)
            cut_l, cut_r = max(0.0, wl - top), max(0.0, wr - top)
            mass, push, slide = _flux(cut_l, unl, utl, cut_r, unr, utr, gf, contact)
            if j > 0:
                own = push - 0.5 * gf * cut_l * cut_l
                lean = 0.5 * g * k[i, a] * (hl + h[i, a]) * (wl - w[i, a])
                out[0, i, a] -= length * mass
                out[1, i, a] -= length * ((own + lean) * nx - slide * ny)
                out[2, i, a] -= length * ((own + lean) * ny + slide * nx)
            if j < nj:
                own = push - 0.5 * gf * cut_r * cut_r
                lean = 0.5 * g * k[i, b] * (hr + h[i, b]) * (wr - w[i, b])
                out[0, i, b] += length * mass
                out[1, i, b] += length * ((own + lean) * nx - slide * ny)
                out[2, i, b] += length * ((own + lean) * ny + slide * nx)
    for i in range(lo, hi):
        for j in range(nj):
            out[0, i, j] /= area[i, j]
            out[1, i, j] /= area[i, j]
            out[2, i, j] /= area[i, j]
    return outflow


@_compiled
def _rub(
    h: F64,
    hu: F64,
    hv: F64,
    bed: F64,
    cos_ground: F64,
    grad_bed: F64,
    inverse: F64,
    side_friction: bool,
    mu: float,
    xi: float,
    dt: float,
    i0: int,
    i1: int,
) -> None:
    """Voellmy friction over `dt` by the exact solution of `dV/dt = -(A + B V^2)`.

    As v0.7.0 has it: `A = mu g cos(theta)`, `B = g / (xi h)`. With `side_friction`, the stress
    on the ground times the area of ground, as `SIDE_SLOPE_PLAN.md` derives it:
    `A = mu g k^2 / cos(theta)`, `B = g k / (xi h cos(theta))`, `k` the surface factor. On an open
    sheet the two are the same; in a valley that the flow fills the second is larger.
    """
    ni, nj = h.shape
    for i in range(max(i0 - 2, 0), min(i1 + 2, ni)):
        for j in range(nj):
            depth = h[i, j]
            if depth <= DRY_M:
                hu[i, j], hv[i, j] = 0.0, 0.0
                continue
            speed = math.hypot(hu[i, j], hv[i, j]) / depth
            if speed <= 0.0:
                continue
            hold = mu * GRAVITY * cos_ground[i, j]
            drag = GRAVITY / (xi * depth) if math.isfinite(xi) else 0.0
            if side_friction:
                k = _surface_factor(h, bed, grad_bed, inverse, i, j)
                hold = mu * GRAVITY * k * k / cos_ground[i, j]
                drag *= k / cos_ground[i, j]
            if hold > 0.0 and drag > 0.0:
                angle = math.atan(speed * math.sqrt(drag / hold)) - math.sqrt(hold * drag) * dt
                after = math.sqrt(hold / drag) * math.tan(angle) if angle > 0.0 else 0.0
            elif drag > 0.0:
                after = speed / (1.0 + drag * speed * dt)
            else:
                after = max(0.0, speed - hold * dt)
            hu[i, j] *= after / speed
            hv[i, j] *= after / speed


@_compiled
def _advance(
    h: F64,
    hu: F64,
    hv: F64,
    bed: F64,
    area: F64,
    edge_i: F64,
    edge_j: F64,
    size: F64,
    k_fixed: F64,
    cos_ground: F64,
    grad_bed: F64,
    inverse: F64,
    surface_form: bool,
    side_friction: bool,
    contact: bool,
    speed_slopes: bool,
    mu: float,
    xi: float,
    cfl: float,
    sharp: float,
    t: float,
    t_stop: float,
    i0: int,
    i1: int,
    marks: F64,
    arrival: F64,
    peak: F64,
    work: F64,
    counts: F64,
) -> tuple[float, int, int]:
    """Steps until `t_stop`. `counts`: steps, volume let out, volume made up by clipping."""
    ni, nj = h.shape
    g = GRAVITY
    rate, first, h1, hu1, hv1 = work[12:15], work[15:18], work[18], work[19], work[20]
    while t < t_stop:
        lo, hi = max(i0 - 2, 0), min(i1 + 2, ni)
        fastest = 0.0
        for i in range(lo, hi):
            for j in range(nj):
                depth = h[i, j]
                if depth <= DRY_M:
                    continue
                d4 = depth**4
                scale = math.sqrt(2.0) * depth / math.sqrt(d4 + max(d4, FILM_M**4))
                u, v = scale * hu[i, j], scale * hv[i, j]
                c = math.sqrt(g * depth)
                ui = abs(u * edge_i[0, i, j] + v * edge_i[1, i, j])
                uj = abs(u * edge_j[0, i, j] + v * edge_j[1, i, j])
                fastest = max(fastest, (ui + c) / size[0, i, j] + (uj + c) / size[1, i, j])
        if fastest <= 0.0:
            t = t_stop
            break
        dt = min(cfl / fastest, t_stop - t)
        _rub(h, hu, hv, bed, cos_ground, grad_bed, inverse, side_friction, mu, xi, 0.5 * dt, i0, i1)
        out0 = _rates(
            h, hu, hv, bed, area, edge_i, edge_j, k_fixed, grad_bed, inverse,
            surface_form, contact, speed_slopes, sharp, i0, i1, work, rate,
        )  # fmt: skip
        for i in range(lo, hi):
            for j in range(nj):
                first[0, i, j], first[1, i, j], first[2, i, j] = (
                    rate[0, i, j],
                    rate[1, i, j],
                    rate[2, i, j],
                )
                h1[i, j] = h[i, j] + dt * rate[0, i, j]
                hu1[i, j] = hu[i, j] + dt * rate[1, i, j]
                hv1[i, j] = hv[i, j] + dt * rate[2, i, j]
                if h1[i, j] < 0.0:
                    counts[2] -= h1[i, j] * area[i, j]
                    h1[i, j] = 0.0
                if h1[i, j] <= DRY_M:
                    hu1[i, j], hv1[i, j] = 0.0, 0.0
        i0a, i1a = max(i0 - 1, 0), min(i1 + 1, ni)
        out1 = _rates(
            h1, hu1, hv1, bed, area, edge_i, edge_j, k_fixed, grad_bed, inverse,
            surface_form, contact, speed_slopes, sharp, i0a, i1a, work, rate,
        )  # fmt: skip
        for i in range(lo, hi):
            for j in range(nj):
                h[i, j] += 0.5 * dt * (first[0, i, j] + rate[0, i, j])
                hu[i, j] += 0.5 * dt * (first[1, i, j] + rate[1, i, j])
                hv[i, j] += 0.5 * dt * (first[2, i, j] + rate[2, i, j])
                if h[i, j] < 0.0:
                    counts[2] -= h[i, j] * area[i, j]
                    h[i, j] = 0.0
                if h[i, j] <= DRY_M:
                    hu[i, j], hv[i, j] = 0.0, 0.0
        _rub(h, hu, hv, bed, cos_ground, grad_bed, inverse, side_friction, mu, xi, 0.5 * dt, i0, i1)
        t += dt
        counts[0] += 1.0
        counts[1] += 0.5 * dt * (out0 + out1)
        for i in range(lo, hi):
            for j in range(nj):
                depth = h[i, j]
                if depth > peak[i, j]:
                    peak[i, j] = depth
                for m in range(marks.shape[0]):
                    if depth > marks[m] and math.isnan(arrival[m, i, j]):
                        arrival[m, i, j] = t
        while i1 < ni:
            wet = False
            for j in range(nj):
                if h[min(i1, ni - 1), j] > 0.0:
                    wet = True
                    break
            if not wet:
                break
            i1 += 1
        while i0 > 0:
            wet = False
            for j in range(nj):
                if h[i0 - 1, j] > 0.0:
                    wet = True
                    break
            if not wet:
                break
            i0 -= 1
    return t, i0, i1


@dataclass
class Outcome:
    """What a run of the reference ends with."""

    time_s: float
    h: F64
    hu: F64
    hv: F64
    arrival_s: dict[float, F64]
    """First time the depth passed each mark, by cell; NaN where it never did."""
    peak_depth: F64
    steps: int
    volume_start_m3: float
    volume_end_m3: float
    volume_out_m3: float
    volume_clipped_m3: float
    """Water made up by setting a negative depth to zero. Anything but zero is a fault."""
    touched_a_side: bool
    """Water reached a side of the mesh, which is a wall that the valley does not have."""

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
    form: str | F64 = "ground",
    side_friction: bool = False,
    contact: bool = True,
    speed_slopes: bool = True,
    hu0: F64 | None = None,
    hv0: F64 | None = None,
    cfl: float = 0.3,
    sharp: float = 1.3,
    marks: tuple[float, ...] = (0.02,),
    every_s: float | None = None,
    watch: Callable[[float, F64, F64, F64], bool | None] | None = None,
) -> Outcome:
    """Run from `h0` (and a momentum, if given) to `t_end`.

    `form` is `ground`, `surface`, `valley`, or an array of the factor by cell. `side_friction`
    takes the friction by the area of ground (see `_rub`); it is off in every form of the plan.
    `contact=False` is plain HLL (see `_flux`) and `speed_slopes=False` takes the velocities as
    constant in a cell, as `solver.py` does: two diagnostics.
    `watch` is called with `(t, h, hu, hv)` at the start, every `every_s` seconds and at the end;
    it must not change them, and the run ends early if it returns True.
    """
    ni, nj = mesh.shape
    h = np.ascontiguousarray(h0, dtype=np.float64).copy()
    hu = np.zeros_like(h) if hu0 is None else np.ascontiguousarray(hu0, dtype=np.float64).copy()
    hv = np.zeros_like(h) if hv0 is None else np.ascontiguousarray(hv0, dtype=np.float64).copy()
    if h.shape != (ni, nj) or (h < 0.0).any():
        raise ValueError("the depth must have the mesh's shape and no negative value")
    if isinstance(form, str):
        if form not in FORMS:
            raise ValueError(f"form must be one of {FORMS} or an array, not {form!r}")
        k_fixed = {"ground": mesh.cos_ground, "valley": mesh.cos_valley}.get(form, np.ones_like(h))
    else:
        k_fixed = np.ascontiguousarray(form, dtype=np.float64)
    surface_form = isinstance(form, str) and form == "surface"
    levels = np.asarray(marks, dtype=np.float64)
    arrival = np.full((len(levels), ni, nj), np.nan)
    for m, level in enumerate(levels):
        arrival[m][h > level] = 0.0
    peak = h.copy()
    work = np.zeros((21, ni, nj))
    counts = np.zeros(3)
    wet = np.flatnonzero((h > 0.0).any(axis=1))
    i0, i1 = (int(wet[0]), int(wet[-1]) + 1) if wet.size else (0, 0)
    start = float((h * mesh.area).sum())
    t = 0.0
    if watch is not None:
        watch(t, h, hu, hv)
    while t < t_end and i1 > i0:
        t_stop = t_end if every_s is None else min(t_end, t + every_s)
        t, i0, i1 = _advance(
            h, hu, hv, mesh.bed, mesh.area, mesh.edge_i, mesh.edge_j, mesh.size,
            np.ascontiguousarray(k_fixed), mesh.cos_ground, mesh.grad_bed, mesh.inverse,
            surface_form, side_friction, contact, speed_slopes, mu, xi, cfl, sharp, t, t_stop,
            i0, i1,
            levels, arrival, peak, work, counts,
        )  # fmt: skip
        if watch is not None and watch(t, h, hu, hv):
            break
    return Outcome(
        time_s=t,
        h=h,
        hu=hu,
        hv=hv,
        arrival_s={float(level): arrival[m] for m, level in enumerate(levels)},
        peak_depth=peak,
        steps=int(counts[0]),
        volume_start_m3=start,
        volume_end_m3=float((h * mesh.area).sum()),
        volume_out_m3=float(counts[1]),
        volume_clipped_m3=float(counts[2]),
        touched_a_side=bool((peak[:, 0] > DRY_M).any() or (peak[:, -1] > DRY_M).any()),
    )


def speeds(h: F64, hu: F64, hv: F64) -> tuple[F64, F64]:
    """The velocity as the scheme reads it from depth and momentum."""
    d4 = h**4
    scale = np.where(h > DRY_M, math.sqrt(2.0) * h / np.sqrt(d4 + np.maximum(d4, FILM_M**4)), 0.0)
    return scale * hu, scale * hv
