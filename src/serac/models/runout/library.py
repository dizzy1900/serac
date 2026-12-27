"""The stored ensemble a v2 forecast is read from: one parquet row per member, and a manifest.

There is no torch here and no pickle. `load` refuses a table whose bytes do not match the sha256 in
its manifest, so an artefact that cannot be read back, or that is not the one described, is an
error and not a degraded forecast.

What a member that did not arrive looks like
--------------------------------------------
Each member and transect has a status. `arrived` is the only one that carries an arrival time.
`stopped_short` means the front had stopped, `censored` means it was still moving when the run
ended at the horizon, and `failed` means the run did not complete. The missing time is a null. The
v0 dataset stored 0 s there, and learned from it.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields, replace
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.domain.common import SEMVER_PATTERN
from serac.domain.manifest import Provenance
from serac.models.runout.design_v2 import ENOUGH_ARRIVED, PRIORS, SHARE_THAT_NEEDS_THEM
from serac.models.runout.params import SOLVER_NAME

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

LIBRARY_VERSION = "1.3.0"
"""1.3.0 added the volumes that left each member, and the openings of the bed (amendment 11)."""
LIBRARY_MANIFEST = "library.json"
MAIN_BLOCK = "library"

ARRIVAL_DEPTH_M = 0.5
"""Arrival is the first depth above this. v0 used first wetting at 2 cm, which a film satisfies."""
RUNOUT_DEPTH_M = 1.0
"""Runout and inundation are stated at this depth, as in v0 and the brief."""
SLAB_HALF_WIDTH_M = 125.0
STOPPED_WINDOW_S = 1800.0
"""A front that advanced by less than one cell in the last half hour has stopped."""

SOLVER_SOURCES = (
    "bed.py",
    "connectivity.py",
    "params.py",
    "release.py",
    "solver.py",
    "terrain.py",
)
"""`params.py` holds gravity, the densities and the settings' defaults."""
RECORDING_SOURCES = ("corridor.py", "member_outcome.py", "member_run.py", "runner.py")
"""What turns the fields of a run into the numbers stored for a member."""
KERNEL_SUFFIXES = (".c", ".cc", ".cpp", ".f90", ".py", ".pyx", ".rs")
"""Source only. A compiled file differs between machines that would give the same numbers."""


class LibraryError(ValueError):
    """A stored ensemble that cannot be used as described."""


class Status(StrEnum):
    arrived = "arrived"
    stopped_short = "stopped_short"
    censored = "censored"
    failed = "failed"


class EndStatus(StrEnum):
    """How a run ended."""

    stopped = "stopped"
    moving = "moving"
    left_corridor = "left_corridor"
    failed = "failed"


def _source_sha256(root: Path, names: Iterable[str]) -> str:
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(f"{name}\n{sha256_of_file(root / name)}\n".encode())
    return digest.hexdigest()


def solver_source_sha256(package: Path | None = None) -> str:
    """Hash of the source of the solver, with that of any kernel written for it.

    The version alone does not identify a solver: it moves only if somebody remembers to move it.
    """
    root = package or Path(__file__).resolve().parent
    kernels = {p.name for p in root.glob("*kernel*") if p.suffix in KERNEL_SUFFIXES}
    return _source_sha256(root, {*SOLVER_SOURCES, *kernels})


def recording_source_sha256(package: Path | None = None) -> str:
    """Hash of the source that reduces a run to the row of a member.

    It decides whether a stored member may be used again. It does not name a solver, so a forecast
    does not ask for it.
    """
    return _source_sha256(package or Path(__file__).resolve().parent, RECORDING_SOURCES)


@dataclass(frozen=True)
class MemberTable:
    """The outcomes of `n` members at `t` transects and `b` corridor bins. NaN means unknown."""

    seed: NDArray[np.int64]
    index: NDArray[np.int64]
    parameters: dict[str, F64]
    status: NDArray[np.str_]
    """`(n, t)`, values of `Status`."""
    arrival_s: F64
    """`(n, t)`: first depth above `ARRIVAL_DEPTH_M` in the slab around the transect."""
    first_2cm_s: F64
    first_2m_s: F64
    peak_depth_m: F64
    peak_discharge_m3s: F64
    runout_m: F64
    """`(n,)`: furthest chainage with depth above `RUNOUT_DEPTH_M`."""
    runout_open: BOOL
    """The front was still moving at the horizon, or had left the corridor: runout is at least
    this."""
    outflow_m3: F64
    """What left at the downstream end."""
    lateral_outflow_m3: F64
    """What left by the side outlets. NaN where the bed has none, and 0 where nothing did."""
    added_ground_m3: F64
    """What stood on added ground when the run ended. NaN where the bed has none."""
    mass_error: F64
    last_clip_s: F64
    """When the velocity cap last acted; NaN if it never did."""
    release_entry_m: F64
    """Furthest chainage at which released material first meets the river (launch condition L3)."""
    end_status: NDArray[np.str_]
    """`(n,)`, values of `EndStatus`."""
    cfl: F64
    """The CFL number the outcome was run at. Half its block's for a member that failed once."""
    final_advance_m: F64
    """How far the front advanced in the last `STOPPED_WINDOW_S`. It decides between `stopped_short`
    and `censored`, so it is kept for a gate to decide again."""
    max_depth_bins_m: F64
    arrival_bins_s: F64
    """`(n, b)`: first depth above `ARRIVAL_DEPTH_M` anywhere in the bin, to the second. 0 where the
    release itself is that deep. NaN where it never was."""
    deposit_bins_m: F64

    def __post_init__(self) -> None:
        # Centimetres and seconds are finer than the solver resolves, and compress. Rounded here and
        # not on the way to disk, so that a table is the same before saving and after loading.
        for name, decimals in _PER_BIN.items():
            rounded = np.round(getattr(self, name), decimals).astype(np.float32).astype(np.float64)
            object.__setattr__(self, name, rounded)
        n, t = self.status.shape
        columns = {name: getattr(self, name) for name in _PER_MEMBER_ALL} | self.parameters
        problems = [f"{k} is {v.shape}, not ({n},)" for k, v in columns.items() if v.shape != (n,)]
        for name in _PER_TRANSECT:
            if (shape := getattr(self, name).shape) != (n, t):
                problems.append(f"{name} is {shape}, not ({n}, {t})")
        bins = [getattr(self, name).shape for name in _PER_BIN]
        if len(bins[0]) != 2 or bins[0][0] != n or len(set(bins)) != 1:
            problems.append(f"the bins are {bins} for {n} members")
        if problems:
            raise LibraryError("; ".join(problems))
        if set(self.parameters) != {p.name for p in PRIORS}:
            problems.append(f"parameters are {sorted(self.parameters)}")
        unknown = set(np.unique(self.status)) - {str(s) for s in Status}
        if unknown:
            problems.append(f"unknown status {sorted(unknown)}")
        unknown = set(np.unique(self.end_status)) - {str(s) for s in EndStatus}
        if unknown:
            problems.append(f"unknown end status {sorted(unknown)}")
        keys = set(zip(self.seed.tolist(), self.index.tolist(), strict=True))
        if len(keys) != n:
            problems.append("a member appears twice")
        if not problems:
            arrived = self.status == Status.arrived
            if (np.isfinite(self.arrival_s) != arrived).any():
                problems.append("an arrival time exists exactly where the status is `arrived`")
            elif (self.arrival_s[arrived] <= 0.0).any():
                problems.append("an arrival time of zero or less")
            if (~(self.peak_depth_m[arrived] > ARRIVAL_DEPTH_M)).any():
                problems.append(f"a member arrived without exceeding {ARRIVAL_DEPTH_M} m")
            failed = self.status == Status.failed
            if (failed.any(axis=1) != failed.all(axis=1)).any():
                problems.append("a member failed at some transects only")
            elif np.isfinite(self.runout_m[failed.all(axis=1)]).any():
                problems.append("a failed member has a runout")
            elif not np.isfinite(self.runout_m[~failed.all(axis=1)]).all():
                problems.append("a completed member has no runout")
            ran = ~failed.all(axis=1)
            if (np.isfinite(self.outflow_m3) != ran).any() or (self.outflow_m3[ran] < 0.0).any():
                problems.append("a completed member has no downstream outflow, or a failed one has")
            for name in OPENING_VOLUMES:
                volume = getattr(self, name)
                known = np.isfinite(volume)
                if known[~ran].any() or (volume[known] < 0.0).any():
                    problems.append(f"{name} is negative, or a failed member has one")
                if known.any() and not known[ran].all():
                    problems.append(f"{name} is null for some members only, and all share one bed")
            reached, depth = np.isfinite(self.arrival_bins_s), self.max_depth_bins_m
            if (reached & (depth < ARRIVAL_DEPTH_M) | ~reached & (depth > ARRIVAL_DEPTH_M)).any():
                problems.append(f"bins reached are not those deeper than {ARRIVAL_DEPTH_M} m")
        if problems:
            raise LibraryError("; ".join(problems))

    def __len__(self) -> int:
        return len(self.index)

    @property
    def failed(self) -> BOOL:
        out: BOOL = (self.status == Status.failed).all(axis=1)
        return out

    def take(self, rows: NDArray[Any]) -> MemberTable:
        """The members at `rows`, an index or boolean array."""
        picked = {
            f.name: getattr(self, f.name)[rows] for f in fields(self) if f.name != "parameters"
        }
        return replace(self, parameters={k: v[rows] for k, v in self.parameters.items()}, **picked)

    # -- parquet ---------------------------------------------------------------------------------

    def to_arrow(self, transect_ids: Sequence[str]) -> pa.Table:
        """Flat columns, one per transect and quantity, so that a gate can read them unaided."""
        columns: dict[str, pa.Array[Any]] = {
            "seed": pa.array(self.seed, pa.int64()),
            "index": pa.array(self.index, pa.int64()),
        }
        for name, values in sorted(self.parameters.items()):
            columns[name] = pa.array(values, pa.float64())
        for j, tid in enumerate(transect_ids):
            columns[f"status:{tid}"] = pa.array([str(s) for s in self.status[:, j]], pa.string())
            for name in _PER_TRANSECT:
                columns[f"{name}:{tid}"] = _nullable(getattr(self, name)[:, j])
        for name in _PER_MEMBER:
            columns[name] = _nullable(getattr(self, name))
        columns["runout_open"] = pa.array(self.runout_open, pa.bool_())
        columns["end_status"] = pa.array([str(s) for s in self.end_status], pa.string())
        for name in _PER_BIN:
            rows = getattr(self, name).astype(np.float32)
            ends = pa.array(np.arange(len(rows) + 1) * rows.shape[1], pa.int32())
            flat = pa.array(rows.ravel(), pa.float32(), mask=np.isnan(rows.ravel()))
            columns[name] = pa.ListArray.from_arrays(ends, flat)
        return pa.table(columns)

    @classmethod
    def from_arrow(cls, table: pa.Table, transect_ids: Sequence[str]) -> Self:
        def column(name: str) -> F64:
            if name not in table.column_names:
                raise LibraryError(f"the table has no column {name!r}")
            return np.asarray(table[name].to_numpy(zero_copy_only=False), dtype=np.float64)

        def stacked(name: str) -> F64:
            return np.stack([column(f"{name}:{tid}") for tid in transect_ids], axis=1)

        known = {"seed", "index", "runout_open", "end_status", *_PER_MEMBER, *_PER_BIN}
        known |= {p.name for p in PRIORS}
        known |= {f"{name}:{tid}" for name in ("status", *_PER_TRANSECT) for tid in transect_ids}
        if unknown := set(table.column_names) - known:
            # a quantity this code would leave out of the forecast without saying so
            raise LibraryError(f"the table has columns this code does not read: {sorted(unknown)}")
        return cls(
            seed=table["seed"].to_numpy().astype(np.int64),
            index=table["index"].to_numpy().astype(np.int64),
            parameters={p.name: column(p.name) for p in PRIORS},
            status=np.stack(
                [np.asarray(table[f"status:{tid}"].to_pylist(), dtype=str) for tid in transect_ids],
                axis=1,
            ),
            runout_open=np.asarray(table["runout_open"].to_pylist(), dtype=bool),
            end_status=np.asarray(table["end_status"].to_pylist(), dtype=str),
            **{n: np.asarray(table[n].to_pylist(), dtype=np.float64) for n in _PER_BIN},
            **{name: column(name) for name in _PER_MEMBER},
            **{name: stacked(name) for name in _PER_TRANSECT},
        )


_PER_TRANSECT = (
    "arrival_s",
    "first_2cm_s",
    "first_2m_s",
    "peak_depth_m",
    "peak_discharge_m3s",
)
OPENING_VOLUMES = ("lateral_outflow_m3", "added_ground_m3")
_PER_MEMBER = (
    "runout_m",
    "outflow_m3",
    *OPENING_VOLUMES,
    "mass_error",
    "last_clip_s",
    "release_entry_m",
    "cfl",
    "final_advance_m",
)
_PER_MEMBER_ALL = ("seed", "index", "runout_open", "end_status", *_PER_MEMBER)
_PER_BIN = {"max_depth_bins_m": 2, "arrival_bins_s": 0, "deposit_bins_m": 2}
"""And to how many decimals each is kept."""


def _nullable(values: F64) -> pa.Array[Any]:
    array = np.asarray(values, dtype=np.float64)
    return pa.array(array, pa.float64(), mask=np.isnan(array))


class TransectRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    transect_id: str
    chainage_m: float = Field(gt=0.0, allow_inf_nan=False)


class PairedSensitivity(BaseModel):
    """How far one transect moves when the same members are run on another grid, or on another bed.

    Numbers only. Whether they are good enough is decided where they are used.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    pairs: int = Field(ge=0)
    """Pairs in which both runs arrive."""
    compared: int = Field(ge=0)
    reach_disagreements: int = Field(ge=0)
    median_abs_log_ratio: float | None = None
    p90_abs_log_ratio: float | None = None
    early: float = Field(ge=0.0)
    """Lower bounds are multiplied by `exp(-early)`."""
    late: float = Field(ge=0.0)
    """Upper bounds are multiplied by `exp(late)`."""
    depth_median_abs_log_ratio: float | None = None
    depth_p90_abs_log_ratio: float | None = None
    shallower: float = Field(ge=0.0)
    """The same for the peak depth: lower bounds are multiplied by `exp(-shallower)`."""
    deeper: float = Field(ge=0.0)
    borrowed: bool = False
    """Too few pairs here, so all four allowances are the largest of any transect."""


class BlockFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int = Field(ge=1)


class LibraryManifest(BaseModel):
    """What the tables are, and which solver and design produced them."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    library_version: str = Field(default=LIBRARY_VERSION, pattern=SEMVER_PATTERN)
    provenance: Provenance
    solver_name: str = SOLVER_NAME
    solver_version: str = Field(pattern=SEMVER_PATTERN)
    solver_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bed_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    """`bed_check.fingerprint` of the 60 m bed the members ran on."""
    side_outlet_cells: int = Field(default=0, ge=0)
    """Cells of that bed that let water out sideways."""
    added_cells: int = Field(default=0, ge=0)
    """Cells of that bed outside the corridor. Nothing there counts as being on the river."""
    design_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    aoi_id: str
    resolution_m: float = Field(gt=0.0)
    horizon_s: float = Field(gt=0.0)
    velocity_cap_m_s: float = Field(gt=0.0)
    corridor_length_m: float = Field(gt=0.0)
    transects: list[TransectRef] = Field(min_length=1)
    bin_chainage_m: list[float] = Field(min_length=1)
    grid: dict[str, PairedSensitivity] = Field(default_factory=dict)
    """Empty until the paired 30 m block has been run."""
    bed: dict[str, PairedSensitivity] = Field(default_factory=dict)
    """Empty until the paired block on a second bed has been run."""
    blocks: dict[str, BlockFile] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        chainages = [t.chainage_m for t in self.transects]
        ids = self.transect_ids
        if chainages != sorted(chainages) or len(set(ids)) != len(ids):
            raise ValueError("transects must be distinct and listed downstream")
        if any(paired and set(paired) != set(ids) for paired in (self.grid, self.bed)):
            raise ValueError("a paired sensitivity must cover every transect or none")
        if self.provenance == Provenance.real:
            raise ValueError("simulation output is derived or synthetic, never real")
        return self

    @property
    def transect_ids(self) -> list[str]:
        return [t.transect_id for t in self.transects]


def _write_table(table: MemberTable, ids: Sequence[str], where: Path | io.BytesIO) -> None:
    pq.write_table(
        table.to_arrow(ids),
        where,
        compression="zstd",
        compression_level=9,
        version="2.6",
        write_statistics=False,
    )


@dataclass(frozen=True)
class Library:
    """A manifest and the member table a forecast reads."""

    manifest: LibraryManifest
    members: MemberTable

    def __post_init__(self) -> None:
        ran = ~self.members.failed
        said = (self.manifest.side_outlet_cells, self.manifest.added_cells)
        for cells, name in zip(said, OPENING_VOLUMES, strict=True):
            stored = np.isfinite(getattr(self.members, name)[ran])
            if ran.any() and stored.any() != (cells > 0):
                raise LibraryError(
                    f"{name} is {'given' if stored.any() else 'null'}, and the manifest gives the "
                    f"bed {cells} cells that it could belong to"
                )

    def table_sha256(self) -> str:
        """The sha256 the member table has on disk, without writing it."""
        buffer = io.BytesIO()
        _write_table(self.members, self.manifest.transect_ids, buffer)
        return hashlib.sha256(buffer.getvalue()).hexdigest()

    def save(self, directory: Path, blocks: dict[str, MemberTable] | None = None) -> Library:
        """Write every table, then the manifest naming their hashes. Returns what was written."""
        directory.mkdir(parents=True, exist_ok=True)
        files: dict[str, BlockFile] = {}
        for name, table in {MAIN_BLOCK: self.members, **(blocks or {})}.items():
            path = directory / f"{name}.parquet"
            _write_table(table, self.manifest.transect_ids, path)
            files[name] = BlockFile(file=path.name, sha256=sha256_of_file(path), rows=len(table))
        manifest = self.manifest.model_copy(update={"blocks": files})
        document = json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True)
        (directory / LIBRARY_MANIFEST).write_text(document + "\n", encoding="utf-8")
        return Library(manifest=manifest, members=self.members)

    @classmethod
    def load(cls, directory: Path) -> Library:
        path = directory / LIBRARY_MANIFEST
        if not path.exists():
            raise LibraryError(f"{path} does not exist: no v2 ensemble has been run")
        manifest = LibraryManifest.model_validate_json(path.read_text(encoding="utf-8"))
        return cls(manifest=manifest, members=load_block(directory, manifest, MAIN_BLOCK))


def load_block(directory: Path, manifest: LibraryManifest, name: str) -> MemberTable:
    """One table, after checking that its bytes are the ones the manifest names."""
    entry = manifest.blocks.get(name)
    if entry is None:
        raise LibraryError(f"the manifest lists no {name!r} table")
    path = directory / entry.file
    if not path.exists():
        raise LibraryError(f"{path} is missing")
    found = sha256_of_file(path)
    if found != entry.sha256:
        raise LibraryError(f"{path} has sha256 {found}, and its manifest says {entry.sha256}")
    table = MemberTable.from_arrow(pq.read_table(path), manifest.transect_ids)
    if len(table) != entry.rows:
        raise LibraryError(f"{path} holds {len(table)} members, not {entry.rows}")
    return table


def thin_transects(table: MemberTable) -> list[int]:
    """Transects reached often enough to matter by too few members to judge them (G-size)."""
    arrived = (table.status == Status.arrived).sum(axis=0)
    share = arrived / len(table)
    return np.flatnonzero((share >= SHARE_THAT_NEEDS_THEM) & (arrived < ENOUGH_ARRIVED)).tolist()


MIN_PAIRS = 10


def _spread(ratio: F64) -> dict[str, float | None]:
    """The median and the order-statistic 90 % bounds of log ratios, in both directions."""
    n = int(ratio.size)
    if n == 0:
        return {"median": None, "p90": None, "up": 0.0, "down": 0.0}
    rank = -(-9 * (n + 1) // 10)  # in integers
    size = np.sort(np.abs(ratio))
    enough = n >= MIN_PAIRS
    return {
        "median": float(np.median(size)),
        "p90": float(size[min(rank, n) - 1]),
        "up": max(0.0, float(np.sort(ratio)[rank - 1])) if enough else 0.0,
        "down": max(0.0, float(np.sort(-ratio)[rank - 1])) if enough else 0.0,
    }


ALLOWANCES = ("early", "late", "shallower", "deeper")


def paired_sensitivity(
    library: MemberTable, other: MemberTable, transect_ids: Sequence[str]
) -> dict[str, PairedSensitivity]:
    """The allowances of each transect, from the same members run on another grid or another bed.

    A transect with fewer than `MIN_PAIRS` pairs takes the largest allowances found elsewhere. If no
    transect has enough there is no measurement, and the answer is empty.
    """
    position = {int(i): row for row, i in enumerate(library.index)}
    rows = np.asarray([position[int(i)] for i in other.index], dtype=np.int64)
    base = library.take(rows)
    both_ran = ~(base.failed | other.failed)
    out: dict[str, PairedSensitivity] = {}
    for j, tid in enumerate(transect_ids):
        here = base.status[:, j] == Status.arrived
        there = other.status[:, j] == Status.arrived
        pair = here & there
        time = _spread(np.log(base.arrival_s[pair, j] / other.arrival_s[pair, j]))
        depth = _spread(np.log(base.peak_depth_m[pair, j] / other.peak_depth_m[pair, j]))
        out[tid] = PairedSensitivity.model_validate(
            {
                "pairs": int(pair.sum()),
                "compared": int(both_ran.sum()),
                "reach_disagreements": int(((here != there) & both_ran).sum()),
                "median_abs_log_ratio": time["median"],
                "p90_abs_log_ratio": time["p90"],
                "early": time["up"],
                "late": time["down"],
                "depth_median_abs_log_ratio": depth["median"],
                "depth_p90_abs_log_ratio": depth["p90"],
                "shallower": depth["up"],
                "deeper": depth["down"],
                "borrowed": int(pair.sum()) < MIN_PAIRS,
            }
        )
    measured = [s for s in out.values() if not s.borrowed]
    if not measured:
        return {}
    largest = {name: max(getattr(s, name) for s in measured) for name in ALLOWANCES}
    return {tid: s.model_copy(update=largest) if s.borrowed else s for tid, s in out.items()}
