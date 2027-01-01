"""Acceptance cases for the conditioned river bed, written before `bed.py` existed.

Rule numbers (R1 ... R8) are those of `reports/runout_bed/DESIGN.md` section 5, and R9 to R12
those of its Amendment 1, R13 of Amendment 3 and R14 of Amendment 4. Every terrain here
is **synthetic**: an analytic valley built in memory, never written to disk and never presented as
an observation. The rules that need the real corridor are evaluated by
`scripts/runout_bed_report.py`, because the corridor DEM is not committed.

A rule the bed does not meet is a strict expected failure carrying the reason. It is an unmet
criterion on record, not a loosened tolerance.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import inspect
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.models.runout import bed
from serac.models.runout import terrain as terrain_module

CUTTING = ("glo-breach", "multi-source", "lower-of-two", "patch-breach")
ALL_BEDS = ("fill-open", *CUTTING, "kept-barriers")


@dataclasses.dataclass
class Valley:
    """A synthetic valley: `raw` may extend past `mask`, as the real ground does."""

    raw: np.ndarray
    mask: np.ndarray
    outflow: np.ndarray
    chainage: np.ndarray
    offset: np.ndarray
    res: float
    native: Any = None

    def condition(self, bed_id: str, **kwargs: Any) -> Any:
        native = self.native if self.native is not None else native_like(self.raw, self.res)
        return bed.condition_bed(
            self.raw,
            self.mask,
            self.outflow,
            self.chainage,
            self.offset,
            bed.BEDS[bed_id],
            resolution_m=self.res,
            native=None if bed_id == "fill-open" else native,
            **kwargs,
        )


def corridor(v: Valley, out: Any) -> terrain_module.CorridorTerrain:
    """The synthetic valley and its bed as the terrain a model run takes."""
    rows, cols = v.raw.shape
    return terrain_module.CorridorTerrain(
        grid=GridSpec(
            aoi_id="test-aoi",
            epsg=32645,
            resolution_m=v.res,
            x_min=300_000.0,
            y_min=3_100_020.0,
            x_max=300_000.0 + cols * v.res,
            y_max=3_100_020.0 + rows * v.res,
            width=cols,
            height=rows,
        ),
        elevation_raw=v.raw.astype(np.float32),
        elevation=out.elevation.astype(np.float32),
        domain_mask=out.domain_mask,
        outflow_mask=out.outflow_mask,
        erodible_depth=np.zeros(v.raw.shape, dtype=np.float32),
        chainage_m=v.chainage.astype(np.float32),
        offset_m=v.offset.astype(np.float32),
        frame_valid=out.domain_mask,
        fill_cells=0,
        fill_volume_m3=0.0,
        unreachable_cells=0,
        dem_sha256="0" * 64,
        dem_path="tests/synthetic-valley",
        bed=out,
        side_outlet_mask=out.side_outlet_mask,
        extension_mask=out.extension_mask,
    )


def native_like(z: np.ndarray, res: float) -> Any:
    """Native layers identical to `z`, all of it genuine TanDEM-X, optical source agreeing.

    No pond is in evidence unless a test says so.
    """
    return bed.NativeLayers(
        resolution_m=res,
        glo=z.copy(),
        flm=np.full(z.shape, bed.FLM_TANDEMX, dtype=np.uint8),
        hem=np.full(z.shape, np.nan),
        aw3d=z.copy(),
        pond_depth={k: np.zeros(z.shape) for k in ("glo", "srtm", "aw3d")},
    )


def coordinates(rows: int, cols: int, res: float) -> tuple[np.ndarray, np.ndarray]:
    """Chainage down the rows, offset across the columns, zero at the middle column."""
    s = (np.arange(rows) + 0.5) * res
    n = (np.arange(cols) - (cols - 1) / 2.0) * res
    ss, nn = np.meshgrid(s, n, indexing="ij")
    return ss, nn


def valley(
    *, rows: int = 60, cols: int = 21, res: float = 60.0, slope: float = 0.01, side: float = 0.2
) -> Valley:
    ss, nn = coordinates(rows, cols, res)
    raw = 3000.0 - slope * ss + side * np.abs(nn)
    out = np.zeros(raw.shape, dtype=bool)
    out[-1, :] = True
    return Valley(raw, np.ones(raw.shape, dtype=bool), out, ss, nn, res)


def trough(*, rows: int, slope: float, floor_cells: int = 5, res: float = 60.0) -> Valley:
    """A flat-floored valley between walls nothing here can overtop or cut, rising outward."""
    v = valley(rows=rows, cols=floor_cells + 4, res=res, slope=slope, side=0.0)
    wall = np.abs(v.offset) > floor_cells * res / 2.0
    v.raw[wall] += 500.0 + np.abs(v.offset[wall])
    return v


def dam(v: Valley, rows: slice, height: float, floor_cells: int = 5) -> None:
    """Raise the valley floor, not its walls, over `rows`."""
    across = np.abs(v.offset[0]) <= floor_cells * v.res / 2.0
    v.raw[rows, across] += height


def face_drained(z: np.ndarray, domain: np.ndarray, outlets: np.ndarray) -> np.ndarray:
    """Cells with a face-connected path to an outlet that never rises. Independent of `bed.py`."""
    seen = outlets & domain
    queue = deque(zip(*np.nonzero(seen), strict=True))
    while queue:
        r, c = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            i, j = r + dr, c + dc
            if not (0 <= i < z.shape[0] and 0 <= j < z.shape[1]):
                continue
            if domain[i, j] and not seen[i, j] and z[i, j] >= z[r, c]:
                seen[i, j] = True
                queue.append((i, j))
    return seen


# --- R7a ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r7a_uniform_valley_is_left_alone(bed_id: str) -> None:
    v = valley()
    out = v.condition(bed_id)
    assert len(out.alterations) == 0
    np.testing.assert_allclose(out.elevation, v.raw, atol=0.01)


def on_a_finer_source(side: float) -> Valley:
    fine = valley(rows=120, cols=42, res=30.0, side=side)
    ss, nn = coordinates(60, 21, 60.0)
    v = valley(side=side)
    v.native = native_like(fine.raw, 30.0)
    np.testing.assert_allclose(v.raw, 3000.0 - 0.01 * ss + side * np.abs(nn))
    return v


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7a_uniform_valley_is_left_alone_with_a_finer_source(bed_id: str) -> None:
    assert len(on_a_finer_source(0.2).condition(bed_id).alterations) == 0


@pytest.mark.xfail(
    strict=True,
    reason="R7a: where the banks rise less than 4.7 m across a cell they count as channel, and the "
    "lowest of four native values lies below the cell average on any slope",
)
@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7a_a_gentle_uniform_valley_is_left_alone_with_a_finer_source(bed_id: str) -> None:
    assert len(on_a_finer_source(0.05).condition(bed_id).alterations) == 0


# --- R7b ------------------------------------------------------------------------------------------

BARRIER_ROW = 40


def barred(height: float = 30.0) -> Valley:
    v = valley()
    v.raw[BARRIER_ROW] += height
    return v


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7b_a_thin_barrier_is_cut_and_nothing_is_raised(bed_id: str) -> None:
    v = barred()
    out = v.condition(bed_id)
    change = out.elevation - v.raw
    lowered = change < -0.01
    assert not (change > 0.01).any()
    assert lowered.any()
    assert set(np.nonzero(lowered)[0]) == {BARRIER_ROW}
    np.testing.assert_allclose(change[lowered], -30.0, atol=0.1)
    assert int(lowered.sum()) == 1


def test_r7b_the_fill_only_bed_ponds_to_the_analytic_volume() -> None:
    slope, height, res, width = 0.02, 30.0, 60.0, 5
    v = trough(rows=60, slope=slope, floor_cells=width, res=res)
    dam(v, slice(BARRIER_ROW, BARRIER_ROW + 1), height)
    out = v.condition("fill-open")
    raised = np.where(out.domain_mask, out.elevation - v.raw, 0.0).sum() * res * res
    # depth at the upstream face of the barrier, falling to zero up the valley
    at_face = height - slope * res / 2.0
    analytic = at_face**2 / (2.0 * slope) * width * res
    assert raised == pytest.approx(analytic, rel=0.01)
    assert not (out.elevation - v.raw < -0.01).any()


# --- R7c ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bed_id", ALL_BEDS)
@pytest.mark.parametrize(
    ("height", "thickness", "why"), [(30.0, 22, "length"), (100.0, 1, "depth")]
)
def test_r7c_an_over_limit_basin_is_filled_not_cut(
    bed_id: str, height: float, thickness: int, why: str
) -> None:
    slope, res, width, row = 0.02, 60.0, 5, 90  # all of it ground that GLO-30 measured itself
    v = trough(rows=120, slope=slope, floor_cells=width, res=res)
    dam(v, slice(row, row + thickness), height)
    out = v.condition(bed_id)
    change = np.where(out.domain_mask, out.elevation - v.raw, 0.0)
    assert not (change < -0.01).any()
    at_face = height - slope * res / 2.0
    analytic = at_face**2 / (2.0 * slope) * width * res
    assert change.sum() * res * res == pytest.approx(analytic, rel=0.01)
    if bed_id != "fill-open":
        deepest = max(out.depressions, key=lambda d: d.volume_m3)
        assert deepest.action == "fill"
        assert deepest.limit_exceeded == why


# --- R7d and R1 -----------------------------------------------------------------------------------

NOTCH = slice(20, 31)


def notched() -> tuple[Valley, np.ndarray]:
    """A valley whose side ground, over eleven rows, tips over a ridge and leaves the mask."""
    v = valley(cols=41)
    beyond = v.offset > 600.0
    rows = np.zeros(v.raw.shape, dtype=bool)
    rows[NOTCH] = True
    basin = beyond & rows
    v.raw[basin] -= 0.6 * (v.offset[basin] - 600.0)
    v.mask = np.abs(v.offset) <= 900.0
    v.outflow &= v.mask
    return v, basin & v.mask


def test_the_notched_valley_really_has_a_false_wall_today() -> None:
    v, basin = notched()
    filled, _ = terrain_module.priority_flood_fill(v.raw, v.mask, v.outflow, 1e-3)
    assert (filled - v.raw)[basin].max() > 50.0


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r7d_a_side_basin_drains_out_through_the_mask_edge(bed_id: str) -> None:
    v, basin = notched()
    out = v.condition(bed_id)
    assert (out.elevation - v.raw)[basin].max() <= 0.01
    side = out.side_outlet_mask
    assert side.any()
    assert not (side & out.outflow_mask).any()
    for r, c in zip(*np.nonzero(side), strict=True):
        window = np.s_[max(r - 1, 0) : r + 2, max(c - 1, 0) : c + 2]
        assert (v.raw[window][~v.mask[window]] < v.raw[r, c]).any()
    destination = out.destination()
    assert (destination[basin] == bed.DRAINS_SIDEWAYS).all()
    river = v.mask & (np.abs(v.offset) <= 300.0)
    assert (destination[river] == bed.DRAINS_DOWNSTREAM).all()


def test_r1d_an_edge_cell_with_nothing_beyond_it_is_listed_not_opened() -> None:
    v = valley()
    out = v.condition("fill-open")
    assert not out.side_outlet_mask.any()
    assert out.unknown_edge_mask.sum() > 0
    assert not (out.unknown_edge_mask & out.side_outlet_mask).any()


# --- R9 -------------------------------------------------------------------------------------------


def looped() -> tuple[Valley, np.ndarray]:
    """A valley whose side ground leaves the mask, runs down beside it, and comes back in."""
    v = valley(cols=61, side=0.3)
    v.mask = np.abs(v.offset) <= 900.0
    v.outflow &= v.mask
    gully = np.zeros(v.raw.shape, dtype=bool)
    right = (v.offset[0] > 600.0) & (v.offset[0] <= 1200.0)
    gully[10, right] = True  # out over the edge
    gully[10:31, np.flatnonzero(right)[-1]] = True  # down, outside the mask
    gully[30, v.offset[0] <= 1200.0] = gully[30, v.offset[0] <= 1200.0] | (
        v.offset[0][v.offset[0] <= 1200.0] > 0.0
    )  # and back to the river
    along = np.abs(v.offset - 600.0) * 0.02
    ground = 3000.0 - 0.01 * v.chainage + 0.3 * 600.0 - 1.0
    v.raw[gully & (v.chainage < 1830.0)] = (ground - along)[gully & (v.chainage < 1830.0)]
    outside = gully & (v.chainage > 660.0) & (v.chainage < 1800.0)
    v.raw[outside] = 3165.0 - 0.02 * v.chainage[outside]
    back = gully & (v.chainage > 1800.0)
    v.raw[back] = np.minimum(2985.0 + 0.12 * v.offset[back], v.raw[back])
    return v, gully


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r9_ground_that_returns_to_the_river_joins_the_domain(bed_id: str) -> None:
    v, gully = looped()
    out = v.condition(bed_id)
    assert (gully & ~v.mask).sum() > 20
    assert out.domain_mask[gully].all()
    assert not out.side_outlet_mask.any()
    assert (out.destination()[out.domain_mask] == bed.DRAINS_DOWNSTREAM).all()
    np.testing.assert_array_equal(out.extension_mask, out.domain_mask & ~v.mask)
    # what was added is the way back, not the whole hillside
    assert out.extension_mask.sum() < 0.2 * (~v.mask).sum()


def test_r9_every_lower_neighbour_outside_the_domain_never_returns() -> None:
    v = rough()
    v.mask = np.abs(v.offset) <= 600.0
    v.outflow &= v.mask
    domain, side = bed.extend_domain(v.raw, v.mask, v.outflow)
    assert (domain & ~v.mask).any()
    again, side_again = bed.extend_domain(v.raw, domain, v.outflow)
    np.testing.assert_array_equal(side, side_again)
    np.testing.assert_array_equal(domain, again)


def test_release_is_never_placed_on_ground_added_to_the_corridor() -> None:
    from serac.models.runout.params import VoellmyParameters
    from serac.models.runout.release import emplace_release

    v, _ = looped()
    out = v.condition("glo-breach")
    parameters = VoellmyParameters(
        release_volume_m3=1.0e6,
        ice_fraction=0.4,
        release_elevation_band_m=(2000.0, 6000.0),
        entrainment_coefficient=0.0,
        mu=0.02,
        xi_m_s2=1000.0,
    )
    depth = emplace_release(corridor(v, out), parameters).depth
    assert out.extension_mask.any()
    assert not depth[out.extension_mask].any()
    assert (depth[v.mask] > 0.0).all()


# --- R10 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r10_the_native_floor_lowers_the_channel_and_leaves_the_banks(bed_id: str) -> None:
    rows, cols = 60, 21
    ss, nn = coordinates(rows * 2, cols * 2, 30.0)
    fine = 3000.0 - 0.01 * ss + 0.6 * np.abs(nn - 15.0)  # banks rise 36 m per coarse cell
    v = valley(rows=rows, cols=cols)
    v.raw = fine.reshape(rows, 2, cols, 2).mean(axis=(1, 3))
    v.native = native_like(fine, 30.0)
    out = v.condition(bed_id)
    lowest = fine.reshape(rows, 2, cols, 2).min(axis=(1, 3))
    changed = np.abs(out.elevation - v.raw) > 0.01
    assert set(np.nonzero(changed)[1]) == {cols // 2}
    np.testing.assert_allclose(out.elevation[changed], lowest[changed], atol=0.7)
    assert (out.channel_mask == changed).all()


# --- R12 ------------------------------------------------------------------------------------------

SILL_ROWS = (42, 67, 92)


def silled(seen_in_every_source: bool = True) -> Valley:
    v = trough(rows=150, slope=0.05)
    for row in SILL_ROWS:
        dam(v, slice(row, row + 2), 20.0)
    v.native = native_like(v.raw, v.res)
    if seen_in_every_source:
        filled, _ = bed.flood(v.raw, v.mask, v.outflow, 0.0)
        v.native = dataclasses.replace(
            v.native, pond_depth={k: filled - v.raw for k in ("glo", "srtm", "aw3d")}
        )
    return v


def test_r12_evidenced_barriers_stay_as_open_basins() -> None:
    v = silled()
    out = v.condition("kept-barriers")
    np.testing.assert_allclose(out.elevation, v.raw, atol=0.01)
    filled, _ = bed.flood(v.raw, v.mask, v.outflow, 0.0)
    assert out.kept_mask.sum() == (filled - v.raw > 0.01).sum() > 0
    storage = (out.spill_surface - out.elevation)[out.kept_mask].sum()
    assert storage >= 0.95 * (filled - v.raw).sum()
    assert [d.action for d in out.depressions] == ["kept"] * len(SILL_ROWS)
    assert (out.destination()[out.domain_mask] == bed.DRAINS_DOWNSTREAM).all()


def test_r12_a_barrier_missing_from_a_source_is_still_cut() -> None:
    out = silled(seen_in_every_source=False).condition("kept-barriers")
    assert not out.kept_mask.any()
    assert all("cut" in d.action for d in out.depressions)


def test_r12_a_low_below_a_kept_barrier_does_not_open_it() -> None:
    v = silled()
    v.raw[SILL_ROWS[0] + 3] -= 12.0  # a pit just below the first sill
    v.native.glo[:] = v.raw
    out = v.condition("kept-barriers")
    rim = np.s_[SILL_ROWS[0] : SILL_ROWS[0] + 2, :]
    np.testing.assert_array_equal(out.elevation[rim], v.raw[rim])


def test_r12_a_steep_cut_beside_a_kept_basin_does_not_open_it() -> None:
    """A pit just above the basin's lip, with ground far below beyond their shared rim."""
    no = np.nan
    raw = np.array(
        [
            [no, no, no, no, no, no, no],
            [2150, 2131, 2135, 2080, 2070, 2060, 2050],  # the pit, the rim, the steep ground
            [no, no, 2100, no, no, no, 2045],
            [no, no, 2100, 2130, 2110, 2090, 2040],  # the basin and its lip
            [no, no, no, no, no, no, no],
        ]
    )
    mask = np.isfinite(raw)
    outflow = np.zeros_like(mask)
    outflow[3, -1] = True
    level, _ = bed.flood(raw, mask, outflow, 0.0)
    pond = np.where(mask, level - raw, 0.0)
    pond[1, 1] = 0.0  # no source but this one shows the pit
    native = bed.NativeLayers(
        60.0,
        raw.copy(),
        np.full(raw.shape, 2, np.uint8),
        np.full(raw.shape, no),
        raw.copy(),
        {source: pond for source in ("glo", "srtm", "aw3d")},
    )
    out = bed.condition_bed(
        raw,
        mask,
        outflow,
        np.tile((np.arange(7) + 0.5) * 60.0, (5, 1)),
        np.zeros(raw.shape),
        bed.BEDS["kept-barriers"],
        resolution_m=60.0,
        native=native,
    )
    kept = out.kept_mask
    assert kept.sum() == 2
    np.testing.assert_allclose((out.spill_surface - out.elevation)[kept], 30.0, atol=0.01)
    assert 2130.0 <= out.elevation[1, 2] < 2131.0  # cut as far as the lip, and no further


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r12_an_evidenced_barrier_that_is_cut_is_named(bed_id: str) -> None:
    v = silled()
    out = v.condition(bed_id)
    cut = [d for d in out.depressions if d.evidence == bed.EVIDENCED]
    assert len(cut) == len(SILL_ROWS)
    named = [a for a in out.assumptions if a.startswith("Possible real barriers")]
    assert len(named) == 1
    assert all(f"km {d.chainage_m / 1000.0:.1f}" in named[0] for d in cut)


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r12_every_bed_states_which_way_it_biases_arrivals(bed_id: str) -> None:
    stated = [a for a in silled().condition(bed_id).assumptions if a.startswith("Arrival bias")]
    assert len(stated) == 1
    assert "early" in stated[0]


def first_arrivals(z: np.ndarray, v: Valley, rows: tuple[int, ...]) -> list[float]:
    """When 0.5 m of flow first reaches each row of the synthetic trough; inf if never."""
    from serac.models.runout.params import SolverSettings, VoellmyParameters
    from serac.models.runout.solver import VoellmySolver

    seen = [np.inf] * len(rows)

    def watch(time: float, _dt: float, depth: np.ndarray, *_: Any) -> None:
        for k, row in enumerate(rows):
            if np.isinf(seen[k]) and np.asarray(depth)[row].max() > 0.5:
                seen[k] = float(time)

    VoellmySolver(
        bed=z,
        domain_mask=v.mask,
        outflow_mask=v.outflow,
        erodible_depth=np.zeros(z.shape),
        parameters=VoellmyParameters(
            release_volume_m3=2.0e6,
            ice_fraction=0.4,
            release_elevation_band_m=(1000.0, 5000.0),
            entrainment_coefficient=0.0,
            mu=0.02,
            xi_m_s2=1000.0,
        ),
        settings=SolverSettings(resolution_m=v.res, max_time_s=600.0, stop_kinetic_fraction=0.0),
    ).run(np.where((v.chainage < 1500.0) & (np.abs(v.offset) < 150.0), 6.0, 0.0), observers=[watch])
    return seen


BELOW_SILLS = (SILL_ROWS[0] + 8, SILL_ROWS[1] + 8)


def test_r12_the_kept_barriers_bed_is_not_early_behind_real_sills() -> None:
    v = silled()
    truth = first_arrivals(v.raw, v, BELOW_SILLS)
    kept = first_arrivals(v.condition("kept-barriers").elevation, v, BELOW_SILLS)
    assert np.isfinite(truth[0])
    assert all(k >= t for k, t in zip(kept, truth, strict=True))


@pytest.mark.parametrize(
    ("bed_id", "sill"),
    [
        ("fill-open", 0),
        pytest.param(
            "fill-open",
            1,
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason=(
                    "with solver v0.6.0 the flow is 0.47 m deep there at most, so it never "
                    "counts as arrived (0.5 m), on this bed or over the unaltered sills. "
                    "v0.5.0 gave 394 s at these 60 m cells, and neither solver gets there "
                    "on the same ground at 30 or 15 m cells"
                ),
            ),
        ),
        ("glo-breach", 0),
        ("glo-breach", 1),
    ],
)
def test_r12_the_other_beds_are_early_behind_real_sills(bed_id: str, sill: int) -> None:
    v = silled()
    below = (BELOW_SILLS[sill],)
    early = first_arrivals(v.condition(bed_id).elevation, v, below)
    assert early[0] < first_arrivals(v.raw, v, below)[0]


# --- R7e ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7e_a_channel_one_native_cell_wide_is_recovered(bed_id: str) -> None:
    rows, cols, slope = 60, 21, 0.01
    ss, _ = coordinates(rows * 2, cols * 2, 30.0)
    fine = 3000.0 - slope * ss + 10.0
    channel = cols  # just right of the middle, inside the coarse middle column
    fine[:, channel] -= 10.0
    v = valley(rows=rows, cols=cols, slope=slope, side=0.0)
    v.raw = fine.reshape(rows, 2, cols, 2).mean(axis=(1, 3))
    v.native = native_like(fine, 30.0)
    middle = (cols - 1) // 2
    analytic = 3000.0 - slope * v.chainage[:, middle]
    out = v.condition(bed_id)
    assert np.abs(v.raw[:, middle] - analytic).min() > 4.0
    assert np.abs(out.elevation[:, middle] - analytic).max() <= 0.5


# --- R7f and R2g ----------------------------------------------------------------------------------


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7f_a_cut_beside_a_structure_is_flagged_and_named(bed_id: str) -> None:
    v = barred()
    marker = bed.Structure(
        structure_id="way/0",
        name="Synthetic Dam",
        kind="dam",
        chainage_m=float(v.chainage[BARRIER_ROW, 0]),
        offset_m=100.0,
    )
    out = v.condition(bed_id, structures=(marker,))
    cut = [d for d in out.depressions if "cut" in d.action]
    assert len(cut) == 1
    assert cut[0].structure_present
    assert cut[0].structure_ids == ("way/0",)
    assert cut[0].structure_geometry is None
    assert any("Synthetic Dam" in a and "way/0" in a for a in out.assumptions)

    far = dataclasses.replace(marker, chainage_m=marker.chainage_m + 5000.0)
    assert not any(d.structure_present for d in v.condition(bed_id, structures=(far,)).depressions)


# --- R7g ------------------------------------------------------------------------------------------


def oblique(res: float) -> tuple[Valley, np.ndarray]:
    """A valley whose thalweg wanders across the grid, so no cell centre sits on it for long."""
    rows, cols = int(5400 / res), int(1800 / res)
    ss, nn = coordinates(rows, cols, res)
    line = 0.1 * (ss - 2700.0)
    raw = 3000.0 - 0.02 * ss + 0.3 * np.abs(nn - line)
    out = np.zeros(raw.shape, dtype=bool)
    out[-1, :] = True
    v = Valley(raw, np.ones(raw.shape, dtype=bool), out, ss, nn - line, res)
    return v, 3000.0 - 0.02 * ss[:, 0]


@pytest.mark.parametrize("bed_id", CUTTING)
def test_r7g_the_coarse_thalweg_is_at_most_twice_as_wrong(bed_id: str) -> None:
    fine, exact30 = oblique(30.0)
    coarse, exact60 = oblique(60.0)
    coarse.native = native_like(fine.raw, 30.0)
    error = {}
    for v, exact in ((fine, exact30), (coarse, exact60)):
        z = v.condition(bed_id).elevation
        error[v.res] = float(np.abs(z.min(axis=1) - exact).mean())
    assert error[30.0] > 0.0
    assert error[60.0] <= 2.0 * error[30.0]


# --- R7h, R2f, R2a, R2d ---------------------------------------------------------------------------


def rough(seed: int = 7) -> Valley:
    v = valley(rows=80, cols=31, side=0.3)
    v.raw = v.raw + np.random.default_rng(seed).normal(0.0, 6.0, v.raw.shape)
    return v


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r7h_every_cell_drains_across_faces(bed_id: str) -> None:
    v = rough()
    out = v.condition(bed_id)
    z = np.asarray(out.elevation, dtype=np.float32)
    outlets = out.outflow_mask | out.side_outlet_mask
    assert face_drained(z, out.domain_mask, outlets)[out.domain_mask].all()


@pytest.mark.parametrize("bed_id", ALL_BEDS)
def test_r2_every_change_is_recorded_once_with_its_original_value(bed_id: str) -> None:
    v = rough()
    out = v.condition(bed_id)
    changed = out.domain_mask & (np.abs(out.elevation - v.raw) > 0.01)
    table = out.alterations
    assert len(table) == int(changed.sum()) > 0
    rows, cols = table["row"], table["col"]
    assert len(set(zip(rows.tolist(), cols.tolist(), strict=True))) == len(table)
    np.testing.assert_array_equal(table["original_m"], v.raw[rows, cols])
    np.testing.assert_array_equal(table["new_m"], out.elevation[rows, cols])
    assert set(table["reason"].tolist()) <= set(bed.REASONS)
    structural = table["structural"]
    assert (table["depression_id"][structural] > 0).all()

    lowered = out.domain_mask & (out.elevation - v.raw < -0.01)
    belt = np.abs(v.offset) < 90.0
    assert not (lowered & ~belt & ~out.breach_mask).any()
    assert (v.raw - out.elevation)[out.domain_mask].max() <= 80.0
    if bed_id == "fill-open":
        assert not lowered.any()


def test_the_optical_source_replaces_only_patched_cells_in_the_belt() -> None:
    v = valley()
    native = native_like(v.raw, 60.0)
    native.glo[30:33] += 20.0
    v.raw = native.glo.copy()
    native.flm[30:33] = bed.FLM_ASTER
    native.aw3d[:] += 3.0  # a datum offset, to be measured in genuine cells and removed
    v.native = native
    out = v.condition("multi-source")
    middle = 10
    np.testing.assert_allclose(out.elevation[30:33, middle], v.raw[30:33, middle] - 20.0, atol=0.05)
    reasons = {
        (int(r), int(c)): why
        for r, c, why in zip(
            out.alterations["row"],
            out.alterations["col"],
            out.alterations["reason"],
            strict=True,
        )
    }
    assert reasons[(31, middle)] == "source_substitution"
    assert (31, middle + 5) not in reasons or reasons[(31, middle + 5)] != "source_substitution"


@pytest.mark.parametrize("bed_id", CUTTING)
def test_a_flat_that_is_graded_to_drain_is_recorded_as_a_depression(bed_id: str) -> None:
    v = trough(rows=40, slope=0.01, floor_cells=1)
    middle = v.raw.shape[1] // 2
    v.raw[10:20, middle] = v.raw[10, middle]  # still water behind nothing: flat, not closed
    v.native = native_like(v.raw, v.res)
    v.native.hem[:] = 0.3
    out = v.condition(bed_id)
    table = out.alterations
    assert len(table) > 0
    assert (table["depression_id"] > 0).all()
    assert table["structural"].any()
    assert (v.raw - out.elevation).max() <= 2.1


def test_a_bed_refuses_to_run_without_its_source() -> None:
    v = valley()
    args = (v.raw, v.mask, v.outflow, v.chainage, v.offset)
    with pytest.raises(ValueError, match="native"):
        bed.condition_bed(*args, bed.BEDS["glo-breach"], resolution_m=v.res)
    without = dataclasses.replace(native_like(v.raw, v.res), aw3d=None)
    with pytest.raises(ValueError, match="AW3D30"):
        bed.condition_bed(*args, bed.BEDS["multi-source"], resolution_m=v.res, native=without)
    unseen = dataclasses.replace(native_like(v.raw, v.res), pond_depth={})
    with pytest.raises(ValueError, match="pond depth"):
        bed.condition_bed(*args, bed.BEDS["kept-barriers"], resolution_m=v.res, native=unseen)


@pytest.mark.parametrize(
    ("glo", "srtm", "aw3d", "expected"),
    [
        (79.0, 129.0, 1.0, "absent_from_aw3d30"),
        (31.0, 32.0, 9.0, "weaker_in_aw3d30"),
        (55.0, 36.0, 23.0, "present_in_every_source"),
        (5.0, 17.0, 8.0, "weaker_in_aw3d30"),
        (None, None, None, "not_evaluated"),
    ],
)
def test_evidence_classes_follow_the_design_table(
    glo: float | None, srtm: float | None, aw3d: float | None, expected: str
) -> None:
    assert bed.classify_evidence(glo, srtm, aw3d) == expected


# --- R13 ------------------------------------------------------------------------------------------


def with_a_wall_only_glo30_shows(rows: slice, height: float) -> Valley:
    """A trough whose floor, all of it near the river, GLO-30 raises over `rows` in ASTER patches.
    AW3D30 shows no wall."""
    v = trough(rows=90, slope=0.05, floor_cells=3)
    ground = v.raw.copy()
    dam(v, rows, height, 3)
    filled, _ = bed.flood(v.raw, v.mask, v.outflow, 0.0)
    v.native = native_like(v.raw, v.res)
    v.native.aw3d[:] = ground + 3.0  # a datum offset, measured in genuine cells and removed
    v.native.flm[rows] = bed.FLM_ASTER
    v.native.pond_depth["glo"][:] = filled - v.raw
    return v


def seen_by_both(v: Valley) -> Valley:
    v.native.aw3d[:] = v.raw + 3.0
    v.native.pond_depth["aw3d"][:] = v.native.pond_depth["glo"]
    v.native.pond_depth["srtm"][:] = v.native.pond_depth["glo"]
    return v


WALLS = [(slice(40, 42), 30.0), (slice(35, 65), 75.0), (slice(40, 42), 150.0)]
"""Within both cut limits; longer than 1,200 m; higher than 80 m."""


@pytest.mark.parametrize(("rows", "height"), WALLS)
def test_r13_a_barrier_only_the_patch_shows_is_gone(rows: slice, height: float) -> None:
    v = with_a_wall_only_glo30_shows(rows, height)
    out = v.condition("lower-of-two")
    belt = np.abs(v.offset) < 90.0
    np.testing.assert_allclose(out.elevation[belt], v.native.aw3d[belt] - 3.0, atol=0.05)
    assert (out.surface_before <= v.raw + 1e-9).all()


@pytest.mark.parametrize(("rows", "height"), WALLS[1:])
def test_r13_a_barrier_both_sources_show_is_filled_beyond_the_limits(
    rows: slice, height: float
) -> None:
    v = seen_by_both(with_a_wall_only_glo30_shows(rows, height))
    out = v.condition("lower-of-two")
    assert not out.lowered_reaches
    assert "fill" in {d.action for d in out.depressions}
    np.testing.assert_array_equal(out.elevation, v.condition("glo-breach").elevation)


def test_r13_the_bed_is_glo_breach_where_aw3d30_is_nowhere_lower() -> None:
    v = with_a_wall_only_glo30_shows(slice(40, 42), 30.0)
    v.native.aw3d[:] = v.raw + 3.0
    v.native.aw3d[40:42] += 25.0  # higher there, which this bed never believes
    a, b = v.condition("glo-breach"), v.condition("lower-of-two")
    np.testing.assert_array_equal(a.elevation, b.elevation)
    np.testing.assert_array_equal(a.surface_before, b.surface_before)


def test_r13_the_banks_move_with_their_source() -> None:
    """At 60 m a bank of patched ground sinks by the mean change of source under it."""
    v = with_a_wall_only_glo30_shows(slice(40, 42), 30.0)
    v.native.aw3d[:, 4] += 12.0  # 9 m above the river floor beside it, still 18 m below the wall
    out = v.condition("lower-of-two")
    assert not out.channel_mask[40, 4]
    np.testing.assert_allclose(out.surface_before[40, 4], v.raw[40, 4] - 18.0, atol=1e-6)


def test_r13_ground_lowered_without_a_cut_is_named() -> None:
    v = with_a_wall_only_glo30_shows(slice(40, 42), 30.0)
    works = bed.Structure("way/1", "Some Dam", "dam", float(v.chainage[41, 0]), 0.0)
    out = v.condition("lower-of-two", structures=(works,))
    (reach,) = out.lowered_reaches
    assert reach.max_lowering_m == pytest.approx(30.0, abs=0.05)
    assert reach.evidence == "absent_from_aw3d30"
    assert reach.structure_ids == ("way/1",)
    assert not [d for d in out.depressions if d.max_cut_m > 0.01]  # so nothing else would say it
    (said,) = [a for a in out.assumptions if a.startswith("River ground lowered")]
    assert f"km {reach.from_m / 1000.0:.1f} to {reach.to_m / 1000.0:.1f} (30.0 m" in said
    assert "Some Dam (way/1)" in said


def test_r13_deep_cuts_are_named() -> None:
    v = seen_by_both(with_a_wall_only_glo30_shows(slice(40, 42), 30.0))
    out = v.condition("lower-of-two")
    (cut,) = [d for d in out.depressions if d.max_cut_m > 14.1]
    (said,) = [a for a in out.assumptions if a.startswith("Cuts that go more than the error")]
    assert f"km {cut.chainage_m / 1000.0:.1f} ({cut.max_cut_m:.1f} m)" in said


# --- R14 ------------------------------------------------------------------------------------------

LONG = "patch-breach"
LONG_WALLS = WALLS[1:]


def main_cut(out: Any) -> Any:
    """The deepest long cut. The lows beside it then reach it by short ones."""
    return max(out.long_cuts, key=lambda c: c.max_cut_m)


def walled(rows: slice, height: float, flm: int = bed.FLM_ASTER) -> Valley:
    """The trough of R13 with its wall in ground of class `flm`."""
    v = with_a_wall_only_glo30_shows(rows, height)
    v.native.flm[rows] = flm
    return v


@pytest.mark.parametrize(("rows", "height"), LONG_WALLS)
def test_r14_a_false_wall_beyond_the_limits_is_cut_through(rows: slice, height: float) -> None:
    v = walled(rows, height)
    a, out = v.condition("glo-breach"), v.condition(LONG)
    assert "fill" in {d.action for d in a.depressions}
    assert not a.long_cuts and not a.long_cut_mask.any()
    assert not (out.elevation - v.raw > 0.01).any()  # nothing is filled any more
    cut = main_cut(out)
    assert cut.max_cut_m == pytest.approx(height, abs=5.0)
    assert cut.max_cut_m > 80.0 or cut.length_m > 1200.0
    river = np.where(np.abs(v.offset) < 90.0, out.elevation, np.inf).min(axis=1)
    assert (np.diff(river) < 0.0).all()
    assert not out.standing_ponds
    changed = np.abs(out.elevation - a.elevation) > 0.01
    assert not (changed & ~out.long_cut_mask & ~(a.elevation > a.cut_surface)).any()


@pytest.mark.parametrize("flm", [bed.FLM_EDITED, bed.FLM_TANDEMX, bed.FLM_AW3D30, 255])
@pytest.mark.parametrize(("rows", "height"), LONG_WALLS)
def test_r14_the_same_wall_in_other_ground_is_filled_and_named(
    rows: slice, height: float, flm: int
) -> None:
    v = walled(rows, height, flm)
    out = v.condition(LONG)
    np.testing.assert_array_equal(out.elevation, v.condition("glo-breach").elevation)
    assert not out.long_cuts
    (pond,) = out.standing_ponds
    (said,) = [a for a in out.assumptions if a.startswith("Ponds at the river that stay filled")]
    assert f"km {pond.from_m / 1000.0:.1f} to {pond.to_m / 1000.0:.1f}" in said


@pytest.mark.xfail(
    strict=True,
    reason="R7c: this bed cuts through patched ground beyond both limits, which is what it is for "
    "(DESIGN.md D4)",
)
@pytest.mark.parametrize(("rows", "height"), LONG_WALLS)
def test_r7c_an_over_limit_basin_behind_patched_ground_is_filled_not_cut(
    rows: slice, height: float
) -> None:
    v = walled(rows, height)
    out = v.condition(LONG)
    assert not (out.elevation - v.raw < -0.01).any()


def test_r14_one_native_cell_that_is_no_patch_protects_the_whole_cell() -> None:
    v = walled(slice(40, 42), 150.0)
    fine = native_like(np.repeat(np.repeat(v.raw, 2, 0), 2, 1), 30.0)
    fine.flm[80:84] = bed.FLM_ASTER
    v.native = fine
    assert main_cut(v.condition(LONG)).max_cut_m > 80.0
    fine.flm[80, ::2] = bed.FLM_TANDEMX  # one of the four cells under each cell of row 40
    assert not v.condition(LONG).long_cuts


def behind_measured_ground(error: float, rise: float) -> Valley:
    """A wall of 32 patched rows, the last lows of the way through it in ground with an error."""
    v = trough(rows=110, slope=0.01, floor_cells=1)
    middle = v.raw.shape[1] // 2
    v.raw[40:72, middle] += 30.0
    v.raw[72, middle] = v.raw[39, middle] + rise
    v.raw[73:, middle] -= 60.0  # a drop beyond, so that the even fall goes deep at row 72
    v.native = native_like(v.raw, v.res)
    v.native.flm[40:72] = bed.FLM_SRTM30
    v.native.hem[72] = error
    return v


def test_r14_ground_with_an_error_is_lowered_by_three_times_that_at_most() -> None:
    v = behind_measured_ground(1.5, rise=2.0)
    middle = v.raw.shape[1] // 2
    out = v.condition(LONG)
    (cut,) = out.long_cuts
    path = out.elevation[39:74, middle]
    assert v.raw[72, middle] - out.elevation[72, middle] == pytest.approx(4.5, abs=1e-6)
    assert (np.diff(path) < 0.0).all()  # held there, and still falling all the way
    assert cut.length_m == 33 * v.res
    # the even fall alone would have gone deeper, as it does where the ground is a patch too
    v.native.flm[72] = bed.FLM_SRTM30
    assert v.raw[72, middle] - v.condition(LONG).elevation[72, middle] > 20.0


def test_r14_a_way_that_needs_more_than_the_error_is_not_taken() -> None:
    out = behind_measured_ground(1.5, rise=6.0).condition(LONG)
    assert not out.long_cuts
    assert out.standing_ponds


def test_r14_two_long_cuts_do_not_add_up_beyond_the_error() -> None:
    v = behind_measured_ground(1.5, rise=2.0)
    middle = v.raw.shape[1] // 2
    v.raw[20:40, middle] -= 3.0  # a second low, whose cut has to follow the first
    v.raw[10, middle] -= 20.0
    v.native.glo[:] = v.raw
    out = v.condition(LONG)
    assert v.raw[72, middle] - out.elevation[72, middle] <= 4.5 + 1e-9


@pytest.mark.parametrize(("rows", "height"), LONG_WALLS)
def test_r14_a_wall_that_every_source_shows_is_cut_and_named(rows: slice, height: float) -> None:
    v = seen_by_both(walled(rows, height))
    works = bed.Structure("way/1", "Some Dam", "dam", float(v.chainage[rows.start, 0]), 0.0)
    out = v.condition(LONG, structures=(works,))
    cut = main_cut(out)
    assert cut.evidence == bed.EVIDENCED
    assert cut.structure_ids == ("way/1",)
    (said,) = [a for a in out.assumptions if a.startswith("Cuts from lows that the limits")]
    where = f"km {cut.chainage_m / 1000.0:.1f} to {cut.to_chainage_m / 1000.0:.1f}"
    assert f"{where} ({cut.length_m:.0f} m long, {cut.max_cut_m:.1f} m deep" in said
    assert bed.EVIDENCED in said and "Some Dam (way/1)" in said
    (barrier,) = [a for a in out.assumptions if a.startswith("Possible real barriers")]
    assert f"km {cut.chainage_m / 1000.0:.1f}" in barrier


def test_r14_a_low_off_the_river_gets_no_long_cut() -> None:
    v = walled(slice(35, 65), 75.0)
    v.offset = v.offset + 150.0  # the floor is now 90 to 210 m off the river line
    out = v.condition(LONG)
    assert not out.long_cuts
    np.testing.assert_array_equal(out.elevation, v.condition("glo-breach").elevation)


def test_r14_a_cut_into_a_basin_that_stays_closed_is_filled_again_and_named() -> None:
    v = trough(rows=140, slope=0.01, floor_cells=1)
    middle = v.raw.shape[1] // 2
    v.raw[30:60, middle] += 40.0  # a patched wall, longer than the old limit
    v.raw[60:62, middle] -= 30.0  # a lower basin beyond it
    v.raw[62:95, middle] += 40.0  # and a wall that GLO-30 measured itself
    v.native = native_like(v.raw, v.res)
    v.native.flm[30:60] = bed.FLM_ASTER
    out = v.condition(LONG)
    assert len(out.long_cuts) == 1
    on = out.long_cut_mask
    assert (out.elevation - out.cut_surface)[on].max() > 1.0  # hidden from raw ground
    (pond,) = out.standing_ponds
    assert pond.max_fill_m == pytest.approx((out.elevation - out.cut_surface).max(), abs=0.1)
    assert any(a.startswith("Ponds at the river that stay filled") for a in out.assumptions)


@pytest.mark.parametrize("make", [barred, lambda: rough(4), lambda: rough(9), silled, valley])
def test_r14_the_bed_is_glo_breach_where_no_long_cut_is_needed(make: Any) -> None:
    v = make()
    if v.native is None:
        v.native = native_like(v.raw, v.res)
    v.native.flm[:] = bed.FLM_ASTER
    a, out = v.condition("glo-breach"), v.condition(LONG)
    assert all(d.limit_exceeded is None for d in a.depressions)
    assert not out.long_cuts
    np.testing.assert_array_equal(a.elevation, out.elevation)
    np.testing.assert_array_equal(a.alterations, out.alterations)
    assert a.depressions == out.depressions


def test_r14_no_other_source_shapes_the_ground() -> None:
    v = seen_by_both(walled(slice(35, 65), 75.0))
    out = v.condition(LONG)
    v.native = dataclasses.replace(v.native, aw3d=None, pond_depth={})
    alone = v.condition(LONG)
    np.testing.assert_array_equal(out.elevation, alone.elevation)
    assert {c.evidence for c in alone.long_cuts} == {"not_evaluated"}


@pytest.mark.parametrize("make", [lambda: walled(slice(35, 65), 75.0), rough])
def test_r14_what_the_depressions_lost_and_gained_adds_up(make: Any) -> None:
    v = make()
    if v.native is None:
        v.native = native_like(v.raw, v.res)
        v.native.flm[:] = bed.FLM_ASTER
    out = v.condition(LONG)
    area = v.res**2
    change = np.where(out.domain_mask, out.elevation - out.surface_before, 0.0).sum() * area
    said = sum(d.fill_volume_m3 - d.cut_volume_m3 for d in out.depressions)
    assert said == pytest.approx(change, rel=1e-3)
    total = out.summary()
    whole = np.where(out.domain_mask, out.elevation - v.raw, 0.0).sum() * area
    assert total["raised_m3"] - total["lowered_m3"] == pytest.approx(whole, rel=1e-3)
    longer = (v.condition("glo-breach").cut_surface - out.cut_surface).sum() * area
    assert out.long_cuts
    assert sum(c.volume_m3 for c in out.long_cuts) == pytest.approx(longer, rel=1e-9)


def test_r14_a_bed_with_long_cuts_refuses_to_run_without_the_filling_mask() -> None:
    v = barred()
    v.native = dataclasses.replace(native_like(v.raw, v.res), flm=None)
    with pytest.raises(ValueError, match="filling mask"):
        v.condition(LONG)


# --- R5a ------------------------------------------------------------------------------------------


def side_outlet_run() -> Any:
    from serac.models.runout.params import SolverSettings, VoellmyParameters
    from serac.models.runout.solver import VoellmySolver

    v, basin = notched()
    out = v.condition("glo-breach")
    solver = VoellmySolver(
        bed=out.elevation,
        domain_mask=out.domain_mask,
        outflow_mask=out.outflow_mask,
        side_outlet_mask=out.side_outlet_mask,
        erodible_depth=np.zeros(v.raw.shape),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e6,
            ice_fraction=0.4,
            release_elevation_band_m=(1000.0, 5000.0),
            entrainment_coefficient=0.0,
            mu=0.02,
            xi_m_s2=1000.0,
        ),
        settings=SolverSettings(resolution_m=v.res, max_time_s=300.0),
    )
    river = (np.abs(v.offset) < 90.0) & (v.chainage > 2700.0) & (v.chainage < 3300.0)
    return solver.run(np.where(basin | river, 3.0, 0.0))


def test_r5a_the_volume_budget_closes_with_a_side_outlet_open() -> None:
    result = side_outlet_run()
    assert result.outflow_volume_m3 > 0.0
    assert abs(result.mass_balance["residual_m3"]) <= 1e-9 * result.initial_volume_m3


def test_r5a_lateral_outflow_is_reported_on_its_own() -> None:
    """Water put in the side basin leaves by its outlet, and is not called downstream outflow."""
    result = side_outlet_run()
    balance = result.mass_balance
    lateral = result.lateral_outflow_volume_m3
    assert lateral is not None and lateral > 0.0
    assert balance["lateral_outflow_volume_m3"] == lateral
    left = result.initial_volume_m3 + result.entrained_volume_m3 - result.final_volume_m3
    rest = left - result.outflow_volume_m3 - lateral
    assert abs(rest) <= 1e-9 * result.initial_volume_m3


# --- R8a ------------------------------------------------------------------------------------------


def test_r8a_the_bed_option_is_off_by_default() -> None:
    assert inspect.signature(terrain_module.build_terrain).parameters["bed"].default is None


@pytest.mark.parametrize("name", ["side_outlet_mask", "extension_mask"])
def test_the_member_runner_refuses_a_bed_whose_openings_are_not_declared(
    tmp_path: Path, name: str
) -> None:
    from serac.models.runout.runner import RunoutRunner

    v, _ = notched() if name == "side_outlet_mask" else looped()
    terrain = corridor(v, v.condition("glo-breach"))
    declared = getattr(terrain, name)
    RunoutRunner(tmp_path, terrain)
    one_short = declared.copy()
    one_short[tuple(np.argwhere(declared)[0])] = False
    for mask in (None, one_short):
        with pytest.raises(ValueError, match=name):
            RunoutRunner(tmp_path, dataclasses.replace(terrain, **{name: mask}))


def test_a_run_on_a_bed_counts_side_outflow_and_says_what_the_bed_is(tmp_path: Path) -> None:
    from serac.models.runout.params import SolverSettings, VoellmyParameters
    from serac.models.runout.runner import RunoutRunner
    from serac.models.runout.terrain import CONDITIONING_ASSUMPTION

    v, _ = notched()
    terrain = corridor(v, v.condition("glo-breach"))
    parameters = VoellmyParameters(
        release_volume_m3=1.0e6,
        ice_fraction=0.4,
        release_elevation_band_m=(2000.0, 6000.0),
        entrainment_coefficient=0.0,
        mu=0.02,
        xi_m_s2=1000.0,
    )
    settings = SolverSettings(resolution_m=v.res, max_time_s=120.0)
    record = RunoutRunner(tmp_path, terrain).run("one", parameters, settings).run_json
    results = record["results"]
    assert results["lateral_outflow_volume_m3"] > 0.0
    assert terrain.bed is not None
    assert set(terrain.bed.assumptions) <= set(record["assumptions"])
    assert CONDITIONING_ASSUMPTION not in record["assumptions"]
    assert record["terrain"]["river_bed"] == "glo-breach"


def test_the_fingerprint_tells_two_beds_apart() -> None:
    from serac.models.runout.runner import terrain_fingerprint

    v = silled()
    a = corridor(v, v.condition("glo-breach"))
    assert a.bed is not None
    renamed = dataclasses.replace(a.bed, spec=dataclasses.replace(a.bed.spec, bed_id="other"))
    moved = a.elevation.copy()
    moved[50, [4, 5]] = moved[50, [5, 4]] + np.float32(1.0)
    grounds = (
        a,
        dataclasses.replace(a, bed=renamed),
        dataclasses.replace(a, elevation=moved),
        dataclasses.replace(a, bed=None),
    )
    assert len({terrain_fingerprint(t) for t in grounds}) == 4


# --- the bed and the 4-connected carve ------------------------------------------------------------


def drained_terrain(v: Valley, bed_id: str, connectivity: Any) -> Any:
    native = v.native if v.native is not None else native_like(v.raw, v.res)
    return terrain_module._condition(
        v.raw,
        v.mask,
        v.outflow,
        v.chainage,
        v.offset,
        resolution_m=v.res,
        bed=bed.BedInputs(bed.BEDS[bed_id], native=native),
        connectivity=connectivity,
        corner_fill_tolerance_m=0.0,
    )


@pytest.mark.parametrize("bed_id", ["fill-open", "glo-breach", "multi-source"])
def test_the_bed_is_conditioned_before_the_carve(bed_id: str) -> None:
    """The bed already drains through faces, so a carve that runs after it finds nothing to cut.
    Run first, it would have cut the raw ground, and the bed would then have hidden that."""
    v = silled()
    plain, _, conditioned, _ = drained_terrain(v, bed_id, "links")
    carved, domain, after, cuts = drained_terrain(v, bed_id, "carve")
    assert cuts == []
    np.testing.assert_array_equal(plain, conditioned.elevation)
    np.testing.assert_allclose(carved[domain], after.elevation[domain], atol=1e-9)


def test_a_carve_after_the_bed_drains_to_the_side_outlets_too() -> None:
    v, _ = notched()
    _, domain, conditioned, cuts = drained_terrain(v, "glo-breach", "carve")
    assert conditioned.side_outlet_mask.any()
    assert cuts == []
    np.testing.assert_array_equal(domain, conditioned.domain_mask)


def test_a_bed_that_keeps_its_basins_cannot_be_carved() -> None:
    v = silled()
    with pytest.raises(ValueError, match="keeps basins open"):
        drained_terrain(v, "kept-barriers", "carve")
    with pytest.raises(ValueError, match="keeps basins open"):
        terrain_module.build_terrain(
            dem_path=Path("never-read.tif"),
            dem_sha256="",
            grid=None,  # type: ignore[arg-type]
            corridor_geoms_4326=[],
            frame=None,  # type: ignore[arg-type]
            connectivity="carve",
            bed=bed.BedInputs(bed.BEDS["kept-barriers"]),
        )
    _, _, conditioned, cuts = drained_terrain(v, "kept-barriers", "links")
    assert conditioned.kept_mask.any() and cuts == []


@pytest.mark.parametrize(("above_m", "shut"), [(0.0, 1), (1.0, 0)])
def test_the_report_counts_corner_links_that_a_side_outlet_shuts(above_m: float, shut: int) -> None:
    """Known gap 104 d. The river goes on across a corner, beside an outlet level with it or not."""
    path = Path(__file__).parents[3] / "scripts" / "runout_bed_report.py"
    spec = importlib.util.spec_from_file_location("runout_bed_report_under_test", path)
    assert spec is not None and spec.loader is not None
    report = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(report)
    ground = np.full((24, 24), 400.0)
    ground[8, :9] = 200.0 - 2.0 * np.arange(9)
    ground[8, 9:12] = 182.0
    ground[9, 12:] = 178.0 - 2.0 * np.arange(12)
    ground[7, 10] = 182.0 + above_m
    side, out = np.zeros((2, 24, 24), dtype=bool)
    side[7, 10] = out[9, 23] = True
    v = trough(rows=90, slope=0.05, floor_cells=3)
    terrain = corridor(v, v.condition("glo-breach"))
    terrain = dataclasses.replace(
        terrain,
        elevation=ground.astype(np.float32),
        domain_mask=np.ones(ground.shape, dtype=bool),
        outflow_mask=out,
        side_outlet_mask=side,
        offset_m=np.zeros(ground.shape, dtype=np.float32),
    )
    counted = report.links_shut_by_side_outlets(terrain)
    assert counted["shut_by_side_outlets"] == counted["within_300_m_of_the_river"] == shut
