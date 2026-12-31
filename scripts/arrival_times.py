"""Speeds and arrival times of past flows: check the table, make bands by the plan, draw.

The rule is `reports/arrival_times/PLAN.md`; the table is `reports/arrival_times/arrivals.json`.
Arithmetic on published facts only. No model is run, nothing under data/events or data/benchmark is
read, and no time is worked out for any valley. NOT FOR PLANNING: no person has checked the table.

    uv run python scripts/arrival_times.py check   # is the table well formed and sourced?
    uv run python scripts/arrival_times.py make    # results.json, TABLE.md and two figures
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from scipy import stats

HERE = Path("reports/arrival_times")
TABLE = HERE / "arrivals.json"
LEDGER = Path("data/manifest.jsonl")

KINDS = {
    "rock_ice": "Rock-ice fall that became a flow",
    "lake_moraine": "Glacial lake behind a moraine or rock",
    "lake_ice": "Lake held by ice, or water under a glacier",
    "landslide_dam": "Break of a landslide dam",
    "debris_flow_lahar": "Large debris flow or lahar",
}
ARRIVALS = {"front", "crest", "unclear"}
SEEN_BY = {
    *("seismic", "gauge", "wire_or_sensor", "video_clock", "witness"),
    *("official_log", "failure_time", "satellite_image", "not_stated"),
}
START_BASES = {
    *("release", "outflow_begins", "overtopping_begins", "peak_outflow", "flow_begins", "unknown"),
}
SOURCE_KINDS = {
    *("peer_reviewed", "agency_official", "dataset", "thesis", "conference_paper"),
    *("preprint", "press_report", "society_journal"),
}
NOT_IN_A_BAND = {"press_report", "society_journal"}
"""Listed in the table, but not among the sources that count by section 7 of the plan."""
CLASSES = ((5.0, 25.0), (25.0, 60.0), (60.0, 100.0), (100.0, 150.0))
TODAY = (13.7, 85.0)
"""Slowest and fastest mean speed of the rule in docs/VALLEY_ALARM.md, m/s, up to 25 km."""

DISTANCE_ERROR = {"along_river": 0.05, "unspecified": 0.15, "measured": 0.10}
TIME_ERROR_MIN = {
    # printed to: (instrument, video or log; witness or not stated)
    "second": (10 / 60, 1.0),
    "minute": (1.0, 5.0),
    "five_min": (5.0, 10.0),
    "quarter_or_half": (10.0, 15.0),
    "hour": (20.0, 30.0),
}
MIN_VALLEYS = 6
USABLE_RATIO = 6.0
LIMIT_RATIO = 10.0
FORBIDDEN = re.compile(r"langtang|lhende|trishuli|rasuwa|/Users/|/home/|@", re.IGNORECASE)
"""Left out by the plan, and nothing personal: the repository is public."""

Interval = tuple[float, float]


# -- reading the table ----------------------------------------------------------------------------


def _error_min(printed_to: str, seen_by: str) -> float:
    loose = seen_by in ("witness", "not_stated")
    return TIME_ERROR_MIN[printed_to][1 if loose else 0]


def reading_minutes(reading: dict[str, Any], seen_by: str) -> Interval | None:
    """Time from the start to the arrival, minutes, with its error by section 6 of the plan."""
    stated = reading.get("stated_error_min")
    elapsed = reading.get("elapsed_min")
    if elapsed is not None:
        low, high = float(elapsed["low"]), float(elapsed["high"])
        if stated is None and low == high:
            stated = _error_min(reading["elapsed_printed_to"], seen_by)
        return low - (stated or 0.0), high + (stated or 0.0)
    if not reading.get("start_clock") or not reading.get("arrival_clock"):
        return None
    start = datetime.fromisoformat(reading["start_clock"])
    arrival = datetime.fromisoformat(reading["arrival_clock"])
    middle = (arrival - start).total_seconds() / 60
    if stated is None:
        stated = _error_min(reading["start_printed_to"], reading["start_seen_by"])
        stated += _error_min(reading["arrival_printed_to"], seen_by)
    return middle - stated, middle + stated


def row_minutes(row: dict[str, Any], *, second_hand: bool = True) -> Interval | None:
    """All readings of a place, spanned. None is called the best."""
    spans = [
        span
        for reading in row["readings"]
        if (second_hand or not reading["second_hand"])
        and (span := reading_minutes(reading, row["seen_by"])) is not None
    ]
    return (min(s[0] for s in spans), max(s[1] for s in spans)) if spans else None


def row_km(row: dict[str, Any]) -> Interval | None:
    """Distance with its error. Single figures of two sources each get theirs, then are spanned."""
    distance = row["distance_km"]
    if distance is None or distance["basis"] not in DISTANCE_ERROR:
        return None
    low, high = float(distance["low"]), float(distance["high"])
    if distance["stated_error"]:
        return low, high  # the source's own error or range
    share = DISTANCE_ERROR[distance["basis"]]
    return low * (1 - share), high * (1 + share)


@dataclass(frozen=True)
class Point:
    """One place that can serve in a band."""

    valley: str
    event: str
    kind: str
    place: str
    km: Interval
    minutes: Interval

    @property
    def middle_km(self) -> float:
        return sum(self.km) / 2

    @property
    def speed(self) -> Interval:
        """Mean speed from the start, m/s: slowest and fastest that the errors allow."""
        low, high = self.km
        early, late = self.minutes
        return low * 1000 / (late * 60), high * 1000 / (early * 60)


@dataclass(frozen=True)
class Variant:
    """Which rows a run of the bands takes."""

    witnesses: bool = True
    unspecified: bool = True
    second_hand: bool = True
    unclear: bool = False


MAIN = Variant()
VARIANTS = {
    "a_without_witnesses": Variant(witnesses=False),
    "b_without_unspecified_distances": Variant(unspecified=False),
    "c_without_second_hand": Variant(second_hand=False),
    "d_with_unclear_arrivals": Variant(unclear=True),
}


def _weak_sources(table: dict[str, Any]) -> set[str]:
    return {s["id"] for s in table["sources"] if s["kind"] in NOT_IN_A_BAND}


def points(table: dict[str, Any], variant: Variant = MAIN) -> list[Point]:
    weak = _weak_sources(table)
    out = []
    for event in table["events"]:
        for row in event["rows"]:
            if row["arrival"] != "front" and not (variant.unclear and row["arrival"] == "unclear"):
                continue
            if row["seen_by"] == "witness" and not variant.witnesses:
                continue
            if any(reading["source"] in weak for reading in row["readings"]):
                continue
            if row["checked"]["result"] == "read_once":
                continue
            km = row_km(row)
            if km is None or (
                row["distance_km"]["basis"] == "unspecified" and not variant.unspecified
            ):
                continue
            minutes = row_minutes(row, second_hand=variant.second_hand)
            if minutes is None or minutes[0] <= 0:
                continue
            where = (event["valley"], event["id"], event["kind"], row["place"])
            out.append(Point(*where, km, minutes))
    return out


# -- bands ----------------------------------------------------------------------------------------


def band_of(middles: list[float]) -> Interval | None:
    """Central 90 % for one new valley: Student's t on the logarithm of the speed."""
    n = len(middles)
    if n < 2:
        return None
    logs = [math.log(m) for m in middles]
    reach = float(stats.t.ppf(0.95, n - 1)) * statistics.stdev(logs) * math.sqrt(1 + 1 / n)
    return math.exp(statistics.mean(logs) - reach), math.exp(statistics.mean(logs) + reach)


def allowed_misses(valleys: int) -> int:
    return 1 if valleys <= 10 else 2 if valleys <= 20 else 3


def cell(chosen: list[Point]) -> dict[str, Any]:
    """Band, test and verdict for the points of one kind and one distance class."""
    spans: dict[str, Interval] = {}
    for point in chosen:
        low, high = spans.get(point.valley, point.speed)
        spans[point.valley] = (min(low, point.speed[0]), max(high, point.speed[1]))
    middles = {valley: math.sqrt(low * high) for valley, (low, high) in spans.items()}
    n = len(spans)
    out: dict[str, Any] = {
        "valleys": n,
        "events": len({p.event for p in chosen}),
        "places": len(chosen),
        "middles_m_s": {v: round(m, 2) for v, m in sorted(middles.items(), key=lambda i: i[1])},
        "range_seen_m_s": None,
        "band_m_s": None,
        "interval_tried_m_s": None,
        "band_ratio": None,
        "left_out": [],
        "misses": None,
        "strict_misses": None,
        "verdict": "no place",
    }
    if not n:
        return out
    out["range_seen_m_s"] = _round((min(s[0] for s in spans.values()),
                                    max(s[1] for s in spans.values())))  # fmt: skip
    band = band_of(list(middles.values()))
    if band is not None:
        out["interval_tried_m_s"] = _round(band)
        out["band_ratio"] = round(band[1] / band[0], 1)
    for valley, middle in middles.items():
        others = band_of([m for v, m in middles.items() if v != valley])
        if others is None:
            continue
        side = "slow" if middle < others[0] else "fast" if middle > others[1] else None
        strict = others[0] <= spans[valley][0] and spans[valley][1] <= others[1]
        out["left_out"].append({"valley": valley, "miss": side, "strict": strict})
    if out["left_out"]:
        out["misses"] = sum(r["miss"] is not None for r in out["left_out"])
        out["strict_misses"] = sum(not r["strict"] for r in out["left_out"])
    out["verdict"] = _verdict(n, out["misses"], band)
    if out["verdict"] in ("usable", "wide"):
        out["band_m_s"] = out["interval_tried_m_s"]
    return out


def _verdict(valleys: int, misses: int | None, band: Interval | None) -> str:
    if valleys < MIN_VALLEYS or band is None or misses is None:
        return "no band: too few valleys"
    if misses > allowed_misses(valleys):
        return "no band: misses valleys left out"
    ratio = band[1] / band[0]
    if ratio > LIMIT_RATIO:
        return "no band: too wide to be of use"
    return "usable" if ratio <= USABLE_RATIO else "wide"


def class_name(bounds: tuple[float, float]) -> str:
    return f"{bounds[0]:.0f}-{bounds[1]:.0f} km"


def cells(chosen: list[Point]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for kind in (*KINDS, "all_kinds"):
        out[kind] = {}
        for low, high in CLASSES:
            here = [
                p for p in chosen if kind in (p.kind, "all_kinds") and low < p.middle_km <= high
            ]
            if low == CLASSES[0][0]:
                here += [p for p in chosen if kind in (p.kind, "all_kinds") and p.middle_km == low]
            result = cell(here)
            if result["verdict"] in ("usable", "wide"):
                slow, fast = result["band_m_s"]
                result["minutes_at_km"] = {
                    f"{x:.0f}": [round(x * 1000 / fast / 60), round(x * 1000 / slow / 60)]
                    for x in (low, high)
                }
            out[kind][class_name((low, high))] = result
    return out


def kinds_differ(by_kind: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Section 9: kinds with four valleys whose medians differ by more than a factor 2."""
    out = {}
    for bounds in CLASSES:
        name = class_name(bounds)
        medians = {
            kind: round(statistics.median(by_kind[kind][name]["middles_m_s"].values()), 2)
            for kind in KINDS
            if by_kind[kind][name]["valleys"] >= 4
        }
        spread = max(medians.values()) / min(medians.values()) if len(medians) > 1 else None
        out[name] = {
            "medians_m_s": medians,
            "factor": round(spread, 2) if spread else None,
            "mixing_justified": None if spread is None else spread <= 2,
        }
    return out


# -- does speed fall with distance? ---------------------------------------------------------------


def _middle_minutes(row: dict[str, Any], started: bool) -> float | None:
    """Minutes from the start or, without a start, clock minutes; only differences are used."""
    if started:
        span = row_minutes(row)
        return sum(span) / 2 if span is not None else None
    clocks = [r["arrival_clock"] for r in row["readings"] if r.get("arrival_clock")]
    if not clocks:
        return None
    return datetime.fromisoformat(clocks[0]).timestamp() / 60


def slowing(table: dict[str, Any], *, journals: bool = False) -> dict[str, Any]:
    """Later stretch against first stretch, inside one event; one vote for each valley.

    `journals` lets sources vote that section 7 of the plan does not list.
    """
    ratios: dict[str, list[float]] = defaultdict(list)
    weak = set() if journals else _weak_sources(table)
    cases = []
    for event in table["events"]:
        started = any(row_minutes(r) is not None for r in event["rows"])
        groups: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
        for row in event["rows"]:
            km = row_km(row)
            if row["arrival"] != "front" or km is None:
                continue
            if any(reading["source"] in weak for reading in row["readings"]):
                continue
            if row["checked"]["result"] == "read_once":
                continue
            minutes = _middle_minutes(row, started)
            if minutes is not None:
                groups[row["distance_km"]["source"]].append((sum(km) / 2, minutes, row["place"]))
        if not groups:
            continue
        # distances of two sources are never subtracted from one another
        most = max(len(group) for group in groups.values())
        places = sorted(next(group for group in groups.values() if len(group) == most))
        if started:
            places.insert(0, (0.0, 0.0, event["start_place"]))
        if len(places) < 3 or places[-1][0] < 1.5 * places[1][0]:
            continue
        (x0, t0, _), (x1, t1, near), (x2, t2, far) = places[0], places[1], places[-1]
        if not started:
            (xa, ta, _) = places[-2]
        else:
            (xa, ta) = (x1, t1)
        if min(x1 - x0, t1 - t0, x2 - xa, t2 - ta) <= 0:
            cases.append({"event": event["id"], "near": near, "far": far, "ratio": None})
            continue
        ratio = ((x2 - xa) / (t2 - ta)) / ((x1 - x0) / (t1 - t0))
        ratios[event["valley"]].append(ratio)
        cases.append({
            "event": event["id"], "near": near, "far": far, "ratio": round(ratio, 2),
            "first_m_s": round((x1 - x0) * 1000 / (t1 - t0) / 60, 1),
            "later_m_s": round((x2 - xa) * 1000 / (t2 - ta) / 60, 1),
        })  # fmt: skip
    votes = {valley: statistics.median(values) for valley, values in ratios.items()}
    slower = sum(v < 1 for v in votes.values())
    faster = sum(v > 1 for v in votes.values())
    p = float(stats.binomtest(slower, slower + faster).pvalue) if slower + faster else None
    said = "not shown"
    if p is not None and len(votes) >= MIN_VALLEYS and p <= 0.05:
        said = "speed falls" if slower > faster else "speed rises"
    return {
        "valleys": len(votes),
        "slower_later": slower,
        "faster_later": faster,
        "median_ratio": round(statistics.median(votes.values()), 2) if votes else None,
        "p_two_sided": round(p, 4) if p is not None else None,
        "said": said,
        "cases": cases,
    }


def against_today(point: Point) -> str:
    low, high = point.speed
    if high < TODAY[0]:
        return "slower"
    if low > TODAY[1]:
        return "faster"
    return "inside" if low >= TODAY[0] and high <= TODAY[1] else "partly inside"


# -- checks ---------------------------------------------------------------------------------------


def problems(table: dict[str, Any], ledger_sha: set[str] | None = None) -> list[str]:
    """Everything wrong with the table. An empty list means well formed, not true."""
    bad: list[str] = []
    sources = {s["id"]: s for s in table["sources"]}
    if len(sources) != len(table["sources"]):
        bad.append("a source id occurs twice")
    if FORBIDDEN.search(json.dumps(table, ensure_ascii=False)):
        bad.append("the table names something that must stay out")
    for key, source in sources.items():
        if source["kind"] not in SOURCE_KINDS:
            bad.append(f"{key}: unknown source kind")
        if not re.fullmatch(r"[0-9a-f]{64}", source["sha256"] or ""):
            bad.append(f"{key}: no checksum")
        elif ledger_sha is not None and source["sha256"] not in ledger_sha:
            bad.append(f"{key}: no row in the ledger")
        if source["doi"] and not source["crossref_checked_utc"]:
            bad.append(f"{key}: DOI without a Crossref check")
        missing = [f for f in ("url", "retrieved_utc", "licence", "title") if not source.get(f)]
        if missing:
            bad.append(f"{key}: no {missing}")
        if "local" in source:
            bad.append(f"{key}: a path on somebody's computer")
    used: set[str] = set()
    events = [e["id"] for e in table["events"]]
    if len(set(events)) != len(events):
        bad.append("an event id occurs twice")
    for event in table["events"]:
        name = event["id"]
        if event["kind"] not in KINDS:
            bad.append(f"{name}: unknown kind")
        if event["start_basis"] not in START_BASES:
            bad.append(f"{name}: unknown start basis")
        if not event["rows"]:
            bad.append(f"{name}: no rows")
        for field in ("volume_m3", "peak_discharge_m3_s"):
            if event[field] is not None:
                used.add(event[field]["source"])
        places = [(row["place"], row["arrival"]) for row in event["rows"]]
        if len(set(places)) != len(places):
            bad.append(f"{name}: a place occurs twice; use readings")
        for row in event["rows"]:
            bad += [f"{name}, {row['place']}: {p}" for p in _row_problems(event, row, sources)]
            used |= _sources_of(row)
    bad += [f"{s}: cited and not listed" for s in sorted(used - set(sources))]
    bad += [f"{s}: listed and not used" for s in sorted(set(sources) - used)]
    return bad


def _sources_of(row: dict[str, Any]) -> set[str]:
    out = {row["slope_source"], *(r.get("start_source") for r in row["readings"])}
    out |= {r["source"] for r in row["readings"]}
    if row["distance_km"]:
        out.add(row["distance_km"]["source"])
    return {s for s in out if s}


def _row_problems(event: dict[str, Any], row: dict[str, Any], sources: dict[str, Any]) -> list[str]:
    bad = []
    if row["arrival"] not in ARRIVALS or row["seen_by"] not in SEEN_BY:
        bad.append("unknown kind of arrival or observation")
    distance = row["distance_km"]
    if distance is not None:
        if distance["basis"] not in (*DISTANCE_ERROR, "straight_line"):
            bad.append("unknown kind of distance")
        if not 0 < distance["low"] <= distance["high"]:
            bad.append("distance out of order")
        if not distance["locator"]:
            bad.append("distance without a page")
    if not row["readings"]:
        bad.append("no reading")
    if (row["mean_slope"] is None) != (row["slope_source"] is None):
        bad.append("slope and its source do not go together")
    for reading in row["readings"]:
        if not reading["locator"]:
            bad.append("time without a page")
        if not (reading.get("elapsed_min") or reading.get("arrival_clock")):
            bad.append("reading without a time")
        if event["start_basis"] == "unknown" and (
            reading.get("elapsed_min") or reading.get("start_clock")
        ):
            bad.append("start unknown, yet a time from the start")
        source = sources.get(reading["source"])
        if (
            source
            and source["kind"] == "press_report"
            and event["date"][:4] not in ("2025", "2026")
        ):
            bad.append("press for an event before 2025")
        span = reading_minutes(reading, row["seen_by"])
        if span is not None and span[1] <= 0:
            bad.append("arrives before it starts")
    if row["checked"]["result"] not in ("confirmed", "corrected", "read_once"):
        bad.append("no word on a second reading")
    return bad


# -- writing --------------------------------------------------------------------------------------


def _digits(value: float) -> float:
    return round(value, 1) if value < 100 else float(round(value))


def _round(span: Interval) -> list[float]:
    return [_digits(span[0]), _digits(span[1])]


def results(table: dict[str, Any]) -> dict[str, Any]:
    main = points(table)
    by_kind = cells(main)
    variants = {}
    for name, variant in VARIANTS.items():
        other = cells(points(table, variant))
        variants[name] = {
            kind: {
                c: {k: v[k] for k in ("valleys", "misses", "band_m_s", "band_ratio", "verdict")}
                for c, v in columns.items()
            }
            for kind, columns in other.items()
        }
    compared: dict[str, dict[str, int]] = {}
    for bounds in CLASSES:
        here = [
            against_today(p)
            for p in main
            if bounds[0] < p.middle_km <= bounds[1] or p.middle_km == bounds[0] == 5.0
        ]
        labels = ("inside", "partly inside", "slower", "faster")
        compared[class_name(bounds)] = {k: here.count(k) for k in labels}
    rows = [row for event in table["events"] for row in event["rows"]]
    return {
        "warning": "NOT FOR PLANNING. No person has checked this. No forecast for any valley.",
        "plan": "reports/arrival_times/PLAN.md",
        "counts": {
            "valleys": len({e["valley"] for e in table["events"]}),
            "events": len(table["events"]),
            "rows": len(rows),
            "rows_in_a_band": sum(5 <= p.middle_km <= 150 for p in main),
            "rows_beyond_25_km_in_a_band": sum(25 < p.middle_km <= 150 for p in main),
            "rows_read_only_once": sum(r["checked"]["result"] == "read_once" for r in rows),
            "rows_corrected_on_reading_again": sum(
                r["checked"]["result"] == "corrected" for r in rows
            ),
        },
        "bands": by_kind,
        "kinds_differ": kinds_differ(by_kind),
        "repeated": variants,
        "slowing": slowing(table),
        "slowing_with_journals": slowing(table, journals=True),
        "today_rule_m_s": list(TODAY),
        "against_today_rule": compared,
    }


def _span_text(span: Interval | None, unit: str = "") -> str:
    if span is None:
        return "unknown"
    low, high = (f"{x:.0f}" if x >= 10 else f"{x:.1f}" for x in span)
    return (low if low == high else f"{low} to {high}") + unit


def table_markdown(table: dict[str, Any]) -> str:
    out = [
        "# Arrival times of past flows, row by row",
        "",
        "Written by `scripts/arrival_times.py make`; do not edit. The rule is `PLAN.md`, "
        "the data are `arrivals.json`.",
        "",
        "**NOT FOR PLANNING. NO PERSON HAS CHECKED THESE TIMES.** AI agents collected them from "
        "the sources named and read them twice "
        "(rows read once say so). It is no forecast for any valley.",
        "",
        "Distance and time are as the source gives them, with the errors the plan adds. The speed "
        "is the mean from the start to the place. "
        "In a band: whether the row can serve in one (front seen, start known, 5 to 150 km).",
    ]
    main = {(p.event, p.place): p for p in points(table) if 5 <= p.middle_km <= 150}
    names = {s["id"]: s for s in table["sources"]}
    for kind, title in KINDS.items():
        out += ["", f"## {title}", ""]
        out += [
            "| Event | Place | Distance, km | Kind of distance | Minutes from the start | Seen by "
            "| Arrival | Mean speed, m/s | In a band | Source |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for event in table["events"]:
            if event["kind"] != kind:
                continue
            for row in event["rows"]:
                km, minutes = row_km(row), row_minutes(row)
                point = main.get((event["id"], row["place"])) if row["arrival"] == "front" else None
                distance = row["distance_km"]
                once = row["checked"]["result"] == "read_once"
                if km is None and distance:
                    km = (distance["low"], distance["high"])
                where = sorted({f"{r['source']}, {r['locator']}" for r in row["readings"]})
                speed = _span_text(point.speed) if point else ""
                basis = distance["basis"].replace("_", " ") if distance else "unknown"
                line = (
                    f"{event['name']}",
                    row["place"],
                    _span_text(km),
                    basis,
                    _span_text(minutes) if minutes else "start unknown",
                    row["seen_by"].replace("_", " "),
                    row["arrival"],
                    speed,
                    "yes" if point else "read once" if once else "no",
                    "; ".join(where),
                )
                out.append("| " + " | ".join(c.replace("|", "/") for c in line) + " |")
    out += ["", "## Sources", ""]
    for key in sorted(names):
        s = names[key]
        link = f"https://doi.org/{s['doi']}" if s["doi"] else s["url"]
        kind_text = s["kind"].replace("_", " ")
        out.append(f"- `{key}`: {s['authors']} ({s['year']}), {s['title']}. {kind_text}. <{link}>")
    return "\n".join(out) + "\n"


INK, MUTED, GRID, BLUE, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#2a78d6", "#fcfcfb"


def figure(table: dict[str, Any], what: str) -> str:
    """Five small panels, one for each kind: every usable place, lines join places of one event."""
    chosen = points(table)
    x_ticks = (1, 5, 25, 60, 150, 1200)
    y_ticks: tuple[float, ...] = (
        (0.4, 1, 2, 5, 10, 20, 50, 200) if what == "speed" else (1, 5, 15, 60, 240, 1440, 6000)
    )
    y_label = "mean speed from the start, m/s" if what == "speed" else "minutes from the start"
    width, height, left, top = 300, 220, 58, 96
    log = math.log10

    def place_x(x: float, x0: float) -> float:
        share = (log(x) - log(x_ticks[0])) / (log(x_ticks[-1]) - log(x_ticks[0]))
        return x0 + width * min(max(share, 0.0), 1.0)

    def place_y(y: float, y0: float) -> float:
        share = (log(y) - log(y_ticks[0])) / (log(y_ticks[-1]) - log(y_ticks[0]))
        return y0 + height * (1 - min(max(share, 0.0), 1.0))

    total_w, total_h = left + 3 * (width + 62), top + 2 * (height + 84)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" '
        f'font-family="system-ui, sans-serif" font-size="12" fill="{INK}" role="img">',
        f'<rect width="{total_w}" height="{total_h}" fill="{SURFACE}"/>',
        f'<text x="{left}" y="26" font-size="17" font-weight="600">Past flows: {y_label}, '
        "against distance along the river, km</text>",
        f'<text x="{left}" y="46" font-weight="600">NOT FOR PLANNING. No person has checked these '
        "times. No forecast for any valley.</text>",
        f'<text x="{left}" y="64" fill="{MUTED}">Each dot is a place where the front was seen; '
        "bars are the errors of time and distance; a line joins places of one event. "
        "Dashed: today's rule, 13.7 and 85 m/s, up to 25 km.</text>",
    ]
    for index, (kind, title) in enumerate(KINDS.items()):
        x0 = left + (index % 3) * (width + 62)
        y0 = top + (index // 3) * (height + 84)
        mine = [p for p in chosen if p.kind == kind]
        n_valleys = len({p.valley for p in mine})
        out.append(f'<text x="{x0}" y="{y0 - 10}" font-weight="600">{title}</text>')
        for tick in x_ticks:
            x = place_x(tick, x0)
            out.append(f'<path d="M{x:.1f} {y0}V{y0 + height}" stroke="{GRID}"/>')
            out.append(
                f'<text x="{x:.1f}" y="{y0 + height + 16}" text-anchor="middle" '
                f'fill="{MUTED}">{tick}</text>'
            )
        for level in y_ticks:
            y = place_y(level, y0)
            out.append(f'<path d="M{x0} {y:.1f}H{x0 + width}" stroke="{GRID}"/>')
            out.append(
                f'<text x="{x0 - 6}" y="{y + 4:.1f}" text-anchor="end" '
                f'fill="{MUTED}">{level}</text>'
            )
        for speed in TODAY:
            ends = [(5.0, speed), (25.0, speed)]
            if what != "speed":
                ends = [(x, x * 1000 / speed / 60) for x in (5.0, 25.0)]
            (xa, ya), (xb, yb) = ends
            out.append(
                f'<path d="M{place_x(xa, x0):.1f} {place_y(ya, y0):.1f}'
                f'L{place_x(xb, x0):.1f} {place_y(yb, y0):.1f}" stroke="{MUTED}" '
                'stroke-width="1.5" stroke-dasharray="5 3" fill="none"/>'
            )
        by_event: dict[str, list[Point]] = defaultdict(list)
        for point in mine:
            by_event[point.event].append(point)
        for event_points in by_event.values():
            dots = []
            for p in sorted(event_points, key=lambda q: q.middle_km):
                span = p.speed if what == "speed" else p.minutes
                mid = math.sqrt(span[0] * span[1])
                x, y = place_x(p.middle_km, x0), place_y(mid, y0)
                dots.append((x, y, p, span))
            if len(dots) > 1:
                line = "L".join(f"{x:.1f} {y:.1f}" for x, y, _, _ in dots)
                out.append(
                    f'<path d="M{line}" stroke="{BLUE}" stroke-opacity="0.45" stroke-width="1.5" '
                    'fill="none"/>'
                )
            for x, y, p, span in dots:
                ya, yb = place_y(span[0], y0), place_y(span[1], y0)
                xa, xb = place_x(p.km[0], x0), place_x(p.km[1], x0)
                tip = f"{p.event}: {p.place}, {_span_text(p.km)} km, {_span_text(p.minutes)} min"
                tip = tip.replace("&", "and").replace("<", "").replace(">", "")
                out.append(
                    f'<g><title>{tip}</title><path d="M{x:.1f} {ya:.1f}V{yb:.1f}M{xa:.1f} {y:.1f}'
                    f'H{xb:.1f}" stroke="{BLUE}" stroke-opacity="0.5"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{BLUE}" stroke="{SURFACE}" '
                    'stroke-width="1.5"/></g>'
                )
        counted = (
            f"valleys: {n_valleys}, events: {len(by_event)}, places: {len(mine)}"
            if mine
            else "no usable place"
        )
        out.append(
            f'<text x="{x0}" y="{y0 + height + 34}" fill="{MUTED}">{counted}, any distance</text>'
        )
    return "\n".join([*out, "</svg>"]) + "\n"


def outputs(table: dict[str, Any]) -> dict[str, str]:
    return {
        "results.json": json.dumps(results(table), indent=1, ensure_ascii=False) + "\n",
        "TABLE.md": table_markdown(table),
        "speed_distance.svg": figure(table, "speed"),
        "time_distance.svg": figure(table, "time"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("action", choices=("check", "make"))
    action = parser.parse_args(argv).action
    table = json.loads(TABLE.read_text(encoding="utf-8"))
    ledger = {
        json.loads(line).get("sha256")
        for line in LEDGER.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    found = problems(table, ledger)
    for line in found:
        sys.stderr.write(line + "\n")
    if found:
        return 1
    for name, text in outputs(table).items():
        path = HERE / name
        if action == "make":
            path.write_text(text, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            sys.stderr.write(f"{path}: not what the table gives; run `make`\n")
            return 1
    sys.stdout.write("well formed; that does not mean that it is true\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
