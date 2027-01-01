"""What starts the two solvers in the planned comparison with r.avaflow.

**No case and no probe of the plan is run here, with either solver.** serac runs on a tiny bed that
is not in the plan. The output "of r.avaflow" is written by formulas in this file: r.avaflow has
never been run by serac, and what its files look like is read from its manual.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from serac.models.runout import comparison_ravaflow as rav
from serac.models.runout import comparison_run as own
from serac.models.runout.comparison_cases import (
    CASES,
    PROBES,
    Case,
    Grids,
    Run,
    all_runs,
    build,
    speed_from_rest,
    to_grass_ascii,
)
from serac.models.runout.comparison_ravaflow import Empty, TimeOf
from serac.models.runout.comparison_reader import (
    Frame,
    Status,
    Verdict,
    Zeta,
    judge,
    mean_speed,
    on_output_times,
    read_frames,
    read_run,
)
from serac.models.runout.params import GRAVITY
from serac.models.runout.solver import VoellmySolver

REPO = Path(__file__).resolve().parents[3]
if str(REPO / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO / "scripts"))

import runout_comparison_run as script  # noqa: E402

PLAN = own.HOME / "PREREGISTRATION.md"

TOY = Case("toy", "P", (60,), (), 0.02, 500.0, ("",), (9.0,), slope=0.1, depth_m=3.0)
"""Not in the plan: 40 x 12 cells, 9 s."""


def toy_grids() -> Grids:
    x, y = np.meshgrid((np.arange(40) + 0.5) * 60.0, (np.arange(12) + 0.5) * 60.0)
    depth = np.where((x > 600.0) & (x < 1500.0) & (y > 120.0) & (y < 600.0), 3.0, 0.0)
    everywhere = np.ones(x.shape, dtype=bool)
    speed = np.where(depth > 0.0, 2.0, 0.0)
    return Grids(60.0, (2400.0 - x) * 0.1, depth, speed, -speed / 2.0, x, y, everywhere)


@pytest.fixture
def no_solver(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whatever slips through the lock must not run, here least of all."""

    def never(*_: object, **__: object) -> None:
        raise AssertionError("a solver was started")

    monkeypatch.setattr(VoellmySolver, "run", never)
    monkeypatch.setattr(script, "start", never)


# -- the lock --------------------------------------------------------------------------------------


def git(folder: Path, *arguments: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *who, *arguments], cwd=folder, check=True, capture_output=True)


def home_with(tmp_path: Path, plan: str) -> Path:
    home = tmp_path / "reports" / "ravaflow_comparison"
    home.mkdir(parents=True)
    (home / "PREREGISTRATION.md").write_text(plan)
    (home / "grids.sha256").write_bytes((own.HOME / "grids.sha256").read_bytes())
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "x")
    return home


def pin(home: Path) -> None:
    digest = own.sha256((home / "PREREGISTRATION.md").read_bytes())
    (home / "PREREGISTRATION.sha256").write_text(f"{digest}  PREREGISTRATION.md\n")


def test_the_plan_is_pinned_if_and_only_if_it_is_registered() -> None:
    pinned = own.HOME / "PREREGISTRATION.sha256"
    if b"**Status: REGISTERED" in PLAN.read_bytes():
        assert own.require_registered() == pinned.read_text().split()[0]
    else:
        assert not pinned.exists()
        assert not (own.HOME / "rows.jsonl").exists() and not (own.HOME / "probes.json").exists()
        with pytest.raises(own.RefusedError, match="does not say REGISTERED"):
            own.require_registered()


def test_each_part_of_the_lock_is_needed(tmp_path: Path) -> None:
    home = home_with(tmp_path, "# plan\n\n**Status: PROPOSED.** Once REGISTERED, it runs.\n")
    pin(home)
    with pytest.raises(own.RefusedError, match="does not say REGISTERED"):
        own.require_registered(home)
    plan = home / "PREREGISTRATION.md"
    plan.write_text("# plan\n\n**Status: REGISTERED.**\n")
    with pytest.raises(own.RefusedError, match="is not the one whose hash"):
        own.require_registered(home)
    (home / "PREREGISTRATION.sha256").unlink()
    with pytest.raises(own.RefusedError, match="not pinned"):
        own.require_registered(home)
    pin(home)
    with pytest.raises(own.RefusedError, match="not committed"):
        own.require_registered(home)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "registered")
    assert own.require_registered(home) == own.sha256(plan.read_bytes())
    plan.write_text("# plan\n\n**Status: REGISTERED.** One word more.\n")
    with pytest.raises(own.RefusedError, match="is not the one whose hash"):
        own.require_registered(home)
    plan.write_text("**Status: REGISTERED.**\n**Status: PROPOSED.**\n")
    with pytest.raises(own.RefusedError, match="does not say REGISTERED"):
        own.require_registered(home)


def test_a_changed_program_does_not_run_and_new_rows_do_not_matter(tmp_path: Path) -> None:
    home = home_with(tmp_path, "x")
    code = tmp_path / "solver.py"
    code.write_text("a = 1\n")
    (home / "rows.jsonl").write_text("")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "y")
    assert len(own.require_clean_tree(home)) == 40
    (home / "rows.jsonl").write_text("{}\n")
    own.require_clean_tree(home)
    code.write_text("a = 2\n")
    with pytest.raises(own.RefusedError, match=r"solver\.py"):
        own.require_clean_tree(home)


@pytest.mark.usefixtures("no_solver")
@pytest.mark.parametrize(
    "arguments",
    [
        ["serac", "A1-60m"],
        ["serac", "--all"],
        ["serac", "--timing"],
        ["serac", "--all", "--solver", "HEAD"],
        ["probes", "--container", "x"],
        ["decide", "--echo-read"],
        ["ravaflow", "--all", "--container", "x"],
        ["ravaflow", "--timing", "--container", "x"],
        ["result"],
    ],
)
def test_no_step_works_before_registration(
    arguments: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(script, "HOME", home_with(tmp_path, "**Status: PROPOSED.**\n"))
    assert script.main(arguments) == 2
    assert "does not say REGISTERED" in capsys.readouterr().err


@pytest.mark.usefixtures("no_solver")
@pytest.mark.parametrize("run", [Run(CASES["F"], 60, ""), Run(PROBES["P4"], 60, "east")])
def test_the_ground_of_the_plan_is_known_under_any_name(run: Run, tmp_path: Path) -> None:
    home = home_with(tmp_path, "**Status: PROPOSED.**\n")
    assert own.is_ground_of_the_plan(build(run), home)
    assert not own.is_ground_of_the_plan(toy_grids(), home)
    with pytest.raises(own.RefusedError, match="does not say REGISTERED"):
        own.solve(build(run), TOY, 2.0, None, home=home)


def test_ravaflow_needs_the_flag_that_the_container_exists() -> None:
    for step in ("probes", "ravaflow"):
        with pytest.raises(SystemExit):
            script.main([step])


def test_grids_from_disk_are_checked(tmp_path: Path) -> None:
    home, run = home_with(tmp_path, "x"), Run(CASES["F"], 60, "")
    with pytest.raises(own.RefusedError, match="write"):
        own.read_grids(run, home)
    folder = home / "grids" / run.name
    folder.mkdir(parents=True)
    built = build(run)
    for field in own.FIELDS:
        (folder / f"{field}.asc").write_bytes(to_grass_ascii(getattr(built, field), 60.0))
    found = own.read_grids(run, home)
    assert np.allclose(found.depth, built.depth, atol=1e-6)
    assert np.array_equal(found.channel, built.channel)
    path = folder / "depth.asc"
    path.write_bytes(path.read_bytes().replace(b"10.000000", b"10.100000", 1))
    with pytest.raises(own.RefusedError, match="not the grid whose checksum"):
        own.read_grids(run, home)


# -- serac on a tiny bed ---------------------------------------------------------------------------


@pytest.mark.parametrize("compiled", [False, True])
def test_the_runner_writes_what_the_solver_did(tmp_path: Path, compiled: bool) -> None:
    grids = toy_grids()
    done = own.solve(grids, TOY, 9.0, tmp_path, compiled=compiled)
    assert done.status is Status.OK and done.steps is not None and done.steps > 2
    found = list(read_frames(tmp_path))
    assert [frame.time_s for frame in found] == [0.0, 2.0, 4.0, 6.0, 8.0]
    steps = [Frame(0.0, grids.depth, grids.speed_x, grids.speed_y)]
    everywhere = np.ones(grids.bed.shape, dtype=bool)
    VoellmySolver(
        bed=grids.bed,
        domain_mask=everywhere,
        outflow_mask=~everywhere,
        erodible_depth=np.zeros_like(grids.bed),
        parameters=own.physics(TOY),
        settings=own.settings(60.0, 9.0),
        compiled=False,
    ).run(
        grids.depth,
        initial_hu=grids.depth * grids.speed_x,
        initial_hv=grids.depth * grids.speed_y,
        observers=[lambda t, dt, h, u, v: steps.append(Frame(t, h.copy(), u, v))],
    )
    assert steps[-1].time_s == pytest.approx(9.0)
    for a, b in zip(found, on_output_times(steps, 9.0), strict=True):
        assert np.allclose(a.depth, b.depth, atol=2e-6)
        assert a.speed_x is not None and b.speed_x is not None
        assert np.allclose(a.speed_x, b.speed_x, atol=2e-6)
        assert a.depth.sum() == pytest.approx(grids.depth.sum(), rel=1e-5)


def test_an_end_that_is_an_output_time_is_written(tmp_path: Path) -> None:
    done = own.solve(toy_grids(), TOY, 4.0, tmp_path, compiled=False)
    assert done.status is Status.OK
    assert [frame.time_s for frame in read_frames(tmp_path)] == [0.0, 2.0, 4.0]


def test_a_crash_and_the_clock_are_results_and_a_full_disk_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    late = own.solve(toy_grids(), TOY, 9.0, tmp_path, limit_s=0.0, compiled=False)
    assert late.status is Status.TIME_LIMIT
    for error, status in ((FloatingPointError("bad"), Status.CRASHED), (OSError("full"), None)):

        def fail(*_: object, _error: Exception = error, **__: object) -> None:
            raise _error

        monkeypatch.setattr(VoellmySolver, "run", fail)
        if status is None:
            with pytest.raises(OSError, match="full"):
                own.solve(toy_grids(), TOY, 9.0, None, compiled=False)
        else:
            done = own.solve(toy_grids(), TOY, 9.0, None, compiled=False)
            assert done.status is status and done.log is not None and "bad" in done.log
            assert "/Users/" not in done.log and str(REPO) not in done.log


def test_the_settings_are_those_of_section_3() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    for run in all_runs():
        law, how = own.physics(run.case), own.settings(run.dx, run.end_s)
        assert law.mu == (run.case.mu or 1e-9) and law.xi_m_s2 == (run.case.xi or 1e12)
        assert law.entrainment_coefficient == 0.0
        assert (how.cfl, how.dry_depth_m, how.stop_kinetic_fraction) == (0.45, 0.02, 0.0)
        assert how.stop_when_dry is False and how.max_time_s == run.end_s
    for words in ("mu 1e-9, xi 1e12", "CFL 0.45", "0.02 m (speed 0 below)"):
        assert words in plan


# -- the ledger ------------------------------------------------------------------------------------


def test_a_run_is_repeated_once_and_never_after_it_worked(tmp_path: Path) -> None:
    run = Run(CASES["F"], 60, "")
    (tmp_path / "work").mkdir()

    def left() -> int:
        return own.attempts_left(own.read_rows(tmp_path), run.name, "serac", "0.6.0", timing=False)

    row = own.base_row(run, "serac", "0.6.0", "p", "c", tmp_path)
    assert row["note"] == "one phase, made-up ground"
    bad = row | {"status": "crashed", "processor_s": 1800.0, "clock_s": 1.0}
    good = bad | {"status": "ok", "readings": {"error@72": 0.1}, "volume_error": 0.0}
    assert left() == 2
    own.add_row(good | {"timing": True, "processor_s": None, "clock_s": 3600.0}, tmp_path)
    own.add_row(bad, tmp_path)
    assert left() == 1
    own.add_row(good, tmp_path)
    assert left() == 0
    rows = own.read_rows(tmp_path)
    assert own.hours_used(rows, "serac", "0.6.0") == pytest.approx(2.0)
    assert own.hours_used(rows, "serac", "0.7.0") == 0.0
    own.require_hours(rows, "serac", "0.6.0")
    with pytest.raises(own.RefusedError, match="20 core-hours"):
        own.require_hours(rows * 10, "serac", "0.6.0")
    found = own.readings(rows, "serac", "0.6.0")
    assert found[run.name].status is Status.OK and found[run.name].values == {"error@72": 0.1}
    own.add_row(bad | {"version": "0.7.0"}, tmp_path)
    own.add_row(bad | {"version": "0.7.0"}, tmp_path)
    assert own.attempts_left(own.read_rows(tmp_path), run.name, "serac", "0.7.0") == 0


def test_times_are_compared_on_one_machine_and_not_emulated(tmp_path: Path) -> None:
    row = own.base_row(Run(CASES["H"], 15, ""), "serac", "0.6.0", "p", "c", tmp_path)
    row |= {"status": "ok", "processor_s": 1.0}
    assert own.times_known(row, dict(row))
    assert not own.times_known(row, None)
    for changed in (
        {"processor": "other"},
        {"machine": "other"},
        {"status": "crashed"},
        {"processor_s": None},
    ):
        assert not own.times_known(row, row | changed)
    assert own.one_name("aarch64") == own.one_name("arm64")


def test_a_full_disk_is_seen_before(tmp_path: Path) -> None:
    own.require_room(tmp_path, 100, 10.0)
    with pytest.raises(own.RefusedError, match="GB are free"):
        own.require_room(tmp_path, 10**9, 1e5)


# -- r.avaflow's parameters ------------------------------------------------------------------------


def option(run: Run, zeta: Zeta | None, name: str, timing: bool = False) -> str:
    (found,) = [p.value for p in rav.parameters(run, zeta, timing=timing) if p.name == name]
    return found


def test_friction_is_translated_as_section_3_says() -> None:
    a1, a2 = Run(CASES["A1"], 60, ""), Run(CASES["A2"], 60, "")
    assert [float(v) for v in option(a1, Zeta.XI, "friction").split(",")] == pytest.approx(
        [0.2865, 0.2865, -1000.0], abs=5e-5
    )
    phi, delta, third = (float(v) for v in option(a2, Zeta.XI_OVER_G, "friction").split(","))
    assert phi == delta == pytest.approx(5.7106, abs=5e-5)
    assert third == pytest.approx(-500.0 / GRAVITY)
    assert option(Run(CASES["F"], 15, ""), Zeta.XI, "friction") == "0,0,0"
    assert option(Run(PROBES["P3"], 60, ""), None, "friction").endswith(",0")
    assert option(Run(PROBES["P1"], 60, ""), None, "friction").endswith(",-500")


@pytest.mark.parametrize("run", rav.order_for_ravaflow(), ids=lambda run: run.name)
def test_no_case_has_a_command_before_the_probes_have_decided(run: Run) -> None:
    if run.case.xi is not None:
        with pytest.raises(rav.UndecidedError, match="P1 and P2"):
            rav.command(run, None)
    argv = rav.command(run, Zeta.XI)
    assert argv[0] == "r.avaflow.40G" and ("-a" in argv) == (
        run.kind == "S" or run.case.family == "A"
    )
    assert ("vinx1=speed_x" in argv) == (run.kind == "S" or run.case.family in "BC")
    assert argv.count("-e") == 1  # without it r.avaflow also draws pictures
    assert not any(a.startswith("-") and a not in ("-a", "-e") for a in argv)
    assert option(run, Zeta.XI, "time") == f"2,{run.end_s:g}"
    assert option(run, Zeta.XI, "time", timing=True) == f"{run.end_s:g},{run.end_s:g}"
    assert option(run, Zeta.XI, "prefix").isalnum()


def test_every_option_of_section_3_is_given_and_what_is_inferred_is_marked() -> None:
    found = {p.name: p for p in rav.parameters(Run(PROBES["P4"], 60, "north"), None)}
    given = {name: found[name].value for name in found}
    assert (
        given
        | {
            "phases": "1",
            "ctopo": "0",
            "centrainment": "0",
            "cstopping": "0",
            "cohesion": "0",
            "ambient": "0",
            "shearing": "0",
            "fragmentation": "0,0",
            "cdispersion": "0",
            "clayers": "0",
            "csurface": "0",
            "deformation": "1",
            "cfl": "0.4,0.001",
            "limiter": "1",
            "gravity": "9.80665",
        }
        == given
    )
    assert given["thresholds"].endswith(",0.000001") and "tslide" not in given
    for name in ("friction", "vinx1", "viny1", "thresholds", "cohesion", "deformation"):
        assert found[name].known is rav.Known.INFERRED


def test_the_order_is_that_of_the_plan() -> None:
    order = rav.order_for_ravaflow()
    assert len(order) == 86 and "".join(dict.fromkeys(r.case.family for r in order)) == "ABFCDGH"
    for family in "ABCDFGH":
        sizes = [run.dx for run in order if run.case.family == family]
        assert sizes == sorted(sizes, reverse=True)
    assert {run.name for run in own.order_for_serac()} == {run.name for run in order}


def test_our_scripts_are_valid_shell_and_the_container_has_no_network(tmp_path: Path) -> None:
    run = Run(PROBES["P4"], 60, "east")
    rav.write_work(run, build(run), tmp_path, None)
    for name in ("run.sh", "inside.sh"):
        subprocess.run(["sh", "-n", str(tmp_path / name)], check=True)
    text = (tmp_path / "inside.sh").read_text()
    assert "input=/work/in/speed_y.asc output=speed_y type=DCELL || exit 90" in text
    assert "timeout -k 60 14400 r.avaflow.40G -e prefix=P4east60m" in text
    argv = rav.container_command("img", tmp_path)
    assert argv[argv.index("--network") + 1] == "none"
    assert argv[argv.index("--cpus") + 1] == "2" and argv[argv.index("--memory") + 1] == "4g"
    assert argv[-6:] == ["img", "nice", "-n", "19", "sh", "/work/run.sh"]


def test_what_our_script_notes_is_read(tmp_path: Path) -> None:
    (tmp_path / "before.txt").write_text("0m0.01s 0m0.01s\n0m1.00s 0m0.50s\n")
    (tmp_path / "after.txt").write_text("0m0.01s 0m0.01s\n2m3.00s 0m1.50s\n")
    (tmp_path / "processor.txt").write_text("aarch64\n")
    (tmp_path / "run.log").write_text("a\nb\n")
    for code, status, seconds in (
        (0, Status.OK, 123.0),
        (1, Status.CRASHED, 123.0),
        (124, Status.TIME_LIMIT, None),
    ):
        (tmp_path / "exit.txt").write_text(f"{code}\n")
        done = rav.ended(tmp_path)
        assert (done.status, done.processor_s, done.processor) == (status, seconds, "arm64")


# -- r.avaflow's output, written here by formulas --------------------------------------------------


def esri(grid: np.ndarray, dx: float) -> bytes:
    rows, columns = grid.shape
    head = f"ncols {columns}\nnrows {rows}\nxllcorner 0\nyllcorner 0\ncellsize {dx:g}\n"
    body = np.where(np.isnan(grid), -9999.0, grid)[::-1]
    lines = "\n".join(" ".join(f"{v:.6f}" for v in row) for row in body)
    return f"{head}NODATA_value -9999\n{lines}\n".encode()


def pretend(
    run: Run,
    folder: Path,
    *,
    zeta: Zeta = Zeta.XI,
    entered: float = 500.0,
    late: float = 0.0,
    said_late: float | None = None,
    blank_dry: bool = False,
    spoil: Callable[[Frame], Frame] = lambda frame: frame,
) -> rav.Output:
    """Files as the manual describes them, for a program that solves the probes exactly.

    `late`: how long after each output time its grids are taken; `said_late`: what the summary says.
    """
    output, grids, case = rav.Output(run, folder), build(run), run.case
    prefix = rav.prefix_of(run)
    for name in ("ascii", "files"):
        (output.files / f"{prefix}_{name}").mkdir(parents=True)
    (output.files / f"{prefix}_ascii" / f"{prefix}_elev.asc").write_bytes(esri(grids.bed, 60.0))
    table = ["nout nsum cfl tdim tsum dmax vmax volume ekin"]
    for number in range(round(run.end_s / 2.0) + 1):
        t = 2.0 * number + (late if number else 0.0)
        said = 2.0 * number + ((late if said_late is None else said_late) if number else 0.0)
        table.append(f"{number} {number * 3} 0.4 0.5 {said} 4 9 1e6 1e9")
        if case.name == "P4":
            part, cells = math.modf(10.0 * t / 60.0)
            axis = 1 if run.kind == "east" else 0
            moved = np.roll(grids.depth, int(cells), axis)
            depth = (1.0 - part) * moved + part * np.roll(moved, 1, axis)
            speed = np.where(depth > 0.0, 10.0, 0.0)
            still = np.zeros_like(speed)
            u, v = (speed, still) if run.kind == "east" else (still, speed)
        else:
            xi = None if case.xi is None else entered * (1.0 if zeta is Zeta.XI else GRAVITY)
            depth, wet = grids.depth, grids.depth > 0.0
            u = np.where(wet, speed_from_rest(t, case.slope, case.depth_m, case.mu, xi), 0.0)
            v = np.zeros_like(u)
        frame = spoil(Frame(t, depth, u, v))
        assert frame.speed_x is not None and frame.speed_y is not None
        for what, grid in (
            ("hflow", frame.depth),
            ("vflowx", -frame.depth * frame.speed_y),  # what its probes showed
            ("vflowy", frame.depth * frame.speed_x),
        ):
            shown = np.where(frame.depth > 0.0, grid, np.nan) if blank_dry else grid
            path = output.files / f"{prefix}_ascii" / f"{prefix}_{what}{number:04d}.asc"
            path.write_bytes(esri(shown, 60.0))
    (output.files / f"{prefix}_ascii" / f"{prefix}_hflow_max.asc").write_bytes(
        esri(grids.depth, 60)
    )
    (output.files / f"{prefix}_files" / f"{prefix}_summary.txt").write_text("\n".join(table) + "\n")
    return output


def all_probes(folder: Path, **given: object) -> dict[str, rav.Output]:
    return {r.name: pretend(r, folder / r.name, **given) for r in rav.PROBE_RUNS}  # type: ignore[arg-type]


def test_output_is_read_in_both_forms_and_only_on_the_given_cells(tmp_path: Path) -> None:
    grids = build(Run(PROBES["P4"], 60, "east"))
    path = tmp_path / "x.asc"
    for content in (esri(grids.depth, 60.0), to_grass_ascii(grids.depth, 60.0)):
        path.write_bytes(content)
        assert np.allclose(rav.read_ascii(path, grids), grids.depth)
    path.write_bytes(esri(grids.depth, 60.0).replace(b"xllcorner 0", b"xllcorner 60"))
    with pytest.raises(ValueError, match="corner"):
        rav.read_ascii(path, grids)
    path.write_bytes(esri(grids.depth[1:], 60.0))
    with pytest.raises(ValueError, match="not those that were given"):
        rav.read_ascii(path, grids)
    # The second is what r.avaflow writes: the corner under the name of a centre
    for centre in (b"center 30", b"center 0"):
        path.write_bytes(esri(grids.depth, 60.0).replace(b"corner 0", centre))
        assert np.allclose(rav.read_ascii(path, grids), grids.depth)
    path.write_bytes(esri(grids.depth, 60.0).replace(b"corner 0", b"center 60"))
    with pytest.raises(ValueError, match="corner"):
        rav.read_ascii(path, grids)


def test_its_two_grids_of_speed_hold_depth_times_speed_south_and_east() -> None:
    depth = np.array([[2.0, 0.01, 4.0, 1.0]])
    south, east = np.array([[-6.0, 0.5, 0.0, np.nan]]), np.array([[8.0, 0.5, 4.0, 1.0]])
    u, v = rav.speeds_from(depth, south, east)
    assert u.tolist() == [[4.0, 0.0, 1.0, 1.0]]
    assert v[0, :3].tolist() == [3.0, 0.0, 0.0] and np.isnan(v[0, 3])


def test_the_volume_limit_is_for_cases_and_a_probe_only_reports_it(tmp_path: Path) -> None:
    def more(frame: Frame) -> Frame:
        return Frame(frame.time_s, frame.depth * 1.03, frame.speed_x, frame.speed_y)

    found = rav.decide(all_probes(tmp_path, spoil=more), Zeta.XI)
    assert found.final and found.seen is not None
    assert found.seen["P3-60m volume_error"] == pytest.approx(0.03, abs=1e-4)
    run = Run(CASES["A1"], 60, "")
    grids = build(run)
    frames = (Frame(2.0 * n, grids.depth * 1.03, grids.speed_x, grids.speed_y) for n in range(100))
    assert read_run(run, grids, frames).status is Status.VOLUME


def test_a_grid_that_is_shifted_by_a_cell_is_refused(tmp_path: Path) -> None:
    run = Run(PROBES["P3"], 60, "")
    output, grids = pretend(run, tmp_path), build(run)
    output.require_same_ground(grids)
    path = output.files / "P360m_ascii" / "P360m_elev.asc"
    path.write_bytes(esri(np.roll(grids.bed, 1, 1), 60.0))
    with pytest.raises(ValueError, match="do not lie where"):
        next(output.frames(grids, TimeOf.NOMINAL, Empty.NONE))


def test_probes_that_fit(tmp_path: Path) -> None:
    found = rav.decide(all_probes(tmp_path), Zeta.XI)
    assert found.final and found.zeta is Zeta.XI
    assert (found.time_of, found.empty) == (TimeOf.SUMMARY, Empty.NONE)
    assert rav.Decision.from_json(found.to_json()) == found
    assert rav.decided(found, "") == (Zeta.XI, TimeOf.SUMMARY, Empty.NONE)
    assert rav.Output(rav.PROBE_RUNS[0], tmp_path / "P1-60m").internal_steps() == 150


def test_the_other_reading_of_the_friction_asks_for_a_second_round(tmp_path: Path) -> None:
    probes = all_probes(tmp_path / "1", zeta=Zeta.XI_OVER_G)
    first = rav.decide(probes, Zeta.XI)
    assert first.repeat and not first.final and first.zeta is Zeta.XI_OVER_G
    with pytest.raises(rav.UndecidedError, match="repeated"):
        rav.decided(first, "")
    for name in ("P1", "P2"):
        run = Run(PROBES[name], 60, "")
        value = -rav.third_value(run, Zeta.XI_OVER_G)
        assert value == pytest.approx(500.0 / GRAVITY)
        probes[run.name] = pretend(run, tmp_path / "2" / name, zeta=Zeta.XI_OVER_G, entered=value)
    second = rav.decide(probes, Zeta.XI_OVER_G)
    assert second.final and second.zeta is Zeta.XI_OVER_G


def test_the_clock_of_the_grids(tmp_path: Path) -> None:
    run = Run(PROBES["P3"], 60, "")

    def clock(name: str, late: float, said_late: float) -> TimeOf | None:
        output = pretend(run, tmp_path / name, late=late, said_late=said_late)
        return rav.which_time(output, Empty.NONE)

    assert clock("a", 0.8, 0.8) is TimeOf.SUMMARY  # taken at a step, and the summary knows
    assert clock("b", 0.0, 0.8) is TimeOf.NOMINAL  # taken at the output time
    assert clock("c", 0.8, 0.0) is None  # taken late, and nothing says so
    assert clock("d", 0.0, 0.0) is TimeOf.SUMMARY


def test_the_summary_may_be_laid_out_in_other_ways(tmp_path: Path) -> None:
    run = Run(PROBES["P3"], 60, "")
    output = pretend(run, tmp_path)
    path = output.files / "P360m_files" / "P360m_summary.txt"
    text = path.read_text()
    head, first, rest = text.split("\n", 2)
    path.write_text("some words\n" + head.replace("tsum", "tsum1") + "\n" + rest)
    assert rav.which_time(output, Empty.NONE) is TimeOf.SUMMARY and first.startswith("0 ")
    assert len(list(output.frames(build(run), TimeOf.SUMMARY, Empty.NONE))) == 11
    path.write_text("nothing that is known\n")
    assert rav.which_time(output, Empty.NONE) is TimeOf.NOMINAL
    path.unlink()
    assert rav.which_time(output, Empty.NONE) is TimeOf.NOMINAL


def test_empty_cells(tmp_path: Path) -> None:
    probes = all_probes(tmp_path / "a", blank_dry=True)
    found = rav.decide(probes, Zeta.XI)
    assert found.final and found.empty is Empty.DRY
    with pytest.raises(rav.UndecidedError, match="the plan lacks the words"):
        rav.decided(found, "a plan without them")
    assert rav.decided(found, f"x\n{rav.AMENDMENT_EMPTY}\n")[2] is Empty.DRY

    def hole(frame: Frame) -> Frame:
        depth = frame.depth.copy()
        depth[5:9] = np.nan
        return replace(frame, depth=depth)

    run = Run(PROBES["P1"], 60, "")
    probes[run.name] = pretend(run, tmp_path / "b", spoil=hole)
    assert "empty cells" in (rav.decide(probes, Zeta.XI).stop or "")


@pytest.mark.parametrize(
    ("name", "spoil", "why"),
    [
        ("P1-60m", 1.07, "one reading"),
        ("P2-60m", 0.93, "one reading"),
        ("P3-60m", 1.07, "neither clock"),
        ("P4-north-60m", -1.0, "direction"),
    ],
)
def test_a_probe_that_fits_no_reading_stops(
    name: str, spoil: float, why: str, tmp_path: Path
) -> None:
    def scaled(frame: Frame) -> Frame:
        assert frame.speed_x is not None and frame.speed_y is not None
        return replace(frame, speed_x=frame.speed_x * spoil, speed_y=frame.speed_y * spoil)

    probes = all_probes(tmp_path / "a")
    probes[name] = pretend(probes[name].run, tmp_path / "b", spoil=scaled)
    found = rav.decide(probes, Zeta.XI)
    assert found.stop is not None and why in found.stop and not found.final
    with pytest.raises(rav.UndecidedError, match="said stop"):
        rav.decided(found, "")


def test_a_missing_probe_and_a_swapped_direction_stop(tmp_path: Path) -> None:
    probes = all_probes(tmp_path / "a")
    east, north = probes["P4-east-60m"], probes["P4-north-60m"]

    def turned(frame: Frame) -> Frame:
        return replace(frame, depth=frame.depth.T, speed_x=frame.speed_y, speed_y=frame.speed_x)

    swapped = probes | {"P4-east-60m": pretend(east.run, tmp_path / "b", spoil=turned)}
    assert rav.decide(swapped, Zeta.XI).stop is not None
    del probes[north.run.name]
    assert "no output of P4-north" in (rav.decide(probes, Zeta.XI).stop or "")


def test_holes_in_the_output_are_seen(tmp_path: Path) -> None:
    output = pretend(Run(PROBES["P3"], 60, ""), tmp_path)
    (output.files / "P360m_ascii" / "P360m_hflow0004.asc").unlink()
    with pytest.raises(ValueError, match="numbered"):
        output.numbers()


def test_the_speed_of_a_probe_is_read_as_the_reader_reads_it(tmp_path: Path) -> None:
    run = Run(PROBES["P1"], 60, "")
    output, grids = pretend(run, tmp_path), build(run)
    *_, last = output.frames(grids, TimeOf.SUMMARY, Empty.NONE)
    assert last.time_s == 100.0 and mean_speed(run, grids, last) == pytest.approx(12.62, abs=0.01)


# -- the whole way, with r.avaflow and serac both pretended ----------------------------------------


def registered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = home_with(tmp_path, "**Status: REGISTERED.**\n")
    pin(home)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "registered")
    monkeypatch.setattr(script, "HOME", home)
    monkeypatch.setattr(script, "REPO", tmp_path)
    monkeypatch.setattr(script, "image_id", lambda image: "sha256:0")
    return home


def test_probes_decide_and_the_way_to_the_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = registered(tmp_path, monkeypatch)
    started: list[str] = []

    def start(run: Run, options: object, zeta: Zeta | None, folder: Path, timing: bool = False):  # type: ignore[no-untyped-def]
        started.append(folder.name)
        assert run.case.family == "P"
        value = -rav.third_value(run, zeta)
        own.empty_folder(folder)
        pretend(run, folder, zeta=Zeta.XI_OVER_G, entered=value)
        (folder / "exit.txt").write_text("0")
        for name in ("before", "after"):
            (folder / f"{name}.txt").write_text("0m0s 0m0s\n0m1s 0m1s\n")
        (folder / "processor.txt").write_text("x86_64")
        (folder / "run.log").write_text("")
        (folder / "clock.txt").write_text("1.0")
        return rav.ended(folder), 1.0

    monkeypatch.setattr(script, "start", start)
    case = ["ravaflow", "A1-60m", "--container", "x"]
    assert script.main(case) == 2 and "have not been run" in capsys.readouterr().err
    assert script.main(["probes", "--container", "x"]) == 0
    assert len(started) == 5
    assert script.main(["probes", "--container", "x"]) == 0 and len(started) == 5
    assert script.main(["decide"]) == 2 and "--echo-read" in capsys.readouterr().err
    assert script.main(["decide", "--echo-read"]) == 0
    assert script.main(case) == 2 and "repeated" in capsys.readouterr().err
    assert script.main(["probes", "--container", "x"]) == 0
    assert started[5:] == ["P1-60m-again", "P2-60m-again"]
    assert script.main(["decide", "--echo-read"]) == 0
    assert json.loads((home / "probes.json").read_text())["zeta"] == "xi / g"
    assert script.main(["probes", "--container", "x"]) == 2
    rows = own.read_rows(home)
    assert len(rows) == 7 and all(row["note"] == "one phase, made-up ground" for row in rows)
    # the decision is tied to the image and to what r.avaflow is told, and has to be committed
    monkeypatch.setattr(script, "start", lambda *_, **__: pytest.fail("a case was started"))
    assert script.main(case) == 2 and "commit probes.json" in capsys.readouterr().err
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "decided")
    monkeypatch.setattr(script, "image_id", lambda image: "sha256:1")
    assert script.main(case) == 2 and "not the image" in capsys.readouterr().err
    monkeypatch.setattr(script, "image_id", lambda image: "sha256:0")
    with monkeypatch.context() as changed:
        changed.setattr(rav, "translation", lambda: "another")
        assert script.main(case) == 2 and "has changed" in capsys.readouterr().err
    ledger = (home / "rows.jsonl").read_bytes()
    (home / "rows.jsonl").write_bytes(ledger.split(b"\n", 1)[1])
    assert script.main(case) == 2 and "lost or changed rows" in capsys.readouterr().err
    (home / "rows.jsonl").write_bytes(ledger)
    assert script.main(["result"]) == 2 and "may still be started" in capsys.readouterr().err
    assert script.main(["result", "--unfinished"]) == 0
    text = (home / "RESULT.md").read_text()
    assert "comparison not done" in text and "both be wrong" in text
    assert script.main(case) == 2 and "result has been written" in capsys.readouterr().err
    (home / "RESULT.md").unlink()
    # old grids do not serve an amended plan
    (home / "PREREGISTRATION.md").write_text("**Status: REGISTERED.**\nAmended.\n")
    pin(home)
    (home / "probes.json").unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "amended")
    assert script.main(["decide", "--echo-read"]) == 2
    assert "has not worked under this plan" in capsys.readouterr().err
    assert not (home / "probes.json").exists()
    # and nothing is probed again once a case was run
    own.add_row(rows[0] | {"case": "A1", "run": "A1-60m"}, home)
    assert script.main(["probes", "--container", "x"]) == 2
    assert "the probes are over" in capsys.readouterr().err


def ready_for_cases(home: Path, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    decision = rav.Decision(
        zeta=Zeta.XI,
        time_of=TimeOf.SUMMARY,
        empty=Empty.NONE,
        made_with={"image": "sha256:0", "release": "4.0G revision 7"}
        | {"translation": rav.translation(), "plan_sha256": "p"},
    )
    (home / "probes.json").write_text(decision.to_json())
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "decided")
    monkeypatch.setattr(own, "read_grids", lambda run, home: build(run))


def fake_end(folder: Path, code: int = 0) -> None:
    for name in ("before", "after"):
        (folder / f"{name}.txt").write_text("0m0s 0m0s\n0m1s 0m1s\n")
    (folder / "exit.txt").write_text(str(code))
    (folder / "processor.txt").write_text("x86_64")
    (folder / "run.log").write_text("last words\n")
    (folder / "clock.txt").write_text("1.0")


def test_output_that_cannot_be_read_is_kept_and_read_again_without_a_new_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = registered(tmp_path, monkeypatch)
    ready_for_cases(home, tmp_path, monkeypatch)
    starts: list[str] = []

    def start(run: Run, options: object, zeta: object, folder: Path, timing: bool = False):  # type: ignore[no-untyped-def]
        starts.append(run.name)
        own.empty_folder(folder)
        pretend(run, folder, entered=run.case.xi or 0.0)
        fake_end(folder)
        return rav.ended(folder), 1.0

    monkeypatch.setattr(script, "start", start)
    whole = rav.read_ascii

    def broken(path: Path, grids: Grids) -> np.ndarray:
        raise ValueError("cut off")

    monkeypatch.setattr(rav, "read_ascii", broken)
    step = ["ravaflow", "A1-60m", "A2-60m", "--container", "x"]
    assert script.main(step) == 1 and starts == ["A1-60m", "A2-60m"]
    assert own.read_rows(home) == [] and "cannot be read" in capsys.readouterr().out
    monkeypatch.setattr(rav, "read_ascii", whole)
    assert script.main(step) == 0 and len(starts) == 2
    assert [row["status"] for row in own.read_rows(home)] == ["ok", "ok"]


@pytest.mark.parametrize("wrote", ["nothing", "the start", "a flow"])
def test_a_timing_run_without_a_result_is_not_a_time(
    wrote: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = registered(tmp_path, monkeypatch)
    ready_for_cases(home, tmp_path, monkeypatch)
    monkeypatch.setattr(script, "require_worked", lambda *_: None)

    def start(run: Run, options: object, zeta: object, folder: Path, timing: bool = False):  # type: ignore[no-untyped-def]
        own.empty_folder(folder)
        depth = build(run).depth
        prefix = rav.prefix_of(run)
        path = rav.Output(run, folder).files / f"{prefix}_ascii"
        path.mkdir(parents=True)
        if wrote != "nothing":
            last = np.roll(depth, 3, axis=1) if wrote == "a flow" else depth
            (path / f"{prefix}_hflow0001.asc").write_bytes(esri(last, float(run.dx)))
        fake_end(folder)
        return rav.ended(folder), 1.0

    monkeypatch.setattr(script, "start", start)
    assert script.main(["ravaflow", "--timing", "--container", "x"]) == (wrote != "a flow")
    (row,) = own.read_rows(home)
    assert row["status"] == ("ok" if wrote == "a flow" else "crashed")


def test_the_machines_faults_are_not_ravaflows(tmp_path: Path) -> None:
    fake_end(tmp_path, 137)
    assert "killed" in (rav.machine_fault(tmp_path, 60.0) or "")
    assert rav.machine_fault(tmp_path, 14_500.0) is None
    fake_end(tmp_path, 1)
    assert rav.machine_fault(tmp_path, 60.0) is None
    (tmp_path / "run.log").write_text("write: No space left on device")
    assert rav.machine_fault(tmp_path, 60.0) is not None


def test_a_long_first_step_is_no_reason_to_give_up_a_speed(tmp_path: Path) -> None:
    """A2 at 60 m cells: from rest, one step at CFL 0.4 takes 5.4 s and passes two output times."""
    run = Run(CASES["A2"], 60, "")
    grids, wet = build(run), build(run).depth > 0.0

    def frame(t: float) -> Frame:
        u = speed_from_rest(t, 0.2, 2.0, 0.1, 500.0)
        return Frame(t, grids.depth, np.where(wet, u, 0.0), np.zeros_like(grids.depth))

    found = read_run(run, grids, [frame(t) for t in (0.0, 5.42, 7.9, 9.0, 11.6, 20.0, 38.1, 41.7)])
    assert found.status is Status.OK and found.values["time@10"] == 9.0
    assert judge(CASES["A2"], 60, {run.name: found}, "r.avaflow").verdict is Verdict.RIGHT


def test_serac_goes_from_the_grids_to_a_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The plan's grids and rules, with the exact solution in place of the solver."""
    home = registered(tmp_path, monkeypatch)
    run = Run(CASES["A2"], 60, "")
    monkeypatch.setattr(script, "require_this_solver", lambda: None)
    assert script.main(["serac", run.name]) == 2  # the probes come first
    ready_for_cases(home, tmp_path, monkeypatch)
    tries: list[bool] = []

    def solve(grids: Grids, case: Case, end_s: float, folder: Path, *, home: Path) -> own.Solved:
        tries.append(True)
        if len(tries) == 1:
            return own.Solved(Status.CRASHED, None, 1.0, 1.0, {}, "why")
        for t in np.arange(0.0, end_s + 1.0, 2.0).tolist():
            u = speed_from_rest(t, case.slope, case.depth_m, case.mu, case.xi)
            wet = grids.depth > 0.0
            still = np.zeros_like(grids.depth)
            own.write_frame(folder, Frame(t, grids.depth, np.where(wet, u, 0.0), still), 60.0)
        return own.Solved(Status.OK, 7, 1.0, 1.0, {})

    monkeypatch.setattr(own, "solve", solve)
    capsys.readouterr()
    assert script.main(["serac", run.name]) == 1
    shown = capsys.readouterr().out
    assert "crashed" in shown and "ok" in shown and "speed" not in shown
    first, second = own.read_rows(home)
    assert first["log"] == "why" and second["steps"] == 7
    exact = 9.902 * math.tanh(40.0 / 10.30)
    assert second["readings"]["speed@40"] == pytest.approx(exact, rel=1e-3)
    assert set(second["solver_files"]) == {"params.py", "solver.py", "solver_kernel.py"}
    assert not (home / "work" / "serac-0.6.0" / run.name).exists()
    assert script.main(["serac", run.name]) == 0 and len(tries) == 2


def test_the_other_solver_must_be_named_in_the_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    registered(tmp_path, monkeypatch)
    assert script.main(["serac", "--all", "--solver", "HEAD"]) == 2
    assert "does not name the commit" in capsys.readouterr().err


def test_a_solver_of_another_commit_is_imported_and_its_copy_removed(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    """`show` in place of a run: the copied tree is imported, and no solver starts."""
    asked = ["git", "rev-parse", "HEAD"]
    head = subprocess.run(asked, cwd=REPO, check=True, capture_output=True, text=True).stdout
    monkeypatch.setattr(script, "plan_text", lambda: head)
    assert script.with_solver("HEAD", ["show", "P3-60m"]) == 0
    assert "serac's solver here: 0." in capfd.readouterr().out
    assert not list((script.HOME / "work").glob("solver-*"))


def test_show_starts_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["show", "C1-S-60m", "--zeta", "xi"]) == 0
    shown = capsys.readouterr().out
    assert "friction=0.28647651,0.28647651,-1000" in shown and "INFERRED" in shown
    assert script.main(["show", "C1-S-60m"]) == 2
