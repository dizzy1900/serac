"""What each stage of M1 v2 contributes on development data, and what its mask misses.

Usage (from the repository root, offline)::

    python scripts/m1v2_ablation.py    # writes reports/m1/v2/ablation.json

Written after registration 2 had stopped the study, from the assessed triggers `m1v2_run.py score`
leaves in `data/interim/m1v2`. Everything here is in-sample and after the fact. It chooses
nothing, and none of it can reopen the registered result.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1v2_run as run

from serac.models.discriminator import longperiod as lp
from serac.models.discriminator import lp_evaluate as ev
from serac.models.discriminator.lp_detector import (
    DECISION_TAIL_S,
    MASK_VELOCITY_KM_S,
    Assessed,
    CatalogueQuake,
    Thresholds,
    episodes,
    masking_quake,
)
from serac.models.discriminator.lp_sites import degrees_between
from serac.pipelines import m1v2_streams as ms

OUTPUT = run.REPORTS / "ablation.json"
WIDER_MASK_KM_S = 16.0
NEAR_MISS = Thresholds(
    emergence_ratio=5.0, max_short_period_ratio=5.5, min_log10_long_over_short=-0.5
)
PHASES = ["P", "Pdiff", "PKP", "PKIKP", "PP"]
EARLIER_S = 5400.0

Keep = Callable[[Assessed], bool | None]
Streams = Sequence[ev.EventStream]


def alarms(stream: ev.EventStream, keep: Keep, masked: bool, if_unusable: bool) -> list[Assessed]:
    """Triggers `keep` lets through; None from it means too little broadband to say."""
    out = []
    for t in stream.triggers:
        if masked and t.masked_by is not None:
            continue
        if any(a <= t.onset_epoch <= b for a, b in stream.excused):
            continue
        verdict = keep(t)
        if verdict is None:
            verdict = if_unusable
        if verdict:
            out.append(t)
    return out


def detects(stream: ev.EventStream, keep: Keep, masked: bool) -> bool:
    """The registered detection rule with `keep` in place of the thresholds."""
    assert stream.origin_epoch is not None and stream.mean_source_km is not None
    first, last = (stream.origin_epoch + s for s in ev.detection_window(stream.mean_source_km))
    if any(
        stream.origin_epoch - ev.PRE_ORIGIN_S <= t.onset_epoch < first
        for t in alarms(stream, keep, masked, True)
    ):
        return False
    return any(first <= t.onset_epoch <= last for t in alarms(stream, keep, masked, False))


def counts(keep: Keep, background: Streams, quakes: Streams, groups: Streams) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for label, masked in (("mask_on", True), ("mask_off", False)):
        out[label] = {
            "background_episodes": sum(
                len(episodes(alarms(s, keep, masked, True))) for s in background
            ),
            "earthquake_streams_alarming": sum(
                any(t.onset_epoch >= (s.origin_epoch or 0) for t in alarms(s, keep, masked, True))
                for s in quakes
            ),
            "groups_found": sum(detects(s, keep, masked) for s in groups),
        }
    return out


def emerges(ratio: float) -> Keep:
    return lambda t: t.trigger.log10_emergence >= np.log10(ratio)


def quiet(ratio: float, limit: float) -> Keep:
    def keep(t: Assessed) -> bool | None:
        check = t.short_period
        if t.trigger.log10_emergence < np.log10(ratio):
            return False
        if not check.usable or check.during_ratio is None or check.before_ratio is None:
            return None
        return check.during_ratio <= limit and check.before_ratio <= limit

    return keep


def rich(ratio: float, floor: float) -> Keep:
    def keep(t: Assessed) -> bool | None:
        value = t.short_period.log10_long_over_short
        if t.trigger.log10_emergence < np.log10(ratio):
            return False
        return None if not t.short_period.usable or value is None else value >= floor

    return keep


def full(point: Thresholds) -> Keep:
    def keep(t: Assessed) -> bool | None:
        if t.trigger.log10_emergence < np.log10(point.emergence_ratio):
            return False
        return t.short_period.passes(point) if t.short_period.usable else None

    return keep


def remasked(
    stream: ev.EventStream, centre: tuple[float, float], quakes: Sequence[CatalogueQuake]
) -> ev.EventStream:
    """The same stream with the mask starting early enough for core phases and PP."""
    rows = []
    for t in stream.triggers:
        quake = masking_quake(
            t.onset_epoch, t.decision_epoch, *centre, quakes, fastest_km_s=WIDER_MASK_KM_S
        )
        rows.append(t.model_copy(update={"masked_by": None if quake is None else quake.event_id}))
    return stream.model_copy(update={"triggers": rows})


def earlier_quakes(stream_id: str, alarm: Assessed) -> dict[str, Any]:
    """Every M5+ earthquake of the 90 minutes before an episode, with its body-wave times."""
    from obspy.taup import TauPyModel

    model = TauPyModel("iasp91")
    record = run.records("development")[stream_id]
    samples = ms.load_long_period(run.REPO, record)
    at = int((alarm.onset_epoch - record.spec.start_utc.timestamp()) // lp.STEP_S)
    peaks = [(int(np.nanargmax(lp.step_rms(row)[at : at + 60])) + 1) * lp.STEP_S for row in samples]
    rows = []
    for quake in {q.event_id: q for q in run.quake_pool()}.values():
        before = alarm.onset_epoch - quake.time_utc.timestamp()
        if not 0 < before < EARLIER_S or quake.magnitude < 5.0:
            continue
        degrees = [
            degrees_between(quake.latitude, quake.longitude, s.latitude, s.longitude)
            for s in record.sites
        ]
        times: dict[str, list[int]] = {}
        for d in degrees:
            for a in model.get_travel_times(max(quake.depth_km or 10.0, 1.0), d, PHASES):
                times.setdefault(a.name, []).append(round(a.time - before))
        rows.append(
            {
                "event_id": quake.event_id,
                "magnitude": quake.magnitude,
                "origin_before_onset_s": round(before),
                "age_at_decision_s": round(alarm.decision_epoch - quake.time_utc.timestamp()),
                "depth_km": quake.depth_km,
                "site_distance_deg": [round(min(degrees)), round(max(degrees))],
                "arrivals_after_onset_s": {k: [min(v), max(v)] for k, v in times.items()},
            }
        )
    return {
        "stream_id": stream_id,
        "onset_utc": datetime.fromtimestamp(alarm.onset_epoch, tz=UTC).isoformat(),
        "site_rms_peak_after_onset_s": sorted(peaks),
        "m5_earthquakes_in_the_90_minutes_before": sorted(
            rows, key=lambda r: -float(r["magnitude"])
        ),
    }


def dead_time(background: Streams) -> dict[str, Any]:
    """Share of the registered random times silenced, by region and mask, at the 5.5 limit."""
    out: dict[str, Any] = {}
    done, pool = run.records("development"), run.quake_pool()
    settings = {
        "registered": (MASK_VELOCITY_KM_S[0], DECISION_TAIL_S),
        "decision_290_s_later": (MASK_VELOCITY_KM_S[0], DECISION_TAIL_S + 290.0),
        "wider_mask": (WIDER_MASK_KM_S, DECISION_TAIL_S),
        "wider_mask_decision_290_s_later": (WIDER_MASK_KM_S, DECISION_TAIL_S + 290.0),
    }
    for name, (velocity, tail) in settings.items():
        silenced: dict[str, list[bool]] = {}
        for s in background:
            spec = done[s.stream_id].spec
            quakes = run.mask_catalogue(spec, pool)
            path = run.WORK / "development" / f"{s.stream_id}.probe.json"
            for row in run.load(path, []):
                epoch, before = float(row["epoch"]), row["before_ratio"]
                masked = masking_quake(
                    epoch,
                    epoch + tail,
                    spec.latitude,
                    spec.longitude,
                    quakes,
                    fastest_km_s=velocity,
                )
                silenced.setdefault(str(s.region), []).append(
                    masked is not None
                    or (before is not None and before > NEAR_MISS.max_short_period_ratio)
                )
        out[name] = {k: [sum(v), len(v)] for k, v in sorted(silenced.items())}
    return out


def main() -> int:
    streams = run.assessed("development")
    done, pool = run.records("development"), run.quake_pool()
    wide = {
        k: remasked(
            s,
            (done[k].spec.latitude, done[k].spec.longitude),
            run.mask_catalogue(done[k].spec, pool),
        )
        for k, s in streams.items()
    }

    def sets(source: dict[str, ev.EventStream]) -> tuple[Streams, Streams, Streams]:
        usable = [s for s in source.values() if s.scorable]
        return (
            [s for s in usable if s.kind == "background"],
            [s for s in usable if s.kind == "earthquake"],
            list(run.primaries("development", source, "P1").values()),
        )

    stages: list[tuple[str, Keep]] = [
        ("stage A alone, emergence 5", emerges(5.0)),
        *((f"stage A alone, emergence {e}", emerges(e)) for e in (10.0, 20.0, 50.0)),
        ("stage A 5 + quiet before and during 5.5", quiet(5.0, 5.5)),
        ("stage A 5 + long over short -0.5", rich(5.0, -0.5)),
        ("all checks, long over short -0.5", full(NEAR_MISS)),
        (
            "all checks, long over short -0.4 (off the grid)",
            full(NEAR_MISS.model_copy(update={"min_log10_long_over_short": -0.4})),
        ),
        (
            "all checks, long over short 0",
            full(NEAR_MISS.model_copy(update={"min_log10_long_over_short": 0.0})),
        ),
    ]
    registered = sets(streams)
    document = {
        "in_sample": "development data, after the study had stopped; never to be quoted as "
        "performance, and it chooses nothing",
        "background_days": round(sum(s.scored_days for s in registered[0]), 3),
        "stages": [{"stage": name, **counts(keep, *registered)} for name, keep in stages],
        "wider_mask": {
            "fastest_velocity_km_s": WIDER_MASK_KM_S,
            "stages": [
                {"stage": name, **counts(keep, *sets(wide))["mask_on"]} for name, keep in stages
            ],
        },
        "near_miss_episodes": [
            earlier_quakes(i, a)
            for i, a in ev.background_episodes(registered[0], NEAR_MISS, use_mask=True)
        ],
        "random_times_silenced_of_total": dead_time(registered[0]),
    }
    run.dump(OUTPUT, document)
    for row in document["stages"]:  # type: ignore[attr-defined]
        run.say(json.dumps(row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
