"""The depth limit that the revision of ADR-0032 sets, against drawn beds. No flow is run."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
from scipy.ndimage import label


@pytest.fixture(scope="module")
def script(repo_root: Path) -> ModuleType:
    path = repo_root / "scripts" / "runout_pit_depth_limit.py"
    spec = importlib.util.spec_from_file_location("runout_pit_depth_limit_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_quarter_of_a_cell_is_exact_for_equal_sides_and_low_for_others(
    script: ModuleType,
) -> None:
    assert script.exact_for_means(0.6, 0.6) == pytest.approx(script.limit(0.6, 1.0, averaged=True))
    for low, high in ((0.2, 0.3), (0.2, 0.8), (0.3, 1.4)):
        assert script.exact_for_means(low, high) == script.exact_for_means(high, low)
        quarter = script.limit(float(script.harmonic(low, high)), 1.0, averaged=True)
        assert quarter < script.exact_for_means(low, high) < 1.35 * quarter


def test_a_slope_that_falls_away_on_one_side_has_no_steepness(script: ModuleType) -> None:
    assert script.harmonic(0.5, -0.1) == 0.0


@pytest.mark.parametrize("averaged", [False, True])
@pytest.mark.parametrize("angle", [4.0, 13.0, 41.0])
def test_false_pits_stay_under_the_limit_read_from_the_heights(
    script: ModuleType, averaged: bool, angle: float
) -> None:
    bed, mask, along = script.draw(angle, 0.004, (0.5, 0.5), 0.3, averaged=averaged)
    depth = np.where(mask & (along > 4) & (along < 50), script.fill(bed, mask, along) - bed, 0.0)
    names, count = label(depth > 1e-6, np.ones((3, 3)))
    assert count > 0
    for k in range(1, count + 1):
        steepness = script.read_steepness(bed, names == k)
        assert 0.8 * 0.5 < steepness < 1.01 * 0.5
        assert depth[names == k].max() < script.limit(steepness, 1.0, averaged=averaged)
