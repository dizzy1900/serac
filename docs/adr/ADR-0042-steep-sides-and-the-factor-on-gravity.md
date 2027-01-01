# ADR-0042 — Steep valley sides and the factor on gravity

- Status: **Proposed.** Nothing of it is decided. It accepts no solver version and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-01. It takes up gap 206 and stands beside ADR-0037 and ADR-0040, which are also only proposed.
- Written by an AI agent, from a derivation and runs that the same agent planned and made. A second agent read the literature, and a third derived the terms on its own and tried to break the tests; what it found is in section 9 of the result page. **No person has reviewed any of it, and no specialist has seen it.**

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

**2. v0.7.0 is wrong in a filled valley with steep sides, and on the cells serac runs the error is small.** The rule by which the solver takes `theta` does not count the sides in the cells along the lowest line. In the two V-shaped valleys of gap 109 the arrival moves by 0 to 1 % at 60 m cells when the factor is changed and by 0 to 3 % at 30 m where no false pit holds the flow. Along the grid the steep V is 3, 7, 11 and 14 % sooner at 15, 10, 7.5 and 5 m, and still parting. The 18 to 25 % of gap 206 is what a model has in which every cell of the side counts, and fine cells lead there.

**3. The cosine explains none of the lateness of gap 109.** It hides up to 14 points of it, because the reference on fine cells is what the cosine slows. The lateness is the false pits (gap 125) and the staircase of a narrow valley (gap 127), as those gaps say.

**4. Friction on a steep side is open, and weighs more than the drive.** By the derivation a side bears the flow over more ground than map, so both parts of Voellmy's friction are larger there, by `1 / cos` of the side. Every published model that was read takes `mu g cos(theta)` with the local slope, as v0.7.0 does. Experiments on granular flow between upright walls take the pressure on the wall as the derivation does. In the steep V at 7.5 m cells with `mu = 0.03` the steady speed is 11.6 m/s in v0.7.0, 13.6 with the drive changed alone, and 9.8 with the friction changed too. No open measurement in a flume with sloping sides was found.

**5. Apart from the sides:** on a steep open slope the solver moves the flow over the map with its speed along the slope, which is `1 / cos(theta)` too fast: 15 % at 30 degrees, nothing in a valley.

## What a change would cost

- **Code.** The factor would no longer belong to the ground. It would be found in every step from the surface, in the reference step and in the compiled one, which must stay equal value for value. The switch that was measured exists for the reference step only; its cost in the compiled step was not measured.
- **Tests.** Of the 535 tests of the solver, the switch that was measured makes none missed that v0.7.0 meets, and one met that it misses. With the friction by the area of ground as well, one more is missed and two more are met. The lists of missed tests in the test files would have to be made again. The exact cases of this work are not among the solver's tests yet.
- **Records to measure again if `solver.py` or `params.py` changes** (`docs/HANDOVER.md`): the arrival effects, about 5 minutes; the benchmark conditions, about an hour; the benchmark cost, about three processor-hours on a quiet machine. Beside these, the lists of missed tests in the test files, the evidence for Q5, the record of ADR-0040 and this record are of v0.7.0 and would have to be made again.
- **A new version** is the owner's to accept, and the frozen design of the ensemble names the solver.

## Recommendation

**Keep v0.7.0 as it is, and take no new solver version from this work.** Write down the limit instead: in a valley with steep sides that is drawn with four or more cells across its flow, v0.7.0 gains speed and carries waves too slowly, by up to 29 and 16 % at 45 degrees; at 60 and 30 m cells in valleys like those tried the effect on arrival is 3 % or less, and at 5 m it is 14 %.

The reasons, in order of weight:

1. Changing the drive alone is not safe to do. The drive and the friction on a side are wrong in v0.7.0 in ways that cancel in steady flow. Mending the one that is settled and leaving the one that is open makes the flow faster than v0.7.0 *and* faster than the derivation: in steady speed in the steep V by 17 % and 39 %. With both changed, arrivals on fine cells are 4 to 10 % later than v0.7.0, not sooner.
2. At cells of 60 and 30 m there is almost nothing to gain: 0 to 3 %.
3. Every record of v0.7.0 would have to be measured again for it.

If cells of 15 m or finer are ever chosen for gorges, this comes back, and then the order is: first the friction on a side, by a measurement or by a specialist's word (gap 273, and it belongs with question Q1); then the factor and the friction together in one version, judged by the exact cases of the plan, which exist now as a program.

This is a recommendation about solver work. It is not an answer to any question of the owner.

## Consequences

- If accepted: gaps 271 to 273 stay open with their owners named; the switches stay in the tree, off; gap 206 can be narrowed by whoever holds it to "the drive is answered, the friction is not".
- If refused: nothing changes. Nothing was built into the solver.
- Either way v0.7.0 keeps this error, and an arrival from fine cells in a steep gorge is late by a part of it.

## Not shown

- Nothing was compared with an event or a measured flow. The exact cases are for a fluid without friction.
- The valley arrivals have no reference but this solver on finer cells (gap 208).
- Bends, real ground, erosion and fronts over rough ground were not run with the changed factor.
- The derivation is one AI agent's, checked by another of the same make.
