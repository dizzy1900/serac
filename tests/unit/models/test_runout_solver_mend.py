"""The switches of `solver_mend.py` are off unless asked for, and leave v0.7.0 as it was.

Every bed is made up. These tests say nothing about whether a switch mends anything: that is
`reports/runout/SOLVER_MEND.md`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tests.unit.models.test_runout_solver_channels import march

from serac.models.runout import solver
from serac.models.runout.solver_mend import SWITCHES, bed_slopes, flow_cosine, switched

PATCHED = (
    "_bed_cos_theta", "_reconstructed_depths", "_climb_toll", "_slope_part", "_pressure_left_out",
    "_limited_slope", "_fall_gain", "_bare_step", "_hll_flux",
)  # fmt: skip


def run(dx: float = 30.0) -> np.ndarray:
    """10 m of water at 20 m/s over a 20 m drop, up a slope and onto a level floor."""
    x = (np.arange(80) + 0.5) * dx
    bed = np.where(x < 600.0, 20.0, 0.0) + np.clip((x - 1200.0) * 0.1, 0.0, 25.0)
    h = np.where((x > 120.0) & (x < 480.0), 10.0, 0.0)
    rows = np.ones((3, 1))
    result, _, _, _ = march(bed * rows, h * rows, t_end=60.0, dx=dx, hu=h * 20.0 * rows, mu=0.02)
    return np.asarray(result.final_depth)


def functions() -> dict[str, object]:
    kept: dict[str, object] = {name: getattr(solver, name) for name in PATCHED}
    kept["__init__"] = solver.VoellmySolver.__init__
    for name in ("_surface_gradient", "_ground", "_stage", "_friction", "entrainment_depth"):
        kept[name] = getattr(solver.VoellmySolver, name)
    kept["_celerity"] = solver.VoellmySolver._celerity
    return kept


def asked(name: str) -> tuple[str, ...]:
    """A switch as it can be asked for by itself: two of them need a word more."""
    if name == "dry":
        return ("dry 0.001",)
    return ("surface cosine", name) if name == "side friction" else (name,)


def test_the_default_solver_is_the_same_before_and_after_every_switch() -> None:
    before, kept = run(), functions()
    for name in SWITCHES:
        with switched(*asked(name)):
            run(60.0)
        assert functions() == kept, name
    assert run().tobytes() == before.tobytes()


def test_a_switch_is_put_back_when_a_run_fails() -> None:
    kept = functions()
    with pytest.raises(RuntimeError), switched("no fall gain", "velocity slopes", "dry 0.001"):
        raise RuntimeError
    assert functions() == kept


def test_the_plain_switch_is_the_reference_step_of_the_same_solver() -> None:
    with switched("plain"):
        plain = run()
    assert np.allclose(plain, run(), rtol=1e-9, atol=1e-12)


def test_a_switch_changes_the_run_it_is_on_for() -> None:
    with switched("no fall gain"):
        changed = run()
    assert not np.allclose(changed, run(), atol=1e-3)


def test_an_unknown_switch_is_refused() -> None:
    with pytest.raises(KeyError), switched("fitted constant"):
        pass


# --- the cosines of reports/runout/SIDE_SLOPE_PLAN.md -------------------------------------------


def _valley(sides: float = 1.0, fall: float = 0.05, dx: float = 5.0) -> tuple[Any, ...]:
    """A V along the columns that falls with them, its lowest line between two rows."""
    y, x = np.meshgrid((np.arange(24) - 11.5) * dx, np.arange(30) * dx, indexing="ij")
    bed = sides * np.abs(y) - fall * x
    return bed, np.ones(bed.shape, dtype=bool), bed_slopes(bed, np.ones(bed.shape, dtype=bool), dx)


def test_the_signed_slopes_square_to_the_cosine_of_the_solver() -> None:
    bed, mask, (rows, columns) = _valley()
    own = solver._bed_cos_theta(bed, mask, 5.0)
    assert np.array_equal(1.0 / np.sqrt(1.0 + rows * rows + columns * columns), own)
    assert own[5, 5] == pytest.approx(1.0 / np.sqrt(1.0 + 1.0 + 0.05**2))
    # beside the lowest line one of the two slopes across is level, so the side does not count
    assert own[11, 5] == pytest.approx(1.0 / np.sqrt(1.0 + 0.05**2))


def test_the_surface_cosine_under_a_sheet_and_under_a_level_surface() -> None:
    """The ground's `cos(theta)` under a sheet, the valley's under a surface level across it."""
    bed, mask, along = _valley()
    still = np.zeros_like(bed)
    own = solver._bed_cos_theta(bed, mask, 5.0)
    sheet = np.full(bed.shape, 2.0)
    k = flow_cosine("surface cosine", sheet, still, still, bed, sheet > 0.0, along, 5.0)
    assert np.allclose(k[1:-1, 1:-1], own[1:-1, 1:-1])
    # filled to a surface that is level across and falls with the valley: the sides are gone
    x = np.arange(30) * 5.0
    filled = np.maximum(40.0 - 0.05 * x - bed, 0.0)
    wet = filled > 0.02
    k = flow_cosine("surface cosine", filled, still, still, bed, wet, along, 5.0)
    inside = wet.copy()
    inside[:, [0, -1]] = False
    assert np.allclose(k[inside], 1.0 / np.sqrt(1.0 + 0.05**2))
    # a lake: no cosine at all
    lake = np.maximum(bed.min() + 30.0 - bed, 0.0)
    k = flow_cosine("surface cosine", lake, still, still, bed, lake > 0.02, along, 5.0)
    assert np.allclose(k[lake > 0.02], 1.0)


def test_the_path_cosine_is_the_grounds_along_the_velocity() -> None:
    bed, mask, along = _valley()
    h = np.full(bed.shape, 2.0)
    still, fast = np.zeros_like(bed), np.full(bed.shape, 5.0)
    down_valley = flow_cosine("path cosine", h, fast, still, bed, h > 0.0, along, 5.0)
    assert np.allclose(down_valley[:, 1:-1], 1.0 / np.sqrt(1.0 + 0.05**2))
    at_rest = flow_cosine("path cosine", h, still, still, bed, h > 0.0, along, 5.0)
    assert np.array_equal(at_rest, solver._bed_cos_theta(bed, mask, 5.0))


def test_a_sheet_on_an_open_plane_runs_the_same_with_the_surface_cosine_and_side_friction() -> None:
    """On a plane under an even sheet `k` is the ground's `cos(theta)`, so nothing may change but
    the time step, which the switches take with `k = 1`: the speeds agree to 0.1 %."""
    x = (np.arange(60) + 0.5) * 30.0
    bed = (1800.0 - x) * 0.3 * np.ones((3, 1))
    h = np.full(bed.shape, 3.0)
    runs = []
    for names in (("plain",), ("surface cosine",), ("surface cosine", "side friction")):
        with switched(*names):
            _, u, _, _ = march(bed, h, t_end=5.0, dx=30.0, mu=0.1)
        runs.append(u[1, 25:35])
    assert np.allclose(runs[0], runs[1], rtol=1e-3) and np.allclose(runs[0], runs[2], rtol=1e-3)
    assert runs[0].min() > 5.0


def test_side_friction_needs_a_cosine_and_two_cosines_are_refused() -> None:
    with pytest.raises(ValueError, match="needs"), switched("side friction"):
        pass
    with pytest.raises(ValueError, match="one of"), switched("surface cosine", "path cosine"):
        pass


# --- the record and the page of the experiments -------------------------------------------------

_REPO = Path(__file__).resolve().parents[3]
_RECORD = _REPO / "reports" / "runout" / "solver_mend_v0.7.0.json"
_PAGES = (
    _REPO / "reports" / "runout" / "SOLVER_MEND.md",
    _REPO / "reports" / "runout" / "SOLVER_MEND_PLAN.md",
    _REPO / "docs" / "adr" / "ADR-0040-whether-the-solver-can-be-mended.md",
)


def _record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(_RECORD.read_text(encoding="utf-8"))
    return found


def test_the_record_is_simulated_whole_and_names_no_machine() -> None:
    record = _record()
    assert record["provenance"] == "simulated"
    assert record["runs_that_failed"] == 0
    assert record["solver"].endswith("v0.7.0")
    text = _RECORD.read_text(encoding="utf-8")
    assert "/Users/" not in text and "/home/" not in text and "hostname" not in text


def test_both_measured_switches_miss_a_test_that_v0_7_0_meets_so_none_is_a_candidate() -> None:
    """The plan refuses a candidate that makes a met test missed. The record has to show that
    for each switch that was measured, and that nothing was frozen."""
    record = _record()
    tests = record["the solver's tests"]
    assert tests["v070 compiled"]["met_in_v0.7.0_and_missed_here"] == []
    for switch in ("no fall gain", "dry 0.001"):
        assert tests[switch]["met_in_v0.7.0_and_missed_here"], switch
    assert record["beds held back"]["status_of_the_other_setting"].startswith("not a frozen")


def test_the_pages_say_what_they_are_and_never_the_forbidden_word() -> None:
    for page in _PAGES:
        text = page.read_text(encoding="utf-8")
        assert "validated" not in text.lower(), page.name
        assert "No person has reviewed" in text or "no person has reviewed" in text, page.name
    assert "NOT r.avaflow" in _PAGES[0].read_text(encoding="utf-8")
    assert "Proposed" in _PAGES[2].read_text(encoding="utf-8")
