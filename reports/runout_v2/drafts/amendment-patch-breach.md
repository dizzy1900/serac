# Draft, not part of the plan: the ensemble on `patch-breach`

**This text decides nothing.** An AI agent wrote it on 31 December 2026, before the owner had chosen a bed, so that the answer can be carried out quickly. No person has reviewed it.
It becomes an amendment only if the owner chooses this bed, and then in the same commit as the change of `IN_FORCE` in `src/serac/models/runout/bed_choice.py`. Until then the launcher refuses this bed.

`uv run python scripts/runout_bed_runs.py amendment --bed patch-breach` prints what follows with its number, its date and the sha256 of the plan filled in. Read it again first, and correct **what had been seen** if anything has been seen since.
`docs/FROM_ANSWER_TO_RUN.md` has the whole order of steps.

---

### Amendment NUMBER (DATE): the ensemble runs on the river bed `patch-breach`

- sha256 of this file before it: `PREVIOUS`
- Touches the design: yes
- Member outcomes existed: no

**The ensemble runs on the bed `patch-breach`**, sha256 `5cf3d9144a184432b299ce87ba04d4741df9c4b91fa16e04a673d29006dda3e2` at 60 m and `3a225d1e39f96624acc49372edf512cee97dd3e9ab1e1065ee52d51bc5c8b875` at 30 m.

**Why.** Today's bed breaks both limits of L11, so nothing may run on it. The project's owner chose this bed as the answer to Q3 of `docs/OWNER_DECISIONS.md`. An AI agent wrote this text, and no person has reviewed it.
The owner's own entry in `owner_decisions.json` is a second and separate act. Without it every run stays refused.

**What changes.** The launcher builds this bed instead of today's, at 60 m and at 30 m, and refuses ground with any other hash. The model area has a third more cells than today's: the bed adds ground beside the corridor and opens outlets at the side,
which amendments 11 and 12 say how to count. The paired block `bed_alt` gets the same area and outlets on the raw elevation model with every obstacle cut through. No threshold, prior, seed, block, grid or design hash changes.

**L11** holds at both grids: 0.002 and 0 million m³ of fill at the edge (limit 0.5), and no fill in the river (limit 10 m), also when counted from the bed's own floor. The pass was expected, because a trial without limits on cuts had met L11 before the bed was designed. It is weak evidence.

**What the bed fails.** Nine of its own design rules at 60 m: R1a, R2b, R2c, R2d, R2e, R4c, R6c, R11a and R11b. At 30 m, of the rules judged at each grid: R2c, R2e, R4a and R4c. R7a and R7c fail on made-up ground, and R8b by its letter. It lowers the river ground by up to 87 m at 60 m and 79 m at 30 m.

**What it rests on.** On a wall across the mapped river being false wherever GLO-30 was patched there from another source. If the patches that SRTM also shows are spared, the bed misses the river limit at 30 m, with 44.1 m of fill. No measured river level was compared with it.

**What had been seen when this was written.** No member of any block has been run, and the solver has not run on this bed. Older beds of the same family had two short runs each, of 300 s with solver v0.6.0, for stability only. AI agents knew the results of L11 and of the bed's own rules (`reports/runout_bed/RESULTS.md`).
Members of the retired v0 ensemble ran on today's bed with earlier solvers, and their stored outcomes are in the repository. None was read for this text. No arrival time and no reach at Langtang, observed or modelled, was used to choose between the beds.

**Still to be done before any member: the stability run.** Two runs of 300 simulated seconds on this bed, at 60 m and at 30 m, with `scripts/runout_bed_runs.py stability`. They ask whether every number is finite, whether the solver hit one of its limits, and whether the volume is kept.
They report no arrival and no reach. If one fails, no member is run, and a further amendment says what follows. They are not evidence for L1 to L11, and **no program checks that they were made**: the launcher does not ask for them. People have to keep to this.

**Known direction of bias.** Wherever a wall that this bed took away is real, the flow passes too early. Every forecast says so. The size of its channel depends on the grid, by a factor of about 1.6 for a flow 10 m deep.

**Other conditions.** This amendment meets none of them. L2, L3, L4, L5 and L9 are judged as before.
