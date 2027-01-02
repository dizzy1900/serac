"""Every prose document is checked against the tree, not trusted.

`docs/DATA_SOURCES.md` went stale and was fixed with a test (RELEASE_STATUS gap 70). One prompt
later `docs/ARCHITECTURE.md` had gone stale in exactly the same ways — future-work tags on
committed modules, counts that had grown, and a package described as missing from an
environment that ships it — because the fix had been written for one document rather than for
the class of problem (gap 72).

This module closes the class. The three generic families in `doc_claims` run against every
prose document in the repository, and a document added to `docs/` is picked up by the glob
rather than by someone remembering to write a test for it.

Three tiers, and the differences between them are the point:

* `LIVING_DOCS` describe the tree as it is now. All three families apply.
* `DATED_RECORDS` — ADRs and model cards — are dated statements about what was decided or
  measured at a moment. Their paths must still resolve and they may not lie about the
  environment, but they are **not** rewritten to match today's tree: ADR-0005 saying
  `seisbench` was reserved for Prompt 2 is the record of a decision, not a stale claim.
* `LEDGERS` — `RELEASE_STATUS.md` — get the path check only. The ledger's job is to quote what
  a document or a component used to say, including the wording of claims it has since
  corrected: gap 70 exists to record that two sentences called `h5py` absent from an
  environment that ships it. A checker cannot tell a quoted mistake from a fresh one, so
  applying the other two families here would punish the ledger for doing its job.

What none of this checks is whether the prose is *true*. It checks that it is consistent with
the tree, which is the part a machine can own.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import typer
from tests.unit.doc_claims import (
    broken_links,
    broken_paths,
    cited_gaps,
    commands,
    false_absence_claims,
    known_gap_numbers,
    number_of,
    read_doc,
    stale_deferrals,
    undocumented_generated_paths,
)

from serac.cli import app

LIVING_DOCS = (
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "contracts/README.md",
    "docs/ALERT_AUDIT.md",
    "docs/ARCHITECTURE.md",
    "docs/ARRIVAL_TIMES.md",
    "docs/ASSET_VALUES.md",
    "docs/CREDENTIALS.md",
    "docs/DATA_SOURCES.md",
    "docs/DETECTOR_OPTIONS.md",
    "docs/DETECTOR_STATIONS.md",
    "docs/EVENT_LIBRARY.md",
    "docs/FROM_ANSWER_TO_RUN.md",
    "docs/HANDOVER.md",
    "docs/NEXT_WORKFLOWS.md",
    "docs/OWNER_DECISIONS.md",
    "docs/OWNER_SHEET.md",
    "docs/RIVER_LEVELS.md",
    "docs/BED_EVIDENCE.md",
    "docs/SOURCE_OUTLINES.md",
    "docs/SPECIALIST_INVITATION.md",
    "docs/SPECIALIST_REVIEW.md",
    "docs/VOLUME_OPTIONS.md",
    "docs/STATE_OF_THE_ART.md",
    "docs/WARNING_MESSAGE.md",
    "docs/VALLEY_ALARM.md",
    "docs/KNOWN_GAPS.md",
    "docs/CHAIN_TRIAL.md",
    "docs/CHAIN_TRIAL_START.md",
    "docs/CHAIN_REHEARSAL.md",
    "docs/CHAIN_REHEARSAL_PLAN.md",
    "docs/UNATTENDED_FEED.md",
    "docs/SILENCE.md",
    "docs/LIVE_RECEPTION.md",
)

LEDGERS = ("RELEASE_STATUS.md",)

ALL_PATH_CHECKED = LIVING_DOCS + LEDGERS


def _dated_records(repo_root: Path) -> tuple[str, ...]:
    paths = sorted((repo_root / "docs" / "adr").glob("ADR-*.md"))
    paths += sorted((repo_root / "reports").glob("*.md"))
    return tuple(path.relative_to(repo_root).as_posix() for path in paths)


def test_listed_docs_all_exist(repo_root: Path) -> None:
    """The lists above are the contract; a document may not quietly disappear from one."""
    missing = [name for name in ALL_PATH_CHECKED if not (repo_root / name).exists()]
    assert not missing, f"documents listed here do not exist: {missing}"


def test_every_markdown_doc_is_covered(repo_root: Path) -> None:
    """No document under `docs/` escapes the checks by not being listed."""
    on_disk = {
        path.relative_to(repo_root).as_posix()
        for path in (repo_root / "docs").glob("*.md")
        if path.is_file()
    }
    uncovered = sorted(on_disk - set(LIVING_DOCS))
    assert not uncovered, (
        f"docs/ holds documents no test covers: {uncovered}. Add them to LIVING_DOCS."
    )


@pytest.mark.parametrize("doc_path", ALL_PATH_CHECKED)
def test_cited_repository_paths_exist(repo_root: Path, doc_path: str) -> None:
    broken = broken_paths(repo_root, read_doc(repo_root, doc_path))
    assert not broken, f"{doc_path} cites paths that do not exist: {broken}"


@pytest.mark.parametrize("doc_path", ALL_PATH_CHECKED)
def test_a_cited_run_output_says_how_it_is_produced(repo_root: Path, doc_path: str) -> None:
    """`reports/validation/` and friends are not committed, so a citation must not read as one.

    RELEASE_STATUS quotes `reports/validation/discriminator.json` as the evidence for its headline
    claim. That file is produced by a run and `.gitignore` excludes it, so a reader on a fresh
    clone finds nothing there. Citing it is legitimate; citing it without saying what makes it is
    not.
    """
    offenders = undocumented_generated_paths(read_doc(repo_root, doc_path))
    assert not offenders, (
        f"{doc_path} cites run output without naming the command that produces it: "
        + "; ".join(f"{path} (produced by `{command}`)" for path, command in offenders)
    )


@pytest.mark.parametrize("doc_path", LIVING_DOCS)
def test_no_false_claim_that_a_package_is_missing(repo_root: Path, doc_path: str) -> None:
    """`docs/ARCHITECTURE.md` said NetCDF-4 reads need `h5py`, "not in the lock"; it is."""
    offenders = false_absence_claims(read_doc(repo_root, doc_path))
    assert not offenders, f"{doc_path} says a package is missing that imports: {offenders}"


@pytest.mark.parametrize("doc_path", LIVING_DOCS)
def test_nothing_in_the_tree_is_deferred(repo_root: Path, doc_path: str) -> None:
    """A living document may not promise for later something already in the tree.

    `docs/ARCHITECTURE.md` carried `planned (P2)` on the LFH inversion and the cascade
    surrogate while `src/serac/models/lfh/` and `src/serac/models/runout/` were on `main`, and
    said the latency measurement was Prompt 2's to make after it had been made. A deferral is
    honest only when it names a repository path that is genuinely still missing.
    """
    offenders = stale_deferrals(repo_root, read_doc(repo_root, doc_path))
    assert not offenders, (
        f"{doc_path} defers things that are in the tree: {offenders}. Drop the tag, or name the "
        "repository path that is genuinely missing."
    )


def test_dated_records_cite_paths_that_exist(repo_root: Path) -> None:
    """ADRs and model cards are not rewritten, but their paths must still resolve."""
    broken = {
        doc_path: paths
        for doc_path in _dated_records(repo_root)
        if (paths := broken_paths(repo_root, read_doc(repo_root, doc_path)))
    }
    assert not broken, f"dated records cite paths that do not exist: {broken}"


def test_dated_records_make_no_false_absence_claim(repo_root: Path) -> None:
    offenders = {
        doc_path: found
        for doc_path in _dated_records(repo_root)
        if (found := false_absence_claims(read_doc(repo_root, doc_path)))
    }
    assert not offenders, f"dated records say a package is missing that imports: {offenders}"


# -- known-gap numbers ---------------------------------------------------------------------------


def test_the_short_list_of_gaps_has_one_line_for_each_gap(repo_root: Path) -> None:
    """`docs/KNOWN_GAPS.md` gives a gap one short line, `RELEASE_STATUS.md` tells it in full."""
    page = read_doc(repo_root, "docs/KNOWN_GAPS.md")
    rows = re.findall(r"^\| (\d+) \| (.+) \|$", page, re.MULTILINE)
    assert [int(number) for number, _ in rows] == sorted(
        known_gap_numbers(read_doc(repo_root, "RELEASE_STATUS.md"))
    ), "a new gap needs a line on both pages"
    verdicts = {"closed", "partly closed", "still true", "not checkable here"}
    touches = {"life safety", "result", "contract", "documents", "running it"}
    for number, rest in rows:
        cells = rest.split(" | ")
        assert len(cells) == 4, f"gap {number} has {len(cells) + 1} columns, not 5"
        assert cells[1] in verdicts and cells[2] in touches, f"gap {number}: {cells[1:3]}"
        assert cells[3].startswith("done: ") == (cells[1] == "closed"), f"gap {number}"
        assert len(f"{number} {' '.join(cells)}".split()) <= 25, f"gap {number} is too long"


def test_known_gap_numbers_are_unique(repo_root: Path) -> None:
    """Branches that each add "the next" gap merge into two entries with one number."""
    numbers = known_gap_numbers(read_doc(repo_root, "RELEASE_STATUS.md"))
    assert numbers
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    assert not repeated, f"RELEASE_STATUS.md uses these known-gap numbers twice: {repeated}"


def test_every_cited_gap_exists(repo_root: Path) -> None:
    """Code cites a gap by its number, so renumbering the ledger can strand the citation.

    This cannot tell that a number now names a *different* gap. Whoever renumbers has to check that.
    """
    known = set(known_gap_numbers(read_doc(repo_root, "RELEASE_STATUS.md")))
    stranded = {
        path.relative_to(repo_root).as_posix(): sorted(missing)
        for root in ("src", "scripts", "tests")
        for path in sorted((repo_root / root).rglob("*"))
        if path.suffix in {".py", ".md", ".json", ".yaml"}
        and (missing := cited_gaps(path.read_text(encoding="utf-8")) - known)
    }
    assert not stranded, f"these cite known gaps that RELEASE_STATUS.md does not have: {stranded}"


def test_the_gap_parsers_read_the_forms_in_use() -> None:
    ledger = "1. **Not a gap.**\n\n## Known gaps\n\n### Data\n\n7. **A.**\n    8. no\n"
    ledger += "9. ~~**B.**~~ Fixed\n7. **C.**\n\n## After\n\n3. **Not a gap.**\n"
    assert known_gap_numbers(ledger) == [7, 9, 7]
    word = "gap"  # kept apart from the numbers, so this file cites nothing by accident
    assert cited_gaps(f"(Known {word}s 901, 902 and 903). A 250-degree {word}; {word}s of 48") == {
        901,
        902,
        903,
    }
    assert cited_gaps(f"# see Known {word}\n    # 904") == {904}
    assert cited_gaps(f'"see {word} "\n    "905)"') == {905}
    assert cited_gaps("TODO(RELEASE_STATUS" + "#906)") == {906}


def test_the_number_of_checks_is_stated_once_and_is_the_sum_of_the_suites(repo_root: Path) -> None:
    """The table said 451 while the row on the validation harness still said 443."""
    text = (repo_root / "RELEASE_STATUS.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \**`validate-[a-z0-9-]+`\** \| \**(\d+)\** \|", text, re.MULTILINE)
    [total] = re.findall(r"^\| \*\*total\*\* \| \*\*(\d+)\*\* \|", text, re.MULTILINE)
    assert len(rows) == 11
    assert sum(map(int, rows)) == int(total)
    assert set(re.findall(r"\d+ suites, (\d+) checks", text)) <= {total}


# -- links, commands and counts written on a page --------------------------------------------------


@pytest.mark.parametrize("doc_path", LIVING_DOCS)
def test_relative_links_and_anchors_resolve(repo_root: Path, doc_path: str) -> None:
    assert not broken_links(repo_root / doc_path)


def test_dated_records_have_no_broken_link(repo_root: Path) -> None:
    broken = {p: b for p in _dated_records(repo_root) if (b := broken_links(repo_root / p))}
    assert not broken


@pytest.mark.parametrize("doc_path", LIVING_DOCS)
def test_named_make_targets_exist(repo_root: Path, doc_path: str) -> None:
    makefile = (repo_root / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-z][a-z0-9-]*):", makefile, re.MULTILINE))
    unknown = [
        word
        for words in commands(read_doc(repo_root, doc_path), "make")
        for word in words
        if re.fullmatch(r"[a-z][a-z0-9-]*[a-z0-9]", word) and word not in targets
    ]
    assert not unknown, f"{doc_path} names make targets that do not exist: {unknown}"


def _command_problem(words: list[str]) -> str | None:
    """Why `serac <words>` is not a command of this tree, or None."""
    command = typer.main.get_command(app)
    rest = list(words)
    while rest and hasattr(command, "commands") and re.fullmatch(r"[a-z][a-z0-9-]*", rest[0]):
        if rest[0] not in command.commands:
            return f"no command {rest[0]!r}"
        command = command.commands[rest.pop(0)]
    options = {"--help"}
    for parameter in command.params:
        options |= {*parameter.opts, *parameter.secondary_opts}
    unknown = [w for w in (r.split("=")[0].rstrip(".,)") for r in rest) if w.startswith("--")]
    unknown = [w for w in unknown if w not in options]
    return f"no option {unknown}" if unknown else None


@pytest.mark.parametrize("doc_path", LIVING_DOCS)
def test_named_serac_commands_and_options_exist(repo_root: Path, doc_path: str) -> None:
    problems = [
        f"serac {' '.join(words)}: {problem}"
        for words in commands(read_doc(repo_root, doc_path), "serac")
        if (problem := _command_problem(words))
    ]
    assert not problems, f"{doc_path}: {problems}"


def test_the_command_check_sees_a_wrong_command_and_option() -> None:
    assert _command_problem(["validate", "all"]) is None
    assert _command_problem(["validate", "nothing"]) is not None
    assert _command_problem(["runout", "run", "--no-such-option"]) is not None
    page = "`uv run serac replay` and serac is here\n```text\nserac is not a command\n```\n"
    assert commands(page, "serac") == [["replay"]]
    assert commands("```bash\nmake lint test  # all\n```\n", "make") == [["lint", "test"]]


def test_the_link_check_sees_a_broken_link_and_anchor(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("## Two words: `x`\n[ok](#two-words-x) [no](#one) [gone](b.md)")
    assert broken_links(tmp_path / "a.md") == ["#one", "b.md"]


def test_the_totals_of_the_short_list_are_those_of_its_table(repo_root: Path) -> None:
    page = read_doc(repo_root, "docs/KNOWN_GAPS.md")
    rows = [r.split(" | ") for r in re.findall(r"^\| \d+ \| (.+) \|$", page, re.MULTILINE)]
    verdicts = [row[1] for row in rows]
    waiting = [row[3] for row in rows if row[1] != "closed"]
    expected = {
        r"Of (\d+) gaps": len(rows),
        r"(\d+) are closed": verdicts.count("closed"),
        r"(\d+) partly closed": verdicts.count("partly closed"),
        r"(\d+) still true": verdicts.count("still true"),
        r"(\d+) cannot be checked": verdicts.count("not checkable here"),
        r"Of the (\d+) not closed": len(waiting),
        r"(\d+) wait for the owner": sum(w.startswith("owner") for w in waiting),
        r"(\d+) of them for Q14": sum(bool(re.search(r"\bQ14\b", w)) for w in waiting),
        r"(\d+) for Q18": sum(bool(re.search(r"\bQ18\b", w)) for w in waiting),
        r"(\d+) wait for somebody outside": sum(w.startswith("outside person") for w in waiting),
        r"(\d+) could be taken by an agent now": sum(w.startswith("agent now") for w in waiting),
        r"(\d+) after the timing run": sum(w.startswith("agent after") for w in waiting),
        r"(\d+) later": sum(w.startswith("agent, later") for w in waiting),
        r"(\d+) by nobody": sum(w.startswith("nobody") for w in waiting),
    }
    # the paragraph of the totals only: lines above it speak of single gaps
    totals = page[page.index("**Of ") :].split("\n\n")[0]
    said = {pattern: re.findall(pattern, totals) for pattern in expected}
    assert said == {pattern: [str(n)] for pattern, n in expected.items()}


def test_counts_written_on_several_pages_match_the_tree(repo_root: Path) -> None:
    """The unmet criteria CI allows, and the event records."""
    workflow = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    [allowed] = re.findall(r"--allow-unmet '([^']+)'", workflow)
    events = len(list((repo_root / "data" / "events").glob("*.json")))
    criteria = (  # only where the whole run or CI is meant: one suite has its own count
        r"validate(?:-serac| all)\b.*?\b(\w+) criteria (?:that )?are not met",
        r"CI allows (?:exactly these )?(\w+)(?= unmet| by name| criteria)",
        r"RED on (\w+) unmet",
    )
    records = (
        r"(?<![\w-])(\w+) event records",
        r"the (\w+) records \|",
        r"## The (\w+) records",
    )
    counts = ((len(allowed.split(",")), criteria), (events, records))
    pages = (
        "README.md",
        "CONTRIBUTING.md",
        "docs/HANDOVER.md",
        "docs/ARCHITECTURE.md",
        "docs/EVENT_LIBRARY.md",
        "docs/STATE_OF_THE_ART.md",
    )
    for expected, patterns in counts:
        seen = [
            (page, said)
            for page in pages
            for pattern in patterns
            for word in re.findall(pattern, read_doc(repo_root, page))
            if (said := number_of(word)) is not None
        ]
        assert len(seen) > 2, f"the wording has changed and {patterns} no longer find it"
        assert all(said == expected for _, said in seen), f"not {expected}: {seen}"
