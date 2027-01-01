"""The switches of `solver_mend.py` are off unless asked for, and leave v0.7.0 as it was.

Every bed is made up. These tests say nothing about whether a switch mends anything: that is
`reports/runout/SOLVER_MEND.md`.
"""

from __future__ import annotations

import numpy as np
import pytest
from tests.unit.models.test_runout_solver_channels import march

from serac.models.runout import solver
from serac.models.runout.solver_mend import SWITCHES, switched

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
    kept["_surface_gradient"] = solver.VoellmySolver._surface_gradient
    return kept


def test_the_default_solver_is_the_same_before_and_after_every_switch() -> None:
    before, kept = run(), functions()
    for name in SWITCHES:
        with switched("dry 0.001" if name == "dry" else name):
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
