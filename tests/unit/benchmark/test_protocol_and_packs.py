"""The gate on the solver, and what the real event packs promise."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import numpy as np
import pytest

from serac.adapters.eo.cog_window import read_grid
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.benchmark import emplace
from serac.benchmark.packs import (
    FROZEN_OUTLINES_DIR,
    PACKS_DIR,
    Basis,
    EventInputs,
    PackError,
    Quantity,
    dump_pack,
    event_ids,
    load_inputs,
    load_observations,
)
from serac.benchmark.profile import drainage, energy_line_stop, trace
from serac.benchmark.protocol import (
    GATE_IDS,
    PROTOCOL_SHA256,
    TARGET_EVENT,
    GateReport,
    ProtocolError,
    SolverNotAdmittedError,
    load_gates,
    load_protocol,
    parse_version,
    refusals,
    require_admitted,
)

SYNTHETIC = Path("tests/fixtures/synthetic/runout_benchmark")
SHAKEDOWN = "aru-co-2016-09"


def gates(version: str = "0.4.0", **status: str) -> GateReport:
    failing = [g for g in ("G7", "G8", "G9") if status.get(g) == "xfail"]
    rows = [
        {
            "id": g,
            "status": "met" if status.get(g, "met") == "xfail" else status.get(g, "met"),
            "measured": "test",
            "evidence": "test",
        }
        for g in GATE_IDS
    ]
    if failing:
        rows[13]["status"] = "not_met"
    return GateReport.model_validate(
        {
            "solver_version": version,
            "solver_commit": "a" * 40,
            "gates": rows,
            "expected_failures": failing,
        }
    )


# -- the gate --------------------------------------------------------------------------------------


@pytest.mark.parametrize("version", ["0.1.0", "0.2.0", "0.3.0"])
def test_versions_the_protocol_calls_wrong_are_refused_whatever_the_gates_say(version: str) -> None:
    with pytest.raises(SolverNotAdmittedError, match=r"newer than v0\.3\.0"):
        require_admitted(version, gates(version))


def test_a_new_version_needs_a_gate_report_of_its_own() -> None:
    assert refusals("0.4.0", gates("0.4.0")) == []
    assert "no gate report" in refusals("0.4.0", None)[0]
    assert "for solver v0.4.0, not v0.5.0" in refusals("0.5.0", gates("0.4.0"))[0]


@pytest.mark.parametrize("gate", ["G1", "G2", "G3", "G4", "G8", "G12", "G13"])
@pytest.mark.parametrize("status", ["not_met", "not_measured", "not_built"])
def test_a_blanket_gate_stops_everything(gate: str, status: str) -> None:
    with pytest.raises(SolverNotAdmittedError, match=f"{gate} is {status}"):
        require_admitted("0.4.0", gates(**{gate: status}))


def test_a_partial_gate_blocks_only_what_the_protocol_names() -> None:
    report = require_admitted("0.4.0", gates(G5="not_met", G9="not_met", G10="not_met"))
    assert report.blocked("CHA", "arrival", "arrival_T3") == ["G5"]
    assert report.blocked("CHA", "arrival", "arrival_T4") == ["G5", "G10"]
    assert report.blocked("KOL", "reach", "reach") == ["G5"]
    assert report.blocked("BLA", "reach", "reach_down_valley") == ["G9"]
    assert report.blocked("ARU", "area", "deposit_area_on_land") == []


def test_an_expected_failure_counts_as_a_failure() -> None:
    assert gates(G9="xfail").blocked("BLA", "reach", "reach_down_valley") == ["G9"]
    with pytest.raises(SolverNotAdmittedError, match="G8"):
        require_admitted("0.4.0", gates(G8="xfail"))


@pytest.mark.parametrize("text", ["0.4", "0.4.0-rc1", "0.4.0.dev1", "v0.4.0", ""])
def test_only_a_finished_version_counts(text: str) -> None:
    with pytest.raises(SolverNotAdmittedError, match="not of the form"):
        parse_version(text)


def test_the_committed_gate_report_refuses_its_own_solver(repo_root: Path) -> None:
    report = load_gates(repo_root)
    assert refusals(report.solver_version, report)


def test_an_edited_protocol_is_refused(repo_root: Path, tmp_path: Path) -> None:
    from tests.unit import test_runout_benchmark_preregistration as pinned

    assert pinned.PROTOCOL_SHA256 == PROTOCOL_SHA256
    copy = tmp_path / "reports/runout_benchmark/protocol.json"
    copy.parent.mkdir(parents=True)
    text = (repo_root / "reports/runout_benchmark/protocol.json").read_text(encoding="utf-8")
    copy.write_text(text.replace('"min_mean_skill": 0.1', '"min_mean_skill": 0.0'))
    with pytest.raises(ProtocolError, match="not the registered"):
        load_protocol(tmp_path)


# -- blindness -------------------------------------------------------------------------------------


def test_only_the_scoring_step_can_open_an_observation(repo_root: Path) -> None:
    package = repo_root / "src/serac/benchmark"
    readers, target_readers = set(), set()
    for path in package.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.ImportFrom) else []
            if "load_observations" in names or "EventObservations" in names:
                readers.add(path.name)
            if "load_target_record" in names or "MassMovementEvent" in names:
                target_readers.add(path.name)
            if isinstance(node, ast.ImportFrom | ast.Import) and path.name != "evaluate.py":
                module = getattr(node, "module", None) or ""
                assert "benchmark.evaluate" not in module, path.name
    assert readers == {"evaluate.py"}
    # what happened at Langtang is in its event record, and only one module knows how to read it
    assert target_readers == {"evaluate.py", "target.py"}


# -- the packs -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def packs(repo_root: Path) -> dict[str, EventInputs]:
    root = repo_root / PACKS_DIR
    return {event_id: load_inputs(root, event_id) for event_id in event_ids(root)}


def test_every_registered_event_has_a_pack(repo_root: Path, packs: dict[str, EventInputs]) -> None:
    protocol = load_protocol(repo_root)
    expected = {event for site in protocol["sites"].values() for event in site["events"]}
    assert set(packs) == expected | {SHAKEDOWN, TARGET_EVENT}
    for site, spec in protocol["sites"].items():
        for event in spec["events"]:
            assert packs[event].site == site
        observed = load_observations(repo_root / PACKS_DIR, spec["events"][0])
        assert observed.primary.id == spec["primary_endpoint"]
    for never_scored in (SHAKEDOWN, TARGET_EVENT):
        assert not (repo_root / PACKS_DIR / never_scored / "observations.json").exists()


def test_packs_are_in_canonical_form(repo_root: Path, packs: dict[str, EventInputs]) -> None:
    for event_id, pack in packs.items():
        folder = repo_root / PACKS_DIR / event_id
        assert (folder / "inputs.json").read_text(encoding="utf-8") == dump_pack(pack)
        if event_id not in (SHAKEDOWN, TARGET_EVENT):
            observed = load_observations(repo_root / PACKS_DIR, event_id)
            assert (folder / "observations.json").read_text(encoding="utf-8") == dump_pack(observed)


def test_every_source_is_in_a_fetch_ledger(repo_root: Path) -> None:
    evidence = repo_root / "reports/runout_benchmark/evidence"
    ledgers = "\n".join(p.read_text(encoding="utf-8") for p in evidence.iterdir())
    ledgers += (repo_root / "data/manifest.jsonl").read_text(encoding="utf-8")
    seen = 0

    def walk(node: object) -> None:
        nonlocal seen
        if isinstance(node, dict):
            if {"key", "url", "sha256"} <= set(node):
                seen += 1
                assert node["sha256"] in ledgers, node["key"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for path in (repo_root / PACKS_DIR).glob("*/*.json"):
        walk(json.loads(path.read_text(encoding="utf-8")))
    assert seen > 80


def test_every_committed_file_is_ledgered_and_unchanged(repo_root: Path) -> None:
    ledger = JsonlManifestLedger(repo_root / "data/manifest.jsonl")
    latest = {e.path: e for e in ledger.entries() if e.path}
    folders = [repo_root / PACKS_DIR, repo_root / SYNTHETIC]
    files = [p for f in folders for p in f.rglob("*") if p.is_file() and p.name != "README.md"]
    assert len(files) > 25
    for path in files:
        relative = path.relative_to(repo_root).as_posix()
        if "__pycache__" in relative:
            continue
        assert relative in latest, relative
        assert latest[relative].sha256 == sha256_of_file(path), relative


def test_unlicensed_files_are_not_committed(repo_root: Path, packs: dict[str, EventInputs]) -> None:
    release = packs["chamoli-2021"].release.grid
    assert release is not None
    for kept_back in (release, packs["kolka-karmadon-2002"].terrain):
        assert not kept_back.committed
        assert kept_back.path.startswith("data/raw/")
    for pack in packs.values():
        for terrain in (pack.terrain, pack.path_terrain):
            assert terrain.committed == terrain.path.startswith(PACKS_DIR.as_posix())
        # a path carries the heights of the surface it was traced on, and so its licence
        in_git = pack.flow_path.path.startswith(PACKS_DIR.as_posix())
        assert in_git == pack.path_terrain.committed


def test_paths_can_be_retraced_from_the_committed_terrain(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    from serac.benchmark.simulate import load_path

    for event_id, pack in packs.items():
        if not pack.path_terrain.committed:
            continue  # Kolka
        dem, window = read_grid(repo_root / pack.path_terrain.path)
        kept = load_path(repo_root, pack)
        assert pack.flow_path.start_cell == (kept.rows[0], kept.cols[0])
        again = trace(drainage(dem), pack.flow_path.start_cell, window.cell)
        assert again.profile.length_m == pytest.approx(kept.profile.length_m, abs=1.0), event_id
        assert (again.rows == kept.rows).all(), event_id


def test_terrain_measured_after_the_event_cannot_be_used(packs: dict[str, EventInputs]) -> None:
    document = json.loads(dump_pack(packs["piz-cengalo-bondo-2017"]))
    document["terrain"]["acquired_to"] = "2019-07-01"  # the open swissALTI3D tiles
    with pytest.raises(ValueError, match="section 4 bars terrain acquired after the event"):
        EventInputs.model_validate(document)


def test_a_model_that_goes_too_far_has_ground_to_go_too_far_on(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    """A grid that ends just past the observed reach hides a model that never stops (A10)."""
    from serac.benchmark.evaluate import primary_events
    from serac.benchmark.simulate import load_path

    protocol = load_protocol(repo_root)
    room = protocol["definitions"]["min_terrain_beyond_observed_reach_factor"]
    checked = []
    for site, event_id in primary_events(protocol).items():
        primary = load_observations(repo_root / PACKS_DIR, event_id).primary
        if primary.quantity is not Quantity.reach_km:
            continue
        pack = packs[event_id]
        assert pack.path_terrain is pack.terrain, "the path must be on the ground the model runs on"
        end = pack.flow_path.length_km
        if pack.terrain.committed:
            surface, window = read_grid(repo_root / pack.terrain.path)
            path = load_path(repo_root, pack)
            assert np.isfinite(surface[path.rows, path.cols]).all()
            assert end == pytest.approx(path.profile.length_m / 1000.0, abs=1e-3)
            assert window.cell == pack.terrain.cell_m
        assert end > room * primary.high, event_id
        checked.append(site)
    assert sorted(checked) == ["BLA", "BON", "KOL"]


def test_arrival_is_judged_where_the_protocol_says_and_nowhere_else(repo_root: Path) -> None:
    from serac.benchmark.evaluate import ARRIVAL_RULE_ENDPOINTS, primary_events

    protocol = load_protocol(repo_root)
    events = primary_events(protocol)
    packs_dir = repo_root / PACKS_DIR
    judged = [
        f"{site}:{load_observations(packs_dir, events[site]).endpoint(name).transect_id}"
        for site, name in ARRIVAL_RULE_ENDPOINTS.items()
    ]
    assert judged == protocol["acceptance"]["R5_dangerous_miss"]["transects"]
    assert judged == protocol["acceptance"]["R6_arrival"]["transects"] == ["CHA:T3"]
    pra = load_observations(repo_root / PACKS_DIR, "piz-cengalo-bondo-2017").endpoint("arrival_pra")
    assert pra.role == "descriptive"


def test_no_model_domain_is_cut_to_the_path_the_event_took(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    """The corridor first used for Chamoli had 18% of its cells filled (A11)."""
    for event_id, pack in packs.items():
        assert pack.baseline_terrain is None, event_id
        if pack.terrain.committed:
            surface, _ = read_grid(repo_root / pack.terrain.path)
            assert np.isfinite(surface).mean() > 0.8, event_id


def test_blattens_terrain_is_from_before_the_collapse(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    """The failure surface has the scar in it. It may turn the thickness upright, nothing more."""
    folder = PACKS_DIR / "blatten-2025"
    pack = packs["blatten-2025"]
    assert pack.release.grid is not None
    assert "failure_surface" not in pack.terrain.path + pack.release.grid.path
    surface, window = read_grid(repo_root / pack.terrain.path)
    failure, small = read_grid(repo_root / folder / "failure_surface.tif")
    released, _ = read_grid(repo_root / folder / "release_normal.tif")
    row = round((window.north - small.north) / window.cell)
    col = round((small.west - window.west) / window.cell)
    above = surface[row : row + small.height, col : col + small.width] - failure
    assert above[released > 0].mean() > 10.0  # the glacier is still there


def test_langtangs_pack_fits_its_record_and_lacks_only_the_outline(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    from serac.benchmark.target import pack_against_record

    pack, target = packs[TARGET_EVENT], load_protocol(repo_root)["target"]
    assert pack_against_record(repo_root, pack, target["recorded_arrivals"]) == ([], [])
    assert pack.time_limit_s == target["horizon_s"]
    assert pack.blockers == ["source outline not digitised"]
    assert pack.release.outline_path is None and pack.release.grid is None
    assert pack.release.missing is not None


def test_whoever_draws_an_outline_is_kept_from_every_page_with_results(repo_root: Path) -> None:
    """The front page of the repository says how far the model ran at Langtang."""
    page = (repo_root / "docs" / "SOURCE_OUTLINES.md").read_text(encoding="utf-8")
    barred = page.partition("## Who may draw")[2].partition("\n## ")[0]
    for place in ("README.md", "RELEASE_STATUS.md", "CLAUDE.md", "reports/", "data/", "docs/"):
        assert f"`{place}`" in barred, place
    assert "pull\n  requests" in barred


def test_langtangs_path_and_places_follow_from_the_stated_rules(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    """Computed from pre-event ground and the published position, and never drawn (C17)."""
    from pyproj import Transformer

    from serac.benchmark.simulate import along_path, load_path

    pack = packs[TARGET_EVENT]
    surface, window = read_grid(repo_root / pack.terrain.path)
    to_grid = Transformer.from_crs(4326, window.epsg, always_xy=True)
    record = json.loads((repo_root / f"data/events/{TARGET_EVENT}.json").read_text("utf-8"))
    place = record["source_location"]
    x, y = to_grid.transform(place["lon"], place["lat"])
    rows, cols = np.indices(surface.shape)
    away = np.hypot(
        window.west + (cols + 0.5) * window.cell - x, window.north - (rows + 0.5) * window.cell - y
    )
    high_enough = np.where(surface >= pack.release.top_elevation_m.low, away, np.inf)
    start = np.unravel_index(int(high_enough.argmin()), surface.shape)
    assert pack.flow_path.start_cell == (int(start[0]), int(start[1]))

    path = load_path(repo_root, pack)
    line = np.stack(
        [
            window.west + (path.x_cells + 0.5) * window.cell,
            window.north - (path.y_cells + 0.5) * window.cell,
        ],
        axis=1,
    )
    area = repo_root / "data/aoi/lhende-khola-trishuli/transects.geojson"
    places = json.loads(area.read_text("utf-8"))["features"]
    assert len(places) == len(pack.transects) == 4
    for feature in places:
        about = feature["properties"]
        point = np.array([to_grid.transform(*feature["geometry"]["coordinates"])])
        offset, chainage = along_path(line, path.profile.chainage_m, point)
        assert offset[0] < window.cell, about["id"]
        span = pack.transect(about["id"].replace("-", "_")).chainage_km
        half = 0.5 + about["positional_accuracy_m"] / 1000.0
        assert span.low == pytest.approx(chainage[0] / 1000.0 - half, abs=0.006)
        assert span.high == pytest.approx(chainage[0] / 1000.0 + half, abs=0.006)
        assert span.high < pack.flow_path.length_km - 5.0


def test_a_published_number_needs_its_words(repo_root: Path) -> None:
    observed = load_observations(repo_root / PACKS_DIR, "kolka-karmadon-2002")
    document = json.loads(dump_pack(observed))
    for source in document["endpoints"][0]["sources"]:
        source["quote"] = None
    with pytest.raises(ValueError, match="needs the words"):
        type(observed).model_validate(document)
    assert observed.primary.value_basis is Basis.published


def test_synthetic_packs_may_not_pass_as_real(repo_root: Path, tmp_path: Path) -> None:
    text = (repo_root / SYNTHETIC / "plane/inputs.json").read_text(encoding="utf-8")
    (tmp_path / "plane").mkdir()
    (tmp_path / "plane/inputs.json").write_text(text, encoding="utf-8")
    with pytest.raises(PackError, match="synthetic packs live only under"):
        load_inputs(tmp_path, "plane")


def test_the_committed_baseline_scores_follow_from_the_committed_packs(repo_root: Path) -> None:
    """Every reach and arrival score is recomputed here; areas need terrain that may be absent."""
    from serac.benchmark import baselines as bl
    from serac.benchmark.evaluate import (
        learn,
        load_event,
        primary_events,
        score_scalar,
        training_fit,
        training_speeds,
    )
    from serac.benchmark.simulate import load_path

    committed = json.loads(
        (repo_root / "reports/runout_benchmark/baselines.json").read_text(encoding="utf-8")
    )
    assert committed["simulated"] is False
    events = {
        site: load_event(repo_root, event_id)
        for site, event_id in primary_events(load_protocol(repo_root)).items()
    }
    for site, _event in events.items():
        kept = committed["sites"][site]
        assert training_fit(events, site).slope == pytest.approx(kept["b2_fit"]["slope"], abs=1e-5)
        assert training_speeds(events, site) == pytest.approx(
            np.array(kept["b5_other_site_speeds_m_s"]), abs=0.06
        )
    # Bondo by hand: the energy line of B1 against the registered 3.2 to 3.4 km
    bondo = events["BON"]
    path = load_path(repo_root, bondo.inputs).profile
    release = bondo.inputs.release
    rows = committed["sites"]["BON"]["endpoints"]["reach_rock_avalanche"]
    row = rows["B1s"]
    others = [e.observed.fall for site, e in events.items() if site != "BON"]
    off = [math.log(f.tangent * f.volume_m3.middle**0.0774) for f in others]
    scatter = math.sqrt(sum(x * x for x in off) / 5)
    assert committed["sites"]["BON"]["b1_scatter_ln"] == pytest.approx(scatter, abs=1e-5)
    assert learn(events, "BON").sites == 5
    b1s = bl.b1s_reach_km(path, release, scatter, 5, 0.10).forecast
    alone = energy_line_stop(path, release.volume_m3.middle**-0.0774).chainage_m / 1000.0
    assert row["median"] == pytest.approx(alone, rel=0.03)
    assert row["median_error_ln"] == pytest.approx(math.log(row["median"] / 3.4), abs=1e-5)
    # one number would score its own log error; with a spread it scores better than that
    one_number = float(np.mean(np.log(alone / np.linspace(3.2, 3.4, 2001))))
    assert rows["B1"]["score_ln"] == pytest.approx(one_number, abs=2e-3)
    assert rows["B1"]["median"] == pytest.approx(alone, abs=1e-3)
    assert row["score_ln"] < one_number
    assert score_scalar(bondo.observed.primary, [b1s])["score_ln"] == pytest.approx(
        row["score_ln"], abs=1e-5
    )
    # B7 learns from every other site that has an area, and never from its own
    for site, coefficients in (("ARU", 3), ("FLA", 3), ("BLA", 3), ("CHA", 4), ("BON", 4)):
        kept = committed["sites"][site]["b7_other_site_coefficients"]
        assert kept == [round(float(c), 1) for c in learn(events, site).area_coefficients]
        assert len(kept) == coefficients


# -- traced outlines -------------------------------------------------------------------------------

TRACED = ("aru-co-2016-07", "flat-creek-2013", "flat-creek-2015", "kolka-karmadon-2002")


def test_traced_outlines_are_the_frozen_ones_and_come_with_their_limits(repo_root: Path) -> None:
    frozen = repo_root / FROZEN_OUTLINES_DIR
    listed = (frozen.parent / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    sums = {name: digest for digest, name in (line.split("  ", 1) for line in listed)}
    limits = load_protocol(repo_root)["definitions"]["traced_ground"]
    used = set()
    for event_id in event_ids(repo_root / PACKS_DIR):
        if event_id in (SHAKEDOWN, TARGET_EVENT):
            continue
        observed = load_observations(repo_root / PACKS_DIR, event_id)
        traced = observed.outline is not None and observed.outline.traced
        assert traced == (event_id in TRACED) == (observed.traced_ground is not None)
        if observed.outline is None or observed.traced_ground is None:
            continue
        name = Path(observed.outline.path).name
        used.add(name)
        assert observed.outline.sha256 == sums[f"outlines/{name}"]
        ground = observed.traced_ground.model_dump(exclude={"rule"}, exclude_none=True)
        assert ground == limits[event_id]
    assert used == {path.name for path in frozen.iterdir() if path.suffix == ".geojson"}
    assert set(limits) == {*TRACED, "meaning"}


@pytest.mark.parametrize(
    "path",
    [
        "data/benchmark/observations/lines/flat-creek-2015-fan.geojson",
        "data/benchmark/observations/tracings/tracer-a/flat-creek-2015.geojson",
        "data/benchmark/observations/outlines/../lines/flat-creek-2015-fan.geojson",
        "data/benchmark/observations/outlines/old/flat-creek-2015-fan.geojson",
    ],
)
def test_no_other_traced_line_can_be_scored(repo_root: Path, path: str) -> None:
    observed = load_observations(repo_root / PACKS_DIR, "flat-creek-2015")
    document = json.loads(dump_pack(observed))
    document["outline"]["path"] = path
    with pytest.raises(ValueError, match=r"only the frozen outlines|named by its plain path"):
        type(observed).model_validate(document)


def test_a_traced_outline_cannot_lose_its_limits(repo_root: Path) -> None:
    observed = load_observations(repo_root / PACKS_DIR, "aru-co-2016-07")
    document = json.loads(dump_pack(observed))
    ground = document.pop("traced_ground")
    with pytest.raises(ValueError, match="needs its traced ground"):
        type(observed).model_validate(document)
    document["outline"] = None
    with pytest.raises(ValueError, match="names a traced ground not given"):
        type(observed).model_validate(document)
    document["traced_ground"] = {**ground, "min_easting_m": None}
    with pytest.raises(ValueError, match="at least one limit"):
        type(observed).model_validate(document)


def test_the_two_traced_areas_use_the_intervals_that_were_decided(repo_root: Path) -> None:
    comparison = repo_root / FROZEN_OUTLINES_DIR.parent / "comparison.json"
    objects = json.loads(comparison.read_text(encoding="utf-8"))["objects"]
    frozen = next(o["frozen"] for o in objects if o["object"] == "flat-creek-2015-fan")
    fan = load_observations(repo_root / PACKS_DIR, "flat-creek-2015").primary
    assert fan.low == round(frozen["tracers_inner_km2"], 2) == 4.75
    assert fan.high == round(frozen["tracers_outer_km2"], 2) == 7.27
    assert fan.caveat is not None and "8 km2 lies outside" in fan.caveat
    aru = load_observations(repo_root / PACKS_DIR, "aru-co-2016-07").primary
    assert (aru.low, aru.high) == (7.3, 9.0)
    assert aru.on_traced_ground and aru.caveat is not None and "may have seen" in aru.caveat


# -- emplacement (G12) -----------------------------------------------------------------------------


def test_blattens_release_grid_is_read_as_slope_normal(
    repo_root: Path, packs: dict[str, EventInputs]
) -> None:
    pack = packs["blatten-2025"]
    assert pack.release.grid is not None and not pack.release.grid.slope_normal
    kept, grid = read_grid(repo_root / pack.release.grid.path)
    assert kept.sum() * grid.cell**2 == pytest.approx(9.358e6, rel=1e-3)
    folder = repo_root / PACKS_DIR / "blatten-2025"
    bed, window = read_grid(folder / "failure_surface.tif")
    normal, _ = read_grid(folder / "release_normal.tif")
    depth = emplace.vertical_depth(normal, bed, window.cell)
    assert depth.sum() * window.cell**2 == pytest.approx(9.358e6, rel=1e-3)
    assert normal.sum() * window.cell**2 == pytest.approx(7.92e6, rel=2e-3)


def test_regridding_a_release_keeps_its_volume() -> None:
    coarse = np.zeros((20, 20))
    coarse[4:9, 5:11] = 13.0
    everywhere = np.ones((20, 20), dtype=bool)
    assert emplace.refine(coarse, 2).sum() == pytest.approx(4 * coarse.sum())
    placed = emplace.scale_to_volume(coarse, 2.5e6, 20.0, everywhere)
    assert abs(emplace.check_volume(placed, 2.5e6, 20.0)) < 1e-12
    with pytest.raises(emplace.EmplacementError, match="off by"):
        emplace.check_volume(placed * 1.006, 2.5e6, 20.0)
    half = everywhere.copy()
    half[:, 8:] = False
    with pytest.raises(emplace.EmplacementError, match="outside the model domain"):
        emplace.scale_to_volume(coarse, 2.5e6, 20.0, half)
