"""What the conclusions of `scripts/diagnose_lfh_v06.py` rest on. Synthetic forces only."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest


@pytest.fixture(scope="module")
def script(repo_root: Path) -> Iterator[ModuleType]:
    folder = str(repo_root / "scripts")
    sys.path.insert(0, folder)  # it imports the scripts beside it
    try:
        path = repo_root / "scripts" / "diagnose_lfh_v06.py"
        spec = importlib.util.spec_from_file_location("diagnose_lfh_v06_under_test", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(folder)


def _drawn(script: ModuleType, family: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.asarray(script.draw(family, 90.0, rng, script.CONFIG)[0])


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("family", ["straight", "drop", "gentler", "curved", "outlasts"])
def test_the_vertical_momentum_is_downward_all_the_way(
    script: ModuleType, family: str, seed: int
) -> None:
    """The physics behind `velocity` and `drop`: it holds for any path that never climbs."""
    force = _drawn(script, family, seed)
    downward = np.cumsum(force[0])
    assert downward.min() > -1e-3 * downward.max()
    read = script.candidates(force)
    assert read["velocity"] > 0 and read["drop"] > 0.99


@pytest.mark.parametrize("seed", range(5))
def test_a_late_rise_still_ends_lower(script: ModuleType, seed: int) -> None:
    assert script.candidates(_drawn(script, "rise", seed))["drop"] > 0


def test_the_old_slope_test_fails_on_a_true_slide_that_drops_first(script: ModuleType) -> None:
    reads = [script.candidates(_drawn(script, "drop", seed))["force"] for seed in range(20)]
    assert min(reads) < 0


def test_a_reversal_of_the_level_motion_alone_gets_past_the_drop(script: ModuleType) -> None:
    """Why the physical tests are not enough: the drop says nothing about the other two axes.

    A slow cycle over the 210 s window is taken from the level force alone. The momentum turns
    round, the line stays, and the vertical force does not change.
    """
    force = _drawn(script, "straight", 0)
    unit = force[1:] / np.linalg.norm(force[1:], axis=0).max()
    line = unit[:, int(np.argmax(np.linalg.norm(unit, axis=0)))]
    time = np.arange(force.shape[1]) - 30.0
    slow = np.where((time >= 0) & (time <= 210), np.sin(2 * np.pi * time / 210.0), 0.0)
    before = script.momentum_axis_bearing(force, dt=1.0)
    turned = [force - size * np.vstack([0 * slow, np.outer(line, slow)]) for size in (-0.8, 0.8)]
    back = [
        f
        for f in turned
        if script.bearing_difference(script.momentum_axis_bearing(f, dt=1.0), before) > 135
    ]
    assert len(back) == 1
    read = script.candidates(back[0])
    assert read["drop"] > 0.99
    assert read["force"] < 0


def test_reversals_are_counted_by_noise_window(script: ModuleType) -> None:
    def case(window: int, error: float) -> dict[str, object]:
        return {"event": "x", "window": window, "error": error}

    found = script.bearings([case(0, 180.0), case(0, 170.0), case(1, 2.0), case(2, 3.0)])
    assert (found["reversed"], found["windows"], found["windows_with_a_reversal"]) == (2, 3, 1)


def test_no_candidate_was_adopted(repo_root: Path) -> None:
    import json

    path = repo_root / "reports" / "m2" / "v0.6.0" / "diagnosis.json"
    verdict = json.loads(path.read_text(encoding="utf-8"))["verdict_on_the_candidates"]
    assert verdict["meets_all"] == [] and verdict["adopted"] is None
