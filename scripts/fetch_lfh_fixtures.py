"""Fetch the 1 sps waveform fixtures the force-history gate runs on offline.

The inversion works at 20-150 s, so 1 sps is enough, and that keeps the fixtures small enough
to commit. A station that archives LH? is stored as archived (`provenance: real`). A station
with only BH? or HH? is decimated here, by the same `decimate_to_grid` the model uses, and
stored as `provenance: derived` with the checksum, rate and size of the bytes it came from.

Stations are chosen for azimuthal spread rather than proximity: coverage, not station count,
decides whether a location can be published. A station that returns nothing usable gives up its
place to the next one in its azimuth bin, and is listed under `rejected` in the manifest.

Only open (unrestricted) channels are requested. Every file is hashed and ledgered.

    uv run python scripts/fetch_lfh_fixtures.py --target bingham-canyon-2013-1
    uv run python scripts/fetch_lfh_fixtures.py            # all targets
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import warnings
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from serac.adapters.seismic.syngine import geocentric_distance_azimuth
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.lfh.config import BROADBAND_CONFIG_VERSION, config_for_version
from serac.models.lfh.waveforms import usable_traces

warnings.simplefilter("ignore")

ADAPTER = "fetch_lfh_fixtures"
ADAPTER_VERSION = "0.2.0"
LICENCE = "null: see licence_source_url"
LICENCE_URL = "https://www.earthscope.org/terms-of-service/"
LICENCE_NOTE = (
    "Data centres publish terms of service rather than a licence. Acknowledge the operating "
    "networks and cite their DOIs; EarthScope requests acknowledgement of NSF award 2435260."
)

DATA_CENTRES = ("EARTHSCOPE", "GEOFON", "ORFEUS", "RESIF", "INGV")


@dataclass(frozen=True)
class FetchTarget:
    target_id: str
    latitude: float
    longitude: float
    origin_utc: str
    max_stations: int = 10


def load_targets(repo: Path) -> list[FetchTarget]:
    """Read the targets from `data/references/lfh_published.json`, never from a copy here.

    Origin times and source positions live in exactly one place. They were duplicated once,
    and the copy went stale: the Blatten origin here stayed at the press time of "gegen 15.30
    Uhr" after the reference file had been updated to the Swiss Seismological Service
    catalogue entry five and a half minutes earlier, so the fixtures were fetched around a
    window the signal was not in.
    """
    from serac.models.lfh.references import load_references

    return [
        FetchTarget(
            target_id=target.target_id,
            latitude=target.source_latitude,
            longitude=target.source_longitude,
            origin_utc=target.origin_utc.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        for target in load_references(repo).targets
    ]


WINDOW_BEFORE_S = 180.0
WINDOW_AFTER_S = 840.0
MIN_DISTANCE_DEG = 0.5
MAX_DISTANCE_DEG = 15.0
CHANNELS = "LH?,BH?,HH?"
FIXTURE_ROOT = Path("data/fixtures/lfh/multiband")
#: The opt-in broadband config these records are for. The default reads `data/fixtures/lfh/<id>/`.
CONFIG = config_for_version(BROADBAND_CONFIG_VERSION)


def _azimuthal_gap(azimuths: list[float]) -> float:
    if len(azimuths) < 2:
        return 360.0
    ordered = sorted(a % 360.0 for a in azimuths)
    gaps = [ordered[i + 1] - ordered[i] for i in range(len(ordered) - 1)]
    gaps.append(ordered[0] + 360.0 - ordered[-1])
    return max(gaps)


def discover(target: FetchTarget) -> list[dict[str, object]]:
    """Open LH?, BH? and HH? channels in the distance window, one entry per station."""
    from obspy import UTCDateTime
    from obspy.clients.fdsn import Client

    origin = UTCDateTime(target.origin_utc)
    found: dict[tuple[str, str], dict[str, object]] = {}
    for centre in DATA_CENTRES:
        try:
            client = Client(centre, timeout=120)
            inventory = client.get_stations(
                latitude=target.latitude,
                longitude=target.longitude,
                minradius=MIN_DISTANCE_DEG,
                maxradius=MAX_DISTANCE_DEG,
                channel=CHANNELS,
                level="channel",
                starttime=origin - WINDOW_BEFORE_S,
                endtime=origin + WINDOW_AFTER_S,
                includerestricted=False,
            )
        except Exception as exc:
            print(f"  [{centre}] {type(exc).__name__}: {str(exc)[:70]}")
            continue
        for network in inventory:
            for station in network:
                channels = sorted({str(c.code) for c in station})
                if not channels:
                    continue
                first = station[0]
                distance, azimuth = geocentric_distance_azimuth(
                    target.latitude,
                    target.longitude,
                    float(first.latitude),
                    float(first.longitude),
                )
                key = (str(network.code), str(station.code))
                record = {
                    "network": str(network.code),
                    "station": str(station.code),
                    "location": str(first.location_code or ""),
                    "channels": channels,
                    "latitude": float(first.latitude),
                    "longitude": float(first.longitude),
                    "distance_deg": distance,
                    "azimuth_deg": azimuth,
                    "data_centre": centre,
                }
                if key not in found or len(channels) > len(found[key]["channels"]):  # type: ignore[arg-type]
                    found[key] = record
    return sorted(found.values(), key=lambda r: float(r["distance_deg"]))  # type: ignore[arg-type]


def n_components(record: dict[str, object]) -> int:
    """Components in the best-equipped single band, at most three."""
    bands: dict[str, set[str]] = {}
    for code in record["channels"]:  # type: ignore[attr-defined]
        if code in CONFIG.stations.channels:
            bands.setdefault(code[:2], set()).add({"1": "N", "2": "E"}.get(code[-1], code[-1]))
    return max((len(components) for components in bands.values()), default=0)


def rank(candidates: list[dict[str, object]], max_stations: int) -> list[dict[str, object]]:
    """Every candidate, one per azimuth bin per round: three-component first, then nearest."""
    bins: dict[int, list[dict[str, object]]] = {}
    width = 360.0 / max_stations
    for record in candidates:
        if n_components(record):
            index = int(float(record["azimuth_deg"]) % 360.0 // width)  # type: ignore[arg-type]
            bins.setdefault(index, []).append(record)
    for members in bins.values():
        members.sort(key=lambda r: (-n_components(r), float(r["distance_deg"])))  # type: ignore[arg-type]
    ordered: list[dict[str, object]] = []
    for depth in range(max((len(m) for m in bins.values()), default=0)):
        ordered.extend(bins[index][depth] for index in sorted(bins) if depth < len(bins[index]))
    return ordered


@dataclass
class StationData:
    record: dict[str, object]
    traces: list[object]
    inventory: object
    raw: dict[str, dict[str, object]]
    base_url: str
    reason: str | None = None


def retrieve(record: dict[str, object], start: object, end: object) -> StationData:
    """One station's usable 1 sps traces, or the reason there are none."""
    from obspy.clients.fdsn import Client

    net, sta = str(record["network"]), str(record["station"])
    result = StationData(record, [], None, {}, "")
    try:
        client = Client(str(record["data_centre"]), timeout=60)
        result.base_url = str(client.base_url)
        query = {"network": net, "station": sta, "location": "*", "channel": CHANNELS}
        # The location code fdsnws-station advertises is not always the one data sit under.
        stream = client.get_waveforms(**query, starttime=start, endtime=end)
        inventory = client.get_stations(**query, level="response", starttime=start, endtime=end)
    except Exception as exc:
        result.reason = f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}"
        return result
    for trace in stream:
        info = result.raw.setdefault(
            trace.id, {"rate": float(trace.stats.sampling_rate), "samples": 0, "sha": b""}
        )
        info["samples"] = int(info["samples"]) + int(trace.stats.npts)  # type: ignore[call-overload]
        info["sha"] = hashlib.sha256(bytes(info["sha"]) + trace.data.tobytes()).digest()  # type: ignore[arg-type]
    traces, notes = usable_traces(stream, CONFIG, inventory)
    wanted = float(end - start)  # type: ignore[operator]
    for trace in traces:
        if trace.stats.npts < 0.98 * wanted:
            notes.append(f"{trace.id}: covers {trace.stats.npts} of {wanted:.0f} s; dropped")
            continue
        result.traces.append(trace)
    result.inventory = inventory
    if notes:
        result.reason = "; ".join(notes)
    return result


def fetch(target: FetchTarget, repo: Path, ledger: JsonlManifestLedger) -> dict[str, object]:
    from obspy import UTCDateTime

    print(f"=== {target.target_id}", flush=True)
    candidates = discover(target)
    print(f"  {len(candidates)} open stations in {MIN_DISTANCE_DEG}-{MAX_DISTANCE_DEG} deg")
    origin = UTCDateTime(target.origin_utc)
    start, end = origin - WINDOW_BEFORE_S, origin + WINDOW_AFTER_S
    retrieved_at = datetime.now(tz=UTC)

    chosen: list[StationData] = []
    rejected: list[dict[str, str]] = []
    queue = rank(candidates, target.max_stations)
    batch = 6
    with ThreadPoolExecutor(max_workers=batch) as pool:
        for offset in range(0, len(queue), batch):
            if len(chosen) >= target.max_stations:
                break
            group = queue[offset : offset + batch]
            for data in pool.map(lambda r: retrieve(r, start, end), group):
                name = f"{data.record['network']}.{data.record['station']}"
                if len(chosen) >= target.max_stations:
                    break
                if data.reason:
                    rejected.append({"station": name, "reason": data.reason})
                if data.traces:
                    chosen.append(data)
                    ids = ", ".join(t.id for t in data.traces)  # type: ignore[attr-defined]
                    print(f"    {name}: {ids}", flush=True)
    gap = _azimuthal_gap([float(d.record["azimuth_deg"]) for d in chosen])  # type: ignore[arg-type]
    print(f"  {len(chosen)} stations, azimuthal gap {gap:.0f} deg, {len(rejected)} notes")
    if not chosen:
        print("  no waveforms retrieved; nothing written")
        return {"target_id": target.target_id, "files": [], "azimuthal_gap_deg": gap}

    out = repo / FIXTURE_ROOT / target.target_id
    out.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, object]] = []
    merged = None
    for data in chosen:
        merged = data.inventory if merged is None else merged + data.inventory  # type: ignore[operator]
        record = data.record
        for trace in data.traces:
            stats = trace.stats  # type: ignore[attr-defined]
            key = trace.id  # type: ignore[attr-defined]
            raw = data.raw[key]
            decimated = float(raw["rate"]) > 1.0  # type: ignore[arg-type]
            buffer = io.BytesIO()
            if decimated:
                trace.data = trace.data.astype("float32")  # type: ignore[attr-defined]
            trace.write(  # type: ignore[attr-defined]
                buffer, format="MSEED", encoding="FLOAT32" if decimated else "STEIM2", reclen=512
            )
            path = out / f"{key}.mseed"
            path.write_bytes(buffer.getvalue())
            digest = sha256_of_file(path)
            source = {
                "source_sampling_rate_hz": raw["rate"],
                "source_samples": raw["samples"],
                "source_samples_sha256": bytes(raw["sha"]).hex(),  # type: ignore[arg-type]
            }
            files.append(
                {
                    "path": path.name,
                    "sncl": key,
                    "sha256": digest,
                    "size_bytes": path.stat().st_size,
                    "npts": int(stats.npts),
                    "sampling_rate_hz": float(stats.sampling_rate),
                    "decimated": decimated,
                    **source,
                    "data_centre": record["data_centre"],
                    "distance_deg": record["distance_deg"],
                    "azimuth_deg": record["azimuth_deg"],
                }
            )
            ledger.append(
                ManifestEntry(
                    source=DataSource.fdsn_waveforms,
                    product_id=f"lfh/multiband/{target.target_id}/{path.name}",
                    product_level="miniseed_decimated_1sps" if decimated else "miniseed",
                    path=path.resolve().relative_to(repo).as_posix(),
                    url=f"{data.base_url}/fdsnws/dataselect/1/query?net={stats.network}"
                    f"&sta={stats.station}&loc={stats.location or '--'}&cha={stats.channel}"
                    f"&start={start.isoformat()}&end={end.isoformat()}",
                    params={
                        "data_centre": record["data_centre"],
                        "base_url": data.base_url,
                        "decimated": decimated,
                        **source,
                    },
                    sha256=digest,
                    size_bytes=path.stat().st_size,
                    retrieved_at=retrieved_at,
                    licence=LICENCE,
                    licence_source_url=LICENCE_URL,
                    provenance=Provenance.derived if decimated else Provenance.real,
                    status=ManifestStatus.fetched,
                    time_start=start.datetime.replace(tzinfo=UTC),
                    time_end=end.datetime.replace(tzinfo=UTC),
                    adapter=ADAPTER,
                    adapter_version=ADAPTER_VERSION,
                    notes=LICENCE_NOTE,
                )
            )

    # Response-level StationXML is 90% of the fixture bytes and compresses about 20x.
    # ObsPy's reader decompresses transparently, so the committed form is gzipped.
    station_path = out / "stations.xml.gz"
    raw_xml = io.BytesIO()
    merged.write(raw_xml, format="STATIONXML")  # type: ignore[union-attr]
    with gzip.GzipFile(filename="", fileobj=station_path.open("wb"), mode="wb", mtime=0) as fh:
        fh.write(raw_xml.getvalue())
    station_digest = sha256_of_file(station_path)
    ledger.append(
        ManifestEntry(
            source=DataSource.fdsn_waveforms,
            product_id=f"lfh/multiband/{target.target_id}/stations.xml.gz",
            product_level="stationxml",
            path=station_path.resolve().relative_to(repo).as_posix(),
            url="fdsnws-station level=response, merged across data centres",
            params={"data_centres": sorted({str(f["data_centre"]) for f in files})},
            sha256=station_digest,
            size_bytes=station_path.stat().st_size,
            retrieved_at=retrieved_at,
            licence=LICENCE,
            licence_source_url=LICENCE_URL,
            provenance=Provenance.real,
            status=ManifestStatus.fetched,
            adapter=ADAPTER,
            adapter_version=ADAPTER_VERSION,
            notes=LICENCE_NOTE,
        )
    )

    manifest = {
        "target_id": target.target_id,
        "origin_utc": target.origin_utc + "Z",
        "source_latitude": target.latitude,
        "source_longitude": target.longitude,
        "window": {
            "start_utc": start.datetime.replace(tzinfo=UTC).isoformat(),
            "end_utc": end.datetime.replace(tzinfo=UTC).isoformat(),
        },
        "n_candidates": len(candidates),
        "azimuthal_gap_deg": round(gap, 1),
        "licence": None,
        "licence_source_url": LICENCE_URL,
        "notes": LICENCE_NOTE,
        "stations_xml_sha256": station_digest,
        "rejected": rejected,
        "files": sorted(files, key=lambda f: str(f["sncl"])),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    total = sum(int(f["size_bytes"]) for f in files) + station_path.stat().st_size  # type: ignore[arg-type]
    print(f"  wrote {len(files)} traces + StationXML, {total / 1024:.0f} kB")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--target", action="append", default=None)
    args = parser.parse_args()
    repo: Path = args.repo.resolve()
    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    wanted = set(args.target) if args.target else None
    for target in load_targets(repo):
        if wanted and target.target_id not in wanted:
            continue
        fetch(target, repo, ledger)


if __name__ == "__main__":
    main()
