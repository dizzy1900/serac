# Plan: can a runout forecast carry the error of its own solver?

Written on 1 January 2027 by an AI agent (Claude), and committed before any band or any
"not before" time was computed. The table of section 1 existed; nothing of sections 4 to 6 did.
**No person has reviewed this plan.** Gaps 297 to 299 are kept for what it finds.

> Every bed here is made up. Nothing is run on real ground or on any bed of the Langtang corridor,
> and no Langtang arrival or reach is read or written. `solver.py`, `solver_kernel.py`, `params.py`,
> every registered plan, every contract and what a forecast says today stay as they are. What is
> built is used by nothing. It is **NOT r.avaflow**.
>
> Note of the same day, after the count: the project's check of the pages in this folder asks for
> the words "NOT r.avaflow" and for a mention of the stored ensemble's solver (v0.2.0, which plays
> no part here), and it forbids one word that stood in section 6, now "adjusted". Nothing else of
> the plan was changed after it was committed.

## 1. What is known before the work

A forecast gives the spread of arrival times over its own runs (`ensemble_forecast.py`). Its early
bound is the k-th earliest run. It holds no allowance for the solver being wrong, says so, and is
labelled `unqualified` for that reason among others.

`reports/runout/SOLVER_ERRORS.md` holds every error of solver 0.7.0 in an arrival that the stored
records hold. What it shows for this plan:

- **A solver that is late is the dangerous one.** "Not before T" fails when the real front comes
  before T. If the solver is early, its time is before the true one and the statement still holds.
  If the solver is late, the statement is false. So the drops, passes and pools, where the solver
  is early, do not endanger a "not before" time. They make it earlier than it need be.
- **The solver is late in more places than the list in the task names.** Along the grid: valleys
  with several features up to 19 % at 60 m cells and 14 % at 30 m, sills 7 to 9 %, passes below
  the head 6 to 14 %, staircases 8 to 24 %, side branches 16 to 58 %. Across the grid: smooth
  V shapes 27 % late to 3.7 times, or never; gorges never; channels between low banks 24 to 89 %.
- **For some ground there is no per cent**, because the solver never arrived.
- **The table is not a sample.** The beds were chosen by the agents that measured them, many to
  show a fault. The largest error of a row is the largest that somebody happened to build.

## 2. The statements that are tried

Each is about one station and one forecast. `t_low` and `t_high` are the forecast's early and
late bound. In the tests of section 5 there is one run and no ensemble, so both are that run's
arrival: only the solver's error is tested, not the spread over parameters.

**S0. Nothing beyond a label (today).** The forecast gives `t_low` and says that it holds no
allowance for model error. Honest as long as nobody reads `t_low` as an earliest time. It is the
baseline: how often is the raw `t_low` later than the reference?

**S1. "Not before T".** `T = t_low / (1 + L)`. `L` is the late allowance of section 4, taken from
the table for the kinds of ground that section 3 finds on the path, at the cells of the run.
Two rules for several kinds on one path, both fixed here: **S1-max** takes the largest `L` of the
kinds found; **S1-sum** adds them. Where section 4 gives no allowance, S1 gives no time (S3).

- *To be honest it must get right:* find every kind of ground that makes the solver late; the
  table's largest late error must bound the late error on ground that is not in the table, also
  where several kinds meet; and the reference must not itself be late.
- *What refutes it:* one station, on ground for which S1 gave a time, where the reference arrives
  before `T` by more than the reference's own uncertainty. One is enough, because a made-up valley
  is not drawn from nature and no rate of misses has a meaning for a real valley.
- *What does not prove it:* no miss on the valleys of section 5. That supports "not refuted on
  these valleys" and nothing more.

**S1-flat**, for comparison only: `T = t_low / (1 + L*)` with one `L*` for every path, the largest
bounded late error of the table at that cell size, and no look at the ground. It shows whether
looking at the ground buys anything.

**S2. A widened band.** `[t_low / (1 + L), t_high / (1 - E)]`, `E` the early allowance of section 4
by the same two rules. Where `E` is 1 or more, or has no value, the upper end is "no latest time".

- *To be honest it must get right:* all of S1, and the same for the early side. The early side is
  the weaker one: gap 254 found that early errors of stretches do not add up, in 12 of 12.
- *What refutes it:* one station outside the band, as for S1.

**S3. "No band can be given here", with the reason.** Given where section 4 has no allowance.

- *To be honest it must get right:* it must be given wherever S1 would fail. It claims nothing
  about time, so it cannot be too late. It can be useless: if nearly every valley gets it.
- *What refutes it as a useful statement:* more than half of the test valleys get it.

**What none of them can say.** Every reference here is a run of equations on finer cells: the
independent scheme, or this solver. None is a measured flow. So the strongest statement that this
work can support is "not before T, **if the model's equations and this run's parameters are
right**". Whether friction, the starting state or the missing physics (entrainment, melt, a release
that falls from a flank) make a real flow earlier is outside it. No result here can take the label
`unqualified` off a forecast, and none may be worded as if it could.

## 3. How the ground along a path is read

From the ground that the run itself uses, at the run's cells, along the lowest line to the station.
At each path point, one cell apart:

| Quantity | Rule |
|---|---|
| floor | height of the lowest line |
| angle | between the path and the nearer grid axis, 0 to 45 degrees |
| width | width of the valley 10 m above the floor, across the path, straight between cell middles |
| bank | the lower of the two sides, above the floor, within 300 m across |

Kinds of ground, found from those:

| Kind | Rule |
|---|---|
| drop | over two cells the floor falls at least 4 m more than the reach's own fall (the median fall over 10 cells either way) |
| rise | the floor rises against the flow by 0.5 m or more to the highest point further on within 1,200 m; up to 12 m it is a **pool or sill**, above 12 m a **pass** |
| along the grid | angle below 3 degrees |
| diagonal | angle above 42 degrees |
| oblique | angle from 3 to 42 degrees |
| narrow | width below 2 cells |
| medium | width from 2 to below 5 cells |
| wide | width of 5 cells or more; a bed that is uniform across counts as wide |
| low banks | bank below 30 m on a path that is oblique |
| steep start | the first 300 m of the path fall by 20 % or more |

A direction or a width counts when at least 300 m of the path have it. A drop or a rise counts
once it is found. 4 m, 12 m and 30 m are the smallest drop, the highest sill and the highest bank
that the table holds; 0.5 m is the depth at which a flow has arrived.

**What the rules cannot see:** a side branch, a bend (the angle changes, but no row of the table
measures a bend), a dam, and how high a pass is against the head of the flow, which the ground does
not tell. A path with a side branch is not told apart from one without.

## 4. Which allowance a kind of ground gets

The allowances are read from `solver_errors_v0.7.0.json` by a fixed list that names, for each kind,
the rows that count. A test ties the list to the table.

- `L` of a kind is the largest late error of its rows at the cells of the run, and 0 if all are
  early. `E` is the largest early error.
- **No allowance, and so S3,** when for that kind and those cells: the solver never arrived in any
  row; or fewer than 5 runs were compared; or there is no row; or the kind is a pass; or the start
  is steep (its error is not measured as an arrival).
- Every path gets the rows "several features in a row, along the grid" as its base, whatever else
  is found.

| Found | Rows that count |
|---|---|
| any path | several features in a row, along the grid |
| drop | drops, along the grid; and if diagonal or oblique: drops, at 45 degrees |
| pool or sill | pools, along the grid; missed tests: sills; pass below the head, with and without friction; and if diagonal or oblique: pools, at 45 degrees |
| pass | none: S3 |
| diagonal | smooth valley, at 45 degrees (of its width class); several features in a channel at 45 degrees |
| oblique | smooth valley, at 6 to 37 degrees (of its width class) |
| along the grid, narrow or medium | smooth valley, along the grid (of its width class); gorge, along the grid |
| low banks | channel between low banks |
| steep start | none: S3 |

The width class of a table bed is its width at 10 m above the floor over the cells of the row: the
V with sides of 0.3 is 67 m wide there, the V with sides of 1.0 is 20 m, the troughs 140 and 207 m,
the parabola 126 m, the gorges 20 and 40 m. Rows with cells other than 60 and 30 m are not used: a
forecast runs at 60 or 30 m.

## 5. The test

**Valleys that the table has not seen.** Two families, both drawn by a seeded random generator from
ranges fixed here, so that the agent does not pick the valleys one by one. The seeds are 2027010101
and 2027010102.

*Strips, along the grid: 40 valleys.* Each has 4 to 6 stretches of 900 to 1,500 m drawn from: even,
drops (8 to 80 m every 450 to 900 m), a sill (4 to 18 m), pools (waves of 1.5 to 5 m every 200 to
500 m), a pass (a rise of 15 to 40 m). Fall 2 to 10 %, `mu` 0.004 to 0.06 and `xi` 200 to 3,000 m/s²
(both even in the logarithm), a release 840 m long and 15 to 120 m deep. A station 60 m past each
stretch. Solver at 60 and 30 m with the grid at four places. Reference: the independent scheme at
3.75 m; its uncertainty is its change from 7.5 m. The stored valleys have falls of 2, 4 and 8 %,
three or four stretches and no pass in a valley.

*Valleys across the grid: 12 valleys.* Straight, 6 km long, three reaches of 1.5 km with their
own cross-sections drawn from a V (sides 0.2 to 1.2) and a trough (floor 40 to 240 m, sides 0.5 to
3), joined smoothly; along the way up to two drops (8 to 40 m) or a stretch of pools. Fall 4 to
10 %. Each at 0 degrees and at two of 11, 20, 31 and 45 degrees, at 60 and 30 m. Reference: this
solver along the grid at 7.5 m; its uncertainty is its change from 15 m. Stations after each reach.

**A station counts** when the reference arrives and moves by less than 5 % between its two cell
sizes. The others are listed with the reason. Where the solver does not arrive and the reference
does, no statement gives a time; it is counted apart as "the forecast has no arrival".

**What is counted, for S0, S1-max, S1-sum, S1-flat and S2, at 60 and 30 m apart:**

- how many station runs got a time, and how many got S3, with the reasons;
- **too late:** `T` is after the reference arrival by more than the reference's uncertainty. Also
  the strict count, with no uncertainty allowed;
- how useless: the median and the smallest of `T` over the reference arrival (1 is perfect, 0 is
  "now"), and the share of the true lead time that is given away;
- for S2: how often the reference is outside the band, on which side, and the median of the
  upper end over the lower end.

**Limits of the test, known beforehand.** The reference for the valleys across the grid is this
solver, which is not converged in V shapes (gap 208) and weakens the drive between steep sides
(gap 271). If the reference is late, a `T` that looks right is too late and the test cannot see
it. So for reaches between steep sides the test can refute S1 and cannot support it. One run
stands for a forecast. No path is longer than 8 km. No bend, no side branch, no real ground.

## 6. How the result is read, fixed now

- S1 **is refuted** for a class of ground and a cell size by one station that is too late.
- S1 **is not refuted** for a class with at least 20 station runs and none too late. That is the
  most this work can say in its favour. It is written as "not refuted on N made-up valleys", never
  as "holds for real ground".
- S1 **is of little use** where the median of `T` over the reference arrival is below 0.5, or
  where more than half of the valleys get S3.
- The classes are: along the grid without a pass; along the grid with a pass; across the grid wide;
  across the grid medium; across the grid narrow. Each at 60 and 30 m.
- If S1 is refuted or of little use everywhere, that is the result. The report then says what a
  forecast must say in its place.
- Nothing is adjusted after the first count. If a rule of sections 3 and 4 turns out wrong, the count
  with the rule as written is reported first, and any second rule is marked as made after seeing
  the result.

## 7. After the test

A fresh agent that had no part in the work gets this plan, the diff and the rules of the run, and
tries to refute the result, above all by building a valley where the "not before" time is too late.
What it finds is corrected and listed. ADR-0048 (proposed) holds the wording a receiver would see
and the questions that only the owner can decide, as proposals.

## 8. Cost

At most 3 processes, all with `nice -n 19`, and at most 20 core-hours in all. The strips are a few
minutes each for the reference; the valleys across the grid are timed on one before the rest are
started, and their number is cut, not their cells, if the budget would not hold. Less than 500 MB
is written, outside the repository except for the record.
