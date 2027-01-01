"""The independent one-dimensional scheme keeps its water, and no end of its grid holds any back.

`scripts/runout_independent_1d.py` gives the arrivals that the runout solver is measured against on
beds with drops. Until 31 December 2026 its grid had no wall at the ends: water that ran back to the
upper end stayed in the first cell, up to 107 m deep, and what was left arrived late (gap 211).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest


@pytest.fixture(scope="module")
def scheme() -> ModuleType:
    """`scripts/` is not a package, so the script is loaded from its file."""
    path = Path(__file__).resolve().parents[3] / "scripts" / "runout_independent_1d.py"
    spec = importlib.util.spec_from_file_location("runout_independent_1d_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["100 m every 900 m", "12 m every 600 m", "4 m every 240 m"])
def test_the_water_stays_whole_and_none_sticks_at_an_end(scheme: ModuleType, name: str) -> None:
    flow = scheme.independent_flow(name, 30.0)
    assert np.isfinite(flow.arrival_s)
    assert flow.depth.sum() == pytest.approx(flow.released.sum(), rel=1e-12)
    assert flow.on_the_walls == 0.0
    # a cell that swallows water stands out from the one beside it
    for end, beside in ((0, 1), (-1, -2)):
        assert flow.depth[end] <= flow.depth[beside] + 1.0


def test_without_the_walls_the_water_does_stick(
    scheme: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fault that the test above would have found, on the bed where it was largest."""
    name = "100 m every 900 m"
    walled = scheme.independent_flow(name, 30.0)
    monkeypatch.setattr(scheme, "WALL_M", 0.0)
    stuck = scheme.independent_flow(name, 30.0)
    assert stuck.on_the_walls > 10.0
    assert stuck.arrival_s > 1.05 * walled.arrival_s


@pytest.mark.parametrize("downhill", [1.0, -1.0])
def test_a_wall_holds_at_either_end(scheme: ModuleType, downhill: float) -> None:
    """Water that runs down a plane into the wall, for both ends of the grid."""
    x = (np.arange(80) + 0.5) * 15.0
    bed, h, q = scheme.between_walls(
        -0.05 * downhill * x, np.where(abs(x - 600.0) < 150.0, 5.0, 0.0), np.zeros_like(x)
    )
    released = h.sum()
    for _ in range(3000):
        h, q = scheme.advance(h, q, bed, 15.0, 0.1, 0.004)
    inside = h[scheme.WALL_CELLS : -scheme.WALL_CELLS]
    assert inside.sum() == pytest.approx(released, rel=1e-12)
    assert inside[-1 if downhill > 0.0 else 0] > 1.0, "the water did not reach the wall"
    assert max(h[: scheme.WALL_CELLS].max(), h[-scheme.WALL_CELLS :].max()) == 0.0


def test_a_new_record_never_takes_the_name_of_one_made_without_a_wall(
    scheme: ModuleType, repo_root: Path
) -> None:
    folder = repo_root / "reports" / "runout"
    for kind in ("independent_1d", "grid_convergence"):
        for path in folder.glob(f"{kind}*_v*.json"):
            version = path.stem.rpartition("_v")[2]
            walled = json.loads(path.read_text("utf-8")).get("reference_has_a_wall_at_both_ends")
            assert (scheme.record_path(folder, kind, version) == path) == bool(walled), path.name
