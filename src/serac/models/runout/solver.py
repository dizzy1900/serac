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
Explicit finite volume on the uniform map-space grid, unsplit (fluxes in all
directions accumulated from the same state). Second order in the depth where it varies smoothly,
first order in the rest. The advective part is an HLL flux; pressure is mostly **not**
in it, and it is **not** the full Audusse scheme.

* **The depth has a slope in each cell.** At a face each side's depth is carried on along the
  minmod slope of the depth in its cell. That closes the difference between the interface depths
  below and no more (`_depths_at_face`), so a lake at rest stays exactly at rest. The slope is zero
  beside a dry cell or a wall, and in or beside a cell whose water is not moving, so fronts, banks
  and stopped deposits stay first order; so are velocities, corner links and the climb and fall of
  a step. Up to v0.4.0 the depth was constant in a cell. HLL's viscosity then took the steady fall
  in depth along a level floor for a jump and drained every floor too fast.
* **Depth first, then gravity.** The surface gradient below is taken from the depth the fluxes have
  just left, not the one they started from. Without it the slopes doubled the energy of water
  swinging in a smooth bowl. With it that energy stays within 1%. The gradient also acts on that
  same depth, so that pressure cancels between cells and level ground takes no momentum, except by
  the share of a cell's water that has just fallen in through a face over a bare step. That share
  is not driven until the next step, or rough ground adds more energy than it does. Heun's method,
  two stages a step, does the same at twice the cost; but its mean of two states leaves speed where
  friction or a wall had stopped the flow.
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
  And it pays for the climb. The gravity source charges half to the cell on top and half to the
  one below. The first draft of v0.4.0 dropped the lower half whenever the water on top was the
  deeper, so flow kept nearly all its speed up a step and total energy rose by up to 47%. What the
  source cannot see, because the top is dry or its water touches only part of the column below, is
  taken from the momentum that crosses (`_climb_toll`), at faces and at corner links alike. The
  links charged nothing at first, and flow up a 40 m step in a diagonal channel gained up to 9.4%.
* **A bare face pulls on nothing.** Where the bed drops by more than is slope and the face stands
  clear of the water below, the water at the edge is pulled by no more than its own depth, and the
  water below feels none of the drop. What falls brings the speed of half the drop with it
  (`_fall_gain`). Otherwise the last cell of every flat is drained by a drop it cannot feel, and a
  film held up on a cliff pushes the channel below for as long as it stays there. The one exception
  is water that moves away from the edge while more comes up over it: the whole drop pulls on that,
  because this is how it pays for the climb. Motion away is not enough by itself. When it was, 2 m
  of water creeping back from a 150 m cliff at 1 mm/s was thrown over it at 98 m/s in one step.
* **Wave speeds are those of the water that crosses**, `h*`, not of the whole column. That raises
  the discharge over a sill, which is 0.82, 0.81, 0.81 and 0.81 of the critical-flow value at 20,
  10, 5 and 2.5 m cells.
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
* **Corner links.** Two cells that share only a corner exchange water directly where the way round
  the corner is shut or narrow: the same interface depths, HLL flux and yield rule along the
  diagonal, `dx / sqrt(2)` wide for flow along it and as much as a face for flow along an axis.
  Each of the two ways round adds up to 1/2 to the weight, by the share of the water that cannot
  take it (the 1/2 moves where the treads of a bank differ, see below). The weight is 0 in open
  water and in any flow uniform along one axis, where the scheme
  is the four-face one; 1/2 at the corner of a bank; and 1 in a one-cell channel that runs
  diagonally, which an 8-neighbour drainage fill leaves wherever a valley floor is one cell wide.
  Without them that channel is a dam, and wider oblique ones run at 0.44 to 0.87 of their speed.
  Three things decide whether the links are sound, and each has a test. What a bank *holds* must
  not open a way round, or a film on it shuts the link. The weight must follow the bank's height
  continuously, or a bank just below the water shuts it too. And a cliff is not a slope: only what
  the faces beside a corner call slope is taken out of its step, except in a notch between two
  higher cells, or a channel climbs its own wall where the wall is wet. In a notch it is what the
  channel goes on falling by on both sides (`_even_corners`); the rest is a bare step, as at a
  face. Up to v0.6.0 it was the whole fall. A cliff there pulled on the pool below for as long as
  water stood at its edge, and energy rose by 9 to 64% of what was available at 60 m cells, and
  by up to 466% at 4 m.
* **A staircase is a drawing of a smooth bank** (`_bank_widths`). Where a bank runs across the grid,
  the cells along it have water aimed at a closed face, and the cell behind each riser lacks as
  much. The faces between them are made wider or narrower, by 1/2 at most and by nothing in the
  mean, so that uniform flow is in balance in every cell. Up to v0.6.0 the water piled up at the
  risers instead, and channels at 3 to 37 degrees ran at 0.63 to 0.97 of their speed. Only what
  moves is scaled, so nothing changes at rest; and only by how far the water is shut in, so a
  bank that it nearly tops hardly counts.
* **A corner between two higher cells is a valley or a ridge**, and a link must not open through a
  ridge: the first draft of v0.4.0 let water through a dam that ran at 45 degrees to the grid at
  the height of its flank. Such a corner is open only where the ground its upper cell belongs to
  has no way down through a face (`draining_corners`). A bed filled to drain through eight
  neighbours still drains everywhere, but a corner can be shut that water would use, filled or not.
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
  column, so a film on a cliff cannot throw the channel below it. For the rest of the column the
  slope is what the other neighbours give. This source is exactly zero for
  a lake at rest, and exactly `g sin(theta)` for a uniform sheet on a uniform slope. The *full*
  Audusse scheme, pressure included, clips the drive at `g h^2 / 2`, and under-drives a slope whose
  bed drops by more than the flow depth per cell.
* **Faces pass the pressure that this source leaves out.** The source is centred: it gives both
  cells what a pressure of `g h*_L h*_R / 2` at the face would. HLL would give more, by
  `g (h*_L - h*_R)^2 / 4` and a share that leans to where the flow comes from. One cell gives that
  difference and the other gets it. Up to v0.5.0 it was missing, and level floors that end in a
  drop drained too fast. It is scaled by how open the cells are on their far sides (`_room`), is
  zero between cells that friction holds, and is not passed at corners.
* **`cos(theta)` of the bed, from the gentler of the two one-sided slopes along each axis**, and no
  slope where they disagree in sign. Standing rock beside the flow is a side boundary and neither
  tilts the floor nor changes the normal stress. It depends on the ground alone and is computed
  once. v0.2.0 took a central difference, so a cell beside a 150 m wall lost `sqrt(cos)` of its
  terminal speed; v0.3.0 weighted the neighbours by the water they hold, so any film on one bank
  gave the channel `cos(theta) = 0.37`.
* **Well-balanced and positivity-preserving.** A lake at rest over arbitrary ground stays exactly
  at rest (`test_lake_at_rest_is_steady`, `test_v10_lake_at_rest_beside_high_ground`). A slope can
  raise the depth at a face to 1.5 times the depth of its cell, so no step size alone keeps depth
  from going negative. A conservative limiter scales what a cell gives away to what it holds.
  Gravity drives only the water that stays; driving all of it left films at the 120 m/s clip.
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
  `C = 0.45`. `dt` is recomputed every step from the current state. Above 0.8 noise can grow.

**Boundaries.** Every cell outside `domain_mask` is a closed, free-slip wall: no flux crosses the
face and the wall exerts no pressure gradient, so mass cannot leak through the mask, and nothing
about the bed outside it can enter the solution. Momentum aimed at a wall is *not* reflected; it is
spent as the water piles up, and where a cell's own water can leave neither way along an axis
(across a channel one cell wide) it is set to zero. The exceptions are the outlets, whose cells are
emptied at the end of every step, so nothing comes back from them: `outflow_mask`, the downstream
end of the corridor, and `side_outlet_mask`, cells of its edge with a way down that never returns.
Both work the same way and are counted apart, in `RunResult.outflow_volume_m3` and
`lateral_outflow_volume_m3`, so the mass balance still closes. Without side outlets the second is
None, not zero.

**Known limits of the scheme.** Cases it misses are strict xfails, with their measured size, in
`tests/unit/models/test_runout_solver_channels.py` and `test_runout_solver_acceptance.py`:

* **A channel oblique to the grid is right only between banks that are walls to its water.** There
  it runs at 0.93 to 1.00 of the analytic speed at any angle. Between banks lower than its total
  head it is slower: 0.6 to 0.8 at 14 degrees where the banks are as high as the water. In valleys
  with gentle sides arrivals are as in v0.6.0, up to 89% late on a 5% slope at 60 m cells.
  A one-cell channel *carved* through faces in a mixed pattern (EED) runs its front at 0.90 (0.74
  in v0.6.0); the same channel left joined at corners runs at 1.04.
* **Flow over level ground broken by short drops arrives early**, at any slope of the whole. On
  seven beds with drops of 4 to 100 m it is 9 to 43% early at 60 m cells and 6 to 19% at 30 m,
  against an independent scheme at 7.5 m (`scripts/runout_independent_1d.py`). The error is largest
  for the highest drops, and moves by up to 16 points with where the grid falls on the bed. A 60
  against 30 m comparison is no evidence of convergence there.
* **A cell average lowers a barrier.** At 60 m cells a dam 30 m high with 1:2 flanks holds 16 to
  24 m, depending on its angle and on where it falls on the grid; at 30 m, 24 to 28 m. A barrier
  one cell thick that runs diagonally between two valley floors cannot be told from a diagonal
  valley floor, and leaks.
* **Flow about one cell wide depends on where the channel falls on the grid**, by up to 40% in
  arrival time (measured on v0.4.0).
* **`cos(theta)` can read a wall and a cliff as one steep slope.** A cell with a bank on one side
  and a drop on the other falls both ways alike. Its `cos(theta)` is then far too small, so fast
  water climbs the bank: 5 m at 30 m/s over a 150 m cliff in one staircase channel (one row up in
  six) gains 3% of what is available at cells of 15 m and less. v0.6.0 did it too (4 to 5%).
* **Rounding can move depth by metres in single cells.** The slope of the depth is off beside a cell
  at exactly zero speed, and rounding can decide which cells those are. Where a surge meets still
  water in a corner of a 30% slope, 1e-12 m of noise in the bed changed depth by up to 4.6 m in a
  cell, and 1% of the volume. v0.4.0: 0.4 m and 0.6%. No effect was found where the ground is dry.
* **The first step is shortened**, to `sqrt(C dx / g)`: water at rest has no speed to limit it.
  Before that, 0.3 m of water on 300 m of random relief gained up to 30% of its energy at once.
  With it energy peaks above the start only at 1500 m of relief between cells, by 0.5%.
* **Climbing an even slope adds energy.** Without friction and with `cos(theta) = 1` total energy
  rises by up to 2.6% at 60 m cells on 10 and 20% slopes, and by at most 0.7% at 30 m. With the
  `cos(theta)` that ships it rises more, because the equations themselves lift water
  `u^2 / (2 g cos(theta))` up a slope: 4 to 6% on a 31 degree ramp and 7 to 12% on a 45 degree one,
  at 30 and 15 m cells, if it is long enough to stop the flow, and up to 2.6% on 5 of 27 short
  climbs of 10 to 40 m.
* **Run-up depends on the cell size.** On a 10% adverse slope the tip of 5 m of water at 30 m/s gets
  to 74, 73, 77 and 81 m at 90, 60, 30 and 15 m cells. In v0.4.0 it was 83 to 85 m at all of them.
* **Friction holds a pile, not what drains onto it.** At the foot of a slope above yield, cells at
  the angle of repose still move at millimetres a second while a film drains onto them: 1, 2 and
  10 cells at 90, 60 and 30 m. The deposit does not creep.
* **A side branch can hold up a valley.** Where a branch leaves a one-cell diagonal valley through a
  face, if only millimetres lower, the valley's own corner is taken for one on a ridge and shut,
  also on a bed that has been filled. The water goes round by the branch: 7 to 40% later in the
  cases tried, the longer the branch the later.
* **Noise at a Froude number of 1 along a grid axis fades slowly**: 19% is left where 10% is
  specified. One of the two waves stands still there. It does not grow.
* **Discharge over a sill does not converge to the critical-flow value.** 0.83, 0.83, 0.82 and 0.82
  of it at 20, 10, 5 and 2.5 m, against a specified 15%: missed at all four.

Order of accuracy is **one** overall: only the depth has slopes, and only away from fronts.
The measured Ritter convergence rate is asserted in the tests rather than claimed here.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from typing import TYPE_CHECKING, Any, TypedDict

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import (
    GRAVITY,
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)

if TYPE_CHECKING:
    from serac.models.runout.solver_kernel import CompiledWindow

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


class MassBalance(TypedDict):
    """Every way volume got into a run or out of it, and what is left over."""

    initial_volume_m3: float
    entrained_volume_m3: float
    repaired_volume_m3: float
    outflow_volume_m3: float
    lateral_outflow_volume_m3: float | None
    final_volume_m3: float
    residual_m3: float
    relative_error: float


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
    """What left at the downstream end, and only that."""
    initial_volume_m3: float
    final_volume_m3: float
    steps: int
    time_s: float
    wall_time_s: float
    flags: RunFlags
    history: list[dict[str, float]] = field(default_factory=list)
    lateral_outflow_volume_m3: float | None = None
    """What left by the side outlets. None where the bed has none."""

    @property
    def mass_balance(self) -> MassBalance:
        """Closed volume budget. `repaired_volume_m3` is mass the scheme fabricated by clamping
        a negative depth to zero; it is a *source* in the budget rather than being hidden in the
        residual, so `relative_error` stays a statement about the flux discretisation and the
        fabricated volume stays separately visible on every member's `run.json`."""
        supplied = self.initial_volume_m3 + self.entrained_volume_m3 + self.flags.repaired_volume_m3
        accounted = self.final_volume_m3 + self.outflow_volume_m3
        if self.lateral_outflow_volume_m3 is not None:
            accounted += self.lateral_outflow_volume_m3
        denom = max(supplied, 1e-9)
        return {
            "initial_volume_m3": self.initial_volume_m3,
            "entrained_volume_m3": self.entrained_volume_m3,
            "repaired_volume_m3": self.flags.repaired_volume_m3,
            "outflow_volume_m3": self.outflow_volume_m3,
            "lateral_outflow_volume_m3": self.lateral_outflow_volume_m3,
            "final_volume_m3": self.final_volume_m3,
            "residual_m3": accounted - supplied,
            "relative_error": (accounted - supplied) / denom,
        }


def checked_cells(name: str, cells: BOOL | None, domain: BOOL) -> BOOL | None:
    """`cells` as a mask of the domain, or None where it is None or empty.

    A mask that does not fit is refused, not trimmed: whoever made it meant other ground.
    """
    if cells is None:
        return None
    if cells.dtype != np.bool_ or cells.shape != domain.shape:
        raise ValueError(
            f"{name} must be a boolean mask of shape {domain.shape}, "
            f"not {cells.dtype} of shape {cells.shape}"
        )
    if (outside := int((cells & ~domain).sum())) > 0:
        raise ValueError(f"{name} has {outside} cells outside the domain")
    return cells if cells.any() else None


def checked_side_outlets(side: BOOL | None, outflow: BOOL, domain: BOOL) -> BOOL | None:
    """`checked_cells` for side outlets, which no downstream outlet may share a cell with."""
    side = checked_cells("side_outlet_mask", side, domain)
    if side is not None and (shared := int((side & outflow).sum())) > 0:
        raise ValueError(
            f"side_outlet_mask and outflow_mask share {shared} cells, so what leaves there "
            "would belong to both"
        )
    return side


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


def _planar_step(bed: F64, mask: BOOL, first: tuple[slice, ...], second: tuple[slice, ...]) -> F64:
    """The part of the bed step at each face or corner that is slope rather than step.

    `first` and `second` pick the cells either side: `_sides` for the faces along an axis,
    `_ACROSS` for the corners along a diagonal. It is the smallest of the step and the ones before
    and after it in that direction, or zero where they disagree in sign: the whole step on a plane,
    nothing at a sill, a cliff edge or the foot of a wall. A step that is closed, or off the grid,
    has no say.
    """
    is_open = mask[first] & mask[second]
    step = np.where(is_open, bed[second] - bed[first], 0.0)
    before, after = step.copy(), step.copy()
    before[second] = np.where(is_open[first], step[first], step[second])
    after[first] = np.where(is_open[second], step[second], step[first])
    size = np.minimum(np.abs(step), np.minimum(np.abs(before), np.abs(after)))
    agree = (step * before > 0.0) & (step * after > 0.0)
    planar: F64 = np.where(agree, np.copysign(size, step), 0.0)
    return planar


_ACROSS = (slice(None, -1),) * 2, (slice(1, None),) * 2
"""The cells either side of each corner, `side` +1. With the columns reversed it does for -1."""


def _planar_corner(bed: F64, mask: BOOL, side: float) -> F64:
    """`_planar_step` along the diagonal `side`, at every corner, from the upper cell down."""
    if side > 0.0:
        return _planar_step(bed, mask, *_ACROSS)
    return _planar_step(bed[:, ::-1], mask[:, ::-1], *_ACROSS)[:, ::-1]


def _corner_slope(bed: F64, planar: list[F64], side: float) -> F64:
    """The part of the bed step across each corner that is slope, from the upper cell to the lower.

    It is what the faces on the way round call slope (`_planar_step`), by the way that has more of
    it. In a notch, where both other cells stand at or above the two that share the corner, there
    is no way round to ask and the whole step counts: that is a one-cell channel going downhill.
    Between a channel and its bank it is only the slope of the floor, so the bank stays a step.
    """
    down, across = planar
    first, second = slice(None, -1), slice(1, None)
    every = slice(None)
    a, b, c, d = bed[first, first], bed[first, second], bed[second, first], bed[second, second]
    if side > 0.0:
        step, others, ends = d - a, np.minimum(b, c), np.maximum(a, d)
        ways = (
            across[first, every] + down[every, second],
            down[every, first] + across[second, every],
        )
    else:
        step, others, ends = c - b, np.minimum(a, d), np.maximum(b, c)
        ways = (
            down[every, first] - across[first, every],
            down[every, second] - across[second, every],
        )
    sign = np.sign(step)
    found = np.maximum(np.maximum(ways[0] * sign, ways[1] * sign), 0.0)
    size = np.where(others >= ends, np.abs(step), np.minimum(found, np.abs(step)))
    slope: F64 = sign * size
    return slope


def _even_corners(
    bed: F64, mask: BOOL, may_open: dict[float, BOOL], slopes: dict[float, F64]
) -> dict[float, F64]:
    """The part of `slopes`, the falls across corners, that the channel goes on with either side.

    In a notch `_corner_slope` takes the whole fall for slope, or no water would run down a channel
    one cell wide. A cliff in such a channel is not slope all the same, and may not pull on the pool
    below it. So here the fall is no steeper than the ground by which water reaches the upper cell,
    nor than the ground by which it leaves the lower one. A corner goes one cell along both axes,
    so in an even channel it falls as much as the next corner and up to twice as much as the next
    face. A higher bank says nothing about either.
    Outside notches the falls are kept.
    """
    height, width = bed.shape
    ground = np.pad(np.where(mask, bed, np.inf), 1, constant_values=np.inf)
    here = ground[1:-1, 1:-1]
    cut = {side: np.zeros((height + 1, width + 1), dtype=bool) for side in may_open}
    first, second = slice(None, -1), slice(1, None)
    for side, open_here in may_open.items():
        near, far = (first, second) if side > 0.0 else (second, first)
        ends = np.maximum(bed[first, near], bed[second, far])
        beside = np.minimum(bed[first, far], bed[second, near])
        # cells joined by this corner and by no face
        cut[side][1:-1, 1:-1] = open_here & (beside > ends)

    def rise(row: int, col: int) -> F64:
        """The rise to the neighbour `row`, `col` away, per cell along an axis. NaN if none."""
        there = ground[1 + row : height + 1 + row, 1 + col : width + 1 + col]
        with np.errstate(invalid="ignore"):
            up: F64 = np.where(mask & np.isfinite(there), there - here, np.nan)
        if row and col:
            joined = cut[float(row * col)]
            joined = joined[max(row, 0) : height + max(row, 0), max(col, 0) : width + max(col, 0)]
            up = np.where(joined, 0.5 * up, np.nan)
        return up

    around = [(r, c) for r in (-1, 0, 1) for c in (-1, 0, 1) if (r, c) != (0, 0)]
    rises = {to: rise(*to) for to in around}

    def lowest(but: tuple[int, int]) -> F64:
        """The least rise from each cell, `but` one neighbour left out."""
        least = np.full(bed.shape, np.inf)
        for to in around:
            if to != but:
                least = np.fmin(least, rises[to])
        return least

    even: dict[float, F64] = {}
    for side in may_open:
        near, far = (first, second) if side > 0.0 else (second, first)
        step = bed[second, far] - bed[first, near]
        notch = np.minimum(bed[first, far], bed[second, near]) >= np.maximum(
            bed[first, near], bed[second, far]
        )
        ahead = int(side)
        from_top, from_bottom = lowest((1, ahead))[first, near], lowest((-1, -ahead))[second, far]
        # falling away from the upper row, then towards it
        reach = np.where(step < 0.0, from_top, from_bottom)
        leave = np.where(step < 0.0, from_bottom, from_top)
        gentlest = 2.0 * np.maximum(np.minimum(reach, -leave), 0.0)
        size = np.where(notch, np.minimum(np.abs(slopes[side]), gentlest), np.abs(slopes[side]))
        even[side] = np.where(size > 0.0, np.copysign(size, slopes[side]), 0.0)
    return even


def draining_corners(bed: F64, mask: BOOL, outflow: BOOL) -> tuple[dict[float, BOOL], int]:
    """`(open, shut)`: the corners a link may open, by side, and how many it may not.

    A corner is a notch where both its other cells stand above the two that share it. A valley
    floor one cell wide that runs diagonally looks like that, and so does a dam or a ridge that
    runs across the grid. They differ in where the upper of the two cells drains. In a valley its
    only way down is across the corner. On the flank of a ridge it drains back through a face, and
    a link there would let water through at the height of the flank and not of the crest.

    So a notch is open only where the level ground its upper cell belongs to has no way down
    through a face. On a bed filled to drain through eight neighbours that keeps every cell
    draining. It cannot tell a valley from a barrier one cell thick with the floor on both sides
    of it: there the link is open and the barrier leaks.
    """
    ground = np.where(mask, bed, np.inf)
    drains = outflow & mask
    level: list[BOOL] = []
    for axis in (0, 1):
        left, right = _sides(2, axis)
        drains[left] |= ground[right] < ground[left]
        drains[right] |= ground[left] < ground[right]
        level.append(mask[left] & mask[right] & (bed[left] == bed[right]))
    known = -1
    while (count := int(drains.sum())) != known:
        known = count
        for axis in (0, 1):
            left, right = _sides(2, axis)
            drains[left] |= level[axis] & drains[right]
            drains[right] |= level[axis] & drains[left]

    flats: dict[tuple[int, int], int] = {}

    def flat(cell: tuple[int, int]) -> int:
        """A number for the level ground `cell` is part of."""
        if cell not in flats:
            flats[cell] = number = len(flats)
            stack = [cell]
            while stack:
                r, c = stack.pop()
                for axis, at, to in (
                    (0, (r, c), (r + 1, c)),
                    (0, (r - 1, c), (r - 1, c)),
                    (1, (r, c), (r, c + 1)),
                    (1, (r, c - 1), (r, c - 1)),
                ):
                    faces = level[axis]
                    inside = 0 <= at[0] < faces.shape[0] and 0 <= at[1] < faces.shape[1]
                    if inside and faces[at] and to not in flats:
                        flats[to] = number
                        stack.append(to)
        return flats[cell]

    first, second = slice(None, -1), slice(1, None)
    may_open: dict[float, BOOL] = {}
    shut = 0
    for side in (1.0, -1.0):
        near, far = (first, second) if side > 0.0 else (second, first)
        top, bottom = ground[first, near], ground[second, far]
        beside = np.minimum(ground[first, far], ground[second, near])
        notch = beside > np.maximum(top, bottom)
        top_drains, bottom_drains = drains[first, near], drains[second, far]
        drained = np.where(top > bottom, top_drains, bottom_drains)
        drained = np.where(top == bottom, top_drains & bottom_drains, drained)
        for row, col in zip(*np.nonzero(notch & (top == bottom) & ~drained), strict=True):
            r, c = int(row), int(col)
            ends = ((r, c), (r + 1, c + 1)) if side > 0.0 else ((r, c + 1), (r + 1, c))
            drained[r, c] = flat(ends[0]) == flat(ends[1])
        may_open[side] = ~(notch & drained)
        shut += int((notch & drained).sum())
    return may_open, shut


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
) -> tuple[F64, F64, F64, F64]:
    """HLL flux of `(h, h un, h ut)` for the **advective** part only, and `lean`.

    `hl`, `hr` are the *reconstructed* depths and `cl`, `cr` the speeds of long waves on them. The
    pressure is not here: it is the `-g cos(theta) h grad(h + b)` source and `_pressure_left_out`.
    `lean` is how far HLL weighs what comes from the left above the mean of the two sides: 0 with
    no motion, 1/2 where nothing travels upstream, -1/2 the other way.
    """
    slow = np.minimum(np.minimum(unl - cl, unr - cr), 0.0)
    fast = np.maximum(np.maximum(unl + cl, unr + cr), 0.0)
    span = np.maximum(fast - slow, 1e-12)
    # F = [fast q_L un_L - slow q_R un_R + slow fast (q_R - q_L)] / (fast - slow), written as what
    # each side gives. Supercritical flow gives exactly q_L un_L: nothing travels upstream
    give_l = hl * (fast * (unl - slow) / span)
    give_r = hr * (slow * (fast - unr) / span)
    lean = 0.5 * (fast + slow) / span
    return give_l + give_r, give_l * unl + give_r * unr, give_l * utl + give_r * utr, lean


def _pressure_left_out(hl: F64, gl: F64, hr: F64, gr: F64, lean: F64) -> F64:
    """HLL's pressure at a face less what the surface-gradient source already gives for it.

    `gl`, `gr` are `g cos(theta)`. The source is centred: it gives both cells what a pressure of
    `g hl hr / 2` between them would. The mean of the two sides' own is more by `g (hl - hr)^2 / 4`,
    and HLL leans to the side the flow comes from. Without this every level floor that ends in a
    drop drained too fast. One cell gives it and the other gets it, so no momentum is made. It is
    exactly zero between equal depths at rest, so a lake stays one.
    """
    difference = gl * hl * hl - gr * hr * hr
    left_out: F64 = 0.5 * lean * difference + 0.125 * (gl + gr) * (hl - hr) ** 2
    return left_out


def _room(h: F64, bed: F64, hl: F64, hr: F64, axis: int) -> F64:
    """For each face, how open its two cells are on their far sides: 1 open, 0 against a wall.

    By the share of the column that clears the far face. A dry cell is as open as a film on it
    would be: towards ground no higher than its own. Beside a wall the source reads the surface
    from the one open side alone and leaves nothing out.
    """
    left, right = _sides(h.ndim, axis)
    behind, ahead = np.zeros_like(h), np.zeros_like(h)
    ahead[left] = _column_share(hl, h[left], bed[left] >= bed[right])
    behind[right] = _column_share(hr, h[right], bed[right] >= bed[left])
    room: F64 = np.minimum(behind[left], ahead[right])
    return room


def _limited_slope(a: F64, wet: BOOL, axis: int) -> F64:
    """Minmod slope of `a` per cell along `axis`; zero in or beside a cell that is not wet."""
    left, right = _sides(a.ndim, axis)
    difference = np.where(wet[left] & wet[right], a[right] - a[left], 0.0)
    behind, ahead = np.zeros_like(a), np.zeros_like(a)
    behind[right], ahead[left] = difference, difference
    size = np.minimum(np.abs(behind), np.abs(ahead))
    slope: F64 = np.where(behind * ahead > 0.0, np.copysign(size, ahead), 0.0)
    return slope


def _depths_at_face(hl: F64, hr: F64, slope: F64, axis: int) -> tuple[F64, F64]:
    """Interface depths carried on to the face along `slope`, the slope of the depth in each cell.

    No further than to where they meet. So depths that are equal stay equal, as in a lake at rest,
    whatever the depth of the lake does.
    """
    left, right = _sides(slope.ndim, axis)
    jump, gradual = hr - hl, 0.5 * (slope[left] + slope[right])
    share = np.where(
        jump * gradual > 0.0,
        np.minimum(np.abs(jump) / np.maximum(np.abs(gradual), 1e-300), 1.0),
        0.0,
    )
    at_left: F64 = hl + 0.5 * share * slope[left]
    at_right: F64 = hr - 0.5 * share * slope[right]
    return np.maximum(at_left, 0.0), np.maximum(at_right, 0.0)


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


def _bare_step(bed: F64, w: F64, slope: F64, me: Any, nb: Any) -> F64:
    """How much of the step from `me` to `nb` stands clear of the water below it, less any slope.

    Positive where `nb` is the upper one. `w` is the surface.
    """
    step = bed[nb] - bed[me] - slope
    up = np.minimum(np.maximum(bed[nb] - w[me], 0.0), np.maximum(step, 0.0))
    down = np.minimum(np.maximum(bed[me] - w[nb], 0.0), np.maximum(-step, 0.0))
    bare: F64 = up - down
    return bare


def _bare_share(bare: F64, donor: F64) -> F64:
    """How much of a drop is bare, from 0 on a slope under water to 1 at a cliff.

    `bare` is the clear height of the step and `donor` the depth above it, both in metres.
    """
    clear = np.maximum(bare, 0.0)
    share: F64 = clear / np.maximum(clear + donor, 1e-300)
    return share


def _fall_gain(un: F64, bare: F64, given: F64, weight: F64) -> F64:
    """Momentum that water gains going down a step with a bare face, at half the fall.

    The other half is spent where it lands. That is what the centred source gave, but in proportion
    to the water that falls and not to what stands at the edge: a film held up on a cliff would
    otherwise push the channel below it for as long as it stays there.
    """
    before = np.maximum(un, 0.0)
    after = np.sqrt(before * before + weight * np.maximum(bare, 0.0))
    gain: F64 = np.maximum(given, 0.0) * (after - before)
    return gain


def _climb_toll(
    un: F64, depth: F64, beyond: F64, step: F64, given: F64, weight: F64, dry: float
) -> F64:
    """Momentum that water spends on a step it climbs by its velocity head, where no source does.

    `un` is the speed towards the step, `depth` the depth below it, `beyond` the depth on top,
    `step` its height less any slope, `given` the mass flux and `weight` `g cos(theta)`. Where the
    step stands above the water, the surface-gradient source charges half the climb to the cell on
    top and half to the one below. But the lower one pays only for the share of its column that
    the water on top touches, the upper one only for the water that is there already, and neither
    pays while the top is dry. The flux charges for the share `1 - beyond / depth` that is missing:
    what crosses keeps `sqrt(un^2 - 2 g cos(theta) climb)`.
    """
    share = np.where(beyond > dry, np.minimum(beyond, depth) / np.maximum(depth, 1e-12), 0.0)
    left = np.sqrt(np.maximum(un * un - 2.0 * weight * step * (1.0 - share), 0.0))
    toll: F64 = np.where((step > depth) & (un > 0.0) & (given > 0.0), given * (un - left), 0.0)
    return toll


Cells = tuple[NDArray[np.intp], NDArray[np.intp]]


@dataclass
class _Link:
    """The corner links of one diagonal, at the vertices where they carry something.

    `me` and `nb` index the cells either side, `nb` being the one a row further on. `side` is +1
    where `nb` is a column to the right and -1 where it is to the left. `weight` runs from 0, where
    the water can go round the corner through faces, to 1, where it cannot. `hl` and `hr` are the
    interface depths of `me` and `nb` across the corner.
    """

    me: Cells
    nb: Cells
    side: float
    weight: F64
    hl: F64
    hr: F64


def _column_share(part: F64, whole: F64, if_empty: BOOL | np.bool_) -> F64:
    share: F64 = np.where(whole > 0.0, part / np.maximum(whole, 1e-300), if_empty)
    return share


def _turned(a: F64, transpose: bool, flip_rows: bool, flip_columns: bool) -> F64:
    """A view of `a` in which some bank lies towards higher rows and rises with the columns."""
    seen = a.T if transpose else a
    return seen[:: -1 if flip_rows else 1, :: -1 if flip_columns else 1]


def _turned_back(a: F64, transpose: bool, flip_rows: bool, flip_columns: bool) -> F64:
    seen = a[:: -1 if flip_rows else 1, :: -1 if flip_columns else 1]
    return seen.T if transpose else seen


def _treads(up: F64, back: F64, clear: F64) -> tuple[F64, F64]:
    """`(wider, lean)` along banks that stand towards higher rows and step up as columns grow.

    `up` is how far each cell is shut towards the bank, `back` towards lower columns and `clear`
    how open the face to the next column is, all from 0 to 1. Between two risers of such a bank
    lies a tread. `wider` is what the smooth bank adds to the width of each face along it, `lean`
    what it adds to the half of a corner link that stands for the way through the riser.

    The counts are sums of shares and not of cells, so that a bank the water nearly tops counts
    nearly not at all, and nothing switches.
    """
    rows, columns = up.shape
    before, after = np.zeros_like(up), np.zeros_like(up)
    from_riser, to_riser = np.zeros_like(up), np.zeros_like(up)
    for c in range(columns):
        before[:, c] = up[:, c]
        from_riser[:, c] = back[:, c]
        if c > 0:
            before[:, c] += up[:, c] * clear[:, c - 1] * before[:, c - 1]
            from_riser[:, c] += clear[:, c - 1] * up[:, c - 1] * from_riser[:, c - 1]
    # how much of a riser there is between each cell and the next, with the tread ending there
    riser = np.zeros((rows, columns - 1))
    riser[:-1] = clear[:-1] * (1.0 - up[:-1, 1:]) * back[1:, 1:]
    for c in range(columns - 1, -1, -1):
        after[:, c] = up[:, c]
        if c < columns - 1:
            after[:, c] += up[:, c] * clear[:, c] * after[:, c + 1]
            to_riser[:, c] = riser[:, c] + clear[:, c] * up[:, c + 1] * to_riser[:, c + 1]
    n1, n2 = before[:-1, :-1], after[1:, 1:]
    lean = riser[:-1] * up[:-1, :-1] * up[1:, 1:]
    lean *= 0.5 * (n1 - n2) / np.maximum(n1 + n2, 1e-300)

    lean_behind, lean_ahead = np.zeros_like(up), np.zeros_like(up)
    for c in range(1, columns):
        lean_behind[:, c] = clear[:, c - 1] * up[:, c - 1] * lean_behind[:, c - 1]
        lean_behind[1:, c] += lean[:, c - 1]
    for c in range(columns - 2, -1, -1):
        lean_ahead[:, c] = clear[:, c] * up[:, c + 1] * lean_ahead[:, c + 1]
        lean_ahead[:-1, c] += lean[:, c]
    first, second = (slice(None), slice(None, -1)), (slice(None), slice(1, None))
    n1, n2 = before[first], after[second]
    on = clear * up[first] * up[second]
    share = n1 / np.maximum(n1 + n2, 1e-300)
    wider = from_riser[first] * to_riser[second] * (share - 0.5)
    wider += lean_behind[first] * to_riser[second] * (1.0 - share)
    wider += from_riser[first] * lean_ahead[second] * share
    return on * wider, lean


def _bank_widths(
    h: F64, exchanged: list[tuple[F64, F64]]
) -> tuple[list[F64], dict[float, tuple[F64, F64]]]:
    """How wide the faces along a bank are, and what a corner link gets for each way it stands for.

    The grid draws a bank that runs across it as a staircase. In uniform flow every cell of a tread
    then has water aimed at a closed face, and the cell behind each riser has none coming in. The
    two are equal over a period of the staircase, but only corner links carry anything past a
    riser. Where a tread is longer than two cells the rest piled up, and the pile was a drag: up to
    v0.6.0 channels at 3 to 37 degrees to the grid ran at 0.63 to 0.97 of their speed.

    A smooth bank through the risers would open the faces of a tread bit by bit. Of `n` cells the
    `i`th face, from the riser behind, has the width `1/2 + i / n` in place of 1, and the corner
    past the riser ahead takes the 1/2 that is left over. Where treads differ, `n1` before a riser
    and `n2` after it, that 1/2 is `n1 / (n1 + n2)`. The mean is 1, so a channel keeps its
    discharge, and uniform flow is in balance in every cell.

    The two ways are those of `_corner_links`: by the cell beside the upper one, and below it.
    """
    wet = h > 0.0
    # how far each cell is shut towards each side; what is not there is a wall
    down, up, right, left = (np.where(wet, 1.0, 0.0) for _ in range(4))
    for (near, far), (hl, hr), axis in zip(
        ((down, up), (right, left)), exchanged, (0, 1), strict=True
    ):
        lower, upper = _sides(2, axis)
        near[lower] = np.where(wet[lower], 1.0 - _column_share(hl, h[lower], np.False_), 0.0)
        far[upper] = np.where(wet[upper], 1.0 - _column_share(hr, h[upper], np.False_), 0.0)
    clear: list[F64] = []
    for (near, far), axis in (((down, up), 0), ((right, left), 1)):
        lower, upper = _sides(2, axis)
        both = wet[lower] & wet[upper]
        clear.append(np.where(both, (1.0 - near[lower]) * (1.0 - far[upper]), 0.0))

    found: dict[tuple[bool, bool, bool], tuple[F64, F64]] = {}
    for transpose in (False, True):
        for flip_rows in (False, True):
            for flip_columns in (False, True):
                turn = transpose, flip_rows, flip_columns
                towards = (right, left) if transpose else (down, up)
                behind = (up, down) if transpose else (left, right)
                wider, lean = _treads(
                    _turned(towards[flip_rows], *turn),
                    _turned(behind[flip_columns], *turn),
                    _turned(clear[0 if transpose else 1], *turn),
                )
                found[turn] = _turned_back(wider, *turn), _turned_back(lean, *turn)

    def total(turns: list[tuple[bool, bool, bool]], which: int) -> F64:
        """Opposite turns first, so that mirrored problems add in the same order."""
        a, b, c, d = (found[turn][which] for turn in turns)
        both: F64 = (a + b) + (c + d)
        return both

    widths = [
        np.maximum(
            1.0
            + total([(t, False, False), (t, True, True), (t, False, True), (t, True, False)], 0),
            0.0,
        )
        for t in (True, False)
    ]
    shares: dict[float, tuple[F64, F64]] = {}
    for side, turns in _CORNER_TURNS.items():
        beside, below = (
            np.minimum(np.maximum(0.5 + (found[a][1] + found[b][1]), 0.0), 1.0) for a, b in turns
        )
        shares[side] = beside, below
    return widths, shares


_CORNER_TURNS = {
    1.0: (((False, True, True), (True, False, False)), ((False, False, False), (True, True, True))),
    -1.0: (
        ((False, True, False), (True, True, False)),
        ((False, False, True), (True, False, True)),
    ),
}
"""For the corners of each side, by the cell beside the upper one and by the one below it: the two
turns of `_bank_widths` in which that cell is the bank at a riser."""


def _corner_links(
    h: F64,
    bed: F64,
    mask: BOOL,
    may_open: dict[float, BOOL],
    exchanged: list[tuple[F64, F64]],
    ways: dict[float, tuple[F64, F64]],
    across: Callable[[Cells, Cells, float], tuple[F64, F64]],
) -> list[_Link]:
    """Links between cells that share only a corner, where the way round it is shut or narrow.

    There are two ways round a corner, each through one of the other two cells. A way counts by the
    share of the water that can take it: the share of the column that clears its first sill, or its
    second if that is less, over the share that clears the corner's own. It counts in the direction
    that passes more. The link gets half of what each way lacks: 0 in open water, 1/2 at the corner
    of a bank, 1 where the corner is the only way.

    What a bank holds must not matter. If any exchange with it made a way round, a film draining
    off the bank would shut the only link there is. `may_open` marks the corners that are not
    the crest of something (`draining_corners`); the others carry nothing.

    `exchanged` holds the interface depths at the faces of each axis; `across` gives them for a
    pair of cells that share a corner.
    """
    # shares[axis][k][r, c]: of the column of the first (k = 0) or second cell at that face, how
    # much clears it. An empty cell on the way is no obstacle if it is downhill from there
    shares: list[tuple[F64, F64]] = []
    for axis, (hl, hr) in enumerate(exchanged):
        left, right = _sides(h.ndim, axis)
        shares.append(
            (
                _column_share(hl, h[left], bed[left] >= bed[right]),
                _column_share(hr, h[right], bed[right] >= bed[left]),
            )
        )
    (down, up), (east, west) = shares
    wet = h > 0.0
    links: list[_Link] = []
    first, second = slice(None, -1), slice(1, None)
    every = slice(None)
    for side in (1.0, -1.0):
        # `me` is the upper cell. Seen from it, `ahead` moves along the row towards `nb`'s column
        near, far = (first, second) if side > 0.0 else (second, first)
        ahead, back = (east, west) if side > 0.0 else (west, east)
        # via the cell beside `me` in its own row, then via the one below it
        beside = np.maximum(
            np.minimum(ahead[first, every], down[every, far]),
            np.minimum(up[every, far], back[first, every]),
        )
        below = np.maximum(
            np.minimum(down[every, near], ahead[second, every]),
            np.minimum(back[second, every], up[every, near]),
        )
        narrow = (beside < 1.0) | (below < 1.0)
        narrow &= may_open[side] & mask[first, near] & mask[second, far]
        narrow &= wet[first, near] | wet[second, far]
        rows, cols = np.nonzero(narrow)
        if rows.size == 0:
            continue
        ahead_by = 1 if side > 0.0 else 0
        me, nb = (rows, cols + 1 - ahead_by), (rows + 1, cols + ahead_by)
        hl, hr = across(me, nb, side)
        there = _column_share(hl, h[me], bed[me] >= bed[nb])
        and_back = _column_share(hr, h[nb], bed[nb] >= bed[me])
        direct = np.maximum(np.maximum(there, and_back), 1e-300)
        by_beside, by_below = (way[narrow] for way in ways[side])
        weight = by_beside * (1.0 - np.minimum(beside[narrow] / direct, 1.0)) + by_below * (
            1.0 - np.minimum(below[narrow] / direct, 1.0)
        )
        links.append(_Link(me, nb, side, weight, hl, hr))
    return links


class _Fit:
    """What the neighbours along one direction say about the slope of the surface in each cell.

    All steps are taken the same way along the direction, so the two neighbours of a cell add. For
    each cell, `total` is the sum of the steps to the neighbours that touch all its water and
    `count` how many there are. `pull` and `present` are the same for those that stand above it,
    each step cut to the share of the column it touches, and `silent` is the sum of the rest.
    """

    def __init__(self, shape: tuple[int, ...], side: float = 0.0) -> None:
        self.side = side
        self.total, self.count = np.zeros(shape), np.zeros(shape)
        self.pull, self.present, self.silent = (np.zeros(shape) for _ in range(3))

    def add(
        self,
        h: F64,
        w: F64,
        bed: F64,
        usable: BOOL,
        me: Any,
        nb: Any,
        weight: F64 | float,
        slope: F64,
        along: F64,
        passed: F64,
        bare: F64,
    ) -> None:
        """Both ends of the faces or links between the cells `me` and `nb`.

        `slope` is the part of the bed's step from `me` to `nb` that is slope, `along` the velocity
        in that direction, `passed` the mass flux in it and `bare` the part of the step that is a
        bare face nothing is climbing: water above it does not pull on the water below
        (`_fall_gain`).
        """
        raw = w[nb] - w[me]
        for here, there, climb, away, arrives in (
            (me, nb, raw, -along[me], -passed),
            (nb, me, -raw, along[nb], passed),
        ):
            # over an edge the water here cannot be pulled by more than its own depth, unless it
            # has just come up over it and is paying for the climb. Moving away from the edge is
            # not enough: with nothing coming up, that water never climbed it
            came_up = (away > 0.0) & (arrives > 0.0)
            edge = (bed[here] > bed[there]) & ~came_up
            climb = np.where(edge, np.maximum(climb, -(h[here] + np.abs(slope))), climb)
            climb = climb - np.maximum(bare if here is me else -bare, 0.0)
            step = climb if here is me else -climb
            above = bed[there] > w[here]
            solid = weight * (~above & ((climb <= 0.0) | usable[there]))
            film = weight * (above & usable[there])
            share = np.minimum(h[there], h[here]) / np.maximum(h[here], 1e-12)
            self.total[here] += solid * step
            self.count[here] += solid
            self.pull[here] += film * share * step
            self.present[here] += film
            self.silent[here] += film * (1.0 - share)


def _solve_fit(fits: list[_Fit], cells: Any, known: tuple[F64, F64] | None) -> tuple[F64, F64]:
    """Slope per cell width at `cells`: along x and y, `fits` being x, y, then the diagonals.

    With `known`, a first estimate of the slope, the neighbours that stand above count as well.
    Where the neighbours all lie on one line the slope is along it.
    """
    terms: list[tuple[F64, F64]] = []
    for k, fit in enumerate(fits):
        total, count = fit.total[cells], fit.count[cells]
        if known is not None:
            along = known[k] if k < 2 else fit.side * known[0] + known[1]
            total = total + (fit.pull[cells] + fit.silent[cells] * along)
            count = count + fit.present[cells]
        terms.append((total, count))
    (rx, a), (ry, c) = terms[:2]
    if len(fits) == 2:
        return rx / np.maximum(a, 1.0), ry / np.maximum(c, 1.0)
    ahead, behind, part, b = (np.zeros_like(a) for _ in range(4))
    for fit, (total, count) in zip(fits[2:], terms[2:], strict=True):
        ahead += fit.side * total
        behind += total
        part += count
        b += fit.side * count
    rx, ry, a, c = rx + ahead, ry + behind, a + part, c + part
    determinant, trace = a * c - b * b, a + c
    plane = determinant > 1e-9 * trace * trace
    scale = np.where(plane, determinant, np.maximum(trace * trace, 1e-300))
    gx = np.where(plane, c * rx - b * ry, a * rx + b * ry) / scale
    gy = np.where(plane, a * ry - b * rx, b * rx + c * ry) / scale
    return gx, gy


@dataclass(frozen=True)
class _Ground:
    """What does not change during a run, cut to the active window."""

    mask: BOOL
    wall_bed: F64
    outflow: BOOL
    """Every cell that lets water out, downstream or sideways."""
    has_outflow: bool
    side_outlet: BOOL | None
    """Those of them that are side outlets. None where the window has none."""
    cos_theta: F64
    weight: F64
    open_faces: list[BOOL]
    planar_steps: list[F64]
    corner_slopes: dict[float, F64]
    corner_planes: dict[float, F64]
    may_open: dict[float, BOOL]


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
        compiled: bool = True,
        side_outlet_mask: BOOL | None = None,
    ) -> None:
        """`side_outlet_mask` are cells that let water out sideways, counted apart from
        `outflow_mask`. None and an empty mask both mean a closed edge.

        `compiled=False` takes the steps with `_stage` below, the reference, and not with
        `solver_kernel.py`. The values are equal; it is several times slower."""
        self.compiled = compiled
        if bed.shape != domain_mask.shape:
            raise ValueError("bed and domain_mask must have the same shape")
        # Copies, because the compiled step takes only arrays that are contiguous and writable
        self.bed = np.array(bed, dtype=np.float64, order="C")
        self.mask = np.array(domain_mask, dtype=bool, order="C")
        self.outflow = np.ascontiguousarray(outflow_mask, dtype=bool) & self.mask
        side = checked_side_outlets(side_outlet_mask, self.outflow, self.mask)
        self.side_outlet = None if side is None else side.copy()
        self.outlets = self.outflow
        if self.side_outlet is not None:
            self.outlets = np.ascontiguousarray(self.outflow | self.side_outlet)
        if not np.isfinite(self.bed[self.mask]).all():
            raise ValueError("the bed must be finite inside the domain")
        self.erodible0 = np.where(self.mask, np.asarray(erodible_depth, dtype=np.float64), 0.0)
        if not (np.isfinite(self.erodible0).all() and (self.erodible0 >= 0.0).all()):
            raise ValueError("the erodible depth must be finite and not negative")
        self.p = parameters
        self.s = settings
        self.g = float(gravity)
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
            self.planar_steps.append(_planar_step(self.wall_bed, self.mask, left, right))
        self.corner_planes = {
            side: _planar_corner(self.wall_bed, self.mask, side) for side in (1.0, -1.0)
        }
        self.may_open, self.notches_shut = draining_corners(self.bed, self.mask, self.outlets)
        whole = {
            side: _corner_slope(self.wall_bed, self.planar_steps, side) for side in (1.0, -1.0)
        }
        self.corner_slopes = _even_corners(self.wall_bed, self.mask, self.may_open, whole)

    # -- one step -------------------------------------------------------------------------------

    def _celerity(self, h: F64, cos_theta: F64) -> F64:
        """`sqrt(g h cos(theta))`, the speed of a long wave on still water."""
        celerity: F64 = np.sqrt(self.g * cos_theta * np.maximum(h, 0.0))
        return celerity

    def _cfl_step(self, wave_speed: F64, wet: BOOL) -> float:
        return self._cfl_limit(float(np.max(wave_speed, where=wet, initial=0.0)))

    def _cfl_limit(self, fastest: float) -> float:
        if fastest <= 1e-12:
            return self.s.max_time_s
        return self.s.cfl * self.dx / fastest

    def timestep(self, h: F64, u: F64, v: F64, cos_theta: F64 | None = None) -> float:
        cos_theta = self.cos_theta if cos_theta is None else cos_theta
        fastest = np.hypot(u, v) + self._celerity(h, cos_theta)
        return self._cfl_step(fastest, h > self.s.dry_depth_m)

    def _corner_slope_part(
        self, slope: F64, w: F64, wet: BOOL, at_rest: BOOL, me: Cells, nb: Cells
    ) -> F64:
        """`_slope_part` between cells that share a corner."""
        fall = w[nb] - w[me]
        follows = np.abs(fall)
        resting = at_rest[me] | at_rest[nb]
        follows = np.where(
            resting, np.minimum(follows, self.p.mu * self.dx * math.sqrt(2.0)), follows
        )
        follows = np.minimum(follows, np.abs(slope)) * ((slope * fall > 0.0) & wet[me] & wet[nb])
        part: F64 = np.copysign(follows, slope)
        return part

    def _corner_depths(
        self,
        h: F64,
        u: F64,
        v: F64,
        w: F64,
        bed: F64,
        weight: F64,
        wet: BOOL,
        at_rest: BOOL,
        slopes: dict[float, F64],
        me: Cells,
        nb: Cells,
        side: float,
    ) -> tuple[F64, F64]:
        """Interface depths between cells that share a corner: as at a face, along the diagonal."""
        slope = slopes[side][me[0], np.minimum(me[1], nb[1])]
        step = bed[nb] - bed[me] - self._corner_slope_part(slope, w, wet, at_rest, me, nb)
        towards_nb = np.maximum((side * u[me] + v[me]) * math.sqrt(0.5), 0.0)
        towards_me = np.minimum((side * u[nb] + v[nb]) * math.sqrt(0.5), 0.0)
        hl = h[me] - np.maximum(step, 0.0) + towards_nb**2 / (2.0 * weight[me])
        hr = h[nb] - np.maximum(-step, 0.0) + towards_me**2 / (2.0 * weight[nb])
        return np.clip(hl, 0.0, h[me]), np.clip(hr, 0.0, h[nb])

    def _corner_flux(
        self,
        link: _Link,
        h: F64,
        u: F64,
        v: F64,
        w: F64,
        bed: F64,
        weight: F64,
        wet: BOOL,
        at_rest: BOOL,
        planes: dict[float, F64],
        slopes: dict[float, F64],
    ) -> list[F64]:
        """What a corner link passes from `me` to `nb`, per metre of cell side.

        The mass, then `h u` and `h v` as `me` gives them, then `h u` and `h v` as `nb` gets them.
        They differ by what the water spends on the step (`_climb_toll`), as at a face: the step is
        charged less `planes`, the part of it that is an even slope along the diagonal. What
        `_corner_depths` takes out of the step will not do here. In a notch that is all of it, and
        a step in a diagonal channel would then be climbed for nothing.

        The link stands for the channel's cross-section carried through the corner. For flow along
        the diagonal that is `dx / sqrt(2)` wide, the spacing of the cell centres across it. Flow
        along an axis would cross a whole face, so there the link passes what a face would.
        """
        me, nb, side = link.me, link.nb, link.side
        half = math.sqrt(0.5)
        un_l, un_r = (side * u[me] + v[me]) * half, (side * u[nb] + v[nb]) * half
        ut_l, ut_r = (side * v[me] - u[me]) * half, (side * v[nb] - u[nb]) * half
        f_h, f_n, f_t, _ = _hll_flux(
            link.hl,
            un_l,
            ut_l,
            np.sqrt(weight[me] * link.hl),
            link.hr,
            un_r,
            ut_r,
            np.sqrt(weight[nb] * link.hr),
        )
        held = at_rest[me] & at_rest[nb]
        held &= np.abs(w[nb] - w[me]) <= self.p.mu * self.dx * math.sqrt(2.0)
        f_h[held] = 0.0

        def widening(cells: Cells) -> F64:
            """1 for flow along a diagonal, 2 along an axis."""
            speeds = np.abs(u[cells]), np.abs(v[cells])
            larger = np.maximum(*speeds)
            ratio = np.where(larger > 0.0, np.minimum(*speeds) / np.maximum(larger, 1e-300), 1.0)
            wide: F64 = 2.0 / (1.0 + ratio)
            return wide

        upwind = np.sign(un_l + un_r)
        wide = 0.5 * ((1.0 + upwind) * widening(me) + (1.0 - upwind) * widening(nb))
        size = half * link.weight * wide
        f_h, f_n, f_t = f_h * size, f_n * size, f_t * size
        plane = planes[side][me[0], np.minimum(me[1], nb[1])]
        rise = bed[nb] - bed[me] - self._corner_slope_part(plane, w, wet, at_rest, me, nb)
        dry = self.s.dry_depth_m
        to_nb = _climb_toll(un_l, h[me], h[nb], rise, f_h, weight[me], dry)
        to_me = _climb_toll(-un_r, h[nb], h[me], -rise, -f_h, weight[nb], dry)
        bare = _bare_step(bed, w, slopes[side][me[0], np.minimum(me[1], nb[1])], me, nb)
        to_nb -= _fall_gain(un_l, -bare, f_h, weight[me])
        to_me -= _fall_gain(-un_r, bare, -f_h, weight[nb])
        out = [f_h]
        for along in (f_n - to_me, f_n - to_nb):
            out += [(side * along - f_t) * half, (along + side * f_t) * half]
        return out

    @staticmethod
    def _total(
        shape: tuple[int, ...],
        faces: list[tuple[int, F64, F64]],
        corners: list[tuple[_Link, F64, F64]],
    ) -> F64:
        """What each cell gives away: `from_left` at the first cell of a face or link, less
        `from_right` at the second. One sum per direction, then the sum of those."""
        straight = [np.zeros(shape) for _ in faces]
        for total, (axis, from_left, from_right) in zip(straight, faces, strict=True):
            left, right = _sides(len(shape), axis)
            total[left] = from_left
            total[right] -= from_right
        out: F64 = straight[0] + straight[1]
        if corners:
            diagonal = np.zeros(shape)
            for link, from_left, from_right in corners:
                total = np.zeros(shape)
                total[link.me] = from_left
                total[link.nb] -= from_right
                diagonal += total
            out += diagonal
        return out

    def _surface_gradient(
        self,
        h: F64,
        u: F64,
        v: F64,
        w: F64,
        bed: F64,
        usable: BOOL,
        planar: list[F64],
        slopes: dict[float, F64],
        bare: list[F64],
        passed: list[F64],
        links: list[_Link],
        passed_corners: list[F64],
    ) -> tuple[F64, F64]:
        """Least-squares `grad(h + b)` over the neighbours that touch this cell's water.

        `usable` marks the wet cells of the domain. `passed` and `passed_corners` are the mass
        fluxes at the faces of each axis and at the links. A neighbour that holds no water and
        stands higher than this cell is a wall: it takes no part, and the slope is read from the
        other side alone. Counting it as level instead halves the drive of every cell along a bank.
        With walls on both sides of an axis there is no slope along it, which is what keeps a lake
        with dry banks at rest. A corner neighbour takes part by the weight of its link.

        A neighbour that stands above this cell's water and holds a little touches only the share
        `h_nb / h` of the column. It pulls by that share; about the rest it says nothing, and there
        the slope the other neighbours give is kept.
        """
        fits: list[_Fit] = []
        for axis in (1, 0):
            left, right = _sides(w.ndim, axis)
            fits.append(_Fit(w.shape))
            normal, across = (v if axis == 0 else u), passed[axis]
            step = np.where(across * bare[axis] > 0.0, 0.0, bare[axis])
            fits[-1].add(h, w, bed, usable, left, right, 1.0, planar[axis], normal, across, step)
        for link, across in zip(links, passed_corners, strict=True):
            slope = slopes[link.side][link.me[0], np.minimum(link.me[1], link.nb[1])]
            fits.append(_Fit(w.shape, side=link.side))
            along = link.side * u + v
            step = _bare_step(bed, w, slope, link.me, link.nb)
            step = np.where(across * step > 0.0, 0.0, step)
            fits[-1].add(
                h, w, bed, usable, link.me, link.nb, link.weight, slope, along, across, step
            )
        gx, gy = _solve_fit(fits, (slice(None), slice(None)), None)
        present = fits[0].present + fits[1].present
        for fit in fits[2:]:
            present += fit.present
        cells = np.nonzero(present)
        if cells[0].size:
            known = gx[cells], gy[cells]
            gx[cells], gy[cells] = _solve_fit(fits, cells, known)
        return gx / self.dx, gy / self.dx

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

    def _ground(self, window: tuple[slice, slice]) -> _Ground:
        rows, cols = window
        between = (
            (slice(rows.start, rows.stop - 1), cols),
            (rows, slice(cols.start, cols.stop - 1)),
        )
        corner = (between[0][0], between[1][1])
        outflow = self.outlets[window]
        side = None if self.side_outlet is None else self.side_outlet[window]
        return _Ground(
            mask=self.mask[window],
            wall_bed=self.wall_bed[window],
            outflow=outflow,
            has_outflow=bool(outflow.any()),
            side_outlet=side if side is not None and side.any() else None,
            cos_theta=self.cos_theta[window],
            weight=self.g * self.cos_theta[window],
            open_faces=[self.open_faces[axis][between[axis]] for axis in (0, 1)],
            planar_steps=[self.planar_steps[axis][between[axis]] for axis in (0, 1)],
            corner_slopes={side: self.corner_slopes[side][corner] for side in (1.0, -1.0)},
            corner_planes={side: self.corner_planes[side][corner] for side in (1.0, -1.0)},
            may_open={side: self.may_open[side][corner] for side in (1.0, -1.0)},
        )

    def _stage(
        self, ground: _Ground, h: F64, hu: F64, hv: F64, erodible: F64, dt: float, flags: RunFlags
    ) -> tuple[float, float, float, F64, F64]:
        """One explicit step of `dt`, in place.

        Returns the volumes (m3) entrained, let out downstream and let out sideways, and the
        velocities it ended with.
        """
        mask, wall_bed, outflow = ground.mask, ground.wall_bed, ground.outflow
        cos_theta, weight = ground.cos_theta, ground.weight
        open_faces, planar_steps = ground.open_faces, ground.planar_steps
        corner_slopes, corner_planes = ground.corner_slopes, ground.corner_planes
        may_open = ground.may_open
        entrained = left_domain = left_sideways = 0.0
        u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
        wet = (h > self.s.dry_depth_m) & mask
        surface = h + wall_bed

        # Coulomb friction holds a cell at rest while its surface is no steeper than mu
        at_rest = (u == 0.0) & (v == 0.0)
        yield_step = self.p.mu * self.dx
        dry = h <= 0.0
        moving = wet & ~at_rest

        # Every flux below is accumulated per direction and the directions are added last, so
        # that mirrored and transposed problems give mirrored and transposed results exactly.
        scale = dt / self.dx
        faces: list[list[F64]] = []
        bare_steps: list[F64] = []
        exchanged: list[tuple[F64, F64]] = []
        slopes_run: list[F64] = []
        blocked: list[BOOL] = []
        for axis in (0, 1):
            # axis 0 indexes rows (y, north-up), axis 1 indexes columns (x)
            left, right = _sides(h.ndim, axis)
            normal = v if axis == 0 else u
            # a wall on either side closes the face entirely
            slope = _slope_part(planar_steps[axis], surface, wet, at_rest, yield_step, axis)
            lift = (
                np.maximum(normal[left], 0.0) ** 2 / (2.0 * weight[left]),
                np.minimum(normal[right], 0.0) ** 2 / (2.0 * weight[right]),
            )
            exchanged.append(
                _reconstructed_depths(h, wall_bed, open_faces[axis], axis, slope, lift)
            )
            slopes_run.append(slope)
        widths, ways = _bank_widths(h, exchanged)
        for axis in (0, 1):
            left, right = _sides(h.ndim, axis)
            normal, transverse = (v, u) if axis == 0 else (u, v)
            (hl, hr), slope = exchanged[axis], slopes_run[axis]
            # each side's depth at the face itself, along its slope in the cell
            slope_of_h = _limited_slope(h, moving, axis)
            face_l, face_r = _depths_at_face(hl, hr, slope_of_h, axis)
            f_h, f_n, f_t, lean = _hll_flux(
                face_l,
                normal[left],
                transverse[left],
                np.sqrt(weight[left] * face_l),
                face_r,
                normal[right],
                transverse[right],
                np.sqrt(weight[right] * face_r),
            )
            f_h, f_n, f_t = f_h * widths[axis], f_n * widths[axis], f_t * widths[axis]
            left_out = _pressure_left_out(face_l, weight[left], face_r, weight[right], lean)
            passed_on = _room(h, wall_bed, hl, hr, axis) * left_out
            # What friction holds does not flow. The velocity is zero on both sides, so all a
            # face like this could pass is the viscosity's own mass flux, which no force drives
            held = at_rest[left] & at_rest[right]
            held &= np.abs(surface[right] - surface[left]) <= yield_step
            f_h[held] = 0.0
            passed_on[held] = 0.0
            f_n += passed_on
            rise = wall_bed[right] - wall_bed[left] - slope
            first = normal[left], h[left], h[right], rise, f_h, weight[left]
            second = -normal[right], h[right], h[left], -rise, -f_h, weight[right]
            to_right, to_left = (_climb_toll(*end, self.s.dry_depth_m) for end in (first, second))
            bare = _bare_step(wall_bed, surface, planar_steps[axis], left, right)
            to_right -= _fall_gain(normal[left], -bare, f_h, weight[left])
            to_left -= _fall_gain(-normal[right], bare, -f_h, weight[right])
            # mass, then normal and transverse momentum: what the left cell gives and what the
            # right one gets. They differ by what the step itself took or gave
            faces.append([f_h, f_n - to_left, f_t, f_n - to_right])
            bare_steps.append(bare)
            # a cell whose own water can leave neither way has no use for momentum along this
            # axis: it is spent on the walls, whatever falls in over them. A dry cell has none
            # of its own yet, and what enters it keeps its momentum
            stuck = np.ones(h.shape, dtype=bool)
            stuck[left] = (hl <= 0.0) & (~dry[left] | (hr <= 0.0))
            stuck[right] &= (hr <= 0.0) & (~dry[right] | (hl <= 0.0))
            blocked.append(stuck)

        corner_depths = partial(
            self._corner_depths, h, u, v, surface, wall_bed, weight, wet, at_rest, corner_slopes
        )
        links = _corner_links(h, wall_bed, mask, may_open, exchanged, ways, corner_depths)
        corners = [
            self._corner_flux(
                link, h, u, v, surface, wall_bed, weight, wet, at_rest, corner_planes, corner_slopes
            )
            for link in links
        ]
        for link in links:
            some = link.weight > 0.0
            leaves_me = some & ((link.hl > 0.0) | (dry[link.me] & (link.hr > 0.0)))
            leaves_nb = some & ((link.hr > 0.0) | (dry[link.nb] & (link.hl > 0.0)))
            for stuck in blocked:
                stuck[link.me] &= ~leaves_me
                stuck[link.nb] &= ~leaves_nb

        # Conservative positivity limiter (Zalesak-style). Without corner links the flux cannot
        # empty a cell at CFL <= 0.5; it stands behind them, behind CFL settings above that and
        # behind the `min_dt_s` floor. Each donor cell's outgoing fluxes are scaled by one
        # factor so it gives away at most what it holds, and the same scaled flux is used on
        # both sides of every face, so the scheme stays exactly conservative.
        outgoing = self._total(
            h.shape,
            [(axis, np.maximum(f[0], 0.0), np.minimum(f[0], 0.0)) for axis, f in enumerate(faces)],
            [
                (link, np.maximum(f[0], 0.0), np.minimum(f[0], 0.0))
                for link, f in zip(links, corners, strict=True)
            ],
        )
        outgoing *= scale
        available = np.maximum(h, 0.0)
        over_drawn = outgoing > available
        if over_drawn.any():
            # a hair under one, so that rounding cannot take the last of the water twice
            spare = available * (1.0 - 1e-15)
            limiter = np.where(over_drawn, spare / np.maximum(outgoing, 1e-300), 1.0)
            for axis, fluxes in enumerate(faces):
                left, right = _sides(h.ndim, axis)
                donor = np.where(fluxes[0] >= 0.0, limiter[left], limiter[right])
                for flux in fluxes:
                    flux *= donor
            for link, fluxes in zip(links, corners, strict=True):
                donor = np.where(fluxes[0] >= 0.0, limiter[link.me], limiter[link.nb])
                for flux in fluxes:
                    flux *= donor

        # what each direction gives to h, hu and hv: (at the first cell, at the second), as
        # indices into the fluxes of faces along y, faces along x and corner links
        mass, normal_part, transverse_part = (0, 0), (1, 3), (2, 2)
        dh, dhu, dhv = (
            -scale
            * self._total(
                h.shape,
                [(axis, faces[axis][k[0]], faces[axis][k[1]]) for axis, k in enumerate(ends)],
                [(link, f[n], f[n + 2 * (n > 0)]) for link, f in zip(links, corners, strict=True)],
            )
            for n, ends in enumerate(
                ((mass, mass), (transverse_part, normal_part), (normal_part, transverse_part))
            )
        )

        # Pressure and gravity together, as the slope-aligned surface-gradient source
        # -g cos(theta) h grad(h + b). Exactly zero for a flat free surface at rest, and
        # exactly g sin(theta) for a uniform sheet on a uniform slope -- which is why the
        # Voellmy terminal velocity comes out right. Map-space hydrostatic reconstruction
        # was tried first and under-drove a 20 deg slope by a factor of 7, because at 20 m
        # cells the bed drops 7.3 m per cell against a 2 m flow depth.
        level = np.maximum(h + dh, 0.0) * mask
        dwdx, dwdy = self._surface_gradient(
            level,
            u,
            v,
            level + wall_bed,
            wall_bed,
            (level > self.s.dry_depth_m) & mask,
            planar_steps,
            corner_slopes,
            bare_steps,
            [fluxes[0] for fluxes in faces],
            links,
            [fluxes[0] for fluxes in corners],
        )
        # The gradient acts on the depth it was taken from, or pressure would not cancel between
        # cells and level ground would take momentum. Water that has just fallen in over a bare
        # step is the exception: it is not driven until the next step, or rough ground adds more
        # energy. It counts by the share of the cell's water that fell in and how much of the step
        # was bare. As a switch, a film of 1e-9 m on a cliff, or rounding in the bed, moved a bore
        # by metres of depth.
        fallen = np.zeros(h.shape)
        for axis, (bare, fluxes) in enumerate(zip(bare_steps, faces, strict=True)):
            left, right = _sides(h.ndim, axis)
            from_right, from_left = np.zeros(h.shape), np.zeros(h.shape)
            from_right[left] = np.maximum(-fluxes[0], 0.0) * _bare_share(bare, h[right])
            from_left[right] = np.maximum(fluxes[0], 0.0) * _bare_share(-bare, h[left])
            # the two sides of an axis first, or a mirrored run rounds differently
            fallen += scale * (from_right + from_left)
        share = np.minimum(fallen / np.maximum(level, self.s.dry_depth_m), 1.0)
        column = level - share * np.maximum(level - h, 0.0)
        drive = weight * column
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
            entrained = float(de.sum() * self.cell_area)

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

        # free outflow at the downstream end and at the side outlets
        if ground.has_outflow:
            leaving = h * outflow
            left_domain, left_sideways = self._let_out(leaving, ground.side_outlet)
            h -= leaving
            hu[outflow] = 0.0
            hv[outflow] = 0.0
        return entrained, left_domain, left_sideways, u, v

    def _let_out(self, leaving: F64, side_outlet: BOOL | None) -> tuple[float, float]:
        """The volumes (m3) let out downstream and sideways, of the depths `leaving`.

        Both steps end here, so that they add in the same order.
        """
        if side_outlet is None:
            return float(leaving.sum() * self.cell_area), 0.0
        sideways = leaving * side_outlet
        downstream = leaving * ~side_outlet
        return float(downstream.sum() * self.cell_area), float(sideways.sum() * self.cell_area)

    def _compiled_window(
        self,
        ground: _Ground,
        state: tuple[F64, F64, F64, F64],
        records: tuple[F64, F64, F64],
        work: F64,
    ) -> CompiledWindow:
        from serac.models.runout.solver_kernel import CompiledWindow

        faces, planar = ground.open_faces, ground.planar_steps
        slopes, planes, may_open = ground.corner_slopes, ground.corner_planes, ground.may_open
        return CompiledWindow(
            state=state,
            records=records,
            terrain=(
                ground.mask,
                ground.wall_bed,
                ground.cos_theta,
                ground.weight,
                ground.outflow,
                (faces[0], faces[1]),
                (planar[0], planar[1]),
            ),
            corners=(
                (slopes[1.0], slopes[-1.0]),
                (planes[1.0], planes[-1.0]),
                (may_open[1.0], may_open[-1.0]),
            ),
            work=work,
        )

    def _compiled_stage(
        self,
        window: CompiledWindow,
        has_outflow: bool,
        dt: float,
        ends_at: float,
        flags: RunFlags,
        side_outlet: BOOL | None = None,
    ) -> tuple[float, float, float, bool]:
        """`_stage` with the compiled step, and the records of `run`.

        Returns the volumes (m3) entrained, let out downstream and let out sideways, and whether
        any cell is still wet.
        """
        p, s = self.p, self.s
        negative, clipped, any_wet = window.step(
            (
                dt,
                ends_at,
                self.dx,
                self.g,
                s.dry_depth_m,
                p.mu,
                p.xi_m_s2,
                p.bulk_density,
                p.entrainment_coefficient,
                p.critical_shear_pa,
                s.max_velocity_m_s,
            )
        )
        if negative:
            flags.negative_depth_repairs += negative
            below = window.repaired.ravel()[:negative]
            flags.repaired_volume_m3 += float(-below.sum() * self.cell_area)
        flags.velocity_clipped_steps += clipped
        entrained = left_domain = left_sideways = 0.0
        if p.entrainment_coefficient > 0.0:
            entrained = float(window.taken.sum() * self.cell_area)
        if has_outflow:
            left_domain, left_sideways = self._let_out(window.leaving, side_outlet)
        return entrained, left_domain, left_sideways, any_wet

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
        # Checked here because the compiled step would not show a NaN the way NumPy does
        if not (np.isfinite(h_full).all() and (h_full >= 0.0).all()):
            raise ValueError("the initial depth must be finite and not negative")
        if not (np.isfinite(hu_full).all() and np.isfinite(hv_full).all()):
            raise ValueError("the initial momentum must be finite")
        erodible_full = self.erodible0.copy()
        flags = RunFlags()

        initial_volume = float(h_full.sum() * self.cell_area)
        entrained_total = 0.0
        outflow_total = 0.0
        lateral_total = 0.0

        max_depth = h_full.copy()
        max_speed = np.zeros_like(h_full)
        arrival = np.full(h_full.shape, np.nan)
        arrival[h_full > self.s.dry_depth_m] = 0.0
        history: list[dict[str, float]] = []
        next_output = 0.0

        refresh = self.s.window_refresh_steps
        margin = 2 * refresh + 4
        window: tuple[slice, slice] | None = None
        kernel: CompiledWindow | None = None
        if self.compiled:
            from serac.models.runout.solver_kernel import WORK_FIELDS

            # never filled: only the pages that water reaches are ever touched
            work = np.empty((*h_full.shape, WORK_FIELDS))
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
                ground = self._ground(window)
                if self.compiled:
                    kernel = self._compiled_window(
                        ground,
                        (h, hu, hv, erodible),
                        (max_depth[window], max_speed[window], arrival[window]),
                        work[window],
                    )
            steps_since_refresh += 1

            if kernel is not None:
                dt = self._cfl_limit(kernel.fastest(self.s.dry_depth_m))
            else:
                u, v = _velocity(h, hu, hv, self.s.dry_depth_m)
                wet = (h > self.s.dry_depth_m) & ground.mask
                celerity = self._celerity(h, ground.cos_theta)
                dt = self._cfl_step(np.hypot(u, v) + celerity, wet)
            if step == 0:
                # water at rest has no speed yet to limit the step, but gravity gives it one within
                # it. Without this, thin water on rough ground gained energy in the first step
                dt = min(dt, math.sqrt(self.s.cfl * self.dx / self.g))
            if dt < self.s.min_dt_s:
                dt = self.s.min_dt_s
                flags.dt_floor_steps += 1
            dt = min(dt, self.s.max_time_s - t)
            if dt <= 0.0:
                break

            if kernel is not None:
                entrained, left_domain, left_sideways, any_wet = self._compiled_stage(
                    kernel, ground.has_outflow, dt, t + dt, flags, ground.side_outlet
                )
                u, v, speed = kernel.u, kernel.v, kernel.speed
                kinetic = float(kernel.kinetic.sum())
            else:
                entrained, left_domain, left_sideways, u, v = self._stage(
                    ground, h, hu, hv, erodible, dt, flags
                )
                speed = np.hypot(u, v)
                wet_now = h > self.s.dry_depth_m
                any_wet = bool(wet_now.any())
                np.maximum(max_depth[window], h, out=max_depth[window])
                np.maximum(max_speed[window], speed, out=max_speed[window])
                arrival_view = arrival[window]
                arrival_view[wet_now & np.isnan(arrival_view)] = t + dt
                kinetic = float((0.5 * h * speed * speed).sum())
            entrained_total += entrained
            outflow_total += left_domain
            lateral_total += left_sideways
            t += dt
            step += 1

            # Measured against the PEAK kinetic energy, not the first non-zero value. The
            # release is emplaced at rest, so the first non-zero value is whatever the flow had
            # after one step -- essentially nothing -- and a threshold of 1e-3 of that never
            # triggers. Every member of the first ensemble ran to the simulated-time limit
            # because of it, which made runout distance a statement about the compute budget
            # rather than about the rheology.
            peak_kinetic = max(peak_kinetic, kinetic)
            if record_history and t >= next_output:
                history.append(
                    {
                        "t_s": t,
                        "volume_m3": float(h.sum() * self.cell_area),
                        "max_depth_m": float(h.max()),
                        "max_speed_m_s": float(speed.max()),
                        "wet_cells": float((h > self.s.dry_depth_m).sum()),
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
                shown = h_full.view()
                shown.flags.writeable = False  # the solver's own array: look, do not change
                for obs in observers:
                    obs(t, dt, shown, u_full, v_full)

            if self.s.stop_when_dry and not any_wet:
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
            lateral_outflow_volume_m3=None if self.side_outlet is None else lateral_total,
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
