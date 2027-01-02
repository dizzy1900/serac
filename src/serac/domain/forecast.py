"""L3 cascade forecast contract: interface only.

Nothing in serac populates a `CascadeForecast` until Prompt 2 delivers the runout surrogate.
Stubs may build one with `ForecastModel.provenance == "stub"`, which forces
`confidence_tier == "unqualified"`. Every numeric output is a `Range` whose `source_refs`
name the model run (or fixture) that produced it, never a document.
"""

from __future__ import annotations

import itertools
import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from serac.domain.common import DOMAIN_CONFIG, SEMVER_PATTERN, Range, RangeUnit, Slug
from serac.domain.geometry import MultiPolygon, Point, Polygon

FORECAST_CONTRACT_VERSION = "0.5.0"
"""0.3.0: every range's unit is enforced, and arrivals cannot precede what they follow.
0.4.0: two optional lists, `transect_reach` and `volume_classes`. Each key is left out while it is
unused, so a reader of the 0.3.0 schema still accepts such a message.
0.5.0: depths, discharges and dam sizes are not negative, and no arrival or lead time is later
than `LONGEST_SIMULATION_MIN`. An older message that breaks one of these is refused
now; it is still a message of its own version, and its own schema reads it
(`contracts/README.md`)."""

LONGEST_SIMULATION_MIN = 360.0
"""The length, in minutes, of the longest simulation serac runs: six hours, the horizon of the
runout design (`design_v2.HORIZON_S`, which a test compares with this). No forecast can know of an
arrival later than that, so none may give one. It says nothing of when a real flow arrives: a later
arrival is not forecast, and is left out. It does not bound the time a dam stands."""


def _unused(value: object) -> bool:
    """The key of an unused optional field is left out of the message."""
    return value is None


class ModelProvenance(StrEnum):
    """What produced the numbers."""

    stub = "stub"
    surrogate = "surrogate"
    simulator = "simulator"


class ConfidenceTier(StrEnum):
    """Qualitative confidence; `unqualified` is the only tier a stub may claim."""

    unqualified = "unqualified"
    low = "low"
    medium = "medium"
    high = "high"


class ForecastModel(BaseModel):
    """Identity of the model that produced a forecast."""

    model_config = DOMAIN_CONFIG

    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    provenance: ModelProvenance
    run_id: Slug | None = None


class TransectArrival(BaseModel):
    """Forecast arrival at one transect. Times are minutes after `origin_time_utc`."""

    model_config = DOMAIN_CONFIG

    transect_id: Slug
    arrival_time_min: Annotated[
        Range, RangeUnit("min", minimum=0, maximum=LONGEST_SIMULATION_MIN)
    ] = Field(description="Not later than the simulations run: six hours, or `horizon_min`")
    peak_stage_m: Annotated[Range, RangeUnit("m", minimum=0)] | None = None
    peak_discharge_m3s: Annotated[Range, RangeUnit("m3s", minimum=0)] | None = None
    lead_time_min: Annotated[Range, RangeUnit("min", maximum=LONGEST_SIMULATION_MIN)] | None = (
        Field(
            default=None,
            description="Minutes between the first alert and arrival. Negative where the flow "
            "is there before the alert. Never longer than the arrival, since no alert is before "
            "the origin",
        )
    )

    @model_validator(mode="after")
    def _lead_within_arrival(self) -> Self:
        lead, arrival = self.lead_time_min, self.arrival_time_min
        if lead is not None and (lead.low > arrival.low or lead.high > arrival.high):
            raise ValueError(
                f"lead_time_min {lead.low:g}-{lead.high:g} is longer than arrival_time_min "
                f"{arrival.low:g}-{arrival.high:g}: an alert cannot be before the origin"
            )
        return self


class SecondarySurge(BaseModel):
    """A surge released by a landslide-dam breach, arriving after the primary flow.

    Cascade rules v0: the breach model is parametric, so `label` must name the rule set that
    produced the estimate and every number is a `Range`.
    """

    model_config = DOMAIN_CONFIG

    origin_chainage_km: float = Field(ge=0, allow_inf_nan=False)
    transect_id: Slug
    arrival_after_breach_min: Annotated[
        Range, RangeUnit("min", minimum=0, maximum=LONGEST_SIMULATION_MIN)
    ] = Field(description="At most six hours: serac forecasts nothing further out")
    peak_discharge_m3s: Annotated[Range, RangeUnit("m3s", minimum=0)] | None = None
    label: str = Field(min_length=1, description="e.g. 'cascade rules v0'")


class DammingEstimate(BaseModel):
    """Whether, where and how large a landslide dam / barrier lake may form."""

    model_config = DOMAIN_CONFIG

    probability: Annotated[Range, RangeUnit("probability", minimum=0, maximum=1)]
    dam_location: Point | None = None
    dam_height_m: Annotated[Range, RangeUnit("m", minimum=0)] | None = None
    lake_volume_m3: Annotated[Range, RangeUnit("m3", minimum=0)] | None = None
    breach_time_after_formation_min: Annotated[Range, RangeUnit("min", minimum=0)] | None = Field(
        default=None,
        description="Null when the breach is not dated, which never means that the dam holds. It "
        "has no upper limit: nothing serac runs says when a dam breaks, and a dam can stand for "
        "months. Where the forecast also lists a surge at a transect and an arrival, serac's alert "
        "about the surge can stay in force as long as this says.",
    )
    secondary_surges: list[SecondarySurge] = Field(default_factory=list)


class TransectReach(BaseModel):
    """In how many of the simulations the flow arrived at one place within a time limit.

    The chance is a **share of the simulations, not a proven probability**. It says what a model did
    under stated assumptions, with no allowance for the model being wrong. No value of it, and no
    count of 0, says that a real flow will not arrive.
    """

    model_config = DOMAIN_CONFIG

    transect_id: Slug
    probability: Annotated[Range, RangeUnit("probability", minimum=0, maximum=1)] = Field(
        description="A share of the simulations, not a proven probability. `best` is runs_arrived "
        "/ runs_used. A failed run is not known to have arrived, so with failed runs `best` can "
        "only be too low, and `high` counts every one of them as an arrival. `low` and `high` are "
        "not limits on what a real flow can do."
    )
    horizon_min: float = Field(
        gt=0,
        le=LONGEST_SIMULATION_MIN,
        allow_inf_nan=False,
        description="Length of the simulations, in minutes after `origin_time_utc`. Nothing is "
        "said about an arrival after it.",
    )
    runs_used: int = Field(ge=1, description="Simulations behind this row: the four counts added")
    runs_arrived: int = Field(
        ge=0,
        description="Arrived within the horizon: deeper than the depth that the forecast's "
        "`assumptions` name. A shallower flow does not count as an arrival.",
    )
    runs_stopped_short: int = Field(
        ge=0, description="Not here at the horizon, and the front hardly moved any more"
    )
    runs_still_moving: int = Field(
        ge=0, description="Not here at the horizon, and still moving: a later arrival is open"
    )
    runs_failed: int = Field(ge=0, description="Did not complete: nothing is known about them")

    @model_validator(mode="after")
    def _counts(self) -> Self:
        problems: list[str] = []
        parts = (self.runs_arrived, self.runs_stopped_short, self.runs_still_moving)
        if sum(parts) + self.runs_failed != self.runs_used:
            problems.append(f"the four counts do not add up to runs_used={self.runs_used}")
        share = self.runs_arrived / self.runs_used
        possible = (self.runs_arrived + self.runs_failed) / self.runs_used
        best = self.probability.best
        if best is None or not math.isclose(best, share, abs_tol=1e-9):
            problems.append(f"probability.best={best} is not runs_arrived / runs_used={share}")
        if self.probability.high < possible - 1e-9:
            problems.append(
                f"probability.high={self.probability.high} leaves out failed runs: {possible}"
            )
        if self.probability.high == 0.0:
            problems.append("probability.high=0 would say that an arrival is impossible")
        if problems:
            raise ValueError("; ".join(problems))
        return self


def _arrival_mismatch(arrivals: list[TransectArrival], reach: list[TransectReach]) -> list[str]:
    """An arrival is given exactly where at least one run arrived, and within its runs' length."""
    given = {a.transect_id for a in arrivals}
    arrived = {r.transect_id for r in reach if r.runs_arrived > 0}
    problems: list[str] = []
    if extra := sorted(given - arrived):
        problems.append(f"an arrival is given where no run arrived: {extra}")
    if missing := sorted(arrived - given):
        problems.append(f"runs arrived and no arrival is given: {missing}")
    horizons = {r.transect_id: r.horizon_min for r in reach}
    if late := sorted(
        a.transect_id
        for a in arrivals
        if a.transect_id in horizons and a.arrival_time_min.high > horizons[a.transect_id]
    ):
        problems.append(f"an arrival is later than the horizon of the simulations: {late}")
    return problems


def _repeated(ids: list[str]) -> list[str]:
    return sorted({i for i in ids if ids.count(i) > 1})


class VolumeClass(BaseModel):
    """The same forecast from the simulations of one volume class, when no volume is known.

    No class is called likely, and the number of runs in a class is a convention of how the
    simulations were drawn. It is no evidence about the size of the slide. A class answers one
    question: what would the simulations say if the volume turned out to lie here?
    """

    model_config = DOMAIN_CONFIG

    class_number: int = Field(ge=1, description="From 1, the smallest volumes, upwards")
    class_count: int = Field(ge=2)
    label: str = Field(
        description="Always 'class <class_number> of <class_count>, volume not known'. Show it "
        "wherever a number of this class is shown."
    )
    volume_m3: Annotated[Range, RangeUnit("m3", minimum=0)] = Field(
        description="The edges of the class: a convention, no estimate and no supplied volume"
    )
    used_volume_m3: Annotated[Range, RangeUnit("m3", minimum=0)] = Field(
        description="The volumes its runs were taken from. Wider than `volume_m3` if `widened`"
    )
    widened: bool = Field(
        description="True if the class held too few runs and took some from beyond its edges. Its "
        "numbers then also describe volumes outside the class."
    )
    runs_used: int = Field(
        ge=0, description="0 if the class gives no numbers. More runs do not make a class likelier"
    )
    transect_reach: list[TransectReach] | None = Field(
        default=None,
        min_length=1,
        exclude_if=_unused,
        description="The share of this class's runs that arrive at each place. A place that is not "
        "listed is not stated, which never means that the flow does not arrive there. If the field "
        "is missing, the class gives no numbers and `shortfalls` says why, for example because "
        "none of its runs fits what was observed. That does not rule the class out.",
    )
    transect_arrivals: list[TransectArrival] = Field(
        description="Given arrival, at each place that at least one run of the class reached, "
        "however few. A place that is in `transect_reach` and not here was reached by none of "
        "them, which does not mean that a real flow will not arrive."
    )
    shortfalls: list[str] = Field(
        description="What the runs of this class cannot support, for example too few arrivals for "
        "a 5 % bound. Empty does not mean that the class is reliable: every reason in the "
        "forecast's `assumptions` holds for its classes too."
    )

    @model_validator(mode="after")
    def _consistency(self) -> Self:
        problems: list[str] = []
        label = f"class {self.class_number} of {self.class_count}, volume not known"
        if self.class_number > self.class_count or self.label != label:
            problems.append(f"label {self.label!r} is not {label!r}")
        edges, used = self.volume_m3, self.used_volume_m3
        if edges.best is not None or used.best is not None:
            problems.append("no volume is known, so neither volume range may carry a best value")
        if used.low > edges.low or used.high < edges.high:
            problems.append("used_volume_m3 does not cover the class")
        if self.widened != ((used.low, used.high) != (edges.low, edges.high)):
            problems.append(f"widened={self.widened} disagrees with the two volume ranges")
        reach = self.transect_reach or []
        if (self.runs_used == 0) != (not reach):
            problems.append("a class gives a chance of arrival exactly when it used runs")
        if not reach and not self.shortfalls:
            problems.append("a class without numbers must say why in shortfalls")
        if repeated := _repeated([r.transect_id for r in reach]):
            problems.append(f"transect_reach: transect_id repeated {repeated}")
        if repeated := _repeated([a.transect_id for a in self.transect_arrivals]):
            problems.append(f"transect_arrivals: transect_id repeated {repeated}")
        if any(r.runs_used != self.runs_used for r in reach):
            problems.append("transect_reach counts other runs than runs_used")
        problems += _arrival_mismatch(self.transect_arrivals, reach)
        if problems:
            raise ValueError("; ".join(problems))
        return self


class CascadeForecast(BaseModel):
    """The L3 output for one detection: footprint, arrivals per transect, damming."""

    model_config = DOMAIN_CONFIG

    contract_version: str = Field(default=FORECAST_CONTRACT_VERSION, pattern=SEMVER_PATTERN)
    forecast_id: Slug
    aoi_id: Slug
    event_id: Slug | None = Field(default=None, description="Set when replaying a known event")
    detection_id: Slug | None = None
    issued_utc: AwareDatetime
    origin_time_utc: AwareDatetime
    source_location: Point | None = None
    source_volume_m3: Annotated[Range, RangeUnit("m3", minimum=0)]
    runout_km: Annotated[Range, RangeUnit("km", minimum=0)]
    footprint: Polygon | MultiPolygon | None = None
    transect_arrivals: list[TransectArrival] = Field(default_factory=list)
    transect_reach: list[TransectReach] | None = Field(
        default=None,
        min_length=1,
        exclude_if=_unused,
        description="The share of the simulations that arrive at each place: not a proven "
        "probability. If this field is missing, or a place is not in it, the chance is not stated. "
        "That never means that the flow does not arrive. With it, a place in `transect_arrivals` "
        "is one that at least one run reached, however few.",
    )
    volume_classes: list[VolumeClass] | None = Field(
        default=None,
        min_length=2,
        exclude_if=_unused,
        description="Only when no volume is known: the forecast again for each part of the volume "
        "range, beside the one for the whole range. No class is called likely, and the order of "
        "the list is by size only. If this field is missing, nothing is stated by class.",
    )
    damming: DammingEstimate | None = None
    model: ForecastModel
    confidence_tier: ConfidenceTier
    assumptions: list[str] = Field(default_factory=list)

    @field_validator("issued_utc", "origin_time_utc")
    @classmethod
    def _in_utc(cls, value: datetime) -> datetime:
        """Arrivals are minutes added to origin. In a zone with daylight saving that is wall-clock
        arithmetic, and an arrival that crosses the change comes out an hour wrong."""
        try:
            return value.astimezone(UTC)
        except OverflowError as exc:  # else it is no refusal by the contract, but a crash
            raise ValueError(f"{value.isoformat()} is too far away to be a date in UTC") from exc

    @model_validator(mode="after")
    def _consistency(self) -> Self:
        problems: list[str] = []
        if (
            self.model.provenance == ModelProvenance.stub
            and self.confidence_tier != ConfidenceTier.unqualified
        ):
            problems.append("confidence_tier: a stub model may only claim 'unqualified'")
        if self.issued_utc < self.origin_time_utc:
            problems.append("issued_utc precedes origin_time_utc")
        if duplicates := _repeated([t.transect_id for t in self.transect_arrivals]):
            problems.append(f"transect_arrivals: transect_id repeated {duplicates}")
        if self.transect_reach is not None:
            if duplicates := _repeated([r.transect_id for r in self.transect_reach]):
                problems.append(f"transect_reach: transect_id repeated {duplicates}")
            problems += _arrival_mismatch(self.transect_arrivals, self.transect_reach)
            if len({(r.runs_used, r.horizon_min) for r in self.transect_reach}) > 1:
                problems.append("transect_reach: the rows are not of the same runs and horizon")
        if self.volume_classes is not None:
            problems += self._class_problems(self.volume_classes)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _class_problems(self, classes: list[VolumeClass]) -> list[str]:
        """The classes are all there, in order, side by side, and cover the whole range."""
        problems: list[str] = []
        numbers = [(c.class_number, c.class_count) for c in classes]
        if numbers != [(k, len(classes)) for k in range(1, len(classes) + 1)]:
            problems.append(f"volume_classes: {numbers} are not all classes in order")
        if any(a.volume_m3.high != b.volume_m3.low for a, b in itertools.pairwise(classes)):
            problems.append("volume_classes: a gap or an overlap between two classes")
        whole = (self.source_volume_m3.low, self.source_volume_m3.high)
        if (classes[0].volume_m3.low, classes[-1].volume_m3.high) != whole:
            problems.append("volume_classes: they do not cover exactly source_volume_m3")
        if any(
            c.used_volume_m3.low < whole[0] or c.used_volume_m3.high > whole[1] for c in classes
        ):
            problems.append("volume_classes: runs from outside source_volume_m3")
        rows = [(r.transect_id, r.horizon_min) for r in self.transect_reach or []]
        if any(
            c.transect_reach is not None
            and [(r.transect_id, r.horizon_min) for r in c.transect_reach] != rows
            for c in classes
        ):
            problems.append("volume_classes: other places or horizons than in transect_reach")
        if not rows:
            problems.append("volume_classes: transect_reach of the whole range is missing")
        if self.source_volume_m3.best is not None:
            problems.append("volume_classes: source_volume_m3 has a best value, so it is known")
        return problems


CONTRACTS: dict[str, type[BaseModel]] = {"cascade-forecast": CascadeForecast}
