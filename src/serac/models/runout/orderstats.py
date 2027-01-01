"""Order-statistic bounds and exact binomial limits, in plain numpy.

Everything a v2 forecast publishes is one of two things: the k-th smallest or largest output of an
actual member, or an exact binomial limit on a share. Both hold at any sample size and assume only
that members are independent draws from the prior (`reports/runout_v2/PREREGISTRATION.md`, 3.1).

* Among `r` outcomes and one new draw, every rank is equally likely, so the new draw falls below
  the k-th smallest with probability at most `k / (r + 1)`.
* A member that failed has an unknown outcome. It is counted against each bound: as if it had come
  before every other member for the lower bound, and after every other for the upper.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]

MEMBERS_PER_TAIL_RANK = 20
"""One rank per 20 members is the 5 % tail. Kept as an integer so the rank never depends on how
0.05 rounds."""

MIN_ARRIVED_FOR_TAIL = MEMBERS_PER_TAIL_RANK - 1
"""19 outcomes: the fewest from which any 5 % bound follows."""

REACH_CONFIDENCE = 0.95


@dataclass(frozen=True)
class OrderBounds:
    """The two bounds of one outcome in one population, and how they came about."""

    low: float | None
    """None when failed members could occupy every rank up to the bound."""
    best: float | None
    """The median member. None below `MIN_ARRIVED_FOR_TAIL` outcomes."""
    high: float | None
    known: int
    failed: int
    rank: int
    """`k`: 0 when there are too few outcomes for a 5 % bound."""
    miss_probability: float
    """The most a new draw from the same population misses each bound with."""

    @property
    def supports_tail(self) -> bool:
        return self.rank >= 1 and self.known >= MIN_ARRIVED_FOR_TAIL


def tail_rank(known: int, failed: int = 0) -> int:
    """`floor(0.05 (r + f + 1))`."""
    return (known + failed + 1) // MEMBERS_PER_TAIL_RANK


def order_bounds(values: F64, failed: int = 0) -> OrderBounds | None:
    """Bounds and median of `values`, with `failed` further members whose value is unknown.

    None without any value. With fewer than 19, the bounds are the smallest and the largest and
    `miss_probability` says what those are worth.
    """
    ordered = np.sort(np.asarray(values, dtype=np.float64).ravel())
    if np.isnan(ordered).any():
        raise ValueError("an unknown outcome is a failed member, not a NaN among the values")
    if failed < 0:
        raise ValueError(f"failed members cannot be {failed}")
    r = int(ordered.size)
    if r == 0:
        return None
    rank = tail_rank(r, failed)
    used = max(rank, 1)
    position = used - failed
    return OrderBounds(
        low=float(ordered[position - 1]) if position >= 1 else None,
        best=float(ordered[(r - 1) // 2]) if r >= MIN_ARRIVED_FOR_TAIL else None,
        high=float(ordered[r - position]) if position >= 1 else None,
        known=r,
        failed=failed,
        rank=rank,
        miss_probability=used / (r + failed + 1),
    )


def binomial_upper_tail(k: int, n: int, p: float) -> float:
    """`P(X >= k)` for `X ~ Binomial(n, p)`, summed exactly in log space."""
    if k <= 0:
        return 1.0
    if k > n or p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    i = np.arange(k, n + 1, dtype=np.float64)
    log_factorial = np.concatenate([[0.0], np.cumsum(np.log(np.arange(1, n + 1)))])
    j = i.astype(np.int64)
    log_term = (
        log_factorial[n]
        - log_factorial[j]
        - log_factorial[n - j]
        + i * math.log(p)
        + (n - i) * math.log1p(-p)
    )
    return min(1.0, float(np.exp(log_term).sum()))


def _solve(increasing: Callable[[float], float], target: float) -> float:
    """The `p` in [0, 1] at which an increasing function of `p` reaches `target`."""
    low, high = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (low + high)
        if increasing(mid) < target:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


@functools.lru_cache(maxsize=8192)
def clopper_pearson(
    count: int, n: int, *, confidence: float = REACH_CONFIDENCE
) -> tuple[float, float]:
    """The exact two-sided interval for a binomial share (Clopper and Pearson 1934)."""
    if n < 1 or not 0 <= count <= n:
        raise ValueError(f"{count} of {n} is not a share")
    tail = 0.5 * (1.0 - confidence)
    low = 0.0 if count == 0 else _solve(lambda p: binomial_upper_tail(count, n, p), tail)
    high = 1.0 if count == n else _solve(lambda p: binomial_upper_tail(count + 1, n, p), 1.0 - tail)
    return low, high


def miss_limit(known: int, rank: int, *, confidence: float = 0.95) -> float:
    """The miss probability that `confidence` of repeated ensembles stay under.

    The true miss probability of a rank-`k` bound from `r` outcomes is Beta(k, r + 1 - k), whose
    distribution function at `x` is `P(Binomial(r, x) >= k)`.
    """
    if not 1 <= rank <= known:
        raise ValueError(f"rank {rank} of {known} is not an order statistic")
    return _solve(lambda x: binomial_upper_tail(rank, known, x), confidence)


ACCEPTANCE = 0.99
"""Share of repetitions a correct library passes a check against fresh members with."""


def _region(probability: list[float], first: int, acceptance: float) -> tuple[int, int]:
    """The equal-tailed region of a discrete law listed from `first` upwards."""
    tail = 0.5 * (1.0 - acceptance)
    total = np.cumsum(probability)
    low = int(np.argmax(total > tail))
    high = int(np.argmax(total >= 1.0 - tail)) if total[-1] >= 1.0 - tail else len(total) - 1
    return first + low, first + high


def miss_region(
    known: int, rank: int, fresh: int, *, acceptance: float = ACCEPTANCE
) -> tuple[int, int]:
    """How many of `fresh` new outcomes may miss a rank-`rank` bound taken from `known` others.

    The miss probability is Beta(k, r + 1 - k), so the count is Beta-binomial.
    """
    if not 1 <= rank <= known or fresh < 0:
        raise ValueError(f"rank {rank} of {known} against {fresh} is not a comparison")
    a, b = rank, known + 1 - rank

    def log_beta(x: float, y: float) -> float:
        return math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)

    law = [
        math.exp(
            math.lgamma(fresh + 1)
            - math.lgamma(x + 1)
            - math.lgamma(fresh - x + 1)
            + log_beta(x + a, fresh - x + b)
            - log_beta(a, b)
        )
        for x in range(fresh + 1)
    ]
    return _region(law, 0, acceptance)


def arrival_region(
    arrived: int, of: int, fresh_arrived: int, fresh: int, *, acceptance: float = ACCEPTANCE
) -> tuple[int, int]:
    """How many of `fresh` new members may arrive, given how many arrive in both sets together."""
    together, everyone = arrived + fresh_arrived, of + fresh
    first, last = max(0, together - of), min(fresh, together)
    law = [
        math.comb(fresh, x) * math.comb(of, together - x) / math.comb(everyone, together)
        for x in range(first, last + 1)
    ]
    return _region(law, first, acceptance)
