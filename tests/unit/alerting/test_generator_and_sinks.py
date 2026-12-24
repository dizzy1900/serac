"""The CAP generator's derivation rules, and the two alert sinks.

The rules are the point: a reviewer should be able to read these tests and know what makes a
message `Test` rather than `Actual`, and what makes an `area` appear.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from serac.adapters.alerting.file_sink import INDEX_FILENAME, FileAlertSink, safe_filename
from serac.adapters.alerting.http_sink import NOT_ENABLED_DETAIL, HttpAlertSink
from serac.alerting.example import check_forecast
from serac.alerting.generator import (
    CapGenerationError,
    area_for,
    build_alert,
    delivered_lead_time_min,
    severity_for,
    status_for,
    urgency_for,
)
from serac.domain.cap import CAPInfo
from serac.domain.forecast import CascadeForecast, ConfidenceTier, ModelProvenance
from serac.ports.alert_sink import AlertSinkError
from serac.ports.clock import VirtualClock
from serac.validation.cap import CapValidator


def _xsd() -> Path:
    return Path(__file__).resolve().parents[3] / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd"


@pytest.fixture
def validator() -> CapValidator:
    return CapValidator(_xsd())


@pytest.mark.parametrize(
    ("tier", "expected"),
    [
        (ConfidenceTier.unqualified, "Test"),
        (ConfidenceTier.low, "Exercise"),
        (ConfidenceTier.medium, "Exercise"),
        (ConfidenceTier.high, "Actual"),
    ],
)
def test_status_follows_the_confidence_tier(tier: ConfidenceTier, expected: str) -> None:
    forecast = check_forecast(provenance=ModelProvenance.surrogate, confidence_tier=tier)
    status, rule = status_for(forecast)
    assert status == expected
    assert str(tier) in rule


def test_a_stub_forecast_is_always_test_whatever_the_tier_would_give() -> None:
    """The brief's rule: a test tier must still produce status: Test."""
    forecast = check_forecast(
        provenance=ModelProvenance.stub, confidence_tier=ConfidenceTier.unqualified
    )
    status, rule = status_for(forecast)
    assert status == "Test"
    assert "forces status=Test" in rule


def test_an_actual_message_is_public_and_a_test_message_is_private(
    validator: CapValidator,
) -> None:
    test_build = build_alert(
        check_forecast(), sent=check_forecast().issued_utc, validator=validator
    )
    assert test_build.message.scope == "Private"
    assert test_build.message.addresses == "serac-operators"

    high = check_forecast(provenance=ModelProvenance.simulator, confidence_tier=ConfidenceTier.high)
    actual = build_alert(high, sent=high.issued_utc, validator=validator)
    assert actual.message.status == "Actual"
    assert actual.message.scope == "Public"
    assert actual.message.addresses is None


def test_severity_comes_from_the_largest_peak_stage_and_says_it_is_an_assumption() -> None:
    forecast = check_forecast()
    severity, rule = severity_for(forecast, forecast.origin_time_utc)
    assert severity == "Extreme"  # the check fixture's 95th-percentile stage is 6 m
    assert "ASSUMPTION" in rule


def test_severity_is_unknown_when_no_stage_was_modelled() -> None:
    forecast = check_forecast()
    stripped = forecast.model_copy(
        update={
            "transect_arrivals": [
                a.model_copy(update={"peak_stage_m": None}) for a in forecast.transect_arrivals
            ]
        }
    )
    severity, rule = severity_for(stripped, stripped.origin_time_utc)
    assert severity == "Unknown"
    assert "rather than guessed" in rule


def test_urgency_is_unknown_when_no_transect_is_reached() -> None:
    forecast = check_forecast().model_copy(update={"transect_arrivals": []})
    urgency, rule = urgency_for(forecast, forecast.origin_time_utc)
    assert urgency == "Unknown"
    assert "reaches no transect" in rule


def test_area_uses_the_footprint_and_orders_vertices_lat_lon() -> None:
    forecast = check_forecast()
    area, rule = area_for(forecast, forecast.origin_time_utc)
    assert area is not None
    assert area.polygon and area.polygon[0].startswith("0.000000,0.000000")
    assert {g.value_name for g in area.geocode} == {"serac:aoi_id", "serac:transect_id"}
    assert "footprint polygon" in rule


def test_no_area_is_invented_when_there_is_neither_footprint_nor_arrival() -> None:
    forecast = check_forecast(with_footprint=False).model_copy(update={"transect_arrivals": []})
    area, rule = area_for(forecast, forecast.origin_time_utc)
    assert area is None
    assert "no area" in rule


def test_a_footprintless_forecast_still_describes_the_transects_it_reaches() -> None:
    forecast = check_forecast(with_footprint=False)
    area, rule = area_for(forecast, forecast.origin_time_utc)
    assert area is not None
    assert area.polygon == []
    assert "no footprint polygon" in rule


def test_delivered_lead_time_can_be_negative() -> None:
    forecast = check_forecast()
    arrival = forecast.transect_arrivals[0].arrival_time_min
    late = delivered_lead_time_min(
        forecast, arrival, forecast.origin_time_utc + timedelta(minutes=100)
    )
    assert late.high < 0
    assert "negative means the flow arrives before the alert" in (late.notes or "")


def test_the_message_carries_the_rules_and_every_transect_eta(validator: CapValidator) -> None:
    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, validator=validator)
    names = {p.value_name for p in build.message.info[0].parameter}
    assert "serac:status_rule" in names
    assert "serac:severity_rule" in names
    assert "serac:eta_min:fictional-transect-a" in names
    assert "serac:peak_stage_m:fictional-transect-a" in names
    assert "serac:delivered_lead_time_min:fictional-transect-b" in names
    assert "serac:damming_probability" in names
    assert "serac:secondary_surge_min:fictional-transect-b" in names
    assert validator.errors(build.message.xml or "") == []


def test_a_naive_sent_time_is_refused(validator: CapValidator) -> None:
    from datetime import datetime

    with pytest.raises(CapGenerationError, match="timezone-aware"):
        build_alert(check_forecast(), sent=datetime(2000, 1, 1), validator=validator)


# -- timing: everything is measured from the send time (CAP 1.2 urgency, onset, expires) ---------


def _arriving(
    *windows_min: tuple[float, float],
    tier: ConfidenceTier = ConfidenceTier.high,
    damming: dict[str, Any] | None = None,
) -> CascadeForecast:
    """The fictional check forecast with its arrival windows replaced (minutes after origin)."""
    payload = check_forecast(provenance=ModelProvenance.surrogate, confidence_tier=tier).model_dump(
        mode="json"
    )
    template = payload["transect_arrivals"][0]
    payload["transect_arrivals"] = [
        {
            **template,
            "transect_id": f"fictional-transect-{index}",
            "arrival_time_min": {
                **template["arrival_time_min"],
                "low": low,
                "best": None,
                "high": high,
            },
        }
        for index, (low, high) in enumerate(windows_min)
    ]
    payload["damming"] = damming
    return CascadeForecast.model_validate(payload)


def _damming(
    *,
    breach_known: bool = True,
    probability: tuple[float, float] = (0.05, 0.4),
    surge_at: str = "fictional-transect-b",
) -> dict[str, Any]:
    """The check fixture's dam: breach 30-240 min after formation, surge 5-20 min after that."""
    estimate = check_forecast().damming
    assert estimate is not None
    payload = estimate.model_dump(mode="json")
    if not breach_known:
        payload["breach_time_after_formation_min"] = None
    payload["probability"].update(low=probability[0], best=None, high=probability[1])
    payload["secondary_surges"][0]["transect_id"] = surge_at
    return payload


def _info(
    forecast: CascadeForecast, after_origin_min: float, validator: CapValidator, **kwargs: Any
) -> CAPInfo:
    sent = forecast.origin_time_utc + timedelta(minutes=after_origin_min)
    return build_alert(forecast, sent=sent, validator=validator, **kwargs).message.info[0]


@pytest.mark.parametrize(
    ("sent_after_origin_min", "expected"),
    [
        (0.0, "Future"),  # 190 min away
        (100.0, "Future"),  # 90 min away: CAP 1.2 says Expected is "within next hour"
        (140.0, "Expected"),  # 50 min away
        (185.0, "Immediate"),  # 5 min away: this said Future when measured from origin
        (195.0, "Immediate"),  # inside the window: the flow may be arriving now
    ],
)
def test_urgency_is_measured_from_the_send_time(
    sent_after_origin_min: float, expected: str, validator: CapValidator
) -> None:
    info = _info(_arriving((190.0, 200.0)), sent_after_origin_min, validator)
    assert info.urgency == expected


@pytest.mark.parametrize("sent_after_origin_min", [31.0, 1826 * 24 * 60.0])
def test_an_actual_alert_whose_arrivals_have_all_passed_is_refused(
    sent_after_origin_min: float, validator: CapValidator
) -> None:
    with pytest.raises(CapGenerationError, match="already passed"):
        _info(_arriving((10.0, 30.0)), sent_after_origin_min, validator)


def test_a_past_exercise_is_marked_past_everywhere_a_reader_would_look(
    validator: CapValidator,
) -> None:
    info = _info(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 120.0, validator)
    assert info.urgency == "Past"
    assert info.response_type == ["None"]
    assert "PAST FORECAST" in (info.headline or "")
    assert "already passed" in (info.description or "")
    assert "serac:stale_forecast" in {p.value_name for p in info.parameter}


def test_a_current_forecast_is_not_marked_stale(validator: CapValidator) -> None:
    info = _info(_arriving((10.0, 30.0)), 0.0, validator)
    assert "PAST" not in (info.headline or "")
    assert "serac:stale_forecast" not in {p.value_name for p in info.parameter}


def test_an_alert_outlives_the_latest_arrival_it_warns_about(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), (420.0, 500.0))
    info = _info(forecast, 3.0, validator)
    assert info.expires is not None
    assert info.expires > forecast.origin_time_utc + timedelta(minutes=500)
    short = _info(forecast, 3.0, validator, expires_after=timedelta(minutes=5))
    assert short.expires is not None
    assert short.expires > forecast.origin_time_utc + timedelta(minutes=500)


def test_an_alert_outlives_the_secondary_surge_it_warns_about(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 300.0), damming=_damming(breach_known=True))
    info = _info(forecast, 0.0, validator)
    assert info.expires is not None
    # 300 min latest primary arrival + 240 min to breach + 20 min to the transect.
    assert info.expires > forecast.origin_time_utc + timedelta(minutes=560)


@pytest.mark.parametrize("breach_known", [True, False])
def test_a_surge_that_may_never_come_does_not_keep_an_actual_alert_alive(
    breach_known: bool, validator: CapValidator
) -> None:
    """Once the flow has passed, what is left depends on a dam the forecast cannot confirm."""
    windows = {"damming": _damming(breach_known=breach_known)}
    with pytest.raises(CapGenerationError, match="secondary surge"):
        _info(_arriving((10.0, 30.0), **windows), 60.0, validator)

    forecast = _arriving((10.0, 30.0), tier=ConfidenceTier.low, **windows)
    info = _info(forecast, 60.0, validator)
    # Not `Past`, which says nothing more is coming, and not `Immediate`, which says it is.
    assert info.urgency == "Unknown"
    assert info.onset is None
    assert info.response_type == ["None"]
    for text in (info.headline or "", info.description or ""):
        assert "PRIMARY FLOW PASSED" in text
        assert "dam-breach surge" in text.lower()
        assert "0.05-0.4" in text
    assert "serac:stale_forecast" in {p.value_name for p in info.parameter}
    if breach_known:
        assert info.expires is not None
        # 30 min latest primary + 240 min to breach + 20 min to the transect.
        assert info.expires > forecast.origin_time_utc + timedelta(minutes=290)


def test_a_dam_that_cannot_form_warns_about_nothing(validator: CapValidator) -> None:
    """Probability zero used to move urgency and onset forward, then keep a past alert alive."""
    impossible = _damming(probability=(0.0, 0.0))
    without = _info(_arriving((120.0, 200.0)), 0.0, validator)
    with_dam = _info(_arriving((120.0, 200.0), damming=impossible), 0.0, validator)
    assert (with_dam.urgency, with_dam.onset, with_dam.expires) == (
        without.urgency,
        without.onset,
        without.expires,
    )
    assert "surge" not in (with_dam.headline or "")
    with pytest.raises(CapGenerationError, match="already passed"):
        _info(_arriving((10.0, 30.0), damming=impossible), 150.0, validator)
    past = _info(
        _arriving((10.0, 30.0), tier=ConfidenceTier.low, damming=impossible), 150.0, validator
    )
    assert past.urgency == "Past"


def test_a_surge_extends_expiry_but_never_sets_urgency_or_onset(validator: CapValidator) -> None:
    """The surge window can open at T+35, long before the flow it follows is due."""
    forecast = _arriving((120.0, 200.0), damming=_damming())
    info = _info(forecast, 0.0, validator)
    assert info.urgency == "Future"
    assert info.onset == forecast.origin_time_utc + timedelta(minutes=120)
    assert info.expires is not None
    assert info.expires > forecast.origin_time_utc + timedelta(minutes=460)


def test_a_surge_that_sets_expiry_is_named_with_its_window_and_probability(
    validator: CapValidator,
) -> None:
    forecast = _arriving((10.0, 30.0), damming=_damming(surge_at="fictional-downstream"))
    info = _info(forecast, 0.0, validator)
    assert "dam-breach surge possible (probability 0.05-0.4)" in (info.headline or "")
    line = next(x for x in (info.description or "").splitlines() if "fictional-downstream" in x)
    assert "0.05-0.4" in line
    assert "35.0-290.0 min after origin" in line
    # An alert that warns about a place has to say it applies there.
    assert "fictional-downstream" in {g.value for g in info.area[0].geocode}


def test_a_headline_keeps_what_matters_when_the_forecast_id_is_long(
    validator: CapValidator,
) -> None:
    forecast = _arriving((10.0, 30.0), tier=ConfidenceTier.low, damming=_damming())
    forecast = forecast.model_copy(update={"forecast_id": "x" * 150})
    headline = _info(forecast, 60.0, validator).headline or ""
    assert "PRIMARY FLOW PASSED" in headline and "0.05-0.4" in headline


def test_severity_headline_and_area_describe_the_arrivals_still_to_come(
    validator: CapValidator,
) -> None:
    """At T+35 the 6 m stage at transect a is over; what is left is 2 m at transect b."""
    forecast = check_forecast(
        provenance=ModelProvenance.surrogate, confidence_tier=ConfidenceTier.high
    ).model_copy(update={"damming": None})
    assert _info(forecast, 0.0, validator).severity == "Extreme"
    info = _info(forecast, 35.0, validator)
    assert info.severity == "Severe"
    assert "1 of 2 transect(s) still to be reached" in (info.headline or "")
    transects = {g.value for g in info.area[0].geocode if g.value_name == "serac:transect_id"}
    assert transects == {"fictional-transect-b"}
    assert "already passed" in info.area[0].area_desc


def test_severity_of_a_past_forecast_says_its_figure_has_passed() -> None:
    forecast = _arriving((10.0, 30.0))
    severity, rule = severity_for(forecast, forecast.origin_time_utc + timedelta(minutes=120))
    assert severity == "Extreme"
    assert "already passed" in rule


def test_onset_is_the_earliest_arrival_still_to_come(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), (100.0, 120.0))
    origin = forecast.origin_time_utc
    assert _info(forecast, 0.0, validator).onset == origin + timedelta(minutes=10)
    later = _info(forecast, 60.0, validator)
    assert later.onset == origin + timedelta(minutes=100)
    assert later.urgency == "Expected"
    # Inside a window the event may have begun, so onset is now rather than back-dated.
    assert _info(forecast, 110.0, validator).onset == origin + timedelta(minutes=110)


def test_a_message_sent_before_the_event_is_refused(validator: CapValidator) -> None:
    for tier in (ConfidenceTier.low, ConfidenceTier.high):
        with pytest.raises(CapGenerationError, match="precedes origin_time_utc"):
            _info(_arriving((10.0, 30.0), tier=tier), -1440.0, validator)


def test_an_old_forecast_with_no_arrival_time_is_stale_not_current(
    validator: CapValidator,
) -> None:
    """With no transect reached nothing dates the hazard, so age alone must stop an Actual."""
    assert _info(_arriving(), 60.0, validator).urgency == "Unknown"
    with pytest.raises(CapGenerationError, match="too old"):
        _info(_arriving(), 1826 * 24 * 60.0, validator)
    old = _info(_arriving(tier=ConfidenceTier.low), 1826 * 24 * 60.0, validator)
    assert "PAST FORECAST" in (old.headline or "")


# -- sinks ---------------------------------------------------------------------------------------


def test_file_sink_writes_the_xml_and_an_index(tmp_path: Path, validator: CapValidator) -> None:
    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, validator=validator)
    sink = FileAlertSink(tmp_path)
    delivery = sink.deliver(build.message)
    assert delivery.delivered
    assert delivery.target and Path(delivery.target).exists()
    rows = [
        json.loads(line)
        for line in (tmp_path / INDEX_FILENAME).read_text(encoding="utf-8").splitlines()
    ]
    assert rows[0]["identifier"] == build.message.identifier
    assert rows[0]["signed"] is False


def test_file_sink_reports_a_message_with_no_xml_rather_than_raising(tmp_path: Path) -> None:
    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, xsd_path=_xsd())
    delivery = FileAlertSink(tmp_path).deliver(build.message.model_copy(update={"xml": None}))
    assert not delivery.delivered
    assert "no rendered XML" in delivery.detail


def test_safe_filename_refuses_an_identifier_with_no_safe_form() -> None:
    with pytest.raises(AlertSinkError):
        safe_filename("///")


def test_http_sink_has_no_default_endpoint() -> None:
    with pytest.raises(AlertSinkError, match="no default destination"):
        HttpAlertSink("")
    with pytest.raises(AlertSinkError):
        HttpAlertSink("not-a-url")


def test_http_sink_sends_nothing_unless_enabled(validator: CapValidator) -> None:
    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, validator=validator)

    class ExplodingSession:
        def post(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - must not run
            raise AssertionError("the disabled HTTP sink must not post")

    sink = HttpAlertSink("https://example.invalid/cap", session=ExplodingSession())
    delivery = sink.deliver(build.message)
    assert not delivery.delivered
    assert delivery.detail == NOT_ENABLED_DETAIL
    assert sink.posted == 0


def test_http_sink_posts_when_enabled_and_reports_transport_failures(
    validator: CapValidator,
) -> None:
    forecast = check_forecast()
    build = build_alert(forecast, sent=forecast.issued_utc, validator=validator)

    class Response:
        status_code = 202

    class OkSession:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def post(self, url: str, **kwargs: Any) -> Response:
            self.calls.append({"url": url, **kwargs})
            return Response()

    session = OkSession()
    clock = VirtualClock(build.message.sent)
    sink = HttpAlertSink("https://example.invalid/cap", enabled=True, session=session, clock=clock)
    delivery = sink.deliver(build.message)
    assert delivery.delivered and delivery.detail == "HTTP 202"
    assert session.calls[0]["headers"]["Content-Type"] == "application/cap+xml"

    class FailingSession:
        def post(self, *args: Any, **kwargs: Any) -> Response:
            raise TimeoutError("no route")

    failed = HttpAlertSink(
        "https://example.invalid/cap", enabled=True, session=FailingSession(), clock=clock
    ).deliver(build.message)
    assert not failed.delivered
    assert "TimeoutError" in failed.detail


def test_http_sink_refuses_an_expired_or_past_message(validator: CapValidator) -> None:
    """The last interlock: an archived message must not go out just because someone re-sent it."""

    class ExplodingSession:
        def post(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - must not run
            raise AssertionError("an expired or past message must not be posted")

    current = _arriving((10.0, 30.0), tier=ConfidenceTier.low)
    fresh = build_alert(current, sent=current.origin_time_utc, validator=validator).message
    expires = fresh.info[0].expires
    assert expires is not None
    late = VirtualClock(expires)
    expired = HttpAlertSink(
        "https://example.invalid/cap", enabled=True, session=ExplodingSession(), clock=late
    ).deliver(fresh)
    assert not expired.delivered
    assert "expired" in expired.detail

    sent = current.origin_time_utc + timedelta(minutes=120)
    past = build_alert(current, sent=sent, validator=validator).message
    refused = HttpAlertSink(
        "https://example.invalid/cap",
        enabled=True,
        session=ExplodingSession(),
        clock=VirtualClock(sent),
    ).deliver(past)
    assert not refused.delivered
    assert "Past" in refused.detail


def test_a_public_alert_with_no_area_is_refused() -> None:
    """The worst message this generator could send is the one it must not build.

    CAP consumers route on `scope` and `responseType`. An `Actual`/`Public` alert carrying
    `Evacuate` with no `<area>` is a public evacuation instruction with no geographic extent
    and nothing to instruct about. `area_for` already declines to invent geometry; refusing
    to publish is the other half of that rule.
    """
    bare = check_forecast(
        provenance=ModelProvenance.simulator,
        confidence_tier=ConfidenceTier.high,
        with_footprint=False,
    )
    bare = bare.model_copy(update={"transect_arrivals": []})
    status, _ = status_for(bare)
    assert status == "Actual", "this test is only meaningful while a high tier maps to Actual"
    with pytest.raises(CapGenerationError, match="no area"):
        build_alert(bare, sent=datetime(2026, 8, 26, 12, tzinfo=UTC))


def test_a_test_status_alert_may_still_carry_no_area() -> None:
    # Refusing the public case must not block the honest one: a Test message with no area is
    # exactly what serac emits today, because no component produces a footprint.
    bare = check_forecast(
        provenance=ModelProvenance.stub,
        confidence_tier=ConfidenceTier.unqualified,
        with_footprint=False,
    ).model_copy(update={"transect_arrivals": []})
    built = build_alert(bare, sent=datetime(2026, 8, 26, 12, tzinfo=UTC))
    assert built.message.status == "Test"
