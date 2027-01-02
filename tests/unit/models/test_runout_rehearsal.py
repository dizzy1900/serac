"""The made-up valley of the dress rehearsal, and the script that puts it into a scratch copy.

SYNTHETIC ground. No flow is computed here, and no bed is built: that takes half a minute.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from serac.models.runout.design_v2 import BLOCKS


@pytest.fixture(scope="module")
def script() -> Iterator[ModuleType]:
    path = Path(__file__).resolve().parents[3] / "scripts" / "runout_rehearsal.py"
    spec = importlib.util.spec_from_file_location("runout_rehearsal", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("made_up_valley", None)


@pytest.fixture(scope="module")
def made_up(script: ModuleType) -> ModuleType:
    found: ModuleType = script.load(script.ROOT / script.FIXTURE / "made_up_valley.py", "made_up")
    return found


def test_every_edit_still_fits_the_source(script: ModuleType, made_up: ModuleType) -> None:
    hashes = dict.fromkeys(("60", "30", "map"), "0" * 64)
    for name, old, new in script.edits(made_up, hashes):
        text = (script.ROOT / script.RUNOUT / name).read_text(encoding="utf-8")
        assert text.count(old) == 1, (name, old)
        assert script._once(text, old, new, name) != text


def test_the_scratch_copy_has_few_members_in_every_block(script: ModuleType) -> None:
    text = (script.ROOT / script.RUNOUT / "design_v2.py").read_text(encoding="utf-8")
    assert {b.name for b in BLOCKS} == set(script.SIZES)
    assert {b.name: b.size for b in BLOCKS} == {k: v[0] for k, v in script.SIZES.items()}
    made = script.smaller_blocks(text)
    assert sum(a != b for a, b in zip(text.split("\n"), made.split("\n"), strict=True)) == 9


def test_the_valley_has_the_size_of_the_corridor_and_lies_nowhere_near_it(
    made_up: ModuleType,
) -> None:
    grid = made_up.grid()
    assert grid.width * grid.height == 4_812_210
    assert np.hypot(*np.diff(made_up.course(), axis=0).T).sum() == pytest.approx(1.0e5, abs=1.0)
    assert grid.epsg == 32631 and "synthetic" in made_up.SAID.lower()
    assert "made-up" in made_up.AOI_ID and "made-up" in made_up.BED_NAME


def test_the_draft_amendment_says_that_it_is_made_up(script: ModuleType) -> None:
    text = (script.ROOT / script.FIXTURE / "amendment-made-up-valley.md").read_text("utf-8")
    assert text.startswith("# MADE UP") and re.search(r"^### Amendment .*MADE UP", text, re.M)
    assert not (script.ROOT / "reports/runout_v2/drafts/amendment-made-up-valley.md").exists()


def test_nothing_is_staged_inside_the_repository(script: ModuleType) -> None:
    with pytest.raises(SystemExit, match="outside"):
        script.stage(script.ROOT / "rehearsal-copy")
