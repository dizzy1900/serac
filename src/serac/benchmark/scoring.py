"""The scores of section 8.

A forecast of one number is a weighted set of members, each blurred by a log-normal error. A
member that never arrives is infinity and one that never moves is zero; neither needs special
treatment, because the score only asks how much probability lies below each threshold.

The threshold window runs from 0.2 to 5 times the observation. If it moved with every value an
uncertain observation might take, a forecaster could gain by shifting probability to where the
window would be, and the score would no longer be proper. It is therefore fixed once per
endpoint, on the geometric middle of the observed interval (AMENDMENTS.md, C3).
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtr

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

WINDOW = (0.2, 5.0)
GRID_POINTS = 2001


@dataclass(frozen=True)
class Forecast:
    """Weighted members of one positive quantity, with a log-normal blur `sigma_ln`."""

    values: F64
    weights: F64
    sigma_ln: float

    def __post_init__(self) -> None:
        if self.values.ndim != 1 or self.values.shape != self.weights.shape:
            raise ValueError("values and weights must be matching one-dimensional arrays")
        if np.isnan(self.values).any() or (self.values < 0).any():
            raise ValueError("members must be zero, positive or infinite, never missing")
        if (self.weights < 0).any() or not math.isclose(float(self.weights.sum()), 1.0):
            raise ValueError("weights must be non-negative and sum to one")
        if self.sigma_ln < 0:
            raise ValueError("sigma_ln must not be negative")

    @classmethod
    def of(cls, values: F64, weights: F64 | None = None, sigma_ln: float = 0.0) -> Forecast:
        """Build from unnormalised weights; no weights means equal ones."""
        v = np.asarray(values, dtype=np.float64)
        w = np.ones_like(v) if weights is None else np.asarray(weights, dtype=np.float64)
        total = float(w.sum())
        if not total > 0:
            raise ValueError("no member carries any weight")
        return cls(v, w / total, sigma_ln)

    def cdf(self, thresholds: F64) -> F64:
        """Probability of a value at or below each threshold."""
        t = np.atleast_1d(np.asarray(thresholds, dtype=np.float64))
        if self.sigma_ln == 0.0:
            order = np.argsort(self.values)
            cumulative = np.concatenate([[0.0], np.cumsum(self.weights[order])])
            step: F64 = cumulative[np.searchsorted(self.values[order], t, side="right")]
            return step
        with np.errstate(divide="ignore"):
            z = (np.log(t)[:, None] - np.log(self.values)[None, :]) / self.sigma_ln
        out: F64 = ndtr(z) @ self.weights
        return out

    def quantile(self, p: float) -> float:
        """The value below which a share `p` lies; infinity if that much never happens."""
        finite = self.values[np.isfinite(self.values) & (self.values > 0) & (self.weights > 0)]
        if float(self.weights[self.values == 0].sum()) >= p:
            return 0.0
        if finite.size == 0:
            return math.inf
        if self.sigma_ln == 0.0:
            order = np.argsort(self.values)
            k = int(np.searchsorted(np.cumsum(self.weights[order]), p - 1e-12))
            return float(self.values[order][min(k, order.size - 1)])
        low = math.log(float(finite.min())) - 8 * self.sigma_ln
        high = math.log(float(finite.max())) + 8 * self.sigma_ln
        if float(self.cdf(np.array([math.exp(high)]))[0]) < p:
            return math.inf
        for _ in range(80):
            middle = 0.5 * (low + high)
            if float(self.cdf(np.array([math.exp(middle)]))[0]) < p:
                low = middle
            else:
                high = middle
        return math.exp(high)


def windowed_crps(forecast: Forecast, observed: F64, centre: float) -> float:
    """Ranked probability score in ln units, over the window, averaged over `observed`.

    `observed` holds equally likely values of the quantity. For a point forecast inside the
    window it reduces to the mean absolute log error.
    """
    obs = np.log(np.asarray(observed, dtype=np.float64))
    lo, hi = math.log(WINDOW[0] * centre), math.log(WINDOW[1] * centre)
    # Every place the integrand can jump is a grid point, so the trapezium rule is applied only
    # to smooth pieces; the value just after a jump is used on the interval that follows it.
    with np.errstate(divide="ignore"):
        jumps = np.log(forecast.values) if forecast.sigma_ln == 0.0 else np.empty(0)
    knots = np.concatenate([np.linspace(lo, hi, GRID_POINTS), obs, jumps])
    knots = np.unique(knots[(knots >= lo) & (knots <= hi)])
    width = np.diff(knots)
    middle = 0.5 * (knots[1:] + knots[:-1])
    f = forecast.cdf(np.exp(middle))
    below = np.searchsorted(np.sort(obs), middle, side="right") / obs.size
    # mean over y of (F - 1{y <= t})^2 = F^2 - 2 F P(y <= t) + P(y <= t)
    return float(np.sum(width * (f * f - 2.0 * f * below + below)))


def interval_probability(forecast: Forecast, low: float, high: float) -> float:
    """Probability the forecast gives to the closed observed interval."""
    if forecast.sigma_ln == 0.0:
        inside = (forecast.values >= low) & (forecast.values <= high)
        return float(forecast.weights[inside].sum())
    below, above = forecast.cdf(np.array([low, high]))
    return float(above - below)


def exceedance_score(forecast: Forecast, bound: float) -> float:
    """Brier score for "the truth is above `bound`", when that is all that is known."""
    return float(forecast.cdf(np.array([bound]))[0]) ** 2


def is_miss(forecast: Forecast, low: float, high: float, central: float = 0.9) -> bool:
    """True when the whole observed interval lies outside the forecast's central interval."""
    tail = 0.5 * (1.0 - central)
    return high < forecast.quantile(tail) or low > forecast.quantile(1.0 - tail)


def skill(score: float, baseline: float) -> float:
    """One minus the ratio; a perfect baseline leaves nothing to win."""
    if baseline <= 0.0:
        return 0.0 if score <= 0.0 else -math.inf
    return 1.0 - score / baseline


# -- maps ------------------------------------------------------------------------------------------


def outline_probability(inside: BOOL, ramp_cells: float = 2.0, scored: BOOL | None = None) -> F64:
    """Probability each cell was hit, given a mapped outline good to `ramp_cells`.

    One well inside, zero well outside, and linear in distance across the boundary, where it is
    one half. Distance runs from a cell's centre to the boundary, half a cell from the nearest.

    `scored` marks the ground that was mapped. Beyond it nothing is known, so an outline cut off at
    its limit has no boundary there and does not fade. Values outside it mean nothing.
    """
    from scipy.ndimage import distance_transform_edt

    if not inside.any():
        return np.zeros(inside.shape)
    dry = ~inside if scored is None else ~inside & scored
    if not dry.any():
        return np.ones(inside.shape)
    signed = distance_transform_edt(~dry) - distance_transform_edt(~inside)
    signed = signed - 0.5 * np.sign(signed)
    ramp: F64 = np.clip(0.5 + signed / (2.0 * ramp_cells), 0.0, 1.0)
    return ramp


def footprint_score_km2(
    probability: F64, observed: F64, cell_m: float, scored: BOOL | None = None
) -> float:
    """Expected squared error of an inundation probability map, summed as an area.

    Only cells in `scored` are summed, if it is given.
    """
    error = observed * (1.0 - probability) ** 2 + (1.0 - observed) * probability**2
    return float(error.sum() if scored is None else error[scored].sum()) * cell_m**2 / 1e6


def paired_point_score(inside: F64, outside: F64) -> float:
    """Mean squared error at points just inside and just outside a trimline.

    A forecast of one half everywhere, which knows nothing, scores 0.25.
    """
    if inside.shape != outside.shape or inside.size == 0:
        raise ValueError("points come in pairs")
    return float(0.5 * (np.mean((1.0 - inside) ** 2) + np.mean(outside**2)))


def trimline_pairs(line_xy: F64, spacing_m: float, offset_m: float) -> tuple[F64, F64]:
    """Points either side of a line, every `spacing_m`; the caller decides which side is in."""
    step = np.hypot(np.diff(line_xy[:, 0]), np.diff(line_xy[:, 1]))
    keep = np.concatenate([[True], step > 0])
    xy, s = line_xy[keep], np.concatenate([[0.0], np.cumsum(step[step > 0])])
    if s[-1] <= 0:
        return np.empty((0, 2)), np.empty((0, 2))
    at = np.arange(0.5 * min(spacing_m, s[-1]), s[-1], spacing_m)
    here = np.stack([np.interp(at, s, xy[:, k]) for k in (0, 1)], axis=1)
    back = np.stack([np.interp(at - offset_m, s, xy[:, k]) for k in (0, 1)], axis=1)
    ahead = np.stack([np.interp(at + offset_m, s, xy[:, k]) for k in (0, 1)], axis=1)
    tangent = ahead - back
    length = np.maximum(np.hypot(tangent[:, 0], tangent[:, 1]), 1e-9)
    normal = np.stack([-tangent[:, 1], tangent[:, 0]], axis=1) / length[:, None]
    return here + offset_m * normal, here - offset_m * normal


def depth_crps_m(
    members: Iterator[tuple[float, F64]] | list[tuple[float, F64]],
    observed: F64,
    *,
    error_m: float,
    error_share: float,
    sigma_ln: float,
    wet_m: float = 0.5,
    blur_points: int = 5,
    observed_points: int = 5,
    cells: BOOL | None = None,
) -> float:
    """Mean ranked probability score of deposit thickness over observed or forecast deposit.

    Members arrive one at a time as (weight, thickness grid); only cells that some member or the
    survey puts under `wet_m` or more of debris are kept. `cells` names the cells instead, so that
    several forecasts can be scored on the same ground.
    """
    held = [(w, d) for w, d in members if w > 0]
    if not held:
        raise ValueError("no member carries any weight")
    where = observed >= wet_m
    for _, d in held:
        where = where | (d >= wet_m)
    if cells is not None:
        where = cells
    if not where.any():
        return 0.0
    w = np.array([weight for weight, _ in held])
    w = np.repeat(w / w.sum(), blur_points) / blur_points
    from scipy.special import ndtri

    blur = np.exp(sigma_ln * ndtri((np.arange(blur_points) + 0.5) / blur_points))
    depths = np.stack([d[where] for _, d in held])
    y_all = observed[where]
    total = 0.0
    for k in range(0, y_all.size, _DEPTH_BLOCK):
        block = slice(k, k + _DEPTH_BLOCK)
        x = np.repeat(depths[:, block], blur_points, axis=0) * np.tile(blur, len(held))[:, None]
        total += _depth_crps_sum(x, w, y_all[block], error_m, error_share, observed_points)
    return total / y_all.size


_DEPTH_BLOCK = 4096
"""Cells scored at a time. A few hundred members on a whole deposit do not fit in memory."""


def _depth_crps_sum(
    x: F64, w: F64, y: F64, error_m: float, error_share: float, observed_points: int
) -> float:
    """The score summed over cells: one row of `x` for each weighted thickness, one column each."""
    half = np.maximum(error_m, error_share * y)
    offsets = (np.arange(observed_points) + 0.5) / observed_points * 2.0 - 1.0
    ys = np.maximum(y[None, :] + offsets[:, None] * half[None, :], 0.0)
    order = np.argsort(x, axis=0)
    x = np.take_along_axis(x, order, axis=0)
    wx = w[order]
    # E|X - X'| from sorted members: 2 * sum w_i x_i (2 C_i - w_i - 1), C the running weight
    running = np.cumsum(wx, axis=0)
    spread = 2.0 * np.sum(wx * x * (2.0 * running - wx - 1.0), axis=0)
    error = np.zeros(y.size)
    for value in ys:
        error += np.sum(wx * np.abs(x - value), axis=0)
    return float(np.sum(error / observed_points - 0.5 * spread))
