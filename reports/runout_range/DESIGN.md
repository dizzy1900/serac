# M4 short runout: range, physics or numerics? Study design

> **NOT r.avaflow.** Every number comes from `serac-swe-voellmy` v0.2.0, single-phase, run through
> `scripts/runout_range_kernel.py`. Cross-validation against r.avaflow is outstanding.

Written and committed before the runs in `design.json` (hash `d0d089c293255a48f4bf3f61dc3f562de8bbe7eebd62a03ced2d1f1b0e7e441c`).
The frozen 230-member ensemble in `reports/runout/` is read and never written.
Langtang arrivals are a comparison. No bound, member or flux was chosen from them.

## Question

The frozen ensemble reached at most 28.72 km of 100 km, and the write-ups put that down to
single-phase physics. Three explanations compete:

| | Claim | What would show it |
|---|---|---|
| Range | `mu` was sampled from 0.02 to 0.30, and runs stopped at 3600 s | the unmodified scheme reaches the last transects once `mu` and the limits are widened |
| Physics | one Voellmy phase cannot travel this corridor at any `mu` | no member reaches them, even with a flux that reproduces the analytic Voellmy speed |
| Numerics | the scheme adds a drag the equations do not contain | the unmodified scheme falls short and the corrected one does not |

## What was already known when this was written

Scoping came first, so this is a confirmation at scale and not a blind test.

1. **Eight probes at one centre vector** (`mu` 0.0025, 56 million m3, `c_e` 1e-3, `xi` 1000, 60 m, 4 h).
   The production scheme reached 71 km. Making it nearly frictionless made it *slower* (51 km), and
   so did raising `xi` to 6000 (66 km). A model limited by its rheology cannot do that.
2. **A straight 2% channel with steep dry banks.** The production solver runs at 0.07 of the
   analytic Voellmy speed when the channel is 60 m wide, 0.13 at 120 m and 0.90 at 600 m, on the
   60 m grid. With walls in place of banks it is 0.98 at every width. The committed terminal-velocity
   check uses a sheet with no banks, so it cannot see this.
3. **Cause.** The Lax-Friedrichs viscosity acts on momentum at every open face, including one between
   a wet cell and a dry bank above the water. No mass crosses, but momentum does, and it is zeroed in
   the dry cell. The kernel's `corrected` flux changes that one term and nothing else. It gives 0.98
   to 0.99 at every width and keeps a lake at rest (`kernel_verification.json`).
4. **Three probes with the corrected flux** reached the outlet at `mu` 0.0025 (`xi` 1000 and 6000) and
   48 km at `mu` 0.02. Their transect times were seen. The correction had already been fixed by the
   channel test, and nothing was changed afterwards.

## Runs

All at 60 m to 14,400 s unless stated, each with the `production` and the `corrected` flux.

| Block | Runs | Varies |
|---|---|---|
| A | 2 x 45 | `mu` 0.001, 0.0025, 0.005, 0.01, 0.02 x volume 27, 56, 116 million m3 x `c_e` 0, 1e-3, 1e-2, at `xi` 1000 |
| X | 2 x 15 | the same `mu` x `xi` 500, 3000, 6000, at the centre volume and `c_e` |
| N | 2 x 4 | centre vector with CFL 0.225, velocity cap 300 m/s, dry depth 5 mm, and a 30 m grid |
| F | 2 x 74 | every third 60 m member of the frozen ensemble, its own parameters, longer limits |

Fixed: ice fraction 0.2, release band 3800 to 4600 m, critical shear 500 Pa. Block F keeps each
member's own values.

**Arrival** is the first time any cell within 125 m of the transect's chainage is deeper than 0.5 m. The
frozen ensemble used first wetting at 2 cm, which a film can satisfy. **Limits:** the kinetic stop is
lowered from 1e-3 to 1e-6 of the peak, and each row records where the frozen rules (3600 s, 1e-3)
would have ended the run.

## Reading the result

- Range, physics or numerics is decided by the count of block A and X members that reach Galchhi
  (97 km) under each flux, and by how block F splits between longer limits and the corrected flux.
- If the 30 m or half-CFL run moves the corrected Galchhi or Betrawati arrival by more than 20%, no
  arrival time from this study is quoted as resolved.
- Reaching a transect is not validation. A `mu` below 0.005 is an effective value that stands in for
  pore pressure, melt and grain-contact effects this model does not resolve.
