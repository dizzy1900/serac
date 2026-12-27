"""The five analyses that D12 listed as missing, on synthetic outcomes with known answers.

No runout model runs here. `glide` is a formula: how far a member goes depends on its friction and,
if a test asks for it, on whether it entrains. The event record of the target is a copy with made-up
arrival times and lives only in a temporary folder.
"""

from __future__ import annotations

import json
import math
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.benchmark.conftest import PACKS
from tests.unit.benchmark.test_runner import SMALL_GRID, make, write_freeze
from typer.testing import CliRunner

from serac.adapters.eo.cog_window import GridWindow, write_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark import evaluate as evaluate_module
from serac.benchmark import runner as runner_module
from serac.benchmark.evaluate import (
    Evaluation,
    _Blur,
    _deposit_score,
    _Run,
    _Weighed,
    registered_report,
)
from serac.benchmark.inference import (
    Box,
    Members,
    PopulationGrid,
    Tier,
    design_members,
    forecast_weights,
    ln_volume_prior,
    population_posterior,
    top_up,
)
from serac.benchmark.packs import Basis, DepthRaster, Interval, PackError, Release, load_inputs
from serac.benchmark.protocol import TARGET_EVENT, load_protocol
from serac.benchmark.runner import FreezeError, Runner
from serac.benchmark.simulate import MemberResult, Simulator, Site, build_site
from serac.benchmark.target import load_target_record, target_box
from serac.errors import SeracError

MIDDLE_LN_MU = 0.5 * (math.log(0.001) + math.log(0.7))
SITES = ("CHA", "BLA", "BON", "KOL", "ARU", "FLA")


def glide(*, with_entrainment: float = 1.0) -> Simulator:
    """Reach is 2.6 km at the middle of the friction range and falls as friction grows.

    It runs from 1.6 to 4.2 km, so that no member leaves the synthetic ground. `with_entrainment`
    multiplies it for a member that entrains.
    """

    def run(site: Site, members: Members, index: int) -> MemberResult:
        reach = 2600.0 * math.exp(-0.15 * (float(members.ln_mu[index]) - MIDDLE_LN_MU))
        if members.entrainment[index] > 0:
            reach *= with_entrainment
        wet = (site.chainage_m > 60.0) & (site.chainage_m <= reach) & (site.offset_m <= 150.0)
        depth = np.where(wet, 5.0, 0.0).astype(np.float32)
        first = np.where(wet, site.chainage_m / 30.0, np.nan).astype(np.float32)
        return MemberResult(depth, depth, (first,) * 3, 30.0 + reach / 30.0, False, 0.0)

    return run


def edit(path: Path, change: Callable[[dict[str, Any]], None]) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document))


def observe_reach(root: Path, runner_events: dict[str, str], reach_km: dict[str, float]) -> None:
    """Give each named site an observed reach of `reach_km`, good to 0.02 km."""
    for site, reach in reach_km.items():

        def change(document: dict[str, Any], reach: float = reach) -> None:
            document["endpoints"][0].update(low=reach - 0.02, high=reach + 0.02)

        edit(root / PACKS / runner_events[site] / "observations.json", change)


def events_of(root: Path) -> dict[str, str]:
    return {site: spec["events"][0] for site, spec in load_protocol(root)["sites"].items()}


def write_freeze_again(root: Path) -> None:
    """Freeze a changed synthetic tree. The real harness refuses this once members exist."""
    folder = root / runner_module.MEMBERS_DIR
    aside = root / "aside"
    if folder.is_dir():
        folder.rename(aside)
    write_freeze(root)
    if aside.is_dir():
        aside.rename(folder)


def forget_members(root: Path) -> None:
    shutil.rmtree(root / runner_module.MEMBERS_DIR)


def small(root: Path, simulator: Simulator, **validity: float) -> Runner:
    """The registered harness with fewer members and a coarser population grid."""
    runner = make(root, simulator=simulator)
    runner.protocol["design"].update(stage1_members=64, stage2_members=16, fine_pairs=6)
    runner.protocol["inference"].update(
        top_up_members=64, max_top_ups=1, grid_points={**SMALL_GRID, "location_ln_mu": 20}
    )
    runner.protocol["validity"].update(min_effective_sample_size_prediction=5, **validity)
    return runner


def primary_of(evaluation: Evaluation) -> dict[str, Any]:
    return {"analysis": "primary", **evaluation.report()}


def shut_gates(root: Path, *names: str) -> None:
    """Mark gates as not met, which blocks the sites they name."""

    def change(document: dict[str, Any]) -> None:
        for gate in document["gates"]:
            if gate["id"] in names:
                gate["status"] = "not_met"

    edit(root / "reports/runout_benchmark/solver_gates.json", change)


@pytest.fixture(scope="module")
def protocol(repo_root: Path) -> dict[str, Any]:
    return load_protocol(repo_root)


@pytest.fixture(scope="module")
def box(protocol: dict[str, Any]) -> Box:
    return Box.from_protocol(protocol)


def release_of(low: float, high: float) -> Release:
    return Release(
        volume_m3=Interval(low=low, high=high, unit="m3", basis=Basis.design),
        rock_fraction=None,
        top_elevation_m=Interval(low=0, high=0, unit="m", basis=Basis.design),
        missing="synthetic",
    )


# -- 1. pooling within one class (section 6.2) -----------------------------------------------------


def test_pooling_within_a_class_helps_only_where_the_classes_differ(admitted: Path) -> None:
    """Four short sites and two long ones, then six alike. Kolka is alone in its class."""
    skill = {}
    for name, reach in (
        ("differ", {"BLA": 1.95, "BON": 1.95, "KOL": 1.95, "ARU": 3.0, "FLA": 3.0}),
        ("alike", dict.fromkeys(SITES[1:], 2.5)),
    ):
        observe_reach(admitted, events_of(admitted), reach)
        write_freeze_again(admitted)
        runner = small(admitted, glide())
        runner.forecast()
        evaluation = Evaluation(runner)
        primary = primary_of(evaluation)
        before = json.dumps(primary, sort_keys=True, default=str)
        found = evaluation.within_class(primary)
        assert json.dumps(primary, sort_keys=True, default=str) == before
        assert (found["analysis"], found["decides"]) == ("sensitivity", "nothing")
        assert "rules" not in found
        sites = found["sites"]
        assert (
            sites["KOL"]["not_evaluated"] == "no other site is of the class rock_ice_onto_glacier"
        )
        assert sites["ARU"]["learned_from"] == ["FLA"] and sites["FLA"]["learned_from"] == ["ARU"]
        assert (
            "KOL" not in sites["BLA"]["learned_from"] and "ARU" not in sites["BLA"]["learned_from"]
        )
        skill[name] = {
            key: sites[key]["primary_endpoint"]["skill_over_primary_forecast"]
            for key in ("BLA", "BON", "ARU", "FLA")
        }
        alone = found["by_class"]["rock_ice_onto_glacier"]
        assert alone["learned_within_the_class"]["evaluated"] == []
        assert alone["learned_within_the_class"]["mean_skill_over_best_baseline"] is None
        assert alone["learned_from_every_site"]["evaluated"] == ["KOL"]
        forget_members(admitted)
    assert min(skill["differ"][key] for key in ("ARU", "FLA")) > 0.2
    assert max(skill["alike"].values()) < 0.1


def test_a_class_with_nobody_to_learn_from_is_not_evaluated(admitted: Path) -> None:
    """Gate G5 stops Chamoli and Kolka and gate G9 stops Blatten, so Bondo is left alone."""
    shut_gates(admitted, "G5", "G9")
    write_freeze(admitted)
    runner = small(admitted, glide())
    runner.forecast()
    evaluation = Evaluation(runner)
    primary = primary_of(evaluation)
    sites = evaluation.within_class(primary)["sites"]
    assert sites["BLA"]["not_evaluated"] == "not run (gate G9)"
    assert sites["BON"]["not_evaluated"] == (
        "no other site of the class bedrock_rock_ice says anything: "
        "BLA was not run, CHA was not run"
    )
    # a peer that ran but fits no member teaches nothing either, and is not a flat prior in disguise
    assert "not_evaluated" not in sites["ARU"]
    assert evaluation._found is not None
    silent = evaluation._found["FLA"]
    evaluation._found["FLA"] = replace(silent, ln_like=np.full(silent.members.size, -np.inf))
    again = evaluation.within_class(primary)
    assert again["sites"]["ARU"]["not_evaluated"].endswith("FLA fits no member")
    tally = again["by_class"]["bedrock_rock_ice"]["learned_within_the_class"]
    assert tally["evaluated"] == [] and tally["not_evaluated"] == ["BLA", "BON", "CHA"]
    # and R8 has no population from all six sites
    assert evaluation.target(primary)["R8"]["verdict"] == "not evaluated"


# -- 2. with and without the members that have no entrainment (section 6.3) ------------------------


def test_leaving_out_zero_entrainment_matters_only_if_entrainment_does(admitted: Path) -> None:
    """If entrainment lengthens the runs, not knowing it widens the forecast."""
    observe_reach(admitted, events_of(admitted), dict.fromkeys(SITES[1:], 2.5))
    width = {}
    for name, factor in (("present", 1.4), ("absent", 1.0)):
        write_freeze_again(admitted)
        runner = small(admitted, glide(with_entrainment=factor))
        runner.forecast()
        evaluation = Evaluation(runner)
        with_, without = evaluation.report(), evaluation.report(entrained_only=True)
        assert with_["members_without_entrainment"] and not without["members_without_entrainment"]
        assert [r["rule"] for r in without["rules"]] == [r["rule"] for r in with_["rules"]]

        def spread(report: dict[str, Any]) -> float:
            rows = [report["sites"][key]["endpoints"] for key in ("BLA", "BON", "KOL")]
            ends = [next(iter(row.values())) for row in rows]
            return float(np.mean([math.log(e["high90"] / e["low90"]) for e in ends]))

        width[name] = spread(without) / spread(with_)
        forget_members(admitted)
    assert width["present"] < 0.93
    assert width["absent"] == pytest.approx(1.0, abs=0.07)


# -- 3. the depth of Blatten's deposit (section 8) -------------------------------------------------


@pytest.fixture
def deposit(
    repo_root: Path, protocol: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., dict[str, Any]]:
    """Score members that each leave one thickness on the lower plane, where 5 m was surveyed."""
    monkeypatch.chdir(repo_root)
    inputs = load_inputs(repo_root / PACKS, "plane")
    site = build_site(repo_root, inputs)
    lower = (site.chainage_m > 2200.0) & (site.chainage_m < 2800.0) & (site.offset_m < 100.0)
    surveyed = np.where(lower, 5.0, 0.0)
    raster = tmp_path / "deposit.tif"
    write_grid(raster, surveyed, site.window, {"provenance": "synthetic"})

    def score(
        depths_m: list[float], weights: list[float], *, fine_m: float = 5.0, **changed: Any
    ) -> dict[str, Any]:
        def save(name: str, depth_m: float) -> Path:
            left = np.where(lower, depth_m, 0.0).astype(np.float32)
            path = tmp_path / f"{name}.npz"
            MemberResult(left, left, (left,) * 3, 1.0, False, 0.0).save(path, np.zeros(4))
            return path

        coarse = [save(f"c{k}", d) for k, d in enumerate(depths_m)]
        fine = [save(f"f{k}", fine_m) for k in range(3)]
        described = DepthRaster.model_validate(
            {
                "path": raster.name,
                "sha256": sha256_of_file(raster) if raster.is_file() else "0" * 64,
                "committed": False,
                "source": {"key": "s", "url": "https://example.org", "sha256": "0" * 64},
                "error_m": 1.0,
                "error_share": 0.2,
                **changed,
            }
        )
        run = _Run(inputs, site, design_members_stub(), coarse, fine, _Blur(0, {}, {}))
        w = np.array(weights)
        weighed = _Weighed(coarse, w / w.sum(), np.full(w.size, 1 / w.size), 0)
        return _deposit_score(tmp_path, run, described, weighed, protocol)

    return score


def design_members_stub() -> Members:
    return Members(*[np.zeros(1)] * 5)


def test_a_forecast_that_leaves_the_surveyed_deposit_beats_one_that_leaves_nothing(
    deposit: Callable[..., dict[str, Any]],
) -> None:
    right = deposit([5.0, 5.0, 5.0], [1.0, 1.0, 1.0])
    # 5 m surveyed to a metre either way, against nothing, is 5 m of error in every cell
    assert right["score_m_if_nothing_forecast"] == pytest.approx(5.0)
    assert right["score_m"] < 1.0
    assert right["score_m"] == pytest.approx(right["score_m_flat_friction"])
    assert right["scored_km2"] == pytest.approx(right["observed_km2"])
    assert right["summed_score_m3"] == pytest.approx(right["score_m"] * right["scored_km2"] * 1e6)
    assert right["grid_error_ln"] == pytest.approx(0.0) and right["sigma_ln"] == 0.35
    assert "no rule uses it" in right["role"]
    # weights that find the right thickness do better than flat ones
    learned = deposit([5.0, 20.0, 20.0], [0.98, 0.01, 0.01])
    assert learned["score_m"] < learned["score_m_flat_friction"]


def test_a_forecast_with_no_deposit_scores_as_nothing(
    deposit: Callable[..., dict[str, Any]],
) -> None:
    bare = deposit([0.0, 0.0, 0.0], [1.0, 1.0, 1.0], fine_m=0.0)
    assert bare["score_m"] == pytest.approx(bare["score_m_if_nothing_forecast"])
    # nothing to compare between cell sizes: the floor is used and the report says so
    assert not bare["grid_error_measured"] and bare["sigma_ln"] == 0.35
    # half the thickness at the finer cell size is carried in the blur
    carried = deposit([5.0, 5.0, 5.0], [1.0, 1.0, 1.0], fine_m=2.5)
    assert carried["grid_error_ln"] == pytest.approx(math.log(2.0))
    assert carried["sigma_ln"] == pytest.approx(math.hypot(0.35, math.log(2.0)))


def test_a_missing_survey_is_not_evaluated_and_another_one_is_refused(
    deposit: Callable[..., dict[str, Any]], tmp_path: Path
) -> None:
    gone = deposit([5.0], [1.0], path="elsewhere.tif")
    assert gone == {"not_evaluated": "elsewhere.tif is not here"}
    with pytest.raises(PackError, match="not the file its pack was built on"):
        deposit([5.0], [1.0], sha256="1" * 64)
    window = GridWindow(32632, 0.0, 0.0, 30.0, 4, 4)
    write_grid(tmp_path / "small.tif", np.ones((4, 4)), window, {"provenance": "synthetic"})
    with pytest.raises(PackError, match="not on the grid"):
        deposit([5.0], [1.0], path="small.tif", sha256=sha256_of_file(tmp_path / "small.tif"))


# -- 4. rule R8 (section 15) -----------------------------------------------------------------------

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


def test_the_real_record_gives_four_arrivals_and_a_range_of_volumes(repo_root: Path) -> None:
    """Read here for its form. Langtang is not blind, and no run is compared with it."""
    record = load_target_record(repo_root)
    assert [obs.transect_id for obs in record.arrivals] == [
        name.replace("-", "_") for name in TRANSECTS_KM
    ]
    assert all(0 < obs.low <= obs.high for obs in record.arrivals)
    assert record.volume_m3[1] > 10 * record.volume_m3[0]


def test_volumes_at_the_target_are_drawn_from_its_whole_range(
    protocol: dict[str, Any], box: Box
) -> None:
    """A quarter to four times the middle would not reach the ends of a range this wide."""
    release = release_of(1e7, 4.9e8)
    wide = target_box(box, release)
    members, same = (design_members(b, 128, 20261224) for b in (wide, box))
    assert (members.ln_mu == same.ln_mu).all() and (members.entrainment == same.entrainment).all()
    volume = release.volume_m3.middle * np.exp(members.ln_volume_factor)
    assert volume.min() < 1.1e7 and volume.max() > 4.5e8 and np.median(volume) < 1e8
    grid = PopulationGrid.from_protocol(protocol, box)
    flat = population_posterior(grid, [])
    weights = forecast_weights(grid, flat, members, release, Tier.public)
    assert (weights > 0).all()
    more = top_up(
        wide, grid, flat, members, release, batches=1, batch_size=64, seed=1, tier=Tier.public
    )
    drawn = release.volume_m3.middle * np.exp(more.ln_volume_factor[128:])
    assert drawn.min() >= 1e7 * (1 - 1e-9) and drawn.max() <= 4.9e8 * (1 + 1e-9)
    ends = np.array([math.log(0.9e7 / 2.5e8), math.log(1e8 / 2.5e8), math.log(5e8 / 2.5e8)])
    density = np.exp(ln_volume_prior(release, Tier.public, ends))
    assert density == pytest.approx([0.0, 1.0 / math.log(49.0), 0.0])
    with pytest.raises(ValueError, match="two different"):
        target_box(box, release_of(1e7, 1e7))


def test_r8_judges_the_population_of_all_six_sites_against_the_record(
    admitted: Path, repo_root: Path
) -> None:
    observe_reach(admitted, events_of(admitted), dict.fromkeys(SITES[1:], 2.5))
    add_target(admitted, repo_root)
    write_freeze(admitted)
    runner = small(admitted, glide())
    done = runner.forecast()
    assert TARGET_EVENT not in done, "the target is not run with the six sites"
    members = admitted / "data/interim/runout_benchmark"
    evaluation = Evaluation(runner)
    primary = primary_of(evaluation)
    assert not list(members.glob(f"*/{TARGET_EVENT}")), "nor before their result is complete"
    before = json.dumps(primary, sort_keys=True, default=str)

    found = evaluation.target(primary)
    r8 = found["R8"]
    assert r8["verdict"] == "passed", r8["says"]
    assert found["blind"] is False and r8["blind"] is False and "not validation" in r8["analysis"]
    assert r8["population_from"] == sorted(SITES) and r8["last_transect"] == "galchhi"
    assert r8["probability_of_the_last_transect_in_6h"] > 0.9
    assert r8["edge_weight_before_the_last_transect"] == 0.0
    ledger = (admitted / "data/manifest.jsonl").read_text()
    assert f"runout_benchmark/{TARGET_EVENT}/forecast" in ledger
    # Langtang is in no part of the primary result, before it is run or after
    assert json.dumps(primary, sort_keys=True, default=str) == before
    assert set(evaluation._found or {}) == set(SITES)
    assert json.dumps(primary_of(Evaluation(runner)), sort_keys=True, default=str) == before

    # the same runs against other outcomes
    record = load_target_record(admitted)
    run = evaluation._target_run(record)

    def against(scale: dict[int, float]) -> dict[str, Any]:
        moved = [
            obs.model_copy(
                update={"low": obs.low * scale.get(k, 1.0), "high": obs.high * scale.get(k, 1.0)}
            )
            for k, obs in enumerate(record.arrivals)
        ]
        return evaluation._consistency(run, replace(record, arrivals=moved))

    assert against({1: 3.0})["verdict"] == "passed"  # one interval outside, and later than forecast
    two = against({1: 3.0, 2: 3.0})
    assert two["verdict"] == "failed" and "2 of 4 transects outside" in two["says"]
    early = against({1: 0.3})
    assert early["verdict"] == "failed" and "earlier than the forecast allows" in early["says"]
    # a last transect that the population says is out of reach
    last = record.arrivals[-1].model_copy(update={"id": "arrival_far", "transect_id": "far"})
    beyond = replace(record, arrivals=[*record.arrivals[:-1], last])
    out_of_reach = evaluation._consistency(evaluation._target_run(beyond), beyond)
    assert out_of_reach["verdict"] == "failed"
    assert out_of_reach["probability_of_the_last_transect_in_6h"] < 0.05
    assert "reaches the last transect in six hours" in out_of_reach["says"]
    # runs that carry too little weight cannot pass, whatever they say
    runner.protocol["validity"]["min_effective_sample_size_prediction"] = 10_000
    thin = evaluation._consistency(run, record)
    assert thin["verdict"] == "failed" and "effective sample size" in thin["says"]


def test_a_target_that_lacks_something_is_never_a_pass(admitted: Path, repo_root: Path) -> None:
    folder = admitted / PACKS / TARGET_EVENT
    record = admitted / "data/events" / f"{TARGET_EVENT}.json"
    runner = small(admitted, glide())
    write_freeze(admitted)
    runner.forecast()
    evaluation = Evaluation(runner)
    primary = primary_of(evaluation)

    def refused() -> str:
        found = evaluation.target(primary)
        assert found["R8"]["verdict"] == "not evaluated"
        assert found["friction_from_langtang"]["not_evaluated"] == found["R8"]["says"]
        assert not list(admitted.glob(f"data/interim/runout_benchmark/*/{TARGET_EVENT}"))
        return str(found["R8"]["says"])

    def refreeze() -> None:
        write_freeze_again(admitted)

    assert "there is no event pack" in refused()
    add_target(admitted, repo_root)
    assert "its inputs were not frozen" in refused()
    assert "is not the event record that was frozen" in refused()
    refreeze()
    good_inputs, good_record = (path.read_text() for path in (folder / "inputs.json", record))
    record.unlink()
    assert "is not in the event library" in refused()
    record.write_text(good_record)

    def one_less(document: dict[str, Any]) -> None:
        document["transect_observations"][1]["arrival_time_min"] = None
        for source in document["sources"]:
            source["claims_supported"] = [
                claim
                for claim in source["claims_supported"]
                if claim != "transect_observations[1].arrival_time_min"
            ] or ["notes"]

    edit(record, one_less)
    refreeze()
    assert refused() == "the event record has 3 arrivals, not 4"
    record.write_text(good_record)
    for change, says in (
        ({"time_limit_s": 7200.0}, "before the 21600 s of R8"),
        ({"blockers": ["no source outline"]}, "pack: no source outline"),
    ):
        edit(folder / "inputs.json", lambda document, new=change: document.update(new))
        refreeze()
        assert says in refused()
        (folder / "inputs.json").write_text(good_inputs)
    # a pack with volumes of its own is a mistake, not a gap
    edit(
        folder / "inputs.json",
        lambda document: document["release"]["volume_m3"].update(low=1e8, high=2e8),
    )
    refreeze()
    with pytest.raises(PackError, match="not the record's public range"):
        evaluation.target(primary)
    (folder / "inputs.json").write_text(good_inputs)
    refreeze()
    # with everything there it runs, and a member that is lost or altered is not passed over
    assert evaluation.target(primary)["R8"]["verdict"] in ("passed", "failed")
    member = next(admitted.glob(f"data/interim/runout_benchmark/*/{TARGET_EVENT}/forecast/*.npz"))
    member.write_bytes(member.read_bytes() + b"\0")
    with pytest.raises(FreezeError, match="not the member that was hashed"):
        evaluation.target(primary)
    member.unlink()
    assert evaluation.target(primary)["R8"]["verdict"] in ("passed", "failed")
    assert member.is_file(), "a missing member is run again"


# -- 5. friction conditioned on Langtang (section 15) ----------------------------------------------


@pytest.mark.parametrize(("site_reach_km", "carries_over"), [(1.9, False), (3.0, True)])
def test_friction_from_langtang_misses_only_if_the_sites_need_another(
    admitted: Path, repo_root: Path, site_reach_km: float, carries_over: bool
) -> None:
    """Langtang goes past 2.8 km here. Sites that stop at 1.9 km need more friction than it had."""
    observe_reach(admitted, events_of(admitted), dict.fromkeys(SITES[1:], site_reach_km))
    add_target(admitted, repo_root, km={"galchhi": 2.8})
    write_freeze(admitted)
    runner = small(admitted, glide())
    runner.forecast()
    evaluation = Evaluation(runner)
    primary = primary_of(evaluation)
    before = json.dumps(primary, sort_keys=True, default=str)
    found = evaluation.target(primary)["friction_from_langtang"]
    assert json.dumps(primary, sort_keys=True, default=str) == before
    assert found["analysis"] == "sensitivity" and found["decides"] == "nothing"
    assert found["blind"] is False and "rules" not in found
    assert len(found["arrivals_used"]) == 4
    # past 2.8 km means friction below the middle of the range
    assert found["langtang_mu_5_50_95"][1] < math.exp(MIDDLE_LN_MU)
    assert found["langtang_effective_sample_size"] > 1
    reach_sites = set(SITES[1:])
    missed = set(found["all_sites"]["missed"]) & reach_sites
    assert missed == (set() if carries_over else reach_sites)
    assert not set(found["primary_result"]["missed"]) & reach_sites


def test_langtang_arrivals_no_member_can_explain_condition_nothing(
    admitted: Path, repo_root: Path
) -> None:
    add_target(admitted, repo_root)
    write_freeze(admitted)
    runner = small(admitted, glide())
    runner.forecast()
    evaluation = Evaluation(runner)
    primary = primary_of(evaluation)
    record = load_target_record(admitted)
    run = evaluation._target_run(record)
    late = [
        o.model_copy(update={"low": 1e6 * o.low, "high": 1e6 * o.high}) for o in record.arrivals
    ]
    found = evaluation._transfer(run, replace(record, arrivals=late), primary)
    assert found["not_evaluated"] == "no member reproduces the arrivals at Langtang"
    unmeasured = replace(
        run, scored=replace(run.scored, grid_error=dict.fromkeys(run.scored.grid_error, math.inf))
    )
    found = evaluation._transfer(unmeasured, record, primary)
    assert found["not_evaluated"] == "no arrival at Langtang has a measured grid error"


# -- all of it -------------------------------------------------------------------------------------


def test_the_command_writes_every_registered_analysis_and_says_what_each_is(
    admitted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no pack for Langtang, as in the repository today."""
    from serac import cli_benchmark

    blatten = admitted / PACKS / "blatten-2025"
    site = build_site(admitted, load_inputs(admitted / PACKS, "blatten-2025"))
    surveyed = np.where((site.chainage_m < 2500.0) & (site.offset_m <= 150.0), 5.0, 0.0)
    write_grid(blatten / "deposit.tif", surveyed, site.window, {"provenance": "synthetic"})
    raster = {
        "path": (PACKS / "blatten-2025/deposit.tif").as_posix(),
        "sha256": sha256_of_file(blatten / "deposit.tif"),
        "committed": False,
        "source": {"key": "s", "url": "https://example.org", "sha256": "0" * 64},
        "error_m": 1.0,
        "error_share": 0.2,
    }
    edit(blatten / "observations.json", lambda document: document.update(deposit=raster))
    write_freeze(admitted)
    runner = small(admitted, glide())
    runner.forecast()
    monkeypatch.setattr(cli_benchmark, "Runner", lambda root, echo: runner)
    out = admitted / "result.json"
    result = CliRunner().invoke(
        cli_benchmark.app, ["evaluate", "--root", str(admitted), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "R8, not blind: not evaluated (there is no event pack" in result.output
    document = json.loads(out.read_text())
    assert document["primary"]["analysis"] == "primary"
    assert [r["rule"] for r in document["primary"]["rules"]][6:] == [f"R{n}" for n in range(2, 8)]
    named = {
        "spread_x0.5",
        "spread_x2",
        "without_zero_entrainment_members",
        "tier_F",
        "wet_0.1_m",
        "wet_1_m",
        "pooled_within_class",
    }
    assert set(document["sensitivities"]) == named
    for name, one in document["sensitivities"].items():
        assert (one["analysis"], one["decides"]) == ("sensitivity", "nothing"), name
        assert "verdicts_that_differ" in one or name == "pooled_within_class"
    assert document["target"]["R8"]["verdict"] == "not evaluated"
    depth = document["primary"]["sites"]["BLA"]["deposit_depth"]
    assert 0 < depth["score_m"] < depth["score_m_if_nothing_forecast"]
    assert all(
        "deposit_depth" not in entry
        for key, entry in document["primary"]["sites"].items()
        if key != "BLA"
    )


def test_what_does_not_need_the_target_is_saved_before_it_is_run(
    monkeypatch: pytest.MonkeyPatch, protocol: dict[str, Any]
) -> None:
    class Stub:
        def __init__(self, runner: Any, **_: Any) -> None: ...

        def report(self, **_: Any) -> dict[str, Any]:
            return {"rules": [{"rule": "R2", "verdict": "passed"}]}

        def within_class(self, primary: Any) -> dict[str, Any]:
            return {}

        def target(self, primary: Any) -> dict[str, Any]:
            raise SeracError("the target's run broke")

    class Bare:
        pass

    bare: Any = Bare()
    bare.protocol = protocol
    monkeypatch.setattr(evaluate_module, "Evaluation", Stub)
    saved: list[set[str]] = []
    with pytest.raises(SeracError, match="broke"):
        registered_report(bare, lambda document: saved.append(set(document)))
    assert saved == [{"primary", "sensitivities"}]
