# Evidence for question Q5: what was found

31 December 2026, corrected on 1 January 2027 after a second agent tried to break it (section 10). Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

This page gives the results of the plan in [`L2_EVIDENCE_PLAN.md`](L2_EVIDENCE_PLAN.md), which was committed and pushed before any
of these runs. The numbers are in [`l2_evidence_v0.7.0.json`](l2_evidence_v0.7.0.json), made by
`scripts/runout_l2_evidence.py` (867 runs, 14 minutes of processor time) and `scripts/runout_l2_evidence_report.py`.

**Read this first.**

- AI agents wrote the plan, the programs, the beds and this page. No person has reviewed any of it. No specialist has signed it.
- Every bed is made up. No Langtang arrival or reach was read, computed or used, and no event of the benchmark was run.
- The solver was not changed. No bound, threshold or pre-registered text was changed. The page does not answer Q5.
- This is not blind: the stored errors of all 38 cases were known when the plan was written.
- All errors are in points: per cent of the reference arrival. Plus is late, minus is early. "Nothing" (z) is one point, or the
  uncertainty of the reference where that is larger.
- A verdict holds for the beds that were run, and for nothing else.

## 1. The result in short

| What Q5 asks about | Found |
|---|---|
| The ten at 60 m with an error that "could not be pinned on the fault" | In **seven** (cases 25 to 30, 33) the whole error is no smaller than the fault's part, on the bed of the case. In **one** (31) it is smaller: hidden by 2 points. In **one** (32) the ways of measuring disagree about the sign, so the fault's part is not known. In **one** (34) the answer depends on how wide the place is where an arrival is read. |
| The same at 30 m (twelve cases) | Eight bound the fault on the bed of the case, three of them only because a larger error of the other sign is there too, and in two of those three the ways disagree about the sign by a little. Case 31 is hidden by 3 points, case 24 by 5. Case 32 **cannot be excused**. Case 34 as at 60 m. |
| Do the two parts keep their signs when the bed is varied? | **No.** The part that the control ascribes to the climb is mostly late at 60 m and mostly early at 30 m. It grows with friction, which was tried only up to `mu` 0.02. |
| A pass close to the height the flow can just climb | **Cannot be excused by a number.** On a 20 % slope with the pass at 1.15 of the flow's head the solver is 72 to 77 % early at every cell size from 60 to 7.5 m. |
| The two slab cases | No bound in per cent exists. The bound by volume **holds on a plane** for the slab of the tests and **breaks** on every bed that has a drop next to the slab's edge, at 60 m and at 30 m. |
| The flow that stops | The argument of the plan gives **no bound**: what could still move is far more than an arrival needs. Measured: on the bed of the test nothing below the slope changes in six hours. On four of the six beds built to break it, something does. |
| The second pool | A reference that is deep enough **exists** 105 m downstream of the test's station. There the solver is 40 to 47 % early at 60 m and 27 to 30 % early at 30 m, and almost all of that is the fault. |
| Creep at 30 m | Two of the four ways of counting give 0 cells for the slab of the tests, one gives 1.5, and the one L2 uses today gives 3; a solver without any fault would give 1.5 there and fail it too. |
| A valley with several faults | The errors **do not add up**. In all 12 valleys the whole error at the last station was earlier than the sum of the separate ones, by 2 to 13 points. The checking agent found one valley of its own in which they did add up. |
| Class A, which L2 already takes | In eight cases at each cell size the number L2 holds is smaller than the fault's part by the stored control: the five sills by 4 to 7 points, the three higher drops by 2 to 3. |

"Cannot be excused" was found four times: the pass near the top, case 32 at 30 m, the slab argument on beds with a drop, and the
stopped flow as an argument. These are results, not failures of the work.

## 2. Where this page leaves the plan

Each of these was decided after the plan, and each is a weakness.

1. **The independent scheme cannot be the reference for material at rest.** It has no rule for rest: a slab that friction holds
   spreads in it (by 71 to 1,654 m in half an hour in the sweep), and a held layer creeps 195 m in six hours. So for the slabs, creep
   and the stopped flow "the right answer" is **this solver at 7.5 m and at 3.75 m cells**. That is the same program with the same
   rules on a finer grid. It can show what depends on the cell size. It cannot show a fault that all cell sizes share.
2. **The second pool is read by the rule the stored page uses for channels**: every cell within 120 m of the station, and an arrival
   when four fifths of them are 0.5 m deep. The plan wrote "a mean depth of 0.5 m over 60 m", which is the rule for beds along the grid.
3. **W of section 5.2 is not small.** The plan expected a thin film. The tail of the deposit lies on the steep slope, so W is
   4,300 to 10,800 m² per metre on five of the six beds. Two direct measures were added: the volume that changes place after half an
   hour, and the number of cells that pass 0.5 m for the first time after half an hour.
4. **One bed was added after the plan**: "brink at the front", a drop one and a half cells beyond where the deposit ended.
5. **The valley is shorter than first drawn**: four stretches of 1,200 m with stations 60 m past the end of each, a fall of 2 %,
   and frictions of (`mu` 0.004, `xi` 500) and (0.004, 200). With more friction the flow never left the level floors.
6. **Friction was varied only up to `mu` 0.02** in the sweep of the climbs. Real debris has more.
7. The drop "15 m further up" was meant to show that the reference then arrives too. It does not: 14 m² collect, and 30 are needed.

## 3. Class A: where the number L2 holds is smaller than the fault's part

No new run. From `arrival_effects_v0.7.0.json`: the whole error E, and the fault's part F1 by the stored control.

| Cases | Cells | E | F1 | Hidden by |
|---|---|---|---|---|
| The five sill cases | 60 m | +7.1 | +14.1 | 6.9 |
| | 30 m | +8.8 | +12.8 | 3.9 |
| Drops of 30 m every 600 m | 60 m | -23.6 | -25.5 | 1.9 |
| | 30 m | -14.4 | -15.9 | 1.5 |
| Drops of 60 m every 600 m | 60 m | -43.4 | -46.4 | 3.0 |
| | 30 m | -22.0 | -24.4 | 2.3 |
| Drops of 100 m every 900 m | 60 m | -46.5 | -49.7 | 3.2 |
| | 30 m | -23.6 | -26.2 | 2.6 |

At a sill the flow is late because of the fault and early for another reason, and L2 sees only what is left. This is a flag, not a
verdict. All other class A cases: E is no smaller than F1.

## 4. The ten, taken apart

F1 is the whole error less that of the control. F2 is the same with this solver at 7.5 m (15 m in the channels) in place of the
independent scheme. F3 is the size of the fault, measured in the arrival run itself, put into the independent scheme as speed.
Section 3 of the plan says what each assumes.

| Case | Cells | E | Control | F1 | F2 | F3 | z | Signs disagree | Verdict on the bed of the case |
|---|---|---|---|---|---|---|---|---|---|
| 23 slow slug | 60 m | -16.7 | -4.8 | -11.9 | -14.1 | +0.0 | 1.8 | no | class A; the whole error bounds the fault |
| 23 | 30 m | -7.9 | -10.5 | +2.6 | +0.7 | +0.0 | 1.8 | no | bounds it, but only because the rest is larger and early |
| 25 even 10 % | 60 m | +7.6 | +8.3 | -0.7 | +1.9 | +0.0 | 1.0 | no | the whole error bounds the fault |
| 25 | 30 m | +6.7 | +8.2 | -1.5 | +1.1 | +0.0 | 1.0 | yes | bounds it, but only because the rest is larger and late |
| 26 even 20 % | 60 m | +8.3 | +7.9 | +0.4 | +3.8 | +0.0 | 1.1 | no | the whole error bounds the fault |
| 26 | 30 m | +6.4 | +8.2 | -1.9 | +1.6 | +0.0 | 1.1 | yes | bounds it, but only because the rest is larger and late |
| 27 ramp 60 % | 60 m | +14.7 | +11.8 | +2.9 | +7.5 | +0.0 | 1.1 | no | the whole error bounds the fault |
| 27 | 30 m | +11.7 | +11.9 | -0.2 | +4.5 | -0.5 | 1.1 | no | the whole error bounds the fault |
| 28 ramp 100 % | 60 m | +14.3 | +11.2 | +3.1 | +10.6 | +0.0 | 1.7 | no | the whole error bounds the fault |
| 28 | 30 m | +10.8 | +11.8 | -1.0 | +6.5 | +0.0 | 1.7 | no | the whole error bounds the fault |
| 29 step | 60 m | +8.2 | +9.3 | -1.1 | +4.0 | +0.0 | 4.8 | no | the whole error bounds the fault |
| 29 | 30 m | +7.3 | +8.4 | -1.1 | +4.0 | +0.0 | 4.8 | no | the whole error bounds the fault |
| 30 run-up | 60 m | +10.3 | +9.0 | +1.3 | +2.8 | +5.9 | 1.6 | no | the whole error bounds the fault |
| 30 | 30 m | +7.2 | +7.6 | -0.5 | +1.1 | +2.5 | 1.6 | no | the whole error bounds the fault |
| 31 diagonal run-up | 60 m | -6.3 | -7.4 | +1.1 | +1.5 | +8.4 | 1.6 | no | **hidden by 2.1 points** |
| 31 | 30 m | -2.0 | -2.2 | +0.2 | +0.2 | +5.4 | 1.7 | no | **hidden by 3.4 points** |
| 32 fast cliff | 60 m | -17.6 | -23.7 | +6.1 | -16.6 | +0.0 | 1.0 | yes | bounds it only by the rest; **the sign of the fault's part is not known** |
| 32 | 30 m | -11.2 | -20.3 | +9.0 | -14.8 | +0.0 | 1.0 | yes | **cannot be excused** |

The whole errors agree with the stored ones to a tenth of a point in all 18 rows.

### 4.1 Climbs and run-up along the grid (cases 25 to 30, and 23)

**What the three ways say together.** The fault of cases 25 to 29 is energy that rises from nothing. In the arrival runs of those
cases the energy **does not rise**: it falls by 0.02 to 0.17 %, except on the 60 % ramp at 30 m, where it rises by 0.9 % and moves
the arrival by half a point. So on the beds of these cases the fault that the test catches is not what makes the flow late. What
makes it late is there without any climb as well: the control is 7.6 to 11.9 points late on its own. The climb adds between -1.9
and +3.1 points by the first way and between +1.1 and +10.6 by the second. Each is smaller than the whole error.

**So for these six cases at both cell sizes the whole error bounds the fault's part, on the bed of the case.** At 30 m, for cases
25 and 26, it does so only because the rest is larger and of the other sign, and there the first two ways disagree about the sign
by a little more than z. Case 23 at 30 m likewise.

**F3 assumes that a surplus is spread evenly over the water.** If all of it sat in the front, the front could be faster, and no
number here bounds that.

**Do the parts keep their signs?** No. 21 variants of the bed (slopes of 5 to 100 %, depths of 2.5 to 20 m, speeds of 20 to 60 m/s,
three frictions, five mixtures), at 60 and 30 m:

| | 60 m | 30 m |
|---|---|---|
| E | +3.1 to +17.3, and -1.1 once | +1.9 to +14.7, and -4.8 once |
| The rest (control) | +1.5 to +16.1 | +2.0 to +14.7 |
| F1, the climb's part | -3.4 to +8.6; late in 15 of 20 | -8.3 to +1.3; early in 14 of 20 |
| Outcome "adds" | 20 | 14 |
| Outcome "bounded only by the rest" | 0 | 6 |
| Outcome "hidden" | 0 | 0 |
| No arrival in solver and reference alike | 1 | 1 |

- **With friction the climb's part grows**: at 60 m, +4.0, +4.7 and +8.6 points for `mu` 0.005, 0.01 and 0.02, where it is +0.4
  without friction. It stayed below the whole error (+10.5 at `mu` 0.02). Nothing above `mu` 0.02 was tried.
- In the steepest, thinnest, fastest variant (100 %, 2.5 m, 60 m/s) F1 is -8.3 at 30 m where E is -4.8. The reference there is
  known to 5 points only, so by the rule of the plan this is not "hidden". It is the closest the sweep came.
- **The verdict holds for**: a release 900 m long, a pass at half the flow's head, slopes of 5 to 100 %, depths of 2.5 to 20 m,
  speeds of 20 to 60 m/s, `mu` up to 0.02, on a bed along the grid. **Just beside that range it breaks**: see section 10 for a
  higher pass, more friction and a short release.
- On the 60 and 100 % variants with friction the reference is known to 5 to 9 points only, so nothing smaller than that could
  have been found hidden there.

**Close to the top it cannot be excused by a number.** The pass was put at 1.05, 1.1 and 1.15 of the head that the flow brings.
The reference arrives in all nine, at 3.75, 7.5 and 1.875 m cells. On the 20 % slope it is itself poorly known: its three
arrivals span 9 % at 1.05, 16 % at 1.1 (81 to 94 s) and 8 % at 1.15 (312 to 337 s). So the 1.1 row of that slope lies within
what the reference can tell, and the 1.15 row does not.

| Bed | Pass at | 60 m | 30 m | 15 m | 7.5 m |
|---|---|---|---|---|---|
| Even 10 % (case 25) | 1.05 | +5.6 | +1.6 | -1.9 | -3.8 |
| | 1.1 | +3.3 | -0.9 | -4.6 | -6.7 |
| | 1.15 | -1.4 | -6.4 | -10.3 | -12.5 |
| Even 20 % (case 26) | 1.05 | +3.3 | -4.0 | -7.6 | -9.9 |
| | 1.1 | -5.9 | -13.4 | -16.8 | -19.3 |
| | 1.15 | **-71.8** | **-75.0** | **-76.2** | **-77.0** |
| Run-up (case 30) | 1.05 | +8.0 | +2.3 | -1.8 | -4.1 |
| | 1.1 | +6.1 | +0.3 | -3.9 | -6.2 |
| | 1.15 | +3.2 | -2.9 | -7.2 | -9.7 |

Three things follow. The error **grows as the cells shrink**, so a finer grid does not cure it. With `cos(theta)` set to 1 the
numbers move by less than 3 points, so the cosine is not the cause. And the small late error at 60 m near the top is two errors
that cancel: the front's own lateness and an early error that is larger on fine cells. The stored runs show that at 1.2 of the
head the solver arrives where the reference never does. **So: where a pass is higher than the flow's head, an arrival of the solver
beyond it cannot be trusted, and no per cent bounds the error.** Between half the head and 1.05 this page ran nothing; the
checking agent did, and found the whole error hiding the fault's part from 0.95 of the head at 30 m (section 10).

### 4.2 Channels that are not along the grid (cases 31 and 32)

**Case 31, run-up along a diagonal channel: hidden.** The centre of mass reaches 86 % of the velocity head at 60 m and 91 % at
30 m. A flow that climbs that much less, in the independent scheme, arrives 8.4 and 5.4 points **late**. The solver is 6.3 and 2.0
points **early**, because the channel without any climb is early as well (7.4 and 2.2). The control and the finer grid see almost
none of this (F1 and F2 between +0.2 and +1.5), because the flow is early with and without the climb. By the rule of the plan the
largest of the three counts. On slopes of 5, 10 and 20 %, by the control alone, F1 is +0.4 to +2.4 at 60 m and +0.2 to +1.3 at 30 m.

**Case 32, fast flow over a cliff in a staircase: cannot be excused at 30 m, not known at 60 m.** By the control (`cos(theta)` = 1)
the fault makes the flow 6 to 9 points **late**. By the finer grid it makes it 15 to 17 points **early**. The energy did not rise
in the arrival run at all. The reference is itself known to 40 % only. In the sweep, by the control, F1 is larger than E at 30 m
with treads of 4 cells (E -8.5, F1 +9.8) and with 10 m of depth (E -2.8, F1 +8.8). With treads of 8 cells the control and the case
are the same to a tenth of a point.

### 4.3 Noise (case 33): the whole error bounds the fault

Noise of 0.02 to 1 m on the flow that changes from cell to cell, five draws at Froude number 1.0 and two each at 0.6 and 1.2:
the arrival moved by **0.3 point at most at 60 m
and 0.4 at 30 m**. The 8.7 and 3.2 points of the case are the front's own. With `mu` 0.005 and `xi` 1000 the flow did not reach
the station at all, with noise or without, so friction was not tested. Long waves and a bump at the front move the arrival by more, in the reference as well (section 10).

### 4.4 Surge into still water (case 34): it depends on the width of the place

The largest shift of an arrival from rounding in the bed, over five beds and three sizes of the rounding:

| Width of the station | 60 m cells | 30 m cells |
|---|---|---|
| One cell | 15.7 | 61.4 |
| 60 m | 15.7 | 30.3 |
| 120 m | 7.8 | 3.8 |
| 240 m | 4.5 | 5.6 |

The whole error of the case is +6.7 at 60 m and +2.7 at 30 m. So at stations of one cell or of 60 m the fault's effect at a single
place is **larger than the whole error: cannot be excused at those widths**. From 120 m on it is within a point on the planes of
20 and 34 % with 1 or 2 m of still water, and not on the plane of 10 % (7.8 points at 60 m cells) nor with 0.5 m of still water.
No width was found from which it holds on every bed. At most 7 % of the places move by more than a point. How the ensemble reads
an arrival is not decided here.

### 4.5 The first pool at 30 m (case 24): hidden, and the sign depends on where the grid lies

| Place of the grid | E | Control | F1 | Against the test's own reference | F2 |
|---|---|---|---|---|---|
| 0 (the test) | +0.0 | -4.6 | +4.6 | -3.3 | +1.5 |
| 0.25 | -4.9 | -4.4 | -0.5 | -8.0 | -3.4 |
| 0.5 | -7.3 | -5.0 | -2.3 | -10.4 | -5.2 |
| 0.75 | -1.2 | -4.0 | +2.8 | -4.5 | -0.2 |

At the test's place two errors of 4.6 points cancel to nothing. A quarter of a cell away the whole error is 5 to 7 points early.
By the test's own rule (0.3 m in any cell) the four places are 2.1, 7.1, 9.4 and 4.0 % early against the test's own reference: **within
the test's 10 % at all four, so "not missed at 30 m" is the honest description**, by a margin of 0.6 point. At 60 m the same case
is 34 to 47 % early and is class A.

## 5. The three without an arrival

### 5.1 Slab edges (cases 35 and 36)

Step by step, as the plan has it.

1. *The fault acts only where a face is steeper than friction holds.* Held: nine layers at 0.5, 0.95 and 0.99 of the friction slope
   (`mu` 0.1, 0.3, 0.5) moved **0 cells** at 60, 30 and 15 m.
2. *It ends.* Held on every plane: in all 22 slabs nothing changed between half an hour and six hours. **Not held on the beds with a
   drop**: there the depth still changed by 0.3 to 7 mm in the second half hour. The checking agent found a plane on which it fails too:
   a slope of 29.9 % under `mu` 0.3 (section 10).
3. *The volume V that the fault puts beyond the right edge.* On a plane, against this solver at 7.5 and 3.75 m:

| Face | V at 60 m cells, m² per metre | V at 30 m cells |
|---|---|---|
| 2 m | 0 to 12 | 0 to 2 |
| 5 m (the tests: 20 %, `mu` 0.3) | 0 | 9 |
| 5 m, other slopes and `mu` 0.15 | 0 to 26 | 0 to 4 |
| 10 m | 0 to **34** | 0 to 20 |
| 20 m | 0 to **80** | 0 to 25 |
| 40 m | 0 to **66** | 0 to 2 |

   V does not grow steadily with the face. It depends on how the right slump happens to sit in the cells.
4. *Below 30 m² no arrival is possible, whatever the ground below.* **Broken.** See the beds below.
5. *No bound in per cent exists* where an arrival is made that should not be. That stands.
6. *A flow that crosses the slumped edge.* A surge of 10 m reached the two stations between 2.4 % sooner and 0.6 % later over
   the solver's own slump than over the right one; a surge of 5 m reached only the first. A surge of 2 m reached neither station
   in any run. The whole error of those runs against 7.5 m cells is -2 to +31 %, which is the front's own and not the slab's.

**Beds built to break it.** A drop of 50 m with a trough at its foot, placed where the right slump ends. What collects in the
trough, in m² per metre; 30 is an arrival:

| Bed | This solver at 7.5 m | At 60 m | At 30 m |
|---|---|---|---|
| The slab of the tests | 0.3 | **124** | **65** |
| Drop 15 m further up | 14 | **150** | **62** |
| Slope of 29 % | 0.9 | **67 to 72** | 14 to 15 |
| Four slabs in a row | 0.3 | **124** | **65** |
| Face of 20 m | 0.9 | **66 to 72** | 5 |
| Two dimensions, funnel from 480 to 120 m | 0.7 | 0 | **33** |

On a plane at 60 m the slab of the tests does not move at all, and V is 0. With a drop 45 m below its edge it puts 124 m² into the
trough. The reason is that a coarse cell holds the slab's edge and the top of the drop together, so the face the solver sees is
much higher than 5 m. **The bound of step 4 therefore holds only where the ground is a plane for some cells beyond the slab.** How
many cells was not measured. The funnel breaks it at 30 m as the plan expected, and not at 60 m.

**Verdict for cases 35 and 36.** On a plane, for a face of 5 m or less: the fault moves less than an arrival needs, at both cell
sizes (26 m² at most in the sweep, and 27.1 on the 78 planes the checking agent tried, which is close to 30). For faces of 10 m and more at 60 m, and for any slab with a drop within about a cell
of its edge at either cell size: **cannot be excused**. An arrival appears where the fine grids have none, and no per cent bounds it.

### 5.2 The flow that stops (case 37)

1. *The fault starts after the front has stopped.* Held on all 21 runs (seven beds, three cell sizes): below the foot of the
   slope the fastest cell has speed exactly 0 at every time looked at, from half an hour to six hours. What still moves is on the steep slope.
2. *The deposit below the slope does not change.* "Below" is counted from two cells past the foot, which leaves out the wedge
   at the foot itself. Held, value for value, on the bed of the test, with the brink at the foot and with
   the release of 60 m, at 90, 60 and 30 m. **Not held** on four beds:

| Bed | Cells | Largest change below the foot, half an hour to six hours |
|---|---|---|
| Steep slope 9 km long | 90, 60, 30 m | 1.55, 0.79, 0.52 m |
| `mu` 0.055 | 90, 60, 30 m | 0.10, 0.07, 0.04 m |
| Hollow | 60 m only | 0.72 m |
| Brink at the front | 60 m, 30 m | 0.0007 m, and less than 0.00005 m |

   On the long slope the flow was still running at 3.2 m/s after half an hour, so half an hour was too short there, and part of
   that change is flow that had simply not finished. How much is the fault cannot be said: there is no reference for material at rest.
3. *What can still move, W.* 4,300 to 10,800 m² per metre on five beds (the test's own among them), 45 with the brink at the foot, 270 to 660 with `mu` 0.055.
4. and 5. **W is above 30 m² on every bed, so by the plan's own rule no bound exists.**

What was measured in its place:

- **Volume that changes place after half an hour**: 32, 22 and 9 m² per metre at 90, 60 and 30 m on the bed of the test. The first
  is just above what an arrival needs. Up to 738 m² on the long slope.
- **Ground that passes 0.5 m for the first time after half an hour**: none in 20 of 21 runs. One cell, on the long slope at 30 m
  cells, on the steep part above the foot.
- **The slow cell of the test**: 0.4 m/s at half an hour in a film 2 cm deep, 0.6 mm/s at one hour, 0.1 mm/s at four hours, 0 by
  six. It decays.

**Verdict for case 37.** On the bed of the test, with the brink at the foot and with the larger release, the fault changed no
arrival and nothing from two cells below the slope in six hours. The checking agent moved the foot by a quarter of a cell and
made the release 45 m longer, and at 90 m cells the deposit then changed by about 1 m (section 10). As a bound it **cannot be excused**: the argument needs a small W and W is not small, and on beds with a long
slope, with friction that barely holds, or with a hollow, the deposit did change.

### 5.3 What these arguments are worth

A chain of steps written and checked by AI agents, on beds the same agents made up, with the solver on a finer grid as the only
reference for material at rest. That is weaker than a proof and weaker than a specialist's signature.

## 6. The second pool (case 38): a reference exists

At the test's station (3,060 m along the channel) the reference never arrives by the rule of the page, at 3.75 or at 7.5 m: within
120 m of it the shallowest place never gets deeper than 0.24 m. The candidates, in the order of the plan, read from the reference alone:

| Station | Reference at 3.75 m | At 7.5 m | Counts |
|---|---|---|---|
| The test's station | none | none | no |
| **Hollow downstream, 3,164.5 m** | 1,502 s | 1,500 s | **yes, taken** |
| Hollow upstream, 2,764.5 m | 802 s | 797 s | yes |
| 1 to 4 wavelengths upstream | 820, 382, 187, 68 s | 838, 380, 190, 68 s | yes |

The floor, the channel, the water and the friction are those of the test. Only the place where the arrival is read moved, by
105 m. At the station taken, over the four places of the grid:

| Cells | E | Control | F1 | The same floor along the grid |
|---|---|---|---|---|
| 60 m | -40.4 to -47.1 | -8.0 | -32.5 to -39.2 | -46.1 |
| 30 m | -27.0 to -30.1 | -4.6 | -22.4 to -25.5 | -25.0 |

**So the case has a number, and it is carried: the whole error bounds the fault's part and nearly all of it is the fault.** That
the same floor along the grid is as early shows it is the pools and not the diagonal. At the other stations that count E is
-4 to -40 at 60 m and +4 to -27 at 30 m; the error grows downstream, pool by pool. By the test's own rule at the test's own
station the solver is 33 to 41 % early at 60 m and 21 to 25 % at 30 m. This is not blind: the solver's arrival at the test's
station was known before the stations were chosen, though the stations were chosen from the reference. **The number depends on
the reading of the plan.** The plan says "nearest, upstream and downstream". The program took the nearer hollow, downstream. Had it
taken the upstream one first, as the sentence names them, E would be -23 to -32 at 60 m and -12 to -17 at 30 m: about half.

## 7. Creep: what each way of counting gives and lets through

Cells travelled in six hours. Slabs on a 20 % slope with `mu` 0.3.

| Reading | 60 m | 30 m | 15 m | A solver without fault | What it would let through |
|---|---|---|---|---|---|
| 1. A layer that friction holds, from the start | 0 | 0 | 0 | 0 | Any slumping of a steep edge, right or wrong. It would have caught the old fault, a held layer that slides. |
| 2. The slab, from the start (**L2 today**) | 0, 0, 3, 4 | 0, **3**, 4, 6 | 2, 4, 6, 13 | 0.4 to 3.3; 0.8 to 6.5; 1.5 to 13 | Nothing more than today. But it fails a solver that is exactly right, and fails harder the finer the cells. |
| 3. The slab, from half an hour on | 0 | 0 | 0 | 0 | A slump of any length that ends within half an hour, so also the 124 m² of section 5.1. It would catch a slab that never rests. |
| 4. The slab, beyond the right slump | -0.8 to 1.5 | -0.8 to **1.5** | 0 to 1 | 0 | A slump up to one cell too long. It needs a finer run of the same solver as its reference. |

The four numbers in each cell of rows 2 and 4 are for faces of 2, 5, 10 and 20 m; bold is the slab of the tests. A held layer that
a small flow runs into did not creep either: 0 cells at all three cell sizes.

By reading 2 the criterion is **not met at 30 m** (3 cells) and is **met at 60 m only for faces up to 5 m**. By reading 4 it is not
met at 30 m for the 5 m slab (1.5 cells) nor at 60 m for the 10 m slab (1.5), and it is exactly one cell, which is not less than
one, for the 10 m slab at 30 m and the 5 m slab at 15 m. By readings 1 and 3 it is met on every body of this page. On two bodies
of the checking agent it is not what it seems: coarse cells hold a layer 5 % steeper than friction holds, which readings 1 and 3
pass, and a slab on a slope where friction barely holds still travels 4 cells after half an hour, which reading 3 fails and a
solver without fault would fail as well (section 10). The page does not choose. That is the owner's, in Q5.

## 8. A valley with several faults: the errors do not add up

A made-up valley along the grid: a release, then four stretches of 1,200 m, each falling 24 m: drops (D), a sill (S), pools (P) and
an even slope (E). Three orders, two frictions, 60 and 30 m cells. At the last station:

| Order, friction | Cells | Whole error | Sum of the stretches alone | Whole less sum |
|---|---|---|---|---|
| D S P E, low | 60 m | -14.2 | -5.3 | -8.9 |
| | 30 m | -6.1 | -1.6 | -4.5 |
| P D E S, low | 60 m | -11.4 | -6.8 | -4.7 |
| | 30 m | -4.4 | -2.0 | -2.4 |
| S E D P, low | 60 m | -10.8 | -6.9 | -3.9 |
| | 30 m | -4.5 | -2.2 | -2.3 |
| D S P E, high | 60 m | -20.0 | -7.4 | -12.6 |
| | 30 m | -9.5 | -3.1 | -6.4 |
| P D E S, high | 60 m | -14.9 | -8.7 | -6.2 |
| | 30 m | -6.1 | -3.2 | -2.9 |
| S E D P, high | 60 m | -13.9 | -8.3 | -5.6 |
| | 30 m | -5.9 | -3.4 | -2.5 |

- **In none of the 12 do the errors add up** within the 2 points the plan set. At the last station the whole is always **earlier**
  than the sum, by 2.3 to 12.6 points; at two stations on the way it is later, by less than a point. One fault leaves the flow in a state in which the next does more.
- **Every whole error at the last station is early**, 4 to 20 %. At the first station it can be a little late. The sill, which is late in its own test, is early here.
- The order matters: the same three stretches give -10.8 to -14.2 at 60 m with low friction.
- **In a channel two cells wide at 45 degrees** the same valleys are 18 to 31 % early at 60 m. At 30 m they are 6 to 16 % early in
  five of six, and 1 % in the sixth. The even valley alone is 4 and 13 % early there at 60 m.

This is one valley that the measuring agent chose. Its sign is not the sign of any real valley. It shows that separate errors
cannot be summed to bound the whole, and that on this valley the whole leaned early. A model that is early warns too soon and not
too late, but it is wrong all the same, and a real valley may lean the other way. It cannot show that errors cancel where it matters.

## 9. What is not shown

- Nothing here was compared with a real flow, with another program, or with a measurement.
- Nothing here says anything about the stored ensemble, which is from solver v0.2.0.
- The reference for material at rest is this solver on a finer grid.
- Friction in the climbs only up to `mu` 0.02. Noise with friction: no arrival, so no test.
- Between half the head and 1.05 of it no pass was run. How many plane cells a slab needs below its edge was not measured.
- Every "holds" is for the beds listed. A bed that breaks a bound may exist that nobody here thought of; one more agent was
  asked to look for such beds, and what it found is in section 10.
- A rule loosened after its failures were seen is weaker than one fixed before.

## 10. The attempt to break it

One fresh agent was given the plan, the diff and the rules, and nothing else. It ran beds of its own for about 18 minutes of
processor time, with the unchanged solver, and changed no file. **Its runs were not repeated by the agent that wrote this page.**
Its scripts were not committed. It checked more than 60 numbers of this page against the record and found the errors that are
now corrected above: two counts in section 1, three ranges in sections 5.1 and 7, the count of runs in 5.2, and the draws in 4.3.

**What it broke.**

| Claim | Its bed | What it found |
|---|---|---|
| The climbs: the whole error bounds the fault (4.1) | 20 % slope, 5 m, 40 m/s, pass at 0.6 to 1.0 of the head | At 30 m the climb's part by the control grows from -2.4 to -8.6 points while E falls from +6.1 to -0.4. **Hidden by 5.2 points at 0.95 of the head and by 8.2 at 1.0.** At 60 m, and on a 10 % slope, nothing is hidden. |
| The same | `mu` 0.05, 10 m deep, pass at half the head | At 60 m the solver **never arrives**; the reference does, at 58 to 61 s. At 30 m E is +25.2. With `mu` 0.03 and 0.04, E is +13.7 and +18.5 at 60 m. |
| The same | a release 60 m long instead of 900 | The solver arrives at every cell size, with or without the climb; **the reference never does**. The two programs differ by a factor of 2 to 3 in the depth of a short slug after 1.5 km, and finer cells drive them apart. Which is right is not known. Every whole error on this page rests on that reference. |
| Noise moves the arrival by 0.4 point at most (4.3) | long waves, a bump or a dip at the front | 1 to 3.6 points in the solver. Most of it is real: the reference moves too. Solver less reference is up to 2.2 points at 60 m and 1.5 at 30 m, less than the whole error of the case. |
| The same | noise of 0.5 m in the bed | The reference is 14 points later, the solver 3 to 6: coarse cells smooth the roughness away. |
| Nothing below the slope changes on the bed of the test (5.2) | the foot moved by 22.5 m; or the release 45 m longer; 90 m cells | A cell below the foot changes by 1.1 m between half an hour and six hours, and 130 to 234 m² change place. At 60 and 30 m nothing changes. No cell newly passed 0.5 m in any of its 39 runs. |
| "It ends" (5.1, step 2) and reading 3 of creep | 5 m slab on 29.9 % with `mu` 0.3 | At 30 m the front travels 4 cells after half an hour, at 15 m 3 cells. On 29.5 % nothing moves after half an hour. |
| Readings 1 and 3 of creep let nothing wrong through | a layer at 1.05 of the friction slope | 0 cells at 60 and 30 m, 2 cells at 15 m: the coarse grids hold what friction should not. |
| The errors do not add up (8) | a valley with the even stretch first, then pools and a sill | Whole -7.4, sum -6.8 at 60 m; -1.4 and -1.1 at 30 m. **They add up there.** |

**What held on its beds.**

- The slab of the tests on a plane: 78 beds (the slab shifted against the cells, other lengths, frictions and slopes, two slabs
  side by side, a sloping top). The largest volume beyond the right edge was 27.1 m², against the 30 an arrival needs.
- Two climbs in a row, and a climb followed by a descent: nothing hidden.
- Four more valleys of its own: the whole was never later than the sum at the last station.
- The choice of the station for the second pool follows the program's reading of the plan (see section 6 for the other reading).

**What this changes.** The verdict "the whole error bounds the fault" for cases 25 to 30 holds on the bed of each case and not
far from it: a higher pass at 30 m, friction of 0.05 at 60 m, or a short release end it. The statement about the stopped flow
holds at 60 and 30 m on the beds tried, and not at 90 m. The statement that errors do not add up is "not in general", not "never".
The bound for the slab on a plane stood, by 3 m².

**What the agent did not check:** cases 31, 32 and 34 and the first pool beyond the arithmetic; any bed in two dimensions; any slab
beside a drop; the second and third way of measuring on its own beds; the ADR and the tests.
