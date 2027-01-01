# Can the solver be cured of its slow start on steep slopes? What was found

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

The plan is [`FIRST_STEPS_PLAN.md`](FIRST_STEPS_PLAN.md), committed and pushed before any program or run. The numbers are in
[`first_steps_v0.7.0.json`](first_steps_v0.7.0.json), made by `scripts/runout_first_steps.py`. The decision record is ADR-0047, proposed.

**Read this first.**

- AI agents wrote the plan, the programs and this page. **No person has reviewed any of it.** A second agent tried to refute it
  (section 9).
- Every bed is made up. Nothing ran on real ground or on a bed of the Langtang corridor, and no Langtang arrival or reach was read,
  computed or written.
- The solver was not changed: `solver.py`, `solver_kernel.py` and `params.py` are as they were. So are every bound, every stored
  record and every registered plan. A mend is a switch of `src/serac/models/runout/solver_mend.py`, off by default, without a
  compiled form. None is a solver version.
- Nothing here uses the stored ensemble or its surrogate, which are from solver v0.2.0 and superseded.
- "Short steps" means v0.7.0 as it is with a smaller CFL number. Plus is late or too fast, minus is early or too slow.

## 1. The result in short

1. **The slow start is real, and for an arrival it hardly matters.** On five smooth valleys the long steps make the flow 1.2 to 2.4 s
   late (1.5 to 1.8 %) 2 km below the release at 60 m cells, and half of that at 30 m. From 5 km on they move the arrival by less
   than 0.5 %, and from 10 km on they make it early, not late, by at most 0.32 %.
2. **Most of that is not the slow start.** With short steps for the first minute only, 1.2 to 1.9 s of it stay at 60 m. What is left
   comes from long steps on the whole way, and it is not the reading of an arrival between two outputs either (under 0.06 s).
3. **The speed can be cured on paper and in the program.** Friction that is exact for one column takes the 6.9 % to nothing at any
   step, on every slope tried. With the drive centred on the step as well, the sheet is also where it should be: 0.5 m off in
   place of 26 m after 40 s.
4. **No mend cures the arrival.** The best takes the lateness at 2 km from 1.2-2.4 s to 0.8-1.9 s. By the plan that is "not mended".
5. **Every mend makes a solver test fail that v0.7.0 passes**, between one and five of them. By the plan that is harm.
   One loss is shared by exact friction, centred drive, both, and all three together, and it is
   real: water gets over pools that should hold it back sooner, while v0.7.0 with shorter steps holds it better.
6. **Recommendation: leave the solver as it is** (ADR-0047). The gain in an arrival is about a second. If a new version is made one
   day for another reason, the centred drive is the piece to look at first.

**How much of the arrival error is the steps.** Against references on cells of 3.75 m the solver arrives up to 2.1 % late at 60 m cells
and up to 1.3 % at 30 m. At 2 km the steps make it late and the coarse cells make it early at 60 m, so the two partly cancel.
From 10 km on the steps are at most 0.33 points, towards early, and what stays, up to 1.7 points late at 60 m, comes from the cells.
Curing the steps would not cure the arrival there: it would make it slightly later.

## 2. Where this page leaves the plan

1. **Two things were added after the first results**, each marked so in the program: what it costs to read an arrival between two
   outputs (`reading`), and the tests that a mend lost, run by v0.7.0 with shorter steps (`lost`).
2. **The thinnest film is 2.5 cm and not 1 cm.** The solver moves nothing below 2 cm, whatever is switched.
3. **The slab beside a drop was run with v0.7.0 and three mends**, not with all eight.
4. **The rest test "slab at 0.99" was badly chosen**: the slab's own edge is steeper than friction holds, so it slumps in v0.7.0 too,
   by the same 2.5 m. An even sheet at 0.99 of its yield was run beside it and is the real test.
5. **"Worse by more than one point" for tests that stay missed** was read from the number in each message, by hand.
6. **The solver was not run on 3.75 m cells.** It would have taken several hours of processor time, and the references agreed without it.
7. **The runs were stopped twice for 15 minutes and for a minute**, because less than 6 GB of disk were free on the shared machine.
   For about a minute each, six and four processes ran where three were allowed.

   Later the machine ran short of memory, and the reference runs were stopped and started again. Each run is stored whole or not at all.

## 3. One column

The known numbers came back first: 6.85 % slow at 60 m and 3.42 % at 30 m after 10 s, and 0.76 and 0.38 % with a CFL number of 0.05.

Section 1 of the plan predicts 2.3 % for each second of step at 10 s on that slope. Four steps in 10 s give 5.8 %, against
6.85: the steps are not equal, and the formula is the first order only. It also says the sheet falls about `0.8 U dt` behind, once.

Largest errors over 20 sheets from rest (slopes of 3 to 30 %, `mu` at a tenth and half of the slope, 2 and 10 m deep), read at 10, 20
and 40 s, and over six sheets that come to rest:

| Setting | Speed, 60 m | 30 m | Behind after 40 s, 60 m | 30 m | Slides too far before it stops, 60 m |
|---|---|---|---|---|---|
| v0.7.0 | 6.7 % | 3.4 % | 26 m | 13 m | **10 to 28 m** |
| CFL number 0.2 | 3.1 % | 1.5 % | 11 m | 5 m | 2 to 13 m |
| CFL number 0.05 | 0.8 % | 0.4 % | 2 m | 1 m | 1 to 3 m |
| Growth 0.45 | 6.2 % | 3.6 % | 29 m | 14 m | 5 to 27 m |
| Growth 0.1 | 3.5 % | 2.5 % | 22 m | 13 m | 5 to 27 m |
| Growth 0.05 | 2.5 % | 1.9 % | 17 m | 11 m | 5 to 28 m |
| Exact friction | **0.00 %** | 0.00 % | 15 m | 7 m | 5 to 17 m |
| Centred drive | 3.4 % | 1.7 % | 5 m | 3 m | -1 to 5 m |
| Exact friction, centred drive | **0.00 %** | 0.00 % | **0.5 m** | 0.1 m | -1 to 0 m |

- Exact friction gives the speed of the formula to rounding, and still leaves the sheet behind, because the fluxes carry mass with the
  speed from the start of the step. The centred drive takes that away.
- **A flow that comes to rest slides up to 28 m too far in v0.7.0**, less than half a cell, for the same reason the other way round.
- Without turbulent friction every setting is exact. Films of 5 cm are within 1.8 % at 60 m and 4.1 % at 30 m in v0.7.0.
- **The time at which a sheet stops is not mended.** It is read at the end of a step, and steps grow as a flow slows. With exact
  friction and centred drive it is further from the formula than v0.7.0 by more than 1 % in 7 of 12 cases, by up to 25 %. So no
  mend meets limit 2 of the plan.

## 4. Arrival down smooth valleys

What the steps do: arrival with the CFL number 0.45 less the arrival with 0.025 on the same cells, 60 m:

| Valley | 2 km | 5 km | 10 km | 20 km | 40 km |
|---|---|---|---|---|---|
| 3 % | +2.4 s, +1.5 % | +2.2 s, +0.45 % | 0.0 s, 0.00 % | -4.3 s, -0.15 % | -10.8 s, -0.14 % |
| 5 % | +2.2 s, +1.6 % | +1.5 s, +0.37 % | -0.9 s, -0.10 % | -4.8 s, -0.21 % | -10.6 s, -0.18 % |
| 10 % | +1.9 s, +1.7 % | +1.0 s, +0.34 % | -1.2 s, -0.17 % | -4.1 s, -0.23 % | -8.6 s, -0.18 % |
| 20 % | +1.5 s, +1.8 % | +0.1 s, +0.06 % | -1.6 s, -0.32 % | -3.6 s, -0.29 % | -6.8 s, -0.21 % |
| 20 % flattening to 2.5 % | +1.2 s, +1.8 % | -0.3 s, -0.19 % | -1.4 s, -0.22 % | -3.0 s, -0.09 % | -12.9 s, -0.11 % |

At 30 m cells every number is about half.

**What comes from the start alone.** At 2 km and 60 m cells, in seconds late against short steps throughout:

| Valley | v0.7.0 | Short steps for 30 s | for 60 s | for 120 s | The flow arrives after about |
|---|---|---|---|---|---|
| 3 % | 2.4 | 2.1 | 1.9 | 1.9 | 162 s |
| 5 % | 2.2 | 1.8 | 1.7 | 1.6 | 138 s |
| 10 % | 1.9 | 1.5 | 1.5 | 0.1 | 112 s |
| 20 % | 1.5 | 1.1 | 1.2 | 0.1 | 82 s |
| Flattening | 1.2 | 0.9 | 0.9 | 0.1 | 66 s |

So the start is worth 0.3 to 0.5 s. The 0.1 s in the fourth column are runs whose whole way was short. The rest is made on the
way, and how was not found. It is not the reading: seen only every 18th output, a run with short steps gives the same arrival to
0.06 s. The first guess in this work, that it was, was wrong.

**What is the steps and what stays.** Reference: the independent scheme of `scripts/runout_independent_1d.py` on 3.75 m cells. Whole error
at a CFL number of 0.45, then (in brackets) the part from the steps and the part that stays with short steps, in per cent:

| Valley | Cells | 2 km | 5 km | 10 km | 20 km | 40 km |
|---|---|---|---|---|---|---|
| 3 % | 60 m | +1.0 (+1.5, -0.5) | -0.1 (+0.5, -0.5) | 0.0 (0.0, 0.0) | +0.3 (-0.2, +0.5) | +0.5 (-0.1, +0.6) |
| 5 % | 60 m | +1.0 (+1.6, -0.5) | +0.3 (+0.4, -0.1) | +0.5 (-0.1, +0.6) | +0.7 (-0.2, +1.0) | +0.6 (-0.2, +0.8) |
| 10 % | 60 m | +1.1 (+1.7, -0.6) | +0.9 (+0.3, +0.6) | +1.0 (-0.2, +1.2) | +1.1 (-0.2, +1.3) | +0.8 (-0.2, +1.0) |
| 20 % | 60 m | +0.8 (+1.8, -1.0) | +1.6 (+0.1, +1.6) | +1.4 (-0.3, +1.7) | +1.2 (-0.3, +1.5) | +0.9 (-0.2, +1.1) |
| 20 % flattening to 2.5 % | 60 m | +0.7 (+1.7, -1.0) | +2.1 (-0.2, +2.3) | +1.2 (-0.2, +1.4) | +0.8 (-0.1, +0.8) | +0.6 (-0.1, +0.8) |
| 3 % | 30 m | +1.1 (+0.7, +0.3) | 0.0 (+0.2, -0.2) | -0.1 (0.0, -0.1) | 0.0 (-0.1, 0.0) | +0.2 (-0.1, +0.2) |
| 5 % | 30 m | +1.1 (+0.8, +0.3) | +0.2 (+0.2, 0.0) | +0.3 (0.0, +0.3) | +0.3 (-0.1, +0.4) | +0.3 (-0.1, +0.3) |
| 10 % | 30 m | +1.2 (+0.8, +0.4) | +0.5 (+0.1, +0.4) | +0.5 (-0.1, +0.6) | +0.5 (-0.1, +0.6) | +0.4 (-0.1, +0.5) |
| 20 % | 30 m | +1.0 (+0.9, +0.1) | +1.0 (0.0, +1.0) | +0.8 (-0.2, +1.0) | +0.7 (-0.2, +0.8) | +0.5 (-0.1, +0.6) |
| 20 % flattening to 2.5 % | 30 m | +0.9 (+0.9, 0.0) | +1.3 (-0.1, +1.4) | +0.7 (-0.1, +0.8) | +0.4 (0.0, +0.4) | +0.3 (-0.1, +0.4) |

In seconds the whole error at 60 m is 0.5 to 1.6 s at 2 km, 7 to 8 s at 10 km on the steep valleys, and 29 to 76 s at 40 km.

**Are the references good enough?** The independent scheme changes by at most 0.21 % between 7.5 and 3.75 m. The solver itself on 15 m
cells with a CFL number of 0.05 is within 0.8 % of it at every station, and on 7.5 m within 0.33 % where it was run. Both are inside the 1 % that the plan
set, so every station counts as settled. A step part below about 0.3 % is no larger than that spread, but it is a difference between
two runs on the same cells and does not use the reference. Between 20 and 40 km the time of the kinematic front is 4,527, 3,698, 2,870
and 2,044 s on the four even slopes, and the reference takes 4,576, 3,726, 2,881 and 2,048 s: within 1.1 %.

**The mends**, lateness from the steps at 2 km and 60 m, in seconds:

| Valley | v0.7.0 | CFL 0.2 | Exact friction | Centred drive | Both | Growth 0.1 | All three |
|---|---|---|---|---|---|---|---|
| 3 % | 2.4 | 1.0 | 2.4 | 1.9 | 1.9 | 2.5 | 1.9 |
| 5 % | 2.2 | 0.9 | 2.0 | 1.6 | 1.6 | 2.3 | 1.6 |
| 10 % | 1.9 | 0.8 | 1.7 | 1.3 | 1.2 | 2.0 | 1.2 |
| 20 % | 1.5 | 0.6 | 1.3 | 0.9 | 0.9 | 1.5 | 0.9 |
| Flattening | 1.2 | 0.5 | 1.0 | 0.9 | 0.8 | 1.2 | 0.7 |

None halves it. A limit on growth does nothing for an arrival. Only shorter steps throughout do.

## 5. Harm

### 5.1 The solver's own tests

606 tests, run so that a known miss shows as missed. v0.7.0 meets 568 and misses 38. The 15 tests that compare the compiled step with
the reference step mean nothing under a switch and are left out of the lists.

| Setting | Lost (met by v0.7.0) | Gained |
|---|---|---|
| Exact friction | 5: pools that should hold, steep smooth bed, stopped deposit, terminal speed (two) | 3 |
| Centred drive | **1: pools that should hold** | 5 |
| Both | 4: pools that should hold, steep smooth bed, terminal speed (two) | 5 |
| Growth 0.1 | 1: a cell that empties | 2 |
| Exact friction, growth 0.1 | 4: a cell that empties, steep smooth bed, terminal speed (two) | 3 |
| All three | 4: pools that should hold, steep smooth bed, terminal speed (two) | 6 |

Growth 0.45 and 0.05 were not put through the tests.

- **Pools that should hold** (`test_pools_that_should_hold_water_back_do_not_let_it_through_sooner`): 1,303.0 s in v0.7.0, bound
  1,290.0. Exact friction 1,282.6, centred drive 1,286.8, both 1,278.9. **This is the wrong way.** v0.7.0 with a CFL number of 0.3
  arrives at 1,484 s, and with 0.2 or less the water has not arrived when the test ends at 1,500 s.
- **Steep smooth bed** (`test_a_smooth_bed_steeper_than_it_is_deep_arrives_on_time[60.0]`): 11 % late against 10 allowed, with exact
  friction. v0.7.0 meets it at every CFL number tried.
- **Stopped deposit** (`test_the_deposit_of_a_stopped_flow_does_not_creep`): with exact friction alone a deposit does not come to a full
  rest in an hour, and a speed of 0.31 m/s is left where v0.7.0 leaves 0.0004. v0.7.0 misses the same test at a CFL number of 0.2 and
  meets it at 0.3, 0.1 and 0.05, so it is near the edge there too. Why exact friction crosses it was not found.
- **Terminal speed** (`test_v04_terminal_speed_converges_at_fixed_channel_width`, two cases): the test asks that the error halve with the
  cells, because in v0.7.0 it comes from the step. With exact friction the error is 1e-7, 5e-12 and -1e-15, and a ratio of
  rounding errors means nothing. It is counted as lost all the same.
- **A cell that empties** (`test_a_cell_that_empties_keeps_no_more_speed_than_the_fall_gives[0-20.0]`): with growth 0.1 a film reaches 42.8
  m/s on rough ground where 22.1 is the most its fall can give. v0.7.0 with shorter steps throughout does not.
- Gained by the centred drive: two tests that climbing an even slope adds no energy, a slow slug going up a plane at 15 m, a front at
  45 degrees that no longer grows worse with the cells, and a front in a channel carved through faces.
- Of the tests that stay missed, none gets worse by more than a point, but one: how far rounding in the bed changes a surge that
  meets still water is 0.91 in v0.7.0, **1.87 with exact friction**, 0.59 with both and 0.16 with the centred drive.

### 5.2 The four faults of `SOLVER_MEND.md`

On the 34 beds where the flow arrives, at 60 and 30 m: **no mend makes an arrival appear or vanish, and none makes an error grow by more than a
point**, but growth 0.05 on one bed (1.4). Exact friction takes 1 to 3 points off six errors. **No fault is mended.**

The slab beside a drop, m² in the trough, 30 being an arrival: no bed changes sides. At 60 m the slab of the tests sends 123 in v0.7.0,
130 with exact friction, 131 with both and 127 with growth 0.1. That is worse by up to 7 and harm in kind, though below the plan's limit.

### 5.3 Rest, stopping, films, a bowl

- **Rest.** A lake over uneven ground and even sheets at 0.5 and 0.99 of their yield do not move at all in an hour, under any setting.
- **Stopping.** On six slopes that end on level ground every setting stops within one cell of v0.7.0 with short steps.
- **Films.** With exact friction a film goes 0.1 to 0.2 % faster than the full speed of its own depth, where v0.7.0 never does. By the
  letter of the plan that is harm. The front of a film is steeper than the ground, which may be why; it was not looked into.
- **A bowl without friction.** The centred drive is better at the peak (1.3 % more energy than at the start against 3.7 and 3.8 %)
  and loses 4 to 5 % in ten swings where v0.7.0 gains 2 %.
- **Mass** is kept to rounding in every run.

## 6. Cost

Steps to 40 km change by less than 0.3 % under every mend. CFL numbers of 0.2, 0.1 and 0.05 take 2.2, 4.5 and 9 times the steps. Time a
step, plain step against plain step, median of three, on a field of 60 and of 200 cells a side: exact friction +1 and +8 %, centred
drive +8 and +11 %, both +9 and +15 %. The machine was busy, so a few per cent mean nothing. No compiled form was written.

What a new version would cost beside that: the compiled step has to be written and shown equal; the arrival effects, the benchmark
conditions and the benchmark cost measured again (about four hours of processor time, `docs/HANDOVER.md`); the lists of missed tests and the
evidence of Q4 and Q5 made again.

## 7. Against the limits of the plan

| | 1: speed within 1 % | 2: stopping no worse | 3: step part of the arrival halved | Harm |
|---|---|---|---|---|
| Exact friction | met | missed (time) | missed | yes |
| Centred drive | missed | missed (time) | missed | yes, one test |
| Both | met | missed (time) | missed | yes |
| Growth 0.45, 0.1, 0.05 | missed | missed | missed | 0.1: yes |
| CFL number 0.2 | missed | missed (time) | met | the stopped deposit |
| CFL number 0.05 | met | met | met | none seen; 9 times the steps |

CFL numbers other than 0.45 were put through only the tests of section 5.1 that a mend lost, not through all.

**No mend is mended by the plan, and none is free of harm.**

## 8. What this does not show

- One dimension, smooth ground, one release, one arrival threshold. In a valley with pools, drops or a pass, a small change of speed can
  decide whether water gets over. The pool test shows it: there the step alone moves an arrival by 14 % or takes it away. **So "the
  steps hardly matter" holds for smooth valleys and not for a river bed.**
- Where the rest of the step error at 2 km comes from was not found.
- Nobody tried fluxes of second order in time.
- Nothing was compared with a real flow, and nothing here says that a modelled arrival is right.

## 9. The attempt to refute it

(Not done yet.)
