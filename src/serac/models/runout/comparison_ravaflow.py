"""r.avaflow's side of the planned comparison: its parameters, its output, and what its probes say.

The rules are in `reports/ravaflow_comparison/PREREGISTRATION.md`, and that text wins over this
file. **Nothing here comes from r.avaflow's package, its source, its start scripts or a script that
its web page makes** (GNU GPL v3; serac is Apache-2.0). It was written from three public texts, read
on 31 December 2026:

* MANUAL: https://www.landslidemodels.org/r.avaflow/direct.php, the text of the page;
* PAPER: Mergili et al. 2025, doi:10.5194/gmd-18-9879-2025;
* GRASS: the manual pages `grass`, `r.in.ascii` and `g.region` of GRASS GIS 8.4.

r.avaflow was first run by serac on 31 December 2026, and one name was changed then (amendment 1 of
the plan). Every `Parameter` says whether its meaning is STATED
there or INFERRED here. Three things only the probes can settle, and the code stops without them:
what the turbulent friction value means, which time a grid has, and what an empty cell is.
An AI agent wrote it and no person has reviewed it.
"""

from __future__ import annotations

import json
import math
import re
import shlex
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.comparison_cases import (
    F64,
    OUTPUT_EVERY_S,
    PROBES,
    PUSH_M_S,
    Grids,
    Run,
    all_runs,
    build,
    from_grass_ascii,
    speed_from_rest,
    to_grass_ascii,
)
from serac.models.runout.comparison_reader import (
    SPEED_LIMIT,
    VOLUME_LIMIT,
    Frame,
    Reading,
    Status,
    Zeta,
    mean_speed,
    probes_say,
    read_run,
)
from serac.models.runout.comparison_run import one_name, sha256
from serac.models.runout.params import GRAVITY

PROGRAM = "r.avaflow.40G"
"""INFERRED: the name under which `g.extension` installs it. The manual also says `r.avaflow`."""
TIME_LIMIT_S = 4 * 3600
SETUP_FAILED = 90
"""Exit code of our own script when r.avaflow was not reached: no result, and no failed run."""
SPEED_SHOWN_FROM_M = 0.02
RELEASES = ("4.0G revision 7", "4.0G revision 6")
"""The second is the fallback of section 6 and needs `AMENDMENT_FALLBACK` in the plan."""
AMENDMENT_FALLBACK = "Amendment: revision 6 of r.avaflow is run."
CONTAINER = "serac-ravaflow"
GRIDS_AN_OUTPUT = 12
"""A guess for the disk: depth, change of the bed, a table of points, and GRASS's own copies."""
PROBE_XI = 500.0
FAMILIES_IN_ORDER = "ABFCDGH"


class UndecidedError(RuntimeError):
    """A probe has to decide this first, or has decided to stop."""


# -- parameters ------------------------------------------------------------------------------------


class Known(StrEnum):
    STATED = "stated"
    INFERRED = "INFERRED"


@dataclass(frozen=True)
class Parameter:
    name: str
    value: str
    known: Known
    why: str

    @property
    def argument(self) -> str:
        return f"{self.name}={self.value}" if self.value else self.name


def probe_value(zeta: Zeta) -> float:
    """What P1 and P2 are given: 500, and when they are repeated the value that then means 500."""
    return PROBE_XI if zeta is Zeta.XI else PROBE_XI / GRAVITY


def third_value(run: Run, zeta: Zeta | None) -> float:
    """The third friction value, as r.avaflow gets it: negative for turbulent, 0 for none.

    `zeta` is what the probes decided; only a probe may do without. For a probe it says which
    reading its value is made for: None or `XI` is the first round.
    """
    if run.case.xi is None:
        return 0.0
    if run.case.family == "P":
        return -probe_value(zeta or Zeta.XI)
    if zeta is None:
        raise UndecidedError(f"{run.name}: P1 and P2 must say first what the friction value means")
    return -(run.case.xi if zeta is Zeta.XI else run.case.xi / GRAVITY)


def prefix_of(run: Run) -> str:
    """Letters and digits only: the manual allows no special characters."""
    return run.name.replace("-", "")


def wants_speeds(run: Run) -> bool:
    """Flag `a`: A, S and the probes only (section 6 of the plan)."""
    return run.case.family in ("A", "P") or run.kind == "S"


def parameters(run: Run, zeta: Zeta | None, *, timing: bool = False) -> list[Parameter]:
    """Section 3 of the plan as r.avaflow's options. `timing`: one output, at the end."""
    said, meant = Known.STATED, Known.INFERRED
    angle = f"{math.degrees(math.atan(run.case.mu)):.8g}"
    third = third_value(run, zeta)
    grids = build(run)
    out = [
        Parameter(
            "-e",
            "",
            said,
            "'Model execution' only, in its own list of options. With neither this nor -v it also "
            "draws pictures, and ends with an error where R is missing",
        ),
        Parameter("prefix", prefix_of(run), said, "letters and digits only"),
        Parameter("cellsize", f"{run.dx}", said, "m; else taken from the elevation map"),
        Parameter("phases", "1", said, "single-phase model"),
        Parameter("ctopo", "0", said, "heights and velocities 'in vertical direction'"),
        Parameter("elevation", "bed", said, "the ground under the flow, m"),
        Parameter(
            "hrelease",
            "depth",
            meant,
            "release height, m; 0 and not empty where dry. The manual names hrelease1 for one "
            "phase, and revision 7 refuses that. This name is in its own list of options",
        ),
        Parameter(
            "friction",
            f"{angle},{angle},{third:.8g}",
            meant,
            "internal angle, basal angle, third value. The manual prints nine values for three "
            "phases, by kind (three internal, three basal, three others); three for one phase is "
            "read from which fields the page shows. The first two are equal here, so their order "
            "does not matter. Degrees are stated; the unit of the third value is not (P1, P2)",
        ),
        Parameter("gravity", f"{GRAVITY}", said, "m/s2"),
        Parameter("cohesion", "0", meant, "one value for one phase"),
        Parameter("deformation", "1", meant, "full deformation; one value for one phase"),
        Parameter("ambient", "0", said, "no air drag"),
        Parameter("shearing", "0", said, "no loss through shearing"),
        Parameter("fragmentation", "0,0", said, "none"),
        Parameter("clayers", "0", said, "no layers"),
        Parameter("cdispersion", "0", said, "none"),
        Parameter("csurface", "0", said, "no balancing at water surfaces"),
        Parameter("centrainment", "0", said, "none"),
        Parameter("cstopping", "0", said, "none"),
        Parameter("cmelt", "0", said, "none"),
        Parameter("limiter", "1", meant, "minmod: the first of the four that the manual lists"),
        Parameter(
            "cfl",
            "0.4,0.001",
            said,
            "its default; the second is the step, s, if the criterion does not apply",
        ),
        Parameter(
            "thresholds",
            f"0.1,10000,10000,{SPEED_SHOWN_FROM_M},0.000001",
            meant,
            "the fourth is 'for the display of velocities and the computation of maximum "
            "velocities'; whether that maximum sets the time step is not said. Its default, 1 m, "
            "could blank speeds that are read, so it is serac's dry depth. The others are defaults",
        ),
        Parameter(
            "time",
            f"{run.end_s if timing else OUTPUT_EVERY_S:g},{run.end_s:g}",
            said,
            "interval of the output and end, s. Whether a step stops there is not said (P3)",
        ),
    ]
    if grids.speed_x.any() or grids.speed_y.any():
        out += [
            Parameter("vinx1", "speed_x", meant, "m/s; x is taken to be east (P4)"),
            Parameter("viny1", "speed_y", meant, "m/s; y is taken to be north (P4)"),
        ]
    if wants_speeds(run) and not timing:
        out.append(Parameter("-a", "", said, "also write grids of speed"))
    return out


LEFT_AT_DEFAULT = {
    "density": "no effect expected: one phase, no air drag, no entrainment",
    "slomo": "1, the model for fast flows",
    "viscosity": "used by the slow-flow models only",
    "slidepar, tslide": "no block sliding without the map tslide",
    "drag, virtualmass, transformation, melting": "act between phases, or are switched off",
    "entrainment, tstop": "their switches are 0",
    "indir": "recommended by the manual; our grids are already GRASS maps when it starts",
    "flags k, m, t": "not given: no kept maps, one run, no waves",
    "flag v": "not given: no pictures. It is active if -e is not given either, so -e is",
}
"""What the command does not name, and why. INFERRED, all of it."""


def command(run: Run, zeta: Zeta | None, *, timing: bool = False) -> list[str]:
    return [PROGRAM, *(p.argument for p in parameters(run, zeta, timing=timing))]


# -- the work folder -------------------------------------------------------------------------------


def scripts(run: Run, zeta: Zeta | None, *, timing: bool = False) -> dict[str, str]:
    """Our own two shell scripts, from the manual pages of GRASS.

    The first makes an empty project with plain XY coordinates and enters it. The second reads the
    grids, sets the region and starts r.avaflow, with the shell's own count of processor time
    before and after.
    """
    fields = ["bed", "depth"]
    if any(p.name == "vinx1" for p in parameters(run, zeta, timing=timing)):
        fields += ["speed_x", "speed_y"]
    stop = f" || exit {SETUP_FAILED}"
    imports = [
        f"r.in.ascii input=/work/in/{name}.asc output={name} type=DCELL{stop}" for name in fields
    ]
    argv = shlex.join(command(run, zeta, timing=timing))
    outer = [
        "#!/bin/sh",
        "# Written by serac (scripts/runout_comparison_run.py).",
        f"cd /work{stop}",
        f"grass -c XY -e /work/grass{stop}",
        "exec grass /work/grass/PERMANENT --exec sh /work/inside.sh",
    ]
    inner = [
        "#!/bin/sh",
        "# Written by serac (scripts/runout_comparison_run.py).",
        f"cd /work{stop}",
        f"command -v {PROGRAM} > /dev/null{stop}",
        *imports,
        f"g.region -s raster=bed{stop}",
        "uname -m > processor.txt",
        "times > before.txt",
        f"timeout -k 60 {TIME_LIMIT_S} {argv} > run.log 2>&1",
        "code=$?",
        "times > after.txt",
        "echo $code > exit.txt",
    ]
    return {"run.sh": "\n".join(outer) + "\n", "inside.sh": "\n".join(inner) + "\n"}


def write_work(
    run: Run, grids: Grids, folder: Path, zeta: Zeta | None, *, timing: bool = False
) -> None:
    """Everything that the container needs, in an empty folder."""
    (folder / "in").mkdir()
    for field in ("bed", "depth", "speed_x", "speed_y"):
        content = to_grass_ascii(getattr(grids, field), grids.dx)
        (folder / "in" / f"{field}.asc").write_bytes(content)
    for name, text in scripts(run, zeta, timing=timing).items():
        (folder / name).write_text(text, encoding="ascii")


def container_command(image: str, folder: Path) -> list[str]:
    """No network, one folder, the image's own ordinary user, and bounds on a shared machine."""
    mount = f"{folder.resolve()}:/work"
    options = [
        "--rm",
        "--init",
        "--name",
        CONTAINER,
        "--network",
        "none",
        "--cpus",
        "2",
        "--memory",
        "4g",
        "-v",
        mount,
        "-w",
        "/work",
    ]
    return ["docker", "run", *options, image, "nice", "-n", "19", "sh", "/work/run.sh"]


@dataclass(frozen=True)
class Ended:
    """What our own script noted about one start of r.avaflow."""

    status: Status
    processor_s: float | None
    processor: str
    log: str


def shell_seconds(times: str) -> float:
    """The second line of the shell's `times`: user and system time of what it has started."""
    found = re.findall(r"(\d+)m([\d.]+)s", times)
    if len(found) != 4:
        raise ValueError(f"cannot read the times of the shell: {times!r}")
    return sum(60.0 * float(m) + float(s) for m, s in found[2:])


def machine_fault(folder: Path, clock_s: float) -> str | None:
    """Why this end says nothing about r.avaflow: killed long before the limit, or a full machine.

    serac's runner treats the same faults alike. If only a part of r.avaflow is killed and it then
    ends with another code, this does not see it.
    """
    if int((folder / "exit.txt").read_text()) == 137 and clock_s < TIME_LIMIT_S:
        return "it was killed before the time limit, probably for lack of memory"
    log = (folder / "run.log").read_text(encoding="utf-8", errors="replace")
    for words in ("No space left on device", "Cannot allocate memory"):
        if words in log:
            return words
    return None


def ended(folder: Path) -> Ended:
    code = int((folder / "exit.txt").read_text())
    before, after = ((folder / f"{n}.txt").read_text() for n in ("before", "after"))
    # A program that was killed may be missing from the shell's count
    killed = code in (124, 137)
    status = Status.TIME_LIMIT if killed else Status.OK if code == 0 else Status.CRASHED
    log = (folder / "run.log").read_text(encoding="utf-8", errors="replace").splitlines()
    return Ended(
        status,
        None if killed else round(shell_seconds(after) - shell_seconds(before), 3),
        one_name((folder / "processor.txt").read_text().strip()),
        "\n".join(log[-10:]),
    )


# -- reading its output ----------------------------------------------------------------------------


class TimeOf(StrEnum):
    """Which time a grid carries."""

    SUMMARY = "the time in the summary file (tsum)"
    NOMINAL = "the output time that was asked for"


class Empty(StrEnum):
    NONE = "no empty cells were seen"
    DRY = "an empty cell is dry ground"


def read_ascii(path: Path, grids: Grids) -> F64:
    """A grid of r.avaflow, in GRASS's or in Esri's form, on the cells it was given.

    The manual says 'ascii rasters' and not which. An empty cell is NaN.
    """
    content = path.read_bytes()
    if re.match(rb"\s*ncols", content, re.I):
        grid, dx, corner = _from_esri(content.decode("ascii"))
    else:
        grid, dx = from_grass_ascii(content)
        west = re.search(rb"^\s*west:\s*(\S+)", content, re.M | re.I)
        south = re.search(rb"^\s*south:\s*(\S+)", content, re.M | re.I)
        assert west is not None and south is not None
        corner = (float(west[1]), float(south[1]))
    if grid.shape != grids.bed.shape or not math.isclose(dx, grids.dx):
        raise ValueError(f"{path.name}: {grid.shape} cells of {dx:g} m, not those that were given")
    if max(abs(c) for c in corner) > 1e-3 * dx:
        raise ValueError(f"{path.name}: its corner is at {corner}, not at (0, 0)")
    return grid


def _from_esri(text: str) -> tuple[F64, float, tuple[float, float]]:
    lines = text.splitlines()
    head: dict[str, float] = {}
    while lines and re.match(r"\s*(?!nan\b)[a-z_]+\s", lines[0], re.I):
        key, value = lines.pop(0).split()
        head[key.lower()] = float(value)
    grid = np.array([[float(v) for v in line.split()] for line in lines if line.strip()])
    if grid.shape != (int(head["nrows"]), int(head["ncols"])):
        raise ValueError(f"the header says {head}, the grid is {grid.shape}")
    dx = head["cellsize"]
    if "nodata_value" in head:
        grid = np.where(grid == head["nodata_value"], math.nan, grid)
    # r.avaflow writes the corner of the grid under the name of the first cell's centre: seen in its
    # probes, whose bed came out equal in every cell. `Output.require_same_ground` looks each time
    x, y = (
        head[f"{a}llcorner"]
        if f"{a}llcorner" in head
        else min(head[f"{a}llcenter"], head[f"{a}llcenter"] - dx / 2.0, key=abs)
        for a in ("x", "y")
    )
    return grid[::-1].astype(np.float64), dx, (x, y)


def speeds_from(depth: F64, down_the_rows: F64, along_the_rows: F64) -> tuple[F64, F64]:
    """Speeds east and north, from the grids `vflowx` and `vflowy`.

    The manual calls these 'flow velocity in x direction' and 'in y direction', in m/s. Its probes
    show (amendment 3 of the plan): both hold depth times speed, x points south and y east. The
    speeds that go in, `vinx1` and `viny1`, do point east and north. An empty cell stays empty.
    """
    wet = depth > SPEED_SHOWN_FROM_M
    safe = np.where(wet, depth, 1.0)
    east, north = (
        np.where(wet | np.isnan(flux), flux / safe, 0.0)
        for flux in (along_the_rows, -down_the_rows)
    )
    return east, north


@dataclass(frozen=True)
class Output:
    """The grids of one run on disk, by the number in their names."""

    run: Run
    folder: Path

    @property
    def files(self) -> Path:
        return self.folder / f"{prefix_of(self.run)}_results"

    def _grids(self, what: str) -> dict[int, Path]:
        stem = f"{prefix_of(self.run)}_{what}"
        out: dict[int, Path] = {}
        for path in sorted((self.files / f"{prefix_of(self.run)}_ascii").glob(f"{stem}*.asc")):
            number = path.name.removeprefix(stem).removesuffix(".asc")
            if number.isdecimal():  # not `_max` or `_fin`
                if int(number) in out:
                    raise ValueError(f"{path.name}: two grids have the number {int(number)}")
                out[int(number)] = path
        return out

    def require_same_ground(self, grids: Grids) -> None:
        """Its copy of the bed is the one that it was given, cell by cell, to three decimals."""
        prefix = prefix_of(self.run)
        bed = read_ascii(self.files / f"{prefix}_ascii" / f"{prefix}_elev.asc", grids)
        if not np.allclose(bed, grids.bed, rtol=0.0, atol=2e-3):
            raise ValueError(f"{self.run.name}: its cells do not lie where the given ones do")

    def numbers(self) -> list[int]:
        """The numbers of the outputs, which must have no hole.

        The manual says that the number of the phase stands before that of the output. In a run
        with one phase none is expected; if there is one, the numbers have a hole and this stops.
        """
        found = sorted(self._grids("hflow"))
        if found and (found[0] > 1 or found != list(range(found[0], found[-1] + 1))):
            raise ValueError(f"{self.run.name}: the outputs are numbered {found[:3]} ...")
        return found

    def summary_times(self) -> dict[int, float]:
        """`tsum` for each `nout`; empty if there is no such table.

        The manual names the columns, not the layout of the file, and says that a number at the end
        of a header is that of the phase. The start needs no row.
        """
        rows = self._summary("tsum")
        return ({0: 0.0} | rows) if rows else {}

    def internal_steps(self) -> int | None:
        """`nsum` of the last row, the number of its own time steps. None if it cannot be read."""
        rows = self._summary("nsum")
        return int(rows[max(rows)]) if rows else None

    def _summary(self, wanted: str) -> dict[int, float]:
        prefix = prefix_of(self.run)
        path = self.files / f"{prefix}_files" / f"{prefix}_summary.txt"
        if not path.exists():
            return {}
        out: dict[int, float] = {}
        head: list[str] = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            row = line.split()
            names = [re.sub(r"\d+$", "", cell) for cell in row]
            if {"nout", wanted} <= set(names):
                head = names
            elif head and len(row) == len(head) and row[head.index("nout")].isdecimal():
                try:
                    out[int(row[head.index("nout")])] = float(row[head.index(wanted)])
                except ValueError:
                    return {}
        return out

    def frames(self, grids: Grids, time_of: TimeOf, empty: Empty) -> Iterator[Frame]:
        """In order of time, as the reader of both programs wants them.

        With `Empty.NONE` an empty cell stays NaN, and the reader calls the run a crash. With
        `Empty.DRY` it is 0, but an empty speed only where there is no water to speak of.
        """
        self.require_same_ground(grids)
        depths, x, y = (self._grids(what) for what in ("hflow", "vflowx", "vflowy"))
        times = self.summary_times() if time_of is TimeOf.SUMMARY else {}
        before = -1.0
        for number in self.numbers():
            if time_of is TimeOf.SUMMARY and number not in times:
                raise ValueError(f"{self.run.name}: output {number} is not in the summary")
            time_s = times[number] if times else number * OUTPUT_EVERY_S
            if time_s == before:
                continue  # one long step passed two output times: the same moment twice
            before = time_s
            depth = read_ascii(depths[number], grids)
            speeds: list[F64 | None] = [None, None]
            if number in x and number in y:
                speeds = list(
                    speeds_from(depth, *(read_ascii(files[number], grids) for files in (x, y)))
                )
            if empty is Empty.DRY:
                depth = np.where(np.isnan(depth), 0.0, depth)
                dry = depth <= SPEED_SHOWN_FROM_M
                speeds = [
                    None if s is None else np.where(np.isnan(s) & dry, 0.0, s) for s in speeds
                ]
            yield Frame(time_s, depth, *speeds)

    def worked(self, grids: Grids, empty: Empty | None = None) -> bool:
        """Whether there is an output after the start, whole and with the right volume.

        Its times are not looked at, so it serves the timing run too. `empty` None: a probe, where
        nobody knows yet what an empty cell is.
        """
        numbers = self.numbers()
        if not numbers:
            return False
        depth = read_ascii(self._grids("hflow")[numbers[-1]], grids)
        if empty is not Empty.DRY and empty is not None and np.isnan(depth).any():
            return False
        depth = np.where(np.isnan(depth), 0.0, depth)
        kept = abs(float(depth.sum()) / float(grids.depth.sum()) - 1.0) <= VOLUME_LIMIT
        moved = numbers[-1] > 0 and not np.allclose(depth, grids.depth, atol=1e-5)
        return kept and moved

    def echo(self) -> str:
        """The parameters as r.avaflow repeats them."""
        name = f"{prefix_of(self.run)}_paramcomm.txt"
        path = self.files / f"{prefix_of(self.run)}_files" / name
        return path.read_text(encoding="utf-8", errors="replace")


# -- what the probes decide ------------------------------------------------------------------------

IMPLIED_WITHIN_S = 0.25
"""P3 speeds up by 0.78 m/s each second, so its speed is a clock. 0.25 s is 2.5 % of the first
reading of A2, half its limit; the 0.7 % that the slope may take off is 0.14 s at 20 s."""
CLOCK_FROM_S = 4.0
PROBE_RUNS = tuple(run for run in all_runs() if run.case.family == "P")
AMENDMENT_EMPTY = "Amendment: an empty cell in r.avaflow's grids is dry ground."
"""The words the plan must hold before a case is run, if the probes show empty cells (section 5)."""


@dataclass(frozen=True)
class Decision:
    """What the probes decided. `stop`: they fit no reading, and why."""

    stop: str | None = None
    repeat: bool = False
    """P1 and P2 are to be run again with the value of the second reading."""
    zeta: Zeta | None = None
    time_of: TimeOf | None = None
    empty: Empty | None = None
    seen: Mapping[str, float | None] | None = None
    made_with: Mapping[str, str] | None = None
    """The plan, image, release and translation of the probes. Cases need the last three alike."""

    @property
    def final(self) -> bool:
        return self.stop is None and not self.repeat

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @staticmethod
    def from_json(text: str) -> Decision:
        found: dict[str, Any] = json.loads(text)
        kinds = {"zeta": Zeta, "time_of": TimeOf, "empty": Empty}
        for key, kind in kinds.items():
            found[key] = None if found[key] is None else kind(found[key])
        return Decision(**found)


def decided(decision: Decision | None, plan: str) -> tuple[Zeta, TimeOf, Empty]:
    """The three readings, or `UndecidedError`: no case may run before the probes have decided."""
    if decision is None:
        raise UndecidedError("the probes have not been run and decided")
    if decision.stop is not None:
        raise UndecidedError(f"the probes said stop: {decision.stop}")
    if decision.repeat:
        raise UndecidedError("P1 and P2 must be repeated with the other friction value")
    zeta, time_of, empty = decision.zeta, decision.time_of, decision.empty
    if zeta is None or time_of is None or empty is None:
        raise UndecidedError("the decision of the probes is not complete")
    if empty is Empty.DRY and AMENDMENT_EMPTY not in " ".join(plan.split()):
        raise UndecidedError(f"the plan lacks the words: {AMENDMENT_EMPTY}")
    return zeta, time_of, empty


def translation() -> str:
    """One checksum of everything that r.avaflow is told, for every run and either reading."""
    told = [
        scripts(run, zeta, timing=timing)
        for run in all_runs()
        for zeta in Zeta
        for timing in (False, True)
    ]
    return sha256(json.dumps(told, sort_keys=True).encode())


def which_empty(outputs: Mapping[str, Output]) -> Empty | None:
    """Whether the probes hold empty cells, and whether 'dry ground' fits them all.

    It fits if the volume is right without them, within 2 %, and no speed is empty where there is
    water. None: it does not fit.
    """
    seen = False
    for output in outputs.values():
        grids = build(output.run)
        for frame in output.frames(grids, TimeOf.NOMINAL, Empty.NONE):
            if frame.speed_x is None or frame.speed_y is None:
                return None  # speeds were asked for
            blank = np.isnan(frame.depth)
            wet = ~blank & (frame.depth > SPEED_SHOWN_FROM_M)
            no_speed = np.isnan(frame.speed_x) | np.isnan(frame.speed_y)
            if blank.any() or no_speed.any():
                seen = True
                volume = float(np.nansum(frame.depth)) / float(grids.depth.sum())
                if abs(volume - 1.0) > VOLUME_LIMIT or (no_speed & wet).any():
                    return None
    return Empty.DRY if seen else Empty.NONE


def which_time(p3: Output, empty: Empty) -> TimeOf | None:
    """Which clock agrees with the speed of P3, whose exact speed is proportional to time.

    If both do, the summary's: it is what r.avaflow itself says. None: neither.
    """
    grids, per_second = build(p3.run), _p3_speed(1.0)
    shown: list[tuple[int, float]] = [
        (round(frame.time_s / OUTPUT_EVERY_S), mean_speed(p3.run, grids, frame) / per_second)
        for frame in p3.frames(grids, TimeOf.NOMINAL, empty)
        if frame.time_s >= CLOCK_FROM_S
    ]
    if not shown:
        return None
    summary = p3.summary_times()
    clocks = {
        TimeOf.SUMMARY: [summary.get(number, math.nan) for number, _ in shown],
        TimeOf.NOMINAL: [number * OUTPUT_EVERY_S for number, _ in shown],
    }
    for time_of, times in clocks.items():
        off = [abs(t - implied) for t, (_, implied) in zip(times, shown, strict=True)]
        if all(o <= IMPLIED_WITHIN_S for o in off):
            return time_of
    return None


def _p3_speed(t: float) -> float:
    case = PROBES["P3"]
    return speed_from_rest(t, case.slope, case.depth_m, case.mu, None)


def water_velocity(grids: Grids, frame: Frame) -> tuple[float, float]:
    """The speed of all the water together, east and north, m/s."""
    assert frame.speed_x is not None and frame.speed_y is not None
    here = grids.channel
    h = frame.depth[here]
    east, north = (float((h * s[here]).sum() / h.sum()) for s in (frame.speed_x, frame.speed_y))
    return east, north


def _speeds_point_the_right_way(output: Output, time_of: TimeOf, empty: Empty) -> bool:
    """P4 again: without friction on level ground the water as a whole keeps its 10 m/s.

    Its movement tests the speeds that go in; this tests the ones that come out, which are read
    in the slanting channels.
    """
    grids = build(output.run)
    *_, last = output.frames(grids, time_of, empty)
    east, north = water_velocity(grids, last)
    goal = (PUSH_M_S, 0.0) if output.run.kind == "east" else (0.0, PUSH_M_S)
    return math.hypot(east - goal[0], north - goal[1]) <= SPEED_LIMIT * PUSH_M_S


def decide(outputs: Mapping[str, Output], entered: Zeta) -> Decision:
    """Which reading each probe supports, and stop where it fits none.

    `outputs`: the five runs of the probes by name, P1 and P2 of the round that `entered` names.
    """
    missing = [run.name for run in PROBE_RUNS if run.name not in outputs]
    if missing:
        return Decision(stop=f"no output of {', '.join(missing)}")
    silent = [name for name, output in outputs.items() if not output.numbers()]
    if silent:
        return Decision(stop=f"no grids of {', '.join(silent)}")
    empty = which_empty(outputs)
    if empty is None:
        return Decision(stop="empty cells, or missing grids of speed, that 'dry ground' cannot fit")
    time_of = which_time(outputs["P3-60m"], empty)
    if time_of is None:
        return Decision(stop="P3: its speed fits neither clock (δ, g, or the time)", empty=empty)
    found: dict[str, Reading] = {}
    for name, output in outputs.items():
        grids = build(output.run)
        found[name] = read_run(output.run, grids, output.frames(grids, time_of, empty))
    seen = {f"{n} {k}": v for n, reading in found.items() for k, v in reading.values.items()}
    seen |= {f"{n} volume_error": reading.volume_error for n, reading in found.items()}
    failed = [f"{n} ({r.status.value})" for n, r in found.items() if r.status is not Status.OK]

    def stop(why: str) -> Decision:
        return Decision(stop=why, time_of=time_of, empty=empty, seen=seen)

    if failed:
        return stop(f"failed: {', '.join(failed)}")
    for name in ("P4-east-60m", "P4-north-60m"):
        if not _speeds_point_the_right_way(outputs[name], time_of, empty):
            return stop(f"{name}: the speeds that come out do not have the direction that went in")
    zeta = probes_say(found, probe_value(entered))
    if zeta is None:
        return stop("P1 to P4 do not all fit one reading within 5 %")
    if zeta is not entered:
        if entered is not Zeta.XI:
            return stop("P1 and P2 say one thing at the first value and another at the second")
        return Decision(repeat=True, zeta=zeta, time_of=time_of, empty=empty, seen=seen)
    return Decision(zeta=zeta, time_of=time_of, empty=empty, seen=seen)


def order_for_ravaflow() -> list[Run]:
    """A, B, F, C, D, G, H, and in each the coarse cells first (section 6 of the plan)."""
    runs = [run for run in all_runs() if run.case.family != "P"]
    return sorted(runs, key=lambda run: (FAMILIES_IN_ORDER.index(run.case.family), -run.dx))
