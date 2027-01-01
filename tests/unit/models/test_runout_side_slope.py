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
