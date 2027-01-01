"""A made-up simulator whose answers are known, for testing the forecast machinery.

SYNTHETIC. None of this describes a flow. The parameter draws are the real design's; the outcomes
are formulas chosen so that every quantity a forecast publishes can be computed another way. It is
generated in the tests and never written outside a temporary directory.
"""

from __future__ import annotations

import math
import shutil
from collections.abc import Callable
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from serac.domain.manifest import Provenance
from serac.models.runout.bed_choice import BED_SHA256
from serac.models.runout.design_v2 import (
    DESIGN_V2_DIR,
    HORIZON_S,
    LIBRARY_SEED,
    PRIORS,
    VERIFICATION_SEED,
    block,
    block_indices,
    design_hash,
    member,
    member_values,
)
from serac.models.runout.library import (
    Library,
    LibraryManifest,
    MemberTable,
    Status,
    TransectRef,
    paired_sensitivity,
    solver_source_sha256,
)
from serac.models.runout.params import SOLVER_VERSION
from serac.models.runout.preregistration import _blanked

F64 = NDArray[np.float64]

# where the committed AOI has them, because a gate compares
TRANSECTS = {
    "rasuwagadhi-gyirong": 16_875.118,
    "syabrubesi": 31_120.672,
    "betrawati": 62_370.549,
    "galchhi": 96_974.627,
}
IDS = list(TRANSECTS)
CHAINAGE = np.asarray(list(TRANSECTS.values()))
BINS = np.arange(400) * 250.0 + 125.0
CORRIDOR_M = 100_000.0

Law = Callable[[dict[str, F64]], tuple[F64, F64]]


def before_launch(source: Path, target: Path) -> Path:
    """Copy the committed design of `source` into `target`, as it was before any launch.

    The launch record is blanked, and evidence, decisions and libraries are left behind. A test that
    needs a repository in a known state must not change its meaning on the day of the real launch.
    """
    directory = target / DESIGN_V2_DIR
    directory.mkdir(parents=True)
    for name in ("design.json", "evidence_v0.2.0.json"):
        shutil.copy(source / DESIGN_V2_DIR / name, directory / name)
    text = (source / DESIGN_V2_DIR / "PREREGISTRATION.md").read_text(encoding="utf-8")
    (directory / "PREREGISTRATION.md").write_text(_blanked(text), encoding="utf-8")
    return directory


def draws(seed: int, indices: list[int]) -> dict[str, F64]:
    values = [member_values(seed, i) for i in indices]
    return {p.name: np.asarray([v[p.name] for v in values]) for p in PRIORS}


def friction_law(p: dict[str, F64]) -> tuple[F64, F64]:
    """`(front speed m/s, distance at which it stops m)`: low friction goes faster and further."""
    volume = p["release_volume_m3"] / 4.0e7
    speed = (
        40.0
        * (p["mu"] / 0.001) ** -0.5
        * volume**0.1
        * (p["entrainment_coefficient"] / 1.0e-4) ** -0.3
    )
    return speed, 8_000.0 * (0.3 / p["mu"]) ** 0.55 * volume**0.25


def volume_law(p: dict[str, F64]) -> tuple[F64, F64]:
    """A known answer. The arrival at the first transect is exactly log-uniform from 600 s to
    9,600 s, because the volume is log-uniform over the design's range."""
    span = next(q for q in PRIORS if q.name == "release_volume_m3")
    share = np.log(p["release_volume_m3"] / span.low) / math.log(span.high / span.low)
    time = 600.0 * 16.0**share
    return CHAINAGE[0] / time, np.full(len(time), 1.0e9)


def table(
    seed: int,
    indices: list[int],
    law: Law = friction_law,
    *,
    slow_down: F64 | None = None,
    deepen: F64 | None = None,
    cfl: float = 0.45,
    failed: tuple[int, ...] = (),
) -> MemberTable:
    p = draws(seed, indices)
    n = len(indices)
    speed, stop = law(p)
    if slow_down is not None:
        speed = speed / slow_down
    time = CHAINAGE[None, :] / speed[:, None]
    gets_there = stop[:, None] >= CHAINAGE[None, :]
    status = np.full((n, len(IDS)), str(Status.stopped_short), dtype="<U13")
    status[gets_there & (time <= HORIZON_S)] = Status.arrived
    front = np.minimum(np.minimum(stop, speed * HORIZON_S), CORRIDOR_M)
    moving = np.minimum(stop, CORRIDOR_M) > speed * HORIZON_S
    status[moving[:, None] & (status != Status.arrived)] = Status.censored
    depth = 0.6 + 20.0 * np.sqrt(p["release_volume_m3"] / 4.0e7)[:, None] * np.exp(
        -CHAINAGE / 60_000.0
    )
    if deepen is not None:
        depth = depth * deepen[:, None]
    profile = np.where(BINS[None, :] <= front[:, None], depth[:, :1], 0.0)
    gone = front >= CORRIDOR_M
    runout = np.asarray([BINS[row > 1.0].max(initial=0.0) for row in profile])
    bad = np.isin(np.asarray(indices), failed)
    status[bad] = Status.failed
    arrived = status == Status.arrived
    unknown = np.full(n, np.nan)
    return MemberTable(
        seed=np.full(n, seed, dtype=np.int64),
        index=np.asarray(indices, dtype=np.int64),
        parameters=p,
        status=status,
        arrival_s=np.where(arrived, time, np.nan),
        first_2cm_s=np.where(arrived, time * 0.98, np.nan),
        first_2m_s=np.where(arrived, time * 1.05, np.nan),
        peak_depth_m=np.where(arrived, depth, np.nan),
        peak_discharge_m3s=np.where(arrived, depth * speed[:, None] * 60.0, np.nan),
        runout_m=np.where(bad, np.nan, runout),
        runout_open=(moving | gone) & ~bad,
        outflow_m3=np.where(bad, np.nan, np.where(gone, 1.0e5, 0.0)),
        lateral_outflow_m3=unknown.copy(),
        added_ground_m3=unknown.copy(),
        mass_error=np.where(bad, np.nan, 1.0e-14),
        last_clip_s=unknown.copy(),
        cfl=np.where(bad, cfl / 2.0, cfl),
        final_advance_m=np.where(bad, np.nan, np.where(moving, speed * 1800.0, 0.0)),
        release_entry_m=np.where(bad, np.nan, 500.0),
        end_status=np.where(
            bad, "failed", np.where(moving, "moving", np.where(gone, "left_corridor", "stopped"))
        ),
        max_depth_bins_m=np.where(bad[:, None], 0.0, profile),
        arrival_bins_s=np.where((profile > 0.0) & ~bad[:, None], BINS / speed[:, None], np.nan),
        deposit_bins_m=np.where(bad[:, None], 0.0, 0.2 * profile),
    )


def grid_factor(indices: list[int]) -> F64:
    """How much longer the pretend 30 m grid takes: 0.98 to 1.02, by index."""
    return np.exp(0.01 * (np.asarray(indices) % 5 - 2.0))


def depth_factor(indices: list[int]) -> F64:
    """How much deeper the pretend 30 m grid is: 0.96 to 1.04, by index."""
    return np.exp(0.02 * (np.asarray(indices) % 5 - 2.0))


def bed_factor(indices: list[int]) -> F64:
    """How much longer the pretend second bed takes, and how much deeper it is."""
    return np.exp(0.015 * (np.asarray(indices) % 3 - 1.0))


def library(
    n: int = 640,
    law: Law = friction_law,
    *,
    failed: tuple[int, ...] = (),
    with_grid: bool = True,
    with_bed: bool = True,
    **changes: object,
) -> Library:
    """An in-memory library, labelled synthetic unless a test says otherwise."""
    members = table(LIBRARY_SEED, list(range(n)), law, failed=failed)
    paired = list(range(min(n, 32)))
    fine = table(
        LIBRARY_SEED, paired, law, slow_down=grid_factor(paired), deepen=depth_factor(paired)
    )
    other = table(
        LIBRARY_SEED, paired, law, slow_down=bed_factor(paired), deepen=bed_factor(paired)
    )
    fields: dict[str, object] = {
        "provenance": Provenance.synthetic,
        "solver_version": SOLVER_VERSION,
        "solver_source_sha256": solver_source_sha256(),
        "bed_sha256": BED_SHA256,
        "design_hash": design_hash("library"),
        "aoi_id": "lhende-khola-trishuli",
        "resolution_m": 60.0,
        "horizon_s": HORIZON_S,
        "velocity_cap_m_s": 120.0,
        "corridor_length_m": CORRIDOR_M,
        "transects": [TransectRef(transect_id=t, chainage_m=s) for t, s in TRANSECTS.items()],
        "bin_chainage_m": BINS.tolist(),
        "grid": paired_sensitivity(members, fine, IDS) if with_grid else {},
        "bed": paired_sensitivity(members, other, IDS) if with_bed else {},
        **changes,
    }
    return Library(manifest=LibraryManifest.model_validate(fields), members=members)


def paired_blocks(law: Law = friction_law) -> dict[str, MemberTable]:
    """Every other block that is always run, from the same made-up simulator."""
    out = {
        "verification": table(VERIFICATION_SEED, block_indices(block("verification")), law),
        "repeat": table(LIBRARY_SEED, block_indices(block("repeat")), law),
    }
    for name in ("grid30", "bed_alt", "no_entrainment", "half_cfl", "dry_5mm"):
        indices = block_indices(block(name))
        slow, deep = np.full(len(indices), 1.01), np.ones(len(indices))
        if name == "grid30":
            slow, deep = grid_factor(indices), depth_factor(indices)
        if name == "bed_alt":
            slow = deep = bed_factor(indices)
        cfl = member(block(name), indices[0])[2].cfl
        out[name] = table(LIBRARY_SEED, indices, law, slow_down=slow, deepen=deep, cfl=cfl)
    return out
