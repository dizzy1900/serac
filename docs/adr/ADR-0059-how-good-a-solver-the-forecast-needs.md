# ADR-0059 — How good a solver the runout forecast needs

- Status: **Proposed.** Nothing of it is decided. It changes no solver, no forecast, no contract, no stored record, no bound and no registered plan, and it answers no question of `docs/OWNER_DECISIONS.md`. Whether the ensemble is run, on which bed and at which cell size, is the owner's (Q3 to Q5).
- Date: 2027-01-02. It stands beside ADR-0019 and ADR-0035, which say what a forecast's bounds mean; ADR-0048, which found that one run can carry no "not before" time; ADR-0041, on the cell size; and ADR-0057 on `claude/solver-candidate`, which builds a better solver and to which this gives a target.
- Written by an AI agent, from a plan, a program and runs that the same agent made. A second agent that had no part in the work tried to refute the result and wrote its own small version of the cheap world; what it found is in section 15 of the result page. **No person has reviewed any of it, and no specialist has seen it.**

> Every valley of the work is made up. Nothing was run on real ground or on the Langtang corridor, and no Langtang arrival or reach was read. Both worlds of the work take the solver's equations as the truth, so nothing in it validates a forecast. It is **not r.avaflow**. Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

## Context

The registered plan is 884 simulations and a forecast read from 640 of them: for each place an early and a late bound that a new draw misses 5 % of the time each, and the share of simulations that arrive. That promise is exact for the simulator (ADR-0019). It treats the solver as right.

Since then the solver was measured against its own equations solved better, on made-up beds: late by 9 to 100 % at 30 m cells in valleys with sides (gap 306), late or never where a flow only just crosses a sill (gaps 298, 318), early behind drops, pools and passes (gaps 252, 264). ADR-0048 showed that no earliest time holds for one run. Nobody had worked out what those errors do to the promise over many runs: whether an error of 20 % matters when volume and friction are spread as widely as registered. A second agent is building a better solver without a stated target.

The plan, `reports/runout/FORECAST_WORTH_PLAN.md`, was committed and pushed before any program or number. The result is `reports/runout/FORECAST_WORTH.md` with the record `reports/runout/forecast_worth_v0.7.0.json`.

## What was found

1. **A wide spread does not drown a solver error.** In the cheap world the truth's late bound is four times its early bound. A solver that is 20 % late everywhere has its early bound missed 13.5 % of the time and not 5 %. A bound sits where the arrivals are dense, so each per cent of lateness adds about 0.4 points for the whole range and 0.6 for a volume class within a friction regime.
2. **The promise gives way at small errors.** For the whole range the early bound is missed more than 8 % of the time from a lateness of about 8 % and more than 10 % from about 13 %; for a class within a regime from 6 % and 9 %. An early solver does the same to the late bound.
3. **Only a common error counts.** Scatter between simulations makes a forecast wider than it says and hides a part of a common error. The records hold their errors by bed and by place of the grid, not by simulation; and read as noise their mean is still not zero, which is enough to break a bound at 30 m cells. Whether the error at one place is the same for every draw, the real runs of this work could not decide.
4. **By kind of ground, with the errors as recorded.** Even ground keeps the promise, and one sill or one pass in a valley breaks no bound. Valleys with sides break the early bound: at 30 m cells it is missed 15 % of the time along the grid. Across the grid and at 45 degrees most such valleys have no arrival at 30 m either, and where there is a bound across the grid it is missed about 30 % of the time. At 60 m the runs mostly do not arrive behind such reaches, so there is no 5 % bound and the share that arrive is wrong by all of itself. Drops break the late bound and empty the early one. Pools were given only the error of their time; the larger error of their limit was not laid on in valleys.
5. **The grid allowance of the registered plan takes away all of an error that the 30 m runs do not share,** and nothing of the error that they do.
6. **A forecast conditioned on an arrival seen upstream is far more fragile.** Its bounds are 1.5 apart and not 4. With a window of 5 % either side, an error of 5 % between the place seen and the place asked about takes a bound to about 10 %, and 10 % to 26 to 39 %. The tolerance is about the half-width of the window. That is for the first place of a valley, the worst case: a place seen half way down takes an error of 5 %, and one at three quarters 10 % (the reviewing agent's own world, section 15b of the result page).
7. **The share that arrive** is right within 0.04 in about nine valleys of ten behind a sill with the recorded error of its limit (up to 7 %), wrong with an error as recorded for pools (17 to 40 %), and wrong by the whole share where the solver does not arrive. That takes the limit to act on the head of the flow; if it acts on the depth alone, the tolerance is about half.
8. **Widening the bounds is no way out.** What valleys with sides would need gives away 30 to 43 % of the early time on every path, mends no share and no place without an arrival, and rests on the worst of eight made-up valleys.

9. **Real runs on two made-up strips without sides agree in kind.** With a library of the registered size, at the first station of one strip the 30 m runs are 10 % late in the mean and 9 of 71 truths come before the early bound where 3.5 are promised.

## Proposal

**1. A requirement for a solver that is to feed this forecast,** in the quantities that the scoreboard of `claude/solver-candidate` measures, at the cell size of the ensemble's main runs:

- R1: every arrival within 5 % of its reference, late or early, in every valley with sides at every angle, on flights of drops, on pools and on strips without sides. The figure is for the average library of 640; one library scatters about it;
- R2: no run that never arrives where the reference does;
- R3: the limit of a rise (sill, pools, pass) within 3 % of the reference's;
- R4: at 1.25 times a limit the arrival meets R1;
- R6, only if a forecast is ever conditioned on an upper place: errors on any two beds that differ by no more than 3 points. That is for a place seen at the top of a path; nearer the place asked about more can be borne.

On the two strips that were run for real, the spread was half as wide in the logarithm as in the cheap world, and for such a spread 3 % is needed where R1 says 5 %. So 5 % is the least that can be asked. Under the registered plan, R1 may be met by the 30 m runs if the 60 m runs differ from them alike in nine pairs of ten. The requirement is absolute where the candidate's own limits are relative: v0.7.0 is 9 to 100 % late at 30 m along the grid, so a candidate can take a third off the mean error in valleys, leave the worst no worse, and be far outside 5 %. Solver v0.7.0 meets none of R1 to R4 on every bed. It is necessary and not sufficient: it is about the solver against its own equations, on made-up beds.

**2. The requirement is offered to the work on the candidate as its target, and changes nothing there.** That work has its own plan with limits fixed beforehand; this does not move them. Its report can say, beside its own verdict, which of R1 to R4 the candidate meets.

**3. No change to the registered design, to any gate or to what a forecast says.** A forecast is `unqualified` and says that its bounds hold no allowance for its solver (ADR-0019, ADR-0048). This work gives the size of what is missing on made-up ground and no new rule.

**4. Nothing is widened.** A widening would be a model-error term, which the pre-registration allows only from five reference events.

## What this tells the owner, without answering Q3 to Q5

Read as a forecast, 884 runs of v0.7.0 would not keep the forecast's own promise at either cell size on any path with reaches that have sides or drops, or behind pools. At 60 m they would mostly not arrive behind reaches with sides. At 30 m the early bound would be missed about three times as often as stated along the grid; across the grid and at 45 degrees most such valleys would have no arrival either. On even ground and at a single sill they would keep it. As a trial of the method, its gates and its cost the runs are worth what they were.

## Questions that only the owner can decide

These are proposals for questions. None is answered here, and none was written into `docs/OWNER_DECISIONS.md`.

- **A. Should the requirement R1 to R4 stand as the bar for a solver version that is to feed the ensemble,** beside what the candidate's own plan asks? It is stricter, and no solver in the tree meets it.
- **B. If the ensemble is run before a solver meets it, what may be done with the forecasts read from it?** Today they are locked out of alerting and avoided loss (ADR-0019, "The lock"), which fits what was found.
- **C. Should forecasts conditioned on an arrival seen upstream wait for a solver that meets R6?** They are where a forecast becomes useful, and where it is most fragile.

## Consequences

- Nothing changes in what serac computes or says. Gaps 338 to 340 record what was found.
- If the candidate or any later solver is measured on the scoreboard, its row can be read against R1, R3 and R4 at 30 m without a new run. R2 at 60 m in a valley is not on the scoreboard as it is planned.
- If the stored records of the solver's errors change, `scripts/runout_forecast_worth.py` fails its test until its record is made again.

## Not shown

- Anything about a real flow. Both worlds trust the equations.
- How much of a real path is of which kind of ground. So no figure here is the error of a forecast.
- That the width of the spread on a real path is the cheap world's. On two short strips run for real it was half as wide in the logarithm. The answer is given against the width for that reason.
- How the solver's error in a valley with sides changes with volume and friction. Its record has one pair of friction values; the real runs of this work were on strips without sides.
- Entrainment, the ice share and the release band, which the worlds leave out; a path longer than the made-up valleys; bends, side branches that divide a flow, dams, real elevation data.
