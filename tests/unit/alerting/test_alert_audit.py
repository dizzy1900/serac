"""What must always hold for an alert (`docs/ALERT_AUDIT.md`), attacked.

SYNTHETIC: every forecast here is the fictional one of `serac.alerting.example`, edited, or made up
by a seeded generator. Each test of a mend failed before it (ADR-0061).
"""

from __future__ import annotations

import copy
import json
import random
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from serac.adapters.alerting.file_sink import FileAlertSink
from serac.adapters.alerting.http_sink import HttpAlertSink
from serac.alerting.currency import currency_of
from serac.alerting.example import check_forecast
from serac.alerting.generator import (
    DEFAULT_EXPIRES_AFTER,
    MAY_SAY_ACTUAL,
    PASSAGE_MARGIN,
    CapGenerationError,
    ClockDisagreementError,
    UnusableForecastError,
    build_alert,
    build_cancel,
    primary_windows,
)
from serac.alerting.keys import generate_keypair
from serac.alerting.signing import says_what_it_carries, verify_cap_signature
from serac.alerting.texts import RouteText
from serac.cli_alerting import app
from serac.domain.cap import CAPMessage
from serac.domain.detection import DetectionCandidate
from serac.domain.forecast import FORECAST_CONTRACT_VERSION, CascadeForecast
from serac.domain.seismic import Sncl
from serac.ports.clock import VirtualClock
from serac.streaming.cap_stage import CapStage, CapStageError, UnusableForCapError
from serac.validation.cap import CapValidator

XSD = Path(__file__).resolve().parents[3] / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"
VALIDATOR = CapValidator(XSD)
ORIGIN = check_forecast().origin_time_utc
Edit = Callable[[dict[str, Any]], None]


def _range(low: float, high: float, unit: str) -> dict[str, Any]:
    return {"low": low, "high": high, "best": None, "unit": unit, "source_refs": ["made-up"]}


def _forecast(edit: Edit | None = None) -> CascadeForecast:
    payload = check_forecast().model_dump(mode="json")
    if edit is not None:
        edit(payload)
    return CascadeForecast.model_validate(payload)


def _alert(edit: Edit | None = None, *, after_min: float = 5.0, **given: Any) -> CAPMessage:
    sent = ORIGIN + timedelta(minutes=after_min)
    return build_alert(_forecast(edit), sent=sent, validator=VALIDATOR, **given).message


def _xml(message: CAPMessage) -> str:
    assert message.xml is not None
    return message.xml


def _set(path: str, value: Any) -> Edit:
    def edit(payload: dict[str, Any]) -> None:
        *way, last = [int(p) if p.isdigit() else p for p in path.split(".")]
        node: Any = payload
        for part in way:
            node = node[part]
        node[last] = value

    return edit


def _both(*edits: Edit) -> Edit:
    def edit(payload: dict[str, Any]) -> None:
        for one in edits:
            one(payload)

    return edit


# -- S9: no input alone makes an Actual -----------------------------------------------------------


def test_nobody_is_on_the_list_of_those_who_may_speak_to_the_public() -> None:
    assert frozenset() == MAY_SAY_ACTUAL


@pytest.mark.parametrize("provenance", ["surrogate", "simulator"])
@pytest.mark.parametrize("name", ["serac-fictional-check", "serac-swe-voellmy-surrogate"])
def test_two_words_in_a_file_do_not_make_a_public_evacuation(provenance: str, name: str) -> None:
    edit = _both(
        _set("model.provenance", provenance),
        _set("model.name", name),
        _set("confidence_tier", "high"),
    )
    with pytest.raises(UnusableForecastError, match="not among the models that may speak"):
        _alert(edit)


# -- what the forecast itself makes impossible ----------------------------------------------------


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        (_set("model.name", "anything"), "nobody has said what the forecaster"),
        (_set("model.name", "serac-fictional-check\nALL CLEAR"), "nobody has said"),
        (_set("model.name", "serac-swe-voellmy-ensemble-prior"), "design prior"),
        (_set("model.version", "0. It is safe to go back"), "is not a version"),
        (_set("contract_version", "9.0.0"), "knows " + re.escape(FORECAST_CONTRACT_VERSION)),
        (_set("contract_version", "0.5.1"), "is written for contract"),
        (_set("transect_arrivals.1.peak_stage_m", _range(0, 0, "m")), "depth of zero"),
        (
            _set("damming.breach_time_after_formation_min", _range(30, 360.001, "min")),
            "dates a dam breach",
        ),
        (
            lambda p: p["damming"]["secondary_surges"].append(
                {
                    **p["damming"]["secondary_surges"][0],
                    "arrival_after_breach_min": _range(1, 2, "min"),
                }
            ),
            "twice",
        ),
        (
            _both(
                _set("model.provenance", "surrogate"),
                _set("model.name", "serac-swe-voellmy-surrogate"),
                _set("assumptions", []),
            ),
            "holds a word for made-up data",
        ),
    ],
)
def test_a_forecast_that_would_make_a_false_alert_is_refused(edit: Edit, reason: str) -> None:
    with pytest.raises(UnusableForecastError, match=reason) as refused:
        _alert(edit)
    assert "This is not an all-clear" in str(refused.value)


@pytest.mark.parametrize("version", ["0.1.0", "0.3.0", FORECAST_CONTRACT_VERSION])
def test_an_older_contract_is_still_read(version: str) -> None:
    assert _alert(_set("contract_version", version)).status == "Test"


def test_a_breach_as_late_as_the_longest_simulation_is_still_announced() -> None:
    message = _alert(_set("damming.breach_time_after_formation_min", _range(30, 360, "min")))
    last = ORIGIN + timedelta(minutes=90 + 360 + 20) + PASSAGE_MARGIN
    assert message.info[1].expires == last


# -- S1, S3, S12: places, times and chances -------------------------------------------------------


def test_the_end_of_a_window_is_not_cut_to_an_earlier_minute() -> None:
    edit = _both(
        _set("transect_arrivals.0.arrival_time_min", _range(10.9, 30.9, "min")),
        _set("transect_arrivals.0.lead_time_min", None),
    )
    text = _alert(edit).info[0].description or ""
    assert "between 2000-01-01 00:10 UTC and 2000-01-01 00:31 UTC" in text


@pytest.mark.parametrize(
    ("low", "high", "shown"), [(0.001, 0.004, "0.00-0.01 m"), (1.1, 1.1, "1.10-1.10 m")]
)
def test_a_depth_is_never_shown_narrower_than_it_is(low: float, high: float, shown: str) -> None:
    text = _alert(_set("transect_arrivals.0.peak_stage_m", _range(low, high, "m"))).info[0]
    assert f"peak stage {shown}" in (text.description or "")


def test_a_chance_just_under_one_is_not_shown_as_one() -> None:
    message = _alert(_set("damming.probability", _range(0.5, 0.9999999, "probability")))
    assert "dam probability 0.5-just under 1;" in (message.info[1].headline or "")


def test_a_place_whose_surge_window_is_over_is_still_named() -> None:
    def edit(payload: dict[str, Any]) -> None:
        near = payload["damming"]["secondary_surges"][0]
        far = {
            **near,
            "transect_id": "far-place",
            "arrival_after_breach_min": _range(5, 200, "min"),
        }
        payload["damming"]["breach_time_after_formation_min"] = _range(0, 1, "min")
        payload["damming"]["secondary_surges"] = [near, far]

    (surge,) = _alert(edit, after_min=200).info
    assert "far-place: surge possible" in (surge.description or "")
    assert (
        "fictional-transect-b: modelled surge window closed 2000-01-01 01:51 UTC; NOT an all-clear"
        in (surge.description or "")
    )


# -- S10: the right earlier message ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("earlier", "later", "reason"),
    [
        (None, _set("aoi_id", "another-valley"), "is about fictional-check-aoi"),
        (_set("event_id", "one"), _set("event_id", "two"), "about the event one"),
        (_set("issued_utc", "2000-01-01T00:04:00Z"), None, "older forecast does not replace"),
    ],
)
def test_an_update_of_another_warning_is_refused(
    earlier: Edit | None, later: Edit | None, reason: str
) -> None:
    first = _xml(_alert(earlier))
    with pytest.raises(CapGenerationError, match=reason):
        _alert(later, after_min=6, supersedes=[first])


def test_an_update_is_refused_twice_over_and_across_a_replay() -> None:
    first = _xml(_alert())
    with pytest.raises(CapGenerationError, match="given twice"):
        _alert(after_min=6, supersedes=[first, first])
    with pytest.raises(CapGenerationError, match="both live or both from a replay"):
        _alert(after_min=6, supersedes=[first], replay_run_id="a-run")
    replayed = _xml(_alert(replay_run_id="a-run"))
    with pytest.raises(CapGenerationError, match="both live or both from a replay"):
        _alert(after_min=6, supersedes=[replayed])
    assert _alert(after_min=6, supersedes=[first]).msg_type == "Update"


def test_a_detection_message_is_replaced_only_by_the_forecast_that_names_it() -> None:
    first = _detected(None)
    named = _set("detection_id", "made-up-detection")
    with pytest.raises(CapGenerationError, match="no named valley"):
        _alert(supersedes=[first], after_min=6)
    assert _alert(named, supersedes=[first], after_min=6).msg_type == "Update"


def test_two_alerts_out_of_order_do_not_replace_each_other() -> None:
    later = _xml(_alert(after_min=8))
    with pytest.raises(CapGenerationError, match="was sent after this message"):
        _alert(after_min=6, supersedes=[later])
    with pytest.raises(ClockDisagreementError):
        _alert(after_min=-1)


# -- S4, S11: what goes out is what is said -------------------------------------------------------


class _Posts:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def post(self, *_: Any, data: bytes, **__: Any) -> Any:
        self.sent.append(data)
        return type("Answer", (), {"status_code": 200})()


def _freshened(message: CAPMessage, now: datetime) -> CAPMessage:
    infos = [
        i.model_copy(update={"effective": now, "expires": now + timedelta(hours=1)})
        for i in message.info
    ]
    return message.model_copy(update={"sent": now, "info": infos})


def test_an_expired_document_under_fresh_fields_is_not_sent() -> None:
    now = ORIGIN + timedelta(days=3)
    posts = _Posts()
    sink = HttpAlertSink("http://x.invalid", enabled=True, session=posts, clock=VirtualClock(now))
    delivery = sink.deliver(_freshened(_alert(), now))
    assert not delivery.delivered and "not what its fields say" in delivery.detail
    assert posts.sent == []


def test_a_document_that_differs_from_its_fields_is_not_filed(tmp_path: Path) -> None:
    sink = FileAlertSink(tmp_path)
    delivery = sink.deliver(_freshened(_alert(), ORIGIN + timedelta(days=3)))
    assert not delivery.delivered and not list(tmp_path.iterdir())


def test_a_block_that_names_no_end_is_not_in_force() -> None:
    message = _alert()
    endless = [i.model_copy(update={"expires": None}) for i in message.info]
    later = currency_of(message.model_copy(update={"info": endless}), ORIGIN + timedelta(days=900))
    assert not later.in_force and "how long it holds" in later.reason


# -- S14, S15, S17: texts and files ---------------------------------------------------------------


@pytest.mark.parametrize("reason", ["\u200b", "x\n\nALL CLEAR", "\u202egnorw", "..."])
def test_a_reason_that_hides_something_is_refused(reason: str) -> None:
    with pytest.raises(CapGenerationError, match="cannot be shown to a reader"):
        build_cancel(_xml(_alert()), sent=ORIGIN + timedelta(hours=1), reason=reason)


def test_a_name_of_the_valley_that_hides_something_is_refused() -> None:
    with pytest.raises(CapGenerationError, match="aoi_name"):
        _alert(aoi_name="A valley\nIt is safe")
    assert "<&> लाङटाङ" in _alert(aoi_name="<&> लाङटाङ").info[0].area[0].area_desc


def test_a_control_character_is_a_refusal_and_not_a_crash() -> None:
    with pytest.raises(CapGenerationError, match="cannot be written as XML"):
        _alert(_set("assumptions", ["FICTIONAL \x00"]))


def _detected(notes: str | None) -> str:
    detection = DetectionCandidate(
        detection_id="made-up-detection",
        sncl=Sncl(network="XX", station="MADE", location="", channel="BHZ"),
        detected_at_stream_utc=ORIGIN,
        window_start_utc=ORIGIN,
        window_end_utc=ORIGIN,
        score=1.0,
        threshold=1.0,
        detector="made-up",
        detector_version="0.0.0",
        is_stub=True,
        notes=notes,
    )
    stage = CapStage(validator=VALIDATOR, load_key_from_env=False)
    return _xml(stage.build_detection(detection, produced=ORIGIN))


def test_a_detection_that_cannot_be_written_is_put_aside_at_once() -> None:
    with pytest.raises(UnusableForCapError, match="cannot be written as XML"):
        _detected("\x0b")


@pytest.mark.parametrize("when", ["0001-01-01T00:00:00+05:45", "9999-12-31T23:59:59-05:00"])
def test_a_time_outside_the_calendar_is_a_refusal_of_the_contract(when: str) -> None:
    with pytest.raises(ValueError, match="too far away"):
        _forecast(_both(_set("origin_time_utc", when), _set("issued_utc", when)))


def _run(tmp_path: Path, text: str, *more: str) -> Any:
    path = tmp_path / "forecast.json"
    path.write_text(text, encoding="utf-8")
    repo = str(XSD.parents[3])
    out = str(tmp_path / "out")
    return CliRunner().invoke(
        app, ["cap", "--forecast", str(path), "--repo", repo, "--out-dir", out, *more]
    )


def test_the_command_refuses_aloud_and_says_what_still_stands(tmp_path: Path) -> None:
    earlier = tmp_path / "earlier.xml"
    earlier.write_text(_xml(_alert()), encoding="utf-8")
    text = _forecast(_set("model.name", "anything")).model_dump_json()
    result = _run(tmp_path, text, "--supersedes", str(earlier))
    assert result.exit_code == 2
    assert "nobody has said" in result.stderr and "NOT REPLACED" in result.stderr
    # A refusal that comes later, of the message to replace, says it too.
    valley = _forecast(_set("aoi_id", "another-valley")).model_dump_json()
    result = _run(tmp_path, valley, "--supersedes", str(earlier))
    assert result.exit_code == 2 and "NOT REPLACED" in result.stderr
    assert not (tmp_path / "out").exists()


def test_a_file_that_gives_one_key_twice_is_refused(tmp_path: Path) -> None:
    text = _forecast().model_dump_json()
    doubled = text.replace('"aoi_id":', '"aoi_id":"another-valley","aoi_id":', 1)
    assert json.loads(doubled) == json.loads(text)
    result = _run(tmp_path, doubled)
    assert result.exit_code == 2 and "given twice" in result.output


# -- every sentence at once, on made-up forecasts -------------------------------------------------

_WINDOW = re.compile(r"  (\S+): flow front arrives between (.+?) UTC and (.+?) UTC ")
_LABELLED = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+\+00:00|\b\d{1,2}:\d\d:\d\d(\.\d+)?\b")
"""An instant that carries its zone, and a length of time."""
_CLOCK = re.compile(r"\b\d\d:\d\d\b(?! UTC)")


def _made_up(rng: random.Random) -> CascadeForecast:
    """A valid forecast from the seed: 0 to 5 places, odd fractions, dams, missing depths."""
    payload = check_forecast().model_dump(mode="json")
    payload["model"]["provenance"] = rng.choice(["stub", "surrogate"])
    if payload["model"]["provenance"] != "stub":
        payload["confidence_tier"] = rng.choice(["unqualified", "low", "medium"])
    template = payload["transect_arrivals"][0]
    arrivals = []
    for number in range(rng.randrange(6)):
        low, high = sorted(rng.choice([0.0, 360.0, rng.uniform(0, 360)]) for _ in range(2))
        depth = sorted(rng.choice([1e-9, 0.5, 2.0, 5.0, rng.uniform(0, 9)]) for _ in range(2))
        arrivals.append(
            {
                **template,
                "transect_id": f"made-up-{number}",
                "arrival_time_min": _range(low, high, "min"),
                "peak_stage_m": rng.choice([None, _range(depth[0], depth[1], "m")]),
                "lead_time_min": None,
            }
        )
    payload["transect_arrivals"] = arrivals
    surge = payload["damming"]["secondary_surges"][0]
    chance = sorted(rng.choice([0.0, 1e-12, 0.01, 1.0, rng.random()]) for _ in range(2))
    breach = sorted(rng.uniform(0, 360) for _ in range(2))
    payload["damming"]["probability"] = _range(chance[0], chance[1], "probability")
    payload["damming"]["breach_time_after_formation_min"] = rng.choice(
        [None, _range(breach[0], breach[1], "min")]
    )
    payload["damming"]["secondary_surges"] = [
        {**surge, "transect_id": f"surge-{n}"} for n in range(rng.randrange(3))
    ]
    return CascadeForecast.model_validate(payload)


@pytest.mark.parametrize("seed", range(4))
def test_no_made_up_forecast_breaks_a_sentence(seed: int) -> None:
    rng = random.Random(seed)
    key = generate_keypair()
    for _ in range(40):
        forecast = _made_up(rng)
        sent = ORIGIN + timedelta(minutes=rng.choice([0.0, 91.0, rng.uniform(0, 1500)]))
        message = build_alert(forecast, sent=sent, validator=VALIDATOR, private_key=key).message
        said = "\n".join(f"{i.headline}\n{i.description}\n{i.instruction}" for i in message.info)
        assert message.status in ("Test", "Exercise")
        assert "AllClear" not in {r for i in message.info for r in i.response_type}
        for phrase in re.findall(r".{0,40}\bsafe\b", said):
            assert "not a statement that" in phrase
        assert not _CLOCK.findall(_LABELLED.sub("", said))  # a time of day without its zone

        windows = {w.transect_id: w for w in primary_windows(forecast)}
        flow_over = message.info[0].event != "High-mountain rock-ice avalanche cascade forecast"
        shown = {m[0]: m for m in _WINDOW.findall(said)}
        assert flow_over or set(shown) == set(windows)
        for place, begins, ends in shown.values():
            first, last = (
                datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=UTC) for t in (begins, ends)
            )
            assert first <= windows[place].start and windows[place].end <= last

        latest = sent + DEFAULT_EXPIRES_AFTER
        ends_at = [w.end for w in windows.values()]
        damming = forecast.damming
        assert damming is not None
        breach = damming.breach_time_after_formation_min
        if ends_at and breach is not None:
            wait = [breach.high + s.arrival_after_breach_min.high for s in damming.secondary_surges]
            ends_at += [max(ends_at) + timedelta(minutes=m) for m in wait]
        for info in message.info:
            assert info.expires is not None
            assert sent < info.expires <= max([latest, *(e + PASSAGE_MARGIN for e in ends_at)])

        xml = _xml(message)
        assert says_what_it_carries(message)
        assert verify_cap_signature(xml, key.public_key()).valid
        at = rng.choice([m.start() for m in re.finditer(r"[a-z](?=[a-z ]*</)", xml)])
        forged = xml[:at] + ("x" if xml[at] != "x" else "y") + xml[at + 1 :]
        assert not verify_cap_signature(forged, key.public_key()).valid

        turned = forecast.model_dump(mode="json")
        rng.shuffle(turned["transect_arrivals"])
        other = build_alert(
            CascadeForecast.model_validate(copy.deepcopy(turned)), sent=sent, validator=VALIDATOR
        ).message
        assert [
            (i.urgency, i.severity, i.onset, i.expires, i.response_type) for i in other.info
        ] == [(i.urgency, i.severity, i.onset, i.expires, i.response_type) for i in message.info]


# --- what the second agent found (`docs/ALERT_AUDIT.md`) ------------------------------------------


def _detection(when: datetime) -> DetectionCandidate:
    return DetectionCandidate(
        detection_id="made-up-detection",
        sncl=Sncl(network="XX", station="MADE", location="", channel="BHZ"),
        detected_at_stream_utc=when,
        window_start_utc=when,
        window_end_utc=when,
        score=1.0,
        threshold=1.0,
        detector="made-up",
        detector_version="0.0.0",
        is_stub=True,
    )


def _stage() -> CapStage:
    return CapStage(validator=VALIDATOR, load_key_from_env=False, clock=VirtualClock(ORIGIN))


def _said(forecast: CascadeForecast, minutes: float) -> str:
    message = build_alert(
        forecast, sent=ORIGIN + timedelta(minutes=minutes), validator=VALIDATOR
    ).message
    return "\n".join(f"{i.headline}\n{i.description}" for i in message.info)


@pytest.mark.parametrize("first", [None, "a-run"])
@pytest.mark.parametrize("second", [None, "a-run"])
def test_a_replay_does_not_take_a_live_detection_away(
    first: str | None, second: str | None
) -> None:
    earlier = _stage().build_detection(_detection(ORIGIN), produced=ORIGIN, replay_run_id=first)
    forecast = _forecast(lambda d: d.update(detection_id="made-up-detection"))

    def build() -> CAPMessage:
        return build_alert(
            forecast,
            sent=ORIGIN + timedelta(minutes=6),
            validator=VALIDATOR,
            supersedes=[_xml(earlier)],
            replay_run_id=second,
        ).message

    if first == second:
        assert build().msg_type == "Update"
    else:
        with pytest.raises(CapGenerationError, match="not both live or both from a replay"):
            build()


def test_a_detection_from_the_future_makes_no_alert() -> None:
    stage = _stage()
    stage.build_detection(_detection(ORIGIN + timedelta(minutes=1)), produced=ORIGIN)
    with pytest.raises(CapStageError, match="one of the two clocks is wrong"):
        stage.build_detection(_detection(ORIGIN + timedelta(minutes=3)), produced=ORIGIN)


def test_two_surges_at_one_place_are_told_apart() -> None:
    def twice(d: dict[str, Any]) -> None:
        surge = d["damming"]["secondary_surges"][0]
        other = {**copy.deepcopy(surge), "origin_chainage_km": 7.5}
        other["arrival_after_breach_min"].update(low=100, best=None, high=300)
        d["damming"]["secondary_surges"] = [surge, other]

    said = _said(_forecast(twice), 0)
    assert "fictional-transect-b (surge that starts at km 7.5): surge possible" in said
    assert "fictional-transect-b: surge possible" not in said
    assert "fictional-transect-b, fictional-transect-b" not in said


def test_the_headline_does_not_follow_the_order_of_places() -> None:
    def level(d: dict[str, Any]) -> None:
        d["damming"] = None
        d["transect_arrivals"][1]["arrival_time_min"].update(low=10, best=None, high=90)
        d["transect_arrivals"][1]["lead_time_min"] = None

    def turned(d: dict[str, Any]) -> None:
        level(d)
        d["transect_arrivals"].reverse()

    first, second = (_said(_forecast(edit), 0).splitlines()[0] for edit in (level, turned))
    assert first == second


def test_a_machine_does_not_read_a_certainty_either() -> None:
    forecast = _forecast(
        lambda d: d["damming"]["probability"].update(low=0.99999996, best=None, high=0.99999999)
    )
    message = build_alert(forecast, sent=ORIGIN, validator=VALIDATOR).message
    (value,) = {
        p.value for i in message.info for p in i.parameter if "damming_prob" in p.value_name
    }
    assert value.startswith("low=0.99999996 best=null high=0.99999999 ")


@pytest.mark.parametrize(
    ("edit", "minutes", "place"),
    [
        (
            lambda d: d["damming"]["probability"].update(low=0, best=None, high=0.001),
            0,
            "only-here",
        ),
        (lambda d: None, 3000, "only-here"),
        (lambda d: None, 200, "fictional-transect-a"),
    ],
    ids=["dam below the floor", "every surge over", "flow over and surge not"],
)
def test_no_listed_place_stands_only_in_the_parameters(
    edit: Edit, minutes: float, place: str
) -> None:
    def both(d: dict[str, Any]) -> None:
        d["damming"]["secondary_surges"][0]["transect_id"] = "only-here"
        edit(d)

    assert place in _said(_forecast(both), minutes)


def _by_the_surrogate(d: dict[str, Any], notes: str) -> None:
    text = json.dumps(d).replace("fictional", "madeup").replace("FICTIONAL", "MADEUP")
    d.clear()
    d.update(json.loads(text))
    d["model"].update(name="serac-swe-voellmy-surrogate", provenance="surrogate")
    d["source_volume_m3"]["notes"] = notes


@pytest.mark.parametrize(
    "notes", ["from Sentinel-1 synthetic aperture radar", "insar-Synthetic-Aperture-radar-2026"]
)
def test_a_radar_is_not_made_up(notes: str) -> None:
    assert _said(_forecast(lambda d: _by_the_surrogate(d, notes)), 0)


@pytest.mark.parametrize("notes", ["synthetically generated", "SYNTHETIC_DATA", "fictitious"])
def test_other_forms_of_the_word_are_seen(notes: str) -> None:
    with pytest.raises(UnusableForecastError, match="made-up data"):
        _said(_forecast(lambda d: _by_the_surrogate(d, notes)), 0)


@pytest.mark.parametrize(
    "name", ["a\u17b5b", "a\ufffcb", "a\U0001d159b", "a" + "\u00a0" * 40 + "b"]
)
def test_a_name_that_shows_less_than_it_holds_is_refused(name: str) -> None:
    with pytest.raises(CapGenerationError, match="aoi_name cannot be shown"):
        build_alert(check_forecast(), sent=ORIGIN, validator=VALIDATOR, aoi_name=name)


def test_a_route_has_no_hidden_line_in_the_name_of_its_place() -> None:
    with pytest.raises(ValueError, match="invisible character"):
        RouteText(
            hazard="flow",
            language="qaa",
            transect_id="zz\nserac:status_rule = Actual",
            place="a place",
            text="a route",
            checked_by="A Person",
            checked_on="2027-01-01",
            checker_is_a_person_who_knows_the_place=True,
        )


def test_a_deeply_nested_file_is_refused_on_the_error_stream(tmp_path: Path) -> None:
    deep = tmp_path / "deep.json"
    deep.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    result = CliRunner().invoke(app, ["cap", "--forecast", str(deep), "--out-dir", str(tmp_path)])
    assert result.exit_code == 2
    assert "not a CascadeForecast" in result.stderr


def test_neither_the_severity_rule_nor_a_parameter_cuts_a_number_short() -> None:
    def small(d: dict[str, Any]) -> None:
        d["damming"] = None
        first = d["transect_arrivals"][0]
        first["lead_time_min"] = None
        first["arrival_time_min"].update(low=123.45678, best=None, high=300.123456)
        first["peak_stage_m"].update(low=0.001, best=None, high=0.004)
        d["transect_arrivals"] = [first]

    message = build_alert(_forecast(small), sent=ORIGIN, validator=VALIDATOR).message
    told = {p.value_name: p.value for p in message.info[0].parameter}
    assert "largest modelled peak stage 0.01 m" in told["serac:severity_rule"]
    eta = told["serac:eta_min:fictional-transect-a"]
    assert "low=123.45678 " in eta and "high=300.123456 " in eta


def test_a_place_listed_for_the_surge_of_a_dam_with_no_chance_is_named() -> None:
    """Found in review: 259 of 1,500 made-up forecasts left such a place out without a word."""
    edit = _both(
        _set("damming.probability.low", 0.0),
        _set("damming.probability.best", 0.0),
        _set("damming.probability.high", 0.0),
        _set("damming.secondary_surges.0.transect_id", "only-for-the-surge"),
    )
    text = _alert(edit).info[0].description or ""
    assert "Places it lists for such a surge: only-for-the-surge. NOT an all-clear." in text
