"""Forecasts are scored only on the ground the tracers covered (AMENDMENTS.md, A26).

Everything here is synthetic: the invented plane, and outlines drawn on it for the test.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pytest
from numpy.typing import NDArray
from shapely.geometry import box

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark.evaluate import (
    Event,
    _footprint_score,
    _predictions,
    _traced_on,
    learn,
    load_event,
    primary_events,
    score_baselines,
    traced_cells,
)
from serac.benchmark.packs import (
    FROZEN_OUTLINES_DIR,
    EventInputs,
    EventObservations,
    PackError,
    load_inputs,
    load_observations,
)
from serac.benchmark.protocol import load_protocol
from serac.benchmark.report import render_baselines
from serac.benchmark.simulate import MemberResult, Site, build_site, region_cells

BOOL = NDArray[np.bool_]
PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
CUT_M = 2000.0
"""Chainage at which the made-up tracers began their line."""
END_M = 4000.0


def flooded(site: Site, first_m: float, last_m: float) -> BOOL:
    """A straight band of flow along the path."""
    along = (site.chainage_m >= first_m) & (site.chainage_m <= last_m)
    return along & (site.offset_m <= 150.0) & ~site.edge


@pytest.fixture
def ground(repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Site, Event]:
    """The plane, an outline drawn around the band below the cut, and the limit at the cut."""
    monkeypatch.chdir(repo_root)
    inputs = load_inputs(repo_root / PACKS, "plane")
    site = build_site(repo_root, inputs)
    w = site.window
    rows, cols = np.nonzero(flooded(site, CUT_M, END_M))
    west, east = w.west + cols.min() * w.cell, w.west + (cols.max() + 1) * w.cell
    north, south = w.north - rows.min() * w.cell, w.north - (rows.max() + 1) * w.cell
    file = tmp_path / FROZEN_OUTLINES_DIR / "plane.geojson"
    file.parent.mkdir(parents=True)
    line = gpd.GeoDataFrame(geometry=[box(west, south, east, north)], crs=w.epsg)
    line.to_file(file, driver="GeoJSON")
    document = json.loads(load_observations(repo_root / PACKS, "plane").model_dump_json())
    first = document["endpoints"][0]
    document["endpoints"].append(
        {
            **first,
            "id": "deposit_area",
            "quantity": "area_km2",
            "role": "secondary",
            "area_of": "deposit",
            "on_traced_ground": True,
        }
    )
    document["outline"] = {
        "kind": "polygon",
        "path": (FROZEN_OUTLINES_DIR / file.name).as_posix(),
        "sha256": sha256_of_file(file),
        "committed": False,
        "epsg": w.epsg,
        "source": first["sources"][0],
        "caveat": "drawn for a test",
    }
    document["traced_ground"] = {  # the plane falls towards the south
        "epsg": w.epsg,
        "max_northing_m": north,
        "on_land_only": False,
        "rule": "synthetic",
    }
    return site, Event(inputs, EventObservations.model_validate(document))


def score(root: Path, site: Site, event: Event, cells: BOOL) -> dict[str, Any]:
    out = _footprint_score(
        root, event, cells.astype(np.float64), site.window, _traced_on(event, site)
    )
    assert out is not None
    return out


def test_a_correct_model_that_floods_the_upper_valley_is_not_penalised(
    ground: tuple[Site, Event], tmp_path: Path
) -> None:
    """Flow has to come from the source, so it covers ground that the tracers left out."""
    site, event = ground
    whole, below = flooded(site, 0.0, END_M), flooded(site, CUT_M, END_M)
    assert whole.sum() > 1.5 * below.sum()
    right = score(tmp_path, site, event, whole)
    assert right == score(tmp_path, site, event, below)
    assert right["forecast_km2"] == right["observed_km2"] > 0
    assert right["traced_ground_only"] and right["caveat"] == "drawn for a test"

    unlimited = Event(event.inputs, event.observed.model_copy(update={"traced_ground": None}))
    upstream = float((whole & ~below).sum()) * site.cell_m**2 / 1e6
    before = score(tmp_path, site, unlimited, whole)["score_km2"]
    assert before > right["score_km2"] + 0.8 * upstream


def test_a_wrong_model_is_still_penalised_on_the_traced_ground(
    ground: tuple[Site, Event], tmp_path: Path
) -> None:
    site, event = ground
    right, short, far = (
        score(tmp_path, site, event, flooded(site, 0.0, last))["score_km2"]
        for last in (END_M, 3000.0, 5500.0)
    )
    assert short > 2 * right
    assert far > 2 * right


def test_the_outline_does_not_fade_at_the_cut(ground: tuple[Site, Event], tmp_path: Path) -> None:
    """The cut is where tracing began and no edge of the deposit, so a cell there counts in full."""
    site, event = ground
    whole = flooded(site, 0.0, END_M)
    rows, cols = np.nonzero(flooded(site, CUT_M, END_M))
    hole = whole.copy()
    hole[rows.min(), (cols.min() + cols.max()) // 2] = False
    missed = (
        score(tmp_path, site, event, hole)["score_km2"]
        - score(tmp_path, site, event, whole)["score_km2"]
    )
    assert missed == pytest.approx(site.cell_m**2 / 1e6)


@pytest.mark.parametrize("refinement", [1, 2])
def test_a_deposit_area_is_counted_below_the_cut_only(
    ground: tuple[Site, Event], repo_root: Path, tmp_path: Path, refinement: int
) -> None:
    _, event = ground
    site = build_site(repo_root, event.inputs, refinement=refinement)
    obs = event.observed.endpoint("deposit_area")
    members = []
    for first_m in (0.0, CUT_M + 100.0):
        depth = np.where(flooded(site, first_m, END_M), 5.0, 0.0).astype(np.float32)
        members.append(tmp_path / f"{first_m:.0f}.npz")
        MemberResult(depth, depth, (depth,) * 3, 100.0, False, 0.0).save(members[-1], np.zeros(4))
    whole, part = _predictions(site, members, obs, 0, event)[:, 0]
    with pytest.raises(ValueError, match="which ground was traced"):
        _predictions(site, members, obs, 0)
    expected = flooded(site, 0.0, END_M) & _traced_on(event, site)
    assert whole == pytest.approx(expected.sum() * site.cell_m**2 / 1e6)
    assert 0 < part < whole
    everywhere = obs.model_copy(update={"on_traced_ground": False})
    assert _predictions(site, members[:1], everywhere, 0, event)[0, 0] > 1.4 * whole


def test_the_limits_are_read_at_cell_centres_and_leave_out_the_lake(
    ground: tuple[Site, Event],
) -> None:
    site, event = ground
    window, limits = site.window, event.observed.traced_ground
    assert limits is not None
    band = {
        "min_northing_m": window.north - 20 * window.cell,
        "max_northing_m": window.north - 10 * window.cell,
    }

    def cells(land: BOOL, **more: Any) -> BOOL:
        kept = limits.model_copy(update={**band, **more})
        found = traced_cells(
            event.observed.model_copy(update={"traced_ground": kept}), land, window
        )
        assert found is not None
        return found

    land = region_cells(site, None).copy()
    land[12, 3] = False
    assert np.flatnonzero(cells(land).any(axis=1)).tolist() == list(range(10, 20))
    assert cells(land)[10:20].all()
    assert not cells(land, on_land_only=True)[12, 3]
    # Aru's only limit is an eastern one
    east = cells(land, min_easting_m=window.west + 5 * window.cell)
    assert np.flatnonzero(east.any(axis=0)).tolist() == list(range(5, land.shape[1]))
    with pytest.raises(PackError, match="traced ground is in EPSG:4326"):
        cells(land, epsg=4326)


def test_the_limits_apply_to_the_baselines_that_fill_an_area(repo_root: Path) -> None:
    """Aru's committed scores, recomputed from the committed terrain, with and without the limit."""
    protocol = load_protocol(repo_root)
    events = {
        site: load_event(repo_root, event_id) for site, event_id in primary_events(protocol).items()
    }
    aru, learned = events["ARU"], learn(events, "ARU")
    floors = protocol["structural_error_sigma_ln"]
    limited = score_baselines(repo_root, aru, learned, floors)
    table = json.loads(
        (repo_root / "reports/runout_benchmark/baselines.json").read_text(encoding="utf-8")
    )["sites"]["ARU"]["endpoints"]
    free = Event(
        aru.inputs,
        aru.observed.model_copy(update={"traced_ground": None}),
    )
    unlimited = score_baselines(repo_root, free, learned, floors)
    area = "deposit_area_on_land"
    for name in ("B3", "B3s"):
        for endpoint, key in ((area, "score_ln"), ("footprint", "score_km2")):
            now = limited[endpoint][name][key]
            assert now == pytest.approx(table[endpoint][name][key], abs=2e-6)
            assert now != pytest.approx(unlimited[endpoint][name][key], rel=0.01)


def test_a_traced_file_with_more_than_one_line_is_refused(
    ground: tuple[Site, Event], tmp_path: Path
) -> None:
    site, event = ground
    outline = event.observed.outline
    assert outline is not None
    file = tmp_path / outline.path
    line = gpd.read_file(file)
    two = [*line.geometry, box(0, 0, 1, 1)]
    gpd.GeoDataFrame(geometry=two, crs=line.crs).to_file(file, driver="GeoJSON")
    changed = outline.model_copy(update={"sha256": sha256_of_file(file)})
    event = Event(event.inputs, event.observed.model_copy(update={"outline": changed}))
    with pytest.raises(PackError, match="more than the one frozen line"):
        score(tmp_path, site, event, flooded(site, 0.0, END_M))


def test_the_report_prints_what_must_be_read_beside_a_score(repo_root: Path) -> None:
    report = repo_root / "reports/runout_benchmark"
    table = json.loads((report / "baselines.json").read_text(encoding="utf-8"))["sites"]
    text = render_baselines(table)
    # `baselines.json` has its keys sorted, so the order of the lines can differ from the file's
    assert sorted(text.splitlines()) == sorted(
        (report / "baselines.md").read_text(encoding="utf-8").splitlines()
    )
    assert "- ARU, deposit_area_on_land: The interval is that of A7" in text
    assert "- FLA, fan_area_2015: The published 8 km2 lies outside this interval" in text
    assert "- KOL, reach: The sources mix two kinds of distance" in text
    for site in ("ARU", "FLA", "KOL"):
        assert f"- {site}, B3*: squared error" in text
        assert f"- {site}, read beside the score: " in text
    assert "- BLA, B3: squared error" in text


def test_a_forecast_cannot_read_the_traced_ground() -> None:
    """The limits come from what happened, so they are not among a forecast's inputs."""
    assert not {"traced_ground", "outline"} & set(EventInputs.model_fields)
