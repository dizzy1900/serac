"""The CAP generator's derivation rules, and the two alert sinks.

The rules are the point: a reviewer should be able to read these tests and know what makes a
message `Test` rather than `Actual`, and what makes an `area` appear.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from serac.adapters.alerting.file_sink import INDEX_FILENAME, FileAlertSink, safe_filename
from serac.adapters.alerting.http_sink import NOT_ENABLED_DETAIL, HttpAlertSink
from serac.adapters.cap.cap12 import read_message
from serac.alerting.currency import currency_of, info_parameter
from serac.alerting.example import check_forecast
from serac.alerting.generator import (
    PASSAGE_MARGIN,
    SURGE_EVENT,
    CapGenerationError,
    _fit_headline,
    area_for,
    build_alert,
    build_cancel,
    delivered_lead_time_min,
    render_and_sign,
    severity_for,
    status_for,
    timing_for,
)
from serac.alerting.keys import generate_keypair
from serac.alerting.signing import is_signed, sign_cap_xml, verify_cap_signature
from serac.domain.cap import CAPInfo, CAPMessage
from serac.domain.forecast import CascadeForecast, ConfidenceTier, ModelProvenance
from serac.ports.alert_sink import AlertSinkError
from serac.ports.clock import VirtualClock
from serac.validation.cap import CapValidator

pytestmark = pytest.mark.usefixtures("may_say_actual")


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
    timing = timing_for(forecast, forecast.origin_time_utc)
    assert timing.urgency == "Unknown"
    assert "reaches no transect" in timing.urgency_rule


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
    return _message(forecast, after_origin_min, validator, **kwargs).info[0]


def _message(
    forecast: CascadeForecast, after_origin_min: float, validator: CapValidator, **kwargs: Any
) -> CAPMessage:
    sent = forecast.origin_time_utc + timedelta(minutes=after_origin_min)
    message = build_alert(forecast, sent=sent, validator=validator, **kwargs).message
    assert validator.errors(message.xml or "") == []
    return message


def _surge(message: CAPMessage) -> CAPInfo | None:
    return next((i for i in message.info if i.event == SURGE_EVENT), None)


@pytest.mark.parametrize(
    ("sent_after_origin_min", "expected"),
    [
        (0.0, "Expected"),  # 190 min away
        (99.0, "Expected"),  # 91 min: wait the hour Expected allows, and 31 min are left to move
        (100.0, "Immediate"),  # 90 min
        (159.0, "Immediate"),  # 31 min: Expected here let a reader act after the flow arrived
        (185.0, "Immediate"),  # 5 min away: this said Future when measured from origin
        (195.0, "Immediate"),  # inside the window: the flow may be arriving now
        (201.0, "Immediate"),  # 1 min after the 95th percentile of the FRONT's arrival
    ],
)
def test_urgency_is_measured_from_the_send_time(
    sent_after_origin_min: float, expected: str, validator: CapValidator
) -> None:
    info = _info(_arriving((190.0, 200.0)), sent_after_origin_min, validator)
    assert info.urgency == expected


def test_an_evacuation_is_never_labelled_future(validator: CapValidator) -> None:
    """Relays drop `Future`, and serac does not send again as the flow gets closer."""
    info = _info(_arriving((300.0, 350.0)), 0.0, validator)
    assert "Evacuate" in info.response_type
    assert info.urgency == "Expected"


@pytest.mark.parametrize("sent_after_origin_min", [91.0, 1826 * 24 * 60.0])
def test_an_actual_alert_with_nothing_left_in_force_is_refused(
    sent_after_origin_min: float, validator: CapValidator
) -> None:
    with pytest.raises(CapGenerationError, match="stale forecast"):
        _info(_arriving((10.0, 30.0)), sent_after_origin_min, validator)


def test_a_transect_stays_in_force_when_its_arrival_window_has_just_closed(
    validator: CapValidator,
) -> None:
    """The window is when the front arrives. One minute past its end is when the flow is there."""
    forecast = _arriving((10.0, 30.0), (240.0, 300.0))
    payload = forecast.model_dump(mode="json")
    payload["transect_arrivals"][1]["peak_stage_m"].update(low=0.1, best=None, high=0.4)
    forecast = CascadeForecast.model_validate(payload)
    info = _info(forecast, 31.0, validator)
    assert (info.urgency, info.severity) == ("Immediate", "Extreme")
    assert "Evacuate" in info.response_type
    transects = {g.value for g in info.area[0].geocode if g.value_name == "serac:transect_id"}
    assert transects == {"fictional-transect-0", "fictional-transect-1"}
    line = next(x for x in (info.description or "").splitlines() if "transect-0" in x)
    assert "THE FLOW MAY BE HERE NOW" in line
    assert "already passed" not in (info.description or "") + info.area[0].area_desc

    single = _info(_arriving((10.0, 30.0)), 31.0, validator)  # this one used to be refused
    assert "Evacuate" in single.response_type and single.urgency == "Immediate"


@pytest.mark.parametrize("damming_p", [0.0, 0.4])
@pytest.mark.parametrize("sent_after_origin_min", [0.0, 31.0, 91.0, 600.0, 1826 * 24 * 60.0])
def test_serac_never_says_past_or_all_clear(
    sent_after_origin_min: float, damming_p: float, validator: CapValidator
) -> None:
    """CAP 1.2: Past means "responsive action is no longer required". No model here knows that."""
    forecast = _arriving(
        (10.0, 30.0), tier=ConfidenceTier.low, damming=_damming(probability=(0.0, damming_p))
    )
    for info in _message(forecast, sent_after_origin_min, validator).info:
        assert info.urgency != "Past"
        assert "AllClear" not in info.response_type


def test_an_out_of_date_exercise_is_marked_everywhere_a_reader_would_look(
    validator: CapValidator,
) -> None:
    info = _info(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 120.0, validator)
    assert info.urgency == "Unknown"
    assert info.response_type == ["None"]
    assert "OUT-OF-DATE FORECAST, not an all-clear" in (info.headline or "")
    assert "OUT-OF-DATE FORECAST" in (info.description or "")
    assert info_parameter(info, "serac:stale_forecast") is not None


def test_a_current_forecast_is_not_marked_stale(validator: CapValidator) -> None:
    info = _info(_arriving((10.0, 30.0)), 0.0, validator)
    assert "OUT-OF-DATE" not in (info.headline or "")
    assert "serac:stale_forecast" not in {p.value_name for p in info.parameter}


def test_an_alert_outlives_the_latest_arrival_it_warns_about(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), (300.0, 340.0))
    info = _info(forecast, 3.0, validator)
    assert info.expires is not None
    assert info.expires > forecast.origin_time_utc + timedelta(minutes=340)
    short = _info(forecast, 3.0, validator, expires_after=timedelta(minutes=5))
    assert short.expires is not None
    assert short.expires > forecast.origin_time_utc + timedelta(minutes=340)


# -- the conditional surge has a block of its own -------------------------------------------------


def test_a_month_long_surge_window_is_refused_and_an_undated_one_is_announced(
    validator: CapValidator,
) -> None:
    """Until 2027-01-02 the surge block stayed in force for the month (gap 287)."""
    damming = _damming(surge_at="fictional-downstream")
    damming["breach_time_after_formation_min"].update(high=30 * 1440.0)
    with pytest.raises(CapGenerationError, match="dates a dam breach"):
        _message(_arriving((10.0, 30.0), damming=damming), 5.0, validator)
    damming["breach_time_after_formation_min"] = None
    message = _message(_arriving((10.0, 30.0), damming=damming), 5.0, validator)
    primary, surge = message.info
    assert "Evacuate" in primary.response_type
    assert surge.response_type == ["Prepare", "Monitor"]
    assert surge.expires is not None and surge.expires < message.sent + timedelta(days=1)
    assert "time unknown" in (surge.headline or "")


def test_a_surge_does_not_move_the_primary_flows_urgency_onset_or_expiry(
    validator: CapValidator,
) -> None:
    windows = (120.0, 200.0)
    with_surge = _info(_arriving(windows, damming=_damming()), 0.0, validator)
    without = _info(_arriving(windows), 0.0, validator)
    assert (with_surge.urgency, with_surge.onset, with_surge.expires) == (
        without.urgency,
        without.onset,
        without.expires,
    )


def test_the_surge_block_names_place_window_and_probability(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), damming=_damming(surge_at="fictional-downstream"))
    message = _message(forecast, 0.0, validator)
    surge = _surge(message)
    assert surge is not None
    origin = forecast.origin_time_utc
    assert surge.onset == origin + timedelta(minutes=35)
    # 30 min latest primary + 240 min to breach + 20 min to the transect.
    assert surge.expires is not None
    assert surge.expires >= origin + timedelta(minutes=290) + PASSAGE_MARGIN
    assert "0.05-0.4" in (surge.headline or "") and "fictional-downstream" in (surge.headline or "")
    assert "2000-01-01 00:35 UTC and 2000-01-01 04:50 UTC" in (surge.description or "")
    assert {g.value for g in surge.area[0].geocode} >= {"fictional-downstream"}
    assert "no surge footprint was modelled" in surge.area[0].area_desc
    # A reader whose software shows only the first block still learns about it.
    first = message.info[0]
    assert "dam-breach surge possible (probability 0.05-0.4)" in (first.headline or "")
    assert "fictional-downstream" in (first.description or "")


@pytest.mark.parametrize("breach_known", [True, False])
def test_after_the_flow_only_the_surge_is_left_and_it_never_says_evacuate(
    breach_known: bool, validator: CapValidator
) -> None:
    forecast = _arriving((10.0, 30.0), damming=_damming(breach_known=breach_known))
    message = _message(forecast, 95.0, validator)
    assert message.status == "Actual"
    (surge,) = message.info
    assert surge.event == SURGE_EVENT
    assert surge.response_type == ["Prepare", "Monitor"]
    assert info_parameter(surge, "serac:primary_flow") is not None
    if not breach_known:
        assert (surge.urgency, surge.onset) == ("Unknown", None)
        assert "NOT an all-clear" in (surge.description or "")


@pytest.mark.parametrize("tier", [ConfidenceTier.low, ConfidenceTier.high])
def test_a_probable_dam_is_announced_even_when_no_surge_transect_is_listed(
    tier: ConfidenceTier, validator: CapValidator
) -> None:
    """The real surrogate lists none, and an empty list used to read as no dam at all."""
    damming = _damming(probability=(0.9, 1.0))
    damming["secondary_surges"] = []
    forecast = _arriving((10.0, 30.0), tier=tier, damming=damming)
    pending = _message(forecast, 5.0, validator)
    assert len(pending.info) == 2
    assert "0.9-1" in (pending.info[0].headline or "")
    (surge,) = _message(forecast, 95.0, validator).info
    assert surge.urgency == "Unknown"  # a breach time says nothing about where the wave arrives
    assert "downstream of the dam site" in (surge.headline or "")
    assert "10000-200000 m3" in (surge.description or "")


def test_a_surge_is_likely_only_when_the_dam_and_the_forecast_both_are(
    validator: CapValidator,
) -> None:
    def certainty(p: tuple[float, float], tier: ConfidenceTier) -> str:
        forecast = _arriving((10.0, 30.0), tier=tier, damming=_damming(probability=p))
        surge = _surge(_message(forecast, 0.0, validator))
        assert surge is not None
        return surge.certainty

    assert certainty((0.6, 1.0), ConfidenceTier.high) == "Likely"
    assert certainty((0.5, 1.0), ConfidenceTier.high) == "Possible"
    assert certainty((0.6, 1.0), ConfidenceTier.low) == "Possible"


def test_a_likely_surge_whose_window_is_open_is_not_hidden_behind_a_distant_flow(
    validator: CapValidator,
) -> None:
    forecast = _arriving((300.0, 360.0), damming=_damming(probability=(1.0, 1.0)))
    surge = _surge(_message(forecast, 60.0, validator))
    assert surge is not None
    assert surge.urgency == "Expected"
    assert surge.onset == forecast.origin_time_utc + timedelta(minutes=60)


def test_a_dam_that_cannot_form_warns_about_nothing(validator: CapValidator) -> None:
    """Probability zero used to move urgency and onset forward, then keep a past alert alive."""
    impossible = _damming(probability=(0.0, 0.0))
    message = _message(_arriving((120.0, 200.0), damming=impossible), 0.0, validator)
    assert _surge(message) is None
    assert "surge" not in (message.info[0].headline or "")
    with pytest.raises(CapGenerationError, match="stale forecast"):
        _message(_arriving((10.0, 30.0), damming=impossible), 150.0, validator)


@pytest.mark.parametrize("breach_known", [True, False])
def test_an_old_forecast_cannot_keep_a_surge_alive_for_ever(
    breach_known: bool, validator: CapValidator
) -> None:
    forecast = _arriving((10.0, 30.0), damming=_damming(breach_known=breach_known))
    with pytest.raises(CapGenerationError, match="stale forecast"):
        _message(forecast, 2 * 1440.0, validator)


def test_a_headline_keeps_what_matters_when_the_forecast_id_is_long(
    validator: CapValidator,
) -> None:
    forecast = _arriving((10.0, 30.0), tier=ConfidenceTier.low, damming=_damming())
    forecast = forecast.model_copy(update={"forecast_id": "x" * 64})
    headline = _info(forecast, 0.0, validator).headline or ""
    assert headline.startswith("EXERCISE: Rock-ice avalanche and debris flow may reach fictional")
    assert "2000-01-01 00:10 UTC" in headline and "0.05-0.4" in headline
    assert "xxx" not in headline and headline.endswith("0.05-0.4) [more]")


@pytest.mark.parametrize(
    ("headline", "expected"),
    [
        ("short; and whole", "short; and whole"),
        ("a" * 160, "a" * 160),
        # Whole parts go: "2 of 2" without "at risk" would say something else.
        ("a" * 130 + "; 2 of 2 transect(s) at risk; more", "a" * 130 + " [more]"),
        (
            "a" * 130 + "; surge possible (probability 0.05-0.4)",
            "a" * 130 + "; surge possible [more]",
        ),
        ("at " + ", ".join(["place-" + "b" * 34] * 6), None),
        # One part alone is too long: a space, and with no space at all the limit still holds.
        ("word " * 40, None),
        ("a" * 200, "a" * 153 + " [more]"),
    ],
)
def test_a_long_headline_ends_with_a_whole_word_and_says_that_more_follows(
    headline: str, expected: str | None
) -> None:
    """RELEASE_STATUS gap 172: it was cut at 160 characters and ended with "2 of 2 tran"."""
    fitted = _fit_headline(headline)
    assert len(fitted) <= 160
    if expected is not None:
        assert fitted == expected
        return
    kept = fitted.removesuffix(" [more]")
    assert fitted != kept and headline.startswith(kept)
    assert headline[len(kept)] in " ,"


# -- replacing and withdrawing ------------------------------------------------------------------


KEY = generate_keypair()
"""A throwaway key that never leaves memory."""


def _xml(message: CAPMessage) -> str:
    assert message.xml is not None
    return message.xml


def _signed(forecast: CascadeForecast, after_origin_min: float, validator: CapValidator) -> str:
    return _xml(_message(forecast, after_origin_min, validator, private_key=KEY))


def _cancel(earlier: str, validator: CapValidator, **kwargs: Any) -> CAPMessage:
    sent = datetime(2000, 1, 2, tzinfo=UTC)
    options = {"sent": sent, "reason": "It was wrong.", "private_key": KEY, **kwargs}
    return build_cancel(earlier, validator=validator, **options)


def _edited(xml: str, tag: str, value: str) -> str:
    return re.sub(rf"<{tag}>[^<]*</{tag}>", f"<{tag}>{value}</{tag}>", xml, count=1)


def test_a_later_forecast_can_replace_an_earlier_alert(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), damming=_damming())
    first = _message(forecast, 5.0, validator, private_key=KEY)
    update = _message(forecast, 95.0, validator, supersedes=[_xml(first)], private_key=KEY)
    assert update.msg_type == "Update"
    assert update.references == f"{first.sender},{first.identifier},2000-01-01T00:05:00-00:00"
    exercise = _signed(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 5.0, validator)
    with pytest.raises(CapGenerationError, match="cannot replace"):
        _message(forecast, 95.0, validator, supersedes=[exercise], private_key=KEY)


def test_an_alert_can_be_withdrawn_after_the_flow_and_that_is_not_an_all_clear(
    validator: CapValidator,
) -> None:
    first = _message(_arriving((10.0, 30.0), damming=_damming()), 5.0, validator, private_key=KEY)
    cancel = _cancel(_xml(first), validator, reason="A later forecast rules the dam out.")
    assert validator.errors(_xml(cancel)) == []
    assert (cancel.msg_type, cancel.status, cancel.scope) == ("Cancel", "Actual", "Public")
    assert first.identifier in (cancel.references or "")
    assert "rules the dam out" in (cancel.note or "") and "not an all-clear" in (cancel.note or "")
    with pytest.raises(CapGenerationError, match="say why"):
        _cancel(_xml(first), validator, reason=" ")


def _replace(earlier: str, validator: CapValidator, **kwargs: Any) -> CAPMessage:
    """The other way to withdraw a warning: an Update that references it."""
    forecast = _arriving((10.0, 30.0), damming=_damming())
    options = {"private_key": KEY, **kwargs}
    return _message(forecast, 95.0, validator, supersedes=[earlier], **options)


@pytest.mark.parametrize("withdraw", [_cancel, _replace])
def test_serac_withdraws_only_what_it_wrote(withdraw: Any, validator: CapValidator) -> None:
    """A Cancel or an Update takes a warning away, so it must never touch somebody else's."""
    actual = _message(_arriving((10.0, 30.0)), 5.0, validator)
    foreign = _xml(actual).replace(actual.sender, "warnings@authority.example")
    refused = {
        "another sender, unsigned": foreign,
        "another sender, signed by the key serac trusts": sign_cap_xml(foreign, KEY).decode(),
        "unsigned": _xml(actual),
        "signed by a key serac does not trust": sign_cap_xml(
            _xml(actual), generate_keypair()
        ).decode(),
        "edited after signing": _edited(
            _signed(_arriving((10.0, 30.0)), 5.0, validator), "identifier", "serac-other"
        ),
        "not schema-valid": _edited(_signed(_arriving((10.0, 30.0)), 5.0, validator), "sent", "x"),
        "not XML": "not xml",
    }
    for label, xml in refused.items():
        with pytest.raises(CapGenerationError):
            withdraw(xml, validator)
            pytest.fail(f"withdrew a message that is {label}")
    genuine = withdraw(_signed(_arriving((10.0, 30.0)), 5.0, validator), validator)
    assert genuine.sender == "cap@serac.invalid"
    assert verify_cap_signature(_xml(genuine), KEY.public_key())


def test_an_altered_exercise_is_refused_too(validator: CapValidator) -> None:
    exercise = _signed(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 5.0, validator)
    assert _cancel(exercise, validator).status == "Exercise"
    with pytest.raises(CapGenerationError, match="does not verify"):
        _cancel(_edited(exercise, "addresses", "everybody"), validator)
    with pytest.raises(CapGenerationError, match="public key"):
        _cancel(exercise, validator, private_key=None, allow_unsigned=True)


def test_a_cancel_keeps_seracs_own_audience_whatever_the_file_says(
    validator: CapValidator,
) -> None:
    """An unsigned Exercise can be edited freely; its Cancel must not become public for that."""
    exercise = _xml(_message(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 5.0, validator))
    edited = _edited(_edited(exercise, "scope", "Public"), "addresses", "everybody")
    cancel = _cancel(edited, validator)
    assert (cancel.scope, cancel.addresses) == ("Private", "serac-operators")


def test_a_withdrawal_cannot_itself_be_withdrawn(validator: CapValidator) -> None:
    cancel = _xml(_cancel(_signed(_arriving((10.0, 30.0)), 5.0, validator), validator))
    later = datetime(2000, 1, 3, tzinfo=UTC)
    with pytest.raises(CapGenerationError, match="msgType is Cancel"):
        _cancel(cancel, validator, sent=later)


@pytest.mark.parametrize("withdraw", [_cancel, _replace])
def test_a_signed_alert_is_withdrawn_by_a_signed_message(
    withdraw: Any, validator: CapValidator
) -> None:
    """A recipient that checks signatures would throw an unsigned withdrawal away."""
    signed = _signed(_arriving((10.0, 30.0)), 5.0, validator)
    unsigned = {"private_key": None, "public_key": KEY.public_key()}
    with pytest.raises(CapGenerationError, match="is signed"):
        withdraw(signed, validator, **unsigned)
    on_purpose = withdraw(signed, validator, **unsigned, allow_unsigned=True)
    assert not is_signed(_xml(on_purpose))


def test_a_reference_repeats_the_sent_time_as_it_was_written(validator: CapValidator) -> None:
    """The triple is matched as text, so the same instant in another zone matches nothing."""
    exercise = _xml(_message(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 5.0, validator))
    cancel = _cancel(_edited(exercise, "sent", "2000-01-01T05:50:00+05:45"), validator)
    assert (cancel.references or "").endswith(",2000-01-01T05:50:00+05:45")


# -- what a person reads agrees with what software reads ----------------------------------------


def test_the_text_of_an_evacuation_says_where_when_and_what_to_do(validator: CapValidator) -> None:
    info = _info(_arriving((10.0, 30.0)), 25.0, validator)
    assert "Evacuate" in info.response_type
    assert "high ground now" in (info.instruction or "")
    assert "Consult" not in (info.instruction or "")
    assert "may be at fictional-transect-0 now" in (info.headline or "")
    line = next(x for x in (info.description or "").splitlines() if "transect-0" in x)
    assert "2000-01-01 00:30 UTC" in line
    assert "may already have arrived; latest 5 min after" in line
    assert "not an official warning authority" in (info.description or "")


def test_a_transect_with_no_modelled_stage_is_not_read_as_low_severity(
    validator: CapValidator,
) -> None:
    payload = _arriving((10.0, 30.0), (40.0, 50.0)).model_dump(mode="json")
    payload["transect_arrivals"][0]["peak_stage_m"] = None
    payload["transect_arrivals"][1]["peak_stage_m"].update(low=0.1, best=None, high=0.4)
    info = _info(CascadeForecast.model_validate(payload), 0.0, validator)
    forecast = CascadeForecast.model_validate(payload)
    assert severity_for(forecast, forecast.origin_time_utc)[0] == "Unknown"
    assert info.severity == "Severe"  # it says Evacuate; see the test of that rule below
    assert "fictional-transect-0" in (info_parameter(info, "serac:severity_rule") or "")
    payload["transect_arrivals"][1]["peak_stage_m"].update(high=7.0)  # nothing could raise this
    assert _info(CascadeForecast.model_validate(payload), 0.0, validator).severity == "Extreme"


def test_an_alert_that_reaches_nowhere_does_not_order_an_evacuation(
    validator: CapValidator,
) -> None:
    info = _info(_arriving(), 5.0, validator)
    assert info.response_type == ["Monitor"]
    assert "no transect reached" in (info.headline or "")


def test_an_actual_alert_nobody_can_place_on_a_map_is_refused(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0)).model_copy(update={"footprint": None})
    with pytest.raises(CapGenerationError, match="no area polygon"):
        _message(forecast, 0.0, validator)


def test_an_origin_in_a_daylight_saving_zone_does_not_shift_arrivals(
    validator: CapValidator,
) -> None:
    payload = _arriving((120.0, 150.0)).model_dump()
    origin = datetime(2026, 10, 25, 1, 30, tzinfo=ZoneInfo("Europe/Zurich"))
    payload.update(origin_time_utc=origin, issued_utc=origin)
    forecast = CascadeForecast.model_validate(payload)
    assert _info(forecast, 0.0, validator).onset == datetime(2026, 10, 25, 1, 30, tzinfo=UTC)


def test_times_and_the_exercise_note_follow_the_letter_of_cap(validator: CapValidator) -> None:
    """The XSD accepts `+00:00` too, so only this test can catch it."""
    message = _message(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 0.0, validator)
    assert "<sent>2000-01-01T00:00:00-00:00</sent>" in (message.xml or "")
    written = re.findall(r"<(?:sent|effective|onset|expires)>([^<]+)<", message.xml or "")
    assert len(written) == 4 and all(t.endswith("-00:00") for t in written)
    assert (message.note or "").startswith(f"Exercise {message.identifier}. ")


def test_severity_and_area_describe_the_arrivals_still_in_force(validator: CapValidator) -> None:
    """At T+95 the 6 m stage at transect a is an hour gone; what is left is 2 m at transect b."""
    forecast = check_forecast(
        provenance=ModelProvenance.surrogate, confidence_tier=ConfidenceTier.high
    ).model_copy(update={"damming": None})
    assert _info(forecast, 0.0, validator).severity == "Extreme"
    info = _info(forecast, 95.0, validator)
    assert info.severity == "Severe"
    assert "1 of 2 transect(s) at risk" in (info.headline or "")
    transects = {g.value for g in info.area[0].geocode if g.value_name == "serac:transect_id"}
    assert transects == {"fictional-transect-b"}


def test_severity_of_an_out_of_date_forecast_is_unknown() -> None:
    forecast = _arriving((10.0, 30.0))
    severity, _ = severity_for(forecast, forecast.origin_time_utc + timedelta(minutes=120))
    assert severity == "Unknown"


def test_onset_is_the_earliest_arrival_still_to_come(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), (100.0, 120.0))
    origin = forecast.origin_time_utc
    assert _info(forecast, 0.0, validator).onset == origin + timedelta(minutes=10)
    later = _info(forecast, 91.0, validator)
    assert later.onset == origin + timedelta(minutes=100)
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
    assert "OUT-OF-DATE FORECAST" in (old.headline or "")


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


def test_file_sink_never_replaces_what_was_said_first(
    tmp_path: Path, validator: CapValidator
) -> None:
    """Two different messages under one name used to leave one file and two index rows."""
    forecast = _arriving((10.0, 30.0), (100.0, 120.0), tier=ConfidenceTier.low)
    first = _message(forecast, 5.0, validator)
    second = _message(forecast, 95.0, validator).model_copy(update={"identifier": first.identifier})
    second = render_and_sign(second, None, validator)
    sink = FileAlertSink(tmp_path)
    for message in (first, first, second):
        assert sink.deliver(message).delivered
    rows = [
        json.loads(line)
        for line in (tmp_path / INDEX_FILENAME).read_text(encoding="utf-8").splitlines()
    ]
    stored = [(tmp_path / row["path"]).read_text(encoding="utf-8") for row in rows]
    assert stored == [first.xml, second.xml]


def _index_rows(directory: Path) -> list[str]:
    rows = []
    for line in (directory / INDEX_FILENAME).read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line)["path"])
        except ValueError:
            continue
    return rows


@pytest.mark.parametrize("torn", [False, True])
def test_file_sink_adds_the_index_row_an_earlier_attempt_could_not(
    torn: bool, tmp_path: Path, validator: CapValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The retry used to say `already stored` and leave the message out of the index for good."""
    forecast = _arriving((10.0, 30.0), tier=ConfidenceTier.low)
    message = _message(forecast, 5.0, validator)
    sink = FileAlertSink(tmp_path)

    def disk_full(*args: Any) -> None:
        if torn:
            (tmp_path / INDEX_FILENAME).write_text('{"identifier": "ser', encoding="utf-8")
        raise OSError("no space left on device")

    with monkeypatch.context() as broken:
        broken.setattr(sink, "_append_index", disk_full)
        assert not sink.deliver(message).delivered

    again = sink.deliver(message)
    assert again.delivered and "missing index row" in again.detail
    assert _index_rows(tmp_path) == [Path(again.target or "").name]
    assert sink.deliver(message).detail == "already stored, byte for byte"
    assert len(_index_rows(tmp_path)) == 1


def test_file_sink_leaves_nothing_under_the_name_when_a_write_is_cut_short(
    tmp_path: Path, validator: CapValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Half a message used to keep the name, and the whole one was stored beside it."""
    message = _message(_arriving((10.0, 30.0), tier=ConfidenceTier.low), 5.0, validator)
    sink = FileAlertSink(tmp_path)
    real_open = Path.open

    def cut_short(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if mode == "wb":
            with real_open(self, "wb") as handle:
                handle.write(b"<alert")
            raise OSError("no space left on device")
        return real_open(self, mode, *args, **kwargs)

    with monkeypatch.context() as broken:
        broken.setattr(Path, "open", cut_short)
        assert not sink.deliver(message).delivered
    assert list(tmp_path.iterdir()) == []

    stored = sink.deliver(message)
    assert Path(stored.target or "").name == safe_filename(message.identifier)
    assert Path(stored.target or "").read_text(encoding="utf-8") == message.xml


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


@pytest.mark.parametrize(
    ("status", "location", "named"),
    [
        (302, "https://login.example.invalid/?token=secret", "login.example.invalid"),
        (307, "https://elsewhere.example.invalid/cap", "elsewhere.example.invalid"),
        (301, "/signin", "redirects."),
        (308, "https://[broken", "redirects."),
        (304, None, "redirects."),
    ],
)
def test_http_sink_neither_follows_a_redirect_nor_calls_it_delivered(
    status: int, location: str | None, named: str, validator: CapValidator
) -> None:
    """requests turns a redirected POST into a GET, and a login page then answers 200."""

    class Answer:
        def __init__(self, status_code: int) -> None:
            self.status_code = status_code
            self.headers = {} if location is None else {"Location": location}

    class LikeRequests:
        def post(self, url: str, *, allow_redirects: bool = True, **kwargs: Any) -> Answer:
            return Answer(200 if allow_redirects else status)

    forecast = check_forecast()
    message = build_alert(forecast, sent=forecast.issued_utc, validator=validator).message
    sink = HttpAlertSink(
        "https://example.invalid/cap",
        enabled=True,
        session=LikeRequests(),
        clock=VirtualClock(message.sent),
    )
    delivery = sink.deliver(message)
    assert not delivery.delivered
    assert sink.posted == 0
    assert f"HTTP {status}" in delivery.detail and named in delivery.detail
    assert "secret" not in delivery.detail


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
    assert "out-of-date" in refused.detail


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


# -- an evacuation cannot be filtered out, and one identifier has one content ---------------------


@pytest.mark.parametrize("stage", [(0.0, 0.01), (0.1, 0.4), (0.6, 1.9), None])
def test_an_evacuation_is_never_labelled_below_severe(
    stage: tuple[float, float] | None, validator: CapValidator
) -> None:
    """A relay that passes on only Extreme and Severe used to drop an order to evacuate."""
    payload = _arriving((10.0, 30.0), damming=_damming()).model_dump(mode="json")
    peak = payload["transect_arrivals"][0]["peak_stage_m"]
    if stage is None:
        payload["transect_arrivals"][0]["peak_stage_m"] = None
    else:
        peak.update(low=stage[0], best=None, high=stage[1])
    message = _message(CascadeForecast.model_validate(payload), 0.0, validator)
    for info in message.info:
        if "Evacuate" in info.response_type:
            assert info.severity == "Severe"
            rule = info_parameter(info, "serac:severity_rule") or ""
            assert "ASSUMPTION" in rule and "Evacuate" in rule
    assert "Evacuate" in message.info[0].response_type
    # Nothing else is raised: an Exercise orders nobody to leave.
    payload["confidence_tier"] = "low"
    exercise = _message(CascadeForecast.model_validate(payload), 0.0, validator).info[0]
    assert exercise.severity not in ("Severe", "Extreme")


@pytest.mark.parametrize(
    ("probability", "announced"), [(1e-12, False), (0.009, False), (0.01, True)]
)
def test_a_dam_too_improbable_to_announce_is_still_reported(
    probability: float, announced: bool, validator: CapValidator
) -> None:
    """1e-12 used to keep a public message alive for the whole breach window."""
    dam = _damming(probability=(0.0, probability))
    message = _message(_arriving((10.0, 30.0), damming=dam), 0.0, validator)
    assert (_surge(message) is not None) is announced
    info = message.info[0]
    assert f"{probability:g}" in (info_parameter(info, "serac:damming_probability") or "")
    if not announced:
        assert f"{probability:g}" in (info.description or "")
        assert "0.01" in (info.description or "") and "assum" in (info.description or "").lower()
        assert "too old" not in (info.description or "")
        with pytest.raises(CapGenerationError, match="stale forecast"):
            _message(_arriving((10.0, 30.0), damming=dam), 1440.0, validator)


def test_different_content_never_shares_an_identifier(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0), tier=ConfidenceTier.low)
    first = _message(forecast, 5.0, validator)
    messages = [
        first,
        _message(forecast, 5.0, validator, aoi_name="Elsewhere"),
        _message(forecast, 5.0, validator, expires_after=timedelta(hours=7)),
        _message(forecast, 5.0, validator, sender="other@serac.invalid"),
        _message(forecast, 5.0, validator, supersedes=[_xml(first)]),
        _cancel(_xml(first), validator, reason="One."),
        _cancel(_xml(first), validator, reason="Two."),
    ]
    assert len({m.identifier for m in messages}) == len(messages)
    for message in messages:
        assert f"<identifier>{message.identifier}</identifier>" in _xml(message)
        assert (message.note or "").startswith(f"Exercise {message.identifier}. ")
    # The same arguments still give the same message, signed or not.
    assert _message(forecast, 5.0, validator).xml == first.xml
    assert _message(forecast, 5.0, validator, private_key=KEY).identifier == first.identifier


def test_a_message_sent_before_its_forecast_was_issued_is_refused(validator: CapValidator) -> None:
    forecast = _arriving((10.0, 30.0))
    late = forecast.model_copy(update={"issued_utc": forecast.origin_time_utc + timedelta(hours=9)})
    with pytest.raises(CapGenerationError, match="issued_utc"):
        _message(late, 5.0, validator)


def test_an_arrival_no_calendar_can_hold_is_refused_not_a_crash(validator: CapValidator) -> None:
    """The one time without an upper limit: when a dam breaks (gap 287)."""
    damming = _damming()
    damming["breach_time_after_formation_min"].update(high=1e12)
    with pytest.raises(CapGenerationError, match="date"):
        _message(_arriving((10.0, 30.0), damming=damming), 5.0, validator)


def test_a_zoned_origin_that_skipped_validation_does_not_shift_arrivals(
    validator: CapValidator,
) -> None:
    """`model_copy(update=...)` runs no validator, and a zone changes its offset mid-window."""
    origin = datetime(2026, 10, 25, 1, 30, tzinfo=ZoneInfo("Europe/Zurich"))
    forecast = _arriving((120.0, 150.0), damming=_damming()).model_copy(
        update={"origin_time_utc": origin, "issued_utc": origin}
    )
    sent = origin.astimezone(UTC)
    message = build_alert(forecast, sent=sent, validator=validator).message
    assert message.info[0].onset == datetime(2026, 10, 25, 1, 30, tzinfo=UTC)
    surge = _surge(message)
    assert surge is not None and surge.onset == sent + timedelta(minutes=35)
    eta = info_parameter(message.info[0], "serac:eta_utc_earliest:fictional-transect-0")
    assert eta == "2026-10-25T01:30:00+00:00"


def test_a_surge_headline_keeps_its_time_however_many_places_it_names(
    validator: CapValidator,
) -> None:
    dam = _damming()
    dam["secondary_surges"] = [
        {**dam["secondary_surges"][0], "transect_id": f"a-very-long-fictional-transect-{i}"}
        for i in range(8)
    ]
    surge = _surge(_message(_arriving((10.0, 30.0), damming=dam), 0.0, validator))
    assert surge is not None
    assert "2000-01-01 00:35 UTC" in (surge.headline or "") and "0.05-0.4" in (surge.headline or "")


# -- one rule for what is in force ----------------------------------------------------------------


@pytest.mark.parametrize("case", ["in force", "expired", "stale", "future", "part", "cancel"])
def test_a_message_read_back_from_its_xml_is_judged_like_the_one_that_was_sent(
    case: str, validator: CapValidator
) -> None:
    """`verify` reads the XML and the HTTP sink holds the model, so both must give one answer."""
    forecast = _arriving((10.0, 30.0), damming=_damming(), tier=ConfidenceTier.low)
    if case == "stale":
        forecast = forecast.model_copy(update={"damming": None})
    elif case == "part":  # a flow still possible after the surge block has expired
        forecast = _arriving((10.0, 360.0), damming=_damming(), tier=ConfidenceTier.low)
    message = _message(forecast, 240.0 if case == "stale" else 5.0, validator)
    now = message.sent
    if case == "expired":
        now += timedelta(days=400)
    elif case == "future":
        now -= timedelta(hours=1)
    elif case == "part":
        ends = [info.expires for info in message.info if info.expires is not None]
        assert len(ends) == 2 and min(ends) < max(ends)
        now = min(ends)
    elif case == "cancel":
        message = _cancel(_xml(message), validator, private_key=None)
        now = message.sent + timedelta(days=400)

    sent, read = currency_of(message, now), currency_of(read_message(_xml(message).encode()), now)
    assert (read.in_force, read.reason, read.dated) == (sent.in_force, sent.reason, sent.dated)
    assert [lapse for _, lapse in read.blocks] == [lapse for _, lapse in sent.blocks]
    assert sent.in_force is (case in ("in force", "part", "cancel"))
    assert bool(sent.reason) is not sent.in_force
