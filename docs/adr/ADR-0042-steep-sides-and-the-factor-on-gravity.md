# ADR-0042 — Steep valley sides and the factor on gravity

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-01. It takes up gap 206 and stands beside ADR-0037 and ADR-0040, which are also only proposed.
- Written by an AI agent, from a derivation and runs that the same agent planned and made. A second agent read the literature, and a third derived the terms on its own and tried to break the tests; what it found, which changed this page, is in section 9 of the result page. **No person has reviewed any of it, and no specialist has seen it.**

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, contract, bound and registered plan are as they were. Solver v0.7.0 is the default and gives the same bytes as before; a test shows that. It is **not r.avaflow**.

## Context

The solver multiplies gravity by `cos(theta)`, and takes `theta` from the steepest slope of the ground, valley sides included. In a V-shaped valley with sides of 45 degrees that takes 29 % off the drive along the valley on every cell where the side counts. A model along the valley line without the sides in the cosine was 18 to 25 % earlier (gap 206). Nobody had tested which is right. Too late is the dangerous side.

The plan, `reports/runout/SIDE_SLOPE_PLAN.md`, holds the derivation from the balance in three dimensions and was committed and pushed before any program or run. The results are in `reports/runout/SIDE_SLOPE.md`, `side_slope_v0.7.0.json` and `side_slope_exact.json`. Every bed is made up. Nothing was run on the Langtang corridor or on an event of the benchmark.

## What was found

**1. Which form is right for which ground. It is not the ground that decides but what the flow does on it.**

| Where | Factor on gravity, pressure and wave speed | How sure |
|---|---|---|
| A sheet on an open slope, its surface parallel to the ground | the cosine of the steepest slope, as v0.7.0 | settled: textbook, and the solver's tests |
| A valley that the flow fills, its surface level across | the cosine of the valley's own fall. **The sides do not count** | settled for the drive: it follows from Newton's law alone, since the ground cannot push along a straight valley. Shown by an exact test that v0.7.0 misses by 21 % on 3.75 m cells, and by the speed of long waves in a canal, which a program for the full equations confirms |
| Flow that runs down a valley side towards the valley line | the cosine of the side | settled as the first row |
| Between these | `1 / sqrt(1 + grad s . grad b)`: the ground's slope as far as the free surface slopes with it | derived here; two published models have forms of the same kind, one has the opposite. Not tested between the two ends |
| A bend | no cosine supplies what is missing there, the centripetal part of the normal stress | derived and published; not run |
| A front, and flow as deep as it is wide that moves across the valley | none of these forms holds | stated, not mended |

**2. v0.7.0 is wrong in a filled valley with steep sides, and how much depends on how many cells the flow is wide and on its angle to the grid.** The rule by which the solver takes `theta` does not count the sides in the cells beside the lowest line of a valley that runs along the grid; across the grid it does. The drive of a slug without friction in a V with sides of 45 degrees is 2 % low at 30 m cells along the grid when the flow is 2.4 cells wide, 13 to 21 % low across the grid, and 12 to 22 % low at 60 m cells when the flow is three to six cells wide. An earlier draft said that on the cells serac runs the error is small. The independent check showed that to be wrong.

**3. In arrival times it is smaller.** In the two V-shaped valleys of gap 109, whose flow is one to three cells wide at 60 and 30 m, the arrival moves by 0 to 1 % at 60 m and by 0 to 3 % at 30 m when the factor is changed, where no false pit holds the flow. With a release 90 m deep in the steep V it is 0 to 9 % sooner at 60 m and 3 to 12 % at 30 m. Along the grid on finer cells the steep V of gap 109 is 3, 7, 11 and 14 % sooner at 15, 10, 7.5 and 5 m, and still parting. The cosine explains none of the lateness of gap 109: it hides up to 14 points of it, against a reference that has itself not converged. That lateness is the false pits (gap 125) and the staircase of a narrow valley (gap 127), as those gaps say.

**4. Friction on a steep side is open, and weighs as much as the drive, the other way.** By the derivation a side bears the flow over more ground than map, so both parts of Voellmy's friction are larger there, by `1 / cos` of the side. No published model that was read has that; on a plane all agree with v0.7.0. Experiments on granular flow between upright walls take the pressure on the wall as the derivation does. In the steep V with `mu = 0.03` the speed after 150 s is 11.6 m/s in v0.7.0, 13.6 with the drive changed alone and 9.8 with the friction changed too on 7.5 m cells, and 12.9, 13.1 and 12.5 on 15 m cells: the sizes depend on the cells, the order does not. With both changed, every arrival measured at 60 and 30 m is within 2 % of v0.7.0, the deep release included, and on finer cells up to 10 % later. No open measurement in a flume with sloping sides was found.

**5. Apart from the sides:** on a steep open slope the solver moves the flow over the map with its speed along the slope, which is `1 / cos(theta)` too fast: 15 % at 30 degrees, nothing in a valley.

## What a change would cost

- **Code.** The factor would no longer belong to the ground. It would be found in every step from the surface, in the reference step and in the compiled one, which must stay equal value for value. The switch that was measured exists for the reference step only; its cost in the compiled step was not measured.
- **Tests.** Of the 535 tests of the solver, the switch that was measured makes none missed that v0.7.0 meets, and one met that it misses. With the friction by the area of ground as well, one more is missed and two more are met. The lists of missed tests in the test files would have to be made again. The exact cases of this work are not among the solver's tests yet.
- **Records to measure again if `solver.py` or `params.py` changes** (`docs/HANDOVER.md`): the arrival effects, about 5 minutes; the benchmark conditions, about an hour; the benchmark cost, about three processor-hours on a quiet machine. Beside these, the lists of missed tests in the test files, the evidence for Q5, the record of ADR-0040 and this record are of v0.7.0 and would have to be made again.
- **A new version** is the owner's to accept, and the frozen design of the ensemble names the solver.

## Recommendation

**Keep v0.7.0 as it is, take no new solver version from this work, and have the friction on a steep side settled before anything else is done about it.** Write down the limit instead: in a valley with steep sides, v0.7.0 gains speed and carries waves too slowly wherever the flow is three or more cells wide or the valley crosses the grid, by up to 29 and 16 % at 45 degrees. **If the friction on a side is as v0.7.0 and the published models have it, v0.7.0 is late there**: by up to 9 % at 60 m and 12 % at 30 m in the deep release tried, and 14 % at 5 m. If it is as the derivation has it, v0.7.0 is within 2 % at 60 and 30 m, for the wrong reasons. Nobody knows which. Too late is the dangerous side.

The reasons, in order of weight:

1. Changing the drive alone cannot be shown to be right. The drive and the friction on a side differ from the derivation in v0.7.0 in ways that nearly cancel. Mending the one that is settled and leaving the one that is open makes the flow faster than v0.7.0 *and* faster than the derivation. It would be the safer side for a warning, and it would be a solver that is known to be wrong in one term in order to be early.
2. What would settle it is a measurement, or a specialist's word, and not more runs (gap 273).
3. Every record of v0.7.0 would have to be measured again for a change.

The order then is: first the friction on a side (gap 273; it belongs with question Q1); then the factor and the friction together in one version, judged by the exact cases of the plan, which exist now as a program. Whether to take the early side meanwhile, by the drive alone, is a question of how serac should err and is the owner's; this ADR does not answer it.

This is a recommendation about solver work. It is not an answer to any question of the owner.

## Consequences

- If accepted: gaps 271 to 273 stay open with their owners named; the switches stay in the tree, off; gap 206 can be narrowed by whoever holds it to "the drive is answered, the friction is not".
- If refused: nothing changes. Nothing was built into the solver.
- Either way v0.7.0 keeps this error, and whether an arrival in a steep gorge is late by it depends on the friction that nobody has measured.

## Not shown

- Nothing was compared with an event or a measured flow. The exact cases are for a fluid without friction.
- The valley arrivals have no reference but this solver on finer cells (gap 208), and that reference has not converged.
- One release depth beyond those of gap 109 was tried, in one valley. Arrivals with friction in wide flows across the grid on fine cells were not run.
- The switch for the friction acts only in cells where the solver's own cosine counts the side.
- Bends, real ground, erosion and fronts over rough ground were not run with the changed factor.
- The derivation is one AI agent's, checked by another of the same make.
