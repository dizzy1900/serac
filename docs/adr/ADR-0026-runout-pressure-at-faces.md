# ADR-0026 — The pressure that the centred source leaves out

- Status: proposed; the owner has not yet accepted v0.6.0
- Date: 2026-12-26

## Context

Solver v0.5.0 brings flow over level floors broken by drops too early (ADR-0025): 14 to 47% at 60 m cells and 9 to
22% at 30 m on seven beds. The independent one-dimensional scheme is 2 to 7% off at 30 m. The two differ in several
things, so each was switched off in the independent scheme in turn. A second time stage does not matter. Slopes for
velocity do not matter. **The pressure does.** The independent scheme carries it in its HLL flux. serac takes all of
it from a centred gradient, `-g cos(theta) h grad(h + b)`. With that gradient in place of its own pressure, the independent
scheme is 10 to 43% early as well.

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

So 30 m cells are enough for drops of up to 40 m. Drops of 60 m need 15 m cells for every place, and drops of 100 m are still 12% early at 5 m.

Also better: discharge over a sill (0.83 of the critical-flow value at 20 m cells, from 0.82) and the Ritter dam break (4.9%
error at 200 cells, from 5.4%).

## What got worse

It misses 41 verification cases, where v0.5.0 missed 38. One is newly met and four are newly missed:

| Case | v0.5.0 | v0.6.0 | Bound |
|---|---|---|---|
| Edge of a 5 m slab below yield, 30 m cells (two cases) | 30 m | 90 m | 30 m |
| Noise on a uniform flow at Froude number 1: share left | 7% | 19% | 10% |
| Front along a channel two cells wide, one row up in three | 0.912 | 0.891 | within 10% |

- **The slab.** Its edge is steeper than friction holds, so it must relax. As cells shrink to 3.75 m both versions tend to about 45 m. At
  30 m v0.5.0 fell short of that and v0.6.0 overshoots. The bound was not moved.
- **The noise** does not grow. At that speed one of the two waves stands still, and nothing carries it away.

Among cases already missed, channels at 6 and 14 degrees to the grid lose 1 to 3 points of speed more (0.81 to 0.89 of the right
one), and a one-cell channel carved in the pattern EED runs its front at 0.74 (0.78).

**Do not run it at a CFL number of 0.9.** Noise on level flow grows there. At 0.8 and below it decays. The default is 0.45, and `SolverSettings`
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
  uphill counted as open where the same ground with 1e-9 m of water did not, which brought a front up to 40% early. Three new cases guard them.
  It has not reviewed the result since. No person has reviewed any of it.
- The independent scheme is one-dimensional and was written by the same AI agent. It is a check on the numerics, not validation.
