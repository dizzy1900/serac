"""The scores against answers worked out by hand or by brute force."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from scipy.stats import norm

from serac.benchmark.scoring import (
    Forecast,
    depth_crps_m,
    exceedance_score,
    footprint_score_km2,
    interval_probability,
    is_miss,
    outline_probability,
    paired_point_score,
    skill,
    trimline_pairs,
    windowed_crps,
)


def point(value: float, sigma: float = 0.0) -> Forecast:
    return Forecast.of(np.array([value]), None, sigma)


@pytest.mark.parametrize(("forecast", "truth"), [(12.0, 10.0), (8.0, 10.0), (10.0, 10.0)])
def test_a_point_forecast_scores_its_absolute_log_error(forecast: float, truth: float) -> None:
    score = windowed_crps(point(forecast), np.array([truth]), truth)
    assert score == pytest.approx(abs(math.log(forecast / truth)), abs=1e-12)


def test_a_normal_forecast_matches_the_closed_form() -> None:
    sigma, z = 0.2, math.log(10 / 11) / 0.2
    closed = sigma * (z * (2 * norm.cdf(z) - 1) + 2 * norm.pdf(z) - 1 / math.sqrt(math.pi))
    score = windowed_crps(point(11.0, sigma), np.array([10.0]), 10.0)
    assert score == pytest.approx(closed, abs=1e-6)


def test_never_and_not_at_all_score_the_whole_window_and_no_more() -> None:
    assert windowed_crps(point(math.inf), np.array([10.0]), 10.0) == pytest.approx(math.log(5))
    assert windowed_crps(point(0.0), np.array([10.0]), 10.0) == pytest.approx(math.log(5))
    assert windowed_crps(point(math.inf, 0.2), np.array([10.0]), 10.0) == pytest.approx(math.log(5))


def test_an_interval_observation_is_averaged_over() -> None:
    values = np.linspace(8.0, 12.0, 9)
    each = [windowed_crps(point(11.0, 0.1), np.array([v]), 10.0) for v in values]
    together = windowed_crps(point(11.0, 0.1), values, 10.0)
    assert together == pytest.approx(np.mean(each), abs=1e-6)


def test_the_score_is_proper_with_a_fixed_window() -> None:
    """If the truth has a 30% chance of never coming, saying 30% beats saying anything else."""
    values = np.array([10.0, math.inf])
    truths = [(0.7, 10.0), (0.3, 49.999)]  # 49.999 is the window's far edge: "not in the window"

    def expected(p: float) -> float:
        forecast = Forecast.of(values, np.array([1 - p, p]))
        return sum(w * windowed_crps(forecast, np.array([y]), 10.0) for w, y in truths)

    shares = np.linspace(0, 1, 21)
    assert shares[int(np.argmin([expected(p) for p in shares]))] == pytest.approx(0.3)


def test_quantiles_and_misses() -> None:
    forecast = point(100.0, 0.2)
    assert forecast.quantile(0.5) == pytest.approx(100.0)
    assert forecast.quantile(0.95) == pytest.approx(100 * math.exp(0.2 * norm.ppf(0.95)))
    assert not is_miss(forecast, 130.0, 160.0)
    assert is_miss(forecast, 145.0, 160.0)
    assert is_miss(forecast, 50.0, 70.0)
    half_never = Forecast.of(np.array([100.0, math.inf]), None, 0.2)
    assert half_never.quantile(0.95) == math.inf
    assert not is_miss(half_never, 500.0, 600.0)


def test_interval_and_exceedance_probability() -> None:
    forecast = point(100.0, 0.5)
    within = interval_probability(forecast, 100 * math.exp(-0.5), 100 * math.exp(0.5))
    assert within == pytest.approx(norm.cdf(1) - norm.cdf(-1))
    assert exceedance_score(forecast, 100.0) == pytest.approx(0.25)
    assert skill(0.1, 0.4) == pytest.approx(0.75)


def test_members_may_not_be_missing() -> None:
    with pytest.raises(ValueError, match="never missing"):
        Forecast.of(np.array([1.0, math.nan]))
    with pytest.raises(ValueError, match="no member"):
        Forecast.of(np.array([1.0]), np.array([0.0]))


def test_the_outline_ramp_is_linear_over_two_cells_either_side() -> None:
    inside = np.zeros((9, 20), dtype=bool)
    inside[:, 10:] = True
    ramp = outline_probability(inside)[4]
    assert ramp[6:14] == pytest.approx([0, 0, 0.125, 0.375, 0.625, 0.875, 1, 1])


def test_footprint_score_is_the_wrongly_mapped_area() -> None:
    observed = np.zeros((10, 10))
    observed[:, :5] = 1.0
    shifted = np.zeros((10, 10))
    shifted[:, :7] = 1.0
    assert footprint_score_km2(observed, observed, 100.0) == 0.0
    assert footprint_score_km2(shifted, observed, 100.0) == pytest.approx(20 * 0.01)
    assert footprint_score_km2(np.full((10, 10), 0.5), observed, 100.0) == pytest.approx(0.25)


def test_an_outline_cut_off_at_its_limit_has_no_edge_there() -> None:
    inside = np.zeros((9, 20), dtype=bool)
    inside[:, 8:14] = True  # traced from column 8, where the tracers chose to begin
    scored = np.zeros_like(inside)
    scored[:, 8:] = True
    assert outline_probability(inside)[4, 8:10] == pytest.approx([0.625, 0.875])
    limited = outline_probability(inside, scored=scored)[4]
    assert limited[8:16] == pytest.approx([1, 1, 1, 1, 0.875, 0.625, 0.375, 0.125])
    everything = outline_probability(inside, scored=np.ones_like(inside))
    assert everything == pytest.approx(outline_probability(inside))


def test_ground_that_was_not_mapped_is_not_scored() -> None:
    observed = np.zeros((10, 10))
    observed[:, :5] = 1.0
    scored = np.zeros((10, 10), dtype=bool)
    scored[:, :8] = True
    forecast = observed.copy()
    forecast[:, 8:] = 1.0
    assert footprint_score_km2(forecast, observed, 100.0) == pytest.approx(0.2)
    assert footprint_score_km2(forecast, observed, 100.0, scored) == 0.0
    forecast[:, 7] = 1.0  # one wrong column on the mapped ground still costs its area
    assert footprint_score_km2(forecast, observed, 100.0, scored) == pytest.approx(0.1)


def test_paired_points() -> None:
    assert paired_point_score(np.ones(4), np.zeros(4)) == 0.0
    assert paired_point_score(np.full(4, 0.5), np.full(4, 0.5)) == 0.25
    assert paired_point_score(np.zeros(4), np.zeros(4)) == 0.5
    left, right = trimline_pairs(np.array([[0.0, 0.0], [1000.0, 0.0]]), 100.0, 40.0)
    assert left.shape == (10, 2)
    assert left[:, 1] == pytest.approx(np.full(10, 40.0))
    assert right[:, 1] == pytest.approx(np.full(10, -40.0))


def test_depth_score_matches_brute_force() -> None:
    rng = np.random.default_rng(3)
    weights = np.array([0.5, 0.3, 0.2])
    depths = rng.uniform(1.0, 9.0, (3, 4, 5))
    observed = rng.uniform(1.0, 9.0, (4, 5))
    got = depth_crps_m(
        [(float(w), d) for w, d in zip(weights, depths, strict=True)],
        observed,
        error_m=1.0,
        error_share=0.2,
        sigma_ln=0.0,
        blur_points=1,
        observed_points=1,
    )
    near = np.einsum("i,ijk->jk", weights, np.abs(depths - observed))
    apart = np.einsum("i,l,iljk->jk", weights, weights, np.abs(depths[:, None] - depths[None]))
    assert got == pytest.approx(float(np.mean(near - 0.5 * apart)))


def test_the_depth_score_does_not_depend_on_how_it_is_cut_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rng = np.random.default_rng(4)
    members = [(w, rng.uniform(0.0, 9.0, (5, 7))) for w in (0.5, 0.3, 0.2)]
    observed = rng.uniform(0.0, 9.0, (5, 7))
    settings: dict[str, Any] = {"error_m": 1.0, "error_share": 0.2, "sigma_ln": 0.35}
    whole = depth_crps_m(members, observed, **settings)
    monkeypatch.setattr("serac.benchmark.scoring._DEPTH_BLOCK", 3)
    assert depth_crps_m(members, observed, **settings) == pytest.approx(whole)
    # naming the cells makes several forecasts comparable
    some = np.zeros((5, 7), dtype=bool)
    some[1, 2] = some[3, 4] = True
    row = np.arange(5)[:, None]
    parts = [depth_crps_m(members, observed, cells=some & (row == k), **settings) for k in (1, 3)]
    assert depth_crps_m(members, observed, cells=some, **settings) == pytest.approx(np.mean(parts))
