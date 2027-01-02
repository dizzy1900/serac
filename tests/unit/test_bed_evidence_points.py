"""`scripts/bed_evidence_points.py`: GEDI, original ICESat-2 photons and a ground scan.

Every height and every file here is made up in the test (`provenance: synthetic`). No real file of
any of the three has been read.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import h5py
import numpy as np
import pytest
from pyproj import Transformer

EPSG = 32645
TO_LONLAT = Transformer.from_crs(EPSG, 4326, always_xy=True)
TO_UTM = Transformer.from_crs(4326, EPSG, always_xy=True)


def load(repo_root: Path, name: str) -> ModuleType:
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


@pytest.fixture(scope="module")
def points(repo_root: Path) -> Any:
    return load(repo_root, "bed_evidence_points")


@pytest.fixture(scope="module")
def trial(repo_root: Path) -> Any:
    return load(repo_root, "bed_evidence_trial")


@pytest.fixture(scope="module")
def geoid(points: Any, repo_root: Path) -> Any:
    return points.lib.Geoid.of(repo_root)


def ellipsoid(geoid: Any, x: np.ndarray, y: np.ndarray, z: np.ndarray) -> Any:
    lon, lat = TO_LONLAT.transform(x, y)
    return lon, lat, z + geoid.height(lat, lon)


# --- GEDI -----------------------------------------------------------------------------------------


def gedi_file(
    path: Path, geoid: Any, x: np.ndarray, y: np.ndarray, z: np.ndarray, **fields: Any
) -> Path:
    lon, lat, h = ellipsoid(geoid, x, y, z)
    full = {"quality_flag": 1, "degrade_flag": 0, "sensitivity": 0.97, "beam": "BEAM0101", **fields}
    with h5py.File(path, "w") as f:
        g = f.create_group(full.pop("beam"))
        g["elev_lowestmode"], g["lat_lowestmode"], g["lon_lowestmode"] = h, lat, lon
        for k, v in full.items():
            g[k] = np.broadcast_to(v, x.shape)
    return path


def on_river(trial: Any, s: list[float], n: list[float]) -> tuple[np.ndarray, np.ndarray]:
    x, y = trial.layout().frame.forward(np.asarray(s), np.asarray(n))
    return np.asarray(x), np.asarray(y)


def test_gedi_shots_are_filtered_as_the_guide_says(
    points: Any, trial: Any, geoid: Any, tmp_path: Path
) -> None:
    frame = trial.layout().frame
    x, y = on_river(trial, [1000.0, 1060.0, 1120.0, 1180.0, 1240.0], [5.0, 5.0, 5.0, 5.0, 300.0])
    z = np.full(5, 1700.0)
    flags = {
        "quality_flag": [1, 0, 1, 1, 1],
        "degrade_flag": [0, 0, 3, 0, 0],
        "sensitivity": [0.97, 0.97, 0.97, 0.91, 0.97],
    }
    name = "GEDI02_A_2021100010203_O1_02_T1_02_003_02_V002.h5"
    shots = points.gedi_shots(
        gedi_file(tmp_path / name, geoid, x, y, z, **flags), geoid, frame, TO_UTM
    )
    assert [round(s["s"]) for s in shots] == [1000]
    assert shots[0]["level_m"] == pytest.approx(1700.0, abs=0.01)
    assert shots[0]["day"] == "2021-04-10"


def test_gedi_beams_with_the_range_fault_are_left_out(
    points: Any, trial: Any, geoid: Any, tmp_path: Path
) -> None:
    x, y = on_river(trial, [1000.0], [0.0])
    frame = trial.layout().frame
    for day, count in (("2019200", 0), ("2020037", 1)):
        path = tmp_path / f"GEDI02_A_{day}010203_O1_02_T1_02_003_02_V002.h5"
        gedi_file(path, geoid, x, y, np.array([1700.0]), beam="BEAM0001")
        assert len(points.gedi_shots(path, geoid, frame, TO_UTM)) == count


def shot(day: str, s: float, level: float) -> dict[str, Any]:
    return {"day": day, "s": s, "level_m": level, "n": 0.0, "beam": "BEAM0101"}


def test_gedi_speaks_only_against_a_bed_that_is_too_high(points: Any) -> None:
    floor = 1000.0 - 1.8 * np.arange(60.0)
    true = [shot(d, s, 1000.0 - 0.03 * s + 3.0) for d in ("a", "b") for s in (900.0, 960.0, 1020.0)]
    says = points.gedi_says
    assert says(true, floor, 0.6, 1.2)["verdict"] is None
    assert says(true, floor + 40.0, 0.6, 1.2)["verdict"] == "against: too high"
    assert says(true, floor - 80.0, 0.6, 1.2)["verdict"] is None  # never "too deep"
    assert says(true[:3], floor + 40.0, 0.6, 1.2)["verdict"] is None  # one day
    low = [*true, shot("a", 900.0, 900.0), shot("b", 960.0, 880.0)]
    assert says(low, floor, 0.6, 1.2)["verdict"] is None  # two false low echoes
    apart = [shot("a", 100.0, 900.0), shot("b", 1000.0, 880.0), shot("c", 2000.0, 850.0)]
    assert says(apart, floor, 0.0, 3.0)["verdict"] is None


def test_gedi_on_a_made_up_gorge_condemns_no_good_bed(points: Any, trial: Any) -> None:
    """Footprints of 25 m placed 10 m wrong on walls of 39 degrees, one echo in twenty too low."""
    bad = missed = 0
    for seed in range(200):
        rng = np.random.default_rng(seed)
        shots = []
        for day in "abcdef":
            start = rng.uniform(0.0, 60.0)
            for k in range(3):
                n = -90.0 + start + 60.0 * k + rng.normal(0.0, 10.3)
                s = 900.0 + rng.uniform(0.0, 300.0)
                # The middle of the lowest echo lies above the lowest ground in the footprint.
                z = 1000.0 - 0.03 * s + 0.8 * max(0.0, abs(n) - 8.0) + rng.normal(0.0, 1.5)
                shots.append(shot(day, s, z - (rng.uniform(5, 60) if rng.random() < 0.05 else 0)))
        floor = 1000.0 - 1.8 * (np.arange(60.0) + 0.5)
        bad += points.gedi_says(shots, floor, 0.9, 1.2)["verdict"] is not None
        missed += points.gedi_says(shots, floor + 40.0, 0.9, 1.2)["verdict"] is None
    assert bad <= 2
    assert missed < 20


# --- photons --------------------------------------------------------------------------------------


def photon_file(
    path: Path, geoid: Any, trial: Any, *, geoid_off: float = 0.0, deep: int = 0
) -> Path:
    """One beam that crosses the made-up river at km 2, ground at 1,500 m with a dip, and noise."""
    rng = np.random.default_rng(3)
    cx, cy = on_river(trial, [2000.0], [0.0])
    t = np.repeat(np.arange(-250.0, 250.0, 0.7), 2)
    x, y = cx[0] + t, np.full(t.size, cy[0]) + 0.1 * t
    h = 1500.0 + 0.8 * np.clip(np.abs(t) - 8.0, 0.0, None) + rng.normal(0.0, 0.2, t.size)
    conf = np.full(t.size, 4)
    quality = np.zeros(t.size, dtype=np.int64)
    sky = rng.uniform(-250.0, 250.0, 300)
    x, y = np.append(x, cx[0] + sky), np.append(y, cy[0] + 0.1 * sky)
    h = np.append(h, rng.uniform(1300.0, 2200.0, 300))
    conf, quality = np.append(conf, np.zeros(300, int)), np.append(quality, np.zeros(300, int))
    if deep:  # afterpulses: a tight group 60 m under the river, called signal by the product
        x, y = np.append(x, np.full(deep, cx[0])), np.append(y, np.full(deep, cy[0]))
        h = np.append(h, 1440.0 + rng.normal(0.0, 0.1, deep))
        conf, quality = np.append(conf, np.full(deep, 4)), np.append(quality, np.full(deep, 21))
    lon, lat, up = ellipsoid(geoid, x, y, h)
    time = np.argsort(np.argsort(x)).astype(float)
    with h5py.File(path, "w") as f:
        g = f.create_group("gt1l/heights")
        g["h_ph"], g["lat_ph"], g["lon_ph"], g["delta_time"] = up, lat, lon, time
        g["quality_ph"] = quality
        g["signal_conf_ph"] = np.column_stack([conf, *[np.full(conf.size, -1)] * 4])
        c = f.create_group("gt1l/geophys_corr")
        when = np.linspace(time.min(), time.max(), 20)
        order = np.argsort(time)
        at = [np.interp(when, time[order], v[order]) for v in (lat, lon)]
        c["delta_time"], c["geoid"] = when, geoid.height(*at) + geoid_off
    return path


PHOTONS = "ATL03_20201105010203_06840902_007_01_subsetted.h5"


def test_original_photons_give_the_level_of_the_river(
    points: Any, trial: Any, geoid: Any, tmp_path: Path
) -> None:
    path = photon_file(tmp_path / PHOTONS, geoid, trial)
    found = points.photon_levels(path, geoid, trial.layout().frame, TO_UTM, [])
    assert found and all(r["level_m"] == pytest.approx(1500.0, abs=1.0) for r in found)
    assert all(r["two_sided"] and r["pass"] == "rgt0684" for r in found)
    assert found[0]["date"] == "2020-11-05" and found[0]["km"] == pytest.approx(2.0, abs=0.03)


def test_afterpulses_under_the_river_are_not_the_river(
    points: Any, trial: Any, geoid: Any, tmp_path: Path
) -> None:
    path = photon_file(tmp_path / PHOTONS, geoid, trial, deep=12)
    found = points.photon_levels(path, geoid, trial.layout().frame, TO_UTM, [])
    assert found and min(r["level_m"] for r in found) > 1498.0


def test_a_geoid_that_disagrees_with_the_file_stops_the_run(
    points: Any, trial: Any, geoid: Any, tmp_path: Path
) -> None:
    path = photon_file(tmp_path / PHOTONS, geoid, trial, geoid_off=94.0)
    with pytest.raises(SystemExit, match="geoid"):
        points.photon_blocks(path, geoid)


def test_one_pass_held_twice_is_one_witness(points: Any) -> None:
    held = [
        {"source": "icesat2_atl03", "date": "2020-11-05", "pass": "rgt0684", "from": "service"},
        {"source": "icesat2_atl13", "date": "2020-11-05", "pass": "rgt0684", "from": "water"},
        {"source": "icesat2_atl03", "date": "2021-02-04", "pass": "rgt0684", "from": "service"},
    ]
    new = [{"source": "icesat2_atl03", "date": "2020-11-05", "pass": "rgt0684", "from": "file"}]
    kept = points.one_witness_per_pass(held, new, {("2020-11-05", "rgt0684")})
    assert [r["from"] for r in kept] == ["water", "service", "file"]


@pytest.mark.parametrize(
    "name",
    ["ATL03_20260826010203_06840902_007_01.h5", "GEDI02_A_2026239010203_O1.h5", "notes.h5"],
)
def test_files_after_the_event_or_without_a_day_are_refused(points: Any, name: str) -> None:
    with pytest.raises(SystemExit):
        points.day_in(name)


# --- a ground scan --------------------------------------------------------------------------------


def scan_points(trial: Any, valley: Any, geoid: Any, *, up: float = 0.0) -> np.ndarray:
    """A cloud of 0.15 points per m2 that the water swallows, with wrong points far below."""
    rng = np.random.default_rng(11)
    count = 1_200_000
    x = trial.WEST + rng.uniform(600.0, 2400.0, count)
    y = trial.NORTH - rng.uniform(500.0, 4500.0, count)
    s, n = valley.frame.inverse(x, y)
    keep = np.abs(n) > 10.0
    x, y, s, n = x[keep], y[keep], s[keep], n[keep]
    _, _, h = ellipsoid(geoid, x, y, valley.ground(x, y, s, n) + up)
    wrong = rng.choice(h.size, 2000, replace=False)
    h[wrong] -= rng.uniform(50.0, 1200.0, 2000)
    return np.column_stack([x, y, h])


def test_a_ground_scan_bounds_the_river_and_decides_nothing(
    points: Any, trial: Any, geoid: Any
) -> None:
    valley = trial.Valley(trial.cases()[0], 6)
    ground, rasters = valley.reference()
    lib = trial.lib
    window = points.scan_window(scan_points(trial, valley, geoid), "scan", geoid, epsg=EPSG)
    unit = lib.read_unit([window], ground, valley.frame, rasters, epsg=EPSG, scan=True)
    assert unit.tie["tied"] and unit.tie["shift_m"] == 0.0 and unit.day is None
    assert unit.readings
    for r in unit.readings:
        assert r["fine"] > trial.TOP_M - trial.FALL * (r["bin"] + 1) * 60.0 - 2.0  # no wrong point
    works = lib.flag_works([], lib.rules.BINS, lib.rules.BIN_M)
    floors = {k: v + 90.0 for k, v in valley.floors().items()}
    place = dict(trial.PLACE, kind="bed")
    found = lib.judge([place], [unit], floors, works)[0]["patch-breach"]
    assert found["verdict"] is None and "one witness" in found["reason"]


def test_a_scan_that_does_not_fit_the_slopes_is_refused(
    points: Any, trial: Any, geoid: Any
) -> None:
    valley = trial.Valley(trial.cases()[0], 6)
    ground, rasters = valley.reference()
    cloud = scan_points(trial, valley, geoid, up=47.0)  # a height reference mixed up
    window = points.scan_window(cloud, "scan", geoid, epsg=EPSG)
    unit = trial.lib.read_unit([window], ground, valley.frame, rasters, epsg=EPSG, scan=True)
    assert not unit.tie["tied"] and not unit.readings


def test_two_points_are_no_surface(points: Any, geoid: Any) -> None:
    near = [[340_001.0 + i, 3_100_001.0, 1000.0 + 0.2 * i] for i in range(5)]
    far = [[340_041.0, 3_100_001.0, 400.0], [340_042.0, 3_100_001.0, 400.5]]
    w = points.scan_window(np.asarray(near + far), "scan", geoid, epsg=EPSG)
    assert np.isfinite(w.z).sum() == 1
