# Draft, not part of the plan: the ensemble on `lower-of-two`

**This text decides nothing.** An AI agent wrote it on 31 December 2026, before the owner had chosen a bed, so that the answer can be carried out quickly. No person has reviewed it.
It becomes an amendment only if the owner chooses this bed, and then in the same commit as the change of `IN_FORCE` in `src/serac/models/runout/bed_choice.py`. Until then the launcher refuses this bed.

`uv run python scripts/runout_bed_runs.py amendment --bed lower-of-two` prints what follows with its number, its date and the sha256 of the plan filled in. Read it again first, and correct **what had been seen** if anything has been seen since.
`docs/FROM_ANSWER_TO_RUN.md` has the whole order of steps.

---

### Amendment NUMBER (DATE): the ensemble runs on the river bed `lower-of-two`

- sha256 of this file before it: `PREVIOUS`
- Touches the design: yes
- Member outcomes existed: no

**The ensemble runs on the bed `lower-of-two`**, sha256 `6fd8eeea28accc5d3e2546d9dd2483fa3b69a5e95a7121db15943cb889af3307` at 60 m and `97528dc397a414245886de3f0f08c44ff917fa22ddb4e26e55836495beb65f7d` at 30 m.

**Why.** Today's bed breaks both limits of L11, so nothing may run on it. The project's owner chose this bed as the answer to Q3 of `docs/OWNER_DECISIONS.md`. An AI agent wrote this text, and no person has reviewed it.
The owner's own entry in `owner_decisions.json` is a second and separate act. Without it every run stays refused.

**What changes.** The launcher builds this bed instead of today's, at 60 m and at 30 m, and refuses ground with any other hash. The model area has a third more cells than today's: the bed adds ground beside the corridor and opens outlets at the side,
which amendments 11 and 12 say how to count. The paired block `bed_alt` gets the same area and outlets on the raw elevation model with every obstacle cut through. No threshold, prior, seed, block, grid or design hash changes.

**L11** holds at both grids: 0.002 and 0 million m³ of fill at the edge (limit 0.5), and no fill in the river counted from the raw ground (limit 10 m). Counted from the bed's own lowered floor there is fill of 15.3 m at 60 m and 28.0 m at 30 m, which L11 does not count.

**What the bed fails.** Nine of its own design rules at 60 m: R1a, R2b, R2c, R2d, R4b, R4c, R6c, R11a and R11b. At 30 m it fails R4a too, of the rules judged at each grid. R7a and R13b fail as well, on made-up ground and on its own floor. It lowers the river ground by up to 204 m at 60 m and 222 m at 30 m.

**What it rests on.** On AW3D30 being right where GLO-30 and SRTM agree against it. If the patches that SRTM agrees with are kept, the bed misses the river limit at 30 m, with 34.8 m of fill. No measured river level was compared with it.

**What had been seen when this was written.** No member of any block has been run, and no full run was made on this bed. Two short runs were made on it at 60 m, of 300 s with solver v0.6.0. `RESULTS.md`, section 8, says that neither hit a limit of the solver, and holds no numbers of them. With v0.7.0, and at 30 m, the solver has not run on it. AI agents knew the results of L11 and of the bed's own rules (`reports/runout_bed/RESULTS.md`).
Members of the retired v0 ensemble ran on today's bed with earlier solvers, and their stored outcomes are in the repository. None was read for this text. No arrival time and no reach at Langtang, observed or modelled, was used to choose between the beds.

**Still to be done before any member: the stability run.** Two runs of 300 simulated seconds on this bed, at 60 m and at 30 m, with `scripts/runout_bed_runs.py stability`. They ask whether every number is finite, whether the solver hit one of its limits, and whether the volume is kept.
They report no arrival and no reach. If one fails, no member is run, and a further amendment says what follows. They are not evidence for L1 to L11, and **no program checks that they were made**: the launcher does not ask for them. People have to keep to this.

**Known direction of bias.** Wherever a wall that this bed took away is real, the flow passes too early. Every forecast says so. The bed holds AW3D30 heights, so every output carries the credit: ALOS World 3D-30m, original data provided by JAXA. The size of its channel depends on the grid, by a factor of about 1.6 for a flow 10 m deep.

**Other conditions.** This amendment meets none of them. L2, L3, L4, L5 and L9 are judged as before.
