"""The v2 gates: green on a synthetic library whose answers are known, red on every corruption.

SYNTHETIC. The library here is `tests/unit/models/runout_synthetic.py`, generated and labelled as
such, in a temporary directory. A gate that cannot fail is worth nothing (AG-5), so most of this
file breaks one thing at a time (G-mutate).
"""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
import pytest
from tests.unit.models.runout_synthetic import (
    TRANSECTS,
    before_launch,
    library,
    paired_blocks,
    table,
)

from serac.domain.forecast import ConfidenceTier
from serac.domain.manifest import Provenance
from serac.models.runout import calibration_v2, ensemble_forecast, orderstats, verification
from serac.models.runout.bed_check import MAP_FILES
from serac.models.runout.calibration_page import FOLD_MISSES_ACCEPTED, render
from serac.models.runout.design_v2 import (
    DESIGN_V2_DIR,
    ENOUGH_ARRIVED,
    HORIZON_S,
    SECOND_VERIFICATION_SEED,
)
from serac.models.runout.ensemble_forecast import EnsembleForecaster, VerificationFailedError
from serac.models.runout.library import (
    Library,
    LibraryError,
    MemberTable,
    Status,
    TransectRef,
    paired_sensitivity,
)
from serac.models.runout.terrain import DEFAULT_AOI
from serac.validation import runout_v2
from serac.validation.result import Suite, SuiteResult

MAP = Path("data/aoi") / DEFAULT_AOI

EXPECTED_UNMET = {"v2.inundation_iou", "v2.arrival_mae"}
"""The pre-registration says these two will be unmet: a forecast does not know the friction."""

STORED = ("library.json", "calibration.json", "reference_forecast.json")


def _publish(directory: Path, lib: Library, blocks: dict[str, MemberTable]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    lib.save(directory, blocks)
    report = calibration_v2.build(directory, allow_superseded=True)
    (directory / "calibration.json").write_text(json.dumps(report), encoding="utf-8")
    (directory / "calibration.md").write_text(render(report), encoding="utf-8")
    forecaster = EnsembleForecaster(lib, report=report, allow_superseded=True)
    calibration_v2.write_reference(forecaster, directory)


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("v2")
    _publish(directory, library(640), paired_blocks())
    return directory


@pytest.fixture
def copy(published: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(published, tmp_path / "v2"))


def _judge(repo_root: Path, directory: Path, **kwargs: Any) -> SuiteResult:
    suite = Suite("runout", repo_root)
    runout_v2.run_checks(
        suite, repo_root, directory, **{"provenance": Provenance.synthetic, **kwargs}
    )
    return suite.result()


def _broken(result: SuiteResult) -> set[str]:
    return {c.name for c in result.checks if c.failed} - EXPECTED_UNMET - {"v2.horizon_long_enough"}


def test_a_sound_library_passes_everything_but_the_two_emulator_gates(
    repo_root: Path, published: Path
) -> None:
    result = _judge(repo_root, published)
    failed = {c.name: c.details for c in result.checks if c.failed}
    # In this made-up simulator 14 % of the possible arrivals at Galchhi are still under way at 6 h.
    assert set(result.unmet_criteria) == EXPECTED_UNMET | {"v2.horizon_long_enough"}, failed
    assert not {c.name for c in result.checks if c.failed} - set(result.unmet_criteria), failed
    assert len(result.checks) >= 20


def test_without_a_library_it_says_the_gates_are_unscored(repo_root: Path, tmp_path: Path) -> None:
    result = _judge(repo_root, tmp_path)
    missing = next(c for c in result.checks if c.name == "v2.library_present")
    assert not missing.ok and "unscored" in missing.details
    assert not _broken(result)


def test_a_synthetic_library_may_not_be_published(repo_root: Path, published: Path) -> None:
    assert "v2.provenance" in _broken(_judge(repo_root, published, provenance=Provenance.derived))


# -- G-mutate: the calibration report ------------------------------------------------------------


def _leaves(node: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    if isinstance(node, dict):
        return [leaf for k, v in node.items() for leaf in _leaves(v, (*path, k))]
    if isinstance(node, list):
        return [leaf for k, v in enumerate(node) for leaf in _leaves(v, (*path, k))]
    return [path] if isinstance(node, int | float) else []


def test_every_number_in_the_report_is_checked(published: Path) -> None:
    """Move each number in turn, by a little, and the report no longer matches the tables."""
    report = json.loads((published / "calibration.json").read_text(encoding="utf-8"))
    manifest = Library.load(published).manifest
    ids = manifest.transect_ids
    tables = {
        name: runout_v2._read(published / entry.file, ids)
        for name, entry in manifest.blocks.items()
    }
    found = runout_v2.recompute(manifest, tables)
    leaves = _leaves(report)
    assert len(leaves) > 250
    assert not runout_v2.report_problems(tables["library"], ids, found, report)
    unnoticed = []
    for leaf in leaves:
        node = report
        for key in leaf[:-1]:
            node = node[key]
        before = node[leaf[-1]]
        node[leaf[-1]] = before + 1 if isinstance(before, int) else before * 1.001 + 1e-4
        if not runout_v2.report_problems(tables["library"], ids, found, report):
            unnoticed.append(leaf)
        node[leaf[-1]] = before
    assert not unnoticed


def test_a_verdict_written_into_the_report_changes_nothing(repo_root: Path, copy: Path) -> None:
    path = copy / "calibration.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    report["scores"]["default"]["gate_pass"] = True
    path.write_text(json.dumps(report), encoding="utf-8")
    result = _judge(repo_root, copy)
    assert set(result.unmet_criteria) >= EXPECTED_UNMET
    assert "v2.report_is_what_the_tables_say" in _broken(result)


@pytest.mark.parametrize("name", ["library.parquet", "verification.parquet", "grid30.parquet"])
def test_a_changed_table_does_not_load(repo_root: Path, copy: Path, name: str) -> None:
    path = copy / name
    path.write_bytes(path.read_bytes() + b"\0")
    assert _broken(_judge(repo_root, copy)) == {"v2.library_loads"}


@pytest.mark.parametrize("name", STORED)
def test_a_missing_file_is_not_a_pass(repo_root: Path, copy: Path, name: str) -> None:
    (copy / name).unlink()
    result = _judge(repo_root, copy)
    if name == "library.json":
        assert any(c.name == "v2.library_present" and not c.ok for c in result.checks)
    else:
        # without its report the forecast from disk says that the comparison is missing
        also = {"v2.report_loads"} if name == "calibration.json" else set()
        assert _broken(result) == {"v2.library_loads"} | also


# -- between the library and its verification block ----------------------------------------------


@pytest.fixture
def alone(tmp_path: Path) -> Path:
    """What `assemble` writes once the library block is finished, and nothing else is."""
    lib = library(640, with_grid=False, with_bed=False)
    calibration_v2.write_reference(EnsembleForecaster(lib), tmp_path)
    lib.save(tmp_path)
    return tmp_path


def test_a_library_waiting_for_its_verification_block_is_not_broken(
    repo_root: Path, alone: Path
) -> None:
    """It has to be committed in this state before the block may run."""
    result = _judge(repo_root, alone)
    assert not _broken(result), [c.details for c in result.checks if c.failed]
    check = next(c for c in result.checks if c.name == "v2.verification_present")
    assert not check.ok and not check.failed and "unscored" in check.details


def test_a_library_waiting_for_its_verification_block_is_still_checked(
    repo_root: Path, alone: Path
) -> None:
    recorded = _broken(_judge(repo_root, alone, provenance=Provenance.derived))
    assert {"v2.provenance", "v2.library_is_the_recorded_one"} <= recorded
    path = alone / "library.parquet"
    path.write_bytes(path.read_bytes() + b"\0")
    assert _broken(_judge(repo_root, alone)) == {"v2.library_loads"}


def test_bad_members_are_noticed_before_the_verification_block(
    repo_root: Path, tmp_path: Path
) -> None:
    lib = library(640, with_grid=False, with_bed=False)
    lib = Library(lib.manifest, _another_draw(lib.members))
    calibration_v2.write_reference(EnsembleForecaster(lib), tmp_path)
    lib.save(tmp_path)
    assert "v2.members_are_the_design" in _broken(_judge(repo_root, tmp_path))


@pytest.mark.parametrize("name", ["calibration.json", "calibration.md", "verification.parquet"])
def test_a_verification_block_cannot_be_dropped_after_it_was_seen(
    repo_root: Path, copy: Path, name: str
) -> None:
    """Taking it out of the manifest would otherwise turn a failure into a warning."""
    path = copy / "library.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    del manifest["blocks"]["verification"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    for other in {"calibration.json", "calibration.md", "verification.parquet"} - {name}:
        (copy / other).unlink()
    broken = _broken(_judge(repo_root, copy))
    assert broken == {"v2.nothing_left_out_of_the_manifest", "v2.library_loads"}


# -- the effect of entrainment -------------------------------------------------------------------


def test_the_effect_of_entrainment_is_reported_with_its_sign(tmp_path: Path) -> None:
    blocks = paired_blocks()
    without = blocks["no_entrainment"]
    blocks["no_entrainment"] = dataclasses.replace(without, peak_depth_m=without.peak_depth_m * 0.8)
    _publish(tmp_path, library(640), blocks)
    report = json.loads((tmp_path / "calibration.json").read_text(encoding="utf-8"))
    first = report["entrainment"][0]
    assert first["transect"] == "rasuwagadhi-gyirong"
    arrived = int((library(640).members.status[:32, 0] == Status.arrived).sum())
    assert first["pairs"] == 32 and first["both_arrive"] + first["only_with"] == arrived
    # the made-up members without entrainment take 1.01 times as long and are 0.8 times as deep
    assert first["arrival_median_log_ratio"] == pytest.approx(-np.log(1.01))
    assert first["arrival_p90_abs_log_ratio"] == pytest.approx(np.log(1.01))
    assert first["depth_median_log_ratio"] == pytest.approx(-np.log(0.8))


# -- the report as a page ------------------------------------------------------------------------


def test_the_page_shows_every_row_and_says_what_it_is(published: Path) -> None:
    page = (published / "calibration.md").read_text(encoding="utf-8")
    report = json.loads((published / "calibration.json").read_text(encoding="utf-8"))
    assert "**SYNTHETIC. No number here describes any flow.**" in page
    assert "NOT r.avaflow" in page and "nothing about a real flow" in page
    lines = page.splitlines()
    for row in report["rows"]:
        start = f"| {row['transect']} | {row['population']} | "
        members, bounds, folds, fresh = [n.split(" | ") for n in lines if n.startswith(start)]
        assert members[2:4] == [str(row["selected"]), str(row["arrived"])]
        assert bounds[6:8] == [f"{row[k]:.1f}" for k in ("published_low_min", "published_high_min")]
        assert folds[3].startswith(f"{row['folds']['below_low']} (")
        low, high = row["verification"]["miss_region"]
        assert fresh[5:] == [
            str(row["verification"]["below_low"]),
            str(row["verification"]["above_high"]),
            f"{low} to {high} |",
        ]


def test_a_page_that_is_not_the_reports_is_noticed(repo_root: Path, copy: Path) -> None:
    path = copy / "calibration.md"
    page = path.read_text(encoding="utf-8")
    path.write_text(page + "\nThe forecast is well calibrated.\n", encoding="utf-8")
    assert _broken(_judge(repo_root, copy)) == {"v2.report_is_rendered"}
    path.unlink()
    assert _broken(_judge(repo_root, copy)) == {"v2.report_is_rendered"}


def test_the_page_is_made_from_the_file_and_not_from_the_order_of_its_keys(
    published: Path, tmp_path: Path
) -> None:
    for name in (p.name for p in published.iterdir() if p.suffix != ".md"):
        shutil.copy(published / name, tmp_path / name)
    calibration_v2.write(tmp_path)
    report = json.loads((tmp_path / "calibration.json").read_text(encoding="utf-8"))
    assert (tmp_path / "calibration.md").read_text(encoding="utf-8") == render(report)


def test_the_depth_that_defines_arrival_is_reported_against_two_others(published: Path) -> None:
    report = json.loads((published / "calibration.json").read_text(encoding="utf-8"))
    first = report["definition"][0]
    # the made-up members pass 2 cm at 0.98 times their arrival, and 2 m at 1.05 times
    assert first["2cm_median_log_ratio"] == pytest.approx(np.log(0.98))
    assert first["2m_median_log_ratio"] == pytest.approx(np.log(1.05))
    assert first["reach_2cm"] == first["arrived"] == first["reach_2m"] > 0


def test_an_edited_reference_forecast_is_noticed(repo_root: Path, copy: Path) -> None:
    path = copy / "reference_forecast.json"
    path.write_text(path.read_text(encoding="utf-8").replace("Late:", "Later:"), encoding="utf-8")
    assert "v2.library_loads" in _broken(_judge(repo_root, copy))


def test_another_solver_version_is_reported(repo_root: Path, tmp_path: Path) -> None:
    for version, criterion in (("0.2.0", True), ("9.9.9", False)):
        directory = tmp_path / version
        _publish(directory, library(640, solver_version=version), paired_blocks())
        result = _judge(repo_root, directory)
        assert "v2.solver_is_current" in _broken(result)
        assert ("v2.solver_is_current" in result.unmet_criteria) is criterion


def test_another_bed_is_reported(repo_root: Path, tmp_path: Path) -> None:
    _publish(tmp_path / "v2", library(640, bed_sha256="1" * 64), paired_blocks())
    assert "v2.bed_is_current" in _broken(_judge(repo_root, tmp_path / "v2"))


def test_a_forecaster_that_accepts_another_bed_is_noticed(
    repo_root: Path, published: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("serac.models.runout.ensemble_forecast.BED_SHA256", "0" * 64)
    assert "v2.refuses_another_solver" in _broken(_judge(repo_root, published))


def test_a_forecaster_that_accepts_another_solver_is_noticed(
    repo_root: Path, published: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "serac.models.runout.ensemble_forecast.superseded_notice", lambda version: None
    )
    monkeypatch.setattr(
        "serac.models.runout.ensemble_forecast.solver_source_sha256", lambda: "0" * 64
    )
    assert "v2.refuses_another_solver" in _broken(_judge(repo_root, published))


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"design_hash": "0" * 64}, "design hash"),
        ({"aoi_id": "somewhere-else"}, "AOI"),
        ({"resolution_m": 10.0}, "resolution"),
        ({"horizon_s": 30_000.0}, "horizon"),
        ({"velocity_cap_m_s": 1.0e6}, "velocity cap"),
        ({"corridor_length_m": 120_000.0}, "bins"),
        (
            {
                "transects": [
                    TransectRef(transect_id=t, chainage_m=s / 2) for t, s in TRANSECTS.items()
                ]
            },
            "rasuwagadhi-gyirong at",
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_manifest_that_misstates_its_runs_is_noticed(
    repo_root: Path, tmp_path: Path, changes: dict[str, Any], said: str
) -> None:
    """Every number the other gates take from the manifest, wrong one at a time."""
    manifest = library(40, **changes).manifest
    suite = Suite("runout", repo_root)
    runout_v2._check_manifest(suite, repo_root, manifest)
    [check] = suite.result().checks
    assert check.name == "v2.manifest_is_the_design"
    assert check.failed and said in check.details


# -- G-mutate: the members -----------------------------------------------------------------------


def _with(name: str, rows: int, value: float) -> Callable[[MemberTable], MemberTable]:
    def change(members: MemberTable) -> MemberTable:
        array = getattr(members, name).copy()
        array[:rows] = value
        return dataclasses.replace(members, **{name: array})

    return change


def _another_draw(members: MemberTable) -> MemberTable:
    mu = members.parameters["mu"].copy()
    mu[0] = 0.05
    return dataclasses.replace(members, parameters={**members.parameters, "mu": mu})


def _everywhere_at_once(members: MemberTable) -> MemberTable:
    arrived = members.status == Status.arrived
    return dataclasses.replace(
        members, arrival_s=np.where(arrived, members.arrival_s[:, :1], np.nan)
    )


def _too_fast(one_in: int) -> Callable[[MemberTable], MemberTable]:
    """Some members at three times the velocity cap."""

    def change(members: MemberTable) -> MemberTable:
        fast = members.index % one_in == 0
        chainage = np.asarray([16_875.0, 31_121.0, 62_371.0, 96_975.0])
        times = np.where(fast[:, None], chainage / 360.0, members.arrival_s)
        arrived = members.status == Status.arrived
        return dataclasses.replace(members, arrival_s=np.where(arrived, times, np.nan))

    return change


def _censored_called_stopped(members: MemberTable) -> MemberTable:
    status = members.status.copy()
    status[status == Status.censored] = str(Status.stopped_short)
    return dataclasses.replace(members, status=status)


def _censored_called_stopped_throughout(members: MemberTable) -> MemberTable:
    """The end status changed to agree. Only the distance the front advanced still disagrees."""
    relabelled = _censored_called_stopped(members)
    end = np.where(members.end_status == "moving", "stopped", members.end_status)
    return dataclasses.replace(relabelled, end_status=end)


def _one_failed_untried(members: MemberTable) -> MemberTable:
    failed = library(640, failed=(5,)).members
    cfl = failed.cfl.copy()
    cfl[5] = 0.45
    return dataclasses.replace(failed, cfl=cfl)


def _left_sideways_called_the_end(members: MemberTable) -> MemberTable:
    """`left_corridor` for members of which nothing left at the downstream end."""
    end = np.where(members.end_status == "stopped", "left_corridor", members.end_status)
    return dataclasses.replace(members, end_status=end)


BAD_MEMBERS: list[tuple[str, Callable[[MemberTable], MemberTable]]] = [
    ("v2.members_are_the_design", _another_draw),
    ("v2.members_are_the_design", lambda members: members.take(np.arange(639))),
    ("v2.members_trustworthy", _with("mass_error", 40, 1e-6)),
    ("v2.members_trustworthy", _with("last_clip_s", 40, 400.0)),
    ("v2.members_trustworthy", _everywhere_at_once),
    ("v2.members_trustworthy", _too_fast(8)),
    ("v2.bounds_are_possible", _too_fast(16)),
    ("v2.fronts_are_as_stated", _censored_called_stopped),
    ("v2.fronts_are_as_stated", _censored_called_stopped_throughout),
    ("v2.fronts_are_as_stated", _left_sideways_called_the_end),
    ("v2.members_are_the_design", _one_failed_untried),
    ("v2.members_are_the_design", _with("cfl", 3, 0.3)),
]


@pytest.mark.parametrize(
    ("gate", "change"),
    BAD_MEMBERS,
    ids=[
        "another draw",
        "one dropped",
        "mass",
        "late clipping",
        "no travel time",
        "too fast",
        "too fast a bound",
        "censored called stopped",
        "censored called stopped throughout",
        "called gone downstream when nothing left there",
        "failed without a retry",
        "another cfl",
    ],
)
def test_members_that_cannot_be_trusted_are_noticed(
    repo_root: Path, tmp_path: Path, gate: str, change: Callable[[MemberTable], MemberTable]
) -> None:
    lib = library(640)
    _publish(tmp_path / "v2", Library(lib.manifest, change(lib.members)), paired_blocks())
    assert gate in _broken(_judge(repo_root, tmp_path / "v2"))


def test_volumes_that_do_not_fit_the_beds_openings_are_noticed(
    repo_root: Path, tmp_path: Path
) -> None:
    """Null for no opening, a number for every completed member of a bed that has one."""

    def judge(members: MemberTable, **openings: int) -> str | None:
        manifest = library(40, failed=(3,)).manifest.model_copy(update=openings)
        ids = list(TRANSECTS)
        pq.write_table(members.to_arrow(ids), tmp_path / "table.parquet")
        tables = {"library": runout_v2._read(tmp_path / "table.parquet", ids)}
        suite = Suite("runout", repo_root)
        runout_v2._check_volumes(suite, manifest, tables)
        [check] = suite.result().checks
        assert check.name == "v2.side_outflow_is_counted_apart"
        return check.details if check.failed else None

    closed = library(40, failed=(3,)).members
    lost = np.where(closed.failed, np.nan, 2.0)
    opened = dataclasses.replace(closed, lateral_outflow_m3=lost)
    assert judge(closed) is None
    assert judge(opened, side_outlet_cells=31) is None
    assert "39 of 39 completed members have a volume for side" in (judge(opened) or "")
    assert "0 of 39 completed members have a volume for side" in (
        judge(closed, side_outlet_cells=31) or ""
    )
    assert "volume for added ground" in (judge(closed, added_cells=5) or "")


def test_too_many_failures_are_noticed(repo_root: Path, tmp_path: Path) -> None:
    lib = library(640, failed=tuple(range(20)))
    _publish(tmp_path / "v2", lib, paired_blocks())
    assert "v2.few_members_failed" in _broken(_judge(repo_root, tmp_path / "v2"))


def test_failures_that_leave_the_last_transect_unbounded_are_noticed(
    repo_root: Path, tmp_path: Path
) -> None:
    """Nine of 640 is 1.4 %, inside the limit of 2 %. They still take ranks from every bound."""
    lib = library(640, failed=tuple(range(9)))
    arrived = (lib.members.status == Status.arrived).sum(axis=0)
    assert arrived[3] >= 100
    _publish(tmp_path / "v2", lib, paired_blocks())
    assert "v2.few_members_failed" in _broken(_judge(repo_root, tmp_path / "v2"))


def test_the_horizon_is_judged_by_the_arrivals_it_could_have_cut_off(
    repo_root: Path, published: Path
) -> None:
    """Of all 640 members 4 % are censored at Galchhi. Of those that might arrive it is 14 %."""
    status = library(640).members.status[:, 3]
    censored, arrived = (int((status == s).sum()) for s in (Status.censored, Status.arrived))
    assert censored / 640 < 0.10 < censored / (censored + arrived)
    check = next(
        c for c in _judge(repo_root, published).checks if c.name == "v2.horizon_long_enough"
    )
    assert check.failed and str(round(censored / (censored + arrived), 3)) in check.details


def test_a_library_grown_further_than_the_rule_allows_is_noticed(
    repo_root: Path, tmp_path: Path
) -> None:
    """640 members give enough arrivals here, so a 768th was chosen by somebody."""
    _publish(tmp_path / "v2", library(768), paired_blocks())
    result = _judge(repo_root, tmp_path / "v2")
    check = next(c for c in result.checks if c.name == "v2.members_are_the_design")
    assert check.failed and "extended although 640 members were enough" in check.details


def _blocks_with(name: str, factor: float, column: str = "arrival_s") -> dict[str, MemberTable]:
    blocks = paired_blocks()
    changed = getattr(blocks[name], column) * factor
    blocks[name] = dataclasses.replace(blocks[name], **{column: changed})
    return blocks


@pytest.mark.parametrize(
    ("gate", "name", "factor"),
    [
        ("v2.solver_repeats_itself", "repeat", 1.0 + 1e-12),
        ("v2.step_and_dry_depth_do_not_matter", "half_cfl", 1.1),
        ("v2.step_and_dry_depth_do_not_matter", "dry_5mm", 0.9),
        ("v2.fresh_members_agree", "verification", 0.4),
        ("v2.allowances_are_the_measured_ones", "grid30", 1.3),
        ("v2.allowances_are_the_measured_ones", "bed_alt", 1.3),
        ("v2.conditioning_keeps_coverage", "verification", 0.4),
    ],
)
def test_a_block_that_disagrees_is_noticed(
    repo_root: Path, tmp_path: Path, gate: str, name: str, factor: float
) -> None:
    blocks = _blocks_with(name, factor)
    if gate == "v2.conditioning_keeps_coverage":
        # the first transect as before, everything downstream far too early
        sound = paired_blocks()[name].arrival_s
        times = blocks[name].arrival_s.copy()
        times[:, 0] = sound[:, 0]
        blocks[name] = dataclasses.replace(blocks[name], arrival_s=times)
    _publish(tmp_path / "v2", library(640), blocks)
    assert gate in _broken(_judge(repo_root, tmp_path / "v2"))


@pytest.mark.parametrize(
    ("block", "field", "column", "factor", "gate"),
    [
        ("grid30", "grid", "arrival_s", 1.3, "v2.grid_resolves_arrival"),
        ("bed_alt", "bed", "arrival_s", 1.3, "v2.bed_resolves_arrival"),
        ("grid30", "grid", "peak_depth_m", 1.3, "v2.depth_is_resolved"),
        ("bed_alt", "bed", "peak_depth_m", 1.3, "v2.depth_is_resolved"),
    ],
)
def test_a_grid_or_a_bed_that_moves_the_answer_is_noticed(
    repo_root: Path, tmp_path: Path, block: str, field: str, column: str, factor: float, gate: str
) -> None:
    lib, blocks = library(640), _blocks_with(block, factor, column)
    paired = paired_sensitivity(lib.members, blocks[block], lib.manifest.transect_ids)
    lib = Library(lib.manifest.model_copy(update={field: paired}), lib.members)
    _publish(tmp_path / "v2", lib, blocks)
    result = _judge(repo_root, tmp_path / "v2")
    check = next(c for c in result.checks if c.name == gate)
    assert check.failed and "median 0.2" in check.details
    assert gate in result.unmet_criteria


@pytest.mark.parametrize("column", ["peak_depth_m", "first_2m_s", "deposit_bins_m", "runout_m"])
def test_a_solver_that_repeats_only_its_arrivals_is_noticed(
    repo_root: Path, tmp_path: Path, column: str
) -> None:
    """G-repeat asks for identical rows, not for four columns of them."""
    _publish(tmp_path / "v2", library(640), _blocks_with("repeat", 1.5, column))
    result = _judge(repo_root, tmp_path / "v2")
    check = next(c for c in result.checks if c.name == "v2.solver_repeats_itself")
    assert check.failed and column in check.details


def test_a_bed_that_changes_who_arrives_is_noticed(repo_root: Path, tmp_path: Path) -> None:
    """Four of 32 pairs, with the travel times of the others unchanged."""
    lib, blocks = library(640), paired_blocks()
    other = blocks["bed_alt"]
    here = np.flatnonzero(other.status[:, 2] == Status.arrived)[:4]
    status = other.status.copy()
    status[np.ix_(here, [2, 3])] = str(Status.stopped_short)
    gone = status != Status.arrived
    columns = ("arrival_s", "first_2cm_s", "first_2m_s", "peak_depth_m", "peak_discharge_m3s")
    blocks["bed_alt"] = dataclasses.replace(
        other,
        status=status,
        final_advance_m=np.where(np.isin(np.arange(32), here), 0.0, other.final_advance_m),
        end_status=np.where(np.isin(np.arange(32), here), "stopped", other.end_status),
        **{c: np.where(gone, np.nan, getattr(other, c)) for c in columns},
    )
    bed = paired_sensitivity(lib.members, blocks["bed_alt"], lib.manifest.transect_ids)
    assert bed["betrawati"].reach_disagreements == 4
    lib = Library(lib.manifest.model_copy(update={"bed": bed}), lib.members)
    _publish(tmp_path / "v2", lib, blocks)
    result = _judge(repo_root, tmp_path / "v2")
    assert "v2.bed_resolves_arrival" in result.unmet_criteria
    assert "v2.grid_resolves_arrival" not in result.unmet_criteria


def _never_reaching(members: MemberTable, column: int) -> MemberTable:
    """The same members, with every arrival at one transect taken away."""
    there = members.status[:, column] == Status.arrived
    status = members.status.copy()
    status[there, column] = np.where(
        members.final_advance_m[there] >= 60.0, str(Status.censored), str(Status.stopped_short)
    )
    times = members.arrival_s.copy()
    times[there, column] = np.nan
    return dataclasses.replace(members, status=status, arrival_s=times)


def test_fresh_arrivals_where_no_library_member_arrives_are_a_disagreement(
    repo_root: Path, tmp_path: Path
) -> None:
    """Without a bound there is nothing to miss, and the transect used to drop out of the gate."""
    lib, blocks = library(640), paired_blocks()
    few = {n: b if n == "verification" else _never_reaching(b, 3) for n, b in blocks.items()}
    fresh = int((blocks["verification"].status[:, 3] == Status.arrived).sum())
    _publish(tmp_path / "v2", Library(lib.manifest, _never_reaching(lib.members, 3)), few)
    result = _judge(repo_root, tmp_path / "v2")
    check = next(c for c in result.checks if c.name == "v2.fresh_members_agree")
    assert check.failed and f"galchhi: arrived {fresh}, region" in check.details
    assert "v2.report_is_what_the_tables_say" not in _broken(result)
    page = (tmp_path / "v2" / "calibration.md").read_text(encoding="utf-8")
    assert "Transects that no library member reaches" in page


def test_a_twin_that_no_member_stands_for_is_a_miss_on_each_side() -> None:
    twin = {
        "transect": "galchhi",
        "twins": 20,
        "below_low": 1,
        "above_high": 1,
        "miss_region": [0, 5],
        "no_member_arrives": 4,
    }
    assert not runout_v2.twin_failures([twin])
    [failure] = runout_v2.twin_failures([{**twin, "no_member_arrives": 5}])
    assert "(6, 6) of 25" in failure


# -- what a forecast says of how its library was checked -----------------------------------------


def test_a_forecast_says_whether_fresh_members_were_compared(copy: Path, alone: Path) -> None:
    def said(directory: Path) -> str:
        return " ".join(
            calibration_v2.reference_forecast(EnsembleForecaster.load(directory)).assumptions
        )

    assert verification.NOT_VERIFIED in said(alone)
    assert "fresh members" not in said(copy)
    (copy / "calibration.json").unlink()
    assert verification.REPORT_MISSING in said(copy)


def test_a_report_about_another_library_does_not_vouch_for_this_one(copy: Path) -> None:
    path = copy / "calibration.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    for key in ("library_sha256", "verification_sha256"):
        path.write_text(json.dumps({**report, key: "0" * 64}), encoding="utf-8")
        with pytest.raises(LibraryError, match="about other tables"):
            EnsembleForecaster.load(copy)
    path.write_text(json.dumps({**report, "rows": report["rows"][3:]}), encoding="utf-8")
    with pytest.raises(LibraryError, match="does not cover every transect"):
        EnsembleForecaster.load(copy)
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(LibraryError, match="cannot be read"):
        EnsembleForecaster.load(copy)


def test_the_forecaster_and_the_gates_judge_a_report_alike(copy: Path) -> None:
    """Two pieces of code. Each count that a gate judges, pushed out of its region in turn."""
    report = json.loads((copy / "calibration.json").read_text(encoding="utf-8"))
    report["unreached"] = [{"transect": "beyond", "arrived": 0, "arrived_region": [0, 2]}]

    def alike() -> bool:
        gates = [*runout_v2.fresh_failures(report), *runout_v2.twin_failures(report["twins"])]
        assert bool(gates) == bool(verification.fresh_disagreements(report))
        coverage = runout_v2.coverage_failures(report["rows"])
        assert len(coverage) == len(verification.uncovered(report))
        return not gates and not coverage

    assert alike()
    row, twin = report["rows"][0], report["twins"][0]
    places = [
        (row["verification"], "arrived"),
        (row["verification"], "below_low"),
        (row["verification"], "above_high"),
        (row["folds"], "below_low"),
        (row["folds"], "above_high"),
        (report["unreached"][0], "arrived"),
        (twin, "no_member_arrives"),
        (twin, "below_low"),
        (twin, "above_high"),
    ]
    for node, key in places:
        before = node[key]
        node[key] = 10_000
        assert not alike(), key
        node[key] = before
    assert alike()


# -- the second verification block ---------------------------------------------------------------


def _second_block() -> MemberTable:
    return table(SECOND_VERIFICATION_SEED, list(range(128)))


def test_a_second_block_without_a_failure_of_the_first_is_an_error(
    repo_root: Path, tmp_path: Path
) -> None:
    blocks = {**paired_blocks(), "verification2": _second_block()}
    _publish(tmp_path / "v2", library(640), blocks)
    assert not runout_v2.first_verification_failures(tmp_path / "v2")
    assert "v2.second_block_had_a_reason" in _broken(_judge(repo_root, tmp_path / "v2"))


def test_after_a_failure_the_second_block_decides_and_the_first_is_still_reported(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blocks = {**_blocks_with("verification", 0.4), "verification2": _second_block()}
    _publish(tmp_path / "v2", library(640), blocks)
    assert "G-ver" in runout_v2.first_verification_failures(tmp_path / "v2")
    result = _judge(repo_root, tmp_path / "v2")
    assert not _broken(result) - {"v2.members_are_the_design"}, _broken(result)
    check = next(c for c in result.checks if c.name == "v2.fresh_members_agree")
    assert check.ok and "First block: rasuwagadhi-gyirong: below_low" in check.details
    said = " ".join(EnsembleForecaster.load(tmp_path / "v2").unchecked)
    assert "first block of fresh members disagrees with it at rasuwagadhi-gyirong" in said

    blocks["verification2"] = dataclasses.replace(
        blocks["verification2"], arrival_s=blocks["verification2"].arrival_s * 0.4
    )
    _publish(tmp_path / "again", library(640), blocks)
    broken = _broken(_judge(repo_root, tmp_path / "again"))
    assert "v2.fresh_members_agree" in broken
    assert not broken & {"v2.library_loads", "v2.refuses_a_library_that_failed_twice"}

    # amendment 2: the library is then not used
    with pytest.raises(VerificationFailedError, match="second block of fresh members"):
        EnsembleForecaster.load(tmp_path / "again")
    looked_at = EnsembleForecaster.load(tmp_path / "again", allow_superseded=True)
    said = calibration_v2.reference_forecast(looked_at).assumptions
    assert any(a.startswith("NOT TO BE USED") for a in said)
    monkeypatch.setattr(ensemble_forecast, "not_to_be_used", lambda report: [])
    broken = _broken(_judge(repo_root, tmp_path / "again"))
    assert "v2.refuses_a_library_that_failed_twice" in broken
    (tmp_path / "again" / "calibration.json").unlink()
    with pytest.raises(VerificationFailedError, match="is missing"):
        EnsembleForecaster.load(tmp_path / "again")


def test_every_number_of_the_second_block_is_checked_too(tmp_path: Path) -> None:
    blocks = {**_blocks_with("verification", 0.4), "verification2": _second_block()}
    _publish(tmp_path, library(640), blocks)
    report = json.loads((tmp_path / "calibration.json").read_text(encoding="utf-8"))
    manifest = Library.load(tmp_path).manifest
    ids = manifest.transect_ids
    tables = {n: runout_v2._read(tmp_path / e.file, ids) for n, e in manifest.blocks.items()}
    found = runout_v2.recompute(manifest, tables)
    assert not runout_v2.report_problems(tables["library"], ids, found, report)
    for key in ("miss_limit", "low_s", "cut_off"):
        report["second"]["rows"][0][key] += 0.001
        assert runout_v2.report_problems(tables["library"], ids, found, report), key
        report["second"]["rows"][0][key] -= 0.001
    report["second"] = None
    assert runout_v2.report_problems(tables["library"], ids, found, report)


# -- G-mutate: the forecast itself ---------------------------------------------------------------


def _shift_rank(known: int, failed: int = 0) -> int:
    return (known + failed + 1) // 20 + 1


def test_an_off_by_one_in_the_rank_is_noticed(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(orderstats, "tail_rank", _shift_rank)
    _publish(tmp_path / "v2", library(640), paired_blocks())
    broken = _broken(_judge(repo_root, tmp_path / "v2"))
    assert {"v2.bounds_are_order_statistics", "v2.report_is_what_the_tables_say"} <= broken


def _published_with(copy: Path, **changes: Any) -> Any:
    """What `predict` would have to publish for one bound to be wrong."""
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    first = forecast.transect_arrivals[0]
    window = first.arrival_time_min.model_copy(update=changes)
    arrivals = [
        first.model_copy(update={"arrival_time_min": window}),
        *forecast.transect_arrivals[1:],
    ]
    return forecast.model_copy(update={"transect_arrivals": arrivals})


def test_a_zero_lower_bound_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M4-1. v0 published 0 minutes at Rasuwagadhi and every gate passed."""
    dead = _published_with(copy, low=0.0)
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: dead)
    broken = _broken(_judge(repo_root, copy))
    assert {"v2.bounds_are_order_statistics", "v2.bounds_are_possible"} <= broken


def test_a_bound_faster_than_the_cap_is_noticed_even_if_a_member_was(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick = _published_with(copy, low=16_875.0 / 120.0 / 60.0 * 0.999)
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: quick)
    assert "v2.bounds_are_possible" in _broken(_judge(repo_root, copy))


def test_a_closed_upper_bound_over_a_cut_off_transect_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    last = forecast.transect_arrivals[-1]
    assert last.arrival_time_min.high * 60 == HORIZON_S
    notes = last.arrival_time_min.notes or ""
    assert runout_v2.OPEN_END in notes
    # A regime whose own bound is open says "at least" too. That does not open the published one.
    kept = re.sub(r"(: [\d.]+ to )", r"\1at least ", notes.replace(runout_v2.OPEN_END, ""))
    assert "at least" in kept
    window = last.arrival_time_min.model_copy(update={"notes": kept})
    arrivals = [
        *forecast.transect_arrivals[:-1],
        last.model_copy(update={"arrival_time_min": window}),
    ]
    silent = forecast.model_copy(update={"transect_arrivals": arrivals})
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: silent)
    assert "v2.bounds_are_order_statistics" in _broken(_judge(repo_root, copy))


def test_a_depth_that_is_not_widened_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(EnsembleForecaster, "_depth_allowance", lambda self, tid: (0.0, 0.0))
    assert "v2.depth_bounds_are_order_statistics" in _broken(_judge(repo_root, copy))


@pytest.mark.parametrize("changes", [{"low": 8.0}, {"high": 99.0}, {"best": 50.0}])
def test_a_runout_that_is_not_the_members_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch, changes: dict[str, float]
) -> None:
    """The published one is 8.625 to 100 km, and has no centre: the median front still moved."""
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    assert forecast.runout_km is not None
    wrong = forecast.model_copy(update={"runout_km": forecast.runout_km.model_copy(update=changes)})
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: wrong)
    assert "v2.runout_bounds_are_order_statistics" in _broken(_judge(repo_root, copy))


@pytest.mark.parametrize("failed", [(), (3,), tuple(range(12))])
def test_the_runout_worked_out_again_is_the_published_one_where_fronts_stop(
    tmp_path: Path, failed: tuple[int, ...]
) -> None:
    """Most fronts have stopped here, so there is a centre. With 12 failures no bound is left."""

    def short(p: dict[str, Any]) -> tuple[Any, Any]:
        return np.full(len(p["mu"]), 20.0), 2.0e4 * p["release_volume_m3"] / 4.0e7

    lib = library(100, short, failed=failed).save(tmp_path)
    published = calibration_v2.reference_forecast(EnsembleForecaster(lib)).runout_km
    assert published is not None and published.best is not None
    again = runout_v2._runout_km(
        runout_v2._read(tmp_path / "library.parquet", lib.manifest.transect_ids),
        lib.manifest.corridor_length_m,
    )
    assert again == pytest.approx([published.low, published.best, published.high])
    assert (again[0] == 0.0) is (len(failed) == 12)


def test_a_higher_tier_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    bold = forecast.model_copy(update={"confidence_tier": ConfidenceTier.low})
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: bold)
    assert "v2.forecast_says_what_it_is" in _broken(_judge(repo_root, copy))


@pytest.mark.parametrize(
    "missing",
    ["No model-error term.", "NOT r.avaflow", "Horizon:", "Prior", "Unqualified:", "Bed: sha256"],
)
def test_a_forecast_that_leaves_something_unsaid_is_noticed(
    repo_root: Path, copy: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    forecast = calibration_v2.reference_forecast(EnsembleForecaster.load(copy))
    kept = [a for a in forecast.assumptions if missing not in a]
    assert len(kept) < len(forecast.assumptions)
    silent = forecast.model_copy(update={"assumptions": kept})
    monkeypatch.setattr(runout_v2, "reference_forecast", lambda forecaster: silent)
    assert "v2.forecast_says_what_it_is" in _broken(_judge(repo_root, copy))


def test_a_library_that_the_launch_record_does_not_name_is_noticed(
    repo_root: Path, published: Path
) -> None:
    broken = _broken(_judge(repo_root, published, provenance=Provenance.derived))
    assert "v2.library_is_the_recorded_one" in broken


def test_the_forecaster_and_the_gates_use_the_same_limits() -> None:
    """The gates work every number out again. The limits they are held to must be the same ones."""
    assert (
        ensemble_forecast.PAIRED_MEDIAN_MAX,
        ensemble_forecast.PAIRED_P90_MAX,
        ensemble_forecast.PAIRED_REACH_DISAGREEMENTS_MAX,
        ensemble_forecast.DEPTH_MEDIAN_MAX,
        ensemble_forecast.DEPTH_P90_MAX,
        ensemble_forecast.CUT_OFF_MAX,
    ) == (
        runout_v2.PAIRED_MEDIAN_MAX,
        runout_v2.PAIRED_P90_MAX,
        runout_v2.PAIRED_DISAGREE_MAX,
        runout_v2.DEPTH_MEDIAN_MAX,
        runout_v2.DEPTH_P90_MAX,
        runout_v2.CUT_OFF_MAX,
    )
    assert runout_v2.MISS_RATE == FOLD_MISSES_ACCEPTED
    assert runout_v2.COVERAGE == verification.COVERAGE_ACCEPTED
    assert runout_v2.MIN_ARRIVED == ENOUGH_ARRIVED


# -- before launch -------------------------------------------------------------------------------


@pytest.fixture
def repo(repo_root: Path, tmp_path: Path) -> Path:
    before_launch(repo_root, tmp_path)
    shutil.copytree(repo_root / "reports/runout", tmp_path / "reports/runout")
    (tmp_path / MAP).mkdir(parents=True)
    for name in MAP_FILES:
        shutil.copy(repo_root / MAP / name, tmp_path / MAP / name)
    return tmp_path


def test_filling_in_the_launch_record_is_the_only_edit_allowed(repo: Path) -> None:
    path = repo / DESIGN_V2_DIR / "PREREGISTRATION.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("| `SOLVER_VERSION` | `__________` |", "| `SOLVER_VERSION` | `0.4.0` |"),
        encoding="utf-8",
    )
    assert not _broken(_judge(repo, repo / DESIGN_V2_DIR))
    path.write_text(text.replace("in [0.02, 0.08]", "in [0.00, 0.08]"), encoding="utf-8")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.preregistration_unchanged"}


def test_without_git_the_suite_says_what_it_could_not_check(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(repo / "nothing-here"))
    result = _judge(repo, repo / DESIGN_V2_DIR)
    check = next(c for c in result.checks if c.name == "v2.preregistration_history")
    assert not check.ok and not check.failed and "git is missing" in check.details


def test_rewritten_evidence_is_noticed(repo: Path) -> None:
    path = repo / "reports/runout/surrogate.pt"
    path.write_bytes(path.read_bytes() + b"\0")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.v020_evidence_unchanged"}


def test_a_map_that_the_code_does_not_name_is_noticed(repo: Path) -> None:
    path = repo / MAP / "corridor.geojson"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.map_is_the_named_one"}
    path.unlink()
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.map_is_the_named_one"}


def test_a_design_edited_by_hand_is_noticed(repo: Path) -> None:
    path = repo / DESIGN_V2_DIR / "design.json"
    path.write_text(path.read_text(encoding="utf-8").replace("0.3", "0.2"), encoding="utf-8")
    assert _broken(_judge(repo, repo / DESIGN_V2_DIR)) == {"v2.design_matches_code"}


def test_the_bed_constant_is_checked_wherever_the_elevation_model_is(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SYNTHETIC terrain in place of the real corridor, which is not committed."""
    from tests.unit.models.test_runout_pipeline import _ramp_terrain

    from serac.models.runout.bed_check import fingerprint

    slope = _ramp_terrain(tmp_path)
    monkeypatch.setattr(runout_v2, "tree_bed", lambda repo, resolution: slope)
    assert "v2.bed_is_the_named_one" in _broken(_judge(repo_root, tmp_path / "none"))
    monkeypatch.setattr(runout_v2, "BED_SHA256", fingerprint(slope))
    assert not _broken(_judge(repo_root, tmp_path / "none"))

    def nothing(repo: Path, resolution: float) -> None:
        raise FileNotFoundError("no elevation model")

    monkeypatch.setattr(runout_v2, "tree_bed", nothing)
    result = _judge(repo_root, tmp_path / "none")
    check = next(c for c in result.checks if c.name == "v2.bed_is_the_named_one")
    assert not check.ok and not check.failed and "was not checked" in check.details


def test_a_second_block_cannot_be_dropped_while_the_first_is_there(
    repo_root: Path, copy: Path
) -> None:
    """A library that failed twice was usable again once one member of the block was gone."""
    shutil.copy(copy / "verification.parquet", copy / "verification2.parquet")
    assert "v2.no_table_outside_the_manifest" in _broken(_judge(repo_root, copy))
