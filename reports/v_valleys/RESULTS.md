# Why flow is late in V-shaped valleys that cross the grid

Measured 30 December 2026 with solver v0.7.0, for gap 109. The proposal that follows from it is `docs/adr/ADR-0032-false-pits-in-crossing-valleys.md`.
An AI agent did this work and wrote this page. No person has reviewed it.

**In short**

- **The cause is the bed and not the solver.** A V-shaped valley drawn in cells gets a row of false pits along its lowest line. The flow has to fill each one
  and climb out of it. With the pits filled and nothing else changed, 89% late becomes 38%, 268% becomes 37%, and flow that never arrived does arrive.
- **None of nine changes to the scheme removes it.** They move the 89% to between 65 and 132%.
- **It matters on real terrain where the bed goes in as it is**, as in the hindcast benchmark. By shape alone, 22 to 31% of the Langtang path is in the slow regime at 60 m cells and
  4 to 21% at 30 m. The corridor beds of the ensemble are filled or cut before a run, so they do not have these pits.
- **Two errors remain after the pits are gone.** Narrow valleys are still up to 38% late at 30 m cells and 48% at 60 m, and more with steep sides at 60 m or with weak friction. And where the valley floor has real drops, flow arrives up to 20% early at 30 m
  cells and up to 53% at 60 m. Today the pits hide that.

All valleys are made up, and every arrival is compared with the same solver along the grid at finer cells. That shows what the drawing and the angle do. It does not show
that an arrival is right. No event was run, and no Langtang arrival, depth or reach was read.

## The published numbers come back

All 16 cases tried give the values of `reports/runout/oblique_channels_v0.7.0.json` to the three decimals kept here, for example +0.887 at 20 degrees and 60 m with sides of 0.3, and +2.683 at 14 degrees and 30 m
with sides of 1.0 (`causes.json`, "published" and "as_drawn").

## Where the pits are

A cell takes the height of the valley at its centre. The lowest cells follow the axis in steps, so they lie on it at one place and up to half a cell beside it at the next. Beside it they are higher, by the
steepness of the side. Where that rise beats the fall of the valley, the next cell down the valley is higher, and there is a pit:

    side * tan(angle to the nearest grid axis or diagonal) > slope of the valley

This has no fitted number. It is right for all 96 beds tried: two valleys, three cell sizes, 16 angles (`pits.json`). It says why nothing is wrong at 0 and 45 degrees, why the gentle valley is fine at 6 and 37
degrees, and why steep sides are worse. The pits are up to 5 m deep with sides of 0.3 and 22 m with sides of 1.0 at 60 m cells, and shrink in proportion to the cell.

**A floor two cells wide has none.** Then every step of the staircase lies on the floor.

**How a cell gets its height matters.** The published cases take the height at the centre. Real terrain is a mean over the cell. With means the gentle valley is 37% late in place of 89%.
The steep one is still 130% late at 30 m cells and 20 degrees, and does not arrive at 60 m.

## The causes, one at a time

Lateness in percent against the published reference. "None" is nothing within 900 s. (`causes.json`)

| Changed | Sides 0.3, 60 m, 20° | Sides 1.0, 30 m, 14° | Sides 1.0, 30 m, 20° |
|---|---|---|---|
| nothing | 89 | 268 | none |
| **pits filled to the lip** | **38** | **37** | **37** |
| sills cut to the pit above | 37 | 27 | 20 |
| lowest cells put at the height of the axis | 20 | 14 | 6 |
| the same valley along the grid, same cells | 13 | 9 | 9 |

So for the gentle valley the 89 points are about 51 from the pits, 18 from a floor that still falls in steps, 7 from the angle and 13 from coarse cells. For the steep one at 14 degrees they are 231, 23, 5 and 9.
Each number is what one more change took away in this order; another order would share them out differently.

| Suspected cause | What was done | Result (sides 0.3, 60 m, 20°: 89% late) |
|---|---|---|
| Stepped lowest line, false pits | filled, cut, or put at axis height | **the main cause**: 38, 37, 20 |
| Ponding | pits full of still water at the start. Arrival is a rise of 0.5 m, for which the unchanged bed is 94% late | 78. In the steep valley at 14° 272 becomes 63. So filling them is most of the delay there and a small part of it here; the rest is lost at the sills |
| Friction path | no friction, against a reference without friction | 45, and 150 in the steep valley. The pits alone hold the flow; friction about doubles it. The stepped line is at most 8% longer than the straight one |
| Numerical diffusion | flux viscosity x 0.7 and x 1.5; no slopes of depth in a cell | 111, 65, 84. More diffusion makes it *faster*, by helping water over the sills. It is not the brake |
| Hydrostatic reconstruction | every fall a step; every fall under water a slope; no climb by the velocity head | 88, 115, 73 |
| Corner links and the staircase rule | taken out | 132, 88. The links help. The rule of v0.7.0 does nothing here |
| `cos(theta)` | set to 1 | 87 |
| Wetting and drying | dry below 0.002, 0.2 and 1 m in place of 0.02 | 83, 86, 84 against 84 (reference at 20 m cells) |
| Cells against bed | the bed that the 60 m grid drew, solved at 15 m cells | 28. A pit is worse in whole cells, which are flat and hold more |
| Place on the grid | axis moved by a quarter and half a cell | 95, 100. **Along the grid this alone moves the arrival by 23 points at 60 m and by 31 in the steep valley at 30 m** |

The scheme was changed in copies held in memory (`scheme.json`). `src/` was not touched. In a second valley, sides 1.0 at 6 degrees and 30 m, the same changes move 52% to between 20 and 58%. The 20 is "every fall a step",
which leaves the gentle valley at 88.

**What is left on a filled bed** is mostly one thing: the lowest line still falls in steps and turns at each of them, and the water runs up the bank at every turn. Without the climb by the velocity head 38% becomes 19%.
But real water does run up banks, and the run-up tests need that term, so it is not a remedy. This part grows as friction gets weaker: 50 to 65% with `xi` 2000 and 90 to 92% with no turbulent friction, against 34 and 45% with `xi` 800
(reference at 20 m cells).

## Which valleys are slow

Twelve valleys with round numbers: slope 3 or 8%, sides 0.3 or 0.6, floor 0, 60 or 120 m wide, cells that hold means, 10 to 30 degrees to the grid (`shapes.json`).

| | 60 m cells | 30 m cells |
|---|---|---|
| Pits of 1 m or more | 22 to 81% late, and 3 of 8 never arrive | 27 to 67% late |
| Pits of less than 1 m | 16 to 30% late | 4 to 19% late |
| No pits | 7% early to 27% late | 2% early to 9% late |

So "slow" below means: a straight valley of that shape, averaged to cells, has false pits of 1 m or more.
With a floor of two cells or more, flow is 7% early to 9% late at angles up to 30 degrees.

## Does it matter at Langtang

From the path and the 60 m terrain of the Langtang event pack, committed on the branch of pull request 39. Geometry only (`scripts/runout_valley_geometry.py`, `langtang_geometry.json`), at 429 stations 250 m apart.

| | Whole path | 0–10 km | 10–40 km, gorge | 40–70 km | 70–108 km |
|---|---|---|---|---|---|
| Angle to the nearest axis or diagonal, median | 10° | 10° | 10° | 7° | 12° |
| Slope of the floor, median | 2.2% | 18.7% | 3.4% | 2.7% | 0.5% |
| Steepness of the sides, median | 0.44 | 0.39 | 0.62 | 0.54 | 0.18 |
| Floor in 60 m cells, median | 0.9 | 1.0 | 0.7 | 1.0 | 1.0 |
| Floor in 30 m cells, median | 1.8 | 2.0 | 1.4 | 2.0 | 2.1 |
| Side, angle and slope allow pits | 75% | 8% | 72% | 79% | 91% |
| **Slow at 60 m cells** | **22 to 31%** | 0% | 43 to 53% | 12 to 25% | 21 to 25% |
| **Slow at 30 m cells** | **4 to 21%** | 0% | 13 to 45% | 1 to 19% | 0 to 9% |

- **The two ends of each range.** A 60 m terrain cannot tell a floor under 60 m from none: known V-shaped valleys read as floors of 15 to 60 m. The low end takes the reading as it is, the high end takes any floor
  under 60 m for none. 58% of the path reads under 60 m. **The 30 m row is derived from 60 m data**, because no 30 m terrain of the path is committed.
- Steep sides read up to 40% too gentle, so the shares are more likely too low than too high.
- Directions read over 0.5 and 1.9 km in place of 1 km change the shares by at most 2 points. Counting pits from 0.5 m gives 29 to 37% at 60 m, from 2 m 12 to 21%.
- **The terrain itself has closed hollows of 1 m or more on 34% of the path**, 50% in the gorge, up to 51 m deep. Beyond 10 km they lie on 50% of what is called slow and on 31% of the rest. So the shape says something about them,
  but it is not their only cause. 8% are deeper than a staircase can make: errors in the elevation data, or real.
- No single turn of the whole grid helps: the slow share at 60 m stays between 28 and 37%.

## What could mend it

| | Effect on lateness | Risk of earlier arrivals over drops | Cost of a run | Work |
|---|---|---|---|---|
| **A. Fill the false pits before the run** | 89 to 38, 268 to 37, never to 37. Leaves narrow valleys up to 38% late at 30 m, 48% at 60 m, and 83% there with sides of 1.0 | **yes**, see below | nothing | small: one step where the ground is prepared, and an amendment of the benchmark |
| B. Cut the sills | about the same | larger than A, by 4 to 11 points at the worst | nothing | as A. It lowers ground |
| C. Finer cells | alone not enough: at 15 m cells the steep valley is still 58% late, 36% with means. With A as well 26 and 25% | smaller at finer cells | 8 times for each halving | none in the code, but 64 times the cost from 60 to 15 m |
| D. Grid turned to the valley | to what it is along the grid: 22% early to 13% late by place, 80% late with sides of 1.0 at 60 m | none new | none | useless for one grid (above). A grid that follows the valley is a new solver |
| E. Channel inside the cell | not tried. It is the only one that also treats floors narrower than a cell | unknown | a little | large: storage, faces, friction and every test change. Known in river models (Neal et al. 2012, doi:10.1029/2012wr012514; Casulli 2009, doi:10.1002/fld.1896), made for slow water |
| F. Another reconstruction, or more diffusion | 65 to 132 in place of 89 | would change the drops along the grid too | little | medium. No form tried helps enough |

**The risk of A.** In valleys that cross the grid *and* whose floor is level between real drops, the pits make flow late and the drops make it early (`remedies.json`, 14 to 31 degrees):

| Friction, cells | As drawn | Pits filled | Sills cut |
|---|---|---|---|
| `mu` 0.005, 60 m | 45% late to never (12 of 18) | 32% early to 12% late | 43% early to 2% late |
| `mu` 0.005, 30 m | 11% late to never (7 of 18) | 19% early to 25% late | 29% early to 14% late |
| `mu` 0.03, 60 m, one bed | 55% late to never (1 of 3) | 34 to 53% early | 47 to 58% early |
| `mu` 0.03, 30 m, one bed | 8 to 35% late | 14 to 20% early | 20 to 27% early |

In the last bed the flow creeps, with friction close to holding it, and along the grid at 60 m it never arrives at all. A level floor has false pits at every angle but 0 and 45 degrees, because it has no slope.

## Independent review

30 December 2026, by another AI agent. All six records of this folder were made again and came out identical. New valleys, none of them held out for T1 to T7 of ADR-0032:
`scripts/runout_v_valleys_review.py`, `review.json`. Arrivals are at 0.5 m of water, as in the benchmark, against 15 m cells.

**The pit rule** on beds drawn at random. Bends and changing slopes are judged by reaches of five cells.

| | Height at the centre: right, missed, too many | Mean of the cell: right, missed, too many | Deepest pit over the proposed limit |
|---|---|---|---|
| 120 straight valleys | 119, 0, 1 | 114, 0, 6 | 0.82 and 0.38 |
| 320 reaches with bends up to 40° each way | 312, 3, 5 | 264, 0, 56 | 0.81 and 0.37 |
| 507 reaches, slope from 15 to 1% | 489, 1, 17 | 401, 0, 106 | 0.84 and 0.39 |

So the rule carries over to bends. For means it is an upper bound.

**Filling removes the delay, on bends too.** Sides 0.5, slope 5%, `mu` 0.01, lateness in percent for releases 24 and 36 m deep:

| | 30 m: as drawn | 30 m: filled | 60 m: as drawn | 60 m: filled |
|---|---|---|---|---|
| Along the grid | 6, 6 | 6, 6 | 22, 10 | 22, 10 |
| 11° | 22, 13 | 18, 11 | 416, 37 | 35, 32 |
| 28° | 28, 17 | 15, 8 | none, 74 | 26, 18 |
| Bend of 35° each way | 9, 4 | 2, 0 | 224, 28 | 10, 11 |

**Where friction nearly holds the flow, filling is not enough at 60 m.** Slope 3%, at 11 degrees: 44, 82 and 205% late with `mu` 0.02, 0.025 and 0.03, and 51, 74 and 179% along the grid, which has no pits.

**A real hollow that is filled lets flow through early.** Valley along the grid, so no false pits, slope 8%, hollows at 0.95 of the proposed limit:

| Hollows | 30 m: kept | 30 m: filled | 60 m: kept | 60 m: filled |
|---|---|---|---|---|
| Two, sides 0.5 | 8% late | 6% late | 32% late | 6% late |
| Four, sides 0.5 | 11% late | 6% late | 157% late | 9% early |
| Two, sides 0.8 | 11% late | 8% late | 64% late | 8% early |
| Four, sides 0.8 | 22% late | 7% late | none | **54% early** |

With the reference at 10 m cells the last one is 51% early. No test of ADR-0032 looks at this.

## Added for the revision of ADR-0032

30 December 2026, by an AI agent, after the review. Nothing was built, and none of the valleys held out for the tests was run.

**How deep a false pit can be** (`scripts/runout_pit_depth_limit.py`, `depth_limit.json`; geometry only, 300 random beds of each kind, two sides that differ, steepness read from the heights). ADR-0032 has the derivation.

| | Height at the centre | Mean of the cell |
|---|---|---|
| Limit, cell size times steepness | 1/2 | 1/4 |
| False pits | 2,112 | 1,769 |
| Deepest over the limit | 0.99 | 1.18 |
| Deeper than the limit | 0 | 17, where the two sides differ |
| Deepest where the floor falls at 2 to 5%, 5 to 10% and 10 to 20% of the steepness | 0.83, 0.73, 0.55 | 0.86, 0.70, 0.47 |

**The table of early arrivals above covers 14 to 31 degrees only, as it says. At 45 degrees filled ground is earlier**: up to 42% at 30 m cells and 57% at 60 m (`remedies.json`). There are no false pits at that angle. Without filling, the two valleys tried below are 9 to 42% early there.

**Do those early arrivals hang on details of the bed?** (`scripts/runout_drops_rounding.py`, `drops_rounding.json`; 30 m cells, change of arrival in percent, three draws of 1 mm of noise; in the last column cells hold the mean of the sides)

| | Filled | Rounded to 1/16 m, filled | Noise, filled | Noise, not filled | Means, filled |
|---|---|---|---|---|---|
| Sides 1.0, 30 m every 600 m, 31° | -19 | -19 | -19, -19, -19 | none, none, none | -17 |
| the same at 45° | -42 | -42 | -42, -42, -42 | -28, -28, -42 | -30 |
| Sides 0.3, 12 m every 300 m, `mu` 0.03, 31° | -20 | -20 | -20, -20, -20 | 17, 17, 17 | -17 |
| the same at 45° | -31 | -31 | -31, -31, -31 | -9, -13, -29 | -19 |

On filled ground they do not. Without filling, at 45 degrees, they do. Where cells hold means, filled ground is 2 to 12 points less early in these four.

## Second review

30 December 2026, by another AI agent: of the revision of ADR-0032. None of the valleys held out for the tests was run.

**The early arrivals above are against 20 m cells along the grid. T4 asks for 10 m, and there most of them go.** Only the references were run again (`scripts/runout_drops_reference.py`, `drops_reference.json`). 30 m cells, change of arrival in percent:

| | Against 20 m, as above | Against 10 m | Against 5 m |
|---|---|---|---|
| Sides 1.0, 30 m every 600 m, `mu` 0.005, 31°, filled | -19 | **+20** | +29 |
| the same at 45°, filled; not filled | -42; -29 | -15; +5 | -8; +13 |
| Sides 0.3, 12 m every 300 m, `mu` 0.03, 31°, filled | -20 | -23 | -26 |
| the same at 45°, filled; not filled | -31; -27 | -33; -30 | -35; -32 |
| the same at 31° and 45°, means, filled | -17; -19 | -20; -22 | -22; -25 |
| All six patterns with `mu` 0.005, 14 to 45°, filled | -42 to +25 | -15 to +82 | |

- So filled ground breaks the 18% of T4 in one of the seven patterns, the one where friction (0.03) is close to the mean fall (0.04).
- **At 45 degrees flow is early without any filling too**: up to 30% at 30 m cells and 59% at 60 m.
- One more valley, not recorded in a file: sides 0.6, 25 m every 500 m. With `mu` 0.005 filled ground is 5 to 21% late at 22 and 37 degrees and 8 to 14% early at 45. With `mu` 0.03 nothing arrives in 1500 s, along the grid or across it.

## Not done, not known

- The sub-grid channel and the fitted grid were not built. What is said of them is judgement.
- Straight valleys only. A bend was not tried here; the review above tried one.
- Nothing was compared with an independent scheme. The references are this solver, which itself arrives early over drops (gap 84).
- The other event packs were not measured. Those of Chamoli, Kolka, Bondo and Aru have 30 m cells and go to the solver with their pits.
- A form of B that also evens out the floor between pits was tried in scratch. It was no better on cells that hold means, and was dropped.

## How to make it again

One process. The first command takes about 20 minutes, most of it for `scheme`; it keeps what it has done in the work folder. The second takes ten seconds.

```bash
uv run python scripts/runout_v_valleys.py pits causes shapes remedies scheme --work DIR
P=data/benchmark/runout/langtang-lhende-2026
for f in path.csv terrain_glo30.tif; do git show origin/claude/langtang-pack-a27f51:$P/$f > PACK/$f; done
uv run python scripts/runout_valley_geometry.py --pack PACK
```

`runout_v_valleys_review.py`, `runout_pit_depth_limit.py` and `runout_drops_rounding.py` need no arguments and take a minute or less each.

The terrain numbers were produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
