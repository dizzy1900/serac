"""`make validate-watch` — the gate that decides whether M3 may be believed at all.

The checks are mostly about discipline rather than performance, because at n = 1 positive
event there is no performance number worth gating on. What can be gated on is whether the
result was obtained honestly:

1. The Chamoli backtest exists.
2. The pre-registration **precedes it by git ancestry**, and was not modified afterwards. This
   is the anti-hindsight check and it is done against git, not against a timestamp in a file
   that anyone could write.
3. The Langtang result is written, positive or null.
4. No schema and no report contains a failure-date or calibrated-probability field.
5. Insufficient data is honoured: units that could not be measured are reported as
   `insufficient_data`, never as `quiet`.
6. The causality test exists and passed.
7. The model card carries the "not a time-of-failure predictor" disclaimer.

**The v1 results are superseded.** Checks 1 to 5 still verify them, as historical evidence of what
was run and in what order; passing them does not make the numbers right, because the code that
produced them was defective. `check_v1_superseded` therefore also requires that

* `PREREGISTRATION_v2.md` says so, and says it was written knowing the v1 outcomes;
* the v1 reports have not been touched since it was committed;
* a v2 backtest, once there is one, was committed after the last change to it, and ran on the
  track it registers;
* the model card and the M3 entries of `RELEASE_STATUS.md` state no invalidated v1 claim as if it
  were current.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from serac.models.watch.plan import REGISTERED_PATHS
from serac.validation.result import Severity, Suite, SuiteResult

PREREGISTRATION_PATH = "reports/watch/PREREGISTRATION.md"
BACKTEST_JSON = "reports/watch/backtest_chamoli.json"
BACKTEST_MD = "reports/watch/backtest_chamoli.md"
LANGTANG_MD = "reports/watch/backtest_langtang.md"
MODEL_CARD = "reports/MODEL_CARD_watch.md"
RELEASE_STATUS = "RELEASE_STATUS.md"
PREREGISTRATION_V2_PATH = "reports/watch/PREREGISTRATION_v2.md"
V2_BACKTEST_JSON = "reports/watch/v2/backtest_chamoli.json"
V2_BACKTESTS = (V2_BACKTEST_JSON, "reports/watch/v2/backtest_langtang.json")
V1_EVIDENCE = (
    "reports/watch/*.json",
    "reports/watch/*.md",
    f":(exclude){PREREGISTRATION_V2_PATH}",
)
"""Git pathspecs. `:(glob)` semantics are applied in `check_v1_superseded`, so `*` stops at `/`
and nothing under `reports/watch/v2/` is included."""

REGISTERED_TRACK = re.compile(r"Registered track: `([a-z0-9-]+)` path \*\*(\d+)\*\*")
"""How `PREREGISTRATION_v2.md` states the track of each AOI's re-analysis."""

CUBE_CAUSALITY_TEST = "tests/unit/watch/test_aggregate.py"
CUBE_CAUSALITY_TEST_NAME = "test_a_cube_built_from_a_truncated_stack_is_the_start_of_the_full_cube"
CAUSALITY_TEST = "tests/unit/watch/test_anomaly.py"
CAUSALITY_TEST_NAME = "test_appending_future_samples_then_truncating_leaves_scores_identical"

FORBIDDEN_FIELD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bfailure_date\b"),
    re.compile(r"\bfailure_time_predicted\b"),
    re.compile(r"\bpredicted_failure\w*\b"),
    re.compile(r"\btime_to_failure\b"),
    re.compile(r"\bdays_to_failure\b"),
    re.compile(r"\bfailure_probability\b"),
    re.compile(r"\bprobability_of_failure\b"),
    re.compile(r"\bp_failure\b"),
    re.compile(r"\bexpected_failure\w*\b"),
)
"""Field and phrase names that would imply a predicted date or a calibrated probability.

`failure_time_utc` is deliberately **not** here: the backtest records the observed time of a
past event, which is a fact, not a prediction. The patterns above are the ones that would
describe a serac output.
"""

FALSE_CLAIMS: tuple[re.Pattern[str], ...] = (
    re.compile(r"causality (?:is |was )?proved", re.IGNORECASE),
    re.compile(r"proves? causality", re.IGNORECASE),
)
"""Never true of this component, in any version: only the scoring and the cube mask are causal."""

DENIAL = re.compile(
    r"(?:\b(?:do|does|did|can|could|will|would)(?: not|n't)|\b(?:cannot|never))"
    r"(?: by itself| on its own| alone)?\s+$",
    re.IGNORECASE,
)
"""Ends the text before a false claim when the sentence denies it: "does not by itself prove
causality". Only a direct denial of the verb counts: "it is not in doubt that causality is proved"
has a "not" too. "Causality is not proved" matches no claim and needs no denial."""

V1_ONLY_FIGURES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b0 (?:of|/) 780\b"),
    re.compile(r"\bfloor\b.*\b0\.0 m\b|\b0\.0 m\b.*\bfloor\b", re.IGNORECASE),
)
"""Figures the defects produced. They may be quoted as v1's, never on their own. The second is the
optical noise floor; "0.0 m" of anything else is not v1's."""

ATTRIBUTED_TO_V1 = re.compile(r"(?<!unlike )\bv1\b", re.IGNORECASE)
"""Must come before the figure in the same statement: "in v1, 0 of 780". A "v1" after it, or
"unlike v1", does not say whose figure it is."""

M3_ENTRY = re.compile(r"\bM3\b|\bslope[- ]watch\b|\bvalidate-watch\b", re.IGNORECASE)
"""What makes a heading, or a single statement of `RELEASE_STATUS.md`, about this component."""

SCANNED_GLOBS = (
    "reports/watch/*.json",
    "reports/watch/*.md",
    "reports/watch/v2/*.json",
    "reports/watch/v2/*.md",
    "reports/MODEL_CARD_watch.md",
    "contracts/*.json",
    "contracts/slope-watch-state*.json",
)
"""Everything that could carry a predicted-date field. `MODEL_CARD_watch.md` used to be
missing from this list, which is exactly the file a reader would check first."""

NEGATIVE_LABELS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    # Matched on the bare method name rather than on a phrasing of the negation. The model card
    # writes "**Not `r.slopeunits`**", and a check that insists on one spelling of "not" fails
    # on formatting while a later edit that dropped the whole sentence would slip through. The
    # negation itself is checked separately by `_negation_near`.
    (
        "not_r_slopeunits",
        "reports/MODEL_CARD_watch.md",
        ("r.slopeunits",),
    ),
    (
        "not_autorift",
        "reports/MODEL_CARD_watch.md",
        ("autoRIFT",),
    ),
    (
        "not_its_live",
        "reports/MODEL_CARD_watch.md",
        ("ITS_LIVE",),
    ),
)
"""Disclaimers the artefacts must actually carry, rather than being trusted to.

The slope units are not `r.slopeunits` half-basins and the optical tracker is not autoRIFT and
not comparable with ITS_LIVE. Those statements were correct in the model card but nothing
checked them, so a later edit could have dropped them silently."""


def _git(repo: Path, *args: str) -> tuple[int, str]:
    try:
        out = subprocess.run(
            ["git", *args], cwd=repo, capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - defensive
        return 1, str(exc)
    return out.returncode, out.stdout.strip()


def _first_commit_touching(repo: Path, path: str) -> str | None:
    """The oldest commit that touched `path`, or None when git does not know the file."""
    code, out = _git(repo, "log", "--reverse", "--format=%H", "--", path)
    if code != 0 or not out:
        return None
    return out.splitlines()[0]


def _commits_touching(repo: Path, path: str) -> list[str]:
    code, out = _git(repo, "log", "--format=%H", "--", path)
    return [] if code != 0 or not out else out.splitlines()


def _is_ancestor(repo: Path, ancestor: str, descendant: str) -> bool:
    code, _ = _git(repo, "merge-base", "--is-ancestor", ancestor, descendant)
    return code == 0


def _is_shallow(repo: Path) -> bool:
    code, out = _git(repo, "rev-parse", "--is-shallow-repository")
    return code == 0 and out.strip() == "true"


def check_preregistration_precedes_backtest(suite: Suite, repo: Path) -> None:
    """The anti-hindsight check, done against git history rather than a self-reported date."""
    if _is_shallow(repo):
        # `git log -- path` on a shallow clone returns the grafted tip for every path, so both
        # commits resolve to HEAD and the ancestry test reports a pre-registration violation --
        # the gravest finding this suite can make -- when the truth is that the history was
        # truncated. An unevaluable check must say so rather than accuse.
        suite.check(
            "git_history_is_complete",
            False,
            "this is a shallow clone, so no commit's ancestry can be established. The "
            "anti-hindsight checks are not evaluated here and this is NOT a finding about the "
            "pre-registration. Clone with full history (`actions/checkout` with "
            "`fetch-depth: 0`) and run it again.",
        )
        return
    suite.check("git_history_is_complete", True, "full history: ancestry is decidable")
    prereg_commit = _first_commit_touching(repo, PREREGISTRATION_PATH)
    backtest_commit = _first_commit_touching(repo, BACKTEST_JSON)
    if prereg_commit is None:
        suite.check(
            "preregistration_committed",
            False,
            f"{PREREGISTRATION_PATH} has no commit in git history",
        )
        return
    suite.check("preregistration_committed", True, f"introduced in {prereg_commit[:12]}")
    if backtest_commit is None:
        suite.check(
            "preregistration_precedes_backtest",
            False,
            f"{BACKTEST_JSON} has no commit in git history, so ancestry cannot be established",
        )
        return
    ordered = prereg_commit != backtest_commit and _is_ancestor(
        repo, prereg_commit, backtest_commit
    )
    suite.check(
        "preregistration_precedes_backtest",
        ordered,
        f"pre-registration {prereg_commit[:12]} "
        f"{'is' if ordered else 'is NOT'} an ancestor of backtest {backtest_commit[:12]}",
    )
    later = [c for c in _commits_touching(repo, PREREGISTRATION_PATH) if c != prereg_commit]
    unmodified = not later
    suite.check(
        "preregistration_unmodified_after_commit",
        unmodified,
        "never modified after its introducing commit"
        if unmodified
        else f"modified in {len(later)} later commit(s): {', '.join(c[:12] for c in later)}",
    )


def _statements(text: str) -> list[str]:
    """Paragraphs, except that each table row and list item stands on its own.

    A label only counts when a reader of the sentence sees it, so "v1" in a table's title row
    does not cover the rows below it.
    """
    out: list[str] = []
    fresh = True
    for line in text.splitlines():
        stripped = line.strip()
        starts = stripped.startswith("|") or re.match(r"(?:[-*]|\d+\.)\s", stripped) is not None
        if not stripped:
            fresh = True
            continue
        if fresh or starts or stripped.startswith("#"):
            out.append(stripped)
        else:
            out[-1] = f"{out[-1]} {stripped}"
        fresh = False
    return out


def _m3_statements(text: str) -> list[str]:
    """The statements of the ledger that are about M3: its sections, and any that name it."""
    out: list[str] = []
    inside = 0
    for statement in _statements(text):
        if heading := re.match(r"(#+)\s", statement):
            level = len(heading.group(1))
            if M3_ENTRY.search(statement):
                inside = min(inside or level, level)
            elif level <= inside:
                inside = 0
        if inside or M3_ENTRY.search(statement):
            out.append(statement)
    return out


def _claims(text: str) -> list[str]:
    """The `FALSE_CLAIMS` that `text` makes. One it denies is not made."""
    return [
        m.group(0)
        for claim in FALSE_CLAIMS
        for m in claim.finditer(text)
        if not DENIAL.search(text[: m.start()])
    ]


def _unattributed_v1_figures(text: str) -> list[str]:
    """The `V1_ONLY_FIGURES` that `text` quotes without first saying that they are v1's."""
    return [
        m.group(0)
        for figure in V1_ONLY_FIGURES
        for m in figure.finditer(text)
        if not ATTRIBUTED_TO_V1.search(text[: m.end()])
    ]


def check_v1_superseded(suite: Suite, repo: Path) -> None:
    """The v1 evidence is labelled, untouched, and not quoted as if it were current."""
    path = repo / PREREGISTRATION_V2_PATH
    commit = _first_commit_touching(repo, PREREGISTRATION_V2_PATH)
    text = " ".join(path.read_text(encoding="utf-8").lower().split()) if path.exists() else ""
    labelled = "superseded" in text and "outcomes" in text and "known" in text
    suite.check(
        "v1_superseded_by_v2_rules",
        commit is not None and labelled,
        f"{PREREGISTRATION_V2_PATH} ({commit[:12]}) supersedes v1 and says its outcomes were known"
        if commit is not None and labelled
        else f"{PREREGISTRATION_V2_PATH} is missing, uncommitted, or does not say that v1 is "
        "superseded and that its outcomes were already known",
    )
    card_path = repo / MODEL_CARD
    card = card_path.read_text(encoding="utf-8") if card_path.exists() else ""
    suite.check(
        "model_card_labels_v1_superseded",
        "superseded" in card.lower() and Path(PREREGISTRATION_V2_PATH).name in card,
        f"{MODEL_CARD} must call the v1 results superseded and point to the v2 rules",
    )
    offenders: list[str] = []
    for relative in (MODEL_CARD, RELEASE_STATUS):
        source = repo / relative
        if not source.exists():
            continue
        statements = _statements if relative == MODEL_CARD else _m3_statements
        for statement in statements(source.read_text(encoding="utf-8")):
            plain = statement.replace("*", "").replace("`", "")
            hits = _claims(plain) + _unattributed_v1_figures(plain)
            offenders += [f"{relative}: {hit!r} in {plain[:80]!r}" for hit in hits]
    suite.check(
        "no_invalidated_v1_claim_stated_as_current",
        not offenders,
        "none found" if not offenders else "; ".join(offenders[:10]),
    )
    registered = {
        aoi: int(number)
        for aoi, number in REGISTERED_TRACK.findall(
            path.read_text(encoding="utf-8") if path.exists() else ""
        )
    }
    suite.check(
        "v2_registered_tracks_match_the_planner",
        registered == REGISTERED_PATHS,
        f"{PREREGISTRATION_V2_PATH} registers {registered}; `plan-network` takes "
        f"{REGISTERED_PATHS}",
    )
    present = [p for p in V2_BACKTESTS if (repo / p).exists()]
    for relative in present:
        summary = json.loads((repo / relative).read_text(encoding="utf-8")).get("summary", {})
        expected = registered.get(str(summary.get("aoi_id")))
        suite.check(
            "v2_backtest_ran_on_the_registered_track"
            if relative == V2_BACKTEST_JSON
            else "v2_langtang_backtest_ran_on_the_registered_track",
            expected is not None and summary.get("path_number") == expected,
            f"{relative} ran on path {summary.get('path_number')}; registered: {expected}",
        )
    if commit is None or _is_shallow(repo):
        return

    pathspecs = [p if p.startswith(":") else f":(glob){p}" for p in V1_EVIDENCE]
    code, changed = _git(repo, "diff", "--name-only", commit, "--", *pathspecs)
    suite.check(
        "v1_evidence_unmodified",
        code == 0 and not changed,
        f"identical to {commit[:12]}, where it was superseded"
        if code == 0 and not changed
        else f"changed since {commit[:12]}: {', '.join(changed.split()) or 'git diff failed'}",
    )
    suite.info(
        "v2_backtest_status",
        f"present: {', '.join(present)}"
        if present
        else "no v2 backtest has been run, so there is no current M3 result",
    )
    last_change = _commits_touching(repo, PREREGISTRATION_V2_PATH)[0]
    for relative in present:
        first = _first_commit_touching(repo, relative)
        ordered = (
            first is not None and first != last_change and _is_ancestor(repo, last_change, first)
        )
        suite.check(
            "v2_rules_precede_v2_backtest"
            if relative == V2_BACKTEST_JSON
            else "v2_rules_precede_v2_langtang_backtest",
            ordered,
            f"last change to the v2 rules {last_change[:12]} "
            f"{'is' if ordered else 'is NOT'} an ancestor of {relative} "
            f"({first[:12] if first else 'uncommitted'})",
        )


def check_no_failure_date_anywhere(suite: Suite, repo: Path) -> None:
    """No schema and no report may carry a field implying a predicted date or probability."""
    offenders: list[str] = []
    scanned = 0
    for pattern in SCANNED_GLOBS:
        for path in sorted(repo.glob(pattern)):
            scanned += 1
            text = path.read_text(encoding="utf-8", errors="replace")
            for needle in FORBIDDEN_FIELD_PATTERNS:
                for match in needle.finditer(text):
                    offenders.append(f"{path.relative_to(repo)}: {match.group(0)}")
    suite.check(
        "no_failure_date_field_in_schemas_or_reports",
        not offenders,
        f"scanned {scanned} file(s); "
        + (
            "none carry a predicted-date or calibrated-probability field"
            if not offenders
            else "offenders: " + "; ".join(offenders[:10])
        ),
    )


def check_backtest(suite: Suite, repo: Path) -> dict[str, Any] | None:
    """The Chamoli backtest exists, is complete, and reports the false-alarm burden."""
    path = repo / BACKTEST_JSON
    if not path.exists():
        suite.check("chamoli_backtest_exists", False, f"{BACKTEST_JSON} is missing")
        return None
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    summary = payload.get("summary", {})
    suite.check(
        "chamoli_backtest_exists",
        True,
        f"{summary.get('n_steps')} monthly steps over {summary.get('n_units_total')} slope units",
    )
    suite.check(
        "chamoli_backtest_reports_false_alarm_burden",
        "concurrent_other_watch_units_at_first_watch" in summary
        and "median_watch_units_per_step" in summary,
        "the concurrent watch-tier count is present"
        if "median_watch_units_per_step" in summary
        else "the false-alarm burden is not reported",
    )
    suite.check(
        "chamoli_backtest_has_a_markdown_writeup",
        (repo / BACKTEST_MD).exists(),
        BACKTEST_MD,
    )
    suite.check(
        "chamoli_backtest_declares_the_tier_is_not_a_probability",
        "not a calibrated failure probability" in str(summary.get("disclaimer", "")),
        str(summary.get("disclaimer", ""))[:160],
    )
    lead = summary.get("lead_time_days_to_first_watch")
    suite.info(
        "chamoli_result",
        "v1, superseded: "
        f"reached watch: {summary.get('reached_watch')}; lead time to first watch: {lead} d; "
        f"other units at watch on that step: "
        f"{summary.get('concurrent_other_watch_units_at_first_watch')}",
    )
    return payload


def check_insufficient_data_honoured(suite: Suite, payload: dict[str, Any] | None) -> None:
    """A unit that could not be measured must be `insufficient_data`, never `quiet`."""
    from serac.models.watch.anomaly import Tier

    if payload is None:
        suite.check("insufficient_data_honoured", False, "no backtest to inspect")
        return
    steps = payload.get("steps", [])
    if not steps:
        suite.check("insufficient_data_honoured", False, "the backtest recorded no steps")
        return
    bad = [
        s
        for s in steps
        if s.get("target_reason") and s.get("target_tier") != Tier.insufficient_data.value
    ]
    suite.check(
        "insufficient_data_honoured",
        not bad,
        "every step carrying an insufficiency reason is tiered insufficient_data"
        if not bad
        else f"{len(bad)} step(s) report a reason but a measurable tier",
    )
    counts = payload.get("summary", {}).get("steps_by_target_tier", {})
    suite.info("target_tier_histogram", json.dumps(counts, sort_keys=True))


def check_langtang(suite: Suite, repo: Path) -> None:
    """The Langtang write-up exists and separates observability from the absence of a precursor."""
    path = repo / LANGTANG_MD
    if not path.exists():
        suite.check("langtang_result_written", False, f"{LANGTANG_MD} is missing")
        return
    text = path.read_text(encoding="utf-8")
    suite.check("langtang_result_written", True, f"{len(text)} characters")
    suite.check(
        "langtang_separates_observability_from_absence_of_precursor",
        "we could not have seen it" in text.lower() and "no precursor" in text.lower(),
        "both named sections are present"
        if "we could not have seen it" in text.lower()
        else "the write-up does not name both cases",
    )


def check_causality_test(suite: Suite, repo: Path) -> None:
    """The causality test exists in the tree; `make test` is what proves it passes."""
    path = repo / CAUSALITY_TEST
    present = path.exists() and CAUSALITY_TEST_NAME in path.read_text(encoding="utf-8")
    suite.check(
        "causality_test_recorded",
        present,
        f"{CAUSALITY_TEST}::{CAUSALITY_TEST_NAME}"
        if present
        else f"{CAUSALITY_TEST_NAME} not found in {CAUSALITY_TEST}",
    )
    cube_test = repo / CUBE_CAUSALITY_TEST
    cube_present = cube_test.exists() and CUBE_CAUSALITY_TEST_NAME in cube_test.read_text(
        encoding="utf-8"
    )
    suite.check(
        "cube_causality_test_recorded",
        cube_present,
        f"{CUBE_CAUSALITY_TEST}::{CUBE_CAUSALITY_TEST_NAME}; the network inversion upstream of "
        "the cube still uses the whole archive"
        if cube_present
        else f"{CUBE_CAUSALITY_TEST_NAME} not found in {CUBE_CAUSALITY_TEST}",
    )
    hindsight = repo / "tests" / "unit" / "watch" / "test_no_hindsight.py"
    suite.check(
        "no_hindsight_test_recorded",
        hindsight.exists(),
        "tests/unit/watch/test_no_hindsight.py",
    )


NEGATION_WINDOW = 140
NEGATION_WORDS: tuple[str, ...] = ("not ", "never", "no ", "isn't", "rather than")


def negation_near(text: str, needle: str, window: int = NEGATION_WINDOW) -> bool:
    """Is there a negation within `window` characters before some occurrence of `needle`?

    Crude on purpose. Its job is to fail when someone deletes a disclaimer or flips it into a
    positive claim — not to parse English. Matching the bare method name and then requiring a
    nearby negation is more robust than matching one spelling of "not autoRIFT", which breaks
    on formatting (`**Not \\`r.slopeunits\\`**`) while letting a deleted sentence through.
    """
    lowered = text.lower()
    target = needle.lower()
    start = 0
    while (index := lowered.find(target, start)) != -1:
        before = lowered[max(index - window, 0) : index]
        if any(word in before for word in NEGATION_WORDS):
            return True
        start = index + len(target)
    return False


def check_negative_labels(suite: Suite, repo: Path) -> None:
    """The method-substitution disclaimers are present, not merely believed.

    The slope units are not `r.slopeunits` half-basins and the optical tracker is not autoRIFT
    and not comparable with ITS_LIVE. Those statements were correct in the model card but
    nothing checked them, so a later edit could have dropped them silently.
    """
    for name, relative, needles in NEGATIVE_LABELS:
        path = repo / relative
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        hits = [n for n in needles if n.lower() in text.lower()]
        negated = any(negation_near(text, n) for n in hits)
        suite.check(
            f"negative_label_{name}",
            bool(hits) and negated,
            f"{relative} mentions {hits!r} and negates it"
            if hits and negated
            else (
                f"{relative} mentions {hits!r} but carries no negation near it"
                if hits
                else f"{relative} does not mention any of {needles!r}"
            ),
        )


def check_unpreregistered_thresholds_disclosed(suite: Suite, repo: Path) -> None:
    """The thresholds that decide measurability are named as un-pre-registered where used.

    `MIN_PIXEL_TEMPORAL_COHERENCE` and `MIN_PIXELS_PER_UNIT` are more decisive for the result
    than anything in the pre-registration, and the pre-registration does not contain them. The
    reports must say so, and must carry the sensitivity sweep rather than a bare claim.
    """
    prereg_path = repo / PREREGISTRATION_PATH
    prereg = prereg_path.read_text(encoding="utf-8") if prereg_path.exists() else ""
    suite.check(
        "measurability_thresholds_absent_from_preregistration",
        "MIN_PIXEL_TEMPORAL_COHERENCE" not in prereg and "MIN_PIXELS_PER_UNIT" not in prereg,
        "the pre-registration does not name them, so the reports must disclose them",
        Severity.info,
    )
    for relative in (BACKTEST_MD, LANGTANG_MD, MODEL_CARD):
        path = repo / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        disclosed = "not pre-registered" in text and "MIN_PIXEL_TEMPORAL_COHERENCE" in text
        suite.check(
            f"unpreregistered_thresholds_disclosed_in_{Path(relative).name}",
            disclosed,
            "names MIN_PIXEL_TEMPORAL_COHERENCE as not pre-registered"
            if disclosed
            else "does not disclose the un-pre-registered measurability thresholds",
        )


def check_source_zone_quantifiers(suite: Suite, repo: Path) -> None:
    """The write-ups' source-zone prose must agree with their own JSON.

    A previous version reported "0 of 48 source-zone units measurable at any step" directly
    above a table showing a unit measurable at 38 of 122 steps, because the count keyed on a
    field that meant "measurable at *every* step". This recomputes the count from the per-unit
    rows and compares.
    """
    for relative, name in (
        (BACKTEST_JSON, "chamoli"),
        ("reports/watch/backtest_langtang.json", "langtang"),
    ):
        path = repo / relative
        if not path.exists():
            continue
        summary = json.loads(path.read_text(encoding="utf-8")).get("summary", {})
        rows = summary.get("source_zone_neighbourhood") or []
        counts = summary.get("source_zone_summary") or {}
        if not rows:
            continue
        recomputed = sum(1 for r in rows if int(r.get("steps_measurable", 0)) > 0)
        reported = int(counts.get("units_ever_measurable", -1))
        suite.check(
            f"source_zone_ever_measurable_count_{name}",
            recomputed == reported,
            f"reported {reported}, recomputed {recomputed} from steps_measurable > 0",
        )
        every = sum(
            1
            for r in rows
            if int(r.get("steps_measurable", 0)) == int(r.get("steps_total", 0))
            and int(r.get("steps_total", 0)) > 0
        )
        suite.info(
            f"source_zone_quantifiers_{name}",
            f"{recomputed} unit(s) measurable at >=1 step, {every} at every step "
            f"(of {len(rows)}); the reports must use the former",
        )


def check_model_card(suite: Suite, repo: Path) -> None:
    path = repo / MODEL_CARD
    if not path.exists():
        suite.check("model_card_exists", False, f"{MODEL_CARD} is missing")
        return
    text = path.read_text(encoding="utf-8").lower()
    suite.check("model_card_exists", True, MODEL_CARD)
    suite.check(
        "model_card_disclaimer_present",
        "not a time-of-failure predictor" in text,
        "'not a time-of-failure predictor' is present"
        if "not a time-of-failure predictor" in text
        else "the required out-of-scope disclaimer is missing",
    )
    for topic, needle in (
        ("c_band_decorrelation", "decorrelation"),
        ("layover_shadow", "layover"),
        ("brittle_failure", "brittle"),
        ("monsoon_cloud", "monsoon"),
    ):
        suite.warn(
            f"model_card_documents_{topic}",
            needle in text,
            f"'{needle}' {'appears' if needle in text else 'does not appear'} in the model card",
        )


def check_provenance(suite: Suite, repo: Path) -> None:
    """Transient ledger rows are surfaced as a named warning, not silently accepted."""
    from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
    from serac.domain.manifest import Retention

    ledger = JsonlManifestLedger(repo / "data" / "manifest.jsonl")
    transient = [e for e in ledger.entries() if e.retention is Retention.transient]
    suite.warn(
        "transient_ledger_rows_present",
        not transient,
        f"{len(transient)} row(s) were hashed on arrival then deleted and can never be "
        "re-hashed (HyP3 product zips, cropped to the AOI); the crops that replaced them are "
        "ordinary retained rows"
        if transient
        else "no transient rows",
    )
    selections = sorted((repo / "reports" / "watch").glob("track_selection_*.json"))
    suite.check(
        "track_selection_recorded",
        bool(selections),
        ", ".join(p.name for p in selections) if selections else "no track selection report",
    )
    for path in selections:
        payload = json.loads(path.read_text(encoding="utf-8"))
        suite.info(
            f"track_selection_{payload.get('aoi_id')}",
            f"v1, superseded: path {payload.get('selected_path')}; rule sha256 "
            f"{str(payload.get('rule_sha256'))[:12]}; {payload.get('selected_reason')}",
        )


def run_suite(repo: Path | None = None) -> SuiteResult:
    """Run every M3 gate. `repo` defaults to the current working directory."""
    root = (repo or Path.cwd()).resolve()
    suite = Suite("watch", root)
    check_preregistration_precedes_backtest(suite, root)
    check_v1_superseded(suite, root)
    payload = check_backtest(suite, root)
    check_insufficient_data_honoured(suite, payload)
    check_langtang(suite, root)
    check_no_failure_date_anywhere(suite, root)
    check_causality_test(suite, root)
    check_model_card(suite, root)
    check_negative_labels(suite, root)
    check_unpreregistered_thresholds_disclosed(suite, root)
    check_source_zone_quantifiers(suite, root)
    check_provenance(suite, root)
    return suite.result()


__all__ = ["Severity", "run_suite"]
