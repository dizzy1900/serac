"""The prototype on cells that follow the valley: what its mesh and its scheme must keep.

`serac.models.runout.valley_mesh` is research code that nothing uses; see
`reports/runout/VALLEY_MESH.md`. Every bed here is made up.
"""

from __future__ import annotations

import dataclasses
import importlib
import math
import re
from pathlib import Path

import numpy as np
import pytest

from serac.models.runout import valley_mesh as vm
from serac.models.runout import valley_mesh_cases as cases

ROOT = Path(__file__).resolve().parents[3]


def closure(mesh: vm.Mesh) -> float:
    """How far the edges of any cell are from closing, in metres."""
    total = np.zeros((mesh.cells, 2))
    push = mesh.normal[:, :2] * mesh.normal[:, 2:]
    inner = mesh.b >= 0
    for n in range(2):
        np.add.at(total[:, n], mesh.a, push[:, n])
        np.add.at(total[:, n], mesh.b[inner], -push[inner, n])
    return float(np.abs(total).max())


@pytest.mark.parametrize("key", list(cases.NEW))
def test_cells_close_and_neither_overlap_nor_leave_a_hole(key: str) -> None:
    """The cells together cover the strip around the line once: their areas add up to its own."""
    import shapely
    from shapely.geometry import Polygon

    valley = cases.VALLEYS[key]
    mesh = valley.mesh(60.0, 20.0)
    assert (mesh.area > 0.0).all()
    assert closure(mesh) < 1e-5
    s = np.linspace(0.0, valley.reaches[0].line.length, 41)
    pieces = vm.strips(valley.reaches[0].line.points(s), [20.0, 40.0, 60.0, 80.0], [30.0, 80.0])
    shapes = [Polygon(ring) for ring in pieces.polygons]
    together = shapely.union_all(shapes).area
    assert sum(shape.area for shape in shapes) == pytest.approx(together, rel=1e-9)


def test_lines_across_that_meet_end_there() -> None:
    """A bend of 50 m with cells to 80 m from the line: some strips run out on the inside."""
    line = cases.winding(50.0, 150.0)
    points = line.points(np.linspace(0.0, line.length, 67))
    pieces = vm.strips(points, [20.0, 40.0, 60.0, 80.0], [20.0, 40.0, 60.0, 80.0])
    left = [sum(r == row for r in pieces.row) for row in (0, 3)]
    assert left[1] < left[0] == 66
    with pytest.raises(ValueError, match="turns back"):
        vm.strips(np.array([[0.0, 0.0], [10.0, 0.0], [0.0, 0.1]]), [5.0], [5.0])


@pytest.mark.parametrize("size", [(8.0, 5.0), (19.8, 17.5), (47.0, 9.0)])
def test_a_side_valley_joins_at_any_cell_size(size: tuple[float, float]) -> None:
    """At 8 x 2.5 m the join once failed: a corner of a cell was left without its cell."""
    valley = cases.VALLEYS["SIDE"]
    mesh = valley.mesh(*size)
    assert closure(mesh) < 1e-3
    forked = (mesh.b >= 0) & (mesh.branch[mesh.a] != mesh.branch[np.maximum(mesh.b, 0)])
    # the mouth: the side valley, as wide as its whole rows, cut by the main one at 60 degrees
    wide = 2.0 * size[1] * math.ceil(80.0 / size[1])
    assert mesh.normal[forked, 2].sum() == pytest.approx(wide / math.sin(math.pi / 3), rel=1e-3)


def test_random_sharp_bends_are_covered_once() -> None:
    """Radii from 25 m with cells to 160 m from the line, turns of up to 170 degrees."""
    import shapely
    from shapely.geometry import Polygon

    draw = np.random.default_rng(5)
    for _ in range(25):
        line = cases.winding(draw.uniform(25, 300), draw.uniform(30, 170), 4, draw.uniform(0, 300))
        s = np.linspace(0.0, line.length, round(line.length / draw.uniform(15, 60)) + 1)
        rows = [float(v) for v in np.linspace(0.0, draw.uniform(40, 160), 5)[1:]]
        shapes = [Polygon(ring) for ring in vm.strips(line.points(s), rows, rows).polygons]
        once = shapely.union_all([shape.buffer(0) for shape in shapes]).area
        assert sum(shape.area for shape in shapes) == pytest.approx(once, rel=1e-6)


@pytest.mark.parametrize("key", ["R50", "WIDE", "SIDE", "POOL"])
def test_water_at_rest_stays_at_rest(key: str) -> None:
    found = cases.rest(key)
    assert found["largest_speed_m_s"] < 1e-10
    assert found["mass_error"] == 0.0 and found["clipped_m3"] == 0.0
    assert found["wet_cells"] > 500


def test_material_that_friction_holds_stays_and_other_material_moves() -> None:
    found = cases.deposit()
    assert found["held: largest change of depth, m"] == 0.0
    assert found["not held: largest change of depth, m"] > 1.0


@pytest.mark.parametrize("key", ["R50", "SIDE", "BANK"])
def test_mass_is_exact_and_nothing_is_clipped(key: str) -> None:
    valley = cases.VALLEYS[key]
    mesh = valley.mesh(30.0, 10.0)
    out = vm.run(mesh, mesh.mean(valley.released), t_end=200.0, mu=cases.MU, xi=cases.XI)
    assert abs(out.mass_error) < 1e-12
    assert out.volume_clipped_m3 == 0.0
    assert not out.touched_a_side


@pytest.mark.parametrize("lean", [0.3, 1.0])
def test_flow_in_a_v_that_is_the_same_all_along(lean: float) -> None:
    found = cases.uniform(lean, 30.0, 5.0)
    assert found["discharge_over_exact"] == pytest.approx(1.0, abs=0.01)


def test_dam_break_in_a_dry_v() -> None:
    found = cases.dam_break(0.3, 15.0, 5.0)
    assert found["upstream_wave_over_exact"] == pytest.approx(1.0, abs=0.03)
    assert found["place_of_10_percent_depth_over_exact"] == pytest.approx(1.0, abs=0.03)


def test_the_order_in_a_bowl() -> None:
    coarse, fine = cases.bowl(40), cases.bowl(80)
    assert math.log2(coarse["l1_error"] / fine["l1_error"]) > 1.5


def test_a_mesh_that_winds_under_a_straight_valley() -> None:
    assert cases.winding_mesh()["ratio"] == pytest.approx(1.0, abs=0.01)


def test_nothing_in_serac_uses_it() -> None:
    uses = [
        path.name
        for path in (ROOT / "src" / "serac").rglob("*.py")
        if path.name != "valley_mesh.py"
        and re.search(r"import.*\bvalley_mesh(_cases)?\b", path.read_text())
    ]
    assert uses == ["valley_mesh_cases.py"]


def test_a_valley_that_comes_back_on_itself_is_refused() -> None:
    """Two bends the same way, half a turn together, on a mesh wider than their distance."""
    line = cases.Line(
        ((500.0, 0.0), (75.0 * math.pi, 0.5 * math.pi), (200.0, 0.0),
         (75.0 * math.pi, 0.5 * math.pi), (500.0, 0.0))
    )  # fmt: skip
    s = np.linspace(0.0, line.length, 60)
    points = line.points(s)
    assert vm.strips(points, [20.0, 40.0], [20.0, 40.0]).polygons
    wide = [20.0, 40.0, 400.0]
    with pytest.raises(ValueError, match="comes back on itself"):
        vm.strips(points, wide, wide)


def test_turning_the_map_hardly_moves_an_arrival() -> None:
    """It should move none. The scheme limits the slopes of the speed in the map's directions, so a
    little is left (`VALLEY_MESH.md`, section 10b); this holds how little."""
    valley = cases.VALLEYS["R50"]
    mesh = valley.mesh(60.0, 20.0)
    place, away, which = valley.look(mesh.x, mesh.y)[1:]

    def arrival(degrees: float) -> float:
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        turn = np.array([[c, s], [-s, c]])
        normal = mesh.normal.copy()
        normal[:, :2] = normal[:, :2] @ turn
        out = vm.run(
            dataclasses.replace(mesh, normal=normal, spin=mesh.spin @ turn),
            mesh.mean(valley.released),
            t_end=200.0,
            mu=cases.MU,
            xi=cases.XI,
        )
        found = cases.arrivals(valley, place, away, which, out.arrival_s[0.02], 60.0)[-1]
        assert found is not None
        return found

    assert arrival(31.0) == pytest.approx(arrival(0.0), rel=0.01)


def test_every_table_of_the_page_is_the_record(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "scripts"))
    report = importlib.import_module("runout_valley_mesh_report")

    page = report.PAGE.read_text()
    assert report.filled(page, report.load()) == page
