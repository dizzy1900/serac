# What each missed solver case does to an arrival time

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, the solver of this repository, on
> made-up beds. No Langtang arrival or reach was read or used.
>
> **Not about the stored ensemble.** The ensemble, its surrogate and the pages about them came from solver
> v0.2.0, which is superseded. A record with a version in its name is from the solver of that version. Every number here is
> from v0.7.0, except where v0.6.0 is named. They cannot be used to correct the runs of v0.2.0.

Solver v0.7.0 misses 38 of its verification cases (`RELEASE_STATUS.md` gap 84), two of them added on 31 December 2026. Condition L2 of the
new ensemble asks what each one does to an arrival time. Most of the cases do not measure an arrival:
they measure an energy, a leak or a height. This page says how each fault is carried to one.

**Sections 1 to 4 were committed before the solver was run on any of these beds.** The reference
scheme had been run on them first, at 7.5 and 15 m cells, only to see that an arrival exists. The
size of some errors was already known from the tests and from gap 84, so this is not a blind test.

## 1. The definition

- **Effect** = (arrival with the solver - reference arrival) / reference arrival. Negative is early.
- **Arrival**: the first time that the flow is more than 0.5 m deep at the station, the depth that
  section 5.4 of the ensemble's pre-registration uses. Along the grid, the depth is the mean over
  the 60 m that start at the station, so every cell size is asked about the same ground. Where the
  channel is not along the grid, each of its cells within 120 m of the station has its own arrival,
  and the straight line through them against distance is read at the station. The reference is read
  in the same way. Time runs from the release. Two families need another depth; section 2 says which.
- **Cell sizes**: 60 m and 30 m for every case, because the grid of the ensemble is not decided, and
  also the sizes at which the test itself misses.
- **What 30 m means where a case counts in cells** ("one cell wide", "one cell thick"). The number
  `effect_30m` keeps the pattern: a feature one 30 m cell wide, with the same distances and slopes.
  `same_feature_30m` keeps the feature: what is one cell at 60 m is drawn as 2 x 2 cells. The first
  says what the fault does wherever it occurs at 30 m. The second says what a finer grid does to it.
- **The whole error on the bed is counted.** Front, floor and fault cannot be taken apart in one
  arrival. Where a run without the feature is possible, it is given beside the effect (`beside`).
- **Null** means not measured, with the reason. It never means zero, and zero is never written for it.

**The references.** In order of preference:

1. exact, where the equations have a solution (sills, noise);
2. the independent one-dimensional scheme of `scripts/runout_independent_1d.py`, which shares no code
   with the solver, at 3.75 m cells. Its uncertainty is how far it moves from 7.5 m. That scheme has no
   wall at the end of its grid, so the beds get high dry ground there. A dam gets its full height,
   which an average over the crest would cut;
3. this solver on a fine grid, where the flow is truly two-dimensional (one case). It can show an
   error that shrinks with the cell, and no other.

**One difference is not an error of the numbers.** The solver's gravity carries `cos(theta)` and the
independent scheme's does not. On beds with ramps, the solver is also run with `cos(theta) = 1`
(`with_cos_theta_1`): the gap between the two is the share of the equations.

## 2. The bed of each family

| Family | Cases | What carries the fault to an arrival | Distance | Reference |
|---|---|---|---|---|
| Drops | 5 | the test's own bed: level floors broken by drops, 15 or 10 m released at rest | 3.8 or 1.9 km past the release | independent |
| Dams and leaks: oblique dam | 3 | a level valley 1.2 km long behind the test's 30 m dam fills from empty at 20 m²/s; the overflow has to reach the ground past the toe | 60 m past the toe | independent, on the true dam |
| Dams and leaks: diagonal wall | 1 | the test's floor, falling 2.8 % to the wall, fills in the same way; the wall is 30 m high | 120 m past the wall | independent |
| Shallow angles | 5 | the front in the test's channel, 1.8 km of it released full at the terminal speed | 3 km | independent |
| Staircases | 3 | the same front in the test's pattern of cells, along its axis | 3 km | independent |
| Run-up | 3 | flow has to climb the test's slope to a pass at **half of its total head**, `(h + u²/2g) / 2`, then runs level | 1 km past the crest; 300 m for the slow slug | independent |
| Energy on climbs | 6 | the same pass, on the slopes of the energy tests; the test's own 20 m step; for the cliff, the pool below it runs out over a dry level floor | 1 km past the crest or pool | independent |
| Sills | 5 | the test's dam break over its 12 m sill, on a longer bed; the front crosses the plateau | 1.8 km past the sill | exact |
| Side branches | 2 | the test's own valley, release and station | 2.4 km | independent, no branch |
| Refinement only | 3 | a front released at the terminal speed on the test's stepped slope (2 cases), or in its oblique channel | 3 km | independent |
| Surge into still water | 1 | the test's own box. (a) the surge deepens a square 60 m wide in its path to 1.5 m, on 1 m of water; (b) water gathers 4 m deep in the lowest 120 m square | 1.5 km; the corner | this solver at 5 m |
| Noise | 1 | 3 km of the test's disturbed flow at Fr = 1 runs onto dry level ground | 2 km | exact |
| Slab edges | 2 | none: null | | |
| Stopped flow | 1 | none: null | | |

The families are of the 41 cases of v0.6.0. Section 5.4 has the two that came with v0.7.0, and 5.5 two that were added a day later. The script holds the exact numbers, and reads the cases from the tests.

**Choices that set the size of an effect**, each made once and before any run:

- **Half of the total head** for a pass. Near the greatest height that the flow can reach, any fault
  makes the arrival infinitely late; near the bottom, none matters. Half is neither.
  *(Added 2026-12-26: the first half of this sentence is wrong for a fault that adds energy. See section 5.2, item 1.)*
- **A lake that fills from empty at a steady rate.** The test's still pond should never pass its dam,
  and an arrival that should not exist has no relative error. A filling lake must overflow, and a low
  crest makes it overflow early. The effect is about the share of the lake that is missing. In a level
  valley this is the missing share of the height; in a sloping valley it is up to twice as much.
  A lake that was already part full would show more.
- **20 m²/s**, so that filling takes a quarter to half an hour, and the way from crest to station a small
  part of it.
- **The worst of the test's three places** of the dam on the grid, as the test takes the largest leak.
- **The place of the grid of the test** for the drops, with three other places beside it.
- **Largest of the runs** for the surge: two stations, no noise and five draws of 1e-12 m in the bed.
- For a refinement case, which misses because an error does not fall, the largest effect at its own cells.

**The cliff has two references.** Without friction, water that falls 150 m may keep the speed of the
fall or lose it. The reference is the vertical cliff, where the scheme loses it. The same cliff spread
over 60 m, where it is kept, is a second one, and the uncertainty covers both.

**The side branch.** The reference has no branch. Water that a branch truly takes is therefore part of
the effect. The solver with every corner open, and without the branch, are given beside it.

## 3. Why three cases have no number

**Slab edges (2 cases).** A layer lies at rest on a slope that is gentler than its friction. At 30 m its
edge slumps 90 m where about 45 m is right. Beyond that nothing ever arrives, in truth or in the
solver, and between 45 and 90 m only the solver has an arrival. The reference does not exist, so there is
nothing to divide by. A flow that crosses the slab arrives by its own motion and does not carry the
fault. The slump itself is measured instead, at 60, 30, 15 and 7.5 m.

**Stopped flow (1 case).** Cells at the foot of a slope still move at 0.4 mm/s after the flow has
stopped. Every arrival on that bed comes before the fault starts, so it does not measure it. Measured
instead: whether any ground gets 0.5 m deep between half an hour and six hours, and how far on.

L2 stays refused for these three. That is for the launch rules to settle, not for this page.

## 4. The four criteria of L2

| Criterion | Bound | How it is measured |
|---|---|---|
| `creep_cells_in_six_hours` | below 1 | "a layer below its friction angle on a slope moves less than one cell in six simulated hours". A layer up to 5 m deep on a 20 % slope, with ends so thin that no surface is steeper than 0.95 mu, with mu 0.3 and 0.25. The larger of the travel of its front (2 cm) and of its centre of mass, in cells, from the start |
| `mass_error` | at most 1e-9 | the largest relative error of any run made here, and of one that erodes its bed and leaves through an outlet |
| `dry_bank_channel_speed_ratio` | at least 0.95 | the lowest of `channel_speed` for channels 1, 2, 4 and 10 cells wide between dry banks |
| `diagonal_channel_loss` | none | 1 minus the speed of the front, over the analytic speed, in a channel one cell wide at 45 degrees whose cells touch only at corners |

**A slab with a steep edge is not the layer of the creep criterion, and it is not left out.** The 5 m slab of
the tests runs for six hours as well. At 60 m friction holds its end face, and it counts. At 30 m
the face is steeper than friction can hold, so the slab must slump: it is reported under
`edge_too_steep`, from the start and from half an hour on. Whoever takes the 30 m value has to look at both.

## 5. What was changed after the first run

### 5.1 After the first results had been read

The solver had been run on every bed, and the results had been read, when these were made. Sections 1
to 4 stand as they were. No effect at 60 m or 30 m, no reference and no threshold was changed.

1. **How `same_feature_30m` is drawn.** Section 1 says 2 x 2 cells for each cell. That is the wrong picture.
   A row of 60 m blocks that touch at corners is, at 30 m, a row of pools joined by necks, and a staircase
   of 60 m blocks has real corners 60 m long. The tests say the same of their own refinement
   (`_wide_front`). Drawn like that, the front in the three staircase patterns was 68 to 130 % late, the side
   branches 122 and 145 % and the cliff 207 %, the wall still leaked, and nothing got through the run-up channel. The feature is now
   drawn as the strip of ground it stands for: the straight channel of about the same width for a staircase, and
   two 30 m cells across, joined by faces, for a diagonal channel or wall.
2. **More runs beside the effects.** Climbs: the same water and distance with nothing to climb. The surge: how far noise in
   the bed moves the arrival in single cells, because a station wider than a cell showed nothing.
3. **Finer cells** for the climbs and for the noise case, in the data file only, to see whether the error goes away.

### 5.2 Definitions added after a review

An AI agent that had not made these measurements reviewed the page and its numbers, and reran part of them with code of its own.
What follows was written and committed on 2026-12-26 **before any of the runs it asks for**, but after everything in section 6 had been
read, and after the review's own results: on a 20 % and a 100 % slope with the pass at 1.2 of the total head, the solver arrives and
no reference does; without the film, the cliff's arrival is the same; the vertical sill gives 314 s with the independent scheme. So the outcome of
several of these runs was expected. Sections 1 to 4 stand, and so does every effect defined there.

1. **"Infinitely late" is wrong for the climbs.** A fault that adds energy does the reverse near the greatest height: the solver arrives
   where nothing should. A pass at half of the head hides that. So every climb and run-up case except the fixed 20 m step is run again with
   the pass at **0.8, 1.0 and 1.2 of the total head**, everything else the same. There are four outcomes: both arrive (then there is
   an effect), only the solver arrives, only the reference arrives, neither does. The last three have no number, and are never
   given one. The solver with `cos(theta) = 1` is run beside each, because its own equations let water rise by
   `u^2 / (2 g cos(theta))`. A run is given up after 300 s, or 1,000 s for the slow slug. The step keeps its height: other
   heights are other tests, which are met.
2. **Does the arrival carry the fault?** Each case gets a control, which is the same water and distance without what triggers the
   fault, with a reference of its own where the ground differs. The control's effect is subtracted. The arrival **carries the fault** at a cell size if the effect, and what is left
   of it, both have the sign that the fault has in its test, and what is left is more than 1 % and more than the uncertainty of the
   reference. The 1 % is a choice, made with most of the numbers known.

   | Family | Control | Sign of the fault |
   |---|---|---|
   | Drops | an even slope with the same mean fall | early |
   | Oblique dam | the same lake, each cell at its highest ground, so that the crest is 30 m | early |
   | Diagonal wall | a wall two cells thick, joined through faces | early |
   | Shallow angles, staircases | a straight channel along the grid | late |
   | Climbs, run-up | nothing to climb | early for the energy cases and the slow slug, which goes too far; late for the two run-up cases, which stay too low |
   | Cliff | the same without the film whose fall adds the energy | early |
   | Sills | no sill | late |
   | Side branches | every corner open, as in the test | late |
   | Noise, surge | no noise in the water, or in the bed | either |
   | Refinement only | none: what the test misses is the error of the speed itself, so all of the arrival error is it | |

3. **What L2 may take.** The effect of a case whose arrival carries the fault. For every other case the number is
   an arrival error on that bed with the fault not isolated, and the field for L2 is null, with the reason. This is stricter than section 1,
   and it can only take numbers away from L2.
4. **The worst place on the grid** is given beside the test's own place for the drops. The headline stays the test's place.
5. **The reference on steep ground.** 7.5 to 3.75 m understates how far it can still move. For the drops at the test's place, and for every climb, the independent scheme is
   also run at 1.875 m. The reference stays the one at 3.75 m, so no effect moves, and its uncertainty is the larger of the two changes.
6. **The sill's reference is a limit.** At a vertical step the shallow-water equations have no single answer. The exact value is
   that of a smooth bed as it gets steeper. The independent scheme is run on the vertical step, and with the rise spread over 60 and 240 m, and
   its answer is given beside the exact one. No uncertainty of 0 is printed for it.
7. **Creep at 30 m is not settled.** Section 4 reads "a layer below its friction angle on a slope" as a layer that friction holds
   everywhere. The slab of the tests also fits those words, and moves 3 cells of 30 m. That it does was known when section 4 was written: it
   is one of the 41 cases. A reading chosen by the agent that measures must not decide whether a 30 m grid may be launched. So the value at 30 m is
   null, with both numbers beside it, until the pre-registration's owner or an amendment says which counts.

### 5.3 Changed after the runs of 5.2 had been read

1. **When a reference is not settled.** The rule of 5.2 was that its runs disagree about whether anything arrives. For the 60 % slope at 1.2 of
   the head they all have an arrival, but at 65, 273 and 297 s with 1.875, 3.75 and 7.5 m cells: the later ones are water that has
   fallen back, met the wall behind it and come up again. The effect came out as -64 % and meant nothing. So a reference that
   moves by more than 20 % now counts as not settled. It changes that one bed. No other reference near the top moves by more than 14 %.
2. No other definition was touched. The rule of 5.2, item 2, gives the same answers with 2 % in place of 1 %. If what is left had to be
   at least half of the effect, one more case would drop out at both sizes: the side branch of 3 cells.

### 5.4 Two definitions added for solver v0.7.0 (2026-12-30)

v0.7.0 misses two cases that had no definition. No other definition was touched. The page's own run for
v0.7.0 had not been started. The first definition had been tried once at each cell size, to see that it runs.

1. **Fast flow over a cliff in a staircase** (`test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]`), in the family
   "energy on climbs". The test is new; v0.6.0 misses it too. The test's channel, one cell wide and one row up in six, with 1,200 m of its flow, 5 m
   deep at 30 m/s, over the 150 m cliff onto a dry level floor. The front reaches a station 1,500 m past the foot. Like the other cliff it has
   two references, the vertical cliff and the same spread over 60 m. The control is `cos(theta)` = 1, with which the energy does not
   rise. The fault is given the sign "early", as for the other energy cases. The trial showed the opposite, water that climbs the bank
   comes later, so by the rule the arrival will not count as carrying the fault. The sign was not changed after that.
2. **The front at 45 degrees** (`test_the_error_does_not_grow_under_refinement[front at 45 degrees]`), in the family "refinement only". The
   same front in a straight channel 240 m wide at 45 degrees, defined like the oblique channel of that family.

### 5.5 Two definitions added on 31 December 2026: pools in a diagonal channel

`tests/unit/models/test_runout_solver_pools.py` holds two misses that this page did not have (gap 212): water crosses pools in a diagonal channel too
early (`test_water_crosses_pools_in_a_diagonal_channel_on_time`, with friction 0.03 and 800 m/s², waves of 2 m every 250 m and of 3 m every 400 m). No other definition was touched.
This section was committed **before the runs it asks for, but it is not blind**: the errors of both beds by the rule of the test were known at every cell size, with and without the waves and
along the grid (section 8 of `SOLVER_CHECKS.md`). So it was expected that both arrivals carry the fault at 60 m cells, and at 30 m only the second.

- **Family "pools".** The test's own floor, channel, water and friction: 8 m deep over 720 m, released at rest in a channel two cells wide at 45 degrees. The front reaches the test's station, 2.1 km past the release.
- **Reference:** the independent scheme at 3.75 m cells on the same floor along the grid, by the order of section 1. The test itself takes this solver at 7.5 m along the grid. The two differ by 3 to 4 % on these beds.
- **Control:** the same water in the same channel on the slope without waves, as the even slope is for the drops. The fault makes the arrival early.
- **Beside it:** the same floor along the grid at the same cells. It says how much of the effect is the size of the cells and how much the diagonal channel. It is not the control, because the test asks whether the water is on time,
  not why it is early. So the second bed can carry the fault although it is as early along the grid.
- **Places:** the test's own, and the grid moved by one, two and three quarters of the way from one step of the channel to the next. The headline is the test's place, and the worst place stands beside it, as for the drops.
- **The same feature at 30 m:** the channel drawn with cells of 30 m so that it covers the same ground.

## 6. Results for v0.7.0

**An arrival error was measured on the bed of 34 of the 38 cases. It is a measured effect of the case's fault for 24 of them at
60 m and 22 at 30 m.** For the other 10 and 12 the arrival does not carry the fault. Three have no arrival at all, and one has no reference arrival.
With the two pool cases of 31 December 2026 the page was made again. The 36 older cases came out the same, value for value.

In per cent of the reference arrival; minus is early. "Own cells" is the largest effect at the cell sizes
at which the test itself misses. The data are in `reports/runout/arrival_effects_v0.7.0.json`; those of v0.6.0 are beside it. There, only `for_l2_60m` and `for_l2_30m` are
for L2, and they go together with `worst_place`.

<!-- the table is written by the script -->
| Family | Case | 60 m | 30 m | Worst place, 60 and 30 m | Own cells | Same feature at 30 m | Reference |
|---|---|---|---|---|---|---|---|
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[0.0-60.0]` | -42.1 | -18.5 | -42.1, -18.5 | -42.1 |  | 2026 s ± 0.2 % |
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[20.0-60.0]` | -34.8 | -16.3 | -34.8, -16.3 | -34.8 |  | 2081 s ± 0.2 % |
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[45.0-60.0]` | -30.9 | -13.2 | -30.9, -13.2 | -30.9 |  | 2081 s ± 0.2 % |
| dams and leaks | `test_a_diagonal_wall_one_cell_thick_holds_water` | -81.2 | -80.9 |  | -81.2 | -3.7 | 1082 s ± 0.1 % |
| drops | `test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-60.0]` | -14.1 | -7.3 | -21.6, -9.6 | -14.1 |  | 1140 s ± 0.7 % |
| drops | `test_flow_down_a_flight_of_flats_arrives_on_time[4 m every 240 m-60.0]` | -19.2 | -7.3 | -19.2, -7.3 | -19.2 |  | 688 s ± 0.6 % |
| drops | `test_flow_down_higher_drops_arrives_on_time[30 m every 600 m-467.0]` | -23.6 | -14.4 | -31.3, -14.6 | -23.6 |  | 518 s ± 1.0 % |
| drops | `test_flow_down_higher_drops_arrives_on_time[60 m every 600 m-526.0]` | -43.4 | -22.0 | -43.4, -22.4 | -43.4 |  | 587 s ± 1.2 % |
| drops | `test_flow_down_higher_drops_arrives_on_time[100 m every 900 m-866.0]` | -46.5 | -23.6 | -46.5, -24.1 | -46.5 |  | 1003 s ± 1.2 % |
| energy on climbs | `test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]` | -17.6 | -11.2 |  | +10.1 |  | 39 s ± 39.5 % |
| energy on climbs | `test_climbing_an_even_slope_never_adds_energy[0.1]` | +7.6 | +6.7 |  | +7.6 |  | 44 s ± 1.0 % |
| energy on climbs | `test_climbing_an_even_slope_never_adds_energy[0.2]` | +8.3 | +6.4 |  | +8.3 |  | 39 s ± 1.1 % |
| energy on climbs | `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | +14.7 | +11.7 |  | +11.7 |  | 31 s ± 1.1 % |
| energy on climbs | `test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]` | +14.3 | +10.8 |  | +4.7 |  | 31 s ± 1.7 % |
| energy on climbs | `test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]` | +8.2 | +7.3 |  | +2.6 |  | 45 s ± 4.8 % |
| noise | `test_noise_on_a_uniform_flow_decays[1.0]` | +8.7 | +3.2 |  | +8.7 |  | 102 s ± 0.0 % |
| pools | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-2 m every 250 m]` | -43.4 | +0.0 | -46.8, -7.3 | -43.4 | -5.3 | 681 s ± 0.2 % |
| pools | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-3 m every 400 m]` | null | null |  | null | null | never arrives |
| refinement only | `test_the_error_does_not_grow_under_refinement[front at 45 degrees]` | -1.2 | +0.1 |  | -1.2 |  | 201 s ± 0.0 % |
| refinement only | `test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed` | +0.2 | +0.2 |  | -0.6 |  | 1220 s ± 0.0 % |
| refinement only | `test_v16_in_subcritical_flow_down_a_stepped_bed` | +0.2 | +0.2 |  | +0.2 |  | 1220 s ± 0.0 % |
| refinement only | `test_an_oblique_channel_converges_at_fixed_width` | -0.7 | -0.5 |  | -0.7 |  | 201 s ± 0.0 % |
| run-up | `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | -16.7 | -7.9 |  | -2.0 |  | 105 s ± 1.8 % |
| run-up | `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | -6.3 | -2.0 |  | -6.3 | +1.1 | 53 s ± 1.6 % |
| run-up | `test_run_up_does_not_depend_on_the_cell_size` | +10.3 | +7.2 |  | +10.3 |  | 55 s ± 1.6 % |
| side branches | `test_a_side_branch_does_not_hold_up_the_valley[3]` | +17.8 | +16.0 |  | +17.8 | +15.8 | 294 s ± 0.0 % |
| side branches | `test_a_side_branch_does_not_hold_up_the_valley[14]` | +58.1 | +33.8 |  | +58.1 | +11.6 | 294 s ± 0.0 % |
| sills | `test_v13_discharge_over_a_sill[20.0]` | +7.1 | +8.8 |  | +9.8 |  | 258 s on a smooth bed; 314 s by the independent scheme on the step |
| sills | `test_v13_discharge_over_a_sill[10.0]` | +7.1 | +8.8 |  | +10.9 |  | 258 s on a smooth bed; 314 s by the independent scheme on the step |
| sills | `test_v13_discharge_over_a_sill[5.0]` | +7.1 | +8.8 |  | +11.5 |  | 258 s on a smooth bed; 314 s by the independent scheme on the step |
| sills | `test_v13_discharge_over_a_sill[2.5]` | +7.1 | +8.8 |  | +11.8 |  | 258 s on a smooth bed; 314 s by the independent scheme on the step |
| sills | `test_v13_discharge_over_a_sill_does_not_fall_under_refinement` | +7.1 | +8.8 |  | +11.8 |  | 258 s on a smooth bed; 314 s by the independent scheme on the step |
| slab edges | `test_a_slab_below_yield_only_relaxes_its_edge_on_a_fine_grid` | null | null |  | null |  | none |
| slab edges | `test_v18_a_slab_below_yield_stays_put_on_a_slope[30.0]` | null | null |  | null |  | none |
| staircases | `test_a_front_follows_a_channel_carved_through_faces[EED]` | +7.9 | +13.8 |  | +7.9 | +1.2 | 201 s ± 0.0 % |
| staircases | `test_a_front_follows_a_channel_carved_through_faces[EEEED]` | +11.7 | +24.1 |  | +11.7 | +2.4 | 201 s ± 0.0 % |
| stopped flow | `test_a_flow_that_stops_stays_where_it_stopped` | null | null |  | null |  | none |
| surge into still water | `test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water` | +6.7 | +2.7 | +6.7, +2.7 | +6.7 |  | 15 s ± 0.2 % |

**Does the arrival carry the fault of the test?** Left: the effect less that of the control.

| Family | Case | Fault makes it | Control | Left at 60 m | Left at 30 m | Carried at 60 m | Carried at 30 m |
|---|---|---|---|---|---|---|---|
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[0.0-60.0]` | early | the same lake at the same place, each cell at its highest ground | -35.2 | -16.1 | yes | yes |
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[20.0-60.0]` | early | the same lake at the same place, each cell at its highest ground | -32.9 | -15.3 | yes | yes |
| dams and leaks | `test_a_dam_holds_a_pond_at_four_fifths_of_its_height[45.0-60.0]` | early | the same lake at the same place, each cell at its highest ground | -28.7 | -12.3 | yes | yes |
| dams and leaks | `test_a_diagonal_wall_one_cell_thick_holds_water` | early | a wall two cells thick, joined through faces | -77.0 | -77.2 | yes | yes |
| drops | `test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-60.0]` | early | an even slope with the same mean fall | -14.2 | -7.5 | yes | yes |
| drops | `test_flow_down_a_flight_of_flats_arrives_on_time[4 m every 240 m-60.0]` | early | an even slope with the same mean fall | -19.2 | -7.4 | yes | yes |
| drops | `test_flow_down_higher_drops_arrives_on_time[30 m every 600 m-467.0]` | early | an even slope with the same mean fall | -25.5 | -15.9 | yes | yes |
| drops | `test_flow_down_higher_drops_arrives_on_time[60 m every 600 m-526.0]` | early | an even slope with the same mean fall | -46.4 | -24.4 | yes | yes |
| drops | `test_flow_down_higher_drops_arrives_on_time[100 m every 900 m-866.0]` | early | an even slope with the same mean fall | -49.7 | -26.2 | yes | yes |
| energy on climbs | `test_fast_flow_over_a_cliff_in_a_staircase_gains_no_energy[6-15.0]` | early | `cos(theta)` = 1, with which the test's energy does not rise | +6.1 | +9.0 | **no** | **no** |
| energy on climbs | `test_climbing_an_even_slope_never_adds_energy[0.1]` | early | nothing to climb | -0.7 | -1.5 | **no** | **no** |
| energy on climbs | `test_climbing_an_even_slope_never_adds_energy[0.2]` | early | nothing to climb | +0.4 | -1.9 | **no** | **no** |
| energy on climbs | `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | early | nothing to climb | +2.9 | -0.2 | **no** | **no** |
| energy on climbs | `test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]` | early | nothing to climb | +3.1 | -1.0 | **no** | **no** |
| energy on climbs | `test_flow_on_a_step_has_paid_for_the_climb[20.0-2-15.0]` | early | nothing to climb | -1.1 | -1.1 | **no** | **no** |
| noise | `test_noise_on_a_uniform_flow_decays[1.0]` | either | no noise in the water | +0.0 | +0.0 | **no** | **no** |
| pools | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-2 m every 250 m]` | early | the same channel without waves in its floor | -35.4 | +4.6 | yes | **no** |
| pools | `test_water_crosses_pools_in_a_diagonal_channel_on_time[high-3 m every 400 m]` | early | the same channel without waves in its floor | null | null | **no** | **no** |
| refinement only | `test_the_error_does_not_grow_under_refinement[front at 45 degrees]` | either | none: all of it is the error | all | all | yes | yes |
| refinement only | `test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed` | either | none: all of it is the error | all | all | yes | yes |
| refinement only | `test_v16_in_subcritical_flow_down_a_stepped_bed` | either | none: all of it is the error | all | all | yes | yes |
| refinement only | `test_an_oblique_channel_converges_at_fixed_width` | either | none: all of it is the error | all | all | yes | yes |
| run-up | `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | early | nothing to climb | -12.0 | +2.6 | yes | **no** |
| run-up | `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | late | nothing to climb | +1.1 | +0.2 | **no** | **no** |
| run-up | `test_run_up_does_not_depend_on_the_cell_size` | late | nothing to climb | +1.3 | -0.5 | **no** | **no** |
| side branches | `test_a_side_branch_does_not_hold_up_the_valley[3]` | late | every corner open | +7.7 | +6.6 | yes | yes |
| side branches | `test_a_side_branch_does_not_hold_up_the_valley[14]` | late | every corner open | +42.7 | +18.7 | yes | yes |
| sills | `test_v13_discharge_over_a_sill[20.0]` | late | no sill | +14.1 | +12.8 | yes | yes |
| sills | `test_v13_discharge_over_a_sill[10.0]` | late | no sill | +14.1 | +12.8 | yes | yes |
| sills | `test_v13_discharge_over_a_sill[5.0]` | late | no sill | +14.1 | +12.8 | yes | yes |
| sills | `test_v13_discharge_over_a_sill[2.5]` | late | no sill | +14.1 | +12.8 | yes | yes |
| sills | `test_v13_discharge_over_a_sill_does_not_fall_under_refinement` | late | no sill | +14.1 | +12.8 | yes | yes |
| staircases | `test_a_front_follows_a_channel_carved_through_faces[EED]` | late | a straight channel 120 m wide, along the grid | +8.0 | +13.6 | yes | yes |
| staircases | `test_a_front_follows_a_channel_carved_through_faces[EEEED]` | late | a straight channel 120 m wide, along the grid | +11.8 | +23.9 | yes | yes |
| surge into still water | `test_rounding_in_the_bed_does_not_change_a_surge_that_meets_still_water` | either | the same station with no noise in the bed | +0.0 | +0.0 | **no** | **no** |

**A pass near the greatest height.** The effect where both arrive; otherwise which one does. In brackets: the solver with `cos(theta) = 1`.

| Case | Pass, share of the head | Reference | 60 m | 30 m | 15 m | 7.5 m |
|---|---|---|---|---|---|---|
| `test_climbing_an_even_slope_never_adds_energy[0.1]` | 0.8 | 58 s ± 2 % | +8.1 (+8.3) | +5.4 (+5.5) | +2.7 (+2.9) | +0.9 (+1.2) |
| `test_climbing_an_even_slope_never_adds_energy[0.1]` | 1 | 74 s ± 2 % | +7.1 (+7.5) | +3.0 (+3.5) | -0.2 (+0.1) | -2.1 (-1.8) |
| `test_climbing_an_even_slope_never_adds_energy[0.1]` | 1.2 | never | **only the solver**, 111 s (**only the solver**, 112 s) | **only the solver**, 104 s (**only the solver**, 105 s) | **only the solver**, 99 s (**only the solver**, 100 s) | **only the solver**, 96 s (**only the solver**, 97 s) |
| `test_climbing_an_even_slope_never_adds_energy[0.2]` | 0.8 | 50 s ± 2 % | +8.6 (+9.8) | +4.7 (+5.6) | +1.5 (+2.4) | -0.6 (+0.0) |
| `test_climbing_an_even_slope_never_adds_energy[0.2]` | 1 | 65 s ± 4 % | +6.4 (+8.2) | -0.4 (+1.1) | -4.1 (-2.5) | -6.3 (-5.1) |
| `test_climbing_an_even_slope_never_adds_energy[0.2]` | 1.2 | never | **only the solver**, 106 s (neither) | **only the solver**, 90 s (**only the solver**, 94 s) | **only the solver**, 84 s (**only the solver**, 88 s) | **only the solver**, 81 s (**only the solver**, 84 s) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | 0.8 | 37 s ± 3 % | +20.1 (+23.3) | +9.3 (+13.6) | +1.7 (+6.1) | -2.2 (+2.1) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | 1 | 44 s ± 6 % | +19.9 (+41.0) | +4.0 (+12.3) | -4.2 (+3.2) | -8.3 (-1.3) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[0.6-30.0]` | 1.2 | 273 s at 3.75 m; 297 s at 7.5 m; 65 s at 1.875 m | not settled; the solver at 97 s (not settled; the solver never) | not settled; the solver at 54 s (not settled; the solver at 65 s) | not settled; the solver at 49 s (not settled; the solver at 56 s) | not settled; the solver at 46 s (not settled; the solver at 53 s) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]` | 0.8 | 37 s ± 5 % | +15.3 (+23.6) | +7.1 (+15.0) | -2.0 (+6.4) | -7.2 (+1.1) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]` | 1 | 44 s ± 14 % | +26.9 (+82.7) | +0.1 (+21.0) | -12.0 (+1.8) | -17.4 (-4.5) |
| `test_climbing_a_long_steep_ramp_never_adds_energy[1.0-15.0]` | 1.2 | never at 3.75 m; never at 7.5 m; 287 s at 1.875 m | not settled; the solver never (not settled; the solver never) | not settled; the solver at 49 s (not settled; the solver never) | not settled; the solver at 43 s (not settled; the solver at 57 s) | not settled; the solver at 40 s (not settled; the solver at 52 s) |
| `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | 0.8 | 200 s ± 2 % | -11.1 (-11.1) | +2.5 (+2.5) | +3.1 (+3.1) | +3.7 (+3.7) |
| `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | 1 | never | neither (neither) | neither (neither) | neither (neither) | neither (neither) |
| `test_a_slow_slug_going_up_a_plane_is_ballistic[15.0]` | 1.2 | never | neither (neither) | neither (neither) | neither (neither) | neither (neither) |
| `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | 0.8 | 65 s ± 2 % | -5.9 (-5.9) | -1.8 (-1.8) |  |  |
| `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | 1 | 78 s ± 3 % | -5.5 (-5.5) | -2.2 (-2.2) |  |  |
| `test_run_up_along_a_diagonal_channel_lifts_the_centre_of_mass_as_on_a_plane[0.1]` | 1.2 | 114 s at 3.75 m; never at 7.5 m; never at 1.875 m | not settled; the solver at 98 s (not settled; the solver at 98 s) | not settled; the solver at 100 s (not settled; the solver at 100 s) |  |  |
| `test_run_up_does_not_depend_on_the_cell_size` | 0.8 | 67 s ± 2 % | +10.1 (+10.3) | +5.9 (+6.0) | +2.5 (+2.7) | +0.3 (+0.5) |
| `test_run_up_does_not_depend_on_the_cell_size` | 1 | 80 s ± 3 % | +8.5 (+8.8) | +3.5 (+3.8) | -0.4 (-0.1) | -2.6 (-2.4) |
| `test_run_up_does_not_depend_on_the_cell_size` | 1.2 | 116 s ± 12 % | -5.3 (-4.7) | -12.0 (-11.7) | -16.3 (-15.9) | -18.7 (-18.4) |
<!-- end of the table -->

| | 60 m | 30 m |
|---|---|---|
| **The arrival carries the fault** | **24 cases** (13 early, 11 late) | **22** (10 early, 12 late) |
| Fault not isolated | 10 | 12 |
| Early | 15 cases | 13 cases |
| Late | 19 | 20 |
| On time | 0 | 1 |
| Null | 4 | 4 |
| Within 10 % | 16 of 34 | 20 of 34 |
| Earliest | -81 %, the diagonal wall; then -47 %, drops of 100 m | -81 %, a wall one 30 m cell thick; then -24 %, drops of 100 m |
| Latest | +58 %, a side branch of 14 cells | +34 %, the same |

The five sill cases share one bed at 60 and 30 m, and so do the two stepped-slope cases, so these are 29 different numbers and not 34. Of the 24 and 22, 19 and 17 are different.

**What changed from v0.6.0.** The bed of each case that v0.6.0 missed and v0.7.0 meets was run again. In per cent, v0.6.0 then v0.7.0:

| Case, now met | 60 m | 30 m |
|---|---|---|
| channel at 14.0 degrees, 120 m wide | +12.0, +0.2 | +14.9, +0.3 |
| channel at 14.0 degrees, 240 m wide | +6.1, -0.3 | +6.1, +0.2 |
| channel at 36.9 degrees, 120 m wide | +5.5, 0.0 | +7.0, +1.5 |
| channel at 5.7 degrees, 120 m wide | +9.0, +0.7 | +16.6, +1.1 |
| channel at 5.7 degrees, 240 m wide | +7.2, +0.4 | +6.5, +0.4 |
| front along the 3-2 staircase | +9.5, -0.4 | +27.5, +1.2 |
| cliff in a diagonal channel (the pool below it, not the fault) | +10.0, +11.3 | +5.3, +5.3 |

These channels have banks of 150 m. In a smooth valley the gain is small or none (gap 109). Arrivals over drops did not change at all.

**What each family says.**

- **Drops** *(added 31 December 2026)*: at 30 m "four places" here are only two different ones, because 30 m is a whole cell. The four that differ, for all seven beds, are in
  `reports/runout/drop_places_v0.7.0.json`, and section 7 of `reports/runout/SOLVER_CHECKS.md` has old and new side by side. The worst places stay within a point; no number on this page changes.
- **Drops** are early at every place of the grid: 14 to 47 % at 60 m and 6 to 24 % at 30 m. At 60 m the worst place is much worse than the
  test's own for two of them: 22 for 14 %, and 31 for 24 %. An even slope with the same fall is within 4 %.
- **Pools** in a diagonal channel two cells wide, with friction 0.03 and 800 m/s²: water crosses the first bed 43 % early at 60 m and 34 to 47 % by the place of the grid. The channel without
  waves is 8 % early, and the same floor along the grid 10 %. At 30 m it is on time at the test's place and up to 7 % early at others, so the fault is not carried there.
  **The second bed has no number.** By the rule of this page, a mean depth over 0.5 m, the flow of the reference never arrives: it stays thinner, and the solver's does not. By the rule of the test, 0.3 m in any place,
  the solver is 34 % early at 60 m (33 to 41 %) and 21 % at 30 m (21 to 25 %). That was expected to give a number for L2 (section 5.5) and does not. The definition was fixed before the runs, so it was not changed.
- **Dams** fill early, because the crest is too low: 31 to 42 % at 60 m and 13 to 19 % at 30 m, at the worst place.
  With each cell at its highest ground the same lakes are 1 to 7 % early, so the averaged crest is nearly all of it.
  The **wall one cell thick** leaks almost from the start at either size. The same wall drawn with 30 m cells
  is two cells thick and holds: 4 % early.
- **Staircases** carved in a mixed pattern are late by 8 and 12 % at 60 m (v0.6.0: 30 and 26 %). The same channels at 30 m: 1 and 2 %. The same patterns with
  30 m cells, half as wide: 14 and 24 %.
- **Side branches**: 18 and 58 % late at 60 m. About 10 and 14 points of that remain with every corner open, so
  they are the water that the branch takes and not the fault. The same valleys at 30 m: 16 and 12 % late.
- **Sills**: 7 % late at 60 m, 9 % at 30 m, 12 % at 2.5 m. It grows because an error of the other sign shrinks: with no
  sill the front is 7 % early at 60 m and 4 % at 30 m. In the tests the discharge is short by 17 to 18 % at every size.
  **The sign depends on the reference.** 258 s is right for a smooth bed: with the rise spread over 60 or 240 m the independent scheme gives
  260 s. On the vertical step itself it gives 314 s, and against that the solver is 12 % early at 60 m and 11 % at 30 m.
  The test judges the discharge by the smooth-bed value, so the effect does too.
- **Climbs: the arrival at half of the head does not show the fault.** It is 5 to 15 % late, while energy from nothing makes flow early.
  Most of the delay is the thin front of a fast flow without friction, which is 8 to 12 % late with nothing to climb. Without that, 3 points later to
  2 points earlier is left, and at the 15 m cells of the 100 % slope and of the step 5 and 4 points earlier. So the energy can be
  seen there. An earlier version of this page said that it cannot.
- **Climbs near the greatest height.** On the even slopes of 10 and 20 %, with the pass at 1.2 of the head, **the solver arrives and the reference never does**, at 60,
  30, 15 and 7.5 m cells, 81 to 111 s after the start. Smaller cells do not mend it. Nor is it only the `cos(theta)` in the
  equations: without that it still happens, except on the 20 % slope at 60 m. On the slopes of 60 and 100 % the reference is not settled at that height. The solver arrives there
  too, except on the 100 % slope at 60 m. With the pass at the head itself both arrive, and on the four slopes the solver goes from 6 to 27 % late at 60 m to
  2 to 17 % early at 7.5 m. "Never" means never 0.5 m deep in the independent scheme. A thin tip may truly rise above the
  mean head, because the front takes energy from the water behind it.
- **Run-up**: neither case of a run-up that stays too low can be seen in the arrival. The one along the grid is late by 10 %, but by 9 % with nothing to
  climb. The diagonal one is early by 6 %, and by 7 % with nothing to climb. The slow slug, which goes too far, is
  12 points early at 60 m without its control. At 30 m the sign is the other one, so there it is not isolated.
- **Fast flow over a cliff in a staircase**: 18 and 11 % early at 60 and 30 m, and 10 % late at 15 m, against a reference that is itself only known
  to 40 %, because it depends on whether the fall keeps its speed. With `cos(theta)` = 1 the arrival is 24, 20 and 16 % early. So the fault,
  water that climbs the bank, makes the flow later, not earlier as was assumed in 5.4, and the case has no number for L2.
- **Noise**: 9 and 3 % late, the same to 0.1 points without the noise. The case has no visible effect of its own.
- **Surge into still water**: 7 and 3 % late, all of it from the cell size. Rounding moves a station by less than 0.03 %. In
  **single cells** it moves the arrival by up to 2 % at 60 m and up to 48 % at 30 m, where it is more than 1 % in 2.5 % of the cells.
- **Refinement only**: at most 1.2 %.
- **Slab edges and stopped flow**: null. The slab's front moves 0, 90, 60 and 45 m at 60, 30, 15 and 7.5 m. On the bed of the
  stopped flow, no new ground gets 0.5 m deep between half an hour and six hours, at 90, 60 or 30 m.

**One more thing was found.** The front of the noise case, 8 m deep at Fr = 1 on level ground without friction, does not
converge to the exact one: +8.7, +3.2, -0.7, -2.8 and -4.0 % at 60, 30, 15, 7.5 and 3.75 m, with or without noise. The
independent scheme is within 0.3 % at 3.75 m. The cause is not known (gap 107).

**The four criteria.**

| Criterion | 60 m | 30 m | Bound | |
|---|---|---|---|---|
| `creep_cells_in_six_hours` | 0 | **not settled** | below 1 | met at 60 m. At 30 m: 0 cells for a layer that friction holds everywhere, 3 cells for the slab of the tests, all in the first half hour (5.2, item 7) |
| `mass_error` | 1.0e-14 for both | | at most 1e-9 | met |
| `dry_bank_channel_speed_ratio` | 0.998 | 0.998 | at least 0.95 | met |
| `diagonal_channel_loss` | -0.4 % | -4.1 % | measured | the front is faster than the analytic speed, so there is no loss |

At 60 m all three bounded criteria are met. At 30 m two are, and the third waits for a ruling.
L2 does not let anything excuse creep, so a 30 m grid cannot be launched before that.

**What this means for the choice of grid.** It does not make the choice.

- 30 m cells cut the early errors of drops and dams to 40 to 60 % of what they are at 60 m, and repair a barrier that is one
  60 m cell thick.
- 30 m cells do not mend the sills, which are about as late. The side branches gain a little, from 18 and 58 % to 16 and 12 % for the same valley, and so do
  the carved staircases.
- A feature one cell wide is as wrong at 30 m as at 60 m. It is then a feature 30 m wide, which a 60 m grid
  cannot draw at all.
- So the errors have both signs on both grids. On a real bed they partly cancel, by an amount that nobody
  has measured. An arrival at 30 m that is later than at 60 m is what the drops and dams give, and does not show that it is right.
- No factor taken from this table can correct a run: the effects depend on the distance, the place of the grid and the
  beds chosen here.

**L2** has a number for 24 of the 38 cases at 60 m and for 22 at 30 m. By the rule that is in place it stays refused. An arrival that should not exist, as
near the top of the climbs, has no relative error, so more runs of this kind will not give those cases a number.

## 7. How to repeat it

One command runs what is missing for the source in the tree, and another writes the data and the table. The prose of
section 6 is for v0.7.0 and has to be written again for another solver. The whole of it, 667 runs, took about 15 minutes of processor time on 31 December 2026, the longest single run about 2.
A new solver repeats 462 of them, about 5 minutes; those of the independent scheme are kept.

```
python scripts/runout_arrival_effects.py run --work DIR
python scripts/runout_arrival_effects.py write --work DIR
```
