"""Which runs of the repeated timing count (D21 of the benchmark's amendments)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def quiet(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import runout_benchmark_cost_quiet

    yield runout_benchmark_cost_quiet
    for name in ("runout_benchmark_cost_quiet", "runout_benchmark_cost"):
        sys.modules.pop(name, None)


def test_a_run_counts_only_if_the_machine_was_quiet_on_both_sides(quiet) -> None:  # type: ignore[no-untyped-def]
    assert quiet.is_quiet(0.060, 0.067)
    assert not quiet.is_quiet(0.060, 0.068)
    assert not quiet.is_quiet(0.068, 0.060)


def test_the_bound_is_the_registered_one(quiet) -> None:  # type: ignore[no-untyped-def]
    text = (ROOT / "reports/runout_benchmark/AMENDMENTS.md").read_text(encoding="utf-8")
    assert f"at most **{quiet.QUIET_S} s** both times" in text


def test_a_run_that_does_not_count_is_made_again_and_no_cost_is_shown(  # type: ignore[no-untyped-def]
    quiet, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cost = quiet.cost
    one = next(iter(cost.SHAPES_OF))
    monkeypatch.setattr(cost, "SHAPES_OF", {one: cost.SHAPES_OF[one]})
    monkeypatch.setattr(cost, "SHAPES", ("confined",))
    monkeypatch.setattr(cost, "MEMBERS", {"confined": (1, 0, 0)})
    monkeypatch.setattr(cost, "small_site", lambda root: (None, None))

    class Ground:
        bed = quiet.cost.np.zeros((2, 2))
        cell_m = 60.0

    monkeypatch.setattr(cost, "valley", lambda *a: Ground())
    # one call to load the code, then five small runs before and after each of two attempts
    small = iter([0.06] + [0.06] * 5 + [0.09] * 5 + [0.06] * 10)
    monkeypatch.setattr(cost, "yardstick", lambda *a: next(small))
    times = iter([777.125, 888.25])
    monkeypatch.setattr(cost, "measure_one", lambda *a: {"processor_s": next(times), "curve": []})
    monkeypatch.setattr(sys, "argv", ["x", "--repo", str(ROOT), "--work", str(tmp_path)])
    quiet.main()
    (kept,) = tmp_path.glob("*_x*_*.json")
    assert '"processor_s": 888.25' in kept.read_text(encoding="utf-8")
    (refused,) = (tmp_path / "not_quiet").iterdir()
    assert '"processor_s": 777.125' in refused.read_text(encoding="utf-8")
    shown = capsys.readouterr().out
    assert "888" not in shown and "777" not in shown and "1 not" in shown
