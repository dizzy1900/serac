"""`serac validate stamp` and `serac promote`.

`stamp` collects the per-suite reports written by `serac validate <suite>` and records one
`reports/validation/latest.json` with the git sha and tree state they were produced on.
`promote` refuses unless that stamp exists, passed, was produced at the current HEAD on a
clean tree, covers every required suite, and a named human approved this tree through
`PROMOTE_APPROVED_BY`. It does not take the stamp's word for any of that: it derives a second
one from the reports, and both have to hold. It writes a promotion record and tags nothing;
humans act on the record.

What this cannot tell is a report the suites wrote from one somebody typed. A report also names
the commit it ran at but not whether the tree was clean then.

The approval is a parameter, not an environment read hidden in here: the CLI resolves
`PROMOTE_APPROVED_BY` at its boundary and passes the value down. `PromotionRecord.approved_by`
is a required field, so a record that names nobody cannot be constructed at all — no future
promotion path can forget the human and still write something to `reports/promotion/`.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, Field

from serac import __version__
from serac.validation.result import Check, Severity, SuiteResult, git_sha, load_report

APPROVAL_ENV_VAR = "PROMOTE_APPROVED_BY"

# Values that attest to nothing. Promotion is a person's decision, and the record has to say
# whose, so that someone can be asked afterwards why this tree was promoted. A boolean-ish
# flag or a job name would let a script rubber-stamp itself, which is the failure this gate
# exists to prevent; these are refused rather than recorded as an approver.
_NON_NAMES: frozenset[str] = frozenset(
    {
        "-",
        "anon",
        "anonymous",
        "approve",
        "approved",
        "auto",
        "automated",
        "bot",
        "ci",
        "false",
        "n",
        "n/a",
        "na",
        "nil",
        "no",
        "none",
        "null",
        "ok",
        "okay",
        "robot",
        "someone",
        "true",
        "unknown",
        "y",
        "yes",
        "0",
        "1",
    }
)

REQUIRED_SUITES: tuple[str, ...] = (
    "events",
    "aoi",
    "ingest",
    "cube",
    "stream",
    "contracts",
    "lfh",
    "discriminator",
    "runout",
    "watch",
    "e2e",
)


REQUIRED_CHECKS: dict[str, tuple[str, ...]] = {
    # The AOI suite validates the directories it finds, so it cannot miss one by itself.
    "aoi": (
        "blatten-lotschental:files_present",
        "chamoli-rishiganga:files_present",
        "lhende-khola-trishuli:files_present",
    ),
    "events": (
        "index: events.parquet exists",
        "roles: exactly one target",
        "roles: exactly one negative_control (moraine_collapse_glof)",
        "roles: target source_volume_m3 is null",
        "chamoli-2021: transects resolve in AOI",
        "langtang-lhende-2026: transects resolve in AOI",
    ),
    "ingest": (
        "ingest.ledger_parses",
        "ingest.fetched_rows_rehash",
        "ingest.committed_files_present",
        "ingest.no_synthetic_under_data",
        "ingest.nisar_levels_not_mixed",
    ),
    "cube": (
        "cube.grid_matches_committed",
        "cube.time_monotonic_utc",
        "cube.layer_attrs_complete",
        "cube.synthetic_flag_consistent",
    ),
    "stream": (
        "cap_xsd_vendor_manifest",
        "replay_completes:chamoli-2021",
        "replay_completes:langtang-2026",
        "synthetic_cap_validates_xsd",
    ),
    "contracts": ("schema_export_check", "no_stale_contract_files"),
    "e2e": (
        "replay_chamoli-2021_completed",
        "replay_langtang-lhende-2026_completed",
        "latency_report_matches_the_committed_record",
        "cap_unsigned_validates",
        "cap_status_is_test_for_an_unqualified_tier",
        "cap_signature_verifies",
    ),
    "discriminator": (
        "seal_matches_current_config",
        "forced_groups_detected[loro_hma]",
        "forced_groups_detected[time_forward]",
        "f1_beats_the_trivial_baseline[loro_hma]",
        "f1_beats_the_trivial_baseline[time_forward]",
        "shipped_default_f1_at_least_the_alternative",
    ),
    "lfh": (
        "lfh.reproductions_overlap",
        "lfh.reproductions_within_stated_uncertainty",
        "lfh.duration_within_stated_uncertainty",
    ),
    "runout": (
        "frozen_design_hash_matches",
        "surrogate_solver_version_matches",
        "ensemble_has_enough_valid_members",
        "splits_disjoint_by_run_id",
        "inundation_iou_gate",
        "arrival_time_mae_gate",
        "inference_latency_gate",
        "depth_interval_coverage",
        "langtang_targets_come_from_the_event_record",
        "langtang_sanity_md_renders_from_its_json",
    ),
    "watch": (
        "no_failure_date_field_in_schemas_or_reports",
        "insufficient_data_honoured",
    ),
}
"""Checks a suite must perform, met or not, for its result to count.

A suite that cannot find its evidence tends to warn and skip, so deleting a report removes the
criterion it fed and the suite still says `passed`. `passed` only means that nothing which ran
failed; this table is what says the criteria of the brief ran.
"""


def missing_required_checks(result: SuiteResult) -> list[str]:
    """The required checks this result does not decide.

    A check decides something only when a failure of it would fail the suite. A warning or an info
    line under the same name is how a suite says that it did not, or could not, look. So every
    entry with a required name has to carry a failing severity: then a suite that passed is one
    that performed each of its required checks and saw each of them pass.
    """
    severities: dict[str, set[Severity]] = {}
    for check in result.checks:
        severities.setdefault(check.name, set()).add(check.severity)
    return [
        name
        for name in REQUIRED_CHECKS.get(result.suite, ())
        if not severities.get(name) or severities[name] - Check.FAILING_SEVERITIES
    ]


class Stamp(BaseModel):
    """What `validate-serac` proved, and on which tree."""

    contract_version: str = "0.1.0"
    stamped_at: AwareDatetime
    serac_version: str = __version__
    git_sha: str | None
    tree_clean: bool | None
    suites: dict[str, str]  # suite -> "passed" | "failed"
    missing: list[str]  # suites not run, and "suite:check" for a required check not performed
    passed: bool


class PromotionRecord(BaseModel):
    """Who promoted which tree, and what the gates had proved about it.

    `approved_by` has no default: the human is part of the record's identity, not an optional
    annotation on it.
    """

    promoted_at: AwareDatetime
    git_sha: str
    serac_version: str = __version__
    stamp_path: str
    suites: dict[str, str]
    approved_by: str = Field(min_length=2)


def tree_is_clean(repo: Path) -> bool | None:
    """True when `git status --porcelain` is empty; None outside a checkout."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    # Validation and replay reports are gitignored, so they never dirty the tree.
    return out.stdout.strip() == ""


def report_problem(name: str, result: SuiteResult, head: str | None) -> str | None:
    """Why the report filed under `name` is not evidence about suite `name` at `head`, or None."""
    if result.suite != name:
        return f"the file holds the {result.suite!r} report"
    if result.git_sha != head:
        return f"it was produced at {(result.git_sha or 'no commit')[:12]}, not at HEAD"
    if not result.checks:
        return "it reports no checks at all"
    return None


def make_stamp(repo: Path, reports_dir: Path, required: tuple[str, ...] = REQUIRED_SUITES) -> Stamp:
    suites: dict[str, str] = {}
    missing: list[str] = []
    head = git_sha(repo)
    for name in required:
        path = reports_dir / f"{name}.json"
        if not path.exists():
            missing.append(name)
            continue
        result: SuiteResult = load_report(path)
        problem = report_problem(name, result, head)
        if problem is not None:
            missing.append(f"{name}: {problem}")
            continue
        suites[name] = result.status
        missing += [f"{name}:{check}" for check in missing_required_checks(result)]
    passed = not missing and all(v == "passed" for v in suites.values())
    return Stamp(
        stamped_at=datetime.now(tz=UTC),
        git_sha=head,
        tree_clean=tree_is_clean(repo),
        suites=suites,
        missing=missing,
        passed=passed,
    )


def write_stamp(stamp: Stamp, reports_dir: Path) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / "latest.json"
    path.write_text(stamp.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def load_stamp(reports_dir: Path) -> Stamp | None:
    path = reports_dir / "latest.json"
    if not path.exists():
        return None
    return Stamp.model_validate(json.loads(path.read_text(encoding="utf-8")))


def approver_name(approved_by: str | None) -> str | None:
    """The approver as it should be recorded, or None when the value names no human.

    Whitespace-only, absent, and placeholder values (`1`, `yes`, `ci`, …) all return None.
    """
    name = (approved_by or "").strip()
    if len(name) < 2 or name.casefold() in _NON_NAMES:
        return None
    return name


def approval_blocker(approved_by: str | None) -> str | None:
    """The reason this approval is not a human attestation, or None when it is one."""
    if approver_name(approved_by) is not None:
        return None
    given = (approved_by or "").strip()
    if not given:
        return (
            f"not approved by a human: set {APPROVAL_ENV_VAR} to the name of the person "
            f"approving this promotion, e.g. `{APPROVAL_ENV_VAR}='A. Name' make promote`"
        )
    return (
        f"{APPROVAL_ENV_VAR}={given!r} names no one: promotion is a person's decision and "
        "the record has to say whose"
    )


def promotion_blockers(repo: Path, stamp: Stamp | None, approved_by: str | None) -> list[str]:
    """Reasons `promote` must refuse; empty means promotable.

    `approved_by` is required rather than defaulted: an unapproved promotion and a promotion
    whose caller forgot to ask about approval must not look the same to this function.
    All blockers are collected, so one refusal shows everything that has to be fixed.
    """
    blockers: list[str] = []
    if stamp is None:
        blockers.append("no validation stamp: run `make validate-serac` first")
    else:
        if stamp.missing:
            blockers.append(f"suites or criteria not run: {', '.join(stamp.missing)}")
        absent = [name for name in REQUIRED_SUITES if name not in stamp.suites]
        if absent:
            blockers.append(f"the stamp says nothing about: {', '.join(absent)}")
        if not stamp.passed:
            blockers.append("the stamp itself does not say that validation passed")
        failed = sorted(k for k, v in stamp.suites.items() if v != "passed")
        if failed:
            blockers.append(f"suites failed: {', '.join(failed)}")
        head = git_sha(repo)
        if head is None or stamp.git_sha is None:
            blockers.append("not a git checkout; promotion requires a committed tree")
        elif head != stamp.git_sha:
            blockers.append(f"stamp is for {stamp.git_sha[:12]} but HEAD is {head[:12]}")
        if stamp.tree_clean is not True or tree_is_clean(repo) is not True:
            blockers.append("working tree is not clean")
    approval = approval_blocker(approved_by)
    if approval is not None:
        blockers.append(approval)
    return blockers


def promote(
    repo: Path, reports_dir: Path, promotions_dir: Path, approved_by: str | None
) -> PromotionRecord:
    stamp = load_stamp(reports_dir)
    blockers = promotion_blockers(repo, stamp, approved_by)
    if stamp is not None:
        # The stamp is a file anyone can write, and the suites may have run again since. What the
        # reports say now is the evidence; the stamp adds that somebody ran the gates on this tree.
        stamp = make_stamp(repo, reports_dir)
        derived = promotion_blockers(repo, stamp, approved_by)
        blockers = list(dict.fromkeys([*blockers, *derived]))
    approver = approver_name(approved_by)
    if blockers or stamp is None or stamp.git_sha is None or approver is None:
        raise PromotionRefusedError(blockers or ["no stamp"])
    record = PromotionRecord(
        promoted_at=datetime.now(tz=UTC),
        git_sha=stamp.git_sha,
        stamp_path=str(reports_dir / "latest.json"),
        suites=stamp.suites,
        approved_by=approver,
    )
    promotions_dir.mkdir(parents=True, exist_ok=True)
    (promotions_dir / f"{stamp.git_sha}.json").write_text(
        record.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return record


class PromotionRefusedError(Exception):
    def __init__(self, blockers: list[str]) -> None:
        super().__init__("; ".join(blockers))
        self.blockers = blockers
