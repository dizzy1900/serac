"""The parts of `scripts/long_flood_run.py` and `long_flood_tables.py` that can be wrong without
anybody seeing it: how much water the inflows hold, where a place lies, the sign and the scale of a
discharge, when water counts as arrived, and the clock of the gauges.

The measurements are real (`data/fixtures/long_flood/`, public domain). The flat grounds built here
are made up and describe no real place.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
from scipy import ndimage


def _script(repo_root: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def run(repo_root: Path) -> ModuleType:
    return _script(repo_root, "long_flood_run")


@pytest.fixture(scope="module")
def tables(repo_root: Path) -> ModuleType:
    return _script(repo_root, "long_flood_tables")


@pytest.mark.parametrize(
    ("name", "peak_h", "peak"),
    [("middle", 1.05, 2.3e6), ("early", 0.55, 2.3e6), ("record", 1.967, 1.78e6)],
)
def test_every_inflow_holds_the_reservoir(
    run: ModuleType, name: str, peak_h: float, peak: float
) -> None:
    graph = run.flood(name)
    assert graph.volume_m3 == pytest.approx(240_000 * 1233.4818, rel=1e-9)
    top = int(np.argmax(graph.discharge_m3_s))
    assert graph.times_s[top] / 3600.0 == pytest.approx(peak_h, abs=0.01)
    assert graph.discharge_m3_s[top] / 0.3048**3 == pytest.approx(peak, rel=0.01)
    assert graph.times_s[0] == 0.0
    assert graph.times_s[-1] <= 8.05 * 3600.0 + 1.0
    assert min(graph.discharge_m3_s) >= 0.0


def test_friction_is_mannings_at_the_depth_named(run: ModuleType) -> None:
    assert {name: run.xi_of(name) for name in run.XI} == {
        "middle": 1177.0,
        "rough": 518.0,
        "smooth": 2019.0,
    }


def test_the_coarse_ground_is_the_mean_of_the_fine(run: ModuleType) -> None:
    fine, coarse = run.ground(60, False), run.ground(120, False)
    r, c = (int(v[1000]) for v in np.nonzero(coarse.mask))
    block = fine.raw[2 * r : 2 * r + 2, 2 * c : 2 * c + 2]
    assert coarse.raw[r, c] == pytest.approx(block.mean())
    assert coarse.outflow.any()
    with pytest.raises(ValueError, match="multiples"):
        run.ground(90, False)


def test_every_place_has_cells_and_they_go_downhill(run: ModuleType) -> None:
    for cell in (120, 60):
        land = run.ground(cell, False)
        lowest = [float(land.raw[land.patch(p)].min()) for p in run.PLACES.values()]
        assert lowest == sorted(lowest, reverse=True)


def test_no_water_can_pass_beside_a_line(run: ModuleType) -> None:
    """Without the cells of a line, the dam and the outlet are in different parts of the corridor.

    The first lines at the canyon and near Shelley were too short: 202 million m3 crossed the one
    near Shelley while 208 million left by the outlet below it. An independent check found it."""
    for cell in (120, 60):
        land = run.ground(cell, False)
        for name, (kind, at, low, high) in run.Gauges(land, np.zeros_like(land.bed)).lines.items():
            left = land.mask.copy()
            left[(at, slice(low, high)) if kind == "row" else (slice(low, high), at)] = False
            parts, _ = ndimage.label(left)
            above = set(parts[land.near(*run.DAM, 100.0)]) - {0}
            assert above, name
            assert above.isdisjoint(set(parts[land.outflow]) - {0}), (cell, name)


def _flat(run: ModuleType, n: int = 20) -> object:
    bed = np.zeros((n, n))
    mask = np.ones((n, n), dtype=bool)
    return run.Ground(bed, bed, mask, np.zeros_like(mask), 100.0, 0.0, n * 100.0)


def test_a_discharge_is_summed_over_the_line_and_only_inside_the_window(
    run: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run, "PLACES", {"p": ("disc", 1050.0, 950.0, 10.0)})
    monkeypatch.setattr(
        run, "LINES", {"r": ("row", 950.0, 200.0, 800.0), "c": ("column", 950.0, 200.0, 800.0)}
    )
    gauges = run.Gauges(_flat(run), np.zeros((20, 20)))
    whole = (slice(0, 20), slice(0, 20))
    flow = np.full((20, 20), -2.0)
    assert gauges.discharge("r", whole, flow * 0.0, flow) == pytest.approx(2.0 * 600.0)
    assert gauges.discharge("c", whole, flow, flow * 0.0) == pytest.approx(2.0 * 600.0)
    part = (slice(8, 14), slice(5, 20))
    small = np.full((6, 15), 1.0)
    assert gauges.discharge("r", part, small, small) == pytest.approx(300.0)  # columns 5, 6, 7
    assert gauges.discharge("r", (slice(0, 5), slice(0, 20)), small, small) == 0.0


def test_arrival_is_a_rise_over_what_lay_there(
    run: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run, "PLACES", {"p": ("disc", 1050.0, 950.0, 10.0)})
    monkeypatch.setattr(run, "LINES", {"r": ("row", 950.0, 200.0, 800.0)})
    gauges = run.Gauges(_flat(run), np.full((20, 20), 1.0))
    window = (slice(0, 20), slice(0, 20))
    still = np.zeros((20, 20))
    for t, depth in ((0.0, 1.0), (3600.0, 1.05), (7200.0, 1.2), (10800.0, 1.1), (14400.0, 1.7)):
        gauges.watch(t, window, np.full((20, 20), depth), still, still)
    place = gauges.record()["p"]
    assert place["by_0.1m"]["first_h"] == 2.0
    assert place["by_0.5m"]["first_h"] == 4.0
    assert place["highest_rise_m"] == 0.7


def test_the_clock_and_the_gauges(tables: ModuleType) -> None:
    data = tables.measured()
    when = tables.arrivals(data)
    assert when["canyon"] == pytest.approx(8 / 60)
    assert when["shelley"] == pytest.approx(14.05)
    assert when["blackfoot"] == pytest.approx(22.05)
    assert list(when.values()) == sorted(when.values())
    assert set(when) == set(tables.ALLOWED_H)
    # table 3: 8.62 ft at midnight; 0.1 m more is 8.948 ft, between 8.84 at 1:30 and 9.10 at 2:15
    assert tables.gauge_rise(data, "shelley", 0.1) == pytest.approx(
        13.55 + 0.75 * 0.108 / 0.26, abs=0.01
    )
    for rows in data["gauges"].values():
        assert [r[0] for r in rows] == sorted(r[0] for r in rows)


def test_an_error_keeps_its_sign_and_an_absence_is_shown(tables: ModuleType) -> None:
    assert tables.error(12.0, 10.0) == "+2.00 h, +20 %"
    assert tables.error(8.0, 10.0, 0.5) == "*-2.00 h, -20 %*"
    assert tables.error(10.4, 10.0, 0.5) == "+0.40 h, +4 %"
    assert tables.error(None, 10.0, 0.5) == "*not reached*"


def test_the_copy_of_the_reservoir_table_adds_up(repo_root: Path) -> None:
    path = repo_root / "data" / "fixtures" / "long_flood" / "teton_1976.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    out = [row[2] for row in data["reservoir"]["stages"]]
    assert sum(out) == 241_100
    assert out[1] == 131_000


def test_the_pages_are_what_the_records_give(tables: ModuleType) -> None:
    if not (tables.OUT.parent / "LONG_FLOOD_TABLES.md").exists():
        pytest.skip("no page yet")
    assert tables.main(["--check"]) == 0
