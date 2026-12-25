"""The ordered run on synthetic ground, with a stand-in for the solver."""

from __future__ import annotations

import ast
import json
import math
import shutil
import subprocess
import zlib
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark import runner as runner_module
from serac.benchmark.evaluate import Evaluation, _Blur, _grid_error
from serac.benchmark.inference import Members, design_members
from serac.benchmark.packs import EventInputs, PackError, Quantity, load_inputs
from serac.benchmark.profile import FlowPath, energy_line_stop
from serac.benchmark.protocol import (
    GATE_IDS,
    LAST_REFUSED_SOLVER,
    SolverNotAdmittedError,
    load_protocol,
    parse_version,
)
from serac.benchmark.runner import FreezeError, FreezeRecord, Runner, freeze
from serac.benchmark.simulate import (
    MemberResult,
    Site,
    along_path,
    build_site,
    grid_end_km,
    predict,
    saved_parameters,
    simulate,
    touches_edge,
)
from serac.cli_benchmark import app

PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
NEW = "0.4.0"
SMALL_GRID = {"location_ln_mu": 10, "scale_ln_mu": 5, "location_ln_xi": 5, "scale_ln_xi": 3}


def stand_in(site: Site, members: Members, index: int) -> MemberResult:
    """An energy line in place of the solver: wet from the top to where the line lands.

    The first cells stay dry, because the path starts at the rim and wet cells there would count
    as flow leaving the terrain.
    """
    tangent = float(np.exp(members.ln_mu[index])) + 0.02
    along = np.unique(site.chainage_m)
    order = np.argsort(site.chainage_m.ravel())
    ground = np.interp(along, site.chainage_m.ravel()[order], site.bed.ravel()[order])
    stop = energy_line_stop(FlowPath(along, ground), tangent).chainage_m
    wet = (site.chainage_m > 60.0) & (site.chainage_m <= stop) & (site.offset_m <= 150.0)
    depth = np.where(wet, 5.0, 0.0).astype(np.float32)
    first = np.where(wet, site.chainage_m / 30.0, np.nan).astype(np.float32)
    return MemberResult(depth, depth, (first,) * 3, 30.0 + stop / 30.0, False, 0.0)


def git(root: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    done = subprocess.run(
        ["git", "-C", str(root), *who, *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def admitted(repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throw-away repository: the registered protocol, six synthetic sites, all gates met.

    It has its own copy of the solver and the harness, committed, which the freeze is checked
    against. The code that runs is still the real one.
    """
    monkeypatch.chdir(repo_root)
    bench = tmp_path / "reports/runout_benchmark"
    bench.mkdir(parents=True)
    shutil.copy(repo_root / "reports/runout_benchmark/protocol.json", bench)
    for part in runner_module.HARNESS_CODE:
        source, copy = repo_root / "src/serac" / part, tmp_path / "src/serac" / part
        copy.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(source, copy)
    monkeypatch.setattr(runner_module, "PACKAGE", tmp_path / "src/serac")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "src")
    git(tmp_path, "commit", "-q", "-m", "code")
    report = {
        "solver_version": NEW,
        "solver_commit": git(tmp_path, "rev-parse", "HEAD"),
        "gates": [
            {"id": g, "status": "met", "measured": "stand-in", "evidence": "stand-in"}
            for g in GATE_IDS
        ],
    }
    (bench / "solver_gates.json").write_text(json.dumps(report))
    (tmp_path / "uv.lock").write_text("synthetic stand-in for the lock file\n")
    shutil.copytree(repo_root / PACKS / "plane", tmp_path / PACKS / "plane")
    protocol = load_protocol(tmp_path)
    for n, (site, spec) in enumerate(protocol["sites"].items()):
        for event_id in spec["events"]:
            folder = tmp_path / PACKS / event_id
            shutil.copytree(repo_root / PACKS / "plane", folder)
            inputs = json.loads((folder / "inputs.json").read_text())
            observed = json.loads((folder / "observations.json").read_text())
            for document in (inputs, observed):
                document.update(site=site, event_id=event_id)
            # give the sites different sizes and reaches, or a regression on them has no slope
            volume = inputs["release"]["volume_m3"]
            volume.update(low=volume["low"] * 2**n, high=volume["high"] * 2**n)
            observed["fall"]["volume_m3"].update(low=volume["low"], high=volume["high"])
            observed["fall"]["length_km"].update(low=2.3 + 0.1 * n, high=2.5 + 0.1 * n)
            observed["mean_front_speed_m_s"].update(low=28 + n, high=30 + n)
            primary = observed["endpoints"][0]
            primary["id"] = spec["primary_endpoint"]
            arrival = {
                **primary,
                "id": "arrival_T3",
                "quantity": "arrival_s",
                "transect_id": "toe",
                "low": 55.0,
                "high": 75.0,
            }
            if site == "CHA":
                # two synthetic readings that no forecast can satisfy at once
                common = {"basis": "published", "sources": primary["sources"], "notes": "synthetic"}
                readings = [
                    {"label": "early", "low": 10.0, "high": 12.0, **common},
                    {"label": "late", "low": 55.0, "high": 75.0, **common},
                ]
                observed["endpoints"] = [{**arrival, "low": 10.0, "readings": readings}]
            (folder / "inputs.json").write_text(json.dumps(inputs))
            (folder / "observations.json").write_text(json.dumps(observed))
    monkeypatch.setattr(runner_module, "SOLVER_VERSION", NEW)
    return tmp_path


def make(root: Path, **kwargs: Any) -> Runner:
    settings = {"simulator": stand_in, "packs_dir": PACKS, "solver_version": NEW, **kwargs}
    return Runner(root, **settings)


def write_freeze(root: Path) -> FreezeRecord:
    record = freeze(root, commit=git(root, "rev-parse", "HEAD"), packs_dir=PACKS)
    (root / runner_module.FREEZE_PATH).write_text(record.model_dump_json())
    return record


def test_the_repository_as_it_stands_refuses_to_start(repo_root: Path) -> None:
    """The solver on this branch is one the protocol calls wrong. This must hold until it is not."""
    from serac.models.runout.params import SOLVER_VERSION

    if parse_version(SOLVER_VERSION) > LAST_REFUSED_SOLVER:
        pytest.skip(f"solver v{SOLVER_VERSION} may be admitted; its gate report decides")
    with pytest.raises(SolverNotAdmittedError, match="will not start"):
        Runner(repo_root)


def test_an_old_solver_is_refused_even_with_every_gate_marked_met(admitted: Path) -> None:
    for version in ("0.2.0", "0.3.0"):
        path = admitted / "reports/runout_benchmark/solver_gates.json"
        report = {**json.loads(path.read_text()), "solver_version": version}
        path.write_text(json.dumps(report))
        with pytest.raises(SolverNotAdmittedError, match=r"newer than v0\.3\.0"):
            make(admitted, solver_version=version)


def test_nothing_runs_before_the_freeze_or_after_a_change(admitted: Path) -> None:
    runner = make(admitted)
    with pytest.raises(FreezeError, match="step 5 comes before any run"):
        runner.forecast()
    record = write_freeze(admitted)
    assert runner.check_frozen() == record
    changed = admitted / PACKS / "blatten-2025/inputs.json"
    changed.write_text(changed.read_text().replace("Synthetic plane", "Another plane"))
    with pytest.raises(FreezeError, match=r"blatten-2025: inputs\.json has changed"):
        runner.forecast()


@pytest.mark.parametrize(
    ("file", "named"),
    [
        ("benchmark/evaluate.py", "the frozen harness"),
        ("models/runout/solver.py", "the frozen solver"),
        ("models/runout/params.py", "the gate report's solver"),
    ],
)
def test_changed_code_stops_a_run_that_was_frozen(admitted: Path, file: str, named: str) -> None:
    """The version string is not enough: code can change without it, half way through a run."""
    write_freeze(admitted)
    code = admitted / "src/serac" / file
    code.write_text(code.read_text() + "\n# one more line\n")
    with pytest.raises(FreezeError, match=rf"not that of {named} .*{file}"):
        make(admitted).forecast()
    # committing the change does not help, and nor does a file that was not there before
    git(admitted, "commit", "-q", "-a", "-m", "change")
    with pytest.raises(FreezeError, match=file):
        make(admitted).check_frozen()
    git(admitted, "revert", "--no-edit", "HEAD")
    assert make(admitted).check_frozen()
    (admitted / "src/serac/benchmark/extra.py").write_text("")
    with pytest.raises(FreezeError, match=r"benchmark/extra\.py"):
        make(admitted).check_frozen()


def test_a_freeze_names_real_commits_and_every_event(admitted: Path) -> None:
    good = write_freeze(admitted)
    path = admitted / runner_module.FREEZE_PATH
    some = dict(list(good.inputs_sha256.items())[1:])
    for change, message in (
        ({"harness_commit": "c" * 40}, "frozen harness names commit cccc.*not in this repository"),
        ({"solver_commit": "c" * 40}, "frozen solver names commit cccc.*not in this repository"),
        ({"inputs_sha256": {}}, "blatten-2025: its inputs were not frozen"),
        ({"inputs_sha256": some}, "its inputs were not frozen"),
        ({"observations_sha256": {}}, "blatten-2025: its observations were not frozen"),
    ):
        path.write_text(good.model_copy(update=change).model_dump_json())
        with pytest.raises(FreezeError, match=message):
            make(admitted).check_frozen()
    path.write_text(good.model_dump_json())
    gates = admitted / "reports/runout_benchmark/solver_gates.json"
    report = json.loads(gates.read_text())
    gates.write_text(json.dumps({**report, "solver_commit": "b" * 40}))
    with pytest.raises(FreezeError, match=r"gate report has changed.*names commit bbbb"):
        make(admitted).check_frozen()
    with pytest.raises(FreezeError, match="cannot freeze: the gate report's solver names commit"):
        write_freeze(admitted)


def test_the_locked_packages_are_part_of_the_freeze(admitted: Path) -> None:
    lock = admitted / "uv.lock"
    assert write_freeze(admitted).lock_sha256 == sha256_of_file(lock)
    before = lock.read_text()
    lock.write_text(before + "one more package\n")
    with pytest.raises(FreezeError, match=r"uv\.lock has changed"):
        make(admitted).forecast()
    lock.write_text(before)
    assert make(admitted).check_frozen()
    lock.unlink()
    with pytest.raises(FreezeError, match=r"uv\.lock has changed or is missing"):
        make(admitted).check_frozen()
    with pytest.raises(FreezeError, match=r"there is no uv\.lock"):
        write_freeze(admitted)
    # a record made before the lock was part of it is not accepted either
    lock.write_text(before)
    path = admitted / runner_module.FREEZE_PATH
    old = {k: v for k, v in json.loads(path.read_text()).items() if k != "lock_sha256"}
    path.write_text(json.dumps(old))
    with pytest.raises(FreezeError, match=r"not a complete freeze record[\s\S]*lock_sha256"):
        make(admitted).check_frozen()


@pytest.mark.parametrize("stage", ["forecast", "fine", "likelihood", "top_up_primary_w0_s1"])
def test_there_is_no_second_freeze_over_members_already_run(admitted: Path, stage: str) -> None:
    folder = admitted / runner_module.MEMBERS_DIR / f"v{NEW}" / "blatten-2025"
    for name in ("shakedown", "shakedown_fine", stage):
        write_freeze(admitted)  # the shakedown comes before the freeze and is never scored
        member = folder / name / "0000.npz"
        member.parent.mkdir(parents=True)
        member.write_bytes(b"")
    with pytest.raises(FreezeError, match="already on disk"):
        write_freeze(admitted)


def test_a_freeze_without_git_or_a_commit_is_refused_in_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both used to end in a traceback."""

    def refusal() -> str:
        result = CliRunner().invoke(app, ["freeze", "--root", str(tmp_path)])
        assert result.exit_code == 2 and isinstance(result.exception, SystemExit)
        return result.output

    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert "git finds none in" in refusal() and "not a git repository" in refusal()
    git(tmp_path, "init", "-q")
    assert "git finds none in" in refusal()  # a repository with no commit yet
    monkeypatch.setenv("PATH", str(tmp_path))
    assert "a freeze needs git, which could not be run" in refusal()


def test_the_solver_code_that_is_checked_is_all_of_it() -> None:
    """If the solver starts importing another module, that module has to be frozen as well."""
    for part in runner_module.SOLVER_CODE:
        tree = ast.parse((runner_module.PACKAGE / part).read_text(encoding="utf-8"))
        used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        used |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        ours = {name for name in used if name.split(".")[0] == "serac"}
        files = {name.removeprefix("serac.").replace(".", "/") + ".py" for name in ours}
        assert files <= set(runner_module.SOLVER_CODE)


def test_the_run_hashes_forecasts_before_scores_and_then_judges(admitted: Path) -> None:
    write_freeze(admitted)
    runner = make(admitted)
    # a smaller design keeps this test quick; the numbers of the real one are pinned elsewhere
    runner.protocol["design"].update(stage1_members=32, stage2_members=8, fine_pairs=2)
    runner.protocol["inference"].update(top_up_members=32, grid_points=SMALL_GRID)
    # so few members cannot pass R1; what failing it does has a test of its own
    runner.protocol["validity"].update(
        min_effective_sample_size_prediction=0,
        max_weight_touching_terrain_edge=1.0,
        resolution_agreement_ln_limit=5.0,
        resolution_min_comparable_pairs=1,
    )
    with pytest.raises(FreezeError, match="forecast before any is scored"):
        Evaluation(runner)
    done = runner.forecast()
    assert set(done) == set(runner.benchmark_events())
    ledger = [json.loads(line) for line in (admitted / "data/manifest.jsonl").open()]
    assert {row["product_id"].rsplit("/", 1)[1] for row in ledger} == {"forecast", "fine"}

    report = Evaluation(runner).report()
    assert [rule["rule"] for rule in report["rules"]] == ["R1"] * 6 + [f"R{n}" for n in range(2, 8)]
    assert set(report["sites"]) == set(runner.protocol["sites"])
    for entry in report["sites"].values():
        assert entry["endpoints"] and entry["baselines"]
    # the contested site is judged at each reading; the warning is late under only one of them
    by_rule = {rule["rule"]: rule for rule in report["rules"]}
    names = {"CHA:arrival_T3:early", "CHA:arrival_T3:late"}
    assert all(set(by_rule[f"R{n}"]["by_reading"]) == names for n in range(2, 7))
    assert by_rule["R5"]["verdict"] == "inconclusive"
    assert by_rule["R5"]["by_reading"]["CHA:arrival_T3:early"] == "failed"
    scores = report["sites"]["CHA"]["endpoints"]["arrival_T3"]["by_reading"]
    assert scores["early"]["score_ln"] > scores["late"]["score_ln"]

    # with two pairs a site can still lack one in which both runs stop on the terrain
    usable = {rule["says"][:3]: rule["usable"] for rule in report["rules"][:6]}
    assert usable["CHA"]
    assert {site for site, ok in usable.items() if not ok} <= set(by_rule["R2"]["missed"])
    for entry in report["sites"].values():
        assert entry["grid_error_ln"].keys() == entry["endpoints"].keys()
        assert entry["informs_other_sites"] or entry["grid_error_not_measured"]

    # a member altered after it was hashed is noticed
    stale = done["blatten-2025"][0]
    stale.write_bytes(stale.read_bytes() + b"\0")
    with pytest.raises(FreezeError, match="not the member that was hashed"):
        Evaluation(runner)


def test_an_event_its_gates_block_is_skipped_and_stays_on_the_record(admitted: Path) -> None:
    path = admitted / "reports/runout_benchmark/solver_gates.json"
    report = json.loads(path.read_text())
    report["gates"][4]["status"] = "not_met"
    path.write_text(json.dumps(report))
    runner = make(admitted)
    assert runner.blocked("chamoli-2021") == ["gate G5"]
    assert runner.blocked("kolka-karmadon-2002") == ["gate G5"]
    assert runner.blocked("blatten-2025") == []


def test_a_member_that_leaves_the_terrain_has_no_reach(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo_root)
    site = build_site(repo_root, load_inputs(repo_root / PACKS, "plane"))
    assert grid_end_km(site) == pytest.approx(site.chainage_m.max() / 1000.0, abs=0.1)

    def reach(last_m: float) -> float:
        wet = (site.chainage_m <= last_m) & (site.offset_m <= 90.0) & (site.chainage_m > 60.0)
        depth = np.where(wet, 5.0, 0.0).astype(np.float32)
        member = MemberResult(depth, depth, (depth,) * 3, 100.0, False, 0.0)
        return float(predict(site, member, Quantity.reach_km)[0])

    assert reach(2500.0) == pytest.approx(2.5, abs=0.04)
    assert math.isinf(reach(1e9))
    # when it would have stopped is not known either
    depth = np.where(site.domain, 5.0, 0.0).astype(np.float32)
    left = MemberResult(depth, depth, (depth,) * 3, 100.0, False, 0.0)
    assert math.isinf(predict(site, left, Quantity.duration_s)[0])
    assert predict(site, left, Quantity.speed_m_s)[0] == 0.0


@pytest.mark.parametrize("refinement", [1, 2, 3])
def test_flow_that_covers_everything_arrives_everywhere(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch, refinement: int
) -> None:
    """The path's vertices are one coarse cell apart. A finer grid must not fall between them."""
    monkeypatch.chdir(repo_root)
    inputs = load_inputs(repo_root / PACKS, "plane")
    toe = inputs.transect("toe")
    wide = toe.model_copy(
        update={"chainage_km": toe.chainage_km.model_copy(update={"low": 1.7, "high": 2.1})}
    )
    site = build_site(
        repo_root, inputs.model_copy(update={"transects": [wide]}), refinement=refinement
    )
    wet = np.full(site.bed.shape, 5.0, dtype=np.float32)
    first = np.full(site.bed.shape, 100.0, dtype=np.float32)
    member = MemberResult(wet, wet, (first,) * 3, 200.0, False, 0.0)
    assert (predict(site, member, Quantity.arrival_s, transect_id="toe") == 100.0).all()


def test_chainage_is_read_on_the_line_and_not_at_its_vertices() -> None:
    line = np.array([[0.0, 0.0], [40.0, 0.0], [40.0, 40.0]])
    points = np.array([[13.0, 5.0], [40.0, 27.0], [45.0, -3.0], [-4.0, 3.0]])
    offset, chainage = along_path(line, np.array([0.0, 40.0, 80.0]), points)
    assert chainage == pytest.approx([13.0, 67.0, 40.0, 0.0])
    assert offset == pytest.approx([5.0, 0.0, math.hypot(5.0, 3.0), 5.0])


def test_a_release_outline_is_dug_out_at_its_full_thickness(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where the terrain still holds the release, its top is the ground before the event."""
    import geopandas as gpd
    from shapely.geometry import box

    monkeypatch.chdir(repo_root)
    shutil.copytree(repo_root / PACKS / "plane", tmp_path / PACKS / "plane")
    inputs = load_inputs(repo_root / PACKS, "plane")
    before = build_site(tmp_path, inputs)
    rows, cols = np.nonzero(before.release_shape > 0)
    w = before.window
    outline = box(
        w.west + cols.min() * w.cell,
        w.north - (rows.max() + 1) * w.cell,
        w.west + (cols.max() + 1) * w.cell,
        w.north - rows.min() * w.cell,
    )
    file = tmp_path / "outline.geojson"
    gpd.GeoDataFrame(geometry=[outline], crs=w.epsg).to_file(file, driver="GeoJSON")
    document = json.loads(inputs.model_dump_json())
    document["terrain"]["includes_release"] = True
    document["release"].update(grid=None, outline_path=file.name)
    with pytest.raises(ValueError, match="comes with its sha256"):
        EventInputs.model_validate(document)
    document["release"]["outline_sha256"] = sha256_of_file(file)
    outlined = EventInputs.model_validate(document)
    for refinement in (1, 2):
        ground = build_site(tmp_path, inputs, refinement=refinement).bed
        site = build_site(tmp_path, outlined, refinement=refinement)
        volume = inputs.release.volume_m3.middle
        assert site.release_shape.sum() * site.cell_m**2 == pytest.approx(volume)
        assert site.release_shape.max() > 5.0
        assert site.bed + site.release_shape == pytest.approx(ground)
    file.write_text(file.read_text() + " ")
    with pytest.raises(PackError, match="hashes to"):
        build_site(tmp_path, outlined)


def test_the_grid_check_counts_a_flow_that_arrives_at_one_cell_size_only(repo_root: Path) -> None:
    protocol = load_protocol(repo_root)
    never = math.inf

    def error(coarse: list[float], fine: list[float], **kwargs: float) -> float:
        a, b = (np.array(x, dtype=np.float64)[:, None] for x in (coarse, fine))
        return _grid_error(a, b, protocol, **kwargs)

    limit = protocol["validity"]["resolution_agreement_ln_limit"]
    assert error([300.0] * 12, [300.0] * 12) == 0.0
    assert error([330.0] * 12, [300.0] * 12) == pytest.approx(math.log(1.1))
    # this one used to be 0.0: only the pair that agreed was looked at
    one_agrees = error([300.0] * 12, [never] * 11 + [300.0])
    assert one_agrees == pytest.approx(math.log(5.0) * math.sqrt(11 / 12))
    assert error([300.0] * 11 + [never], [300.0] * 12) > limit
    assert error([8.0] * 11 + [0.0], [8.0] * 12) > limit
    assert error([0.0] * 12, [never] * 12) == pytest.approx(math.log(5.0))
    # pairs that agree on "never" do not dilute an error, and too few of the rest measure nothing
    assert error([330.0] * 3 + [never] * 9, [300.0] * 3 + [never] * 9) == pytest.approx(
        math.log(1.1)
    )
    assert math.isinf(error([300.0] * 2 + [never] * 10, [300.0] * 2 + [never] * 10))
    # for reach, infinity is a run that left the terrain: it went at least as far as the edge
    left = error([6.0] * 12, [never] * 12, edge=12.0)
    assert left == pytest.approx(math.log(2.0))


def test_the_grid_check_compares_an_arrival_place_by_place(repo_root: Path) -> None:
    """An arrival has five readings. Their mean is infinite as soon as one place stays dry, so a
    flow that got part of the way looked like one that never came, and was not compared."""
    protocol = load_protocol(repo_root)
    limit = protocol["validity"]["resolution_agreement_ln_limit"]
    times = [300.0, 310.0, 320.0, 330.0, 340.0]

    def reaches(places: int, slower: float = 1.0) -> list[float]:
        return [t * slower if k < places else math.inf for k, t in enumerate(times)]

    def error(coarse: list[list[float]], fine: list[list[float]]) -> float:
        return _grid_error(np.array(coarse), np.array(fine), protocol)

    everywhere, window = reaches(5), math.log(5.0)
    # nine pairs of twelve reach four places at one cell size and none at the other: was 0.0
    nine = error([reaches(4)] * 9 + [everywhere] * 3, [reaches(0)] * 9 + [everywhere] * 3)
    assert nine == pytest.approx(window * math.sqrt(9 / 12))
    # both reach the same four places, one of them three times later: was 0.0
    late = error([reaches(4)] * 9 + [everywhere] * 3, [reaches(4, 3.0)] * 9 + [everywhere] * 3)
    assert late == pytest.approx(math.log(3.0) * math.sqrt(9 / 12))
    # one such pair is enough to fail the site (A18), at whichever cell size and however many places
    for one, other in ((4, 0), (0, 4), (4, 3), (5, 4), (1, 0)):
        single = error([reaches(one)] + [everywhere] * 11, [reaches(other)] + [everywhere] * 11)
        assert single == pytest.approx(window * math.sqrt(1 / 12)) and single > limit
    # a pair differs by its worst place, not by the mean of the five
    worst = error([everywhere] * 12, [[330.0, *times[1:]]] * 12)
    assert worst == pytest.approx(math.log(1.1))
    # places that stay dry at both cell sizes say nothing, and nor does a pair with no other place
    assert error([reaches(4)] * 12, [reaches(4)] * 12) == 0.0
    dry = [reaches(0)] * 9
    assert error([reaches(4)] * 3 + dry, [reaches(4, 1.1)] * 3 + dry) == pytest.approx(
        math.log(1.1)
    )
    assert math.isinf(error([reaches(4)] * 2 + dry, [reaches(4)] * 2 + dry))


def test_covering_nothing_and_leaving_the_terrain_are_not_the_same(repo_root: Path) -> None:
    """Neither run gives a reach, but for opposite reasons: that is a full disagreement (A31)."""
    protocol = load_protocol(repo_root)

    def error(coarse: float, fine: float) -> float:
        a, b = (np.full((12, 1), x) for x in (coarse, fine))
        return _grid_error(a, b, protocol, edge=12.0)

    assert error(0.0, math.inf) == error(math.inf, 0.0) == pytest.approx(math.log(5.0))
    assert math.isinf(error(0.0, 0.0)) and math.isinf(error(math.inf, math.inf))


def test_an_endpoint_with_no_measured_grid_error_informs_no_other_site(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_freeze(admitted)
    runner = make(admitted)
    runner.protocol["design"].update(stage1_members=16, stage2_members=8, fine_pairs=2)
    runner.protocol["inference"].update(max_top_ups=0, grid_points=SMALL_GRID)
    runner.forecast()  # two pairs can never be the three that are needed
    evaluation = Evaluation(runner)
    assert all(np.isneginf(site.ln_like).all() for site in evaluation.evidence().values())
    report = evaluation.report()
    for site, entry in report["sites"].items():
        primary = runner.protocol["sites"][site]["primary_endpoint"]
        assert primary in entry["grid_error_not_measured"]
        assert primary in entry["endpoints"] and not entry["informs_other_sites"]
    assert [rule["usable"] for rule in report["rules"][:6]] == [False] * 6


@pytest.mark.parametrize(("weight_at_edge", "ours"), [(0.0, 0.0), (0.8, 3.0), (0.8, 0.0)])
def test_a_site_that_fails_r1_is_a_miss_and_a_loss(
    admitted: Path, monkeypatch: pytest.MonkeyPatch, weight_at_edge: float, ours: float
) -> None:
    """The case that used to slip through: most of the weight at the edge, yet a hit and a win.

    `evidence` is empty here, as when no member explains any site; the report still comes out.
    """
    write_freeze(admitted)
    runner = make(admitted)
    runner.protocol["design"].update(stage1_members=16, stage2_members=8, fine_pairs=2)
    runner.protocol["inference"].update(max_top_ups=0, grid_points=SMALL_GRID)
    runner.protocol["validity"]["min_effective_sample_size_prediction"] = 0
    runner.forecast()
    # flat friction scores 1.0; where R1 fails, a worse score still counts and a better one does not
    graded = {"score_ln": ours, "median_error_ln": 0.0, "miss": False}

    def perfect(self: Evaluation, run: Any, *_: Any) -> dict[str, Any]:
        primary = run.event.observed.primary
        run.scored.grid_error[primary.id] = 0.0
        row = {**graded, "by_reading": {k: graded for k in primary.alone()}}
        flat = {**row, "score_ln": 1.0}
        return {
            "effective_sample_size": 100.0,
            "edge_weight": weight_at_edge,
            "time_limit_weight": 0.0,
            "endpoints": {primary.id: row},
            "flat": {primary.id: flat},
            "_pooled": {},
        }

    monkeypatch.setattr(Evaluation, "evidence", lambda self: {})
    monkeypatch.setattr(Evaluation, "_held_out", perfect)
    report = Evaluation(runner).report()
    rules = {rule["rule"]: rule for rule in report["rules"]}
    everything = sorted(runner.protocol["sites"])
    lost = weight_at_edge > 0
    assert rules["R1"]["verdict"] == ("failed" if lost else "passed")
    assert rules["R2"]["missed"] == (everything if lost else [])
    assert rules["R3"]["wins"] == ([] if lost else everything)
    assert rules["R4"]["wins"] == ([] if lost else everything)
    assert rules["R4"]["mean_skill"] == (min(1.0 - ours, 0.0) if lost else 1.0)
    # R3 reports the bad score as well; it used to report 0 for a site that failed R1
    if ours:
        assert rules["R3"]["mean_skill"] < 0
    else:
        assert rules["R3"]["mean_skill"] == (0.0 if lost else 1.0)


def ragged(site: Site, members: Members, index: int) -> MemberResult:
    """`stand_in` with a front that thins out, by an amount that depends on the cell size.

    The two cell sizes agree on the reach and the arrival at 0.5 m, and not at 0.1 or 1.0 m.
    """
    whole = stand_in(site, members, index)
    stop = min((whole.end_s - 30.0) * 30.0, 4200.0)  # short of the rim, or no reach is measured
    fine = site.cell_m < site.inputs.terrain.cell_m
    ends = (stop, stop * (1.3 if fine else 1.02), stop * (0.8 if fine else 0.98))
    near = (site.chainage_m > 60.0) & (site.offset_m <= 150.0)
    depth = np.zeros(site.bed.shape, dtype=np.float32)
    for k, metres in ((1, 0.2), (0, 0.7), (2, 5.0)):
        depth[near & (site.chainage_m <= ends[k])] = metres
    speeds = (30.0, 40.0 if fine else 30.0, 20.0 if fine else 30.0)
    first = tuple(
        np.where(near & (site.chainage_m <= end), site.chainage_m / v, np.nan).astype(np.float32)
        for end, v in zip(ends, speeds, strict=True)
    )
    return MemberResult(depth, depth, first, whole.end_s, False, 0.0)


@pytest.fixture
def ragged_run(admitted: Path) -> Runner:
    """Every forecast of a small design, made with `ragged`."""
    write_freeze(admitted)
    runner = make(admitted, simulator=ragged)
    runner.protocol["design"].update(stage1_members=32, stage2_members=8, fine_pairs=8)
    runner.protocol["inference"].update(top_up_members=8, max_top_ups=1, grid_points=SMALL_GRID)
    runner.forecast()
    return runner


def test_every_wet_depth_is_scored_on_the_members_chosen_at_half_a_metre(
    ragged_run: Runner,
) -> None:
    """The files are found by number. Each depth used to draw members of its own from its own grid
    error, and then read the runs of the members that the 0.5 m depth had drawn."""
    by_depth = {w: Evaluation(ragged_run, wet_index=w) for w in (0, 1, 2)}
    evidence = {w: evaluation.evidence() for w, evaluation in by_depth.items()}
    for site, chosen in evidence[0].items():
        errors = [by_depth[w].runs[site].scored.grid_error for w in (0, 1, 2)]
        assert errors[1] != errors[0] != errors[2], "the test needs an error that differs by depth"
        assert all(math.isfinite(e) for one in errors for e in one.values())
        members = chosen.members
        assert members.size > 32
        for w in (1, 2):
            other = evidence[w][site]
            for index in range(members.size):
                assert (other.members.parameters(index) == members.parameters(index)).all()
            assert not np.array_equal(other.ln_like, chosen.ln_like)
        event_id = by_depth[0].events[site].inputs.event_id
        folder = ragged_run.root / runner_module.MEMBERS_DIR / f"v{NEW}" / event_id / "likelihood"
        files = sorted(folder.glob("*.npz"))
        assert [int(f.stem) for f in files] == list(range(32, members.size))
        for file in files:
            assert (saved_parameters(file) == members.parameters(int(file.stem))).all()


def test_a_site_that_cannot_choose_members_uses_its_first_stage(ragged_run: Runner) -> None:
    """Nothing measured at 0.5 m, something at 0.1 m: there is nothing to draw more members from."""
    evaluation = Evaluation(ragged_run, wet_index=1)
    evaluation.runs = {
        site: replace(run, choosing=_Blur(0, {}, {})) for site, run in evaluation.runs.items()
    }
    evidence = evaluation.evidence()
    assert all(site.members.size == 32 for site in evidence.values())
    assert np.isfinite(evidence["BLA"].ln_like).any()
    assert not list(ragged_run.root.glob("data/interim/runout_benchmark/*/*/likelihood"))


def test_a_run_on_disk_is_not_reused_for_another_member(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_freeze(admitted)
    runner = make(admitted)
    event, seed = "blatten-2025", runner.protocol["design"]["seed"]
    members = design_members(runner.box, 4, seed)
    paths = runner.run_members(event, members, "likelihood", start=2)
    assert runner.run_members(event, members, "likelihood", start=2) == paths
    for name in ("ln_mu", "ln_xi", "entrainment", "ln_volume_factor"):
        moved = getattr(members, name).copy()
        moved[3] += 0.01
        with pytest.raises(FreezeError, match=r"0003\.npz was run with other parameters"):
            runner.run_members(event, replace(members, **{name: moved}), "likelihood", start=2)
    # the density changes whenever members are added, and is not something a run depends on
    denser = replace(members, ln_density=members.ln_density + 1.0)
    assert runner.run_members(event, denser, "likelihood", start=2) == paths
    # nor is a run whose depths were changed after it was hashed
    whole = paths[1].read_bytes()
    with np.load(paths[1]) as saved:
        content = dict(saved)
    changed = {k: v if k == "parameters" else np.zeros_like(v) for k, v in content.items()}
    np.savez_compressed(paths[1], **changed)
    with pytest.raises(FreezeError, match="not the member that was hashed"):
        runner.run_members(event, members, "likelihood", start=2)
    paths[1].write_bytes(whole)
    # a stage stopped before its list was written is listed when it is taken up again
    listing = paths[0].parent.with_suffix(".sha256")
    listing.unlink()
    assert runner.run_members(event, members, "likelihood", start=2) == paths
    assert listing.is_file()

    def corrupt(_: Path) -> None:
        raise zlib.error("invalid block type")

    with monkeypatch.context() as patch:
        patch.setattr(runner_module, "saved_parameters", corrupt)
        with pytest.raises(FreezeError, match="does not say which parameters"):
            runner.run_members(event, members, "likelihood", start=2)
    paths[1].write_bytes(b"")
    with pytest.raises(FreezeError, match="does not say which parameters"):
        runner.run_members(event, members, "likelihood", start=2)

    # nor are forecast members scored as the members of another design
    runner.protocol["design"].update(stage1_members=8, stage2_members=8, fine_pairs=2)
    runner.forecast()
    runner.protocol["design"]["seed"] = seed + 1
    with pytest.raises(FreezeError, match=r"0000\.npz was run with other parameters"):
        Evaluation(runner)


def test_a_reach_site_without_room_to_overshoot_is_refused(admitted: Path) -> None:
    observed = admitted / PACKS / "blatten-2025/observations.json"
    document = json.loads(observed.read_text())
    document["endpoints"][0].update(low=3.4, high=3.6)  # the synthetic ground ends at 6.1 km
    observed.write_text(json.dumps(document))
    write_freeze(admitted)
    runner = make(admitted)
    runner.protocol["design"].update(stage1_members=8, stage2_members=8, fine_pairs=2)
    runner.forecast()
    with pytest.raises(PackError, match="too close to the observed"):
        Evaluation(runner)


# -- the solver itself, on synthetic ground only ---------------------------------------------------


def test_the_solver_runs_on_the_synthetic_plane_and_its_endpoints_are_read(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo_root)
    inputs = load_inputs(repo_root / PACKS, "plane")
    site = build_site(repo_root, inputs)
    n = 4
    box = np.zeros(n)
    members = Members(box + math.log(0.15), box + math.log(1000.0), box, box, box)
    result = simulate(site, members, 0)
    assert abs(result.mass_error) < 1e-9
    reach = float(predict(site, result, Quantity.reach_km)[0])
    assert 1.5 < reach < 6.1
    arrival = predict(site, result, Quantity.arrival_s, transect_id="toe")
    assert np.isfinite(arrival).all() and (arrival > 10).all()
    wetter = predict(site, result, Quantity.arrival_s, transect_id="toe", wet_index=2)
    assert (wetter >= arrival).all()
    everywhere = float(predict(site, result, Quantity.area_km2, footprint=True)[0])
    deposit = float(predict(site, result, Quantity.area_km2)[0])
    on_flat = float(predict(site, result, Quantity.area_km2, region_id="flat")[0])
    assert everywhere > deposit >= on_flat >= 0
    assert not touches_edge(site, result)
    with pytest.raises(ValueError, match="descriptive"):
        predict(site, result, Quantity.run_up_m)


def test_the_design_starts_the_same_for_every_event(repo_root: Path) -> None:
    from serac.benchmark.inference import Box

    protocol = load_protocol(repo_root)
    box = Box.from_protocol(protocol)
    a, b = (design_members(box, 128, protocol["design"]["seed"]) for _ in range(2))
    assert (a.ln_mu == b.ln_mu).all()
