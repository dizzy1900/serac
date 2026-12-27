"""A throw-away repository in which the whole benchmark can run on synthetic ground."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from serac.benchmark import runner as runner_module
from serac.benchmark.cost import SCENARIOS, cost_path
from serac.benchmark.protocol import GATE_IDS, load_protocol

PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
NEW = "0.4.0"


def git(root: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    done = subprocess.run(
        ["git", "-C", str(root), *who, *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def admitted(repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throw-away repository: the registered protocol, six synthetic sites, all gates met,
    and a stand-in for the cost record.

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
    cost = {
        "provenance": "synthetic",
        "solver_version": NEW,
        "solver_code_sha256": runner_module.solver_code_sha256(),
        "events": {},
        "projection": {
            "budget_core_hours": 120.0,
            "registered_design": {s: {"core_hours": {"central": 1.0}} for s in SCENARIOS},
        },
    }
    (tmp_path / cost_path(NEW)).write_text(json.dumps(cost))
    return tmp_path
