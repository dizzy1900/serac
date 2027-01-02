"""Water let into a run over time (`serac.models.runout.inflow`): the volume, and exact answers.

All ground here is made up (`provenance: synthetic`) and describes no real place.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from serac.models.runout.inflow import Hydrograph, InflowSolver, Source
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.solver import VoellmySolver


def _options(bed: np.ndarray, dx: float, seconds: float, xi: float = 1000.0) -> dict[str, Any]:
    outflow = np.zeros(bed.shape, dtype=bool)
    return {
        "bed": bed,
        "domain_mask": np.ones(bed.shape, dtype=bool),
        "outflow_mask": outflow,
        "erodible_depth": np.zeros_like(bed),
        "parameters": VoellmyParameters(
            release_volume_m3=1.0,
            ice_fraction=0.0,
            release_elevation_band_m=(0.0, 1.0),
            entrainment_coefficient=0.0,
            mu=1e-6,
            xi_m_s2=xi,
        ),
        "settings": SolverSettings(
            resolution_m=dx,
            max_time_s=seconds,
            max_steps=5_000_000,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    }


def _rough(seed: int = 3, shape: tuple[int, int] = (30, 40)) -> np.ndarray:
    return np.asarray(np.random.default_rng(seed).uniform(0.0, 4.0, shape))


def test_the_integral_of_a_hydrograph_is_exact() -> None:
    graph = Hydrograph((10.0, 20.0, 50.0), (0.0, 6.0, 0.0))
    assert graph.volume_until(5.0) == 0.0
    assert graph.volume_until(10.0) == 0.0
    assert graph.volume_until(15.0) == pytest.approx(0.5 * 5.0 * 3.0)
    assert graph.volume_until(20.0) == pytest.approx(30.0)
    assert graph.volume_until(35.0) == pytest.approx(30.0 + 15.0 * (6.0 + 3.0) / 2.0)
    assert graph.volume_until(1e9) == graph.volume_m3 == pytest.approx(120.0)


@pytest.mark.parametrize(
    ("times", "discharge", "why"),
    [
        ((0.0,), (1.0,), "at least two"),
        ((0.0, 1.0), (1.0,), "at least two"),
        ((0.0, 0.0), (1.0, 1.0), "increase"),
        ((0.0, 1.0), (1.0, -1.0), "below zero"),
        ((0.0, math.nan), (1.0, 1.0), "finite"),
        ((-1.0, 1.0), (1.0, 1.0), "before the run"),
    ],
)
def test_a_hydrograph_that_makes_no_sense_is_refused(
    times: tuple[float, ...], discharge: tuple[float, ...], why: str
) -> None:
    with pytest.raises(ValueError, match=why):
        Hydrograph(times, discharge)


def test_without_a_source_nothing_changes() -> None:
    bed = _rough()
    depth = np.zeros_like(bed)
    depth[10:16, 12:20] = 5.0
    options = _options(bed, 10.0, 60.0)
    plain = VoellmySolver(**options).run(depth)
    same = InflowSolver(sources=[], **options).run(depth)
    assert plain.steps == same.steps
    np.testing.assert_array_equal(plain.final_depth, same.final_depth)
    np.testing.assert_array_equal(plain.max_speed, same.max_speed)
    np.testing.assert_array_equal(plain.arrival_time_s, same.arrival_time_s)
    assert plain.mass_balance == same.mass_balance


@pytest.mark.parametrize("compiled", [True, False])
def test_every_cubic_metre_is_there_on_rough_ground(compiled: bool) -> None:
    bed = 0.1 * _rough()
    cells = np.zeros(bed.shape, dtype=bool)
    cells[14:17, 3:6] = True
    other = np.zeros(bed.shape, dtype=bool)
    other[25, 36] = True
    first = Hydrograph((0.0, 30.0, 80.0), (100.0, 900.0, 0.0))
    second = Hydrograph((7.0, 90.0), (20.0, 20.0))
    options = _options(bed, 10.0, 120.0)
    options["outflow_mask"][:, -1] = True
    result = InflowSolver(
        sources=[Source(cells, first), Source(other, second)], compiled=compiled, **options
    ).run(np.zeros_like(bed))
    assert result.inflow_volume_m3 == pytest.approx(first.volume_m3 + second.volume_m3, rel=1e-12)
    assert abs(result.mass_balance["relative_error"]) < 1e-12
    assert result.flags.mass_error_relative == result.mass_balance["relative_error"]
    assert result.outflow_volume_m3 > 0.0
    assert not [r for r in result.flags.reasons if "mass" in r]


def test_the_compiled_step_and_the_reference_agree() -> None:
    bed = _rough(5)
    cells = np.zeros(bed.shape, dtype=bool)
    cells[10:13, 8:10] = True
    graph = Hydrograph((0.0, 20.0, 60.0), (50.0, 800.0, 10.0))
    results = [
        InflowSolver(
            sources=[Source(cells, graph)], compiled=compiled, **_options(bed, 10.0, 60.0)
        ).run(np.zeros_like(bed))
        for compiled in (True, False)
    ]
    np.testing.assert_allclose(results[0].final_depth, results[1].final_depth, atol=1e-12)


def test_rain_on_a_level_basin_stands_as_deep_as_it_fell() -> None:
    """Exact: every cell gets the same, nothing may move, and depth is volume over area."""
    bed = np.full((8, 9), 3.0)
    graph = Hydrograph((0.0, 100.0), (72.0, 0.0))
    solver = InflowSolver(
        sources=[Source(np.ones(bed.shape, dtype=bool), graph)], **_options(bed, 10.0, 150.0)
    )
    result = solver.run(np.zeros_like(bed))
    deep = 2.0 * 0.02 + graph.volume_m3 / (72 * 100.0)
    np.testing.assert_allclose(result.final_depth, deep, rtol=1e-12)
    assert result.max_speed.max() == 0.0


def test_a_steady_inflow_runs_at_normal_depth_and_its_front_at_the_speed_of_the_water() -> None:
    """Exact: far from both ends `q = h sqrt(xi h sin)`; the front of a steady flow over dry,
    sloping ground keeps its shape, so it goes at `q / h`."""
    dx, slope, xi, q = 20.0, 0.01, 1000.0, 20.0
    n = 400
    x = (np.arange(n) + 0.5) * dx
    bed = np.repeat((-slope * x)[None, :], 3, axis=0)
    angle = math.atan(slope)
    drive = math.sin(angle) - 1e-6 * math.cos(angle)
    normal = (q * q / (xi * drive)) ** (1.0 / 3.0)
    speed = q / normal
    options = _options(bed, dx, 1800.0, xi)
    options["outflow_mask"][:, -1] = True
    cells = np.zeros(bed.shape, dtype=bool)
    cells[:, 2] = True
    solver = InflowSolver(
        sources=[Source(cells, Hydrograph((0.0, 4000.0), (q * 3 * dx, q * 3 * dx)))], **options
    )
    result = solver.run(np.zeros_like(bed))
    middle = result.final_depth[1, 100:300]
    np.testing.assert_allclose(middle, normal, rtol=0.01)
    arrival = result.arrival_time_s[1]
    between = (x[320] - x[120]) / (arrival[320] - arrival[120])
    assert between == pytest.approx(speed, rel=0.03)


def test_a_source_has_to_lie_in_open_ground() -> None:
    bed = np.zeros((5, 6))
    graph = Hydrograph((0.0, 1.0), (1.0, 1.0))
    options = _options(bed, 10.0, 10.0)
    options["outflow_mask"][:, -1] = True
    with pytest.raises(ValueError, match="outlet"):
        InflowSolver(sources=[Source(options["outflow_mask"].copy(), graph)], **options)
    with pytest.raises(ValueError, match="at least one cell"):
        InflowSolver(sources=[Source(np.zeros(bed.shape, dtype=bool), graph)], **options)


def test_a_run_that_may_stop_early_is_refused() -> None:
    options = _options(np.zeros((5, 6)), 10.0, 10.0)
    options["settings"] = SolverSettings(resolution_m=10.0, max_time_s=10.0)
    with pytest.raises(ValueError, match="cut the hydrograph"):
        InflowSolver(sources=[], **options)


def test_a_source_outside_the_wet_window_is_an_error_and_not_a_smaller_flood() -> None:
    bed = np.zeros((20, 20))
    cells = np.zeros(bed.shape, dtype=bool)
    cells[2, 2] = True
    solver = InflowSolver(
        sources=[Source(cells, Hydrograph((0.0, 10.0), (5.0, 5.0)))], **_options(bed, 10.0, 10.0)
    )
    solver._window = (slice(5, 15), slice(5, 15))
    with pytest.raises(RuntimeError, match="ran dry"):
        solver._pour(np.zeros((10, 10)), 1.0)


def test_a_run_cut_off_by_its_step_limit_is_an_error() -> None:
    bed = np.zeros((5, 6))
    options = _options(bed, 10.0, 100.0)
    options["settings"] = options["settings"].model_copy(update={"max_steps": 3})
    graph = Hydrograph((0.0, 100.0), (10.0, 10.0))
    cells = np.ones(bed.shape, dtype=bool)
    with pytest.raises(RuntimeError, match="let in"):
        InflowSolver(sources=[Source(cells, graph)], **options).run(np.zeros_like(bed))


def test_the_watch_sees_the_time_and_the_window() -> None:
    bed = np.zeros((12, 12))
    cells = np.zeros(bed.shape, dtype=bool)
    cells[5, 5] = True
    seen: list[tuple[float, float]] = []

    def watch(t: float, window: Any, h: Any, hu: Any, hv: Any) -> None:
        seen.append((t, float(h.sum()) * 100.0))

    graph = Hydrograph((0.0, 50.0), (10.0, 10.0))
    solver = InflowSolver(sources=[Source(cells, graph)], watch=watch, **_options(bed, 10.0, 50.0))
    result = solver.run(np.zeros_like(bed))
    assert len(seen) == result.steps
    assert seen[-1][0] == pytest.approx(50.0)
    assert seen[-1][1] == pytest.approx(result.final_volume_m3)
