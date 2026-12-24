"""Paths, energy lines, blocks and scaling laws on ground simple enough to solve on paper."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from serac.benchmark import baselines as bl
from serac.benchmark.packs import Basis, Interval, Release
from serac.benchmark.profile import (
    FlowPath,
    drainage,
    energy_line_stop,
    fill_down_path,
    read_path,
    sliding_block_arrival_s,
    trace,
    write_path,
)
from serac.models.runout.params import GRAVITY


def ramp_and_flat(slope: float = 0.5, ramp_m: float = 2000.0) -> FlowPath:
    s = np.linspace(0, 20_000, 4001)
    return FlowPath(s, np.where(s < ramp_m, slope * (ramp_m - s), 0.0))


def release(low: float, high: float) -> Release:
    top = Interval(low=0, high=0, unit="m", basis=Basis.design)
    volume = Interval(low=low, high=high, unit="m3", basis=Basis.design)
    return Release(volume_m3=volume, rock_fraction=None, top_elevation_m=top, missing="test")


def test_the_energy_line_stops_where_drop_over_length_says() -> None:
    stop = energy_line_stop(ramp_and_flat(), 0.2)  # 1,000 m of drop at a slope of 0.2
    assert stop.chainage_m == pytest.approx(5000.0)
    assert not stop.beyond_path
    assert energy_line_stop(ramp_and_flat(), 0.04).beyond_path
    assert energy_line_stop(ramp_and_flat(), 0.6).chainage_m == 0.0


def test_the_block_accelerates_uniformly_on_a_plane() -> None:
    slope, friction, distance = 0.5, 0.2, 1500.0
    theta = math.atan(slope)
    along = distance / math.cos(theta)
    # the energy line falls `friction` per horizontal metre, which is mu g cos(theta) along slope
    acceleration = GRAVITY * (math.sin(theta) - friction * math.cos(theta))
    expected = math.sqrt(2 * along / acceleration)
    assert sliding_block_arrival_s(ramp_and_flat(), friction, distance) == pytest.approx(expected)


def test_a_block_that_stops_short_never_arrives() -> None:
    assert sliding_block_arrival_s(ramp_and_flat(), 0.2, 4900.0) < math.inf
    assert sliding_block_arrival_s(ramp_and_flat(), 0.2, 5100.0) == math.inf


def valley(rows: int = 200, cols: int = 81, cell: float = 30.0) -> np.ndarray:
    y, x = np.arange(rows) * cell, np.abs(np.arange(cols) - cols // 2) * cell
    return np.asarray(1000.0 - 0.1 * y[:, None] + 0.2 * x[None, :], dtype=np.float64)


def test_tracing_follows_the_valley_and_fills_a_pit() -> None:
    dem = valley()
    dem[100, 40] -= 50.0
    drain = drainage(dem)
    traced = trace(drain, (5, 20), 30.0)
    assert (traced.cols[-50:] == 40).all()
    assert (np.diff(traced.profile.elevation_m) <= 1e-9).all()
    assert drain.filled[100, 40] == pytest.approx(dem[101, 40])


def test_a_diagonal_path_is_measured_as_the_line_it_stands_for() -> None:
    row, col = np.mgrid[0:120, 0:120]
    dem = 1000.0 - 3.0 * row - 1.0 * col  # steepest descent on the plane is not a grid direction
    traced = trace(drainage(dem.astype(np.float64)), (2, 2), 30.0)
    ends = math.hypot(traced.rows[-1] - 2, traced.cols[-1] - 2) * 30.0
    assert traced.profile.length_m == pytest.approx(ends, rel=0.02)


def test_a_path_survives_being_written_and_read(tmp_path: Path) -> None:
    traced = trace(drainage(valley()), (5, 20), 30.0)
    write_path(tmp_path / "p.csv", traced, 1000.0, 9000.0, 30.0)
    back = read_path(tmp_path / "p.csv", 1000.0, 9000.0, 30.0)
    assert (back.rows == traced.rows).all() and (back.cols == traced.cols).all()
    assert back.profile.chainage_m == pytest.approx(traced.profile.chainage_m, abs=0.006)
    assert back.x_cells == pytest.approx(traced.x_cells, abs=0.002)


def test_area_filling_uses_the_section_and_stops_at_the_area() -> None:
    dem = valley()
    traced = trace(drainage(dem), (3, 40), 30.0)
    # a V with sides of 0.2 holding A is sqrt(A / 0.2) either side of the middle
    wet = fill_down_path(dem, traced, 30.0, cross_section_m2=18_000.0, planimetric_m2=1.8e6)
    widths = wet.sum(axis=1)[wet.any(axis=1)] * 30.0
    assert np.median(widths) == pytest.approx(2 * math.sqrt(18_000 / 0.2), abs=60.0)
    assert wet.sum() * 900.0 == pytest.approx(1.8e6, rel=0.02)


def test_the_published_laws_are_the_published_laws() -> None:
    assert bl.lucas_tangent(9.3e6) == pytest.approx(9.3e6**-0.0774)
    assert math.degrees(math.atan(bl.lucas_tangent(9.3e6))) == pytest.approx(16, abs=0.5)
    assert bl.b3_planimetric_m2(1e6) == pytest.approx(200_000.0)
    assert bl.b3_cross_section_m2(1e6) == pytest.approx(2_000.0)


def test_the_regression_recovers_a_law_it_is_given() -> None:
    v = np.array([1e6, 3e6, 1e7, 5e7, 1e8])
    exact = bl.LogLogFit.fit(v, 4.0 * v**-0.2)
    assert exact.slope == pytest.approx(-0.2)
    assert exact.tangent_quantiles(2e7) == pytest.approx(np.full(201, 4.0 * 2e7**-0.2))
    noisy = bl.LogLogFit.fit(v, 4.0 * v**-0.2 * np.array([1.2, 0.9, 1.1, 0.8, 1.05]))
    slope, intercept = np.polyfit(np.log(v), np.log(4.0 * v**-0.2 * [1.2, 0.9, 1.1, 0.8, 1.05]), 1)
    assert (noisy.slope, noisy.intercept) == pytest.approx((slope, intercept))
    with pytest.raises(ValueError, match="three sites"):
        bl.LogLogFit.fit(v[:2], v[:2])


def test_reach_and_arrival_baselines_agree_with_the_path() -> None:
    path = ramp_and_flat()
    v = np.array([1e6, 3e6, 1e7, 5e7, 1e8])
    fit = bl.LogLogFit.fit(v, np.full(5, 0.2))
    b2 = bl.b2_reach_km(path, release(9e6, 11e6), fit)
    assert b2.forecast.quantile(0.5) == pytest.approx(5.0)
    assert b2.beyond_path_share == 0.0
    arrival = bl.b4_arrival_s(path, release(9e6, 11e6), fit, 1500.0)
    assert arrival.quantile(0.5) == pytest.approx(sliding_block_arrival_s(path, 0.2, 1500.0))
    even = bl.b5_arrival_s(np.full(5, 40.0), 8000.0)
    assert even.quantile(0.9) == pytest.approx(200.0)
