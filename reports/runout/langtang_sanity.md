# Langtang 2026 — comparison against the recorded transect arrivals

> NOT r.avaflow: flow depths, velocities and arrival times come from serac-swe-voellmy v0.2.0, a single-phase depth-averaged Voellmy-Salm solver implemented in this repository. r.avaflow could not be obtained (see infra/docker/ravaflow/README.md); cross-validation against r.avaflow is outstanding.

> **SUPERSEDED: produced by serac-swe-voellmy v0.2.0, not by the current solver (v0.5.0), and not re-run. v0.2.0 leaked momentum into dry banks and took the bed slope across channel walls, so flow in a straight channel between dry banks ran at 0.10 (60 m wide) to 0.83 (600 m) of the analytic speed on a 60 m grid. Its friction also stalled thin flow on steep ground. Against that, mass moved faster than the reported speed on open slopes, and material below its yield slope went on sliding downhill at zero reported speed until the run ended. The errors oppose each other, so neither the size nor the sign of the change in reach or arrival time is known.**

**This is a comparison, not an adjustment.** The ensemble design was frozen before this
comparison ran (design hash `ce679a8f93002433a4ca8d8e4608e53208fba023ea1ac4943777f28484dae183`, solver
`0.2.0`), no parameter was changed as a result of it, and no member
was selected, weighted or removed on the basis of these numbers. `validate-runout` greps this
file for the vocabulary that would describe it otherwise.

## What the event record holds

Every observed figure below is read from `data/events/langtang-lhende-2026.json` and none is written
in the code that produced this file. The record holds an arrival time for
**4 of 4 transects**, and that is what the comparison
compares against. Modelled arrivals come from modelled_arrival_min recorded in reports/runout/langtang_sanity.json (the per-member rasters were not on disk; no modelled number was recomputed).

| Transect | Recorded arrival (min after detachment) | `best` | Sources |
|---|---|---|---|
| `rasuwagadhi-gyirong` | 6.8-8.8 | 7 | `chwrr-2026-assessment-report-2`, `chadha-2026-jigu`, `gong-2026-hydrosphere`, `water-2026-18-2671`, `dahal-2026-eartharxiv`, `park-2026-eartharxiv`, `acharya-2026-eartharxiv` |
| `syabrubesi` | 12.8-22.8 | null | `chwrr-2026-assessment-report-2`, `ndrrma-2026-rdna`, `dahal-2026-eartharxiv`, `acharya-2026-eartharxiv`, `park-2026-eartharxiv`, `kp-2026-09-02-alert` |
| `betrawati` | 37.8-52.8 | null | `chwrr-2026-assessment-report-2`, `ndrrma-2026-rdna`, `water-2026-18-2671`, `dahal-2026-eartharxiv`, `acharya-2026-eartharxiv`, `park-2026-eartharxiv` |
| `galchhi` | 96-132 | null | `chwrr-2026-assessment-report-2`, `acharya-2026-eartharxiv`, `dahal-2026-eartharxiv`, `park-2026-eartharxiv` |

`rasuwagadhi-gyirong` carries a `best`; the comparison still uses the recorded `low`-`high` interval, not the `best` and not a midpoint.

### Transects with no recorded arrival time

None. Every transect the event record observes holds an arrival time, so every one of them is a comparison target.

## Modelled arrivals across the whole ensemble

Solver output over 230 members. No observation enters this table.

| Transect | Reaching | Modelled arrival range (min) | Median | Compared |
|---|---|---|---|---|
| `betrawati` | 0 / 230 | not reached by any member | — | yes |
| `galchhi` | 0 / 230 | not reached by any member | — | yes |
| `rasuwagadhi-gyirong` | 45 / 230 | 14.86 to 49.53 | 21.93 | yes |
| `syabrubesi` | 0 / 230 | not reached by any member | — | yes |

## Mismatch against the recorded arrivals

Positive means the model arrives **later** than the recorded interval; a modelled arrival inside
the recorded interval scores 0. Only the transects above with a recorded arrival appear here.

| Transect | Recorded | Reaching | Mismatch range (min) | Median | Closest abs |
|---|---|---|---|---|---|
| `betrawati` | 37.8-52.8 | 0 / 230 | not reached by any member | — | — |
| `galchhi` | 96-132 | 0 / 230 | not reached by any member | — | — |
| `rasuwagadhi-gyirong` | 6.8-8.8 | 45 / 230 | +6.06 to +40.73 | +13.13 | 6.06 |
| `syabrubesi` | 12.8-22.8 | 0 / 230 | not reached by any member | — | — |

## Closest member

Run `m0067-r060`, which reached 1 of the
4 transect(s) the record holds an arrival time for (`betrawati`, `galchhi`, `rasuwagadhi-gyirong`, `syabrubesi`),
with a mean absolute mismatch of 6.06 minutes.

| Transect | Modelled arrival (min) | Mismatch (min) |
|---|---|---|
| `betrawati` | not reached | — (not reached) |
| `galchhi` | not reached | — (not reached) |
| `rasuwagadhi-gyirong` | 14.86 | +6.06 |
| `syabrubesi` | not reached | — (not reached) |

Its parameters, for the record and for no other purpose:

```json
{
  "critical_shear_pa": 500.0,
  "entrainment_coefficient": 0.0009670823467262679,
  "ice_fraction": 0.39434782608695657,
  "mu": 0.04808186389857888,
  "release_elevation_band_m": [
    3645.6521739130435,
    4433.478260869565
  ],
  "release_volume_m3": 272019630.62978584,
  "xi_m_s2": 349.8794280098329
}
```

## What the mismatch is telling you

Three structural properties of the model bear directly on these numbers, and all three were
known before the comparison ran:

1. **The release is emplaced at rest on the corridor cells inside the release elevation band. The detachment scar, the free fall from the Langtang Lirung flank and the fragmentation that precede entry into the Lhende Khola are outside the model domain, so roughly 1,300 m of drop contributes no initial kinetic energy and modelled arrival times are biased late.** Arrival times are therefore biased late at every transect.
2. **Single-phase: the solver cannot represent two- or three-phase physics or phase separation between rock, ice and fluid. Ice melt, pore-pressure evolution and fluidisation are subsumed into the Voellmy coefficients, not resolved.** The observed cascade travelled roughly 100 km.
   On slope alone, 87.4% of this corridor's thalweg is below 4.57 degrees (median 0.42 degrees, 499 binned segments at 30 m), so a Voellmy Coulomb coefficient above 0.08 cannot sustain motion over most of it (measured, reports/runout/terrain.json).
   That does not rule out single-phase flow at lower coefficients: `reports/runout_range/REPORT.md`
   finds it does travel the corridor once a momentum loss at dry channel banks is removed.
   That loss is present in the solver that produced this ensemble, and by itself it makes arrivals later still. These members came from solver v0.2.0, whose confined-channel errors are numerical, so where they stopped is not evidence about single-phase physics. How far the current solver carries the flow is not known until the ensemble is re-run.
3. **30 m DEM: the Bhote Koshi gorge is under 60 m wide in places, so it spans fewer than two cells. Superelevation, run-up on valley walls and channel blocking are unresolved; damming numbers derived from deposit depth against channel geometry are order-of-magnitude indicators, not engineering estimates.**

Two errors of the scheme itself act on arrivals in opposite directions. The operator-splitting error
measured in `reports/runout/verification.json` put the modelled terminal velocity 8.7% below the
analytic Voellmy value at the production CFL of 0.45, on the one slope and depth it
was measured at. Against that, mass moved faster than the reported velocity, so their net effect on these arrivals is not known (`RELEASE_STATUS.md` gap 74).

r.avaflow cross-validation remains outstanding, so there is no independent simulator against
which to separate these structural biases from implementation error.
