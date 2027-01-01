"""Which river bed the new ensemble runs on, and what it takes to change that.

Three beds can be built by name: today's, and the two that meet launch condition L11. **Today's is
in force, and it is refused.** Each name stands for one bed: `build_bed` raises unless the ground it
has built hashes to what is written here, so nothing else can run under an accepted name.

Accepting another bed takes two acts of a person, and a change of code that follows from the first:

1. an amendment of `reports/runout_v2/PREREGISTRATION.md` names the bed and its two hashes, in the
   sentence that `ACCEPTING` reads. Drafts are in `reports/runout_v2/drafts/`;
2. `IN_FORCE` below is set to the same name, in the same commit as the amendment;
3. the owner writes that the bed with this hash may carry the ensemble, in `owner_decisions.json`.

`acceptance_problems` says which of them is missing. Everything that runs the v2 ensemble's members
on the corridor, or times them, asks it first. There is no option and no environment variable for
any of this. This program cannot tell who wrote a file. It checks that it is committed and that a
name is in it.
"""

from __future__ import annotations

import functools
import json
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.bed import BEDS as SPECS
from serac.models.runout.bed import BedInputs
from serac.models.runout.bed_check import fingerprint
from serac.models.runout.bed_layers import (
    OSM_FIXTURE,
    load_native_layers,
    load_structures,
    unmasked_pond_depth,
)
from serac.models.runout.corridor import load_frame
from serac.models.runout.design_v2 import DESIGN_V2_DIR
from serac.models.runout.preregistration import (
    PREREGISTRATION_FILENAME,
    amendments,
    history_problems,
    is_committed,
    text_problems,
)
from serac.models.runout.terrain import (
    DEFAULT_AOI,
    CorridorTerrain,
    build_terrain,
    coarsen_grid,
    corridor_terrain,
    find_corridor_dem,
    read_corridor_polygons,
)
from serac.pipelines.grid import grid_path, load_grid

DECISIONS_FILENAME = "owner_decisions.json"
TODAY = "today"


@dataclass(frozen=True)
class NamedBed:
    """A bed that may be built by name, and the only ground that name stands for."""

    name: str
    sha256_60m: str
    """`bed_check.fingerprint` at 60 m. The plan, the owner and the library all name a bed by it."""
    sha256_30m: str
    what_a_forecast_says: str = ""
    """Of this bed alone. The ground it stands on decides which way a forecast errs."""

    def sha256(self, resolution_m: float) -> str:
        known = {60.0: self.sha256_60m, 30.0: self.sha256_30m}
        if resolution_m not in known:
            raise ValueError(f"bed {self.name!r} has no recorded hash at {resolution_m:g} m")
        return known[resolution_m]


NAMED_BEDS: dict[str, NamedBed] = {
    bed.name: bed
    for bed in (
        NamedBed(
            TODAY,
            "d33c0ab7b35c069eda7e2a9104f584d9396d87ad5ce6daafc5491be5ed7a3660",
            "74c03f80bfce2666d428b5885e3450f6e64811faa497fc1ba087feff1b85e896",
        ),
        NamedBed(
            "lower-of-two",
            "6fd8eeea28accc5d3e2546d9dd2483fa3b69a5e95a7121db15943cb889af3307",
            "97528dc397a414245886de3f0f08c44ff917fa22ddb4e26e55836495beb65f7d",
            "River bed `lower-of-two`: walls across the river were taken away where one elevation "
            "source, AW3D30, is lower than GLO-30, by up to 204 m. In part of those places a third "
            "source, SRTM, agrees with the wall. Wherever a wall that was taken away is real, flow "
            "passes too early. The bed fails nine of its own design rules at 60 m cells and a "
            "tenth at 30 m, no measured river level was compared with it, and the size of its "
            "channel depends on the grid. Elevation data: ALOS World 3D-30m (AW3D30), original "
            "data provided by JAXA.",
        ),
        NamedBed(
            "patch-breach",
            "5cf3d9144a184432b299ce87ba04d4741df9c4b91fa16e04a673d29006dda3e2",
            "3a225d1e39f96624acc49372edf512cee97dd3e9ab1e1065ee52d51bc5c8b875",
            "River bed `patch-breach`: walls across the river were cut, by up to 87 m, where "
            "GLO-30 was itself patched from another source. A patch is doubtful ground and not "
            "proven false, and some of what was cut is shown by all three elevation sources. "
            "Wherever a wall that was cut is real, flow passes too early. The bed fails nine of "
            "its own design rules at 60 m cells and a tenth at 30 m, no measured river level "
            "was compared with it, and the size of its channel depends on the grid.",
        ),
    )
}
"""The hashes are those of `reports/runout_bed/l11.json`, which a test compares. They were made on a
Mac. Another platform may resample the elevation models differently in the last digit. Then the bed
is refused there, and not run under this name."""

IN_FORCE = TODAY
"""The bed that the launcher builds. **Today's does not meet L11**, so no ensemble may run on it."""
BED_SHA256 = NAMED_BEDS[IN_FORCE].sha256_60m
"""Of the 60 m bed in force. A library of any other bed is refused. `validate-runout` works it out
again wherever the elevation models are on disk."""


class WrongBedError(ValueError):
    """The ground that was built is not the ground its name stands for."""


class BedNotAcceptedError(RuntimeError):
    """The plan and the owner have not both accepted this bed, so nothing runs on it."""


# -- building --------------------------------------------------------------------------------------


def _conditioned(repo: Path, name: str, resolution_m: float) -> CorridorTerrain:
    """A bed of `bed.py`, on the whole AOI grid: a side valley may leave the corridor's window.

    The layers go through single precision, as in `scripts/runout_bed_report.py`, which built the
    beds that were judged. Without it the last digits differ, and so would the hash.
    """
    aoi = repo / "data" / "aoi" / DEFAULT_AOI
    base = load_grid(grid_path(repo / "data", DEFAULT_AOI))
    grid = coarsen_grid(base, round(resolution_m / base.resolution_m))
    frame = load_frame(aoi, grid.epsg)
    dem, dem_sha256 = find_corridor_dem(repo)
    layers, extra = load_native_layers(repo, grid, dem, aoi_id=DEFAULT_AOI)

    def single(values: Any) -> Any:
        return np.asarray(values, dtype=np.float32).astype(np.float64)

    sources = {"glo": "glo_nearest", "srtm": "srtm", "aw3d": "aw3d_nearest"}
    layers = replace(
        layers,
        glo=single(layers.glo),
        hem=single(layers.hem),
        aw3d=single(layers.aw3d),
        pond_depth={k: single(unmasked_pond_depth(extra[v])) for k, v in sources.items()},
    )
    return build_terrain(
        dem_path=dem,
        dem_sha256=dem_sha256,
        grid=grid,
        corridor_geoms_4326=read_corridor_polygons(aoi),
        frame=frame,
        bed=BedInputs(SPECS[name], layers, load_structures(repo / OSM_FIXTURE, frame)),
    )


@functools.lru_cache(maxsize=4)
def build_bed(repo: Path, name: str, resolution_m: float) -> CorridorTerrain:
    """The bed of that name, if it is the recorded one. It runs no flow and accepts nothing.

    Raises `FileNotFoundError` without the elevation models, and `WrongBedError` if the ground is
    not what the name stands for.
    """
    if name not in NAMED_BEDS:
        raise ValueError(f"no bed is named {name!r}; there are {sorted(NAMED_BEDS)}")
    expected = NAMED_BEDS[name].sha256(resolution_m)
    if name == TODAY:
        terrain = corridor_terrain(repo, resolution_m=resolution_m)
    else:
        terrain = _conditioned(repo, name, resolution_m)
    if (found := fingerprint(terrain)) != expected:
        raise WrongBedError(
            f"bed {name!r} at {resolution_m:g} m was built as {found[:12]}, and the one on record "
            f"is {expected[:12]}; nothing may run on it under this name"
        )
    return terrain


def tree_bed(repo: Path, resolution_m: float) -> CorridorTerrain:
    """The bed in force."""
    return build_bed(repo, IN_FORCE, resolution_m)


# -- accepting -------------------------------------------------------------------------------------

ACCEPTING = re.compile(
    r"^\*\*The ensemble runs on the bed `(?P<name>[a-z-]+)`\*\*, "
    r"sha256 `(?P<at_60>[0-9a-f]{64})` at 60 m and `(?P<at_30>[0-9a-f]{64})` at 30 m\.$",
    flags=re.MULTILINE,
)


def accepting_sentence(name: str) -> str:
    """The sentence of an amendment that `ACCEPTING` reads."""
    bed = NAMED_BEDS[name]
    return (
        f"**The ensemble runs on the bed `{name}`**, sha256 `{bed.sha256_60m}` at 60 m and "
        f"`{bed.sha256_30m}` at 30 m."
    )


def _accepted_in(text: str) -> tuple[re.Match[str] | None, list[str]]:
    """The sentence that counts, and what is wrong with any other.

    It counts as the first line of an amendment's own text, and the last such amendment counts. The
    same words further down may be a quotation or an option that was turned down, so they stop all.
    """
    last, problems = None, []
    for entry in amendments(text):
        found = list(ACCEPTING.finditer(entry.text))
        if not found:
            continue
        above = entry.text[: found[0].start()].rstrip("\n").splitlines()[-1]
        if len(found) > 1 or not above.startswith("- Member outcomes existed: "):
            problems.append(
                f"amendment {entry.number} names a bed twice or not in its first line, so it is "
                "not clear which one it accepts"
            )
        last = found[0]
    return last, problems


def plan_problems(text: str) -> list[str]:
    """Why the plan in `text` does not name the bed in force.

    Without a sentence that accepts a bed the plan means today's (amendments 1 and 13). That is
    enough to measure it, and not to run on it: see `acceptance_problems`.
    """
    named, problems = _accepted_in(text)
    name = named["name"] if named else TODAY
    bed = NAMED_BEDS[IN_FORCE]
    if name != IN_FORCE:
        problems.append(f"the plan names the bed {name!r} and the code builds {IN_FORCE!r}")
    elif named and (named["at_60"], named["at_30"]) != (bed.sha256_60m, bed.sha256_30m):
        problems.append(f"the plan gives the bed {name!r} other hashes than the code")
    return problems


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A JSON object in which no key is there twice. Python would keep the last without a word."""
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key is there twice")
    return found


def _is_date(value: Any) -> bool:
    try:
        return isinstance(value, str) and bool(date.fromisoformat(value))
    except ValueError:
        return False


def _decision_problems(path: Path) -> list[str]:
    """What is missing from the owner's answer about the bed in force."""
    try:
        decisions = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_once)
    except FileNotFoundError:
        return [f"{path.name} does not exist: the owner has accepted no bed"]
    except (OSError, ValueError) as exc:
        return [f"{path.name} cannot be read: {exc}"]
    if not isinstance(decisions, dict):
        return [f"{path.name} is not a JSON object"]
    problems = []
    who = decisions.get("decided_by")
    if not isinstance(who, str) or not who.strip():
        problems.append(f"{path.name} has no name")
    if not _is_date(decisions.get("decided_on")):
        problems.append(f"{path.name} has no date such as 2027-01-15")
    answer = decisions.get("bed")
    if not isinstance(answer, dict) or answer.get("sha256") != NAMED_BEDS[IN_FORCE].sha256_60m:
        problems.append(f"{path.name} does not answer for the bed in force, {IN_FORCE!r}")
    elif answer.get("may_carry_the_ensemble") is not True:
        problems.append(f"the owner does not let the bed {IN_FORCE!r} carry the ensemble")
    return problems


def acceptance_problems(repo: Path, name: str) -> list[str]:
    """Every reason why nothing may run on the bed `name`. Empty once it has been accepted."""
    if name not in NAMED_BEDS:
        return [f"no bed is named {name!r}; there are {sorted(NAMED_BEDS)}"]
    problems = []
    if name != IN_FORCE:
        problems.append(f"the bed in force is {IN_FORCE!r}, not {name!r}")
    plan = repo / DESIGN_V2_DIR / PREREGISTRATION_FILENAME
    decisions = repo / DESIGN_V2_DIR / DECISIONS_FILENAME
    if plan.is_file():
        text = plan.read_text(encoding="utf-8")
        problems += plan_problems(text) + text_problems(text)
        if _accepted_in(text)[0] is None:
            problems.append("no amendment of the plan accepts a bed")
        history = history_problems(repo, DESIGN_V2_DIR, text)
        problems += ["git does not hold the plan's history"] if history is None else history
    else:
        problems.append(f"{plan.name} does not exist")
    problems += _decision_problems(decisions)
    problems += [
        f"{path.name} is not committed as it stands"
        for path in (plan, decisions)
        if path.is_file() and not is_committed(repo, path)
    ]
    # git keeps only where a link points to, and not what stands there
    problems += [
        f"{path.name} is a symbolic link" for path in (plan, decisions) if path.is_symlink()
    ]
    return problems


def require_accepted_bed(repo: Path, name: str | None = None) -> None:
    """Raise `BedNotAcceptedError` unless the plan, the code and the owner all name this bed.

    `name` is the bed in force unless one is given. Giving one only adds a check.
    """
    name = IN_FORCE if name is None else name
    if problems := acceptance_problems(repo, name):
        raise BedNotAcceptedError(f"nothing is run on the bed {name!r}: " + "; ".join(problems))
