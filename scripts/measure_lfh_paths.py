"""Prepare and measure the earthquake records of the path calibration, one event per call.

Runs `reports/lfh_paths/protocol.json` with the estimators in `serac.models.lfh.paths`.
Intermediate arrays go to `--work`, outside the repository; what is kept goes to
`reports/lfh_paths/`.

    python scripts/measure_lfh_paths.py --work DIR prepare EVENT...    # raw counts -> Z, R, T
    python scripts/measure_lfh_paths.py --work DIR synthetics          # network: Syngine
    python scripts/measure_lfh_paths.py --work DIR recovery EVENT...   # imposed delays
    python scripts/measure_lfh_paths.py --work DIR measure EVENT...
"""
# ruff: noqa: T201

from __future__ import annotations

import argparse
import json
import math
import warnings
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from serac.adapters.seismic.syngine_tensor import SyngineTensorLibrary, TensorModel, TensorRequest
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import LfhConfig, Seal
from serac.models.lfh.paths.measure import (
    Source,
    apparent_radial_offset,
    combine,
    measure_station,
    signal_window,
)
from serac.models.lfh.paths.protocol import AMENDED_PATH, load_protocol
from serac.models.lfh.paths.records import AXIS, path_config, prepare_record

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data/raw/lfh_paths"
GREENS = REPO / "data/interim/greens_tensor"
ENSEMBLE_DEPTHS_KM = (5.0, 10.0, 15.0, 25.0, 35.0)
DURATION_S = 1500.0

PROTOCOL = load_protocol(REPO, AMENDED_PATH)
EVENTS = {e["event_id"]: e for e in PROTOCOL["events"]["table"] if e["tier"] != "excluded"}
PRIMARY = {s["station"]: s for s in PROTOCOL["stations"]["primary"]}


def sealed_config() -> LfhConfig:
    """The seal of config 0.2.1, which the protocol names. M2's default is 0.1.0."""
    seal = Seal.model_validate_json((REPO / "reports/m2/v0.2.1/seal.json").read_text("utf-8"))
    expected = PROTOCOL["independence"]["allowed_from_those_events"]
    if seal.config_hash not in expected:
        raise SystemExit("the committed seal is not the one the protocol names")
    return seal.config


def record_files(event_id: str) -> dict[str, Path]:
    return {path.name.rsplit(".", 2)[0]: path for path in sorted((RAW / event_id).glob("*.mseed"))}


def prepare(work: Path, event_id: str) -> None:
    from obspy import read, read_inventory

    event, config = EVENTS[event_id], path_config(sealed_config())
    out = work / "records" / event_id
    out.mkdir(parents=True, exist_ok=True)
    log: dict[str, list[str]] = {}
    for station, path in record_files(event_id).items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            inventory = read_inventory(str(RAW / f"stations/{station}.xml"), format="STATIONXML")
        primary = PRIMARY.get(station)
        try:
            record, notes = prepare_record(
                read(str(path), format="MSEED"), inventory, event_id=event_id, station=station,
                origin_utc=datetime.fromisoformat(event["origin_time_utc"]),
                source_lat=event["latitude"], source_lon=event["longitude"], config=config,
                sealed_channels=primary["channels_in_sealed_langtang_run"] if primary else (),
            )  # fmt: skip
        except Exception as exc:
            log[station] = [f"could not be prepared: {type(exc).__name__}: {exc}"]
            continue
        if record is None:
            log[station] = ["LOST: no vertical survived preparation", *notes]
            continue
        log[station] = notes
        meta = {k: v for k, v in asdict(record).items() if k != "data"}
        np.savez(out / f"{station}.npz", meta=json.dumps(meta), **record.data)
    (out / "notes.json").write_text(json.dumps(log, indent=1))
    print(event_id, len(list(out.glob("*.npz"))), "records of", len(log))


def load_records(work: Path, event_id: str) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    out = {}
    for path in sorted((work / "records" / event_id).glob("*.npz")):
        with np.load(path, allow_pickle=False) as payload:
            meta = json.loads(str(payload["meta"]))
            out[meta["station"]] = (meta, {c: payload[c] for c in "ZRT" if c in payload.files})
    return out


def requests_for(work: Path, event_id: str) -> dict[tuple[str, float], TensorRequest]:
    """(model, depth in km) -> request, over every prepared station of the event."""
    distances = tuple(
        sorted({round(m["distance_deg"], 3) for m, _ in load_records(work, event_id).values()})
    )
    products = EVENTS[event_id]["moment_tensors"]
    nominal = nominal_product(event_id)["depth_km"]
    depths = sorted({*ENSEMBLE_DEPTHS_KM, *(p["depth_km"] for p in products)})
    wanted: list[tuple[TensorModel, float]] = [("prem_a_20s", d) for d in depths]
    wanted.append(("ak135f_5s", nominal))
    return {
        (model, depth): TensorRequest(model, depth * 1000.0, distances, duration_s=DURATION_S)
        for model, depth in wanted
    }


def nominal_product(event_id: str) -> dict[str, Any]:
    event = EVENTS[event_id]
    for product in event["moment_tensors"]:
        if product["product_code"] == event["nominal_tensor_product"]:
            return dict(product)
    raise SystemExit(f"{event_id}: nominal tensor product is not listed")


def library(*, network: bool = False) -> SyngineTensorLibrary:
    return SyngineTensorLibrary(GREENS, repo_root=REPO, allow_network=network, timeout=300.0)


def synthetics(work: Path) -> None:
    ledger = JsonlManifestLedger(REPO / "data/manifest.jsonl")
    jobs = [r for e in EVENTS for r in requests_for(work, e).values()]
    todo = [r for r in jobs if not library().cache_path(r).exists()]
    print(len(jobs), "tensor sets,", len(todo), "to fetch")

    def one(request: TensorRequest) -> int:
        lib = library(network=True)
        for attempt in range(4):
            try:
                lib.get(request, ledger)
                return lib.bytes_received
            except Exception as exc:
                print("retry", attempt, request.cache_key(), str(exc)[:150], flush=True)
        raise SystemExit(f"gave up on {request.cache_key()}")

    with ThreadPoolExecutor(3) as pool:
        total = 0
        for count, size in enumerate(pool.map(one, todo), 1):
            total += size
            print(count, f"{total / 1e6:.1f} MB", flush=True)


def sources(work: Path, event_id: str, station_deg: float) -> list[Source]:
    """Nominal first, then the nominal tensor at five depths, then the other tensor products."""
    lib = library()
    ledger = JsonlManifestLedger(REPO / "data/manifest.jsonl")
    sets = requests_for(work, event_id)

    def at(depth: float) -> np.ndarray:
        return lib.get(sets[("prem_a_20s", depth)], ledger).at(station_deg)

    nominal = nominal_product(event_id)
    tensor = tuple(nominal["tensor_nm_rr_tt_pp_rt_rp_tp"])
    out = [Source("nominal", tensor, at(nominal["depth_km"]))]
    out += [
        Source(f"nominal at {d:g} km", tensor, at(d), abs(d - nominal["depth_km"]) <= 10.0)
        for d in ENSEMBLE_DEPTHS_KM
    ]
    out += [
        Source(p["product_code"], tuple(p["tensor_nm_rr_tt_pp_rt_rp_tp"]), at(p["depth_km"]))
        for p in EVENTS[event_id]["moment_tensors"]
        if p["product_code"] != nominal["product_code"] or p["type"] != nominal["type"]
    ]
    return out


def measure(work: Path, event_id: str) -> None:
    config = sealed_config()
    rows: list[dict[str, Any]] = []
    for station, (meta, data) in load_records(work, event_id).items():
        distance, azimuth = meta["distance_deg"], meta["azimuth_deg"]
        if not 0.5 <= distance <= 20.0:
            continue
        members = sources(work, event_id, distance)
        found = measure_station(
            event_id=event_id, station=station, observed=data, axis=AXIS, sources=members,
            distance_deg=distance, azimuth_deg=azimuth, protocol=PROTOCOL, config=config,
        )  # fmt: skip
        offset = polarisation(data, distance, found)
        rows += [{**asdict(m), "passing": m.passing, "radial_offset_deg": offset} for m in found]
    out = work / "measured"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{event_id}.json").write_text(json.dumps(rows))
    print(event_id, len(rows), "measurements", sum(r["passing"] for r in rows), "pass")


def stitched_noise(station: str, trace: Any, n: int) -> np.ndarray:
    """`n` samples of real ground noise in counts: pre-event stretches of every earthquake record
    of this channel at this gain, cross-faded end to end and repeated when they run out."""
    from obspy import UTCDateTime, read

    rate = float(trace.stats.sampling_rate)
    fade = round(20 * rate)
    pieces = []
    for event_id, event in EVENTS.items():
        path = record_files(event_id).get(station)
        if path is None:
            continue
        origin = UTCDateTime(event["origin_time_utc"])
        for other in read(str(path), format="MSEED").select(id=trace.id):
            if other.stats.sampling_rate != rate:
                continue
            cut = other.slice(origin - 280, origin - 20)
            if cut.stats.npts >= 259 * rate and float(np.std(cut.data)) > 1.0:
                cut = cut.copy().detrend("linear")
                pieces.append(np.asarray(cut.data, dtype=float)[: round(259 * rate)])
    if not pieces:
        raise ValueError(f"{trace.id}: no pre-event noise")
    ramp = np.linspace(0.0, 1.0, fade)
    out = pieces[0].copy()
    index = 1
    while out.size < n:
        piece = pieces[index % len(pieces)]
        joined = out[-fade:] * np.sqrt(1 - ramp) + piece[:fade] * np.sqrt(ramp)
        out = np.concatenate([out[:-fade], joined, piece[fade:]])
        index += 1
    return out[:n]


def recovery(work: Path, event_id: str) -> None:
    """Labelled synthetic: PREM with a delay and a gain put in, on real noise, in raw counts.

    Everything between the digitiser and the table is exercised: response removal, decimation,
    rotation, windows, quality rules. `provenance: synthetic`; nothing is written under `data/`.
    """
    from obspy import Stream, UTCDateTime, read, read_inventory

    event, config = EVENTS[event_id], sealed_config()
    rng = np.random.default_rng([20261224, int(event_id[-6:], 36) % 2**31])
    origin = UTCDateTime(event["origin_time_utc"])
    rows = []
    for station, (meta, _) in load_records(work, event_id).items():
        if not 0.5 <= meta["distance_deg"] <= 20.0:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            inventory = read_inventory(str(RAW / f"stations/{station}.xml"), format="STATIONXML")
        members = sources(work, event_id, meta["distance_deg"])
        truth = {
            "rayleigh": (float(rng.uniform(-10, 30)), float(rng.uniform(0.6, 1.6))),
            "love": (float(rng.uniform(-10, 30)), float(rng.uniform(0.6, 1.6))),
        }
        rows_zrt = combine(members[0].elementary, members[0].tensor, meta["azimuth_deg"])
        stream = Stream()
        raw = read(str(record_files(event_id)[station]), format="MSEED")
        for key in meta["channels"]:
            trace = raw.select(id=key)[0].copy()
            rate = float(trace.stats.sampling_rate)
            n = round(1800 * rate) + 1
            trace.stats.starttime = origin - 300
            orientation = inventory.get_orientation(key, origin)
            counts = np.zeros(n)
            for index, wave in ((0, "rayleigh"), (1, "rayleigh"), (2, "love")):
                bearing = math.radians(float(orientation["azimuth"]) - meta["radial_deg"])
                share = [0.0, math.cos(bearing), math.sin(bearing)][index]
                if key.endswith("Z"):
                    share = 1.0 if index == 0 else 0.0
                delay, gain = truth[wave]
                times = np.arange(n) / rate - 300.0 - delay
                ground = rows_zrt[index]
                counts += share * gain * np.interp(times, np.arange(ground.size), ground, 0.0, 0.0)
            counts = to_counts(counts, rate, inventory.get_response(key, origin))
            trace.data = np.round(counts + stitched_noise(station, trace, n)).astype(np.int32)
            stream.append(trace)
        record, notes = prepare_record(
            stream, inventory, event_id=event_id, station=station,
            origin_utc=datetime.fromisoformat(event["origin_time_utc"]),
            source_lat=event["latitude"], source_lon=event["longitude"],
            config=path_config(config),
        )  # fmt: skip
        if record is None:
            print(event_id, station, "lost", notes)
            continue
        for m in measure_station(
            event_id=event_id, station=station, observed=record.data, axis=AXIS, sources=members,
            distance_deg=meta["distance_deg"], azimuth_deg=meta["azimuth_deg"],
            protocol=PROTOCOL, config=config,
        ):  # fmt: skip
            delay, gain = truth[m.wave]
            rows.append(
                {**asdict(m), "passing": m.passing, "true_delay_s": delay, "true_gain": gain}
            )
    out = work / "recovery"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{event_id}.json").write_text(json.dumps(rows))
    good = [r for r in rows if r["passing"]]
    error = np.array([r["delay_s"] - r["true_delay_s"] for r in good])
    ratio = np.array([r["amplitude_ratio"] / r["true_gain"] for r in good])
    print(
        event_id, len(good), "of", len(rows), "pass; delay error median",
        f"{np.median(error):+.2f}, |error| p90 {np.percentile(np.abs(error), 90):.2f}, max "
        f"{np.abs(error).max():.2f}; gain ratio {np.percentile(ratio, [5, 50, 95]).round(2)}",
    )  # fmt: skip


def to_counts(ground_m: np.ndarray, rate: float, response: Any) -> np.ndarray:
    """Displacement through a channel's full response, linearly convolved."""
    n = 2 ** math.ceil(math.log2(2 * ground_m.size))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gain, _ = response.get_evalresp_response(1.0 / rate, n, output="DISP")
    return np.asarray(np.fft.irfft(np.fft.rfft(ground_m, n) * gain, n)[: ground_m.size])


def polarisation(data: dict[str, np.ndarray], distance_deg: float, found: list[Any]) -> Any:
    """Apparent radial direction at 40-100 s, when the broadband Rayleigh wave stands out."""
    if "R" not in data:
        return None
    vertical = next(m for m in found if m.component == "Z" and m.period_s is None)
    if vertical.snr < PROTOCOL["data"]["quality_rules"]["min_snr"]:
        return None
    low, high = AXIS.slice(signal_window(distance_deg))
    band = {c: bandpass_40_100(data[c])[low:high] for c in "ZRT"}
    return apparent_radial_offset(band["Z"], band["R"], band["T"])


def bandpass_40_100(x: np.ndarray) -> np.ndarray:
    from serac.models.lfh.config import BandConfig
    from serac.models.lfh.waveforms import bandpass

    config = LfhConfig(band=BandConfig(short_period_s=40.0, long_period_s=100.0))
    return bandpass(x, dt=1.0, config=config)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("stage", choices=("prepare", "synthetics", "recovery", "measure"))
    parser.add_argument("events", nargs="*")
    args = parser.parse_args()
    if args.stage == "synthetics":
        synthetics(args.work)
        return
    for event_id in args.events or list(EVENTS):
        {"prepare": prepare, "recovery": recovery, "measure": measure}[args.stage](
            args.work, event_id
        )


if __name__ == "__main__":
    main()
