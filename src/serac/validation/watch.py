"""`make validate-watch` — the gate that decides whether M3 may be believed at all.

The checks are mostly about discipline rather than performance, because at n = 1 positive
event there is no performance number worth gating on. What can be gated on is whether the
result was obtained honestly:

1. The Chamoli backtest exists.
2. The pre-registration **precedes it by git ancestry**, and was not modified afterwards. This
   is the anti-hindsight check and it is done against git, not against a timestamp in a file
   that anyone could write.
3. The Langtang result is written, positive or null.
4. No published contract and no watch report has a field nobody has reviewed, so none can carry a
   failure date or a failure probability by accident (`reviewed_names.py`).
5. Insufficient data is honoured: units that could not be measured are reported as
   `insufficient_data`, never as `quiet`. Missing evidence fails its check; it is not skipped.
6. The causality test exists and passed.
7. The model card carries the "not a time-of-failure predictor" disclaimer.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from collections.abc import Iterator
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from serac.validation.result import Severity, Suite, SuiteResult
from serac.validation.reviewed_names import REVIEWED_NAMES

PREREGISTRATION_PATH = "reports/watch/PREREGISTRATION.md"
BACKTEST_JSON = "reports/watch/backtest_chamoli.json"
BACKTEST_MD = "reports/watch/backtest_chamoli.md"
LANGTANG_JSON = "reports/watch/backtest_langtang.json"
LANGTANG_MD = "reports/watch/backtest_langtang.md"
MODEL_CARD = "reports/MODEL_CARD_watch.md"
CAUSALITY_TEST = "tests/unit/watch/test_anomaly.py"
CAUSALITY_TEST_NAME = "test_appending_future_samples_then_truncating_leaves_scores_identical"

_EVENT_PART = re.compile(
    r"(?:^|_)(?:p?fail|failures?|collapses?|detachments?|ruptures?|ttf)(?:_|$)"
)
"""A name part that means the slope failing. `failed` is not one: it describes jobs and reads."""

ALLOWED_EVENT_NAMES = frozenset(
    {
        # Observed time of a past event: a fact, not a prediction.
        "failure_time_utc",
        # What kind of event a record describes, and the kinds.
        "failure_type",
        "glacier_detachment",
        "hanging_glacier_collapse",
        "moraine_collapse_glof",
    }
)
"""The only compound names mentioning a failure that a report or schema may use.

This is an allow-list because a deny-list lost: each version of it named the ways to write a
predicted date that someone had thought of, and `failure_date_utc`, then `failure_window_start_utc`
and `time_to_slope_failure_days`, went through. A new name that is innocent is added here, by a
person, with the reason.
"""

_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*")
_CAMEL_HUMP = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _snake(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", _CAMEL_HUMP.sub("_", name).lower()).strip("_")


def _promises_a_failure(name: str) -> bool:
    """A compound name about a slope failure that is not one of the allowed ones."""
    snake = _snake(name)
    compound = "_" in snake
    return compound and snake not in ALLOWED_EVENT_NAMES and bool(_EVENT_PART.search(snake))


def _json_keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _json_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _json_keys(item)


def forbidden_names(text: str, *, is_json: bool = False) -> list[str]:
    """Every compound identifier in `text` that mentions a failure and is not allow-listed.

    JSON keys are also read as whole names, so a hyphenated or spaced key is caught. Prose is
    not: the model card has to be able to write "not a time-of-failure predictor".
    """
    names = dict.fromkeys(m.group(0) for m in _IDENTIFIER.finditer(text))
    if is_json:
        names |= dict.fromkeys(_json_keys(json.loads(text)))
    return [n for n in names if _promises_a_failure(n)]


_TIME_OR_CHANCE = re.compile(
    r"date|time|utc|prob|likel|forecast|predict|expected|intercept|countdown|horizon"
    r"|(?:^|_)(?:eta|tte|pof|p|risk|odds|chance|hazard|epoch|doy|julian|on|when|until|deadline"
    r"|remaining|left|seconds?|minutes?|days?|hours?|weeks?|months?|years?|\d+[dhwm])(?:_|$)"
)
"""Words a name needs in order to carry a date, a countdown or a probability."""

ALLOWED_TIME_NAMES = frozenset(
    {
        # Observed time of a past event, and how far before it a tier was first reached.
        "failure_time_utc",
        "first_epoch",
        "last_epoch",
        "lead_time_days_to_first_elevated",
        "lead_time_days_to_first_watch",
        # When data were acquired and how they are spaced.
        "as_of_utc",
        "days",
        "max_gap_days",
        "max_input_time",
        "median_gap_days",
        "reference_date",
        "secondary_date",
        "timeseries_file",
        "timeseries_path",
        "trailing_window_days",
        # "candidates" contains "date".
        "candidates",
        "n_candidates",
    }
)
"""The only names in watch prose, or on a watch file's reviewed list, that may mention a time or a
probability.

The rule above needs a word for the slope failing, and `predicted_date_utc`, `days_to_avalanche`
and `event_probability_30d` have none. In a watch report the time word alone is enough to ask.
"""


def _words(listed: str) -> frozenset[str]:
    return frozenset(listed.split())


_SCHEMA_MAPS = frozenset({"properties", "patternProperties", "$defs", "dependentSchemas"})
"""Keywords whose value maps a name to a schema."""

_SCHEMA_NESTS = _words(
    "items prefixItems contains additionalProperties propertyNames anyOf oneOf allOf not if then "
    "else"
)
"""Keywords whose value is a schema or a list of them."""

_SCHEMA_VALUES = frozenset({"default", "const", "enum", "examples"})
"""Keywords whose value is data."""

_SCHEMA_WORDS = _words(
    "$id $ref $schema title description type format pattern required discriminator minimum maximum "
    "exclusiveMinimum exclusiveMaximum minItems maxItems uniqueItems minLength maxLength"
)
_SHAPED_BY = frozenset({"$ref", "anyOf", "oneOf", "allOf", "enum", "const"})


def _admits_any_name(schema: dict[str, Any]) -> bool:
    """Whether data that fits this schema may carry keys the schema does not name."""
    kinds = schema.get("type")
    kinds = kinds if isinstance(kinds, list) else [kinds]
    if "object" in kinds or "properties" in schema:
        return schema.get("additionalProperties") is not False
    if "array" in kinds:
        return "items" not in schema and "prefixItems" not in schema
    return kinds == [None] and not _SHAPED_BY & schema.keys()


def _schema_names(schema: Any, owner: str, *, narrows: bool = False) -> Iterator[str]:
    """Every name a JSON Schema publishes, and `<field>:*` for a field that admits any name.

    A keyword this does not know is a name too: whatever is not understood has to be looked at.
    `narrows` marks a schema that only adds conditions to a closed one beside it, such as the unit
    and the bounds a range field puts on `Range`; it cannot admit what the closed one refuses.
    """
    if isinstance(schema, list):
        for item in schema:
            yield from _schema_names(item, owner, narrows=narrows)
        return
    if not isinstance(schema, dict):
        if schema is True and owner and not narrows:
            yield f"{owner}:*"
        return
    parts = [p for p in schema.get("allOf", []) if isinstance(p, dict)]
    closed = [p for p in parts if not _admits_any_name(p)]
    for part in closed:
        yield from _schema_names(part, owner, narrows=narrows)
    narrows = narrows or "$ref" in schema or bool(closed)
    if not narrows and _admits_any_name(schema):
        yield f"{owner}:*"
    for keyword, value in schema.items():
        if keyword in _SCHEMA_MAPS and isinstance(value, dict):
            for name, inner in value.items():
                if keyword != "$defs":
                    yield str(name)
                yield from _schema_names(inner, str(name), narrows=narrows and keyword != "$defs")
        elif keyword in _SCHEMA_NESTS:
            if isinstance(value, dict | list):
                yield from _schema_names(value, owner, narrows=narrows)
        elif keyword in _SCHEMA_VALUES:
            yield from _json_keys(value)
        elif keyword not in _SCHEMA_WORDS:
            yield str(keyword)


def _file_names(payload: Any) -> list[str]:
    """The names one contract or report publishes: a schema's fields, or any other JSON's keys."""
    is_schema = isinstance(payload, dict) and "$schema" in payload
    return list(dict.fromkeys(_schema_names(payload, "") if is_schema else _json_keys(payload)))


def unreviewed_names(relative: str, text: str) -> list[str]:
    """What is wrong with the fields of one published file; empty when each one was reviewed."""
    try:
        names = _file_names(json.loads(text))
    except ValueError as exc:
        return [f"not readable as JSON ({exc})"]
    reviewed = next((v for k, v in REVIEWED_NAMES.items() if fnmatchcase(relative, k)), None)
    if reviewed is None:
        return ["no reviewed list covers this file", *names]
    return [n for n in names if n not in reviewed]


def undeclared_time_names(text: str, *, is_json: bool = False) -> list[str]:
    """Names in a watch report that mention a time or a probability and are not allowed to."""
    if is_json:
        names = dict.fromkeys(_json_keys(json.loads(text)))
    else:
        names = dict.fromkeys(m.group(0) for m in _IDENTIFIER.finditer(text) if "_" in m.group(0))
    return [
        n
        for n in names
        if _TIME_OR_CHANCE.search(_snake(n)) and _snake(n) not in ALLOWED_TIME_NAMES
    ]


SCANNED_GLOBS = ("reports/watch/**/*", "reports/MODEL_CARD_watch.md", "contracts/**/*")
"""Everything that could carry a predicted-date field. `MODEL_CARD_watch.md` used to be
missing from this list, which is exactly the file a reader would check first."""

VENDORED = "contracts/vendor/"
"""Other people's schemas. serac publishes none of them."""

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


def _name_problems(relative: str, path: Path) -> list[str]:
    """Why the names in one published file cannot be accepted; empty when they can."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".json":
        problems = unreviewed_names(relative, text)
        # The names in the values too: `{"field": "failure_date_utc"}` says the same thing.
        return problems + forbidden_names(text)
    if path.suffix == ".md":
        return forbidden_names(text) + undeclared_time_names(text)
    return ["this check cannot read this kind of file, so nothing shows what it says"]


def check_no_failure_date_anywhere(suite: Suite, repo: Path) -> None:
    """No contract and no watch report may carry a field implying a predicted date or probability.

    Every field name in both has to be on the reviewed list of its own file, so a new one fails
    until somebody has looked at it. Prose has no field list and is held to the word rules.
    """
    offenders: list[str] = []
    counted: Counter[str] = Counter()
    for pattern in SCANNED_GLOBS:
        for path in sorted(repo.glob(pattern)):
            relative = path.relative_to(repo).as_posix()
            if not path.is_file() or relative.startswith(VENDORED) or path.name == ".DS_Store":
                continue
            counted[f"{relative.split('/')[0]}{path.suffix}"] += 1
            problems = dict.fromkeys(_name_problems(relative, path))
            offenders += [f"{relative}: {problem}" for problem in problems]
    scanned = counted.total()
    suite.check(
        "no_failure_date_field_in_schemas_or_reports",
        scanned > 0 and not offenders,
        f"scanned {scanned} file(s); "
        + (
            f"{len(offenders)} name(s) nobody has reviewed. A field that cannot hold a predicted "
            "date or probability goes on the list for its file in "
            "src/serac/validation/reviewed_names.py, by a person: " + "; ".join(offenders[:15])
            if offenders
            else f"every field of {counted['contracts.json']} published contract(s) and "
            f"{counted['reports.json']} watch report(s) is on the reviewed list for its file, and "
            f"{counted['reports.md']} watch write-up(s) use no compound name that mentions a "
            "failure, a time or a probability. Names only: this does not read what the values or "
            "the prose say"
            if scanned
            else "nothing was looked at, which is not the same as finding nothing"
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
        f"reached watch: {summary.get('reached_watch')}; lead time to first watch: {lead} d; "
        f"other units at watch on that step: "
        f"{summary.get('concurrent_other_watch_units_at_first_watch')}",
    )
    return payload


def _tier_problems(steps: list[dict[str, Any]], counts: dict[str, int]) -> list[str]:
    """Every way the recorded tiers contradict what the steps say was measured.

    The measurement decides, not the reason: a check keyed on the reason alone is satisfied by
    deleting the reason, which is how an unmeasured step would come to be reported as quiet.
    """
    from serac.models.watch.anomaly import Tier

    insufficient = Tier.insufficient_data.value
    unmeasured = [
        s for s in steps if s.get("target_score") is None or s.get("target_velocity_mm_yr") is None
    ]
    findings = (
        (
            [s for s in unmeasured if s.get("target_tier") != insufficient],
            "have no score or no velocity but a measurable tier",
        ),
        (
            [s for s in steps if s.get("target_reason") and s.get("target_tier") != insufficient],
            "report a reason but a measurable tier",
        ),
        (
            [
                s
                for s in steps
                if s.get("target_tier") == insufficient and not s.get("target_reason")
            ],
            "are insufficient_data with no reason",
        ),
    )
    problems = [
        f"{len(bad)} step(s) {what} (first: {bad[0].get('step')})" for bad, what in findings if bad
    ]
    tallied = Counter(str(s.get("target_tier")) for s in steps)
    if dict(tallied) != {k: v for k, v in counts.items() if v}:
        problems.append(f"steps_by_target_tier says {counts}, the steps say {dict(tallied)}")
    return problems


def check_insufficient_data_honoured(suite: Suite, payload: dict[str, Any] | None) -> None:
    """A unit that could not be measured must be `insufficient_data`, never `quiet`."""
    if payload is None:
        suite.check("insufficient_data_honoured", False, "no backtest to inspect")
        return
    steps = payload.get("steps", [])
    if not steps:
        suite.check("insufficient_data_honoured", False, "the backtest recorded no steps")
        return
    counts = payload.get("summary", {}).get("steps_by_target_tier", {})
    problems = _tier_problems(steps, counts)
    suite.check(
        "insufficient_data_honoured",
        not problems,
        "every step without a score and a velocity is tiered insufficient_data with a reason, "
        "and the tier histogram matches the steps"
        if not problems
        else "; ".join(problems),
    )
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
        (LANGTANG_JSON, "langtang"),
    ):
        path = repo / relative
        summary = (
            json.loads(path.read_text(encoding="utf-8")).get("summary", {}) if path.exists() else {}
        )
        rows = summary.get("source_zone_neighbourhood") or []
        counts = summary.get("source_zone_summary") or {}
        if not rows:
            suite.check(
                f"source_zone_ever_measurable_count_{name}",
                False,
                f"{relative} "
                + ("has no source-zone rows" if path.exists() else "is missing")
                + ", so the count its write-up quotes cannot be recomputed",
            )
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
            f"path {payload.get('selected_path')}; rule sha256 "
            f"{str(payload.get('rule_sha256'))[:12]}; {payload.get('selected_reason')}",
        )


def run_suite(repo: Path | None = None) -> SuiteResult:
    """Run every M3 gate. `repo` defaults to the current working directory."""
    root = (repo or Path.cwd()).resolve()
    suite = Suite("watch", root)
    check_preregistration_precedes_backtest(suite, root)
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
