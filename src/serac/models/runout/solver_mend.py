"""Switches for experiments on `serac-swe-voellmy`, beside the solver and all of them off.

**This is not a solver version and nothing here is the default.**
`reports/runout/SOLVER_MEND_PLAN.md` asks whether four faults of v0.7.0 can be mended. To find the
cause of each, one rule of the step is taken away or replaced at a time. `switched` does that for
as long as its block is open, for the reference step only (`compiled=False`; no switch has a
compiled form, and only `growth` and `early`, which set nothing but the length of a step, leave
the step compiled), and puts everything back when the block closes. Outside such a block the
solver is v0.7.0, value for value: `solver.py`, `solver_kernel.py` and `params.py` are not edited,
and `tests/unit/models/test_runout_solver_mend.py` shows that a run before and a run after a block
are equal.

An AI agent wrote this. No person has reviewed it. It is **not r.avaflow**, and no line of it is
taken from r.avaflow or any other program.

Not safe with threads: the switches replace functions of the module `solver` while a block is open.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout import solver

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

SWITCHES: dict[str, str] = {
    "plain": "the reference step and nothing else; equal to v0.7.0",
    "no cosine": "cos(theta) = 1: gravity and pressure as in the plain map-coordinate equations",
    "dry": "`dry <metres>`: the depth below which a film has no velocity, in place of the setting",
    "no lift": "no velocity head is added to the water level at a face",
    "no toll": "what climbs a step on its velocity head is not charged at the face",
    "toll always": "the face charges every flux that climbs a step, also one lower than the depth",
    "no slope part": "every rise of the bed between two cells is a step",
    "all slope": "between two wet cells the whole planar part of the rise is slope",
    "no pressure left out": "faces pass none of the pressure that the centred source leaves out",
    "first order": "the depth has no slope in a cell",
    "no fall gain": "water that falls over a bare face gains no speed from the fall",
    "whole fall gain": "water that falls over a bare face gains the speed of the whole fall",
    "no bare step": "no face counts as bare: the surface gradient pulls across every drop",
    "velocity slopes": "the velocity has a minmod slope in each cell along the faces' axis",
    "gravity before": "the surface gradient is read from the depth before the fluxes",
    "surface cosine": "cos(theta) of the ground only as far as the free surface slopes with it",
    "path cosine": "cos(theta) of the ground along the velocity; built to be refuted",
    "side friction": "with one of the two above: friction by the area of ground and what it bears",
    "exact friction": "friction exact for one column under the drive of the step",
    "centred drive": "half of drive and friction before the fluxes and half after them",
    "growth": "`growth <f>`: the largest wave speed grows by about `f` of itself a step",
    "early": "`early <seconds>`: a CFL number of 0.05 at most for so long, to find a cause",
    "viscosity": "`viscosity <f>`: the part of the flux that smears a difference, times `f`",
    "no hold": "cells at rest are not held: the flux between them is what the formula gives",
    "two stages": "two stages a step and their mean; NOT second order, see `_two_stages`",
    "wide slopes": "slopes by the monotonized central limiter in place of minmod",
    "slopes at rest": "the depth has its slope also in and beside a wet cell that is not moving",
    "carried momentum": "momentum along a face goes with the water that crosses, from its side",
    "steady slopes": "`velocity slopes`, but only where the velocity rises or falls over 5 cells",
    "slopes beside rest": "the depth has its slope in a moving cell also beside one that is not",
}
"""Every switch and what it does. None is on unless `switched` names it."""

COSINES = ("surface cosine", "path cosine")
"""Switches that take the factor on gravity from the flow and not from the ground alone
(`reports/runout/SIDE_SLOPE_PLAN.md`, section 6). They hold no number."""


_MINMOD = solver._limited_slope
"""The solver's own slope, kept for the velocity when a switch replaces the slope of the depth."""

DEPTH_SLOPES = ("wide slopes", "slopes at rest", "slopes beside rest")
"""Switches that together make one replacement of the slope of the depth."""
FIRST = (*DEPTH_SLOPES, "viscosity", "carried momentum")
"""Switches that replace a function which `velocity slopes` wraps, so they are set before it."""

ONLY_THE_STEP = ("growth", "early")
"""Switches that set the length of a step and nothing in it, so that it may stay compiled."""
SHORT_CFL = 0.05


@contextmanager
def _replaced(owner: Any, name: str, value: Any) -> Iterator[None]:
    kept = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, kept)


def _plain_step(dry_depth_m: float | None) -> Callable[..., None]:
    real = solver.VoellmySolver.__init__

    def init(self: solver.VoellmySolver, *args: Any, **options: Any) -> None:
        options["compiled"] = False
        if dry_depth_m is not None:
            options["settings"] = options["settings"].model_copy(
                update={"dry_depth_m": dry_depth_m}
            )
        real(self, *args, **options)

    return init


def _no_cosine(bed: F64, mask: BOOL, dx: float) -> F64:
    return np.ones_like(bed)


def _without_lift() -> Callable[..., tuple[F64, F64]]:
    real = solver._reconstructed_depths

    def depths(
        h: F64,
        bed: F64,
        open_face: BOOL,
        axis: int,
        slope: F64 | float = 0.0,
        lift: tuple[F64 | float, F64 | float] = (0.0, 0.0),
    ) -> tuple[F64, F64]:
        return real(h, bed, open_face, axis, slope)

    return depths


def _no_toll(
    un: F64, depth: F64, beyond: F64, step: F64, given: F64, weight: F64, dry: float
) -> F64:
    return np.zeros_like(un)


def _toll_always(
    un: F64, depth: F64, beyond: F64, step: F64, given: F64, weight: F64, dry: float
) -> F64:
    """`solver._climb_toll` without its condition that the step stands above the water below."""
    share = np.where(beyond > dry, np.minimum(beyond, depth) / np.maximum(depth, 1e-12), 0.0)
    left = np.sqrt(np.maximum(un * un - 2.0 * weight * step * (1.0 - share), 0.0))
    toll: F64 = np.where((step > 0.0) & (un > 0.0) & (given > 0.0), given * (un - left), 0.0)
    return toll


def _no_slope_part(
    planar: F64, w: F64, wet: BOOL, at_rest: BOOL, held_fall: float, axis: int
) -> F64:
    return np.zeros_like(planar)


def _all_slope(planar: F64, w: F64, wet: BOOL, at_rest: BOOL, held_fall: float, axis: int) -> F64:
    left, right = solver._sides(w.ndim, axis)
    part: F64 = planar * (wet[left] & wet[right])
    return part


def _nothing_left_out(hl: F64, gl: F64, hr: F64, gr: F64, lean: F64) -> F64:
    return np.zeros_like(hl)


def _no_slope_of_depth(a: F64, wet: BOOL, axis: int) -> F64:
    return np.zeros_like(a)


def _no_fall_gain(un: F64, bare: F64, given: F64, weight: F64) -> F64:
    return np.zeros_like(un)


def _whole_fall_gain() -> Callable[[F64, F64, F64, F64], F64]:
    real = solver._fall_gain

    def gain(un: F64, bare: F64, given: F64, weight: F64) -> F64:
        return real(un, bare, given, 2.0 * weight)

    return gain


def _no_bare_step(bed: F64, w: F64, slope: F64, me: Any, nb: Any) -> F64:
    return np.zeros_like(slope)


def _steady(a: F64, wet: BOOL, axis: int) -> F64:
    """The minmod slope, but only where `a` rises or falls over five cells in a row.

    A value that goes up and down from cell to cell carries nothing that a slope could keep, and
    without a slope the flux smears it as the plain step does. A front or a surge rises or falls
    over many cells and keeps its slope. Within two cells of a cell that is not `wet`, and of the
    edge of the field, there is none. It holds no number.
    """
    left, right = solver._sides(a.ndim, axis)
    difference = np.where(wet[left] & wet[right], a[right] - a[left], 0.0)
    behind, ahead = np.zeros_like(a), np.zeros_like(a)
    behind[right], ahead[left] = difference, difference
    before, after = np.zeros_like(a), np.zeros_like(a)
    before[right], after[left] = behind[left], ahead[right]
    size = np.minimum(np.abs(behind), np.abs(ahead))
    one_way = (behind * ahead > 0.0) & (before * behind > 0.0) & (ahead * after > 0.0)
    found: F64 = np.where(one_way, np.copysign(size, ahead), 0.0)
    return found


def _carried_momentum() -> Callable[..., tuple[F64, F64, F64, F64]]:
    """`solver._hll_flux`, with the momentum along the face taken from the side the water leaves.

    HLL gives the momentum along a face as the mean of what the two sides would carry, weighed by
    the wave speeds. Where the velocity along the face differs between the two cells, as it does
    across a valley, that mean trades momentum between them even when little water crosses
    (`reports/runout/VALLEY_REFERENCE.md`, section 6). Here it goes with the mass: `f_h` times the
    velocity along the face on the side `f_h` comes from. Mass and the momentum across the face
    are as they were.
    """
    real = solver._hll_flux

    def flux(
        hl: F64, unl: F64, utl: F64, cl: F64, hr: F64, unr: F64, utr: F64, cr: F64
    ) -> tuple[F64, F64, F64, F64]:
        f_h, f_n, _, lean = real(hl, unl, utl, cl, hr, unr, utr, cr)
        return f_h, f_n, f_h * np.where(f_h >= 0.0, utl, utr), lean

    return flux


def _velocity_slopes(stack: ExitStack, steady: bool = False) -> None:
    """Face velocities carried on along a minmod slope, for the faces of the two axes only.

    With `steady` the slope is `_steady`'s.

    `_stage` asks for the slope of the depth just before it asks for the flux of the same axis, so
    that call says which axis the next flux belongs to. Corner links keep cell velocities.
    """
    waiting: dict[str, Any] = {}
    slope_of, flux_of = solver._limited_slope, solver._hll_flux
    own_slope = _steady if steady else _MINMOD

    def limited(a: F64, wet: BOOL, axis: int) -> F64:
        waiting["axis"], waiting["wet"] = axis, wet
        return slope_of(a, wet, axis)

    def flux(
        hl: F64, unl: F64, utl: F64, cl: F64, hr: F64, unr: F64, utr: F64, cr: F64
    ) -> tuple[F64, F64, F64, F64]:
        axis = waiting.pop("axis", None)
        if axis is not None:
            wet = waiting.pop("wet")
            low, high = solver._sides(wet.ndim, axis)

            def at_faces(first: F64, second: F64) -> tuple[F64, F64]:
                cells = np.concatenate([first, np.take(second, [-1], axis=axis)], axis=axis)
                slope = own_slope(cells, wet, axis)
                return (cells + 0.5 * slope)[low], (cells - 0.5 * slope)[high]

            unl, unr = at_faces(unl, unr)
            utl, utr = at_faces(utl, utr)
        return flux_of(hl, unl, utl, cl, hr, unr, utr, cr)

    stack.enter_context(_replaced(solver, "_limited_slope", limited))
    stack.enter_context(_replaced(solver, "_hll_flux", flux))


def _gravity_before(stack: ExitStack) -> None:
    """The surface gradient from the surface the step started with. It still acts on the depth
    the fluxes left, so this changes where the slope is read and not what it pushes."""
    seen: dict[str, F64] = {}
    part_of, gradient_of = solver._slope_part, solver.VoellmySolver._surface_gradient

    def slope_part(
        planar: F64, w: F64, wet: BOOL, at_rest: BOOL, held_fall: float, axis: int
    ) -> F64:
        if axis == 0:
            seen["surface"] = w.copy()
        return part_of(planar, w, wet, at_rest, held_fall, axis)

    def gradient(
        self: solver.VoellmySolver,
        h: F64,
        u: F64,
        v: F64,
        w: F64,
        bed: F64,
        usable: BOOL,
        *rest: Any,
    ) -> tuple[F64, F64]:
        before = seen["surface"]
        depth = np.maximum(before - bed, 0.0) * (bed < 1.0e5)
        wet = (depth > self.s.dry_depth_m) & (bed < 1.0e5)
        return gradient_of(self, depth, u, v, depth + bed, bed, wet, *rest)

    stack.enter_context(_replaced(solver, "_slope_part", slope_part))
    stack.enter_context(_replaced(solver.VoellmySolver, "_surface_gradient", gradient))


def bed_slopes(bed: F64, mask: BOOL, dx: float) -> tuple[F64, F64]:
    """The slopes that `solver._bed_cos_theta` squares, with their signs: along rows, along columns.

    Along each axis the gentler of the two one-sided slopes, zero where they differ in sign or one
    side is outside the mask. `1 / sqrt(1 + rows^2 + columns^2)` is the solver's `cos(theta)`.
    """
    slopes: list[F64] = []
    for axis in (0, 1):
        left, right = solver._sides(bed.ndim, axis)
        rise = np.where(mask[left] & mask[right], (bed[right] - bed[left]) / dx, 0.0)
        ahead, behind = np.zeros_like(bed), np.zeros_like(bed)
        ahead[left] = rise
        behind[right] = rise
        gentler = np.minimum(np.abs(ahead), np.abs(behind))
        slopes.append(np.where(ahead * behind > 0.0, np.sign(ahead) * gentler, 0.0))
    return slopes[0], slopes[1]


def surface_slopes(surface: F64, wet: BOOL, dx: float) -> tuple[F64, F64]:
    """The slope of the free surface along rows and along columns: the mean of the differences to
    the wet neighbours of a wet cell, so one-sided beside a dry cell, and zero with none."""
    slopes: list[F64] = []
    for axis in (0, 1):
        left, right = solver._sides(surface.ndim, axis)
        both = wet[left] & wet[right]
        rise = np.where(both, (surface[right] - surface[left]) / dx, 0.0)
        total, count = np.zeros_like(surface), np.zeros_like(surface)
        total[left] += rise
        total[right] += rise
        count[left] += both
        count[right] += both
        slopes.append(total / np.maximum(count, 1.0))
    return slopes[0], slopes[1]


def flow_cosine(
    which: str, h: F64, u: F64, v: F64, bed: F64, wet: BOOL, along: tuple[F64, F64], dx: float
) -> F64:
    """The factor `k` that stands in place of `cos(theta)`, between the ground's own and 1.

    `along` is `bed_slopes` of the ground. `surface cosine`: `1 / sqrt(1 + q)` with
    `q = grad s . grad b`, held between 0 and `|grad b|^2`; a level surface gives 1 and a surface
    parallel to the ground gives the ground's `cos(theta)`. `path cosine`: the slope of the ground
    along the velocity, and the ground's `cos(theta)` where nothing moves.
    """
    rows, columns = along
    steepest = rows * rows + columns * columns
    if which == "surface cosine":
        s_rows, s_columns = surface_slopes(h + bed, wet, dx)
        q = np.clip(s_rows * rows + s_columns * columns, 0.0, steepest)
    else:
        speed = np.hypot(u, v)
        moving = wet & (speed > 1.0e-9)
        climb = (v * rows + u * columns) / np.maximum(speed, 1.0e-9)
        q = np.where(moving, climb * climb, steepest)
    k: F64 = 1.0 / np.sqrt(1.0 + np.where(wet, q, steepest))
    return k


def _flow_cosine(stack: ExitStack, which: str, side_friction: bool) -> None:
    """`which` of `COSINES` in the step, and friction by the area of ground if asked for.

    The step reads `cos(theta)` and `g cos(theta)` from what `_ground` hands it, once per window.
    Here `_ground` notes the window, and `_stage` is handed the factor of the state it starts from.
    Friction and entrainment get the ground's own `cos(theta)` back, unless `side_friction`.
    """
    ground_of, stage_of = solver.VoellmySolver._ground, solver.VoellmySolver._stage
    friction_of = solver.VoellmySolver._friction
    entrainment_of = solver.VoellmySolver.entrainment_depth

    def ground(self: Any, window: tuple[slice, slice]) -> Any:
        made = ground_of(self, window)
        if not hasattr(self, "_mend_slopes"):
            # where the solver's own cos(theta) is 1 the ground has no slope: so it is on level
            # ground, and so a test that sets cos(theta) to 1 everywhere still gets what it asks
            sloping = self.cos_theta < 1.0
            self._mend_slopes = tuple(
                each * sloping for each in bed_slopes(self.bed, self.mask, self.dx)
            )
        rows, columns = self._mend_slopes
        self._mend_here = (self.bed[window], rows[window], columns[window], made.cos_theta)
        return made

    def stage(self: Any, made: Any, h: F64, hu: F64, hv: F64, *rest: Any) -> Any:
        bed, rows, columns, _ = self._mend_here
        u, v = solver._velocity(h, hu, hv, self.s.dry_depth_m)
        wet = (h > self.s.dry_depth_m) & made.mask
        k = flow_cosine(which, h, u, v, bed, wet, (rows, columns), self.dx)
        return stage_of(self, replace(made, cos_theta=k, weight=self.g * k), h, hu, hv, *rest)

    def friction(
        self: Any, h: F64, u: F64, v: F64, dt: float, cos_theta: F64 | None = None
    ) -> tuple[F64, F64]:
        if cos_theta is None or not side_friction:
            own = None if cos_theta is None else self._mend_here[3]
            return friction_of(self, h, u, v, dt, own)
        own = self._mend_here[3]
        speed = np.hypot(u, v)
        wet = h > self.s.dry_depth_m
        left = np.maximum(0.0, speed - dt * self.p.mu * self.g * cos_theta * cos_theta / own)
        drag = (
            dt * self.g * (cos_theta / own) / (self.p.xi_m_s2 * np.maximum(h, self.s.dry_depth_m))
        )
        slowed = 2.0 * left / (1.0 + np.sqrt(1.0 + 4.0 * drag * left))
        factor = np.where(wet & (speed > 1e-12), slowed / np.maximum(speed, 1e-12), 0.0)
        return u * factor, v * factor

    def entrainment(
        self: Any, h: F64, u: F64, v: F64, erodible: F64, dt: float, cos_theta: F64 | None = None
    ) -> Any:
        own = None if cos_theta is None else self._mend_here[3]
        return entrainment_of(self, h, u, v, erodible, dt, own)

    def celerity(self: Any, h: F64, cos_theta: F64) -> F64:
        """With `k = 1`, the most it can be: the time step is then on the safe side."""
        fastest: F64 = np.sqrt(self.g * np.maximum(h, 0.0))
        return fastest

    for name, function in (
        ("_ground", ground),
        ("_stage", stage),
        ("_friction", friction),
        ("entrainment_depth", entrainment),
        ("_celerity", celerity),
    ):
        stack.enter_context(_replaced(solver.VoellmySolver, name, function))


# -- a rise in the floor: reports/runout/SILL_MEND_PLAN.md, section 3 ------------------------------


def _viscosity(factor: float) -> Callable[..., tuple[F64, F64, F64, F64]]:
    """`solver._hll_flux` with its smearing part, `slow fast (q_R - q_L) / (fast - slow)`, scaled.

    That part is zero where nothing travels upstream, so this changes nothing in supercritical
    flow. With 0 the flux is the weighted mean of the two sides' own fluxes and nothing else.
    """
    real = solver._hll_flux

    def flux(
        hl: F64, unl: F64, utl: F64, cl: F64, hr: F64, unr: F64, utr: F64, cr: F64
    ) -> tuple[F64, F64, F64, F64]:
        f_h, f_n, f_t, lean = real(hl, unl, utl, cl, hr, unr, utr, cr)
        slow = np.minimum(np.minimum(unl - cl, unr - cr), 0.0)
        fast = np.maximum(np.maximum(unl + cl, unr + cr), 0.0)
        less = (1.0 - factor) * slow * fast / np.maximum(fast - slow, 1e-12)
        return (
            f_h - less * (hr - hl),
            f_n - less * (hr * unr - hl * unl),
            f_t - less * (hr * utr - hl * utl),
            lean,
        )

    return flux


def _slopes(wide: bool, at_rest: bool, beside: bool = False) -> Callable[[F64, BOOL, int], F64]:
    """`solver._limited_slope` with another limiter, or with another rule for where it is zero.

    `wide`: the monotonized central limiter, the least of twice each one-sided difference and
    their mean (van Leer 1977), which cuts less beside a crest or a hollow than minmod does.
    `at_rest`: the slope is zero only in or beside a cell without water, where the solver has it
    zero in or beside any cell that does not move. `beside`: as `at_rest`, but a cell that does not
    move itself has no slope, so that what friction holds keeps the faces the solver gives it.
    """

    def slope(a: F64, wet: BOOL, axis: int) -> F64:
        moving = wet
        if at_rest or beside:
            wet = a > 0.0
        left, right = solver._sides(a.ndim, axis)
        difference = np.where(wet[left] & wet[right], a[right] - a[left], 0.0)
        behind, ahead = np.zeros_like(a), np.zeros_like(a)
        behind[right], ahead[left] = difference, difference
        size = np.minimum(np.abs(behind), np.abs(ahead))
        if wide:
            size = np.minimum(2.0 * size, 0.5 * np.abs(behind + ahead))
        found: F64 = np.where(behind * ahead > 0.0, np.copysign(size, ahead), 0.0)
        if beside and not at_rest:
            found = found * moving
        return found

    return slope


def _no_hold(stack: ExitStack) -> None:
    """No cell counts as at rest where the step decides what friction holds.

    `_stage` hands the array that marks cells at rest to `_slope_part`, once for each axis, before
    it uses it for the rule "what friction holds does not flow". Here that array is emptied after
    the second call. The slope part itself is still taken with the cells at rest as they were.
    """
    part_of = solver._slope_part
    kept: dict[str, BOOL] = {}

    def slope_part(
        planar: F64, w: F64, wet: BOOL, at_rest: BOOL, held_fall: float, axis: int
    ) -> F64:
        if axis == 0:
            kept["at rest"] = at_rest.copy()
        found = part_of(planar, w, wet, kept.get("at rest", at_rest), held_fall, axis)
        if axis == 1:
            at_rest[...] = False
        return found

    stack.enter_context(_replaced(solver, "_slope_part", slope_part))


def _two_stages(stack: ExitStack) -> None:
    """Two steps of `_stage` from the same start, and the mean of start and end: Heun's form.

    It is NOT a second-order step, and results with it say nothing about one. `_stage` takes
    gravity from the depth after its fluxes, so the mean of two stages keeps an error of first
    order; a reviewer measured that it is a worse step than the plain one, and that it is sound
    only together with `gravity before` (`reports/runout/SILL_MEND.md`, section 10).

    `solver.py` says why it was not taken: the mean leaves speed where friction or a wall had
    stopped the flow. So a cell that the second stage left without speed is left without speed
    here. What the two stages let out or entrained is halved with the rest. It costs two steps.
    """
    stage_of = solver.VoellmySolver._stage

    def stage(
        self: Any, made: Any, h: F64, hu: F64, hv: F64, erodible: F64, dt: float, flags: Any
    ) -> Any:
        start = h.copy(), hu.copy(), hv.copy(), erodible.copy()
        first = stage_of(self, made, h, hu, hv, erodible, dt, flags)
        second = stage_of(self, made, h, hu, hv, erodible, dt, flags)
        stopped = (hu == 0.0) & (hv == 0.0)
        for now, before in zip((h, hu, hv, erodible), start, strict=True):
            now += before
            now *= 0.5
        hu[stopped] = 0.0
        hv[stopped] = 0.0
        u, v = solver._velocity(h, hu, hv, self.s.dry_depth_m)
        return (*(0.5 * (a + b) for a, b in zip(first[:3], second[:3], strict=True)), u, v)

    stack.enter_context(_replaced(solver.VoellmySolver, "_stage", stage))


# -- the slow start: reports/runout/FIRST_STEPS_PLAN.md, section 4 ---------------------------------


def exact_speed(start: F64, push: F64, drag: F64, dt: float) -> F64:
    """The speed after `dt` of `u' = push - drag u^2` from `start >= 0`, zero once it has stopped.

    `u1 = (u0 + push dt r) / (1 + drag u0 dt r)` with `z = dt sqrt(|push| drag)` and `r` the ratio
    `tanh(z) / z`, 1 or `tan(z) / z` as `push` is above, at or below zero.
    """
    z = dt * np.sqrt(np.abs(push) * drag)
    safe = np.maximum(z, 1e-12)
    within = np.minimum(safe, 1.5707)  # the tangent is asked for only where motion may go on
    ratio = np.where(push > 0.0, np.tanh(safe) / safe, np.tan(within) / within)
    ratio = np.where(z < 1e-9, 1.0, ratio)
    top = start + push * dt * ratio
    ends = (top <= 0.0) | ((push < 0.0) & (z >= 1.5707))
    speed: F64 = np.where(ends, 0.0, top / (1.0 + drag * start * dt * ratio))
    return speed


def _drive_and_friction(stack: ExitStack, *, exact: bool, centred: bool) -> None:
    """`exact friction` and `centred drive`, which share the surface gradient of the step.

    The gradient is kept as the step finds it. Friction is told from it how much of the speed it is
    handed is the drive of this step. That is not so for the share of a cell's water that has just
    fallen in over a bare step, which the solver does not drive: there the speed after the drive is
    right and the speed before it is taken too low. Entrained bed is left out in the same way.
    """
    of = solver.VoellmySolver
    ground_of, stage_of, run_of = of._ground, of._stage, of.run
    gradient_of, friction_of = of._surface_gradient, of._friction
    part = 0.5 if centred else 1.0

    def run(self: Any, *args: Any, **options: Any) -> Any:
        self._mend_gradient = None
        return run_of(self, *args, **options)

    def ground(self: Any, window: tuple[slice, slice]) -> Any:
        self._mend_window = window
        return ground_of(self, window)

    def gradient(self: Any, *args: Any) -> tuple[F64, F64]:
        found = gradient_of(self, *args)
        self._mend_here = found
        return part * found[0], part * found[1]

    def slowed(
        self: Any, h: F64, u: F64, v: F64, dt: float, cos_theta: F64 | None = None
    ) -> tuple[F64, F64]:
        """Friction over `part` of the step, after the drive over the same part."""
        over = part * dt
        if not exact or over <= 0.0:
            return friction_of(self, h, u, v, over, cos_theta)
        weight = self.g * (self.cos_theta if cos_theta is None else cos_theta)
        along_x, along_y = (-over * weight * each for each in self._mend_here)
        speed = np.hypot(u, v)
        per = 1.0 / np.maximum(speed, 1e-12)
        start = np.maximum(((u - along_x) * u + (v - along_y) * v) * per, 0.0)
        push = (speed - start) / over - self.p.mu * weight
        drag = self.g / (self.p.xi_m_s2 * np.maximum(h, self.s.dry_depth_m))
        left = exact_speed(start, push, drag, over)
        factor = np.where((h > self.s.dry_depth_m) & (speed > 1e-12), left * per, 0.0)
        return u * factor, v * factor

    def stage(
        self: Any, made: Any, h: F64, hu: F64, hv: F64, erodible: F64, dt: float, flags: Any
    ) -> Any:
        window = self._mend_window
        if getattr(self, "_mend_gradient", None) is None:  # also where a step is taken by hand
            # a step of no length finds the gradient of the water as it lies at the start
            self._mend_gradient = np.zeros((2, *self.bed.shape))
            still = h.copy(), hu.copy(), hv.copy(), erodible.copy()
            stage_of(self, made, still[0], still[1], still[2], still[3], 0.0, solver.RunFlags())
        else:
            self._mend_here = tuple(each[window] for each in self._mend_gradient)
        u, v = solver._velocity(h, hu, hv, self.s.dry_depth_m)
        wet = (h > self.s.dry_depth_m) & made.mask
        push = -part * dt * made.weight * wet
        u, v = slowed(
            self, h, u + push * self._mend_here[0], v + push * self._mend_here[1], dt,
            made.cos_theta,
        )  # fmt: skip
        np.multiply(h, u, out=hu, where=wet)
        np.multiply(h, v, out=hv, where=wet)
        done = stage_of(self, made, h, hu, hv, erodible, dt, flags)
        for kept, found in zip(self._mend_gradient, self._mend_here, strict=True):
            kept[...] = 0.0
            kept[window] = found
        return done

    replaced: list[tuple[str, Any]] = [("_surface_gradient", gradient), ("_friction", slowed)]
    if centred:
        replaced += [("run", run), ("_ground", ground), ("_stage", stage)]
    for name, function in replaced:
        stack.enter_context(_replaced(of, name, function))


def _step_limits(stack: ExitStack, growth: float | None, early_s: float) -> None:
    """`growth <f>`: `dt <= f S / (dS/dt)`, `S` the largest `|U| + c` and `dS/dt` its growth over
    the step before; in the first step `g` stands for it. `early <seconds>`: short steps first."""
    of = solver.VoellmySolver
    limit_of, run_of = of._cfl_limit, of.run

    def run(self: Any, *args: Any, **options: Any) -> Any:
        self._mend_last = None
        self._mend_clock = 0.0
        return run_of(self, *args, **options)

    def limit(self: Any, fastest: float) -> float:
        dt = float(limit_of(self, fastest))
        if fastest <= 1e-12:
            return dt
        last = getattr(self, "_mend_last", None)
        clock = getattr(self, "_mend_clock", 0.0)
        if last is None:
            dt = min(dt, math.sqrt(self.s.cfl * self.dx / self.g))  # as `run` does
        if growth is not None:
            rate = self.g if last is None else (fastest - last[0]) / last[1]
            if rate > 0.0:
                dt = min(dt, growth * fastest / rate)
        if clock < early_s:
            dt = min(dt, SHORT_CFL * self.dx / fastest)
        dt = max(dt, float(self.s.min_dt_s))
        self._mend_last, self._mend_clock = (fastest, dt), clock + dt
        return dt

    stack.enter_context(_replaced(of, "run", run))
    stack.enter_context(_replaced(of, "_cfl_limit", limit))


@contextmanager
def switched(*names: str) -> Iterator[None]:
    """While the block is open, every `VoellmySolver` takes the reference step with `names` on.

    `switched()` and `switched("plain")` are v0.7.0 by the reference step. A name not in
    `SWITCHES` raises `KeyError`. `"dry 0.001"` sets the dry depth to 1 mm. With `ONLY_THE_STEP`
    and nothing else the step stays as the solver was asked to take it.
    """
    dry_depth_m: float | None = None
    growth: float | None = None
    early_s = 0.0
    if "two stages" in names and {"exact friction", "centred drive"} & set(names):
        raise ValueError("two stages cannot be switched together with drive or friction")
    own_source = {"exact friction", "centred drive"} & set(names)
    if own_source and any(name in COSINES for name in names):
        raise ValueError("no cosine can be switched together with drive or friction")
    plain: dict[str, tuple[str, Any]] = {
        "no cosine": ("_bed_cos_theta", _no_cosine),
        "no toll": ("_climb_toll", _no_toll),
        "toll always": ("_climb_toll", _toll_always),
        "no slope part": ("_slope_part", _no_slope_part),
        "all slope": ("_slope_part", _all_slope),
        "no pressure left out": ("_pressure_left_out", _nothing_left_out),
        "first order": ("_limited_slope", _no_slope_of_depth),
        "no fall gain": ("_fall_gain", _no_fall_gain),
        "no bare step": ("_bare_step", _no_bare_step),
    }
    with ExitStack() as stack:
        for name in sorted(names, key=lambda name: not name.startswith(FIRST)):
            if name == "plain":
                continue
            if name.startswith("dry "):
                dry_depth_m = float(name.split()[1])
            elif name.startswith("growth "):
                growth = float(name.split()[1])
            elif name.startswith("early "):
                early_s = float(name.split()[1])
            elif name in own_source:
                continue
            elif name.startswith("viscosity "):
                factor = float(name.split()[1])
                stack.enter_context(_replaced(solver, "_hll_flux", _viscosity(factor)))
            elif name == "no hold":
                _no_hold(stack)
            elif name in DEPTH_SLOPES:
                if name == next(other for other in names if other in DEPTH_SLOPES):
                    made = _slopes(*(other in names for other in DEPTH_SLOPES))
                    stack.enter_context(_replaced(solver, "_limited_slope", made))
            elif name == "carried momentum":
                stack.enter_context(_replaced(solver, "_hll_flux", _carried_momentum()))
            elif name == "steady slopes":
                if "velocity slopes" not in names:  # it is `velocity slopes` with another slope
                    _velocity_slopes(stack, True)
            elif name == "two stages":
                continue
            elif name in plain:
                stack.enter_context(_replaced(solver, *plain[name]))
            elif name == "no lift":
                stack.enter_context(_replaced(solver, "_reconstructed_depths", _without_lift()))
            elif name == "whole fall gain":
                stack.enter_context(_replaced(solver, "_fall_gain", _whole_fall_gain()))
            elif name == "velocity slopes":
                _velocity_slopes(stack, "steady slopes" in names)
            elif name == "gravity before":
                _gravity_before(stack)
            elif name in COSINES:
                if sum(other in COSINES for other in names) > 1:
                    raise ValueError("one of the cosines at a time")
                _flow_cosine(stack, name, "side friction" in names)
            elif name == "side friction":
                if not any(other in COSINES for other in names):
                    raise ValueError("side friction needs 'surface cosine' or 'path cosine'")
            else:
                raise KeyError(name)
        if own_source:
            _drive_and_friction(
                stack, exact="exact friction" in names, centred="centred drive" in names
            )
        if growth is not None or early_s > 0.0:
            _step_limits(stack, growth, early_s)
        if "two stages" in names:  # last, so that it is outermost and holds every other switch
            _two_stages(stack)
        if not names or any(name.split()[0] not in ONLY_THE_STEP for name in names):
            stack.enter_context(
                _replaced(solver.VoellmySolver, "__init__", _plain_step(dry_depth_m))
            )
        yield
