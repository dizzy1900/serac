"""Baselines B1 to B5: a ruler, two scaling laws and an average speed. None runs a simulation.

B2, B4 and B5 learn from the benchmark's own sites and are always called with the held-out site
already removed. B6, the model without learning, is `inference.flat_weights`.

A baseline is given the same knowledge of the release as the model: its volume is averaged over
the published uncertainty (tier A), not taken as exact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy import stats
from scipy.special import ndtri

from serac.benchmark.packs import Release
from serac.benchmark.profile import (
    FlowPath,
    TracedPath,
    energy_line_stop,
    fill_down_path,
    sliding_block_arrival_s,
)
from serac.benchmark.scoring import Forecast

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

LUCAS_EXPONENT = -0.0774
"""tan(alpha) = V^-0.0774, V in m3: Lucas et al. 2014 as quoted by Kang et al. 2026."""
PLANIMETRIC_COEFFICIENT = 20.0
CROSS_SECTION_COEFFICIENT = 0.2
"""Griswold and Iverson 2008, rock avalanches: B = 20 V^(2/3), A = 0.2 V^(2/3)."""

VOLUME_POINTS = 11
QUANTILE_POINTS = 201


def volume_quantiles(release: Release, points: int = VOLUME_POINTS) -> F64:
    """Equally likely volumes under tier A."""
    p = (np.arange(points) + 0.5) / points
    v = release.volume_m3
    if release.volume_is_normal:
        out: F64 = v.middle + 0.5 * (v.high - v.low) * ndtri(p)
        return out
    return np.asarray(v.low + (v.high - v.low) * p, dtype=np.float64)


# -- reach -----------------------------------------------------------------------------------------


def lucas_tangent(volume_m3: float) -> float:
    return float(volume_m3**LUCAS_EXPONENT)


def b1_reach_km(path: FlowPath, volume_m3: float) -> tuple[float, bool]:
    """B1: where the published law's energy line stops, and whether it ran off the path."""
    stop = energy_line_stop(path, lucas_tangent(volume_m3))
    return stop.chainage_m / 1000.0, stop.beyond_path


@dataclass(frozen=True)
class LogLogFit:
    """ln(H/L) against ln(V) by least squares, with its predictive distribution."""

    slope: float
    intercept: float
    residual_sd: float
    mean_x: float
    sxx: float
    n: int

    @classmethod
    def fit(cls, volumes_m3: F64, tangents: F64) -> LogLogFit:
        x, y = np.log(volumes_m3), np.log(tangents)
        n = x.size
        if n < 3:
            raise ValueError("a line and its scatter need at least three sites")
        mean_x = float(x.mean())
        sxx = float(np.sum((x - mean_x) ** 2))
        slope = float(np.sum((x - mean_x) * (y - y.mean())) / sxx)
        intercept = float(y.mean() - slope * mean_x)
        residual = y - intercept - slope * x
        return cls(
            slope, intercept, math.sqrt(float(residual @ residual) / (n - 2)), mean_x, sxx, n
        )

    def tangent_quantiles(self, volume_m3: float, points: int = QUANTILE_POINTS) -> F64:
        """Equally likely H/L for a new site: Student-t with n - 2 degrees of freedom."""
        x = math.log(volume_m3)
        spread = self.residual_sd * math.sqrt(1 + 1 / self.n + (x - self.mean_x) ** 2 / self.sxx)
        t = stats.t.ppf((np.arange(points) + 0.5) / points, self.n - 2)
        out: F64 = np.exp(self.intercept + self.slope * x + spread * t)
        return out

    def tangents(self, release: Release) -> F64:
        """The same, averaged over the release volume."""
        return np.concatenate([self.tangent_quantiles(float(v)) for v in volume_quantiles(release)])


@dataclass(frozen=True)
class ReachForecast:
    forecast: Forecast
    beyond_path_share: float
    """Share of the forecast that ran off the end of the known path and is counted there."""


def b2_reach_km(path: FlowPath, release: Release, fit: LogLogFit) -> ReachForecast:
    stops = [energy_line_stop(path, float(t)) for t in fit.tangents(release)]
    return ReachForecast(
        Forecast.of(np.array([stop.chainage_m / 1000.0 for stop in stops])),
        float(np.mean([stop.beyond_path for stop in stops])),
    )


# -- arrival ---------------------------------------------------------------------------------------


def b4_arrival_s(path: FlowPath, release: Release, fit: LogLogFit, chainage_m: float) -> Forecast:
    """B4: a block sliding on B2's energy lines; lines that stop short never arrive."""
    return Forecast.of(
        np.array(
            [sliding_block_arrival_s(path, float(t), chainage_m) for t in fit.tangents(release)]
        )
    )


def b5_arrival_s(speeds_m_s: F64, chainage_m: float, points: int = QUANTILE_POINTS) -> Forecast:
    """B5: the other sites' mean front speeds, Student-t in ln speed."""
    y = np.log(speeds_m_s)
    n = y.size
    if n < 2:
        raise ValueError("a mean and its scatter need at least two sites")
    spread = float(y.std(ddof=1)) * math.sqrt(1 + 1 / n)
    t = stats.t.ppf((np.arange(points) + 0.5) / points, n - 1)
    return Forecast.of(chainage_m / np.exp(float(y.mean()) + spread * t))


# -- area ------------------------------------------------------------------------------------------


def b3_planimetric_m2(volume_m3: float) -> float:
    return float(PLANIMETRIC_COEFFICIENT * volume_m3 ** (2.0 / 3.0))


def b3_cross_section_m2(volume_m3: float) -> float:
    return float(CROSS_SECTION_COEFFICIENT * volume_m3 ** (2.0 / 3.0))


def b3_footprint(dem: F64, traced: TracedPath, cell_m: float, volume_m3: float) -> BOOL:
    """B3: the published cross-section filled down the path until the published area is used."""
    return fill_down_path(
        dem,
        traced,
        cell_m,
        cross_section_m2=b3_cross_section_m2(volume_m3),
        planimetric_m2=b3_planimetric_m2(volume_m3),
    )
