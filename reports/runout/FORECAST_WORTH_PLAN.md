# Could the planned runout forecast be truthful with the solver it has: the plan

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** Written by an AI agent before any program for it
existed and before any number was made. No person has reviewed it.

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

## 1. What this leaves out, said first

Both worlds of this plan take the solver's equations as the truth and ask only what the solver's numerical error does to
a forecast. A real flow need not follow those equations: they have no melt, no pore pressure, no stress between columns
and one friction law. So **a perfect score here would validate nothing**, and a forecast stays `unqualified` whatever is
found. The work can show that the forecast breaks its promise; it cannot show that it keeps it for a real flow.

Every valley is made up. Nothing runs on the Langtang corridor or on an event of the benchmark, and no Langtang arrival
or reach is read, computed or written. The registered design, every distribution, bound, gate, default and stored record,
and `solver.py`, `solver_kernel.py` and `params.py` stay as they are. Whether the ensemble is run is the owner's (Q3 to
Q5 of `docs/OWNER_DECISIONS.md`); this work answers none of them.

**One slip while reading, declared.** The pre-registration was read through a filter that was to hide every line with a
Langtang arrival or reach, as far as section 5 only; section 6 and the amendments were not opened. The filter let two
lines through: a table of planned shares of arrival by place, and one recorded time window. Neither figure is used,
copied or written anywhere, and no choice below rests on them: every number of this plan comes from the registered
distributions or from records of made-up beds.

## 2. The question

The plan is 884 simulations and a forecast read from 640 of them (ADR-0019, ADR-0035; `design_v2.py`): for each place an
early and a late bound that a new draw is to miss 5 % of the time each, and the share of simulations that arrive. The
guarantee is exact for the simulator. Since it was written the solver was measured against the same equations solved
better: late by 9 to 100 % at 30 m cells in valleys with sides (gap 306), late or never at a low sill (298, 318), early
behind pools, drops and passes (252, 264). `NOT_BEFORE.md` showed that no earliest time holds for one run.

Nobody has worked out what those errors do to the forecast's own promise over many runs. Does a solver error of 20 %
matter when volume and friction are spread as widely as registered, or does it drown? The answer is to give a target to
the work on a better solver (`claude/solver-candidate`), and to tell the owner what a forecast from today's solver would
be worth.

## 3. What "truthful" means, fixed now

The truth is one draw from the registered distributions, run through the equations solved well. The forecast is read
from 640 other draws run through v0.7.0 with its error. Over many truths and many libraries:

- **T1, each bound in total.** Among truths that arrive, the share that arrive before the early bound, and the share
  after the late bound. Each is stated as at most 5 %. It is **kept** up to 8 % (the upper edge that gate G-cov of the
  pre-registration accepts), **strained** from 8 to 10 %, and **broken** above 10 %, twice what is stated. Below 2 %
  (G-cov's lower edge) the bound is wider than it says: that is reported as "too wide", on the safe side, and not as kept.
- **T2, each volume class.** The same for the bounds of each of the four classes against truths of that class, and for the
  whole-range bounds against the truths of each class (gap 150).
- **T3, the share that arrive.** The forecast's share against the share of truths that arrive. **Right** within 0.04 for
  the whole range and 0.06 in a friction regime, which are the design's own targets for that share (section 5.3 of the
  pre-registration). Also whether the true share lies inside the published limits.
- **T4, order and spacing.** (i) On one path a later place is never reached first, so what can go wrong is the time
  between two places. It is judged as T1 for a forecast that is conditioned on an arrival seen at an upper place
  (section 2.3 of the pre-registration), the seen time being the truth's with a window of 5 % either side. (ii) For two
  places on two branches, how often the forecast's medians put them in the wrong order, over pairs whose true medians are
  10 % apart or more.

The early bound is the dangerous side: a truth before it means people were told they had time that they did not have.

## 4. World (a): a cheap world, for the large counts

**A valley** is a chain of reaches, each with a length, a fall and a kind of ground, and stations at the ends of
reaches. Lengths are 2 to 4 km and there are 6 to 12 reaches, so that arrivals lie between minutes and hours and the
registered horizon of 21,600 s can be used as it is. Falls are drawn between 2 and 12 %.

**The truth's arrival is a stated function** of volume `V`, friction `mu` and `xi`, and distance. Entrainment, the ice
share and the release band are left out; they would widen the spread, which section 7 covers by varying its width.

- Depth of flow `h = h0 (V / Vg)^(1/3)`, with `Vg` the geometric mean of the registered range and `h0 = 20 m`. That a
  depth goes with the cube root of a volume is a convention of this world.
- On a reach with fall `s > mu` the flow runs at the steady speed of the friction law, `u = sqrt(xi h (s - mu))`, and
  takes `length / u`.
- On a reach with `s <= mu` it slows from the speed it came with and runs out after `u^2 / (2 g (mu - s))`. If that is
  less than the reach, it stops and reaches nothing further. Otherwise it passes at the mean of the two speeds.
- A reach of the kind **sill** is crossed only if the flow's head `h + u^2 / 2g` is above the sill's height, which is
  drawn for each valley so that between 0.2 and 0.8 of the truths that get there cross. Close above the limit the
  crossing takes longer, by `c / (head / height - 1)` times the reach's time. `c` is read once from the reference rows
  of the stored record `sill_mend_v0.7.0.json` (arrivals at 1.05, 1.10 and 1.25 times the limit) before any result of
  this world exists, and the report prints it.
- An arrival after the horizon counts as not arrived.

**The solver's error is laid on as it is recorded**, by kind of ground and by cell size (60 and 30 m), from
`solver_errors_v0.7.0.json`, `valley_reference_v0.7.0.json` and `sill_mend_v0.7.0.json`:

| Kind of ground | What is laid on |
|---|---|
| even, without sides | nothing (the programs agree within 0.35 %) |
| valley with sides, along the grid | the recorded late errors against the second program; "never arrives" as often as recorded |
| valley with sides, across the grid (14 and 31 degrees) | the same, its own rows |
| valley with sides, at 45 degrees | the same, its own rows (early and late) |
| drops | the recorded early errors |
| pools | the recorded errors, apart for low and for high friction, as the records hold them |
| sill | the recorded lateness far from the limit; the limit moved by the recorded share of water; close above its own limit the solver slows by the law above, so that it is late many times over or does not arrive |
| pass | the limit moved to the early side as recorded: the solver crosses where the truth does not |

A value is drawn from the recorded values of its row where the record lists them, and evenly between the row's ends where
it does not. The error of a reach multiplies the time on that reach; "never" ends the path. Gap 254 found that errors of
stretches do not add; one variant takes the recorded shortfall off the sum.

**How the error enters is not known, so three readings are run and all three reported:**

- **By the ground** (the main one): one value for each reach of a valley, the same for every simulation. This is what the
  records hold: their scatter is between beds and between places of the grid. Pools and rises depend on the parameters as
  recorded.
- **By the simulation**: a fresh value for every simulation and reach. The kindest reading: the error is noise.
- **Half and half.**

**The forecast** is made by the registered rule: 640 independent draws; the bounds by `orderstats.order_bounds`; the
classes by `volume_class_edges`; the two friction regimes; the share that arrive and its limits as in section 2.4 of the
pre-registration; and the grid allowance of section 3.4 from 32 pairs at 60 and 30 m. Two forecasts are judged: the
registered one (60 m with the allowance) and one with 30 m main cells without an allowance (ADR-0041, proposed; a paired
block at 15 m is not in the design and is not invented here).

**Counted:** at least 1,000 valleys, each with its own library and at least 2,000 truths.

**A sweep beside it**, to answer "as a function of size and sign": one error `b`, the same everywhere, from 50 % early to
100 % late, with and without scatter between simulations of 10, 20 and 40 %; for the whole range, each regime, each class
and each class within a regime. The width of the spread is given for each as the late bound over the early bound of the
truth. The sweep is checked against the closed form: a common factor `1 + b` moves the 5 % point to the point
`F(q + ln(1 + b))` of the truth's own distribution.

## 5. World (b): a small check with real runs

Two made-up strips along the grid, run by the solver as it ships at 60 and 30 m cells and by the independent scheme of
`scripts/runout_independent_1d.py` at 3.75 m as the truth, with the tools of `scripts/runout_sill_core.py`. The ground is
that of families B and C of `scripts/runout_cell_size.py`, order `DSPE` (drops, a sill, pools, an even stretch; falls of
8 and 4 %), unchanged, with a station after each stretch. Those shapes were fixed by earlier work and not for this
question.

For each strip 96 draws of `(V, mu, xi)` from the registered distributions, by `numpy.random.default_rng(2027010211)`
in that order. The depth of the release is `d0 (V / Vg)^(1/3)` with `d0 = 150 m` on B and `45 m` on C, which puts the
depths that the earlier work used inside the range. A run ends at 6,000 s; later is "not arrived".

It is used for four things, and for nothing else:

1. Is the spread of the truth's arrival over the registered distributions as wide as world (a)'s function makes it on
   the same ground? Compared as the late bound over the early bound.
2. Is the solver's error at a place mostly the same for every draw, or mostly different from draw to draw? That says
   which reading of section 4 is the fair one on this ground.
3. A direct count: bounds from the solver's runs of all draws but one, the truth of the one left out, over all draws.
   With 96 draws this sees only a gross break.
4. How often the solver does not arrive where the truth does, and the reverse.

The first four draws are timed. If the whole would take more than 2.5 core-hours, the number of draws is cut to what
fits, to no fewer than 48 on one strip, and the report says so. **Valleys with sides are not run here**: the second
program is too dear for this budget. Their error comes from the stored record, which has one pair of friction values, so
how it changes with volume and friction is not measured by anybody; the report says where that matters. If 1.5
core-hours are left at the end, six draws on each of valleys A and C of `VALLEY_REFERENCE.md` are run by the solver at 30
and at 7.5 m along the grid, to read only how the error of 30 m changes with the draw (the 7.5 m run is itself late).

Where (b) disagrees with (a), the report says so, and says which statements then rest on (a) alone.

## 6. What is answered

1. How often each bound is really missed, against the size and sign of the solver's error and the width of the spread.
2. At which error the promise breaks (T1 and T2), for the whole range and for the narrowest selection that is published.
3. What an error that depends on the ground does to places behind it, to a forecast conditioned on an upper place, and
   to the order of two branches (T4).
4. What happens to the share that arrive at a sill, behind pools and where the solver never arrives (T3).
5. How much widening would help: the factor on each bound that brings the early bound back to 5 % in 95 % of valleys,
   what share of the early time it gives away, and what it cannot mend.
6. **A requirement:** "a solver is good enough for this forecast if ...", in the quantities that the scoreboard of
   `claude/solver-candidate` measures (`reports/runout/CANDIDATE_PLAN.md` on that branch, read and not changed): arrival
   error in per cent in valleys with sides by cell size and angle, runs that never arrive, the limit of a rise in per
   cent, and the arrival at 1.05, 1.10 and 1.25 times the limit.
7. One plain sentence on what a forecast from 884 runs of v0.7.0 at 60 m or at 30 m would be worth. It is a finding for
   the owner and not an answer to Q3, Q4 or Q5.

## 7. Limits

- **The width of the spread is this world's.** On a real path it depends on the ground, on entrainment and on the
  horizon. So every answer is also given against the width, and the requirement is stated for the narrowest selection.
- **The recorded errors are no sample of valleys.** The beds were chosen by agents, many to show a fault, and each
  record has few parameter values. How often a kind of ground occurs on a real path is not known, so results are given
  by kind of ground and never as one figure "for a forecast".
- **The truth's prior is the forecast's prior.** That is the kindest case; a truth from elsewhere breaks the promise
  without any solver error (section 3.2 of the pre-registration).
- The reference for valleys with sides is the second program, which by its own plan's rule is not a reference (gap 308).
- Nothing longer than the made-up valleys, no bend, no side branch with real flow division, no dam, no real elevation data.
- AI agents wrote the records that are used, and this plan. No person has reviewed any of it.

## 8. Computing and checks

At most 5 core-hours, one computing process at a time at the lowest priority, no run longer than ten minutes, at most
60 MB on disk. World (a) is minutes. World (b) has up to 2.5 core-hours, the optional valleys 1, the check below 0.5.

One fresh agent of the model `opus` gets this plan, the diff and the rules. It tries to refute the result, and first of
all writes its own small world (a) from this plan's sections 3 and 4 **without reading the program**. What it finds is
corrected and listed.

The report is `reports/runout/FORECAST_WORTH.md`. Its record `forecast_worth_v0.7.0.json` is made by a program, and a
test fails if a table of the report is not made from it. ADR-0059 (proposed), gaps 338 to 340.

## 9. What I expect

| | Prediction | Chance |
|---|---|---|
| 1 | A solver that is 20 % late everywhere, whole range: the early bound is missed 10 to 20 % of the time and the late bound 1 to 3 % | 3 in 5 |
| 2 | The early bound breaks (more than 10 %) at a common lateness between 5 and 15 % for the whole range, and at a smaller one for a class within a regime | 1 in 2 |
| 3 | Scatter between simulations of 20 %, with no common part, moves either miss rate by less than 2 points: that part drowns | 4 in 5 |
| 4 | With the recorded errors by the ground, 60 m and the allowance: the early bound is broken at the last place in more than half of the valleys that hold a reach with sides, and too wide (under 2 %) in more than half of those with only drops and pools | 3 in 5 |
| 5 | At 30 m without an allowance the early bound is broken in more valleys with sides than at 60 m with it | 1 in 2 |
| 6 | Conditioned on an upper place, a bound at a lower place is missed more than 30 % of the time in most valleys where the kind of ground changes between the two | 2 in 3 |
| 7 | The share that arrive behind a sill is right within 0.04 with the recorded error of the limit; behind pools it is wrong by more than 0.06; where the solver never arrives it is wrong by more than 0.3 | 3 in 5 |
| 8 | Widening that brings the early bound back in 95 % of valleys gives away more than a third of the early time at 30 m and more than half at 60 m | 1 in 2 |
| 9 | World (b): the spread is within a factor 1.5 of the function's, and more than half of the variance of the solver's error at a place is common to all draws | 1 in 2 |
| 10 | The other agent's own world puts the breaking lateness within a factor 1.5 of mine | 3 in 5 |
| 11 | The requirement asks for more than the candidate's limits B1 and B2 do: a late error in valleys with sides of no more than about 5 % at the cell size of the ensemble | 1 in 2 |
