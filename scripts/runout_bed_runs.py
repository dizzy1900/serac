"""The first runs on a river bed that the owner has accepted, and what they will cost.

    python scripts/runout_bed_runs.py estimate
    python scripts/runout_bed_runs.py amendment --bed NAME
    python scripts/runout_bed_runs.py stability --bed NAME --res RES --work DIR
    python scripts/runout_bed_runs.py timing    --bed NAME --work DIR [--members 5] [--minutes M]

`estimate` adds up time and disk from cell counts and measured costs. It opens no elevation data.
`amendment` prints the draft of the amendment for a bed, with its number, its date and the sha256 of
the plan filled in. It writes nothing: a person or an agent adds the text to the plan, and only
after the owner has chosen.

`stability` and `timing` run the solver on the corridor. **They refuse until the plan, the code and
the owner's committed entry all name the bed** (`bed_choice.require_accepted_bed`), and no argument
changes that. `--bed` has to be typed so that nobody starts on a bed they did not mean.

- `stability`: two runs of 300 simulated seconds. Is every number finite, was no limit reached, is
  the volume kept? No arrival, no reach and no speed is kept or printed.
- `timing`: the members of `scripts/runout_timing_sweep.py`, at both grids, one at a time. It says
  what the ensemble costs. It is not the pilot of condition L5, which
  `serac runout launch-v2 --pilot` runs once every other condition holds.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

from serac.models.runout.bed_choice import (
    IN_FORCE,
    NAMED_BEDS,
    TODAY,
    BedNotAcceptedError,
    build_bed,
    require_accepted_bed,
)
from serac.models.runout.design_v2 import BLOCKS, DESIGN_V2_DIR, block_indices, member
from serac.models.runout.launch import MAX_BYTES, MAX_CORE_HOURS
from serac.models.runout.params import SOLVER_VERSION
from serac.models.runout.preregistration import (
    PREREGISTRATION_FILENAME,
    amendments,
    blanked_sha256,
)

DRAFTS_DIR = DESIGN_V2_DIR / "drafts"
CANDIDATES = tuple(name for name in NAMED_BEDS if name != TODAY)
BALANCE = 1.0e-9
"""The volume error above which amendment 12 stops the ensemble."""


def say(text: str) -> None:
    sys.stdout.write(text + "\n")


def other_script(name: str) -> ModuleType:
    """`scripts/` is not a package, so a script is loaded from its file."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# -- the cost --------------------------------------------------------------------------------------

CELLS = {
    TODAY: {60: 900_096, 30: 3_572_040},
    "lower-of-two": {60: 1_203_579, 30: 4_812_210},
    "patch-breach": {60: 1_203_579, 30: 4_812_210},
}
"""Cells of each grid. Counted on 31 December 2026 by building the beds. A candidate has the whole
AOI grid, because its side valleys leave the window that today's bed is cropped to."""
SECONDS = {60: (39.8, 95.6, 209.0), 30: (344.8, 1100.4, 2644.2)}
"""Processor seconds of one six-hour member on today's grid: low, central, high.

They are the made-up valley with the size of this corridor, solver v0.7.0
(`reports/runout_benchmark/cost_v0.7.0.json`, event `langtang-lhende-2026`). Its high figure at 60 m
is 184.2. 209 is taken, from one member (mu 0.05) of four hours on the corridor with solver v0.6.0:
103.31 s (`compiled_v0.6.0.json`), times 1.5 for six hours, times 1.35 for the dearer steps of
v0.7.0 (ADR-0030: 1.3 to 1.4). At 30 m the same sum gives 2,067 (984.19 s, 1.4), below the valley's
2,644.
Members with less friction than that one may cost more than any figure here.
"""
KILOBYTES = {60: (168.0, 400.0), 30: (672.0, 1500.0)}
"""Of one stored member: the v0 average at 60 m, and four times that at 30 m, where there are four
times the cells; then the plan's upper figures (section 5.5)."""
RECORDING_SHARE = 0.2
"""Of a step, the part that grows with the whole grid and not with the flow. On a made-up valley on
a busy machine the recorder took 0.15 to 0.22 of a step of 12 to 16 ms."""


def area_factors(name: str, resolution_m: int) -> tuple[float, float, float]:
    """How much dearer a step is than on today's grid: not at all, in the recorder, or in full."""
    ratio = CELLS[name][resolution_m] / CELLS[TODAY][resolution_m]
    return 1.0, 1.0 + RECORDING_SHARE * (ratio - 1.0), ratio


def estimate(name: str, main_grid: int) -> dict[str, Any]:
    """Every registered block on one bed, with the main members at `main_grid`."""
    other = 30 if main_grid == 60 else 60
    hours = [0.0, 0.0, 0.0]
    runs = 0
    megabytes = [0.0, 0.0]
    for which in BLOCKS:
        if which.only_after_failure:
            continue
        slower = 0.45 / member(which, block_indices(which)[0])[2].cfl
        grid = other if "resolution_m" in which.settings else main_grid
        factors = area_factors(name, grid)
        runs += which.size
        for i in range(3):
            hours[i] += which.size * slower * SECONDS[grid][i] * factors[i] / 3600.0
        megabytes[0] += which.size * KILOBYTES[grid][0] / 1000.0
        megabytes[1] += which.size * KILOBYTES[grid][1] * factors[2] / 1000.0
    return {
        "bed": name,
        "main_grid_m": main_grid,
        "runs": runs,
        "core_hours": [round(h, 1) for h in hours],
        "megabytes": [round(m) for m in megabytes],
        # two runs; three times the cost of an average moment, because a slide starts fast
        "stability_minutes": [
            round(2 * s * f * 300.0 / 21_600.0 * 3.0 / 60.0, 1)
            for s, f in zip(SECONDS[main_grid], area_factors(name, main_grid), strict=True)
        ],
        "timing_hours": [
            round(
                5 * sum(SECONDS[g][i] * area_factors(name, g)[i] for g in (60, 30)) / 3600.0,
                1,
            )
            for i in range(3)
        ],
    }


def print_estimate() -> None:
    say("bed            grid  runs  core-hours low/central/high  MB low/high  stability min")
    for name in NAMED_BEDS:
        for grid in (60, 30):
            e = estimate(name, grid)
            low, central, high = e["core_hours"]
            say(
                f"{name:<14} {grid:>3}  {e['runs']:>4}  {low:>8} {central:>8} {high:>8}"
                f"  {e['megabytes'][0]:>6} {e['megabytes'][1]:>6}"
                f"  {e['stability_minutes'][0]} to {e['stability_minutes'][2]}"
            )
        say(f"{'':<14} timing at both grids: {estimate(name, 60)['timing_hours']} core-hours")
    say(
        f"The plan stops at {MAX_CORE_HOURS:g} core-hours and {MAX_BYTES / 1e6:.0f} MB. "
        "Estimates, not measured on any of these beds. Their basis is in the script."
    )


# -- the amendment ---------------------------------------------------------------------------------

_HEADING = re.compile(r"^### Amendment NUMBER \(DATE\)", flags=re.MULTILINE)


def draft_path(repo: Path, name: str) -> Path:
    return repo / DRAFTS_DIR / f"amendment-{name}.md"


def filled_amendment(repo: Path, name: str, date: str) -> str:
    """The draft as the next amendment of the plan as it stands. Nothing is written."""
    plan = (repo / DESIGN_V2_DIR / PREREGISTRATION_FILENAME).read_text(encoding="utf-8")
    draft = draft_path(repo, name).read_text(encoding="utf-8")
    found = _HEADING.search(draft)
    if found is None:
        raise ValueError(f"{draft_path(repo, name).name} has no heading to fill in")
    return (
        draft[found.start() :]
        .replace("Amendment NUMBER (DATE)", f"Amendment {len(amendments(plan)) + 1} ({date})", 1)
        .replace("PREVIOUS", blanked_sha256(plan), 1)
        .rstrip("\n")
        + "\n\n"
    )


def with_amendment(plan: str, amendment: str) -> str:
    """The plan with the amendment in its place, before the references."""
    at = plan.rindex("\n## 12.") + 1
    return plan[:at] + amendment + plan[at:]


# -- the runs --------------------------------------------------------------------------------------


BAD_FLAGS = ("velocity_clipped_steps", "dt_floor_steps", "hit_step_limit")
"""Signs of a solver in trouble. Repaired depths are in the record and are no failure alone."""


def stable(run: dict[str, Any]) -> list[str]:
    """What is wrong with one short run."""
    problems = []
    if not run["all_finite"]:
        problems.append("a depth is not finite")
    problems += [f"{key}: {run['flags'][key]}" for key in BAD_FLAGS if run["flags"][key]]
    if not abs(run["residual_over_initial"]) <= BALANCE:
        problems.append(f"the volume is off by {run['residual_over_initial']:.1e} of the release")
    return problems


def stability(repo: Path, name: str, resolution_m: int, work: Path) -> bool:
    require_accepted_bed(repo, name)
    report = other_script("runout_bed_report")
    ground = build_bed(repo, name, float(resolution_m))
    runs = {
        case: {k: v for k, v in run.items() if k != "peak_speed_m_s"}
        for case, run in report.short_runs(ground).items()
        if isinstance(run, dict)
    }
    problems = {case: stable(run) for case, run in runs.items()}
    record = {
        "provenance": "simulated",
        "generated_utc": datetime.now(tz=UTC).isoformat(),
        "generator": "scripts/runout_bed_runs.py",
        "solver_version": SOLVER_VERSION,
        "bed": name,
        "bed_sha256": NAMED_BEDS[name].sha256(float(resolution_m)),
        "resolution_m": resolution_m,
        "note": "Stability and volume only. No arrival, reach or speed is in this file.",
        "problems": problems,
        "runs": runs,
    }
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"stability_{name}_{resolution_m}m.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    for case, wrong in problems.items():
        say(f"{case}: " + ("stable, volume kept" if not wrong else "; ".join(wrong)))
    say(f"wrote {path}")
    return not any(problems.values())


def timing(repo: Path, name: str, work: Path, members: int, minutes: float | None) -> bool:
    require_accepted_bed(repo, name)
    sweep = other_script("runout_timing_sweep")
    work.mkdir(parents=True, exist_ok=True)
    chosen = sweep.chosen_members(members)
    done: bool = sweep.measure(sweep.launcher_store(repo), work, chosen, minutes)
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("estimate", "amendment", "stability", "timing"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--bed", choices=tuple(NAMED_BEDS))
    parser.add_argument("--res", type=int, choices=(60, 30), default=60)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--members", type=int, default=5)
    parser.add_argument("--minutes", type=float)
    args = parser.parse_args()
    if args.what == "estimate":
        print_estimate()
        return
    if args.bed is None:
        parser.error("--bed is needed: one of " + ", ".join(NAMED_BEDS))
    if args.what == "amendment":
        if args.bed not in CANDIDATES:
            parser.error(f"there is no draft for {args.bed!r}")
        today = datetime.now(tz=UTC).date().isoformat()
        sys.stdout.write(filled_amendment(args.repo, args.bed, today))
        return
    if args.work is None:
        parser.error("--work is needed")
    try:
        if args.what == "stability":
            ok = stability(args.repo, args.bed, args.res, args.work)
        else:
            ok = timing(args.repo, args.bed, args.work, args.members, args.minutes)
    except BedNotAcceptedError as exc:
        raise SystemExit(f"refused (the bed in force is {IN_FORCE!r}): {exc}") from exc
    if not ok:
        raise SystemExit(3 if args.what == "timing" else 1)


if __name__ == "__main__":
    main()
