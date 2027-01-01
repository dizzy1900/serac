"""The candidate statements about a solver's error, which nothing uses, and their test valleys."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "scripts"))

import runout_not_before as study  # noqa: E402
import runout_oblique_channels as oblique  # noqa: E402

from serac.models.runout import not_before as nb  # noqa: E402

USES = re.compile(r"runout\.not_before|import not_before|runout import [^\n]*\bnot_before\b")
TABLE = nb.load_table(_REPO / "reports" / "runout" / "solver_errors_v0.7.0.json")


def even(cells: float = 60.0, fall: float = 0.04, n: int = 80) -> np.ndarray:
    return np.asarray(-fall * cells * np.arange(n), dtype=float)


def rows(kind: str, cells: str) -> list[dict[str, Any]]:
    return [r for r in TABLE if r["kind"] == kind and r["cells_m"] == cells]


# --- reading the ground -------------------------------------------------------------------------


def test_an_even_strip_has_nothing_but_the_base() -> None:
    kinds = nb.kinds_of(nb.strip_ground(even(), 60.0))
    assert kinds == ("along the grid", "along the grid, wide", "any path")


def test_a_drop_a_hollow_and_a_pass_are_told_apart() -> None:
    floor = even()
    floor[30:] -= 12.0
    assert nb.DROP in nb.kinds_of(nb.strip_ground(floor, 60.0))
    floor = even()
    floor[40:44] += 5.0
    kinds = nb.kinds_of(nb.strip_ground(floor, 60.0))
    assert nb.POOL in kinds and nb.PASS not in kinds
    floor[40:44] += 20.0
    assert nb.PASS in nb.kinds_of(nb.strip_ground(floor, 60.0))


def test_a_rise_below_the_arrival_depth_is_no_obstacle() -> None:
    floor = even(fall=0.0)
    floor[40] += 0.4
    assert nb.POOL not in nb.kinds_of(nb.strip_ground(floor, 60.0))


def test_a_steep_start_is_found() -> None:
    floor = even(fall=0.04)
    floor[:6] += 0.25 * 60.0 * np.arange(6, 0, -1)
    assert nb.STEEP in nb.kinds_of(nb.strip_ground(floor, 60.0))


def rotated(side: float, angle: float, cells: float) -> nb.PathGround:
    along, across, c, s = oblique.frame(angle, 6000.0, 420.0, cells, 2)
    bed = (6000.0 - along) * 0.05 + side * np.abs(across)
    ends = np.array([1200.0, 4500.0])
    return nb.read_ground(bed, cells, np.stack([ends * c + 420.0 * s, ends * s + 420.0 * c], 1))


@pytest.mark.parametrize(
    ("angle", "direction"), [(0.0, "along the grid"), (20.0, "oblique"), (45.0, "diagonal")]
)
def test_the_direction_of_a_valley_is_read_from_its_line(angle: float, direction: str) -> None:
    ground = rotated(0.3, angle, 30.0)
    assert direction in nb.kinds_of(ground)
    assert float(np.median(ground.angle_deg)) == pytest.approx(angle, abs=0.5)


def test_the_width_is_read_ten_metres_above_the_floor_to_about_a_cell() -> None:
    for side in (0.3, 1.0):
        ground = rotated(side, 20.0, 30.0)
        assert abs(float(np.median(ground.width_m)) - 20.0 / side) < 30.0
    assert "oblique, narrow" in nb.kinds_of(rotated(1.0, 20.0, 30.0))
    assert "oblique, medium" in nb.kinds_of(rotated(0.3, 20.0, 30.0))


# --- the allowances are those of the table ------------------------------------------------------


@pytest.mark.parametrize("cells", [60.0, 30.0])
def test_the_base_allowance_is_the_latest_valley_with_several_features(cells: float) -> None:
    found = nb.allowance(nb.BASE, (nb.BASE,), cells, TABLE)
    base = rows("several features in a row, along the grid", f"{cells:g}")
    assert found.late == max(r["latest"] for r in base)
    assert found.early == -min(r["earliest"] for r in base)
    said = nb.not_before(1000.0, nb.strip_ground(even(cells), cells), TABLE)
    assert said.not_before_s == pytest.approx(1000.0 / (1.0 + found.late))
    assert said.reasons == ()


def test_the_sum_rule_allows_more_than_the_max_rule() -> None:
    floor = even()
    floor[30:] -= 12.0
    floor[50:53] += 5.0
    ground = nb.strip_ground(floor, 60.0)
    by_max, by_sum = (nb.not_before(1000.0, ground, TABLE, rule) for rule in ("max", "sum"))
    assert by_max.not_before_s is not None and by_sum.not_before_s is not None
    assert by_sum.not_before_s < by_max.not_before_s < 1000.0


def test_a_pass_and_a_steep_start_get_no_time_and_say_why() -> None:
    floor = even()
    floor[40:44] += 30.0
    said = nb.not_before(1000.0, nb.strip_ground(floor, 60.0), TABLE)
    assert said.not_before_s is None and "a pass" in said.reasons[0]
    assert said.wording.startswith(nb.NO_BAND)
    band = nb.widened_band(1000.0, 1200.0, nb.strip_ground(floor, 60.0), TABLE)
    assert band.not_before_s is None and band.not_after_s is None


def test_ground_on_which_the_solver_never_arrived_gets_no_time() -> None:
    said = nb.not_before(1000.0, rotated(1.0, 20.0, 60.0), TABLE)
    assert said.not_before_s is None
    assert any("never arrived" in reason for reason in said.reasons)


def test_few_runs_carry_no_allowance() -> None:
    found = nb.allowance("along the grid, medium", ("along the grid",), 60.0, TABLE)
    assert found.late is None and 0 < found.runs < nb.MIN_RUNS


def test_a_band_has_no_latest_time_where_the_early_allowance_has_no_bound() -> None:
    ground = nb.strip_ground(even(), 60.0)
    band = nb.widened_band(1000.0, 1200.0, ground, TABLE)
    assert band.not_before_s is not None and band.not_after_s is not None
    assert band.not_after_s == pytest.approx(1200.0 / (1.0 - band.early_allowance))
    assert band.not_before_s < 1000.0 < 1200.0 < band.not_after_s


def test_allowances_exist_for_the_cells_of_a_forecast_only() -> None:
    with pytest.raises(ValueError, match="60 and 30 m"):
        nb.not_before(1000.0, nb.strip_ground(even(15.0), 15.0), TABLE)


def test_the_flat_allowance_is_the_latest_bounded_error_of_the_table() -> None:
    for cells in ("60", "30"):
        latest = max(r["latest"] for r in TABLE if r["cells_m"] == cells and r["latest"])
        assert nb.flat_late(float(cells), TABLE) == latest


def test_no_wording_promises_anything() -> None:
    source = Path(nb.__file__).read_text()
    assert "safe" not in source.lower()
    said = nb.not_before(1000.0, nb.strip_ground(even(), 60.0), TABLE)
    assert "not a measured time and not a promise" in said.wording


def test_nothing_in_serac_uses_the_module() -> None:
    """The candidates change nothing that a forecast says: no module imports them."""
    users = [
        path.relative_to(_REPO).as_posix()
        for path in (_REPO / "src").rglob("*.py")
        if path.name != "not_before.py" and USES.search(path.read_text())
    ]
    assert users == []


# --- the valleys of the test --------------------------------------------------------------------


def test_the_valleys_are_drawn_the_same_way_every_time() -> None:
    assert study.draw_strips() == study.draw_strips()
    assert study.draw_across() == study.draw_across()
    assert len(study.draw_strips()) == 40 and len(study.draw_across()) == 12


def test_every_strip_has_several_features_and_is_none_of_the_stored_valleys() -> None:
    for valley in study.draw_strips().values():
        assert len(set(valley["order"]) - {"E"}) >= 2
        assert 4 <= len(valley["order"]) <= 6
        assert valley["fall"] not in (0.02, 0.04, 0.08)
        assert 0.004 <= valley["mu"] <= 0.06 and 200.0 <= valley["xi"] <= 3000.0


def test_a_strip_is_continuous_where_its_stretches_meet() -> None:
    for name in list(study.draw_strips())[:10]:
        valley = study.draw_strips()[name]
        ground, length, stations = study.strip_floor(valley)
        x = np.arange(0.0, length, 1.0)
        z = ground(x)
        highest_step = max(of.get("drop", 0.0) for of in valley["stretches"]) / study.RAMP_M
        assert float(np.abs(np.diff(z)).max()) <= max(highest_step, 1.0) + valley["fall"] + 1e-6
        assert len(stations) == len(valley["order"])


def test_a_pass_of_a_strip_rises_against_the_flow_by_what_was_drawn() -> None:
    of = {"length": 1200.0, "rise": 25.0}
    s = np.arange(0.0, 1200.0, 1.0)
    floor = -study.descent("R", s, of, 0.05)
    rise = max(float(floor[i:].max() - floor[i]) for i in range(0, s.size, 10))
    assert 25.0 - 1.0 <= rise <= 25.0 + 0.05 * 300.0


def test_the_ground_across_the_grid_is_read_along_the_valley_line() -> None:
    name, valley = next(iter(study.draw_across().items()))
    assert name == "across 01"
    ground = study.across_path(valley, 20.0, 30.0, 2)
    assert float(np.median(ground.angle_deg)) == pytest.approx(20.0, abs=0.5)
    fall = (ground.floor_m[0] - ground.floor_m[-1]) / (30.0 * (ground.floor_m.size - 1))
    drops = sum(d["drop"] for d in valley["drops"]) / (30.0 * (ground.floor_m.size - 1))
    assert fall == pytest.approx(valley["fall"] + drops, rel=0.15)
    assert math.isfinite(float(np.median(ground.width_m)))


def test_one_station_is_judged_as_the_plan_says() -> None:
    ground = nb.strip_ground(even(), 60.0)
    late = nb.allowance(nb.BASE, (nb.BASE,), 60.0, TABLE).late
    assert late is not None
    one = study.judge(1300.0, 1000.0, 0.01, ground, TABLE)
    assert one["counts"] == "yes" and one["error"] == pytest.approx(0.3)
    assert one["T over reference"]["S0 raw"] == pytest.approx(1.3)
    assert one["T over reference"]["S1-max"] == pytest.approx(1.3 / (1.0 + late), abs=1e-4)
    counted = study.summary([one])
    assert counted["S0 raw"]["too_late"] == 1
    assert counted["S1-max"]["too_late"] == (1.3 / (1.0 + late) > 1.01)
    assert study.judge(None, 1000.0, 0.01, ground, TABLE)["counts"].startswith("no: the forecast")
    assert study.judge(900.0, None, None, ground, TABLE)["counts"].endswith("the solver does")
    assert "moves" in study.judge(900.0, 1000.0, 0.08, ground, TABLE)["counts"]


def test_the_record_holds_the_counts_of_its_own_stations() -> None:
    record = json.loads(study.RECORD.read_text())
    assert record["runs_that_failed"] == 0
    groups: dict[str, list[dict[str, Any]]] = {}
    for name, valley in record["valleys"].items():
        for run, stations in valley["runs"].items():
            cells = run.split(" m")[0]
            for i, one in enumerate(stations):
                if name.startswith("strip"):
                    has_pass = "R" in valley["made_of"]["order"][: i + 1]
                    where = "along the grid, " + ("with a pass" if has_pass else "without a pass")
                else:
                    width = study.true_width_class(valley["made_of"], float(cells), i)
                    along = one["angle_deg"] == 0.0
                    where = (
                        f"a valley with sides, along the grid, {width}"
                        if along
                        else f"across the grid, {width}"
                    )
                groups.setdefault(f"{where}; {cells} m", []).append(one)
    assert set(groups) == set(record["summary"])
    for name, stations in groups.items():
        assert study.summary(stations) == record["summary"][name]


# --- what the second agent found ----------------------------------------------------------------

SECTION_4 = {
    nb.BASE: ["several features in a row, along the grid"],
    nb.DROP: ["drops, along the grid", "drops, at 45 degrees"],
    nb.POOL: [
        "pools, along the grid",
        "missed test: sills",
        "pass below the head",
        "pass below the head, with friction",
        "pools, at 45 degrees",
    ],
    nb.LOW_BANKS: ["channel between low banks, at 6 to 37 degrees"],
    "diagonal, narrow": [
        "smooth valley, at 45 degrees",
        "several features in a row, in a channel at 45 degrees",
    ],
    "oblique, medium": ["smooth valley, at 6 to 37 degrees"],
    "along the grid, narrow": [
        "smooth valley, along the grid",
        "gorge 20 or 40 m wide, along the grid",
    ],
    "along the grid, wide": [],
}


def test_the_rows_of_each_kind_are_those_of_section_4_of_the_plan() -> None:
    """The first count also took the gorges for reaches across the grid, which the plan does not
    name. That hid two misses; the second agent found it."""
    for kind, names in SECTION_4.items():
        found = nb._rows_of(kind, ("diagonal", "oblique"))
        assert [name for name, _ in found] == names, kind
    along = nb._rows_of(nb.DROP, ("along the grid",))
    assert [name for name, _ in along] == ["drops, along the grid"]
    kinds = {row["kind"] for row in TABLE}
    assert {name for names in SECTION_4.values() for name in names} <= kinds


def test_the_beds_of_the_second_agent_are_those_of_the_record() -> None:
    import runout_not_before_refuted as refuted

    record = json.loads(refuted.RECORD.read_text())
    assert list(record["beds"]) == list(refuted.BEDS)
    for name, bed in refuted.BEDS.items():
        stored = record["beds"][name]
        assert stored["made_of"] == json.loads(json.dumps(bed))
        stations = [one for run in stored["runs"].values() for one in run]
        for cells in ("60", "30"):
            mine = [
                one for run, ones in stored["runs"].items() if run.startswith(cells) for one in ones
            ]
            assert study.summary(mine) == stored[f"summary at {cells} m"]
        late = [
            one["T over reference"]["S1-max"] > 1.0 + one["reference_moves"]
            for one in stations
            if one["counts"] == "yes"
        ]
        assert any(late), name
        assert not any(nb.PASS in one["kinds"] for one in stations if one["counts"] == "yes")


def test_a_sill_that_the_flow_just_crosses_makes_the_time_too_late() -> None:
    """One bed of the second agent, run again here against the reference at 7.5 m cells."""
    import runout_not_before_refuted as refuted

    bed = refuted.BEDS["sill of 10 m, fall 2 %, depth 48.7 m"]
    reference = study.run_valley(bed, "reference", 7.5, 0.0)["arrival_s"][1]
    arrival = study.run_valley(bed, "solver", 60.0, 45.0)["arrival_s"][1]
    ground = study.strip_path(bed, 60.0, 45.0, 1)
    assert nb.PASS not in nb.kinds_of(ground) and nb.POOL in nb.kinds_of(ground)
    for rule in ("max", "sum"):
        said = nb.not_before(arrival, ground, TABLE, rule)
        assert said.not_before_s is not None
        assert said.not_before_s > 1.1 * reference


def test_the_result_page_carries_the_numbers_of_the_records() -> None:
    import runout_not_before_refuted as refuted

    page = (_REPO / "reports" / "runout" / "NOT_BEFORE.md").read_text()
    summary = json.loads(study.RECORD.read_text())["summary"]
    for cells, median in (("60", "0.85"), ("30", "0.88")):
        strips = summary[f"along the grid, without a pass; {cells} m"]["S1-max"]
        assert (strips["gives_a_time"], strips["too_late"]) == (312, 0)
        assert f"{strips['median_T_over_reference']:.2f}" == median
        assert f"| along the grid, no pass | {cells} | 336 | 312 | 24 | **0** | {median} |" in page
    narrow = summary["across the grid, narrow; 60 m"]
    assert (narrow["S1-max"]["too_late"], narrow["S1-sum"]["too_late"]) == (2, 1)
    assert "| across the grid, narrow | 60 | 46 | 13 | 33 | **2** | 0.94 | **1.07** |" in page
    medium = summary["across the grid, medium; 30 m"]["S1-max"]
    assert (medium["gives_a_time"], medium["too_late"]) == (20, 2)
    beds = json.loads(refuted.RECORD.read_text())["beds"]
    worst = beds["sill of 7 m, fall 0.5 %, depth 34.4 m"]["summary at 60 m"]["S1-max"]
    assert f"**{worst['latest_T_over_reference']:.2f}**" in page
    runs = [one for bed in beds.values() for run in bed["runs"].values() for one in run]
    never = sum("forecast has no arrival" in one["counts"] for one in runs)
    assert f"{never} of {len(runs)} station runs" in page
    for said in (
        "No person has reviewed",
        "NOT r.avaflow",
        "v0.2.0",
        "No statement about time held",
    ):
        assert said in page
    assert "safe" not in page.lower()
