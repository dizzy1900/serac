"""Exploratory analysis of the path calibration: designed after the measurements were seen.

    python scripts/explore_lfh_paths.py --work DIR delays|phase
    python scripts/explore_lfh_paths.py --work DIR scores|force SHORTEST_PERIOD_S

The registered analysis is `analyse_lfh_paths.py`. Nothing here can return a registered verdict;
the plan, and what had been seen when it was made, is in `reports/lfh_paths/DEVIATIONS.md`.
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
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
#: Where the velocity GDM52 is compared with comes from. `modes` is the one to use; the others are
#: the two the first version of this analysis used, kept to show what the choice changes.
REFERENCES = {
    "gdm52": "modes",
    "gdm52_printed_reference": "printed",
    "gdm52_two_distance_reference": "two_distances",
}
METHODS = (
    "none", "ak135f", *REFERENCES, "gdm52_one_average_curve", "gdm52_reversed_sign",
    "regional_phase_velocity", "sector_phase_velocity",
)  # fmt: skip
LANGTANG = (28.2710, 85.5150)
SEED = 20261224


@cache
def reference_slowness(source: str = "modes") -> dict[tuple[str, float], float]:
    """Phase slowness GDM52 is compared with, s/km. See `reference_lfh_paths.py`."""
    if source == "two_distances":
        return registered.synthetic_slowness()
    rows = json.loads((raw.REPO / "reports/lfh_paths/synthetic_reference.json").read_text())["rows"]
    column = {"modes": "phase_velocity_km_s", "printed": "printed_in_gdm52_km_s"}[source]
    return {(w, p): 1.0 / rows[f"{w}/{p:g}"][column] for w in WAVES for p in GDM}


def gdm52_delay(
    source: tuple[float, float],
    station: tuple[float, float],
    km: float,
    wave: str,
    reference: str = "modes",
) -> np.ndarray:
    base = reference_slowness(reference)
    return np.array(
        [km * (registered.maps().path_slowness(wave, p, source, station) - base[(wave, p)])
         for p in GDM]
    )  # fmt: skip


def event_curve(event_id: str, station: str, wave: str, reference: str = "modes") -> np.ndarray:
    event = raw.EVENTS[event_id]
    meta, _ = registered.records(event_id)[station]
    return gdm52_delay(
        (event["latitude"], event["longitude"]),
        registered.station_places()[station],
        meta["distance_deg"] * KM_PER_DEG,
        wave,
        reference,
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
        curve = event_curve(event_id, station, registered.WAVE[component])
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
    """Channels left out: a median below 0.5 in `long_period_sign` over three values or more.

    0.5 is a lag of a sixth of a cycle. The rule was once "below zero", which misses a channel that
    is a quarter of a cycle out: see DEVIATIONS.md, "after review".
    """
    if AS_PLANNED:
        return frozenset((s, c) for s, h in registered.health().items() for c in h["reversed"])
    return frozenset(
        k for k, v in long_period_sign().items() if len(v) >= 3 and float(np.median(v)) < 0.5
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
                for name, reference in REFERENCES.items():
                    predicted = np.array(
                        [event_curve(d.event_id, d.station, wave, reference)[GDM.index(p)]
                         for d in mine]
                    )  # fmt: skip
                    left = np.array([d.narrow[p] for d in mine]) - predicted
                    entry[f"{name}_s"] = quantiles(predicted)
                    entry[f"observed_minus_{name}_s"] = quantiles(left)
                    if reference == "modes":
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
    # GDM52 with its geography removed: the mean excess slowness over the scored paths.
    average = {
        w: np.mean(
            [event_curve(e, s, w) / (x * KM_PER_DEG)
             for e, c in chosen.items() for s, wave, x in c if wave == w], axis=0
        )
        for w in WAVES
    }  # fmt: skip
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
                        if method == "gdm52_one_average_curve":
                            d = average[w] * x * KM_PER_DEG
                        elif method == "gdm52_reversed_sign":
                            d = -event_curve(event_id, s, w)
                        else:
                            d = event_curve(event_id, s, w, REFERENCES[method])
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


# --- a station whose lag is a phase and not a time ----------------------------------------


def phase_lags() -> dict[str, Any]:
    """Observed minus GDM52 delay as a phase, per station and component, at 40 to 100 s.

    A clock error is the same number of seconds at every period; a wrong response or a channel that
    carries another direction of motion is the same number of degrees. Correlation and station flags
    play no part here, so that a faulty station is seen.
    """
    periods = (40.0, 45.0, 50.0, 60.0, 75.0, 100.0)
    found: dict[str, dict[str, dict[float, tuple[float, float]]]] = defaultdict(dict)
    for r in registered.rows():
        if (
            r["period_s"] in periods
            and r["component"] in registered.WAVE
            and r["station"] in raw.PRIMARY
            and r["snr"] >= 5.0
            and r["node_ratio"] >= 0.3
            and r["delay_s"] is not None
            and raw.EVENTS[r["event_id"]]["tier"] == "A"
        ):
            p, wave = r["period_s"], registered.WAVE[r["component"]]
            late = r["delay_s"] - event_curve(r["event_id"], r["station"], wave)[GDM.index(p)]
            degrees = (late / p * 360.0 + 180.0) % 360.0 - 180.0
            key = f"{r['station']}/{r['component']}"
            found[key].setdefault(r["event_id"], {})[p] = (degrees, r["amplitude_ratio"])
    out: dict[str, Any] = {}
    for key, events in sorted(found.items()):
        rows = {e: c for e, c in events.items() if len(c) >= 4}
        if not rows:
            continue
        nothing = (math.nan, math.nan)
        table = np.array([[c.get(p, nothing)[0] for p in periods] for c in rows.values()])
        size = np.array([[c.get(p, nothing)[1] for p in periods] for c in rows.values()])
        # Undo a jump of a whole turn inside a set of values that sits near +/- 180.
        middle = np.degrees(np.angle(np.nanmean(np.exp(1j * np.radians(table)))))
        table = middle + (table - middle + 180.0) % 360.0 - 180.0
        seen = ~np.isnan(table).all(axis=0)
        table, size = table[:, seen], size[:, seen]
        phase = np.nanmedian(table, axis=0)
        seconds = phase / 360.0 * np.array(periods)[seen]
        out[key] = {
            "events": list(rows),
            "period_s": np.array(periods)[seen].tolist(),
            "n": np.sum(~np.isnan(table), axis=0).tolist(),
            "median_lag_deg": phase.tolist(),
            "median_lag_s": seconds.tolist(),
            "lag_deg_by_event": {
                e: [None if math.isnan(v) else v for v in line]
                for e, line in zip(rows, table.tolist(), strict=True)
            },
            "median_amplitude_ratio": np.nanmedian(size, axis=0).tolist(),
        }
        print(key, len(rows), np.round(phase), np.round(seconds, 1), np.nanmedian(size, axis=0))
    return out


# --- what the delays do to a force --------------------------------------------------------


def test_channels(config: LfhConfig) -> list[StationChannel]:
    """The 28 channels of the Langtang run of config 0.2.1: geometry only, no data."""
    path = raw.REPO / "reports/m2/v0.2.1/multiband/langtang-lhende-2026.json"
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
        dt = self.config.dt_s
        got = summarise(found.forces, dt=dt)
        want = summarise(force, dt=dt)
        a, b = found.forces[:, got.peak_index], force[:, want.peak_index]
        turn = math.degrees(math.atan2(a[2], a[1]) - math.atan2(b[2], b[1]))
        # A sine has two equal peaks of opposite sign; either is a correct answer.
        error = abs((turn + 90.0) % 180.0 - 90.0)
        return {
            "peak_ratio": got.peak_force_n / want.peak_force_n,
            "bearing_error_deg": error,
            # M2's own duration: the span above 5 % of the peak. A small tail doubles it.
            "duration_5pct_ratio": got.duration_s / want.duration_s,
            "duration_half_peak_ratio": half_peak_span(found.forces) / half_peak_span(force),
            "duration_energy_ratio": energy_span(found.forces) / energy_span(force),
            "force_correlation": shape_match(found.forces, force),
            "variance_reduction": found.variance_reduction,
        }


def half_peak_span(force: np.ndarray) -> float:
    """Samples between the first and the last at half the peak or more."""
    size = np.linalg.norm(force, axis=0)
    above = np.nonzero(size >= 0.5 * size.max())[0]
    return float(above[-1] - above[0])


def energy_span(force: np.ndarray) -> float:
    """Samples between 5 % and 95 % of the running sum of the squared force."""
    share = np.cumsum(np.sum(force**2, axis=0))
    low, high = np.searchsorted(share / share[-1], (0.05, 0.95))
    return float(high - low)


def shape_match(found: np.ndarray, true: np.ndarray, reach: int = 60) -> float:
    """Best correlation of the two three-component histories over a shift of up to 60 samples."""
    norm = math.sqrt(float(np.sum(found**2) * np.sum(true**2)))
    padded = np.pad(found, ((0, 0), (reach, reach)))
    n = true.shape[1]
    return max(float(np.sum(padded[:, k : k + n] * true)) / norm for k in range(2 * reach + 1))


def with_noise(
    data: list[StationChannel], share: float, config: LfhConfig, rng: np.random.Generator
) -> list[StationChannel]:
    """Random noise in M2's band added to each channel, its RMS `share` times the signal's.

    `provenance: synthetic`. It is white before the filter, so it is kinder than real noise, which
    grows with period and is not independent between channels.
    """
    out = []
    for channel in data:
        n = channel.data.size
        noise = band_filter(rng.standard_normal(3 * n), dt=config.dt_s, config=config,
                            period_s=None)[n : 2 * n]  # fmt: skip
        noise *= share * math.sqrt(float(np.mean(channel.data**2) / np.mean(noise**2)))
        out.append(replace(channel, data=channel.data + noise, broadband=channel.data + noise))
    return out


def digest(cases: list[dict[str, float]]) -> dict[str, float]:
    """The quantities the registered rules read, over all cases given."""
    get = {k: np.array([c[k] for c in cases]) for k in cases[0]}
    r, b, v = get["peak_ratio"], get["bearing_error_deg"], get["variance_reduction"]
    wrong = (r < 0.67) | (r > 1.5) | (b > 30.0)
    return {
        "n": len(cases),
        "median_ratio": float(np.median(r)),
        "min_ratio": float(r.min()),
        "p05_ratio": float(np.percentile(r, 5)),
        "p95_ratio": float(np.percentile(r, 95)),
        "max_ratio": float(r.max()),
        "median_bearing_deg": float(np.median(b)),
        "p90_bearing_deg": float(np.percentile(b, 90)),
        "median_duration_5pct": float(np.median(get["duration_5pct_ratio"])),
        "median_duration_half_peak": float(np.median(get["duration_half_peak_ratio"])),
        "median_duration_energy": float(np.median(get["duration_energy_ratio"])),
        "median_force_correlation": float(np.median(get["force_correlation"])),
        "median_vr": float(np.median(v)),
        "min_vr": float(v.min()),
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


DURATIONS = (30.0, 60.0, 120.0)
BEARINGS = tuple(range(0, 360, 45))
#: Label of a set of delays -> (GDM52 reference, factor on the delays, noise share).
CONDITIONS: dict[str, tuple[str, float, float]] = {
    "no_delay": ("modes", 0.0, 0.0),
    "no_delay_noise_0.1": ("modes", 0.0, 0.1),
    "no_delay_noise_0.3": ("modes", 0.0, 0.3),
    "gdm52": ("modes", 1.0, 0.0),
    "gdm52_noise_0.1": ("modes", 1.0, 0.1),
    "gdm52_noise_0.3": ("modes", 1.0, 0.3),
    "gdm52_half": ("modes", 0.5, 0.0),
    "gdm52_twice": ("modes", 2.0, 0.0),
    "gdm52_printed_reference": ("printed", 1.0, 0.0),
}


def langtang_curves(test: ForceTest, reference: str) -> Curves:
    """What GDM52 predicts from Langtang to each station of the sealed run. Nothing measured."""
    place = {c.station_key: (c.latitude, c.longitude) for c in test.channels}
    return {
        (s, w): gdm52_delay(
            LANGTANG, at, geocentric_distance_azimuth(*LANGTANG, *at)[0] * KM_PER_DEG, w, reference
        )
        for s, at in sorted(place.items())
        for w in WAVES
    }


def force(short_s: float) -> dict[str, Any]:
    """Every row is kept apart by source duration: the error depends mainly on it."""
    test = ForceTest(short_s)
    sources = {
        length: [(b, true_force(test.config, length, b)) for b in BEARINGS] for length in DURATIONS
    }
    curves = {ref: langtang_curves(test, ref) for ref in ("modes", "printed")}
    out: dict[str, Any] = {
        "provenance": "synthetic", "band_s": [short_s, 150.0],
        "langtang_delay_s": {"/".join(k): dict(zip(map(str, GDM), v.tolist(), strict=True))
                             for k, v in curves["modes"].items()},
        "by_duration": {f"{length:g} s": {} for length in DURATIONS},
    }  # fmt: skip

    def note(length: float, name: str, cases: list[dict[str, float]]) -> None:
        row = digest(cases)
        out["by_duration"][f"{length:g} s"][name] = row
        keys = ("median_ratio", "share_wrong", "median_duration_half_peak",
                "median_duration_5pct", "median_force_correlation", "median_vr")  # fmt: skip
        print(short_s, length, name, *(round(row[k], 2) for k in keys), flush=True)

    rng = np.random.default_rng(SEED)
    for length, forces in sources.items():
        for name, (reference, scale, share) in CONDITIONS.items():
            delays = {k: scale * v for k, v in curves[reference].items()}
            cases = []
            for _, f in forces:
                data = test.data(f, delays)
                if share:
                    data = with_noise(data, share, test.config, rng)
                cases.append(test.recover(data, f))
            note(length, name, cases)
        cases = [test.recover(test.data(f, {}, at_station=True), f) for _, f in forces]
        note(length, "projection_at_source_azimuth", cases)
    pool = residual_curves()
    for length, forces in sources.items():
        cases = []
        for i in range(48):
            drawn = {k: pool[k[1]][rng.integers(len(pool[k[1]]))][1] for k in curves["modes"]}
            for k in drawn:
                if k[0] == "NK.KKN":  # 0.5 degrees away: no measured path is that short
                    drawn[k] = np.zeros(len(GDM))
            f = forces[i % len(forces)][1]
            cases.append(test.recover(test.data(f, drawn), f))
        note(length, "after_gdm52_48_draws", cases)
    search = {}
    for length, bearing in ((60.0, 45), (120.0, 225)):
        f = dict(sources[length])[bearing]
        data = test.data(f, curves["modes"])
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
    return "reviewed_as_planned" if AS_PLANNED else "reviewed"


def main() -> None:
    global WORK, AS_PLANNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("stage", choices=("delays", "phase", "scores", "force"))
    parser.add_argument("short_s", nargs="?", type=float, default=20.0)
    parser.add_argument("--as-planned", action="store_true", help="keep the polarity flag")
    args = parser.parse_args()
    AS_PLANNED = args.as_planned
    WORK = registered.WORK = args.work
    folder = WORK / folder_name()
    folder.mkdir(exist_ok=True)
    if args.stage == "delays":
        found, name = delays(), "delays"
    elif args.stage == "phase":
        found, name = phase_lags(), "phase"
    elif args.stage == "scores":
        found, name = scores(args.short_s), f"scores_{args.short_s:g}"
    else:
        found, name = force(args.short_s), f"force_{args.short_s:g}"
    (folder / f"{name}.json").write_text(json.dumps(found, indent=1))


WORK = Path()
AS_PLANNED = False

if __name__ == "__main__":
    main()
