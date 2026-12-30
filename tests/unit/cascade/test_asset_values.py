"""Published asset costs in the loss engine. Every number comes from a synthetic fixture."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from serac.alerting.example import check_forecast, check_request
from serac.cascade.compute import BlockReason, compute_avoided_loss
from serac.cascade.exposure import bundle_from, load_exposure
from serac.cascade.table import render_loss_table
from serac.domain.avoided_loss import AvoidedLossResponse, MoneyRange
from serac.domain.common import FieldNote, FieldNoteReason, Range
from serac.domain.events import AssetType
from serac.domain.geo import AOI, AssetStatus, ExposedAsset, SourcedValue
from serac.domain.geometry import Point

LHENDE = "lhende-khola-trishuli"
TRANSECT = "fictional-transect-a"


@pytest.fixture(scope="module")
def synthetic(repo_root: Path) -> dict[str, Any]:
    path = repo_root / "tests/fixtures/synthetic/asset_values/values.json"
    doc: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    assert doc["provenance"] == "synthetic"
    return doc


def _plant(**fields: Any) -> ExposedAsset:
    return ExposedAsset(
        id="fictional-plant",
        aoi_id="fictional-check-aoi",
        name="Fictional plant",
        asset_type=AssetType.hydropower_plant,
        status=AssetStatus.unknown,
        geometry=Point(type="Point", coordinates=(0.0, 0.0)),
        capacity_mw=Range(low=1.0, high=1.0, unit="MW", source_refs=["synthetic-source"]),
        transect_id=TRANSECT,
        geometry_quality="hand_digitised_approximate",
        source_refs=["synthetic-source"],
        **fields,
    )


def _bundle(asset: ExposedAsset) -> Any:
    aoi = AOI.model_construct(id="fictional-check-aoi", name="fictional", transects=[])
    return bundle_from(aoi, [asset], [])


def test_losses_keep_the_money_of_the_value_and_are_never_mixed(synthetic: dict[str, Any]) -> None:
    """Until 2026-12-30 every loss was labelled USD 2026 and all of them were added up."""
    request = check_request()
    exposure = [
        item.model_copy(
            update={"replacement_value": MoneyRange(**synthetic["values"][item.asset_id])}
        )
        if item.asset_id in synthetic["values"]
        else item
        for item in request.exposure
    ]
    result = compute_avoided_loss(request.model_copy(update={"exposure": exposure}))
    for row in result.by_asset:
        if row.determined:
            value = synthetic["values"][row.asset_id]
            for money in (row.expected_loss, row.avoided_vs_baseline):
                if money is not None:
                    assert money.currency == value["currency"]
                    assert money.price_year == value["price_year"]
                    assert money.high <= value["high"]
    baseline = [x for x in result.response.losses if x.scenario_id == "no-warning"]
    units = [(x.expected_loss.currency, x.expected_loss.price_year) for x in baseline]
    assert units == [("NPR", 2003), ("NPR", 2024), ("USD", 2024)]
    for total in baseline:
        assert "must not be added" in total.expected_loss.basis
        rows = [
            x.expected_loss.high
            for x in result.by_asset
            if x.scenario_id == "no-warning"
            and x.expected_loss is not None
            and x.expected_loss.currency == total.expected_loss.currency
            and x.expected_loss.price_year == total.expected_loss.price_year
        ]
        assert total.expected_loss.high == pytest.approx(sum(rows))
    AvoidedLossResponse.model_validate(result.response.model_dump())


def test_a_recorded_value_reaches_the_engine(synthetic: dict[str, Any]) -> None:
    bundle = _bundle(_plant(replacement_value=SourcedValue(**synthetic["sourced_value"])))
    money = bundle.items[0].replacement_value
    assert (money.low, money.high, money.currency, money.price_year) == (100.0, 200.0, "NPR", 2003)
    assert money.best is None
    assert "as_built_cost" in money.basis and "synthetic-source" in money.basis


def test_no_value_is_derived_where_a_search_found_none() -> None:
    """Capacity alone allows a derived value; a recorded null forbids it."""
    note = FieldNote(reason=FieldNoteReason.not_public, notes="synthetic: searched, none found")
    for asset, derived in ((_plant(), True), (_plant(replacement_value_note=note), False)):
        bundle = _bundle(asset)
        assert ("fictional-plant" in bundle.capacities) is derived
        request = check_request().model_copy(update={"exposure": bundle.items})
        result = compute_avoided_loss(request, capacities=bundle.capacities)
        assert all(row.determined is derived for row in result.by_asset)
        if not derived:
            assert {r.blocked_by for r in result.by_asset} == {BlockReason.no_replacement_value}
            assert all(r.expected_loss is None for r in result.by_asset)
            assert result.response.losses == []


def test_a_value_needs_a_source_and_excludes_a_note(synthetic: dict[str, Any]) -> None:
    good = synthetic["sourced_value"]
    for bad in ({"source_refs": []}, {"low": 0.0}, {"covers": ""}):
        with pytest.raises(ValidationError):
            SourcedValue(**{**good, **bad})
    note = FieldNote(reason=FieldNoteReason.not_public, notes="synthetic: searched, none found")
    with pytest.raises(ValidationError, match="replacement_value_note"):
        _plant(replacement_value=SourcedValue(**good), replacement_value_note=note)


def test_an_asset_written_before_the_fields_existed_still_validates() -> None:
    old = _plant().model_dump(mode="json")
    for name in ("contract_version", "replacement_value", "replacement_value_note"):
        del old[name]
    assert ExposedAsset.model_validate(old).replacement_value is None


def test_a_made_up_depth_at_every_transect_costs_five_lhende_assets(
    repo_root: Path, synthetic: dict[str, Any]
) -> None:
    """Shows what stops each asset once a depth is known. The depth is invented, not a forecast."""
    exposure = load_exposure(repo_root, LHENDE)
    forecast = check_forecast()
    first = forecast.transect_arrivals[0]
    arrival, stage = synthetic["what_if"]["arrival_time_min"], synthetic["what_if"]["peak_stage_m"]
    assert first.arrival_time_min is not None and first.peak_stage_m is not None
    arrivals = [
        first.model_copy(
            update={
                "transect_id": transect,
                "arrival_time_min": first.arrival_time_min.model_copy(
                    update={"low": arrival[0], "high": arrival[1], "best": None}
                ),
                "peak_stage_m": first.peak_stage_m.model_copy(
                    update={"low": stage[0], "high": stage[1], "best": None}
                ),
            }
        )
        for transect in exposure.transect_ids
    ]
    request = check_request(forecast.model_copy(update={"transect_arrivals": arrivals}))
    result = compute_avoided_loss(
        request.model_copy(update={"exposure": exposure.items}), capacities=exposure.capacities
    )
    assert set(result.determined_asset_ids) == {
        "rasuwagadhi-hep",
        "chilime-hep",
        "upper-trishuli-3a",
        "upper-trishuli-3b",
        "upper-trishuli-1",
    }
    blocked = {r.asset_id: r.blocked_by for r in result.by_asset if not r.determined}
    assert blocked.pop("sanjen-hep") is BlockReason.no_transect
    assert blocked.pop("sanjen-upper-hep") is BlockReason.no_transect
    assert len(blocked) == 7
    assert set(blocked.values()) == {BlockReason.no_replacement_value}
    assert "SOURCED for 7 of 14" in render_loss_table(result, exposure)


def test_figures_that_contradict_a_recorded_value_are_listed_with_it(repo_root: Path) -> None:
    """The owner's two tables disagree about Upper Trishuli 3A, as they do about two null assets."""
    path = repo_root / "data/aoi" / LHENDE / "exposed_assets.geojson"
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    value = {f["properties"]["id"]: f["properties"].get("replacement_value") for f in features}
    listed = [e for e in value["upper-trishuli-3a"]["estimates"] if e["unit"] == "NPR"]
    assert any(e["high"] < 0.01 * value["upper-trishuli-3a"]["low"] for e in listed)
    assert "contradict" in value["upper-trishuli-3a"]["basis"]
    # neither lender says that interest is in the budget
    assert "neither lender says" in value["upper-trishuli-1"]["covers"]
