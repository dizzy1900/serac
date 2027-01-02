# Solver 0.7.0 against three flows that somebody measured

1 January 2027. Written by an AI agent (Claude). The plan, `MEASURED_FLOWS_PLAN.md`, was committed
and pushed before any run. A second agent that had no part in the work tried to refute the first
version of this page and found 21 faults; they are listed in section 10 and corrected here.
**No person has reviewed any of it, and no specialist has seen it.**
Solver: `serac-swe-voellmy` v0.7.0, as it ships. It is **NOT r.avaflow**.

> **Nothing here shows that the solver is validated.** Three flows were compared: a dam-break
> flood of water in a real valley, a dam break of water in a laboratory, and six debris flows of
> 8 and 10 m³ in a concrete flume. None is a rock-ice avalanche, none is longer than 13 km, and
> the friction was either taken from what other people used or fitted. Nothing ran on the Langtang
> corridor or on an event of the hindcast benchmark, and no Langtang arrival or reach was read or
> written. `solver.py`, `solver_kernel.py`, `params.py`, every bound, default and registered plan
> are as they were. The stored ensemble is from solver v0.2.0 and plays no part here.

## 1. In short

This is the first time the solver met a measurement. Before, it was tested against formulas,
against itself on finer cells and against another program.

| Flow | Ground | What the solver did | How sure |
|---|---|---|---|
| Water, 49 million m³ in my cells, 19 and 22 minutes between three points | a real valley (Malpasset 1959), 60, 30 and 20 m cells | **At the third point, in the flood plain: 8 % early with the friction K 30, at 60, 30 and 20 m cells alike; about 20 % early with K 40; 27 % early to 3 % late over the whole bracket of friction.** **At the second point, at the edge of the flood: 20 % early to 10 % late if the first 0.1 m of water counts as arrival, and 6 % early to 37 % late if the first 0.5 m counts.** The friction, which nobody measured, decides most of it | Two times, known to 10 or 20 s. The ground is a mesh that others made |
| Water, 0.3 m deep, 4 m of travel, 2 s | a level laboratory flume, 4, 2 and 1 cm cells | Without friction the front is 6 % slow to 15 % fast, **but for the wrong reason**: its speed is set by the depth that the solver calls dry, and moves by 20 % with it. With the two other frictions that were set beforehand it is within 8 %, and up to 26 % slow | Front speeds and 300 water levels, read from video |
| Wet sand and gravel, 8 and 10 m³, 90 m, 10 to 20 s | a concrete flume at 31 degrees that ends on a pad at 3 degrees, 0.5 to 0.125 m cells | With friction fitted to one flow, the first readings on the steep part of five other flows came out within 0.5 s. **That says little about the solver:** the measured times of the fitted flow alone foretell them nearly as well. **Where the ground flattens the model failed:** it is 2 to 11 s early against the body of all six flows at 80 m, it ran 5 to 9 m beyond the deposits of the small flows in one reading of the ground and off the end of the pad in the other, and it is 30 % early at the pad station for the one flow that clearly reached it | Laser thickness at five stations, six flows. What counts as the arrival of a rough flow is itself unsure by seconds |

What this says about a rock-ice avalanche over 100 km is in section 8. In one sentence: on one
real valley the solver moved water to within 10 to 40 % of the measured times, early at one point
and early or late at another, when somebody had told it the friction; and nothing about stopping,
about friction that it has to find itself, or about ice, melt and entrainment can be claimed.

## 2. What was chosen, and what I had seen before the runs

The plan's section 3 has the table of thirteen candidates with what each measured, on what
ground, its licence, its size and whether it can be read without an account. Three were taken,
water first:

| Case | Source | Licence | What is in the repository |
|---|---|---|---|
| W1 Malpasset dam break, 1959 | the example of TELEMAC-2D: a mesh of 13,541 points and the text with the measurements | **none found** for the mesh | nothing; the ledger gives the address and the sha256, and `scripts/measured_flows_fetch.py malpasset` gets it |
| W2 laboratory dam break | Vosoughi, Nikoo, Rakhshandehroo and Gandomi 2021, doi 10.17632/nc573y67tp.3 and 10.1016/j.dib.2021.107082 | CC BY 4.0 | two small tables copied out value for value |
| D1 USGS debris-flow flume, June 2016 | Iverson and Logan 2017, doi 10.5066/F7N58JKH | public domain | thickness and gate angle of six flows at 100 Hz, reduced from the 1,000 Hz tables (1.2 MB) |

**Not blind:** I had seen Malpasset's measured times and depths, and what three other programs
gave, before I wrote the predictions. I had seen no measured value of the flume, and none of the
laboratory case for clear water on a dry bed. The plan says so in its section 2.

**Two publishers refused the flume's main papers** (Wiley and the Royal Society, both 403). I did
not get them another way. The flume's shape comes from Major (1997) and two USGS reports, and the
place where its channel ends turned out to be uncertain by 2.5 m (section 5.4).

## 3. Malpasset: water in a real valley

A dam broke at once and its reservoir ran 12 km to the sea. Three electric transformers, A, B
and C, went out as the water reached them, at 100, 1,240 and 1,420 s after the break, times
given to 10 or 20 s. A scale model of 1:400, built in 1964, gave the highest level at nine gauges,
S6 to S14. The ground is TELEMAC's mesh, sampled onto square cells. The reservoir in my cells holds
48.9 to 49.2 million m³. I give no published figure to set beside it: the one I had in mind I
could not find again in what I read.

**Friction was not measured by anybody.** Other modellers use a Strickler value of 30 to 40 for
this valley, in a law that the solver does not have. The solver's law equals it at one depth only,
and I had to choose that depth: 10 m for the two main runs, 3 m and 30 m as a bracket. Nothing was
fitted.

### 3.1 The transformers

An arrival is the first depth above 0.1 m in the cell of the point; the plan also asked for the
first 0.5 m, and both are given. The per cent is the plain error of an interval; minus is early.

<!-- table:transformers -->
| Cells | Friction | Grid | Dry depth | Arrives at A (measured 100 s) | A to B, arrivals (measured 1,140 s) | the same with 0.5 m | A to B, to highest level | Agrees | A to C, arrivals (measured 1,320 s) | the same with 0.5 m | A to C, to highest level | Agrees |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 m | K 30 at 10 m, xi 1,939 | as the map | 0.002 m | 93 s (-7 %) | 1,173 s (+3 %) | 1,405 s (+23 %) | 1,987 s | no | 1,218 s (-8 %) | 1,222 s (-7 %) | 2,090 s | yes |
| 30 m | K 40 at 30 m, xi 4,972 | as the map | 0.02 m | 94 s (-6 %) | 929 s (-19 %) | 1,275 s (+12 %) | 1,508 s | yes | 945 s (-28 %) | 922 s (-30 %) | 1,809 s | yes |
| 60 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 82 s (-18 %) | 911 s (-20 %) | 1,280 s (+12 %) | 1,802 s | yes | 1,031 s (-22 %) | 1,059 s (-20 %) | 1,856 s | yes |
| 30 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 94 s (-6 %) | 1,027 s (-10 %) | 1,385 s (+22 %) | 1,763 s | yes | 1,039 s (-21 %) | 1,024 s (-22 %) | 1,884 s | yes |
| 20 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 163 s (+63 %) | 970 s (-15 %) | 1,527 s (+34 %) | 1,654 s | yes | 960 s (-27 %) | 963 s (-27 %) | 1,730 s | yes |
| 60 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 84 s (-16 %) | 1,102 s (-3 %) | 1,360 s (+19 %) | 1,998 s | yes | 1,226 s (-7 %) | 1,237 s (-6 %) | 2,103 s | yes |
| 30 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 93 s (-7 %) | 1,172 s (+3 %) | 1,404 s (+23 %) | 1,985 s | no | 1,218 s (-8 %) | 1,222 s (-7 %) | 2,101 s | yes |
| 20 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 156 s (+56 %) | 1,102 s (-3 %) | 1,340 s (+18 %) | 1,958 s | yes | 1,151 s (-13 %) | 1,154 s (-13 %) | 1,975 s | yes |
| 30 m | K 30 at 3 m, xi 1,298 | as the map | 0.02 m | 94 s (-6 %) | 1,276 s (+12 %) | 1,459 s (+28 %) | 2,218 s | no | 1,370 s (+4 %) | 1,379 s (+5 %) | 2,264 s | no |
| 60 m | K 30 at 10 m, xi 1,939 | turned 30° | 0.02 m | 84 s (-16 %) | 997 s (-13 %) | 1,072 s (-6 %) | 1,992 s | yes | 1,194 s (-10 %) | 1,206 s (-9 %) | 1,891 s | yes |
| 30 m | K 30 at 10 m, xi 1,939 | turned 30° | 0.02 m | 73 s (-27 %) | 1,105 s (-3 %) | 1,290 s (+13 %) | 2,042 s | yes | 1,236 s (-6 %) | 1,223 s (-7 %) | 2,074 s | yes |
<!-- /table -->

The same as times after the break, which do not depend on A:

<!-- table:speed -->
| Cells | Friction | Grid | At B by 0.1 m (measured 1,240 s) | At B by 0.5 m | At C by 0.1 m (measured 1,420 s) | At C by 0.5 m | B to C by 0.1 m (measured 180 s) |
|---|---|---|---|---|---|---|---|
| 30 m | K 30 at 10 m | as the map | 1,266 s (+2 %) | 1,511 s (+22 %) | 1,312 s (-8 %) | 1,328 s (-6 %) | 46 s |
| 30 m | K 40 at 30 m | as the map | 1,023 s (-18 %) | 1,407 s (+13 %) | 1,039 s (-27 %) | 1,054 s (-26 %) | 16 s |
| 60 m | K 40 at 10 m | as the map | 993 s (-20 %) | 1,368 s (+10 %) | 1,114 s (-22 %) | 1,147 s (-19 %) | 120 s |
| 30 m | K 40 at 10 m | as the map | 1,120 s (-10 %) | 1,510 s (+22 %) | 1,133 s (-20 %) | 1,148 s (-19 %) | 12 s |
| 20 m | K 40 at 10 m | as the map | 1,134 s (-9 %) | 1,697 s (+37 %) | 1,124 s (-21 %) | 1,134 s (-20 %) | -10 s |
| 60 m | K 30 at 10 m | as the map | 1,186 s (-4 %) | 1,449 s (+17 %) | 1,310 s (-8 %) | 1,326 s (-7 %) | 124 s |
| 30 m | K 30 at 10 m | as the map | 1,265 s (+2 %) | 1,511 s (+22 %) | 1,312 s (-8 %) | 1,328 s (-6 %) | 47 s |
| 20 m | K 30 at 10 m | as the map | 1,258 s (+1 %) | 1,506 s (+21 %) | 1,307 s (-8 %) | 1,319 s (-7 %) | 49 s |
| 30 m | K 30 at 3 m | as the map | 1,370 s (+10 %) | 1,558 s (+26 %) | 1,463 s (+3 %) | 1,479 s (+4 %) | 94 s |
| 60 m | K 30 at 10 m | turned 30° | 1,080 s (-13 %) | 1,161 s (-6 %) | 1,277 s (-10 %) | 1,295 s (-9 %) | 197 s |
| 30 m | K 30 at 10 m | turned 30° | 1,178 s (-5 %) | 1,392 s (+12 %) | 1,309 s (-8 %) | 1,325 s (-7 %) | 130 s |
<!-- /table -->

- **The plan judged intervals from A, and A turned out to be a poor clock.** It stands at the
  valley side. The model reaches it at 82 to 94 s on 60 and 30 m cells and at 156 to 163 s on 20 m
  cells, where the cells around it are reached between 94 and 160 s. So the intervals of the 20 m
  runs are short for a reason that has nothing to do with B or C. The second table gives the times
  after the break, from the same sources (100, 1,240 and 1,420 s), and is the safer one to read.
- **At C, in the flood plain, the model is early, and the cell size does not matter:** 8 % early
  with K 30 at 60, 30 and 20 m alike, 20 to 22 % early with K 40, and 27 % early to 3 % late over
  the bracket of friction. The threshold moves it by 1 or 2 points.
- **At B, at the edge of the flood, what counts as arrival decides the answer.** The model's water
  there is 0.5 to 2.7 m deep at most, and on the map's grid it takes three to nine minutes to rise
  from 0.1 to 0.5 m.
  By the first 0.1 m the model is 20 % early to 10 % late; by the first 0.5 m it is 10 to 37 % late
  in every run on the map's grid, and 6 % early to 12 % late on the turned grid. The cells around
  B are reached between 1,149 and 1,536 s in one run at 30 m. A transformer fails at some depth
  that nobody wrote down.
- **Friction.** From K 30 to K 40, at the depth I chose, the arrival at C moves by 12 to 14 points
  at every cell size. Over the whole bracket it moves by 30.
- **Cells.** From 60 to 30 m the arrival at B (0.1 m) is 7 % later with K 30 and 13 % later with K 40; from 30 to 20 m it moves by about 1 %. The arrival at C is the same within 1 % at all three sizes. So for these two points 30 m cells are fine enough, and 60 m cells are for C. For A they are not: see above.
- **The direction of the grid.** With the cells turned by 30 degrees the water is at B 9 % sooner
  at 60 m and 7 % sooner at 30 m; at C 3 % and less than 1 %.
- **The time from B to C** was 180 s in 1959. In the runs at 30 and 20 m on the map's grid it is
  94 s at most, and in one run C is reached before B.
- **The depth that counts as dry** does nothing here: 2 mm instead of 20 mm moved the interval by
  1 s in 1,172 (a run that the plan did not have).
- **The plan's rule of agreement says almost nothing, and I should have seen that before the
  runs.** A run "agrees" if the measured interval lies between the model's interval of arrivals
  less 20 s and its interval to the highest level plus 20 s. The highest level comes many minutes
  after the first water, so a run that is 28 % early agrees and one that is 3 % late does not. The
  columns are kept because the plan promised them. Read the per cent.
- **The arrival at A, 0.9 km below the dam,** is 6 to 27 % early at 60 and 30 m cells and 56 to
  63 % late at 20 m. The measured 100 s is given to 10 or 20 s.

### 3.2 The nine gauges

<!-- table:gauges -->
| Cells | Friction | Grid | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 | Within 20 % or 1 m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **measured** | | | **40.3** | **14.6** | **24** | **12.8** | **11.8** | **8.3** | **10.1** | **6.8** | **5.4** | |
| 30 m | K 30 at 10 m | as the map | 37.1 | *22.7* | 21.8 | *18.9* | 13.8 | 8.5 | *6.2* | *10.6* | 4.4 | 5 of 9 |
| 30 m | K 40 at 30 m | as the map | 37.1 | *21.4* | 21.6 | *19.1* | 13.8 | 7.2 | *5.5* | *10.6* | *4.3* | 4 of 9 |
| 60 m | K 40 at 10 m | as the map | *30.4* | *21.9* | *18.6* | 14.7 | 13.8 | *6.3* | *5.2* | *8.7* | *4.2* | 2 of 9 |
| 30 m | K 40 at 10 m | as the map | 37.1 | *21.9* | 21.7 | *19.1* | 13.8 | 8.3 | *5.6* | *10.6* | *4.1* | 4 of 9 |
| 20 m | K 40 at 10 m | as the map | 38.0 | *21.0* | 22.6 | *20.0* | *16.4* | 7.9 | *5.8* | *13.3* | 4.4 | 4 of 9 |
| 60 m | K 30 at 10 m | as the map | *30.5* | *22.2* | *18.9* | 14.8 | 13.8 | *6.6* | *5.9* | *8.8* | 4.5 | 3 of 9 |
| 30 m | K 30 at 10 m | as the map | 37.1 | *22.7* | 21.7 | *18.9* | 13.8 | 8.5 | *6.2* | *10.6* | 4.4 | 5 of 9 |
| 20 m | K 30 at 10 m | as the map | 38.0 | *22.5* | 22.5 | *19.9* | *16.2* | 8.0 | *6.4* | *13.4* | 4.7 | 4 of 9 |
| 30 m | K 30 at 3 m | as the map | 37.0 | *23.3* | 22.1 | *18.9* | 13.9 | 9.0 | *7.4* | *10.6* | 4.7 | 5 of 9 |
| 60 m | K 30 at 10 m | turned 30° | *26.4* | *21.7* | 22.2 | 15.3 | 13.8 | 7.3 | *5.3* | *10.0* | *4.1* | 4 of 9 |
| 30 m | K 30 at 10 m | turned 30° | 37.4 | *23.3* | 22.1 | *19.0* | *15.7* | 8.2 | *5.6* | *13.2* | 4.7 | 4 of 9 |
<!-- /table -->

Values in italics are outside "20 % or 1 m", the plan's bound; the last column counts the others:
two to five of nine.

**The plan's bound was too tight for what the source itself says, and the plan was wrong to write
that no error is given.** TELEMAC's text says that at 1:400 an error of 1 cm in the scale model is
4 m, and that for all of its own schemes "the numerical results are far from observations"; it
quotes Hervouet (2007), who names the scale model, the equations, a dam that did not break at once
and the debris as possible reasons. So a miss here does not single out this solver.

**Depths were compared, and levels are the fairer comparison.** The published depths are measured
levels less TELEMAC's own ground. My cells have another ground under each gauge. As levels (not in
the plan):

<!-- table:gauge_levels -->
| Cells | Friction | Grid | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **measured level: published depth and the mesh's ground** | | | **84.3** | **48.8** | **54.1** | **41.8** | **33.4** | **26.4** | **21.7** | **9.9** | **13.5** |
| 30 m | K 30 at 10 m | as the map | -1.9 | +8.3 | -2.2 | +6.2 | +3.2 | -1.0 | -3.7 | +6.8 | -0.9 |
| 30 m | K 40 at 30 m | as the map | -1.8 | +7.0 | -2.3 | +6.3 | +3.1 | -2.3 | -4.4 | +6.8 | -1.0 |
| 60 m | K 40 at 10 m | as the map | -7.1 | +7.6 | -4.3 | +3.6 | +2.2 | -1.7 | -4.2 | +6.6 | -1.5 |
| 30 m | K 40 at 10 m | as the map | -1.8 | +7.5 | -2.3 | +6.3 | +3.1 | -1.2 | -4.3 | +6.8 | -1.2 |
| 20 m | K 40 at 10 m | as the map | -2.0 | +6.3 | -1.6 | +6.8 | +3.8 | -0.8 | -3.9 | +7.2 | -1.1 |
| 60 m | K 30 at 10 m | as the map | -7.1 | +7.9 | -4.0 | +3.8 | +2.2 | -1.5 | -3.5 | +6.7 | -1.2 |
| 30 m | K 30 at 10 m | as the map | -1.9 | +8.3 | -2.2 | +6.2 | +3.2 | -1.0 | -3.7 | +6.8 | -0.9 |
| 20 m | K 30 at 10 m | as the map | -2.0 | +7.8 | -1.6 | +6.7 | +3.7 | -0.7 | -3.3 | +7.4 | -0.8 |
| 30 m | K 30 at 3 m | as the map | -1.9 | +8.9 | -1.9 | +6.2 | +3.2 | -0.6 | -2.5 | +6.9 | -0.6 |
| 60 m | K 30 at 10 m | turned 30° | -4.7 | +8.6 | -0.1 | +4.1 | +2.5 | -1.5 | -4.0 | +6.1 | -1.2 |
| 30 m | K 30 at 10 m | turned 30° | -0.6 | +8.8 | -1.3 | +6.1 | +3.1 | -1.0 | -4.2 | +7.1 | -0.8 |
<!-- /table -->

S7 and S13 are 6 to 9 m too high in every run and S9 4 to 7 m, and the friction moves the levels
by a metre or so. **S13 is suspect as data:** published depth and the mesh's ground give a level of 9.9 m
there, 3.6 m below the gauge downstream of it, which cannot be. The mesh is rough at that point,
so the published depth was probably not taken from the height that I read. At 60 m the gauge
nearest the dam, S6, is 5 to 7 m too low, and that goes away on finer cells: the gorge is narrower
than two cells of 60 m.

### 3.3 The ground under the points

<!-- table:ground -->
| Cells | Grid | A | B | C | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mesh | | 38.5 | 12.8 | 7.2 | 44.0 | 34.2 | 30.1 | 28.9 | 21.6 | 18.1 | 11.6 | 3.1 | 8.1 |
| 30 m | as the map | 37.1 | 13.0 | 7.1 | 45.4 | 34.3 | 30.1 | 29.0 | 22.8 | 16.9 | 11.8 | 6.1 | 8.2 |
| 60 m | as the map | 38.4 | 13.2 | 7.2 | 46.7 | 34.5 | 31.2 | 30.7 | 21.8 | 18.4 | 12.3 | 7.7 | 7.8 |
| 20 m | as the map | 38.7 | 12.6 | 7.1 | 44.3 | 34.1 | 29.9 | 28.5 | 20.9 | 17.7 | 12.0 | 3.8 | 8.0 |
| 60 m | turned 30° | 39.4 | 12.1 | 7.8 | 53.3 | 35.7 | 31.8 | 30.5 | 22.1 | 17.6 | 12.4 | 6.0 | 8.2 |
| 30 m | turned 30° | 38.1 | 12.4 | 7.0 | 46.3 | 34.3 | 30.6 | 28.9 | 20.8 | 17.2 | 11.9 | 3.8 | 8.0 |
<!-- /table -->

A cell's height is the mean of the mesh over it. At S13 the cell is up to 4.6 m higher than the
mesh at the gauge, at S6 up to 9 m on the turned grid at 60 m.

**Not compared:** the marks of the flood that the police surveyed, and the arrival times at the
scale model's gauges, 26 points in all. I found their figures in no source that I could read.
The ranges of arrival and depth over the 3 by 3 cells around each point, which the plan asked for,
are in every record and are quoted above for B only.

## 4. Laboratory: a dam break on a dry, level bed

Water 0.30 m deep behind a gate, 1.52 m of reservoir, and a dry bed beyond it. The authors read
the levels at 20 places and 15 times from video, and the speed of the front over four stretches of
1 m. I do not know what the flume is made of or how long it is; my strip is 6.0 m, which is design.
The solver's friction has no value for this bed, so three were set before the run: almost none,
4,000 and 1,000. Nothing was fitted and nothing is judged on friction.

<!-- table:front -->
| Run | Cells | Dry depth | 0 to 1 m | 1 to 2 m | 2 to 3 m | 3 to 4 m | Within 10 % |
|---|---|---|---|---|---|---|---|
| **measured** | | | **2.36** | **2.48** | **2.28** | **2.17** | |
| Ritter, no friction, no cells | | | 3.43 | same | same | same | 0 of 4 |
| no friction to speak of (xi 1,000,000) | 4 cm | 1 mm | 2.22 | 2.45 | 2.50 | *2.49* | 3 of 4 |
| no friction to speak of (xi 1,000,000) | 2 cm | 1 mm | 2.33 | 2.49 | *2.51* | *2.47* | 2 of 4 |
| no friction to speak of (xi 1,000,000) | 1 cm | 1 mm | 2.41 | 2.49 | 2.50 | *2.50* | 3 of 4 |
| xi 4,000 | 4 cm | 1 mm | 2.17 | 2.29 | 2.19 | 2.09 | 4 of 4 |
| xi 4,000 | 2 cm | 1 mm | 2.28 | 2.31 | 2.18 | 2.10 | 4 of 4 |
| xi 4,000 | 1 cm | 1 mm | 2.35 | 2.30 | 2.19 | 2.09 | 4 of 4 |
| xi 1,000 | 4 cm | 1 mm | *2.06* | *1.96* | *1.76* | *1.62* | 0 of 4 |
| xi 1,000 | 2 cm | 1 mm | 2.13 | *1.94* | *1.74* | *1.61* | 1 of 4 |
| xi 1,000 | 1 cm | 1 mm | 2.18 | *1.93* | *1.74* | *1.61* | 1 of 4 |
| no friction, everything 100 times larger, speed divided by 10 | 2 cm | 1 mm | 2.33 | 2.49 | *2.51* | *2.47* | 2 of 4 |
| xi 1,000, everything 100 times larger, speed divided by 10 | 2 cm | 1 mm | 2.13 | *1.94* | *1.74* | *1.61* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 2 cm | 0.1 mm | 2.40 | *2.78* | *2.84* | *2.86* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 2 cm | 0.01 mm | 2.43 | *2.81* | *2.95* | *2.99* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 1 cm | 0.1 mm | 2.58 | *2.85* | *2.87* | *2.86* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 1 cm | 0.01 mm | *2.60* | *2.97* | *3.03* | *3.06* | 0 of 4 |
<!-- /table -->

- **With the settings of the plan** the frictionless front is 6 % slow to 15 % fast and two or
  three of the four stretches are within 10 %; it does not slow down along the flume as the real
  one does. With `xi` 4,000 all four are within 8 %. With `xi` 1,000 it is 7 to 26 % slow. The
  exact front of the equations without friction (Ritter) is 3.43 m/s, 38 to 58 % faster than the
  measured one.
- **That the frictionless run is not 3.43 m/s is the work of one setting.** The solver treats
  water thinner than `dry_depth_m` as not there. I had set 1 mm. With 0.1 mm the front runs at
  2.8 to 2.9 m/s and with 0.01 mm at 3.0 to 3.1 m/s, 20 % faster, and it goes on rising towards the
  exact value. These runs were not in the plan. So the nearness of the first rows is partly an
  accident: a numerical cut stands in for the friction at the tip that the real water has.
- **Size does not matter:** everything 100 times larger gives the same numbers, as it should.
  The cut scales with it, so at 30 m of water a dry depth of 0.1 m slows a frictionless front as
  much as 1 mm does here.
- In the other two cases, where friction is strong, the same setting moved nothing (sections 3.1
  and 5.3). It matters where a thin front runs over a dry bed with little friction.
- Fronts read at 1 mm and 5 mm instead of 2 mm are in the record and differ little.

<!-- table:levels -->
| Run | Cells | Within 5 mm or 10 %, all times | The same up to 2 s | Up to 2 s, only where the measured level has left its first value | Root mean square difference | Largest difference |
|---|---|---|---|---|---|---|
| no friction to speak of | 4 cm | 239 of 300 | 176 of 220 | 101 of 140 | 1.9 cm | 18.0 cm |
| no friction to speak of | 2 cm | 223 of 300 | 176 of 220 | 101 of 140 | 1.9 cm | 14.5 cm |
| no friction to speak of | 1 cm | 218 of 300 | 175 of 220 | 100 of 140 | 2.0 cm | 14.6 cm |
| xi 4,000 | 4 cm | 253 of 300 | 173 of 220 | 98 of 140 | 1.9 cm | 18.0 cm |
| xi 4,000 | 2 cm | 252 of 300 | 172 of 220 | 97 of 140 | 1.9 cm | 14.5 cm |
| xi 4,000 | 1 cm | 250 of 300 | 170 of 220 | 95 of 140 | 2.0 cm | 14.6 cm |
| xi 1,000 | 4 cm | 228 of 300 | 166 of 220 | 91 of 140 | 1.9 cm | 18.0 cm |
| xi 1,000 | 2 cm | 233 of 300 | 166 of 220 | 91 of 140 | 1.9 cm | 14.5 cm |
| xi 1,000 | 1 cm | 229 of 300 | 161 of 220 | 86 of 140 | 2.0 cm | 14.6 cm |
<!-- /table -->

**The count over all 300 levels flatters the model.** Many of them are a dry place that is dry in
both, or a reservoir that is still full in both, and after 2 s the measured levels depend on the
far end of the flume, which I do not know. Of the 140 values up to 2 s where the measured level
has left its first value, 86 to 101 are within 5 mm or 10 %: 61 to 72 %. The largest difference,
15 to 18 cm, is at the gate in the first 0.2 s: the real gate takes time to lift and the model's
is gone at once.

## 5. USGS flume: debris flows of 8 and 10 m³

A concrete channel 2 m wide and 95 m long at 31 degrees, which flattens over its last metres to a
pad at 3 degrees. Wet sand and gravel stand behind a gate and are let go. Lasers measure the
thickness at 2.5, 31.7, 65.4, 80.0 and 89.8 m from the gate: three on the steep part, one where it
flattens, one on the pad. Four flows were of 8 m³ (14, 15, 16 and 21 June; the last two with large
rocks added) and two of 10 m³ (22 and 23 June).

### 5.1 What was measured, and two ways to read an arrival from it

<!-- table:flume_measured -->
| Day | Volume | Gate open after | Arrival at 2.5 m | Arrival at 31.7 m | Arrival at 65.4 m | Arrival at 80 m | Arrival at 89.8 m | Highest at 2.5 m | Highest at 31.7 m | Highest at 65.4 m | Highest at 80 m | Highest at 89.8 m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2016-06-14 | 8 m³ | 0.80 s | none | 3.72 s | 7.15 s | 9.87 s | 18.83 s | none | 26 cm | 20 cm | 22 cm | 3 cm |
| 2016-06-15 | 8 m³ | 0.78 s | 0.84 s | 3.83 s | 7.27 s | 19.52 s | none | 42 cm | 25 cm | 18 cm | 21 cm | 0 cm |
| 2016-06-16 | 8 m³ | 0.78 s | 0.84 s | 3.83 s | 7.27 s | 9.20 s | none | 40 cm | 28 cm | 32 cm | 32 cm | 0 cm |
| 2016-06-21 | 8 m³ | 0.79 s | 0.86 s | 3.96 s | 7.61 s | 12.09 s | none | 67 cm | 22 cm | 25 cm | 30 cm | 0 cm |
| 2016-06-22 | 10 m³ | 0.77 s | 0.82 s | 3.69 s | 6.54 s | 8.61 s | 12.60 s | 80 cm | 22 cm | 22 cm | 23 cm | 15 cm |
| 2016-06-23 | 10 m³ | 0.80 s | 0.88 s | 3.81 s | 6.80 s | 9.41 s | 13.74 s | 54 cm | 22 cm | 25 cm | 26 cm | 70 cm |
| error allowed, 8 m³ | | | ± 0.41 s | ± 0.52 s | ± 0.63 s | ± 5.56 s | ± 0.40 s | | | | | |
| error allowed, 10 m³ | | | ± 0.43 s | ± 0.46 s | ± 0.53 s | ± 0.80 s | ± 0.97 s | | | | | |
<!-- /table -->

<!-- table:flume_measured_plan_rule -->
| Day | 2.5 m | 31.7 m | 65.4 m | 80 m | 89.8 m |
|---|---|---|---|---|---|
| 2016-06-14 | none | 3.76 | 7.86 | 16.59 | none |
| 2016-06-15 | 0.84 | 3.88 | 12.65 | 19.57 | none |
| 2016-06-16 | 0.84 | 3.92 | 8.48 | 15.04 | none |
| 2016-06-21 | 0.86 | 3.99 | 8.74 | 19.91 | none |
| 2016-06-22 | 0.82 | 3.69 | 6.81 | 10.55 | none |
| 2016-06-23 | 0.88 | 3.88 | 7.89 | 10.68 | 13.82 |
| error allowed, 8 m³ | ± 0.41 s | ± 0.52 s | ± 2.80 s | ± 2.84 s | none |
| error allowed, 10 m³ | ± 0.43 s | ± 0.50 s | ± 0.94 s | ± 0.47 s | ± 0.40 s |
<!-- /table -->

The first table reads an arrival as the first reading above 2 cm; the second as the plan said,
the first time the thickness stays above 2 cm for 0.05 s. The zero of each laser is the median
of its readings before the gate opens.

- **I changed from the plan's rule to the first reading after I saw the measured series, and that
  was not the improvement I took it for.** I made the change before the first run of the flume;
  the commits cannot show that, because the first record was written over by later runs. At
  31.7 m the two rules agree to 0.1 s. Further down they differ by up to ten seconds. The first
  reading is often a single sample: grains or spray ahead of the flow. At 80 m on five of the six
  days only 2 to 12 % of the half second after it is above 2 cm (the second agent counted this).
  The plan's rule finds the body of the flow there, at 15 to 20 s for 8 m³ and 10.6 to 10.7 s for
  10 m³. At 65.4 m neither is clearly right: the first reading gives 7.2 to 7.6 s for the four
  like flows, the plan's rule 7.9 to 12.7 s. **So both are carried through everything below, and
  where they differ the measurement does not give one arrival time.**
- **Only one flow clearly reached the station on the pad:** 23 June, at 13.7 to 13.8 s by either
  rule. On 14 June one sample of 3 cm stands at 18.8 s, and that day's deposit ends 3 m short of
  the station. On 22 June there are 17 samples above 2 cm in 42 s; the map of that day shows the
  flow turned to one side on the pad, and where the laser stands across the pad is not in the
  metadata. The three other flows of 8 m³ gave nothing.
- **The maps of the deposits,** which the data release has as pictures, show the channel walls
  ending near 82.5 m, the deposits of 8 m³ ending 2 to 4.5 m beyond that and those of 10 m³
  about 13 m beyond (read from the maps by eye, to about half a metre; the maps are in the ledger
  and not in the repository). They also show a pad about 25 m long and 6 to 8 m wide that narrows
  and has no side walls; my pad is 10 m wide and closed at the sides.
- The highest thickness is the largest mean over 0.01 s, so one splash sets it: 67 and 80 cm at
  2.5 m, and 70 cm on the pad on 23 June, are of that kind.

### 5.2 Friction: fitted, and what the fit is worth

Nobody measured `mu` and `xi` for this material. They were fitted to two numbers, the arrivals at
31.7 and 65.4 m on 14 June, once for each way of reading the ground:

- **map reading**, as serac reads elevation data: distance is horizontal and depth is upright;
- **slope reading**: distance is along the bed, which is what the solver's equations take a plane
  to be.

<!-- table:flume_fit -->
| Reading | mu | xi | Left over at 31.7 and 65.4 m | Runs of the search |
|---|---|---|---|---|
| map | 0.2566 | 1,277 | +0.000 s, +0.000 s | 37 |
| slope | 0.0052 | 806 | +0.017 s, -0.001 s | 35 |
<!-- /table -->

**The two arrivals fix the pair only weakly.** In a further set of runs that the plan did not
have, `mu` was held at eight values and `xi` alone was fitted to the arrival at 65.4 m:

<!-- table:tradeoff -->
| Reading | mu | xi | Arrival at 31.7 m (measured 3.72 s) | at 65.4 m (fitted, 7.15 s) | at 80 m | at 89.8 m, 8 m³ | at 89.8 m, 10 m³ | Deposit reaches, 8 m³ | 10 m³ | Left by the outlet, 8 m³ | 10 m³ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| map | 0.01 | 506 | 3.55 s | 7.16 s | 8.94 s | 10.82 s | 9.95 s | 109.6 m | 109.6 m | 4.2 m³ | 6.1 m³ |
| map | 0.05 | 565 | 3.58 s | 7.15 s | 8.89 s | 10.76 s | 9.91 s | 109.6 m | 109.6 m | 0.1 m³ | 0.9 m³ |
| map | 0.1 | 659 | 3.61 s | 7.16 s | 8.85 s | 10.67 s | 9.86 s | 97.3 m | 99.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.15 | 786 | 3.64 s | 7.16 s | 8.79 s | 10.56 s | 9.78 s | 95.3 m | 97.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.2 | 964 | 3.68 s | 7.16 s | 8.74 s | 10.44 s | 9.70 s | 94.3 m | 96.1 m | 0.0 m³ | 0.0 m³ |
| map | 0.25 | 1,229 | 3.72 s | 7.15 s | 8.69 s | 10.29 s | 9.62 s | 93.8 m | 95.6 m | 0.0 m³ | 0.0 m³ |
| map | 0.3 | 1,653 | 3.76 s | 7.16 s | 8.64 s | 10.14 s | 9.54 s | 93.6 m | 95.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.35 | 2,432 | 3.79 s | 7.15 s | 8.58 s | 9.97 s | 9.44 s | 93.8 m | 95.6 m | 0.0 m³ | 0.0 m³ |
| slope | 0.01 | 816 | 3.75 s | 7.16 s | 8.82 s | 10.31 s | 9.55 s | 109.6 m | 109.6 m | 5.2 m³ | 7.2 m³ |
| slope | 0.05 | 939 | 3.78 s | 7.16 s | 8.76 s | 10.18 s | 9.47 s | 109.6 m | 109.6 m | 1.6 m³ | 3.2 m³ |
| slope | 0.1 | 1,146 | 3.83 s | 7.15 s | 8.69 s | 10.02 s | 9.39 s | 102.4 m | 105.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.15 | 1,449 | 3.87 s | 7.16 s | 8.62 s | 9.86 s | 9.30 s | 100.9 m | 103.9 m | 0.0 m³ | 0.0 m³ |
| slope | 0.2 | 1,880 | 3.91 s | 7.16 s | 8.56 s | 9.72 s | 9.22 s | 100.4 m | 103.1 m | 0.0 m³ | 0.0 m³ |
| slope | 0.25 | 2,600 | 3.96 s | 7.15 s | 8.49 s | 9.56 s | 9.13 s | 100.9 m | 103.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.3 | 3,919 | 4.02 s | 7.16 s | 8.44 s | 9.42 s | 9.05 s | 101.9 m | 104.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.35 | 7,137 | 4.08 s | 7.15 s | 8.37 s | 9.27 s | 8.95 s | 103.6 m | 105.9 m | 0.0 m³ | 0.0 m³ |
<!-- /table -->

The arrival at 31.7 m then runs from 3.55 to 4.08 s against 3.72 s measured. Within the 0.05 s
that the plan asked of a fit, four of the sixteen pairs pass: `mu` 0.20 to 0.30 in the map reading
and 0.01 in the slope reading. Within the error of the measurement, 0.5 s, which is mostly the
time that the real gate takes to open, all sixteen pass. What happens on the pad, where nothing
was fitted, runs from "stops 9 m beyond the end of the channel" to "more than half leaves by the
far end of the pad". So **with friction fitted to arrivals, the deposit is close to a free
choice.** In the slope reading the search ended at the smallest `mu` that I let it try, 0.005,
which is an edge and not a fit.

### 5.3 Arrivals, judged

The two fitted numbers are marked. The 22 judged arrivals are the stations at 31.7, 65.4, 80.0 and
89.8 m on the five other days, and the last two on 14 June. The station at 2.5 m is given and not
judged: the real gate takes 0.8 s to open. The error allowed is half of that plus half the spread
among the flows of one volume. By the first reading:

<!-- table:flume_counts -->
| Friction | Reading | Cells | 31.7 m | 65.4 m | 80 m | 89.8 m | All |
|---|---|---|---|---|---|---|---|
| of the map reading | map | 0.5 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the map reading | map | 0.25 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the map reading | map | 0.125 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.5 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.25 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.125 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | map | 0.25 m | 0 of 5 | 0 of 5 | 3 of 6 | 0 of 6 | 3 of 22 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 3 of 3 | 3 of 3 | 3 of 4 | 0 of 4 | 9 of 14 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 3 of 3 | 3 of 3 | 3 of 4 | 0 of 4 | 9 of 14 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| no model: the measured times of 14 June as the prediction | none | none | 5 of 5 | 4 of 5 | 3 of 5 | 0 of 5 | 12 of 20 |
<!-- /table -->

By the rule of the plan, with its own fit (the search ends at the edge in both readings, `mu`
0.006 and 0.005, and leaves 0.18 s in the slope reading):

<!-- table:flume_fit_plan_rule -->
| Reading | mu | xi | Left over at 31.7 and 65.4 m | Runs of the search |
|---|---|---|---|---|
| map | 0.006 | 383 | +0.004 s, -0.014 s | 23 |
| slope | 0.005 | 610 | +0.178 s, -0.055 s | 24 |
<!-- /table -->

<!-- table:flume_counts_plan_rule -->
| Friction | Reading | Cells | 31.7 m | 65.4 m | 80 m | 89.8 m | All |
|---|---|---|---|---|---|---|---|
| of the map reading | map | 0.5 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the map reading | map | 0.25 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the map reading | map | 0.125 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the slope reading | slope | 0.5 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the slope reading | slope | 0.25 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the slope reading | slope | 0.125 m | 5 of 5 | 4 of 5 | 0 of 6 | 0 of 6 | 9 of 22 |
| of the slope reading | map | 0.25 m | 3 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 6 of 22 |
| no model: the measured times of 14 June as the prediction | none | none | 5 of 5 | 3 of 5 | 1 of 5 | 4 of 5 | 13 of 20 |
<!-- /table -->

- **14 of 22 by the first reading, 9 of 22 by the plan's rule, and neither number is worth much.**
  The last row of each table uses no model at all: the measured times of 14 June, taken as the
  prediction for the other five flows, score 12 of 20. Of the model's 14, four are at 80 m, three
  of them with an allowed error of 5.6 s, which the spread of the first readings there makes
  meaningless. Without them it is 11 of 18: ten on the steep part and one after it.
- **On the steep part the fit carries over, and that is the flume more than the solver.** All ten
  first readings at 31.7 and 65.4 m on the other days are within 0.5 s of the model; 14 June's own
  times give nine of ten. By the plan's rule the model has nine of ten.
- **More volume arrives earlier, and the model gives about half of it:** at 65.4 m the first
  readings of the 10 m³ flows were 9 % earlier than those of 8 m³; in the model 5 %.
- **At 80 m, where the channel flattens, the model is early against the body of the flow in all
  six:** it arrives at 8.7 s for 8 m³, where the plan's rule finds the flow at 15.0 to 19.9 s, and
  at 8.2 s for 10 m³, where it finds 10.6 and 10.7 s. Against the first readings it is 0.4 to
  10.8 s early.
- **On the pad nothing agrees.** For 8 m³ the model arrives at 10.2 s with 19 cm (map reading)
  where no real flow came. For 10 m³ it arrives at 9.6 s; the one flow that clearly reached the
  station came at 13.7 s, so the model is 30 % early. Against the few readings of 22 June, at
  12.6 s, it would be 24 % early, and those readings may not be the flow.
- **In the map reading the model's deposits of 8 m³ end 5 to 9 m beyond the real ones** and those
  of 10 m³ within about 2 m of them; its two deposits end 1.8 m apart, the real ones about 10 m.
  **In the slope reading the fitted friction stops nothing on the pad:** 5.4 of 8 m³ and 7.3 of
  10 m³ leave by its far end, 23 m and more beyond where the real flows stopped.
- Cells of 0.5, 0.25 and 0.125 m give the same arrivals to 0.13 s and the same count. A dry depth
  of 1 mm instead of 5 mm moves them by 0.02 s.
- The full table, every station on every day for every run, is in `MEASURED_FLOWS_TABLES.md`.

### 5.4 Thickness, and where the channel ends

<!-- table:flume_thickness -->
| Friction | Reading | Cells | Volume | 2.5 m | 31.7 m | 65.4 m | 80 m | 89.8 m | Deposit reaches | Left by the outlet |
|---|---|---|---|---|---|---|---|---|---|---|
| **measured, lowest to highest day** | | | 8 m³ | **40 to 67** | **22 to 28** | **18 to 32** | **21 to 32** | **0 to 3** | see the text | none |
| of the map reading | map | 0.5 m | 8 m³ | 39 | 20 | 17 | *17* | *19* | 93.7 m | 0.0 m³ |
| of the map reading | map | 0.25 m | 8 m³ | 36 | 19 | 17 | *17* | *19* | 93.8 m | 0.0 m³ |
| of the map reading | map | 0.125 m | 8 m³ | 35 | *18* | *16* | *17* | *19* | 93.8 m | 0.0 m³ |
| of the slope reading | slope | 0.5 m | 8 m³ | 49 | 30 | 21 | *17* | *12* | 109.2 m | 5.3 m³ |
| of the slope reading | slope | 0.25 m | 8 m³ | 45 | 29 | 21 | *18* | *14* | 109.6 m | 5.4 m³ |
| of the slope reading | slope | 0.125 m | 8 m³ | 42 | 27 | 21 | *18* | *14* | 109.8 m | 5.4 m³ |
| of the slope reading | map | 0.25 m | 8 m³ | 40 | 24 | 20 | *18* | *15* | 109.6 m | 5.8 m³ |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 36 | *18* | *16* | *16* | *19* | 93.8 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 45 | 28 | 21 | *17* | *14* | 109.6 m | 5.4 m³ |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 36 | 19 | 17 | 21 | *11* | 91.5 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 45 | 29 | 21 | *18* | *11* | 107.1 m | 5.5 m³ |
| **measured, lowest to highest day** | | | 10 m³ | **54 to 80** | **22 to 22** | **22 to 25** | **23 to 26** | **15 to 70** | see the text | none |
| of the map reading | map | 0.5 m | 10 m³ | *44* | 22 | 20 | 20 | 22 | 95.7 m | 0.0 m³ |
| of the map reading | map | 0.25 m | 10 m³ | *42* | 20 | 19 | 19 | 21 | 95.6 m | 0.0 m³ |
| of the map reading | map | 0.125 m | 10 m³ | *41* | 19 | 19 | 19 | 21 | 95.6 m | 0.0 m³ |
| of the slope reading | slope | 0.5 m | 10 m³ | 56 | *34* | 26 | 22 | 16 | 109.2 m | 7.3 m³ |
| of the slope reading | slope | 0.25 m | 10 m³ | 51 | *32* | 26 | 22 | 17 | 109.6 m | 7.3 m³ |
| of the slope reading | slope | 0.125 m | 10 m³ | 49 | *30* | 25 | 22 | 17 | 109.8 m | 7.4 m³ |
| of the slope reading | map | 0.25 m | 10 m³ | *46* | 26 | 23 | 22 | 19 | 109.6 m | 7.8 m³ |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | *42* | 20 | 19 | 21 | 17 | 93.5 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 51 | *32* | 26 | 22 | *14* | 107.1 m | 7.4 m³ |
<!-- /table -->

- At 31.7 and 65.4 m the map reading is thinner than the mean of the flows by 21 to 31 % for 8 m³
  and by 1 to 21 % for 10 m³. The slope reading is between 11 % thinner and 53 % thicker. The
  measured value is a peak and the model has no surges, so too thin is what one expects.
- **The ground is not sure either.** By Major (1997) the gate stands 10 m below the head of a
  flume of 95 m, so the channel ends 85 m from the gate; that is what the plan used. The maps of
  the deposits show the channel walls ending near 82.5 m on their own scale. With the end at
  82.5 m (runs that the plan did not have) the model's deposits end 2.1 to 2.5 m earlier, the
  arrival on the pad is 0.1 to 0.5 s later, and no judged arrival changes sides. The shape of the
  flattening is my design in both, and the pad is wider than the maps show and closed at the
  sides.

## 6. The predictions of the plan

| | Prediction | What came out | |
|---|---|---|---|
| P1 | Malpasset at 60 m: A to B late by 15 to 50 % | by 0.1 m: 3 % early (K 30), 20 % early (K 40). By 0.5 m: 19 and 12 % late | **wrong** by the rule it was made for |
| P2 | at 30 m late by 5 to 20 %; at 20 m within 10 %; K 30 later than K 40 by 8 to 15 % | 30 m: 3 % late and 10 % early. 20 m: 3 % early (K 30) and 15 % early (K 40). K 30 later than K 40 by 14 % at 30 m, 21 % at 60 m | **wrong** in the first part and for K 40 at 20 m |
| P3 | the two finest sizes differ by more than 5 % | the interval A to B is 6 % shorter at 20 m than at 30 m, and that comes from point A; the arrivals at B and C after the break differ by about 1 % | right by its letter, for a reason I did not foresee |
| P4 | S6 more than 20 % too low at 60 m; most of S12 to S14 within 20 % | S6 24 % too low; of S12 to S14 one of three (K 30) and none (K 40) | first half right, second **wrong** |
| P5 | turning the grid moves A to B by more than 10 % at 60 m | 9.5 % | **wrong**, narrowly |
| P6 | laboratory front 20 to 60 % too fast without friction; within 15 % with `xi` 1,000 | 6 % slow to 15 % fast with the planned dry depth, up to 41 % fast with a thinner one; `xi` 1,000 is up to 26 % slow | **wrong** in both halves |
| P7 | 100 times larger gives the same within 2 % | the same to three digits | right |
| P8 | the flume's two arrivals can be fitted with `mu` between 0.05 and 0.4 | map reading 0.26, and 0.20 to 0.30 fit within 0.05 s; slope reading at the edge, 0.005. By the plan's rule both at the edge | right for the map reading by the first reading; **wrong** otherwise |
| P9 | at least 15 of 22 judged arrivals agree; the pad is the worst | 14 of 22, four of them meaningless; 9 of 22 by the plan's rule; the pad is the worst, 0 of 6 | **wrong** |
| P10 | the model's highest thickness is 30 % or more too low at 31.7 and 65.4 m | map reading: 21 to 31 % too low for 8 m³, 1 to 21 % for 10 m³; slope reading: 11 % too low to 53 % too high | **wrong** for most runs |
| P11 | the map reading with the slope reading's friction is 8 to 15 % early at 65.4 m | 13.5 % | right |
| P12 | 10 m³ arrives less than 5 % earlier than 8 m³ in the model | 4.8 % in the map reading, 5.1 % in the slope reading; the real flows 9 % | right in one reading, **wrong** in the other |

I expected the solver to be late on coarse cells at Malpasset. By the threshold I had chosen it
was early. My predictions for Malpasset were not blind, and they were still wrong.

## 7. Cells, friction, ground and equations, told apart

| | Malpasset | Laboratory | Flume |
|---|---|---|---|
| **Cells** | 60, 30 and 20 m: the arrival at C is the same within 1 %; at B it is 7 to 13 % later at 30 m than at 60 m and then settles; at A it jumps from about 90 s to about 160 s at 20 m | 4 to 1 cm: up to 8 % in the first metre, under 2 % after | 0.5 to 0.125 m: 0.13 s |
| **Friction** | K 30 to K 40: 12 to 14 points at C. With my choice of depth in the bracket: 30 points. Not measured by anybody | three set values; 4,000 happens to fit, and is not a fit | fitted to two arrivals, which fix the pair only weakly (5.2) |
| **Ground** | grid turned by 30 degrees: 7 to 9 % at B, up to 3 % at C. Cells against mesh at the points: up to 5 m, 9 m on the turned grid | a level bed; its far end is not known to me | channel end uncertain by 2.5 m: 0.1 to 0.5 s on the pad. Pad wider than the maps show. Map against slope reading with the same friction: 13.5 % |
| **What counts as arrival** | 0.1 or 0.5 m of water: 7 to 46 points at B, 1 to 3 at C | 1, 2 or 5 mm: little | first reading or lasting reading: up to 10 s at 80 m |
| **Equations and settings** | what is left cannot be split from friction, because friction was not measured | the dry depth sets the speed of a frictionless front: 20 % | stopping where the slope flattens: no friction pair of the sixteen tried stops 8 m³ within 4.5 m of the channel and 10 m³ at 13 m; the nearest stops both at 9 to 11 m |

**No coarse run is excused by a fine one.** Each size is judged by its own row. Where the two
finest sizes differ by more than 5 % the plan says that cells and equations cannot be told apart,
and section 3.1 says where that is so.

## 8. What this says about a rock-ice avalanche over 100 km, and what it does not

**It says:**

1. On one real valley of 12 km, with 49 million m³ of water and **a friction taken from what other
   modellers use for that valley**, solver 0.7.0 brought the flood to a point in the flood plain
   8 to 22 % early, and the same at 60, 30 and 20 m cells. With friction from the ends of a
   plausible range it was 27 % early or 3 % late there. At a point at the edge of the flood it was
   anything from 20 % early to 37 % late, depending also on how much water counts as arrival and
   on the direction of the grid. Late is the dangerous side for a warning.
2. On the made-up beds of the earlier work the solver was late on coarse cells in narrow valleys.
   At the point in this valley where the threshold does not matter, it was early at every cell
   size tried. One valley does not overturn the earlier finding.
3. A time at the edge of a flood, where the water is a metre or two deep, is uncertain by three to
   nine minutes in a run of 40 minutes from the choice of threshold alone. A transect or a village
   at a valley side is such a place, and a forecast has to say which depth its arrival means.
4. With friction fitted to a debris flow on steep ground, the solver gave the arrivals of like
   flows on the same ground; so did the fitted flow's own times, so this shows no skill. **Where
   the ground flattens it was too early and ran too far,** and it did not tell a flow of 8 m³ from
   one of 10 m³ there. Where a flow stops is what makes a dam.
5. Arrival times fix the two friction numbers only weakly, and the deposit follows from which
   pair is taken. The Langtang ensemble draws both numbers from ranges, so this is not a fault of
   its design, but an arrival time cannot be used to narrow them much.
6. Where a front runs on a dry bed with little friction, its speed depends on `dry_depth_m`.

**It does not say:**

- anything about the Langtang corridor, on which nothing ran;
- that the solver is validated, for water or for anything else: three cases, two of them
  smaller than a house, with friction given or fitted;
- anything about 100 km. The longest path here is 12 km and the longest time 40 minutes. An error
  of 20 % over 7 km may grow, shrink or change sign over 100 km; nothing here measures that;
- anything about rock and ice: no melt, no entrainment, no change from avalanche to debris flow
  to flood, no dam that forms and breaks. Each of these is outside the three cases, and the
  solver has a single phase (gap 44);
- anything about steep, high ground with real elevation data. Malpasset is a gentle valley on a
  hand-made mesh. The flume is steep, and is a concrete plane;
- how wrong the solver is when nobody has told it the friction, which is the case of a forecast.

## 9. Where the work left its plan

1. **The flume's rule for a measured arrival was changed** after the measured series were seen
   (5.1). Both rules are carried through.
2. **Six kinds of run were not in the plan** and are marked so in their records and tables: a
   thinner dry depth in each case, the flume's channel ending at 82.5 m, the trade of `mu`
   against `xi`, and the flume fitted by the plan's rule after the change. The table of gauge
   levels and the stricter count of laboratory levels were added after the second agent's review.
3. The fit's search was held between `mu` 0.005 and 0.95 and `xi` 20 and 50,000. The plan said
   `0 < mu < 1`. The slope reading ended at that edge.
4. The plan counted the speed of the front from B to C at Malpasset. The model reaches C almost
   with B, so a speed along the straight line means nothing; the time is given instead.
5. The maps of the flume's deposits were fetched while the first run of the flume was computing,
   to see where the real flows stopped. The plan had named them as part of the data release and
   had no rule for them. They are read by eye and are not a judged point.
6. The first version of this page left out the arrivals by 0.5 m, which the plan had promised,
   and gave the 3 by 3 ranges for one point only. The first is mended; the second is not.
7. The plan's rule of agreement for the transformers and its bound for the gauges turned out to
   say little (3.1, 3.2). They are reported as planned and not replaced by another rule.
8. **`validate-runout` fails on one check because of this work, and I left it failing.** The suite
   bars the words "fitted" and "tuned" in every page of this folder, so that no calibration enters
   without a person reading it. This page and the plan use them, because friction was fitted in
   the flume case and the plan says which numbers may not be tuned. I did not reword the pages to
   get past the check, and I did not move them to another folder: a person has to decide. One
   line was added to the plan after the runs, which says that the stored ensemble is from solver
   v0.2.0; the suite asks every page for it. **The owner allowed the words later that day**, in
   this page, its plan and its tables only (Q25 of `docs/OWNER_DECISIONS.md`), and the suite says so
   in its output. That is a yes to the words and not a review of the pages.
9. **The run at 15 m cells at Malpasset was not made.** The plan allowed it "if cheap". A run at 20 m took 14 to 18 minutes on the shared machine, and the arrival at C was already the same at 60, 30 and 20 m.

## 10. What the second agent found

One fresh agent (model `opus`) was given the plan, the diff and the rules of this run, and was
asked to refute the first version of this page, which had Malpasset at 60 and 30 m cells only
and judged it by intervals from A alone. It
changed no file. It found 21 faults. I checked the ones that carry a conclusion against the
records and the sources (1, 2, 3, 4, 9, 10, 12, 14, 16, 17 and 18) and they held; the others I
took as it gave them. What was done about each:

| | What it found | What was done |
|---|---|---|
| 1 | The result at B depends on the 0.1 m threshold; the 0.5 m arrivals that the plan promised were left out, and by them every run on the map's grid is 12 to 28 % late | columns added; sections 1, 3.1, 7 and 8, gap 312, ADR-0052 and the model card rewritten |
| 2 | "19 % early to 12 % late" was not the range of the table (one run is 20 % early), and the interval to C, which is worse, stood in no summary | C leads every summary now |
| 3 | "Within about 10 % at 30 and 60 m cells" was false | section 8 item 1 rewritten |
| 4 | "Ten of the eleven runs" named runs that did not exist | counted anew from the table |
| 5 | The plan's rule of agreement for the transformers accepts almost any early run | said in 3.1 and in section 9 |
| 6 | The flume's deposit was told for the map reading only; in the slope reading most of the flow leaves the pad | sections 1 and 5.3, gap 313 |
| 7 | Most "first readings" at 80 and 89.8 m are single samples, not the flow; no flow of 8 m³ reached the pad station and only one of 10 m³ clearly did; the map of 22 June shows a flow that turned aside | 5.1 and 5.3 rewritten around both rules; "24 % early" no longer stands alone |
| 8 | Of "14 of 22", four are at a station where the allowed error is meaningless | said in 5.3; 11 of 18 given |
| 9 | The measured times of the fitted flow alone foretell the steep part nearly as well as the model | a row without any model was added to the tables; sections 1, 5.3 and 8 |
| 10 | "Sixteen pairs give the same arrival" was false: at 31.7 m they differ by 0.5 s, and by the plan's own 0.05 s only four fit | 5.2, P8, gap 313 and ADR-0052 reworded to "only weakly" |
| 11 | P4, P6, P10 and P12 were marked more kindly than the records allow | section 6 |
| 12 | Two ranges of thickness were wrong | 5.4 |
| 13 | Depths at the gauges were compared where levels are the same quantity; S13's published depth does not fit the mesh | a table of levels added; S13 marked as suspect |
| 14 | The source gives an error for the gauges (4 m for 1 cm) and says that its own results are far from the observations; the plan said that no error is given | 3.2 |
| 15 | "In every run" was false for S9, S12 and S13, and so was "3 to 5 m" at S13 | 3.2 and 3.3 |
| 16 | The laboratory front is not "right to about 10 %" without friction, and `xi` 1,000 was missing from the summary | sections 1 and 4 |
| 17 | The count of 300 levels is padded with values that cannot differ | a stricter count added: 61 to 72 % |
| 18 | Facts without a source or against the records: A is 0.9 km from the dam, not 1.5; the valley does not fall 100 m; "48 million m³ published" had no source; "glass and steel"; a flume "4.48 m long"; B "1 m deep at most" | each corrected or taken out |
| 19 | The pad's size could have been read from the maps | said in 5.1 and 5.4; the runs were not made again with another pad |
| 20 | Departures that section 9 did not admit, and "before any run of the flume" cannot be checked from the commits | section 9 and 5.1 |
| 21 | Four small numbers | corrected |

**Not done about them:** no run was made again with a pad of the maps' shape and without side
walls, and no third rule for an arrival (the second agent used a median over 0.2 s) was put
beside the two. The second agent said from memory that the level published for S13 is about 16 m;
that was not checked and is not used. **The corrected page was not given to a second agent
again.**

What it tried to break and could not: the places, times and depths of Malpasset against TELEMAC's
text; the conversion of Strickler's value to `xi`; the laboratory tables against the published
file; the flume's stations, time zero and thickness against its metadata; three runs made again;
the ledger rows and their hashes; the search for names, addresses and home paths. What it did not
check: the sources that are not on this machine, the 1,000 Hz tables, the tests.

**Before the merge another agent (Claude Opus 5.6) read the page and repeated part of it.** It read the arrivals out of the flume's tables with
its own program, ran every flume case again, Malpasset at 60 m with K 30, and three laboratory cases at 2 cm. All agreed but one reading: on 16 June
at 65.4 m the flow stays above 2 cm for exactly 0.05 s, and the program had lost that to rounding. By the plan's rule the arrival is 8.48 s and
not 11.82 s. That is mended, with a test, and by that rule the model now has 9 of 22 and not 8. It changes no conclusion. It also shows how little holds that rule:
one sample of a hundredth of a second moved an arrival by 3.3 s.

## 11. What is not verified

- No person has read the plan, the programs, the records or this page.
- The licence of Malpasset's mesh: none was found, so it is not in the repository. Whoever
  repeats the case fetches it from the address in the ledger, and the sha256 there tells whether
  it is the same file.
- That TELEMAC's text gives the 1959 and 1964 figures as their first sources do: I read the
  figures there and in Bürgler et al. (arXiv 2102.12862), not in the reports of 1959 and 1964.
- At what depth of water a transformer of 1959 went out.
- The flume's shape near its end, the pad's shape, where the lasers stand across the flume, and
  the shape of the material behind the gate.
- The volumes of the six flows come from the list of videos of a USGS report and from the titles
  of the deposit maps, not from a table of the data release.
- Whether the reduced thickness tables keep everything that matters: they are means of ten
  samples, the pore pressure and the stresses were left out, and the 1,000 Hz tables were not
  kept, so nobody has compared the two.
- The tests of the new programs ran on this machine in parts; the whole suite runs in CI.

## 12. How to repeat it

```
python scripts/measured_flows_fetch.py            # Malpasset's mesh, the published files, the maps
nice -n 19 python scripts/measured_flows_run.py laboratory
nice -n 19 python scripts/measured_flows_run.py flume
nice -n 19 python scripts/measured_flows_run.py flume plan
nice -n 19 python scripts/measured_flows_run.py flume tradeoff
nice -n 19 python scripts/measured_flows_run.py malpasset 60 30 primary bracket turned
nice -n 19 python scripts/measured_flows_run.py malpasset 30 thin
nice -n 19 python scripts/measured_flows_run.py malpasset 20 primary
python scripts/measured_flows_tables.py
```

The records are in `reports/runout/measured_flows/`, one file per run or case, each with the
solver's version. The tables of this page are written by the last command, and a test compares
them with the records. The laboratory and flume cases run from the repository alone.
All runs together took about an hour and a quarter of one processor.

## 13. Sources

As in section 10 of the plan, all read on 1 January 2027, and beside them the six maps of the
deposits of the data release of Iverson and Logan (2017), doi 10.5066/F7N58JKH.
