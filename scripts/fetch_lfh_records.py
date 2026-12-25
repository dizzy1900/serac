"""Fetch the longer records and the null suites that LFH config 0.3.0 is tested on.

Same stations and channels as the existing fixtures: every SNCL is read from the manifest that
`scripts/fetch_lfh_fixtures.py` wrote, none is chosen here. Five steps:

    raw    archived records of the four multiband sets, 10 h before origin to 14 min after
    long   2 h before origin to 14 min after, at 1 sps: committed fixtures for the event runs
    pre    the same raw records at 1 sps, for the 40 noise windows before each multiband set
    week   7 days of LH data before Bingham Canyon, Taan Fiord and Lamplugh (LH-only sets)
    quakes earthquake wave trains on the Lamplugh and Bingham Canyon LH stations, and the
           list of windows, which is committed before any of them is inverted

`long` is committed under `data/fixtures/`. The rest goes to `data/interim/lfh_nulls/`, which
git ignores (ADR-0004); rerunning the script refills it. Every file gets a
ledger row. Langtang and Blatten are refused.

    python scripts/fetch_lfh_records.py raw long pre week quakes
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import warnings
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from serac.adapters.seismic.syngine import geocentric_distance_azimuth
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.lfh.config import CANDIDATE_CONFIG_VERSION, config_for_version
from serac.models.lfh.references import load_references
from serac.models.lfh.waveforms import usable_traces

warnings.simplefilter("ignore")

ADAPTER, ADAPTER_VERSION = "fetch_lfh_records", "0.1.0"
USER_AGENT = "generic-fdsn-client/1.0"
HOSTS = {
    "EARTHSCOPE": "https://service.earthscope.org",
    "GEOFON": "https://geofon.gfz.de",
}
COMCAT = "https://earthquake.usgs.gov/fdsnws/event/1/query"
LICENCE = "null: see licence_source_url"
LICENCE_URL = "https://www.earthscope.org/terms-of-service/"
LICENCE_NOTE = (
    "Data centres publish terms of service rather than a licence. Acknowledge the operating "
    "networks and cite their DOIs; EarthScope requests acknowledgement of NSF award 2435260."
)

NULLS = Path("data/interim/lfh_nulls")
LONG = Path("data/fixtures/lfh/long")
WINDOWS = Path("data/references/lfh_null_windows.json")

MULTIBAND = ("bingham-canyon-2013-1", "taan-fiord-2015", "lamplugh-glacier-2016", "chamoli-2021")
LH_ONLY = ("bingham-canyon-2013-1", "taan-fiord-2015", "lamplugh-glacier-2016")
BEFORE_S, AFTER_S = 7260.0, 840.0
HOUR = 3600.0
#: The two archived pieces of each raw record, in seconds from origin. They overlap by 10 s.
RAW_SPANS = {"early": (-8 * HOUR - BEFORE_S, -6 * HOUR + 10), "main": (-6 * HOUR, 1200.0)}
#: Noise trial origins run from 8 h to 1 h before the event.
PRE_SPAN = (-8 * HOUR - BEFORE_S, -1 * HOUR + AFTER_S)
WEEK_SPAN = (-7 * 24 * HOUR - 6 * HOUR - BEFORE_S, -6 * HOUR + AFTER_S)

#: Date ranges searched in ComCat. Lamplugh's is the one the pre-registration's 134 windows
#: came from. Bingham Canyon's starts the same 11 days after its slide and stops at the end
#: of August, which gives more than the 40 windows required for a third of the download.
QUAKES: dict[str, dict[str, Any]] = {
    "lamplugh-glacier-2016": {
        "fixtures": "data/fixtures/lfh/multiband/lamplugh-glacier-2016",
        "start": "2016-07-09",
        "end": "2017-02-14",
    },
    "bingham-canyon-2013-1": {
        "fixtures": "data/fixtures/lfh/bingham-canyon-2013-1",
        "start": "2013-04-22",
        "end": "2013-09-01",
    },
}
QUAKE_SPAN = (-9000.0, 1200.0)
QUAKE_RULE = (
    "ComCat, M >= 6.0 anywhere ('global') and M >= 4.5 within 20 degrees of the landslide "
    "('regional'). Trial origin = earthquake origin + distance / (3.5 km/s) - 200 s (global) or "
    "- 60 s (regional), truncated to the second, so the surface waves fall inside the source "
    "window. Kept if at least 5 stations have 10,000 s without a gap over 5 s. LH channels only."
)


class Fetcher:
    def __init__(self, repo: Path, budget_mb: float) -> None:
        self.repo = repo
        self.ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
        self.client = httpx.Client(
            follow_redirects=True, timeout=600, headers={"User-Agent": USER_AGENT}
        )
        self.budget, self.used = budget_mb * 1e6, 0
        self.config = config_for_version(CANDIDATE_CONFIG_VERSION)
        self.targets = {t.target_id: t for t in load_references(repo).targets}

    def origin(self, event: str) -> Any:
        from obspy import UTCDateTime

        target = self.targets[event]
        if target.role == "new_event":
            raise SystemExit(f"{event} is withheld from config 0.3 (pre-registration section 9)")
        return UTCDateTime(target.origin_utc.timestamp())

    def files_of(self, fixture_dir: Path | str) -> list[dict[str, Any]]:
        path = self.repo / fixture_dir / "manifest.json"
        files: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["files"]
        return files

    def request(self, host: str, lines: list[str]) -> bytes:
        """One bulk dataselect request. No data (204) is an empty answer, not an error."""
        if self.used > self.budget:
            raise SystemExit(f"download budget of {self.budget / 1e6:.0f} MB reached")
        url = f"{HOSTS[host]}/fdsnws/dataselect/1/query"
        for attempt in range(3):
            try:
                response = self.client.post(url, content="\n".join(lines).encode())
            except httpx.TransportError:
                if attempt == 2:
                    raise
                continue
            if response.status_code in (204, 404):
                return b""
            response.raise_for_status()
            break
        self.used += len(response.content)
        return response.content

    def record(
        self,
        path: Path,
        *,
        product_id: str,
        level: str,
        url: str,
        start: Any,
        end: Any,
        derived: bool = False,
        params: dict[str, Any] | None = None,
        retrieved_at: datetime | None = None,
        notes: str = "",
    ) -> None:
        when = retrieved_at or datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        self.ledger.append(
            ManifestEntry(
                source=DataSource.fdsn_waveforms,
                product_id=product_id,
                product_level=level,
                path=path.resolve().relative_to(self.repo).as_posix(),
                url=url,
                params=params or {},
                sha256=sha256_of_file(path),
                size_bytes=path.stat().st_size,
                retrieved_at=when,
                licence=LICENCE,
                licence_source_url=LICENCE_URL,
                provenance=Provenance.derived if derived else Provenance.real,
                status=ManifestStatus.fetched,
                time_start=start.datetime.replace(tzinfo=UTC),
                time_end=end.datetime.replace(tzinfo=UTC),
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
                notes=f"{notes} {LICENCE_NOTE}".strip(),
            )
        )


def _line(sncl: str, start: Any, end: Any) -> str:
    net, sta, loc, cha = sncl.split(".")
    return f"{net} {sta} {loc or '--'} {cha} {str(start)[:19]} {str(end)[:19]}"


def _url(host: str, sncl: str, start: Any, end: Any) -> str:
    net, sta, loc, cha = sncl.split(".")
    return (
        f"{HOSTS[host]}/fdsnws/dataselect/1/query?net={net}&sta={sta}&loc={loc or '--'}"
        f"&cha={cha}&start={str(start)[:19]}&end={str(end)[:19]}"
    )


def _raw_paths(fetcher: Fetcher, event: str, sncl: str) -> list[Path]:
    folder = fetcher.repo / NULLS / "raw" / event
    return [p for p in (folder / f"{sncl}.{part}.mseed" for part in RAW_SPANS) if p.exists()]


def fetch_raw(fetcher: Fetcher) -> None:
    """One request per channel and piece. A file already there is ledgered, not fetched again."""
    ledgered = {entry.path for entry in fetcher.ledger.entries()}
    for event in MULTIBAND:
        origin = fetcher.origin(event)
        folder = fetcher.repo / NULLS / "raw" / event
        folder.mkdir(parents=True, exist_ok=True)
        for item in fetcher.files_of(f"data/fixtures/lfh/multiband/{event}"):
            for part, (first, last) in RAW_SPANS.items():
                path = folder / f"{item['sncl']}.{part}.mseed"
                start, end = origin + first, origin + last
                if not path.exists():
                    line = _line(item["sncl"], start, end)
                    content = fetcher.request(item["data_centre"], [line])
                    if not content:
                        print(f"  {event} {item['sncl']} {part}: no data")
                        continue
                    path.write_bytes(content)
                if path.resolve().relative_to(fetcher.repo).as_posix() in ledgered:
                    continue
                fetcher.record(
                    path,
                    product_id=f"lfh_nulls/raw/{event}/{path.name}",
                    level="miniseed",
                    url=_url(item["data_centre"], item["sncl"], start, end),
                    start=start,
                    end=end,
                )
        print(f"raw {event}: {fetcher.used / 1e6:.1f} MB so far", flush=True)


def _write_traces(traces: list[Any], path: Path) -> None:
    from obspy import Stream

    path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    for trace in traces:
        if trace.data.dtype.kind == "f":
            trace.data = trace.data.astype("float32")
            encoding = "FLOAT32"
        else:
            encoding = "STEIM2"
        Stream([trace]).write(buffer, format="MSEED", encoding=encoding, reclen=512)
    path.write_bytes(buffer.getvalue())


def _samples_sha256(stream: Any) -> str:
    digest = hashlib.sha256()
    for trace in stream:
        digest.update(trace.data.tobytes())
    return digest.hexdigest()


def write_long(fetcher: Fetcher) -> None:
    """The committed event records: `data/fixtures/lfh/long/{multiband,lh}/<event>/`."""
    from obspy import read

    jobs = [("multiband", e, f"data/fixtures/lfh/multiband/{e}") for e in MULTIBAND]
    jobs += [("lh", e, f"data/fixtures/lfh/{e}") for e in LH_ONLY]
    for station_set, event, fixture in jobs:
        origin = fetcher.origin(event)
        start, end = origin - BEFORE_S, origin + AFTER_S
        out = fetcher.repo / LONG / station_set / event
        out.mkdir(parents=True, exist_ok=True)
        rows: list[dict[str, Any]] = []
        for item in fetcher.files_of(fixture):
            sncl, host = item["sncl"], item["data_centre"]
            sources = _raw_paths(fetcher, event, sncl) if station_set == "multiband" else []
            if sources:
                retrieved = datetime.fromtimestamp(max(p.stat().st_mtime for p in sources), tz=UTC)
                stream = read(str(sources[-1]))
            else:
                content = fetcher.request(host, [_line(sncl, start, end)])
                retrieved = datetime.now(tz=UTC)
                if not content:
                    print(f"  {event} {sncl}: no data")
                    continue
                stream = read(io.BytesIO(content))
            stream = stream.slice(start, end)
            if not stream:
                print(f"  {event} {sncl}: nothing in the window")
                continue
            rate = float(stream[0].stats.sampling_rate)
            digest = _samples_sha256(stream)
            derived = rate > 1.0
            if derived:
                traces, notes = usable_traces(stream, fetcher.config)
                if not traces:
                    print(f"  {event} {sncl}: {'; '.join(notes)}")
                    continue
            else:
                traces = list(stream)
            path = out / f"{sncl}.mseed"
            _write_traces(traces, path)
            fetcher.record(
                path,
                product_id=f"lfh/long/{station_set}/{event}/{path.name}",
                level="miniseed_decimated_1sps" if derived else "miniseed",
                url=_url(host, sncl, start, end),
                start=start,
                end=end,
                derived=derived,
                retrieved_at=retrieved,
                params={
                    "data_centre": host,
                    "decimated": derived,
                    "source_sampling_rate_hz": rate,
                    "source_samples_sha256": digest,
                },
                notes="Two-hour noise record for LFH config 0.3.0.",
            )
            rows.append(
                {
                    "path": path.name,
                    "sncl": sncl,
                    "sha256": sha256_of_file(path),
                    "size_bytes": path.stat().st_size,
                    "npts": sum(int(t.stats.npts) for t in traces),
                    "decimated": derived,
                    "source_sampling_rate_hz": rate,
                    "source_samples_sha256": digest,
                    "data_centre": host,
                }
            )
        _copy_metadata(fetcher, fixture, out, f"lfh/long/{station_set}/{event}")
        target = fetcher.targets[event]
        manifest = {
            "target_id": event,
            "origin_utc": target.origin_utc.isoformat(),
            "source_latitude": target.source_latitude,
            "source_longitude": target.source_longitude,
            "window": {"start_utc": str(start), "end_utc": str(end)},
            "stations_from": f"{fixture}/manifest.json",
            "licence": None,
            "licence_source_url": LICENCE_URL,
            "notes": LICENCE_NOTE,
            "files": rows,
        }
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        size = sum(p.stat().st_size for p in out.iterdir()) / 1e6
        print(f"long {station_set}/{event}: {len(rows)} channels, {size:.2f} MB", flush=True)


def _copy_metadata(fetcher: Fetcher, fixture: str, out: Path, product: str) -> None:
    """The same StationXML bytes as the short fixture, ledgered at their new path."""
    source = fetcher.repo / fixture / "stations.xml.gz"
    before = next(
        e
        for e in fetcher.ledger.entries()
        if e.path == f"{fixture}/stations.xml.gz" and e.sha256 == sha256_of_file(source)
    )
    path = out / "stations.xml.gz"
    path.write_bytes(source.read_bytes())
    gzip.decompress(path.read_bytes())
    fetcher.ledger.append(
        ManifestEntry(
            source=DataSource.fdsn_waveforms,
            product_id=f"{product}/stations.xml.gz",
            product_level="stationxml",
            path=path.resolve().relative_to(fetcher.repo).as_posix(),
            url=before.url,
            params={"copied_from": before.path},
            sha256=sha256_of_file(path),
            size_bytes=path.stat().st_size,
            retrieved_at=before.retrieved_at,
            licence=LICENCE,
            licence_source_url=LICENCE_URL,
            provenance=before.provenance,
            status=ManifestStatus.fetched,
            adapter=ADAPTER,
            adapter_version=ADAPTER_VERSION,
            notes=f"Byte copy of {before.path}. {LICENCE_NOTE}",
        )
    )


def write_pre(fetcher: Fetcher) -> None:
    """1 sps noise before each multiband set. Pieces either side of a long gap stay separate."""
    from obspy import Stream, read

    for event in MULTIBAND:
        origin = fetcher.origin(event)
        start, end = origin + PRE_SPAN[0], origin + PRE_SPAN[1]
        kept: list[Any] = []
        for item in fetcher.files_of(f"data/fixtures/lfh/multiband/{event}"):
            stream = Stream()
            for path in _raw_paths(fetcher, event, item["sncl"]):
                stream += read(str(path)).slice(start, end)
            if not stream:
                continue
            if float(stream[0].stats.sampling_rate) <= 1.0:
                kept.extend(stream)
                continue
            for piece in _continuous_pieces(stream, fetcher.config.inputs.max_gap_s):
                traces, notes = usable_traces(piece, fetcher.config)
                kept.extend(traces)
                for note in notes:
                    print(f"  {event} {note}")
        path = fetcher.repo / NULLS / "pre" / event / "a.mseed"
        _write_traces(kept, path)
        fetcher.record(
            path,
            product_id=f"lfh_nulls/pre/{event}/a.mseed",
            level="miniseed_decimated_1sps",
            url=f"derived from the files under {NULLS}/raw/{event}",
            start=start,
            end=end,
            derived=True,
        )
        print(f"pre {event}: {len({t.id for t in kept})} channels", flush=True)


def _continuous_pieces(stream: Any, max_gap_s: float) -> list[Any]:
    """The stream cut at every gap too long to bridge."""
    from obspy import Stream

    pieces: list[Any] = []
    for trace in sorted(stream, key=lambda t: t.stats.starttime):
        if pieces and trace.stats.starttime - pieces[-1][-1].stats.endtime <= max_gap_s:
            pieces[-1].append(trace)
        else:
            pieces.append(Stream([trace]))
    return pieces


def fetch_week(fetcher: Fetcher) -> None:
    """A week of LH data per LH-only set, in as many files as it took."""
    from obspy import read

    for event in LH_ONLY:
        origin = fetcher.origin(event)
        start, end = origin + WEEK_SPAN[0], origin + WEEK_SPAN[1]
        folder = fetcher.repo / NULLS / "week" / event
        folder.mkdir(parents=True, exist_ok=True)
        wanted = [f["sncl"] for f in fetcher.files_of(f"data/fixtures/lfh/{event}")]
        first = folder / "a.mseed"
        lines: list[str] = []
        have: dict[str, tuple[Any, Any]] = {}
        if first.exists():
            for trace in read(str(first), headonly=True):
                low, high = have.get(trace.id, (trace.stats.starttime, trace.stats.endtime))
                have[trace.id] = (
                    min(low, trace.stats.starttime),
                    max(high, trace.stats.endtime),
                )
        for sncl in wanted:
            if sncl not in have:
                lines.append(_line(sncl, start, end))
                continue
            low, high = have[sncl]
            if low > start:
                lines.append(_line(sncl, start, low + 10))
            if high < end:
                lines.append(_line(sncl, high - 10, end))
        url = f"{HOSTS['EARTHSCOPE']}/fdsnws/dataselect/1/query"
        second = folder / "b.mseed"
        if not second.exists():
            second.write_bytes(fetcher.request("EARTHSCOPE", lines))
        for path in (first, second):
            if path.exists():
                fetcher.record(
                    path,
                    product_id=f"lfh_nulls/week/{event}/{path.name}",
                    level="miniseed",
                    url=url,
                    start=start,
                    end=end,
                    params={
                        "method": "POST bulk request",
                        "channels": sorted(have) if path == first else sorted(wanted),
                    },
                )
        print(f"week {event}: {fetcher.used / 1e6:.1f} MB so far", flush=True)


def fetch_quakes(fetcher: Fetcher) -> None:
    """The earthquake wave trains and the committed list of windows."""
    from obspy import UTCDateTime

    listing: dict[str, Any] = {
        "provenance": "derived",
        "rule": QUAKE_RULE,
        "note": (
            "Committed before any window is inverted. `usable` is decided from record lengths "
            "alone. Hypocentres and magnitudes are ComCat's preferred values on the query date."
        ),
        "sets": {},
    }
    bodies: list[bytes] = []
    for event, spec in QUAKES.items():
        target = fetcher.targets[event]
        fetcher.origin(event)
        sncls = [
            f["sncl"]
            for f in fetcher.files_of(spec["fixtures"])
            if f["sncl"].split(".")[-1].startswith("LH")
        ]
        near = (
            f"&latitude={target.source_latitude}&longitude={target.source_longitude}&maxradius=20"
        )
        base = (
            f"{COMCAT}?format=text&starttime={spec['start']}&endtime={spec['end']}&orderby=time-asc"
        )
        queries = {
            "global": (f"{base}&minmagnitude=6", 200.0),
            "regional": (f"{base}&minmagnitude=4.5{near}", 60.0),
        }
        folder = fetcher.repo / NULLS / "quakes" / event
        folder.mkdir(parents=True, exist_ok=True)
        windows: list[dict[str, Any]] = []
        for kind, (url, lead) in queries.items():
            response = fetcher.client.get(url)
            response.raise_for_status()
            bodies.append(response.content)
            for row in response.text.splitlines()[1:]:
                cells = row.split("|")
                when = UTCDateTime(cells[1])
                distance, _ = geocentric_distance_azimuth(
                    target.source_latitude,
                    target.source_longitude,
                    float(cells[2]),
                    float(cells[3]),
                )
                trial = UTCDateTime(int((when + distance * 111.195 / 3.5 - lead).timestamp))
                path = folder / f"{when.timestamp:.0f}.mseed"
                start, end = trial + QUAKE_SPAN[0], trial + QUAKE_SPAN[1]
                fresh = not path.exists()
                if fresh:
                    content = fetcher.request("EARTHSCOPE", [_line(s, start, end) for s in sncls])
                    path.write_bytes(content)
                stations = _stations_with_data(path, sncls, fetcher.config.inputs.max_gap_s)
                windows.append(
                    {
                        "kind": kind,
                        "comcat_id": cells[0],
                        "origin_utc": str(when),
                        "magnitude": float(cells[10]),
                        "place": cells[12],
                        "distance_deg": round(distance, 3),
                        "trial_origin_utc": str(trial),
                        "file": path.name,
                        "n_stations": len(stations),
                        "usable": len(stations) >= 5,
                    }
                )
                if path.stat().st_size and not any(w["file"] == path.name for w in windows[:-1]):
                    fetcher.record(
                        path,
                        product_id=f"lfh_nulls/quakes/{event}/{path.name}",
                        level="miniseed",
                        url=f"{HOSTS['EARTHSCOPE']}/fdsnws/dataselect/1/query",
                        start=start,
                        end=end,
                        params={"method": "POST bulk request", "channels": sncls},
                    )
        n_usable = sum(bool(w["usable"]) for w in windows)
        listing["sets"][event] = {
            "stations_from": spec["fixtures"],
            "queries": {kind: url for kind, (url, _) in queries.items()},
            "retrieved_at": datetime.now(tz=UTC).isoformat(),
            "n_usable": n_usable,
            "windows": windows,
        }
        print(f"quakes {event}: {n_usable} usable of {len(windows)}", flush=True)
    path = fetcher.repo / WINDOWS
    path.write_text(json.dumps(listing, indent=1) + "\n", encoding="utf-8")
    fetcher.ledger.append(
        ManifestEntry(
            source=DataSource.usgs_comcat,
            product_id="lfh/null_windows",
            path=WINDOWS.as_posix(),
            url="; ".join(u for s in listing["sets"].values() for u in s["queries"].values()),
            params={"response_sha256": [hashlib.sha256(b).hexdigest() for b in bodies]},
            sha256=sha256_of_file(path),
            size_bytes=path.stat().st_size,
            retrieved_at=datetime.now(tz=UTC),
            licence="US public domain (USGS)",
            licence_source_url="https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits",
            provenance=Provenance.derived,
            status=ManifestStatus.fetched,
            adapter=ADAPTER,
            adapter_version=ADAPTER_VERSION,
            notes="Earthquake null windows for LFH config 0.3.0, listed before any inversion.",
        )
    )


def _stations_with_data(path: Path, sncls: list[str], max_gap_s: float) -> set[str]:
    from obspy import read

    if path.stat().st_size < 512:
        return set()
    stream = read(str(path), headonly=True)
    out: set[str] = set()
    for sncl in sncls:
        pieces = stream.select(id=sncl)
        if not pieces or max((g[6] for g in pieces.get_gaps()), default=0.0) > max_gap_s:
            continue
        span = max(t.stats.endtime for t in pieces) - min(t.stats.starttime for t in pieces)
        if span + 1 >= 10_000:
            out.add(".".join(sncl.split(".")[:2]))
    return out


STEPS = {
    "raw": fetch_raw,
    "long": write_long,
    "pre": write_pre,
    "week": fetch_week,
    "quakes": fetch_quakes,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("steps", nargs="+", choices=list(STEPS))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--budget-mb", type=float, default=150.0)
    args = parser.parse_args()
    fetcher = Fetcher(args.repo.resolve(), args.budget_mb)
    for step in args.steps:
        STEPS[step](fetcher)
    print(f"downloaded {fetcher.used / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
