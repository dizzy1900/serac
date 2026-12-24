"""The v2 forecast against a synthetic simulator whose answers are known.

The round trip under test is the whole path: parameter draws, outcomes, library, disk, library,
forecast, contract. Known answers come from closed forms, or from tens of thousands of fresh draws
that the library never saw.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from tests.unit.models.runout_synthetic import (
    BINS,
    CHAINAGE,
    IDS,
    friction_law,
    library,
    table,
    volume_law,
)

from serac.domain.common import iter_ranges
from serac.domain.forecast import CascadeForecast, ConfidenceTier, TransectArrival
from serac.domain.manifest import Provenance
from serac.models.runout.assumptions import DAMMING_NO_GEOMETRY
from serac.models.runout.ensemble_forecast import (
    MODEL_ERROR_PREFIX,
    MODEL_SOURCE_REF,
    NO_MODEL_ERROR_PREFIX,
    ArrivalObservation,
    EnsembleForecast,
    EnsembleForecaster,
    OutsideDesignError,
)
from serac.models.runout.library import Library, MemberTable, Status
from serac.models.runout.params import SOLVER_VERSION, SolverVersionMismatchError

ORIGIN = datetime(2026, 8, 26, 2, 52, 10, tzinfo=UTC)
WHOLE = (1.0e7, 1.6e8)


def _forecast(lib: Library, *, allow_superseded: bool = False, **known: object) -> EnsembleForecast:
    return EnsembleForecaster(lib, allow_superseded=allow_superseded).forecast(
        forecast_id="synthetic-test",
        origin_time_utc=ORIGIN,
        issued_utc=ORIGIN + timedelta(minutes=3),
        **known,  # type: ignore[arg-type]
    )


def _arrival(forecast: EnsembleForecast, transect: str) -> TransectArrival:
    return next(a for a in forecast.cascade.transect_arrivals if a.transect_id == transect)


@pytest.fixture(scope="module")
def lib() -> Library:
    return library(640)


@pytest.fixture(scope="module")
def fresh() -> MemberTable:
    """20,000 draws from the same prior and simulator that no library has seen."""
    return table(987_654, list(range(20_000)))


# -- round trip and known answers ----------------------------------------------------------------


def test_from_disk_to_contract_and_back(tmp_path: Path, lib: Library) -> None:
    before = _forecast(lib).cascade.model_dump_json()
    lib.save(tmp_path)
    after = _forecast(Library.load(tmp_path)).cascade
    assert after.model_dump_json() == before
    assert CascadeForecast.model_validate_json(before) == after


def test_the_interval_is_the_known_one_when_arrival_is_exactly_log_uniform() -> None:
    """Under `volume_law` the time at the first transect is log-uniform from 10 to 160 min."""
    arrival = _arrival(_forecast(library(640, volume_law, with_grid=False)), IDS[0])
    window = arrival.arrival_time_min
    assert window.best is not None
    # The share of the law beyond each bound. A 5 % bound from 640 members stays under 6.6 % in
    # 95 % of ensembles.
    below = math.log(window.low / 10.0) / math.log(16.0)
    above = math.log(160.0 / window.high) / math.log(16.0)
    assert 0.03 < below < 0.066
    assert 0.03 < above < 0.066
    assert window.best == pytest.approx(40.0, rel=0.12)


@pytest.mark.parametrize("population", ["whole", "volume window"])
def test_fresh_draws_miss_each_side_about_as_often_as_stated(
    lib: Library, fresh: MemberTable, population: str
) -> None:
    """Both sides, separately. v0's lower bound of 0 s was never missed, and passed."""
    known = {} if population == "whole" else {"volume_m3": (5.0e7, 6.0e7)}
    forecast = _forecast(lib, **known)
    low, high = forecast.selection.volume_m3
    volume = fresh.parameters["release_volume_m3"]
    inside = (volume >= low) & (volume <= high)
    for j, tid in enumerate(IDS[:3]):
        ranks = next(
            p.arrival_s
            for p in forecast.populations
            if (p.transect_id, p.population) == (tid, "all")
        )
        truth = fresh.arrival_s[inside & (fresh.status[:, j] == Status.arrived), j]
        for missed in ((truth < ranks.low).mean(), (truth > ranks.high).mean()):
            # one realised bound from n members scatters about 5 % with sd sqrt(.05 * .95 / n)
            assert missed == pytest.approx(0.05, abs=3.5 * math.sqrt(0.0475 / ranks.known))
            assert missed > 0.0


def test_reach_is_the_known_probability_and_every_transect_has_one(
    lib: Library, fresh: MemberTable
) -> None:
    forecast = _forecast(lib)
    assert [r.transect_id for r in forecast.reach] == IDS
    for j, reach in enumerate(forecast.reach):
        truth = float((fresh.status[:, j] == Status.arrived).mean())
        assert reach.sampling_low <= truth <= reach.sampling_high
        p = reach.probability
        assert p.best is not None and p.low <= p.best <= p.high
        assert reach.selected == reach.arrived + reach.stopped_short + reach.censored


def test_an_unlikely_transect_is_stated_and_not_dropped(lib: Library) -> None:
    """v0 published nothing for a transect below a probability of 0.5."""
    forecast = _forecast(lib)
    last = forecast.reach[-1]
    assert last.probability.best is not None and 0.0 < last.probability.best < 0.5
    joined = " ".join(forecast.cascade.assumptions)
    assert f"galchhi: probability of arrival within 6 h is {last.probability.best:.2f}" in joined
    assert _arrival(forecast, "galchhi").arrival_time_min.low > 0.0


def test_the_reach_limits_span_the_two_regimes(lib: Library) -> None:
    reach = _forecast(lib).reach[2]
    assert reach.probability.low < reach.sampling_low
    assert reach.probability.high > reach.sampling_high


# -- M4-1: a bound can be neither dead nor impossible --------------------------------------------


def test_every_bound_is_a_member_and_none_is_zero(lib: Library) -> None:
    forecast = _forecast(lib)
    arrived = lib.members.status == Status.arrived
    for p in forecast.populations:
        j = IDS.index(p.transect_id)
        times = lib.members.arrival_s[arrived[:, j], j]
        assert p.arrival_s.low in times and p.arrival_s.high in times
    for a in forecast.cascade.transect_arrivals:
        window = a.arrival_time_min
        assert window.low >= CHAINAGE[IDS.index(a.transect_id)] / 120.0 / 60.0 > 0.0
        assert window.best is not None and window.low < window.best < window.high
        assert a.peak_stage_m is not None and a.peak_stage_m.low > 0.5
    assert forecast.cascade.runout_km.low > 0.0


def test_the_grid_allowance_widens_both_ends_of_the_arrival(lib: Library) -> None:
    """The v0 correction was written along the wrong axis and widened nothing."""
    grid = lib.manifest.grid[IDS[0]]
    assert grid.early > 0.0 and grid.late > 0.0
    forecast = _forecast(lib)
    ranks = forecast.populations[0].arrival_s
    window = _arrival(forecast, IDS[0]).arrival_time_min
    assert ranks.low is not None and ranks.high is not None and ranks.best is not None
    assert window.low * 60 == pytest.approx(ranks.low * math.exp(-grid.early))
    assert window.high * 60 == pytest.approx(ranks.high * math.exp(grid.late))
    assert window.best == pytest.approx(ranks.best / 60)


def test_widening_stops_at_the_velocity_cap_but_never_hides_a_fast_member(lib: Library) -> None:
    slow_cap = lib.manifest.model_copy(update={"velocity_cap_m_s": 1.0})
    forecast = _forecast(Library(manifest=slow_cap, members=lib.members))
    ranks = forecast.populations[0].arrival_s
    assert ranks.low is not None
    assert _arrival(forecast, IDS[0]).arrival_time_min.low <= ranks.low / 60.0


def test_few_arrivals_give_an_envelope_without_a_central_value() -> None:
    forecast = _forecast(library(40))
    arrival = _arrival(forecast, "galchhi").arrival_time_min
    reach = forecast.reach[-1]
    assert 0 < reach.arrived < 19
    assert arrival.best is None
    assert "Too few for a 5 % bound" in (arrival.notes or "")


def test_an_open_runout_is_reported_as_at_least(lib: Library) -> None:
    runout = _forecast(lib).cascade.runout_km
    assert runout.high == pytest.approx(100.0)
    assert "at least" in (runout.notes or "")


# -- failed members ------------------------------------------------------------------------------


def test_failed_members_count_against_both_bounds() -> None:
    clean = _forecast(library(640, volume_law, with_grid=False))
    some = _forecast(library(640, volume_law, with_grid=False, failed=tuple(range(10))))
    a, b = clean.populations[0].arrival_s, some.populations[0].arrival_s
    assert b.failed == 10 and b.rank == a.rank
    kept = library(640, volume_law, failed=tuple(range(10))).members
    times = kept.arrival_s[kept.status[:, 0] == Status.arrived, 0]
    assert b.low is not None and (times < b.low).sum() == b.rank - 10 - 1
    reach = some.reach[0]
    assert reach.probability.best == pytest.approx(630 / 640)
    assert reach.probability.high == 1.0


def test_too_many_failures_fall_back_to_physical_limits_and_disqualify() -> None:
    lib = _derived(library(640, volume_law, failed=tuple(range(40))))
    forecast = _forecast(lib, volume_m3=WHOLE)
    window = _arrival(forecast, IDS[0]).arrival_time_min
    assert window.low * 60 == pytest.approx(CHAINAGE[0] / 120.0)
    assert window.high * 60 == pytest.approx(21_600.0)
    assert _arrival(forecast, IDS[0]).peak_stage_m is None
    assert forecast.cascade.confidence_tier == ConfidenceTier.unqualified


# -- what is known -------------------------------------------------------------------------------


def _derived(lib: Library) -> Library:
    """The same made-up numbers without the synthetic label, in memory, to reach the tier logic."""
    manifest = lib.manifest.model_copy(update={"provenance": Provenance.derived})
    return Library(manifest=manifest, members=lib.members)


def test_a_volume_window_uses_only_members_inside_it(lib: Library) -> None:
    forecast = _forecast(lib, volume_m3=(3.0e7, 1.1e8))
    volume = lib.members.parameters["release_volume_m3"][forecast.selection.members]
    assert volume.min() >= 3.0e7 and volume.max() <= 1.1e8 and len(volume) >= 128
    published = forecast.cascade.source_volume_m3
    assert (published.low, published.best, published.high) == (3.0e7, None, 1.1e8)


def test_a_narrow_volume_window_is_widened_and_says_so(lib: Library) -> None:
    forecast = _forecast(lib, volume_m3=(4.0e7, 4.0e7))
    selection = forecast.selection
    assert selection.members.sum() >= 128
    low, high = selection.volume_m3
    assert low < 4.0e7 < high and (high / low) / 1.05**2 < 2.0
    assert "widened" in (forecast.cascade.source_volume_m3.notes or "")


def test_a_volume_outside_the_design_is_refused(lib: Library) -> None:
    for volume in ((1.0e6, 9.0e6), (2.0e8, 3.0e8)):
        with pytest.raises(OutsideDesignError, match="outside the ensemble"):
            _forecast(lib, volume_m3=volume)
    with pytest.raises(ValueError, match="not a volume"):
        _forecast(lib, volume_m3=(5.0e7, 4.0e7))


def test_a_volume_partly_outside_is_answered_on_the_overlap_unqualified(lib: Library) -> None:
    forecast = _forecast(_derived(lib), volume_m3=(1.0e8, 4.0e8))
    assert forecast.selection.volume_m3[1] == 1.6e8
    assert forecast.cascade.confidence_tier == ConfidenceTier.unqualified
    assert any("Only the overlap is used" in a for a in forecast.cascade.assumptions)


def test_an_upstream_arrival_narrows_what_follows(lib: Library) -> None:
    prior = _arrival(_forecast(lib), "syabrubesi").arrival_time_min
    seen = ArrivalObservation(IDS[0], 600.0, 700.0)
    forecast = _forecast(lib, observations=[seen])
    after = _arrival(forecast, "syabrubesi").arrival_time_min
    assert after.high - after.low < 0.2 * (prior.high - prior.low)
    # in this simulator the speed is constant, so the answer is the observed time scaled
    scale = CHAINAGE[1] / CHAINAGE[0] / 60.0
    assert after.low == pytest.approx(600.0 * scale, rel=0.08)
    assert after.high == pytest.approx(700.0 * scale, rel=0.08)
    assert IDS[0] not in {a.transect_id for a in forecast.cascade.transect_arrivals}
    assert any("observed there" in a for a in forecast.cascade.assumptions)


def test_not_yet_arrived_keeps_the_slow_members_and_those_that_never_come(lib: Library) -> None:
    forecast = _forecast(lib, observations=[ArrivalObservation(IDS[0], 3000.0, None)])
    chosen = lib.members.take(forecast.selection.members)
    arrived = chosen.status[:, 0] == Status.arrived
    late = math.exp(lib.manifest.grid[IDS[0]].late)
    assert (chosen.arrival_s[arrived, 0] * late > 3000.0).all()
    assert (~arrived).sum() == (lib.members.status[:, 0] != Status.arrived).sum()
    assert forecast.reach[0].transect_id == IDS[0]


def test_an_observation_no_member_reproduces_is_a_reported_failure(lib: Library) -> None:
    seen = ArrivalObservation(IDS[0], 1.0, 2.0)
    forecast = _forecast(_derived(lib), volume_m3=WHOLE, observations=[seen])
    assert forecast.selection.members.all()
    assert forecast.cascade.confidence_tier == ConfidenceTier.unqualified
    assert any("The model has failed there" in a for a in forecast.cascade.assumptions)


# -- identity and honesty ------------------------------------------------------------------------


def test_an_ensemble_of_another_solver_is_refused(lib: Library) -> None:
    old = Library(lib.manifest.model_copy(update={"solver_version": "0.2.0"}), lib.members)
    with pytest.raises(SolverVersionMismatchError, match=r"v0\.2\.0"):
        EnsembleForecaster(old)
    forecast = _forecast(_derived(old), allow_superseded=True, volume_m3=WHOLE).cascade
    assert forecast.confidence_tier == ConfidenceTier.unqualified
    assert "serac-swe-voellmy v0.2.0" in forecast.assumptions[0]
    assert forecast.assumptions[1].startswith("SUPERSEDED")


def test_changed_solver_source_under_the_same_version_is_refused(lib: Library) -> None:
    changed = lib.manifest.model_copy(update={"solver_source_sha256": "0" * 64})
    with pytest.raises(SolverVersionMismatchError, match="source of that solver has changed"):
        EnsembleForecaster(Library(changed, lib.members))


def test_a_qualified_forecast_needs_volume_grid_and_derived_members(lib: Library) -> None:
    good = _resolved(_derived(lib))
    assert _tier(good, volume_m3=WHOLE) == ConfidenceTier.low
    assert _tier(good) == ConfidenceTier.unqualified
    assert _tier(_resolved(lib), volume_m3=WHOLE) == ConfidenceTier.unqualified
    ungridded = Library(good.manifest.model_copy(update={"grid": {}}), good.members)
    assert _tier(ungridded, volume_m3=WHOLE) == ConfidenceTier.unqualified
    grid = dict(good.manifest.grid)
    grid["galchhi"] = grid["galchhi"].model_copy(update={"p90_abs_log_ratio": 0.21})
    coarse = Library(good.manifest.model_copy(update={"grid": grid}), good.members)
    assert _tier(coarse, volume_m3=WHOLE) == ConfidenceTier.unqualified


def _tier(lib: Library, **known: object) -> ConfidenceTier:
    return _forecast(lib, **known).cascade.confidence_tier


def _resolved(lib: Library) -> Library:
    """With the last transect's sensitivity measured, which 32 pairs do not manage here."""
    grid = {
        tid: g.model_copy(update={"median_abs_log_ratio": 0.01, "p90_abs_log_ratio": 0.02})
        for tid, g in lib.manifest.grid.items()
    }
    return Library(lib.manifest.model_copy(update={"grid": grid}), lib.members)


def test_a_forecast_says_what_it_is(lib: Library) -> None:
    forecast = _forecast(lib, volume_m3=(3.0e7, 1.1e8)).cascade
    said = forecast.assumptions
    joined = "\n".join(said)
    assert "NOT r.avaflow" in said[0] and f"v{SOLVER_VERSION}" in said[0]
    assert "SYNTHETIC" in joined
    assert sum(a.startswith((NO_MODEL_ERROR_PREFIX, MODEL_ERROR_PREFIX)) for a in said) == 1
    assert "not a safe earliest time" in joined
    assert "0.525 in A and 0.475 in B" in joined and "convention" in joined
    assert "mu 0.001 to 0.3" in joined and "Horizon: 21600 s" in joined
    for path, value in iter_ranges(forecast):
        assert value.source_refs == [MODEL_SOURCE_REF], path


# -- damming -------------------------------------------------------------------------------------


class _Banks:
    """Synthetic bank heights: `height_m` between two chainages, no measurable channel elsewhere."""

    def __init__(self, height_m: float, start_m: float, end_m: float) -> None:
        self.height_m, self.start_m, self.end_m = height_m, start_m, end_m

    def bank_relief_at(self, chainage_m: NDArray[np.float64]) -> NDArray[np.float64]:
        here = (chainage_m >= self.start_m) & (chainage_m <= self.end_m)
        return np.where(here, self.height_m, np.nan)


def test_without_valley_geometry_damming_is_null_with_the_reason(lib: Library) -> None:
    forecast = _forecast(lib).cascade
    assert forecast.damming is None
    assert forecast.assumptions[-1] == DAMMING_NO_GEOMETRY


def test_damming_is_the_share_of_members_that_fill_the_channel(lib: Library) -> None:
    forecast = _forecast(lib, valley=_Banks(6.0, 20_000.0, 24_000.0)).cascade
    where = (BINS >= 20_000.0) & (BINS <= 24_000.0)
    filled = (lib.members.deposit_bins_m[:, where] >= 6.0).any(axis=1)
    assert forecast.damming is not None
    p = forecast.damming.probability
    assert 0.0 < filled.mean() < 1.0
    assert p.best == pytest.approx(filled.mean()) and p.low <= filled.mean() <= p.high
    assert forecast.damming.dam_height_m is None
    assert "not estimated from an inventory" in (p.notes or "")


def test_banks_too_low_to_measure_are_not_a_channel(lib: Library) -> None:
    forecast = _forecast(lib, valley=_Banks(4.0, 20_000.0, 24_000.0)).cascade
    assert forecast.damming is None
    assert "resolves no channel" in forecast.assumptions[-1]


def test_the_simulator_used_here_is_the_one_described() -> None:
    p = {"mu": np.array([0.001]), "release_volume_m3": np.array([4.0e7]),
         "entrainment_coefficient": np.array([1.0e-4])}  # fmt: skip
    speed, stop = friction_law(p)
    assert speed[0] == pytest.approx(40.0) and stop[0] > 100_000.0
