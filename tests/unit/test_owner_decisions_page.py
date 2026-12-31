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
