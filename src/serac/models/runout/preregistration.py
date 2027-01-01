"""Reading and guarding `reports/runout_v2/PREREGISTRATION.md`.

The file was committed before any member was run. Afterwards it may change in two ways only:

* **The blanks of its launch record (section 10) are filled in**, each with a value of one fixed
  shape. A version is a version and a hash is a hash: prose does not fit in a blank.
* **An amendment is appended to section 11.** Each one names the sha256 of the file before it, so
  taking the amendments away again must give the file first committed, byte for byte.

A chain of hashes inside a file cannot protect its own last link, and a constant in this module can
be edited along with the file. So `history_problems` asks git as well: every version ever committed
must be a beginning of the present one, and an amendment that touches the design must have been
committed while no member outcome existed.
"""

from __future__ import annotations

import functools
import hashlib
import itertools
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

PREREGISTRATION_FILENAME = "PREREGISTRATION.md"
PREREGISTRATION_COMMIT = "39e5c583bf5eed46ec086f18548651fb50d0531e"
PREREGISTRATION_SHA256 = "7438b88f00aac42004efdb8dc4923233ce346439df749208fb3b14f7f30f515b"
"""Of the file as first committed, in `PREREGISTRATION_COMMIT`."""

OUTCOME_FILES = ("library.json", "library.parquet")
OUTCOME_LEDGER = "data/manifest.jsonl"
OUTCOME_LEDGER_MARK = '"runout_v2/v'
"""How a stored member's product id starts in the provenance ledger."""

BLANK = "`__________`"
_ROW = re.compile(r"^(\| (?!Field|---)(.*?) \|) (.*) \|$", flags=re.MULTILINE)
_HEADING = re.compile(r"^### Amendment .*$", flags=re.MULTILINE)
_ENTRY = re.compile(
    r"### Amendment (?P<number>\d+) \((?P<date>\d{4}-\d\d-\d\d)\): [^\n]+\n\n"
    r"- sha256 of this file before it: `(?P<previous>[0-9a-f]{64})`\n"
    r"- Touches the design: (?P<touches>yes|no)\n"
    r"- Member outcomes existed: (?P<existed>yes|no)\n\n"
)

_SHA256 = r"[0-9a-f]{64}"
_NUMBER = r"-?\d+(?:\.\d+)?(?:e-?\d+)?"
_CASE = r"[a-z]\w*(?:\[[\w. -]+\])?"
"""A criterion, or a test with its parameters."""
RECORD_VALUES: dict[str, str] = {
    "SOLVER_VERSION": r"\d+\.\d+\.\d+",
    "Solver source sha256": _SHA256,
    "Launch commit": r"[0-9a-f]{40}",
    "Forecast statistics and gates": _SHA256,
    "sha256 of this file": _SHA256,
    "Design hash, library": _SHA256,
    "Design hash, verification": _SHA256,
    "Corridor elevation model": _SHA256,
    "Library outcome table": _SHA256,
    "v0.4 verification criteria missed": rf"none|{_CASE}={_NUMBER}(?:, {_CASE}={_NUMBER})*",
    "Timing pilot": r"\d+(?:\.\d+)? core-hours, \d+ bytes",
    "Launch date": r"\d{4}-\d\d-\d\d",
}
"""The only shape each value of the launch record may have, by how its field starts."""

WRITTEN_ONCE = "Library outcome table"
"""Filling this blank again would let the verification block be run against a second library."""


@dataclass(frozen=True)
class Amendment:
    """One entry of section 11."""

    number: int
    date: str
    previous_sha256: str
    touches_design: bool
    outcomes_existed: bool
    text: str


def _sections(text: str) -> tuple[str, str, str]:
    head, mark, rest = text.partition("## 10. Launch record")
    table, close, tail = rest.partition("## 11.")
    return head + mark, table, close + tail


def _blanked(text: str) -> str:
    head, table, tail = _sections(text)
    return head + _ROW.sub(rf"\1 {BLANK} |", table) + tail


def blanked_sha256(text: str) -> str:
    """sha256 of the file with the values of its launch record blanked again."""
    return hashlib.sha256(_blanked(text).encode("utf-8")).hexdigest()


def _split(text: str) -> tuple[str, list[str], str]:
    """The file as `(before the amendments, each amendment, after them)`, record blanked."""
    whole = _blanked(text)
    end = whole.find("\n## 12.") + 1 or len(whole)
    start = whole.find("\n## 11.")
    marks = [m.start() for m in _HEADING.finditer(whole, max(start, 0), end)]
    if not marks:
        return whole[:end], [], whole[end:]
    edges = [*marks, end]
    entries = [whole[a:b] for a, b in itertools.pairwise(edges)]
    return whole[: marks[0]], entries, whole[end:]


def amendments(text: str) -> list[Amendment]:
    """The entries of section 11 that can be read. `text_problems` names the others."""
    out = []
    for entry in _split(text)[1]:
        found = _ENTRY.match(entry)
        if found:
            out.append(
                Amendment(
                    number=int(found["number"]),
                    date=found["date"],
                    previous_sha256=found["previous"],
                    touches_design=found["touches"] == "yes",
                    outcomes_existed=found["existed"] == "yes",
                    text=entry,
                )
            )
    return out


def launch_record(text: str) -> dict[str, str]:
    """Field to value, for the fields that have been filled in."""
    _, table, _ = _sections(text)
    return {
        match[2].replace("`", ""): match[3].strip().strip("`")
        for match in _ROW.finditer(table)
        if match[3].strip() != BLANK
    }


def recorded(text: str, field: str) -> str | None:
    """The value of the field that starts with `field`, or None while it is blank."""
    return next((v for k, v in launch_record(text).items() if k.startswith(field)), None)


def text_problems(text: str) -> list[str]:
    """What the file alone shows to be wrong with it."""
    problems = []
    before, entries, after = _split(text)
    so_far = before
    dates = [""]
    for number, entry in enumerate(entries, start=1):
        found = _ENTRY.match(entry)
        if found is None:
            problems.append(f"amendment {number} does not have the fixed form")
            so_far += entry
            continue
        expected = hashlib.sha256((so_far + after).encode("utf-8")).hexdigest()
        if int(found["number"]) != number:
            problems.append(f"amendment {found['number']} stands in place {number}")
        if found["previous"] != expected:
            problems.append(f"amendment {number} does not follow the file before it: {expected}")
        if found["date"] < dates[-1]:
            problems.append(f"amendment {number} is dated before the one it follows")
        if found["touches"] == "yes" and found["existed"] == "yes":
            problems.append(f"amendment {number} changes the design after outcomes existed")
        dates.append(found["date"])
        so_far += entry
    original = hashlib.sha256((before + after).encode("utf-8")).hexdigest()
    if original != PREREGISTRATION_SHA256:
        problems.append(f"without its amendments the file is {original}, not the one committed")
    for field, value in launch_record(text).items():
        shape = next((s for k, s in RECORD_VALUES.items() if field.startswith(k)), None)
        if shape is None or not re.fullmatch(shape, value):
            problems.append(f"launch record, {field}: {value!r} is not a value it may hold")
    return problems


def git(repo: Path, *arguments: str) -> str | None:
    """What git prints, or None if it fails, takes too long or is not installed.

    The deployment image has no git. There the history is reported as not checked.
    """
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *arguments], capture_output=True, check=False, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8") if done.returncode == 0 else None


def is_committed(repo: Path, path: Path) -> bool:
    """Whether git holds the file exactly as it stands in the working tree."""
    relative = path.relative_to(repo).as_posix()
    return (
        git(repo, "ls-files", "--error-unmatch", relative) is not None
        and git(repo, "diff", "--quiet", "HEAD", "--", relative) is not None
    )


def _outcomes_at(repo: Path, commit: str, directory: str) -> list[str]:
    """Evidence in a commit that members had been run by then."""
    found = [
        name
        for name in OUTCOME_FILES
        if git(repo, "cat-file", "-e", f"{commit}:./{directory}/{name}") is not None
    ]
    mark = ["-F", "-q", "-e", OUTCOME_LEDGER_MARK, commit, "--", OUTCOME_LEDGER]
    if git(repo, "grep", *mark) is not None:
        found.append(OUTCOME_LEDGER)
    return found


def outcomes_in_tree(repo: Path, directory: Path) -> list[str]:
    """Evidence in the working tree that members have been run."""
    found = [name for name in OUTCOME_FILES if (repo / directory / name).exists()]
    ledger = repo / OUTCOME_LEDGER
    if ledger.exists() and OUTCOME_LEDGER_MARK in ledger.read_text(encoding="utf-8"):
        found.append(OUTCOME_LEDGER)
    return found


@functools.lru_cache(maxsize=64)
def _committed_versions(repo: Path, relative: str, head: str) -> list[tuple[str, str]] | None:
    """`(commit, text)` of every version of the file up to `head`, oldest first, or None."""
    # a commit that deleted the file has no version of it to show
    form = ("--reverse", "--format=%H", "--diff-filter=d")
    commits = git(repo, "log", *form, head, "--", relative)
    if commits is None:
        return None
    versions = [(c, git(repo, "show", f"{c}:./{relative}")) for c in commits.split()]
    known = [(c, text) for c, text in versions if text is not None]
    return known if len(known) == len(versions) else None


def history_problems(repo: Path, directory: Path, text: str) -> list[str] | None:
    """What git shows to be wrong with the file. None where git cannot show its whole history."""
    relative = (directory / PREREGISTRATION_FILENAME).as_posix()
    first = git(repo, "show", f"{PREREGISTRATION_COMMIT}:./{relative}")
    head = (git(repo, "rev-parse", "HEAD") or "").strip()
    versions = _committed_versions(repo, relative, head) if head else None
    if first is None or versions is None:
        return None
    problems = []
    if hashlib.sha256(first.encode("utf-8")).hexdigest() != PREREGISTRATION_SHA256:
        problems.append("the file first committed is not the one this module names")
    if git(repo, "merge-base", "--is-ancestor", PREREGISTRATION_COMMIT, head) is None:
        problems.append("the commit of the pre-registration is not in this history")
    now = _split(text)[1]
    hashes = {recorded(text, WRITTEN_ONCE)}
    known = 0
    for commit, version in versions:
        entries = _split(version)[1]
        hashes.add(recorded(version, WRITTEN_ONCE))
        if entries != now[: len(entries)]:
            problems.append(f"an amendment committed in {commit[:9]} was changed or taken away")
        if len(entries) > known:
            added = [a for a in amendments(version) if a.number > known]
            existed = _outcomes_at(repo, commit, directory.as_posix())
            if existed and any(a.touches_design or not a.outcomes_existed for a in added):
                problems.append(f"{commit[:9]} amends the design although {existed} existed")
            known = len(entries)
    if len(now) > known:
        existed = outcomes_in_tree(repo, directory)
        added = [a for a in amendments(text) if a.number > known]
        if existed and any(a.touches_design or not a.outcomes_existed for a in added):
            problems.append(f"an uncommitted amendment touches the design although {existed} exist")
    if len(hashes - {None}) > 1:
        problems.append(f"the launch record has named {len(hashes - {None})} library tables")
    return problems
