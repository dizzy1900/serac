"""A lock: which forecasts give only a share of simulations, so that no alert or loss reads them.

A v2 runout forecast lists each place that **at least one** of its simulations reached. Alerting and
avoided loss take a listed place for one the flow will reach. Until the owner has decided how an
alert speaks of a chance (ADR-0019, decision 10 and "What alerting would need"), both refuse such a
forecast as a whole. Nothing here words an alert, and nothing leaves out a place.

`why_chance_only` looks for any one of several marks, because a file can lose some of them on its
way: the two fields, the name of the forecaster, the source that each of its ranges names, and the
sentences that it writes. The version of the contract is not asked. **Limit:** a file from which
somebody took every mark is not recognised here. `serac.domain.door` then refuses it, unless it
bears the name of a forecaster that is known there.

This module defines no contract and imports no model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import Any

from serac.domain.forecast import CascadeForecast

ENSEMBLE_FORECASTER_NAME = "serac-swe-voellmy-ensemble"
"""The v2 forecaster. `serac.models.runout.ensemble_forecast` takes its name from here."""
ENSEMBLE_SOURCE_REF = "serac-swe-voellmy-ensemble-v2"
"""The source that every range of a v2 forecast names."""
_DESIGN_PRIOR_NAME = "serac-swe-voellmy-ensemble-prior"
"""`serac.cascade.prior`, which is older and no v2 forecast."""

CHANCE_FIELDS = ("transect_reach", "volume_classes")

SENTENCES = (
    "no model-error term. each arrival and depth interval is the spread of",
    "there is no allowance for model error",
    "the ensemble behind this forecast was generated to test the software",
    "prior the members were drawn from:",
    "members used: ",
    "is the first depth above",
    "no chance of arrival is given: the flow was seen at the last place",
    "no second bed has been tried:",
    "on the design's second bed, reach within the horizon",
    "known directions of bias. late: the release starts at rest",
    "mobility regimes: a is mu below",
    "share of members arriving within",
    "the volumes of the members used: an input, not an estimate",
    "a new draw from the same volumes",
    "a new draw could miss each end",
    "the failed members could hold every rank",
    "the share of members whose deposit",
)
"""Words that only the v2 forecaster writes, in lower case. A test holds each part of a forecast of
it against this list, and every older forecast too."""


def why_chance_only(forecast: CascadeForecast) -> list[str]:
    """Each mark by which this is a forecast of chances only. Empty for every other forecast."""
    found = [
        f"it has the field {name}"
        for name in CHANCE_FIELDS
        # a field that is there and empty was written by something that knows it
        if getattr(forecast, name) is not None or name in forecast.model_fields_set
    ]
    name = _letters(forecast.model.name)
    if _letters(ENSEMBLE_FORECASTER_NAME) in name and name != _letters(_DESIGN_PRIOR_NAME):
        found.append(f"its model is {forecast.model.name}")
    texts = [
        " ".join(text.casefold().split())
        for text in _texts(forecast.model_dump(mode="json", warnings=False))
    ]
    if any(ENSEMBLE_SOURCE_REF in text for text in texts):
        found.append(f"a number in it names the source {ENSEMBLE_SOURCE_REF}")
    if any(sentence in text for sentence in (*SENTENCES, *CHANCE_FIELDS) for text in texts):
        found.append("it holds sentences that only the ensemble forecaster writes")
    return found


def _letters(name: str) -> str:
    """Letters and digits alone: case, width and hyphens do not count."""
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKC", name).casefold())


def _texts(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _texts(value)
