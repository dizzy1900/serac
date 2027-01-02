"""From the files that the account command fetched to a finding for each place, in one command.

    uv run python scripts/bed_evidence_answer.py --dry-run
    uv run python scripts/bed_evidence_answer.py --work <an empty folder outside the repository>

It runs the steps in their order and stops at the first that fails. The first line only prints them.
It needs what `scripts/bed_evidence_earthdata.py` loaded; it asks for no login and reads no token.
The one thing it may load is the 30 m tiles that serac's ledger already names (SRTM, AW3D30 and the
masks of GLO-30), from their public addresses, each kept only if its sha256 is the recorded one.

It decides nothing: `reports/bed_evidence/PLAN.md` holds the rules, and by them no finding here can
recommend a bed. **It has never run on real windows.**
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.models.runout.terrain import ENSEMBLE_DEM_SHA256, find_corridor_dem

RAW = "data/raw/bed_evidence"
TILES = (
    "data/raw/dem_srtm_gl1/lhende-khola-trishuli",
    "data/raw/dem_aw3d30/lhende-khola-trishuli",
    "data/raw/dem_glo30_aux/lhende-khola-trishuli",
)


def crop(repo: Path) -> Path:
    """The ledgered GLO-30 crop of the beds, wherever it lies under its folder, by its sha256."""
    for path in sorted((repo / "data/raw/dem_glo30/lhende-khola-trishuli").rglob("*.tif")):
        if sha256_of_file(path) == ENSEMBLE_DEM_SHA256:
            return path
    return find_corridor_dem(repo)[0]  # not there: this says what to run


def steps(repo: Path, work: Path, dem: Path) -> list[list[str]]:
    """Every step as a command line. The laser step only when a laser file is held."""
    here = ["--repo", str(repo)]
    both = [*here, "--dem", str(dem), "--work", str(work)]
    out = [
        ["fetch_ledgered.py", *TILES, "--yes"],
        ["runout_bed_report.py", "layers", "--res", "60", *both],
        ["runout_bed_report.py", "layers", "--res", "30", *both],
        ["bed_evidence_report.py", "beds", *both],
        ["bed_evidence_report.py", "heights", *both],
    ]
    if any(any((repo / RAW / kind).glob("*.h5")) for kind in ("atl03", "gedi")):
        out += [
            ["river_levels_report.py", "floors", *both],
            ["bed_evidence_points.py", *here, "--work", str(work)],
        ]
    return [*out, ["bed_evidence_report.py", "results", *both]]


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--dem", type=Path, help="the ledgered corridor GLO-30 crop")
    parser.add_argument("--work", type=Path, default=Path("bed-evidence-work"))
    parser.add_argument("--dry-run", action="store_true", help="print the steps; run nothing")
    args = parser.parse_args()
    if not args.dry_run and not any((args.repo / RAW / "hma8m").glob("*.tif")):
        raise SystemExit("no 8 m window is held: run scripts/bed_evidence_earthdata.py first")
    dem = args.dem or Path("GLO-30-CROP")
    if args.dem is None and not args.dry_run:
        dem = crop(args.repo)
    todo = steps(args.repo, args.work, dem)
    for step in todo:
        print("python scripts/" + shlex.join(step))
    if args.dry_run:
        return
    args.work.mkdir(parents=True, exist_ok=True)
    for step in todo:
        print("now:", step[0], *step[1:2], flush=True)
        done = subprocess.run(
            [sys.executable, str(args.repo / "scripts" / step[0]), *step[1:]], check=False
        )
        if done.returncode:
            raise SystemExit(f"{step[0]} failed; nothing after it was run")


if __name__ == "__main__":
    main()
