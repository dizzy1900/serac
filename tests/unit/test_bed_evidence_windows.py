"""`scripts/bed_evidence_windows.py`: from a fetched window to a verdict, on invented ground.

Every height is made up here or in `scripts/bed_evidence_trial.py` (`provenance: synthetic`). The
only real values are the geoid's, which are checked against another program's.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

EPSG = 32645


def load(repo_root: Path, name: str) -> ModuleType:
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


@pytest.fixture(scope="module")
def trial(repo_root: Path) -> ModuleType:
    return load(repo_root, "bed_evidence_trial")


@pytest.fixture(scope="module")
def lib(trial: ModuleType) -> Any:
    return trial.lib


@pytest.fixture(scope="module")
def geoid(lib: Any, repo_root: Path) -> Any:
    return lib.Geoid(repo_root / lib.GEOID_FILES[1])


# --- one reference --------------------------------------------------------------------------------


def test_the_geoid_agrees_with_another_program(geoid: Any) -> None:
    """EGM2008 at two places as GeographicLib's GeoidEval gives it (asked on 1 January 2027)."""
    found = geoid.height([27.75, 28.0], [85.25, 85.0])
    assert found == pytest.approx([-47.5715, -45.0061], abs=0.05)


def test_an_ellipsoid_height_becomes_larger_above_the_geoid(lib: Any) -> None:
    """By hand: 1,000 m above the ellipsoid, geoid 47.5 m below it: 1,047.5 m above the geoid."""
    h, n08, n96 = np.array([1000.0]), np.array([-47.5]), np.array([-49.4])
    assert lib.to_egm2008(h, "ellipsoid", n08)[0] == 1047.5
    assert lib.to_egm2008(h, "egm2008", n08)[0] == 1000.0
    # The EGM96 geoid lies 1.9 m lower, so the same point stands 1.9 m less above EGM2008.
    assert lib.to_egm2008(h, "egm96", n08, n96)[0] == pytest.approx(998.1)
    with pytest.raises(ValueError, match="no conversion"):
        lib.to_egm2008(h, "sea level", n08)
    with pytest.raises(ValueError, match="no conversion"):
        lib.to_egm2008(h, "egm96", n08)


def test_a_geoid_height_of_the_wrong_sign_stops_the_run(lib: Any, tmp_path: Path) -> None:
    path = tmp_path / "upside_down.tif"
    with rasterio.open(
        path, "w", driver="GTiff", height=30, width=30, count=1, dtype="float32",
        crs="EPSG:4326", transform=from_origin(84.0, 29.0, 0.1, 0.1),
    ) as dst:  # fmt: skip
        dst.write(np.full((30, 30), 47.5, dtype=np.float32), 1)
    with pytest.raises(SystemExit, match="mixed up"):
        lib.Geoid(path).height([28.0], [85.0])


def put(path: Path, z: np.ndarray, *, crs: str, at: Any, nodata: float | None = -9999.0) -> Path:
    with rasterio.open(
        path, "w", driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float32",
        crs=crs, transform=at, nodata=nodata,
    ) as dst:  # fmt: skip
        dst.write(z.astype(np.float32), 1)
    return path


STRIP = "HMA_DEM8m_AT_20151103_0506_A_B_km005.0.tif"
MOSAIC = "HMA_DEM8m_MOS_20170716_tile-675_km005.0.tif"


def test_a_window_is_read_into_one_frame(lib: Any, geoid: Any, tmp_path: Path) -> None:
    z = np.full((4, 5), 1000.0)
    z[0, 0], z[0, 1], z[0, 2], z[0, 3] = -9999.0, 0.0, 9500.0, np.nan
    at = from_origin(340_000.0, 3_100_000.0, 8.0, 8.0)
    w = lib.read_window(put(tmp_path / STRIP, z, crs="EPSG:32645", at=at), geoid, epsg=EPSG)
    assert (w.day, w.km_from, w.unit) == ("2015-11-03", 5.0, "HMA_DEM8m_AT_20151103_0506_A_B")
    assert np.isnan(w.z[0, :4]).all() and np.isfinite(w.z[1:]).all()
    assert (w.x[0, 0], w.y[0, 0]) == pytest.approx((340_004.0, 3_099_996.0), abs=1e-3)
    assert (w.x[3, 4], w.y[3, 4]) == pytest.approx((340_036.0, 3_099_972.0), abs=1e-3)
    # GeographicLib gives the geoid at this place as -38.1688 m (asked on 1 January 2027).
    assert w.z[2, 2] == pytest.approx(1038.17, abs=0.1)


def test_a_mosaic_in_its_own_projection_lands_in_the_same_place(
    lib: Any, geoid: Any, tmp_path: Path
) -> None:
    from pyproj import Transformer

    crs = lib.rules.MOSAIC_CRS
    x, y = Transformer.from_crs(EPSG, crs, always_xy=True).transform(340_004.0, 3_099_996.0)
    at = from_origin(x - 4.0, y + 4.0, 8.0, 8.0)
    path = put(tmp_path / MOSAIC, np.full((3, 3), 1000.0), crs=crs, at=at)
    w = lib.read_window(path, geoid, epsg=EPSG)
    assert w.day is None
    assert (w.x[0, 0], w.y[0, 0]) == pytest.approx((340_004.0, 3_099_996.0), abs=0.01)


@pytest.mark.parametrize(
    ("name", "crs", "cell"),
    [
        ("HMA_DEM8m_AT_20260827_0506_A_B_km005.0.tif", "EPSG:32645", 8.0),
        ("something_km005.0.tif", "EPSG:32645", 8.0),
        ("HMA_DEM8m_AT_20151103_0506_A_B.tif", "EPSG:32645", 8.0),
        (STRIP, "EPSG:32645", 30.0),
    ],
)
def test_windows_that_are_refused(
    lib: Any, geoid: Any, tmp_path: Path, name: str, crs: str, cell: float
) -> None:
    at = from_origin(340_000.0, 3_100_000.0, cell, cell)
    path = put(tmp_path / name, np.full((3, 3), 1000.0), crs=crs, at=at)
    with pytest.raises(SystemExit):
        lib.read_window(path, geoid, epsg=EPSG)


# --- the tie --------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def valley(trial: ModuleType) -> Any:
    return trial.Valley(trial.cases()[0], 5)


def strip_window(lib: Any, valley: Any, z: np.ndarray, day: str = "2015-11-03") -> Any:
    return lib.Window("made up", day, 0.0, 5.0, z, *valley.fine, 8.0)


def test_the_tie_finds_the_shift_on_open_ground_only(lib: Any, valley: Any) -> None:
    ground, _ = valley.reference()
    z = valley.ground8 + 4.0
    z[np.abs(valley.n8) < 300.0] -= 90.0  # the gorge must have no say
    got = lib.tie_unit([strip_window(lib, valley, z)], ground)
    assert got["tied"] and got["tied_by"] == "radar"
    assert got["shift_m"] == pytest.approx(4.0, abs=0.3)
    assert got["sideways"]["sideways_m"] < 2.0


@pytest.mark.parametrize(("east", "north"), [(10.0, 0.0), (0.0, -20.0), (-21.0, 21.0)])
def test_a_sideways_shift_is_found_with_its_direction(
    lib: Any, valley: Any, east: float, north: float
) -> None:
    ground, _ = valley.reference()
    x, y = valley.fine
    s, n = valley.frame.inverse(x - east, y - north)
    z = valley.ground(x - east, y - north, s, n) + 2.0
    got = lib.tie_unit([strip_window(lib, valley, z)], ground)
    fit = got["sideways"]
    assert (fit["east_m"], fit["north_m"]) == pytest.approx((east, north), abs=2.0)
    assert got["tied"] == (np.hypot(east, north) < 16.0)


def test_a_unit_that_cannot_be_tied_is_refused(lib: Any, valley: Any) -> None:
    from dataclasses import replace

    ground, _ = valley.reference()
    w = strip_window(lib, valley, valley.ground8)
    patched = replace(ground, flm=np.full(ground.flm.shape, 5))
    assert lib.tie_unit([w], patched)["why"] == "too little open ground: not tied"
    unsure = replace(ground, hem=np.full(ground.hem.shape, 2.5))
    assert not lib.tie_unit([w], unsure)["tied"]
    high = lib.tie_unit([replace(w, z=w.z + 47.0)], ground)
    assert high["stop"] and not high["tied"]
    one_place = replace(ground, flm=np.where(ground.s < 1000.0, ground.flm, 5))
    assert not lib.tie_unit([w], one_place)["tied"]


def test_a_leaning_strip_is_dropped_where_no_open_ground_checks_it(lib: Any, valley: Any) -> None:
    """Found by the second refuting agent: the far piece had no open ground and was believed."""
    from dataclasses import replace

    ground, _ = valley.reference()
    lean = valley.ground8 + 20.0 * np.clip(valley.s8 / 4000.0 - 0.5, 0.0, 1.0)
    near = strip_window(lib, valley, np.where(valley.s8 < 2500.0, lean, np.nan))
    far = strip_window(lib, valley, np.where(valley.s8 > 3800.0, lean, np.nan))
    far = replace(far, km_from=5.0)
    scarce = replace(ground, flm=np.where(
        (ground.s > 2500.0) & (ground.slopes()[2] < 10.0), 5, ground.flm
    ))  # fmt: skip
    got = lib.tie_unit([near, far], scarce)
    assert not got["tied"] or abs(got["left_over_by_5_km"][1]) > lib.SLOPES_AGREE_M


def test_the_laser_ties_where_it_has_thirty_points(lib: Any, valley: Any) -> None:
    from dataclasses import replace

    ground, _ = valley.reference()
    _, _, slope = ground.slopes()
    at = np.flatnonzero((ground.away() & (slope < 8.0)).ravel())[::7][:40]
    x, y = (v.ravel()[at] for v in valley.coarse)
    laser = np.column_stack([x, y, valley.ground30.ravel()[at], np.zeros(at.size)])
    w = strip_window(lib, valley, valley.ground8 + 3.0)
    got = lib.tie_unit([w], replace(ground, laser=laser))
    assert got["tied_by"] == "laser" and got["shift_m"] == pytest.approx(3.0, abs=0.5)
    laser[:, 3] = 5.0  # canopy
    assert lib.tie_unit([w], replace(ground, laser=laser))["laser_points"] == 0


# --- the copy test --------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["nearest", "bilinear", "cubic"])
def test_a_fill_of_just_the_floor_is_found(
    lib: Any, trial: ModuleType, valley: Any, how: str
) -> None:
    _, rasters = valley.reference()
    belt, fill = np.abs(valley.n8) < 90.0, np.abs(valley.n8) < 12.0
    honest = valley.strip(0, rasters, up=2.0)
    z = np.where(fill, rasters["srtm"].at(*valley.fine, how, epsg=EPSG) + 5.0, honest)
    args = (valley.s8, valley.n8, rasters, [(0.0, 0.0)])
    found, note = lib.copied_cells(strip_window(lib, valley, z), *args, epsg=EPSG)
    assert found[fill & belt].mean() > 0.95 and note["srtm"] > 0
    clean, _ = lib.copied_cells(strip_window(lib, valley, honest), *args, epsg=EPSG)
    assert clean[belt].mean() < 0.03


@pytest.mark.parametrize(("east", "north"), [(4.0, -3.0), (-9.0, 8.0)])
def test_a_cubic_fill_laid_off_its_place_is_found(
    lib: Any, valley: Any, east: float, north: float
) -> None:
    _, rasters = valley.reference()
    belt, fill = np.abs(valley.n8) < 90.0, np.abs(valley.n8) < 12.0
    honest = valley.strip(0, rasters, up=0.0)
    x, y = valley.fine
    z = np.where(fill, rasters["glo30"].at(x + east, y + north, "cubic", epsg=EPSG), honest)
    w = strip_window(lib, valley, z)
    found, _ = lib.copied_cells(w, valley.s8, valley.n8, rasters, [(0.0, 0.0)], epsg=EPSG)
    assert found[fill & belt].mean() > 0.8


def test_a_smooth_fill_is_found_without_its_source(lib: Any, valley: Any) -> None:
    """ASTER GDEM is not held. A gap drawn out of its 30 m cells still has straight pieces."""
    _, rasters = valley.reference()
    belt, fill = np.abs(valley.n8) < 90.0, np.abs(valley.n8) < 20.0
    honest = valley.strip(0, rasters, up=0.0)
    z = np.where(fill, rasters["srtm"].at(*valley.fine, "bilinear", epsg=EPSG), honest)
    w = strip_window(lib, valley, z)
    found, note = lib.copied_cells(w, valley.s8, valley.n8, {}, [], epsg=EPSG)
    assert found[fill & belt].mean() > 0.8 and note["drawn_out_of_coarser_cells"] > 0


def test_the_straight_test_says_when_it_cannot_tell(lib: Any, valley: Any) -> None:
    w = strip_window(lib, valley, 1000.0 + 0.3 * (valley.fine[0] - valley.fine[0].min()))
    found, note = lib.copied_cells(w, valley.s8, valley.n8, {}, [], epsg=EPSG)
    assert not found.any() and "cannot tell" in note["straight_test"]


def test_resampling_by_hand(lib: Any) -> None:
    r = lib.Raster(np.array([[0.0, 30.0], [60.0, 90.0]]), 0.0, 60.0, 30.0, 30.0, EPSG)
    x, y = np.array([15.0, 30.0]), np.array([45.0, 30.0])
    assert r.at(x, y, "bilinear", epsg=EPSG).tolist() == [0.0, 45.0]
    assert r.at(np.array([29.0]), np.array([31.0]), "nearest", epsg=EPSG).tolist() == [0.0]
    assert np.isnan(r.at(np.array([1.0]), np.array([59.0]), "bilinear", epsg=EPSG)).all()


@pytest.mark.parametrize("how", ["lanczos", "spline", "b-spline"])
def test_a_fill_by_other_ways_of_resampling_is_found(lib: Any, valley: Any, how: str) -> None:
    _, rasters = valley.reference()
    belt, fill = np.abs(valley.n8) < 90.0, np.abs(valley.n8) < 16.0
    honest = valley.strip(0, rasters, up=0.0)
    drawn = rasters["glo30"].at(*valley.fine, how, epsg=EPSG)
    w = strip_window(lib, valley, np.where(fill, drawn, honest))
    found, _ = lib.copied_cells(w, valley.s8, valley.n8, rasters, [(0.0, 0.0)], epsg=EPSG)
    inside = np.isfinite(drawn) & fill & belt
    assert found[inside].mean() > 0.9


def test_lanczos_against_gdal(lib: Any) -> None:
    from rasterio.warp import Resampling, reproject

    rng = np.random.default_rng(4)
    z = rng.normal(1000.0, 30.0, (40, 40))
    out = np.zeros((60, 60))
    at = {"src_transform": from_origin(0.0, 1200.0, 30.0, 30.0), "src_crs": f"EPSG:{EPSG}",
          "dst_transform": from_origin(300.0, 900.0, 8.0, 8.0),
          "dst_crs": f"EPSG:{EPSG}"}  # fmt: skip
    x, y = np.meshgrid(304.0 + 8.0 * np.arange(60), 896.0 - 8.0 * np.arange(60))
    raster = lib.Raster(z, 0.0, 1200.0, 30.0, 30.0, EPSG)
    for how, gdal in (
        ("lanczos", Resampling.lanczos),
        ("b-spline", Resampling.cubic_spline),
        ("cubic", Resampling.cubic),
    ):
        reproject(z, out, resampling=gdal, **at)
        assert np.abs(raster.at(x, y, how, epsg=EPSG) - out).max() < 0.05, how


# --- works ----------------------------------------------------------------------------------------


def test_works_flag_the_river_near_them(lib: Any) -> None:
    works = lib.flag_works(
        [("dam", "dam", 3000.0, -400.0), ("b", "bridge", 90.0, 5.0), ("far", "bridge", 600.0, 400)],
        100,
        60.0,
    )
    assert np.flatnonzero(works.dam).tolist() == list(range(33, 55))
    assert np.flatnonzero(works.bridge).tolist() == [0, 1, 2]
    assert works.names[40] == ["dam"]


def test_the_committed_map_is_from_before_the_event(lib: Any, repo_root: Path) -> None:
    held = json.loads((repo_root / lib.WORKS_FILE).read_text())
    assert held["as_of"] < lib.EVENT_DAY
    assert all(w["last_edit"] < lib.EVENT_DAY for w in held["works"])
    assert sum(w["kind"] == "bridge" for w in held["works"]) > 50
    allowed = {"osm", "kind", "chainage_m", "offset_m", "last_edit", "tags"}
    assert all(set(w) == allowed for w in held["works"])  # no mapper's name


def test_a_later_edit_is_refused(repo_root: Path) -> None:
    works = load(repo_root, "bed_evidence_works")
    with pytest.raises(SystemExit, match="edits from"):
        works.reduce({"elements": [{"id": 1, "timestamp": "2026-08-27T00:00:00Z"}]}, None, None)


def row(b: int, fine: float) -> dict[str, Any]:
    return {"bin": b, "km": 0.0, "fine": fine, "coarse": fine + 4.0, "seen": True}


def test_a_rise_at_a_mapped_work_is_not_a_real_barrier(lib: Any) -> None:
    fall = [1000.0 - 3.0 * b for b in range(10)]
    wall = [z + (30.0 if 4 <= b <= 5 else 0.0) for b, z in enumerate(fall)]
    units = [
        lib.Unit(d, d, {"tied": True}, [row(b, z) for b, z in enumerate(wall)])
        for d in ("2014-10-15", "2015-11-03")
    ]
    place = {"km_from": 0.0, "km_to": 0.6}
    none = lib.flag_works([], 20, 60.0)
    assert lib.judge_barrier(units, place, none)["verdict"] == "real"
    bridge = lib.flag_works([("b", "bridge", 300.0, 0.0)], 20, 60.0)
    assert lib.judge_barrier(units, place, bridge)["verdict"] == "unknown"
    dam = lib.flag_works([("d", "dam", 300.0, 0.0)], 20, 60.0)
    assert lib.judge_barrier(units, place, dam)["verdict"] == "unknown"
    through = [
        lib.Unit(u.name, u.day, u.tie, [row(b, z) for b, z in enumerate(fall)]) for u in units
    ]
    assert lib.judge_barrier(through, place, bridge)["verdict"] == "false"
    assert lib.judge_barrier(through, place, dam)["verdict"] == "unknown"


def test_grids_that_differ_give_no_verdict(lib: Any) -> None:
    fall = [1000.0 - 3.0 * b for b in range(20)]
    units = [
        lib.Unit(d, d, {"tied": True}, [row(b, z) for b, z in enumerate(fall)])
        for d in ("2014-10-15", "2015-11-03")
    ]
    true = np.asarray(fall)
    floors = {"x_60": true, "x_30": true + 40.0}
    found = lib.judge_bed(
        units, floors, "x", {"km_from": 0.3, "km_to": 0.9}, lib.flag_works([], 20, 60.0)
    )
    assert found["verdict"] is None
    assert found["reason"] == "at 60 m: agrees; at 30 m: against: too high"


# --- the whole path -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "true floor",
        "bed 30 m too high",
        "bed 50 m too deep",
        "real wall 45 m high, seen",
        "gap filled from GLO-30, bilinear, 24 m wide",
        "shifted sideways 20 m",
        "avalanche snow, winter days and May",
        "lake behind a real dam",
        "covered 124 m, mapped as a bridge",
    ],
)
def test_no_wrong_verdict_from_file_to_finding(
    trial: ModuleType, repo_root: Path, name: str
) -> None:
    number = [c.name for c in trial.cases()].index(name)
    found = trial.one((number, 1), repo_root)
    assert found["says"] not in trial.WRONG[found["truth"]]
    if name in (
        "true floor",
        "bed 30 m too high",
        "bed 50 m too deep",
        "real wall 45 m high, seen",
    ):
        assert found["says"] == trial.RIGHT[found["truth"]]


def test_the_trial_on_record_says_it_is_invented(trial: ModuleType, repo_root: Path) -> None:
    held = json.loads((repo_root / trial.OUT).read_text())
    assert held["provenance"] == "synthetic"
    assert [c["case"] for c in held["cases"]] == [c.name for c in trial.cases()]


def test_heights_says_what_to_run_first(lib: Any, tmp_path: Path, repo_root: Path) -> None:
    import argparse

    args = argparse.Namespace(repo=repo_root, work=None, dem=None)
    with pytest.raises(SystemExit, match="--dem and --work"):
        lib.run(args, [Path("x_km000.0.tif")], [], [])
    args = argparse.Namespace(repo=repo_root, work=tmp_path, dem=tmp_path)
    with pytest.raises(SystemExit, match="First run"):
        lib.run(args, [Path("x_km000.0.tif")], [], [])
