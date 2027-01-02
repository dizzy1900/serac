"""Cases with known answers for `valley_reference`, and the made-up valleys it is compared on.

**Research code that nothing uses. NOT r.avaflow.** Every bed here is made up; none is real ground
and none is a bed of the Langtang corridor. The closed forms are the author's own algebra (an AI
agent's), written from the equations in `valley_reference`; each says where it comes from. The
plan is `reports/runout/VALLEY_REFERENCE_PLAN.md`, section 4 (T1 to T12) and section 6.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from serac.models.runout import valley_reference as vr
from serac.models.runout.params import GRAVITY

F64 = NDArray[np.float64]
G = GRAVITY


def straight(x: F64) -> F64:
    return np.zeros_like(x)


def _strip(length: float, cell: float, bed: Callable[[F64, F64], F64]) -> vr.Mesh:
    """Two cells across: a flow along a line."""
    return vr.mesh_along(straight, bed, length=length, half_width=cell, along_m=cell, across_m=cell)


def arrival_at(along: F64, times: F64, stations: Sequence[float]) -> list[float | None]:
    """When the front passed each station, read between cell centres along the line.

    `times` holds, by cell, the first time the depth passed a mark (NaN: never). Cells at the same
    place along the line (a column across the valley) count as one place, reached when the first
    of them is. The front is at or beyond a place once any place at or beyond it has been reached.

    Until a second agent found it, cells of one column were not taken together, and a station
    between two columns could be read from a bank cell of the column before: late by up to the
    travel over one cell.
    """
    order = np.argsort(along.ravel(), kind="stable")
    sorted_along = np.round(along.ravel()[order], 6)
    sorted_times = np.where(np.isnan(times.ravel()[order]), np.inf, times.ravel()[order])
    a, first = np.unique(sorted_along, return_index=True)
    t = np.minimum.reduceat(sorted_times, first)
    beyond = np.minimum.accumulate(t[::-1])[::-1]
    found: list[float | None] = []
    for station in stations:
        at = int(np.searchsorted(a, station))
        if at == 0 or at >= len(a) or not math.isfinite(beyond[at]):
            found.append(None)
        elif not math.isfinite(beyond[at - 1]):
            found.append(float(beyond[at]))
        else:
            share = (station - a[at - 1]) / (a[at] - a[at - 1])
            found.append(float(beyond[at - 1] + share * (beyond[at] - beyond[at - 1])))
    return found


# -- T1: water at rest -----------------------------------------------------------------------


def rest(form: str, bent: bool, steps_s: float = 20.0) -> dict[str, float]:
    """A lake 20 m deep in a V with sides of 1.0 that falls by 5 %, dry banks above it."""

    def bed(x: F64, y: F64) -> F64:
        return 0.05 * (600.0 - x) + np.abs(y)

    def wavy(x: F64) -> F64:
        return 30.0 * np.sin(2.0 * np.pi * x / 300.0)

    mesh = vr.mesh_along(
        wavy if bent else straight, bed, length=600.0, half_width=60.0, along_m=6.0, across_m=2.0
    )
    out = vr.run(mesh, np.maximum(25.0 - mesh.bed, 0.0), t_end=steps_s, form=form)
    u, v = vr.speeds(out.h, out.hu, out.hv)
    return {
        "steps": float(out.steps),
        "largest_speed_m_s": float(np.hypot(u, v).max()),
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
        "wet_cells": float((out.h > vr.DRY_M).sum()),
        "dry_cells": float((out.h <= vr.DRY_M).sum()),
    }


# -- T2: Ritter ------------------------------------------------------------------------------


def ritter(cells: int) -> dict[str, float]:
    """10 m of water behind a dam on a level dry floor, no friction, after 30 s."""
    length, h0, t = 2000.0, 10.0, 30.0
    mesh = _strip(length, length / cells, lambda x, y: np.zeros_like(x))
    out = vr.run(mesh, np.where(mesh.x < 1000.0, h0, 0.0), t_end=t)
    x, c0 = mesh.x[:, 0], math.sqrt(G * h0)
    exact = np.where(
        x < 1000.0 - c0 * t,
        h0,
        np.where(x > 1000.0 + 2.0 * c0 * t, 0.0, (2.0 * c0 - (x - 1000.0) / t) ** 2 / (9.0 * G)),
    )
    mark = 0.05 * h0
    place = _crossing(x, out.h[:, 0], mark)
    exact_place = 1000.0 + (2.0 * c0 - 3.0 * math.sqrt(G * mark)) * t
    return {
        "cell_m": length / cells,
        "l1_depth_m": float(np.abs(out.h[:, 0] - exact).mean()),
        "place_of_5_percent_error": (place - exact_place) / (exact_place - 1000.0),
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
    }


def _crossing(x: F64, h: F64, mark: float) -> float:
    """The last place along `x` where `h` falls through `mark`, read between cell centres."""
    above = np.flatnonzero(h > mark)
    i = int(above[-1])
    if i + 1 >= len(x):
        return float(x[i])
    return float(x[i] + (h[i] - mark) / (h[i] - h[i + 1]) * (x[i + 1] - x[i]))


# -- T3: Stoker ------------------------------------------------------------------------------


def stoker_exact(h_left: float, h_right: float) -> tuple[float, float, float]:
    """Depth and speed between the fan and the bore, and the bore's speed.

    Across the fan `u + 2c` is kept; across the bore mass and momentum are. Solved by halving.
    """

    def gap(hm: float) -> float:
        fan = 2.0 * (math.sqrt(G * h_left) - math.sqrt(G * hm))
        bore = (hm - h_right) * math.sqrt(0.5 * G * (hm + h_right) / (hm * h_right))
        return fan - bore

    low, high = h_right, h_left
    for _ in range(200):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if gap(mid) > 0.0 else (low, mid)
    hm = 0.5 * (low + high)
    um = 2.0 * (math.sqrt(G * h_left) - math.sqrt(G * hm))
    return hm, um, um * hm / (hm - h_right)


def stoker(cells: int) -> dict[str, float]:
    """10 m behind a dam, 2 m of still water below it, after 40 s."""
    length, t = 2000.0, 40.0
    hm, um, bore = stoker_exact(10.0, 2.0)
    mesh = _strip(length, length / cells, lambda x, y: np.zeros_like(x))
    out = vr.run(mesh, np.where(mesh.x < 1000.0, 10.0, 2.0), t_end=t)
    x, h = mesh.x[:, 0], out.h[:, 0]
    place = _crossing(x, h, 0.5 * (hm + 2.0))
    shelf = (x > 1000.0 + (um - math.sqrt(G * hm)) * t + 0.25 * bore * t) & (
        x < 1000.0 + 0.75 * bore * t
    )
    return {
        "cell_m": length / cells,
        "bore_speed_error": (place - 1000.0) / t / bore - 1.0,
        "bore_height_error": float(h[shelf].mean()) / hm - 1.0,
        "mass_error": out.mass_error,
    }


# -- T4: dam break on a slope with Coulomb friction ---------------------------------------------


def slope_dam_break(cells: int) -> dict[str, float]:
    """10 m behind a dam on a plane that falls by 20 %, `mu = 0.1`, form `ground`, after 15 s.

    With `k = cos(theta)` constant, every part of the flow gains speed at
    `m = g cos(theta) (tan(theta) - mu)` and the pressure has gravity `g cos(theta)`. In a frame
    that falls with `m t^2 / 2` the flow is Ritter's (Mangeney et al. 2000,
    doi:10.1007/s000240050018, for slope-normal depth; here for vertical depth by the same step).
    """
    length, x0, h0, t, fall, mu = 1000.0, 400.0, 10.0, 15.0, 0.2, 0.1
    cos = 1.0 / math.sqrt(1.0 + fall * fall)
    mesh = _strip(length, length / cells, lambda x, y: fall * (length - x))
    out = vr.run(mesh, np.where(mesh.x < x0, h0, 0.0), t_end=t, mu=mu, form="ground")
    x, h = mesh.x[:, 0], out.h[:, 0]
    gain, ge = G * cos * (fall - mu), G * cos
    c0, moved = math.sqrt(ge * h0), 0.5 * gain * t * t
    run_m = 2.0 * c0 * t + moved

    def exact(mark: float) -> float:
        return x0 + moved + (2.0 * c0 - 3.0 * math.sqrt(ge * mark)) * t

    return {
        "cell_m": length / cells,
        "front_error_of_run": (_crossing(x, h, 0.05 * h0) - exact(0.05 * h0)) / run_m,
        "upper_edge_error_of_run": (_crossing(x, h, 0.95 * h0) - exact(0.95 * h0)) / run_m,
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
    }


# -- T5: Thacker's bowl ------------------------------------------------------------------------


def bowl(cells: int, periods: float = 3.0) -> dict[str, float]:
    """A flat surface that swings round a bowl `b = h0 (r^2 / a^2 - 1)`; exact at all times.

    `h + b = eta h0 / a^2 (2 x cos(wt) + 2 y sin(wt) - eta)`, `U = eta w (-sin(wt), cos(wt))`,
    `w = sqrt(2 g h0) / a` (Thacker 1981, doi:10.1017/s0022112081001882; the form is that of
    Delestre et al. 2013, doi:10.1002/fld.3865). It satisfies the equations with `k = 1`, which
    the author checked by putting it in.
    """
    a, h0, eta, half = 100.0, 10.0, 50.0, 200.0
    omega = math.sqrt(2.0 * G * h0) / a

    def bed(x: F64, y: F64) -> F64:
        return h0 * ((x * x + y * y) / (a * a) - 1.0)

    def depth(x: F64, y: F64, t: float) -> F64:
        level = (
            eta
            * h0
            / (a * a)
            * (2.0 * x * math.cos(omega * t) + 2.0 * y * math.sin(omega * t) - eta)
        )
        return np.maximum(level - bed(x, y), 0.0)

    mesh = vr.mesh_along(
        straight,
        bed,
        length=half,
        start=-half,
        half_width=half,
        along_m=2.0 * half / cells,
        across_m=2.0 * half / cells,
    )
    start = depth(mesh.x, mesh.y, 0.0)
    t_end = periods * 2.0 * math.pi / omega
    out = vr.run(
        mesh,
        start,
        t_end=t_end,
        hu0=np.zeros_like(start),
        hv0=start * eta * omega,
        form=np.ones_like(start),
    )
    exact = depth(mesh.x, mesh.y, t_end)
    return {
        "cell_m": 2.0 * half / cells,
        "l1_depth_m": float(np.abs(out.h - exact).sum() / max(int((exact > 0.0).sum()), 1)),
        "l1_over_mean_depth": float(np.abs(out.h - exact).sum() / exact.sum()),
        "mass_error": out.mass_error,
        "clipped_m3": out.volume_clipped_m3,
    }


# -- T6 to T9: a V with a known section ----------------------------------------------------------


def _v_canal(
    side: float, fall: float, length: float, along_m: float, across_m: float, level: float
) -> vr.Mesh:
    def bed(x: F64, y: F64) -> F64:
        return fall * (length - x) + side * np.abs(y)

    return vr.mesh_along(
        straight,
        bed,
        length=length,
        half_width=1.25 * level / side,
        along_m=along_m,
        across_m=across_m,
    )


def factor_in_a_filled_v(form: str, side: float, fall: float) -> float:
    """What each form gives where the surface is level across and falls with the valley."""
    if form == "ground":
        return 1.0 / math.sqrt(1.0 + fall * fall + side * side)
    return 1.0 / math.sqrt(1.0 + fall * fall)


def uniform_v(side: float, form: str, across_m: float) -> dict[str, float]:
    """Flow 20 m deep in a V that falls by 5 %, the same all along: discharge after 60 s.

    Columns do not drag each other in these equations, so each follows
    `dV/dt = a - B V^2`, `a = g (k S - mu cos(theta))`, `B = g / (xi h)`, whose solution from `V0`
    is `sqrt(a/B) tanh(sqrt(a B) t + atanh(V0 sqrt(B/a)))`. Started at half the steady speed. The
    discharge is the integral of `h V` over the triangle, taken here by the midpoint rule on
    20,000 strips. The steady value, for comparison, is `2 sqrt(xi a / g) (2/5) H^(5/2) / side`.

    `form` may also be `surface, side friction`: then `a = g (k S - mu k^2 / cos(theta))` and
    `B = g k / (xi h cos(theta))`, the friction by the area of ground.
    """
    fall, depth, mu, xi, length, t = 0.05, 20.0, 0.03, 800.0, 7000.0, 60.0
    mesh = _v_canal(side, fall, length, 50.0, across_m, depth)
    h = np.maximum(depth - side * np.abs(mesh.y), 0.0)
    by_area = form == "surface, side friction"
    k = factor_in_a_filled_v("surface" if by_area else form, side, fall)
    cos = 1.0 / math.sqrt(1.0 + fall * fall + side * side)
    gain = G * (k * fall - mu * (k * k / cos if by_area else cos))
    xi_here = xi * cos / k if by_area else xi
    out = vr.run(
        mesh,
        h,
        t_end=t,
        mu=mu,
        xi=xi,
        form="surface" if by_area else form,
        side_friction=by_area,
        hu0=0.5 * h * np.sqrt(xi_here * gain / G * h),
    )
    i = mesh.shape[0] // 2
    found = float((out.hu[i] * mesh.size[1, i]).sum())
    strips = depth * (np.arange(20000) + 0.5) / 20000.0
    drag = G / (xi_here * strips)
    speed = np.sqrt(gain / drag) * np.tanh(np.sqrt(gain * drag) * t + math.atanh(0.5))
    exact = 2.0 * float((strips * speed).sum()) * (depth / 20000.0) / side
    steady = 2.0 * math.sqrt(xi_here * gain / G) * 0.4 * depth**2.5 / side
    return {
        "across_m": across_m,
        "discharge_ratio": found / exact,
        "exact_over_steady": exact / steady,
        "mass_error": out.mass_error,
    }


def slug(side: float, form: str, across_m: float) -> dict[str, float]:
    """A slug from rest in a V that falls by 5 %, no friction: speed after 20 s over `g k S t`."""
    fall, depth, length, t = 0.05, 20.0, 2000.0, 20.0
    mesh = _v_canal(side, fall, length, 4.0 * across_m, across_m, depth)
    h = np.where(
        (mesh.x > 400.0) & (mesh.x < 1600.0), np.maximum(depth - side * np.abs(mesh.y), 0.0), 0.0
    )
    out = vr.run(mesh, h, t_end=t, form=form)
    u, _ = vr.speeds(out.h, out.hu, out.hv)
    mid = (np.abs(mesh.x - 1000.0 - 0.5 * G * fall * t * t) < 60.0) & (out.h > 0.5 * depth)
    exact = G * factor_in_a_filled_v(form, side, fall) * fall * t
    return {
        "across_m": across_m,
        "speed_ratio": float(u[mid].mean()) / exact,
        "mass_error": out.mass_error,
    }


def hump(side: float, form: str, across_m: float, long_m: float = 300.0) -> dict[str, float]:
    """A hump of 0.02 m on still water 40 m deep in a level V: its speed over `sqrt(g k A / B)`.

    That speed is for a wave that is long against the width of the water, `80 / side` m here.
    `long_m` is the length over which the hump falls to 1/e.
    """
    depth, length, cell = 40.0, 9000.0, 20.0
    mesh = _v_canal(side, 0.0, length, cell, across_m, depth + 1.0)
    level = depth + 0.02 * np.exp(-(((mesh.x - 1500.0) / long_m) ** 2))
    h = np.maximum(level - side * np.abs(mesh.y), 0.0)
    places: list[float] = []
    k = 1.0 / math.sqrt(1.0 + side * side) if form == "ground" else 1.0
    exact = math.sqrt(G * k * depth / 2.0)

    def watch(t: float, now: F64, hu: F64, hv: F64) -> None:
        # the half that runs on; the other half comes back from the upper wall far behind it
        line = now[:, now.shape[1] // 2]
        i = int(np.argmax(np.where(mesh.x[:, 0] > 1500.0 + 0.6 * exact * t, line, 0.0)))
        left, here, right = line[i - 1], line[i], line[i + 1]
        places.append(
            float(mesh.x[i, 0] + 0.5 * (left - right) / (left - 2.0 * here + right) * cell)
        )

    out = vr.run(mesh, h, t_end=300.0, form=form, every_s=150.0, watch=watch)
    return {
        "across_m": across_m,
        "hump_m": long_m,
        "speed_ratio": (places[2] - places[1]) / 150.0 / exact,
        "mass_error": out.mass_error,
    }


def v_dam_break(side: float, across_m: float, t: float = 30.0) -> dict[str, float]:
    """20 m behind a dam in a level dry V, no friction, form `surface`, after `t` seconds.

    For a triangle the wave speed is `c = sqrt(g h / 2)` and `u + 4c` is kept along the fan, so
    `c = (4 c0 - x / t) / 5`: depth 16/25 at the dam, and the wave upstream at `c0` (the values of
    Wang et al. 2020, doi:10.1061/(asce)hy.1943-7900.0001808). Exact for the section; the flow in
    two dimensions comes to it as the wave gets long against the width.
    """
    depth, length, x0 = 20.0, 100.0 * t, 50.0 * t
    mesh = _v_canal(side, 0.0, length, 4.0 * across_m, across_m, depth)
    h = np.where(mesh.x < x0, np.maximum(depth - side * np.abs(mesh.y), 0.0), 0.0)
    out = vr.run(mesh, h, t_end=t, form="surface")
    x, mid = mesh.x[:, 0], out.h[:, mesh.shape[1] // 2]
    line = np.where(mid > 0.0, mid + 0.5 * side * mesh.size[1, 0, 0], 0.0)
    c0 = math.sqrt(G * depth / 2.0)
    i = int(np.argmin(np.abs(x - x0)))
    first = int(np.flatnonzero(line < 0.9 * depth)[0])
    upstream = float(
        x[first - 1]
        + (line[first - 1] - 0.9 * depth)
        / (line[first - 1] - line[first])
        * (x[first] - x[first - 1])
    )
    fan = (x - x0 > -0.9 * c0 * t) & (x - x0 < 3.0 * c0 * t)
    exact = 2.0 * ((4.0 * c0 - (x - x0) / t) / 5.0) ** 2 / G
    return {
        "across_m": across_m,
        "after_s": t,
        "depth_at_the_dam_ratio": float(0.5 * (line[i - 1] + line[i])) / (0.64 * depth),
        "upstream_wave_ratio": (x0 - upstream) / ((5.0 * math.sqrt(0.9) - 4.0) * c0 * t),
        "l1_in_the_fan_over_depth": float(np.abs(line - exact)[fan].mean()) / depth,
        "mass_error": out.mass_error,
    }


# -- T11: the order, from meshes alone ---------------------------------------------------------


def smooth_wave(cells: int) -> tuple[vr.Mesh, F64]:
    """A hump on water 5 m deep over a smooth mound, on a mesh that bends, after 6 s."""

    def bed(x: F64, y: F64) -> F64:
        return 2.0 * np.exp(-(((x - 230.0) ** 2 + (y - 10.0) ** 2) / 60.0**2))

    def wavy(x: F64) -> F64:
        return 10.0 * np.sin(2.0 * np.pi * x / 400.0)

    mesh = vr.mesh_along(
        wavy, bed, length=400.0, half_width=100.0, along_m=400.0 / cells, across_m=400.0 / cells
    )
    level = 5.0 + 0.5 * np.exp(-(((mesh.x - 150.0) ** 2 + mesh.y**2) / 40.0**2))
    return mesh, vr.run(mesh, level - mesh.bed, t_end=6.0, form=np.ones_like(level)).h + mesh.bed


def measured_order(coarsest: int = 40) -> dict[str, float]:
    """The order in L1 from three and from four meshes, each twice as fine as the one before."""
    levels = [smooth_wave(coarsest * 2**n) for n in range(4)]

    def coarsen(mesh: vr.Mesh, s: F64) -> F64:
        wa = s * mesh.area
        total = wa[0::2, 0::2] + wa[1::2, 0::2] + wa[0::2, 1::2] + wa[1::2, 1::2]
        a = mesh.area
        return np.asarray(total / (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]))

    steps = [float(np.abs(coarsen(*levels[n + 1]) - levels[n][1]).mean()) for n in range(3)]
    return {
        "difference_1_m": steps[0],
        "difference_2_m": steps[1],
        "difference_3_m": steps[2],
        "order_coarse": math.log2(steps[0] / steps[1]),
        "order_fine": math.log2(steps[1] / steps[2]),
    }


# -- the valleys of the comparison -------------------------------------------------------------


@dataclass(frozen=True)
class Valley:
    """A made-up valley: a line in the map, a floor that falls along it and sides across it."""

    key: str
    what: str
    fall: float
    release_m: float
    side: Callable[[F64], F64]
    """Height of the side above the floor, by distance from the line."""
    reach_m: float
    """Half-width that the release fills."""
    bend_m: float = 0.0
    extra: Callable[[F64], F64] = straight
    """Height added to the even floor along the line: a drop, a sill."""

    def line(self, x: F64) -> F64:
        return self.bend_m * np.sin(2.0 * np.pi * x / 1500.0)

    def bed(self, x: F64, y: F64) -> F64:
        return self.fall * (LENGTH_M - x) + self.extra(x) + self.side(np.abs(y - self.line(x)))

    def release(self, x: F64, y: F64) -> F64:
        inside = (x > RELEASE_M[0]) & (x < RELEASE_M[1])
        return np.where(
            inside, np.maximum(self.release_m - self.side(np.abs(y - self.line(x))), 0.0), 0.0
        )


def release_volume(valley: Valley) -> float:
    """The volume of the release, by the midpoint rule on strips of a millimetre."""
    away: F64 = (np.arange(int(2000.0 * valley.reach_m), dtype=np.float64) + 0.5) / 1000.0
    section = 2.0 * float(np.maximum(valley.release_m - valley.side(away), 0.0).sum()) / 1000.0
    return section * (RELEASE_M[1] - RELEASE_M[0])


LENGTH_M = 6000.0
RELEASE_M = (200.0, 1200.0)
STATIONS_M = (1800.0, 2700.0, 3600.0, 4500.0)
MU, XI = 0.03, 800.0
BAND_M = 120.0


def _drop(x: F64) -> F64:
    """30 m lost over 100 m at 2,400 m, with no corner: a steep ramp, not a wall."""
    s = np.clip((x - 2350.0) / 100.0, 0.0, 1.0)
    return 30.0 * (1.0 - s * s * (3.0 - 2.0 * s))


def _sill(x: F64) -> F64:
    return 8.0 * np.exp(-(((x - 2400.0) / 60.0) ** 2))


VALLEYS: dict[str, Valley] = {
    v.key: v
    for v in (
        Valley("A", "V, sides 0.3, fall 5 %", 0.05, 24.0, lambda d: 0.3 * d, 80.0),
        Valley("B", "V, sides 1.0, fall 5 %", 0.05, 36.0, lambda d: 1.0 * d, 36.0),
        Valley("C", "V, sides 0.6, fall 5 %", 0.05, 30.0, lambda d: 0.6 * d, 50.0),
        Valley(
            "D",
            "gorge, floor 20 m wide, sides 1.0, fall 6 %",
            0.06,
            20.0,
            lambda d: np.maximum(d - 10.0, 0.0),
            30.0,
        ),
        Valley(
            "E", "V, sides 0.3, fall 5 %, bends of 60 m", 0.05, 24.0, lambda d: 0.3 * d, 80.0, 60.0
        ),
        Valley(
            "F", "V, sides 1.0, fall 5 %, bends of 60 m", 0.05, 36.0, lambda d: 1.0 * d, 36.0, 60.0
        ),
        Valley(
            "G",
            "V, sides 0.6, fall 5 %, a ramp of 30 m in 100 m",
            0.05,
            30.0,
            lambda d: 0.6 * d,
            50.0,
            0.0,
            _drop,
        ),
        Valley(
            "H",
            "V, sides 0.6, fall 5 %, a sill of 8 m",
            0.05,
            30.0,
            lambda d: 0.6 * d,
            50.0,
            0.0,
            _sill,
        ),
    )
}


def reference_mesh(
    valley: Valley,
    across_m: float,
    *,
    wider: float = 1.5,
    end_m: float = 5200.0,
    along_m: float | None = None,
) -> vr.Mesh:
    """Cells `across_m` wide and four times as long, out to `wider` times what the release fills."""
    return vr.mesh_along(
        valley.line,
        valley.bed,
        length=end_m,
        half_width=max(wider * valley.reach_m, 2.0 * across_m),
        along_m=4.0 * across_m if along_m is None else along_m,
        across_m=across_m,
    )


def bent_mesh_arrival(across_m: float = 1.0) -> dict[str, float]:
    """T12: a short straight V, sides 0.6, on a straight mesh and on one that bends under it."""
    small = Valley("t", "V, sides 0.6, fall 5 %", 0.05, 15.0, lambda d: 0.6 * d, 25.0)

    def bed(x: F64, y: F64) -> F64:
        return 0.05 * (2000.0 - x) + 0.6 * np.abs(y)

    def wavy(x: F64) -> F64:
        return 12.0 * np.sin(2.0 * np.pi * x / 500.0)

    found: dict[str, float] = {"across_m": across_m}
    for name, line in (("straight", straight), ("bent", wavy)):
        mesh = vr.mesh_along(
            line, bed, length=1700.0, half_width=60.0, along_m=4.0 * across_m, across_m=across_m
        )
        start = np.where(
            (mesh.x > 100.0) & (mesh.x < 500.0),
            np.maximum(small.release_m - 0.6 * np.abs(mesh.y), 0.0),
            0.0,
        )
        out = vr.run(mesh, start, t_end=150.0, mu=MU, xi=XI, form="ground")
        near = np.abs(mesh.y) < 20.0
        at = arrival_at(mesh.x[near], out.arrival_s[0.02][near], (1500.0,))[0]
        found[name] = math.nan if at is None else at
        found[f"{name}_touched_a_side"] = float(out.touched_a_side)
    found["ratio"] = found["bent"] / found["straight"]
    return found
