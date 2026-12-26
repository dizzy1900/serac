"""The registered decision rules, each reached by evidence made up for the purpose."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.models.lfh.paths import decide
from serac.models.lfh.paths.correct import apply_delay
from serac.models.lfh.paths.decide import Evidence, Verdict, judge, paired_gain, score_event, worst
from serac.models.lfh.paths.protocol import load_protocol

PROTOCOL = load_protocol(Path(__file__).resolve().parents[4])
RULES = PROTOCOL["decision_rules"]
ORDER = PROTOCOL["methods"]["complexity_order"]

GOOD_FORCE = {
    "median_ratio": 1.0,
    "median_bearing_deg": 3.0,
    "median_duration": 1.0,
    "share_ratio_0.75_1.33": 0.95,
    "share_ratio_0.67_1.5": 0.98,
    "share_bearing_20": 0.95,
    "share_wrong": 0.0,
    "share_wrong_passing_floor": 0.0,
}
BAD_FORCE = {**GOOD_FORCE, "median_ratio": 1.9, "share_wrong": 0.8,
             "share_wrong_passing_floor": 0.9}  # fmt: skip


def _evidence(**changes: Any) -> Evidence:
    base = Evidence(
        retained_tier_a=12, regions=5,
        far_stations_with_3_events={"northwest": 2, "southeast": 3}, ambiguous_share=0.1,
        p90_abs_relative_s=4.0, median_abs_relative_s=2.0, narrow_median_over_period={30.0: 0.05},
        scatter_s={"A": 2.0, "B": 3.0}, station_amplitude={"A": 1.1}, loeo_none_vr=0.8,
        synthetic_measured=GOOD_FORCE,
    )  # fmt: skip
    return replace(base, **changes)


def _method(**changes: Any) -> dict[str, Any]:
    return {
        "loeo_vr": 0.8, "loeo_gain": 0.3, "loeo_p05": 0.1, "loro_vr": 0.75, "loro_gain": 0.25,
        "loro_p05": 0.05, "loro_median_abs_s": 2.0, "loro_p90_abs_s": 5.0,
        "near": {"share_improved": 0.8, "median_abs_s": 3.0}, **changes,
    }  # fmt: skip


LATE: dict[str, Any] = {
    "p90_abs_relative_s": 25.0,
    "median_abs_relative_s": 12.0,
    "loeo_none_vr": 0.3,
    "synthetic_measured": BAD_FORCE,
}


def test_small_delays_and_good_fits_are_adequate() -> None:
    assert judge(_evidence(), ORDER, RULES) == Verdict("PREM_ADEQUATE", ())


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"p90_abs_relative_s": 5.1}, "90th percentile"),
        ({"narrow_median_over_period": {30.0: 0.13}}, "at 30 s"),
        ({"loeo_none_vr": 0.59}, "variance"),
        ({"station_amplitude": {"A": 1.6}}, "A reads"),
        ({"synthetic_measured": None}, "not run"),
        ({"synthetic_measured": BAD_FORCE}, "synthetic force"),
    ],
)
def test_each_adequacy_condition_can_fail_alone(change: dict[str, Any], reason: str) -> None:
    found = judge(_evidence(**change), ORDER, RULES)
    assert found.verdict == "UNRESOLVED"
    assert any(reason in r for r in found.reasons)


def test_a_thin_sector_leaves_the_whole_unresolved_but_not_the_other_sector() -> None:
    thin = _evidence(far_stations_with_3_events={"northwest": 1, "southeast": 4})
    assert judge(thin, ORDER, RULES).verdict == "UNRESOLVED"
    assert judge(thin, ORDER, RULES, "northwest").verdict == "UNRESOLVED"
    assert judge(thin, ORDER, RULES, "southeast").verdict == "PREM_ADEQUATE"


def test_ambiguous_cycles_block_every_other_verdict() -> None:
    assert judge(_evidence(ambiguous_share=0.31), ORDER, RULES).verdict == "UNRESOLVED"


def test_the_simplest_winner_is_recommended() -> None:
    methods = {"sector_slowness": _method(loeo_gain=0.34), "uniform_slowness": _method()}
    evidence = _evidence(**LATE, methods=methods, synthetic_residual=GOOD_FORCE)
    assert judge(evidence, ORDER, RULES) == Verdict(
        "CORRECTION_RECOMMENDED", (), "uniform_slowness"
    )
    better = replace(evidence, versus={("sector_slowness", "uniform_slowness"): (0.08, 0.01)})
    assert judge(better, ORDER, RULES).method == "sector_slowness"


def test_a_recommendation_without_the_near_fold_says_so() -> None:
    evidence = _evidence(
        **LATE, methods={"gdm52": _method(near=None)}, synthetic_residual=GOOD_FORCE
    )
    found = judge(evidence, ORDER, RULES)
    assert found.verdict == "CORRECTION_RECOMMENDED"
    assert "untested" in found.reasons[0]


@pytest.mark.parametrize(
    "change",
    [
        {"loro_gain": 0.09},
        {"loro_p05": 0.0},
        {"loro_vr": 0.49},
        {"loro_vr": 0.6},
        {"loro_median_abs_s": 3.1},
        {"loro_p90_abs_s": 7.6},
        {"near": {"share_improved": 0.6, "median_abs_s": 3.0}},
        {"near": {"share_improved": 0.8, "median_abs_s": 5.1}},
    ],
)
def test_a_win_that_does_not_transfer_is_not_a_recommendation(change: dict[str, Any]) -> None:
    evidence = _evidence(
        **LATE, methods={"station_delay": _method(**change)}, synthetic_residual=GOOD_FORCE
    )
    assert judge(evidence, ORDER, RULES).verdict != "CORRECTION_RECOMMENDED"


def test_large_uncorrectable_delays_condemn_the_force_or_expect_refusal() -> None:
    assert judge(_evidence(**LATE), ORDER, RULES).verdict == "NOT_TRUSTWORTHY"
    refused = {**BAD_FORCE, "share_wrong_passing_floor": 0.2}
    safe = _evidence(**{**LATE, "synthetic_measured": refused})
    assert judge(safe, ORDER, RULES).verdict == "REFUSAL_EXPECTED"


def test_the_overall_verdict_is_the_worse() -> None:
    parts = [Verdict(v, ()) for v in ("PREM_ADEQUATE", "UNRESOLVED", "CORRECTION_RECOMMENDED")]
    assert worst(parts).verdict == decide.UNRESOLVED


def test_event_score_finds_one_shift_and_gain_for_all_channels() -> None:
    t = np.arange(1200.0)
    waves = [np.exp(-(((t - c) / 60.0) ** 2)) * np.sin(2 * np.pi * t / 40.0) for c in (400, 600)]
    late = [2.0 * apply_delay(w, 1.0, np.array([1.0]), np.array([9.5])) for w in waves]
    windows = [(200, 700), (350, 900)]
    found = score_event(late, waves, windows, dt=1.0)
    assert found.shift_s == pytest.approx(9.5)
    assert found.gain == pytest.approx(2.0, rel=0.01)
    assert found.score > 0.999
    # The event's freedom cannot absorb a difference between stations.
    split = [late[0], 2.0 * apply_delay(waves[1], 1.0, np.array([1.0]), np.array([29.5]))]
    assert score_event(split, waves, windows, dt=1.0).score < 0.6
    assert score_event(waves, waves, windows, dt=1.0, free=False).score == pytest.approx(1.0)


def test_paired_gain_pairs_by_event_and_repeats() -> None:
    better, worse = {"a": 0.5, "b": 0.7, "c": 0.6, "x": 9.0}, {"a": 0.2, "b": 0.5, "c": 0.2}
    found = paired_gain(better, worse, resamples=500, seed=1)
    assert found["n_events"] == 3
    assert found["median"] == pytest.approx(0.3)
    assert found == paired_gain(better, worse, resamples=500, seed=1)
    assert paired_gain({}, worse, resamples=10, seed=1)["median"] is None
