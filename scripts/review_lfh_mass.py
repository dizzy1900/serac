"""Independent review of `study_lfh_mass.py`: other seeds, other kinds of slide, a wrong fall.

    python scripts/review_lfh_mass.py seed taan-fiord-2015  # the study's slides, another seed
    python scripts/review_lfh_mass.py own chamoli-2021      # slides the study did not draw
    python scripts/review_lfh_mass.py summary STUDY_ROWS    # writes reports/m2/mass/review.json

SYNTHETIC slides of known mass, in the study's noise, band, solver and gates. STUDY_ROWS is the
folder of the study's own inversions (`data/interim/lfh_mass`, not in git). Written after the
study's results were known, so it tests them and chooses nothing. It uses no real slide.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import diagnose_lfh_v05 as v05
import numpy as np
import study_lfh_mass as study
from numba import njit
from run_lfh_acceptance import read_rows

from serac.models.lfh.mass import dem_trajectory_estimate, seismic_impulse_estimate

WORK = Path("data/interim/lfh_mass_review")
G = study.G
STEPS = 6000
OTHER_SEED = 77001
OWN = {
    "drag": "steep, then gentle, with a drag that grows as the square of the speed",
    "spread": "the same path; the mass sets off bit by bit, over 0.3 to 0.8 of a block's time",
    "stages": "the same path; two or three failures, one after another",
    "pickup_more": "the same path; the moving mass grows 3 to 8 times",
    "slump": "one slope, friction 0.93 to 0.985 of it: slow, and strongly braked at the end",
    "run_up": "steep, then 0.3 to 0.6 up a far wall",
    "long": "the drag-free path, 150 to 240 s",
}
draw_of_the_study = study.slide_of


@njit
def _go(angle: Any, grown: Any, step: float, friction: float, drag_speed: float) -> Any:
    clock, size, at = np.zeros(STEPS + 1), np.zeros(STEPS + 1), np.zeros(STEPS + 1)
    at[0] = angle[0]
    squared = t = down = along = 0.0
    k = 1
    for i in range(STEPS):
        a = G * (math.sin(angle[i]) - friction * math.cos(angle[i]))
        if drag_speed > 0:  # the drag is 0.2 g at this speed
            a -= G * 0.2 * squared / grown[i] ** 2 / drag_speed**2
        new = squared + 2 * grown[i] ** 2 * a * step  # what is picked up was at rest
        if new <= 0:
            break
        t += step / max(0.5 * (math.sqrt(squared) + math.sqrt(new)) / grown[i], 1e-3)
        squared = new
        down += math.sin(angle[i]) * step
        along += math.cos(angle[i]) * step
        clock[k], size[k], at[k] = t, math.sqrt(squared), angle[i]
        k += 1
    return clock[:k], size[:k], at[:k], down, along


def _try(kind: str, level_n: float, rng: np.random.Generator) -> Any:
    u = rng.uniform
    if kind == "slump":
        first = float(u(0.2, 0.6))
        after, at = first, 0.5
    elif kind == "run_up":
        first, after, at = float(u(0.5, 1.0)), -float(u(0.3, 0.6)), float(u(0.5, 0.8))
    else:
        first, after, at = float(u(0.5, 1.0)), float(u(0.05, 0.25)), float(u(0.1, 0.5))
    way = study._log_uniform(rng, 800, 12000)
    friction, drag_speed = float(u(0.08, 0.35)), 0.0
    x = (np.arange(STEPS) + 0.5) / STEPS
    grown = np.ones(STEPS)
    if kind == "drag":
        drag_speed = float(u(25, 60))
    elif kind == "slump":
        friction = first * float(u(0.93, 0.985))
    elif kind == "pickup_more":
        grown = 1 + (study._log_uniform(rng, 3, 8) - 1) * np.clip((x - 0.15) / 0.4, 0, 1)
    angle = np.arctan(first + (after - first) * study._step(x, at, 0.05))
    clock, size, slope, fall, length = _go(angle, grown, way / STEPS, friction, drag_speed)
    if kind == "slump":  # a last brake over a fifth of the way
        k = int(0.8 * size.size)
        size[k:] = size[k] * np.sqrt(np.linspace(1, 0, size.size - k))
        pace = np.maximum(0.5 * (size[1:] + size[:-1]), 1e-3)
        clock = np.concatenate([[0.0], np.cumsum(way / STEPS / pace)])
    elif size[-1] > 0.25 * size.max():
        return None  # it did not stop on its path
    if clock[-1] < 20 or fall <= 50:
        return None
    parts = [(1.0, 0.0)]
    if kind == "spread":
        last = float(u(0.3, 0.8)) * clock[-1]
        parts = [(1 / 25, last * k / 24) for k in range(25)]
    elif kind == "stages":
        n = int(rng.integers(2, 4))
        shares = rng.dirichlet(np.ones(n) * 3)
        starts = np.concatenate([[0.0], np.cumsum(u(0.4, 1.0, n - 1))]) * clock[-1]
        parts = [(float(s), float(d)) for s, d in zip(shares, starts, strict=True)]
    lasts = max(d for _, d in parts) + float(clock[-1])
    low, high = (150.0, 240.0) if kind == "long" else (60.0, 150.0)
    moving = np.concatenate([[1.0], grown])[: size.size]
    fastest = float((size / moving).max())
    if not low <= lasts <= high or fastest > 100:
        return None
    heading = math.radians(float(u(0, 360)))
    second = np.arange(study.CONFIG.n_source_samples) - study.CONFIG.source_lead_s
    second = second - float(u(-30, 0 if kind == "long" else 30))
    momentum = np.zeros((3, second.size))
    for share, delay in parts:
        q = share * np.interp(second, clock + delay, size, left=0, right=0)
        a = np.interp(second, clock + delay, slope)
        level = q * np.cos(a)
        momentum += np.vstack(
            [-q * np.sin(a), level * math.cos(heading), level * math.sin(heading)]
        )
    force = -np.diff(momentum, axis=1, prepend=0.0)
    smooth = np.vstack([np.convolve(f, np.ones(20) / 20.0, mode="same") for f in force])
    mass = level_n / v05.peak(smooth)
    truth = {
        "released_kg": mass,
        "length_m": length,
        "fall_m": fall,
        "duration_s": lasts,
        "top_speed_m_s": fastest,
        "peak_n": mass * v05.peak(force),
        "told_length_m": length * study._log_uniform(rng, 1.0, 2.5),
        "told_fall_m": fall * study._log_uniform(rng, 1.0, 2.0),
        "told_duration_s": lasts * study._log_uniform(rng, 0.8, 1.25),
        "wrong_length_by": study._log_uniform(rng, 0.5, 2.0),
        "wrong_fall_by": study._log_uniform(rng, 0.5, 2.0),
    }
    return mass * force, truth


def own_slide(event: str, window: int, kind: str, level: int, number: int) -> Any:
    seed = [4242, study.SETS.index(event), window, list(OWN).index(kind), level, number]
    rng = np.random.default_rng(seed)
    for _ in range(3000):
        made = _try(kind, study.levels(event)[level], rng)
        if made is not None:
            return made
    raise RuntimeError(f"no slide drawn for {kind}")


def use(suite: str) -> tuple[str, ...]:
    """Point the study's code at one suite of slides."""
    study.WORK = WORK / suite
    study.SEED = OTHER_SEED if suite == "seed" else 20261234
    study.slide_of = own_slide if suite == "own" else draw_of_the_study
    study.FAMILIES = tuple(OWN) if suite == "own" else study_families
    return study.FAMILIES


study_families = study.FAMILIES


def share(some: Any) -> float:
    return round(float(np.mean(some)), 3)


def union_holds(row: dict[str, Any], truth: dict[str, float], *, half_rise: bool) -> bool:
    """Do A and B together hold the mass? B as in 0.4.0 (half rise) or as in the default 0.1.0."""
    force = study.every_second(row["forces"])
    length, fall, _ = study.told(truth, wrong=False)
    b = seismic_impulse_estimate(force, dt=1.0, config=study.CONFIG.mass, half_rise=half_rise)
    a = dem_trajectory_estimate(
        force,
        dt=1.0,
        config=study.CONFIG.mass,
        profile=None,
        published_drop_m=fall,
        published_runout_m=length,
    )
    low, high = min(a.mass_kg_p05, b.mass_kg_p05), max(a.mass_kg_p95, b.mass_kg_p95)
    return low <= truth["released_kg"] <= high


def look(rows: list[dict[str, Any]], kinds: tuple[str, ...]) -> dict[str, Any]:
    done = [r for r in rows if r["state"] == "computed"]
    cases = study.score(done)
    truths = [
        study.slide_of(r["event"], r["window"], r["family"], r["level"], r["number"]) for r in done
    ]
    family = np.array([c["family"] for c in cases])
    late = np.array([c["window"] >= 5 for c in cases])
    mass = np.array([t["released_kg"] for _, t in truths])
    told = np.array([t["told_fall_m"] for _, t in truths]) / study.CROWN_TO_TOE_FALL
    ratio = {n: np.array([c["right"][n] for c in cases]) for n in ("fall", "slope_then", "speed")}
    wrong = np.array([c["wrong"]["fall"] for c in cases])
    fall, off = ratio["fall"], study.off
    # Share of the whole fall's energy that is motion when the momentum is largest. The formula
    # takes it to be 1/3. True force, true fall, and the released mass.
    kept = np.array(
        [
            np.linalg.norm(np.cumsum(f, axis=1), axis=0).max() ** 2
            / (2 * G * t["fall_m"] * t["released_kg"] ** 2)
            for f, t in truths
        ]
    )
    out: dict[str, Any] = {"slides": len(rows), "computed": len(done), "by_kind": {}}
    for kind in kinds:
        some = family == kind
        out["by_kind"][kind] = {
            "computed": int(some.sum()),
            "fall_over_truth_5_50_95": [
                round(float(v), 2) for v in np.percentile(fall[some], (5, 50, 95))
            ],
            "fall_at_or_below_0.62": share(fall[some] <= 0.62),
            "fall_within_3": share(off(fall[some]) <= 3),
            "fall_within_4": share(off(fall[some]) <= 4),
            "fall_within_3_wrong_fall": share(off(wrong[some]) <= 3),
            "fall_within_3_wrong_fall_second_half": share(off(wrong[some & late]) <= 3),
            "slope_then_within_4": share(off(ratio["slope_then"][some]) <= 4),
            "speed_within_4": share(off(ratio["speed"][some]) <= 4),
            "kept_5_50_95": [round(float(v), 3) for v in np.percentile(kept[some], (5, 50, 95))],
            "lighter_than_the_floor_on_the_true_force": int((kept[some] > 1.0).sum()),
        }
    out["kept_5_50_95"] = [round(float(v), 3) for v in np.percentile(kept, (5, 50, 95))]
    out["share_at_or_below_0.75"] = share(fall <= 0.75)
    out["a_and_b_hold_the_mass"] = {
        name: share(
            [union_holds(r, t, half_rise=h) for r, (_, t) in zip(done, truths, strict=True)]
        )
        for name, h in (("0.4.0", True), ("0.1.0 (default)", False))
    }
    # Does a second formula notice when the first is wrong?
    bad = off(fall) > 2
    out["second_estimator"] = {
        name: {
            "within_3_of_fall": share(off(fall / ratio[name]) <= 3),
            "within_3_of_fall_when_fall_is_over_2_off": share(off(fall / ratio[name])[bad] <= 3),
            "cases_over_2_off": int(bad.sum()),
            "correlation_of_the_log_errors": round(
                float(np.corrcoef(np.log(fall), np.log(ratio[name]))[0, 1]), 2
            ),
        }
        for name in ("slope_then", "speed")
    }
    # An error in the fall, on top of the crown-to-toe one: drawn evenly in its logarithm.
    rng = np.random.default_rng(5)
    out["fall_wrong_by_up_to"] = {}
    for times in (1, 2, 3, 5, 10):
        held = []
        for _ in range(20):
            extra = np.exp(rng.uniform(-math.log(times), math.log(times), fall.size))
            r = off(fall / np.sqrt(extra))
            groups = [r[family == k] for k in kinds]
            held.append(
                [
                    np.quantile(r, 0.9),
                    np.mean(r <= 3),
                    np.mean(r <= 4),
                    min(np.mean(g <= 4) for g in groups),
                ]
            )
        names = ("times_off_90_percent", "within_3", "within_4", "within_4_worst_kind")
        mean = np.mean(held, axis=0)
        out["fall_wrong_by_up_to"][str(times)] = {
            n: round(float(v), 3) for n, v in zip(names, mean, strict=True)
        }
    # No fall known at all: 800 m for every slide, near the middle of those the study drew.
    blind = off(fall * np.sqrt(told / 800.0))
    out["one_fall_of_800_m_for_all"] = {
        "within_3": share(blind <= 3),
        "within_4": share(blind <= 4),
        "within_4_worst_kind": min(share(blind[family == k] <= 4) for k in kinds),
    }
    assert np.allclose(mass, [c["mass"] for c in cases])
    return out


def summary(study_rows: Path) -> None:
    payload: dict[str, Any] = {
        "provenance": "synthetic slides in recorded noise",
        "what": "Independent review, after the study's results were known. Chooses nothing.",
        "own_kinds": OWN,
    }
    folders = {"study": study_rows, "seed": WORK / "seed", "own": WORK / "own"}
    for suite, folder in folders.items():
        kinds = use(suite)
        payload[suite] = look(read_rows(sorted(folder.glob("slides.*.jsonl"))), kinds)
    text = json.dumps(payload, indent=1)
    (study.OUT / "review.json").write_text(text + "\n", encoding="utf-8")
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("seed", "own", "summary"))
    parser.add_argument("name")
    args = parser.parse_args()
    if args.part == "summary":
        summary(Path(args.name))
    else:
        use(args.part)
        study.run(args.name)


if __name__ == "__main__":
    main()
