"""serac's side of the planned comparison with r.avaflow: the lock, the ledger and the runner.

The rules are in `reports/ravaflow_comparison/PREREGISTRATION.md`, and that text wins over this
file. An AI agent wrote it and no person has reviewed it.

**No run of the plan starts before the plan is registered.** `require_registered` asks for three
things: the plan says REGISTERED, its hash is in `PREREGISTRATION.sha256`, and both are committed.
`solve` asks again for itself: it knows the ground of the plan by its checksum, whatever the name.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import re
import shutil
import subprocess
import time
import traceback
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout import comparison_cases, params, solver
from serac.models.runout.comparison_cases import (
    F64,
    OUTPUT_EVERY_S,
    Case,
    Grids,
    Run,
    all_runs,
    build,
    from_grass_ascii,
    to_grass_ascii,
)
from serac.models.runout.comparison_reader import (
    TIME_SLACK_S,
    Frame,
    Reading,
    Status,
    between,
)

HOME = Path(__file__).resolve().parents[4] / "reports" / "ravaflow_comparison"
FIELDS = ("bed", "depth", "speed_x", "speed_y")
HOURS_FOR_ONE_RUN = 4.0
HOURS_IN_ALL = 20.0
"""For each program and version."""
ATTEMPTS = 2
FREE_GB = 1.0
"""What must be left on the disk after the raw grids of a run are written."""
NOTE = "one phase, made-up ground"


class RefusedError(RuntimeError):
    """The plan does not allow this now. Nothing was started."""


# -- the lock --------------------------------------------------------------------------------------


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _committed(path: Path) -> bytes | None:
    """The file as the last commit has it, or None."""
    shown = subprocess.run(
        ["git", "show", f"HEAD:./{path.name}"], cwd=path.parent, capture_output=True, check=False
    )
    return shown.stdout if shown.returncode == 0 else None


def require_registered(home: Path = HOME) -> str:
    """The hash of the registered plan. Raises `RefusedError` if the plan is not registered."""
    plan, pin = home / "PREREGISTRATION.md", home / "PREREGISTRATION.sha256"
    content = plan.read_bytes()
    states = re.findall(rb"^\*\*Status: ([A-Z]+)", content, re.M)
    if states != [b"REGISTERED"]:
        raise RefusedError("the plan does not say REGISTERED, so none of its runs may start")
    if not pin.exists():
        raise RefusedError(f"the hash of the plan is not pinned: {pin.name} is missing")
    found = sha256(content)
    if pin.read_text(encoding="ascii").split()[:1] != [found]:
        raise RefusedError(f"the plan is not the one whose hash is in {pin.name}")
    if _committed(plan) != content or _committed(pin) != pin.read_bytes():
        raise RefusedError(f"the registered plan and {pin.name} are not committed as they are here")
    return found


def require_clean_tree(home: Path = HOME) -> str:
    """The commit that runs. Raises if a tracked file outside the results differs from it, if a
    committed row is gone, or if the result has been written: nobody runs on after seeing it."""

    def git(*arguments: str) -> str:
        done = subprocess.run(
            ["git", *arguments], cwd=home, capture_output=True, check=True, text=True
        )
        return done.stdout.strip()

    top = git("rev-parse", "--show-toplevel")
    kept = [
        f":(exclude,top){(home / name).resolve().relative_to(Path(top).resolve())}"
        for name in ("rows.jsonl", "probes.json", "parameters", "RESULT.md")
    ]
    if (home / "RESULT.md").exists() or _committed(home / "RESULT.md") is not None:
        raise RefusedError("the result has been written, so nothing more is run")
    rows = home / "rows.jsonl"
    now = rows.read_bytes() if rows.exists() else b""
    if not now.startswith(_committed(rows) or b""):
        raise RefusedError("rows.jsonl has lost or changed rows that were committed")
    changed = git("status", "--porcelain", "--untracked-files=no", "--", ":(top)", *kept)
    if changed:
        raise RefusedError(f"these files differ from the commit:\n{changed}")
    return git("rev-parse", "HEAD")


def require_committed(path: Path) -> None:
    if not path.exists() or _committed(path) != path.read_bytes():
        raise RefusedError(f"commit {path.name} first")


def _listed(home: Path) -> dict[str, str]:
    lines = (home / "grids.sha256").read_text(encoding="ascii").splitlines()
    return {name: digest for digest, name in (line.split() for line in lines)}


def is_ground_of_the_plan(grids: Grids, home: Path = HOME) -> bool:
    beds = {digest for name, digest in _listed(home).items() if name.endswith("/bed.asc")}
    return sha256(to_grass_ascii(grids.bed, grids.dx)) in beds


def read_grids(run: Run, home: Path = HOME) -> Grids:
    """The grids that `scripts/runout_comparison_grids.py write` made, each checked.

    Where the stations are is not in the files and comes from `build`.
    """
    listed = _listed(home)
    found: dict[str, F64] = {}
    for field in FIELDS:
        name = f"{run.name}/{field}.asc"
        path = home / "grids" / name
        if not path.exists():
            raise RefusedError(f"no {name}: run scripts/runout_comparison_grids.py write")
        content = path.read_bytes()
        if sha256(content) != listed.get(name):
            raise RefusedError(f"{name} is not the grid whose checksum is in grids.sha256")
        found[field], dx = from_grass_ascii(content)
        if dx != run.dx:
            raise RefusedError(f"{name} has cells of {dx:g} m")
    return replace(
        build(run),
        bed=found["bed"],
        depth=found["depth"],
        speed_x=found["speed_x"],
        speed_y=found["speed_y"],
    )


# -- the ledger ------------------------------------------------------------------------------------


def read_rows(home: Path = HOME) -> list[dict[str, Any]]:
    path = home / "rows.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def add_row(row: Mapping[str, Any], home: Path = HOME) -> None:
    """Append one row. Nothing is ever changed or taken out."""
    with (home / "rows.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")


def rows_of(
    rows: Iterable[Mapping[str, Any]], program: str, version: str, *, timing: bool = False
) -> list[Mapping[str, Any]]:
    return [
        row
        for row in rows
        if row["program"] == program and row["version"] == version and row["timing"] is timing
    ]


def attempts_left(
    rows: Iterable[Mapping[str, Any]], run: str, program: str, version: str, **same: Any
) -> int:
    """How often a run may still be started: twice at most, and never after it has worked.

    `same`: other fields that make it the same run, such as `timing`.
    """
    past = [
        row
        for row in rows
        if (row["run"], row["program"], row["version"]) == (run, program, version)
        and all(row[key] == value for key, value in same.items())
    ]
    if any(row["status"] == Status.OK.value for row in past):
        return 0
    return max(0, ATTEMPTS - len(past))


def hours_used(rows: Iterable[Mapping[str, Any]], program: str, version: str) -> float:
    """Processor hours of every attempt; the clock's where the processor's are not known."""
    spent = 0.0
    for row in rows:
        if row["program"] == program and row["version"] == version:
            known = row["processor_s"] is not None
            spent += row["processor_s"] if known else row["clock_s"]
    return spent / 3600.0


def require_hours(rows: Iterable[Mapping[str, Any]], program: str, version: str) -> None:
    if hours_used(rows, program, version) >= HOURS_IN_ALL:
        raise RefusedError(f"{program} {version} has used its {HOURS_IN_ALL:g} core-hours")


def readings(rows: Iterable[Mapping[str, Any]], program: str, version: str) -> dict[str, Reading]:
    """What the reader gets: the last attempt of each run. A run without a row was not run."""
    out: dict[str, Reading] = {}
    for row in rows_of(rows, program, version):
        out[row["run"]] = Reading(Status(row["status"]), row["readings"], row["volume_error"])
    return out


def one_name(processor: str) -> str:
    """macOS and Linux call the same processor by different names."""
    return {"aarch64": "arm64", "amd64": "x86_64"}.get(processor.lower(), processor.lower())


def machine_id(home: Path = HOME) -> str:
    """A random name for this machine, kept in the ignored work folder. It tells nothing else."""
    path = home / "work" / "machine"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(uuid.uuid4().hex, encoding="ascii")
    return path.read_text(encoding="ascii")


def base_row(
    run: Run, program: str, version: str, plan: str, commit: str, home: Path = HOME
) -> dict[str, Any]:
    """The fields that every row has, for either program."""
    return {
        "run": run.name,
        "case": run.case.name,
        "cells_m": run.dx,
        "kind": run.kind,
        "program": program,
        "version": version,
        "note": NOTE,
        "timing": False,
        "plan_sha256": plan,
        "commit": commit,
        "processor": one_name(platform.machine()),
        "machine": machine_id(home),
        "steps": None,
        "processor_s": None,
        "readings": {},
        "volume_error": None,
        "log": None,
    }


# -- output on disk --------------------------------------------------------------------------------


def name_of_time(time_s: float) -> str:
    """`read_frames` of the reader turns it back into the same number."""
    return f"{time_s:.6f}".rstrip("0").rstrip(".")


def write_frame(folder: Path, frame: Frame, dx: float) -> None:
    fields = {"depth": frame.depth, "speed_x": frame.speed_x, "speed_y": frame.speed_y}
    for field, grid in fields.items():
        if grid is not None:
            path = folder / f"{field}_{name_of_time(frame.time_s)}.asc"
            path.write_bytes(to_grass_ascii(grid, dx))


def require_room(folder: Path, cells: int, end_s: float, grids: int = 3) -> None:
    """`grids` an output, at about 10 bytes a value."""
    needed = cells * (end_s / OUTPUT_EVERY_S + 1.0) * grids * 10 / 1e9
    free = shutil.disk_usage(folder).free / 1e9
    if free < needed + FREE_GB:
        raise RefusedError(f"{free:.1f} GB are free, and the raw grids may take {needed:.1f} GB")


def empty_folder(path: Path) -> Path:
    """A new folder. What an interrupted run left there is removed."""
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    return path


# -- serac's runner --------------------------------------------------------------------------------

STEP_LIMIT = 10_000_000
"""Never the reason to stop: the plan stops at the end time or at 4 hours."""
NO_COULOMB = 1e-9
NO_TURBULENCE = 1e12


def physics(case: Case) -> params.VoellmyParameters:
    """Section 3 of the plan. The volume, ice, band and shear strength do not act here."""
    return params.VoellmyParameters(
        release_volume_m3=1.0,
        ice_fraction=0.0,
        release_elevation_band_m=(0.0, 1.0),
        entrainment_coefficient=0.0,
        mu=case.mu or NO_COULOMB,
        xi_m_s2=NO_TURBULENCE if case.xi is None else case.xi,
    )


def settings(dx: float, end_s: float) -> params.SolverSettings:
    """Section 3 of the plan, every value written out, so that no default can move it."""
    return params.SolverSettings(
        resolution_m=dx,
        cfl=0.45,
        max_time_s=end_s,
        max_steps=STEP_LIMIT,
        dry_depth_m=0.02,
        min_dt_s=1e-4,
        max_velocity_m_s=120.0,
        window_refresh_steps=8,
        stop_when_dry=False,
        stop_kinetic_fraction=0.0,
    )


def solver_files() -> dict[str, str]:
    """The checksums of the solver that runs, whichever tree it was imported from."""
    folder = Path(solver.__file__).parent
    return {
        name: sha256((folder / name).read_bytes())
        for name in ("params.py", "solver.py", "solver_kernel.py")
    }


class _TimeUpError(Exception):
    pass


class Outputs:
    """Writes the grids of every output time while the solver runs.

    The solver's steps do not stop at those times, so a grid is taken straight between the two
    steps around it, as `on_output_times` of the reader does it.
    """

    def __init__(self, folder: Path, grids: Grids, end_s: float, limit_s: float) -> None:
        self.folder, self.dx, self.end_s = folder, grids.dx, end_s
        self.stop_at = time.monotonic() + limit_s
        self.last = Frame(0.0, grids.depth, grids.speed_x, grids.speed_y)
        self.count = 1
        write_frame(folder, self.last, self.dx)

    def __call__(self, t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        step = Frame(t, h.copy(), u, v)
        while self.count * OUTPUT_EVERY_S <= min(t, self.end_s) + 1e-9:
            at = self.count * OUTPUT_EVERY_S
            part = min(1.0, (at - self.last.time_s) / (t - self.last.time_s))
            write_frame(self.folder, between(self.last, step, at, part), self.dx)
            self.count += 1
        self.last = step
        if time.monotonic() > self.stop_at:
            raise _TimeUpError


@dataclass(frozen=True)
class Solved:
    status: Status
    steps: int | None
    processor_s: float
    clock_s: float
    flags: Mapping[str, Any]
    log: str | None = None


def solve(
    grids: Grids,
    case: Case,
    end_s: float,
    folder: Path | None,
    *,
    home: Path = HOME,
    limit_s: float = HOURS_FOR_ONE_RUN * 3600.0,
    compiled: bool = True,
) -> Solved:
    """Run serac once on `grids`. `folder` None: the timing run, with one output at the end.

    Refuses the ground of the plan, under any name, unless the plan is registered. The processor
    time is that of `VoellmySolver.run`; the compiled step is loaded before.
    """
    if is_ground_of_the_plan(grids, home):
        require_registered(home)
    everywhere = np.ones(grids.bed.shape, dtype=bool)
    engine = solver.VoellmySolver(
        bed=grids.bed,
        domain_mask=everywhere,
        outflow_mask=~everywhere,
        erodible_depth=np.zeros_like(grids.bed),
        parameters=physics(case),
        settings=settings(grids.dx, end_s),
        gravity=params.GRAVITY,
        compiled=compiled,
    )
    if compiled:
        from serac.models.runout import solver_kernel  # noqa: F401  (compiles when it is imported)
    observers = None if folder is None else [Outputs(folder, grids, end_s, limit_s)]
    clock, processor = time.monotonic(), time.process_time()

    def spent() -> tuple[float, float]:
        return time.process_time() - processor, time.monotonic() - clock

    try:
        result = engine.run(
            grids.depth,
            initial_hu=grids.depth * grids.speed_x,
            initial_hv=grids.depth * grids.speed_y,
            observers=observers,
        )
    except _TimeUpError:
        return Solved(Status.TIME_LIMIT, None, *spent(), {})
    except (OSError, MemoryError):
        raise  # the machine's fault, not a result
    except Exception:
        said = "".join(traceback.format_exc().splitlines(keepends=True)[-10:])
        return Solved(Status.CRASHED, None, *spent(), {}, without_home(said))
    used = spent()
    # The solver stops at `end_s` to the last bit or almost
    status = Status.OK if result.time_s >= end_s - TIME_SLACK_S else Status.CRASHED
    return Solved(status, result.steps, *used, result.flags.as_dict())


def without_home(text: str) -> str:
    """Rows are public, so no path of this machine goes into them."""
    root = comparison_cases.__file__.rpartition("/serac/models/")[0]
    text = text.replace(root, "src").replace(str(HOME), "reports/ravaflow_comparison")
    return re.sub(r"/(?:Users|home|root|private|tmp|var)/[^\s\"':,]*/", ".../", text)


def order_for_serac() -> list[Run]:
    """All runs but the probes, in which serac takes no part."""
    return [run for run in all_runs() if run.case.family != "P"]


def flags_of(solved: Solved) -> dict[str, Any]:
    return {k: v for k, v in solved.flags.items() if not (isinstance(v, float) and math.isnan(v))}


def times_known(own: Mapping[str, Any] | None, other: Mapping[str, Any] | None) -> bool:
    """Whether the two timing runs may be compared: both worked, on one machine, not emulated."""
    return (
        own is not None
        and other is not None
        and own["status"] == other["status"] == Status.OK.value
        and own["processor_s"] is not None
        and other["processor_s"] is not None
        and (own["machine"], own["processor"]) == (other["machine"], other["processor"])
    )
