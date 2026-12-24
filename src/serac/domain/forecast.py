"""L3 cascade forecast contract: interface only.

Nothing in serac populates a `CascadeForecast` until Prompt 2 delivers the runout surrogate.
Stubs may build one with `ForecastModel.provenance == "stub"`, which forces
`confidence_tier == "unqualified"`. Every numeric output is a `Range` whose `source_refs`
name the model run (or fixture) that produced it, never a document.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from serac.domain.common import DOMAIN_CONFIG, SEMVER_PATTERN, Range, RangeUnit, Slug
from serac.domain.geometry import MultiPolygon, Point, Polygon

FORECAST_CONTRACT_VERSION = "0.3.0"
"""0.3.0: every range's unit is enforced, and arrivals cannot precede what they follow."""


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
    arrival_time_min: Annotated[Range, RangeUnit("min", minimum=0)]
    peak_stage_m: Annotated[Range, RangeUnit("m")] | None = None
    peak_discharge_m3s: Annotated[Range, RangeUnit("m3s")] | None = None
    lead_time_min: Annotated[Range, RangeUnit("min")] | None = Field(
        default=None, description="Minutes between the first alert and arrival"
    )


class SecondarySurge(BaseModel):
    """A surge released by a landslide-dam breach, arriving after the primary flow.

    Cascade rules v0: the breach model is parametric, so `label` must name the rule set that
    produced the estimate and every number is a `Range`.
    """

    model_config = DOMAIN_CONFIG

    origin_chainage_km: float = Field(ge=0, allow_inf_nan=False)
    transect_id: Slug
    arrival_after_breach_min: Annotated[Range, RangeUnit("min", minimum=0)]
    peak_discharge_m3s: Annotated[Range, RangeUnit("m3s")] | None = None
    label: str = Field(min_length=1, description="e.g. 'cascade rules v0'")


class DammingEstimate(BaseModel):
    """Whether, where and how large a landslide dam / barrier lake may form."""

    model_config = DOMAIN_CONFIG

    probability: Annotated[Range, RangeUnit("probability", minimum=0, maximum=1)]
    dam_location: Point | None = None
    dam_height_m: Annotated[Range, RangeUnit("m")] | None = None
    lake_volume_m3: Annotated[Range, RangeUnit("m3")] | None = None
    breach_time_after_formation_min: Annotated[Range, RangeUnit("min", minimum=0)] | None = None
    secondary_surges: list[SecondarySurge] = Field(default_factory=list)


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
    damming: DammingEstimate | None = None
    model: ForecastModel
    confidence_tier: ConfidenceTier
    assumptions: list[str] = Field(default_factory=list)

    @field_validator("issued_utc", "origin_time_utc")
    @classmethod
    def _in_utc(cls, value: datetime) -> datetime:
        """Arrivals are minutes added to origin. In a zone with daylight saving that is wall-clock
        arithmetic, and an arrival that crosses the change comes out an hour wrong."""
        return value.astimezone(UTC)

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
        ids = [t.transect_id for t in self.transect_arrivals]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            problems.append(f"transect_arrivals: transect_id repeated {duplicates}")
        if problems:
            raise ValueError("; ".join(problems))
        return self


CONTRACTS: dict[str, type[BaseModel]] = {"cascade-forecast": CascadeForecast}
