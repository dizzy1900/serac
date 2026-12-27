# What each missed solver case does to an arrival time

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, the solver of this repository, on
> made-up beds. No Langtang arrival or reach was read or used.

Solver v0.6.0 misses 41 of its verification cases (`RELEASE_STATUS.md` gap 84). Condition L2 of the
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

The families are of 41 cases in all. The script holds the exact numbers, and reads the cases from the tests.

**Choices that set the size of an effect**, each made once and before any run:

- **Half of the total head** for a pass. Near the greatest height that the flow can reach, any fault
  makes the arrival infinitely late; near the bottom, none matters. Half is neither.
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

## 6. Results

Not measured yet.
