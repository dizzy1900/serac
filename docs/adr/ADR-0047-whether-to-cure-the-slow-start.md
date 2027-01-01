# ADR-0047 — Whether to cure the solver's slow start on steep slopes

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-01. It follows ADR-0040, also only proposed.
- Written by an AI agent from runs that the same agent planned and made. A second agent tried to refute the results; what it found is in section 9 of the result page. No person has reviewed any of it.

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, bound, stored record and registered plan are as they were. Solver v0.7.0 is the default.

## Context

On a 20 % slope at 60 m cells solver v0.7.0 is 7 to 8 % too slow ten seconds after the start (gap 218), because its steps are long while a flow gathers speed and its friction is first order in time. Nobody had said what that does to an arrival far down a valley. The choice of river bed is open, so a changed solver costs no finished timing today, and later it would.

The plan is `reports/runout/FIRST_STEPS_PLAN.md`, committed before the first run. The results are `reports/runout/FIRST_STEPS.md` and its record. Everything ran on made-up ground.

## What was found

1. **For an arrival in a smooth valley the long steps are worth 1.2 to 2.4 s at 2 km at 60 m cells, 1.5 to 1.8 %, and under 0.5 % from 5 km on.** Half of that at 30 m. The start itself is 0.2 to 0.5 s of it. The rest is made in the last steps before the front passes and shrinks with the depth that counts as an arrival.
2. **The speed can be cured exactly.** Friction exact for one column takes 6.9 % to nothing. With half of drive and friction before the fluxes and half after them, a sheet is within 0.5 m of where it should be, in place of 26 m.
3. **The arrival is not cured by that at the plan's depth of 0.5 m.** The best mend leaves 0.7 to 1.9 s of the 1.2 to 2.4 s. At 4 m it leaves 0.03 to 0.24 s of 0.6 to 0.9 s: the body of the flow comes on time, its thin toe does not.
4. **Every mend that was put through the solver's tests loses at least one that v0.7.0 meets.** The centred drive loses one and gains five; the others lose one to five.
5. **The one that the centred drive loses says little.** It holds an arrival over pools to 1 % of a number of v0.7.0. With the grid moved, the centred drive is later than v0.7.0 at three of four placements, and v0.7.0 misses the limit itself. Exact friction is sooner at every placement tried, by 2 to 5 %.
6. **On that bed the step counts for much more than on a smooth one.** Shorter steps make the water 14 to 85 % later. Moving the grid by less than a cell changes it by up to 18 %.

## Options

- **A. Leave v0.7.0 as it is.** It stays slow in the first seconds, and says so (gap 218).
- **B. A new version with exact friction and centred drive.** About 10 to 15 % more time a step by the reference step; a compiled form to be written; four hours of measuring again. It mends the speed after ten seconds and a fifth to two fifths of the step error at 2 km, lets water over pools sooner, and loses four tests.
- **C. A new version with the centred drive alone.** Half of the error in speed, most of the distance, one test lost and five gained.
- **D. A smaller CFL number.** No new code: it is a setting. 0.2 halves the step error and more at 2.2 times the steps; 0.05 meets every limit of the plan at 9 times. The registered design of the ensemble fixes its settings, so it would be an amendment.

## Recommendation

**A: leave it.** About a second in an arrival does not pay for a new version and for records made again. The other errors of a real bed are far larger (gaps 84, 252 and 264).

If a new version is made for another reason, look at C first: no harm was found in it beyond the lost test and a bowl that loses 4 to 5 % of its energy in ten swings. What deserves work before any of these is the step on beds with pools (gap 294): there it changes an arrival by 14 % and more, and only one such bed was tried.

## Consequences

- If accepted: gap 218 stays open with its size now known, and gaps 294 to 296 are new. The switches stay in the tree, off.
- If B or C is chosen instead: the records that `docs/HANDOVER.md` lists for a change of `solver.py` and `solver_kernel.py` are made again, and the evidence for Q4 and Q5 as well.
- Either way v0.7.0 keeps every fault it had.

## Not shown

One dimension, smooth ground, one release. Fluxes of second order in time were not tried. That the rest of the step error at 2 km is the toe of the front fits the numbers and was not proved.
