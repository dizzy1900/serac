"""`transect_reach` and `volume_classes` against a made-up library whose answers are known.

SYNTHETIC. Every published number is worked out a second time here, straight from the table of
members and with scipy or plain sorting, and not with the forecaster's own helpers.
"""

from __future__ import annotations

import dataclasses
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy.stats import beta
from tests.unit.models.runout_synthetic import CHAINAGE, IDS, friction_law, library, volume_law

from serac.alerting.example import check_forecast, check_request
from serac.alerting.generator import build_alert
from serac.cascade.compute import compute_avoided_loss
from serac.cli_alerting import _load_forecast
from serac.domain.forecast import CascadeForecast, TransectReach, VolumeClass
from serac.models.runout.design_v2 import PRIORS
from serac.models.runout.ensemble_forecast import (
    ArrivalObservation,
    EnsembleForecast,
    EnsembleForecaster,
    volume_class_edges,
)
from serac.models.runout.library import Library

F64 = NDArray[np.float64]
ORIGIN = datetime(2026, 1, 1, tzinfo=UTC)
RANGE = next(p for p in PRIORS if p.name == "release_volume_m3")
FAILED = tuple(range(0, 60, 7))


def _forecast(lib: Library, **known: object) -> EnsembleForecast:
    return EnsembleForecaster(lib).forecast(
        forecast_id="synthetic-test",
        origin_time_utc=ORIGIN,
        issued_utc=ORIGIN,
        **known,  # type: ignore[arg-type]
    )


def _classes(forecast: EnsembleForecast) -> list[VolumeClass]:
    found = forecast.cascade.volume_classes
    assert found is not None
    return found


def _reaches(forecast: EnsembleForecast) -> list[TransectReach]:
    found = forecast.cascade.transect_reach
    assert found is not None
    return found


def _rows(group: VolumeClass) -> list[TransectReach]:
    assert group.transect_reach is not None
    return group.transect_reach


def _exact(count: int, n: int) -> tuple[float, float]:
    """Clopper and Pearson through scipy's beta law."""
    low = 0.0 if count == 0 else float(beta.ppf(0.025, count, n - count + 1))
    high = 1.0 if count == n else float(beta.ppf(0.975, count + 1, n - count))
    return low, high


def _check_reach(row: TransectReach, lib: Library, rows: list[int]) -> None:
    """One published chance, counted by hand over the members in `rows`."""
    j = IDS.index(row.transect_id)
    said = [str(lib.members.status[i, j]) for i in rows]
    slow = [lib.members.parameters["mu"][i] < 0.02 for i in rows]
    assert row.runs_used == len(rows)
    assert row.runs_arrived == said.count("arrived")
    assert row.runs_failed == said.count("failed")
    assert row.runs_stopped_short == said.count("stopped_short")
    assert row.runs_still_moving == said.count("censored")
    assert row.horizon_min == 360.0
    assert row.probability.best == pytest.approx(said.count("arrived") / len(rows))
    limits = []
    for regime in (True, False):
        inside = [s for s, a in zip(said, slow, strict=True) if bool(a) is regime]
        arrived, failed = inside.count("arrived"), inside.count("failed")
        if not inside:
            continue
        limits.append((_exact(arrived, len(inside))[0], _exact(arrived + failed, len(inside))[1]))
    assert row.probability.low == pytest.approx(min(a for a, _ in limits), abs=1e-9)
    assert row.probability.high == pytest.approx(max(b for _, b in limits), abs=1e-9)


@pytest.fixture(scope="module")
def lib() -> Library:
    return library(640)


@pytest.fixture(scope="module")
def forecast(lib: Library) -> EnsembleForecast:
    return _forecast(lib)


@pytest.fixture(scope="module")
def broken() -> Library:
    return library(640, failed=FAILED)


# -- the chance of arrival -------------------------------------------------------------------------


def test_the_published_chance_is_the_count_over_the_table(
    lib: Library, forecast: EnsembleForecast
) -> None:
    assert [r.transect_id for r in _reaches(forecast)] == IDS
    for row in _reaches(forecast):
        _check_reach(row, lib, list(range(640)))
        assert "not a proven probability" in (row.probability.notes or "")
        assert "failed" not in (row.probability.notes or "")


def test_failed_runs_lower_nothing_but_the_central_value_and_it_says_so(broken: Library) -> None:
    forecast = _forecast(broken)
    for row in _reaches(forecast):
        _check_reach(row, broken, list(range(640)))
        assert row.runs_failed == len(FAILED) == 9
        assert row.probability.high >= (row.runs_arrived + 9) / 640
        notes = row.probability.notes or ""
        assert "9 failed" in notes and "can only be too low" in notes
    for k, group in enumerate(_classes(forecast), start=1):
        rows = _members_of(broken, k)
        assert _rows(group)[0].runs_failed == len(set(rows) & set(FAILED))
        for row in _rows(group):
            _check_reach(row, broken, rows)


def _stops_early(p: dict[str, F64]) -> tuple[F64, F64]:
    """Every run passes the first place, none reaches another."""
    speed, _ = friction_law(p)
    return np.maximum(speed, 5.0), np.full(len(speed), CHAINAGE[0] + 5_000.0)


def test_a_place_that_nobody_reaches_is_listed_and_never_called_safe() -> None:
    lib = library(640, _stops_early)
    forecast = _forecast(lib)
    first, *others = _reaches(forecast)
    assert (first.runs_arrived, first.probability.best, first.probability.high) == (640, 1.0, 1.0)
    for row in others:
        _check_reach(row, lib, list(range(640)))
        assert row.probability.best == 0.0 and row.probability.low == 0.0
        assert row.probability.high > 0.0, "no arrival among 640 runs does not make it impossible"
    assert [a.transect_id for a in forecast.cascade.transect_arrivals] == IDS[:1]
    for group in _classes(forecast):
        assert [r.transect_id for r in _rows(group)] == IDS
        assert [a.transect_id for a in group.transect_arrivals] == IDS[:1]
        for tid in IDS[1:]:
            assert any(s.startswith(f"{tid}: none of the") for s in group.shortfalls)
    assert "is not shown to be safe" in " ".join(forecast.cascade.assumptions)


def test_a_place_that_all_runs_reach_is_still_no_certainty() -> None:
    lib = library(640, _all_arrive)
    for row in _reaches(_forecast(lib)):
        _check_reach(row, lib, list(range(640)))
        assert row.probability.best == row.probability.high == 1.0 > row.probability.low


def _all_arrive(p: dict[str, F64]) -> tuple[F64, F64]:
    speed = 20.0 + 1.0e-7 * p["release_volume_m3"]
    return speed, np.full(len(speed), 1.0e9)


def test_a_place_already_seen_is_not_stated() -> None:
    lib = library(640)
    seen = ArrivalObservation(IDS[0], 600.0, 700.0)
    forecast = _forecast(lib, observations=[seen])
    assert [r.transect_id for r in _reaches(forecast)] == IDS[1:]
    for group in _classes(forecast):
        assert [r.transect_id for r in _rows(group)] == IDS[1:]
    # everywhere seen: nothing is left to state, so neither key is there
    last = _forecast(
        library(640, _all_arrive), observations=[ArrivalObservation(IDS[-1], 1.0, 9e3)]
    )
    assert not {"transect_reach", "volume_classes"} & set(
        json.loads(last.cascade.model_dump_json())
    )


# -- the four classes ------------------------------------------------------------------------------


def _members_of(lib: Library, number: int) -> list[int]:
    """The members of one class, found by comparing each volume with the published edges."""
    low, high = volume_class_edges()[number - 1 : number + 1]
    volume = lib.members.parameters["release_volume_m3"]
    last = number == 4
    return [i for i, v in enumerate(volume) if low <= v < high or (last and v == high)]


def test_the_edges_are_equal_parts_of_the_logarithm_of_the_design_range() -> None:
    edges = volume_class_edges()
    assert edges == (RANGE.low, *edges[1:4], RANGE.high)
    parts = np.linspace(math.log10(RANGE.low), math.log10(RANGE.high), 5)
    assert np.log10(edges) == pytest.approx(parts)
    assert [round(e / 1e6, 1) for e in edges] == [10.0, 21.1, 44.7, 94.6, 200.0]


def test_every_member_is_in_one_class_and_each_interval_is_the_ranked_one(
    lib: Library, forecast: EnsembleForecast
) -> None:
    classes = _classes(forecast)
    assert [c.runs_used for c in classes] == [160, 154, 163, 163]
    everyone = sorted(i for k in range(1, 5) for i in _members_of(lib, k))
    assert everyone == list(range(640))
    grid, bed = lib.manifest.grid, lib.manifest.bed
    checked = 0
    for k, group in enumerate(classes, start=1):
        rows = _members_of(lib, k)
        assert not group.widened and group.label == f"class {k} of 4, volume not known"
        for reach in _rows(group):
            _check_reach(reach, lib, rows)
        for arrival in group.transect_arrivals:
            tid = arrival.transect_id
            j = IDS.index(tid)
            times = sorted(t for t in lib.members.arrival_s[rows, j] if not math.isnan(t))
            window = arrival.arrival_time_min
            rank = max(1, math.floor(0.05 * (len(times) + 1) + 1e-9))
            early = math.exp(-(grid[tid].early + bed[tid].early))
            assert window.low * 60 == pytest.approx(
                max(times[rank - 1] * early, CHAINAGE[j] / 120.0)
            )
            if "at least" not in (window.notes or ""):
                late = math.exp(grid[tid].late + bed[tid].late)
                assert window.high * 60 == pytest.approx(min(times[-rank] * late, 21_600.0))
            assert (window.best is None) == (len(times) < 19)
            checked += 1
    assert checked > 8


def test_known_answer_each_class_has_its_own_quarter_of_the_arrivals() -> None:
    """Under `volume_law` the first arrival runs from 10 to 160 min with the volume, so class k
    holds the times from `10 * 2**(k - 1)` to `10 * 2**k` and nothing else."""
    forecast = _forecast(library(640, volume_law, with_grid=False, with_bed=False))
    for k, group in enumerate(_classes(forecast)):
        window = group.transect_arrivals[0].arrival_time_min
        assert 10.0 * 2**k <= window.low <= 10.0 * 2**k * 1.1
        assert 10.0 * 2 ** (k + 1) / 1.1 <= window.high <= 10.0 * 2 ** (k + 1)


def _with_volume(lib: Library, volumes: dict[int, float]) -> Library:
    values = lib.members.parameters["release_volume_m3"].copy()
    for i, volume in volumes.items():
        values[i] = volume
    parameters = {**lib.members.parameters, "release_volume_m3": values}
    return Library(lib.manifest, dataclasses.replace(lib.members, parameters=parameters))


def test_a_run_exactly_on_an_edge_is_in_the_class_above_and_in_no_other(lib: Library) -> None:
    edges = volume_class_edges()
    on_edge = _with_volume(lib, dict(enumerate(edges)))
    chosen = [c.selection.members for c in _forecast(on_edge).classes]
    assert [[k + 1 for k in range(4) if chosen[k][i]] for i in range(5)] == [
        [1],
        [2],
        [3],
        [4],
        [4],
    ]
    assert sum(int(c.sum()) for c in chosen) == 640
    just_below = _with_volume(lib, {0: math.nextafter(edges[1], 0.0)})
    assert _forecast(just_below).classes[0].selection.members[0]


def _thinned(lib: Library, number: int, keep: int) -> Library:
    """The library with only `keep` members left in one class."""
    drop = set(_members_of(lib, number)[keep:])
    kept = np.asarray([i for i in range(len(lib.members)) if i not in drop])
    return Library(lib.manifest, lib.members.take(kept))


def test_a_class_with_too_few_members_is_widened_and_says_so_everywhere(lib: Library) -> None:
    thin = _thinned(lib, 2, 127)
    forecast = _forecast(thin)
    classes = _classes(forecast)
    assert [c.widened for c in classes] == [False, True, False, False]
    group = classes[1]
    edges = volume_class_edges()[1:3]
    assert (group.volume_m3.low, group.volume_m3.high) == edges
    used = (group.used_volume_m3.low, group.used_volume_m3.high)
    assert used == pytest.approx((edges[0] / 1.05, edges[1] * 1.05))
    volume = thin.members.parameters["release_volume_m3"]
    assert group.runs_used == sum(used[0] <= v <= used[1] for v in volume) >= 128
    assert any("only 127 members" in s and "past its edges" in s for s in group.shortfalls)
    assert "volumes outside the class" in (group.used_volume_m3.notes or "")
    assert "2: 21.1 to 44.7 million m3" in " ".join(forecast.cascade.assumptions)
    assert "WIDENED to 20.1 to 47 million m3" in " ".join(forecast.cascade.assumptions)
    exactly = _classes(_forecast(_thinned(lib, 2, 128)))[1]
    assert not exactly.widened and exactly.runs_used == 128


def _only_large(p: dict[str, F64]) -> tuple[F64, F64]:
    """The last place is reached by the 7 lowest frictions of the smallest class, and by every run
    of the largest."""
    volume, mu = p["release_volume_m3"], p["mu"]
    edges = volume_class_edges()
    small = volume < edges[1]
    lowest = np.sort(mu[small])[:7].max() if small.sum() >= 7 else 0.0
    far = (volume >= edges[3]) | (small & (mu <= lowest))
    return np.full(len(mu), 10.0) + 1.0e-8 * volume, np.where(far, 1.0e9, 40_000.0)


def test_a_class_with_too_few_arrivals_gives_its_extremes_and_no_centre() -> None:
    lib = library(640, _only_large, with_grid=False, with_bed=False)
    few, none, _, many = _classes(_forecast(lib))
    last = IDS[-1]
    times = lib.members.arrival_s[_members_of(lib, 1), 3]
    times = times[~np.isnan(times)]
    assert len(times) == 7
    window = next(a for a in few.transect_arrivals if a.transect_id == last).arrival_time_min
    assert (window.low * 60, window.high * 60) == pytest.approx((times.min(), times.max()))
    assert window.best is None and "Too few for a 5 % bound" in (window.notes or "")
    assert any(s.startswith(f"{last}: 7 arrivals are too few for a 5 %") for s in few.shortfalls)
    assert last not in {a.transect_id for a in none.transect_arrivals}
    assert any(s.startswith(f"{last}: none of the 154 members") for s in none.shortfalls)
    assert not any(s.startswith(f"{last}: ") for s in many.shortfalls)


def test_failed_runs_can_leave_a_class_without_a_bound_and_it_says_so(lib: Library) -> None:
    rows = _members_of(lib, 3)[:9]
    group = _classes(_forecast(library(640, failed=tuple(rows))))[2]
    assert _rows(group)[0].runs_failed == 9
    window = group.transect_arrivals[0].arrival_time_min
    assert window.low * 60 == pytest.approx(CHAINAGE[0] / 120.0) and window.high == 360.0
    assert any("9 failed members leave no bound" in s for s in group.shortfalls)


def _silent(forecast: EnsembleForecast, number: int, why: str) -> None:
    group = _classes(forecast)[number - 1]
    assert group.transect_reach is None and not group.transect_arrivals and group.runs_used == 0
    [said] = group.shortfalls
    assert why in said and "does not rule the class out" in said
    assert f"{number}: " in " ".join(forecast.cascade.assumptions)
    assert "transect_reach" not in json.loads(group.model_dump_json())


def test_a_class_that_no_run_reconciles_with_the_observation_gives_no_numbers() -> None:
    """Under `volume_law` only the largest class arrives after 85 min. The others used to publish
    narrow intervals from runs that the observation contradicts."""
    lib = library(640, volume_law)
    seen = ArrivalObservation(IDS[0], 100.0 * 60, 110.0 * 60)
    forecast = _forecast(lib, observations=[seen])
    assert "The model has failed there" not in forecast.cascade.model_dump_json()
    for number in (1, 2, 3):
        _silent(forecast, number, f"reproduces what was observed, at {IDS[0]}")
    top = _classes(forecast)[3]
    assert 0 < top.runs_used < 40 and _rows(top)
    text = " ".join(forecast.cascade.assumptions)
    assert text.count("NO NUMBERS GIVEN") == 3


def test_runs_borrowed_by_widening_do_not_answer_for_the_class() -> None:
    """The observation fits only volumes just above the class, which widening had let in."""
    thin = _thinned(library(640, volume_law, with_grid=False, with_bed=False), 2, 120)
    edge = 600.0 * 16.0**0.5
    assert _classes(_forecast(thin))[1].widened
    seen = ArrivalObservation(IDS[0], edge * 1.005, edge * 1.03)
    forecast = _forecast(thin, observations=[seen])
    window = forecast.selection.members & (
        thin.members.parameters["release_volume_m3"] < volume_class_edges()[2] * 1.05
    )
    assert window.any(), "there is a run to borrow"
    _silent(forecast, 2, "none of the members inside its edges")


def test_an_observation_across_the_horizon_gives_no_class_numbers_it_cannot_support(
    lib: Library,
) -> None:
    j = IDS.index("betrawati")
    seen = ArrivalObservation(IDS[j], 21_595.0, 21_700.0)
    forecast = _forecast(lib, observations=[seen])
    fits = lib.members.arrival_s[:, j] > 21_000.0
    for number, group in enumerate(_classes(forecast), start=1):
        if not fits[_members_of(lib, number)].any():
            _silent(forecast, number, "what was observed, at betrawati")
        assert group.runs_used < 128


def test_a_library_too_small_for_classes_gives_none_of_them_numbers() -> None:
    """Each used to be the whole range under another name."""
    forecast = _forecast(library(100))
    for number in range(1, 5):
        _silent(forecast, number, "ends at the whole range")


def test_a_class_whose_runs_all_failed_does_not_say_that_none_arrives(lib: Library) -> None:
    rows = _members_of(lib, 1)
    group = _classes(_forecast(library(640, failed=tuple(rows))))[0]
    for row in _rows(group):
        assert (row.runs_failed, row.probability.best, row.probability.high) == (160, 0.0, 1.0)
        said = [s for s in group.shortfalls if s.startswith(f"{row.transect_id}: ")]
        assert "none of the 160 members used is known to arrive, and 160 failed" in said[0]


def test_a_failed_run_still_counts_after_an_observation(broken: Library) -> None:
    """Nobody knows whether it fits, so it stays and widens the chance."""
    forecast = _forecast(broken, observations=[ArrivalObservation(IDS[0], 600.0, 1500.0)])
    for row in _reaches(forecast):
        assert row.runs_failed == len(FAILED)
        _check_reach(row, broken, np.flatnonzero(forecast.selection.members).tolist())


def test_a_regime_without_a_member_is_named_and_not_claimed(lib: Library) -> None:
    forecast = _forecast(lib, observations=[ArrivalObservation(IDS[0], 500.0, 700.0)])
    rows = np.flatnonzero(forecast.selection.members)
    assert (lib.members.parameters["mu"][rows] < 0.02).all()
    for row in _reaches(forecast):
        _check_reach(row, lib, rows.tolist())
        notes = row.probability.notes or ""
        assert "in mobility regime A" in notes and "or the other" not in notes
    window = forecast.cascade.transect_arrivals[0].arrival_time_min
    assert "regime B (mu from 0.02) is left in the selection" in (window.notes or "")


def test_no_class_reads_as_a_supplied_volume_or_a_likely_one(forecast: EnsembleForecast) -> None:
    cascade = forecast.cascade
    assert "no release volume was supplied" in " ".join(cascade.assumptions)
    assert cascade.confidence_tier == "unqualified"
    said = " ".join(cascade.assumptions)
    assert "No class is called likely" in said and "has not been tested (test A" in said
    for group in _classes(forecast):
        text = group.model_dump_json()
        assert "supplied" not in text and "likely" not in text
        assert group.volume_m3.best is None and group.used_volume_m3.best is None
        notes = [r.probability.notes for r in _rows(group)]
        for arrival in group.transect_arrivals:
            assert arrival.peak_stage_m is not None
            notes += [arrival.arrival_time_min.notes, arrival.peak_stage_m.notes]
        for note in [*notes, group.volume_m3.notes, group.used_volume_m3.notes]:
            assert (note or "").startswith(group.label), note


@pytest.mark.parametrize("volume", [(3.0e7, 1.1e8), (RANGE.low, RANGE.high), (5.0e7, 5.0e7)])
def test_with_a_volume_supplied_there_are_no_classes(
    lib: Library, volume: tuple[float, float]
) -> None:
    forecast = _forecast(lib, volume_m3=volume)
    assert forecast.cascade.volume_classes is None and forecast.classes == []
    assert "volume_classes" not in json.loads(forecast.cascade.model_dump_json())
    assert _reaches(forecast) and "class" not in " ".join(forecast.cascade.assumptions)
    with pytest.raises(ValueError, match="without a volume"):
        EnsembleForecaster(lib).select(volume, volume_class=1)


def test_an_ensemble_of_another_design_gets_no_classes(lib: Library) -> None:
    """Its volumes may come from another range than the edges do."""
    other = Library(lib.manifest.model_copy(update={"design_hash": "0" * 64}), lib.members)
    forecast = _forecast(other)
    assert forecast.cascade.volume_classes is None and _reaches(forecast)
    assert (
        "the ensemble is of another design, so no volume classes are given" in forecast.shortfalls
    )


def test_the_whole_range_is_what_it_was_without_the_classes(
    lib: Library, forecast: EnsembleForecast
) -> None:
    whole = _forecast(lib, volume_m3=(RANGE.low, RANGE.high)).cascade
    assert forecast.cascade.transect_arrivals == whole.transect_arrivals
    assert forecast.cascade.transect_reach == whole.transect_reach
    assert {p.population for p in forecast.populations} == {"all", "A", "B"}
    assert len(forecast.populations) <= 3 * len(IDS)


def test_a_forecast_with_classes_is_still_quick(lib: Library) -> None:
    """The brief's gate is 2 s with the loading. This leaves room for a busy machine."""
    began = time.process_time()
    _forecast(lib)
    assert time.process_time() - began < 1.5


# -- everything that reads a forecast --------------------------------------------------------------


def _with_both_fields(real: CascadeForecast) -> tuple[CascadeForecast, CascadeForecast]:
    """The fictional check forecast without the new fields, and with those of a synthetic one."""
    message = check_forecast(origin_time_utc=ORIGIN).model_dump(mode="json")
    message |= {"transect_arrivals": [], "source_volume_m3": real.source_volume_m3}
    message["transect_arrivals"] = real.transect_arrivals
    fields = {"transect_reach": real.transect_reach, "volume_classes": real.volume_classes}
    return CascadeForecast.model_validate(message), CascadeForecast.model_validate(message | fields)


def test_alerts_and_losses_are_the_same_with_and_without_the_fields(
    forecast: EnsembleForecast,
) -> None:
    """ADR-0019, decision 10: they must not break, and they must not start to use them."""
    without, with_fields = _with_both_fields(forecast.cascade)
    assert with_fields.volume_classes and not without.volume_classes
    alerts = [build_alert(f, sent=ORIGIN).message for f in (without, with_fields)]
    assert alerts[0] == alerts[1]
    # and with the forecast itself, whose assumptions an alert copies
    real = forecast.cascade
    bare = real.model_copy(update={"transect_reach": None, "volume_classes": None})
    alerts = [build_alert(f, sent=ORIGIN).message for f in (bare, real)]
    assert alerts[0] == alerts[1] and alerts[0].status == "Test"
    responses = [
        compute_avoided_loss(check_request(f), computed_utc=ORIGIN).response
        for f in (without, with_fields)
    ]
    assert responses[0] == responses[1]


def test_a_forecast_file_with_the_fields_is_read(
    forecast: EnsembleForecast, tmp_path: Path
) -> None:
    """`serac alerting` takes any valid file, this one too. Nothing there knows v2."""
    path = tmp_path / "forecast.json"
    path.write_text(forecast.cascade.model_dump_json(), encoding="utf-8")
    assert _load_forecast(path, now=ORIGIN) == forecast.cascade


def test_no_consumer_names_the_new_fields(repo_root: Path) -> None:
    for package in ("alerting", "cascade", "streaming", "pipelines", "adapters"):
        for path in (repo_root / "src" / "serac" / package).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            assert "transect_reach" not in text and "volume_classes" not in text, path
