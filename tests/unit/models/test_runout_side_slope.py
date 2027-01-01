"""The programs and the record of `reports/runout/SIDE_SLOPE_PLAN.md`.

Every section and bed is made up. These tests say that the programs do what they say and that the
pages hold what the records hold. They do not say which factor on gravity is right.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "scripts"))

import runout_side_slope as runs  # noqa: E402
import runout_side_slope_exact as exact  # noqa: E402

# --- the program for the full equations ----------------------------------------------------------


def test_waves_in_a_rectangle_run_at_the_exact_speed_of_water_of_any_depth() -> None:
    found = exact.wave_speeds("rectangle 120 m", 40.0, (3000.0, 300.0, 150.0), across=40, down=24)
    for row in found["waves"]:
        k = 2.0 * math.pi / row["wavelength_m"]
        assert row["speed_m_s"] == pytest.approx(
            math.sqrt(9.81 * math.tanh(k * 40.0) / k), rel=2e-3
        )


@pytest.mark.parametrize("name", ["V, sides 1.0", "V, sides 0.3", "parabola"])
def test_a_long_wave_in_a_canal_runs_at_the_root_of_g_times_area_over_width(name: str) -> None:
    """Whatever the sides: in a V it is `sqrt(g H / 2)` at 45 degrees and at 17."""
    found = exact.wave_speeds(name, 40.0, (12000.0,), across=64, down=20)
    power = exact.SECTIONS[name][1]
    assert found["long_wave_speed_sqrt_gA_over_B_m_s"] == pytest.approx(
        math.sqrt(9.81 * 40.0 / power), rel=2e-3
    )
    assert found["waves"][0]["over_long_wave_speed"] == pytest.approx(1.0, abs=2e-3)


def test_a_stiff_fluid_in_a_v_moves_at_the_speed_of_the_balance_over_the_section() -> None:
    """The weight along the valley against Voellmy's law on the wetted bed: the area over the
    wetted perimeter stands where the depth stands on a flat floor."""
    found = exact.steady_flow("V, sides 1.0", 24.0, 0.05, 0.0, 800.0, 1.0e5, across=40)
    sin_a = 0.05 / math.hypot(1.0, 0.05)
    radius = 24.0 / 2.0 / math.sqrt(2.0)
    assert found["hydraulic_radius_m"] == pytest.approx(radius, rel=1e-3)
    assert found["mean_speed_m_s"] == pytest.approx(math.sqrt(800.0 * radius * sin_a), rel=2e-3)
    assert found["drive_over_weight_along_valley"] == pytest.approx(1.0, abs=1e-6)


# --- the runs ------------------------------------------------------------------------------------


def test_filling_takes_a_pit_to_its_lip_and_leaves_a_slope_alone() -> None:
    rows, cols = np.meshgrid(np.arange(9.0), np.arange(12.0), indexing="ij")
    slope = 20.0 - cols + 0.0 * rows
    mask = np.ones(slope.shape, dtype=bool)
    assert np.array_equal(runs.filled(slope, mask), slope)
    pit = slope.copy()
    pit[4, 5] -= 3.0
    assert np.array_equal(runs.filled(pit, mask), np.where(pit < slope, slope[4, 6], slope))


def test_every_planned_run_has_its_own_name_and_the_first_form_has_no_switch() -> None:
    planned = runs.jobs()
    assert len({runs.key(job) for job in planned}) == len(planned)
    assert runs.FORMS["v0.7.0"] == ()
    assert not any("Langtang" in json.dumps(job) for job in planned)


def test_the_canal_holds_the_section_about_a_face_between_two_rows() -> None:
    bed, x, away = runs.canal("V, sides 1.0", 7.5, 600.0)
    assert np.array_equal(bed, bed[::-1]) and bed.shape[1] == 80 == len(x)
    assert away.min() == 3.75 and bed.min() == 3.75


# --- the records and the pages -------------------------------------------------------------------

_RECORD = _REPO / "reports" / "runout" / "side_slope_v0.7.0.json"
_EXACT = _REPO / "reports" / "runout" / "side_slope_exact.json"


def _record() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(_RECORD.read_text(encoding="utf-8"))
    return found


def test_the_records_say_what_they_are_and_name_no_machine() -> None:
    for path in (_RECORD, _EXACT):
        text = path.read_text(encoding="utf-8")
        assert "NOT r.avaflow" in text and "no person has reviewed" in text, path.name
        assert "/Users/" not in text and "/home/" not in text and "hostname" not in text
        assert "Langtang arrival" not in text or "no Langtang arrival" in text
    record = _record()
    assert record["provenance"] == "simulated" and record["solver"].endswith("v0.7.0")
    assert record["runs_missing"] == 0 and record["runs_that_failed"] == 0
    assert record["runs_planned"] == len(runs.jobs()) == len(record["runs"])


def test_the_compiled_step_and_the_reference_step_give_the_same_in_every_exact_case() -> None:
    """Every switch runs the reference step, so it has to be the solver that ships."""
    found: dict[str, dict[str, Any]] = {}
    for row in _record()["runs"]:
        if row["kind"] != "valley":
            form = next(a for a in row["args"] if a in runs.FORMS)
            rest = json.dumps([a for a in row["args"] if a != form])
            found.setdefault(row["kind"] + rest, {})[form] = row
    compared = 0
    for both in found.values():
        if "v0.7.0" in both and "v0.7.0, reference step" in both:
            for name, value in both["v0.7.0"].items():
                if isinstance(value, float) and name != "took_s":
                    assert value == pytest.approx(
                        both["v0.7.0, reference step"][name], rel=1e-6, abs=1e-6
                    ), name
                    compared += 1
    assert compared > 300


# --- added after the independent check -----------------------------------------------------------


def test_the_surface_cosine_keeps_the_drive_of_a_filled_v_across_the_grid() -> None:
    """Through whole steps, not the factor alone: v0.7.0 loses over a tenth of `g sin(alpha)`."""
    old = runs.across(36.0, 45.0, 30.0, "v0.7.0")
    new = runs.across(36.0, 45.0, 30.0, "surface cosine")
    assert old["error"] < -0.10
    assert abs(new["error"]) < 0.01


def test_side_friction_slows_a_slug_between_steep_sides() -> None:
    """The switch has to do something where there are sides; on a plane it does nothing."""
    without = runs.slug("V, sides 1.0", 15.0, "surface cosine", 0.03, 1000.0, 30.0)
    with_it = runs.slug("V, sides 1.0", 15.0, "surface cosine, side friction", 0.03, 1000.0, 30.0)
    assert with_it["speed_m_s"] < 0.99 * without["speed_m_s"]


def test_the_valleys_arrive_at_the_same_time_by_either_step() -> None:
    arrivals = {
        json.dumps(row["args"]): row["arrival_s"]
        for row in _record()["runs"]
        if row["kind"] == "valley"
    }
    compared = 0
    for row in _record()["runs"]:
        if row["kind"] == "valley" and row["args"][3] == "v0.7.0, reference step":
            twin = json.dumps([*row["args"][:3], "v0.7.0", row["args"][4]])
            assert arrivals[twin] == row["arrival_s"]
            compared += 1
    assert compared == 16


def _per_cent(value: float, digits: int) -> str:
    text = f"{100.0 * value:+.{digits}f}"
    return text[1:] if float(text) == 0.0 else text


def test_the_pages_hold_what_the_record_holds() -> None:
    """The two tables added after the check, row by row, and what every page has to say."""
    page = (_REPO / "reports" / "runout" / "SIDE_SLOPE.md").read_text(encoding="utf-8")
    record = _record()
    drive = {tuple(row["args"]): row["error"] for row in record["runs"] if row["kind"] == "across"}
    assert len(drive) == 72
    for (depth, _, dx, form), _ in drive.items():
        cells = " | ".join(_per_cent(drive[(depth, a, dx, form)], 1) for a in runs.ANGLES)
        name = form if form == "v0.7.0" else f"`{form}`"
        assert f"| {name} | {cells} |" in page, (depth, dx, form)
    arrival = {
        tuple(row["args"]): row["arrival_s"] for row in record["runs"] if row["kind"] == "valley"
    }
    deep = [key for key in arrival if key[0] == runs.DEEP and key[3] == "v0.7.0"]
    assert len(deep) == 9
    for name, angle, dx, _, fill in deep:
        old = arrival[(name, angle, dx, "v0.7.0", fill)]
        new = arrival[(name, angle, dx, "surface cosine", fill)]
        both = arrival[(name, angle, dx, "surface cosine, side friction", fill)]
        row = (
            f"| {dx:g} m | {angle:g} | {old:.0f} | {new:.0f} | {both:.0f} "
            f"| {100 * (new / old - 1):+.0f} | {100 * (both / old - 1):+.0f} |"
        )
        assert row in page, row
    tests = record["the solver's tests"]["settings"]
    for setting, met in (("surface cosine", 498), ("no cosine", 478), ("v070 reference", 497)):
        assert tests[setting]["met"] == met and f"| {met} | {535 - met} |" in page
    assert f"{record['runs_planned']} runs of the solver" in page
    adr = (_REPO / "docs" / "adr" / "ADR-0042-steep-sides-and-the-factor-on-gravity.md").read_text(
        encoding="utf-8"
    )
    plan = (_REPO / "reports" / "runout" / "SIDE_SLOPE_PLAN.md").read_text(encoding="utf-8")
    assert "Status: **Proposed.**" in adr
    for text in (page, adr, plan):
        assert "validated" not in text.lower()
        assert "o person has reviewed" in " ".join(text.split())
        assert "not r.avaflow" in text.lower()
