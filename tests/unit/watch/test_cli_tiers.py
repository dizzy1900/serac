"""`serac watch tiers` must not let an unmeasured slope pass for a safe one (gap 37)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner

from serac import cli_watch
from serac.models.watch import backtest


def _row(unit: str, tier: str) -> dict[str, Any]:
    blind = tier == "insufficient_data"
    return {
        "unit_id": unit,
        "tier": tier,
        "score": float("-inf") if blind else 1.0,
        "velocity": None if blind else 4.0,
        "n_samples": 0 if blind else 40,
        "reason": "low_coherence" if blind else None,
        "clear_fraction": 1.0,
        "last_value": None,
        "restarted": None,
        "scored_at": "2020-01-01",
    }


def _printed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, rows: list[dict[str, Any]], *extra: str
) -> str:
    monkeypatch.setattr(backtest, "tier_table", lambda **_: rows)
    monkeypatch.setattr(cli_watch, "console", Console(width=250))
    result = CliRunner().invoke(
        cli_watch.app, ["tiers", "--aoi", "x", "--data-dir", str(tmp_path), *extra]
    )
    assert result.exit_code == 0, result.output
    return result.output


def test_slopes_nobody_measured_are_counted_before_the_table_even_when_it_cuts_them_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rows = [_row("su-1", "quiet"), _row("su-2", "quiet")]
    rows += [_row(f"su-{i}", "insufficient_data") for i in range(3, 6)]
    text = _printed(monkeypatch, tmp_path, rows, "--limit", "2")
    assert "su-3" not in text
    notice = text.index("3 of 5 slopes are NOT WATCHED")
    assert notice < text.index("su-1")
    assert "no sign that they are safe" in text
    assert "3 more slopes are not in this table: 3 insufficient_data." in text


def test_a_slope_nobody_measured_says_so_in_its_own_row(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    text = _printed(monkeypatch, tmp_path, [_row("su-9", "insufficient_data")])
    row = next(line for line in text.splitlines() if "su-9" in line)
    assert "NOT WATCHED" in row
    assert "low_coherence" in row


def test_an_empty_table_is_not_an_all_clear(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert "not an all-clear" in _printed(monkeypatch, tmp_path, [])


def test_the_contract_page_tells_other_programs_the_same() -> None:
    page = (Path(__file__).parents[3] / "contracts" / "README.md").read_text(encoding="utf-8")
    assert "**`insufficient_data` is not an all-clear.**" in page
