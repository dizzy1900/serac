"""Makes `reports/runout/solver_mend_v<solver version>.json` of the runs of `runout_solver_mend.py`.

    python scripts/runout_solver_mend_report.py --work DIR [--tests DIR] [--timing FILE] \
        [--held-back FILE]

`--tests` is a folder of junit files, one per setting, named `tests_<setting>.xml`, from runs of
the solver's tests with `--runxfail` (see `scripts/runout_mend_pytest_plugin.py`). `--held-back` is
the file that `scripts/runout_mend_held_back_run.py` wrote.

Every bed is made up. No Langtang arrival or reach is read or used. Not r.avaflow. An AI agent
wrote this, and no person has reviewed it.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ElementTree
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402

from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION  # noqa: E402

RECORD = f"reports/runout/solver_mend_v{SOLVER_VERSION}.json"
REFERENCE_M = "3.75"
"""Errors are against the independent scheme at this cell size."""
NOT_OF_THE_BED = ("dx", "scheme", "switches", "rule", "threshold", "offset", "ramp")


def label(options: dict[str, Any]) -> str:
    """How a run differs from v0.7.0 on the same bed: switches, rule for the bed, and the rest."""
    parts = list(options.get("switches") or [])
    if options.get("rule", "mean") != "mean":
        parts.append(f"bed by {options['rule']}")
    if options.get("threshold") is not None:
        parts.append(f"arrival at {options['threshold']:g} m")
    if options.get("offset"):
        parts.append(f"grid moved by {options['offset']:g} cell")
    if options.get("ramp", 1.0) != 1.0:
        parts.append(f"ramp {options['ramp']:g} times as long")
    return ", ".join(parts) if parts else "v0.7.0"


def bed_of(kind: str, options: dict[str, Any]) -> str:
    rest = {k: v for k, v in sorted(options.items()) if k not in NOT_OF_THE_BED}
    if kind == "pass":
        friction = f", mu {rest['mu']:g}, xi {rest['xi']:g}" if rest.get("mu") is not None else ""
        where = "level, no pass" if rest["share"] == 0.0 else f"pass at {rest['share']:g} of head"
        return f"{rest['name']}, {where}{friction}"
    if kind == "flight":
        return rest["name"] + (", as an even slope" if rest.get("even") else "")
    return str(rest.get("name", json.dumps(rest)))


def small(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, dict):
        return {k: small(v) for k, v in value.items()}
    if isinstance(value, list):
        return [small(v) for v in value]
    return value


def arrivals(runs: list[dict[str, Any]], part: str, kind: str) -> dict[str, Any]:
    """`bed -> {"reference": {setting: {cells: result}}, "solver": {...}}`, then the errors."""
    beds: dict[str, Any] = {}
    for run in runs:
        if run["part"] != part or run["kind"] != kind:
            continue
        options = run["options"]
        scheme = beds.setdefault(bed_of(kind, options), {}).setdefault(options["scheme"], {})
        scheme.setdefault(label(options), {})[f"{options['dx']:g}"] = small(run["result"])
    for bed in beds.values():
        reference = bed.get("reference", {})
        for setting, by_cells in bed.get("solver", {}).items():
            # a run read at another threshold is set against the reference read the same way
            same = reference.get(setting if "arrival at" in setting else "v0.7.0", {})
            base = same.get(REFERENCE_M, {}).get("arrival_s")
            for result in by_cells.values():
                arrival = result.get("arrival_s")
                if base and arrival:
                    result["error_points"] = round(100.0 * (arrival / base - 1.0), 1)
                elif "failed" not in result:
                    result["error_points"] = None
                    result["arrives"] = arrival is not None
                    result["reference_arrives"] = bool(base)
        finest = [v.get("arrival_s") for v in reference.get("v0.7.0", {}).values()]
        if finest and all(finest):
            bed["reference_spread_points"] = round(100.0 * (max(finest) / min(finest) - 1.0), 1)
    return dict(sorted(beds.items()))


def others(runs: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    found = [
        {"options": run["options"], "result": small(run["result"])}
        for run in runs
        if run["kind"] == kind
    ]
    return sorted(found, key=lambda entry: json.dumps(entry["options"], sort_keys=True))


def tests_of(folder: Path | None) -> dict[str, Any]:
    """Which tests are met and missed under each setting, and what changed against v0.7.0."""
    if folder is None:
        return {}
    outcomes: dict[str, dict[str, str]] = {}
    for path in sorted(folder.glob("tests_*.xml")):
        cases = {}
        for case in ElementTree.parse(path).getroot().iter("testcase"):
            name = f"{case.get('classname', '').split('.')[-1]}::{case.get('name')}"
            missed = any(child.tag in ("failure", "error") for child in case)
            cases[name] = "missed" if missed else "met"
        outcomes[path.stem.removeprefix("tests_").replace("_", " ")] = cases
    base = outcomes.get("v070 compiled", {})
    found: dict[str, Any] = {}
    for setting, cases in outcomes.items():
        compared = [name for name in cases if "solver_compiled" not in name]
        found[setting] = {
            "tests": len(cases),
            "met": sum(1 for v in cases.values() if v == "met"),
            "missed": sum(1 for v in cases.values() if v == "missed"),
            "met_in_v0.7.0_and_missed_here": sorted(
                n for n in compared if cases[n] == "missed" and base.get(n) == "met"
            ),
            "missed_in_v0.7.0_and_met_here": sorted(
                n for n in compared if cases[n] == "met" and base.get(n) == "missed"
            ),
        }
    return found


def report(
    work: Path, tests: Path | None, held_back: Path | None, timing: Path | None = None
) -> dict[str, Any]:
    runs = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(work.glob("*.json"))]
    record: dict[str, Any] = {
        "provenance": "simulated",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "generated_by": "scripts/runout_solver_mend.py and scripts/runout_solver_mend_report.py",
        "plan": "reports/runout/SOLVER_MEND_PLAN.md",
        "solver": f"{SOLVER_NAME} v{SOLVER_VERSION}",
        "solver_source_sha256": ae.solver_source_sha256(),
        "what_it_is": "Experiments on four faults of the solver, on made-up beds, with one rule "
        "of the step switched at a time (src/serac/models/runout/solver_mend.py). No switch is a "
        "solver version. Not r.avaflow. No Langtang arrival or reach was read or used. AI agents "
        "made it; no person has reviewed it.",
        "units": "error_points are per cent of the arrival of the independent scheme at 3.75 m "
        "cells; minus is early. Settings are named by what differs from v0.7.0; 'v0.7.0' is the "
        "compiled step as it ships, every other setting is the reference step.",
        "runs": len(runs),
        "runs_that_failed": sum(1 for run in runs if "failed" in run["result"]),
        "processor_minutes": round(sum(run["processor_s"] for run in runs) / 60.0, 1),
        "P the pass": arrivals(runs, "P", "pass"),
        "P6 the pass with friction (added after the plan)": arrivals(runs, "P6", "pass"),
        "W the pools": arrivals(runs, "W", "pool") | arrivals(runs, "W2", "pool"),
        "D the drops": arrivals(runs, "D", "flight"),
        "S the slab beside a drop": {
            "the beds of the evidence page, m2 in the trough by cell size": others(runs, "trap"),
            "edge and brink moved through a cell": others(runs, "trap on a face"),
        },
        "the valley of the evidence page": others(runs, "valley"),
        "the solver's tests": tests_of(tests),
    }
    if timing is not None and timing.exists():
        record["time per step, rough"] = json.loads(timing.read_text(encoding="utf-8"))
    if held_back is not None and held_back.exists():
        record["beds held back"] = json.loads(held_back.read_text(encoding="utf-8"))
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--tests", type=Path)
    parser.add_argument("--held-back", type=Path)
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--out", type=Path, default=REPO / RECORD)
    options = parser.parse_args()
    found = report(options.work, options.tests, options.held_back, options.timing)
    options.out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {options.out}\n")


if __name__ == "__main__":
    main()
