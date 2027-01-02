"""Start the v2 ensemble, or say why not.

`launch` checks conditions L1 to L10 of `reports/runout_v2/PREREGISTRATION.md` (section 5.6) and L11
(amendments 1, 11 and 12), and refuses while any one of them does not hold. There is no override. A
condition is worked out here from the tree, the launch record in section 10, the event record, the
report on the arrival effects of the cases that the solver misses, and two files that do not exist
until somebody has done the work behind them:

* `launch_evidence.json` -- **measurements** of the solver, of its compiled kernel and of the
  timing pilot. Numbers only. `launch_evidence_template` lists what is needed.
* `owner_decisions.json` -- the three answers of section 9, whether this bed may carry the ensemble
  (amendment 11), and the name of the person who gave them. This program cannot tell who wrote the
  file. It checks that a name is there and that the answers agree with the design, and no program
  may write it.

Members run one at a time in this process. There is no worker pool. `limit` lets a caller hold the
machine for one member at a time, and a finished member is never run twice.
"""

from __future__ import annotations

import ast
import fcntl
import functools
import hashlib
import importlib.machinery
import json
import math
import os
import re
import shutil
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.bed_check import (
    EDGE_FILL_MAX_M3,
    RIVER_FILL_MAX_M,
    BedMeasurement,
    alternative,
    map_problems,
    mapped_corridor,
    measure,
    opening_problems,
)
from serac.models.runout.bed_choice import (
    BED_SHA256,
    DECISIONS_FILENAME,
    plan_problems,
    require_accepted_bed,
    tree_bed,
)
from serac.models.runout.calibration_v2 import write as write_calibration
from serac.models.runout.calibration_v2 import write_reference
from serac.models.runout.design_v2 import (
    BLOCKS,
    DESIGN_V2_DIR,
    DESIGN_V2_FILENAME,
    EXTENSION_MAX,
    EXTENSION_STEP,
    HORIZON_S,
    LIBRARY_RESOLUTION_M,
    PRIORS,
    UNSOURCED,
    Block,
    block,
    block_indices,
    design_hash,
    design_text,
    member,
    member_values,
    regime_of,
)
from serac.models.runout.ensemble_forecast import SECOND_BLOCK, VERIFICATION_BLOCK
from serac.models.runout.library import (
    LIBRARY_MANIFEST,
    MAIN_BLOCK,
    Library,
    LibraryManifest,
    MemberTable,
    paired_sensitivity,
    solver_source_sha256,
    thin_transects,
)
from serac.models.runout.member_run import DIGEST, record_digest
from serac.models.runout.params import SOLVER_VERSION, SUPERSEDED_SOLVER_VERSIONS
from serac.models.runout.preregistration import (
    PREREGISTRATION_FILENAME,
    PREREGISTRATION_SHA256,
    git,
    history_problems,
    is_committed,
    launch_record,
    recorded,
    text_problems,
)

EVIDENCE_FILENAME = "launch_evidence.json"
EVENT_RECORD = Path("data/events/langtang-lhende-2026.json")
ARRIVAL_EFFECTS = f"reports/runout/arrival_effects_v{SOLVER_VERSION}.json"
"""What each missed verification case does to an arrival, measured (`scripts/`
`runout_arrival_effects.py`). Null where an arrival does not carry the fault of the case."""

FIRST_SOLVER = (0, 4, 0)
PILOT_MEMBERS = tuple(range(8))
MAX_CORE_HOURS = 40.0
MAX_BYTES = 512 * 1024**2
MIN_FREE_BYTES = 2 * 1024**3
GRID30_COST = 10.0
"""The upper end of the planned cost of a 30 m member, in 60 m members (section 5.5)."""
GRID30_BYTES = 4.0

STATISTICS_FILES = (
    "models/runout/bed_check.py",
    "models/runout/bed_choice.py",
    "models/runout/bed_layers.py",
    "models/runout/corridor.py",
    "models/runout/params.py",
    "models/runout/runner.py",
    "models/runout/orderstats.py",
    "models/runout/design_v2.py",
    "models/runout/library.py",
    "models/runout/member_outcome.py",
    "models/runout/member_run.py",
    "models/runout/ensemble_forecast.py",
    "models/runout/calibration_v2.py",
    "models/runout/calibration_page.py",
    "models/runout/class_trial.py",
    "models/runout/verification.py",
    "models/runout/preregistration.py",
    "validation/runout_v2.py",
)
"""What L8 freezes: everything between a solver field and a verdict."""

LEFT_OUT_VOLUMES = {
    ("park-2026-eartharxiv", 2.0e8): "a seismic force equivalent quoted second hand",
    ("ait-2026-beyond-a-flash-flood", 2.334e8): "adopted for a model run, not peer reviewed",
}
"""The public estimates that section 5.1 names as left out. No others may be."""


class LaunchRefusedError(RuntimeError):
    """A pre-registered condition does not hold, so no member is run."""


@dataclass(frozen=True)
class Condition:
    """One condition: whether it holds, and what was found."""

    name: str
    holds: bool
    found: str


def statistics_source_sha256() -> str:
    """One hash over the source of the forecast statistics and of the gates (L8)."""
    package = Path(__file__).resolve().parents[2]
    digest = hashlib.sha256()
    for name in STATISTICS_FILES:
        digest.update(f"{name}\0".encode())
        digest.update((package / name).read_bytes())
    return digest.hexdigest()


def launch_evidence_template() -> dict[str, Any]:
    """The measurements L2 to L5 need. Every value is null until somebody has measured it."""
    return {
        "solver_version": None,
        "solver_source_sha256": None,
        "solver_verification": {
            "creep_cells_in_six_hours": None,
            "mass_error": None,
            "dry_bank_channel_speed_ratio": None,
            "diagonal_channel_loss": None,
        },
        "missed_criteria_effect_on_arrival": {},
        "kernel_against_solver": [
            {"index": None, "reach_difference_m": None, "arrival_relative_difference": None}
        ],
        "pilot": [
            {"index": i, "core_s": None, "size_bytes": None, "release_entry_m": None}
            for i in PILOT_MEMBERS
        ],
    }


# -- the conditions --------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Situation:
    repo: Path
    directory: Path
    text: str
    record: dict[str, str]
    evidence: dict[str, Any]
    decisions: dict[str, Any]
    decisions_fault: str = ""


@dataclass(frozen=True)
class _Json:
    """A JSON file as found. One that does not exist is empty and has no fault."""

    content: dict[str, Any]
    fault: str = ""


def _json(path: Path) -> _Json:
    if not path.exists():
        return _Json({})
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _Json({}, f"{path.name} is there and cannot be read: {exc}")
    if not isinstance(loaded, dict):
        return _Json({}, f"{path.name} is there and is not a JSON object")
    return _Json(loaded)


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: Any) -> list[dict[str, Any]]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _brief(exc: Exception) -> str:
    return f"{type(exc).__name__}: {str(exc).partition(chr(10))[0]}"


def _number(value: Any) -> float:
    """NaN for anything that is not a finite number, so that every comparison with it fails."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return math.nan
    return float(value)


def _preregistration(at: _Situation) -> Condition:
    problems = text_problems(at.text)
    history = history_problems(at.repo, DESIGN_V2_DIR, at.text)
    problems += ["git does not hold its history"] if history is None else history
    path = at.directory / DESIGN_V2_FILENAME
    design = path.exists() and path.read_text(encoding="utf-8") == design_text()
    named = at.record.get("sha256 of this file at the commit that added it") == (
        PREREGISTRATION_SHA256
    )
    hashes = (
        at.record.get("Design hash, library") == design_hash(MAIN_BLOCK)
        and at.record.get("Design hash, verification block") == design_hash(VERIFICATION_BLOCK)
        and bool(at.record.get("Corridor elevation model sha256"))
        and bool(at.record.get("Launch date (UTC)"))
    )
    committed = is_committed(at.repo, at.directory / PREREGISTRATION_FILENAME)
    return Condition(
        "record",
        not problems and design and named and hashes and committed,
        f"pre-registration: {'; '.join(problems) or 'only appended to'}; design file "
        f"matches the code: {design}; launch record names this file: {named}, "
        f"the design hashes, terrain and date: {hashes}; committed: {committed}",
    )


def _l1(at: _Situation) -> Condition:
    numbers = tuple(int(n) for n in re.findall(r"\d+", SOLVER_VERSION))
    recent = numbers >= FIRST_SOLVER and SOLVER_VERSION not in SUPERSEDED_SOLVER_VERSIONS
    version = at.record.get("SOLVER_VERSION")
    source = recorded(at.text, "Solver source sha256")
    return Condition(
        "L1",
        recent and version == SOLVER_VERSION and source == solver_source_sha256(),
        f"the tree has solver v{SOLVER_VERSION} and v0.4.0 or later is needed; the launch record "
        f"names v{version or '(blank)'} with source {source or '(blank)'}",
    )


def _measured_on_this_solver(at: _Situation) -> bool:
    return (
        at.evidence.get("solver_version") == SOLVER_VERSION
        and at.evidence.get("solver_source_sha256") == solver_source_sha256()
    )


NOT_EXCUSABLE = ("creep_cells_in_six_hours",)
"""A layer that creeps for six hours makes the horizon wrong. No measured effect excuses that."""


SOLVER_TESTS = (
    "tests/unit/models/test_runout_solver_acceptance.py",
    "tests/unit/models/test_runout_solver_channels.py",
    "tests/unit/models/test_runout_solver_pools.py",
)
"""The solver's verification cases. Each file names those it misses in a literal `UNMET`.

This is the only list of these files. The scripts that measure the effects on arrival and the solver
conditions of the benchmark read it, and a test fails if a file with such a list is not on it."""


def verification_misses(repo: Path) -> list[str] | None:
    """The cases this solver is recorded as missing, or None if the record cannot be relied on.

    The tests make each a strict expected failure, so a case cannot be missed without being here,
    nor stay here once it is met.
    """
    names: list[str] = []
    for relative in SOLVER_TESTS:
        path = repo / relative
        if not is_committed(repo, path):
            return None
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            [literal] = [
                node.value
                for node in tree.body
                if isinstance(node, ast.AnnAssign | ast.Assign)
                and node.value is not None
                and any(
                    isinstance(target, ast.Name) and target.id == "UNMET"
                    for target in (
                        [node.target] if isinstance(node, ast.AnnAssign) else node.targets
                    )
                )
            ]
            unmet = ast.literal_eval(literal)
        except (OSError, SyntaxError, ValueError):
            return None
        if not isinstance(unmet, dict):
            return None
        names += [str(name) for name in unmet]
    return names


@dataclass(frozen=True)
class _Effects:
    """The effects on arrival that have been measured, by case. One that is not here has none."""

    known: dict[str, float]
    usable: bool
    """The report is committed, and is about the solver whose source is in the tree."""


def _arrival_effects(repo: Path, resolution_m: float) -> _Effects:
    path = repo / ARRIVAL_EFFECTS
    report = _json(path).content
    key = f"for_l2_{resolution_m:g}m"
    values = {
        name: _number(_mapping(case).get(key))
        for name, case in _mapping(report.get("cases")).items()
    }
    return _Effects(
        known={name: value for name, value in values.items() if math.isfinite(value)},
        usable=path.exists()
        and is_committed(repo, path)
        and report.get("solver_source_sha256") == solver_source_sha256(),
    )


def _missed_criteria(written: str) -> dict[str, float] | None:
    """`none`, or `name=effect, name=effect`. Anything else is None, and agrees with nothing."""
    if written == "none":
        return {}
    pairs = [item.rpartition("=") for item in written.split(",")]
    try:
        return {name.strip(): float(effect) for name, _, effect in pairs}
    except ValueError:
        return None


def _l2(at: _Situation) -> Condition:
    measured = _mapping(at.evidence.get("solver_verification"))
    effects = _mapping(at.evidence.get("missed_criteria_effect_on_arrival"))
    met = {
        "creep_cells_in_six_hours": _number(measured.get("creep_cells_in_six_hours")) < 1.0,
        "mass_error": abs(_number(measured.get("mass_error"))) <= 1e-9,
        "dry_bank_channel_speed_ratio": _number(measured.get("dry_bank_channel_speed_ratio"))
        >= 0.95,
        "diagonal_channel_loss": math.isfinite(_number(measured.get("diagonal_channel_loss"))),
    }
    missed = [name for name, ok in met.items() if not ok]
    cases = verification_misses(at.repo)
    unexplained = [
        name
        for name in missed
        if name in NOT_EXCUSABLE
        or not math.isfinite(_number(measured.get(name)))
        or not math.isfinite(_number(effects.get(name)))
    ]
    report = _arrival_effects(at.repo, LIBRARY_RESOLUTION_M)
    without = [n for n in cases or [] if n not in report.known]
    # a case whose effect nobody could measure stays refused, whatever the evidence says of it
    not_taken = [
        n
        for n in cases or []
        if n in report.known
        and not math.isclose(_number(effects.get(n)), report.known[n], rel_tol=1e-9)
    ]
    settled = not cases or (report.usable and not without and not not_taken)
    if cases is None:
        said = "the committed list of verification cases missed cannot be read"
    elif not cases:
        said = "no verification case is missed"
    else:
        said = (
            f"of {len(cases)} verification cases missed, {len(cases) - len(without)} have a "
            f"measured effect on arrival at {LIBRARY_RESOLUTION_M:g} m cells in {ARRIVAL_EFFECTS} "
            f"and {len(without)} have none and stay refused"
            f"{f' (first {without[0]})' if without else ''}; "
            f"{len(cases) - len(without) - len(not_taken)} are in the launch evidence with that "
            f"number; the report is committed and about the solver in the tree: {report.usable}"
        )
    written = recorded(at.text, "v0.4 verification criteria missed")
    noted = written is not None and _missed_criteria(written) == {
        name: _number(effects.get(name)) for name in [*missed, *(cases or [])]
    }
    return Condition(
        "L2",
        _measured_on_this_solver(at)
        and not unexplained
        and cases is not None
        and settled
        and noted,
        f"{sum(met.values())} of {len(met)} criteria met; missed and not excused by a measured "
        f"effect on arrival, or not measured: {unexplained or 'none'}; {said}; "
        f"the same in the launch record: {noted}",
    )


def _pilot(at: _Situation) -> dict[int, dict[str, Any]]:
    rows = _rows(at.evidence.get("pilot"))
    return {r["index"]: r for r in rows if r.get("index") in PILOT_MEMBERS}


def _l3(at: _Situation) -> Condition:
    pilot = _pilot(at)
    known = [i for i, r in pilot.items() if math.isfinite(_number(r.get("release_entry_m")))]
    return Condition(
        "L3",
        _measured_on_this_solver(at) and len(known) == len(PILOT_MEMBERS),
        f"{len(known)} of {len(PILOT_MEMBERS)} pilot members record where the release enters the "
        "channel",
    )


def _l4(at: _Situation) -> Condition:
    rows = _rows(at.evidence.get("kernel_against_solver"))
    good = {
        r["index"]
        for r in rows
        if isinstance(r.get("index"), int)
        and abs(_number(r.get("reach_difference_m"))) <= LIBRARY_RESOLUTION_M
        and abs(_number(r.get("arrival_relative_difference"))) <= 0.01
    }
    return Condition(
        "L4",
        _measured_on_this_solver(at) and len(good) >= 8 and len(good) == len(rows),
        f"the compiled kernel agrees with the solver on {len(good)} of {len(rows)} members; at "
        "least 8 are needed, and all of those compared",
    )


def projection(pilot: Iterable[dict[str, Any]]) -> tuple[float, float]:
    """`(core-hours, bytes)` of the whole design, from the pilot members.

    The mean of each regime is weighted by how many members of the design are in it. If the pilot
    has none of one regime, its dearest member stands in.
    """
    rows = list(pilot)
    core = {r["index"]: _number(r.get("core_s")) for r in rows}
    size = {r["index"]: _number(r.get("size_bytes")) for r in rows}
    if not rows:
        return math.nan, math.nan
    regime = {i: regime_of(member_values(block(MAIN_BLOCK).seed, i)["mu"]) for i in core}

    def cost(values: dict[int, float], name: str) -> float:
        inside = [v for i, v in values.items() if regime[i] == name]
        return float(np.mean(inside)) if inside else max(values.values())

    hours = total = 0.0
    for which in BLOCKS:
        if which.only_after_failure:
            continue
        settings = member(which, block_indices(which)[0])[2]
        fine = settings.resolution_m < LIBRARY_RESOLUTION_M
        slower = GRID30_COST if fine else 0.45 / settings.cfl
        for index in block_indices(which):
            name = regime_of(member_values(which.seed, index)["mu"])
            hours += slower * cost(core, name) / 3600.0
            total += (GRID30_BYTES if fine else 1.0) * cost(size, name)
    return hours, total


TIMING = re.compile(r"(\d+(?:\.\d+)?) core-hours, (\d+) bytes")


def _l5(at: _Situation) -> Condition:
    pilot = _pilot(at)
    hours, size = projection(pilot.values())
    written = TIMING.fullmatch(recorded(at.text, "Timing pilot") or "")
    noted = written is not None and all(
        math.isclose(float(a), b, rel_tol=0.01)
        for a, b in zip(written.groups(), (hours, size), strict=True)
    )
    timed = [
        i
        for i, r in pilot.items()
        if all(math.isfinite(_number(r.get(k))) for k in ("core_s", "size_bytes"))
    ]
    return Condition(
        "L5",
        _measured_on_this_solver(at)
        and len(timed) == len(PILOT_MEMBERS)
        and hours <= MAX_CORE_HOURS
        and size <= MAX_BYTES
        and noted,
        f"{len(timed)} of {len(PILOT_MEMBERS)} pilot members timed; they project {hours:.1f} "
        f"core-hours (at most {MAX_CORE_HOURS:g}) and {size / 1024**2:.0f} MB (at most "
        f"{MAX_BYTES / 1024**2:.0f}); the same in the launch record: {noted}",
    )


def _l6(at: _Situation) -> Condition:
    file = _json(at.repo / EVENT_RECORD)
    record = file.content
    prior = {p.name: p for p in PRIORS}
    problems = [file.fault] if file.fault else []
    volume = _mapping(_mapping(record.get("field_notes")).get("source_volume_m3"))
    estimates = _rows(volume.get("public_estimates"))
    if not estimates:
        problems.append("it lists no attributed volume estimates")
    span = prior["release_volume_m3"]
    if estimates and min(_number(e.get("low")) for e in estimates) != span.low:
        problems.append(f"no estimate starts at the lower bound {span.low:.3g} m3")
    for e in estimates:
        low, high = _number(e.get("low")), _number(e.get("high"))
        inside = span.contains(low) and span.contains(high)
        if not inside and (e.get("source_ref"), e.get("low")) not in LEFT_OUT_VOLUMES:
            problems.append(
                f"{e.get('source_ref')} gives {low:.4g} to {high:.4g} m3, "
                "outside the range and not named as left out"
            )
    rock, ice = _mapping(record.get("rock_fraction")), prior["ice_fraction"]
    if not (
        math.isclose(1.0 - _number(rock.get("high")), ice.low, abs_tol=1e-9)
        and math.isclose(1.0 - _number(rock.get("low")), ice.high, abs_tol=1e-9)
    ):
        problems.append(f"its rock fraction does not give ice {ice.low} to {ice.high}")
    return Condition(
        "L6", not problems, f"{EVENT_RECORD}: {'; '.join(problems) or 'every bound confirmed'}"
    )


def _l7(at: _Situation) -> Condition:
    silent = [p.name for p in PRIORS if not p.source or not p.source_note]
    unsourced = [p.name for p in PRIORS if UNSOURCED in p.source]
    return Condition(
        "L7",
        not silent,
        f"recorded in the design as unsourced, with a note: {unsourced}; without either: "
        f"{silent or 'none'}",
    )


def _never_committed(repo: Path) -> list[str] | None:
    """Files under `src` that no commit holds, or None where git cannot say.

    `git diff` is silent about them. An ignored file counts if Python could import it: a stale
    module or a compiled kernel takes part in a run whatever `.gitignore` says about it. Bytecode in
    `__pycache__` does not count, because it is only ever used for a source file that is there.
    """
    listing = ("ls-files", "-z", "--others", "--exclude-standard")
    seen = git(repo, *listing, "--", "src")
    ignored = git(repo, *listing, "--ignored", "--", "src")
    if seen is None or ignored is None:
        return None
    importable = tuple(importlib.machinery.all_suffixes())
    hidden = [f for f in ignored.split("\0") if f.endswith(importable) and "__pycache__/" not in f]
    return sorted({f for f in seen.split("\0") if f} | set(hidden))


def _l8(at: _Situation) -> Condition:
    named = recorded(at.text, "Forecast statistics and gates")
    commit = at.record.get("Launch commit", "")
    known = bool(re.fullmatch(r"[0-9a-f]{7,40}", commit))
    merged = known and git(at.repo, "merge-base", "--is-ancestor", commit, "HEAD") is not None
    same = known and git(at.repo, "diff", "--quiet", commit, "--", "src") is not None
    loose = _never_committed(at.repo)
    if loose is None:
        stray = "cannot be listed"
    else:
        stray = ", ".join(loose[:4]) + (f" and {len(loose) - 4} more" if len(loose) > 4 else "")
    return Condition(
        "L8",
        named == statistics_source_sha256() and merged and same and loose == [],
        f"statistics and gates in the tree: {statistics_source_sha256()}; launch record: "
        f"{named or '(blank)'}; launch commit {commit or '(blank)'} is in the history: "
        f"{merged}, and src is unchanged since: {same}; files under src that git does not hold: "
        f"{stray or 'none'}",
    )


def _l9(at: _Situation) -> Condition:
    decisions = at.decisions
    volume = next(p for p in PRIORS if p.name == "release_volume_m3")
    problems = [at.decisions_fault] if at.decisions_fault else []
    if not str(decisions.get("decided_by") or "").strip():
        problems.append("nobody is named as having decided")
    if not decisions.get("decided_on"):
        problems.append("no date")
    if not isinstance(decisions.get("contract_change_accepted"), bool):
        problems.append("question 1, the contract change, is open")
    if not isinstance(decisions.get("iou_and_mae_stay_promotion_criteria"), bool):
        problems.append("question 2, G-iou and G-mae, is open")
    chosen = decisions.get("release_volume_m3")
    if chosen != [volume.low, volume.high]:
        problems.append(
            f"question 3, the volume range: decided {chosen}, the design has "
            f"{volume.low:.3g} to {volume.high:.3g} m3"
        )
    bed = _mapping(decisions.get("bed"))
    allowed = bed.get("may_carry_the_ensemble") if bed.get("sha256") == BED_SHA256 else None
    if allowed is False:
        problems.append(f"question 4: the owner does not let bed {BED_SHA256[:12]} carry it")
    elif allowed is not True:
        problems.append(
            f"question 4, whether bed {BED_SHA256[:12]} may carry the ensemble with the rules of "
            "its own design that it misses, is open; amendment 12 says what L11 does not see"
        )
    return Condition("L9", not problems, "; ".join(problems) or "all four answered")


def _l10(at: _Situation) -> Condition:
    free = shutil.disk_usage(at.repo).free
    return Condition("L10", free >= MIN_FREE_BYTES, f"{free / 1024**3:.1f} GB free, 2 needed")


def _beds(repo: Path) -> list[BedMeasurement]:
    """The beds of the design as the tree builds them: 60 m, then 30 m."""
    found = []
    for resolution in (LIBRARY_RESOLUTION_M, 30.0):
        bed = tree_bed(repo, resolution)
        measured = measure(bed, mapped_corridor(repo, bed))
        found.append(replace(measured, problems=(*map_problems(repo, bed), *measured.problems)))
    first = tree_bed(repo, LIBRARY_RESOLUTION_M)
    if first.side_outlet_mask is not None:
        # The second bed has the same openings in other ground, so it may shut other corner links.
        second = [f"the second bed: {p}" for p in opening_problems(alternative(first))]
        found[0] = replace(found[0], problems=(*found[0].problems, *second))
    return found


def _bed_found(resolution_m: float, bed: BedMeasurement) -> str:
    if bed.problems:
        return f"{resolution_m:g} m: refused and not measured: {'; '.join(bed.problems)}"
    openings = ""
    if bed.side_outlet_cells or bed.added_cells:
        openings = (
            f", {bed.side_outlet_cells} side outlets that shut {bed.links_shut} corner links, "
            f"{bed.added_cells} cells of added ground"
        )
    if bed.river_cut_max_m > 0.0:
        openings += (
            f", and the river was cut by up to {bed.river_cut_max_m:.1f} m, where fill above the "
            "cut is not counted"
        )
    return (
        f"{resolution_m:g} m: {bed.edge_fill_volume_m3:.3g} m3 of fill in basins at the corridor's "
        f"edge, {bed.river_fill_max_m:.1f} m deepest in the river{openings}"
    )


def _l11(at: _Situation) -> Condition:
    try:
        beds = _beds(at.repo)
    except (OSError, ValueError, RuntimeError) as exc:
        return Condition("L11", False, f"the bed cannot be measured: {type(exc).__name__}: {exc}")
    named = recorded(at.text, "Corridor elevation model sha256")
    same = beds[0].fingerprint == BED_SHA256 == named
    unnamed = plan_problems(at.text)
    found = "; ".join(map(_bed_found, (LIBRARY_RESOLUTION_M, 30.0), beds))
    return Condition(
        "L11",
        same and not unnamed and all(bed.acceptable for bed in beds),
        f"{found}; at most {EDGE_FILL_MAX_M3:.3g} m3 and {RIVER_FILL_MAX_M:g} m; the 60 m bed, the "
        f"code and the launch record name the same one: {same}"
        + "".join(f"; {problem}" for problem in unnamed),
    )


CONDITIONS: tuple[Callable[[_Situation], Condition], ...] = (
    _preregistration,
    _l1,
    _l2,
    _l3,
    _l4,
    _l5,
    _l6,
    _l7,
    _l8,
    _l9,
    _l10,
    _l11,
)

NEEDS_PILOT = ("L3", "L5")
"""What a pilot measures cannot be asked of the pilot itself."""
NEEDS_EVIDENCE = ("L2", "L3", "L4", "L5")


def check_conditions(repo: Path) -> list[Condition]:
    """Every launch condition, whether or not an earlier one already failed."""
    directory = repo / DESIGN_V2_DIR
    path = directory / PREREGISTRATION_FILENAME
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    evidence, decisions = (
        _json(directory / EVIDENCE_FILENAME),
        _json(directory / DECISIONS_FILENAME),
    )
    at = _Situation(
        repo=repo,
        directory=directory,
        text=text,
        record=launch_record(text),
        evidence=evidence.content,
        decisions=decisions.content,
        decisions_fault=decisions.fault,
    )
    found = [condition(at) for condition in CONDITIONS]
    if not evidence.fault:
        return found
    return [
        replace(c, found=f"{evidence.fault}; {c.found}") if c.name in NEEDS_EVIDENCE else c
        for c in found
    ]


def _library_is_committed(repo: Path) -> Condition:
    """The verification block is run only against a library that can no longer change."""
    directory = repo / DESIGN_V2_DIR
    manifest_path = directory / LIBRARY_MANIFEST
    name = "library committed"
    named, found, committed = None, None, False
    try:
        named = _recorded_library(repo)
        if manifest_path.exists():
            text = manifest_path.read_text(encoding="utf-8")
            table = directory / LibraryManifest.model_validate_json(text).blocks[MAIN_BLOCK].file
            found = hashlib.sha256(table.read_bytes()).hexdigest()
            committed = is_committed(repo, table) and is_committed(repo, manifest_path)
    except (OSError, ValueError, KeyError) as exc:
        return Condition(name, False, f"the library cannot be read: {_brief(exc)}")
    return Condition(
        name,
        found is not None and found == named and committed,
        f"library table {found or 'missing'}; launch record {named or '(blank)'}; committed: "
        f"{committed}",
    )


Judge = Callable[[Path], list[str]]
"""Names the gates that the first verification block fails: `first_verification_failures` of
`serac.validation.runout_v2`. The caller passes it in, because no model may import a gate."""


def _first_test_failed(repo: Path, judge: Judge | None) -> Condition:
    """The second verification block exists for one case only: the first one showed a failure."""
    name = "first test failed"
    if judge is None:
        return Condition(name, False, "nothing was given to judge the first block with")
    directory = repo / DESIGN_V2_DIR
    table = directory / f"{VERIFICATION_BLOCK}.parquet"
    committed = table.exists() and is_committed(repo, table)
    try:
        failures = judge(directory) if committed else []
    except (OSError, ValueError, KeyError) as exc:
        return Condition(name, False, f"the first block cannot be judged: {_brief(exc)}")
    return Condition(
        name,
        bool(failures),
        f"first verification block committed: {committed}; failed in it: "
        f"{', '.join(failures) or 'nothing'}",
    )


def require_launch(
    repo: Path, block_name: str, *, pilot: bool = False, judge: Judge | None = None
) -> None:
    """Raise `LaunchRefusedError`, naming every condition that does not hold."""
    conditions = check_conditions(repo)
    if pilot:
        if block_name != MAIN_BLOCK:
            raise LaunchRefusedError(f"the pilot is members of {MAIN_BLOCK!r}, not {block_name!r}")
        conditions = [c for c in conditions if c.name not in NEEDS_PILOT]
    if block_name in (VERIFICATION_BLOCK, SECOND_BLOCK):
        conditions.append(_library_is_committed(repo))
    if block_name == SECOND_BLOCK:
        conditions.append(_first_test_failed(repo, judge))
    failed = [c for c in conditions if not c.holds]
    if failed:
        lines = "\n".join(f"  {c.name}: {c.found}" for c in failed)
        raise LaunchRefusedError(
            f"no member is run: {len(failed)} of {len(conditions)} pre-registered conditions do "
            f"not hold\n{lines}"
        )


# -- running ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Progress:
    """Where a block stands."""

    block: str
    done: int
    total: int
    core_hours: float
    size_bytes: int


def _store(repo: Path, which: Block) -> Any:
    resolution = member(which, block_indices(which)[0])[2].resolution_m
    return _store_at(repo, resolution, which.other_bed)


@functools.lru_cache(maxsize=3)
def _store_at(repo: Path, resolution: float, other_bed: bool) -> Any:
    from serac.models.runout.corridor import load_frame, transect_chainages
    from serac.models.runout.library import TransectRef
    from serac.models.runout.member_run import MemberStore
    from serac.models.runout.terrain import DEFAULT_AOI

    # The scripts that time members or compare the two steps come here without `require_launch`.
    require_accepted_bed(repo)
    terrain = tree_bed(repo, resolution)
    if other_bed:
        terrain = alternative(terrain)
    aoi = repo / "data" / "aoi" / DEFAULT_AOI
    placed = transect_chainages(aoi, load_frame(aoi, terrain.grid.epsg))
    transects = [
        TransectRef(transect_id=t.transect_id, chainage_m=t.frame_chainage_m)
        for t in sorted(placed, key=lambda t: t.frame_chainage_m)
    ]
    return MemberStore(repo, terrain, transects, aoi_id=DEFAULT_AOI)


def _finished(store: Any, which: Block, indices: Iterable[int]) -> MemberTable | None:
    """The members as one table, or None while one of them is missing."""
    from serac.models.runout.member_outcome import stack

    rows = []
    for index in indices:
        stored = store.load(which, index)
        if stored is None:
            return None
        rows.append(stored.row)
    return stack(rows)


def library_block(store: Any) -> tuple[int, MemberTable | None]:
    """`(how many members the library needs, its table once they are finished)`.

    The rule of amendment 2, so that nobody chooses: a step more while a transect has too few
    arrivals, up to the maximum.
    """
    which = block(MAIN_BLOCK)
    size = which.size
    while True:
        table = _finished(store, which, range(size))
        if table is None:
            return size, None
        if not thin_transects(table) or size >= which.size + EXTENSION_MAX:
            return size, table
        size += EXTENSION_STEP


def _recorded_library(repo: Path) -> str | None:
    text = (repo / DESIGN_V2_DIR / PREREGISTRATION_FILENAME).read_text(encoding="utf-8")
    return recorded(text, "Library outcome table")


def launch(
    repo: Path,
    block_name: str,
    *,
    limit: int | None = None,
    pilot: bool = False,
    judge: Judge | None = None,
) -> Progress:
    """Run up to `limit` unfinished members of a block, one after another.

    Refuses unless every condition holds. Stops at 40 core-hours over all blocks together.
    """
    require_launch(repo, block_name, pilot=pilot, judge=judge)
    which = block(block_name)
    store = _store(repo, which)
    wanted = list(PILOT_MEMBERS) if pilot else block_indices(which)
    if which.name == MAIN_BLOCK and not pilot:
        if _recorded_library(repo) is not None:
            raise LaunchRefusedError("the launch record names the library's hash, so it is closed")
        wanted = list(range(library_block(store)[0]))
    return _run(store, which, wanted, limit=limit)


def _core_s(path: Path) -> float:
    """The core seconds a finished member took. The budget cannot be kept without them."""
    file = _json(path)
    spent = _number(file.content.get("core_s"))
    if DIGEST in file.content and file.content[DIGEST] != record_digest(file.content):
        raise LaunchRefusedError(f"{path} was changed since it was stored")
    if not (math.isfinite(spent) and spent > 0.0):
        raise LaunchRefusedError(f"{path} does not say how long its member took: {file.fault}")
    return spent


def _refuse_members_of_another_bed(store: Any, which: Block) -> None:
    """Raise if members of this block were run on another ground or by other code.

    `MemberStore` would delete them one by one and run them again. Members of another bed mean that
    outcomes existed before the plan named this one, and that is for a person to look at.
    """
    strange, other_code = list[str](), list[str]()
    for path in sorted((store.root / which.name).glob("*/run.json")):
        file = _json(path)
        if file.fault:
            raise LaunchRefusedError(f"{path} cannot be read, so nothing is run: {file.fault}")
        if file.content.get("terrain_hash") != store.terrain_hash:
            strange.append(path.parent.name)
        elif (
            file.content.get("recording") != store.recording
            or _mapping(file.content.get("solver")).get("source") != store.source
        ):
            other_code.append(path.parent.name)
    if other_code:
        raise LaunchRefusedError(
            f"{len(other_code)} stored members of {which.name!r} were run by other code than the "
            f"tree holds (first {other_code[0]}). They are not deleted and not mixed in"
        )
    if strange:
        raise LaunchRefusedError(
            f"{len(strange)} stored members of {which.name!r} were run on another bed than "
            f"{store.terrain_hash[:12]} (first {strange[0]}). They are not deleted and not mixed in"
        )


@contextmanager
def _only_launcher(root: Path) -> Iterator[None]:
    """Hold the lock of the members' folder, or raise. The system frees it if the process dies.

    Two launchers would take the same unfinished member, and the second deletes the folder that the
    first is about to write into. The budget is one for all blocks, so the lock is too.
    """
    try:
        root.mkdir(parents=True, exist_ok=True)
        lock = os.open(root, os.O_RDONLY)  # the folder itself: there is no lock file to delete
    except OSError as exc:
        raise LaunchRefusedError(f"{root} may not be written to: {exc}") from exc
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise LaunchRefusedError(
                f"another launcher is at work in {root}. Members run one after another"
            ) from exc
        yield
    finally:
        os.close(lock)


def _refuse_what_cannot_be_kept(store: Any, which: Block) -> None:
    """Raise before a member is run if its files, or their ledger rows, could not be written."""
    folder, ledger = store.root / which.name, getattr(store, "ledger", None)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
        if ledger is not None:
            with ledger.path.open("a"):
                pass
    except OSError as exc:
        shut = folder if ledger is None or exc.filename != str(ledger.path) else ledger.path
        raise LaunchRefusedError(
            f"a member could not be stored: {shut} may not be written to ({exc.strerror})"
        ) from exc
    free = shutil.disk_usage(store.root).free
    if free < MIN_FREE_BYTES:
        raise LaunchRefusedError(
            f"{free / 1024**3:.1f} GB are free on the disk and {MIN_FREE_BYTES / 1024**3:g} are "
            "needed. Finished members are kept: start again when there is room"
        )


def _run(store: Any, which: Block, wanted: list[int], *, limit: int | None = None) -> Progress:
    with _only_launcher(store.root):
        return _run_alone(store, which, wanted, limit)


def _run_alone(store: Any, which: Block, wanted: list[int], limit: int | None) -> Progress:
    _refuse_members_of_another_bed(store, which)
    spent = math.fsum(_core_s(path) for path in store.root.glob("*/*/run.json"))
    done = started = size = 0
    for index in wanted:
        stored = store.load(which, index)
        if stored is None:
            if limit is not None and started >= limit:
                continue
            if spent >= MAX_CORE_HOURS * 3600.0:
                raise LaunchRefusedError(
                    f"{spent / 3600.0:.1f} core-hours spent and the budget is {MAX_CORE_HOURS:g}; "
                    "the rest goes to a job manifest (section 5.5)"
                )
            _refuse_what_cannot_be_kept(store, which)
            stored = store.run(which, index)
            started += 1
            spent += stored.core_s
        done += 1
        size += stored.size_bytes
    return Progress(which.name, done, len(wanted), spent / 3600.0, size)


def record_pilot(repo: Path) -> tuple[float, float]:
    """Write what the finished pilot measured into the evidence, and return what it projects.

    Runs nothing and touches no other value of the file. L3 and L5 read these rows.
    """
    which = block(MAIN_BLOCK)
    store = _store(repo, which)
    members = {i: store.load(which, i) for i in PILOT_MEMBERS}
    if missing := [i for i, m in members.items() if m is None]:
        raise LaunchRefusedError(f"the pilot is not finished: no member {missing}")
    rows = [
        {
            "index": i,
            "core_s": m.core_s,
            "size_bytes": m.size_bytes,
            "release_entry_m": entry if math.isfinite(entry) else None,
        }
        for i, m in members.items()
        for entry in (float(m.row.release_entry_m[0]),)
    ]
    path = repo / DESIGN_V2_DIR / EVIDENCE_FILENAME
    file = _json(path)
    if file.fault:
        raise LaunchRefusedError(file.fault)
    evidence = (file.content or launch_evidence_template()) | {"pilot": rows}
    unfinished = path.with_name(path.name + ".unfinished")
    unfinished.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    os.replace(unfinished, path)
    return projection(rows)


def assemble(repo: Path, directory: Path | None = None) -> Path:
    """Write the library from every block that is complete, under the conditions of the launch.

    The library table is a function of the library block alone, so its sha256 does not move when
    the paired blocks are added later. The calibration report is written once the verification
    block is there.
    """
    from serac.models.runout.ensemble_forecast import EnsembleForecaster

    require_launch(repo, MAIN_BLOCK)
    directory = directory or repo / DESIGN_V2_DIR
    main_store = _store(repo, block(MAIN_BLOCK))
    size, members = library_block(main_store)
    if members is None:
        raise LaunchRefusedError(
            f"the library block of {size} members is not complete, so there is no library"
        )
    tables = {MAIN_BLOCK: members}
    before = _mapping(_json(directory / LIBRARY_MANIFEST).content.get("blocks"))
    for which in BLOCKS:
        if which.name == MAIN_BLOCK:
            continue
        store, wanted = _store(repo, which), block_indices(which)
        held = sum(store.load(which, index) is not None for index in wanted)
        if 0 < held < len(wanted):
            raise LaunchRefusedError(
                f"the block {which.name!r} lacks {len(wanted) - held} of {len(wanted)} "
                "members. Finish it first: without it the library would say nothing of it"
            )
        if held:
            table = _finished(store, which, wanted)
            assert table is not None
            tables[which.name] = table
        elif which.name in before:
            raise LaunchRefusedError(
                f"the block {which.name!r} is in the library in {directory}, and its members are "
                "gone. It is not taken out of the library"
            )
    chainage = np.asarray(main_store.terrain.chainage_m)[main_store.terrain.river_mask]
    length = float(chainage.max())
    n_bins = tables[MAIN_BLOCK].max_depth_bins_m.shape[1]
    paired = {
        name: paired_sensitivity(members, tables[name], main_store.ids) if name in tables else {}
        for name in ("grid30", "bed_alt")
    }
    library = Library(
        manifest=LibraryManifest.model_validate(
            {
                "provenance": main_store.provenance,
                "solver_version": SOLVER_VERSION,
                "solver_source_sha256": solver_source_sha256(),
                "bed_sha256": main_store.terrain_hash,
                "side_outlet_cells": main_store.openings["side_outlet_cells"],
                "added_cells": main_store.openings["added_cells"],
                "design_hash": design_hash(MAIN_BLOCK),
                "aoi_id": main_store.aoi_id,
                "resolution_m": LIBRARY_RESOLUTION_M,
                "horizon_s": HORIZON_S,
                "velocity_cap_m_s": member(block(MAIN_BLOCK), 0)[2].max_velocity_m_s,
                "corridor_length_m": length,
                "transects": [t.model_dump() for t in main_store.transects],
                "bin_chainage_m": ((np.arange(n_bins) + 0.5) * length / n_bins).tolist(),
                "grid": {k: v.model_dump() for k, v in paired["grid30"].items()},
                "bed": {k: v.model_dump() for k, v in paired["bed_alt"].items()},
            }
        ),
        members=members,
    )
    closed = _recorded_library(repo)
    if closed is not None and closed != library.table_sha256():
        raise LaunchRefusedError(
            f"the members on disk give library table {library.table_sha256()}, and the launch "
            f"record names {closed}"
        )
    directory.mkdir(parents=True, exist_ok=True)
    library.save(directory, {k: v for k, v in tables.items() if k != MAIN_BLOCK})
    report = write_calibration(directory) if VERIFICATION_BLOCK in tables else None
    # From the library in memory, so that reading it back is still what the gate tests. A library
    # that failed twice is written down too, and its reference says that it is not to be used.
    write_reference(EnsembleForecaster(library, report=report, allow_superseded=True), directory)
    return directory / LIBRARY_MANIFEST
