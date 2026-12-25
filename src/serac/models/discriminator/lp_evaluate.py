"""How M1 v2 is scored: what counts as a detection, a miss and a false alarm, and the intervals.

Written and committed before any v2 threshold was chosen (`reports/m1/PREREGISTRATION_v2_2.md`).
Nothing here reads a waveform. It takes assessed triggers and returns verdicts, so the rules a
result was judged by can be read in one place.

Three rules decide most outcomes. An alarm in the hour before the surface waves could arrive makes
the event a miss, whatever follows. A trigger without enough broadband data counts against the
detector: as an alarm on background and earthquakes, as no detection on an event. An event whose
stream has too few sites is unscorable and is reported, not dropped.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from typing import Final, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from serac.models.discriminator.false_alarms import poisson_upper
from serac.models.discriminator.lp_detector import Assessed, Thresholds, episodes
from serac.models.discriminator.lp_sites import MIN_SITES

CONFIDENCE: Final = 0.95
PRE_ORIGIN_S: Final = 3600.0
WINDOW_VELOCITY_KM_S: Final = (4.2, 2.6)
WINDOW_PAD_S: Final = (180.0, 120.0)
MERGE_WITHIN_S: Final = 4500.0
BOOTSTRAP_RESAMPLES: Final = 10_000
BOOTSTRAP_SEED: Final = 20261224
DAY_S: Final = 86_400.0

GRID_EMERGENCE: Final = (2.5, 3.0, 3.5, 4.0, 5.0)
GRID_SHORT_PERIOD: Final = (5.5, 6.5, 8.0, 10.0)
GRID_LONG_OVER_SHORT: Final = (-0.5, 0.0, 0.5)

DEV_MAX_BACKGROUND_PER_DAY: Final = 1.0 / 30.0
DEV_MAX_QUAKE_STREAMS_MASKED: Final = 1
DEV_MAX_QUAKE_FRACTION_UNMASKED: Final = 0.10
DEV_MIN_GROUP_FRACTION: Final = 0.5

Verdict = Literal["detected", "missed", "alarmed_before", "unscorable"]


class EventStream(BaseModel):
    """One positive or earthquake stream with every trigger assessed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stream_id: str
    kind: Literal["mass_movement", "earthquake", "background"]
    n_sites: int = Field(ge=0)
    start_epoch: float
    end_epoch: float
    origin_epoch: float | None = None
    source_id: str | None = None
    group_id: str | None = None
    stratum: str | None = None
    region: str | None = None
    mean_source_km: float | None = Field(
        default=None, description="Mean catalogued-source-to-site distance; used to score only."
    )
    median_source_deg: float | None = None
    excused: list[tuple[float, float]] = Field(
        default_factory=list, description="Spans around catalogued mass movements, not counted."
    )
    triggers: list[Assessed] = Field(default_factory=list)

    @property
    def scorable(self) -> bool:
        return self.n_sites >= MIN_SITES

    @property
    def scored_days(self) -> float:
        lost = sum(
            max(0.0, min(end, self.end_epoch) - max(start, self.start_epoch))
            for start, end in self.excused
        )
        return (self.end_epoch - self.start_epoch - lost) / DAY_S

    def alarms(
        self, thresholds: Thresholds, *, use_mask: bool, if_unusable: bool = True
    ) -> list[Assessed]:
        return [
            t
            for t in self.triggers
            if t.alarms(thresholds, use_mask=use_mask, if_unusable=if_unusable)
            and not any(a <= t.onset_epoch <= b for a, b in self.excused)
        ]


class EventVerdict(BaseModel):
    """What happened on one positive stream."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stream_id: str
    verdict: Verdict
    onset_after_origin_s: float | None = None
    latency_s: float | None = Field(
        default=None, description="Arrival of the last sample the decision used, less the origin."
    )
    pre_origin_alarms_s: list[float] = Field(default_factory=list)
    window_s: tuple[float, float] | None = None


def detection_window(mean_source_km: float) -> tuple[float, float]:
    """Seconds after origin within which a packet's onset can be this event's surface waves."""
    return (
        mean_source_km / WINDOW_VELOCITY_KM_S[0] - WINDOW_PAD_S[0],
        mean_source_km / WINDOW_VELOCITY_KM_S[1] + WINDOW_PAD_S[1],
    )


def judge(stream: EventStream, thresholds: Thresholds, *, use_mask: bool) -> EventVerdict:
    """Detected, missed, or alarmed before the event's waves could have arrived."""
    if not stream.scorable or stream.origin_epoch is None or stream.mean_source_km is None:
        return EventVerdict(stream_id=stream.stream_id, verdict="unscorable")
    origin = stream.origin_epoch
    first, last = detection_window(stream.mean_source_km)
    early = [
        round(a.onset_epoch - origin, 1)
        for a in stream.alarms(thresholds, use_mask=use_mask, if_unusable=True)
        if origin - PRE_ORIGIN_S <= a.onset_epoch < origin + first
    ]
    if early:
        return EventVerdict(
            stream_id=stream.stream_id,
            verdict="alarmed_before",
            pre_origin_alarms_s=early,
            window_s=(first, last),
        )
    hits = [
        a
        for a in stream.alarms(thresholds, use_mask=use_mask, if_unusable=False)
        if origin + first <= a.onset_epoch <= origin + last
    ]
    if not hits:
        return EventVerdict(stream_id=stream.stream_id, verdict="missed", window_s=(first, last))
    hit = min(hits, key=lambda a: a.decision_epoch)
    return EventVerdict(
        stream_id=stream.stream_id,
        verdict="detected",
        onset_after_origin_s=round(hit.onset_epoch - origin, 1),
        latency_s=round(hit.decision_epoch - origin, 1),
        window_s=(first, last),
    )


def quake_stream_alarms(stream: EventStream, thresholds: Thresholds, *, use_mask: bool) -> bool:
    """True when anything after the earthquake's origin raises an alarm."""
    assert stream.origin_epoch is not None
    return any(
        a.onset_epoch >= stream.origin_epoch
        for a in stream.alarms(thresholds, use_mask=use_mask, if_unusable=True)
    )


def background_episodes(
    streams: Sequence[EventStream], thresholds: Thresholds, *, use_mask: bool
) -> list[tuple[str, Assessed]]:
    return [
        (s.stream_id, alarm)
        for s in streams
        for alarm in episodes(s.alarms(thresholds, use_mask=use_mask, if_unusable=True))
    ]


def clopper_pearson_lower(hits: int, total: int, confidence: float = CONFIDENCE) -> float:
    from scipy.stats import beta

    return 0.0 if hits == 0 else float(beta.ppf(1.0 - confidence, hits, total - hits + 1))


def clopper_pearson_upper(hits: int, total: int, confidence: float = CONFIDENCE) -> float:
    from scipy.stats import beta

    return 1.0 if hits == total else float(beta.ppf(confidence, hits + 1, total - hits))


def rate_upper_bound(per_day_counts: Sequence[int], exposure_days: float) -> float:
    """The larger of the exact Poisson bound and a day-block bootstrap bound, per day."""
    counts = np.asarray(per_day_counts, dtype=np.float64)
    poisson = poisson_upper(int(counts.sum()), CONFIDENCE) / exposure_days
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    picks = rng.integers(0, counts.size, size=(BOOTSTRAP_RESAMPLES, counts.size))
    resampled = counts[picks].sum(axis=1) / exposure_days
    return float(max(poisson, np.quantile(resampled, CONFIDENCE)))


def daily_counts(
    streams: Sequence[EventStream], alarms: Sequence[tuple[str, Assessed]]
) -> list[int]:
    """Episodes in each whole day of each background stream, for the bootstrap."""
    out: list[int] = []
    for stream in streams:
        n_days = max(1, round((stream.end_epoch - stream.start_epoch) / DAY_S))
        counts = [0] * n_days
        for stream_id, alarm in alarms:
            if stream_id == stream.stream_id:
                day = int((alarm.onset_epoch - stream.start_epoch) // DAY_S)
                counts[min(max(day, 0), n_days - 1)] += 1
        out += counts
    return out


def grid() -> list[Thresholds]:
    return [
        Thresholds(emergence_ratio=e, max_short_period_ratio=s, min_log10_long_over_short=q)
        for e, s, q in itertools.product(GRID_EMERGENCE, GRID_SHORT_PERIOD, GRID_LONG_OVER_SHORT)
    ]


class GridRow(BaseModel):
    """Development counts at one grid point."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    thresholds: Thresholds
    background_episodes: int
    background_episodes_no_mask: int
    quake_streams_alarming: int
    quake_streams_alarming_no_mask: int
    groups_detected: int
    feasible: bool


def development_grid(
    background: Sequence[EventStream],
    quakes: Sequence[EventStream],
    primaries: Sequence[EventStream],
) -> list[GridRow]:
    """Counts at every grid point, and whether each meets the registered development limits."""
    background = [s for s in background if s.scorable]
    quakes = [s for s in quakes if s.scorable]
    allowed = int(sum(s.scored_days for s in background) * DEV_MAX_BACKGROUND_PER_DAY + 1e-9)
    rows: list[GridRow] = []
    for point in grid():
        masked = len(background_episodes(background, point, use_mask=True))
        with_mask = sum(quake_stream_alarms(s, point, use_mask=True) for s in quakes)
        without = sum(quake_stream_alarms(s, point, use_mask=False) for s in quakes)
        rows.append(
            GridRow(
                thresholds=point,
                background_episodes=masked,
                background_episodes_no_mask=len(
                    background_episodes(background, point, use_mask=False)
                ),
                quake_streams_alarming=with_mask,
                quake_streams_alarming_no_mask=without,
                groups_detected=sum(
                    judge(s, point, use_mask=True).verdict == "detected" for s in primaries
                ),
                feasible=masked <= allowed
                and with_mask <= DEV_MAX_QUAKE_STREAMS_MASKED
                and without <= DEV_MAX_QUAKE_FRACTION_UNMASKED * len(quakes),
            )
        )
    return rows


def choose(rows: Sequence[GridRow], n_primaries: int) -> GridRow | None:
    """The registered choice, or None when the study ends with the test set unopened."""
    feasible = [r for r in rows if r.feasible]
    if not feasible:
        return None
    best = max(
        feasible,
        key=lambda r: (
            r.groups_detected,
            -r.background_episodes_no_mask,
            r.thresholds.emergence_ratio,
            -r.thresholds.max_short_period_ratio,
            r.thresholds.min_log10_long_over_short,
        ),
    )
    return best if best.groups_detected >= DEV_MIN_GROUP_FRACTION * n_primaries else None


class CatalogueEvent(BaseModel):
    """The fields the choice of scored event uses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    epoch: float
    volume: float | None
    max_distance_lp_km: float | None


def merge_close(events: Sequence[CatalogueEvent]) -> list[CatalogueEvent]:
    """Events of one group within `MERGE_WITHIN_S` become one, with the first origin.

    One alarm would otherwise be the later event's detection and the earlier event's, or the
    earlier event's waves would be the later one's alarm before origin. The merged event keeps the
    larger volume and the first event's id.
    """
    out: list[CatalogueEvent] = []
    last = -np.inf
    for event in sorted(events, key=lambda e: e.epoch):
        if out and event.epoch - last <= MERGE_WITHIN_S:
            volumes = [v for v in (out[-1].volume, event.volume) if v is not None]
            reach = [
                v for v in (out[-1].max_distance_lp_km, event.max_distance_lp_km) if v is not None
            ]
            out[-1] = out[-1].model_copy(
                update={
                    "volume": max(volumes, default=None),
                    "max_distance_lp_km": max(reach, default=None),
                }
            )
        else:
            out.append(event)
        last = event.epoch
    return out


def ranked(events: Sequence[CatalogueEvent]) -> list[CatalogueEvent]:
    """Largest catalogued volume first; no volume ranks last; then reach, then latest.

    The first scorable event of this order speaks for the group.
    """
    return sorted(
        merge_close(events),
        key=lambda e: (-(e.volume or 0.0), -(e.max_distance_lp_km or 0.0), -e.epoch),
    )
