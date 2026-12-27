"""Turn one solver run into one row of the member table.

`CorridorRecorder` is an observer handed to the solver. It sees every time step, so the arrival it
records is the first step on which the depth passed a threshold, and not the next output time. It
needs no change to the solver.

`outcome` then decides each transect's status from the last half hour of the front's advance. A
member that did not arrive has no arrival time, whatever the reason.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.library import (
    ARRIVAL_DEPTH_M,
    RUNOUT_DEPTH_M,
    SLAB_HALF_WIDTH_M,
    STOPPED_WINDOW_S,
    EndStatus,
    MemberTable,
    Status,
)
from serac.models.runout.runner import CORRIDOR_BINS, chainage_bins

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

THRESHOLDS_M: tuple[float, float, float] = (0.02, ARRIVAL_DEPTH_M, 2.0)
FRONT_INTERVAL_S = 60.0
HYDROGRAPH_INTERVAL_S = 30.0


@dataclass
class CorridorRecorder:
    """Watches the transects and the front while a member runs."""

    chainage_m: F64
    river_mask: BOOL
    """`CorridorTerrain.river_mask`: the domain without added ground. A cell there carries the
    chainage of a place on the river, so its water would count as having arrived."""
    cell_area_m2: float
    transect_chainage_m: Sequence[float]
    velocity_cap_m_s: float
    release_depth_m: F64 | None = None
    """What lies in the corridor before the first step."""
    n_bins: int = CORRIDOR_BINS
    first_s: F64 = field(init=False)
    """`(thresholds, transects)`; NaN until exceeded."""
    peak_depth_m: F64 = field(init=False)
    peak_discharge_m3s: F64 = field(init=False)
    front_s: list[float] = field(init=False, default_factory=list)
    front_m: list[float] = field(init=False, default_factory=list)
    hydrograph_s: list[float] = field(init=False, default_factory=list)
    hydrograph_m3s: list[list[float]] = field(init=False, default_factory=list)
    """One row per time, one column per transect."""
    bin_first_s: F64 = field(init=False)
    """`(bins,)`: when the depth anywhere in a corridor bin first passed `ARRIVAL_DEPTH_M`."""
    last_clip_s: float = field(init=False, default=float("nan"))

    def __post_init__(self) -> None:
        t = len(self.transect_chainage_m)
        self.first_s = np.full((len(THRESHOLDS_M), t), np.nan)
        self.peak_depth_m = np.zeros(t)
        self.peak_discharge_m3s = np.zeros(t)
        self._slabs = [
            np.flatnonzero(self.river_mask & (np.abs(self.chainage_m - s) <= SLAB_HALF_WIDTH_M))
            for s in self.transect_chainage_m
        ]
        empty = [s for s, cells in zip(self.transect_chainage_m, self._slabs, strict=True)
                 if cells.size == 0]  # fmt: skip
        if empty:
            raise ValueError(f"no corridor cell within {SLAB_HALF_WIDTH_M:g} m of {empty}")
        self._inside = np.flatnonzero(self.river_mask)
        self._bins = chainage_bins(self.chainage_m, self.river_mask, self.n_bins)[1]
        self.bin_first_s = np.full(self.n_bins, np.nan)
        if self.release_depth_m is not None:
            self._reach(0.0, self.release_depth_m)

    def __call__(self, t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        speed = np.hypot(u, v)
        discharge = []
        if float(speed.max()) >= self.velocity_cap_m_s * (1.0 - 1e-9):
            self.last_clip_s = t
        for j, cells in enumerate(self._slabs):
            depth = h.ravel()[cells]
            top = float(depth.max())
            for i, threshold in enumerate(THRESHOLDS_M):
                if top > threshold and np.isnan(self.first_s[i, j]):
                    self.first_s[i, j] = t
            self.peak_depth_m[j] = max(self.peak_depth_m[j], top)
            # volume flux averaged over the length of the slab
            flux = float((depth * speed.ravel()[cells]).sum()) * self.cell_area_m2
            discharge.append(flux / (2.0 * SLAB_HALF_WIDTH_M))
            self.peak_discharge_m3s[j] = max(self.peak_discharge_m3s[j], discharge[j])
        if not self.hydrograph_s or t - self.hydrograph_s[-1] >= HYDROGRAPH_INTERVAL_S:
            self.hydrograph_s.append(t)
            self.hydrograph_m3s.append(discharge)
        self._reach(t, h)
        if not self.front_s or t - self.front_s[-1] >= FRONT_INTERVAL_S:
            self._front(t, h)

    def _reach(self, t: float, h: F64) -> None:
        deep = self._bins[h.ravel()[self._inside] > ARRIVAL_DEPTH_M]
        self.bin_first_s[deep[np.isnan(self.bin_first_s[deep])]] = t

    def _front(self, t: float, h: F64) -> None:
        deep = self.river_mask & (h > ARRIVAL_DEPTH_M)
        self.front_s.append(t)
        self.front_m.append(float(self.chainage_m[deep].max()) if deep.any() else 0.0)


@dataclass(frozen=True)
class MemberRun:
    """What is known about one run once it has ended."""

    first_s: F64
    peak_depth_m: F64
    peak_discharge_m3s: F64
    front_s: F64
    front_m: F64
    last_clip_s: float
    end_time_s: float
    emptied: bool
    """The run ended because nothing was wet any more."""
    max_depth_bins_m: F64
    arrival_bins_s: F64
    deposit_bins_m: F64
    bin_chainage_m: F64
    outflow_m3: float
    """What left at the downstream end, and only that."""
    lateral_outflow_m3: float | None
    """What left by the side outlets. None where the bed has none."""
    added_ground_m3: float | None
    """What stood on added ground when the run ended. None where the bed has none."""
    mass_error: float
    release_entry_m: float


def final_advance_m(front_s: F64, front_m: F64) -> float:
    """How far the furthest point reached moved in the last 1,800 s."""
    furthest = np.maximum.accumulate(front_m)
    before = furthest[front_s <= front_s[-1] - STOPPED_WINDOW_S]
    start = float(before[-1]) if before.size else 0.0
    return float(furthest[-1]) - start


def front_is_moving(front_s: F64, front_m: F64, resolution_m: float) -> bool:
    """Whether the front advanced by a cell or more in the last 1,800 s."""
    return final_advance_m(front_s, front_m) >= resolution_m


def outcome(
    run: MemberRun | None,
    *,
    seed: int,
    index: int,
    parameters: dict[str, float],
    horizon_s: float,
    resolution_m: float,
    cfl: float,
    n_transects: int,
    n_bins: int,
) -> MemberTable:
    """A one-row table.

    `failed` if `run` is None, if it ended early while still wet, or if its depths are not numbers.
    A depth that is not a number is not above any threshold, so such a run would otherwise look
    like one that had emptied.
    """
    complete = (
        run is not None
        and math.isfinite(run.mass_error)
        and bool(np.isfinite(run.deposit_bins_m).all())
        and (run.emptied or run.end_time_s >= horizon_s * (1.0 - 1e-9))
    )
    nothing = np.full((1, n_transects), np.nan)
    common = {
        "seed": np.asarray([seed], dtype=np.int64),
        "index": np.asarray([index], dtype=np.int64),
        "parameters": {k: np.asarray([v], dtype=np.float64) for k, v in parameters.items()},
        "cfl": np.asarray([cfl], dtype=np.float64),
    }
    if run is None or not complete:
        return MemberTable(
            **common,  # type: ignore[arg-type]
            status=np.full((1, n_transects), str(Status.failed)),
            arrival_s=nothing,
            first_2cm_s=nothing,
            first_2m_s=nothing,
            peak_depth_m=nothing,
            peak_discharge_m3s=nothing,
            runout_m=np.asarray([np.nan]),
            runout_open=np.asarray([False], dtype=np.bool_),
            outflow_m3=np.asarray([np.nan]),
            lateral_outflow_m3=np.asarray([np.nan]),
            added_ground_m3=np.asarray([np.nan]),
            mass_error=np.asarray([np.nan]),
            last_clip_s=np.asarray([np.nan]),
            release_entry_m=np.asarray([np.nan]),
            end_status=np.asarray([str(EndStatus.failed)]),
            final_advance_m=np.asarray([np.nan]),
            max_depth_bins_m=np.zeros((1, n_bins)),
            arrival_bins_s=np.full((1, n_bins), np.nan),
            deposit_bins_m=np.zeros((1, n_bins)),
        )
    moving = not run.emptied and front_is_moving(run.front_s, run.front_m, resolution_m)
    left = run.outflow_m3 > 0.0  # what left sideways did not pass the downstream end
    ended = EndStatus.moving if moving else EndStatus.stopped
    arrival = run.first_s[1]
    waiting = Status.censored if moving else Status.stopped_short
    deep = run.max_depth_bins_m > RUNOUT_DEPTH_M
    return MemberTable(
        **common,  # type: ignore[arg-type]
        status=np.where(np.isfinite(arrival), str(Status.arrived), str(waiting))[None, :],
        arrival_s=arrival[None, :],
        first_2cm_s=run.first_s[0][None, :],
        first_2m_s=run.first_s[2][None, :],
        peak_depth_m=run.peak_depth_m[None, :],
        peak_discharge_m3s=run.peak_discharge_m3s[None, :],
        runout_m=np.asarray([float(run.bin_chainage_m[deep].max()) if deep.any() else 0.0]),
        runout_open=np.asarray([moving or left], dtype=np.bool_),
        outflow_m3=np.asarray([run.outflow_m3]),
        lateral_outflow_m3=np.asarray([_or_nan(run.lateral_outflow_m3)]),
        added_ground_m3=np.asarray([_or_nan(run.added_ground_m3)]),
        mass_error=np.asarray([abs(run.mass_error)]),
        last_clip_s=np.asarray([run.last_clip_s]),
        release_entry_m=np.asarray([run.release_entry_m]),
        end_status=np.asarray([str(EndStatus.left_corridor if left else ended)]),
        # nothing advances in a corridor that has emptied
        final_advance_m=np.asarray(
            [0.0 if run.emptied else final_advance_m(run.front_s, run.front_m)]
        ),
        max_depth_bins_m=run.max_depth_bins_m[None, :],
        arrival_bins_s=run.arrival_bins_s[None, :],
        deposit_bins_m=run.deposit_bins_m[None, :],
    )


def _or_nan(volume_m3: float | None) -> float:
    return math.nan if volume_m3 is None else volume_m3


def stack(rows: Sequence[MemberTable]) -> MemberTable:
    """One table from many rows."""
    if not rows:
        raise ValueError("no members to stack")
    names = [n for n in MemberTable.__dataclass_fields__ if n != "parameters"]
    return MemberTable(
        parameters={k: np.concatenate([r.parameters[k] for r in rows]) for k in rows[0].parameters},
        **{n: np.concatenate([getattr(r, n) for r in rows]) for n in names},
    )
