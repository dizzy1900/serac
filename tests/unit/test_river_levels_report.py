"""The rules of `reports/river_levels/PLAN.md` as `scripts/river_levels_report.py` codes them.

Every number here is made up in the test (`provenance: synthetic`): no measured level is read.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest


@pytest.fixture(scope="module")
def report(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "river_levels_report", repo_root / "scripts" / "river_levels_report.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def witness(place: int, day: str, two: float | None, any_: float | None = None) -> dict[str, Any]:
    return {
        "source": "icesat2",
        "date": day,
        "pass": f"rgt{place:04d}",
        "place_km": place,
        "points": 1,
        "km_from": place + 0.5,
        "km_to": place + 0.5,
        "diff_any": two if any_ is None else any_,
        "diff_two_sided": two,
        "works": False,
    }


def test_lowest_group_ignores_one_stray_photon_and_the_canopy(report: ModuleType) -> None:
    heights = np.array([412.0, 500.2, 500.6, 501.1, 520.0, 520.3, 521.0, 521.2])
    assert report.lowest_group(heights, 3) == (pytest.approx(500.6), 3)
    assert report.lowest_group(heights, 5) is None


def test_ground_is_supported_only_by_ground_near_by(report: ModuleType) -> None:
    ground = np.array([900.0, np.nan, 905.0, 450.0, np.nan, np.nan, 300.0])
    assert report.supported(ground, 0)  # 5 m away in height, two pieces along
    assert not report.supported(ground, 3)  # 450 m below its neighbours
    assert not report.supported(ground, 6)  # nothing within two pieces


def test_floor_is_read_between_the_middles_of_the_steps(report: ModuleType) -> None:
    floor = np.full(report.BINS, np.nan)
    floor[10:13] = [100.0, 94.0, 88.0]
    assert report.floor_at(floor, 0.690) == pytest.approx(94.0)
    assert report.floor_at(floor, 0.720) == pytest.approx(91.0)
    assert report.floor_at(floor, 5.0) is None
    assert report.floor_range(floor, 0.690) == (88.0, 100.0)
    assert report.outside(90.0, 94.0, 100.0) == pytest.approx(4.0)  # the bed stands above
    assert report.outside(103.0, 94.0, 100.0) == pytest.approx(-3.0)
    assert report.outside(95.0, 94.0, 100.0) == 0.0


def test_one_pass_is_one_witness_however_many_points(report: ModuleType) -> None:
    base = {"date": "2020-01-01", "pass": "rgt0001", "works": ""}
    points = [
        {**base, "source": "icesat2_atl03", "km": 12.1, "two_sided": True, "bed": 4.0},
        {**base, "source": "icesat2_atl03", "km": 12.2, "two_sided": False, "bed": 40.0},
        {**base, "source": "icesat2_atl13", "km": 12.3, "two_sided": True, "bed": 6.0},
        {**base, "source": "icesat2_atl03", "km": 13.4, "two_sided": True, "bed": 1.0},
    ]
    found = report.witnesses(points, "bed")
    assert [w["place_km"] for w in found] == [12, 13]
    assert found[0]["points"] == 3
    assert found[0]["diff_two_sided"] == pytest.approx(5.0)
    assert found[0]["diff_any"] == pytest.approx(6.0)


def test_a_place_needs_two_days_to_speak_against_a_bed(report: ModuleType) -> None:
    one_day = [witness(13, "2020-01-01", 40.0), witness(13, "2020-01-01", 35.0)]
    assert report.verdict(one_day)["says"] == "settles nothing"
    two_days = [witness(13, "2020-01-01", 40.0), witness(13, "2021-01-01", 35.0)]
    assert report.verdict(two_days)["says"] == "speaks against this bed: too high"
    mixed = [*two_days, witness(13, "2022-01-01", 3.0)]
    assert report.verdict(mixed)["says"] == "settles nothing"
    assert report.verdict([])["says"] == "there is none"


def test_too_low_counts_only_from_two_sided_crossings(report: ModuleType) -> None:
    one_sided = [witness(13, f"202{i}-01-01", None, -40.0) for i in range(3)]
    assert report.verdict(one_sided)["says"] == "settles nothing"
    two_sided = [witness(13, f"202{i}-01-01", -40.0) for i in range(3)]
    assert report.verdict(two_sided)["says"] == "speaks against this bed: too low"


def test_favoured_needs_two_days_on_which_the_other_bed_misses(report: ModuleType) -> None:
    mine = [witness(13, "2020-01-01", 4.0), witness(13, "2021-01-01", -6.0)]
    theirs = [witness(13, "2020-01-01", 30.0), witness(13, "2021-01-01", 33.0)]
    assert report.verdict(mine, theirs)["favoured_over_the_other"] is True
    assert report.verdict(mine, theirs[:1])["favoured_over_the_other"] is False


def enough(report: ModuleType, miss: int) -> list[dict[str, Any]]:
    """40 places over every reach, on 12 days; `miss` of them are 20 m off."""
    places = [0, 2, 4, *range(6, 20), *range(20, 30), 45, 50, 55, *range(60, 70)]
    return [
        witness(place, f"2020-01-{1 + i % 12:02d}", 20.0 if i < miss else 3.0)
        for i, place in enumerate(places)
    ]


def test_r3a_keeps_its_limits(report: ModuleType) -> None:
    assert report.r3a(enough(report, 4))["r3a"] is True  # 90 % of 40 within 15 m
    assert report.r3a(enough(report, 5))["r3a"] is False
    high = [{**w, "diff_two_sided": 6.0} for w in enough(report, 0)]
    assert report.r3a(high)["r3a"] is False  # median above 5 m


def test_r3a_stays_null_when_a_condition_fails(report: ModuleType) -> None:
    found = enough(report, 0)
    no_head = [w for w in found if w["place_km"] >= 6]
    out = report.r3a(no_head)
    assert out["evaluated"] is False and out["r3a"] is None
    assert out["conditions"]["at_least_3_places_in_each_reach"] is False
    assert out["median_abs_m"] == pytest.approx(3.0)  # still reported, as "not R3a"
    few_days = [{**w, "date": "2020-01-01", "pass": "rgt0001"} for w in found]
    assert report.r3a(few_days)["r3a"] is None
    one_sided = [{**w, "diff_two_sided": None} for w in found]
    assert report.r3a(one_sided)["r3a"] is None


def test_a_bed_is_recommended_only_when_it_alone_passes_everywhere(report: ModuleType) -> None:
    def r(passes: bool | None) -> dict[str, Any]:
        return {"r3a": {"evaluated": passes is not None, "r3a": passes}}

    def result(p60: bool | None, p30: bool | None, l60: bool | None, l30: bool | None) -> Any:
        surfaces = {
            "patch-breach_60": r(p60),
            "patch-breach_30": r(p30),
            "lower-of-two_60": r(l60),
            "lower-of-two_30": r(l30),
        }
        beds = {k: {"says": "settles nothing"} for k in surfaces}
        out = {"surfaces": surfaces, "deciding_places": [{"place": "km 13", "beds": beds}]}
        return out, [v["r3a"] for v in surfaces.values()]

    assert report.recommendation(*result(False, False, True, True))["bed"] == "lower-of-two"
    assert report.recommendation(*result(True, True, True, True))["bed"] is None
    assert report.recommendation(*result(False, False, True, False))["bed"] is None
    assert report.recommendation(*result(None, False, True, True))["bed"] is None
    out, both = result(False, False, True, True)
    out["deciding_places"][0]["beds"]["lower-of-two_30"]["says"] = (
        "speaks against this bed: too low"
    )
    assert report.recommendation(out, both)["bed"] is None


def test_all_three_variants_must_name_the_same_bed(report: ModuleType) -> None:
    def variant(bed: str | None) -> dict[str, Any]:
        return {"recommendation": {"bed": bed}}

    same = {"a": variant("lower-of-two"), "b": variant("lower-of-two")}
    assert report.combined(same)["bed"] == "lower-of-two"
    assert report.combined({**same, "c": variant(None)})["bed"] is None
    assert report.combined({**same, "c": variant("patch-breach")})["bed"] is None
    assert report.combined({"a": variant(None), "b": variant(None)})["bed"] is None
