"""No alert and no loss comes out of a forecast that gives only shares of simulations.

ADR-0019, decision 10. SYNTHETIC: the forecasts come from the made-up library of
`runout_synthetic.py`. Each road into an alert is tried, and each mark of such a forecast alone.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import requests
from pydantic import BaseModel
from tests.unit.models.runout_synthetic import IDS, library
from typer.testing import CliRunner

from serac.adapters.bus.in_memory import InMemoryBus
from serac.alerting.example import check_forecast, check_request
from serac.alerting.generator import ChanceOnlyForecastError, build_alert
from serac.cascade.compute import ChanceOnlyLossError, compute_avoided_loss
from serac.cli_alerting import app as alerting_app
from serac.cli_cascade import app as cascade_app
from serac.domain import codec, topics
from serac.domain.chance_only import SENTENCES, why_chance_only
from serac.domain.envelope import Envelope
from serac.domain.forecast import FORECAST_CONTRACT_VERSION, CascadeForecast, ConfidenceTier
from serac.models.runout.assumptions import DAMMING_NO_GEOMETRY, PHYSICS_ASSUMPTIONS
from serac.models.runout.ensemble_forecast import ArrivalObservation, EnsembleForecaster
from serac.models.runout.params import SOLVER_VERSION, not_ravaflow
from serac.ports.bus import Received
from serac.ports.clock import VirtualClock
from serac.streaming.cap_stage import CapStage
from serac.streaming.cap_stub import CapStub
from serac.streaming.stage import Stage, StageRunner, UnusableMessageError

NOW = datetime.now(tz=UTC).replace(microsecond=0)
ORIGIN = NOW - timedelta(minutes=5)
FIELDS = ("transect_reach", "volume_classes")
runner = CliRunner()


def _v2(**known: Any) -> dict[str, Any]:
    forecast = EnsembleForecaster(library(640)).predict(
        forecast_id="synthetic-test", origin_time_utc=ORIGIN, issued_utc=ORIGIN, **known
    )
    message: dict[str, Any] = json.loads(forecast.model_dump_json())
    return message


@pytest.fixture(scope="module")
def v2() -> dict[str, Any]:
    return _v2()


def _old() -> dict[str, Any]:
    message: dict[str, Any] = json.loads(check_forecast(origin_time_utc=ORIGIN).model_dump_json())
    return message


# -- what somebody may do to the file on its way ---------------------------------------------------


def _as_made(m: dict[str, Any]) -> None:
    pass


def _keys_out(m: dict[str, Any]) -> None:
    for name in FIELDS:
        m.pop(name, None)


def _classes_out(m: dict[str, Any]) -> None:
    del m["volume_classes"]


def _renamed(m: dict[str, Any]) -> None:
    m["model"] = {"name": "my-model", "version": "1", "provenance": "simulator"}


def _renamed_and_keys_out(m: dict[str, Any]) -> None:
    _keys_out(m)
    _renamed(m)


def _older_contract(m: dict[str, Any]) -> None:
    _keys_out(m)
    m["contract_version"] = "0.3.0"


def _older_contract_with_the_keys(m: dict[str, Any]) -> None:
    m["contract_version"] = "0.3.0"


def _made_actual(m: dict[str, Any]) -> None:
    """High confidence and a footprint: the road to a public `Actual`."""
    _renamed_and_keys_out(m)
    m["confidence_tier"] = "high"
    m["footprint"] = _old()["footprint"]


EDITS = [
    _as_made,
    _keys_out,
    _classes_out,
    _renamed,
    _renamed_and_keys_out,
    _older_contract,
    _older_contract_with_the_keys,
    _made_actual,
]


def _edited(message: dict[str, Any], edit: Callable[[dict[str, Any]], None]) -> CascadeForecast:
    copy = json.loads(json.dumps(message))
    edit(copy)
    return CascadeForecast.model_validate(copy)


def _without(node: Any, names: bool, notes: bool) -> None:
    """Take the source, the notes or both off every range."""
    if isinstance(node, dict):
        if "source_refs" in node:
            node |= {"source_refs": ["made-up"]} if names else {}
            node |= {"notes": None} if notes else {}
        for value in node.values():
            _without(value, names, notes)
    elif isinstance(node, list):
        for value in node:
            _without(value, names, notes)


# -- recognising one -------------------------------------------------------------------------------


@pytest.mark.parametrize("edit", EDITS)
def test_an_edited_file_is_still_known_for_what_it_is(
    v2: dict[str, Any], edit: Callable[[dict[str, Any]], None]
) -> None:
    assert why_chance_only(_edited(v2, edit))


def _bare(m: dict[str, Any]) -> None:
    """Every mark gone: nothing is left but numbers."""
    _renamed_and_keys_out(m)
    _without(m, names=True, notes=True)
    m["assumptions"] = []


def test_each_mark_is_enough_alone(v2: dict[str, Any]) -> None:
    bare = json.loads(json.dumps(v2))
    _bare(bare)
    found = why_chance_only(CascadeForecast.model_validate(bare))
    assert found == [], "if this is known too, the limit in the module's text is out of date"
    unnamed = json.loads(json.dumps(v2))
    _without(unnamed, names=True, notes=False)
    alone = [
        {"transect_reach": bare_reach(v2)},
        {"model": v2["model"]},
        {"model": {**bare["model"], "name": " Serac SWE-Voellmy_Ensemble v2"}},
        {"runout_km": v2["runout_km"] | {"notes": None}},
        {"assumptions": v2["assumptions"]},
        {"source_volume_m3": unnamed["source_volume_m3"]},
        {"runout_km": unnamed["runout_km"]},
        {"transect_arrivals": unnamed["transect_arrivals"]},
    ]
    for change in alone:
        assert len(why_chance_only(CascadeForecast.model_validate(bare | change))) == 1, change


NAMES = [
    "acme/serac-swe-voellmy-ensemble",
    "seracSweVoellmyEnsemble",
    "\uff33\uff45rac-swe-voellmy-ensemble",
    "serac-swe-voellmy-ensemble-prior-v1",
]


@pytest.mark.parametrize("name", NAMES)
def test_a_name_with_something_around_it_is_still_the_name(v2: dict[str, Any], name: str) -> None:
    bare = json.loads(json.dumps(v2))
    _bare(bare)
    assert why_chance_only(
        CascadeForecast.model_validate(bare | {"model": v2["model"] | {"name": name}})
    )


def _forecasts() -> list[dict[str, Any]]:
    """Every kind of sentence the forecaster has."""

    class Valley:
        def bank_relief_at(self, chainage_m: Any) -> Any:
            return 0.0 * chainage_m + 20.0

    seen = [ArrivalObservation(IDS[-1], 600.0, 9000.0)]
    return [
        _v2(valley=Valley()),
        _v2(observations=seen),
        *(
            json.loads(
                EnsembleForecaster(lib)
                .predict(forecast_id="synthetic-test", origin_time_utc=ORIGIN, issued_utc=ORIGIN)
                .model_dump_json()
            )
            for lib in (
                library(12),
                library(40, failed=tuple(range(0, 40, 3))),
                library(40, with_grid=False, with_bed=False),
            )
        ),
    ]


def test_each_sentence_on_the_list_is_one_that_the_forecaster_writes() -> None:
    """And each that it writes is a mark alone, but for those it shares with older forecasts."""
    forecasts = _forecasts()
    texts = " ".join(
        " ".join(json.dumps(m, ensure_ascii=False).casefold().split()) for m in forecasts
    )
    assert [s for s in SENTENCES if s not in texts] == []
    bare = json.loads(json.dumps(forecasts[0]))
    _bare(bare)
    unknown = {
        said
        for m in forecasts
        for said in m["assumptions"]
        if not why_chance_only(CascadeForecast.model_validate(bare | {"assumptions": [said]}))
    }
    shared = (*PHYSICS_ASSUMPTIONS, DAMMING_NO_GEOMETRY, not_ravaflow(SOLVER_VERSION))
    other = unknown - set(shared)
    assert all(said.startswith(("No forecast is given for",)) for said in other), other


def bare_reach(v2: dict[str, Any]) -> list[dict[str, Any]]:
    rows = json.loads(json.dumps(v2["transect_reach"]))
    _without(rows, names=True, notes=True)
    return list(rows)


def test_a_field_that_is_there_and_empty_is_a_mark() -> None:
    assert why_chance_only(CascadeForecast.model_validate(_old() | {"transect_reach": None}))
    assert why_chance_only(CascadeForecast.model_validate(_old() | {"volume_classes": None}))


@pytest.mark.parametrize(
    "known",
    [
        {"volume_m3": (3.0e7, 1.1e8)},
        {"observations": [ArrivalObservation("rasuwagadhi-gyirong", 600.0, 1200.0)]},
    ],
)
def test_forecasts_with_something_known_are_refused_too(known: dict[str, Any]) -> None:
    with pytest.raises(ChanceOnlyForecastError):
        build_alert(_edited(_v2(**known), _renamed_and_keys_out), sent=NOW)


def test_few_runs_or_failed_ones_do_not_hide_it() -> None:
    """Their ranges are described in other words."""
    for lib in (library(12), library(40, failed=tuple(range(0, 40, 3)))):
        message = json.loads(
            EnsembleForecaster(lib)
            .predict(forecast_id="synthetic-test", origin_time_utc=ORIGIN, issued_utc=ORIGIN)
            .model_dump_json()
        )
        _without(message, names=True, notes=False)
        for name in ("runout_km", "transect_arrivals"):
            bare = json.loads(json.dumps(message))
            _bare(bare)
            assert why_chance_only(CascadeForecast.model_validate(bare | {name: message[name]}))


def test_older_forecasts_are_not_taken_for_one(repo_root: Path) -> None:
    from serac.cascade.underwriting import underwriting_table
    from serac.validation.underwriting import example_request

    for forecast in (
        check_forecast(),
        example_request().forecast,
        underwriting_table(repo_root).forecast,
    ):
        assert why_chance_only(forecast) == []
    assert build_alert(check_forecast(origin_time_utc=ORIGIN), sent=NOW).message.xml


# -- the roads to an alert -------------------------------------------------------------------------


@pytest.mark.parametrize("edit", EDITS)
def test_the_library_call_refuses_and_says_why(
    v2: dict[str, Any], edit: Callable[[dict[str, Any]], None]
) -> None:
    with pytest.raises(ChanceOnlyForecastError) as refused:
        build_alert(_edited(v2, edit), sent=NOW)
    said = str(refused.value)
    assert "no alert was made" in said and "at least one simulation reached" in said
    assert "not an all-clear" in said and "neither confirmed nor withdrawn" in said


def test_it_is_refused_before_anything_that_could_be_retried(v2: dict[str, Any]) -> None:
    """A clock that is behind is worth a retry. This is not."""
    with pytest.raises(ChanceOnlyForecastError):
        build_alert(_edited(v2, _as_made), sent=ORIGIN - timedelta(hours=1))


@pytest.fixture
def posted(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    out: list[Any] = []
    monkeypatch.setattr(requests, "post", lambda *a, **k: out.append((a, k)))
    return out


@pytest.mark.parametrize("edit", EDITS)
@pytest.mark.parametrize("http", [False, True])
def test_the_command_line_writes_and_sends_nothing(
    v2: dict[str, Any],
    edit: Callable[[dict[str, Any]], None],
    http: bool,
    tmp_path: Path,
    repo_root: Path,
    posted: list[Any],
) -> None:
    path, out = tmp_path / "forecast.json", tmp_path / "out"
    path.write_text(_edited(v2, edit).model_dump_json(), encoding="utf-8")
    command = ["cap", "--repo", str(repo_root), "--forecast", str(path), "--out-dir", str(out)]
    if http:
        command += ["--sink", "http", "--endpoint", "https://example.invalid/cap", "--send"]
    result = runner.invoke(alerting_app, command)
    assert result.exit_code == 2, result.output
    assert "no alert was made" in result.stderr and "NOTHING WAS WRITTEN OR SENT" in result.stderr
    assert posted == [] and not out.exists()


def test_an_alert_it_was_to_replace_is_named_as_still_standing(
    v2: dict[str, Any], tmp_path: Path, repo_root: Path
) -> None:
    earlier = tmp_path / "earlier.xml"
    xml = build_alert(check_forecast(origin_time_utc=ORIGIN), sent=NOW).message.xml
    assert xml is not None
    earlier.write_text(xml, encoding="utf-8")
    path, out = tmp_path / "forecast.json", tmp_path / "out"
    path.write_text(json.dumps(v2), encoding="utf-8")
    command = ["cap", "--repo", str(repo_root), "--forecast", str(path), "--out-dir", str(out)]
    result = runner.invoke(alerting_app, [*command, "--supersedes", str(earlier)])
    assert result.exit_code == 2 and not out.exists()
    assert "NOT REPLACED" in result.stderr and "nothing here confirms it" in result.stderr
    assert earlier.read_text(encoding="utf-8") == xml


def test_a_missing_key_does_not_hide_the_reason(
    v2: dict[str, Any], tmp_path: Path, repo_root: Path
) -> None:
    path = tmp_path / "forecast.json"
    path.write_text(json.dumps(v2), encoding="utf-8")
    command = ["cap", "--repo", str(repo_root), "--forecast", str(path), "--sign"]
    result = runner.invoke(
        alerting_app,
        [*command, "--out-dir", str(tmp_path / "out"), "--supersedes", str(tmp_path / "gone.xml")],
    )
    assert result.exit_code == 2 and "no alert was made" in result.stderr
    assert "gone.xml stands as it was sent" in result.stderr


def _envelope(payload: BaseModel, run_id: str | None = None) -> Envelope[BaseModel]:
    return Envelope(
        topic=topics.DETECTIONS,
        schema_name="cascade-forecast",
        schema_version=FORECAST_CONTRACT_VERSION,
        producer="t",
        stream_time_utc=NOW,
        replay_run_id=run_id,
        payload=payload,
    )


@pytest.mark.parametrize("edit", EDITS)
@pytest.mark.parametrize("run_id", [None, "replay-1"])
def test_the_stream_stage_gives_it_up_at_once(
    v2: dict[str, Any], edit: Callable[[dict[str, Any]], None], run_id: str | None
) -> None:
    stage = CapStage(clock=VirtualClock(NOW), load_key_from_env=False)
    envelope = _envelope(_edited(v2, edit), run_id)
    with pytest.raises(UnusableMessageError, match="no alert was made"):
        stage.process(Received(message_id="1-0", topic=topics.DETECTIONS, envelope=envelope))
    with pytest.raises(UnusableMessageError):
        stage.build(_edited(v2, edit))
    assert stage.rendered == 0


def _on_the_bus(monkeypatch: pytest.MonkeyPatch, payload: CascadeForecast) -> InMemoryBus:
    """The bus knows no forecast today. This teaches it one, as a later lane would."""
    spec = codec.SchemaSpec("cascade-forecast", FORECAST_CONTRACT_VERSION, CascadeForecast)
    monkeypatch.setitem(codec.SCHEMA_REGISTRY, spec.name, spec)
    monkeypatch.setitem(codec._MODEL_TO_SPEC, CascadeForecast, spec)
    bus = InMemoryBus()
    bus.ensure_group(topics.DETECTIONS, "cap")
    bus.ensure_group(topics.ALERTS, "reader")
    bus.publish(_envelope(payload))
    return bus


@pytest.mark.parametrize("stub", [False, True])
def test_on_the_live_lane_it_is_dead_lettered_with_the_reason(
    v2: dict[str, Any], monkeypatch: pytest.MonkeyPatch, stub: bool
) -> None:
    bus = _on_the_bus(monkeypatch, _edited(v2, _renamed_and_keys_out))
    clock = VirtualClock(NOW)
    stage: Stage = CapStub(clock=clock) if stub else CapStage(clock=clock, load_key_from_env=False)
    lane = StageRunner(bus, stage, max_deliveries=2)
    rounds = iter(range(50))

    def enough() -> bool:
        clock.advance(10.0)
        return next(rounds) > 20

    lane.run_forever(clock=clock, idle_sleep_s=0.0, block_ms=0, should_stop=enough)
    assert bus.read(topics.ALERTS, "reader", "c0") == []
    (dead,) = bus.dead_letters(topics.DETECTIONS)
    if not stub:
        assert "no alert was made" in dead.reason and "not an all-clear" in dead.reason
        assert "neither confirmed nor withdrawn" in dead.reason, "the reason was cut too early"


def test_a_strict_replay_stops_and_does_not_skip_it(
    v2: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = _on_the_bus(monkeypatch, _edited(v2, _as_made))
    lane = StageRunner(bus, CapStage(clock=VirtualClock(NOW), load_key_from_env=False))
    with pytest.raises(UnusableMessageError, match="no alert was made"):
        lane.step()
    assert bus.read(topics.ALERTS, "reader", "c0") == []


# -- avoided loss ----------------------------------------------------------------------------------


@pytest.mark.parametrize("edit", EDITS)
def test_no_loss_is_counted_from_it(
    v2: dict[str, Any], edit: Callable[[dict[str, Any]], None]
) -> None:
    with pytest.raises(ChanceOnlyLossError, match=r"not known\. It is not zero"):
        compute_avoided_loss(check_request(_edited(v2, edit)), computed_utc=NOW)


def test_the_loss_command_refuses_and_owns_no_older_answer(
    v2: dict[str, Any], tmp_path: Path, repo_root: Path
) -> None:
    request, out = tmp_path / "request.json", tmp_path / "loss.json"
    request.write_text(check_request(_edited(v2, _as_made)).model_dump_json(), encoding="utf-8")
    command = ["avoided-loss", "--repo", str(repo_root), "--request", str(request)]
    result = runner.invoke(cascade_app, [*command, "--out", str(out)])
    assert result.exit_code == 2 and not out.exists(), result.output
    assert "no loss was computed" in result.stderr
    out.write_text("{}", encoding="utf-8")
    result = runner.invoke(cascade_app, [*command, "--out", str(out)])
    assert result.exit_code == 2 and "from an earlier run" in result.stderr
    assert out.read_text(encoding="utf-8") == "{}"


def test_the_confidence_of_a_forecast_does_not_open_the_lock(v2: dict[str, Any]) -> None:
    for tier in ConfidenceTier:
        forecast = _edited(v2, _as_made).model_copy(update={"confidence_tier": tier})
        with pytest.raises(ChanceOnlyForecastError):
            build_alert(forecast, sent=NOW)
