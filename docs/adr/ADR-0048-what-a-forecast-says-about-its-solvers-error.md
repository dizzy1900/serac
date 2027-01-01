# ADR-0048 — What a forecast says about the error of its own solver

- Status: **Proposed.** Nothing of it is decided. It changes no forecast, no contract and no message, and it answers no question of `docs/OWNER_DECISIONS.md`. Those are the owner's.
- Date: 2027-01-01. It stands beside ADR-0019 and ADR-0035, which say what a forecast's bounds mean, and ADR-0038 and ADR-0040, which are about the same faults of the solver and are also only proposed.
- Written by an AI agent, from a plan and runs that the same agent made. A second agent that had no part in the work tried to refute the result; what it found is in section 9 of the result page. **No person has reviewed any of it, and no specialist has seen it.**

> `solver.py`, `solver_kernel.py`, `params.py`, every default, contract, bound and registered plan are as they were, and a forecast says what it said before. Every bed of the work is made up; nothing was run on real ground or on the Langtang corridor. It is **not r.avaflow**.

## Context

A forecast gives the spread of arrival times over its own runs. Its early bound is a statement about the simulator and holds no allowance for the simulator being wrong (ADR-0019). Every forecast says so and is labelled `unqualified`. People would act on that time, and a time that is too late tells them that they have time which they do not have.

The solver is wrong in measured ways, early on some ground and late on other. The question was whether a forecast can carry that honestly: as a "not before" time with a stated rule, as a band widened by a measured factor for the ground that the path crosses, as a flag "no band can be given here", or as nothing beyond a label.

The plan, `reports/runout/NOT_BEFORE_PLAN.md`, was committed and pushed before anything was counted. The result is `reports/runout/NOT_BEFORE.md`, with the record `reports/runout/not_before_v0.7.0.json`. The table of every measured error of the solver in an arrival is `reports/runout/SOLVER_ERRORS.md`.

## What was found

1. **Late is the dangerous side, and the solver is late on more ground than was listed.** Where the solver is early its time is still "not before". Where it is late the statement is false. The table has late errors of 7 to 24 % along the grid, of 16 to 58 % at side branches, and of 27 % to "never arrives" in V-shaped valleys and gorges across the grid.
2. **The raw early bound was usually later than a run on much finer cells:** at 60 to 75 % of the stations along the grid, by 1 to 2 % in the median, and at 93 to 97 % in narrow valleys across the grid, by 13 to 18 % in the median. Behind a pass it was up to 91 % late. In wider valleys at 60 m cells it was mostly early.
3. **No "not before" time held on any kind of ground.** With the table's largest late error as allowance, the first count found none too late on beds along the grid that are uniform across and have no rise above 12 m (312 times at each cell size, 29 made-up valleys). The second agent then built such beds on which it is too late: where a flow only just crosses a sill of 7 to 13 m, the time was up to 5 times the reference arrival at 60 m cells and up to twice at 30 m, and 1.5 to 7 % too late on valleys inside every range of the plan's generator with only the depth of the release tuned.
4. **It was refuted across the grid too** (a gentle V at 45 degrees at 30 m cells, up to 4 % too late; narrow valleys at 45 degrees at 60 m cells, up to 7 %), **gave no time behind any pass** (more than half of the stations along the grid), **and gave no time in three quarters of the narrow valleys.**
5. **A band with a latest time was refuted on its late end as well:** one valley with drops of 69 m was 52 to 69 % early, more than any row of the table.
6. **Near a sill that is just crossed, the coarse run often does not arrive at all** where the finer run does (27 of 160 station runs on the second agent's beds).
7. **Every reference is a run of equations on finer cells.** None is a measured flow. So any such statement would mean no more than "if the model's equations and this run's parameters are right".

## Proposal

**1. A forecast gives no "not before" time and no widened band, on any ground.** The functions stay in `src/serac/models/runout/not_before.py`, used by nothing, as a record of what was tried and as the place to try again when the solver or the evidence has changed.

**2. A forecast keeps saying that its early bound is a time of the simulator,** and the reason is made plainer. A wording that a receiver of the forecast (a consumer of the contract, not the public) would see in `assumptions[]`, in place of nothing that exists today:

> "The earliest time shown is the earliest of this model's own runs. It is not an earliest time for a real flow. On test valleys the model at these cells was later than the same equations on finer cells at most places. Where the flow has to cross a rise, or runs in a narrow valley, it was later by an amount that has no measured limit, and sometimes it did not arrive at all where the finer run did. The flow may arrive before the earliest time shown, and may reach a place that is not shown."

**3. Where a receiver needs to know why no band is given, the reason may be named for the place:** "the path crosses a rise of more than 12 m", "the valley is narrower than two cells of the model", "no test of this kind of ground exists". It says nothing about time. It would need a field that the contract does not have, so it is a change of a published contract and the owner's to allow.

**4. For the public message nothing changes here.** `docs/WARNING_MESSAGE.md` holds that serac's message is not one to give to the public. If a time is ever shown to people, the finding to carry over is one sentence: the flow may come earlier than the earliest time shown.

**5. The table is kept in step with the records** by its script and test, so that the next change of the solver shows at once which rows moved.

Not proposed: widening the early bound by a fixed factor. The factor that was tried without a look at the ground gave away half to three quarters of the time and was still too late, in a narrow valley and at the tuned sills.

## Questions that only the owner can decide

These are proposals for questions. None is answered here. A and B were put to the owner as Q24 of `docs/OWNER_DECISIONS.md` when this was merged; C to E were not.

- **A. May the sentence of proposal 2 replace or join the sentences that a forecast carries today?** It changes what a forecast says, which this work was not allowed to do.
- **B. Should a forecast name, place by place, why no band can be given (proposal 3)?** It needs a new field in a published contract.
- **C. What would have to be shown before a forecast may carry any tier but `unqualified`?** This work can name what is missing and cannot set the bar: a solver whose late faults on ground with sides are mended or bounded; a reference for such ground that is independent of the solver; and arrival times of real flows to compare with. Whether all three are needed, and how many real cases, is a decision about the risk that people bear.
- **D. Should work on a "not before" time go on at all?** It failed where a flow just crosses a sill, and whether a real flow is near such a limit hangs on its volume and friction, which a forecast does not know. A further try would need the sill fault of the solver mended first (ADR-0040 has what was tried on passes), and a receiver may read such a time as a promise whatever the words say.
- **E. Should the specialist who is to be asked about the solver (Q1) also be asked how an operational model states the error of its cells?** Nothing was read about how other services do it.

## Consequences

- Nothing changes in what serac computes or says. Gaps 297 to 299 record what was found.
- The label `unqualified` stays, and this work gives no way to remove it.
- If the solver changes, `scripts/runout_solver_errors.py` fails its test until the table is rebuilt from new records, and the test of `scripts/runout_not_before.py` can be run again with the same seeds.

## Not shown

- How often a real flow is near the limit of crossing a sill, and so how often such a time would fail. The refuting beds were tuned to fail; the beds of the first count were drawn from ranges that an agent chose. Neither is a sample of valleys.
- That it holds for a forecast. One run stood for a forecast; the early bound over many runs with other parameters was not tested.
- Anything for a path longer than 8 km, with a bend, a side branch, a dam or real elevation data.
- That the reference across the grid is right. It is the same solver on finer cells, which is not converged in V shapes (gap 208).
