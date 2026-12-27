"""The pre-registration may only grow, and only while no member outcome exists.

The repositories here are SYNTHETIC: a temporary git history around a copy of the real file.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from serac.models.runout import preregistration as guard
from serac.models.runout.design_v2 import DESIGN_V2_DIR
from serac.models.runout.preregistration import (
    BLANK,
    PREREGISTRATION_COMMIT,
    PREREGISTRATION_SHA256,
    amendments,
    blanked_sha256,
    history_problems,
    launch_record,
    text_problems,
)

RELATIVE = (DESIGN_V2_DIR / "PREREGISTRATION.md").as_posix()


def _git(repo: Path, *arguments: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    return subprocess.run(
        ["git", "-C", str(repo), *identity, *arguments], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture(scope="module")
def original(repo_root: Path) -> str:
    """The file as first committed. Rebuilt from the present one, so that no git is needed."""
    before, _, after = guard._split((repo_root / RELATIVE).read_text(encoding="utf-8"))
    assert blanked_sha256(before + after) == PREREGISTRATION_SHA256
    return before + after


def amend(text: str, body: str = "Something.", *, touches: str = "yes", existed: str = "no") -> str:
    entry = (
        f"### Amendment {len(amendments(text)) + 1} (2026-12-25): a test\n\n"
        f"- sha256 of this file before it: `{blanked_sha256(text)}`\n"
        f"- Touches the design: {touches}\n"
        f"- Member outcomes existed: {existed}\n\n"
        f"{body}\n\n"
    )
    return text.replace("\n## 12.", f"\n{entry}## 12.")


def test_the_committed_file_is_the_first_one_with_amendments_appended(repo_root: Path) -> None:
    text = (repo_root / RELATIVE).read_text(encoding="utf-8")
    assert not text_problems(text)
    history = history_problems(repo_root, DESIGN_V2_DIR, text)
    if history is None:
        pytest.skip(f"this clone does not hold {PREREGISTRATION_COMMIT}")
    assert not history


def test_amendments_may_be_appended_one_after_another(original: str) -> None:
    twice = amend(amend(original, "First."), "Second.")
    assert not text_problems(twice)
    assert [a.number for a in amendments(twice)] == [1, 2]
    assert guard._split(twice)[0] + guard._split(twice)[2] == original


def test_anything_but_appending_is_noticed(original: str) -> None:
    twice = amend(amend(original, "First."), "Second.")
    for name, changed in {
        "a threshold": twice.replace("coverage in [0.85, 0.95]", "coverage in [0.80, 0.95]"),
        "an earlier amendment": twice.replace("First.", "First, rewritten."),
        "an amendment out of order": twice.replace("### Amendment 2", "### Amendment 3"),
        "one without the fixed form": twice.replace("- Touches the design: yes\n", "", 1),
        "a paragraph after the references": twice + "\nOne more thing.\n",
        "a date that goes back": twice[::-1].replace("52-21-6202", "10-21-6202", 1)[::-1],
        "a design change after outcomes": amend(twice, existed="yes"),
    }.items():
        assert changed != twice, name
        assert text_problems(changed), name


@pytest.mark.parametrize(
    ("field", "good", "bad"),
    [
        ("`SOLVER_VERSION`", "0.4.0", "0.4.0`; horizon reduced to 10800 s; `x"),
        ("Launch commit", "a" * 40, "aaaaaaa"),
        ("Corridor elevation", "0" * 64, "the new one"),
        ("v0.4 verification", "dry_bank_channel_speed_ratio=0.07, mass_error=-1e-3", "a small one"),
        ("v0.4 verification", "none", "none; G-cov limits are now 0.80 to 0.97"),
        ("Timing pilot", "12.5 core-hours, 90000 bytes", "12.5 core-hours, 90000 bytes, roughly"),
        ("Launch date", "2027-01-02", "2 January 2027"),
    ],
)
def test_a_launch_value_has_one_shape_and_holds_no_prose(
    original: str, field: str, good: str, bad: str
) -> None:
    line = next(row for row in original.splitlines() if row.startswith(f"| {field}"))
    for value, fine in ((good, True), (bad, False)):
        filled = original.replace(line, line.replace(BLANK, f"`{value}`"))
        assert blanked_sha256(filled) == PREREGISTRATION_SHA256
        assert len(launch_record(filled)) == 1
        assert bool(text_problems(filled)) is not fine, value


# -- what only git can show ------------------------------------------------------------------------


@pytest.fixture
def history(tmp_path: Path, original: str, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / RELATIVE
    path.parent.mkdir(parents=True)
    path.write_text(original, encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "preregister")
    monkeypatch.setattr(
        guard, "PREREGISTRATION_COMMIT", _git(tmp_path, "rev-parse", "HEAD").strip()
    )
    return tmp_path


def _commit(repo: Path, text: str) -> list[str]:
    (repo / RELATIVE).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "change")
    return history_problems(repo, DESIGN_V2_DIR, text) or []


def test_without_the_first_commit_git_can_show_nothing(tmp_path: Path, original: str) -> None:
    assert history_problems(tmp_path, DESIGN_V2_DIR, original) is None


def test_without_git_installed_the_history_is_not_checked(
    history: Path, original: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The deployment image has none. `validate-runout` used to end in a traceback there."""
    assert history_problems(history, DESIGN_V2_DIR, original) == []
    monkeypatch.setenv("PATH", str(history / "nothing-here"))
    assert history_problems(history, DESIGN_V2_DIR, original) is None


def test_the_last_amendment_cannot_be_rewritten_once_committed(
    history: Path, original: str
) -> None:
    """The chain inside the file cannot see this: nothing follows the last entry."""
    assert not _commit(history, amend(original, "At most 5."))
    rewritten = amend(original, "At most 50.")
    assert not text_problems(rewritten)
    assert any("changed or taken away" in p for p in _commit(history, rewritten))
    assert any("changed or taken away" in p for p in _commit(history, original))


@pytest.mark.parametrize("evidence", ["library.json", "ledger"])
def test_the_design_cannot_be_amended_once_an_outcome_exists(
    history: Path, original: str, evidence: str
) -> None:
    before = amend(original, "In time.")
    assert not _commit(history, before)
    if evidence == "ledger":
        (history / "data").mkdir()
        (history / "data/manifest.jsonl").write_text(
            '{"product_id":"runout_v2/v0.4.0/library/library-0000/run.json"}\n', encoding="utf-8"
        )
    else:
        (history / DESIGN_V2_DIR / evidence).write_text("{}", encoding="utf-8")
    late = amend(before, "Too late.")
    assert any("uncommitted" in p for p in history_problems(history, DESIGN_V2_DIR, late) or [])
    assert any("amends the design although" in p for p in _commit(history, late))


def test_an_amendment_that_changes_nothing_may_follow_the_outcomes(
    history: Path, original: str
) -> None:
    (history / DESIGN_V2_DIR / "library.json").write_text("{}", encoding="utf-8")
    assert not _commit(history, amend(original, "A note.", touches="no", existed="yes"))


def test_the_library_hash_is_written_once(history: Path, original: str) -> None:
    line = next(row for row in original.splitlines() if row.startswith("| Library outcome table"))
    first, second = (
        original.replace(line, line.replace(BLANK, f"`{digit * 64}`")) for digit in "12"
    )
    assert not _commit(history, first)
    assert _commit(history, second) == ["the launch record has named 2 library tables"]
