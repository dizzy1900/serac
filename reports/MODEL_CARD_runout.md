# Model card — M4 runout: `serac-swe-voellmy` v0 and its neural surrogate

> **NOT r.avaflow.** Flow depths, velocities and arrival times come from `serac-swe-voellmy`
> v0.3.0, a single-phase depth-averaged Voellmy-Salm shallow-water solver implemented in this
> repository. r.avaflow could not be obtained — no official GRASS addon (404), no canonical
> public repository, and avaflow.org's download behind a registration wall. The acquisition
> attempt is recorded with dates and URLs in `infra/docker/ravaflow/README.md`.
> **Cross-validation against r.avaflow is outstanding.** There is no independent simulator
> against which to separate this model's structural biases from implementation error.

> **SUPERSEDED RESULTS.** The solver is v0.3.0. The frozen ensemble, the surrogate trained on it,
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
| Simulator | `serac-swe-voellmy` **v0.3.0** (`src/serac/models/runout/solver.py`) |
| Surrogate (retired) | 1-D corridor FNO with 5/50/95 quantile heads + transect regressor, v0.1.0; **trained on solver v0.2.0** |
| AOI | `lhende-khola-trishuli` (Langtang Lirung → Lhende Khola → Bhote Koshi → Trishuli, 100 km) |
| Terrain | Copernicus GLO-30, reprojected to EPSG:32645; solver grids at 30 m and 60 m |
| Ensemble | 230 valid members: **222 at 60 m, 8 at 30 m** (design hash `ce679a8f`); **all from solver v0.2.0** |
| Contract | `CascadeForecast` (`contracts/cascade-forecast.v0.json`), forecast contract 0.2.0 |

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
stage at the committed transects, and a v0 indicator of channel damming — fast enough
(≤ 2 s) to sit inside an alerting lane. Every output is a `Range`, and the interval is the
model's own 5th-to-95th percentile spread over the frozen ensemble.

## Out-of-scope use

* **Not an engineering design tool.** Nothing here sizes a structure, a spillway or a levee.
* **Not a damming prediction.** The damming index is a dimensionless deposit-to-channel-depth
  ratio mapped through a stated logistic whose midpoint and scale were chosen, not estimated
  from data. It is not a probability derived from
  an inventory, because no inventory of landslide dams exists for this corridor.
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
3. **Every flux term uses the interface depth**, the part of each cell's water standing above the
   higher of the two beds. A dry bank above the water is then a wall. This is new in v0.3.0; what
   v0.2.0 did instead is in the change log. With it, depth stays non-negative for CFL up to 0.5,
   and the conservative limiter v0.2.0 relied on is only a backstop.

### Verification — measured, not asserted

| Test | Result |
|---|---|
| Mass conservation, closed domain | relative error 0 to double precision |
| Lake at rest over random topography | surface deviation **0.0 m**, max speed **0.0 m/s**, over 137 steps |
| Lake at rest with dry banks | dry cells stay dry to < 1e-10 m |
| Ritter dam break, n=100 / 200 / 400 | L1 relative error 9.01% / 5.71% / 3.41% |
| Ritter under refinement | L1 falls monotonically: 99.3 → 60.2 → 36.7 m² |
| Voellmy terminal velocity | exact at every CFL from 0.05 to 0.45 (solver v0.2.0: 8.7% low at 0.45) |
| Thin flow, 2-3 m deep on 10-30% slopes, 60 and 90 m cells | holds the terminal speed (solver v0.2.0: 0.00 to 0.62 of it) |
| Straight channel between dry banks, 60 to 600 m wide, 60 m cells | 0.998 of the analytic speed at every width, from rest, after 3.5 time constants (solver v0.2.0: 0.10 to 0.83) |
| Same channel closed by the mask, bed outside level or raised 150 m | 0.998 at every width (solver v0.2.0: down to 0.765) |
| Channel oblique to the grid, 60 m cells | dry banks equal mask walls: 0.872 at 45° and 240 m wide; 0.789 at 26.6° and 240 m; **0.647 at 26.6° and 120 m** |
| Bore against a step it cannot reach | nothing crosses; foot depth within 0.1% |
| Mass speed against the reported velocity, Froude number above 1, slopes 3 to 20% | centroid 0.1 to 0.2% fast at 60 m cells (solver v0.2.0: 21 to 70%) |
| Front speed over the terminal speed, slopes 3 to 20%, 60 and 90 m cells | 0.991 to 1.008 (solver v0.2.0: 1.15 to 1.63) |
| The same in **subcritical** flow, Froude number 0.55 on a 5% slope | **criterion not met**: 45 / 43 / 32 / 16% fast at 90 / 60 / 30 / 15 m, against a 5% bound. Strict xfail |
| Material below its yield slope | stays where it is, on the flat and on a 20% slope (solver v0.2.0: a 5 m slab slid 3.7 km in 30 min at zero reported speed) |
| Water on a bank high above a channel | cannot set the channel moving faster than its own energy allows |
| Total energy in a closed frictionless box | **criterion not met**: rises by up to 16% of what a 3 m film can release going over a 150 m cliff. Strict xfail |
| Run-up on a 10% adverse slope, 5 m deep at 30 m/s | **criterion not met**: 38 / 49 / 60 / 71 / 76 m at 90 / 60 / 30 / 15 / 7.5 m cells. Strict xfail |
| Dam break onto a sill (case V13), over an energy-conserving estimate | **misses the 15% its specification asked for at 10 m**: 0.82 / 0.78 / 0.72 / 0.63 at 20 / 10 / 5 / 2.5 m, and the error grows under refinement. Solver v0.2.0 was closer: 1.14 / 1.06 / 0.99 / 0.92. A diagnostic, not a gate |
| Entrainment | conserves mass exactly; cannot over-draw the bed; costs momentum |
| Mask walls | no leakage; volume conserved to 1e-12 |
| Outflow | mass balance closes to < 1e-10 |

These are v0.3.0's, from `reports/runout/verification_v0.3.0.json`. The ones for solver v0.2.0 are in
`reports/runout/verification.json`. Every case is an idealised one with a known answer. None is an
event, and none says how far the solver runs on this corridor.

**Known bias, and its sign.** Modelled arrivals can be early. In subcritical flow down a bed that
drops by more than the flow depth per cell, mass moves up to 45% faster than the velocity the solver
reports, and that does not improve much between 90 and 30 m cells. Agreement between resolutions is
therefore not evidence of convergence in such reaches. Flow near its yield slope is subcritical.
Against that, adverse ground stops a flow early on coarse cells. The net effect on a corridor run is
not known.

Earlier versions of this card gave a splitting error of 8.7 to 9.8% in the terminal velocity and said
it made every arrival late. That error is gone. The figure was also misleading while it existed: it
was measured on one sheet (20°, 2 m deep, 20 m cells), and the shortfall was `dt g sin(θ)`, which on
thin flow at 60 to 90 m cells was a complete stall. In every front that was timed (8 m deep, slopes
of 3 to 20%), mass outrunning the velocity won, and the front was early.

## What this model cannot represent

* **Two- and three-phase physics, and phase separation between rock, ice and fluid.** The solver
  is single-phase. Ice fraction enters only through the mixture density; it cannot produce a
  fluid-rich front running ahead of a solid-rich body, a mechanism proposed for the long fast
  runout of real rock-ice cascades. How much of the shortfall below this explains is not known. Ice melt, pore-pressure evolution and fluidisation are
  subsumed into the Voellmy coefficients, not resolved.
* **The sub-60 m gorge.** The Bhote Koshi gorge is under 60 m wide in places, so it spans fewer
  than two cells at 30 m. Superelevation, run-up on valley walls and channel blocking are
  unresolved. This is stated again next to the damming numbers, not only here.
* **Channels under about two cells wide that run oblique to the grid.** Cells that touch only at a
  corner exchange nothing, so such a channel is a chain of disconnected pools to this solver.
* **The corridor bed as conditioned.** Depression filling drains the bed through eight neighbours;
  the solver moves mass through four faces. A cell that drains only diagonally is a dam to it.
  This is a defect of the terrain step, not yet fixed, and it has to be before any corridor re-run
  can be interpreted.
* **Run-up from velocity, on any ground that rises along the path.** A cell passes nothing uphill
  until the water level itself tops the next bed. Where the ground rises by more than the flow depth
  per cell this can stop a flow early (table above).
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
binning — all the surrogate and the reports use the frame for — needs only `s` and is unaffected.

Measured over the whole corridor (`reports/runout/terrain.json`):

| Resolution | Round-trip RMS, frame-valid set | Round-trip RMS, outside it | Frame-valid share of the mask |
|---|---|---|---|
| 90 m | 2.6e-12 px | 3.03 px | 38.4% |
| 60 m | 3.9e-12 px | 4.50 px | 38.5% |
| 30 m | 7.9e-12 px | 8.88 px | 38.8% |

The conditioned thalweg drains to the outlet at 30 m and 60 m. **At 90 m it does not** — the
rasterised corridor pinches into fragments the flood cannot reach — which is one reason the
ensemble runs at 60 m and 30 m only and 90 m appears solely in the convergence study.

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

## How flat the corridor is, and what that does not show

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

**What this does not show.** Earlier versions of this card went on to say that a single-phase
Voellmy rheology therefore stops far short of the ~100 km the 26 August 2026 cascade is reported
to have travelled, and called that a finding about the rheology. **That conclusion is unsupported
and is withdrawn until the ensemble is re-run.** The members behind it (longest reach 28.72 km) came
from solver v0.2.0, which slowed flow in narrow channels by up to a factor of ten, on a bed with
dams the solver cannot drain, with `mu` sampled no lower than 0.02 and every run cut at 3600 s of
simulated time. The slope figure bears only on coefficients above 0.08.

The opposite is not shown either. No corridor run has been made with v0.3.0, and nothing here says
it reaches further, or agrees better with what was observed. The comparison against the arrival
times `data/events/langtang-lhende-2026.json` holds — one transect of four, the rest `null` — is in
`reports/runout/langtang_sanity.md`, describes solver v0.2.0, and was **not** used to adjust
anything, the choice of the new scheme included.

## Change log

### v0.3.0 — flow between banks, friction, and what counts as stopped

Five defects. The first two were in flow beside high ground; the other three were found by an
adversarial review of the first draft of this version. Decision and alternatives: `docs/adr/ADR-0018-runout-interface-depths-and-superseded-ensembles.md`.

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
