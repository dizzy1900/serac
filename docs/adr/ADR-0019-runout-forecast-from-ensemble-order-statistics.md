# ADR-0019 — A runout forecast is read off the stored ensemble, not off a neural network

- Status: accepted. The owner agreed to the contract change on 2026-12-31 (Q7), and it is built
- Date: 2026-12-24

## Context

M4 turned an ensemble of solver runs into a forecast through a neural surrogate. Reviewing it found
four defects: the 5th-percentile depth head returned exactly 0 everywhere, no saved checkpoint could
be loaded, the interval correction was written along the wrong axis, and `predict()` defaulted to a
resolution nothing had been scored at. `validate-runout` saw none of them, because it read pass flags
stored by the code it was checking.

Behind the defects was a wrong quantity. The solver is deterministic. The surrogate took friction as
an input, so its "5 to 95 %" interval was the network's own error at a friction value that no
forecaster will know. Repairing it would give a correct answer to that question. The full argument,
the priors and the gates are in `reports/runout_v2/PREREGISTRATION.md`, committed before this code.

## Decision

1. **A forecast estimates the prior pushed through the solver**, restricted to what is known: a
   volume interval, an arrival observed upstream, or neither. The stored ensemble is already a sample
   of that, so a forecast selects members and ranks them. There is no network and nothing is trained.
   With no volume known it also does so for each of four volume classes (ADR-0035, 2026-12-31).
2. **Every bound is the k-th smallest or largest output of an actual member**, or a stated physical
   floor. Failed members count against both bounds.
3. **Reach is a probability at every transect**, with limits that span two mobility regimes. A member
   that has not arrived by the horizon is `stopped_short`, `censored` or `failed`. It never gets an
   arrival time.
4. **Members are independent draws from the prior**, each a function of `(seed, index)`. A Latin
   hypercube would void the guarantee.
5. **The library is a parquet table and a JSON manifest** with its sha256, solver version and solver
   source hash, and the hash of the bed it ran on. A forecast from another solver or another bed is
   refused unless the caller overrides it, and then says SUPERSEDED.
6. **The gates recompute.** The v2 checks of `validate-runout` rank the table themselves and read no
   stored verdict.
7. **The v0 surrogate is retired, not deleted.** `reports/runout/surrogate.pt` stays as evidence and
   loads. `RunoutSurrogate.predict()` refuses it without an override.
8. **Nothing runs until the preregistered launch conditions hold.** The launcher checks them, and
   measures the bed itself. The present bed fails: most of its fill lies in side valleys that the
   edge of the corridor cuts off. A bed may have side outlets and ground added beside the corridor
   (ADR-0029, amendment 11). Then only the river counts as the river, what leaves sideways is stored
   apart, and a bed that does not declare its openings is refused before it is measured. So is one
   that leaves out part of the mapped corridor, or that was made with another map (amendment 12).
9. **Every v2 forecast is `unqualified`**, because none has an allowance for model error. It lists
   all its reasons.
10. **No consumer reads a v2 forecast yet.** Alerting and avoided loss take a listed transect for one
    the flow will reach. A test keeps them from importing the forecaster until the contract carries
    the reach probability. **The contract carries it since 2026-12-31, and this decision still holds:**
    neither reads the new fields, and tests keep it so. See "What alerting would need" below.
11. **The pre-registration can be amended, but only by appending.** Each amendment names the hash of
    the file before it, and git is asked whether any member outcome existed. Six were made on
    2026-12-24, two on 2026-12-25, two on 2026-12-26, three on 2026-12-27, one on
    2026-12-30 and five on 2026-12-31, before any member had been run.

## The chance of arrival in the contract (built 2026-12-31)

The owner said yes on 2026-12-31 (Q7). `CascadeForecast` 0.4.0 has the optional list `transect_reach`: for
each place the share of the members that arrive, its limits, the horizon and the counts behind it.

- **It is a share of the simulations, not a proven probability.** The schema says so at the field.
- A failed member is not known to have arrived. The central share can then only be too low, and the
  upper limit counts it as arrived. The contract refuses a row that does otherwise.
- A place that no member reached is listed with a share of 0 and an upper limit above 0.
- A missing list, or a place missing from it, means "not stated" and never "does not arrive".
- The key is left out while unused, so a reader of the 0.3.0 schema still accepts such a message. It
  refuses a message that uses it, which nearly every v2 forecast will, so readers update first
  (`contracts/README.md`, gap 151).

It has been filled from made-up members only. No ensemble exists, so no real forecast carries it.

## What alerting would need (a proposal; nothing of it is built or decided)

Alerting may read a v2 forecast only when each of these is settled. The first three are the owner's.

1. **What to say of a place with a small chance.** Today every listed place is announced as one the flow
   reaches. A rule must say how a chance is worded. Dropping a place below some chance would hide it,
   which is the fault of v0 that decision 3 mended.
2. **Which early bound to warn from when no volume is known.** ADR-0035, decision 4, is a proposal for
   that, and the owner has not accepted it.
3. **What to do without an allowance for model error.** The early bound is no safe earliest time for a real
   flow. An alert would have to say so, or wait for the hindcast benchmark.
4. **"Not stated" has to stay visible.** Without `transect_reach`, an alert may neither leave a place out nor
   call it safe. The same holds for a place where no member arrived.
5. **Words for people.** "Share of simulations" has to be tried with those who would receive the alert (gap 77).
6. **A lock until then.** `serac alerting cap --forecast` takes any valid forecast file, a v2 one too, and would announce every
   place that one member reached. The chance would stand only among the copied assumptions (gap 236). It should refuse a forecast that has `transect_reach`.
7. **Avoided loss** would have to weigh each place by its chance, and say which volume it assumes.

## Waiting for the owner

Whether a bed that meets condition L11 but fails rules of its own design may carry the ensemble is
also the owner's decision. The launcher asks for it by the hash of the bed, and refuses without it.

## Alternatives considered

- **Repair the surrogate.** Wrong quantity, about 160 training members, and every defect found was in
  machinery that ranking members does not need.
- **A Gaussian process or a survival forest.** Deferred. The conditions under which one may replace
  the ranking are fixed in the preregistration, section 2.8.
- **Fill in the arrival of members that did not arrive.** v0 stored 0 s. That is an invented number.

## Consequences

- An interval is the simulator's spread under the prior. It carries no allowance for the difference
  between the simulator and a real flow, and every forecast says so. **Its early bound is not a safe
  earliest time for a real flow.**
- The interval holds for one bed. A paired block on a second bed measures how much that matters, and
  widens arrival and depth by it. Until that block exists, every forecast says it is conditional.
- An upper arrival bound that the six-hour horizon cut off is published as "at least".
- Intervals will be wide until an upstream arrival is observed. That is the honest width.
- The brief's IoU and arrival-MAE gates were written for an emulator at a known friction. They keep
  their thresholds and will very probably be reported unmet.
- With a volume class, every bound rests on about a quarter of the members and scatters more.
- There is no v2 forecast yet: no ensemble exists for the current solver, and none may be run until
  the launch conditions hold.
