# Can a runout forecast carry the error of its own solver?

Written on 1 January 2027 by an AI agent (Claude), by the plan `NOT_BEFORE_PLAN.md`, which was
committed and pushed before anything here was counted. A second AI agent, which had no part in the
work, tried to refute the result; what it found is in section 9. **No person has reviewed any of
it, and no specialist has seen it.** About ten minutes.

> Every bed is made up. Nothing was run on real ground or on any bed of the Langtang corridor, and
> no Langtang arrival or reach was read or written. `solver.py`, `solver_kernel.py`, `params.py`,
> every contract, every registered plan and what a forecast says today are as they were. What was
> built, `src/serac/models/runout/not_before.py`, is used by nothing. It is **NOT r.avaflow**: the solver is `serac-swe-voellmy` v0.7.0. The stored
> ensemble is from solver v0.2.0 and plays no part here.

## 1. The answer

1. **No statement about time held. On every kind of ground that was tried, a "not before" time
   with a measured allowance was too late somewhere, or no time could be given.**
2. **Today's early bound is not an earliest time, and on these valleys it was usually too late.**
   The raw arrival of a run at 60 or 30 m cells was later than the run on much finer cells at 60
   to 75 % of the stations along the grid, by 1 to 2 % in the median, and at 93 to 97 % of the
   stations in narrow valleys across the grid, by 13 to 18 % in the median. Behind a pass it was
   up to 91 % late. In wider valleys at 60 m cells it was mostly early (1 late of 12).
3. **Along the grid, on a bed that is uniform across and has no pass, the first count found no
   time too late: 312 times at each cell size, on 29 valleys. The second agent then built beds of
   that kind on which it is too late.** Where a flow only just crosses a sill of 7 to 13 m, the
   coarse run crosses late or not at all. The time was up to 5 times the reference arrival at
   60 m cells and up to twice at 30 m. On two valleys made of the plan's own shapes, with every
   number inside the ranges of the plan's generator and only the depth of the release chosen to fail, it
   was 1.5 to 7 % too late. Adding the allowances failed on the sills at the limit and not on those two.
4. **Across the grid it was refuted as well:** in a gentle V at 45 degrees at 30 m cells (2 of 20,
   up to 4 % late), and in narrow valleys at 45 degrees at 60 m cells (2 of 13, up to 7 % late).
5. **Behind a pass nothing can be said, and that is most of the hard ground.** The rules give no
   time wherever the floor rises by more than 12 m within 1,200 m. More than half of the stations
   of the strips lay behind one. There the raw time was up to 91 % late, the solver arrived 11
   times where the reference never did, and 7 times it never arrived where the reference did.
6. **In narrow valleys the statement is mostly "no time can be given":** three quarters of the
   stations across the grid, and more than half along it.
7. **A band with a latest time fails on its late end too.** A drop of 69 m with high friction
   made the solver 52 to 69 % early, more than any row of the table (46 %). The largest error that
   somebody happened to build is not a bound, on either side.
8. **One allowance for every path, without a look at the ground, is useless and still fails.** It
   gives away half to three quarters of the time, and was too late in a narrow valley and at the
   sills at the limit.
9. **What is left is the label, and the reason for it place by place.** Section 8 says what a
   forecast must say instead. Nothing here touches the label `unqualified`: every reference is a
   run of equations on finer cells, and none is a measured flow.

## 2. What was done

| Step | Where |
|---|---|
| Every measured error of solver 0.7.0 in an arrival, in one table rebuilt from the stored records | `SOLVER_ERRORS.md`, `solver_errors_v0.7.0.json`, `scripts/runout_solver_errors.py` |
| The plan: statements, what refutes each, rules for reading the ground, how the result is read | `NOT_BEFORE_PLAN.md` |
| The statements as functions | `src/serac/models/runout/not_before.py` |
| 52 valleys that the table has not seen, drawn by a seeded generator; 496 runs, 22 processor minutes | `scripts/runout_not_before.py`, `not_before_v0.7.0.json` |
| The beds that the second agent built, run again by the first | `scripts/runout_not_before_refuted.py`, `not_before_refuted_v0.7.0.json` |

The order can be checked in the history of the branch: table, plan, functions and test program,
then the first count, then the second agent's findings. One fault was mended between the program
and the first count: the report looked for the runs across the grid under a wrong name and
stopped. **A second fault was in the first count itself:** for reaches across the grid the
program also took the table's rows for gorges, which section 4 of the plan does not name. That
made the allowance larger and hid two times that are too late. The second agent found it. The
tables below are counted with the plan's own list; section 9 has what the first count said.

## 3. What the table showed before the test

`SOLVER_ERRORS.md` has 131 rows. Three things mattered.

- **For "not before", late is the dangerous side.** Where the solver is early, its time is before
  the true one and the statement holds. The early faults (drops, pools, passes crossed too soon)
  only make the time earlier than it need be. The late ones make it false.
- **The solver is late in more places than was listed.** Valleys with several features along the
  grid up to 19 % at 60 m and 14 % at 30 m; sills 7 to 9 %; staircases 8 to 24 %; side branches 16
  to 58 %; V shapes across the grid 27 % to 3.7 times, or never; channels between low banks 24 to
  89 %; gorges never.
- **Never tested:** any real ground, a bend, a direction that changes along the path, narrow
  reaches together with drops or pools, a confluence, a path longer than 5 km, a release that
  falls from a flank, real elevation data. The list is at the end of `SOLVER_ERRORS.md`.

## 4. The statements

`t` is the forecast's early bound; in the test it is the arrival of one run. `L` is the largest
late error that the table holds for the kinds of ground found on the path, at the run's cells.

| | Statement | Rule |
|---|---|---|
| S0 | nothing beyond a label (today) | `t` as it is |
| S1-max | "not before T" | `T = t / (1 + L)`, `L` the largest of the kinds found |
| S1-sum | "not before T" | the same with the `L` of the kinds added |
| S1-flat | for comparison | one `L` for every path: the largest of the whole table |
| S2 | a band | S1 below, and `t / (1 - E)` above, `E` the early allowance |
| S3 | "no time can be given here", with the reason | where the table has no allowance |

The ground is read from the cells of the run itself: drops, rises (a pool or sill up to 12 m, a
pass above), the direction to the grid, the width 10 m above the floor in cells, low banks, a steep
start. No allowance, and so S3, for a pass, for a steep start, where the solver never arrived in
the table, and where the table has fewer than five runs.

## 5. The count

A station counts when the reference arrives and moves by less than 5 % between its two cell
sizes. "Too late" is later than the reference by more than that movement; the strict count is in
the record. `T / ref` is 1 when the time is exact and 0 when it says "now".

**S1-max, the "not before" time:**

| Ground | Cells | Stations counted | Time given | No time | Too late | Median `T / ref` | Latest |
|---|---|---|---|---|---|---|---|
| along the grid, no pass | 60 | 336 | 312 | 24 | **0** | 0.85 | 0.94 |
| along the grid, no pass | 30 | 336 | 312 | 24 | **0** | 0.88 | 0.96 |
| along the grid, with a pass | 60 | 356 | 0 | 356 | n/a | n/a | n/a |
| along the grid, with a pass | 30 | 357 | 0 | 357 | n/a | n/a | n/a |
| valley with sides, along the grid, narrow | 60 | 24 | 11 | 13 | 0 | 0.55 | 0.60 |
| valley with sides, along the grid, narrow | 30 | 16 | 2 | 14 | 0 | 0.71 | 0.71 |
| valley with sides, along the grid, medium | 60 | 6 | 3 | 3 | 0 | 0.47 | 0.48 |
| valley with sides, along the grid, medium | 30 | 11 | 0 | 11 | n/a | n/a | n/a |
| valley with sides, along the grid, wide | 30 | 3 | 3 | 0 | 0 | 0.88 | 0.90 |
| across the grid, narrow | 60 | 46 | 13 | 33 | **2** | 0.94 | **1.07** |
| across the grid, narrow | 30 | 32 | 8 | 24 | 0 | 0.89 | 1.00 |
| across the grid, medium | 60 | 12 | 6 | 6 | 0 | 0.82 | 0.83 |
| across the grid, medium | 30 | 22 | 20 | 2 | **2** | 0.83 | **1.04** |
| across the grid, wide | 30 | 6 | 6 | 0 | 0 | 0.89 | 0.93 |

**The others, over the same stations:**

| Ground | Cells | S0 too late | S1-sum too late | S1-sum median | S1-flat too late | S1-flat median |
|---|---|---|---|---|---|---|
| along the grid, no pass | 60 | 200 of 336 | 0 of 312 | 0.77 | 0 | 0.49 |
| along the grid, no pass | 30 | 235 of 336 | 0 of 312 | 0.79 | 0 | 0.27 |
| along the grid, with a pass | 60 | 258 of 356 | no time | n/a | 0 | 0.50 |
| along the grid, with a pass | 30 | 269 of 357 | no time | n/a | 0 | 0.28 |
| across the grid, narrow | 60 | 43 of 46 | **1** of 13 | 0.88 | **4** | 0.57 |
| across the grid, narrow | 30 | 31 of 32 | 0 of 8 | 0.74 | 0 | 0.31 |
| across the grid, medium | 60 | 1 of 12 | 0 of 6 | 0.76 | 0 | 0.48 |
| across the grid, medium | 30 | 18 of 22 | 0 of 20 | 0.74 | 0 | 0.29 |

**Stations that did not count.** Along the grid the reference never arrived at 192 station runs,
nearly all behind a pass; at 11 of them the solver arrived all the same, and at 7 others the
solver never arrived though the reference did. Across the grid the reference moved by 5 % or more
at 36 station runs in narrow valleys, and the solver never arrived at 2.

**S2, the band.** Along the grid without a pass the reference came after the upper end at 13 of
312 stations at 60 m and 12 at 30 m, all but one in one valley (`strip 18`: drops of 69 m,
`mu` 0.031, `xi` 342 m/s²). With the allowances added, the band had no latest time at 149 of 312
stations at 60 m, and at 30 m the reference was still after it at 8. Where a band was given, its
upper end was 1.5 to 2.2 times its lower end in the median at 30 m and 2.2 to 4.1 times at 60 m.

**The beds of the second agent** (`not_before_refuted_v0.7.0.json`). Each is a strip along the
grid without a pass, and each was built to fail: the depth of the release was moved until the flow just
crosses the sill. Four grid places and two stations each.

| Bed | Cells | Counted | S1-max too late | Latest `T / ref` | S1-sum too late | Solver never arrives, reference does |
|---|---|---|---|---|---|---|
| sill of 7 m, fall 0.5 %, depth 34.4 m | 60 | 3 | 3 | **5.02** | 3 | 5 |
| the same | 30 | 4 | 4 | 1.34 | 4 | 4 |
| sill of 7 m, fall 0.5 %, depth 36.1 m | 60 | 8 | 8 | 1.43 | 5 | 0 |
| sill of 10 m, fall 2 %, depth 46.4 m | 60 | 0 | n/a | n/a | n/a | 8 |
| the same | 30 | 8 | 4 | **1.96** | 4 | 0 |
| sill of 10 m, fall 2 %, depth 48.7 m | 60 | 8 | 4 | 1.29 | 4 | 0 |
| the plan's shapes, sill of 13 m, depth 75.3 m | 60 | 7 | 2 | 1.06 | 0 | 1 |
| the plan's shapes, sill of 13 m, depth 76 m | 60 | 8 | 2 | 1.07 | 0 | 0 |
| the same | 30 | 6 | 1 | 1.01 | 0 | 2 |
| the plan's shapes, sill of 12 m, depth 59.7 m | 30 | 6 | 1 | 1.04 | 0 | 2 |

Rows without a time that is too late are left out; the record has all 14. A fall of 0.5 % is outside the plan's range of 2 to 10 %. The beds with a fall of 2 % have their
fall, friction, depth and sill height inside the ranges, and a sill of another shape. The last
three are inside in everything. The second agent also ran the solver itself at 15 and 7.5 m on
the sills at the limit: its arrival falls towards the reference from the late side, so the lateness is
not made by the independent scheme. By its report this happens within about 5 to 10 % of the
depth at which the flow just crosses; 206 valleys that it searched by hill-climbing inside the ranges, without
that search of the depth, gave no time above 0.94 of the reference. That search is its own and was not run
again here.

## 6. How the result reads by the rules fixed beforehand

One station that is too late refutes the statement for its class.

| Class | 60 m | 30 m |
|---|---|---|
| along the grid without a pass | S1-max and S1-sum **refuted** by the second agent's beds; 0 of 312 in the first count | S1-max and S1-sum **refuted** the same way; 0 of 312 in the first count |
| along the grid with a pass | **S3 always**: no statement | the same |
| across the grid, wide | no valley of the test was wide at 60 m | 6 stations: too few to say anything |
| across the grid, medium | 6 stations with a time: too few | S1-max **refuted** (2 of 20); S1-sum not refuted on 20 |
| across the grid, narrow | S1-max **refuted** (2 of 13) and S1-sum (1 of 13); S3 at 72 %: of little use | S3 at 75 %: of little use |
| valley with sides along the grid (not a class of the plan) | S3 at more than half, or `T / ref` about a half: of little use | S3 at 25 of 30 |

S2 is refuted on both ends. S1-flat is of little use everywhere (median at or below 0.5 at 60 m,
below 0.3 at 30 m) and refuted at 60 m in narrow valleys and at the sills at the limit. S0 is what it
says it is: a time of the simulator.

## 7. What the test cannot show, and what it found about the rules

- **The reference across the grid is this solver.** It is not converged in V shapes (gap 208)
  and weakens the drive between steep sides (gap 271). If it is late, a time that looks right is
  too late and the test cannot see it. So for ground between steep sides the test could refute S1
  and did; it could not have supported it.
- **One run stands for a forecast.** A forecast's early bound is the k-th earliest of many runs
  with other parameters. Nothing here tests that bound.
- **No valley is longer than 8 km,** none bends, none has a side branch, and none is real.
- **The coarse ground does not show the valley.** On 60 m cells a V with sides of 1.0 reads as
  40 to 80 m wide where it is 20 m, and a smooth valley across the grid reads as having drops,
  pools and even a pass, because its lowest line is a staircase with pits. That is the ground the
  solver runs on, so the reading is not wrong; but the classes of the table were made from the
  true widths, and the two do not meet. 21 times a narrow valley across the grid got a time: 7
  times because it read as wider, and 14 times because it was read as narrow at 45 degrees, for
  which the table has rows that are early.
- **A rise that is spread out is not seen as a pass.** The rule looks 1,200 m ahead. The second
  agent's rise of 20 m over 3,000 m read as "pool or sill" and got a time, 2 % too late at 60 m
  against a reference at 7.5 m only.
- **A path that is across the grid for 300 m, but less than 300 m in each width class, would get
  the base allowance alone.** Found by reading the code; it did not happen in the count.
- **The rules cannot see how high a pass is against the head of the flow,** a side branch, a bend
  or a dam. Two sills of 17 and 18 m were read as a pass and got no time (24 stations at each
  cell size, in two valleys), which errs on the careful side.
- **The miss was at 45 degrees,** which the plan counted with "across the grid". The table has
  one run for each smooth valley at 45 degrees, all early or within 12 %; the allowance came
  from rows of other ground. The valley that failed is a V with sides of 0.22 and two drops, 17 to
  19 % late at 30 m cells.
- **A count of misses is not a rate, in either direction.** The valleys were drawn by a generator
  from ranges that an agent chose. "0 of 312" said that 29 valleys did not refute the statement,
  and the seeds had not landed near a sill that is just crossed. The four grid places of one
  valley are not four independent trials either, so "at least 20 station runs" in the plan was a
  weak bar.
- **A run that never arrives is outside the count of "too late".** The plan put it apart. Near a
  sill it is the commonest failure: a forecast from such runs would show no arrival where the
  finer run arrives.

## 8. What a forecast must then say

Nothing of this is built into a forecast, and whether any of it should be is for the owner
(ADR-0048, proposed). By the result:

1. **The early bound stays a time of the simulator, and is worded so.** Today's sentence already
   says that it is no earliest time for a real flow. The test adds a reason that does not depend
   on nature: on coarser cells the simulator was later than itself on finer ones at most stations.
2. **No "not before" time, for any ground.** Even on a bed along the grid that is uniform across
   and has no pass, the time was too late where a flow just crosses a sill. Whether a real flow is
   near such a limit cannot be known beforehand: it hangs on the volume and the friction, which
   are what a forecast does not know.
3. **No latest time from a band.** The early errors have no bound in what was measured.
4. **What can be said honestly is the reason why no band is given,** place by place: "the path
   crosses a pass", "the valley is narrower than two cells", "the table has no run of this ground".
   That is S3. It promises nothing about time, and a receiver must not read it as more time.
5. **For a receiver the message stays: the flow may arrive earlier than the earliest time shown.**
6. **A place that the runs did not reach is not shown to be out of reach.** At the sills at the limit the
   coarse runs never arrived at 27 of 160 station runs where the finer run did. Every forecast already says
   this about a transect that no member reached.

What would have to exist before a forecast could be labelled otherwise is not a number from this
work. It would need a solver whose late faults are mended or bounded at sills and passes and on
ground with sides, a reference that is independent there, and arrival times of real flows to compare with
(`docs/ARRIVAL_TIMES.md` has found too few for any band). Those are conditions that the owner and
a specialist would have to set; ADR-0048 lists them as questions.

## 9. What a second agent found

A fresh AI agent (model `opus`) got the plan, the diff, the summary of the first count and the
rules of this run. It edited nothing in the repository, ran one process for about 35 processor
minutes, and worked on made-up beds only. The first agent ran its refuting beds again with the
functions of the test (section 5) and counted its recount; the rest is reported as it gave it.

| # | What it found | What was done |
|---|---|---|
| 1 | A sill of 7 or 10 m that the flow only just crosses makes S1-max, S1-sum and at 60 m S1-flat too late, along the grid without a pass | run again: confirmed. Beds, record and a test added; sections 1, 5, 6 and 8 and ADR-0048 rewritten. **The main result of the first count was overturned** |
| 2 | It is not made by the independent scheme: the solver at 15 and 7.5 m comes towards the reference from the late side | not run again here; reported in section 5 |
| 3 | Two valleys of the plan's own shapes, inside every range of the generator, with the depth chosen to fail: S1-max 1.5 to 7 % too late, S1-sum not | run again: confirmed |
| 4 | A bed with three sills of 7.2 m found by search: S1-max 1.49 at 60 m | not run again; the beds of finding 1 are of the same kind |
| 5 | A rise of 20 m over 3,000 m is read as a sill, not a pass | reading confirmed from the rule; section 7 |
| 6 | The count used gorge rows for reaches across the grid, which the plan does not name; with the plan's list, narrow valleys at 60 m are too late 2 of 13 (S1-sum 1 of 13) | confirmed. The list was put back to the plan's, a test now holds the whole list, the record was counted again. The first count had said 0 of 13, median 0.69 |
| 7 | The page's reason for times in narrow valleys was wrong for 14 of 21 | corrected, section 7 |
| 8 | A path across the grid with less than 300 m in each width class gets the base allowance only | not mended: the statement is not proposed for use. Section 7 |
| 9 | Runs that never arrive are outside "too late", and near a sill they are the commonest failure | shown in section 5 and named in section 7 |
| 10 | "S0 too late at 60 to 97 %" and "1 to 2 % in the median" did not hold for every class | corrected, section 1 and ADR-0048 |
| 11 | "At least 20 station runs" is weak: four grid places are not independent | section 7 |

It tried and did not break: the copy of the table (`--check` passes); the judging and the 5 % rule;
a steep reach after the start; a level reach of 3 km; a staircase of eight 12 m drops; sills not set at the limit; a hill-climbing search over 206 valleys inside the ranges. It noted that the rows for
staircases and for energy on climbs are not in the list of section 4, which changed nothing here.
It did not try new valleys across the grid. It found no use of a word that promises anything.

## 10. Not verified

- No person has read the plan, the code, the record or this page.
- The valleys across the grid were judged against this solver; no independent scheme exists for
  ground with sides.
- The table copies the stored records; the records themselves were not run again.
- Findings 2 and 4 of the second agent, and its blind search, were not run again by the first.
- Nothing was compared with a measured flow.
- The whole test suite was run by GitHub's CI, not on this machine; here only the tests that touch
  the change were run.
