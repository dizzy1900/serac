"""Fetch what a free NASA Earthdata account opens for the river bed, in one command.

    uv run python scripts/bed_evidence_earthdata.py --dry-run
    uv run python scripts/bed_evidence_earthdata.py

The first line needs no account: it asks NASA's public catalogue what exists over the corridor
and prints what the second line would load and how large it is. It writes nothing.

The second line loads it. It reads a bearer token from the environment variable
`EARTHDATA_TOKEN` and refuses to start without one. The token is sent only to the two NASA hosts
named in `TOKEN_HOSTS`, it is never printed, and it is written to no file. `docs/BED_EVIDENCE.md`
says how the owner gets a token and which licence pages have to be accepted.

What is loaded, each file with a row in `data/manifest.jsonl`:

- `hma8m`  windows of the High Mountain Asia 8 m elevation models (NSIDC) along the river: the
           dated strips, newest first, and the mosaic tiles last, because only dated strips can be
           witnesses (`reports/bed_evidence/PLAN.md` section 7);
- `atl03`  the original ICESat-2 photons inside a belt along the river, cut on NASA's side by the
           Harmony service, so that no whole file of several gigabytes is loaded;
- `gedi`   the ground heights of the GEDI laser (L2A) inside the same belt, cut the same way.

Only data acquired **before 26 August 2026** are asked for, and a file whose name carries a later
date is refused. The size limit (`--limit-mb`, default 400) is shared between the three kinds. For
the laser files the bytes are counted as they arrive, and a file that would cross its kind's share
is dropped; the bytes received of it are reported and not kept. For the elevation windows the
size is 4 bytes a cell, reckoned before the window is read. When a kind reaches its share the run
goes on to the next kind. **With the default limit not everything is loaded:** the dry run says
what is left out.

**This command has never run against the live services with a token.** An AI agent wrote it
without an account; the requests follow NASA's public documentation, and the offline tests use
made-up answers (`tests/fixtures/synthetic/bed_evidence/`). The first real run may need a fix.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import numpy as np

AOI = "lhende-khola-trishuli"
EPSG = 32645
BOX = (84.95, 27.78, 85.49, 28.35)
"""West, south, east, north: the river line with about 2 km to spare."""
BEFORE = "2026-08-25T23:59:59Z"
BEFORE_DAY = "2026-08-26"
"""Nothing acquired on or after this day is asked for or kept."""
RAW = "data/raw/bed_evidence"
USER_AGENT = "research-client/1.0"
ADAPTER = "scripts/bed_evidence_earthdata.py"
ADAPTER_VERSION = "0.1.0"
ENV_TOKEN = "EARTHDATA_TOKEN"
DEFAULT_LIMIT_MB = 400
HARD_LIMIT_MB = 5000
"""CLAUDE.md asks a person before any download over 5 GB; this command never goes there."""
MIN_FREE_BYTES = 6_000_000_000
"""The machine is shared: nothing is written when less than this is free."""

CMR = "https://cmr.earthdata.nasa.gov/search"
HARMONY = "https://harmony.earthdata.nasa.gov"
LOGIN_HOST = "urs.earthdata.nasa.gov"
TOKEN_HOSTS = frozenset({"harmony.earthdata.nasa.gov", "data.nsidc.earthdatacloud.nasa.gov"})
"""The only hosts that ever see the token, and only over https."""

BELT_LASER_M = 300.0
"""Photons and footprints are asked for within this distance of the river line."""
RESULT_NAME = re.compile(r"(?:ATL03|GEDI02_A)_[0-9A-Za-z_.-]{10,150}")
"""What the name of a laser result may look like; a name of any other form is refused."""
BELT_MODEL_M = 1500.0
"""Elevation windows reach this far, so that open ground away from the river is inside."""
PIECE_M = 5000.0
"""The river is cut into pieces of this length; each gives one window per elevation file."""
POLL_SECONDS = 15.0
POLL_LIMIT = 240

SHARES = {"hma8m": 0.5, "atl03": 0.35, "gedi": 0.15}
"""How the size limit is split. What one kind leaves unused goes to the next."""

ATL03_VARIABLES = tuple(
    f"gt{n}{side}/{name}"
    for n in (1, 2, 3)
    for side in ("l", "r")
    for name in (
        "heights/h_ph",
        "heights/lat_ph",
        "heights/lon_ph",
        "heights/delta_time",
        "heights/signal_conf_ph",
        "heights/quality_ph",
        "geophys_corr/delta_time",
        "geophys_corr/geoid",
        "geophys_corr/geoid_free2mean",
    )
)
GEDI_BEAMS = ("0000", "0001", "0010", "0011", "0101", "0110", "1000", "1011")
GEDI_VARIABLES = tuple(
    f"/BEAM{beam}/{name}"
    for beam in GEDI_BEAMS
    for name in (
        "elev_lowestmode",
        "lat_lowestmode",
        "lon_lowestmode",
        "delta_time",
        "quality_flag",
        "degrade_flag",
        "sensitivity",
        "surface_flag",
        "solar_elevation",
        "shot_number",
        "digital_elevation_model",
    )
)
"""`digital_elevation_model` is TanDEM-X as GEDI carries it. It is kept to mark shots, never as
a level: it is not independent of GLO-30."""

LASER: dict[str, dict[str, Any]] = {
    "atl03": {
        "short_name": "ATL03",
        "version": "007",
        "variables": ATL03_VARIABLES,
        "first_year": 2018,
        "guess_bytes": 2_000_000,
        "level": "ICESat-2 ATL03 photons, version 007, cut to the river belt by Harmony",
        "licence": (
            "As the CMR collection record of ATL03 version 007 states (read 2027-01-01): freely, "
            "openly and fully available to use without restrictions, provided the data are cited "
            "as NSIDC recommends. Access needs an Earthdata login."
        ),
    },
    "gedi": {
        "short_name": "GEDI02_A",
        "version": "002",
        "variables": GEDI_VARIABLES,
        "first_year": 2019,
        "guess_bytes": 200_000,
        "level": "GEDI L2A ground heights, version 002, cut to the river belt by Harmony",
        "licence": (
            "The CMR collection record of GEDI02_A version 002 (read 2027-01-01) gives no licence "
            "text, only a link to NASA's data use policy. Understood to be open NASA data; not "
            "verified at source."
        ),
    },
}
HMA = {
    "HMA_DEM8m_MOS": "C3249536691-NSIDC_CPRD",
    "HMA_DEM8m_AT": "C3249536271-NSIDC_CPRD",
    "HMA_DEM8m_CT": "C3249546468-NSIDC_CPRD",
}
LICENCE_HMA = (
    "As the CMR collection record of HMA_DEM8m_MOS version 1 states (read 2027-01-01): available "
    "to use provided that the data are cited as NSIDC recommends and that the DigitalGlobe "
    "copyright and NGA NextView licence guidance is followed for attribution and sharing of all "
    "image data. Access needs an Earthdata login."
)
LICENCE_CMR = "NASA CMR search metadata; no licence is stated in the answer"


class RefusedError(RuntimeError):
    """The run must stop: no token, a login page, the size limit, or too little disk."""


class LimitReachedError(RefusedError):
    """The next bytes would cross the size limit."""


def forms_of(token: str | None) -> list[str]:
    """The token as it stands, as an address would carry it, and in base64 with and without its
    header. A server may echo any of them."""
    if not token:
        return []
    forms = {token, quote(token, safe=""), json.dumps(token)[1:-1], token.replace("/", "\\/")}
    for text in (token, f"Bearer {token}"):
        raw = base64.b64encode(text.encode()).decode().rstrip("=")
        forms |= {raw, raw.replace("+", "-").replace("/", "_")}
    return sorted(forms, key=len, reverse=True)


def redact(text: str, token: str | None) -> str:
    """`text` without the token and without the query part of any address (signed links)."""
    for form in forms_of(token):
        text = re.sub(re.escape(form), "[EARTHDATA_TOKEN]", text, flags=re.IGNORECASE)
    return re.sub(r"(https?://[^\s?\"']+)\?[^\s\"']*", r"\1?[query removed]", text)


class BearerForNasaHosts(httpx.Auth):
    """Adds the token to a request only when it goes to one of `TOKEN_HOSTS` over https."""

    def __init__(self, token: str) -> None:
        self._token = token

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        if (
            request.url.scheme == "https"
            and request.url.host in TOKEN_HOSTS
            and request.url.port in (None, 443)
        ):
            request.headers["Authorization"] = f"Bearer {self._token}"
        else:
            request.headers.pop("Authorization", None)
        yield request


@dataclass
class Item:
    """One thing the run would load."""

    kind: str
    name: str
    day: str
    url: str
    bytes_guess: int
    exact: bool
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class Run:
    """What a run needs from outside; the tests replace each part."""

    repo: Path
    say: Callable[[str], None]
    transport: httpx.BaseTransport | None = None
    sleep: Callable[[float], None] = time.sleep
    open_raster: Callable[[str], Any] | None = None
    free_bytes: Callable[[Path], int] = lambda p: shutil.disk_usage(p).free


# --- the public catalogue: no token ---------------------------------------------------------------


def public_client(run: Run) -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=120, transport=run.transport)


def cmr_granules(client: httpx.Client, query: str) -> tuple[str, list[dict[str, Any]]]:
    url = (
        f"{CMR}/granules.json?{query}&bounding_box={','.join(str(v) for v in BOX)}"
        f"&temporal=2000-01-01T00:00:00Z,{BEFORE}&page_size=2000&sort_key=start_date"
    )
    response = client.get(url)
    if response.status_code != 200:
        raise RefusedError(f"NASA's catalogue answered {response.status_code} for {query}")
    entries: list[dict[str, Any]] = response.json()["feed"]["entry"]
    return url, entries


def day_of(name: str) -> str | None:
    """The acquisition day a file name carries, as YYYY-MM-DD, or None."""
    match = re.search(r"(?:ATL\d\d|HMA_DEM8m_[AC]T)_(\d{4})(\d{2})(\d{2})", name)
    if match:
        return f"{match[1]}-{match[2]}-{match[3]}"
    match = re.search(r"GEDI\d\d_[AB]_(\d{4})(\d{3})", name)
    if match:
        day = datetime.strptime(f"{match[1]}{match[2]}", "%Y%j").replace(tzinfo=UTC)
        return day.strftime("%Y-%m-%d")
    return None


def before_the_event(day: str | None) -> bool:
    return day is not None and day < BEFORE_DAY


def river(repo: Path) -> tuple[np.ndarray, np.ndarray]:
    """The committed river line in UTM 45N: points and distance along it."""
    from serac.models.runout.corridor import load_frame

    frame = load_frame(repo / "data" / "aoi" / AOI, EPSG)
    return np.asarray(frame.points, dtype=np.float64), np.asarray(frame.chainage, np.float64)


def belt_geojson(repo: Path, half_width_m: float) -> dict[str, Any]:
    """The belt along the river as one GeoJSON polygon in longitude and latitude."""
    from pyproj import Transformer
    from shapely.geometry import LineString, mapping
    from shapely.ops import transform

    points, _ = river(repo)
    belt = LineString(points).buffer(half_width_m).simplify(20.0)
    to_lonlat = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
    geometry = mapping(transform(to_lonlat, belt))
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {}, "geometry": geometry}],
    }


def pieces(repo: Path) -> list[dict[str, Any]]:
    """The river in pieces of `PIECE_M`, each with the box of its belt in UTM 45N."""
    from shapely.geometry import LineString

    points, chainage = river(repo)
    out = []
    for start in np.arange(0.0, float(chainage[-1]), PIECE_M):
        pick = (chainage >= start) & (chainage <= start + PIECE_M)
        if pick.sum() < 2:
            continue
        line = LineString(points[pick])
        out.append(
            {
                "km_from": round(start / 1000.0, 1),
                "km_to": round(min(start + PIECE_M, float(chainage[-1])) / 1000.0, 1),
                "line": line,
                "bounds": line.buffer(BELT_MODEL_M).bounds,
            }
        )
    return out


def footprint(entry: dict[str, Any]) -> Any:
    """A granule's outline from the catalogue, as a polygon in longitude and latitude."""
    from shapely.geometry import Polygon

    values = [float(v) for v in entry["polygons"][0][0].split()]
    return Polygon(list(zip(values[1::2], values[0::2], strict=True)))


def data_url(entry: dict[str, Any]) -> str:
    for link in entry["links"]:
        if link["rel"].endswith("/data#") and link["href"].startswith("https://"):
            return str(link["href"])
    raise RefusedError(f"the catalogue gives no https address for {entry['title']}")


def hma_items(repo: Path, client: httpx.Client) -> list[Item]:
    """One item per elevation file and river piece that the file's outline touches."""
    from pyproj import Transformer
    from shapely.ops import transform

    to_lonlat = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
    parts = pieces(repo)
    items: list[Item] = []
    for short_name, concept in sorted(HMA.items(), key=lambda kv: kv[0].endswith("MOS")):
        _, entries = cmr_granules(client, f"collection_concept_id={concept}")
        rows = []
        for entry in entries:
            name = entry["title"]
            mosaic = short_name.endswith("MOS")
            day = entry["time_end"][:10] if mosaic else day_of(name)
            if not before_the_event(day):
                continue
            rows.append((day, name, entry))
        rows.sort(key=lambda r: str(r[0]), reverse=True)
        for day, name, entry in rows:
            outline = footprint(entry)
            for part in parts:
                if not transform(to_lonlat, part["line"]).intersects(outline):
                    continue
                west, south, east, north = part["bounds"]
                cells = int((east - west) / 8.0) * int((north - south) / 8.0)
                items.append(
                    Item(
                        kind="hma8m",
                        name=f"{name.removesuffix('.tif')}_km{part['km_from']:05.1f}",
                        day=str(day),
                        url=data_url(entry),
                        bytes_guess=cells * 4,
                        exact=False,
                        detail={
                            "product": short_name,
                            "granule": name,
                            "bounds_utm45n": [round(v, 1) for v in part["bounds"]],
                            "km_from": part["km_from"],
                            "km_to": part["km_to"],
                        },
                    )
                )
    return items


def laser_items(client: httpx.Client, kind: str) -> list[Item]:
    """One item per file of the laser product that touches the corridor's box."""
    spec = LASER[kind]
    _, entries = cmr_granules(client, f"short_name={spec['short_name']}&version={spec['version']}")
    items = []
    for entry in entries:
        day = day_of(entry["title"])
        if not before_the_event(day) or entry["time_start"][:10] >= BEFORE_DAY:
            continue
        items.append(
            Item(
                kind=kind,
                name=entry["title"].removesuffix(".h5"),
                day=str(day),
                url=f"{HARMONY}/{entry['collection_concept_id']}",
                bytes_guess=int(spec["guess_bytes"]),
                exact=False,
                detail={
                    "granule_id": entry["id"],
                    "collection": entry["collection_concept_id"],
                    "whole_file_mb": round(float(entry.get("granule_size", 0.0)), 1),
                },
            )
        )
    items.sort(key=lambda i: i.day, reverse=True)
    return items


def plan(run: Run, kinds: tuple[str, ...]) -> list[Item]:
    items: list[Item] = []
    with public_client(run) as client:
        for kind in kinds:
            items.extend(
                hma_items(run.repo, client) if kind == "hma8m" else laser_items(client, kind)
            )
    return items


def tell_plan(run: Run, items: list[Item], kinds: tuple[str, ...], limit: int) -> None:
    run.say(f"Size limit: {limit / 1e6:.0f} MB in all. Nothing from 26 August 2026 or later.")
    left = 0.0
    for kind in kinds:
        mine = [i for i in items if i.kind == kind]
        share = limit * SHARES[kind] / sum(SHARES[k] for k in kinds) + left
        total = sum(i.bytes_guess for i in mine)
        days = sorted(i.day for i in mine)
        span = f"{days[0]} to {days[-1]}" if days else "none"
        run.say(
            f"{kind}: {len(mine)} requests, acquired {span}; about {total / 1e6:.0f} MB "
            f"if all were loaded; this run allows it {share / 1e6:.0f} MB"
        )
        if kind == "hma8m":
            files = sorted({i.detail["granule"] for i in mine})
            run.say(
                f"  {len(files)} elevation files, as windows of {PIECE_M / 1000:.0f} km of river"
            )
            run.say("  the size is an upper bound: cells times 4 bytes, before compression")
        else:
            whole = sum(i.detail["whole_file_mb"] for i in mine)
            run.say(
                f"  the whole files are {whole / 1000:.0f} GB and are NOT loaded: NASA's Harmony "
                f"service cuts them to {BELT_LASER_M:.0f} m either side of the river"
            )
            run.say("  the size is a guess; the limit is kept by counting what arrives")
        kept, spent = 0, 0
        for item in mine:
            if spent + item.bytes_guess > share:
                break
            kept, spent = kept + 1, spent + item.bytes_guess
        run.say(f"  by these sizes the run would load {kept} of {len(mine)}, newest first")
        left = share - spent


# --- loading: with the token ----------------------------------------------------------------------


class Loader:
    """Requests with the token, a running count of bytes, and a ledger row for each file."""

    def __init__(self, run: Run, token: str, limit: int) -> None:
        from serac.adapters.storage.manifest_ledger import JsonlManifestLedger

        self.run = run
        self._token = self.token = token
        self.limit = limit
        self.spent = 0
        self.dropped = 0
        self.failed = 0
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=300,
            follow_redirects=False,
            auth=BearerForNasaHosts(token),
            transport=run.transport,
        )
        self.ledger = JsonlManifestLedger(run.repo / "data" / "manifest.jsonl")
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=run.repo, capture_output=True, text=True, check=False
        )
        self.sha = out.stdout.strip() or None

    def say(self, text: str) -> None:
        self.run.say(redact(text, self._token))

    def check_disk(self) -> None:
        free = self.run.free_bytes(self.run.repo)
        if free < MIN_FREE_BYTES:
            raise RefusedError(f"stopped: only {free / 1e9:.1f} GB free on this disk")

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """One request, following redirects by hand and never to the login page."""
        for _ in range(6):
            response = self.client.request(method, url, **kwargs)
            if response.status_code not in (301, 302, 303, 307, 308):
                return response
            url = str(response.next_request.url) if response.next_request else ""
            if httpx.URL(url).host == LOGIN_HOST:
                raise RefusedError(
                    "NASA sent this request to its login page. The token is missing, expired or "
                    "wrong, or a licence page has not been accepted (docs/BED_EVIDENCE.md). "
                    "Nothing was sent to the login page."
                )
            if response.status_code == 303:
                method, kwargs = "GET", {}
        raise RefusedError("too many redirects")

    def download(self, url: str, path: Path, allowed: int) -> tuple[int, str]:
        """Stream `url` into `path`; drop the file and stop if it would cross `allowed` bytes."""
        self.check_disk()
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(6):
            with self.client.stream("GET", url) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    url = str(response.next_request.url) if response.next_request else ""
                    if httpx.URL(url).host == LOGIN_HOST:
                        raise RefusedError("NASA sent a download to its login page: stopped")
                    continue
                if response.status_code != 200:
                    raise httpx.HTTPError(f"download answered {response.status_code}")
                digest, size = hashlib.sha256(), 0
                part = path.with_name(path.name + ".part")
                try:
                    with part.open("wb") as handle:
                        for chunk in response.iter_bytes(1 << 16):
                            size += len(chunk)
                            if size > allowed:
                                self.dropped += size
                                raise LimitReachedError("the size limit would be crossed")
                            digest.update(chunk)
                            handle.write(chunk)
                    part.replace(path)
                finally:
                    part.unlink(missing_ok=True)
                self.spent += size
                return size, digest.hexdigest()
        raise RefusedError("too many redirects")

    def row(self, item: Item, **fields: Any) -> None:
        from serac.domain.manifest import DataSource, ManifestEntry, Provenance

        licence = LICENCE_HMA if item.kind == "hma8m" else str(LASER[item.kind]["licence"])
        if "notes" in fields:
            fields["notes"] = redact(str(fields["notes"]), self._token)[:500]
        self.failed += str(fields.get("status")) == "failed"
        written = f"{item.name} {item.url} {fields}"
        if any(form.lower() in written.lower() for form in forms_of(self._token)):
            raise RefusedError("a ledger row would have carried the token: stopped, not written")
        self.ledger.append(
            ManifestEntry(
                source=DataSource.source_document,
                product_id=f"bed_evidence/{item.kind}/{item.name}",
                aoi_id=AOI,
                url=item.url,
                licence=licence,
                provenance=Provenance.real,
                bbox_4326=BOX,
                adapter=ADAPTER,
                adapter_version=ADAPTER_VERSION,
                serac_git_sha=self.sha,
                **fields,
            )
        )


def harmony_job(
    load: Loader, kind: str, concept: str, year: int, shape: dict[str, Any]
) -> list[str]:
    """Ask Harmony for one year of one product inside the belt; the addresses of the results."""
    spec = LASER[kind]
    stop = min(f"{year}-12-31T23:59:59Z", BEFORE)
    response = load.request(
        "POST",
        f"{HARMONY}/{concept}/ogc-api-coverages/1.0.0/collections/parameter_vars/coverage/rangeset",
        data={
            "variable": ",".join(spec["variables"]),
            "subset": f'time("{year}-01-01T00:00:00Z":"{stop}")',
            "forceAsync": "true",
            "skipPreview": "true",
        },
        files={"shape": ("belt.geojson", json.dumps(shape).encode(), "application/geo+json")},
    )
    if response.status_code != 200:
        raise httpx.HTTPError(f"Harmony answered {response.status_code}")
    job = response.json()
    job_id = str(job["jobID"])
    if not re.fullmatch(r"[0-9a-f-]{8,64}", job_id):  # nothing else a server sends is repeated
        raise httpx.HTTPError("Harmony gave a job number of an unknown form")
    for _ in range(POLL_LIMIT):
        status = job.get("status")
        if status in ("successful", "complete_with_errors"):
            break
        if status in ("failed", "canceled"):
            raise httpx.HTTPError(f"Harmony job {job_id} ended as {status}")
        load.run.sleep(POLL_SECONDS)
        job = load.request("GET", f"{HARMONY}/jobs/{job_id}").json()
    else:
        raise httpx.HTTPError(f"Harmony job {job_id} did not finish in time")
    return [str(link["href"]) for link in job.get("links", []) if link.get("rel") == "data"]


def load_laser(load: Loader, kind: str, items: list[Item], allowed: int) -> None:
    from serac.domain.manifest import ManifestStatus

    spec = LASER[kind]
    start = load.spent
    shape = belt_geojson(load.run.repo, BELT_LASER_M)
    years = sorted({int(i.day[:4]) for i in items}, reverse=True)
    for year in years:
        item = Item(kind, f"{spec['short_name']}_{year}", f"{year}", HARMONY, 0, False)
        try:
            links = harmony_job(load, kind, items[0].detail["collection"], year, shape)
        except httpx.HTTPError as error:
            load.say(f"{kind} {year}: no result ({error})")
            load.row(
                item,
                product_level=str(spec["level"]),
                status=ManifestStatus.failed,
                params={"year": year},
                notes=str(error),
            )
            continue
        load.say(f"{kind} {year}: {len(links)} result files")
        for link in sorted(links, reverse=True):
            name = link.split("?")[0].rsplit("/", 1)[-1]
            if redact(link.split("?")[0], load.token) != link.split("?")[0]:
                load.say("  refused a result: its address carries the token")
                continue
            if not RESULT_NAME.fullmatch(name):
                load.say("  refused a result: its name is not one of this product")
                continue
            if not before_the_event(day_of(name)):
                load.say(f"  refused {name}: its name carries no day before {BEFORE_DAY}")
                continue
            path = load.run.repo / RAW / kind / name
            if path.exists():
                continue
            size, digest = load.download(link, path, allowed - (load.spent - start))
            load.row(
                Item(
                    kind, name.rsplit(".", 1)[0], str(day_of(name)), link.split("?")[0], size, True
                ),
                product_level=str(spec["level"]),
                path=str(path.relative_to(load.run.repo)),
                sha256=digest,
                size_bytes=size,
                retrieved_at=datetime.now(tz=UTC),
                status=ManifestStatus.fetched,
                params={"belt_m": BELT_LASER_M, "variables": len(spec["variables"])},
                licence_source_url=f"{CMR}/collections.umm_json?short_name={spec['short_name']}"
                f"&version={spec['version']}",
            )


def open_remote(load: Loader, url: str) -> Any:
    """Open an elevation file for window reads through the signed address NASA redirects to."""
    import rasterio

    if load.run.open_raster is not None:
        return load.run.open_raster(url)
    with load.client.stream("GET", url, headers={"Range": "bytes=0-0"}) as response:
        pass  # the status and the redirect are enough; a body is never read
    target = url
    if response.status_code in (301, 302, 303, 307, 308) and response.next_request is not None:
        target = str(response.next_request.url)
        if httpx.URL(target).host == LOGIN_HOST:
            raise RefusedError(
                "NASA sent this request to its login page. The token is missing, expired or "
                "wrong, or a licence page has not been accepted (docs/BED_EVIDENCE.md)."
            )
    elif response.status_code not in (200, 206):
        raise httpx.HTTPError(f"the elevation file answered {response.status_code}")
    if target == url:
        raise httpx.HTTPError("no signed address was given; a token cannot be passed to GDAL here")
    try:
        return rasterio.open(f"/vsicurl/{target}")
    except rasterio.errors.RasterioError as error:
        raise httpx.HTTPError("the elevation file could not be opened for window reads") from error


def load_hma(load: Loader, items: list[Item], allowed: int) -> None:
    import rasterio

    start = load.spent
    by_file: dict[str, list[Item]] = {}
    for item in items:
        by_file.setdefault(item.detail["granule"], []).append(item)
    gdal = rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO", CPL_CURL_VERBOSE="NO"
    )
    with gdal:
        _load_hma_files(load, by_file, start, allowed)


def _load_hma_files(load: Loader, by_file: dict[str, list[Item]], start: int, allowed: int) -> None:
    import rasterio
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    from serac.domain.manifest import ManifestStatus

    for granule, parts in by_file.items():
        try:
            source = open_remote(load, parts[0].url)
        except httpx.HTTPError as error:
            load.say(f"{granule}: not opened ({error})")
            load.row(
                parts[0],
                product_level=parts[0].detail["product"],
                status=ManifestStatus.failed,
                params={"granule": granule},
                notes=str(error),
            )
            continue
        with source:
            for item in parts:
                path = load.run.repo / RAW / "hma8m" / f"{item.name}.tif"
                if path.exists():
                    continue
                bounds = transform_bounds(f"EPSG:{EPSG}", source.crs, *item.detail["bounds_utm45n"])
                window = from_bounds(*bounds, transform=source.transform)
                window = window.round_offsets().round_lengths()
                whole = rasterio.windows.Window(0, 0, source.width, source.height)
                if not rasterio.windows.intersect(window, whole):
                    continue
                window = window.intersection(whole)
                cost = int(window.width) * int(window.height) * 4
                if load.spent - start + cost > allowed:
                    raise LimitReachedError("the size limit would be crossed")
                load.check_disk()
                data = source.read(1, window=window)
                load.spent += cost
                if source.nodata is not None and np.all(data == source.nodata):
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                profile = {
                    "driver": "GTiff",
                    "height": data.shape[0],
                    "width": data.shape[1],
                    "count": 1,
                    "dtype": data.dtype,
                    "crs": source.crs,
                    "transform": source.window_transform(window),
                    "nodata": source.nodata,
                    "compress": "deflate",
                }
                with rasterio.open(path, "w", **profile) as out:
                    out.write(data, 1)
                    out.update_tags(
                        source_granule=granule,
                        source_url=item.url,
                        day=item.day,
                        km_from=item.detail["km_from"],
                        km_to=item.detail["km_to"],
                    )
                load.row(
                    item,
                    product_level=f"{item.detail['product']} version 1, a window",
                    path=str(path.relative_to(load.run.repo)),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    size_bytes=path.stat().st_size,
                    retrieved_at=datetime.now(tz=UTC),
                    status=ManifestStatus.fetched,
                    params={**item.detail, "cells_read": int(window.width) * int(window.height)},
                    licence_source_url=f"{CMR}/collections.umm_json?concept_id="
                    f"{HMA[item.detail['product']]}",
                    notes="A window read of the original file; the acquisition day is the one in "
                    "the file's name, or for a mosaic the last day of its span.",
                )
        load.say(f"{granule}: done; {load.spent / 1e6:.0f} MB so far")


def fetch(run: Run, token: str, kinds: tuple[str, ...], limit: int) -> int:
    load = Loader(run, token, limit)
    left = 0.0
    try:
        items = plan(run, kinds)
        for kind in kinds:
            share = int(limit * SHARES[kind] / sum(SHARES[k] for k in kinds) + left)
            before = load.spent
            mine = [i for i in items if i.kind == kind]
            try:
                if kind == "hma8m":
                    load_hma(load, mine, share)
                else:
                    load_laser(load, kind, mine, share)
            except LimitReachedError:
                load.say(f"{kind}: stopped at its share of the size limit; the rest was not loaded")
            left = share - (load.spent - before)
    except RefusedError as error:
        load.say(f"STOPPED: {error}")
        return 2
    except Exception as error:
        load.say(f"STOPPED on an error: {type(error).__name__}: {error}")
        return 1
    finally:
        load.client.close()
    load.say(
        f"Kept {load.spent / 1e6:.1f} MB of {limit / 1e6:.0f} MB allowed. Received and dropped "
        f"because a file would have crossed its share: {load.dropped / 1e6:.1f} MB."
    )
    if load.failed:
        load.say(f"{load.failed} requests gave no result; each has a `failed` row in the ledger.")
        return 1
    return 0


def main(argv: list[str] | None = None, run: Run | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--dry-run", action="store_true", help="say what would be loaded; load nothing"
    )
    parser.add_argument("--what", default="hma8m,atl03,gedi", help="kinds, in the order to load")
    parser.add_argument("--limit-mb", type=int, default=DEFAULT_LIMIT_MB)
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    run = run or Run(repo=args.repo, say=print)
    kinds = tuple(k for k in args.what.split(",") if k)
    if not kinds or any(k not in SHARES for k in kinds):
        run.say(f"--what takes some of: {', '.join(SHARES)}")
        return 2
    if not 1 <= args.limit_mb <= HARD_LIMIT_MB:
        run.say(f"--limit-mb must lie between 1 and {HARD_LIMIT_MB}")
        return 2
    limit = args.limit_mb * 1_000_000
    if args.dry_run:
        try:
            tell_plan(run, plan(run, kinds), kinds, limit)
        except RefusedError as error:
            run.say(f"STOPPED: {error}")
            return 2
        run.say("Dry run: nothing was loaded, nothing was written, and no token was read.")
        return 0
    token = os.environ.get(ENV_TOKEN, "").strip()
    if token and not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", token):
        run.say(
            f"REFUSED: {ENV_TOKEN} holds a space, a line break or another sign that no token "
            "has. Nothing was asked for. Paste the token again, alone."
        )
        return 2
    if not token:
        run.say(
            f"REFUSED: the environment variable {ENV_TOKEN} is not set. Nothing was asked for "
            "and nothing was loaded. docs/BED_EVIDENCE.md says how to get a token. "
            "Use --dry-run to see what would be loaded."
        )
        return 2
    return fetch(run, token, kinds, limit)


if __name__ == "__main__":
    sys.exit(main())
