# ADR-0021: Force-history config 0.3.0 measures noise and tests prediction

Date: 2026-12-24. Written as ADR-0019 and renumbered at the merge with `main`; commits before that use
the old number.

## Status

**Tested and not accepted** (2026-12-24, `reports/m2/v0.3.0/README.md`). Rules P4 and P5 of
`reports/m2/PREREGISTRATION_v03.md`, which was committed before any of this code, are broken. The
default configuration is 0.1.0, and 0.2.1 is opt-in like this one (ADR-0018). The code stays as a candidate that can be run and may not be
sealed; `validate-lfh` enforces that.

## Context

Under 0.2.1 the four multiband reproductions gave two computed results and two refusals, and
the refusals traced to channels without signal. ADR-0018 left that open: "The underlying
weakness is the 1/RMS weighting itself." A trace that is only noise gets the same say as a trace
with a clear arrival, and a quiet dead one gets more.

The single 0.20 fit floor is also weak in the other direction. A single force at a landslide can
explain a fifth of the variance of an unrelated earthquake's wave train.

## Decision

Two clauses of ADR-0018 are replaced for config 0.3.0 and later. 0.2.1 keeps them.

| ADR-0018 | 0.3.0 |
|---|---|
| "no signal-to-noise cut is added" | a channel is used only if its data-window RMS is at least twice its median noise RMS |
| weights of one over RMS | `1 / sqrt(n^2 + 0.3^2 max(rms^2 - n^2, 0))` |

Also new: two hours of record before origin, one sensor per station, and five refusal tests
(geometry, fit, leave-one-station-out prediction, supporting stations, amplitude over noise),
all evaluated and reported even when one fails. The constants, their reasons and which were
chosen after seeing data are in section 5 of the pre-registration. `min_stations`,
`max_azimuthal_gap_deg` and `min_variance_reduction` are unchanged.

- **One code path decides.** Events, noise windows and earthquake windows all go through
  `serac.models.lfh.pipeline.screen`.
- **0.2.1 stays reproducible.** `config_for_version("0.2.1")` has its sealed hash. The `noise`
  block exists only when `config_version` is `0.3.0`, and is left out of the canonical JSON
  otherwise. `serac lfh invert --config-version 0.3.0` writes to `reports/m2/v0.3.0/`, never over
  the 0.2.1 reports.
- **Langtang 2026 and Blatten 2025 are locked out in code.** Both were scored under 0.2.1, so
  neither is blind to M2 any more and neither can validate this version. `invert_event` raises
  for them under 0.3.0 before it opens a file.

## Readings of the pre-registration fixed here, before any 0.3.0 result

The pre-registration leaves these open or says them loosely.

1. **Taper.** "The 0.2.1 settings" include a 5 % taper, which is 51 s on the 0.2.1 record. On the
   longer record 5 % would reach 405 s in from each end and damp the data window. The length, 51 s, is
   kept rather than the percentage.
2. **Noise blocks** are counted back from 300 s before origin, so block k is the same stretch of
   time on every channel. R5 needs windows common to all channels.
3. **R2-R5 judge the published solution**, the 1 s basis one at the chosen node, not the 5 s
   basis of the grid search.
4. **Bootstrap draws** with a different corner filter the whole record again and cut it
   afterwards, as the main run does.
5. **Duration** in the published history is the 5-95 % span of cumulative squared force under
   0.3.0. The older figure is in the run payload as `duration_above_5pct_of_peak_s`. The
   `force-history` contract does not change. Duration stays labelled not validated.
6. **"The same lambda"** in leave-one-station-out is serac's normalised lambda, which is scaled
   by the trace of the normal matrix being solved. Without a station the matrix is smaller and
   the penalty shrinks with it.
7. **A usable null window** (P1) is one whose channels meet the geometry limits before the
   noise gate. Windows that do not are run and listed, but do not count towards the 1,500.
8. **The 40 windows before a multiband set** are evenly spaced from 8 h to 1 h before origin.
9. **P5 near field** is judged for each of the three station sets separately, at each force, on
   the median over every realisation that reaches an inversion, computed or refused. That is
   stricter than pooling the sets. The noise comes from every second one of those 40 windows. At the Chamoli geometry the forces are 5e11, 1e12 and 3e12 N.
10. **The median runout bearing** (P4) is the median over the bootstrap draws of serac's own
    runout bearing, the net displacement of a unit mass. It is not the force azimuth turned
    around.

**Correction, after the run.** Reading 10 overlooked that `validate-lfh` compares the published
bearing with the force azimuth turned by 180 degrees. P4 holds by that definition and is broken by
reading 10. The reading was not changed after its result was known. P5 is broken regardless.

**Also found after the run**: the band-pass damages the Green's functions in this and every earlier
version (`RELEASE_STATUS.md` known gap 82), so its forces, masses and bearings are unreliable. The
kernels are not changed here. That needs a new pre-registration and a new choice of regularisation.

The rules are code in `serac.models.lfh.acceptance`; `scripts/run_lfh_acceptance.py` runs them.

## Consequences

- An event needs about 2 h 15 min of record. A live system would need that buffer.
- Sensitivity falls. A moderate event on a sparse network refuses, by design.
- The reference value of a passing fit changes meaning: it is a fit to channels already known to
  carry signal, so 0.20 is easier to reach than under 0.2.1. The prediction tests carry the
  burden instead.
