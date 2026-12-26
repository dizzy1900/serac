"""PREM's own surface-wave velocities against the ones GDM52 prints, and the measured reference."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from serac.models.lfh.paths.correct import apply_delay, slowness_difference
from serac.models.lfh.paths.prem_modes import phase_velocity

REFERENCE = Path(__file__).parents[4] / "reports/lfh_paths/synthetic_reference.json"
#: PVEL0 in the headers of the GDM52 files, km/s: an independent mode solution of ocean PREM.
PRINTED = {
    ("rayleigh", 25.0): 3.85019,
    ("rayleigh", 60.0): 3.97306,
    ("love", 25.0): 4.23685,
    ("love", 60.0): 4.52928,
}


@pytest.mark.parametrize(("wave", "period"), list(PRINTED))
def test_modes_reproduce_the_velocity_printed_in_gdm52(wave: str, period: float) -> None:
    assert phase_velocity(wave, period, ocean=True) == pytest.approx(
        PRINTED[(wave, period)], abs=0.001
    )


def test_replacing_the_ocean_slows_love_waves_and_hardly_moves_rayleigh_waves() -> None:
    love = phase_velocity("love", 25.0, ocean=False) - phase_velocity("love", 25.0, ocean=True)
    rayleigh = phase_velocity("rayleigh", 25.0, ocean=False) - PRINTED[("rayleigh", 25.0)]
    assert love == pytest.approx(-0.124, abs=0.003)
    assert 0.0 < rayleigh < 0.01


def test_slowness_difference_recovers_a_delay_that_grows_with_distance() -> None:
    km = np.arange(700.0, 3000.0, 200.0)
    t = np.arange(1600.0)
    plain = np.stack(
        [np.cos(2 * np.pi * (t - x / 4.0) / 50.0) * np.exp(-(((t - x / 3.6) / 120.0) ** 2))
         for x in km]
    )  # fmt: skip
    late = np.stack(
        [apply_delay(row, 1.0, np.array([1.0]), np.array([0.003 * x])) for row, x in zip(
            plain, km, strict=True)]
    )  # fmt: skip
    slope, intercept, scatter = slowness_difference(late, plain, km, dt=1.0, period_s=50.0)
    assert slope == pytest.approx(0.003, abs=1e-4)
    assert abs(intercept) < 0.3
    assert scatter < 0.1


def test_committed_reference_is_the_modes_plus_the_measured_difference() -> None:
    document = json.loads(REFERENCE.read_text())
    assert document["provenance"] == "derived"
    assert len(document["rows"]) == 24
    for row in document["rows"].values():
        slope = row["prem_a_20s_minus_prem_a_5s_s_per_12_deg"] / (12 * 6371.0 * np.pi / 180.0)
        expected = 1.0 / (1.0 / row["exact_prem_without_ocean_km_s"] + slope)
        assert row["phase_velocity_km_s"] == pytest.approx(expected, abs=2e-4)
        assert row["exact_prem_with_ocean_km_s"] == pytest.approx(
            row["printed_in_gdm52_km_s"], abs=0.002
        )
