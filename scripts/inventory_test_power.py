"""How often would the inventory test give each verdict? Made-up scores, real site layout.

SYNTHETIC scores only: no factor value enters. The power table in
`reports/inventory/PREREGISTRATION.md` comes from this script. `LAYOUT` was counted from the event
dates and headscarp positions of the Alaska inventory (doi 10.5066/P97JTGDH, CC0): events within
300 m joined into sites, sites placed in 10 km squares.

Each site gets a normal score shifted so that the mean share of ground below it is the stated A,
with a common part shared by all sites in a square. Intervals leave out one square at a time.
Run: `python scripts/inventory_test_power.py` (a few seconds on one core).
"""

from __future__ import annotations

import sys

import numpy as np
from numpy.typing import NDArray
from scipy.stats import norm
from scipy.stats import t as student_t

Array = NDArray[np.float64]

# (sites in the square, sites holding an event from 2016 or later); 128 and 25 in all.
LAYOUT = (
    *((1, 0),) * 6,
    *((1, 1),) * 2,
    *((2, 0),) * 4,
    *((2, 1),) * 2,
    *((4, 0),) * 2,
    *((6, 2), (7, 1), (8, 2), (9, 2), (10, 2), (12, 2), (14, 3), (15, 5), (19, 2)),
)
REPEATS = 4000
SEED = 20261224
USEFUL = 0.60
CHANCE = 0.50
# How far A moves between the central recording setting and the extremes of the nine;
# from `scripts/inventory_recording_check.py`.
DOWN, UP = 0.06, 0.05


def squares() -> tuple[NDArray[np.int64], NDArray[np.bool_]]:
    square = np.repeat(np.arange(len(LAYOUT)), [n for n, _ in LAYOUT])
    late = np.concatenate([np.arange(n) < k for n, k in LAYOUT])
    return square, late


def jackknife(total: Array, count: Array) -> tuple[Array, Array]:
    """Mean and one-sided 95 percent margin, leaving out one square at a time."""
    k = len(count)
    mean = total.sum(axis=1) / count.sum()
    left = (total.sum(axis=1, keepdims=True) - total) / (count.sum() - count)
    var = (k - 1) / k * ((left - left.mean(axis=1, keepdims=True)) ** 2).sum(axis=1)
    return mean, student_t.ppf(0.95, k - 1) * np.sqrt(var)


def by_square(score: Array, square: NDArray[np.int64]) -> tuple[Array, Array]:
    names = np.unique(square)
    total = np.stack([score[:, square == s].sum(axis=1) for s in names], axis=1)
    return total, np.array([(square == s).sum() for s in names], dtype=float)


def verdicts(score: Array, square: NDArray[np.int64]) -> dict[str, NDArray[np.bool_]]:
    total, count = by_square(score, square)
    mean, margin = jackknife(total, count)
    supported = (mean >= USEFUL) & (mean - margin - DOWN > CHANCE)
    for j in range(len(count)):
        m, g = jackknife(np.delete(total, j, axis=1), np.delete(count, j))
        supported &= (m >= USEFUL) & (m - g - DOWN > CHANCE)
    return {
        "bound": mean - margin > CHANCE,
        "supported": supported,
        "contradicted": mean + margin + UP < USEFUL,
    }


def draw(
    rng: np.random.Generator, true_a: float, square: NDArray[np.int64], shared: float
) -> Array:
    common = rng.standard_normal((REPEATS, square.max() + 1))[:, square]
    own = rng.standard_normal((REPEATS, len(square)))
    z = shared**0.5 * common + (1 - shared) ** 0.5 * own
    return np.asarray(norm.cdf(2**0.5 * norm.ppf(true_a) + z))


def challenger(rng: np.random.Generator, sites: int, gain: float, corr: float) -> float:
    """Chance that a method beats ONE simple order (A 0.70) by 0.05 with its bound above zero."""
    square = np.arange(sites) // 3
    shift = [2**0.5 * norm.ppf(a) for a in (0.70, 0.70 + gain)]

    def pair(shape: tuple[int, int]) -> tuple[Array, Array]:
        a, b = rng.standard_normal(shape), rng.standard_normal(shape)
        return a, corr * a + (1 - corr**2) ** 0.5 * b

    c0, c1 = pair((REPEATS, square.max() + 1))
    e0, e1 = pair((REPEATS, sites))
    simple = norm.cdf(shift[0] + 0.3**0.5 * c0[:, square] + 0.7**0.5 * e0)
    method = norm.cdf(shift[1] + 0.3**0.5 * c1[:, square] + 0.7**0.5 * e1)
    mean, margin = jackknife(*by_square(method - simple, square))
    return float(((mean >= 0.05) & (mean - margin > 0)).mean())


def main() -> None:
    out = sys.stdout.write
    rng = np.random.default_rng(SEED)
    square, late = squares()
    out(f"wide {len(square)} sites, strict {late.sum()} sites, {len(set(square[late]))} squares\n")
    out("shared  true A | strict: bound supp contra | wide: supp contra | both: order\n")
    for shared in (0.3, 0.5):
        for true_a in (0.50, 0.55, 0.60, 0.65, 0.70, 0.75):
            score = draw(rng, true_a, square, shared)
            strict = verdicts(score[:, late], square[late])
            wide = verdicts(score, square)
            order = strict["supported"] & ~wide["contradicted"]
            row = (
                strict["bound"],
                strict["supported"],
                strict["contradicted"],
                wide["supported"],
                wide["contradicted"],
                order,
            )
            out(f"{shared}  {true_a:.2f} | " + " ".join(f"{v.mean():.2f}" for v in row) + "\n")
    out("challenger against one simple order: sites, true gain, correlation 0.5 and 0.8\n")
    for sites in (24, 60, 90):
        for gain in (0.05, 0.10):
            pair = [challenger(rng, sites, gain, corr) for corr in (0.5, 0.8)]
            out(f"{sites} {gain:.2f} {pair[0]:.2f} {pair[1]:.2f}\n")


if __name__ == "__main__":
    main()
