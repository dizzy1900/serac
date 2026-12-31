"""`docs/EVENT_LIBRARY.md` describes the records as they are.

Its table of the records is written by hand. It fell behind them: four records had gained sources,
three `best` values had been changed or withdrawn, and a flag was shown as `false` that holds `null`.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from serac.domain.common import SourceKind

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC = (REPO_ROOT / "docs" / "EVENT_LIBRARY.md").read_text(encoding="utf-8")
RECORDS = sorted((REPO_ROOT / "data" / "events").glob("*.json"))
COLUMNS = (
    "source_elevation_m",
    "fall_height_m",
    "source_volume_m3",
    "runout_km",
    "peak_velocity_ms",
    "fatalities",
)
TIMES, DASH = "\N{MULTIPLICATION SIGN}", "\N{EN DASH}"  # as the page writes them
NUMBER = rf"([\d,.]+)(\s*{TIMES}\s*10⁶)?"


def _row(record: str) -> list[str]:
    """The cells after the name in the first table that has a row for `record`."""
    line = next(li for li in DOC.splitlines() if li.startswith(f"| `{record}` |"))
    return [cell.strip() for cell in line.strip("|").split("|")][1:]


def _value(match: re.Match[str]) -> float:
    return float(match.group(1).rstrip(",.").replace(",", "")) * (1e6 if match.group(2) else 1.0)


@pytest.mark.parametrize("path", RECORDS, ids=lambda p: p.stem)
def test_the_table_row_matches_the_record(path: Path) -> None:
    record: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    _role, sources, *cells = _row(path.stem)
    listed = {kind: int(n) for kind, n in re.findall(rf"(\w+) {TIMES} (\d+)", sources)}
    assert listed == dict(Counter(s["kind"] for s in record["sources"]))
    for column, cell in zip(COLUMNS, cells, strict=True):
        held = record[column]
        assert ("null" in cell) == (held is None), f"{column}: {cell!r}"
        if held is None:
            continue
        best = re.search(r"best " + NUMBER, cell)
        shown = _value(best) if best else None
        assert shown == pytest.approx(held["best"]), f"{column}: {cell!r}"
        unit = 1e6 if "10⁶" in cell else 1.0
        first = re.match(rf"([\d,.]+)(?:{DASH}([\d,.]+))?", cell)
        assert first is not None, f"{column}: {cell!r}"
        low, high = first.group(1), first.group(2) or first.group(1)
        for text, bound in ((low, held["low"]), (high, held["high"])):
            assert float(text.replace(",", "")) * unit == pytest.approx(bound), (
                f"{column}: {cell!r}"
            )


def test_the_page_names_every_source_kind() -> None:
    row = next(li for li in DOC.splitlines() if li.startswith("| `kind` |"))
    assert not [kind.value for kind in SourceKind if f"`{kind.value}`" not in row]


def test_the_flags_are_described_as_nullable() -> None:
    assert "plain booleans" not in re.sub(r"\s+", " ", DOC).replace("were plain booleans once", "")
    assert "non-nullable booleans" not in DOC
