"""What the conclusions of `scripts/diagnose_lfh_v05.py` rest on. Synthetic forces only."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.acceptance import bearing_difference
from serac.models.lfh.config import config_for_version

CONFIG = config_for_version("0.4.0")
PUSH_DEG = 40.0  # the force on the ground; the slide runs the other way, to 220


@pytest.fixture(scope="module")
def script(repo_root: Path) -> Iterator[ModuleType]:
    folder = str(repo_root / "scripts")
    sys.path.insert(0, folder)  # it imports the acceptance scripts beside it
    try:
        path = repo_root / "scripts" / "diagnose_lfh_v05.py"
        spec = importlib.util.spec_from_file_location("diagnose_lfh_v05_under_test", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # dataclasses look their module up
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(folder)


def _force(script: ModuleType, path: tuple[float, float], kind: str = "asym") -> np.ndarray:
    unit = v04.shaped_force(kind, 90.0, 1.0, PUSH_DEG, CONFIG)
    return np.asarray(script.slide(unit, PUSH_DEG, path)[:, :: script.STRIDE])


@pytest.mark.parametrize("kind", v04.SHAPES)
@pytest.mark.parametrize("path", [(0.25, 0.25), (0.5, 0.5), (0.7, 0.0), (0.7, -0.2)])
def test_a_slide_that_goes_down_passes_the_slope_test(
    script: ModuleType, path: tuple[float, float], kind: str
) -> None:
    force = _force(script, path, kind)
    assert script.downhill_cosine(force) > 0.2
    assert bearing_difference(script.downhill_bearing(force), PUSH_DEG + 180.0) < 1.0


def test_the_synthetic_slides_of_0_4_0_go_uphill(script: ModuleType) -> None:
    """Known gap 115. Pinned, because the 0.4.0 records depend on it."""
    force = v04.shaped_force("sine", 90.0, 1.0, PUSH_DEG, CONFIG)[:, :: script.STRIDE]
    assert script.downhill_cosine(force) == pytest.approx(-1.0, abs=1e-6)


def test_a_reversed_force_fails_the_slope_test(script: ModuleType) -> None:
    """Take away a slow cycle that turns the momentum round, and leave the line alone."""
    force = _force(script, (0.5, 0.5), "sine")
    time = np.arange(script.FULL) / (script.FULL - 1)
    line = force[:, [int(np.argmax(np.abs(force[1])))]]
    slow = force - 0.9 * line * np.sin(2 * np.pi * time) * np.sign(line[1])
    turned = slow if script.downhill_cosine(slow) < 0 else force - (slow - force)
    assert script.downhill_cosine(turned) < -0.9
    assert bearing_difference(script.downhill_bearing(turned), PUSH_DEG + 180.0) < 1.0


@pytest.mark.parametrize("window", ["300", "240", "210", "180", "120"])
def test_a_force_stays_in_its_window_and_sums_to_zero(script: ModuleType, window: str) -> None:
    basis = script.constraint_basis(script.WINDOWS[window])
    forces = basis.reshape(3, script.FULL, -1)
    first, n = script.span(script.WINDOWS[window])
    outside = np.r_[0 : first + 1, first + n - 1 : script.FULL]
    assert np.all(forces[:, outside] == 0.0)
    assert np.allclose(forces.sum(axis=1), 0.0)
