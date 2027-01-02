"""`serac runout ...`: terrain, timing study, ensemble freeze/run, surrogate, validation.

Wire into `serac.cli` with:

    app.add_typer(cli_runout.app, name="runout", help="M4 runout ensemble and surrogate.")
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from serac.models.runout.ensemble import (
    EnsembleDesign,
    design_from_payload,
    read_frozen_design,
    write_frozen,
)
from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION
from serac.models.runout.retired import FLAG, NOTICE, RetiredRunRefusedError, require_retired_run

app = typer.Typer(
    name="runout", help="M4: runout ensemble and neural surrogate.", no_args_is_help=True
)

RepoOpt = Annotated[Path, typer.Option("--repo", help="Repository root.")]
AoiOpt = Annotated[str, typer.Option("--aoi", help="AOI id.")]
ReportsOpt = Annotated[
    Path | None, typer.Option("--reports-dir", help="Defaults to reports/runout.")
]
DemOpt = Annotated[
    Path | None,
    typer.Option("--dem", help="A DEM file to use. Its checksum must be ledgered for the AOI."),
]
DemShaOpt = Annotated[
    str | None,
    typer.Option(
        "--dem-sha256",
        help="Checksum of the ledgered DEM crop to use. Only the default AOI can omit both.",
    ),
]

RetiredOpt = Annotated[
    bool,
    typer.Option(
        FLAG,
        help="Required. This is the retired v0 ensemble on a refused bed, and no forecast.",
    ),
]

DEFAULT_AOI = "lhende-khola-trishuli"


def _require_retired(accepted: bool) -> None:
    try:
        require_retired_run(accepted)
    except RetiredRunRefusedError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc


def _reports(repo: Path, reports_dir: Path | None) -> Path:
    return reports_dir or (repo / "reports" / "runout")


@app.command("terrain")
def terrain_command(
    repo: RepoOpt = Path("."),
    aoi: AoiOpt = DEFAULT_AOI,
    resolution_m: Annotated[float, typer.Option(help="Solver grid resolution.")] = 30.0,
    dem: DemOpt = None,
    dem_sha256: DemShaOpt = None,
) -> None:
    """Build and describe the conditioned corridor terrain at one resolution."""
    import numpy as np

    from serac.models.runout.corridor import load_frame, roundtrip_rms_px
    from serac.models.runout.terrain import corridor_terrain, thalweg_is_draining

    t = corridor_terrain(
        repo, aoi_id=aoi, resolution_m=resolution_m, dem=dem, dem_sha256=dem_sha256
    )
    summary = t.summary()
    draining, worst = thalweg_is_draining(t)
    summary["thalweg_draining"] = draining
    summary["thalweg_worst_rise_m"] = worst

    frame = load_frame(repo / "data" / "aoi" / aoi, t.grid.epsg)
    grid = t.grid
    xs = grid.x_min + grid.resolution_m * (np.arange(grid.width) + 0.5)
    ys = grid.y_max - grid.resolution_m * (np.arange(grid.height) + 0.5)
    xx, yy = np.meshgrid(xs, ys)
    rms, worst_px = roundtrip_rms_px(frame, xx[t.frame_valid], yy[t.frame_valid], grid.resolution_m)
    summary["frame_roundtrip_rms_px"] = rms
    summary["frame_roundtrip_max_px"] = worst_px
    typer.echo(json.dumps(summary, indent=2, sort_keys=True))


@app.command("study")
def study_command(
    repo: RepoOpt = Path("."),
    aoi: AoiOpt = DEFAULT_AOI,
    reports_dir: ReportsOpt = None,
    resolutions: Annotated[str, typer.Option(help="Comma-separated resolutions.")] = "90,60,30",
    max_time_s: Annotated[float, typer.Option(help="Simulated seconds per member.")] = 7200.0,
    dem: DemOpt = None,
    dem_sha256: DemShaOpt = None,
    retired: RetiredOpt = False,
) -> None:
    """Retired v0, no forecast. Timing and grid convergence of the v0 ensemble."""
    _require_retired(retired)
    from serac.models.runout.errors import SolverVersionMismatchError
    from serac.models.runout.study import run_study

    values = tuple(float(v) for v in resolutions.split(","))
    try:
        timing, convergence = run_study(
            repo,
            resolutions=values,
            aoi_id=aoi,
            reports_dir=_reports(repo, reports_dir),
            max_time_s=max_time_s,
            dem=dem,
            dem_sha256=dem_sha256,
            notice=NOTICE,
        )
    except SolverVersionMismatchError as exc:
        typer.echo(f"refused: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"timing:      {timing}")
    typer.echo(f"convergence: {convergence}")


@app.command("freeze")
def freeze_command(
    repo: RepoOpt = Path("."),
    reports_dir: ReportsOpt = None,
    members: Annotated[int, typer.Option(help="Total ensemble size.")] = 200,
    seed: Annotated[int, typer.Option(help="Latin-hypercube seed.")] = 20260903,
    blocks: Annotated[
        str, typer.Option(help="Resolution blocks as 'res:count,res:count'.")
    ] = "30:200",
    max_time_s: Annotated[float, typer.Option()] = 7200.0,
    notes: Annotated[str, typer.Option(help="Why this size, from measured cost.")] = "",
) -> None:
    """Freeze the ensemble design. Refuses to overwrite an existing freeze."""
    reports = _reports(repo, reports_dir)
    design = EnsembleDesign(
        n_members=members,
        seed=seed,
        resolutions=tuple(
            (float(part.split(":")[0]), int(part.split(":")[1])) for part in blocks.split(",")
        ),
        settings_template={
            "cfl": 0.45,
            "max_time_s": max_time_s,
            "output_interval_s": 60.0,
            "dry_depth_m": 0.02,
            "stop_kinetic_fraction": 1e-3,
        },
    )
    frozen = reports / "ENSEMBLE_FROZEN.md"
    if frozen.exists():
        existing = read_frozen_design(reports)
        if design_from_payload(existing).design_hash != design.design_hash:
            typer.echo(
                "refused: the ensemble is already frozen with a different design. "
                "Delete the freeze deliberately if you really mean to redesign it.",
                err=True,
            )
            raise typer.Exit(code=1)
        typer.echo(f"already frozen: {design.design_hash}")
        return
    path = write_frozen(design, reports, notes or "No notes supplied.")
    typer.echo(f"frozen: {path}")
    typer.echo(f"design_hash: {design.design_hash}")
    typer.echo(f"solver: {SOLVER_NAME} v{SOLVER_VERSION}")


@app.command("run")
def run_command(
    repo: RepoOpt = Path("."),
    aoi: AoiOpt = DEFAULT_AOI,
    reports_dir: ReportsOpt = None,
    workers: Annotated[int | None, typer.Option(help="Processes; defaults to cores - 1.")] = None,
    limit: Annotated[
        int | None, typer.Option(help="Run at most this many pending members.")
    ] = None,
    dem: DemOpt = None,
    dem_sha256: DemShaOpt = None,
    retired: RetiredOpt = False,
) -> None:
    """Retired v0, no forecast. Run a frozen v0 ensemble; members in the index are skipped."""
    _require_retired(retired)
    from serac.models.runout.driver import run_ensemble
    from serac.models.runout.errors import SolverVersionMismatchError

    reports = _reports(repo, reports_dir)
    design = design_from_payload(read_frozen_design(reports))
    try:
        index = run_ensemble(
            repo,
            design,
            aoi_id=aoi,
            reports_dir=reports,
            workers=workers,
            limit=limit,
            dem=dem,
            dem_sha256=dem_sha256,
            notice=NOTICE,
        )
    except SolverVersionMismatchError as exc:
        typer.echo(f"refused: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"index: {index}")


@app.command("summarise")
def summarise_command(
    repo: RepoOpt = Path("."),
    reports_dir: ReportsOpt = None,
) -> None:
    """Print the ensemble's validity, flags, runout distribution and total bytes."""
    from serac.models.runout.summary import summarise_ensemble

    reports = _reports(repo, reports_dir)
    summary = summarise_ensemble(repo, reports)
    typer.echo(json.dumps(summary, indent=2, sort_keys=True, default=str))


@app.command("train")
def train_command(
    repo: RepoOpt = Path("."),
    aoi: AoiOpt = DEFAULT_AOI,
    reports_dir: ReportsOpt = None,
    epochs: Annotated[int, typer.Option()] = 300,
    device: Annotated[
        str, typer.Option(help="Any torch device: cpu, mps, or cuda on a GPU host.")
    ] = "cpu",
) -> None:
    """Retired (ADR-0019). Train the v0 surrogate; refused on members of a superseded solver."""
    from serac.models.runout.errors import SolverVersionMismatchError
    from serac.models.runout.training import train_and_evaluate

    try:
        metrics, path = train_and_evaluate(
            repo,
            aoi_id=aoi,
            reports_dir=_reports(repo, reports_dir),
            epochs=epochs,
            device=device,
            progress=True,
        )
    except SolverVersionMismatchError as exc:
        typer.echo(f"refused: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(metrics, indent=2, sort_keys=True))
    typer.echo(f"metrics: {path}")


@app.command("langtang")
def langtang_command(
    repo: RepoOpt = Path("."),
    aoi: AoiOpt = DEFAULT_AOI,
    reports_dir: ReportsOpt = None,
    from_artifact: Annotated[
        bool,
        typer.Option(
            "--from-artifact",
            help=(
                "Re-derive the comparison from the modelled arrivals already recorded in "
                "langtang_sanity.json, for a clone without the DVC-tracked per-member rasters. "
                "Recomputes no modelled number."
            ),
        ),
    ] = False,
) -> None:
    """Write the Langtang sanity check: the closest member and the full mismatch distribution."""
    from serac.models.runout.langtang import write_sanity_check

    path = write_sanity_check(
        repo,
        aoi_id=aoi,
        reports_dir=_reports(repo, reports_dir),
        from_artifact=from_artifact,
    )
    typer.echo(f"report: {path}")


@app.command("launch-v2")
def launch_v2_command(
    repo: RepoOpt = Path("."),
    block: Annotated[str, typer.Option(help="Block of the design to run.")] = "library",
    limit: Annotated[
        int | None, typer.Option(help="Run at most this many unfinished members.")
    ] = None,
    pilot: Annotated[bool, typer.Option(help="Time library members 0 to 7 only.")] = False,
    check: Annotated[bool, typer.Option(help="Report the conditions and run nothing.")] = False,
) -> None:
    """Run the pre-registered v2 ensemble. Refuses until every launch condition holds."""
    from serac.models.runout.launch import LaunchRefusedError, check_conditions, launch
    from serac.models.runout.member_run import ChangedMemberError
    from serac.validation.runout_v2 import first_verification_failures

    if check:
        conditions = check_conditions(repo)
        for c in conditions:
            typer.echo(f"{'holds ' if c.holds else 'NOT MET'} {c.name}: {c.found}")
        raise typer.Exit(0 if all(c.holds for c in conditions) else 1)
    try:
        progress = launch(repo, block, limit=limit, pilot=pilot, judge=first_verification_failures)
    except (LaunchRefusedError, ChangedMemberError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(
        f"{progress.block}: {progress.done} of {progress.total} members, "
        f"{progress.core_hours:.2f} core-hours, {progress.size_bytes / 1024**2:.0f} MB"
    )


@app.command("record-pilot-v2")
def record_pilot_command(repo: RepoOpt = Path(".")) -> None:
    """Write what the finished pilot measured into `launch_evidence.json`. Runs nothing."""
    from serac.models.runout.launch import EVIDENCE_FILENAME, LaunchRefusedError, record_pilot
    from serac.models.runout.member_run import ChangedMemberError

    try:
        hours, size = record_pilot(repo)
    except (LaunchRefusedError, ChangedMemberError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"wrote the pilot rows of {EVIDENCE_FILENAME}")
    typer.echo("for the row 'Timing pilot' of section 10 of the plan:")
    typer.echo(f"{hours:.2f} core-hours, {size:.0f} bytes")


@app.command("assemble-v2")
def assemble_v2_command(repo: RepoOpt = Path(".")) -> None:
    """Write the v2 library, and the calibration report, from the finished blocks."""
    from serac.models.runout.launch import LaunchRefusedError, assemble
    from serac.models.runout.member_run import ChangedMemberError

    try:
        typer.echo(str(assemble(repo)))
    except (LaunchRefusedError, ChangedMemberError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


@app.command("validate")
def validate_command(
    repo: RepoOpt = Path("."),
    reports_dir: Annotated[Path, typer.Option()] = Path("reports/validation"),
) -> None:
    """`make validate-runout`: gates, frozen hashes, disclaimers and vocabulary."""
    from serac.validation.result import print_result, write_report
    from serac.validation.runout import run_suite

    result = run_suite(repo)
    path = write_report(result, reports_dir)
    print_result(result)
    typer.echo(f"report: {path}")
    if not result.passed:
        raise typer.Exit(code=1)
