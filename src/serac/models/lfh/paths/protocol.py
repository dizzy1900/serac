"""The pre-registered protocol of the path calibration, and the rules that chose its events.

`reports/lfh_paths/protocol.json` fixes events, stations, bands, windows, quality rules,
methods and decision rules. It was written from catalogue queries and station metadata alone.
This module does three things with it:

* loads it and hashes it canonically, so a test can pin the hash and any later edit shows;
* re-derives the event list from the committed ComCat responses by the stated rules, so the
  list is provably the outcome of magnitude, depth, tensor and contamination rules and not a
  hand-picked set;
* computes the geometry (distance, azimuth, cross-track offset from a Langtang path) that the
  transfer analysis is stratified by.

Nothing here touches a waveform.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from serac.errors import SeracError

#: Where the protocol lives, relative to the repository root.
PROTOCOL_PATH = Path("reports/lfh_paths/protocol.json")
#: The version the measurements were made under; `DEVIATIONS.md` says what it changed and when.
AMENDED_PATH = Path("reports/lfh_paths/protocol-1.1.0.json")
#: The committed catalogue and station-metadata responses the protocol was written from.
FIXTURE_DIR = Path("data/fixtures/lfh_paths")

EARTH_RADIUS_KM = 6371.0


class PathProtocolError(SeracError):
    """The protocol or the catalogue it was written from cannot be read as stated."""


def canonical_sha256(document: Any) -> str:
    """sha256 of a JSON document with sorted keys and no insignificant whitespace."""
    text = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def load_protocol(repo: Path, path: Path = PROTOCOL_PATH) -> dict[str, Any]:
    path = repo / path
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PathProtocolError(f"cannot read the path-calibration protocol at {path}") from exc
    if not isinstance(document, dict):
        raise PathProtocolError(f"{path} does not hold a JSON object")
    return document


def protocol_sha256(repo: Path, path: Path = PROTOCOL_PATH) -> str:
    return canonical_sha256(load_protocol(repo, path))


# --- geometry -----------------------------------------------------------------------------


def distance_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance on a sphere, geographic latitudes taken as they are.

    Used for selection and stratification only. Synthetics use the geocentric conversion in
    `serac.adapters.seismic.syngine`; the two differ by under 0.2 % at these latitudes.
    """
    p1, l1, p2, l2 = (math.radians(v) for v in (lat1, lon1, lat2, lon2))
    cosine = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(l2 - l1)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def azimuth_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Azimuth from point 1 to point 2, degrees clockwise from north, in [0, 360)."""
    p1, l1, p2, l2 = (math.radians(v) for v in (lat1, lon1, lat2, lon2))
    east = math.sin(l2 - l1) * math.cos(p2)
    north = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(l2 - l1)
    return math.degrees(math.atan2(east, north)) % 360.0


def cross_track_km(
    origin: tuple[float, float], target: tuple[float, float], point: tuple[float, float]
) -> float:
    """Signed offset of `point` from the great circle `origin` -> `target`, in km.

    Positive is to the right of the direction of travel. An earthquake with a small offset
    from the Langtang -> station path sends its waves along the far part of that same path.
    """
    d13 = math.radians(distance_deg(*origin, *point))
    bearing_point = math.radians(azimuth_deg(*origin, *point))
    bearing_target = math.radians(azimuth_deg(*origin, *target))
    return math.asin(math.sin(d13) * math.sin(bearing_point - bearing_target)) * EARTH_RADIUS_KM


def along_track_deg(
    origin: tuple[float, float], target: tuple[float, float], point: tuple[float, float]
) -> float:
    """How far along `origin` -> `target` the foot of `point` lies, in degrees (signed)."""
    d13 = math.radians(distance_deg(*origin, *point))
    delta = math.radians(azimuth_deg(*origin, *point) - azimuth_deg(*origin, *target))
    return math.degrees(math.atan2(math.sin(d13) * math.cos(delta), math.cos(d13)))


# --- catalogue ----------------------------------------------------------------------------


@dataclass(frozen=True)
class CatalogueEvent:
    """One row of a ComCat GeoJSON response, reduced to what the rules read."""

    event_id: str
    time_utc: datetime
    latitude: float
    longitude: float
    depth_km: float
    magnitude: float
    magnitude_type: str

    @property
    def epoch_s(self) -> float:
        return self.time_utc.timestamp()


def read_bytes(path: Path) -> bytes:
    """A fixture's bytes as the service sent them; `.gz` files are unpacked."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise PathProtocolError(f"cannot read {path}") from exc
    return gzip.decompress(raw) if path.suffix == ".gz" else raw


def parse_catalogue(blob: bytes) -> list[CatalogueEvent]:
    document = json.loads(blob)
    events: list[CatalogueEvent] = []
    for feature in document["features"]:
        properties = feature["properties"]
        longitude, latitude, depth = feature["geometry"]["coordinates"]
        if properties.get("mag") is None or depth is None:
            continue
        events.append(
            CatalogueEvent(
                event_id=str(feature["id"]),
                time_utc=datetime.fromtimestamp(properties["time"] / 1000.0, tz=UTC),
                latitude=float(latitude),
                longitude=float(longitude),
                depth_km=float(depth),
                magnitude=float(properties["mag"]),
                magnitude_type=str(properties.get("magType") or "").lower(),
            )
        )
    return events


@dataclass(frozen=True)
class Selection:
    """What the rules decided about one candidate, and why."""

    event: CatalogueEvent
    tier: str  # "A", "B" or "excluded"
    region: str | None
    reasons: tuple[str, ...]
    #: True when a stricter contamination rule would have excluded it: a robustness check
    #: re-runs every decision without these events.
    contamination_margin: bool


def _interferers(
    event: CatalogueEvent,
    others: list[CatalogueEvent],
    *,
    magnitude_gap: float,
    before_s: float,
    after_s: float,
) -> list[CatalogueEvent]:
    return [
        other
        for other in others
        if other.event_id != event.event_id
        and -before_s <= other.epoch_s - event.epoch_s <= after_s
        and other.magnitude >= event.magnitude - magnitude_gap
    ]


def region_of(event: CatalogueEvent, rules: dict[str, Any]) -> str | None:
    """The source region an event falls in, by distance and azimuth from the reference site."""
    site = rules["reference_site"]
    distance = distance_deg(site["latitude"], site["longitude"], event.latitude, event.longitude)
    azimuth = azimuth_deg(site["latitude"], site["longitude"], event.latitude, event.longitude)
    matches: list[str] = []
    for region in rules["regions"]:
        low, high = region["azimuth_deg"]
        in_azimuth = low <= azimuth < high if low <= high else azimuth >= low or azimuth < high
        if region["min_distance_deg"] < distance <= region["max_distance_deg"] and in_azimuth:
            matches.append(str(region["name"]))
    return matches[0] if len(matches) == 1 else None


def select_events(
    candidates: list[CatalogueEvent],
    regional: list[CatalogueEvent],
    worldwide: list[CatalogueEvent],
    rules: dict[str, Any],
) -> list[Selection]:
    """Apply the protocol's inclusion rules to the candidate list. Reads no waveform.

    `candidates` is the moment-tensor query, `regional` every catalogued event within the
    contamination radius, `worldwide` every large event anywhere. None of the rules knows how
    well an event will fit.
    """
    site = rules["reference_site"]
    contamination = rules["contamination"]
    out: list[Selection] = []
    for event in sorted(candidates, key=lambda e: e.time_utc):
        reasons: list[str] = []
        tier = "A"
        distance = distance_deg(
            site["latitude"], site["longitude"], event.latitude, event.longitude
        )
        if distance > rules["max_distance_deg"]:
            reasons.append(f"{distance:.2f} deg from the site, over {rules['max_distance_deg']}")
        if event.magnitude_type not in rules["magnitude_types"]:
            reasons.append(f"magnitude type {event.magnitude_type} is not a moment magnitude")
        if event.depth_km > rules["max_depth_km"]:
            reasons.append(f"depth {event.depth_km:g} km, over {rules['max_depth_km']:g}")
        if event.magnitude < rules["tier_a_magnitude"][0]:
            reasons.append(f"magnitude {event.magnitude:g} below {rules['tier_a_magnitude'][0]}")
        elif event.magnitude > rules["tier_b_max_magnitude"]:
            reasons.append(
                f"magnitude {event.magnitude:g} over {rules['tier_b_max_magnitude']}: "
                "a finite source at 20-150 s"
            )
        elif event.magnitude > rules["tier_a_magnitude"][1]:
            tier = "B"
        regional_hits = _interferers(
            event,
            regional,
            magnitude_gap=contamination["regional_magnitude_gap"],
            before_s=contamination["before_s"],
            after_s=contamination["after_s"],
        )
        large_hits = [
            other
            for other in worldwide
            if other.event_id != event.event_id
            and other.magnitude >= contamination["worldwide_min_magnitude"]
            and -contamination["worldwide_before_s"]
            <= other.epoch_s - event.epoch_s
            <= contamination["after_s"]
        ]
        for other in regional_hits:
            reasons.append(
                f"M{other.magnitude:g} {other.event_id} {other.epoch_s - event.epoch_s:+.0f} s "
                "away in the region"
            )
        for other in large_hits:
            reasons.append(
                f"M{other.magnitude:g} {other.event_id} {other.epoch_s - event.epoch_s:+.0f} s "
                "away worldwide"
            )
        region = region_of(event, rules)
        if region is None:
            reasons.append("falls in no source region, or in more than one")
        strict = contamination["margin_check"]
        margin = bool(
            _interferers(
                event,
                regional,
                magnitude_gap=strict["regional_magnitude_gap"],
                before_s=strict["before_s"],
                after_s=strict["after_s"],
            )
        )
        out.append(
            Selection(
                event=event,
                tier="excluded" if reasons else tier,
                region=region,
                reasons=tuple(reasons),
                contamination_margin=margin and not reasons,
            )
        )
    return out


def selections_from_fixtures(repo: Path, protocol: dict[str, Any]) -> list[Selection]:
    """Re-run the selection on the committed catalogue responses."""
    files = protocol["events"]["catalogue_files"]
    return select_events(
        parse_catalogue(read_bytes(repo / files["candidates"])),
        parse_catalogue(read_bytes(repo / files["regional"])),
        parse_catalogue(read_bytes(repo / files["worldwide"])),
        protocol["events"]["rules"],
    )
