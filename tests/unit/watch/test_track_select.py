"""The frozen track rule, on a fictional hillside whose best viewing side is known by hand."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.errors import SeracError
from serac.models.watch.raster import GriddedDem
from serac.models.watch.track_select import (
    BurstScene,
    rule_digest,
    select_track,
    stable_burst_ids,
)

START = datetime(2020, 1, 1, tzinfo=UTC)
END = START + timedelta(days=1452)
AOI_BBOX = (79.2, 29.9, 79.6, 30.9)


def _west_facing_hillside(slope_deg: float) -> GriddedDem:
    """Elevation rises eastwards, so every pixel faces west."""
    grid = GridSpec(
        aoi_id="fictional",
        epsg=32644,
        resolution_m=30.0,
        x_min=300_000.0,
        y_min=3_300_000.0,
        x_max=300_600.0,
        y_max=3_300_600.0,
        width=20,
        height=20,
    )
    rise = np.tan(np.radians(slope_deg)) * 30.0
    elevation = np.tile(np.arange(20, dtype=np.float64) * rise, (20, 1))
    return GriddedDem(grid, elevation, "synthetic", "0" * 64, "bilinear")


def _burst(path: int, direction: str, when: datetime) -> BurstScene:
    """An 80 km by 20 km footprint whose short edge runs along a 350 or 190 degree heading."""
    lean = -0.035 if direction == "ASCENDING" else 0.035
    footprint = [(79.0, 30.0), (79.8, 30.0), (79.8 + lean, 30.2), (79.0 + lean, 30.2)]
    return BurstScene(path, direction, "IW2", f"{path:03d}_1_IW2", when, footprint, "VV")


@pytest.mark.parametrize(("slope_deg", "lays_over"), [(50.0, True), (30.0, False)])
def test_only_the_track_a_steep_slope_faces_loses_it_to_layover(
    slope_deg: float, lays_over: bool
) -> None:
    """An ascending satellite is west of its target, so a steep west face lays over for it.

    The descending pass, to the east, sees the same face as a back slope: 50 degrees is short
    of the 51.7 degree shadow limit at IW2 incidence, so it images all of it. This is the case
    the swapped masks got backwards, handing the terrain to the track that cannot see it.
    """
    dates = [START + timedelta(days=12 * i) for i in range(122)]
    bursts = [_burst(1, "ASCENDING", d) for d in dates]
    bursts += [_burst(2, "DESCENDING", d) for d in dates]
    selection = select_track(
        bursts,
        _west_facing_hillside(slope_deg),
        aoi_id="fictional",
        aoi_bbox=AOI_BBOX,
        window_start=START,
        window_end=END,
    )
    ascending, descending = selection.candidates
    assert (ascending.layover_fraction > 0.8) is lays_over
    assert ascending.eligible is not lays_over
    assert descending.layover_fraction == 0.0
    assert descending.shadow_fraction == 0.0
    assert selection.selected_path == 2


def _swath_burst(number: int, subswath: str, when: datetime, lon0: float) -> BurstScene:
    lat = 30.0 + 0.2 * number
    footprint = [
        (lon0, lat),
        (lon0 + 0.8, lat),
        (lon0 + 0.835, lat + 0.2),
        (lon0 + 0.035, lat + 0.2),
    ]
    burst_id = f"019_{number}_{subswath}"
    return BurstScene(19, "DESCENDING", subswath, burst_id, when, footprint, "VV")


def test_a_track_is_scored_at_the_subswaths_that_would_be_processed() -> None:
    """HyP3 takes four bursts here, and all four that cover this AOI best are in IW1.

    The listing also holds IW2 bursts that clip its edge. Averaging the two nominal angles
    scores a geometry nobody will process: at Langtang that put path 19 at 35.6 instead of 32.9
    degrees, and that was all of its lead over path 121.
    """
    dates = [START + timedelta(days=12 * i) for i in range(122)]
    bursts = [_swath_burst(n, "IW1", d, 79.0) for d in dates for n in range(4)]
    bursts += [_swath_burst(n, "IW2", d, 79.55) for d in dates for n in range(4)]
    selection = select_track(
        bursts,
        _west_facing_hillside(30.0),
        aoi_id="fictional",
        aoi_bbox=AOI_BBOX,
        window_start=START,
        window_end=END,
    )
    (track,) = selection.candidates
    assert track.subswaths == ["IW1", "IW2"]
    assert track.processed_subswaths == ["IW1"]
    assert track.incidence_deg == pytest.approx(32.9)


@pytest.mark.parametrize(
    "footprint",
    [
        [(79.0, 30.0), (79.8, 30.0)],
        [(79.0, 30.0), (79.8, 30.2), (79.8, 30.0), (79.0, 30.2)],
        [],
    ],
    ids=["two points", "crossed", "empty"],
)
def test_a_malformed_footprint_is_an_error_that_names_the_burst(
    footprint: list[tuple[float, float]],
) -> None:
    """Counted as "no overlap" it would quietly change which bursts are processed."""
    good = _burst(1, "ASCENDING", START)
    bad = replace(good, full_burst_id="001_2_IW2", footprint=footprint)
    with pytest.raises(SeracError, match="001_2_IW2"):
        stable_burst_ids([good, bad], aoi_bbox=AOI_BBOX, max_bursts=4)


def test_the_frozen_rule_text_is_unchanged() -> None:
    """The v1 rule stands as written; only the masks it calls were wrong. sha256 as committed."""
    assert rule_digest() == "d6c159600c5b71f0b1d1cfff177b6e61c99bd321fa23ce5520c6f70db299df06"
