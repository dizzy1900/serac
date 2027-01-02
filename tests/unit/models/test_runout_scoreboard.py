"""The switches of the solver candidate and the scoreboard that judges it.

Plan: `reports/runout/CANDIDATE_PLAN.md`. The switches are experiments of
`serac.models.runout.solver_mend`, off unless asked for; nothing here is a solver version.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

from serac.models.runout import solver, solver_mend
from serac.models.runout.solver_mend import SWITCHES, switched

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

NEW = ("carried momentum", "steady slopes", "slopes beside rest")


def test_the_new_switches_are_named_and_off() -> None:
    kept = solver._hll_flux, solver._limited_slope, solver._slope_part
    assert all(name in SWITCHES for name in NEW)
    with switched(*NEW):
        assert solver._hll_flux is not kept[0]
        assert solver._limited_slope is not kept[1]
    assert (solver._hll_flux, solver._limited_slope, solver._slope_part) == kept


def test_the_steady_slope_is_minmod_where_five_cells_rise_and_nothing_elsewhere() -> None:
    wet = np.ones((1, 9), dtype=bool)
    ramp = np.array([[0.0, 1.0, 3.0, 4.0, 6.0, 9.0, 10.0, 12.0, 13.0]])
    steady, minmod = solver_mend._steady(ramp, wet, 1), solver._limited_slope(ramp, wet, 1)
    assert np.array_equal(steady[0, 2:-2], minmod[0, 2:-2])
    assert not steady[0, :2].any() and not steady[0, -2:].any()  # no five cells in a row there
    zigzag = np.array([[0.0, 1.0, 0.5, 2.0, 1.5, 3.0, 2.5, 4.0, 3.5]])
    assert not solver_mend._steady(zigzag, wet, 1).any()
    # one cell out of line takes the slope from the two cells on either side of the kink
    kinked = ramp.copy()
    kinked[0, 4] = 3.5
    found = solver_mend._steady(kinked, wet, 1)
    assert not found[0, 2:6].any() and found[0, 6] > 0.0
    # and along the other axis it is the same
    assert np.array_equal(solver_mend._steady(ramp.T.copy(), wet.T.copy(), 0), steady.T)


def test_a_cell_that_is_not_wet_takes_the_steady_slope_from_two_cells_either_side() -> None:
    ramp = np.arange(9.0)[None, :]
    wet = np.ones((1, 9), dtype=bool)
    wet[0, 0] = False
    found = solver_mend._steady(ramp, wet, 1)
    assert not found[0, :3].any() and found[0, 3] == 1.0


@pytest.mark.parametrize("un", [-9.0, -1.0, 0.0, 1.0, 9.0])
def test_carried_momentum_takes_the_momentum_along_a_face_from_the_side_the_water_leaves(
    un: float,
) -> None:
    one = np.ones((1, 1))
    state = (3.0 * one, un * one, 4.0 * one, 5.0 * one, 2.0 * one, un * one, -7.0 * one, 4.0 * one)
    plain = solver._hll_flux(*state)
    with switched("carried momentum"):
        carried = solver._hll_flux(*state)
    assert all(np.array_equal(a, b) for a, b in zip(plain[:2], carried[:2], strict=True))
    assert np.array_equal(plain[3], carried[3])
    along = 4.0 if float(plain[0][0, 0]) >= 0.0 else -7.0
    assert float(carried[2][0, 0]) == float(plain[0][0, 0]) * along


def test_carried_momentum_changes_nothing_where_both_sides_move_alike() -> None:
    one = np.ones((2, 3))
    state = (3.0 * one, 2.0 * one, 4.0 * one, 5.0 * one, 2.5 * one, 2.0 * one, 4.0 * one, 4.5 * one)
    plain = solver._hll_flux(*state)
    with switched("carried momentum"):
        carried = solver._hll_flux(*state)
    assert np.allclose(plain[2], carried[2], rtol=1e-14)
