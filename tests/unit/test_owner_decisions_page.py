"""The page of open decisions: its links work, and it keeps apart what has to be kept apart."""

from __future__ import annotations

import re
from pathlib import Path

PAGE = Path("docs/OWNER_DECISIONS.md")
LINK = re.compile(r"\]\(([^)\s]+)\)")
PINNED = re.compile(r"/blob/[0-9a-f]{40}/")
CLOSED = (
    "README.md",
    "RELEASE_STATUS.md",
    "HANDOVER.md",
    "langtang-lhende-2026",
    "runout_benchmark/AMENDMENTS.md",
    "MODEL_CARD_runout.md",
    "reports/runout_range/",
    "reports/runout_v2/",
    "reports/e2e/",
    "pull/43",
    "ADR-0032",
    "pull/53",
    "ADR-0035",
    "VOLUME_OPTIONS",
    "volume_options",
    "fixtures/osm",
)
"""They say how the model did at Langtang, which way an answer moves that check, or how strongly the
volume moves the model (to be read after Q6)."""


def test_every_relative_link_leads_to_a_file(repo_root: Path) -> None:
    targets = LINK.findall((repo_root / PAGE).read_text(encoding="utf-8"))
    local = [t.partition("#")[0] for t in targets if not t.startswith(("https://", "#"))]
    assert local
    missing = [t for t in local if not (repo_root / PAGE.parent / t).resolve().exists()]
    assert not missing, f"{PAGE} links to files that do not exist: {missing}"


def test_whoever_draws_the_outlines_is_not_sent_here(repo_root: Path) -> None:
    outlines = (repo_root / "docs" / "SOURCE_OUTLINES.md").read_text(encoding="utf-8")
    assert PAGE.name not in outlines
    before_the_text = (repo_root / PAGE).read_text(encoding="utf-8").partition("\n## ")[0]
    assert "If you will draw the source outlines, stop here" in before_the_text


def test_it_names_no_place_where_an_arrival_is_read(repo_root: Path) -> None:
    """Some answers must be given without knowing how the flow or the model did at Langtang."""
    text = (repo_root / PAGE).read_text(encoding="utf-8").lower()
    for transect in ("rasuwagadhi", "gyirong", "syabrubesi", "betrawati", "galchhi"):
        assert transect not in text, transect


def test_links_into_other_branches_name_a_commit(repo_root: Path) -> None:
    """A branch moves on, and then the file no longer says what the page says it does."""
    targets = LINK.findall((repo_root / PAGE).read_text(encoding="utf-8"))
    loose = [t for t in targets if "/blob/" in t or "/tree/" in t if not PINNED.search(t)]
    assert not loose, f"{PAGE} links to a file without a commit: {loose}"


def test_it_does_not_link_to_a_file_that_gives_a_result_away(repo_root: Path) -> None:
    text = (repo_root / PAGE).read_text(encoding="utf-8")
    linked = [t for t in LINK.findall(text) if any(name in t for name in CLOSED)]
    assert not linked, f"{PAGE} links to files that the owner is asked to keep closed: {linked}"


SHEET = Path("docs/OWNER_SHEET.md")
GAPS = Path("docs/KNOWN_GAPS.md")


def _page_questions(repo_root: Path) -> tuple[set[int], set[int]]:
    """Open and answered questions of the long page: its form and summary say which are which."""
    text = (repo_root / PAGE).read_text(encoding="utf-8")
    form = re.search(r"```text\n(.*?)\n```", text, re.DOTALL)
    assert form
    waiting = text.partition("**Not in the form, because they wait:**")[2]
    asked = re.findall(r"^Q(\d+)[a-z]?\b", form[1], re.MULTILINE) + re.findall(r"\bQ(\d+)", waiting)
    open_ = {int(n) for n in asked}
    rows = re.findall(r"^\| \*\*Q(\d+)[a-z]?\*\* \|(.*)$", text, re.MULTILINE)
    answered = {int(n) for n, rest in rows if "**answered**" in rest}
    answered |= {int(n) for n in re.findall(r"^- \*\*Q(\d+), ", text, re.MULTILINE)}
    return open_, answered


def test_the_sheet_and_the_page_have_the_same_open_questions(repo_root: Path) -> None:
    open_, answered = _page_questions(repo_root)
    assert not open_ & answered
    page = (repo_root / PAGE).read_text(encoding="utf-8")
    assert open_ | answered == {int(n) for n in re.findall(r"\bQ(\d+)", page)}
    sheet = (repo_root / SHEET).read_text(encoding="utf-8")
    items = [int(n) for n in re.findall(r"^- \*\*Q(\d+)[a-z]?\.?\*\*", sheet, re.MULTILINE)]
    assert set(items) == open_
    summary = re.findall(r"^\| \*\*Q(\d+)[a-z]?\*\* \|", page, re.MULTILINE)
    assert {int(n) for n in summary} - answered <= open_


def test_the_sheet_counts_the_gaps_that_wait_as_the_table_does(repo_root: Path) -> None:
    table = (repo_root / GAPS).read_text(encoding="utf-8")
    waiting: dict[int, int] = {}
    for row in re.findall(r"^\| \d+ \| (.+) \|$", table, re.MULTILINE):
        _, verdict, _, who = row.split(" | ")
        if verdict == "closed" or not who.startswith("owner"):
            continue
        named = {int(n) for n in re.findall(r"Q(\d+)", who)}
        for low, high in re.findall(r"Q(\d+) to Q(\d+)", who):
            named |= set(range(int(low), int(high) + 1))
        for n in named:
            waiting[n] = waiting.get(n, 0) + 1
    sheet = (repo_root / SHEET).read_text(encoding="utf-8")
    items = re.findall(r"^- \*\*Q(\d+)[a-z]?\.?\*\*(.*)$", sheet, re.MULTILINE)
    assert items
    for number, line in items:
        said = re.findall(r"Waiting: (\d+)", line)
        if said:
            assert [int(n) for n in said] == [waiting.get(int(number), 0)], f"Q{number}"
        elif int(number) not in (11, 12):  # split into two lines, and no gap names them
            assert int(number) not in waiting, f"Q{number} does not say how many gaps wait"


def test_the_sheet_is_short_and_safe_for_a_blind_owner(repo_root: Path) -> None:
    text = (repo_root / SHEET).read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 60
    assert "If you will draw the source outlines, stop here" in text.partition("\n## ")[0]
    for transect in ("rasuwagadhi", "gyirong", "syabrubesi", "betrawati", "galchhi"):
        assert transect not in text.lower(), transect
    linked = LINK.findall(text)
    assert linked
    assert not [t for t in linked if any(name in t for name in CLOSED)]
    assert all((repo_root / SHEET.parent / t.partition("#")[0]).is_file() for t in linked)


def test_the_sheet_is_linked_from_the_page(repo_root: Path) -> None:
    assert SHEET.name in LINK.findall((repo_root / PAGE).read_text(encoding="utf-8"))
