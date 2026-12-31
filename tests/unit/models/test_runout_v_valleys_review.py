"""What the review of ADR-0032 rests on: the drawn valleys and the filling. No flow is run."""

from __future__ import annotations

import importlib.util
import math
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest


@pytest.fixture(scope="module")
def script(repo_root: Path) -> Iterator[ModuleType]:
    folder = str(repo_root / "scripts")
    sys.path.insert(0, folder)
    try:
        path = repo_root / "scripts" / "runout_v_valleys_review.py"
        spec = importlib.util.spec_from_file_location("runout_v_valleys_review_under_test", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # dataclasses look their module up
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(folder)


@pytest.mark.parametrize(("angle", "pits"), [(0.0, False), (20.0, True), (45.0, False)])
def test_false_pits_are_where_the_rule_puts_them(
    script: ModuleType, angle: float, pits: bool
) -> None:
    side, slope = 0.5, 0.05
    assert (side * math.tan(math.radians(float(script.turn(angle)))) > slope) == pits
    v = script.flow_valley(angle, side, slope, 60.0)
    way = v.mask & (v.along > 300) & (v.along < 5400)
    deepest = float((v.filled() - v.bed)[way].max())
    assert (deepest > 0.01) == pits
    assert deepest < 0.5 * 60.0 * side


def test_the_limit_spares_a_deeper_hollow_and_fills_a_shallower_one(script: ModuleType) -> None:
    v = script.flow_valley(0.0, 0.5, 0.08, 60.0, (14.25, 200.0, 1400.0))
    full = v.filled()
    assert float((full - v.bed)[v.mask].max()) > 5.0
    assert np.array_equal(v.filled(0.0), v.bed)
    assert np.array_equal(v.filled(15.0), full)
