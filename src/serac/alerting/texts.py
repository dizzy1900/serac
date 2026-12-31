"""Warning texts that a person supplies: other languages, and where to go (ADR-0036, proposed).

serac writes English and knows no safe place. This module puts into a `Test` message what a file
holds, word for word, and says in the message what the file lacks. It never translates, completes,
shortens or guesses a text, and serac ships no such file.

What the file must look like is `WarningTexts`. It is refused as a whole when any text has no
named checker, repeats another, still holds a placeholder or could pass for two lines. What cannot
be checked here: that the named person exists and did check, that the text is in the language it
claims, that nobody changed it afterwards, and that the route is safe. `serac:texts_sha256` in the
message says which file was used, so that somebody can go and ask.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from serac.domain.cap import CAPInfo, CAPKeyValue
from serac.errors import SeracError

Hazard = Literal["flow", "surge"]

SERAC_LANGUAGE = "en-US"
"""The language serac writes itself. A file may add routes to it, not replace its words."""

HEADLINE_LIMIT = 160
TEST_MARK = "TEST:"
NO_NAMED_PLACE = "places this forecast does not name"
UNDER_TEST = "TEXT UNDER TEST, NOT TO BE FOLLOWED:"

_BLANK = re.compile(
    r"\W*(todo|tb[acd]|to be (confirmed|added|decided)|none|null|unknown|n/?a|same as above|"
    r"nobody|someone|anonymous|test|x+|\?+|\([^()]*\))\W*",
    re.IGNORECASE,
)
"""A whole text that stands for no text."""

_TEMPLATE = re.compile(
    r"[<>{}\[\]$]|%\(|\b(TODO|TB[ACD]|FIXME)\b|(?i:\bx{3,}\b|lorem ipsum|\binsert\b.*\bhere\b)"
)
_LOOKS_EMPTY = "\u034f\u115f\u1160\u2800\u3164\uffa0"
"""Characters that show nothing although Unicode does not class them as invisible."""

_TOOL = re.compile(
    r"^\W*(claude|serac|ai|a\.i|mt|llm|bot|robot|machine|software|gemini|mistral|grok|bing|"
    r"(llama|opus|sonnet|haiku|fable)[ \d.]*|me|name|checker|person|translator)\W*$|"
    r"claude[ -]?(code|opus|sonnet|haiku|fable|\d)|anthropic|openai|gpt|google|copilot|deepseek|"
    r"chatbot|nllb|\bdeepl\b|\btranslate\b|translation|language model",
    re.IGNORECASE,
)
"""Common tools, named by carelessness. No list is complete, and none can catch a lie."""


class TextsError(SeracError):
    """The file of texts cannot be used, or not for this message."""


def _text(value: str) -> str:
    """One paragraph of finished text. A line break could pass for the text of another place."""
    if value != value.strip() or not any(c.isalpha() for c in value):
        raise ValueError("is blank, has no letters, or starts or ends with a space")
    for char in value:
        # Joiners (U+200C, U+200D) are part of correct spelling in several scripts.
        if (
            unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp", "Co", "Cs", "Cn")
            and (char not in "\u200c\u200d")
        ) or char in _LOOKS_EMPTY:
            raise ValueError(f"holds a line break or an invisible character (U+{ord(char):04X})")
    if _BLANK.fullmatch(value) or _TEMPLATE.search(value):
        raise ValueError("looks like a template that nobody filled in")
    return value


def _person(value: str) -> str:
    _text(value)
    if _TOOL.search(value):
        raise ValueError(f"{value!r} is not the name of a person who checked the text")
    return value


def _day(value: object) -> object:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("a date is written as YYYY-MM-DD")
    return value


def _said_yes(value: object) -> object:
    if value is not True:  # Literal[True] alone would take 1, because 1 == True
        raise ValueError("has to be true")
    return value


def _same_to_a_reader(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


FinishedText = Annotated[str, AfterValidator(_text)]
PersonName = Annotated[str, AfterValidator(_person)]
SaidYes = Annotated[Literal[True], BeforeValidator(_said_yes)]
Language = Annotated[str, Field(pattern=r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2})?$")]


class _Checked(BaseModel):
    """Every text carries who checked it. All fields are required on purpose."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    hazard: Hazard
    language: Language
    checked_by: PersonName
    checked_on: Annotated[date, BeforeValidator(_day), Field(strict=False)]


class MessageText(_Checked):
    """What one hazard's block says in one language."""

    event: FinishedText
    headline: FinishedText
    instruction: FinishedText
    area: FinishedText
    """What the area is called; serac's own description of it is in English."""

    test_notice: FinishedText
    """"This is a test, do nothing" in this language. Without it nobody could tell."""

    no_route_notice: FinishedText
    """"For places not named here, no checked way out is known", or the like. Shown when a place
    that is warned has no route in this language: its people must not follow another place's."""

    checker_is_a_person_who_reads_this_language: SaidYes

    @model_validator(mode="after")
    def _fits(self) -> Self:
        if self.language == SERAC_LANGUAGE:
            raise ValueError("serac writes the English text itself; a file may only add routes")
        if len(self.shown_headline) > HEADLINE_LIMIT:
            raise ValueError(
                f"'{TEST_MARK} test_notice headline' has {len(self.shown_headline)} characters, "
                f"over {HEADLINE_LIMIT}. serac does not shorten a text somebody checked"
            )
        return self

    @property
    def shown_headline(self) -> str:
        return f"{TEST_MARK} {self.test_notice} {self.headline}"


class RouteText(_Checked):
    """Where people at one place go, for one hazard, in one language."""

    transect_id: str = Field(min_length=1)
    place: FinishedText
    text: FinishedText
    checker_is_a_person_who_knows_the_place: SaidYes


class WarningTexts(BaseModel):
    """The whole file. Not a published contract: serac reads it and publishes nothing from it."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    format: Literal["serac-warning-texts/1"]
    provenance: Literal["people", "synthetic"]
    aoi_id: str = Field(min_length=1)
    languages_wanted: list[Language] = Field(min_length=1)
    """What the people there read. One without a text is named in the message."""

    messages: list[MessageText]
    routes: list[RouteText]

    @model_validator(mode="after")
    def _no_doubt_which_text(self) -> Self:
        wanted = self.languages_wanted
        _once("languages_wanted", wanted)
        _once("messages", [(m.hazard, m.language) for m in self.messages])
        _once("routes", [(r.hazard, r.language, r.transect_id) for r in self.routes])
        # One name means one place in every block, or a reader sees two ways for one name.
        _once(
            "places",
            [
                name
                for _, name in {
                    (r.transect_id, (r.language, _same_to_a_reader(r.place))) for r in self.routes
                }
            ],
        )
        if other := [n for n in wanted if n.split("-")[0] in ("en", "eng") and n != SERAC_LANGUAGE]:
            raise ValueError(f"write {SERAC_LANGUAGE} for English, not {other}")
        used = {t.language for t in (*self.messages, *self.routes)}
        if extra := sorted(used - {*wanted, SERAC_LANGUAGE}):
            raise ValueError(f"texts in {extra}, which languages_wanted does not name")
        return self


def _once(what: str, keys: Sequence[object]) -> None:
    if repeated := {str(k) for k in keys if keys.count(k) > 1}:
        raise ValueError(f"{what}: given twice, so nobody can tell which counts: {repeated}")


def _no_repeated_key(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """JSON lets a key appear twice and keeps the last one in silence."""
    _once("keys", [key for key, _ in pairs])
    return dict(pairs)


def read_texts(document: bytes) -> WarningTexts:
    """The file as `WarningTexts`, or a refusal of all of it."""
    try:
        raw = json.loads(document.decode("utf-8"), object_pairs_hook=_no_repeated_key)
        return WarningTexts.model_validate(raw)
    except (ValidationError, ValueError, RecursionError) as exc:
        raise TextsError(f"the file of warning texts is refused: {exc}") from exc


@dataclass(frozen=True)
class Block:
    """One of serac's own `info` blocks, and the places it still warns."""

    hazard: Hazard
    info: CAPInfo
    places: list[str]


def add_texts(
    blocks: Sequence[Block], document: bytes, *, status: str, aoi_id: str, sent: datetime
) -> list[CAPInfo]:
    """serac's blocks with routes added, then one block per language and hazard that has a text.

    English comes first, unchanged but for the routes and the marks. Only for `status=Test`: a text
    that nobody has tried on the people it is for has no business in any other message.
    """
    if status != "Test":
        raise TextsError(f"supplied texts go into Test messages only, and this one is {status}")
    texts = read_texts(document)
    if texts.aoi_id != aoi_id:
        raise TextsError(f"the texts are for {texts.aoi_id!r}, and the forecast is for {aoi_id!r}")
    latest = (sent + timedelta(hours=14)).date()  # it may already be tomorrow where they live
    if late := [t for t in (*texts.messages, *texts.routes) if t.checked_on > latest]:
        raise TextsError(f"a text says it was checked on {late[0].checked_on}, after this message")
    source = _source(texts, document)
    languages = [name for name in texts.languages_wanted if name != SERAC_LANGUAGE]
    english: list[CAPInfo] = []
    others: list[CAPInfo] = []
    for block in blocks:
        marks: list[CAPKeyValue] = []
        shown_in: list[str] = []
        for language in languages:
            text = next(
                (m for m in texts.messages if (m.hazard, m.language) == (block.hazard, language)),
                None,
            )
            if text is None:
                reason = "the file has no checked text in this language for this block"
            elif block.hazard == "flow" and not block.places:
                reason = "withheld: the text warns of a flow, and none is due at a named place"
            else:
                others.append(_translated(block, text, texts, source))
                shown_in.append(language)
                continue
            marks.append(CAPKeyValue(value_name=f"serac:text_missing:{language}", value=reason))
        english.append(_english(block, texts, source + marks, shown_in))
    return english + others


def _source(texts: WarningTexts, document: bytes) -> list[CAPKeyValue]:
    digest = hashlib.sha256(document).hexdigest()
    return [
        CAPKeyValue(value_name="serac:texts_sha256", value=digest),
        CAPKeyValue(value_name="serac:texts_provenance", value=texts.provenance),
    ]


def _routes(
    block: Block, language: str, texts: WarningTexts
) -> tuple[list[str], list[CAPKeyValue], list[str]]:
    """`place: text` for each place still warned, a mark for each, and those without a route."""
    lines: list[str] = []
    marks: list[CAPKeyValue] = []
    without: list[str] = []
    known = {
        r.transect_id: r for r in texts.routes if (r.hazard, r.language) == (block.hazard, language)
    }
    for transect in dict.fromkeys(block.places):
        if route := known.get(transect):
            lines.append(f"{route.place}: {route.text}")
            name, value = "route_checked_on", route.checked_on.isoformat()
            marks.append(CAPKeyValue(value_name=f"serac:{name}:{language}:{transect}", value=value))
        else:
            without.append(transect)
    if not block.places:
        without.append(NO_NAMED_PLACE)
    marks += [
        CAPKeyValue(
            value_name=f"serac:route_missing:{language}:{transect}",
            value="the file has no checked route or safe place for this",
        )
        for transect in without
    ]
    return lines, marks, without


def _english(
    block: Block, texts: WarningTexts, parameters: list[CAPKeyValue], shown_in: list[str]
) -> CAPInfo:
    """serac's block, the English routes, and everything that is missing in any language."""
    lines, marks, without = _routes(block, SERAC_LANGUAGE, texts)
    for language in shown_in:
        marks += [m for m in _routes(block, language, texts)[1] if "route_missing" in m.value_name]
    unused = [
        f"{r.language} {r.transect_id}"
        for r in texts.routes
        if r.hazard == block.hazard
        and (r.transect_id not in block.places or r.language not in (SERAC_LANGUAGE, *shown_in))
    ]
    if unused:
        why = "not warned in this block, misspelt, or in a language whose text is missing: "
        marks.append(CAPKeyValue(value_name="serac:routes_unused", value=why + ", ".join(unused)))
    instruction = [block.info.instruction or ""]
    if lines:
        instruction += [UNDER_TEST, *lines]
    if without:
        instruction.append(f"No checked route or safe place is given for: {', '.join(without)}")
    return block.info.model_copy(
        update={
            "instruction": "\n".join(instruction),
            "parameter": [*block.info.parameter, *parameters, *marks],
        }
    )


def _translated(
    block: Block, text: MessageText, texts: WarningTexts, source: list[CAPKeyValue]
) -> CAPInfo:
    """The block in another language: same times, urgency and polygon, and only supplied words.

    It has no `description`: serac's is in English. `serac:text_scope` says so.
    """
    lines, marks, without = _routes(block, text.language, texts)
    if without:
        lines.append(text.no_route_notice)
    parameters = [
        *source,
        CAPKeyValue(value_name="serac:text_checked_on", value=text.checked_on.isoformat()),
        CAPKeyValue(
            value_name="serac:text_scope",
            value=f"arrival times, probabilities and rules are only in the {SERAC_LANGUAGE} block",
        ),
        *marks,
    ]
    return block.info.model_copy(
        update={
            "language": text.language,
            "event": text.event,
            "headline": text.shown_headline,
            "description": None,
            "instruction": "\n".join([f"{TEST_MARK} {text.test_notice}", text.instruction, *lines]),
            "parameter": parameters,
            "area": [a.model_copy(update={"area_desc": text.area}) for a in block.info.area],
        }
    )
