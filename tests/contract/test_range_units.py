"""Every `Range` whose field name states a unit must have that unit enforced, in both places.

A `Range` carries its unit as a string, so nothing stopped `arrival_time_min` from holding
seconds: the model validated it, the published JSON Schema validated it, and the CAP generator
printed the number followed by "min". The rule is now stated once per field and exported as a
`const`, so an outside consumer validating against `contracts/` gets the same refusal.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any, get_args, get_origin

import pytest
from pydantic import BaseModel, ValidationError

from serac.alerting.example import check_forecast, check_request
from serac.domain.avoided_loss import AssetScenarioLoss, AvoidedLossRequest
from serac.domain.common import Range, RangeUnit
from serac.domain.events import MassMovementEvent
from serac.domain.forecast import CascadeForecast
from serac.validation.underwriting import schema_errors

UNIT_OF_SUFFIX = {
    "_min": "min",
    "_days": "days",
    "_m": "m",
    "_km": "km",
    "_m3": "m3",
    "_m3s": "m3s",
    "_ms": "m/s",
}


def _models(annotation: Any) -> Iterator[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
    for arg in get_args(annotation):
        yield from _models(arg)


def _reachable(*roots: type[BaseModel]) -> list[type[BaseModel]]:
    seen: list[type[BaseModel]] = []
    queue = list(roots)
    while queue:
        model = queue.pop()
        if model in seen:
            continue
        seen.append(model)
        for info in model.model_fields.values():
            queue.extend(_models(info.annotation))
    return seen


def _units(annotation: Any, metadata: list[Any]) -> list[str]:
    found = [m.unit for m in metadata if isinstance(m, RangeUnit)]
    if get_origin(annotation) is Annotated:
        found += [m.unit for m in get_args(annotation)[1:] if isinstance(m, RangeUnit)]
    for arg in get_args(annotation):
        found += _units(arg, [])
    return found


def test_every_unit_suffixed_range_of_an_input_contract_declares_its_unit() -> None:
    """Computed over the models, so a new `*_min` field cannot be added without its unit."""
    checked: list[str] = []
    wrong: list[str] = []
    for model in _reachable(CascadeForecast, AvoidedLossRequest, MassMovementEvent):
        if model is Range:
            continue
        for name, info in model.model_fields.items():
            if Range not in list(_models(info.annotation)):
                continue
            suffix = max((s for s in UNIT_OF_SUFFIX if name.endswith(s)), key=len, default=None)
            declared = _units(info.annotation, list(info.metadata))
            checked.append(f"{model.__name__}.{name}")
            if not declared or (suffix is not None and declared != [UNIT_OF_SUFFIX[suffix]]):
                wrong.append(f"{model.__name__}.{name}: declares {declared}")
    assert len(checked) > 20, checked
    assert wrong == []


def test_the_response_rows_declare_their_units_too() -> None:
    """They were the exception until response 0.3.0."""
    for name, unit in (
        ("arrival_time_min", "min"),
        ("lead_time_min", "min"),
        ("flow_depth_m", "m"),
    ):
        info = AssetScenarioLoss.model_fields[name]
        assert _units(info.annotation, list(info.metadata)) == [unit]


def _forecast_schema(repo_root: Path) -> dict[str, Any]:
    text = (repo_root / "contracts" / "cascade-forecast.v0.json").read_text(encoding="utf-8")
    loaded: dict[str, Any] = json.loads(text)
    return loaded


def test_the_published_schema_accepts_the_right_units(repo_root: Path) -> None:
    payload = check_forecast().model_dump(mode="json")
    assert schema_errors(_forecast_schema(repo_root), payload) == []


@pytest.mark.parametrize(
    ("field", "change"),
    [
        ("arrival_time_min", {"unit": "s"}),
        ("arrival_time_min", {"low": -50.0}),
        ("peak_stage_m", {"unit": "cm"}),
        ("lead_time_min", {"unit": "h"}),
    ],
)
def test_the_published_schema_refuses_the_wrong_unit(
    repo_root: Path, field: str, change: dict[str, Any]
) -> None:
    payload = check_forecast().model_dump(mode="json")
    payload["transect_arrivals"][0][field].update(change)
    errors = schema_errors(_forecast_schema(repo_root), payload)
    assert errors, f"{field} {change} validates against the published contract"


def test_the_published_event_and_request_schemas_refuse_the_wrong_unit(repo_root: Path) -> None:
    contracts = repo_root / "contracts"
    event = json.loads((repo_root / "data" / "events" / "chamoli-2021.json").read_text("utf-8"))
    event_schema = json.loads((contracts / "mass-movement-event.v0.json").read_text("utf-8"))
    assert schema_errors(event_schema, event) == []
    event["fall_height_m"]["unit"] = "ft"
    assert schema_errors(event_schema, event)

    request = check_request().model_dump(mode="json")
    request_schema = json.loads((contracts / "avoided-loss.v0.json").read_text("utf-8"))
    assert schema_errors(request_schema, request) == []
    request["scenarios"][1]["lead_time_min"]["unit"] = "h"
    assert schema_errors(request_schema, request)


@pytest.mark.parametrize(
    ("path", "change"),
    [
        (("damming", "probability"), {"best": None, "high": 7.0}),
        (("damming", "probability"), {"best": None, "low": -0.1}),
        (("source_volume_m3",), {"best": None, "low": -5.0}),
        (("runout_km",), {"best": None, "low": -9.0}),
    ],
)
def test_an_impossible_bound_is_refused_by_the_model_and_the_schema(
    repo_root: Path, path: tuple[str, ...], change: dict[str, Any]
) -> None:
    payload = check_forecast().model_dump(mode="json")
    field = payload
    for key in path:
        field = field[key]
    field.update(change)
    with pytest.raises(ValidationError):
        CascadeForecast.model_validate(payload)
    assert schema_errors(_forecast_schema(repo_root), payload)


def test_a_rock_fraction_above_one_is_refused(repo_root: Path) -> None:
    path = repo_root / "data" / "events" / "chamoli-2021.json"
    event = json.loads(path.read_text("utf-8"))
    event["rock_fraction"] = {**event["fall_height_m"], "unit": "fraction", "estimates": []}
    event["rock_fraction"].update(low=0.5, best=None, high=1.2)
    with pytest.raises(ValidationError, match="must not be above 1 fraction"):
        MassMovementEvent.model_validate(event)
