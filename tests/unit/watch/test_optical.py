"""The orientation-correlation tracker, on fictional images with shifts we imposed ourselves."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.crs import CRS
from rasterio.transform import Affine

from serac.models.watch.optical import (
    NOT_AUTORIFT,
    ChipMatch,
    NoiseFloor,
    aggregate_to_units,
    match_chip,
    measure_noise_floor,
    orientation_image,
    track_pair,
)

RNG = np.random.default_rng(4242)


def _texture(shape: tuple[int, int] = (128, 128)) -> np.ndarray:
    """Smooth random texture: correlatable, but with no preferred direction."""
    from scipy import ndimage

    return ndimage.gaussian_filter(RNG.normal(0.0, 1.0, size=shape), sigma=2.0)


def _shift(image: np.ndarray, dy: int, dx: int) -> np.ndarray:
    return np.roll(np.roll(image, dy, axis=0), dx, axis=1)


def test_orientation_image_is_unit_magnitude_where_there_is_a_gradient() -> None:
    image = _texture((32, 32))
    orientation = orientation_image(image)
    magnitude = np.abs(orientation)
    assert np.allclose(magnitude[magnitude > 0], 1.0)


def test_orientation_image_of_a_constant_field_is_all_zero() -> None:
    assert not np.any(orientation_image(np.ones((16, 16))))


def test_orientation_is_invariant_to_a_brightness_scaling_and_offset() -> None:
    """The reason for using orientation at all: a sunnier scene must still correlate."""
    image = _texture((64, 64))
    brighter = 3.7 * image + 120.0
    assert np.allclose(orientation_image(image), orientation_image(brighter), atol=1e-9)


@pytest.mark.parametrize(("dy", "dx"), [(0, 0), (2, 3), (-4, 1), (5, -5)])
def test_match_chip_recovers_an_integer_shift(dy: int, dx: int) -> None:
    reference = _texture((64, 64))
    secondary = _shift(reference, dy, dx)
    found_dx, found_dy, quality = match_chip(reference, secondary)
    assert found_dx == pytest.approx(dx, abs=0.35)
    assert found_dy == pytest.approx(dy, abs=0.35)
    assert quality > 0


def test_match_chip_reports_zero_displacement_for_identical_chips() -> None:
    reference = _texture((64, 64))
    dx, dy, quality = match_chip(reference, reference.copy())
    assert (dx, dy) == pytest.approx((0.0, 0.0), abs=1e-9)
    assert quality > 0


def test_match_chip_on_featureless_chips_returns_zero_and_no_quality() -> None:
    flat = np.ones((32, 32))
    assert match_chip(flat, flat) == (0.0, 0.0, 0.0)


def test_match_chip_rejects_mismatched_or_tiny_chips() -> None:
    with pytest.raises(ValueError, match="same shape"):
        match_chip(np.zeros((8, 8)), np.zeros((9, 9)))
    with pytest.raises(ValueError, match="at least 4x4"):
        match_chip(np.zeros((3, 3)), np.zeros((3, 3)))


def test_track_pair_finds_the_same_shift_in_every_chip() -> None:
    reference = _texture((160, 160))
    secondary = _shift(reference, 3, -2)
    matches = track_pair(reference, secondary, chip_px=32, step_px=32, max_shift_px=8)
    assert len(matches) == 25
    good = [m for m in matches if m.quality > 0.1]
    assert len(good) >= 20
    assert np.median([m.dx_px for m in good]) == pytest.approx(-2, abs=0.5)
    assert np.median([m.dy_px for m in good]) == pytest.approx(3, abs=0.5)


def test_track_pair_rejects_mismatched_scenes() -> None:
    with pytest.raises(ValueError, match="share a shape"):
        track_pair(np.zeros((32, 32)), np.zeros((64, 64)))


# -- noise floor ---------------------------------------------------------------------------


def test_noise_floor_is_measured_on_stable_ground_only() -> None:
    stable = np.zeros((100, 100), dtype=bool)
    stable[:50, :] = True
    matches = [ChipMatch(row=10, col=c, dx_px=0.1, dy_px=0.0, quality=1.0) for c in range(10)]
    matches += [ChipMatch(row=80, col=c, dx_px=9.0, dy_px=0.0, quality=1.0) for c in range(10)]
    floor = measure_noise_floor(matches, stable, pixel_m=10.0)
    assert floor.n_stable_chips == 10
    assert floor.median_abs_displacement_m == pytest.approx(1.0)


def test_noise_floor_is_nan_when_there_is_no_stable_ground_rather_than_zero() -> None:
    floor = measure_noise_floor(
        [ChipMatch(row=1, col=1, dx_px=1.0, dy_px=1.0, quality=1.0)],
        np.zeros((10, 10), dtype=bool),
        pixel_m=10.0,
    )
    assert floor.n_stable_chips == 0
    assert np.isnan(floor.median_abs_displacement_m)
    assert not floor.is_significant(1e6), "nothing is significant against an unmeasured floor"


def test_displacement_below_the_floor_is_reported_as_not_significant() -> None:
    labels = np.zeros((40, 40), dtype=np.int32)
    labels[:20, :] = 1
    labels[20:, :] = 2
    floor = NoiseFloor(median_abs_displacement_m=5.0, p95_abs_displacement_m=8.0, n_stable_chips=50)
    matches = [ChipMatch(row=5, col=c, dx_px=0.2, dy_px=0.0, quality=1.0) for c in range(6)]
    matches += [ChipMatch(row=30, col=c, dx_px=2.0, dy_px=0.0, quality=1.0) for c in range(6)]
    units = aggregate_to_units(matches, labels, {1: "su-1", 2: "su-2"}, 10.0, floor)
    assert units["su-1"]["displacement_m"] == pytest.approx(2.0)
    assert units["su-1"]["significant"] is False
    assert "noise floor" in units["su-1"]["reason"]
    assert units["su-2"]["displacement_m"] == pytest.approx(20.0)
    assert units["su-2"]["significant"] is True


def test_a_unit_with_too_few_good_chips_gets_no_displacement() -> None:
    labels = np.ones((20, 20), dtype=np.int32)
    floor = NoiseFloor(1.0, 2.0, 10)
    matches = [ChipMatch(row=5, col=5, dx_px=1.0, dy_px=0.0, quality=1.0)]
    units = aggregate_to_units(matches, labels, {1: "su-1"}, 10.0, floor)
    assert units["su-1"]["displacement_m"] is None
    assert units["su-1"]["significant"] is False


def test_low_quality_chips_are_discarded_before_aggregation() -> None:
    labels = np.ones((20, 20), dtype=np.int32)
    floor = NoiseFloor(0.5, 1.0, 10)
    matches = [ChipMatch(row=r, col=5, dx_px=50.0, dy_px=0.0, quality=0.001) for r in range(10)]
    units = aggregate_to_units(matches, labels, {1: "su-1"}, 10.0, floor)
    assert units["su-1"]["displacement_m"] is None


def test_the_module_says_it_is_not_autorift() -> None:
    assert "NOT autoRIFT" in NOT_AUTORIFT
    assert "ITS_LIVE" in NOT_AUTORIFT


def test_a_peak_on_the_search_boundary_is_failed_not_reported() -> None:
    """A displacement at the search radius cannot be told from one beyond it, so it fails.

    This is also what protects against a decorrelated chip, whose "peak" is just the largest
    value of a flat noise field and piles up at the window boundary.
    """
    reference = _texture((64, 64))
    at_search_radius = _shift(reference, 0, 4)
    assert match_chip(reference, at_search_radius, max_shift_px=4) == (0.0, 0.0, 0.0)


def test_a_pure_noise_pair_is_failed_rather_than_given_a_displacement() -> None:
    a, b = _texture((64, 64)), _texture((64, 64))
    dx, dy, quality = match_chip(a, b, max_shift_px=2)
    if quality > 0:
        # Not on the boundary: then it must at least be a small displacement, not the radius.
        assert max(abs(dx), abs(dy)) < 2.0
    else:
        assert (dx, dy) == (0.0, 0.0)


def test_a_shift_inside_the_search_radius_still_reports() -> None:
    reference = _texture((64, 64))
    dx, dy, quality = match_chip(reference, _shift(reference, 0, 2), max_shift_px=4)
    assert dx == pytest.approx(2, abs=0.35)
    assert dy == pytest.approx(0, abs=0.35)
    assert quality > 0


def test_a_heavy_tailed_stable_sample_is_flagged() -> None:
    assert NoiseFloor(
        median_abs_displacement_m=3.0, p95_abs_displacement_m=80.0, n_stable_chips=500
    ).heavy_tailed
    assert not NoiseFloor(
        median_abs_displacement_m=3.0, p95_abs_displacement_m=9.0, n_stable_chips=500
    ).heavy_tailed


def test_an_unmeasurable_floor_counts_as_heavy_tailed() -> None:
    assert NoiseFloor(float("nan"), float("nan"), 0).heavy_tailed


def test_a_zero_median_floor_is_flagged_degenerate() -> None:
    """A zero floor makes the significance test vacuous, whatever produced it."""
    floor = NoiseFloor(
        median_abs_displacement_m=0.0, p95_abs_displacement_m=2.0, n_stable_chips=6000
    )
    assert floor.degenerate
    assert floor.heavy_tailed
    assert floor.is_significant(0.001)


def test_a_healthy_floor_is_neither_degenerate_nor_heavy_tailed() -> None:
    floor = NoiseFloor(
        median_abs_displacement_m=2.0, p95_abs_displacement_m=6.0, n_stable_chips=600
    )
    assert not floor.degenerate
    assert not floor.heavy_tailed


# -- no data is not zero displacement ------------------------------------------------------


def _write_band(path: Path, dn: np.ndarray, transform: Affine) -> Path:
    profile = {
        "driver": "GTiff",
        "dtype": "uint16",
        "count": 1,
        "width": dn.shape[1],
        "height": dn.shape[0],
        "crs": CRS.from_epsg(32645),
        "transform": transform,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(dn.astype(np.uint16), 1)
    return path


def test_ground_outside_the_tile_or_at_dn_zero_is_nan_not_a_dark_pixel(tmp_path: Path) -> None:
    """The AOI is larger than one Sentinel-2 tile; what the tile does not image has no value.

    The scene covers the northern 64 rows of a 128-row tracking grid, and its own first 16
    columns are DN 0, which is the L2A no-data value.
    """
    from serac.models.watch.optical_io import read_tracking_band

    transform = Affine(10.0, 0.0, 300_000.0, 0.0, -10.0, 3_200_000.0)
    dn = np.full((64, 128), 1500)
    dn[:, :16] = 0
    path = _write_band(tmp_path / "B03.tif", dn, transform)
    band = read_tracking_band(path, transform, CRS.from_epsg(32645), (128, 128))
    assert np.isnan(band[64:, :]).all()
    assert np.isnan(band[:, :16]).all()
    assert (band[:64, 16:] == 1500.0).all()


def test_a_half_covered_scene_has_the_noise_floor_of_its_covered_half(tmp_path: Path) -> None:
    """The defect behind the published 0.0 m Langtang floor, end to end on fictional scenes.

    With the uncovered half filled with zeros every chip there "matched" at exactly zero, and
    once they outnumbered the imaged chips the median floor was 0.0 m whatever the imagery
    showed.
    """
    from serac.models.watch.optical_io import read_tracking_band

    transform = Affine(10.0, 0.0, 300_000.0, 0.0, -10.0, 3_200_000.0)
    terrain = _texture((160, 160))
    noise = [2000 + 400 * terrain + 60 * _texture((160, 160)) for _ in range(2)]
    paths = [_write_band(tmp_path / f"{i}.tif", dn, transform) for i, dn in enumerate(noise)]
    crs = CRS.from_epsg(32645)

    def floor(rows: int) -> NoiseFloor:
        a, b = (read_tracking_band(p, transform, crs, (rows, 160)) for p in paths)
        return measure_noise_floor(track_pair(a, b), np.ones((rows, 160), dtype=bool), 10.0)

    covered, mostly_uncovered = floor(160), floor(480)
    assert covered.median_abs_displacement_m > 0.0
    assert mostly_uncovered == covered


def test_failed_matches_do_not_enter_the_noise_floor() -> None:
    """`match_chip` returns (0, 0, 0) when it fails; that is a failure, not a still pixel."""
    stable = np.ones((20, 20), dtype=bool)
    failed = [ChipMatch(row=1, col=c, dx_px=0.0, dy_px=0.0, quality=0.0) for c in range(12)]
    good = [ChipMatch(row=2, col=c, dx_px=0.2, dy_px=0.0, quality=1.0) for c in range(5)]
    floor = measure_noise_floor(failed + good, stable, pixel_m=10.0)
    assert floor.n_stable_chips == 5
    assert floor.median_abs_displacement_m == pytest.approx(2.0)
