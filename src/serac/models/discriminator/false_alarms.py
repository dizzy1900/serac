"""False alarms per day of continuous record, with an exact interval.

A detection probability means nothing without the rate at which the same detector alarms on
nothing. M1 v0 was published without one, and its one streaming "detection" turned out to be
indistinguishable from its background alarms (`reports/m1/streaming_review_2026-12-24.json`).
`validate-discriminator` therefore treats a missing rate as an unmet criterion, and a rate whose
upper bound passes `MAX_FALSE_ALARMS_PER_DAY` as another.

Bounds are Garwood's exact Poisson limits (doi:10.1093/biomet/28.3-4.437). They assume alarms
that arrive independently. A detector that falls silent after each alarm cannot do that, so near
its ceiling the interval is nominal only: the upper limit is cut at the ceiling, and neither limit
says anything about how the rate varies from day to day or place to place.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

FALSE_ALARM_RATE_PATH: Final = Path("reports/m1/false_alarm_rate.json")
# The limit v2 registered as rule G1, before any v2 or v0 rate had been measured.
MAX_FALSE_ALARMS_PER_DAY: Final = 0.10
DAY_S: Final = 86_400.0


def poisson_upper(count: int, confidence: float = 0.95) -> float:
    """One-sided exact upper bound on a Poisson mean, given `count` events."""
    from scipy.stats import chi2

    return float(chi2.ppf(confidence, 2 * (count + 1)) / 2.0)


def poisson_lower(count: int, confidence: float = 0.95) -> float:
    """One-sided exact lower bound on a Poisson mean, given `count` events."""
    from scipy.stats import chi2

    return 0.0 if count == 0 else float(chi2.ppf(1.0 - confidence, 2 * count) / 2.0)


class FalseAlarmRate(BaseModel):
    """Alarms raised by one detector configuration on continuous background record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    measured_at_utc: AwareDatetime
    detector: str = Field(min_length=1)
    mode: str = Field(min_length=1)
    threshold: float
    model_sha256: str | None = None
    exposure_days: float = Field(gt=0)
    n_alarms: int = Field(ge=0)
    per_day: float = Field(ge=0)
    per_day_low_95_two_sided: float = Field(ge=0)
    per_day_high_95_two_sided: float = Field(ge=0)
    ceiling_per_day: float | None = Field(
        default=None, gt=0, description="Most alarms a day the detector's own cooldown allows."
    )
    interval_is_nominal: bool = Field(
        default=False, description="True when a cooldown makes the Poisson interval inexact."
    )
    streams: list[str] = Field(min_length=1, description="What record the alarms were counted on.")
    notes: list[str] = Field(default_factory=list)


def summarise(
    *,
    measured_at_utc: AwareDatetime,
    detector: str,
    mode: str,
    threshold: float,
    model_sha256: str | None,
    exposure_days: float,
    n_alarms: int,
    streams: list[str],
    cooldown_s: float | None = None,
    notes: list[str] | None = None,
) -> FalseAlarmRate:
    """Rate and two-sided 95% interval from a count and an exposure, capped by the cooldown."""
    ceiling = None if cooldown_s is None else DAY_S / cooldown_s
    high = poisson_upper(n_alarms, 0.975) / exposure_days
    return FalseAlarmRate(
        measured_at_utc=measured_at_utc,
        detector=detector,
        mode=mode,
        threshold=threshold,
        model_sha256=model_sha256,
        exposure_days=exposure_days,
        n_alarms=n_alarms,
        per_day=n_alarms / exposure_days,
        per_day_low_95_two_sided=poisson_lower(n_alarms, 0.975) / exposure_days,
        per_day_high_95_two_sided=high if ceiling is None else min(high, ceiling),
        ceiling_per_day=ceiling,
        interval_is_nominal=ceiling is not None,
        streams=streams,
        notes=notes or [],
    )
