"""Numbers behind docs/DETECTOR_OPTIONS.md: what station geometry, wave speeds and feeds allow.

Uses public METADATA only: station lists, the age of the newest sample on open real-time
servers, and catalogue time stamps. It requests no waveform, reads no event record of the
Langtang 2026 or Blatten 2025 events and opens nothing of M1's test set. The only signal in it is a
made-up force pulse (provenance: synthetic), used to see how late a causal filter answers.

    uv run python scripts/detector_options_study.py fetch --work DIR    # about a minute
    uv run python scripts/detector_options_study.py report --work DIR   # seconds, offline

`fetch` keeps every response in DIR. `report` writes reports/detector_options/study.json.
A new `fetch` gives other ages and may give other stations: the record is a snapshot.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "detector_options" / "study.json"
ESEC = ROOT / "data" / "fixtures" / "esec" / "esec_events_2026-09-03.xml"
AGENT = {"User-Agent": "research-reader/1.0"}

# The Langtang 2015 slide fell during the M7.8 Gorkha earthquake, so no detector could see it apart.
EXCLUDED_EVENTS = {"langtang-lhende-2026", "blatten-2025", "langtang-2015"}
WORLD = {
    "earthscope": "https://service.earthscope.org",
    "geofon": "https://geofon.gfz.de",
}
EUROPE = {
    "orfeus": "https://orfeus-eu.org",
    "ingv": "https://webservices.ingv.it",
    "eth": "https://eida.ethz.ch",
    "bgr": "https://eida.bgr.de",
    "lmu": "https://erde.geophysik.uni-muenchen.de",
    "resif": "https://ws.resif.fr",
    "noa": "https://eida.gein.noa.gr",
    "koeri": "https://eida.koeri.boun.edu.tr",
}
SEEDLINK = ("geofon.gfz.de", "rtserve.resif.fr", "eida.bgr.de")
EARTHSCOPE_STREAMS = "http://rtserve.earthscope.org/streams"
LIVE_WITHIN_S = 600.0
"""A stream counts as live when its newest sample is younger than this."""

# name: south, north, west, east, step in degrees, lowest ETOPO1 height of a node that counts
BOXES = {
    "high_mountain_asia": (25.0, 45.0, 65.0, 105.0, 1.0, 3500.0),
    "alaska_yukon": (56.0, 65.0, -155.0, -130.0, 1.0, 1000.0),
    "european_alps": (43.5, 48.0, 5.0, 16.0, 0.5, 1500.0),
    "caucasus": (41.0, 44.0, 40.0, 49.0, 0.5, 1500.0),
}

# Parts of one box, because its average hides them: south, north, west, east.
PARTS = {
    "himalaya_and_southern_tibet": (25.0, 31.0, 77.0, 97.0),
    "tien_shan_and_pamir": (37.0, 45.0, 65.0, 82.0),
}
# Valleys of docs/DETECTOR_STATIONS.md, rounded. The Langtang event's own record is not read.
PLACES = {
    "upper_trishuli_nepal": (28.2, 85.4),
    "rishiganga_india": (30.35, 79.78),
    "ala_archa_kyrgyzstan": (42.55, 74.5),
    "lunana_bhutan": (28.0, 90.2),
}

# Seconds. Sources and reasons are in docs/DETECTOR_OPTIONS.md, section 2.
OVERHEAD_FIRST_ALERT_S = {"feed": 15.0, "polling": 10.0, "computing": 7.0, "bus_and_cap": 10.0}
OVERHEAD_FULL_CHAIN_S = OVERHEAD_FIRST_ALERT_S | {"force_inversion": 40.0, "cascade_forecast": 30.0}
TARGET_S = 180.0


def get(url: str, timeout: float = 40.0) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers=AGENT)
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                return reply.read(), str(reply.status)
        except urllib.error.HTTPError as error:
            return b"", str(error.code)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt:
                return b"", f"failed: {type(error).__name__}"
            time.sleep(2.0)
    raise AssertionError("unreachable")


def seedlink_streams(host: str) -> bytes:
    """INFO STREAMS only. Never sends STATION, SELECT or DATA, so no record can arrive."""
    with socket.create_connection((host, 18000), 20) as link:
        link.settimeout(40)
        link.sendall(b"HELLO\r\n")
        link.recv(1024)
        link.sendall(b"INFO STREAMS\r\n")

        def read(size: int) -> bytes:
            data = b""
            while len(data) < size:
                part = link.recv(size - len(data))
                if not part:
                    raise ConnectionError(host)
                data += part
            return data

        text = b""
        while True:
            header, record = read(8), read(512)
            count, offset = (
                struct.unpack(">H", record[30:32])[0],
                struct.unpack(">H", record[44:46])[0],
            )
            if count > 512 or offset > 511:
                count = struct.unpack("<H", record[30:32])[0]
                offset = struct.unpack("<H", record[44:46])[0]
            text += record[offset : offset + count]
            if header[7:8] != b"*":
                return text


def library_events() -> dict[str, dict]:
    events = {}
    for path in sorted((ROOT / "data" / "events").glob("*.json")):
        if path.stem not in EXCLUDED_EVENTS:
            events[path.stem] = json.loads(path.read_text())
    return events


def station_url(base: str, start: str, end: str, level: str, **area: float) -> str:
    query = {
        "channel": "BHZ,HHZ",
        "starttime": start,
        "endtime": end,
        "level": level,
        "format": "text",
        "includerestricted": "false",
        **area,
    }
    return f"{base}/fdsnws/station/1/query?{urllib.parse.urlencode(query)}"


CORNERS = ("minlatitude", "maxlatitude", "minlongitude", "maxlongitude")


def usgs(**query: object) -> dict:
    text = urllib.parse.urlencode({"format": "geojson", **query})
    return json.loads(get(f"https://earthquake.usgs.gov/fdsnws/event/1/query?{text}")[0])


def is_blatten(feature: dict) -> bool:
    lon, lat = feature["geometry"]["coordinates"][:2]
    year = datetime.fromtimestamp(feature["properties"]["time"] / 1000, UTC).year
    return year == 2025 and 46 < lat < 47 and 7 < lon < 8.5


def first_publication(feature: dict) -> dict:
    """Seconds from the origin until ComCat indexed the oldest origin it still lists."""
    event = usgs(eventid=feature["id"], includesuperseded="true")["properties"]
    origins = sorted(
        (p.get("indexTime") or p["updateTime"], p["source"], p["properties"].get("event-type", ""))
        for p in event["products"].get("origin", [])
    )
    named = [when for when, _, kind in origins if "landslide" in kind.lower()]
    return {
        "id": feature["id"],
        "place": event["place"],
        "magnitude": event["mag"],
        "origin": datetime.fromtimestamp(event["time"] / 1000, UTC).isoformat(timespec="seconds"),
        "source": origins[0][1] if origins else None,
        "first_origin_s": round((origins[0][0] - event["time"]) / 1000) if origins else None,
        "first_called_landslide_s": round((named[0] - event["time"]) / 1000) if named else None,
    }


def fetch(work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    index: dict[str, dict] = {}
    wanted: dict[str, str] = {}  # file name to station-list URL

    def keep(name: str, body: bytes, source: str, status: str) -> None:
        (work / name).write_bytes(body)
        index[name] = {
            "source": source,
            "status": status,
            "received_at": time.time(),
            "sha256": hashlib.sha256(body).hexdigest(),
        }

    body, status = get(EARTHSCOPE_STREAMS)
    keep("streams_earthscope.txt", body, EARTHSCOPE_STREAMS, status)
    for host in SEEDLINK:
        asked = time.time()
        keep(f"streams_{host}.xml", seedlink_streams(host), f"seedlink://{host}:18000", "200")
        index[f"streams_{host}.xml"]["received_at"] = asked

    for name, event in library_events().items():
        moment = datetime.fromisoformat(event["time"]["datetime_utc"])
        place = event["source_location"]
        area = {"latitude": place["lat"], "longitude": place["lon"], "maxradius": 12}
        servers = WORLD | (EUROPE if place["lon"] < 50 and place["lon"] > 0 else {})
        for when, start in {
            "then": moment.strftime("%Y-%m-%dT%H:%M:%S"),
            "now": today,
        }.items():
            begin = datetime.fromisoformat(start)
            end = (begin + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")
            for server, base in servers.items():
                url = station_url(base, start, end, "station", **area)
                wanted[f"event_{name}_{when}_{server}.txt"] = url

    for region, (south, north, west, east, step, _) in BOXES.items():
        points = [
            (south + i * step, west + j * step)
            for i in range(int((north - south) / step) + 1)
            for j in range(int((east - west) / step) + 1)
        ]
        heights = []
        for start_at in range(0, len(points), 100):
            block = "|".join(f"{a},{b}" for a, b in points[start_at : start_at + 100])
            body, _status = get(f"https://api.opentopodata.org/v1/etopo1?locations={block}")
            heights += [r["elevation"] for r in json.loads(body)["results"]]
            time.sleep(1.1)
        rows = [[a, b, h] for (a, b), h in zip(points, heights, strict=True)]
        keep(f"nodes_{region}.json", json.dumps(rows).encode(), "opentopodata.org etopo1", "200")
        area = {
            "minlatitude": south - 7,
            "maxlatitude": north + 7,
            "minlongitude": west - 12,
            "maxlongitude": east + 12,
        }
        servers = WORLD | (EUROPE if region in ("european_alps", "caucasus") else {})
        for server, base in servers.items():
            url = station_url(base, today, f"{today}T01:00:00", "station", **area)
            wanted[f"region_{region}_{server}.txt"] = url
    catalogue: dict[str, list[dict]] = {"landslides": [], "earthquakes": []}
    boxes = {
        "high_mountain_asia": dict(zip(CORNERS, (25, 45, 65, 105), strict=True)),
        "alaska_yukon": dict(zip(CORNERS, (54, 72, -170, -125), strict=True)),
    }
    # Two spans, so that no request covers August 2026; Blatten is left out by place and year.
    for start, end in (("2014-01-01", "2026-08-01"), ("2026-09-01", "2026-12-29")):
        found = usgs(eventtype="landslide", starttime=start, endtime=end, minmagnitude=2.5)
        catalogue["landslides"] += [f for f in found["features"] if not is_blatten(f)]
    for box in boxes.values():
        found = usgs(
            eventtype="earthquake",
            starttime="2026-09-01",
            endtime="2026-12-29",
            minmagnitude=4.5,
            limit=60,
            **box,
        )
        catalogue["earthquakes"] += found["features"]
    with ThreadPoolExecutor(4) as pool:
        ages = {k: list(pool.map(first_publication, v)) for k, v in catalogue.items()}
    keep("catalogue.json", json.dumps(ages).encode(), "earthquake.usgs.gov", "200")

    with ThreadPoolExecutor(6) as pool:  # waiting for servers, not computing
        for name, (body, status) in zip(wanted, pool.map(get, wanted.values()), strict=True):
            keep(name, body, wanted[name], status)
    (work / "index.json").write_text(json.dumps(index, indent=1))


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    a, b, c, d = (np.radians(x) for x in (lat1, lon1, lat2, lon2))
    h = np.sin((c - a) / 2) ** 2 + np.cos(a) * np.cos(c) * np.sin((d - b) / 2) ** 2
    return float(2 * 6371.0 * np.arcsin(np.sqrt(h)))


def stream_ages(work: Path, index: dict) -> dict[str, list[tuple[str, str, float]]]:
    ages: dict[str, list[tuple[str, str, float]]] = {}
    for name in ("streams_earthscope.txt", *(f"streams_{host}.xml" for host in SEEDLINK)):
        now = datetime.fromtimestamp(index[name]["received_at"], UTC).replace(tzinfo=None)
        text = (work / name).read_text()
        rows = []
        if name.endswith(".txt"):
            for line in text.splitlines():
                part = line.split()
                code = re.split("[_:/]", part[0])
                if len(code) >= 8:
                    last = datetime.fromisoformat(part[2].rstrip("Z"))
                    rows.append((".".join(code[1:3]), "".join(code[4:7]), last))
        else:
            for station in ET.fromstring(text).iter("station"):
                for stream in station.iter("stream"):
                    stamp = stream.get("end_time", "").replace("/", "-").rstrip("Z")
                    try:
                        last = datetime.fromisoformat(stamp)
                    except ValueError:
                        continue
                    code = f"{station.get('network')}.{station.get('name')}"
                    rows.append((code, stream.get("seedname", ""), last))
        ages[name] = [(code, ch, (now - last).total_seconds()) for code, ch, last in rows]
    return ages


def percentiles(values: list[float], digits: int = 0) -> dict[str, float]:
    return {f"p{p}": round(float(np.percentile(values, p)), digits) for p in (10, 50, 90)}


def stations_in(work: Path, prefix: str) -> dict[str, tuple[float, float]]:
    found: dict[str, tuple[float, float]] = {}
    for path in sorted(work.glob(f"{prefix}_*.txt")):
        for line in path.read_text().splitlines():
            field = line.split("|")
            if line.startswith("#") or len(field) < 5 or field[0] == "SY":  # SY is synthetic
                continue
            found.setdefault(f"{field[0]}.{field[1]}", (float(field[2]), float(field[3])))
    return found


def nearest(lat: float, lon: float, stations: dict, live: dict[str, float] | None) -> list:
    rows = sorted(
        (round(distance_km(lat, lon, *where)), code)
        for code, where in stations.items()
        if live is None or code in live
    )
    return [[km, code] for km, code in rows[:4]]


def widest_gap_deg(lat: float, lon: float, stations: list[tuple[float, float]]) -> float:
    """Largest angle round a place that holds no station. Above 180 all lie on one side."""
    a = np.radians(lat)
    bearings = []
    for there_lat, there_lon in stations:
        b, d = np.radians(there_lat), np.radians(there_lon - lon)
        east, north = (
            np.sin(d) * np.cos(b),
            np.cos(a) * np.sin(b) - np.sin(a) * np.cos(b) * np.cos(d),
        )
        bearings.append(np.degrees(np.arctan2(east, north)) % 360)
    turn = np.sort(bearings)
    return float(np.max(np.diff(np.append(turn, turn[0] + 360))))


def coverage_of(nodes: list, stations: dict, pool: dict[str, float] | None) -> dict:
    """Share of nodes by distance of the third station, and with stations on more than one side.

    234 km is the reach with 60 s of signal at 3.0 km/s. 468 km is the same at 6 km/s, the speed of
    a P wave. 546 km is 40 s of signal at 3.9 km/s with every other delay set to nothing.
    """
    usable = {code: where for code, where in stations.items() if pool is None or code in pool}
    third, surrounded = [], []
    for lat, lon, _ in nodes:
        away = {code: distance_km(lat, lon, *where) for code, where in usable.items()}
        third.append(sorted(away.values())[2])
        near = [usable[code] for code, km in away.items() if km <= 234]
        surrounded.append(len(near) >= 3 and widest_gap_deg(lat, lon, near) < 180)
    return {
        "third_nearest_km": percentiles(third),
        "share_third_within_km": {
            str(km): round(float(np.mean([d <= km for d in third])), 2)
            for km in (144, 200, 234, 294, 468, 546)
        },
        "share_three_within_234_km_and_gap_below_180_deg": round(float(np.mean(surrounded)), 2),
    }


def parts_and_places(work: Path, live: dict[str, float]) -> dict:
    parts = {}
    for region, (*_, lowest) in BOXES.items():
        stations = stations_in(work, f"region_{region}")
        rows = json.loads((work / f"nodes_{region}.json").read_text())
        groups = {region: [row for row in rows if row[2] >= lowest]}
        if region == "high_mountain_asia":
            for part, (south, north, west, east) in PARTS.items():
                groups[part] = [
                    n for n in groups[region] if south <= n[0] <= north and west <= n[1] <= east
                ]
            named = [n for part in PARTS for n in groups[part]]
            groups["rest_of_high_mountain_asia"] = [n for n in groups[region] if n not in named]
        for name, nodes in groups.items():
            parts[name] = {
                "nodes": len(nodes),
                "open_now": coverage_of(nodes, stations, None),
                "live_now": coverage_of(nodes, stations, live),
            }
    stations = stations_in(work, "region_high_mountain_asia")
    places = {}
    for name, (lat, lon) in PLACES.items():
        row = {
            "latitude": lat,
            "longitude": lon,
            "open_now": nearest(lat, lon, stations, None),
            "live_now": nearest(lat, lon, stations, live),
        }
        first_three = [stations[code] for _, code in row["live_now"][:3]]
        row["gap_of_three_live_deg"] = round(widest_gap_deg(lat, lon, first_three))
        row["clock_live_now"] = on_the_clock(row["live_now"])
        places[name] = row
    return {"parts": parts, "places": places}


def causal_filter_delay() -> dict:
    """SYNTHETIC. Seconds after the pulse arrives until a causal filter shows it."""
    rate = 10.0
    t = np.arange(0, 900, 1 / rate)
    table = {}
    for label, low, high in (("20-50 s", 0.02, 0.05), ("10-50 s", 0.02, 0.1)):
        for duration in (40, 60, 90, 120):
            # One push forward and one back, starting and ending without a kink.
            shape = np.sin(2 * np.pi * t / duration) * np.sin(np.pi * t / duration)
            force = np.where(t < duration, shape, 0.0)
            velocity = np.gradient(force, 1 / rate)
            sections = butter(4, [low, high], "band", fs=rate, output="sos")
            seen = np.abs(sosfilt(sections, velocity))
            table[f"{label}, push of {duration} s"] = {
                "half_of_peak_s": round(float(t[np.argmax(seen >= 0.5 * seen.max())])),
                "peak_s": round(float(t[np.argmax(seen)])),
            }
    return table


def farthest_station_km(speed: float, signal_s: float, overhead: dict[str, float]) -> int | None:
    left = TARGET_S - signal_s - sum(overhead.values())
    return round(left * speed) if left > 0 else None


def on_the_clock(stations: list) -> dict | None:
    """What the third station allows, with 60 s of signal at 3.0 km/s. Arithmetic, not a test."""
    if len(stations) < 3:
        return None
    arrival = stations[2][0] / 3.0
    alert = arrival + 60.0 + sum(OVERHEAD_FIRST_ALERT_S.values())
    return {
        "arrival_s": round(arrival),
        "enough_signal_s": round(arrival + 60.0),
        "first_alert_s": round(alert),
        "left_of_180_s": round(TARGET_S - alert),
    }


def agency_delays(work: Path) -> dict:
    rows = json.loads((work / "catalogue.json").read_text())
    by_source = {}
    for source in ("us", "ak"):
        delays = [q["first_origin_s"] for q in rows["earthquakes"] if q["source"] == source]
        strong = [
            q["first_origin_s"]
            for q in rows["earthquakes"]
            if q["source"] == source and q["magnitude"] >= 5.0
        ]
        by_source[source] = {
            "earthquakes": len(delays),
            "first_origin_s": percentiles(delays),
            "m5_and_above": len(strong),
            "m5_first_origin_s": percentiles(strong),
            "m5_within_1200_s": sum(d <= 1200 for d in strong),
        }
    return {"landslides": rows["landslides"], "earthquakes_by_source": by_source}


def catalogue_reach() -> list[dict]:
    """ESEC: how often a slide of a size was seen at long period, and how far. Metadata only."""
    rows = []
    for item in ET.parse(ESEC).getroot().iter("EsecEvents"):
        volume = item.findtext("Volume")
        if volume and "avalanches and slides" in (item.findtext("SubType") or ""):
            rows.append((float(volume), float(item.findtext("MaxdistlpKm") or 0)))
    bins = [(1e4, 1e5), (1e5, 1e6), (1e6, 1e7), (1e7, 1e10)]
    return [
        {
            "volume_from": low,
            "volume_below": high,
            "events": len(reach := [r for v, r in rows if low <= v < high]),
            "long_period_seen": sum(r > 0 for r in reach),
            "long_period_seen_to_100_km": sum(r >= 100 for r in reach),
            "long_period_seen_to_300_km": sum(r >= 300 for r in reach),
        }
        for low, high in bins
    ]


def report(work: Path) -> None:
    index = json.loads((work / "index.json").read_text())
    ages = stream_ages(work, index)
    live: dict[str, float] = {}
    feeds = {}
    for name, rows in ages.items():
        feeds[index[name]["source"]] = {}
        for channel in ("HHZ", "BHZ", "LHZ"):
            fresh = [a for _, ch, a in rows if ch == channel and a < LIVE_WITHIN_S]
            feeds[index[name]["source"]][channel] = {
                "streams": sum(ch == channel for _, ch, _ in rows),
                "live": len(fresh),
                "age_s": percentiles(fresh, 1),
            }
        for code, channel, age in rows:
            if channel in ("HHZ", "BHZ") and age < LIVE_WITHIN_S:
                live[code] = min(age, live.get(code, np.inf))

    events = {}
    for name, event in library_events().items():
        place = event["source_location"]
        row = {"time_uncertainty_s": event["time"]["uncertainty_s"]}
        for when in ("then", "now"):
            stations = stations_in(work, f"event_{name}_{when}")
            row[f"open_{when}"] = nearest(place["lat"], place["lon"], stations, None)
            if when == "now":
                row["live_now"] = nearest(place["lat"], place["lon"], stations, live)
        row["clock_open_then"] = on_the_clock(row["open_then"])
        row["clock_live_now"] = on_the_clock(row["live_now"])
        events[name] = row

    regions = {}
    for region, (*_, lowest) in BOXES.items():
        stations = stations_in(work, f"region_{region}")
        rows = json.loads((work / f"nodes_{region}.json").read_text())
        nodes = [row for row in rows if row[2] >= lowest]
        coverage = {}
        for label, pool in (("open_now", None), ("live_now", live)):
            near = [nearest(a, b, stations, pool) for a, b, _ in nodes]
            third = [n[2][0] if len(n) > 2 else 9999 for n in near]
            first = [n[0][0] if n else 9999 for n in near]
            coverage[label] = {
                "stations": sum(pool is None or code in pool for code in stations),
                "nearest_km": percentiles(first),
                "third_nearest_km": percentiles(third),
                "share_third_within_km": {
                    str(km): round(float(np.mean([d <= km for d in third])), 2)
                    for km in (60, 100, 200, 300, 400)
                },
            }
        regions[region] = {"nodes": len(nodes), "lowest_node_m": lowest, **coverage}

    reach = {
        f"{chain}, {signal} s of signal, {speed} km/s": farthest_station_km(speed, signal, overhead)
        for chain, overhead in (
            ("first alert", OVERHEAD_FIRST_ALERT_S),
            ("full chain", OVERHEAD_FULL_CHAIN_S),
        )
        for signal in (40, 60, 90)
        for speed in (3.0, 3.9)
    }
    record = {
        "record_version": "1.1.0",
        "computed_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "fetched_at_utc": datetime.fromtimestamp(
            index["streams_earthscope.txt"]["received_at"], UTC
        ).isoformat(timespec="seconds"),
        "what_this_is": "Station metadata, stream ages and arithmetic. No waveform, no detector, "
        "no measured latency. Proves no 180 s.",
        "events_left_out": sorted(EXCLUDED_EVENTS),
        "feeds": feeds,
        "events": events,
        "regions": regions,
        "added_by_the_review": parts_and_places(work, live),
        "causal_filter_delay_synthetic": causal_filter_delay(),
        "overhead_first_alert_s": OVERHEAD_FIRST_ALERT_S,
        "overhead_full_chain_s": OVERHEAD_FULL_CHAIN_S,
        "farthest_deciding_station_km": reach,
        "agency_delays": agency_delays(work),
        "esec_reach_by_volume": catalogue_reach(),
        "requests_that_failed": sorted(
            f"{name}: {row['status']}"
            for name, row in index.items()
            if row["status"] not in ("200", "204")
        ),
        "responses_sha256": hashlib.sha256(
            json.dumps({k: v["sha256"] for k, v in sorted(index.items())}).encode()
        ).hexdigest(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(record, indent=1) + "\n")
    sys.stdout.write(f"wrote {OUT.relative_to(ROOT)}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("fetch", "report"))
    parser.add_argument("--work", type=Path, required=True, help="folder outside the repository")
    options = parser.parse_args()
    (fetch if options.step == "fetch" else report)(options.work)


if __name__ == "__main__":
    main()
