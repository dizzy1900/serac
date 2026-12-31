"""The v2 ensemble design: independent draws from a stated prior.

The preregistration (`reports/runout_v2/PREREGISTRATION.md`, section 5) fixes everything here. Two
properties carry the forecast's guarantees, and both are the reverse of the v0 design:

* **Members are independent draws**, not a Latin hypercube. An order statistic bounds a new draw
  only if the new draw and the members come from the same law independently.
* **Member `j` is a pure function of `(seed, j)`**, so an ensemble can be extended without
  redrawing, and any member can be recomputed by a gate from two integers.

`mu`, `xi` and the volume range all come from estimates of the Langtang 2026 event itself. An
ensemble drawn from them is not independent evidence about that event.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.params import SolverSettings, VoellmyParameters, stable_hash

F64 = NDArray[np.float64]

DESIGN_V2_VERSION = "2.2.0"
"""2.0.0 was the design before amendments 1 to 4. Amendment 5 left the members as they were."""
DESIGN_V2_DIR = Path("reports") / "runout_v2"
DESIGN_V2_FILENAME = "design.json"

LIBRARY_SEED = 20261224
VERIFICATION_SEED = 20261225
SECOND_VERIFICATION_SEED = 20261226

REGIME_SPLIT_MU = 0.02
"""Below it is regime A, from it upwards regime B. Which one a real flow belongs to is unknown."""

REGIMES: tuple[str, str] = ("A", "B")

HORIZON_S = 21_600.0
LIBRARY_RESOLUTION_M = 60.0
GRID_RESOLUTION_M = 30.0
CRITICAL_SHEAR_PA = 500.0
UNSOURCED = "unsourced"


@dataclass(frozen=True)
class Prior:
    """One sampled parameter, its range, and where the range comes from."""

    name: str
    low: float
    high: float
    log: bool
    unit: str
    source: str
    """`unsourced` where no document supports the range, or part of it."""
    source_note: str

    def draw(self, unit: float) -> float:
        if self.log:
            span = math.log(self.high) - math.log(self.low)
            return math.exp(math.log(self.low) + unit * span)
        return self.low + unit * (self.high - self.low)

    def contains(self, value: float) -> bool:
        return self.low <= value <= self.high


PRIORS: tuple[Prior, ...] = (
    Prior(
        "mu",
        0.001,
        0.30,
        True,
        "1",
        f"regime A: doi:10.31223/x5250r, doi:10.31223/x5rr8v; regime B: {UNSOURCED}",
        "Both preprints inferred the values below 0.02 from this event's arrival times. The floor "
        "of 0.001 and the range from 0.02 to 0.30 have no source in this repository.",
    ),
    Prior(
        "xi_m_s2",
        500.0,
        6500.0,
        True,
        "m/s2",
        f"upper part: doi:10.31223/x5250r, doi:10.31223/x5rr8v; lower bound: {UNSOURCED}",
        "Also inferred from this event.",
    ),
    Prior(
        "release_volume_m3",
        1.0e7,
        4.9e8,
        True,
        "m3",
        "doi:10.1007/s10346-026-02886-8, doi:10.31223/x5250r, doi:10.21203/rs.3.rs-11386405/v1, "
        "doi:10.31223/x5rr8v, doi:10.21203/rs.3.rs-11990148/v1, doi:10.53055/icimod.1150, "
        "doi:10.64123/mijce.v3.i1.1",
        "All of this event's attributed estimates. The owner chose the range on 31 December 2026 "
        "(amendment 15). The two estimates above 200 million m3 are weak: a mass inferred from "
        "seismic force, quoted second hand, and a value adopted for a model run.",
    ),
    Prior(
        "ice_fraction",
        0.10,
        0.35,
        False,
        "1",
        "data/events/langtang-lhende-2026.json (rock_fraction)",
        "Enters this solver only through the bulk density.",
    ),
    Prior(
        "entrainment_coefficient",
        1.0e-4,
        3.0e-2,
        True,
        "1",
        UNSOURCED,
        "No measured coefficient exists for this closure. A paired block at zero measures its "
        "effect.",
    ),
    Prior(
        "release_band_base_m",
        3600.0,
        4600.0,
        False,
        "m",
        "modelling device, as in the v0 design",
        "Not an observation of where the release started.",
    ),
    Prior(
        "release_band_width_m",
        400.0,
        1200.0,
        False,
        "m",
        "modelling device, as in the v0 design",
        "Not an observation of how wide the release was.",
    ),
)

SETTINGS: dict[str, Any] = {
    "resolution_m": LIBRARY_RESOLUTION_M,
    "cfl": 0.45,
    "max_time_s": HORIZON_S,
    "dry_depth_m": 0.02,
    "output_interval_s": 30.0,
    # No kinetic stop: v0's would have ended 27 of 60 low-friction members that went on > 1 km.
    "stop_kinetic_fraction": 0.0,
}


@dataclass(frozen=True)
class Block:
    """One set of runs. Paired blocks re-run library members with one setting changed."""

    name: str
    seed: int
    size: int
    purpose: str
    settings: dict[str, Any]
    zero_entrainment: bool = False
    regime_a_only: bool = False
    other_bed: bool = False
    """Run on `bed_check.alternative` of the bed in the tree."""
    only_after_failure: bool = False
    """Run only if the first verification block showed a failure (amendment 2)."""


BLOCKS: tuple[Block, ...] = (
    Block("library", LIBRARY_SEED, 640, "the forecast", {}),
    Block(
        "verification",
        VERIFICATION_SEED,
        128,
        "fresh draws, run only after the library's sha256 is committed",
        {},
    ),
    Block(
        "grid30", LIBRARY_SEED, 32, "grid sensitivity, paired", {"resolution_m": GRID_RESOLUTION_M}
    ),
    Block(
        "bed_alt",
        LIBRARY_SEED,
        32,
        "effect of a second bed, paired",
        {},
        other_bed=True,
    ),
    Block(
        "no_entrainment",
        LIBRARY_SEED,
        32,
        "effect of the entrainment closure, paired",
        {},
        zero_entrainment=True,
    ),
    Block(
        "half_cfl", LIBRARY_SEED, 8, "time-step sensitivity, paired", {"cfl": 0.225}, False, True
    ),
    Block(
        "dry_5mm",
        LIBRARY_SEED,
        8,
        "dry-depth sensitivity, paired",
        {"dry_depth_m": 0.005},
        False,
        True,
    ),
    Block("repeat", LIBRARY_SEED, 4, "determinism", {}),
    Block(
        "verification2",
        SECOND_VERIFICATION_SEED,
        128,
        "one further test, only after a failure of the first",
        {},
        only_after_failure=True,
    ),
)

EXTENSION_STEP = 128
EXTENSION_MAX = 640
"""If a transect has too few arrivals, the library grows by this step, to at most this many more."""

ENOUGH_ARRIVED = 100
SHARE_THAT_NEEDS_THEM = 0.10
"""G-size: every transect that at least this share of members reaches needs that many arrivals."""

RETRY_CFL_FACTOR = 0.5
"""A member that failed is run once more with its CFL number times this, and that result stands."""


def block(name: str) -> Block:
    for candidate in BLOCKS:
        if candidate.name == name:
            return candidate
    raise KeyError(f"no block {name!r}; there are {[b.name for b in BLOCKS]}")


def member_values(seed: int, index: int) -> dict[str, float]:
    """Member `index`: one independent draw from the prior, from two integers alone."""
    if index < 0:
        raise IndexError(index)
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, index])))
    unit = rng.random(len(PRIORS))
    return {prior.name: prior.draw(float(u)) for prior, u in zip(PRIORS, unit, strict=True)}


def regime_of(mu: float) -> str:
    return REGIMES[0] if mu < REGIME_SPLIT_MU else REGIMES[1]


def regime_shares(low: float, high: float) -> dict[str, float]:
    """How a log-uniform prior on `mu` divides between the regimes. A convention, not knowledge."""
    share_a = math.log(REGIME_SPLIT_MU / low) / math.log(high / low)
    return {REGIMES[0]: share_a, REGIMES[1]: 1.0 - share_a}


def block_indices(which: Block) -> list[int]:
    """The member indices of a block, in the order they are run."""
    if not which.regime_a_only:
        return list(range(which.size))
    out: list[int] = []
    index = 0
    while len(out) < which.size:
        if regime_of(member_values(which.seed, index)["mu"]) == REGIMES[0]:
            out.append(index)
        index += 1
    return out


def member(which: Block, index: int) -> tuple[str, VoellmyParameters, SolverSettings]:
    """`(run_id, parameters, settings)` of one member of a block."""
    values = member_values(which.seed, index)
    base = values["release_band_base_m"]
    parameters = VoellmyParameters(
        release_volume_m3=values["release_volume_m3"],
        ice_fraction=values["ice_fraction"],
        release_elevation_band_m=(base, base + values["release_band_width_m"]),
        entrainment_coefficient=0.0
        if which.zero_entrainment
        else values["entrainment_coefficient"],
        mu=values["mu"],
        xi_m_s2=values["xi_m_s2"],
        critical_shear_pa=CRITICAL_SHEAR_PA,
    )
    settings = SolverSettings.model_validate({**SETTINGS, **which.settings})
    return f"{which.name.replace('_', '-')}-{index:04d}", parameters, settings


def design_payload() -> dict[str, Any]:
    """Everything that defines the design. The solver is not part of it: section 10 names that."""
    return {
        "design_version": DESIGN_V2_VERSION,
        "sampling": "independent draws; member j is PCG64(SeedSequence([seed, j]))",
        "priors": [asdict(prior) for prior in PRIORS],
        "critical_shear_pa": CRITICAL_SHEAR_PA,
        "regime_split_mu": REGIME_SPLIT_MU,
        "settings": SETTINGS,
        "blocks": [asdict(b) for b in BLOCKS],
        "extension": {
            "step": EXTENSION_STEP,
            "max_extra": EXTENSION_MAX,
            "while_fewer_arrivals_than": ENOUGH_ARRIVED,
            "at_transects_with_a_share_of_at_least": SHARE_THAT_NEEDS_THEM,
        },
        "retry_of_a_failed_member": {"times": 1, "cfl_factor": RETRY_CFL_FACTOR},
    }


def design_hash(name: str) -> str:
    """Identity of one block: the priors, the settings, the seed, and the first and last member."""
    payload = design_payload()
    which = block(name)
    indices = block_indices(which)
    payload["blocks"] = [asdict(which)]
    payload["first_and_last_member"] = [
        member_values(which.seed, i) for i in (indices[0], indices[-1])
    ]
    return stable_hash(payload)


def design_text() -> str:
    """The frozen design file, exactly."""
    document = {
        "status": (
            "Frozen. PREREGISTRATION.md, section 10, says whether this design has been launched, "
            "when, and with which solver."
        ),
        **design_payload(),
        "design_hashes": {b.name: design_hash(b.name) for b in BLOCKS},
        "total_runs": sum(b.size for b in BLOCKS if not b.only_after_failure),
    }
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def write_design(directory: Path) -> Path:
    """Write the design beside its preregistration."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / DESIGN_V2_FILENAME
    path.write_text(design_text(), encoding="utf-8")
    return path
