"""The MintPy config, the pre-registered reference-point rule, and the ROI_PAC conversion."""

from __future__ import annotations

import json
import random
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import h5py
import numpy as np
import pytest
import rasterio
from rasterio.crs import CRS
from rasterio.transform import Affine

from serac.errors import SeracError
from serac.models.watch.crop import WatchGrid
from serac.models.watch.mintpy_prep import raster_metadata, write_bil_pair
from serac.models.watch.mintpy_run import (
    REFERENCE_MAX_SLOPE_DEG,
    REFERENCE_MIN_TEMPORAL_COHERENCE,
    TROPO_CAVEAT,
    MintPyConfig,
    choose_reference_point,
    exclude_reference_pixel,
)


def _config(**overrides: object) -> MintPyConfig:
    base = {
        "aoi_id": "test-aoi",
        "unw_glob": "/tmp/x/*.unw",
        "cor_glob": "/tmp/x/*.cor",
        "dem_glob": "/tmp/x/geom_dem/*.hgt",
        "inc_angle_glob": "/tmp/x/geom_inc/*.hgt",
    }
    base.update(overrides)
    return MintPyConfig(**base)  # type: ignore[arg-type]


# -- config ---------------------------------------------------------------------------------


def test_the_config_declares_roipac_and_the_height_correlation_correction() -> None:
    options = _config().as_options()
    assert options["mintpy.load.processor"] == "roipac"
    assert options["mintpy.troposphericDelay.method"] == "height_correlation"


def test_every_geometry_key_is_set_explicitly_so_a_stale_template_cannot_leak() -> None:
    """MintPy merges over the cfg left by a previous run, so omitted keys keep their old values."""
    options = _config().as_options()
    for key in (
        "mintpy.load.azAngleFile",
        "mintpy.load.waterMaskFile",
        "mintpy.load.metaFile",
        "mintpy.load.baselineDir",
    ):
        assert options[key] == "auto"


def test_the_reference_point_appears_only_once_it_is_known() -> None:
    assert "mintpy.reference.yx" not in _config().as_options()
    pinned = _config(reference_yx=(12, 34)).as_options()
    assert pinned["mintpy.reference.yx"] == "12, 34"


def test_the_config_digest_changes_with_the_reference_point() -> None:
    assert _config().digest() != _config(reference_yx=(1, 2)).digest()
    assert _config(reference_yx=(1, 2)).digest() == _config(reference_yx=(1, 2)).digest()


def test_the_rendered_config_carries_the_tropospheric_caveat() -> None:
    rendered = _config().render()
    assert TROPO_CAVEAT.split(".")[0] in rendered
    assert rendered.count("mintpy.load.processor = roipac") == 1


# -- reference point ------------------------------------------------------------------------


def _flat(shape: tuple[int, int] = (5, 5)) -> np.ndarray:
    return np.zeros(shape, dtype=np.float64)


def test_the_reference_point_is_the_most_coherent_eligible_pixel() -> None:
    coherence = np.full((4, 4), 0.9)
    coherence[2, 3] = 0.99
    point = choose_reference_point(coherence, _flat((4, 4)), np.zeros((4, 4), dtype=bool))
    assert (point.row, point.col) == (2, 3)
    assert point.temporal_coherence == pytest.approx(0.99)
    assert point.n_candidates == 16


def test_ties_break_on_the_lowest_row_then_the_lowest_column() -> None:
    coherence = np.full((3, 3), 0.9)
    point = choose_reference_point(coherence, _flat((3, 3)), np.zeros((3, 3), dtype=bool))
    assert (point.row, point.col) == (0, 0)


def test_steep_layover_and_shadow_pixels_are_never_chosen() -> None:
    coherence = np.full((3, 3), 0.9)
    coherence[0, 0] = 1.0  # best, but steep
    coherence[0, 1] = 0.99  # second best, but layover
    slope = _flat((3, 3))
    slope[0, 0] = REFERENCE_MAX_SLOPE_DEG + 1.0
    blocked = np.zeros((3, 3), dtype=bool)
    blocked[0, 1] = True
    point = choose_reference_point(coherence, slope, blocked)
    assert (point.row, point.col) not in {(0, 0), (0, 1)}
    assert point.n_candidates == 7


def test_the_rule_refuses_rather_than_relaxing_when_nothing_qualifies() -> None:
    coherence = np.full((3, 3), REFERENCE_MIN_TEMPORAL_COHERENCE - 0.01)
    with pytest.raises(SeracError, match="pre-registered"):
        choose_reference_point(coherence, _flat((3, 3)), np.zeros((3, 3), dtype=bool))


def test_non_finite_coherence_is_not_eligible() -> None:
    coherence = np.full((3, 3), 0.9)
    coherence[1, 1] = np.nan
    point = choose_reference_point(coherence, _flat((3, 3)), np.zeros((3, 3), dtype=bool))
    assert point.n_candidates == 8


def test_mismatched_input_shapes_are_rejected() -> None:
    with pytest.raises(ValueError, match="share a shape"):
        choose_reference_point(np.zeros((3, 3)), np.zeros((4, 4)), np.zeros((3, 3), dtype=bool))


PATH_NUMBER = 129
GRID = SimpleNamespace(resolution_m=80.0)


def _write_tif(path: Path, data: np.ndarray) -> None:
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "count": 1,
        "width": data.shape[1],
        "height": data.shape[0],
        "crs": CRS.from_epsg(32644),
        "transform": Affine(80.0, 0.0, 358_480.0, 0.0, -80.0, 3_386_560.0),
        "nodata": float("nan"),
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data.astype(np.float32), 1)


def _write_fictional_stack(data_dir: Path, aoi_id: str, shape: tuple[int, int]) -> None:
    """Three pairs over flat ground. (5, 6) is the most coherent pixel imaged in every pair;
    (1, 1) is more coherent still but is missing from one pair."""
    for i, pair in enumerate(("20200106_20200118", "20200118_20200130", "20200130_20200211")):
        product = f"S1_{PATH_NUMBER:03d}_{pair}"
        root = data_dir / "raw" / "hyp3_burst_insar" / aoi_id / product
        root.mkdir(parents=True)
        corr = np.full(shape, 0.6)
        corr[5, 6] = 0.9
        corr[1, 1] = 0.99
        phase = np.full(shape, 1.5)
        if i == 1:
            corr[1, 1] = np.nan
            phase[1, 1] = np.nan
        _write_tif(root / f"{product}_unw_phase.tif", phase)
        _write_tif(root / f"{product}_corr.tif", corr)
        _write_tif(root / f"{product}_dem.tif", np.full(shape, 4000.0))
        _write_tif(root / f"{product}_lv_theta.tif", np.full(shape, np.radians(50.0)))
        (root / f"{product}.txt").write_text("Heading: -10.0\n", encoding="utf-8")


def test_the_second_reference_point_is_never_just_the_first_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MintPy sets the temporal coherence of its own reference pixel to exactly 1.0.

    Left alone it picks that pixel with `random.choice`, and "the most coherent pixel" is then
    whatever it drew: the published Langtang reference, (414, 608) at coherence 1.0. The double
    below does both things, so on the old code pass 2 inherits a random pixel.
    """
    import serac.models.watch.mintpy_prep as prep
    import serac.models.watch.mintpy_run as run
    import serac.models.watch.plan as plan_module

    shape = (12, 14)
    aoi = "fictional"
    _write_fictional_stack(tmp_path, aoi, shape)
    plan = SimpleNamespace(
        path_number=PATH_NUMBER,
        plan_sha256="p" * 64,
        watch_grid=GRID,
        pairs=[],
        crop_grid={},
        burst_ids=["1_IW2"],
    )
    monkeypatch.setattr(plan_module, "load_network_plan", lambda *_: plan)
    monkeypatch.setattr(prep, "prepare_stack", lambda *_a, **_k: {})
    monkeypatch.setattr(run.shutil, "which", lambda _: "/bin/true")
    options: list[dict[str, str]] = []

    def fake_mintpy(config: MintPyConfig, work_dir: Path, *, timeout_s: float) -> dict[str, Any]:
        options.append(config.as_options())
        pinned = config.reference_yx
        ref = pinned or (random.randrange(shape[0]), random.randrange(shape[1]))
        coherence = np.full(shape, 0.88)
        coherence[9, 3] = 0.97
        coherence[ref] = 1.0
        (work_dir / "inputs").mkdir(parents=True, exist_ok=True)
        with h5py.File(work_dir / "temporalCoherence.h5", "w") as fh:
            fh["temporalCoherence"] = coherence
            fh.attrs["REF_Y"], fh.attrs["REF_X"] = str(ref[0]), str(ref[1])
        with h5py.File(work_dir / "inputs" / "geometryGeo.h5", "w") as fh:
            fh["height"] = np.full(shape, 4000.0)
            fh["incidenceAngle"] = np.full(shape, 40.0)
        return {
            "returncode": 0,
            "elapsed_s": 0.0,
            "config_path": "",
            "stdout_tail": "",
            "stderr_tail": "",
        }

    monkeypatch.setattr(run, "_run_app", fake_mintpy)
    reports = tmp_path / "reports"
    for _ in range(3):
        payload = run.run_smallbaseline(data_dir=tmp_path, reports_dir=reports, aoi_id=aoi)
        assert (payload["reference_point"]["row"], payload["reference_point"]["col"]) == (9, 3)
        assert payload["reference_point"]["temporal_coherence"] == pytest.approx(0.97)
    pass1, pass2 = options[0], options[1]
    assert pass1["mintpy.reference.yx"] == "5, 6"
    assert pass2["mintpy.reference.yx"] == "9, 3"
    record = json.loads((reports / "watch/v2/mintpy_fictional.json").read_text(encoding="utf-8"))
    assert record["pass1_reference_point"]["row"] == 5
    assert run.load_report(reports, aoi, plan) == record


def test_a_run_that_stops_leaves_no_older_report_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import serac.models.watch.mintpy_prep as prep
    import serac.models.watch.mintpy_run as run
    import serac.models.watch.plan as plan_module

    _write_fictional_stack(tmp_path, "fictional", (12, 14))
    plan = SimpleNamespace(
        path_number=PATH_NUMBER, plan_sha256="p" * 64, watch_grid=GRID, burst_ids=["1_IW2"]
    )
    monkeypatch.setattr(plan_module, "load_network_plan", lambda *_: plan)
    monkeypatch.setattr(prep, "prepare_stack", lambda *_a, **_k: {})
    monkeypatch.setattr(run.shutil, "which", lambda _: "/bin/true")

    def killed(*_: object, **__: object) -> dict[str, Any]:
        raise TimeoutError

    monkeypatch.setattr(run, "_run_app", killed)
    report = tmp_path / "reports/watch/v2/mintpy_fictional.json"
    report.parent.mkdir(parents=True)
    report.write_text('{"status": "ok"}', encoding="utf-8")
    with pytest.raises(TimeoutError):
        run.run_smallbaseline(
            data_dir=tmp_path, reports_dir=tmp_path / "reports", aoi_id="fictional"
        )
    assert not report.exists()


def test_a_run_reports_only_the_time_it_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step timings used to be "measured" while reading the log of a finished process."""
    import serac.models.watch.mintpy_run as run

    app = tmp_path / "bin" / "smallbaselineApp.py"
    app.parent.mkdir()
    app.write_text("#!/bin/sh\necho 'step - load_data'\necho 'step - velocity'\n")
    app.chmod(0o755)
    monkeypatch.setenv("PATH", f"{app.parent}:/bin:/usr/bin")
    result = run._run_app(_config(), tmp_path / "work", timeout_s=60.0)
    assert result["returncode"] == 0
    assert "step - velocity" in result["stdout_tail"]
    assert {k for k in result if k.endswith("_s")} == {"elapsed_s"}


def test_the_watch_cube_leaves_out_what_the_processed_track_lays_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """From product files to cube: the mask comes from the delivered heading and incidence.

    The fictional ground rises eastwards at 60 degrees in the west half and is flat in the east.
    An ascending pass at 40 degrees incidence lays the first over. Both move and both are
    coherent, so only the geometry tells them apart.
    """
    import geopandas as gpd
    from shapely.geometry import box

    import serac.models.watch.plan as plan_module
    from serac.models.watch.aggregate import build_watch_cube, watch_cube_path
    from serac.models.watch.backtest import load_series
    from serac.models.watch.mintpy_run import mintpy_dir
    from serac.models.watch.slope_units import labels_path, slope_units_path

    shape, aoi = (12, 16), "fictional"
    _write_fictional_stack(tmp_path, aoi, shape)
    ground = 1000.0 + np.minimum(np.arange(shape[1]), 8) * 80.0 * np.tan(np.radians(60.0))
    for dem in tmp_path.rglob("*_dem.tif"):
        _write_tif(dem, np.tile(ground, (shape[0], 1)))
    labels = np.zeros(shape)
    labels[2:10, 1:7], labels[2:10, 10:15] = 1, 2
    labels_path(tmp_path, aoi).parent.mkdir(parents=True)
    _write_tif(labels_path(tmp_path, aoi), labels)
    gpd.GeoDataFrame(
        {
            "unit_index": [1, 2],
            "unit_id": ["su-west", "su-east"],
            "mean_slope_deg": [60.0, 20.0],
            "aspect_deg": [270.0, 90.0],
            "delineation_sha256": ["d" * 64] * 2,
        },
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)],
        crs="EPSG:32644",
    ).to_parquet(slope_units_path(tmp_path, aoi))
    grid = WatchGrid(32644, 80.0, 358_480.0, 3_386_560.0, shape[1], shape[0])
    plan = SimpleNamespace(
        path_number=PATH_NUMBER, watch_grid=grid, burst_ids=["1_IW2"], plan_sha256="p" * 64
    )
    monkeypatch.setattr(plan_module, "load_network_plan", lambda *_: plan)
    work = mintpy_dir(tmp_path, aoi, "pass2")
    (work / "inputs").mkdir(parents=True)
    dates = np.array([b"20200106", b"20200118", b"20200130", b"20200211"])
    with h5py.File(work / "timeseries.h5", "w") as fh:
        fh["timeseries"] = np.tile(np.arange(4)[:, None, None] * 0.002, (1, *shape))
        fh["date"] = dates
    with h5py.File(work / "inputs" / "ifgramStack.h5", "w") as fh:
        fh["coherence"] = np.full((3, *shape), 0.8)
        fh["date"] = np.stack([dates[:-1], dates[1:]], axis=1)

    # The MintPy folder is per AOI, so only its report says which track and plan it holds.
    report = tmp_path / "reports/watch/v2/mintpy_fictional.json"
    report.parent.mkdir(parents=True)
    good = {"status": "ok", "path_number": PATH_NUMBER, "plan_sha256": plan.plan_sha256}
    for wrong, message in (
        (None, "no MintPy report"),
        ({"status": "failed"}, "status 'failed'"),
        ({"path_number": PATH_NUMBER + 1}, "path_number"),
        ({"plan_sha256": "q" * 64}, "plan_sha256"),
        ({"plan_sha256": None}, "plan_sha256"),
    ):
        if wrong is not None:
            report.write_text(json.dumps(good | wrong), encoding="utf-8")
        with pytest.raises(SeracError, match=message):
            build_watch_cube(data_dir=tmp_path, reports_dir=tmp_path / "reports", aoi_id=aoi)
        assert not watch_cube_path(tmp_path, aoi).exists()
    report.write_text(json.dumps(good), encoding="utf-8")

    summary = build_watch_cube(data_dir=tmp_path, reports_dir=tmp_path / "reports", aoi_id=aoi)
    assert summary["units_inside_footprint"] == 2
    assert summary["units_blocked_by_layover_or_shadow"] == 1
    assert summary["units_measured_with_under_half_their_pixels_clear"] == 0
    assert summary["unit_epochs_lost_to_a_changed_pixel_set"] == 0
    assert summary["units_whose_series_restarted"] == 0
    units = load_series(tmp_path, aoi)
    assert units["su-west"].terrain_blocked
    assert np.isnan(units["su-west"].los_mm).all()
    assert not units["su-east"].terrain_blocked
    assert units["su-east"].los_mm[1:].tolist() == pytest.approx([2.0, 4.0, 6.0])
    # Sensitivity uses the delivered heading, not a default of zero.
    assert units["su-east"].los_sensitivity_signed == pytest.approx(-0.857, abs=0.01)


def test_a_pass_one_that_ignored_the_pinned_reference_is_refused() -> None:
    coherence = np.full((4, 4), 0.9)
    coherence[2, 2] = 1.0
    cleaned = exclude_reference_pixel(coherence, {"REF_Y": "2", "REF_X": "2"}, (2, 2))
    assert np.isnan(cleaned[2, 2])
    assert np.isfinite(cleaned).sum() == 15
    with pytest.raises(SeracError, match="reference"):
        exclude_reference_pixel(coherence, {"REF_Y": "1", "REF_X": "2"}, (2, 2))
    with pytest.raises(SeracError, match="reference"):
        exclude_reference_pixel(coherence, {}, (2, 2))


# -- ROI_PAC conversion ---------------------------------------------------------------------


def test_bil_layout_puts_the_quantity_in_band_two(tmp_path: Path) -> None:
    """MintPy reads band 2 of a ROI_PAC `.unw`, so band 1 must be the amplitude."""
    amplitude = np.full((3, 4), 7.0, dtype=np.float32)
    value = np.arange(12, dtype=np.float32).reshape(3, 4)
    dest = write_bil_pair(amplitude, value, tmp_path / "x.unw")
    raw = np.fromfile(dest, dtype=np.float32).reshape(3, 2, 4)
    assert np.array_equal(raw[:, 0, :], amplitude)
    assert np.array_equal(raw[:, 1, :], value)


def test_bil_writer_rejects_mismatched_rasters(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="same shape"):
        write_bil_pair(
            np.zeros((2, 2), dtype=np.float32),
            np.zeros((3, 3), dtype=np.float32),
            tmp_path / "x.unw",
        )


def test_raster_metadata_matches_the_gdal_vrt_keys(tmp_path: Path) -> None:
    """The rasterio stand-in for `read_gdal_vrt` must produce the same corner convention."""
    path = tmp_path / "t.tif"
    transform = Affine(80.0, 0.0, 358_480.0, 0.0, -80.0, 3_386_560.0)
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "count": 1,
        "width": 5,
        "height": 4,
        "crs": CRS.from_epsg(32644),
        "transform": transform,
        "nodata": float("nan"),
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(np.zeros((4, 5), dtype=np.float32), 1)
    meta = raster_metadata(path)
    assert int(meta["WIDTH"]) == 5
    assert int(meta["LENGTH"]) == 4
    assert float(meta["X_FIRST"]) == pytest.approx(358_480.0)
    assert float(meta["Y_FIRST"]) == pytest.approx(3_386_560.0)
    assert float(meta["X_STEP"]) == pytest.approx(80.0)
    assert float(meta["Y_STEP"]) == pytest.approx(-80.0)
    assert meta["UTM_ZONE"] == "44N"
    assert meta["X_UNIT"] == "meters"


def test_incidence_conversion_from_hyp3_elevation_angle() -> None:
    """`lv_theta` is elevation above horizontal; MintPy wants incidence from vertical."""
    elevation_rad = np.radians(np.array([57.5, 56.2, 58.8], dtype=np.float32))
    incidence_deg = 90.0 - np.degrees(elevation_rad)
    assert incidence_deg == pytest.approx([32.5, 33.8, 31.2], abs=0.05)
