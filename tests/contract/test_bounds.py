"""Values that no forecast can mean are refused, by the model and by the published schema (gap 78).

Nothing here is a number about any real place: every forecast is the fictional check fixture.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from serac.alerting.example import check_forecast
from serac.domain.avoided_loss import AssetScenarioLoss, AvoidedLossResponse
from serac.domain.forecast import LONGEST_SIMULATION_MIN, CascadeForecast, TransectReach
from serac.domain.geo import ExposedAsset
from serac.models.runout.design_v2 import HORIZON_S
from serac.models.runout.params import SolverSettings
from serac.validation.underwriting import schema_errors

Path_ = tuple[str | int, ...]

ARRIVAL: Path_ = ("transect_arrivals", 0)
SURGE: Path_ = ("damming", "secondary_surges", 0)
NEVER_NEGATIVE: list[Path_] = [
    (*ARRIVAL, "peak_stage_m"),
    (*ARRIVAL, "peak_discharge_m3s"),
    ("damming", "dam_height_m"),
    ("damming", "lake_volume_m3"),
    (*SURGE, "peak_discharge_m3s"),
]
NOT_PAST_THE_SIMULATION: list[Path_] = [
    (*ARRIVAL, "arrival_time_min"),
    (*ARRIVAL, "lead_time_min"),
    (*SURGE, "arrival_after_breach_min"),
]


def _schema(repo_root: Path, name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(
        (repo_root / "contracts" / f"{name}.v0.json").read_text("utf-8")
    )
    return loaded


def _at(payload: Any, path: Path_) -> Any:
    for key in path:
        payload = payload[key]
    return payload


def _forecast_with(path: Path_, **change: float | None) -> dict[str, Any]:
    payload = check_forecast().model_dump(mode="json")
    _at(payload, path).update(change)
    return payload


def _refused_by_both(repo_root: Path, payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        CascadeForecast.model_validate(payload)
    assert schema_errors(_schema(repo_root, "cascade-forecast"), payload)


def _accepted_by_both(repo_root: Path, payload: dict[str, Any]) -> None:
    CascadeForecast.model_validate(payload)
    assert schema_errors(_schema(repo_root, "cascade-forecast"), payload) == []


def test_the_bound_on_time_is_the_longest_simulation_serac_runs() -> None:
    assert LONGEST_SIMULATION_MIN == HORIZON_S / 60.0
    assert SolverSettings().max_time_s / 60.0 <= LONGEST_SIMULATION_MIN


@pytest.mark.parametrize("path", NEVER_NEGATIVE)
@pytest.mark.parametrize("key", ["low", "high", "best"])
def test_a_negative_depth_flow_or_size_is_refused(repo_root: Path, path: Path_, key: str) -> None:
    _refused_by_both(repo_root, _forecast_with(path, **{key: -1.0}))


@pytest.mark.parametrize("path", NEVER_NEGATIVE)
def test_zero_is_accepted(repo_root: Path, path: Path_) -> None:
    _accepted_by_both(repo_root, _forecast_with(path, low=0.0, high=0.0, best=0.0))


@pytest.mark.parametrize("path", NOT_PAST_THE_SIMULATION)
@pytest.mark.parametrize("high", [LONGEST_SIMULATION_MIN + 0.001, 5.0e7])
def test_a_time_past_the_longest_simulation_is_refused(
    repo_root: Path, path: Path_, high: float
) -> None:
    _refused_by_both(repo_root, _forecast_with(path, high=high))


@pytest.mark.parametrize("path", NOT_PAST_THE_SIMULATION)
def test_the_longest_simulation_itself_is_accepted(repo_root: Path, path: Path_) -> None:
    payload = _forecast_with(path, high=LONGEST_SIMULATION_MIN)
    if path == (*ARRIVAL, "lead_time_min"):  # a lead is never longer than its arrival
        _at(payload, (*ARRIVAL, "arrival_time_min"))["high"] = LONGEST_SIMULATION_MIN
    _accepted_by_both(repo_root, payload)


def test_a_dam_that_stands_for_a_month_is_accepted(repo_root: Path) -> None:
    """Nothing serac runs says when a dam breaks, so no limit on that time would be more than taste
    (gap 287). It cannot be negative."""
    path = ("damming", "breach_time_after_formation_min")
    _accepted_by_both(repo_root, _forecast_with(path, high=30 * 1440.0))
    _refused_by_both(repo_root, _forecast_with(path, low=-1.0, best=None))


def test_a_negative_lead_time_still_says_that_the_alert_came_too_late(repo_root: Path) -> None:
    _accepted_by_both(
        repo_root, _forecast_with((*ARRIVAL, "lead_time_min"), low=-20.0, high=-5.0, best=-10.0)
    )


def _reach(horizon_min: float) -> TransectReach:
    return TransectReach.model_validate(
        {
            "transect_id": "fictional-transect-a",
            "probability": {
                "low": 0.0,
                "best": 0.5,
                "high": 1.0,
                "unit": "probability",
                "source_refs": ["fictional"],
            },
            "horizon_min": horizon_min,
            "runs_used": 2,
            "runs_arrived": 1,
            "runs_stopped_short": 1,
            "runs_still_moving": 0,
            "runs_failed": 0,
        }
    )


def test_a_simulation_longer_than_any_of_serac_is_refused(repo_root: Path) -> None:
    with pytest.raises(ValidationError):
        _reach(LONGEST_SIMULATION_MIN + 1.0)
    schema = _schema(repo_root, "cascade-forecast")["$defs"]["TransectReach"]
    assert schema["properties"]["horizon_min"]["maximum"] == LONGEST_SIMULATION_MIN


def test_an_arrival_past_the_horizon_of_its_own_simulations_is_refused() -> None:
    """A rule between two fields: the model's only, JSON Schema cannot say it."""
    payload = check_forecast().model_dump(mode="json")
    payload["transect_arrivals"] = payload["transect_arrivals"][:1]
    payload["damming"] = None
    high = payload["transect_arrivals"][0]["arrival_time_min"]["high"]
    payload["transect_reach"] = [_reach(high).model_dump(mode="json")]
    CascadeForecast.model_validate(payload)
    payload["transect_reach"] = [_reach(high - 1.0).model_dump(mode="json")]
    with pytest.raises(ValidationError, match="horizon"):
        CascadeForecast.model_validate(payload)


def _row(**ranges: dict[str, Any]) -> dict[str, Any]:
    return {
        "asset_id": "fictional-plant",
        "scenario_id": "no-warning",
        "determined": False,
        "blocked_by": "no_replacement_value",
        **ranges,
    }


def _values(low: float, high: float, unit: str) -> dict[str, Any]:
    return {"low": low, "high": high, "unit": unit, "source_refs": ["fictional"]}


@pytest.mark.parametrize(
    "ranges",
    [
        {"arrival_time_min": _values(10.0, 20.0, "s")},
        {"arrival_time_min": _values(-1.0, 20.0, "min")},
        {"arrival_time_min": _values(10.0, 5.0e7, "min")},
        {"flow_depth_m": _values(-2.0, 1.0, "m")},
        {"flow_depth_m": _values(1.0, 2.0, "cm")},
        {"lead_time_min": _values(1.0, 2.0, "h")},
    ],
)
def test_a_row_of_the_response_holds_to_the_same_rules(
    repo_root: Path, ranges: dict[str, dict[str, Any]]
) -> None:
    with pytest.raises(ValidationError):
        AssetScenarioLoss.model_validate(_row(**ranges))
    assert schema_errors(_schema(repo_root, "asset-scenario-loss"), _row(**ranges))


@pytest.mark.parametrize("field", ["lives_in_warned_zone", "expected_fatalities"])
@pytest.mark.parametrize(("low", "unit"), [(-3.0, "persons"), (1.0, "households")])
def test_people_are_counted_in_persons_and_not_below_none(
    repo_root: Path, field: str, low: float, unit: str
) -> None:
    payload: dict[str, Any] = {
        "request_id": "fictional",
        "status": "computed",
        "computed_utc": "2026-01-01T00:00:00Z",
        "model": {"name": "fictional", "version": "0", "provenance": "stub"},
        "assumptions": ["fictional"],
        "losses": [
            {
                "scenario_id": "no-warning",
                "expected_loss": {
                    "low": 0.0,
                    "high": 1.0,
                    "currency": "USD",
                    "price_year": 2000,
                    "basis": "fictional",
                },
            }
        ],
    }
    people = _values(low, 5.0, unit)
    if field == "lives_in_warned_zone":
        payload[field] = people
    else:
        payload["losses"][0][field] = people
    with pytest.raises(ValidationError):
        AvoidedLossResponse.model_validate(payload)
    assert schema_errors(_schema(repo_root, "avoided-loss-response"), payload)


def _asset(repo_root: Path, kind: str) -> dict[str, Any]:
    for path in sorted((repo_root / "data" / "aoi").glob("*/exposed_assets.geojson")):
        for feature in json.loads(path.read_text("utf-8"))["features"]:
            if feature["properties"].get(kind):
                props = {k: v for k, v in feature["properties"].items() if k != "feature_type"}
                return {**props, "geometry": feature["geometry"]}
    raise AssertionError(f"no stored asset has {kind}")


@pytest.mark.parametrize("field", ["capacity_mw", "population"])
@pytest.mark.parametrize("change", [{"unit": "kW"}, {"low": -1.0}])
def test_an_exposed_asset_holds_to_its_units(
    repo_root: Path, field: str, change: dict[str, Any]
) -> None:
    asset = _asset(repo_root, field)
    schema = _schema(repo_root, "exposed-asset")
    ExposedAsset.model_validate(asset)
    assert schema_errors(schema, asset) == []
    asset[field] = {**asset[field], **change, "best": None, "estimates": []}
    with pytest.raises(ValidationError):
        ExposedAsset.model_validate(asset)
    assert schema_errors(schema, asset)


def test_the_schema_holds_an_estimate_to_the_unit_of_its_field(repo_root: Path) -> None:
    payload = _forecast_with((*ARRIVAL, "arrival_time_min"))
    payload["transect_arrivals"][0]["arrival_time_min"]["estimates"] = [
        {"low": 10.0, "high": 20.0, "unit": "s", "source_ref": "fictional"}
    ]
    _refused_by_both(repo_root, payload)


@pytest.mark.parametrize(
    ("path", "low", "high"),
    [
        ((*ARRIVAL, "peak_stage_m"), -50.0, -10.0),
        ((*ARRIVAL, "arrival_time_min"), 10.0, 5.0e7),
        (("damming", "probability"), 0.5, 7.0),
    ],
)
def test_an_estimate_holds_to_the_limits_of_its_field(
    repo_root: Path, path: Path_, low: float, high: float
) -> None:
    payload = check_forecast().model_dump(mode="json")
    field = _at(payload, path)
    field["estimates"] = [
        {"low": low, "high": high, "unit": field["unit"], "source_ref": "fictional"}
    ]
    _refused_by_both(repo_root, payload)


@pytest.mark.parametrize("change", [{"low": 31.0, "high": 40.0}, {"low": 12.0, "high": 20.0}])
def test_a_lead_time_longer_than_its_arrival_is_refused(change: dict[str, float]) -> None:
    """A rule between two fields, so the model's only. No alert can be before the origin."""
    payload = _forecast_with((*ARRIVAL, "lead_time_min"), best=None, **change)
    with pytest.raises(ValidationError, match="lead_time_min"):
        CascadeForecast.model_validate(payload)
