"""Anomaly model v0: `reports/watch/PREREGISTRATION.md` as corrected by `PREREGISTRATION_v2.md`.

Every constant here is a copy of a pre-registered value; the module refuses to hold any other
kind of number. Three things in the first version did not do what the pre-registration meant,
and v2 changes them: the spatial comparison is made along the line of sight, a unit without a
trailing velocity is `insufficient_data`, and an unmeasured acceleration is `None`, not zero.

Two properties are load-bearing and are enforced by tests rather than by convention:

**Causality of the scoring.** Every statistic at time `T` is computed from the samples *this
module is given* with `t <= T` only: no smoother that peeks forward, no centred window, no
normalisation over the whole record. `test_anomaly.py` appends future samples and asserts that
no score moves. That is a property of this module and **not of the backtest**: it says nothing
about how the samples were made. The v1 samples were selected with a full-archive coherence, and
the displacements still come from a network inversion over the whole archive.

**No hindsight.** Nothing in this module — or in `tiers.py`'s thresholds — may read an event
record, a failure date, or a source-zone outline. The failed unit is identified only in the
reporting layer, after the scoring is done. `test_no_hindsight.py` asserts this by inspecting
the import graph and the module source.

The score is a robust z-score. **It is not a probability and it is never a failure date.**
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

# -- pre-registered constants (PREREGISTRATION.md section 2) -------------------------------

SENS_FLOOR: Final[float] = 0.30
TRAILING_WINDOW_DAYS: Final[float] = 180.0
MIN_SAMPLES: Final[int] = 24
MIN_VELOCITY_SAMPLES: Final[int] = 8
"""More than half the acquisitions a 12-day revisit gives in the trailing window. Registered for v2
(PREREGISTRATION_v2.md, R6); v1 took 3, so the first weeks after a snow-covered winter could be
reported as a 180-day velocity."""
MIN_HISTORY_STEPS: Final[int] = 8
MIN_COHERENCE: Final[float] = 0.30
HARMONIC_ORDERS: Final[int] = 2
ELEVATED_THRESHOLD: Final[float] = 2.0
WATCH_THRESHOLD: Final[float] = 3.0
SAMPLE_WINDOW_DAYS: Final[float] = 730.0
YEAR_DAYS: Final[float] = 365.25
MAD_SCALE: Final[float] = 1.4826
IQR_SCALE: Final[float] = 1.349


class Tier(StrEnum):
    """The ordinal watch tier. Deliberately has no member that implies a time or a probability."""

    quiet = "quiet"
    elevated = "elevated"
    watch = "watch"
    insufficient_data = "insufficient_data"


TIER_ORDER: Final[dict[Tier, int]] = {
    Tier.insufficient_data: -1,
    Tier.quiet: 0,
    Tier.elevated: 1,
    Tier.watch: 2,
}


class InsufficientReason(StrEnum):
    """Why a unit could not be scored. A unit that cannot be measured is never `quiet`."""

    outside_footprint = "outside_footprint"
    low_los_sensitivity = "low_los_sensitivity"
    layover_or_shadow = "layover_or_shadow"
    too_few_samples = "too_few_samples"
    pixel_set_changed = "pixel_set_changed"
    """Coherent at enough epochs, but on pixels that cannot be tied to one another."""
    low_coherence = "low_coherence"
    too_little_history = "too_little_history"


@dataclass(frozen=True)
class UnitScore:
    """One unit at one evaluation step."""

    unit_id: str
    tier: Tier
    score: float
    velocity_mm_yr: float | None
    acceleration_mm_yr2: float | None
    z_velocity: float | None
    z_acceleration: float | None
    n_samples: int
    median_coherence: float | None
    reason: InsufficientReason | None = None


def robust_scale(values: FloatArray) -> float:
    """MAD-based scale with the pre-registered IQR fallback; 0.0 when the sample has no spread."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return 0.0
    mad = float(np.median(np.abs(finite - np.median(finite)))) * MAD_SCALE
    if mad > 0:
        return mad
    q75, q25 = np.percentile(finite, [75, 25])
    iqr = float(q75 - q25) / IQR_SCALE
    return iqr if iqr > 0 else 0.0


def robust_z(value: float, population: FloatArray) -> float:
    """`(value - median) / scale`, or 0.0 when the population cannot rank anything."""
    finite = population[np.isfinite(population)]
    if finite.size == 0 or not np.isfinite(value):
        return 0.0
    scale = robust_scale(finite)
    if scale <= 0:
        return 0.0
    return float((value - float(np.median(finite))) / scale)


def harmonic_design(t_days: FloatArray, orders: int = HARMONIC_ORDERS) -> FloatArray:
    """`[1, t, cos, sin, cos2, sin2]` — the pre-registered decomposition's design matrix.

    Harmonic regression rather than STL because the sampling is irregular (12-day nominal with
    gaps of up to 48 days) and STL needs a regular grid.
    """
    columns = [np.ones_like(t_days), t_days]
    for k in range(1, orders + 1):
        omega = 2.0 * np.pi * k / YEAR_DAYS
        columns.append(np.cos(omega * t_days))
        columns.append(np.sin(omega * t_days))
    return np.column_stack(columns)


def deseasonalise(
    t_days: FloatArray, values: FloatArray, orders: int = HARMONIC_ORDERS
) -> FloatArray:
    """Remove the fitted seasonal terms, keeping the trend. Fitted on the given samples only."""
    finite = np.isfinite(values) & np.isfinite(t_days)
    out = np.full_like(values, np.nan)
    if int(finite.sum()) < 2 * orders + 3:
        out[finite] = values[finite]
        return out
    design = harmonic_design(t_days[finite], orders)
    coefficients, *_ = np.linalg.lstsq(design, values[finite], rcond=None)
    seasonal = design[:, 2:] @ coefficients[2:]
    out[finite] = values[finite] - seasonal
    return out


def trailing_slope(
    t_days: FloatArray, values: FloatArray, *, end: float, window_days: float = TRAILING_WINDOW_DAYS
) -> float | None:
    """OLS slope over `(end - window, end]`, in units per year. None when under-determined."""
    inside = np.isfinite(values) & (t_days > end - window_days) & (t_days <= end)
    if int(inside.sum()) < MIN_VELOCITY_SAMPLES:
        return None
    t = t_days[inside]
    if float(t.max() - t.min()) <= 0:
        return None
    design = np.column_stack([np.ones_like(t), t])
    coefficients, *_ = np.linalg.lstsq(design, values[inside], rcond=None)
    return float(coefficients[1] * YEAR_DAYS)


@dataclass(frozen=True)
class UnitSeries:
    """One slope unit's causal inputs. `t_days` is days since a fixed epoch, strictly sorted."""

    unit_id: str
    t_days: FloatArray
    los_mm: FloatArray
    coherence: FloatArray
    los_sensitivity_signed: float
    inside_footprint: bool = True
    """Imaged at any epoch of the archive. `unit_state` also requires it to have been imaged by
    the step, so a unit first covered later is not described by what came later."""
    terrain_blocked: bool = False
    """Too few of its pixels are clear of layover and shadow on this track. Static geometry."""
    segment: NDArray[np.int32] | None = None
    """Number of restarts of the series so far. Values of two segments share no level, so only
    the latest one is used at a step. None means one unbroken series."""
    enough_pixels: NDArray[np.bool_] | None = None
    """Epochs at which enough pixels qualified, whether or not they gave a value. It only decides
    which reason an unmeasured unit is given. None means the epochs that have a value."""
    clear_fraction: float | None = None
    """Share of the unit's pixels clear of layover and shadow. Reported beside a tier, not used
    by it. None means not known."""

    def upto(self, end: float) -> UnitSeries:
        """The same series truncated to `t <= end`. This is the only way the model sees time."""
        keep = self.t_days <= end
        return replace(
            self,
            t_days=self.t_days[keep],
            los_mm=self.los_mm[keep],
            coherence=self.coherence[keep],
            segment=None if self.segment is None else self.segment[keep],
            enough_pixels=None if self.enough_pixels is None else self.enough_pixels[keep],
        )

    def latest_segment(self) -> UnitSeries:
        """The series with only the samples since its last restart."""
        measured = np.flatnonzero(np.isfinite(self.los_mm))
        if self.segment is None or measured.size == 0:
            return self
        current = self.segment == self.segment[measured[-1]]
        return replace(self, los_mm=np.where(current, self.los_mm, np.nan))

    def downslope_mm(self) -> FloatArray:
        """LOS displacement converted to a downslope-equivalent, per PREREGISTRATION section 1."""
        sensitivity = self.los_sensitivity_signed
        if abs(sensitivity) < SENS_FLOOR:
            sensitivity = float(np.sign(sensitivity) or 1.0) * SENS_FLOOR
        return self.los_mm / sensitivity


@dataclass(frozen=True)
class UnitState:
    """Velocity and acceleration for one unit at one step, or the reason there are none.

    Both are downslope-equivalent. `los_sensitivity_signed` converts them back to the line of
    sight, which is where units are compared with each other. `reason is None` implies a
    velocity; the acceleration can still be missing.
    """

    unit_id: str
    velocity: float | None
    acceleration: float | None
    n_samples: int
    median_coherence: float | None
    reason: InsufficientReason | None
    los_sensitivity_signed: float = 1.0


def unit_state(series: UnitSeries, end: float) -> UnitState:
    """Everything section 4 asks for, computed from samples with `t <= end` only."""
    if not series.inside_footprint:
        return UnitState(series.unit_id, None, None, 0, None, InsufficientReason.outside_footprint)
    if abs(series.los_sensitivity_signed) < SENS_FLOOR:
        return UnitState(
            series.unit_id, None, None, 0, None, InsufficientReason.low_los_sensitivity
        )
    if series.terrain_blocked:
        return UnitState(series.unit_id, None, None, 0, None, InsufficientReason.layover_or_shadow)
    causal = series.upto(end)
    if not np.isfinite(causal.coherence).any():
        return UnitState(series.unit_id, None, None, 0, None, InsufficientReason.outside_footprint)
    usable = np.isfinite(causal.los_mm) if causal.enough_pixels is None else causal.enough_pixels
    causal = causal.latest_segment()
    recent = causal.t_days > end - SAMPLE_WINDOW_DAYS
    n_samples = int((recent & np.isfinite(causal.los_mm)).sum())
    if n_samples < MIN_SAMPLES:
        reason = (
            InsufficientReason.pixel_set_changed
            if int((recent & usable).sum()) >= MIN_SAMPLES
            else InsufficientReason.too_few_samples
        )
        return UnitState(series.unit_id, None, None, n_samples, None, reason)
    trailing = causal.t_days > end - TRAILING_WINDOW_DAYS
    coherence_window = causal.coherence[trailing]
    coherence_window = coherence_window[np.isfinite(coherence_window)]
    median_coherence = float(np.median(coherence_window)) if coherence_window.size else None
    if median_coherence is None or median_coherence < MIN_COHERENCE:
        return UnitState(
            series.unit_id,
            None,
            None,
            n_samples,
            median_coherence,
            InsufficientReason.low_coherence,
        )
    deseasonalised = deseasonalise(causal.t_days, causal.downslope_mm())
    velocity = trailing_slope(causal.t_days, deseasonalised, end=end)
    if velocity is None:
        # Enough samples in two years, too few in the trailing window: an acquisition gap, or
        # pixels without a level. There is no current measurement, so nothing could be quiet.
        return UnitState(
            series.unit_id,
            None,
            None,
            n_samples,
            median_coherence,
            InsufficientReason.pixel_set_changed
            if int((trailing & usable).sum()) >= MIN_VELOCITY_SAMPLES
            else InsufficientReason.too_few_samples,
        )
    previous = trailing_slope(causal.t_days, deseasonalised, end=end - TRAILING_WINDOW_DAYS)
    acceleration = (
        None if previous is None else (velocity - previous) / (TRAILING_WINDOW_DAYS / YEAR_DAYS)
    )
    return UnitState(
        series.unit_id,
        velocity,
        acceleration,
        n_samples,
        median_coherence,
        None,
        series.los_sensitivity_signed,
    )


def score_step(
    states: dict[str, UnitState],
    history: dict[str, list[UnitState]],
) -> dict[str, UnitScore]:
    """Turn one step's states into tiers, using the pre-registered `max(min(z_t, z_s))` rule.

    `history` holds the states of *earlier* steps only; the caller is responsible for that and
    the causality test checks it end to end.
    """
    measurable = [s for s in states.values() if s.reason is None]
    velocities_los = np.array(
        [s.velocity * s.los_sensitivity_signed for s in measurable if s.velocity is not None],
        dtype=np.float64,
    )
    accelerations_los = np.array(
        [
            s.acceleration * s.los_sensitivity_signed
            for s in measurable
            if s.acceleration is not None
        ],
        dtype=np.float64,
    )

    out: dict[str, UnitScore] = {}
    for unit_id, state in states.items():
        if state.reason is not None:
            out[unit_id] = UnitScore(
                unit_id=unit_id,
                tier=Tier.insufficient_data,
                score=float("nan"),
                velocity_mm_yr=None,
                acceleration_mm_yr2=None,
                z_velocity=None,
                z_acceleration=None,
                n_samples=state.n_samples,
                median_coherence=state.median_coherence,
                reason=state.reason,
            )
            continue
        past = [s for s in history.get(unit_id, []) if s.reason is None]
        if len(past) < MIN_HISTORY_STEPS:
            out[unit_id] = UnitScore(
                unit_id=unit_id,
                tier=Tier.insufficient_data,
                score=float("nan"),
                velocity_mm_yr=state.velocity,
                acceleration_mm_yr2=state.acceleration,
                z_velocity=None,
                z_acceleration=None,
                n_samples=state.n_samples,
                median_coherence=state.median_coherence,
                reason=InsufficientReason.too_little_history,
            )
            continue
        sensitivity = state.los_sensitivity_signed
        z_v = _combined_z(
            state.velocity, [s.velocity for s in past], velocities_los, sensitivity=sensitivity
        )
        z_a = _combined_z(
            state.acceleration,
            [s.acceleration for s in past],
            accelerations_los,
            sensitivity=sensitivity,
        )
        score = max((z for z in (z_v, z_a) if z is not None), default=float("nan"))
        out[unit_id] = UnitScore(
            unit_id=unit_id,
            tier=tier_for(score),
            score=score,
            velocity_mm_yr=state.velocity,
            acceleration_mm_yr2=state.acceleration,
            z_velocity=z_v,
            z_acceleration=z_a,
            n_samples=state.n_samples,
            median_coherence=state.median_coherence,
        )
    return out


def _combined_z(
    value: float | None,
    own_history: list[float | None],
    peers_los: FloatArray,
    *,
    sensitivity: float,
) -> float | None:
    """`min(z_temporal, z_spatial)`, or None when the statistic was not measured.

    See PREREGISTRATION section 4 for why the minimum.
    """
    if value is None:
        return None
    history = np.array([v for v in own_history if v is not None], dtype=np.float64)
    if history.size < MIN_HISTORY_STEPS:
        return None
    return min(robust_z(value, history), spatial_z(value, peers_los, sensitivity=sensitivity))


def spatial_z(downslope: float, peers_los: FloatArray, *, sensitivity: float) -> float:
    """How far one unit departs from its peers **along the line of sight**, downslope positive.

    The minimum only suppresses an atmospheric or orbital ramp if the ramp is the *same number*
    for every unit compared, and those errors are shared along the line of sight. On LOS values
    a common offset moves the unit and the median together and cancels exactly. Comparing
    downslope-equivalents, as v1 did, first divides it by each unit's own sensitivity.
    """
    return robust_z(downslope * sensitivity, peers_los) * float(np.sign(sensitivity))


def tier_for(score: float) -> Tier:
    """The pre-registered thresholds; the only place a score becomes a tier."""
    if not np.isfinite(score):
        return Tier.insufficient_data
    if score >= WATCH_THRESHOLD:
        return Tier.watch
    if score >= ELEVATED_THRESHOLD:
        return Tier.elevated
    return Tier.quiet


def walk_forward(
    series_by_unit: dict[str, UnitSeries], steps: list[float]
) -> list[dict[str, UnitScore]]:
    """Score every unit at every step, feeding each step only what preceded it.

    The single place the walk-forward loop lives, so there is exactly one implementation for
    the causality test to check.
    """
    history: dict[str, list[UnitState]] = {u: [] for u in series_by_unit}
    out: list[dict[str, UnitScore]] = []
    for end in sorted(steps):
        states = {u: unit_state(s, end) for u, s in series_by_unit.items()}
        out.append(score_step(states, history))
        for unit_id, state in states.items():
            history[unit_id].append(state)
    return out
