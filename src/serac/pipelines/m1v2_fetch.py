"""Fetch the continuous records M1 v2 is developed and tested on. Open FDSN data only.

One stream is one time span around one lattice centre. Its sites come from
`serac.models.discriminator.lp_sites`: a site is kept only if it returns at least 95% of the
span, and the next candidate is tried otherwise. All sites of a stream go into one MiniSEED file
under the gitignored `data/raw/m1v2/`, with one ledger row per file, and the choice of sites is
returned for the committed stream table.

Three limits are enforced here and not left to the operator: nothing is fetched when free disk is
below `MIN_FREE_BYTES`, nothing past `HARD_CAP_BYTES` in total, and no file is fetched twice.
"""

from __future__ import annotations

import csv
import io
import shutil
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.errors import SeracError
from serac.models.discriminator.lp_sites import (
    MAX_RADIUS_DEG,
    MIN_AVAILABILITY,
    MIN_RADIUS_DEG,
    Site,
    SitePicker,
)

ADAPTER: Final = "M1v2Fetcher"
ADAPTER_VERSION: Final = "0.1.0"
RAW: Final = Path("data/raw/m1v2")
LEDGER: Final = Path("data/manifest.jsonl")
HARD_CAP_BYTES: Final = 3_000_000_000
MIN_FREE_BYTES: Final = 9_000_000_000
USER_AGENT: Final = "research-client/1.0"
COMCAT_URL: Final = "https://earthquake.usgs.gov/fdsnws/event/1/query"

CENTRES: Final[dict[str, str]] = {
    "earthscope": "https://service.earthscope.org",
    "geofon": "https://geofon.gfz.de",
    "resif": "https://ws.resif.fr",
    "orfeus": "https://www.orfeus-eu.org",
    "ingv": "https://webservices.ingv.it",
    "eth": "https://eida.ethz.ch",
}
# The European nodes hold nothing within 20 degrees of the other regions, and one of them takes
# ten seconds to say so. They are asked only where they can answer.
EUROPEAN_CENTRES: Final = frozenset({"resif", "orfeus", "ingv", "eth"})
WINDOWS_PER_REQUEST: Final = 8
PREFETCH_MAX_SPAN_S: Final = 6 * 3600.0
FDSN_TERMS_URL: Final = "https://www.earthscope.org/terms-of-service/"
COMCAT_TERMS_URL: Final = (
    "https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits"
)


class FetchLimitError(SeracError):
    """A download was refused because of the disk or volume limit."""


class StreamSpec(BaseModel):
    """What to fetch: a span of time around a lattice centre."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stream_id: str = Field(min_length=1)
    split: str
    kind: str
    latitude: float
    longitude: float
    start_utc: AwareDatetime
    end_utc: AwareDatetime
    origin_utc: AwareDatetime | None = None
    source_latitude: float | None = None
    source_longitude: float | None = None
    source_id: str | None = None
    group_id: str | None = None
    notes: str = ""


class StreamRecord(BaseModel):
    """What was fetched for one stream, and what was offered and refused."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    spec: StreamSpec
    sites: list[Site]
    distances_deg: list[float]
    candidates_offered: int
    tried_without_enough_data: dict[str, float] = Field(default_factory=dict)
    path: str | None = None
    sha256: str | None = None
    size_bytes: int = 0
    retrieved_at: AwareDatetime | None = None


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


class Fetcher:
    """Polite, capped, resumable access to the open archives."""

    def __init__(self, repo: Path, *, cap_bytes: int = HARD_CAP_BYTES) -> None:
        self.repo = repo
        self.cap_bytes = cap_bytes
        self.client = httpx.Client(
            timeout=180.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        )
        self.ledger = JsonlManifestLedger(repo / LEDGER)
        self._sites: dict[tuple[str, str, str, str], list[Site]] = {}

    def on_disk(self) -> int:
        root = self.repo / RAW
        return sum(p.stat().st_size for p in root.rglob("*") if p.is_file()) if root.exists() else 0

    def guard(self) -> None:
        free = shutil.disk_usage(self.repo).free
        if free < MIN_FREE_BYTES:
            raise FetchLimitError(f"{free / 1e9:.1f} GB free, below the 9 GB floor")
        used = self.on_disk()
        if used >= self.cap_bytes:
            raise FetchLimitError(f"{used / 1e9:.2f} GB already under {RAW}, at the cap")

    def get(self, url: str, params: dict[str, str], attempts: int = 4) -> bytes | None:
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                response = self.client.get(url, params=params)
                if response.status_code in (204, 404):
                    return None
                response.raise_for_status()
                return response.content
            except httpx.HTTPError as exc:
                last = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status in (400, 401, 403, 413):
                    return None
                time.sleep(2.0**attempt)
        raise SeracError(f"{url} failed after {attempts} attempts: {last}")

    # --- metadata ------------------------------------------------------------------------

    def candidate_sites(self, spec: StreamSpec, channel: str) -> list[Site]:
        """Open sites with `channel` in the annulus, over every centre that answers."""
        key = (
            f"{spec.latitude:.3f}",
            f"{spec.longitude:.3f}",
            f"{spec.start_utc:%Y%m%d}",
            channel,
        )
        if key in self._sites:
            return self._sites[key]
        found: list[Site] = []
        in_europe = 30.0 <= spec.latitude <= 75.0 and -25.0 <= spec.longitude <= 55.0
        for centre, base in CENTRES.items():
            if centre in EUROPEAN_CENTRES and not in_europe:
                continue
            params = {
                "latitude": f"{spec.latitude:.4f}",
                "longitude": f"{spec.longitude:.4f}",
                "minradius": f"{MIN_RADIUS_DEG}",
                "maxradius": f"{MAX_RADIUS_DEG}",
                "channel": channel,
                "level": "channel",
                "starttime": _iso(spec.start_utc),
                "endtime": _iso(spec.end_utc),
                "format": "text",
                "nodata": "204",
            }
            if centre == "earthscope":
                params["includerestricted"] = "false"
            try:
                payload = self.get(f"{base}/fdsnws/station/1/query", params, attempts=2)
            except SeracError:
                continue  # one archive being down narrows the pool; it does not stop the study
            for line in (payload or b"").decode("utf-8", "replace").splitlines():
                fields = line.split("|")
                if line.startswith("#") or len(fields) < 11:
                    continue
                found.append(
                    Site(
                        network=fields[0].strip(),
                        station=fields[1].strip(),
                        latitude=float(fields[4]),
                        longitude=float(fields[5]),
                        centre=centre,
                        elevation_m=float(fields[6] or 0.0),
                        sensor=fields[10].strip()[:80],
                    )
                )
        self._sites[key] = found
        return found

    # --- waveforms -----------------------------------------------------------------------

    def waveform(
        self, site: Site, channel: str, start: datetime, end: datetime
    ) -> tuple[Any | None, float]:
        """One site's best-covered location code, and the fraction of the span it returned."""
        from obspy import read

        payload = self.get(
            f"{CENTRES[site.centre or 'earthscope']}/fdsnws/dataselect/1/query",
            {
                "network": site.network,
                "station": site.station,
                "location": "*",
                "channel": channel,
                "starttime": _iso(start),
                "endtime": _iso(end),
                "nodata": "204",
            },
            attempts=3,
        )
        if not payload:
            return None, 0.0
        return self.best_location(read(io.BytesIO(payload), format="MSEED"), start, end)

    @staticmethod
    def best_location(stream: Any, start: datetime, end: datetime) -> tuple[Any | None, float]:
        """The location code with the most samples, and the fraction of the span it covers."""
        if len(stream) == 0:
            return None, 0.0
        span = (end - start).total_seconds()
        covered: dict[tuple[str, str], float] = {}
        for trace in stream:
            if trace.stats.sampling_rate <= 0:
                continue  # an archive sometimes returns an empty record with no rate
            key = (str(trace.stats.location), str(trace.stats.channel))
            covered[key] = covered.get(key, 0.0) + trace.stats.npts / trace.stats.sampling_rate
        if not covered:
            return None, 0.0
        best = max(sorted(covered), key=lambda k: covered[k])
        picked = stream.select(location=best[0] or "", channel=best[1])
        return picked, min(1.0, covered[best] / span)

    def prefetch(
        self, picker: SitePicker, channel: str, start: datetime, end: datetime
    ) -> dict[str, tuple[Any | None, float]]:
        """First and second choices for every slot in one bulk request per centre.

        Only for short spans: it asks for twice the sites it will keep.
        """
        from obspy import read

        trial = SitePicker(picker.latitude, picker.longitude, picker.candidates)
        wanted: list[Site] = []
        for _ in range(2):
            round_sites: list[Site] = []
            while (step := trial.next_slot()) is not None:
                trial.accept(*step)
                round_sites.append(step[1])
            wanted += round_sites
            for site in round_sites:
                trial.reject(site)
            trial.chosen = [None] * len(trial.targets_deg)
        out: dict[str, tuple[Any | None, float]] = {}
        for centre in sorted({s.centre or "earthscope" for s in wanted}):
            group = [s for s in wanted if (s.centre or "earthscope") == centre]
            body = "".join(
                f"{s.network} {s.station} * {channel} {_iso(start)} {_iso(end)}\n" for s in group
            )
            try:
                response = self.client.post(
                    f"{CENTRES[centre]}/fdsnws/dataselect/1/query", content=body.encode("ascii")
                )
                response.raise_for_status()
            except httpx.HTTPError:
                continue  # each site is then asked for on its own
            stream = (
                read(io.BytesIO(response.content), format="MSEED") if response.content else None
            )
            for site in group:
                mine = (
                    stream.select(network=site.network, station=site.station)
                    if stream is not None
                    else []
                )
                out[site.key] = self.best_location(mine, start, end)
        return out

    def record(
        self, path: Path, *, product: str, url: str, params: dict[str, Any], spec: StreamSpec
    ) -> datetime:
        now = datetime.now(tz=UTC)
        self.ledger.append(
            ManifestEntry(
                source=DataSource.fdsn_waveforms,
                product_id=product,
                product_level="miniseed",
                path=path.relative_to(self.repo).as_posix(),
                url=url,
                params=params,
                sha256=sha256_of_file(path),
                size_bytes=path.stat().st_size,
                retrieved_at=now,
                licence="null: see licence_source_url",
                licence_source_url=FDSN_TERMS_URL,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
                time_start=spec.start_utc,
                time_end=spec.end_utc,
            )
        )
        return now

    def fetch_long_period(self, spec: StreamSpec, channel: str = "LHZ") -> StreamRecord:
        """Fill the stream's site slots and write one file for the whole stream."""
        from obspy import Stream

        self.guard()
        offered = self.candidate_sites(spec, channel)
        picker = SitePicker(spec.latitude, spec.longitude, offered)
        refused: dict[str, float] = {}
        collected = Stream()
        short = (spec.end_utc - spec.start_utc).total_seconds() <= PREFETCH_MAX_SPAN_S
        ready = (
            self.prefetch(picker, channel, spec.start_utc, spec.end_utc)
            if short and picker.candidates
            else {}
        )
        while (step := picker.next_slot()) is not None:
            slot, site = step
            try:
                data, have = ready.get(site.key) or self.waveform(
                    site, channel, spec.start_utc, spec.end_utc
                )
            except Exception:
                data, have = None, -1.0
            if data is None or have < MIN_AVAILABILITY:
                refused[site.key] = round(have, 3)
                picker.reject(site)
                continue
            collected += data
            picker.accept(slot, site)
        sites = picker.sites
        distances = [round(picker.distance(s), 2) for s in sites]
        if not sites:
            return StreamRecord(
                spec=spec,
                sites=[],
                distances_deg=[],
                candidates_offered=len(picker.candidates),
                tried_without_enough_data=refused,
            )
        path = self.repo / RAW / spec.split / spec.stream_id / f"{channel.lower()}.mseed"
        path.parent.mkdir(parents=True, exist_ok=True)
        for trace in collected:
            trace.stats.pop("mseed", None)  # one record length for the whole file
        collected.write(str(path), format="MSEED", reclen=4096)
        when = self.record(
            path,
            product=f"m1v2/{spec.split}/{spec.stream_id}/{channel}",
            url="https://service.earthscope.org/fdsnws/dataselect/1/query",
            params={"channel": channel, "sites": {s.key: s.centre for s in sites}},
            spec=spec,
        )
        return StreamRecord(
            spec=spec,
            sites=sites,
            distances_deg=distances,
            candidates_offered=len(picker.candidates),
            tried_without_enough_data=refused,
            path=path.relative_to(self.repo).as_posix(),
            sha256=sha256_of_file(path),
            size_bytes=path.stat().st_size,
            retrieved_at=when,
        )

    def fetch_short_period(
        self, record: StreamRecord, windows: list[tuple[datetime, datetime]], label: str
    ) -> Path | None:
        """Broadband verticals at a stream's own sites, for the given windows, as one file.

        BHZ where the site has it and HHZ otherwise. A site with neither is simply absent.
        """
        from obspy import Stream, read

        spec = record.spec
        path = self.repo / RAW / spec.split / spec.stream_id / f"{label}.mseed"
        if path.exists() or path.with_suffix(".empty").exists():
            return path if path.exists() else None
        collected = Stream()
        for channel in ("BHZ", "HHZ"):
            have = {f"{t.stats.network}.{t.stats.station}" for t in collected}
            sites = [s for s in record.sites if s.key not in have]
            for centre in sorted({s.centre or "earthscope" for s in sites}):
                group = [s for s in sites if (s.centre or "earthscope") == centre]
                for first in range(0, len(windows), WINDOWS_PER_REQUEST):
                    self.guard()
                    body = "".join(
                        f"{s.network} {s.station} * {channel} {_iso(a)} {_iso(b)}\n"
                        for s in group
                        for a, b in windows[first : first + WINDOWS_PER_REQUEST]
                    )
                    payload = self.post(f"{CENTRES[centre]}/fdsnws/dataselect/1/query", body)
                    if payload:
                        collected += read(io.BytesIO(payload), format="MSEED")
        path.parent.mkdir(parents=True, exist_ok=True)
        kept = Stream([t for t in collected if t.stats.sampling_rate > 0 and t.stats.npts > 1])
        if len(kept) == 0:
            path.with_suffix(".empty").write_text("no data returned\n", encoding="utf-8")
            return None
        for trace in kept:
            trace.stats.pop("mseed", None)
        kept.write(str(path), format="MSEED", reclen=4096)
        self.record(
            path,
            product=f"m1v2/{spec.split}/{spec.stream_id}/{label}",
            url="https://service.earthscope.org/fdsnws/dataselect/1/query",
            params={
                "channels": ["BHZ", "HHZ"],
                "n_windows": len(windows),
                "sites": {s.key: s.centre for s in record.sites},
            },
            spec=spec,
        )
        return path

    def post(self, url: str, body: str, attempts: int = 4) -> bytes | None:
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                response = self.client.post(url, content=body.encode("ascii"))
                if response.status_code in (204, 404):
                    return None
                response.raise_for_status()
                return response.content
            except httpx.HTTPError as exc:
                last = exc
                time.sleep(2.0**attempt)
        raise SeracError(f"{url} failed after {attempts} attempts: {last}")

    # --- catalogue -----------------------------------------------------------------------

    def catalogue(self, name: str, params: dict[str, str]) -> Path:
        """One ComCat query, cached verbatim as CSV."""
        path = self.repo / RAW / "catalogue" / f"{name}.csv"
        if path.exists():
            return path
        self.guard()
        query = {"format": "csv", "eventtype": "earthquake", "orderby": "time-asc", **params}
        payload = self.get(COMCAT_URL, query)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload or b"")
        self.ledger.append(
            ManifestEntry(
                source=DataSource.usgs_comcat,
                product_id=f"m1v2/catalogue/{name}",
                product_level="csv",
                path=path.relative_to(self.repo).as_posix(),
                url=COMCAT_URL,
                params=dict(query),
                sha256=sha256_of_file(path),
                size_bytes=path.stat().st_size,
                retrieved_at=datetime.now(tz=UTC),
                licence="US-PD",
                licence_source_url=COMCAT_TERMS_URL,
                provenance=Provenance.real,
                status=ManifestStatus.fetched,
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
            )
        )
        return path


class Quake(BaseModel):
    """One catalogued earthquake."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    time_utc: AwareDatetime
    latitude: float
    longitude: float
    depth_km: float | None
    magnitude: float


def read_catalogue(path: Path) -> list[Quake]:
    rows = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8")))
    return [
        Quake(
            event_id=row["id"],
            time_utc=datetime.fromisoformat(row["time"].replace("Z", "+00:00")),
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
            depth_km=float(row["depth"]) if row["depth"] else None,
            magnitude=float(row["mag"]),
        )
        for row in rows
        if row["mag"]
    ]


def fetch_all(
    fetcher: Fetcher,
    specs: Iterable[StreamSpec],
    done: dict[str, StreamRecord],
    save: Callable[[dict[str, StreamRecord]], None],
    *,
    budget_s: float = 1e9,
) -> dict[str, StreamRecord]:
    """Fetch every spec not already done, saving the table after each; stops at `budget_s`."""
    started = time.monotonic()
    for spec in specs:
        if spec.stream_id in done:
            continue
        if time.monotonic() - started > budget_s:
            break
        done[spec.stream_id] = fetcher.fetch_long_period(spec)
        save(done)
    return done


def span_around(origin: datetime, before_s: float, after_s: float) -> tuple[datetime, datetime]:
    return origin - timedelta(seconds=before_s), origin + timedelta(seconds=after_s)
