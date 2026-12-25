"""Channel depth, lake volume and breach peak: the three inputs of the v0 damming numbers.

The terrain here is synthetic, built in-process: a straight river on a constant slope, with or
without banks. The dam failures are real published cases, each cited where it is used.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.models.runout.cascade import (
    BREACH_ASSUMPTION,
    COSTA_LANDSLIDE_A,
    COSTA_LANDSLIDE_CASES,
    COSTA_LANDSLIDE_K,
    MIN_CHANNEL_DEPTH_M,
    Constriction,
    breach_hydrograph,
    breach_peak_discharge,
    breach_peak_envelope_m3s,
    constriction_at,
    damming_index,
    find_constrictions,
    outside_the_fitted_dams,
    secondary_surge,
)
from serac.models.runout.corridor import CorridorFrame
from serac.models.runout.terrain import CorridorTerrain
from serac.models.runout.valley import ValleyGeometry, measure_valley

RES = 30.0
ROWS, COLS = 61, 200
RIVER_ROW = 30
CHAINAGE = np.arange(COLS) * RES


def _valley(slope: float, *, left_bank_m: float = 0.0, right_bank_m: float = 0.0) -> ValleyGeometry:
    """A river flowing along +x on a constant slope, three cells wide, between two flat banks."""
    y_max = 3_100_020.0 + ROWS * RES
    grid = GridSpec(
        aoi_id="test-aoi",
        epsg=32645,
        resolution_m=RES,
        x_min=300_000.0,
        y_min=3_100_020.0,
        x_max=300_000.0 + COLS * RES,
        y_max=y_max,
        width=COLS,
        height=ROWS,
    )
    rows = np.arange(ROWS)
    bank = np.where(rows < RIVER_ROW - 1, left_bank_m, 0.0)
    bank = np.where(rows > RIVER_ROW + 1, right_bank_m, bank)
    bed = (4000.0 - slope * CHAINAGE)[None, :] + bank[:, None]
    mask = np.ones((ROWS, COLS), dtype=bool)
    outflow = np.zeros_like(mask)
    outflow[:, -1] = True
    offsets = (RIVER_ROW - rows) * RES
    terrain = CorridorTerrain(
        grid=grid,
        elevation_raw=bed.astype(np.float32),
        elevation=bed.astype(np.float32),
        domain_mask=mask,
        outflow_mask=outflow,
        erodible_depth=np.zeros((ROWS, COLS), dtype=np.float32),
        chainage_m=np.broadcast_to(CHAINAGE, (ROWS, COLS)).astype(np.float32),
        offset_m=np.broadcast_to(offsets[:, None], (ROWS, COLS)).astype(np.float32),
        frame_valid=mask,
        fill_cells=0,
        fill_volume_m3=0.0,
        unreachable_cells=0,
        dem_sha256="0" * 64,
        dem_path="tests/synthetic-valley",
    )
    points = np.column_stack(
        [grid.x_min + CHAINAGE + RES / 2, np.full(COLS, y_max - (RIVER_ROW + 0.5) * RES)]
    )
    frame = CorridorFrame(
        epsg=32645,
        spacing_m=RES,
        half_width_m=900.0,
        points=points,
        chainage=CHAINAGE,
        tangent=np.tile([1.0, 0.0], (COLS, 1)),
        normal=np.tile([0.0, 1.0], (COLS, 1)),
        curvature=np.zeros(COLS),
        smooth_sigma_m=0.0,
    )
    return measure_valley(terrain, frame)


def _site(valley: ValleyGeometry) -> Constriction:
    site = constriction_at(valley, 4500.0)
    assert site is not None
    return site


# -- channel depth -------------------------------------------------------------------------------


@pytest.mark.parametrize("slope", [0.005, 0.05, 0.3])
def test_a_slope_with_no_channel_has_no_damming_site(slope: float) -> None:
    """These ramps used to report channels 7.5, 75 and 450 m deep: the river's own descent."""
    bed = 4000.0 - slope * CHAINAGE
    valley = _valley(slope)
    assert np.nanmax(valley.bank_relief_at(CHAINAGE)) == pytest.approx(0.0, abs=1e-3)
    assert find_constrictions(CHAINAGE, bed, valley=valley) == []


@pytest.mark.parametrize("slope", [0.0, 0.05, 0.3])
def test_channel_depth_is_the_lower_bank_whatever_the_slope(slope: float) -> None:
    valley = _valley(slope, left_bank_m=80.0, right_bank_m=40.0)
    sites = find_constrictions(CHAINAGE, 4000.0 - slope * CHAINAGE, valley=valley)
    assert sites
    for site in sites:
        assert site.channel_depth_m == pytest.approx(40.0, abs=1e-2)


def test_a_channel_the_dem_cannot_resolve_is_never_a_site() -> None:
    """A 3 m bank is below the DEM's own noise; dividing by it gives an index of any size."""
    bed = 4000.0 - 0.02 * CHAINAGE
    shallow = _valley(0.02, left_bank_m=3.0, right_bank_m=80.0)
    assert np.nanmax(shallow.bank_relief_at(CHAINAGE)) == pytest.approx(3.0, abs=1e-2)
    assert find_constrictions(CHAINAGE, bed, valley=shallow) == []
    assert constriction_at(shallow, 4500.0) is None
    assert constriction_at(_valley(0.02), 4500.0) is None

    resolved = _valley(0.02, left_bank_m=MIN_CHANNEL_DEPTH_M + 1.0, right_bank_m=80.0)
    assert find_constrictions(CHAINAGE, bed, valley=resolved)
    with pytest.raises(ValueError, match="channel depth"):
        Constriction(
            chainage_m=4500.0, channel_depth_m=0.0, valley_depth_m=0.0, basin=_site(resolved).basin
        )


@pytest.mark.parametrize("deposit", [math.nan, math.inf, -5.0])
def test_an_unmeasured_deposit_is_refused_rather_than_read_as_no_lake(deposit: float) -> None:
    """NaN used to come back as a zero lake and a zero peak: "nothing to release"."""
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=100.0)
    site = _site(valley)
    with pytest.raises(ValueError, match="deposit"):
        damming_index(site, deposit)
    with pytest.raises(ValueError, match="crest"):
        site.basin.fill(math.nan)


# -- lake volume ---------------------------------------------------------------------------------


def _lake_volume(slope: float, height: float) -> float:
    valley = _valley(slope, left_bank_m=100.0, right_bank_m=100.0)
    indicator = damming_index(_site(valley), height)
    assert not indicator.lake_truncated
    return indicator.lake_volume_m3


def test_lake_volume_is_the_wedge_the_bed_actually_holds() -> None:
    """A 90 m wide floor on a constant slope holds W H^2 / 2S behind a crest H high."""
    for slope in (0.01, 0.02, 0.04):
        assert _lake_volume(slope, 20.0) == pytest.approx(90.0 * 20.0**2 / (2 * slope), rel=0.07)
    assert _lake_volume(0.01, 20.0) == pytest.approx(4 * _lake_volume(0.04, 20.0), rel=0.1)


def test_the_crest_stops_where_the_valley_would_spill() -> None:
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=30.0)
    site = _site(valley)
    assert damming_index(site, 90.0).dam_height_m == 30.0
    assert damming_index(site, 90.0).lake_volume_m3 == damming_index(site, 30.0).lake_volume_m3


def test_a_deposit_deeper_than_the_near_bank_still_dams_a_v_shaped_valley() -> None:
    """The near bank sets the index; the valley side, still rising, sets how high water stands."""
    basin = _site(_valley(0.02, left_bank_m=100.0, right_bank_m=100.0)).basin
    site = Constriction(chainage_m=4500.0, channel_depth_m=20.0, valley_depth_m=90.0, basin=basin)
    indicator = damming_index(site, 60.0)
    assert indicator.index == pytest.approx(3.0)
    assert indicator.dam_height_m == 60.0


def test_a_lake_that_reaches_the_edge_of_the_corridor_says_so() -> None:
    valley = _valley(0.001, left_bank_m=100.0, right_bank_m=100.0)
    assert damming_index(_site(valley), 20.0).lake_truncated


def test_a_peak_from_a_truncated_lake_says_it_is_a_floor_wherever_it_goes() -> None:
    """The peak rises with the volume, so a lower-bound lake makes every figure a floor."""
    truncated = damming_index(_site(_valley(0.001, left_bank_m=100.0, right_bank_m=100.0)), 20.0)
    hydrograph = breach_hydrograph(truncated)
    surge = secondary_surge(truncated, hydrograph, 60_000.0)
    assert surge is not None
    assert hydrograph.lake_is_lower_bound
    assert hydrograph.as_dict()["lake_is_lower_bound"] is True
    for peak in (hydrograph.peak_discharge_m3s, surge.peak_discharge_m3s):
        assert "lower bound" in (peak.notes or "")
        assert "not an upper bound" in (peak.notes or "")

    closed = damming_index(_site(_valley(0.02, left_bank_m=100.0, right_bank_m=100.0)), 20.0)
    whole = breach_hydrograph(closed)
    assert whole.as_dict()["lake_is_lower_bound"] is False
    assert "lower bound" not in (whole.peak_discharge_m3s.notes or "")


def test_every_end_of_the_peak_and_drain_time_rises_with_the_lake() -> None:
    """What makes "floor" true for the low, central and high values and for the drain times."""
    volumes = np.geomspace(1.0e3, 1.0e10, 60)
    for height in (5.0, 50.0, 187.0):
        peaks = [breach_peak_discharge(height, v) for v in volumes]
        for ends in (
            [p.low for p in peaks],
            [p.best or 0.0 for p in peaks],
            [p.high for p in peaks],
        ):
            assert np.all(np.diff(ends) > 0.0)
            assert np.all(np.diff(2.0 * volumes / np.asarray(ends)) > 0.0)


# -- breach peak ---------------------------------------------------------------------------------


def test_the_regression_is_the_one_its_own_table_gives() -> None:
    """Guards the transcription: refitting Costa's table 6 must return his equation 22."""
    x = np.log([h * v for _, h, v, _ in COSTA_LANDSLIDE_CASES])
    y = np.log([q for *_, q in COSTA_LANDSLIDE_CASES])
    exponent, intercept = np.polyfit(x, y, 1)
    residual = y - intercept - exponent * x
    r_squared = 1.0 - (residual**2).sum() / ((y - y.mean()) ** 2).sum()
    assert math.exp(intercept) == pytest.approx(COSTA_LANDSLIDE_K, rel=0.01)
    assert exponent == pytest.approx(COSTA_LANDSLIDE_A, abs=0.005)
    assert r_squared == pytest.approx(0.76, abs=0.005)


@pytest.mark.parametrize(
    ("height_m", "volume_m3", "observed_m3s"),
    [
        # Mayunmarca, Peru, 1974: Costa (1985) table 6, one of the nine fitted cases
        (170.0, 670.0e6, 10_000.0),
        # Tangjiashan, China, 2008: lowest crest 82 m, lake on 7 June, observed peak.
        # Fan et al. (2012), doi:10.5194/nhess-12-3031-2012. Not in the fit. Breached through
        # an excavated spillway, so this is a mitigated peak
        (82.0, 2.47e8, 6_500.0),
        # Xiaogangjian, China, 2008: Chang & Zhang (2010), doi:10.5194/nhess-10-933-2010.
        # Not in the fit. Breached through a blasted channel, so also a mitigated peak
        (70.0, 12.0e6, 3_000.0),
    ],
)
def test_the_peak_range_contains_documented_landslide_dam_failures(
    height_m: float, volume_m3: float, observed_m3s: float
) -> None:
    peak = breach_peak_discharge(height_m, volume_m3)
    assert peak.unit == "m3/s"
    assert peak.low < observed_m3s < peak.high
    assert peak.best is not None
    assert observed_m3s / 3.0 < peak.best < observed_m3s * 3.0
    assert observed_m3s < breach_peak_envelope_m3s(height_m, volume_m3)


def test_both_relations_return_hand_computed_values() -> None:
    """H 50 m and V 2 million m3 give H V = 100, so a slip in the volume unit cannot pass.

    100^0.43 = 7.2444 and 100^0.44 = 7.5858.
    """
    assert breach_peak_discharge(50.0, 2.0e6).best == pytest.approx(181.0 * 7.2444, rel=1e-4)
    assert breach_peak_envelope_m3s(50.0, 2.0e6) == pytest.approx(1150.0 * 7.5858, rel=1e-4)


def test_the_breach_assumption_states_what_costa_recommends_the_equation_for() -> None:
    assert "reconstructing past peaks" in BREACH_ASSUMPTION
    assert "envelope" in BREACH_ASSUMPTION


def test_the_central_peak_stays_below_the_published_envelope() -> None:
    """The constants this replaced passed the envelope at five of six committed sites."""
    for height in (5.0, 50.0, 187.0, 300.0):
        for volume in (1.0e6, 1.0e7, 1.05e8, 1.0e9):
            best = breach_peak_discharge(height, volume).best
            assert best is not None
            assert best < breach_peak_envelope_m3s(height, volume)
    # M4-6's own example: 0.0026 (V H)^0.79 gave 352,244 m3/s at km 7.9
    assert breach_peak_envelope_m3s(187.1, 105.0e6) < 352_244.0


def test_the_peak_range_is_as_wide_as_the_scatter_and_widens_away_from_the_data() -> None:
    middle = breach_peak_discharge(40.0, 10.0e6)
    far = breach_peak_discharge(5.0, 2.0e3)
    assert middle.high / middle.low > 50.0
    assert far.high / far.low > middle.high / middle.low
    assert "Extrapolated" in (far.notes or "")
    assert "Extrapolated" not in (middle.notes or "")
    assert outside_the_fitted_dams(5.0, 2.0e3)
    assert not outside_the_fitted_dams(40.0, 10.0e6)
    observed = [breach_peak_discharge(h, v * 1e6) for _, h, v, _ in COSTA_LANDSLIDE_CASES]
    for peak, (*_, q) in zip(observed, COSTA_LANDSLIDE_CASES, strict=True):
        assert peak.low < q < peak.high


def test_no_lake_means_no_breach_wave() -> None:
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=100.0)
    hydrograph = breach_hydrograph(damming_index(_site(valley), 0.0))
    assert hydrograph.lake_volume_m3 == 0.0
    assert hydrograph.peak_discharge_m3s.high == 0.0
    assert hydrograph.discharge_at(10.0) == 0.0


def test_a_breach_outside_the_fitted_dams_says_so() -> None:
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=100.0)
    tiny = breach_hydrograph(damming_index(_site(valley), 2.0))
    assert tiny.lake_volume_m3 > 0.0
    fitted = breach_hydrograph(damming_index(_site(valley), 60.0))
    for hydrograph, expected in ((tiny, True), (fitted, False)):
        assert hydrograph.extrapolated is expected
        assert hydrograph.as_dict()["extrapolated"] is expected


def test_a_higher_peak_empties_the_lake_sooner() -> None:
    valley = _valley(0.02, left_bank_m=100.0, right_bank_m=100.0)
    hydrograph = breach_hydrograph(damming_index(_site(valley), 30.0))
    shortest, longest = hydrograph.total_time_range_s
    assert shortest < hydrograph.total_time_s < longest
    assert 0.5 * hydrograph.peak_discharge_m3s.high * shortest == pytest.approx(
        hydrograph.lake_volume_m3
    )
