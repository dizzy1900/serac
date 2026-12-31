"""Which formula gives the mass of a slide from its force history? SYNTHETIC slides, known mass.

    python scripts/study_lfh_mass.py slides               # look at the drawn slides, no candidate
    python scripts/study_lfh_mass.py run taan-fiord-2015  # invert them; under a minute each
    python scripts/study_lfh_mass.py summary              # apply reports/m2/mass/RULE.md
    python scripts/study_lfh_mass.py events NAME          # once, after the choice

The candidates, the slides, the measure and the rule are fixed in `reports/m2/mass/RULE.md`, which
was committed and pushed together with this file before any candidate was computed.

Earlier synthetics of M2 prescribed a force, so no mass was known, and "mass error" there meant one
estimator on the inverted force over the same one on the true force. Here a block of known mass runs
down a drawn path under gravity and friction, and the force follows from that.

The solver, the noise windows and the station sets are those of `diagnose_lfh_v05.py`, all used
before. Nothing held out is opened. Langtang and Blatten are not opened.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import diagnose_lfh_v05 as v05
import numpy as np
from run_lfh_acceptance import Rows, read_rows
from run_lfh_acceptance_v04 import HeldOut

from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.config import config_for_version
from serac.models.lfh.mass import dem_trajectory_estimate, seismic_impulse_estimate
from serac.models.lfh.references import load_references
from serac.models.lfh.waveforms import StationChannel
from serac.ports.greens import EarthModel

WORK = Path("data/interim/lfh_mass")
OUT = Path("reports/m2/mass")
SETS = (*v04.NEAR, *v04.FAR)
CONFIG = config_for_version("0.4.0")
G = CONFIG.mass.gravity_m_s2
SEED = 20261234
FAMILIES = (
    "straight",
    "drop",
    "gentle_start",
    "gentler",
    "rise",
    "curved",
    "steps",
    "pickup",
    "loss",
)
SLIDES_PER_FORCE = 2
#: What a published path is, against the path of the centre of mass: crown to toe is longer and
#: higher. Middle of the ranges drawn for the synthetic slides.
CROWN_TO_TOE_LENGTH, CROWN_TO_TOE_FALL = 1.6, 1.4
#: Share of the released energy left as motion when the slide is fastest (1 minus friction's share).
KEPT, KEPT_LOW, KEPT_HIGH = 0.5, 0.2, 0.9
#: The same against the energy of the whole fall, which the slide has not yet made by then.
KEPT_OF_WHOLE_FALL = 1.0 / 3.0
#: One acceleration for every slide, m/s2: the middle of 0.5 to 5.
ONE_ACCELERATION = 1.6

Numbers = dict[str, float]


# --- the slides ---------------------------------------------------------------------------------


def _step(x: np.ndarray, at: float, width: float = 0.03) -> np.ndarray:
    return np.asarray(0.5 * (1.0 + np.tanh((x - at) / width)))


def _log_uniform(rng: np.random.Generator, low: float, high: float) -> float:
    return float(np.exp(rng.uniform(math.log(low), math.log(high))))


def _path(family: str, rng: np.random.Generator) -> tuple[Callable[..., np.ndarray], float]:
    """Tangent of the slope by share of the way, and the turn in plan, degrees."""
    u = rng.uniform
    if family in ("straight", "curved"):
        t = float(u(0.2, 0.8))
        turn = float(u(30.0, 100.0) * rng.choice([-1.0, 1.0])) if family == "curved" else 0.0
        return (lambda x: np.full_like(x, t)), turn
    if family == "drop":
        t, end, at = float(u(0.5, 1.0)), float(u(0.0, 0.05)), float(u(0.05, 0.25))
        return (lambda x: t + (end - t) * _step(x, at)), 0.0
    if family == "gentle_start":
        t, steep, end = float(u(0.3, 0.45)), float(u(0.6, 1.0)), float(u(0.0, 0.1))
        at = float(u(0.05, 0.2))
        stop = at + float(u(0.1, 0.25))
        return (lambda x: t + (steep - t) * _step(x, at) + (end - steep) * _step(x, stop)), 0.0
    if family == "rise":
        t, end, at = float(u(0.4, 0.8)), -float(u(0.1, 0.3)), float(u(0.7, 0.9))
        return (lambda x: t + (end - t) * _step(x, at)), 0.0
    if family == "steps":
        t, level, again = float(u(0.5, 0.9)), float(u(0.0, 0.1)), float(u(0.4, 0.8))
        a = float(u(0.1, 0.25))
        b = a + float(u(0.15, 0.35))
        c = b + float(u(0.1, 0.2))
        return (
            lambda x: (
                t
                + (level - t) * _step(x, a)
                + (again - level) * _step(x, b)
                + (level - again) * _step(x, c)
            )
        ), 0.0
    # gentler, and the two whose mass changes
    t, end, at = float(u(0.5, 0.9)), float(u(0.1, 0.3)), float(u(0.2, 0.6))
    return (lambda x: t + (end - t) * _step(x, at, 0.06)), 0.0


def draw(family: str, level_n: float, rng: np.random.Generator) -> tuple[np.ndarray, Numbers]:
    """One slide: its force every second `(3, 301)`, N, and what is true about it."""
    for _ in range(2000):
        made = _try(family, level_n, rng)
        if made is not None:
            return made
    raise RuntimeError(f"no slide drawn for {family}")


def _try(
    family: str, level_n: float, rng: np.random.Generator
) -> tuple[np.ndarray, Numbers] | None:
    slope, turn = _path(family, rng)
    # Shares of the way, dense where the slide starts and stops, so that a speed that grows as the
    # square root of the distance is followed.
    edge = np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, 4001)) ** 2
    x, step = 0.5 * (edge[1:] + edge[:-1]), np.diff(edge)
    tangent = slope(x)
    angle = np.arctan(tangent)
    grown = np.ones_like(edge)  # moving mass over released mass
    if family == "pickup":
        grown = 1.0 + (_log_uniform(rng, 1.2, 3.0) - 1.0) * np.clip((edge - 0.2) / 0.5, 0, 1)
    elif family == "loss":
        grown = 1.0 - float(rng.uniform(0.2, 0.7)) * np.clip((edge - 0.3) / 0.7, 0, 1)
    moving = 0.5 * (grown[1:] + grown[:-1])
    # Material picked up was at rest, so p dp/ds = m^2 a. Material dropped takes its momentum along.
    share = moving**2 if family == "pickup" else np.ones_like(moving)
    pull, drag = share * np.sin(angle) * step, share * np.cos(angle) * step
    if family in ("straight", "curved"):
        friction = float(rng.uniform(0.1, 0.9)) * float(tangent[0])
        late = x > float(rng.uniform(0.3, 0.7))
        end = (pull.sum() - friction * drag[~late].sum()) / drag[late].sum()
        coefficient = np.where(late, end, friction)
    else:  # friction differs between the steep and the gentle ground, and the slide stops at 1
        weight = np.where(tangent < 0.5 * tangent.max(), _log_uniform(rng, 0.5, 2.0), 1.0)
        coefficient = weight * pull.sum() / float(np.sum(weight * drag))
        friction = float(coefficient[0])
    energy = np.concatenate([[0.0], np.cumsum(G * (pull - coefficient * drag))])
    energy[-1] = 0.0
    if np.any(energy[1:-1] <= 0) or not 0.02 <= friction <= 0.9:
        return None
    speed = np.sqrt(2.0 * energy) / (grown if family == "pickup" else 1.0)
    clock = np.concatenate([[0.0], np.cumsum(step / (0.5 * (speed[1:] + speed[:-1])))])
    duration = float(rng.uniform(60.0, 150.0))
    way_m = (duration / clock[-1]) ** 2  # time grows as the square root of the size
    fastest = float(speed.max()) * math.sqrt(way_m)
    if not 500.0 <= way_m <= 12000.0 or fastest > 100.0:
        return None
    start = float(rng.uniform(-30.0, 30.0))
    heading = float(rng.uniform(0.0, 360.0))
    edge_angle = np.arctan(slope(edge))
    size = grown * speed * math.sqrt(way_m)
    bearing = np.radians(heading + turn * edge)
    momentum = np.vstack(
        [
            -size * np.sin(edge_angle),
            size * np.cos(edge_angle) * np.cos(bearing),
            size * np.cos(edge_angle) * np.sin(bearing),
        ]
    )
    second = np.arange(CONFIG.n_source_samples) - CONFIG.source_lead_s - start
    every = np.vstack(
        [np.interp(second, clock * math.sqrt(way_m), m, left=0, right=0) for m in momentum]
    )
    force = -np.diff(every, axis=1, prepend=0.0)  # per kilogram released
    smooth = np.vstack([np.convolve(f, np.ones(20) / 20.0, mode="same") for f in force])
    mass = level_n / v05.peak(smooth)
    truth = {
        "released_kg": mass,
        "largest_moving_kg": mass * float(grown.max()),
        "moving_when_fastest_kg": mass * float(grown[int(np.argmax(size))]),
        "length_m": way_m * float(np.sum(np.cos(angle) * step)),
        "fall_m": way_m * float(np.sum(np.sin(angle) * step)),
        "duration_s": duration,
        "starts_s": start,
        "friction": friction,
        "top_speed_m_s": fastest,
        "peak_n": mass * v05.peak(force),
    }
    if truth["fall_m"] <= 0:
        return None
    # What someone would report of its path afterwards: crown to toe, and a duration.
    truth["told_length_m"] = truth["length_m"] * _log_uniform(rng, 1.0, 2.5)
    truth["told_fall_m"] = truth["fall_m"] * _log_uniform(rng, 1.0, 2.0)
    truth["told_duration_s"] = duration * _log_uniform(rng, 0.8, 1.25)
    truth["wrong_length_by"] = _log_uniform(rng, 0.5, 2.0)
    truth["wrong_fall_by"] = _log_uniform(rng, 0.5, 2.0)
    return mass * force, truth


def slide_of(event: str, window: int, family: str, level: int, number: int) -> Any:
    seed = [SEED, SETS.index(event), window, FAMILIES.index(family), level, number]
    return draw(family, levels(event)[level], np.random.default_rng(seed))


def levels(event: str) -> tuple[float, float]:
    """Largest 20 s mean of the force, N."""
    return (5e11, 3e12) if event in v04.FAR else (1e11, 2e11)


# --- the candidates -----------------------------------------------------------------------------


def candidates(force: np.ndarray, length_m: float, fall_m: float, duration_s: float) -> Numbers:
    """Every candidate on one force history `(3, n)`, N, every second. NaN when it has no answer."""
    slide = -np.cumsum(force, axis=1)  # momentum of the slide: up, north, east
    size = np.linalg.norm(slide, axis=0)
    level, down = np.linalg.norm(slide[1:], axis=0), -slide[0]
    top = int(np.argmax(size))
    p, fallen = float(size[top]), float(down[: top + 1].sum())
    out: Numbers = {"constant": v05.peak(force) / ONE_ACCELERATION}

    # The way a mass moves is the way its momentum points, so this is the slope it is on, whatever
    # the force does. The force along that way is what gravity less friction gives.
    gain = np.diff(size, prepend=0.0)
    gain[size < 0.05 * p] = 0.0
    then = int(np.argmax(gain[: top + 1]))
    angle = math.degrees(math.atan2(float(down[then]), float(level[then])))
    limits = CONFIG.mass
    angle = min(max(angle, limits.min_path_angle_deg), limits.max_path_angle_deg)
    out["slope_then"] = float(gain[then]) / (G * math.sin(math.radians(angle)) * KEPT)

    # Energy of motion is a share of the energy released: p^2 / 2M = share * g * (M * drop), and
    # M * drop is the running sum of the downward momentum. No slope, no path, no shape.
    out["energy"] = p**2 / (2.0 * KEPT * G * fallen) if fallen > 0 else math.nan

    out["B"] = seismic_impulse_estimate(force, dt=1.0, config=limits, half_rise=True).mass_kg_p50
    out["A"] = dem_trajectory_estimate(
        force,
        dt=1.0,
        config=limits,
        profile=None,
        published_drop_m=fall_m,
        published_runout_m=length_m,
    ).mass_kg_p50
    out["AB"] = math.sqrt(out["A"] * out["B"])

    length, fall = length_m / CROWN_TO_TOE_LENGTH, fall_m / CROWN_TO_TOE_FALL
    out["fall"] = p / math.sqrt(2.0 * G * fall * KEPT_OF_WHOLE_FALL)
    out["length"] = float(level.sum()) / length
    out["speed"] = p * duration_s / (2.0 * length)
    # `energy`, with friction from the whole path: a slide that stops lost fall / length on average.
    if fallen > 0:
        kept = 1.0 - (fall_m / length_m) * float(level[: top + 1].sum()) / fallen
        kept = min(max(kept, KEPT_LOW), KEPT_HIGH)
        out["energy_path"] = p**2 / (2.0 * kept * G * fallen)
    else:
        out["energy_path"] = math.nan
    return out


#: From the least to the most that has to be known. `none` stands behind them all.
ORDER = (
    "constant",
    "slope_then",
    "energy",
    "B",
    "A",
    "AB",
    "fall",
    "length",
    "speed",
    "energy_path",
)
NEEDS_A_PATH = ("A", "AB", "fall", "length", "speed", "energy_path")


# --- inverting ----------------------------------------------------------------------------------


class Delayed(HeldOut):
    """0.6.0's truth: near field, too, the ground is 0.5 s a degree early or late by turns."""

    def truth(self, channels: list[StationChannel], model: EarthModel) -> dict[str, np.ndarray]:
        places = {c.station_key: self.distance_azimuth(c)[1] for c in channels}
        order = sorted(places, key=lambda k: places[k])
        self.sign = {k: 1 if n % 2 else -1 for n, k in enumerate(order)}
        return super().truth(channels, model)

    def _delayed(self, kernel: np.ndarray, channel: StationChannel, distance: float) -> np.ndarray:
        if self.event not in v04.NEAR:
            return super()._delayed(kernel, channel, distance)
        late = self.sign[channel.station_key] * v04.VIRTUAL_DELAY_S_PER_DEG * distance
        index = np.arange(kernel.shape[1], dtype=float)
        return np.vstack([np.interp(index - late, index, row, left=0.0) for row in kernel])


def run(event: str) -> None:
    bench = Delayed(Path(".").resolve(), event)
    stream, inventory = bench.synthetic_noise()
    rows = Rows(WORK / f"slides.{event}.jsonl")
    priors = {w: v05.Prior(w) for w in ("210", "300")}
    share = bench.config.independent_share
    assert share is not None
    for window, trial in enumerate(v04.synthetic_origins(event, bench.origin)):
        noise = v05.in_range(bench, bench.prepare(stream, inventory, trial))
        case = v05.Case(bench, noise, truth=True)
        for family in FAMILIES:
            for level in (0, 1):
                for number in range(SLIDES_PER_FORCE):
                    key = f"{event}/{window}/{family}/{level}/{number}"
                    if key in rows.done:
                        continue
                    force, truth = slide_of(event, window, family, level, number)
                    channels = case.gated({c.key: case.ground(c, force) for c in noise})
                    row: dict[str, Any] = {
                        "provenance": "synthetic",
                        "event": event,
                        "window": window,
                        "family": family,
                        "level": level,
                        "number": number,
                        "truth": {k: float(f"{v:.5g}") for k, v in truth.items()},
                        "state": "refused before an inversion",
                    }
                    if channels is not None:
                        flat, own = case.parts(channels, "flat"), case.parts(channels, "spectral")
                        solved, found, _ = v05.judge(channels, own, priors["210"], share, flat)
                        row["state"] = "refused by R2 to R5"
                        if found["computed"] and found["prediction"] >= 0.3:
                            longer = priors["300"].solve(v05.pooled(list(own.values())), share)
                            ratio = v05.peak(longer.forces) / v05.peak(solved.forces)
                            row["state"] = "computed" if ratio <= 1.25 else "refused by R7"
                        row["fit"] = found["fit"]
                        row["forces"] = [[float(f"{v:.4g}") for v in f] for f in solved.forces]
                    rows.add(key, row)
        print(f"{event} window {window}", flush=True)


# --- the rule -----------------------------------------------------------------------------------


def every_second(coarse: Any) -> np.ndarray:
    values = np.asarray(coarse, dtype=float)
    knots = np.arange(values.shape[1]) * float(v05.STRIDE)
    return np.vstack([np.interp(np.arange(CONFIG.n_source_samples), knots, v) for v in values])


def told(truth: Numbers, *, wrong: bool) -> tuple[float, float, float]:
    length, fall = truth["told_length_m"], truth["told_fall_m"]
    if wrong:
        length, fall = length * truth["wrong_length_by"], fall * truth["wrong_fall_by"]
    return length, fall, truth["told_duration_s"]


def score(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each candidate over the released mass: with the right path, a wrong one, the true force."""
    out = []
    for row in rows:
        if row["state"] != "computed":
            continue
        true_force, truth = slide_of(*(row[k] for k in ("event", "window", "family")),
                                     row["level"], row["number"])  # fmt: skip
        found, mass = every_second(row["forces"]), truth["released_kg"]
        answers = {
            "right": candidates(found, *told(truth, wrong=False)),
            "wrong": candidates(found, *told(truth, wrong=True)),
            "true_force": candidates(true_force, *told(truth, wrong=False)),
        }
        out.append(
            {k: row[k] for k in ("event", "window", "family", "level")}
            | {"force": v05.peak(found) / truth["peak_n"], "mass": mass}
            | {k: {n: v / mass for n, v in a.items()} for k, a in answers.items()}
        )
    return out


def off(ratios: np.ndarray) -> np.ndarray:
    """How many times off, either way. No answer counts as infinitely far off."""
    ratios = np.where(np.isfinite(ratios) & (ratios > 0), ratios, 1e-9)
    return np.asarray(np.maximum(ratios, 1.0 / ratios))


def groups(cases: list[dict[str, Any]], name: str, kind: str = "right") -> dict[str, np.ndarray]:
    """Ratios by family, by station set and, over all cases, with a wrong path."""
    picks = {f: [c[kind][name] for c in cases if c["family"] == f] for f in FAMILIES}
    picks |= {e: [c[kind][name] for c in cases if c["event"] == e] for e in SETS}
    if kind == "right":
        picks["wrong path"] = [c["wrong"][name] for c in cases]
    return {k: np.array(v, dtype=float) for k, v in picks.items()}


def table(cases: list[dict[str, Any]], kind: str = "right") -> dict[str, dict[str, Any]]:
    out = {}
    for name in ORDER:
        found = groups(cases, name, kind)
        far = {k: float(np.quantile(off(v), 0.9, method="higher")) for k, v in found.items()}
        worst = max(far, key=lambda k: far[k])
        out[name] = {
            "times_off_that_holds_90_percent": {k: round(v, 2) for k, v in far.items()},
            "median_over_truth": {k: round(float(np.nanmedian(v)), 2) for k, v in found.items()},
            "within_4": {k: round(float(np.mean(off(v) <= 4.0)), 3) for k, v in found.items()},
            "worst": worst,
            "worst_times_off": round(far[worst], 3),
        }
    return out


def choose(result: dict[str, dict[str, Any]], counts: dict[str, int]) -> tuple[list[str], str]:
    """Rule 1 and 2 of RULE.md."""
    eligible = [
        name
        for name, r in result.items()
        if min(counts.values()) >= 20
        and all(v >= 0.90 for v in r["within_4"].values())
        and all(0.5 <= v <= 2.0 for v in r["median_over_truth"].values())
    ]
    best = "none"
    for name in (n for n in ORDER if n in eligible):
        if best == "none" or (
            result[name]["worst_times_off"] <= 0.9 * result[best]["worst_times_off"]
        ):
            best = name
    return eligible, best


def summary() -> None:
    rows = read_rows(sorted(WORK.glob("slides.*.jsonl")))
    cases = score(rows)
    choosing = [c for c in cases if c["window"] < 5]
    checking = [c for c in cases if c["window"] >= 5]
    counts = {k: v.size for k, v in groups(choosing, "constant").items()}
    first = table(choosing)
    eligible, best = choose(first, counts)
    check: dict[str, Any] = {}
    adopted = best
    if best != "none":
        factor = math.ceil(2.0 * first[best]["worst_times_off"]) / 2.0
        held = {
            k: round(float(np.mean(off(v) <= factor)), 3) for k, v in groups(checking, best).items()
        }
        check = {"factor": factor, "share_held": held}
        if factor > 4.0 or min(held.values()) < 0.85:
            adopted = "none"
    closest = min(ORDER, key=lambda n: first[n]["worst_times_off"])
    states = {f: {} for f in FAMILIES}  # type: dict[str, dict[str, int]]
    for r in rows:
        states[r["family"]][r["state"]] = states[r["family"]].get(r["state"], 0) + 1
    payload = {
        "provenance": "synthetic slides in recorded noise",
        "rule": "reports/m2/mass/RULE.md",
        "script": "scripts/study_lfh_mass.py",
        "what_became_of_the_slides": states,
        "cases_in_the_choosing_half": counts,
        "eligible": eligible,
        "chosen_on_the_first_half": best,
        "check_on_the_second_half": check,
        "adopted": adopted,
        "closest": closest,
        "choosing_half": first,
        "second_half": table(checking),
        "all_cases": table(cases),
        "on_the_true_force": table(cases, "true_force"),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1)
    (OUT / "result.json").write_text(text + "\n", encoding="utf-8")
    print({k: payload[k] for k in ("eligible", "chosen_on_the_first_half", "adopted", "closest")})
    print(check)
    for name in ORDER:
        print(name, first[name]["worst"], first[name]["worst_times_off"])


def events(name: str) -> None:
    """The chosen candidate, once, on the stored forces of the three slides not held out."""
    stored = json.loads((OUT / "event_forces.json").read_text(encoding="utf-8"))
    targets = {t.target_id: t for t in load_references(Path(".")).targets}
    out = {}
    for key, value in stored.items():
        event = key.split("/")[0]
        target = targets[event]
        assert target.fall_height_m is not None and target.runout_m is not None
        force = every_second(value["forces_every_5_s"]) * value["peak_n"]
        lasted = target.published_duration_s
        duration = lasted.best if lasted is not None and lasted.best is not None else math.nan
        found = candidates(force, target.runout_m, target.fall_height_m, duration)
        mass = found[name]
        out[key] = {
            "candidate": name,
            "peak_force_n": value["peak_n"],
            "impulse_ns": float(f"{np.linalg.norm(np.cumsum(force, axis=1), axis=0).max():.3g}"),
            "mass_kg": float(f"{mass:.3g}"),
            "over_the_published_centre": round(mass / v04.PUBLISHED_MASS_KG[event], 2),
        }
    text = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in out.items())
    (OUT / "events.json").write_text(text + "\n}\n", encoding="utf-8")
    print(text)


def look() -> None:
    """The slides alone, so that the drawing can be checked before the rule is fixed."""
    for family in FAMILIES:
        some = [slide_of(e, w, family, lv, 0) for e in SETS for w in range(10) for lv in (0, 1)]
        momentum = [float(np.abs(f.sum(axis=1)).max() / np.abs(f).max()) for f, _ in some]
        line = {}
        names = ("released_kg", "length_m", "fall_m", "duration_s", "friction", "top_speed_m_s")
        for name in names:
            low, mid, high = np.percentile([t[name] for _, t in some], (5, 50, 95))
            line[name] = f"{low:.3g} {mid:.3g} {high:.3g}"
        # Known mass: the running sums of the true force over the mass must give back the path.
        back = [
            np.linalg.norm(np.cumsum(f[1:], axis=1), axis=0).sum()
            / (t["length_m"] * t["released_kg"])
            for f, t in some
        ]
        print(family, line, f"left over {max(momentum):.1e}", f"path/true {np.median(back):.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("slides", "run", "summary", "events"))
    parser.add_argument("name", nargs="?", default="")
    args = parser.parse_args()
    if args.part == "slides":
        look()
    elif args.part == "run":
        run(args.name)
    elif args.part == "summary":
        summary()
    else:
        events(args.name)


if __name__ == "__main__":
    main()
