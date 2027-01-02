"""Set up a scratch copy of this repository with a MADE-UP valley, to rehearse the runout ensemble.

    python scripts/runout_rehearsal.py stage --to DIR

`stage` makes a shared git clone in DIR, puts the made-up valley of
`tests/fixtures/synthetic/runout_rehearsal/` into it, changes the constants listed in `EDITS`, and
commits. After that DIR is a repository in which the real launcher meets a made-up river bed that
nobody has accepted. Whoever rehearses then follows `docs/FROM_ANSWER_TO_RUN.md` in DIR, with

    cd DIR && export PYTHONPATH=DIR/src

so that the code of DIR runs, and not that of this repository. DIR has no remote. Nothing in it may
be pushed, and nothing it says is about a place.

**What differs from the real thing** is in `edits`, `SIZES` and `stage`, and nowhere else: where the
ground comes from, how many members there are, and limits that go with that number. The launcher,
the runner, the library, the forecaster and the solver are the real code. Two conditions are met by
made-up files and not by work: L2 (the copy says that the solver misses no test case) and L6.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path("tests/fixtures/synthetic/runout_rehearsal")
RUNOUT = Path("src/serac/models/runout")
SOLVER_TESTS = (
    "tests/unit/models/test_runout_solver_acceptance.py",
    "tests/unit/models/test_runout_solver_channels.py",
    "tests/unit/models/test_runout_solver_pools.py",
)
KEPT = (
    "/src/",
    "/scripts/",
    "/contracts/",
    "/reports/runout_v2/",
    "/docs/FROM_ANSWER_TO_RUN.md",
    "/docs/NEXT_WORKFLOWS.md",
    "/.gitignore",
    "/pyproject.toml",
    "/data/aoi/made-up-valley-rehearsal/",
    "/data/events/made-up-valley-rehearsal.json",
    "/tests/fixtures/synthetic/made-up-valley-rehearsal/",
    *(f"/{name}" for name in SOLVER_TESTS),
)
"""All that the scratch copy has of the working tree. Its git history is the whole one."""

EVENT = "data/events/made-up-valley-rehearsal.json"
NOT_ACCEPTED = "0" * 64
SIZES = {
    "library": (640, 16),
    "verification": (128, 4),
    "grid30": (32, 4),
    "bed_alt": (32, 3),
    "no_entrainment": (32, 2),
    "half_cfl": (8, 1),
    "dry_5mm": (8, 1),
    "repeat": (4, 1),
    "verification2": (128, 4),
}
"""Members of each block: registered, and here."""
SEED = 14_069
"""Of 1 to 20,000, the seed whose first 4, 8 and 16 members fill the plan's ranges of friction and
volume most evenly: the least sum of the three discrepancies (`scipy.stats.qmc.discrepancy`)."""

Edit = tuple[str, str, str]


def edits(made_up: ModuleType, hashes: dict[str, str]) -> list[Edit]:
    """`(file, old, new)`. Each old text has to be there exactly once."""
    aoi, bed = made_up.AOI_ID, made_up.BED_NAME
    named = f'''for bed in (
        NamedBed(
            "{bed}",
            "{hashes["60"]}",
            "{hashes["30"]}",
            "River bed `{bed}`: SYNTHETIC ground of a rehearsal. It is no place.",
        ),
'''
    return [
        (
            "terrain.py",
            'DEFAULT_AOI = "lhende-khola-trishuli"',
            f'DEFAULT_AOI = "{aoi}"',
        ),
        (
            "bed_check.py",
            'MAP_SHA256 = "f8c4e993a2b03b23963f90ad9ffedef0e42fbcef791ce403aba2ebe0b1dd005e"',
            f'MAP_SHA256 = "{hashes["map"]}"',
        ),
        (
            "bed_choice.py",
            "from serac.models.runout.bed import BEDS as SPECS\n",
            "from serac.models.runout.bed import BEDS\n",
        ),
        ("bed_choice.py", "    load_native_layers,\n    load_structures,\n", ""),
        ("bed_choice.py", "    find_corridor_dem,\n", ""),
        (
            "bed_choice.py",
            "from serac.models.runout.preregistration import (\n",
            "from serac.models.runout.made_up_valley import (\n"
            "    find_corridor_dem,\n    load_native_layers,\n    load_structures,\n)\n"
            "from serac.models.runout.preregistration import (\n",
        ),
        (
            "bed_choice.py",
            'DECISIONS_FILENAME = "owner_decisions.json"\n',
            'DECISIONS_FILENAME = "owner_decisions.json"\n'
            f'SPECS = {{**BEDS, "{bed}": replace(BEDS["patch-breach"], bed_id="{bed}")}}\n',
        ),
        ("bed_choice.py", "for bed in (\n", named),
        ("design_v2.py", 'DESIGN_V2_VERSION = "2.3.0"', 'DESIGN_V2_VERSION = "0.0.1"'),
        ("design_v2.py", "\nLIBRARY_SEED = 20261224", f"\nLIBRARY_SEED = {SEED}"),
        ("design_v2.py", "\nVERIFICATION_SEED = 20261225", f"\nVERIFICATION_SEED = {SEED + 1}"),
        (
            "design_v2.py",
            "SECOND_VERIFICATION_SEED = 20261226",
            f"SECOND_VERIFICATION_SEED = {SEED + 2}",
        ),
        ("design_v2.py", "EXTENSION_STEP = 128", "EXTENSION_STEP = 4"),
        ("design_v2.py", "EXTENSION_MAX = 640", "EXTENSION_MAX = 8"),
        ("design_v2.py", "ENOUGH_ARRIVED = 100", "ENOUGH_ARRIVED = 3"),
        ("ensemble_forecast.py", "MIN_WINDOW_MEMBERS = 128", "MIN_WINDOW_MEMBERS = 3"),
        ("library.py", "MIN_PAIRS = 10", "MIN_PAIRS = 2"),
        ("launch.py", 'Path("data/events/langtang-lhende-2026.json")', f'Path("{EVENT}")'),
        (
            "member_run.py",
            "provenance = Provenance.derived\n",
            "provenance = Provenance.synthetic\n",
        ),
    ]


def _once(text: str, old: str, new: str, where: str) -> str:
    if (found := text.count(old)) != 1:
        raise SystemExit(f"{where} holds {old!r} {found} times; this script has to follow it")
    return text.replace(old, new)


def smaller_blocks(text: str) -> str:
    """The number of members of each block in `design_v2.py`, which the blocks spell in two ways."""
    start, end = text.index("BLOCKS: tuple"), text.index("EXTENSION_STEP")
    head, body, tail = text[:start], text[start:end], text[end:]
    for name, (old, new) in SIZES.items():
        at = body.index(f'"{name}"')
        until = body.find("Block(", at)
        part = body[at : until if until > 0 else len(body)]
        changed = part.replace(f" {old},", f" {new},", 1)
        if changed == part:
            raise SystemExit(f"block {name!r} no longer has {old} members")
        body = body.replace(part, changed, 1)
    return head + body + tail


def load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    # no cache file may lie beside the fixture: every file there needs a row in the ledger
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def git(repo: Path, *arguments: str) -> str:
    who = ("-c", "user.name=rehearsal", "-c", "user.email=rehearsal@example.invalid")
    done = subprocess.run(
        ["git", "-C", str(repo), *who, *arguments], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def made_up_event() -> dict[str, Any]:
    """What L6 compares the design with. It repeats the design's own ranges and proves nothing."""
    return {
        "event_id": "made-up-valley-rehearsal",
        "provenance": "synthetic",
        "field_notes": {
            "source_volume_m3": {
                "public_estimates": [{"source_ref": "made-up", "low": 1.0e7, "high": 2.0e8}]
            }
        },
        "rock_fraction": {"low": 0.65, "high": 0.9},
    }


def python(repo: Path, code: str) -> str:
    """Run `code` with the sources of the scratch copy, and say what went wrong if it fails."""
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo,
        env={"PYTHONPATH": str(repo / "src"), "PATH": "/usr/bin:/bin", "HOME": str(repo)},
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        raise SystemExit(done.stderr)
    return done.stdout.strip()


HASHES = """
import json
from pathlib import Path
from serac.models.runout import bed_check, bed_choice
from serac.models.runout.made_up_valley import BED_NAME
repo = Path(".")
print(json.dumps({
    "60": bed_check.fingerprint(bed_choice._conditioned(repo, BED_NAME, 60.0)),
    "30": bed_check.fingerprint(bed_choice._conditioned(repo, BED_NAME, 30.0)),
    "map": bed_check.map_sha256(repo),
}))
"""
DESIGN = """
from pathlib import Path
from serac.models.runout.design_v2 import DESIGN_V2_DIR, write_design
write_design(Path(".") / DESIGN_V2_DIR)
"""


def stage(target: Path) -> None:
    if target.exists():
        raise SystemExit(f"{target} exists; nothing is overwritten")
    target = target.resolve()
    if target.is_relative_to(ROOT):
        raise SystemExit("the scratch copy has to lie outside this repository")
    subprocess.run(
        ["git", "clone", "-q", "--shared", "--no-checkout", str(ROOT), str(target)], check=True
    )
    git(target, "remote", "remove", "origin")
    git(target, "sparse-checkout", "set", "--no-cone", *KEPT)
    git(target, "checkout", "-q", "-B", "made-up-rehearsal")
    shutil.copy(ROOT / FIXTURE / "made_up_valley.py", target / RUNOUT / "made_up_valley.py")
    made_up = load(ROOT / FIXTURE / "made_up_valley.py", "made_up_valley")
    made_up.write_aoi(target)
    made_up.write_elevation(target)
    untouched = {p: p.read_text("utf-8") for p in (target / RUNOUT).glob("*.py")}

    def write(hashes: dict[str, str]) -> None:
        for path, text in untouched.items():
            for name, old, new in edits(made_up, hashes):
                if name == path.name:
                    text = _once(text, old, new, name)
            if path.name == "design_v2.py":
                text = smaller_blocks(text)
            path.write_text(text, encoding="utf-8")

    write(dict.fromkeys(("60", "30", "map"), NOT_ACCEPTED))
    hashes = json.loads(python(target, HASHES))  # of the beds as the copy builds them
    write(hashes)
    python(target, DESIGN)
    (target / EVENT).parent.mkdir(parents=True, exist_ok=True)
    (target / EVENT).write_text(json.dumps(made_up_event(), indent=2) + "\n", encoding="utf-8")
    for name in SOLVER_TESTS:
        (target / name).write_text(
            '"""MADE UP for a rehearsal: the real list is not empty."""\n\n'
            "UNMET: dict[str, str] = {}\n",
            encoding="utf-8",
        )
    draft = (ROOT / FIXTURE / "amendment-made-up-valley.md").read_text(encoding="utf-8")
    draft = draft.replace("HASH_60", hashes["60"]).replace("HASH_30", hashes["30"])
    (target / "reports/runout_v2/drafts/amendment-made-up-valley.md").write_text(draft, "utf-8")
    git(target, "add", "-A", "--", *[k.strip("/") for k in KEPT])
    git(target, "commit", "-q", "-m", "MADE UP: a rehearsal on a valley that is no place")
    sys.stdout.write(
        f"made-up valley staged; 60 m bed {hashes['60'][:12]}, 30 m bed {hashes['30'][:12]}\n"
        f"cd {target}\nexport PYTHONPATH={target / 'src'}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("stage",))
    parser.add_argument("--to", type=Path, required=True)
    args = parser.parse_args()
    stage(args.to)


if __name__ == "__main__":
    main()
