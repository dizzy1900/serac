"""Re-score the v1 M3 track candidates and write `reports/watch/v2/track_rescore.json`.

    python scripts/watch_track_rescore.py --dem-dir DIR --listing-dir DIR

`--dem-dir` holds `<aoi>.tif`, a GLO-30 window over the AOI. `--listing-dir` holds
`<aoi>_<start>_<end>.json`, an ASF SLC-BURST metadata listing. Neither is in git. No product is
ordered or downloaded, and no v1 report is written.

The rule's score depends on an incidence angle that is only nominal before a product exists, so
each candidate is scored at more than one angle. Where the order changes between them, the rule
does not decide the track.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from serac.adapters.eo.asf_bursts import read_listing
from serac.models.watch.anomaly import SENS_FLOOR
from serac.models.watch.geometry import (
    IW_NOMINAL_INCIDENCE_DEG,
    layover_shadow_masks,
    los_sensitivity,
)
from serac.models.watch.plan import aoi_bbox_4326
from serac.models.watch.raster import load_grid_spec, load_gridded_dem, sha256_of
from serac.models.watch.track_select import (
    MAX_GAP_DAYS,
    MAX_LAYOVER_SHADOW_FRACTION,
    MIN_SCENES,
    bursts_from_features,
    processed_subswaths,
    rule_digest,
    select_track,
    steep_mask,
)

WINDOWS = {
    "chamoli-rishiganga": ("20160101", "20210207"),
    "lhende-khola-trishuli": ("20220101", "20260826"),
}
SWEEP_DEG = 2.7
"""How far path 121 was delivered from its nominal angle in v1 (45.761 against 43.1)."""


def _day(text: str) -> datetime:
    return datetime.strptime(text, "%Y%m%d").replace(tzinfo=UTC)


def rescore(repo: Path, dem_dir: Path, listing_dir: Path, aoi: str) -> dict[str, Any]:
    start, end = WINDOWS[aoi]
    tif = dem_dir / f"{aoi}.tif"
    dem = load_gridded_dem(load_grid_spec(repo / "data/aoi" / aoi), tif, sha256=sha256_of(tif))
    mask, slope_grid, aspect_grid = steep_mask(dem)
    slope, aspect = slope_grid[mask], aspect_grid[mask]
    v1 = json.loads((repo / f"reports/watch/track_selection_{aoi}.json").read_text())
    delivered = json.loads((repo / f"reports/watch/mintpy_{aoi}.json").read_text())
    bbox = aoi_bbox_4326(repo / "data", aoi)
    listing = listing_dir / f"{aoi}_{start}_{end}.json"
    bursts = bursts_from_features(read_listing(listing))

    def terms(incidence: float, heading: float, coverage: float) -> dict[str, float]:
        layover, shadow = layover_shadow_masks(slope, aspect, incidence, heading)
        lost = float((layover | shadow).mean())
        sensitivity = float(los_sensitivity(slope, aspect, incidence, heading).mean())
        return {
            "incidence_deg": round(incidence, 3),
            "layover_fraction": round(float(layover.mean()), 4),
            "shadow_fraction": round(float(shadow.mean()), 4),
            "layover_shadow_fraction": round(lost, 4),
            "score": round(sensitivity * (1.0 - lost) * coverage, 6),
        }

    def lost_ground(incidence: float, heading: float) -> dict[str, Any]:
        """Which steep ground the track cannot measure, by the way it faces."""
        blocked = np.logical_or(*layover_shadow_masks(slope, aspect, incidence, heading))
        measurable = los_sensitivity(slope, aspect, incidence, heading) >= SENS_FLOOR
        out: dict[str, Any] = {
            "share_of_ground_above_the_sensitivity_floor_that_is_blocked": round(
                float(blocked[measurable].mean()), 4
            )
        }
        for name, centre in (("north", 0.0), ("east", 90.0), ("south", 180.0), ("west", 270.0)):
            faces = np.abs((aspect - centre + 180.0) % 360.0 - 180.0) <= 22.5
            out[name] = {
                "layover_or_shadow": round(float(blocked[faces].mean()), 4),
                "below_sensitivity_floor": round(float((~measurable)[faces].mean()), 4),
            }
        return out

    rows = []
    for c in v1["candidates"]:
        path, heading, coverage = c["path_number"], c["heading_deg"], c["coverage"]
        swaths = processed_subswaths([b for b in bursts if b.path_number == path], aoi_bbox=bbox)
        nominal = float(np.mean([IW_NOMINAL_INCIDENCE_DEG[s] for s in swaths]))
        at_processed = terms(nominal, heading, coverage)
        row = {
            "path_number": path,
            "flight_direction": c["flight_direction"],
            "subswaths": c["subswaths"],
            "processed_subswaths": swaths,
            "eligible": c["n_scenes"] >= MIN_SCENES
            and c["max_gap_days"] <= MAX_GAP_DAYS
            and at_processed["layover_shadow_fraction"] <= MAX_LAYOVER_SHADOW_FRACTION,
            "score_v1": c["score"],
            "at_processed_subswaths": at_processed,
            "at_mean_of_all_subswaths": terms(c["incidence_deg"], heading, coverage),
            "lost_ground_at_processed_subswaths": lost_ground(nominal, heading),
            "score_if_incidence_is_off_by": {
                f"{d:+.1f}": terms(nominal + d, heading, coverage)["score"]
                for d in (-SWEEP_DEG, SWEEP_DEG)
            },
        }
        if path == delivered["path_number"]:
            row["at_geometry_delivered_in_v1"] = terms(
                delivered["mean_incidence_deg"], delivered["heading_deg"], coverage
            ) | {"heading_deg": delivered["heading_deg"]}
        rows.append(row)

    def winner(basis: str) -> int:
        return int(
            max((r for r in rows if r["eligible"]), key=lambda r: r[basis]["score"])["path_number"]
        )

    ranked = sorted(
        (r for r in rows if r["eligible"]), key=lambda r: -r["at_processed_subswaths"]["score"]
    )
    first, second = (list(r["score_if_incidence_is_off_by"].values()) for r in ranked[:2])
    refetched = select_track(
        bursts, dem, aoi_id=aoi, aoi_bbox=bbox, window_start=_day(start), window_end=_day(end)
    )
    fields = {"path_number", "processed_subswaths", "incidence_deg", "n_scenes", "max_gap_days"}
    fields |= {"coverage", "score", "eligible"}
    return {
        "dem_sha256": dem.source_sha256,
        "slope_mask_pixels_v1": v1["slope_mask_pixels"],
        "slope_mask_pixels": int(mask.sum()),
        "selected_path_v1": v1["selected_path"],
        "committed_listing": {
            "selected_at_processed_subswaths": winner("at_processed_subswaths"),
            "selected_at_mean_of_all_subswaths": winner("at_mean_of_all_subswaths"),
            "decided_whatever_the_incidence_error": min(first) > max(second),
            "candidates": rows,
        },
        "refetched_listing": {
            "sha256": hashlib.sha256(listing.read_bytes()).hexdigest(),
            "selected_path": refetched.selected_path,
            "candidates": [c.model_dump(include=fields) for c in refetched.candidates],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dem-dir", type=Path, required=True)
    parser.add_argument("--listing-dir", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    payload = {
        "title": "v1 track candidates re-scored with the corrected layover/shadow masks",
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "generated_by": "scripts/watch_track_rescore.py",
        "status": "re-analysis; overwrites no v1 report",
        "rule_sha256": rule_digest(),
        "method": {
            "committed_listing": (
                "heading, coverage, scene counts and gaps of every candidate taken unchanged from "
                "reports/watch/track_selection_<aoi>.json (the v1 burst listing itself is not in "
                "git, RELEASE_STATUS gap 71); layover, shadow and sensitivity recomputed over the "
                "slope >= 25 degree mask. Processed subswaths come from the refetched listing"
            ),
            "refetched_listing": (
                "select_track run in full on an ASF SLC-BURST metadata listing fetched "
                "2026-12-24 for the same bbox and window; no product was ordered or downloaded"
            ),
            "incidence_error": (
                f"+-{SWEEP_DEG} degrees, the difference between nominal and delivered on path 121"
            ),
            "dem": (
                "Copernicus GLO-30 public COG windows re-read for this check and warped with "
                "load_gridded_dem; the bytes differ from the v1 crop, so the steep mask differs "
                "by at most 0.011 % of its pixels"
            ),
        },
        "aois": {aoi: rescore(repo, args.dem_dir, args.listing_dir, aoi) for aoi in WINDOWS},
    }
    out = repo / "reports/watch/v2/track_rescore.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
