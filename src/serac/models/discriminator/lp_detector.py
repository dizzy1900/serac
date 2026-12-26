"""M1 v2: the long-period detector, stage A plus the checks that turn a trigger into an alarm.

Stage A (`longperiod.py`) finds wave packets at 20-50 s. Almost all of them are earthquakes, so
each trigger must then pass three physical checks on the same sites:

* **Quiet during.** A landslide recorded 11 degrees away or more leaves 0.5-2 Hz at background
  level. The body waves of an earthquake large enough to trigger stage A do not.
* **Quiet before.** Surface waves of a distant earthquake arrive after its short-period P wave,
  so a short-period burst in the half hour before the packet marks one.
* **Long-period rich.** Peak 20-50 s velocity over peak 0.5-2 Hz velocity on one channel. The gain
  cancels, so no instrument response is needed.

What is left is mostly surface waves of M5 earthquakes too far away for a visible P wave. Those
are removed by a mask from an earthquake catalogue, which is only allowed to know of an
earthquake `CATALOGUE_DELAY_S` after its origin. The mask is a separate step and every result is
reported with and without it.

This is a detector design under test. It is not validated, it does not classify or locate, and at
the distances of the open stations around High Mountain Asia it cannot decide within three minutes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from serac.models.discriminator.longperiod import (
    BAND_HZ,
    FILTER_ORDER,
    STEP_S,
    ScanConfig,
    SourceGrid,
    Trigger,
)
from serac.models.discriminator.lp_sites import KM_PER_DEGREE, Site, degrees_between

SHORT_BAND_HZ: Final = (0.5, 2.0)
SHORT_SETTLE_S: Final = 30
LONG_SETTLE_S: Final = 200
LOOKBACK_S: Final = 1750.0
MIN_SHORT_PERIOD_SITES: Final = 4
MIN_SEGMENT_S: Final = 900
FASTEST_BODY_WAVE_KM_S: Final = 8.5
SURFACE_WAVE_RANGE_KM_S: Final = (2.7, 4.2)
SOURCE_DURATION_S: Final = 150.0
NOISE_PERCENTILE: Final = 25.0
# Broadband is read to this long after the onset and no further, on background and events alike:
# a longer look on events than on background would score the two with different detectors.
DECISION_TAIL_S: Final = 400.0

MASK_MIN_MAGNITUDE: Final = 5.0
CATALOGUE_DELAY_S: Final = 1200.0
MASK_VELOCITY_KM_S: Final = (9.0, 2.4)
MASK_PAD_S: Final = (200.0, 900.0)
EPISODE_GAP_S: Final = 1800.0


class Thresholds(BaseModel):
    """Everything development data may choose."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    emergence_ratio: float = Field(gt=1.0)
    max_short_period_ratio: float = Field(
        gt=1.0, description="Highest 0.5-2 Hz peak over noise allowed, during and before."
    )
    min_log10_long_over_short: float

    @property
    def scan(self) -> ScanConfig:
        return ScanConfig(emergence_ratio=self.emergence_ratio, site_fraction=0.5)


class ShortPeriodCheck(BaseModel):
    """Medians over sites of the three short-period statistics at one trigger."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    n_sites: int = Field(ge=0)
    during_ratio: float | None = None
    before_ratio: float | None = None
    log10_long_over_short: float | None = None

    @property
    def usable(self) -> bool:
        return self.n_sites >= MIN_SHORT_PERIOD_SITES

    def passes(self, thresholds: Thresholds) -> bool:
        if (
            self.during_ratio is None
            or self.before_ratio is None
            or self.log10_long_over_short is None
        ):
            return False
        return (
            self.usable
            and self.during_ratio <= thresholds.max_short_period_ratio
            and self.before_ratio <= thresholds.max_short_period_ratio
            and self.log10_long_over_short >= thresholds.min_log10_long_over_short
        )


@dataclass(frozen=True)
class Segment:
    """One broadband record reduced to one value per second in each band, in counts."""

    start_epoch: float
    short: np.ndarray
    long: np.ndarray

    def peak(self, band: str, start: float, end: float) -> float:
        values = getattr(self, band)
        first = max(0, int(start - self.start_epoch))
        part = values[first : max(first, int(end - self.start_epoch))]
        part = part[np.isfinite(part)]
        return float(part.max()) if part.size > 5 else float("nan")

    def covers(self, start: float, end: float) -> bool:
        return self.start_epoch <= start and self.start_epoch + self.short.size >= end


def reduce_record(samples: np.ndarray, rate_hz: float, start_epoch: float) -> Segment | None:
    """Causal band filters on one gap-free record. None when it is too short or too slow."""
    from scipy.signal import butter, sosfilt

    per_second = round(rate_hz)
    n = samples.size // max(per_second, 1)
    if n < MIN_SEGMENT_S or rate_hz < 10.0:
        return None
    x = np.asarray(samples, dtype=np.float64)
    x = x - x.mean()
    sos = butter(FILTER_ORDER, SHORT_BAND_HZ, btype="band", fs=rate_hz, output="sos")
    filtered = sosfilt(sos, x)[: n * per_second].reshape(n, per_second)
    short = np.sqrt((filtered**2).mean(axis=1))
    short[:SHORT_SETTLE_S] = np.nan
    seconds = x[: n * per_second].reshape(n, per_second).mean(axis=1)
    seconds = seconds - np.median(seconds[:60])
    sos = butter(FILTER_ORDER, BAND_HZ, btype="band", fs=1.0, output="sos")
    long = np.abs(sosfilt(sos, seconds))
    long[:LONG_SETTLE_S] = np.nan
    return Segment(start_epoch, np.asarray(short), np.asarray(long))


def record_must_reach(onset_epoch: float) -> float:
    """Broadband ending before this is not used, so no decision can be made before it either."""
    return onset_epoch + DECISION_TAIL_S - 20.0


def prior_burst_ratio(
    sites: Sequence[Site],
    segments: Mapping[str, Sequence[Segment]],
    epoch: float,
    first_arrival: Mapping[str, float],
) -> float | None:
    """The "quiet before" statistic alone, for a packet that is only supposed to be there.

    Used at random times to measure how often the detector could not have alarmed at all.
    """
    rows: list[float] = []
    for site in sites:
        for segment in segments.get(site.key, ()):
            if not segment.covers(epoch - 1200.0, record_must_reach(epoch)):
                continue
            before = _before(segment, epoch, first_arrival[site.key])
            if before is None:
                continue
            rows.append(float(before.max()) / float(np.percentile(before, NOISE_PERCENTILE)))
            break
    return float(np.median(rows)) if len(rows) >= MIN_SHORT_PERIOD_SITES else None


def _before(segment: Segment, onset_epoch: float, first: float) -> np.ndarray | None:
    """Short-period values from the look-back to just before the first body wave could arrive."""
    begin = max(0, int(onset_epoch - LOOKBACK_S - segment.start_epoch))
    values = segment.short[begin : max(begin, int(first - 20.0 - segment.start_epoch))]
    values = values[np.isfinite(values)]
    if values.size < 60 or not float(np.percentile(values, NOISE_PERCENTILE)) > 0:
        return None
    return np.asarray(values)


def implied_origin(trigger: Trigger, sites: Sequence[Site], onset_epoch: float) -> float:
    """Origin time of the best stage A source: onset at the mean distance less its travel time."""
    km = [
        degrees_between(trigger.latitude, trigger.longitude, s.latitude, s.longitude)
        * KM_PER_DEGREE
        for s in sites
    ]
    return onset_epoch - float(np.mean(km)) / trigger.speed_km_s


def last_sample_needed(trigger: Trigger, sites: Sequence[Site], onset_epoch: float) -> float:
    """When the slowest surface wave has passed the farthest site of the best source."""
    farthest = max(
        degrees_between(trigger.latitude, trigger.longitude, s.latitude, s.longitude)
        * KM_PER_DEGREE
        for s in sites
    )
    origin = implied_origin(trigger, sites, onset_epoch)
    return origin + farthest / SURFACE_WAVE_RANGE_KM_S[0] + SOURCE_DURATION_S


def check_short_period(
    trigger: Trigger,
    sites: Sequence[Site],
    segments: Mapping[str, Sequence[Segment]],
    onset_epoch: float,
) -> ShortPeriodCheck:
    """The three statistics for one trigger from whichever sites have broadband data."""
    origin = implied_origin(trigger, sites, onset_epoch)
    rows: list[tuple[float, float, float]] = []
    for site in sites:
        km = (
            degrees_between(trigger.latitude, trigger.longitude, site.latitude, site.longitude)
            * KM_PER_DEGREE
        )
        first = origin + km / FASTEST_BODY_WAVE_KM_S - 20.0
        surface = origin + km / SURFACE_WAVE_RANGE_KM_S[1] - 60.0
        last = min(
            origin + km / SURFACE_WAVE_RANGE_KM_S[0] + SOURCE_DURATION_S,
            onset_epoch + DECISION_TAIL_S,
        )
        for segment in segments.get(site.key, ()):
            if not segment.covers(onset_epoch - 1200.0, record_must_reach(onset_epoch)):
                continue
            before = _before(segment, onset_epoch, first)
            if before is None:
                continue
            noise = float(np.percentile(before, NOISE_PERCENTILE))
            during = segment.peak("short", first, last)
            long_peak = segment.peak("long", surface, last)
            if not during > 0 or not long_peak > 0:
                continue
            rows.append(
                (during / noise, float(before.max()) / noise, float(np.log10(long_peak / during)))
            )
            break
    if not rows:
        return ShortPeriodCheck(n_sites=0)
    during_ratio, before_ratio, long_over_short = np.median(np.array(rows), axis=0)
    return ShortPeriodCheck(
        n_sites=len(rows),
        during_ratio=float(during_ratio),
        before_ratio=float(before_ratio),
        log10_long_over_short=float(long_over_short),
    )


@dataclass(frozen=True)
class CatalogueQuake:
    """The four numbers the mask needs."""

    event_id: str
    epoch: float
    latitude: float
    longitude: float
    magnitude: float


def masking_quake(
    onset_epoch: float,
    decision_epoch: float,
    latitude: float,
    longitude: float,
    quakes: Sequence[CatalogueQuake],
    *,
    fastest_km_s: float = MASK_VELOCITY_KM_S[0],
) -> CatalogueQuake | None:
    """A catalogued earthquake whose waves cover the packet and which was known at the decision.

    The registered fastest velocity is too slow for distant earthquakes: P, PKIKP and PP reach
    100 degrees and beyond before surface distance over 9 km/s less the pad, so they are not
    masked (`reports/m1/v2/REPORT.md`). `fastest_km_s` exists to measure what that cost.
    """
    for quake in quakes:
        if quake.magnitude < MASK_MIN_MAGNITUDE:
            continue
        if decision_epoch - quake.epoch < CATALOGUE_DELAY_S:
            continue
        km = degrees_between(latitude, longitude, quake.latitude, quake.longitude) * KM_PER_DEGREE
        start = quake.epoch + km / fastest_km_s - MASK_PAD_S[0]
        end = quake.epoch + km / MASK_VELOCITY_KM_S[1] + MASK_PAD_S[1]
        if start <= onset_epoch <= end:
            return quake
    return None


class Assessed(BaseModel):
    """One stage A trigger with every check attached, before any threshold is applied."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trigger: Trigger
    onset_epoch: float
    decision_epoch: float = Field(
        description="When the trigger is final and the last sample the checks use has arrived."
    )
    short_period: ShortPeriodCheck
    masked_by: str | None = Field(
        default=None, description="Catalogue id, or null when no known earthquake covers it."
    )

    def alarms(self, thresholds: Thresholds, *, use_mask: bool, if_unusable: bool) -> bool:
        """`if_unusable` decides a trigger with too little broadband data: true on background,
        false on an event, so missing data never flatters the detector."""
        if self.trigger.log10_emergence < np.log10(thresholds.emergence_ratio):
            return False
        if use_mask and self.masked_by is not None:
            return False
        if not self.short_period.usable:
            return if_unusable
        return self.short_period.passes(thresholds)


def assess(
    trigger: Trigger,
    grid: SourceGrid,
    sites: Sequence[Site],
    stream_start_epoch: float,
    segments: Mapping[str, Sequence[Segment]],
    quakes: Sequence[CatalogueQuake],
    centre: tuple[float, float],
) -> Assessed:
    onset = stream_start_epoch + trigger.step * STEP_S
    broadband = min(last_sample_needed(trigger, sites, onset), onset + DECISION_TAIL_S)
    settled = stream_start_epoch + trigger.last_step_compared * STEP_S + grid.decision_delay_s
    decision = max(settled, broadband, record_must_reach(onset))
    quake = masking_quake(onset, decision, centre[0], centre[1], quakes)
    return Assessed(
        trigger=trigger,
        onset_epoch=onset,
        decision_epoch=decision,
        short_period=check_short_period(trigger, sites, segments, onset),
        masked_by=None if quake is None else quake.event_id,
    )


def episodes(alarms: Sequence[Assessed]) -> list[Assessed]:
    """Alarms closer than `EPISODE_GAP_S` to the last one are the same alarm."""
    out: list[Assessed] = []
    previous = -np.inf
    for alarm in sorted(alarms, key=lambda a: a.onset_epoch):
        if alarm.onset_epoch - previous > EPISODE_GAP_S:
            out.append(alarm)
        previous = alarm.onset_epoch
    return out
