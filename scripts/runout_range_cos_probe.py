"""How much does the bank slope in `cos_theta` cost the study? A supplement. NOT r.avaflow.

`uv run --with numba python scripts/runout_range_cos_probe.py
--run-retired-ensemble-on-refused-bed`. It refuses without that flag (gap 256).

Added after the design was frozen, following a lead from a parallel review; it is not one of the
design's members. The solver scales
gravity by the cosine of the full bed slope, cross-channel part included, so a cell beside a steep
bank is driven too weakly. The study kernel takes the same field. This measures the channel error
and then repeats three corridor members with `cos_theta` = 1. That is a bound, not a fix: it also
removes the legitimate reduction on the steep source slope.
"""

from __future__ import annotations

import argparse
import json
import math
from typing import Any

import numpy as np
import runout_range_kernel as kernel
import runout_range_study as study

from serac.models.runout.params import GRAVITY
from serac.models.runout.retired import FLAG, NOTICE, RetiredRunRefusedError, require_retired_run
from serac.models.runout.solver import VoellmySolver, terminal_velocity

MEMBERS = (
    "A-mu0.0025-v56-ce0.001-corrected",
    "A-mu0.0025-v56-ce0.001-production",
    "A-mu0.005-v56-ce0.001-corrected",
)
KEPT = ("arrival_min", "reach_km", "velocity_clipped_steps", "front_moving_at_end")


class UnitCosine(VoellmySolver):
    """The production solver's fields with gravity left at full strength everywhere."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.cos_theta = np.ones_like(self.cos_theta)


def channel(width_m: int, bank_m: float, exact: bool, dx: float = 60.0) -> float:
    """Corrected-flux speed over the analytic speed: 3% slope, 8 m deep, dry open banks."""
    slope, depth, mu, xi = 0.03, 8.0, 0.005, 1000.0
    n, cells = 300, round(width_m / dx)
    x = np.arange(n) * dx
    inside = np.zeros(cells + 6, dtype=bool)
    inside[3 : 3 + cells] = True
    bed = np.repeat((3000.0 - slope * x)[None, :], cells + 6, axis=0)
    bed[~inside] += bank_m
    mask = np.ones_like(bed, dtype=bool)
    mask[[0, -1], :] = False
    mask[:, 0] = False
    outflow = np.zeros_like(mask)
    outflow[inside, -2] = True
    h = np.zeros_like(bed)
    h[inside, 1:-1] = depth
    dzdy, dzdx = np.gradient(bed, dx)
    tan = np.full_like(bed, slope) if exact else np.hypot(dzdx, dzdy)
    result = kernel.solve(
        h, bed, mask, outflow, np.zeros_like(h), 1.0 / np.hypot(1.0, tan),
        np.repeat(x[None, :], cells + 6, axis=0), dx, GRAVITY, mu, xi, 0.0, 500.0, 2300.0,
        0.45, 0.02, 300.0, 400_000, 1e-4, 120.0, 0.0, 0.5, 60.0, True,
    )  # fmt: skip
    speed = float(result[2][inside, n // 2].mean())
    return round(speed / terminal_velocity(depth, math.atan(slope), mu, xi), 3)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(FLAG, dest="retired", action="store_true", help="Required.")
    try:
        require_retired_run(parser.parse_args(argv).retired)
    except RetiredRunRefusedError as exc:
        raise SystemExit(str(exc)) from exc
    planned = {m["id"]: m for m in study.members()}
    study.VoellmySolver = UnitCosine  # type: ignore[misc]
    rows = {}
    for key in MEMBERS:
        got = study.simulate(planned[key])
        rows[key] = {k: got[k] for k in KEPT}
    out = {
        "notice": NOTICE,
        "not_in_design": True,
        "channel_speed_over_analytic": [
            {
                "width_m": w,
                "bank_m": b,
                "cos_from_channel_slope": channel(w, b, True),
                "cos_from_full_bed_slope": channel(w, b, False),
            }
            for w, b in ((60, 150.0), (120, 150.0), (300, 150.0), (120, 30.0))
        ],
        "corridor_with_unit_cosine": rows,
    }
    (study.OUT / "cos_probe.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
