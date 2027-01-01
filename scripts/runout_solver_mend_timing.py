"""Time per step of the two switches that were measured as candidates, against v0.7.0.

    nice -n 19 python scripts/runout_solver_mend_timing.py --out FILE

Three repeats of each run, the median taken, all in one process one after the other. The machine
is shared, so these are rough. The dry depth is a setting, so it is timed with the compiled step
as well; "no fall gain" has no compiled form and is timed against the reference step only.
Every bed is made up. Not r.avaflow.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import runout_arrival_effects as ae  # noqa: E402
import runout_l2_evidence as ev  # noqa: E402

from serac.models.runout.solver_mend import switched  # noqa: E402

REPEATS = 3


def beds(dx: float) -> dict[str, dict[str, Any]]:
    """A pass near the top for 150 s, and the wavy floor of the pool tests for 600 s, in a strip
    twelve cells wide so that a step costs what it costs on a grid and not on three rows."""
    rows = np.ones((12, 1))
    found = {}
    row = ae.pass_bed("even 10%", 1.15)
    _, bed, h, q = ae.cells_of(row, dx)
    found["pass at 1.15 of the head, 10 %"] = {
        "bed": bed * rows, "h0": h * rows, "hu": q * rows, "mu": row.mu, "xi": row.xi,
        "t_end": 150.0,
    }  # fmt: skip
    row = ae.pool_bed(ev.POOL_2)
    _, bed, h, q = ae.cells_of(row, dx)
    found["wavy floor, 3 m every 400 m"] = {
        "bed": bed * rows, "h0": h * rows, "hu": q * rows, "mu": row.mu, "xi": row.xi,
        "t_end": 600.0,
    }  # fmt: skip
    return found


def timed(bed: dict[str, Any], dx: float, dry: float) -> tuple[float, int]:
    steps = [0]

    def probe(t: float, dt: float, h: Any, u: Any, v: Any) -> None:
        steps[0] += 1

    options = {k: v for k, v in bed.items() if k not in ("bed", "h0")}
    started = time.perf_counter()
    ae.march(bed["bed"], bed["h0"], dx=dx, dry=dry, probe=probe, **options)
    return time.perf_counter() - started, steps[0]


def measure() -> dict[str, Any]:
    found: dict[str, Any] = {}
    settings: dict[str, tuple[list[str] | None, float]] = {
        "v0.7.0, compiled": (None, 0.02),
        "dry depth 0.001 m, compiled": (None, 0.001),
        "v0.7.0, reference step": (["plain"], 0.02),
        "dry depth 0.001 m, reference step": (["plain"], 0.001),
        "no fall gain, reference step": (["no fall gain"], 0.02),
    }
    for dx in (60.0, 30.0):
        for name, bed in beds(dx).items():
            timed(bed, dx, 0.02)  # the first run compiles
            entry: dict[str, Any] = {}
            for setting, (names, dry) in settings.items():
                runs = []
                for _ in range(REPEATS):
                    if names is None:
                        runs.append(timed(bed, dx, dry))
                    else:
                        with switched(*names):
                            runs.append(timed(bed, dx, dry))
                seconds = statistics.median(r[0] for r in runs)
                entry[setting] = {
                    "steps": runs[0][1],
                    "seconds": round(seconds, 3),
                    "ms_per_step": round(1000.0 * seconds / runs[0][1], 3),
                }
            for setting, base in (
                ("dry depth 0.001 m, compiled", "v0.7.0, compiled"),
                ("dry depth 0.001 m, reference step", "v0.7.0, reference step"),
                ("no fall gain, reference step", "v0.7.0, reference step"),
            ):
                entry[setting]["time_per_step_against_v0.7.0"] = round(
                    entry[setting]["ms_per_step"] / entry[base]["ms_per_step"], 2
                )
                entry[setting]["whole_run_against_v0.7.0"] = round(
                    entry[setting]["seconds"] / entry[base]["seconds"], 2
                )
            found[f"{name}, {dx:g} m cells"] = entry
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    options.out.write_text(json.dumps(measure(), indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {options.out}\n")


if __name__ == "__main__":
    main()
