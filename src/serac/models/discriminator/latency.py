"""Detection latency, measured honestly in two modes, against a budget it cannot meet.

The brief sets a 60 s budget from origin to detection. **This architecture cannot reach it,
and the reason is physics rather than engineering.** Three terms add up:

1. **Travel time.** The nearest receiver is at least 100 km away by construction (closer
   stations are excluded so the window is a regional record, not a near-field one). A surface
   wave at 3 km/s needs ~33 s to arrive at 100 km and ~500 s at 1500 km.
2. **The band.** The discriminating energy is at 20-100 s period. A single 100 s cycle takes
   100 s to arrive. No filter can resolve a 100 s period from less than 100 s of record; that
   is a statement about Fourier analysis, not about implementation.
3. **The window.** The model was trained on 600 s windows from origin-60 s, so `batch_600s`
   cannot decide before 540 s after origin.

`sliding_180s` is the causal alternative: score as soon as 180 s of record exist, zero-padding
the unseen tail to the 12000 samples the model expects. It is faster and it is being asked a
question it was not trained on — the model has never seen a truncated window — so its scores
are reported alongside the batch scores rather than instead of them.

**An alarm before the origin is a failure.** A latency is only a latency if the detector was
quiet beforehand, so a run must start at least `MIN_PRE_ORIGIN_S` before the origin, every alarm
in it is recorded, and `stream_latency_s` is set only for a *clean* detection: the first alarm
falls after the origin and none fell in the hour before. Version 0.1.0 started the stream 60 s
before the origin and stopped at the first alarm. It reported "210 s" for Chamoli 2021; on
continuous data the same detector alarms four times in the hour before that failure, and the
figure is withdrawn (`reports/m1/streaming_review_2026-12-24.json`).

Two clocks are measured and never conflated. **Stream-time latency** is origin to the first
detection in the data's own time; it is what a deployment would experience once the data
arrive. **Compute latency** is the wall-clock cost of the scoring itself, which is what more
hardware could reduce. Only the second is an engineering number.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from serac.errors import SeracError
from serac.models.discriminator.streaming import (
    SLIDING_MIN_SECONDS,
    WINDOW_SECONDS,
    DiscriminatorDetector,
    Mode,
)
from serac.models.discriminator.windows import MIN_DISTANCE_KM

LATENCY_VERSION = "0.2.0"

CHUNK_SECONDS: Final = 5.0
BRIEF_BUDGET_S: Final = 60.0
# A stream has to run this long before the origin before "it alarmed after the origin" says
# anything: with less, an earlier alarm could not have been seen.
MIN_PRE_ORIGIN_S: Final = 3600.0

# Rayleigh-wave group velocity used only to state the travel-time floor. It is a round number
# for a statement about orders of magnitude, not a measured velocity for any path.
ASSUMED_SURFACE_WAVE_KM_S: Final = 3.0


class LatencyError(SeracError):
    """A latency run could not be made."""


class AlarmRecord(BaseModel):
    """One alarm, placed relative to the catalogued origin. Negative means before it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    seconds_after_origin: float
    calibrated_probability: float | None = None
    class_label: str | None = None


class ModeLatency(BaseModel):
    """One mode's result on one event."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mode: str
    fired: bool = Field(description="At least one alarm anywhere in the stream, false or not.")
    stream_start_s: float | None = Field(
        default=None, description="First sample fed, in seconds after the origin (negative)."
    )
    alarms: list[AlarmRecord] = Field(default_factory=list)
    clean_detection: bool = Field(
        default=False,
        description="First alarm after the origin, none in the hour before, and a stream long "
        "enough before the origin for an earlier alarm to have been seen.",
    )
    first_detection_utc: AwareDatetime | None = None
    stream_latency_s: float | None = Field(
        default=None,
        description="Origin to first alarm in the data's own time. Null unless the detection "
        "is clean.",
    )
    compute_seconds_total: float | None = Field(default=None, ge=0)
    compute_seconds_per_poll_p50: float | None = Field(default=None, ge=0)
    compute_seconds_per_poll_p95: float | None = Field(default=None, ge=0)
    compute_seconds_per_stream_second: float | None = Field(
        default=None,
        ge=0,
        description="Sustained cost: compute over the whole run divided by the record it "
        "covered. Above 1 the detector falls behind a live stream.",
    )
    compute_seconds_per_scored_window: float | None = Field(
        default=None,
        description="Total compute divided by the number of windows actually scored. The "
        "percentiles above are dominated by the cheap polls that return before scoring, so "
        "this is the number that says what the hardware has to do.",
    )
    polls: int | None = Field(default=None, ge=0)
    windows_scored: int | None = Field(default=None, ge=0)
    chunks_ingested: int | None = Field(default=None, ge=0)
    probability: float | None = None
    class_label: str | None = None
    theoretical_floor_s: float
    meets_brief_budget: bool
    notes: list[str] = Field(default_factory=list)

    @property
    def pre_origin_alarms(self) -> list[AlarmRecord]:
        return [a for a in self.alarms if a.seconds_after_origin < 0]

    @property
    def pre_origin_was_observed(self) -> bool:
        return self.stream_start_s is not None and self.stream_start_s <= -MIN_PRE_ORIGIN_S + 1.0


class LatencyReport(BaseModel):
    """Both modes on one event, with the budget verdict stated plainly."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    latency_version: str = LATENCY_VERSION
    measured_at_utc: AwareDatetime | None = Field(
        description="When the detector was run. Null for a report derived from runs made at other "
        "times; its notes then say from which."
    )
    event_id: str
    origin_utc: AwareDatetime
    n_receivers: int = Field(ge=0, description="Receivers that delivered data to the detector.")
    n_receivers_selected: int | None = Field(default=None, ge=0)
    modes: list[ModeLatency]
    brief_budget_s: float = BRIEF_BUDGET_S
    budget_met: bool
    verdict: str
    notes: list[str] = Field(default_factory=list)


def theoretical_floor_s(mode: Mode) -> float:
    """The earliest any correct implementation of this mode could decide, after origin.

    Travel time to the nearest permitted receiver, plus the record length the mode needs.
    Stated so the measured number can be read against a floor rather than against zero.
    """
    travel = MIN_DISTANCE_KM / ASSUMED_SURFACE_WAVE_KM_S
    record = WINDOW_SECONDS if mode == "batch_600s" else SLIDING_MIN_SECONDS
    return travel + record - 60.0  # windows start 60 s before origin


def judge_alarms(
    alarms: list[AlarmRecord], stream_start_s: float | None
) -> tuple[bool, AlarmRecord | None]:
    """Is this a clean detection, and if so which alarm made it?

    Clean means: the stream was observed for `MIN_PRE_ORIGIN_S` before the origin, no alarm fell
    in that hour, and at least one fell at or after the origin.
    """
    observed = stream_start_s is not None and stream_start_s <= -MIN_PRE_ORIGIN_S + 1.0
    early = [a for a in alarms if -MIN_PRE_ORIGIN_S <= a.seconds_after_origin < 0]
    after = [a for a in alarms if a.seconds_after_origin >= 0]
    if not observed or early or not after:
        return False, None
    return True, min(after, key=lambda a: a.seconds_after_origin)


def measure(
    detector: DiscriminatorDetector,
    chunks: list[Any],
    origin_utc: datetime,
    *,
    mode: Mode,
) -> ModeLatency:
    """Drive a detector through a whole chunk stream and time both clocks.

    Chunks are fed at `--speed max`: wall-clock here measures computation, never transport.
    Stream time comes from the chunks' own timestamps, so it is meaningful at any speed. The
    run does not stop at the first alarm: every alarm counts, and those before the origin decide
    whether there is a detection at all.
    """
    detector.reset()
    ordered = sorted(chunks, key=lambda c: (c.start_time_utc, c.sncl.key))
    durations: list[float] = []
    alarms: list[AlarmRecord] = []
    started = time.perf_counter()
    stream_time: datetime | None = None

    for chunk in ordered:
        began = time.perf_counter()
        detector.ingest(chunk)
        stream_time = (
            chunk.end_time_utc if stream_time is None else max(stream_time, chunk.end_time_utc)
        )
        candidates = detector.poll(stream_time)
        durations.append(time.perf_counter() - began)
        alarms.extend(
            AlarmRecord(
                seconds_after_origin=(c.detected_at_stream_utc - origin_utc).total_seconds(),
                calibrated_probability=c.probability,
                class_label=c.class_label,
            )
            for c in candidates
        )
    total = time.perf_counter() - started

    ordered_durations = sorted(durations) or [0.0]
    p50 = ordered_durations[len(ordered_durations) // 2]
    p95 = ordered_durations[min(len(ordered_durations) - 1, int(0.95 * len(ordered_durations)))]
    start_s = (ordered[0].start_time_utc - origin_utc).total_seconds() if ordered else None
    covered = (
        (stream_time - ordered[0].start_time_utc).total_seconds()
        if ordered and stream_time is not None
        else 0.0
    )
    return summarise_mode(
        mode,
        alarms,
        origin_utc,
        stream_start_s=start_s,
        compute_seconds_total=total,
        compute_seconds_per_poll_p50=p50,
        compute_seconds_per_poll_p95=p95,
        compute_seconds_per_stream_second=(total / covered if covered > 0 else None),
        compute_seconds_per_scored_window=(
            total / detector.windows_scored if detector.windows_scored else None
        ),
        polls=len(ordered),
        windows_scored=detector.windows_scored,
        chunks_ingested=detector.chunks_seen,
        notes=[
            "wall-clock here is computation only: chunks are fed at max speed, so no "
            "transport, acquisition or telemetry delay is included",
            "most polls return before scoring, so the per-poll percentiles are near zero; "
            "compute_seconds_per_stream_second is the load-bearing engineering number",
        ],
    )


def summarise_mode(
    mode: Mode,
    alarms: list[AlarmRecord],
    origin_utc: datetime,
    *,
    stream_start_s: float | None,
    notes: list[str] | None = None,
    **measured: Any,
) -> ModeLatency:
    """Turn a list of alarms into a result, applying the pre-origin rule."""
    clean, first = judge_alarms(alarms, stream_start_s)
    latency = first.seconds_after_origin if clean and first is not None else None
    floor = theoretical_floor_s(mode)
    return ModeLatency(
        mode=mode,
        fired=bool(alarms),
        stream_start_s=stream_start_s,
        alarms=alarms,
        clean_detection=clean,
        first_detection_utc=(
            origin_utc + timedelta(seconds=latency) if latency is not None else None
        ),
        stream_latency_s=latency,
        probability=first.calibrated_probability if first is not None else None,
        class_label=first.class_label if first is not None else None,
        theoretical_floor_s=floor,
        meets_brief_budget=bool(latency is not None and latency <= BRIEF_BUDGET_S),
        notes=[
            f"theoretical floor {floor:.0f} s = {MIN_DISTANCE_KM:.0f} km / "
            f"{ASSUMED_SURFACE_WAVE_KM_S:.0f} km/s travel + "
            f"{WINDOW_SECONDS if mode == 'batch_600s' else SLIDING_MIN_SECONDS:.0f} s record "
            "- 60 s pre-origin lead-in",
            *(notes or []),
        ],
        **measured,
    )


def build_report(
    event_id: str,
    origin_utc: datetime,
    results: list[ModeLatency],
    *,
    n_receivers: int,
    n_receivers_selected: int | None = None,
    notes: list[str] | None = None,
) -> LatencyReport:
    early = [a for r in results for a in r.pre_origin_alarms]
    unobserved = [r.mode for r in results if not r.pre_origin_was_observed]
    budget_met = any(r.meets_brief_budget for r in results)
    fastest = min(
        (r.stream_latency_s for r in results if r.stream_latency_s is not None), default=None
    )
    if early:
        verdict = (
            f"Not a detection. The detector raised {len(early)} alarm(s) before the origin, at "
            + ", ".join(f"{a.seconds_after_origin:.0f} s" for a in early)
            + ". An alarm after the origin cannot be told apart from that background rate, so "
            "no latency is reported."
        )
    elif budget_met:
        verdict = f"the {BRIEF_BUDGET_S:.0f} s budget was met"
    elif fastest is not None:
        verdict = (
            f"The brief's {BRIEF_BUDGET_S:.0f} s budget is NOT met and is not reachable for "
            f"this architecture. The fastest mode fired {fastest:.0f} s after origin against a "
            f"theoretical floor of {min(r.theoretical_floor_s for r in results):.0f} s. The "
            "floor is set by travel time to a >=100 km receiver plus the record length a "
            "20-100 s band requires; no amount of compute moves it. Reaching 60 s would need "
            "receivers inside 100 km and a shorter-period discriminant, which is a different "
            "component with different physics, not a faster version of this one."
        )
    elif any(r.fired for r in results):
        verdict = (
            f"No latency is reported: {', '.join(unobserved)} alarmed after the origin, but the "
            f"stream did not cover the {MIN_PRE_ORIGIN_S:.0f} s before it, so an earlier alarm "
            "could not have been seen. It is not a budget pass."
        )
    else:
        verdict = (
            "No mode fired on this event, so no latency was measured. This is reported as "
            "the result; it is not a budget pass."
        )
    return LatencyReport(
        measured_at_utc=datetime.now(tz=UTC),
        event_id=event_id,
        origin_utc=origin_utc,
        n_receivers=n_receivers,
        n_receivers_selected=n_receivers_selected,
        modes=results,
        budget_met=budget_met,
        verdict=verdict,
        notes=notes or [],
    )


def chunk_stream_from_miniseed(
    path: Path,
    origin_utc: datetime,
    *,
    chunk_seconds: float = CHUNK_SECONDS,
    pre_origin_s: float = MIN_PRE_ORIGIN_S,
    post_origin_s: float = 540.0,
) -> list[Any]:
    """Slice a raw MiniSEED file into `SeismicTrace` chunks, as the replay source does.

    The bytes are the ones the dataset build fetched and ledgered: raw counts, not the
    response-removed velocity in the Zarr store. Feeding counts is deliberate — the detector's
    own response removal is part of what is being timed.
    """
    import hashlib

    import numpy as np
    from obspy import UTCDateTime, read

    from serac.domain.seismic import (
        SeismicTrace,
        Sncl,
        TraceEncoding,
        TraceProvenance,
        TraceSource,
    )

    stream = read(str(path), format="MSEED")
    start = UTCDateTime(origin_utc.timestamp()) - pre_origin_s
    end = UTCDateTime(origin_utc.timestamp()) + post_origin_s
    stream.trim(start, end)
    chunks: list[Any] = []
    retrieved = datetime.now(tz=UTC)
    for trace in stream:
        rate = float(trace.stats.sampling_rate)
        step = max(1, int(chunk_seconds * rate))
        data = np.asarray(trace.data, dtype="<f4")
        base = datetime.fromtimestamp(float(trace.stats.starttime.timestamp), tz=UTC)
        for index, offset in enumerate(range(0, data.size - step + 1, step)):
            payload = data[offset : offset + step].tobytes()
            chunk_start = base + timedelta(seconds=offset / rate)
            chunks.append(
                SeismicTrace(
                    trace_id=f"{trace.id}/{index}",
                    sncl=Sncl(
                        network=str(trace.stats.network),
                        station=str(trace.stats.station),
                        location=str(trace.stats.location or ""),
                        channel=str(trace.stats.channel),
                    ),
                    start_time_utc=chunk_start,
                    end_time_utc=chunk_start + timedelta(seconds=(step - 1) / rate),
                    sampling_rate_hz=rate,
                    npts=step,
                    encoding=TraceEncoding.float32le,
                    data=payload,
                    data_sha256=hashlib.sha256(payload).hexdigest(),
                    sequence=index,
                    provenance=TraceProvenance(
                        # `fdsn`, not `fixture`: these bytes came from an fdsnws-dataselect
                        # request made by the dataset build and live under data/raw, not in
                        # the committed fixture tree.
                        source=TraceSource.fdsn,
                        retrieved_at=retrieved,
                        notes=f"replayed from {path.as_posix()} (ledgered by the M1 build)",
                    ),
                )
            )
    return chunks
