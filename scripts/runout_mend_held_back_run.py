"""Runs the beds that were held back, once, with v0.7.0 and with one other setting.

    nice -n 19 python scripts/runout_mend_held_back_run.py --switches '["..."]' --status TEXT \
        --decided-at COMMIT --out FILE

The other setting is a frozen candidate if there is one. If it was decided that none is frozen,
it is the switches that were measured and refused, run beside v0.7.0 to see whether the causes
that were found hold on beds the measuring agent had not seen. `--status` says which.

The beds are in `scripts/runout_mend_held_back.py`, which a separate AI agent designed and the
measuring agent committed unread. This program was written without opening that file: it uses only
what the plan fixed, `BEDS[name]` with `family`, `kind`, `solve(dx)`, `reference` and `note`.
`reports/runout/SOLVER_MEND_PLAN.md`, section 6.3, says how the result is judged.

Every bed is made up. No Langtang arrival or reach is read or used. Not r.avaflow.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
for folder in (REPO, REPO / "tests" / "unit" / "models", REPO / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from serac.models.runout.solver_mend import switched  # noqa: E402

CELLS_M = (60.0, 30.0)
REST_REFERENCE_M = 7.5
ARRIVAL_AREA_M2 = 30.0
"""What an arrival needs per metre of width: 0.5 m over 60 m."""


def attempt(run: Any, *args: Any) -> dict[str, Any]:
    try:
        found: dict[str, Any] = run(*args)
    except Exception as error:  # a bed that a setting cannot run is a result
        return {"failed": f"{type(error).__name__}: {error}"}
    return found


def measure(switches: list[str]) -> dict[str, Any]:
    import runout_mend_held_back as held

    found: dict[str, Any] = {}
    for name, bed in held.BEDS.items():
        started = time.process_time()
        entry: dict[str, Any] = {"family": bed.family, "kind": bed.kind, "note": bed.note}
        if bed.reference is not None:
            entry["reference"] = attempt(bed.reference)
        for setting, names in (("v0.7.0", []), ("other setting", switches)):
            cells = (*CELLS_M, REST_REFERENCE_M) if bed.kind == "rest" else CELLS_M
            runs = {}
            for dx in cells:
                if names:
                    with switched(*names):
                        runs[f"{dx:g}"] = attempt(bed.solve, dx)
                else:
                    runs[f"{dx:g}"] = attempt(bed.solve, dx)
            entry[setting] = runs
        entry["processor_s"] = round(time.process_time() - started, 1)
        found[name] = entry
        sys.stdout.write(f"{len(found)}/{len(held.BEDS)} {bed.family} {entry['processor_s']} s\n")
        sys.stdout.flush()
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--switches", required=True, help="JSON list of switch names")
    parser.add_argument("--status", required=True, help="frozen candidate, or refused and why")
    parser.add_argument("--decided-at", required=True, help="the commit that fixed the setting")
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    if options.out.exists():
        raise SystemExit(f"{options.out} exists: the held-back beds are run once")
    switches = json.loads(options.switches)
    record = {
        "other_setting": switches,
        "status_of_the_other_setting": options.status,
        "decided_at_commit": options.decided_at,
        "cells_m": list(CELLS_M),
        "beds": measure(switches),
    }
    options.out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {options.out}\n")


if __name__ == "__main__":
    main()
