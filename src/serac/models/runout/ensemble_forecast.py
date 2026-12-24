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
`low` and `high` are the k-th smallest and largest outcome of the members that arrived. A new draw
from the same prior, run through the same solver, falls outside either one at most 5 % of the time.
That is a statement about **the simulator**. It contains no allowance for the difference between the
simulator and a real flow, so the early bound is not a safe earliest time for a real flow. Every
forecast says this in `assumptions[]`.

ADR-0019; `reports/runout_v2/PREREGISTRATION.md`, sections 2 and 3.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from serac.domain.common import Range
from serac.domain.forecast import (
    CascadeForecast,
    ConfidenceTier,
    DammingEstimate,
    ForecastModel,
    ModelProvenance,
    TransectArrival,
)
from serac.domain.manifest import Provenance
from serac.models.runout.assumptions import PHYSICS_ASSUMPTIONS
from serac.models.runout.cascade import DAMMING_V0_LABEL, MIN_CHANNEL_DEPTH_M
from serac.models.runout.design_v2 import (
    PRIORS,
    REGIME_SPLIT_MU,
    REGIMES,
    regime_shares,
)
from serac.models.runout.library import (
    ARRIVAL_DEPTH_M,
    RUNOUT_DEPTH_M,
    SLAB_HALF_WIDTH_M,
    GridSensitivity,
    Library,
    LibraryError,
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

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

FORECASTER_NAME = "serac-swe-voellmy-ensemble"
FORECASTER_VERSION = "2.0.0"
MODEL_SOURCE_REF = "serac-swe-voellmy-ensemble-v2"

MIN_WINDOW_MEMBERS = 128
"""A volume window is widened until it holds this many members."""
WINDOW_STEP = 1.05

GRID_MEDIAN_MAX = 0.10
GRID_P90_MAX = 0.20
GRID_REACH_DISAGREEMENTS_MAX = 3
"""Beyond any of these the grid does not resolve arrival at a transect (gate G-grid)."""

DAMMING_INDEX_THRESHOLD = 1.0
"""A deposit as deep as the channel. Stated, not estimated: there is no inventory of dams here."""

NO_MODEL_ERROR_PREFIX = "No model-error term."
MODEL_ERROR_PREFIX = "Model-error term:"
"""Every forecast carries exactly one of these two sentences. v2.0 has no model-error term."""

BIAS_DIRECTIONS = (
    "Known directions of bias. Late: the release starts at rest, so the fall from the detachment "
    "adds no speed, and flow loses momentum where the grid turns a channel into corners. Early: a "
    "resting layer creeps downhill, unless the solver version named above removes it. The early "
    "bound is therefore not a safe earliest time for a real flow."
)
REACH_NOT_IN_CONTRACT = (
    "The forecast contract has no field for a reach probability, so it is stated here. A transect "
    "listed under transect_arrivals is one that at least one member reached, however unlikely."
)
DAMMING_NO_GEOMETRY = (
    "Damming not assessed (null, which does not mean no dam is expected): the caller supplied no "
    "valley geometry, and without bank heights a deposit depth says nothing about blocking."
)


class SupersededLibraryError(ValueError):
    """The stored ensemble comes from another solver than the one in this tree."""


class OutsideDesignError(ValueError):
    """What the caller asks for lies wholly outside the parameters the ensemble was drawn from."""


class BankRelief(Protocol):
    """The part of the measured valley geometry that damming needs.

    `serac.models.runout.valley.ValleyGeometry`, on the branch that measures it, satisfies this.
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
    """Which members a forecast uses, and why."""

    members: BOOL
    volume_m3: tuple[float, float]
    volume_known: bool
    qualified: bool
    notes: tuple[str, ...]
    seen: tuple[str, ...] = ()
    """Transects the flow has been observed at or beyond: there is nothing left to forecast."""


@dataclass(frozen=True)
class Reach:
    """The probability of arrival at one transect within the horizon.

    Not in the published contract yet: a field for it waits for the owner's agreement (ADR-0019).
    """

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
            f"{self.transect_id}: probability of arrival within {self.horizon_s / 3600:g} h is "
            f"{p.best:.2f}, limits {p.low:.2f} to {p.high:.2f} "
            f"({self.arrived} of {self.selected} members arrived, {self.stopped_short} stopped "
            f"short, {self.censored} still moving, {self.failed} failed; sampling limits "
            f"{self.sampling_low:.2f} to {self.sampling_high:.2f})"
        )


@dataclass(frozen=True)
class Population:
    """The ranks behind one published interval, before the grid allowance and any floor."""

    transect_id: str
    population: str
    """`all`, `A` or `B`."""
    arrival_s: OrderBounds


@dataclass(frozen=True)
class EnsembleForecast:
    """The contract object, and what the contract has no field for."""

    cascade: CascadeForecast
    reach: list[Reach]
    selection: Selection
    populations: list[Population] = field(default_factory=list)
    inundated_bins: BOOL = field(default_factory=lambda: np.zeros(0, dtype=bool))
    """Corridor bins at least half of the selected members put under more than 1 m."""


def grid_resolves(grid: GridSensitivity) -> bool:
    return (
        grid.median_abs_log_ratio is not None
        and grid.p90_abs_log_ratio is not None
        and grid.median_abs_log_ratio <= GRID_MEDIAN_MAX
        and grid.p90_abs_log_ratio <= GRID_P90_MAX
        and grid.reach_disagreements <= GRID_REACH_DISAGREEMENTS_MAX
    )


def _range(
    low: float, best: float | None, high: float, unit: str, notes: str | None = None
) -> Range:
    return Range(
        low=low, best=best, high=high, unit=unit, source_refs=[MODEL_SOURCE_REF], notes=notes
    )


class EnsembleForecaster:
    """Turns a stored ensemble into `CascadeForecast`s.

    Refuses a library from another solver version, or from the same version with different source.
    `allow_superseded=True` lifts the refusal for looking at old evidence. The forecast is then
    `unqualified` and says SUPERSEDED.
    """

    def __init__(self, library: Library, *, allow_superseded: bool = False) -> None:
        manifest = library.manifest
        notice = superseded_notice(manifest.solver_version)
        if notice is None and manifest.solver_source_sha256 != solver_source_sha256():
            notice = (
                f"SUPERSEDED: this ensemble names solver v{SOLVER_VERSION}, but the source of that "
                "solver has changed since the ensemble was run."
            )
        if notice is not None and not allow_superseded:
            raise SupersededLibraryError(
                f"refusing to forecast from an ensemble of another solver. {notice}"
            )
        self.library = library
        self.superseded = notice
        self._mu = library.members.parameters["mu"]
        self._volume = library.members.parameters["release_volume_m3"]

    @classmethod
    def load(cls, directory: Path, *, allow_superseded: bool = False) -> EnsembleForecaster:
        return cls(Library.load(directory), allow_superseded=allow_superseded)

    # -- selection -------------------------------------------------------------------------------

    def select(
        self,
        volume_m3: tuple[float, float] | None = None,
        observations: Sequence[ArrivalObservation] = (),
    ) -> Selection:
        """The members consistent with what is known. Never looks at the outcome being forecast."""
        members = self.library.members
        prior = next(p for p in PRIORS if p.name == "release_volume_m3")
        qualified = volume_m3 is not None
        notes: list[str] = []
        if volume_m3 is None:
            chosen = np.ones(len(members), dtype=bool)
            window = (prior.low, prior.high)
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
                qualified = False
                notes.append(
                    f"The volume interval supplied, {asked_low:.3g} to {asked_high:.3g} m3, runs "
                    "outside the ensemble. Only the overlap is used."
                )
            window, chosen = (low, high), self._in_window(low, high)
            while chosen.sum() < MIN_WINDOW_MEMBERS and window != (prior.low, prior.high):
                window = (
                    max(window[0] / WINDOW_STEP, prior.low),
                    min(window[1] * WINDOW_STEP, prior.high),
                )
                chosen = self._in_window(*window)
            if window != (low, high):
                notes.append(
                    f"The volume interval was widened from {low:.3g} to {high:.3g} m3, to "
                    f"{window[0]:.3g} to {window[1]:.3g} m3, to hold at least "
                    f"{MIN_WINDOW_MEMBERS} members."
                )

        seen: list[str] = []
        ids = self.library.manifest.transect_ids
        for observation in observations:
            if observation.transect_id not in ids:
                raise KeyError(f"no transect {observation.transect_id!r}; there are {ids}")
            consistent = self._consistent(observation)
            # A failed member may or may not have matched. It stays, and counts against each bound.
            kept = chosen & (consistent | members.failed)
            if observation.arrived:
                seen.extend(ids[: ids.index(observation.transect_id) + 1])
            if not (chosen & consistent).any():
                qualified = False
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
        return Selection(
            members=chosen,
            volume_m3=window,
            volume_known=volume_m3 is not None,
            qualified=qualified,
            notes=tuple(notes),
            seen=tuple(tid for tid in ids if tid in seen),
        )

    def _in_window(self, low: float, high: float) -> BOOL:
        out: BOOL = (self._volume >= low) & (self._volume <= high)
        return out

    def _consistent(self, observation: ArrivalObservation) -> BOOL:
        """Members whose arrival there, widened by the grid allowance, overlaps the observation."""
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

    def _allowance(self, transect_id: str) -> tuple[float, float]:
        grid = self.library.manifest.grid.get(transect_id)
        return (grid.early, grid.late) if grid else (0.0, 0.0)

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
        lows, highs = [], []
        for regime in REGIMES:
            which = populations[regime]
            size = int(which.sum())
            if size == 0:
                continue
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
                f"Of arrival within {manifest.horizon_s / 3600:g} h. The limits are what the "
                "probability could be if the flow were known to be in one mobility regime or the "
                f"other, each at {REACH_CONFIDENCE:.0%}.",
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

    def _arrival(
        self, j: int, populations: dict[str, BOOL], reach: Reach
    ) -> tuple[TransectArrival, bool, list[Population]] | None:
        """The arrival and depth at transect `j`, given that the flow gets there.

        The flag is False when a bound could not be supported by the members.
        """
        members = self.library.members
        manifest = self.library.manifest
        transect = manifest.transects[j]
        floor = transect.chainage_m / manifest.velocity_cap_m_s
        early, late = self._allowance(transect.transect_id)
        arrived = members.status[:, j] == Status.arrived
        found: list[Population] = []
        published: dict[str, tuple[float, float | None, float]] = {}
        for name, which in populations.items():
            bounds = order_bounds(
                members.arrival_s[which & arrived, j], int((which & members.failed).sum())
            )
            if bounds is None:
                continue
            found.append(Population(transect.transect_id, name, bounds))
            # The floor limits only the widening. It never moves a bound inside a member's arrival.
            low = (
                floor
                if bounds.low is None
                else min(bounds.low, max(bounds.low * math.exp(-early), floor))
            )
            high = (
                manifest.horizon_s
                if bounds.high is None
                else min(bounds.high * math.exp(late), manifest.horizon_s)
            )
            published[name] = (low / 60.0, _minutes(bounds.best), high / 60.0)
        if "all" not in published:
            return None

        bounds = found[0].arrival_s
        supported = bounds.low is not None
        low, best, high = published["all"]
        notes = [
            f"Minutes after the origin time, given arrival; {reach.sentence}.",
            _how_bounded(bounds),
        ]
        for regime, meaning in zip(
            REGIMES, (f"mu below {REGIME_SPLIT_MU:g}", f"mu from {REGIME_SPLIT_MU:g}"), strict=True
        ):
            if regime in published:
                a, _, b = published[regime]
                known = next(p.arrival_s.known for p in found if p.population == regime)
                notes.append(f"If regime {regime} ({meaning}): {a:.1f} to {b:.1f} min ({known}).")
            else:
                notes.append(f"No member of regime {regime} ({meaning}) arrives.")

        depth = order_bounds(members.peak_depth_m[populations["all"] & arrived, j], bounds.failed)
        stage = None
        if depth is not None and depth.low is not None and depth.high is not None:
            stage = _range(
                depth.low,
                depth.best,
                depth.high,
                "m",
                f"Largest depth within {SLAB_HALF_WIDTH_M:g} m of the transect, given arrival. "
                + _how_bounded(depth),
            )
        return (
            TransectArrival(
                transect_id=transect.transect_id,
                arrival_time_min=_range(low, best, high, "min", " ".join(notes)),
                peak_stage_m=stage,
            ),
            supported,
            found,
        )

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
            f"Damming ({DAMMING_V0_LABEL}): the share of members whose final deposit is at least "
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
        manifest = self.library.manifest
        selection = self.select(volume_m3, observations)
        populations = self._populations(selection)
        qualified = (
            selection.qualified
            and self.superseded is None
            and manifest.provenance == Provenance.derived
        )

        reaches: list[Reach] = []
        arrivals: list[TransectArrival] = []
        found: list[Population] = []
        unresolved: list[str] = []
        for j, tid in enumerate(manifest.transect_ids):
            if tid in selection.seen:
                continue
            reach = self._reach(j, populations)
            reaches.append(reach)
            outcome = self._arrival(j, populations, reach)
            if outcome is None:
                continue
            arrival, supported, ranks = outcome
            arrivals.append(arrival)
            found.extend(ranks)
            qualified = qualified and supported
            grid = manifest.grid.get(tid)
            if grid is None or not grid_resolves(grid):
                unresolved.append(tid)
        qualified = qualified and not unresolved

        runout, supported = self._runout(selection.members)
        qualified = qualified and supported
        damming, damming_statement = self._damming(populations, valley)
        issued = max(issued_utc or datetime.now(tz=UTC), origin_time_utc)
        low, high = selection.volume_m3
        cascade = CascadeForecast(
            forecast_id=forecast_id,
            aoi_id=manifest.aoi_id,
            event_id=event_id,
            detection_id=detection_id,
            issued_utc=issued,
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
            damming=damming,
            model=ForecastModel(
                name=FORECASTER_NAME,
                version=FORECASTER_VERSION,
                provenance=ModelProvenance.surrogate,
            ),
            confidence_tier=ConfidenceTier.low if qualified else ConfidenceTier.unqualified,
            assumptions=self._assumptions(
                selection, reaches, unresolved, damming_statement, populations
            ),
        )
        chosen = populations["all"] & ~self.library.members.failed
        wet = self.library.members.max_depth_bins_m[chosen] > RUNOUT_DEPTH_M
        return EnsembleForecast(
            cascade=cascade,
            reach=reaches,
            selection=selection,
            populations=found,
            inundated_bins=wet.mean(axis=0) >= 0.5,
        )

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

    def _assumptions(
        self,
        selection: Selection,
        reaches: list[Reach],
        unresolved: list[str],
        damming: str,
        populations: dict[str, BOOL],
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
        if manifest.provenance == Provenance.synthetic:
            out.append(
                "SYNTHETIC: the ensemble behind this forecast was generated to test the software. "
                "No number here describes any flow."
            )
        out += PHYSICS_ASSUMPTIONS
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
            " ".join([REACH_NOT_IN_CONTRACT, *(f"{r.sentence}." for r in reaches)]),
            f"{NO_MODEL_ERROR_PREFIX} Each interval is the spread of {manifest.solver_name} "
            f"v{manifest.solver_version} at {manifest.resolution_m:g} m under the stated prior, "
            "widened only by the measured 30 m to 60 m grid factor. It contains no allowance for "
            "the difference between this simulator and a real flow.",
            BIAS_DIRECTIONS,
        ]
        if not manifest.grid:
            out.append("The 30 m to 60 m grid factor has not been measured. It was taken as 1.")
        elif unresolved:
            out.append(
                f"The grid does not resolve arrival at {', '.join(unresolved)}, so this forecast "
                "is unqualified."
            )
        if selection.seen:
            out.append(
                f"No forecast is given for {', '.join(selection.seen)}: the flow has been "
                "observed there or further on."
            )
        out.append(damming)
        return out


def _minutes(seconds: float | None) -> float | None:
    return None if seconds is None else seconds / 60.0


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
        f"Rank {bounds.rank} from each end of {who}. A new draw from the prior misses each end "
        "with probability at most 0.05."
    )
