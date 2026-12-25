"""Simulate how the M3 aggregation and score behave under noise; write `noise_study.json`.

    python scripts/watch_noise_study.py

Every number here is SYNTHETIC: random series with assumed noise, dropout and motion. The study
compares rules with each other. It says nothing about any real slope, and its rates are not
performance figures.

It was used to choose `LEVEL_EPOCHS`, `MIN_VELOCITY_SAMPLES` and the restart of a series whose
pixels are replaced, and to reject a guard on the pixel count, before any v2 backtest existed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np

from serac.models.watch import anomaly
from serac.models.watch.aggregate import (
    LEVEL_EPOCHS,
    MIN_PIXELS_PER_UNIT,
    level_referenced_median,
)
from serac.models.watch.anomaly import (
    SAMPLE_WINDOW_DAYS,
    TRAILING_WINDOW_DAYS,
    InsufficientReason,
    Tier,
    UnitScore,
    UnitSeries,
    UnitState,
    score_step,
    trailing_slope,
    unit_state,
    walk_forward,
)

N_EPOCHS, N_PIXELS = 170, 40
T_DAYS = np.arange(N_EPOCHS) * 12.0
YEARS = T_DAYS / 365.25
PIXEL_NOISE_MM = 3.0
ONSET_YEAR = 3.0
STEPS = [float(s) for s in np.arange(760.0, 2000.0, 30.4)]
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
    t_days = np.arange(len(values)) * 12.0
    return level_referenced_median(values, member, t_days, level_epochs=epochs).los_mm


ADOPTED = f"level_{LEVEL_EPOCHS}_epochs_adopted"
RULES: dict[str, Rule] = {
    "plain_median": plain_median,
    "chained_median": chained_median,
    "level_5_epochs": partial(_level, epochs=5),
    ADOPTED: partial(_level, epochs=LEVEL_EPOCHS),
    "level_30_epochs": partial(_level, epochs=30),
    "level_all_epochs": partial(_level, epochs=N_EPOCHS),
}


def winter_dropout(
    rng: np.random.Generator,
    pixels: np.ndarray,
    *,
    share: float = 0.6,
    epochs: tuple[int, int] = (3, 10),
) -> np.ndarray:
    """Each winter `share` of `pixels` drop out, each for its own number of `epochs`."""
    member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
    for year in range(N_EPOCHS // 30 + 1):
        for pixel in pixels[rng.random(pixels.size) < share]:
            start = year * 30 + 6 + int(rng.integers(0, 8))
            member[start : start + int(rng.integers(epochs[0], epochs[1] + 1)), pixel] = False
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
    out: dict[str, Any] = {}
    for level_sd in (0.0, 10.0, 30.0):
        for rule in ("plain_median", "chained_median", ADOPTED):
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
                for step in walk_forward(units, STEPS):
                    for score in step.values():
                        if score.reason is None:
                            hits[int(score.unit_id) < n_dropout].append(score.tier is Tier.watch)
            out[f"levels sd {level_sd:.0f} mm, {rule}"] = {
                "watch_rate_dropout_units": round(float(np.mean(hits[True])), 4),
                "watch_rate_steady_units": round(float(np.mean(hits[False])), 4),
            }
    return out


def _noise_near_dropout(rng: np.random.Generator, values: np.ndarray, m: np.ndarray) -> np.ndarray:
    near = np.zeros_like(m)
    for k in (1, 2, 3):
        near[k:] |= ~m[:-k]
        near[:-k] |= ~m[k:]
    return values + np.where(near & m, rng.normal(0.0, 5.0, values.shape), 0.0)


def _shift_on_return(rng: np.random.Generator, values: np.ndarray, m: np.ndarray) -> np.ndarray:
    returns = np.zeros(m.shape)
    returns[1:] = (m[1:] & ~m[:-1]) * rng.normal(0.0, 5.0, m[1:].shape)
    return values + np.cumsum(returns, axis=0)


def _own_season(rng: np.random.Generator, values: np.ndarray, _: np.ndarray) -> np.ndarray:
    return values + np.outer(np.sin(2.0 * np.pi * YEARS), rng.uniform(0.0, 20.0, N_PIXELS))


def _blackout(_: np.random.Generator) -> np.ndarray:
    """Every pixel is lost together for five months each winter."""
    out = np.zeros((N_EPOCHS, N_PIXELS), dtype=bool)
    for start in range(12, N_EPOCHS, 30):
        out[start : start + 18] = True
    return out


WINTERS: dict[str, dict[str, Any]] = {
    "60 % of pixels out, 1 to 4 months": {},
    "90 % out, 3 to 6 months": {"share": 0.9, "epochs": (9, 15)},
    "all out, 2 to 6 months, staggered": {"share": 1.0, "epochs": (6, 15)},
    "all out together, 5 months": {"member": _blackout},
    "60 % out, 5 mm extra noise within 3 epochs of a dropout": {"extra": _noise_near_dropout},
    "60 % out, each returning pixel shifted by sd 5 mm": {"extra": _shift_on_return},
    "60 % out, seasonal cycle of 0 to 20 mm per pixel": {"extra": _own_season},
}
PIXEL_COUNT_GUARDS = (0.5, 0.67)


def _winter(rng: np.random.Generator, spec: dict[str, Any]) -> np.ndarray:
    if "member" in spec:
        return np.asarray(spec["member"](rng))
    kwargs = {k: v for k, v in spec.items() if k != "extra"}
    return winter_dropout(rng, np.arange(N_PIXELS), **kwargs)


def walk_with_guard(
    units: dict[str, UnitSeries], counts: dict[str, np.ndarray], share: float
) -> list[dict[str, UnitScore]]:
    """The walk-forward, but a unit has no score while its mean pixel count in the trailing
    window is below `share` of its two-year median. Considered for v2 and not adopted."""
    history: dict[str, list[UnitState]] = {u: [] for u in units}
    out = []
    for end in STEPS:
        states = {u: unit_state(s, end) for u, s in units.items()}
        for u, state in states.items():
            n, t = counts[u], units[u].t_days
            window = n[(t > end - TRAILING_WINDOW_DAYS) & (t <= end)]
            usual = n[(t > end - SAMPLE_WINDOW_DAYS) & (t <= end) & (n > 0)]
            if state.reason is None and window.mean() < share * np.median(usual):
                states[u] = replace(
                    state,
                    velocity=None,
                    acceleration=None,
                    reason=InsufficientReason.too_few_samples,
                )
        out.append(score_step(states, history))
        for u, state in states.items():
            history[u].append(state)
    return out


def _watch_rates(scored: list[dict[str, UnitScore]], n_dropout: int) -> dict[str, list[bool]]:
    out: dict[str, list[bool]] = {"dropout": [], "steady": [], "dropout_scored": []}
    for step in scored:
        for score in step.values():
            affected = int(score.unit_id) < n_dropout
            if affected:
                out["dropout_scored"].append(score.reason is None)
            if score.reason is None:
                out["dropout" if affected else "steady"].append(score.tier is Tier.watch)
    return out


def heavier_winter_table(
    n_seeds: int = 8, n_units: int = 200, n_dropout: int = 30
) -> dict[str, dict[str, Any]]:
    """False alarms on static ground as the winters get worse, pixel levels sd 10 mm."""
    guarded = [f"{ADOPTED}, guard at {share}" for share in PIXEL_COUNT_GUARDS]
    out: dict[str, dict[str, Any]] = {}
    for name, spec in WINTERS.items():
        hits: dict[str, dict[str, list[bool]]] = {
            v: {"dropout": [], "steady": [], "dropout_scored": []}
            for v in ("plain_median", ADOPTED, *guarded)
        }
        for seed in range(100, 100 + n_seeds):
            rng = np.random.default_rng(seed)
            units: dict[str, dict[str, UnitSeries]] = {"plain_median": {}, ADOPTED: {}}
            counts = {}
            for i in range(n_units):
                values = rng.normal(0.0, PIXEL_NOISE_MM, (N_EPOCHS, N_PIXELS))
                values += rng.normal(0.0, 10.0, N_PIXELS)
                member = np.ones(values.shape, dtype=bool)
                if i < n_dropout:
                    member = _winter(rng, spec)
                    if "extra" in spec:
                        values = spec["extra"](rng, values, member)
                sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
                levelled = level_referenced_median(values, member, T_DAYS)
                counts[str(i)] = levelled.n_pixels
                for rule, series in (
                    ("plain_median", plain_median(values, member)),
                    (ADOPTED, levelled.los_mm),
                ):
                    units[rule][str(i)] = UnitSeries(
                        str(i), T_DAYS, series, np.full(N_EPOCHS, 0.6), sensitivity
                    )
            runs = {rule: walk_forward(u, STEPS) for rule, u in units.items()}
            for label, share in zip(guarded, PIXEL_COUNT_GUARDS, strict=True):
                runs[label] = walk_with_guard(units[ADOPTED], counts, share)
            for label, scored in runs.items():
                for key, found in _watch_rates(scored, n_dropout).items():
                    hits[label][key] += found
        out[name] = {
            label: {
                "watch_rate_dropout_units": round(float(np.mean(h["dropout"])), 4),
                "watch_rate_steady_units": round(float(np.mean(h["steady"])), 4),
                "share_of_dropout_unit_steps_scored": round(float(np.mean(h["dropout_scored"])), 3),
            }
            for label, h in hits.items()
        }
    return out


def velocity_epochs_table(n_seeds: int = 5) -> list[dict[str, Any]]:
    """What asking for more epochs behind a trailing velocity buys and costs.

    Of 200 units, 30 are static and 20 start to move at 20 or 40 mm/yr downslope on day 1200; those
    50 have the winter named. The other 150 are static and steady.
    """
    out = []
    for name in ("all out together, 5 months", "all out, 2 to 6 months, staggered"):
        archives = []
        for seed in range(300, 300 + n_seeds):
            rng = np.random.default_rng(seed)
            units = {}
            for i in range(200):
                values = rng.normal(0.0, PIXEL_NOISE_MM, (N_EPOCHS, N_PIXELS))
                values += rng.normal(0.0, 10.0, N_PIXELS)
                member = _winter(rng, WINTERS[name]) if i < 50 else np.ones(values.shape, bool)
                sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
                if 30 <= i < 50:
                    rate = 40.0 if i < 40 else 20.0
                    moved = np.clip(T_DAYS - 1200.0, 0.0, None) / 365.25 * rate * sensitivity
                    values += moved[:, None]
                levelled = level_referenced_median(values, member, T_DAYS)
                units[str(i)] = UnitSeries(
                    str(i),
                    T_DAYS,
                    levelled.los_mm,
                    np.full(N_EPOCHS, 0.6),
                    sensitivity,
                    segment=levelled.segment,
                )
            archives.append(units)
        for minimum in (3, 6, 8, 10, 12):
            static: list[UnitScore] = []
            first: dict[float, list[float | None]] = {40.0: [], 20.0: []}
            with mock.patch.object(anomaly, "MIN_VELOCITY_SAMPLES", minimum):
                runs = [walk_forward(units, STEPS) for units in archives]
            for scored in runs:
                static += [step[str(i)] for step in scored for i in range(30)]
                for i in range(30, 50):
                    at_watch = [
                        end - 1200.0
                        for end, step in zip(STEPS, scored, strict=True)
                        if end > 1200.0 and step[str(i)].tier is Tier.watch
                    ]
                    first[40.0 if i < 40 else 20.0].append(at_watch[0] if at_watch else None)
            rows = [s.tier is Tier.watch for s in static if s.reason is None]
            row: dict[str, Any] = {
                "winter": name,
                "epochs_required": minimum,
                "watch_rate_static_units": round(float(np.mean(rows)), 4),
                "watch_steps_per_static_unit": round(sum(rows) / (30 * n_seeds), 2),
                "share_of_static_unit_steps_scored": round(len(rows) / len(static), 3),
            }
            for rate, days in first.items():
                reached = [d for d in days if d is not None]
                row[f"share_reaching_watch_at_{rate:.0f}_mm_yr"] = len(reached) / len(days)
                row[f"median_days_to_watch_at_{rate:.0f}_mm_yr"] = (
                    round(float(np.median(reached))) if reached else None
                )
            out.append(row)
    return out


def partial_motion_table(n_seeds: int = 40) -> list[dict[str, float]]:
    """Trailing velocity at the end of the record when only part of a unit moves; no dropout."""
    out = []
    member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
    for rate in (20.0, 40.0, 80.0):
        for share in (0.45, 0.55, 0.75, 1.0):
            found: dict[str, list[float]] = {"plain_median": [], ADOPTED: []}
            for seed in range(n_seeds):
                rng = np.random.default_rng(seed)
                moving = np.arange(N_PIXELS) < share * N_PIXELS
                values = rng.normal(0.0, PIXEL_NOISE_MM, member.shape)
                values += rng.normal(0.0, 10.0, N_PIXELS)
                values += np.outer(np.clip(YEARS - ONSET_YEAR, 0.0, None), rate * moving)
                for rule, velocities in found.items():
                    velocity = trailing_slope(
                        T_DAYS, RULES[rule](values, member), end=float(T_DAYS[-1])
                    )
                    assert velocity is not None
                    velocities.append(velocity)
            out.append(
                {"rate_mm_yr": rate, "share_moving": share}
                | {f"{rule}_mm_yr": round(float(np.mean(v)), 1) for rule, v in found.items()}
            )
    return out


def drift_table(n_seeds: int = 150) -> list[dict[str, float]]:
    """How far the level of static ground wanders over the record, with no dropout at all."""
    out = []
    for n_epochs in (40, 80, 160, 320, 640):
        t_days = np.arange(n_epochs) * 12.0
        row: dict[str, float] = {"epochs": n_epochs, "years": round(n_epochs * 12.0 / 365.25, 1)}
        for rule in ("plain_median", ADOPTED):
            drift, velocity = [], []
            for seed in range(n_seeds):
                values = np.random.default_rng(seed).normal(
                    0.0, PIXEL_NOISE_MM, (n_epochs, N_PIXELS)
                )
                series = RULES[rule](values, np.ones(values.shape, dtype=bool))
                drift.append(series[-5:].mean() - series[:5].mean())
                velocity.append(trailing_slope(t_days, series, end=float(t_days[-1])))
            row[f"{rule}_level_change_sd_mm"] = round(float(np.std(drift)), 2)
            row[f"{rule}_velocity_sd_mm_yr"] = round(float(np.std(velocity)), 2)
        out.append(row)
    return out


def _summers(core: int, p_core: float, p_other: float) -> Callable[..., np.ndarray]:
    """Snow every winter. A pixel is coherent for a whole summer or not at all."""

    def member(rng: np.random.Generator) -> np.ndarray:
        out = np.zeros((N_EPOCHS, N_PIXELS), dtype=bool)
        for start in range(12, N_EPOCHS, 30):
            chance = np.where(np.arange(N_PIXELS) < core, p_core, p_other)
            out[start : start + 18, rng.random(N_PIXELS) < chance] = True
        return out

    return member


def _replaced_once(_: np.random.Generator) -> np.ndarray:
    out = np.zeros((N_EPOCHS, N_PIXELS), dtype=bool)
    out[:60, :6] = True
    out[80:, 2:4] = True
    out[80:, 6:] = True
    return out


def _stray_winter_pixels(rng: np.random.Generator) -> np.ndarray:
    out = np.zeros((N_EPOCHS, N_PIXELS), dtype=bool)
    for start in range(0, N_EPOCHS, 30):
        out[start + 12 : start + 30, :30] = True
        if rng.random() < 0.5:
            first = start + int(rng.integers(2, 9))
            out[first : first + 3, 30 + rng.permutation(10)[:6]] = True
    return out


TURNOVER: dict[str, Callable[..., np.ndarray]] = {
    "summers only, 4 pixels at 90 % a year, 36 at 15 %": _summers(4, 0.9, 0.15),
    "summers only, 6 pixels at 90 % a year, 34 at 15 %": _summers(6, 0.9, 0.15),
    "summers only, 8 pixels at 90 % a year, 32 at 30 %": _summers(8, 0.9, 0.3),
    "summers only, 40 pixels at 30 % a year": _summers(0, 0.0, 0.3),
    "6 pixels replaced once by 36, of which 2 the same": _replaced_once,
    "30 pixels every summer, 6 others for a month in half the winters": _stray_winter_pixels,
}


def _coverage(histories: list[list[UnitScore]], possible: int) -> dict[str, float | None]:
    steps = [s for history in histories for s in history]
    scored = [s for s in steps if s.reason is None]
    never = [all(s.reason is not None for s in history) for history in histories]
    changed = [s.reason is InsufficientReason.pixel_set_changed for s in steps]
    watch = [s.tier is Tier.watch for s in scored]
    return {
        "share_scored": round(len(scored) / possible, 3),
        "share_of_units_never_scored": round(float(np.mean(never)), 3),
        "share_of_steps_pixel_set_changed": round(float(np.mean(changed)), 3),
        "watch_rate": round(float(np.mean(watch)), 4) if watch else None,
    }


def turnover_table(n_seeds: int = 5, n_steady: int = 160, n_changing: int = 40) -> dict[str, Any]:
    """What a changing set of coherent pixels costs, on static ground, with and without a restart.

    `share_scored` is over the steps of the affected units that the plain median can score.
    """
    out: dict[str, Any] = {}
    for name, make in TURNOVER.items():
        kept: dict[str, list[list[UnitScore]]] = {"no_restart": [], "adopted": [], "plain": []}
        for seed in range(n_seeds):
            rng = np.random.default_rng(seed)
            units: dict[str, dict[str, UnitSeries]] = {rule: {} for rule in kept}
            for i in range(n_steady + n_changing):
                values = rng.normal(0.0, PIXEL_NOISE_MM, (N_EPOCHS, N_PIXELS))
                values += rng.normal(0.0, 10.0, N_PIXELS)
                member = make(rng) if i < n_changing else np.ones(values.shape, dtype=bool)
                sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
                enough = member.sum(axis=1) >= MIN_PIXELS_PER_UNIT
                adopted = level_referenced_median(values, member, T_DAYS)
                # With no time passing between epochs the restart never comes due.
                stuck = level_referenced_median(values, member, np.zeros(N_EPOCHS))
                for rule, series, segment in (
                    ("no_restart", stuck.los_mm, stuck.segment),
                    ("adopted", adopted.los_mm, adopted.segment),
                    ("plain", plain_median(values, member), np.zeros(N_EPOCHS, dtype=np.int32)),
                ):
                    units[rule][str(i)] = UnitSeries(
                        str(i),
                        T_DAYS,
                        series,
                        np.full(N_EPOCHS, 0.6),
                        sensitivity,
                        segment=segment,
                        enough_pixels=enough,
                    )
            for rule, series_by_unit in units.items():
                scored = walk_forward(series_by_unit, STEPS)
                kept[rule] += [[step[str(i)] for step in scored] for i in range(n_changing)]
        possible = sum(s.reason is None for unit in kept["plain"] for s in unit)
        out[name] = {rule: _coverage(histories, possible) for rule, histories in kept.items()}
    return out


def missed_detection_table(n_units: int = 300, n_moving: int = 20) -> list[dict[str, float]]:
    """Share of units given a downslope rate change that ever reach a tier, as noise shared by
    every unit along the line of sight grows."""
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
            scored = walk_forward(units, STEPS)
            late = [r for end, r in zip(STEPS, scored, strict=True) if end > 1200.0]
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
            "dropout": (
                "60 % of the affected pixels, each winter, for 1 to 4 months, unless a table says "
                "otherwise"
            ),
        },
        "trailing_velocity_mm_yr": velocity_table(),
        "false_alarms_on_static_ground": false_alarm_table(),
        "false_alarms_on_static_ground_by_winter": heavier_winter_table(),
        "epochs_behind_a_velocity": velocity_epochs_table(),
        "velocity_when_part_of_a_unit_moves": partial_motion_table(),
        "level_drift_without_dropout": drift_table(),
        "changing_pixel_sets": turnover_table(),
        "missed_detections_under_shared_los_noise": missed_detection_table(),
    }
    out = Path(__file__).resolve().parents[1] / "reports/watch/v2/noise_study.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
