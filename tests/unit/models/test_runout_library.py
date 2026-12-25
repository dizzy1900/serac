"""The stored ensemble: what it refuses, and that what is saved is what is loaded."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import F64, IDS, library, paired_blocks, table

from serac.models.runout.design_v2 import LIBRARY_SEED
from serac.models.runout.library import (
    Library,
    LibraryError,
    MemberTable,
    Status,
    load_block,
    paired_sensitivity,
    recording_source_sha256,
    solver_source_sha256,
    thin_transects,
)


def test_a_library_survives_the_disk_exactly(tmp_path: Path) -> None:
    original = library(200, failed=(3, 77))
    saved = original.save(tmp_path, {"grid30": paired_blocks()["grid30"]})
    loaded = Library.load(tmp_path)
    assert loaded.manifest == saved.manifest
    for f in dataclasses.fields(original.members):
        if f.name != "parameters":
            np.testing.assert_array_equal(
                getattr(loaded.members, f.name), getattr(original.members, f.name), f.name
            )
    for name, values in original.members.parameters.items():
        np.testing.assert_array_equal(loaded.members.parameters[name], values)
    assert len(load_block(tmp_path, loaded.manifest, "grid30")) == 32


def test_the_committed_part_stays_under_a_megabyte(tmp_path: Path) -> None:
    library(640).save(tmp_path)
    assert (tmp_path / "library.parquet").stat().st_size < 1_000_000


def test_a_changed_table_is_refused(tmp_path: Path) -> None:
    library(40).save(tmp_path)
    path = tmp_path / "library.parquet"
    path.write_bytes(path.read_bytes() + b"\0")
    with pytest.raises(LibraryError, match="its manifest says"):
        Library.load(tmp_path)


def test_no_library_is_an_error_that_says_so(tmp_path: Path) -> None:
    with pytest.raises(LibraryError, match="no v2 ensemble has been run"):
        Library.load(tmp_path)


def test_a_member_that_did_not_arrive_has_no_arrival_time_on_disk(tmp_path: Path) -> None:
    import pyarrow.parquet as pq

    library(200).save(tmp_path)
    stored = pq.read_table(tmp_path / "library.parquet")
    status = stored["status:galchhi"].to_pylist()
    times = stored["arrival_s:galchhi"].to_pylist()
    assert {"arrived", "stopped_short"} <= set(status)
    assert all((t is None) == (s != "arrived") for s, t in zip(status, times, strict=True))


def test_filling_in_zero_for_a_missing_arrival_is_refused() -> None:
    """v0 stored 0 s for every member that did not arrive, and trained on it."""
    members = library(200).members
    filled = np.nan_to_num(members.arrival_s, nan=0.0)
    with pytest.raises(LibraryError, match="exactly where the status"):
        dataclasses.replace(members, arrival_s=filled)
    everywhere = np.full_like(members.status, str(Status.arrived))
    with pytest.raises(LibraryError, match="zero or less"):
        dataclasses.replace(members, arrival_s=filled, status=everywhere)


def test_a_member_listed_twice_is_refused() -> None:
    members = library(20).members
    with pytest.raises(LibraryError, match="twice"):
        members.take(np.asarray([0, 1, 1]))


PER_MEMBER = [
    f.name
    for f in dataclasses.fields(MemberTable)
    if f.name not in ("parameters", "status") and getattr(library(2).members, f.name).ndim == 1
]


@pytest.mark.parametrize("name", [*PER_MEMBER, "max_depth_bins_m", "deposit_bins_m", "arrival_s"])
def test_a_column_of_another_length_is_refused(name: str) -> None:
    members = library(20).members
    with pytest.raises(LibraryError, match=r"is \(19|bins are"):
        dataclasses.replace(members, **{name: getattr(members, name)[:19]})


def test_bins_that_do_not_line_up_are_refused() -> None:
    members = library(20).members
    with pytest.raises(LibraryError, match="bins are"):
        dataclasses.replace(members, deposit_bins_m=members.deposit_bins_m[:, :399])


def test_an_end_status_nobody_defined_is_refused() -> None:
    members = library(20).members
    ends = np.where(np.arange(20) == 7, "gave up", members.end_status)
    with pytest.raises(LibraryError, match="unknown end status"):
        dataclasses.replace(members, end_status=ends)


def test_simulation_output_may_not_be_called_real() -> None:
    with pytest.raises(ValueError, match="never real"):
        library(20, provenance="real")


def test_the_source_hash_moves_with_the_solver_and_with_a_kernel(tmp_path: Path) -> None:
    names = ("solver.py", "params.py", "terrain.py", "release.py")
    for name in names:
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
    seen = [solver_source_sha256(tmp_path)]
    assert seen[0] == solver_source_sha256(tmp_path)
    for name in (*names, "kernel_v04.py", "_kernel.c"):
        (tmp_path / name).write_text("x = 2\n", encoding="utf-8")
        seen.append(solver_source_sha256(tmp_path))
    assert len(set(seen)) == 7
    # what the kernel compiles to is not the same file on two machines
    (tmp_path / "_kernel.so").write_bytes(b"\0")
    assert solver_source_sha256(tmp_path) == seen[-1]


def test_the_recording_hash_moves_with_the_code_that_reduces_a_run(tmp_path: Path) -> None:
    names = ("member_outcome.py", "member_run.py", "runner.py", "corridor.py")
    for name in names:
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
    seen = {recording_source_sha256(tmp_path)}
    for name in names:
        (tmp_path / name).write_text("x = 2\n", encoding="utf-8")
        seen.add(recording_source_sha256(tmp_path))
    assert len(seen) == 5


# -- the grid allowance ------------------------------------------------------------------------


def test_grid_allowance_is_the_ninety_percent_rank_of_each_direction() -> None:
    indices = list(range(32))
    coarse = table(LIBRARY_SEED, indices)
    ratio = np.linspace(-0.05, 0.10, 32)  # ln(T30 / T60)
    fine = dataclasses.replace(coarse, arrival_s=coarse.arrival_s * np.exp(ratio)[:, None])
    grid = paired_sensitivity(coarse, fine, IDS)
    first = grid["rasuwagadhi-gyirong"]
    arrived = coarse.status[:, 0] == Status.arrived
    seen = np.sort(ratio[arrived])
    n = len(seen)
    rank = int(np.ceil(9 * (n + 1) / 10))
    assert first.pairs == n
    assert first.late == pytest.approx(seen[rank - 1])
    assert first.early == pytest.approx(-seen[n - rank])


def test_the_depth_allowance_is_measured_from_the_same_pairs() -> None:
    indices = list(range(32))
    coarse = table(LIBRARY_SEED, indices)
    ratio = np.linspace(-0.05, 0.10, 32)  # ln(D30 / D60)
    fine = dataclasses.replace(coarse, peak_depth_m=coarse.peak_depth_m * np.exp(ratio)[:, None])
    first = paired_sensitivity(coarse, fine, IDS)[IDS[0]]
    seen = np.sort(ratio[coarse.status[:, 0] == Status.arrived])
    n = len(seen)
    rank = int(np.ceil(9 * (n + 1) / 10))
    assert first.deeper == pytest.approx(seen[rank - 1])
    assert first.shallower == pytest.approx(-seen[n - rank])
    assert first.depth_median_abs_log_ratio == pytest.approx(np.median(np.abs(seen)))
    assert (first.early, first.late) == (0.0, 0.0)


def _everything_arrives(p: dict[str, F64]) -> tuple[F64, F64]:
    n = len(p["mu"])
    return np.full(n, 50.0), np.full(n, 1.0e9)


@pytest.mark.parametrize(
    ("arrived", "thin"), [(63, False), (64, True), (99, True), (100, False), (640, False)]
)
def test_a_transect_is_thin_between_a_tenth_and_a_hundred(arrived: int, thin: bool) -> None:
    members = table(LIBRARY_SEED, list(range(640)), _everything_arrives)
    status = members.status.copy()
    status[arrived:, 3] = str(Status.stopped_short)
    time = np.where(status == Status.arrived, members.arrival_s, np.nan)
    columns = {
        name: np.where(status == Status.arrived, getattr(members, name), np.nan)
        for name in ("first_2cm_s", "first_2m_s", "peak_depth_m", "peak_discharge_m3s")
    }
    changed = dataclasses.replace(members, status=status, arrival_s=time, **columns)
    assert thin_transects(changed) == ([3] if thin else [])


def test_the_hash_of_the_table_is_known_before_it_is_written(tmp_path: Path) -> None:
    lib = library(40)
    before = lib.table_sha256()
    assert lib.save(tmp_path).manifest.blocks["library"].sha256 == before


def test_a_transect_with_few_pairs_borrows_the_largest_allowance() -> None:
    lib = library(640)
    grid = lib.manifest.grid
    few = [tid for tid, g in grid.items() if g.pairs < 10]
    assert few, "the synthetic simulator should leave the last transect short of pairs"
    largest = max(g.late for g in grid.values() if not g.borrowed)
    assert all(grid[tid].borrowed and grid[tid].late == largest for tid in few)
    assert not json.loads(lib.manifest.model_dump_json())["grid"][IDS[0]]["borrowed"]


def test_no_transect_with_enough_pairs_is_no_measurement() -> None:
    few = table(LIBRARY_SEED, list(range(5)))
    assert paired_sensitivity(few, few, IDS) == {}
