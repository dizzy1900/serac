# ADR-0027: Force-history config 0.4.0 repairs the kernels and constrains the force

Date: 2026-12-26. Number 0026 is taken on another branch.

## Status

**Tested and not accepted** (2026-12-26, `reports/m2/v0.4.0/README.md`). Rules F3, F5, F10, F11 and F12
of `reports/m2/PREREGISTRATION_v04.md`, which was committed before this code, are broken. The
default configuration is 0.1.0, and 0.2.1, which this text calls sealed, is opt-in like this one
(ADR-0018). The code stays as a candidate that can be run and may not be sealed.

## Context

Every M2 configuration up to 0.3.0 filters its Green's functions from t = 0, which damages them
(`RELEASE_STATUS.md` known gap 82). Repairing them alone is not enough: with whole kernels and real
noise, 0.3.0's smoothing returns a known 2e11 N force at 1.3 to 1.9 times its size. The two had to be
chosen together, on synthetics, under a new plan.

## Decision

A separate configuration, 0.4.0, with everything of 0.3.0 and one more block, `repair`:

| | 0.3.0 | 0.4.0 |
|---|---|---|
| Kernels | filtered from t = 0 | 600 s of zeros on both sides, filtered, both sides kept |
| Constraint | zero end points | zero end points and zero net impulse per component |
| Lambda | L-curve corner | largest marginal likelihood, noise level unknown |
| Horizontal rotation | azimuth at the source | direction of arrival (gap 91) |
| Runout bearing | net displacement of a unit mass; `validate-lfh` used the force azimuth | principal axis of the horizontal force, pointed along the largest horizontal momentum, everywhere |
| Impulse mass estimator | time from 5 % of peak force | twice the rise from half the peak momentum |
| IN.SHL | used | left out (gap 93) |
| Terrain profile | always | not when leaving out a station turns the bearing by over 30 degrees |

- **Earlier versions do not change.** The `repair` block exists only in 0.4.0 and is left out of the
  serialised form otherwise, so 0.2.1 and 0.3.0 keep their hashes and their damaged kernels. The
  kernel test passes for 0.4.0 and is a strict expected failure for the other two.
- **One offset.** `LfhConfig.greens_shift_samples` already allows for the padding. Code that reads an
  unfiltered response uses `unfiltered_shift_samples`.
- **The constraint is exact**: the unknowns live in a basis whose members each sum to zero.
- **The rules are code** in `serac.models.lfh.acceptance_v04`, and none holds when it finds nothing to
  measure. `scripts/run_lfh_acceptance_v04.py` runs them and opens held-out windows only.
- **Langtang 2026 and Blatten 2025 stay locked.** `invert_event` refuses both under every
  configuration with a noise model, and `validate-lfh` checks 0.4.0 as it does 0.3.0.

## Considered and not adopted

- One one-way filter on records and kernels: repairs the fault equally well, but changes the records.
- Penalising the force or its first difference: steadier direction, but long forces read low.
- The discrepancy principle: overshoots 2 to 7 times, because the misfit never reaches the noise.
- Weighting by the noise spectrum: raised peak over noise by about a quarter. Left for a later version
  so that this one tests the repair alone.
- A test that refuses sources too short for the band: nothing in the solution separated them.

## Consequences

- Whole kernels let more noise into the solution, so moderate sources refuse more often on R5.
- The recovered direction is sometimes reversed, and no refusal test notices (known gap 101).
- A source that does not come to rest within the 300 s window breaks the constraint.
- Pushes shorter than about 20 s read low, and nothing in the output says so for a given event.
