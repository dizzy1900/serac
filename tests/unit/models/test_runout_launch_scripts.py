"""The two scripts that measure what the launch of the v2 ensemble waits for.

`scripts/runout_timing_sweep.py` and `scripts/runout_kernel_check.py`. Every bed here is a made-up
slope and none is Langtang. The member parameters are small stand-ins for the design's.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_pipeline import _ramp_terrain

from serac.models.runout import launch as launcher
from serac.models.runout.design_v2 import BLOCKS, LIBRARY_SEED, Block, member_values
from serac.models.runout.library import TransectRef
from serac.models.runout.member_run import MemberStore
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.terrain import CorridorTerrain

REPO = Path(__file__).resolve().parents[3]
SECRETS = ("arriv", "reach", "status", "front", "runout_m", "depth", "first_s", "finished")
"""No key of a timing may hold one of these."""


def _script(name: str) -> ModuleType:
    """`scripts/` is not a package, so a script is loaded from its file."""
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", REPO / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _small_member(which: Block, index: int) -> tuple[str, VoellmyParameters, SolverSettings]:
    """Friction of the design, on a release that fits the made-up slope."""
    parameters = VoellmyParameters(
        release_volume_m3=2.0e5,
        ice_fraction=0.2,
        release_elevation_band_m=(3900.0, 4000.0),
        entrainment_coefficient=1.0e-3,
        mu=member_values(which.seed, index)["mu"],
        xi_m_s2=1500.0,
    )
    settings = SolverSettings(resolution_m=60.0, max_time_s=60.0, stop_kinetic_fraction=0.0)
    return f"small-{index:04d}", parameters, settings


def _slope(tmp_path: Path, resolution_m: float) -> CorridorTerrain:
    fine = _ramp_terrain(tmp_path)
    if resolution_m == 30.0:
        return fine
    grid = fine.grid.model_copy(
        update={
            "resolution_m": 60.0,
            "width": fine.grid.width // 2,
            "height": fine.grid.height // 2,
        }
    )
    arrays = {
        name: getattr(fine, name)[1::2, 1::2].copy()
        for name in (
            "elevation_raw",
            "elevation",
            "domain_mask",
            "outflow_mask",
            "erodible_depth",
            "chainage_m",
            "offset_m",
            "frame_valid",
        )
    }
    return replace(fine, grid=grid, **arrays)


def _store(tmp_path: Path, resolution_m: float) -> MemberStore:
    transects = [TransectRef(transect_id=t, chainage_m=s) for t, s in (("a", 600.0), ("b", 3300.0))]
    return MemberStore(tmp_path, _slope(tmp_path, resolution_m), transects, aoi_id="test-aoi")


# -- the timing sweep ------------------------------------------------------------------------------


@pytest.fixture
def sweep(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _script("runout_timing_sweep")
    monkeypatch.setattr(module, "member", _small_member)
    monkeypatch.setattr(module, "HORIZON_S", 60.0)
    return module


def _costs(sweep: ModuleType, coarse: float, fine: float) -> Any:
    return {60.0: dict.fromkeys((0, 2, 6), coarse), 30.0: dict.fromkeys((0, 2, 6), fine)}


def test_the_sweep_runs_to_the_horizon_of_the_plan() -> None:
    assert _script("runout_timing_sweep").HORIZON_S == 6 * 3600.0


def test_the_chosen_members_span_the_friction_range(sweep: ModuleType) -> None:
    chosen = sweep.chosen_members(5)
    mus = [member_values(LIBRARY_SEED, i)["mu"] for i in chosen]
    edges = np.geomspace(0.001, 0.30, 6)
    assert all(lo <= mu < hi for lo, mu, hi in zip(edges, mus, edges[1:], strict=False))
    assert chosen == sweep.chosen_members(5), "a rule, and no choice"
    with pytest.raises(ValueError, match="at least 2"):
        sweep.chosen_members(1)


def test_a_timing_holds_cost_and_nothing_about_the_flow(
    sweep: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    members = [0, 2]
    built: list[float] = []

    def store_at(resolution_m: float) -> MemberStore:
        built.append(resolution_m)
        return _store(tmp_path, resolution_m)

    work = tmp_path / "work"
    work.mkdir()
    assert sweep.measure(store_at, work, members, None)
    files = sorted(work.iterdir())
    assert len(files) == 4 and built == [60.0, 30.0]
    rows = sweep.rows_of(store_at, work, members)
    for row in rows:
        assert row["processor_s"] >= row["of_which_recording_s"] >= 0.0
        assert row["steps"] > 10 and row["error"] is None
        assert not [k for k in row if any(secret in k for secret in SECRETS)]
    steps = {(r["resolution_m"], r["index"]): r["steps"] for r in rows}
    assert steps[30.0, 0] > steps[60.0, 0], "the finer grid was really used"
    record = sweep.document(rows)
    json.dumps(record, allow_nan=False)
    assert not [k for k in record if any(secret in k for secret in SECRETS)]

    before = [f.read_bytes() for f in files]
    capsys.readouterr()
    assert sweep.measure(store_at, work, members, None)
    assert [f.read_bytes() for f in files] == before and capsys.readouterr().out == ""


def test_the_sweep_stops_for_the_clock_and_refuses_what_is_missing_or_stale(
    sweep: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def store_at(resolution_m: float) -> MemberStore:
        return _store(tmp_path, resolution_m)

    monkeypatch.setattr(sweep, "GRIDS_M", (60.0,))
    assert not sweep.measure(store_at, tmp_path, [0], 0.0)
    with pytest.raises(SystemExit, match="not timed"):
        sweep.rows_of(store_at, tmp_path, [0])
    assert sweep.measure(store_at, tmp_path, [0], None)
    assert len(sweep.rows_of(store_at, tmp_path, [0])) == 1
    with monkeypatch.context() as patch:
        patch.setattr(sweep, "HORIZON_S", 120.0)
        with pytest.raises(SystemExit, match="not timed"):
            sweep.rows_of(store_at, tmp_path, [0])
    monkeypatch.setattr(sweep, "recording_source_sha256", lambda: "0" * 64)
    with pytest.raises(SystemExit, match="not timed with this code"):
        sweep.rows_of(store_at, tmp_path, [0])


def test_a_run_that_broke_off_gives_no_cost(
    sweep: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.models.runout.solver import VoellmySolver

    def store_at(resolution_m: float) -> MemberStore:
        return _store(tmp_path, resolution_m)

    def broken(*_: Any, **__: Any) -> None:
        raise FloatingPointError("made up")

    monkeypatch.setattr(sweep, "GRIDS_M", (60.0,))
    monkeypatch.setattr(VoellmySolver, "run", broken)
    assert sweep.measure(store_at, tmp_path, [0], None)
    with pytest.raises(SystemExit, match="FloatingPointError"):
        sweep.rows_of(store_at, tmp_path, [0])


def test_a_run_cut_off_at_the_step_limit_gives_no_cost(
    sweep: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ensemble would call it failed and run it again. Its time is not that of a member."""

    def short(which: Block, index: int) -> tuple[str, VoellmyParameters, SolverSettings]:
        name, parameters, settings = _small_member(which, index)
        return name, parameters, settings.model_copy(update={"max_steps": 3})

    monkeypatch.setattr(sweep, "member", short)
    row = sweep.run_once(_store(tmp_path, 60.0), 0, 60.0, 60.0)
    assert row["steps"] == 3 and row["error"] == "Incomplete"


@pytest.mark.parametrize("others", [0.1, 1.5])
def test_the_sweeps_own_load_does_not_make_the_machine_busy(
    sweep: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    others: float,
) -> None:
    """After its first run a sweep alone on the machine leaves a load of about 1."""
    ran: list[int] = []

    def run_once(*_: Any) -> dict[str, Any]:
        ran.append(1)
        return {"processor_s": 1.0, "steps": 1, "error": None}

    def load() -> tuple[float, float, float]:
        # the first call to `run_once` only warms up, and is too short to leave a load
        return others + (1.0 if len(ran) > 1 else 0.0), 0.0, 0.0

    monkeypatch.setattr(sweep, "run_once", run_once)
    monkeypatch.setattr(sweep.os, "getloadavg", load)

    def store_at(resolution_m: float) -> MemberStore:
        return _store(tmp_path, resolution_m)

    assert sweep.measure(store_at, tmp_path, [0, 2], None)
    rows = sweep.rows_of(store_at, tmp_path, [0, 2])
    assert [r["machine_was_busy"] for r in rows] == [others > 1.0] * 4
    assert sweep.document(rows)["machine"]["busy"] is (others > 1.0)


def test_only_the_registered_plan_is_planned_to_fit_the_storage_cap() -> None:
    """Section 5.5: at most 0.4 MB for a member at 60 m and 1.5 MB at 30 m, and a cap of 512 MB."""
    sweep = _script("runout_timing_sweep")
    plans = {n: sweep.project(p, _costs(sweep, 1.0, 1.0)) for n, (_, p) in sweep.PLANS.items()}
    assert plans["60 m"]["planned_storage_mb_at_most"] == pytest.approx(852 * 0.4 + 32 * 1.5)
    fits = [name for name, plan in plans.items() if plan["planned_storage_within_the_cap"]]
    assert fits == ["60 m"]


def test_the_projection_covers_every_block_of_the_design() -> None:
    sweep = _script("runout_timing_sweep")
    plans = {
        name: sweep.project(plan, _costs(sweep, 36.0, 360.0))
        for name, (_, plan) in sweep.PLANS.items()
    }
    design = json.loads((REPO / "reports" / "runout_v2" / "design.json").read_text("utf-8"))
    for plan in plans.values():
        assert set(plan["blocks"]) == {b.name for b in BLOCKS if not b.only_after_failure}
        assert plan["total"]["runs"] == design["total_runs"] == 884
        assert "verification2_core_hours" in plan["not_in_the_total"]
    # at 0.01 and 0.1 core-hours a member; 8 members take twice the steps
    assert plans["60 m"]["total"]["core_hours"] == pytest.approx((844 + 16) / 100 + 32 / 10)
    assert plans["60 m"]["total"]["runs_at_30m"] == 32
    assert plans["30 m"]["total"]["core_hours"] == pytest.approx((844 + 16) / 10 + 32 / 100)
    assert plans["30 m"]["blocks"]["grid30"]["runs_at_30m"] == 0
    assert plans["60 m"]["within_the_stop"] and not plans["30 m"]["within_the_stop"]
    a, b = (plans[f"mix, {k} friction at 30 m"]["total"] for k in ("low", "high"))
    assert a["runs_at_30m"] + b["runs_at_30m"] == 884, "the two mixes are each other's reverse"
    assert plans["60 m"]["not_in_the_total"]["library_grown_to_its_maximum_core_hours"] == 6.4
    assert plans["60 m"]["not_in_the_total"]["verification2_core_hours"] == 1.28


def test_the_60_m_projection_is_the_launchers_own_for_equal_costs() -> None:
    """At the ten-fold cost of a 30 m member that `launch.projection` assumes."""
    sweep = _script("runout_timing_sweep")
    ours = sweep.project(sweep.PLANS["60 m"][1], _costs(sweep, 36.0, 360.0))["total"]["core_hours"]
    pilot = [{"index": i, "core_s": 36.0, "size_bytes": 1} for i in range(8)]
    assert ours == pytest.approx(launcher.projection(pilot)[0])


def test_cost_follows_friction_and_is_flat_beyond_the_timed_members() -> None:
    sweep = _script("runout_timing_sweep")
    low, high = member_values(LIBRARY_SEED, 2)["mu"], member_values(LIBRARY_SEED, 6)["mu"]
    costs = {60.0: {2: 100.0, 6: 20.0}, 30.0: {2: 1000.0, 6: 200.0}}
    assert sweep.cost_s(costs, 60.0, 0.001) == 100.0 and sweep.cost_s(costs, 60.0, 0.3) == 20.0
    assert sweep.cost_s(costs, 60.0, math.sqrt(low * high)) == pytest.approx(60.0)
    total = sweep.project(sweep.PLANS["60 m"][1], costs)["total"]
    assert total["core_hours"] < total["core_hours_if_all_cost_the_dearest"]


def test_the_share_that_fits_the_stop() -> None:
    sweep = _script("runout_timing_sweep")

    def rows(coarse: float, fine: float) -> list[dict[str, Any]]:
        return [
            {"index": i, "resolution_m": g, "processor_s": s}
            for i in (0, 2)
            for g, s in ((60.0, coarse), (30.0, fine))
        ]

    assert sweep.add_up(rows(1.0, 10.0))["share_at_30m_that_fits_the_stop"] == 1.0
    assert sweep.add_up(rows(1000.0, 9000.0))["share_at_30m_that_fits_the_stop"] == 0.0
    # 11.8 core-hours at 60 m and 86.32 at 30 m
    share = sweep.add_up(rows(36.0, 360.0))["share_at_30m_that_fits_the_stop"]
    assert share == pytest.approx((40.0 - 11.8) / (86.32 - 11.8), abs=1e-3)


# -- the compiled step against the plain one -------------------------------------------------------


@pytest.fixture
def check(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _script("runout_kernel_check")
    monkeypatch.setattr(module, "member", _small_member)
    return module


def _l4(evidence: dict[str, Any]) -> launcher.Condition:
    return launcher._l4(
        launcher._Situation(
            repo=REPO, directory=REPO, text="", record={}, evidence=evidence, decisions={}
        )
    )


def _made_up(store: MemberStore, index: int) -> dict[str, Any]:
    return {
        "index": index,
        "reach_difference_m": 0.0,
        "arrival_relative_difference": 0.0,
        "equal_in_every_value": True,
        "errors": {},
    }


def test_both_steps_are_run_and_agree(check: ModuleType, tmp_path: Path) -> None:
    from serac.models.runout.solver import VoellmySolver

    store = _store(tmp_path, 60.0)
    taken: list[bool] = []
    run = VoellmySolver.run

    def noted(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        taken.append(self.compiled)
        return run(self, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(VoellmySolver, "run", noted)
        row = check.compare(store, 0)
    assert taken == [True, False]
    assert abs(row["reach_difference_m"]) <= 60.0
    assert abs(row["arrival_relative_difference"]) <= 0.01
    assert row["errors"] == {}
    assert set(row) == {
        *check.EVIDENCE_KEYS,
        "equal_in_every_value",
        "errors",
        "compiled_processor_s",
        "plain_processor_s",
    }, "nothing about the flow but the two differences"


def test_a_wrong_kernel_is_seen(
    check: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The compiled runs get another turbulent friction than the plain ones."""
    from serac.models.runout.solver import VoellmySolver

    run = VoellmySolver.run

    def wrong(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        if self.compiled:
            self.p = self.p.model_copy(update={"xi_m_s2": 200.0})
        return run(self, *args, **kwargs)

    monkeypatch.setattr(VoellmySolver, "run", wrong)
    row = check.compare(_store(tmp_path, 60.0), 0)
    assert not row["equal_in_every_value"]
    difference = row["arrival_relative_difference"]
    assert difference is None or abs(difference) > 0.01


def test_a_step_that_raises_gives_no_difference(
    check: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.models.runout.solver import VoellmySolver

    run = VoellmySolver.run

    def fails(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        if not self.compiled:
            raise FloatingPointError("made up")
        return run(self, *args, **kwargs)

    monkeypatch.setattr(VoellmySolver, "run", fails)
    row = check.compare(_store(tmp_path, 60.0), 0)
    assert row["errors"] == {"plain": "FloatingPointError"}
    assert row["reach_difference_m"] is None and row["arrival_relative_difference"] is None


def test_two_runs_cut_off_at_the_step_limit_are_no_agreement(
    check: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def short(which: Block, index: int) -> tuple[str, VoellmyParameters, SolverSettings]:
        name, parameters, settings = _small_member(which, index)
        return name, parameters, settings.model_copy(update={"max_steps": 3})

    monkeypatch.setattr(check, "member", short)
    row = check.compare(_store(tmp_path, 60.0), 0)
    assert row["errors"] == {"compiled": "Incomplete", "plain": "Incomplete"}
    assert row["reach_difference_m"] is None and row["arrival_relative_difference"] is None


def test_the_arrival_difference_is_the_largest_and_never_a_guess(check: ModuleType) -> None:
    nan = math.nan
    slow = np.asarray([0.0, 100.0, 200.0, nan])
    assert check.arrival_difference(slow.copy(), slow) == 0.0
    assert check.arrival_difference(np.asarray([0.0, 101.0, 196.0, nan]), slow) == -0.02
    # one step gets somewhere that the other does not, on either side
    assert check.arrival_difference(np.asarray([0.0, 100.0, nan, nan]), slow) is None
    assert check.arrival_difference(np.asarray([0.0, 100.0, 200.0, 300.0]), slow) is None
    # wet from the start with one step only
    assert check.arrival_difference(np.asarray([5.0, 100.0, 200.0, nan]), slow) is None
    assert check.arrival_difference(np.asarray([nan]), np.asarray([nan])) is None


def test_the_reach_difference_is_in_metres_along_the_river(
    check: ModuleType, tmp_path: Path
) -> None:
    from types import SimpleNamespace

    store = _store(tmp_path, 60.0)

    def wet_to(column: int, depth_m: float = 5.0) -> Any:
        depth = np.zeros(store.terrain.shape)
        depth[store.terrain.domain_mask] = depth_m
        depth[:, column + 1 :] = 0.0
        return SimpleNamespace(max_depth=depth)

    assert check.reach_difference(store, wet_to(20), wet_to(20)) == 0.0
    assert check.reach_difference(store, wet_to(23), wet_to(20)) == 180.0
    assert check.reach_difference(store, wet_to(18), wet_to(20)) == -120.0
    # below 1 m the second depth has no furthest cell, and that is no agreement
    assert check.reach_difference(store, wet_to(20, 0.7), wet_to(20)) is None


def test_the_check_goes_on_where_it_stopped(check: ModuleType, tmp_path: Path) -> None:
    store, ran = _store(tmp_path, 60.0), list[int]()

    def killed_at_two(at: MemberStore, index: int) -> dict[str, Any]:
        if index == 2 and len(ran) == 2:
            raise KeyboardInterrupt
        ran.append(index)
        return _made_up(at, index)

    with pytest.raises(KeyboardInterrupt):
        check.measure(store, tmp_path, 8, None, killed_at_two)
    assert ran == [0, 1]
    ran.append(-1)
    assert check.measure(store, tmp_path, 8, None, killed_at_two)
    assert ran == [0, 1, -1, 2, 3, 4, 5, 6, 7]
    assert not check.measure(store, tmp_path, 9, 0.0, killed_at_two), "no time left"


def test_what_it_reports_is_what_l4_reads(
    check: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path, 60.0)
    assert check.measure(store, tmp_path, 7, None, _made_up)
    with pytest.raises(SystemExit, match="at least 8"):
        check.document(store, tmp_path, 7)
    with pytest.raises(SystemExit, match=r"\[7\]"):
        check.document(store, tmp_path, 8)
    assert check.measure(store, tmp_path, 8, None, _made_up)
    evidence = check.document(store, tmp_path, 8)["launch_evidence"]
    assert _l4({**launcher.launch_evidence_template(), **evidence}).holds

    # a member that disagrees is reported with the others, and L4 then fails
    path = tmp_path / "kernel_0003.json"
    row = json.loads(path.read_text("utf-8"))
    path.write_text(json.dumps({**row, "arrival_relative_difference": None}), encoding="utf-8")
    evidence = check.document(store, tmp_path, 8)["launch_evidence"]
    assert len(evidence["kernel_against_solver"]) == 8 and not _l4(evidence).holds

    monkeypatch.setattr(store, "source", "0" * 64)
    with pytest.raises(SystemExit, match="this code and bed"):
        check.document(store, tmp_path, 8)
