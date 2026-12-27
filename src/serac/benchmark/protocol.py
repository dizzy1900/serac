"""The frozen numbers of the pre-registration, and whether a solver may be run against them.

`load_protocol` refuses a `protocol.json` whose bytes differ from the registered ones. The hash
is repeated in `tests/unit/test_runout_benchmark_preregistration.py`; an amendment changes both,
and `reports/runout_benchmark/AMENDMENTS.md`, in one commit.

Section 12 asks for a new solver version that passes fourteen gates at one frozen commit. Two
facts about versions are therefore hard-coded: v0.2.0 must never be run on a benchmark event,
and v0.3.0 is the version the protocol records as failing. Nothing at or below v0.3.0 is
admitted, whatever a gate file says about it.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from serac.errors import SeracError

PROTOCOL_PATH = Path("reports/runout_benchmark/protocol.json")
GATES_PATH = Path("reports/runout_benchmark/solver_gates.json")
PROTOCOL_SHA256 = "f7f635427969a5801e44fd0cfd668b461ad68407cafad6509dbbcae0c50caff3"

LAST_REFUSED_SOLVER = (0, 3, 0)
"""The newest solver version the registration records as not good enough."""

TARGET_EVENT = "langtang-lhende-2026"

WRITTEN_ANALYSES = frozenset(
    {
        "acceptance.R2_calibration",
        "acceptance.R3_skill",
        "acceptance.R4_learning",
        "acceptance.R5_dangerous_miss",
        "acceptance.R6_arrival",
        "acceptance.R7_footprint",
        "acceptance.R8_target",
        "definitions.deposit_depth",
        "definitions.wet_depth_sensitivity_m",
        "inference.sensitivity_without_zero_entrainment_members",
        "population_model.sensitivity_pooling",
        "population_model.sensitivity_pooling_classes",
        "population_model.sensitivity_scale_multipliers",
        "target.conditioned_friction",
        "volume_tiers.F",
    }
)
"""The rules and analyses of `protocol.json` that `serac benchmark evaluate` computes. A test holds
this list to what the command really writes."""
_CONFIG = ConfigDict(extra="forbid", frozen=True)


class ProtocolError(SeracError):
    """The protocol on disk is not the registered one."""


class SolverNotAdmittedError(SeracError):
    """The solver may not be run on a benchmark event. The message lists every reason."""


def load_protocol(root: Path) -> dict[str, Any]:
    """The registered protocol, or an error if a byte of it has changed."""
    path = root / PROTOCOL_PATH
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ProtocolError(f"{path} could not be read: {exc}") from exc
    found = hashlib.sha256(raw).hexdigest()
    if found != PROTOCOL_SHA256:
        raise ProtocolError(
            f"{path} hashes to {found}, not the registered {PROTOCOL_SHA256}. Amend in "
            "reports/runout_benchmark/AMENDMENTS.md and change the pinned hash in the same commit."
        )
    loaded: dict[str, Any] = json.loads(raw)
    return loaded


def parse_version(text: str) -> tuple[int, int, int]:
    """`major.minor.patch`, and nothing else: a pre-release tag is not a frozen version."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", text)
    if match is None:
        raise SolverNotAdmittedError(f"solver version {text!r} is not of the form 1.2.3")
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


# -- gates -----------------------------------------------------------------------------------------


class GateStatus(StrEnum):
    met = "met"
    not_met = "not_met"
    not_measured = "not_measured"
    not_built = "not_built"


def unwritten_analyses(protocol: Mapping[str, Any]) -> list[str]:
    """Rules and analyses the protocol registers and the harness does not compute.

    They are found by how the protocol names them: a rule by its number, a volume tier, a key with
    "sensitivity" in it, and an entry that states its `role`.
    """
    found = set()
    for section, entries in protocol.items():
        for key, entry in entries.items() if isinstance(entries, dict) else ():
            registered = (
                "sensitivity" in key
                or (section == "acceptance" and re.match(r"R\d+_", key))
                or (section == "volume_tiers" and key != "A")
                or (section != "sites" and isinstance(entry, dict) and "role" in entry)
            )
            if registered:
                found.add(f"{section}.{key}")
    return sorted(found - WRITTEN_ANALYSES)


GATE_IDS = tuple(f"G{n}" for n in range(1, 15))
BLOCKS_EVERYTHING = frozenset({"G1", "G2", "G3", "G4", "G8", "G12", "G13"})
"""Gates whose failure blocks every event. G14 acts through the gates it names."""

BLOCKED_ENDPOINTS: dict[str, tuple[tuple[str, str], ...]] = {
    "G5": (
        ("CHA", "arrival"),
        ("CHA", "reach"),
        ("KOL", "arrival"),
        ("KOL", "reach"),
        ("LAN", "arrival"),
        ("LAN", "reach"),
    ),
    "G6": (("*", "arrival"),),
    "G7": (("CHA", "arrival_T4"), ("LAN", "arrival")),
    "G9": (("*", "run_up"), ("BLA", "reach")),
    "G10": (("CHA", "arrival_T4"), ("LAN", "arrival")),
    "G11": (),
}
"""(site, endpoint family or endpoint id) blocked by each gate that is not a blanket one."""


class Gate(BaseModel):
    model_config = _CONFIG

    id: str = Field(pattern=r"^G([1-9]|1[0-4])$")
    status: GateStatus
    measured: str = Field(min_length=1, description="what was found, in words and numbers")
    evidence: str = Field(min_length=1, description="path or commit where it can be checked")


class GateReport(BaseModel):
    """The state of section 12 for one solver version at one commit."""

    model_config = _CONFIG

    solver_version: str
    solver_commit: str = Field(pattern=r"^[0-9a-f]{7,40}$")
    gates: list[Gate]
    expected_failures: list[str] = Field(
        default_factory=list,
        description="G14: gates with a test marked as an expected failure; each counts as not met",
    )

    @model_validator(mode="after")
    def _complete(self) -> Self:
        ids = [gate.id for gate in self.gates]
        if sorted(ids) != sorted(GATE_IDS):
            raise ValueError(f"a gate report covers G1 to G14 once each; got {ids}")
        if not set(self.expected_failures) <= set(GATE_IDS[:10]):
            raise ValueError("expected_failures names gates G1 to G10")
        g14 = next(gate for gate in self.gates if gate.id == "G14")
        if (g14.status is GateStatus.met) == bool(self.expected_failures):
            raise ValueError("G14 is met exactly when no gate has an expected failure")
        return self

    def unmet(self) -> set[str]:
        """Gates not met, counting those that hold only as an expected failure."""
        failing = {gate.id for gate in self.gates if gate.status is not GateStatus.met}
        return (failing | set(self.expected_failures)) - {"G14"}

    def blocked(self, site: str, family: str, endpoint_id: str) -> list[str]:
        """The gates that stop this endpoint being used at this site."""
        out = []
        for gate in sorted(self.unmet(), key=lambda g: int(g[1:])):
            if gate in BLOCKS_EVERYTHING:
                out.append(gate)
                continue
            for where, what in BLOCKED_ENDPOINTS[gate]:
                if where in ("*", site) and what in (family, endpoint_id):
                    out.append(gate)
                    break
        return out


def load_gates(root: Path) -> GateReport:
    path = root / GATES_PATH
    try:
        return GateReport.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SolverNotAdmittedError(f"no gate report at {path}: {exc}") from exc


def refusals(solver_version: str, gates: GateReport | None) -> list[str]:
    """Every reason this solver may not be run on a benchmark event. Empty means it may."""
    reasons = []
    if parse_version(solver_version) <= LAST_REFUSED_SOLVER:
        least = ".".join(str(part) for part in LAST_REFUSED_SOLVER)
        reasons.append(
            f"solver v{solver_version} is refused: section 12 requires a version newer than "
            f"v{least}, which fails its gates"
        )
    if gates is None:
        reasons.append(f"no gate report at {GATES_PATH}")
        return reasons
    if gates.solver_version != solver_version:
        reasons.append(
            f"the gate report is for solver v{gates.solver_version}, not v{solver_version}"
        )
    for gate in gates.gates:
        if gate.id in gates.unmet() & BLOCKS_EVERYTHING:
            reasons.append(
                f"{gate.id} is {gate.status.value} and blocks every event: {gate.measured}"
            )
    return reasons


def require_admitted(solver_version: str, gates: GateReport | None) -> GateReport:
    """Return the gate report if the solver may run; otherwise raise with every reason."""
    reasons = refusals(solver_version, gates)
    if reasons or gates is None:
        raise SolverNotAdmittedError(
            "the benchmark will not start:\n" + "\n".join(f"  - {r}" for r in reasons)
        )
    return gates
