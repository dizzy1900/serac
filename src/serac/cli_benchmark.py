"""`serac benchmark`: the pre-registered hindcast of the M4 runout model.

`status` and `baselines` can be run at any time and simulate nothing. `shakedown`, `freeze`,
`run` and `evaluate` refuse a solver the protocol does not admit.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Annotated, Any

import typer

from serac.benchmark.packs import PACKS_DIR, event_ids, load_inputs
from serac.benchmark.protocol import (
    GATES_PATH,
    load_gates,
    load_protocol,
    refusals,
)
from serac.benchmark.report import render_baselines
from serac.benchmark.runner import FREEZE_PATH, Runner, freeze, not_ready
from serac.errors import SeracError
from serac.models.runout.params import SOLVER_VERSION

app = typer.Typer(no_args_is_help=True, help="Pre-registered hindcast benchmark for M4.")

RootOption = Annotated[Path, typer.Option("--root", help="Repository root.")]
BENCH = Path("reports/runout_benchmark")


def _fail(error: SeracError) -> typer.Exit:
    typer.echo(str(error), err=True)
    return typer.Exit(2)


def _plain(value: Any) -> Any:
    """JSON has no infinity; a quantile that never happens is written as null."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, float):
        return round(value, 6) if math.isfinite(value) else None
    return value


def _write_json(path: Path, document: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_plain(document), indent=2, sort_keys=True, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


NOT_CHECKED = (
    "freeze does not check that Aru-2, the shakedown, was run; that a person reviewed the rules; "
    "that whoever drew a source outline had seen no model output; that the event library holds "
    "every event; or that the installed packages are those of uv.lock"
)


def _say_what_is_missing(goes_without: list[str]) -> None:
    for line in goes_without:
        typer.echo(f"  - a freeze would go ahead without {line}")


def _clean_commit(root: Path) -> str:
    """HEAD, refusing a tree with uncommitted changes: a freeze names a commit."""

    def git(*args: str) -> str:
        try:
            done = subprocess.run(
                ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
            )
        except OSError as exc:
            raise SeracError(f"a freeze needs git, which could not be run: {exc}") from exc
        except subprocess.CalledProcessError as exc:
            raise SeracError(
                f"a freeze has to name a commit, and git finds none in {root}: {exc.stderr.strip()}"
            ) from exc
        return done.stdout.strip()

    if git("status", "--porcelain"):
        raise SeracError("the tree has uncommitted changes; a freeze has to name a commit")
    return git("rev-parse", "HEAD")


@app.command("status")
def status(root: RootOption = Path(".")) -> None:
    """Say whether the benchmark could start, and everything that stops it."""
    try:
        load_protocol(root)
        gates = load_gates(root) if (root / GATES_PATH).is_file() else None
        reasons = refusals(SOLVER_VERSION, gates)
        stops, goes_without = not_ready(root)
    except SeracError as exc:
        raise _fail(exc) from exc
    typer.echo(f"solver v{SOLVER_VERSION}: " + ("refused" if reasons else "admitted"))
    for reason in reasons:
        typer.echo(f"  - {reason}")
    for event_id in event_ids(root / PACKS_DIR):
        inputs = load_inputs(root / PACKS_DIR, event_id)
        missing = [
            t.path for t in (inputs.terrain, inputs.path_terrain) if not (root / t.path).is_file()
        ]
        notes = list(inputs.blockers) + [
            f"not on this machine: {p}" for p in dict.fromkeys(missing)
        ]
        typer.echo(f"{event_id}: " + ("; ".join(notes) if notes else "pack complete"))
    typer.echo("freeze: " + ("refused" if reasons or stops else "nothing found that stops it"))
    for stop in stops:
        typer.echo(f"  - {stop}")
    _say_what_is_missing(goes_without)
    typer.echo(NOT_CHECKED)


@app.command("fetch-terrain")
def fetch_terrain_command(
    event: Annotated[str, typer.Argument(help="Event id of a pack.")],
    root: RootOption = Path("."),
) -> None:
    """Fetch a pack's terrain if it is missing, or compare it with its source. Uses the network."""
    from serac.benchmark.terrain import fetch_terrain, retrace_path

    try:
        inputs = load_inputs(root / PACKS_DIR, event)
        surfaces = {t.path: t for t in (inputs.terrain, inputs.path_terrain)}
        for terrain in surfaces.values():
            typer.echo(fetch_terrain(root, terrain))
        typer.echo(retrace_path(root, inputs))
    except SeracError as exc:
        raise _fail(exc) from exc


@app.command("baselines")
def baselines(
    root: RootOption = Path("."),
    out: Annotated[Path, typer.Option(help="Where the table goes.")] = BENCH / "baselines.json",
) -> None:
    """Score B1 to B5 and B7 on the real events. No simulation is involved."""
    from serac.benchmark.evaluate import baseline_table

    try:
        table = baseline_table(root, load_protocol(root))
    except SeracError as exc:
        raise _fail(exc) from exc
    path = out if out.is_absolute() else root / out
    _write_json(path, {"simulated": False, "score_units": "ln", "sites": table})
    path.with_suffix(".md").write_text(render_baselines(table), encoding="utf-8")
    typer.echo(f"wrote {path} and {path.with_suffix('.md').name}")


@app.command("twin")
def twin(
    root: RootOption = Path("."),
    benchmarks: Annotated[int, typer.Option(help="Synthetic benchmarks to draw.")] = 200,
    out: Annotated[Path, typer.Option(help="Where it goes.")] = BENCH / "twin_harness.json",
) -> None:
    """G13, harness half: recover known answers made by a stand-in forward model."""
    from dataclasses import asdict

    from serac.benchmark.twin import SITE_VOLUMES_M3, twin_test

    try:
        protocol = load_protocol(root)
    except SeracError as exc:
        raise _fail(exc) from exc
    result = twin_test(protocol, benchmarks=benchmarks, seed=protocol["design"]["seed"])
    document = {
        "provenance": "synthetic",
        "what": "Synthetic benchmarks drawn from the priors. The forward model is a formula, not "
        "the Voellmy solver, and no real event is involved.",
        "forward_model": "serac.benchmark.twin.plane_forward",
        "sites_per_benchmark": len(SITE_VOLUMES_M3),
        "passes": result.passes(),
        **asdict(result),
    }
    _write_json(out if out.is_absolute() else root / out, document)
    typer.echo(json.dumps(_plain(document), indent=2))


@app.command("shakedown")
def shakedown(root: RootOption = Path(".")) -> None:
    """Step 4: Aru-2, to find plumbing faults. Its output is never scored."""
    try:
        Runner(root, echo=typer.echo).shakedown()
    except SeracError as exc:
        raise _fail(exc) from exc


@app.command("freeze")
def freeze_command(root: RootOption = Path(".")) -> None:
    """Step 5: record the commit, the protocol and every pack hash before the first run."""
    try:
        record = freeze(root, commit=_clean_commit(root))
        _, goes_without = not_ready(root)
    except SeracError as exc:
        raise _fail(exc) from exc
    (root / FREEZE_PATH).write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    _say_what_is_missing(goes_without)
    typer.echo(f"wrote {FREEZE_PATH}; commit it before `serac benchmark run`")


@app.command("run")
def run(
    root: RootOption = Path("."),
    event: Annotated[list[str] | None, typer.Option(help="Resume with these only.")] = None,
) -> None:
    """Step 6: run and hash every event's forecast members. Nothing is scored."""
    try:
        Runner(root, echo=typer.echo).forecast(event)
    except SeracError as exc:
        raise _fail(exc) from exc


@app.command("evaluate")
def evaluate(
    root: RootOption = Path("."),
    out: Annotated[Path, typer.Option(help="Where the result goes.")] = BENCH / "result.json",
) -> None:
    """Steps 7 to 9: likelihood members, scores, rules R1 to R7, and Langtang last.

    Sensitivities: spread halved and doubled, no members without entrainment, tier F, the two
    other wet depths, and pooling within one class. Langtang: rule R8, and friction conditioned on
    it tried on the six sites. What lacks an input is reported as not evaluated, never as a pass.
    """
    from serac.benchmark.evaluate import registered_report

    path = out if out.is_absolute() else root / out
    try:
        document = registered_report(
            Runner(root, echo=typer.echo), lambda found: _write_json(path, found)
        )
    except SeracError as exc:
        raise _fail(exc) from exc
    for rule in document["primary"]["rules"]:
        typer.echo(f"{rule['rule']}: {rule['verdict']} ({rule['says']})")
    r8 = document["target"]["R8"]
    typer.echo(f"R8, not blind: {r8['verdict']} ({r8['says']})")
