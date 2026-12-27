"""A throw-away repository in which the whole benchmark can run on synthetic ground."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from serac.benchmark import runner as runner_module
from serac.benchmark.cost import cost_path, planned_runs, project_design
from serac.benchmark.protocol import GATE_IDS, TARGET_EVENT, load_protocol
from serac.benchmark.target import load_target_record

PACKS = Path("tests/fixtures/synthetic/runout_benchmark")
NEW = "0.4.0"


def git(root: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    done = subprocess.run(
        ["git", "-C", str(root), *who, *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def edit(path: Path, change: Callable[[dict[str, Any]], None]) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document))


def shut_gates(root: Path, *names: str) -> None:
    """Mark gates as not met, which blocks the sites they name."""

    def change(document: dict[str, Any]) -> None:
        for gate in document["gates"]:
            if gate["id"] in names:
                gate["status"] = "not_met"

    edit(root / "reports/runout_benchmark/solver_gates.json", change)


def one_arrival_less(document: dict[str, Any]) -> None:
    """Take the second arrival out of an event record, and the claims that support it."""
    document["transect_observations"][1]["arrival_time_min"] = None
    for source in document["sources"]:
        source["claims_supported"] = [
            claim
            for claim in source["claims_supported"]
            if claim != "transect_observations[1].arrival_time_min"
        ] or ["notes"]


TRANSECTS_KM = {
    "rasuwagadhi-gyirong": 0.9,
    "syabrubesi": 1.2,
    "betrawati": 1.5,
    "galchhi": 2.0,
}
FAR_KM = 4.1


def add_target(root: Path, repo_root: Path, *, km: dict[str, float] | None = None) -> None:
    """A synthetic Langtang on the plane, with an event record whose arrivals fit `glide`."""
    places = {**TRANSECTS_KM, "far": FAR_KM, **(km or {})}
    folder = root / PACKS / TARGET_EVENT
    shutil.copytree(repo_root / PACKS / "plane", folder)
    record = root / "data/events" / f"{TARGET_EVENT}.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(repo_root / "data/events" / record.name, record)

    def times(document: dict[str, Any]) -> None:
        for place in document["transect_observations"]:
            minutes = 1000.0 * places[place["transect_id"]] / 30.0 / 60.0
            place["arrival_time_min"].update(
                low=0.9 * minutes,
                high=1.1 * minutes,
                best=None,
                disputed=False,
                estimates=[],
                notes="Synthetic: made up for a test.",
            )

    edit(record, times)
    low, high = load_target_record(root).volume_m3

    def places_in(document: dict[str, Any]) -> None:
        document.update(site="LAN", event_id=TARGET_EVENT, time_limit_s=21600.0)
        document["release"]["volume_m3"].update(low=low, high=high)
        toe = document["transects"][0]
        document["transects"] = [
            {
                **toe,
                "id": name.replace("-", "_"),
                "chainage_km": {**toe["chainage_km"], "low": at, "high": at},
            }
            for name, at in places.items()
        ]

    edit(folder / "inputs.json", places_in)


def cost_events(protocol: dict[str, Any], seconds: float) -> dict[str, Any]:
    """Every event at the same made-up cost for a member, and eight times that at half cell size."""
    cost = {"low": seconds / 2, "central": seconds, "high": seconds * 2}
    each = {"member_s": cost, "half_cell_member_s": {k: 8 * v for k, v in cost.items()}}
    return dict.fromkeys(planned_runs(protocol)["section_13_table"], each)


def write_cost(root: Path, seconds: float = 1.0) -> dict[str, Any]:
    """A synthetic cost record for the solver of these tests."""
    protocol = load_protocol(root)
    events = cost_events(protocol, seconds)
    cost = {
        "provenance": "synthetic",
        "solver_version": NEW,
        "solver_code_sha256": runner_module.solver_code_sha256(),
        "events": events,
        "projection": project_design(protocol, events),
    }
    (root / cost_path(NEW)).write_text(json.dumps(cost))
    return cost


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
    write_cost(tmp_path)
    return tmp_path
