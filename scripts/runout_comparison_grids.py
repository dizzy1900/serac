"""Make the grids of the planned comparison with r.avaflow, or check them against their checksums.

    python scripts/runout_comparison_grids.py write [--only C1-S-60m ...]
    python scripts/runout_comparison_grids.py check

`write` puts `bed.asc`, `depth.asc`, `speed_x.asc` and `speed_y.asc` of every run into
`reports/ravaflow_comparison/grids/<run>/`, which git ignores, and the checksums of all of them
into `reports/ravaflow_comparison/grids.sha256`, which is committed. A list that is there is never
replaced, only compared, unless `--new-list` is given. With `--only` it makes those runs.
`check` makes every grid again in memory and compares, writing nothing.
`shasum -a 256 -c ../grids.sha256` inside the folder checks the files themselves.

All of it is made-up ground (provenance: synthetic). No solver is run, serac's or r.avaflow's.
The rules are in `reports/ravaflow_comparison/PREREGISTRATION.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections.abc import Iterator
from pathlib import Path

from serac.models.runout.comparison_cases import Run, all_runs, build, to_grass_ascii

HOME = Path(__file__).resolve().parents[1] / "reports" / "ravaflow_comparison"
FIELDS = ("bed", "depth", "speed_x", "speed_y")


def files_of(run: Run) -> Iterator[tuple[str, bytes]]:
    """`(name, content)` of each file of a run, one at a time."""
    grids = build(run)
    for field in FIELDS:
        yield f"{run.name}/{field}.asc", to_grass_ascii(getattr(grids, field), grids.dx)


def line_of(name: str, content: bytes) -> str:
    return f"{hashlib.sha256(content).hexdigest()}  {name}"


def main(arguments: list[str] | None = None, home: Path = HOME) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("what", choices=("write", "check"))
    parser.add_argument("--only", nargs="+", default=None)
    parser.add_argument("--new-list", action="store_true", help="replace grids.sha256")
    options = parser.parse_args(arguments)
    runs = all_runs()
    if options.only is not None:
        unknown = set(options.only) - {run.name for run in runs}
        if unknown:
            parser.error(f"no such run: {', '.join(sorted(unknown))}")
        runs = [run for run in runs if run.name in options.only]
    lines, size = [], 0
    for run in runs:
        for name, content in files_of(run):
            lines.append(line_of(name, content))
            size += len(content)
            if options.what == "write":
                path = home / "grids" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    listed = home / "grids.sha256"
    new = options.new_list or not listed.exists()
    if options.what == "write" and options.only is None and new:
        listed.write_text("\n".join(lines) + "\n", encoding="ascii")
    kept = set(listed.read_text(encoding="ascii").splitlines()) if listed.exists() else set()
    wrong = [line.split()[1] for line in lines if line not in kept]
    if options.only is None:
        wrong += sorted({line.split()[1] for line in kept} - {line.split()[1] for line in lines})
    sys.stdout.write(f"{len(runs)} runs, {len(lines)} files, {size / 1e6:.0f} MB\n")
    for name in wrong:
        sys.stdout.write(f"not as listed in {listed.name}: {name}\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
