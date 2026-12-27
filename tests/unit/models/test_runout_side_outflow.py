"""Water that leaves the corridor sideways, and ground added beside it.

All ground and water here are synthetic, built in-process. What leaves by a side outlet is counted
apart from what leaves at the downstream end, and added ground never speaks for the river.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_pipeline import _ramp_terrain
from tests.unit.models.test_runout_solver_compiled import Case, assert_same
from tests.unit.models.test_runout_valley import _valley

from serac.models.runout.driver import INDEX_FILENAME
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.release import emplace_release
from serac.models.runout.runner import RunoutRunner, reduce_to_corridor, terrain_fingerprint
from serac.models.runout.solver import F64, RunFlags, RunResult
from serac.models.runout.summary import summarise_ensemble
from serac.models.runout.terrain import (
    CONDITIONING_ASSUMPTION,
    OPEN_CONDITIONING_ASSUMPTION,
    CorridorTerrain,
)


def _case(bed: F64, depth: F64, *, outflow: Any, side: Any, seconds: float, **more: Any) -> Case:
    zero = np.zeros(bed.shape)
    return Case(
        bed=bed,
        mask=more.pop("mask", np.ones(bed.shape, dtype=bool)),
        outflow=outflow,
        side=side,
        depth=depth,
        hu=more.pop("hu", zero),
        hv=more.pop("hv", zero),
        mu=more.pop("mu", 0.01),
        erosion=0.0,
        settings={"max_time_s": seconds},
        **more,
    )


def _sideways(result: RunResult) -> float:
    assert result.lateral_outflow_volume_m3 is not None
    return result.lateral_outflow_volume_m3


def _cells(shape: tuple[int, ...], *where: Any) -> Any:
    out = np.zeros(shape, dtype=bool)
    for at in where:
        out[at] = True
    return out


# -- the solver --------------------------------------------------------------------------------


def test_water_leaves_only_by_the_side() -> None:
    """A plane that falls to its first row: nothing reaches the downstream end, at the last."""
    y, _ = np.mgrid[:20, :12].astype(np.float64)
    bed = 6.0 * y
    depth = np.where((y > 8) & (y < 12), 3.0, 0.0)
    result = assert_same(
        _case(bed, depth, outflow=_cells(bed.shape, 19), side=_cells(bed.shape, 0), seconds=300.0)
    )
    assert result.outflow_volume_m3 == 0.0
    assert _sideways(result) > 0.95 * result.initial_volume_m3
    assert abs(result.mass_balance["relative_error"]) < 1e-12


def test_water_leaves_by_both_and_a_roof_shares_it_equally() -> None:
    y, _ = np.mgrid[:21, :12].astype(np.float64)
    bed = -6.0 * np.abs(y - 10)
    depth = np.where(np.abs(y - 10) < 3, 3.0, 0.0)
    result = assert_same(
        _case(bed, depth, outflow=_cells(bed.shape, 20), side=_cells(bed.shape, 0), seconds=300.0)
    )
    assert _sideways(result) == pytest.approx(result.outflow_volume_m3, rel=1e-12)
    assert _sideways(result) > 0.45 * result.initial_volume_m3


def test_the_balance_closes_whenever_the_run_is_stopped() -> None:
    y, x = np.mgrid[:20, :30].astype(np.float64)
    bed = 3.0 * y - 5.0 * x
    depth = np.where((y > 5) & (y < 14) & (x > 3) & (x < 12), 4.0, 0.0)
    out, side = _cells(bed.shape, np.s_[1:, -1]), _cells(bed.shape, 0)
    sideways, downstream = [0.0], [0.0]
    for seconds in (5.0, 20.0, 40.0, 80.0, 160.0):
        result = _case(bed, depth, outflow=out, side=side, seconds=seconds).run(True)[0]
        assert abs(result.mass_balance["relative_error"]) < 1e-12
        sideways.append(_sideways(result))
        downstream.append(result.outflow_volume_m3)
    for told in (sideways, downstream):
        assert told == sorted(told)
        assert told[-1] > 0.0


@pytest.mark.parametrize(
    ("outlet", "leaves"),
    [((8, 8), True), ((8, 9), False)],
    ids=["in the channel", "on the bank beside the corner"],
)
def test_a_side_outlet_beside_a_corner_link(outlet: tuple[int, int], leaves: bool) -> None:
    """A channel of cells that touch only at corners. An outlet in it takes all that comes, by the
    link; one on the bank, far above the water, takes nothing and does not shut the link."""
    y, x = np.mgrid[:16, :16].astype(np.float64)
    bed = np.where(x == y, 100.0, 300.0) - 3.0 * x
    depth = np.where((x == y) & (x > 1) & (x < 5), 4.0, 0.0)
    end = _cells(bed.shape, (15, 15))
    result = assert_same(
        _case(bed, depth, outflow=end, side=_cells(bed.shape, outlet), seconds=600.0)
    )
    if leaves:
        assert _sideways(result) > 0.9 * result.initial_volume_m3
        assert result.outflow_volume_m3 == 0.0
        assert not result.max_depth[9:, 9:].any()
    else:
        assert _sideways(result) == 0.0
        assert result.outflow_volume_m3 > 0.9 * result.initial_volume_m3
    assert abs(result.mass_balance["relative_error"]) < 1e-12


@pytest.mark.parametrize(
    ("above_m", "by_a_face", "shut"),
    [(None, False, 0), (1.0, False, 0), (0.0, False, 1), (0.0, True, 0)],
    ids=["no side outlet", "1 m above", "level", "level, and the river goes on by a face"],
)
def test_a_side_outlet_level_with_the_river_shuts_its_corner_link(
    above_m: float | None, by_a_face: bool, shut: int
) -> None:
    """Not wanted, but it is what the link rule gives (ADR-0029, known gap 104).

    A channel one cell wide with a level reach that goes on across a corner. An outlet beside that
    reach and level with it is a way down through a face, so the link shuts and all the water leaves
    sideways. Where the river goes on by a face, or the outlet is higher, the two share the water.
    """
    bed = np.full((24, 24), 400.0)
    bed[8, :9] = 200.0 - 2.0 * np.arange(9)
    bed[8, 9:12] = 182.0
    bed[9, 12:] = 178.0 - 2.0 * np.arange(12)
    if by_a_face:
        bed[9, 11] = 180.0
    side = None
    if above_m is not None:
        bed[7, 10] = 182.0 + above_m
        side = _cells(bed.shape, (7, 10))
    depth = np.zeros(bed.shape)
    depth[8, 1:6] = 4.0
    case = _case(bed, depth, outflow=_cells(bed.shape, (9, 23)), side=side, seconds=900.0)
    assert case.solver(True).notches_shut == shut
    result = assert_same(case)
    downstream = result.outflow_volume_m3 / result.initial_volume_m3
    if shut:
        assert downstream == 0.0
        assert _sideways(result) > 0.9 * result.initial_volume_m3
    else:
        assert downstream > 0.4
    if side is not None:
        assert _sideways(result) > 0.2 * result.initial_volume_m3


def test_what_climbs_onto_an_outlet_does_not_flow_back() -> None:
    """Water runs up to the edge. Where the edge is closed it comes back down; where it is open the
    outlet is empty after every step and what left stays out."""
    _, x = np.mgrid[:5, :20].astype(np.float64)
    bed = 2.0 * np.abs(x - 14)
    depth = np.where((x > 9) & (x < 13), 4.0, 0.0)
    side, out = _cells(bed.shape, np.s_[:, -1]), _cells(bed.shape)
    case = _case(bed, depth, outflow=out, side=side, seconds=120.0, hu=25.0 * depth)
    assert_same(case)

    left: list[float] = []

    def watch(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        assert not h[side].any()
        left.append(float(depth.sum() - h.sum()) * 900.0)

    opened = case.solver(True).run(case.depth, initial_hu=case.hu, observers=[watch])
    assert (np.diff(left) > -1e-6).all()
    assert left[-1] == pytest.approx(_sideways(opened), rel=1e-9)
    assert _sideways(opened) > 0.1 * opened.initial_volume_m3
    closed = replace(case, side=None).run(True)[0]
    assert closed.max_depth[side].max() > 0.5
    assert closed.final_volume_m3 == pytest.approx(closed.initial_volume_m3, rel=1e-12)


def test_no_side_outlet_reads_null_and_a_dry_one_reads_zero() -> None:
    bed = np.zeros((6, 8))
    depth, out = np.zeros(bed.shape), _cells(bed.shape, np.s_[:, -1])
    depth[3, 3] = 1.0
    for side, expected in ((None, None), (_cells(bed.shape, (0, 0)), 0.0)):
        result = _case(bed, depth, outflow=out, side=side, seconds=2.0).run(True)[0]
        assert result.lateral_outflow_volume_m3 == expected
        assert result.mass_balance["lateral_outflow_volume_m3"] == expected


BAD_MASKS = [
    (np.s_[14:26, -1], bool, "share 12 cells"),
    (np.s_[0, 5], bool, "1 cells outside the domain"),
    (np.s_[14, 5], float, "must be a boolean mask"),
]


@pytest.mark.parametrize(("where", "kind", "message"), BAD_MASKS)
def test_side_masks_that_do_not_fit_are_refused(
    tmp_path: Path, where: Any, kind: type, message: str
) -> None:
    ground = _ramp_terrain(tmp_path)
    side = np.zeros(ground.shape, dtype=kind)
    side[where] = 1
    with pytest.raises(ValueError, match=message):
        replace(ground, side_outlet_mask=side)
    bed = np.asarray(ground.elevation, dtype=np.float64)
    case = _case(
        bed,
        np.zeros(bed.shape),
        outflow=ground.outflow_mask,
        side=side,
        seconds=1.0,
        mask=ground.domain_mask,
    )
    for compiled in (True, False):
        with pytest.raises(ValueError, match=message):
            case.solver(compiled)


def test_masks_of_another_shape_are_refused(tmp_path: Path) -> None:
    ground = _ramp_terrain(tmp_path)
    small = np.ones((1, 120), dtype=bool)
    for name in ("side_outlet_mask", "extension_mask"):
        with pytest.raises(ValueError, match=f"{name} must be a boolean mask of shape"):
            replace(ground, **{name: small})


def test_added_ground_outside_the_domain_is_refused(tmp_path: Path) -> None:
    ground = _ramp_terrain(tmp_path)
    with pytest.raises(ValueError, match="extension_mask has 1 cells outside the domain"):
        replace(ground, extension_mask=_cells(ground.shape, (0, 0)))


def test_a_downstream_outlet_on_added_ground_is_refused(tmp_path: Path) -> None:
    """What leaves a side valley there would count as having passed the downstream end."""
    ground = _with_side_valley(tmp_path)
    side = ground.side_outlet_mask
    assert side is not None
    with pytest.raises(ValueError, match="outflow_mask has 10 cells on added ground"):
        replace(ground, side_outlet_mask=None, outflow_mask=ground.outflow_mask | side)


# -- the terrain and what is read along the river ----------------------------------------------


def _with_side_valley(tmp_path: Path) -> CorridorTerrain:
    """The ramp with ten rows of lower ground beside it, whose last column is open sideways.

    The river part falls 0.15 and its wall to the side valley is missing, so the release spills
    over and runs down the side valley. Every cell there has the chainage of a point on the river,
    which is why it must not count.
    """
    ramp = _ramp_terrain(tmp_path)
    added = _cells(ramp.shape, np.s_[26:36, :])
    elevation = np.where(added, ramp.elevation - 60.0, ramp.elevation).astype(np.float32)
    return replace(
        ramp,
        elevation_raw=elevation,
        elevation=elevation,
        domain_mask=ramp.domain_mask | added,
        side_outlet_mask=_cells(ramp.shape, np.s_[26:36, -1]),
        extension_mask=added,
    )


def _parameters(**changes: Any) -> VoellmyParameters:
    values: dict[str, Any] = {
        "release_volume_m3": 1.0e6,
        "ice_fraction": 0.4,
        "release_elevation_band_m": (3900.0, 4000.0),
        "entrainment_coefficient": 0.0,
        "mu": 0.02,
        "xi_m_s2": 1500.0,
    }
    return VoellmyParameters(**{**values, **changes})


def test_a_flow_on_added_ground_is_no_arrival_on_the_river(tmp_path: Path) -> None:
    """Made-up results, wet only on added ground, deep and fast and far down."""
    ground = _with_side_valley(tmp_path)
    wet = _cells(ground.shape, np.s_[28:32, 60:100])
    assert ground.extension_mask is not None
    assert ground.extension_mask[wet].all()
    field = np.where(wet, 7.0, 0.0)
    result = RunResult(
        max_depth=field,
        max_speed=field,
        arrival_time_s=np.where(wet, 30.0, np.nan),
        final_depth=field,
        deposit_depth=field,
        entrained_volume_m3=0.0,
        outflow_volume_m3=0.0,
        initial_volume_m3=1.0,
        final_volume_m3=1.0,
        steps=1,
        time_s=30.0,
        wall_time_s=0.0,
        flags=RunFlags(),
    )
    river = reduce_to_corridor(ground, result, n_bins=40)
    assert not np.isfinite(river.arrival_time_s).any()
    for values in (river.max_depth_m, river.max_speed_m_s, river.deposit_depth_m, river.wet_cells):
        assert not values.any()
    everywhere = reduce_to_corridor(replace(ground, extension_mask=None), result, n_bins=40)
    assert np.isfinite(everywhere.arrival_time_s).sum() > 10, "the control must see the flow"

    # the bed of the river is the corridor's, not that of the lower ground beside it
    ramp = _ramp_terrain(tmp_path)
    corridor = reduce_to_corridor(ramp, result, n_bins=40)
    np.testing.assert_array_equal(river.bed_min_m, corridor.bed_min_m)
    np.testing.assert_array_equal(ground.thalweg_profile(40)[1], ramp.thalweg_profile(40)[1])


def test_a_member_on_an_open_bed_says_what_left_sideways(tmp_path: Path) -> None:
    ground = _with_side_valley(tmp_path)
    assert not emplace_release(ground, _parameters()).depth[26:].any(), "released on added ground"
    runner = RunoutRunner(tmp_path, ground, aoi_id="open", data_dir=tmp_path / "data")
    settings = SolverSettings(resolution_m=30.0, max_time_s=240.0)
    outcome = runner.run("m0000", _parameters(), settings)
    assert outcome.valid, outcome.flag_reasons
    member = json.loads((outcome.directory / "run.json").read_text(encoding="utf-8"))
    sideways = member["results"]["lateral_outflow_volume_m3"]
    assert sideways > 1.0e4
    balance = member["mass_balance"]
    assert balance["lateral_outflow_volume_m3"] == sideways
    kept = balance["final_volume_m3"] + balance["outflow_volume_m3"] + sideways
    assert kept == pytest.approx(balance["initial_volume_m3"], rel=1e-12)
    assert member["terrain"]["side_outlet_cells"] == 10
    assert member["terrain"]["extension_cells"] == 1200
    assert any("lateral_outflow_volume_m3" in a for a in member["assumptions"])
    (added,) = (a for a in member["assumptions"] if "added outside the corridor" in a)

    # the history counts added ground and the results do not, so the file has to say so
    assert max(row["wet_cells"] for row in member["history"]) > member["results"]["wet_cells"]
    assert "The history rows, the rasters and the volumes do include it" in added

    # "every corridor cell drains to the outlet" is false here
    assert CONDITIONING_ASSUMPTION not in member["assumptions"]
    assert OPEN_CONDITIONING_ASSUMPTION in member["assumptions"]


def test_the_reach_of_a_member_is_measured_on_the_river(tmp_path: Path) -> None:
    """A river that is walled off after 1.5 km, so only the side valley carries water further."""
    ground = _with_side_valley(tmp_path)
    elevation = ground.elevation.copy()
    elevation[14:26, 50:] += 2000.0
    ground = replace(ground, elevation=elevation)
    runner = RunoutRunner(tmp_path, ground, aoi_id="walled", data_dir=tmp_path / "data")
    settings = SolverSettings(resolution_m=30.0, max_time_s=240.0)
    member = runner.run("m0000", _parameters(), settings).run_json
    assert member["results"]["lateral_outflow_volume_m3"] > 0.0, "water went past the wall"
    assert member["results"]["reach_m"] < 1500.0


def test_a_member_on_a_closed_bed_says_null(tmp_path: Path) -> None:
    runner = RunoutRunner(
        tmp_path, _ramp_terrain(tmp_path), aoi_id="closed", data_dir=tmp_path / "data"
    )
    settings = SolverSettings(resolution_m=30.0, max_time_s=5.0)
    member = runner.run("m0000", _parameters(), settings).run_json
    assert member["results"]["lateral_outflow_volume_m3"] is None
    assert member["mass_balance"]["lateral_outflow_volume_m3"] is None
    assert not {"side_outlet_cells", "extension_cells"} & set(member["terrain"])
    assert not any("side outlet" in a or "were added" in a for a in member["assumptions"])
    assert CONDITIONING_ASSUMPTION in member["assumptions"]


@pytest.mark.parametrize(("volumes", "expected"), [((None, None), None), ((None, 5.0), 5.0)])
def test_the_ensemble_summary_does_not_turn_null_into_zero(
    tmp_path: Path, volumes: tuple[float | None, ...], expected: float | None
) -> None:
    rows = [
        {
            "index": i,
            "valid": True,
            "results": {"reach_m": 1.0, "lateral_outflow_volume_m3": volume},
        }
        for i, volume in enumerate(volumes)
    ]
    (tmp_path / INDEX_FILENAME).write_text("".join(json.dumps(r) + "\n" for r in rows))
    told = summarise_ensemble(tmp_path, tmp_path, write=False)["lateral_outflow_volume_m3"]
    assert told == expected or told["p50"] == expected


def test_only_open_beds_change_the_fingerprint(tmp_path: Path) -> None:
    """The first value is what `terrain_fingerprint` gave for the ramp before beds could be open.

    It is a hash of the arrays themselves (`bed_check.fingerprint`), worked out with the code of
    `c9256e3`.
    """
    ramp = _ramp_terrain(tmp_path)
    before = "b6613111c4861b0783b7a83c0e487df2cf72707cdd64031b729ecf1c4ba92cb1"
    assert terrain_fingerprint(ramp) == before
    nothing = _cells(ramp.shape)
    empty = replace(ramp, side_outlet_mask=nothing, extension_mask=nothing)
    assert (empty.side_outlet_mask, empty.extension_mask) == (None, None)
    assert terrain_fingerprint(empty) == before
    here, there = (_cells(ramp.shape, (14, column)) for column in (40, 41))
    beds = [
        replace(ramp, side_outlet_mask=here),
        replace(ramp, side_outlet_mask=there),
        replace(ramp, extension_mask=here),
        replace(ramp, extension_mask=there),
        replace(ramp, side_outlet_mask=here, extension_mask=here),
    ]
    assert len({before, *map(terrain_fingerprint, beds)}) == 6


def test_the_connectivity_report_drains_by_the_side_too(tmp_path: Path) -> None:
    ground = _with_side_valley(tmp_path)
    elevation = ground.elevation.copy()
    elevation[26:36, -1] -= 100.0  # no way from here to the downstream end
    ground = replace(ground, elevation=elevation)
    closed = replace(ground, side_outlet_mask=None)
    assert ground.connectivity_report()["cells_undrained_through_faces"] == 0
    assert closed.connectivity_report()["cells_undrained_through_faces"] > 0


# -- damming ----------------------------------------------------------------------------------


def test_added_ground_is_neither_the_river_nor_how_far_up_it_a_lake_reaches() -> None:
    valley = _valley(0.01, left_bank_m=100.0, right_bank_m=100.0)
    plain = valley.basin_at(4500.0)
    assert plain is not None
    crest = float(plain.elevation_m[plain.seed]) + 10.0

    pit = _cells(valley.terrain.shape, np.s_[32:36, 100:151])
    elevation = np.where(pit, 2000.0, valley.terrain.elevation).astype(np.float32)
    chainage = np.where(pit, np.float32(300.0), valley.terrain.chainage_m)
    chainage[32:36, 150] = 4500.0
    ground = replace(valley.terrain, elevation=elevation, chainage_m=chainage, extension_mask=pit)
    basin = replace(valley, terrain=ground).basin_at(4500.0)
    assert basin is not None
    assert basin.seed == plain.seed
    lake, before = basin.fill(crest), plain.fill(crest)
    assert lake.volume_m3 > before.volume_m3, "the water does stand on added ground"
    assert lake.backwater_m == before.backwater_m


def test_a_lake_that_would_stand_over_a_side_outlet_is_refused() -> None:
    """It would drain there, so the volume up to the crest is not what it holds."""
    valley = _valley(0.01, left_bank_m=100.0, right_bank_m=100.0)
    plain = valley.basin_at(4500.0)
    assert plain is not None
    row, column = plain.seed
    bed = float(plain.elevation_m[plain.seed])
    for outlet in ((row, column - 5), plain.seed):  # on the lake's floor, and right at the dam
        side = _cells(valley.terrain.shape, outlet)
        ground = replace(valley.terrain, side_outlet_mask=side)
        basin = replace(valley, terrain=ground).basin_at(4500.0)
        assert basin is not None
        with pytest.raises(ValueError, match="stands over a side outlet"):
            basin.fill(bed + 10.0)
        assert basin.fill(bed).volume_m3 == 0.0

    far = _cells(valley.terrain.shape, (row, 0))  # above the crest: the lake does not reach it
    open_far = replace(valley, terrain=replace(valley.terrain, side_outlet_mask=far))
    basin = open_far.basin_at(4500.0)
    assert basin is not None
    assert basin.fill(bed + 10.0) == plain.fill(bed + 10.0)
