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
    days_since_epoch,
    epoch_plus,
    level_referenced_median,
    select_timeseries,
    write_watch_cube,
)
from serac.models.watch.anomaly import (
    InsufficientReason,
    Tier,
    UnitSeries,
    UnitState,
    trailing_slope,
    unit_state,
    walk_forward,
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


def _cube(
    root: Path, series_m: np.ndarray, pairs: list[Pair], *, blocked: np.ndarray | None = None
) -> UnitCube:
    root.mkdir(parents=True, exist_ok=True)
    return build_unit_cube(
        timeseries_h5=_write_timeseries(root / "timeseries.h5", series_m),
        ifgram_stack_h5=_write_stack(root / "ifgramStack.h5", pairs, series_m.shape[0]),
        labels=LABELS,
        unit_ids=UNIT_IDS,
        los_sensitivity_signed={"su-1": 0.8, "su-2": 0.8},
        terrain_blocked=np.zeros(SHAPE, dtype=bool) if blocked is None else blocked,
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
    series = np.zeros((4, *SHAPE))
    series[1] = 0.001  # 1 mm out and back
    still = _cube(tmp_path, series, [(0, 1, corr), (1, 2, corr), (2, 3, corr)])
    assert still.n_pixels_valid[0, 2] == 10
    assert still.los_mm[0, 2] == pytest.approx(0.0)  # measured, and it is zero
    assert still.n_pixels_valid[1, 2] == 0
    assert np.isnan(still.los_mm[1, 2])  # not measured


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
    series = np.full((3, *SHAPE), 0.001)
    out = _cube(tmp_path, series, [(0, 1, corr), (1, 2, corr)])
    assert out.n_pixels_valid[0, 1] == 5
    assert out.coherence[0, 1] == pytest.approx(0.45)
    corr[1, 0] = 0.05
    corr[0, 0] = 0.31
    corr[0, 4] = 0.31
    corr[1, 1:] = 0.05
    lower = _cube(tmp_path / "b", series, [(0, 1, corr), (1, 2, corr)])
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
    assert level_referenced_median(values, member)[0].tolist() == [0.0] * 9
    moving = values + np.arange(9)[:, None] * 2.0
    assert level_referenced_median(moving, member)[0].tolist() == [2.0 * k for k in range(9)]


def test_pixels_whose_level_is_unknown_do_not_restart_the_series() -> None:
    """The six known pixels vanish before six others appear: nothing ties the two levels."""
    values = np.tile(np.repeat([0.0, 100.0], 6), (9, 1))
    member = np.zeros((9, 12), dtype=bool)
    member[:4, :6] = True
    member[5:8, 6:] = True
    member[8, :6] = True
    series, used = level_referenced_median(values, member)
    assert series[[0, 1, 2, 3, 8]].tolist() == [0.0] * 5
    assert np.isnan(series[4:8]).all()
    assert used.tolist() == [6, 6, 6, 6, 0, 0, 0, 0, 6]


# -- layover and shadow ---------------------------------------------------------------------


def test_laid_over_pixels_do_not_contribute_and_a_unit_without_others_says_so(
    tmp_path: Path,
) -> None:
    """The phase there mixes returns from different ground, however coherent it is."""
    n = 6
    series = np.tile(np.arange(n)[:, None, None] * 0.001, (1, *SHAPE))
    blocked = np.zeros(SHAPE, dtype=bool)
    blocked[0, :] = True  # half of unit 1
    blocked[2:, :] = True  # all of unit 2
    series[:, blocked] *= -7.0
    corr = np.full(SHAPE, 0.8)
    corr[blocked] = 0.35
    out = _cube(tmp_path, series, [(i, i + 1, corr) for i in range(n - 1)], blocked=blocked)
    assert out.los_mm[0, 1:].tolist() == pytest.approx([1.0, 2.0, 3.0, 4.0, 5.0])
    assert out.n_pixels_valid[0, 1:].tolist() == [5] * 5
    assert out.coherence[0, 1] == pytest.approx(0.8)
    assert np.isnan(out.los_mm[1]).all()
    assert out.terrain_blocked.tolist() == [False, True]
    assert out.inside_footprint.tolist() == [True, True]


def test_a_small_unit_is_not_blamed_on_the_terrain(tmp_path: Path) -> None:
    labels_with_three = np.zeros(SHAPE, dtype=np.int32)
    labels_with_three[0, :3] = 1
    out = build_unit_cube(
        timeseries_h5=_write_timeseries(tmp_path / "t.h5", np.full((3, *SHAPE), 0.001)),
        ifgram_stack_h5=_write_stack(tmp_path / "i.h5", [(0, 1, np.full(SHAPE, 0.8))], 3),
        labels=labels_with_three,
        unit_ids={1: "su-1"},
        los_sensitivity_signed={"su-1": 0.8},
        terrain_blocked=np.zeros(SHAPE, dtype=bool),
    )
    assert out.terrain_blocked.tolist() == [False]


def test_the_reason_a_unit_is_unmeasured_does_not_depend_on_later_images(tmp_path: Path) -> None:
    """Unit 2 is first imaged at epoch 61. Before that it is outside the footprint, whether the
    cube was built then or years later. The cube's own flag covers the whole archive."""
    n = 90
    series = np.cumsum(np.full((n, *SHAPE), 0.0001), axis=0)
    pairs: list[Pair] = [
        (k - 1, k, np.where(LABELS == 1, 0.8, 0.8 if k > 60 else 0.0)) for k in range(1, n)
    ]
    full = _cube(tmp_path / "full", series, pairs)
    early = _cube(tmp_path / "early", series[:50], pairs[:49])
    assert full.inside_footprint.tolist() == [True, True]
    assert early.inside_footprint.tolist() == [True, False]

    def state_at_epoch_49(cube: UnitCube) -> UnitState:
        t = np.array([days_since_epoch(when) for when in cube.times])
        inside = bool(cube.inside_footprint[1])
        unit = UnitSeries("su-2", t, cube.los_mm[1], cube.coherence[1], 0.8, inside)
        return unit_state(unit, float(t[49]))

    assert state_at_epoch_49(early).reason is InsufficientReason.outside_footprint
    assert state_at_epoch_49(full) == state_at_epoch_49(early)


# -- noise: what a changing pixel set may not do to ground that is not moving ------------------

N_EPOCHS, N_PIXELS = 170, 40
T_DAYS = np.arange(N_EPOCHS) * 12.0


def _static_ground(rng: np.random.Generator, level_sd_mm: float) -> np.ndarray:
    """SYNTHETIC. 3 mm of white noise per pixel and epoch on pixels at fixed, unequal levels."""
    levels = rng.normal(0.0, level_sd_mm, N_PIXELS)
    return rng.normal(0.0, 3.0, (N_EPOCHS, N_PIXELS)) + levels


def _winter_dropout(rng: np.random.Generator) -> np.ndarray:
    """Each winter 60 % of the pixels decorrelate for one to four months, as under snow."""
    member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
    for year in range(N_EPOCHS // 30 + 1):
        for pixel in np.flatnonzero(rng.random(N_PIXELS) < 0.6):
            start = year * 30 + 6 + int(rng.integers(0, 8))
            member[start : start + int(rng.integers(3, 11)), pixel] = False
    return member


@pytest.mark.parametrize("level_sd_mm", [0.0, 10.0, 30.0])
def test_winter_dropout_adds_little_velocity_noise_to_static_ground(level_sd_mm: float) -> None:
    """Chaining each epoch to the one before added a permanent error at every change of the
    pixel set, a random walk: 2 to 4 times the velocity noise of the same ground without
    dropout. The plain median does as badly once the pixels sit at unequal levels."""
    steady, dropping = [], []
    for seed in range(40):
        rng = np.random.default_rng(seed)
        values = _static_ground(rng, level_sd_mm)
        full = np.ones_like(values, dtype=bool)
        for member, out in ((full, steady), (_winter_dropout(rng), dropping)):
            series, _ = level_referenced_median(values, member)
            for end in T_DAYS[[-1, -10, -20, -30]]:
                velocity = trailing_slope(T_DAYS, series, end=float(end))
                assert velocity is not None
                out.append(velocity)
    assert np.std(dropping) < 1.3 * np.std(steady)


def test_snow_affected_units_are_not_put_at_watch_more_often_than_steady_ones() -> None:
    """End to end through the scoring. High source zones lose pixels every winter, so noise
    that follows dropout would put false alarms exactly where the events are. The chained
    median gave the dropout units about 3 % Watch per unit-step, against 0.1 % for the others."""
    steps = list(np.arange(760.0, float(T_DAYS[-1]), 30.4))
    rng = np.random.default_rng(11)
    units = {}
    for i in range(160):
        member = _winter_dropout(rng) if i < 60 else np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
        series, _ = level_referenced_median(_static_ground(rng, 10.0), member)
        sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
        units[f"su-{i:03d}"] = UnitSeries(
            f"su-{i:03d}", T_DAYS, series, np.full(N_EPOCHS, 0.6), sensitivity
        )
    scored = [s for step in walk_forward(units, steps) for s in step.values() if s.reason is None]
    dropout = [s.tier is Tier.watch for s in scored if int(s.unit_id[3:]) < 60]
    steady = [s.tier is Tier.watch for s in scored if int(s.unit_id[3:]) >= 60]
    assert len(dropout) > 1500
    assert np.mean(dropout) < 0.006
    assert np.mean(dropout) < np.mean(steady) + 0.004


def test_a_unit_that_starts_moving_is_followed_through_dropout() -> None:
    rng = np.random.default_rng(5)
    onset = np.clip(T_DAYS - 1000.0, 0.0, None) / 365.25 * 80.0
    series, _ = level_referenced_median(
        _static_ground(rng, 10.0) + onset[:, None], _winter_dropout(rng)
    )
    velocity = trailing_slope(T_DAYS, series, end=float(T_DAYS[-1]))
    assert velocity == pytest.approx(80.0, abs=5.0)


def test_a_pixel_mintpy_never_inverted_is_not_a_displacement_of_zero(tmp_path: Path) -> None:
    """MintPy writes exact zeros where it had nothing to invert, and keeps them through the
    corrections. Twelve of unit 1's pixels are coherent but were never inverted."""
    n = 6
    shape = (4, 10)
    labels = np.repeat(np.array([1, 1, 2, 2], dtype=np.int32)[:, None], 10, axis=1)
    series = np.tile(np.arange(n)[:, None, None] * 0.010, (1, *shape))
    series[:, :2, :6] = 0.0
    corr = np.full(shape, 0.8)
    out = build_unit_cube(
        timeseries_h5=_write_timeseries(tmp_path / "t.h5", series),
        ifgram_stack_h5=_write_stack(
            tmp_path / "i.h5", [(i, i + 1, corr) for i in range(n - 1)], n
        ),
        labels=labels,
        unit_ids=UNIT_IDS,
        los_sensitivity_signed={"su-1": 0.8, "su-2": 0.8},
        terrain_blocked=np.zeros(shape, dtype=bool),
    )
    assert out.los_mm[0, 1:].tolist() == pytest.approx([10.0, 20.0, 30.0, 40.0, 50.0])
    assert out.n_pixels_valid[0, 1:].tolist() == [8] * 5
    assert out.n_pixels_valid[1, 1:].tolist() == [20] * 5


def test_a_grid_mismatch_is_an_error_not_a_silent_crop(tmp_path: Path) -> None:
    corr = np.full(SHAPE, 0.8)
    with pytest.raises(SeracError, match="does not match"):
        build_unit_cube(
            timeseries_h5=_write_timeseries(tmp_path / "t.h5", np.zeros((2, *SHAPE))),
            ifgram_stack_h5=_write_stack(tmp_path / "i.h5", [(0, 1, corr)], 2),
            labels=np.ones((6, 7), dtype=np.int32),
            unit_ids={1: "su-1"},
            los_sensitivity_signed={"su-1": 0.8},
            terrain_blocked=np.zeros((6, 7), dtype=bool),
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
    from serac.models.watch.backtest import cube_path_number, load_series

    path = watch_cube_path(tmp_path, "test-aoi")
    write_watch_cube(cube, path, provenance={"aoi_id": "test-aoi", "path_number": 129})
    assert cube_path_number(tmp_path, "test-aoi") == 129
    assert set(load_series(tmp_path, "test-aoi")) == {"su-1", "su-2"}
    dataset = xr.open_zarr(path, consolidated=False).load()
    dataset.rename({"spatial_coherence": "temporal_coherence"}).to_zarr(
        path, mode="w", zarr_format=3, consolidated=False
    )
    with pytest.raises(SeracError, match="run `serac watch aggregate` again"):
        load_series(tmp_path, "test-aoi")
    dataset.drop_vars("terrain_blocked").to_zarr(path, mode="w", zarr_format=3, consolidated=False)
    with pytest.raises(SeracError, match="run `serac watch aggregate` again"):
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
