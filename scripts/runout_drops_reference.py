"""How early filled ground is over drops, against the reference that T4 of ADR-0032 asks for.

`remedies.json` and `drops_rounding.json` compare flow over drops with the same valley along the
grid at 20 m cells. T4 compares it with 10 m cells, and its nearest case with 5 m. This runs only
those references, along the grid, and works the stored arrivals out again against them. The
valleys are the ones `scripts/runout_v_valleys.py` has run. None is held out for a test of
ADR-0032, and **no event is run**. Writes `reports/v_valleys/drops_reference.json`.

    python scripts/runout_drops_reference.py      # one process, about three minutes
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from runout_v_valleys import GENTLE, STEEP, Valley, solve, with_drops

from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

FOLDER = Path(__file__).resolve().parents[1] / "reports" / "v_valleys"
CELLS = (20.0, 10.0)
FINEST = {(STEEP, 0.005, 30.0), (GENTLE, 0.03, 12.0)}
"""The two cases that the revision of ADR-0032 rests on, also at 5 m cells."""
XI = {0.005: 1000.0, 0.03: 800.0}
KINDS = ("as_drawn", "pits_filled", "sides_averaged_over_the_cell", "sides_averaged_then_filled")


def against(effect_at_20: float | None, references: dict[float, float]) -> dict[str, float] | None:
    """A stored effect against 20 m cells, against each of the references."""
    if effect_at_20 is None:
        return None
    arrival = (1.0 + effect_at_20) * references[20.0]
    return {f"{dx:.0f} m": round(arrival / found - 1.0, 2) for dx, found in references.items()}


def main() -> None:
    stored = json.loads((FOLDER / "remedies.json").read_text(encoding="utf-8"))
    means = json.loads((FOLDER / "drops_rounding.json").read_text(encoding="utf-8"))
    references: dict[tuple[str, float, float], dict[float, float]] = {}
    rows: list[dict[str, Any]] = []
    for row in stored["valleys_with_drops"]:
        case = (row["valley"], row["mu"], row["drop_m"])
        if case not in references:
            friction = {"mu": row["mu"], "xi": XI[row["mu"]]}
            found = {}
            for dx in (*CELLS, 5.0) if case in FINEST else CELLS:
                valley = with_drops(Valley(row["valley"], 0.0, dx), row["drop_m"], row["every_m"])
                arrival = solve(valley, friction=friction, until=1500.0)
                assert arrival is not None
                found[dx] = arrival
            references[case] = found
        if row["angle_deg"] == 0.0:
            continue
        twin = next(
            (
                m
                for m in means["rows"]
                if (m["valley"], m["mu"], m["drop_m"]) == case
                and (m["cells_m"], m["angle_deg"]) == (row["cells_m"], row["angle_deg"])
            ),
            {},
        )
        both = row | twin
        names = ("valley", "mu", "drop_m", "every_m", "cells_m", "angle_deg")
        effects = {kind: against(both[kind], references[case]) for kind in KINDS if kind in both}
        rows.append({name: row[name] for name in names} | effects)
    report = {
        "provenance": "simulated",
        "generator": "scripts/runout_drops_reference.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": "Made-up valleys. Effects are arrival / reference - 1, for each cell size of the "
        "reference; null: no arrival in 1500 s. Arrivals are those of remedies.json and "
        "drops_rounding.json; only the references were run here.",
        "references_s": [
            {"valley": name, "mu": mu, "drop_m": drop}
            | {f"{dx:.0f} m": round(found, 1) for dx, found in per_cell.items()}
            for (name, mu, drop), per_cell in references.items()
        ],
        "rows": rows,
    }
    path = FOLDER / "drops_reference.json"
    path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
