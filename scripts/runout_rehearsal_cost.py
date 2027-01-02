"""What the registered ensemble costs, from the members of the rehearsal on the made-up valley.

    python scripts/runout_rehearsal_cost.py collect --members DIR --yard FILE --out FILE.json
    python scripts/runout_rehearsal_cost.py report --measured FILE.json

`collect` reads the `run.json` of each finished member and keeps its cost, its friction and volume
and the sizes of its files. **It keeps no arrival and no reach.** `report` fits a line in logarithms
to those costs and adds up the 884 registered draws. See section "What is measured" of
`reports/runout_v2/rehearsal/PLAN.md` for the method. AI-written; no person has reviewed it.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.design_v2 import BLOCKS, block_indices, member, member_values

STOP_CORE_HOURS, STOP_BYTES = 40.0, 512 * 1024**2
"""The plan's stops. They are quoted here and decided nowhere in this file."""
USD_PER_CORE_HOUR = 0.3264 / 8
"""m7g.2xlarge, as `infra/jobs/runout-ensemble-v2.yaml` has it. One rented core is taken to be as
fast as one of this laptop, which was not measured."""
QUIET = 1.5
"""How much faster a quiet machine may be. From `reports/runout/CELL_SIZE.md`; the minutes of the
rehearsal itself differ by 1.13 (median), against a least busy minute that may have been busy."""
ANOTHER_VALLEY = 1.25
"""Added to the high end, for another valley and machine. A judgement: nothing here measures it."""
AT_15_M_HOURS = (32 * 6.0, 32 * 6.3, 32 * 9.0)
"""The paired block of 32 at 15 m, which a main grid of 30 m needs. From `CELL_SIZE.md`."""
ONE_PROCESS = 0.74
"""Share of a processor that one member had, cost over wall time of all members together."""
WAITING, SLOWER = 1.44, 3.0
"""Assumed in `infra/jobs/runout-ensemble-v2.yaml` for the dear end of a rented machine."""
DRAWS = 4000
CFL = 0.45


def collect(members: Path, yard: Path) -> dict[str, Any]:
    seen = [json.loads(line) for line in yard.read_text(encoding="utf-8").splitlines()]
    rows = []
    for path in sorted(members.glob("*/*/run.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        start = datetime.fromisoformat(run["started_utc"]).timestamp()
        end = path.stat().st_mtime
        during = [s for s in seen if start - 90 <= s["t"] <= end + 90]
        rows.append(
            {
                "block": path.parents[1].name,
                "index": run["index"],
                "resolution_m": run["settings"]["resolution_m"],
                "cfl": run["settings"]["cfl"],
                "mu": run["parameters"]["mu"],
                "release_volume_m3": run["parameters"]["release_volume_m3"],
                "entrains": run["parameters"]["entrainment_coefficient"] > 0.0,
                "core_s": round(run["core_s"], 1),
                "wall_s": round(end - start, 1),
                "steps": run["steps"],
                "attempts": len(run["attempts"]),
                "bytes": {p.name: p.stat().st_size for p in sorted(path.parent.iterdir())},
                "yardstick_s": round(statistics.median(s["y"] for s in during), 5)
                if during
                else None,
                "load": round(statistics.median(s["load"] for s in during), 1) if during else None,
            }
        )
    return {
        "what": "SYNTHETIC ground: cost of members on a made-up valley. No arrival and no reach.",
        "yardstick_least_s": min(s["y"] for s in seen),
        "members": rows,
    }


def design(mu: Any, volume: Any) -> np.ndarray:
    return np.stack([np.ones(len(mu)), np.log(mu), np.log(volume / 1.0e8)], axis=1)


def report(measured: dict[str, Any]) -> dict[str, Any]:
    rng = np.random.default_rng(1)
    rows = measured["members"]
    plain = [r for r in rows if r["cfl"] == CFL]
    coarse = [r for r in plain if r["resolution_m"] == 60.0]
    fine = {r["index"]: r for r in plain if r["resolution_m"] == 30.0}
    main = {r["index"]: r for r in coarse if r["block"] == "library"}
    pairs = [(main[i], fine[i]) for i in sorted(fine) if i in main]
    ratios = np.asarray([b["core_s"] / a["core_s"] for a, b in pairs])
    sizes = np.asarray([sum(b["bytes"].values()) / sum(a["bytes"].values()) for a, b in pairs])

    wanted: list[tuple[str, float, float, float, float]] = []
    for which in BLOCKS:
        if which.only_after_failure:
            continue
        settings = member(which, block_indices(which)[0])[2]
        for i in block_indices(which):
            v = member_values(which.seed, i)
            wanted.append(
                (which.name, v["mu"], v["release_volume_m3"], CFL / settings.cfl,
                 settings.resolution_m)
            )  # fmt: skip
    name = np.asarray([w[0] for w in wanted])
    grid = design(np.asarray([w[1] for w in wanted]), np.asarray([w[2] for w in wanted]))
    times = np.asarray([w[3] for w in wanted])
    at_30 = np.asarray([w[4] == 30.0 for w in wanted])

    x = design(*(np.asarray([r[k] for r in coarse]) for k in ("mu", "release_volume_m3")))
    cost = np.log([r["core_s"] for r in coarse])
    size = np.log([sum(r["bytes"].values()) for r in coarse])

    def total(
        y: np.ndarray, pick: np.ndarray, ratio: float, weight: np.ndarray
    ) -> dict[str, float]:
        """Hours or megabytes of the library and of all blocks, with either main grid."""
        line, *_ = np.linalg.lstsq(x[pick], y[pick], rcond=None)
        rest = y[pick] - x[pick] @ line
        # the mean of a scattered quantity is above the exponent of the mean of its logarithm
        value = np.exp(grid @ line) * np.exp(rest).mean() * weight
        return {
            "library_60": value[name == "library"].sum(),
            "all_60": (value * np.where(at_30, ratio, 1.0)).sum(),
            "library_30": ratio * value[name == "library"].sum(),
            "all_30_same_size": ratio * value.sum(),
        }

    everything = np.arange(len(coarse))
    out: dict[str, Any] = {}
    for what, y, ratio, weight in (
        ("core_hours", cost, ratios, times / 3600.0),
        ("megabytes", size, sizes, np.ones(len(wanted)) / 1024**2),
    ):
        centre = total(y, everything, float(np.exp(np.log(ratio).mean())), weight)
        drawn = []
        while len(drawn) < DRAWS:
            pick = rng.integers(0, len(coarse), len(coarse))
            if np.linalg.matrix_rank(x[pick]) < 3:
                continue
            drawn.append(
                # four pairs do not show their own spread, so the ratio is drawn from Student's t
                total(
                    y,
                    pick,
                    float(
                        np.exp(
                            np.log(ratio).mean()
                            + rng.standard_t(len(ratio) - 1)
                            * np.log(ratio).std(ddof=1)
                            / np.sqrt(len(ratio))
                        )
                    ),
                    weight,
                )
            )
        out[what] = {
            k: [round(float(v), 1) for v in
                (np.quantile([d[k] for d in drawn], 0.025), centre[k],
                 np.quantile([d[k] for d in drawn], 0.975))]
            for k in centre
        }  # fmt: skip
    line, *_ = np.linalg.lstsq(x, cost, rcond=None)
    slow = [r["yardstick_s"] / measured["yardstick_least_s"] for r in plain if r["yardstick_s"]]
    plan = {
        k: [low / QUIET, mid, high * ANOTHER_VALLEY]
        for k, (low, mid, high) in out["core_hours"].items()
    }
    plan["all_30_and_15_m_pairs"] = [
        a + b for a, b in zip(
            plan["all_30_same_size"],
            (AT_15_M_HOURS[0] / QUIET, AT_15_M_HOURS[1], AT_15_M_HOURS[2]),
            strict=True,
        )
    ]  # fmt: skip
    return {
        "members_measured": {"60": len(coarse), "30": len(fine)},
        "runs_added_up": len(wanted),
        "core_s_60": [min(r["core_s"] for r in coarse), float(np.median(np.exp(cost))),
                      max(r["core_s"] for r in coarse)],
        "core_s_30": [r["core_s"] for r in fine.values()],
        "cost_30_over_60": [round(float(r), 2) for r in ratios],
        "size_30_over_60": [round(float(r), 2) for r in sizes],
        "exponents": {"friction": round(float(line[1]), 3), "volume": round(float(line[2]), 3)},
        "spread_about_the_line": round(float(np.std(cost - x @ line, ddof=3)), 3),
        "slower_than_the_least_busy_minute": [
            round(min(slow), 2), round(statistics.median(slow), 2),
                                              round(max(slow), 2)],
        "low_central_high": out,
        "to_plan_with": {
            k: {
                "core_hours": [round(v) for v in h],
                "days_of_one_process": [round(v / ONE_PROCESS / 24.0, 1) for v in h],
                "usd": [
                    round(h[0] * USD_PER_CORE_HOUR, 1),
                    round(h[1] * USD_PER_CORE_HOUR, 1),
                    round(h[2] * USD_PER_CORE_HOUR * WAITING * SLOWER, 1),
                ],
            }
            for k, h in plan.items()
        },
        "stops": {"core_hours": STOP_CORE_HOURS, "megabytes": STOP_BYTES / 1024**2},
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("collect", "report"))
    parser.add_argument("--members", type=Path)
    parser.add_argument("--yard", type=Path)
    parser.add_argument("--measured", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.what == "collect":
        found = collect(args.members, args.yard)
    else:
        found = report(json.loads(args.measured.read_text(encoding="utf-8")))
    text = json.dumps(found, indent=1) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
