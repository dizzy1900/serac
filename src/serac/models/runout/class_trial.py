"""Test A: do the volume classes of a forecast work, and are they needed?

`reports/runout_v2/PREREGISTRATION.md`, amendments 18 and 19, which were written before this code.

* **A1** holds the bounds of each class against fresh members. Correct code passes by construction,
  so a pass is no evidence about real slides.
* **A2** asks whether the largest slides arrive before the whole-range early bound more often than
  the 5 % it states. If they do so at no place, the classes are not needed.

**It is judged once, after the calibration report.** `judge` refuses before that report exists, and
once its outcome is stored. Nothing in serac calls it: a person does, when the time has come. It is
not a gate, and `validate-runout` does not read it. Every forecast goes on saying that the test has
not been judged, until somebody changes the forecaster in the light of the outcome.

Where the amendment leaves a reading open, this is the one taken, before any ensemble exists:

* The runs of a class are those its numbers were made from. If it was widened, that includes the
  borrowed ones, in A1 (as the amendment says) and in A2.
* In A2, a place where failed members leave one of the eight bounds open gives no answer. Nothing
  can come before a bound that is not there, and counting that as "not early" would hide a need.
  If no other place shows a need, A2 as a whole then has no answer and the classes stay: they are
  taken away only if every place with 100 arrivals was counted.
* If no class gives numbers there is nothing to judge, and `judge` refuses.
* While the first block has failed a check and the second has not been run, the outcome could still
  change. `judge` then refuses, unless it is told that the second block will not be run.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.calibration_v2 import FOLDS, REFERENCE_ORIGIN
from serac.models.runout.design_v2 import ENOUGH_ARRIVED
from serac.models.runout.ensemble_forecast import (
    CALIBRATION_FILENAME,
    SECOND_BLOCK,
    VERIFICATION_BLOCK,
    VOLUME_CLASSES,
    ClassForecast,
    EnsembleForecaster,
    volume_class_edges,
)
from serac.models.runout.library import LibraryError, MemberTable, Status, load_block
from serac.models.runout.orderstats import (
    arrival_region,
    binomial_upper_tail,
    miss_region,
    order_bounds,
)
from serac.models.runout.verification import fresh_disagreements, uncovered

BOOL = NDArray[np.bool_]

OUTCOME_FILENAME = "class_trial.json"

WRONGLY_FAILED = 0.01
"""How often a correct library fails A1, over all its counts together."""
STATED_SHARE = 0.05
"""How often the early bound says it is missed."""
NEED_CHANCE = 0.0025
"""A count shows a need if the stated share gives one as large at most this often."""

TABLE_ARRIVALS = (100, 120, 140, 160)
TABLE_SHARES = (0.12, 0.15, 0.20)


class TrialRefusedError(LibraryError):
    """Test A may not be judged now, or not again."""


# -- what A2 can find ------------------------------------------------------------------------------


def need_from(arrivals: int) -> int:
    """The fewest early ones among `arrivals` that show a need."""
    return next(
        k
        for k in range(arrivals + 2)
        if binomial_upper_tail(k, arrivals, STATED_SHARE) <= NEED_CHANCE
    )


def chance_to_find(arrivals: int, share: float) -> float:
    """How often A2 finds a need at one place where the true early share is `share`."""
    return binomial_upper_tail(need_from(arrivals), arrivals, share)


def power_table() -> list[tuple[int, int, tuple[float, ...]]]:
    """The table of amendment 18: arrivals, early ones that show a need, and the chances.

    Two cells of the written table are 0.01 too high: 100 arrivals at 20 % is 0.97, and 120 at 12 %
    is 0.47. No rule uses them.
    """
    return [
        (n, need_from(n), tuple(chance_to_find(n, share) for share in TABLE_SHARES))
        for n in TABLE_ARRIVALS
    ]


# -- A1 --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Count:
    """One number of fresh members, and the region a correct library keeps it in."""

    class_number: int
    transect: str
    what: str
    found: int
    region: tuple[int, int]

    @property
    def inside(self) -> bool:
        return self.region[0] <= self.found <= self.region[1]


def _drawn_from(group: ClassForecast, table: MemberTable) -> BOOL:
    """The members of `table` in the range that the class drew its own from."""
    volume = table.parameters["release_volume_m3"]
    low, high = group.selection.volume_m3
    if group.published.widened or group.published.class_number == VOLUME_CLASSES:
        return np.asarray((volume >= low) & (volume <= high))
    return np.asarray((volume >= low) & (volume < high))  # a run on an edge is in the class above


def a1(classes: Sequence[ClassForecast], ids: Sequence[str], fresh: MemberTable) -> list[Count]:
    """Every class and place against one block of fresh members. A class without numbers is out.

    The bounds are those before the allowances, as in G-ver: the fresh members ran on the same grid
    and bed.
    """
    pending: list[tuple[int, str, str, int, tuple[str, tuple[int, int, int, int]]]] = []
    for group in classes:
        if group.selection.withheld is not None:
            continue
        number = group.published.class_number
        new = _drawn_from(group, fresh)
        found = {p.transect_id: p.arrival_s for p in group.populations if p.population == "all"}
        for reach in group.reach:
            tid = reach.transect_id
            j = ids.index(tid)
            truth = fresh.arrival_s[new & (fresh.status[:, j] == Status.arrived), j]
            bounds = found.get(tid)
            if bounds is not None and bounds.low is not None and bounds.high is not None:
                law = (bounds.known, max(bounds.rank, 1) - bounds.failed, len(truth), 0)
                early, late = int((truth < bounds.low).sum()), int((truth > bounds.high).sum())
                pending.append((number, tid, "before the lower bound", early, ("miss", law)))
                pending.append((number, tid, "after the upper bound", late, ("miss", law)))
            law = (reach.arrived, reach.selected, len(truth), int(new.sum()))
            pending.append((number, tid, "arrivals", len(truth), ("arrival", law)))
    if not pending:
        return []
    acceptance = 1.0 - WRONGLY_FAILED / len(pending)
    return [
        Count(
            number,
            tid,
            what,
            count,
            miss_region(*law[:3], acceptance=acceptance)
            if kind == "miss"
            else arrival_region(*law, acceptance=acceptance),
        )
        for number, tid, what, count, (kind, law) in pending
    ]


# -- A2 --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Need:
    """At one place, how many of the largest slides come before the whole-range early bound."""

    transect: str
    arrivals: int
    early: int | None
    """None where the place gives no answer."""
    early_that_show_a_need: int | None

    @property
    def shown(self) -> bool | None:
        if self.early is None or self.early_that_show_a_need is None:
            return None
        return self.early >= self.early_that_show_a_need


def a2(members: MemberTable, largest: BOOL, ids: Sequence[str]) -> list[Need]:
    """The eight folds of G-cov: the bound from all members of seven, the largest of the eighth."""
    fold = members.index % FOLDS
    out = []
    for j, tid in enumerate(ids):
        arrived = members.status[:, j] == Status.arrived
        total = int((largest & arrived).sum())
        if total < ENOUGH_ARRIVED:
            out.append(Need(tid, total, None, None))
            continue
        early: int | None = 0
        for held in range(FOLDS):
            kept = fold != held
            bounds = order_bounds(
                members.arrival_s[kept & arrived, j], int((kept & members.failed).sum())
            )
            if bounds is None or bounds.low is None or early is None:
                early = None
                continue
            early += int((members.arrival_s[largest & arrived & ~kept, j] < bounds.low).sum())
        out.append(Need(tid, total, early, None if early is None else need_from(total)))
    return out


# -- the verdict -----------------------------------------------------------------------------------


def verdict(first: list[Count], second: list[Count] | None, needs: list[Need]) -> dict[str, Any]:
    """What follows, in the words of amendment 18. `second` counts only if the first failed."""
    if not first:
        raise TrialRefusedError("no class gives numbers, so there is nothing to judge")
    works = all(c.inside for c in first) or (second is not None and all(c.inside for c in second))
    answers = [need.shown for need in needs if need.arrivals >= ENOUGH_ARRIVED]
    needed: bool | None = any(answers)
    if not needed and (not answers or None in answers):
        needed = None
    if not works:
        follows = "no classes are published until a further amendment says why"
    elif needed is None:
        follows = "A2 has no answer: the classes stay, and the forecast has to say so"
    elif needed:
        follows = "the classes stay"
    else:
        follows = "only the whole range is published from now on"
    return {"a1_passed": works, "a2_needed": needed, "what_follows": follows}


def judge(directory: Path, *, second_block_will_not_run: bool = False) -> dict[str, Any]:
    """Judge test A on the library in `directory`, once, and store the outcome beside it."""
    path = directory / OUTCOME_FILENAME
    if path.exists():
        raise TrialRefusedError(f"{path} exists: test A is judged once")
    report_path = directory / CALIBRATION_FILENAME
    if not report_path.exists():
        raise TrialRefusedError(
            f"{report_path} does not exist: test A is judged after the calibration report"
        )
    forecaster = EnsembleForecaster.load(directory)  # refuses a report about other tables
    manifest, members = forecaster.library.manifest, forecaster.library.members
    if VERIFICATION_BLOCK not in manifest.blocks:
        raise TrialRefusedError("there is no verification block to judge the classes by")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    has_second = SECOND_BLOCK in manifest.blocks
    asked_for = fresh_disagreements(report) + uncovered(report)
    if asked_for and not has_second and not second_block_will_not_run:
        raise TrialRefusedError(
            f"the first block failed at {', '.join(asked_for)}, so {SECOND_BLOCK} may still be run "
            "and change the outcome. Run it first, or say that it will not be run"
        )
    forecast = forecaster.forecast(
        forecast_id="class-trial", origin_time_utc=REFERENCE_ORIGIN, issued_utc=REFERENCE_ORIGIN
    )
    if len(forecast.classes) != VOLUME_CLASSES:
        raise TrialRefusedError("this library gives no volume classes")
    ids = manifest.transect_ids
    first = a1(forecast.classes, ids, load_block(directory, manifest, VERIFICATION_BLOCK))
    second = None
    if has_second and not all(c.inside for c in first):
        second = a1(forecast.classes, ids, load_block(directory, manifest, SECOND_BLOCK))
    largest = forecast.classes[-1].selection.members  # nobody, if the class gives no numbers
    needs = a2(members, largest, ids)
    outcome = {
        "test": "A, of amendment 18 of the preregistration",
        "provenance": str(manifest.provenance),
        "solver_version": manifest.solver_version,
        "tables": {name: entry.sha256 for name, entry in sorted(manifest.blocks.items())},
        "class_edges_m3": list(volume_class_edges()),
        "a1": [asdict(c) for c in first],
        "a1_second_block": None if second is None else [asdict(c) for c in second],
        "a2": [{**asdict(need), "shown": need.shown} for need in needs],
        **verdict(first, second, needs),
        "says_nothing_about": "a real slide: the simulator was held against itself",
    }
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(outcome, indent=2) + "\n")
    return outcome
