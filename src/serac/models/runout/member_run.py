"""Run one member of the v2 design and keep what section 5.4 of the pre-registration asks for.

Under `data/interim/runout_v2/v<solver>/<block>/<run_id>/`:

* `outcome.parquet` -- the member's one row of the outcome table.
* `run.json` -- parameters, settings, solver version and source hash, the hash of the code that
  recorded the run, bed hash, mass balance, what left by side outlets and what stood on added ground
  (amendment 11), the front every 60 s, and a 30 s hydrograph at each transect.
* the four rasters v0 wrote.

Each file gets a ledger entry, and `run.json` is put in place last, so a member that was interrupted
is run again. A member whose inputs have not changed is not.

If the solver raises, or the run ends early while still wet, the member is run once more at half the
CFL number, and that result stands. If it fails again it is recorded as `failed` and never dropped.
An error anywhere else is a mistake in the code or in the configuration. It stops the ensemble, and
nothing is stored for that member. So does a volume balance that does not close (amendments 11, 12).

Nothing here decides whether a member may be run. `serac.models.runout.launch` does.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from numpy.typing import NDArray

from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.models.runout.bed_check import (
    UnaccountedOpeningError,
    declared_openings,
    links_shut_by_side_outlets,
    refuse_unaccounted_openings,
)
from serac.models.runout.design_v2 import RETRY_CFL_FACTOR, Block, member, member_values
from serac.models.runout.library import (
    ARRIVAL_DEPTH_M,
    RUNOUT_DEPTH_M,
    SLAB_HALF_WIDTH_M,
    STOPPED_WINDOW_S,
    MemberTable,
    TransectRef,
    recording_source_sha256,
    solver_source_sha256,
)
from serac.models.runout.member_outcome import CorridorRecorder, MemberRun, outcome
from serac.models.runout.params import (
    NOT_RAVAFLOW,
    SOLVER_NAME,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
    stable_hash,
)
from serac.models.runout.release import Emplacement, emplace_release
from serac.models.runout.runner import (
    CORRIDOR_BINS,
    output_licence,
    reduce_to_corridor,
    terrain_fingerprint,
    write_raster,
)
from serac.models.runout.solver import RunResult, VoellmySolver
from serac.models.runout.terrain import CorridorTerrain

OUTCOME_FILENAME = "outcome.parquet"
RUN_FILENAME = "run.json"
UNFINISHED = ".unfinished"
"""Added to the name of `run.json` until everything else about the member is on disk."""
DIGEST = "digest"
"""The entry of `run.json` that holds the hash of all its other entries (`record_digest`)."""


def record_digest(document: dict[str, Any]) -> str:
    """Of everything else in `run.json`, so that a changed cost or hash in it is noticed."""
    return stable_hash({k: v for k, v in document.items() if k != DIGEST})


class ChangedMemberError(RuntimeError):
    """A finished member whose files are not those that were stored."""


@dataclass(frozen=True)
class StoredMember:
    """One finished member on disk."""

    row: MemberTable
    core_s: float
    size_bytes: int
    cached: bool


LATERAL = "lateral_outflow_volume_m3"
"""What the solver calls volume that left by side outlets."""
CLOSES_TO = 1e-9
"""Of the volume supplied: how well the balance must close, and the stored terms with it."""


def _stored_volumes(terrain: CorridorTerrain, result: RunResult) -> dict[str, float | None]:
    """What stood on the river and on added ground when the run ended, once every term is known.

    Raises if the solver says that the balance did not close, or if volume left the run by a way
    that is not stored. Told by name, or by the arithmetic: the terms known here must close the
    balance exactly as well as the solver says that it closes. A run whose numbers are not finite is
    not judged here. `outcome` calls it failed.
    """
    balance = result.mass_balance
    error = balance["relative_error"]
    if math.isfinite(error) and abs(error) > CLOSES_TO:
        raise UnaccountedOpeningError(
            f"the solver's volume balance does not close: {error:.3g} of the volume supplied is "
            f"unaccounted for, and at most {CLOSES_TO:g} may be"
        )
    lateral = balance["lateral_outflow_volume_m3"]
    depth = np.asarray(result.final_depth, dtype=np.float64)
    river = float(depth[terrain.river_mask].sum() * terrain.cell_area_m2)
    added = None
    if terrain.extension_mask is not None:
        added = float(depth[terrain.extension_mask].sum() * terrain.cell_area_m2)
    supplied = math.fsum(
        (
            balance["initial_volume_m3"],
            balance["entrained_volume_m3"],
            balance["repaired_volume_m3"],
        )
    )
    final, out = balance["final_volume_m3"], balance["outflow_volume_m3"]
    kept = math.fsum((final, out, lateral or 0.0))
    unknown = error - (kept - supplied) / max(supplied, 1e-9)
    nowhere = (final - river - (added or 0.0)) / max(supplied, 1e-9)
    named = {*declared_openings(result), *declared_openings(balance)}
    if (lateral is None) == (terrain.side_outlet_mask is None):
        named -= {LATERAL}
    else:
        named |= {LATERAL}
    if named or abs(unknown) > CLOSES_TO or abs(nowhere) > CLOSES_TO:
        raise UnaccountedOpeningError(
            "the solver's volume balance has a term that this bed does not explain: "
            f"{sorted(named) or 'unnamed'}. Of the volume supplied, {unknown:.3g} is in no term "
            f"that is stored, and {nowhere:.3g} is neither on the river nor on added ground"
        )
    return {"on_the_river_m3": river, "on_added_ground_m3": added}


def _refuse_release_beside_the_river(terrain: CorridorTerrain, release: Emplacement) -> None:
    """Raise if released water starts on a side outlet or on added ground (amendment 11).

    It would leave in the first step, or count nowhere, and the member would not have the volume
    that it was drawn with.
    """
    for name in ("side_outlet_mask", "extension_mask"):
        mask = getattr(terrain, name)
        if mask is not None and (cells := int((mask & (release.depth > 0.0)).sum())):
            raise UnaccountedOpeningError(f"the release covers {cells} cells of the {name}")


def _said_of_the_bed(terrain: CorridorTerrain) -> tuple[str, ...]:
    """What a conditioned river bed says of itself. Of the second bed it would not be true."""
    if terrain.bed is None:
        return ()
    own = np.asarray(terrain.bed.elevation, dtype=np.float32)
    if np.array_equal(own[terrain.domain_mask], terrain.elevation[terrain.domain_mask]):
        return terrain.bed.assumptions
    return (
        f"Second bed of the paired block: the domain and the outlets of {terrain.bed.bed_id}, on "
        "the raw elevation model with every obstacle cut through.",
    )


def _count(mask: NDArray[np.bool_] | None) -> int:
    return 0 if mask is None else int(mask.sum())


class MemberStore:
    """Runs members and keeps them by input hash."""

    provenance = Provenance.derived

    def __init__(
        self,
        repo: Path,
        terrain: CorridorTerrain,
        transects: Sequence[TransectRef],
        *,
        aoi_id: str,
        data_dir: Path | None = None,
    ) -> None:
        refuse_unaccounted_openings(terrain)
        self.repo = repo
        self.terrain = terrain
        self.transects = list(transects)
        self.aoi_id = aoi_id
        data = data_dir or repo / "data"
        self.root = data / "interim" / "runout_v2" / f"v{SOLVER_VERSION}"
        self.ledger = JsonlManifestLedger(data / "manifest.jsonl")
        self.terrain_hash = terrain_fingerprint(terrain)
        shut, _ = links_shut_by_side_outlets(terrain)
        self.openings = {
            "side_outlet_cells": _count(terrain.side_outlet_mask),
            "added_cells": _count(terrain.extension_mask),
            "corner_links_shut_by_side_outlets": shut,
        }
        self.source = solver_source_sha256()
        self.recording = {
            "source": recording_source_sha256(),
            "arrival_depth_m": ARRIVAL_DEPTH_M,
            "runout_depth_m": RUNOUT_DEPTH_M,
            "slab_half_width_m": SLAB_HALF_WIDTH_M,
            "stopped_window_s": STOPPED_WINDOW_S,
        }

    @property
    def ids(self) -> list[str]:
        return [t.transect_id for t in self.transects]

    def input_hash(self, parameters: VoellmyParameters, settings: SolverSettings) -> str:
        """Of everything that can change a stored number, the recording of the run included."""
        return stable_hash(
            {
                "solver_version": SOLVER_VERSION,
                "solver_source": self.source,
                "recording": self.recording,
                "terrain": self.terrain_hash,
                "transects": [t.model_dump(mode="json") for t in self.transects],
                "parameters": parameters.model_dump(mode="json"),
                "settings": settings.model_dump(mode="json"),
            }
        )

    def load(self, which: Block, index: int) -> StoredMember | None:
        """The member if it is on disk with exactly these inputs."""
        run_id, parameters, settings = member(which, index)
        return self._load(which.name, run_id, self.input_hash(parameters, settings))

    def _load(self, block_name: str, run_id: str, input_hash: str) -> StoredMember | None:
        directory = self.root / block_name / run_id
        path = directory / RUN_FILENAME
        if not path.exists():
            return None
        document = json.loads(path.read_text(encoding="utf-8"))
        if document["input_hash"] != input_hash:
            return None
        if document.get(DIGEST) != record_digest(document):
            raise ChangedMemberError(f"{path} is not as it was stored. Nothing is deleted")
        for name, stored in document["files"].items():
            file = directory / name
            if not file.exists() or sha256_of_file(file) != stored:
                raise ChangedMemberError(
                    f"{name} of the finished member {run_id} of block {block_name!r} is "
                    f"{'changed' if file.exists() else 'gone'} since it was stored. It is not used "
                    "and nothing is deleted. Find out why, then move its folder away: the launcher "
                    "runs the member again"
                )
        return StoredMember(
            row=MemberTable.from_arrow(pq.read_table(directory / OUTCOME_FILENAME), self.ids),
            core_s=float(document["core_s"]),
            size_bytes=sum(p.stat().st_size for p in directory.iterdir()),
            cached=True,
        )

    def run(self, which: Block, index: int) -> StoredMember:
        """Run member `index` of a block, or return it if it is already there."""
        run_id, parameters, settings = member(which, index)
        return self.run_with(
            which.name,
            run_id,
            parameters,
            settings,
            seed=which.seed,
            index=index,
            drawn=member_values(which.seed, index),
        )

    def run_with(
        self,
        block_name: str,
        run_id: str,
        parameters: VoellmyParameters,
        settings: SolverSettings,
        *,
        seed: int,
        index: int,
        drawn: dict[str, float],
    ) -> StoredMember:
        input_hash = self.input_hash(parameters, settings)
        stored = self._load(block_name, run_id, input_hash)
        if stored is not None:
            return stored
        directory = self.root / block_name / run_id
        shutil.rmtree(directory, ignore_errors=True)
        directory.mkdir(parents=True)

        started, clock = datetime.now(tz=UTC), time.process_time()
        document: dict[str, Any] = {
            "run_id": run_id,
            "seed": seed,
            "index": index,
            "input_hash": input_hash,
            "solver": {"name": SOLVER_NAME, "version": SOLVER_VERSION, "source": self.source},
            "recording": self.recording,
            "terrain_hash": self.terrain_hash,
            "openings": self.openings,
            "parameters": parameters.model_dump(mode="json"),
            "settings": settings.model_dump(mode="json"),
            "started_utc": started.isoformat(),
            "assumptions": [
                NOT_RAVAFLOW,
                *_said_of_the_bed(self.terrain),
            ],
        }
        release = emplace_release(self.terrain, parameters)
        _refuse_release_beside_the_river(self.terrain, release)
        attempts: list[dict[str, Any]] = []
        for cfl in (settings.cfl, settings.cfl * RETRY_CFL_FACTOR):
            attempt: dict[str, Any] = {"cfl": cfl}
            attempts.append(attempt)
            tried = settings.model_copy(update={"cfl": cfl})
            solver, recorder = self._set_up(parameters, tried, release)
            run: MemberRun | None = None
            # Only the solver may fail a member. Whatever else raises here is not an outcome.
            try:
                result = solver.run(release.depth, observers=[recorder])
            except (ArithmeticError, ValueError, RuntimeError) as exc:
                attempt["error"] = f"{type(exc).__name__}: {exc}"
            else:
                run, details = self._reduce(directory, release, recorder, result, tried)
                document |= details
                attempt["simulated_time_s"] = run.end_time_s
            row = outcome(
                run,
                cfl=cfl,
                seed=seed,
                index=index,
                parameters=drawn,
                horizon_s=settings.max_time_s,
                resolution_m=settings.resolution_m,
                n_transects=len(self.transects),
                n_bins=CORRIDOR_BINS,
            )
            if not row.failed.all():
                break
        document["attempts"] = attempts
        document["status"] = dict(zip(self.ids, row.status[0].tolist(), strict=True))
        document["end_status"] = str(row.end_status[0])
        document["core_s"] = time.process_time() - clock
        pq.write_table(row.to_arrow(self.ids), directory / OUTCOME_FILENAME, compression="zstd")
        document["files"] = {p.name: sha256_of_file(p) for p in sorted(directory.iterdir())}
        document = json.loads(json.dumps(document))
        document[DIGEST] = record_digest(document)
        unfinished = directory / (RUN_FILENAME + UNFINISHED)
        unfinished.write_text(
            json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        self._ledger(block_name, run_id, directory, input_hash)
        # Last and in one step, because its presence is what marks the member as finished.
        os.replace(unfinished, directory / RUN_FILENAME)
        return StoredMember(
            row=row,
            core_s=document["core_s"],
            size_bytes=sum(p.stat().st_size for p in directory.iterdir()),
            cached=False,
        )

    def _set_up(
        self, parameters: VoellmyParameters, settings: SolverSettings, release: Emplacement
    ) -> tuple[VoellmySolver, CorridorRecorder]:
        terrain = self.terrain
        recorder = CorridorRecorder(
            chainage_m=np.asarray(terrain.chainage_m, dtype=np.float64),
            river_mask=terrain.river_mask,
            cell_area_m2=terrain.cell_area_m2,
            transect_chainage_m=[t.chainage_m for t in self.transects],
            velocity_cap_m_s=settings.max_velocity_m_s,
            release_depth_m=release.depth,
        )
        solver = VoellmySolver(
            bed=np.asarray(terrain.elevation, dtype=np.float64),
            domain_mask=terrain.domain_mask,
            outflow_mask=terrain.outflow_mask,
            erodible_depth=np.asarray(terrain.erodible_depth, dtype=np.float64),
            parameters=parameters,
            settings=settings,
            side_outlet_mask=terrain.side_outlet_mask,
        )
        return solver, recorder

    def _reduce(
        self,
        directory: Path,
        release: Emplacement,
        recorder: CorridorRecorder,
        result: RunResult,
        settings: SolverSettings,
    ) -> tuple[MemberRun, dict[str, Any]]:
        """The run as the row needs it, and the rest of `run.json`. Writes the rasters."""
        terrain = self.terrain
        volumes = _stored_volumes(terrain, result)
        profile = reduce_to_corridor(terrain, result)
        for name, data in (
            ("max_depth", result.max_depth),
            ("max_speed", result.max_speed),
            ("arrival_time", result.arrival_time_s),
            ("deposit_depth", result.deposit_depth),
        ):
            write_raster(directory / f"{name}.tif", np.asarray(data, dtype=np.float64), terrain)
        balance = result.mass_balance
        run = MemberRun(
            first_s=recorder.first_s,
            peak_depth_m=recorder.peak_depth_m,
            peak_discharge_m3s=recorder.peak_discharge_m3s,
            front_s=np.asarray(recorder.front_s),
            front_m=np.asarray(recorder.front_m),
            last_clip_s=recorder.last_clip_s,
            end_time_s=result.time_s,
            emptied=not bool((np.asarray(result.deposit_depth) > settings.dry_depth_m).any()),
            max_depth_bins_m=profile.max_depth_m,
            arrival_bins_s=recorder.bin_first_s,
            deposit_bins_m=profile.deposit_depth_m,
            bin_chainage_m=profile.chainage_m,
            outflow_m3=result.outflow_volume_m3,
            lateral_outflow_m3=result.lateral_outflow_volume_m3,
            added_ground_m3=volumes["on_added_ground_m3"],
            mass_error=float(balance["relative_error"]),
            release_entry_m=release.chainage_max_m,
        )
        return run, {
            "mass_balance": balance,
            "volumes": volumes,
            "numerical_flags": result.flags.as_dict(),
            "steps": result.steps,
            "simulated_time_s": result.time_s,
            "release": {
                "mean_depth_m": release.mean_depth_m,
                "shortfall_fraction": release.shortfall_fraction,
                "chainage_max_m": release.chainage_max_m,
            },
            "front_s": recorder.front_s,
            "front_m": recorder.front_m,
            "hydrograph_s": recorder.hydrograph_s,
            "hydrograph_m3s": dict(
                zip(self.ids, np.asarray(recorder.hydrograph_m3s).T.tolist(), strict=True)
            ),
        }

    def _ledger(self, block_name: str, run_id: str, directory: Path, input_hash: str) -> None:
        now = datetime.now(tz=UTC)
        for path in sorted(directory.iterdir()):
            final = path.with_name(path.name.removesuffix(UNFINISHED))
            self.ledger.append(
                ManifestEntry(
                    source=DataSource.simulation_output,
                    product_id=f"runout_v2/v{SOLVER_VERSION}/{block_name}/{run_id}/{final.name}",
                    product_level=f"{SOLVER_NAME} v{SOLVER_VERSION}",
                    aoi_id=self.aoi_id,
                    path=final.relative_to(self.repo).as_posix(),
                    sha256=sha256_of_file(path),
                    size_bytes=path.stat().st_size,
                    retrieved_at=now,
                    licence=output_licence(self.terrain),
                    provenance=Provenance.derived,
                    status=ManifestStatus.fetched,
                    adapter="runout_swe_voellmy",
                    adapter_version=SOLVER_VERSION,
                    params={"input_hash": input_hash, "terrain_hash": self.terrain_hash},
                    notes=NOT_RAVAFLOW,
                )
            )
