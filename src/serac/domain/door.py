"""What both doors out of serac ask of a forecast before anything is said from it (ADR-0061).

The doors are the CAP alert (`serac.alerting.generator`) and the avoided-loss figure
(`serac.cascade.compute`). A valid `CascadeForecast` can still be one from which a false sentence
would follow. `why_unusable` names each reason, and both doors then refuse the whole forecast: no
place is left out and no number is mended. Whether a forecast gives only chances is asked before
this, by `serac.domain.chance_only`.

No rule here holds a number that somebody chose. This module defines no contract and imports no
model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import Any

from serac.domain.forecast import (
    FORECAST_CONTRACT_VERSION,
    LONGEST_SIMULATION_MIN,
    CascadeForecast,
    ModelProvenance,
)

PRIOR_FORECASTER = "serac-swe-voellmy-ensemble-prior"
"""`serac.cascade.prior`. It is no forecast, and says so. With a depth it is refused."""

KNOWN_FORECASTERS = frozenset(
    {
        "serac-swe-voellmy-surrogate",
        PRIOR_FORECASTER,
        "serac-fictional-check",
        "serac-example-stub",
    }
)
"""The makers of forecasts whose listed places somebody has looked at, by exact name.

Both doors take a listed place for one that the flow reaches. A forecaster may mean something else
by its list, as the v2 one does, and nothing in the file has to say so. So one that is not here is
refused. Adding a name is a decision for a person: it says that a listed place is a reached one."""

MADE_UP = re.compile(
    r"(?<![^\W_])(synthetic(?![\s_-]*aperture)|fictional|fictitious)", re.IGNORECASE
)
"""Synthetic aperture radar is a real instrument, and a forecast may well name it as its source."""

LOOKS_EMPTY = "\u034f\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0\ufffc\U0001d159"
"""Characters that show nothing although Unicode does not class them as invisible."""

_VERSION = re.compile(r"[A-Za-z0-9._+-]+")


def hidden_character(text: str) -> str | None:
    """The first line break, control or invisible character, as `U+XXXX`, or None."""
    for char in text:
        # Joiners (U+200C, U+200D) are part of correct spelling in several scripts.
        if (
            unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp", "Co", "Cs", "Cn")
            and char not in "\u200c\u200d"
        ) or char in LOOKS_EMPTY:
            return f"U+{ord(char):04X}"
    return None


def one_line(text: str) -> str | None:
    """Why `text` cannot stand inside a sentence of serac's, or None."""
    if found := hidden_character(text):
        return f"it holds a line break or an invisible character ({found})"
    if re.search(r"\s{2}", text):
        return "it holds more than one space in a row"
    if not any(c.isalnum() for c in text):
        return "it holds no letter and no digit"
    return None


def no_repeated_key(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """For `json.loads(object_pairs_hook=...)`. JSON lets a key appear twice and keeps the last."""
    keys = [key for key, _ in pairs]
    if repeated := sorted({k for k in keys if keys.count(k) > 1}):
        raise ValueError(f"keys: given twice, so nobody can tell which counts: {repeated}")
    return dict(pairs)


def why_unusable(forecast: CascadeForecast) -> list[str]:
    """Each reason why neither door may speak from this forecast. Empty when there is none."""
    problems: list[str] = []
    if _version(forecast.contract_version) > _version(FORECAST_CONTRACT_VERSION):
        problems.append(
            f"it is written for contract {forecast.contract_version}, and this program knows "
            f"{FORECAST_CONTRACT_VERSION}: its fields may mean something else"
        )
    model = forecast.model
    if model.name not in KNOWN_FORECASTERS:
        problems.append(
            f"nobody has said what the forecaster {model.name!r} means by the places it lists: "
            "only those a flow reaches, or also those it perhaps reaches"
        )
    if not _VERSION.fullmatch(model.version):
        problems.append(f"model.version {model.version!r} is not a version")
    if dry := [
        a.transect_id
        for a in forecast.transect_arrivals
        if a.peak_stage_m is not None and a.peak_stage_m.high <= 0
    ]:
        problems.append(
            f"it lets the flow arrive with a depth of zero at {', '.join(dry)}. A depth that is "
            "not known is null"
        )
    problems += _surge_problems(forecast)
    if (path := _hidden_made_up(forecast)) is not None:
        problems.append(
            f"{path} holds a word for made-up data, and neither the model's name nor the "
            "assumptions do, so a reader would not learn it"
        )
    return problems


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _surge_problems(forecast: CascadeForecast) -> list[str]:
    damming = forecast.damming
    if damming is None:
        return []
    problems: list[str] = []
    places = [(s.origin_chainage_km, s.transect_id) for s in damming.secondary_surges]
    if repeated := sorted({p for p in places if places.count(p) > 1}):
        problems.append(
            "it gives the same surge at one place twice, so nobody can tell which counts: "
            + ", ".join(f"{place} from km {km:g}" for km, place in repeated)
        )
    breach = damming.breach_time_after_formation_min
    dated = breach is not None and damming.secondary_surges and forecast.transect_arrivals
    if breach is None or not dated or damming.probability.high <= 0:
        return problems  # nothing dates a surge, and the alert says so
    if breach.high > LONGEST_SIMULATION_MIN:
        problems.append(
            f"it dates a dam breach up to {breach.high:g} min after the dam formed, and the "
            f"longest simulation ends after {LONGEST_SIMULATION_MIN:g} min, so nothing supports "
            "that time and an alert would last as long. A breach that nobody can date is null "
            "(`breach_time_after_formation_min`): the surge is then announced without a time"
        )
    return problems


def _hidden_made_up(forecast: CascadeForecast) -> str | None:
    """Where the forecast calls itself made up, when what goes out with it would not."""
    shown = [forecast.model.name, *forecast.assumptions]
    if forecast.model.provenance == ModelProvenance.stub or any(map(MADE_UP.search, shown)):
        return None
    dump = forecast.model_dump(mode="json", warnings=False)
    return next((path for path, text in _texts(dump, "") if MADE_UP.search(text)), None)


def _texts(node: Any, path: str) -> Iterator[tuple[str, str]]:
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _texts(value, f"{path}.{key}" if path else str(key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _texts(value, f"{path}[{index}]")
