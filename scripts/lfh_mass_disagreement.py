"""Why M2's two mass estimators disagree, split into its factors.

    python scripts/lfh_mass_disagreement.py /path/to/data/interim/lfh_v06/events.all.jsonl

A is `F_max / (g sin(angle_A) (1 - phi))`, B is `p_max / (t_acc g sin(angle_B) (1 - phi))`,
and the friction share phi is the same in both. So their ratio is exactly

    A / B = [F_max t_acc / p_max] * [sin(angle_B) / sin(angle_A)]

The first factor is the peak acceleration over the mean one, the second the two slopes. No new
estimator is computed here. The file read holds the quick-solver forces of the development events
that `diagnose_lfh_v06.py events` wrote; the six that compute are kept in `event_forces.json`.
`v0.4.0` rows are read from the committed reports.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.lfh.config import config_for_version
from serac.models.lfh.mass import half_rise_time_s, summarise
from serac.models.lfh.references import load_references
from serac.models.lfh.trajectory import momentum_axis_bearing, slope_from_drop_and_runout

EVENTS = ("bingham-canyon-2013-1", "taan-fiord-2015", "lamplugh-glacier-2016")
OUT = Path("reports/m2/mass")


def every_second(coarse: Any) -> np.ndarray:
    values = np.asarray(coarse, dtype=float)
    knots = np.arange(values.shape[1]) * 5.0
    return np.vstack([np.interp(np.arange(301), knots, v) for v in values])


def split(event: str, forces: np.ndarray) -> dict[str, Any]:
    target = next(t for t in load_references(Path(".")).targets if t.target_id == event)
    assert target.fall_height_m is not None and target.runout_m is not None
    limits = config_for_version("0.4.0").mass
    low, high = limits.min_path_angle_deg, limits.max_path_angle_deg
    s = summarise(forces, dt=1.0)
    rise = half_rise_time_s(forces, dt=1.0)
    whole = min(max(slope_from_drop_and_runout(target.fall_height_m, target.runout_m), low), high)
    then = min(max(s.path_angle_deg, low), high)
    level = np.linalg.norm(forces[1:], axis=0)
    at = int(np.argmax(level))
    bearing = math.radians(momentum_axis_bearing(forces, dt=1.0))
    along = math.cos(bearing) * forces[1] + math.sin(bearing) * forces[2]
    fastest = int(np.argmax(np.linalg.norm(np.cumsum(forces, axis=1), axis=0)))
    shape = s.peak_force_n * rise / s.impulse_ns
    slopes = math.sin(math.radians(then)) / math.sin(math.radians(whole))
    return {
        "angle_a_whole_path_deg": round(whole, 1),
        "angle_b_at_the_largest_level_force_deg": round(then, 1),
        "peak_over_mean_acceleration": round(shape, 2),
        "ratio_of_the_slopes": round(slopes, 2),
        "a_over_b": round(shape * slopes, 2),
        "acceleration_time_s": rise,
        # A slide that speeds up downhill pushes the ground up and back. One sign each.
        "largest_level_force_comes": "while it speeds up" if along[at] < 0 else "while it brakes",
        "s_after_the_largest_momentum": at - fastest,
        "vertical_force_there": "up" if forces[0, at] > 0 else "down",
        "level_force_and_vertical_fit_one_downhill_slope": bool(forces[0, at] * along[at] < 0),
    }


def main() -> None:
    rows, kept = {}, {}
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        event = row["key"].split("/")[0]
        found = (row["methods"] or {}).get("spectral 210")
        if event not in EVENTS or not found or not found["computed"]:
            continue
        kept[row["key"]] = {"peak_n": found["peak_n"], "forces_every_5_s": found["forces"]}
        rows[row["key"] + ", 0.6.0 settings"] = split(
            event, every_second(found["forces"]) * found["peak_n"]
        )
    for event in EVENTS:
        for folder in ("multiband", "lh"):
            report = json.loads(Path(f"reports/m2/v0.4.0/{folder}/{event}.json").read_text())
            history = report["force_history"]
            if history["status"] != "computed":
                continue
            forces = np.array([history[f"force_{c}_n"] for c in ("up", "north", "east")])
            rows[f"{event}/{folder}, 0.4.0"] = split(event, forces)
    text = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in rows.items())
    (OUT / "disagreement.json").write_text(text + "\n}\n", encoding="utf-8")
    text = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in kept.items())
    (OUT / "event_forces.json").write_text(text + "\n}\n", encoding="utf-8")
    for name, value in rows.items():
        print(name, value)


if __name__ == "__main__":
    main()
