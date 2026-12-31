"""Every new computed run says what is known to be wrong with M2's bearing, force and mass."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from serac.domain.force_history import MassEstimate
from serac.models.lfh import pipeline
from serac.models.lfh.config import LFH_CONFIG_VERSION, REPAIRED_CONFIG_VERSION, config_for_version

N = 4


def _history(version: str, notes: list[str]) -> Any:
    """SYNTHETIC. The last step of a run, on made-up numbers; no inversion is made."""
    three = [1.0, 2.0, 3.0]
    envelope = tuple(np.full((3, N), v) for v in (1.0, 2.0, 3.0))
    draws = SimpleNamespace(
        envelope=lambda: envelope,
        peak_force_n=three,
        impulse_ns=three,
        duration_s=three,
        energy_duration_s=three,
        azimuth_deg=three,
        n_draws=3,
    )
    node = SimpleNamespace(latitude=1.0, longitude=2.0, depth_m=0.0)
    parts: dict[str, Any] = {
        "target": SimpleNamespace(
            origin_utc=datetime(2000, 1, 1, tzinfo=UTC), event_id=None, target_id="fictional"
        ),
        "channels": [],
        "geometry": SimpleNamespace(azimuthal_gap_deg=90.0, describe=lambda: "fictional geometry"),
        "grid": SimpleNamespace(
            best=SimpleNamespace(location=node),
            nodes=[node],
            variance_reduction=0.5,
            uncertainty_radius_km=lambda: 2.0,
        ),
        "final": SimpleNamespace(lambda_value=1.0),
        "draws": draws,
        "mass": MassEstimate(
            mass_kg_p05=1.0,
            mass_kg_p50=2.0,
            mass_kg_p95=3.0,
            method="impulse_over_velocity",
            assumptions=["SYNTHETIC"],
        ),
        "weights": {},
        "cache": SimpleNamespace(used_sha256=["0" * 64]),
        "screening": None,
    }
    return pipeline._assemble(config=config_for_version(version), notes=notes, **parts)


@pytest.mark.parametrize("version", [LFH_CONFIG_VERSION, REPAIRED_CONFIG_VERSION])
def test_a_computed_run_states_its_known_limits(version: str) -> None:
    history = _history(version, ["x" * 9000])  # long notes are cut at the end, the limits are not
    assert history.status == "computed"
    assert pipeline.KNOWN_LIMITS in (history.notes or "")
    for gap in ("101", "102", "130", "131"):
        assert gap in pipeline.KNOWN_LIMITS
