"""What a runout forecast states about itself.

Kept apart from `forecast.py`, which imports torch, so that `validate-runout` can read the very text
a forecast carries without opening a checkpoint. That gate must not run a torch kernel:
`validate-discriminator` runs LightGBM in the same process first, each library brings its own OpenMP
runtime, and on macOS the first threaded torch kernel after that waits for ever.
"""

from __future__ import annotations

from serac.models.runout.params import (
    RESOLUTION_LIMITATION,
    SINGLE_PHASE_LIMITATION,
    SOLVER_NAME,
    not_ravaflow,
    superseded_notice,
)
from serac.models.runout.release import (
    RELEASE_AT_REST_ASSUMPTION,
    RELEASE_BAND_ASSUMPTION,
)
from serac.models.runout.terrain import CONDITIONING_ASSUMPTION, ERODIBLE_ASSUMPTION

DAMMING_NO_GEOMETRY = (
    "Damming not assessed (null, which does not mean no dam is expected): the caller supplied no "
    "valley geometry, and without bank heights a deposit depth says nothing about blocking."
)

PHYSICS_ASSUMPTIONS: tuple[str, ...] = (
    SINGLE_PHASE_LIMITATION,
    RESOLUTION_LIMITATION,
    CONDITIONING_ASSUMPTION,
    ERODIBLE_ASSUMPTION,
    RELEASE_AT_REST_ASSUMPTION,
    RELEASE_BAND_ASSUMPTION,
)
"""What holds for any forecast from this solver, however its members are summarised."""

FORECAST_ASSUMPTIONS: tuple[str, ...] = (
    *PHYSICS_ASSUMPTIONS,
    (
        "Intervals are the 5th and 95th percentile heads of the surrogate, trained with the "
        "pinball loss on the frozen ensemble. They are the model's own spread over that "
        "ensemble and do not include structural error in the solver, the DEM or the corridor "
        "geometry."
    ),
    (
        "The arrival times given at transects come from a separate network whose intervals carry "
        "no correction and whose coverage has never been scored. Its lowest quantile can be "
        "exactly zero, so a lower bound of 0 minutes is a property of the network, not a warning."
    ),
    DAMMING_NO_GEOMETRY,
)


def forecast_assumptions(*, solver_version: str, surrogate: str, design_hash: str) -> list[str]:
    """`assumptions[]` of a forecast from a surrogate trained on `solver_version`."""
    superseded = superseded_notice(solver_version)
    return [
        not_ravaflow(solver_version),
        *([superseded] if superseded else []),
        *FORECAST_ASSUMPTIONS,
        (
            f"Surrogate {surrogate} trained on the frozen ensemble of "
            f"{SOLVER_NAME} v{solver_version}"
            + (f" (design hash {design_hash})" if design_hash else "")
            + "; see reports/runout/surrogate_metrics.json for the measured gates."
        ),
    ]
