"""`make validate-runout`: the gates that decide whether M4 may be promoted.

Checks, in the order they matter:

1. **Frozen hashes.** The ensemble design hash is recomputed from the frozen design, including
   the solver version frozen in it, and compared. If it has moved, the ensemble on disk was not
   produced by the design that is documented, and everything downstream is void. Separately, that
   solver version is compared with the one in the tree. A solver replaced on purpose is reported as
   an **unmet criterion** until a new ensemble exists, and its results must say SUPERSEDED.
2. **No calibration language.** A forbidden-vocabulary grep over `reports/runout/*.md`. The
   Langtang comparison must never be written up as calibration, tuning or fitting. Three pages on
   measured flows may use the words of `ALLOWED_VOCABULARY`, by the owner's answer to Q25.
3. **The disclaimer.** `NOT r.avaflow` must appear in the model card, in every runout report,
   and in the `assumptions[]` of an emitted `CascadeForecast`.
4. **Splits disjoint by `run_id`**, read from the metrics document rather than trusted.
5. **Ensemble size recorded**, with the valid count and the flagged-but-retained count.
6. **The surrogate gates**: IoU >= 0.70 at 1 m, arrival MAE <= 90 s per transect, p95 latency
   <= 2 s, 5-95% coverage in [0.85, 0.95], and each side of an interval missed 2 to 8% of the
   time. Judged from the recorded numbers: a `gate_pass` flag beside one is only checked for
   agreement. The solver the surrogate learned from must be the one in the tree.
7. **The Langtang comparison compares only against the event record.** Every comparison target
   in `langtang_sanity.json` is re-derived from `data/events/langtang-lhende-2026.json` and must
   match it in bounds and in `source_refs`, and no transect the record leaves `null` may carry
   one. The write-up is then re-rendered from that payload and must equal the committed file, so
   the prose cannot describe a figure the record does not hold. The solver version and the design
   hash it states must be those of the frozen design and of the members in the index.
8. **The v2 gates** (`serac.validation.runout_v2`, ADR-0019).

A gate that fails is an unmet criterion, a broken or contradictory record is an `error`, and the
suite fails on either. A gate whose *inputs* do not exist yet is a `warning`, so that a fresh clone
with no ensemble reports honestly rather than passing silently.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeGuard

from serac.models.runout.assumptions import forecast_assumptions
from serac.models.runout.design_v2 import DESIGN_V2_DIR
from serac.models.runout.driver import (
    INDEX_FILENAME,
    ensemble_solver_version,
    iter_index,
)
from serac.models.runout.ensemble import (
    DESIGN_FILENAME,
    FROZEN_FILENAME,
    design_from_payload,
    read_frozen_design,
)
from serac.models.runout.errors import SolverVersionMismatchError
from serac.models.runout.langtang import (
    FORBIDDEN_VOCABULARY,
    SANITY_FILENAME,
    SANITY_JSON,
    renders_from,
)
from serac.models.runout.observed import record_path, verify_targets_against_record
from serac.models.runout.params import (
    SOLVER_VERSION,
    SUPERSEDED_SOLVER_VERSIONS,
)
from serac.models.runout.summary import SUMMARY_FILENAME
from serac.models.runout.surrogate import DEPTH_THRESHOLD_M
from serac.models.runout.training import (
    ARRIVAL_MAE_GATE_S,
    COVERAGE_TARGET,
    IOU_GATE,
    LATENCY_GATE_S,
    METRICS_FILENAME,
)
from serac.validation import runout_v2
from serac.validation.result import Suite, SuiteResult

SUITE_NAME = "runout"
MODEL_CARD = Path("reports") / "MODEL_CARD_runout.md"
RUNOUT_REPORTS = Path("reports") / "runout"
DISCLAIMER_MARKER = "NOT r.avaflow"
MIN_VALID_MEMBERS = 200
MISS_TARGET = runout_v2.MISS_RATE
"""How often a 5 % bound may be missed, on one side. The same for both generations of forecast."""

SUPERSEDABLE_REPORTS = (SANITY_FILENAME, "SUMMARY.md", "CASCADE_V0.md")
"""Reports that state results. `ENSEMBLE_FROZEN.md` is not here: it is a design record, says "do
not edit", and holds no result to supersede (ADR-0024)."""

_MEASURED_FLOWS_WORDS = ("calibrat", "calibration", "tuned", "fitted")
ALLOWED_VOCABULARY: dict[str, tuple[str, ...]] = {
    "MEASURED_FLOWS.md": _MEASURED_FLOWS_WORDS,
    "MEASURED_FLOWS_PLAN.md": _MEASURED_FLOWS_WORDS,
    "MEASURED_FLOWS_TABLES.md": _MEASURED_FLOWS_WORDS,
}
"""Words of `FORBIDDEN_VOCABULARY` that a page may use because the owner allowed it (Q25 of
`docs/OWNER_DECISIONS.md`, 1 January 2027: these three pages only). Nobody measured the friction
of the debris flows in the USGS flume, so it was fitted to one of them, and the pages say so.
Nothing was fitted to Langtang. **Only the owner may add a page or a word.**"""


def _load(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return loaded


def _check_version(suite: Suite, name: str, recorded: str | None, what: str = "ensemble") -> None:
    """Was the ensemble, or the surrogate, on disk produced by the solver in the tree?

    No is always a failure. It is an *unmet criterion* when the solver was replaced on purpose and
    `SUPERSEDED_SOLVER_VERSIONS` says why: nothing is broken, and there is no current ensemble. Any
    other mismatch, including a version that was never recorded, is an error.
    """
    if recorded == SOLVER_VERSION:
        suite.check(name, True, f"{what} and solver are both v{SOLVER_VERSION}")
    elif recorded in SUPERSEDED_SOLVER_VERSIONS:
        suite.criterion(
            name,
            False,
            f"no {what} exists for the current solver v{SOLVER_VERSION}. The one on disk is "
            f"v{recorded}, superseded: {SUPERSEDED_SOLVER_VERSIONS[recorded]} Unmet until a new "
            "ensemble is run; the gates below score the superseded one.",
        )
    else:
        suite.check(
            name, False, f"{what} built with {recorded!r}, current solver {SOLVER_VERSION!r}"
        )


def _check_superseded_labels(suite: Suite, frozen: str, reports: Path, card: Path) -> None:
    """Results from an older solver may stay in the tree only while they say what they are."""
    unlabelled = [
        path.name
        for path in (*sorted(reports.glob("*.md")), card)
        if path.exists() and f"v{frozen}" not in path.read_text(encoding="utf-8")
    ]
    for path in (*(reports / name for name in SUPERSEDABLE_REPORTS), card):
        if path.exists() and "SUPERSEDED" not in path.read_text(encoding="utf-8"):
            unlabelled.append(f"{path.name} (no SUPERSEDED notice)")
    suite.check(
        "superseded_results_are_labelled",
        not unlabelled,
        f"every runout report and the model card name v{frozen}, and those with results say "
        "SUPERSEDED"
        if not unlabelled
        else f"v{frozen} results not labelled in: {', '.join(unlabelled)}",
    )


def _check_forecast_assumptions(suite: Suite, metrics: dict[str, Any] | None) -> None:
    """Read what a forecast from the recorded surrogate would state, from the code that states it.

    The solver version comes from the metrics, not the checkpoint: opening that runs torch, which
    deadlocks here (`serac.models.runout.assumptions`). A unit test covers the checkpoint itself.
    """
    name = "forecast_assumptions_disclaim_ravaflow"
    version = str(((metrics or {}).get("solver") or {}).get("version") or "")
    if not version:
        suite.warn(name, False, f"{METRICS_FILENAME} names no solver version; nothing to inspect")
        return
    stated = forecast_assumptions(solver_version=version, surrogate="surrogate", design_hash="")
    problems = []
    if not any(DISCLAIMER_MARKER in text and f"v{version}" in text for text in stated):
        problems.append(f"no {DISCLAIMER_MARKER!r} naming solver v{version}")
    if version != SOLVER_VERSION and not any("SUPERSEDED" in text for text in stated):
        problems.append(f"v{version} is not the current solver and nothing says SUPERSEDED")
    suite.check(
        name,
        not problems,
        f"forecasts disclaim r.avaflow and name solver v{version}, which the surrogate learned from"
        if not problems
        else "; ".join(problems),
    )


def _comparison_ensemble_problems(payload: dict[str, Any], reports: Path) -> list[str]:
    """Where the Langtang comparison describes another ensemble than the one on disk.

    `renders_from` accepts a notice that names any solver this repository has had as the current
    one, so the write-up alone cannot show that the version it states is the members' own.
    """
    design = design_from_payload(read_frozen_design(reports))
    stated = {
        "frozen_solver_version": payload.get("frozen_solver_version"),
        "solver.version": (payload.get("solver") or {}).get("version"),
    }
    problems = [
        f"{field} is {version!r}, the frozen design is for {design.solver_version!r}"
        for field, version in stated.items()
        if version != design.solver_version
    ]
    if payload.get("frozen_design_hash") != design.design_hash:
        problems.append(
            f"frozen_design_hash is {payload.get('frozen_design_hash')!r}, the frozen design "
            f"hashes to {design.design_hash!r}"
        )
    index = reports / INDEX_FILENAME
    members = [row for row in iter_index(index) if row.get("valid")] if index.exists() else []
    if members:
        try:
            ran = ensemble_solver_version(members)
        except SolverVersionMismatchError as exc:
            problems.append(str(exc))
        else:
            if ran != design.solver_version:
                problems.append(f"the members were run with solver v{ran}")
    return problems


def _is_number(value: Any) -> TypeGuard[float]:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _gate(
    suite: Suite,
    name: str,
    value: Any,
    stored_flag: Any,
    ok: Callable[[float], bool],
    details: str,
    *,
    lacking: str | None = None,
) -> None:
    """Judge the recorded number itself. The flag stored beside it is only checked for agreement.

    The flags were written when the surrogate was trained. A gate that reads them passes whatever
    the number next to them says. `lacking` says what evidence for the number is missing, if any:
    a figure with nothing behind it has not met a gate.
    """
    if lacking is not None:
        suite.check(name, False, f"{details}; {lacking}")
        return
    if not _is_number(value):
        suite.check(name, False, f"{details}; no number is recorded")
        return
    passed = ok(float(value))
    if stored_flag is not None and bool(stored_flag) != passed:
        suite.check(name, False, f"{details}; the file says pass={stored_flag}, which is not so")
        return
    suite.check(name, passed, details)


def _covered(value: float) -> bool:
    return COVERAGE_TARGET[0] <= value <= COVERAGE_TARGET[1]


def _inundation_lacks(inundation: dict[str, Any]) -> str | None:
    """What is missing behind the median IoU, or None."""
    if inundation.get("threshold_m") != DEPTH_THRESHOLD_M:
        return f"the gate is for depths above {DEPTH_THRESHOLD_M:g} m"
    if not _is_count(inundation.get("members_scored")):
        return "it does not say that any test member was scored"
    return None


def _arrival_lacks(transects: Any, worst: Any) -> str | None:
    """What is missing behind the worst arrival error, or None.

    The test members do not reach every transect, and one nobody reached has no error to report.
    One that was reached and has none is missing evidence.
    """
    if not isinstance(transects, dict) or not transects:
        return "no transect is reported"
    errors: list[float] = []
    for name, block in transects.items():
        reached, error = block.get("reached_members"), block.get("arrival_mae_s")
        if reached == 0 and error is None:
            continue
        if not _is_count(reached) or not _is_number(error) or error < 0:
            return f"{name} records {reached!r} members reached and an error of {error!r}"
        errors.append(float(error))
    if not errors:
        return "no test member reached any transect"
    if not _is_number(worst) or not math.isclose(max(errors), worst, abs_tol=1e-6):
        return f"the largest error among the transects is {max(errors):g} s"
    return None


def _check_surrogate(suite: Suite, metrics: dict[str, Any]) -> None:
    """Judge the surrogate's numbers. A stored `gate_pass` can fail a gate and never pass one."""
    recorded = (metrics.get("solver") or {}).get("version")
    _check_version(suite, "surrogate_solver_version_matches", recorded, "surrogate")

    inundation = metrics.get("inundation") or {}
    iou = inundation.get("median_iou")
    _gate(
        suite,
        "inundation_iou_gate",
        iou,
        inundation.get("gate_pass"),
        lambda v: IOU_GATE <= v <= 1.0,
        f"median IoU at {inundation.get('threshold_m')} m = {iou} over "
        f"{inundation.get('members_scored')} test members (gate >= {IOU_GATE})",
        lacking=_inundation_lacks(inundation),
    )
    worst = metrics.get("arrival_mae_worst_s")
    _gate(
        suite,
        "arrival_time_mae_gate",
        worst,
        metrics.get("arrival_gate_pass"),
        lambda v: 0.0 <= v <= ARRIVAL_MAE_GATE_S,
        f"worst per-transect arrival MAE = {worst} s (gate <= {ARRIVAL_MAE_GATE_S} s)",
        lacking=_arrival_lacks(metrics.get("transects"), worst),
    )
    latency = metrics.get("latency") or {}
    _gate(
        suite,
        "inference_latency_gate",
        latency.get("p95_s"),
        latency.get("gate_pass"),
        lambda v: 0.0 < v <= LATENCY_GATE_S,
        f"p95 = {latency.get('p95_s')} s on {latency.get('device')} (gate <= {LATENCY_GATE_S} s)",
    )
    coverage = metrics.get("coverage") or {}
    _gate(
        suite,
        "depth_interval_coverage",
        coverage.get("max_depth_5_95"),
        coverage.get("depth_gate_pass"),
        _covered,
        f"5-95% depth coverage = {coverage.get('max_depth_5_95')} "
        f"(target {COVERAGE_TARGET[0]}-{COVERAGE_TARGET[1]})",
        lacking=(
            None
            if _is_count(coverage.get("wet_bins_scored"))
            else "it does not say that any wet bin was scored"
        ),
    )
    arrival = coverage.get("arrival_5_95")
    suite.criterion(
        "arrival_interval_coverage",
        _is_number(arrival) and _covered(float(arrival)),
        f"5-95% arrival coverage = {arrival} (target {COVERAGE_TARGET[0]}-{COVERAGE_TARGET[1]})",
    )
    low, high = MISS_TARGET
    outside = []
    for name in ("max_depth_miss_rates", "arrival_miss_rates"):
        rates = coverage.get(name) or {}
        for side in ("below_low", "above_high"):
            rate = rates.get(side)
            if not _is_number(rate):
                outside.append(f"{name}.{side} not recorded")
            elif not low <= rate <= high:
                outside.append(f"{name}.{side} = {rate}")
    suite.criterion(
        "each_side_of_the_intervals_is_missed_as_stated",
        not outside,
        f"a 5 % bound is missed {low:.0%} to {high:.0%} of the time, on each side separately; a "
        "bound that is never missed says nothing. "
        + ("All four are." if not outside else f"Outside: {'; '.join(outside)}"),
    )


def run_suite(repo: Path = Path("."), reports_dir: Path | None = None) -> SuiteResult:
    """Run every runout gate and return the result."""
    suite = Suite(SUITE_NAME, repo)
    reports = reports_dir or (repo / RUNOUT_REPORTS)

    # -- 1. frozen design ---------------------------------------------------------------------
    frozen_md = reports / FROZEN_FILENAME
    design_json = reports / DESIGN_FILENAME
    if not (frozen_md.exists() and design_json.exists()):
        suite.warn(
            "ensemble_frozen_present",
            False,
            f"{frozen_md} / {design_json} missing; the ensemble has not been frozen",
        )
    else:
        payload = read_frozen_design(reports)
        design = design_from_payload(payload)
        recorded = str(payload.get("design_hash_recorded", ""))
        text = frozen_md.read_text(encoding="utf-8")
        found = design.design_hash in text
        suite.check(
            "frozen_design_hash_matches",
            found,
            f"recomputed {design.design_hash}; "
            f"{'found' if found else 'NOT found'} in {FROZEN_FILENAME}",
        )
        frozen_version = str(payload.get("solver_version"))
        _check_version(suite, "frozen_solver_version_matches", frozen_version)
        if frozen_version != SOLVER_VERSION:
            _check_superseded_labels(suite, frozen_version, reports, repo / MODEL_CARD)
        suite.info(
            "frozen_members", f"{payload.get('n_members')} members, seed {payload.get('seed')}"
        )
        if recorded:
            suite.check("frozen_hash_selfconsistent", recorded == design.design_hash, recorded)

    # -- 2. no calibration language -----------------------------------------------------------
    offenders: list[str] = []
    permitted: list[str] = []
    scanned = 0
    card_path = repo / MODEL_CARD
    scan_paths = sorted(reports.glob("*.md"))
    if card_path.exists():
        scan_paths.append(card_path)
    for path in scan_paths:
        scanned += 1
        lowered = path.read_text(encoding="utf-8").lower()
        allowed = ALLOWED_VOCABULARY.get(path.name, ()) if path.parent == reports else ()
        for word in FORBIDDEN_VOCABULARY:
            if word in lowered and word in allowed:
                permitted.append(f"{path.name}: {word!r}")
            elif word in lowered:
                # a sentence that *denies* calibrating is the point of the report, so the grep
                # is on the word, and any occurrence must be justified by a reviewer, not by
                # this suite guessing intent
                offenders.append(f"{path.name}: {word!r}")
    suite.check(
        "no_calibration_language",
        not offenders,
        f"scanned {scanned} file(s) including the model card; "
        + ("clean" if not offenders else f"forbidden vocabulary: {'; '.join(offenders)}")
        + (f"; allowed by the owner (Q25): {'; '.join(permitted)}" if permitted else ""),
    )

    # -- 3. the disclaimer ---------------------------------------------------------------------
    card = repo / MODEL_CARD
    suite.check(
        "model_card_present",
        card.exists(),
        str(MODEL_CARD),
    )
    if card.exists():
        card_text = card.read_text(encoding="utf-8")
        suite.check(
            "model_card_disclaims_ravaflow",
            DISCLAIMER_MARKER in card_text,
            f"{MODEL_CARD} must contain {DISCLAIMER_MARKER!r}",
        )
        # The card credited v0.1.0 through the bump to v0.2.0 and this gate passed anyway,
        # because it only ever grepped for the disclaimer. A model card that names the wrong
        # solver is describing a different model.
        stale = sorted(
            {
                version
                for version in re.findall(
                    r"serac-swe-voellmy[^\n]{0,40}?v(\d+\.\d+\.\d+)", card_text
                )
                if version != SOLVER_VERSION
            }
        )
        suite.check(
            "model_card_names_the_current_solver_version",
            SOLVER_VERSION in card_text and not stale,
            f"card must name v{SOLVER_VERSION}"
            + (f" and no other; found stale {stale}" if stale else "; no stale versions found"),
        )
    missing_disclaimer = [
        p.name
        for p in sorted(reports.glob("*.md"))
        if DISCLAIMER_MARKER not in p.read_text(encoding="utf-8")
    ]
    suite.check(
        "reports_disclaim_ravaflow",
        not missing_disclaimer,
        "every reports/runout/*.md carries the disclaimer"
        if not missing_disclaimer
        else f"missing in: {', '.join(missing_disclaimer)}",
    )
    _check_forecast_assumptions(suite, _load(reports / METRICS_FILENAME))

    # -- 4/5. ensemble --------------------------------------------------------------------------
    summary = _load(reports / SUMMARY_FILENAME)
    if summary is None:
        suite.warn("ensemble_summary_present", False, f"{reports / SUMMARY_FILENAME} missing")
    else:
        n_valid = int(summary.get("n_valid", 0))
        suite.check(
            "ensemble_size_recorded",
            "n_valid" in summary and "n_members_recorded" in summary,
            f"{n_valid} valid of {summary.get('n_members_recorded')} recorded, "
            f"{summary.get('n_flagged_but_retained')} flagged but retained",
        )
        suite.check(
            "ensemble_has_enough_valid_members",
            n_valid >= MIN_VALID_MEMBERS,
            f"{n_valid} valid members against a floor of {MIN_VALID_MEMBERS}",
        )
        suite.check(
            "ensemble_within_size_cap",
            bool(summary.get("bytes_within_cap", False)),
            f"{summary.get('bytes_on_disk')} B against a cap of {summary.get('bytes_cap')} B",
        )
        # A *missing* version used to satisfy this check, so an ensemble summary that had
        # simply never recorded one passed the version gate.
        recorded_version = summary.get("frozen_solver_version")
        _check_version(suite, "ensemble_solver_version_matches", recorded_version)
    index_path = reports / INDEX_FILENAME
    suite.warn("ensemble_index_present", index_path.exists(), str(index_path))

    # -- 6. surrogate gates ----------------------------------------------------------------------
    metrics = _load(reports / METRICS_FILENAME)
    if metrics is None:
        suite.warn("surrogate_metrics_present", False, f"{reports / METRICS_FILENAME} missing")
    else:
        split = metrics.get("split", {})
        sets = [set(split.get(k, [])) for k in ("train", "val", "test")]
        total = sum(len(s) for s in sets)
        disjoint = len(set().union(*sets)) == total and total > 0
        suite.check(
            "splits_disjoint_by_run_id",
            disjoint,
            f"train {len(sets[0])} / val {len(sets[1])} / test {len(sets[2])}, "
            f"union {len(set().union(*sets))}",
        )
        _check_surrogate(suite, metrics)
        for name, block in (metrics.get("transects") or {}).items():
            suite.info(
                f"transect_{name}",
                f"{block.get('reached_members')} test members reached; "
                f"arrival MAE {block.get('arrival_mae_s')} s; "
                f"peak-stage relative error {block.get('peak_stage_relative_error')}",
            )

    # -- the Langtang comparison exists and is a comparison ------------------------------------
    sanity = reports / SANITY_FILENAME
    suite.check("langtang_sanity_present", sanity.exists(), str(sanity))
    if sanity.exists():
        text = sanity.read_text(encoding="utf-8")
        suite.check(
            "langtang_sanity_asserts_frozen_hash",
            "design hash" in text.lower(),
            "the comparison must state the frozen design hash it ran against",
        )
        suite.check(
            "langtang_sanity_disclaims_adjustment",
            "not an adjustment" in text.lower(),
            "the comparison must state that nothing was adjusted",
        )

    # -- every observed figure in the comparison is one the event record holds -----------------
    # The comparison used to hold four transect timings as a literal in its own source, three of
    # which the event record does not carry (two unattributed public figures it explicitly
    # refused, and one stage-rise window that is not an arrival time), and described all four as
    # press-attributed. These two gates make that unsayable: the targets are re-derived from
    # `data/events/` and compared with the artifact, and the write-up is re-rendered from the
    # artifact and compared with the committed file.
    sanity_json = reports / SANITY_JSON
    record = record_path(repo)
    suite.warn("langtang_event_record_present", record.exists(), str(record))
    if not sanity_json.exists():
        suite.warn("langtang_sanity_json_present", False, str(sanity_json))
    elif record.exists():
        sanity_payload = _load(sanity_json)
        if sanity_payload is None:
            suite.check("langtang_sanity_json_readable", False, f"{sanity_json} is not JSON")
        else:
            if (reports / DESIGN_FILENAME).exists():
                foreign = _comparison_ensemble_problems(sanity_payload, reports)
                suite.check(
                    "langtang_sanity_is_of_the_frozen_ensemble",
                    not foreign,
                    "the comparison, the frozen design and the members name one solver and design"
                    if not foreign
                    else "; ".join(foreign),
                )
            problems = verify_targets_against_record(sanity_payload, repo)
            suite.check(
                "langtang_targets_come_from_the_event_record",
                not problems,
                (
                    f"{sanity_payload.get('n_comparison_targets')} comparison target(s), matching "
                    f"{record} in bounds and sources"
                    if not problems
                    else "; ".join(problems)
                ),
            )
            if sanity.exists():
                advice = (
                    f"{SANITY_FILENAME} must be exactly render({SANITY_JSON}); regenerate with "
                    "`serac runout langtang` so the prose cannot claim what the gated payload "
                    "does not hold"
                )
                try:
                    matches = renders_from(sanity_payload, sanity.read_text(encoding="utf-8"))
                    details = advice
                except (KeyError, TypeError, ValueError) as exc:
                    matches = False
                    details = f"{SANITY_JSON} cannot be re-rendered ({exc!r}). {advice}"
                suite.check("langtang_sanity_md_renders_from_its_json", matches, details)

    if (repo / DESIGN_V2_DIR).exists():
        runout_v2.run_checks(suite, repo)
    else:
        suite.warn("v2.directory_present", False, f"{DESIGN_V2_DIR} missing; no v2 gate ran")

    return suite.result()
