"""`CascadeForecast` 0.4.0 against 0.3.0: who can read whose messages, and what the schema says.

`cascade-forecast-0.3.0.json` is the published schema as it was before the two new fields. Every
forecast here is made up.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from serac.alerting.example import check_forecast, check_request
from serac.domain.avoided_loss import AvoidedLossRequest
from serac.domain.forecast import FORECAST_CONTRACT_VERSION, CascadeForecast

NEW = ("transect_reach", "volume_classes")
PLACES = ("fictional-transect-a", "fictional-transect-b")


def _range(low: float, best: float | None, high: float, unit: str) -> dict[str, Any]:
    return {"low": low, "best": best, "high": high, "unit": unit, "source_refs": ["made-up"]}


def _reach(place: str, arrived: int, failed: int = 0) -> dict[str, Any]:
    high = min(1.0, (arrived + failed) / 100 + 0.05)
    return {
        "transect_id": place,
        "probability": _range(0.0, arrived / 100, high, "probability"),
        "horizon_min": 360.0,
        "runs_used": 100,
        "runs_arrived": arrived,
        "runs_stopped_short": 100 - arrived - failed,
        "runs_still_moving": 0,
        "runs_failed": failed,
    }


def _class(number: int, low: float, high: float) -> dict[str, Any]:
    return {
        "class_number": number,
        "class_count": 2,
        "label": f"class {number} of 2, volume not known",
        "volume_m3": _range(low, None, high, "m3"),
        "used_volume_m3": _range(low, None, high, "m3"),
        "widened": False,
        "runs_used": 100,
        "transect_reach": [_reach(p, 40) for p in PLACES],
        "transect_arrivals": [
            {"transect_id": p, "arrival_time_min": _range(10.0, 20.0, 30.0, "min")} for p in PLACES
        ],
        "shortfalls": [],
    }


def _silent(shortfalls: list[str]) -> dict[str, Any]:
    """A class that gives no numbers."""
    message = {**_class(1, 1.0e6, 2.0e6), "runs_used": 0, "transect_arrivals": []}
    del message["transect_reach"]
    return {**message, "shortfalls": shortfalls}


def _wide(low: float) -> dict[str, Any]:
    wide = {"used_volume_m3": _range(low, None, 2.0e6, "m3"), "widened": True}
    return {**_class(1, 1.0e6, 2.0e6), **wide}


def unused() -> dict[str, Any]:
    """A message of today's serac that uses neither field, as a reader receives it."""
    message: dict[str, Any] = json.loads(check_forecast().model_dump_json())
    message["source_volume_m3"]["best"] = None
    return message


def used() -> dict[str, Any]:
    """The same message with both."""
    message = unused()
    message["transect_reach"] = [_reach(PLACES[0], 60, failed=3), _reach(PLACES[1], 1)]
    message["volume_classes"] = [_class(1, 1.0e6, 2.0e6), _class(2, 2.0e6, 3.0e6)]
    return message


@pytest.fixture(scope="module")
def old() -> Draft202012Validator:
    path = Path(__file__).parent / "cascade-forecast-0.3.0.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    assert schema["properties"]["contract_version"]["default"] == "0.3.0"
    assert not set(NEW) & set(schema["properties"])
    return Draft202012Validator(schema)


@pytest.fixture(scope="module")
def new(repo_root: Path) -> Draft202012Validator:
    path = repo_root / "contracts" / "cascade-forecast.v0.json"
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def test_an_unused_field_leaves_no_key_and_a_reader_of_0_3_0_accepts_the_message(
    old: Draft202012Validator, new: Draft202012Validator
) -> None:
    forecast = CascadeForecast.model_validate(unused())
    assert forecast.contract_version == FORECAST_CONTRACT_VERSION == "0.5.0"
    dumps: list[dict[str, Any]] = [
        json.loads(forecast.model_dump_json()),
        json.loads(forecast.model_dump_json(indent=2, by_alias=True)),
        forecast.model_dump(mode="json"),
    ]
    for message in dumps:
        assert not set(NEW) & set(message)
        assert old.is_valid(message) and new.is_valid(message)
    # an unused key that a caller set to nothing by hand is left out too
    again = CascadeForecast.model_validate({**unused(), "transect_reach": None})
    assert again.model_dump_json() == forecast.model_dump_json()


def test_one_unused_field_is_left_out_beside_one_in_use() -> None:
    message = {**unused(), "transect_reach": used()["transect_reach"]}
    out = json.loads(CascadeForecast.model_validate(message).model_dump_json())
    assert "transect_reach" in out and "volume_classes" not in out


def test_a_request_for_avoided_loss_leaves_the_keys_out_too() -> None:
    request = json.loads(check_request().model_dump_json())
    assert not set(NEW) & set(request["forecast"])
    assert AvoidedLossRequest.model_validate(request).forecast.transect_reach is None


def test_a_message_of_0_3_0_is_read_by_the_new_reader(new: Draft202012Validator) -> None:
    message = {**unused(), "contract_version": "0.3.0"}
    assert new.is_valid(message)
    read = CascadeForecast.model_validate(message)
    assert read.contract_version == "0.3.0"
    assert read.transect_reach is None and read.volume_classes is None


@pytest.mark.parametrize("field", NEW)
def test_a_message_that_uses_a_new_field_is_refused_by_the_old_schema(
    old: Draft202012Validator, new: Draft202012Validator, field: str
) -> None:
    """Loudly, and by name: such a reader has to be updated first (contracts/README.md)."""
    message = {**unused(), "transect_reach": used()["transect_reach"], field: used()[field]}
    assert new.is_valid(message)
    sent = json.loads(CascadeForecast.model_validate(message).model_dump_json())
    [error] = old.iter_errors({**unused(), field: sent[field]})
    assert not old.is_valid(sent)
    assert error.validator == "additionalProperties" and field in error.message


def test_a_used_message_survives_the_wire() -> None:
    forecast = CascadeForecast.model_validate(used())
    assert CascadeForecast.model_validate_json(forecast.model_dump_json()) == forecast


def test_the_schema_says_what_the_fields_mean(new: Draft202012Validator) -> None:
    schema = new.schema
    assert isinstance(schema, dict)
    assert not set(NEW) & set(schema["required"])
    reach, classes = (schema["properties"][name]["description"] for name in NEW)
    assert "share of the simulations" in reach and "not a proven probability" in reach
    assert "the chance is not stated" in reach
    assert "never means that the flow does not arrive" in reach
    assert "No class is called likely" in classes and "Only when no volume is known" in classes
    chance = schema["$defs"]["TransectReach"]["properties"]["probability"]["description"]
    assert "share of the simulations, not a proven probability" in chance
    assert (
        "volume not known" in schema["$defs"]["VolumeClass"]["properties"]["label"]["description"]
    )


def _set(*path: str | int, to: Any) -> Callable[[dict[str, Any]], None]:
    def change(message: dict[str, Any]) -> None:
        inner: Any = message
        for key in path[:-1]:
            inner = inner[key]
        inner[path[-1]] = to

    return change


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (_set("transect_reach", 0, "runs_failed", to=2), "do not add up"),
        (_set("transect_reach", 0, "probability", "best", to=0.61), "is not runs_arrived"),
        (_set("transect_reach", 0, "probability", "best", to=None), "is not runs_arrived"),
        (_set("transect_reach", 0, "probability", "high", to=0.62), "leaves out failed runs"),
        (_set("transect_reach", 1, "transect_id", to=PLACES[0]), "repeated"),
        (_set("transect_reach", 1, to=_reach(PLACES[1], 0)), "where no run arrived"),
        (_set("transect_reach", to=[]), "at least 1 item"),
        (_set("transect_reach", 0, to={**_reach(PLACES[0], 60), "horizon_min": 9.0}), "same runs"),
        (_set("transect_arrivals", to=[]), "runs arrived and no arrival is given"),
        (_set("transect_reach", to=None), "of the whole range is missing"),
        (_set("volume_classes", 0, "transect_arrivals", to=[]), "runs arrived and no arrival"),
        (_set("volume_classes", 0, "transect_reach", 0, to=_reach(PLACES[0], 0)), "no run arrived"),
        (_set("volume_classes", 0, "transect_reach", 1, "transect_id", to=PLACES[0]), "repeated"),
        (
            _set("volume_classes", 0, "transect_arrivals", 1, "transect_id", to=PLACES[0]),
            "repeated",
        ),
        (
            _set("volume_classes", 0, "transect_reach", 0, "horizon_min", to=359.0),
            "other places or",
        ),
        (_set("volume_classes", 0, "transect_reach", to=None), "exactly when it used runs"),
        (_set("volume_classes", 0, to=_silent(shortfalls=[])), "must say why"),
        (_set("volume_classes", 0, "class_number", to=3), "volume not known"),
        (_set("volume_classes", 0, "used_volume_m3", "best", to=1.5e6), "no volume is known"),
        (_set("volume_classes", 0, "used_volume_m3", "low", to=1.1e6), "does not cover"),
        (
            _set("volume_classes", 0, to=_wide(0.5e6)),
            "runs from outside source_volume_m3",
        ),
        (_set("volume_classes", to=[_class(1, 1.0e6, 3.0e6)]), "at least 2 items"),
        (_set("source_volume_m3", "low", to=0.5e6), "do not cover exactly"),
        (_set("volume_classes", 0, "label", to="class 1 of 2"), "volume not known"),
        (_set("volume_classes", 0, "volume_m3", "best", to=1.5e6), "no volume is known"),
        (_set("volume_classes", 0, "used_volume_m3", "high", to=2.5e6), "widened=False"),
        (_set("volume_classes", 0, "widened", to=True), "widened=True"),
        (_set("volume_classes", 0, "runs_used", to=99), "other runs than"),
        (_set("volume_classes", 1, to=_class(2, 2.1e6, 3.0e6)), "a gap or an overlap"),
        (_set("volume_classes", to=[_class(1, 1.0e6, 2.0e6)] * 2), "not all classes in order"),
        (_set("source_volume_m3", "high", to=4.0e6), "do not cover exactly"),
        (_set("source_volume_m3", "best", to=1.5e6), "so it is known"),
    ],
)
def test_a_message_that_contradicts_itself_is_refused(
    change: Callable[[dict[str, Any]], None], said: str
) -> None:
    message = used()
    CascadeForecast.model_validate(message)
    change(message)
    with pytest.raises(ValidationError, match=said):
        CascadeForecast.model_validate(message)


def test_a_share_of_nothing_never_says_impossible() -> None:
    message = {
        **unused(),
        "transect_reach": [_reach(p, 0) for p in PLACES],
        "transect_arrivals": [],
    }
    CascadeForecast.model_validate(message)
    message["transect_reach"][0]["probability"]["high"] = 0.0
    with pytest.raises(ValidationError, match="impossible"):
        CascadeForecast.model_validate(message)


def test_a_class_without_numbers_says_why_and_has_no_key(new: Draft202012Validator) -> None:
    message = used()
    message["volume_classes"][0] = _silent(["made up"])
    sent = json.loads(CascadeForecast.model_validate(message).model_dump_json())
    assert "transect_reach" not in sent["volume_classes"][0] and new.is_valid(sent)
