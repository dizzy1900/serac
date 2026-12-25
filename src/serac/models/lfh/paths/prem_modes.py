"""Phase velocity of PREM's fundamental Love and Rayleigh waves, solved rather than quoted.

GDM52 gives each path as a difference from "PREM", and the synthetics here are also "PREM", but they
are not the same model: GDM52's has a 3 km ocean, Syngine's has rock there. At 25 s that alone
changes Love waves by 3 %. This module solves the radial equations of the anisotropic, attenuating
PREM of Dziewonski & Anderson (1981, doi:10.1016/0031-9201(81)90046-7) with either top, so that the
difference is computed. With the ocean it reproduces the velocities printed in the GDM52 files.

Self-gravitation is left out (Cowling approximation); it matters beyond the periods used here.
Lengths are km, velocities km/s, densities g/cm3, so moduli are in GPa.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.optimize import brentq

RADIUS_KM = 6371.0
_SEA_FLOOR_KM = 6368.0
_GRAVITY = 0.00982  # km/s2; within 1 % of PREM through the upper mantle
_STEP_KM = 6.0
_START_KM = 5650.0

Poly = tuple[float, ...]


@dataclass(frozen=True)
class _Layer:
    """One PREM layer; polynomials in r / 6371 km, velocities at a reference period of 1 s."""

    top_km: float
    rho: Poly
    vpv: Poly
    vsv: Poly
    q_mu: float
    vph: Poly | None = None
    vsh: Poly | None = None
    eta: Poly | None = None


_LID = {
    "rho": (2.6910, 0.6924), "vpv": (0.8317, 7.2180), "vph": (3.5908, 4.6172),
    "vsv": (5.8582, -1.4678), "vsh": (-1.0839, 5.7176), "eta": (3.3687, -2.4778),
}  # fmt: skip
_LAYERS = (
    _Layer(5701.0, (7.9565, -6.4761, 5.5283, -3.0807), (29.2766, -23.6027, 5.5242, -2.5514),
           (22.3459, -17.2473, -2.0834, 0.9783), 312.0),
    _Layer(5771.0, (5.3197, -1.4836), (19.0957, -9.8672), (9.9839, -4.9324), 143.0),
    _Layer(5971.0, (11.2494, -8.0298), (39.7027, -32.6166), (22.3512, -18.5856), 143.0),
    _Layer(6151.0, (7.1089, -3.8045), (20.3926, -12.2569), (8.9496, -4.4597), 143.0),
    _Layer(6291.0, q_mu=80.0, **_LID),
    _Layer(6346.6, q_mu=600.0, **_LID),
    _Layer(6356.0, (2.900,), (6.800,), (3.900,), 600.0),
    _Layer(_SEA_FLOOR_KM, (2.600,), (5.800,), (3.200,), 600.0),
)  # fmt: skip


def _at(poly: Poly, x: float) -> float:
    return float(np.polyval(poly[::-1], x))


def _moduli(layer: _Layer, r: float, omega: float) -> tuple[float, float, float, float, float]:
    """(rho, A, C, L, N) at radius r, with the velocities moved from 1 s to this period."""
    x = r / RADIUS_KM
    rho, vpv, vsv = _at(layer.rho, x), _at(layer.vpv, x), _at(layer.vsv, x)
    vph = _at(layer.vph, x) if layer.vph else vpv
    vsh = _at(layer.vsh, x) if layer.vsh else vsv
    drift = math.log(omega / (2.0 * math.pi)) / (math.pi * layer.q_mu)
    s, p = 1.0 + drift, 1.0 + drift * 4.0 / 3.0 * (vsv / vpv) ** 2
    speeds = (vph * p, vpv * p, vsv * s, vsh * s)
    a, c, el, n = (rho * v**2 for v in speeds)
    return rho, a, c, el, n


def _love_matrix(layer: _Layer, r: float, omega: float, degree: float) -> np.ndarray:
    """d/dr of (displacement, shear traction)."""
    rho, _, _, el, n = _moduli(layer, r, omega)
    k = degree * (degree + 1.0)
    return np.array([[1.0 / r, 1.0 / el], [n * (k - 2.0) / r**2 - omega**2 * rho, -3.0 / r]])


def _rayleigh_matrix(layer: _Layer, r: float, omega: float, degree: float) -> np.ndarray:
    """d/dr of (radial displacement, normal traction, horizontal displacement, shear traction)."""
    rho, a, c, el, n = _moduli(layer, r, omega)
    eta = _at(layer.eta, r / RADIUS_KM) if layer.eta else 1.0
    f = eta * (a - 2.0 * el)
    k = degree * (degree + 1.0)
    inertia, weight = omega**2 * rho, rho * _GRAVITY / r
    stretch = np.array([-2.0 * f / (c * r), 1.0 / c, k * f / (c * r), 0.0])
    spread = np.array([2.0 / r, 0.0, -k / r, 0.0])
    membrane = (f * stretch + (a - n) * spread) / r
    return np.array(
        [
            stretch,
            2.0 * membrane + [-inertia - 4.0 * weight, -2.0 / r, k * weight, k / r],
            [-1.0 / r, 0.0, 1.0 / r, 1.0 / el],
            -membrane + [weight, 0.0, n * (k - 2.0) / r**2 - inertia, -3.0 / r],
        ]
    )


def _climb(
    matrix: Callable[[_Layer, float, float, float], np.ndarray],
    start: np.ndarray,
    omega: float,
    degree: float,
    ocean: bool,
) -> np.ndarray:
    """The solutions that grow upwards, at the top of the solid Earth.

    Runge-Kutta steps, orthonormalised after each so that the two Rayleigh solutions stay apart.
    """
    y, r = start, _START_KM
    for index, layer in enumerate(_LAYERS):
        top = layer.top_km if ocean or index < len(_LAYERS) - 1 else RADIUS_KM
        count = max(3, math.ceil((top - r) / _STEP_KM))
        h = (top - r) / count
        for step in range(count):
            low = r + step * h
            m0, m1, m2 = (matrix(layer, low + part * h, omega, degree) for part in (0.0, 0.5, 1.0))
            k1 = m0 @ y
            k2 = m1 @ (y + h / 2.0 * k1)
            k3 = m1 @ (y + h / 2.0 * k2)
            k4 = m2 @ (y + h * k3)
            q, upper = np.linalg.qr(y + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4))
            y = q * np.sign(np.diag(upper))
        r = top
    return y


def _water_ratio(omega: float, degree: float) -> float:
    """Normal traction over radial displacement at the sea floor, for free water 3 km deep."""
    rho, k = 1.020, degree * (degree + 1.0)
    bulk = rho * 1.450**2

    def slope(r: float, y: np.ndarray) -> np.ndarray:
        along = (rho * _GRAVITY * y[0] - y[1]) / (omega**2 * rho * r)
        weight = rho * _GRAVITY / r
        return np.array(
            [
                y[1] / bulk - 2.0 * y[0] / r + k * along / r,
                -(omega**2 * rho + 4.0 * weight) * y[0] + k * weight * along,
            ]
        )

    y, r, h = np.array([1.0, 0.0]), RADIUS_KM, (_SEA_FLOOR_KM - RADIUS_KM) / 30.0
    for _ in range(30):
        k1 = slope(r, y)
        k2 = slope(r + h / 2.0, y + h / 2.0 * k1)
        k3 = slope(r + h / 2.0, y + h / 2.0 * k2)
        k4 = slope(r + h, y + h * k3)
        y, r = y + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4), r + h
    return float(y[1] / y[0])


def _love_residual(omega: float, degree: float, ocean: bool) -> float:
    start = np.array([[1.0], [0.1 * degree]])
    return float(_climb(_love_matrix, start, omega, degree, ocean)[1, 0])


def _rayleigh_residual(omega: float, degree: float, ocean: bool) -> float:
    start = np.array([[1.0, 0.0], [0.1 * degree, 0.0], [0.0, 1.0], [0.0, 0.1 * degree]])
    y = _climb(_rayleigh_matrix, start, omega, degree, ocean)
    normal = y[1] - (_water_ratio(omega, degree) if ocean else 0.0) * y[0]
    return float(normal[0] * y[3, 1] - normal[1] * y[3, 0])


def phase_velocity(wave: str, period_s: float, *, ocean: bool) -> float:
    """Fundamental-mode phase velocity, km/s; `ocean=False` puts upper crust in its place."""
    residual = {"love": _love_residual, "rayleigh": _rayleigh_residual}[wave]
    omega = 2.0 * math.pi / period_s

    def at(c: float) -> float:
        return residual(omega, omega * RADIUS_KM / c - 0.5, ocean)

    grid = np.arange(3.5, 5.2, 0.03)
    before = at(grid[0])
    for low, high in pairwise(grid):
        after = at(high)
        if before * after < 0.0:
            return float(brentq(at, low, high, xtol=1e-5))
        before = after
    raise ValueError(f"no {wave} mode between 3.5 and 5.2 km/s at {period_s:g} s")
