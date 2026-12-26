"""What the bed is and how much of it is false, on small SYNTHETIC grids with known basins."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from tests.unit.models.test_runout_pipeline import _ramp_terrain

from serac.models.runout.bed_check import (
    UnaccountedOpeningError,
    alternative,
    breach,
    fingerprint,
    measure,
    refuse_unaccounted_openings,
)
from serac.models.runout.runner import terrain_fingerprint
from serac.models.runout.terrain import (
    FILL_EPSILON_M,
    CorridorTerrain,
    priority_flood_fill,
)


def _with_bed(terrain: CorridorTerrain, raw: NDArray[np.float64]) -> CorridorTerrain:
    filled, _ = priority_flood_fill(raw, terrain.domain_mask, terrain.outflow_mask, FILL_EPSILON_M)
    return dataclasses.replace(
        terrain,
        elevation_raw=raw.astype(np.float32),
        elevation=filled.astype(np.float32),
    )


@pytest.fixture
def slope(tmp_path: Path) -> CorridorTerrain:
    """Rows 14 to 25 are the corridor, sloping down to the right. The river is row 20."""
    terrain = _ramp_terrain(tmp_path)
    rows = np.arange(terrain.shape[0], dtype=np.float32)[:, None]
    offset = np.broadcast_to((rows - 20.0) * terrain.grid.resolution_m, terrain.shape).copy()
    return dataclasses.replace(terrain, offset_m=offset)


def _raw(terrain: CorridorTerrain) -> NDArray[np.float64]:
    return np.asarray(terrain.elevation_raw, dtype=np.float64).copy()


def test_two_beds_with_the_same_fill_volume_have_different_fingerprints(
    slope: CorridorTerrain,
) -> None:
    here, there = _raw(slope), _raw(slope)
    here[20, 40] -= 30.0
    there[20, 60] -= 30.0
    a, b = _with_bed(slope, here), _with_bed(slope, there)
    assert measure(a).fill_volume_m3 == pytest.approx(measure(b).fill_volume_m3, rel=1e-3)
    assert terrain_fingerprint(a) == fingerprint(a) != fingerprint(b)
    assert fingerprint(a) == fingerprint(_with_bed(slope, here))


@pytest.mark.parametrize(
    "name", ["elevation", "domain_mask", "outflow_mask", "erodible_depth", "chainage_m"]
)
def test_one_changed_cell_of_any_array_changes_the_fingerprint(
    slope: CorridorTerrain, name: str
) -> None:
    array = getattr(slope, name).copy()
    array[20, 40] = not array[20, 40] if array.dtype == bool else array[20, 40] + 0.001
    assert fingerprint(dataclasses.replace(slope, **{name: array})) != fingerprint(slope)


def test_a_carved_bed_is_not_the_filled_one_even_with_the_same_ground(
    slope: CorridorTerrain,
) -> None:
    """The solver exchanges flow differently on it, so a run on one says nothing of the other."""
    assert slope.connectivity == "links"
    carved = dataclasses.replace(slope, connectivity="carve")
    assert fingerprint(carved) != fingerprint(slope)
    assert terrain_fingerprint(carved) == fingerprint(carved)


def test_ground_outside_the_corridor_does_not_count(slope: CorridorTerrain) -> None:
    outside = slope.elevation.copy()
    outside[0, 0] = np.nan
    assert fingerprint(dataclasses.replace(slope, elevation=outside)) == fingerprint(slope)


def test_a_basin_at_the_edge_and_one_in_the_river_are_told_apart(slope: CorridorTerrain) -> None:
    area = slope.cell_area_m2
    clean = measure(slope)
    assert (clean.fill_volume_m3, clean.edge_fill_volume_m3, clean.river_fill_max_m) == (0, 0, 0)
    assert clean.acceptable

    raw = _raw(slope)
    raw[14, 40] -= 200.0  # the first row of the corridor: a side valley cut off by the edge
    edge = measure(_with_bed(slope, raw))
    assert edge.edge_fill_volume_m3 == edge.fill_volume_m3
    assert edge.fill_volume_m3 == pytest.approx(200.0 * area, rel=0.05)
    assert edge.river_fill_max_m == 0.0

    raw = _raw(slope)
    raw[20, 40] -= 30.0  # a pit in the river, well inside
    river = measure(_with_bed(slope, raw))
    assert river.edge_fill_volume_m3 == 0.0
    assert river.river_fill_max_m == pytest.approx(30.0, rel=0.2)
    assert not river.acceptable


def test_a_large_basin_counts_whole_when_one_of_its_cells_touches_the_edge(
    slope: CorridorTerrain,
) -> None:
    raw = _raw(slope)
    raw[14:18, 40:44] -= 400.0
    found = measure(_with_bed(slope, raw))
    assert found.edge_fill_volume_m3 == found.fill_volume_m3 > 16 * 300.0 * slope.cell_area_m2
    assert not found.acceptable


def test_the_alternative_bed_cuts_where_the_first_one_fills(slope: CorridorTerrain) -> None:
    raw = _raw(slope)
    raw[20, 40] -= 30.0
    filled = _with_bed(slope, raw)
    carved = alternative(filled)
    inside = slope.domain_mask
    assert (carved.elevation[inside] <= filled.elevation_raw[inside]).all()
    assert carved.elevation[20, 40] == filled.elevation_raw[20, 40]
    found = measure(carved)
    assert found.fill_volume_m3 == carved.fill_volume_m3 == 0.0 and found.river_cut_max_m > 20.0
    # and when the bed in use is the carved one, the alternative is the filled one
    again = alternative(carved)
    np.testing.assert_array_equal(again.elevation, filled.elevation)


def test_every_cell_of_a_breached_bed_drains() -> None:
    """Filling it again changes nothing, which is what draining means."""
    rng = np.random.default_rng(4)
    ground = rng.uniform(0.0, 50.0, size=(25, 30))
    mask = np.ones_like(ground, dtype=bool)
    mask[:3, :5] = False
    seeds = np.zeros_like(mask)
    seeds[10:14, -1] = True
    bed = breach(ground, mask, seeds, 1e-3)
    assert (bed <= ground).all()
    np.testing.assert_array_equal(bed[~mask], ground[~mask])
    # half the step: a path that descends by exactly one step is not raised over rounding
    refilled, reached = priority_flood_fill(bed, mask, seeds, 0.5e-3)
    assert reached[mask].all()
    np.testing.assert_allclose(refilled, bed, atol=1e-9)


# -- side outlets and added ground ---------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class OtherBed:
    """SYNTHETIC. What `terrain.bed` looks like on the branch that opens the corridor's edge."""

    side_outlet_mask: NDArray[np.bool_]
    extension_mask: NDArray[np.bool_]
    bed_id: str = "synthetic"


@dataclasses.dataclass(frozen=True)
class OpenTerrain(CorridorTerrain):
    """SYNTHETIC. `CorridorTerrain` with the field that branch adds to it."""

    bed: OtherBed | None = None


def opened(terrain: CorridorTerrain, *, side: bool = False, extended: bool = False) -> OpenTerrain:
    known = {f.name: getattr(terrain, f.name) for f in dataclasses.fields(CorridorTerrain)}
    out, added = np.zeros(terrain.shape, dtype=bool), np.zeros(terrain.shape, dtype=bool)
    out[14, 40], added[25, 50:60] = side, extended
    return OpenTerrain(**known, bed=OtherBed(out, added))


@pytest.mark.parametrize(
    ("which", "name"), [("side", "bed.side_outlet_mask"), ("extended", "bed.extension_mask")]
)
def test_a_bed_that_opens_the_corridor_is_not_acceptable(
    slope: CorridorTerrain, which: str, name: str
) -> None:
    open_bed = opened(slope, **{which: True})
    found = measure(open_bed)
    assert found.unaccounted == (name,) and not found.acceptable
    assert dataclasses.replace(found, unaccounted=()).acceptable
    with pytest.raises(UnaccountedOpeningError, match=f"{name} is set, and this code cannot"):
        refuse_unaccounted_openings(open_bed)
    # the second bed of the paired block is made from the first, and says the same
    assert measure(alternative(open_bed)).unaccounted == (name,)
    assert fingerprint(open_bed) != fingerprint(slope)


def test_a_bed_with_nothing_opened_is_as_good_as_no_bed(slope: CorridorTerrain) -> None:
    for terrain in (slope, opened(slope), dataclasses.replace(opened(slope), bed=None)):
        refuse_unaccounted_openings(terrain)
        assert measure(terrain).acceptable and fingerprint(terrain) == fingerprint(slope)


def test_two_beds_that_open_in_different_places_have_different_fingerprints(
    slope: CorridorTerrain,
) -> None:
    one, two = opened(slope, side=True), opened(slope, extended=True)
    assert one.bed is not None
    elsewhere = dataclasses.replace(
        one, bed=dataclasses.replace(one.bed, side_outlet_mask=one.bed.side_outlet_mask[:, ::-1])
    )
    assert len({fingerprint(t) for t in (one, two, elsewhere)}) == 3
