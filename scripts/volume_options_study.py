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

from serac.models.runout.design_v2 import BLOCKS, PRIORS, regime_shares
from serac.models.runout.ensemble_forecast import MIN_WINDOW_MEMBERS

RUNS = Path("reports/runout_range/results.jsonl")
OUT = Path("reports/volume_options/study.json")
FACTORS = (1.3, math.sqrt(2), 1.5, 2.0, 3.0, 4.0, 5.0, 10.0)
ERRORS_LOG10 = (0.1, 0.15, 0.2, 0.3, 0.31, 0.4, 0.5, 0.51)
COLLINS_R2 = 0.79
"""From the abstract of doi:10.1785/0220260018."""
SEED = 20261231
COLLINS_WITHIN_TEN = 55 / 58
"""The same abstract: volumes predicted within one order of magnitude."""
REGIME_OF = {"low_friction": "A", "high_friction": "B"}
MSW_AND_MASS = (
    *((5.6, 2.5), (5.4, 0.108), (5.3, 0.729), (4.9, 0.044), (4.8, 0.034), (5.0, 0.09)),
    *((5.5, 0.44), (5.4, 0.284), (5.2, 0.108), (5.0, 0.06), (4.9, 0.252), (5.2, 0.134)),
    *((4.9, 0.052), (5.2, 0.13), (4.9, 0.081), (4.9, 0.023), (4.8, 0.011), (4.6, 0.02)),
    *((5.0, 0.078), (5.1, 0.14), (5.4, 0.188), (5.1, 0.086), (5.0, 0.059), (4.8, 0.02)),
)
"""Long-period magnitude and mass (10^12 kg), table S1 of doi:10.1126/science.1232887.
Left out: slides without a magnitude, and Mount Steller, Hunza-Attabad and Mount Meager, which are
validation events of M2."""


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


def pooled_arrivals(
    blocks: dict[str, list[dict[str, Any]]], transect: str, span: float, low: float
) -> dict[str, float] | None:
    """What volume does to an arrival when friction is unknown, as in a real forecast.

    In each block one straight line of log arrival on log volume, plus its own residuals, drawn over
    the design's volume range and pooled by the design's shares of low and high friction. A block
    with under 10 arrivals is left out. Counts and times are not written: they would tell a reach.
    """
    rng = np.random.default_rng(SEED)
    middle, length = math.log(low) + math.log(span) / 2, math.log(span)
    parts: dict[str, tuple[Any, ...]] = {}
    friction = next(p for p in PRIORS if p.name == "mu")
    regimes = regime_shares(friction.low, friction.high)
    for name, rows in blocks.items():
        hit = [r for r in rows if r["arrival_min"][transect] is not None]
        if len(hit) < 10:
            continue
        y = np.log([r["arrival_min"][transect] for r in hit])
        v = np.log([r["parameters"]["release_volume_m3"] for r in hit])
        slope, level = np.polyfit(v, y, 1)
        share = regimes[REGIME_OF[name]] * len(hit) / len(rows)
        parts[name] = (slope, level, y - slope * v - level, share)
    if not parts:
        return None
    total = sum(part[3] for part in parts.values())

    def draw(centre: float, width: float) -> tuple[Any, Any]:
        times, low_friction = [], []
        for name, (slope, level, rest, share) in parts.items():
            n = round(200_000 * share / total)
            v = centre + width * (rng.random(n) - 0.5)
            times.append(slope * v + level + rng.choice(rest, n))
            low_friction.append(np.full(n, name == "low_friction"))
        return np.concatenate(times), np.concatenate(low_friction)

    whole, _ = draw(middle, length)
    bound = np.quantile(whole, 0.05)
    top, top_low = draw(middle + 3 * length / 8, length / 4)
    out = {
        f"spread_left_within_{f:.3g}": float(draw(middle, 2 * math.log(f))[0].std() / whole.std())
        for f in (1.0, math.sqrt(2), 2.0, 3.0)
    }
    out["top_class_earlier_than_whole_range_bound"] = float((top < bound).mean())
    if top_low.any():
        fast = top[top_low]
        out["top_class_low_friction_earlier_than_whole_range_bound"] = float((fast < bound).mean())
        class_bound = np.quantile(top, 0.05)
        out["top_class_low_friction_earlier_than_class_bound"] = float((fast < class_bound).mean())
    return {name: round(value, 2) for name, value in out.items()}


def surface_wave_mass() -> dict[str, Any]:
    """Error of the authors' own law, mass = 0.54 x 10^(2.2 Msw), on their own slides."""
    errors = [math.log10(m / (0.54 * 10 ** (2.2 * msw - 12))) for msw, m in MSW_AND_MASS]
    rms = math.sqrt(statistics.fmean(e * e for e in errors))
    return {
        "slides": len(errors),
        "rms_log10": round(rms, 2),
        "factor_one_sd": round(10**rms, 1),
        "factor_90_percent": round(10 ** (1.645 * rms), 1),
        "share_within_factor_2": round(
            sum(abs(e) <= math.log10(2) for e in errors) / len(errors), 2
        ),
    }


def events_summary(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.DictReader(text.splitlines()))
    main = [r for r in rows if "main" in r["Regression"]]
    logs = [math.log10(float(r["Volume"])) for r in main]
    sd = statistics.stdev(logs)
    rmse = sd * math.sqrt(1 - COLLINS_R2)
    normal = statistics.NormalDist()
    counted = 1 / normal.inv_cdf((1 + COLLINS_WITHIN_TEN) / 2)
    return {
        "events": len(rows),
        "main_regression": len(main),
        "main_at_least_10_million_m3": sum(x >= 7 for x in logs),
        "main_above_100_million_m3": sum(x > 8 for x in logs),
        "largest_million_m3": round(10 ** max(logs) / 1e6, 1),
        "sd_log10_volume": round(sd, 3),
        "error": {
            name: {
                "sd_log10": round(sd_error, 2),
                "factor_one_sd": round(10**sd_error, 1),
                "factor_90_percent": round(10 ** (1.645 * sd_error), 1),
                "share_within_factor_2": round(2 * normal.cdf(math.log10(2) / sd_error) - 1, 2),
            }
            for name, sd_error in (("from_r2", rmse), ("from_55_of_58_within_ten", counted))
        },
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
        "pooled_arrivals": {
            "source": f"{RUNS}, corrected flux of the superseded solver v0.2.0",
            "transects": "not named, sorted by the first number",
            "ratios": sorted(
                (w for x in transects if (w := pooled_arrivals(blocks, x, span, prior.low))),
                key=lambda w: w["spread_left_within_1"],
            ),
        },
        "ekstrom_stark_2013_mass": surface_wave_mass(),
        "test_17_of_20_within_factor_2_passes": {
            str(p): round(binomial_at_least(17, 20, p), 3) for p in (0.44, 0.54, 0.74, 0.8, 0.9)
        },
        "collins_2026_events": events_summary(args.events) if args.events else None,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
