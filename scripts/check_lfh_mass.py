"""Looked at AFTER the choice of `study_lfh_mass.py`. Explains it; chooses nothing.

    python scripts/check_lfh_mass.py

Same SYNTHETIC slides and stored inversions. It asks what today's intervals hold of the known mass,
how the self-contained candidate does under the same check, whether solutions that point backwards
matter, and what is left when no fall is known.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
from run_lfh_acceptance import read_rows
from study_lfh_mass import (
    CONFIG,
    FAMILIES,
    OUT,
    WORK,
    candidates,
    every_second,
    off,
    slide_of,
    told,
)

from serac.models.lfh.acceptance import bearing_difference
from serac.models.lfh.mass import dem_trajectory_estimate, seismic_impulse_estimate
from serac.models.lfh.trajectory import momentum_axis_bearing


def look(row: dict[str, Any]) -> dict[str, Any]:
    true_force, truth = slide_of(
        row["event"], row["window"], row["family"], row["level"], row["number"]
    )
    found, mass = every_second(row["forces"]), truth["released_kg"]
    length, fall, lasted = told(truth, wrong=False)
    out: dict[str, Any] = {"family": row["family"], "window": row["window"]}
    for label, force in (("found", found), ("true", true_force)):
        b = seismic_impulse_estimate(force, dt=1.0, config=CONFIG.mass, half_rise=True)
        a = dem_trajectory_estimate(
            force,
            dt=1.0,
            config=CONFIG.mass,
            profile=None,
            published_drop_m=fall,
            published_runout_m=length,
        )
        low, high = min(a.mass_kg_p05, b.mass_kg_p05), max(a.mass_kg_p95, b.mass_kg_p95)
        middle = math.sqrt(a.mass_kg_p50 * b.mass_kg_p50)
        out[f"{label}: B holds the mass"] = b.mass_kg_p05 <= mass <= b.mass_kg_p95
        out[f"{label}: A and B together hold the mass"] = low <= mass <= high
        out[f"{label}: factor 4 round their middle holds it"] = 0.25 <= middle / mass <= 4.0
        out[f"{label}: A over B within 3"] = 1 / 3 <= a.mass_kg_p50 / b.mass_kg_p50 <= 3
        if label == "found":
            on_found = b
        else:
            out["B on the found force holds B on the true force"] = (
                on_found.mass_kg_p05 <= b.mass_kg_p50 <= on_found.mass_kg_p95
            )
    answers = candidates(found, length, fall, lasted)
    out["slope_then"], out["fall"] = answers["slope_then"] / mass, answers["fall"] / mass
    # The momentum of a slide with no fall given: one fall for all, the middle of those drawn.
    out["impulse"] = float(np.linalg.norm(np.cumsum(found, axis=1), axis=0).max())
    out["true_impulse"] = float(np.linalg.norm(np.cumsum(true_force, axis=1), axis=0).max())
    out["released_kg"], out["told_fall_m"] = mass, fall
    out["turned_deg"] = bearing_difference(
        momentum_axis_bearing(found, dt=1.0), momentum_axis_bearing(true_force, dt=1.0)
    )
    return out


def held(ratios: Any) -> float:
    return round(float(np.quantile(off(np.asarray(ratios)), 0.9, method="higher")), 2)


def main() -> None:
    rows = [r for r in read_rows(sorted(WORK.glob("slides.*.jsonl"))) if r["state"] == "computed"]
    cases = [look(r) for r in rows]
    flags = [k for k in cases[0] if ":" in k or k.startswith("B on")]
    groups = {"all": cases} | {f: [c for c in cases if c["family"] == f] for f in FAMILIES}
    late = [c for c in cases if c["window"] >= 5]
    back = [c for c in cases if c["turned_deg"] >= 135]
    share = [c["impulse"] / c["true_impulse"] for c in cases]
    payload = {
        "provenance": "synthetic slides in recorded noise",
        "what": "Looked at after the choice. Changes nothing in it.",
        "present_estimators_share_of_cases": {
            k: {g: round(float(np.mean([c[k] for c in some])), 3) for g, some in groups.items()}
            for k in flags
        },
        "slope_then_with_a_factor_3.5_on_the_second_half": {
            f: round(float(np.mean([off(np.array([c["slope_then"]]))[0] <= 3.5
                                    for c in late if c["family"] == f])), 3)
            for f in FAMILIES
        },
        "fall_and_slope_then_within_a_factor_3": {
            g: round(float(np.mean([1 / 3 <= c["fall"] / c["slope_then"] <= 3 for c in some])), 3)
            for g, some in groups.items()
        },
        "fall_holds_within_3": {
            g: round(float(np.mean(off(np.array([c["fall"] for c in some])) <= 3)), 3)
            for g, some in groups.items()
        },
        "solutions_that_point_back": {
            "cases": len(back),
            "of": len(cases),
            "fall_over_truth_5_50_95": [
                round(float(v), 2) for v in np.percentile([c["fall"] for c in back], (5, 50, 95))
            ],
            "within_3": round(float(np.mean(off(np.array([c["fall"] for c in back])) <= 3)), 3),
        },
        "impulse_over_true_impulse_2.5_50_97.5": [
            round(float(v), 2) for v in np.percentile(share, (2.5, 50, 97.5))
        ],
        "fall_times_off_90_percent_worst_family": max(
            held([c["fall"] for c in groups[f]]) for f in FAMILIES
        ),
    }  # fmt: skip
    (OUT / "checks.json").write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
