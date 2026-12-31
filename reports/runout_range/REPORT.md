# Range or physics? Why M4's runout is short

**NOT r.avaflow.** Everything here, except the cross-check section, comes from `serac-swe-voellmy` v0.2.0, a single-phase Voellmy
solver, and a compiled copy of it. Langtang arrival times appear once, as a comparison. No parameter
was chosen from them.

## Answer

**Neither physics nor range alone. It is the parameter range, the 3600 s time limit and a numerical
error, together.** Single-phase Voellmy flow can travel this corridor. The repository's earlier
claim that it cannot was wrong and has been corrected.

Members of the low-friction grid (blocks A and X, `mu` 0.001 to 0.02) that reach each transect within
four hours, out of 60 for each flux:

| Flux | Rasuwagadhi | Syabrubesi | Betrawati | Galchhi (97 km) |
|---|---|---|---|---|
| Production v0.2.0 | 60 | 60 | 33 | **0** |
| Corrected | 60 | 60 | 49 | **23** |

- **Widening the range is not enough.** With the production flux, no member reaches Galchhi at any
  `mu`, volume, entrainment or `xi` tested. The furthest gets to 92 km in four hours.
- **Fixing the flux is not enough.** On 74 frozen members with their own parameters and the frozen
  3600 s limit, the median reach barely moves (15.2 to 15.6 km). The maximum rises from 28.7 to
  42.2 km, and none reaches Betrawati.
- **All three together are enough.** With a longer run and the corrected flux, 21 of 24 members reach
  Galchhi at `mu` of 0.0025 or less. At 0.005 it is marginal (2 of 12, both after 197 minutes), and
  at 0.01 or more none do.

**10,000-member run: no-go.** It would sample a known solver error over a range that leaves out the
friction values both preprints use in the gorge.

## The numerical error

The solver smooths momentum between neighbouring cells to stay stable. It also does this between a
wet channel cell and the dry, higher bank beside it. No mass crosses, but momentum does, and the dry
cell discards it. In a narrow gorge this acts as a strong extra drag. A finer grid reduces it only
where the channel becomes several cells wide. This gorge stays one or two cells wide at 30 m, so the
committed 60 to 30 m convergence check could not reveal it: here too, the production centre case
moves only from 71.0 to 71.7 km.

Speed in a straight 2% channel, as a share of the analytic Voellmy speed:

| Channel | Production | Corrected |
|---|---|---|
| 60 m wide, 60 m grid | 0.07 | 0.98 |
| 120 m wide, 60 m grid | 0.13 | 0.98 |
| 120 m wide, 30 m grid | 0.46 | 0.99 |
| 600 m wide, 60 m grid | 0.90 | 0.98 |

The corrected flux applies the smoothing only to the depth above the higher bed. It lives in
`scripts/runout_range_kernel.py`. The production solver has not been changed.

## Arrivals with the corrected flux

Minutes after release; minimum, median and maximum over the members that arrive. Each row has 12
members, across volume, entrainment and `xi`.

| `mu` | Rasuwagadhi | Syabrubesi | Betrawati | Galchhi | Median reach |
|---|---|---|---|---|---|
| 0.001 | 4 / 5.5 / 7 | 12 / 18 / 33 | 37 / 57 / 167 | 96 / 139 / 219 (11 of 12) | 99.9 km |
| 0.0025 | 4 / 5.5 / 7 | 12 / 19 / 36 | 39 / 60 / 193 | 117 / 151 / 226 (10 of 12) | 99.9 km |
| 0.005 | 4 / 5.5 / 7 | 13 / 20 / 41 | 45 / 64 / 112 (11 of 12) | 197 / 218 / 238 (2 of 12) | 94.3 km |
| 0.01 | 4 / 6 / 8 | 16 / 24 / 59 | 58 / 82 / 176 (11 of 12) | none | 79.3 km |
| 0.02 | 5 / 6.5 / 13 | 23 / 41 / 166 | 128 / 134 / 168 (3 of 12) | none | 47.2 km |

- **Volume:** Galchhi is reached by 4 of 15 block A members at 27 million m³, 5 of 15 at 56 and 8 of
  15 at 116. The frozen write-up said volume did not matter. At low friction it does.
- **Entrainment:** more of it helps reach here, even though serac's closure slows the flow by making
  it pick up material at rest. The added depth outweighs that. The closure cannot represent erosion
  that adds momentum, which is what one of the preprints proposes.

## Is the low-friction result limited by something else?

| Check | Result |
|---|---|
| Time limit | It matters. At 3600 s, no corrected low-friction member has reached Galchhi and 19 of 60 have reached Betrawati. After four hours 40 of 60 fronts were still moving, so counts at the far transects are lower bounds. |
| Velocity cap (120 m/s) | Not a limit for the corrected flux: 10 of 60 members touch it, never after 134 s, and raising it to 300 m/s changes no arrival. The production flux touches it in all 60 members, as late as 8,246 s. |
| Numerical friction, by grid | Corrected centre case at 30 m: Betrawati +4%, Galchhi -7%. Half the time step: about 1%. All inside the 20% rule set in the design. |
| Dry threshold | 5 mm instead of 20 mm: arrivals change by 1 to 2%. |
| Kinetic stop rule | The frozen rule (1e-3 of peak) would have fired in 40 of 60 corrected members. In 27 of them the front went on by more than 1 km. |
| Mass | Worst relative error 8e-14. |

**Three known flaws remain in the corrected runs.** The production solver has all three too.

- **Bank slope in `cos_theta`.** Gravity is scaled by the full bed slope, cross-channel part
  included. A 120 m channel between 150 m banks therefore runs at 0.77 of the analytic speed, even
  with the corrected flux. The channel table above used the exact slope and does not show this. On
  the real corridor the effect is small: setting the cosine to 1 moves arrivals by about 5% at
  Rasuwagadhi, 2% at Syabrubesi and under 1% beyond. This was checked after the design was frozen,
  on three members (`cos_probe.json`).
- **Creep.** The scheme's mass smoothing acts on the water surface, so on a slope it moves water
  downhill even when the flow is at rest. A layer 1 m deep on a 1% slope creeps at about 1 m/s on a
  60 m grid. It adds 5% to the speed in a straight channel. In the frozen replay, members with `mu` of
  0.08 or more drift from about 12 to 23 km after their kinetic energy is spent. That is not runout,
  so this report quotes the frozen replay at 3600 s only. It can also help the slowest low-friction
  arrivals, so treat arrivals after about three hours as uncertain.
- **Corners on the grid.** A one-cell channel that runs diagonally becomes a staircase, and the flow
  loses speed at each turn. The corrected flux keeps 40% of the analytic speed there, and 73% when
  the channel is wider. A 30 m grid has the same corners, so the grid check above cannot show this.
  It makes corrected arrivals late, by an amount this study did not measure.

## What the two preprints support

Neither is peer reviewed. Both were read in full, and both DOIs were resolved through Crossref on
2026-12-24.

| | Park, [10.31223/x5250r](https://doi.org/10.31223/x5250r) (v2) | Dahal et al., [10.31223/x5rr8v](https://doi.org/10.31223/x5rr8v) |
|---|---|---|
| Friction in the gorge | at most 0.005 at Manning n 0.02, 0.002 at n 0.025, 0 at n 0.03 | 0.0041 below the border; 0.095 and 0.17 higher up |
| Flow resistance | n about 0.021, so `xi` about 5,000 to 6,300 m/s² at 10 to 20 m depth | n 0.026 to 0.041 equivalent, so `xi` about 1,300 to 4,000 |
| Erosion | rate 0.0074 (speed above 6 m/s), about 30 million m³ picked up | adds 0.38 to 0.39 m/s² of push, only between the cliff foot and the border |
| Volume | 35.4 million m³ reference, 0.5 to 3 times tested | 115 million m³ |
| Main limits | Bounds are inferred from arrival timing on one terrain. Version 2 withdrew version 1's own volume estimate. | Drags are fitted to four arrivals. The authors say arrivals cannot separate erosion from lower friction. |

Three points matter for serac:

1. Both need an effective friction near or below 0.005 in the gorge. The frozen range began at 0.02.
2. Both infer that value from this event's timing, so using it is not independent evidence.
3. Park's model also moves the mixture at a single velocity. It reaches Syabrubesi too, which agrees
   with the finding here that separate phases are not required to travel the corridor.

## Comparison with the recorded arrival

*Updated 2026-12-24.* When this study ran, the event record held one arrival: 13 minutes at
Syabrubesi, from press reports. It now holds a sourced interval at all four transects, and the 13
minutes turned out to be the gauge's last good report before the flood. The 60 corrected
low-friction members (blocks A and X) compare with the new intervals like this:

| Transect | Recorded (min) | Reached | Early | Inside | Late |
|---|---|---|---|---|---|
| Rasuwagadhi | 6.8 to 8.8 | 60 | 46 | 11 | 3 |
| Syabrubesi | 12.8 to 22.8 | 60 | 2 | 27 | 31 |
| Betrawati | 37.8 to 52.8 | 49 | 1 | 13 | 35 |
| Galchhi | 96 to 132 | 23 | 0 | 9 | 14 |

No member is inside all four. Most are too early at the border, although the model releases the mass
at rest, and too late further down. This is a comparison and not evidence for any parameter value.

## Independent cross-check

**r.avaflow:** still unavailable. It is not in the GRASS addons list, its GRASS manual page returns
404, and only third-party mirrors were found.

> **Note, 2026-12-31.** "Still unavailable" was wrong when written. r.avaflow 4.0G has been on Zenodo since October
> 2024 (record 14005917). It has still not been built or run here (`RELEASE_STATUS.md` gap 160).

**D-Claw: feasible.** The maintained code is [geoflows/dclaw](https://github.com/geoflows/dclaw)
1.0.0 (USGS, BSD-3-Clause). The older repository, `geoflows/D-Claw`, is its Python 2 predecessor. It
built on arm64 Linux in a container after three GeoClaw storm modules were added to its Makefile,
and an hour of simulated flow took under half an hour on one core. It solves two phases with
evolving pore pressure.

*Ideal channels.* The same 10 m deep water flow in each code, Manning n 0.03 (m/s):

| Channel | Analytic | D-Claw | serac corrected | serac production |
|---|---|---|---|---|
| Straight, 1 cell wide | 15.5 | 15.4 | 16.1 | 0.9 |
| Straight, 2 cells wide | 15.5 | 17.3 | 16.1 | 1.4 |
| Straight, 5 cells wide | 15.5 | 15.4 | 16.1 | 8.2 |
| Diagonal, 1 step wide | 18.4 | 0.4 | 7.4 | 1.0 |
| Diagonal, 3 steps wide | 18.4 | 1.9 | 13.4 | 5.1 |

In straight channels an independent code agrees with the corrected flux and not with the production
one. On diagonals both codes are too slow, and D-Claw far more so.

*This corridor.* 56 million m³ released at rest on the same bed, cut at 42 km, for one hour:

| Run | Rasuwagadhi | Syabrubesi |
|---|---|---|
| D-Claw, water only | 6.6 min | 32.3 min |
| D-Claw, two-phase, released fully liquefied | 7.5 min | 40.1 min |
| serac corrected, `mu` 0.001, `xi` 500 to 3,000, `c_e` 1e-3 | 4.3 to 6.4 min | 13.4 to 22.9 min |
| serac production, same parameters | 18.0 to 18.9 min | 66.1 to 69.9 min |

**D-Claw does not confirm the corrected arrival times.** It is slower than the corrected flux and
faster than the production one. The water-only run has no granular friction, so material behaviour
cannot explain the gap. Its large loss at grid corners probably does, but that was not tested on the
corridor itself. The runs stop too early to test whether D-Claw reaches Betrawati or Galchhi. Volume
fell by 3 to 4% during these runs. An earlier pair on a slightly raised bed gave 30.7 and 37.2 minutes
at Syabrubesi.

**Verdict:** worth adopting as the cross-check for a fixed solver, on a grid fine enough to resolve the
gorge. A 60 m D-Claw run is not a reference answer here.


## Proposed prior for a future ensemble

Conditional on a fixed solver. The ranges come from the preprints and from where this study's limits
bit, not from the 13-minute arrival. The preprints themselves used timing, so any ensemble on this
prior is **not** an independent test against Langtang.

| Parameter | Frozen | Proposed |
|---|---|---|
| `mu` | 0.02 to 0.30, log-uniform | 0.001 to 0.30, log-uniform, in two strata split at 0.02, two thirds of members below |
| `xi` (m/s²) | 200 to 3,000 | 500 to 6,500, log-uniform |
| Release volume (million m³) | 5 to 300 | 18 to 120 for Langtang, log-uniform |
| Entrainment `c_e` | 1e-4 to 3e-2 | unchanged; report results with and without it |
| Time limit | 3,600 s | 21,600 s, ending early at the outlet |
| Kinetic stop | 1e-3 of peak | 1e-3 cuts off low-`mu` fronts; set it again once creep is fixed |
| Arrival | first wetting at 2 cm | first depth above 0.5 m |
| Grid | mostly 60 m | 60 m, with at least 20 members across the range repeated at 30 m |

## Go or no-go

**No-go on 10,000 members.** Conditions to look at it again, in order:

1. Fix the bank flux, the `cos_theta` term and the downhill creep in `solver.py`, and bump
   `SOLVER_VERSION`.
2. Add verification cases with raised banks: straight channels one cell and two cells wide, a diagonal
   channel, and a layer that must stay at rest on a slope below its friction angle.
3. Freeze a new design on the prior above, and run 200 to 500 members locally first.

Step 3 needs no cloud. This whole study, 276 four-hour members, took 2.6 core-hours with a compiled
kernel. The 917 core-hour estimate describes the old code and the old limits. At 30 m the centre
member took 274 s on a busy machine, so 10,000 of them would be roughly 760 core-hours. Whether a
surrogate needs that many is a question for the smaller ensemble.

## Limits of this study

- One corridor, one release band, one ice fraction, and mostly a 60 m grid on a 30 m elevation model.
  The gorge is narrower than 60 m in places.
- A low `mu` stands in for pore pressure, melt and similar effects. The model takes that mobility as an
  input and cannot say when a flow becomes that mobile.
- Reaching a transect is not validation. There is no river, and the fall from the source is left out.
- Scoping runs came before the design was frozen and are listed in `DESIGN.md`. This is a confirmation
  at scale, not a blind test.

## Files

`DESIGN.md` and `design.json` (frozen first, hash `d0d089c2…`), `results.jsonl` (one row per member),
`summary.json`, `kernel_verification.json`, `cos_probe.json`, `dclaw.json`. Scripts:
`scripts/runout_range_{kernel,study,report,cos_probe}.py`, `scripts/runout_dclaw_case.py` and
`scripts/runout_channel_compare.py`. The D-Claw work, like the cosine probe, was added after the design.
