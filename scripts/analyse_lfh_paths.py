"""Turn the measurements of the path calibration into a table, held-out scores and a verdict.

    python scripts/analyse_lfh_paths.py --work DIR scores [VARIANT ...]   # one JSON per variant
    python scripts/analyse_lfh_paths.py --work DIR table                  # calibration table

`--work` is the directory `measure_lfh_paths.py` filled. Variants are the registered robustness
checks; `main` is the analysis itself.
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict
from functools import cache
from pathlib import Path
from typing import Any

import measure_lfh_paths as raw
import numpy as np

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import BandConfig
from serac.models.lfh.paths.correct import (
    WAVES,
    Delay,
    PhaseVelocityMaps,
    apply_delay,
    fit,
    read_gdm52,
    relative_delays,
    sector_of,
)
from serac.models.lfh.paths.decide import Evidence, Verdict, judge, paired_gain, score_event
from serac.models.lfh.paths.measure import (
    KM_PER_DEG,
    align,
    band_filter,
    combine,
    signal_window,
)
from serac.models.lfh.paths.protocol import azimuth_deg, distance_deg
from serac.models.lfh.paths.records import AXIS

P = raw.PROTOCOL
RULES = P["decision_rules"]
ORDER: list[str] = P["methods"]["complexity_order"]
PERIODS = [float(p) for p in P["data"]["bands"]["narrow"]["centre_periods_s"]]
GDM_PERIODS = [p for p in PERIODS if p >= 25.0]
CONFIG = raw.sealed_config()
SITE = P["events"]["rules"]["reference_site"]
SEED = 20261224
WAVE = {"Z": "rayleigh", "T": "love"}
COMPONENT = {"rayleigh": "Z", "love": "T"}

VARIANTS: dict[str, dict[str, Any]] = {
    "main": {},
    "no_margin_events": {"drop": [e for e, v in raw.EVENTS.items() if v["contamination_margin"]]},
    "snr_8": {"snr": 8.0},
    "no_single_tensor_events": {"drop": ["us10005j6b", "us7000l8p5"]},
    "relocated": {"relocate": True},
    "rayleigh_only": {"waves": ("rayleigh",)},
    "with_tier_b": {"tier_b": True},
    "registered_noise": {"snr_key": "snr_registered"},
}


# --- measurements -------------------------------------------------------------------------


@cache
def rows() -> list[dict[str, Any]]:
    out = []
    for event_id in raw.EVENTS:
        path = WORK / "measured" / f"{event_id}.json"
        if path.exists():
            out += json.loads(path.read_text())
    return out


@cache
def station_places() -> dict[str, tuple[float, float]]:
    """Coordinates of every station, from the metadata text the pool queries returned."""
    out = {}
    for event_id in raw.EVENTS:
        for line in (raw.RAW / f"stations/pool_{event_id}.txt").read_text().splitlines():
            if not line.startswith("#") and line.strip():
                f = line.split("|")
                out[f"{f[0].strip()}.{f[1].strip()}"] = (float(f[4]), float(f[5]))
    return out


@cache
def sector(station: str) -> str:
    if station in raw.PRIMARY:
        return str(raw.PRIMARY[station]["sector"])
    place = station_places()[station]
    site = (SITE["latitude"], SITE["longitude"])
    return sector_of(distance_deg(*site, *place), azimuth_deg(*site, *place))


def far(station: str) -> bool:
    return station in raw.PRIMARY and sector(station) != "near"


@cache
def health() -> dict[str, dict[str, Any]]:
    """The registered station flags. They read the records, never the fit of a correction."""
    out: dict[str, dict[str, Any]] = {}
    broad = [r for r in rows() if r["period_s"] is None]
    for station in sorted({r["station"] for r in broad}):
        mine = [r for r in broad if r["station"] == station]
        info: dict[str, Any] = {}
        offsets = [
            r["radial_offset_deg"]
            for r in mine
            if r["component"] == "Z" and r["radial_offset_deg"] is not None
        ]
        info["polarisation_events"] = len(offsets)
        if offsets:
            a = np.radians(offsets)
            centre = math.degrees(math.atan2(np.median(np.sin(a)), np.median(np.cos(a))))
            wrapped = (np.array(offsets) - centre + 180.0) % 360.0 - 180.0
            info["radial_offset_deg"] = centre + float(np.median(wrapped))
            info["radial_offset_iqr_deg"] = float(np.subtract(*np.percentile(wrapped, [75, 25])))
            info["misoriented"] = (
                len(offsets) >= 3
                and abs(info["radial_offset_deg"]) > 20.0
                and info["radial_offset_iqr_deg"] < 15.0
            )
        else:
            info["misoriented"] = False
        info["reversed"] = [
            c
            for c in "ZRT"
            if sum(
                r["component"] == c
                and r["snr"] >= 5.0
                and r["most_negative"] < -0.7
                and -r["most_negative"] > r["correlation"]
                for r in mine
            )
            >= 3
        ]
        out[station] = info
    return out


def usable(r: dict[str, Any], snr: float, snr_key: str) -> bool:
    """Whether a delay passes every rule at this signal-to-noise threshold."""
    flags = health()[r["station"]]
    return (
        r["delay_s"] is not None
        and r[snr_key] >= snr
        and not [x for x in r["failed"] if x != "signal to noise"]
        and not r["excluded"]
        and r["component"] not in flags["reversed"]
        and not (flags["misoriented"] and r["component"] != "Z")
    )


def dataset(options: dict[str, Any]) -> tuple[list[Delay], list[str]]:
    """Usable delays on Z and T, and the retained events of the variant."""
    snr, key = options.get("snr", 5.0), options.get("snr_key", "snr")
    waves = options.get("waves", WAVES)
    good = [
        r for r in rows()
        if r["event_id"] not in options.get("drop", []) and r["component"] in WAVE
        and usable(r, snr, key)
    ]  # fmt: skip
    broad = {
        (r["event_id"], r["station"], r["component"]): r for r in good if r["period_s"] is None
    }
    narrow: dict[tuple[str, str, str], dict[float, float]] = defaultdict(dict)
    for r in good:
        if r["period_s"] is not None:
            narrow[(r["event_id"], r["station"], r["component"])][r["period_s"]] = r["delay_s"]
    vertical: dict[str, set[str]] = defaultdict(set)
    for event_id, station, component in broad:
        if component == "Z" and station in raw.PRIMARY:
            vertical[event_id].add(station)
    retained = [e for e in raw.EVENTS if len(vertical[e]) >= 3]
    delays = [
        Delay(
            e, raw.EVENTS[e]["region"], s, sector(s), WAVE[c], r["distance_deg"],
            r["azimuth_deg"], r["delay_s"], s in raw.PRIMARY, narrow[(e, s, c)],
        )
        for (e, s, c), r in broad.items() if e in retained and WAVE[c] in waves
    ]  # fmt: skip
    if options.get("relocate"):
        delays = relocated(delays)
    return delays, retained


def relocated(delays: list[Delay]) -> list[Delay]:
    """Delays with a time and a two-component relocation per event taken out.

    Damped least squares: priors of 2 s and 10 km, as registered; station terms are free. The
    relocation moves a delay by its projection on the direction to the station over 3.5 km/s.
    """
    primary = [d for d in delays if d.primary and raw.EVENTS[d.event_id]["tier"] == "A"]
    if not primary:
        return delays
    events = sorted({d.event_id for d in primary})
    terms = sorted({(d.station, d.wave) for d in primary})
    n = len(terms) + 3 * len(events)
    lines, right = [], []
    sigma = 3.0
    for d in primary:
        row = np.zeros(n)
        row[terms.index((d.station, d.wave))] = 1.0
        k = len(terms) + 3 * events.index(d.event_id)
        a = math.radians(d.azimuth_deg)
        row[k : k + 3] = 1.0, -math.cos(a) / 3.5, -math.sin(a) / 3.5
        lines.append(row / sigma)
        right.append(d.delay_s / sigma)
    for k in range(len(events)):
        for j, prior in enumerate((2.0, 10.0, 10.0)):
            row = np.zeros(n)
            row[len(terms) + 3 * k + j] = 1.0 / prior
            lines.append(row)
            right.append(0.0)
    solution = np.linalg.lstsq(np.array(lines), np.array(right), rcond=None)[0]
    out = []
    for d in delays:
        if d.event_id not in events:
            out.append(d)
            continue
        k = len(terms) + 3 * events.index(d.event_id)
        t, north, east = solution[k : k + 3]
        a = math.radians(d.azimuth_deg)
        move = float(t - (north * math.cos(a) + east * math.sin(a)) / 3.5)
        out.append(
            Delay(
                d.event_id, d.region, d.station, d.sector, d.wave, d.distance_deg, d.azimuth_deg,
                d.delay_s - move, d.primary, {p: v - move for p, v in d.narrow.items()},
            )
        )  # fmt: skip
    return out


# --- synthetics under each method ---------------------------------------------------------


@cache
def records(event_id: str) -> dict[str, Any]:
    return raw.load_records(WORK, event_id)


@cache
def band(event_id: str) -> Any:
    """M2's band; 40-150 s for tier B (reading 11)."""
    if raw.EVENTS[event_id]["tier"] == "A":
        return CONFIG
    return CONFIG.model_copy(update={"band": BandConfig(short_period_s=40.0, long_period_s=150.0)})


@cache
def traces(event_id: str, station: str, model: str = "prem_a_20s") -> np.ndarray:
    """(Z, R, T) synthetic of the nominal source, broadband, on the record's axis."""
    meta, _ = records(event_id)[station]
    nominal = raw.nominal_product(event_id)
    request = raw.requests_for(WORK, event_id)[(model, nominal["depth_km"])]  # type: ignore[index]
    ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
    elementary = raw.library().get(request, ledger).at(meta["distance_deg"])
    zrt = combine(
        AXIS.place(elementary), nominal["tensor_nm_rr_tt_pp_rt_rp_tp"], meta["azimuth_deg"]
    )
    return band_filter(zrt, dt=1.0, config=band(event_id), period_s=None)


@cache
def observed(event_id: str, station: str, component: str) -> np.ndarray:
    _, data = records(event_id)[station]
    return band_filter(data[component], dt=1.0, config=band(event_id), period_s=None)


@cache
def maps() -> PhaseVelocityMaps:
    return read_gdm52(raw.RAW / "gdm52", GDM_PERIODS)


@cache
def synthetic_slowness() -> dict[tuple[str, float], float]:
    """Phase slowness of prem_a_20s itself, s/km, from its own traces at two distances."""
    out = {}
    request = raw.requests_for(WORK, "us60008clh")[("prem_a_20s", 15.0)]
    ledger = JsonlManifestLedger(raw.REPO / "data/manifest.jsonl")
    green = raw.library().get(request, ledger)
    options = [d for d in request.distances_deg if d >= 6.0]
    near, away = min(options), max(options)
    km = (away - near) * KM_PER_DEG
    for wave, index, letter, suffix in (("rayleigh", 0, "R", 1), ("love", 9, "L", 0)):
        for period in GDM_PERIODS:
            name = raw.RAW / f"gdm52/{letter}{period:03.0f}_{suffix}_GDM52.pix.gz"
            guess = km / _reference_velocity(name)
            a, b = (
                band_filter(AXIS.place(green.at(d)[index]), dt=1.0, config=CONFIG, period_s=period)
                for d in (near, away)
            )
            window = AXIS.slice(signal_window(away, period))
            found = align(b, a, window, dt=1.0, centre_s=guess, half_range_s=period / 2)
            assert found.delay_s is not None
            out[(wave, period)] = found.delay_s / km
    return out


def _reference_velocity(path: Path) -> float:
    import gzip

    for line in gzip.decompress(path.read_bytes()).decode("ascii").splitlines()[:10]:
        if "PVEL0" in line:
            return float(line.split(":")[1])
    raise ValueError(path)


def gdm52_curve(event_id: str, station: str, wave: str) -> tuple[np.ndarray, np.ndarray]:
    """Delay at 20 s to 125 s; the slowness perturbation at 25 s is held down to 20 s."""
    event = raw.EVENTS[event_id]
    meta, _ = records(event_id)[station]
    km = meta["distance_deg"] * KM_PER_DEG
    source = (event["latitude"], event["longitude"])
    delay = [
        km
        * (
            maps().path_slowness(wave, p, source, station_places()[station])
            - synthetic_slowness()[(wave, p)]
        )
        for p in GDM_PERIODS
    ]
    return np.array(GDM_PERIODS), np.array(delay)


Predict = Callable[[Delay], tuple[np.ndarray, np.ndarray]]


@cache
def _corrected(event_id: str, station: str, wave: str, key: tuple[Any, ...]) -> tuple[Any, float]:
    """The corrected synthetic and the delay it now carries, as the measurement would read it."""
    index = "ZRT".index(COMPONENT[wave])
    plain = traces(event_id, station)[index]
    moved = (
        traces(event_id, station, "ak135f_5s")[index]
        if key == ("ak135f",)
        else apply_delay(plain, 1.0, np.array(key[0]), np.array(key[1]))
    )
    meta, _ = records(event_id)[station]
    window = AXIS.slice(signal_window(meta["distance_deg"]))
    seen = align(moved, plain, window, dt=1.0).delay_s
    return moved, float("nan") if seen is None else seen


def corrected(d: Delay, method: str, predict: Predict | None) -> tuple[np.ndarray, float]:
    if method == "none":
        return traces(d.event_id, d.station)["ZRT".index(COMPONENT[d.wave])], 0.0
    if method == "ak135f":
        found = _corrected(d.event_id, d.station, d.wave, ("ak135f",))
    else:
        assert predict is not None
        periods, delays = predict(d)
        key = (tuple(np.round(periods, 6)), tuple(np.round(delays, 4)))
        found = _corrected(d.event_id, d.station, d.wave, key)
    return found


def predictor(method: str, training: list[Delay]) -> Predict | None:
    if method in ("none", "ak135f"):
        return None
    if method == "gdm52":
        return lambda d: gdm52_curve(d.event_id, d.station, d.wave)
    found = fit(method, training, PERIODS)
    return lambda d: found.at(d.station, d.sector, d.wave, d.distance_deg)


# --- one variant --------------------------------------------------------------------------


def held_out(
    delays: list[Delay], retained: list[str], fold: str, scope: str | None
) -> dict[str, dict[str, Any]]:
    """method -> per-event scores and residuals, each event predicted without its fold."""
    out: dict[str, dict[str, Any]] = {m: {"score": {}, "plain": {}, "channels": {}, "residual": {},
                                          "shift": {}, "gain": {}} for m in ORDER}  # fmt: skip
    fitting = [d for d in delays if raw.EVENTS[d.event_id]["tier"] == "A"]
    for event_id in retained:
        region = raw.EVENTS[event_id]["region"]
        training = [
            d for d in fitting
            if d.event_id != event_id and (fold == "event" or d.region != region)
        ]  # fmt: skip
        scored = [
            d for d in delays
            if d.event_id == event_id and d.primary and scope in (None, d.sector)
        ]  # fmt: skip
        if not scored:
            continue
        windows = [AXIS.slice(signal_window(d.distance_deg)) for d in scored]
        data = [observed(event_id, d.station, COMPONENT[d.wave]) for d in scored]
        for method in ORDER:
            predict = predictor(method, training)
            pairs = [corrected(d, method, predict) for d in scored]
            synthetic = [s for s, _ in pairs]
            free = score_event(data, synthetic, windows, dt=1.0)
            plain = score_event(data, synthetic, windows, dt=1.0, free=False)
            names = [f"{d.station}/{d.wave}" for d in scored]
            store = out[method]
            store["score"][event_id] = free.score
            store["shift"][event_id] = free.shift_s
            store["gain"][event_id] = free.gain
            store["plain"][event_id] = plain.score
            store["channels"][event_id] = dict(zip(names, free.channel_vr, strict=True))
            left = {
                n: d.delay_s - moved for n, d, (_, moved) in zip(names, scored, pairs, strict=True)
            }
            for wave in WAVES:
                group = {n: v for n, v in left.items() if n.endswith(wave)}
                if len(group) >= 3:
                    middle = float(np.median(list(group.values())))
                    store["residual"] |= {f"{event_id}/{n}": v - middle for n, v in group.items()}
    return out


def summarise(
    delays: list[Delay], retained: list[str], options: dict[str, Any], scope: str | None
) -> tuple[Evidence, dict[str, Any]]:
    tier_a = [e for e in retained if raw.EVENTS[e]["tier"] == "A"]
    aggregate = retained if options.get("tier_b") else tier_a
    calibration = [d for d in delays if d.event_id in tier_a and d.primary]
    inside = [d for d in calibration if far(d.station) and scope in (None, d.sector)]
    relative = relative_delays(calibration)
    mine = {k: v for k, v in relative.items() if far(k[1]) and scope in (None, sector(k[1]))}
    size = np.abs(list(mine.values()))

    events_at: dict[str, set[str]] = defaultdict(set)
    for d in inside:
        events_at[d.station].add(d.event_id)
    counts: dict[str, int] = {"northwest": 0, "southeast": 0}
    for station, seen in events_at.items():
        if len(seen) >= 3:
            counts[sector(station)] += 1

    narrow: dict[float, float] = {}
    table: dict[float, dict[str, float]] = {}
    for period in PERIODS:
        at_period = [
            Delay(d.event_id, d.region, d.station, d.sector, d.wave, d.distance_deg,
                  d.azimuth_deg, d.narrow[period])
            for d in calibration if period in d.narrow
        ]  # fmt: skip
        values = [
            abs(v)
            for k, v in relative_delays(at_period).items()
            if far(k[1]) and scope in (None, sector(k[1]))
        ]
        if values:
            table[period] = {
                "n": len(values),
                "median_over_period": float(np.median(values)) / period,
                "p90_over_period": float(np.percentile(values, 90)) / period,
            }
            if period >= 25.0 and len(values) >= 20:
                narrow[period] = table[period]["median_over_period"]

    scatter = {}
    for station, wave in {(s, w) for _, s, w in mine}:
        v = [x for (_, s, w), x in mine.items() if (s, w) == (station, wave)]
        if len(v) >= 3:
            scatter[f"{station}/{wave}"] = 1.4826 * float(np.median(np.abs(v - np.median(v))))

    wanted = options.get("waves", WAVES)
    short = [
        r for r in rows()
        if r["period_s"] is not None and r["period_s"] <= 30.0 and r["component"] in WAVE
        and WAVE[r["component"]] in wanted and far(r["station"])
        and scope in (None, sector(r["station"])) and r["event_id"] in tier_a and not r["failed"]
    ]  # fmt: skip
    ambiguous = [r for r in short if any("cycle" in x or "chain" in x for x in r["excluded"])]

    loeo = held_out(delays, aggregate, "event", scope)
    loro = held_out(delays, aggregate, "region", scope)
    methods: dict[str, dict[str, Any]] = {}
    resamples = 2000
    for name in ORDER[1:]:
        one = paired_gain(
            loeo[name]["score"], loeo["none"]["score"], resamples=resamples, seed=SEED
        )
        two = paired_gain(
            loro[name]["score"], loro["none"]["score"], resamples=resamples, seed=SEED
        )
        far_left = [abs(v) for k, v in loro[name]["residual"].items() if far(k.split("/")[1])]
        methods[name] = {
            "loeo_vr": _median(loeo[name]["score"].values()),
            "loeo_gain": one["median"], "loeo_p05": one["p05"], "loeo_p95": one["p95"],
            "loro_vr": _median(loro[name]["score"].values()),
            "loro_gain": two["median"], "loro_p05": two["p05"], "loro_p95": two["p95"],
            "loro_median_abs_s": _median(far_left),
            "loro_p90_abs_s": float(np.percentile(far_left, 90)) if far_left else None,
            "near": near_fold(loro, name),
        }  # fmt: skip
    versus = {}
    for i, simple in enumerate(ORDER[1:], 1):
        for name in ORDER[i + 1 :]:
            g = paired_gain(
                loeo[name]["score"], loeo[simple]["score"], resamples=resamples, seed=SEED
            )
            if g["median"] is not None and g["p05"] is not None:
                versus[(name, simple)] = (float(g["median"]), float(g["p05"]))
    evidence = Evidence(
        retained_tier_a=len(tier_a),
        regions=len({raw.EVENTS[e]["region"] for e in tier_a}),
        far_stations_with_3_events=counts,
        ambiguous_share=len(ambiguous) / len(short) if short else None,
        p90_abs_relative_s=float(np.percentile(size, 90)) if size.size else None,
        median_abs_relative_s=float(np.median(size)) if size.size else None,
        narrow_median_over_period=narrow,
        scatter_s=scatter,
        station_amplitude={
            k: v for k, v in amplitudes(tier_a).items() if far(k.split("/")[0])
            and scope in (None, sector(k.split("/")[0]))
        },
        loeo_none_vr=_median(loeo["none"]["score"].values()),
        methods=methods,
        versus=versus,
    )  # fmt: skip
    detail = {
        "events_per_far_station": {s: len(v) for s, v in sorted(events_at.items())},
        "none_loro_vr": _median(loro["none"]["score"].values()),
        "periods": table,
        "n_far_relative": int(size.size),
        "leave_one_event_out": loeo,
        "leave_one_region_out": loro,
    }
    return evidence, detail


def near_fold(loro: dict[str, dict[str, Any]], name: str) -> dict[str, float] | None:
    """The one retained tier-A event near Langtang, if three primary stations scored it."""
    events = [e for e in loro[name]["score"] if raw.EVENTS[e]["region"] == "near"
              and raw.EVENTS[e]["tier"] == "A"]  # fmt: skip
    if not events:
        return None
    gains, left = [], []
    for e in events:
        channels = loro[name]["channels"][e]
        if len({c.split("/")[0] for c in channels}) < 3:
            return None
        gains += [v - loro["none"]["channels"][e][c] for c, v in channels.items()]
        left += [abs(v) for k, v in loro[name]["residual"].items() if k.startswith(e)]
    if not left:
        return None
    return {
        "share_improved": float(np.mean([g > 0 for g in gains])),
        "median_abs_s": float(np.median(left)),
    }


def amplitudes(events: list[str]) -> dict[str, float]:
    """station/wave -> median ratio after removing each event's median, three events or more."""
    good = [
        r for r in rows()
        if r["event_id"] in events and r["period_s"] is None and r["component"] in WAVE
        and usable(r, 5.0, "snr") and r["amplitude_stable"] and r["station"] in raw.PRIMARY
    ]  # fmt: skip
    values: dict[str, list[float]] = defaultdict(list)
    for event_id in events:
        for component, wave in WAVE.items():
            group = [r for r in good if (r["event_id"], r["component"]) == (event_id, component)]
            if len(group) < 3:
                continue
            middle = np.median([math.log(r["amplitude_ratio"]) for r in group])
            for r in group:
                values[f"{r['station']}/{wave}"].append(math.log(r["amplitude_ratio"]) - middle)
    return {k: math.exp(float(np.median(v))) for k, v in sorted(values.items()) if len(v) >= 3}


def _median(values: Any) -> float | None:
    found = list(values)
    return float(np.median(found)) if found else None


def scores(names: list[str]) -> None:
    out = WORK / "scores"
    out.mkdir(exist_ok=True)
    for name in names:
        options = VARIANTS[name]
        delays, retained = dataset(options)
        document: dict[str, Any] = {"variant": name, "retained": retained, "scopes": {}}
        for scope in (None, "northwest", "southeast"):
            evidence, detail = summarise(delays, retained, options, scope)
            verdict: Verdict = judge(evidence, ORDER, RULES, scope)
            shown = asdict(evidence)
            shown["versus"] = {" over ".join(k): v for k, v in evidence.versus.items()}
            document["scopes"][scope or "overall"] = {
                "evidence": shown, "detail": detail, "verdict_without_force_test": asdict(verdict),
            }  # fmt: skip
            print(name, scope or "overall", verdict.verdict, verdict.reasons[:4], flush=True)
        (out / f"{name}.json").write_text(json.dumps(document, indent=1))


def main() -> None:
    global WORK
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("stage", choices=("scores",))
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    WORK = args.work
    scores(args.names or list(VARIANTS))


WORK = Path()

if __name__ == "__main__":
    main()
