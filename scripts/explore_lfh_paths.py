"""Exploratory analysis of the path calibration: designed after the measurements were seen.

    python scripts/explore_lfh_paths.py --work DIR delays|scores|scores40
    python scripts/explore_lfh_paths.py --work DIR force SHORTEST_PERIOD_S

The registered analysis is `analyse_lfh_paths.py`. Nothing here can return a registered verdict;
the plan, and what had been seen when it was made, is in `reports/lfh_paths/DEVIATIONS.md`.
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
import gzip
import json
import math
from collections import defaultdict
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

import analyse_lfh_paths as registered
import measure_lfh_paths as raw
import numpy as np

from serac.adapters.seismic.syngine import (
    SyngineGreensLibrary,
    geocentric_distance_azimuth,
    rotate_to_zne,
)
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import BandConfig, LfhConfig
from serac.models.lfh.gsf import GreensCache, TrialLocation, grid_search, kernels_for
from serac.models.lfh.inversion import TraceKernel, design_matrix, invert
from serac.models.lfh.mass import summarise
from serac.models.lfh.paths.correct import WAVES, Delay, apply_delay, fit, relative_delays
from serac.models.lfh.paths.decide import paired_gain, score_event
from serac.models.lfh.paths.measure import KM_PER_DEG, band_filter, combine, signal_window
from serac.models.lfh.paths.records import AXIS
from serac.models.lfh.waveforms import StationChannel, station_weights

PERIODS = registered.PERIODS
GDM = registered.GDM_PERIODS
METHODS = (
    "none", "ak135f", "gdm52", "gdm52_published_reference", "regional_phase_velocity",
    "sector_phase_velocity",
)  # fmt: skip
LANGTANG = (28.2710, 85.5150)
SEED = 20261224


@cache
def reference_slowness() -> dict[tuple[str, float], float]:
    """PREM phase slowness as printed in the GDM52 files, s/km."""
    out = {}
    for wave, letter, suffix in (("rayleigh", "R", 1), ("love", "L", 0)):
        for p in GDM:
            path = raw.RAW / f"gdm52/{letter}{p:03.0f}_{suffix}_GDM52.pix.gz"
            for line in gzip.decompress(path.read_bytes()).decode("ascii").splitlines()[:10]:
                if "PVEL0" in line:
                    out[(wave, p)] = 1.0 / float(line.split(":")[1])
    return out


def gdm52_delay(
    source: tuple[float, float], station: tuple[float, float], km: float, wave: str, published: bool
) -> np.ndarray:
    base = reference_slowness() if published else registered.synthetic_slowness()
    return np.array(
        [km * (registered.maps().path_slowness(wave, p, source, station) - base[(wave, p)])
         for p in GDM]
    )  # fmt: skip


def event_curve(event_id: str, station: str, wave: str, published: bool) -> np.ndarray:
    event = raw.EVENTS[event_id]
    meta, _ = registered.records(event_id)[station]
    return gdm52_delay(
        (event["latitude"], event["longitude"]),
        registered.station_places()[station],
        meta["distance_deg"] * KM_PER_DEG,
        wave,
        published,
    )


@cache
def long_period_sign() -> dict[tuple[str, str], list[float]]:
    """(station, component) -> correlation at the predicted time, at 60, 75 and 100 s.

    There PREM and GDM52 agree to a small part of a cycle, so a negative value means the station's
    polarity, clock or response is wrong and not the Earth model.
    """
    out: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in registered.rows():
        event_id, station, component = r["event_id"], r["station"], r["component"]
        if (
            r["period_s"] not in (60.0, 75.0, 100.0)
            or component not in registered.WAVE
            or station not in raw.PRIMARY
            or r["snr"] < 5.0
            or r["node_ratio"] < 0.3
        ):
            continue
        config, period = registered.CONFIG, r["period_s"]
        _, data = registered.records(event_id)[station]
        seen = band_filter(data[component], dt=1.0, config=config, period_s=period)
        plain = _sealed_band_traces(event_id, station)["ZRT".index(component)]
        curve = event_curve(event_id, station, registered.WAVE[component], True)
        model = apply_delay(
            band_filter(plain, dt=1.0, config=config, period_s=period), 1.0, np.array(GDM), curve
        )
        a, b = AXIS.slice(signal_window(r["distance_deg"], period))
        u, v = seen[a:b], model[a:b]
        out[(station, component)].append(float(u @ v / math.sqrt((u @ u) * (v @ v))))
    return out


@cache
def _sealed_band_traces(event_id: str, station: str) -> np.ndarray:
    meta, _ = registered.records(event_id)[station]
    nominal = raw.nominal_product(event_id)
    request = raw.requests_for(WORK, event_id)[("prem_a_20s", nominal["depth_km"])]
    ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
    elementary = AXIS.place(raw.library().get(request, ledger).at(meta["distance_deg"]))
    zrt = combine(elementary, nominal["tensor_nm_rr_tt_pp_rt_rp_tp"], meta["azimuth_deg"])
    return band_filter(zrt, dt=1.0, config=registered.CONFIG, period_s=None)


@cache
def reversed_channels() -> frozenset[tuple[str, str]]:
    """Channels left out: a negative median in `long_period_sign` over three values or more."""
    if AS_PLANNED:
        return frozenset((s, c) for s, h in registered.health().items() for c in h["reversed"])
    return frozenset(
        k for k, v in long_period_sign().items() if len(v) >= 3 and float(np.median(v)) < 0.0
    )


def usable(r: dict[str, Any]) -> bool:
    """`registered.usable` at a ratio of 5, with the polarity flag above."""
    flags = registered.health()[r["station"]]
    return (
        r["delay_s"] is not None
        and not r["failed"]
        and not r["excluded"]
        and (r["station"], r["component"]) not in reversed_channels()
        and not (flags["misoriented"] and r["component"] != "Z")
    )


# --- data ---------------------------------------------------------------------------------


def narrow_rows() -> list[Delay]:
    """Narrow-band delays that pass their own rules, whatever the broadband one did.

    `delay_s` is not a measurement here and is NaN so that nothing can use it as one.
    """
    curves: dict[tuple[str, str, str], dict[float, float]] = defaultdict(dict)
    where: dict[tuple[str, str], dict[str, Any]] = {}
    for r in registered.rows():
        where[(r["event_id"], r["station"])] = r
        if (
            r["component"] in registered.WAVE
            and r["period_s"] is not None
            and r["station"] in raw.PRIMARY
            and usable(r)
        ):
            key = (r["event_id"], r["station"], registered.WAVE[r["component"]])
            curves[key][r["period_s"]] = r["delay_s"]
    return [
        Delay(e, raw.EVENTS[e]["region"], s, registered.sector(s), w,
              where[(e, s)]["distance_deg"], where[(e, s)]["azimuth_deg"], math.nan, True, c)
        for (e, s, w), c in curves.items()
    ]  # fmt: skip


def channels() -> dict[str, list[tuple[str, str, float]]]:
    """event -> (station, wave, distance) of the channels scored; similarity plays no part."""
    out: dict[str, list[tuple[str, str, float]]] = defaultdict(list)
    for r in registered.rows():
        flags = registered.health()[r["station"]]
        if (
            r["period_s"] is None
            and r["component"] in registered.WAVE
            and r["station"] in raw.PRIMARY
            and r["snr"] >= 5.0
            and r["node_ratio"] >= 0.3
            and (r["station"], r["component"]) not in reversed_channels()
            and not (flags["misoriented"] and r["component"] == "T")
        ):
            wave = registered.WAVE[r["component"]]
            out[r["event_id"]].append((r["station"], wave, r["distance_deg"]))
    return {e: c for e, c in out.items() if len({s for s, _, _ in c}) >= 3}


# --- delays -------------------------------------------------------------------------------


def quantiles(values: list[float] | np.ndarray) -> dict[str, float | int | None]:
    v = np.asarray(values, dtype=float)
    if not v.size:
        return {"n": 0, "median": None, "scatter": None, "p90_abs": None}
    middle = float(np.median(v))
    return {
        "n": int(v.size),
        "median": middle,
        "scatter": 1.4826 * float(np.median(np.abs(v - middle))) if v.size >= 3 else None,
        "p90_abs": float(np.percentile(np.abs(v), 90)),
    }


def delays() -> dict[str, Any]:
    rows = [d for d in narrow_rows() if raw.EVENTS[d.event_id]["tier"] == "A"]
    by_period: dict[str, Any] = {}
    stations: dict[str, dict[str, Any]] = defaultdict(dict)
    residual: list[dict[str, Any]] = []
    for wave in WAVES:
        for p in PERIODS:
            mine = [d for d in rows if d.wave == wave and p in d.narrow]
            entry: dict[str, Any] = {"observed_s": quantiles([d.narrow[p] for d in mine])}
            slowness = [d.narrow[p] / d.distance_deg for d in mine if d.distance_deg >= 3.0]
            entry["seconds_per_degree"] = quantiles(slowness)
            relative = relative_delays(
                [Delay(d.event_id, d.region, d.station, d.sector, d.wave, d.distance_deg,
                       d.azimuth_deg, d.narrow[p]) for d in mine]
            )  # fmt: skip
            entry["event_relative_s"] = quantiles([v for v in relative.values()])
            if p in GDM:
                for name, published in (("synthetic", False), ("published", True)):
                    predicted = np.array(
                        [event_curve(d.event_id, d.station, wave, published)[GDM.index(p)]
                         for d in mine]
                    )  # fmt: skip
                    left = np.array([d.narrow[p] for d in mine]) - predicted
                    entry[f"gdm52_{name}_s"] = quantiles(predicted)
                    entry[f"observed_minus_gdm52_{name}_s"] = quantiles(left)
                    if published:
                        residual += [
                            {"event": d.event_id, "station": d.station, "wave": wave,
                             "period_s": p, "observed_s": d.narrow[p], "gdm52_s": float(g)}
                            for d, g in zip(mine, predicted, strict=True)
                        ]  # fmt: skip
            by_period[f"{wave}/{p:g}"] = entry
            for s in sorted({d.station for d in mine}):
                at = [d.narrow[p] / d.distance_deg for d in mine if d.station == s]
                stations[f"{s}/{wave}"][f"{p:g}"] = quantiles(at)
    sign = {
        "/".join(k): {"n": len(v), "median": float(np.median(v)),
                      "left_out": k in reversed_channels()}
        for k, v in sorted(long_period_sign().items())
    }  # fmt: skip
    print(sign)
    return {
        "long_period_sign": sign,
        "periods": by_period,
        "station_seconds_per_degree": stations,
        "residuals": residual,
    }


# --- held-out scores ----------------------------------------------------------------------


def scores(short_s: float) -> dict[str, Any]:
    band = BandConfig(short_period_s=short_s, long_period_s=150.0)
    config = registered.CONFIG.model_copy(update={"band": band})
    registered.band = lambda _event: config
    chosen = {e: c for e, c in channels().items() if raw.EVENTS[e]["tier"] == "A"}
    training = [d for d in narrow_rows() if raw.EVENTS[d.event_id]["tier"] == "A"]
    out: dict[str, Any] = {"band_s": [short_s, 150.0], "channels": chosen, "folds": {}}
    for fold in ("event", "region"):
        table: dict[str, dict[str, Any]] = {
            m: {"score": {}, "shift_s": {}, "gain": {}, "by_channel": {}} for m in METHODS
        }
        for event_id, picked in chosen.items():
            region = raw.EVENTS[event_id]["region"]
            seen = [
                d for d in training
                if d.event_id != event_id and (fold == "event" or d.region != region)
            ]  # fmt: skip
            windows = [AXIS.slice(signal_window(x)) for _, _, x in picked]
            data = [registered.observed(event_id, s, registered.COMPONENT[w]) for s, w, _ in picked]
            for method in METHODS:
                corrected = []
                fitted = fit(method, seen, PERIODS) if method.endswith("phase_velocity") else None
                for s, w, x in picked:
                    index = "ZRT".index(registered.COMPONENT[w])
                    if method == "ak135f":
                        corrected.append(registered.traces(event_id, s, "ak135f_5s")[index])
                        continue
                    plain = registered.traces(event_id, s)[index]
                    if method == "none":
                        corrected.append(plain)
                    elif fitted is not None:
                        curve = fitted.at(s, registered.sector(s), w, x)
                        corrected.append(apply_delay(plain, 1.0, *curve))
                    else:
                        d = event_curve(event_id, s, w, method.endswith("reference"))
                        corrected.append(apply_delay(plain, 1.0, np.array(GDM), d))
                found = score_event(data, corrected, windows, dt=1.0)
                table[method]["score"][event_id] = found.score
                table[method]["shift_s"][event_id] = found.shift_s
                table[method]["gain"][event_id] = found.gain
                table[method]["by_channel"][event_id] = dict(
                    zip([f"{s}/{w}" for s, w, _ in picked], found.channel_vr, strict=True)
                )
        for method in METHODS:
            row = table[method]
            row["median_vr"] = float(np.median(list(row["score"].values())))
            row["gain_over_none"] = paired_gain(
                row["score"], table["none"]["score"], resamples=2000, seed=SEED
            )
            print(short_s, fold, method, round(row["median_vr"], 3), row["gain_over_none"])
        out["folds"][fold] = table
    return out


# --- what the delays do to a force --------------------------------------------------------


def test_channels(config: LfhConfig) -> list[StationChannel]:
    """The 28 channels of the sealed Langtang run: geometry only, no data."""
    path = raw.REPO / "reports/m2/langtang-lhende-2026.json"
    empty = np.zeros(config.n_window_samples)
    out = []
    for s in json.loads(path.read_text())["stations"]:
        network, station, location, channel = s["key"].split(".")
        out.append(
            StationChannel(
                s["key"], network, station, location, channel, s["component"], s["latitude"],
                s["longitude"], s["distance_deg"], s["azimuth_deg"], empty, empty, 1.0, True, 1.0,
                s["sensor_azimuth_deg"],
            )
        )  # fmt: skip
    return out


def true_force(config: LfhConfig, duration_s: float, bearing_deg: float) -> np.ndarray:
    """(up, north, east) in newtons: one sine cycle, plunging 30 degrees."""
    t = np.arange(config.n_source_samples) * config.dt_s - 60.0
    pulse = np.where((t >= 0) & (t <= duration_s), np.sin(2 * np.pi * t / duration_s), 0.0) * 2.0e11
    plunge, bearing = math.radians(30.0), math.radians(bearing_deg)
    direction = [
        -math.sin(plunge),
        math.cos(plunge) * math.cos(bearing),
        math.cos(plunge) * math.sin(bearing),
    ]
    return np.outer(direction, pulse)


Curves = dict[tuple[str, str], np.ndarray]  # (station, wave) -> delay at the GDM periods


class ForceTest:
    def __init__(self, short_s: float) -> None:
        band = BandConfig(short_period_s=short_s, long_period_s=150.0)
        base = raw.sealed_config()
        self.config = base.model_copy(update={"band": band})
        self.ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
        library = SyngineGreensLibrary(
            raw.REPO / "data/interim/greens", repo_root=raw.REPO, allow_network=False
        )
        self.cache = GreensCache(library, self.ledger, self.config)
        self.channels = test_channels(self.config)
        self.place = TrialLocation(*LANGTANG, 1000.0)
        self.kernels = kernels_for(self.channels, self.place, self.cache, {})

    def data(self, force: np.ndarray, curves: Curves, *, at_station: bool = False) -> list[Any]:
        """Records of `force`; `at_station` projects R and T on their direction of arrival."""
        out = []
        for channel, kernel in zip(self.channels, self.kernels, strict=True):
            greens = dict(self.cache.elementary(kernel.distance_deg, self.place.depth_m))
            for name in greens:
                curve = curves.get((channel.station_key, "love" if name[1] == "T" else "rayleigh"))
                if curve is not None:
                    greens[name] = apply_delay(greens[name], self.config.dt_s, np.array(GDM), curve)
            columns = rotate_to_zne(greens, kernel.azimuth_deg)
            if channel.component == "Z":
                rows = columns["Z"]
            else:
                bearing = math.radians(channel.horizontal_azimuth_deg)
                if at_station:
                    # M2 projects as if the wave still travelled along its azimuth at the source.
                    _, back = geocentric_distance_azimuth(
                        channel.latitude, channel.longitude, *LANGTANG
                    )
                    bearing += math.radians(kernel.azimuth_deg - (back + 180.0))
                rows = math.cos(bearing) * columns["N"] + math.sin(bearing) * columns["E"]
            block = design_matrix(
                rows, n_time=self.config.n_window_samples, n_basis=self.config.n_source_samples,
                stride=1, shift=self.config.greens_shift_samples, dt=self.config.dt_s,
            )  # fmt: skip
            series = block @ force.ravel()
            out.append(replace(channel, data=series, broadband=series))
        return out

    def recover(self, data: list[StationChannel], force: np.ndarray) -> dict[str, float]:
        weights = station_weights(data)
        kernels = [
            TraceKernel(k.key, k.component, c.data, k.kernels, weights[c.key], k.distance_deg,
                        k.azimuth_deg)
            for k, c in zip(self.kernels, data, strict=True)
        ]  # fmt: skip
        reg = self.config.regularisation
        found = invert(
            kernels, n_basis=self.config.n_source_samples, stride=1,
            shift=self.config.greens_shift_samples, dt=self.config.dt_s,
            zero_endpoints=reg.zero_endpoints, lambda_min=reg.lambda_min,
            lambda_max=reg.lambda_max, n_lambda=reg.n_lambda,
        )  # fmt: skip
        got = summarise(found.forces, dt=self.config.dt_s)
        want = summarise(force, dt=self.config.dt_s)
        a, b = found.forces[:, got.peak_index], force[:, want.peak_index]
        turn = math.degrees(math.atan2(a[2], a[1]) - math.atan2(b[2], b[1]))
        # A sine has two equal peaks of opposite sign; either is a correct answer.
        error = abs((turn + 90.0) % 180.0 - 90.0)
        return {
            "peak_ratio": got.peak_force_n / want.peak_force_n,
            "bearing_error_deg": error,
            "duration_ratio": got.duration_s / want.duration_s,
            "variance_reduction": found.variance_reduction,
        }


def digest(cases: list[dict[str, float]]) -> dict[str, float]:
    """The quantities the registered rules read, over all cases given."""
    r, b, d, v = (
        np.array([c[k] for c in cases])
        for k in ("peak_ratio", "bearing_error_deg", "duration_ratio", "variance_reduction")
    )
    wrong = (r < 0.67) | (r > 1.5) | (b > 30.0)
    return {
        "n": len(cases),
        "median_ratio": float(np.median(r)),
        "p05_ratio": float(np.percentile(r, 5)),
        "p95_ratio": float(np.percentile(r, 95)),
        "median_bearing_deg": float(np.median(b)),
        "p90_bearing_deg": float(np.percentile(b, 90)),
        "median_duration": float(np.median(d)),
        "median_vr": float(np.median(v)),
        "share_ratio_0.75_1.33": float(np.mean((r >= 0.75) & (r <= 1.33))),
        "share_ratio_0.67_1.5": float(np.mean((r >= 0.67) & (r <= 1.5))),
        "share_bearing_20": float(np.mean(b <= 20.0)),
        "share_refused": float(np.mean(v < 0.20)),
        "share_wrong": float(np.mean(wrong)),
        "share_wrong_passing_floor": float(np.mean(v[wrong] >= 0.20)) if wrong.any() else 0.0,
    }


def residual_curves() -> dict[str, list[tuple[str, np.ndarray]]]:
    """wave -> what GDM52 left unexplained, one curve per event and station.

    The event's median over stations and periods is removed: M2 solves for the source time.
    """
    left: dict[tuple[str, str, str], dict[float, float]] = defaultdict(dict)
    for r in json.loads((WORK / folder_name() / "delays.json").read_text())["residuals"]:
        if r["period_s"] <= 75.0:
            key = (r["event"], r["station"], r["wave"])
            left[key][r["period_s"]] = r["observed_s"] - r["gdm52_s"]
    level = {
        e: float(np.median([v for k, c in left.items() if k[0] == e for v in c.values()]))
        for e in {k[0] for k in left}
    }
    out: dict[str, list[tuple[str, np.ndarray]]] = defaultdict(list)
    for (e, _, w), c in left.items():
        if len(c) >= 4:
            p = sorted(c)
            out[w].append((e, np.interp(GDM, p, [c[x] - level[e] for x in p])))
    return out


def force(short_s: float) -> dict[str, Any]:
    test = ForceTest(short_s)
    keys = sorted({c.station_key for c in test.channels})
    place = {c.station_key: (c.latitude, c.longitude) for c in test.channels}
    prem: Curves = {}
    for s in keys:
        km = geocentric_distance_azimuth(*LANGTANG, *place[s])[0] * KM_PER_DEG
        for w in WAVES:
            prem[(s, w)] = gdm52_delay(LANGTANG, place[s], km, w, True)
    sources = [
        (length, bearing, true_force(test.config, length, bearing))
        for length in (60.0, 120.0)
        for bearing in range(0, 360, 45)
    ]

    def run(curves: Curves, **options: Any) -> list[dict[str, float]]:
        return [test.recover(test.data(f, curves, **options), f) for _, _, f in sources]

    out: dict[str, Any] = {
        "provenance": "synthetic", "band_s": [short_s, 150.0],
        "langtang_delay_s": {"/".join(k): dict(zip(map(str, GDM), v.tolist(), strict=True))
                             for k, v in prem.items()},
        "sweep_of_gdm52_delays": {}, "sweep_seconds_per_degree": {},
    }  # fmt: skip
    for scale in (0.0, 0.25, 0.5, 1.0, 1.5, 2.0):
        cases = run({k: scale * v for k, v in prem.items()})
        out["sweep_of_gdm52_delays"][f"{scale:g}"] = digest(cases)
        print(short_s, "scale", scale, out["sweep_of_gdm52_delays"][f"{scale:g}"], flush=True)
    for slope in range(7):
        cases = run(
            {k: np.full(len(GDM), slope * geocentric_distance_azimuth(*LANGTANG, *place[k[0]])[0])
             for k in prem}
        )  # fmt: skip
        out["sweep_seconds_per_degree"][f"{slope}"] = digest(cases)
    out["projection_at_source_azimuth"] = digest(run({}, at_station=True))
    print(short_s, "projection", out["projection_at_source_azimuth"], flush=True)
    rng = np.random.default_rng(SEED)
    pool = residual_curves()
    cases = []
    for i in range(100):
        curves = {k: pool[k[1]][rng.integers(len(pool[k[1]]))][1] for k in prem}
        for k in curves:
            if k[0] == "NK.KKN":  # 0.5 degrees away: no measured path is that short
                curves[k] = np.zeros(len(GDM))
        _, _, f = sources[i % len(sources)]
        cases.append(test.recover(test.data(f, curves), f))
    out["after_gdm52_100_draws"] = digest(cases)
    print(short_s, "residual", out["after_gdm52_100_draws"], flush=True)
    search = {}
    for length, bearing, f in (sources[1], sources[13]):
        data = test.data(f, prem)
        found = grid_search(
            data, centre_lat=LANGTANG[0], centre_lon=LANGTANG[1], config=test.config,
            cache=test.cache, weights=station_weights(data),
        )  # fmt: skip
        km = geocentric_distance_azimuth(
            *LANGTANG, found.best.location.latitude, found.best.location.longitude
        )[0] * KM_PER_DEG  # fmt: skip
        search[f"{length:g} s, bearing {bearing}"] = {
            "location_error_km": km, "variance_reduction": found.variance_reduction,
            "edge_of_grid_km": test.config.grid.half_width_km,
        }  # fmt: skip
    out["location_search_at_gdm52_delays"] = search
    print(short_s, search, flush=True)
    return out


def folder_name() -> str:
    return "explore" if AS_PLANNED else "explore_final"


def main() -> None:
    global WORK, AS_PLANNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("stage", choices=("delays", "scores", "force"))
    parser.add_argument("short_s", nargs="?", type=float, default=20.0)
    parser.add_argument("--as-planned", action="store_true", help="keep the polarity flag")
    args = parser.parse_args()
    AS_PLANNED = args.as_planned
    WORK = registered.WORK = args.work
    folder = WORK / folder_name()
    folder.mkdir(exist_ok=True)
    if args.stage == "delays":
        found, name = delays(), "delays"
    elif args.stage == "scores":
        found, name = scores(args.short_s), f"scores_{args.short_s:g}"
    else:
        found, name = force(args.short_s), f"force_{args.short_s:g}"
    (folder / f"{name}.json").write_text(json.dumps(found, indent=1))


WORK = Path()
AS_PLANNED = False

if __name__ == "__main__":
    main()
