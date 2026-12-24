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

import json
from collections.abc import Sequence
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
from serac.models.runout.design_v2 import PRIORS
from serac.models.runout.params import SOLVER_NAME

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

LIBRARY_VERSION = "1.0.0"
LIBRARY_MANIFEST = "library.json"
MAIN_BLOCK = "library"

ARRIVAL_DEPTH_M = 0.5
"""Arrival is the first depth above this. v0 used first wetting at 2 cm, which a film satisfies."""
RUNOUT_DEPTH_M = 1.0
"""Runout and inundation are stated at this depth, as in v0 and the brief."""
SLAB_HALF_WIDTH_M = 125.0
STOPPED_WINDOW_S = 1800.0
"""A front that advanced by less than one cell in the last half hour has stopped."""

SOLVER_SOURCES = ("solver.py", "terrain.py", "release.py")


class LibraryError(ValueError):
    """A stored ensemble that cannot be used as described."""


class Status(StrEnum):
    arrived = "arrived"
    stopped_short = "stopped_short"
    censored = "censored"
    failed = "failed"


def solver_source_sha256(package: Path | None = None) -> str:
    """Hash of the source that decides a member's numbers, any compiled kernel included.

    The version alone does not identify a solver: it moves only if somebody remembers to move it.
    """
    import hashlib

    root = package or Path(__file__).resolve().parent
    names = sorted({*SOLVER_SOURCES, *(p.name for p in root.glob("*kernel*.py"))})
    digest = hashlib.sha256()
    for name in names:
        digest.update(f"{name}\n{sha256_of_file(root / name)}\n".encode())
    return digest.hexdigest()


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
    mass_error: F64
    last_clip_s: F64
    """When the velocity cap last acted; NaN if it never did."""
    release_entry_m: F64
    """Furthest chainage at which released material first meets the river (launch condition L3)."""
    end_status: NDArray[np.str_]
    max_depth_bins_m: F64
    deposit_bins_m: F64

    def __post_init__(self) -> None:
        # Centimetres are far finer than the solver resolves, and compress. Rounded here and not
        # on the way to disk, so that a table is the same before saving and after loading.
        for name in _PER_BIN:
            rounded = np.round(getattr(self, name), 2).astype(np.float32).astype(np.float64)
            object.__setattr__(self, name, rounded)
        n, t = self.status.shape
        problems: list[str] = []
        for name in ("arrival_s", "first_2cm_s", "first_2m_s", "peak_depth_m"):
            if getattr(self, name).shape != (n, t):
                problems.append(f"{name} is not ({n}, {t})")
        if self.peak_discharge_m3s.shape != (n, t):
            problems.append(f"peak_discharge_m3s is not ({n}, {t})")
        if any(len(v) != n for v in (self.index, self.seed, *self.parameters.values())):
            problems.append("a member column has the wrong length")
        if set(self.parameters) != {p.name for p in PRIORS}:
            problems.append(f"parameters are {sorted(self.parameters)}")
        unknown = set(np.unique(self.status)) - {str(s) for s in Status}
        if unknown:
            problems.append(f"unknown status {sorted(unknown)}")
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
        for name in ("runout_m", "mass_error", "last_clip_s", "release_entry_m"):
            columns[name] = _nullable(getattr(self, name))
        columns["runout_open"] = pa.array(self.runout_open, pa.bool_())
        columns["end_status"] = pa.array([str(s) for s in self.end_status], pa.string())
        for name in _PER_BIN:
            rows = getattr(self, name).astype(np.float32)
            columns[name] = pa.array(list(rows), pa.list_(pa.float32()))
        return pa.table(columns)

    @classmethod
    def from_arrow(cls, table: pa.Table, transect_ids: Sequence[str]) -> Self:
        def column(name: str) -> F64:
            if name not in table.column_names:
                raise LibraryError(f"the table has no column {name!r}")
            return np.asarray(table[name].to_numpy(zero_copy_only=False), dtype=np.float64)

        def stacked(name: str) -> F64:
            return np.stack([column(f"{name}:{tid}") for tid in transect_ids], axis=1)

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
            max_depth_bins_m=np.asarray(table["max_depth_bins_m"].to_pylist(), dtype=np.float64),
            deposit_bins_m=np.asarray(table["deposit_bins_m"].to_pylist(), dtype=np.float64),
            runout_m=column("runout_m"),
            mass_error=column("mass_error"),
            last_clip_s=column("last_clip_s"),
            release_entry_m=column("release_entry_m"),
            **{name: stacked(name) for name in _PER_TRANSECT},
        )


_PER_TRANSECT = (
    "arrival_s",
    "first_2cm_s",
    "first_2m_s",
    "peak_depth_m",
    "peak_discharge_m3s",
)
_PER_BIN = ("max_depth_bins_m", "deposit_bins_m")


def _nullable(values: F64) -> pa.Array[Any]:
    array = np.asarray(values, dtype=np.float64)
    return pa.array(array, pa.float64(), mask=np.isnan(array))


class TransectRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    transect_id: str
    chainage_m: float = Field(gt=0.0, allow_inf_nan=False)


class GridSensitivity(BaseModel):
    """How much the arrival at one transect moves between the 60 m and the 30 m grid.

    Numbers only. Whether they are good enough is decided where they are used.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    pairs: int = Field(ge=0)
    """Pairs in which both grids arrive."""
    compared: int = Field(ge=0)
    reach_disagreements: int = Field(ge=0)
    median_abs_log_ratio: float | None = None
    p90_abs_log_ratio: float | None = None
    early: float = Field(ge=0.0)
    """Lower bounds are multiplied by `exp(-early)`."""
    late: float = Field(ge=0.0)
    """Upper bounds are multiplied by `exp(late)`."""
    borrowed: bool = False
    """Too few pairs here, so `early` and `late` are the largest of any transect."""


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
    design_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    aoi_id: str
    resolution_m: float = Field(gt=0.0)
    horizon_s: float = Field(gt=0.0)
    velocity_cap_m_s: float = Field(gt=0.0)
    corridor_length_m: float = Field(gt=0.0)
    transects: list[TransectRef] = Field(min_length=1)
    bin_chainage_m: list[float] = Field(min_length=1)
    grid: dict[str, GridSensitivity] = Field(default_factory=dict)
    """Empty until the paired 30 m block has been run."""
    blocks: dict[str, BlockFile] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        chainages = [t.chainage_m for t in self.transects]
        ids = self.transect_ids
        if chainages != sorted(chainages) or len(set(ids)) != len(ids):
            raise ValueError("transects must be distinct and listed downstream")
        if self.grid and set(self.grid) != set(ids):
            raise ValueError("grid sensitivity must cover every transect or none")
        if self.provenance == Provenance.real:
            raise ValueError("simulation output is derived or synthetic, never real")
        return self

    @property
    def transect_ids(self) -> list[str]:
        return [t.transect_id for t in self.transects]


@dataclass(frozen=True)
class Library:
    """A manifest and the member table a forecast reads."""

    manifest: LibraryManifest
    members: MemberTable

    def save(self, directory: Path, blocks: dict[str, MemberTable] | None = None) -> Library:
        """Write every table, then the manifest naming their hashes. Returns what was written."""
        directory.mkdir(parents=True, exist_ok=True)
        files: dict[str, BlockFile] = {}
        for name, table in {MAIN_BLOCK: self.members, **(blocks or {})}.items():
            path = directory / f"{name}.parquet"
            pq.write_table(
                table.to_arrow(self.manifest.transect_ids),
                path,
                compression="zstd",
                compression_level=9,
                version="2.6",
                write_statistics=False,
            )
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


MIN_GRID_PAIRS = 10


def grid_sensitivity(
    coarse: MemberTable, fine: MemberTable, transect_ids: Sequence[str]
) -> dict[str, GridSensitivity]:
    """The grid allowance of each transect, from the same members run on both grids.

    A transect with fewer than `MIN_GRID_PAIRS` pairs takes the largest allowance found elsewhere.
    If no transect has enough there is no measurement, and the answer is empty.
    """
    position = {int(i): row for row, i in enumerate(coarse.index)}
    rows = np.asarray([position[int(i)] for i in fine.index], dtype=np.int64)
    base = coarse.take(rows)
    both_ran = ~(base.failed | fine.failed)
    out: dict[str, GridSensitivity] = {}
    for j, tid in enumerate(transect_ids):
        at60 = base.status[:, j] == Status.arrived
        at30 = fine.status[:, j] == Status.arrived
        pair = at60 & at30
        ratio = np.log(base.arrival_s[pair, j] / fine.arrival_s[pair, j])
        n = int(ratio.size)
        enough = n >= MIN_GRID_PAIRS
        rank = -(-9 * (n + 1) // 10)  # the order-statistic 90 % bound, in integers
        out[tid] = GridSensitivity(
            pairs=n,
            compared=int(both_ran.sum()),
            reach_disagreements=int(((at60 != at30) & both_ran).sum()),
            median_abs_log_ratio=float(np.median(np.abs(ratio))) if n else None,
            p90_abs_log_ratio=float(np.sort(np.abs(ratio))[min(rank, n) - 1]) if n else None,
            early=max(0.0, float(np.sort(ratio)[rank - 1])) if enough else 0.0,
            late=max(0.0, float(np.sort(-ratio)[rank - 1])) if enough else 0.0,
            borrowed=not enough,
        )
    measured = [g for g in out.values() if not g.borrowed]
    if not measured:
        return {}
    early, late = max(g.early for g in measured), max(g.late for g in measured)
    return {
        tid: g.model_copy(update={"early": early, "late": late}) if g.borrowed else g
        for tid, g in out.items()
    }
