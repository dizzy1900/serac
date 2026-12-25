"""Compare v1's interferogram networks with what the registered v2 tracks need.

    python scripts/watch_network_gap.py --listing-dir DIR

v1's network is read from `data/manifest.jsonl`: the pairs whose products were fetched. The v2
network is `build_network_plan` on ASF SLC-BURST metadata listings `<aoi>_<start>_<end>.json` in
DIR. Listings are not in git, so their sha256 is recorded. Nothing is ordered or downloaded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from serac.adapters.eo.asf_bursts import listing_path
from serac.models.watch import watch_reports_dir
from serac.models.watch.network import DEFAULT_MAX_BT_DAYS, DEFAULT_N_CONN, PLANNED_LOOKS
from serac.models.watch.plan import REGISTERED_PATHS, REGISTERED_WINDOWS, build_network_plan

Pair = tuple[str, str]


def _day(text: str) -> datetime:
    return datetime.strptime(text, "%Y%m%d").replace(tzinfo=UTC)


def _dates(pairs: set[Pair]) -> list[str]:
    return sorted({day for pair in pairs for day in pair})


def _names(pairs: set[Pair]) -> list[str]:
    return ["_".join(pair) for pair in sorted(pairs)]


def describe(pairs: set[Pair]) -> dict[str, Any]:
    """Size of a network and its longest interval without an acquisition."""
    dates = _dates(pairs)
    days, before, after = max(((_day(b) - _day(a)).days, a, b) for a, b in pairwise(dates))
    return {
        "n_pairs": len(pairs),
        "n_acquisitions": len(dates),
        "first": dates[0],
        "last": dates[-1],
        "largest_gap_days": days,
        "largest_gap": [before, after],
        "pairs_across_the_largest_gap": _names({p for p in pairs if p[0] <= before < p[1]}),
    }


def fetched_pairs(manifest: Path, path_number: int) -> set[Pair]:
    """The pairs of one relative orbit whose product zip the ledger records as fetched."""
    prefix = f"S1_{path_number:03d}_"
    out: set[Pair] = set()
    with manifest.open(encoding="utf-8") as fh:
        for line in fh:
            if prefix not in line:
                continue
            row = json.loads(line)
            if (
                row["source"] == "hyp3_insar"
                and row["status"] == "fetched"
                and row["product_id"].startswith(prefix)
            ):
                first, last = row["product_id"].removeprefix(prefix).split("_")
                out.add((first, last))
    return out


def compare(repo: Path, listing_dir: Path, aoi: str) -> dict[str, Any]:
    start, end = REGISTERED_WINDOWS[aoi]
    listing = listing_dir / listing_path(listing_dir, aoi, start, end).name
    v1_path = json.loads((repo / f"reports/watch/mintpy_{aoi}.json").read_text())["path_number"]
    v1 = fetched_pairs(repo / "data/manifest.jsonl", v1_path)
    with tempfile.TemporaryDirectory() as scratch:
        selection = watch_reports_dir(Path(scratch)) / f"track_selection_{aoi}.json"
        selection.parent.mkdir(parents=True)
        selection.write_text(json.dumps({"burst_listing": str(listing)}), encoding="utf-8")
        plan = build_network_plan(
            data_dir=repo / "data",
            reports_dir=Path(scratch),
            aoi_id=aoi,
            window_start=start,
            window_end=end,
            path_number=REGISTERED_PATHS[aoi],
            n_conn=DEFAULT_N_CONN,
            max_bt_days=DEFAULT_MAX_BT_DAYS,
            looks=PLANNED_LOOKS,
        )
    v2: set[Pair] = {
        (f"{p.reference_date:%Y%m%d}", f"{p.secondary_date:%Y%m%d}") for p in plan.pairs
    }
    out: dict[str, Any] = {
        "v1_network": {"path_number": v1_path} | describe(v1),
        "v2_plan": {"path_number": plan.path_number, "burst_ids": plan.burst_ids} | describe(v2),
        "listing_sha256": hashlib.sha256(listing.read_bytes()).hexdigest(),
        "pairs_to_order": len(v2),
    }
    if plan.path_number == v1_path:
        out |= {
            "pairs_to_order": len(v2 - v1),
            "new_pairs": _names(v2 - v1),
            "new_acquisitions": sorted(set(_dates(v2)) - set(_dates(v1))),
            "v1_pairs_the_plan_no_longer_contains": _names(v1 - v2),
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listing-dir", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    payload = {
        "title": "v1 interferogram networks against the networks the v2 tracks need",
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "generated_by": "scripts/watch_network_gap.py",
        "method": {
            "v1_network": "pairs whose product zip data/manifest.jsonl records as fetched",
            "v2_plan": (
                "build_network_plan with its default settings on an ASF SLC-BURST metadata listing "
                "fetched 2026-12-24; a date counts only when every burst of the stack is listed"
            ),
            "ordered": "nothing",
        },
        "aois": {aoi: compare(repo, args.listing_dir, aoi) for aoi in REGISTERED_WINDOWS},
    }
    out = watch_reports_dir(repo / "reports") / "network_gap.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
