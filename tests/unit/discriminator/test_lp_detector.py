"""M1 v2's detector and scoring rules on made-up signals. Every record here is synthetic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from serac.models.discriminator import longperiod as lp
from serac.models.discriminator import lp_evaluate as ev
from serac.models.discriminator.lp_detector import (
    CATALOGUE_DELAY_S,
    Assessed,
    CatalogueQuake,
    ShortPeriodCheck,
    Thresholds,
    assess,
    check_short_period,
    episodes,
    masking_quake,
    reduce_record,
)
from serac.models.discriminator.lp_sites import KM_PER_DEGREE, Site, degrees_between
from serac.pipelines import m1v2_streams as ms
from serac.pipelines.m1v2_fetch import Quake, StreamSpec

SITES = [
    Site(network="XX", station=f"S{i}", latitude=lat, longitude=lon)
    for i, (lat, lon) in enumerate([(12.0, 1.0), (-13.0, 2.0), (3.0, 15.0), (-2.0, -16.0)])
]
ORIGIN = 7200
LOOSE = Thresholds(emergence_ratio=2.5, max_short_period_ratio=10.0, min_log10_long_over_short=-0.5)


def _packet_record(seed: int = 0, amplitude: float = 40.0, seconds: int = 9600) -> np.ndarray:
    """Noise at every site plus one 30 s wave packet leaving (1, 1) at ORIGIN at 3.3 km/s."""
    rng = np.random.default_rng(seed)
    out = rng.normal(size=(len(SITES), seconds))
    t = np.arange(seconds)
    for row, site in enumerate(SITES):
        km = degrees_between(1.0, 1.0, site.latitude, site.longitude) * KM_PER_DEGREE
        arrival = ORIGIN + km / 3.3 + 60
        out[row] += (
            amplitude * np.exp(-0.5 * ((t - arrival) / 30.0) ** 2) * np.sin(2 * np.pi * t / 30.0)
        )
    return out


def _triggers(samples: np.ndarray, ratio: float = 2.5) -> list[lp.Trigger]:
    grid = lp.source_grid(SITES, 0.0, 0.0)
    best, which = lp.scan(lp.site_scores(samples), grid, 3)
    return lp.triggers(best, which, grid, ratio)


def test_a_packet_moving_at_surface_wave_speed_is_found_near_its_time() -> None:
    found = _triggers(_packet_record(), 5.0)
    assert len(found) == 1
    km = np.mean([degrees_between(1, 1, s.latitude, s.longitude) for s in SITES]) * KM_PER_DEGREE
    first, last = ev.detection_window(float(km))
    assert first <= found[0].step * lp.STEP_S - ORIGIN <= last


def test_one_loud_site_is_not_enough() -> None:
    samples = np.random.default_rng(1).normal(size=(4, 9600))
    samples[0] = _packet_record()[0]
    assert not _triggers(samples, 5.0)


def test_the_score_does_not_use_samples_after_its_decision_delay() -> None:
    samples = _packet_record()
    grid = lp.source_grid(SITES, 0.0, 0.0)
    whole, _ = lp.scan(lp.site_scores(samples), grid, 3)
    cut = 8200
    part, _ = lp.scan(lp.site_scores(samples[:, :cut]), grid, 3)
    settled = int((cut - grid.decision_delay_s) // lp.STEP_S) - 1
    np.testing.assert_allclose(part[:settled], whole[:settled], atol=1e-6)


def test_a_five_second_gap_does_not_move_the_trigger() -> None:
    samples = _packet_record()
    before = _triggers(samples, 5.0)
    samples[:, 7000:7005] = np.nan
    after = _triggers(samples, 5.0)
    assert [t.step for t in after] == pytest.approx([t.step for t in before], abs=1)


@pytest.mark.parametrize("phase", [0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
def test_a_short_gap_is_interpolated_and_leaves_the_level_alone(phase: float) -> None:
    """Holding the last value put a step in the record at the end of every gap."""
    t = np.arange(9600)
    clean = 100.0 * np.sin(2 * np.pi * t / 60.0 + phase) + 0.05 * t
    holed = clean.copy()
    holed[7000:7005] = np.nan
    whole, gapped = lp.step_rms(clean), lp.step_rms(holed)
    np.testing.assert_allclose(gapped[690:760], whole[690:760], rtol=0.03)


def test_a_site_offline_for_an_hour_has_no_score() -> None:
    rms = lp.step_rms(np.where(np.arange(9600) > 5000, np.nan, 1.0) * np.ones(9600))
    assert np.isnan(rms[520:]).all()


def _segments(burst: float, *, at: float) -> dict[str, list]:  # type: ignore[type-arg]
    """20 Hz records with a 30 s wave at the packet's time and a 1 Hz burst `at` seconds."""
    out = {}
    fs, n = 20, 4200
    t = np.arange(n * fs) / fs
    for i, site in enumerate(SITES):
        x = np.random.default_rng(i).normal(size=t.size)
        x += 300 * np.exp(-0.5 * ((t - 2400) / 40.0) ** 2) * np.sin(2 * np.pi * t / 30.0)
        x += burst * np.exp(-0.5 * ((t - at) / 5.0) ** 2) * np.sin(2 * np.pi * t)
        segment = reduce_record(x, float(fs), 0.0)
        assert segment is not None
        out[site.key] = [segment]
    return out


TRIGGER = lp.Trigger(
    step=230, first_step=230, log10_emergence=1.0, latitude=0, longitude=0, speed_km_s=3.3
)


def test_a_quiet_long_period_packet_passes_and_a_burst_before_it_does_not() -> None:
    quiet = check_short_period(TRIGGER, SITES, _segments(0.0, at=1000), 2300.0)
    assert quiet.n_sites == 4 and quiet.passes(LOOSE)
    noisy = check_short_period(TRIGGER, SITES, _segments(200.0, at=1000), 2300.0)
    assert noisy.before_ratio is not None and noisy.before_ratio > 10.0
    assert not noisy.passes(LOOSE)


def test_short_period_energy_during_the_packet_fails_it() -> None:
    check = check_short_period(TRIGGER, SITES, _segments(200.0, at=2350), 2300.0)
    assert check.during_ratio is not None and check.during_ratio > 10.0
    assert not check.passes(LOOSE)


def test_the_check_reads_the_same_span_however_much_was_fetched() -> None:
    whole = _segments(0.0, at=1000)
    cut = {
        k: [type(v[0])(v[0].start_epoch, v[0].short[:2700], v[0].long[:2700])]
        for k, v in whole.items()
    }
    assert check_short_period(TRIGGER, SITES, whole, 2300.0) == check_short_period(
        TRIGGER, SITES, cut, 2300.0
    )


def test_the_mask_may_not_use_an_earthquake_before_the_catalogue_could() -> None:
    quake = CatalogueQuake("q", 1000.0, 0.0, 40.0, 5.5)
    assert masking_quake(2300.0, 1000.0 + CATALOGUE_DELAY_S - 1, 0, 0, [quake]) is None
    assert masking_quake(2300.0, 1000.0 + CATALOGUE_DELAY_S + 1, 0, 0, [quake]) is quake
    small = CatalogueQuake("s", 1000.0, 0.0, 40.0, 4.9)
    assert masking_quake(2300.0, 9000.0, 0, 0, [small]) is None


# --- scoring ----------------------------------------------------------------------------


def _alarm(onset: float, *, sites: int = 6, masked: str | None = None) -> Assessed:
    return Assessed(
        trigger=TRIGGER,
        onset_epoch=onset,
        decision_epoch=onset + 400.0,
        short_period=ShortPeriodCheck(
            n_sites=sites, during_ratio=2.0, before_ratio=2.0, log10_long_over_short=1.0
        ),
        masked_by=masked,
    )


def _stream(*alarms: Assessed, n_sites: int = 6, **kw: object) -> ev.EventStream:
    base: dict[str, object] = {
        "stream_id": "synthetic",
        "kind": "mass_movement",
        "n_sites": n_sites,
        "start_epoch": 0.0,
        "end_epoch": 9600.0,
        "origin_epoch": 7200.0,
        "mean_source_km": 1700.0,
        "triggers": list(alarms),
    }
    return ev.EventStream.model_validate(base | kw)


def test_an_alarm_in_the_window_is_a_detection_with_its_decision_time_as_latency() -> None:
    verdict = ev.judge(_stream(_alarm(7700.0)), LOOSE, use_mask=True)
    assert verdict.verdict == "detected" and verdict.latency_s == 900.0


def test_an_earlier_alarm_makes_a_later_one_worthless() -> None:
    verdict = ev.judge(_stream(_alarm(5000.0), _alarm(7700.0)), LOOSE, use_mask=True)
    assert verdict.verdict == "alarmed_before"
    assert verdict.pre_origin_alarms_s == [-2200.0]


def test_an_alarm_before_the_waves_could_arrive_is_not_a_detection() -> None:
    assert ev.judge(_stream(_alarm(7250.0)), LOOSE, use_mask=True).verdict == "alarmed_before"


def test_missing_broadband_never_helps_the_detector() -> None:
    assert ev.judge(_stream(_alarm(7700.0, sites=2)), LOOSE, use_mask=True).verdict == "missed"
    early = _stream(_alarm(5000.0, sites=2), _alarm(7700.0))
    assert ev.judge(early, LOOSE, use_mask=True).verdict == "alarmed_before"
    quake = _stream(_alarm(7700.0, sites=0), kind="earthquake")
    assert ev.quake_stream_alarms(quake, LOOSE, use_mask=True)


def test_too_few_sites_is_unscorable_and_the_mask_can_cost_a_detection() -> None:
    assert ev.judge(_stream(_alarm(7700.0), n_sites=3), LOOSE, use_mask=True).verdict == (
        "unscorable"
    )
    masked = _stream(_alarm(7700.0, masked="us1"))
    assert ev.judge(masked, LOOSE, use_mask=True).verdict == "missed"
    assert ev.judge(masked, LOOSE, use_mask=False).verdict == "detected"


def test_alarms_within_half_an_hour_are_one_episode() -> None:
    assert len(episodes([_alarm(0.0), _alarm(1000.0), _alarm(2700.0), _alarm(5000.0)])) == 2


def test_excused_spans_leave_both_the_count_and_the_exposure() -> None:
    stream = _stream(_alarm(5000.0), kind="background", excused=[(4000.0, 6000.0)])
    assert ev.background_episodes([stream], LOOSE, use_mask=True) == []
    assert stream.scored_days == pytest.approx(7600.0 / ev.DAY_S)


@pytest.mark.parametrize(("hits", "total", "passes"), [(12, 15, True), (15, 23, False)])
def test_the_registered_detection_counts(hits: int, total: int, passes: bool) -> None:
    assert (ev.clopper_pearson_lower(hits, total) >= 0.50) is passes


def test_six_alarms_in_120_days_pass_and_seven_do_not() -> None:
    six = [1] * 6 + [0] * 114
    assert ev.rate_upper_bound(six, 120.0) <= 0.10
    assert ev.rate_upper_bound([1, *six[:-1]], 120.0) > 0.10


def test_no_feasible_point_means_no_choice() -> None:
    noisy = _stream(
        *[_alarm(9000.0 * i) for i in range(1, 9)],
        kind="background",
        end_epoch=80_000.0,
        origin_epoch=None,
    )
    rows = ev.development_grid([noisy], [], [_stream(_alarm(7700.0))])
    assert not any(r.feasible for r in rows)
    assert ev.choose(rows, 1) is None


def test_a_feasible_point_that_finds_too_few_groups_is_refused() -> None:
    quiet = _stream(kind="background", origin_epoch=None)
    misses = [_stream(stream_id=f"m{i}") for i in range(4)]
    hit = _stream(_alarm(7700.0))
    rows = ev.development_grid([quiet], [], [hit, *misses])
    assert any(r.feasible for r in rows)
    assert ev.choose(rows, 5) is None
    assert ev.choose(ev.development_grid([quiet], [], [hit, misses[0]]), 2) is not None


def test_two_failures_minutes_apart_are_one_event_with_the_first_origin() -> None:
    main = ev.CatalogueEvent(event_id="11", epoch=0.0, volume=4.85e7, max_distance_lp_km=500.0)
    second = ev.CatalogueEvent(event_id="42", epoch=402.0, volume=3e5, max_distance_lp_km=900.0)
    merged = ev.merge_close([second, main])
    assert [m.event_id for m in merged] == ["11"] and merged[0].max_distance_lp_km == 900.0
    late = main.model_copy(update={"event_id": "x", "epoch": 1e6, "volume": None})
    assert [e.event_id for e in ev.ranked([late, second, main])] == ["11", "x"]


# --- streams ----------------------------------------------------------------------------


def _quake(name: str, moment: datetime, lat: float, magnitude: float) -> Quake:
    return Quake(
        event_id=name,
        time_utc=moment,
        latitude=lat,
        longitude=85.0,
        depth_km=10,
        magnitude=magnitude,
    )


def test_every_magnitude_and_distance_class_has_its_own_stratum() -> None:
    t = datetime(2024, 1, 1, tzinfo=UTC)
    hma = ms.ANCHORS["high_mountain_asia"]
    assert ms.stratum_of(_quake("a", t, 30.0, 5.5), hma) == "E1"
    assert ms.stratum_of(_quake("b", t, -30.0, 6.5), hma) == "E2"
    assert ms.stratum_of(_quake("c", t, 30.0, 4.5), hma) == "E3"
    assert ms.stratum_of(_quake("d", t, -30.0, 5.5), hma) == "E4"


def test_the_guard_around_the_year_boundary_and_barred_ids_hold() -> None:
    quakes = [
        _quake("near", datetime(2023, 1, 5, tzinfo=UTC), 30.0, 5.5),
        _quake("barred", datetime(2023, 6, 5, tzinfo=UTC), 30.0, 5.5),
        _quake("good", datetime(2023, 7, 5, tzinfo=UTC), 30.0, 5.5),
    ]
    specs = ms.quake_specs(quakes, "test", frozenset({"barred"}))
    assert {s.source_id for s in specs} == {"comcat:good"}


def test_streams_close_in_time_are_reported_as_a_shared_source() -> None:
    t = datetime(2022, 1, 1, tzinfo=UTC)

    def spec(name: str, start: datetime) -> StreamSpec:
        return StreamSpec(
            stream_id=name,
            split="x",
            kind="background",
            latitude=0,
            longitude=0,
            start_utc=start,
            end_utc=start + timedelta(hours=2),
        )

    assert ms.shared_sources([spec("a", t)], [spec("b", t + timedelta(hours=5))])
    assert not ms.shared_sources([spec("a", t)], [spec("b", t + timedelta(hours=9))])


def test_the_source_is_always_inside_the_lattice() -> None:
    for i in range(200):
        lat, lon = ms.displaced(f"ev-{i}", 40.0, 80.0)
        assert max(abs(lat - 40.0), abs(lon - 80.0)) <= ms.JITTER_DEG < lp.LATTICE_HALF_WIDTH_DEG


def test_assessing_a_stream_uses_the_decision_time_of_the_last_sample() -> None:
    grid = lp.source_grid(SITES, 0.0, 0.0)
    out = assess(TRIGGER, grid, SITES, 0.0, _segments(0.0, at=1000), [], (0.0, 0.0))
    assert out.decision_epoch >= out.onset_epoch + 150.0


def test_a_trigger_is_not_decided_until_no_later_step_could_move_it() -> None:
    """A score that keeps rising for 250 s: at any moment, what is called decided must be final."""
    grid = lp.source_grid(SITES, 0.0, 0.0)
    best = np.full(500, lp.NO_SCORE)
    best[200:226] = np.linspace(0.45, 1.0, 26)
    which = np.zeros(best.size, dtype=np.int64)

    def decided(by: float) -> list[lp.Trigger]:
        scored = np.arange(best.size) * lp.STEP_S + grid.decision_delay_s <= by
        found = lp.triggers(np.where(scored, best, lp.NO_SCORE), which, grid, 2.5)
        assessed = [assess(t, grid, SITES, 0.0, {}, [], (0.0, 0.0)) for t in found]
        return [a.trigger for a in assessed if a.decision_epoch <= by]

    final = decided(1e9)
    assert [(t.first_step, t.step) for t in final] == [(200, 225)]
    for now in range(2000, 4000, 10):
        assert decided(now) in ([], final), now


def test_the_decision_waits_for_the_whole_refinement_window() -> None:
    grid = lp.source_grid(SITES, 0.0, 0.0)
    moved = TRIGGER.model_copy(update={"first_step": 210})
    quick = TRIGGER.model_copy(update={"first_step": TRIGGER.step - lp.REFINE_STEPS + 1})
    times = [
        assess(t, grid, SITES, 0.0, {}, [], (0.0, 0.0)).decision_epoch
        for t in (TRIGGER, moved, quick)
    ]
    assert times[0] == TRIGGER.step * 10 + 290 + grid.decision_delay_s
    assert times[0] - times[1] == 200.0
    assert times[2] >= 2300.0 + 380.0


def test_the_registered_mask_misses_a_distant_earthquakes_core_phases() -> None:
    """PKIKP takes about 19 minutes to 130 degrees; surface distance at 9 km/s takes 27."""
    quake = CatalogueQuake("far", 0.0, 0.0, 130.0, 6.3)
    assert masking_quake(1200.0, 3000.0, 0, 0, [quake]) is None
    assert masking_quake(1200.0, 3000.0, 0, 0, [quake], fastest_km_s=16.0) is quake
