"""Simulate how the M3 aggregation and score behave under noise; write `noise_study.json`.

    python scripts/watch_noise_study.py

Every number here is SYNTHETIC: random series with assumed noise, dropout and motion. The study
compares rules with each other. It says nothing about any real slope, and its rates are not
performance figures.

It was used to choose `LEVEL_EPOCHS` before any v2 backtest existed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.watch.aggregate import (
    LEVEL_EPOCHS,
    MIN_PIXELS_PER_UNIT,
    level_referenced_median,
)
from serac.models.watch.anomaly import Tier, UnitSeries, trailing_slope, walk_forward

N_EPOCHS, N_PIXELS = 170, 40
T_DAYS = np.arange(N_EPOCHS) * 12.0
YEARS = T_DAYS / 365.25
PIXEL_NOISE_MM = 3.0
ONSET_YEAR = 3.0
Rule = Callable[[np.ndarray, np.ndarray], np.ndarray]


def plain_median(values: np.ndarray, member: np.ndarray) -> np.ndarray:
    return np.array(
        [
            np.median(v[m]) if m.sum() >= MIN_PIXELS_PER_UNIT else np.nan
            for v, m in zip(values, member, strict=True)
        ]
    )


def chained_median(values: np.ndarray, member: np.ndarray) -> np.ndarray:
    """The rule this branch first proposed: link each epoch to the last one through the pixels
    that contribute now."""
    out = np.full(len(values), np.nan)
    last: int | None = None
    for k, now in enumerate(member):
        if now.sum() < MIN_PIXELS_PER_UNIT:
            continue
        step = 0.0 if last is None else out[last] - np.median(values[last, now])
        out[k] = np.median(values[k, now]) + step
        last = k
    return out


def _level(values: np.ndarray, member: np.ndarray, epochs: int) -> np.ndarray:
    return level_referenced_median(values, member, level_epochs=epochs)[0]


RULES: dict[str, Rule] = {
    "plain_median": plain_median,
    "chained_median": chained_median,
    "level_5_epochs": partial(_level, epochs=5),
    f"level_{LEVEL_EPOCHS}_epochs_adopted": partial(_level, epochs=LEVEL_EPOCHS),
    "level_30_epochs": partial(_level, epochs=30),
    "level_all_epochs": partial(_level, epochs=N_EPOCHS),
}


def winter_dropout(rng: np.random.Generator, pixels: np.ndarray) -> np.ndarray:
    """Each winter 60 % of `pixels` drop out for one to four months."""
    member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
    for year in range(N_EPOCHS // 30 + 1):
        for pixel in pixels[rng.random(pixels.size) < 0.6]:
            start = year * 30 + 6 + int(rng.integers(0, 8))
            member[start : start + int(rng.integers(3, 11)), pixel] = False
    return member


SCENARIOS: dict[str, dict[str, Any]] = {
    "static, no dropout": {"drop": "none"},
    "static, winter dropout, equal levels": {"level_sd": 0.0},
    "static, winter dropout, levels sd 10 mm": {},
    "static, winter dropout, levels sd 30 mm": {"level_sd": 30.0},
    "pixel rates sd 10 mm/yr, random dropout": {"rate_sd": 10.0},
    "pixel rates sd 10 mm/yr, faster half drops": {"rate_sd": 10.0, "drop": "fast"},
    "all pixels start moving at 80 mm/yr": {"moving": 1.0},
    "75 % of pixels start moving at 80 mm/yr": {"moving": 0.75},
    "60 % start moving at 80 mm/yr, only they drop": {"moving": 0.6, "drop": "moving"},
}


def velocity_table(n_seeds: int = 60) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, spec in SCENARIOS.items():
        found: dict[str, list[float]] = {rule: [] for rule in RULES}
        for seed in range(n_seeds):
            rng = np.random.default_rng(seed)
            rates = rng.normal(0.0, spec.get("rate_sd", 0.0), N_PIXELS)
            moving = np.arange(N_PIXELS) < spec.get("moving", 0.0) * N_PIXELS
            values = (
                rng.normal(0.0, PIXEL_NOISE_MM, (N_EPOCHS, N_PIXELS))
                + rng.normal(0.0, spec.get("level_sd", 10.0), N_PIXELS)
                + np.outer(YEARS, rates)
                + np.outer(np.clip(YEARS - ONSET_YEAR, 0.0, None), 80.0 * moving)
            )
            pixels = {
                "all": np.arange(N_PIXELS),
                "none": np.arange(0),
                "fast": np.argsort(rates)[N_PIXELS // 2 :],
                "moving": np.flatnonzero(moving),
            }[spec.get("drop", "all")]
            member = winter_dropout(rng, pixels)
            for rule, function in RULES.items():
                series = function(values, member)
                for end in T_DAYS[[-1, -9, -17, -25]]:
                    velocity = trailing_slope(T_DAYS, series, end=float(end))
                    if velocity is not None:
                        found[rule].append(velocity)
        out[name] = {
            rule: {"mean": round(float(np.mean(v)), 1), "sd": round(float(np.std(v)), 1)}
            for rule, v in found.items()
        }
    return out


def false_alarm_table(n_seeds: int = 4, n_units: int = 200, n_dropout: int = 30) -> dict[str, Any]:
    """Watch rate per unit-step on static ground, for units with and without winter dropout."""
    steps = [float(s) for s in np.arange(760.0, 2000.0, 30.4)]
    out: dict[str, Any] = {}
    for level_sd in (0.0, 10.0, 30.0):
        for rule in ("plain_median", "chained_median", f"level_{LEVEL_EPOCHS}_epochs_adopted"):
            hits: dict[bool, list[bool]] = {True: [], False: []}
            for seed in range(n_seeds):
                rng = np.random.default_rng(seed)
                units = {}
                for i in range(n_units):
                    values = rng.normal(0.0, PIXEL_NOISE_MM, (N_EPOCHS, N_PIXELS))
                    values += rng.normal(0.0, level_sd, N_PIXELS)
                    pixels = np.arange(N_PIXELS if i < n_dropout else 0)
                    series = RULES[rule](values, winter_dropout(rng, pixels))
                    sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
                    units[str(i)] = UnitSeries(
                        str(i), T_DAYS, series, np.full(N_EPOCHS, 0.6), sensitivity
                    )
                for step in walk_forward(units, steps):
                    for score in step.values():
                        if score.reason is None:
                            hits[int(score.unit_id) < n_dropout].append(score.tier is Tier.watch)
            out[f"levels sd {level_sd:.0f} mm, {rule}"] = {
                "watch_rate_dropout_units": round(float(np.mean(hits[True])), 4),
                "watch_rate_steady_units": round(float(np.mean(hits[False])), 4),
            }
    return out


def missed_detection_table(n_units: int = 300, n_moving: int = 20) -> list[dict[str, float]]:
    """Share of units given a downslope rate change that ever reach a tier, as noise shared by
    every unit along the line of sight grows."""
    steps = [float(s) for s in np.arange(760.0, 2000.0, 30.4)]
    rng = np.random.default_rng(7)
    sensitivity = np.concatenate(
        [rng.uniform(0.30, 0.98, 2 * n_units // 3), -rng.uniform(0.30, 0.98, n_units // 3)]
    )
    targets = np.random.default_rng(5).choice(n_units, n_moving, replace=False)
    out = []
    for rate in (20.0, 40.0, 80.0):
        for shared_mm in (0.0, 2.0, 5.0, 10.0):
            shared = np.random.default_rng(99).normal(0.0, 1.0, N_EPOCHS) * shared_mm
            noise = np.random.default_rng(0)
            units = {}
            for i, s in enumerate(sensitivity):
                downslope = noise.normal(0.0, 3.0) * YEARS
                if i in targets:
                    downslope = downslope + np.clip(T_DAYS - 1200.0, 0.0, None) / 365.25 * rate
                los = downslope * s + noise.normal(0.0, 0.5, N_EPOCHS) + shared
                units[str(i)] = UnitSeries(str(i), T_DAYS, los, np.full(N_EPOCHS, 0.7), float(s))
            scored = walk_forward(units, steps)
            late = [r for end, r in zip(steps, scored, strict=True) if end > 1200.0]
            tiers = [{step[str(i)].tier for step in late} for i in targets]
            out.append(
                {
                    "rate_change_mm_yr": rate,
                    "shared_los_noise_mm": shared_mm,
                    "share_reaching_watch": float(np.mean([Tier.watch in t for t in tiers])),
                    "share_reaching_elevated": float(
                        np.mean([bool(t & {Tier.watch, Tier.elevated}) for t in tiers])
                    ),
                }
            )
    return out


def main() -> None:
    payload = {
        "title": "Simulated noise behaviour of the M3 aggregation and score",
        "provenance": "synthetic",
        "notes": (
            "Random series with assumed noise. The study compares rules with each other; it "
            "describes no real slope and gives no performance figure."
        ),
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "generated_by": "scripts/watch_noise_study.py",
        "assumptions": {
            "pixels_per_unit": N_PIXELS,
            "epochs": N_EPOCHS,
            "revisit_days": 12,
            "pixel_noise_mm": PIXEL_NOISE_MM,
            "dropout": "60 % of the affected pixels, each winter, for 1 to 4 months",
        },
        "trailing_velocity_mm_yr": velocity_table(),
        "false_alarms_on_static_ground": false_alarm_table(),
        "missed_detections_under_shared_los_noise": missed_detection_table(),
    }
    out = Path(__file__).resolve().parents[1] / "reports/watch/v2/noise_study.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
