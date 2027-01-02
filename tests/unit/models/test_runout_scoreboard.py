"""The switches of the solver candidate and the scoreboard that judges it.

Plan: `reports/runout/CANDIDATE_PLAN.md`. The switches are experiments of
`serac.models.runout.solver_mend`, off unless asked for; nothing here is a solver version.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.models.runout import solver, solver_mend
from serac.models.runout.solver_mend import SWITCHES, switched

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

NEW = ("carried momentum", "steady slopes", "slopes beside rest")


def test_the_new_switches_are_named_and_off() -> None:
    kept = solver._hll_flux, solver._limited_slope, solver._slope_part
    assert all(name in SWITCHES for name in NEW)
    with switched(*NEW):
        assert solver._hll_flux is not kept[0]
        assert solver._limited_slope is not kept[1]
    assert (solver._hll_flux, solver._limited_slope, solver._slope_part) == kept


def test_the_steady_slope_is_minmod_where_five_cells_rise_and_nothing_elsewhere() -> None:
    wet = np.ones((1, 9), dtype=bool)
    ramp = np.array([[0.0, 1.0, 3.0, 4.0, 6.0, 9.0, 10.0, 12.0, 13.0]])
    steady, minmod = solver_mend._steady(ramp, wet, 1), solver._limited_slope(ramp, wet, 1)
    assert np.array_equal(steady[0, 2:-2], minmod[0, 2:-2])
    assert not steady[0, :2].any() and not steady[0, -2:].any()  # no five cells in a row there
    zigzag = np.array([[0.0, 1.0, 0.5, 2.0, 1.5, 3.0, 2.5, 4.0, 3.5]])
    assert not solver_mend._steady(zigzag, wet, 1).any()
    # one cell out of line takes the slope from the two cells on either side of the kink
    kinked = ramp.copy()
    kinked[0, 4] = 3.5
    found = solver_mend._steady(kinked, wet, 1)
    assert not found[0, 2:6].any() and found[0, 6] > 0.0
    # and along the other axis it is the same
    assert np.array_equal(solver_mend._steady(ramp.T.copy(), wet.T.copy(), 0), steady.T)


def test_a_cell_that_is_not_wet_takes_the_steady_slope_from_two_cells_either_side() -> None:
    ramp = np.arange(9.0)[None, :]
    wet = np.ones((1, 9), dtype=bool)
    wet[0, 0] = False
    found = solver_mend._steady(ramp, wet, 1)
    assert not found[0, :3].any() and found[0, 3] == 1.0


@pytest.mark.parametrize("un", [-9.0, -1.0, 0.0, 1.0, 9.0])
def test_carried_momentum_takes_the_momentum_along_a_face_from_the_side_the_water_leaves(
    un: float,
) -> None:
    one = np.ones((1, 1))
    state = (3.0 * one, un * one, 4.0 * one, 5.0 * one, 2.0 * one, un * one, -7.0 * one, 4.0 * one)
    plain = solver._hll_flux(*state)
    with switched("carried momentum"):
        carried = solver._hll_flux(*state)
    assert all(np.array_equal(a, b) for a, b in zip(plain[:2], carried[:2], strict=True))
    assert np.array_equal(plain[3], carried[3])
    along = 4.0 if float(plain[0][0, 0]) >= 0.0 else -7.0
    assert float(carried[2][0, 0]) == float(plain[0][0, 0]) * along


def test_carried_momentum_changes_nothing_where_both_sides_move_alike() -> None:
    one = np.ones((2, 3))
    state = (3.0 * one, 2.0 * one, 4.0 * one, 5.0 * one, 2.5 * one, 2.0 * one, 4.0 * one, 4.5 * one)
    plain = solver._hll_flux(*state)
    with switched("carried momentum"):
        carried = solver._hll_flux(*state)
    assert np.allclose(plain[2], carried[2], rtol=1e-14)


# -- the record and the page ----------------------------------------------------------------


@pytest.fixture(scope="module")
def board() -> Iterator[Any]:
    """The scoreboard adds its drawn beds to the lists of other modules: taken out again here."""
    import runout_scoreboard

    runout_scoreboard.register()
    yield runout_scoreboard
    runout_scoreboard.unregister()


@pytest.fixture(scope="module")
def record(board: Any) -> Any:
    return json.loads(board.RECORD.read_text(encoding="utf-8"))


def test_the_candidate_and_the_drawn_beds_are_those_of_the_record(board: Any, record: Any) -> None:
    assert record["schemes"]["candidate"] == ["velocity slopes", "carried momentum"]
    assert board.switches_of("candidate") == record["schemes"]["candidate"]
    assert record["seed"] == board.SEED
    assert record["drawn"] == json.loads(json.dumps(board.DRAWN))
    assert sorted(record["drawn"]["building_valleys"] + record["drawn"]["held_back_valleys"]) == [
        *"ABCDEFGH",
        "HV1",
        "HV2",
        "HV3",
    ]


@pytest.mark.slow
def test_the_runs_the_tables_the_verdict_and_the_page_agree(
    board: Any, record: Any, tmp_path: Path
) -> None:
    page = board.PAGE.read_text(encoding="utf-8")
    assert board.faults_of(record, page, tmp_path / "runs") == []


def test_a_number_changed_in_a_table_of_the_page_is_found(board: Any, record: Any) -> None:
    page = board.PAGE.read_text(encoding="utf-8")
    tables = board.page_tables(record)
    assert all(
        f"<!-- table {name} -->\n{made}<!-- end -->" in page for name, made in tables.items()
    )
    row = record["tables"]["held flood"]["rows"][0]
    text = row["texts"]["candidate"]
    changed = page.replace(f"| {row['what']} | {row['texts']['v0.7.0']} | {text} |", "| x |")
    assert changed != page
    assert board.write_page(record, changed) == page


def test_a_run_changed_in_the_record_is_found(board: Any, record: Any, tmp_path: Path) -> None:
    other = json.loads(json.dumps(record))
    for run in other["runs_made"]:
        if run["kind"] == "flood" and run["options"]["switches"]:
            run["result"]["A_to_B_s"] += 60.0
    page = board.PAGE.read_text(encoding="utf-8")
    faults = board.faults_of(other, page, tmp_path / "runs")
    assert any("flood" in fault for fault in faults)


def test_the_verdict_is_not_ready_and_says_what_stands_in_the_way(record: Any) -> None:
    assert record["verdict"]["ready"] is False
    assert "H9 the flood (building)" in record["verdict"]["stands_in_the_way"]
    assert "H9 the flood (held)" in record["verdict"]["stands_in_the_way"]
