"""Gate G13: does the harness recover the truth when the truth is known?

Many synthetic benchmarks are drawn from the priors themselves: a friction population, six
sites, a volume and an error for each. The forward model that made the observations is then
handed to the harness as if it were the solver. If the design sample, the weights, the scores
and the intervals are right, the 90% intervals hold the truth nine times in ten and learning
from other sites beats not learning. If they are not, no result on a real event means anything.

`plane_forward` is a stand-in with an answer on paper, not the Voellmy solver. Passing with it
tests the harness. The gate also needs a pass with the admitted solver's own output, so it stays
unmet until that has been done.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.benchmark.inference import (
    Box,
    Evidence,
    Members,
    PopulationGrid,
    design_members,
    effective_sample_size,
    flat_weights,
    forecast_members,
    forecast_weights,
    likelihood_members,
    ln_likelihood,
    ln_site_surface,
    population_posterior,
)
from serac.benchmark.packs import Basis, Interval, Observation, Quantity, Release, Role, Source
from serac.benchmark.scoring import Forecast, skill, windowed_crps

F64 = NDArray[np.float64]

SITE_VOLUMES_M3 = (27e6, 9.3e6, 3.2e6, 118e6, 68e6, 19e6)
"""Round sizes spread like the real six. They set a scale and stand for no event."""

Forward = Callable[[F64, F64, F64], tuple[F64, F64]]
"""(ln mu, ln xi, volume) -> (reach in km, duration in s)."""

_SYNTHETIC = Source(
    key="synthetic", url="https://example.org/synthetic", sha256="0" * 64, quote="synthetic"
)


def plane_forward(ln_mu: F64, ln_xi: F64, volume_m3: F64) -> tuple[F64, F64]:
    """Reach and duration of a block on a slope that eases as the logarithm of distance.

    Reach is set by friction and weakly by size, duration by reach and the terminal speed of a
    layer whose depth grows with the cube root of volume.
    """
    size = (volume_m3 / 1e7) ** (1.0 / 3.0)
    reach = 2.0 * size * (np.exp(ln_mu) + 0.02) ** -0.7
    speed = np.sqrt(np.exp(ln_xi) * 5.0 * size * 0.2)
    return reach, 1000.0 * reach / speed + 20.0


@dataclass(frozen=True)
class TwinResult:
    benchmarks: int
    volume_half_width: float
    coverage: float
    """Share of held-out truths inside the central 90% interval."""
    mean_skill_over_flat: float
    wins_over_flat: float
    mean_forecast_top_ups: float
    mean_likelihood_top_ups: float
    """Batches of 64 members the registered rule added, out of a possible two."""
    first_128_ess: tuple[float, float, float]
    """5th, 50th and 95th percentile of the effective sample size before any top-up."""
    min_final_ess: float

    def passes(self) -> bool:
        return 0.85 <= self.coverage <= 0.95 and self.mean_skill_over_flat > 0


def _observation(quantity: Quantity, value: float, width: float) -> Observation:
    return Observation(
        id=quantity.value,
        quantity=quantity,
        role=Role.primary if quantity is Quantity.reach_km else Role.secondary,
        in_likelihood=True,
        low=value * (1 - width),
        high=value * (1 + width),
        value_basis=Basis.published,
        uncertainty_basis=Basis.design,
        uncertainty_note="synthetic",
        sources=[_SYNTHETIC],
    )


def _truncated_t(
    rng: np.random.Generator, m: float, s: float, bounds: tuple[float, float]
) -> float:
    while True:
        value = m + s * float(rng.standard_t(4.0))
        if bounds[0] <= value <= bounds[1]:
            return value


def twin_test(
    protocol: Mapping[str, Any],
    *,
    benchmarks: int,
    seed: int,
    forward: Forward = plane_forward,
    volume_half_width: float = 0.1,
) -> TwinResult:
    box = Box.from_protocol(protocol)
    grid = PopulationGrid.from_protocol(protocol, box)
    design, floors = protocol["design"], protocol["structural_error_sigma_ln"]
    sigma = {Quantity.reach_km: floors["reach"], Quantity.duration_s: floors["arrival"]}
    hyper = protocol["population_model"]["hyperpriors"]
    stage1 = design_members(box, design["stage1_members"], design["seed"])
    rng = np.random.default_rng(seed)
    covered, gains, wins, first_ess, final_ess = [], [], [], [], []
    likelihood_batches: list[int] = []
    forecast_batches: list[int] = []

    def run(members: Members, middle: float) -> tuple[F64, F64]:
        return forward(members.ln_mu, members.ln_xi, middle * np.exp(members.ln_volume_factor))

    for _ in range(benchmarks):
        centre = (rng.uniform(*box.ln_mu), rng.uniform(*box.ln_xi))
        spread = (
            abs(rng.normal(0, hyper["scale_ln_mu"]["scale"])),
            abs(rng.normal(0, hyper["scale_ln_xi"]["scale"])),
        )
        surfaces, truths, releases = [], [], []
        for middle in SITE_VOLUMES_M3:
            low, high = middle * (1 - volume_half_width), middle * (1 + volume_half_width)
            release = Release(
                volume_m3=Interval(low=low, high=high, unit="m3", basis=Basis.design),
                rock_fraction=None,
                top_elevation_m=Interval(low=0, high=0, unit="m", basis=Basis.design),
                missing="synthetic",
            )
            theta = (
                np.array([_truncated_t(rng, centre[0], spread[0], box.ln_mu)]),
                np.array([_truncated_t(rng, centre[1], spread[1], box.ln_xi)]),
            )
            exact = forward(*theta, np.array([rng.uniform(low, high)]))
            seen = {
                q: float(value[0] * math.exp(rng.normal(0, sigma[q])))
                for q, value in zip(sigma, exact, strict=True)
            }
            observed = [_observation(q, value, 0.01) for q, value in seen.items()]

            def likelihood(members: Members, m: float = middle, obs: Any = observed) -> F64:
                parts = [
                    ln_likelihood(o, x[:, None], sigma[o.quantity])
                    for o, x in zip(obs, run(members, m), strict=True)
                ]
                return np.asarray(parts[0] + parts[1], dtype=np.float64)

            members, ln_like, extra = likelihood_members(protocol, box, stage1, likelihood, release)
            likelihood_batches.append(extra)
            surfaces.append(ln_site_surface(grid, Evidence(members, ln_like, release)))
            truths.append(seen[Quantity.reach_km])
            releases.append(release)
        for k, (truth, release) in enumerate(zip(truths, releases, strict=True)):
            posterior = population_posterior(grid, surfaces[:k] + surfaces[k + 1 :])
            first_ess.append(
                effective_sample_size(forecast_weights(grid, posterior, stage1, release))
            )
            members, weights, extra = forecast_members(
                protocol, box, grid, posterior, stage1, release
            )
            forecast_batches.append(extra)
            final_ess.append(effective_sample_size(weights))
            reach, _ = run(members, release.volume_m3.middle)
            learned = Forecast.of(reach, weights, sigma[Quantity.reach_km])
            flat = Forecast.of(reach, flat_weights(box, members, release), learned.sigma_ln)
            covered.append(learned.quantile(0.05) <= truth <= learned.quantile(0.95))
            one = np.array([truth])
            scores = windowed_crps(learned, one, truth), windowed_crps(flat, one, truth)
            gains.append(scores)
            wins.append(scores[0] < scores[1])
    totals = np.mean(np.array(gains), axis=0)
    low_ess, median_ess, high_ess = np.percentile(first_ess, [5, 50, 95])
    return TwinResult(
        benchmarks,
        volume_half_width,
        float(np.mean(covered)),
        skill(float(totals[0]), float(totals[1])),
        float(np.mean(wins)),
        float(np.mean(forecast_batches)),
        float(np.mean(likelihood_batches)),
        (float(low_ess), float(median_ess), float(high_ess)),
        float(min(final_ess)),
    )
