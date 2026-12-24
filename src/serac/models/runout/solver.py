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

which `test_voellmy_terminal_velocity_does_not_depend_on_the_time_step` reproduces. `mu` is
dimensionless; `xi` has units m/s^2.

**Entrainment.** A parametric closure, not a calibrated law:

    E = c_e * |U| * max(0, 1 - tau_c / tau_b),   tau_b = rho g h cos(theta)

`c_e` is dimensionless, so `E` has units m/s. Entrainment is capped by the remaining erodible
depth in the cell and by the CFL step, so bed material can never be over-drawn. `c_e`, `tau_c`
and the erodible-depth layer itself are assumptions carried into every forecast's
`assumptions[]`; none of them is fitted to an observation.

Numerical scheme
----------------
First-order explicit finite volume on the uniform map-space grid, unsplit (fluxes in both
directions accumulated from the same state). The advective part is an HLL flux; pressure is **not**
in it, and it is **not** the full Audusse scheme.

* **HLL flux for the advective part only.** At the face between cells `L` and `R`, with normal and
  transverse velocities `un`, `ut` and `c = sqrt(g h* cos(theta))`:

      step = b_R - b_L - slope
      h*_L = clip(h_L - max(0, step) + max(0, un_L)^2 / (2 g cos(theta)), 0, h_L)
      h*_R = clip(h_R - max(0, -step) + min(0, un_R)^2 / (2 g cos(theta)), 0, h_R)
      S- = min(0, un_L - c_L, un_R - c_R),     S+ = max(0, un_L + c_L, un_R + c_R)
      F(q) = [ S+ q*_L un_L - S- q*_R un_R + S- S+ ( q*_R - q*_L ) ] / (S+ - S-)
      q* = h* (1, un, ut)

  At rest and with `slope = 0`, `h*` is the interface depth of Audusse, Bouchut, Bristeau, Klein &
  Perthame (2004): the part of each side's water that stands above the higher of the two beds. It
  appears in **every** term. That is what makes a dry bank above the total head a wall: both `h*`
  vanish there, so no mass, no normal momentum and no transverse momentum crosses.
* **Moving water climbs what it has the energy for.** The velocity head of motion towards the face
  is added to the water level before it is compared with the step. Without it a flow has to pile up
  until its *level* tops the next bed, so on a 10% slope 5 m of water at 30 m/s lifted its centre
  of mass by 0.40 of its velocity head at 60 m cells and 0.70 at 15 m.
  The wave speeds are those of the water that crosses, `h*`, not of the whole column. That raises
  the discharge over a sill to 0.89, 0.86, 0.85 and 0.84 of the critical-flow value at 20, 10, 5
  and 2.5 m cells. It also lets more energy in where water goes over a cliff (below); the sill was
  preferred because a drainage fill leaves a lip at the end of every flat.
* **A slope is not a flight of steps.** `slope` is the part of the bed's fall that the falls either
  side share (the smallest of the three, zero where they differ in sign), as far as the surface
  falls with it, between two wet cells. Taking the whole fall as a step is a known limitation of
  hydrostatic reconstruction where the bed drops by more than the depth per cell (Delestre et al.
  2012, doi:10.1016/j.crma.2012.08.004). Up to v0.3.0 it moved mass 5 to 45% faster than `h U` in
  subcritical flow, and froze it on any adverse slope: a 2 m slug sent up a 5% plane at 10 m/s did
  not move at 60 m cells while reporting its ballistic speed. Taking the slope out first is the
  remedy of Chen & Noelle (2017, doi:10.1137/15M1053074) and Xia et al. (2017,
  doi:10.1002/2016WR020055); the form here is simpler than either. Beside a cell at rest `slope` is
  at most `mu dx`, what friction can hold, so a pile that is too steep still settles.
  Supercritical flow (`un > c`) gives exactly `h*_L un_L`. The Rusanov flux used before HLL kept a
  viscosity `(|U| + c) / 2` there too, and on a bed stepping down by more than the flow depth per
  cell that carried mass `c / (2 |U|)` faster than `h U`: 17 to 43% at 60 m cells on 10-20% slopes.
* **What friction holds does not flow.** Between two cells that are at rest, whose surface is no
  steeper than `mu`, the mass flux is zero. Without this the flux drains a resting pile at up to
  `h c / 2` per face whatever `mu` is: a 5 m slab on a 20% slope with `mu = 0.3` slid 3.7 km in
  30 min at zero reported speed, at every cell size from 90 to 15 m.
* **Gravity and pressure as a surface-gradient source**, `-g cos(theta) h grad(h + b)`, not as a
  flux. The gradient is the least-squares fit to the neighbours that touch the cell's water:
  centred in the open, one-sided beside a wall. A neighbour that is dry and higher, or outside the
  mask, takes no part; up to v0.3.0 it was counted as level with the cell, so every cell along a
  bank had half its drive and a channel at 45 degrees ran at 0.87 of its speed. One that is wet
  but stands on ground above this cell's water pulls on the share `min(h_nb, h) / h` of the
  column, so a film on a cliff cannot throw the channel below it. This source is exactly zero for
  a lake at rest, and exactly `g sin(theta)` for a uniform sheet on a uniform slope. The *full*
  Audusse scheme, pressure included, clips the drive at `g h^2 / 2`, and under-drives a slope whose
  bed drops by more than the flow depth per cell.
* **`cos(theta)` of the bed, from the gentler of the two one-sided slopes along each axis**, and no
  slope where they disagree in sign. Standing rock beside the flow is a side boundary and neither
  tilts the floor nor changes the normal stress. It depends on the ground alone and is computed
  once. v0.2.0 took a central difference, so a cell beside a 150 m wall lost `sqrt(cos)` of its
  terminal speed; v0.3.0 weighted the neighbours by the water they hold, so any film on one bank
  gave the channel `cos(theta) = 0.37`.
* **The drive never exceeds `g`.** The surface-gradient source uses `min(cos(theta), cos(surface))`:
  with the bed's `cos` alone, a surface that falls 150 m into the next cell pulls at more than `g`.
* **Well-balanced and positivity-preserving.** A lake at rest over arbitrary ground stays exactly
  at rest (`test_lake_at_rest_is_steady`, `test_v10_lake_at_rest_beside_high_ground`). The two
  faces of one axis drain at most `(|U| + c) h dt / dx`, so depth stays non-negative for
  `C <= 0.5`; `SolverSettings` allows more, and `dt` has a floor, so a conservative limiter stands
  behind it.
* **Wetting and drying** via a `dry_depth_m` threshold: velocities are reconstructed as
  `hu / h` only where `h > dry_depth_m`, and are zero elsewhere, so a thin film cannot produce
  an unbounded velocity and a vanishing CFL step.
* **Friction** applied after the flux update. The Coulomb part is subtracted, to zero at most:
  `V = max(0, |U| - dt mu g cos(theta))`. The turbulent part is implicit: the new speed solves
  `U + k U^2 = V`, `k = dt g / (xi h)`, so `U = 2 V / (1 + sqrt(1 + 4 k V))`. It cannot reverse the
  flow at any `dt`, and the analytic terminal speed is a fixed point of gravity plus friction.
  Explicit turbulent friction, used up to v0.2.0, settles at `|U|_term - dt g sin(theta)`; since
  `dt` grows as the flow slows, thin flow on steep ground at 60-90 m cells stalled altogether.
* **CFL condition** `dt = C * dx / max(|U| + sqrt(g h cos(theta)))` over wet cells, default
  `C = 0.45`. `dt` is recomputed every step from the current state.

**Boundaries.** Every cell outside `domain_mask` is a closed, free-slip wall: no flux crosses the
face and the wall exerts no pressure gradient, so mass cannot leak through the mask, and nothing
about the bed outside it can enter the solution. Momentum aimed at a wall is *not* reflected; it is
spent as the water piles up, and where neither face along an axis can pass water (across a channel
one cell wide) it is set to zero. The single exception is `outflow_mask`, the downstream end of the
corridor: those cells are emptied at the end of every step, and the removed volume is accumulated
in `RunResult.outflow_volume_m3` so the mass balance still closes.

**Known limits of the scheme.** Cases it misses are strict xfails, with their measured size, in
`tests/unit/models/test_runout_solver_channels.py` and `test_runout_solver_acceptance.py`:

* **The tip of a run-up depends on the cell size.** 5 m of frictionless flow at 30 m/s puts its tip
  at 109 m on a 10% slope at 60 m cells and at 88.75 m at 15 m; a shoreline cannot pass 98.7 m. The
  tip is one thin cell. The centre of mass rises to within 10% of its velocity head from 60 to 15 m.
* **Total energy can rise** where water goes over a cliff inside one cell, by 18 to 25% of what
  that water can release (0.03 to 3 m over 150 m into an 8 m pool; 1 to 16% in v0.3.0). The gravity source is not
  energy-conserving.
* **A channel narrower than about two cells, oblique to the grid, is not representable.** Cells
  that touch only at a corner exchange nothing.
* **Discharge over a sill does not converge to the critical-flow value.** 0.89, 0.86, 0.85 and 0.84
  of it at 20, 10, 5 and 2.5 m, against a specified 15%: met at 20 and 10 m, missed below.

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


def _planar_step(bed: F64, open_face: BOOL, axis: int) -> F64:
    """The part of the bed step at each face along `axis` that is slope rather than step.

    The smallest of the step and its two neighbours along the axis, or zero where they disagree in
    sign: the whole step on a plane, nothing at a sill, a cliff edge or the foot of a wall. A
    neighbouring face that is closed, or off the grid, has no say.
    """
    left, right = _sides(bed.ndim, axis)
    step = np.where(open_face, bed[right] - bed[left], 0.0)
    first, second = _sides(bed.ndim, axis)
    before, after = step.copy(), step.copy()
    before[second] = np.where(open_face[first], step[first], step[second])
    after[first] = np.where(open_face[second], step[second], step[first])
    size = np.minimum(np.abs(step), np.minimum(np.abs(before), np.abs(after)))
    agree = (step * before > 0.0) & (step * after > 0.0)
    planar: F64 = np.where(agree, np.copysign(size, step), 0.0)
    return planar


def _slope_part(planar: F64, w: F64, wet: BOOL, at_rest: BOOL, held_fall: float, axis: int) -> F64:
    """How much of `planar` the water itself follows: no more than its surface falls.

    Zero unless both cells are wet and the surface falls the way the bed does. Beside a cell at
    rest it is also no more than `held_fall`, the fall friction can hold. The rest of the fall then
    counts as a step, the face passes water in proportion to it, and a pile that is too steep
    settles to what friction holds. Without that it creeps towards the yield slope for ever.
    """
    left, right = _sides(w.ndim, axis)
    fall = w[right] - w[left]
    follows = np.abs(fall)
    resting = at_rest[left] | at_rest[right]
    follows = np.where(resting, np.minimum(follows, held_fall), follows)
    follows = np.minimum(follows, np.abs(planar))
    follows *= (planar * fall > 0.0) & wet[left] & wet[right]
    part: F64 = np.copysign(follows, planar)
    return part


def _reconstructed_depths(
    h: F64,
    bed: F64,
    open_face: BOOL,
    axis: int,
    slope: F64 | float = 0.0,
    lift: tuple[F64 | float, F64 | float] = (0.0, 0.0),
) -> tuple[F64, F64]:
    """Interface depths: how much of each side's water stands above the step between the two beds.

    The step is the difference between the beds less `slope`, the part of it the water runs down
    (`_slope_part`). `lift` is the velocity head of each side's motion towards the face, which
    helps it over the step. With neither, these are the depths of Audusse et al. (2004). Both are
    zero at a closed face, and at a dry bank above the total head, which is what lets one flux
    formula serve open water, an advancing front and a gorge wall:

    * neighbour dry and *above* the total head (a bank): neither side has water above the sill;
    * neighbour dry and *below* the water (the advancing front): the wet side keeps its full
      depth and runs downhill;
    * a lake at rest: equal depths on both sides whatever the two beds are, so no viscosity.
    """
    left, right = _sides(h.ndim, axis)
    step = bed[right] - bed[left] - slope
    hl = np.clip(h[left] - np.maximum(step, 0.0) + lift[0], 0.0, h[left])
    hr = np.clip(h[right] - np.maximum(-step, 0.0) + lift[1], 0.0, h[right])
    return hl * open_face, hr * open_face


def _hll_flux(
    hl: F64, unl: F64, utl: F64, cl: F64, hr: F64, unr: F64, utr: F64, cr: F64
) -> tuple[F64, F64, F64]:
    """HLL flux of `(h, h un, h ut)` for the **advective** part only.

    `hl`, `hr` are the *reconstructed* depths and `cl`, `cr` the speeds of long waves on them. The
    pressure gradient is not here: it is the `-g cos(theta) h grad(h + b)` source.
    """
    slow = np.minimum(np.minimum(unl - cl, unr - cr), 0.0)
    fast = np.maximum(np.maximum(unl + cl, unr + cr), 0.0)
    span = np.maximum(fast - slow, 1e-12)
    # F = [fast q_L un_L - slow q_R un_R + slow fast (q_R - q_L)] / (fast - slow), written as what
    # each side gives. Supercritical flow gives exactly q_L un_L: nothing travels upstream
    give_l = hl * (fast * (unl - slow) / span)
    give_r = hr * (slow * (fast - unr) / span)
    return give_l + give_r, give_l * unl + give_r * unr, give_l * utl + give_r * utr


def _accumulate(dst: F64, flux: F64, axis: int, scale: float, *, sign_left: float = -1.0) -> None:
    """Add `sign_left * scale * flux` to the cell left of each interface and the negation right."""
    sl = [slice(None)] * dst.ndim
    sr = [slice(None)] * dst.ndim
    sl[axis] = slice(None, -1)
    sr[axis] = slice(1, None)
    dst[tuple(sl)] += sign_left * scale * flux
    dst[tuple(sr)] -= sign_left * scale * flux


def _hold(h: F64, w: F64, bed: F64, wet: BOOL, me: tuple[slice, ...], nb: tuple[slice, ...]) -> F64:
    """How much of the cells `me` a wet neighbour `nb` acts on, from 0 to 1. Zero if `nb` is dry.

    A neighbour whose bed stands above this cell's water touches it only through the water it
    holds, so it acts on that share of the column: `min(h_nb, h_me) / h_me`. Three centimetres on
    a bank 150 m up must not pull on eight metres of channel as if the channel's surface rose
    150 m. For a uniform sheet the share is 1 however steep the slope.
    """
    share = np.minimum(h[nb], h[me]) / np.maximum(h[me], 1e-12)
    hold: F64 = np.where(bed[nb] > w[me], share, 1.0) * wet[nb]
    return hold


def _bed_cos_theta(bed: F64, mask: BOOL, dx: float) -> F64:
    """`cos(theta)` of the bed, from the gentler of the two one-sided slopes along each axis.

    Zero slope where they disagree in sign, and where one side is outside the mask. On a uniform
    slope this is the slope; at the foot of a gorge wall, or beside a masked cliff, it is the slope
    of the floor. It depends on the ground alone, so no film on a bank can change it.
    """
    square = np.zeros_like(bed)
    for axis in (0, 1):
        left, right = _sides(bed.ndim, axis)
        rise = np.where(mask[left] & mask[right], (bed[right] - bed[left]) / dx, 0.0)
        ahead = np.zeros_like(bed)
        behind = np.zeros_like(bed)
        ahead[left] = rise
        behind[right] = rise
        gentler = np.minimum(np.abs(ahead), np.abs(behind))
        square += np.where(ahead * behind > 0.0, gentler * gentler, 0.0)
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
        self.cos_theta = _bed_cos_theta(self.bed, self.mask, self.dx)
        self.open_faces: list[BOOL] = []
        self.planar_steps: list[F64] = []
        for axis in (0, 1):
            left, right = _sides(2, axis)
            self.open_faces.append(self.mask[left] & self.mask[right])
            self.planar_steps.append(_planar_step(self.wall_bed, self.open_faces[axis], axis))

    # -- one step -------------------------------------------------------------------------------

    def _celerity(self, h: F64, cos_theta: F64) -> F64:
        """`sqrt(g h cos(theta))`, the speed of a long wave on still water."""
        celerity: F64 = np.sqrt(self.g * cos_theta * np.maximum(h, 0.0))
        return celerity

    def _cfl_step(self, wave_speed: F64, wet: BOOL) -> float:
        fastest = float(np.max(wave_speed, where=wet, initial=0.0))
        if fastest <= 1e-12:
            return self.s.max_time_s
        return self.s.cfl * self.dx / fastest

    def timestep(self, h: F64, u: F64, v: F64, cos_theta: F64 | None = None) -> float:
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        fastest = np.hypot(u, v) + self._celerity(h, cos_theta)
        return self._cfl_step(fastest, h > self.s.dry_depth_m)

    def _surface_gradient(self, h: F64, w: F64, bed: F64, usable: BOOL) -> tuple[F64, F64]:
        """Least-squares `grad(h + b)` over the neighbours that touch this cell's water.

        `usable` marks the wet cells of the domain. A neighbour that holds no water and stands
        higher than this cell is a wall: it takes no part, and the slope is read from the other
        side alone. Counting it as level instead halves the drive of every cell along a bank.
        With walls on both sides of an axis there is no slope along it, which is what keeps a lake
        with dry banks at rest. A neighbour that stands higher and holds a little water pulls by
        the share `_hold` gives.
        """
        gradients: list[F64] = []
        for axis in (1, 0):
            left, right = _sides(w.ndim, axis)
            step = w[right] - w[left]
            total = np.zeros_like(w)
            count = np.zeros_like(w)
            total[left] = step * np.where(step <= 0.0, 1.0, _hold(h, w, bed, usable, left, right))
            total[right] += step * np.where(step >= 0.0, 1.0, _hold(h, w, bed, usable, right, left))
            count[left] = (step <= 0.0) | usable[right]
            count[right] += (step >= 0.0) | usable[left]
            gradients.append(total / (np.maximum(count, 1.0) * self.dx))
        return gradients[0], gradients[1]

    def _friction(
        self, h: F64, u: F64, v: F64, dt: float, cos_theta: F64 | None = None
    ) -> tuple[F64, F64]:
        """Voellmy-Salm resistance over one step; cannot reverse the flow.

        The Coulomb part is subtracted, to zero at most. The turbulent part is implicit: the new
        speed solves `U + dt g U^2 / (xi h) = V`, with `V` the speed the Coulomb part left. A sheet
        at terminal speed is then a fixed point of gravity plus friction at any `dt`.
        """
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        speed = np.hypot(u, v)
        wet = h > self.s.dry_depth_m
        left_over = np.maximum(0.0, speed - dt * self.p.mu * self.g * cos_theta)
        k = dt * self.g / (self.p.xi_m_s2 * np.maximum(h, self.s.dry_depth_m))
        slowed = 2.0 * left_over / (1.0 + np.sqrt(1.0 + 4.0 * k * left_over))
        factor = np.where(wet & (speed > 1e-12), slowed / np.maximum(speed, 1e-12), 0.0)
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
                cos_theta = self.cos_theta[window]
                weight = self.g * cos_theta
                rows, cols = window
                between = (
                    (slice(rows.start, rows.stop - 1), cols),
                    (rows, slice(cols.start, cols.stop - 1)),
                )
                open_faces = [self.open_faces[axis][between[axis]] for axis in (0, 1)]
                planar_steps = [self.planar_steps[axis][between[axis]] for axis in (0, 1)]
            steps_since_refresh += 1

            u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
            wet = (h > self.s.dry_depth_m) & mask
            surface = h + wall_bed
            celerity = self._celerity(h, cos_theta)
            dt = self._cfl_step(np.hypot(u, v) + celerity, wet)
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

            # Coulomb friction holds a cell at rest while its surface is no steeper than mu
            at_rest = (u == 0.0) & (v == 0.0)
            yield_step = self.p.mu * self.dx

            faces: list[tuple[int, F64, F64, F64]] = []
            blocked: list[BOOL] = []
            for axis in (0, 1):
                # axis 0 indexes rows (y, north-up), axis 1 indexes columns (x)
                left, right = _sides(h.ndim, axis)
                normal, transverse = (v, u) if axis == 0 else (u, v)
                # a wall on either side closes the face entirely
                slope = _slope_part(planar_steps[axis], surface, wet, at_rest, yield_step, axis)
                lift = (
                    np.maximum(normal[left], 0.0) ** 2 / (2.0 * weight[left]),
                    np.minimum(normal[right], 0.0) ** 2 / (2.0 * weight[right]),
                )
                hl, hr = _reconstructed_depths(h, wall_bed, open_faces[axis], axis, slope, lift)
                f_h, f_n, f_t = _hll_flux(
                    hl,
                    normal[left],
                    transverse[left],
                    np.sqrt(weight[left] * hl),
                    hr,
                    normal[right],
                    transverse[right],
                    np.sqrt(weight[right] * hr),
                )
                # What friction holds does not flow. The velocity is zero on both sides, so all a
                # face like this could pass is the viscosity's own mass flux, which no force drives
                held = at_rest[left] & at_rest[right]
                held &= np.abs(surface[right] - surface[left]) <= yield_step
                f_h[held] = 0.0
                faces.append((axis, f_h, f_n, f_t))
                # no water can leave or enter along this axis: momentum along it has nowhere to go
                passable = (hl > 0.0) | (hr > 0.0)
                stuck = np.ones(h.shape, dtype=bool)
                stuck[left] = ~passable
                stuck[right] &= ~passable
                blocked.append(stuck)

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
            dwdx, dwdy = self._surface_gradient(h, surface, wall_bed, wet)
            # The pull along the flow is g sin(theta) of the steeper of bed and surface, so it never
            # exceeds g: at a cliff the surface is far steeper than the bed either side of it
            surface_cos = 1.0 / np.sqrt(1.0 + (dwdx * dwdx + dwdy * dwdy))
            drive = self.g * np.minimum(cos_theta, surface_cos) * h
            dhu -= dt * drive * dwdx
            dhv -= dt * drive * dwdy

            h += dh
            hu += dhu
            hv += dhv
            hv[blocked[0]] = 0.0
            hu[blocked[1]] = 0.0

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
