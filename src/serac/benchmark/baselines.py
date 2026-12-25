"""Baselines B1 to B5 and B7: a ruler, scaling laws, an average speed. None runs a simulation.

B2, B4, B5 and B7 learn from the benchmark's own sites and are always called with the held-out
site already removed; so does the spread of B1. B6, the model without learning, is
`inference.flat_weights`.

B1 and B3 state one number each, and one number loses to any forecast that is merely vaguer about
it. Each is therefore scored a second time, as B1s and B3s, with the scatter of its law and the
same blur the model gets (AMENDMENTS.md, A13). The model has to beat both.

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
    fill_order,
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
PLANIMETRIC_SD_LOG10 = 0.45
PLANIMETRIC_DOF = 141
"""Their standard error of log10 B about the 2/3 law, and its degrees of freedom (table 4)."""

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


def lucas_scatter(volumes_m3: F64, tangents: F64) -> float:
    """Root-mean-square of ln(H/L) about the published law. No centre is fitted.

    The source gives no scatter, so it is measured on the other sites of the benchmark.
    """
    law = np.array([lucas_tangent(float(v)) for v in volumes_m3])
    return float(np.sqrt(np.mean(np.log(tangents / law) ** 2)))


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


def _reach(path: FlowPath, tangents: F64, sigma_ln: float) -> ReachForecast:
    stops = [energy_line_stop(path, float(t)) for t in tangents]
    return ReachForecast(
        Forecast.of(np.array([stop.chainage_m / 1000.0 for stop in stops]), None, sigma_ln),
        float(np.mean([stop.beyond_path for stop in stops])),
    )


def b1_reach_km(path: FlowPath, release: Release) -> ReachForecast:
    """B1: where the published law's energy line stops, for the published volume."""
    return _reach(path, np.array([lucas_tangent(release.volume_m3.middle)]), 0.0)


def b1s_reach_km(
    path: FlowPath, release: Release, scatter: float, sites: int, sigma_ln: float
) -> ReachForecast:
    """B1 with a spread: the scatter `sites` others show about the law, Student-t, and a blur."""
    t = stats.t.ppf((np.arange(QUANTILE_POINTS) + 0.5) / QUANTILE_POINTS, sites)
    tangents = [lucas_tangent(float(v)) * np.exp(scatter * t) for v in volume_quantiles(release)]
    return _reach(path, np.concatenate(tangents), sigma_ln)


def b2_reach_km(path: FlowPath, release: Release, fit: LogLogFit) -> ReachForecast:
    return _reach(path, fit.tangents(release), 0.0)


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


def b3_planimetric_quantiles_m2(release: Release, points: int = QUANTILE_POINTS) -> F64:
    """Equally likely areas: the law with its published scatter, over the release volume."""
    t = stats.t.ppf((np.arange(points) + 0.5) / points, PLANIMETRIC_DOF)
    factor = 10.0 ** (PLANIMETRIC_SD_LOG10 * t)
    areas = [b3_planimetric_m2(float(v)) * factor for v in volume_quantiles(release)]
    return np.sort(np.concatenate(areas))


@dataclass(frozen=True)
class AreaFilling:
    """B3 and B3s on one event's ground: the published cross-section filled down the path."""

    order_m2: F64
    """`profile.fill_order`, with the cross-section of the published volume."""
    planimetric_m2: F64
    """Equally likely total areas, ascending."""
    central_m2: float
    """The one area the law gives for the published volume."""
    cell_m: float

    @classmethod
    def on(cls, dem: F64, traced: TracedPath, cell_m: float, release: Release) -> AreaFilling:
        section = b3_cross_section_m2(release.volume_m3.middle)
        return cls(
            fill_order(dem, traced, cell_m, cross_section_m2=section),
            b3_planimetric_quantiles_m2(release),
            b3_planimetric_m2(release.volume_m3.middle),
            cell_m,
        )

    def b3_covered(self) -> BOOL:
        covered: BOOL = self.order_m2 < self.central_m2
        return covered

    def b3_area_km2(self, where: BOOL) -> Forecast:
        return Forecast.of(np.array([(self.b3_covered() & where).sum() * self.cell_m**2 / 1e6]))

    def b3s_probability(self) -> F64:
        """Chance that each cell is covered."""
        covered = np.searchsorted(self.planimetric_m2, self.order_m2, side="right")
        out: F64 = 1.0 - covered / self.planimetric_m2.size
        return out

    def b3s_area_km2(self, where: BOOL, sigma_ln: float) -> Forecast:
        """Area covered inside `where`."""
        order = np.sort(self.order_m2[where])
        cells = np.searchsorted(order, self.planimetric_m2, side="left")
        return Forecast.of(cells.astype(np.float64) * self.cell_m**2 / 1e6, None, sigma_ln)


def b7_area_km2(release: Release, coefficients: F64) -> Forecast:
    """B7: `c V^(2/3)`, with ln c and its scatter from the other sites, Student-t.

    `coefficients` are area over V^(2/3) at sites other than this one, in m2 and m3. What is
    predicted is the area asked for, whichever kind it is: fan, deposit on land or footprint.
    """
    y = np.log(coefficients)
    n = y.size
    if n < 2:
        raise ValueError("a mean and its scatter need at least two sites")
    spread = float(y.std(ddof=1)) * math.sqrt(1 + 1 / n)
    t = stats.t.ppf((np.arange(QUANTILE_POINTS) + 0.5) / QUANTILE_POINTS, n - 1)
    c = np.exp(float(y.mean()) + spread * t)
    volumes = volume_quantiles(release)
    return Forecast.of(np.concatenate([c * v ** (2.0 / 3.0) for v in volumes]) / 1e6)
