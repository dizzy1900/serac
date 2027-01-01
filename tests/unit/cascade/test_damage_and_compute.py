"""The avoided-loss engine: damage functions, missing-input handling, aggregation.

The most important assertion in this file is `test_an_asset_with_no_usable_input_is_never_zero`.
Everything else is arithmetic; that one is the design.
"""

from __future__ import annotations

import itertools
import math

import pytest

from serac.alerting.example import check_forecast, check_request
from serac.cascade.compute import (
    INSUFFICIENT_INPUT_PREFIX,
    BlockReason,
    compute_avoided_loss,
    replacement_value_for,
)
from serac.cascade.damage import (
    ASSUMPTION_MARKER,
    DAMAGE_FUNCTIONS,
    HYDROPOWER_COMPONENT_SHARE,
    HYDROPOWER_HEADWORKS,
    HYDROPOWER_POWERHOUSE,
    SETTLEMENT,
    WARNING_BENEFITS,
    DamageFunction,
    ParameterProvenance,
    ReplacementValueRule,
    damage_function_for,
)
from serac.domain.avoided_loss import (
    AvoidedLossRequest,
    AvoidedLossStatus,
    ExposureItem,
    InterventionKind,
    MoneyRange,
)
from serac.domain.common import Range
from serac.domain.events import AssetType

# -- damage functions ----------------------------------------------------------------------------


@pytest.mark.parametrize("function", DAMAGE_FUNCTIONS, ids=lambda f: f.id)
def test_every_damage_function_declares_its_provenance(function: DamageFunction) -> None:
    """The brief: a cited source, or an explicit assumption marker. Only one has a source."""
    assert ASSUMPTION_MARKER in function.assumption
    if function is SETTLEMENT:
        assert function.source_url is not None and function.source_url in function.assumption
        return
    assert function.provenance is ParameterProvenance.assumption
    assert function.source_url is None
    assert function.assumption.startswith(ASSUMPTION_MARKER)
    assert function.rationale


@pytest.mark.parametrize("function", DAMAGE_FUNCTIONS, ids=lambda f: f.id)
def test_damage_is_zero_at_zero_depth_monotone_and_bounded(function: DamageFunction) -> None:
    assert function.central(0.0) == 0.0
    assert function.central(-1.0) == 0.0
    previous = 0.0
    for depth in (0.1, 0.5, 1.0, 2.0, 5.0, 20.0, 200.0):
        value = function.central(depth)
        assert 0.0 <= value <= 1.0
        assert value >= previous
        previous = value
    assert function.central(1000.0) == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("function", DAMAGE_FUNCTIONS, ids=lambda f: f.id)
def test_the_interval_brackets_the_central_value(function: DamageFunction) -> None:
    low, high = function.interval(2.0, 4.0)
    assert low <= function.central(2.0) <= high
    assert low <= function.central(4.0) <= high


def test_headworks_are_more_vulnerable_than_a_powerhouse_at_the_same_depth() -> None:
    """The physical claim the two hydropower functions encode."""
    assert HYDROPOWER_HEADWORKS.central(1.0) > HYDROPOWER_POWERHOUSE.central(1.0)


def test_the_settlement_curve_is_the_published_one() -> None:
    """Papathoma-Koehle et al. (2012) eq. 1: y = 1 - exp(-0.270 * (x / 1.287) ** 2.974)."""
    assert SETTLEMENT.provenance is ParameterProvenance.source
    assert ASSUMPTION_MARKER in SETTLEMENT.assumption, "the transfer to Nepal is an assumption"
    for x in (0.5, 1.0, 1.287, 2.0, 3.0):
        published = 1.0 - math.exp(-0.270 * (x / 1.287) ** 2.974)
        assert SETTLEMENT.central(x) == pytest.approx(published, rel=1e-9)


def test_a_hydropower_asset_gets_both_component_functions() -> None:
    functions = damage_function_for(AssetType.hydropower_plant)
    assert {f.id for f in functions} == {HYDROPOWER_HEADWORKS.id, HYDROPOWER_POWERHOUSE.id}


def test_a_non_finite_depth_is_refused_rather_than_producing_a_nan() -> None:
    with pytest.raises(ValueError, match="finite"):
        SETTLEMENT.central(float("nan"))


def test_damage_function_rejects_a_crossed_d0_interval() -> None:
    with pytest.raises(ValueError, match="d0_high_damage_m <= d0_central_m"):
        DamageFunction(
            id="bad",
            applies_to=(AssetType.other,),
            d0_high_damage_m=9.0,
            d0_central_m=5.0,
            d0_low_damage_m=1.0,
            shape=1.0,
            rationale="crossed",
        )


# -- warning benefit -----------------------------------------------------------------------------


def test_no_lead_time_avoids_nothing_and_the_ramp_saturates() -> None:
    benefit = WARNING_BENEFITS[AssetType.hydropower_plant]
    assert benefit.avoidable_share(0.0) == (0.0, 0.0)
    assert benefit.avoidable_share(benefit.lead_time_threshold_min) == (0.0, 0.0)
    low, high = benefit.avoidable_share(benefit.lead_time_full_min * 10)
    assert (low, high) == (benefit.max_avoidable_share_low, benefit.max_avoidable_share_high)


def test_a_warning_cannot_save_much_of_a_bridge() -> None:
    low, high = WARNING_BENEFITS[AssetType.bridge].avoidable_share(1000.0)
    assert low == 0.0
    assert high <= 0.05


# -- replacement values --------------------------------------------------------------------------


def test_a_caller_supplied_value_wins() -> None:
    supplied = MoneyRange(
        low=1.0, high=2.0, currency="USD", price_year=2026, basis="the caller's schedule"
    )
    item = ExposureItem(
        asset_id="a", asset_type=AssetType.bridge, transect_id="t", replacement_value=supplied
    )
    assert replacement_value_for(item, None, ReplacementValueRule()) is supplied


def test_a_hydropower_value_is_derived_from_capacity_and_says_so() -> None:
    item = ExposureItem(asset_id="a", asset_type=AssetType.hydropower_plant, transect_id="t")
    capacity = Range(low=100.0, high=100.0, best=100.0, unit="MW", source_refs=["doed"])
    value = replacement_value_for(item, capacity, ReplacementValueRule())
    assert value is not None
    assert value.low == pytest.approx(158.4e6)
    assert value.high == pytest.approx(299.7e6)
    assert value.best is None  # no qualifying source supports a central value
    assert "assumption" in value.basis
    assert "serac.cascade" not in value.basis


def test_the_published_rates_are_cited_by_url_and_only_while_in_use() -> None:
    """A consumer reads JSON, not serac's source, so the URLs must be in the sentence itself."""
    default = ReplacementValueRule()
    assert len(default.source_urls) == 2
    assert all(url in default.assumption for url in default.source_urls)

    unsourced = ReplacementValueRule(hydropower_usd_per_mw_high=5.0e6)
    assert "1.584-5 million USD" in unsourced.assumption
    assert "named no source" in unsourced.assumption
    sourced = ReplacementValueRule(
        hydropower_usd_per_mw_high=5.0e6, source_urls=("https://example.invalid/costs",)
    )
    assert "https://example.invalid/costs" in sourced.assumption
    for overridden in (unsourced, sourced):
        assert "published figures" not in overridden.assumption
        assert not any(url in overridden.assumption for url in default.source_urls)


def test_the_response_never_points_a_consumer_at_serac_internals() -> None:
    """CLAUDE.md: consumers integrate through the JSON contracts and never import serac."""
    response = compute_avoided_loss(check_request()).response.model_dump_json()
    assert "serac.cascade." not in response  # `serac.cascade v0.1.0` names the model, not a module
    assert "HYDROPOWER_COST_SOURCES" not in response


@pytest.mark.parametrize(
    "asset_type",
    [AssetType.bridge, AssetType.settlement, AssetType.border_post, AssetType.road],
)
def test_no_value_is_invented_for_an_asset_serac_knows_nothing_about(
    asset_type: AssetType,
) -> None:
    item = ExposureItem(asset_id="a", asset_type=asset_type, transect_id="t")
    assert replacement_value_for(item, None, ReplacementValueRule()) is None


# -- the engine ----------------------------------------------------------------------------------


def test_a_complete_request_computes_and_carries_every_assumption() -> None:
    result = compute_avoided_loss(check_request())
    assert result.response.status is AvoidedLossStatus.computed
    assert result.response.model is not None
    assert len(result.response.losses) == 2
    assert any(a.startswith(ASSUMPTION_MARKER) for a in result.response.assumptions)
    # Lives are never counted here: see LIVES_UNCOUNTABLE.
    assert result.lives_in_warned_zone is None
    assert all(loss.expected_fatalities is None for loss in result.response.losses)


def test_a_warning_avoids_something_but_not_everything() -> None:
    result = compute_avoided_loss(check_request())
    baseline = next(x for x in result.response.losses if x.scenario_id == "no-warning")
    warned = next(x for x in result.response.losses if x.scenario_id == "warning")
    assert warned.expected_loss.high <= baseline.expected_loss.high
    assert warned.avoided_vs_baseline is not None
    assert warned.avoided_vs_baseline.high > 0
    assert baseline.avoided_vs_baseline is None


def _one_asset_request(
    asset_type: AssetType,
    lead_min: tuple[float, float],
    *,
    depth_m: tuple[float, float] = (1.0, 6.0),
    value_usd: tuple[float, float] = (100.0e6, 100.0e6),
) -> AvoidedLossRequest:
    """The fictional check request cut down to one asset, with a chosen lead time and depth."""
    request = check_request()
    forecast = request.forecast
    arrival = forecast.transect_arrivals[0]
    lead = Range(low=lead_min[0], high=lead_min[1], unit="min", source_refs=["fictional"])
    depth = Range(low=depth_m[0], high=depth_m[1], unit="m", source_refs=["fictional"])
    value = MoneyRange(
        low=value_usd[0],
        high=value_usd[1],
        currency="USD",
        price_year=2000,
        basis="fictional test value",
    )
    return request.model_copy(
        update={
            "forecast": forecast.model_copy(
                update={
                    "transect_arrivals": [
                        arrival.model_copy(update={"lead_time_min": lead, "peak_stage_m": depth})
                    ]
                }
            ),
            "exposure": [
                request.exposure[0].model_copy(
                    update={
                        "asset_id": "fictional-asset",
                        "asset_type": asset_type,
                        "replacement_value": value,
                    }
                )
            ],
        }
    )


@pytest.mark.parametrize("asset_type", sorted(WARNING_BENEFITS, key=str))
@pytest.mark.parametrize("lead_min", [(0.0, 0.0), (-10.0, -1.0), (-30.0, 0.0)])
def test_a_warning_with_no_lead_time_avoids_exactly_nothing(
    asset_type: AssetType, lead_min: tuple[float, float]
) -> None:
    """The baseline and the warned case are the same loss, so their difference is zero.

    Crossing the interval ends credited this warning with 98.8 of a 100 million bridge.
    """
    result = compute_avoided_loss(_one_asset_request(asset_type, lead_min))
    baseline, warned = result.response.losses
    assert warned.expected_loss.low == baseline.expected_loss.low
    assert warned.expected_loss.high == baseline.expected_loss.high
    rows = [warned.avoided_vs_baseline, result.by_asset[1].avoided_vs_baseline]
    for avoided in rows:
        assert avoided is not None
        assert (avoided.low, avoided.high) == (0.0, 0.0)


@pytest.mark.parametrize("asset_type", sorted(WARNING_BENEFITS, key=str))
def test_a_warning_never_avoids_more_than_its_stated_share(asset_type: AssetType) -> None:
    benefit = WARNING_BENEFITS[asset_type]
    result = compute_avoided_loss(_one_asset_request(asset_type, (200.0, 300.0)))
    baseline, warned = result.response.losses
    avoided = warned.avoided_vs_baseline
    assert avoided is not None
    assert avoided.low == pytest.approx(
        benefit.max_avoidable_share_low * baseline.expected_loss.low
    )
    assert avoided.high == pytest.approx(
        benefit.max_avoidable_share_high * baseline.expected_loss.high
    )


@pytest.mark.parametrize("asset_type", sorted(WARNING_BENEFITS, key=str))
def test_avoided_bounds_are_the_extremes_over_shared_draws(asset_type: AssetType) -> None:
    """Value, depth, damage curve, lead time and share are each drawn once, for both cases.

    The damage comes from the curves themselves, not from the interval the engine reports. The
    published interval must contain every such difference, and be no wider than their extremes.
    The lead-time span straddles the ramp, so the share itself is uncertain.
    """
    request = _one_asset_request(
        asset_type, (8.0, 40.0), depth_m=(1.0, 6.0), value_usd=(40.0e6, 100.0e6)
    )
    published = compute_avoided_loss(request).by_asset[1].avoided_vs_baseline
    assert published is not None

    benefit = WARNING_BENEFITS[asset_type]
    # a hydropower plant is a weighted sum of its components; every other type has one curve
    components = [
        (f, HYDROPOWER_COMPONENT_SHARE.get(f.id, 1.0)) for f in damage_function_for(asset_type)
    ]
    assert sum(share for _, share in components) == pytest.approx(1.0)
    differences = []
    for v, d, c, t, k in itertools.product((0.0, 0.5, 1.0), repeat=5):
        value = 40.0e6 + v * 60.0e6
        damage = 0.0
        for curve, component_share in components:
            d0 = curve.d0_low_damage_m + c * (curve.d0_high_damage_m - curve.d0_low_damage_m)
            damage += component_share * curve.fraction(1.0 + d * 5.0, d0)
        share_low, share_high = benefit.avoidable_share(8.0 + t * 32.0)
        baseline = value * damage
        warned = baseline * (1.0 - (share_low + k * (share_high - share_low)))
        differences.append(baseline - warned)
    assert published.low == pytest.approx(min(differences), abs=1e-3)
    assert published.high == pytest.approx(max(differences), rel=1e-9)


def test_an_asset_with_no_usable_input_is_never_zero() -> None:
    """The design assertion: an undetermined asset must not read as 'no loss expected'."""
    result = compute_avoided_loss(check_request())
    unreached = [x for x in result.by_asset if x.asset_id == "fictional-unreached"]
    assert unreached, "the fixture must contain an asset at an unreached transect"
    for row in unreached:
        assert row.determined is False
        assert row.blocked_by is BlockReason.no_arrival
        assert row.expected_loss is None
        assert row.avoided_vs_baseline is None
        assert "NOT a statement that the asset is safe" in (row.blocked_detail or "")
    assert "fictional-unreached" in result.undetermined
    assert "fictional-unreached" not in result.determined_asset_ids


def test_the_totals_say_how_many_assets_they_cover() -> None:
    result = compute_avoided_loss(check_request())
    for loss in result.response.losses:
        assert "undetermined" in loss.expected_loss.basis
        assert "NOT counted as zero" in loss.expected_loss.basis


def test_a_forecast_with_no_depths_produces_an_insufficient_input_response() -> None:
    forecast = check_forecast()
    depthless = forecast.model_copy(
        update={
            "transect_arrivals": [
                a.model_copy(update={"peak_stage_m": None}) for a in forecast.transect_arrivals
            ]
        }
    )
    result = compute_avoided_loss(check_request(depthless))
    # `insufficient_input`, which is what this test has always been named for. It asserted
    # `not_implemented` until 2026-09-10 — the engine ran, and said it did not exist.
    assert result.response.status is AvoidedLossStatus.insufficient_input
    assert result.response.losses == []
    assert (result.response.notes or "").startswith(INSUFFICIENT_INPUT_PREFIX)
    assert "Contract 0.0.0" not in (result.response.notes or "")
    assert set(result.undetermined.values()) == {
        BlockReason.no_flow_depth,
        BlockReason.no_arrival,
    }
    # The hazard input is still named, so a reader knows what produced nothing.
    assert result.response.model is not None
    # Every asset reaches the published contract with the input that stopped it. An empty
    # `by_asset` does not read as "not reported", it reads as "no assets exposed".
    assert result.response.by_asset
    assert not any(a.determined for a in result.response.by_asset)
    assert all(a.blocked_by is not None for a in result.response.by_asset)
    assert {a.asset_id for a in result.response.by_asset} == set(result.undetermined)


def test_a_computed_response_publishes_its_per_asset_detail() -> None:
    """Contract 0.1.0 declared `by_asset` and nothing populated it until 2026-09-10."""
    result = compute_avoided_loss(check_request())
    assert result.response.status is AvoidedLossStatus.computed
    assert result.response.by_asset, "a computed response must publish the rows behind its total"
    assert len(result.response.by_asset) == len(result.by_asset)
    determined = [a for a in result.response.by_asset if a.determined]
    assert determined, "the fictional check request costs at least one asset"
    assert all(a.expected_loss is not None for a in determined)
    assert all(a.blocked_by is None for a in determined)


def test_an_asset_with_no_transect_is_blocked_on_that_first() -> None:
    request = check_request()
    stripped = request.model_copy(
        update={
            "exposure": [
                request.exposure[0].model_copy(update={"transect_id": None}),
                *request.exposure[1:],
            ]
        }
    )
    result = compute_avoided_loss(stripped)
    assert result.undetermined[request.exposure[0].asset_id] is BlockReason.no_transect


def test_the_forecasts_own_lead_time_beats_the_scenarios() -> None:
    """A per-transect lead time from the forecast is more specific than one span."""
    request = check_request()
    result = compute_avoided_loss(request)
    row = next(
        x
        for x in result.by_asset
        if x.asset_id == "fictional-village" and x.scenario_id == "warning"
    )
    arrival = next(
        a for a in request.forecast.transect_arrivals if a.transect_id == "fictional-transect-b"
    )
    assert arrival.lead_time_min is not None
    assert row.lead_time_min == arrival.lead_time_min


def test_replacement_values_can_come_from_the_capacities_map() -> None:
    request = check_request(with_values=False)
    result = compute_avoided_loss(
        request,
        capacities={
            "fictional-plant": Range(low=10.0, high=10.0, unit="MW", source_refs=["fictional"])
        },
    )
    plant = next(x for x in result.by_asset if x.asset_id == "fictional-plant" and x.determined)
    assert plant.replacement_value is not None
    assert result.undetermined["fictional-bridge"] is BlockReason.no_replacement_value


def test_the_baseline_scenario_is_required_by_the_contract() -> None:
    request = check_request()
    with pytest.raises(ValueError, match="must include one baseline"):
        request.model_copy(
            update={
                "scenarios": [
                    s for s in request.scenarios if s.intervention is not InterventionKind.none
                ]
            }
        ).model_validate(
            {
                **request.model_dump(mode="json"),
                "scenarios": [
                    s.model_dump(mode="json")
                    for s in request.scenarios
                    if s.intervention is not InterventionKind.none
                ],
            }
        )


def test_a_total_computed_by_hand_and_what_it_says_it_is() -> None:
    """Gap 54. At 100 m and more both curves give a damage of 1, so each loss is the asset's value:
    10 to 30 and 1 to 2 million. Their total without a warning is 11 to 32 million."""
    request = check_request()
    forecast = request.forecast
    deep = Range(low=100.0, high=200.0, unit="m", source_refs=["fictional"])
    forecast = forecast.model_copy(
        update={
            "transect_arrivals": [
                arrival.model_copy(update={"peak_stage_m": deep})
                for arrival in forecast.transect_arrivals
            ]
        }
    )
    plant, bridge = request.exposure[0], request.exposure[1]
    small = MoneyRange(
        low=1.0e6, high=2.0e6, currency="USD", price_year=2000, basis="fictional test value"
    )
    request = request.model_copy(
        update={
            "forecast": forecast,
            "exposure": [
                plant.model_copy(update={"asset_type": AssetType.settlement}),
                bridge.model_copy(update={"replacement_value": small}),
            ],
        }
    )
    response = compute_avoided_loss(request).response
    baseline = next(loss for loss in response.losses if loss.scenario_id == "no-warning")
    assert (baseline.expected_loss.low, baseline.expected_loss.high) == (11.0e6, 32.0e6)
    assert baseline.expected_loss.best is None
    assert "not a range with a known chance" in baseline.expected_loss.basis
    assert any("not a range with a known chance" in said for said in response.assumptions)
    assert not any("comonotonic" in said for said in response.assumptions)
