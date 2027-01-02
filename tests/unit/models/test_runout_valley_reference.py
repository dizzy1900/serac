"""The second program for valleys with sides: is it right on its own, and is it apart?

Cases T1 to T12 of `reports/runout/VALLEY_REFERENCE_PLAN.md`, here on meshes small enough for the
suite; the sizes of the record are in `reports/runout/valley_reference_checks.json`, written by
`scripts/runout_valley_reference.py checks`. Every bed is made up. Nothing here is r.avaflow, and
no Langtang arrival or reach is read.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest

from serac.models.runout import valley_reference as vr
from serac.models.runout import valley_reference_cases as cases

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "src" / "serac" / "models" / "runout"
REPORTS = ROOT / "reports" / "runout"


# -- apart from the solver -----------------------------------------------------------------------


def test_it_takes_nothing_from_the_solver_but_gravity() -> None:
    tree = ast.parse((SOURCE / "valley_reference.py").read_text(encoding="utf-8"))
    taken = {
        (node.module, name.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("serac")
        for name in node.names
    }
    assert taken == {("serac.models.runout.params", "GRAVITY")}
    assert not any(
        isinstance(node, ast.Import) and any(a.name.startswith("serac") for a in node.names)
        for node in ast.walk(tree)
    )


def test_nothing_in_the_package_uses_it() -> None:
    users = [
        path.name
        for path in (ROOT / "src").rglob("*.py")
        if "valley_reference" in path.read_text(encoding="utf-8")
        and path.name not in {"valley_reference.py", "valley_reference_cases.py"}
    ]
    assert users == []


# -- T1: rest ------------------------------------------------------------------------------------


@pytest.mark.parametrize("form", vr.FORMS)
@pytest.mark.parametrize("bent", [False, True])
def test_water_at_rest_over_a_v_stays_at_rest(form: str, bent: bool) -> None:
    found = cases.rest(form, bent, steps_s=8.0)
    assert found["steps"] > 100 and found["wet_cells"] > 500 and found["dry_cells"] > 500
    assert found["largest_speed_m_s"] < 1e-10
    assert found["mass_error"] == 0.0 and found["clipped_m3"] == 0.0


def test_a_mesh_that_folds_is_refused() -> None:
    xn, yn = np.meshgrid(np.arange(4.0), np.arange(3.0), indexing="ij")
    with pytest.raises(ValueError, match="folds"):
        vr.mesh_from_nodes(xn[::-1].copy(), yn, lambda x, y: np.zeros_like(x))


# -- T2 to T5: closed answers ----------------------------------------------------------------------


def test_ritter_dam_break() -> None:
    coarse, fine = cases.ritter(250), cases.ritter(500)
    assert fine["l1_depth_m"] < 0.6 * coarse["l1_depth_m"]
    assert abs(fine["place_of_5_percent_error"]) < 0.01
    assert abs(fine["mass_error"]) < 1e-12 and fine["clipped_m3"] == 0.0


def test_stoker_exact_keeps_mass_and_momentum_across_the_bore() -> None:
    hm, um, bore = cases.stoker_exact(10.0, 2.0)
    assert hm * (um - bore) == pytest.approx(2.0 * (0.0 - bore))
    left = hm * (um - bore) ** 2 + 0.5 * cases.G * hm * hm
    assert left == pytest.approx(2.0 * bore**2 + 0.5 * cases.G * 4.0)


def test_stoker_bore() -> None:
    found = cases.stoker(500)
    assert abs(found["bore_speed_error"]) < 0.01
    assert abs(found["bore_height_error"]) < 0.01


def test_dam_break_on_a_slope_with_coulomb_friction() -> None:
    found = cases.slope_dam_break(500)
    assert abs(found["front_error_of_run"]) < 0.01
    assert abs(found["upper_edge_error_of_run"]) < 0.01
    assert found["clipped_m3"] == 0.0


def test_thackers_bowl_converges_above_first_order() -> None:
    coarse, fine = cases.bowl(40, periods=1.0), cases.bowl(80, periods=1.0)
    assert math.log2(coarse["l1_depth_m"] / fine["l1_depth_m"]) > 1.0
    assert fine["l1_over_mean_depth"] < 0.03
    assert abs(fine["mass_error"]) < 1e-12 and fine["clipped_m3"] == 0.0


# -- T6 to T9: a V with a known section ----------------------------------------------------------


@pytest.mark.parametrize(
    ("side", "form"),
    [(1.0, "ground"), (1.0, "valley"), (0.3, "ground"), (1.0, "surface, side friction")],
)
def test_flow_in_a_v_follows_each_column(side: float, form: str) -> None:
    found = cases.uniform_v(side, form, 2.0)
    assert found["discharge_ratio"] == pytest.approx(1.0, abs=0.01)
    assert found["exact_over_steady"] < 0.95, "the flow must still be gaining speed"


@pytest.mark.parametrize("form", vr.FORMS)
def test_a_slug_in_a_steep_v_gains_speed_by_its_form(form: str) -> None:
    found = cases.slug(1.0, form, 2.0)
    assert found["speed_ratio"] == pytest.approx(1.0, abs=0.01)


def test_friction_by_the_area_of_ground_is_off_unless_asked_for_and_slows_a_filled_v() -> None:
    valley = cases.VALLEYS["B"]
    mesh = cases.reference_mesh(valley, 4.0, end_m=1800.0)
    start = valley.release(mesh.x, mesh.y)

    def flow(by_area: bool) -> float:
        out = vr.run(
            mesh, start, t_end=25.0, mu=cases.MU, xi=cases.XI, form="surface", side_friction=by_area
        )
        return float(out.hu.sum())

    plain = vr.run(mesh, start, t_end=25.0, mu=cases.MU, xi=cases.XI, form="surface")
    assert float(plain.hu.sum()) == flow(False)
    assert flow(True) < 0.9 * flow(False)


def test_the_forms_differ_by_the_cosine_of_the_side() -> None:
    assert cases.factor_in_a_filled_v("ground", 1.0, 0.05) == pytest.approx(0.7067, abs=1e-4)
    assert cases.factor_in_a_filled_v("surface", 1.0, 0.05) == pytest.approx(0.99875, abs=1e-5)


def test_dam_break_in_a_dry_v() -> None:
    found = cases.v_dam_break(1.0, 2.0, 30.0)
    assert found["depth_at_the_dam_ratio"] == pytest.approx(1.0, abs=0.02)
    assert found["upstream_wave_ratio"] == pytest.approx(1.0, abs=0.02)


# -- T10 to T12 ----------------------------------------------------------------------------------


def test_second_order_on_a_mesh_that_bends() -> None:
    found = cases.measured_order(20)
    assert found["order_fine"] > 1.5


def test_a_straight_valley_on_a_bent_mesh_arrives_at_the_same_time() -> None:
    found = cases.bent_mesh_arrival(2.0)
    assert found["ratio"] == pytest.approx(1.0, abs=0.01)
    assert found["straight_touched_a_side"] == 0.0 and found["bent_touched_a_side"] == 0.0


def test_a_valley_run_keeps_its_mass_and_tells_when_it_touches_a_side() -> None:
    valley = cases.VALLEYS["D"]
    mesh = cases.reference_mesh(valley, 4.0, end_m=1600.0)
    out = vr.run(
        mesh, valley.release(mesh.x, mesh.y), t_end=30.0, mu=cases.MU, xi=cases.XI, form="surface"
    )
    assert abs(out.mass_error) < 1e-12 and out.volume_clipped_m3 == 0.0
    assert not out.touched_a_side
    narrow = cases.reference_mesh(valley, 4.0, wider=0.6, end_m=1600.0)
    shut_in = vr.run(narrow, valley.release(narrow.x, narrow.y), t_end=5.0, form="surface")
    assert shut_in.touched_a_side


def test_a_watcher_can_end_a_run() -> None:
    mesh = cases.reference_mesh(cases.VALLEYS["D"], 4.0, end_m=1600.0)
    start = cases.VALLEYS["D"].release(mesh.x, mesh.y)
    out = vr.run(mesh, start, t_end=30.0, every_s=1.0, watch=lambda t, h, hu, hv: t >= 3.0)
    assert out.time_s == pytest.approx(3.0)


# -- reading an arrival --------------------------------------------------------------------------


def test_arrival_is_read_between_cell_centres() -> None:
    along = np.array([10.0, 30.0, 50.0, 70.0])
    times = np.array([1.0, 3.0, 5.0, np.nan])
    assert cases.arrival_at(along, times, (20.0, 40.0, 60.0, 5.0)) == [2.0, 4.0, None, None]


def test_a_cell_reached_late_does_not_hide_the_front() -> None:
    along = np.array([10.0, 30.0, 30.0, 50.0])
    times = np.array([1.0, 9.0, 3.0, 5.0])
    assert cases.arrival_at(along, times, (40.0,)) == [4.0]


# -- the valleys ---------------------------------------------------------------------------------


def test_a_column_counts_as_reached_when_its_first_cell_is() -> None:
    """The fault that a second agent found: bank cells of the column before hid the front."""
    along = np.repeat(np.array([10.0, 30.0, 50.0]), 5)
    middle = np.repeat(np.array([1.0, 3.0, 5.0]), 5)
    times = middle + np.tile(np.array([9.0, 2.0, 0.0, 2.0, np.nan]), 3)
    assert cases.arrival_at(along, times, [20.0, 40.0]) == pytest.approx([2.0, 4.0])
    shuffled = np.random.default_rng(3).permutation(15)
    assert cases.arrival_at(along[shuffled], times[shuffled], [20.0, 40.0]) == pytest.approx(
        [2.0, 4.0]
    )


def test_the_valleys_are_those_of_the_plan() -> None:
    assert list(cases.VALLEYS) == list("ABCDEFGH")
    x = np.array([2300.0, 2400.0, 2500.0])
    zero = np.zeros(3)
    g, h, c = (cases.VALLEYS[k].bed(x, zero) for k in "GHC")
    assert (g - c)[0] == pytest.approx(30.0) and (g - c)[2] == pytest.approx(0.0)
    assert (h - c)[1] == pytest.approx(8.0)
    bend = cases.VALLEYS["F"]
    assert float(np.abs(bend.line(np.array([375.0, 1125.0]))).max()) == pytest.approx(60.0)


# -- the records ---------------------------------------------------------------------------------


def test_the_record_of_the_checks_says_what_was_met() -> None:
    record = json.loads((REPORTS / "valley_reference_checks.json").read_text(encoding="utf-8"))
    checks = record["checks"]
    assert [name for name in checks if name.startswith("T") and "added" not in name] == [
        "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T11", "T12",
    ]  # fmt: skip
    missed = [name for name, check in checks.items() if check.get("met") is False]
    assert missed == [], "a missed check must be said on the page, and listed here"


# -- the record of the comparison ----------------------------------------------------------------


def _comparison() -> dict[str, Any]:
    path = REPORTS / "valley_reference_v0.7.0.json"
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def test_every_run_of_the_second_program_kept_its_mass_and_stayed_in_its_mesh() -> None:
    record = _comparison()
    kinds = ("reference_runs", "reference_on_square_cells", "second_program_with_switches")
    runs = [run for kind in kinds for run in record[kind]]
    assert len(record["reference_runs"]) >= 8 * (3 + 3 + 1)
    for run in runs:
        assert abs(run["mass_error"]) < 1e-12, run["valley"]
        assert run["clipped_m3"] == 0.0
        assert not run["touched_a_side"]


def test_no_diagnostic_run_is_filed_as_a_reference() -> None:
    record = _comparison()
    for run in record["reference_runs"] + record["reference_on_square_cells"]:
        assert not run["plain_hll"]
        assert not run["velocities_constant_in_a_cell"]
    assert all(
        run["plain_hll"] or run["velocities_constant_in_a_cell"]
        for run in record["second_program_with_switches"]
    )


def test_the_record_holds_the_planned_solver_runs() -> None:
    record = _comparison()
    planned = {
        (valley, angle, cells)
        for valley in cases.VALLEYS
        for angle in (0.0, 14.0, 31.0, 45.0)
        for cells in (60.0, 30.0, 15.0, 7.5)
    }
    found = {(run["valley"], run["angle_deg"], run["cells_m"]) for run in record["solver_runs"]}
    assert planned <= found
    assert record["solver_version"] == "0.7.0"


def test_the_solver_along_the_grid_is_late_against_its_own_equations_in_the_record() -> None:
    """What the page says in its first lines, read from the record and not from the page."""
    record = _comparison()
    finest: dict[str, dict[str, Any]] = {}
    for run in record["reference_runs"]:
        held = finest.get(run["valley"])
        if run["form"] == "ground" and (held is None or run["across_m"] < held["across_m"]):
            finest[run["valley"]] = run
    late = []
    for run in record["solver_runs"]:
        if run["angle_deg"] == 0.0 and run["cells_m"] <= 7.5:
            reference = finest[run["valley"]]["arrival_s"]["0.02"][-1]
            late.append(run["arrival_s"]["0.02"][-1] / reference - 1.0)
    assert len(late) == 16
    assert 0.03 < min(late) < max(late) < 0.25


def test_the_tables_are_what_the_script_writes_from_the_record() -> None:
    name = "runout_valley_reference_report"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    report = importlib.util.module_from_spec(spec)
    sys.modules[name] = report
    try:
        spec.loader.exec_module(report)
        written = report.render()
    finally:
        del sys.modules[name]
    assert (REPORTS / "VALLEY_REFERENCE_TABLES.md").read_text(encoding="utf-8") == written
