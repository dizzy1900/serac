"""The rules of `reports/bed_evidence/PLAN.md` as `scripts/bed_evidence_report.py` codes them.

Every height here is made up in the test (`provenance: synthetic`): a straight V-shaped valley
that no satellite measured. No real elevation model is read.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

CELL = 8.0


@pytest.fixture(scope="module")
def report(repo_root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bed_evidence_report", repo_root / "scripts" / "bed_evidence_report.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def valley(rows: int = 150, wall: float = 0.8) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A made-up valley: the river runs down the rows, falls 2 m in 100 m, walls rise steadily."""
    r, c = np.indices((rows, 41))
    s = (r + 0.5) * CELL
    n = (c - 20) * CELL
    return 3000.0 - 0.02 * s + wall * np.abs(n), s, n


def coarse_of(z: np.ndarray, s: np.ndarray, n: np.ndarray) -> list[tuple[float, float, float]]:
    """Means over blocks of 4 by 4 cells, standing in for the 30 m average."""
    out = []
    for r in range(0, z.shape[0] - 3, 4):
        for c in range(0, z.shape[1] - 3, 4):
            block = z[r : r + 4, c : c + 4]
            if np.isfinite(block).mean() >= 0.75:
                out.append(
                    (
                        float(s[r : r + 4, c : c + 4].mean()),
                        float(n[r : r + 4, c : c + 4].mean()),
                        float(np.nanmean(block)),
                    )
                )
    return out


def readings(report: ModuleType, z: np.ndarray, s: np.ndarray, n: np.ndarray) -> list[Any]:
    found: list[Any] = report.read_bins(z, s, n, CELL, coarse_of(z, s, n))
    return found


def test_a_lone_low_cell_is_not_ground(report: ModuleType) -> None:
    z, s, n = valley()
    z[40, 20] -= 60.0
    good = report.supported(z)
    assert not good[40, 20] and good[60, 20]
    row = next(r for r in readings(report, z, s, n) if r["bin"] == 5)
    assert row["fine"] > 2990.0


def test_the_floor_is_read_and_seen_in_an_open_valley(report: ModuleType) -> None:
    z, s, n = valley()
    rows = readings(report, z, s, n)
    inner = [r for r in rows if 1 <= r["bin"] <= 18]
    assert len(inner) == 18 and all(r["seen"] for r in inner)
    for r in inner:
        true_floor = 3000.0 - 0.02 * (r["bin"] + 1) * 60.0
        assert 0.0 <= r["fine"] - true_floor <= 1.5
        assert r["coarse"] > r["fine"]


def test_a_gap_at_the_river_gives_a_one_sided_reading_above_the_floor(report: ModuleType) -> None:
    z, s, n = valley()
    z[:, 18:23] = np.nan
    rows = readings(report, z, s, n)
    assert rows and not any(r["seen"] for r in rows)
    assert all(r["fine"] >= 3000.0 - 0.02 * (r["bin"] + 1) * 60.0 + 0.8 * 24.0 for r in rows)
    floor = np.full(report.BINS, 2900.0)
    assert all(report.judge_bin(r, floor[r["bin"]], 1.0) is None for r in rows)


def test_a_slope_without_a_far_side_is_not_a_seen_floor(report: ModuleType) -> None:
    z, s, n = valley()
    z[:, :20] = np.nan
    assert not any(r["seen"] for r in readings(report, z, s, n))


def test_too_high_uses_the_coarse_reading_and_too_deep_a_wider_margin(report: ModuleType) -> None:
    reading = {"fine": 1000.0, "coarse": 1006.0, "seen": True}
    assert report.judge_bin(reading, 1022.0, 2.0) == "too_high"
    assert report.judge_bin(reading, 1020.0, 2.0) == "within"
    assert report.judge_bin(reading, 980.0, 2.0) == "within"
    assert report.judge_bin(reading, 978.0, 2.0) == "too_deep"
    assert report.judge_bin({**reading, "seen": False}, 900.0, 2.0) is None
    assert report.judge_bin({**reading, "seen": False}, 1022.0, 2.0) == "too_high"


def place(report: ModuleType, z: np.ndarray, bed_offset: float) -> dict[str, Any] | None:
    _, s, n = valley()
    rows = readings(report, z, s, n)
    floor = np.array([3000.0 - 0.02 * (b + 0.5) * 60.0 + bed_offset for b in range(report.BINS)])
    found: dict[str, Any] | None = report.witness(rows, floor, 2, 12, 1.0)
    return found


def test_two_days_are_needed_and_one_day_of_strips_is_one_witness(report: ModuleType) -> None:
    z, _, _ = valley()
    high = place(report, z, 40.0)
    assert high is not None and high["too_high"] and not high["within"]
    days = {"a": "2015-01-19", "b": "2015-01-19", "c": "2016-04-28", "m": None}
    same_day = report.one_per_day({"a": high, "b": high, "m": high}, days)
    assert list(same_day) == ["2015-01-19"]
    assert report.verdict_bed(same_day) == (None, "one day only")
    two_days = report.one_per_day({"a": high, "c": high}, days)
    assert report.verdict_bed(two_days)[0] == "against: too high"
    assert report.verdict_bed(report.one_per_day({"m": high}, days)) == (
        None,
        "only a mosaic or a scan, which has no day and is one witness",
    )
    assert report.verdict_bed({}) == (None, "no unit has a reading here")


def test_agrees_too_deep_and_disagreement(report: ModuleType) -> None:
    z, _, _ = valley()
    days = {"a": "2015-01-19", "c": "2016-11-06", "s": "2016-04-28"}
    fits = place(report, z, 3.0)
    deep = place(report, z, -40.0)
    assert fits is not None and fits["within"] and not fits["too_high"]
    assert deep is not None and deep["too_deep"] and not deep["within"]
    assert report.verdict_bed(report.one_per_day({"a": fits, "c": fits}, days))[0] == "agrees"
    assert (
        report.verdict_bed(report.one_per_day({"a": deep, "c": deep}, days))[0]
        == "against: too deep"
    )
    assert report.verdict_bed(report.one_per_day({"a": deep, "c": fits}, days)) == (
        None,
        "the witnesses disagree",
    )
    found, why = report.verdict_bed(report.one_per_day({"a": deep, "s": deep}, days))
    assert found is None and "snow" in why


def test_too_deep_needs_a_seen_floor(report: ModuleType) -> None:
    z, _, _ = valley()
    z[:, 18:23] = np.nan
    found = place(report, z, -60.0)
    assert found is not None and not found["too_deep"] and found["fine_minus_bed_m"] is None


def test_a_place_with_too_few_bins_has_no_witness(report: ModuleType) -> None:
    z, s, n = valley(rows=12)
    rows = readings(report, z, s, n)
    floor = np.full(report.BINS, 2990.0)
    assert report.witness(rows, floor, 0, 10, 1.0) is None
    assert report.needed_bins(11) == 6 and report.needed_bins(3) == 2 and report.needed_bins(1) == 1
    assert report.needed_bins(128) == 64 and report.needed_bins(6) == 3


def barrier(report: ModuleType, height: float, gap: bool = False) -> dict[str, Any]:
    z, s, n = valley()
    if height:
        z[60:90, :] += height
    if gap:
        z[60:90, 18:23] = np.nan
    found: dict[str, Any] = report.rise(readings(report, z, s, n), 4, 14)
    return found


def test_barrier_false_real_and_unknown(report: ModuleType) -> None:
    through, wall, hidden = barrier(report, 0.0), barrier(report, 25.0), barrier(report, 0.0, True)
    assert through["right_through"] and through["rise_m"] <= 1.0
    assert wall["rise_m"] >= 20.0
    assert not hidden["right_through"]
    days = {"a": "2015-09-26", "b": "2016-11-06", "w1": "2015-01-19", "w2": "2016-01-07", "m": None}
    judge = report.verdict_barrier
    assert judge({"a": through, "b": through}, days) == ("false", "")
    assert judge({"a": wall, "b": wall}, days) == ("real", "")
    assert judge({"a": through}, days)[0] == "unknown"
    assert judge({"a": wall}, days) == ("unknown", "a rise in one year only")
    assert judge({"w1": wall, "w2": wall}, days) == (
        "unknown",
        "a rise on days from December to May only: it may be snow or debris",
    )
    assert judge({"a": wall, "b": through}, days)[0] == "unknown"
    assert judge({"a": hidden, "b": hidden}, days)[0] == "unknown"
    assert judge({"m": through}, days) == ("unknown", "no strip saw the floor here")


def test_stretches_merge_and_have_a_least_length(report: ModuleType) -> None:
    flag = np.zeros(100, dtype=bool)
    flag[[10, 12, 13, 40]] = True
    flag[60:70] = True
    assert report.stretches(flag) == [(10, 13), (39, 41), (60, 69)]


def test_the_tie_and_its_refusals(report: ModuleType) -> None:
    rng = np.random.default_rng(1)
    laser = 3.0 + rng.normal(0.0, 1.0, 40)
    radar = 3.5 + rng.normal(0.0, 1.0, 400)
    tied = report.tie(laser, radar)
    assert tied["tied"] and tied["tied_by"] == "laser" and abs(tied["shift_m"] - 3.0) < 0.6
    assert not tied["marked"]
    assert report.tie(laser[:10], radar)["tied_by"] == "radar"
    assert not report.tie(laser[:10], radar[:50])["tied"]
    mixed = report.tie(laser - 50.0, radar)
    assert not mixed["tied"] and mixed["stop"]
    assert not report.tie(3.0 + rng.normal(0.0, 9.0, 40), radar)["tied"]
    assert report.tie(laser, radar + 6.0)["marked"]


def test_coarse_cells_need_three_quarters_of_their_cells(report: ModuleType) -> None:
    z = np.array([[1.0, 2.0, np.nan], [3.0, 4.0, np.nan]])
    col = np.array([[0, 0, 1], [0, 0, 1]])
    row = np.zeros((2, 3), dtype=int)
    assert report.coarse_floor(z, col, row, 4.0) == {(0, 0): 2.5}
    assert report.coarse_floor(z, col, row, 6.0) == {}


def test_places_come_from_the_beds_alone(report: ModuleType) -> None:
    base = np.linspace(4000.0, 400.0, report.BINS)
    floors = {f"{b}_{g}": base.copy() for b in ("today", *report.BEDS) for g in report.GRIDS}
    floors["patch-breach_60"][200:230] += 40.0
    floors["lower-of-two_30"][500:520] -= 30.0
    places = report.place_list(floors)
    kinds = [p["kind"] for p in places]
    assert kinds.count("barrier") == 9 and kinds.count("deciding") == 4
    differ = [p for p in places if p["kind"] == "beds differ"]
    assert [(p["km_from"], p["km_to"]) for p in differ] == [(12.0, 13.8), (30.0, 31.2)]
    cuts = [p for p in places if p["kind"] == "cut of lower-of-two"]
    assert len(cuts) == 1 and cuts[0]["deepest_below_todays_floor_m"] == 30.0
    assert not [p for p in places if p["kind"] == "cut of patch-breach"]


def test_with_no_window_every_place_is_null_and_no_bed_is_recommended(
    report: ModuleType, tmp_path: Path
) -> None:
    out = tmp_path / report.OUT
    out.mkdir(parents=True)
    places = [{"id": "barrier km 5.7", "kind": "barrier", "km_from": 5.4, "km_to": 6.0}]
    (out / "places.json").write_text(json.dumps({"places": places}))
    report.stage_heights(argparse.Namespace(repo=tmp_path))
    found = json.loads((out / "heights.json").read_text())
    assert found["windows_held"] == 0 and found["recommended_bed"] is None
    row = found["places"][0]
    assert row["barrier"]["verdict"] == "unknown"
    assert all(row[b]["verdict"] is None and row[b]["reason"] for b in report.BEDS)


# --- Amendment 2 of the plan: holes that the refuting agent found, on made-up ground -------------


def test_a_gap_elsewhere_in_the_belt_means_the_floor_was_not_seen(report: ModuleType) -> None:
    """A slot beside the mapped line, wholly a gap, must not leave a bench read as the floor."""
    z, s, n = valley(wall=0.05)
    z[:, 26:30] = np.nan
    rows = readings(report, z, s, n)
    assert rows and not any(r["seen"] for r in rows)
    floor = np.full(report.BINS, 2900.0)
    assert all(report.judge_bin(r, floor[r["bin"]], 1.0) != "too_deep" for r in rows)


def test_a_lone_low_cell_does_not_pull_a_coarse_mean_down(report: ModuleType) -> None:
    z = np.full((8, 8), 100.0)
    col, row = np.indices(z.shape)[1] // 4, np.indices(z.shape)[0] // 4
    clean = report.coarse_floor(z, col, row, 16.0)
    z[1, 1] = -200.0
    assert report.coarse_floor(z, col, row, 16.0) == clean


def test_too_high_on_one_day_and_too_deep_on_another_is_no_verdict(report: ModuleType) -> None:
    high = {"too_high": True, "too_deep": False, "within": False, "seen_bins": 5}
    deep = {"too_high": False, "too_deep": True, "within": False, "seen_bins": 5}
    by_day = {"2015-01-01": high, "2015-02-01": high, "2016-01-01": deep, "2016-02-01": deep}
    assert report.verdict_bed(by_day)[0] is None


def test_a_bed_wrong_along_300_m_is_not_hidden_by_the_median(report: ModuleType) -> None:
    z, s, n = valley()
    rows = readings(report, z, s, n)
    floor = np.array([3000.0 - 0.02 * (b + 0.5) * 60.0 for b in range(report.BINS)])
    floor[3:8] -= 80.0
    found = report.witness(rows, floor, 1, 17, 1.0)
    assert found is not None and found["too_deep"] and not found["within"]
    assert abs(found["fine_minus_bed_m"]) < 5.0


def test_level_water_is_not_a_false_barrier(report: ModuleType) -> None:
    """A lake behind a real dam is flat to the crest: no rise, and still a dam."""
    z, s, n = valley()
    z[40:75, :] = z[75, :]
    lake = report.rise(readings(report, z, s, n), 4, 14)
    assert lake["right_through"] and lake["rise_m"] <= 1.0 and lake["level_water"]
    days = {"a": "2015-05-08", "b": "2016-04-28"}
    verdict, why = report.verdict_barrier({"a": lake, "b": lake}, days)
    assert verdict == "unknown" and "lake" in why


def test_a_unit_with_two_seen_bins_says_nothing_about_a_barrier(report: ModuleType) -> None:
    thin = {"seen_bins": 2, "enough": False, "level_water": False, "bins": 11, "from_a_hole": False}
    thin |= {"right_through": False, "rise_m": 40.0}
    days = {"a": "2015-05-08", "b": "2016-04-28"}
    assert report.verdict_barrier({"a": thin, "b": thin}, days)[0] == "unknown"


def test_a_hole_in_the_model_is_not_a_wall(report: ModuleType) -> None:
    """Climbing out of a wrong match is a rise of 40 m, and no barrier."""
    days = {"a": "2015-09-26", "b": "2016-11-06"}
    z, s, n = valley()
    z[68:82, :] -= 40.0
    hole = report.rise(readings(report, z, s, n), 4, 14)
    assert hole["rise_m"] > 30.0 and hole["from_a_hole"]
    verdict, why = report.verdict_barrier({"a": hole, "b": hole}, days)
    assert verdict == "unknown" and "hole" in why
    assert not barrier(report, 25.0)["from_a_hole"]


def line(
    heights: list[float], *, first: int = 0, width: list[float] | None = None
) -> list[dict[str, Any]]:
    """Seen floor readings, one for each 60 m, as the second refuting agent built them."""
    wide = width or [25.0] * len(heights)
    return [
        {"bin": first + k, "fine": z, "coarse": z + 4.0, "seen": True, "width_m": w}
        for k, (z, w) in enumerate(zip(heights, wide, strict=True))
    ]


TWO = {"a": "2015-09-26", "b": "2016-11-06"}


def test_a_lake_that_lies_mostly_above_the_place_is_not_called_false(report: ModuleType) -> None:
    """A dam of 25 m at the upper end of the place: inside it the floor only falls."""
    natural = [1000.0 - 1.8 * k for k in range(40)]
    crest = natural[17] + 25.0
    z = [max(v, crest) if k <= 17 else v for k, v in enumerate(natural)]
    found = report.rise(line(z), 15, 24)
    assert found["rise_m"] < 5.0 and found["level_water"]
    assert report.verdict_barrier({"a": found, "b": found}, TWO)[0] == "unknown"
    plain = report.rise(line(natural), 15, 24)
    assert report.verdict_barrier({"a": plain, "b": plain}, TWO)[0] == "false"
    unseen = report.rise(line(natural[14:], first=14), 15, 24)
    said, why = report.verdict_barrier({"a": unseen, "b": unseen}, TWO)
    assert said == "unknown" and "above was not seen" in why


def test_a_short_lake_on_a_steep_river_is_not_called_false(report: ModuleType) -> None:
    natural = [1000.0 - 6.0 * k for k in range(40)]
    z = [max(v, natural[20] + 15.0) if k <= 20 else v for k, v in enumerate(natural)]
    found = report.rise(line(z), 15, 24)
    assert found["rise_m"] < 5.0 and found["level_water"]


@pytest.mark.parametrize("length", [2, 5, 8])
def test_a_long_hole_is_neither_a_wall_nor_a_level_of_the_river(
    report: ModuleType, length: int
) -> None:
    z = [1000.0 - 1.8 * k for k in range(60)]
    for k in range(20, 20 + length):
        z[k] -= 40.0
    found = report.rise(line(z), 18, 29)
    assert found["rise_m"] > 30.0 and found["from_a_hole"]
    assert report.in_holes(line(z)) == set(range(20, 20 + length))
    assert report.in_holes(line([1000.0 - 1.8 * k for k in range(60)])) == set()


def test_a_floor_raised_where_the_valley_narrows_is_not_a_wall(report: ModuleType) -> None:
    z = [1000.0 - 1.8 * k + (20.0 if k >= 20 else 0.0) for k in range(40)]
    slot = report.rise(line(z, width=[25.0] * 20 + [14.0] * 20), 15, 24)
    assert report.verdict_barrier({"a": slot, "b": slot}, TWO)[0] == "unknown"
    fill = report.rise(line(z, width=[25.0] * 20 + [60.0] * 20), 15, 24)
    assert report.verdict_barrier({"a": fill, "b": fill}, TWO)[0] == "real"
