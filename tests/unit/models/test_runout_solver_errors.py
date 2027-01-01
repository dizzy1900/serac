"""The table of the solver's measured errors in an arrival is what the stored records give."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "scripts"))

import runout_solver_errors as errors  # noqa: E402

RUNOUT = _REPO / "reports" / "runout"


def record(name: str) -> Any:
    return json.loads((RUNOUT / name).read_text())


def rows(kind: str, cells: str, ground: str = "") -> list[dict[str, Any]]:
    return [
        r
        for r in errors.build()["rows"]
        if r["kind"] == kind and r["cells_m"] == cells and ground in r["ground"]
    ]


def test_the_stored_table_and_page_are_what_the_records_give() -> None:
    table, page = errors.texts()
    assert errors.RECORD.read_text() == table
    assert errors.PAGE.read_text() == page


def test_every_row_names_a_record_of_this_solver_that_exists() -> None:
    for row in errors.build()["rows"]:
        stored = record(row["record"])
        assert "0.7.0" in stored["solver"] + str(stored.get("solver_version", ""))
        assert row["reference"] and row["path"] and row["where_in_the_record"]


@pytest.mark.parametrize("cells", ["60 m", "30 m", "15 m"])
def test_the_drops_are_the_summary_that_their_own_record_keeps(cells: str) -> None:
    kept = record("grid_convergence_v0.7.0.json")["all_beds"][cells]
    (row,) = rows("drops, along the grid", cells.removesuffix(" m"), "seven beds")
    assert (row["earliest"], row["latest"], row["measured"]) == (
        kept["earliest"],
        kept["latest"],
        kept["of"],
    )


@pytest.mark.parametrize("cells", ["60", "30", "15", "7.5"])
def test_the_valleys_with_several_features_are_the_summary_of_their_record(cells: str) -> None:
    kept = record("cell_size_v0.7.0.json")["valleys_with_several_faults"]["all_stations"][cells]
    families = rows("several features in a row, along the grid", cells, "CELL_SIZE_PLAN")
    assert len(families) == 3
    assert sum(r["measured"] for r in families) == kept["pairs"]
    assert min(r["earliest"] for r in families) == pytest.approx(kept["most_early_per_cent"] / 100)
    assert max(r["latest"] for r in families) == pytest.approx(kept["most_late_per_cent"] / 100)


def test_a_valley_where_nothing_arrives_is_counted_and_has_no_per_cent() -> None:
    (steep,) = rows("smooth valley, at 6 to 37 degrees", "60", "V, sides 1.0")
    stored = [
        run
        for run in record("oblique_channels_v0.7.0.json")["valleys_arrival_effect"]
        if run["valley"].startswith("V, sides 1.0")
        and run["cells_m"] == 60.0
        and 0.0 < run["angle_deg"] < 45.0
    ]
    assert all(run["effect"] is None for run in stored)
    assert steep["solver_never_arrives"] == len(stored) == 6
    assert steep["measured"] == 0 and steep["earliest"] is None and steep["sign"] == "late"


def test_a_pass_that_only_the_solver_crosses_is_counted_as_early() -> None:
    above = rows("pass above the head, with friction", "60")
    assert above and above[0]["solver_arrives_where_the_reference_never_does"] >= 1
    assert above[0]["sign"] == "both"


def test_the_missed_tests_carry_the_numbers_of_their_record() -> None:
    cases = record("arrival_effects_v0.7.0.json")["cases"]
    branches = [c for c in cases.values() if c["family"] == "side branches"]
    (row,) = rows("missed test: side branches", "60")
    assert row["latest"] == max(c["effect_60m"] for c in branches)
    assert row["sign"] == "late"


def test_the_beds_held_back_are_not_read() -> None:
    assert "beds held back" not in Path(errors.__file__).read_text().replace(
        "The beds that\n`solver_mend_v0.7.0.json` holds back", ""
    )


def test_the_page_says_what_the_table_is_not() -> None:
    page = errors.PAGE.read_text()
    assert "not a sample of valleys" in page
    assert "no person has reviewed" in page
    assert "## Ground that was never tested" in page
    for word in ("safe", "Langtang arrival of"):
        assert word not in page.replace("No Langtang arrival or reach was read", "")
