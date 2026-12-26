"""F1-F13 of config 0.4.0: the bounds, and that no rule holds on nothing.

SYNTHETIC rows, made up here. No number below is a result.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.config import REPAIRED_CONFIG_VERSION, config_for_version

CONFIG = config_for_version(REPAIRED_CONFIG_VERSION)
ORIGIN = datetime(2020, 1, 8, tzinfo=UTC)
Rows = dict[str, list[dict[str, Any]]]


def _synthetic(**changes: Any) -> Rows:
    """Every realisation of every geometry, all perfect, with `changes` made to each row."""
    return {
        event: [
            {
                "kind": kind,
                "duration_s": duration,
                "true_peak_n": force,
                "computed": True,
                "peak_over_truth": 1.0,
                "axis_bearing_error_deg": 5.0,
                "seismic_mass_over_truth": 1.0,
            }
            | changes
            for force in (v04.FAR_FORCES_N if event in v04.FAR else v04.NEAR_FORCES_N)
            for kind in v04.SHAPES
            for duration in v04.DURATIONS_S
            for _ in range(v04.N_SYNTHETIC_WINDOWS)
        ]
        for event in (*v04.NEAR, *v04.FAR)
    }


SYNTHETIC_RULES = (v04.rule_f2, v04.rule_f3, v04.rule_f4, v04.rule_f5, v04.rule_f6)


@pytest.mark.parametrize("rule", SYNTHETIC_RULES)
def test_a_synthetic_rule_holds_on_perfect_rows_and_breaks_on_none(rule: Any) -> None:
    assert rule(_synthetic()).holds
    empty: Rows = {event: [] for event in (*v04.NEAR, *v04.FAR)}
    assert not rule(empty).holds


@pytest.mark.parametrize("rule", SYNTHETIC_RULES[1:])
def test_a_rule_about_computed_forces_breaks_when_everything_refuses(rule: Any) -> None:
    assert not rule(_synthetic(computed=False)).holds


def _edit(rows: Rows, event: str, duration: float, **changes: Any) -> Rows:
    for row in rows[event]:
        if row["duration_s"] == duration:
            row.update(changes)
    return rows


def test_f2_judges_each_length_on_both_sides_except_the_shortest() -> None:
    for ratio, holds in ((0.849, False), (0.85, True), (1.15, True), (1.151, False)):
        rows = _edit(_synthetic(), v04.NEAR[1], 120.0, peak_over_truth=ratio)
        assert v04.rule_f2(rows).holds is holds
    assert v04.rule_f2(_edit(_synthetic(), v04.NEAR[1], 30.0, peak_over_truth=0.5)).holds
    assert not v04.rule_f2(_edit(_synthetic(), v04.NEAR[1], 30.0, peak_over_truth=1.2)).holds


def test_f3_and_f4_look_at_every_single_computed_force() -> None:
    near, far = _synthetic(), _synthetic()
    near[v04.NEAR[0]][-1]["peak_over_truth"] = 1.51
    far[v04.VIRTUAL][-1]["peak_over_truth"] = 0.66
    assert not v04.rule_f3(near).holds and v04.rule_f4(near).holds
    assert not v04.rule_f4(far).holds and v04.rule_f3(far).holds
    for duration, holds in ((30.0, True), (60.0, True), (90.0, False)):
        rows = _edit(_synthetic(), v04.CHAMOLI, duration, peak_over_truth=0.6)
        assert v04.rule_f4(rows).holds is holds


def test_f4_needs_both_geometries_at_every_length() -> None:
    assert not v04.rule_f4(_edit(_synthetic(), v04.VIRTUAL, 150.0, computed=False)).holds


def test_f5_wants_the_median_and_nine_in_ten() -> None:
    assert not v04.rule_f5(_synthetic(axis_bearing_error_deg=21.0)).holds
    rows = _synthetic()
    chosen = [r for r in rows[v04.NEAR[2]] if r["duration_s"] >= 60.0]
    for row in chosen[: len(chosen) // 10 + 1]:
        row["axis_bearing_error_deg"] = 180.0
    assert not v04.rule_f5(rows).holds


def test_f6_bounds() -> None:
    assert not v04.rule_f6(_synthetic(seismic_mass_over_truth=0.66)).holds
    assert not v04.rule_f6(_synthetic(seismic_mass_over_truth=1.51)).holds


def test_f1_needs_all_five_geometries() -> None:
    everywhere = dict.fromkeys((*v04.NEAR, *v04.FAR), 1e-9)
    assert v04.rule_f1(everywhere).holds
    assert not v04.rule_f1(everywhere | {v04.CHAMOLI: 0.01}).holds
    assert not v04.rule_f1({v04.CHAMOLI: 0.0}).holds


def test_f7_needs_enough_windows_and_no_false_alarm() -> None:
    def rows(n: int, computed: int = 0) -> list[dict[str, Any]]:
        return [{"usable": True, "computed": k < computed} for k in range(n)]

    pre = {event: rows(n) for event, n in v04.F7_PRE.items()}
    assert v04.rule_f7(rows(200), rows(1000, 2), pre).holds
    assert not v04.rule_f7(rows(199), rows(1000), pre).holds
    assert not v04.rule_f7(rows(200, 1), rows(1000), pre).holds
    assert not v04.rule_f7(rows(200), rows(1000, 3), pre).holds
    assert not v04.rule_f7(rows(200), rows(1000), pre | {v04.CHAMOLI: rows(19)}).holds
    assert not v04.rule_f7(rows(200), rows(1000), pre | {v04.CHAMOLI: rows(20, 1)}).holds


def test_f8_needs_every_earthquake_and_chamoli_refused() -> None:
    quiet = {event: [{"computed": False}] * n for event, n in v04.QUAKES.items()}
    assert v04.rule_f8(quiet, "failed").holds
    assert not v04.rule_f8(quiet, None).holds
    assert not v04.rule_f8(quiet, "computed").holds
    short = quiet | {"bingham-canyon-2013-1": [{"computed": False}]}
    assert not v04.rule_f8(short, "failed").holds


def test_the_event_rules() -> None:
    taan = "taan-fiord-2015"
    assert v04.rule_f9(dict.fromkeys(v04.NEAR, "computed")).holds
    assert not v04.rule_f9(dict.fromkeys(v04.NEAR, "computed") | {taan: "failed"}).holds
    assert v04.rule_f10(2.9e11, 77.0).holds
    assert not v04.rule_f10(3.1e11, 96.0).holds
    assert not v04.rule_f10(2e11, 117.0).holds
    assert not v04.rule_f10(None, None).holds
    masses = {e: (m, m, m) for e, m in v04.PUBLISHED_MASS_KG.items()}
    assert v04.rule_f11(masses).holds
    assert not v04.rule_f11(masses | {taan: None}).holds
    assert not v04.rule_f11(masses | {taan: (2.6e11, 1.0, 1.0)}).holds
    assert not v04.rule_f11(masses | {taan: (1.2e11, 3.1, 1.0)}).holds
    assert v04.rule_f12(dict.fromkeys(v04.NEAR, 1.5)).holds
    assert not v04.rule_f12(dict.fromkeys(v04.NEAR, 1.0) | {taan: None}).holds
    assert v04.rule_f13(7, [], []).holds
    assert not v04.rule_f13(6, [], []).holds
    assert not v04.rule_f13(7, ["lh/x"], []).holds
    assert not v04.rule_f13(7, [], ["lh/x"]).holds


def test_no_held_out_record_touches_one_the_exploration_used() -> None:
    last_explored = ORIGIN - timedelta(days=7, hours=6) + timedelta(hours=33)
    first = v04.held_out_week(v04.NEAR[0], ORIGIN, v04.INDEPENDENT_S)
    assert first[0] - timedelta(seconds=7260) > last_explored + timedelta(seconds=840)
    assert first[-1] <= ORIGIN - timedelta(hours=6)
    assert (first[1] - first[0]).total_seconds() == 7260 + 840
    before = v04.held_out_pre(v04.CHAMOLI, ORIGIN)
    last_explored = ORIGIN - timedelta(hours=8) + timedelta(minutes=70)
    assert before[0] - timedelta(seconds=7260) > last_explored + timedelta(seconds=840)
    assert len(before) == 20
    assert len(v04.held_out_week(v04.VIRTUAL, ORIGIN, v04.INDEPENDENT_S)) == 75
    for event in (*v04.NEAR, *v04.FAR):
        assert len(set(v04.synthetic_origins(event, ORIGIN))) == 10


def test_every_other_station_of_the_virtual_network_is_late() -> None:
    signs = [v04.virtual_delay_sign(key) for key in v04.VIRTUAL_STATIONS]
    assert signs == [-1, 1] * 6


@pytest.mark.parametrize("kind", v04.SHAPES)
@pytest.mark.parametrize("duration", v04.DURATIONS_S)
def test_every_synthetic_force_ends_at_rest(kind: str, duration: float) -> None:
    force = v04.shaped_force(kind, duration, 2e11, 135.0, CONFIG)
    assert np.linalg.norm(force, axis=0).max() == pytest.approx(2e11)
    assert np.abs(force.sum(axis=1)).max() < 0.05 * 2e11
    assert np.nonzero(np.linalg.norm(force, axis=0) > 1.0)[0][[0, -1]] == pytest.approx(
        [81, 80 + duration - 1], abs=2
    )
