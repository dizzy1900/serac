"""What was looked at before `reports/m2/PREREGISTRATION_v04.md` was written. Not blind.

SYNTHETIC forces in recorded pre-event noise. The data are made from UNFILTERED Green's functions
and band-passed afterwards, as the ground and `prepare_channels` do it, never from the kernels
under test. Four parts:

    kernels    share of noise-free data power the true force misses, per kernel repair
    smoothing  recovered peak and bearing for each smoothing operator, constraint and way of
               choosing lambda, at the nominal node on the 5 s basis
    draft      the draft of config 0.4.0 through the whole decision (`pipeline.screen`)
    summary    `reports/m2/v0.4.0/exploration.json` from the rows of the other three

Noise used here: trial origins every 3 h through the first 33 h of the week before Bingham Canyon,
Taan Fiord and Lamplugh (LH-only sets), and eight every 10 min from 8 h before Chamoli. Everything
later is held out by the pre-registration. No recorded event is read.

    python scripts/explore_lfh_v04.py smoothing taan-fiord-2015
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from run_lfh_acceptance import LH_ONLY, MULTIBAND, NULLS, Bench, _truth_model, _truth_request
from scipy.linalg import eigh

from serac.adapters.seismic.syngine import as_arrays, geocentric_distance_azimuth
from serac.models.lfh import acceptance as acc
from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.config import REPAIRED_CONFIG_VERSION, LfhConfig
from serac.models.lfh.gsf import TrialLocation, _channel_kernel, arrival_turn
from serac.models.lfh.inversion import (
    balanced_basis,
    design_matrix,
    l_curve_corner,
    predict,
    second_difference_operator,
)
from serac.models.lfh.trajectory import momentum_axis_bearing, runout_azimuth
from serac.models.lfh.waveforms import StationChannel, bandpass

WORK = Path("data/interim/lfh_v04/exploration")
OUT = Path("reports/m2/v0.4.0/exploration.json")
DURATIONS = (30.0, 60.0, 90.0, 120.0, 150.0)
AZIMUTHS = (15.0, 135.0, 255.0)
STRIDE, N_BASIS = 5, 61
LAMBDAS = np.geomspace(1e-4, 1e2, 31)


def windows(bench: Bench) -> Iterator[tuple[int, datetime, list[StationChannel]]]:
    """The exploration noise of one event, and nothing else."""
    event, origin = bench.event, bench.target.origin_utc
    if event == "chamoli-2021":
        stream = bench.stream([bench.repo / NULLS / "pre" / event / "a.mseed"])
        inventory = bench.inventory(f"data/fixtures/lfh/multiband/{event}")
        trials = [origin - timedelta(hours=8) + timedelta(minutes=10 * k) for k in range(8)]
    else:
        stream = bench.stream(sorted((bench.repo / NULLS / "week" / event).glob("*.mseed")))
        inventory = bench.inventory(f"data/fixtures/lfh/{event}")
        trials = [origin - timedelta(days=7, hours=6) + timedelta(hours=3 * k) for k in range(12)]
    limits = bench.config.stations
    for index, trial in enumerate(trials):
        channels = bench.prepare(stream, inventory, trial)
        yield (
            index,
            trial,
            [
                c
                for c in channels
                if limits.min_distance_deg <= c.distance_deg <= limits.max_distance_deg
            ],
        )


def unfiltered(bench: Bench, channels: list[StationChannel], model: Any) -> dict[str, np.ndarray]:
    """Responses as the ground gives them: not filtered, turned with the direction of arrival."""
    place = TrialLocation(bench.target.source_latitude, bench.target.source_longitude, 1000.0)
    out = {}
    for c in channels:
        distance, azimuth = geocentric_distance_azimuth(
            place.latitude, place.longitude, c.latitude, c.longitude
        )
        greens = bench.library.get(_truth_request(bench, distance, model), bench.ledger)
        turn = arrival_turn(c, place, bench.config)
        out[c.key] = _channel_kernel(as_arrays(greens), c, azimuth, turn)
    return out


def ground(kernel: np.ndarray, force: np.ndarray, config: LfhConfig) -> np.ndarray:
    """The band-passed noise-free record, filtered on a span that starts 900 s early."""
    n, early = config.n_window_samples, 900
    shift = config.unfiltered_shift_samples - early
    raw = predict(kernel, force, n_time=n + 2 * early, shift=shift, dt=config.dt_s)
    return bandpass(raw, dt=config.dt_s, config=config)[early : early + n]


def run_kernels(bench: Bench) -> list[dict[str, Any]]:
    two = bench.config
    one = two.model_copy(update={"band": two.band.model_copy(update={"zerophase": False})})
    pad, shift = two.kernel_pad_samples, two.unfiltered_shift_samples
    _, _, channels = next(windows(bench))
    raw = unfiltered(bench, channels, _truth_model("taan-fiord-2015"))
    repairs = {
        "as built, two-way": (two, 0),
        "padded, two-way": (two, pad),
        "padded, one-way on both sides": (one, pad),
    }
    rows = []
    for kind in v04.SHAPES:
        for duration in DURATIONS:
            force = v04.shaped_force(kind, duration, 1e11, 15.0, two)
            for name, (config, width) in repairs.items():
                missed = 0.0
                for kernel in raw.values():
                    data = ground(kernel, force, config)
                    padded = np.pad(kernel, ((0, 0), (width, width)))
                    filtered = np.vstack([bandpass(r, dt=1.0, config=config) for r in padded])
                    model = predict(filtered, force, n_time=data.size, shift=shift + width, dt=1.0)
                    missed += float(np.sum((data - model) ** 2) / np.sum(data**2)) / len(raw)
                rows.append(
                    {"kind": kind, "duration_s": duration, "repair": name, "missed": missed}
                )
    return rows


#: Difference orders penalised together, each scaled to the same trace.
OPERATORS = {"2": (2,), "1": (1,), "0": (0,), "0+2": (0, 2), "1+2": (1, 2)}
RULES = ("l_curve", "gcv", "gcv_band_limited", "discrepancy", "evidence", "leave_one_out")


def _penalty(orders: tuple[int, ...]) -> np.ndarray:
    n = N_BASIS - 2
    made = {
        0: np.eye(n),
        1: np.diff(np.eye(N_BASIS), axis=0)[:, 1:-1],
        2: second_difference_operator(N_BASIS, zero_endpoints=True),
    }
    parts = [made[k].T @ made[k] for k in orders]
    return np.kron(np.eye(3), np.sum([p / np.trace(p) for p in parts], axis=0))


class Problem:
    """One weighted system, solved for every lambda at once."""

    def __init__(self, parts: list[tuple[Any, ...]], orders: str, balanced: bool) -> None:
        self.parts = parts
        n = N_BASIS - 2
        block = balanced_basis(n) if balanced else np.eye(n)
        self.basis = np.kron(np.eye(3), block)
        gram, right, self.power, self.noise, self.n = (
            sum(p[k] for p in parts[1:]) + parts[0][k] for k in range(5)
        )
        self.right = self.basis.T @ right
        self.gram = self.basis.T @ gram @ self.basis
        self.penalty = (
            self.basis.T @ _penalty(OPERATORS[orders]) @ self.basis * np.trace(gram) / 3.0
        )
        values, self.vectors = eigh(self.gram, self.penalty)
        self.values = np.maximum(values, 0.0)
        self.projected = self.vectors.T @ self.right

    def force(self, index: int) -> np.ndarray:
        scaled = self.projected / (self.values + LAMBDAS[index] ** 2)
        out = np.zeros((3, N_BASIS))
        out[:, 1:-1] = (self.basis @ (self.vectors @ scaled)).reshape(3, -1)
        return np.repeat(out, STRIDE, axis=1)

    def choose(self, rule: str, share: float) -> int:
        damped = self.values + LAMBDAS[:, None] ** 2
        solution = self.projected / damped
        residual = np.maximum(
            self.power - 2 * solution @ self.projected + solution**2 @ self.values, 1e-12
        )
        used = np.sum(self.values / damped, axis=1)
        if rule == "l_curve":
            size = np.sqrt(np.sum(solution**2, axis=1))
            return l_curve_corner(LAMBDAS, np.sqrt(residual), size)[0]
        if rule == "gcv":
            return int(np.argmin(residual / (self.n - used) ** 2))
        if rule == "gcv_band_limited":
            return int(np.argmin(residual / np.maximum(self.n * share - used, 1.0) ** 2))
        if rule == "discrepancy":
            below = np.nonzero(residual <= self.noise)[0]
            return int(below[-1]) if below.size else 0
        if rule == "evidence":
            misfit = self.power - np.sum(self.projected**2 / damped, axis=1)
            prior = 0.5 * np.sum(np.log(LAMBDAS[:, None] ** 2 / damped), axis=1)
            return int(np.argmax(prior - 0.5 * self.n * share * np.log(misfit)))
        missed = np.zeros(LAMBDAS.size)
        for gram, right, power, *_ in self.parts:
            own, own_right = self.basis.T @ gram @ self.basis, self.basis.T @ right
            values, vectors = eigh(self.gram - own, self.penalty)
            rest = vectors.T @ (self.right - own_right)
            x = (rest / (np.maximum(values, 0.0) + LAMBDAS[:, None] ** 2)) @ vectors.T
            missed += power - 2 * x @ own_right + np.einsum("li,ij,lj->l", x, own, x)
        return int(np.argmin(missed))


def run_smoothing(bench: Bench) -> list[dict[str, Any]]:
    config = bench.config
    assert config.noise is not None and config.independent_share is not None
    free = np.concatenate([np.arange(1, N_BASIS - 1) + k * N_BASIS for k in range(3)])
    peaks = (1e12, 3e12) if bench.event == "chamoli-2021" else (5e10, 2e11)
    designs: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    truths: dict[str, np.ndarray] = {}
    rows: list[dict[str, Any]] = []
    for index, _, channels in windows(bench):
        new = [c for c in channels if c.key not in designs]
        truths |= unfiltered(bench, new, _truth_model(bench.event))
        plain = unfiltered(bench, new, _truth_model("taan-fiord-2015"))
        pad = config.kernel_pad_samples
        for c in new:
            padded = np.pad(plain[c.key], ((0, 0), (pad, pad)))
            block = design_matrix(
                np.vstack([bandpass(r, dt=1.0, config=config) for r in padded]),
                n_time=config.n_window_samples,
                n_basis=N_BASIS,
                stride=STRIDE,
                shift=config.greens_shift_samples,
                dt=1.0,
            )[:, free]
            designs[c.key] = (block, block.T @ block)
        azimuth = AZIMUTHS[index % 3]
        for kind in v04.SHAPES:
            for duration in DURATIONS:
                unit = v04.shaped_force(kind, duration, 1.0, azimuth, config)
                clean = {c.key: ground(truths[c.key], unit, config) for c in channels}
                bearing = momentum_axis_bearing(unit, dt=1.0)
                for peak in peaks:
                    stations: dict[str, list[Any]] = {}
                    for c in channels:
                        data = c.data + peak * clean[c.key]
                        rms = math.sqrt(float(np.mean(data**2)))
                        if rms < config.noise.min_signal_to_noise * c.noise_rms:
                            continue
                        signal = max(rms**2 - c.noise_rms**2, 0.0)
                        w2 = 1.0 / (c.noise_rms**2 + config.noise.weight_eps**2 * signal)
                        block, gram = designs[c.key]
                        part = [
                            w2 * gram,
                            w2 * block.T @ data,
                            w2 * float(data @ data),
                            w2 * c.noise_rms**2 * data.size,
                            data.size,
                        ]
                        old = stations.get(c.station_key)
                        stations[c.station_key] = (
                            part if old is None else [a + b for a, b in zip(old, part, strict=True)]
                        )
                    if len(stations) < config.stations.min_stations:
                        continue
                    for orders in OPERATORS:
                        for balanced in (False, True):
                            problem = Problem(
                                [tuple(p) for p in stations.values()], orders, balanced
                            )
                            for rule in RULES:
                                found = problem.force(
                                    problem.choose(rule, config.independent_share)
                                )
                                rows.append(
                                    {
                                        "window": index,
                                        "kind": kind,
                                        "duration_s": duration,
                                        "true_peak_n": peak,
                                        "orders": orders,
                                        "zero_net_impulse": balanced,
                                        "rule": rule,
                                        "peak_over_truth": acc.peak_of(found) / peak,
                                        "axis_bearing_error_deg": acc.bearing_difference(
                                            momentum_axis_bearing(found, dt=1.0), bearing
                                        ),
                                        "displacement_bearing_error_deg": acc.bearing_difference(
                                            runout_azimuth(found, dt=1.0), bearing
                                        ),
                                    }
                                )
        print(f"smoothing {bench.event} window {index}", flush=True)
    return rows


def run_draft(bench: Bench) -> list[dict[str, Any]]:
    peaks = (5e11, 1e12, 3e12) if bench.event == "chamoli-2021" else (5e10, 2e11)
    rows = []
    for index, trial, channels in windows(bench):
        kernels = unfiltered(bench, channels, _truth_model(bench.event))
        for kind in v04.SHAPES:
            for duration in DURATIONS:
                for peak in peaks:
                    force = v04.shaped_force(
                        kind, duration, peak, AZIMUTHS[index % 3], bench.config
                    )
                    loud = [
                        acc.add_synthetic(c, kernels[c.key], force, bench.config) for c in channels
                    ]
                    outcome, result = bench.run(loud, trial)
                    rows.append(
                        {"window": index, "kind": kind, "duration_s": duration}
                        | v04.score_synthetic(outcome, result, force, bench.config)
                    )
        print(f"draft {bench.event} window {index}", flush=True)
    return rows


def _medians(rows: list[dict[str, Any]], by: tuple[str, ...]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in by)].append(row)
    out = []
    for key, members in sorted(groups.items(), key=lambda kv: str(kv[0])):
        entry: dict[str, Any] = dict(zip(by, key, strict=True)) | {"n": len(members)}
        for name in (
            "missed",
            "peak_over_truth",
            "axis_bearing_error_deg",
            "displacement_bearing_error_deg",
            "peak_to_noise",
            "seismic_mass_over_truth",
        ):
            values = [m[name] for m in members if m.get(name) is not None]
            if values:
                entry[f"median_{name}"] = float(f"{np.median(values):.3g}")
        if "computed" in members[0]:
            done = [m["peak_over_truth"] for m in members if m["computed"]]
            entry["computed"] = len(done)
            if done:
                entry["computed_peak_over_truth_min_max"] = [
                    float(f"{v:.3g}") for v in (min(done), max(done))
                ]
        out.append(entry)
    return out


def summary(repo: Path) -> None:
    def rows(part: str) -> list[dict[str, Any]]:
        found = []
        for path in sorted((repo / WORK).glob(f"{part}.*.json")):
            event = path.name.split(".", 1)[1].removesuffix(".json")
            for row in json.loads(path.read_text(encoding="utf-8")):
                if "true_peak_n" in row:
                    row["true_peak_n"] = float(f"{row['true_peak_n']:.3g}")
                found.append({"event": event} | row)
        return found

    cell = ("event", "kind", "duration_s", "true_peak_n")
    payload = {
        "provenance": "synthetic",
        "what": (__doc__ or "").strip(),
        "kernels": _medians(rows("kernels"), ("event", "kind", "duration_s", "repair")),
        "smoothing": _medians(
            [r for r in rows("smoothing") if r["true_peak_n"] in (2e11, 3e12)],
            ("true_peak_n", "duration_s", "orders", "zero_net_impulse", "rule"),
        ),
        "smoothing_of_the_choice": _medians(
            [
                r
                for r in rows("smoothing")
                if (r["orders"], r["zero_net_impulse"], r["rule"]) == ("2", True, "evidence")
            ],
            cell,
        ),
        "draft": _medians(rows("draft"), cell),
    }
    (repo / OUT).parent.mkdir(parents=True, exist_ok=True)
    (repo / OUT).write_text(
        "{\n"
        + ",\n".join(
            f' "{k}": '
            + (
                "[\n  " + ",\n  ".join(json.dumps(r) for r in v) + "\n ]"
                if isinstance(v, list)
                else json.dumps(v)
            )
            for k, v in payload.items()
        )
        + "\n}\n",
        encoding="utf-8",
    )


PARTS = {"kernels": run_kernels, "smoothing": run_smoothing, "draft": run_draft}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=[*PARTS, "summary"])
    parser.add_argument("event", nargs="?", choices=MULTIBAND)
    args = parser.parse_args()
    repo = Path(".").resolve()
    if args.part == "summary":
        summary(repo)
        return
    assert args.event in (*LH_ONLY, "chamoli-2021")
    rows = PARTS[args.part](Bench(repo, args.event, REPAIRED_CONFIG_VERSION))
    folder = repo / WORK
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{args.part}.{args.event}.json").write_text(json.dumps(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
