"""Water that enters a run of `serac-swe-voellmy` over time: beside the solver, never the default.

`VoellmySolver` starts from what lies on the ground and lets nothing in. A dam that empties over
hours needs a hydrograph. `InflowSolver` is the same solver, v0.7.0 value for value, and adds to
chosen cells after each finished step the volume that the hydrograph gives for that step.
`solver.py`, `solver_kernel.py` and `params.py` are not edited, and nothing in serac uses this
class: only a program that names it gets it (`scripts/long_flood_run.py`).

What the added water does, and what it does not:

* It raises the depth of its cells evenly and brings **no momentum**. It has the speed of nothing
  and is set going by the surface slope that it makes, so flow in those cells slows by mixing.
* The volume of a step is the exact integral of the hydrograph over the step, so the total does
  not depend on the steps taken.
* It is added at the end of a step. The length of that step was chosen without it.

The cells of a source have to be wet while it runs, because the solver looks only at a window about
the wet cells. `run` therefore starts them with a film, which is counted in the initial volume.

**It is NOT r.avaflow**, and no line is taken from another program. An AI agent wrote this; no
person has reviewed it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.solver import (
    MassBalance,
    RunFlags,
    RunResult,
    VoellmySolver,
    checked_cells,
)

if TYPE_CHECKING:
    from serac.models.runout.solver_kernel import CompiledWindow

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
Window = tuple[slice, slice]
Watch = Callable[[float, Window, F64, F64, F64], None]
"""Called after every step with the time, the window, and `h`, `hu` and `hv` inside it."""


@dataclass(frozen=True)
class Hydrograph:
    """A discharge that is a straight line between its points and zero before and after them."""

    times_s: tuple[float, ...]
    discharge_m3_s: tuple[float, ...]

    def __post_init__(self) -> None:
        t, q = np.asarray(self.times_s), np.asarray(self.discharge_m3_s)
        if t.size < 2 or t.size != q.size:
            raise ValueError("a hydrograph needs at least two times and a discharge for each")
        if not (np.isfinite(t).all() and np.isfinite(q).all()):
            raise ValueError("times and discharges must be finite")
        if (np.diff(t) <= 0.0).any():
            raise ValueError("the times must increase")
        if (q < 0.0).any():
            raise ValueError("a discharge below zero would take water out; that is not offered")
        if t[0] < 0.0:
            raise ValueError("the hydrograph starts before the run does")

    def volume_until(self, t: float) -> float:
        """Cubic metres from the first time to `t`: the exact integral of the straight lines."""
        times, q = np.asarray(self.times_s), np.asarray(self.discharge_m3_s)
        if t <= times[0]:
            return 0.0
        end = min(t, float(times[-1]))
        before = times < end
        x = np.append(times[before], end)
        y = np.append(q[before], np.interp(end, times, q))
        return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))

    @property
    def volume_m3(self) -> float:
        return self.volume_until(self.times_s[-1])


@dataclass(frozen=True)
class Source:
    """A hydrograph and the cells that share it evenly."""

    cells: BOOL
    hydrograph: Hydrograph


@dataclass
class InflowResult(RunResult):
    """`RunResult` with the water that was let in as an item of its own."""

    inflow_volume_m3: float = 0.0

    @property
    def mass_balance(self) -> MassBalance:
        balance = super().mass_balance
        supplied = (
            self.initial_volume_m3
            + self.entrained_volume_m3
            + self.flags.repaired_volume_m3
            + self.inflow_volume_m3
        )
        residual = balance["residual_m3"] - self.inflow_volume_m3
        balance["residual_m3"] = residual
        balance["relative_error"] = residual / max(supplied, 1e-9)
        return balance


class InflowSolver(VoellmySolver):
    """`VoellmySolver` with sources. Without any it gives the same values."""

    def __init__(
        self, *, sources: Sequence[Source], watch: Watch | None = None, **options: Any
    ) -> None:
        super().__init__(**options)
        if self.s.stop_when_dry or self.s.stop_kinetic_fraction > 0.0:
            raise ValueError("a run that may stop by itself could cut the hydrograph short")
        self.watch = watch
        self.sources: list[tuple[Source, NDArray[np.intp], NDArray[np.intp]]] = []
        for source in sources:
            cells = checked_cells("the cells of a source", source.cells, self.mask)
            if cells is None:
                raise ValueError("a source needs at least one cell")
            if (cells & self.outlets).any():
                raise ValueError("a source lies in an outlet, which would let its water out")
            rows, cols = np.nonzero(cells)
            self.sources.append((source, rows, cols))
        self._window: Window = (slice(0, 0), slice(0, 0))
        self._clock = 0.0
        self._let_in: list[float] = []

    def _ground(self, window: Window) -> Any:
        self._window = window
        return super()._ground(window)

    def _pour(self, h: F64, dt: float) -> list[tuple[NDArray[np.intp], NDArray[np.intp]]]:
        """Add what the sources give in the step that has just ended; return the cells."""
        start, self._clock = self._clock, self._clock + dt
        poured = []
        for source, rows, cols in self.sources:
            volume = source.hydrograph.volume_until(self._clock) - source.hydrograph.volume_until(
                start
            )
            if volume <= 0.0:
                continue
            r, c = rows - self._window[0].start, cols - self._window[1].start
            if r.min() < 0 or c.min() < 0 or r.max() >= h.shape[0] or c.max() >= h.shape[1]:
                raise RuntimeError(
                    f"at {start:.0f} s a source has cells outside the window of wet cells: they "
                    "ran dry before its hydrograph was over"
                )
            h[r, c] += volume / (rows.size * self.cell_area)
            self._let_in.append(volume)
            poured.append((r, c))
        return poured

    def _compiled_stage(
        self,
        window: CompiledWindow,
        has_outflow: bool,
        dt: float,
        ends_at: float,
        flags: RunFlags,
        side_outlet: BOOL | None = None,
    ) -> tuple[float, float, float, bool]:
        entrained, left, sideways, any_wet = super()._compiled_stage(
            window, has_outflow, dt, ends_at, flags, side_outlet
        )
        h, hu, hv, _ = window.state
        max_depth, _, arrival = window.records
        for r, c in self._pour(h, dt):
            # the compiled step reads no cell outside these columns
            np.minimum.at(window.spans[:, 0], r, c)
            np.maximum.at(window.spans[:, 1], r, c)
            max_depth[r, c] = np.maximum(max_depth[r, c], h[r, c])
            new = (h[r, c] > self.s.dry_depth_m) & np.isnan(arrival[r, c])
            arrival[r[new], c[new]] = ends_at
        if self.watch is not None:
            self.watch(ends_at, self._window, h, hu, hv)
        return entrained, left, sideways, any_wet

    def _stage(
        self, ground: Any, h: F64, hu: F64, hv: F64, erodible: F64, dt: float, flags: RunFlags
    ) -> tuple[float, float, float, F64, F64]:
        out = super()._stage(ground, h, hu, hv, erodible, dt, flags)
        self._pour(h, dt)
        if self.watch is not None:
            self.watch(self._clock, self._window, h, hu, hv)
        return out

    def run(self, initial_depth: F64, **options: Any) -> InflowResult:
        """`VoellmySolver.run`, with a film of twice the dry depth where a source needs it."""
        self._clock = 0.0
        self._let_in = []
        depth = np.array(initial_depth, dtype=np.float64)
        for _, rows, cols in self.sources:
            depth[rows, cols] = np.maximum(depth[rows, cols], 2.0 * self.s.dry_depth_m)
        plain = super().run(depth, **options)
        given = float(np.sum(self._let_in))
        asked = sum(s.hydrograph.volume_until(self.s.max_time_s) for s, _, _ in self.sources)
        if given < asked * (1.0 - 1e-9):
            raise RuntimeError(
                f"the run ended at {plain.time_s:.0f} s with {given:.6g} of {asked:.6g} m3 let in"
            )
        result = InflowResult(
            **{f.name: getattr(plain, f.name) for f in fields(RunResult)},
            inflow_volume_m3=given,
        )
        result.flags.mass_error_relative = result.mass_balance["relative_error"]
        return result
