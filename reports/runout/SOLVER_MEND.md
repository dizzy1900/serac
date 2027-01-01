# Can the solver faults that no evidence excuses be mended? What was found

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

This page gives the results of the plan in [`SOLVER_MEND_PLAN.md`](SOLVER_MEND_PLAN.md), which was committed and pushed before any
program for it existed. The numbers are in [`solver_mend_v0.7.0.json`](solver_mend_v0.7.0.json), made by
`scripts/runout_solver_mend.py` (1,836 runs, 105 minutes of processor time, none failed), `runout_solver_mend_timing.py`,
`runout_mend_held_back_run.py` and `runout_solver_mend_report.py`.

**Read this first.**

- An AI agent wrote the plan, the programs and this page. A second AI agent designed the beds that were held back.
  No person has reviewed any of it.
- Every bed is made up. No Langtang arrival or reach was read, computed or used, and no event of the benchmark was run.
- The solver was not changed. `solver.py`, `solver_kernel.py` and `params.py` are as they were, so every stored record still
  names the code it was measured with. No bound, default, version number, contract or registered plan was changed.
- This page does not answer question Q5 and accepts no solver version. Both are the owner's.
- All errors are in points: per cent of the arrival of the independent scheme at 3.75 m cells. Minus is early.
- A "switch" takes one rule of the solver's step away, or replaces it, for the length of one run
  (`src/serac/models/runout/solver_mend.py`). A switch is an experiment. None of them is a solver version.
- Every finding holds for the beds that were run, and for nothing else.

## 1. The result in short

**No mend was found. No candidate was frozen.** What was found is where each fault comes from. For pools and drops it is the
cells and no rule of the step that was switched; for the slab it is the ground of a coarse cell, and the step was not tested
there; for the pass it is three things, none of them a rule at a face.

| Fault | Cause, by experiment | Can a change of the step mend it? |
|---|---|---|
| P. A pass higher than the flow's head is crossed early | Three things, none of them a rule at a face. (1) A film thinner than 2 cm has no speed, so no thin tip runs ahead and the front is a wall. That is what **grows with finer cells**. (2) `cos(theta)` in the equations puts 10 to 22 % more flow over a 20 % slope. (3) At 60 and 30 m: the cells. The 66 to 77 % are an arrival at a threshold: the flow beyond the pass is about as deep as the 0.5 m that counts. | **Not at 60, 30 or 15 m.** With a dry depth of 1 mm the error turns back below 15 m, for an arrival read at 0.5 m. At 60 and 30 m that changes nothing, and one test that is met today is missed. |
| W. Pools are crossed early | **The cells.** No rule of the step is the cause: each of twelve switches moves the error by less than 5 points at 60 m, except that first order makes it worse. The error goes to nothing by 7.5 m. How the cells do it was not found. | **No.** |
| D. Flow over drops is early | **Mostly the cells**: -35 at 60 m becomes -2 at 7.5 m, and the place of the grid moves it by up to 14 points. On drops of 60 and 100 m the speed given to falling water is a part: about two fifths over eight places of the grid, nothing at one of them. On low drops the mean of the ground over a cell is. | **No.** Without the fall's speed seven tests that are met today are missed, and a held-back bed arrives 246 to 392 % late. |
| S. A slab at rest beside a drop slumps over it | **The ground of a coarse cell**: its mean, where the cell holds the brink. With the highest ground of each cell in its place, the five beds of the evidence page hold at 60 m. No rule of the step was switched on a slab, so the step's own part was not tested. | **Not tried in the solver.** What helped is a rule for making a bed. It does not hold at every place of the grid, it errs the other way too, and it was not tried on a river bed. |

On the twenty beds that were held back, v0.7.0 showed W, D and S again at about the same size. On five passes of another shape
it was 3 to 19 % *late* at 60 m. They were run at 60 and 30 m only, where the beds of the evidence page are mostly late as
well. The checking agent ran four of them on finer cells and found the same drift to early, smaller (sections 8 and 10).

What remains true for option C of Q5: at 60 and 30 m cells nothing that was tried removes any of the four. Finer cells do. Four
mends that the plan named were not built (section 9), so "it cannot be mended" is shown only for what was tried.

## 2. Where this page leaves the plan

Each of these was decided after the plan, and each is a weakness.

1. **The first look at the pass found causes the plan had not named**: the dry depth and, as a part, the cosine. P5 of the plan,
   the energy of the front cells, was replaced by reading how far the 0.5 m front and the wet tip are past the crest.
2. **P1 was not done as written.** The height the tip can reach was worked out (section 2 of the plan). A bound by hand on the
   volume that can cross was not derived. In its place the flow beyond the crest after 100 s is compared between the two schemes.
3. **Two experiments were added**: the pass with friction (P6) and the wavy floor at half and twice its size (W5).
4. **The switches were run on the pools and the drops at 60, 30 and 15 m, not at 7.5 m**, because the reference step is slow
   there. v0.7.0 itself was run at all four.
5. **S2, a rule for rest at a face, was not run.** It needs an edit inside the step, which a switch cannot make. S1 was decisive
   for the beds of the evidence page.
6. **Candidates b, c in full, d and e of the plan were not built** (section 9).
7. **Not every bed of section 6.2 of the plan was run.** The pools were run along the grid only, not in the diagonal channel and
   not at four places of the grid. The nine held layers and the slab on a plane were not run again, because no candidate got as
   far as needing them.
8. **The drops are read here by the rule of this page at one place of the grid** (0.5 m over 60 m), and at eight places on two
   beds. The plan's table quoted the evidence page, which reads four places. So -8 to -35 at 60 m here stands for its -16 to -50.
9. **No candidate was frozen, so the held-back beds were run with v0.7.0 and with the two refused switches together.** That the
   switches were refused was committed (`4993659`) before the beds were run.
10. **The agent that designed the held-back beds saw, for each of them, whether v0.7.0 arrives at 60 and 30 m**, yes or no and
    no time. It says it changed no bed afterwards.
11. **The timing is of runs that last 0.04 to 2 seconds** on a shared machine. It shows no cost and cannot show a small one.
12. **P0 asked for the reference down to 0.47 m and the solver down to 1.875 m.** They were run to 0.94 m and to 3.75 m. The dry
    depth of 1 mm was run down to 7.5 m, not 3.75 m.
13. **S1 asked for the brink moved through a cell in eighths.** It was moved in quarters. The plan names six slab beds of the
    evidence page; five were run, and "four slabs in a row" gives the same numbers as the slab of the tests in every entry, so
    it adds nothing.
14. **The first pool of section 6.2 of the plan was not run.**
15. **The results were committed together, not fault by fault as they were found.**
16. **Four sentences of the plan were reworded after the runs.** The plan forbade a constant "set to match a result" with a
    word that a gate of `validate-runout` refuses in every page of `reports/runout/`, and CI failed on it. The meaning is the
    same; `git log -p reports/runout/SOLVER_MEND_PLAN.md` shows both wordings.

## 3. P: the pass

### 3.1 The flow over the crest is right. The cosine is a part of it.

Flow beyond the crest after 100 s, in m² per metre, on the finest cells of each scheme (reference at 0.94 m, solver at 7.5 m):

| Bed | Reference | v0.7.0 | v0.7.0 with `cos(theta)` = 1 |
|---|---|---|---|
| Even 10 %, pass at 1.05, 1.1, 1.15, 1.2 of the head | 1,492, 1,195, 914, 654 | 1,491, 1,186, 899, 638 | 1,460, 1,155, 870, 611 |
| Even 20 % | 1,191, 871, 585, 372 | **1,314, 986, 694, 453** | 1,177, 859, 584, 370 |
| Run-up (10 %) | 1,533, 1,283, 1,046, 822 | 1,529, 1,275, 1,033, 811 | 1,503, 1,250, 1,008, 788 |

With the same equations as the reference the solver puts the same volume over a 20 % pass, to 1 %, and 2 to 7 % less over a
10 % one. With the cosine that ships it puts **10 to 22 % more over the 20 % pass**. That is the equations, not the scheme:
`solver.py` says itself that they lift water `u^2 / (2 g cos(theta))` up a slope. Which of the two is right for a real flow is
not known here. The reference has no cosine at all, so on a steep slope it is not a judge of this.

The reference itself is settled: its volume moves by less than 1 % from 1.875 to 0.94 m, and its arrival by 2 % at most, on all
nine beds near the top.

### 3.2 What grows with finer cells is the missing thin tip

Beyond the crest the body of the flow is the same in both schemes, bin for bin. The front is not. In the reference a thin sheet,
5 to 30 cm deep, runs several hundred metres ahead, as the exact equations have it (Shen & Meyer 1963). The solver has none: its
front is a wall about as high as the 0.5 m that counts as arrived. The water that the reference spends on the sheet stays in the
solver's front, so its 0.5 m line is early.

The solver gives a film no speed below `dry_depth_m`, which is 2 cm in the tests and in the frozen design of the ensemble. With
1 mm, the value of the reference, the sheet is there: on the 10 % bed at 1.15 of the head, after 100 s at 7.5 m cells, the wet
tip of v0.7.0 is 30 m ahead of its 0.5 m line, and with 1 mm it is 500 m ahead, with the 0.5 m line 195 m further back.

Errors at 60, 30, 15 and 7.5 m:

| Bed, pass at | v0.7.0 | Dry depth 1 mm | Dry depth 1 mm, `cos(theta)` = 1 | Spread of the reference |
|---|---|---|---|---|
| Even 10 %, 1.05 | +5.6, +1.6, -1.9, -3.8 | +4.4, -0.7, -4.8, -2.3 | +4.8, -0.3, -4.4, -1.8 | 4.0 |
| 1.1 | +3.3, -0.9, -4.6, -6.7 | +1.7, -3.4, -5.8, -2.7 | +2.4, -2.9, -5.1, -1.9 | 4.8 |
| 1.15 | -1.4, -6.4, -10.3, -12.5 | -2.8, -8.8, -7.2, -4.0 | -2.1, -8.2, -5.8, -2.6 | 7.2 |
| 1.2 | -66.3, -68.5, -70.0, -70.9 | -66.8, -69.0, **-1.2, -2.0** | -66.5, -68.6, +0.1, -0.7 | 4.5 |
| Even 20 %, 1.05 | +3.3, -4.0, -7.6, -9.9 | +1.9, -5.8, -10.2, -8.0 | +4.2, -3.9, -8.3, -4.9 | 9.7 |
| 1.1 | -5.9, -13.4, -16.8, -19.3 | -7.5, -15.2, -18.5, -13.7 | -5.0, -13.1, -15.7, -8.7 | 15.7 |
| 1.15 | -71.8, -75.0, -76.2, -77.0 | -72.4, -75.5, -75.3, -71.2 | -71.1, -74.6, **-4.7, -3.9** | 8.7 |
| Run-up, 1.05 | +8.0, +2.3, -1.8, -4.1 | +7.0, +0.0, -3.3, -1.1 | +7.3, +0.3, -3.0, -0.7 | 5.0 |
| 1.1 | +6.1, +0.3, -3.9, -6.2 | +4.9, -2.0, -3.9, -1.3 | +5.3, -1.7, -3.4, -0.8 | 5.1 |
| 1.15 | +3.2, -2.8, -7.2, -9.6 | +1.9, -5.1, -4.3, -1.6 | +2.3, -4.7, -3.5, -0.7 | 6.6 |
| 1.2 | -5.3, -12.0, -16.3, -18.7 | -6.6, -13.7, -8.2, -4.6 | -6.0, -13.2, -6.7, -2.6 | 12.4 |

- **v0.7.0 grows more early with every halving**, to -4 to -20 at 3.75 m. That is gap 252.
- **With 1 mm it turns back between 15 and 7.5 m** and is within the spread of the reference at 7.5 m on every bed but one.
  **At 15 m it is earlier than v0.7.0 on five of the eleven beds**, so the cure shows at 7.5 m and not before.
  Values of 5 mm, 1 mm and 0.1 mm differ by 2.1 points at most, and by 1.7 at 7.5 m, so this is the limit of a small dry depth
  and not a chosen number.
- **At 60 and 30 m the dry depth changes nothing**: 0.5 to 2.4 points, and to the early side. Cells of that size cannot carry
  the sheet whatever the setting.
- **The 66 to 77 % are an arrival at a threshold.** On those two beds about 450 to 690 m² cross, and spread over the kilometre to
  the station that is a flow about 0.5 m deep. The reference stays just below the 0.5 m that counts and arrives minutes later,
  when the water has run back and come again. The solver's wall is just above it. With 1 mm (and, on the 20 % bed, without the
  cosine) the solver agrees with the reference at 15 and 7.5 m. At 60 and 30 m it still arrives in the first surge in every
  setting. On the 20 % bed at 1.2 the reference never arrives, and the solver does at every cell size.
- **All of this is for an arrival read at 0.5 m.** The checking agent read seven of these beds at other depths (section 10).
  Read at 0.1 m, v0.7.0 is 15 to 30 % *late*, and still 14 to 20 % late at 1.9 m cells, because it has no thin flow; with 1 mm it
  goes to +1 to +4. Read at 1 m, the 20 % bed at 1.05 is 65 to 72 % early at every cell size, with 1 mm as well. So the dry
  depth mends the 0.5 m reading and not every reading.

### 3.3 The rules at a face are not the cause

P2 to P4 of the plan, on the beds at 1.05 and 1.15 of the head; the threshold bed is left aside here, where every switch gives
-65 to -78. None brings the error at 7.5 m back: it is -0.3 to -15.6 under the switches, against -3.8 to -12.5 with v0.7.0. The
one that makes it less early at 7.5 m, by 2 to 5 points, is the toll charged always, and at 60 m that is 10 to 21 % late. No
velocity head at a face and no slope taken out of a step stop the flow on the slope at 60 m altogether or make it 30 to 62 %
late. That is the stall of v0.3.0, which those rules were written to end. First order is 4 to 19 % early at every cell size.

### 3.4 With friction the early error is not there

The 10 and 20 % beds with `mu` 0.005 to 0.1 and `xi` from 30,000 down to 500 m/s², the pass at 0.5, 0.8 and 1.0 of the head.
With `mu` 0.02 and `xi` 2,000 or thicker the flow never reaches the crest, in the reference and in the solver alike, in all 18
such beds. In the six beds below the head where both arrive, v0.7.0 is 6 to 14 % **late** at 60 m, 3 to 5 % late at 30 m and
within 3 points at 15 and 7.5 m. **That shows nothing about friction**: the bed at 0.5 of the head without friction is as late
(+7.5, +6.6, +4.6, +2.7). Friction was not run on a pass above the head, because no flow crossed one.

At the head itself, with the thinnest friction, the fault is there. On the 20 % bed the reference arrives only at its finer
cell size, and against that v0.7.0 is +27.1, +2.2, -3.4, -5.9; with a dry depth of 1 mm it is earlier, -8.0 at 7.5 m, and does
not turn back. On the 10 % bed the reference does not arrive and the solver does.

So whether friction takes the early error away was not shown either way. The thickest friction in which a flow still crossed
here is far below that of real debris.

**Verdict for P.** Not mended at 60 or 30 m by anything tried, and no rule at a face was found to be the cause.
Limit 3 (no growth with finer cells) is **not met** with a dry depth of 1 mm by the plan's own arithmetic: from 30 m to 7.5 m
three beds are earlier by more than a point (-0.7 to -2.3, -5.8 to -8.0, 0.0 to -1.1). What 1 mm does is turn the error back
below 15 m; the checking agent saw it go on receding at 3.75 and 1.9 m. Limit 2 is missed by v0.7.0 and by every setting on the
20 % bed at 1.1 (30 m) and on the two threshold beds.

## 4. W: the pools

The wavy floor "3 m every 400 m" along the grid, read at the hollow 105 m below the test's station. Reference 1,502 s, and it
moves by 0.4 % over three cell sizes. The same floor without waves: +0.5 to +0.2.

| | 60 m | 30 m | 15 m | 7.5 m |
|---|---|---|---|---|
| v0.7.0 | -46.1 | -25.0 | -6.0 | +0.4 |
| Each of twelve switches, least and most early | -41.8 to -51.6 | -23.4 to -34.3 | -5.1 to -14.6 | not run |
| The ground of a cell by its centre, by its highest point | -42.4, -44.0 | -23.1, -24.6 | -7.1, -7.1 | not run |
| Arrival read at 0.1, 0.3 and 1 m | -43.7, -45.1, -48.3 | -24.6, -25.4, -27.2 | -6.4, -6.1, -10.4 | not run |

- **No rule that was switched is the cause.** The most any switch takes away is 4.3 points at 60 m (no speed from a fall).
  First order adds 5.5 to 9.3.
  Slopes for the velocity, the one part of candidate c that a switch can make, change it by 1 point at 60 and 30 m and make it
  worse at 15 m.
- **It is not the sheet ahead of the front** (W4): the error is the same at every threshold from 0.1 to 1 m.
- **It is not the height of the crests** (W1): the ground by its highest point changes 2 points.
- **It is not simply the number of cells to a wave** (W5). The same floor at half the size (1.5 m every 200 m) is +1.1, +4.6 and
  +3.2 at 30, 15 and 7.5 m, where the number of cells to a wave would have given -46 and -25. At twice the size the flow does not
  arrive at all, in the reference or in the solver.
- On this floor friction nearly holds the flow (a fall of 4 %, `mu` 0.03), and it takes the reference 25 minutes to go 2 km.
  A flow that nearly stops is slow to arrive by a little or by much for a small difference. **How coarse cells make it early was
  not found.**

**Verdict for W.** In the cells. Not mended. Within the 10 points of the plan from 15 m down.

## 5. D: the drops

Seven beds of the tests, the reference with a wall. v0.7.0 at 60, 30, 15 and 7.5 m, then two switches at 60, 30 and 15 m:

| Bed | v0.7.0 | No speed from the fall | Ground by its highest point | Both |
|---|---|---|---|---|
| 4 m every 240 m | -19.2, -7.3, -2.6, -0.9 | -19.1, -7.2, -2.6 | -14.6, -2.8, -0.8 | -13.3, -2.6, -0.8 |
| 6 m every 600 m | -12.0, -5.4, -2.6, -1.0 | -10.9, -4.9, -2.5 | -3.1, -1.2, -0.9 | -0.5, -0.3, -0.7 |
| 12 m every 600 m | -14.1, -7.3, -3.8, -1.8 | -10.8, -5.7, -3.1 | +0.1, +0.6, -0.8 | +5.4, +2.8, -0.3 |
| 30 m every 600 m | -16.9, -9.5, -4.5, -1.6 | -5.5, -5.4, -3.0 | -3.3, +0.4, -1.5 | **+10.4**, +7.0, +0.1 |
| 40 m every 300 m | -7.9, -9.3, -3.7, +0.0 | **+12.1**, -4.8, -3.2 | -1.5, +1.9, -0.9 | **+52.4, +18.5**, +0.1 |
| 60 m every 600 m | -35.4, -10.7, -5.2, -1.7 | -16.9, -1.6, -2.1 | -15.9, -10.7, -3.3 | +2.0, +0.8, +1.4 |
| 100 m every 900 m | -35.2, -11.1, -5.7, -2.2 | -22.9, -5.1, -3.6 | -11.2, -11.3, -4.7 | -0.4, -3.0, -0.6 |

The even slope of the same fall, as control: +0.0 to +3.4 at every cell size, and the same with the switch.

**This table is at one place of the grid, and on the 60 m drops at 30 m that is the most favourable of eight**: -10.7 there,
-14.0 to -22.8 at the other seven. Read the bullets below before the table.

- **It shrinks with the cells**, by about half a halving, to 0 to -2 at 7.5 m. So it is in the cells.
- **The place of the grid moves it by as much as it is.** Over eight places, v0.7.0 is -30 to -44 at 60 m and -11 to -23 at 30 m
  on the 60 m drops, and -14 to -22 and -7 to -10 on the 12 m drops.
- **The speed given to falling water (D1) is a part, on high drops.** Without it the error halves at 60 m on the 60 and 100 m
  drops at the place of the table, and does little on drops of 12 m and less. Over the eight places on the 60 m drops the mean
  goes from -36.0 to -21.6 at 60 m and from -18.5 to -10.7 at 30 m, about two fifths, and at one place it does nothing (-34.3
  to -34.7). With
  the whole fall's speed in place of half, the flow is 2 to 7 points earlier.
- **The mean of the ground over a cell (D3) is a part, on low drops.** A ramp shorter than a cell becomes a slope a cell long.
  With the highest ground of each cell the 6, 12 and 30 m beds are within 4 points at 60 m at the first place of the grid; over
  the eight places the 12 m bed is +0 to -14.
- **Both together overshoot**: +10 and +52 late at 60 m on two beds.
- The other rules (D2, D4) do nothing or make it earlier: no bare face, no pressure passed by faces, first order. The switches
  that matter for the pass change nothing here, so **D and P have no cause in common. D and W share the cells** and no rule.
- **The reference's own choice is as large as the error at 30 m.** With its ramp half as long the reference arrives 6 to 16 %
  later on six beds (and four times later on the seventh); with it twice as long, 11 to 28 % sooner. What a drop is to the
  shallow-water equations is a choice (section 2 of the plan). At the place of the table v0.7.0 errs by less than that at 30 m.
  **Over the eight places it does not**: on the 60 m drops six of eight are earlier than the 14.7 % by which the longer ramp
  moves the reference. So at 30 m the size of fault D is uncertain by about as much as it is, but it is not nothing. At 60 m on
  high drops it is larger than that choice.

**Verdict for D.** Mostly in the cells. "No speed from the fall" is **refused** (section 6). Not mended.

## 6. The two switches that were measured as candidates, and why both are refused

What got worse comes first.

**"No fall gain"** (water that falls over a bare face gains no speed). Refused.

- **Seven tests that v0.7.0 meets are missed**: `test_a_higher_bank_never_lets_less_through_a_corner[D]`,
  `test_a_smooth_bed_steeper_than_it_is_deep_arrives_on_time[60.0]`,
  `test_flow_down_higher_drops_arrives_on_time[40 m every 300 m-123.0]`,
  `test_water_crosses_pools_in_a_diagonal_channel_on_time[low-4 m every 250 m]`, and
  `test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0` on three floors with low friction.
- On the drops "40 m every 300 m" it is 12 % late at 60 m where v0.7.0 is 8 % early.
- **On a held-back bed (30 m every 150 m, `mu` 0.1) it is 246 % late at 60 m and 392 % late at 30 m**, where v0.7.0 is -5 and +18.
- Better: five tests that v0.7.0 misses are met, and the high drops of section 5.
- 41 of 606 tests missed, against 38. Seven more and five fewer would give 40: the forty-first is one of the tests that compare
  the compiled step with the reference step, which mean nothing under a switch and are left out of the lists.

**"Dry depth 1 mm"**. Refused.

- **One test that v0.7.0 meets is missed**: `test_pools_that_should_hold_water_back_do_not_let_it_through_sooner`. The
  checking agent ran it: 1,287.1 s against a bound of 1,290.0, which is 0.99 of v0.7.0's own 1,303.0. So the refusal rests on
  0.2 %. The rule of the plan has no margin, and it stands.
- At 60 and 30 m it makes the pass 0.5 to 2.4 points earlier on ten of the twelve beds near the top.
- Better: two tests that v0.7.0 misses are met (`test_run_up_does_not_depend_on_the_cell_size`, and the front in a channel carved
  through faces), and the error of section 3.2 turns back below 15 m.
- 38 of 606 missed, as before (one more and two fewer, and one of the compiled-step tests, as above). It is a setting and
  needs no new code: the compiled step takes it.
- The frozen design of the ensemble fixes the dry depth at 2 cm, so this would be an amendment of a registered plan. It is not made.

**Every solver test, before and after.** 606 tests in the five files, run plainly so that a known miss shows as missed. v0.7.0:
568 met, 38 missed, the 38 of its lists. The lists of what changed are in the record. The fifteen tests that compare the compiled
step with the reference step mean nothing under a switch and are left out of the comparison.

**Time per step**, median of three, against v0.7.0 on the same beds: the dry depth of 1 mm 1.00 to 1.07 compiled (one reading
of 1.96 on a run of 0.07 s), "no fall gain" 0.92 to 1.16 by the reference step. No cost is seen. These runs are too short and
the machine too busy to show one below about a sixth.

**The valley of the evidence page**, last station, against v0.7.0: "no fall gain" is 0.2 to 3.1 % later at 60 m and 0.5 to 1.1 %
at 30 m; the dry depth changes nothing. Neither comes near the 4 to 20 % by which the valley is early.

## 7. S: the slab beside a drop

What collects in the trough in an hour, in m² per metre; 30 is an arrival. The five beds of the evidence page:

| Bed | v0.7.0 at 7.5 m | At 60 m, ground by: mean, centre, highest | At 30 m, the same |
|---|---|---|---|
| The slab of the tests | 0.3 | **123**, 0, 0 | **65**, **39**, 16 |
| Drop 15 m further up | 14 | **150**, **150**, 0 | **62**, **62**, **62** |
| Slope of 29 % | 0.9 | **67**, 10, 0.4 | 14, 2, 2 |
| Four slabs in a row | 0.3 | **123**, 0, 0 | **65**, **39**, 16 |
| Face of 20 m | 0.9 | **72**, **72**, 2 | 5, 3, 0 |

- **At 60 m the highest ground of each cell in place of the mean stops the slump on all five.** The cell that holds the slab's
  edge and the top of the drop together has a mean ground far below the slab. By the plan's rule for S1 that is still not
  "shown", because at 30 m one bed does not change (62 to 62).
- **No rule of the step was switched on a slab**: every slab run is v0.7.0 as it ships. So "not the scheme" was not tested.
- **At 30 m it is a part.** Three of the five go below 30 m². On the bed with the drop inside the right slump 62 m² still go
  over, where the fine grid sends 14.
- **It depends on the place of the grid.** The slab's edge and the brink 45 m below it, moved through a cell in quarters: by
  the mean 75 to 123 m² at 60 m and 0 to 100 at 30 m; by the highest ground 0, **75**, 0, 0 at 60 m and 0 to 16 at 30 m. With the
  brink 60 m below the edge the highest ground gives 0 at 60 m at all four places and at most 16 at 30 m.
- The fine grid, 7.5 m, sends 0.3 to 1.5 m² with the brink 45 m below the edge, and 77 to 105 with it 15 m below. So within
  about three slab heights of the edge a slump over the brink is right, and no rule should stop it.
- **The highest ground errs the other way too.** With the brink 15 m below the edge it sends 0, 37.5, 37.5 and 225 m² at 60 m
  over the four places, where the fine grid sends 77 to 105.

**Verdict for S.** In how the ground of a coarse cell is taken; the step was not tested. The highest ground of a cell is not a mend that can be taken as it
is: it raises every cell to its highest point, so a channel narrower than a cell would be filled in. Whether a rule can be made
that does this only at a brink was not tried, and nothing was tried on a river bed. That work belongs with the beds of Q3.

## 8. The beds that were held back

Twenty made-up beds by a separate agent, committed unread (`8a0f326`) and run once, after the commit that refused both switches.
v0.7.0 at 60 and 30 m:

| Family | Beds | v0.7.0 at 60 m | At 30 m |
|---|---|---|---|
| P, passes at 0.95 to 1.25 of the head | 5 with an arrival in the reference | **+3.0 to +18.8 (late)** | -1.7 to +9.7 |
| P, pass at 1.3, short release | 1 without | no arrival, as the reference | the same |
| W | 3 | -34.5 to -52.9 | -5.1 to -33.9 |
| D | 4 | -4.9 to -39.3 | -16.8 to +18.2 |
| Two faults in a row | 2 | -66.4, +12.4 | -32.7, +7.0 |
| S, m² in the trough; 7.5 m cells give 0.0 to 0.5 | 5 | 26 to 187; four of five above 30 | 0 to 104; three of five at 30 or above |

- **W, D and S are there again**, at about the size of the evidence page. Drops onto floors behind sills: 66 % early at 60 m.
- **P does not show at 60 and 30 m, and that says little.** On these five passes v0.7.0 is 3 to 19 % late at 60 m and 1.7 %
  early to 9.7 % late at 30 m, as most beds of the evidence page are at those cell sizes. The fault of section 3 shows on fine
  cells, and these beds were not run there. The checking agent ran four of them to 3.75 m and found the drift to early on each
  (section 10).
- **The two refused switches together** change W by 1 to 21 points to the better, D by 2 to 9, S by nothing, and make one drop
  bed 246 and 392 % late. That confirms the refusal. Neither switch touches a slab at rest, so this says nothing about the step's part in S.

The spread of the reference over its two cell sizes is below 4.2 % on every one of these beds.

## 9. What was not built, and what is not shown

- **Four mends named in the plan were not built**: interface depths by subcell reconstruction (b), two stages a step (c, of
  which only the slopes of the velocity were tried), a fall's speed by its energy with a loss where it lands (d), and a rule for
  rest at a face (e). The experiments gave no reason to expect much of b and e: no rule at a face is the cause of P or W, and S is
  in the cells. They give a reason to try d: the speed of a fall matters on high drops, and taking all of it away overshoots. **So
  "cannot be mended" is shown here for the switches that were tried, and not for these four.**
- **How coarse cells make the pools early was not found.**
- **The cosine.** Which equations are right on a steep climb is a question of the model. Nothing here settles it.
- The reference for P, W and D is one scheme in one dimension. For S it is this solver on 7.5 m cells: the same program.
- Nothing was compared with a real flow, another program or a measurement. Nothing here says anything about the stored ensemble,
  which is from solver v0.2.0.
- A switch is made by replacing a function while a run lasts. It has no compiled form, and nothing here shows that a solver
  built that way would be sound.

## 10. The attempt to break it

One fresh agent was given the plan, the diff and the rules, and nothing else, and was asked to refute the page. It changed no
file. It made about ten processor-minutes of runs of its own. **Those runs are not in the record and were not repeated by the
author**; they are given here as the agent reported them. Where it checked the page against the record, the author checked its
finding against the record again before correcting.

The main result, that no mend was found and nothing was frozen, stood. Ten findings, all taken:

1. **"The held-back beds did not show P" came from running them at 60 and 30 m only.** The agent ran the four passes in one
   dimension that arrive, down to 3.75 m. Errors at 60, 30, 15, 7.5 and 3.75 m against their reference at 3.75 m: pass at 1.1:
   +17.5, +7.4, +1.3, -2.5, -4.6. Pass at 0.95 with friction: +13.4, +8.2, +3.8, 0.0, -2.3. Pass at 1.25: +18.8, +9.7, +3.1,
   -0.5, -2.0. Rounded pass: +6.6, +1.4, -0.4, -1.2, -1.4. The same drift to early, smaller. Their reference still moves by 2
   to 3 % between 7.5 and 3.75 m, so the size is not settled. The page had said the early error belongs to the beds of the
   evidence page. Sections 1 and 8, gap 262, the ADR and the text under Q5 were corrected.
2. **"With friction the early error is not there" was confounded.** The friction beds were below the head, where the bed without
   friction is as late; the one bed at the head where both arrive shows the fault, and 1 mm makes it worse. "Five beds" were six.
   Section 3.4 was rewritten.
3. **The drops were quoted at the most favourable of eight places of the grid.** Section 5, gap 266 and the ADR were corrected:
   "halves" is two fifths over the eight places, and at 30 m the fault does have a size on the 60 m drops.
4. **"The slab: the cells, not the scheme" had no test of the scheme behind it**, the text under Q5 counted the slab among the
   faults that twelve rules did not remove, the highest ground errs both ways, and one bed of five repeats another. Sections 1,
   2 and 7, gap 265, the ADR and Q5 were corrected.
5. **The sign of the pass error depends on the depth that counts as arrived.** Its runs are in section 3.2.
6. **"Limit 3 is met with 1 mm" was false by the plan's arithmetic** on three beds, and at 15 m the setting is worse than v0.7.0
   on several. The verdict of section 3 and the text under Q5 were corrected.
7. **Numbers of section 3.3 did not match the record**, "no rule moves the pools by 5 points" left out first order, and the test
   totals did not add up. All corrected; the totals are explained in section 6.
8. **Four departures from the plan were not listed.** They are items 12 to 15 of section 2.
9. **The refusal of the 1 mm setting rests on 0.2 %.** Now said in section 6.
10. **The sentence under Q5 that option C "cannot be reached by work on the solver's rules alone" said more than section 9**,
    where four mends are not built, and read close to an answer. It was reworded.

It found sound: the solver's files are untouched; every switch replaces a function that the reference step looks up when it is
called, and "plain" equals v0.7.0 throughout the record; the plan was committed before the beds, the beds before the code, and
the refusal of both switches before the held-back run; more than sixty table values match the record; the 246 and 392 % are of
"no fall gain" alone; no forbidden word, run or changed default.

It did not check: that the plan was pushed and not only committed first; the DOIs; where the code comes from; the insides of
"velocity slopes" and "gravity before"; the runs of the 606 tests; anything in two dimensions; the processor times.
