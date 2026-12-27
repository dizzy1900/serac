"""Event packs: what the benchmark knows about each event, with inputs and outcomes kept apart.

One directory per event under `data/benchmark/runout/`:

* `inputs.json`        what a forecast may use: pre-event terrain, the release, the path, the
                       places scored. The protocol's list of barred inputs is enforced here.
* `observations.json`  what happened, with the quote and hash each figure rests on.
* `path.csv`           the flow path traced on pre-event terrain.

The split is the blindness rule made mechanical. `load_inputs` never opens `observations.json`,
the runner imports only `load_inputs`, and a test asserts that it stays that way.
"""

from __future__ import annotations

import json
import math
from datetime import date
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Literal, Self

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.special import ndtri

from serac.domain.common import DOI_PATTERN, SHA256_PATTERN, URL_PATTERN
from serac.domain.manifest import Provenance
from serac.errors import SeracError

PACKS_DIR = Path("data/benchmark/runout")
TRACINGS_DIR = PurePosixPath("data/benchmark/observations")
FROZEN_OUTLINES_DIR = TRACINGS_DIR / "outlines"
"""The only traced lines that may be scored. The files beside them hold several lines each."""
SYNTHETIC_PREFIX = "tests/fixtures/synthetic/"
_CONFIG = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

F64 = NDArray[np.float64]


class PackError(SeracError):
    """An event pack is missing, malformed or breaks a rule of the protocol."""


class Basis(StrEnum):
    """What kind of number this is. The protocol marks every number the same way."""

    published = "published"
    measured = "measured"
    """Measured by this project from a downloaded open file; not a published figure."""
    design = "design"
    """A choice made by the protocol. Not evidence of anything."""


class Family(StrEnum):
    """Endpoint families. Each has its own structural error in section 6.4."""

    reach = "reach"
    arrival = "arrival"
    area = "area"
    thickness = "thickness"
    run_up = "run_up"


class Role(StrEnum):
    primary = "primary"
    secondary = "secondary"
    descriptive = "descriptive"


class Quantity(StrEnum):
    """What a member must report to be compared with an observation. All in SI except km, km2."""

    reach_km = "reach_km"
    arrival_s = "arrival_s"
    duration_s = "duration_s"
    speed_m_s = "speed_m_s"
    area_km2 = "area_km2"
    thickness_m = "thickness_m"
    run_up_m = "run_up_m"


FAMILY_OF: dict[Quantity, Family] = {
    Quantity.reach_km: Family.reach,
    Quantity.arrival_s: Family.arrival,
    Quantity.duration_s: Family.arrival,
    Quantity.speed_m_s: Family.arrival,
    Quantity.area_km2: Family.area,
    Quantity.thickness_m: Family.thickness,
    Quantity.run_up_m: Family.run_up,
}


class Source(BaseModel):
    """Bytes that were fetched, and the words in them that carry the figure."""

    model_config = _CONFIG

    key: str = Field(min_length=1, description="key in PREREGISTRATION.md section 17, or new")
    url: str = Field(pattern=URL_PATTERN)
    doi: str | None = Field(default=None, pattern=DOI_PATTERN)
    sha256: str = Field(pattern=SHA256_PATTERN)
    quote: str | None = Field(default=None, max_length=160)
    """Verbatim from the fetched bytes. Null only for a measurement on a data file."""


class Interval(BaseModel):
    """A plain interval with the kind of number each end is."""

    model_config = _CONFIG

    low: float
    high: float
    unit: str = Field(min_length=1)
    basis: Basis
    sources: list[Source] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.low > self.high:
            raise ValueError(f"low={self.low} exceeds high={self.high}")
        if self.basis is not Basis.design and not self.sources:
            raise ValueError("a published or measured interval must cite the bytes it came from")
        return self

    @property
    def middle(self) -> float:
        return 0.5 * (self.low + self.high)


# -- inputs ----------------------------------------------------------------------------------------


class Terrain(BaseModel):
    """One terrain surface. A surface acquired after the event cannot be constructed."""

    model_config = _CONFIG

    product: str = Field(min_length=1)
    urls: list[str] = Field(min_length=1)
    acquired_from: date
    acquired_to: date
    acquired_source: Source
    path: str = Field(min_length=1, description="repo-relative path of the grid as used")
    sha256: str = Field(pattern=SHA256_PATTERN)
    committed: bool = Field(description="False when the licence keeps the file out of git")
    epsg: int
    cell_m: float = Field(gt=0)
    bounds: tuple[float, float, float, float] = Field(description="west, south, east, north")
    resampling: Literal["bilinear", "average", "none"]
    vertical_datum: str = Field(min_length=1)
    includes_release: bool = Field(
        description="True when the released mass is still part of this surface, so the bed under "
        "it is this surface minus the release thickness"
    )
    licence: str = Field(min_length=1)
    notes: str | None = None


class ReleaseGrid(BaseModel):
    """A published release-thickness grid."""

    model_config = _CONFIG

    path: str
    sha256: str = Field(pattern=SHA256_PATTERN)
    committed: bool
    slope_normal: bool = Field(description="True when the grid is thickness normal to the slope")
    source: Source
    integrated_volume_m3: float = Field(gt=0, description="vertical-depth integral, measured")


class Release(BaseModel):
    model_config = _CONFIG

    volume_m3: Interval
    volume_is_normal: bool = Field(
        default=False, description="True when `volume_m3` is a mean plus or minus one stated error"
    )
    rock_fraction: Interval | None
    top_elevation_m: Interval
    grid: ReleaseGrid | None = None
    outline_path: str | None = Field(
        default=None, description="GeoJSON source outline, for sites without a thickness grid"
    )
    outline_sha256: str | None = Field(
        default=None,
        pattern=SHA256_PATTERN,
        exclude_if=lambda value: value is None,
        description="hash of `outline_path`; required with it, and left out of a pack without one",
    )
    missing: str | None = Field(
        default=None, description="what still has to be produced before a run, if anything"
    )

    @model_validator(mode="after")
    def _runnable_or_says_why(self) -> Self:
        if self.grid is None and self.outline_path is None and not self.missing:
            raise ValueError("a release with neither grid nor outline must say what is missing")
        if (self.outline_path is None) != (self.outline_sha256 is None):
            raise ValueError("a source outline comes with its sha256, and only then")
        return self


class PathSpec(BaseModel):
    model_config = _CONFIG

    path: str
    sha256: str = Field(pattern=SHA256_PATTERN)
    epsg: int
    length_km: float = Field(gt=0)
    traced_on: str = Field(min_length=1)
    start_rule: str = Field(min_length=1)
    start_cell: tuple[int, int] | None = Field(
        description="Row and column the trace starts from, which with the terrain is enough to "
        "trace it again. None when the path was joined from two surfaces"
    )


class Transect(BaseModel):
    """A place, not an outcome. `low` and `high` bound where along the path it lies."""

    model_config = _CONFIG

    id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    name: str
    chainage_km: Interval
    half_width_m: float = Field(default=1000.0, gt=0)


class Region(BaseModel):
    """Part of the grid over which an area is counted, fixed from pre-event terrain."""

    model_config = _CONFIG

    id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    rule: str = Field(min_length=1)
    max_elevation_m: float | None = Field(
        default=None, description="count only cells at or below this pre-event elevation"
    )


class Sink(BaseModel):
    """A lake: what enters it leaves the model."""

    model_config = _CONFIG

    name: str
    max_elevation_m: float
    basis: Basis


class EventInputs(BaseModel):
    """Everything a forecast of this event may use."""

    model_config = _CONFIG

    provenance: Provenance
    site: str = Field(pattern=r"^[A-Z]{3}$")
    event_id: str
    name: str
    event_date: date
    terrain: Terrain
    release: Release
    flow_path: PathSpec
    baseline_terrain: Terrain | None = Field(
        default=None,
        description="open pre-event surface the path is traced on, where `terrain` cannot be",
    )
    transects: list[Transect] = Field(default_factory=list)
    regions: list[Region] = Field(default_factory=list)
    sink: Sink | None = None
    time_limit_s: float = Field(gt=0, description="design: section 13's planning value")
    blockers: list[str] = Field(
        default_factory=list, description="why this event cannot be run yet, apart from the solver"
    )
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _protocol_rules(self) -> Self:
        if self.terrain.acquired_to >= self.event_date:
            raise ValueError(
                f"{self.event_id}: terrain window ends {self.terrain.acquired_to}, not before the "
                f"event on {self.event_date}; section 4 bars terrain acquired after the event"
            )
        other = self.baseline_terrain
        if other is not None and other.acquired_to >= self.event_date:
            raise ValueError(f"{self.event_id}: the baseline terrain may postdate the event")
        if self.release.missing and not self.blockers:
            raise ValueError(f"{self.event_id}: the release is incomplete, so a blocker is needed")
        return self

    @property
    def path_terrain(self) -> Terrain:
        """The surface `flow_path` was traced on, which is what the baselines use."""
        return self.baseline_terrain or self.terrain

    def region(self, region_id: str) -> Region:
        for candidate in self.regions:
            if candidate.id == region_id:
                return candidate
        raise PackError(f"{self.event_id}: no region {region_id!r}")

    def transect(self, transect_id: str) -> Transect:
        for candidate in self.transects:
            if candidate.id == transect_id:
                return candidate
        raise PackError(f"{self.event_id}: no transect {transect_id!r}")


# -- observations ----------------------------------------------------------------------------------


class AreaOf(StrEnum):
    deposit = "deposit"
    """Cells still covered when the run ends."""
    footprint = "footprint"
    """Cells covered at any time, source and path included."""


class Shape(StrEnum):
    interval = "interval"
    """Uniform between `low` and `high`."""
    normal = "normal"
    """Mean and one standard deviation, carried as `low` = mean - sd, `high` = mean + sd."""
    at_least = "at_least"
    """Only a lower bound is known. Never scored with the ranked probability score."""


class Reading(BaseModel):
    """One of several values the sources give for a quantity they do not agree on."""

    model_config = _CONFIG

    label: str = Field(pattern=r"^[a-z0-9_]+$")
    low: float = Field(gt=0)
    high: float = Field(gt=0)
    basis: Basis
    sources: list[Source] = Field(min_length=1)
    notes: str = Field(min_length=1)


class Observation(BaseModel):
    """One observed quantity with the uncertainty used for it.

    `readings` is filled when sources contradict each other and nothing at hand settles which is
    right. `low` and `high` then span all of them. The rules that read the endpoint are checked
    with the span and with each reading alone (`rules.settle`).
    """

    model_config = _CONFIG

    id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    quantity: Quantity
    role: Role
    in_likelihood: bool = False
    shape: Shape = Shape.interval
    low: float = Field(gt=0)
    high: float = Field(gt=0)
    value_basis: Basis
    uncertainty_basis: Basis
    uncertainty_note: str = Field(min_length=1)
    transect_id: str | None = None
    region_id: str | None = None
    area_of: AreaOf | None = None
    lower_bound_only: bool = Field(
        default=False,
        description="the flow went on past this point, so the figure bounds the true one below",
    )
    sources: list[Source] = Field(min_length=1)
    readings: list[Reading] = Field(default_factory=list)
    on_traced_ground: bool = Field(
        default=False,
        exclude_if=lambda value: value is False,
        description="count an area only inside the event's `traced_ground`",
    )
    caveat: str | None = Field(
        default=None,
        min_length=1,
        exclude_if=lambda value: value is None,
        description="what a reader must know about the figure; printed beside its score",
    )
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.low > self.high:
            raise ValueError(f"{self.id}: low={self.low} exceeds high={self.high}")
        if self.readings:
            labels = {r.label for r in self.readings}
            if len(labels) < 2 or len(labels) < len(self.readings):
                raise ValueError(f"{self.id}: a contested value needs two or more named readings")
            if any(r.low > r.high for r in self.readings):
                raise ValueError(f"{self.id}: a reading runs backwards")
            span = min(r.low for r in self.readings), max(r.high for r in self.readings)
            if span != (self.low, self.high) or self.shape is not Shape.interval:
                raise ValueError(f"{self.id}: a contested value spans its readings, {span}")
        if self.shape is Shape.normal and self.low == self.high:
            raise ValueError(f"{self.id}: a normal observation needs a non-zero error")
        if (self.quantity is Quantity.arrival_s) != (self.transect_id is not None):
            raise ValueError(f"{self.id}: an arrival, and only an arrival, names a transect")
        if (self.quantity is Quantity.area_km2) != (self.area_of is not None):
            raise ValueError(f"{self.id}: an area, and only an area, says what it is the area of")
        if self.on_traced_ground and self.quantity is not Quantity.area_km2:
            raise ValueError(f"{self.id}: only an area is counted on the traced ground")
        if self.value_basis is Basis.published and not any(s.quote for s in self.sources):
            raise ValueError(f"{self.id}: a published figure needs the words it was read from")
        if self.value_basis is Basis.design:
            raise ValueError(f"{self.id}: an observed value cannot be a design choice")
        return self

    @property
    def family(self) -> Family:
        return FAMILY_OF[self.quantity]

    @property
    def middle(self) -> float:
        return 0.5 * (self.low + self.high)

    def alone(self) -> dict[str, Observation]:
        """The observation as it would stand if one reading were the right one, for each."""
        return {
            r.label: self.model_copy(update={"low": r.low, "high": r.high, "readings": []})
            for r in self.readings
        }

    def quadrature(self, points: int = 41) -> F64:
        """Equally weighted values standing for the observation's own uncertainty."""
        if self.shape is Shape.at_least:
            raise PackError(f"{self.id}: a lower bound has no distribution to average over")
        if self.low == self.high:
            return np.array([self.low])
        p = (np.arange(points) + 0.5) / points
        if self.shape is Shape.normal:
            values: F64 = self.middle + 0.5 * (self.high - self.low) * ndtri(p)
            if values[0] <= 0:
                raise PackError(f"{self.id}: the stated error reaches zero or below")
            return values
        return np.asarray(self.low + (self.high - self.low) * p, dtype=np.float64)

    def plausible(self) -> tuple[float, float]:
        """The interval used by the calibration and lateness rules: 95% for a stated error."""
        if self.shape is Shape.normal:
            half = 1.959964 * 0.5 * (self.high - self.low)
            return self.middle - half, self.middle + half
        return self.low, self.high if self.shape is not Shape.at_least else math.inf


class OutlineKind(StrEnum):
    polygon = "polygon"
    trimlines = "trimlines"


class Outline(BaseModel):
    """A mapped footprint. Trimlines say which side was hit, not where the flow ended."""

    model_config = _CONFIG

    kind: OutlineKind
    path: str
    sha256: str = Field(pattern=SHA256_PATTERN)
    committed: bool
    epsg: int
    source: Source
    caveat: str | None = Field(
        default=None,
        min_length=1,
        exclude_if=lambda value: value is None,
        description="what a reader must know about the line; printed beside its score",
    )
    notes: str | None = None

    @model_validator(mode="after")
    def _frozen_lines_only(self) -> Self:
        path = PurePosixPath(self.path)
        if ".." in path.parts:
            raise ValueError(f"{self.path}: an outline is named by its plain path")
        if path.is_relative_to(TRACINGS_DIR) and not self.traced:
            raise ValueError(
                f"{self.path}: only the frozen outlines in {FROZEN_OUTLINES_DIR}/ may be scored"
            )
        return self

    @property
    def traced(self) -> bool:
        """True for a line of this project's own tracers, false for a published one."""
        return PurePosixPath(self.path).parent == FROZEN_OUTLINES_DIR


class TracedGround(BaseModel):
    """The ground the tracers covered. Cells outside it count neither for nor against a forecast.

    A traced line begins where its tracers chose to begin and not at the source, so flow above
    that place is no error. A cell is inside when its centre is (AMENDMENTS.md, A26).
    """

    model_config = _CONFIG

    epsg: int
    min_easting_m: float | None = None
    min_northing_m: float | None = None
    max_northing_m: float | None = None
    on_land_only: bool = Field(description="True to leave out the lake of the event's inputs")
    rule: str = Field(min_length=1)

    @model_validator(mode="after")
    def _limits_something(self) -> Self:
        south, north = self.min_northing_m, self.max_northing_m
        if self.min_easting_m is None and south is None and north is None:
            raise ValueError("traced ground needs at least one limit")
        if south is not None and north is not None and south >= north:
            raise ValueError("the southern limit lies north of the northern one")
        return self


class DepthRaster(BaseModel):
    """Observed deposit thickness on the event's own grid."""

    model_config = _CONFIG

    path: str
    sha256: str = Field(pattern=SHA256_PATTERN)
    committed: bool
    source: Source
    error_m: float = Field(gt=0, description="design: the larger of this and `error_share`")
    error_share: float = Field(gt=0, lt=1)


class FallGeometry(BaseModel):
    """Drop, length and volume of the whole event, which B2 regresses."""

    model_config = _CONFIG

    drop_m: Interval
    length_km: Interval
    volume_m3: Interval
    stopped_naturally: bool = Field(
        description="False when the flow went on past `length_km` or entered water there"
    )
    notes: str | None = None

    @property
    def tangent(self) -> float:
        return self.drop_m.middle / (1000.0 * self.length_km.middle)


class EventObservations(BaseModel):
    """What happened. Never read before the forecast it is compared with has been hashed."""

    model_config = _CONFIG

    provenance: Provenance
    site: str = Field(pattern=r"^[A-Z]{3}$")
    event_id: str
    endpoints: list[Observation] = Field(min_length=1)
    fall: FallGeometry
    mean_front_speed_m_s: Interval
    other_area_km2: Interval | None = Field(
        default=None,
        description="area the event covered, for a site with no scored area; only B7 reads it",
    )
    outline: Outline | None = None
    traced_ground: TracedGround | None = Field(default=None, exclude_if=lambda value: value is None)
    deposit: DepthRaster | None = None
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _one_primary(self) -> Self:
        ids = [o.id for o in self.endpoints]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.event_id}: duplicate endpoint ids")
        if self.other_area_km2 and any(o.quantity is Quantity.area_km2 for o in self.endpoints):
            raise ValueError(f"{self.event_id}: the area is already an endpoint")
        if self.traced_ground is None:
            if self.outline is not None and self.outline.traced:
                raise ValueError(f"{self.event_id}: a traced outline needs its traced ground")
            if any(o.on_traced_ground for o in self.endpoints):
                raise ValueError(f"{self.event_id}: an endpoint names a traced ground not given")
        primary = [o for o in self.endpoints if o.role is Role.primary]
        if len(primary) > 1:
            raise ValueError(f"{self.event_id}: more than one primary endpoint")
        families = [o.family for o in self.endpoints if o.in_likelihood or o.role is Role.primary]
        if len(set(families)) != len(families):
            raise ValueError(
                f"{self.event_id}: the likelihood takes at most one endpoint from each family"
            )
        return self

    @property
    def primary(self) -> Observation:
        for candidate in self.endpoints:
            if candidate.role is Role.primary:
                return candidate
        raise PackError(f"{self.event_id}: no primary endpoint")

    @property
    def area_km2(self) -> float | None:
        """One figure for the area covered, scored or not: the geometric middle of its interval."""
        found = [o for o in self.endpoints if o.quantity is Quantity.area_km2]
        area = found[0] if found else self.other_area_km2
        return None if area is None else math.sqrt(area.low * area.high)

    def endpoint(self, endpoint_id: str) -> Observation:
        for candidate in self.endpoints:
            if candidate.id == endpoint_id:
                return candidate
        raise PackError(f"{self.event_id}: no endpoint {endpoint_id!r}")

    @property
    def likelihood_endpoints(self) -> list[Observation]:
        return [o for o in self.endpoints if o.in_likelihood or o.role is Role.primary]


# -- loading ---------------------------------------------------------------------------------------


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PackError(f"{path} could not be read: {exc}") from exc


def _check_provenance(provenance: Provenance, path: Path) -> None:
    under_synthetic = SYNTHETIC_PREFIX in path.as_posix()
    if (provenance is Provenance.synthetic) != under_synthetic:
        raise PackError(
            f"{path}: provenance {provenance.value!r} does not belong there; synthetic packs live "
            f"only under {SYNTHETIC_PREFIX}, and nothing else does"
        )


def load_inputs(root: Path, event_id: str) -> EventInputs:
    """Read `inputs.json` for one event. Never touches the observations."""
    path = root / event_id / "inputs.json"
    pack = EventInputs.model_validate_json(_read(path))
    _check_provenance(pack.provenance, path)
    if pack.event_id != event_id:
        raise PackError(f"{path}: holds {pack.event_id!r}")
    return pack


def load_observations(root: Path, event_id: str) -> EventObservations:
    """Read `observations.json` for one event."""
    path = root / event_id / "observations.json"
    pack = EventObservations.model_validate_json(_read(path))
    _check_provenance(pack.provenance, path)
    if pack.event_id != event_id:
        raise PackError(f"{path}: holds {pack.event_id!r}")
    return pack


def scoring_files(root: Path, event_id: str) -> dict[str, str]:
    """The files one event is scored with, path to sha256: its outline and its deposit raster.

    For checking before a freeze that they are there. Nothing else in `observations.json` is
    returned, and the files themselves are not opened.
    """
    observed = load_observations(root, event_id)
    return {f.path: f.sha256 for f in (observed.outline, observed.deposit) if f is not None}


def event_ids(root: Path) -> list[str]:
    """Every event with a pack under `root`."""
    return sorted(p.parent.name for p in root.glob("*/inputs.json"))


def dump_pack(pack: BaseModel) -> str:
    """The committed form: sorted keys, two-space indent, trailing newline."""
    document = json.loads(pack.model_dump_json())
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
