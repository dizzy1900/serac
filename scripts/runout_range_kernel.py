"""Compiled kernel for the low-friction study: the `serac-swe-voellmy` scheme, faster.

NOT r.avaflow, and not a second solver. This is `serac.models.runout.solver.VoellmySolver.run`
rewritten as explicit loops over the cells that hold material, so that a run that floods the
whole 100 km corridor takes about a minute instead of the better part of an hour. The production
solver evaluates the bounding box of the wet cells, and on a diagonal valley almost all of that
box is dry.

Same equations, same order of operations, same constants. It is only usable because
`runout_range_study.py verify` re-runs committed frozen members through it and compares reach,
step count and simulated time with `reports/runout/ensemble_index.jsonl`; the study refuses to
run without that record. If the production solver changes, this file is stale.

`bank_consistent=False` is the production scheme. `True` changes one term, for diagnosis only. The
production flux applies its Lax-Friedrichs viscosity to momentum at every open face, including
one between a wet cell and a dry bank standing above the water: no mass crosses such a face, but
`speed * hu / 2` of downstream momentum does, into a dry cell where it is zeroed. That is a drag
the equations do not contain. With the flag on, the momentum viscosity acts only on the part of
each side's depth that stands above the higher bed, so it vanishes at a dry bank and is unchanged
on a flat bed. `VoellmySolver` is not modified: that would change `SOLVER_VERSION` and invalidate
the frozen ensemble, which is a separate decision.

Two things are added, neither of which feeds back into the flow: the first time each cell exceeds
`arrival_depth_m` (the production arrival is first wetting at 2 cm), and the front chainage at a
fixed cadence.

`numba` is not a project dependency: `uv run --with numba python scripts/runout_range_study.py`.
"""

from __future__ import annotations

import math
from typing import Any

import numba as nb
import numpy as np

STOP_REASONS = ("time_limit", "kinetic", "step_limit", "dry")


@nb.njit(cache=False, fastmath=False)
def _spans(h: Any, lo: Any, hi: Any, r0: int, r1: int) -> tuple[int, int]:
    """Tighten each row's `[lo, hi]` to its cells with h > 0, searching one cell outwards."""
    rows, cols = h.shape
    a, b = max(0, r0 - 1), min(rows - 1, r1 + 1)
    first, last = rows, -1
    new_lo = np.full(rows, cols)
    new_hi = np.full(rows, -1)
    for i in range(a, b + 1):
        s, e = cols, -1
        for k in range(max(0, i - 1), min(rows, i + 2)):
            s, e = min(s, lo[k]), max(e, hi[k])
        for j in range(max(0, s - 1), min(cols, e + 2)):
            if h[i, j] > 0.0:
                new_lo[i] = min(new_lo[i], j)
                new_hi[i] = max(new_hi[i], j)
        if new_hi[i] >= 0:
            first, last = min(first, i), max(last, i)
    lo[:] = new_lo
    hi[:] = new_hi
    return first, last


@nb.njit(cache=False)
def _pad(lo: Any, hi: Any, i: int, pad: int, cols: int) -> tuple[int, int]:
    s, e = cols, -1
    for k in range(max(0, i - pad), min(lo.shape[0], i + pad + 1)):
        s, e = min(s, lo[k]), max(e, hi[k])
    if e < 0:
        return 0, -1
    return max(0, s - pad), min(cols - 1, e + pad)


@nb.njit(cache=False)
def _face(
    hl: float, nl: float, tl: float, ul: float, wl: float, wetl: bool, sl: float,
    hr: float, nr: float, tr: float, ur: float, wr: float, wetr: bool, sr: float,
    zl: float, zr: float, bank_consistent: bool,
) -> tuple[float, float, float]:  # fmt: skip
    kl = kr = 1.0
    if bank_consistent:
        # Share of each side's depth that stands above the higher of the two beds.
        sill = max(zl, zr)
        kl = min(max(wl - sill, 0.0), hl) / hl if hl > 0.0 else 0.0
        kr = min(max(wr - sill, 0.0), hr) / hr if hr > 0.0 else 0.0
    if not wetl:
        wl = min(wl, wr)
    if not wetr:
        wr = min(wr, wl)
    s = max(sl, sr)
    d = min(max(wr - wl, -hl), hr)
    return (
        0.5 * (hl * ul + hr * ur) - 0.5 * s * d,
        0.5 * (nl * ul + nr * ur) - 0.5 * s * (kr * nr - kl * nl),
        0.5 * (tl * ul + tr * ur) - 0.5 * s * (kr * tr - kl * tl),
    )


@nb.njit(cache=False, fastmath=False)
def solve(
    h0: Any, bed: Any, mask: Any, outflow: Any, erodible0: Any, cos_theta: Any, chainage: Any,
    dx: float, g: float, mu: float, xi: float, ce: float, crit: float, rho: float,
    cfl: float, dry: float, max_time: float, max_steps: int, min_dt: float, vmax: float,
    stop_fraction: float, arrival_depth: float, cadence: float,
    bank_consistent: bool,
) -> Any:  # fmt: skip
    rows, cols = h0.shape
    h = np.where(mask, h0, 0.0)
    er = np.where(mask, erodible0, 0.0)
    wb = np.where(mask, bed, bed + 1.0e6)
    hu, hv = np.zeros_like(h), np.zeros_like(h)
    u, v, cs = np.zeros_like(h), np.zeros_like(h), np.zeros_like(h)
    fx = np.zeros((3, rows, cols))
    fy = np.zeros((3, rows, cols))
    lim = np.ones_like(h)
    max_depth, max_speed = h.copy(), np.zeros_like(h)
    arr_wet = np.full(h.shape, np.nan)
    arr_deep = np.full(h.shape, np.nan)
    for i in range(rows):
        for j in range(cols):
            if h[i, j] > dry:
                arr_wet[i, j] = 0.0
            if h[i, j] > arrival_depth:
                arr_deep[i, j] = 0.0
    lo, hi = np.zeros(rows, np.int64), np.full(rows, cols - 1)
    r0, r1 = _spans(h, lo, hi, 0, rows - 1)

    t, step, peak, next_out = 0.0, 0, 0.0, 0.0
    entrained = left_domain = repaired = 0.0
    clip_steps = floor_steps = 0
    clip_last_t = 0.0
    trace = []
    reason = 0
    while True:
        if t >= max_time:
            reason = 0
            break
        if step >= max_steps:
            reason = 2
            break
        if r1 < 0:
            reason = 3
            break
        fastest = 0.0
        for i in range(max(0, r0 - 3), min(rows, r1 + 4)):
            a, b = _pad(lo, hi, i, 3, cols)
            for j in range(a, b + 1):
                hc = h[i, j]
                wave = math.sqrt(g * cos_theta[i, j] * max(hc, 0.0))
                if hc > dry:
                    inv = 1.0 / hc
                    u[i, j], v[i, j] = hu[i, j] * inv, hv[i, j] * inv
                    cs[i, j] = math.hypot(u[i, j], v[i, j]) + wave
                    fastest = max(fastest, cs[i, j])
                else:
                    u[i, j] = v[i, j] = 0.0
                    cs[i, j] = wave
        dt = max_time if fastest <= 1e-12 else cfl * dx / fastest
        if dt < min_dt:
            dt = min_dt
            floor_steps += 1
        dt = min(dt, max_time - t)
        scale = dt / dx

        for i in range(max(0, r0 - 2), min(rows - 1, r1 + 3)):
            a, b = _pad(lo, hi, i, 2, cols)
            for j in range(a, min(b, cols - 2) + 1):
                fx[:, i, j] = 0.0
                fy[:, i, j] = 0.0
                if not mask[i, j]:
                    continue
                wc = h[i, j] + wb[i, j]
                if mask[i, j + 1]:
                    p, q, r = _face(
                        h[i, j], hu[i, j], hv[i, j], u[i, j], wc, h[i, j] > dry, cs[i, j],
                        h[i, j + 1], hu[i, j + 1], hv[i, j + 1], u[i, j + 1],
                        h[i, j + 1] + wb[i, j + 1], h[i, j + 1] > dry, cs[i, j + 1],
                        wb[i, j], wb[i, j + 1], bank_consistent,
                    )  # fmt: skip
                    fx[0, i, j], fx[1, i, j], fx[2, i, j] = p, q, r
                if mask[i + 1, j]:
                    p, q, r = _face(
                        h[i, j], hv[i, j], hu[i, j], v[i, j], wc, h[i, j] > dry, cs[i, j],
                        h[i + 1, j], hv[i + 1, j], hu[i + 1, j], v[i + 1, j],
                        h[i + 1, j] + wb[i + 1, j], h[i + 1, j] > dry, cs[i + 1, j],
                        wb[i, j], wb[i + 1, j], bank_consistent,
                    )  # fmt: skip
                    fy[0, i, j], fy[1, i, j], fy[2, i, j] = p, q, r

        for i in range(max(1, r0 - 1), min(rows - 1, r1 + 2)):
            a, b = _pad(lo, hi, i, 1, cols)
            for j in range(max(a, 1), b + 1):
                out = scale * (
                    max(fy[0, i, j], 0.0) + max(-fy[0, i - 1, j], 0.0)
                    + max(fx[0, i, j], 0.0) + max(-fx[0, i, j - 1], 0.0)
                )  # fmt: skip
                have = max(h[i, j], 0.0)
                lim[i, j] = min(1.0, have / max(out, 1e-300)) if out > have else 1.0

        # Gravity and pressure need the OLD h of the neighbours, so stage the update in cs/u/v.
        kinetic = 0.0
        clipped = False
        for i in range(max(1, r0 - 1), min(rows - 1, r1 + 2)):
            a, b = _pad(lo, hi, i, 1, cols)
            for j in range(max(a, 1), min(b, cols - 2) + 1):
                if not mask[i, j]:
                    cs[i, j] = u[i, j] = v[i, j] = 0.0
                    continue
                dh = dhu = dhv = 0.0
                for side in range(4):
                    if side == 0:
                        f, sg, li, lj, ri, rj, ax = fy, -1.0, i, j, i + 1, j, 0
                    elif side == 1:
                        f, sg, li, lj, ri, rj, ax = fy, 1.0, i - 1, j, i, j, 0
                    elif side == 2:
                        f, sg, li, lj, ri, rj, ax = fx, -1.0, i, j, i, j + 1, 1
                    else:
                        f, sg, li, lj, ri, rj, ax = fx, 1.0, i, j - 1, i, j, 1
                    mass = f[0, li, lj]
                    if mass == 0.0 and f[1, li, lj] == 0.0 and f[2, li, lj] == 0.0:
                        continue
                    k = sg * scale * (lim[li, lj] if mass >= 0.0 else lim[ri, rj])
                    dh += k * mass
                    if ax == 0:
                        dhv += k * f[1, li, lj]
                        dhu += k * f[2, li, lj]
                    else:
                        dhu += k * f[1, li, lj]
                        dhv += k * f[2, li, lj]
                hc = h[i, j]
                w = hc + wb[i, j]
                e = h[i, j + 1] + wb[i, j + 1]
                if not (h[i, j + 1] > dry and mask[i, j + 1]):
                    e = min(e, w)
                o = h[i, j - 1] + wb[i, j - 1]
                if not (h[i, j - 1] > dry and mask[i, j - 1]):
                    o = min(o, w)
                s = h[i + 1, j] + wb[i + 1, j]
                if not (h[i + 1, j] > dry and mask[i + 1, j]):
                    s = min(s, w)
                n = h[i - 1, j] + wb[i - 1, j]
                if not (h[i - 1, j] > dry and mask[i - 1, j]):
                    n = min(n, w)
                drive = g * cos_theta[i, j] * hc
                cs[i, j] = hc + dh
                u[i, j] = hu[i, j] + dhu - dt * drive * ((e - o) / (2.0 * dx))
                v[i, j] = hv[i, j] + dhv - dt * drive * ((s - n) / (2.0 * dx))

        area = dx * dx
        t_new = t + dt
        for i in range(max(1, r0 - 1), min(rows - 1, r1 + 2)):
            a, b = _pad(lo, hi, i, 1, cols)
            for j in range(max(a, 1), min(b, cols - 2) + 1):
                hc, qx, qy = cs[i, j], u[i, j], v[i, j]
                if hc < 0.0:
                    repaired += -hc * area
                    hc = qx = qy = 0.0
                cth = cos_theta[i, j]
                if hc > dry:
                    inv = 1.0 / hc
                    speed = math.hypot(qx * inv, qy * inv)
                    if ce > 0.0:
                        tau = rho * g * hc * cth
                        rate = ce * speed * max(0.0, 1.0 - crit / max(tau, 1e-9))
                        de = min(min(rate * dt, er[i, j]), hc)
                        hc += de
                        er[i, j] -= de
                        entrained += de * area
                        inv = 1.0 / hc
                    ux, uy = qx * inv, qy * inv
                    speed = math.hypot(ux, uy)
                    if speed > 1e-12:
                        decel = mu * g * cth + g * speed * speed / (xi * hc)
                        factor = max(0.0, 1.0 - dt * decel / speed)
                        ux, uy = ux * factor, uy * factor
                        speed = math.hypot(ux, uy)
                    else:
                        ux = uy = speed = 0.0
                    if speed > vmax:
                        clipped = True
                        ux, uy = ux * vmax / speed, uy * vmax / speed
                        speed = math.hypot(ux, uy)
                    qx, qy = hc * ux, hc * uy
                else:
                    qx = qy = speed = 0.0
                if outflow[i, j] and mask[i, j]:
                    left_domain += hc * area
                    hc = qx = qy = 0.0
                h[i, j], hu[i, j], hv[i, j] = hc, qx, qy
                kinetic += 0.5 * hc * speed * speed
                max_depth[i, j] = max(max_depth[i, j], hc)
                max_speed[i, j] = max(max_speed[i, j], speed)
                if hc > dry and np.isnan(arr_wet[i, j]):
                    arr_wet[i, j] = t_new
                if hc > arrival_depth and np.isnan(arr_deep[i, j]):
                    arr_deep[i, j] = t_new
        if clipped:
            clip_steps += 1
            clip_last_t = t_new
        t = t_new
        step += 1
        peak = max(peak, kinetic)
        r0, r1 = _spans(h, lo, hi, r0, r1)
        if t >= next_out:
            front = 0.0
            for i in range(max(0, r0), r1 + 1):
                for j in range(lo[i], hi[i] + 1):
                    if h[i, j] > arrival_depth:
                        front = max(front, chainage[i, j])
            trace.append((t, front, kinetic, peak))
            next_out = t + cadence
        if peak > 0.0 and kinetic < stop_fraction * peak and t > 60.0:
            reason = 1
            break
    return (
        h, max_depth, max_speed, arr_wet, arr_deep, t, step, reason,
        entrained, left_domain, repaired, clip_steps, clip_last_t, floor_steps, trace,
    )  # fmt: skip
