"""The tools, the record and the pages of `reports/runout/SILL_MEND.md`.

Every bed is made up. These tests say nothing about whether a switch mends anything: they check
that the tools do what they say, and that the page says no more than its record.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

_REPO = Path(__file__).resolve().parents[3]
for _folder in (_REPO / "scripts", _REPO / "tests" / "unit" / "models"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import runout_sill_core as core  # noqa: E402
import runout_sill_mend as study  # noqa: E402
import runout_sill_mend_report as report  # noqa: E402

from serac.models.runout.langtang import FORBIDDEN_VOCABULARY  # noqa: E402

_RECORD = _REPO / "reports" / "runout" / "sill_mend_v0.7.0.json"
_PAGE = _REPO / "reports" / "runout" / "SILL_MEND.md"
_PAGES = (
    _PAGE,
    _REPO / "reports" / "runout" / "SILL_MEND_PLAN.md",
    _REPO / "docs" / "adr" / "ADR-0054-what-to-do-about-a-rise-in-the-valley-floor.md",
)


# -- the tools -------------------------------------------------------------------------------------


@pytest.mark.parametrize("limit", [31.7, 40.0, 12.3456, 55.0])
def test_halving_finds_a_limit_inside_and_outside_its_first_bracket(limit: float) -> None:
    found = core.halved(lambda value: value >= limit, 30.0, 40.0, 0.005)
    assert found["limit"] >= limit
    assert found["limit"] - limit <= 0.005 * found["limit"]
    assert found["below"] < limit


def test_halving_says_why_when_there_is_no_limit() -> None:
    assert core.halved(lambda value: False, 1.0, 2.0, 0.01)["limit"] is None
    assert core.halved(lambda value: False, 1.0, 2.0, 0.01)["why"] == "never arrives"
    assert core.halved(lambda value: True, 1.0, 2.0, 0.01)["why"].startswith("arrives at every")


def test_a_coarse_cell_holds_the_volume_and_the_momentum_of_the_fine_ones() -> None:
    rng = np.random.default_rng(3)
    h, q = rng.uniform(0.0, 4.0, 64), rng.uniform(-9.0, 9.0, 64)
    coarse_h, coarse_q = core.coarsened(h, q, 3.75, 30.0)
    assert coarse_h.shape == (8,)
    assert coarse_h.sum() * 30.0 == pytest.approx(h.sum() * 3.75, rel=1e-12)
    assert coarse_q.sum() * 30.0 == pytest.approx(q.sum() * 3.75, rel=1e-12)


def test_every_bed_of_the_plan_can_be_made_and_holds_water() -> None:
    assert set(study.USED) == set(study.BED_NAMES) - {"P4"}
    for name in study.BED_NAMES:
        bed = study.bed_of(name)
        strip = bed.make(bed.base)
        _, ground, h0, _ = core.cells(strip, 60.0)
        assert np.isfinite(ground).all() and h0.max() > 0.0, name
        assert bed.kind in ("pass", "sill", "pools")


def test_the_held_back_beds_come_from_the_plans_seed_and_ranges() -> None:
    drawn = study.held_back()
    assert study.HELD_SEED == 2027010103
    assert drawn == study.held_back()
    kinds = [each["kind"] for each in drawn.values()]
    assert (kinds.count("pass"), kinds.count("sill"), kinds.count("pools")) == (4, 6, 4)
    for each in drawn.values():
        if each["kind"] == "sill":
            assert 0.005 <= each["fall"] <= 0.03 and 5.0 <= each["rise"] <= 15.0
            assert 1.5 * each["fall"] - 1e-4 <= each["mu"] <= 3.0 * each["fall"] + 1e-4
        elif each["kind"] == "pass":
            assert 0.08 <= each["slope"] <= 0.25 and 25.0 <= each["speed"] <= 45.0
        else:
            steepest = 2.0 * np.pi * each["height"] / each["wavelength"]
            assert steepest > each["fall"], "a wavy floor of the plan has hollows"


def test_a_job_has_one_key_whatever_the_order_of_its_options() -> None:
    one = study.job("mend", "limit", bed="S1", dx=60.0, place=0.25)
    other = study.job("screen", "limit", place=0.25, dx=60.0, bed="S1")
    assert study.key_of(one) == study.key_of(other), "a part is no part of the key"
    assert study.key_of(one) != study.key_of(study.job("mend", "limit", bed="S1", dx=30.0))


def test_the_settings_name_only_switches_that_exist() -> None:
    from serac.models.runout.solver_mend import SWITCHES

    for names in (*study.SETTINGS.values(), *study.ONE_AT_A_TIME):
        for name in names:
            assert name in SWITCHES or name.split()[0] in SWITCHES, name
    assert set(study.MEASURED) <= set(study.SETTINGS)
    assert study.SETTINGS["v0.7.0"] == ()


# -- what the tables print -------------------------------------------------------------------------


def test_numbers_are_never_printed_as_minus_zero() -> None:
    assert report.number(-0.04) == "0.0"
    assert report.signed(-0.04) == "0.0"
    assert report.signed(0.04) == "0.0"
    assert report.signed(0.05001) == "+0.1"
    assert report.number(None) == "never"
    assert report.signed(None) == "none"


def test_a_spread_counts_the_runs_without_a_limit() -> None:
    assert report.spread([1.04, 1.04]) == "+1.0"
    assert report.spread([-2.0, 3.0, None]) == "-2.0 to +3.0 (1 without)"
    assert report.spread([None, None]) == "none"


def test_a_table_the_record_cannot_give_is_refused() -> None:
    page = "a\n<!-- table one -->\nold\n<!-- end -->\nb\n"
    new = "a\n<!-- table one -->\nnew\n<!-- end -->\nb\n"
    assert report.with_tables(page, {"one": "new"}) == new
    with pytest.raises(KeyError, match="one"):
        report.with_tables(page, {})


def test_an_empty_table_does_not_take_the_text_after_it() -> None:
    page = "<!-- table one -->\n<!-- end -->\nkept\n<!-- table two -->\nold\nrows\n<!-- end -->\n"
    new = "<!-- table one -->\n1\n<!-- end -->\nkept\n<!-- table two -->\n2\n<!-- end -->\n"
    assert report.with_tables(page, {"one": "1", "two": "2"}) == new
    assert report.with_tables(new, {"one": "1", "two": "2"}) == new


# -- the record and the pages ----------------------------------------------------------------------


def _record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(_RECORD.read_text(encoding="utf-8"))
    return found


def test_the_record_is_simulated_and_names_no_machine_and_no_place() -> None:
    record = _record()
    assert record["provenance"] == "simulated"
    assert record["solver"].endswith("v0.7.0")
    text = _RECORD.read_text(encoding="utf-8")
    assert "/Users/" not in text and "/home/" not in text and "hostname" not in text
    assert "angtang" not in text.replace("No Langtang arrival or reach was read", "")
    assert record["processor_hours"] <= 20.0, "the budget of the task"


def test_the_record_holds_every_bed_at_four_places_for_the_measured_settings() -> None:
    record = report.Record(_record())
    assert tuple(_record()["measured_at_four_places"]) == study.MEASURED
    for bed in study.USED:
        for surge in report.surges(bed):
            assert record.limit(bed, "reference", report.REFERENCE_M, surge) is not None, bed
            for dx in report.CELLS_M:
                for setting in study.MEASURED:
                    runs = [
                        run for run in record.find("limit", bed=bed, scheme="solver", dx=dx,
                                                   surge=surge, switches=record.settings[setting])
                        if "cfl" not in run["options"]
                    ]  # fmt: skip
                    places = sorted(run["options"].get("place", 0.0) for run in runs)
                    assert places == list(report.PLACES), (bed, surge, dx, setting)


def test_no_run_of_the_record_failed_without_being_counted() -> None:
    failed = [run for run in _record()["runs"] if "failed" in run["result"]]
    assert len(failed) == _record()["runs_that_failed"]


def test_every_table_of_the_page_is_the_one_the_record_gives() -> None:
    page = _PAGE.read_text(encoding="utf-8")
    made = report.tables(report.Record(_record()))
    assert report.with_tables(page, made) == page
    assert len(report.BLOCK.findall(page)) >= 12


def test_the_pages_say_what_they_are_and_none_of_the_forbidden_words() -> None:
    for page in _PAGES:
        text = page.read_text(encoding="utf-8")
        assert "no person has reviewed" in text.lower(), page.name
        assert "validated" not in text.lower(), page.name
        for word in FORBIDDEN_VOCABULARY:
            assert word not in text.lower(), (page.name, word)
    assert "NOT r.avaflow" in _PAGES[0].read_text(encoding="utf-8")
    assert "NOT r.avaflow" in _PAGES[1].read_text(encoding="utf-8")
    assert "Proposed" in _PAGES[2].read_text(encoding="utf-8")
