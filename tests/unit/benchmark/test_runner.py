"""The ordered run on synthetic ground, with a stand-in for the solver."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.benchmark import runner as runner_module
from serac.benchmark.evaluate import Evaluation
from serac.benchmark.inference import Members, design_members
from serac.benchmark.packs import Quantity, load_inputs
from serac.benchmark.profile import FlowPath, energy_line_stop
from serac.benchmark.protocol import GATE_IDS, SolverNotAdmittedError, load_protocol
from serac.benchmark.runner import FreezeError, Runner, freeze
from serac.benchmark.simulate import (
    MemberResult,
    Site,
    build_site,
    predict,
    simulate,
    touches_edge,
)

PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
NEW = "0.4.0"


def stand_in(site: Site, members: Members, index: int) -> MemberResult:
    """An energy line in place of the solver: wet from the top to where the line lands."""
    tangent = float(np.exp(members.ln_mu[index])) + 0.02
    along = np.unique(site.chainage_m)
    order = np.argsort(site.chainage_m.ravel())
    ground = np.interp(along, site.chainage_m.ravel()[order], site.bed.ravel()[order])
    stop = energy_line_stop(FlowPath(along, ground), tangent).chainage_m
    wet = (site.chainage_m <= stop) & (site.offset_m <= 150.0)
    depth = np.where(wet, 5.0, 0.0).astype(np.float32)
    first = np.where(wet, site.chainage_m / 30.0, np.nan).astype(np.float32)
    return MemberResult(depth, depth, (first,) * 3, 30.0 + stop / 30.0, False, 0.0)


@pytest.fixture
def admitted(repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throw-away repository: the registered protocol, six synthetic sites, all gates met."""
    monkeypatch.chdir(repo_root)
    bench = tmp_path / "reports/runout_benchmark"
    bench.mkdir(parents=True)
    shutil.copy(repo_root / "reports/runout_benchmark/protocol.json", bench)
    report = {
        "solver_version": NEW,
        "solver_commit": "b" * 40,
        "gates": [
            {"id": g, "status": "met", "measured": "stand-in", "evidence": "stand-in"}
            for g in GATE_IDS
        ],
    }
    (bench / "solver_gates.json").write_text(json.dumps(report))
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
            extra = {"CHA": "arrival_T3", "BON": "arrival_pra"}.get(site)
            arrival = {
                **primary,
                "id": extra,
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
            elif site == "BON":
                observed["endpoints"].append({**arrival, "role": "secondary"})
            (folder / "inputs.json").write_text(json.dumps(inputs))
            (folder / "observations.json").write_text(json.dumps(observed))
    monkeypatch.setattr(runner_module, "SOLVER_VERSION", NEW)
    return tmp_path


def make(root: Path, **kwargs: Any) -> Runner:
    return Runner(root, simulator=stand_in, packs_dir=PACKS, **{"solver_version": NEW, **kwargs})


def test_the_repository_as_it_stands_refuses_to_start(repo_root: Path) -> None:
    """The solver on this branch is one the protocol calls wrong. This must hold until it is not."""
    from serac.models.runout.params import SOLVER_VERSION

    if tuple(int(p) for p in SOLVER_VERSION.split(".")) <= (0, 3, 0):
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
    record = freeze(admitted, commit="c" * 40, packs_dir=PACKS)
    path = admitted / runner_module.FREEZE_PATH
    path.write_text(record.model_dump_json())
    assert runner.check_frozen() == record
    changed = admitted / PACKS / "blatten-2025/inputs.json"
    changed.write_text(changed.read_text().replace("Synthetic plane", "Another plane"))
    with pytest.raises(FreezeError, match=r"blatten-2025: inputs\.json has changed"):
        runner.forecast()


def test_the_run_hashes_forecasts_before_scores_and_then_judges(admitted: Path) -> None:
    record = freeze(admitted, commit="c" * 40, packs_dir=PACKS)
    (admitted / runner_module.FREEZE_PATH).write_text(record.model_dump_json())
    runner = make(admitted)
    # a smaller design keeps this test quick; the numbers of the real one are pinned elsewhere
    runner.protocol["design"].update(stage1_members=32, stage2_members=8, fine_pairs=2)
    runner.protocol["inference"].update(
        top_up_members=32,
        grid_points={
            "location_ln_mu": 10,
            "scale_ln_mu": 5,
            "location_ln_xi": 5,
            "scale_ln_xi": 3,
        },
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

    # a member altered after it was hashed is noticed
    stale = done["blatten-2025"][0]
    stale.write_bytes(stale.read_bytes() + b"\0")
    with pytest.raises(FreezeError, match="hashed before scoring"):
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
