# ADR-0019 — A runout forecast is read off the stored ensemble, not off a neural network

- Status: accepted, except the contract change below, which waits for the owner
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
2. **Every bound is the k-th smallest or largest output of an actual member**, or a stated physical
   floor. Failed members count against both bounds.
3. **Reach is a probability at every transect**, with limits that span two mobility regimes. A member
   that has not arrived by the horizon is `stopped_short`, `censored` or `failed`. It never gets an
   arrival time.
4. **Members are independent draws from the prior**, each a function of `(seed, index)`. A Latin
   hypercube would void the guarantee.
5. **The library is a parquet table and a JSON manifest** with its sha256, solver version and solver
   source hash. A forecast from another solver is refused unless the caller overrides it, and is then
   `unqualified` and says SUPERSEDED.
6. **The gates recompute.** The v2 checks of `validate-runout` rank the table themselves and read no
   stored verdict.
7. **The v0 surrogate is retired, not deleted.** `reports/runout/surrogate.pt` stays as evidence and
   loads. `RunoutSurrogate.predict()` refuses it without an override.
8. **Nothing runs until the preregistered launch conditions hold.** The launcher checks them.

## Waiting for the owner

The reach probability of a transect has no field in `CascadeForecast` 0.2.0. The preregistration
proposes one additive optional list, `transect_reach`, as 0.3.0. The contract is unchanged here:
the probability is returned beside the forecast and written into its notes and `assumptions[]`.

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
- Intervals will be wide until an upstream arrival is observed. That is the honest width.
- The brief's IoU and arrival-MAE gates were written for an emulator at a known friction. They keep
  their thresholds and will very probably be reported unmet.
- There is no v2 forecast yet: no ensemble exists for the current solver, and none may be run until
  the launch conditions hold.
