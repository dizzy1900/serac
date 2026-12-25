"""The anomaly model, including the causality guarantee the pre-registration turns on.

All series here are fictional and constructed in the test; nothing is read from `data/`.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from serac.models.watch.anomaly import (
    ELEVATED_THRESHOLD,
    MIN_HISTORY_STEPS,
    SENS_FLOOR,
    WATCH_THRESHOLD,
    InsufficientReason,
    Tier,
    UnitScore,
    UnitSeries,
    deseasonalise,
    harmonic_design,
    robust_scale,
    robust_z,
    score_step,
    spatial_z,
    tier_for,
    trailing_slope,
    unit_state,
    walk_forward,
)

RNG = np.random.default_rng(20260903)


def _series(
    unit_id: str,
    *,
    n: int = 160,
    step_days: float = 12.0,
    rate_mm_yr: float = 0.0,
    seasonal_mm: float = 0.0,
    noise_mm: float = 0.0,
    coherence: float = 0.7,
    sensitivity: float = 0.8,
    accelerate_after: float | None = None,
    accel_rate_mm_yr: float = 0.0,
) -> UnitSeries:
    t = np.arange(n, dtype=np.float64) * step_days
    signal = rate_mm_yr * t / 365.25
    if accelerate_after is not None:
        extra = np.clip(t - accelerate_after, 0.0, None)
        signal = signal + accel_rate_mm_yr * extra / 365.25
    signal = signal + seasonal_mm * np.sin(2 * np.pi * t / 365.25)
    if noise_mm:
        signal = signal + RNG.normal(0.0, noise_mm, size=n)
    return UnitSeries(
        unit_id=unit_id,
        t_days=t,
        los_mm=signal * sensitivity,
        coherence=np.full(n, coherence),
        los_sensitivity_signed=sensitivity,
    )


# -- building blocks -------------------------------------------------------------------------


def test_robust_scale_matches_a_hand_computed_mad() -> None:
    values = np.array([1.0, 2.0, 3.0, 4.0, 100.0])
    # median 3, absolute deviations 2,1,0,1,97 -> median 1 -> 1.4826
    assert robust_scale(values) == pytest.approx(1.4826)


def test_robust_scale_falls_back_to_iqr_then_to_zero() -> None:
    """The IQR fallback fires only for a one-sided sample, which is easy to get wrong.

    A MAD of zero needs at least half the values to equal the median, and when that block
    straddles the median symmetrically the quartiles land inside it and the IQR is zero too.
    The fallback is reachable only when the block sits at one end, as here: median 5, all
    deviations at or below the median are zero, but the 25th and 75th percentiles are 5 and 10.
    """
    values = np.array([5.0, 5.0, 5.0, 10.0, 20.0])
    assert robust_scale(values) == pytest.approx(5.0 / 1.349)
    assert robust_scale(np.array([0.0, 0.0, 5.0, 5.0, 5.0, 5.0, 5.0, 10.0, 10.0])) == 0.0
    assert robust_scale(np.full(9, 7.0)) == 0.0


def test_robust_z_of_a_population_with_no_spread_is_zero_not_infinite() -> None:
    assert robust_z(100.0, np.full(20, 1.0)) == 0.0
    assert robust_z(1.0, np.array([])) == 0.0


def test_harmonic_design_has_the_pre_registered_columns() -> None:
    design = harmonic_design(np.arange(10, dtype=np.float64))
    assert design.shape == (10, 6)  # 1, t, cos, sin, cos2, sin2
    assert np.allclose(design[:, 0], 1.0)


def test_deseasonalise_removes_the_annual_cycle_but_keeps_the_trend() -> None:
    t = np.arange(0.0, 365.25 * 4, 12.0)
    trend = 10.0 * t / 365.25
    values = trend + 20.0 * np.sin(2 * np.pi * t / 365.25)
    cleaned = deseasonalise(t, values)
    assert np.nanstd(cleaned - trend) < 1.0
    assert np.nanstd(values - trend) > 10.0


def test_trailing_slope_recovers_a_known_rate() -> None:
    t = np.arange(0.0, 400.0, 12.0)
    values = 7.0 * t / 365.25
    assert trailing_slope(t, values, end=390.0) == pytest.approx(7.0, abs=1e-6)


def test_trailing_slope_is_none_when_the_window_is_too_thin() -> None:
    t = np.array([0.0, 12.0])
    assert trailing_slope(t, np.array([0.0, 1.0]), end=12.0) is None


def test_tier_thresholds_are_the_pre_registered_ones() -> None:
    assert tier_for(WATCH_THRESHOLD) is Tier.watch
    assert tier_for(WATCH_THRESHOLD - 1e-9) is Tier.elevated
    assert tier_for(ELEVATED_THRESHOLD) is Tier.elevated
    assert tier_for(ELEVATED_THRESHOLD - 1e-9) is Tier.quiet
    assert tier_for(float("nan")) is Tier.insufficient_data


# -- insufficient-data rules -----------------------------------------------------------------


def test_a_unit_outside_the_footprint_is_never_quiet() -> None:
    series = _series("su-1")
    outside = UnitSeries(
        unit_id="su-1",
        t_days=series.t_days,
        los_mm=series.los_mm,
        coherence=series.coherence,
        los_sensitivity_signed=series.los_sensitivity_signed,
        inside_footprint=False,
    )
    state = unit_state(outside, 1000.0)
    assert state.reason is InsufficientReason.outside_footprint


def test_a_unit_below_the_sensitivity_floor_is_never_quiet() -> None:
    series = _series("su-1", sensitivity=SENS_FLOOR / 2)
    assert unit_state(series, 1000.0).reason is InsufficientReason.low_los_sensitivity


def test_a_laid_over_unit_is_never_quiet_even_when_it_is_coherent_and_well_oriented() -> None:
    """Past the layover limit the sensitivity climbs over the floor again, so nothing else
    catches a steep slope whose phase mixes returns from different ground."""
    unit = replace(_series("su-1", sensitivity=0.6), terrain_blocked=True)
    assert unit_state(unit, 1500.0).reason is InsufficientReason.layover_or_shadow
    assert walk_forward({"su-1": unit}, [1500.0])[0]["su-1"].tier is Tier.insufficient_data


def test_a_unit_below_the_coherence_floor_is_never_quiet() -> None:
    series = _series("su-1", coherence=0.1)
    assert unit_state(series, 1500.0).reason is InsufficientReason.low_coherence


def test_a_unit_with_too_few_samples_is_never_quiet() -> None:
    series = _series("su-1", n=6)
    assert unit_state(series, 100.0).reason is InsufficientReason.too_few_samples


def test_a_unit_with_too_little_history_is_insufficient_not_quiet() -> None:
    units = {f"su-{i}": _series(f"su-{i}", rate_mm_yr=float(i)) for i in range(12)}
    scored = walk_forward(units, [1000.0])
    assert all(s.tier is Tier.insufficient_data for s in scored[0].values())
    assert all(s.reason is InsufficientReason.too_little_history for s in scored[0].values())


# -- the scoring rule ------------------------------------------------------------------------


def test_one_accelerating_unit_among_steady_neighbours_reaches_watch() -> None:
    units: dict[str, UnitSeries] = {
        f"su-{i:02d}": _series(f"su-{i:02d}", rate_mm_yr=RNG.normal(0, 2), noise_mm=1.0)
        for i in range(30)
    }
    units["su-target"] = _series(
        "su-target", rate_mm_yr=1.0, noise_mm=1.0, accelerate_after=900.0, accel_rate_mm_yr=140.0
    )
    steps = list(np.arange(760.0, 1900.0, 30.4))
    scored = walk_forward(units, steps)
    target = [s["su-target"].tier for s in scored]
    assert Tier.watch in target, "an accelerating unit should reach watch against steady peers"


MIXED_SENSITIVITIES = [*np.linspace(0.7, 0.95, 22), 0.32, 0.36, 0.45, -0.35, -0.6, -0.9]
"""A valley seen from one track: most slopes face it well, a few are near the 0.30 floor or
recede. The few are where dividing a shared LOS error by the sensitivity makes outliers."""


def _creeping_valley() -> dict[str, UnitSeries]:
    """28 units whose downslope rates and accelerations are evenly spread, so none stands out.

    Even spacing rather than Gaussian noise on purpose: noise puts the odd unit past three MADs
    by chance, and the test could not then tell that from the ramp.
    """
    n = len(MIXED_SENSITIVITIES)
    rates = np.linspace(-10.0, 10.0, n)
    accelerations = RNG.permutation(np.linspace(-3.0, 3.0, n))
    units = {}
    for i, sensitivity in enumerate(MIXED_SENSITIVITIES):
        t = np.arange(160, dtype=np.float64) * 12.0
        years = t / 365.25
        downslope = rates[i] * years + 0.5 * accelerations[i] * years**2
        units[f"su-{i:02d}"] = UnitSeries(
            f"su-{i:02d}", t, downslope * sensitivity, np.full(t.size, 0.7), float(sensitivity)
        )
    return units


def test_a_common_los_ramp_on_every_unit_does_not_trigger_watch() -> None:
    """Atmosphere and orbit errors are common along the **line of sight**, not downslope.

    The same ramp in LOS millimetres is added to units of every slope orientation. Dividing it
    by each unit's sensitivity, 0.32 to 0.95 and of either sign, turns one shared error into
    ones that differ threefold and in direction. The first version of this test scaled the
    ramp by the sensitivity and gave every unit 0.8, so it could not see that.
    """
    steps = list(np.arange(760.0, 1900.0, 30.4))

    def most_at_watch(units: dict[str, UnitSeries]) -> int:
        scored = walk_forward(units, steps)
        return max(sum(s.tier is Tier.watch for s in step.values()) for step in scored)

    valley = _creeping_valley()
    assert most_at_watch(valley) == 0
    ramped = {
        u: replace(s, los_mm=s.los_mm + np.clip(s.t_days - 900.0, 0.0, None) * 0.4)
        for u, s in valley.items()
    }
    assert most_at_watch(ramped) == 0, "a LOS ramp shared by every unit must raise none of them"


def test_a_shared_los_offset_cancels_exactly_in_the_spatial_z() -> None:
    velocities = RNG.normal(0.0, 5.0, size=len(MIXED_SENSITIVITIES))
    sensitivity = np.array(MIXED_SENSITIVITIES)
    los = velocities * sensitivity
    for v, s in zip(velocities, sensitivity, strict=True):
        clean = spatial_z(v, los, sensitivity=s)
        shifted = spatial_z(v + 146.0 / s, los + 146.0, sensitivity=s)
        assert shifted == pytest.approx(clean, abs=1e-9)


@pytest.mark.parametrize("sensitivity", [0.5, -0.5])
def test_downslope_acceleration_reaches_watch_whichever_way_the_slope_faces(
    sensitivity: float,
) -> None:
    """Comparing in LOS must not lose the sign: a slope receding from the satellite counts too."""
    units = {
        f"su-{i:02d}": _series(
            f"su-{i:02d}",
            rate_mm_yr=RNG.normal(0, 2),
            noise_mm=1.0,
            sensitivity=MIXED_SENSITIVITIES[i % len(MIXED_SENSITIVITIES)],
        )
        for i in range(28)
    }

    def tiers(rate: float) -> list[Tier]:
        target = _series(
            "su-target",
            rate_mm_yr=1.0,
            noise_mm=1.0,
            sensitivity=sensitivity,
            accelerate_after=900.0,
            accel_rate_mm_yr=rate,
        )
        steps = list(np.arange(760.0, 1900.0, 30.4))
        return [s["su-target"].tier for s in walk_forward({**units, "su-target": target}, steps)]

    assert Tier.watch in tiers(140.0)
    # Not a general rule: a large upslope velocity that slackens is a positive acceleration, and
    # the larger of the two terms counts. The model card lists it as a failure mode.
    assert Tier.watch not in tiers(-140.0), "a steady upslope rate change must not reach watch here"


# -- acquisition gaps ------------------------------------------------------------------------


def test_a_unit_with_no_recent_velocity_is_never_quiet() -> None:
    """After a 100-day outage the trailing window holds too few samples to fit a slope.

    12-day sampling to day 1188, then days 1290 and 1350: at step 1369 the trailing 180 days
    hold two samples. The two-year sample count and the coherence are still fine, so nothing
    else catches it, and the first version scored the unmeasured velocity as 0 and `quiet`.
    """
    t = np.concatenate([np.arange(0.0, 1189.0, 12.0), [1290.0, 1350.0, 1380.0]])
    units = {}
    for i in range(15):
        los = i * t / 365.25 + RNG.normal(0.0, 0.5, size=t.size)
        units[f"su-{i}"] = UnitSeries(f"su-{i}", t, los, np.full(t.size, 0.7), 0.8)
    steps = [*np.arange(760.0, 1190.0, 30.4), 1369.0]
    outage = walk_forward(units, steps)[-1]
    assert {s.velocity_mm_yr for s in outage.values()} == {None}
    assert {s.tier for s in outage.values()} == {Tier.insufficient_data}
    assert {s.reason for s in outage.values()} == {InsufficientReason.too_few_samples}


def test_a_few_weeks_of_samples_are_not_a_trailing_velocity() -> None:
    """Seven epochs after a five-month outage span 72 days. That is not a 180-day velocity, and
    its noise is several times that of one."""
    t = np.concatenate([np.arange(0.0, 1189.0, 12.0), np.arange(1430.0, 1800.0, 12.0)])
    unit = UnitSeries("su-1", t, np.zeros(t.size), np.full(t.size, 0.7), 0.8)
    assert unit_state(unit, 1430.0 + 6 * 12.0).reason is InsufficientReason.too_few_samples
    assert unit_state(unit, 1430.0 + 7 * 12.0).reason is None


def test_an_unmeasured_acceleration_is_reported_as_missing_not_as_zero() -> None:
    """Velocity is measured again after the gap; the window before it still has no slope."""
    t = np.concatenate([np.arange(0.0, 1189.0, 12.0), np.arange(1430.0, 1800.0, 12.0)])
    units = {
        f"su-{i}": UnitSeries(
            f"su-{i}",
            t,
            i * t / 365.25 + RNG.normal(0.0, 0.5, size=t.size),
            np.full(t.size, 0.7),
            0.8,
        )
        for i in range(15)
    }
    steps = [*np.arange(760.0, 1190.0, 30.4), 1560.0]
    for score in walk_forward(units, steps)[-1].values():
        assert score.velocity_mm_yr is not None
        assert score.acceleration_mm_yr2 is None
        assert score.z_acceleration is None
        assert score.score == score.z_velocity


def test_score_step_with_no_history_gives_insufficient_not_a_zero_score() -> None:
    units = {f"su-{i}": _series(f"su-{i}") for i in range(5)}
    states = {u: unit_state(s, 1200.0) for u, s in units.items()}
    scored = score_step(states, {u: [] for u in units})
    assert {s.tier for s in scored.values()} == {Tier.insufficient_data}


# -- causality -------------------------------------------------------------------------------


def _truncate(series: UnitSeries, end: float) -> UnitSeries:
    """Physically drop every sample after `end`, without going through `UnitSeries.upto`.

    Deliberately independent of the code under test: if `upto` let a sample past the boundary
    through, comparing `upto`'s output against itself would not notice.
    """
    keep = series.t_days <= end
    return UnitSeries(
        unit_id=series.unit_id,
        t_days=series.t_days[keep].copy(),
        los_mm=series.los_mm[keep].copy(),
        coherence=series.coherence[keep].copy(),
        los_sensitivity_signed=series.los_sensitivity_signed,
        inside_footprint=series.inside_footprint,
    )


def _assert_same_scores(a: dict[str, UnitScore], b: dict[str, UnitScore]) -> None:
    assert a.keys() == b.keys()
    for unit_id in a:
        x, y = a[unit_id], b[unit_id]
        assert x.tier is y.tier, unit_id
        assert _same(x.score, y.score), unit_id
        assert _same(x.velocity_mm_yr, y.velocity_mm_yr), unit_id
        assert _same(x.acceleration_mm_yr2, y.acceleration_mm_yr2), unit_id
        assert x.n_samples == y.n_samples, unit_id


def _causality_steps(series: UnitSeries) -> list[float]:
    """Steps running right up to the last base sample.

    This matters more than it looks. An earlier version stopped 400 days short of the end of
    the record, so every step still had ~35 genuine samples after it and appended "future" data
    was never anywhere near a step boundary — a one-sample leak past the boundary would have
    pulled in a real sample and gone unnoticed. Mutating `UnitSeries.upto` to admit one sample
    past `end` left that version passing.
    """
    last = float(series.t_days[-1])
    return list(np.arange(760.0, last + 1.0, 30.4))


def test_appending_future_samples_then_truncating_leaves_scores_identical() -> None:
    """The pre-registered causality guarantee, checked end to end on the walk-forward.

    Two independent checks, because either alone is escapable:

    1. Appending a wildly different future and re-running the same steps must not move a single
       score. The steps now run to the end of the base record, so the appended samples sit
       immediately after the last step and a boundary that is off by one sample is visible.
    2. At every step, the score computed from the full record must equal the score computed
       from an array **physically truncated** at that step. This is the guarantee as
       `PREREGISTRATION.md` section 3 states it, and it does not rely on `upto` being correct.
    """
    base = {
        f"su-{i:02d}": _series(f"su-{i:02d}", rate_mm_yr=float(i), noise_mm=1.0) for i in range(20)
    }
    steps = _causality_steps(next(iter(base.values())))
    # The last step must actually reach the end of the record, or check 1 is vacuous.
    assert steps[-1] >= float(next(iter(base.values())).t_days[-1]) - 30.4
    before = walk_forward(base, steps)

    extended: dict[str, UnitSeries] = {}
    for unit_id, series in base.items():
        future_t = series.t_days[-1] + np.arange(1, 40, dtype=np.float64) * 12.0
        extended[unit_id] = UnitSeries(
            unit_id=unit_id,
            t_days=np.concatenate([series.t_days, future_t]),
            # Wildly different future: if any statistic peeked, the scores would move.
            los_mm=np.concatenate([series.los_mm, RNG.normal(5000.0, 500.0, size=future_t.size)]),
            coherence=np.concatenate([series.coherence, np.full(future_t.size, 0.95)]),
            los_sensitivity_signed=series.los_sensitivity_signed,
        )
    after = walk_forward(extended, steps)
    assert len(before) == len(after)
    for step_before, step_after in zip(before, after, strict=True):
        _assert_same_scores(step_before, step_after)

    # Check 2: recomputation from explicitly pre-truncated arrays, at every step.
    for k, end in enumerate(steps):
        truncated = {u: _truncate(s, end) for u, s in extended.items()}
        recomputed = walk_forward(truncated, steps[: k + 1])
        _assert_same_scores(before[k], recomputed[-1])


def test_a_single_sample_leaking_past_the_step_boundary_is_detected() -> None:
    """Prove the guarantee is actually enforced, by breaking it and watching it fail.

    `UnitSeries.upto` is the one place the model sees time. This substitutes a version that
    admits one sample past `end` — the smallest possible leak — and asserts the causality
    comparison notices. Without this, the causality test could pass for a model that peeks.
    """
    base = {
        f"su-{i:02d}": _series(f"su-{i:02d}", rate_mm_yr=float(i), noise_mm=1.0) for i in range(20)
    }
    steps = _causality_steps(next(iter(base.values())))

    def leaky_upto(self: UnitSeries, end: float) -> UnitSeries:
        keep = self.t_days <= end
        leaked = int(keep.sum())
        if leaked < self.t_days.size:
            keep = keep.copy()
            keep[leaked] = True  # one sample past the boundary
        return UnitSeries(
            unit_id=self.unit_id,
            t_days=self.t_days[keep],
            los_mm=self.los_mm[keep],
            coherence=self.coherence[keep],
            los_sensitivity_signed=self.los_sensitivity_signed,
            inside_footprint=self.inside_footprint,
        )

    honest = walk_forward(base, steps)
    original = UnitSeries.upto
    try:
        UnitSeries.upto = leaky_upto  # type: ignore[method-assign]
        leaked_scores = walk_forward(base, steps)
    finally:
        UnitSeries.upto = original  # type: ignore[method-assign]

    differs = any(
        not _same(honest[k][u].score, leaked_scores[k][u].score)
        or honest[k][u].n_samples != leaked_scores[k][u].n_samples
        for k in range(len(steps))
        for u in honest[k]
    )
    assert differs, "a one-sample leak past the step boundary must change some score"


def test_deseasonalise_coefficients_do_not_change_when_the_future_is_appended() -> None:
    t = np.arange(0.0, 365.25 * 3, 12.0)
    values = 5.0 * t / 365.25 + 15.0 * np.sin(2 * np.pi * t / 365.25)
    truncated = deseasonalise(t, values)
    future_t = np.concatenate([t, t[-1] + np.arange(1, 30) * 12.0])
    future_v = np.concatenate([values, RNG.normal(1e4, 1e3, size=29)])
    keep = future_t <= t[-1]
    reconstructed = deseasonalise(future_t[keep], future_v[keep])
    assert np.allclose(truncated, reconstructed, equal_nan=True)


def test_walk_forward_history_never_includes_the_current_step() -> None:
    units = {f"su-{i}": _series(f"su-{i}", rate_mm_yr=float(i)) for i in range(MIN_HISTORY_STEPS)}
    steps = list(np.arange(760.0, 1200.0, 30.4))
    scored = walk_forward(units, steps)
    # The first MIN_HISTORY_STEPS steps cannot have enough history by construction.
    for step in scored[:MIN_HISTORY_STEPS]:
        assert all(s.tier is Tier.insufficient_data for s in step.values())


def _same(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is b
    if np.isnan(a) and np.isnan(b):
        return True
    return bool(a == b)
