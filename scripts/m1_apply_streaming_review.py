"""Rewrite M1 v0's latency reports under the rule that a pre-origin alarm is a failure.

Usage (from the repository root, offline)::

    python scripts/m1_apply_streaming_review.py            # rewrite reports/m1/latency_*.json
    python scripts/m1_apply_streaming_review.py --check    # exit 1 if a committed file differs

No model runs here. The inputs are the two superseded reports (streams that began 60 s before
the origin and stopped at the first alarm) and `reports/m1/streaming_review_2026-12-24.json`
(the same shipped detector on continuous data from 3,600 s before). The output is what those
runs support once every alarm counts: no clean detection of either event.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from serac.models.discriminator import latency as lat

REVIEW = Path("reports/m1/streaming_review_2026-12-24.json")
SUPERSEDED = Path("reports/m1/superseded")
OLD_PRE_ORIGIN_S = 60.0
MODES: tuple[lat.Mode, ...] = ("batch_600s", "sliding_180s")


def _load(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def build(repo: Path, event_id: str) -> str:
    review = _load(repo / REVIEW)
    old_path = SUPERSEDED / f"latency_{event_id}_from_origin_minus_60s.json"
    old = _load(repo / old_path)
    origin = datetime.fromisoformat(old["origin_utc"])
    with_data = {
        "chamoli-2021": 7,
        "langtang-lhende-2026": len(review["langtang_receivers"]["selected_with_data"]),
    }[event_id]
    runs = {
        r["event_id"]: r
        for r in review["continuous_runs"]
        if r["stream_start_s"] <= -lat.MIN_PRE_ORIGIN_S
    }
    results = []
    for mode in MODES:
        run = runs.get(event_id) if mode == review["detector"]["mode"] else None
        if run is not None:
            results.append(
                lat.summarise_mode(
                    mode,
                    [lat.AlarmRecord.model_validate(a) for a in run["alarms"]],
                    origin,
                    stream_start_s=run["stream_start_s"],
                    windows_scored=run["windows_scored"],
                    notes=[f"alarms from {REVIEW.as_posix()}, run {run['run_id']}"],
                )
            )
            continue
        before = next(m for m in old["modes"] if m["mode"] == mode)
        alarms = (
            [
                lat.AlarmRecord(
                    seconds_after_origin=before["stream_latency_s"],
                    calibrated_probability=before["probability"],
                    class_label=before["class_label"],
                )
            ]
            if before["fired"]
            else []
        )
        results.append(
            lat.summarise_mode(
                mode,
                alarms,
                origin,
                stream_start_s=-OLD_PRE_ORIGIN_S,
                windows_scored=before["windows_scored"],
                notes=[f"alarms from {old_path.as_posix()}, which stopped at the first one"],
            )
        )
    report = lat.build_report(
        event_id,
        origin,
        results,
        n_receivers=with_data,
        n_receivers_selected=old["n_receivers"],
        notes=[
            f"derived by scripts/m1_apply_streaming_review.py from {REVIEW.as_posix()} and "
            f"{old_path.as_posix()}; no model was run to write this file, so it has no "
            "measurement time of its own",
        ],
    ).model_copy(update={"measured_at_utc": None})
    return report.model_dump_json(indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a committed file differs")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    status = 0
    for event_id in ("chamoli-2021", "langtang-lhende-2026"):
        target = repo / "reports" / "m1" / f"latency_{event_id}.json"
        text = build(repo, event_id)
        if not args.check:
            target.write_text(text, encoding="utf-8")
            sys.stdout.write(f"wrote {target.relative_to(repo)}\n")
        elif not target.exists() or target.read_text(encoding="utf-8") != text:
            sys.stderr.write(f"{target.relative_to(repo)} differs from its derivation\n")
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
