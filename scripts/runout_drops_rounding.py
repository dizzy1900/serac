"""How much the early arrivals behind T4 of ADR-0032 depend on millimetres in the bed.

Made-up valleys with drops that `scripts/runout_v_valleys.py` has already run, at the angles where
filled ground arrives earliest there. None is held out for a test of ADR-0032. Each is run again
as it was, with heights rounded to 1/16 m as in the event packs, and with 1 mm of random noise,
filled afterwards; the noise also without filling. The last change gives each cell the mean of the
sides in it, as real terrain has (the drops stay sharp). **No event is run.** Writes
`reports/v_valleys/drops_rounding.json`.

    python scripts/runout_drops_rounding.py      # one process, about half a minute
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from runout_v_valleys import GENTLE, LOW_FRICTION, STEEP, VOELLMY, Valley, effect, solve, with_drops

from serac.models.runout.params import SOLVER_NAME, SOLVER_VERSION

ROOT = Path(__file__).resolve().parents[1]
CASES = ((STEEP, LOW_FRICTION, 30.0, 600.0), (GENTLE, VOELLMY, 12.0, 300.0))
CELL, SEEDS = 30.0, 3


def rows() -> list[dict[str, Any]]:
    out = []
    for name, friction, drop, every in CASES:
        how: dict[str, Any] = {"friction": friction, "until": 1500.0}
        reference = solve(with_drops(Valley(name, 0.0, 20.0), drop, every), **how)
        for angle in (20.0, 31.0, 45.0):

            def lateness(change: Any, angle: float = angle, fill: bool = True) -> float | None:
                v = with_drops(Valley(name, angle, CELL), drop, every)  # noqa: B023
                v.bed = change(v.bed)
                return effect(solve(v, v.filled() if fill else v.bed, **how), reference)  # noqa: B023

            def shaken(seed: int) -> Any:
                return lambda z: z + 1e-3 * np.random.default_rng(seed).standard_normal(z.shape)

            v = with_drops(Valley(name, angle, CELL), drop, every)
            means = with_drops(Valley(name, angle, CELL, averaged=True), drop, every)
            out.append(
                {
                    "valley": name,
                    "mu": friction["mu"],
                    "drop_m": drop,
                    "every_m": every,
                    "cells_m": CELL,
                    "angle_deg": angle,
                    "deepest_pit_m": round(v.pits()[0], 3),
                    "as_drawn": effect(solve(v, **how), reference),
                    "pits_filled": lateness(lambda z: z),
                    "rounded_to_a_16th_then_filled": lateness(lambda z: np.round(z * 16) / 16),
                    "sides_averaged_over_the_cell": effect(solve(means, **how), reference),
                    "sides_averaged_then_filled": effect(
                        solve(means, means.filled(), **how), reference
                    ),
                    "one_mm_of_noise_then_filled": [lateness(shaken(k)) for k in range(SEEDS)],
                    "one_mm_of_noise_not_filled": [
                        lateness(shaken(k), fill=False) for k in range(SEEDS)
                    ],
                }
            )
    return out


def main() -> None:
    report = {
        "provenance": "simulated",
        "generator": "scripts/runout_drops_rounding.py",
        "solver": SOLVER_NAME,
        "solver_version": SOLVER_VERSION,
        "note": "Made-up valleys. Effects are arrival / reference - 1; null: no arrival in 1500 s.",
        "rows": rows(),
    }
    path = ROOT / "reports" / "v_valleys" / "drops_rounding.json"
    path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
