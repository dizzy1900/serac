"""Run the pre-seal rules F1-F13 of LFH config 0.4.0 and write down what happened.

    python scripts/run_lfh_acceptance_v04.py synthetic taan-fiord-2015 --part 0/3
    python scripts/run_lfh_acceptance_v04.py score

Suites: kernels, synthetic, independent, dense, pre, quakes, then score. Each part appends one
JSON line per window to `--work` and skips lines already there, so an interrupted run continues.
Only windows held out by `reports/m2/PREREGISTRATION_v04.md` are read. `score` joins them with the
event runs under `reports/m2/v0.4.0/`; whatever was not run breaks its rule.

Nothing here opens Langtang, Blatten or a validation event.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import warnings
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from run_lfh_acceptance import (
    NULLS,
    WINDOWS,
    Bench,
    Rows,
    _median,
    _truth_model,
    _truth_request,
    _windows,
    read_rows,
)

from serac.adapters.seismic.syngine import as_arrays, geocentric_distance_azimuth
from serac.models.lfh import acceptance as acc
from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.config import REPAIRED_CONFIG_VERSION, config_for_version
from serac.models.lfh.gsf import TrialLocation, _channel_kernel, arrival_turn
from serac.models.lfh.inversion import predict
from serac.models.lfh.references import LfhTarget
from serac.models.lfh.waveforms import StationChannel, bandpass
from serac.ports.greens import EarthModel
from serac.validation.result import git_sha

warnings.simplefilter("ignore")

REPORTS = Path(f"reports/m2/v{REPAIRED_CONFIG_VERSION}")
SOURCE_DEPTH_M = 1000.0


class HeldOut(Bench):
    """One station set, the held-out windows it may read, and nothing else."""

    def __init__(self, repo: Path, event: str) -> None:
        if event != v04.VIRTUAL:
            super().__init__(repo, event, REPAIRED_CONFIG_VERSION)
            self.latitude = self.target.source_latitude
            self.longitude = self.target.source_longitude
            self.origin = self.target.origin_utc
            return
        # The bench of a real set, with the position moved: only the noise and the kernels differ.
        super().__init__(repo, v04.NEAR[0], REPAIRED_CONFIG_VERSION)
        self.event = event
        self.latitude, self.longitude = v04.VIRTUAL_LATITUDE, v04.VIRTUAL_LONGITUDE
        self.origin = v04.VIRTUAL_ORIGIN_UTC
        self.target: LfhTarget = self.target.model_copy(
            update={
                "target_id": event,
                "origin_utc": self.origin,
                "source_latitude": self.latitude,
                "source_longitude": self.longitude,
            }
        )

    def week(self) -> tuple[Any, Any]:
        folder = self.repo / NULLS / "week" / self.event
        stream = self.stream(sorted(folder.glob("*.mseed")))
        if self.event == v04.VIRTUAL:
            from obspy import read_inventory

            return stream, read_inventory(str(folder / "stations.xml.gz"))
        return stream, self.inventory(f"data/fixtures/lfh/{self.event}")

    def before(self) -> tuple[Any, Any]:
        stream = self.stream([self.repo / NULLS / "pre" / self.event / "a.mseed"])
        return stream, self.inventory(f"data/fixtures/lfh/multiband/{self.event}")

    def synthetic_noise(self) -> tuple[Any, Any]:
        return self.week() if self.event == v04.VIRTUAL else self.before()

    def distance_azimuth(self, channel: StationChannel) -> tuple[float, float]:
        return geocentric_distance_azimuth(
            self.latitude, self.longitude, channel.latitude, channel.longitude
        )

    def truth(self, channels: list[StationChannel], model: EarthModel) -> dict[str, np.ndarray]:
        """Unfiltered responses at the true position, as the ground gives them."""
        place = TrialLocation(self.latitude, self.longitude, SOURCE_DEPTH_M)
        out = {}
        for channel in channels:
            distance, azimuth = self.distance_azimuth(channel)
            greens = self.library.get(_truth_request(self, distance, model), self.ledger)
            turn = arrival_turn(channel, place, self.config)
            kernel = _channel_kernel(as_arrays(greens), channel, azimuth, turn)
            out[channel.key] = self._delayed(kernel, channel, distance)
        return out

    def _delayed(self, kernel: np.ndarray, channel: StationChannel, distance: float) -> np.ndarray:
        if self.event != v04.VIRTUAL:
            return kernel
        sign = v04.virtual_delay_sign(channel.station_key)
        samples = sign * v04.VIRTUAL_DELAY_S_PER_DEG * distance / self.config.dt_s
        index = np.arange(kernel.shape[1], dtype=float)
        return np.vstack([np.interp(index - samples, index, row, left=0.0) for row in kernel])


def run_kernels(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    """F1. SYNTHETIC noise-free data at the nominal node, in the Earth model of the kernels."""
    config = bench.config
    stream, inventory = bench.synthetic_noise()
    trial = v04.synthetic_origins(bench.event, bench.origin)[0]
    channels = [
        c
        for c in bench.prepare(stream, inventory, trial)
        if config.stations.min_distance_deg <= c.distance_deg <= config.stations.max_distance_deg
    ]
    place = TrialLocation(bench.latitude, bench.longitude, SOURCE_DEPTH_M)
    n, early = config.n_window_samples, 900
    rows = Rows(work / f"kernels.{bench.event}.jsonl")
    pairs = []
    for channel in channels:
        distance, azimuth = bench.distance_azimuth(channel)
        greens = bench.library.get(
            _truth_request(bench, distance, EarthModel.prem_a_20s), bench.ledger
        )
        turn = arrival_turn(channel, place, config)
        pairs.append(
            (
                _channel_kernel(as_arrays(greens), channel, azimuth, turn),
                _channel_kernel(
                    bench.cache.elementary(distance, place.depth_m), channel, azimuth, turn
                ),
            )
        )
    for kind in v04.SHAPES:
        for duration in v04.DURATIONS_S:
            force = v04.shaped_force(kind, duration, 1e11, 15.0, config)
            missed = []
            for raw, filtered in pairs:
                span = predict(
                    raw,
                    force,
                    n_time=n + 2 * early,
                    shift=config.unfiltered_shift_samples - early,
                    dt=config.dt_s,
                )
                data = bandpass(span, dt=config.dt_s, config=config)[early : early + n]
                model = predict(
                    filtered, force, n_time=n, shift=config.greens_shift_samples, dt=config.dt_s
                )
                missed.append(float(np.sum((data - model) ** 2) / np.sum(data**2)))
            rows.add(
                f"kernels/{bench.event}/{kind}/{duration:.0f}",
                {
                    "provenance": "synthetic",
                    "kind": kind,
                    "duration_s": duration,
                    "missed": float(np.mean(missed)),
                    "missed_worst_channel": max(missed),
                },
            )


def run_synthetic(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    """SYNTHETIC forces in held-out recorded noise, through the whole decision."""
    forces = v04.FAR_FORCES_N if bench.event in v04.FAR else v04.NEAR_FORCES_N
    model = _truth_model(bench.event)
    stream, inventory = bench.synthetic_noise()
    rows = Rows(work / f"synthetic.{bench.event}.{part[0]}of{part[1]}.jsonl")
    trials = list(enumerate(v04.synthetic_origins(bench.event, bench.origin)))
    for index, trial in trials[part[0] :: part[1]]:
        noise = bench.prepare(stream, inventory, trial)
        limits = bench.config.stations
        noise = [
            c for c in noise if limits.min_distance_deg <= c.distance_deg <= limits.max_distance_deg
        ]
        kernels = bench.truth(noise, model)
        azimuth = v04.FORCE_AZIMUTHS_DEG[index % len(v04.FORCE_AZIMUTHS_DEG)]
        for kind in v04.SHAPES:
            for duration in v04.DURATIONS_S:
                for peak in forces:
                    key = f"synthetic/{bench.event}/{peak:.0e}/{kind}/{duration:.0f}/{index}"
                    if key in rows.done:
                        continue
                    force = v04.shaped_force(kind, duration, peak, azimuth, bench.config)
                    channels = [
                        acc.add_synthetic(c, kernels[c.key], force, bench.config) for c in noise
                    ]
                    outcome, result = bench.run(channels, trial)
                    # The nominal peak, not the sampled one, so that rows group exactly.
                    row = v04.score_synthetic(outcome, result, force, bench.config)
                    row |= {"true_peak_n": peak, "kind": kind, "duration_s": duration}
                    rows.add(key, row | {"window": index, "truth_model": model.value})
        print(f"synthetic {bench.event} window {index}", flush=True)


def _week(bench: HeldOut, part: tuple[int, int], work: Path, suite: str, step_s: float) -> None:
    trials = v04.held_out_week(bench.event, bench.origin, step_s)[part[0] :: part[1]]
    stream, inventory = bench.week()
    rows = Rows(work / f"{suite}.{bench.event}.{part[0]}of{part[1]}.jsonl")
    _windows(bench, suite, stream, inventory, trials, rows)


def run_independent(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    _week(bench, part, work, "independent", v04.INDEPENDENT_S)


def run_dense(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    _week(bench, part, work, "dense", 900.0)


def run_pre(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    trials = v04.held_out_pre(bench.event, bench.origin)[part[0] :: part[1]]
    stream, inventory = bench.before()
    rows = Rows(work / f"pre.{bench.event}.{part[0]}of{part[1]}.jsonl")
    _windows(bench, "pre", stream, inventory, trials, rows)


def run_quakes(bench: HeldOut, part: tuple[int, int], work: Path) -> None:
    listing = json.loads((bench.repo / WINDOWS).read_text(encoding="utf-8"))["sets"][bench.event]
    inventory = bench.inventory(listing["stations_from"])
    rows = Rows(work / f"quakes.{bench.event}.{part[0]}of{part[1]}.jsonl")
    for window in [w for w in listing["windows"] if w["usable"]][part[0] :: part[1]]:
        key = f"quakes/{bench.event}/{window['kind']}/{window['comcat_id']}"
        if key in rows.done:
            continue
        stream = bench.stream([bench.repo / NULLS / "quakes" / bench.event / window["file"]])
        trial = datetime.fromisoformat(window["trial_origin_utc"].replace("Z", "+00:00"))
        outcome, _ = bench.run(bench.prepare(stream, inventory, trial), trial)
        extra = {"magnitude": window["magnitude"], "distance_deg": window["distance_deg"]}
        rows.add(key, outcome.as_dict() | extra)


SUITES = {
    "kernels": (run_kernels, (*v04.NEAR, *v04.FAR)),
    "synthetic": (run_synthetic, (*v04.NEAR, *v04.FAR)),
    "independent": (run_independent, (*v04.NEAR, v04.VIRTUAL)),
    "dense": (run_dense, (*v04.NEAR, v04.VIRTUAL)),
    "pre": (run_pre, (*v04.NEAR, v04.CHAMOLI)),
    "quakes": (run_quakes, tuple(v04.QUAKES)),
}


def _report(repo: Path, station_set: str, event: str) -> dict[str, Any] | None:
    path = repo / REPORTS / station_set / f"{event}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _masses(run: dict[str, Any] | None) -> tuple[float, float, float] | None:
    if run is None or run["force_history"]["status"] != "computed":
        return None
    a, b = (run["estimators"][k]["mass_kg_p50"] for k in ("a", "b"))
    return float(run["force_history"]["mass"]["mass_kg_p50"]), float(a), float(b)


def score(repo: Path, work: Path) -> None:
    config = config_for_version(REPAIRED_CONFIG_VERSION)
    rows = {
        suite: {e: read_rows(list(work.glob(f"{suite}.{e}.*jsonl"))) for e in events}
        for suite, (_, events) in SUITES.items()
    }
    runs = {("multiband", e): _report(repo, "multiband", e) for e in (*v04.NEAR, v04.CHAMOLI)}
    runs |= {("lh", e): _report(repo, "lh", e) for e in v04.NEAR}
    status = {key: run["force_history"]["status"] for key, run in runs.items() if run is not None}
    taan = runs["multiband", "taan-fiord-2015"]
    peaks = {key: _median(run, "peak_force_n") for key, run in runs.items()}

    def ratio(event: str) -> float | None:
        lh, multiband = peaks["lh", event], peaks["multiband", event]
        return lh / multiband if lh and multiband else None

    def everything(suite: str) -> list[dict[str, Any]]:
        return [row for group in rows[suite].values() for row in group]

    synthetic = rows["synthetic"]
    computed_taan = status.get(("multiband", "taan-fiord-2015")) == "computed"
    rules = [
        v04.rule_f1({e: max(r["missed"] for r in g) for e, g in rows["kernels"].items() if g}),
        v04.rule_f2(synthetic),
        v04.rule_f3(synthetic),
        v04.rule_f4(synthetic),
        v04.rule_f5(synthetic),
        v04.rule_f6(synthetic),
        v04.rule_f7(everything("independent"), everything("dense"), rows["pre"]),
        v04.rule_f8(rows["quakes"], status.get(("multiband", v04.CHAMOLI))),
        v04.rule_f9({e: status.get(("multiband", e), "not run") for e in v04.NEAR}),
        v04.rule_f10(
            peaks["multiband", "taan-fiord-2015"],
            taan["screening"]["runout_bearing_deg"]["p50"] if taan and computed_taan else None,
        ),
        v04.rule_f11({e: _masses(runs["multiband", e]) for e in v04.NEAR}),
        v04.rule_f12({e: ratio(e) for e in v04.NEAR}),
        v04.rule_f13(
            sum(run is not None for run in runs.values()),
            [
                "/".join(k)
                for k, r in runs.items()
                if r and any(c["key"].startswith("IN.SHL.") for c in r["stations"])
            ],
            [
                "/".join(k)
                for k, r in runs.items()
                if r
                and r["screening"]["support"]
                and r["screening"]["reported_only"].get("pre_gate_equal_weight_variance_reduction")
                is None
            ],
        ),
    ]
    payload = {
        "pre_registration": "reports/m2/PREREGISTRATION_v04.md",
        "config_version": config.config_version,
        "config_hash": config.config_hash(),
        "git_sha": git_sha(repo),
        "scored_at_utc": datetime.now(tz=UTC).isoformat(),
        "accepted_for_sealing": all(rule.holds for rule in rules),
        "rules": [rule.as_dict() for rule in rules],
        "counts": {
            f"{suite}/{e}": acc.tally(g)
            for suite in ("independent", "dense", "pre", "quakes")
            for e, g in rows[suite].items()
        },
        "synthetic": _cells(synthetic),
        "notes": [
            "Synthetic rows are modelled forces added to recorded noise.",
            "R2-R5 are counted over windows that reached an inversion; R1 over usable windows.",
            "Windows of the dense and pre suites overlap; those of the independent suite do not.",
            "Langtang 2026, Blatten 2025 and the ten validation events were not read.",
        ],
    }
    out = repo / REPORTS
    out.mkdir(parents=True, exist_ok=True)
    (out / "acceptance_pre_seal.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        json.dumps(row, separators=(",", ":"))
        for groups in rows.values()
        for group in groups.values()
        for row in group
    ]
    (out / "windows.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for rule in rules:
        print("HOLDS " if rule.holds else "BROKEN", rule.name, "|", rule.detail)


def _cells(synthetic: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """One line per geometry, force, shape and length. Medians over what was inverted."""

    def middle(rows: Sequence[dict[str, Any]], name: str) -> float | None:
        values = [r[name] for r in rows if name in r]
        return round(float(np.median(values)), 3) if values else None

    out = []
    for event, rows in synthetic.items():
        for cell in sorted({(r["true_peak_n"], r["kind"], r["duration_s"]) for r in rows}):
            members = [r for r in rows if (r["true_peak_n"], r["kind"], r["duration_s"]) == cell]
            done = [r["peak_over_truth"] for r in members if r["computed"]]
            out.append(
                {
                    "set": event,
                    "true_peak_n": cell[0],
                    "kind": cell[1],
                    "duration_s": cell[2],
                    "realisations": len(members),
                    "inverted": sum("peak_over_truth" in r for r in members),
                    "computed": len(done),
                    "peak_over_truth": middle(members, "peak_over_truth"),
                    "computed_peak_over_truth": [min(done), max(done)] if done else None,
                    "peak_to_noise": middle(members, "peak_to_noise"),
                    "bearing_error_deg": middle(members, "axis_bearing_error_deg"),
                    "mass_over_truth": middle(members, "seismic_mass_over_truth"),
                }
            )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=[*SUITES, "score"])
    parser.add_argument("event", nargs="?")
    parser.add_argument("--part", default="0/1", help="i/n: every n-th window from the i-th")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, default=Path("data/interim/lfh_v04/acceptance"))
    args = parser.parse_args()
    repo = args.repo.resolve()
    if args.suite == "score":
        score(repo, args.work)
        return
    run, events = SUITES[args.suite]
    if args.event not in events:
        parser.error(f"{args.suite} runs on {', '.join(events)}")
    index, count = (int(x) for x in args.part.split("/"))
    run(HeldOut(repo, args.event), (index, count), args.work)


if __name__ == "__main__":
    main()
