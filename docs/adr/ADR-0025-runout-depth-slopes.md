# ADR-0025 — A slope for the depth in each cell, and gravity after the flux

- Status: accepted. ADR-0026 adds the missing pressure (v0.6.0); figures here are v0.5.0's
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
   beside dry cells and walls, and in or beside any cell whose water is not moving.
2. **The surface gradient is taken from the depth the fluxes have just left**, not from the one they started from.
   With slopes and a plain step, energy in the smooth bowl doubled. With this order it stays within 1%.
3. **That gradient acts on the same depth it was taken from**, so pressure cancels between cells. The exception is
   water that has just fallen in through a face over a bare step. It is not driven until the next step, in
   proportion to its share of the cell's water and to how much of the step was bare. Water falling through a
   corner link is not counted. Before item 4 was added, counting it lowered the energy peak on rough ground by 0.7 to
   3.5 points of the starting energy.
4. **The first step is shortened** to `sqrt(C dx / g)`. Water at rest has no speed to limit the step, but gravity gives
   it one within it. Thin water on rough ground therefore gained energy at once: up to 56% in v0.4.0 and 106% in
   v0.5.0 before this, with 0.1 m of water on 300 m of random relief. Now energy never peaks above the start on
   twelve beds with 20 to 600 m of relief and 0.03 to 5 m of water. At 1,500 m of relief it does, by 0.5% (v0.4.0: 11%).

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
| 40 m every 300 m | -16% | -14% | -14% | -12% |
| 30 m every 600 m | -40% | -26% | -24% | -14% |
| 60 m every 600 m | -54% | -42% | -26% | -15% |
| 100 m every 900 m | -60% | -47% | -36% | -22% |

Of the 477 solver cases that existed before, it misses 37; v0.4.0 missed 41. Twelve are newly met and eight newly
missed. The twelve are worth less than the count suggests:

- **Four arrivals over drops.** Their references are v0.4.0's own fine-grid answers and were not moved. v0.5.0's
  own are later, and the independent ones later still. Against the independent scheme two of the four miss the
  10% bound: 40 m every 300 m at 60 m cells (14%) and 12 m every 600 m at 30 m cells (12%).
- **The growth of the run-up error under refinement.** The errors did not shrink. They went from 5.1, 5.9 and 7.1%
  at 60, 30 and 15 m to 6.7, 6.6 and 7.4%: the coarse grid became as wrong as the fine one.
- Six small gains of energy, and the growth of the error of the front at 45 degrees.

A step costs 7% more than v0.4.0's on the 60 m corridor grid, measured on a quiet machine before item 4
was added, which touches the first step only
(`reports/runout/step_cost_v0.5.0.json`).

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

The last two rows miss only because the error is already near zero. The others are real losses.

**Rounding can move depth by metres in single cells.** The slope of the depth is off beside a cell at exactly zero
speed, and rounding can decide which cells those are. Where a surge met still water in the corner of a closed box on
an oblique plane falling 30%, 1e-12 m of noise in the bed changed depth by up to 4.6 m in one cell for a time, and
1% of the volume. v0.4.0 has a smaller form of this (0.4 m, 0.6%). On slopes of 10 and 20% the two are within about
three times of each other, and onto dry ground neither shows it. A test records the miss, so the solver files hold
38 misses in all. Two repairs were tried by the reviewer and not adopted: one brought three new misses, the other one.

The run-up tip at 90 m cells fell further, from 83.5 to 65.5 m. As shipped, short climbs taken in 15 m cells gain
more energy: 20 m in two cells 1.6% (0.5%), 40 m in two 2.6% (2.2%) and 40 m in four 1.7% (1.3%).

Also worse, among cases already missed: a channel 240 m wide at 5.7 degrees runs at 0.835 of its speed (0.867), and a side
branch delays a valley by 7 to 40% (6 to 36%). Fast flow on even slopes now moves its mass about 1% slow at 60 m
cells, where it was 0.1% fast.

## Alternatives considered

The figures in this section were measured while choosing, before item 4, and have no committed record. The review repeated those of
the last two entries; those of the two-stage form can only be had by building it again.

- **Two stages a step (Heun), with slopes for depth and velocity.** Built and tested first. Arrivals were about
  the same as with the scheme adopted. It costs twice as much, and it missed 52 cases: a deposit crept for ever,
  because the mean of two states leaves speed where friction or a wall had stopped the flow; steady speeds from
  rest and stopping distances were off; the speed clip was reached on rough ground. A rule for cells that both
  stages stop repaired 2 of the 27 new misses.
- **Velocity slopes.** They added little to arrivals and are part of the two-stage form only.
- **Rule 3 as a switch**, on as soon as anything fell in. This was the first form of v0.5.0. Its review found that
  1e-9 m of water on a cliff, or 1e-12 m of rounding in a sloping bed, changed the depth of a bore by 1 to 3 m,
  and that the error did not shrink with the cell size. Two tests now guard this.
- **The gradient on v0.4.0's column everywhere.** Misses 41. A slug on level frictionless ground loses 2% of its
  momentum in 40 s.
- **The gradient on the new depth everywhere.** Misses 40. It conserves momentum, but energy on rough ground rises
  by up to 3.7%, and a gain of energy can feed itself.

## Consequences

- **The early arrivals are smaller, not gone.** At 60 m cells no bed is within 10% of the independent scheme. At
  30 m two of seven are. No ensemble should be frozen with arrivals this early.
- **The owner accepted v0.5.0 on 25 December 2026** as the replacement for v0.4.0, with the losses above, as a base for
  more work and not for forecasts. No criterion was added to the list of accepted red ones.
- **A finer grid alone is a dear way out** (measured 26 December 2026, `reports/runout/grid_convergence_v0.5.0.json`
  and `grid_cost_v0.5.0.json`; reference now at 3.75 m cells, each bed also with the grid moved along it down to 10 m):

  | Cell | Error in arrival, all beds and places | Beds within 10% at every place | Cost over 30 m |
  |---|---|---|---|
  | 60 m | -12 to -54% | 0 of 7 | 0.15 (measured) |
  | 30 m | -9 to -33% | 2 of 7 | 1 |
  | 20 m | -6 to -28% | 3 of 7 | 3.4 |
  | 15 m | -4 to -18% | 6 of 7 | 8 |
  | 10 m | -2 to -19% | 6 of 7 | 27 |
  | 7.5 m (not moved) | -2 to -15% | 6 of 7 | 64 |
  | 5 m (not moved) | 0 to -13% | 6 of 7 | 216 |

  Costs below 30 m are worked out from `1 / dx**3`. The seventh bed, drops of 100 m, is still 13% early at 5 m. That
  is not the `cos(theta)` the independent scheme lacks: without it the bed is 14% early. The cause is not known. The
  independent scheme at 30 m cells is 2 to 4% off, about what this solver reaches at 5 m. And the elevation model has
  30 m cells, so a finer grid there would mend the numbers and add nothing to the valley.
- The solver runs clean on the 60 m corridor bed in six runs of 300 to 1,200 s: mass closed to 3e-16, no repair,
  clipped velocity or step at the floor of `dt` (`reports/runout/corridor_stability_v0.5.0.json`). No arrival or
  reach was read.
- The independent scheme is one-dimensional and was written by the same AI agent. It is a check on the numerics,
  not validation.
- The version changes so that no result of v0.4.0 can be mixed with these. No ensemble was ever run with v0.4.0.
- **Two AI agents reviewed the first form of v0.5.0 on 25 December 2026.** One found the switch above. The other
  withheld approval over claims in these documents that were wrong or too generous. Both sets of findings are
  answered here. A third AI agent then reviewed the answers and accepted them with limits: it corrected two claims
  about energy, found the zero-speed switch, and proposed item 4. Item 4 has been tested but not reviewed since. No
  person has reviewed any of it.
- Run-up is lower on coarse cells because gravity now acts on water in the step it arrives: with v0.4.0's column it
  is as before. Sill discharge is lower because of the depth slope next to the lip. The review found neither to be
  a coding error, and new and old run-up agree at 7.5 m cells.

## Note, 31 December 2026: the reference was late

The independent scheme had no wall at the end of its grid, and arrived late on six of the seven beds (gap 211 of `RELEASE_STATUS.md`). The text above is left as it was written. Against the same scheme with a wall, v0.5.0 is:

- at one place of the grid, against 7.5 m cells: 14 to 42% early at 60 m cells and 7 to 13% at 30 m, where this page has 14 to 47% and 9 to 22%;
- over four places, against 3.75 m cells: 12 to 49% early at 60 m and 8 to 26% at 30 m, where the table has 12 to 54% and 9 to 33%. At 15 m all seven beds are within 10% at every place, not six.
- The seventh bed, drops of 100 m, is 3% early at 5 m cells and not 13%. The cause that was "not known" was in the reference.

Old and new side by side: `reports/runout/DROP_REFERENCE.md`.
