"""`scripts/runout_bed_l11.py`: its ponds add up to what `bed_check.measure` says, and what is
committed was measured with the definition in the tree.

The terrain here is **synthetic**: a flat floor with pits, built in memory. The real corridor is
measured by the script, because its elevation model is not committed.
"""

from __future__ import annotations

import csv
import dataclasses
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.models.runout.bed import BEDS, FLM_ASTER, FLM_SRTM30, FLM_TANDEMX, NativeLayers
from serac.models.runout.bed_choice import BED_SHA256, IN_FORCE
from serac.models.runout.terrain import CorridorTerrain

RES = 60.0


@pytest.fixture(scope="module")
def l11() -> ModuleType:
    """`scripts/` is not a package, so the script is loaded from its file."""
    path = Path(__file__).parents[3] / "scripts" / "runout_bed_l11.py"
    spec = importlib.util.spec_from_file_location("runout_bed_l11_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def check(l11: ModuleType) -> ModuleType:
    module: ModuleType = l11.bed_check(Path(__file__).parents[3])
    return module


def filled_ground(pits: dict[tuple[slice, slice], float]) -> CorridorTerrain:
    """Ground at 100 m with `pits` of a given depth, all filled. The river is the middle column."""
    rows, cols = 12, 15
    raw = np.full((rows, cols), 100.0, dtype=np.float32)
    for where, depth in pits.items():
        raw[where] -= depth
    mask = np.zeros(raw.shape, dtype=bool)
    mask[1:-1, 1:-1] = True
    chainage, offset = np.meshgrid(
        np.arange(rows) * RES, (np.arange(cols) - cols // 2) * RES, indexing="ij"
    )
    out = np.zeros(raw.shape, dtype=bool)
    out[-2, cols // 2] = True
    return CorridorTerrain(
        grid=GridSpec(
            aoi_id="synthetic",
            epsg=32645,
            resolution_m=RES,
            x_min=0.0,
            y_min=0.0,
            x_max=cols * RES,
            y_max=rows * RES,
            width=cols,
            height=rows,
        ),
        elevation_raw=raw,
        elevation=np.full(raw.shape, 100.0, dtype=np.float32),
        domain_mask=mask,
        outflow_mask=out,
        erodible_depth=np.zeros_like(raw),
        chainage_m=chainage.astype(np.float32),
        offset_m=offset.astype(np.float32),
        frame_valid=mask,
        fill_cells=0,
        fill_volume_m3=0.0,
        unreachable_cells=0,
        dem_sha256="synthetic",
        dem_path="synthetic",
    )


RIVER_PIT = (slice(4, 6), slice(7, 8))
EDGE_PIT = (slice(8, 10), slice(1, 3))
CORNER_OF_THE_EDGE_PIT = (slice(7, 8), slice(3, 4))
FAR_PIT = (slice(4, 5), slice(10, 11))


def test_the_ponds_have_the_depth_and_volume_they_were_dug_with(
    l11: ModuleType, check: ModuleType
) -> None:
    terrain = filled_ground(
        {RIVER_PIT: 12.0, EDGE_PIT: 40.0, CORNER_OF_THE_EDGE_PIT: 5.0, FAR_PIT: 30.0}
    )
    out = l11.measure_bed(terrain, (), check)
    assert out["edge_fill_volume_m3"] == pytest.approx((4 * 40.0 + 5.0) * RES**2)
    assert out["river_fill_max_m"] == 12.0
    assert not out["edge_limit_met"] and not out["river_limit_met"]
    river, edge = sorted(out["ponds_over_a_limit"], key=lambda p: p["from_m"])
    assert river["breaks"] == ["river"] and river["volume_m3"] == pytest.approx(24.0 * RES**2)
    assert (river["from_m"], river["to_m"], river["offset_m"]) == (240, 300, 0)
    assert edge["breaks"] == ["edge"] and edge["deepest_fill_m"] == 40.0


def test_a_pit_far_from_the_river_and_the_edge_breaks_no_limit(
    l11: ModuleType, check: ModuleType
) -> None:
    out = l11.measure_bed(filled_ground({FAR_PIT: 90.0}), (), check)
    assert out["edge_limit_met"] and out["river_limit_met"]
    assert out["ponds_over_a_limit"] == []
    assert out["fill_volume_m3"] == pytest.approx(90.0 * RES**2)


def test_the_ponds_agree_with_the_plans_measure_on_rough_ground(
    l11: ModuleType, check: ModuleType
) -> None:
    """Both count the same thing on ground with many ponds that touch across corners."""
    terrain = filled_ground({})
    for seed in range(20):
        rough = np.random.default_rng(seed).uniform(70.0, 100.0, terrain.elevation.shape)
        rough[np.random.default_rng(seed + 100).random(rough.shape) < 0.6] = 100.0
        ground = dataclasses.replace(terrain, elevation_raw=rough.astype(np.float32))
        m = check.measure(ground)
        out = l11.measure_bed(ground, (), check)  # raises if its own count differs
        assert out["edge_fill_volume_m3"] == m.edge_fill_volume_m3
        assert out["river_fill_max_m"] == m.river_fill_max_m


def test_a_disagreement_stops_the_script(
    l11: ModuleType, check: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    terrain = filled_ground({RIVER_PIT: 12.0})
    wrong = dataclasses.replace(check.measure(terrain), river_fill_max_m=11.0)
    monkeypatch.setattr(check, "measure", lambda _terrain, _corridor=None: wrong)
    with pytest.raises(AssertionError, match=r"bed_check\.measure gives"):
        l11.measure_bed(terrain, (), check)


def test_another_definition_is_refused(l11: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / l11.BED_CHECK_PATH
    path.parent.mkdir(parents=True)
    path.write_text("RIVER_FILL_MAX_M = 100.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not to the definition measured against"):
        l11.bed_check(tmp_path)


def test_structures_are_looked_for_along_the_river(l11: ModuleType) -> None:
    from serac.models.runout.bed import Structure

    works = tuple(Structure(str(s), "", "dam", s, 0.0) for s in (3900.0, 4100.0, 5500.0, 7100.0))
    near = l11.nearest_structures(works, 5000.0, 6000.0)
    assert [(s["chainage_m"], s["metres_from_pond_along_river"]) for s in near] == [
        (4100, 900),
        (5500, 0),
    ]


def test_an_aster_patch_is_supported_only_where_srtm_is_not_lower(l11: ModuleType) -> None:
    glo = np.full((3, 40), 1000.0)
    srtm = glo + 5.0  # a datum offset, measured in the genuine cells and removed
    srtm[1, 10:20] -= 10.0  # lower, but within the error
    srtm[1, 20:30] -= 20.0  # lower by more
    flm = np.full(glo.shape, FLM_TANDEMX, dtype=np.uint8)
    flm[1, 5:30] = FLM_ASTER
    flm[1, 5:10] = FLM_SRTM30  # says nothing about itself
    layers = NativeLayers(30.0, glo, flm=flm, aw3d=glo)
    chainage = np.tile((np.arange(40) + 0.5) * 30.0, (3, 1))
    extra = {"s": chainage, "n": np.zeros(glo.shape), "mask": glo > 0, "srtm": srtm}
    supported = l11.srtm_supports(layers, extra)
    expected = np.zeros(glo.shape, dtype=bool)
    expected[1, 10:20] = True
    np.testing.assert_array_equal(supported, expected)


# --- what is committed ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed() -> dict[str, Any]:
    path = Path(__file__).parents[3] / "reports" / "runout_bed" / "l11.json"
    doc: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return doc


def test_the_limits_are_those_of_the_plan(l11: ModuleType, committed: dict[str, Any]) -> None:
    definition = committed["definition"]
    assert definition["edge_fill_max_m3"] == 5.0e5
    assert definition["river_fill_max_m"] == 10.0
    assert definition["river_half_width_m"] == 90.0
    assert definition["sha256"] == l11.BED_CHECK_SHA256
    assert set(committed["beds"]) == set(l11.BEDS)


@pytest.mark.parametrize(("grid", "edge", "river"), [("60m", 85.6, 67.3), ("30m", 76.3, 78.5)])
def test_todays_bed_measures_as_the_plan_recorded_it(
    committed: dict[str, Any], grid: str, edge: float, river: float
) -> None:
    today = committed["beds"]["today"][grid]
    assert today["edge_fill_volume_m3"] / 1e6 == pytest.approx(edge, abs=0.05)
    assert today["river_fill_max_m"] == pytest.approx(river, abs=0.05)


def test_the_committed_outcomes_follow_from_the_committed_numbers(
    l11: ModuleType, committed: dict[str, Any]
) -> None:
    for grids in committed["beds"].values():
        for result in grids.values():
            assert result["edge_limit_met"] == (result["edge_fill_volume_m3"] <= 5.0e5)
            assert result["river_limit_met"] == (result["river_fill_max_m"] <= 10.0)
            broken = {b for p in result["ponds_over_a_limit"] for b in p["breaks"]}
            assert ("river" in broken) == (not result["river_limit_met"])
            assert ("edge" in broken) == (not result["edge_limit_met"])
            both = result["edge_limit_met"] and result["river_limit_met"]
            assert result["meets_l11"] == (both and not result["refused_because"])


def test_what_rests_on_aw3d30_carries_the_credit(
    l11: ModuleType, committed: dict[str, Any]
) -> None:
    from_it = {b for b, s in BEDS.items() if s.substitute_sources}
    assert from_it <= set(l11.FROM_AW3D30)
    assert "original data provided by JAXA" in committed["credit"]
    assert all(bed in committed["credit"] for bed in l11.FROM_AW3D30)


def test_no_profile_of_another_source_is_committed(committed: dict[str, Any]) -> None:
    for reaches in committed["lower_of_two_reaches_lowered_over_the_error"].values():
        assert reaches
        assert all("withheld" not in r and not [k for k in r if "lowering" in k] for r in reaches)
    for ponds in committed["glo_breach_ponds"].values():
        assert all("withheld" not in p and "aw3d30" not in json.dumps(p) for p in ponds)
    path = Path(__file__).parents[3] / "reports" / "runout_bed" / "l11_profiles.csv"
    with path.open(newline="") as handle:
        columns = next(csv.reader(handle))
    assert not [c for c in columns if "aw3d" in c or "srtm" in c]


def test_the_hash_of_the_bed_in_force_is_the_one_measured(
    committed: dict[str, Any],
) -> None:
    beds = committed["beds"]
    assert beds[IN_FORCE]["60m"]["bed_sha256"] == BED_SHA256
    assert len({g["bed_sha256"] for grids in beds.values() for g in grids.values()}) == 20
