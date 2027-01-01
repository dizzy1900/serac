# Model card — M4 runout: `serac-swe-voellmy` v0 and its neural surrogate

> **NOT r.avaflow.** Flow depths, velocities and arrival times come from `serac-swe-voellmy`
> v0.7.0, a single-phase depth-averaged Voellmy-Salm shallow-water solver implemented in this
> repository. This card used to say that r.avaflow could not be obtained. That was wrong: it has been public
> on Zenodo since October 2024. It was built and run here once, for a comparison on made-up ground
> that gave no verdict (`reports/ravaflow_comparison/README.md`).
> **Cross-validation against r.avaflow is outstanding.** So this model's
> structural biases cannot be separated from implementation error. D-Claw was compared with a study version
> of it in ideal channels and on a shortened corridor only (`reports/runout_range/REPORT.md`).

> **SUPERSEDED RESULTS.** The solver is v0.7.0. The frozen ensemble, the surrogate trained on it,
> the convergence study, the damming numbers and the Langtang comparison were all produced by
> solver v0.2.0, which got confined channels wrong. **None of them has been re-run.** They are kept
> as evidence of what v0.2.0 did and are not output of the current solver. `validate-runout`
> reports the missing ensemble as an unmet criterion, and is red until a new one exists.

> **THE SURROGATE IS RETIRED.** `RunoutSurrogate.predict()` refuses a checkpoint of another solver
> version, which is the only kind there is. Its 5th-percentile depth is 0 m everywhere, because that
> unit died in training, and its interval is the network's own error at a friction nobody will know.
> Forecasts are to come from ranking the members of a stored ensemble (ADR-0019,
> `reports/runout_v2/PREREGISTRATION.md`). That code has been tried on synthetic members only. **There
> is no ensemble for it, and so no runout forecast.** None may be run on the present bed: 73 % of its
> fill at 60 m lies in side valleys cut off by the corridor's edge, and up to 67 m of it is in the
> river. Every v2.0 forecast will be `unqualified`.

| | |
|---|---|
| Component | M4 — L3 cascade runout |
| Simulator | `serac-swe-voellmy` **v0.7.0** (`src/serac/models/runout/solver.py`) |
| Surrogate (retired) | 1-D corridor FNO with 5/50/95 quantile heads + transect regressor, v0.1.0; **trained on solver v0.2.0** |
| AOI | `lhende-khola-trishuli` (Langtang Lirung → Lhende Khola → Bhote Koshi → Trishuli, 100 km) |
| Terrain | Copernicus GLO-30, reprojected to EPSG:32645; solver grids at 30 m and 60 m |
| Ensemble | 230 valid members: **222 at 60 m, 8 at 30 m** (design hash `ce679a8f`); **all from solver v0.2.0** |
| Contract | `CascadeForecast` (`contracts/cascade-forecast.v0.json`), forecast contract 0.4.0. The retired surrogate fills none of the two fields added in 0.4.0 |

**The ensemble is not 230 equivalent 30 m runs.** 222 of the 230 members ran on the 60 m grid,
because a 30 m member costs 9-11x a 60 m one and this machine was shared. The convergence study
below is what justifies that: at one parameter vector, 60 m and 30 m agree to **13 m of reach
(0.09%)** with inundation IoU **1.0** at 1 m. That study used solver v0.2.0, whose error in the
gorge is present at both resolutions, so agreement between them does not show that either was
right. The split, the measured costs and the reasoning are
in `reports/runout/ENSEMBLE_FROZEN.md`.

## Intended use

Given a source location, mass, rock/ice fraction and friction parameters, produce a
**probabilistic** estimate of downstream flow depth along the corridor, arrival time and peak
stage at the committed transects — fast enough
(≤ 2 s) to sit inside an alerting lane. Every output is a `Range`, and the interval is the
model's own 5th-to-95th percentile spread over the frozen ensemble.

## Out-of-scope use

* **Not an engineering design tool.** Nothing here sizes a structure, a spillway or a levee.
* **Not a damming prediction.** The damming index is a dimensionless deposit-to-channel-depth
  ratio mapped through a stated logistic whose midpoint and scale were chosen, not estimated
  from data. It is not a probability derived from
  an inventory, because no inventory of landslide dams exists for this corridor. See
  "The damming and breach rules" below for what goes into it.
* **Not a substitute for r.avaflow or any validated multi-phase code.**
* **Not transferable off this corridor** without rebuilding the terrain and re-running the
  ensemble: the surrogate's static features are this corridor's bed profile.

## The solver

Conservative depth-averaged shallow-water equations on the map-space 30 m grid, with a
Voellmy-Salm basal resistance (`mu` Coulomb + `xi` turbulent) and a parametric bed-entrainment
closure. Governing equations, scheme, CFL condition and boundary handling are in the module
docstring of `src/serac/models/runout/solver.py`.

Three numerical choices were made against measurements and are worth stating, because each
replaced an approach that looked more standard on paper:

1. **The solver runs in map space, not in a corridor ribbon.** A `(s, n)` ribbon would have been
   about 14x cheaper. The committed OSM centreline's minimum radius of curvature is **750 m even
   after a 900 m Gaussian smooth** (which by then has moved the line up to 574 m off the real
   channel), so an orthogonal ribbon of useful width folds.
2. **Gravity and pressure enter as a slope-aligned surface-gradient source**
   `-g cos(theta) h grad(h+b)`, not as map-space hydrostatic reconstruction. Audusse
   reconstruction under-drove a 20 degree slope **by a factor of 7**, because at 20 m cells the
   bed drops 7.3 m against a 2 m flow depth and the reconstruction clips the driving force at
   `0.5 g h^2`.
3. **Every flux term uses the interface depth**, the part of each cell's water that can get over the
   step to the next bed. A dry bank above the water is then a wall. Since v0.4.0 an even slope does
   not count as a step, moving water may climb by its velocity head, and cells that share only a
   corner exchange water when the way round the corner is shut. Since v0.5.0 the depth
   has a slope in each cell. Since v0.6.0 a face also passes the pressure that the centred source
   of item 2 leaves out (ADR-0026). Since v0.7.0 a corner counts as slope only as far as the channel falls on evenly, and
   faces along a bank that crosses the grid are as wide as a smooth bank would leave them (ADR-0030). The reasons are in the change log.

### Verification — measured, not asserted

| Test | Result |
|---|---|
| Mass conservation, closed domain | relative error 0 to double precision |
| Lake at rest over random topography, with dry banks, and with cells that touch only at corners | exactly unchanged |
| Ritter dam break, n=100 / 200 / 400 | L1 relative error 8.46% / 4.93% / 2.65%; falls at every doubling |
| Voellmy terminal velocity | exact at every CFL from 0.05 to 0.45 |
| Thin flow, 2-3 m deep on 10-30% slopes, 60 and 90 m cells | holds the terminal speed |
| Straight channel, 60 to 600 m wide, 60 m cells, dry banks or mask walls | 0.998 of the analytic speed at every width, from rest, after 3.5 time constants |
| Channel 240 m wide at 45 / 37 / 27 / 14 / 6 degrees to the grid, 60 m cells, banks of 150 m | 1.000 / 0.986 / 1.000 / 0.986 / 0.969 (v0.6.0: down to 0.818) |
| The same, 120 m wide | 1.000 / 0.953 / 1.000 / 0.961 / 0.960 (v0.6.0: down to 0.808) |
| The same two widths at 30 m cells, banks of 150 m | 0.973 to 1.000 (v0.6.0: 0.764 to 1.000; `oblique_speeds_v0.7.0.json`) |
| The plain step against the compiled one on the corridor bed, made-up water, 600 steps at 60 m and 210 at 30 m | equal in every depth and velocity after every step (`step_equality_v0.7.0.json`) |
| Arrival across pools in a channel two cells wide at 45 degrees, 60 m cells, one place of the grid | **45 and 36% early on two beds with friction 0.03** (v0.6.0: 38 and 34%), and on a third perhaps more, without a settled reference; within 10% on three beds with 0.005, and 6 or 13% late on a fourth, depending on the reference (gap 212) |
| The same between banks as high as the water, 8 m | no bound. **0.63 to 0.80** (`oblique_channels_v0.7.0.json`) |
| Front along a one-cell channel joined only at corners (four patterns) | 1.00 to 1.04 (v0.3.0: 0, it was a dam) |
| Front along a one-cell channel carved through faces | 0.98 and 1.00; **0.8996 and 0.89 on mixed patterns**, against a 10% bound (v0.6.0: 0.74 and 0.79) |
| Bore against a step it cannot reach | nothing crosses; foot depth within 1% |
| Mass speed against the reported velocity, Froude number above 1, slopes 3 to 20% | centroid 0.8 to 1.1% slow at 60 m cells (v0.4.0: 0.1% fast); 0.8% fast on level ground |
| The same in subcritical flow, Froude number 0.55 on a 5% slope | 0.2 / 0.07 / 0.15 / 0.13% off at 90 / 60 / 30 / 15 m (v0.4.0: 2.5 / 1.6 / 0.8 / 0.4%). **It does not fall at every refinement, which is a miss** |
| Front speed over the terminal speed, slopes 3 to 20%, 60 and 90 m cells | 0.995 to 1.005 |
| Centre of mass run up a 5 or 10% slope, over its velocity head | 0.93 to 1.00 at 90 to 15 m cells; **0.86 up a 10% diagonal channel**, against a 10% bound |
| Run-up tip on a 10% adverse slope, 5 m deep at 30 m/s | **74.5 / 73 / 77.5 / 81.2 m** at 90 / 60 / 30 / 15 m cells, below the 98.7 m bound. **It depends on the cell size** (v0.4.0: 83.5 / 85 / 83.5 / 82.8 m) |
| Slow slug up a 5% slope (it moves 8 m), 15 m cells | **0.82 m off, against 0.75 m** |
| Slab below its yield slope, 20% slope, mu 0.3, 30 min | does not move at 90 and 60 m; **at 30 m its edge moves 90 m, against 30 m**, and its centroid 0.9 m. Finer cells tend to 45 m |
| Flow that has come to rest | the deposit does not creep; **1, 1 and 10 cells more than 0.5 m deep at the foot of the slope still move** at 90, 60 and 30 m while a film drains onto them |
| Cone at 0.95 of its yield slope, 60 and 30 m cells | does not move at all (first v0.6.0: its edge was thrown at up to 27 m/s) |
| Front going up a 2% slope that is dry, or holds 1e-9 m of water | the same arrival within 1% (first v0.6.0: up to 40% apart) |
| Noise on a uniform flow, share left after 23 cells | under 10% except at a Froude number of 1, where **19% is left** |
| Water on a bank high above a channel | cannot set the channel moving faster than its own energy allows |
| Total energy in a closed frictionless box | never rises, for 0.03 to 20 m of water going over a 150 m cliff in one cell into 8 or 40 m of water (v0.3.0: up to 16% of what the water can release) |
| Total energy when 5 m of flow at 30 m/s climbs 10, 20 or 40 m in 1, 2 or 4 cells, meets a wall, or crosses an oblique edge | never rises, at 60, 30 and 15 m cells, **with `cos(theta)` set to 1. As shipped it rises in 5 of the 27 climbs, by up to 2.6% (v0.4.0: 2.2%)** |
| The same, climbing 10, 20 or 40 m through corners, in diagonal channels one to three cells wide, `cos(theta)` 1 | never rises (v0.4.0: up to 0.24% for a moment) |
| Total energy up an even slope of 10 / 20 / 30%, 5 m at 40 m/s, 60 m cells, `cos(theta)` 1 | **rises by 0.5 / 2.6%** / not at all |
| Total energy up a ramp too long to climb, as shipped | **rises by 4 to 6% at 31 degrees and 7 to 12% at 45 degrees**, at 30 and 15 m cells; most of it is in the equations, which lift water `u^2 / (2 g cos(theta))` |
| Water at the edge of a 10 to 150 m cliff that moves away from it at 1 mm/s to 5 m/s | is drained as water at rest is (first v0.4.0: thrown over at up to 98 m/s in one step) |
| Total energy when a jet only just clears a 150 m cliff, `cos(theta)` 1 | never rises (v0.4.0: 0.14%) |
| Speed on top of a 10 or 20 m step, over the energy-conserving one | 0.99 to 1.04, and **1.051 for 20 m in two 15 m cells, against 1.05** |
| Arrival after 5 km of level floors joined by drops of 4 to 100 m, seven beds, one place of the grid, against an independent scheme at 7.5 m cells | 9 to 36% early at 60 m, 4 to 9% at 30 m (`independent_1d_v0.7.0.json`; v0.5.0: 14 to 42% and 7 to 13%). At 30 m this place is a good one for the highest drops: **use the next row** |
| The same, against that scheme at 3.75 m cells, four places of the grid on each bed | **7 to 46% early at 60 m, 4 to 22% at 30 m**, 2 to 5% at 15 m; one of the seven beds is within 10% at every place at 60 m, four at 30 m and all at 15 m (`grid_convergence_v0.7.0.json`). Until 31 December 2026 this card gave larger figures, against a reference that was late (gap 211, `DROP_REFERENCE.md`) |
| The same, against this solver at 7.5 m cells, four places of the grid on each of four beds | **8 to 45% early at 60 m, 6 to 20% at 30 m**; up to 16 points more or less with the place of the grid |
| Front in a filled diagonal valley that a side branch leaves, millimetres lower | **7% late for a branch of 3 cells, 39% for 14**: the ridge rule shuts the valley's own corner |
| Still pond behind a 30 m dam with 1:2 flanks, at 0, 20 and 45 degrees to the grid | **holds 16 to 24 m at 60 m cells**, 24 to 28 m at 30 m, against 24 m |
| Wall of cells that touch only at corners | **leaks 24% in 10 min** |
| Total energy on random ground, twelve beds, 20 to 600 m of relief, 0.03 to 5 m of water at rest, no friction, `cos(theta)` 1 | never rises above the start (v0.4.0: up to 56% above). **At 1,500 m of relief it peaks 0.5% above** (v0.4.0: 11%) |
| Depth after a dam break down a straight slope of 10 or 20%, with and without 1e-9 m of water on the cliffs beside it, or 1e-12 m of noise in the bed | the same to 1e-6 m, and to 0.05 m (first v0.5.0: 1 to 2 m apart) |
| The same noise, where a surge meets still water in the corner of an oblique 30% slope | **up to 4.6 m apart in one cell for a time, and 1% of the volume** (v0.4.0: 0.4 m and 0.6%) |
| Total energy at a 150 m cliff in channels one to three cells wide that cross the grid, 0.03 to 5 m of water | rises by 0.2% of what falls at most (v0.6.0: up to 109%), **except by 2.7% at 15 m cells for 5 m at 30 m/s in a one-cell channel, one row up in six**, against 2% |
| Front in a channel 240 m wide at 45 degrees, 60 / 30 / 15 m cells | **0.2 / 1.6 / 1.1% off: it grows by more than one point at the first halving** (v0.6.0 met this: 1.2 / 1.6 / 1.3%) |
| Arrival down smooth V-shaped valleys that cross the grid, against the same along the grid at 10 m cells | no test and no bound. **Up to 89% late at 60 m cells; with steep sides up to 3.7 times as late at 30 m, or never** (gap 109, `oblique_channels_v0.7.0.json`) |
| Smooth frictionless bowl, ten periods | total energy rises by at most 0.6% (v0.4.0: 7%, against a 10% bound) |
| Dam break onto a sill (case V13), over an energy-conserving estimate | **0.83 / 0.83 / 0.82 / 0.82** at 20 / 10 / 5 / 2.5 m, against a 15% bound; it falls under refinement, which is also a miss (v0.4.0: 0.89 / 0.86 / 0.85 / 0.84) |
| Entrainment | conserves mass exactly; cannot over-draw the bed; costs momentum |
| Outflow | mass balance closes to < 1e-10 |

These are v0.7.0's, from `reports/runout/verification_v0.7.0.json`, `oblique_channels_v0.7.0.json` and the
acceptance tests. The two rows over drops hold for v0.6.0 as well: it gives the same arrivals on those beds, to the last digit stored. The
entries in bold are misses. Each is a strict expected failure in `tests/unit/models/`, and gap 84
counts thirty-eight, with the two over pools (gap 212). Records for older solvers are beside it: `verification_v0.6.0.json`, `verification_v0.5.0.json`, `verification_v0.4.0.json`,
`verification_v0.3.0.json`, and `verification.json` for v0.2.0. Every case is an idealised one with a known answer. None is an event, and none
says how far the solver runs on this corridor.

**Known bias, and its sign.** Two effects make modelled arrivals late: the release starts at rest,
and channels within about 15 degrees of a grid axis run 11 to 19% slow. **One makes them early: flow
over level floors broken by short drops, which a drainage fill leaves, arrives 7 to 46% early at 60
m cells and 4 to 22% at 30 m on the seven beds measured, by an amount that depends on the height of the drops and on
where the grid falls.** Run-up on slopes falls short on coarse cells; what that does to run-up and
arrival on the corridor is not known. An earlier version of this card gave flow over a lip as late,
which was the wrong sign. The net effect on a corridor run is not known.

Earlier versions of this card gave a splitting error of 8.7 to 9.8% in the terminal velocity and said
it made every arrival late. That error is gone. The figure was also misleading while it existed: it
was measured on one sheet (20°, 2 m deep, 20 m cells), and the shortfall was `dt g sin(θ)`, which on
thin flow at 60 to 90 m cells was a complete stall. In every front that was timed (8 m deep, slopes
of 3 to 20%), mass outrunning the velocity won, and the front was early.

**Against measured flows, 1 January 2027.** Solver 0.7.0 was compared for the first time with
flows that somebody measured: a dam-break flood of water on a real valley (Malpasset 1959), a
laboratory dam break, and six debris flows of 8 and 10 m³ in a concrete flume
(`reports/runout/MEASURED_FLOWS.md`, gaps 312 to 314). With the friction that other modellers use,
the water reached a point in the flood plain 8 to 22 % early; at a point at the edge of the flood
it was 20 % early to 37 % late, depending on the depth that counts as arrival. The debris flows
came too early where the ground flattens and were not stopped where the real ones stopped. None of the three is a rock-ice avalanche and none is
longer than 13 km. **This does not validate the solver.** An AI agent did it and no person has
reviewed it.

## What this model cannot represent

* **Two- and three-phase physics, and phase separation between rock, ice and fluid.** The solver
  is single-phase. Ice fraction enters only through the mixture density; it cannot produce a
  fluid-rich front running ahead of a solid-rich body, a mechanism proposed for the long fast
  runout of real rock-ice cascades. Ice melt, pore-pressure evolution and fluidisation are subsumed
  into the Voellmy coefficients, not resolved. A very low `mu` can stand in for them, but the
  solver cannot say when a flow becomes that mobile.
* **Flow in a channel a few cells wide, in the committed results.** Solver v0.2.0 lost momentum into
  dry banks, so a confined flow ran far too slowly (see "Why the frozen ensemble stops short"). That
  was a defect of the scheme, not a property of the rheology. It is fixed since v0.3.0, but every
  committed ensemble result still has it.
* **The sub-60 m gorge.** The Bhote Koshi gorge is under 60 m wide in places, so it spans fewer
  than two cells at 30 m. Superelevation, run-up on valley walls and channel blocking are
  unresolved. This is stated again next to the damming numbers, not only here.
* **Channels at a small angle to the grid.** Within about 15 degrees of an axis the bank is a long
  staircase whose steps slow the flow by 11 to 19% on 60 m cells.
* **The corridor bed as conditioned.** Depression filling turns real and false basins alike into
  flats. The corners the fill leaves between cells are passed by the solver's corner links; how many
  there are is in `reports/runout/connectivity.json`. Two independent reviews of the links found
  defects, which were fixed; a third found more in the fixes, also fixed (ADR-0022). The reviewer
  re-checked the last fixes and closed both main findings. Flow that climbs a winding one-cell valley still
  gets less far than it should (gap 84). On a filled bed too, the rule that keeps links off ridges can shut a valley's own
  corner beside a side branch, and delay the flow.
* **Water levels behind a barrier, at 60 m cells.** Averaging over a cell lowers a crest. Whether and
  when a dam is overtopped, and the level of the lake behind it, cannot be read off a 60 m run.
* **Flow narrower than about two cells.** Its arrival changes by up to 40% with where the channel
  falls on the grid.
* **The detachment and the fall.** The release is emplaced *at rest* at the head of the
  committed centreline. The Langtang source zone sits about 4.5 km east of it, roughly 1,300 m
  higher; that fall contributes no initial kinetic energy, so arrival times are biased late.
* **Momentum across shocks.** The surface-gradient form is not conservative in momentum at a
  shock. The dry-bed Ritter solution has no shock, so the verification does not probe it; a
  wet-bed bore's speed would be slightly wrong.

## Data and provenance

| Layer | Source | Provenance |
|---|---|---|
| Corridor DEM | Copernicus GLO-30 public COGs, windowed read | `real`, ledgered, sha256 `c00e9032…` |
| Corridor geometry, transects | committed AOI, OSM Overpass (ODbL) | `real` |
| Conditioned elevation, `domain_mask` | priority-flood fill seeded from the outflow edge | `derived` |
| `erodible_depth` | **a parametric mantle, not a measurement** — 5 m maximum, tapered above 35° slope and by a 150 m Gaussian in cross-channel offset. No sediment-thickness survey exists for this corridor. | `derived` (assumption) |
| Ensemble outputs | `simulation_output` | `derived`, one ledger row per artifact |

Nothing synthetic is written under `data/`.

## The corridor frame, and where it does not work

The chainage/offset frame round-trips **exactly** (1.6e-11 px) on every cell whose closest-point
projection falls inside a segment, and is wrong by up to 71 px on every cell whose projection
snaps to a *vertex*. The second set is 61% of the 1.5 km buffer mask at 30 m: it is the buffer's
rounded end-caps and the outer side of every bend, beyond the curve's medial axis, where the map
`(x, y) → (s, n)` is genuinely many-to-one and **no** forward map can invert it.
`CorridorTerrain.frame_valid` publishes that set rather than averaging the failure in. Chainage
binning needs only `s` and is unaffected. The offset is used too, by the river-bed repair, the barrier
rule and the bed checks: as the distance to the river line, which is right on every cell (gap 48).

Measured over the whole corridor (`reports/runout/terrain.json`):

| Resolution | Round-trip RMS, frame-valid set | Round-trip RMS, outside it | Frame-valid share of the mask |
|---|---|---|---|
| 90 m | 2.6e-12 px | 3.03 px | 38.4% |
| 60 m | 3.9e-12 px | 4.50 px | 38.5% |
| 30 m | 7.9e-12 px | 8.88 px | 38.8% |

The conditioned thalweg drains to the outlet at 30 m and 60 m. **At 90 m it does not** — the
rasterised corridor pinches into fragments the flood cannot reach — which is one reason the
ensemble runs at 60 m and 30 m only and 90 m appears solely in the convergence study.

## The damming and breach rules

`src/serac/models/runout/cascade.py` and `valley.py`; results in `reports/runout/CASCADE_V0.md`.

| Quantity | How it is obtained |
|---|---|
| Channel depth | Height of the lower river bank within 150 m of the river, on cross-sections of the 30 m DEM. The distance is a stated choice: in this V-shaped valley the indices fall by a factor of 4 to 12 if the search goes out to 600 m |
| Dam height | The deposit depth, capped at the valley's depth within 600 m |
| Lake volume | The actual bed upstream filled level to the crest, within the modelled corridor |
| Breach peak | Costa (1985, doi:10.3133/ofr85560) eq. 22 for landslide dams, `Qmax = 181 (H V)^0.43`, with `Qmax` in m³/s, `H` in m and `V` in 10⁶ m³. Published as the 90 % prediction interval of its nine cases, about a factor of ten either side |

The breach interval contains the observed peaks of two landslide dams outside the fit: Tangjiashan
2008, 6,500 m³/s (Fan et al. 2012, doi:10.5194/nhess-12-3031-2012), and Xiaogangjian 2008,
3,000 m³/s (Chang and Zhang 2010, doi:10.5194/nhess-10-933-2010). Both failed through man-made
channels, one excavated and one blasted, so both are mitigated peaks and a weak test of the upper
end.

What the interval does not say:

* It covers the regression's scatter only, not the uncertainty in the deposit, dam or lake.
* Costa offers eq. 22 for reconstructing past peaks. Where lives are at risk he recommends envelope
  curves of historic failures. The top of the interval lies above his envelope for constructed dams
  (eq. 9) at all seven committed sites, and the report prints that envelope beside each peak.
* Where the lake reaches the edge of the modelled corridor, its volume is a lower bound, and so are
  the peak, both ends of its range and the drain times. This is the case at km 7.9, the largest
  committed peak: at least 8,700 m³/s (range at least 810 to at least 95,000).

**Corrected 2026-12-24.** Channel depth used to be the river's own descent, lake volume assumed a
1 % slope, and the breach constants (0.0026, 0.79) matched no published regression. Central breach
peaks fell by factors of 2 to 40; the old report is in `reports/runout/superseded/`.

**Not corrected.** The committed report still takes its deposit depths from solver v0.2.0, at the
seven sites the old rule chose. `RunoutSurrogate` has no valley geometry to give these rules, so
`CascadeForecast.damming` is always `null` for now. That means "not assessed", not "no damming
expected", and every forecast's assumptions say so.

## Failure modes

* A member whose friction exceeds the local driving force **stops**, and on this corridor that
  is the common case rather than the exception (see below). A stopped member is valid data. In solver
  v0.2.0, which ran the frozen ensemble, it did not stop: the material reported zero speed and went
  on moving downhill at about `sqrt(g h) / 2`, whatever the friction, until the run ended. A 5 m slab
  on a 20% slope with mu = 0.3 moved 3.7 km in 30 minutes at 90, 60, 30 and 15 m cells alike. **The
  reach of a stopped v0.2.0 member therefore depends partly on when its run was ended.**
* The 30 m DEM's spurious sills are removed by depression filling, which also removes real
  closed basins; at 30 m the two are not separable. Filling leaves flat reaches on which a
  Coulomb rheology cannot move.
* The surrogate is trained on one corridor, one solver and one frozen design. It has no
  out-of-corridor validity and its intervals do not include structural error in the solver, the
  DEM or the corridor geometry — only its own spread over the ensemble.

## Why the frozen ensemble stops short

**Corrected 2026-12-24.** Earlier versions of this card said a single-phase Voellmy rheology
cannot travel this corridor, and called that a finding about the rheology. **That conclusion is
withdrawn.** The study in `reports/runout_range/REPORT.md` contradicts it: the same equations reach
the last transect at 97 km once the momentum flux is corrected, `mu` is low enough and the run is
long enough. None of the three is enough alone. The members behind the old claim (longest reach
28.72 km) came from solver v0.2.0. Five things shortened or may have shortened their runs:

1. **v0.2.0 lost momentum into dry banks**, which slowed flow in narrow channels by up to a factor of
   ten. Its Rusanov viscosity acted on momentum at every open face, including the face between a wet
   channel cell and a dry, higher bank. No mass crossed, but momentum did, and it was then discarded.
   A finer grid reduced this drag only where the channel became several cells wide. The gorge does
   not at 30 m, so the 60 to 30 m convergence check could not show it. None of v0.2.0's verification
   cases had banks. Fixed since v0.3.0; the ensemble has not been re-run.
2. **`mu` was sampled from 0.02 to 0.30.** Two preprints on this event use effective values near
   or below 0.005 in the gorge.
3. **`xi` was capped at 3000 m/s²**, below the hydraulic roughness one of those preprints uses.
4. **Runs ended at 3600 s of simulated time**, while many of the longest were still moving.
5. **The bed had dams that v0.2.0 could not drain**, because it moved mass through four faces and the
   bed drains through eight neighbours (`RELEASE_STATUS.md` gap 83). How much this shortened the runs
   was not measured.

Reaching a transect is not validation. A low `mu` is an effective value that both preprints infer
from this event's own timing.

### The slope argument, which still holds for `mu` above 0.08

**87.4% of this corridor's thalweg is below 4.57 degrees** — the slope at which a Voellmy
Coulomb coefficient of 0.08 stops being able to drive the flow — with a median slope of 0.42
degrees over 499 binned segments at 30 m. A coefficient above 0.08 therefore cannot sustain
motion over most of the corridor, whatever else is varied — and 0.08 is well inside the
published range for rock-ice avalanches and debris flows. The figure and its threshold come
from `reports/runout/terrain.json` (`thalweg_fraction_below_mu_threshold`, generator
`scripts/runout_terrain_report.py`); at 60 m it is 88.0% and at 90 m 87.0%.

An earlier draft of this card said "92% below 6.8 degrees". That figure was real but was
measured at the **mu = 0.12** threshold, was never committed anywhere, and was attached to a
sentence arguing about mu = 0.08 — so it overstated in the direction that strengthens the
card's own conclusion. Every write-up now renders the number from the committed measurement.
The argument says nothing about `mu` below 0.08, and most of the corridor is steeper than the
values the preprints use. The frozen ensemble's own reach is reported in
`reports/runout/langtang_sanity.md` as a comparison against the arrival times
`data/events/langtang-lhende-2026.json` holds, which since 2026-12-24 cover all four transects. 45
of 230 members reach `rasuwagadhi-gyirong`, 6.06 to 40.73 minutes later than the recorded
interval, and none reaches the other three. That comparison describes solver v0.2.0. It is **not**
used to adjust anything, the choice of the new scheme included.

**How far v0.7.0 goes is not known.** It has not been run on the corridor. v0.6.0 was, for minutes of simulated time,
to check stability, mass balance and cost. No arrival or reach was read. Nothing here says that it
reaches further than v0.2.0, or agrees better with what was observed. The range study used its own
corrected flux, not this solver.

## Change log

### v0.7.0 — corners at cliffs, and banks that cross the grid (accepted 31 December 2026, ADR-0030)

Decision, alternatives and every case that got worse: `docs/adr/ADR-0030-corner-falls-and-staircase-banks.md`.

A cliff in a one-cell diagonal channel was taken for slope, so energy appeared at its edge. And water piled up at each step of a bank that crosses the
grid, which slowed such channels to 0.63 of their speed. Both are mended: energy no longer rises in the shapes measured before, and channels between high banks run at 0.93 or more.

What got worse: a front at 45 degrees no longer meets its rule for refinement, because its error at 60 m became small. Pools in a diagonal channel two or three cells wide are crossed too early, and earlier than with v0.6.0: 18% against 14% in the mean of 20 beds at 60 m cells, two cells wide (ADR-0030, item 7). With more friction one bed is crossed 45% early (gap 212). A step took 1.3 to 1.4 times as long on a made-up valley, on a busy machine. The measured cost of the benchmark is 74 core-hours (36 to 149) against its budget of 120, and 115 (56 to 218) with the expected extra runs. It was timed on made-up valleys and a quiet machine (`cost_v0.7.0.json`, D22 of the amendments); a first timing on a busy one gave 145.
What did not change: arrivals over drops along the grid, and smooth V-shaped valleys, which stay far too slow (gap 109).

Not re-run: everything listed under v0.3.0 below.

### v0.6.0, compiled — the same results, sooner

The step is compiled with Numba and gives the same values as the plain version, so the version did not
change. It takes 3 to 5 times less processor time on the corridor bed (`reports/runout/compiled_v0.6.0.json`). Decision and limits:
`docs/adr/ADR-0028-compiled-runout-step.md`.

The solver can also let water out sideways and counts that apart (`docs/adr/ADR-0029-side-outflow-counted-apart.md`). No bed in this
tree uses it, and without it every value is what it was.

### v0.6.0 — the pressure that the centred source leaves out

Decision, alternatives and every case that got worse: `docs/adr/ADR-0026-runout-pressure-at-faces.md`.

serac takes pressure from a centred gradient. The schemes that get these arrivals right carry it in the flux, which
gives a little more between unequal depths. Faces now pass that difference. At 30 m cells four of seven beds with drops arrive
within 10% of the independent scheme wherever the grid falls, where two did.

What got worse: a slab just steeper than friction holds relaxes 90 m at 30 m cells where 45 m is right, noise at a Froude
number of 1 fades slowly, and channels at a small angle to the grid lose 1 to 3 points more speed. A pile just above yield also starts harder. A step costs about
7% more than v0.5.0's, measured on a busy machine.

Not re-run: everything listed under v0.3.0 below.

### v0.5.0 — a slope for the depth in each cell

Decision, alternatives and every case that got worse: `docs/adr/ADR-0025-runout-depth-slopes.md`.

v0.4.0 drained level floors too fast, because its flux took the steady fall in depth along a floor for a jump.
The depth now has a limited slope in each cell, and gravity acts on the depth the fluxes have just left. Arrivals
over drops are less early on all seven beds, and most of the small gains of energy
in climbs are gone.

What got worse: discharge over a sill (0.82 at 20 m cells, 0.89 before), run-up on coarse cells (73 m at 60 m, 85
before), channels at a very small angle to the grid (0.835 of their speed, 0.867 before), and how far
rounding can move the depth in single cells where a surge meets still water (4.6 m, 0.4 m before). A step costs 7%
more than v0.4.0's, and 4.0 times v0.3.0's (`reports/runout/step_cost_v0.5.0.json`).

It is not a full second-order scheme: only the depth has slopes, and only away from fronts. Not re-run: everything
listed under v0.3.0 below.

### v0.4.0 — slopes, corners and run-up

Decision, alternatives and where it departs from the design study:
`docs/adr/ADR-0022-runout-slopes-corners-and-velocity-head.md`. The acceptance cases were committed
first, against v0.3.0, which missed 53 of 127.

1. **A slope was taken for a flight of steps.** Where the bed fell by more than the depth per cell,
   subcritical flow moved mass up to 45% too fast, and flow on ground that rose as steeply froze.
2. **Moving water could not climb** until its level alone topped the next bed.
3. **Cells sharing only a corner exchanged nothing.** Diagonal channels one cell wide were dams and
   wider oblique ones ran at 0.44 to 0.87 of their speed.
4. **A dry bank halved the drive beside it**, because it was counted as level with the water.
5. **A film on a bank tilted the channel floor**: `cos(theta)` could fall to 0.37 in a level channel.

The terrain gains a `connectivity` option. `links`, the default, changes nothing in the bed; `carve`
cuts it until it drains through faces.

6. **Water did not pay for a climb, and a bare drop pulled on the water at its edge.** The first was
   introduced by the first draft of v0.4.0, the second is older. Two independent reviews found them,
   with other defects; ADR-0022 lists each with what was done.
7. **The fixes for that had two holes**, which a third review found. Water creeping away from a cliff edge
   felt the whole drop, and a climb through a corner cost nothing. Both are closed. No ensemble was run
   with any v0.4.0, so the version did not change.

What got worse: the cost of a step, about 3.6 times v0.3.0's on the 60 m corridor grid
(`reports/runout/step_cost_v0.4.0.json`).

Not re-run: everything listed under v0.3.0 below.

### v0.3.0 — flow between banks, friction, and what counts as stopped

Five defects. The first two were in flow beside high ground; the other three were found by an
adversarial review of the first draft of this version. Decision and alternatives: `docs/adr/ADR-0024-runout-interface-depths-and-superseded-ensembles.md`.

1. **Momentum leaked into dry banks.** The flux used the interface depth only in the viscous part of
   the mass equation. The rest used the full depth of the wet cell, so each step passed part of the
   channel's momentum to the dry bank, where it was discarded.
2. **Bank slope was used as bed slope.** `cos(theta)` came from a central difference across the
   channel wall, or across the mask edge, so a cell beside a cliff was given the cliff's angle. That
   reduced the gravity and the terminal speed along the channel.
3. **Friction was explicit in the turbulent term**, so the speed settled `dt g sin(θ)` low. The step
   grows as the flow slows, so thin flow on steep ground stalled. It is now implicit.
4. **The flux moved mass that no force was driving.** Its viscosity drained piles held by friction,
   and carried moving mass faster than the reported velocity. Faces between resting cells below
   yield are now closed, and an HLL flux replaces the Rusanov one.
5. **A thin film on ground above a channel pulled on the channel's whole depth.** It now pulls on
   the share it holds.

On a 3% slope, 8 m deep, 60 m cells, as a fraction of the analytic speed:

| Channel width | Solver v0.2.0, dry banks | v0.3.0, dry banks |
|---|---|---|
| 60 m | 0.100 | 0.998 |
| 120 m | 0.140 | 0.998 |
| 240 m | 0.523 | 0.998 |
| 600 m | 0.832 | 0.998 |

v0.2.0 also let 2 to 4% of the mass up onto dry banks in oblique channels. Errors 1 to 3 shorten
runout and error 4 lengthens it. **The net effect on the frozen ensemble is therefore unknown in size and in sign.**

What this invalidates as statements about the model: reach, arrival times, stages and damming
indices of all 230 members, the convergence study, and everything the surrogate learned from them.
The surrogate's skill scores remain what they were, a measure of how well it imitates v0.2.0.

Not re-run: the ensemble, the surrogate, the convergence study, the timing study, the damming
report and the Langtang comparison.

### v0.2.0 — the stopping criterion

`stop_kinetic_fraction` was measured against the **first** non-zero kinetic energy. The release
is emplaced at rest, so that value is whatever the flow had after one step — essentially nothing
— and a threshold of one part in a thousand of it can never be reached. Every member of the
first ensemble therefore ran to `max_time_s`, and its runout distances were a statement about
the compute budget rather than about the rheology. v0.2.0 measures against the **peak** kinetic
energy instead.

Re-measured at 60 m with the fix, members stop themselves:

| mu | Simulated time at stop | Reach | Hit the time limit? |
|---|---|---|---|
| 0.217 | 2,698 s | 10.83 km | no |
| 0.091 | 1,262 s | 13.91 km | no |
| 0.023 | 7,200 s (probe limit) | 21.19 km | yes |

The version bump invalidated the frozen ensemble, which is what the version is for. Member
outputs are now written under `data/interim/runout/<aoi>/v<SOLVER_VERSION>/<run_id>/` so that a
future bump cannot leave `data/manifest.jsonl` pointing at deleted files.

## Surrogate architecture note

Both heads emit the 5th, 50th and 95th percentile directly, trained with the pinball loss. The
lowest quantile is a ReLU and the two above it are non-negative increments on top of it. The
obvious construction — `cumsum(softplus(raw))` — was tried first and is wrong for this problem:
it makes every quantile strictly positive, and max depth is zero over most of the corridor, so
a 5th percentile that can never reach zero leaves every dry bin outside the 5-95% interval by
construction. Measured on a 14-member partial ensemble, depth interval coverage was 0.1208
against a 0.85-0.95 target and no amount of training could have moved it; with the ReLU it went
to 1.0 and median inundation IoU at 1 m rose from 0.5094 to 0.9533 on the same data.

Coverage is consequently reported twice. Over **all** chainage bins it is dominated by dry ones,
which the fixed head covers trivially by outputting zero. The gated figure is coverage over bins
whose true max depth exceeds 1 m, where the interval has to do some work.

### The arrival interval under-covers, and a conformal correction is implemented but not yet applied

Depth coverage is 0.9142 and inside the gate. **Arrival coverage is 0.7939 against the same
0.85-0.95 target and fails it** (Gap 42). That is a problem of interval coverage rather than of
training: a quantile head minimises pinball loss, which does not make its 5th and 95th
percentiles deliver 90 % coverage on data it did not see.

`serac.models.runout.conformal` implements conformalized quantile regression for it. The
correction is estimated on the **val** split — never test, and disjoint by `run_id` — stored in
the checkpoint, and applied by `RunoutSurrogate.infer`, so the intervals that reach the cascade
and alerting layers are the corrected ones. It is two-sided: an interval that over-covers is
narrowed rather than left needlessly wide. It is a statistical correction of the surrogate's
interval against held-out ensemble members; it uses no observation of any event, Langtang
included.

Until 2026-12-24 `infer` applied such a correction along the wrong axis: it changed the
first three chainage bins and left every other interval alone. No committed number was affected, because no
committed checkpoint carries one.

**No correction has been estimated from the frozen ensemble.** The member directories are not in
this repository, so the numbers above are unchanged and the gate still fails; the next rebuild
produces the real figure, and `evaluate()` will report corrected and uncorrected coverage side
by side so the size of the correction cannot hide inside a passing gate. Three limits travel
with the method: exchangeability is assumed, and this ensemble was drawn to a design rather than
at random; the guarantee is marginal rather than per transect, while the gate also scores per
transect; and arrival time is clamped at zero, which only ever removes coverage.
