"""Run M1 v2's registered study, one resumable step at a time.

Usage (from the repository root)::

    python scripts/m1v2_run.py fetch  development   # network: long period, then broadband
    python scripts/m1v2_run.py score  development   # offline: triggers, then every check
    python scripts/m1v2_run.py choose               # offline: the grid, then seal.json or a stop
    python scripts/m1v2_run.py recount              # offline: the grid again, after a stop
    python scripts/m1v2_run.py describe             # offline: development detail, after a stop

`fetch` and `score` are run alternately: `fetch` takes what is known to be needed, `score` finds
the triggers that say which broadband is needed next. Both skip what is done and print `DONE` when
nothing is left. `choose` ran once and stopped the study, so it now refuses to run: `recount`
writes a separate, post hoc file when a defect is corrected and can never seal. Test streams are
refused until `reports/m1/v2/seal.json` is committed.
Rules: `reports/m1/PREREGISTRATION_v2_2.md`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from serac.adapters.seismic.esec import load_esec_fixture
from serac.models.discriminator import lp_evaluate as ev
from serac.models.discriminator.longperiod import Trigger
from serac.models.discriminator.lp_detector import CatalogueQuake, Segment, Thresholds
from serac.models.discriminator.lp_sites import MIN_SITES
from serac.pipelines import m1v2_streams as ms
from serac.pipelines.m1v2_fetch import (
    Fetcher,
    Quake,
    StreamRecord,
    StreamSpec,
    read_catalogue,
)

REPO = Path(__file__).resolve().parents[1]
REPORTS = REPO / "reports/m1/v2"
WORK = REPO / "data/interim/m1v2"
RAW = REPO / "data/raw/m1v2"
SEAL = REPORTS / "seal.json"
REGISTRATION = REPO / "reports/m1/preregistration_v2_2.json"
TRIGGERS = TypeAdapter(list[Trigger])
ALL_YEARS = range(2021, 2026)


def say(*parts: object) -> None:
    sys.stdout.write(" ".join(str(p) for p in parts) + "\n")
    sys.stdout.flush()


def load(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def dump(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO, check=True, capture_output=True, text=True
    ).stdout.strip()


# --- catalogues -------------------------------------------------------------------------


def catalogue(name: str) -> list[Quake]:
    path = RAW / "catalogue" / f"{name}.csv"
    return read_catalogue(path) if path.exists() else []


def fetch_catalogues(fetcher: Fetcher) -> None:
    for year in ALL_YEARS:
        span = {"starttime": f"{year}-01-01", "endtime": f"{year + 1}-01-01"}
        fetcher.catalogue(f"m5_global_{year}", {**span, "minmagnitude": "5"})
        for region, (lat, lon) in ms.ANCHORS.items():
            around = {
                "latitude": f"{lat}",
                "longitude": f"{lon}",
                "maxradius": f"{ms.REGIONAL_MAX_DEG}",
                "maxdepth": "70",
                "minmagnitude": "4",
                "maxmagnitude": "4.99",
            }
            fetcher.catalogue(f"m4_{ms.SHORT_NAME[region]}_{year}", {**span, **around})


def quake_pool() -> list[Quake]:
    names = [f"m5_global_{y}" for y in ALL_YEARS]
    names += [f"m4_{r}_{y}" for r in ms.SHORT_NAME.values() for y in ALL_YEARS]
    return [q for n in names for q in catalogue(n)]


def mask_catalogue(spec: StreamSpec, extra: list[Quake]) -> list[CatalogueQuake]:
    """M5+ earthquakes that could reach this stream."""
    first, last = spec.start_utc.timestamp() - 14_400.0, spec.end_utc.timestamp()
    rows = {q.event_id: q for q in extra}
    return [
        CatalogueQuake(q.event_id, q.time_utc.timestamp(), q.latitude, q.longitude, q.magnitude)
        for q in rows.values()
        if q.magnitude >= 5.0 and first <= q.time_utc.timestamp() <= last
    ]


# --- plan -------------------------------------------------------------------------------


def plan(split: str) -> list[StreamSpec]:
    registration = load(REGISTRATION, None)
    barred = frozenset(load(REPORTS / "barred_earthquakes.json", {"ids": []})["ids"])
    return [
        *ms.event_specs(registration, split),
        *ms.background_specs(registration["background_block_starts"][split], split),
        *ms.quake_specs(quake_pool(), split, barred),
    ]


def records(split: str) -> dict[str, StreamRecord]:
    rows = load(REPORTS / f"streams_{split}.json", {})
    return {k: StreamRecord.model_validate(v) for k, v in rows.items()}


def save_records(split: str, rows: dict[str, StreamRecord]) -> None:
    dump(REPORTS / f"streams_{split}.json", {k: v.model_dump(mode="json") for k, v in rows.items()})


def refuse_unsealed(split: str) -> None:
    if split == "development":
        return
    if not SEAL.exists() or git("status", "--porcelain", "--", str(SEAL)):
        raise SystemExit("the test set stays closed until reports/m1/v2/seal.json is committed")
    if load(SEAL, {})["constants_sha256"] != load(REGISTRATION, {})["constants_sha256"]:
        raise SystemExit("the constants have changed since the seal")


# --- steps ------------------------------------------------------------------------------


def trigger_path(split: str, stream_id: str) -> Path:
    return WORK / split / f"{stream_id}.triggers.json"


def broadband(split: str, stream_id: str) -> list[Path]:
    return sorted((RAW / split / stream_id).glob("bh*.mseed"))


def spans_path(split: str, stream_id: str) -> Path:
    return WORK / split / f"{stream_id}.spans.json"


def missing_windows(split: str, record: StreamRecord, triggers: list[Trigger]) -> list[Any]:
    """Broadband spans these triggers need that have not been asked for yet."""
    have = load(spans_path(split, record.spec.stream_id), [])
    return [
        (first, last)
        for first, last in ms.windows_needed(record, triggers)
        if not any(a <= first.timestamp() and last.timestamp() <= b for a, b in have)
    ]


def fetch(split: str) -> None:
    refuse_unsealed(split)
    fetcher = Fetcher(REPO)
    fetch_catalogues(fetcher)
    done = records(split)
    left = 0
    for spec in plan(split):
        if spec.stream_id not in done:
            done[spec.stream_id] = fetcher.fetch_long_period(spec)
            save_records(split, done)
            say(spec.stream_id, "sites", len(done[spec.stream_id].sites))
        record = done[spec.stream_id]
        if len(record.sites) < MIN_SITES:
            continue
        probe = RAW / split / spec.stream_id / "probe.mseed"
        if spec.kind == "background" and not (
            probe.exists() or probe.with_suffix(".empty").exists()
        ):
            fetcher.fetch_short_period(record, ms.probe_windows(spec), "probe")
        path = trigger_path(split, spec.stream_id)
        if not path.exists():
            left += 1
            continue
        spans = missing_windows(split, record, TRIGGERS.validate_json(path.read_text()))
        if spans:
            folder = RAW / split / spec.stream_id
            taken = {p.stem for p in folder.glob("bh*")}
            label = next(n for n in ("bh", *(f"bh{i}" for i in range(2, 99))) if n not in taken)
            fetcher.fetch_short_period(record, spans, label)
            have = load(spans_path(split, spec.stream_id), [])
            dump(
                spans_path(split, spec.stream_id),
                have + [[a.timestamp(), b.timestamp()] for a, b in spans],
            )
            say(spec.stream_id, label, len(spans), f"{fetcher.on_disk() / 1e6:.0f} MB")
    say("DONE" if left == 0 else f"WAITING for triggers of {left} streams")


def score(split: str, budget_s: float) -> None:
    """Triggers for every stream with long-period data; every check where broadband is in."""
    refuse_unsealed(split)
    started = time.monotonic()
    done = records(split)
    pool = quake_pool()
    movements = [
        (e.start_utc.timestamp(), e.latitude, e.longitude) for e in load_esec_fixture(REPO)
    ]
    out = WORK / split
    out.mkdir(parents=True, exist_ok=True)
    waiting = 0
    for stream_id, record in sorted(done.items()):
        if time.monotonic() - started > budget_s:
            say("PART")
            return
        target = out / f"{stream_id}.assessed.json"
        if target.exists():
            continue
        spec = record.spec
        triggers: list[Trigger] = []
        if len(record.sites) >= MIN_SITES:
            path = trigger_path(split, stream_id)
            if not path.exists():
                clock = time.process_time()
                triggers, _ = ms.find_triggers(record, ms.load_long_period(REPO, record))
                path.write_bytes(TRIGGERS.dump_json(triggers))
                say(stream_id, len(triggers), f"{time.process_time() - clock:.1f} cpu s")
            triggers = TRIGGERS.validate_json(path.read_text())
            if missing_windows(split, record, triggers):
                waiting += 1
                continue
        segments: dict[str, list[Segment]] = (
            ms.load_segments(broadband(split, stream_id)) if triggers else {}
        )
        quakes = mask_catalogue(spec, pool)
        excused = ms.excused_spans(spec, movements) if spec.kind == "background" else []
        stream = ms.assess_stream(record, triggers, segments, quakes, excused)
        if spec.kind == "background" and len(record.sites) >= MIN_SITES:
            probe = RAW / split / stream_id / "probe.mseed"
            if not probe.exists() and not probe.with_suffix(".empty").exists():
                waiting += 1
                continue
            rows = ms.probe_stream(
                record, ms.load_segments([probe]) if probe.exists() else {}, quakes
            )
            dump(out / f"{stream_id}.probe.json", rows)
        target.write_text(stream.model_dump_json(), encoding="utf-8")
    say("DONE" if waiting == 0 else f"WAITING for broadband of {waiting} streams")


def assessed(split: str) -> dict[str, ev.EventStream]:
    return {
        p.name.removesuffix(".assessed.json"): ev.EventStream.model_validate_json(p.read_text())
        for p in sorted((WORK / split).glob("*.assessed.json"))
    }


def primaries(
    split: str, streams: dict[str, ev.EventStream], population: str
) -> dict[str, ev.EventStream]:
    """The first scorable event in each group's registered order."""
    out: dict[str, ev.EventStream] = {}
    for group in load(REGISTRATION, {})["groups"]:
        if group["split"] != split:
            continue
        for esec_id in group["scoring_order"][population]:
            stream = streams.get(f"ev-{esec_id}")
            if stream is not None and stream.scorable:
                out[group["group_id"]] = stream
                break
    return out


def development_document() -> tuple[dict[str, Any], ev.GridRow | None]:
    """Every grid point counted on development data, and what the registered rule picks."""
    streams = assessed("development")
    wanted = {s.stream_id for s in plan("development")}
    if missing := sorted(wanted - set(streams)):
        raise SystemExit(f"not every development stream is scored: {missing[:5]}")
    kinds: dict[str, list[ev.EventStream]] = {"background": [], "earthquake": []}
    for s in streams.values():
        if s.kind in kinds:
            kinds[s.kind].append(s)
    groups = primaries("development", streams, "P1")
    rows = ev.development_grid(kinds["background"], kinds["earthquake"], list(groups.values()))
    best = ev.choose(rows, len(groups))
    document = {
        "registration_id": load(REGISTRATION, {})["registration_id"],
        "computed_at_utc": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "in_sample": "development data; never to be quoted as performance",
        "background_days": round(sum(s.scored_days for s in kinds["background"] if s.scorable), 2),
        "earthquake_streams": sum(s.scorable for s in kinds["earthquake"]),
        "unscorable_streams": sorted(k for k, s in streams.items() if not s.scorable),
        "groups_scored": {g: s.stream_id for g, s in groups.items()},
        "grid": [r.model_dump() for r in rows],
        "chosen": None if best is None else best.model_dump(),
    }
    for r in sorted(rows, key=lambda r: (-r.feasible, -r.groups_detected, r.background_episodes)):
        t = r.thresholds
        say(
            "feasible" if r.feasible else "-",
            (t.emergence_ratio, t.max_short_period_ratio, t.min_log10_long_over_short),
            f"background {r.background_episodes} ({r.background_episodes_no_mask} no mask)",
            f"quakes {r.quake_streams_alarming} ({r.quake_streams_alarming_no_mask} no mask)",
            f"groups {r.groups_detected}/{len(groups)}",
        )
    return document, best


def choose() -> None:
    if (REPORTS / "development.json").exists():
        raise SystemExit("the registered choice has been made; `recount` recomputes the grid")
    document, best = development_document()
    dump(REPORTS / "development.json", document)
    if best is None:
        say("STOP: no feasible point finds half the development groups; the test set stays closed")
        return
    dump(
        SEAL,
        {
            "registration_id": document["registration_id"],
            "thresholds": best.thresholds.model_dump(),
            "constants_sha256": load(REGISTRATION, {})["constants_sha256"],
            "code_commit": git("rev-parse", "HEAD"),
            "sealed_at_utc": document["computed_at_utc"],
        },
    )
    say("SEALED", best.thresholds)


def recount() -> None:
    """The grid with corrected decision times, beside the registered one. It decides nothing."""
    registered = load(REPORTS / "development.json", None)
    if registered is None or registered["chosen"] is not None:
        raise SystemExit("there is no registered stop to recount")
    document, best = development_document()
    changed = [
        {"registered": old, "recount": new}
        for old, new in zip(registered["grid"], document["grid"], strict=True)
        if old != new
    ]
    picked = document.pop("chosen")
    dump(
        REPORTS / "development_recount.json",
        {
            **document,
            "post_hoc": "made after the study stopped; development.json is the registered result "
            "and stands whatever is counted here",
            "what_changed": "a decision now waits for the trigger's refinement window, which is "
            "later than the registered count assumed, so the mask may know of more earthquakes",
            "rows_that_changed": changed,
            "the_registered_rule_would_pick": picked,
        },
    )
    say("RECOUNT", len(changed), "rows changed; the rule would pick", best)


# Looked at after the stop rule fired: the infeasible point that found five of six groups, the best
# feasible point, and two settings off the registered grid. None of them is a choice.
DESCRIBED = (
    ((5.0, 5.5, -0.5), "on the grid, one episode over the limit"),
    ((5.0, 5.5, 0.0), "on the grid, the best feasible point"),
    ((5.0, 5.5, -0.4), "off the grid, tried after the stop"),
    ((6.0, 5.5, -0.5), "off the grid, tried after the stop"),
)


def describe() -> None:
    """What happened on development data in detail. In-sample, and not used to choose anything."""
    streams = assessed("development")
    background = [s for s in streams.values() if s.kind == "background" and s.scorable]
    quakes = [s for s in streams.values() if s.kind == "earthquake" and s.scorable]
    groups = primaries("development", streams, "P1")
    points = []
    for (ratio, short, long_short), why in DESCRIBED:
        point = Thresholds(
            emergence_ratio=ratio,
            max_short_period_ratio=short,
            min_log10_long_over_short=long_short,
        )
        verdicts = {g: ev.judge(s, point, use_mask=True) for g, s in groups.items()}
        points.append(
            {
                "thresholds": point.model_dump(),
                "why": why,
                "verdicts": {g: v.model_dump() for g, v in verdicts.items()},
                "groups_detected": sum(v.verdict == "detected" for v in verdicts.values()),
                "background_episodes": [
                    {
                        "stream_id": i,
                        "onset_utc": datetime.fromtimestamp(a.onset_epoch, tz=UTC).isoformat(),
                        "emergence": round(10**a.trigger.log10_emergence, 2),
                        "short_period": a.short_period.model_dump(),
                    }
                    for i, a in ev.background_episodes(background, point, use_mask=True)
                ],
                "background_episodes_no_mask": len(
                    ev.background_episodes(background, point, use_mask=False)
                ),
                "quake_streams_alarming_no_mask": sum(
                    ev.quake_stream_alarms(s, point, use_mask=False) for s in quakes
                ),
            }
        )
    probes = {
        p.name.removesuffix(".probe.json"): load(p, [])
        for p in sorted((WORK / "development").glob("*.probe.json"))
    }
    events = [
        {
            "stream_id": s.stream_id,
            "median_distance_deg": round(s.median_source_deg or 0.0, 1),
            "triggers": [
                {
                    "onset_after_origin_s": round(t.onset_epoch - (s.origin_epoch or 0.0)),
                    "emergence": round(10**t.trigger.log10_emergence, 2),
                    "short_period": t.short_period.model_dump(),
                    "masked_by": t.masked_by,
                }
                for t in s.triggers
            ],
        }
        for s in streams.values()
        if s.kind == "mass_movement"
    ]
    document = {
        "in_sample": "development data; never to be quoted as performance",
        "points": points,
        "events": events,
        "background_triggers": sum(len(s.triggers) for s in background),
        "background_triggers_masked": sum(
            t.masked_by is not None for s in background for t in s.triggers
        ),
        "random_time_probes": probes,
    }
    dump(REPORTS / "development_detail.json", document)
    for p in points:
        say(
            tuple(p["thresholds"].values()),
            p["why"],
            "groups",
            p["groups_detected"],
            "episodes",
            len(p["background_episodes"]),
            "no mask",
            p["background_episodes_no_mask"],
            "quakes no mask",
            p["quake_streams_alarming_no_mask"],
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("fetch", "score", "choose", "recount", "describe"))
    parser.add_argument("split", nargs="?", choices=("development", "test"), default="development")
    parser.add_argument("--budget-s", type=float, default=240.0)
    args = parser.parse_args()
    if args.step == "fetch":
        fetch(args.split)
    elif args.step == "score":
        score(args.split, args.budget_s)
    elif args.step == "choose":
        choose()
    elif args.step == "recount":
        recount()
    else:
        describe()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
