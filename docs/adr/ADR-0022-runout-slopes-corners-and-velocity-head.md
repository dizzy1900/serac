# ADR-0022 — Runout solver v0.4.0: slopes are not steps, corners pass water, moving water climbs

- Status: accepted; two independent reviews on 2026-12-24 found defects, and a third review of the
  fixes found more. All are answered below. The third reviewer re-ran their
  cases on the fixes (`e46b680`) on 2026-12-25 and closed both main findings. All reviewers were AI
  agents
- Date: 2026-12-24
- Extends ADR-0024, which was decided first. The two were first numbered 0021 and 0018; other open
  branches hold those numbers.

## Context

v0.3.0 made a dry bank a wall by using the interface depth `h*` everywhere. On a coarse grid that
rule is too strong in three places (`RELEASE_STATUS.md` gaps 83 and 84):

- It takes the whole fall of the bed between two cells for a step. Where the bed falls by more than
  the flow depth per cell, subcritical flow carried mass 16 to 45% faster than `h U`. On ground that
  rises that fast, a moving slug did not move at all.
- It ignores what moving water can climb, so run-up was too low and depended on the cell size.
- Cells that share only a corner exchange nothing. The corridor bed is filled to drain through eight
  neighbours, so a valley floor one cell wide and diagonal was a dam.

The acceptance cases, with their tolerances, were committed before the scheme was in the tree
(`tests/unit/models/test_runout_solver_acceptance.py`). They are not blind: the design study behind
them had already run a prototype. Nothing was chosen on Langtang arrivals or reach.

## Decision

**In the flux.**

1. The part of the bed's fall that the neighbouring falls share is a slope and not a step (minmod
   over three falls). Beside a cell at rest it is limited to what friction holds.
2. The velocity head of motion towards a face is added to the water level before it is compared with
   the step.
3. Wave speeds are those of the water that crosses the face.
4. Cells that share only a corner have a link with the same flux. Its weight is what the two ways
   round the corner cannot carry, so it is zero in open water and in flow along one axis.

**In the source.** The surface gradient is a least-squares fit over the neighbours that touch the
cell's water, one-sided beside a wall. `cos(theta)` belongs to the ground alone. Only the water that
stays in a cell is driven.

**In the terrain.** `build_terrain(connectivity=...)` is `links` by default: the bed is only filled,
and the solver passes the corners. `carve` cuts the bed until it drains through faces. Either way
`CorridorTerrain.connectivity_report()` lists what was changed and what is left to the links.

## Where this departs from the design study

The study's prototype failed three cases that its own list did not contain, so the links differ:

- Its link opened only if *nothing* crossed the faces round the corner. A film of 1e-6 m on the
  banks, or banks 6 to 12 m high beside 8 m of flow, shut it completely. The weight now follows the
  share of the water that can take the way round.
- It took the whole diagonal fall as slope, and a channel climbed its own 150 m bank once the bank
  was wet. Only what the faces beside the corner call slope is taken out.
- Momentum that a cell's own water can carry neither way is spent. Water falling in from a bank used
  to keep it alive.

## What two independent reviews found, and what was done

The first draft (commit `09ece8b`) was reviewed twice, separately, and neither review passed it. The
version number stays 0.4.0, because that draft was never released and no ensemble was run with it.

| Finding | Answer |
|---|---|
| Energy rose by 6 to 47% when moving water climbed a step | **Fixed.** Beside water at least as deep as its own, a cell did not feel the ground it was climbing. That was an error in the fit, not a limit. The rest of the climb, which the source cannot see, is now taken from the momentum that crosses. With `cos(theta)` set to 1, total energy does not rise in any of 27 climbs, 6 walls, 18 oblique edges and 9 patches of rough ground. **The solver as shipped does not have it at 1**, and there energy rises in 4 of the 27, by up to 2.2%. Long ramps gain more; see the third review. One case still fails: a cliff in a one-cell diagonal channel, found while testing the fix (17% at 150 m) |
| Flow over level ground broken by drops arrives 30 to 42% early, and the documents said late | **Partly fixed, and the documents were wrong.** A bare drop no longer pulls on the water at its edge. On three such beds arrivals are still 22 to 29% early at 60 m cells and 12 to 17% at 30 m, against the same scheme at 3.75 m. That range holds for those beds only; see the third review. v0.3.0 has the same error (36, 22 and 24% at 60 m). Six strict expected failures |
| Corner links lower a dam that runs oblique to the grid | **Fixed.** A corner between two higher cells is shut when the ground its upper cell belongs to drains through a face. The dam then holds exactly what its faces hold. That is still too little at 60 m cells: 16 to 24 m of a 30 m dam. Three strict expected failures |
| A diagonal wall one cell thick leaks | **Not fixed.** To the scheme it is the same as a diagonal valley floor. One strict expected failure; `connectivity.json` now counts such corners |
| A cell that empties keeps the momentum its whole column was given, up to the 120 m/s clip | **Fixed** |
| Energy grows by 19% in a smooth bowl | **Mostly fixed**: 4%, and then it stays |
| Three rules had no test that failed without them | The cap of the drive at `g` is **deleted**. This record said that it had no use. That was wrong: it limited the defect at an edge that the third review found. The other two now have a test |
| No record of the corridor stability runs | `reports/runout/corridor_stability_v0.4.0.json`, from `scripts/runout_stability_report.py` |
| The kernel is still plain numpy | **Not done.** It needs a new dependency, which is the owner's decision |

## What a third review found in those fixes

It reviewed commit `50dda75`. Before and after are the measured values.

| Finding | Before | Answer | After |
|---|---|---|---|
| Water at a cliff edge that moves away from the drop, at 1 mm/s, felt the whole drop | 98 m/s after one step from 2 m of water at 150 m; energy created | **Fixed.** The whole drop pulls only on water that moves away from the edge while more comes up over it. That is what pays for a climb | 1.3 m/s, as for water at rest; energy falls in every step |
| The same on random ground with 300 m of relief, water moving at random | energy up by as much as 1.9% on 4 of 8 grounds, and the 120 m/s clip on 2 more | **Fixed** by the same rule | no rise and no clip on any |
| A corner link charged nothing for a step climbed through it | energy up by 9.4% at a 40 m step in a staircase channel, 54% of the water past it at twice the energy-conserving speed | **Fixed.** Links charge as faces do | no rise; 0.97 of the energy-conserving speed |
| Arrivals over flats: 22 to 29% early holds for the three recorded beds only | | **Not fixed, now measured.** On four more beds, with drops of 30 to 100 m, 12 to 58% early at 60 m cells and 9 to 31% at 30 m. It grows with the drop, and moves by up to 13 points with where the grid falls | four more strict expected failures |
| Climbing an even slope adds energy | | **Not fixed, now recorded.** 2 to 3% at 60 m cells on 10 to 30% slopes with `cos(theta) = 1`; as shipped, 7% on a long ramp of 31 degrees and 10 to 13% at 45 degrees, at 30 and 15 m cells. Most of that is in the equations, which lift water `u^2 / (2 g cos(theta))` | five strict expected failures |
| The ridge rule can shut the main corner of a valley beside a side branch only millimetres lower, on a filled bed too | | **Not fixed, now recorded.** The front is 6 to 36% late, more the longer the branch. This record and the others admitted the unfilled case only | two strict expected failures |
| Two rules could be removed without a test failing | | The scaling of the climb tolls by the limiter is **gone**: the tolls are now part of the flux that is scaled. The rule for a bare step at a link has a test | |

The review proposed to charge a link with the whole step of the bed. That also charges an even slope:
run up a 10% slope along a one-cell diagonal channel, the centre of mass reached 0.81 of its velocity
head, against 0.99 along an axis. The link now charges the step less what is slope along the
diagonal, as a face does, and it reaches 0.98.

**That holds in a straight diagonal channel only.** In a bend the next cell along the diagonal is a wall, so
none of the rise counts as slope and all of it is charged. The re-check measured the lift of the centre of
mass over the velocity head, 5 m deep at 30 m/s in 60 m cells without friction. With one corner in every
three moves it was 0.64 on a 10% slope, against 0.96 in a straight channel (0.71 before this change), and
0.41 on a 20% slope easing to 5%, against 0.89 (0.66 before). Flow that climbs a winding valley therefore
gets less far than it should. No energy is added. With friction (mu 0.05, xi 1000) this change moved it
by 0.03 at most. **This has no test yet.** A fix would take the slope along the channel's own path.

**The cap of the drive did not come back.** With the fix no case needs it, and with it the long ramps
get worse: with `cos(theta) = 1`, 14.5% instead of 0.4% at 45 degrees and 15 m cells.

What the fixes leave: energy still rises by 0.05% when a block climbs 40 m through corners from close
by. For a moment in a run, though not above the start, it rises by 0.24% on such a climb from further
off, and by 0.002 and 0.005% in two wider diagonal channels. It rises by 0.14% where a jet only just
clears a 150 m cliff, which is older than the fixes. All five are strict expected failures.

Two other remedies were tried and dropped after the first two reviews. Charging the whole climb in
the flux let 68 to 77% of a flow over a 40 m step that hydraulics says is choked. Giving falling
water no speed at all made flow down smooth curved slopes up to 38% late.

## Amendment, 2026-12-25: why arrivals over drops are early, and three fixes that were not adopted

**The solver did not change.** `docs/HANDOVER.md` put these arrivals first, so their cause was looked for,
with an independent one-dimensional scheme to compare against (`scripts/runout_independent_1d.py`:
hydrostatic reconstruction with the pressure in the flux, second order, no shared solver code).

Error in arrival against that scheme at 7.5 m cells (`reports/runout/independent_1d_v0.4.0.json`):

| Bed | this solver, 60 m | 30 m | 7.5 m | independent, 60 m | 30 m |
|---|---|---|---|---|---|
| 12 m every 600 m | -32% | -21% | -8% | -10% | -3% |
| 4 m every 240 m | -24% | -15% | -5% | -9% | -3% |
| 6 m every 600 m | -27% | -16% | -7% | -5% | -2% |
| 40 m every 300 m | -16% | -14% | -4% | +6% | +2% |
| 30 m every 600 m | -40% | -24% | -9% | -12% | -4% |
| 60 m every 600 m | -54% | -26% | -9% | -24% | -4% |
| 100 m every 900 m | -60% | -36% | -20% | -28% | -4% |

- **The recorded reference arrivals are 3 to 5% too early** on the first three beds. They are this scheme's own
  answer at 3.75 m cells. The tests keep them: a bound is not moved after a result has been seen.
- On ramps steeper than about 12 degrees the two solve different equations, since only this solver has
  `cos(theta)`. Part of the last two rows is that.
- **The drop itself is not the cause.** Without any of the speed that falling water gains, the three recorded beds
  are still 22 to 25% early at 60 m cells. Water leaves the level floors too fast.

Three rules address that, each without a number to tune. Values are arrival over the recorded reference, except
for the last four rows: speed over the analytic speed, and greatest energy over the energy at the start.

| Case | as it is | (a) depth | (b) pressure | (c) edge | all |
|---|---|---|---|---|---|
| 12 m every 600 m, 60 m cells | 0.72 | 0.77 | 0.72 | 0.76 | 0.82 |
| 12 m every 600 m, 30 m cells | 0.83 | 0.88 | 0.85 | 0.87 | 0.92 |
| Channel at 14 degrees, 120 m wide | 0.84 | 0.84 | 0.79 | 0.83 | 0.76 |
| Channel at 37 degrees, 240 m wide | 0.96 | 0.96 | 0.95 | 0.95 | 0.94 |
| One-cell channel through faces (EED) | 0.79 | 0.79 | 0.75 | 0.75 | 0.71 |
| Smooth bowl, energy (bound 1.1) | 1.07 | **1.97** | 1.04 | 1.05 | **2.04** |

- (a) HLL's viscosity does not act on the part of a difference in depth that the differences either side share.
  On a level floor it takes the steady fall in depth for a jump.
- (b) The momentum flux gains the part of HLL's pressure that depends on the direction of flow. The source weights
  both sides equally, so water at critical speed still feels what is downstream of it.
- (c) At an edge the source takes the mean of the pressures either side, not zero on the far side.

With all three, six recorded misses are met and seven other cases fail. **(a) is unstable with one-stage time
steps**: it doubles the energy in the bowl. Keeping the share of the viscosity that such a step needs (as
Lax-Wendroff does) still gave 1.57. **(b) and (c) slow channels oblique to the grid**, which are already
slow and which real valleys are full of. Neither trade was accepted.

**Done since, in another form: ADR-0025** gives the depth a slope in one stage. The two-stage step recommended here was
built and not adopted.

**Recommended next: second order in space with a two-stage step.** The independent scheme shows what that can
reach: within about 12% at 60 m cells for drops up to 30 m, and 4% at 30 m. It roughly doubles the cost of a step, so it
belongs with the decision on a compiled kernel. It also needs its own proofs of balance at rest and of positive
depth. Whether it helps the oblique channels is not known; the comparison is one-dimensional.

**Note of 31 December 2026.** The independent scheme that the amendment above compares with had no wall at the end of its grid, so it arrived late on six of
the seven beds. The early errors of v0.4.0 in it are therefore too large. `reports/runout/DROP_REFERENCE.md` tells by how much; the text above is left as it was written.

## Alternatives considered

- **`carve` as the default.** It needs 853 cuts at 60 m cells, up to 44 m deep (1,528, up to 32 m, at
  30 m): trenches the ground does not have. The carved channel is also longer: fronts along mixed carved chains run at 0.79 and 0.80 of the analytic
  speed, against 1.05 and 1.03 with links.
- **Filling through four neighbours.** It needs no solver change and turns valley reaches into flats
  on which a Coulomb rheology stops.
- **An eight-neighbour flux everywhere.** It would change every open-water and one-directional
  result, where the four-face scheme is already right.
- **Second order.** (The amendment above now recommends it.) It would address the oblique channels' form drag. It is a new scheme with its own
  positivity and well-balancing proofs, and it is not needed to remove the three defects above.
- **Compiling the kernel now.** Left for a later step. `numba` is not a dependency. (Since done: ADR-0028.)

## Consequences

- Forty acceptance cases and one older criterion are unmet. They are strict expected failures
  with their measured size, listed in gap 84. **No ensemble should be frozen on v0.4.0 until the
  owner accepts them or they are fixed.** The early arrival over flats matters most, because a
  drainage fill turns valley floors into flights of flats.
- A 60 against 30 m comparison is not evidence of convergence on such ground.
- On the 60 m corridor bed it is stable: six runs of 300 to 1,200 s, `mu` 0.002 to 0.3, on the
  filled, the carved and the raw bed, with mass closed to 3e-16 and no repair, clipped velocity or
  step at the floor of `dt` (`reports/runout/corridor_stability_v0.4.0.json`). No arrival or reach
  was read.
- A step costs about 3.6 times what it did in v0.3.0 on the 60 m corridor grid, over the first 200
  s of one run (`reports/runout/step_cost_v0.4.0.json`). The answers to the third review add 4% to
  a step, within the noise.
- `validate-runout` stays red: there is still no ensemble for the current solver. CI's
  `--allow-unmet` list is unchanged.
- No number that v0.2.0 produced is changed. `langtang_sanity.md`, `SUMMARY.md` and `CASCADE_V0.md`
  carry a notice that names the solver current when they were written, so `validate-runout` accepts any
  solver version this repository has had there; every other byte of `langtang_sanity.md` must match a
  fresh render. When this branch took in `main`, the three were generated again, because the recorded
  arrivals and the cascade rules had changed; the notice now names v0.4.0.
- The notice alone cannot show which ensemble a report is about. `langtang_sanity_is_of_the_frozen_ensemble`
  therefore requires the solver version and design hash the comparison states to be those of the frozen
  design and of the members in the index. A mismatch is an error, not an unmet criterion.
- A bed's fingerprint covers the connectivity and the carved bed when `carve` is used.
