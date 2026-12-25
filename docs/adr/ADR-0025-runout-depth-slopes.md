# ADR-0025 — A slope for the depth in each cell, and gravity after the flux

- Status: accepted
- Date: 2026-12-25

## Context

Solver v0.4.0 drains level floors too fast. Against an independent one-dimensional scheme, flow over level
ground broken by drops arrives 16 to 60% early at 60 m cells on seven beds, and 14 to 36% at 30 m. ADR-0022
(amendment of 25 December) traces this to HLL's viscosity, which takes the steady fall in depth along a floor for
a jump. Three small fixes were rejected there, and a second-order scheme with a two-stage step was recommended.

## Decision

The solver becomes v0.5.0. Three things change; no new constant is introduced.

1. **The depth has a minmod slope in each cell**, and the flux uses the depth at the face. The slope closes the
   difference between the two interface depths and no more, so a lake at rest stays exactly at rest. It is zero
   beside dry cells and walls, and in or beside cells that friction holds.
2. **The surface gradient is taken from the depth the fluxes have just left**, not from the one they started from.
   With slopes and a plain step, energy in the smooth bowl doubled. With this order it stays within 1%.
3. **That gradient acts on the same depth it was taken from**, so pressure cancels between cells. The exception is
   a cell that water falls into over a bare step, which keeps v0.4.0's rule.

**This is not a full second-order scheme.** Velocities, fronts, banks, corner links, and the climb and fall of a
step stay first order. The recommended two-stage step was built and not adopted; see below.

It was chosen on the verification cases only. No Langtang arrival or reach was read. No bound was moved.

## What it gives

Arrival error against the independent scheme at 7.5 m cells (negative is early;
`reports/runout/independent_1d_v0.4.0.json` and `independent_1d_v0.5.0.json`):

| Bed | 60 m: v0.4.0 | 60 m: v0.5.0 | 30 m: v0.4.0 | 30 m: v0.5.0 |
|---|---|---|---|---|
| 12 m every 600 m | -32% | -21% | -21% | -12% |
| 4 m every 240 m | -24% | -21% | -15% | -9% |
| 6 m every 600 m | -27% | -18% | -16% | -10% |
| 40 m every 300 m | -16% | -13% | -14% | -11% |
| 30 m every 600 m | -40% | -25% | -24% | -13% |
| 60 m every 600 m | -54% | -43% | -26% | -15% |
| 100 m every 900 m | -60% | -47% | -36% | -22% |

It misses 38 verification cases; v0.4.0 missed 41. Eleven are newly met: four arrivals over drops, six gains of
energy, and the growth of the run-up error under refinement. A step costs about 6% more than v0.4.0's on the 60 m
corridor grid (`reports/runout/step_cost_v0.5.0.json`).

## What got worse

Eight cases that v0.4.0 met are now missed:

| Case | v0.4.0 | v0.5.0 | Bound |
|---|---|---|---|
| Discharge over a sill at 20 and 10 m cells (two cases) | 0.89, 0.86 | 0.82, 0.81 | within 15% |
| Run-up tip on a 10% slope, 60 m cells against 15 m | 85 and 83 m | 73 and 81 m | within 10% |
| Centre of mass run up a 10% diagonal channel, over its velocity head | met | 0.86 | within 10% |
| Speed on top of a 20 m step taken in two 15 m cells | 1.04 | 1.051 | 1.05 |
| Mass speed in subcritical flow, falling error under refinement (two cases) | 1.6% at 60 m, 0.8% at 30 m | 0.04%, 0.13% | falls each time |
| Oblique channel, falling error under refinement | met | errors below 0.003% | falls each time |

The last two rows miss only because the error is already near zero. The first three are real losses. Also worse,
among cases already missed: a channel 240 m wide at 5.7 degrees runs at 0.835 of its speed (0.867), and a side
branch delays a valley by 7 to 40% (6 to 36%). Fast flow on even slopes now moves its mass about 1% slow at 60 m
cells, where it was 0.1% fast.

## Alternatives considered

- **Two stages a step (Heun), with slopes for depth and velocity.** Built and tested first. Arrivals were about
  the same as with the scheme adopted. It costs twice as much, and it missed 52 cases: a deposit crept for ever,
  because the mean of two states leaves speed where friction or a wall had stopped the flow; steady speeds from
  rest and stopping distances were off; the speed clip was reached on rough ground. A rule for cells that both
  stages stop repaired 2 of the 27 new misses.
- **Velocity slopes.** They added little to arrivals and are part of the two-stage form only.
- **The gradient on v0.4.0's column everywhere.** Misses 41. A slug on level frictionless ground loses 2% of its
  momentum in 40 s.
- **The gradient on the new depth everywhere.** Misses 40. It conserves momentum, but energy on rough ground rises
  by up to 3.7%, and a gain of energy can feed itself.

## Consequences

- **The early arrivals are smaller, not gone.** At 60 m cells no bed is within 10% of the independent scheme. At
  30 m two of seven are. No ensemble should be frozen until the owner accepts what is left, or it is fixed.
- The solver runs clean on the 60 m corridor bed in six runs of 300 to 1,200 s: mass closed to 3e-16, no repair,
  clipped velocity or step at the floor of `dt` (`reports/runout/corridor_stability_v0.5.0.json`). No arrival or
  reach was read.
- The independent scheme is one-dimensional and was written by the same AI agent. It is a check on the numerics,
  not validation.
- The version changes so that no result of v0.4.0 can be mixed with these. No ensemble was ever run with v0.4.0.
- No person has reviewed this scheme, and unlike v0.4.0 it has had no separate review by another agent.
