"""Numbers behind docs/VOLUME_OPTIONS.md: what a release volume known within a factor is worth.

Arithmetic only. It runs no solver, reads no waveform and no held-out record. It re-reads the stored
runs of `reports/runout_range/results.jsonl` (solver v0.2.0 with the corrected flux, SUPERSEDED) and
works out how strongly volume moves an arrival. It writes ratios only: no arrival time and no reach.

    uv run python scripts/volume_options_study.py [--events Events.csv]

`Events.csv` is the event list of doi:10.5066/P13FCYQO (CC0). Without it that part is `null`.
Only group figures of it are written. Writes reports/volume_options/study.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.design_v2 import BLOCKS, PRIORS
from serac.models.runout.ensemble_forecast import MIN_WINDOW_MEMBERS

RUNS = Path("reports/runout_range/results.jsonl")
OUT = Path("reports/volume_options/study.json")
FACTORS = (1.3, math.sqrt(2), 1.5, 2.0, 3.0, 4.0, 5.0, 10.0)
ERRORS_LOG10 = (0.1, 0.15, 0.2, 0.3, 0.4, 0.5)
COLLINS_R2 = 0.79
"""From the abstract of doi:10.1785/0220260018."""
SEED = 20261231


def window_share(factor: float, span: float) -> float:
    """Mean share of a log-uniform range of factor `span` that `[v / factor, v * factor]` keeps."""
    a = min(math.log(factor) / math.log(span), 1.0)
    return 2 * a - a * a


def posterior_share(sd_log10: float, span: float, draws: int = 8000) -> float:
    """Mean 90 % interval after one unbiased log-normal estimate, over the 90 % of the prior."""
    rng = np.random.default_rng(SEED)
    length = math.log10(span)
    grid = np.linspace(0.0, length, 1200)
    seen = rng.uniform(0, length, draws) + rng.normal(0, sd_log10, draws)
    mass = np.cumsum(np.exp(-0.5 * ((grid[None] - seen[:, None]) / sd_log10) ** 2), axis=1)
    mass /= mass[:, -1:]
    low = grid[(mass < 0.05).sum(axis=1)]
    high = grid[np.minimum((mass < 0.95).sum(axis=1), len(grid) - 1)]
    return float((high - low).mean() / (0.9 * length))


def binomial_at_least(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def arrival_widths(
    rows: list[dict[str, Any]], transect: str, span: float
) -> dict[str, float] | None:
    """Log spread of arrival with volume in a centred window, over the spread with the whole range.

    One straight line of log arrival on log volume. What is left over is taken as independent of it.
    `None` where fewer than 15 runs arrive. The counts are not written: they would tell a reach.
    """
    hit = [r for r in rows if r["arrival_min"][transect] is not None]
    if len(hit) < 15:
        return None
    y = np.log([r["arrival_min"][transect] for r in hit])
    v = np.log([r["parameters"]["release_volume_m3"] for r in hit])
    slope, level = np.polyfit(v, y, 1)
    rest = float(np.std(y - slope * v - level, ddof=2))

    def spread(width: float) -> float:
        return math.hypot(slope * width / math.sqrt(12), rest)

    whole = spread(math.log(span))
    ratio = {f"{f:.3g}": round(spread(2 * math.log(f)) / whole, 2) for f in (2**0.5, 2.0, 3.0)}
    return {"volume_known_exactly": round(rest / whole, 2), **ratio}


def events_summary(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.DictReader(text.splitlines()))
    main = [r for r in rows if "main" in r["Regression"]]
    logs = [math.log10(float(r["Volume"])) for r in main]
    sd = statistics.stdev(logs)
    rmse = sd * math.sqrt(1 - COLLINS_R2)
    within = 2 * statistics.NormalDist().cdf(math.log10(2) / rmse) - 1
    return {
        "events": len(rows),
        "main_regression": len(main),
        "main_at_least_10_million_m3": sum(x >= 7 for x in logs),
        "main_above_100_million_m3": sum(x > 8 for x in logs),
        "largest_million_m3": round(10 ** max(logs) / 1e6, 1),
        "sd_log10_volume": round(sd, 3),
        "error_sd_log10_from_r2": round(rmse, 3),
        "factor_one_sd": round(10**rmse, 2),
        "factor_90_percent": round(10 ** (1.645 * rmse), 2),
        "share_within_factor_2_if_normal": round(within, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=Path)
    args = parser.parse_args()

    prior = next(p for p in PRIORS if p.name == "release_volume_m3")
    span = prior.high / prior.low
    size = next(b.size for b in BLOCKS if b.name == "library")
    rows = [json.loads(line) for line in RUNS.read_text(encoding="utf-8").splitlines()]
    rows = [r for r in rows if r["flux"] == "corrected"]
    blocks = {
        "low_friction": [r for r in rows if r["block"] in ("A", "X")],
        "high_friction": [r for r in rows if r["block"] == "F"],
    }
    transects = list(rows[0]["arrival_min"])
    study = {
        "what": "Arithmetic for docs/VOLUME_OPTIONS.md. Not a forecast and no measurement.",
        "volume_range_factor": span,
        "window_mean_share_kept": {f"{f:.3g}": round(window_share(f, span), 2) for f in FACTORS},
        "estimate_mean_share_left": {
            str(s): round(posterior_share(s, span), 2) for s in ERRORS_LOG10
        },
        "classes": {
            str(k): {
                "factor_wide": round(span ** (1 / k), 2),
                "expected_members": round(size / k),
                "chance_a_given_class_is_below_the_floor": round(
                    max(0.0, 1 - binomial_at_least(MIN_WINDOW_MEMBERS, size, 1 / k)), 4
                ),
            }
            for k in (3, 4, 5)
        },
        "arrival_spread_ratio": {
            "source": f"{RUNS}, corrected flux of the superseded solver v0.2.0",
            "transects": "not named, sorted by the first number; those with under 15 runs left out",
            **{
                name: sorted(
                    (w for t in transects if (w := arrival_widths(part, t, span))),
                    key=lambda w: w["volume_known_exactly"],
                )
                for name, part in blocks.items()
            },
        },
        "test_17_of_20_within_factor_2_passes": {
            str(p): round(binomial_at_least(17, 20, p), 3) for p in (0.54, 0.7, 0.8, 0.9, 0.95)
        },
        "collins_2026_events": events_summary(args.events) if args.events else None,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
