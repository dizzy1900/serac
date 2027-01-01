"""`scripts/runout_benchmark_gates.py`: what it writes is what the reader accepts, and no kinder."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from serac.benchmark.protocol import (
    GATE_IDS,
    GATES_PATH,
    PROTOCOL_SHA256,
    GateReport,
    SolverNotAdmittedError,
    load_gates,
    load_protocol,
    refusals,
    require_admitted,
)
from serac.benchmark.twin import plane_forward, twin_test
from serac.models.runout.launch import verification_misses

COMMIT = "a" * 40


@pytest.fixture(scope="module")
def gates(repo_root: Path) -> ModuleType:
    path = repo_root / "scripts" / "runout_benchmark_gates.py"
    spec = importlib.util.spec_from_file_location("runout_benchmark_gates_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def numbers(**kept: bool | None) -> dict[str, dict[str, Any]]:
    return {
        gate: {"kept": kept.get(gate, True), "says": f"{gate} says 0.5", "value": 0.5}
        for gate in GATE_IDS[:-1]
    }


def written(
    gates: ModuleType,
    missed: dict[str, str] | None = None,
    *,
    version: str = "9.0.0",
    **kept: bool | None,
) -> tuple[GateReport, dict[str, Any]]:
    report, evidence = gates.assemble(
        numbers(**kept),
        missed or {},
        dict.fromkeys(GATE_IDS, "condition"),
        commit=COMMIT,
        source_sha256="b" * 64,
        version=version,
    )
    return GateReport.model_validate_json(json.dumps(report)), evidence


def status(report: GateReport, gate: str) -> str:
    return next(row.status.value for row in report.gates if row.id == gate)


# -- the report ------------------------------------------------------------------------------------


def test_the_reader_accepts_the_report_and_admits_only_a_full_house(
    gates: ModuleType, tmp_path: Path
) -> None:
    report, evidence = written(gates)
    assert [row.id for row in report.gates] == list(GATE_IDS)
    assert report.unmet() == set()
    gates._write(tmp_path / GATES_PATH, report.model_dump(mode="json"))
    assert require_admitted("9.0.0", load_gates(tmp_path)) == report
    assert evidence["solver_source_sha256"] == "b" * 64
    assert evidence["gates"]["G8"]["bound"] == {"rise over what is available": 0.02}


@pytest.mark.parametrize("gate", GATE_IDS[:-1])
def test_a_missed_bound_is_reported_as_missed(gates: ModuleType, gate: str) -> None:
    report, evidence = written(gates, **{gate: False})
    assert status(report, gate) == "not_met"
    assert report.unmet() == {gate}
    assert evidence["gates"][gate]["number_keeps_the_bound"] is False


def test_what_was_not_measured_is_not_met(gates: ModuleType) -> None:
    report, _ = written(gates, G13=None)
    assert status(report, "G13") == "not_measured"
    with pytest.raises(SolverNotAdmittedError, match="G13 is not_measured"):
        require_admitted("9.0.0", report)


def test_an_expected_failure_fails_the_condition_it_is_behind(gates: ModuleType) -> None:
    """Even where the number itself keeps the bound (C5)."""
    slab = "test_v18_a_slab_below_yield_stays_put_on_a_slope[30.0]"
    ramp = "test_climbing_an_even_slope_never_adds_energy[0.1]"
    report, evidence = written(gates, {slab: "front 90 m, bound 30 m", ramp: "+0.5%"})
    assert report.expected_failures == ["G3"]
    assert status(report, "G3") == status(report, "G14") == "not_met"
    assert evidence["gates"]["G3"]["number_keeps_the_bound"] is True
    assert list(evidence["gates"]["G3"]["expected_failures_behind_it"]) == [slab]
    assert list(evidence["expected_failures_behind_no_condition"]) == [ramp]
    assert status(report, "G8") == "met"


def test_a_missed_case_nobody_has_placed_stops_the_script(gates: ModuleType) -> None:
    with pytest.raises(gates.GateError, match="add it to BELONGS"):
        written(gates, {"test_something_new[1]": "0.1"})


def test_every_missed_case_of_this_solver_has_a_place(gates: ModuleType) -> None:
    behind, apart = gates.sort_missed(gates.missed_cases())
    assert sum(map(len, behind.values())) + len(apart) == len(gates.missed_cases())
    for name in gates.BELONGS:
        assert any(hasattr(module, name) for module in gates.TEST_MODULES.values()), name


def test_the_missed_cases_are_those_that_launch_condition_l2_reads(
    gates: ModuleType, repo_root: Path
) -> None:
    assert list(gates.missed_cases()) == verification_misses(repo_root)
    behind, _ = gates.sort_missed(gates.missed_cases())
    pools = "test_water_crosses_pools_in_a_diagonal_channel_on_time"
    assert sum(case.startswith(pools) for case in behind["G5"]) == 2


def test_a_stale_solver_is_refused(gates: ModuleType, repo_root: Path) -> None:
    report, _ = written(gates, version="9.0.0")
    assert "for solver v9.0.0, not v9.0.1" in refusals("9.0.1", report)[0]
    committed = load_gates(repo_root)
    assert any(
        f"not v{committed.solver_version}9" in r
        for r in refusals(f"{committed.solver_version}9", committed)
    )


def test_old_measurements_are_not_read_back_for_a_changed_solver(
    gates: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs: list[str] = []

    def measured(_: Path) -> dict[str, Any]:
        runs.append("run")
        return {"kept": True, "says": f"run {len(runs)}"}

    monkeypatch.setitem(gates.MEASURES, "G1", measured)
    assert gates.measure(tmp_path, tmp_path, ["G1"])["G1"]["says"] == "run 1"
    assert gates.measure(tmp_path, tmp_path, ["G1"])["G1"]["says"] == "run 1"
    twins = gates.twin_folder(tmp_path)
    monkeypatch.setattr(gates, "solver_source_sha256", lambda: "another solver")
    assert gates.measure(tmp_path, tmp_path, ["G1"])["G1"]["says"] == "run 2"
    assert gates.twin_folder(tmp_path) != twins


def test_a_changed_input_is_measured_again(
    gates: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A source outline that is drawn later, a changed pack, and changed harness code."""
    runs: list[str] = []

    def measured(_: Path) -> dict[str, Any]:
        runs.append("run")
        return {"kept": None, "says": f"run {len(runs)}"}

    monkeypatch.setitem(gates.MEASURES, "G12", measured)
    pack = tmp_path / gates.PACKS_DIR / "somewhere" / "inputs.json"
    outline = tmp_path / "data" / "raw" / "outline.geojson"
    outline.parent.mkdir(parents=True)
    pack.parent.mkdir(parents=True)

    def says() -> str:
        return str(gates.measure(tmp_path, tmp_path / "work", ["G12"])["G12"]["says"])

    pack.write_text(json.dumps({"release": {"outline_path": "data/raw/outline.geojson"}}))
    assert says() == says() == "run 1"
    outline.write_text("drawn")
    assert says() == says() == "run 2", "a file that was not there"
    outline.write_text("drawn again")
    assert says() == "run 3"
    pack.write_text(json.dumps({"release": {"outline_path": "data/raw/other.geojson"}}))
    assert says() == "run 4"
    (pack.parent / "observations.json").write_text("{}")
    assert says() == "run 4", "an observation is not an input"
    package = tmp_path / "package"
    (package / "benchmark").mkdir(parents=True)
    for name in gates.SOLVER_CODE:
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        (package / name).write_text("")
    monkeypatch.setattr(gates, "PACKAGE", package)
    monkeypatch.setattr(gates, "HARNESS_CODE", ("benchmark",))
    (package / "benchmark" / "emplace.py").write_text("a = 1")
    assert says() == "run 5"
    (package / "benchmark" / "emplace.py").write_text("a = 2")
    assert says() == "run 6"


def test_run_up_at_the_cell_of_langtang_counts(
    gates: ModuleType, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Section 13 gives Langtang 60 m, and G9's row was registered as missed there."""
    monkeypatch.setattr(
        gates.channels, "adverse_run_up", lambda slope, dx: 70.0 if dx == 60.0 else 100.0
    )
    found = gates.g9(repo_root)
    assert found["kept"] is False and "only Langtang" in found["says"]
    monkeypatch.setattr(gates.channels, "adverse_run_up", lambda slope, dx: 100.0)
    assert gates.g9(repo_root)["kept"] is True


def test_a_solver_that_is_not_committed_is_not_measured(
    gates: ModuleType, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gates, "code_changes", lambda *_: ["the running code is not that"])
    with pytest.raises(gates.GateError, match="Commit the solver"):
        gates.solver_commit(repo_root)


# -- what is measured ------------------------------------------------------------------------------


def test_the_bounds_are_the_registered_ones(gates: ModuleType, repo_root: Path) -> None:
    words = gates.registered_conditions(repo_root)
    assert list(words) == list(GATE_IDS)
    for gate, phrase in {
        "G1": "1e-10",
        "G2": "within 2%",
        "G3": "under one cell in 30 minutes",
        "G4": "within 5%",
        "G5": "at least 0.90",
        "G6": "within 5%",
        "G7": "under 5%",
        "G8": "more than 2%",
        "G9": "within 10%",
        "G10": "within 15% at 10 m",
        "G11": "within 10%",
        "G12": "within 0.5%",
        "G13": "between 85% and 95% of 200",
    }.items():
        assert phrase in words[gate], gate
    values = {gate: list(bound.values()) for gate, bound in gates.BOUNDS.items()}
    assert values["G1"][0] == 1e-10 and values["G3"] == [1.0]
    assert values["G2"] == values["G8"] == [0.02]
    assert values["G4"] == values["G6"] == values["G7"] == [0.05]
    assert values["G5"] == [0.9] and values["G10"] == [0.15] and values["G12"] == [0.005]
    assert values["G9"] == values["G11"] == [0.1]
    assert values["G13"] == [0.85, 0.95, 200]


def test_a_ratio_that_is_not_a_number_is_as_far_off_as_can_be(gates: ModuleType) -> None:
    assert gates.off_one({"a": 1.01, "b": math.nan}) == math.inf


def test_no_observation_is_opened(gates: ModuleType, repo_root: Path) -> None:
    text = Path(gates.__file__).read_text(encoding="utf-8")
    assert "load_observations" not in text and "observations.json" not in text
    assert {e.event_id for e in gates.registered_events(repo_root)} >= {"chamoli-2021"}
    assert gates.cells_used(repo_root) == [30.0, 20.0, 15.0, 10.0, 8.0, 4.0]


@pytest.mark.parametrize("shape", ["straight", "oblique 45"])
def test_energy_at_an_open_cliff_is_taken_from_what_can_fall(gates: ModuleType, shape: str) -> None:
    rise, clipped = gates.cliff_energy(shape, 60.0, 1.0, 8.0)
    assert -1.0 < rise <= 0.02 and clipped == 0


def test_the_shape_of_each_cliff(gates: ModuleType) -> None:
    for shape in gates.SHAPES:
        channel, top, edge, along = gates.cliff_ground(shape)
        assert math.hypot(*along) == pytest.approx(1.0)
        assert (edge & ~top).sum() == 0 < edge.sum()
        assert 0.25 < top.sum() / channel.sum() < 0.6, shape


def test_the_twin_in_parts_scores_as_the_twin_in_one(gates: ModuleType, repo_root: Path) -> None:
    """The stand-in formula takes the solver's place here; `twin_test` itself is not changed."""
    protocol = load_protocol(repo_root)
    grid = {"location_ln_mu": 20, "scale_ln_mu": 12, "location_ln_xi": 12, "scale_ln_xi": 8}
    coarse = {**protocol, "inference": {**protocol["inference"], "grid_points": grid}}
    own = gates.twin_module.windowed_crps
    row = gates.twin_benchmark(coarse, 3, plane_forward)
    assert gates.twin_module.windowed_crps is own
    whole = twin_test(coarse, benchmarks=1, seed=row["seed"], forward=plane_forward)
    part = gates.twin_summary([row])
    assert part["kept"] is None, "one benchmark is not two hundred"
    assert part["coverage"] == pytest.approx(whole.coverage)
    assert part["mean_skill_over_b6"] == pytest.approx(whole.mean_skill_over_flat)
    assert part["wins_over_b6"] == pytest.approx(whole.wins_over_flat)


def test_the_twin_is_judged_by_coverage_and_by_skill(gates: ModuleType) -> None:
    def row(inside: int, score: float) -> dict[str, float]:
        return {
            "sites": 6,
            "inside": inside,
            "score": score,
            "score_of_b6": 1.0,
            "wins": 6,
            "least_effective_sample_size": 50.0,
        }

    good, poor = [row(5, 0.5)] * 80 + [row(6, 0.5)] * 120, [row(5, 0.5)] * 200
    assert gates.twin_summary(good)["kept"] is True
    assert gates.twin_summary(good[:199])["kept"] is None
    assert gates.twin_summary(poor)["kept"] is False
    assert gates.twin_summary([{**r, "score": 1.5} for r in good])["kept"] is False
    assert gates.twin_summary([])["kept"] is None


def test_the_solver_on_the_synthetic_valley_stops_inside_it(
    gates: ModuleType, repo_root: Path
) -> None:
    forward = gates.SolverForward(repo_root)
    for mu, xi, volume in ((0.7, 100.0, 2.9e6), (0.001, 1e4, 1.3e8)):
        reach, duration = forward.one(math.log(mu), math.log(xi), volume)
        assert 0.0 < reach < 100.0 and 0.0 < duration < gates.VALLEY["time_limit_s"]
    assert forward.runs == 2
    forward.one(math.log(0.7), math.log(100.0), 2.9e6)
    assert forward.runs == 2


# -- the committed files ---------------------------------------------------------------------------


def test_the_committed_report_says_what_its_evidence_says(
    gates: ModuleType, repo_root: Path
) -> None:
    report = load_gates(repo_root)
    path = repo_root / gates.EVIDENCE / f"solver_gates_v{report.solver_version}.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    assert evidence["solver_version"] == report.solver_version
    assert evidence["solver_commit"] == report.solver_commit
    assert evidence["protocol_sha256"] == PROTOCOL_SHA256
    words = gates.registered_conditions(repo_root)
    for row in report.gates:
        behind = evidence["gates"][row.id]
        assert (row.status.value, row.measured) == (behind["status"], behind["says"])
        assert behind["condition"] == words[row.id]
        if row.id != "G14":
            assert behind["bound"] == gates.BOUNDS[row.id]
        met = behind["number_keeps_the_bound"] and not behind["expected_failures_behind_it"]
        assert (row.status.value == "met") == bool(met), row.id
        assert evidence["solver_source_sha256"][:16] in row.evidence
    if evidence["solver_source_sha256"] == gates.solver_source_sha256():
        behind_any, _ = gates.sort_missed(gates.missed_cases())
        assert report.expected_failures == [g for g in GATE_IDS[:10] if g in behind_any]
