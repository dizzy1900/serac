"""The design sample, the likelihood of a member, and what five sites say about a sixth.

Everything is importance weighting of members already run. The population's centre and spread
live on a fixed grid, so the answer has no random part beyond the design sequence itself.

The likelihood of a site at one grid point is a sum over its members of (likelihood) x (volume
tier) x (Student-t in ln mu) x (Student-t in ln xi). The last two factors depend on different
halves of the grid, so the whole surface is one matrix product rather than 720,000 sums.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import stats
from scipy.special import ndtr

from serac.benchmark.packs import Observation, Release, Shape

F64 = NDArray[np.float64]

T_DOF = 4.0
TIER_F_SIGMA = 0.668
_TIER_F = stats.truncnorm(
    -math.log(4.0) / TIER_F_SIGMA, math.log(4.0) / TIER_F_SIGMA, scale=TIER_F_SIGMA
)
"""Tier F, cut at the design's own limits of a quarter and four times the published volume."""


class Tier(StrEnum):
    A = "A"
    F = "F"
    public = "public"
    """Log-uniform over the interval. For Langtang, whose volume is known to a factor of 49 and has
    no best value. The six sites never use it (AMENDMENTS.md, A39)."""


@dataclass(frozen=True)
class Box:
    """The design ranges, all in natural logs."""

    ln_mu: tuple[float, float]
    ln_xi: tuple[float, float]
    ln_entrainment: tuple[float, float]
    ln_volume_factor: tuple[float, float]
    zero_entrainment_share: float

    @classmethod
    def from_protocol(cls, protocol: Mapping[str, Any]) -> Box:
        box = protocol["design"]["box"]

        def logs(name: str) -> tuple[float, float]:
            return math.log(box[name]["low"]), math.log(box[name]["high"])

        return cls(
            logs("mu"),
            logs("xi_m_s2"),
            logs("entrainment_coefficient"),
            logs("volume_factor"),
            float(box["entrainment_coefficient"]["zero_share"]),
        )


@dataclass(frozen=True)
class Members:
    """Parameters of a set of members, with the density each was drawn from.

    `ln_density` is the log density of (ln mu, ln xi, ln volume factor) under the mixture of
    every proposal the set came from. The entrainment coefficient is always drawn from its prior
    and so cancels.
    """

    ln_mu: F64
    ln_xi: F64
    entrainment: F64
    ln_volume_factor: F64
    ln_density: F64

    @property
    def size(self) -> int:
        return int(self.ln_mu.size)

    def parameters(self, index: int) -> F64:
        """What the solver is given for one member. Its density is no part of that."""
        row = (self.ln_mu, self.ln_xi, self.entrainment, self.ln_volume_factor)
        return np.array([column[index] for column in row], dtype=np.float64)

    def head(self, n: int) -> Members:
        return Members(
            self.ln_mu[:n],
            self.ln_xi[:n],
            self.entrainment[:n],
            self.ln_volume_factor[:n],
            self.ln_density[:n],
        )


def _uniform_ln_density(box: Box) -> float:
    return -math.log(
        (box.ln_mu[1] - box.ln_mu[0])
        * (box.ln_xi[1] - box.ln_xi[0])
        * (box.ln_volume_factor[1] - box.ln_volume_factor[0])
    )


def design_members(box: Box, n: int, seed: int) -> Members:
    """The first `n` points of the one sequence every event shares. A prefix is a prefix."""
    size = 2 ** math.ceil(math.log2(max(n, 1)))
    u = stats.qmc.Sobol(d=4, scramble=True, seed=seed).random(size)[:n]

    def scale(column: F64, bounds: tuple[float, float]) -> F64:
        out: F64 = bounds[0] + column * (bounds[1] - bounds[0])
        return out

    zero = box.zero_entrainment_share
    share = np.clip((u[:, 2] - zero) / (1.0 - zero), 0.0, 1.0)
    entrainment = np.where(u[:, 2] < zero, 0.0, np.exp(scale(share, box.ln_entrainment)))
    return Members(
        scale(u[:, 0], box.ln_mu),
        scale(u[:, 1], box.ln_xi),
        entrainment,
        scale(u[:, 3], box.ln_volume_factor),
        np.full(n, _uniform_ln_density(box)),
    )


# -- likelihood ------------------------------------------------------------------------------------


def ln_likelihood(observation: Observation, predicted: F64, sigma_ln: float) -> F64:
    """Log probability density of the observation under each member's blurred prediction.

    `predicted` has one row per member; extra columns are equally likely readings of the same
    member (an arrival at several places the transect might be) and are averaged.
    """
    x = predicted.reshape(predicted.shape[0], -1)
    with np.errstate(divide="ignore"):
        ln_x = np.log(x)
    if observation.shape is Shape.normal:
        ln_y = np.log(observation.quadrature())
        z = (ln_y[:, None, None] - ln_x[None]) / sigma_ln
        p = np.exp(-0.5 * z * z).mean(axis=0) / (sigma_ln * math.sqrt(2 * math.pi))
    elif observation.shape is Shape.at_least:
        p = ndtr((ln_x - math.log(observation.low)) / sigma_ln)
    elif observation.low == observation.high:
        z = (math.log(observation.low) - ln_x) / sigma_ln
        p = np.exp(-0.5 * z * z) / (sigma_ln * math.sqrt(2 * math.pi))
    else:
        width = math.log(observation.high) - math.log(observation.low)
        upper = ndtr((math.log(observation.high) - ln_x) / sigma_ln)
        lower = ndtr((math.log(observation.low) - ln_x) / sigma_ln)
        p = (upper - lower) / width
    p = np.where(np.isfinite(ln_x) | (observation.shape is Shape.at_least), p, 0.0)
    with np.errstate(divide="ignore"):
        out: F64 = np.log(p.mean(axis=1))
    return out


def ln_volume_prior(release: Release, tier: Tier, ln_factor: F64) -> F64:
    """Log density of the ln volume factor (volume over the published middle) under a tier."""
    v = release.volume_m3
    if tier is Tier.F:
        out: F64 = _TIER_F.logpdf(ln_factor)
        return out
    if tier is Tier.public:
        low, high = ln_volume_bounds(release)
        # rounding must not lose a member that was drawn at an end of the range
        near = (ln_factor >= low - 1e-9) & (ln_factor <= high + 1e-9)
        return np.where(near, -math.log(high - low), -np.inf)
    factor = np.exp(ln_factor)
    if release.volume_is_normal:
        sd = 0.5 * (v.high - v.low) / v.middle
        normal: F64 = stats.norm.logpdf(factor, 1.0, sd) + ln_factor
        return normal
    low, high = v.low / v.middle, v.high / v.middle
    inside = (factor >= low) & (factor <= high)
    if high <= low:
        raise ValueError("tier A needs a volume with a width")
    return np.where(inside, ln_factor - math.log(high - low), -np.inf)


def ln_volume_bounds(release: Release) -> tuple[float, float]:
    """The ends of a release's volume interval, as ln factors of its middle."""
    v = release.volume_m3
    if not 0.0 < v.low < v.high:
        raise ValueError("the public range needs two different positive ends")
    return math.log(v.low / v.middle), math.log(v.high / v.middle)


def ln_entrainment_prior(box: Box, members: Members) -> F64:
    """Zero for a member the prior on entrainment allows, and minus infinity for one it does not.

    Members are always drawn from that prior, so it cancels, with one exception: a box whose
    `zero_entrainment_share` is zero asks for the results without the members that have no
    entrainment (section 6.3), and gives those no weight.
    """
    allowed = (members.entrainment > 0) | (box.zero_entrainment_share > 0)
    return np.where(allowed, 0.0, -np.inf)


def effective_sample_size(weights: F64) -> float:
    total = float(weights.sum())
    return 0.0 if total <= 0 else total**2 / float(weights @ weights)


def normalise(ln_weights: F64) -> F64:
    """Weights summing to one from unnormalised logs; all-impossible stays all-zero."""
    top = float(np.max(ln_weights))
    if top == -math.inf:
        return np.zeros_like(ln_weights)
    w = np.exp(ln_weights - top)
    out: F64 = w / w.sum()
    return out


# -- second-stage proposal -------------------------------------------------------------------------


def stage2_members(
    box: Box, stage1: Members, ln_like: F64, n: int, seed: int, *, inflation: float = 4.0
) -> Members:
    """Draw `n` more members around the best-fitting friction and reweight all as one mixture.

    A normal in (ln mu, ln xi) is fitted to the likelihood-weighted first stage, its covariance
    is inflated, and it is truncated to the box. Volume and entrainment keep the design
    distribution. If no member of the first stage fits at all there is nothing to centre on, and
    the design distribution is used again.
    """
    w = normalise(ln_like - stage1.ln_density)
    extra = design_members(box, stage1.size + n, seed)
    tail = slice(stage1.size, stage1.size + n)
    low = np.array([box.ln_mu[0], box.ln_xi[0]])
    high = np.array([box.ln_mu[1], box.ln_xi[1]])
    points = np.stack([stage1.ln_mu, stage1.ln_xi], axis=1)
    if not w.any():
        joined = [np.concatenate([getattr(stage1, f), getattr(extra, f)[tail]]) for f in _FIELDS]
        return Members(*joined)
    centre = w @ points
    spread = (points - centre).T @ ((points - centre) * w[:, None])
    # A single dominant member has no spread; one member spacing of the design is the least that
    # still explores around it.
    floor = np.diag(((high - low) / math.sqrt(stage1.size)) ** 2)
    normal = stats.multivariate_normal(centre, inflation * spread + floor)
    rng = np.random.default_rng(seed)
    drawn: list[F64] = []
    while len(drawn) < n:
        # A fixed block size, so that asking for more members repeats the ones already run.
        for candidate in normal.rvs(size=64, random_state=rng):
            if (candidate >= low).all() and (candidate <= high).all():
                drawn.append(candidate)
    new = np.array(drawn[:n])
    inside = float(normal.cdf(high, lower_limit=low))
    ln_mu = np.concatenate([stage1.ln_mu, new[:, 0]])
    ln_xi = np.concatenate([stage1.ln_xi, new[:, 1]])
    ln_other = -math.log(box.ln_volume_factor[1] - box.ln_volume_factor[0])
    ln_first = np.full(ln_mu.size, _uniform_ln_density(box))
    ln_second = normal.logpdf(np.stack([ln_mu, ln_xi], axis=1)) - math.log(inside) + ln_other
    share = stage1.size / ln_mu.size
    mixed = np.logaddexp(ln_first + math.log(share), ln_second + math.log(1.0 - share))
    return Members(
        ln_mu,
        ln_xi,
        np.concatenate([stage1.entrainment, extra.entrainment[tail]]),
        np.concatenate([stage1.ln_volume_factor, extra.ln_volume_factor[tail]]),
        mixed,
    )


_FIELDS = ("ln_mu", "ln_xi", "entrainment", "ln_volume_factor", "ln_density")


# -- population ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Evidence:
    """Members of one site and how well each explains what was observed there."""

    members: Members
    ln_like: F64
    release: Release


def _axis(bounds: tuple[float, float], n: int) -> F64:
    """`n` points at the middles of equal steps."""
    step = (bounds[1] - bounds[0]) / n
    return np.asarray(bounds[0] + step * (np.arange(n) + 0.5), dtype=np.float64)


@dataclass(frozen=True)
class PopulationGrid:
    """Centres and spreads of the friction population, with the log prior of each point."""

    location_mu: F64
    scale_mu: F64
    location_xi: F64
    scale_xi: F64
    ln_prior_mu: F64
    ln_prior_xi: F64
    box: Box

    @classmethod
    def from_protocol(
        cls, protocol: Mapping[str, Any], box: Box, scale_multiplier: float = 1.0
    ) -> PopulationGrid:
        points = protocol["inference"]["grid_points"]
        hyper = protocol["population_model"]["hyperpriors"]

        def scales(name: str, n: int) -> tuple[F64, F64]:
            sd = float(hyper[name]["scale"]) * scale_multiplier
            s = _axis((0.0, 3.0 * sd), n)
            return s, np.asarray(stats.halfnorm.logpdf(s, scale=sd), dtype=np.float64)

        location_mu = _axis(box.ln_mu, points["location_ln_mu"])
        location_xi = _axis(box.ln_xi, points["location_ln_xi"])
        scale_mu, prior_mu = scales("scale_ln_mu", points["scale_ln_mu"])
        scale_xi, prior_xi = scales("scale_ln_xi", points["scale_ln_xi"])
        return cls(
            location_mu,
            scale_mu,
            location_xi,
            scale_xi,
            np.tile(prior_mu, location_mu.size),
            np.tile(prior_xi, location_xi.size),
            box,
        )

    @classmethod
    def one_friction(cls, protocol: Mapping[str, Any], box: Box) -> PopulationGrid:
        """A population whose sites all share one friction, as far as the design can tell.

        Centres are uniform over the box, on the registered points. Two sites drawn from it differ
        by one spacing of the design members (root-mean-square, in each of ln mu and ln xi), which
        is the least that a finite set of members can resolve. Conditioning it on one event and
        forecasting another asks whether the friction itself carries over (AMENDMENTS.md, A40).
        """
        points = protocol["inference"]["grid_points"]
        side = math.sqrt(protocol["design"]["stage1_members"])

        def spread(bounds: tuple[float, float]) -> F64:
            # A Student-t with 4 degrees of freedom has a variance of twice its scale squared, and
            # two sites differ by two such draws.
            return np.array([(bounds[1] - bounds[0]) / side / 2.0])

        location_mu = _axis(box.ln_mu, points["location_ln_mu"])
        location_xi = _axis(box.ln_xi, points["location_ln_xi"])
        return cls(
            location_mu,
            spread(box.ln_mu),
            location_xi,
            spread(box.ln_xi),
            np.zeros(location_mu.size),
            np.zeros(location_xi.size),
            box,
        )

    def densities(self, members: Members) -> tuple[F64, F64]:
        """Truncated Student-t densities: (mu grid x members) and (members x xi grid)."""
        mu = _truncated_t(members.ln_mu, self.location_mu, self.scale_mu, self.box.ln_mu)
        xi = _truncated_t(members.ln_xi, self.location_xi, self.scale_xi, self.box.ln_xi)
        return mu, xi.T


def _truncated_t(x: F64, location: F64, scale: F64, bounds: tuple[float, float]) -> F64:
    """Density at each `x` for every (location, scale) pair, normalised over `bounds`."""
    m = np.repeat(location, scale.size)[:, None]
    s = np.tile(scale, location.size)[:, None]
    inside = stats.t.cdf((bounds[1] - m) / s, T_DOF) - stats.t.cdf((bounds[0] - m) / s, T_DOF)
    out: F64 = stats.t.pdf((x[None, :] - m) / s, T_DOF) / (s * inside)
    return out


def ln_site_surface(grid: PopulationGrid, site: Evidence, tier: Tier = Tier.A) -> F64 | None:
    """Log likelihood of one site at every population point, up to a constant.

    None if no member explains the site at all, for example because every one ran off the terrain.
    Such a site prefers no friction over another.
    """
    ln_c = (
        site.ln_like
        + ln_volume_prior(site.release, tier, site.members.ln_volume_factor)
        + ln_entrainment_prior(grid.box, site.members)
        - site.members.ln_density
    )
    if not np.isfinite(ln_c).any():
        return None
    mu, xi = grid.densities(site.members)
    with np.errstate(divide="ignore"):
        out: F64 = np.log((mu * np.exp(ln_c - np.max(ln_c))) @ xi)
    return out


def population_posterior(grid: PopulationGrid, ln_surfaces: Sequence[F64 | None]) -> F64:
    """Posterior weight of every (mu centre and spread) x (xi centre and spread) point.

    A site whose surface is None says nothing and is passed over.
    """
    ln_post = grid.ln_prior_mu[:, None] + grid.ln_prior_xi[None, :]
    for surface in ln_surfaces:
        if surface is not None:
            ln_post = ln_post + surface
    post = np.exp(ln_post - float(ln_post.max()))
    out: F64 = post / post.sum()
    return out


def forecast_weights(
    grid: PopulationGrid,
    posterior: F64,
    members: Members,
    release: Release,
    tier: Tier = Tier.A,
) -> F64:
    """Weights of a held-out site's members under the population and the volume tier."""
    mu, xi = grid.densities(members)
    density = np.einsum("gi,gh,ih->i", mu, posterior, xi, optimize=True)
    with np.errstate(divide="ignore"):
        ln_w = np.log(density) + ln_volume_prior(release, tier, members.ln_volume_factor)
    return normalise(ln_w + ln_entrainment_prior(grid.box, members) - members.ln_density)


def flat_weights(box: Box, members: Members, release: Release, tier: Tier = Tier.A) -> F64:
    """B6: friction uniform over the box, so nothing is learned from any other site."""
    ln_flat = -math.log((box.ln_mu[1] - box.ln_mu[0]) * (box.ln_xi[1] - box.ln_xi[0]))
    return normalise(
        ln_flat
        + ln_volume_prior(release, tier, members.ln_volume_factor)
        + ln_entrainment_prior(box, members)
        - members.ln_density
    )


def top_up(
    box: Box,
    grid: PopulationGrid,
    posterior: F64,
    stage1: Members,
    release: Release,
    *,
    batches: int,
    batch_size: int,
    seed: int,
    tier: Tier = Tier.A,
) -> Members:
    """Section 13's top-up: further batches drawn from the forecast distribution itself.

    Every batch has its own seed, so asking for two batches repeats the first exactly. The
    design members and the batches are then weighted as one two-part mixture.
    """
    parts = [
        _draw_forecast(box, grid, posterior, release, batch_size, seed + 1 + b, tier)
        for b in range(batches)
    ]
    joined = Members(*[np.concatenate([getattr(m, f) for m in (stage1, *parts)]) for f in _FIELDS])
    mu, xi = grid.densities(joined)
    with np.errstate(divide="ignore"):
        ln_new = np.log(
            np.einsum("gi,gh,ih->i", mu, posterior, xi, optimize=True)
        ) + ln_volume_prior(release, tier, joined.ln_volume_factor)
    # Batches are drawn from `box`. Where it leaves out the members without entrainment, only the
    # rest of the design members count towards the mixture.
    first = int(np.isfinite(ln_entrainment_prior(box, stage1)).sum())
    share = first / (first + joined.size - stage1.size)
    return replace(
        joined,
        ln_density=np.logaddexp(
            _uniform_ln_density(box) + (math.log(share) if share else -math.inf),
            ln_new + math.log(1.0 - share),
        ),
    )


def _draw_forecast(
    box: Box,
    grid: PopulationGrid,
    posterior: F64,
    release: Release,
    n: int,
    seed: int,
    tier: Tier,
) -> Members:
    rng = np.random.default_rng(seed)
    row, column = np.divmod(
        rng.choice(posterior.size, size=n, p=posterior.ravel()), posterior.shape[1]
    )

    def draw(location: F64, scale: F64, index: NDArray[Any], bounds: tuple[float, float]) -> F64:
        m = np.repeat(location, scale.size)[index]
        s = np.tile(scale, location.size)[index]
        low, high = (stats.t.cdf((b - m) / s, T_DOF) for b in bounds)
        value: F64 = m + s * stats.t.ppf(low + rng.random(n) * (high - low), T_DOF)
        return np.clip(value, *bounds)

    v = release.volume_m3
    if tier is Tier.public:
        ln_factor = rng.uniform(*ln_volume_bounds(release), n)
    elif tier is Tier.F:
        ln_factor = np.asarray(_TIER_F.rvs(size=n, random_state=rng), dtype=np.float64)
    elif release.volume_is_normal:
        ln_factor = np.log(rng.normal(1.0, 0.5 * (v.high - v.low) / v.middle, n))
    else:
        ln_factor = np.log(rng.uniform(v.low / v.middle, v.high / v.middle, n))
    zero = rng.random(n) < box.zero_entrainment_share
    return Members(
        draw(grid.location_mu, grid.scale_mu, row, box.ln_mu),
        draw(grid.location_xi, grid.scale_xi, column, box.ln_xi),
        np.where(zero, 0.0, np.exp(rng.uniform(*box.ln_entrainment, n))),
        ln_factor,
        np.zeros(n),
    )


# -- section 13's sample-size rule, for both kinds of member ---------------------------------------


def likelihood_members(
    protocol: Mapping[str, Any],
    box: Box,
    stage1: Members,
    ln_like_of: Callable[[Members], F64],
    release: Release,
) -> tuple[Members, F64, int]:
    """Second-stage members of one site: 64, then 64 more at most twice while too few count.

    `ln_like_of` runs whatever members it has not run yet. Counting is under tier A, which is the
    tier the rules are checked on and always the thinner of the two.
    """
    design, rule = protocol["design"], protocol["inference"]
    first = ln_like_of(stage1)
    batches = 0
    while True:
        n = design["stage2_members"] + batches * rule["top_up_members"]
        members = stage2_members(box, stage1, first, n, design["seed"])
        ln_like = ln_like_of(members)
        weights = normalise(
            ln_like
            + ln_volume_prior(release, Tier.A, members.ln_volume_factor)
            - members.ln_density
        )
        enough = (
            effective_sample_size(weights)
            >= protocol["validity"]["min_effective_sample_size_likelihood"]
        )
        if enough or batches == rule["max_top_ups"]:
            return members, ln_like, batches
        batches += 1


def forecast_members(
    protocol: Mapping[str, Any],
    box: Box,
    grid: PopulationGrid,
    posterior: F64,
    stage1: Members,
    release: Release,
    tier: Tier = Tier.A,
) -> tuple[Members, F64, int]:
    """Members and weights of a held-out forecast, topped up at most twice."""
    rule = protocol["inference"]
    members, batches = stage1, 0
    while True:
        weights = forecast_weights(grid, posterior, members, release, tier)
        enough = (
            effective_sample_size(weights)
            >= protocol["validity"]["min_effective_sample_size_prediction"]
        )
        if enough or batches == rule["max_top_ups"]:
            return members, weights, batches
        batches += 1
        members = top_up(
            box,
            grid,
            posterior,
            stage1,
            release,
            batches=batches,
            batch_size=rule["top_up_members"],
            seed=protocol["design"]["seed"],
            tier=tier,
        )
