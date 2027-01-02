"""The real CAP 1.2 generator: a `CascadeForecast` becomes a signed, XSD-valid alert.

This is what `serac.streaming.cap_stub` was a placeholder for. The stub stays in the tree
for golden-ratio tests and `--cap stub`. Replay and `serac stream run cap` default to
`serac.streaming.cap_stage`, which reuses the helpers below for detection-path messages
(always `status=Test` while no detector is validated) and calls `build_alert` for a
`CascadeForecast`. This module still owns the forecast-lane derivation rules.

Everything the message claims is derived from the forecast by a **stated rule**, and the rule
that fired is written into the message as a `parameter` so a recipient can see why it was
told what it was told:

* `status` comes from `confidence_tier` through `STATUS_BY_TIER`. A stub-provenance forecast
  is forced to `Test` whatever its tier says, and `unqualified` is `Test` by construction, so
  "a test tier still produces `status: Test`" is enforced twice.
* `scope` follows `status`: only an `Actual` message is `Public`. Test and Exercise messages
  are `Private`, addressed to the serac operators list, because an exercise that reaches the
  public is not an exercise.
* One alert carries up to two `info` blocks, because the two hazards differ in every field CAP
  puts on a block. The **primary flow** block may say `Evacuate`. The **dam-breach surge** block
  is conditional on a dam forming and then breaching, so it says `Prepare`, never `Evacuate`,
  and has its own certainty, onset and expiry. A possible surge therefore cannot keep an
  evacuation in force, and the end of the flow does not silence it. A dam at or above
  `SURGE_PROBABILITY_FLOOR` produces a block even when no surge transect is listed; one below it
  is only described in the text.
* `urgency`, `onset` and `expires` come from the modelled arrival windows **as seen from the
  send time**, never from origin. `expires` is never earlier than the latest arrival that block
  warns about.
* An arrival window says when the flow **front** arrives. Its end is not the end of the flow, so
  a transect stays in force for `PASSAGE_MARGIN` after it, with `urgency=Immediate`. serac never
  emits `urgency=Past` or `responseType=AllClear`: nothing it models can tell that a flow is over.
* A forecast with nothing left in force is *stale*. It can never be `Actual`: `build_alert`
  refuses. As a Test or Exercise it is sent with `responseType=None`, `urgency=Unknown`, a
  `serac:stale_forecast` parameter and a headline that starts `OUT-OF-DATE FORECAST`.
* `severity` comes from the largest modelled peak stage still to come through
  `SEVERITY_BY_STAGE_M` -- a threshold table that is an **assumption**, not a calibrated
  relation, and says so in `serac:severity_rule`. A transect with no modelled stage makes it
  `Unknown`, never low. A block that says `Evacuate` is never below `EVACUATION_SEVERITY`, so a
  relay that passes on only severe messages cannot drop an order to leave.
* `area` is emitted only when the forecast has a footprint or reaches a transect. A footprint
  becomes a CAP `polygon` (CAP orders vertices `lat,lon`, GeoJSON stores `lon,lat`); transects at
  risk become `geocode` entries. **No geometry is invented**: a forecast with neither gets no
  `area` and a `serac:area_absent` parameter. An `Actual` alert needs a polygon, because the
  geocodes are serac's own names and mean nothing to anybody else.
* A later message can replace an earlier one (`build_alert(..., supersedes=...)`, `Update`) or
  withdraw it (`build_cancel`, `Cancel`). Both take the earlier document itself and go through
  `read_own_alert`, because either one takes a warning away: serac withdraws only what it wrote.
  Nothing in the streaming lane does either by itself.
* A forecast that gives only shares of simulations (the v2 runout forecast) is refused as a whole:
  `ChanceOnlyForecastError`. It lists places that perhaps one simulation in hundreds reached, and
  the rules above would announce them as places the flow reaches (ADR-0019, decision 10).
* So is one from which a false sentence would follow (`serac.domain.door`): an unknown forecaster, a
  newer contract, a depth of zero where the flow arrives, a surge dated beyond every simulation.
* No input alone makes an `Actual` message: the forecaster must be on `MAY_SAY_ACTUAL`, which is in
  this file and empty (ADR-0061).
* Every transect arrival becomes `parameter` blocks: ETA, peak stage, and the lead time
  the alert actually delivers (arrival minus `sent`), each as its own low/best/high triple.

* Other languages and routes come only from a file a person supplies (`build_alert(..., texts=...)`,
  `serac.alerting.texts`), only into `Test` messages, and never from serac. Without the file the
  output is byte for byte what it was before that option existed.

Signing is optional at this layer and applied by `build_alert(..., private_key=...)`; an
unsigned message is still valid CAP and says nothing about who produced it.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from serac.adapters.cap.cap12 import read_header, read_message, read_sent_text, render
from serac.alerting.currency import STALE_PARAMETER
from serac.alerting.keys import public_key_fingerprint
from serac.alerting.signing import is_signed, sign_cap_xml, verify_cap_signature
from serac.alerting.texts import HEADLINE_LIMIT, Block, TextsError, add_texts
from serac.domain.cap import (
    CAPArea,
    CAPCertainty,
    CAPInfo,
    CAPKeyValue,
    CAPMessage,
    CAPResponseType,
    CAPScope,
    CAPSeverity,
    CAPStatus,
    CAPUrgency,
)
from serac.domain.chance_only import why_chance_only
from serac.domain.common import Range
from serac.domain.door import PRIOR_FORECASTER, one_line, why_unusable
from serac.domain.forecast import (
    CascadeForecast,
    ConfidenceTier,
    ModelProvenance,
    TransectArrival,
)
from serac.domain.geometry import MultiPolygon, Polygon
from serac.errors import SeracError
from serac.validation.cap import CapValidator

GENERATOR_NAME = "serac.alerting.generator"
GENERATOR_VERSION = "0.7.0"
HEADLINE_MORE = " [more]"
"""Ends a headline that had to be cut, so that nobody takes it for the whole message."""

DEFAULT_SENDER = "cap@serac.invalid"
OPERATOR_ADDRESSES = "serac-operators"
DEFAULT_EXPIRES_AFTER = timedelta(hours=6)
PASSAGE_MARGIN = timedelta(hours=1)
"""How long a transect stays in force after its arrival window closes. **An assumption**: the
window ends at the 95th percentile of the front's arrival, the peak follows the front, and no
forecast field says how long the flow lasts. A round number, not a modelled duration."""

UNDATED_FORECAST_VALID_FOR = DEFAULT_EXPIRES_AFTER
"""How long a hazard the forecast cannot date stays current. Nothing dates it, so the age of the
forecast is the only thing that can retire it."""

STATUS_BY_TIER: dict[ConfidenceTier, CAPStatus] = {
    ConfidenceTier.unqualified: "Test",
    ConfidenceTier.low: "Exercise",
    ConfidenceTier.medium: "Exercise",
    ConfidenceTier.high: "Actual",
}
"""Confidence tier -> CAP status.

`Actual` is reserved for `high`, which no serac model currently reaches: `RELEASE_STATUS.md`
records that nothing is validated against events, and a `low`-confidence surrogate that has
never been cross-validated against a simulator must not put `Actual` on the wire. `Exercise`
is the honest middle: a real message, addressed to operators, that no one should evacuate on.
"""

SEVERITY_BY_STAGE_M: tuple[tuple[float, CAPSeverity], ...] = (
    (5.0, "Extreme"),
    (2.0, "Severe"),
    (0.5, "Moderate"),
    (0.0, "Minor"),
)
"""Largest modelled peak stage -> CAP severity. **An assumption.**

These thresholds are not derived from a depth-consequence study for this corridor; none was
fetched. They are round numbers chosen so that a metre-scale stage is not called `Extreme`
and a five-metre stage is not called `Minor`. `serac:severity_rule` says so in the message.
"""

MAY_SAY_ACTUAL: frozenset[str] = frozenset()
"""The forecasters whose `high` tier may become an `Actual` message, by exact name. **Empty**: no
serac model is validated against events. The tier is a word in a file, and anybody can write it, so
it is not enough by itself. Only a person may add a name here, after a validation that names it."""

CERTAINTY_BY_TIER: dict[ConfidenceTier, CAPCertainty] = {
    ConfidenceTier.unqualified: "Unknown",
    ConfidenceTier.low: "Possible",
    ConfidenceTier.medium: "Likely",
    ConfidenceTier.high: "Likely",
}
"""Confidence tier -> CAP certainty. `Observed` is never emitted: serac forecasts, it does
not observe, and CAP 1.2 defines `Observed` as "determined to have occurred"."""

EXPECTED_ACTION_WITHIN_MIN = 60.0
"""CAP 1.2 section 3.2.2: `Expected` means action "SHOULD be taken soon (within next hour)"."""

EVACUATION_ALLOWANCE_MIN = 30.0
"""Minutes assumed to get clear of the river. **An assumption**: no evacuation study for any AOI
was fetched."""

IMMEDIATE_WITHIN_MIN = EXPECTED_ACTION_WITHIN_MIN + EVACUATION_ALLOWANCE_MIN
"""Minutes from sending to the earliest arrival at or below which urgency is `Immediate`.

`Expected` lets a reader wait up to an hour before starting to move. That is only safe when the
flow is further away than that hour plus the time needed to get clear, so anything nearer is
`Immediate`. `Future` is not used for the primary flow: relays drop it, and serac does not
re-send a message as the flow gets closer."""

EVACUATION_SEVERITY: CAPSeverity = "Severe"
"""The lowest severity a block that says `Evacuate` may carry. **An assumption.**

A shallow or unmodelled stage gives `Minor` or `Unknown`, and relays commonly pass on only
`Extreme` and `Severe`. Dropping `Evacuate` below some stage would hide the warning just as well,
and no study fetched says which stage is safe to stand in, so severity is raised instead."""

SURGE_PROBABILITY_FLOOR = 0.01
"""Upper dam probability below which a surge gets no block of its own. **An assumption**: a round
number, not a risk criterion. Without one, 1e-12 keeps a public message alive for the whole breach
window. The damming figure is not a calibrated probability either (RELEASE_STATUS.md, Known gap
47). The text and `serac:damming_probability` still give it."""

RESPONSE_BY_STATUS: dict[CAPStatus, list[CAPResponseType]] = {
    "Test": ["None"],
    "Exercise": ["Monitor"],
    "Actual": ["Evacuate", "Monitor"],
    "System": ["None"],
    "Draft": ["None"],
}

SURGE_RESPONSE_WHEN_ACTUAL: list[CAPResponseType] = ["Prepare", "Monitor"]
"""A surge that may never happen is never a reason to say `Evacuate`."""

SCOPE_BY_STATUS: dict[CAPStatus, CAPScope] = {
    "Test": "Private",
    "Exercise": "Private",
    "Actual": "Public",
    "System": "Private",
    "Draft": "Private",
}

NOT_VALIDATED_NOTE = (
    "serac has no model validated against events (RELEASE_STATUS.md). This message reports "
    "what a model produced; it is not evidence that the model is right."
)


NOT_AN_AUTHORITY_NOTE = (
    "serac is a modelling system, not an official warning authority for any jurisdiction."
)
PRIMARY_EVENT = "High-mountain rock-ice avalanche cascade forecast"
SURGE_EVENT = "Possible landslide-dam outburst flood"
STALE_MARKER = "OUT-OF-DATE FORECAST"


class CapGenerationError(SeracError):
    """The generator refused to produce a message, or produced one the XSD rejected."""


class ClockDisagreementError(CapGenerationError):
    """`sent` precedes the event or the forecast. Unlike the other refusals, waiting can cure it."""


class ChanceOnlyForecastError(CapGenerationError):
    """The forecast gives shares of simulations, and no rule says yet how an alert words a chance.

    `build_alert` refuses the whole forecast. It leaves out no place and sends nothing.
    """


class UnusableForecastError(CapGenerationError):
    """An alert from this forecast would say something false (`serac.domain.door`)."""


NOT_AN_ALL_CLEAR = (
    "This is not an all-clear. An earlier alert is neither confirmed nor withdrawn by this: see to "
    "it yourself (`serac alerting cancel`)."
)


def refuse_unusable(forecast: CascadeForecast) -> None:
    """ADR-0061. The whole forecast is refused, and the caller learns every reason."""
    problems = why_unusable(forecast)
    if forecast.model.name == PRIOR_FORECASTER:
        problems.append(
            "it is a design prior and no forecast of an event, so there is nothing to warn about"
        )
    if problems:
        raise UnusableForecastError(
            f"REFUSED, no alert was made from {forecast.forecast_id}: {'; '.join(problems)}. "
            f"{NOT_AN_ALL_CLEAR}"
        )


def refuse_chance_only(forecast: CascadeForecast) -> None:
    """ADR-0019, decision 10. First of all checks, so that no other refusal hides this one."""
    if marks := why_chance_only(forecast):
        raise ChanceOnlyForecastError(
            "REFUSED, no alert was made: this forecast lists every place that at least one "
            "simulation reached. An alert would announce each as a place the flow reaches, and no "
            "rule says yet how to word a chance (ADR-0019, decision 10). This is not an all-clear. "
            "An earlier alert is neither confirmed nor withdrawn by this: see to it yourself "
            f"(`serac alerting cancel`). Recognised because {'; '.join(marks)}"
        )


def identifier_stamp(when: datetime) -> str:
    """An instant in a form an identifier may contain."""
    return when.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def identifier_token(value: str) -> str:
    """Any string in a form an identifier may contain, still distinct from every other one.

    CAP 1.2 forbids whitespace, commas, '<' and '&'. Replacing characters alone makes `a/b` and
    `a_b` the same alert to a consumer that de-duplicates, so a digest of the original follows.
    """
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
    return f"{re.sub(r'[^A-Za-z0-9._-]', '_', value)}-{digest}"


def replay_suffix(replay_run_id: str | None) -> str:
    """Tells a replayed message from the live one about the same detection or forecast."""
    return "" if replay_run_id is None else f"-replay-{identifier_token(replay_run_id)}"


def _clock(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _clock_end(when: datetime) -> str:
    """The end of a window, to the next whole minute: cut off, it would read as up to 59 s less."""
    begun = when.astimezone(UTC).replace(second=0, microsecond=0)
    return _clock(begun if begun == when else begun + timedelta(minutes=1))


def _metres(value: Range) -> str:
    """A depth in centimetres, never narrower than the range: 4 mm is not 0.00 m."""
    low = Decimal(str(value.low)).quantize(Decimal("0.01"), ROUND_FLOOR)
    high = Decimal(str(value.high)).quantize(Decimal("0.01"), ROUND_CEILING)
    return f"{low}-{high} m"


def _chance(value: float) -> str:
    """A probability as text. Rounding must not make a certainty of it."""
    text = f"{value:g}"
    return "just under 1" if text == "1" and value < 1 else text


def _number(value: float) -> str:
    """Six digits when they hold the value, else what does: 0.9999999 is not 1 to a machine."""
    short = f"{value:g}"
    if short == "1" and value < 1:
        return repr(value)
    return short if math.isclose(float(short), value, rel_tol=1e-9) else f"{value:.12g}"


def _triple(value: Range) -> str:
    best = "null" if value.best is None else _number(value.best)
    return f"low={_number(value.low)} best={best} high={_number(value.high)} unit={value.unit}"


def status_for(forecast: CascadeForecast) -> tuple[CAPStatus, str]:
    """The CAP status and the sentence explaining which rule produced it."""
    tier = forecast.confidence_tier
    status = STATUS_BY_TIER[tier]
    rule = f"confidence_tier={tier} -> status={status} (serac.alerting.generator.STATUS_BY_TIER)"
    if forecast.model.provenance == ModelProvenance.stub:
        return "Test", (
            f"model.provenance=stub forces status=Test regardless of tier; {rule} would "
            "otherwise apply"
        )
    return status, rule


@dataclass(frozen=True)
class ArrivalWindow:
    """When the front of one flow reaches one transect. Says nothing about when it is over."""

    transect_id: str
    start: datetime
    end: datetime
    which: str = ""
    """Which surge, where the forecast lists two at one place. Empty when there is one."""

    def in_force(self, sent: datetime) -> bool:
        return self.end + PASSAGE_MARGIN >= sent


@dataclass(frozen=True)
class PossibleSurge:
    """A dam-breach surge that may never happen."""

    probability: Range
    lake_volume_m3: Range | None
    transects: list[str]
    """Where the forecast says it would arrive. Empty when the forecast names no transect."""

    windows: list[ArrivalWindow]
    """One per transect, or empty when nothing in the forecast dates the breach."""

    closed: list[ArrivalWindow]
    """Places whose surge window is over. They are named, or a reader would miss them."""

    @property
    def probability_text(self) -> str:
        low, high = self.probability.low, self.probability.high
        return f"{_chance(low)}-{_chance(high)}" if low != high else _chance(high)

    @property
    def where(self) -> str:
        return ", ".join(self.transects) or "places downstream of the dam site"


@dataclass(frozen=True)
class AlertTiming:
    """The time-dependent fields of one block, derived together from one send time."""

    urgency: CAPUrgency
    urgency_rule: str
    onset: datetime | None
    expires: datetime
    expiry_rule: str
    stale_reason: str | None = None
    """Why nothing this block describes is still in force; None while something is."""


def primary_windows(forecast: CascadeForecast) -> list[ArrivalWindow]:
    """The primary flow's arrival window at each transect it is modelled to reach."""
    # In UTC whatever the forecast holds: minutes added in a local zone are wrong across a change
    # of its offset, and `model_copy` runs none of the forecast's own validators.
    origin = forecast.origin_time_utc.astimezone(UTC)
    return [
        ArrivalWindow(
            arrival.transect_id,
            origin + timedelta(minutes=arrival.arrival_time_min.low),
            origin + timedelta(minutes=arrival.arrival_time_min.high),
        )
        for arrival in forecast.transect_arrivals
    ]


def possible_surge(forecast: CascadeForecast, sent: datetime) -> PossibleSurge | None:
    """The dam-breach surge the forecast still allows at `sent`, or None.

    A dam at or above `SURGE_PROBABILITY_FLOOR` is a hazard, whether or not the forecast lists where
    a surge would go. A surge is timed from the breach, and the breach from the formation of the
    dam, which the forecast does not date. **Assumption**: the dam forms no earlier than origin and
    no later than the latest primary arrival, so the window runs from origin plus the shortest
    delays to that arrival plus the longest. With no modelled breach time, no transect, or no
    primary arrival to bound the dam's formation, the surge is undated and the forecast speaks
    for it only for `UNDATED_FORECAST_VALID_FOR` after it was issued.
    """
    damming = forecast.damming
    if damming is None or damming.probability.high < SURGE_PROBABILITY_FLOOR:
        return None
    breach = damming.breach_time_after_formation_min
    primaries = primary_windows(forecast)
    windows: list[ArrivalWindow] = []
    if breach is not None and primaries:
        origin = forecast.origin_time_utc.astimezone(UTC)
        formed_by = max(w.end for w in primaries)
        places = [s.transect_id for s in damming.secondary_surges]
        windows = [
            ArrivalWindow(
                surge.transect_id,
                origin + timedelta(minutes=breach.low + surge.arrival_after_breach_min.low),
                formed_by + timedelta(minutes=breach.high + surge.arrival_after_breach_min.high),
                f" (surge that starts at km {_number(surge.origin_chainage_km)})"
                if places.count(surge.transect_id) > 1
                else "",
            )
            for surge in damming.secondary_surges
        ]
    if windows:
        ahead = [w for w in windows if w.in_force(sent)]
        if not ahead:
            return None
        return PossibleSurge(
            damming.probability,
            damming.lake_volume_m3,
            list(dict.fromkeys(w.transect_id for w in ahead)),
            ahead,
            [w for w in windows if w not in ahead],
        )
    if sent - forecast.issued_utc > UNDATED_FORECAST_VALID_FOR:
        return None
    transects = list(dict.fromkeys(s.transect_id for s in damming.secondary_surges))
    return PossibleSurge(damming.probability, damming.lake_volume_m3, transects, [], [])


def severity_for(forecast: CascadeForecast, sent: datetime) -> tuple[CAPSeverity, str]:
    """Severity from the largest peak stage in force at `sent`, or `Unknown`.

    `Minor` means "minimal to no known threat", so a transect with no modelled stage cannot be
    left out of the maximum: unless the others already give the top class, it is `Unknown`.
    """
    in_force = {w.transect_id for w in primary_windows(forecast) if w.in_force(sent)}
    relevant = [a for a in forecast.transect_arrivals if a.transect_id in in_force]
    stages = [a.peak_stage_m.high for a in relevant if a.peak_stage_m is not None]
    unstaged = [a.transect_id for a in relevant if a.peak_stage_m is None]
    if not stages:
        return "Unknown", (
            "no transect arrival still in force carries a peak stage, so severity is Unknown "
            "rather than guessed"
        )
    largest = max(stages)
    shown = Decimal(str(largest)).quantize(Decimal("0.01"), ROUND_CEILING)
    threshold, severity = next(
        (row for row in SEVERITY_BY_STAGE_M if largest >= row[0]), SEVERITY_BY_STAGE_M[-1]
    )
    if unstaged and severity != SEVERITY_BY_STAGE_M[0][1]:
        return "Unknown", (
            f"transect(s) {', '.join(unstaged)} have no modelled peak stage, so severity is "
            f"Unknown rather than the {severity} that the largest known stage, {shown} m, "
            "would give"
        )
    return severity, (
        f"largest modelled peak stage {shown} m (95th percentile) >= {threshold:g} m "
        f"-> {severity}. THRESHOLDS ARE AN ASSUMPTION: no depth-consequence study for this "
        "corridor was fetched, so they are stated round numbers, not a calibrated relation."
    )


def _expiry(
    sent: datetime, expires_after: timedelta, windows: list[ArrivalWindow]
) -> tuple[datetime, str]:
    """`sent + expires_after`, or later when an arrival the block warns about needs it."""
    if not windows:
        return sent + expires_after, (
            f"sent + {expires_after}; nothing dated bounds it. This is when the message has to be "
            "renewed, not when the hazard ends"
        )
    latest = max(windows, key=lambda w: w.end)
    return max(sent + expires_after, latest.end + PASSAGE_MARGIN), (
        f"the later of sent + {expires_after} and the end of the latest arrival window warned "
        f"about ({latest.transect_id}, {latest.end.isoformat()}) + {PASSAGE_MARGIN}"
    )


def timing_for(
    forecast: CascadeForecast,
    sent: datetime,
    expires_after: timedelta = DEFAULT_EXPIRES_AFTER,
) -> AlertTiming:
    """Urgency, onset and expiry of the **primary flow** as a recipient at `sent` needs them.

    CAP 1.2 section 3.2.2 defines urgency by when to act: `Immediate`, now; `Expected`, within
    the next hour. The time left to act is set by the earliest arrival still in force.
    """
    windows = primary_windows(forecast)
    ahead = [w for w in windows if w.in_force(sent)]
    expires, expiry_rule = _expiry(sent, expires_after, ahead)
    if ahead:
        earliest = min(ahead, key=lambda w: (w.start, w.transect_id))
        minutes = (earliest.start - sent).total_seconds() / 60.0
        band: CAPUrgency = "Immediate" if minutes <= IMMEDIATE_WITHIN_MIN else "Expected"
        when = (
            f"{minutes:.1f} min after this message was sent"
            if minutes > 0
            else f"already possible: its window opened {-minutes:.1f} min before sending"
        )
        return AlertTiming(
            urgency=band,
            urgency_rule=(
                f"earliest arrival in force ({earliest.transect_id}, 5th percentile) is {when} "
                f"-> {band}. Immediate at or below {IMMEDIATE_WITHIN_MIN:g} min: Expected lets a "
                f"reader wait {EXPECTED_ACTION_WITHIN_MIN:g} min before moving, and "
                f"{EVACUATION_ALLOWANCE_MIN:g} min to get clear of the river is ASSUMED"
            ),
            onset=max(earliest.start, sent),
            expires=expires,
            expiry_rule=expiry_rule,
        )

    stale_reason: str | None = None
    if windows:
        last = max(windows, key=lambda w: w.end)
        rule = stale_reason = (
            f"every primary arrival window had closed more than {PASSAGE_MARGIN} before this "
            f"message was sent: the last, {last.transect_id}, closed {last.end.isoformat()}. That "
            "says the forecast is old, not that the flow is over"
        )
    else:
        rule = "the forecast reaches no transect, so no arrival time bounds urgency"
        age = sent - forecast.origin_time_utc
        if age > UNDATED_FORECAST_VALID_FOR:
            stale_reason = (
                f"{rule}, and it is too old to stand on its own: sent {age} after origin against "
                f"a limit of {UNDATED_FORECAST_VALID_FOR}"
            )
    return AlertTiming(
        urgency="Unknown",
        urgency_rule=rule,
        onset=None,
        expires=expires,
        expiry_rule=expiry_rule,
        stale_reason=stale_reason,
    )


def surge_timing_for(
    surge: PossibleSurge,
    sent: datetime,
    certainty: CAPCertainty,
    expires_after: timedelta = DEFAULT_EXPIRES_AFTER,
) -> AlertTiming:
    """Urgency, onset and expiry of the conditional surge, independent of the primary flow."""
    expires, expiry_rule = _expiry(sent, expires_after, surge.windows)
    if not surge.windows:
        return AlertTiming(
            urgency="Unknown",
            urgency_rule="this forecast cannot date a breach, so nothing bounds urgency",
            onset=None,
            expires=expires,
            expiry_rule=expiry_rule,
        )
    earliest = min(surge.windows, key=lambda w: (w.start, w.transect_id))
    minutes = (earliest.start - sent).total_seconds() / 60.0
    soon = minutes <= EXPECTED_ACTION_WITHIN_MIN and certainty == "Likely"
    band: CAPUrgency = "Expected" if soon else "Future"
    return AlertTiming(
        urgency=band,
        urgency_rule=(
            f"the surge window at {earliest.transect_id} opens {minutes:.1f} min after sending and "
            f"the surge is {certainty} -> {band}. Expected needs both a window opening within "
            f"{EXPECTED_ACTION_WITHIN_MIN:g} min and certainty Likely; a surge that depends on a "
            "dam is never Immediate"
        ),
        onset=max(earliest.start, sent),
        expires=expires,
        expiry_rule=expiry_rule,
    )


def surge_certainty_for(
    forecast: CascadeForecast, surge: PossibleSurge
) -> tuple[CAPCertainty, str]:
    """CAP 1.2: `Likely` is p > ~50 %. Never more certain than the forecast that carries it."""
    tier = CERTAINTY_BY_TIER[forecast.confidence_tier]
    probable = surge.probability.low > 0.5
    certainty: CAPCertainty = tier if tier == "Unknown" or probable else "Possible"
    return certainty, (
        f"dam probability {surge.probability_text} and confidence tier {forecast.confidence_tier} "
        f"-> {certainty}; Likely needs the lower bound above 0.5 and a tier that allows it"
    )


def area_for(
    forecast: CascadeForecast, sent: datetime, aoi_name: str | None = None
) -> tuple[CAPArea | None, str]:
    """The primary flow's CAP `area` from the footprint and the transects at risk, or None and why.

    Consumers route on `geocode`, so it lists the transects still in force at `sent`. When none
    is, the message is about an old forecast and lists the ones it reached.
    """
    windows = primary_windows(forecast)
    closed = [w.transect_id for w in windows if not w.in_force(sent)]
    ahead = [w.transect_id for w in windows if w.in_force(sent)]
    polygons = _polygons(forecast.footprint)
    if not polygons and not windows:
        return None, (
            "no area: the forecast carries neither a footprint polygon nor a reached transect. "
            "serac emits no area rather than inventing one (ADR-0012)."
        )
    parts = [
        f"{label} {', '.join(transects)}"
        for label, transects in (
            ("modelled to reach transect(s)", ahead),
            (f"arrival window closed over {PASSAGE_MARGIN} before sending at transect(s)", closed),
        )
        if transects
    ]
    description = f"{aoi_name or forecast.aoi_id}: " + (
        "; ".join(parts) or "modelled inundation footprint"
    )
    listed = ahead or closed
    reason = (
        f"area from {len(polygons)} footprint polygon(s) and {len(listed)} transect(s)"
        if polygons
        else (
            f"area describes {len(listed)} transect(s) by geocode; the forecast has no "
            "footprint polygon, so no CAP polygon is emitted"
        )
    )
    return _area(forecast, description, polygons, listed), reason


def surge_area_for(
    forecast: CascadeForecast, surge: PossibleSurge, aoi_name: str | None = None
) -> tuple[CAPArea | None, str]:
    """Where a surge would matter. No surge footprint is modelled, and the area says so."""
    polygons = _polygons(forecast.footprint)
    if not polygons and not surge.transects:
        return None, (
            "no area: the forecast carries neither a footprint polygon nor a surge transect. "
            "serac emits no area rather than inventing one (ADR-0012)."
        )
    description = f"{aoi_name or forecast.aoi_id}: possible dam-breach surge at {surge.where}"
    if polygons:
        description += (
            ". The polygon is the primary flow's modelled footprint; no surge footprint was "
            "modelled, and a surge can reach beyond it"
        )
    return _area(forecast, description, polygons, surge.transects), (
        f"{len(surge.transects)} surge transect(s) by geocode and {len(polygons)} polygon(s) of "
        "the primary flow's footprint"
    )


def _area(
    forecast: CascadeForecast, description: str, polygons: list[str], transects: list[str]
) -> CAPArea:
    geocode = [CAPKeyValue(value_name="serac:aoi_id", value=forecast.aoi_id)]
    geocode += [CAPKeyValue(value_name="serac:transect_id", value=t) for t in transects]
    return CAPArea(area_desc=description, polygon=polygons, geocode=geocode)


def _polygons(footprint: Polygon | MultiPolygon | None) -> list[str]:
    """GeoJSON `lon,lat` rings -> CAP `lat,lon` vertex strings, outer rings only.

    CAP 1.2 has no way to express a hole, so interior rings are dropped rather than rendered
    as if they were land.
    """
    if footprint is None:
        return []
    if isinstance(footprint, Polygon):
        rings = [footprint.coordinates[0]]
    else:
        rings = [polygon[0] for polygon in footprint.coordinates if polygon]
    out: list[str] = []
    for ring in rings:
        vertices = " ".join(f"{p[1]:.6f},{p[0]:.6f}" for p in ring)
        if vertices:
            out.append(vertices)
    return out


def _arrival_parameters(forecast: CascadeForecast, sent: datetime) -> list[CAPKeyValue]:
    out: list[CAPKeyValue] = []
    for arrival in forecast.transect_arrivals:
        transect = arrival.transect_id
        out.append(
            CAPKeyValue(
                value_name=f"serac:eta_min:{transect}", value=_triple(arrival.arrival_time_min)
            )
        )
        for absolute, label in _absolute_eta(forecast, arrival.arrival_time_min):
            out.append(CAPKeyValue(value_name=f"serac:eta_utc_{label}:{transect}", value=absolute))
        if arrival.peak_stage_m is not None:
            out.append(
                CAPKeyValue(
                    value_name=f"serac:peak_stage_m:{transect}", value=_triple(arrival.peak_stage_m)
                )
            )
        if arrival.peak_discharge_m3s is not None:
            out.append(
                CAPKeyValue(
                    value_name=f"serac:peak_discharge_m3s:{transect}",
                    value=_triple(arrival.peak_discharge_m3s),
                )
            )
        delivered = delivered_lead_time_min(forecast, arrival.arrival_time_min, sent)
        out.append(
            CAPKeyValue(
                value_name=f"serac:delivered_lead_time_min:{transect}",
                value=_triple(delivered),
            )
        )
    return out


def _absolute_eta(forecast: CascadeForecast, arrival: Range) -> list[tuple[str, str]]:
    origin = forecast.origin_time_utc.astimezone(UTC)
    return [
        ((origin + timedelta(minutes=minutes)).isoformat(), label)
        for label, minutes in (("earliest", arrival.low), ("latest", arrival.high))
    ]


def delivered_lead_time_min(forecast: CascadeForecast, arrival: Range, sent: datetime) -> Range:
    """Minutes between this message being sent and the modelled arrival.

    Negative means the flow has already arrived by the time the message goes out; that is
    reported as a negative number, not clipped to zero.
    """
    elapsed = (sent - forecast.origin_time_utc).total_seconds() / 60.0
    values = sorted(v - elapsed for v in (arrival.low, arrival.high))
    best = None if arrival.best is None else arrival.best - elapsed
    return Range(
        low=values[0],
        high=values[1],
        best=best,
        unit="min",
        source_refs=list(arrival.source_refs),
        notes=(
            f"modelled arrival minus {elapsed:.2f} min elapsed between origin_time_utc and this "
            "message's sent time; negative means the flow arrives before the alert does"
        ),
    )


@dataclass(frozen=True)
class AlertBuild:
    """The message, and what a report needs to say about it. Each block carries its own rules."""

    message: CAPMessage
    status_rule: str
    signed: bool
    stale_reason: str | None = None


def build_alert(
    forecast: CascadeForecast,
    *,
    sent: datetime,
    sender: str = DEFAULT_SENDER,
    aoi_name: str | None = None,
    expires_after: timedelta = DEFAULT_EXPIRES_AFTER,
    private_key: Ed25519PrivateKey | None = None,
    validator: CapValidator | None = None,
    xsd_path: Path | None = None,
    replay_run_id: str | None = None,
    supersedes: Sequence[bytes | str] = (),
    public_key: Ed25519PublicKey | None = None,
    allow_unsigned: bool = False,
    texts: bytes | None = None,
) -> AlertBuild:
    """Render, XSD-validate and optionally sign one CAP alert for one forecast.

    `sent` is when the message goes out, not when the forecast was issued: urgency, onset,
    expiry and lead time are all measured from it. A forecast with nothing left in force is
    refused as an `Actual` alert and marked out of date in any other. One that gives only shares of
    simulations is refused whatever its status would be (`ChanceOnlyForecastError`), and so is one
    that would make a false alert (`UnusableForecastError`).

    `supersedes` holds the CAP XML of earlier messages this one replaces; it becomes an `Update`
    that references them. Each has to be about this valley and not rest on a newer forecast.
    `public_key` and `allow_unsigned` are as in `build_cancel`.

    `texts` is the content of a file of texts that people wrote and checked, for `Test` messages
    only (`serac.alerting.texts`). It is refused as a whole when any of it cannot be used.

    The identifier names the forecast, its issue time and `sent`, and ends in a digest of what the
    message says: the same arguments give the same message, and different content never shares an
    identifier. A signature does not count as content.
    """
    refuse_chance_only(forecast)
    refuse_unusable(forecast)
    if aoi_name is not None and (problem := one_line(aoi_name)):
        raise CapGenerationError(f"aoi_name cannot be shown to a reader: {problem}")
    if sent.tzinfo is None:
        raise CapGenerationError("sent must be a timezone-aware datetime")
    sent = sent.astimezone(UTC)
    if sent < forecast.origin_time_utc:
        raise ClockDisagreementError(
            f"sent {sent.isoformat()} precedes origin_time_utc "
            f"{forecast.origin_time_utc.isoformat()}: nothing can be warned about before it "
            "happened, so one of the two clocks is wrong"
        )
    if sent < forecast.issued_utc:
        raise ClockDisagreementError(
            f"sent {sent.isoformat()} precedes issued_utc {forecast.issued_utc.isoformat()}: a "
            "forecast cannot be sent before it exists, so one of the two clocks is wrong"
        )
    if expires_after <= timedelta(0):
        raise CapGenerationError(f"expires_after must be positive, got {expires_after}")
    status, status_rule = status_for(forecast)
    if status == "Actual" and forecast.model.name not in MAY_SAY_ACTUAL:
        raise UnusableForecastError(
            f"REFUSED, no alert was made: {status_rule}, and a word in a file is not enough for "
            f"that. {forecast.model.name!r} is not among the models that may speak to the public "
            f"(MAY_SAY_ACTUAL in {GENERATOR_NAME}), because it was not validated against events. "
            f"{NOT_AN_ALL_CLEAR}"
        )
    checker = validator or CapValidator(xsd_path)
    replaced = _earlier(supersedes, sender, private_key, public_key, allow_unsigned, checker)
    _refuse_wrong_update(forecast, replaced, replay=replay_run_id is not None)
    try:
        timing = timing_for(forecast, sent, expires_after)
        surge = possible_surge(forecast, sent)
    except OverflowError as exc:
        raise CapGenerationError(
            f"a time in this forecast is too far away to be written as a date: {exc}"
        ) from exc
    if status == "Actual" and not _polygons(forecast.footprint):
        # A public alert nobody can place on a map is the worst message this generator could
        # send: an evacuation instruction with no geographic extent. serac's transect geocodes do
        # not help, because no consumer outside serac knows them. area_for already refuses to
        # invent geometry; refusing to publish is the other half of that.
        _, area_rule = area_for(forecast, sent, aoi_name)
        raise CapGenerationError(
            "refusing to build an Actual alert with no area polygon: "
            f"{area_rule} A public alert must show where it applies."
        )
    if status == "Actual" and timing.stale_reason is not None and surge is None:
        raise CapGenerationError(
            f"refusing to build an Actual alert from a stale forecast: {timing.stale_reason}. "
            "Issue a new forecast. To withdraw an alert that is still in force, cancel it "
            "(`serac alerting cancel`)."
        )

    common = _common_parameters(forecast, status_rule)
    details = _arrival_parameters(forecast, sent) + _assumption_parameters(forecast)
    infos: list[CAPInfo] = []
    blocks: list[Block] = []
    if timing.stale_reason is None or surge is None:
        infos.append(
            _primary_info(
                forecast, status, sent, timing, surge, aoi_name, parameters=common + details
            )
        )
        ahead = [w.transect_id for w in primary_windows(forecast) if w.in_force(sent)]
        blocks.append(Block("flow", infos[-1], ahead))
    if surge is not None:
        infos.append(
            _surge_info(
                forecast,
                status,
                sent,
                surge,
                expires_after,
                aoi_name,
                primary_over=timing.stale_reason,
                parameters=common if infos else common + details,
            )
        )
        blocks.append(Block("surge", infos[-1], surge.transects))
    if texts is not None:
        try:
            infos = add_texts(blocks, texts, status=status, aoi_id=forecast.aoi_id, sent=sent)
        except TextsError as exc:
            raise CapGenerationError(str(exc)) from exc

    message = CAPMessage(
        identifier=(
            f"serac-cascade-{forecast.forecast_id}-{identifier_stamp(forecast.issued_utc)}"
            f"-{identifier_stamp(sent)}{replay_suffix(replay_run_id)}"
        ),
        sender=sender,
        sent=sent,
        status=status,
        msg_type="Update" if replaced else "Alert",
        source=GENERATOR_NAME,
        scope=SCOPE_BY_STATUS[status],
        addresses=OPERATOR_ADDRESSES if SCOPE_BY_STATUS[status] == "Private" else None,
        note=NOT_VALIDATED_NOTE,
        references=_references(replaced, status=status, sent=sent) if replaced else None,
        info=infos,
    )
    return AlertBuild(
        message=render_and_sign(_identified(message), private_key, checker),
        status_rule=status_rule,
        signed=private_key is not None,
        stale_reason=timing.stale_reason if surge is None else None,
    )


@dataclass(frozen=True)
class OwnAlert:
    """An earlier message `read_own_alert` accepted. Nothing else should construct one."""

    header: CAPMessage
    sent_text: str
    """`sent` as it was written: `references` is matched as text."""

    signed: bool
    document: bytes
    """What was read: of a signed message the bytes that the signature covers."""


def read_own_alert(
    xml: bytes | str,
    *,
    sender: str = DEFAULT_SENDER,
    public_key: Ed25519PublicKey | None = None,
    validator: CapValidator,
) -> OwnAlert:
    """Read a message serac may replace or withdraw, or refuse it.

    Withdrawing takes a warning away, so the message must be serac's: schema-valid, from `sender`,
    and with a signature that verifies against `public_key`. An unsigned Test or Exercise is
    accepted on its sender alone, because the lane may run without a key and nobody acts on one.
    An unsigned `Actual` is not: anyone can write serac's name in a file.
    """
    raw = xml.encode("utf-8") if isinstance(xml, str) else xml
    problems = validator.errors(raw)
    if problems:
        raise CapGenerationError(f"the earlier message is not valid CAP 1.2: {problems}")
    signed = is_signed(raw)
    if signed:
        if public_key is None:
            raise CapGenerationError(
                "the earlier message is signed and there is no public key to check it with"
            )
        check = verify_cap_signature(raw, public_key)
        if not check.valid or check.verified_xml is None:
            raise CapGenerationError(
                f"the earlier message's signature does not verify: {check.reason}. serac withdraws "
                f"only what it wrote{_other_key_hint(check.key_name, public_key)}"
            )
        raw = check.verified_xml
    try:
        header = read_header(raw)
    except ValueError as exc:
        raise CapGenerationError(f"the earlier message cannot be read: {exc}") from exc
    if header.sender != sender:
        raise CapGenerationError(
            f"{header.identifier} was sent by {header.sender}, not by {sender}. serac withdraws "
            "only its own alerts"
        )
    if header.msg_type not in ("Alert", "Update"):
        raise CapGenerationError(
            f"{header.identifier} warns about nothing that could be withdrawn: its msgType is "
            f"{header.msg_type}"
        )
    if not signed and header.status not in ("Test", "Exercise"):
        raise CapGenerationError(
            f"{header.identifier} has status {header.status} and no signature, so nothing shows "
            "that serac wrote it"
        )
    return OwnAlert(header, read_sent_text(raw), signed, raw)


def _other_key_hint(named: str | None, checked_with: Ed25519PublicKey) -> str:
    """What to try when the message names another key than the one it was checked with."""
    used = f"ed25519:{public_key_fingerprint(checked_with)}"
    if named is None or named == used:
        return ""
    return (
        f". The message names the key {named!r} and was checked with {used!r}. If serac signed it "
        "before its key was changed, pass the old public key with --public-key"
    )


def _earlier(
    documents: Sequence[bytes | str],
    sender: str,
    private_key: Ed25519PrivateKey | None,
    public_key: Ed25519PublicKey | None,
    allow_unsigned: bool,
    validator: CapValidator,
) -> list[OwnAlert]:
    """Every document as an `OwnAlert`, or a refusal of the first that is not one."""
    if public_key is None and private_key is not None:
        public_key = private_key.public_key()
    earlier = [
        read_own_alert(xml, sender=sender, public_key=public_key, validator=validator)
        for xml in documents
    ]
    signed = next((e for e in earlier if e.signed), None)
    if signed is not None and private_key is None and not allow_unsigned:
        raise CapGenerationError(
            f"{signed.header.identifier} is signed, so the message that withdraws it has to be "
            "signed too: a recipient that checks signatures would discard an unsigned one"
        )
    return earlier


_CASCADE_IDENTIFIER = re.compile(r"serac-cascade-.+?-(\d{8}T\d{6}Z)-\d{8}T\d{6}Z(-replay-)?")
"""The issue time of the forecast in an identifier that `build_alert` wrote, and the replay mark."""


def _refuse_wrong_update(
    forecast: CascadeForecast, replaced: Sequence[OwnAlert], *, replay: bool
) -> None:
    """An `Update` takes the earlier warning away, so it has to be about the same thing, and newer.

    An earlier detection message names no valley, so it is accepted only from the detection that
    the forecast names. It is not asked to be older: a forecast that names a detection knows it.
    """
    seen: set[str] = set()
    for own in replaced:
        name = own.header.identifier
        if name in seen:
            raise CapGenerationError(f"{name} is given twice as the message to replace")
        seen.add(name)
        mixed = f"{name} and this message are not both live or both from a replay"
        try:
            infos = read_message(own.document).info
        except ValueError as exc:
            raise CapGenerationError(f"{name} cannot be read: {exc}") from exc
        said = {(p.value_name, p.value) for info in infos for p in info.parameter}
        valleys = {value for key, value in said if key == "serac:aoi_id"}
        events = {value for key, value in said if key == "serac:event_id"} - {"null"}
        its_detection = (
            not valleys
            and forecast.detection_id is not None
            and ("serac:detection_id", forecast.detection_id) in said
        )
        if valleys != {forecast.aoi_id} and not its_detection:
            raise CapGenerationError(
                f"{name} is about {', '.join(sorted(valleys)) or 'no named valley'}, and this "
                f"forecast is about {forecast.aoi_id}. Replacing it would take that warning away"
            )
        if forecast.event_id is not None and events and events != {forecast.event_id}:
            raise CapGenerationError(
                f"{name} is about the event {', '.join(sorted(events))}, and this forecast is "
                f"about {forecast.event_id}. Replacing it would take that warning away"
            )
        if its_detection:
            if ("-replay-" in name) != replay:
                raise CapGenerationError(mixed)
            continue
        stamps = _CASCADE_IDENTIFIER.match(name)
        if stamps is None:
            raise CapGenerationError(f"{name} does not say when its forecast was issued")
        if stamps[1] > identifier_stamp(forecast.issued_utc):
            raise CapGenerationError(
                f"{name} rests on a forecast issued at {stamps[1]}, and this one was issued "
                f"earlier, at {identifier_stamp(forecast.issued_utc)}. An older forecast does not "
                "replace a newer one"
            )
        if (stamps[2] is not None) != replay:
            raise CapGenerationError(mixed)


def build_cancel(
    earlier: bytes | str,
    *,
    sent: datetime,
    reason: str,
    sender: str = DEFAULT_SENDER,
    private_key: Ed25519PrivateKey | None = None,
    public_key: Ed25519PublicKey | None = None,
    allow_unsigned: bool = False,
    validator: CapValidator | None = None,
    xsd_path: Path | None = None,
) -> CAPMessage:
    """Withdraw `earlier`, one of serac's own alerts given as CAP XML, saying why.

    It has the status of what it withdraws and the audience serac gives that status. `public_key`
    checks the earlier signature and defaults to the public half of `private_key`. Withdrawing a
    signed alert without signing is refused unless `allow_unsigned` says it is deliberate.

    A Cancel carries no `info`, and its note says that withdrawing a warning is not an all-clear:
    serac can know that a forecast was wrong, never that a valley is safe.
    """
    if sent.tzinfo is None:
        raise CapGenerationError("sent must be a timezone-aware datetime")
    if not reason.strip():
        raise CapGenerationError("a Cancel must say why the earlier message is withdrawn")
    if problem := one_line(reason.strip()):
        raise CapGenerationError(f"the reason cannot be shown to a reader: {problem}")
    checker = validator or CapValidator(xsd_path)
    (own,) = _earlier([earlier], sender, private_key, public_key, allow_unsigned, checker)
    status = own.header.status
    scope = SCOPE_BY_STATUS[status]
    message = CAPMessage(
        identifier=f"{own.header.identifier}-cancel-{identifier_stamp(sent)}",
        sender=sender,
        sent=sent.astimezone(UTC),
        status=status,
        msg_type="Cancel",
        source=GENERATOR_NAME,
        scope=scope,
        addresses=OPERATOR_ADDRESSES if scope == "Private" else None,
        note=(
            f"Withdrawn: {reason.strip()} This withdraws serac's message. It is not an "
            f"all-clear: follow the responsible authority. {NOT_AN_AUTHORITY_NOTE}"
        ),
        references=_references([own], status=status, sent=sent),
    )
    return render_and_sign(_identified(message), private_key, checker)


def _references(earlier: Sequence[OwnAlert], *, status: CAPStatus, sent: datetime) -> str:
    """CAP `references`: `sender,identifier,sent` of each message, separated by spaces."""
    for own in earlier:
        header = own.header
        if header.status != status:
            raise CapGenerationError(
                f"a message with status {status} cannot replace or withdraw "
                f"{header.identifier}, whose status is {header.status}"
            )
        if header.sent > sent:
            raise CapGenerationError(f"{header.identifier} was sent after this message")
    return " ".join(f"{e.header.sender},{e.header.identifier},{e.sent_text}" for e in earlier)


def _identified(message: CAPMessage) -> CAPMessage:
    """The message with a digest of its own content at the end of its identifier.

    CAP 1.2 section 3.2.1: for an Exercise the exercise identifier SHOULD appear in `note`.
    """
    digest = hashlib.sha256(_rendered(message)).hexdigest()[:12]
    identifier = f"{message.identifier}-{digest}"
    note = message.note
    if message.status == "Exercise":
        note = f"Exercise {identifier}. {note}"
    return message.model_copy(update={"identifier": identifier, "note": note})


def _rendered(message: CAPMessage) -> bytes:
    try:
        return render(message)
    except ValueError as exc:  # a control character, which no retry will take out
        raise CapGenerationError(f"{message.identifier} cannot be written as XML: {exc}") from exc


def render_and_sign(
    message: CAPMessage, private_key: Ed25519PrivateKey | None, checker: CapValidator
) -> CAPMessage:
    """Render, validate, and when there is a key, sign and validate again.

    The only way serac puts XML on a message, for forecasts, withdrawals and detections alike.
    """
    xml = _rendered(message)
    problems = checker.errors(xml)
    if problems:
        raise CapGenerationError(
            f"refusing to publish {message.identifier}: CAP 1.2 XSD errors: {problems}"
        )
    if private_key is not None:
        xml = sign_cap_xml(xml, private_key)
        problems = checker.errors(xml)
        if problems:
            raise CapGenerationError(
                f"{message.identifier}: the signed rendering failed the CAP 1.2 XSD: {problems}"
            )
    return message.model_copy(update={"xml": xml.decode("utf-8")})


def _common_parameters(forecast: CascadeForecast, status_rule: str) -> list[CAPKeyValue]:
    """What every block says about the forecast it came from."""
    location = "null"
    if forecast.source_location is not None:
        lon, lat = forecast.source_location.coordinates[:2]
        location = f"{lat:.6f},{lon:.6f}"
    model = forecast.model
    return [
        CAPKeyValue(value_name=f"serac:{name}", value=value)
        for name, value in (
            ("generator", f"{GENERATOR_NAME} v{GENERATOR_VERSION}"),
            ("forecast_id", forecast.forecast_id),
            ("aoi_id", forecast.aoi_id),
            ("event_id", forecast.event_id or "null"),
            ("detection_id", forecast.detection_id or "null"),
            (
                "model",
                f"{model.name} v{model.version} provenance={model.provenance} "
                f"run_id={model.run_id or 'null'}",
            ),
            ("confidence_tier", str(forecast.confidence_tier)),
            ("status_rule", status_rule),
            ("origin_time_utc", forecast.origin_time_utc.isoformat()),
            ("source_volume_m3", _triple(forecast.source_volume_m3)),
            ("runout_km", _triple(forecast.runout_km)),
            ("transects_reached", str(len(forecast.transect_arrivals))),
            ("source_location", location),
        )
    ] + _damming_parameters(forecast)


def _assumption_parameters(forecast: CascadeForecast) -> list[CAPKeyValue]:
    return [
        CAPKeyValue(value_name=f"serac:forecast_assumption:{index:02d}", value=assumption)
        for index, assumption in enumerate(forecast.assumptions, start=1)
    ]


def _rule_parameters(timing: AlertTiming, **rules: str) -> list[CAPKeyValue]:
    named = {"urgency_rule": timing.urgency_rule, "expiry_rule": timing.expiry_rule, **rules}
    return [CAPKeyValue(value_name=f"serac:{name}", value=text) for name, text in named.items()]


def _primary_info(
    forecast: CascadeForecast,
    status: CAPStatus,
    sent: datetime,
    timing: AlertTiming,
    surge: PossibleSurge | None,
    aoi_name: str | None,
    *,
    parameters: list[CAPKeyValue],
) -> CAPInfo:
    severity, severity_rule = severity_for(forecast, sent)
    area, area_rule = area_for(forecast, sent, aoi_name)
    ahead = [w for w in primary_windows(forecast) if w.in_force(sent)]
    response = RESPONSE_BY_STATUS[status]
    if timing.stale_reason is not None:
        response = ["None"]
    elif status == "Actual" and not ahead:
        response = ["Monitor"]  # a forecast that reaches no named place gives nowhere to leave
    if "Evacuate" in response and severity not in (EVACUATION_SEVERITY, "Extreme"):
        severity_rule = (
            f"{EVACUATION_SEVERITY}, raised from {severity} because this block says Evacuate and a "
            f"filter on severity must not drop it. THAT FLOOR IS AN ASSUMPTION. Before it: "
            f"{severity_rule}"
        )
        severity = EVACUATION_SEVERITY
    parameters = parameters + _rule_parameters(
        timing, severity_rule=severity_rule, area_rule=area_rule
    )
    if timing.stale_reason is not None:
        parameters.append(CAPKeyValue(value_name=STALE_PARAMETER, value=timing.stale_reason))
    if area is None:
        parameters.append(CAPKeyValue(value_name="serac:area_absent", value=area_rule))
    return CAPInfo(
        language="en-US",
        category=["Geo", "Safety"],
        event=PRIMARY_EVENT,
        response_type=response,
        urgency=timing.urgency,
        severity=severity,
        certainty=CERTAINTY_BY_TIER[forecast.confidence_tier],
        event_code=[CAPKeyValue(value_name="serac:stage", value="cascade-forecast")],
        effective=sent,
        onset=timing.onset,
        expires=timing.expires,
        sender_name="serac",
        headline=_headline(forecast, status, sent, timing, surge),
        description=_description(forecast, status, sent, timing, surge),
        instruction=_instruction(status, evacuate="Evacuate" in response),
        parameter=parameters,
        area=[area] if area is not None else [],
    )


def _surge_info(
    forecast: CascadeForecast,
    status: CAPStatus,
    sent: datetime,
    surge: PossibleSurge,
    expires_after: timedelta,
    aoi_name: str | None,
    *,
    primary_over: str | None,
    parameters: list[CAPKeyValue],
) -> CAPInfo:
    certainty, certainty_rule = surge_certainty_for(forecast, surge)
    timing = surge_timing_for(surge, sent, certainty, expires_after)
    area, area_rule = surge_area_for(forecast, surge, aoi_name)
    parameters = parameters + _rule_parameters(
        timing,
        certainty_rule=certainty_rule,
        severity_rule="no stage is modelled for a surge, so severity is Unknown, not guessed",
        area_rule=area_rule,
    )
    if area is None:
        parameters.append(CAPKeyValue(value_name="serac:area_absent", value=area_rule))
    if primary_over is not None:
        parameters.append(CAPKeyValue(value_name="serac:primary_flow", value=primary_over))
    when = (
        f"from {_clock(max(min(w.start for w in surge.windows), sent))}"
        if surge.windows
        else "time unknown"
    )
    headline = (
        f"{_prefix(status)}Landslide-dam outburst flood possible, {when}; dam probability "
        f"{surge.probability_text}; at {surge.where}; forecast {forecast.forecast_id}"
    )
    lines = _surge_lines(surge)
    if primary_over is not None:
        lines.append(f"About the primary flow: {primary_over}.")
        if flow_places := ", ".join(a.transect_id for a in forecast.transect_arrivals):
            lines.append(f"It was modelled to reach: {flow_places}. NOT an all-clear.")
    if not surge.windows:
        lines.append(
            "This forecast cannot say when the dam would breach. The expiry of this block is when "
            "it has to be renewed, NOT an all-clear."
        )
    return CAPInfo(
        language="en-US",
        category=["Geo", "Safety"],
        event=SURGE_EVENT,
        response_type=(
            SURGE_RESPONSE_WHEN_ACTUAL if status == "Actual" else RESPONSE_BY_STATUS[status]
        ),
        urgency=timing.urgency,
        severity="Unknown",
        certainty=certainty,
        event_code=[CAPKeyValue(value_name="serac:stage", value="dam-breach-surge")],
        effective=sent,
        onset=timing.onset,
        expires=timing.expires,
        sender_name="serac",
        headline=_fit_headline(headline),
        description="\n".join([*lines, *_provenance_lines(forecast, status)]),
        instruction=(
            "Stay off the river bed and low terraces downstream of the dam site and be ready to "
            "move to high ground at once. Keep following the local disaster-management authority "
            "until it has confirmed the state of the dam."
            if status == "Actual"
            else _instruction(status, evacuate=False)
        ),
        parameter=parameters,
        area=[area] if area is not None else [],
    )


def _damming_parameters(forecast: CascadeForecast) -> list[CAPKeyValue]:
    damming = forecast.damming
    if damming is None:
        return [CAPKeyValue(value_name="serac:damming", value="null")]
    out = [CAPKeyValue(value_name="serac:damming_probability", value=_triple(damming.probability))]
    for name, value in (
        ("dam_height_m", damming.dam_height_m),
        ("lake_volume_m3", damming.lake_volume_m3),
        ("breach_time_after_formation_min", damming.breach_time_after_formation_min),
    ):
        if value is not None:
            out.append(CAPKeyValue(value_name=f"serac:{name}", value=_triple(value)))
    for surge in damming.secondary_surges:
        out.append(
            CAPKeyValue(
                value_name=f"serac:secondary_surge_min:{surge.transect_id}",
                value=(
                    f"{_triple(surge.arrival_after_breach_min)} after breach; "
                    f"origin_chainage_km={surge.origin_chainage_km:g}; label={surge.label}"
                ),
            )
        )
    return out


def _prefix(status: CAPStatus) -> str:
    return {"Test": "TEST: ", "Exercise": "EXERCISE: "}.get(status, "")


def _fit_headline(headline: str) -> str:
    """At most `HEADLINE_LIMIT` characters, never cut inside a word, and saying when it was cut.

    The cut is made after a whole part ("; "), a whole place of a list (", ") or before a remark in
    brackets. At any other space it could turn "2 of 2 transect(s) at risk" into "2 of 2". It
    falls back to a space only when there is no such point.
    """
    if len(headline) <= HEADLINE_LIMIT:
        return headline
    room = headline[: HEADLINE_LIMIT - len(HEADLINE_MORE) + 1]
    end = max(room.rfind(mark) for mark in ("; ", ", ", " ("))
    if end <= 0:
        end = room.rfind(" ")
    return room[: end if end > 0 else len(room) - 1].rstrip(" ;,") + HEADLINE_MORE


def _headline(
    forecast: CascadeForecast,
    status: CAPStatus,
    sent: datetime,
    timing: AlertTiming,
    surge: PossibleSurge | None,
) -> str:
    """Hazard, place and time first: CAP suggests 160 characters and the forecast id is long."""
    windows = primary_windows(forecast)
    ahead = [w for w in windows if w.in_force(sent)]
    if ahead:
        first = min(ahead, key=lambda w: (w.start, w.transect_id))
        reach = (
            f"may reach {first.transect_id} from {_clock(first.start)}"
            if first.start > sent
            else f"may be at {first.transect_id} now"
        )
        parts = [f"Rock-ice avalanche and debris flow {reach}"]
    elif timing.stale_reason is not None:
        parts = [f"{STALE_MARKER}, not an all-clear"]
        if windows:
            parts.append(f"last arrival window closed {_clock_end(max(w.end for w in windows))}")
    else:
        parts = ["Rock-ice avalanche and debris flow forecast; no transect reached"]
    if surge is not None:
        parts.append(f"dam-breach surge possible (probability {surge.probability_text})")
    if ahead:
        parts.append(f"{len(ahead)} of {len(windows)} transect(s) at risk")
    parts += [f"confidence {forecast.confidence_tier}", f"forecast {forecast.forecast_id}"]
    return _fit_headline(_prefix(status) + "; ".join(parts))


def _arrival_line(arrival: TransectArrival, window: ArrivalWindow, sent: datetime) -> str:
    """One transect in absolute time and in minutes from now, which is what a reader has."""
    opens = math.floor((window.start - sent).total_seconds() / 60.0)
    closes = math.ceil((window.end - sent).total_seconds() / 60.0)
    if window.start > sent:
        left = f"{opens} to {closes} min after this message was sent"
    elif window.end >= sent:
        left = f"it may already have arrived; latest {closes} min after this message was sent"
    elif window.in_force(sent):
        left = f"window closed {-closes} min before sending; THE FLOW MAY BE HERE NOW"
    else:
        left = f"window closed {-closes} min before sending; NOT an all-clear"
    stage = arrival.peak_stage_m
    return (
        f"  {window.transect_id}: flow front arrives between {_clock(window.start)} and "
        f"{_clock_end(window.end)} ({left}), "
        + (f"peak stage {_metres(stage)}" if stage is not None else "peak stage not modelled")
    )


def _surge_lines(surge: PossibleSurge) -> list[str]:
    lake = surge.lake_volume_m3
    holding = f" holding {lake.low:g}-{lake.high:g} m3" if lake is not None else ""
    lines = [
        f"A landslide dam{holding} may have formed (modelled probability "
        f"{surge.probability_text}). If it formed and breaches, a surge follows at {surge.where}."
    ]
    lines += [
        f"  {w.transect_id}{w.which}: surge possible between {_clock(w.start)} and "
        f"{_clock_end(w.end)}, only if the dam forms and breaches"
        for w in surge.windows
    ]
    lines += [
        f"  {w.transect_id}{w.which}: modelled surge window closed {_clock_end(w.end)}; "
        "NOT an all-clear"
        for w in surge.closed
    ]
    return lines


def _provenance_lines(forecast: CascadeForecast, status: CAPStatus) -> list[str]:
    return [
        f"Modelled in AOI {forecast.aoi_id}, origin {_clock(forecast.origin_time_utc)}, by "
        f"{forecast.model.name} v{forecast.model.version} (provenance "
        f"{forecast.model.provenance}), confidence tier {forecast.confidence_tier}, which gives "
        f"CAP status {status}.",
        NOT_VALIDATED_NOTE,
        NOT_AN_AUTHORITY_NOTE,
    ]


def _description(
    forecast: CascadeForecast,
    status: CAPStatus,
    sent: datetime,
    timing: AlertTiming,
    surge: PossibleSurge | None,
) -> str:
    lines = [] if timing.stale_reason is None else [f"{STALE_MARKER}: {timing.stale_reason}."]
    lines.append("Rock-ice avalanche and debris flow, modelled arrivals:")
    lines += [
        _arrival_line(arrival, window, sent)
        for arrival, window in zip(
            forecast.transect_arrivals, primary_windows(forecast), strict=True
        )
    ]
    if not forecast.transect_arrivals:
        lines.append(
            "  No transect in this AOI is reached by the forecast. That is the model's output, "
            "not a statement that the corridor is safe."
        )
    damming = forecast.damming
    if surge is not None:
        # Repeated from the surge block for a reader whose software shows only the first one.
        lines += _surge_lines(surge)
    elif damming is not None and (damming.probability.high > 0 or damming.secondary_surges):
        highest = damming.probability.high
        given = f"This forecast gave a landslide dam a probability of up to {_chance(highest)}"
        lines.append(
            f"{given}, below the {SURGE_PROBABILITY_FLOOR:g} at which serac announces a possible "
            "surge. That limit is an assumption, not a finding that no surge can happen."
            if highest < SURGE_PROBABILITY_FLOOR
            else f"{given} and is too old to say what became of it."
        )
        if listed := ", ".join(dict.fromkeys(s.transect_id for s in damming.secondary_surges)):
            lines.append(f"Places it lists for such a surge: {listed}. NOT an all-clear.")
    return "\n".join([*lines, *_provenance_lines(forecast, status)])


def _instruction(status: CAPStatus, *, evacuate: bool) -> str:
    """Matches `responseType`: software acts on one while a person reads the other."""
    if status == "Actual" and evacuate:
        return (
            "Move away from the river channel and low terraces to high ground now. Do not cross "
            "the river and do not wait to see the flow. Do not go back until the local "
            "disaster-management authority says so."
        )
    if status == "Actual":
        return (
            "Stay away from the river channel and follow the local disaster-management authority."
        )
    if status == "Exercise":
        return (
            "Exercise only. Do not act on this message operationally. It is addressed to serac "
            "operators so that the alerting path can be observed end to end."
        )
    return "No action. This is a test message."
