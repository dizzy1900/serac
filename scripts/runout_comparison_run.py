"""Start the runs of the planned comparison with r.avaflow, and give its result.

    python scripts/runout_comparison_run.py show C1-S-60m
    python scripts/runout_comparison_run.py probes --container IMAGE
    python scripts/runout_comparison_run.py decide --echo-read
    python scripts/runout_comparison_run.py serac --all [--solver COMMIT]
    python scripts/runout_comparison_run.py ravaflow --all --container IMAGE
    python scripts/runout_comparison_run.py serac --timing [--solver COMMIT]
    python scripts/runout_comparison_run.py ravaflow --timing --container IMAGE
    python scripts/runout_comparison_run.py result

`reports/ravaflow_comparison/HOWTO.md` has the order and what to do when a step fails.
**Only `show` works before the plan is registered.** r.avaflow is never started without
`--container`, which says that the container exists. A run says only whether it worked; what was
read goes into `rows.jsonl`, and `result` judges all of it in one go.

r.avaflow is a separate program under the GNU GPL v3. Nothing of it is in serac: this starts a
container that somebody has built, and exchanges files with it. An AI agent wrote this and no person
has reviewed it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from serac.models.runout import comparison_ravaflow as rav
from serac.models.runout import comparison_run as own
from serac.models.runout import params, solver
from serac.models.runout.comparison_cases import CASES, Run, all_runs, build
from serac.models.runout.comparison_reader import Status, Zeta, compare, read_frames, read_run

REPO = Path(__file__).resolve().parents[1]
HOME = REPO / "reports" / "ravaflow_comparison"
SOLVER_FILES = ("params.py", "solver.py", "solver_kernel.py")
IN_SOLVER_TREE = "SERAC_COMPARISON_SOLVER"
TIMED = Run(CASES["H"], 15, "")
VERSIONS = ("0.6.0", "0.7.0")
RAVAFLOW = "r.avaflow"


def say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def chosen(names: list[str], everything: bool, order: list[Run]) -> list[Run]:
    known = {run.name: run for run in order}
    unknown = [name for name in names if name not in known]
    if unknown:
        raise own.RefusedError(f"no such run here: {', '.join(unknown)}")
    if bool(names) == everything:
        raise own.RefusedError("name some runs, or say --all")
    return order if everything else [run for run in order if run.name in names]


def decision() -> rav.Decision | None:
    path = HOME / "probes.json"
    return rav.Decision.from_json(path.read_text(encoding="utf-8")) if path.exists() else None


def plan_text() -> str:
    return (HOME / "PREREGISTRATION.md").read_text(encoding="utf-8")


# -- serac -----------------------------------------------------------------------------------------


def with_solver(commit: str, arguments: list[str]) -> int:
    """Run this script again on a copy of the source with the solver of another commit.

    Three files are taken from that commit; everything else stays as it is here.
    """
    full = subprocess.run(
        ["git", "rev-parse", "--verify", f"{commit}^{{commit}}"],
        cwd=REPO,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    if full[:10] not in plan_text():
        raise own.RefusedError(f"the plan does not name the commit {full[:10]} (its section 8)")
    tree = own.empty_folder(HOME / "work" / f"solver-{full[:10]}-{os.getpid()}")
    try:
        shutil.copytree(
            REPO / "src", tree / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info")
        )
        for name in SOLVER_FILES:
            path = f"src/serac/models/runout/{name}"
            content = subprocess.run(
                ["git", "show", f"{full}:{path}"], cwd=REPO, capture_output=True, check=True
            ).stdout
            (tree / path).write_bytes(content)
        env = os.environ | {"PYTHONPATH": str(tree / "src"), IN_SOLVER_TREE: str(tree)}
        return subprocess.run(
            [sys.executable, __file__, *arguments], env=env, check=False
        ).returncode
    finally:
        shutil.rmtree(tree)


def require_this_solver() -> None:
    """The solver that was imported is the one that was asked for."""
    asked = Path(os.environ.get(IN_SOLVER_TREE, REPO)).resolve()
    if not Path(solver.__file__).resolve().is_relative_to(asked / "src"):
        raise own.RefusedError("the solver was imported from another tree than the one asked for")
    if params.SOLVER_VERSION not in VERSIONS:
        raise own.RefusedError(f"the plan does not name solver {params.SOLVER_VERSION}")


def serac(options: argparse.Namespace) -> int:
    plan = own.require_registered(HOME)
    commit = own.require_clean_tree(HOME)
    if options.solver is not None:
        same = ["--timing"] if options.timing else ["--all"] if options.all else options.runs
        return with_solver(options.solver, ["serac", *same])
    require_this_solver()
    rav.decided(decision(), plan_text())  # the plan runs the probes first
    own.require_committed(HOME / "probes.json")
    version = params.SOLVER_VERSION
    if options.timing:
        return time_serac(plan, commit, version)
    failed = False
    for run in chosen(options.runs, options.all, own.order_for_serac()):
        while own.attempts_left(own.read_rows(HOME), run.name, "serac", version, timing=False):
            own.require_hours(own.read_rows(HOME), "serac", version)
            grids = own.read_grids(run, HOME)
            folder = own.empty_folder(HOME / "work" / f"serac-{version}" / run.name)
            own.require_room(folder, grids.bed.size, run.end_s)
            done = own.solve(grids, run.case, run.end_s, folder, home=HOME)
            reading = read_run(run, grids, read_frames(folder), done.status)
            row = own.base_row(run, "serac", version, plan, commit, HOME) | {
                "status": reading.status.value,
                "readings": dict(reading.values),
                "volume_error": reading.volume_error,
                "steps": done.steps,
                "processor_s": round(done.processor_s, 3),
                "clock_s": round(done.clock_s, 3),
                "log": done.log,
                "flags": own.flags_of(done),
                "solver_files": own.solver_files(),
            }
            own.add_row(row, HOME)
            shutil.rmtree(folder)
            say(f"serac {version} {run.name}: {reading.status.value}")
            failed |= reading.status is not Status.OK
    return 1 if failed else 0


def time_serac(plan: str, commit: str, version: str) -> int:
    rows = own.read_rows(HOME)
    require_worked(rows, "serac", version)
    own.require_hours(rows, "serac", version)
    if not own.attempts_left(rows, TIMED.name, "serac", version, timing=True):
        raise own.RefusedError("the timing run has been made")
    done = own.solve(own.read_grids(TIMED, HOME), TIMED.case, TIMED.end_s, None, home=HOME)
    row = own.base_row(TIMED, "serac", version, plan, commit, HOME) | {
        "timing": True,
        "status": done.status.value,
        "steps": done.steps,
        "processor_s": round(done.processor_s, 3),
        "clock_s": round(done.clock_s, 3),
        "log": done.log,
        "solver_files": own.solver_files(),
    }
    own.add_row(row, HOME)
    say(f"serac {version} timing run: {done.status.value}")
    return 0 if done.status is Status.OK else 1


def require_worked(rows: list[dict[str, Any]], program: str, version: str) -> None:
    readings = own.readings(rows, program, version)
    if TIMED.name not in readings or readings[TIMED.name].status is not Status.OK:
        raise own.RefusedError(f"{TIMED.name} has to work before it is timed")


# -- r.avaflow -------------------------------------------------------------------------------------


def image_id(image: str) -> str:
    if shutil.which("docker") is None:
        raise own.RefusedError("there is no docker command here")
    asked = ["docker", "image", "inspect", "--format", "{{.Id}}", image]
    done = subprocess.run(asked, capture_output=True, check=False, text=True)
    if done.returncode != 0:
        raise own.RefusedError(f"there is no image {image}: build it first (section 6 of the plan)")
    return done.stdout.strip()


def require_no_other() -> None:
    """An interrupted run may have left its container at work, on the same folder."""
    asked = ["docker", "ps", "-q", "--filter", f"name=^{rav.CONTAINER}$"]
    done = subprocess.run(asked, capture_output=True, check=False, text=True)
    if done.returncode != 0 or done.stdout.strip():
        raise own.RefusedError(f"a container {rav.CONTAINER} is at work, or docker does not answer")


def start(
    run: Run, options: argparse.Namespace, zeta: Zeta | None, folder: Path, timing: bool = False
) -> tuple[rav.Ended, float]:
    """Start r.avaflow once. Raises if it was not reached, which is no result of its own."""
    own.require_registered(HOME)
    require_no_other()
    grids = own.read_grids(run, HOME)
    own.empty_folder(folder)
    own.require_room(folder, grids.bed.size, run.end_s, rav.GRIDS_AN_OUTPUT)
    rav.write_work(run, grids, folder, zeta, timing=timing)
    clock = time.monotonic()
    done = subprocess.run(
        rav.container_command(options.container, folder),
        capture_output=True,
        check=False,
        text=True,
    )
    if not (folder / "exit.txt").exists():
        tail = own.without_home("\n".join((done.stdout + done.stderr).splitlines()[-10:]))
        raise own.RefusedError(f"r.avaflow was not reached (exit {done.returncode}):\n{tail}")
    clock = time.monotonic() - clock
    fault = rav.machine_fault(folder, clock)
    if fault is not None:
        shutil.rmtree(folder)
        raise own.RefusedError(f"the machine's fault, so nothing was counted: {fault}")
    (folder / "clock.txt").write_text(f"{clock:.3f}")
    return rav.ended(folder), clock


def ravaflow_row(
    run: Run,
    options: argparse.Namespace,
    zeta: Zeta | None,
    done: rav.Ended,
    clock: float,
    plan: str,
    commit: str,
) -> dict[str, Any]:
    return own.base_row(run, RAVAFLOW, options.release, plan, commit, HOME) | {
        "status": done.status.value,
        "processor_s": done.processor_s,
        "clock_s": round(clock, 3),
        "processor": done.processor,
        "log": own.without_home(done.log) if done.status is not Status.OK else None,
        "image": image_id(options.container),
        "friction_third": rav.third_value(run, zeta),
        "command": rav.command(run, zeta),
    }


def keep_echo(output: rav.Output, name: str) -> None:
    folder = HOME / "parameters"
    folder.mkdir(exist_ok=True)
    try:
        text = output.echo()
    except OSError:
        return
    (folder / f"{name}.txt").write_text(own.without_home(text), encoding="utf-8")


def probe_folder(run: Run, entered: Zeta) -> Path:
    """P1 and P2 of the second round have a folder of their own."""
    again = entered is Zeta.XI_OVER_G and run.case.name in ("P1", "P2")
    return HOME / "work" / "probes" / (run.name + ("-again" if again else ""))


def made_with(options: argparse.Namespace, plan: str) -> dict[str, str]:
    return {
        "plan_sha256": plan,
        "image": image_id(options.container),
        "release": options.release,
        "translation": rav.translation(),
    }


def require_cases_not_begun() -> None:
    if any(row["program"] == RAVAFLOW and row["case"] in CASES for row in own.read_rows(HOME)):
        raise own.RefusedError("r.avaflow has begun its cases, so the probes are over")


def round_of(before: rav.Decision | None) -> Zeta:
    """Which value the probes are at: the first, or the second if the first asked for it."""
    if before is None:
        return Zeta.XI
    if before.repeat:
        return Zeta.XI_OVER_G
    raise own.RefusedError("the probes have been decided; see probes.json")


def probes(options: argparse.Namespace) -> int:
    plan, commit = own.require_registered(HOME), own.require_clean_tree(HOME)
    if options.release != rav.RELEASES[0] and rav.AMENDMENT_FALLBACK not in plan_text():
        raise own.RefusedError(f"the plan lacks the words: {rav.AMENDMENT_FALLBACK}")
    require_cases_not_begun()
    made = made_with(options, plan)
    entered = round_of(decision())
    failed = False
    for run in rav.PROBE_RUNS:
        if entered is Zeta.XI_OVER_G and run.case.name not in ("P1", "P2"):
            continue
        third = rav.third_value(run, entered)
        # An amended plan has another hash, and may start its probes again
        same = {"timing": False, "friction_third": third, "plan_sha256": plan}
        own.require_hours(own.read_rows(HOME), RAVAFLOW, options.release)
        while own.attempts_left(own.read_rows(HOME), run.name, RAVAFLOW, options.release, **same):
            folder = probe_folder(run, entered)
            done, clock = start(run, options, entered, folder)
            status = done.status
            if status is Status.OK and not rav.Output(run, folder).numbers():
                status = Status.CRASHED
            row = ravaflow_row(run, options, entered, done, clock, plan, commit)
            row |= {"status": status.value, "made_with": made, "folder": folder.name}
            row["log"] = None if status is Status.OK else own.without_home(done.log)
            own.add_row(row, HOME)
            keep_echo(rav.Output(run, folder), folder.name)
            say(f"{RAVAFLOW} {folder.name}: {status.value}")
            failed |= status is not Status.OK
    return 1 if failed else 0


def probe_outputs(plan: str, entered: Zeta) -> tuple[dict[str, rav.Output], dict[str, str]]:
    """The grids of the probes, if the last row of each says that they belong to this plan.

    Refuses, and writes nothing, while a probe is missing, failed, or was made with something else.
    """
    outputs: dict[str, rav.Output] = {}
    made: list[dict[str, str]] = []
    rows = own.read_rows(HOME)
    for run in rav.PROBE_RUNS:
        folder = probe_folder(run, entered)
        mine = [row for row in rows if row.get("folder") == folder.name]
        last = mine[-1] if mine else None
        if (
            last is None
            or last["status"] != Status.OK.value
            or last["plan_sha256"] != plan
            or last["friction_third"] != rav.third_value(run, entered)
            or not (folder / "exit.txt").exists()
        ):
            raise own.RefusedError(f"{folder.name} has not worked under this plan: run `probes`")
        made.append(last["made_with"])
        outputs[run.name] = rav.Output(run, folder)
    if any(m != made[0] for m in made) or made[0]["translation"] != rav.translation():
        raise own.RefusedError("the probes were not all made with one image and this translation")
    return outputs, made[0]


def decide(options: argparse.Namespace) -> int:
    plan = own.require_registered(HOME)
    require_cases_not_begun()
    if not options.echo_read:
        raise own.RefusedError(
            "read the files in reports/ravaflow_comparison/parameters/ first: does r.avaflow "
            "repeat every value of `show`? If so, say --echo-read. If not, stop (HOWTO.md)"
        )
    entered = round_of(decision())
    outputs, made = probe_outputs(plan, entered)
    try:
        found = rav.decide(outputs, entered)
    except (OSError, ValueError) as error:
        found = rav.Decision(stop=own.without_home(f"its output cannot be read: {error}"))
    found = replace(found, made_with=made)
    (HOME / "probes.json").write_text(found.to_json(), encoding="utf-8")
    say(found.to_json())
    if found.repeat:
        say("run `probes` again: P1 and P2 get the other value. Then `decide` again.")
    return 0 if found.stop is None else 1


def release_of_probes() -> str:
    found = decision()
    if found is None or found.made_with is None:
        raise own.RefusedError("probes.json does not say what the probes were made with")
    return found.made_with["release"]


def require_same_as_probes(container: str) -> str:
    """The release that the probes were run with. Refuses another image or another translation."""
    release, found = release_of_probes(), decision()
    assert found is not None and found.made_with is not None
    if found.made_with["image"] != image_id(container):
        raise own.RefusedError("this is not the image that the probes were run with")
    if found.made_with["translation"] != rav.translation():
        raise own.RefusedError("what r.avaflow is told has changed since the probes")
    return release


def ravaflow(options: argparse.Namespace) -> int:
    plan, commit = own.require_registered(HOME), own.require_clean_tree(HOME)
    zeta, time_of, empty = rav.decided(decision(), plan_text())
    own.require_committed(HOME / "probes.json")
    options.release = require_same_as_probes(options.container)
    if options.timing:
        return time_ravaflow(options, zeta, empty, plan, commit)
    failed = False
    for run in chosen(options.runs, options.all, rav.order_for_ravaflow()):
        while own.attempts_left(
            own.read_rows(HOME), run.name, RAVAFLOW, options.release, timing=False
        ):
            own.require_hours(own.read_rows(HOME), RAVAFLOW, options.release)
            folder = HOME / "work" / "r.avaflow" / run.name
            if (folder / "clock.txt").exists():  # it ended before, and could not be read then
                done, clock = rav.ended(folder), float((folder / "clock.txt").read_text())
            else:
                done, clock = start(run, options, zeta, folder)
            output, grids = rav.Output(run, folder), build(run)
            status = done.status
            try:
                if status is Status.OK and not output.numbers():
                    status = Status.CRASHED
                frames = output.frames(grids, time_of, empty) if status is Status.OK else iter(())
                reading = read_run(run, grids, frames, status)
            except (OSError, ValueError, KeyError) as error:
                why = own.without_home(str(error))
                say(f"{RAVAFLOW} {run.name}: cannot be read, kept in {folder.name}/: {why}")
                failed = True
                break
            row = ravaflow_row(run, options, zeta, done, clock, plan, commit) | {
                "status": reading.status.value,
                "readings": dict(reading.values),
                "volume_error": reading.volume_error,
                "steps": output.internal_steps(),
                "log": None if reading.status is Status.OK else own.without_home(done.log),
            }
            own.add_row(row, HOME)
            keep_echo(output, run.name)
            shutil.rmtree(folder)
            say(f"{RAVAFLOW} {run.name}: {reading.status.value}")
            failed |= reading.status is not Status.OK
    return 1 if failed else 0


def time_ravaflow(
    options: argparse.Namespace, zeta: Zeta, empty: rav.Empty, plan: str, commit: str
) -> int:
    rows = own.read_rows(HOME)
    own.require_hours(rows, RAVAFLOW, options.release)
    require_worked(rows, RAVAFLOW, options.release)
    if not own.attempts_left(rows, TIMED.name, RAVAFLOW, options.release, timing=True):
        raise own.RefusedError("the timing run has been made")
    folder = HOME / "work" / "r.avaflow" / f"{TIMED.name}-timing"
    done, clock = start(TIMED, options, zeta, folder, timing=True)
    status = done.status
    try:
        if status is Status.OK and not rav.Output(TIMED, folder).worked(build(TIMED), empty):
            status = Status.CRASHED
    except (OSError, ValueError, KeyError):
        status = Status.CRASHED
    row = ravaflow_row(TIMED, options, zeta, done, clock, plan, commit)
    row |= {"timing": True, "command": rav.command(TIMED, zeta, timing=True)}
    row |= {"status": status.value}
    row["log"] = None if status is Status.OK else own.without_home(done.log)
    own.add_row(row, HOME)
    shutil.rmtree(folder)
    say(f"{RAVAFLOW} timing run: {status.value}")
    return 0 if status is Status.OK else 1


# -- what needs no solver --------------------------------------------------------------------------


def show(options: argparse.Namespace) -> int:
    """The parameters of a run for both programs. Starts no solver and writes nothing."""
    zeta = {None: None, "xi": Zeta.XI, "xi/g": Zeta.XI_OVER_G}[options.zeta]
    require_this_solver()
    say(f"serac's solver here: {params.SOLVER_VERSION}")
    for run in chosen(options.runs, options.all, all_runs()):
        found = rav.parameters(run, zeta)
        say(f"\n{run.name}")
        for p in found:
            say(f"  {p.argument:<44} {p.known.value:<9} {p.why}")
        if run.case.family != "P":
            say(f"  serac: {own.physics(run.case)!r}\n  {own.settings(run.dx, run.end_s)!r}")
    say("\nleft at r.avaflow's defaults (INFERRED to have no effect):")
    for name, why in rav.LEFT_AT_DEFAULT.items():
        say(f"  {name}: {why}")
    return 0


def last_timing(rows: list[dict[str, Any]], program: str, version: str) -> dict[str, Any] | None:
    timed = own.rows_of(rows, program, version, timing=True)
    return dict(timed[-1]) if timed else None


def result(options: argparse.Namespace) -> int:
    own.require_registered(HOME)
    own.require_clean_tree(HOME)  # also refuses if there is a result, or a row is gone
    options.release = release_of_probes()
    rows = own.read_rows(HOME)
    programs = [("serac", version) for version in VERSIONS] + [(RAVAFLOW, options.release)]
    open_runs = [
        f"{program} {version} {run.name}"
        for program, version in programs
        for run in own.order_for_serac()
        if own.attempts_left(rows, run.name, program, version, timing=False)
    ]
    if open_runs and not options.unfinished:
        raise own.RefusedError(
            f"{len(open_runs)} runs may still be started, the first is {open_runs[0]}. If they "
            "will not be, say --unfinished: they then count as failed"
        )
    theirs = own.readings(rows, RAVAFLOW, options.release)
    their_time = last_timing(rows, RAVAFLOW, options.release)
    text = [
        "# serac's runout solver against r.avaflow: the result",
        "",
        "Written by `scripts/runout_comparison_run.py result` from `rows.jsonl`. Made-up ground, "
        "one phase. **This is no validation on an event: two models can agree and both be wrong.** "
        "AI agents wrote the plan and the code, and no person has reviewed them.",
    ]
    if open_runs:
        text += ["", f"**{len(open_runs)} runs were not made. They count as failed.**"]
    unused = [r for r in rows if r["program"] == RAVAFLOW and r["version"] != options.release]
    if unused:
        text += ["", f"{len(unused)} rows of another release of r.avaflow are not used here."]
    for version in VERSIONS:
        ours = own.readings(rows, "serac", version)
        our_time = last_timing(rows, "serac", version)
        known = own.times_known(our_time, their_time)
        assert not known or (our_time is not None and their_time is not None)
        found = compare(
            ours,
            theirs,
            our_time["processor_s"] if known and our_time else None,
            their_time["processor_s"] if known and their_time else None,
        )
        text += ["", f"## serac {version}", "", f"**{found.advice.value}.**"]
        text += [f"- {remark}" for remark in found.remarks]
        text += [""] + [f"- **{family}.** {said}" for family, said in found.sentences().items()]
        text += ["", "Sizes without a verdict:", ""] + [f"- {line}" for line in found.printed]
    (HOME / "RESULT.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    say(f"written: {(HOME / 'RESULT.md').relative_to(REPO)}")
    return 0


def parser() -> argparse.ArgumentParser:
    out = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    steps = out.add_subparsers(dest="step", required=True)

    def step(name: str, does: Any, runs: bool = False, container: bool = False) -> Any:
        sub = steps.add_parser(name)
        sub.set_defaults(does=does)
        if runs:
            sub.add_argument("runs", nargs="*", help="names such as C1-S-60m")
            sub.add_argument("--all", action="store_true")
        if container:
            sub.add_argument("--container", required=True, help="the image that you have built")
        if name == "probes":
            sub.add_argument("--release", choices=rav.RELEASES, default=rav.RELEASES[0])
        return sub

    step("show", show, runs=True).add_argument("--zeta", choices=("xi", "xi/g"))
    ours = step("serac", serac, runs=True)
    ours.add_argument("--solver", help="a commit that has the other version of the solver")
    ours.add_argument("--timing", action="store_true")
    step("probes", probes, container=True)
    step("decide", decide).add_argument("--echo-read", action="store_true")
    step("ravaflow", ravaflow, runs=True, container=True).add_argument(
        "--timing", action="store_true"
    )
    step("result", result).add_argument("--unfinished", action="store_true")
    return out


def main(arguments: list[str] | None = None) -> int:
    options = parser().parse_args(arguments)
    try:
        return int(options.does(options))
    except (own.RefusedError, rav.UndecidedError) as refusal:
        sys.stderr.write(f"refused: {refusal}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
