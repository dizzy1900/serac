# Could the planned runout forecast be truthful with the solver it has?

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

The plan is [`FORECAST_WORTH_PLAN.md`](FORECAST_WORTH_PLAN.md); it was committed and pushed before any program or number.
Every table between two table marks is written by `scripts/runout_forecast_worth.py` from the record
`forecast_worth_v0.7.0.json`, and a test fails if one is not. The tables of sections 1, 11, 13 and 15 are typed by hand
from those; no test holds them. The decision record is ADR-0059, proposed.

## 0. What this leaves out: read it first

- **Both worlds of this work take the solver's equations as the truth.** They ask only what the solver's numerical error
  does to a forecast. A real flow need not follow those equations: they have no melt, no pore pressure, no stress between
  columns and one friction law. **So nothing here validates a forecast, a perfect score would not either, and every
  forecast stays `unqualified`.** The work can show that the forecast breaks its own promise. It cannot show that the
  promise holds for a real flow.
- Every valley is made up. Nothing ran on the Langtang corridor or on an event of the benchmark, and no Langtang arrival
  or reach was read, computed or written. One slip while reading is declared in the plan, section 1; nothing rests on it.
- The registered design, every distribution, bound, gate, default and stored record, and `solver.py`, `solver_kernel.py`
  and `params.py` are as they were. Whether the ensemble is run is the owner's (Q3 to Q5); none of them is answered here.
- AI agents wrote the plan, the program, the records that are used and this page. **No person has reviewed any of it.**
  A second agent that had no part in the work tried to refute it and wrote its own small version of the cheap world;
  what it found is in section 15.
- The errors that are laid on come from beds that agents chose, many to show a fault. They are no sample of valleys.
  So every result is given by kind of ground, and there is no figure "for a forecast".

## 1. The answer in short

**Does a solver error of 20 % drown in a spread that is as wide as registered? No.** In the cheap world the truth's late
bound is about four times its early bound, and a solver that is 20 % late everywhere has its early bound missed 13.5 %
of the time where it says 5 %. What counts is not the size of the error against the width of the whole spread. It is
how many truths lie just inside the bound, and there are many.

**Real runs on two made-up strips say the same, a little more sharply.** Their spread was half as wide in the logarithm
as the cheap world's. With a library of the registered size, at the one station where the 30 m runs are 10 % late in
the mean, 9 of 71 truths came before the early bound where 3.5 are promised (section 10).

1. **Where the promise breaks.** With one error everywhere, the early bound is strained (missed more than 8 % of the
   time) from a lateness of about 8 % and broken (more than 10 %) from about 13 %, for the whole range. For a volume
   class within a friction regime, the narrowest selection that is published, it is strained from about 6 % and broken
   from about 9 %. The late bound mirrors that for a solver that is early. Section 4.
2. **Scatter does not mend a common error, and on its own it makes the forecast wider than it says.** An error that
   differs from simulation to simulation, 20 % wide, takes the early miss rate from 4.8 to 2.7 %. The same scatter on top
   of a common lateness of 20 % leaves 9.3 %. Section 4.
3. **The recorded errors are held by bed and by place of the grid, not by simulation.** On the two strips of world (b) the
   scatter of the error between draws is 0.02 to 0.11 in the logarithm, beside means of 3 % early to 17 % late
   (section 10); that is what was measured, and it does not settle the matter for valleys. And even read as noise,
   their mean is not zero: in a valley with sides along the grid the early bound at 30 m cells is missed 15 % of the time whichever way the error is laid on. Section 5.
4. **By kind of ground, with the errors as recorded** (whole range, last place of a valley of 6 to 12 reaches; section 5):

   | Ground | Registered forecast: 60 m with the grid allowance | 30 m cells, no allowance |
   |---|---|---|
   | even, without sides | kept | kept |
   | every reach with sides, along the grid | no bound in nine valleys of ten, because the runs do not arrive; where there is one, the early bound is missed 10 % of the time | early bound missed 15 %, broken in 87 % of valleys |
   | every reach with sides, across the grid | no arrival in any valley | no bound in nine of ten; else 31 % |
   | one reach in four with sides, along | no bound in half of the valleys; else 5.9 % | 6.8 %, broken in 17 % of valleys |
   | every reach with sides, at 45 degrees | no bound in seven valleys of ten | the same; else 7.2 %, broken in 6 % |
   | drops | early bound never missed (too wide); late bound missed 9.6 %, broken in 43 % | the same: 1.3 % and 10.0 % |
   | pools, low-friction rows, their time only | 6.3 % early, broken in 2 % | 7.6 % early, broken in 10 %, strained in 30 % |
   | one sill | broken in 1 % of valleys, kept in nine of ten | the same |
   | one pass | early bound as at a sill; late bound too wide in 13 % | the same, 16 % |

   "No bound" means no 5 % bound: fewer than 19 simulations arrive. The families with pools lay on the error of their
   time only, not the error of their limit, which is the larger fault of pools (item 8).

5. **The grid allowance of the registered plan does real work, and it is the only thing that does.** It takes away all
   of an error that the 30 m runs do not share. What is left is the error of the 30 m runs themselves. So the registered
   60 m forecast is about as truthful as a 30 m forecast where its runs arrive, and it fails first by not arriving.
6. **A forecast that is conditioned on an upper place is far more fragile.** Its bounds are about 1.5 apart and not 4.
   Seen at the first place of the valley, the worst case, an
   error of 5 % on the way below it takes a bound from 2 to 3 % up to about 10 %, and 10 % takes it to 26 to
   39 %, for a window of 5 % either side. With the recorded errors and 30 m cells, one side is missed more than 30 % of
   the time in 27 % of the valleys where one reach in four has sides and in half of those of mixed ground, counted among
   the valleys that could be judged. The registered forecast does much better there, 4 %, because its allowance is wide;
   it is also the one that most often has no bound. Section 7.
7. **Two branches are put in the wrong order** in 41 % of pairs at 30 m (58 % at 60 m) when one has sides and the other
   drops and their true medians are 10 to 20 % apart. More than 50 % apart: in none of 84 pairs at 30 m, in 3 of 25 at
   60 m. Section 7.
8. **The share that arrive** is right within 0.04 behind a sill with the recorded error of its limit in about nine
   valleys of ten. A limit that is 17 to 40 % too low, as recorded for pools, puts it wrong nearly always, by 0.06 to
   0.16; that is from a sweep at one rise (section 8), not from the families with pools. Both figures hold if the limit
   acts on the head of the flow; if it acts on the depth alone the tolerance is about half (section 15). Where the
   solver does not arrive it is wrong by the whole share: the forecast says 0 where two thirds of the truths arrive, and
   the published limits do not hold the truth either. Section 8.
9. **Widening helps little where it is needed most.** The factor that brings the early bound back in 95 % of valleys
   with sides is 1.4 at 30 m and 1.6 to 1.75 at 60 m or across the grid: 30 to 43 % of the early time given away on
   every path, also on those that did not need it, and nothing gained where the runs do not arrive. Section 9.
10. **The requirement** for a solver, in the terms of the candidate's scoreboard (section 11): every arrival within
    5 % of its reference at the cell size of the ensemble, on every bed and at every angle; no run that never arrives
    where the reference does; the limit of a rise within 3 %; and errors on two stretches of one path that differ by no
    more than 3 points, if a forecast is ever to be conditioned on an upper place. Solver v0.7.0 misses the first in
    every valley with sides at 60 and 30 m, and at 15 and 7.5 m in every valley at some angle to the grid. The real
    runs of world (b) had a spread half as wide as the cheap world's, and for that 3 % is needed and not 5 %.
11. **What 884 runs of v0.7.0 would be worth** (section 12): as a forecast, not what the forecast says of itself, on
    any ground with sides or drops, and behind pools. As a trial of the method, its gates and its cost, they are
    worth what they were before this work.

## 2. What was done

**World (a), the cheap one.** A valley is a chain of 6 to 12 reaches of 2 to 4 km with falls of 2 to 12 %. The truth's
arrival is a stated function: the depth of flow goes with the cube root of the volume (20 m at the geometric mean of the
registered range); on a reach steeper than `mu` the flow runs at the steady speed of the friction law,
`sqrt(xi h (fall - mu))`; on a flatter one it slows and runs out; a sill is crossed only by a flow whose head is above
it, and slowly close above it; after 21,600 s nothing counts. The solver's arrival is the truth's with the recorded
errors laid on reach by reach (section 3). The forecast is read by the registered rule with the repository's own
functions: 640 independent draws, the ranks of `orderstats.order_bounds`, the four classes, the two regimes, the share
that arrive with its limits, and the grid allowance from the first 32 draws run at both cell sizes. Each valley has its
own library and 4,000 truths. There are 1,000 valleys in each of 15 families of ground, three times over for the three
ways of laying the error on.

**World (b), real runs.** It found world (a) too kind in one respect, the width of the spread (section 10). Two made-up strips along the grid (drops, a sill, pools and an even stretch; falls of 8 and
4 %), run by the solver as it ships at 60 and 30 m cells and by the independent scheme at 3.75 m cells as the truth.
Section 10.

Three forecasts are judged throughout: the registered one (60 m cells with the grid allowance), the same without the
allowance, and one from 30 m cells without an allowance (ADR-0041, proposed, recommends 30 m; a paired block at 15 m is
not in the design and is not invented here).

**Truthful** was fixed in the plan: a bound is *kept* if it is missed 2 to 8 % of the time, *too wide* below 2 %,
*strained* from 8 to 10 % and *broken* above 10 %; a share is *right* within 0.04 (0.06 in a regime).

## 3. The errors that are laid on

<!-- table errors -->
| Kind of ground | Cells | Error of the time on a reach | Never arrives | Limit of the rise moved by |
|---|---|---|---|---|
| sides along | 60 m | 22 % to 91 %, 6 runs | 2 of 8 |  |
| sides along | 30 m | 9 % to 100 %, 8 runs | 0 of 8 |  |
| sides across | 60 m | 48 % to 69 %, 4 runs | 12 of 16 |  |
| sides across | 30 m | 17 % to 92 %, 12 runs | 4 of 16 |  |
| sides at 45 | 60 m | -18 % to 30 %, 7 runs | 1 of 8 |  |
| sides at 45 | 30 m | -10 % to 13 %, 7 runs | 1 of 8 |  |
| drops | 60 m | -46 % to -7 %, evenly | 0 |  |
| drops | 30 m | -22 % to -4 %, evenly | 0 |  |
| pools | 60 m | -2 % to 11 %, evenly | 0 | -40.4 % to -22.6 % |
| pools | 30 m | -0 % to 16 %, evenly | 0 | -24.7 % to -17.1 % |
| pools, high friction | 60 m | -46 % to -4 %, evenly | 0 |  |
| pools, high friction | 30 m | -25 % to 1 %, evenly | 0 |  |
| sill | 60 m | 7 % to 7 %, evenly | 0 | -0.9 % to 6.6 % |
| sill | 30 m | 9 % to 9 %, evenly | 0 | 1.9 % to 4.7 % |
| pass | 60 m | 8 % to 10 %, evenly | 0 | -7.2 % to -3.3 % |
| pass | 30 m | 6 % to 7 %, evenly | 0 | -7.8 % to -5.3 % |
<!-- end -->

Minus is early. Valleys with sides take the eight valleys of `valley_reference_v0.7.0.json` one by one, against the
second program's finest mesh; drops and pools take a value evenly between the two ends of their row of
`solver_errors_v0.7.0.json`, because that record lists no single values; the limits of rises are those of
`sill_mend_v0.7.0.json`. The two cell sizes share their draw, so a bed that is bad at 60 m is bad at 30 m. The constant
of the slowing close above a sill is 0.227: the reference's crossing takes that much longer for each `ln` by which it is
closer to the limit than 1.25 times (eight values, 0.18 to 0.27).

**"Never arrives" needs a caution.** At 60 m two of the eight valleys along the grid never arrive, and in one of them
the coarse grid holds no water of the release at all (`VALLEY_REFERENCE.md`, section 4). That is what the solver does
with such a release, but a reach far down a path is not a release. So the families "never left out" draw only among the
runs that arrived, and both are shown.

## 4. One error everywhere: its size, its sign, and the width of the spread

Even valleys, nothing recorded laid on. The solver's time is the truth's times one factor, the same at every cell size.
These rates are means over 400 valleys; the tables of section 5 give the median valley and the spread between valleys.
How often the **early** bound is missed, by selection:

<!-- table sweep early -->
| Selection | Late over early bound of the truth | -50 % | -30 % | -20 % | -10 % | -5 % | -3 % | +0 % | +3 % | +5 % | +10 % | +20 % | +30 % | +50 % | +100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| whole | 4.0 | 0.0 % | 0.0 % | 0.3 % | 1.9 % | 3.2 % | 3.8 % | 4.8 % | 5.9 % | 6.7 % | 8.8 % | 13.5 % | 18.5 % | 28.6 % | 50.4 % |
| A | 3.7 | 0.0 % | 0.0 % | 0.2 % | 1.8 % | 3.1 % | 3.8 % | 4.8 % | 5.9 % | 6.8 % | 9.0 % | 14.1 % | 19.6 % | 30.3 % | 52.7 % |
| B | 4.1 | 0.0 % | 0.1 % | 0.5 % | 1.8 % | 2.9 % | 3.5 % | 4.3 % | 5.3 % | 6.0 % | 7.9 % | 12.2 % | 17.1 % | 27.2 % | 49.9 % |
| class 1 | 3.6 | 0.0 % | 0.0 % | 0.0 % | 0.9 % | 2.4 % | 3.3 % | 4.7 % | 6.2 % | 7.3 % | 10.0 % | 15.6 % | 21.2 % | 31.7 % | 54.0 % |
| class 4 | 3.6 | 0.0 % | 0.0 % | 0.0 % | 0.8 % | 2.2 % | 3.1 % | 4.4 % | 5.9 % | 7.0 % | 9.7 % | 15.1 % | 20.6 % | 31.0 % | 53.2 % |
| class 4, A | 3.2 | 0.0 % | 0.0 % | 0.0 % | 0.7 % | 2.0 % | 2.9 % | 4.4 % | 6.1 % | 7.4 % | 10.6 % | 16.9 % | 23.0 % | 34.0 % | 56.7 % |
| class 1, B | 3.7 | 0.0 % | 0.0 % | 0.2 % | 1.3 % | 2.5 % | 3.1 % | 4.2 % | 5.3 % | 6.1 % | 8.5 % | 13.5 % | 18.9 % | 29.8 % | 52.8 % |
<!-- end -->

The **late** bound:

<!-- table sweep late -->
| Selection | Late over early bound of the truth | -50 % | -30 % | -20 % | -10 % | -5 % | -3 % | +0 % | +3 % | +5 % | +10 % | +20 % | +30 % | +50 % | +100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| whole | 4.0 | 48.7 % | 22.7 % | 14.1 % | 8.4 % | 6.4 % | 5.7 % | 4.8 % | 4.1 % | 3.7 % | 2.9 % | 1.9 % | 1.3 % | 0.7 % | 0.2 % |
| A | 3.7 | 52.7 % | 26.5 % | 16.6 % | 9.5 % | 6.9 % | 6.0 % | 4.9 % | 3.9 % | 3.3 % | 2.1 % | 0.8 % | 0.3 % | 0.1 % | 0.0 % |
| B | 4.1 | 37.5 % | 16.4 % | 10.3 % | 6.5 % | 5.2 % | 4.7 % | 4.1 % | 3.6 % | 3.3 % | 2.8 % | 1.9 % | 1.4 % | 0.9 % | 0.3 % |
| class 1 | 3.6 | 50.1 % | 24.1 % | 14.7 % | 8.1 % | 5.9 % | 5.2 % | 4.4 % | 3.7 % | 3.4 % | 2.6 % | 1.7 % | 1.1 % | 0.6 % | 0.2 % |
| class 4 | 3.6 | 49.9 % | 23.9 % | 14.5 % | 8.1 % | 6.0 % | 5.4 % | 4.6 % | 4.0 % | 3.6 % | 2.9 % | 1.9 % | 1.3 % | 0.7 % | 0.2 % |
| class 4, A | 3.2 | 56.5 % | 30.1 % | 19.8 % | 10.9 % | 7.2 % | 6.0 % | 4.4 % | 3.1 % | 2.5 % | 1.5 % | 0.5 % | 0.2 % | 0.1 % | 0.0 % |
| class 1, B | 3.7 | 33.9 % | 14.5 % | 9.1 % | 5.5 % | 4.3 % | 3.9 % | 3.4 % | 3.0 % | 2.8 % | 2.3 % | 1.7 % | 1.2 % | 0.7 % | 0.3 % |
<!-- end -->

Where the promise gives way, read between the errors that were tried:

<!-- table breaks -->
| Selection | Late over early bound of the truth | Early bound strained from a lateness of | broken from | Late bound strained from an earliness of | broken from |
|---|---|---|---|---|---|
| whole | 4.0 | 8.2 % | 12.6 % | -9.1 % | -12.8 % |
| A | 3.7 | 7.8 % | 12.0 % | -7.1 % | -10.7 % |
| B | 4.1 | 10.3 % | 14.9 % | -13.9 % | -19.1 % |
| class 1 | 3.6 | 6.3 % | 9.9 % | -9.8 % | -12.9 % |
| class 1, A | 3.2 | 5.6 % | 8.8 % | -5.5 % | -8.2 % |
| class 1, B | 3.7 | 9.0 % | 13.0 % | -17.0 % | -21.7 % |
| class 2 | 3.6 | 6.6 % | 10.3 % | -9.3 % | -12.4 % |
| class 2, A | 3.2 | 5.7 % | 8.9 % | -6.2 % | -9.0 % |
| class 2, B | 3.7 | 9.3 % | 13.5 % | -12.5 % | -17.3 % |
| class 3 | 3.6 | 6.6 % | 10.3 % | -10.0 % | -13.2 % |
| class 3, A | 3.2 | 6.1 % | 9.3 % | -5.8 % | -8.5 % |
| class 3, B | 3.7 | 8.9 % | 13.1 % | -15.1 % | -20.3 % |
| class 4 | 3.6 | 6.9 % | 10.6 % | -9.7 % | -13.0 % |
| class 4, A | 3.2 | 6.0 % | 9.1 % | -6.1 % | -8.8 % |
| class 4, B | 3.8 | 11.7 % | 16.0 % | -14.7 % | -19.9 % |
<!-- end -->

- With no error the rate is 4.8 % and not 5 %: the registered rank is rounded down, and of some 416 arrivals the
  bound is the 20th.
- The spread is wide: the truth's late bound is 3.2 to 4.1 times its early bound. It does not drown a common error,
  because a 5 % bound sits where the arrivals are dense. Each per cent of lateness adds about 0.4 points to the early
  miss rate for the whole range and about 0.6 for a class within regime A.
- The sign decides which bound suffers. A late solver breaks the early bound, the dangerous one, and makes the late
  bound too wide. An early solver does the reverse.
- The classes are no help against it: a class is narrower, so the same error costs more there.

**Against the width of the spread.** The truths of the same valleys, stretched in the logarithm about their median, by
the closed form:

<!-- table width -->
| Late over early bound of the truth | Early bound missed at 5 % late | 10 % late | 20 % late | 50 % late | Early bound strained from a lateness of | broken from | Late bound broken from an earliness of |
|---|---|---|---|---|---|---|---|
| 1.4 | 14.6 % | 27.3 % | 53.8 % | 98.5 % | 1.7 % | 2.9 % | -3.3 % |
| 2.0 | 9.1 % | 14.3 % | 26.1 % | 60.2 % | 3.7 % | 5.8 % | -6.3 % |
| 4.0 | 6.9 % | 9.0 % | 13.8 % | 29.1 % | 7.6 % | 12.0 % | -12.1 % |
| 7.9 | 6.2 % | 7.5 % | 10.3 % | 19.5 % | 11.6 % | 18.8 % | -17.9 % |
| 15.7 | 5.9 % | 6.9 % | 8.8 % | 15.1 % | 15.8 % | 25.7 % | -23.1 % |
| 31.2 | 5.8 % | 6.5 % | 8.0 % | 12.6 % | 20.1 % | 33.2 % | -28.2 % |
| 62.2 | 5.6 % | 6.2 % | 7.4 % | 11.1 % | 24.7 % | 41.1 % | -32.3 % |
<!-- end -->

For a lateness of 20 % to leave the early bound kept, the late bound would have to be about thirty times the early one.
And a spread half as wide in the logarithm, a factor of two between the bounds, is strained from a lateness of 4 %.

**Scatter between simulations**, whole range:

<!-- table scatter -->
| Scatter between simulations | No common error: early | late | 10 % late: early | late | 20 % late: early | late |
|---|---|---|---|---|---|---|
| 0 % | 4.8 % | 4.8 % | 8.8 % | 2.9 % | 13.5 % | 1.9 % |
| 10 % | 4.2 % | 4.2 % | 7.9 % | 2.5 % | 12.4 % | 1.7 % |
| 20 % | 2.7 % | 3.0 % | 5.6 % | 1.9 % | 9.3 % | 1.2 % |
| 40 % | 0.2 % | 1.2 % | 0.9 % | 0.8 % | 2.4 % | 0.5 % |
<!-- end -->

Scatter alone widens what the forecast reads, so its bounds are missed less often than they say. It hides a part of a
common error and does not remove it: the two are different things, and a measured "spread of errors" says nothing about
the promise until it is known which of the two it is.

**An error that only the 60 m runs have** is taken away by the registered grid allowance, at the bound it threatens:

<!-- table only 60 -->
| Bound | -50 % | -30 % | -20 % | -10 % | -5 % | -3 % | +0 % | +3 % | +5 % | +10 % | +20 % | +30 % | +50 % | +100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| early | 0.0 % | 0.0 % | 0.3 % | 1.9 % | 3.2 % | 3.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % |
| late | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.8 % | 4.1 % | 3.7 % | 2.9 % | 1.9 % | 1.3 % | 0.7 % | 0.2 % |
<!-- end -->

The counted rates agree with the closed form, in which a common factor `1 + b` moves the 5 % point of the truth's own
distribution:

<!-- table closed -->
| Selection | Bound | Largest difference, counted against closed form |
|---|---|---|
| whole | early | 0.5 % |
| whole | late | 0.9 % |
| class 4, A | early | 1.3 % |
| class 4, A | late | 2.0 % |
<!-- end -->

## 5. The recorded errors, by kind of ground

The error is laid on by the ground: one value for each reach, the same for every simulation. Whole range, at the last
place of each valley. The **early** bound:

<!-- table families last early -->
| Valleys | Forecast | Missed, median over valleys | 5th to 95th valley | Valleys where it is broken | too wide | Valleys without a bound |
|---|---|---|---|---|---|---|
| all even | 60 m with the allowance | 4.8 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| all even | 60 m without | 4.8 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| all even | 30 m without | 4.8 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| all sides along | 60 m with the allowance | 10.1 % | 8.0 % to 13.8 % | 52 % | 0 % | 902 |
| all sides along | 60 m without | 28.2 % | 21.0 % to 34.4 % | 100 % | 0 % | 902 |
| all sides along | 30 m without | 15.0 % | 8.9 % to 26.3 % | 87 % | 0 % | 0 |
| all sides across | 60 m with the allowance | none | none | none | none | 1000 |
| all sides across | 60 m without | none | none | none | none | 1000 |
| all sides across | 30 m without | 31.2 % | 21.9 % to 41.0 % | 100 % | 0 % | 916 |
| all sides at 45 | 60 m with the allowance | 2.9 % | 1.1 % to 7.0 % | 0 % | 27 % | 703 |
| all sides at 45 | 60 m without | 2.9 % | 1.1 % to 7.0 % | 0 % | 27 % | 703 |
| all sides at 45 | 30 m without | 7.2 % | 4.6 % to 10.1 % | 6 % | 0 % | 703 |
| all drops | 60 m with the allowance | 0.0 % | 0.0 % to 0.4 % | 0 % | 100 % | 0 |
| all drops | 60 m without | 0.0 % | 0.0 % to 0.4 % | 0 % | 100 % | 0 |
| all drops | 30 m without | 1.3 % | 0.4 % to 2.4 % | 0 % | 86 % | 0 |
| all pools | 60 m with the allowance | 6.3 % | 4.3 % to 9.0 % | 2 % | 0 % | 0 |
| all pools | 60 m without | 6.3 % | 4.3 % to 9.0 % | 2 % | 0 % | 0 |
| all pools | 30 m without | 7.6 % | 5.3 % to 10.7 % | 10 % | 0 % | 0 |
| all pools, high friction rows | 60 m with the allowance | 0.0 % | 0.0 % to 0.6 % | 0 % | 100 % | 0 |
| all pools, high friction rows | 60 m without | 0.0 % | 0.0 % to 0.6 % | 0 % | 100 % | 0 |
| all pools, high friction rows | 30 m without | 1.5 % | 0.5 % to 3.1 % | 0 % | 73 % | 0 |
| a quarter sides along | 60 m with the allowance | 5.9 % | 3.8 % to 8.4 % | 1 % | 0 % | 496 |
| a quarter sides along | 60 m without | 9.8 % | 6.5 % to 15.0 % | 48 % | 0 % | 496 |
| a quarter sides along | 30 m without | 6.8 % | 4.4 % to 13.3 % | 17 % | 0 % | 0 |
| a quarter sides across | 60 m with the allowance | 6.5 % | 4.7 % to 9.0 % | 2 % | 0 % | 956 |
| a quarter sides across | 60 m without | 11.1 % | 7.3 % to 17.1 % | 64 % | 0 % | 956 |
| a quarter sides across | 30 m without | 11.2 % | 6.2 % to 18.6 % | 62 % | 0 % | 502 |
| sill | 60 m with the allowance | 4.7 % | 2.2 % to 8.2 % | 1 % | 3 % | 0 |
| sill | 60 m without | 4.8 % | 2.3 % to 8.2 % | 1 % | 2 % | 0 |
| sill | 30 m without | 4.9 % | 2.5 % to 8.4 % | 1 % | 2 % | 0 |
| pass | 60 m with the allowance | 4.9 % | 2.4 % to 8.2 % | 1 % | 3 % | 0 |
| pass | 60 m without | 5.2 % | 2.8 % to 8.5 % | 1 % | 1 % | 0 |
| pass | 30 m without | 5.2 % | 2.8 % to 8.5 % | 1 % | 1 % | 0 |
| mixed | 60 m with the allowance | 4.5 % | 0.2 % to 9.6 % | 4 % | 22 % | 808 |
| mixed | 60 m without | 6.3 % | 0.7 % to 16.4 % | 28 % | 14 % | 808 |
| mixed | 30 m without | 9.4 % | 3.8 % to 21.6 % | 46 % | 1 % | 410 |
| mixed, the whole earlier than the sum | 60 m with the allowance | 1.8 % | 0.0 % to 6.2 % | 0 % | 57 % | 792 |
| mixed, the whole earlier than the sum | 60 m without | 2.7 % | 0.0 % to 13.9 % | 10 % | 40 % | 792 |
| mixed, the whole earlier than the sum | 30 m without | 5.3 % | 1.1 % to 16.2 % | 18 % | 15 % | 430 |
| all sides along, never left out | 60 m with the allowance | 14.2 % | 8.1 % to 25.1 % | 82 % | 0 % | 0 |
| all sides along, never left out | 60 m without | 27.5 % | 21.2 % to 35.0 % | 100 % | 0 % | 0 |
| all sides along, never left out | 30 m without | 15.2 % | 8.8 % to 26.2 % | 87 % | 0 % | 0 |
| all sides across, never left out | 60 m with the allowance | 30.0 % | 21.0 % to 36.9 % | 100 % | 0 % | 0 |
| all sides across, never left out | 60 m without | 33.3 % | 28.6 % to 38.1 % | 100 % | 0 % | 0 |
| all sides across, never left out | 30 m without | 31.9 % | 23.0 % to 41.6 % | 100 % | 0 % | 0 |
<!-- end -->

The **late** bound:

<!-- table families last late -->
| Valleys | Forecast | Missed, median over valleys | 5th to 95th valley | Valleys where it is broken | too wide | Valleys without a bound |
|---|---|---|---|---|---|---|
| all even | 60 m with the allowance | 4.7 % | 3.1 % to 6.8 % | 0 % | 0 % | 0 |
| all even | 60 m without | 4.7 % | 3.1 % to 6.8 % | 0 % | 0 % | 0 |
| all even | 30 m without | 4.7 % | 3.1 % to 6.8 % | 0 % | 0 % | 0 |
| all sides along | 60 m with the allowance | 0.7 % | 0.2 % to 1.5 % | 0 % | 100 % | 902 |
| all sides along | 60 m without | 0.7 % | 0.2 % to 1.5 % | 0 % | 100 % | 902 |
| all sides along | 30 m without | 1.6 % | 0.6 % to 3.1 % | 0 % | 67 % | 0 |
| all sides across | 60 m with the allowance | none | none | none | none | 1000 |
| all sides across | 60 m without | none | none | none | none | 1000 |
| all sides across | 30 m without | 0.6 % | 0.2 % to 1.5 % | 0 % | 98 % | 916 |
| all sides at 45 | 60 m with the allowance | 3.3 % | 2.1 % to 5.2 % | 0 % | 3 % | 703 |
| all sides at 45 | 60 m without | 6.9 % | 3.2 % to 11.1 % | 12 % | 1 % | 703 |
| all sides at 45 | 30 m without | 3.4 % | 2.2 % to 5.4 % | 0 % | 3 % | 703 |
| all drops | 60 m with the allowance | 9.6 % | 6.0 % to 13.6 % | 43 % | 0 % | 0 |
| all drops | 60 m without | 20.0 % | 12.4 % to 28.7 % | 99 % | 0 % | 0 |
| all drops | 30 m without | 10.0 % | 6.3 % to 13.9 % | 50 % | 0 % | 0 |
| all pools | 60 m with the allowance | 3.2 % | 2.0 % to 4.7 % | 0 % | 5 % | 0 |
| all pools | 60 m without | 3.8 % | 2.5 % to 5.4 % | 0 % | 1 % | 0 |
| all pools | 30 m without | 3.2 % | 2.0 % to 4.7 % | 0 % | 5 % | 0 |
| all pools, high friction rows | 60 m with the allowance | 9.2 % | 5.8 % to 13.0 % | 37 % | 0 % | 0 |
| all pools, high friction rows | 60 m without | 18.4 % | 11.5 % to 26.9 % | 98 % | 0 % | 0 |
| all pools, high friction rows | 30 m without | 9.5 % | 6.0 % to 13.6 % | 42 % | 0 % | 0 |
| a quarter sides along | 60 m with the allowance | 2.5 % | 1.3 % to 4.2 % | 0 % | 30 % | 496 |
| a quarter sides along | 60 m without | 2.5 % | 1.3 % to 4.2 % | 0 % | 30 % | 496 |
| a quarter sides along | 30 m without | 3.5 % | 1.7 % to 5.5 % | 0 % | 9 % | 0 |
| a quarter sides across | 60 m with the allowance | 2.4 % | 1.3 % to 4.4 % | 0 % | 25 % | 956 |
| a quarter sides across | 60 m without | 2.4 % | 1.3 % to 4.4 % | 0 % | 25 % | 956 |
| a quarter sides across | 30 m without | 2.3 % | 1.1 % to 4.3 % | 0 % | 37 % | 502 |
| sill | 60 m with the allowance | 4.7 % | 2.2 % to 8.3 % | 1 % | 3 % | 0 |
| sill | 60 m without | 4.8 % | 2.3 % to 8.5 % | 1 % | 2 % | 0 |
| sill | 30 m without | 4.7 % | 2.3 % to 8.1 % | 1 % | 3 % | 0 |
| pass | 60 m with the allowance | 3.2 % | 1.5 % to 5.6 % | 0 % | 13 % | 0 |
| pass | 60 m without | 3.3 % | 1.5 % to 5.6 % | 0 % | 13 % | 0 |
| pass | 30 m without | 3.1 % | 1.3 % to 5.4 % | 0 % | 16 % | 0 |
| mixed | 60 m with the allowance | 3.2 % | 0.6 % to 7.0 % | 1 % | 26 % | 808 |
| mixed | 60 m without | 3.9 % | 1.1 % to 12.2 % | 9 % | 18 % | 808 |
| mixed | 30 m without | 2.6 % | 0.7 % to 6.4 % | 0 % | 35 % | 410 |
| mixed, the whole earlier than the sum | 60 m with the allowance | 5.5 % | 1.2 % to 13.5 % | 13 % | 12 % | 792 |
| mixed, the whole earlier than the sum | 60 m without | 7.1 % | 1.4 % to 24.3 % | 31 % | 8 % | 792 |
| mixed, the whole earlier than the sum | 30 m without | 4.4 % | 1.3 % to 12.2 % | 10 % | 13 % | 430 |
| all sides along, never left out | 60 m with the allowance | 0.7 % | 0.2 % to 1.5 % | 0 % | 100 % | 0 |
| all sides along, never left out | 60 m without | 0.7 % | 0.3 % to 1.5 % | 0 % | 99 % | 0 |
| all sides along, never left out | 30 m without | 1.6 % | 0.6 % to 3.2 % | 0 % | 65 % | 0 |
| all sides across, never left out | 60 m with the allowance | 0.4 % | 0.1 % to 0.9 % | 0 % | 100 % | 0 |
| all sides across, never left out | 60 m without | 0.5 % | 0.2 % to 1.0 % | 0 % | 100 % | 0 |
| all sides across, never left out | 30 m without | 0.5 % | 0.2 % to 1.2 % | 0 % | 100 % | 0 |
<!-- end -->

- **Valleys with sides break the early bound.** At 30 m along the grid it is missed 15 % of the time in the median
  valley and is broken in 87 % of them. Across the grid, where a bound exists at all, 31 %.
- **At 60 m the first failure is another one: the runs do not arrive.** With two of eight recorded runs never arriving,
  valleys of 6 to 12 such reaches have an arrival at their end in one case of ten. The allowance cannot mend a bound that
  does not exist. With "never" left out, the registered forecast misses its early bound 14 % of the time along the grid
  and 30 % across it.
- **Drops and high-friction pools break the late bound** and make the early bound empty: it is never missed, because
  it lies before every truth. That is the safe side, and it is still not what the forecast says.
- **One sill or one pass in a valley breaks no bound** (1 % of valleys, as many as sampling alone strains). Behind a
  pass the late bound is too wide in 13 to 16 % of valleys.
- **The pools of these families carry only the error of their time.** The error of their limit, 17 to 40 %, is not laid
  on here, so these rows are the kind half of what pools do; the other half is in section 8.
- **Mixed ground does not average out.** With kinds drawn evenly, the early bound at 30 m is broken in 46 % of valleys
  and too wide in 1 %. Gap 254 found the whole error of a valley earlier than the sum of its parts; with that taken off,
  18 % are broken and 15 % too wide.

At the first place of each valley, where one reach alone decides, the early bound:

<!-- table families first early -->
| Valleys | Forecast | Missed, median over valleys | 5th to 95th valley | Valleys where it is broken | too wide | Valleys without a bound |
|---|---|---|---|---|---|---|
| all even | 60 m with the allowance | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| all even | 60 m without | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| all even | 30 m without | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| all sides along | 60 m with the allowance | 10.7 % | 7.5 % to 14.6 % | 64 % | 0 % | 250 |
| all sides along | 60 m without | 25.0 % | 13.5 % to 46.6 % | 100 % | 0 % | 250 |
| all sides along | 30 m without | 10.9 % | 7.1 % to 49.0 % | 63 % | 0 % | 0 |
| all sides across | 60 m with the allowance | 13.2 % | 10.3 % to 18.4 % | 96 % | 0 % | 759 |
| all sides across | 60 m without | 32.4 % | 24.3 % to 37.5 % | 100 % | 0 % | 759 |
| all sides across | 30 m without | 36.4 % | 11.4 % to 45.9 % | 99 % | 0 % | 244 |
| all sides at 45 | 60 m with the allowance | 1.8 % | 0.4 % to 10.1 % | 6 % | 56 % | 121 |
| all sides at 45 | 60 m without | 1.8 % | 0.4 % to 18.3 % | 13 % | 56 % | 121 |
| all sides at 45 | 30 m without | 7.7 % | 1.8 % to 11.1 % | 14 % | 6 % | 121 |
| all drops | 60 m with the allowance | 0.0 % | 0.0 % to 2.1 % | 0 % | 94 % | 0 |
| all drops | 60 m without | 0.0 % | 0.0 % to 2.1 % | 0 % | 94 % | 0 |
| all drops | 30 m without | 1.3 % | 0.1 % to 3.6 % | 0 % | 68 % | 0 |
| all pools | 60 m with the allowance | 6.3 % | 3.6 % to 10.2 % | 6 % | 0 % | 0 |
| all pools | 60 m without | 6.3 % | 3.6 % to 10.2 % | 6 % | 0 % | 0 |
| all pools | 30 m without | 7.6 % | 4.2 % to 12.2 % | 18 % | 0 % | 0 |
| all pools, high friction rows | 60 m with the allowance | 0.0 % | 0.0 % to 3.2 % | 0 % | 86 % | 0 |
| all pools, high friction rows | 60 m without | 0.0 % | 0.0 % to 3.2 % | 0 % | 86 % | 0 |
| all pools, high friction rows | 30 m without | 1.5 % | 0.0 % to 5.2 % | 0 % | 57 % | 0 |
| a quarter sides along | 60 m with the allowance | 4.9 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| a quarter sides along | 60 m without | 4.9 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| a quarter sides along | 30 m without | 4.9 % | 3.3 % to 6.9 % | 0 % | 0 % | 0 |
| a quarter sides across | 60 m with the allowance | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| a quarter sides across | 60 m without | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| a quarter sides across | 30 m without | 4.9 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| sill | 60 m with the allowance | 4.8 % | 3.2 % to 6.8 % | 0 % | 0 % | 0 |
| sill | 60 m without | 4.8 % | 3.2 % to 6.8 % | 0 % | 0 % | 0 |
| sill | 30 m without | 4.8 % | 3.2 % to 6.8 % | 0 % | 0 % | 0 |
| pass | 60 m with the allowance | 4.8 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| pass | 60 m without | 4.8 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| pass | 30 m without | 4.8 % | 3.3 % to 6.8 % | 0 % | 0 % | 0 |
| mixed | 60 m with the allowance | 4.9 % | 0.0 % to 13.5 % | 15 % | 30 % | 165 |
| mixed | 60 m without | 4.9 % | 0.0 % to 33.7 % | 23 % | 30 % | 165 |
| mixed | 30 m without | 7.5 % | 0.7 % to 40.6 % | 29 % | 14 % | 51 |
| mixed, the whole earlier than the sum | 60 m with the allowance | 2.6 % | 0.0 % to 9.7 % | 4 % | 43 % | 202 |
| mixed, the whole earlier than the sum | 60 m without | 2.6 % | 0.0 % to 27.1 % | 20 % | 43 % | 202 |
| mixed, the whole earlier than the sum | 30 m without | 4.2 % | 0.1 % to 37.4 % | 16 % | 26 % | 65 |
| all sides along, never left out | 60 m with the allowance | 10.7 % | 7.1 % to 28.7 % | 62 % | 0 % | 0 |
| all sides along, never left out | 60 m without | 24.9 % | 13.2 % to 45.2 % | 100 % | 0 % | 0 |
| all sides along, never left out | 30 m without | 10.7 % | 7.1 % to 48.9 % | 62 % | 0 % | 0 |
| all sides across, never left out | 60 m with the allowance | 25.7 % | 11.0 % to 36.8 % | 98 % | 0 % | 0 |
| all sides across, never left out | 60 m without | 32.2 % | 24.6 % to 37.9 % | 100 % | 0 % | 0 |
| all sides across, never left out | 30 m without | 35.7 % | 11.0 % to 45.8 % | 98 % | 0 % | 0 |
<!-- end -->

**The three ways of laying the error on**, at the last place:

<!-- table readings -->
| Valleys | How the error enters | 60 m with the allowance: early | late | 30 m without: early | late |
|---|---|---|---|---|---|
| all sides along | by the ground | 10.1 % | 0.7 % | 15.0 % | 1.6 % |
| all sides along | half and half | 2.4 % | 0.6 % | 15.0 % | 1.5 % |
| all sides along | by the simulation | 1.0 % | 0.5 % | 14.9 % | 1.4 % |
| a quarter sides along | by the ground | 5.9 % | 2.5 % | 6.8 % | 3.5 % |
| a quarter sides along | half and half | 3.9 % | 2.3 % | 7.1 % | 3.3 % |
| a quarter sides along | by the simulation | 2.7 % | 2.3 % | 7.1 % | 3.2 % |
| all drops | by the ground | 0.0 % | 9.6 % | 1.3 % | 10.0 % |
| all drops | half and half | 0.0 % | 7.9 % | 1.3 % | 10.0 % |
| all drops | by the simulation | 0.0 % | 7.4 % | 1.2 % | 10.1 % |
| mixed | by the ground | 4.5 % | 3.2 % | 9.4 % | 2.6 % |
| mixed | half and half | 2.5 % | 1.6 % | 9.5 % | 2.2 % |
| mixed | by the simulation | 2.0 % | 1.3 % | 9.7 % | 2.1 % |
<!-- end -->

At 30 m the reading makes no difference: over nine reaches an error drawn anew for each simulation averages to its mean,
and the mean of the recorded errors is not zero. At 60 m with the allowance it does: if the error were noise, the
allowance, which takes the 90 % point of 32 pairs, would be large and the bound too wide. World (b) says which reading
is nearer (section 10).

## 6. The volume classes

30 m cells, at the last place, the error by the ground:

<!-- table classes -->
| Valleys, 30 m without an allowance | Whole range: early | Class 1: early | Class 4: early | Class 4 in A: early | Class 1 in B: early | Truths of class 4 before the whole-range early bound | Truths of class 1 after the whole-range late bound |
|---|---|---|---|---|---|---|---|
| all even | 4.8 % | 4.3 % | 4.2 % | 4.0 % | 2.5 % | 12.9 % | 9.9 % |
| all sides along | 15.0 % | 17.0 % | 17.1 % | 18.8 % | 14.8 % | 27.3 % | 3.2 % |
| a quarter sides along | 6.8 % | 7.4 % | 7.2 % | 7.6 % | 5.3 % | 16.4 % | 7.1 % |
| all drops | 1.3 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 4.6 % | 20.3 % |
| mixed | 9.4 % | 11.7 % | 10.5 % | 11.6 % | 8.1 % | 19.3 % | 3.5 % |
<!-- end -->

- Without any solver error the whole-range early bound is missed by 12.9 % of the largest slides. That is gap 150, found
  again in another way, and the reason for the classes.
- The classes mend that and nothing else. In a valley with sides a class's own early bound is missed 15 to 19 % of the
  time, a little more than the whole range's.
- In class 1 within regime B few simulations arrive, so its bounds rest on low ranks and are a little wide.

## 7. Places behind: a forecast conditioned on an upper place, and two branches

**On one path a later place is never reached first**, in the truth or in any simulation. What goes wrong is the time
between two places. The pre-registration lets a forecast be restricted to the simulations whose arrival at an upper
place fits what was seen there (section 2.3). Here the upper place is the first of the valley, seen within 5 % either
side, and the bounds are judged at the last.

First with one error only: the solver is right as far as the first place and wrong by one factor from there on.

<!-- table conditioned sweep -->
| Bound | -20 % | -10 % | -5 % | -3 % | -2 % | -1 % | +0 % | +1 % | +2 % | +3 % | +5 % | +10 % | +20 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| early | 0.3 % | 0.7 % | 1.0 % | 1.2 % | 1.4 % | 1.7 % | 2.0 % | 2.3 % | 2.8 % | 3.7 % | 11.6 % | 39.0 % | 57.9 % |
| late | 44.1 % | 25.9 % | 9.8 % | 4.2 % | 3.5 % | 3.1 % | 2.8 % | 2.6 % | 2.5 % | 2.4 % | 2.1 % | 1.5 % | 1.1 % |
<!-- end -->

Without any error both bounds are missed 2 to 3 % of the time: about 30 simulations fit, and the bound is then the
first or the last of them. The bounds are 1.55 apart in the median. **An error of 5 % below the place is enough for
about 10 %, and 10 % for 26 to 39 %.** What a forecast gains by seeing the flow upstream, it can only keep if the
solver's error is the same above and below.

**That is the worst place to be seen at: the first of the valley, with the whole path still below it.** The reviewing
agent repeated this sweep in a world of its own (section 15b) with the place seen further down. With an error of 5 %
below it the early bound is missed 13 % of the time when the place is the first, 7 % a quarter of the way down, 4 % half
way and 2 % at three quarters. With 10 % it is 44, 38, 23 and 4 %. What counts is the error in minutes below the place
against the width of the window in minutes, so a place seen close above the one asked about is safe with an error that
breaks the forecast from a place seen far above it.

With the recorded errors, by the ground:

<!-- table conditioned -->
| Valleys | Forecast | Early bound missed, median over valleys | Late bound missed | 95th valley | Valleys with one side above 30 %, of those judged | Late over early bound, median | Truths that no simulation fits | Truths with too few for a bound |
|---|---|---|---|---|---|---|---|---|
| all even | 60 m with the allowance | 1.6 % | 2.4 % | 5 % early, 6 % late | 0 of 300 | 1.55 | 221 | 11078 |
| all even | 60 m without | 1.6 % | 2.4 % | 5 % early, 6 % late | 0 of 300 | 1.55 | 221 | 11078 |
| all even | 30 m without | 1.6 % | 2.4 % | 5 % early, 6 % late | 0 of 300 | 1.55 | 221 | 11078 |
| all sides along | 60 m with the allowance | 0.3 % | 1.7 % | 4 % early, 3 % late | 0 of 26 | 2.04 | 14017 | 41337 |
| all sides along | 60 m without | 9.9 % | 3.1 % | 77 % early, 30 % late | 8 of 26 | 1.55 | 18161 | 38568 |
| all sides along | 30 m without | 9.8 % | 2.4 % | 86 % early, 86 % late | 137 of 300 | 1.54 | 2999 | 12783 |
| a quarter sides along | 60 m with the allowance | 5.2 % | 1.1 % | 25 % early, 3 % late | 5 of 133 | 1.65 | 185 | 38403 |
| a quarter sides along | 60 m without | 43.3 % | 1.1 % | 84 % early, 3 % late | 84 of 133 | 1.51 | 185 | 38403 |
| a quarter sides along | 30 m without | 9.9 % | 1.7 % | 84 % early, 5 % late | 80 of 300 | 1.53 | 185 | 10953 |
| all drops | 60 m with the allowance | 0.0 % | 1.2 % | 2 % early, 6 % late | 1 of 300 | 1.96 | 113 | 6214 |
| all drops | 60 m without | 1.9 % | 2.5 % | 91 % early, 81 % late | 144 of 300 | 1.58 | 503 | 19631 |
| all drops | 30 m without | 2.4 % | 2.7 % | 55 % early, 37 % late | 64 of 300 | 1.56 | 236 | 12858 |
| mixed | 60 m with the allowance | 0.5 % | 3.4 % | 85 % early, 64 % late | 14 of 51 | 1.65 | 12173 | 36812 |
| mixed | 60 m without | 1.5 % | 3.7 % | 100 % early, 97 % late | 31 of 49 | 1.48 | 13950 | 37140 |
| mixed | 30 m without | 3.8 % | 3.1 % | 95 % early, 88 % late | 83 of 166 | 1.48 | 5835 | 29659 |
<!-- end -->

- In valleys where every reach is of one kind the median valley is still near its promise, because the error above the
  place and below it are alike. Without the allowance the 95th valley is not: 55 to 91 % on one side. With it, the
  60 m forecast stays inside its promise there, for the truths that get a bound at all.
- Where one reach in four has sides, 27 % of valleys at 30 m miss one side more than 30 % of the time, and 63 % at 60 m
  without the allowance. With mixed ground it is half of them at 30 m.
- Many truths get no bound at all: fewer than 19 of the chosen simulations arrive at the last place. At 60 m with
  sides that is the usual case.

**Two branches.** A trunk of three reaches and two branches of three to five; the forecast's medians at the two ends
against the truth's:

<!-- table branches -->
| Branches | Cells | True medians 10 to 20 % apart | 20 to 50 % | more than 50 % |
|---|---|---|---|---|
| drawn | 60 m | 1 of 33 (3 %) | 0 of 44 (0 %) | 0 of 5 (0 %) |
| drawn | 30 m | 21 of 190 (11 %) | 4 of 247 (2 %) | 0 of 36 (0 %) |
| sides along against drops | 60 m | 73 of 126 (58 %) | 90 of 186 (48 %) | 3 of 25 (12 %) |
| sides along against drops | 30 m | 160 of 393 (41 %) | 54 of 526 (10 %) | 0 of 84 (0 %) |
| sides along against even | 60 m | 56 of 115 (49 %) | 30 of 188 (16 %) | 0 of 36 (0 %) |
| sides along against even | 30 m | 63 of 363 (17 %) | 21 of 531 (4 %) | 0 of 88 (0 %) |
<!-- end -->

## 8. The share that arrive

The forecast's share less the truth's at the last place, and how often it is wrong by more than the design's own
target:

<!-- table share -->
| Valleys | Cells | True share, median | Forecast less truth, median | 5th to 95th valley | Wrong by more than 0.04 | In a regime by more than 0.06 | Truth outside the published limits |
|---|---|---|---|---|---|---|---|
| all even | 60 m | 0.65 | +0.000 | -0.033 to +0.032 | 4 % | 3 % | 0 % |
| all even | 30 m | 0.65 | +0.000 | -0.033 to +0.032 | 4 % | 3 % | 0 % |
| all sides along | 60 m | 0.65 | -0.646 | -0.720 to -0.001 | 91 % | 90 % | 90 % |
| all sides along | 30 m | 0.65 | +0.001 | -0.035 to +0.033 | 5 % | 2 % | 0 % |
| all sides across | 60 m | 0.65 | -0.653 | -0.726 to -0.559 | 100 % | 100 % | 100 % |
| all sides across | 30 m | 0.65 | -0.648 | -0.721 to -0.004 | 92 % | 92 % | 92 % |
| all sides at 45 | 60 m | 0.65 | -0.625 | -0.719 to +0.018 | 72 % | 71 % | 70 % |
| all sides at 45 | 30 m | 0.65 | -0.625 | -0.719 to +0.018 | 72 % | 71 % | 70 % |
| all drops | 60 m | 0.66 | -0.000 | -0.033 to +0.031 | 4 % | 3 % | 0 % |
| all drops | 30 m | 0.66 | -0.000 | -0.033 to +0.031 | 4 % | 3 % | 0 % |
| all pools | 60 m | 0.65 | +0.001 | -0.031 to +0.033 | 4 % | 3 % | 0 % |
| all pools | 30 m | 0.65 | +0.001 | -0.031 to +0.033 | 4 % | 3 % | 0 % |
| all pools, high friction rows | 60 m | 0.66 | +0.000 | -0.033 to +0.033 | 4 % | 2 % | 0 % |
| all pools, high friction rows | 30 m | 0.66 | +0.000 | -0.033 to +0.033 | 4 % | 2 % | 0 % |
| a quarter sides along | 60 m | 0.66 | -0.050 | -0.715 to +0.026 | 52 % | 51 % | 50 % |
| a quarter sides along | 30 m | 0.66 | +0.001 | -0.034 to +0.033 | 5 % | 3 % | 0 % |
| a quarter sides across | 60 m | 0.65 | -0.650 | -0.725 to -0.525 | 96 % | 96 % | 96 % |
| a quarter sides across | 30 m | 0.65 | -0.520 | -0.704 to +0.024 | 51 % | 51 % | 50 % |
| sill | 60 m | 0.33 | -0.011 | -0.044 to +0.024 | 8 % | 8 % | 0 % |
| sill | 30 m | 0.33 | -0.011 | -0.042 to +0.021 | 7 % | 6 % | 0 % |
| pass | 60 m | 0.34 | +0.015 | -0.018 to +0.049 | 12 % | 12 % | 0 % |
| pass | 30 m | 0.34 | +0.020 | -0.012 to +0.054 | 17 % | 17 % | 0 % |
| mixed | 60 m | 0.53 | -0.432 | -0.709 to +0.008 | 82 % | 82 % | 81 % |
| mixed | 30 m | 0.53 | -0.027 | -0.685 to +0.022 | 44 % | 44 % | 41 % |
| mixed, the whole earlier than the sum | 60 m | 0.54 | -0.425 | -0.706 to +0.009 | 80 % | 80 % | 79 % |
| mixed, the whole earlier than the sum | 30 m | 0.54 | -0.029 | -0.685 to +0.022 | 46 % | 45 % | 43 % |
| all sides along, never left out | 60 m | 0.66 | +0.000 | -0.032 to +0.032 | 5 % | 3 % | 0 % |
| all sides along, never left out | 30 m | 0.66 | +0.000 | -0.032 to +0.032 | 5 % | 3 % | 0 % |
| all sides across, never left out | 60 m | 0.65 | +0.001 | -0.034 to +0.032 | 5 % | 3 % | 0 % |
| all sides across, never left out | 30 m | 0.65 | +0.001 | -0.034 to +0.032 | 5 % | 3 % | 0 % |
<!-- end -->

Even ground shows what sampling alone does: 4 % of valleys are off by more than 0.04. Drops and pools, which in these
families only change the time, leave the share alone. **Wherever a kind of ground has runs that never arrive, the share
at the end of a valley is wrong by nearly all of itself,** and the truth lies outside the published limits, which are
meant to be wide.

**At a rise**, one sill in an even valley and nothing else laid on, against how far the solver has its limit moved:

<!-- table rise -->
| Limit moved by | Depth goes with the volume to the power | Share: forecast less truth, median | 5th to 95th valley | Wrong by more than 0.04 | Truth outside the limits | Early bound missed behind it | Late bound missed |
|---|---|---|---|---|---|---|---|
| -40.0 % | 0.333 | +0.157 | +0.108 to +0.202 | 100 % | 0 % | 7.2 % | 0.8 % |
| -25.0 % | 0.333 | +0.092 | +0.052 to +0.129 | 98 % | 0 % | 6.2 % | 1.4 % |
| -17.0 % | 0.333 | +0.060 | +0.021 to +0.093 | 80 % | 0 % | 5.7 % | 2.1 % |
| -9.0 % | 0.333 | +0.031 | -0.001 to +0.064 | 31 % | 0 % | 5.2 % | 3.0 % |
| -5.0 % | 0.333 | +0.015 | -0.015 to +0.049 | 11 % | 0 % | 5.1 % | 3.6 % |
| -2.0 % | 0.333 | +0.005 | -0.025 to +0.038 | 6 % | 0 % | 5.0 % | 4.2 % |
| +0.0 % | 0.333 | -0.002 | -0.030 to +0.033 | 4 % | 0 % | 4.9 % | 4.5 % |
| +2.0 % | 0.333 | -0.008 | -0.038 to +0.029 | 5 % | 0 % | 4.8 % | 5.0 % |
| +4.7 % | 0.333 | -0.017 | -0.046 to +0.017 | 10 % | 0 % | 4.6 % | 5.4 % |
| +6.6 % | 0.333 | -0.022 | -0.052 to +0.012 | 17 % | 0 % | 4.6 % | 5.8 % |
| +10.0 % | 0.333 | -0.032 | -0.062 to +0.002 | 33 % | 0 % | 4.4 % | 7.0 % |
| -40.0 % | 1 | +0.104 | +0.061 to +0.148 | 99 % | 0 % | 6.5 % | 1.2 % |
| -25.0 % | 1 | +0.060 | +0.025 to +0.101 | 79 % | 0 % | 5.8 % | 2.1 % |
| -17.0 % | 1 | +0.039 | +0.007 to +0.077 | 46 % | 0 % | 5.4 % | 2.6 % |
| -9.0 % | 1 | +0.020 | -0.012 to +0.055 | 18 % | 0 % | 5.1 % | 3.5 % |
| -5.0 % | 1 | +0.011 | -0.021 to +0.046 | 11 % | 0 % | 4.9 % | 3.9 % |
| -2.0 % | 1 | +0.004 | -0.029 to +0.039 | 6 % | 0 % | 4.8 % | 4.4 % |
| +0.0 % | 1 | -0.000 | -0.032 to +0.033 | 5 % | 0 % | 4.8 % | 4.8 % |
| +2.0 % | 1 | -0.004 | -0.038 to +0.030 | 6 % | 0 % | 4.6 % | 5.0 % |
| +4.7 % | 1 | -0.009 | -0.044 to +0.024 | 7 % | 0 % | 4.6 % | 5.3 % |
| +6.6 % | 1 | -0.013 | -0.048 to +0.020 | 9 % | 0 % | 4.5 % | 5.7 % |
| +10.0 % | 1 | -0.020 | -0.055 to +0.012 | 16 % | 0 % | 4.4 % | 6.2 % |
<!-- end -->

- The recorded sills (limit 1 to 7 % too high) leave the share within 0.04 in 83 to 95 % of valleys. The published
  limits hold the truth in every one.
- The recorded pools (17 to 40 % too low) put it wrong in 80 to 100 % of valleys, by 0.06 to 0.16 in the median.
- The recorded passes (3 to 8 % too low) in roughly 8 to 25 %; the family with one pass has 12 and 17 %.
- **All of this takes the limit to act on the head of the flow, depth and speed together.** The stored limits are in
  per cent of the depth of a release, and no record says how one becomes the other far down a path. In the second
  agent's world, with the limit acting on the depth alone, the same error moves the share about twice as far: 5 % then
  puts a fifth to a quarter of valleys wrong and 9 % nearly all (section 15).
- How a volume becomes a depth at a rise far down a path is a convention of this world. With the depth going with the
  volume itself and not its cube root, every figure is smaller by about a third.
- Behind a rise the late bound is missed a little more often (5 to 7 %) when the solver's limit is too high, because
  the solver has lost the slow crossings.
- This world's slowing close above a limit is gentler than the stored runs: on bed S1 they hold a sill crossed 1.6 to
  6 times as late by the solver at 1.05 times the limit, on S2 to S4 1.07 to 2.1 times (the second agent's reading). So the harm near a limit is understated here.

## 9. Would widening help?

How far the raw early bound lies behind the truth's 5 % point, and the factor that would bring it back in 95 % of the
valleys of a family:

<!-- table widening -->
| Valleys | Cells | Raw early bound over the truth's 5 % point, median | Factor that brings it back in 95 % of valleys | Share of the early time given away | Valleys without a bound |
|---|---|---|---|---|---|
| all even | 60 m | -0.5 % | 1.05 | 5 % | 0 |
| all even | 30 m | -0.5 % | 1.05 | 5 % | 0 |
| all sides along | 60 m | 47.8 % | 1.62 | 38 % | 902 |
| all sides along | 30 m | 22.2 % | 1.43 | 30 % | 0 |
| all sides across | 60 m | none | none | none | 1000 |
| all sides across | 30 m | 53.4 % | 1.75 | 43 % | 916 |
| all sides at 45 | 60 m | -6.7 % | 1.05 | 5 % | 703 |
| all sides at 45 | 30 m | 5.7 % | 1.12 | 11 % | 703 |
| all drops | 60 m | -27.1 % | 1.00 | 0 % | 0 |
| all drops | 30 m | -13.7 % | 1.00 | 0 % | 0 |
| all pools | 60 m | 3.6 % | 1.10 | 9 % | 0 |
| all pools | 30 m | 6.8 % | 1.14 | 12 % | 0 |
| all pools, high friction rows | 60 m | -26.0 % | 1.00 | 0 % | 0 |
| all pools, high friction rows | 30 m | -12.8 % | 1.00 | 0 % | 0 |
| a quarter sides along | 60 m | 11.8 % | 1.23 | 18 % | 496 |
| a quarter sides along | 30 m | 4.8 % | 1.19 | 16 % | 0 |
| a quarter sides across | 60 m | 14.6 % | 1.25 | 20 % | 956 |
| a quarter sides across | 30 m | 15.0 % | 1.29 | 23 % | 502 |
| sill | 60 m | -0.4 % | 1.05 | 5 % | 0 |
| sill | 30 m | -0.2 % | 1.06 | 5 % | 0 |
| pass | 60 m | 0.4 % | 1.06 | 6 % | 0 |
| pass | 30 m | 0.3 % | 1.06 | 6 % | 0 |
| mixed | 60 m | 3.0 % | 1.20 | 16 % | 808 |
| mixed | 30 m | 9.5 % | 1.30 | 23 % | 410 |
| mixed, the whole earlier than the sum | 60 m | -6.4 % | 1.18 | 15 % | 792 |
| mixed, the whole earlier than the sum | 30 m | 0.6 % | 1.19 | 16 % | 430 |
| all sides along, never left out | 60 m | 46.8 % | 1.62 | 38 % | 0 |
| all sides along, never left out | 30 m | 22.5 % | 1.44 | 30 % | 0 |
| all sides across, never left out | 60 m | 58.9 % | 1.69 | 41 % | 0 |
| all sides across, never left out | 30 m | 55.7 % | 1.75 | 43 % | 0 |
<!-- end -->

- Even ground needs 1.05 only because a bound from 640 draws scatters.
- Valleys with sides need 1.4 at 30 m along the grid and 1.6 to 1.75 at 60 m or across it. The early bound is then 30 to
  43 % earlier on every path. On a path without sides that bound lies before every truth, and it has said nothing.
- Widening mends no place that the runs do not reach, no share, and no order. And the factor is the worst of eight
  made-up valleys, which `NOT_BEFORE.md` already showed to be no bound: a second agent built valleys beyond it.
- Only the early bound's factor was worked out; the plan asked for each bound.
- It would be a model-error term by another name. The pre-registration allows one only from five reference events
  (section 3.3), and that is not changed here.

## 10. World (b): real runs on two strips

<!-- table strips -->
| Strip | Station | Cells | Truth arrives | Solver arrives | Never where the truth does | Only the solver | Error, median | 5th to 95th draw | Error, mean in the logarithm | Scatter between draws, in the logarithm | Left out one by one: before the early bound and after the late |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B | 1 | 60 m | 71 of 80 | 69 | 2 | 0 | 14.2 % | 6.2 % to 37.4 % | 16.7 % | 0.111 | 13 and 0 of 71 |
| B | 1 | 30 m | 71 of 80 | 70 | 1 | 0 | 8.8 % | 4.5 % to 21.9 % | 10.2 % | 0.051 | 9 and 2 of 71 |
| B | 2 | 60 m | 60 of 80 | 59 | 1 | 0 | 7.9 % | 3.8 % to 21.0 % | 9.5 % | 0.051 | 5 and 2 of 60 |
| B | 2 | 30 m | 60 of 80 | 60 | 0 | 0 | 3.9 % | 2.3 % to 11.7 % | 4.9 % | 0.032 | 5 and 3 of 60 |
| B | 3 | 60 m | 55 of 80 | 53 | 2 | 0 | 7.4 % | 5.5 % to 16.1 % | 8.9 % | 0.062 | 4 and 0 of 55 |
| B | 3 | 30 m | 55 of 80 | 54 | 1 | 0 | 3.6 % | 2.5 % to 6.9 % | 4.0 % | 0.020 | 2 and 0 of 55 |
| B | 4 | 60 m | 54 of 80 | 52 | 2 | 0 | 6.8 % | 5.2 % to 14.2 % | 7.5 % | 0.026 | 4 and 2 of 54 |
| B | 4 | 30 m | 54 of 80 | 53 | 1 | 0 | 3.6 % | 2.2 % to 6.5 % | 3.9 % | 0.020 | 2 and 2 of 54 |
| C | 1 | 60 m | 55 of 80 | 54 | 1 | 0 | 11.1 % | 3.7 % to 21.6 % | 13.5 % | 0.110 | 9 and 1 of 55 |
| C | 1 | 30 m | 55 of 80 | 54 | 1 | 0 | 6.6 % | 2.9 % to 11.6 % | 7.1 % | 0.030 | 3 and 1 of 55 |
| C | 2 | 60 m | 45 of 80 | 46 | 0 | 1 | 3.0 % | 0.3 % to 9.8 % | 3.7 % | 0.034 | 3 and 1 of 45 |
| C | 2 | 30 m | 45 of 80 | 46 | 0 | 1 | -1.0 % | -3.6 % to 2.0 % | -1.0 % | 0.020 | 2 and 1 of 45 |
| C | 3 | 60 m | 45 of 80 | 46 | 0 | 1 | 2.2 % | -9.9 % to 8.3 % | 1.3 % | 0.074 | 3 and 2 of 45 |
| C | 3 | 30 m | 45 of 80 | 45 | 0 | 0 | -2.4 % | -6.4 % to 1.2 % | -3.2 % | 0.067 | 2 and 2 of 45 |
| C | 4 | 60 m | 45 of 80 | 45 | 1 | 1 | -0.2 % | -11.7 % to 6.7 % | -0.7 % | 0.065 | 2 and 2 of 45 |
| C | 4 | 30 m | 45 of 80 | 45 | 0 | 0 | -2.6 % | -8.1 % to 1.3 % | -2.9 % | 0.040 | 2 and 2 of 45 |
<!-- end -->

<!-- table strip spread -->
| Strip | Station | Truth arrives | By the function | Late over early bound, real runs | by the function | Allowance, early | late |
|---|---|---|---|---|---|---|---|
| B | 1 | 71 | 57 | 2.38 | 4.97 | 0.096 | 0.000 |
| B | 2 | 60 | 57 | 2.12 | 4.97 | 0.125 | 0.000 |
| B | 3 | 55 | 57 | 2.18 | 4.97 | 0.091 | 0.000 |
| B | 4 | 54 | 57 | 2.44 | 4.97 | 0.051 | 0.000 |
| C | 1 | 55 | 56 | 2.21 | 6.91 | 0.087 | 0.000 |
| C | 2 | 45 | 56 | 2.14 | 6.91 | 0.114 | 0.235 |
| C | 3 | 45 | 56 | 3.71 | 6.91 | 0.253 | 0.073 |
| C | 4 | 45 | 56 | 4.07 | 6.91 | 0.100 | 0.266 |
<!-- end -->

Eighty draws on each strip, run three times each: the truth and the solver at 60 and at 30 m. Four stations, one after
each stretch. The last column takes the bounds from the solver's runs of all draws but one and asks where the truth of
the one left out lies; with some 50 truths it sees only a gross break.

**What it says about world (a).**

1. **The real spread is about half as wide in the logarithm as the function's.** On strip B the truth's late bound is
   2.1 to 2.4 times its early bound where the function gives 5.0; on C 2.1 to 4.1 where it gives 6.9. These strips are
   short and begin with a deep release, whose first rush depends little on friction; the function has only
   the steady speed, which depends on it fully. **So world (a) is not a fair picture of the width here, and it errs to
   the kind side:** with a factor of two between the bounds the early bound is strained from a lateness of 4 % and
   broken from 6 % (section 4, the table against the width). Whether a path of 100 km is more like the strips or more
   like the function, this work cannot say.
2. **The error at a place has a mean that is as large as its scatter between draws, or larger, at the stations where
   it matters.** Strip B at 30 m: means of 4 to 10 % late, scatter 0.02 to 0.05 in the logarithm. At 60 m the first
   stations scatter by 0.11. On C's lower stations the mean is 1 to 3 % and the scatter 0.04 to 0.07. This does not
   prove the reading "by the ground" (section 14, item 14), and these strips have no sides.
3. **The solver seldom fails to arrive where the truth does:** 0 to 2 draws of 80. The share that arrive is within
   0.07 of the truth's, which 80 truths cannot tell from right.

**A library of the registered size,** 640 draws of their own run by the solver on the same strips, with the 80 reference
runs as the truths. This is the registered rule on real runs, on made-up ground:


<!-- table full -->
| Strip | Station | Forecast | whole: before the early bound and after the late | A: before the early bound and after the late | B: before the early bound and after the late | class 1: before the early bound and after the late | class 4: before the early bound and after the late | Share that arrive, forecast against truth |
|---|---|---|---|---|---|---|---|---|
| B | 1 | 60 m with the allowance | 8 and 3 of 71 | 4 and 0 of 33 | 5 and 1 of 38 | none | none | 0.84 against 0.89 |
| B | 1 | 60 m without | 18 and 3 of 71 | 10 and 0 of 33 | 7 and 1 of 38 | none | none | 0.84 against 0.89 |
| B | 1 | 30 m without | 9 and 3 of 71 | 5 and 0 of 33 | 6 and 2 of 38 | none | none | 0.85 against 0.89 |
| B | 2 | 60 m with the allowance | 2 and 3 of 60 | 2 and 0 of 33 | 2 and 1 of 27 | none | none | 0.78 against 0.75 |
| B | 2 | 60 m without | 9 and 3 of 60 | 4 and 0 of 33 | 5 and 1 of 27 | none | none | 0.78 against 0.75 |
| B | 2 | 30 m without | 5 and 3 of 60 | 4 and 0 of 33 | 4 and 1 of 27 | none | none | 0.78 against 0.75 |
| B | 3 | 60 m with the allowance | 2 and 0 of 55 | 1 and 0 of 33 | 3 and 0 of 22 | none | none | 0.75 against 0.69 |
| B | 3 | 60 m without | 5 and 0 of 55 | 4 and 0 of 33 | 5 and 0 of 22 | none | none | 0.75 against 0.69 |
| B | 3 | 30 m without | 3 and 1 of 55 | 2 and 1 of 33 | 4 and 0 of 22 | none | none | 0.76 against 0.69 |
| B | 4 | 60 m with the allowance | 2 and 2 of 54 | 1 and 0 of 33 | 2 and 0 of 21 | none | none | 0.75 against 0.68 |
| B | 4 | 60 m without | 4 and 2 of 54 | 2 and 0 of 33 | 5 and 0 of 21 | none | none | 0.75 against 0.68 |
| B | 4 | 30 m without | 2 and 2 of 54 | 1 and 1 of 33 | 3 and 0 of 21 | none | none | 0.75 against 0.68 |
| C | 1 | 60 m with the allowance | 3 and 1 of 55 | 3 and 1 of 44 | none | none | none | 0.62 against 0.69 |
| C | 1 | 60 m without | 10 and 1 of 55 | 9 and 1 of 44 | none | none | none | 0.62 against 0.69 |
| C | 1 | 30 m without | 3 and 2 of 55 | 3 and 1 of 44 | none | none | none | 0.63 against 0.69 |
| C | 2 | 60 m with the allowance | 0 and 0 of 45 | 0 and 1 of 43 | none | none | none | 0.58 against 0.56 |
| C | 2 | 60 m without | 3 and 0 of 45 | 3 and 1 of 43 | none | none | none | 0.58 against 0.56 |
| C | 2 | 30 m without | 3 and 1 of 45 | 2 and 1 of 43 | none | none | none | 0.57 against 0.56 |
| C | 3 | 60 m with the allowance | 1 and 0 of 45 | 0 and 1 of 43 | none | none | none | 0.53 against 0.56 |
| C | 3 | 60 m without | 3 and 0 of 45 | 3 and 2 of 43 | none | none | none | 0.53 against 0.56 |
| C | 3 | 30 m without | 2 and 1 of 45 | 2 and 2 of 43 | none | none | none | 0.54 against 0.56 |
| C | 4 | 60 m with the allowance | 1 and 0 of 45 | 0 and 0 of 43 | none | none | none | 0.54 against 0.56 |
| C | 4 | 60 m without | 3 and 0 of 45 | 3 and 1 of 43 | none | none | none | 0.54 against 0.56 |
| C | 4 | 30 m without | 2 and 0 of 45 | 2 and 2 of 43 | none | none | none | 0.54 against 0.56 |
<!-- end -->

- **Strip B, first station:** the 30 m runs are 10 % late in the mean, and 9 of 71 truths come before the early bound
  where 3.5 are promised (13 %; chance alone gives nine or more about once in a hundred). Without the allowance the
  60 m runs miss 18 of 71. With it, 8 of 71.
- At the other stations the counts are within what chance gives for a bound that keeps its promise, except 60 m
  without the allowance (9 of 60, 10 of 55).
- So the real runs show the same thing as world (a), at the size that the narrower real spread predicts: a solver that
  is 10 % late breaks the early bound, and the allowance takes away the part that the 30 m runs do not share.
- The classes have too few truths to be judged.

## 11. The requirement

**A solver is good enough for this forecast, as far as its own equations go, if on the scoreboard of
`claude/solver-candidate` (`reports/runout/CANDIDATE_PLAN.md`, section 3), at the cell size of the ensemble's main runs:**

| | Requirement | Scoreboard part | Why this number |
|---|---|---|---|
| R1 | Every arrival is within 5 % of its reference, late or early, in every valley and at every angle (0, 14, 31 and 45 degrees, and with the grid moved) | `valleys`, arrival in per cent | Above 6 % late the early bound of a class within a regime is strained, above 9 % broken; above 8 % and 13 % for the whole range (section 4). Early errors do the same to the late bound |
| R2 | No run never arrives where the reference does | `valleys` and `rises`, runs that never arrive | One such reach ends the path for every simulation: the share is wrong by all of itself and there is no bound (sections 5 and 8) |
| R3 | The limit of a rise is within 3 % of the reference's; for a pass, the reference's limit over the solver's, less one | `rises`, the limit | With the limit acting on the head, 5 % leaves the share within 0.04 in about nine valleys of ten and 2 % cannot be told from no error (section 8). With it acting on the depth alone the tolerance is about half (section 15). Which holds far down a path is not known, so the smaller figure is asked |
| R4 | At 1.25 times the limit the arrival meets R1. At 1.10 times the candidate's own 15 % stands | `rises`, arrival at fixed amounts | Few truths lie that close to a limit. This world understates the harm there, so no sharper figure is claimed |
| R5 | Flights of drops, pools and strips without sides meet R1 as well | `harm` | Drops break the late bound from about 9 % early |
| R6 | Only for a forecast conditioned on an upper place: the errors on any two beds differ by no more than 3 points | all parts, the spread between beds | An error of 5 % below the place takes a bound from 2 to 3 % up to about 10 % (section 7) |

- **It is stated at the cell size of the main runs.** Under the registered plan (60 m with the allowance) R1 and R6 may
  be met by the 30 m runs instead, if the 60 m runs differ from them alike in nine pairs of ten; R2 and R3 must hold at
  60 m too. The scoreboard measures valleys at 30 and 15 m and rises at 60 and 30 m. **So for the registered 60 m plan,
  R2 in a valley cannot be read from the scoreboard as it is planned**; R1 can, through the 30 m runs.
- **The 5 % of R1 is for the average library.** The rates behind it are means over valleys. One library of 640 scatters
  about them: with no error at all, about one valley in forty has a class within a regime missed more than 10 % of the
  time, and in the second agent's world a lateness of 5 % makes that one in five.
- **It is absolute, and the candidate's own limits are relative.** Its B1 asks that the mean error in valleys fall by a
  third and that the worst be no worse. Solver v0.7.0 is 9 to 100 % late at 30 m along the grid, so a candidate can meet
  B1 and be far outside 5 %. Its B2 for sills (limit within 5 % at 60 m, 3 % at 30 m) is R3 at 30 m and a little less
  at 60 m. Its B3 for pools (the error of the limit halved) is not enough: half of 17 to 40 % is still far outside.
- **v0.7.0 against it.** R1: missed in every valley with sides at 60 and 30 m, at every angle but for single valleys at
  45 degrees. At 15 m it is 3.5 to 29 % late along the grid, 13 to 54 % at 14 and 31 degrees and 9 to 48 % at 45; at
  7.5 m 4.4 to 19 %, 10 to 32 % and 14 to 23 %; at 3.75 m, run along the grid only, 3.7 to 13 %, with two valleys of
  eight inside 5 %. Missed on drops at 60 and 30 m (4 to 46 % early) and met at 15 m along the grid. On the two strips of world (b), which have no sides, the mean error at 30 m is 4 to 10 % late on B and 7 % late to 3 % early on C, so R1 is missed at two stations of eight; at 60 m it is 8 to 17 % late on B. R2: missed
  at 60 m at every angle, and at 30 m at 14, 31 and 45 degrees. R3: at sills 1.9 to 4.7 % at 30 m and up to 6.6 % at
  60 m, so missed narrowly; missed at pools (17 to 40 %) and passes (3 to 8 %). R4: missed at 60 m, where the stored
  runs hold a sill crossed 5 to 16 % late at 1.25 times its limit (the second agent's reading of the record, which I
  did not repeat).
- **It is necessary and not sufficient.** It is about the solver against its own equations on made-up beds. A solver
  that meets it gives a forecast that says the truth about the equations. Whether the equations say the truth about a
  flow is the benchmark's question.
- **It holds for the cheap world's spread, and the real runs had a narrower one.** On the two strips the bounds were a
  factor of about two apart, not four, and there the early bound is strained from 4 % and broken from 6 %. **So 5 % is
  the least that can be asked, and 3 % is what the strips ask.** A candidate that reaches 5 % and not 3 % is good
  enough only where the spread is as wide as the cheap world's.

## 12. What 884 runs of v0.7.0 would be worth

This is a finding and not an answer to Q3, Q4 or Q5.

**As a forecast: less than it would say of itself, at either cell size, on any path that has reaches with sides or
drops, and behind pools.** At 60 m, as registered, the runs would mostly not arrive behind reaches with sides, so the
share that arrive would be wrong and many places would have no bounds. At 30 m the early bound, which says 5 %, would be
missed about 15 % of the time behind reaches with sides along the grid. Across the grid, and at 45 degrees, most such
valleys would have no arrival at 30 m either (nine in ten and seven in ten), and where there is a bound across the grid
it would be missed about 30 % of the time. Behind drops the late bound would be missed about 10 % of the time. Behind
pools the share that arrive would be wrong. On even ground and at a single sill it would keep its promise. Nobody knows
how much of a real path is of which kind, but mountain valleys have sides.

**As a trial of the method:** the runs would still show what they were designed to show about the simulator against
itself: the gates, test A of the classes, the cost, the bed. None of that depends on the solver being right, and none
of it is changed by this work. G-grid would probably report what is found here, since it compares 60 with 30 m.

**What would change that:** a solver that meets section 11. The finer grid alone does not: at 15 m v0.7.0 is still 3.5
to 29 % late in the valleys with sides along the grid and 9 to 54 % at an angle to it.

## 13. Predictions against results

The plan's eleven, written before any number.

| | Prediction, short | Chance given | Result |
|---|---|---|---|
| 1 | 20 % late everywhere: early bound missed 10 to 20 %, late 1 to 3 % | 3 in 5 | **Held**: 13.5 % and 1.9 % |
| 2 | Early bound breaks at a lateness of 5 to 15 % for the whole range, at a smaller one for a class within a regime | 1 in 2 | **Held in part**: 12.6 % for the whole range and about 9 % in regime A; in regime B a class breaks later, at 13 to 16 % |
| 3 | Scatter of 20 % alone moves either rate by less than 2 points | 4 in 5 | **Failed narrowly**: the early rate falls by 2.1 points, the late by 1.8. Scatter does not drown, it widens |
| 4 | 60 m with the allowance: early bound broken in more than half of valleys with a reach with sides; too wide in more than half of those with drops and pools only | 3 in 5 | **Failed for the most part**: what fails first is that the runs do not arrive. Where a bound exists it is broken in 52 % of valleys that are all sides, in 1 % with a quarter, in 4 % of mixed ones. Drops: too wide in all; low-friction pools: in none |
| 5 | 30 m without an allowance is broken in more valleys with sides than 60 m with it | 1 in 2 | **Held**: 87 against 52 %, 17 against 1 % |
| 6 | Conditioned on an upper place, a bound is missed more than 30 % of the time in most valleys where the ground changes | 2 in 3 | **Failed as stated**: in 27 % of valleys with a quarter of sides at 30 m and in 50 % of mixed ones; in 63 % only at 60 m without the allowance |
| 7 | Share right within 0.04 behind a sill, wrong by more than 0.06 behind pools, by more than 0.3 where the solver never arrives | 3 in 5 | **Held**, at the edge for pools whose limit is 17 % off (0.060) |
| 8 | Widening gives away more than a third of the early time at 30 m and more than half at 60 m | 1 in 2 | **Failed**: 30 % at 30 m along the grid and 38 to 41 % at 60 m; 43 % across the grid |
| 9 | World (b): spread within a factor 1.5 of the function's, and more than half of the variance of the error common to all draws | 1 in 2 | **Failed in its first half; its second half was not tested.** The real spread is narrower than the function's by a factor of 2.0 to 2.3 on strip B and 1.7 to 3.2 on C. The figure meant for the second half could not decide it (section 14, item 14) |
| 10 | The other agent's world puts the breaking lateness within a factor 1.5 of mine | 3 in 5 | **Held**: 12.4 against 12.6 % for the whole range, 8.6 against 9.1 % for class 4 in regime A |
| 11 | The requirement asks for more than the candidate's B1 and B2: about 5 % in valleys with sides | 1 in 2 | **Held** |

## 14. Where the work left its plan

1. **The slowing close above a sill is logarithmic and not `c / (head/height - 1)`.** The stored sill runs give the
   reference 1.29 to 1.43 times as long at 1.05 times the limit as at 1.25 times, which the plan's form does not fit. The
   constant is 0.227.
2. **Three parts were added that the plan does not name:** the sweep of a forecast conditioned on an upper place
   (section 7), the table against the width of the spread (section 4), and a library of the registered size run by the
   solver on the two strips (section 10). They were added after the first results were seen, so they are not
   predictions kept.
3. **World (b) has 80 draws on each strip and not 96.** The plan's own timing rule cut it: a draw whose flow stops or
   creeps costs 40 to 140 s in the reference scheme, not the few seconds of the first four. All runs of this work took
   about 1.7 core-hours.
4. **The share at a rise was also run with the depth going with the volume itself,** to show what the convention does.
5. **Pools take their low-friction rows for every simulation,** and the high-friction rows are a family of their own:
   the record's high friction lies outside the registered range.
6. **"Never" at 60 m is shown both ways** (section 3).
7. **"Half and half"** means that each simulation takes the ground's draw or one of its own with a chance of one half.
   "By the simulation" draws anew for every reach and every simulation. The scatter of section 4 is another thing: one
   factor for a simulation's whole path.
8. **4,000 truths a valley** and not 2,000.
9. **The six draws on valleys with sides were not run.** The budget went to the library on the strips.
10. **"The registered forecast" here has the grid's allowance only.** The registered code adds a second allowance, for
    the second bed, to the first, and uses the sum for a conditioned forecast too. So the real bounds are wider than
    these by an amount that this work does not know. Below 19 arrivals the code publishes the extremes with a note;
    "no bound" here means no 5 % bound.
11. **The families with pools lay on the error of their time and not of their limit.** Pools are reaches here, not
    rises. The error of their limit is shown only in the sweep at one rise (section 8).
12. **The widening factor was worked out for the early bound only.**
13. **The sweeps give means over valleys and the families medians,** as each table says.
14. **World (b) cannot say whether the error is common to all draws as prediction 9 wanted.** The figure first chosen,
    the squared mean of the error over its mean square, is high for any error whose mean is not zero, noise included;
    the second agent showed that with the recorded errors redrawn for every draw. The record now holds the mean and the
    scatter between draws instead.

## 15. What the second agent found

A fresh agent (model `opus`) that had no part in the work was given the plan and these rules. **First it wrote its own
small world from the plan's words alone, without opening the program, the record or this page.** Its numbers are its
own, from its own scratch program, which is not in the repository; they are in no table here.

**Where its world agrees.** 400 valleys, 2,000 truths each, its own seed.

| | Its world | This record |
|---|---|---|
| Truth's late over early bound, whole range | 3.94 | 4.0 |
| 20 % late: early bound missed, whole range | 13.6 % | 13.5 % |
| the same, class 4 in regime A | 17.0 % | 16.9 % |
| Early bound broken from, whole range | 12.4 % | 12.6 % |
| the same, class 4 in regime A | 8.6 % | 9.1 % |
| Scatter of 20 % alone: early, late | 2.6 %, 3.0 % | 2.7 %, 3.0 % |
| Error at 60 m only, with the allowance: early | 4.8 % | 4.8 % |
| Conditioned, 5 % late below the place: early | 15.7 % | 11.6 % |
| Conditioned, 10 % late | 45.1 % | 39.0 % |

It derived the closed form on its own (a trapezoid in the logarithm for regime A) and got 14.8 % for 20 % late, and a
breaking point of 6.6 % for class 4 in A where mine counts 9.1 %: its form leaves the friction out.

**What it found, and what was done.**

From its own world, before it read mine:

1. **The tolerance of a conditioned forecast is mostly the half-width of its window.** In its world the bound breaks
   between 3 and 5 % with a window of 5 % either side, between 5 and 10 % with 10 %, below 3 % with 2 %. *Done:* the
   window is named wherever the figure is given, and R6 is tied to it.
2. **How far a moved limit moves the share depends on what the limit acts on.** Acting on the depth alone, the same
   error does about twice as much as acting on the head. *Done:* said in sections 1 and 8, and R3 asks 3 % and not 5 %.
3. **An error drawn anew for every reach and simulation does not hide a common error; one factor for a whole path
   does.** *Done:* section 14 says which is which.
4. **The depth-volume exponent moves the breaking point of the whole range from 9 to 21 %; the narrowest selection
   moves only from 8.5 to 12 %.** *Done:* R1 rests on the narrowest selection, as before.
5. **The edge of 8 % is borrowed from a gate that allows for sampling.** On a steady error it calls 1.6 times the
   promise "kept". *Not changed:* the plan fixed it; the tables give the rates themselves.
6. **A count over valleys mixes the luck of a library with the solver's error.** *Done:* every such table has the row
   "all even" beside it, and section 11 says that R1 is for the average library.
7. **In regime A nothing stops on even ground, because the smallest fall equals the regime's edge.** So the share in
   regime A is right there by construction. *Noted here.*
8. **The world's speeds are not physical, and its run-out leaves out the turbulent drag.** *Noted in section 16.*

From reading the program, the record and the page:

9. **Pools were said both to fail and to keep the promise.** The families with pools never lay on the error of the
   limit. *Done:* pools are out of every "keeps" sentence; sections 1, 5, 12 and 14 say what was laid on.
10. **High-friction pools were held against the forecast though the plan never draws that friction.** *Done:* removed
    from sections 1 and 12 and from the ADR.
11. **"Misses R1 at every cell size, 3.75 m included" was false:** two valleys of eight are inside 5 % there, along the
    grid. *Done.*
12. **"At 15 m 3.5 to 29 %" was along the grid only.** *Done:* the angles are given.
13. **"R1 met on strips without sides" was false as written.** *Done:* the strips of world (b) are given with their own figures.
14. **The row of v0.7.0 left out R2 at 45 degrees and R4.** *Done.*
15. **"About sixty times" was the widest width tried, not the answer.** *Done:* a width was added; about thirty.
16. **"1.5 to 1.8 times as long" was 1.29 to 1.43.** *Done.*
17. **The limits of passes were converted wrongly,** as a share of the pass's height and not of the head: 3.6 to 8.6 %
    where 3.3 to 7.8 % is right. *Done:* the program is corrected, the family with a pass was run again (wrong by more
    than 0.04 in 12 and 17 % of valleys, before 15 and 22 %), and the record is made again.
18. **World (b) was cited as agreeing before it had shown anything, and its figure could not decide the matter.**
    *Done:* see section 14, item 14, and section 10.
19. **"The registered forecast" lacks the second bed's allowance.** *Done:* section 14, item 10.
20. **"Kept in 97 to 99 % of valleys" at a sill and a pass was "not broken in 99 %".** *Done.*
21. **Section 12 gave 30 m only the better half of its result.** *Done:* the valleys without an arrival are named.
22. **"10 to 60 % late" for a candidate that meets B1 had no source.** *Done:* removed.
23. **Two sentences of section 1 left out the 60 m figures that spoke against them.** *Done.*
24. **The ADR said a scoreboard row can be read against R1 to R4 without a new run;** R2 at 60 m in a valley is not on
    it. *Done.*
25. **"Every table is written by the program" was false** for the hand-typed ones. *Done:* the line says which.
26. **The tests would pass with a stale record in most parts.** *Done in part:* the sweep and the widths are now made
    again by a test, and three cells are checked against values read from the record. The families, the share, the
    branches and the conditioned parts are still not recomputed by a test (section 16).
27. **Smaller:** a claim about CI written before CI ran; the widening of the late bound not done and not said; means
    and medians not told apart; "nine reaches" where the average of 6 to 12 was meant; the ADR without its line on the
    superseded ensemble. *Done.*

It repeated the sweep and the widths and got the record's numbers, and found the reading of the three error records,
the ranks, the class edges and the allowance right apart from the points above. It did not run the families, the share,
the branches, the conditioned parts or any strip again.

## 15b. What the reviewing agent repeated

The agent that reviewed the pull request wrote a third world of its own from the plan's words, which imports nothing of
serac but reads the recorded errors from the record (300 valleys, 3,000 truths each, its own seed; the program is not in the
repository and these figures are in no record). No test had recomputed the families or the restricted forecast.

| | Its world | This record |
|---|---|---|
| 20 % late everywhere: early, late | 13.5 %, 1.8 % | 13.5 %, 1.9 % |
| Sides along, 30 m: early bound missed; broken in | 14.8 %; 86 % of valleys | 15 %; 87 % |
| Sides across, 30 m: no bound in; else missed | 268 of 300; 32 % | nine of ten; 31 % |
| Sides at 45 degrees, 30 m: early; broken in | 7.4 %; 6 % | 7.2 %; 6 % |
| Drops, 30 m: late; broken in | 10.1 %; 51 % | 10.0 %; 50 % |
| Pools, 30 m: early; broken in | 7.8 %; 13 % | 7.6 %; 10 % |
| Seen at the first place, 5 and 10 % late below it: early | 13 %, 44 % | 11.6 %, 39.0 % |

It also counted the truths outside the bounds on the two strips again from the stored runs, without the allowance: all
sixteen pairs of counts are the same. It found one thing that the page did not say: the restricted forecast was judged only
from the first place of the valley, which is the worst case (section 7). It did not run any strip again, nor the share, the
branches or the widening.

## 16. Not verified

- **Anything about a real flow.** See section 0.
- **That the errors laid on are those of a real valley.** They are the errors of made-up beds, eight valleys with sides
  among them, each run with one pair of friction values. How the error in a valley with sides changes with volume and
  friction, nobody has measured; world (b) ran strips without sides.
- **That an error of reaches adds up along a path as here.** Gap 254 found a whole valley earlier than the sum of its
  parts; one family takes that off, crudely.
- **The speeds of world (a) are not those of a flow.** With the highest registered `xi` and a deep flow the steady speed
  passes 100 m/s. The world is a stated function, chosen for its spread, and the second agent's variants show which
  answers move with it (section 15).
- **The second agent's numbers** were not repeated by me; I compared them with mine and read its account.
- **The program is not type-checked under `mypy --strict`** (scripts are outside CI's check), and its tests are the
  ones in `tests/unit/models/test_runout_forecast_worth.py`. I ran only that file and the documents' consistency
  tests; the whole suite is left to CI, whose result is in the pull request and not here.
- **The tests make again only the sweep, the widths, twelve valleys of two families and the summaries of world (b).**
  The other parts of the record are held to the page, not recomputed.
- **No person has reviewed the plan, the program, the record or this page.**

## 17. To repeat it

```
nice -n 19 .venv/bin/python scripts/runout_forecast_worth.py run --part sweep --work DIR     # and every other part
nice -n 19 .venv/bin/python scripts/runout_forecast_worth.py strips --strip C --last 80 --work DIR
nice -n 19 .venv/bin/python scripts/runout_forecast_worth.py full --strip C --set library --last 640 --work DIR
.venv/bin/python scripts/runout_forecast_worth.py record --work DIR
.venv/bin/python scripts/runout_forecast_worth.py page
.venv/bin/python scripts/runout_forecast_worth.py check
```

The parts are `check`, `sweep`, `width`, `share`, `branches`, `conditioned`, `conditioned sweep` and one `family ...`
for each of the fifteen families. Every part is made from the seed 2027010211 and gives the same numbers again.
