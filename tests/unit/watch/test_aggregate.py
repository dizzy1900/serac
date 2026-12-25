"""Per-unit aggregation, on fictional MintPy stacks written by the tests themselves."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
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
    MIN_SAMPLES,
    TRAILING_WINDOW_DAYS,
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


CAUSAL_VARIABLES = (
    "los_mm",
    "coherence",
    "coherence_loss",
    "n_pixels_valid",
    "n_pixels_coherent",
    "series_segment",
)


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
        for name in CAUSAL_VARIABLES:
            assert np.array_equal(
                getattr(early, name),
                getattr(full, name)[:, :end],
                equal_nan=getattr(full, name).dtype.kind == "f",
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
    t_days = np.arange(9) * 12.0
    assert level_referenced_median(values, member, t_days).los_mm.tolist() == [0.0] * 9
    moving = values + np.arange(9)[:, None] * 2.0
    out = level_referenced_median(moving, member, t_days)
    assert out.los_mm.tolist() == [2.0 * k for k in range(9)]
    assert out.segment.tolist() == [0] * 9


def test_pixels_whose_level_is_unknown_do_not_restart_the_series() -> None:
    """The six known pixels vanish before six others appear: nothing ties the two levels."""
    values = np.tile(np.repeat([0.0, 100.0], 6), (9, 1))
    member = np.zeros((9, 12), dtype=bool)
    member[:4, :6] = True
    member[5:8, 6:] = True
    member[8, :6] = True
    out = level_referenced_median(values, member, np.arange(9) * 12.0)
    assert out.los_mm[[0, 1, 2, 3, 8]].tolist() == [0.0] * 5
    assert np.isnan(out.los_mm[4:8]).all()
    assert out.n_pixels.tolist() == [6, 6, 6, 6, 0, 0, 0, 0, 6]
    assert out.segment.tolist() == [0] * 9


def test_after_a_trailing_window_without_a_value_the_series_restarts() -> None:
    """The same six pixels never come back. The restart waits until no velocity window can hold
    samples of both sides, and it brings no level over from the first one."""
    n = 60
    values = np.tile(np.repeat([0.0, 100.0], 6), (n, 1))
    member = np.zeros((n, 12), dtype=bool)
    member[:20, :6] = True
    member[24:, 6:] = True
    out = level_referenced_median(values, member, np.arange(n) * 12.0)
    assert np.isnan(out.los_mm[20:34]).all()
    assert out.segment.tolist() == [0] * 34 + [1] * 26
    assert TRAILING_WINDOW_DAYS == (34 - 19) * 12.0
    assert out.los_mm[34:].tolist() == [100.0] * 26


def test_a_restart_forgets_the_levels_of_the_pixels_that_carry_over() -> None:
    """Four pixels at 100 mm sat 50 mm above a unit that also had four at 0 mm. They return with two
    others at 100 mm, too few to carry the series on. A level kept from before would read 50 mm."""
    n = 60
    values = np.tile(np.repeat([0.0, 100.0], [4, 6]), (n, 1))
    member = np.zeros((n, 10), dtype=bool)
    member[:20, :8] = True
    member[40:, 4:] = True
    out = level_referenced_median(values, member, np.arange(n) * 12.0)
    assert out.los_mm[:20].tolist() == [50.0] * 20
    assert out.segment.tolist() == [0] * 40 + [1] * 20
    assert out.los_mm[40:].tolist() == [100.0] * 20


@pytest.mark.parametrize("gap_days", [168.0, 180.0, 360.0])
def test_a_series_goes_on_after_any_gap_if_its_own_pixels_return(gap_days: float) -> None:
    """R5: only a changed pixel set restarts a series, not a long winter. The unit crept 7 mm in
    the gap, and pixels at other levels came back with the old ones."""
    n = 60
    values = np.tile(np.repeat([0.0, 100.0], 6), (n, 1))
    values[20:] += 7.0
    member = np.zeros((n, 12), dtype=bool)
    member[:20, :6] = True
    member[20:] = True
    t_days = np.arange(n) * 12.0
    t_days[20:] += gap_days - 12.0
    out = level_referenced_median(values, member, t_days)
    assert t_days[20] - t_days[19] == gap_days
    assert out.segment.tolist() == [0] * n
    assert out.los_mm.tolist() == [0.0] * 20 + [7.0] * 40


TURNOVER_SHAPE = (10, 20)


def _turnover_cube(root: Path, n: int) -> UnitCube:
    """Unit 1 has 100 pixels. Six are coherent for 30 epochs, none for a 12-epoch winter, then
    98, of which four are from the first six. Unit 2 is coherent throughout."""
    labels = np.repeat(np.repeat([1, 2], 10)[None, :], 10, axis=0).astype(np.int32)
    pairs: list[Pair] = []
    for k in range(1, n):
        corr = np.full(TURNOVER_SHAPE, 0.8)
        if k < 42:
            corr[:, :10] = 0.05
        if k < 30:
            corr[0, :6] = 0.8
        if k >= 42:
            corr[0, 4:6] = 0.05
        pairs.append((k - 1, k, corr))
    series = np.random.default_rng(0).normal(0.0, 0.0005, (n, *TURNOVER_SHAPE))
    series[:, :, :5] += 0.050  # half of each unit sits 50 mm above the rest
    root.mkdir(parents=True, exist_ok=True)
    return build_unit_cube(
        timeseries_h5=_write_timeseries(root / "t.h5", series),
        ifgram_stack_h5=_write_stack(root / "i.h5", pairs, n),
        labels=labels,
        unit_ids=UNIT_IDS,
        los_sensitivity_signed={"su-1": 0.8, "su-2": 0.8},
        terrain_blocked=np.zeros(TURNOVER_SHAPE, dtype=bool),
    )


def _state_at(cube: UnitCube, epoch: int) -> UnitState:
    t = np.array([days_since_epoch(when) for when in cube.times])
    unit = UnitSeries(
        "su-1",
        t,
        cube.los_mm[0],
        cube.coherence[0],
        0.8,
        segment=cube.series_segment[0],
        enough_pixels=cube.n_pixels_coherent[0] >= MIN_PIXELS_PER_UNIT,
    )
    return unit_state(unit, float(t[epoch]))


def test_a_unit_whose_coherent_pixels_are_replaced_says_so_and_is_measured_again(
    tmp_path: Path,
) -> None:
    """Without the restart this unit stayed unmeasured for good, as `too_few_samples`, while 98
    of its 100 pixels were coherent."""
    n = 140
    cube = _turnover_cube(tmp_path / "full", n)
    restart = int(np.flatnonzero(cube.series_segment[0])[0])
    assert np.isnan(cube.los_mm[0, 42:restart]).all()
    assert np.isfinite(cube.los_mm[0, restart:]).all()
    assert set(cube.series_segment[1]) == {0}

    # While it waits the cube shows ground that is coherent and cannot be tied to the series.
    assert cube.n_pixels_coherent[0, restart - 1] == 98
    assert cube.n_pixels_valid[0, restart - 1] == 0
    assert _state_at(cube, restart + 10).reason is InsufficientReason.pixel_set_changed

    later = _state_at(cube, restart + 30)
    assert later.reason is None
    assert later.velocity == pytest.approx(0.0, abs=2.0)  # nothing moved: no step was read as one

    early = _turnover_cube(tmp_path / "early", restart + 5)
    assert np.array_equal(early.series_segment, cube.series_segment[:, : restart + 5])
    assert np.array_equal(early.los_mm, cube.los_mm[:, : restart + 5], equal_nan=True)


def test_coherent_epochs_that_could_not_be_tied_together_have_their_own_reason() -> None:
    n = 100
    t = np.arange(n) * 12.0
    los = np.full(n, np.nan)
    los[:20] = 0.0
    los[60:] = 40.0
    segment = np.repeat([0, 1], [60, 40]).astype(np.int32)
    unit = UnitSeries(
        "su-1",
        t,
        los,
        np.full(n, 0.7),
        0.8,
        segment=segment,
        enough_pixels=np.ones(n, dtype=bool),
    )
    assert unit_state(unit, float(t[70])).reason is InsufficientReason.pixel_set_changed
    acquisitions_missing = replace(unit, enough_pixels=np.isfinite(los))
    assert (
        unit_state(acquisitions_missing, float(t[70])).reason is InsufficientReason.too_few_samples
    )
    state = unit_state(unit, float(t[95]))
    assert state.reason is None
    assert state.velocity == pytest.approx(0.0, abs=1e-6)


def test_a_velocity_lost_to_a_changed_pixel_set_is_not_blamed_on_the_acquisitions() -> None:
    """Enough samples in two years, but the pixels with a level left 96 days ago."""
    t = np.arange(100) * 12.0
    los = np.where(np.arange(100) < 92, 0.0, np.nan)
    unit = UnitSeries("su-1", t, los, np.full(100, 0.7), 0.8, enough_pixels=np.ones(100, bool))
    state = unit_state(unit, float(t[-1]))
    assert state.n_samples >= MIN_SAMPLES
    assert state.velocity is None
    assert state.reason is InsufficientReason.pixel_set_changed
    nothing_acquired = replace(unit, enough_pixels=np.isfinite(los))
    assert unit_state(nothing_acquired, float(t[-1])).reason is InsufficientReason.too_few_samples


def test_a_tier_can_rest_on_data_up_to_96_days_old_at_a_12_day_revisit() -> None:
    """The limit R6 and the model card state: eight samples must fit in the 180-day window."""
    t = np.arange(100) * 12.0
    unit = UnitSeries("su-1", t, np.zeros(100), np.full(100, 0.7), 0.8)
    assert unit_state(unit, float(t[-1]) + 95.9).reason is None
    assert unit_state(unit, float(t[-1]) + 96.0).reason is InsufficientReason.too_few_samples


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
    assert out.n_pixels_clear.tolist() == [5, 0]
    assert out.n_pixels_total.tolist() == [10, 10]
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


def _winter_dropout(
    rng: np.random.Generator, *, share: float = 0.6, epochs: tuple[int, int] = (3, 10)
) -> np.ndarray:
    """Each winter `share` of the pixels decorrelate, each for its own number of epochs. The
    default is one to four months."""
    member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
    for year in range(N_EPOCHS // 30 + 1):
        for pixel in np.flatnonzero(rng.random(N_PIXELS) < share):
            start = year * 30 + 6 + int(rng.integers(0, 8))
            member[start : start + int(rng.integers(epochs[0], epochs[1] + 1)), pixel] = False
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
            series = level_referenced_median(values, member, T_DAYS).los_mm
            for end in T_DAYS[[-1, -10, -20, -30]]:
                velocity = trailing_slope(T_DAYS, series, end=float(end))
                assert velocity is not None
                out.append(velocity)
    assert np.std(dropping) < 1.3 * np.std(steady)


def _blackout(_: np.random.Generator) -> np.ndarray:
    """Every pixel is lost together for five months each winter."""
    return np.repeat((np.arange(N_EPOCHS) % 30 >= 12)[:, None], N_PIXELS, axis=1)


@pytest.mark.parametrize(
    ("winter", "limit"),
    [
        (_winter_dropout, 0.006),
        (partial(_winter_dropout, share=0.9, epochs=(9, 15)), 0.03),
        (_blackout, 0.05),
    ],
    ids=["60 % out", "90 % out", "all out together"],
)
def test_snow_puts_static_units_at_watch_no_more_often_than_registered(
    winter: Callable[[np.random.Generator], np.ndarray], limit: float
) -> None:
    """End to end through the scoring. Under a mild winter these units alarm about as rarely as
    steady ones; under a hard one they do so at 2 to 3 % of steps. PREREGISTRATION_v2.md (R5)
    accepts that cost and the card states it. With three epochs enough for a velocity the last case
    gave 10 %. This holds the rule to the figures; it does not say they are good."""
    steps = list(np.arange(760.0, float(T_DAYS[-1]), 30.4))
    rng = np.random.default_rng(11)
    units = {}
    for i in range(160):
        member = np.ones((N_EPOCHS, N_PIXELS), dtype=bool)
        if i < 60:
            member = winter(rng)
        series = level_referenced_median(_static_ground(rng, 10.0), member, T_DAYS).los_mm
        sensitivity = float(rng.choice([-1, 1]) * rng.uniform(0.35, 0.95))
        units[f"su-{i:03d}"] = UnitSeries(
            f"su-{i:03d}", T_DAYS, series, np.full(N_EPOCHS, 0.6), sensitivity
        )
    scored = [s for step in walk_forward(units, steps) for s in step.values() if s.reason is None]
    dropout = [s.tier is Tier.watch for s in scored if int(s.unit_id[3:]) < 60]
    steady = [s.tier is Tier.watch for s in scored if int(s.unit_id[3:]) >= 60]
    assert len(dropout) > 600
    assert np.mean(dropout) < limit
    assert np.mean(steady) < 0.003


def test_a_unit_that_starts_moving_is_followed_through_dropout() -> None:
    rng = np.random.default_rng(5)
    onset = np.clip(T_DAYS - 1000.0, 0.0, None) / 365.25 * 80.0
    series = level_referenced_median(
        _static_ground(rng, 10.0) + onset[:, None], _winter_dropout(rng), T_DAYS
    ).los_mm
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
    loaded = load_series(tmp_path, "test-aoi")
    assert set(loaded) == {"su-1", "su-2"}
    assert loaded["su-1"].clear_fraction == 1.0
    assert loaded["su-1"].segment is not None
    assert loaded["su-1"].enough_pixels is not None
    assert loaded["su-1"].enough_pixels.tolist() == [False, True, True, True, True]
    dataset = xr.open_zarr(path, consolidated=False).load()
    dataset.rename({"spatial_coherence": "temporal_coherence"}).to_zarr(
        path, mode="w", zarr_format=3, consolidated=False
    )
    with pytest.raises(SeracError, match="run `serac watch aggregate` again"):
        load_series(tmp_path, "test-aoi")
    for name in ("terrain_blocked", "series_segment", "n_pixels_coherent", "n_pixels_clear"):
        dataset.drop_vars(name).to_zarr(path, mode="w", zarr_format=3, consolidated=False)
        with pytest.raises(SeracError, match=name):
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
