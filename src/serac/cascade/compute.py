"""`AvoidedLossRequest` -> `AvoidedLossResponse`: expected loss with and without warning.

The engine is deliberately boring. For each exposed asset it needs four things, and it names
whichever one is missing rather than substituting a default:

1. the **transect** the asset sits at (`ExposureItem.transect_id`),
2. an **arrival** at that transect in the forecast (`TransectArrival`),
3. a **flow depth** at that arrival (`TransectArrival.peak_stage_m`), and
4. a **replacement value**: the caller's, or the sourced one in the asset record, or one
   derived from capacity where the record does not say that a search found none.

Missing any of them makes that asset `undetermined`, with `blocked_by` naming the first thing
that was absent. **An undetermined asset is not a zero.** A zero says "we expect no loss
here", which on this corridor would be a claim about safety that no model output supports:
`reports/runout/langtang_sanity.md` measures that no ensemble member reaches three of the four
Lhende transects, for structural reasons that bias the model against reaching anywhere.

A forecast that gives only shares of simulations, as the v2 runout forecast does, is **refused as a
whole** (`ChanceOnlyLossError`). Weighing a place by its chance is not built, and the contract's
reasons for an undetermined asset have none for this: `no_arrival` would read as "not reached".

What else is refused as a whole (`UnusableLossInputError`, ADR-0061): a forecast that
`serac.domain.door` refuses, one that by the clock does not exist yet, a scenario whose lead time is
longer than the arrival it would be used for, and a replacement value of zero. None is capped or
left out, because a figure would then rest on something that nobody said.

**A total is the sum of the assets' low ends and the sum of their high ends** (gap 54).

* What is certain. If each asset's loss lies inside its own range, `L_i <= X_i <= U_i`, then
  `sum L <= sum X <= sum U`, whatever the assets have to do with each other.
* What is not. The ranges are not certain limits: a forecast's depth is a 5 to 95 % interval. The
  5th or 95th percentile of a sum is not the sum of the percentiles. Take two independent losses,
  each 100 with a chance of 0.04 and else 0. Each has a 95th percentile of 0, and their sum is above
  0 with a chance of `1 - 0.96 * 0.96 = 0.078`, so its 95th percentile is 100, above the sum of 0.
  So a total is not the widest range, and it has no stated chance of holding the true total.
  All that follows without more knowledge: if range `i` misses with a chance of at most `a_i`, the
  total misses with a chance of at most `sum a_i`, which for a dozen assets and `a_i = 0.1` is above
  1 and says nothing.
* The means of losses would add, whatever their dependence. serac gives no mean: `expected_loss`
  is an interval and not an expected value, and no total has a `best`.

Only assets valued in the same currency and price year are summed. serac converts no currency and
adjusts nothing for inflation, so a scenario has one row of totals for each. Until 2026-12-30 every
loss was labelled with the default rule's USD 2026, whatever money the caller's value was in.

Avoided loss is the baseline loss times the share the warning avoids. It is **not** one loss
interval minus the other. Both cases are the same asset, the same flow and the same damage, so
one draw of value and damage applies to both and cancels out of everything except the share.
Subtracting opposite interval ends treated them as independent and credited a warning that saves
nothing with nearly the whole asset (fixed 2026-12-24).

Contract note
-------------
`AvoidedLossResponse` has three statuses -- `computed`,
`insufficient_input`, `not_implemented` -- and a `by_asset` list. A run with no usable input is
emitted as `status=insufficient_input`, with `notes` beginning `INSUFFICIENT INPUT:`, every
reason in `assumptions[]`, and every asset in `by_asset` carrying the input that stopped it.

This paragraph described contract 0.0.0 until 2026-09-10, and the code matched the paragraph
rather than the contract: a computation that ran reported `not_implemented`, `by_asset` was
never populated on any response, and the note explained itself by citing a version of the
schema that had not been current for a phase. The per-asset table still lives on
`CascadeLossResult` and is still written to the sidecar JSON; it now also reaches the public
response, which is where a downstream consumer looks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from serac.cascade.damage import (
    CASCADE_LOSS_VERSION,
    HYDROPOWER_COMPONENT_SHARE,
    LIVES_UNCOUNTABLE,
    WARNING_BENEFITS,
    DamageFunction,
    ParameterProvenance,
    ReplacementValueRule,
    all_assumptions,
    damage_function_for,
)
from serac.domain.avoided_loss import (
    AssetScenarioLoss,
    AvoidedLossRequest,
    AvoidedLossResponse,
    AvoidedLossStatus,
    ExposureItem,
    InterventionKind,
    LossBlockedBy,
    MoneyRange,
    ScenarioLoss,
    WarningScenario,
)
from serac.domain.chance_only import why_chance_only
from serac.domain.common import Range
from serac.domain.door import PRIOR_FORECASTER, why_unusable
from serac.domain.events import AssetType
from serac.domain.forecast import CascadeForecast, TransectArrival
from serac.errors import SeracError

TOTALS_ARE = (
    "A total is the sum of the costed assets' low ends and the sum of their high ends. It holds "
    "their true total if each of their ranges holds that asset's loss. Assets that could not be "
    "costed are not in it. It is not a range with a known chance, "
    "and not an expected value: the ranges it adds are not certain limits."
)

INSUFFICIENT_INPUT_PREFIX = "INSUFFICIENT INPUT"
"""Written into `AvoidedLossResponse.notes` when the contract's only honest status is
`not_implemented` even though the computation ran. See the module docstring."""


class ChanceOnlyLossError(SeracError):
    """The forecast gives shares of simulations, and the engine would count each as certain."""


class UnusableLossInputError(SeracError):
    """A figure from this request would say something false. Nothing is computed."""


class BlockReason(StrEnum):
    """Why one asset could not be costed. Ordered by how early the chain stops."""

    no_transect = "no_transect"
    no_arrival = "no_arrival"
    no_flow_depth = "no_flow_depth"
    no_replacement_value = "no_replacement_value"


BLOCK_DETAIL: dict[BlockReason, str] = {
    BlockReason.no_transect: (
        "the exposure record names no transect, so no arrival in the forecast can be attached "
        "to this asset"
    ),
    BlockReason.no_arrival: (
        "the forecast carries no arrival at this asset's transect: the model does not reach "
        "it. That is a model output, NOT a statement that the asset is safe"
    ),
    BlockReason.no_flow_depth: (
        "the arrival at this asset's transect carries no peak stage, so there is no depth to "
        "put into a damage function"
    ),
    BlockReason.no_replacement_value: (
        "no replacement value: the caller supplied none, the asset record holds no sourced one, "
        "and serac has no input from which it may derive one"
    ),
}


SURGE_ONLY_DETAIL = (
    "the forecast gives no arrival of the first flow at this asset's transect, and it lists the "
    "place for a surge from a dam breach. serac has no depth for that surge, so its loss is not "
    "known. That is NOT a statement that the asset is safe"
)
"""`no_arrival` at a place that the forecast names for a surge: "does not reach it" is false."""


def _as_contract_asset(loss: AssetLoss) -> AssetScenarioLoss:
    """Project the engine's per-asset row onto the public contract's subset of it.

    `AvoidedLossResponse.by_asset` has existed since contract 0.1.0 and nothing ever populated
    it, so every published response said `by_asset: []` while the engine held a full row per
    asset per scenario. An empty list there does not read as "not reported" — it reads as "no
    assets", which is the difference between an exposure nobody could cost and an exposure that
    is safe. `BlockReason` and `LossBlockedBy` carry identical members; the two names exist
    because one is internal and one is published.
    """
    return AssetScenarioLoss(
        asset_id=loss.asset_id,
        scenario_id=loss.scenario_id,
        determined=loss.determined,
        blocked_by=None if loss.blocked_by is None else LossBlockedBy(loss.blocked_by.value),
        blocked_detail=loss.blocked_detail,
        arrival_time_min=loss.arrival_time_min,
        lead_time_min=loss.lead_time_min,
        flow_depth_m=loss.flow_depth_m,
        replacement_value=loss.replacement_value,
        expected_loss=loss.expected_loss,
        avoided_vs_baseline=loss.avoided_vs_baseline,
    )


class AssetLoss(BaseModel):
    """One asset under one scenario. Everything numeric is an interval or is null."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_id: str
    asset_type: AssetType
    transect_id: str | None
    scenario_id: str
    determined: bool
    blocked_by: BlockReason | None = None
    blocked_detail: str | None = None
    arrival_time_min: Range | None = None
    lead_time_min: Range | None = None
    flow_depth_m: Range | None = None
    damage_fraction_low: float | None = Field(default=None, ge=0, le=1)
    damage_fraction_high: float | None = Field(default=None, ge=0, le=1)
    replacement_value: MoneyRange | None = None
    expected_loss: MoneyRange | None = None
    avoided_vs_baseline: MoneyRange | None = None
    components: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class CascadeLossResult:
    """The full run: the contract response plus the per-asset detail it cannot carry."""

    response: AvoidedLossResponse
    by_asset: list[AssetLoss]
    determined_asset_ids: list[str]
    undetermined: dict[str, BlockReason]
    lives_in_warned_zone: Range | None
    notes: list[str] = field(default_factory=list)

    @property
    def computed(self) -> bool:
        return self.response.status == AvoidedLossStatus.computed


def _money(
    low: float,
    high: float,
    *,
    currency: str,
    price_year: int,
    basis: str,
    best: float | None = None,
) -> MoneyRange:
    lo, hi = (low, high) if low <= high else (high, low)
    return MoneyRange(
        low=max(0.0, lo),
        high=max(0.0, hi),
        best=best,
        currency=currency,
        price_year=price_year,
        basis=basis,
    )


def replacement_value_for(
    item: ExposureItem,
    asset_capacity_mw: Range | None,
    rule: ReplacementValueRule,
) -> MoneyRange | None:
    """The caller's value if given; else derived from an asset-specific input; else None."""
    if item.replacement_value is not None:
        return item.replacement_value
    if item.asset_type != AssetType.hydropower_plant or asset_capacity_mw is None:
        return None
    capacity_low = asset_capacity_mw.low
    capacity_high = asset_capacity_mw.high
    return _money(
        capacity_low * rule.hydropower_usd_per_mw_low,
        capacity_high * rule.hydropower_usd_per_mw_high,
        currency=rule.currency,
        price_year=rule.price_year,
        basis=(
            f"derived: installed capacity {capacity_low:g}-{capacity_high:g} MW x "
            f"{rule.hydropower_usd_per_mw_low / 1e6:g}-"
            f"{rule.hydropower_usd_per_mw_high / 1e6:g} million {rule.currency}/MW "
            f"({rule.provenance}; the replacement-value entry in assumptions gives the origin)"
        ),
    )


def _depth_interval(arrival: TransectArrival) -> Range | None:
    return arrival.peak_stage_m


def _weighted_damage(
    asset_type: AssetType, depth: Range
) -> tuple[float, float, list[tuple[DamageFunction, float]]]:
    """(low, high) damage fraction and the component weights that produced it."""
    functions = damage_function_for(asset_type)
    if not functions:
        raise ValueError(f"no damage function registered for {asset_type}")
    if asset_type == AssetType.hydropower_plant:
        weighted = [(f, HYDROPOWER_COMPONENT_SHARE[f.id]) for f in functions]
    else:
        weighted = [(f, 1.0 / len(functions)) for f in functions]
    low = 0.0
    high = 0.0
    for function, share in weighted:
        f_low, f_high = function.interval(depth.low, depth.high)
        low += share * f_low
        high += share * f_high
    return (min(low, 1.0), min(high, 1.0), weighted)


def _lead_time(arrival: TransectArrival, scenario: WarningScenario) -> Range | None:
    """The scenario's own lead time when it states one, else the forecast's."""
    if scenario.intervention == InterventionKind.none:
        return None
    # The arrival's own lead time wins: it is per-transect and comes from the forecast, where
    # the scenario's is one span across the whole request. The scenario is the fallback.
    return arrival.lead_time_min or scenario.lead_time_min


def _refuse_long_lead(arrival: TransectArrival, scenario: WarningScenario) -> None:
    """The rule that `TransectArrival` holds its own lead time to, for the scenario's (gap 289)."""
    lead, when = scenario.lead_time_min, arrival.arrival_time_min
    if arrival.lead_time_min is not None or lead is None:
        return
    if lead.low > when.low or lead.high > when.high:
        raise UnusableLossInputError(
            f"REFUSED, no loss was computed: the scenario {scenario.scenario_id} states a lead "
            f"time of {lead.low:g}-{lead.high:g} min, and the forecast gives an arrival of "
            f"{when.low:g}-{when.high:g} min at {arrival.transect_id}. No warning can be given "
            "before the origin, so no lead time is longer than the arrival. Give the lead time of "
            "each place in the forecast, or a scenario that fits every place it is used for"
        )


def _asset_loss(
    item: ExposureItem,
    forecast: CascadeForecast,
    scenario: WarningScenario,
    capacity: Range | None,
    rule: ReplacementValueRule,
) -> AssetLoss:
    base = {
        "asset_id": item.asset_id,
        "asset_type": item.asset_type,
        "transect_id": item.transect_id,
        "scenario_id": scenario.scenario_id,
    }

    def blocked(reason: BlockReason, **extra: object) -> AssetLoss:
        return AssetLoss(
            **base,  # type: ignore[arg-type]
            determined=False,
            blocked_by=reason,
            blocked_detail=BLOCK_DETAIL[reason],
            **extra,  # type: ignore[arg-type]
        )

    if item.transect_id is None:
        return blocked(BlockReason.no_transect)
    arrival = next(
        (a for a in forecast.transect_arrivals if a.transect_id == item.transect_id), None
    )
    if arrival is None:
        loss = blocked(BlockReason.no_arrival)
        if item.transect_id in _surge_places(forecast):
            loss = loss.model_copy(update={"blocked_detail": SURGE_ONLY_DETAIL})
        return loss
    _refuse_long_lead(arrival, scenario)
    lead = _lead_time(arrival, scenario)
    depth = _depth_interval(arrival)
    if depth is None:
        return blocked(
            BlockReason.no_flow_depth,
            arrival_time_min=arrival.arrival_time_min,
            lead_time_min=lead,
        )
    value = replacement_value_for(item, capacity, rule)
    if value is None:
        return blocked(
            BlockReason.no_replacement_value,
            arrival_time_min=arrival.arrival_time_min,
            lead_time_min=lead,
            flow_depth_m=depth,
        )

    _refuse_zero_value(item.asset_id, value)
    damage_low, damage_high, weighted = _weighted_damage(item.asset_type, depth)
    baseline_low = value.low * damage_low
    baseline_high = value.high * damage_high
    benefit = WARNING_BENEFITS[item.asset_type]
    if lead is None:
        share_low = share_high = 0.0
        basis_tail = "no warning (baseline)"
    else:
        # The pessimistic end of the loss interval pairs with the pessimistic (short) lead
        # time, so the interval never narrows because a warning was assumed to be timely.
        share_low, _ = benefit.avoidable_share(lead.low)
        _, share_high = benefit.avoidable_share(lead.high)
        basis_tail = (
            f"warning with lead time {lead.low:g}-{lead.high:g} min avoids "
            f"{share_low:.1%}-{share_high:.1%} (stated in assumptions for {item.asset_type})"
        )
    loss_low = baseline_low * (1.0 - share_high)
    loss_high = baseline_high * (1.0 - share_low)
    # avoided = value * damage * share, with one draw of value and damage for both cases. It rises
    # with every factor, so its extremes are the products of the matching ends, also when the
    # share is itself uncertain. No usable lead time means share 0-0 and exactly zero avoided.
    avoided = _money(
        baseline_low * share_low,
        baseline_high * share_high,
        currency=value.currency,
        price_year=value.price_year,
        basis=(
            "baseline loss x avoidable share, the same value and damage draw in both cases; "
            f"{basis_tail}"
        ),
    )
    return AssetLoss(
        **base,  # type: ignore[arg-type]
        determined=True,
        arrival_time_min=arrival.arrival_time_min,
        lead_time_min=lead,
        flow_depth_m=depth,
        damage_fraction_low=damage_low,
        damage_fraction_high=damage_high,
        replacement_value=value,
        expected_loss=_money(
            loss_low,
            loss_high,
            currency=value.currency,
            price_year=value.price_year,
            basis=(
                f"replacement value x damage fraction {damage_low:.3f}-{damage_high:.3f} at "
                f"depth {depth.low:g}-{depth.high:g} m; {basis_tail}"
            ),
        ),
        avoided_vs_baseline=avoided if scenario.intervention != InterventionKind.none else None,
        components=[f"{f.id}@{share:.2f}" for f, share in weighted],
    )


def _refuse_zero_value(asset_id: str, value: MoneyRange) -> None:
    if value.high <= 0:
        raise UnusableLossInputError(
            f"REFUSED, no loss was computed: the replacement value of {asset_id} is zero, and the "
            "asset would be shown with no loss. A value that is not known is null"
        )


def _surge_places(forecast: CascadeForecast) -> list[str]:
    if forecast.damming is None:
        return []
    return list(dict.fromkeys(s.transect_id for s in forecast.damming.secondary_surges))


def _surge_not_counted(forecast: CascadeForecast) -> str | None:
    """What a reader has to know when the forecast speaks of a dam and the figures do not."""
    damming = forecast.damming
    if damming is None or damming.probability.high <= 0:
        return None
    places = ", ".join(_surge_places(forecast))
    return (
        "The forecast gives a chance that a landslide dam forms. No figure here holds a loss from "
        "its breach"
        + (f", which the forecast lists for {places}" if places else "")
        + ". That loss is not known. It is not zero."
    )


def _aggregate(
    losses: list[AssetLoss], scenario: WarningScenario, total: int
) -> list[ScenarioLoss]:
    """One row per currency and price year: nothing is converted, so nothing else can be added."""
    groups: dict[tuple[str, int], list[AssetLoss]] = {}
    for loss in losses:
        if loss.determined and loss.expected_loss is not None:
            key = (loss.expected_loss.currency, loss.expected_loss.price_year)
            groups.setdefault(key, []).append(loss)
    costed = sum(len(g) for g in groups.values())
    rows: list[ScenarioLoss] = []
    for (currency, price_year), group in sorted(groups.items()):
        scope = f"{len(group)} asset(s) valued in {currency} at {price_year} prices"
        if len(groups) > 1:
            scope += (
                f" ({', '.join(x.asset_id for x in group)}); {costed - len(group)} more costed "
                "asset(s) are in other rows, in other money, and must not be added to this one"
            )
        avoided: MoneyRange | None = None
        if scenario.intervention != InterventionKind.none:
            avoided = _money(
                sum(x.avoided_vs_baseline.low for x in group if x.avoided_vs_baseline),
                sum(x.avoided_vs_baseline.high for x in group if x.avoided_vs_baseline),
                currency=currency,
                price_year=price_year,
                basis=(
                    f"sum over {scope}; {total - costed} of {total} asset(s) are undetermined and "
                    "contribute nothing, which is a gap in coverage rather than a zero loss. "
                    f"{TOTALS_ARE}"
                ),
            )
        rows.append(
            ScenarioLoss(
                scenario_id=scenario.scenario_id,
                expected_loss=_money(
                    sum(x.expected_loss.low for x in group if x.expected_loss),
                    sum(x.expected_loss.high for x in group if x.expected_loss),
                    currency=currency,
                    price_year=price_year,
                    basis=(
                        f"sum over {scope}; {total - costed} of {total} asset(s) are undetermined "
                        f"(see by_asset[].blocked_by) and are NOT counted as zero. {TOTALS_ARE}"
                    ),
                ),
                expected_fatalities=None,
                avoided_vs_baseline=avoided,
            )
        )
    return rows


def _refuse_unusable(request: AvoidedLossRequest, stamp: datetime) -> None:
    forecast = request.forecast
    if stamp.tzinfo is None:
        raise UnusableLossInputError("computed_utc must be a timezone-aware datetime")
    problems = why_unusable(forecast)
    if stamp < forecast.issued_utc:
        problems.append(
            f"it was issued at {forecast.issued_utc.isoformat()} and the loss is computed at "
            f"{stamp.isoformat()}, before it exists, so one of the two clocks is wrong"
        )
    if forecast.model.name == PRIOR_FORECASTER and any(
        a.peak_stage_m is not None for a in forecast.transect_arrivals
    ):
        problems.append(
            "it is a design prior and no forecast of an event, and the prior has no depth, so "
            "somebody added the depths it gives"
        )
    if problems:
        raise UnusableLossInputError(
            f"REFUSED, no loss was computed from {forecast.forecast_id}: {'; '.join(problems)}. "
            "The loss is not known. It is not zero"
        )
    for item in request.exposure:
        if item.replacement_value is not None:
            _refuse_zero_value(item.asset_id, item.replacement_value)


def compute_avoided_loss(
    request: AvoidedLossRequest,
    *,
    capacities: dict[str, Range] | None = None,
    rule: ReplacementValueRule | None = None,
    computed_utc: datetime | None = None,
    extra_assumptions: list[str] | None = None,
) -> CascadeLossResult:
    """Evaluate every scenario against every exposed asset.

    `capacities` maps asset id -> installed capacity, read from the AOI record by the caller;
    the exposure contract has no capacity field, so a derived hydropower value needs it.

    A forecast that gives only shares of simulations is refused (`ChanceOnlyLossError`), and so is
    every input from which a false figure would follow (`UnusableLossInputError`).
    """
    stamp = computed_utc or datetime.now(tz=UTC)
    if marks := why_chance_only(request.forecast):
        raise ChanceOnlyLossError(
            "REFUSED, no loss was computed: this forecast lists every place that at least one "
            "simulation reached, and the loss at each would be counted as if the flow were certain "
            "to reach it (ADR-0019, decision 10). The loss is not known. It is not zero. "
            f"Recognised because {'; '.join(marks)}"
        )
    _refuse_unusable(request, stamp)
    value_rule = rule or ReplacementValueRule()
    capacity_by_id = capacities or {}
    forecast = request.forecast
    by_asset: list[AssetLoss] = []
    losses: list[ScenarioLoss] = []

    for scenario in request.scenarios:
        scenario_losses = [
            _asset_loss(item, forecast, scenario, capacity_by_id.get(item.asset_id), value_rule)
            for item in request.exposure
        ]
        by_asset.extend(scenario_losses)
        losses.extend(_aggregate(scenario_losses, scenario, len(request.exposure)))

    baseline_id = next(
        s.scenario_id for s in request.scenarios if s.intervention == InterventionKind.none
    )
    determined_ids = sorted(
        {x.asset_id for x in by_asset if x.determined and x.scenario_id == baseline_id}
    )
    undetermined = {
        x.asset_id: x.blocked_by
        for x in by_asset
        if x.scenario_id == baseline_id and not x.determined and x.blocked_by is not None
    }

    assumptions = all_assumptions(value_rule)
    assumptions.extend(forecast.assumptions)
    if (surge := _surge_not_counted(forecast)) is not None:
        assumptions.append(surge)
    if extra_assumptions:
        assumptions.extend(extra_assumptions)
    assumptions.append(
        TOTALS_ARE
        if determined_ids
        # No total is given, and stored records hold this sentence word for word.
        else "Aggregation is comonotonic: interval endpoints are summed with endpoints, because "
        "every asset is costed with the same stated parameters and their errors move together."
    )
    if undetermined:
        assumptions.append(
            f"{len(undetermined)} of {len(request.exposure)} exposed asset(s) could not be "
            "costed and are reported as undetermined, not as zero loss: "
            + "; ".join(
                f"{asset_id} ({reason})" for asset_id, reason in sorted(undetermined.items())
            )
        )

    if not determined_ids:
        detail = {x.asset_id: x.blocked_detail for x in by_asset if x.scenario_id == baseline_id}
        response = AvoidedLossResponse(
            request_id=request.request_id,
            # `insufficient_input`, not `not_implemented`: the computation *is* implemented and
            # it ran. It produced no numbers because it was given no usable input, and the
            # contract has carried a status for exactly that since 0.1.0. This response said
            # `not_implemented` until 2026-09-10, and explained itself with a note claiming
            # "Contract 0.0.0 has no 'insufficient_input' status" — untrue of the contract it
            # was being emitted under, and it made a working engine look unbuilt.
            status=AvoidedLossStatus.insufficient_input,
            computed_utc=stamp,
            # The contract permits a model on a response that carries no losses, and naming the
            # hazard input that produced nothing is more use to a reader than omitting it.
            model=forecast.model,
            assumptions=assumptions,
            losses=[],
            by_asset=[_as_contract_asset(x) for x in by_asset],
            notes=(
                f"{INSUFFICIENT_INPUT_PREFIX}: the computation ran and costed 0 of "
                f"{len(request.exposure)} exposed assets. "
                + "; ".join(f"{asset_id}: {detail[asset_id]}" for asset_id in sorted(undetermined))
                + ". Every asset appears in by_asset with the input that stopped it, so a "
                "reader can see which are unassessable rather than inferring zero loss."
            ),
        )
        return CascadeLossResult(
            response=response,
            by_asset=by_asset,
            determined_asset_ids=[],
            undetermined=undetermined,
            lives_in_warned_zone=None,
            notes=[LIVES_UNCOUNTABLE],
        )

    response = AvoidedLossResponse(
        request_id=request.request_id,
        status=AvoidedLossStatus.computed,
        computed_utc=stamp,
        by_asset=[_as_contract_asset(x) for x in by_asset],
        model=forecast.model,
        assumptions=assumptions,
        losses=losses,
        notes=(
            f"serac.cascade v{CASCADE_LOSS_VERSION}: costed "
            f"{len(determined_ids)} of {len(request.exposure)} exposed asset(s); "
            f"{len(undetermined)} undetermined (never zero). Expected fatalities and "
            "lives-in-warned-zone are null: " + LIVES_UNCOUNTABLE
        ),
    )
    return CascadeLossResult(
        response=response,
        by_asset=by_asset,
        determined_asset_ids=determined_ids,
        undetermined=undetermined,
        lives_in_warned_zone=None,
        notes=[LIVES_UNCOUNTABLE],
    )


def parameter_provenance_summary() -> dict[str, str]:
    """A flat map of every parameter group to its provenance, for a report header."""
    return {
        "damage_functions": ParameterProvenance.assumption.value,
        "replacement_values": ParameterProvenance.assumption.value,
        "warning_benefit": ParameterProvenance.assumption.value,
        "hazard_input": "from the forecast supplied in the request",
        "exposure": "from data/aoi/<aoi>/exposed_assets.geojson, each feature sourced",
    }
