"""The acceptance rules R1 to R7 of section 10, and R8 of section 15.

Each rule takes scores already computed and returns a verdict with its reasons. Thresholds come
from the protocol, never from here. A site that was blocked, or that failed R1 for any reason, is a
miss in R2 and a loss in R3 to R7: a site cannot be dropped, or counted as a success, by failing to
run properly. R3 and R4 average over sites, so they are also told what an invalid site scored:
failing R1 must not take a bad score out of the mean. The other rules are given `None` for it.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from serac.benchmark.scoring import Forecast, skill


class Verdict(StrEnum):
    passed = "passed"
    inconclusive = "inconclusive"
    failed = "failed"
    not_evaluated = "not evaluated"
    """Something it needs is missing. Only R8 can end this way: a site that is missing is a miss."""


@dataclass(frozen=True)
class Outcome:
    rule: str
    verdict: Verdict
    says: str
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Validity:
    """What R1 needs to know about one site's runs."""

    effective_sample_size: float
    edge_weight: float
    time_limit_weight: float
    stopping_endpoint: bool
    resolution_error_ln: float


def r1_validity(site: str, v: Validity, protocol: Mapping[str, Any]) -> Outcome:
    """Any failure makes the site invalid; `usable` is what the later rules go by.

    Each check asks whether the limit is kept, and not whether it is broken, because every
    comparison with NaN is false: an input that could not be computed must fail.
    """
    limits = protocol["validity"]
    problems = []
    if not v.effective_sample_size >= limits["min_effective_sample_size_prediction"]:
        problems.append(f"effective sample size {v.effective_sample_size:.0f}")
    if not v.edge_weight < limits["max_weight_touching_terrain_edge"]:
        problems.append(f"{v.edge_weight:.0%} of weight reached the terrain edge")
    still_moving_max = limits["max_weight_censored_by_time_limit"]
    if v.stopping_endpoint and not v.time_limit_weight < still_moving_max:
        problems.append(f"{v.time_limit_weight:.0%} of weight still moving at the time limit")
    gap = abs(v.resolution_error_ln)
    if not gap <= limits["resolution_agreement_ln_limit"]:
        problems.append(f"coarse and fine runs differ by {gap:.2f} in ln units")
    if problems:
        return Outcome("R1", Verdict.failed, f"{site}: " + "; ".join(problems), {"usable": False})
    if not gap <= limits["resolution_agreement_ln_ok"]:
        return Outcome(
            "R1",
            Verdict.inconclusive,
            f"{site}: grid error {gap:.2f} is carried in the blur",
            {"usable": True},
        )
    return Outcome("R1", Verdict.passed, f"{site}: valid", {"usable": True})


def r2_calibration(misses: Mapping[str, bool | None], protocol: Mapping[str, Any]) -> Outcome:
    """`misses[site]`: did the primary observation fall outside the 90% interval?"""
    limits = protocol["acceptance"]["R2_calibration"]
    _all_sites(misses, protocol)
    missed = sorted(s for s, m in misses.items() if m is None or m)
    n = len(missed)
    if n <= limits["not_rejected_max_misses"]:
        verdict = Verdict.passed
    elif n >= limits["rejected_min_misses"]:
        verdict = Verdict.failed
    else:
        verdict = Verdict.inconclusive
    return Outcome("R2", verdict, f"{n} of {len(misses)} outside the interval", {"missed": missed})


@dataclass(frozen=True)
class Graded:
    """How one forecast did on one observation."""

    score: float
    """Ranked probability score, ln units."""
    median_error: float
    """How far the median lies outside the observed interval, ln units; zero inside it."""


def best_baseline(baselines: Mapping[str, Graded]) -> Graded:
    return min(baselines.values(), key=lambda graded: graded.score)


def wins_over(ours: Graded, baselines: Mapping[str, Graded]) -> bool:
    """Whether a site is won, in the sense of R3."""
    best = best_baseline(baselines)
    return ours.score < best.score and ours.median_error <= best.median_error


def r3_skill(
    model: Mapping[str, Graded | None],
    baselines: Mapping[str, Mapping[str, Graded]],
    protocol: Mapping[str, Any],
    *,
    invalid: Collection[str] = (),
) -> Outcome:
    """`baselines[site]` holds every baseline of that site's primary family.

    B6 is not among them; it is the subject of R4 (AMENDMENTS.md, C10). A site is won when the
    score is better than every baseline's and the median is no further out than that of the
    baseline with the best score, so that a site cannot be won by being vaguer alone.

    `None` is a site that was never run, and `invalid` names those that ran and failed R1. Neither
    can win. The mean counts them as in `r4_learning`. It cannot change the verdict, because the
    mean is only looked at when every site has been won.
    """
    limits = protocol["acceptance"]["R3_skill"]
    _all_sites(model, protocol)
    wins, gains = [], []
    for site, ours in model.items():
        best = best_baseline(baselines[site])
        gain = 0.0 if ours is None else skill(ours.score, best.score)
        gains.append(min(gain, 0.0) if site in invalid else gain)
        if ours is None or site in invalid:
            continue
        if wins_over(ours, baselines[site]):
            wins.append(site)
    mean = sum(gains) / len(gains)
    n = len(wins)
    detail = {"wins": sorted(wins), "mean_skill": mean}
    if n >= limits["supported_wins"] and mean >= limits["min_mean_skill"]:
        return Outcome("R3", Verdict.passed, "beats every baseline at every site", detail)
    if n <= limits["refuted_max_wins"]:
        return Outcome("R3", Verdict.failed, "baselines are at least as good", detail)
    says = "suggestive" if n >= limits["suggestive_wins"] else "not shown"
    return Outcome("R3", Verdict.inconclusive, says, detail)


def r4_learning(
    model: Mapping[str, float | None],
    flat: Mapping[str, float | None],
    protocol: Mapping[str, Any],
    *,
    invalid: Collection[str] = (),
) -> Outcome:
    """`None` is a site that was never run. `invalid` names those that ran and failed R1.

    An invalid site adds the lesser of its skill and zero, so it can lower the mean and never raise
    it or win. A site that was never run has no skill, adds zero, and cannot win either.
    """
    limits = protocol["acceptance"]["R4_learning"]
    _all_sites(model, protocol)
    gains = {}
    for site, score in model.items():
        other = flat[site]
        gain = 0.0 if score is None or other is None else skill(score, other)
        gains[site] = min(gain, 0.0) if site in invalid else gain
    wins = sorted(site for site, gain in gains.items() if gain > 0)
    mean = sum(gains.values()) / len(gains)
    ok = len(wins) >= limits["min_wins_over_flat_prior"] and mean > limits["min_mean_skill"]
    return Outcome(
        "R4",
        Verdict.passed if ok else Verdict.failed,
        "other sites inform the forecast" if ok else "other sites are not shown to inform it",
        {"wins": wins, "mean_skill": mean},
    )


@dataclass(frozen=True)
class ArrivalCheck:
    transect: str
    forecast: Forecast | None
    low_s: float
    high_s: float


def r5_no_late_surprises(checks: Sequence[ArrivalCheck], protocol: Mapping[str, Any]) -> Outcome:
    q = protocol["acceptance"]["R5_dangerous_miss"]["quantile"]
    allowed = protocol["acceptance"]["R5_dangerous_miss"]["allowed_at_primary_arrival_transects"]
    late = [c.transect for c in checks if c.forecast is None or c.high_s < c.forecast.quantile(q)]
    ok = len(late) <= allowed
    return Outcome(
        "R5",
        Verdict.passed if ok else Verdict.failed,
        "no arrival came before the forecast allowed" if ok else "the model warns late",
        {"late": late},
    )


def r6_arrival_accuracy(checks: Sequence[ArrivalCheck], protocol: Mapping[str, Any]) -> Outcome:
    limits = protocol["acceptance"]["R6_arrival"]
    problems = []
    for c in checks:
        if c.forecast is None:
            problems.append(f"{c.transect}: not run, or its site failed R1")
            continue
        low, median, high = (c.forecast.quantile(p) for p in (0.05, 0.5, 0.95))
        middle = 0.5 * (c.low_s + c.high_s)
        factor = limits["median_within_factor"]
        if not middle / factor <= median <= middle * factor:
            problems.append(f"{c.transect}: median {median:.0f} s against {middle:.0f} s")
        if not high <= limits["max_interval_ratio"] * low:
            problems.append(f"{c.transect}: interval {low:.0f} to {high:.0f} s is too wide")
    return Outcome(
        "R6",
        Verdict.failed if problems else Verdict.passed,
        "; ".join(problems) or "arrivals within the stated accuracy",
    )


def r7_footprint(
    blatten: float | None,
    blatten_b3: float,
    chamoli_pairs: float | None,
    chamoli_b3: float,
    protocol: Mapping[str, Any],
) -> Outcome:
    limits = protocol["acceptance"]["R7_footprint"]
    if blatten is None or chamoli_pairs is None:
        return Outcome("R7", Verdict.failed, "a footprint was not run, or its site failed R1")
    problems = []
    if not skill(blatten, blatten_b3) > limits["blatten_brier_skill_over_area_scaling_min"]:
        problems.append("Blatten footprint does not beat B3")
    if not chamoli_pairs < limits["chamoli_boundary_brier_max"]:
        problems.append("Chamoli trimlines no better than a coin flip")
    if not chamoli_pairs < chamoli_b3:
        problems.append("Chamoli trimlines do not beat B3")
    return Outcome(
        "R7", Verdict.failed if problems else Verdict.passed, "; ".join(problems) or "beats B3"
    )


def r8_target(
    reaches_last_in_6h: float,
    checks: Sequence[ArrivalCheck],
    missed: Sequence[bool],
    protocol: Mapping[str, Any],
    *,
    invalid: Sequence[str] = (),
) -> Outcome:
    """Consistency with Langtang, whose outcome was known in advance. Never called validation.

    `invalid` says what is wrong with the forecast's own runs, if anything. As for the six sites
    (AMENDMENTS.md, A16), a run that failed to work properly cannot count as a success.
    """
    limits = protocol["acceptance"]["R8_target"]
    late = r5_no_late_surprises(checks, protocol).detail["late"]
    problems = list(invalid)
    if not reaches_last_in_6h >= limits["min_probability_reaching_last_transect_in_6h"]:
        problems.append(f"only {reaches_last_in_6h:.1%} reaches the last transect in six hours")
    if sum(missed) > limits["max_transects_outside_interval"]:
        problems.append(f"{sum(missed)} of {len(missed)} transects outside the interval")
    if len(late) > limits["dangerous_misses_allowed"]:
        problems.append("earlier than the forecast allows at " + ", ".join(late))
    return Outcome(
        "R8",
        Verdict.failed if problems else Verdict.passed,
        "; ".join(problems) or "the event-informed prior does not exclude what happened",
    )


def settle(cases: Mapping[str, Outcome]) -> Outcome:
    """One verdict from the same rule checked under every reading of a contested observation.

    `cases[""]` is the outcome with every interval as recorded. A rule passes only if it passes
    in every case and fails only if it fails in every case. Otherwise the answer depends on which
    source is right, and that is what is reported.
    """
    recorded = cases[""]
    verdicts = {name: o.verdict for name, o in cases.items()}
    if len(cases) == 1:
        return recorded
    detail = {**recorded.detail, "by_reading": {n: v.value for n, v in verdicts.items() if n}}
    if len(set(verdicts.values())) == 1:
        return Outcome(recorded.rule, recorded.verdict, recorded.says, detail)
    says = "depends on which reading of a contested observation is right; as recorded: "
    return Outcome(recorded.rule, Verdict.inconclusive, says + recorded.says, detail)


def _all_sites(given: Mapping[str, Any], protocol: Mapping[str, Any]) -> None:
    if set(given) != set(protocol["sites"]):
        raise ValueError(f"every site must be present, run or not; got {sorted(given)}")
