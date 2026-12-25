"""Rule G5 of M1 v2's registration: does the detector behave the same however it is fed?

Usage (from the repository root, offline)::

    python scripts/m1v2_mechanics.py    # writes reports/m1/v2/mechanics.json

Runs on development events and one development background block, never on test streams. It
compares the detector with itself, so it says nothing about how well it detects.

Registered rule (a) compares scores only, and so could not see that the stated decision times were
too early. `beyond_the_registration` adds triggers and decisions: a record cut at any moment must
give the same triggers, among those already said to be decided, and a record cut at a trigger's
decision time must give the same decision at every point of the threshold grid. On these twelve
events the old decision times pass that too, because no peak moved late enough; the case that fails
under the old rule is `test_a_trigger_is_not_decided_until_no_later_step_could_move_it`.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.discriminator import longperiod as lp
from serac.models.discriminator.lp_detector import (
    DECISION_TAIL_S,
    Segment,
    ShortPeriodCheck,
    assess,
    check_short_period,
    reduce_record,
)
from serac.models.discriminator.lp_evaluate import grid
from serac.models.discriminator.lp_sites import MIN_SITES, Site
from serac.pipelines import m1v2_streams as ms
from serac.pipelines.m1v2_fetch import StreamRecord

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data/raw/m1v2/development"
OUTPUT = REPO / "reports/m1/v2/mechanics.json"
N_CUTS = 20
SETTLED_AFTER_START_S = 3600


def score(samples: np.ndarray, sites: list[Site], centre: tuple[float, float]) -> Any:
    source = lp.source_grid(sites, *centre)
    config = lp.ScanConfig(emergence_ratio=ms.SCAN_RATIO, site_fraction=0.5)
    best, which = lp.scan(lp.site_scores(samples), source, config.sites_needed(len(sites)))
    return best, lp.triggers(best, which, source, ms.SCAN_RATIO), source


def moved(reference: list[int], other: list[int]) -> list[int]:
    """Trigger times (s) on either list with no partner within one step on the other."""
    lost = [t for t in reference if all(abs(t - u) > lp.STEP_S for u in other)]
    return sorted(lost + [t for t in other if all(abs(t - u) > lp.STEP_S for u in reference)])


def trimmed_segments(path: Path, first: float, last: float) -> dict[str, list[Segment]]:
    """The broadband file cut to exactly the registered span before it is filtered."""
    from obspy import UTCDateTime, read

    out: dict[str, list[Segment]] = {}
    for trace in read(str(path), format="MSEED").trim(UTCDateTime(first), UTCDateTime(last)):
        segment = reduce_record(
            np.asarray(trace.data),
            float(trace.stats.sampling_rate),
            float(trace.stats.starttime.timestamp),
        )
        if segment is not None:
            out.setdefault(f"{trace.stats.network}.{trace.stats.station}", []).append(segment)
    return out


def decisions(check: ShortPeriodCheck) -> list[bool]:
    return [check.passes(point) for point in grid()]


def decided_by(triggers: list[lp.Trigger], source: lp.SourceGrid, cut: float) -> list[lp.Trigger]:
    """Triggers whose refinement window has been scored by `cut` seconds into the record."""
    return [
        t for t in triggers if t.last_step_compared * lp.STEP_S + source.decision_delay_s <= cut
    ]


def main() -> int:
    table = json.loads((REPO / "reports/m1/v2/streams_development.json").read_text())
    rows: list[dict[str, Any]] = []
    for stream_id in sorted(k for k in table if k.startswith("ev-")):
        record = StreamRecord.model_validate(table[stream_id])
        if len(record.sites) < MIN_SITES:
            continue
        spec, centre = record.spec, (record.spec.latitude, record.spec.longitude)
        samples = ms.load_long_period(REPO, record)
        best, triggers, source = score(samples, record.sites, centre)
        times = [t.step * lp.STEP_S for t in triggers]
        n = samples.shape[1]

        worst = 0.0
        cuts_changed = 0
        for cut in np.linspace(4000, n, N_CUTS).astype(int):
            part, early, _ = score(samples[:, :cut], record.sites, centre)
            cuts_changed += decided_by(early, source, cut) != decided_by(triggers, source, cut)
        # The moments that matter: while a trigger's peak could still move.
        for trigger in triggers:
            for step in range(trigger.first_step, trigger.first_step + lp.REFINE_STEPS):
                cut = int(step * lp.STEP_S + source.decision_delay_s)
                _, early, _ = score(samples[:, :cut], record.sites, centre)
                cuts_changed += decided_by(early, source, cut) != decided_by(triggers, source, cut)
            settled = int((cut - source.decision_delay_s) // lp.STEP_S) - 1
            worst = max(worst, float(np.abs(part[:settled] - best[:settled]).max()))

        late: dict[str, list[int]] = {}
        for shift in (600, 1200):
            _, again, _ = score(samples[:, shift:], record.sites, centre)
            begin = shift + SETTLED_AFTER_START_S
            late[str(shift)] = moved(
                [t for t in times if t >= begin],
                [t.step * lp.STEP_S + shift for t in again if t.step * lp.STEP_S + shift >= begin],
            )

        rng = np.random.default_rng(int(stream_id.removeprefix("ev-")))
        holed = samples.copy()
        for row in holed:
            at = int(rng.integers(3000, n - 10))
            row[at : at + 5] = np.nan
        _, again, _ = score(holed, record.sites, centre)
        gaps = moved(times, [t.step * lp.STEP_S for t in again])

        changed = compared = live_changed = live_compared = 0
        path = RAW / stream_id / "bh.mseed"
        if path.exists():
            whole = ms.load_segments([path])
            for trigger in triggers:
                onset = spec.start_utc.timestamp() + trigger.step * lp.STEP_S
                a = check_short_period(trigger, record.sites, whole, onset)
                if not a.usable:
                    continue
                cut_down = trimmed_segments(
                    path, onset - ms.WINDOW_BEFORE_S, onset + DECISION_TAIL_S
                )
                b = check_short_period(trigger, record.sites, cut_down, onset)
                compared += 1
                changed += decisions(a) != decisions(b)
                start = spec.start_utc.timestamp()
                full = assess(trigger, source, record.sites, start, whole, [], centre)
                stop = full.decision_epoch
                if stop > spec.end_utc.timestamp():
                    continue
                _, seen, _ = score(samples[:, : int(stop - start)], record.sites, centre)
                live = check_short_period(
                    trigger, record.sites, trimmed_segments(path, start, stop), onset
                )
                live_compared += 1
                live_changed += trigger not in seen or decisions(live) != decisions(a)
        rows.append(
            {
                "stream_id": stream_id,
                "n_sites": len({s.key for s in record.sites}),
                "truncation_max_abs_difference": worst,
                "triggers": len(times),
                "triggers_moved_by_later_start": late,
                "triggers_moved_by_a_5_s_gap": gaps,
                "cuts_that_changed_a_decided_trigger": cuts_changed,
                "decisions_replayed_at_their_decision_time": live_compared,
                "decisions_changed_when_replayed": live_changed,
                "short_period_checks_compared": compared,
                "short_period_decisions_changed_by_trimming": changed,
            }
        )

    block = StreamRecord.model_validate(table["bg-hma-2022-02-20"])
    samples = ms.load_long_period(REPO, block)
    clock = time.process_time()
    score(samples, block.sites, (block.spec.latitude, block.spec.longitude))
    speed = samples.shape[1] / (time.process_time() - clock)

    document = {
        "computed_at_utc": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "rules": {
            "a_truncation": max(r["truncation_max_abs_difference"] for r in rows) <= 1e-6,
            "b_later_start": not any(
                v for r in rows for v in r["triggers_moved_by_later_start"].values()
            ),
            "c_gap": not any(r["triggers_moved_by_a_5_s_gap"] for r in rows),
            "d_sites": all(r["n_sites"] >= MIN_SITES for r in rows),
            "e_trimming": not any(r["short_period_decisions_changed_by_trimming"] for r in rows),
            "f_speed": speed >= 50.0,
        },
        "beyond_the_registration": {
            "decided_triggers_and_decisions_survive_truncation": not any(
                r["cuts_that_changed_a_decided_trigger"] or r["decisions_changed_when_replayed"]
                for r in rows
            ),
        },
        "times_real_time_stage_a_one_core": round(speed),
        "streams": rows,
    }
    OUTPUT.write_text(json.dumps(document, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps([document["rules"], document["beyond_the_registration"]]) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
