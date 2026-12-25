"""Scores on earthquakes left out, and the registered decision rules, as pure functions.

Nothing here reads a file or chooses a threshold: numbers come in with the protocol's
`decision_rules` and a verdict comes out with the reason for it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from serac.models.lfh.paths.correct import apply_delay

ADEQUATE = "PREM_ADEQUATE"
CORRECT = "CORRECTION_RECOMMENDED"
NOT_TRUSTWORTHY = "NOT_TRUSTWORTHY"
REFUSAL = "REFUSAL_EXPECTED"
UNRESOLVED = "UNRESOLVED"
#: From best to worst; the overall verdict is the worst of its parts.
SEVERITY = (ADEQUATE, CORRECT, UNRESOLVED, REFUSAL, NOT_TRUSTWORTHY)


# --- scoring ------------------------------------------------------------------------------


@dataclass(frozen=True)
class EventScore:
    """One held-out event under one method."""

    shift_s: float
    gain: float
    channel_vr: tuple[float, ...]

    @property
    def score(self) -> float:
        return float(np.median(self.channel_vr))


def score_event(
    observed: Sequence[np.ndarray],
    synthetic: Sequence[np.ndarray],
    windows: Sequence[tuple[int, int]],
    *,
    dt: float,
    max_shift_s: float = 30.0,
    free: bool = True,
) -> EventScore:
    """Variance reduction per channel with one time shift and one gain for the whole event.

    Both minimise the summed misfit energy over data energy. With `free=False` the shift is zero
    and the gain one.
    """
    half = np.array([1.0]), np.array([0.5 * dt])
    pairs = [(s, apply_delay(s, dt, *half)) for s in synthetic]
    cut = [d[a:b] for d, (a, b) in zip(observed, windows, strict=True)]
    power = [float(d @ d) for d in cut]
    if not cut or min(power) <= 0.0:
        raise ValueError("a scored channel needs a signal")
    steps = round(max_shift_s / (0.5 * dt)) if free else 0
    best: tuple[float, float, float, tuple[float, ...]] | None = None
    for step in range(-steps, steps + 1):
        whole, odd = divmod(step, 2)
        moved = []
        for pair, (a, b) in zip(pairs, windows, strict=True):
            row = np.zeros(b - a)
            low, high = a - whole, b - whole
            source = pair[odd]
            i, j = max(low, 0), min(high, source.size)
            row[i - low : j - low] = source[i:j]
            moved.append(row)
        cross = [float(d @ s) for d, s in zip(cut, moved, strict=True)]
        energy = [float(s @ s) for s in moved]
        gain = 1.0
        if free:
            top = sum(c / p for c, p in zip(cross, power, strict=True))
            gain = max(top / max(sum(e / p for e, p in zip(energy, power, strict=True)), 1e-300), 0)
        misfit = [
            (p - 2 * gain * c + gain * gain * e) / p
            for p, c, e in zip(power, cross, energy, strict=True)
        ]
        total = sum(misfit)
        if best is None or total < best[0]:
            best = (total, step * 0.5 * dt, gain, tuple(1.0 - m for m in misfit))
    assert best is not None
    return EventScore(best[1], best[2], best[3])


def paired_gain(
    method: Mapping[str, float], reference: Mapping[str, float], *, resamples: int, seed: int
) -> dict[str, float | int | None]:
    """Median over events of the score gain, with a bootstrap over events."""
    events = sorted(set(method) & set(reference))
    if not events:
        return {"n_events": 0, "median": None, "p05": None, "p95": None}
    gain = np.array([method[e] - reference[e] for e in events])
    rng = np.random.default_rng(seed)
    draws = np.median(gain[rng.integers(0, gain.size, (resamples, gain.size))], axis=1)
    return {
        "n_events": len(events),
        "median": float(np.median(gain)),
        "p05": float(np.percentile(draws, 5)),
        "p95": float(np.percentile(draws, 95)),
    }


# --- verdict ------------------------------------------------------------------------------


@dataclass
class Evidence:
    """Everything the rules read about one scope: a station sector, or all stations.

    `None` means it could not be computed; a condition that needs it is then not met.
    """

    retained_tier_a: int
    regions: int
    far_stations_with_3_events: dict[str, int]  # sector -> count
    ambiguous_share: float | None
    p90_abs_relative_s: float | None
    median_abs_relative_s: float | None
    narrow_median_over_period: dict[float, float]  # periods with enough measurements
    scatter_s: dict[str, float]  # station (and wave) -> 1.4826 MAD between events
    station_amplitude: dict[str, float]
    loeo_none_vr: float | None
    #: method -> "loeo_vr", "loeo_gain", "loeo_p05", "loro_vr", "loro_gain", "loro_p05",
    #: "loro_median_abs_s", "loro_p90_abs_s", and "near" (None when it could not be run)
    methods: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: gain of one method over another: (better, simpler) -> (median, p05), leave-one-event-out
    versus: dict[tuple[str, str], tuple[float, float]] = field(default_factory=dict)
    synthetic_measured: dict[str, float] | None = None
    synthetic_residual: dict[str, float] | None = None


@dataclass(frozen=True)
class Verdict:
    verdict: str
    reasons: tuple[str, ...]
    method: str | None = None


def _within(value: float | None, limits: Sequence[float]) -> bool:
    return value is not None and limits[0] <= value <= limits[1]


def _at_most(value: float | None, limit: float) -> bool:
    return value is not None and value <= limit


def floor_reasons(evidence: Evidence, rule: Mapping[str, Any], sector: str | None) -> list[str]:
    """Why the evidence floor is not met; empty when it is. `sector` None means overall."""
    out = []
    if evidence.retained_tier_a < rule["min_retained_tier_a_events"]:
        out.append(
            f"{evidence.retained_tier_a} tier-A events retained, "
            f"{rule['min_retained_tier_a_events']} needed"
        )
    if evidence.regions < rule["min_regions_with_a_retained_event"]:
        out.append(
            f"{evidence.regions} source regions, {rule['min_regions_with_a_retained_event']} needed"
        )
    counts = evidence.far_stations_with_3_events
    sectors = [sector] if sector else ["northwest", "southeast"]
    for name in sectors:
        if counts.get(name, 0) < rule["min_such_stations_per_sector"]:
            out.append(
                f"{counts.get(name, 0)} far station(s) with 3 or more events in the {name} sector, "
                f"{rule['min_such_stations_per_sector']} needed"
            )
    if sector is None and sum(counts.values()) < rule["min_far_stations_with_3_events"]:
        out.append(
            f"{sum(counts.values())} far stations with 3 or more events, "
            f"{rule['min_far_stations_with_3_events']} needed"
        )
    return out


def winners(evidence: Evidence, order: Sequence[str], rule: Mapping[str, Any]) -> list[str]:
    """Methods that beat no correction on left-out events, simplest first."""
    margin = rule["over_none"]
    return [
        name
        for name in order
        if name in evidence.methods
        and evidence.methods[name]["loeo_gain"] is not None
        and evidence.methods[name]["loeo_gain"] >= margin["median_vr_gain"]
        and evidence.methods[name]["loeo_p05"] > margin["bootstrap_p05_gain_above"]
    ]


def not_adequate(evidence: Evidence, order: Sequence[str], rules: Mapping[str, Any]) -> list[str]:
    """Which conditions of "PREM is adequate" fail; empty when it is adequate."""
    rule = rules["PREM_ADEQUATE"]["all_of"]
    out = []
    if not _at_most(evidence.p90_abs_relative_s, rule["p90_abs_relative_delay_s_at_most"]):
        out.append(f"90th percentile of |relative delay| is {_show(evidence.p90_abs_relative_s)} s")
    limit = rule["median_abs_narrow_relative_delay_over_period_at_most"]
    for period, value in sorted(evidence.narrow_median_over_period.items()):
        if value > limit:
            out.append(f"median |relative delay| at {period:g} s is {value:.2f} of the period")
    won = winners(evidence, order, rules["win_margin"])
    if won:
        out.append(f"{won[0]} beats no correction on left-out events")
    if evidence.loeo_none_vr is None or (
        evidence.loeo_none_vr < rule["loeo_median_vr_under_none_at_least"]
    ):
        out.append(f"PREM explains {_show(evidence.loeo_none_vr)} of the variance")
    for station, value in sorted(evidence.station_amplitude.items()):
        if not _within(value, rule["station_relative_amplitude_within"]):
            out.append(f"{station} reads {value:.2f} times the other stations")
    synthetic = evidence.synthetic_measured
    wanted = rule["synthetic_at_measured_delays"]
    if synthetic is None:
        out.append("the synthetic force test was not run")
    elif not (
        _within(synthetic["median_ratio"], wanted["median_peak_force_ratio_within"])
        and _at_most(synthetic["median_bearing_deg"], wanted["median_bearing_error_deg_at_most"])
        and _within(synthetic["median_duration"], wanted["median_duration_ratio_within"])
        and synthetic["share_ratio_0.75_1.33"] >= 0.9
        and synthetic["share_bearing_20"] >= 0.9
    ):
        out.append("a synthetic force is not recovered closely enough at the measured delays")
    return out


def not_recommended(
    evidence: Evidence, method: str, rules: Mapping[str, Any]
) -> tuple[list[str], bool]:
    """Failed conditions for one winning method, and whether the near fold could be run."""
    rule = rules["CORRECTION_RECOMMENDED"]["all_of"]
    m = evidence.methods[method]
    out = []
    if m["loro_gain"] is None or m["loro_gain"] < rule["loro_median_vr_gain_at_least"]:
        out.append(f"gain with a region left out is {_show(m['loro_gain'])}")
    elif m["loro_p05"] <= rule["loro_bootstrap_p05_gain_above"]:
        out.append(f"5th percentile of that gain is {_show(m['loro_p05'])}")
    if m["loro_vr"] is None or m["loro_vr"] < rule["loro_median_vr_at_least"]:
        out.append(f"variance reduction with a region left out is {_show(m['loro_vr'])}")
    elif m["loeo_vr"] - m["loro_vr"] > rule["loro_median_vr_not_below_loeo_by_more_than"]:
        out.append("skill falls when a whole region is left out")
    residual = rule["loro_residual_relative_delay_s"]
    if not (
        _at_most(m["loro_median_abs_s"], residual["median_abs_at_most"])
        and _at_most(m["loro_p90_abs_s"], residual["p90_abs_at_most"])
    ):
        out.append(
            f"residual delay {_show(m['loro_median_abs_s'])} s median, "
            f"{_show(m['loro_p90_abs_s'])} s at the 90th percentile"
        )
    near, fold = m.get("near"), rule["near_fold"]
    if near is not None and not (
        near["share_improved"] >= fold["share_of_channels_with_vr_gain_at_least"]
        and _at_most(near["median_abs_s"], fold["median_abs_residual_relative_delay_s_at_most"])
    ):
        out.append("it fails at the sources nearest Langtang")
    synthetic, wanted = evidence.synthetic_residual, rule["synthetic_at_residual_delays"]
    if synthetic is None:
        out.append("the synthetic force test at residual delays was not run")
    elif not (
        _within(synthetic["median_ratio"], wanted["median_peak_force_ratio_within"])
        and synthetic["share_ratio_0.67_1.5"] >= 0.9
        and _at_most(synthetic["median_bearing_deg"], wanted["median_bearing_error_deg_at_most"])
    ):
        out.append("a synthetic force is not recovered closely enough at the residual delays")
    return out, near is not None


def judge(
    evidence: Evidence, order: Sequence[str], rules: Mapping[str, Any], sector: str | None = None
) -> Verdict:
    """The registered order: floor, adequate, correction, not trustworthy, else unresolved."""
    missing = floor_reasons(evidence, rules["evidence_floor"], sector)
    if missing:
        return Verdict(UNRESOLVED, tuple(missing))
    if evidence.ambiguous_share is not None and evidence.ambiguous_share > 0.30:
        return Verdict(
            UNRESOLVED,
            (f"{evidence.ambiguous_share:.0%} of far measurements at 30 s and shorter have an "
             "unresolved cycle",),
        )  # fmt: skip
    failed = not_adequate(evidence, order, rules)
    if not failed:
        return Verdict(ADEQUATE, ())
    won = winners(evidence, order, rules["win_margin"])
    margin = rules["win_margin"]["over_next_simpler_winner"]
    chosen: str | None = None
    for name in won:
        if chosen is None:
            chosen = name
            continue
        gain, p05 = evidence.versus.get((name, chosen), (0.0, 0.0))
        if gain >= margin["median_vr_gain"] and p05 > margin["bootstrap_p05_gain_above"]:
            chosen = name
    why: list[str] = []
    if chosen is not None:
        why, near_ran = not_recommended(evidence, chosen, rules)
        if not why:
            note = () if near_ran else (
                "for trial; transfer to Langtang's own source region untested",
            )  # fmt: skip
            return Verdict(CORRECT, note, chosen)
        why = [f"{chosen} wins on left-out events but {reason}" for reason in why]
    rule = rules["NOT_TRUSTWORTHY"]["all_of"]
    large = evidence.median_abs_relative_s is not None and (
        evidence.median_abs_relative_s >= rule["any_of"]["median_abs_relative_delay_s_at_least"]
    )
    scattered = bool(evidence.scatter_s) and (
        np.mean([v >= 5.0 for v in evidence.scatter_s.values()])
        >= rule["any_of"]["share_of_far_stations_with_between_event_scatter_s_at_least_5"]
    )
    synthetic = evidence.synthetic_measured
    if (large or scattered) and synthetic is not None:
        limits = rule["synthetic_at_measured_delays"]
        if synthetic["share_wrong"] >= limits["share_at_least"]:
            passes = synthetic["share_wrong_passing_floor"]
            published = passes >= limits["and_share_of_those_passing_m2_floor_at_least"]
            return Verdict(NOT_TRUSTWORTHY if published else REFUSAL, tuple([*failed, *why]))
    return Verdict(UNRESOLVED, tuple([*failed, *why, "none of the other verdicts applies"]))


def worst(verdicts: Sequence[Verdict]) -> Verdict:
    return max(verdicts, key=lambda v: SEVERITY.index(v.verdict))


def _show(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.2f}"
