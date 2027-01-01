"""Switches for experiments on `serac-swe-voellmy`, beside the solver and all of them off.

**This is not a solver version and nothing here is the default.**
`reports/runout/SOLVER_MEND_PLAN.md` asks whether four faults of v0.7.0 can be mended. To find
the cause of each, one rule of the step is taken away or replaced at a time. `switched` does that for as long as its block is open, for the
reference step only (`compiled=False`; there is no compiled form of any switch), and puts everything
back when the block closes. Outside such a block the solver is v0.7.0, value for value:
`solver.py`, `solver_kernel.py` and `params.py` are not edited, and
`tests/unit/models/test_runout_solver_mend.py` shows that a run before and a run after a block are
equal.

An AI agent wrote this. No person has reviewed it. It is **not r.avaflow**, and no line of it is
taken from r.avaflow or any other program.

Not safe with threads: the switches replace functions of the module `solver` while a block is open.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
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
}
"""Every switch and what it does. None is on unless `switched` names it."""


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


def _velocity_slopes(stack: ExitStack) -> None:
    """Face velocities carried on along a minmod slope, for the faces of the two axes only.

    `_stage` asks for the slope of the depth just before it asks for the flux of the same axis, so
    that call says which axis the next flux belongs to. Corner links keep cell velocities.
    """
    waiting: dict[str, Any] = {}
    slope_of, flux_of = solver._limited_slope, solver._hll_flux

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
                slope = slope_of(cells, wet, axis)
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


@contextmanager
def switched(*names: str) -> Iterator[None]:
    """While the block is open, every `VoellmySolver` takes the reference step with `names` on.

    `switched()` and `switched("plain")` are v0.7.0 by the reference step. A name not in
    `SWITCHES` raises `KeyError`. `"dry 0.001"` sets the dry depth to 1 mm.
    """
    dry_depth_m: float | None = None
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
        for name in names:
            if name == "plain":
                continue
            if name.startswith("dry "):
                dry_depth_m = float(name.split()[1])
            elif name in plain:
                stack.enter_context(_replaced(solver, *plain[name]))
            elif name == "no lift":
                stack.enter_context(_replaced(solver, "_reconstructed_depths", _without_lift()))
            elif name == "whole fall gain":
                stack.enter_context(_replaced(solver, "_fall_gain", _whole_fall_gain()))
            elif name == "velocity slopes":
                _velocity_slopes(stack)
            elif name == "gravity before":
                _gravity_before(stack)
            else:
                raise KeyError(name)
        stack.enter_context(_replaced(solver.VoellmySolver, "__init__", _plain_step(dry_depth_m)))
        yield
