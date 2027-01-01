# ADR-0040 — Whether the solver faults that no evidence excuses can be mended, and at what cost

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-01. It follows ADR-0038, which is also only proposed. Neither is touched by the other.
- Written by an AI agent from runs that the same agent planned and made. A second agent designed the beds that were held back, and a third tried to break the results; what it found is in section 10 of the result page. No person has reviewed any of it, and no specialist has seen it.

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, contract, bound and registered plan are as they were. Solver v0.7.0 is the default and gives the same bytes as before; a test shows that.

## Context

Option C of question Q5 is "mend the solver until nothing is left over", at a cost given as "unknown, perhaps never done". The evidence for Q5 (`reports/runout/L2_EVIDENCE.md`) named faults for which no paper argument helps: a pass higher than the flow's head is crossed up to 77 % early at every cell size, pools 27 to 47 % early, drops 16 to 50 % early, and a slab at rest beside a drop slumps over it on coarse cells.

The plan, `reports/runout/SOLVER_MEND_PLAN.md`, was committed and pushed before any program for it existed. It fixed the experiments, the limits by which a mend counts, and the set of tests. The results are in `reports/runout/SOLVER_MEND.md` and `reports/runout/solver_mend_v0.7.0.json`: 1,836 runs on made-up beds, the 606 solver tests before and after, and twenty held-back beds run once. The experiments take one rule of the step away at a time through `src/serac/models/runout/solver_mend.py`, which leaves the solver's own files alone.

## What was found

**1. For pools and drops the cause is the cells and no rule of the step that was switched. For the slab it is the ground of a coarse cell; the step's part was not tested.**

| Fault | Where it is | At 60 and 30 m cells |
|---|---|---|
| Pools | The cells. No rule taken away makes it better by 5 points; first order makes it 5 to 9 worse. It is gone at 7.5 m. How the cells do it was not found. | Not mended |
| Drops | Mostly the cells: gone at 7.5 m, and the place of the grid moves it by up to 14 points. On high drops the speed given to falling water is a part: about two fifths over eight places of the grid, nothing at one; on low drops the mean of the ground over a cell is. | Not mended |
| Slab beside a drop | The mean of the ground over a cell that holds the brink. No rule of the step was switched on a slab. | Not tried in the solver. A rule for making a bed might do it. |
| Pass | Three things. What grows with finer cells is that a film below 2 cm has no speed, so no thin tip runs ahead. `cos(theta)` puts 10 to 22 % more flow over a 20 % slope than the reference's equations. At 60 and 30 m: the cells. | Not mended |

**2. What can be mended, and how far.**

- **The growth of the pass error on the finest cells**, by a dry depth of 5 mm or less, for an arrival read at 0.5 m. Below 15 m cells the error then turns back and is within the spread of the reference at 7.5 m on ten of the eleven beds where the reference arrives. At 15 m it is earlier than v0.7.0 on five of the eleven, and by the plan's arithmetic its limit on growth is still missed on three beds. At 60 and 30 m it changes nothing. Read at 1 m of depth, one bed stays 65 to 72 % early with it (the checking agent's run). One test that v0.7.0 meets is missed, so by the rule of the plan it is refused as a candidate. It needs no new code. The frozen design of the ensemble fixes 2 cm and holds a paired block of eight members at 5 mm.
- **The slab on the five beds of the evidence page at 60 m**, by taking the highest ground of each cell in place of the mean. It is not a mend as it stands: it fails at one of four places of the grid, it is partial at 30 m, with the brink close to the slab it sends too little at some places and too much at one, and it would fill in every channel narrower than a cell. It was not tried on a river bed.

**3. What cannot be mended by anything that was tried.** The pools, and the drops, at 60 and 30 m. Taking the fall's speed away takes about two fifths of the error on high drops and makes seven tests missed that are met today; on one held-back bed it arrives 246 to 392 % late. It is refused.

**4. What was not tried.** Four mends that the plan named were not built: interface depths by subcell reconstruction, two stages a step, a fall's speed by its energy with a loss where it lands, and a rule for rest at a face. The experiments give a reason to try only the third. So "cannot be mended" is shown for the switches that were tried and for nothing more.

**5. Two things the evidence page said need a qualifier.** It said `cos(theta)` is not the cause of the pass error and that only a change of the solver removes it. The cosine is a part on the 20 % bed. On five held-back passes of other shapes v0.7.0 was 2 % early to 19 % late at 60 and 30 m; on finer cells the checking agent found the same drift to early on four of them, down to 1 to 5 % early at 3.75 m. Whether friction takes the early crossing away was not shown either way.

**6. The size of fault D at 30 m is uncertain by about as much as it is.** The reference must make a ramp of a wall. With its ramp half or twice as long its own arrival moves by 6 to 28 %. At one place of the grid v0.7.0 errs by less than that at 30 m; over eight places on the 60 m drops it is 11 to 23 % early, and at six of them more than the ramp moves the reference.

## Cost

- **Time per step.** None was seen for either switch (0.92 to 1.16 of v0.7.0, on runs too short to show less than about a sixth). The four mends that were not built have no measured cost. Two stages a step would be about twice the time by their nature.
- **Records to measure again if `solver.py` or `params.py` changes** (`docs/HANDOVER.md`): the arrival effects, about 5 minutes; the benchmark conditions, about an hour; the benchmark cost, about three processor-hours on a quiet machine. Beside these, the lists of missed tests in five test files, the evidence for Q5 and this record are of v0.7.0 and would have to be made again. This record took 105 minutes of processor time; the evidence for Q5 was not timed here.
- **A dry depth other than 2 cm** is an amendment to the registered design of the ensemble. That is the owner's.
- **Cells of 15 m in place of 60 or 30 m** remove most of pools, drops and slab on these beds. That is not a cost of the solver but of every run: about 16 and 64 times the cells of 30 and 60 m, and more steps. Whether that can be paid is question Q4, and it was not measured here.

## Recommendation

**Do not start a general mend of the solver for these four faults, and take no new solver version from this work.** For pools and drops no rule of the step that was tried mends them at 60 and 30 m cells, and for the slab what helped is where the ground of a cell is taken from: all three shrink with the cells. That moves them from "the scheme" to the choice of cell size and to the making of a bed, which are questions Q4 and Q3.

If solver work is wanted all the same, one bounded piece has evidence behind it: a fall's speed by its energy with a loss where it lands (candidate d of the plan), judged by the limits of the plan as they stand. It could at most remove about two fifths of the error on high drops at 60 m.

This is a recommendation about solver work. It is not an answer to Q5.

## Consequences

- If accepted: gaps 262 to 266 stay open with the owner of each named; the switches stay in the tree, off, for whoever measures the next thing.
- If refused: nothing changes. Nothing was built into the solver.
- Either way v0.7.0 keeps every fault it had, and launch condition L2 refuses it as before.

## Not shown

- Every bed is made up, and most have no friction or little. Nothing was compared with a real flow, another program or a measurement.
- The reference for pass, pools and drops is one scheme in one dimension without `cos(theta)`. For the slab it is this solver on fine cells.
- The agent that designed the held-back beds saw whether v0.7.0 arrives on each, yes or no.
- The word for what the step does wrong at a pool on coarse cells: not found.
