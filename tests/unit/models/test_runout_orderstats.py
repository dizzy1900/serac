"""The two exact rules behind every number a v2 forecast publishes."""

from __future__ import annotations

import numpy as np
import pytest

from serac.models.runout.orderstats import (
    binomial_upper_tail,
    clopper_pearson,
    miss_limit,
    order_bounds,
    tail_rank,
)


@pytest.mark.parametrize(
    ("known", "failed", "rank"),
    [(18, 0, 0), (19, 0, 1), (38, 0, 1), (39, 0, 2), (100, 0, 5), (400, 0, 20), (18, 1, 1)],
)
def test_tail_rank(known: int, failed: int, rank: int) -> None:
    assert tail_rank(known, failed) == rank


def test_bounds_are_members_and_count_from_both_ends() -> None:
    values = np.random.default_rng(0).permutation(np.arange(1.0, 101.0))
    bounds = order_bounds(values)
    assert bounds is not None
    assert (bounds.low, bounds.best, bounds.high) == (5.0, 50.0, 96.0)
    assert (values < bounds.low).sum() == (values > bounds.high).sum() == bounds.rank - 1


def test_failed_members_push_each_bound_outwards_and_then_remove_it() -> None:
    values = np.arange(1.0, 101.0)
    two = order_bounds(values, failed=2)
    assert two is not None and (two.low, two.high) == (3.0, 98.0)
    many = order_bounds(values, failed=6)
    assert many is not None and many.low is None and many.high is None


def test_too_few_outcomes_give_the_envelope_and_say_what_it_is_worth() -> None:
    bounds = order_bounds(np.array([4.0, 2.0, 9.0]))
    assert bounds is not None
    assert (bounds.low, bounds.best, bounds.high) == (2.0, None, 9.0)
    assert bounds.miss_probability == pytest.approx(0.25)
    assert not bounds.supports_tail
    one_failed = order_bounds(np.array([4.0, 2.0, 9.0]), failed=1)
    assert one_failed is not None and one_failed.low is None


def test_no_outcomes_give_no_bounds_and_nan_is_refused() -> None:
    assert order_bounds(np.array([])) is None
    with pytest.raises(ValueError, match="failed member"):
        order_bounds(np.array([1.0, np.nan]))


def test_binomial_tail_by_hand() -> None:
    assert binomial_upper_tail(2, 3, 0.5) == pytest.approx(0.5)
    assert binomial_upper_tail(3, 3, 0.2) == pytest.approx(0.008)


@pytest.mark.parametrize(
    ("count", "n", "low", "high"),
    [
        # Closed forms: 1 - 0.025^(1/n) at zero, and its mirror image.
        (0, 10, 0.0, 1 - 0.025 ** (1 / 10)),
        (10, 10, 0.025 ** (1 / 10), 1.0),
        # Standard published values for 5 of 10.
        (5, 10, 0.18709, 0.81291),
    ],
)
def test_clopper_pearson_against_known_values(count: int, n: int, low: float, high: float) -> None:
    assert clopper_pearson(count, n) == pytest.approx((low, high), abs=1e-5)


@pytest.mark.parametrize(
    ("known", "rank", "limit"),
    [(19, 1, 0.146), (39, 2, 0.116), (100, 5, 0.089), (130, 6, 0.079), (200, 10, 0.077),
     (400, 20, 0.069)],
)  # fmt: skip
def test_miss_limit_reproduces_the_preregistered_table(known: int, rank: int, limit: float) -> None:
    assert miss_limit(known, rank) == pytest.approx(limit, abs=6e-4)


def test_each_bound_is_missed_as_often_as_stated_and_no_more() -> None:
    """2,000 replicate ensembles of 59, each scored by one fresh draw from the same law."""
    rng = np.random.default_rng(7)
    below = above = 0
    n = 2000
    for _ in range(n):
        draws = rng.lognormal(size=60)
        bounds = order_bounds(draws[:59])
        assert bounds is not None and bounds.low is not None and bounds.high is not None
        below += draws[59] < bounds.low
        above += draws[59] > bounds.high
    # stated 3/60 = 5 %; four standard errors is 1.9 %
    assert below / n == pytest.approx(0.05, abs=0.02)
    assert above / n == pytest.approx(0.05, abs=0.02)
