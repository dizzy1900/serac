"""Conditioning a bed so that it drains through faces, and reporting where it does not (gap 83)."""

from __future__ import annotations

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.models.runout.connectivity import (
    CORNERS,
    FACES,
    carve_corners,
    connectivity_report,
    corner_saddles,
    flood,
    undrained_through_faces,
)
from serac.models.runout.solver import draining_corners
from serac.models.runout.terrain import FILL_EPSILON_M, priority_flood_fill

EPS = FILL_EPSILON_M


def random_ground(seed: int, n: int = 40) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(elevation, mask, seeds)`: rough ground falling east, round a block outside the mask."""
    rng = np.random.default_rng(seed)
    x = np.arange(n)
    elevation = rng.uniform(0.0, 12.0, (n, n)) + 2.0 * (n - x)[None, :]
    mask = np.ones((n, n), dtype=bool)
    mask[12:20, 10:25] = False
    seeds = np.zeros((n, n), dtype=bool)
    seeds[:, -1] = True
    return elevation, mask, seeds


def gorge(cells: list[tuple[int, int]], shape: tuple[int, int]) -> tuple[np.ndarray, ...]:
    """A one-cell channel through `cells`, falling 1 m a cell, 100 m below everything else."""
    elevation = np.full(shape, 200.0)
    for k, cell in enumerate(cells):
        elevation[cell] = 100.0 - k
    seeds = np.zeros(shape, dtype=bool)
    seeds[cells[-1]] = True
    return elevation, np.ones(shape, dtype=bool), seeds


@pytest.mark.parametrize("neighbours", [4, 8])
@pytest.mark.parametrize("seed", range(3))
def test_the_flood_matches_priority_flood_fill(seed: int, neighbours: int) -> None:
    elevation, mask, seeds = random_ground(seed)
    filled, reached = flood(elevation, mask, seeds, EPS, neighbours=neighbours)
    reference, reached_by_eight = priority_flood_fill(elevation, mask, seeds, EPS)
    if neighbours == 8:
        assert np.array_equal(filled, reference) and np.array_equal(reached, reached_by_eight)
    else:
        assert (filled >= reference - 1e-9)[reached].all()
        assert undrained_through_faces(filled, reached, seeds) == 0


@pytest.mark.parametrize("tolerance", [0.0, 1.0])
@pytest.mark.parametrize("seed", range(6))
def test_carving_drains_every_cell_and_changes_nothing_it_does_not_report(
    seed: int, tolerance: float
) -> None:
    elevation, mask, seeds = random_ground(seed)
    before = elevation.copy()
    filled, reached = priority_flood_fill(elevation, mask, seeds, EPS)
    assert undrained_through_faces(filled, reached, seeds) > 0, "a case that needs no carving"

    bed, reached_again, cuts = carve_corners(
        elevation, mask, seeds, EPS, fill_tolerance_m=tolerance
    )
    assert np.array_equal(elevation, before)
    assert np.array_equal(reached_again, reached)
    assert undrained_through_faces(bed, reached, seeds) == 0

    # Draining through faces needs up to one more epsilon for each cell of the path
    slack = tolerance + 0.1
    assert (bed - filled)[reached].max() <= slack
    lowered = {(int(r), int(c)) for r, c in np.argwhere(reached & (bed < elevation - 1e-9))}
    listed = {(cut.row, cut.col) for cut in cuts}
    assert lowered <= listed
    assert len(listed) == len(cuts), "a cell was cut twice"
    for cut in cuts:
        assert bed[cut.row, cut.col] == pytest.approx(cut.carved_m, abs=1e-9)
        assert cut.original_m == elevation[cut.row, cut.col]
        assert cut.depth_m > 0.0


@pytest.mark.parametrize("seed", range(6))
def test_carving_twice_changes_nothing(seed: int) -> None:
    elevation, mask, seeds = random_ground(seed)
    bed, reached, _ = carve_corners(elevation, mask, seeds, EPS)
    again, reached_again, cuts = carve_corners(bed, mask, seeds, EPS)
    assert cuts == []
    assert np.array_equal(reached_again, reached)
    assert np.abs(again - bed)[reached].max() <= 1e-9


def test_a_channel_along_an_axis_is_not_cut() -> None:
    elevation, mask, seeds = gorge([(3, c) for c in range(1, 20)], (7, 21))
    bed, _, cuts = carve_corners(elevation, mask, seeds, EPS)
    assert cuts == []
    assert np.abs(bed - priority_flood_fill(elevation, mask, seeds, EPS)[0]).max() < 0.05
    assert corner_saddles(bed, mask, seeds) == []


@pytest.mark.parametrize("steps", [1, 5, 12])
def test_a_diagonal_channel_gets_one_cut_for_each_step(steps: int) -> None:
    elevation, mask, seeds = gorge([(k + 1, k + 1) for k in range(steps + 1)], (steps + 3,) * 2)
    _, _, cuts = carve_corners(elevation, mask, seeds, EPS)
    assert len(cuts) == steps
    # and it is what the default leaves to the solver's corner links
    filled, reached = priority_flood_fill(elevation, mask, seeds, EPS)
    saddles = corner_saddles(filled, reached, seeds)
    assert len(saddles) == steps
    assert {(s.row, s.col) for s in saddles} == {cut.above for cut in cuts}
    # the whole channel but its outlet is behind a sill of about 100 m, and of no more
    behind = undrained_through_faces(filled, reached, seeds, climb_m=1.0)
    assert behind > undrained_through_faces(filled, reached, seeds, climb_m=150.0) == 0


def drained(bed: np.ndarray, mask: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    """The cells with a way to a seed that never climbs, through faces and the corners a link may
    open."""
    may_open, _ = draining_corners(bed, mask, seeds)
    height, width = bed.shape
    reached = seeds & mask
    stack = [(int(r), int(c)) for r, c in np.argwhere(reached)]
    while stack:
        r, c = stack.pop()
        for dr, dc in FACES + CORNERS:
            to = (r + dr, c + dc)
            if not (0 <= to[0] < height and 0 <= to[1] < width) or reached[to] or not mask[to]:
                continue
            if dr and dc and not may_open[float(dr * dc)][min(r, to[0]), min(c, to[1])]:
                continue
            if bed[to] >= bed[r, c]:
                reached[to] = True
                stack.append(to)
    return reached


@pytest.mark.parametrize("epsilon", [0.0, EPS])
@pytest.mark.parametrize("seed", range(6))
def test_a_filled_bed_still_drains_with_its_ridges_shut(seed: int, epsilon: float) -> None:
    """With `epsilon = 0` the fill leaves flats that only a corner drains."""
    elevation, mask, seeds = random_ground(seed)
    bed, reached = flood(elevation, mask, seeds, epsilon, neighbours=8)
    _, shut = draining_corners(bed, mask, seeds)
    assert shut > 0, "a case with no ridge in it"
    assert np.array_equal(drained(bed, reached, seeds), reached)


def test_a_corner_on_a_ridge_is_shut_and_one_on_a_valley_floor_is_open() -> None:
    floor = np.eye(6, dtype=bool)
    no_way_out = np.zeros((6, 6), dtype=bool)
    everywhere = np.ones((6, 6), dtype=bool)
    valley, shut = draining_corners(np.where(floor, 0.0, 50.0), everywhere, no_way_out)
    assert shut == 0 and valley[1.0].all()

    # the crest runs along the diagonal; the ground falls away from it on both sides
    y, x = np.mgrid[:6, :6]
    ridge, shut = draining_corners(50.0 - 10.0 * np.abs(x - y), everywhere, no_way_out)
    along_the_crest = np.eye(5, dtype=bool)
    assert not ridge[-1.0][along_the_crest].any()
    assert shut == 5

    # a spur one cell thick on a level floor: the water has a way round its end
    spur = np.where((x == y) & (x < 4), 50.0, 0.0)
    around, _ = draining_corners(spur, everywhere, no_way_out)
    assert not around[-1.0][[0, 1, 2], [0, 1, 2]].any()


def test_a_corner_within_the_tolerance_is_filled_and_not_cut() -> None:
    elevation, mask, seeds = gorge([(k + 1, k + 1) for k in range(6)], (8, 8))
    elevation[elevation == 200.0] = 100.5
    _, _, cut_all = carve_corners(elevation, mask, seeds, EPS)
    bed, reached, cuts = carve_corners(elevation, mask, seeds, EPS, fill_tolerance_m=6.0)
    assert cut_all and cuts == []
    assert undrained_through_faces(bed, reached, seeds) == 0


def test_a_cell_joined_only_through_the_edge_of_the_mask_is_dropped() -> None:
    """Both cells beside the corner are outside the domain, so there is nothing to cut."""
    mask = np.eye(4, dtype=bool)
    seeds = np.zeros((4, 4), dtype=bool)
    seeds[3, 3] = True
    elevation = np.arange(16.0)[::-1].reshape(4, 4)
    assert priority_flood_fill(elevation, mask, seeds, EPS)[1].sum() == 4
    _, reached, cuts = carve_corners(elevation, mask, seeds, EPS)
    assert cuts == [] and np.array_equal(reached, seeds)


def test_the_report_adds_up() -> None:
    elevation, mask, seeds = random_ground(1)
    bed, reached, cuts = carve_corners(elevation, mask, seeds, EPS)
    n = elevation.shape[0]
    grid = GridSpec(
        aoi_id="synthetic",
        epsg=32645,
        resolution_m=30.0,
        x_min=300_000.0,
        y_min=3_000_000.0,
        x_max=300_000.0 + 30.0 * n,
        y_max=3_000_000.0 + 30.0 * n,
        width=n,
        height=n,
    )
    chainage = np.broadcast_to(np.arange(n) * 700.0, (n, n))
    report = connectivity_report(
        connectivity="carve",
        grid=grid,
        elevation_raw=elevation,
        bed=bed,
        mask=reached,
        outflow=seeds & reached,
        cuts=cuts,
        chainage_m=chainage,
        offset_m=np.zeros((n, n)),
        dem_sha256="0" * 64,
    )
    assert report["cells_undrained_through_faces"] == 0
    assert report["notches"]["shut"]["count"] == draining_corners(bed, reached, seeds)[1]
    listed = report["cuts"]["cells"]
    assert report["cuts"]["count"] == len(listed) == sum(report["cuts"]["per_10_km_of_chainage"])
    assert report["cuts"]["volume_m3"] == pytest.approx(sum(c["depth_m"] for c in listed) * 900.0)
    raised = np.maximum(bed - elevation, 0.0)[reached]
    assert report["fill"]["volume_m3"] == pytest.approx(raised.sum() * 900.0)
    assert report["fill"]["largest"][0]["raised_m"] == pytest.approx(raised.max())
    first = listed[0]
    assert first["x_m"] == grid.x_min + (first["col"] + 0.5) * 30.0
    assert first["y_m"] == grid.y_max - (first["row"] + 0.5) * 30.0
