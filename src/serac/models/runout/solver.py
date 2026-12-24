"""`serac-swe-voellmy`: a depth-averaged Voellmy-Salm shallow-water solver with entrainment.

**This is NOT r.avaflow.** r.avaflow could not be obtained (no official GRASS addon, no
canonical public repository, avaflow.org's download behind a registration wall); see
`infra/docker/ravaflow/README.md` for the acquisition record. This module is a documented
substitute written for this repository, and cross-validation against r.avaflow is outstanding.
It is **single-phase**: it cannot represent two- or three-phase physics, nor phase separation
between rock, ice and fluid. Ice content enters only through the mixture density and, by the
operator's choice of Voellmy coefficients, through the friction.

Governing equations
-------------------
Conservative depth-averaged shallow-water equations over a fixed bed `b(x, y)`, with the
Voellmy-Salm basal resistance and a bed-entrainment source, on Cartesian map coordinates:

    d(h)/dt  + d(hu)/dx   + d(hv)/dy   = E
    d(hu)/dt + d(hu^2)/dx + d(huv)/dy  = -g cos(theta) h d(h + b)/dx + h Sfx - u E
    d(hv)/dt + d(huv)/dx  + d(hv^2)/dy = -g cos(theta) h d(h + b)/dy + h Sfy - v E

`h` is flow depth (m), `(u, v)` the depth-averaged velocity (m/s), `g` gravity. Pressure and
gravity are one term, and it carries `cos(theta)`: on a uniform slope it is then the slope-parallel
`g sin(theta)`, not the `g tan(theta)` of the plain map-coordinate equations (which differ by 11%
in terminal speed at 30 degrees and not measurably at 3%). The last term
in each momentum equation is the momentum cost of entraining bed material that is at rest:
entrained mass arrives with zero velocity, so it decelerates the flow. That term is what makes
entrainment a brake rather than free acceleration, and it is exercised by
`test_entrainment_decelerates`.

**Voellmy-Salm resistance.** The basal shear opposing motion has a Coulomb part and a
turbulent part (Voellmy 1955; Salm 1993):

    tau_b / (rho h) = mu * g * cos(theta) + g * |U|^2 / (xi * h)

with `theta` the local bed slope. Written as a deceleration `a` along `-U/|U|`. On a uniform
slope the steady balance `g sin(theta) = mu g cos(theta) + g |U|^2 / (xi h)` gives the terminal
velocity

    |U|_term = sqrt( xi * h * (sin(theta) - mu * cos(theta)) )

which `test_terminal_velocity` reproduces. `mu` is dimensionless; `xi` has units m/s^2.

**Entrainment.** A parametric closure, not a calibrated law:

    E = c_e * |U| * max(0, 1 - tau_c / tau_b),   tau_b = rho g h cos(theta)

`c_e` is dimensionless, so `E` has units m/s. Entrainment is capped by the remaining erodible
depth in the cell and by the CFL step, so bed material can never be over-drawn. `c_e`, `tau_c`
and the erodible-depth layer itself are assumptions carried into every forecast's
`assumptions[]`; none of them is fitted to an observation.

Numerical scheme
----------------
First-order explicit finite volume on the uniform map-space grid, unsplit (fluxes in both
directions accumulated from the same state). It is **not** an HLL scheme and **not** the full
Audusse scheme; earlier versions of this docstring said it was both.

* **Rusanov (local Lax-Friedrichs) flux for the advective part only.** At the face between cells
  `L` and `R`, with normal and transverse velocities `un`, `ut` and `s` the larger of the two
  cells' `|U| + sqrt(g h cos(theta))`:

      sill = max(b_L, b_R)
      h*_L = clip(h_L + b_L - sill, 0, h_L),   h*_R = clip(h_R + b_R - sill, 0, h_R)
      F(q) = ( q*_L un_L + q*_R un_R ) / 2  -  s ( q*_R - q*_L ) / 2,   q* = h* (1, un, ut)

  `h*` is the interface depth of Audusse, Bouchut, Bristeau, Klein & Perthame (2004): the part of
  each side's water that stands above the higher of the two beds. It appears in **every** term.
  That is what makes a dry bank above the water a wall: both `h*` vanish there, so no mass, no
  normal momentum and no transverse momentum crosses. Up to v0.2.0 only the mass viscosity saw
  the bank; the centred terms and the momentum viscosity used the raw `h`, and a channel between
  dry banks leaked its momentum into them (0.10 of the analytic speed at one cell wide).
* **Gravity and pressure as a centred surface-gradient source**, `-g cos(theta) h grad(h + b)`,
  not as a flux. A neighbour that is dry and higher, or outside the mask, is clamped to the cell's
  own level. This source is exactly zero for a lake at rest, and exactly `g sin(theta)` for a
  uniform sheet on a uniform slope. The *full* Audusse scheme, pressure included, clips the drive
  at `g h^2 / 2`, and under-drives a slope whose bed drops by more than the flow depth per cell.
* **`cos(theta)` of the bed the flow is on**, recomputed every step. The slope along each axis is
  the mean bed rise to the neighbours that are wet, or that stand no higher than this cell's
  water; standing rock above the water is a side boundary and neither tilts the floor nor changes
  the normal stress. Up to v0.2.0 it was a central difference over all neighbours, so a cell
  beside a 150 m wall or a masked cliff was given that cliff's slope and lost `sqrt(cos)` of its
  terminal speed (23% in a two-cell channel).
* **Well-balanced and positivity-preserving.** A lake at rest over arbitrary ground stays exactly
  at rest (`test_lake_at_rest_is_steady`, `test_v10_lake_at_rest_beside_high_ground`). Since
  `|un| <= s`, the two faces of one axis drain at most `s h dt / dx`, so depth stays non-negative
  for `C <= 0.5`; `SolverSettings` allows more, and `dt` has a floor, so a conservative limiter
  stands behind it.
* **Wetting and drying** via a `dry_depth_m` threshold: velocities are reconstructed as
  `hu / h` only where `h > dry_depth_m`, and are zero elsewhere, so a thin film cannot produce
  an unbounded velocity and a vanishing CFL step.
* **Friction** applied after the flux update as a *stopping* operator,
  `U <- U * max(0, 1 - dt * a / |U|)`, which cannot reverse the flow however large `dt * a` is.
  It is split from gravity, which costs O(dt) of the terminal velocity (measured in
  `test_voellmy_terminal_velocity_converges_first_order_in_dt`).
* **CFL condition** `dt = C * dx / max(|U| + sqrt(g h cos(theta)))` over wet cells, default
  `C = 0.45`. `dt` is recomputed every step from the current state.

**Boundaries.** Every cell outside `domain_mask` is a closed, free-slip wall: no flux crosses the
face and the wall exerts no pressure gradient, so mass cannot leak through the mask, and nothing
about the bed outside it can enter the solution. Momentum aimed at a wall is *not* reflected; it is
spent as the water piles up. The single exception is `outflow_mask`, the downstream end of the
corridor: those cells are emptied at the end of every step, and the removed volume is accumulated
in `RunResult.outflow_volume_m3` so the mass balance still closes.

**Known limits of the scheme.** The first two are strict xfails, with their measured size, in
`tests/unit/models/test_runout_solver_channels.py`:

* **Mass outruns `h u` on a slope.** The viscous mass flux acts on `h*_R - h*_L`, which is not
  zero for uniform flow down a stepped bed. The excess is first order in `dx`.
* **A pile below yield still flattens**, at zero reported velocity, by the same viscosity.
* **Run-up is hydrostatic.** A bank passes nothing until the *level* reaches it; velocity head
  counts only once it has piled up.
* **A channel narrower than about two cells, oblique to the grid, is not representable.** Cells
  that touch only at a corner exchange nothing.

* **A vertical step has no grid-independent slope.** `cos(theta)` of a cell beside a drop falls as
  `dx` does, so the discharge of a dam break onto a sill keeps falling under refinement (0.88, 0.82,
  0.76 of an energy-conserving estimate at 20, 10 and 5 m). Reported, not gated.

Order of accuracy is **one**. The measured Ritter convergence rate is asserted in the tests rather
than claimed here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import (
    GRAVITY,
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]


@dataclass
class SolverState:
    """Conserved variables plus the mutable bed."""

    h: F64
    hu: F64
    hv: F64
    bed: F64
    erodible: F64
    time_s: float = 0.0
    step: int = 0


@dataclass
class RunFlags:
    """Numerical events worth retaining on a member rather than discarding it."""

    velocity_clipped_steps: int = 0
    dt_floor_steps: int = 0
    hit_step_limit: bool = False
    hit_time_limit: bool = False
    negative_depth_repairs: int = 0
    repaired_volume_m3: float = 0.0
    mass_error_relative: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "velocity_clipped_steps": self.velocity_clipped_steps,
            "dt_floor_steps": self.dt_floor_steps,
            "hit_step_limit": self.hit_step_limit,
            "hit_time_limit": self.hit_time_limit,
            "negative_depth_repairs": self.negative_depth_repairs,
            "repaired_volume_m3": self.repaired_volume_m3,
            "mass_error_relative": self.mass_error_relative,
        }

    @property
    def reasons(self) -> list[str]:
        out: list[str] = []
        if self.velocity_clipped_steps:
            out.append(f"velocity clipped on {self.velocity_clipped_steps} steps")
        if self.dt_floor_steps:
            out.append(f"dt hit the floor on {self.dt_floor_steps} steps")
        if self.hit_step_limit:
            out.append("stopped at max_steps")
        if self.hit_time_limit:
            out.append("stopped at max_time_s")
        if self.negative_depth_repairs:
            out.append(
                f"{self.negative_depth_repairs} negative-depth repairs "
                f"({self.repaired_volume_m3:.3g} m3 fabricated)"
            )
        if abs(self.mass_error_relative) > 1e-6:
            out.append(f"mass error {self.mass_error_relative:.2e}")
        return out


@dataclass
class RunResult:
    """What one solve produced. Fields are on the solver grid unless named otherwise."""

    max_depth: F64
    max_speed: F64
    arrival_time_s: F64
    final_depth: F64
    deposit_depth: F64
    entrained_volume_m3: float
    outflow_volume_m3: float
    initial_volume_m3: float
    final_volume_m3: float
    steps: int
    time_s: float
    wall_time_s: float
    flags: RunFlags
    history: list[dict[str, float]] = field(default_factory=list)

    @property
    def mass_balance(self) -> dict[str, float]:
        """Closed volume budget. `repaired_volume_m3` is mass the scheme fabricated by clamping
        a negative depth to zero; it is a *source* in the budget rather than being hidden in the
        residual, so `relative_error` stays a statement about the flux discretisation and the
        fabricated volume stays separately visible on every member's `run.json`."""
        supplied = self.initial_volume_m3 + self.entrained_volume_m3 + self.flags.repaired_volume_m3
        accounted = self.final_volume_m3 + self.outflow_volume_m3
        denom = max(supplied, 1e-9)
        return {
            "initial_volume_m3": self.initial_volume_m3,
            "entrained_volume_m3": self.entrained_volume_m3,
            "repaired_volume_m3": self.flags.repaired_volume_m3,
            "outflow_volume_m3": self.outflow_volume_m3,
            "final_volume_m3": self.final_volume_m3,
            "residual_m3": accounted - supplied,
            "relative_error": (accounted - supplied) / denom,
        }


def _velocity(h: F64, hu: F64, hv: F64, dry: float) -> tuple[F64, F64]:
    """`hu / h` where wet, zero where dry: keeps a thin film from producing huge velocities."""
    wet = h > dry
    inv = np.where(wet, 1.0 / np.maximum(h, dry), 0.0)
    return hu * inv, hv * inv


def _active_window(h: F64, dry_depth: float, margin: int) -> tuple[slice, slice] | None:
    """Bounding box of the wet cells grown by `margin`, or None when nothing is wet."""
    wet = h > dry_depth
    rows = np.flatnonzero(wet.any(axis=1))
    cols = np.flatnonzero(wet.any(axis=0))
    if rows.size == 0 or cols.size == 0:
        return None
    height, width = h.shape
    r0 = max(0, int(rows[0]) - margin)
    r1 = min(height, int(rows[-1]) + 1 + margin)
    c0 = max(0, int(cols[0]) - margin)
    c1 = min(width, int(cols[-1]) + 1 + margin)
    return slice(r0, r1), slice(c0, c1)


def _sides(ndim: int, axis: int) -> tuple[tuple[slice, ...], tuple[slice, ...]]:
    """The `(left, right)` index tuples of every interface along `axis`."""
    sl: list[slice] = [slice(None)] * ndim
    sr: list[slice] = [slice(None)] * ndim
    sl[axis] = slice(None, -1)
    sr[axis] = slice(1, None)
    return tuple(sl), tuple(sr)


def _reconstructed_depths(h: F64, w: F64, bed: F64, open_face: BOOL, axis: int) -> tuple[F64, F64]:
    """Audusse interface depths: how much of each side's water stands above the higher bed.

    `w` is `h + bed`. Both are zero at a closed face, and at a dry bank above the water, which is
    what lets one flux formula serve open water, an advancing front and a gorge wall:

    * neighbour dry and *above* the water (a bank): neither side has water above the sill;
    * neighbour dry and *below* the water (the advancing front): the wet side keeps its full
      depth and runs downhill;
    * a lake at rest: equal depths on both sides whatever the two beds are, so no viscosity.
    """
    left, right = _sides(h.ndim, axis)
    sill = np.maximum(bed[left], bed[right])
    sill[~open_face] = np.inf
    hl = np.minimum(w[left] - sill, h[left])
    hr = np.minimum(w[right] - sill, h[right])
    return np.maximum(hl, 0.0, out=hl), np.maximum(hr, 0.0, out=hr)


def _rusanov_flux(
    hl: F64, unl: F64, utl: F64, hr: F64, unr: F64, utr: F64, speed: F64
) -> tuple[F64, F64, F64]:
    """Rusanov flux of `(h, h un, h ut)` for the **advective** part only.

    `hl`, `hr` are the *reconstructed* depths and `speed` the local maximum wave speed. The
    pressure gradient is not here: it is the `-g cos(theta) h grad(h + b)` source.
    """
    half = 0.5 * speed
    # F = q_L (un_L + s) / 2 + q_R (un_R - s) / 2: the same flux, written as what each side gives
    give_l = hl * (0.5 * unl + half)
    give_r = hr * (0.5 * unr - half)
    return give_l + give_r, give_l * unl + give_r * unr, give_l * utl + give_r * utr


def _accumulate(dst: F64, flux: F64, axis: int, scale: float, *, sign_left: float = -1.0) -> None:
    """Add `sign_left * scale * flux` to the cell left of each interface and the negation right."""
    sl = [slice(None)] * dst.ndim
    sr = [slice(None)] * dst.ndim
    sl[axis] = slice(None, -1)
    sr[axis] = slice(1, None)
    dst[tuple(sl)] += sign_left * scale * flux
    dst[tuple(sr)] -= sign_left * scale * flux


def _flow_cos_theta(w: F64, bed: F64, wet: BOOL, mask: BOOL, dx: float) -> F64:
    """`cos(theta)` of the bed the flow is on, from the neighbours that are part of that bed.

    A neighbour counts if it is inside the mask and is either wet or no higher than this cell's
    water level `w`. That is the rule `_surface_gradient` uses for which neighbours the water can
    feel. On a uniform slope this is the central difference; beside a gorge wall it is the slope of
    the floor. A cell with no such neighbour along an axis has no slope along it.
    """
    square = np.zeros_like(w)
    for axis in (0, 1):
        left, right = _sides(w.ndim, axis)
        rise = bed[right] - bed[left]
        w_left, w_right = w[left], w[right]
        # does the right cell belong to the left cell's bed, and the reverse
        up = mask[right] & (wet[right] | (w_right <= w_left))
        down = mask[left] & (wet[left] | (w_left <= w_right))
        total = np.zeros_like(w)
        total[left] = rise * up
        total[right] += rise * down
        both = np.zeros(w.shape, dtype=bool)
        inner: list[slice] = [slice(None)] * w.ndim
        inner[axis] = slice(1, -1)
        both[tuple(inner)] = up[right] & down[left]
        total[both] *= 0.5
        total *= 1.0 / dx
        square += total * total
    cosine: F64 = 1.0 / np.sqrt(1.0 + square)
    return cosine


class VoellmySolver:
    """One configured solve. Construct, then call `run`."""

    name = SOLVER_NAME
    version = SOLVER_VERSION

    def __init__(
        self,
        *,
        bed: F64,
        domain_mask: BOOL,
        outflow_mask: BOOL,
        erodible_depth: F64,
        parameters: VoellmyParameters,
        settings: SolverSettings,
        gravity: float = GRAVITY,
    ) -> None:
        if bed.shape != domain_mask.shape:
            raise ValueError("bed and domain_mask must have the same shape")
        self.bed = np.ascontiguousarray(bed, dtype=np.float64)
        self.mask = np.ascontiguousarray(domain_mask, dtype=bool)
        self.outflow = np.ascontiguousarray(outflow_mask, dtype=bool) & self.mask
        self.erodible0 = np.ascontiguousarray(erodible_depth, dtype=np.float64) * self.mask
        self.p = parameters
        self.s = settings
        self.g = gravity
        self.dx = float(settings.resolution_m)
        self.cell_area = self.dx * self.dx
        # A closed cell is ground no water in the domain can overtop. The level is one constant, so
        # the bed outside the mask cannot reach the solution even through rounding.
        highest = float(np.max(self.bed, where=self.mask, initial=0.0))
        self.wall_bed = np.where(self.mask, self.bed, highest + 1.0e6)
        self.cos_theta = _flow_cos_theta(
            self.wall_bed, self.wall_bed, self.mask, self.mask, self.dx
        )
        """`cos(theta)` with every cell of the domain taken as wet. Only the default for calling
        `timestep`, `entrainment_depth` or `_friction` directly: `run` recomputes it each step
        from the cells the flow occupies."""

    # -- one step -------------------------------------------------------------------------------

    def _wave_speed(self, h: F64, u: F64, v: F64, cos_theta: F64) -> F64:
        """`|U| + sqrt(g h cos(theta))`, the fastest signal leaving each cell."""
        speed: F64 = np.hypot(u, v) + np.sqrt(self.g * cos_theta * np.maximum(h, 0.0))
        return speed

    def _cfl_step(self, wave_speed: F64, wet: BOOL) -> float:
        fastest = float(np.max(wave_speed, where=wet, initial=0.0))
        if fastest <= 1e-12:
            return self.s.max_time_s
        return self.s.cfl * self.dx / fastest

    def timestep(self, h: F64, u: F64, v: F64, cos_theta: F64 | None = None) -> float:
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        return self._cfl_step(self._wave_speed(h, u, v, cos_theta), h > self.s.dry_depth_m)

    def _surface_gradient(self, w: F64, usable: BOOL) -> tuple[F64, F64]:
        """Centred `grad(h + b)` with dry and walled neighbours clamped to the cell's own level.

        `usable` marks the wet cells of the domain. A neighbour that holds no water and stands
        higher than this cell exerts no pressure on it. Without that a lake with dry banks feels a
        gradient towards the bank and climbs it, and `test_lake_at_rest_with_dry_banks` fails.
        """
        gradients: list[F64] = []
        for axis in (1, 0):
            left, right = _sides(w.ndim, axis)
            lower = np.minimum(w[left], w[right])
            hi = w.copy()
            lo = w.copy()
            hi[left] = np.where(usable[right], w[right], lower)
            lo[right] = np.where(usable[left], w[left], lower)
            hi -= lo
            hi /= 2.0 * self.dx
            gradients.append(hi)
        return gradients[0], gradients[1]

    def _friction(
        self, h: F64, u: F64, v: F64, dt: float, cos_theta: F64 | None = None
    ) -> tuple[F64, F64]:
        """Voellmy-Salm stopping operator; cannot reverse the flow."""
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        speed = np.hypot(u, v)
        wet = h > self.s.dry_depth_m
        coulomb = self.p.mu * self.g * cos_theta
        turbulent = self.g * speed * speed / (self.p.xi_m_s2 * np.maximum(h, self.s.dry_depth_m))
        decel = np.where(wet, coulomb + turbulent, 0.0)
        factor = np.where(
            speed > 1e-12, np.maximum(0.0, 1.0 - dt * decel / np.maximum(speed, 1e-12)), 0.0
        )
        return u * factor, v * factor

    def entrainment_depth(
        self, h: F64, u: F64, v: F64, erodible: F64, dt: float, cos_theta: F64 | None = None
    ) -> F64:
        """Depth of bed entrained this step (m), capped by what is left and by stability."""
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        c_e = self.p.entrainment_coefficient
        if c_e <= 0.0:
            return np.zeros_like(h)
        speed = np.hypot(u, v)
        wet = h > self.s.dry_depth_m
        tau_b = self.p.bulk_density * self.g * np.maximum(h, 0.0) * cos_theta
        active = np.where(
            tau_b > 0.0,
            np.maximum(0.0, 1.0 - self.p.critical_shear_pa / np.maximum(tau_b, 1e-9)),
            0.0,
        )
        rate = np.where(wet, c_e * speed * active, 0.0)
        # never entrain more than the remaining mantle, nor more than the current depth per step
        return np.minimum(np.minimum(rate * dt, erodible), np.maximum(h, 0.0))

    # -- the solve ------------------------------------------------------------------------------

    def run(
        self,
        initial_depth: F64,
        *,
        initial_hu: F64 | None = None,
        initial_hv: F64 | None = None,
        record_history: bool = False,
        observers: list[Any] | None = None,
    ) -> RunResult:
        """Advance to `max_time_s`, exhaustion of motion, or `max_steps`, whichever is first.

        The step is evaluated on an **active window**: the bounding box of the wet cells grown
        by a margin, refreshed every few steps. Everything outside is dry and static, so nothing
        is lost, and on the Lhende corridor at 90 m only about 2,000 of 403,000 cells are ever
        wet at once -- computing the whole grid every step cost 78 ms/step for no information.
        The margin is set from the refresh interval so the front, which advances at most one
        cell per step under the CFL condition, cannot reach the window edge between refreshes.
        """
        import time as _time

        started = _time.perf_counter()
        h_full = np.ascontiguousarray(initial_depth, dtype=np.float64) * self.mask
        hu_full = (
            np.zeros_like(h_full)
            if initial_hu is None
            else np.ascontiguousarray(initial_hu, np.float64) * self.mask
        )
        hv_full = (
            np.zeros_like(h_full)
            if initial_hv is None
            else np.ascontiguousarray(initial_hv, np.float64) * self.mask
        )
        erodible_full = self.erodible0.copy()
        flags = RunFlags()

        initial_volume = float(h_full.sum() * self.cell_area)
        entrained_total = 0.0
        outflow_total = 0.0

        max_depth = h_full.copy()
        max_speed = np.zeros_like(h_full)
        arrival = np.full(h_full.shape, np.nan)
        arrival[h_full > self.s.dry_depth_m] = 0.0
        history: list[dict[str, float]] = []
        next_output = 0.0

        refresh = self.s.window_refresh_steps
        margin = 2 * refresh + 4
        window: tuple[slice, slice] | None = None
        steps_since_refresh = refresh

        t = 0.0
        step = 0
        peak_kinetic = 0.0
        while t < self.s.max_time_s and step < self.s.max_steps:
            if steps_since_refresh >= refresh:
                window = _active_window(h_full, self.s.dry_depth_m, margin)
                if window is None:
                    break
                steps_since_refresh = 0
                h = h_full[window]
                hu = hu_full[window]
                hv = hv_full[window]
                erodible = erodible_full[window]
                mask = self.mask[window]
                wall_bed = self.wall_bed[window]
                outflow = self.outflow[window]
                has_outflow = bool(outflow.any())
            steps_since_refresh += 1

            u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
            wet = (h > self.s.dry_depth_m) & mask
            surface = h + wall_bed
            cos_theta = _flow_cos_theta(surface, wall_bed, wet, mask, self.dx)
            cell_speed = self._wave_speed(h, u, v, cos_theta)
            dt = self._cfl_step(cell_speed, wet)
            if dt < self.s.min_dt_s:
                dt = self.s.min_dt_s
                flags.dt_floor_steps += 1
            dt = min(dt, self.s.max_time_s - t)
            if dt <= 0.0:
                break

            dh = np.zeros_like(h)
            dhu = np.zeros_like(h)
            dhv = np.zeros_like(h)
            scale = dt / self.dx

            faces: list[tuple[int, F64, F64, F64]] = []
            for axis in (0, 1):
                # axis 0 indexes rows (y, north-up), axis 1 indexes columns (x)
                left, right = _sides(h.ndim, axis)
                normal, transverse = (v, u) if axis == 0 else (u, v)
                # a wall on either side closes the face entirely
                hl, hr = _reconstructed_depths(h, surface, wall_bed, mask[left] & mask[right], axis)
                faces.append(
                    (
                        axis,
                        *_rusanov_flux(
                            hl,
                            normal[left],
                            transverse[left],
                            hr,
                            normal[right],
                            transverse[right],
                            np.maximum(cell_speed[left], cell_speed[right]),
                        ),
                    )
                )

            # Conservative positivity limiter (Zalesak-style). The reconstructed flux cannot empty
            # a cell at CFL <= 0.5, so this is idle in production; it stands behind CFL settings
            # above that and behind the `min_dt_s` floor. Each donor cell's outgoing fluxes are
            # scaled by one factor so it gives away at most what it holds, and the same scaled
            # flux is used on both sides of every face, so the scheme stays exactly conservative.
            outgoing = np.zeros_like(h)
            for axis, f_h, _, _ in faces:
                left, right = _sides(h.ndim, axis)
                drained = scale * f_h
                outgoing[left] += np.maximum(drained, 0.0)
                outgoing[right] -= np.minimum(drained, 0.0)
            available = np.maximum(h, 0.0)
            over_drawn = outgoing > available
            if over_drawn.any():
                limiter = np.where(over_drawn, available / np.maximum(outgoing, 1e-300), 1.0)
                for axis, *fluxes in faces:
                    left, right = _sides(h.ndim, axis)
                    donor = np.where(fluxes[0] >= 0.0, limiter[left], limiter[right])
                    for flux in fluxes:
                        flux *= donor

            for axis, f_h, f_n, f_t in faces:
                _accumulate(dh, f_h, axis, scale)
                _accumulate(dhv if axis == 0 else dhu, f_n, axis, scale)
                _accumulate(dhu if axis == 0 else dhv, f_t, axis, scale)

            # Pressure and gravity together, as the slope-aligned surface-gradient source
            # -g cos(theta) h grad(h + b). Exactly zero for a flat free surface at rest, and
            # exactly g sin(theta) for a uniform sheet on a uniform slope -- which is why the
            # Voellmy terminal velocity comes out right. Map-space hydrostatic reconstruction
            # was tried first and under-drove a 20 deg slope by a factor of 7, because at 20 m
            # cells the bed drops 7.3 m per cell against a 2 m flow depth.
            dwdx, dwdy = self._surface_gradient(surface, wet)
            drive = self.g * cos_theta * h
            dhu -= dt * drive * dwdx
            dhv -= dt * drive * dwdy

            h += dh
            hu += dhu
            hv += dhv

            negative = h < 0.0
            if negative.any():
                flags.negative_depth_repairs += int(negative.sum())
                # clamping a negative depth to zero *creates* mass; record exactly how much so
                # the mass balance shows it instead of absorbing it
                flags.repaired_volume_m3 += float(-h[negative].sum() * self.cell_area)
                hu[negative] = 0.0
                hv[negative] = 0.0
                h[negative] = 0.0
            h *= mask
            hu *= mask
            hv *= mask

            # entrainment: mass in, momentum unchanged (bed material starts at rest)
            u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
            de = self.entrainment_depth(h, u, v, erodible, dt, cos_theta)
            if de.any():
                h += de
                erodible -= de
                entrained_total += float(de.sum() * self.cell_area)

            # friction
            u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
            u, v = self._friction(h, u, v, dt, cos_theta)
            speed = np.hypot(u, v)
            over = speed > self.s.max_velocity_m_s
            if over.any():
                flags.velocity_clipped_steps += 1
                clip = np.where(over, self.s.max_velocity_m_s / np.maximum(speed, 1e-12), 1.0)
                u = u * clip
                v = v * clip
                speed = np.hypot(u, v)
            np.multiply(h, u, out=hu)
            np.multiply(h, v, out=hv)

            # free outflow at the downstream end
            if has_outflow:
                leaving = h * outflow
                outflow_total += float(leaving.sum() * self.cell_area)
                h -= leaving
                hu[outflow] = 0.0
                hv[outflow] = 0.0

            t += dt
            step += 1

            wet_now = h > self.s.dry_depth_m
            np.maximum(max_depth[window], h, out=max_depth[window])
            np.maximum(max_speed[window], speed, out=max_speed[window])
            arrival_view = arrival[window]
            newly = wet_now & np.isnan(arrival_view)
            arrival_view[newly] = t

            # Measured against the PEAK kinetic energy, not the first non-zero value. The
            # release is emplaced at rest, so the first non-zero value is whatever the flow had
            # after one step -- essentially nothing -- and a threshold of 1e-3 of that never
            # triggers. Every member of the first ensemble ran to the simulated-time limit
            # because of it, which made runout distance a statement about the compute budget
            # rather than about the rheology.
            kinetic = float((0.5 * h * speed * speed).sum())
            peak_kinetic = max(peak_kinetic, kinetic)
            if record_history and t >= next_output:
                history.append(
                    {
                        "t_s": t,
                        "volume_m3": float(h.sum() * self.cell_area),
                        "max_depth_m": float(h.max()),
                        "max_speed_m_s": float(speed.max()),
                        "wet_cells": float(wet_now.sum()),
                    }
                )
                next_output = t + self.s.output_interval_s
            if observers:
                # observers see full-grid arrays; the window is an optimisation, not an
                # interface, so it must not leak into what a caller indexes
                u_full = np.zeros_like(h_full)
                v_full = np.zeros_like(h_full)
                u_full[window] = u
                v_full[window] = v
                for obs in observers:
                    obs(t, dt, h_full, u_full, v_full)

            if self.s.stop_when_dry and not wet_now.any():
                break
            if (
                peak_kinetic > 0.0
                and kinetic < self.s.stop_kinetic_fraction * peak_kinetic
                and t > 60.0
            ):
                break

        flags.hit_step_limit = step >= self.s.max_steps
        flags.hit_time_limit = t >= self.s.max_time_s
        final_volume = float(h_full.sum() * self.cell_area)
        result = RunResult(
            max_depth=max_depth,
            max_speed=max_speed,
            arrival_time_s=arrival,
            final_depth=h_full,
            deposit_depth=h_full,
            entrained_volume_m3=entrained_total,
            outflow_volume_m3=outflow_total,
            initial_volume_m3=initial_volume,
            final_volume_m3=final_volume,
            steps=step,
            time_s=t,
            wall_time_s=_time.perf_counter() - started,
            flags=flags,
            history=history,
        )
        flags.mass_error_relative = result.mass_balance["relative_error"]
        return result


def terminal_velocity(
    h: float, slope_rad: float, mu: float, xi: float, g: float = GRAVITY
) -> float:
    """Voellmy-Salm steady velocity on a uniform slope; zero when the slope cannot drive flow."""
    driving = math.sin(slope_rad) - mu * math.cos(slope_rad)
    if driving <= 0.0:
        return 0.0
    return math.sqrt(xi * h * driving)


def ritter_solution(x: F64, t: float, h0: float, g: float = GRAVITY) -> tuple[F64, F64]:
    """Analytic Ritter (1892) dam break on a dry, frictionless, horizontal bed.

    Dam at `x = 0`, still water of depth `h0` for `x < 0`, dry for `x > 0`. Returns `(h, u)`.
    """
    c0 = math.sqrt(g * h0)
    if t <= 0.0:
        return np.where(x < 0.0, h0, 0.0), np.zeros_like(x)
    xi = x / t
    h = np.where(
        xi <= -c0,
        h0,
        np.where(xi >= 2.0 * c0, 0.0, (1.0 / (9.0 * g)) * (2.0 * c0 - xi) ** 2),
    )
    u = np.where(
        xi <= -c0,
        0.0,
        np.where(xi >= 2.0 * c0, 0.0, (2.0 / 3.0) * (c0 + xi)),
    )
    return h, u
