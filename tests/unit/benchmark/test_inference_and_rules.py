"""The weighting against brute force, the twin test, and the rules at their edges."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

from serac.benchmark import rules
from serac.benchmark.inference import (
    Box,
    Evidence,
    Members,
    PopulationGrid,
    Tier,
    design_members,
    effective_sample_size,
    flat_weights,
    forecast_weights,
    ln_likelihood,
    ln_site_surface,
    ln_volume_prior,
    population_posterior,
    stage2_members,
    top_up,
)
from serac.benchmark.packs import Basis, Interval, Observation, Release
from serac.benchmark.protocol import load_protocol
from serac.benchmark.scoring import Forecast
from serac.benchmark.twin import twin_test

SOURCE = {"key": "s", "url": "https://example.org", "sha256": "0" * 64, "quote": "synthetic"}


@pytest.fixture(scope="module")
def protocol(repo_root: Path) -> dict[str, Any]:
    return load_protocol(repo_root)


@pytest.fixture(scope="module")
def box(protocol: dict[str, Any]) -> Box:
    return Box.from_protocol(protocol)


@pytest.fixture(scope="module")
def release() -> Release:
    return Release(
        volume_m3=Interval(low=0.5e6, high=1.5e6, unit="m3", basis=Basis.design),
        rock_fraction=None,
        top_elevation_m=Interval(low=0, high=0, unit="m", basis=Basis.design),
        missing="synthetic",
    )


def observation(low: float, high: float, shape: str = "interval") -> Observation:
    document = {
        "id": "reach",
        "quantity": "reach_km",
        "role": "primary",
        "shape": shape,
        "low": low,
        "high": high,
        "value_basis": "published",
        "uncertainty_basis": "design",
        "uncertainty_note": "synthetic",
        "sources": [SOURCE],
    }
    return Observation.model_validate(document)


def test_the_design_is_one_sequence_and_a_shorter_run_is_its_beginning(box: Box) -> None:
    full, short = design_members(box, 192, 20261224), design_members(box, 64, 20261224)
    for name in ("ln_mu", "ln_xi", "entrainment", "ln_volume_factor"):
        assert (getattr(full, name)[:64] == getattr(short, name)).all()
    assert (full.entrainment == 0).mean() == pytest.approx(0.25, abs=0.02)
    assert np.exp(full.ln_mu).min() >= 0.001 and np.exp(full.ln_mu).max() <= 0.7
    positive = full.entrainment[full.entrainment > 0]
    assert positive.min() >= 1e-4 and positive.max() <= 3e-2


def test_likelihood_of_an_interval_is_the_blurred_mass_inside_it() -> None:
    got = ln_likelihood(observation(8, 12), np.array([[10.0], [math.inf], [0.0]]), 0.1)
    mass = stats.norm.cdf(math.log(1.2) / 0.1) - stats.norm.cdf(math.log(0.8) / 0.1)
    assert got[0] == pytest.approx(math.log(mass / math.log(1.5)))
    assert got[1] == got[2] == -math.inf
    bound = ln_likelihood(observation(10, 10, "at_least"), np.array([[10.0], [math.inf]]), 0.1)
    assert bound == pytest.approx([math.log(0.5), 0.0])


@pytest.mark.parametrize("tier", list(Tier))
def test_volume_priors_are_densities(release: Release, tier: Tier) -> None:
    x = np.linspace(-math.log(4), math.log(4), 200_001)
    density = np.exp(ln_volume_prior(release, tier, x))
    assert float(np.sum(density) * (x[1] - x[0])) == pytest.approx(1.0, abs=1e-3)


def test_the_matrix_product_equals_the_sum_it_replaces(
    protocol: dict[str, Any], box: Box, release: Release
) -> None:
    members = design_members(box, 16, 1)
    ln_like = -0.5 * ((members.ln_mu + 2.0) / 0.5) ** 2
    small = {
        **protocol,
        "inference": {
            **protocol["inference"],
            "grid_points": {
                "location_ln_mu": 3,
                "scale_ln_mu": 2,
                "location_ln_xi": 2,
                "scale_ln_xi": 2,
            },
        },
    }
    grid = PopulationGrid.from_protocol(small, box)
    surface = np.exp(ln_site_surface(grid, Evidence(members, ln_like, release)))

    def t_density(x: float, m: float, s: float, bounds: tuple[float, float]) -> float:
        inside = stats.t.cdf((bounds[1] - m) / s, 4) - stats.t.cdf((bounds[0] - m) / s, 4)
        return float(stats.t.pdf((x - m) / s, 4) / s / inside)

    volume = np.exp(ln_volume_prior(release, Tier.A, members.ln_volume_factor))
    brute = np.zeros((6, 4))
    for g in range(6):
        for h in range(4):
            for i in range(16):
                brute[g, h] += (
                    math.exp(ln_like[i])
                    * volume[i]
                    * t_density(
                        members.ln_mu[i],
                        grid.location_mu[g // 2],
                        grid.scale_mu[g % 2],
                        box.ln_mu,
                    )
                    * t_density(
                        members.ln_xi[i],
                        grid.location_xi[h // 2],
                        grid.scale_xi[h % 2],
                        box.ln_xi,
                    )
                )
    assert surface / surface.max() == pytest.approx(brute / brute.max())


def test_five_agreeing_sites_move_the_forecast_and_flat_weights_do_not(
    protocol: dict[str, Any], box: Box, release: Release
) -> None:
    grid = PopulationGrid.from_protocol(protocol, box)
    stage1 = design_members(box, 128, 20261224)
    truth = math.log(0.1)

    def like(members: Members) -> np.ndarray:
        return np.asarray(-0.5 * ((members.ln_mu - truth) / 0.1) ** 2)

    members = stage2_members(box, stage1, like(stage1), 64, 20261224)
    assert members.size == 192
    assert abs(np.median(members.ln_mu[128:]) - truth) < 0.5
    surface = ln_site_surface(grid, Evidence(members, like(members), release))
    posterior = population_posterior(grid, [surface] * 5)
    # a site no member explains, because every one left the terrain, says nothing about friction
    nothing = ln_site_surface(grid, Evidence(members, np.full(members.size, -np.inf), release))
    assert nothing is None
    assert (population_posterior(grid, [surface] * 5 + [nothing]) == posterior).all()
    learned = forecast_weights(grid, posterior, stage1, release)
    flat = flat_weights(box, stage1, release)
    assert abs(float(learned @ stage1.ln_mu) - truth) < 0.4
    assert abs(float(flat @ stage1.ln_mu) - np.mean(box.ln_mu)) < 0.6
    before = effective_sample_size(learned)
    once = top_up(box, grid, posterior, stage1, release, batches=1, batch_size=64, seed=20261224)
    twice = top_up(box, grid, posterior, stage1, release, batches=2, batch_size=64, seed=20261224)
    assert (twice.ln_mu[: once.size] == once.ln_mu).all(), "a second batch repeats the first"
    after = effective_sample_size(forecast_weights(grid, posterior, twice, release))
    assert after > 100 > before


def test_a_prior_without_zero_entrainment_drops_those_members_and_nothing_else(
    protocol: dict[str, Any], box: Box, release: Release
) -> None:
    stage1 = design_members(box, 128, 20261224)
    none = stage1.entrainment == 0
    only = replace(box, zero_entrainment_share=0.0)
    ln_like = -0.5 * ((stage1.ln_mu + 2.0) / 0.5) ** 2
    weights = {}
    for name, one in (("with", box), ("without", only)):
        grid = PopulationGrid.from_protocol(protocol, one)
        surface = ln_site_surface(grid, Evidence(stage1, ln_like, release))
        assert surface is not None
        weights[name] = (
            forecast_weights(grid, population_posterior(grid, [surface]), stage1, release),
            flat_weights(one, stage1, release),
        )
    for with_, without in zip(weights["with"], weights["without"], strict=True):
        assert with_[none].any() and not without[none].any()
        assert without[~none].any() and without.sum() == pytest.approx(1.0)
    ratio = weights["without"][1][~none] * weights["with"][1][~none].sum()
    assert ratio == pytest.approx(weights["with"][1][~none])
    # a site whose only good members have no entrainment says nothing once those are left out
    lonely = np.where(none, 0.0, -np.inf)
    grid = PopulationGrid.from_protocol(protocol, only)
    assert ln_site_surface(grid, Evidence(stage1, lonely, release)) is None


def test_a_top_up_without_zero_entrainment_counts_only_the_members_it_can_use(
    protocol: dict[str, Any], box: Box, release: Release
) -> None:
    stage1 = design_members(box, 128, 20261224)
    ln_design = float(stage1.ln_density[0])
    for share, usable in ((0.25, 128), (0.0, int((stage1.entrainment > 0).sum()))):
        one = replace(box, zero_entrainment_share=share)
        grid = PopulationGrid.from_protocol(protocol, one)
        flat = population_posterior(grid, [])
        more = top_up(one, grid, flat, stage1, release, batches=1, batch_size=64, seed=1)
        assert (more.entrainment[128:] == 0).any() == (share > 0)
        # where the volume is impossible only the design can have drawn the member
        least = ln_design + math.log(usable / (usable + 64))
        assert more.ln_density.min() == pytest.approx(least)


def test_one_friction_carries_a_single_event_over_and_the_population_does_not(
    protocol: dict[str, Any], box: Box, release: Release
) -> None:
    members = design_members(box, 128, 20261224)
    truth = math.log(0.01)
    evidence = Evidence(members, -0.5 * ((members.ln_mu - truth) / 0.2) ** 2, release)
    spread = {}
    for name, grid in (
        ("one", PopulationGrid.one_friction(protocol, box)),
        ("population", PopulationGrid.from_protocol(protocol, box)),
    ):
        surface = ln_site_surface(grid, evidence)
        posterior = population_posterior(grid, [surface])
        assert posterior.sum() == pytest.approx(1.0)
        many = design_members(box, 4096, 1)
        weights = forecast_weights(grid, posterior, many, release)
        centre = float(weights @ many.ln_mu)
        spread[name] = math.sqrt(float(weights @ (many.ln_mu - centre) ** 2))
        if name == "one":
            assert centre == pytest.approx(truth, abs=0.3)
    assert spread["one"] < 0.6 * spread["population"]
    # two sites of such a population differ by one spacing of the design, root-mean-square
    grid = PopulationGrid.one_friction(protocol, box)
    spacing = (box.ln_mu[1] - box.ln_mu[0]) / math.sqrt(128)
    assert 2.0 * float(grid.scale_mu[0]) == pytest.approx(spacing)


def test_the_harness_recovers_a_known_answer(protocol: dict[str, Any]) -> None:
    """A short run of G13's harness half; the 200-benchmark run is `twin_harness.json`."""
    grid = {"location_ln_mu": 20, "scale_ln_mu": 12, "location_ln_xi": 12, "scale_ln_xi": 8}
    coarse = {**protocol, "inference": {**protocol["inference"], "grid_points": grid}}
    result = twin_test(coarse, benchmarks=30, seed=5)
    assert 0.80 <= result.coverage <= 0.98  # 180 forecasts: 0.90 give or take three errors
    assert result.mean_skill_over_flat > 0


# -- rules -----------------------------------------------------------------------------------------

SITES = ("CHA", "BLA", "BON", "KOL", "ARU", "FLA")


def by_site(*values: Any) -> dict[str, Any]:
    return dict(zip(SITES, values, strict=True))


def test_r1_names_what_is_wrong(protocol: dict[str, Any]) -> None:
    good = rules.Validity(60, 0.0, 0.0, True, 0.05)
    assert rules.r1_validity("BLA", good, protocol).verdict == "passed"
    carried = rules.Validity(60, 0.0, 0.0, True, 0.15)
    assert rules.r1_validity("BLA", carried, protocol).verdict == "inconclusive"
    coarse = rules.r1_validity("BLA", rules.Validity(60, 0.0, 0.0, True, -0.21), protocol)
    assert coarse.verdict == "failed" and coarse.detail["usable"] is False
    for bad in (
        rules.Validity(39, 0.0, 0.0, True, 0.0),  # too few members carry the forecast
        rules.Validity(60, 0.05, 0.0, True, 0.0),  # too much of it left the terrain
        rules.Validity(60, 0.0, 0.2, True, 0.0),  # too much was still moving
        rules.Validity(60, 0.0, 0.0, True, math.inf),  # no pair could be compared
    ):
        outcome = rules.r1_validity("BLA", bad, protocol)
        assert outcome.verdict == "failed" and outcome.detail["usable"] is False
    assert rules.r1_validity("BLA", carried, protocol).detail["usable"] is True
    arrival = rules.Validity(60, 0.0, 0.2, False, 0.0)
    assert rules.r1_validity("CHA", arrival, protocol).verdict == "passed"


@pytest.mark.parametrize(
    "missing",
    ["effective_sample_size", "edge_weight", "time_limit_weight", "resolution_error_ln"],
)
def test_r1_fails_on_a_number_that_could_not_be_computed(
    protocol: dict[str, Any], missing: str
) -> None:
    """Every comparison with NaN is false, so asking whether a limit is broken lets it through."""
    good = rules.Validity(60, 0.0, 0.0, True, 0.05)
    outcome = rules.r1_validity("BLA", replace(good, **{missing: math.nan}), protocol)
    assert outcome.verdict == "failed" and outcome.detail["usable"] is False
    assert "nan" in outcome.says


def test_r2_counts_a_site_that_was_not_run_as_a_miss(protocol: dict[str, Any]) -> None:
    def verdict(*misses: bool | None) -> str:
        return rules.r2_calibration(by_site(*misses), protocol).verdict

    assert verdict(True, False, False, False, False, False) == "passed"
    assert verdict(True, None, False, False, False, False) == "inconclusive"
    assert verdict(True, None, None, False, False, False) == "failed"
    with pytest.raises(ValueError, match="every site"):
        rules.r2_calibration({"CHA": False}, protocol)


def test_r3_needs_every_site_and_every_baseline(protocol: dict[str, Any]) -> None:
    base = {site: {"B1": rules.Graded(0.5, 0.1), "B2": rules.Graded(0.4, 0.3)} for site in SITES}

    def outcome(*scores: float | None, median_error: float = 0.3) -> rules.Outcome:
        ours = [s if s is None else rules.Graded(s, median_error) for s in scores]
        return rules.r3_skill(by_site(*ours), base, protocol)

    assert outcome(*[0.2] * 6).verdict == "passed"
    assert outcome(*[0.39] * 6).verdict == "inconclusive"  # six wins, mean skill under 0.10
    assert outcome(*[0.2] * 5, 0.45).says == "suggestive"  # beats B1 but not B2
    assert outcome(*[0.2] * 5, None).detail["wins"] == sorted(SITES[:5])
    assert outcome(*[0.2] * 2, *[None] * 4).verdict == "failed"
    # a better score around a worse centre wins nothing; the centre to match is B2's, not B1's
    assert outcome(*[0.2] * 6, median_error=0.31).detail["wins"] == []


def test_r3_reports_the_bad_score_of_a_site_that_failed_r1(protocol: dict[str, Any]) -> None:
    base = {site: {"B1": rules.Graded(0.4, 0.3)} for site in SITES}

    def outcome(*scores: float | None, invalid: tuple[str, ...] = ()) -> rules.Outcome:
        ours = by_site(*[s if s is None else rules.Graded(s, 0.0) for s in scores])
        return rules.r3_skill(ours, base, protocol, invalid=invalid)

    # it used to add 0, which hid it: five sites at +0.5 and one at -4
    bad = outcome(*[0.2] * 5, 2.0, invalid=("FLA",))
    assert bad.detail == {"wins": sorted(SITES[:5]), "mean_skill": pytest.approx(-0.25)}
    # a good score there neither wins nor raises the mean, and a site never run adds 0
    good = outcome(*[0.2] * 5, 0.1, invalid=("FLA",))
    never = outcome(*[0.2] * 5, None, invalid=("FLA",))
    assert good.detail == never.detail
    assert good.detail == {"wins": sorted(SITES[:5]), "mean_skill": pytest.approx(2.5 / 6)}
    # the verdict is the one that counting it as 0 gives, however many sites fail and however badly
    for n in range(1, 7):
        for score in (0.0, 0.39, 0.4, 50.0):
            scores = [0.2] * (6 - n)
            told = outcome(*scores, *[score] * n, invalid=SITES[6 - n :])
            hidden = outcome(*scores, *[None] * n, invalid=SITES[6 - n :])
            assert (told.verdict, told.says) == (hidden.verdict, hidden.says)


def test_r4_to_r7(protocol: dict[str, Any]) -> None:
    flat = by_site(*[0.4] * 6)
    assert rules.r4_learning(by_site(*[0.3] * 4, 0.41, 0.41), flat, protocol).verdict == "passed"
    assert rules.r4_learning(by_site(*[0.3] * 3, *[None] * 3), flat, protocol).verdict == "failed"

    # Four narrow wins and two bad losses. Failing R1 at the two bad sites used to turn this into a
    # pass, because their losses left the mean and the wins stayed.
    bad = by_site(*[0.39] * 4, 2.0, 2.0)
    ran = rules.r4_learning(bad, flat, protocol)
    failed_r1 = rules.r4_learning(bad, flat, protocol, invalid={"ARU", "FLA"})
    assert ran.verdict == failed_r1.verdict == "failed"
    assert ran.detail["mean_skill"] == pytest.approx(failed_r1.detail["mean_skill"])
    good = rules.r4_learning(by_site(*[0.1] * 6), flat, protocol, invalid={"CHA", "BLA", "BON"})
    assert good.detail == {"wins": ["ARU", "FLA", "KOL"], "mean_skill": pytest.approx(0.375)}
    assert good.verdict == "failed"

    def check(median: float, sigma: float) -> rules.ArrivalCheck:
        forecast = Forecast.of(np.array([median]), None, sigma)
        return rules.ArrivalCheck("CHA:T3", forecast, 280.0, 410.0)

    assert rules.r5_no_late_surprises([check(400, 0.2)], protocol).verdict == "passed"
    assert rules.r5_no_late_surprises([check(700, 0.2)], protocol).verdict == "failed"
    assert rules.r6_arrival_accuracy([check(500, 0.2)], protocol).verdict == "passed"
    assert rules.r6_arrival_accuracy([check(600, 0.2)], protocol).verdict == "failed"
    assert "too wide" in rules.r6_arrival_accuracy([check(345, 0.5)], protocol).says
    missing = rules.ArrivalCheck("CHA:T3", None, 280.0, 410.0)
    assert rules.r5_no_late_surprises([missing], protocol).verdict == "failed"
    assert rules.r6_arrival_accuracy([missing], protocol).verdict == "failed"

    assert rules.r7_footprint(1.0, 2.0, 0.2, 0.5, protocol).verdict == "passed"
    assert rules.r7_footprint(1.0, 2.0, 0.26, 0.5, protocol).verdict == "failed"
    assert rules.r7_footprint(2.1, 2.0, 0.2, 0.5, protocol).verdict == "failed"
    assert rules.r7_footprint(None, 2.0, 0.2, 0.5, protocol).verdict == "failed"


def test_a_rule_that_turns_on_a_contested_reading_is_inconclusive(protocol: dict[str, Any]) -> None:
    late = Forecast.of(np.array([700.0]), None, 0.2)

    def r5(low: float, high: float) -> rules.Outcome:
        return rules.r5_no_late_surprises([rules.ArrivalCheck("T", late, low, high)], protocol)

    wide, early, image = r5(279, 765), r5(279, 410), r5(602, 765)
    assert rules.settle({"": wide}) is wide
    # the span alone would pass, because its far end excuses the forecast
    assert wide.verdict == "passed" and early.verdict == "failed"
    mixed = rules.settle({"": wide, "seismic": early, "image": image})
    assert mixed.verdict == "inconclusive" and "depends on which reading" in mixed.says
    assert mixed.detail["by_reading"] == {"seismic": "failed", "image": "passed"}
    assert rules.settle({"": early, "a": early, "b": early}).verdict == "failed"
    assert rules.settle({"": wide, "a": image, "b": image}).verdict == "passed"


def test_a_contested_observation_spans_its_readings_and_no_more() -> None:
    document = observation(8, 20).model_dump(mode="json")
    one = {"basis": "published", "sources": [SOURCE], "notes": "synthetic"}
    first = {"label": "first", "low": 8, "high": 9, **one}
    second = {"label": "second", "low": 15, "high": 20, **one}
    both = Observation.model_validate({**document, "readings": [first, second]})
    alone = both.alone()
    assert {k: (o.low, o.high) for k, o in alone.items()} == {"first": (8, 9), "second": (15, 20)}
    assert not any(o.readings for o in alone.values()) and observation(8, 20).alone() == {}
    with pytest.raises(ValueError, match="spans its readings"):
        Observation.model_validate({**document, "high": 25, "readings": [first, second]})
    with pytest.raises(ValueError, match="two or more"):
        Observation.model_validate({**document, "high": 9, "readings": [first]})


def test_r8(protocol: dict[str, Any]) -> None:
    forecast = Forecast.of(np.array([345.0]), None, 0.2)
    checks = [rules.ArrivalCheck("LAN:a", forecast, 280.0, 410.0)] * 4
    assert rules.r8_target(0.06, checks, [True, False, False, False], protocol).verdict == "passed"
    assert rules.r8_target(0.04, checks, [False] * 4, protocol).verdict == "failed"
    assert rules.r8_target(0.06, checks, [True, True, False, False], protocol).verdict == "failed"


def test_r8_fails_on_bad_runs_and_on_a_probability_that_is_not_a_number(
    protocol: dict[str, Any],
) -> None:
    good = [rules.ArrivalCheck("LAN:a", Forecast.of(np.array([345.0]), None, 0.2), 280.0, 410.0)]
    assert rules.r8_target(0.5, good * 4, [False] * 4, protocol).verdict == "passed"
    assert rules.r8_target(math.nan, good * 4, [False] * 4, protocol).verdict == "failed"
    bad = rules.r8_target(0.5, good * 4, [False] * 4, protocol, invalid=["LAN: too few members"])
    assert bad.verdict == "failed" and "too few members" in bad.says
