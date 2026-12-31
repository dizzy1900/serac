"""The table of arrival times: well formed, sourced, and its bands made by the plan.

Tables built in this file are made up and describe no event. The committed table is real.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


@pytest.fixture(scope="module")
def study(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "arrival_times", repo_root / "scripts" / "arrival_times.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def table(repo_root: Path) -> dict[str, Any]:
    text = (repo_root / "reports" / "arrival_times" / "arrivals.json").read_text(encoding="utf-8")
    loaded: dict[str, Any] = json.loads(text)
    return loaded


def made_up_row(place: str, km: float, minutes: float, **changes: Any) -> dict[str, Any]:
    reading = {
        "start_clock": None,
        "arrival_clock": None,
        "elapsed_min": {"low": minutes, "high": minutes},
        "elapsed_printed_to": "minute",
        "stated_error_min": 0.0,
        "source": "made-up",
        "locator": "p. 1",
        "second_hand": False,
        "start_source": None,
    }
    row = {
        "place": place,
        "distance_km": {
            **{"low": km, "high": km, "stated_error": True, "basis": "along_river"},
            **{"source": "made-up", "locator": "p. 1"},
        },
        "arrival": "front",
        "seen_by": "gauge",
        "readings": [reading],
        "mean_slope": None,
        "slope_source": None,
        "discharge_m3_s": None,
        "note": None,
        "checked": {"result": "confirmed", "note": None},
    }
    return row | changes


def made_up_table(speeds: dict[str, float], km: float = 40.0) -> dict[str, Any]:
    events = [
        {
            **{"id": f"{valley}-1", "name": valley, "country": "nowhere", "valley": valley},
            **{"date": "2000", "kind": "rock_ice", "kind_note": "made up"},
            **{"start_place": "scar", "start_basis": "release", "start_note": None},
            **{"volume_m3": None, "peak_discharge_m3_s": None, "notes": None},
            "rows": [made_up_row("bridge", km, km * 1000 / speed / 60)],
        }
        for valley, speed in speeds.items()
    ]
    source = {
        **{"id": "made-up", "kind": "peer_reviewed", "authors": "Nobody", "year": 2000},
        **{"title": "Made up", "publisher": "none", "doi": None, "crossref_checked_utc": None},
        **{"url": "https://example.org", "retrieved_utc": "2000-01-01T00:00:00Z"},
        **{"sha256": "0" * 64, "size_bytes": 1, "licence": "none"},
    }
    return {"events": events, "sources": [source]}


EVEN = {name: speed for name, speed in zip("abcdefg", (8, 9, 10, 11, 12, 10, 9), strict=True)}


# -- the committed table --------------------------------------------------------------------------


def test_the_committed_table_is_well_formed_and_ledgered(
    study: ModuleType, table: dict[str, Any], repo_root: Path
) -> None:
    lines = (repo_root / "data" / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ledger = {json.loads(line).get("sha256") for line in lines if line.strip()}
    assert study.problems(table, ledger) == []


def test_committed_results_are_what_the_table_gives(
    study: ModuleType, table: dict[str, Any], repo_root: Path
) -> None:
    for name, text in study.outputs(table).items():
        stored = (repo_root / "reports" / "arrival_times" / name).read_text(encoding="utf-8")
        assert stored == text, f"{name}: run scripts/arrival_times.py make"


def test_every_page_with_a_time_says_that_nobody_checked_it(repo_root: Path) -> None:
    pages = [repo_root / "docs" / "ARRIVAL_TIMES.md"]
    pages += [repo_root / "reports" / "arrival_times" / "TABLE.md"]
    pages += sorted((repo_root / "reports" / "arrival_times").glob("*.svg"))
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert "not for planning" in text.lower(), page.name
        assert "no person has checked" in text.lower(), page.name


# -- the rules ------------------------------------------------------------------------------------


def test_errors_follow_the_plan(study: ModuleType) -> None:
    row = made_up_row("x", 40, 60)
    reading = row["readings"][0]
    reading["stated_error_min"] = None
    assert study.reading_minutes(reading, "gauge") == (59, 61)
    assert study.reading_minutes(reading, "witness") == (55, 65)
    reading["elapsed_min"] = {"low": 50, "high": 70}
    assert study.reading_minutes(reading, "witness") == (50, 70)
    clocks = {
        **{"start_clock": "2000-01-01T23:30:00", "start_printed_to": "minute"},
        **{"start_seen_by": "seismic", "arrival_clock": "2000-01-02T00:30:00"},
        **{"arrival_printed_to": "quarter_or_half", "stated_error_min": None},
    }
    assert study.reading_minutes(clocks, "witness") == (44, 76)
    row["distance_km"].update(stated_error=False, basis="unspecified")
    assert study.row_km(row) == pytest.approx((34, 46))


def test_a_straight_line_and_an_unbounded_speed_enter_no_band(study: ModuleType) -> None:
    table = made_up_table(EVEN)
    table["events"][0]["rows"][0]["distance_km"]["basis"] = "straight_line"
    table["events"][1]["rows"][0]["readings"][0]["stated_error_min"] = 1e6
    table["events"][2]["rows"][0]["arrival"] = "crest"
    assert len(study.points(table)) == len(EVEN) - 3


def test_a_row_read_only_once_enters_no_band(study: ModuleType) -> None:
    table = made_up_table(EVEN)
    table["events"][0]["rows"][0]["checked"]["result"] = "read_once"
    assert study.problems(table) == []
    assert len(study.points(table)) == len(EVEN) - 1


def test_figures_of_two_sources_each_keep_their_error(study: ModuleType) -> None:
    row = made_up_row("x", 40, 60)
    row["distance_km"].update(low=20, high=30, stated_error=False, basis="unspecified")
    assert study.row_km(row) == pytest.approx((17, 34.5))


def test_disagreeing_readings_span_the_interval(study: ModuleType) -> None:
    row = made_up_row("x", 40, 60)
    other = copy.deepcopy(row["readings"][0])
    other["elapsed_min"] = {"low": 90, "high": 90}
    row["readings"].append(other)
    assert study.row_minutes(row) == (60, 90)


def test_many_places_and_events_of_one_valley_count_once(study: ModuleType) -> None:
    table = made_up_table(EVEN)
    first = table["events"][0]
    first["rows"] += [made_up_row(f"place {i}", 30 + i, 60) for i in range(8)]
    again = copy.deepcopy(first) | {"id": "a-2"}
    table["events"].append(again)
    found = study.cells(study.points(table))["rock_ice"]["25-60 km"]
    assert (found["valleys"], found["events"], found["places"]) == (7, 8, 24)


def test_five_valleys_give_no_band_and_seven_even_ones_do(study: ModuleType) -> None:
    few = made_up_table(dict(list(EVEN.items())[:5]))
    assert study.cells(study.points(few))["rock_ice"]["25-60 km"]["verdict"] == (
        "no band: too few valleys"
    )
    found = study.cells(study.points(made_up_table(EVEN)))["rock_ice"]["25-60 km"]
    assert found["verdict"] == "usable"
    low, high = found["band_m_s"]
    assert low < 8 and high > 12
    assert set(found["minutes_at_km"]) == {"25", "60"}


def test_a_wide_scatter_is_called_of_no_use(study: ModuleType) -> None:
    wild = {name: 2.0 ** (i - 3) * 5 for i, name in enumerate("abcdefg")}
    found = study.cells(study.points(made_up_table(wild)))["rock_ice"]["25-60 km"]
    assert found["verdict"] == "no band: too wide to be of use"


def test_a_valley_left_out_is_judged_by_the_others_only(study: ModuleType) -> None:
    found = study.cells(study.points(made_up_table(EVEN | {"g": 100.0})))
    cell = found["rock_ice"]["25-60 km"]
    fast = [r["valley"] for r in cell["left_out"] if r["miss"] == "fast"]
    assert fast == ["g"]


def test_the_band_is_the_t_interval_of_a_new_valley(study: ModuleType) -> None:
    low, high = study.band_of([10.0, 20.0])
    # t(0.95, 1) = 6.3138; the scatter of ln 10 and ln 20 is ln 2 / sqrt 2
    reach = 6.3138 * math.log(2) / math.sqrt(2) * math.sqrt(1.5)
    assert math.log(high / low) == pytest.approx(2 * reach, rel=1e-3)
    assert low * high == pytest.approx(200)


def test_slowing_needs_six_valleys_that_agree(study: ModuleType) -> None:
    table = made_up_table(EVEN)
    for event in table["events"]:
        event["rows"] = [made_up_row("near", 20, 20), made_up_row("far", 60, 120)]
    found = study.slowing(table)
    assert (found["slower_later"], found["said"]) == (7, "speed falls")
    table["events"] = table["events"][:5]
    assert study.slowing(table)["said"] == "not shown"


def test_the_page_does_not_claim_more_than_both_votes_allow(repo_root: Path) -> None:
    folder = repo_root / "reports" / "arrival_times"
    found = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    assert found["slowing"]["said"] == "speed falls"
    assert found["slowing_with_journals"]["said"] == "not shown"
    page = (repo_root / "docs" / "ARRIVAL_TIMES.md").read_text(encoding="utf-8")
    assert "does not claim it as a finding" in page


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"doi": "10.1/x"}, "DOI without a Crossref check"),
        ({"sha256": "x"}, "no checksum"),
        ({"kind": "press_report"}, "press for an event before 2025"),
        ({"title": "Trishuli"}, "must stay out"),
    ],
)
def test_the_check_finds_a_bad_source(study: ModuleType, change: dict[str, Any], says: str) -> None:
    table = made_up_table(EVEN)
    assert study.problems(table) == []
    table["sources"][0].update(change)
    assert any(says in line for line in study.problems(table))


def test_the_check_wants_a_second_reading_and_a_page(study: ModuleType) -> None:
    table = made_up_table(EVEN)
    row = table["events"][0]["rows"][0]
    row["checked"]["result"] = "not yet"
    row["readings"][0]["locator"] = ""
    found = " ".join(study.problems(table))
    assert "no word on a second reading" in found and "time without a page" in found
