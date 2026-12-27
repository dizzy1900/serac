"""What the bed is and how much of it is false, on small SYNTHETIC grids with known basins."""

from __future__ import annotations

import dataclasses
import inspect
import shutil
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray
from tests.unit.models.test_runout_pipeline import _ramp_terrain

from serac.models.runout.bed import ConditionedBed
from serac.models.runout.bed_check import (
    MAP_FILES,
    MAP_SHA256,
    RELEASE_HEAD_M,
    UnaccountedOpeningError,
    alternative,
    breach,
    fingerprint,
    links_shut_by_side_outlets,
    map_problems,
    map_sha256,
    mapped_corridor,
    measure,
    opening_problems,
    refuse_unaccounted_openings,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.runner import terrain_fingerprint
from serac.models.runout.terrain import (
    DEFAULT_AOI,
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
    """SYNTHETIC. The parts of `bed.ConditionedBed` that say what it opens, and its name."""

    side_outlet_mask: NDArray[np.bool_]
    extension_mask: NDArray[np.bool_]
    bed_id: str = "synthetic"


def carrying(terrain: CorridorTerrain, bed: OtherBed) -> CorridorTerrain:
    return dataclasses.replace(terrain, bed=cast(ConditionedBed, bed))


def cells(terrain: CorridorTerrain, *where: Any) -> NDArray[np.bool_]:
    out = np.zeros(terrain.shape, dtype=bool)
    for at in where:
        out[at] = True
    return out


def opened(
    terrain: CorridorTerrain, *, side: bool = False, extended: bool = False
) -> CorridorTerrain:
    """A bed that names openings which the terrain does not declare."""
    out, added = np.zeros(terrain.shape, dtype=bool), np.zeros(terrain.shape, dtype=bool)
    out[14, 40], added[25, 50:60] = side, extended
    return carrying(terrain, OtherBed(out, added))


@pytest.fixture
def downriver(slope: CorridorTerrain) -> CorridorTerrain:
    """The same slope, 10 km down the river, where no release starts."""
    return dataclasses.replace(slope, chainage_m=slope.chainage_m + np.float32(10_000.0))


def with_side_valley(terrain: CorridorTerrain) -> CorridorTerrain:
    """Five rows of added ground beside the corridor, 60 m lower, open sideways at their end."""
    added = cells(terrain, np.s_[26:31, 30:90])
    ground = np.where(added, terrain.elevation - 60.0, terrain.elevation).astype(np.float32)
    return dataclasses.replace(
        terrain,
        elevation=ground,
        elevation_raw=ground,
        domain_mask=terrain.domain_mask | added,
        extension_mask=added,
        side_outlet_mask=cells(terrain, np.s_[26:31, 89]),
    )


@pytest.mark.parametrize(
    ("which", "name"), [("side", "bed.side_outlet_mask"), ("extended", "bed.extension_mask")]
)
def test_a_bed_with_openings_that_the_terrain_does_not_declare_is_refused(
    slope: CorridorTerrain, which: str, name: str
) -> None:
    open_bed = opened(slope, **{which: True})
    found = measure(open_bed)
    assert len(found.problems) == 1 and not found.acceptable
    assert dataclasses.replace(found, problems=()).acceptable
    with pytest.raises(UnaccountedOpeningError, match=f"{name} is set, and the masks that"):
        refuse_unaccounted_openings(open_bed)
    # the second bed of the paired block is made from the first, and says the same
    assert measure(alternative(open_bed)).problems == found.problems
    assert fingerprint(open_bed) != fingerprint(slope)


def test_a_bed_that_declares_its_openings_is_measured(slope: CorridorTerrain) -> None:
    corridor = slope.domain_mask
    ground = with_side_valley(slope)
    found = measure(ground, corridor)
    assert found.problems == () and found.acceptable
    assert (found.side_outlet_cells, found.added_cells, found.links_shut) == (5, 300, 0)
    refuse_unaccounted_openings(ground)
    # the same bed as `build_terrain` hands it over
    side, added = ground.side_outlet_mask, ground.extension_mask
    assert side is not None and added is not None
    handed = carrying(ground, OtherBed(side, added))
    assert measure(handed, corridor).acceptable
    # and one that differs from what it hands over by a single cell
    fewer = side.copy()
    fewer[26, 89] = False
    handed = carrying(ground, OtherBed(fewer, added))
    assert "bed.side_outlet_mask is set" in measure(handed, corridor).problems[0]


def test_ground_that_was_added_in_silence_is_found_by_the_map(downriver: CorridorTerrain) -> None:
    corridor, ground = downriver.domain_mask, with_side_valley(downriver)
    silent = dataclasses.replace(ground, extension_mask=None)
    assert opening_problems(silent) == []  # the terrain alone cannot tell
    [found] = opening_problems(silent, corridor)
    assert found.startswith("300 cells of the domain lie outside the mapped corridor")
    assert not measure(silent, corridor).acceptable

    assert ground.extension_mask is not None
    more = ground.extension_mask | cells(ground, (25, 40))
    [found] = opening_problems(dataclasses.replace(ground, extension_mask=more), corridor)
    assert found.startswith("1 cells of the mapped corridor are declared as added")


def test_false_ground_is_not_hidden_by_leaving_it_out(slope: CorridorTerrain) -> None:
    """A basin at the edge that is walled off instead of filled (amendment 12)."""
    corridor = slope.domain_mask
    raw = _raw(slope)
    raw[14:18, 40:44] -= 400.0
    filled = _with_bed(slope, raw)
    assert not measure(filled, corridor).acceptable
    walled = dataclasses.replace(filled, domain_mask=corridor & ~cells(slope, np.s_[14:18, 40:44]))
    found = measure(walled, corridor)
    assert found.edge_fill_volume_m3 == 0.0 and not found.acceptable
    [said] = found.problems
    assert said.startswith("16 cells of the mapped corridor are not in the domain")


def test_a_river_cut_short_does_not_end_at_its_own_outlets(slope: CorridorTerrain) -> None:
    corridor = slope.domain_mask
    kept = corridor & (np.arange(slope.shape[1]) < 60)
    outlets = kept & (np.arange(slope.shape[1]) == 59)
    short = dataclasses.replace(slope, domain_mask=kept, outflow_mask=outlets)
    assert opening_problems(short) == []  # the terrain alone cannot tell
    ends, missing = opening_problems(short, corridor)
    assert ends.startswith("12 downstream outlets are not at the end of the river")
    assert missing.startswith("720 cells of the mapped corridor are not in the domain")
    # three cells of the end is near enough, four is not
    for column, wrong in ((116, 0), (115, 1)):
        late = corridor & (np.arange(slope.shape[1]) == column)
        assert len(opening_problems(dataclasses.replace(slope, outflow_mask=late), corridor)) == (
            wrong
        )


def test_the_map_is_the_one_the_code_names(repo_root: Path, tmp_path: Path) -> None:
    """The real map, on empty ground: only the grid matters here."""
    from serac.models.runout.terrain import coarsen_grid, crop_grid_to_mask
    from serac.pipelines.grid import grid_path, load_grid

    assert map_sha256(repo_root) == MAP_SHA256
    slope = _ramp_terrain(tmp_path)
    whole = coarsen_grid(load_grid(grid_path(repo_root / "data", DEFAULT_AOI)), 2)
    corridor = mapped_corridor(repo_root, dataclasses.replace(slope, grid=whole))
    tight = crop_grid_to_mask(whole, corridor, margin_cells=0)
    assert map_problems(repo_root, dataclasses.replace(slope, grid=tight)) == []
    short = tight.model_copy(
        update={"width": tight.width - 1, "x_max": tight.x_max - tight.resolution_m}
    )
    on_short = dataclasses.replace(slope, grid=short)
    assert map_problems(repo_root, on_short) == ["the mapped corridor runs off the grid of the bed"]

    copy = tmp_path / "data" / "aoi" / DEFAULT_AOI
    copy.mkdir(parents=True)
    for name in MAP_FILES:
        shutil.copy(repo_root / "data" / "aoi" / DEFAULT_AOI / name, copy / name)
    on_tight = dataclasses.replace(slope, grid=tight)
    assert map_problems(tmp_path, on_tight) == []
    for name in MAP_FILES:
        text = (copy / name).read_text(encoding="utf-8")
        (copy / name).write_text(text + "\n", encoding="utf-8")
        [said] = map_problems(tmp_path, on_tight)
        assert said.startswith("the map in data/aoi is ")
        (copy / name).write_text(text, encoding="utf-8")


def test_fill_above_ground_that_was_lowered_first_is_not_counted_and_the_cut_is_said(
    slope: CorridorTerrain,
) -> None:
    """A known limit of L11 (amendment 12): a cut of 50 m filled by 40 m is a cut of 10 m."""
    ground = slope.elevation - np.where(cells(slope, np.s_[20, 40:50]), 10.0, 0.0)
    found = measure(dataclasses.replace(slope, elevation=ground.astype(np.float32)))
    assert found.acceptable and found.river_fill_max_m == 0.0
    assert found.river_cut_max_m == pytest.approx(10.0, abs=1e-3)


def test_a_side_outlet_called_a_downstream_one_is_refused(downriver: CorridorTerrain) -> None:
    """What left there would count as having passed the end of the river."""
    outlets = downriver.outflow_mask | cells(downriver, (14, 60))
    [found] = opening_problems(dataclasses.replace(downriver, outflow_mask=outlets))
    assert found.startswith("1 downstream outlets are not at the end of the river")


@pytest.mark.parametrize(
    ("at", "says"),
    [
        ((14, 60), None),
        ((16, 60), "not at the edge of the domain"),
        ((18, 60), "within 90 m of the centreline"),
    ],
)
def test_where_a_side_outlet_may_lie(
    downriver: CorridorTerrain, slope: CorridorTerrain, at: tuple[int, int], says: str | None
) -> None:
    ground = dataclasses.replace(downriver, side_outlet_mask=cells(downriver, at))
    found = opening_problems(ground, downriver.domain_mask)
    assert found == [] if says is None else any(says in p for p in found)
    # the same place at the head of the river, where a release may start
    head = dataclasses.replace(slope, side_outlet_mask=cells(slope, at))
    assert any("where a release may start" in p for p in opening_problems(head))


def test_a_release_may_start_as_far_down_as_the_release_says() -> None:
    assert inspect.signature(emplace_release).parameters["head_length_m"].default == RELEASE_HEAD_M


@pytest.mark.parametrize(("river_row", "beside"), [(20, 0), (15, 1)])
def test_a_link_that_a_side_outlet_shuts_is_counted_and_beside_the_river_refused(
    downriver: CorridorTerrain, river_row: int, beside: int
) -> None:
    """A diagonal channel at the edge whose upper cell is level with an outlet on its other side."""
    ground = np.full(downriver.shape, 100.0, dtype=np.float32)
    ground[14, 60], ground[14, 61], ground[15, 62] = 50.0, 50.0, 40.0
    rows = np.arange(ground.shape[0], dtype=np.float32)[:, None]
    offset = np.broadcast_to((rows - river_row) * 30.0, ground.shape).copy()
    bed = dataclasses.replace(downriver, elevation=ground, elevation_raw=ground, offset_m=offset)
    assert links_shut_by_side_outlets(bed) == (0, 0)
    outlet = dataclasses.replace(bed, side_outlet_mask=cells(bed, (14, 60)))
    assert links_shut_by_side_outlets(outlet) == (1, beside)
    assert measure(outlet).links_shut == 1
    said = [p for p in opening_problems(outlet) if "corner links" in p]
    assert len(said) == beside


def test_false_ground_is_not_hidden_by_declaring_it_added(slope: CorridorTerrain) -> None:
    ground = with_side_valley(slope)
    deep = _raw(ground)
    deep[30, 50:60] -= 100.0
    filled = dataclasses.replace(ground, elevation_raw=deep.astype(np.float32))
    found = measure(filled, slope.domain_mask)
    assert found.problems == () and not found.acceptable
    assert found.edge_fill_volume_m3 == pytest.approx(10 * 100.0 * ground.cell_area_m2)


def test_the_alternative_of_an_open_bed_drains_by_its_side_outlets_too(
    slope: CorridorTerrain,
) -> None:
    ground = with_side_valley(slope)
    raw = _raw(ground)
    raw[28, 60] -= 30.0
    outlets = ground.outflow_mask | with_side_valley(slope).side_outlet_mask
    filled, _ = priority_flood_fill(raw, ground.domain_mask, outlets, FILL_EPSILON_M)
    bed = dataclasses.replace(
        ground, elevation_raw=raw.astype(np.float32), elevation=filled.astype(np.float32)
    )
    other = alternative(bed)
    np.testing.assert_array_equal(other.side_outlet_mask, bed.side_outlet_mask)
    river = slope.domain_mask
    np.testing.assert_array_equal(other.elevation[river], bed.elevation[river])
    assert other.elevation[28, 60] == bed.elevation_raw[28, 60] < bed.elevation[28, 60]


def test_a_bed_with_nothing_opened_is_as_good_as_no_bed(slope: CorridorTerrain) -> None:
    named = opened(slope)
    for terrain in (slope, named, dataclasses.replace(named, bed=None)):
        refuse_unaccounted_openings(terrain)
        assert measure(terrain).acceptable
    assert fingerprint(dataclasses.replace(named, bed=None)) == fingerprint(slope)


def test_the_fingerprint_names_the_river_bed(slope: CorridorTerrain) -> None:
    """Two beds can alter nothing on some ground, and a run still says which one it was for."""
    nothing = np.zeros(slope.shape, dtype=bool)
    beds = [carrying(slope, OtherBed(nothing, nothing, name)) for name in ("one", "two")]
    assert len({fingerprint(t) for t in (slope, *beds)}) == 3


def test_two_beds_that_open_in_different_places_have_different_fingerprints(
    slope: CorridorTerrain,
) -> None:
    one, two = opened(slope, side=True), opened(slope, extended=True)
    assert one.bed is not None
    elsewhere = carrying(slope, OtherBed(one.bed.side_outlet_mask[:, ::-1], one.bed.extension_mask))
    assert len({fingerprint(t) for t in (one, two, elsewhere)}) == 3
