"""The streams M1 v2 is developed and tested on, and the steps that turn one into scored triggers.

Everything about which records are used follows from the registration
(`reports/m1/preregistration_v2_2.json`), the ESEC fixture and a ComCat listing: the same inputs
give the same streams on any clone. Background, earthquakes and events pass through the same site
rule, the same lattice and the same functions here.

Order of work, each step resumable: `plan` -> fetch long period -> `find_triggers` -> fetch
broadband for `windows_needed` -> `assess_stream`.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np

from serac.models.discriminator import longperiod as lp
from serac.models.discriminator.lp_detector import (
    DECISION_TAIL_S,
    FASTEST_BODY_WAVE_KM_S,
    LOOKBACK_S,
    CatalogueQuake,
    Segment,
    assess,
    masking_quake,
    prior_burst_ratio,
    reduce_record,
)
from serac.models.discriminator.lp_evaluate import (
    CatalogueEvent,
    EventStream,
    merge_close,
    ranked,
)
from serac.models.discriminator.lp_sites import KM_PER_DEGREE, degrees_between
from serac.pipelines.m1v2_fetch import Quake, StreamRecord, StreamSpec

ANCHORS: Final[dict[str, tuple[float, float]]] = {
    "high_mountain_asia": (28.5, 85.0),
    "alaska_yukon": (60.5, -142.5),
}
SHORT_NAME: Final = {"high_mountain_asia": "hma", "alaska_yukon": "ak"}
JITTER_SALT: Final = "serac-m1v2-jitter-v2:"
JITTER_DEG: Final = 4.0
EVENT_SPAN_S: Final = (7200.0, 2400.0)
QUAKE_SPAN_S: Final = {"E1": 3600.0, "E2": 7200.0, "E3": 3600.0, "E4": 7200.0}
QUAKE_BEFORE_S: Final = 7200.0
QUAKE_SALT: Final = "serac-m1v2-eq-v1:"
QUAKES_PER_STRATUM: Final = {"development": 10, "test": 30}
YEARS: Final = {"development": (2021, 2022), "test": (2023, 2024, 2025)}
YEAR_GUARD: Final = (datetime(2022, 12, 2, tzinfo=UTC), datetime(2023, 1, 31, tzinfo=UTC))
SAME_ANCHOR_GAP_S: Final = 14_400.0
REGIONAL_MAX_DEG: Final = 15.0
SCAN_RATIO: Final = 2.5
WINDOW_BEFORE_S: Final = LOOKBACK_S + 50.0
PROBES_PER_BLOCK: Final = 5
PROBE_SALT: Final = "serac-m1v2-probe-v1:"
EXCUSED_S: Final = (3600.0, 7200.0)
EXCUSED_WITHIN_DEG: Final = 30.0


def _unit(text: str, index: int) -> float:
    digest = hashlib.sha256(text.encode()).digest()
    return int.from_bytes(digest[4 * index : 4 * index + 4], "big") / 2**32


def displaced(stream_id: str, latitude: float, longitude: float) -> tuple[float, float]:
    """The lattice centre of an event stream: the source moved by up to four degrees each way."""
    shift = [(_unit(JITTER_SALT + stream_id, i) * 2.0 - 1.0) * JITTER_DEG for i in (0, 1)]
    return round(latitude + shift[0], 3), round(longitude + shift[1], 3)


# --- plan -------------------------------------------------------------------------------


def event_spec(
    split: str,
    event_id: str,
    source_id: str,
    group_id: str | None,
    name: str,
    origin: datetime,
    latitude: float,
    longitude: float,
) -> StreamSpec:
    stream_id = f"ev-{event_id}"
    lat, lon = displaced(stream_id, latitude, longitude)
    return StreamSpec(
        stream_id=stream_id,
        split=split,
        kind="mass_movement",
        latitude=lat,
        longitude=lon,
        start_utc=origin - timedelta(seconds=EVENT_SPAN_S[0]),
        end_utc=origin + timedelta(seconds=EVENT_SPAN_S[1]),
        origin_utc=origin,
        source_latitude=latitude,
        source_longitude=longitude,
        source_id=source_id,
        group_id=group_id,
        notes=name,
    )


def group_order(group: Mapping[str, Any], population: str) -> list[str]:
    """ESEC ids of one group's candidates for `population`, first choice first."""
    return [e.event_id for e in ranked(_members(group, population))]


def _members(group: Mapping[str, Any], population: str) -> list[CatalogueEvent]:
    return [
        CatalogueEvent(
            event_id=str(e["esec_id"]),
            epoch=datetime.fromisoformat(str(e["start_utc"])).timestamp(),
            volume=e["volume_unit_unstated"],
            max_distance_lp_km=e["max_distance_lp_km"],
        )
        for e in group["events"]
        if e[population]
    ]


def event_specs(registration: Mapping[str, Any], split: str) -> list[StreamSpec]:
    """Every catalogued event of the split's groups, close ones merged into the first."""
    out: list[StreamSpec] = []
    for group in registration["groups"]:
        if group["split"] != split:
            continue
        rows = {str(e["esec_id"]): e for e in group["events"]}
        wanted = {
            e.event_id for pop in ("in_p1", "in_p2") for e in merge_close(_members(group, pop))
        }
        for esec_id in sorted(wanted, key=int):
            e = rows[esec_id]
            out.append(
                event_spec(
                    split,
                    esec_id,
                    f"esec:{esec_id}",
                    str(group["group_id"]),
                    str(e["name"]),
                    datetime.fromisoformat(str(e["start_utc"])),
                    float(e["latitude"]),
                    float(e["longitude"]),
                )
            )
    return out


def background_specs(starts: Sequence[str], split: str) -> list[StreamSpec]:
    out: list[StreamSpec] = []
    for day in starts:
        begin = datetime.fromisoformat(day).replace(tzinfo=UTC)
        for region, (lat, lon) in ANCHORS.items():
            out.append(
                StreamSpec(
                    stream_id=f"bg-{SHORT_NAME[region]}-{day}",
                    split=split,
                    kind="background",
                    latitude=lat,
                    longitude=lon,
                    start_utc=begin,
                    end_utc=begin + timedelta(days=10),
                    notes=region,
                )
            )
    return out


def stratum_of(quake: Quake, anchor: tuple[float, float]) -> str | None:
    """E1 to E4 by magnitude, depth and distance from the region's anchor."""
    degrees = degrees_between(anchor[0], anchor[1], quake.latitude, quake.longitude)
    if degrees <= REGIONAL_MAX_DEG:
        if quake.depth_km is None or quake.depth_km > 70.0 or quake.magnitude < 4.0:
            return None
        return "E1" if quake.magnitude >= 5.0 else "E3"
    if quake.magnitude >= 6.0:
        return "E2"
    return "E4" if quake.magnitude >= 5.0 else None


def quake_specs(quakes: Sequence[Quake], split: str, barred: frozenset[str]) -> list[StreamSpec]:
    """Each stratum in hash order, half per region, no two overlapping at one anchor."""
    years = YEARS[split]
    pool = sorted(
        (
            q
            for q in {q.event_id: q for q in quakes}.values()
            if q.time_utc.year in years
            and not YEAR_GUARD[0] <= q.time_utc <= YEAR_GUARD[1]
            and q.event_id not in barred
        ),
        key=lambda q: hashlib.sha256((QUAKE_SALT + q.event_id).encode()).hexdigest(),
    )
    out: list[StreamSpec] = []
    used: set[str] = set()
    for stratum, after in QUAKE_SPAN_S.items():
        for region, anchor in ANCHORS.items():
            taken = 0
            for quake in pool:
                if taken == QUAKES_PER_STRATUM[split] // 2:
                    break
                if quake.event_id in used or stratum_of(quake, anchor) != stratum:
                    continue
                if any(
                    s.notes == region
                    and s.origin_utc is not None
                    and abs((s.origin_utc - quake.time_utc).total_seconds()) < SAME_ANCHOR_GAP_S
                    for s in out
                ):
                    continue
                used.add(quake.event_id)
                taken += 1
                out.append(
                    StreamSpec(
                        stream_id=f"eq-{stratum}-{SHORT_NAME[region]}-{quake.event_id}",
                        split=split,
                        kind="earthquake",
                        latitude=anchor[0],
                        longitude=anchor[1],
                        start_utc=quake.time_utc - timedelta(seconds=QUAKE_BEFORE_S),
                        end_utc=quake.time_utc + timedelta(seconds=after),
                        origin_utc=quake.time_utc,
                        source_latitude=quake.latitude,
                        source_longitude=quake.longitude,
                        source_id=f"comcat:{quake.event_id}",
                        group_id=stratum,
                        notes=region,
                    )
                )
    return out


def shared_sources(
    development: Sequence[StreamSpec], test: Sequence[StreamSpec], guard_s: float = 21_600.0
) -> list[str]:
    """Every way a development stream could share a source with a test stream. Empty when clean."""
    problems: list[str] = []
    ids = {s.source_id for s in development if s.source_id}
    problems += [f"{s.stream_id}: {s.source_id} on both sides" for s in test if s.source_id in ids]
    for a in development:
        for b in test:
            gap = max(
                (b.start_utc - a.end_utc).total_seconds(),
                (a.start_utc - b.end_utc).total_seconds(),
            )
            if gap < guard_s:
                problems.append(f"{a.stream_id} and {b.stream_id} are {gap:.0f} s apart")
    return problems


# --- records ----------------------------------------------------------------------------


def load_long_period(repo: Path, record: StreamRecord) -> np.ndarray:
    """(sites, seconds) at 1 Hz, NaN where a site has no sample."""
    from obspy import UTCDateTime, read

    spec = record.spec
    begin = UTCDateTime(spec.start_utc)
    n = round((spec.end_utc - spec.start_utc).total_seconds())
    out = np.full((len(record.sites), n), np.nan)
    if record.path is None:
        return out
    stream = read(str(repo / record.path), format="MSEED")
    for row, site in enumerate(record.sites):
        for trace in stream.select(network=site.network, station=site.station):
            data = np.asarray(trace.data, dtype=np.float64)
            offset = round(float(trace.stats.starttime - begin))
            first, last = max(0, offset), min(n, offset + data.size)
            if last > first:
                out[row, first:last] = data[first - offset : last - offset]
    return out


def find_triggers(record: StreamRecord, samples: np.ndarray) -> tuple[list[lp.Trigger], float]:
    """Stage A at the lowest registered ratio, and the lattice's decision delay in seconds."""
    spec = record.spec
    grid = lp.source_grid(record.sites, spec.latitude, spec.longitude)
    config = lp.ScanConfig(emergence_ratio=SCAN_RATIO, site_fraction=0.5)
    best, which = lp.scan(lp.site_scores(samples), grid, config.sites_needed(len(record.sites)))
    return lp.triggers(best, which, grid, SCAN_RATIO), grid.decision_delay_s


def windows_needed(
    record: StreamRecord, triggers: Sequence[lp.Trigger]
) -> list[tuple[datetime, datetime]]:
    """Broadband spans for the triggers that can count: the same span whatever the stream."""
    spec = record.spec
    out: list[tuple[datetime, datetime]] = []
    for trigger in triggers:
        onset = spec.start_utc + timedelta(seconds=trigger.step * lp.STEP_S)
        if spec.origin_utc is not None and onset < spec.origin_utc - timedelta(seconds=3600):
            continue
        out.append(
            (
                onset - timedelta(seconds=WINDOW_BEFORE_S),
                onset + timedelta(seconds=DECISION_TAIL_S),
            )
        )
    return out


def load_segments(paths: Sequence[Path]) -> dict[str, list[Segment]]:
    """Broadband files of one stream, reduced to one value per second in each band."""
    from obspy import read

    out: dict[str, list[Segment]] = {}
    for path in paths:
        for trace in read(str(path), format="MSEED"):
            segment = reduce_record(
                np.asarray(trace.data),
                float(trace.stats.sampling_rate),
                float(trace.stats.starttime.timestamp),
            )
            if segment is not None:
                key = f"{trace.stats.network}.{trace.stats.station}"
                out.setdefault(key, []).append(segment)
    return out


def excused_spans(
    spec: StreamSpec, mass_movements: Sequence[tuple[float, float, float]]
) -> list[tuple[float, float]]:
    """Spans of a background stream around catalogued mass movements near its lattice."""
    start, end = spec.start_utc.timestamp(), spec.end_utc.timestamp()
    return [
        (epoch - EXCUSED_S[0], epoch + EXCUSED_S[1])
        for epoch, lat, lon in mass_movements
        if start - EXCUSED_S[1] < epoch < end + EXCUSED_S[0]
        and degrees_between(spec.latitude, spec.longitude, lat, lon) <= EXCUSED_WITHIN_DEG
    ]


def assess_stream(
    record: StreamRecord,
    triggers: Sequence[lp.Trigger],
    segments: Mapping[str, Sequence[Segment]],
    quakes: Sequence[CatalogueQuake],
    excused: Sequence[tuple[float, float]] = (),
) -> EventStream:
    """Every countable trigger of one stream with its checks attached; no threshold applied."""
    spec = record.spec
    start = spec.start_utc.timestamp()
    origin = None if spec.origin_utc is None else spec.origin_utc.timestamp()
    centre = (spec.latitude, spec.longitude)
    assessed = []
    if record.sites:
        grid = lp.source_grid(record.sites, *centre)
        assessed = [
            assess(t, grid, record.sites, start, segments, quakes, centre)
            for t in triggers
            if origin is None or start + t.step * lp.STEP_S >= origin - 3600.0
        ]
    distances = (
        []
        if spec.source_latitude is None or spec.source_longitude is None
        else [
            degrees_between(spec.source_latitude, spec.source_longitude, s.latitude, s.longitude)
            for s in record.sites
        ]
    )
    return EventStream(
        stream_id=spec.stream_id,
        kind=spec.kind,  # type: ignore[arg-type]
        n_sites=len(record.sites),
        start_epoch=start,
        end_epoch=spec.end_utc.timestamp(),
        origin_epoch=origin,
        source_id=spec.source_id,
        group_id=spec.group_id,
        stratum=spec.group_id if spec.kind == "earthquake" else None,
        region=spec.notes if spec.kind != "mass_movement" else None,
        mean_source_km=float(np.mean(distances)) * KM_PER_DEGREE if distances else None,
        median_source_deg=float(np.median(distances)) if distances else None,
        excused=list(excused),
        triggers=assessed,
    )


# --- dead time --------------------------------------------------------------------------


def probe_epochs(spec: StreamSpec) -> list[float]:
    """Random times in a background block at which to ask: could the detector have alarmed?"""
    start, end = spec.start_utc.timestamp() + 7200.0, spec.end_utc.timestamp() - 1800.0
    return sorted(
        start + _unit(PROBE_SALT + spec.stream_id, i) * (end - start)
        for i in range(PROBES_PER_BLOCK)
    )


def probe_windows(spec: StreamSpec) -> list[tuple[datetime, datetime]]:
    return [
        (
            datetime.fromtimestamp(t - WINDOW_BEFORE_S, tz=UTC),
            datetime.fromtimestamp(t + DECISION_TAIL_S, tz=UTC),
        )
        for t in probe_epochs(spec)
    ]


def probe_stream(
    record: StreamRecord,
    segments: Mapping[str, Sequence[Segment]],
    quakes: Sequence[CatalogueQuake],
) -> list[dict[str, float | bool | None]]:
    """At each probe time: is the catalogue mask on, and how loud was the half hour before?"""
    spec = record.spec
    mean_km = (
        float(
            np.mean(
                [
                    degrees_between(spec.latitude, spec.longitude, s.latitude, s.longitude)
                    for s in record.sites
                ]
            )
        )
        * KM_PER_DEGREE
    )
    out: list[dict[str, float | bool | None]] = []
    for epoch in probe_epochs(spec):
        origin = epoch - mean_km / 3.3
        first = {
            s.key: origin
            + degrees_between(spec.latitude, spec.longitude, s.latitude, s.longitude)
            * KM_PER_DEGREE
            / FASTEST_BODY_WAVE_KM_S
            - 20.0
            for s in record.sites
        }
        quake = masking_quake(epoch, epoch + DECISION_TAIL_S, spec.latitude, spec.longitude, quakes)
        out.append(
            {
                "epoch": round(epoch, 1),
                "masked": quake is not None,
                "before_ratio": prior_burst_ratio(record.sites, segments, epoch, first),
            }
        )
    return out
