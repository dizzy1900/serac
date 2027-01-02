# ADR-0054 — What to do about flow that meets a rise in the valley floor

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-01. It follows ADR-0040 and ADR-0047, both also only proposed.
- Written by an AI agent from runs that the same agent planned and made. A second agent tried to refute the results; what it found is in section 10 of the result page. No person has reviewed any of it.

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, bound, stored record and registered plan are as they were. Solver v0.7.0 is the default.

## Context

Solver v0.7.0 errs where a flow only just gets over a rise in the floor. The ledger had three faults of that kind: a low sill is crossed late or never at 60 and 30 m cells (gap 298); water passes pools too early on coarse cells (gaps 212, 264), and on a bed with pools the length of the step moves an arrival (gap 294); a pass that the flow can just climb is crossed too early at every cell size (gap 252). Late or never is the dangerous side of a warning, and every river bed has such rises. Smooth valleys are fine (gap 296, ADR-0047). Eight general changes of the step, exact friction, a centred drive and a limit on growth had been tried and had not helped.

The plan is `reports/runout/SILL_MEND_PLAN.md`, committed before any program. The results are `reports/runout/SILL_MEND.md` and its record. Everything ran on made-up strips along the grid. Nothing ran on the Langtang corridor or on an event.

## What was found

1. **Sill: the surge is flattened on the way, not at the rise.** The solver carries the speed from cell to cell without a slope, and that smears a surge a little at every step. Handed the fine state when the front is at the foot of the sill, the coarse solver lacks no depth at the sill any more (it is then 14 % late and a little too high); handed it after five seconds, it lacks nearly all of it. Giving the speed a limited slope removes most of the error of the limit. That is one bed, one amount of water and one place of the grid.
2. **Pools: the diffusion of the flux is a part of the cause.** It carries thin, slow water over crests it cannot climb. With a quarter of that diffusion 35 to 61 % of the error of the limit is gone at 60 m (found by the second agent; by the plan's rule a part, not a proof). Just above the limit the arrival is then within 7 % of the reference where v0.7.0 is 53 to 67 % early; well above it the same switch is 55 % late. It is not the smearing that makes the sill late: the sill's cure barely moves the pools. The length of the step is a small part on beds along the grid.
3. **Pass: the fault stands, and finer cells do not remove it.** On 3.75 m cells v0.7.0 crosses, in its first surge, passes 0.10 to 0.16 of the head higher than the independent scheme, and the two move apart as the cells get smaller. A third scheme written by the second agent agrees with the independent one within 0.01. The water is carried over by the lift that the solver gives a flow at a face for its own speed. No mend was found. A first draft of this page doubted the reference; the second agent refuted that.
4. **One setting follows from the causes**: a limited slope for the speed, the slope of the depth kept in cells at rest, and a wider limiter (`velocity slopes`, `slopes at rest`, `wide slopes` of `solver_mend.py`). With the grid at four places it brings the limit of all four sills within 2.8 % at 60 m and 0.9 % at 30 m (v0.7.0: 6.6 and 4.7 %), and of the pools within 8 % at 30 m (v0.7.0: 25 %). At 60 m the pools stay wrong by up to 27 %, and a sill just above its limit is still crossed up to 87 % late.
5. **It is not a mend as it stands.** It loses twelve of the solver's own tests that v0.7.0 meets and gains eight: noise on a fast flow decays much more slowly (53 % left at a Froude number of 4 where 10 % is allowed), a stopped deposit creeps, a film of water ahead changes a front going uphill, and in two cases flow that is not along the grid gets worse. On one of five beds with a slab beside a drop it sends twice as much over as v0.7.0. It has no compiled form and has only run on strips along the grid.
6. **At a wall there is no reference.** For steady flow over a vertical step the two schemes settle on 0.75 and 0.82 of the formula's discharge. The equations do not say what is lost there.

## Options

- **A. Nothing.** v0.7.0 stays, and the gaps stay as they are written.
- **B. A warning at places behind a rise.** No change of the solver. Wherever an arrival is given for a place that the flow reaches only over a rise in the floor (a sill, a pool, a low pass), the output says that such an arrival may be late or missing on a sill and early behind pools, by how much on these made-up beds, and that a missing arrival there does not mean that nothing comes. Which places those are can be read from the ground: the floor rises in the direction of flow.
- **C. A new solver version with the setting of finding 4.** It would need: the harm of finding 5 understood and removed; a compiled form; the solver's own tests met; and the benchmark conditions and the cost measured again, which took about four hours of processor time last time. It would change every arrival a little, so every stored timing would have to be made again.
- **D. Smaller cells around a rise.** Not tried here. The hand-over runs, on one bed, say that it would give little for a sill, because the lack of depth is gathered on the whole way and not at the rise.

## Recommendation

**B now, and C only as work the owner asks for.** Not A: the sill fault is on the dangerous side and its size is now known. Not C now: the setting passes three limits of harm that the plan set before it was measured, so by the plan it is not even "partly mended"; it is outside the bounds at 60 m, it was invented after the causes were seen, and it has only ever run on strips along the grid. Not D.

For B the numbers to carry are those of `SILL_MEND.md`, section 6, for v0.7.0: a sill may need up to 7 % more water at 60 m and up to 5 % at 30 m than it should before it is crossed, and 5 % above the right limit it is crossed from 7 % to six times late, or not at all; behind pools water may come at a third to a half of the right time at 60 m, and at a half to two thirds at 30 m. These are from eleven made-up beds and are not a bound.

If the owner asks for C, the setting of finding 4 is where to start, and the first thing to find out is why it sends more over beside a slab on one bed.

## What this does not decide

Whether a solver version is accepted; whether a warning is added to any output or contract; any question of `docs/OWNER_DECISIONS.md`. Gap 252 is not closed by finding 3; gap 319 adds that it is not a fault of coarse cells.

## Consequences if B is taken

- No stored record changes, and no timing has to be made again.
- The warning needs a rule for "behind a rise" on real ground, which nobody has written or tested. On the drawn valleys here the rise was known.
- Readers of an arrival must be told that "no arrival" behind a sill is the solver's weakest statement.
