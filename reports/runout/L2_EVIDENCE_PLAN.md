# Plan: evidence for question Q5, the solver faults whose effect on arrival could not be measured

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, solver v0.7.0, on made-up beds. No run is made on the
> Langtang corridor or on an event of the benchmark, and no Langtang arrival or reach is read, computed or written down.
>
> **AI agents wrote this plan and will make the measurements. No person has reviewed either.** The owner goes on without a
> specialist for now (Q1 of `docs/OWNER_DECISIONS.md`), so nobody who knows the field will have signed what follows.
>
> **This page was committed before any of the runs it asks for. It is not blind.** Every number of
> `reports/runout/ARRIVAL_EFFECTS.md` and `SOLVER_CHECKS.md` was known when it was written, and the method was chosen by an
> agent that had read them. Where an outcome was expected, the section says so.

Launch condition L2 refuses the ensemble: solver v0.7.0 misses 38 verification cases, and only 24 of them have a measured effect
on arrival at 60 m cells, 22 at 30 m. Option B of Q5 would take the whole measured arrival error for the cases whose fault could
not be isolated, and a written argument for those in which the fault touches no arrival. This plan says what evidence that option
would need, how it is gathered, and what result means that a case **cannot be excused**. That result is as good as any other.

Nothing here changes the solver, a bound, `launch.py` or the pre-registration. The owner has not answered Q5.

## 1. Words

- **E, the whole error**: (arrival with the solver - reference arrival) / reference arrival on the bed of the case, as
  `ARRIVAL_EFFECTS.md` defines it. Minus is early. In points: 1 point is 1 % of the reference arrival.
- **F, the fault's part**: what the fault of the test adds to E. It cannot be observed alone, so it is estimated in up to three ways
  (section 3).
- **R, the rest**: E - F. The error that the same water has on that distance without the fault: the size of the cells, the thin
  front, the equations.
- **z, what counts as nothing**: 1 point, or the uncertainty of the reference on that bed if that is larger.
- **Cancel.** F and R have opposite signs. Then E is smaller than one of them. Three outcomes, for one way of estimating F:
  - **adds**: F and R have the same sign, or one of them is within z of zero. Then |E| is at least |F|: the whole error bounds the fault.
  - **bounded only by the rest**: the signs differ and |E| is still at least |F|. That holds only because the rest is at least twice
    as large as the fault. E then has the sign of the rest, not of the fault, and says nothing about which way the fault pushes.
  - **hidden**: the signs differ and |F| is larger than |E| by more than z. The whole error understates the fault by |F| - |E| points.

## 2. The 38 cases, and the class of each at both cell sizes

Read from `reports/runout/arrival_effects_v0.7.0.json`. Classes:

- **A**: the arrival carries the fault. L2 has a number today.
- **B**: an arrival error was measured and the fault is not isolated in it.
- **C**: the fault touches no arrival, so no number can exist.
- **D**: the flow of the reference never counts as arrived.

| # | Case | 60 m | 30 m | Family rule |
|---|---|---|---|---|
| 1 | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[0.0-60.0]` | A | A | 4.1 |
| 2 | `…[20.0-60.0]` | A | A | 4.1 |
| 3 | `…[45.0-60.0]` | A | A | 4.1 |
| 4 | `test_a_diagonal_wall_one_cell_thick_holds_water` | A | A | 4.1 |
| 5 | `test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-60.0]` | A | A | 4.1 |
| 6 | `…[4 m every 240 m-60.0]` | A | A | 4.1 |
| 7 | `test_flow_down_higher_drops_arrives_on_time[30 m every 600 m-467.0]` | A | A | 4.1 |
| 8 | `…[60 m every 600 m-526.0]` | A | A | 4.1 |
| 9 | `…[100 m every 900 m-866.0]` | A | A | 4.1 |
| 10 | `test_a_front_follows_a_channel_carved_through_faces[EED]` | A | A | 4.1 |
| 11 | `…[EEEED]` | A | A | 4.1 |
| 12 | `test_a_side_branch_does_not_hold_up_the_valley[3]` | A | A | 4.1 |
| 13 | `…[14]` | A | A | 4.1 |
| 14 | `test_v13_discharge_over_a_sill[20.0]` | A | A | 4.1 |
| 15 | `…[10.0]` | A | A | 4.1 |
| 16 | `…[5.0]` | A | A | 4.1 |
| 17 | `…[2.5]` | A | A | 4.1 |
| 18 | `test_v13_discharge_over_a_sill_does_not_fall_under_refinement` | A | A | 4.1 |
| 19 | `test_the_error_does_not_grow_under_refinement[front at 45 degrees]` | A | A | 4.1 |
| 20 | `test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed` | A | A | 4.1 |
| 21 | `test_v16_in_subcritical_flow_down_a_stepped_bed` | A | A | 4.1 |
| 22 | `test_an_oblique_channel_converges_at_fixed_width` | A | A | 4.1 |
| 23 | `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | A | **B** | 4.1, 4.2 |
| 24 | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-2 m every 250 m]` | A | **B** | 4.1, 4.6 |
| 25 | `test_climbing_an_even_slope_never_adds_energy[0.1]` | B | B | 4.2 |
| 26 | `…[0.2]` | B | B | 4.2 |
| 27 | `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | B | B | 4.2 |
| 28 | `…[1.0-15.0]` | B | B | 4.2 |
| 29 | `test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]` | B | B | 4.2 |
| 30 | `test_run_up_does_not_depend_on_the_cell_size` | B | B | 4.2 |
| 31 | `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | B | B | 4.3 |
| 32 | `test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]` | B | B | 4.3 |
| 33 | `test_noise_on_a_uniform_flow_decays[1.0]` | B | B | 4.4 |
| 34 | `test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water` | B | B | 4.5 |
| 35 | `test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid` | C | C | 5.1 |
| 36 | `test_v18_a_slab_below_yield_stays_put_on_a_slope[30.0]` | C | C | 5.1 |
| 37 | `test_a_flow_that_stops_stays_where_it_stopped` | C | C | 5.2 |
| 38 | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-3 m every 400 m]` | D | D | 6 |

At 60 m: 24 A, 10 B, 3 C, 1 D. At 30 m: 22 A, 12 B, 3 C, 1 D.

## 3. Three ways to estimate the fault's part

None of them is the truth. They share different things, so where they agree the agreement means more than any one of them.

1. **The control (stored).** F1 = E - E of the control: the same water and distance without what triggers the fault, both against
   the independent scheme or the exact answer. This is the "left" of `ARRIVAL_EFFECTS.md`. It assumes that the rest is the same
   with and without the feature.
2. **A finer grid along the flow.** The same difference, but each arrival is set against this solver on the same bed at 7.5 m
   cells (15 m where the bed is a two-dimensional channel) in place of the independent scheme. F2 shares the control with F1 and
   not the reference. It cannot see a part of the fault that does not shrink with the cells. F1 - F2 is that part, and is reported.
3. **The size of the fault, put into the independent scheme.** Where the fault has one number (energy that rises, a height that is
   not reached), that number is measured **in the arrival run itself**, on the bed and at the cell size of the effect. The water of
   the independent scheme is then started with that much more or less energy, as speed, and F3 is how far its arrival moves. F3
   uses neither the solver's arrival nor the control. It assumes the surplus is spread evenly over the water. If all of it sat in the
   front, the front could be much faster, and no number bounds that: this is said with every F3.

**Do the parts keep their signs?** For each family of section 4.2 the bed is varied: slope, depth, speed and friction, one at a
time around the bed of the case and a few together. E, R and F1 are measured at 60 and 30 m for every variant, and each is put in
one of the three outcomes of section 1. The lists of variants are in `scripts/runout_l2_evidence.py`, written before the runs.
A variant in which the flow does not arrive in the reference, or only in the solver, is counted by that name and gets no number.

## 4. What counts as evidence, and what means "cannot be excused"

A verdict is given for each case at each cell size. It holds for the beds that were run and for nothing else.

### 4.1 Class A: 24 cases at 60 m, 22 at 30 m

Evidence: the stored effect, which L2 already takes. **No new run.** The stored control is used to check them for errors that
cancel as well: a case is flagged **hidden** where the stored F1 is larger than the stored E by more than z. Expected, because
the numbers are on the page already: the five sill cases (E about +7, F1 about +14 at 60 m) and the three higher drops.
A flag is not a verdict on class A. It says that the number L2 holds for that case is smaller than the fault's part.

### 4.2 Climbs and run-up along the grid: cases 25 to 30, and 23 at 30 m

The fault is energy from nothing (25 to 29, and the slow slug, which goes too far), or a run-up that stays too low (30). Energy from
nothing makes flow early; staying too low makes it late. All three ways of section 3 apply, and the sweep.

- **The whole error bounds the fault** if, on the bed of the case, F1, F2 and F3 are all no larger than |E| + z, and the three do
  not disagree about the sign of F by more than z each.
- **Hidden, by X points**, if any of the three is larger than |E| + z on the bed of the case. X is the largest.
- **Holds only for the tested range**: the sweep says for which slopes, depths and frictions the outcome of the case's own bed is
  kept. The verdict names that range. An outcome that changes inside the range is named with the variant.
- **Cannot be excused by a number** if a regime exists in which the solver arrives and a settled reference does not, or the reverse,
  at that cell size. An arrival that should not exist has no relative error, so no per cent bounds it. The stored runs already show
  this for the even slopes of 10 and 20 % with the pass at 1.2 of the flow's head, at every cell size from 60 to 7.5 m. So this
  verdict is **expected** for cases 25 and 26 at least. What is new is the question of where it starts: the pass is also run at 1.05,
  1.1 and 1.15 of the head, with the reference at 3.75, 7.5 and 1.875 m, and the finding is stated as a height of the pass above
  which an arrival of the solver cannot be trusted, not as a per cent.
- Also **cannot be excused** if the three ways disagree about the sign of F by more than z each and one of them is larger than |E|:
  then the fault's part is not known and the whole error is not known to bound it.

### 4.3 Channels that are not along the grid: cases 31 and 32

F1 is stored: nothing to climb for 31, `cos(theta)` = 1 for 32, which is the trigger of the fault switched off on the same bed.
F2 against this solver at 15 m cells. F3 as in 4.2, with the head the centre of mass reaches (31) and the energy that rises (32)
measured in the arrival run. The reference of case 32 is itself known only to 40 %, because it depends on whether a fall keeps its
speed. E of that case is therefore not a number anybody can lean on; F1 there is a difference of two solver runs and does not
depend on the reference's value except as a divisor. The verdicts are those of 4.2. Sweep for 32: treads of 4, 6 and 8 cells, depths of
2.5, 5 and 10 m. Sweep for 31: slopes of 5, 10 and 20 %.

### 4.4 Noise: case 33

The stored control is the trigger switched off on the same bed, and F1 is 0.0. So the whole error is the front's own, and the check
is whether that stays so: noise of 0.02, 0.1, 0.5 and 1 m, five draws of it, at Froude numbers 0.6, 1.0 and 1.2, with friction 0
and with `mu` 0.005 and `xi` 1000. **Bounds the fault** if no draw moves the arrival by more than z. **Cannot be excused** if a draw
moves it by more than |E|.

### 4.5 Surge into still water: case 34

Stored: at a station 60 m wide, rounding moves the arrival by under 0.03 %; in single cells by up to 2 % at 60 m and up to 48 % at
30 m. So the answer depends on how wide the place is where an arrival is read, and that is already known. New: the same for
stations of one cell and of 60, 120 and 240 m, for noise of 1e-12, 1e-9 and 1e-6 m, on planes of 10, 20 and 34 %, with 0.5, 1 and 2 m
of still water. **Bounds the fault at a width W** if the largest shift at stations of width W is within z on every bed.
**Cannot be excused at width W** if it is larger than |E| on any. The verdict names the width from which it holds. How the ensemble
reads an arrival (one cell or a transect) is not decided here.

### 4.6 The first pool at 30 m: case 24

Stored: at the test's place E is 0.0 and the channel without waves is 4.6 % early, so F1 is +4.6: by section 1 this is **hidden** at
that place, by 4.6 points, and expected to stay so. The test itself misses only at 60 m. New: all four places of the grid at 30 m with the
control at each, F2 against this solver along the grid at 7.5 m (the test's own reference), and the rule of the test (0.3 m in any
cell) beside the rule of the page. Also stated: whether the case meets the test's own 10 % at 30 m at all four places. If it does, the
honest description is "not missed at 30 m", and that is said. It does not turn the case into class A.

## 5. The three without an arrival: the largest error the fault can cause

Each argument is written as numbered steps. Each step names the measurement or the test that checks it. A step that is an
assumption is marked as one. **Each bound is then tried on beds built to break it**, listed before the runs. A bound that breaks is
reported as broken, with the bed, and is not mended by moving it.

An arrival, here and in the pre-registration, is the first time that the flow is more than 0.5 m deep. Read over 60 m as
`ARRIVAL_EFFECTS.md` reads it, it needs **30 m² of flow for each metre of width**. Both arguments turn on that number.

### 5.1 Slab edges: cases 35 and 36

The fault: a 5 m slab at rest on a 20 % slope with `mu` 0.3 has an end face steeper than friction holds. At 30 m cells its edge
slumps 90 m where about 45 m is right; at 60 m it does not move at all.

Argument to be tested:

1. The fault acts only where material at rest has a face steeper than friction holds. *Check:* a layer and a cone whose surface is
   nowhere steeper than 0.95 `mu` do not move at all (stored, and two tests that pass).
2. It ends. After half an hour nothing moves for the rest of six hours. *Check:* stored for one slab; measured here for every slab
   of the sweep.
3. So the fault puts a volume **V** beyond the place where the right edge ends, and no more. V is measured against the independent
   scheme at 3.75 m cells and against this solver at 7.5 m, for faces of 2, 5, 10, 20 and 40 m, slopes of 0, 10, 20 and 28 %, `mu` 0.3,
   and 10 % with `mu` 0.15, at 60 and 30 m cells.
4. On a bed that is uniform across, V below 30 m² per metre cannot make an arrival anywhere, whatever the ground below the slab is
   like. *This is arithmetic, given step 3.*
5. If V is 30 m² or more, the fault can make an arrival where none should be. That has no relative error, so **no bound in per cent
   exists**; only a distance can be given, and only for the beds tried.
6. A flow that later crosses the slumped edge meets a deposit whose shape is wrong over the length of the slump. *Not derived.* It is
   measured on three beds (a surge of 2, 5 and 10 m crosses the slab ten minutes after it was laid) against the independent scheme, and
   reported as measured.

Expected before the runs: V is far below 30 m² for the 5 m slab and grows with the height of the face, so the bound should hold
for low faces only. The page will say up to which height.

Beds built to break it, all with the slab of the tests unless a height is named:

- a drop of 50 m that begins where the right slump ends, with a trough 60 m long at its foot that collects what comes over;
- the same with the drop 15 m further up, inside the right slump, to see that the reference then arrives too;
- a slope of 29 % under `mu` 0.3, where friction barely holds;
- four slabs in a row, 120 m apart, above one trough;
- a face of 20 m above the trough;
- **in two dimensions**: the slab 480 m wide above a funnel that narrows to 120 m, then the trough. Step 4 assumes a bed that is
  uniform across, so this one is expected to break it if V times four passes 30 m². If it does, the bound is stated with the
  narrowing it allows.

**Broken** means: the solver at 60 or 30 m has an arrival, by the rule above, where neither reference has one, on a bed where step 4
says none is possible. **No bound can be given** if V is not bounded over the sweep (it keeps growing with no limit that the
arguments explain), or if step 2 fails anywhere.

### 5.2 The flow that stops: case 37

The fault: after flow has run off a 20 % slope onto a 5 % one and stopped (`mu` 0.1), one cell at the foot of the steep slope still
moves at 0.4 mm/s after an hour, at 90 m cells.

Argument to be tested:

1. The front reaches every place it reaches before the flow has stopped. The fault starts afterwards. So it does not change the
   arrival of the front anywhere. *This is the order of events; the check is that the speed in question is zero until the flow stops.*
2. Where friction holds the surface, a cell at rest stays exactly at rest unless a neighbour passes it something. *Check:* the
   deposit below the break is equal, value for value, at half an hour and at six hours (a test that passes at 90, 60 and 30 m;
   measured again here on every bed below).
3. So what still moves is the film left on ground steeper than friction, and the cells it runs into. Its volume per metre of width
   at the time of stopping is **W**. *Measured.* The truth has that film as well, and it drains as well.
4. Nothing can arrive later that needs more than W. Below 30 m² per metre there is no later arrival, right or wrong, on a bed
   uniform across. *Arithmetic, given step 3.*
5. If W is 30 m² or more, a later arrival is possible, in the model and in truth, and the fault may move its time by hours.
   **No bound exists then.**

Also measured: whether the 0.4 mm/s decays, holds or grows over six hours, and what it carries (the depth of that cell times its
speed times the time). If step 2 holds, it carries nothing into the deposit.

Beds built to break it, at 90, 60 and 30 m:

- the steep slope 9 km long in place of 3, so that the film is three times as much;
- the foot of the steep slope at the brink of a second drop of 50 m, with a trough 60 m long below it;
- `mu` 0.055 on the 5 % slope, where friction barely holds the deposit;
- a release of 60 m in place of 20;
- the gentler slope bent into a hollow.

**Broken** means: some ground below the break passes 0.5 m for the first time later than half an hour where W is below 30 m², or the
deposit on ground that friction holds changes between half an hour and six hours.

### 5.3 What such an argument is worth

It is a chain of steps written and checked by AI agents on beds that the same agents made up. Section 8 has one more agent try to
break each bound with beds of its own. That is weaker than a proof and weaker than a specialist's signature, and the result page
will say so where it gives a verdict.

## 6. The second pool: case 38

By the rule of the page the flow of the reference never has a mean depth of 0.5 m over 60 m at the test's station, 2.1 km past the
release. The solver's flow does. By the test's own rule, 0.3 m in any cell, the solver is 34 % early at 60 m and 21 % at 30 m.

A reference "in which the flow is deep enough, without changing what the case tests" keeps the floor, the channel, the water and the
friction. Only the place where the arrival is read may move. Candidates, in this order, chosen **from the reference alone**, at 3.75 m
cells, before the solver is read at any of them:

1. the hollow of the floor nearest to the test's station, upstream and downstream of it, where water stands deepest;
2. the station moved upstream by whole wavelengths of the floor (400 m), as far as needed.

A candidate counts if the reference arrives there by the rule of the page at 3.75 and at 7.5 m cells, and the two arrivals differ by
less than 5 %. The first that counts is taken. E, the control (no waves) at the same station, the floor along the grid at the same
cells and the four places of the grid are then measured as section 5.5 of `ARRIVAL_EFFECTS.md` has them. E is also given at every
other station that counts, so that it can be seen what moving the station does.

The solver's arrival at the test's station is known, so this is not blind. **If no candidate counts**, the page says why, with the
greatest depth of the reference along the bed, and the case stays without a number. A lower threshold than 0.5 m is not tried: that
would change the definition of arrival that the pre-registration fixes. The figures by the test's own rule stay beside it, named as such.

## 7. Creep at 30 m: what each way of counting would let through

L2 says "a layer below its friction angle on a slope moves less than one cell in six simulated hours". Four readings, each
measured at 60 and 30 m (and 15 m, to show where the reading goes as cells shrink):

| Reading | What is counted |
|---|---|
| 1. The held layer | a layer whose surface is nowhere steeper than friction holds; travel from the start |
| 2. The slab, from the start | the 5 m slab of the tests; travel from the start |
| 3. The slab, once it has settled | the same slab; travel from half an hour on |
| 4. The slab, beyond the right slump | the same slab; travel beyond what the fine references give |

For each: the value today; whether a solver without any fault could meet it; and **what it would let through**, shown by running it
on bodies made for that: held layers at 0.5, 0.95 and 0.99 of the friction slope with `mu` 0.1, 0.3 and 0.5; slabs of 2, 5, 10 and
20 m; a held layer that a small flow runs into, to see whether it then creeps. The old fault that the criterion was written for, a
layer that slides for kilometres at no speed, cannot be rerun here without an old solver; the page says by arithmetic which readings
would have caught it. **The page does not choose a reading.** That is the owner's, in Q5.

## 8. How the errors add up along a valley

Not known, and this plan cannot make it known for a real valley. What can be shown is whether they add up on one made-up valley.

- **The valley**, along the grid and uniform across, so that the independent scheme is its reference: a release, then four stretches
  in a row, each with one kind of fault: level floors broken by drops (early); a sill (late); a floor with waves and pools (early or
  late); an even slope (the control). Stations after each stretch. Three orders of the stretches, two frictions, 60 and 30 m cells.
- **Each stretch alone**, with the same release, as the separate measurement.
- **The same valley in a channel two cells wide at 45 degrees**, as the pool test has it, against the same reference. This adds the
  faults of a diagonal channel.
- **Reported**: the error at each station in seconds and in per cent; the sum of the errors of the stretches alone beside the error
  of the whole; and which way the whole leans. "Adds up" means the two agree within 2 points at the last station.

It is one valley, chosen by the agent that measures. Its sign is not the sign of any real valley. It can show that errors do not
simply add, if they do not. It cannot show that they cancel where it matters.

## 9. What is written, and what is left alone

- `scripts/runout_l2_evidence.py` makes the runs, `reports/runout/l2_evidence_v0.7.0.json` holds them, and
  `reports/runout/L2_EVIDENCE.md` says what came out, case by case.
- `docs/adr/ADR-0038` with status proposed, and the text of an amendment as a draft inside it. `PREREGISTRATION.md`, `launch.py`
  and every threshold stay as they are.
- Under Q5 in `docs/OWNER_DECISIONS.md`: what was found for each option, in plain words. No answer is given for the owner.
- One agent that has seen only this plan, the diff and the rules of this work tries to break every bound with beds of its own.
  What it finds is corrected and reported, whichever way it goes.

**A rule loosened after its failures were seen is weaker than one fixed before.** L2 was written on 24 December 2026 and asks for a
measured effect on arrival for every missed case. Whatever this work finds, option B changes that rule after it was known which
cases fail it, and by how much. The result page, the ADR and the draft amendment all have to say so.

## 10. Limits of the method, known before any run

- Every bed is made up by the agent that measures, and most references are one scheme, `scripts/runout_independent_1d.py`. A fault
  that the solver and that scheme share is invisible here.
- F cannot be observed. Three estimates that agree are still three estimates.
- The sweep covers a few values of slope, depth and friction. A verdict holds inside them.
- The beds are short, a few kilometres. The valley of section 8 is one valley.
- Nothing here says anything about the stored ensemble, which is from solver v0.2.0.
