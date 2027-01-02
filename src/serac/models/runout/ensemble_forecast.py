"""A v2 runout forecast: select members of the stored ensemble, rank them, publish the ranks.

What is estimated
-----------------
The solver is deterministic, so what a forecast does not know is its parameters. A forecast is the
prior over them, restricted to what is known at the time (a release-volume interval, an arrival
already observed upstream, or neither), pushed through the solver. The members of the ensemble are
independent draws from that prior, so restricting it is selecting members and pushing it through is
reading their stored outcomes. Nothing is trained and nothing is interpolated.

What an interval means
----------------------
`low` and `high` are the k-th smallest and largest outcome of the members that arrived within the
horizon. A new draw from the same prior that arrives, run through the same solver on the same bed,
falls outside either one at most 5 % of the time. That is a statement about **the simulator**. It
contains no allowance for the difference between the simulator and a real flow, so the early bound
is not a safe earliest time for a real flow. Every forecast says this in `assumptions[]`, and for
that reason alone every one is `unqualified`.

With no volume known, the same is done once more for each of four volume classes, and published
beside the whole range as `volume_classes`. A class is a convention. None is called likely.

Nothing reads these forecasts yet, and nothing in alerting or avoided loss may: both take a listed
transect for one the flow will reach. Both refuse a forecast of this module
(`serac.domain.chance_only`).

ADR-0019 and ADR-0035 (decisions 1 to 3, 6 and 7); `reports/runout_v2/PREREGISTRATION.md`, sections
2, 3 and 11, and amendments 18 and 19.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from serac.domain.chance_only import ENSEMBLE_FORECASTER_NAME, ENSEMBLE_SOURCE_REF
from serac.domain.common import Range
from serac.domain.forecast import (
    CascadeForecast,
    ConfidenceTier,
    DammingEstimate,
    ForecastModel,
    ModelProvenance,
    TransectArrival,
    TransectReach,
    VolumeClass,
)
from serac.domain.manifest import Provenance
from serac.models.runout.assumptions import DAMMING_NO_GEOMETRY, PHYSICS_ASSUMPTIONS
from serac.models.runout.bed_choice import BED_SHA256, NAMED_BEDS
from serac.models.runout.cascade import MIN_CHANNEL_DEPTH_M
from serac.models.runout.design_v2 import (
    BLOCKS,
    EXTENSION_MAX,
    EXTENSION_STEP,
    PRIORS,
    REGIME_SPLIT_MU,
    REGIMES,
    design_hash,
    regime_shares,
)
from serac.models.runout.errors import SolverVersionMismatchError
from serac.models.runout.library import (
    ARRIVAL_DEPTH_M,
    MAIN_BLOCK,
    RUNOUT_DEPTH_M,
    SLAB_HALF_WIDTH_M,
    Library,
    LibraryError,
    PairedSensitivity,
    Status,
    solver_source_sha256,
)
from serac.models.runout.orderstats import (
    REACH_CONFIDENCE,
    OrderBounds,
    clopper_pearson,
    order_bounds,
)
from serac.models.runout.params import (
    RESOLUTION_LIMITATION,
    SOLVER_VERSION,
    not_ravaflow,
    superseded_notice,
)
from serac.models.runout.terrain import CONDITIONING_ASSUMPTION, OPEN_CONDITIONING_ASSUMPTION
from serac.models.runout.verification import (
    REPORT_MISSING,
    not_to_be_used,
    verification_shortfalls,
)

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

FORECASTER_NAME = ENSEMBLE_FORECASTER_NAME
FORECASTER_VERSION = "2.1.0"
"""2.1.0 publishes `transect_reach` and `volume_classes`. No version has ever made a forecast from
real simulations: there are none."""
MODEL_SOURCE_REF = ENSEMBLE_SOURCE_REF
"""By these two names alerting and avoided loss know a forecast of this module, and refuse it."""

MIN_WINDOW_MEMBERS = 128
"""A volume window is widened until it holds this many members."""
WINDOW_STEP = 1.05

VOLUME_CLASSES = 4
"""Equal parts of the logarithm of the design's volume range (amendment 18)."""

PAIRED_MEDIAN_MAX = 0.10
PAIRED_P90_MAX = 0.20
PAIRED_REACH_DISAGREEMENTS_MAX = 3
"""Beyond any of these the grid or the bed does not resolve arrival at a transect: G-grid, G-bed."""
DEPTH_MEDIAN_MAX = 0.20
DEPTH_P90_MAX = 0.40
"""The same for the peak depth (G-depth). Twice the limits for arrival, and as much a choice."""

CUT_OFF_MAX = 0.10
"""Above this share of possible arrivals still under way at the horizon, no upper bound is known."""

DAMMING_INDEX_THRESHOLD = 1.0
"""A deposit as deep as the channel. Stated, not estimated: there is no inventory of dams here."""

NO_MODEL_ERROR_SHORTFALL = "there is no allowance for model error"
UNQUALIFIED_PREFIX = "Unqualified:"
"""Starts the one sentence that lists why. v2 has no other tier."""

NO_MODEL_ERROR_PREFIX = "No model-error term."
MODEL_ERROR_PREFIX = "Model-error term:"
"""Every forecast carries exactly one of these two sentences. v2 has no model-error term."""

BIAS_DIRECTIONS = (
    "Known directions of bias. Late: the release starts at rest, so the fall from the detachment "
    "adds no speed; a channel that crosses the grid between banks no higher than its flow runs 20 "
    "to 37 % slow at 60 m cells, and arrivals down V-shaped test valleys that cross it were up to "
    "3.7 times as late, or never came; and a side branch "
    "can hold up a filled diagonal valley, by 7 and 39 % in two tests. Early: over level ground "
    "broken by drops of 4 to 100 m, which a drainage-filled bed can have, flow arrives 7 to 46 % "
    "too soon at 60 m cells and 4 to 22 % at 30 m, on seven test beds with the grid at four places "
    "on each. The net "
    "direction on this corridor is not known. The early bound is therefore not a safe earliest "
    "time for a real flow. Dams and barriers hold back too little at 60 m cells: a 30 m dam held "
    "16 to 24 m. Total energy rises in some verification cases where it should not. "
    "RELEASE_STATUS.md gap 84 lists the cases this solver misses."
)
STATED_FOR = (
    "0.7.0",
    (
        "d33c0ab7b35c069eda7e2a9104f584d9396d87ad5ce6daafc5491be5ed7a3660",
        "6fd8eeea28accc5d3e2546d9dd2483fa3b69a5e95a7121db15943cb889af3307",
        "5cf3d9144a184432b299ce87ba04d4741df9c4b91fa16e04a673d29006dda3e2",
    ),
)
"""The solver and the beds that `BIAS_DIRECTIONS` and `PHYSICS_ASSUMPTIONS` were read for. What
holds for one bed only is in `bed_choice.NAMED_BEDS`. A test fails when the solver or the bed in
force is another, so that somebody reads those sentences again before they are published."""
REACH_IS_A_SHARE = (
    "The chance of arrival in transect_reach is a share of the simulations, not a proven "
    "probability. A transect listed under transect_arrivals is one that at least one member "
    "reached, however unlikely, and one that no member reached is not shown to be safe."
)
CLASSES_ARE_A_CONVENTION = (
    "Each class is an equal part of the logarithm of the range that the simulations were drawn "
    "from. No class is called likely: how many members fall in one is a convention of the design, "
    "and no evidence about the size of the slide. Whether the classes are needed, and whether "
    "their bounds hold, has not been tested (test A of the preregistration, amendment 18)."
)


CALIBRATION_FILENAME = "calibration.json"
VERIFICATION_BLOCK = "verification"
SECOND_BLOCK = "verification2"
"""Run only after the first showed a failure. Both are reported."""


class VerificationFailedError(LibraryError):
    """Two blocks of fresh members disagree with the ensemble, so it is not used (amendment 2)."""


class OutsideDesignError(ValueError):
    """What the caller asks for lies wholly outside the ensemble: its parameters or its horizon."""


class BankRelief(Protocol):
    """The part of the measured valley geometry that damming needs.

    `serac.models.runout.valley.ValleyGeometry` satisfies this.
    """

    def bank_relief_at(self, chainage_m: F64) -> F64:
        """Height of the lower bank above the river at each chainage; NaN where unknown."""
        ...


@dataclass(frozen=True)
class ArrivalObservation:
    """What was seen at an upstream transect, in seconds after the origin time.

    `ArrivalObservation(t, 400, 530)` is an arrival between the two times.
    `ArrivalObservation(t, 600, None)` means it had **not yet arrived** at 600 s.
    """

    transect_id: str
    low_s: float
    high_s: float | None

    def __post_init__(self) -> None:
        upper = math.inf if self.high_s is None else self.high_s
        if not (math.isfinite(self.low_s) and 0.0 <= self.low_s <= upper):
            raise ValueError(f"not an observation window: {self.low_s} to {self.high_s} s")

    @property
    def arrived(self) -> bool:
        return self.high_s is not None


@dataclass(frozen=True)
class Selection:
    """Which members a forecast, or one volume class of it, uses, and why."""

    members: BOOL
    volume_m3: tuple[float, float]
    volume_known: bool
    shortfalls: tuple[str, ...]
    """What is missing about the input itself."""
    notes: tuple[str, ...]
    seen: tuple[str, ...] = ()
    """Transects the flow has been observed at or beyond: there is nothing left to forecast."""
    not_before_s: tuple[float, ...] = ()
    """At each transect, the earliest arrival that the observations leave possible."""
    withheld: str | None = None
    """Why a volume class gives no numbers. It then has no members."""


@dataclass(frozen=True)
class Reach:
    """The share of the members that arrive at one transect within the horizon."""

    transect_id: str
    probability: Range
    sampling_low: float
    sampling_high: float
    selected: int
    arrived: int
    stopped_short: int
    censored: int
    failed: int
    horizon_s: float

    @property
    def sentence(self) -> str:
        p = self.probability
        return (
            f"{self.transect_id}: share of members arriving within {self.horizon_s / 3600:g} h is "
            f"{p.best:.2f}, limits {p.low:.2f} to {p.high:.2f} "
            f"({self.arrived} of {self.selected} members arrived, {self.stopped_short} stopped "
            f"short, {self.censored} still moving, {self.failed} failed; sampling limits "
            f"{self.sampling_low:.2f} to {self.sampling_high:.2f})"
        )

    def published(self) -> TransectReach:
        return TransectReach(
            transect_id=self.transect_id,
            probability=self.probability,
            horizon_min=self.horizon_s / 60.0,
            runs_used=self.selected,
            runs_arrived=self.arrived,
            runs_stopped_short=self.stopped_short,
            runs_still_moving=self.censored,
            runs_failed=self.failed,
        )


@dataclass(frozen=True)
class Population:
    """The ranks behind one published interval."""

    transect_id: str
    population: str
    """`all`, `A` or `B`."""
    arrival_s: OrderBounds
    cut_off: float
    """Of its possible arrivals, the share still under way at the horizon."""
    published_min: tuple[float, float | None, float]
    """The bounds after the allowances and the physical limits, in minutes."""


@dataclass(frozen=True)
class ClassForecast:
    """One volume class: its contract object, and the members and ranks behind it."""

    published: VolumeClass
    selection: Selection
    reach: list[Reach]
    populations: list[Population]


@dataclass(frozen=True)
class EnsembleForecast:
    """The contract object, and what the contract has no field for."""

    cascade: CascadeForecast
    reach: list[Reach]
    selection: Selection
    shortfalls: tuple[str, ...] = ()
    """Every reason for the tier, as `assumptions[]` states them."""
    populations: list[Population] = field(default_factory=list)
    inundated_bins: BOOL = field(default_factory=lambda: np.zeros(0, dtype=bool))
    """Corridor bins at least half of the selected members put under more than 1 m."""
    classes: list[ClassForecast] = field(default_factory=list)
    """Empty when a volume was supplied."""


def volume_class_edges() -> tuple[float, ...]:
    """The edges of the volume classes, from the design's own range."""
    prior = next(p for p in PRIORS if p.name == "release_volume_m3")
    ratio = prior.high / prior.low
    inner = (prior.low * ratio ** (k / VOLUME_CLASSES) for k in range(1, VOLUME_CLASSES))
    return (prior.low, *inner, prior.high)


def class_label(number: int) -> str:
    return f"class {number} of {VOLUME_CLASSES}, volume not known"


def resolves_arrival(paired: PairedSensitivity) -> bool:
    return (
        paired.median_abs_log_ratio is not None
        and paired.p90_abs_log_ratio is not None
        and paired.median_abs_log_ratio <= PAIRED_MEDIAN_MAX
        and paired.p90_abs_log_ratio <= PAIRED_P90_MAX
        and paired.reach_disagreements <= PAIRED_REACH_DISAGREEMENTS_MAX
    )


def resolves_depth(paired: PairedSensitivity) -> bool:
    return (
        paired.depth_median_abs_log_ratio is not None
        and paired.depth_p90_abs_log_ratio is not None
        and paired.depth_median_abs_log_ratio <= DEPTH_MEDIAN_MAX
        and paired.depth_p90_abs_log_ratio <= DEPTH_P90_MAX
    )


def _range(
    low: float, best: float | None, high: float, unit: str, notes: str | None = None
) -> Range:
    return Range(
        low=low, best=best, high=high, unit=unit, source_refs=[MODEL_SOURCE_REF], notes=notes
    )


class EnsembleForecaster:
    """Turns a stored ensemble into `CascadeForecast`s.

    Refuses a library from another solver version, from the same version with different source, or
    run on another bed than the one in the tree.
    `allow_superseded=True` lifts the refusal for looking at old evidence. The forecast is then
    `unqualified` and says SUPERSEDED.

    `report` is the calibration report of this library, which `load` reads from beside it. Without
    one the forecast says that nothing has checked the ensemble. A library whose second block of
    fresh members failed is refused, and `allow_superseded` lifts that too, with NOT TO BE USED.
    """

    def __init__(
        self,
        library: Library,
        *,
        report: dict[str, Any] | None = None,
        allow_superseded: bool = False,
    ) -> None:
        manifest = library.manifest
        notice = superseded_notice(manifest.solver_version)
        if notice is None and manifest.solver_source_sha256 != solver_source_sha256():
            notice = (
                f"SUPERSEDED: this ensemble names solver v{SOLVER_VERSION}, but the source of that "
                "solver has changed since the ensemble was run."
            )
        if notice is None and manifest.bed_sha256 != BED_SHA256:
            notice = (
                "SUPERSEDED: this ensemble was run on another bed than the one in this tree "
                f"({manifest.bed_sha256[:12]}, not {BED_SHA256[:12]})."
            )
        if notice is not None and not allow_superseded:
            raise SolverVersionMismatchError(
                f"refusing to forecast from an ensemble of another solver or another bed. {notice}"
            )
        failed = not_to_be_used(report) if report is not None else []
        self.rejected = (
            "NOT TO BE USED: a second block of fresh members disagrees with this ensemble at "
            f"{', '.join(failed)}."
            if failed
            else None
        )
        if self.rejected is not None and not allow_superseded:
            raise VerificationFailedError(f"refusing to forecast. {self.rejected}")
        self.library = library
        self.superseded = notice
        self.unchecked = verification_shortfalls(report)
        """What the comparison with fresh members leaves to be said."""
        design = next(b for b in BLOCKS if b.name == MAIN_BLOCK)
        planned = design.size
        if len(library.members) < planned:
            self.unchecked.append(
                f"the ensemble holds {len(library.members)} of the {planned} members of its design"
            )
        beyond = len(library.members) - planned
        if (
            not np.array_equal(library.members.index, np.arange(len(library.members)))
            or (library.members.seed != design.seed).any()
            or (beyond > 0 and (beyond % EXTENSION_STEP or beyond > EXTENSION_MAX))
        ):
            self.unchecked.append("the ensemble is not the first members of its design, in steps")
        self._mu = library.members.parameters["mu"]
        self._volume = library.members.parameters["release_volume_m3"]
        self._class_of_member = 1 + np.searchsorted(
            volume_class_edges()[1:-1], self._volume, side="right"
        )
        """From 1. A volume exactly on an inner edge belongs to the class above it."""

    @classmethod
    def load(cls, directory: Path, *, allow_superseded: bool = False) -> EnsembleForecaster:
        library = Library.load(directory)
        blocks = library.manifest.blocks
        report = None
        if VERIFICATION_BLOCK in blocks or SECOND_BLOCK in blocks:
            report = _read_report(directory, library)
        if report is None and SECOND_BLOCK in blocks and not allow_superseded:
            raise VerificationFailedError(
                "refusing to forecast. A second block of fresh members was run because the first "
                "failed, and the report that says how it went is missing"
            )
        out = cls(library, report=report, allow_superseded=allow_superseded)
        if report is None and VERIFICATION_BLOCK in blocks:
            out.unchecked[0] = REPORT_MISSING
        return out

    # -- selection -------------------------------------------------------------------------------

    def select(
        self,
        volume_m3: tuple[float, float] | None = None,
        observations: Sequence[ArrivalObservation] = (),
        *,
        volume_class: int | None = None,
    ) -> Selection:
        """The members consistent with what is known. Never looks at the outcome being forecast.

        `volume_class` asks for one class, from 1. It is not a volume that somebody supplied.
        """
        if volume_class is not None and volume_m3 is not None:
            raise ValueError("a volume class is for a forecast without a volume")
        members = self.library.members
        prior = next(p for p in PRIORS if p.name == "release_volume_m3")
        shortfalls: list[str] = []
        notes: list[str] = []
        withheld: str | None = None
        own = np.ones(len(members), dtype=bool)
        """The members inside the edges of a class, without those that widening borrows."""
        if volume_class is not None:
            label = class_label(volume_class)
            low, high = volume_class_edges()[volume_class - 1 : volume_class + 1]
            own = self._class_of_member == volume_class
            held = int(own.sum())
            window, chosen = self._widened((low, high), own)
            notes.append(
                f"{label}: members of {_millions(low, high)}, a class and not an estimate."
            )
            if window == (prior.low, prior.high):
                withheld = (
                    f"it holds only {held} members, and widening it to {MIN_WINDOW_MEMBERS} "
                    "ends at the whole range"
                )
            elif window != (low, high):
                shortfalls.append(
                    f"{label}: only {held} members, fewer than {MIN_WINDOW_MEMBERS}, "
                    f"so it was widened past its edges to {_millions(*window)}"
                )
                notes.append(
                    f"It held only {held} members and was widened past its edges to "
                    f"{_millions(*window)}, to hold at least {MIN_WINDOW_MEMBERS}. Its numbers "
                    "also describe volumes outside the class."
                )
        elif volume_m3 is None:
            chosen = np.ones(len(members), dtype=bool)
            window = (prior.low, prior.high)
            shortfalls.append("no release volume was supplied")
            notes.append(
                "No release volume was supplied, so every member is used and the forecast is the "
                "whole prior."
            )
        else:
            asked_low, asked_high = volume_m3
            if not (0.0 < asked_low <= asked_high < math.inf):
                raise ValueError(f"not a volume interval: {volume_m3}")
            if asked_high < prior.low or asked_low > prior.high:
                raise OutsideDesignError(
                    f"release volume {asked_low:.3g} to {asked_high:.3g} m3 is outside the "
                    f"ensemble's {prior.low:.3g} to {prior.high:.3g} m3; no member can stand for it"
                )
            low, high = max(asked_low, prior.low), min(asked_high, prior.high)
            if (low, high) != (asked_low, asked_high):
                shortfalls.append("the volume supplied runs outside the ensemble")
                notes.append(
                    f"The volume interval supplied, {asked_low:.3g} to {asked_high:.3g} m3, runs "
                    "outside the ensemble. Only the overlap is used."
                )
            window, chosen = self._widened((low, high), self._in_window(low, high))
            if window != (low, high):
                notes.append(
                    f"The volume interval was widened from {low:.3g} to {high:.3g} m3, to "
                    f"{window[0]:.3g} to {window[1]:.3g} m3, to hold at least "
                    f"{MIN_WINDOW_MEMBERS} members."
                )

        seen: list[str] = []
        ids = self.library.manifest.transect_ids
        horizon = self.library.manifest.horizon_s
        not_before = [0.0] * len(ids)
        for observation in observations:
            if observation.transect_id not in ids:
                raise KeyError(f"no transect {observation.transect_id!r}; there are {ids}")
            if observation.low_s > horizon or (
                not observation.arrived and observation.low_s == horizon
            ):
                raise OutsideDesignError(
                    f"the observation at {observation.transect_id} starts at "
                    f"{observation.low_s:g} s, and the ensemble ends at {horizon:g} s: no member "
                    "says anything about it"
                )
            place = ids.index(observation.transect_id)
            # whatever the members did, the flow cannot be further on sooner than it was here
            for j in range(place, len(ids)):
                not_before[j] = max(not_before[j], observation.low_s)
            past = observation.high_s is not None and observation.high_s > horizon
            if past:
                shortfalls.append(
                    f"the observation at {observation.transect_id} runs past the horizon"
                )
                notes.append(
                    f"The observation at {observation.transect_id} runs past the horizon of "
                    f"{horizon:g} s. A member that arrives after it cannot be recognised, and is "
                    "not used."
                )
            consistent = self._consistent(observation)
            # A failed member may or may not have matched. It stays, and counts against each bound.
            kept = chosen & (consistent | members.failed)
            if observation.arrived:
                seen.extend(ids[: place + 1])
            if volume_class is not None and not (own & chosen & consistent).any():
                withheld = withheld or (
                    "none of the members inside its edges reproduces what was observed, at "
                    f"{observation.transect_id}"
                )
                continue
            waiting = self.library.members.status[:, place] == Status.censored
            if past and not (chosen & consistent).any() and (chosen & waiting).any():
                shortfalls.append(
                    f"no member arrives at {observation.transect_id} in the observed window before "
                    "the horizon"
                )
                notes.append(
                    f"No selected member arrives at {observation.transect_id} within the observed "
                    "window before the horizon, and some were still under way then. The "
                    "observation was not used to select members."
                )
                continue
            if not (chosen & consistent).any():
                shortfalls.append(
                    f"no member reproduces the observation at {observation.transect_id}"
                )
                notes.append(
                    f"The observation at {observation.transect_id} is outside the ensemble: no "
                    "selected member reproduces it. The model has failed there. The observation "
                    "was not used."
                )
                continue
            chosen = kept
            notes.append(
                f"Restricted to members consistent with the observation at "
                f"{observation.transect_id}."
            )
        if withheld is not None:
            assert volume_class is not None
            chosen, window = np.zeros(len(members), dtype=bool), (low, high)
            said = (
                f"{class_label(volume_class)}: no chance and no arrival time is given, because "
                f"{withheld}. This does not rule the class out"
            )
            shortfalls, notes = [said], [f"{said}."]
        return Selection(
            members=chosen,
            volume_m3=window,
            volume_known=volume_m3 is not None,
            shortfalls=tuple(shortfalls),
            notes=tuple(notes),
            seen=tuple(tid for tid in ids if tid in seen),
            not_before_s=tuple(not_before),
            withheld=withheld,
        )

    def _widened(
        self, window: tuple[float, float], chosen: BOOL
    ) -> tuple[tuple[float, float], BOOL]:
        """`window` and its members, wider by 5 % steps until there are enough of them."""
        prior = next(p for p in PRIORS if p.name == "release_volume_m3")
        while chosen.sum() < MIN_WINDOW_MEMBERS and window != (prior.low, prior.high):
            window = (
                max(window[0] / WINDOW_STEP, prior.low),
                min(window[1] * WINDOW_STEP, prior.high),
            )
            chosen = self._in_window(*window)
        return window, chosen

    def _in_window(self, low: float, high: float) -> BOOL:
        out: BOOL = (self._volume >= low) & (self._volume <= high)
        return out

    def _consistent(self, observation: ArrivalObservation) -> BOOL:
        """Members whose arrival there, widened by the allowances, overlaps the observation."""
        members = self.library.members
        j = self.library.manifest.transect_ids.index(observation.transect_id)
        early, late = self._allowance(observation.transect_id)
        arrived = members.status[:, j] == Status.arrived
        time = np.where(arrived, members.arrival_s[:, j], np.inf)
        out: BOOL
        if observation.high_s is None:
            out = ~members.failed & (time * math.exp(late) > observation.low_s)
        else:
            out = (
                arrived
                & (time * math.exp(late) >= observation.low_s)
                & (time * math.exp(-early) <= observation.high_s)
            )
        return out

    def _paired(self, transect_id: str) -> list[PairedSensitivity]:
        manifest = self.library.manifest
        both = (manifest.grid.get(transect_id), manifest.bed.get(transect_id))
        return [paired for paired in both if paired is not None]

    def _allowance(self, transect_id: str) -> tuple[float, float]:
        """The grid's and the bed's log factors on arrival, added."""
        paired = self._paired(transect_id)
        return math.fsum(p.early for p in paired), math.fsum(p.late for p in paired)

    def _depth_allowance(self, transect_id: str) -> tuple[float, float]:
        paired = self._paired(transect_id)
        return math.fsum(p.shallower for p in paired), math.fsum(p.deeper for p in paired)

    # -- outcomes --------------------------------------------------------------------------------

    def _populations(self, selection: Selection) -> dict[str, BOOL]:
        in_a = self._mu < REGIME_SPLIT_MU
        return {
            "all": selection.members,
            REGIMES[0]: selection.members & in_a,
            REGIMES[1]: selection.members & ~in_a,
        }

    def _reach(self, j: int, populations: dict[str, BOOL]) -> Reach:
        members = self.library.members
        manifest = self.library.manifest
        status = members.status[:, j]

        def count(which: BOOL, value: Status) -> int:
            return int((which & (status == value)).sum())

        everyone = populations["all"]
        n, arrived = int(everyone.sum()), count(everyone, Status.arrived)
        lows, highs, regimes = [], [], []
        for regime in REGIMES:
            which = populations[regime]
            size = int(which.sum())
            if size == 0:
                continue
            regimes.append(regime)
            a, f = count(which, Status.arrived), count(which, Status.failed)
            lows.append(clopper_pearson(a, size)[0])
            highs.append(clopper_pearson(a + f, size)[1])
        sampling = clopper_pearson(arrived, n)
        return Reach(
            transect_id=manifest.transect_ids[j],
            probability=_range(
                min(lows),
                arrived / n,
                max(highs),
                "probability",
                f"The share of the members that arrive within {manifest.horizon_s / 3600:g} h, not "
                f"a proven probability. {self._failed_in(count(everyone, Status.failed))}"
                f"Sampling limits {sampling[0]:.2f} to {sampling[1]:.2f}. "
                f"{_what_limits_mean(regimes)}",
            ),
            sampling_low=sampling[0],
            sampling_high=sampling[1],
            selected=n,
            arrived=arrived,
            stopped_short=count(everyone, Status.stopped_short),
            censored=count(everyone, Status.censored),
            failed=count(everyone, Status.failed),
            horizon_s=manifest.horizon_s,
        )

    @staticmethod
    def _failed_in(failed: int) -> str:
        if not failed:
            return ""
        return (
            f"{failed} failed: they count as not arrived in the central value, which can only be "
            "too low, and as arrived in the upper limit. "
        )

    def _possible_arrivals_cut_off(self, j: int, which: BOOL) -> float:
        """Of the members that arrived or still might have, the share the horizon cut off."""
        status = self.library.members.status[which, j]
        censored = int((status == Status.censored).sum())
        possible = censored + int((status == Status.arrived).sum())
        return censored / possible if possible else 0.0

    def _arrival(
        self, j: int, populations: dict[str, BOOL], reach: Reach, not_before_s: float
    ) -> tuple[TransectArrival, list[str], list[Population]] | None:
        """The arrival and depth at transect `j`, given that the flow gets there.

        The strings say what the members could not support. Nothing before `not_before_s` is
        published. Where all of a population's interval is earlier than that, its members say
        nothing about what is left, and the interval is the physical limits without a centre.
        """
        members = self.library.members
        manifest = self.library.manifest
        transect = manifest.transects[j]
        tid = transect.transect_id
        floor = transect.chainage_m / manifest.velocity_cap_m_s
        early, late = self._allowance(tid)
        arrived = members.status[:, j] == Status.arrived
        found: list[Population] = []
        shortfalls: list[str] = []
        published: dict[str, tuple[float, float | None, float]] = {}
        for name, which in populations.items():
            bounds = order_bounds(
                members.arrival_s[which & arrived, j], int((which & members.failed).sum())
            )
            if bounds is None:
                continue
            where = tid if name == "all" else f"{tid} in regime {name}"
            if bounds.low is None:
                shortfalls.append(f"{where}: {bounds.failed} failed members leave no bound")
            elif not bounds.supports_tail:
                shortfalls.append(f"{where}: {bounds.known} arrivals are too few for a 5 % bound")
            cut_off = self._possible_arrivals_cut_off(j, which)
            if cut_off > CUT_OFF_MAX:
                shortfalls.append(
                    f"{where}: {cut_off:.0%} of the possible arrivals were still under way at the "
                    "horizon"
                )
            # The floor limits only the widening. A member faster than it is published as it is, and
            # `validate-runout` then fails.
            low = (
                floor
                if bounds.low is None
                else min(bounds.low, max(bounds.low * math.exp(-early), floor))
            )
            high = (
                manifest.horizon_s
                if bounds.high is None or cut_off > CUT_OFF_MAX
                else min(bounds.high * math.exp(late), manifest.horizon_s)
            )
            best_s = bounds.best
            if high < not_before_s:
                shortfalls.append(f"{where}: every bound is earlier than the observation allows")
                high = manifest.horizon_s
            if best_s is not None and best_s < not_before_s:
                best_s = None
            low = max(low, not_before_s)
            published[name] = (low / 60.0, _minutes(best_s), high / 60.0)
            found.append(Population(tid, name, bounds, cut_off, published[name]))
        if "all" not in published:
            return None

        bounds = found[0].arrival_s
        low, best, high = published["all"]
        notes = [
            f"Minutes after the origin time, given arrival; {reach.sentence}.",
            _how_bounded(bounds),
            _upper_bound_means(found[0], manifest.horizon_s),
        ]
        if not_before_s > 0.0:
            notes.append(
                f"By the observations the flow is not here before {not_before_s / 60:.1f} min, so "
                "nothing earlier is given. A median earlier than that is left out."
            )
        for regime, meaning in zip(
            REGIMES, (f"mu below {REGIME_SPLIT_MU:g}", f"mu from {REGIME_SPLIT_MU:g}"), strict=True
        ):
            inside = next((p for p in found if p.population == regime), None)
            if inside is None:
                notes.append(
                    f"No member of regime {regime} ({meaning}) is known to arrive."
                    if populations[regime].any()
                    else f"No member of regime {regime} ({meaning}) is left in the selection, so "
                    "nothing is known about it."
                )
                continue
            a, _, b = published[regime]
            at_least = "at least " if inside.cut_off > CUT_OFF_MAX else ""
            notes.append(
                f"If regime {regime} ({meaning}): {a:.1f} to {at_least}{b:.1f} min "
                f"({inside.arrival_s.known} members)."
            )

        stage = self._peak_depth(j, populations["all"] & arrived, bounds.failed)
        return (
            TransectArrival(
                transect_id=tid,
                arrival_time_min=_range(low, best, high, "min", " ".join(notes)),
                peak_stage_m=stage,
            ),
            shortfalls,
            found,
        )

    def _peak_depth(self, j: int, arrived: BOOL, failed: int) -> Range | None:
        """Ranks of the peak depth, widened by its own allowance. An arrival is above 0.5 m."""
        depth = order_bounds(self.library.members.peak_depth_m[arrived, j], failed)
        if depth is None or depth.low is None or depth.high is None:
            return None
        tid = self.library.manifest.transect_ids[j]
        shallower, deeper = self._depth_allowance(tid)
        return _range(
            max(depth.low * math.exp(-shallower), ARRIVAL_DEPTH_M),
            depth.best,
            depth.high * math.exp(deeper),
            "m",
            f"Largest depth within {SLAB_HALF_WIDTH_M:g} m of the transect, given arrival. "
            f"{_how_bounded(depth)} Then widened by factors of {math.exp(-shallower):.2f} and "
            f"{math.exp(deeper):.2f} for the grid and the bed.",
        )

    def _unresolved(self) -> tuple[list[str], dict[str, str]]:
        """`(shortfalls, transect to how many pairs a second bed changes the reach of)`."""
        manifest = self.library.manifest
        out: list[str] = []
        flips: dict[str, str] = {}
        for what, paired in (("grid", manifest.grid), ("bed", manifest.bed)):
            if not paired:
                out.append(f"the effect of another {what} has not been measured")
                continue
            # in the order of the transects: the manifest on disk is sorted by name
            for tid in manifest.transect_ids:
                measured = paired[tid]
                if not resolves_arrival(measured):
                    out.append(f"{tid}: arrival is not resolved by the {what}")
                if not resolves_depth(measured):
                    out.append(f"{tid}: peak depth is not resolved by the {what}")
                if what == "bed":
                    flips[tid] = f"{measured.reach_disagreements} of {measured.compared}"
        return out, flips

    def _runout(self, chosen: BOOL) -> tuple[Range, bool]:
        """Furthest chainage above 1 m. A front still moving at the horizon is a lower bound."""
        members = self.library.members
        limit = self.library.manifest.corridor_length_m
        ran = chosen & ~members.failed
        values = members.runout_m[ran]
        at_least = order_bounds(values, int((chosen & members.failed).sum()))
        # For the upper bound an open runout could be anything up to the end of the corridor.
        at_most = order_bounds(
            np.where(members.runout_open[ran], np.inf, values), int((chosen & members.failed).sum())
        )
        if at_least is None or at_most is None:
            raise LibraryError("no selected member completed")
        low = 0.0 if at_least.low is None else at_least.low
        open_ended = at_most.high is None or math.isinf(at_most.high)
        high = limit if at_most.high is None or open_ended else at_most.high
        settled = at_most.best is not None and at_most.best == at_least.best
        notes = [
            f"Furthest chainage with depth above {RUNOUT_DEPTH_M:g} m.",
            _how_bounded(at_least),
        ]
        if open_ended:
            notes.append(
                "The upper bound is the length of the modelled corridor: read it as 'at least'."
            )
        if not settled:
            notes.append("No central value: the median member was still moving at the horizon.")
        return (
            _range(
                low / 1000.0,
                at_least.best / 1000.0 if settled and at_least.best is not None else None,
                high / 1000.0,
                "km",
                " ".join(notes),
            ),
            at_least.low is not None,
        )

    def _damming(
        self, populations: dict[str, BOOL], valley: BankRelief | None
    ) -> tuple[DammingEstimate | None, str]:
        """The share of members whose deposit is as deep as the channel somewhere."""
        if valley is None:
            return None, DAMMING_NO_GEOMETRY
        members = self.library.members
        chainage = np.asarray(self.library.manifest.bin_chainage_m, dtype=np.float64)
        relief = np.asarray(valley.bank_relief_at(chainage), dtype=np.float64)
        usable = np.isfinite(relief) & (relief >= MIN_CHANNEL_DEPTH_M)
        if not usable.any():
            return None, (
                "Damming not assessed (null): the valley geometry supplied resolves no channel "
                f"at least {MIN_CHANNEL_DEPTH_M:g} m deep."
            )
        index = (members.deposit_bins_m[:, usable] / relief[usable]).max(axis=1)
        dammed = ~members.failed & (index >= DAMMING_INDEX_THRESHOLD)
        lows, highs = [], []
        for regime in REGIMES:
            which = populations[regime]
            size = int(which.sum())
            if size:
                count, failed = int((which & dammed).sum()), int((which & members.failed).sum())
                lows.append(clopper_pearson(count, size)[0])
                highs.append(clopper_pearson(count + failed, size)[1])
        everyone = populations["all"]
        share = float((everyone & dammed).sum() / everyone.sum())
        statement = (
            "Damming: the share of members whose deposit when the run ends is at least "
            f"{DAMMING_INDEX_THRESHOLD:g} times as deep as the lower bank is high, at any of "
            f"{int(usable.sum())} corridor bins. That threshold is stated, not estimated from an "
            "inventory of landslide dams, because none exists for this corridor. No dam height, "
            "lake volume or breach is forecast."
        )
        return (
            DammingEstimate(
                probability=_range(
                    min(lows),
                    share,
                    max(highs),
                    "probability",
                    f"{statement} " + RESOLUTION_LIMITATION,
                )
            ),
            statement,
        )

    # -- the forecast ----------------------------------------------------------------------------

    def forecast(
        self,
        *,
        forecast_id: str,
        origin_time_utc: datetime,
        issued_utc: datetime | None = None,
        event_id: str | None = None,
        detection_id: str | None = None,
        volume_m3: tuple[float, float] | None = None,
        observations: Sequence[ArrivalObservation] = (),
        valley: BankRelief | None = None,
    ) -> EnsembleForecast:
        """A forecast with everything the contract has no field for. See `predict`."""
        if issued_utc is None:
            issued_utc = max(datetime.now(tz=UTC), origin_time_utc)
        elif issued_utc < origin_time_utc:
            raise ValueError(f"issued at {issued_utc}, before the origin time {origin_time_utc}")
        manifest = self.library.manifest
        selection = self.select(volume_m3, observations)
        populations = self._populations(selection)
        shortfalls = [NO_MODEL_ERROR_SHORTFALL, *self.unchecked, *selection.shortfalls]
        if self.superseded is not None:
            shortfalls.append("the ensemble is superseded")
        if manifest.provenance != Provenance.derived:
            shortfalls.append(f"the ensemble is {manifest.provenance}")

        reaches, arrivals, found, missing = self._places(selection, populations)
        shortfalls += missing
        classes: list[ClassForecast] = []
        if volume_m3 is None and manifest.design_hash != design_hash(MAIN_BLOCK):
            # The edges are the present design's. Other draws need not fill the classes.
            shortfalls.append("the ensemble is of another design, so no volume classes are given")
        elif volume_m3 is None and reaches:
            classes = [self._class(k, observations) for k in range(1, VOLUME_CLASSES + 1)]
        unresolved, flips = self._unresolved()
        shortfalls += unresolved

        runout, supported = self._runout(selection.members)
        if not supported:
            shortfalls.append("runout: too few members for a 5 % bound")
        damming, damming_statement = self._damming(populations, valley)
        low, high = selection.volume_m3
        cascade = CascadeForecast(
            forecast_id=forecast_id,
            aoi_id=manifest.aoi_id,
            event_id=event_id,
            detection_id=detection_id,
            issued_utc=issued_utc,
            origin_time_utc=origin_time_utc,
            source_volume_m3=_range(
                low,
                None,
                high,
                "m3",
                "The volumes of the members used: an input, not an estimate. "
                + " ".join(selection.notes),
            ),
            runout_km=runout,
            transect_arrivals=arrivals,
            transect_reach=[r.published() for r in reaches] or None,
            volume_classes=[c.published for c in classes] or None,
            damming=damming,
            model=ForecastModel(
                name=FORECASTER_NAME,
                version=FORECASTER_VERSION,
                provenance=ModelProvenance.surrogate,
            ),
            confidence_tier=ConfidenceTier.unqualified,
            assumptions=self._assumptions(
                selection, reaches, shortfalls, flips, damming_statement, populations, classes
            ),
        )
        chosen = populations["all"] & ~self.library.members.failed
        wet = self.library.members.max_depth_bins_m[chosen] > RUNOUT_DEPTH_M
        return EnsembleForecast(
            cascade=cascade,
            reach=reaches,
            selection=selection,
            shortfalls=tuple(shortfalls),
            populations=found,
            inundated_bins=wet.mean(axis=0) >= 0.5,
            classes=classes,
        )

    def _places(
        self, selection: Selection, populations: dict[str, BOOL]
    ) -> tuple[list[Reach], list[TransectArrival], list[Population], list[str]]:
        """Chance and time of arrival wherever the flow has not been seen, and what is missing."""
        reaches: list[Reach] = []
        arrivals: list[TransectArrival] = []
        found: list[Population] = []
        shortfalls: list[str] = []
        for j, tid in enumerate(self.library.manifest.transect_ids):
            if tid in selection.seen:
                continue
            reach = self._reach(j, populations)
            reaches.append(reach)
            outcome = self._arrival(j, populations, reach, selection.not_before_s[j])
            if outcome is None:
                continue
            arrival, missing, ranks = outcome
            arrivals.append(arrival)
            found.extend(ranks)
            shortfalls += missing
        return reaches, arrivals, found, shortfalls

    def _class(self, number: int, observations: Sequence[ArrivalObservation]) -> ClassForecast:
        """One volume class: an ordinary selection, and every number of it says which class."""
        selection = self.select(None, observations, volume_class=number)
        reaches, arrivals, found, missing = (
            self._places(selection, self._populations(selection))
            if selection.withheld is None
            else ([], [], [], [])
        )
        label = class_label(number)
        low, high = volume_class_edges()[number - 1 : number + 1]

        def marked(value: Range) -> Range:
            return value.model_copy(update={"notes": f"{label}. {value.notes}"})

        published = VolumeClass(
            class_number=number,
            class_count=VOLUME_CLASSES,
            label=label,
            volume_m3=_range(
                low,
                None,
                high,
                "m3",
                f"{label}. The edges of the class: a convention, no estimate.",
            ),
            used_volume_m3=_range(
                selection.volume_m3[0],
                None,
                selection.volume_m3[1],
                "m3",
                " ".join(selection.notes),
            ),
            widened=selection.volume_m3 != (low, high),
            runs_used=int(selection.members.sum()),
            transect_reach=[
                r.published().model_copy(update={"probability": marked(r.probability)})
                for r in reaches
            ]
            or None,
            transect_arrivals=[
                a.model_copy(
                    update={
                        "arrival_time_min": marked(a.arrival_time_min),
                        "peak_stage_m": None if a.peak_stage_m is None else marked(a.peak_stage_m),
                    }
                )
                for a in arrivals
            ],
            shortfalls=[
                *selection.shortfalls,
                *missing,
                *(
                    f"{r.transect_id}: none of the {r.selected} members used is known to arrive"
                    + (f", and {r.failed} failed" if r.failed else "")
                    + ", so no arrival time is given"
                    for r in reaches
                    if r.arrived == 0
                ),
            ],
        )
        return ClassForecast(published, selection, reaches, found)

    def predict(
        self,
        *,
        forecast_id: str,
        origin_time_utc: datetime,
        issued_utc: datetime | None = None,
        event_id: str | None = None,
        detection_id: str | None = None,
        volume_m3: tuple[float, float] | None = None,
        observations: Sequence[ArrivalObservation] = (),
        valley: BankRelief | None = None,
    ) -> CascadeForecast:
        """The contract object. Grid resolution is not an input: the library has one."""
        return self.forecast(
            forecast_id=forecast_id,
            origin_time_utc=origin_time_utc,
            issued_utc=issued_utc,
            event_id=event_id,
            detection_id=detection_id,
            volume_m3=volume_m3,
            observations=observations,
            valley=valley,
        ).cascade

    def _ground(self, chosen: BOOL) -> list[str]:
        """What holds for any run of this solver, as far as the bed's openings let it hold."""
        manifest, members = self.library.manifest, self.library.members
        out = list(PHYSICS_ASSUMPTIONS)
        if manifest.side_outlet_cells:
            out[out.index(CONDITIONING_ASSUMPTION)] = OPEN_CONDITIONING_ASSUMPTION
            lost = members.lateral_outflow_m3[chosen & ~members.failed]
            volume = members.parameters["release_volume_m3"][chosen & ~members.failed]
            share = float((lost / volume).max(initial=0.0))
            out.append(
                f"The bed lets water out sideways at {manifest.side_outlet_cells} cells, and what "
                f"leaves there never comes back. {int((lost > 0.0).sum())} of the {len(lost)} "
                "members used that ran to the end lost volume there, at most "
                f"{share:.2%} of their release. A reach that this shortens is not marked as open."
            )
        if manifest.added_cells:
            out.append(
                f"{manifest.added_cells} cells of ground were added outside the corridor. Water "
                "flows over them, and nothing there counts as having arrived on the river."
            )
        out += [
            bed.what_a_forecast_says
            for bed in NAMED_BEDS.values()
            if bed.sha256_60m == manifest.bed_sha256 and bed.what_a_forecast_says
        ]
        return out

    def _assumptions(
        self,
        selection: Selection,
        reaches: list[Reach],
        shortfalls: list[str],
        flips: dict[str, str],
        damming: str,
        populations: dict[str, BOOL],
        classes: list[ClassForecast],
    ) -> list[str]:
        manifest = self.library.manifest
        mu = next(p for p in PRIORS if p.name == "mu")
        shares = regime_shares(mu.low, mu.high)
        ranges = "; ".join(
            f"{p.name} {p.low:g} to {p.high:g} {p.unit}{' (log-uniform)' if p.log else ''}"
            for p in PRIORS
        )
        out = [not_ravaflow(manifest.solver_version)]
        if self.superseded is not None:
            out.append(self.superseded)
        if self.rejected is not None:
            out.append(self.rejected)
        if manifest.provenance == Provenance.synthetic:
            out.append(
                "SYNTHETIC: the ensemble behind this forecast was generated to test the software. "
                "No number here describes any flow."
            )
        out.append(f"{UNQUALIFIED_PREFIX} {'; '.join(shortfalls)}.")
        out += self._ground(selection.members)
        out += [
            f"Prior the members were drawn from: {ranges}. Several of these ranges have no source, "
            "and the lowest friction values were inferred by others from the timing of the August "
            "2026 Langtang event, so agreement with that event is not evidence of skill.",
            f"Mobility regimes: A is mu below {REGIME_SPLIT_MU:g} and B is mu from there up. "
            f"The prior puts {shares['A']:.3f} in A and {shares['B']:.3f} in B. That split is a "
            "convention, set by where the lowest mu was placed. It is not knowledge.",
            f"Members used: {int(selection.members.sum())} of {len(self.library.members)} "
            f"({int(populations['A'].sum())} in regime A, {int(populations['B'].sum())} in B). "
            + " ".join(selection.notes),
            f"Horizon: {manifest.horizon_s:g} s. Nothing is said about arrival after it. Arrival "
            f"is the first depth above {ARRIVAL_DEPTH_M:g} m.",
            " ".join([REACH_IS_A_SHARE, *(f"{r.sentence}." for r in reaches)])
            if reaches
            else "No chance of arrival is given: the flow was seen at the last place.",
            f"Bed: sha256 {manifest.bed_sha256}. "
            + (
                "On the design's second bed, reach within the horizon changes in "
                + "; ".join(f"{count} pairs at {tid}" for tid, count in flips.items())
                + "."
                if flips
                else "No second bed has been tried: every number here is conditional on this one."
            ),
            f"{NO_MODEL_ERROR_PREFIX} Each arrival and depth interval is the spread of "
            f"{manifest.solver_name} v{manifest.solver_version} at {manifest.resolution_m:g} m "
            "under the stated prior, widened only by the measured effect of a 30 m grid and of a "
            "second bed, each taken as 1 where it has not been measured. The runout interval is "
            "not widened. None of them contains an allowance for the difference between this "
            "simulator and a real flow.",
            BIAS_DIRECTIONS,
        ]
        if selection.seen:
            out.append(
                f"No forecast is given for {', '.join(selection.seen)}: the flow has been "
                "observed there or further on."
            )
        if classes:
            out.append(
                f"No volume is known. Besides the whole range, volume_classes answers for each of "
                f"{len(classes)} classes: "
                + "; ".join(
                    f"{c.published.class_number}: "
                    f"{_millions(c.published.volume_m3.low, c.published.volume_m3.high)}, "
                    + (
                        f"{c.published.runs_used} members"
                        if c.selection.withheld is None
                        else f"NO NUMBERS GIVEN, because {c.selection.withheld}"
                    )
                    + (
                        f", WIDENED to {_millions(*c.selection.volume_m3)}"
                        if c.published.widened
                        else ""
                    )
                    for c in classes
                )
                + ". A class without numbers is not ruled out, and one with many members is not "
                f"supported by that. {CLASSES_ARE_A_CONVENTION}"
            )
        out.append(damming)
        return out


def _read_report(directory: Path, library: Library) -> dict[str, Any] | None:
    """The calibration report beside a library, or None where there is none.

    A report about other tables would vouch for a library that nobody has checked.
    """
    path = directory / CALIBRATION_FILENAME
    if not path.exists():
        return None
    blocks = library.manifest.blocks
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        second = report["second"]
        about = {
            MAIN_BLOCK: report["library_sha256"],
            VERIFICATION_BLOCK: report["verification_sha256"],
            SECOND_BLOCK: None if second is None else second["verification_sha256"],
        }
        verification_shortfalls(report)
    except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError) as exc:
        raise LibraryError(f"{path} cannot be read: {type(exc).__name__}: {exc}") from exc
    other = [n for n, sha in about.items() if sha != (blocks[n].sha256 if n in blocks else None)]
    if other:
        raise LibraryError(f"{path} is about other tables than the ones here: {', '.join(other)}")
    for block in (report, second or report):
        judged = {row["transect"] for row in (*block["rows"], *block["unreached"])}
        if judged != set(library.manifest.transect_ids):
            raise LibraryError(f"{path} does not cover every transect: only {sorted(judged)}")
    return dict(report)


def _millions(low: float, high: float) -> str:
    return f"{low / 1e6:.3g} to {high / 1e6:.3g} million m3"


def _minutes(seconds: float | None) -> float | None:
    return None if seconds is None else seconds / 60.0


def _what_limits_mean(regimes: list[str]) -> str:
    if len(regimes) == 1:
        return (
            f"Every member used is in mobility regime {regimes[0]}, so the limits hold for that "
            f"regime only, at {REACH_CONFIDENCE:.0%}. Nothing is known about the other."
        )
    return (
        "The limits are what the share could be if the flow were known to be in one mobility "
        f"regime or the other, each at {REACH_CONFIDENCE:.0%}."
    )


def _how_bounded(bounds: OrderBounds) -> str:
    who = f"{bounds.known} members" + (f" and {bounds.failed} failed" if bounds.failed else "")
    if bounds.low is None:
        return (
            f"Not bounded by {who}: the failed members could hold every rank up to the bound, so "
            "the interval is the physical limits."
        )
    if not bounds.supports_tail:
        return (
            f"Smallest and largest of {who}. Too few for a 5 % bound: a new draw could miss each "
            f"end with probability {bounds.miss_probability:.2f}."
        )
    return (
        f"Rank {bounds.rank} from each end of {who}. A new draw from the same volumes, "
        "and consistent with the same observations if there are any, misses each end "
        "with probability at most 0.05."
    )


def _upper_bound_means(population: Population, horizon_s: float) -> str:
    hours = f"{horizon_s / 3600:g} h"
    if population.cut_off > CUT_OFF_MAX:
        return (
            f"The upper end is the horizon: read it as 'at least'. {population.cut_off:.0%} of the "
            f"members that could arrive were still under way after {hours}."
        )
    return (
        f"The upper end holds for a flow that arrives within {hours}. {population.cut_off:.0%} of "
        "the members that could arrive were still under way then."
    )
