# ADR-0057 — One candidate for the next solver version, and the scoreboard it was judged on

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-02. It follows ADR-0040, ADR-0047 and ADR-0054, all also only proposed.
- Written by an AI agent from runs that the same agent planned and made. A second agent tried to refute the results; what it found is in section 12 of the result page. No person has reviewed any of it.

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, bound, stored record, test limit and registered plan are as they were. Solver v0.7.0 is the default.

## Context

Two studies found one cause for the solver's worst fault, which is to be late. Across a valley, one velocity per cell and the averaging of momentum at a face slow the deep middle (`reports/runout/VALLEY_REFERENCE.md`, gap 306). Along a valley, speed that is carried without a slope flattens a surge before a sill (`reports/runout/SILL_MEND.md`, gap 318). Nobody had tried one scheme with second-order transport of momentum on everything the solver was ever measured on, at once.

The plan is `reports/runout/CANDIDATE_PLAN.md`, committed before any program. It fixed four limits for "better", ten for "harm" and the rule for "ready" before a run was made, and it held back beds that were run once, after the candidate was frozen. The results are `reports/runout/CANDIDATE.md` and its record. Every bed is made up, but for the Malpasset flood of 1959. Nothing ran on the Langtang corridor or on an event.

The candidate is two switches of `solver_mend.py`, off unless asked for: `velocity slopes` (both velocities get a limited slope in a cell) and `carried momentum` (the momentum along a face goes with the water that crosses it). It holds no number.

## What was found

1. **By the plan's own limits the candidate is not ready.** The limits it passes or misses are in section 6 of the result page, made from the record by a program.
2. **It gains where the solver is late.** Every sill's limit comes inside the plan's bound, on fourteen sills. In valleys with sides the mean size of the error against a second program falls by a tenth at 30 m cells and by a fifth at 15 m, where the plan asked for a third.
3. **It moves away from the one measured case, by the reading the plan fixed.** Between the first water at the transformers the Malpasset flood arrives 8 to 19 points earlier. Read at half a metre of water the candidate is nearer at the second transformer in three runs of four and further at the third in all four.
4. **In fast flow it makes noise grow.** The solver's test of noise runs for one length of time; over five, at Froude numbers of 2 and 4 on a level floor without friction, noise in the depth grows to 1.2 to 8 times, where v0.7.0 leaves at most 19 %. The second agent found this. A step half as long keeps it at 15 to 41 %. The reviewing agent saw single waves grow up to 16 times, from a Froude number of 1.5 on, and none with a second stage in time (section 12b of the result page).
5. **It moves passes to the late side**, mends no pool, sends twice as much over beside one slab at one placing. Of the solver's 549 tests it loses seven and gains ten.
6. **About v0.7.0 itself**: with the momentum along a face carried by the water that crosses it and nothing else changed, the flood is 6 to 8 points earlier at 60 m cells. Whether that means that a part of v0.7.0's agreement with the flood is an error of its scheme is open: the difference does not shrink at 30 m cells.

## Options

- **A. Nothing.** v0.7.0 stays. The scoreboard stays as a tool.
- **B. The candidate as the next version.** It would need a compiled form, the growth of noise removed, every stored record of v0.7.0 made again, and the warning of ADR-0054 kept. Its noise grows in fast flow, and it would be 14 to 23 % early on the only measured case.
- **C. The candidate with a second-order step in time.** At the test's one length it keeps the noise within the limit at the highest speed tried; over four lengths, in the reviewing agent's runs, no wave grew. A step costs 2.5 times as much, and sills and passes are later than with B. Screened only.
- **D. Keep the scoreboard, and judge any later scheme on it before anything else is built.** No change of the solver.

## Recommendation

**A and D. Not B, and not C.** The candidate passes six limits of harm that were fixed before it was built. The heaviest is that its noise grows in fast flow, which a program could mend and this one does not. The next is the measured flood: a version must not move away from the only measurement without a second measured flow, or friction that was measured, to say that the move is right. That is a question of evidence, and no program answers it.

What the scoreboard showed beside that is worth more than the candidate: at 30 m cells along the grid a better scheme for momentum gains next to nothing in a valley with sides, because the cells cannot draw the valley. The lateness there is to be met by finer cells or by a mesh that follows the valley, and by the warning of ADR-0054, not by a solver version of this kind.

If the owner asks for a next version all the same, the candidate is where to start, and the first things are a step in time that keeps noise from growing, and to find out why the flood moves by more at 30 m than at 60 m, why one slab sends more over, and how a pass can be kept from moving late.

## What this does not decide

Whether a solver version is accepted; whether any test limit changes; whether a warning is added to any output; the factor on gravity and the friction on a steep side (ADR-0042, gap 273), which were left as they are; any question of `docs/OWNER_DECISIONS.md`.

## Consequences if A and D are taken

- No stored record changes, and no timing has to be made again.
- `scripts/runout_scoreboard.py` gives one table for any set of switches: valleys with sides, rises, the measured flood, harm, the solver's tests and the cost of a step. Its screen takes about a minute for v0.7.0 and 7 to 13 minutes under switches.
- Three more switches exist in `solver_mend.py`, all off. A test holds that the default solver is the same before and after each.
- Gaps 306, 318 and 319 stay as they are written. Gaps 330 to 332 are new.
