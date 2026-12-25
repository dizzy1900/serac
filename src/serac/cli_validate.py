"""`serac validate <suite>`, `serac validate stamp`, and `serac promote`.

Each suite lives in `serac.validation.<suite>` and exposes `run_suite(repo, ...)`. A suite
that is not implemented yet fails loudly here rather than passing silently.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import typer

from serac.validation.promote import (
    APPROVAL_ENV_VAR,
    REQUIRED_SUITES,
    PromotionRefusedError,
    make_stamp,
    missing_required_checks,
    promote,
    write_stamp,
)
from serac.validation.result import (
    EXIT_CRITERION_UNMET,
    EXIT_ERROR,
    Check,
    SuiteResult,
    print_result,
    write_report,
)

app = typer.Typer(name="validate", help="Validation harness suites.", no_args_is_help=True)

REPO_OPTION = typer.Option(Path("."), "--repo", help="Repository root.")
REPORTS_OPTION = typer.Option(
    Path("reports/validation"), "--reports-dir", help="Where suite reports are written."
)
CUBE_PATH_OPTION = typer.Option(
    None, "--path", help="Cube to validate; default builds chamoli-rishiganga from fixtures."
)
REPLAY_DIR_OPTION = typer.Option(
    Path("reports/replay"), "--report-dir", help="Where replay reports are written."
)
PROMOTIONS_OPTION = typer.Option(Path("reports/promotion"), "--promotions-dir")
# Promotion is a human decision. The env var is the channel `make promote` uses; the flag is
# the same attestation typed directly. Neither has a default, so nothing can approve itself.
APPROVED_BY_OPTION = typer.Option(
    None,
    "--approved-by",
    envvar=APPROVAL_ENV_VAR,
    help=f"Name of the person approving this promotion (or ${APPROVAL_ENV_VAR}).",
)
M2_REPORTS_OPTION = typer.Option(
    Path("reports/m2"), "--m2-dir", help="Where `serac lfh invert` wrote its run artefacts."
)


def _load_runner(name: str) -> Callable[..., SuiteResult]:
    try:
        module = importlib.import_module(f"serac.validation.{name}")
    except ModuleNotFoundError as exc:
        raise typer.BadParameter(f"suite '{name}' is not implemented ({exc})") from exc
    runner: Callable[..., SuiteResult] | None = getattr(module, "run_suite", None)
    if runner is None:
        raise typer.BadParameter(f"suite '{name}' has no run_suite()")
    return runner


def _run(name: str, repo: Path, reports_dir: Path, **kwargs: Any) -> None:
    result = _load_runner(name)(repo, **kwargs)
    path = write_report(result, reports_dir)
    print_result(result)
    typer.echo(f"report: {path}")
    if not result.passed:
        raise typer.Exit(code=result.exit_code)


@app.command()
def events(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """Event library: schema, sourced ranges, negative control present."""
    _run("events", repo, reports_dir)


@app.command()
def aoi(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """AOIs: geometry, grid, sources on every feature."""
    _run("aoi", repo, reports_dir)


@app.command()
def ingest(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """Manifest integrity, checksums, no NISAR BETA/PROVISIONAL mixing."""
    _run("ingest", repo, reports_dir)


@app.command()
def cube(
    repo: Path = REPO_OPTION,
    reports_dir: Path = REPORTS_OPTION,
    path: Path | None = CUBE_PATH_OPTION,
) -> None:
    """Grid/CRS consistency, time monotonic, provenance attrs."""
    _run("cube", repo, reports_dir, cube_path=path)


@app.command()
def stream(
    repo: Path = REPO_OPTION,
    reports_dir: Path = REPORTS_OPTION,
    report_dir: Path = REPLAY_DIR_OPTION,
) -> None:
    """Replay end-to-end on fixtures; CAP validates against the CAP 1.2 XSD."""
    _run("stream", repo, reports_dir, report_dir=report_dir)


@app.command()
def runout(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """M4 gates: frozen hashes, no calibration language, the disclaimer, and the metrics."""
    _run("runout", repo, reports_dir)


@app.command()
def lfh(
    repo: Path = REPO_OPTION,
    reports_dir: Path = REPORTS_OPTION,
    m2_dir: Path = M2_REPORTS_OPTION,
) -> None:
    """Force-history inversion: published reproductions, refusals, fixtures and the seal."""
    _run("lfh", repo, reports_dir, m2_dir=m2_dir)


@app.command()
def watch(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """Slope watch: pre-registration ancestry, causality, no failure date anywhere."""
    _run("watch", repo, reports_dir)


@app.command()
def e2e(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """Both replays run to their honest end; latency report, CAP XSD, avoided-loss contract."""
    _run("e2e", repo, reports_dir)


@app.command()
def discriminator(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """M1: leakage assertions, forced-group detection, F1 against the trivial baseline.

    The same suite `serac models validate-discriminator` runs. It is reachable here too so
    that every gate is `serac validate <suite>`, which is what lets the aggregate run them
    in one uniform loop without a special case that could drift.
    """
    _run("discriminator", repo, reports_dir)


@app.command()
def contracts(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """contracts/*.v0.json match the models and are valid Draft 2020-12."""
    _run("contracts", repo, reports_dir)


ALLOW_UNMET_OPTION = typer.Option(
    None,
    "--allow-unmet",
    help=(
        "Comma-separated check names already known and written up as unmet. Exit 0 when the "
        "unmet set is exactly these, so CI enforces the gates without being permanently red; "
        "any other unmet check still fails."
    ),
)


@app.command("all")
def run_all(
    repo: Path = REPO_OPTION,
    reports_dir: Path = REPORTS_OPTION,
    allow_unmet: str | None = ALLOW_UNMET_OPTION,
) -> None:
    """Every suite, in order, whichever of them fails.

    Deliberately not a set of make prerequisites: make stops at the first failure, so one
    suite reporting an unmet criterion would hide every suite listed after it, and the
    reader would learn nothing about the components downstream of it. The exit code keeps
    the distinction the suites make: 1 means something is broken, 3 means every suite ran
    and a criterion the brief sets was not reached.
    """
    broken: list[str] = []
    unmet: dict[str, list[str]] = {}
    vanished: dict[str, list[str]] = {}
    reported: set[str] = set()
    for name in REQUIRED_SUITES:
        result = _load_runner(name)(repo)
        write_report(result, reports_dir)
        print_result(result)
        # A warning is not an evaluation: it cannot say that a criterion was met.
        reported |= {c.name for c in result.checks if c.severity in Check.FAILING_SEVERITIES}
        if absent := missing_required_checks(result):
            vanished[name] = absent
        if result.passed:
            continue
        if result.exit_code == EXIT_CRITERION_UNMET:
            unmet[name] = result.unmet_criteria
        else:
            broken.append(name)

    typer.echo("")
    for name, criteria in unmet.items():
        typer.echo(f"criterion unmet in {name}: {', '.join(criteria)}")

    allowed = {n.strip() for n in (allow_unmet or "").split(",") if n.strip()}
    seen = {name for criteria in unmet.values() for name in criteria}
    for name in sorted(allowed - reported):
        # Not good news: a criterion nobody evaluated has not been met.
        typer.echo(
            f"{name} is in --allow-unmet but was not evaluated by any suite. Its evidence is "
            "missing or the check was renamed; either way it is not known to be met.",
            err=True,
        )
    for name, absent in vanished.items():
        typer.echo(f"criterion not evaluated by {name}: {', '.join(absent)}", err=True)
    for resolved in sorted((allowed - seen) & reported):
        # Good news, and it must not pass unnoticed: the write-up still says it is unmet.
        typer.echo(
            f"{resolved} is no longer unmet; drop it from --allow-unmet and update the "
            "write-up that reports it."
        )

    if broken:
        typer.echo(f"validate-serac: FAILED. Broken: {', '.join(broken)}", err=True)
        typer.echo("  Every suite ran; see reports/validation/ for each one.", err=True)
        raise typer.Exit(code=EXIT_ERROR)
    if vanished or allowed - reported:
        typer.echo("validate-serac: FAILED. A criterion was not evaluated at all.", err=True)
        raise typer.Exit(code=EXIT_ERROR)
    if unmet:
        typer.echo("validate-serac: every suite ran and none is broken.")
        typer.echo("  No stamp is written: an unmet criterion is not a pass.")
        surprises = sorted(seen - allowed)
        if not allowed or surprises:
            if surprises:
                typer.echo(
                    f"  NOT among the criteria already written up as unmet: {', '.join(surprises)}",
                    err=True,
                )
            raise typer.Exit(code=EXIT_CRITERION_UNMET)
        typer.echo("  Every unmet criterion above is one this repository already reports.")
        return
    stamp(repo=repo, reports_dir=reports_dir)


@app.command()
def stamp(repo: Path = REPO_OPTION, reports_dir: Path = REPORTS_OPTION) -> None:
    """Record what validate-serac proved (all required suites, git sha, tree state)."""
    result = make_stamp(repo, reports_dir)
    path = write_stamp(result, reports_dir)
    for name in REQUIRED_SUITES:
        typer.echo(f"  {name:10s} {result.suites.get(name, 'MISSING')}")
    typer.echo(
        f"stamp: {path} sha={result.git_sha} tree_clean={result.tree_clean} passed={result.passed}"
    )
    if not result.passed:
        raise typer.Exit(code=1)


def promote_command(
    repo: Path = REPO_OPTION,
    reports_dir: Path = REPORTS_OPTION,
    promotions_dir: Path = PROMOTIONS_OPTION,
    approved_by: str | None = APPROVED_BY_OPTION,
) -> None:
    """Refuse unless the gates passed at HEAD on a clean tree and a human approved it."""
    try:
        record = promote(repo, reports_dir, promotions_dir, approved_by)
    except PromotionRefusedError as exc:
        for blocker in exc.blockers:
            typer.echo(f"refused: {blocker}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"promotable: {record.git_sha} approved_by={record.approved_by}")
