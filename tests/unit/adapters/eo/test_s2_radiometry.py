"""What the STAC item says about the Sentinel-2 L2A reflectance offset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from serac.adapters.eo.s2_radiometry import reflectance_scaling


def test_real_items_from_both_sources(fixtures_dir: Path) -> None:
    page = json.loads(
        (fixtures_dir / "cdse/chamoli_s2_search_2021-02.json").read_text(encoding="utf-8")
    )
    assert reflectance_scaling(page["features"][0], "B11") == (0.0001, -0.1)
    scene = fixtures_dir / "sentinel2/chamoli-rishiganga/S2B_44RLU_20210131_1_L2A/item.json"
    item = json.loads(scene.read_text(encoding="utf-8"))
    assert item["assets"]["green"]["raster:bands"][0]["offset"] == -0.1  # the trap
    assert reflectance_scaling(item, "B03") == (0.0001, 0.0)


@pytest.mark.parametrize(
    ("properties", "expected"),
    [
        ({"earthsearch:boa_offset_applied": True, "s2:processing_baseline": "05.00"}, 0.0),
        # Not applied because baseline 02.14 never had one.
        ({"earthsearch:boa_offset_applied": False, "s2:processing_baseline": "02.14"}, 0.0),
        ({"earthsearch:boa_offset_applied": False, "s2:processing_baseline": "04.00"}, -0.1),
        ({"earthsearch:boa_offset_applied": False}, None),
        ({"s2:processing_baseline": "05.00"}, None),
        ({}, None),
    ],
)
def test_earth_search_flag_and_baseline(properties: dict[str, Any], expected: float | None) -> None:
    scaling = reflectance_scaling({"properties": properties, "assets": {}}, "B03")
    assert (None if scaling is None else scaling[1]) == expected
