"""The walk-forward reporting layer, on fictional series with known answers."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from serac.models.watch import backtest
from serac.models.watch.aggregate import epoch_plus
from serac.models.watch.anomaly import Tier, UnitScore, UnitSeries, walk_forward
from serac.models.watch.backtest import (
    monthly_steps,
    observability_breakdown,
    summarise_steps,
    tier_table,
)
from serac.models.watch.writeup import backtest_markdown, langtang_markdown

RNG = np.random.default_rng(99)


def test_monthly_steps_are_first_of_month_and_inclusive_of_the_end() -> None:
    steps = monthly_steps(datetime(2020, 6, 15, tzinfo=UTC), datetime(2020, 10, 1, tzinfo=UTC))
    assert [s.date().isoformat() for s in steps] == [
        "2020-07-01",
        "2020-08-01",
        "2020-09-01",
        "2020-10-01",
    ]


def test_monthly_steps_cross_a_year_boundary() -> None:
    steps = monthly_steps(datetime(2020, 11, 1, tzinfo=UTC), datetime(2021, 2, 1, tzinfo=UTC))
    assert [s.date().isoformat() for s in steps] == [
        "2020-11-01",
        "2020-12-01",
        "2021-01-01",
        "2021-02-01",
    ]


def test_monthly_steps_is_empty_when_the_window_is_inverted() -> None:
    assert monthly_steps(datetime(2021, 2, 1, tzinfo=UTC), datetime(2020, 2, 1, tzinfo=UTC)) == []


def _score(unit: str, tier: Tier) -> UnitScore:
    return UnitScore(
        unit_id=unit,
        tier=tier,
        score=3.5 if tier is Tier.watch else 1.0,
        velocity_mm_yr=12.0,
        acceleration_mm_yr2=1.0,
        z_velocity=1.0,
        z_acceleration=1.0,
        n_samples=40,
        median_coherence=0.6,
    )


def test_other_watch_count_excludes_the_target_when_the_target_is_at_watch() -> None:
    steps = [datetime(2020, 1, 1, tzinfo=UTC)]
    scored = [
        {
            "target": _score("target", Tier.watch),
            "a": _score("a", Tier.watch),
            "b": _score("b", Tier.quiet),
        }
    ]
    rows = summarise_steps(steps, scored, "target")
    assert rows[0].n_watch == 2
    assert rows[0].n_other_watch == 1


def test_other_watch_count_is_the_full_count_when_the_target_is_not_at_watch() -> None:
    steps = [datetime(2020, 1, 1, tzinfo=UTC)]
    scored = [
        {
            "target": _score("target", Tier.quiet),
            "a": _score("a", Tier.watch),
            "b": _score("b", Tier.watch),
        }
    ]
    rows = summarise_steps(steps, scored, "target")
    assert rows[0].n_watch == 2
    assert rows[0].n_other_watch == 2


def test_a_missing_target_reports_insufficient_data_not_quiet() -> None:
    rows = summarise_steps(
        [datetime(2020, 1, 1, tzinfo=UTC)], [{"a": _score("a", Tier.quiet)}], "not-present"
    )
    assert rows[0].target_tier is Tier.insufficient_data
    assert rows[0].as_dict()["target_score"] is None


def test_step_rows_round_trip_to_plain_json_types() -> None:
    rows = summarise_steps(
        [datetime(2020, 1, 1, tzinfo=UTC)], [{"t": _score("t", Tier.watch)}], "t"
    )
    payload = rows[0].as_dict()
    assert payload["step"] == "2020-01-01"
    assert payload["target_tier"] == "watch"
    assert payload["target_score"] == pytest.approx(3.5)


def _series(unit_id: str, *, sensitivity: float = 0.8, inside: bool = True) -> UnitSeries:
    t = np.arange(160, dtype=np.float64) * 12.0
    return UnitSeries(
        unit_id=unit_id,
        t_days=t,
        los_mm=RNG.normal(0.0, 1.0, size=t.size),
        coherence=np.full(t.size, 0.7),
        los_sensitivity_signed=sensitivity,
        inside_footprint=inside,
    )


def test_observability_separates_never_observable_units_from_quiet_ones() -> None:
    units = {
        "seen-1": _series("seen-1"),
        "seen-2": _series("seen-2"),
        "blind": _series("blind", sensitivity=0.05),
        "outside": _series("outside", inside=False),
    }
    scored = walk_forward(units, list(np.arange(760.0, 1500.0, 30.4)))
    breakdown = observability_breakdown(scored, units)
    assert breakdown["n_units"] == 4
    assert breakdown["units_never_observable"] == 2
    assert breakdown["units_observable_at_any_step"] == 2
    reasons = breakdown["final_step_insufficient_by_reason"]
    assert reasons["low_los_sensitivity"] == 1
    assert reasons["outside_footprint"] == 1
    assert breakdown["final_step_quiet_and_observed"] == 2


def test_observability_of_an_empty_walk_forward_is_not_a_crash() -> None:
    assert observability_breakdown([], {}) == {"n_steps": 0}


def test_units_scored_on_a_few_clear_pixels_or_lost_to_a_changed_set_are_counted() -> None:
    """A tier table shows neither: the first reads Quiet, the second reads like an outage."""
    n = 160
    los = np.full(n, np.nan)
    los[-10:] = 0.0
    units = {
        "clear": replace(_series("clear"), clear_fraction=0.9),
        "unknown": _series("unknown"),
        "mostly-laid-over": replace(_series("mostly-laid-over"), clear_fraction=0.06),
        "replaced": replace(_series("replaced"), los_mm=los, enough_pixels=np.ones(n, dtype=bool)),
    }
    scored = walk_forward(units, list(np.arange(760.0, 1500.0, 30.4)))
    breakdown = observability_breakdown(scored, units)
    assert breakdown["units_scored_with_under_half_their_pixels_clear"] == 1
    assert breakdown["final_step_quiet_with_under_half_their_pixels_clear"] == 1
    assert breakdown["units_ever_lost_to_a_changed_pixel_set"] == 1
    assert breakdown["unit_steps_insufficient_by_reason"]["pixel_set_changed"] == len(scored)
    assert breakdown["unit_steps_insufficient_by_reason"]["too_few_samples"] == 0
    payload = {"summary": {"observability": breakdown}, "steps": []}
    for text in (backtest_markdown(payload, {}), langtang_markdown(payload, breakdown, {})):
        assert "1 units were scored although more than half" in " ".join(text.split())


def test_the_tier_table_dates_the_last_measurement_behind_each_tier(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The samples end on 2019-03-24. On 1 June a unit is still scored on them, 69 days on."""
    units = {u: _series(u) for u in ("a", "b", "c")}
    units["never"] = replace(_series("never"), los_mm=np.full(160, np.nan))
    monkeypatch.setattr(backtest, "load_series", lambda *_: units)

    def last_values(as_of: datetime) -> dict[str, str | None]:
        rows = tier_table(data_dir=tmp_path, aoi_id="x", as_of=as_of)
        return {r["unit_id"]: r["last_value"] for r in rows if r["reason"] is None} | {
            r["unit_id"]: r["last_value"] for r in rows if r["unit_id"] == "never"
        }

    march, never = "2019-03-24", {"never": None}
    assert last_values(datetime(2019, 6, 1, tzinfo=UTC)) == dict.fromkeys("abc", march) | never
    # The tier of 15 January is that of the step on the first, so nothing later is dated.
    january = last_values(datetime(2018, 1, 15, tzinfo=UTC))
    assert january == dict.fromkeys("abc", "2017-12-23") | never


def test_the_tier_table_dates_the_last_restart_and_the_step_it_scores(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    segment = np.zeros(160, dtype=np.int32)
    segment[100:], segment[130:] = 1, 2
    units = {"whole": _series("whole"), "twice": replace(_series("twice"), segment=segment)}
    days = units["twice"].t_days
    first, second = (epoch_plus(float(days[i])).date().isoformat() for i in (100, 130))
    monkeypatch.setattr(backtest, "load_series", lambda *_: units)

    def rows(as_of: datetime) -> dict[str, dict[str, object]]:
        return {r["unit_id"]: r for r in tier_table(data_dir=tmp_path, aoi_id="x", as_of=as_of)}

    late = rows(datetime(2019, 1, 31, tzinfo=UTC))
    assert (late["whole"]["restarted"], late["twice"]["restarted"]) == (None, second)
    assert {r["scored_at"] for r in late.values()} == {"2019-01-01"}
    between = epoch_plus(float(days[120]))
    assert rows(between)["twice"]["restarted"] == first  # a later restart is not known yet


# -- the generated write-ups ----------------------------------------------------------------


@pytest.mark.parametrize("direction", ["ASCENDING", "DESCENDING"])
def test_the_writeups_do_not_repeat_the_v1_claims(direction: str) -> None:
    """The prose is a template, so a false sentence in it would be printed over any result."""
    summary = {
        "labelled_unit": "su-1",
        "n_steps": 3,
        "steps_by_target_tier": {"insufficient_data": 3},
        "final_step_reason": "low_los_sensitivity",
        "median_insufficient_units_per_step": 1.0,
    }
    payload = {"summary": summary, "steps": []}
    context = {"network_plan": {"flight_direction": direction, "path_number": 7}}
    for text in (
        backtest_markdown(payload, context),
        langtang_markdown(payload, {"n_units": 1}, context),
    ):
        flat = " ".join(text.split())
        assert "This is a re-analysis, not a blind test" in flat
        assert "The backtest as a whole is not causal" in flat
        assert "PREREGISTRATION_v2.md" in flat
        assert "proves" not in flat
        assert "MIN_PIXEL_TEMPORAL_COHERENCE" not in flat
    assert f"one {direction.lower()} track (path 7)" in backtest_markdown(payload, context)
