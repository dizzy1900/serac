"""Runs the solver's tests with switches of `serac.models.runout.solver_mend` on. For measuring.

    SERAC_MEND_SWITCHES='["no fall gain"]' PYTHONPATH=scripts python -m pytest \
        -p runout_mend_pytest_plugin --runxfail tests/unit/models/test_runout_solver*.py

`--runxfail` makes a case that v0.7.0 is known to miss show as failed, so that the lists of met and
missed tests can be compared before and after. With the variable unset or `[]` this does nothing.
Every run takes the reference step, which is several times slower than the compiled one. The tests
of `test_runout_solver_compiled.py` compare the two steps and mean nothing under a switch.
"""

from __future__ import annotations

import json
import os
from contextlib import ExitStack

import pytest

from serac.models.runout.solver_mend import switched

_OPEN = ExitStack()


def pytest_sessionstart(session: pytest.Session) -> None:
    names = json.loads(os.environ.get("SERAC_MEND_SWITCHES", "[]"))
    if names:
        _OPEN.enter_context(switched(*names))


def pytest_sessionfinish(session: pytest.Session) -> None:
    _OPEN.close()
