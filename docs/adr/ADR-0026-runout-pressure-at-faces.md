# ADR-0026 — The pressure that the centred source leaves out

- Status: accepted
- Date: 2026-12-26

## Context

Solver v0.5.0 brings flow over level floors broken by drops too early (ADR-0025): 14 to 47% at 60 m cells and 9 to
22% at 30 m on seven beds. The independent one-dimensional scheme is 2 to 4% off at 30 m. The two differ in several
things, so each was switched off in the independent scheme in turn. A second time stage does not matter. Slopes for
velocity do not matter. **The pressure does.** The independent scheme carries it in its HLL flux. serac takes all of
it from a centred gradient, `-g cos(theta) h grad(h + b)`. With that gradient in place of its own pressure, the independent
scheme is 10 to 43% early as well (measured while choosing, with no committed record).

## Decision

The solver becomes v0.6.0. Each face passes the part of HLL's pressure that the source leaves out. The source gives
both cells what a pressure of `g hl hr / 2` at the face would. HLL's is more than that by

    g (hl^2 - hr^2) (S+ + S-) / (4 (S+ - S-))  +  g (hl - hr)^2 / 4

with `g` for `g cos(theta)` and `hl`, `hr` the depths at the face. One cell gives it and the other gets it, so it makes no momentum. It is exactly
zero between equal depths at rest, so a lake stays one. No constant is introduced, and there is still one stage a step.

Three limits go with it:

- **It is scaled by how open the two cells are on their far sides.** Beside a wall the source reads the surface from
  one side alone and leaves nothing out. Without this, channels at an angle to the grid lost more speed.
- **It is zero between cells that friction holds**, like the mass flux.
- **Corner links do not carry it.** Doing so made no difference worth its cost.

It was chosen on the verification cases only. No Langtang arrival or reach was read. No bound was moved.

## What it gives

Arrival error against the independent scheme at 7.5 m cells (negative is early;
`reports/runout/independent_1d_v0.5.0.json` and `independent_1d_v0.6.0.json`):

| Bed | 60 m: v0.5.0 | 60 m: v0.6.0 | 30 m: v0.5.0 | 30 m: v0.6.0 |
|---|---|---|---|---|
| 12 m every 600 m | -21% | -15% | -12% | -7% |
| 4 m every 240 m | -21% | -19% | -9% | -6% |
| 6 m every 600 m | -18% | -14% | -10% | -7% |
| 40 m every 300 m | -14% | -9% | -12% | -9% |
| 30 m every 600 m | -26% | -18% | -14% | -8% |
| 60 m every 600 m | -42% | -37% | -15% | -10% |
| 100 m every 900 m | -47% | -43% | -22% | -19% |

At 30 m cells six of the seven beds are now within 10%, where two were. At 60 m one is, where none was. That is for one place of the
grid on each bed. Over four places,
against the independent scheme at 3.75 m (`reports/runout/grid_convergence_v0.6.0.json`):

| Cell | Error in arrival: v0.5.0 | v0.6.0 | Beds within 10% at every place: v0.5.0 | v0.6.0 |
|---|---|---|---|---|
| 60 m | -12 to -54% | -7 to -51% | 0 of 7 | 1 of 7 |
| 30 m | -9 to -33% | -6 to -30% | 2 of 7 | 4 of 7 |
| 20 m | -6 to -28% | -3 to -25% | 3 of 7 | 4 of 7 |
| 15 m | -4 to -18% | -2 to -15% | 6 of 7 | 6 of 7 |
| 10 m | -2 to -19% | 0 to -17% | 6 of 7 | 6 of 7 |

At 30 m cells the four beds within 10% at every place are those with drops of 4, 6 and 12 m, and of 40 m every 300 m, where the
drops are ramps. Drops of 30 m and 60 m every 600 m are up to 14% and 22% early at 30 m and need 15 m cells. Drops of 100 m are still
12% early at 5 m.

Also better: discharge over a sill (0.83 of the critical-flow value at 20 m cells, from 0.82) and the Ritter dam break (4.9%
error at 200 cells, from 5.4%).

## What got worse

It misses 41 verification cases, where v0.5.0 missed 38. One is newly met and four are newly missed:

| Case | v0.5.0 | v0.6.0 | Bound |
|---|---|---|---|
| Edge of a 5 m slab below yield, 30 m cells (two cases) | 30 m | 90 m | 30 m |
| Noise on a uniform flow at Froude number 1: share left | 8% | 19% | 10% |
| Front along a channel two cells wide, one row up in three | 0.912 | 0.891 | within 10% |

- **The slab.** Its edge is steeper than friction holds, so it must relax. As cells shrink to 3.75 m both versions tend to about 45 m. At
  30 m v0.5.0 fell short of that and v0.6.0 overshoots. The bound was not moved.
- **The noise** does not grow. At that speed one of the two waves stands still, and nothing carries it away.

Among cases already missed, channels at 6 and 14 degrees to the grid lose 1 to 3 points of speed more (0.81 to 0.89 of the right
one), and a one-cell channel carved in the pattern EED runs its front at 0.74 (0.78). At the foot of a slope at 90 m cells one cell
still moves, at 0.4 mm/s, where none did.

The second review measured four more losses. No test covers them, and its scripts are not committed:

- **A pile just above yield starts harder.** A cone at 1.001 of yield (`mu` 0.3, 60 m cells) reaches 5.7 m/s where v0.5.0 gave 0.46, and
  moves 4.1% of its volume (2.8%). At 1.5 times yield the two agree. The pressure comes on in full once the surface is steeper than friction holds.
- **A disturbed pile near yield loses more.** The pressure is held back only where both cells are at rest. One cell set going at 3 m/s in a cone at
  0.95 of yield moved 0.88% of the volume (0.24%), and a 4 m stream took 0.64% of a pile (0.22%). It stayed local in every case tried.
- **On exactly level dry ground, 1e-12 m of noise in the bed** moves the arrival in single cells by up to 4 s in one-way flow (2 s). For a spreading
  disc it is 8 s (10 s).
- **In the first 150 m of an even slope** at 60 m cells the front is up to 28% earlier than v0.5.0's, and further from the answer at 15 m. From 450 m
  on the two agree within 5%.

**Do not run it at a CFL number of 0.9.** Noise on level flow grows there. At 0.8 and below it decays, and at 0.85 it hardly does, so the margin is small. The default is 0.45, and `SolverSettings`
still allows 0.9 because the positivity test runs at it.

A step costs about 7% more than v0.5.0's on the 60 m corridor grid (`reports/runout/step_cost_v0.6.0.json`). The machine was busy, so take
that as rough: repeats differ by up to 50%.

## Alternatives considered

Measured while choosing, with no committed record.

- **Dropping the gain of water that falls a step** (`_fall_gain`) as well. Arrivals improve more, to 1 to 14% early at 30 m. But that rule
  keeps the energy of falling water right, and without it a smooth steep bed came out late.
- **Upwind pressure on the upper cell only.** It lost momentum at dry fronts.
- **The term at every face alike, without the scaling.** Channels at 14 degrees and 120 m wide ran at 0.77.
- **A two-stage step.** Rejected in ADR-0025, and the experiment above shows that it would not have helped.

## Consequences

- **The early arrivals are smaller, not gone.** Drops of 100 m stay 18 to 30% early at 30 m cells. No 60 m ensemble should be frozen on this.
- The solver runs clean on the 60 m corridor bed in six runs of 300 to 1,200 s: mass closed to 2e-16, no repair, no clipped
  velocity and no step at the floor of `dt` (`reports/runout/corridor_stability_v0.6.0.json`). No arrival or reach was read.
- The version changes so that no result of v0.5.0 can be mixed with these. No ensemble was ever run with v0.5.0.
- **An AI agent reviewed the first form of v0.6.0 on 26 December 2026 and rejected it.** It found two faults, both reproduced and
  fixed here with the repairs it proposed and tested. The term pushed between cells at rest, and threw the thin edge of a resting pile at up to 27 m/s. And dry ground
  uphill counted as open where the same ground with 1e-9 m of water did not, which brought a front up to 40% early. Two new tests (six cases) guard them.
  The same agent then accepted the repaired code, with the losses listed above. It proposed those repairs itself, so that second review was not independent of
  them. No person has reviewed any of it.
- **The owner accepted v0.6.0 on 26 December 2026** in place of v0.5.0, with the losses above. That accepts the solver as a base for further
  work. It does not clear it for an ensemble, and it does not accept the red criteria of `validate-runout`.
- The independent scheme is one-dimensional and was written by the same AI agent. It is a check on the numerics, not validation.

## Note, 31 December 2026: the reference was late

The independent scheme had no wall at the end of its grid, and arrived late on six of the seven beds (gap 211 of `RELEASE_STATUS.md`). The text above is left as it was written. Against the same scheme with a wall, v0.6.0 is:

- at one place of the grid, against 7.5 m cells: 9 to 36% early at 60 m cells and 4 to 9% at 30 m, where this page has 9 to 43% and 6 to 19%;
- over four places, against 3.75 m cells: 7 to 46% early at 60 m and 4 to 22% at 30 m, not 7 to 51% and 6 to 30%. **These are the figures to use.** At 15 m all seven beds are within 10% at every place, not six.
- Drops of 100 m are 9 to 22% early at 30 m cells by the place of the grid, not 18 to 30%, and 1% early at 5 m, not 12%.

The conclusion stands: the early arrivals are smaller and not gone. Old and new side by side: `reports/runout/DROP_REFERENCE.md`.
