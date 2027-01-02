# ADR-0050 — What stands as the answer in a valley with sides

- Status: **Proposed.** Nothing of it is decided. It changes no solver, no forecast, no contract, no stored record and no bound, and it answers no question of `docs/OWNER_DECISIONS.md`. Those are the owner's.
- Date: 2027-01-01. It stands beside ADR-0042 (the factor on gravity between steep sides), ADR-0037 (a model along the valley line) and ADR-0048 (what a forecast says about the error of its solver), which are also only proposed.
- Written by an AI agent, from a plan, a program and runs that the same agent made. A second agent that had no part in the work tried to refute the result; what it found is in section 9 of the result page. **No person has reviewed any of it, and no specialist has seen it.**

> `solver.py`, `solver_kernel.py`, `params.py`, every default, contract, bound, stored record and registered plan are as they were. Every bed of the work is made up; nothing was run on real ground or on the Langtang corridor, and no Langtang arrival or reach was read. It is **not r.avaflow**.

## Context

Real valleys have sides, bends and a direction that is not the grid's. There the solver was known to be late by 27 % up to "never arrives", and every such figure was measured against the same solver on finer cells, which had not converged at 2.5 m in three V-shaped valleys (gap 208). An independent scheme existed for strips without sides only.

The plan, `reports/runout/VALLEY_REFERENCE_PLAN.md`, was committed and pushed before any program existed. The result is `reports/runout/VALLEY_REFERENCE.md` with its tables and two records. The second program is `src/serac/models/runout/valley_reference.py`; nothing uses it.

## What was found

1. **A second program of different make agrees with itself within 0.5 % on three meshes** in eight made-up valleys with sides of 0.3 to 1.0, and meets its twelve planned cases with known answers. Three of those cases were designed again after they first missed; the pass marks were not moved, and the record holds both.
2. **By the letter of its own plan it may not be called a reference.** The plan asked for a measured order of convergence of the arrival, and the three meshes give one in a single case of sixteen. A third program by the second agent agreed with it within about 0.5 % in four valleys; that program is deleted and was not run again.
3. **Against it the solver is late against its own equations** in every valley: along the grid by 9 to 100 % at 30 m cells, 4.4 to 19 % at 7.5 m and still 3.7 to 13 % at 3.75 m; across the grid at 7.5 m later still; at 45 degrees with cells of 60 and 30 m early by up to 32 %. On a strip without sides the programs agree within 0.35 %. Set against a closed answer without any second program, the solver's discharge in a V is 4 to 15 % low, except in the steepest V, where two errors offset.
4. **The run "along the grid at 10 m" that the table of solver errors uses as its reference is itself 5 to 7 % late** in the two valleys that were run again.
5. **The factor on gravity of ADR-0042 moves the answer by up to a quarter in a steep V, and its direction depends on the friction on a side,** which is open (gap 273).
6. **The equations have no stress between neighbouring columns.** About half of the solver's lateness along the grid is shown to be a numerical exchange of that kind; the rest is not explained. A real flow has some. So nothing here says whether the solver is late against a real flow.

## Proposal

**1. The second program is kept as research code, used by nothing, with its tests in the suite.** It is the only answer for a valley with sides that does not come from the solver.

**2. It is called "the second program" and not "the reference"** in every page and record, until a person has looked at it and at the condition that it misses by the letter.

**3. The table `reports/runout/SOLVER_ERRORS.md` is not changed by this work.** A later piece of work may add rows whose reference is the second program, as a new record beside the stored ones, and may run it for the parabola and the troughs, whose rows were not judged here.

**4. Nothing is changed in the solver.** Carrying the momentum along a face with the mass, and slopes for the velocities, are the obvious things to try against the lateness of finding 3; the second agent's trial in memory took about half of it away. They are a change of the solver's equations in discrete form, of its version and of every stored run. That is not proposed here; it would need its own plan, and gap 306 names it.

**5. No figure of this work goes into a forecast.** ADR-0048 already says that a forecast carries no allowance for its solver's error. This work gives one more reason and no new rule.

## Questions that only a person can decide

These are proposals for questions. None is answered here, and none was written into `docs/OWNER_DECISIONS.md`.

- **A. Is an agreement of three meshes within 0.5 % enough to take the second program as the reference for valleys with sides,** though the plan asked for a measured order? An agent that wrote the plan and the program should not be the one to say so.
- **B. Should the specialist who is to be asked about the solver (Q1) be asked two things more:** whether a depth-averaged model of debris should have a stress between columns across a valley, and which friction holds on a steep side (gap 273)? Finding 5 and finding 6 both wait for that.
- **C. Is lateness of 4.4 to 19 % at 7.5 m cells, against the equations, worth a change of the solver** before the questions of B are answered? If the equations lack a stress that slows the middle of a flow, a solver that is exact for them is early for a real flow.

## Consequences

- If adopted: one more program to keep in step with `params.py`'s constant of gravity, and its tests in the suite.
- Statements that a run of the solver at 7.5 or 10 m along the grid is "the answer" in a valley with sides should no longer be made. Gaps 109, 208 and 269 stand; gap 306 says by how much they grow.
- If not adopted: the files can be deleted without touching anything else, since nothing imports them.

## Not shown

Anything on real ground, with pits in elevation data, in a gorge narrower than 20 m, with sides steeper than 1.0, in sharp bends, at a vertical drop, at rest, with entrainment, or with other friction than one pair of values. No measured flow was used anywhere.
