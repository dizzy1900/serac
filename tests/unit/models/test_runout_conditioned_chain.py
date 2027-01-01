"""The whole chain of the new ensemble on a conditioned river bed: cuts, added ground, side outlets.

SYNTHETIC ground (`runout_made_up_beds.py`). The first half runs the solver on it, briefly. The
second half hands the launcher a full set of made-up member outcomes on that bed, because a library
needs 640 of them, and follows them to a forecast and to the gates.
"""

from __future__ import annotations

import dataclasses
import json
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.runout_made_up_beds import made_up_terrain, made_up_valley

from serac.domain.manifest import Provenance
from serac.models.runout import bed_choice, launch
from serac.models.runout.bed_check import alternative, fingerprint, measure, opening_problems
from serac.models.runout.calibration_v2 import reference_forecast
from serac.models.runout.design_v2 import LIBRARY_SEED, Block, block, member_values
from serac.models.runout.ensemble_forecast import EnsembleForecaster
from serac.models.runout.errors import SolverVersionMismatchError
from serac.models.runout.launch import LaunchRefusedError
from serac.models.runout.library import Library, TransectRef
from serac.models.runout.member_run import MemberStore, StoredMember
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.solver import VoellmySolver
from serac.models.runout.terrain import CorridorTerrain

CANDIDATES = ("lower-of-two", "patch-breach")
PLACES = [
    TransectRef(transect_id=name, chainage_m=at)
    for name, at in (("one", 1500.0), ("two", 3000.0), ("three", 6900.0), ("four", 9000.0))
]
ground = cache(made_up_terrain)


def _store(repo: Path, terrain: CorridorTerrain) -> MemberStore:
    return MemberStore(repo, terrain, PLACES, aoi_id="test-aoi")


def _member(store: MemberStore, index: int = 0, seconds: float = 120.0) -> StoredMember:
    drawn = member_values(LIBRARY_SEED, index)
    return store.run_with(
        "library",
        f"library-{index:04d}",
        VoellmyParameters(
            release_volume_m3=8.0e5,
            ice_fraction=0.2,
            release_elevation_band_m=(2960.0, 3200.0),
            entrainment_coefficient=drawn["entrainment_coefficient"],
            mu=0.01,
            xi_m_s2=1500.0,
        ),
        SolverSettings(
            resolution_m=store.terrain.grid.resolution_m,
            max_time_s=seconds,
            output_interval_s=30.0,
            stop_kinetic_fraction=0.0,
        ),
        seed=LIBRARY_SEED,
        index=index,
        drawn=drawn,
    )


class _Short(MemberStore):
    """The real store, whose members are short runs of a small slide."""

    def run(self, which: Block, index: int) -> StoredMember:
        return _member(self, index, 30.0)

    def load(self, which: Block, index: int) -> StoredMember | None:
        path = self.root / which.name / f"{which.name}-{index:04d}" / "run.json"
        return _member(self, index, 30.0) if path.exists() else None


# -- the ground ------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", CANDIDATES)
@pytest.mark.parametrize("resolution_m", [60.0, 30.0])
def test_the_made_up_bed_has_everything_a_candidate_brings(name: str, resolution_m: float) -> None:
    terrain = ground(name, resolution_m)
    corridor = made_up_valley(resolution_m).mask
    found = measure(terrain, corridor)
    assert found.acceptable, found
    assert found.side_outlet_cells > 0 and found.added_cells > 0
    assert found.river_cut_max_m > 30.0
    assert terrain.bed is not None and terrain.bed.spec.bed_id == name
    second = alternative(terrain)
    assert opening_problems(second, corridor) == []
    assert fingerprint(second) != fingerprint(terrain)


# -- members, by the solver ------------------------------------------------------------------------


@pytest.mark.parametrize("name", CANDIDATES)
def test_a_member_on_a_conditioned_bed_is_stored_whole(tmp_path: Path, name: str) -> None:
    store = _store(tmp_path, ground(name, 60.0))
    member = _member(store)
    assert not member.cached and not member.row.failed.any()
    assert np.isfinite(member.row.lateral_outflow_m3[0])
    assert np.isfinite(member.row.added_ground_m3[0])
    run = json.loads((store.root / "library/library-0000/run.json").read_text(encoding="utf-8"))
    assert run["terrain_hash"] == fingerprint(store.terrain)
    assert run["openings"]["side_outlet_cells"] > 0 and run["openings"]["added_cells"] > 0
    assert store.terrain.bed is not None
    assert set(store.terrain.bed.assumptions) <= set(run["assumptions"])
    again = _member(store)
    assert again.cached and again.row.status.tolist() == member.row.status.tolist()
    jaxa = ["JAXA" in (e.licence or "") for e in store.ledger.entries()]
    assert jaxa and set(jaxa) == {name == "lower-of-two"}


def test_the_second_bed_does_not_repeat_what_the_first_says_of_itself(tmp_path: Path) -> None:
    first = ground("patch-breach", 60.0)
    store = _store(tmp_path, alternative(first))
    _member(store)
    run = json.loads((store.root / "library/library-0000/run.json").read_text(encoding="utf-8"))
    assert first.bed is not None
    assert not set(first.bed.assumptions) & set(run["assumptions"])
    assert any("Second bed of the paired block" in a for a in run["assumptions"])


def test_a_block_is_taken_up_again_after_a_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _Short(tmp_path, ground("patch-breach", 60.0), PLACES, aoi_id="test-aoi")
    which, advance, count = block("library"), VoellmySolver.run, [0]

    def stops_at_the_third(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        count[0] += 1
        if count[0] == 3:
            raise KeyboardInterrupt
        return advance(self, *args, **kwargs)

    monkeypatch.setattr(VoellmySolver, "run", stops_at_the_third)
    with pytest.raises(KeyboardInterrupt):
        launch._run(store, which, [0, 1, 2, 3])
    assert len(list(store.root.rglob("run.json"))) == 2
    done = launch._run(store, which, [0, 1, 2, 3])
    assert done.done == done.total == 4 and count[0] == 5  # the two finished ones stay


def test_a_member_that_fails_is_kept_and_the_block_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _Short(tmp_path, ground("lower-of-two", 60.0), PLACES, aoi_id="test-aoi")
    advance, count = VoellmySolver.run, [0]

    def breaks_twice(self: VoellmySolver, *args: Any, **kwargs: Any) -> Any:
        count[0] += 1
        if count[0] <= 2:
            raise FloatingPointError("overflow")
        return advance(self, *args, **kwargs)

    monkeypatch.setattr(VoellmySolver, "run", breaks_twice)
    which = block("library")
    assert launch._run(store, which, [0, 1]).done == 2
    first, second = store.load(which, 0), store.load(which, 1)
    assert first is not None and first.row.failed.all()
    assert second is not None and not second.row.failed.any()


def test_members_of_another_bed_stop_the_launcher_and_are_kept(tmp_path: Path) -> None:
    which = block("library")
    old = _Short(tmp_path, ground("lower-of-two", 60.0), PLACES, aoi_id="test-aoi")
    launch._run(old, which, [0])
    before = {p: p.read_bytes() for p in old.root.rglob("*") if p.is_file()}
    new = _Short(tmp_path, ground("patch-breach", 60.0), PLACES, aoi_id="test-aoi")
    with pytest.raises(LaunchRefusedError, match="another bed"):
        launch._run(new, which, [0])
    assert {p: p.read_bytes() for p in old.root.rglob("*") if p.is_file()} == before


def test_the_size_of_a_member_hardly_grows_with_empty_model_area(tmp_path: Path) -> None:
    """A candidate's grid has a third more cells. Cells that stay dry compress to almost nothing."""
    small = ground("patch-breach", 60.0)
    wide = _widened(small, 60)
    sizes = [_member(_store(tmp_path / str(i), t)).size_bytes for i, t in enumerate((small, wide))]
    assert wide.elevation.size > 1.9 * small.elevation.size
    assert sizes[1] < 1.15 * sizes[0]


def _widened(terrain: CorridorTerrain, columns: int) -> CorridorTerrain:
    """The same ground with `columns` more on the right that belong to no model domain."""

    def wide(values: Any) -> Any:
        fill = False if values.dtype == bool else values.dtype.type(0)
        return np.pad(values, ((0, 0), (0, columns)), constant_values=fill)

    grid = terrain.grid
    changes = {
        f.name: wide(getattr(terrain, f.name))
        for f in dataclasses.fields(terrain)
        if isinstance(getattr(terrain, f.name), np.ndarray)
    }
    changes["grid"] = grid.model_copy(
        update={
            "width": grid.width + columns,
            "x_max": grid.x_max + columns * grid.resolution_m,
        }
    )
    return dataclasses.replace(terrain, bed=None, **changes)


# -- from finished members to a forecast -----------------------------------------------------------


@pytest.fixture(scope="module", params=CANDIDATES)
def published(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Any:
    """A library on a made-up conditioned bed that stands in for the bed in force."""
    from tests.unit.models.runout_synthetic import library, paired_blocks

    name = request.param
    terrain = ground(name, 60.0)
    sha256 = fingerprint(terrain)
    made_up = library(640)
    openings = launch_openings(terrain)
    tables = {"library": made_up.members, **paired_blocks()}
    # water left by the side and stood on added ground in every one of these members
    tables = {
        k: dataclasses.replace(
            t,
            lateral_outflow_m3=np.full_like(t.lateral_outflow_m3, 1.0e4),
            added_ground_m3=np.full_like(t.added_ground_m3, 2.0e4),
        )
        for k, t in tables.items()
    }

    class Finished:
        provenance = Provenance.synthetic
        aoi_id = made_up.manifest.aoi_id
        ids = made_up.manifest.transect_ids
        transects = made_up.manifest.transects
        terrain_hash = sha256

        class terrain:  # noqa: N801
            chainage_m = np.array([[0.0, 100_000.0, 170_000.0]])
            river_mask = np.array([[True, True, False]])

        def load(self, which: Any, index: int) -> StoredMember | None:
            if which.name not in tables:
                return None
            rows = np.flatnonzero(tables[which.name].index == index)
            return StoredMember(tables[which.name].take(rows), 1.0, 1, cached=True)

    Finished.openings = openings  # type: ignore[attr-defined]
    directory = tmp_path_factory.mktemp(name)
    with pytest.MonkeyPatch.context() as patch:
        _in_force(patch, name, sha256)
        patch.setattr(launch, "_store", lambda repo, which: Finished())
        patch.setattr(launch, "require_launch", lambda repo, block_name: None)
        patch.setattr(launch, "_recorded_library", lambda repo: None)
        launch.assemble(directory, directory)
    return name, sha256, directory


def launch_openings(terrain: CorridorTerrain) -> dict[str, int]:
    assert terrain.side_outlet_mask is not None and terrain.extension_mask is not None
    return {
        "side_outlet_cells": int(terrain.side_outlet_mask.sum()),
        "added_cells": int(terrain.extension_mask.sum()),
    }


def _in_force(patch: pytest.MonkeyPatch, name: str, sha256: str) -> None:
    from serac.models.runout import ensemble_forecast
    from serac.validation import runout_v2

    bed = dataclasses.replace(bed_choice.NAMED_BEDS[name], sha256_60m=sha256)
    patch.setitem(bed_choice.NAMED_BEDS, name, bed)
    for module in (ensemble_forecast, runout_v2):
        patch.setattr(module, "BED_SHA256", sha256)


def test_a_forecast_on_a_conditioned_bed_has_classes_and_names_the_bed(
    published: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    name, sha256, directory = published
    _in_force(monkeypatch, name, sha256)
    forecast = reference_forecast(EnsembleForecaster.load(directory))
    said = " ".join(forecast.assumptions)
    assert forecast.volume_classes is not None and len(forecast.volume_classes) == 4
    assert forecast.transect_reach and forecast.transect_arrivals
    assert f"River bed `{name}`" in said
    other = next(n for n in CANDIDATES if n != name)
    assert f"River bed `{other}`" not in said
    assert ("JAXA" in said) == (name == "lower-of-two")


def test_the_gates_judge_a_library_on_a_conditioned_bed(
    published: Any, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.validation import runout_v2
    from serac.validation.result import Suite

    name, sha256, directory = published
    _in_force(monkeypatch, name, sha256)
    # the real bed is not the made-up one; its check has a test of its own below
    monkeypatch.setattr(runout_v2, "_check_bed", lambda suite, repo: None)
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(suite, repo_root, directory, provenance=Provenance.synthetic)
    result = suite.result()
    broken = {c.name: c.details for c in result.checks if c.failed}
    assert not set(broken) - set(result.unmet_criteria), broken


def test_a_library_of_a_bed_that_is_not_in_force_is_refused(published: Any) -> None:
    _, _, directory = published
    with pytest.raises(SolverVersionMismatchError, match="another bed"):
        EnsembleForecaster.load(directory)
    assert Library.load(directory).manifest.added_cells > 0


def test_ground_that_is_not_the_named_bed_fails_the_suite(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from serac.validation import runout_v2
    from serac.validation.result import Suite

    def wrong(repo: Path, resolution_m: float) -> Any:
        raise bed_choice.WrongBedError("other ground")

    monkeypatch.setattr(runout_v2, "tree_bed", wrong)
    suite = Suite("runout", repo_root)
    runout_v2._check_bed(suite, repo_root)
    [check] = [c for c in suite.result().checks if c.name == "v2.bed_is_the_named_one"]
    assert check.failed
