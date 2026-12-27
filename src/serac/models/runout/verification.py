"""What a stored calibration report says about whether its library may be used.

The report holds counts and the regions they should lie in, and no verdict. The forecaster judges
them here each time it loads a library, because amendment 2 says what follows from a failure: after
a first failure one more block may be run, and if that fails too the library is not used.

`serac.validation.runout_v2` judges the same report with code of its own, after working every number
in it out again.

`reports/runout_v2/PREREGISTRATION.md`, section 4 and amendments 2 and 10.
"""

from __future__ import annotations

from typing import Any

from serac.models.runout.calibration_page import FOLD_MISSES_ACCEPTED
from serac.models.runout.design_v2 import ENOUGH_ARRIVED

COVERAGE_ACCEPTED = (0.85, 0.95)
"""G-cov's two-sided region. The gate has its own."""

NOT_VERIFIED = "no fresh members have been compared with this ensemble"
REPORT_MISSING = "fresh members were run, and the report of the comparison is missing"


def _inside(count: float, region: Any) -> bool:
    return bool(region[0] <= count <= region[1])


def fresh_disagreements(block: dict[str, Any]) -> list[str]:
    """G-ver and G-twin: the transects at which one block of fresh members fails either."""
    out = []
    for row in block["rows"]:
        if row["population"] != "all":
            continue
        new = row["verification"]
        misses = new["miss_region"]
        fine = _inside(new["arrived"], new["arrived_region"]) and (
            misses is None
            or (_inside(new["below_low"], misses) and _inside(new["above_high"], misses))
        )
        if not fine:
            out.append(f"{row['transect']} (G-ver)")
    out += [
        f"{row['transect']} (G-ver)"
        for row in block["unreached"]
        if not _inside(row["arrived"], row["arrived_region"])
    ]
    for twin in block["twins"]:
        none, region = twin["no_member_arrives"], twin["miss_region"]
        if region is None or not all(
            _inside(twin[side] + none, region) for side in ("below_low", "above_high")
        ):
            out.append(f"{twin['transect']} (G-twin)")
    return out


def uncovered(report: dict[str, Any]) -> list[str]:
    """G-cov: the transects where the library's own folds miss a side too often, or too rarely."""
    out = []
    for row in report["rows"]:
        if row["population"] != "all" or row["arrived"] < ENOUGH_ARRIVED:
            continue
        folds = row["folds"]
        low, high = (folds[side] / folds["arrived"] for side in ("below_low", "above_high"))
        if not (
            _inside(1.0 - low - high, COVERAGE_ACCEPTED)
            and _inside(low, FOLD_MISSES_ACCEPTED)
            and _inside(high, FOLD_MISSES_ACCEPTED)
        ):
            out.append(row["transect"])
    return out


def not_to_be_used(report: dict[str, Any]) -> list[str]:
    """Where the second block fails too. Not empty means that the library is not used."""
    second = report["second"]
    return [] if second is None else fresh_disagreements(second)


def verification_shortfalls(report: dict[str, Any] | None) -> list[str]:
    """What a forecast has to say about how its library was checked."""
    if report is None:
        return [NOT_VERIFIED]
    out = []
    if first := fresh_disagreements(report):
        out.append(f"the first block of fresh members disagrees with it at {', '.join(first)}")
    if second := not_to_be_used(report):
        out.append(f"the second block disagrees with it at {', '.join(second)}")
    if missed := uncovered(report):
        out.append(
            f"its own folds miss the bounds more or less often than stated at {', '.join(missed)}"
        )
    return out
