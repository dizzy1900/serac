"""Fetch the earthquake records the path calibration measures, under its registered budget.

Reads `reports/lfh_paths/protocol.json` for events, windows and station rules and writes raw
responses exactly as served under `data/raw/lfh_paths/` (gitignored), one ledger row each.
Nothing here opens a waveform: only sizes and status codes are looked at, so fetching cannot
influence what is measured. No landslide window can be requested, because every window comes
from an earthquake in the protocol's table.

    python scripts/fetch_lfh_path_data.py metadata    # who had an open channel, responses
    python scripts/fetch_lfh_path_data.py primary     # the ten Langtang stations
    python scripts/fetch_lfh_path_data.py auxiliary   # other permanent stations, low rate first
    python scripts/fetch_lfh_path_data.py gdm52       # published phase-velocity maps

Every step resumes: a file or a recorded "no data" is not asked for again.
"""
# ruff: noqa: T201

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.lfh.paths.protocol import load_protocol

REPO = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/lfh_paths")
BASE = "https://service.earthscope.org/fdsnws"
GDM52 = "https://www.ldeo.columbia.edu/~ekstrom/Projects/SWP/GDM52/"
ADAPTER = "fetch_lfh_path_data"
VERSION = "1.0.0"
BANDS = ("LH", "BH", "HH")
TERMS = "https://www.earthscope.org/terms-of-service/"
NOTE = (
    "Data centres publish terms of service rather than a licence. Acknowledge the operating "
    "networks and cite their DOIs; EarthScope requests acknowledgement of NSF award 2435260. "
    "Earthquake record for the M2 path calibration (reports/lfh_paths/)."
)
GDM52_NOTE = (
    "GDM52 phase-velocity map, Ekstrom (2011) doi:10.1111/j.1365-246X.2011.05225.x. The page "
    "states no licence, so it is recorded as null and the map is not redistributed."
)
#: Kept below the protocol's 400 MB so that synthetics fit in the 500 MB total as well.
OBSERVED_CAP_BYTES = 300_000_000


class Fetcher:
    def __init__(self) -> None:
        self.client = httpx.Client(follow_redirects=True, timeout=180)
        self.ledger = JsonlManifestLedger(REPO / "data/manifest.jsonl")
        self.lock = threading.Lock()
        self.protocol = load_protocol(REPO)
        self.log_path = REPO / RAW / "requests.json"
        self.log: dict[str, int] = (
            json.loads(self.log_path.read_text(encoding="utf-8")) if self.log_path.exists() else {}
        )

    def spent(self) -> int:
        return sum(self.log.values())

    def check_disk(self) -> None:
        floor = self.protocol["data"]["budget"]["stop_if_free_disk_below_gb"]
        free = shutil.disk_usage(REPO).free / 1e9
        if free < floor:
            raise SystemExit(f"free disk {free:.1f} GB is under the {floor} GB floor; stopping")

    def request(self, url: str) -> httpx.Response:
        """One GET, retried a few times when the server drops the connection."""
        for wait_s in (5, 15, 45):
            try:
                return self.client.get(url)
            except httpx.TransportError as exc:
                print(f"{type(exc).__name__}, waiting {wait_s} s: {url}")
                time.sleep(wait_s)
        return self.client.get(url)

    def get(
        self,
        url: str,
        relative: str,
        *,
        source: DataSource,
        level: str,
        event_id: str | None = None,
        window: tuple[datetime, datetime] | None = None,
        note: str = NOTE,
        terms: str = TERMS,
    ) -> Path | None:
        """Bytes as served, or None when the service has no data. Both are ledgered."""
        path = REPO / RAW / relative
        if relative in self.log:
            return path if path.exists() else None
        self.check_disk()
        response = self.request(url)
        if response.status_code not in (200, 204, 404):
            raise RuntimeError(f"HTTP {response.status_code} for {url}: {response.text[:200]}")
        blob = response.content if response.status_code == 200 else b""
        common: dict[str, Any] = {
            "source": source,
            "product_id": f"lfh_paths/{relative}",
            "product_level": level,
            "event_id": event_id,
            "url": url,
            "licence": "null: see licence_source_url",
            "licence_source_url": terms,
            "provenance": Provenance.real,
            "adapter": ADAPTER,
            "adapter_version": VERSION,
            "time_start": window[0] if window else None,
            "time_end": window[1] if window else None,
        }
        with self.lock:
            if blob:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blob)
                entry = ManifestEntry(
                    **common,
                    path=(RAW / relative).as_posix(),
                    sha256=hashlib.sha256(blob).hexdigest(),
                    size_bytes=len(blob),
                    retrieved_at=datetime.now(tz=UTC),
                    status=ManifestStatus.fetched,
                    notes=note,
                )
            else:
                entry = ManifestEntry(
                    **common,
                    status=ManifestStatus.not_fetched,
                    notes=f"HTTP {response.status_code}: no data held for this request.",
                )
            self.ledger.append(entry)
            self.log[relative] = len(blob)
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self.log_path.write_text(json.dumps(self.log, indent=1, sort_keys=True))
        return path if blob else None

    # --- what to ask for ----------------------------------------------------------------

    def events(self) -> list[dict[str, Any]]:
        return [e for e in self.protocol["events"]["table"] if e["tier"] != "excluded"]

    def window(self, event: dict[str, Any]) -> tuple[datetime, datetime]:
        origin = datetime.fromisoformat(event["origin_time_utc"])
        limits = self.protocol["data"]["observed_window_s"]
        return (
            origin - timedelta(seconds=limits["before_origin"]),
            origin + timedelta(seconds=limits["after_origin"]),
        )

    def pool(self, event: dict[str, Any]) -> dict[str, dict[str, float]]:
        """station -> {band: lowest sample rate} of permanent stations open over the window."""
        path = REPO / RAW / f"stations/pool_{event['event_id']}.txt"
        out: dict[str, dict[str, float]] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#") or not line.strip():
                continue
            fields = [f.strip() for f in line.split("|")]
            if fields[0][0] in "0123456789XYZ":
                continue  # temporary network
            band, rate = fields[3][:2], float(fields[14])
            bands = out.setdefault(f"{fields[0]}.{fields[1]}", {})
            bands[band] = min(rate, bands.get(band, rate))
        return out

    # --- steps --------------------------------------------------------------------------

    def metadata(self) -> None:
        site = self.protocol["events"]["rules"]["reference_site"]
        stations: set[str] = {
            s["station"] for s in self.protocol["stations"]["primary"] if s["metadata_epochs_utc"]
        }
        for event in self.events():
            start, end = self.window(event)
            url = (
                f"{BASE}/station/1/query?latitude={site['latitude']}&longitude={site['longitude']}"
                f"&minradius=0.5&maxradius=15&cha=LHZ,BHZ,HHZ&start={start:%Y-%m-%dT%H:%M:%S}"
                f"&end={end:%Y-%m-%dT%H:%M:%S}&level=channel&format=text"
            )
            self.get(
                url,
                f"stations/pool_{event['event_id']}.txt",
                source=DataSource.fdsn_waveforms,
                level="station-text-channel",
                event_id=event["event_id"],
            )
            stations |= set(self.pool(event))
        for station in sorted(stations):
            network, code = station.split(".")
            url = (
                f"{BASE}/station/1/query?net={network}&sta={code}&cha=LH?,BH?,HH?"
                "&start=2015-04-25&end=2026-12-24&level=response&format=xml"
            )
            self.get(
                url,
                f"stations/{station}.xml",
                source=DataSource.fdsn_waveforms,
                level="stationxml-response",
            )

    def record(self, event: dict[str, Any], station: str, bands: list[str]) -> str | None:
        """The first band of the preference order the service has data in."""
        network, code = station.split(".")
        start, end = self.window(event)
        for band in bands:
            url = (
                f"{BASE}/dataselect/1/query?net={network}&sta={code}&cha={band}?"
                f"&start={start:%Y-%m-%dT%H:%M:%S.%f}&end={end:%Y-%m-%dT%H:%M:%S.%f}&nodata=204"
            )
            path = self.get(
                url,
                f"{event['event_id']}/{station}.{band}.mseed",
                source=DataSource.fdsn_waveforms,
                level="miniseed-raw",
                event_id=event["event_id"],
                window=(start, end),
            )
            if path is not None:
                return band
        return None

    def primary(self) -> None:
        jobs = []
        for event in self.events():
            pool = self.pool(event)
            for row in event["primary_geometry"]:
                station = row["station"]
                if station not in pool:
                    continue
                jobs.append((event, station, [b for b in BANDS if b in pool[station]]))
        self.run(jobs)

    def auxiliary(self) -> None:
        primary = {s["station"] for s in self.protocol["stations"]["primary"]}
        jobs = []
        for event in self.events():
            for station, bands in self.pool(event).items():
                if station not in primary:
                    order = [b for b in BANDS if b in bands]
                    jobs.append((bands[order[0]], event, station, order))
        jobs.sort(key=lambda j: (j[0], j[2], j[1]["event_id"]))
        self.run([(e, s, b) for _, e, s, b in jobs])

    def run(self, jobs: list[tuple[dict[str, Any], str, list[str]]]) -> None:
        def one(job: tuple[dict[str, Any], str, list[str]]) -> None:
            if self.spent() > OBSERVED_CAP_BYTES:
                print("cap reached, left out:", job[0]["event_id"], job[1])
                return
            band = self.record(*job)
            print(job[0]["event_id"], job[1], band or "no data", f"{self.spent() / 1e6:.0f} MB")

        with ThreadPoolExecutor(3) as executor:
            list(executor.map(one, jobs))

    def gdm52(self) -> None:
        periods = (25, 27, 30, 32, 35, 40, 45, 50, 60, 75, 100, 125, 150)
        for wave, suffix in (("L", 0), ("R", 1)):
            for period in periods:
                name = f"{wave}{period:03d}_{suffix}_GDM52.pix.gz"
                self.get(
                    GDM52 + name,
                    f"gdm52/{name}",
                    source=DataSource.source_document,
                    level="phase-velocity-map",
                    note=GDM52_NOTE,
                    terms=GDM52 + "dispersion_maps.html",
                )
                time.sleep(1)


def main() -> None:
    fetcher = Fetcher()
    for step in sys.argv[1:]:
        getattr(fetcher, step)()
        print(step, "done:", len(fetcher.log), "requests,", f"{fetcher.spent() / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
