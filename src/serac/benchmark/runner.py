"""The ordered, gated run of section 14.

Nothing starts until the solver is admitted (section 12), the working state matches a freeze
record (step 5), and the packs are the frozen ones. Forecast members of every event are written
and their hashes ledgered before anything reads an observation. This module does not import
`load_observations`, and the freeze check compares only the inputs, so a run cannot see what it
will be scored against even by accident. Before a freeze, `not_ready` asks other modules for the
names and hashes of the scoring files, and in words whether Langtang's pack fits its event record.
"""

from __future__ import annotations

import hashlib
import subprocess
import zipfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError

import serac
from serac import __version__
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger, sha256_of_file
from serac.benchmark.cost import SCENARIOS, CostError, cost_path, load_cost, project_design
from serac.benchmark.inference import Box, Members, design_members
from serac.benchmark.packs import (
    PACKS_DIR,
    EventInputs,
    load_inputs,
    scoring_files,
)
from serac.benchmark.protocol import (
    BLOCKS_EVERYTHING,
    GATES_PATH,
    PROTOCOL_SHA256,
    TARGET_EVENT,
    GateReport,
    SolverNotAdmittedError,
    load_gates,
    load_protocol,
    require_admitted,
    unwritten_analyses,
)
from serac.benchmark.simulate import Simulator, build_site, saved_parameters, simulate, summary
from serac.benchmark.target import pack_against_record
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.errors import SeracError
from serac.models.runout.observed import record_path
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

FREEZE_PATH = Path("reports/runout_benchmark/FREEZE.json")
LOCK_PATH = Path("uv.lock")
MEMBERS_DIR = Path("data/interim/runout_benchmark")
SHAKEDOWN_EVENT = "aru-co-2016-09"
TARGET_SITE = "LAN"
"""How the gates of section 12 name the target."""

PACKAGE = Path(serac.__file__).parent
"""The code that will actually run, whatever tree `root` is."""
SOLVER_CODE = (
    "models/runout/solver.py",
    "models/runout/solver_kernel.py",
    "models/runout/params.py",
)
"""What the gates of section 12 were measured on."""
HARNESS_CODE = (
    "benchmark",
    "models/runout",
    "adapters/eo/cog_window.py",
    "cli_benchmark.py",
    "domain/common.py",
    "domain/events.py",
)
"""Files and folders that decide what a member, a score or a verdict comes out as."""


def solver_code_sha256() -> str:
    """One hash over the solver code that is running, whatever the version string says."""
    found = hashlib.sha256()
    for part in SOLVER_CODE:
        found.update(part.encode() + b"\0" + (PACKAGE / part).read_bytes() + b"\0")
    return found.hexdigest()


class FreezeError(SeracError):
    """The tree is not the one that was frozen."""


def _git(root: Path, *args: str) -> str | None:
    """What git prints, or None if it fails, for example because a commit is unknown."""
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    except OSError as exc:
        raise FreezeError(f"git is needed to check the frozen code: {exc}") from exc
    return done.stdout if done.returncode == 0 else None


def code_changes(root: Path, commit: str, code: tuple[str, ...], what: str) -> list[str]:
    """How the code that is running differs from that of a commit. Empty means it does not."""
    listed = _git(root, "ls-tree", "-r", commit, "--", *(f"src/serac/{part}" for part in code))
    if listed is None:
        return [f"{what} names commit {commit[:12]}, which is not in this repository"]
    then = {}
    for line in listed.splitlines():
        entry, name = line.split("\t")
        if name.endswith(".py"):
            then[name.removeprefix("src/serac/")] = entry.split()[2]
    now = {}
    for part in code:
        place = PACKAGE / part
        for file in place.rglob("*.py") if place.is_dir() else [place]:
            if file.is_file():
                data = file.read_bytes()
                blob = b"blob %d\0" % len(data) + data
                now[file.relative_to(PACKAGE).as_posix()] = hashlib.sha1(
                    blob, usedforsecurity=False
                ).hexdigest()
    changed = sorted(name for name in then.keys() | now.keys() if then.get(name) != now.get(name))
    if not changed:
        return []
    return [f"the running code is not that of {what} ({commit[:12]}): {', '.join(changed)}"]


class FreezeRecord(BaseModel):
    """Step 5: what was fixed before the first benchmark member ran."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    frozen_at: datetime
    protocol_sha256: str
    solver_version: str
    solver_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    harness_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    gates_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    lock_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    """Of `uv.lock`, which names the version of every package a run uses. What is really installed
    is not looked at."""
    inputs_sha256: dict[str, str]
    observations_sha256: dict[str, str]


def not_ready(root: Path, packs_dir: Path = PACKS_DIR) -> tuple[list[str], list[str]]:
    """What stops a freeze, solver gates and code apart, and what it would go ahead without.

    The protocol lets two events be missing, and nothing else. The twin at Flat Creek may be
    dropped, because no rule depends on it (section 4). Langtang without a pack makes rule R8 "not
    evaluated" (A39, A41). A site whose primary endpoint a gate blocks is a miss. All of these are
    lost for good once frozen, so they are said out loud. A Langtang pack that is there but wrong is
    a mistake that can still be mended, and it stops the freeze.
    """
    protocol = load_protocol(root)
    gates = _gates_or_none(root)
    stops = [
        f"the protocol registers {name}, which the harness does not compute"
        for name in unwritten_analyses(protocol)
    ]
    over, goes_without = _cost_of_the_design(root, protocol)
    stops += over
    absent = []
    for site, spec in protocol["sites"].items():
        for place, event_id in enumerate(spec["events"]):
            lacks = _pack_lacks(root, packs_dir, event_id)
            if lacks:
                line = f"{event_id}: the pack is incomplete ({'; '.join(lacks)})"
                (stops if place == 0 else goes_without).append(line)
        blocked = _own_gates(blocking_primary(gates, site, spec["primary_endpoint"]))
        if blocked:
            absent.append(f"{site} is stopped by gate {' and '.join(blocked)}")
            goes_without.append(
                f"{spec['events'][0]}: gate {' and '.join(blocked)} is not met and stops its "
                "primary endpoint, so it counts as a miss"
            )
    wrong, lacks = target_state(root, packs_dir, protocol, gates)
    stops += [f"{TARGET_EVENT}: {line}" for line in wrong]
    if absent:
        lacks.append("the population has to come from all six sites, and " + ", ".join(absent))
    if lacks:
        goes_without.append(
            f"{TARGET_EVENT}: {'; '.join(lacks)}. Rule R8 or the friction conditioned on Langtang, "
            "or both, will be reported as not evaluated, for good"
        )
    return stops, goes_without


def _cost_of_the_design(root: Path, protocol: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """What the cost record says against a freeze, and what it leaves open.

    The totals are added up again from the cost of a member and compared with the protocol's own
    budget, so a record of another design, or with another budget in it, does not count.
    """
    try:
        cost = load_cost(root, SOLVER_VERSION)
        design = project_design(protocol, cost.costs())
    except CostError as exc:
        return [str(exc)], []
    stops = []
    path = cost_path(SOLVER_VERSION)
    if cost.solver_version != SOLVER_VERSION or cost.solver_code_sha256 != solver_code_sha256():
        stops.append(f"{path} was measured with other solver code")
    if cost.projection != design:
        stops.append(
            f"the totals in {path} are not those of the registered design; run "
            "`python scripts/runout_benchmark_cost.py report` again"
        )
    over = {name: design["registered_design"][name]["over_budget"]["central"] for name in SCENARIOS}
    if over["section_13_table"]:
        stops.append(
            "the measured cost is over the budget. Section 13 then gives every event fewer "
            "members, and the protocol still has the larger design"
        )
    for scenario in SCENARIOS[1:]:
        if not stops and over[scenario]:
            return stops, [
                f"a decision on the top-ups: {scenario.replace('_', ' ')}, the measured cost "
                "is over the budget, and section 13 does not say whether top-ups count"
            ]
    return stops, []


def _own_gates(gates: list[str]) -> list[str]:
    """Without those that stop every event, which `require_admitted` refuses by themselves."""
    return [gate for gate in gates if gate not in BLOCKS_EVERYTHING]


def blocking_primary(gates: GateReport | None, site: str, endpoint: str) -> list[str]:
    """The gates that stop a site's primary endpoint, and with it every run of the event."""
    family = endpoint.split("_")[0]
    family = {"deposit": "area", "fan": "area"}.get(family, family)
    return [] if gates is None else gates.blocked(site, family, endpoint)


def target_state(
    root: Path, packs_dir: Path, protocol: Mapping[str, Any], gates: GateReport | None
) -> tuple[list[str], list[str]]:
    """What is wrong with Langtang's pack, and what else would leave its rule "not evaluated".

    The two are kept apart because a mistake in the pack can be mended before the freeze.
    """
    lacks = _pack_lacks(root, packs_dir, TARGET_EVENT)
    if not (root / packs_dir / TARGET_EVENT / "inputs.json").is_file():
        return [], lacks
    inputs = load_inputs(root / packs_dir, TARGET_EVENT)
    wrong = []
    horizon = protocol["target"]["horizon_s"]
    if inputs.time_limit_s < horizon:
        wrong.append(f"its runs stop at {inputs.time_limit_s:g} s, before the {horizon:g} s of R8")
    unlike, absent = pack_against_record(root, inputs, protocol["target"]["recorded_arrivals"])
    for transect in inputs.transects:
        name = f"arrival_{transect.id}"
        blocked = [] if gates is None else gates.blocked(TARGET_SITE, "arrival", name)
        lacks += [f"gate {gate}: {transect.id}" for gate in _own_gates(blocked)]
    return wrong + unlike, lacks + absent


def _pack_lacks(root: Path, packs_dir: Path, event_id: str) -> list[str]:
    """What an event's pack still needs. Every file it names has to be there and be the hashed one.

    The files it is scored with are included: an outline that is not the pack's stops the scoring,
    and a missing one leaves a score out. They are hashed and not read.
    """
    folder = root / packs_dir / event_id
    if not (folder / "inputs.json").is_file():
        return ["there is no event pack"]
    inputs = load_inputs(root / packs_dir, event_id)
    release = inputs.release
    files = {f.path: f.sha256 for f in (inputs.terrain, inputs.path_terrain, inputs.flow_path)}
    if release.grid is not None:
        files[release.grid.path] = release.grid.sha256
    if release.outline_path is not None and release.outline_sha256 is not None:
        files[release.outline_path] = release.outline_sha256
    lacks = list(inputs.blockers)
    if event_id != TARGET_EVENT:
        if (folder / "observations.json").is_file():
            files |= scoring_files(root / packs_dir, event_id)
        else:
            lacks.append("there are no observations")
    for name, digest in files.items():
        if not (root / name).is_file():
            lacks.append(f"not on this machine: {name}")
        elif sha256_of_file(root / name) != digest:
            lacks.append(f"not the file the pack was built on: {name}")
    return lacks


def freeze(root: Path, *, commit: str, packs_dir: Path = PACKS_DIR) -> FreezeRecord:
    """Hash everything the run depends on. Observation files are hashed, not read.

    Refused while anything of `not_ready` is missing. Refused once any member of this solver version
    exists, the shakedown's apart: a second freeze would let it be scored by code it was not frozen
    with.
    """
    gates = require_admitted(SOLVER_VERSION, _gates_or_none(root))
    load_protocol(root)
    hashes: dict[str, dict[str, str]] = {"inputs": {}, "observations": {}}
    for kind, out in hashes.items():
        for path in sorted((root / packs_dir).glob(f"*/{kind}.json")):
            out[path.parent.name] = sha256_of_file(path)
    # The target has no observation file. What happened there is in its event record (section 15).
    target = record_path(root, TARGET_EVENT)
    if target.is_file():
        hashes["observations"][TARGET_EVENT] = sha256_of_file(target)
    done = [
        path
        for path in (root / MEMBERS_DIR / f"v{SOLVER_VERSION}").glob("*/*/*.npz")
        if not path.parent.name.startswith("shakedown")
    ]
    if done:
        raise FreezeError(
            f"{len(done)} members of solver v{SOLVER_VERSION} are already on disk; "
            "this is a one-shot test and it cannot be frozen again over them"
        )
    stops, _ = not_ready(root, packs_dir)
    if stops:
        raise FreezeError("cannot freeze:\n" + "\n".join(f"  - {stop}" for stop in stops))
    if not (root / LOCK_PATH).is_file():
        raise FreezeError(f"cannot freeze: there is no {LOCK_PATH} to say which packages are used")
    record = FreezeRecord(
        frozen_at=datetime.now(UTC),
        protocol_sha256=PROTOCOL_SHA256,
        solver_version=gates.solver_version,
        solver_commit=commit,
        harness_commit=commit,
        gates_sha256=sha256_of_file(root / GATES_PATH),
        lock_sha256=sha256_of_file(root / LOCK_PATH),
        inputs_sha256=hashes["inputs"],
        observations_sha256=hashes["observations"],
    )
    problems = _code_problems(root, record, gates)
    if problems:
        raise FreezeError("cannot freeze: " + "; ".join(problems))
    return record


def _code_problems(root: Path, record: FreezeRecord, gates: GateReport) -> list[str]:
    return [
        *code_changes(root, record.harness_commit, HARNESS_CODE, "the frozen harness"),
        *code_changes(root, record.solver_commit, SOLVER_CODE, "the frozen solver"),
        *code_changes(root, gates.solver_commit, SOLVER_CODE, "the gate report's solver"),
    ]


def _gates_or_none(root: Path) -> GateReport | None:
    return load_gates(root) if (root / GATES_PATH).is_file() else None


def check_members(paths: Sequence[Path], members: Members, start: int = 0) -> None:
    """Refuse any file in `paths` that was not run with the parameters of its member.

    A file is found by its number, and the members of a later stage depend on scores, so the same
    number can come to mean another member. The tolerance only allows for rounding.
    """
    for index, path in enumerate(paths, start):
        if not path.is_file():
            continue
        try:
            ran = saved_parameters(path)
        except (OSError, EOFError, KeyError, ValueError, zipfile.BadZipFile, zlib.error) as exc:
            raise FreezeError(f"{path} does not say which parameters it was run with") from exc
        wanted = members.parameters(index)
        if ran.shape != wanted.shape or not np.allclose(ran, wanted, rtol=1e-9, atol=1e-12):
            raise FreezeError(
                f"{path} was run with other parameters than member {index} has now: "
                f"{ran.round(4).tolist()} against {wanted.round(4).tolist()}"
            )


def recorded_hashes(stage: Path) -> dict[str, str]:
    """File name to sha256, as listed when a stage was run. Empty if it was never listed."""
    listing = stage.with_suffix(".sha256")
    if not listing.is_file():
        return {}
    lines = listing.read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split("  ") for line in lines)}


def check_hashes(paths: Sequence[Path], recorded: Mapping[str, str]) -> None:
    """Refuse any listed file that is no longer what was listed."""
    for path in paths:
        if path.name in recorded and sha256_of_file(path) != recorded[path.name]:
            raise FreezeError(f"{path} is not the member that was hashed when it was run")


@dataclass
class Runner:
    """One benchmark run. Construction is the gate: an inadmissible solver never gets further."""

    root: Path
    simulator: Simulator = simulate
    solver_version: str = SOLVER_VERSION
    packs_dir: Path = PACKS_DIR
    echo: Callable[[str], None] = lambda _: None
    protocol: dict[str, Any] = field(init=False)
    gates: GateReport = field(init=False)
    box: Box = field(init=False)

    def __post_init__(self) -> None:
        # The version is checked first and on its own terms, so that an old solver is refused
        # whatever else is missing.
        self.gates = require_admitted(self.solver_version, _gates_or_none(self.root))
        self.protocol = load_protocol(self.root)
        self.box = Box.from_protocol(self.protocol)

    # -- what will run -------------------------------------------------------------------------

    def benchmark_events(self) -> list[str]:
        return [event for site in self.protocol["sites"].values() for event in site["events"]]

    def blocked(self, event_id: str) -> list[str]:
        """Reasons this event's primary endpoint may not be run, from the gates and the pack."""
        inputs = self.inputs(event_id)
        reasons = [f"pack: {b}" for b in inputs.blockers]
        site = self.protocol["sites"].get(inputs.site)
        if site is not None:
            blocking = blocking_primary(self.gates, inputs.site, site["primary_endpoint"])
            reasons += [f"gate {gate}" for gate in blocking]
        return reasons

    def inputs(self, event_id: str) -> EventInputs:
        return load_inputs(self.root / self.packs_dir, event_id)

    def check_frozen(self) -> FreezeRecord:
        """The freeze record, if protocol, code, packages, gates and packs are what it says."""
        path = self.root / FREEZE_PATH
        if not path.is_file():
            raise FreezeError(f"no freeze record at {FREEZE_PATH}; step 5 comes before any run")
        try:
            record = FreezeRecord.model_validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as exc:
            raise FreezeError(f"{FREEZE_PATH} is not a complete freeze record: {exc}") from exc
        problems = []
        if record.protocol_sha256 != PROTOCOL_SHA256:
            problems.append("the protocol has changed")
        if record.solver_version != self.solver_version:
            problems.append(f"it froze solver v{record.solver_version}, not v{self.solver_version}")
        if sha256_of_file(self.root / GATES_PATH) != record.gates_sha256:
            problems.append("the gate report has changed")
        lock = self.root / LOCK_PATH
        if not lock.is_file() or sha256_of_file(lock) != record.lock_sha256:
            problems.append(f"{LOCK_PATH} has changed or is missing")
        problems += _code_problems(self.root, record, self.gates)
        for event_id in self.benchmark_events():
            for kind in ("inputs", "observations"):
                if event_id not in getattr(record, f"{kind}_sha256"):
                    problems.append(f"{event_id}: its {kind} were not frozen")
        for event_id, frozen in record.inputs_sha256.items():
            file = self.root / self.packs_dir / event_id / "inputs.json"
            if not file.is_file() or sha256_of_file(file) != frozen:
                problems.append(f"{event_id}: inputs.json has changed")
        if problems:
            raise FreezeError("not the frozen tree: " + "; ".join(problems))
        return record

    # -- running -------------------------------------------------------------------------------

    def shakedown(self) -> list[Path]:
        """Step 4: the first real event, to find plumbing faults. Before the freeze, unscored."""
        design = self.protocol["design"]
        members = design_members(self.box, design["shakedown_members"], design["seed"])
        out = self.run_members(SHAKEDOWN_EVENT, members, "shakedown")
        pairs = members.head(design["shakedown_fine_pairs"])
        return out + self.run_members(SHAKEDOWN_EVENT, pairs, "shakedown_fine", refinement=2)

    def forecast(self, event_ids: list[str] | None = None) -> dict[str, list[Path]]:
        """Step 6: the forecast members of every event, and their half-cell pairs.

        Events blocked by a gate or by their own pack are skipped and stay on the record as
        misses. Asking for some events and not others is for restarting an interrupted run; the
        scoring step refuses until every unblocked event is there.
        """
        self.check_frozen()
        design = self.protocol["design"]
        members = design_members(self.box, design["stage1_members"], design["seed"])
        out: dict[str, list[Path]] = {}
        for event_id in event_ids or self.benchmark_events():
            if event_id == TARGET_EVENT:
                raise SolverNotAdmittedError("the target is forecast last, after R1 to R7")
            blocked = self.blocked(event_id)
            if blocked:
                self.echo(f"{event_id}: not run ({'; '.join(blocked)})")
                continue
            done = self.run_members(event_id, members, "forecast")
            pairs = members.head(design["fine_pairs"])
            done += self.run_members(event_id, pairs, "fine", refinement=2)
            out[event_id] = done
        return out

    def target_missing(self) -> list[str]:
        """Everything the target's forecast still lacks. Empty means that it can be run."""
        pack = self.root / self.packs_dir / TARGET_EVENT / "inputs.json"
        if not pack.is_file():
            return [f"there is no event pack for {TARGET_EVENT}"]
        inputs = self.inputs(TARGET_EVENT)
        out = [f"pack: {b}" for b in inputs.blockers]
        if TARGET_EVENT not in self.check_frozen().inputs_sha256:
            out.append("its inputs were not frozen")
        out += [
            f"gate {gate}: {transect.id}"
            for transect in inputs.transects
            for gate in self.gates.blocked(TARGET_SITE, "arrival", f"arrival_{transect.id}")
        ]
        files = [inputs.terrain.path, inputs.flow_path.path]
        files += [inputs.release.grid.path] if inputs.release.grid else []
        files += [inputs.release.outline_path] if inputs.release.outline_path else []
        out += [f"not on this machine: {f}" for f in files if not (self.root / f).is_file()]
        horizon = self.protocol["target"]["horizon_s"]
        if inputs.time_limit_s < horizon:
            out.append(
                f"its runs stop at {inputs.time_limit_s:g} s, before the {horizon:g} s of R8"
            )
        return out

    def forecast_target(self, members: Members) -> tuple[list[Path], list[Path]]:
        """Step 8: the target's members and their half-cell pairs, after everything else.

        `forecast` refuses the target, so that nobody can run it before the six sites are scored.
        """
        self.check_frozen()
        missing = self.target_missing()
        if missing:
            raise SolverNotAdmittedError(f"{TARGET_EVENT}: " + "; ".join(missing))
        pairs = members.head(self.protocol["design"]["fine_pairs"])
        done = self.run_members(TARGET_EVENT, members, "forecast")
        return done, self.run_members(TARGET_EVENT, pairs, "fine", refinement=2)

    def run_members(
        self, event_id: str, members: Members, stage: str, *, refinement: int = 1, start: int = 0
    ) -> list[Path]:
        """Run and ledger members `start` onward, skipping any already on disk.

        A file already there is used only if it was run with the same parameters and has not
        changed since.
        """
        folder = self.root / MEMBERS_DIR / f"v{self.solver_version}" / event_id / stage
        paths = [folder / f"{index:04d}.npz" for index in range(start, members.size)]
        check_members(paths, members, start)
        recorded = recorded_hashes(folder)
        check_hashes([path for path in paths if path.is_file()], recorded)
        if all(path.is_file() and path.name in recorded for path in paths):
            return paths
        site = build_site(self.root, self.inputs(event_id), refinement=refinement)
        for index, path in zip(range(start, members.size), paths, strict=True):
            if path.is_file():
                continue
            result = self.simulator(site, members, index)
            result.save(path, members.parameters(index))
            self.echo(f"{event_id} {stage} {index}: {summary(site, result)}")
        self._ledger(event_id, stage, paths)
        return paths

    def _ledger(self, event_id: str, stage: str, paths: list[Path]) -> None:
        """One row per stage: a list of member hashes, itself hashed and ledgered."""
        listing = paths[0].parent.with_suffix(".sha256")
        listing.write_text(
            "".join(f"{sha256_of_file(p)}  {p.name}\n" for p in paths), encoding="utf-8"
        )
        data = listing.read_bytes()
        JsonlManifestLedger(self.root / "data" / "manifest.jsonl").append(
            ManifestEntry(
                source=DataSource.simulation_output,
                product_id=f"runout_benchmark/{event_id}/{stage}",
                event_id=event_id,
                path=listing.relative_to(self.root).as_posix(),
                params={
                    "solver": SOLVER_NAME,
                    "solver_version": self.solver_version,
                    "protocol_sha256": PROTOCOL_SHA256,
                    "members": len(paths),
                },
                sha256=hashlib.sha256(data).hexdigest(),
                size_bytes=len(data),
                retrieved_at=datetime.now(UTC),
                licence="Apache-2.0",
                provenance=Provenance.derived,
                status=ManifestStatus.fetched,
                adapter="serac benchmark run",
                adapter_version=__version__,
                notes="Hashes of simulated members, recorded before any score was computed.",
            )
        )
