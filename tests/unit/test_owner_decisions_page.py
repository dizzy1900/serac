"""The page of open decisions: its links work, and it keeps apart what has to be kept apart."""

from __future__ import annotations

import re
from pathlib import Path

PAGE = Path("docs/OWNER_DECISIONS.md")
LINK = re.compile(r"\]\(([^)\s]+)\)")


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
