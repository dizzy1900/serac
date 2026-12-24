"""Per-unit aggregation, on fictional MintPy stacks written by the tests themselves."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import h5py
import numpy as np
import pytest

from serac.errors import SeracError
from serac.models.watch.aggregate import (
    MIN_PIXELS_PER_UNIT,
    TIMESERIES_PREFERENCE,
    UnitCube,
    build_unit_cube,
    chain_linked_median,
    days_since_epoch,
    epoch_plus,
    select_timeseries,
    write_watch_cube,
)

SHAPE = (4, 5)
LABELS = np.repeat(np.array([1, 1, 2, 2], dtype=np.int32)[:, None], 5, axis=1)
UNIT_IDS = {1: "su-1", 2: "su-2"}
START = datetime(2018, 1, 1, tzinfo=UTC)

Pair = tuple[int, int, np.ndarray]
"""First epoch, last epoch, coherence raster."""


def _dates(n: int) -> list[str]:
    return [(START + timedelta(days=12 * i)).strftime("%Y%m%d") for i in range(n)]


def _write_timeseries(path: Path, series_m: np.ndarray) -> Path:
    with h5py.File(path, "w") as fh:
        fh["timeseries"] = series_m.astype(np.float32)
        fh["date"] = np.array([d.encode() for d in _dates(series_m.shape[0])])
        fh.attrs["WIDTH"] = str(series_m.shape[2])
    return path


def _write_stack(path: Path, pairs: list[Pair], n: int) -> Path:
    dates = _dates(n)
    with h5py.File(path, "w") as fh:
        fh["coherence"] = np.stack([c for *_, c in pairs]).astype(np.float32)
        fh["date"] = np.array([[dates[a].encode(), dates[b].encode()] for a, b, _ in pairs])
        fh["dropIfgram"] = np.ones(len(pairs), dtype=bool)
    return path


def _cube(root: Path, series_m: np.ndarray, pairs: list[Pair]) -> UnitCube:
    root.mkdir(parents=True, exist_ok=True)
    return build_unit_cube(
        timeseries_h5=_write_timeseries(root / "timeseries.h5", series_m),
        ifgram_stack_h5=_write_stack(root / "ifgramStack.h5", pairs, series_m.shape[0]),
        labels=LABELS,
        unit_ids=UNIT_IDS,
        los_sensitivity_signed={"su-1": 0.8, "su-2": 0.8},
    )


@pytest.fixture
def cube(tmp_path: Path) -> UnitCube:
    """Two units of 10 pixels each; unit 1 is coherent, unit 2 is not."""
    n = 5
    series = np.zeros((n, *SHAPE))
    series[:, :2, :] = np.arange(n)[:, None, None] * 0.001  # metres, 1 mm per epoch
    series[:, 2:, :] = 99.0  # noise nobody should ever see
    corr = np.where(LABELS == 1, 0.8, 0.1)
    return _cube(tmp_path / "s", series, [(i, i + 1, corr) for i in range(n - 1)])


def test_the_cube_reports_mm_and_the_median_over_coherent_pixels(cube: UnitCube) -> None:
    assert cube.unit_ids == ["su-1", "su-2"]
    assert cube.los_mm.shape == (2, 5)
    # MintPy hands back metres; the cube is millimetres. No pair ends on the first acquisition,
    # so nothing is known about its coherence and it is not measured.
    assert np.isnan(cube.los_mm[0, 0])
    assert cube.los_mm[0, 1:].tolist() == pytest.approx([1.0, 2.0, 3.0, 4.0])


def test_a_unit_with_no_coherent_pixel_is_nan_not_zero(cube: UnitCube) -> None:
    assert np.isnan(cube.los_mm[1]).all(), "an incoherent unit must not get a value of zero"
    assert cube.n_pixels_valid[1].max() == 0
    assert cube.n_pixels_total[1] == 10


def test_pixel_counts_distinguish_not_measured_from_measured_as_zero(tmp_path: Path) -> None:
    corr = np.where(LABELS == 1, 0.8, 0.1)
    still = _cube(tmp_path, np.zeros((3, *SHAPE)), [(0, 1, corr), (1, 2, corr)])
    assert still.n_pixels_valid[0, 1] == 10
    assert still.los_mm[0, 1] == pytest.approx(0.0)  # measured, and it is zero
    assert still.n_pixels_valid[1, 1] == 0
    assert np.isnan(still.los_mm[1, 1])  # not measured


def test_coherence_loss_is_the_fraction_below_the_anomaly_floor(cube: UnitCube) -> None:
    assert cube.coherence_loss[0, 1] == pytest.approx(0.0)
    assert cube.coherence_loss[1, 1] == pytest.approx(1.0)


def test_a_unit_that_was_never_imaged_is_outside_the_footprint(tmp_path: Path) -> None:
    """MintPy fills unimaged ground with zeros, which are not a coherence of zero."""
    corr = np.where(LABELS == 1, 0.8, 0.0)
    out = _cube(tmp_path, np.zeros((3, *SHAPE)), [(0, 1, corr), (1, 2, corr)])
    assert out.inside_footprint.tolist() == [True, False]
    assert np.isnan(out.coherence[1]).all()


# -- causality of the cube ------------------------------------------------------------------


def _random_archive(n: int) -> tuple[np.ndarray, list[Pair]]:
    """Unit 1 is coherent for 40 epochs and then lost; unit 2 is the reverse."""
    rng = np.random.default_rng(20261224)
    series = np.cumsum(rng.normal(0.0, 0.002, size=(n, *SHAPE)), axis=0)
    pairs: list[Pair] = []
    for last in range(1, n):
        level = np.where((LABELS == 1) == (last <= 40), 0.75, 0.05)
        for first in (last - 1, last - 2):
            if first >= 0:
                pairs.append((first, last, level + rng.uniform(-0.04, 0.04, size=SHAPE)))
        if last >= 31:
            pairs.append((last - 31, last, np.full(SHAPE, 0.02)))  # a 372-day anchor
    return series, pairs


def test_a_cube_built_from_a_truncated_stack_is_the_start_of_the_full_cube(tmp_path: Path) -> None:
    """The end-to-end causality check v1 did not have.

    Its causality test only covered the scoring, which was handed a cube whose pixel mask and
    coherence came from the whole archive: one slope that decorrelated in the last year lost
    its earlier years as well. Here the archive is physically cut after each date, and what is
    left must give the same numbers bit for bit.
    """
    n = 90
    series, pairs = _random_archive(n)
    full = _cube(tmp_path / "full", series, pairs)
    for end in (12, 41, 45, 60, 89):
        early = _cube(tmp_path / str(end), series[:end], [p for p in pairs if p[1] < end])
        for name in ("los_mm", "coherence", "coherence_loss", "n_pixels_valid"):
            assert np.array_equal(
                getattr(early, name),
                getattr(full, name)[:, :end],
                equal_nan=name != "n_pixels_valid",
            ), (end, name)
    # The case is not vacuous: unit 1 was measured before it was lost, and is not now.
    assert np.isfinite(full.los_mm[0, 5:40]).all()
    assert np.isnan(full.los_mm[0, -1])
    assert full.coherence[0, 10] > 0.6
    assert full.coherence[0, -1] < 0.1


def test_the_unit_coherence_can_fall_below_the_floor_while_pixels_still_qualify(
    tmp_path: Path,
) -> None:
    """The pre-registered unit rule must be able to fire. In v1 it could not: the unit's
    coherence was a median over pixels that had already passed a higher cut."""
    corr = np.where(LABELS == 1, 0.1, 0.8)
    corr[0, :] = [0.8, 0.8, 0.8, 0.8, 0.1]
    corr[1, 0] = 0.8
    corr[1, 1] = 0.1
    out = _cube(tmp_path, np.zeros((3, *SHAPE)), [(0, 1, corr), (1, 2, corr)])
    assert out.n_pixels_valid[0, 1] == 5
    assert out.coherence[0, 1] == pytest.approx(0.45)
    corr[1, 0] = 0.05
    corr[0, 0] = 0.31
    corr[0, 4] = 0.31
    corr[1, 1:] = 0.05
    lower = _cube(tmp_path / "b", np.zeros((3, *SHAPE)), [(0, 1, corr), (1, 2, corr)])
    assert lower.n_pixels_valid[0, 1] == 5
    assert lower.coherence[0, 1] == pytest.approx(0.18)  # below the 0.30 floor
    assert lower.coherence_loss[0, 1] == pytest.approx(0.5)


def test_annual_anchor_pairs_do_not_count_as_loss_of_coherence(tmp_path: Path) -> None:
    good = np.full(SHAPE, 0.8)
    pairs: list[Pair] = [(i, i + 1, good) for i in range(34)]
    pairs.append((0, 34, np.full(SHAPE, 0.01)))
    out = _cube(tmp_path, np.zeros((35, *SHAPE)), pairs)
    assert out.coherence[0, 34] == pytest.approx(0.8)


def test_a_changing_pixel_set_does_not_step_the_series() -> None:
    """Six pixels at 0 mm and six at 100 mm; the second group joins at epoch 3, the first
    leaves at epoch 6. Nothing moves, so the series must not."""
    values = np.tile(np.repeat([0.0, 100.0], 6), (9, 1))
    member = np.ones((9, 12), dtype=bool)
    member[:3, 6:] = False
    member[6:, :6] = False
    assert chain_linked_median(values, member).tolist() == [0.0] * 9
    moving = values + np.arange(9)[:, None] * 2.0
    assert chain_linked_median(moving, member).tolist() == [2.0 * k for k in range(9)]


def test_with_a_constant_pixel_set_the_series_is_the_plain_median() -> None:
    values = np.random.default_rng(3).normal(size=(20, 11))
    member = np.ones((20, 11), dtype=bool)
    member[8] = False  # an epoch with no measurement is bridged, not filled
    out = chain_linked_median(values, member)
    assert np.isnan(out[8])
    keep = np.arange(20) != 8
    assert np.allclose(out[keep], np.median(values, axis=1)[keep])


def test_a_grid_mismatch_is_an_error_not_a_silent_crop(tmp_path: Path) -> None:
    corr = np.full(SHAPE, 0.8)
    with pytest.raises(SeracError, match="does not match"):
        build_unit_cube(
            timeseries_h5=_write_timeseries(tmp_path / "t.h5", np.zeros((2, *SHAPE))),
            ifgram_stack_h5=_write_stack(tmp_path / "i.h5", [(0, 1, corr)], 2),
            labels=np.ones((6, 7), dtype=np.int32),
            unit_ids={1: "su-1"},
            los_sensitivity_signed={"su-1": 0.8},
        )


def test_the_cube_round_trips_through_zarr_with_its_provenance(
    tmp_path: Path, cube: UnitCube
) -> None:
    import xarray as xr

    out = write_watch_cube(
        cube,
        tmp_path / "watch_cube.zarr",
        provenance={
            "aoi_id": "test-aoi",
            "path_number": 56,
            "mintpy_config_sha256": "a" * 64,
            "delineation_sha256": "b" * 64,
            "network_plan_sha256": "c" * 64,
            "timeseries_file": "timeseries_tropHgt_ramp.h5",
            "corrections_applied": "troposphere, ramp",
        },
    )
    dataset = xr.open_zarr(out, consolidated=False)
    assert list(dataset.sizes) == ["unit", "time"] or set(dataset.sizes) == {"unit", "time"}
    assert dataset["los_displacement"].attrs["units"] == "mm"
    assert dataset["los_displacement"].attrs["delineation_sha256"] == "b" * 64
    assert dataset["los_displacement"].attrs["corrections_applied"] == "troposphere, ramp"
    assert "one inversion of the whole archive" in dataset["los_displacement"].attrs["causality"]
    assert "not a calibrated failure probability" in dataset.attrs["tier_disclaimer"]
    assert dataset["n_pixels_valid"].attrs["long_name"]
    assert dataset["coherence_loss"].attrs["note"].startswith("a data-quality variable")


def test_a_v1_cube_is_refused_rather_than_scored(tmp_path: Path, cube: UnitCube) -> None:
    import xarray as xr

    from serac.models.watch.aggregate import watch_cube_path
    from serac.models.watch.backtest import load_series

    path = watch_cube_path(tmp_path, "test-aoi")
    write_watch_cube(cube, path, provenance={"aoi_id": "test-aoi"})
    assert set(load_series(tmp_path, "test-aoi")) == {"su-1", "su-2"}
    dataset = xr.open_zarr(path, consolidated=False).load()
    dataset.rename({"spatial_coherence": "temporal_coherence"}).to_zarr(
        path, mode="w", zarr_format=3, consolidated=False
    )
    with pytest.raises(SeracError, match="not causal"):
        load_series(tmp_path, "test-aoi")


# -- time-series selection ------------------------------------------------------------------


def test_the_most_corrected_causal_time_series_wins(tmp_path: Path) -> None:
    """Reading `timeseries.h5` would silently discard every correction MintPy applied."""
    for name in ("timeseries.h5", "timeseries_tropHgt.h5", "timeseries_tropHgt_ramp.h5"):
        (tmp_path / name).write_bytes(b"")
    assert select_timeseries(tmp_path).name == "timeseries_tropHgt_ramp.h5"


def test_the_dem_error_correction_is_not_used_because_it_is_fitted_on_the_whole_archive(
    tmp_path: Path,
) -> None:
    for name in ("timeseries_tropHgt_ramp.h5", "timeseries_tropHgt_ramp_demErr.h5"):
        (tmp_path / name).write_bytes(b"")
    assert select_timeseries(tmp_path).name == "timeseries_tropHgt_ramp.h5"


def test_selection_falls_back_to_the_raw_series_when_nothing_else_exists(tmp_path: Path) -> None:
    (tmp_path / "timeseries.h5").write_bytes(b"")
    assert select_timeseries(tmp_path).name == "timeseries.h5"


def test_selection_raises_when_there_is_no_time_series(tmp_path: Path) -> None:
    with pytest.raises(SeracError, match="no MintPy time series"):
        select_timeseries(tmp_path)


def test_the_preference_order_is_most_corrected_first() -> None:
    assert TIMESERIES_PREFERENCE[0] == "timeseries_tropHgt_ramp.h5"
    assert TIMESERIES_PREFERENCE[-1] == "timeseries.h5"


def test_epoch_helpers_round_trip() -> None:
    when = datetime(2021, 2, 7, tzinfo=UTC)
    assert epoch_plus(days_since_epoch(when)) == when


def test_the_thresholds_are_the_documented_ones() -> None:
    assert MIN_PIXELS_PER_UNIT == 5
