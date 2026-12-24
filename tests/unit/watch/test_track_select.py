"""The frozen track rule, on a fictional hillside whose best viewing side is known by hand."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from serac.domain.geo import GridSpec
from serac.models.watch.raster import GriddedDem
from serac.models.watch.track_select import BurstScene, rule_digest, select_track

START = datetime(2020, 1, 1, tzinfo=UTC)
END = START + timedelta(days=1452)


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
        window_start=START,
        window_end=END,
    )
    ascending, descending = selection.candidates
    assert (ascending.layover_fraction > 0.8) is lays_over
    assert ascending.eligible is not lays_over
    assert descending.layover_fraction == 0.0
    assert descending.shadow_fraction == 0.0
    assert selection.selected_path == 2


def test_the_frozen_rule_text_is_unchanged() -> None:
    """The v1 rule stands as written; only the masks it calls were wrong. sha256 as committed."""
    assert rule_digest() == "d6c159600c5b71f0b1d1cfff177b6e61c99bd321fa23ce5520c6f70db299df06"
