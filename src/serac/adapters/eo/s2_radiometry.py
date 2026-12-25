"""Digital number to surface reflectance for Sentinel-2 L2A, from what the STAC item says.

Since processing baseline 04.00 ESA stores `DN = (reflectance + 0.1) / 0.0001`. The two archives
serac reads differ in whether that offset is still there: CDSE serves ESA's files unchanged and
states `raster:offset` on each asset; Earth Search subtracts it and says so with
`earthsearch:boa_offset_applied`, while its `raster:bands` still lists -0.1. An offset common to
two bands does not cancel in a normalised difference, so the state has to be known, not assumed.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

BOA_SCALE: Final[float] = 0.0001
BOA_OFFSET: Final[float] = -0.1
OFFSET_SINCE_BASELINE: Final[tuple[int, int]] = (4, 0)

SCALE_PARAM: Final[str] = "reflectance_scale"
OFFSET_PARAM: Final[str] = "reflectance_offset"


def _baseline(value: object) -> tuple[int, int] | None:
    major, _, minor = str(value).partition(".")
    return (int(major), int(minor or 0)) if major.isdigit() and minor.isdigit() else None


def reflectance_scaling(item: Mapping[str, Any], band: str) -> tuple[float, float] | None:
    """`(scale, offset)` with `reflectance = DN * scale + offset`, or None when not stated."""
    properties = item.get("properties", {})
    applied = properties.get("earthsearch:boa_offset_applied")
    if applied is True:
        return BOA_SCALE, 0.0
    if applied is False:
        baseline = _baseline(properties.get("s2:processing_baseline"))
        if baseline is None:
            return None
        return BOA_SCALE, BOA_OFFSET if baseline >= OFFSET_SINCE_BASELINE else 0.0
    for key, asset in item.get("assets", {}).items():
        if key.split("_")[0] == band and "raster:scale" in asset and "raster:offset" in asset:
            return float(asset["raster:scale"]), float(asset["raster:offset"])
    return None


def scaling_params(item: Mapping[str, Any], band: str) -> dict[str, float]:
    """The scaling as ledger params; empty for the class layer or when the item is silent."""
    scaling = None if band == "SCL" else reflectance_scaling(item, band)
    return {} if scaling is None else {SCALE_PARAM: scaling[0], OFFSET_PARAM: scaling[1]}


__all__ = ["OFFSET_PARAM", "SCALE_PARAM", "reflectance_scaling", "scaling_params"]
