"""The pre-seal rules of config 0.3.0, on made-up outcomes. Every number here is SYNTHETIC.

A rule that cannot fail proves nothing, so each one is shown failing for its own reason.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any

import numpy as np
import pytest

from serac.models.lfh import acceptance as acc
from serac.models.lfh.config import CANDIDATE_CONFIG_VERSION, config_for_version
from serac.models.lfh.waveforms import StationChannel, bandpass

V03 = config_for_version(CANDIDATE_CONFIG_VERSION)
ORIGIN = datetime(2020, 1, 1, 6, 0, 0, tzinfo=UTC)
SETS = ("a", "b", "c", "d")


def _row(*, usable: bool = True, computed: bool = False, inverted: bool = False) -> dict[str, Any]:
    row: dict[str, Any] = {"usable": usable, "computed": computed, "passed": []}
    if inverted or computed:
        row |= {"variance_reduction": 0.3, "prediction_variance_reduction": 0.1}
        row["passed"] = ["R1", "R2"]
    return row


def _pre(computed_in: str = "") -> dict[str, list[dict[str, Any]]]:
    return {s: [_row(computed=s == computed_in and k == 0) for k in range(40)] for s in SETS}


def test_trial_origins_cover_what_the_pre_registration_says() -> None:
    week = acc.week_origins(ORIGIN)
    assert len(week) == 672
    assert week[0] == ORIGIN - timedelta(hours=6)
    assert week[-1] > ORIGIN - timedelta(days=7, hours=6)
    assert {a - b for a, b in pairwise(week)} == {timedelta(seconds=900)}
    pre = acc.pre_origins(ORIGIN)
    assert (len(pre), pre[0], pre[-1]) == (
        40,
        ORIGIN - timedelta(hours=8),
        ORIGIN - timedelta(hours=1),
    )


def test_p1_allows_two_in_a_thousand_and_no_more() -> None:
    week = [_row(computed=k < 4) for k in range(2000)]
    assert acc.rule_p1(week, _pre()).holds
    assert not acc.rule_p1([_row(computed=k < 5) for k in range(2000)], _pre()).holds
    assert not acc.rule_p1(week, _pre("c")).holds, "none may compute before a multiband set"
    assert not acc.rule_p1(week[:1499], _pre()).holds, "too few usable windows is not a pass"
    unusable = [_row(usable=k < 1499) for k in range(2000)]
    assert not acc.rule_p1(unusable, _pre()).holds
    three_sets = {k: v for k, v in _pre().items() if k != "d"}
    assert not acc.rule_p1(week, three_sets).holds


def test_p2_needs_every_window_run_and_none_computed() -> None:
    quiet = [_row(inverted=True)]
    assert acc.rule_p2(quiet * 134, quiet * 40, True).holds
    assert not acc.rule_p2(quiet * 133, quiet * 40, True).holds
    assert not acc.rule_p2(quiet * 134, quiet * 39, True).holds
    assert not acc.rule_p2(quiet * 134, quiet * 40, False).holds
    assert not acc.rule_p2([*quiet * 133, _row(computed=True)], quiet * 40, True).holds


def test_p3_needs_all_three() -> None:
    assert acc.rule_p3(dict.fromkeys("abc", "computed")).holds
    assert not acc.rule_p3({"a": "computed", "b": "computed", "c": "failed"}).holds
    assert not acc.rule_p3({"a": "computed"}).holds


@pytest.mark.parametrize(
    ("peak", "bearing", "holds"),
    [
        (2e11, 96.0, True),
        (3e11, 116.0, True),
        (2e11 / 1.5, 76.0, True),
        (3.01e11, 96.0, False),
        (1.33e11, 96.0, False),
        (2e11, 116.5, False),
        (2e11, 456.0, True),
        (2e11, 276.0, False),
        (None, None, False),
    ],
)
def test_p4_bounds(peak: float | None, bearing: float | None, holds: bool) -> None:
    assert acc.rule_p4(peak, bearing).holds is holds


def test_p5_judges_each_set_and_every_computed_far_realisation() -> None:
    near = {(s, f): [0.9, 1.0, 1.1] for s in "abc" for f in acc.P5_NEAR_FORCES_N}
    assert acc.rule_p5(near, [1.4, 0.7], 60).holds
    assert acc.rule_p5(near, [], 60).holds, "refusing every far realisation is allowed"
    assert not acc.rule_p5(near, [1.0, 1.51], 60).holds
    assert not acc.rule_p5(near | {("a", 5e10): [1.2, 1.2, 1.0]}, [], 60).holds
    assert not acc.rule_p5(near | {("a", 5e10): []}, [], 60).holds, "nothing inverted, no pass"
    assert not acc.rule_p5(near, [], 0).holds, "the far runs must have been made"


def test_p6_bounds() -> None:
    assert acc.rule_p6({"a": 0.67, "b": 1.28, "c": 1.5}).holds
    assert not acc.rule_p6({"a": 0.66, "b": 1.0, "c": 1.0}).holds
    assert not acc.rule_p6({"a": None, "b": 1.0, "c": 1.0}).holds


def test_the_bound_on_a_zero_count_is_the_rule_of_three() -> None:
    assert acc.upper_bound_95(0, 2000) == pytest.approx(3.0 / 2000, rel=0.01)
    assert acc.upper_bound_95(0, 0) == 1.0


def test_a_synthetic_signal_is_added_before_the_filter_and_only_after_origin() -> None:
    rng = np.random.default_rng(0)
    record = 1e-8 * rng.normal(size=8101)
    channel = StationChannel(
        key="XX.AAA..LHZ",
        network="XX",
        station="AAA",
        location="",
        channel="LHZ",
        component="Z",
        latitude=0.0,
        longitude=0.0,
        distance_deg=1.0,
        azimuth_deg=0.0,
        data=np.zeros(901),
        broadband=np.zeros(901),
        sampling_rate_hz=1.0,
        response_removed=True,
        record=record,
        window_index=7140,
    )
    kernel = np.zeros((3, 901))
    kernel[2, 30:60] = 1e-18
    quiet = acc.add_synthetic(channel, kernel, np.zeros((3, 301)), V03)
    loud = acc.add_synthetic(channel, kernel, acc.synthetic_force(2e11, V03), V03)
    np.testing.assert_allclose(quiet.data, bandpass(record, dt=1.0, config=V03)[7140:8041])
    np.testing.assert_array_equal(channel.record, record)
    assert loud.record is not None and loud.rms > 5 * quiet.rms
    np.testing.assert_array_equal(loud.record[:7140], record[:7140])
    assert loud.noise_rms == pytest.approx(quiet.noise_rms, rel=0.02)
    assert replace(loud, data=quiet.data).signal_to_noise < 2.0


def test_the_synthetic_force_has_the_stated_peak_and_length() -> None:
    force = acc.synthetic_force(5e10, V03)
    size = np.linalg.norm(force, axis=0)
    assert size.max() == pytest.approx(5e10)
    active = np.nonzero(size > 1e-6 * size.max())[0]
    assert active[0] > V03.source_lead_s and 85 <= np.ptp(active) <= 90
