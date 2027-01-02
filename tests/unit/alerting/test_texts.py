"""Supplied warning texts: nothing unchecked gets in, and without a file nothing changes.

The language is `qaa`, which ISO 639 reserves for private use, and the texts are nonsense about the
fictional check forecast: provenance synthetic, no translation and no route of any real place.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from serac.adapters.cap.cap12 import read_message
from serac.alerting.currency import currency_of, info_parameter
from serac.alerting.example import check_forecast
from serac.alerting.generator import CapGenerationError, build_alert
from serac.alerting.texts import TextsError, read_texts
from serac.cli_alerting import app
from serac.domain.cap import CAPMessage
from serac.domain.forecast import ConfidenceTier, ModelProvenance
from serac.validation.cap import CapValidator

SYNTHETIC: dict[str, Any] = {
    "format": "serac-warning-texts/1",
    "provenance": "synthetic",
    "aoi_id": "fictional-check-aoi",
    "languages_wanted": ["qaa", "qab"],
    "messages": [
        {
            "hazard": hazard,
            "language": "qaa",
            "event": f"qaa event {hazard}",
            "headline": f"qaa headline {hazard}",
            "instruction": f"qaa instruction {hazard}",
            "area": "qaa area",
            "test_notice": "qaa test notice.",
            "no_route_notice": "qaa nothing known for other places.",
            "checked_by": "Fictional Checker-Zero",
            "checked_on": "1999-12-01",
            "checker_is_a_person_who_reads_this_language": True,
        }
        for hazard in ("flow", "surge")
    ],
    "routes": [
        {
            "hazard": "flow",
            "language": language,
            "transect_id": f"fictional-transect-{place}",
            "place": f"{language} place {place}",
            "text": f"{language} fictional route {place}",
            "checked_by": "Fictional Walker-Zero",
            "checked_on": "1999-12-02",
            "checker_is_a_person_who_knows_the_place": True,
        }
        for language, place in (("qaa", "a"), ("qaa", "b"), ("en-US", "a"))
    ],
}


@pytest.fixture
def validator(repo_root: Path) -> CapValidator:
    return CapValidator(repo_root / "contracts" / "vendor" / "cap" / "CAP-v1.2.xsd")


def _build(
    validator: CapValidator, texts: Any = None, *, hours: float = 0, **kwargs: Any
) -> CAPMessage:
    forecast = check_forecast(**kwargs)
    document = None if texts is None else json.dumps(texts).encode()
    sent = forecast.issued_utc + timedelta(hours=hours)
    return build_alert(forecast, sent=sent, validator=validator, texts=document).message


@pytest.mark.usefixtures("may_say_actual")
@pytest.mark.parametrize(
    ("kwargs", "hours", "sha256"),
    [
        ({}, 0, "beaf6b0c676f723971fceb051c5a3601d131107e969ea266563fd71545b4b6d8"),
        ({}, 1, "af1943353fc19e04ad0e5239ef88a14c06d0ed26125c8563997d98ec2b471901"),
        ({}, 3, "968aada3f5ca9b6047fc1761a2c214a8d6cbd5286d21cb45a133abbf264b9241"),
        ({}, 240, "44bdcdc87a1b667520ba7067e55e368e9d5c24b2422a201f243ac6d9ebedd1cf"),
        (
            {"with_footprint": False},
            0,
            "2c9b88e787d6af751cd030704eb63a22bef1cc88ac7f874e8c149839e480216b",
        ),
        (
            {"provenance": ModelProvenance.surrogate, "confidence_tier": ConfidenceTier.low},
            0,
            "6f44157708f0ee9e0c5003dabd53bef53dcfc79bca3f120b5717dd0359f959d9",
        ),
        (
            {"provenance": ModelProvenance.simulator, "confidence_tier": ConfidenceTier.high},
            0,
            "19b181dec551c0b990037ef2cd9c54b36cb355f469c05d69f39bb365219bfadc",
        ),
    ],
)
def test_without_a_file_the_xml_is_byte_for_byte_what_it_was(
    kwargs: dict[str, Any], hours: float, sha256: str, validator: CapValidator
) -> None:
    """Digests of generator 0.7.0. Those of 0.6.0 all still held with its changes (ADR-0061) in
    place, and only the new number, which each message carries, renewed them: git has them. The two
    sent after the flow was over then changed once more: they name the places it was given for.
    """
    xml = _build(validator, hours=hours, **kwargs).xml
    assert xml is not None
    assert hashlib.sha256(xml.encode()).hexdigest() == sha256


def test_one_block_per_language_and_hazard_in_the_supplied_words(validator: CapValidator) -> None:
    plain, message = _build(validator), _build(validator, SYNTHETIC)
    assert message.status == "Test"
    assert [i.language for i in message.info] == ["en-US", "en-US", "qaa", "qaa"]
    flow, surge = message.info[2:]
    assert flow.headline == "TEST: qaa test notice. qaa headline flow"
    assert flow.instruction == (
        "TEST: qaa test notice.\nqaa instruction flow\n"
        "qaa place a: qaa fictional route a\nqaa place b: qaa fictional route b"
    )
    assert surge.event == "qaa event surge"
    assert flow.description is None and surge.description is None
    for own, other in zip(plain.info, message.info[2:], strict=True):
        same = ("urgency", "severity", "certainty", "onset", "expires", "response_type")
        assert [getattr(own, n) for n in same] == [getattr(other, n) for n in same]
        assert own.area[0].polygon == other.area[0].polygon
        assert other.area[0].area_desc == "qaa area"
    # serac's own words stay as they were, in front.
    for own, now in zip(plain.info, message.info, strict=False):
        assert (now.headline, now.description) == (own.headline, own.description)
        assert now.parameter[: len(own.parameter)] == own.parameter
        assert (now.instruction or "").startswith(own.instruction or "?")
    assert message.xml is not None
    assert "Fictional Checker" not in message.xml  # the name stays in the file
    read = read_message(message.xml.encode())
    assert currency_of(read, message.sent).in_force


def test_what_the_file_lacks_is_named_in_the_message(validator: CapValidator) -> None:
    english_flow, english_surge, flow, surge = _build(validator, SYNTHETIC).info
    for block in (english_flow, english_surge):
        assert info_parameter(block, "serac:text_missing:qab")
        assert info_parameter(block, "serac:text_missing:qaa") is None
        assert info_parameter(block, "serac:texts_provenance") == "synthetic"
    assert info_parameter(english_flow, "serac:route_missing:en-US:fictional-transect-b")
    assert "is given for: fictional-transect-b" in (english_flow.instruction or "")
    assert info_parameter(flow, "serac:route_missing:qaa:fictional-transect-b") is None
    # A route checked for the flow is never offered for the later surge.
    assert info_parameter(surge, "serac:route_missing:qaa:fictional-transect-b")
    assert "fictional route" not in (surge.instruction or "")


def test_a_route_missing_in_one_language_is_told_to_its_reader_and_to_the_operator(
    validator: CapValidator,
) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    texts["routes"][1]["transect_id"] = "fictional-transect-B"  # a slip of the pen
    english, _, flow, _ = _build(validator, texts).info
    assert info_parameter(english, "serac:route_missing:qaa:fictional-transect-b")
    unused = info_parameter(english, "serac:routes_unused")
    assert unused is not None and "qaa fictional-transect-B" in unused
    assert (flow.instruction or "").endswith("\nqaa nothing known for other places.")
    full = _build(validator, SYNTHETIC).info[2]
    assert "nothing known" not in (full.instruction or "")


def test_a_text_checked_today_where_it_is_already_tomorrow_is_taken(
    validator: CapValidator,
) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    texts["messages"][0]["checked_on"] = "2000-01-02"  # sent 2000-01-01 at 18:30 UTC
    assert _build(validator, texts, hours=18.5).status == "Test"


def test_a_surge_at_no_named_place_says_that_no_route_is_given(validator: CapValidator) -> None:
    forecast = check_forecast()
    assert forecast.damming is not None
    damming = forecast.damming.model_copy(update={"secondary_surges": []})
    document = json.dumps(SYNTHETIC).encode()
    message = build_alert(
        forecast.model_copy(update={"damming": damming}),
        sent=forecast.issued_utc,
        validator=validator,
        texts=document,
    ).message
    surge = next(i for i in message.info if i.event == "qaa event surge")
    assert "qaa nothing known for other places." in (surge.instruction or "")


def test_a_place_that_is_no_longer_warned_gets_no_route(validator: CapValidator) -> None:
    message = _build(validator, SYNTHETIC, hours=2)  # a's hour of passage is over, b's is not
    flow = next(i for i in message.info if i.event == "qaa event flow")
    assert "qaa place b" in (flow.instruction or "")
    assert "qaa place a" not in (flow.instruction or "")


def test_an_out_of_date_forecast_gets_no_supplied_warning(validator: CapValidator) -> None:
    message = _build(validator, SYNTHETIC, hours=240)
    assert [i.language for i in message.info] == ["en-US"]
    assert "withheld" in (info_parameter(message.info[0], "serac:text_missing:qaa") or "")
    assert "fictional route" not in (message.info[0].instruction or "")


@pytest.mark.usefixtures("may_say_actual")
@pytest.mark.parametrize("tier", [ConfidenceTier.low, ConfidenceTier.high])
def test_only_a_test_message_takes_supplied_texts(
    tier: ConfidenceTier, validator: CapValidator
) -> None:
    with pytest.raises(CapGenerationError, match="Test messages only"):
        _build(validator, SYNTHETIC, provenance=ModelProvenance.simulator, confidence_tier=tier)


@pytest.mark.parametrize(
    ("where", "field", "value"),
    [
        *[("messages", "checked_by", v) for v in ("", " ", "Claude", "Google Translate", "AI")],
        *[("routes", "checked_by", v) for v in (None, "GPT-5", "TBD", "...")],
        *[("messages", "checked_by", v) for v in ("tbd", "a.i.", "Llama 3", "robot", "someone")],
        *[("routes", "text", v) for v in ("tbc", "N/A", "XXXX", "(place)", "$REFUGE", "\u3164")],
        ("routes", "text", "insert route here"),
        ("routes", "checked_on", 0),
        ("messages", "no_route_notice", ...),
        ("messages", "checked_by", ...),
        ("routes", "checked_on", ...),
        ("messages", "checked_on", "2030-01-01"),
        ("messages", "checker_is_a_person_who_reads_this_language", False),
        ("routes", "checker_is_a_person_who_knows_the_place", ...),
        ("messages", "test_notice", ...),
        ("messages", "headline", "q" * 160),
        ("messages", "instruction", "go to {refuge}"),
        ("messages", "instruction", "\u200b"),
        ("messages", "language", "en"),
        ("messages", "language", "en-US"),
        ("messages", "language", "QAA"),
        ("messages", "language", "qac"),
        ("messages", "note", "x"),
        ("routes", "text", "up\nqaa place b: down"),
        ("routes", "text", "up\u2028qaa place b: down"),
        ("routes", "text", "\u202epu"),
        ("routes", "transect_id", "fictional-transect-b"),
        ("routes", "place", "QAA place b"),
        ("routes", "language", "qac"),
    ],
)
def test_a_file_with_one_bad_text_is_refused_whole(
    where: str, field: str, value: Any, validator: CapValidator
) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    if value is ...:
        del texts[where][0][field]
    else:
        texts[where][0][field] = value
    # The refusal names the entry or the list, so it is this fault that was found and no other.
    with pytest.raises(CapGenerationError, match=rf"{where}|{field}|checked on|texts in|places"):
        _build(validator, texts)


@pytest.mark.parametrize(
    "name", ["Claude Fictional", "MT Fictional", "Deeplal F.", "F. (translator)"]
)
def test_a_persons_name_that_looks_like_a_tool_is_taken(name: str, validator: CapValidator) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    texts["messages"][0]["checked_by"] = name
    texts["routes"][0]["checked_by"] = name
    assert _build(validator, texts).status == "Test"


def test_one_name_for_two_places_is_refused_across_hazards(validator: CapValidator) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    second = {**texts["routes"][1], "hazard": "surge", "place": "QAA  place a"}
    texts["routes"].append(second)
    with pytest.raises(CapGenerationError, match="places"):
        _build(validator, texts)


@pytest.mark.parametrize("language", ["en-GB", "eng"])
def test_english_has_one_name(language: str, validator: CapValidator) -> None:
    texts = copy.deepcopy(SYNTHETIC)
    texts["languages_wanted"].append(language)
    with pytest.raises(CapGenerationError, match="write en-US"):
        _build(validator, texts)


def test_texts_for_another_valley_and_a_repeated_key_are_refused(validator: CapValidator) -> None:
    with pytest.raises(CapGenerationError, match="the texts are for"):
        _build(validator, {**SYNTHETIC, "aoi_id": "another-aoi"})
    forecast = check_forecast()
    twice = json.dumps(SYNTHETIC).replace('"text":', '"text": "first", "text":', 1).encode()
    for document in (twice, b"", b"[]", b"\xff"):
        with pytest.raises(CapGenerationError, match="refused"):
            build_alert(forecast, sent=forecast.issued_utc, validator=validator, texts=document)


def test_the_command_writes_a_file_and_will_not_send_it(tmp_path: Path, repo_root: Path) -> None:
    texts = tmp_path / "texts.json"
    texts.write_text(json.dumps(SYNTHETIC), encoding="utf-8")
    command = ["cap", "--repo", str(repo_root), "--out-dir", str(tmp_path / "out")]
    command += ["--no-sign", "--texts", str(texts)]
    done = CliRunner().invoke(app, command)
    assert done.exit_code == 0, done.output
    assert "[qaa] qaa event flow: supplied text" in done.output
    assert "serac:text_missing:qab" in done.output
    refused = CliRunner().invoke(
        app, [*command, "--sink", "http", "--endpoint", "https://example.invalid", "--send"]
    )
    assert refused.exit_code == 2
    assert "file sink only" in refused.output


def test_the_page_prints_the_message_as_the_generator_writes_it(
    repo_root: Path, validator: CapValidator
) -> None:
    page = (repo_root / "docs" / "WARNING_MESSAGE.md").read_text(encoding="utf-8")
    first = _build(validator, hours=2 / 60).info[0]
    for text in (first.headline, first.description, first.instruction):
        assert text is not None
        assert text in page


@pytest.mark.parametrize("value", [False, None, 1, 1.0, "true"])
def test_only_a_plain_true_says_that_a_person_checked(value: object) -> None:
    for part, flag in (
        ("messages", "checker_is_a_person_who_reads_this_language"),
        ("routes", "checker_is_a_person_who_knows_the_place"),
    ):
        file = copy.deepcopy(SYNTHETIC)
        file[part][0][flag] = value
        with pytest.raises(TextsError, match=flag):
            read_texts(json.dumps(file).encode())
