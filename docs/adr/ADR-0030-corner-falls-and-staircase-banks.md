# ADR-0030: Falls at corners, and banks that run across the grid

- Status: **accepted** as solver v0.7.0, with the losses listed under "What it does not give". On 31 December 2026 the owner told an AI agent to accept it if it is of high quality and serves the project. The agent judged so from the record; no person has reviewed the solver
- Date: 2026-12-30

The sections up to "How it is judged" were committed before the code (`a8775a0`) and are unchanged. What was built, and what came out, follows them.

## Context

Solver v0.6.0 is refused by the hindcast benchmark (gap 108). Two of the causes are faults of the scheme:

- **G8**: energy may rise by 2% of what is available over a 150 m cliff. In a channel one cell wide that runs
  diagonally it rises by 9% at 60 m cells, and by 64% where the channel turns between a face and a corner. It
  grows as cells shrink.
- **G5**: a channel oblique to the grid, two or more cells wide, must run at 0.90 of the analytic speed. It runs at
  0.63 to 1.01.

This is one time-boxed attempt at both. If two distinct designs fail, v0.6.0 stays as it is and this ADR says why.

## Diagnosis

**G8.** At a corner between two higher cells, a notch, the whole fall is taken for slope (`_corner_slope`), so that
a one-cell channel can run downhill. The surface gradient uses that same number. A cliff in a notch is then never a
bare step: water at its edge pulls on the pool below through the whole drop for as long as it stays there, and the
upper cell is pulled by the whole drop too. The force is `g h D / dx`, and the time the water takes to leave the cell
does not shrink as fast as `dx`, so the error grows with refinement. At faces the same fault was mended in v0.4.0 (`_bare_step`).

Tested before this was written: with only the even part of the fall in the gradient at corners, the rise becomes
-0.4% in both one-cell shapes at 60, 30, 15 and 4 m cells. That form cannot ship. It sees an even slope only where the
channel runs straight along a diagonal, and it leaves 4 to 5% in the channel two cells wide. There, a neighbour level with the upper cell
counts as a wall of the notch, because the comparison is `>=`.

**G5.** The speed is exact at 45 and 26.565 degrees (one row up in one and in two columns) and wrong at every other angle tried from 3 to 37 degrees.
In uniform flow each bank cell of a long tread has water aimed at the closed face beside it: a surplus of `v h`. The cell behind
each riser lacks `u h`. Over one period of the staircase the two are equal, but only a corner link with weight 1/2 carries anything
round the riser. That balances every cell when the tread is one or two cells long, and no other. On longer treads the
surplus piles up against the riser, and the pile is the drag. It is an error in what faces carry, not in friction or in pressure.

## Design

1. **A notch is even only as far as the channel goes on evenly.** The part of its fall that counts as slope in the gradient is no steeper than
   the ground by which water reaches the upper cell, nor than the ground by which it leaves the lower one. The rest
   is a bare step, and is treated as it is at a face: it pulls on nothing, and what falls brings the speed of half the drop.
   The depths that cross the corner do not change, so no channel is shut.
2. **Faces along a staircase bank carry what the smooth bank would let through.** Between two risers a tread of `n`
   cells has `n - 1` faces. In place of 1 their width becomes `1/2 + i/n` at the `i`th, counted from the closed end. The corner link that
   goes on from it has weight `n1 / (n1 + n2)` in place of 1/2, for treads `n1` before and `n2` after. The mean over a staircase
   is 1, so the channel keeps its volume and its discharge. Uniform flow is then in balance in every cell. It scales the advective flux only,
   which is zero at rest, so lakes stay lakes.

Neither has a fitted constant. Both must hold in the plain step and in the compiled one, with equal values.

## What this does to early arrivals over drops

Flow over level ground broken by drops arrives 9 to 43% early at 60 m cells and 6 to 19% at 30 m (gap 84 a). It is the
largest known arrival error.

- **Neither part touches it.** Those beds run along the grid, through faces, and have no corner links and no staircase. Their
  results should be equal to v0.6.0's bit for bit, and that is a test of this change.
- **Part 1 should make drops in diagonal channels later**, because it takes away a push that should not be there.
- **Part 2 makes oblique channels faster, so arrivals there come earlier.** They are 5 to 17% late now (gap 107 b). On a
  bed with both drops and oblique reaches the two errors partly cancel today. Mending only the late one moves the net error towards
  early. For a warning, early is the safer side; for scoring, it is a larger error of known sign.

## How it is judged

The benchmark's own numbers for G5 and G8, every existing solver case, and the seven beds with drops. No bound is moved. No benchmark
event is run, and no Langtang arrival or reach is read. A case that v0.6.0 meets and the new version misses is listed here.

## What was built

The first design worked, so there was no second one. Its shipped form differs from the text above in three ways.

- **The even part is used for the depths that cross a corner as well**, and not only in the gradient. With it in the gradient alone the
  channel two cells wide still gained 4 to 5%. "No steeper than" became: no more than twice the gentler of the two grounds, where a diagonal
  neighbour counts with half its rise. The first form of this slowed a steep chain that turns between faces and corners from 0.80 to
  0.50 of its speed. The shipped one leaves every chain as it was.
- **The widths come from the water and not from a map of cells.** Each cell has shares: how far it is shut towards each side, and how far the
  way along that side is open. Treads are counted with those shares, however long they are. A film on a bank therefore cannot switch the rule on or off,
  and noise in the depths moves the widths by no more than its own size. The solver as a whole is as sensitive to rounding as v0.6.0 (gap 84). Where a bank is partly under water the rule applies in part.
- **The water that falls through a corner brings the speed of half the drop**, as at a face. Without this, drops in diagonal channels came out up to
  23% late.

Neither part has a constant fitted to a result. The factor two and the half are choices of form.
The plain and the compiled step give equal values in every test.

## What it gives

Measured on made-up beds. No benchmark event was run and no Langtang arrival or reach was read.

| | v0.6.0 | v0.7.0 | Bound |
|---|---|---|---|
| G8: greatest rise of energy at the cliff, water 1 m deep or more, 60 / 30 / 15 m cells | 64 / 111 / 203% | below 0 in all seven shapes measured so far; the new eighth one is item 3 below | 2% |
| G5: slowest of 36 oblique channels between 150 m banks | 0.63, 16 under 0.90 | 0.93, none under 0.90 | 0.90 |
| Arrival in the oblique channels that v0.6.0 missed, 60 m cells | 5 to 12% late | within 1% | |
| Drops in a diagonal channel joined at corners, 60 / 30 / 15 m cells, against 7.5 m cells along the grid | 25 to 54 / 17 to 37 / 9 to 27% early | 18 to 37 / 11 to 23 / 3 to 13% early | |
| The seven beds with drops along the grid | 9 to 43% early | **the same**: all 14 arrivals at 60 and 30 m equal to the last digit | |

The drops in diagonal channels, and the valleys and banks below, are in `reports/runout/oblique_channels_v0.7.0.json` and
`oblique_channels_v0.6.0.json`, from `scripts/runout_oblique_channels.py`. The rest is in `solver_gates_v0.7.0.json` and
`arrival_effects_v0.7.0.json`.

So the largest known arrival error, early arrival over drops, is **not mended**. It is smaller in diagonal one-cell channels and untouched along the grid.

## What it does not give

1. **In a smooth valley that crosses the grid, G5's fault is still there.** The rule for banks needs banks that are walls to the water. G5 is measured
   between banks of 150 m. In V-shaped valleys arrivals are what they were: up to 89% late at 60 m cells where the sides rise by 0.3, and the flow takes
   1.5 to 3.7 times as long at 30 m cells where they rise by 1.0. At some angles nothing arrives within 900 s. Troughs with a flat floor gain up to 7 points at 60 m. Between straight banks no higher than
   the water, 8 m, the speed is 0.63 to 0.80 of the analytic one (v0.6.0: 0.60 to 0.77). These references are this solver along the grid at 10 m cells.
   **Keeping the number of G5 does not show that a real valley is right.**
2. **A case that v0.6.0 met is missed**: `test_the_error_does_not_grow_under_refinement[front at 45 degrees]`. The errors at 60, 30 and 15 m are 0.2, 1.6
   and 1.1%, and may grow by one point per halving. They were 1.2, 1.6 and 1.3%. The finer ones are no larger; the coarse one became small.
3. **Energy can still rise by more than 2% in one place that G8 did not look at.** 5 m of water at 30 m/s goes over the 150 m cliff in a one-cell channel
   that steps up a row every six columns: 2.7% at 15 m cells and 3.3% at 4 m, and 3.2 and 4.6% with other
   depths in the benchmark's own measurement. At 60 and 30 m cells it does not rise. In the first pair of cases v0.6.0 gives 4.0 and 4.6%. The cause is another one: `cos(theta)` takes the bank on one side and the cliff on the other for one steep slope,
   and with `cos(theta)` = 1 the energy does not rise. A search over staircases found it. It is now a test, which misses, and a shape of the G8 measurement, so
   **G8 stays `not_met`**. Leaving it out would have made G8 `met` on the shapes it had before.
4. In the same flow two cells wide the rise went up, from 1.0 to 1.7% at 15 m cells. That is inside the bound.
5. **A step takes about 1.3 to 1.4 times as long** (1.36 and 1.64 ms before, 1.79 and 2.34 ms now, two rounds on one made-up valley on a busy machine).
   In 310 runs of the first cost measurement that finished with both versions, v0.7.0 used 1.24 times the processor time in the median and 1.38 times in the sum, on a busy machine.
   **The cost of the benchmark is within its budget: 74 core-hours (36 to 149) against 120**, and 115 (56 to 218) with the expected top-ups. The high ends are over it, and so is the total
   with every top-up of the new analyses, 195. That is the second timing, in which a run counts only if the machine was quiet before and after it. The first, on a busy machine, gave 145 and 224.
   v0.6.0 has 65 (32 to 128) and 100, on a busy machine too. D20 to D22 of `reports/runout_benchmark/AMENDMENTS.md` have this in full. The equality of the plain and the compiled step was not checked again on the corridor bed.
6. The 5.7 degree channel, 240 m wide between 4 m banks, went from 0.739 to 0.737 of its speed.

7. **Pools in a channel that runs diagonally, two or three cells wide, are crossed too early, and earlier than with v0.6.0.** An independent review found this
   on 30 December 2026. On 20 made-up beds that fall 4% and carry waves 2 to 4 m high and 250 to 560 m long, 8 m of water released at rest arrives 2.1 km down
   a channel two cells wide 18% early at 60 m cells in the mean, where v0.6.0 is 14% early, against the same bed along the grid at 7.5 m cells. The worst bed went from 25 to
   36%, and all 20 are earlier than before. At 30 m the mean goes from 3 to 6%; at 15 m, on 6 beds, the two agree. The cause is the speed that
   water now brings through a corner. With that gain switched off, the six beds tried are back within 5 s of v0.6.0.

Water that climbs a step through corners changed as well. Of 5 m at 30 m/s, which meets a 40 m step in a one-cell channel at 45 degrees, 0.10 gets past where
v0.6.0 let 0.44 past. Along the grid the same step lets 0.06 past. Steps of 10 and 20 m changed by less than 0.02 (`verification_v0.7.0.json`).

Seven cases that v0.6.0 missed are met: five oblique channels, the front along a 3-2 staircase and the diagonal cliff. With the new miss and the
new test, the solver misses 36 cases where v0.6.0 missed 41.

**G5 stays `not_met` as well.** Its number holds, but two expected failures are behind it: the front at 45 degrees (item 2) and the convergence of an oblique
channel, where errors below 0.007% do not fall at every refinement. Reading C5 of the benchmark counts an expected failure against its condition.
The first is new; the second was there with v0.6.0.

## Decision

**Accepted on 31 December 2026** in place of v0.6.0, with item 7 and the other losses. On 31 December 2026 the owner told an AI agent to accept it if it is of high quality and serves the project. The agent judged so from the record; no person has reviewed the solver.
Why: false energy at a cliff falls from up to 64% to 0.2% at 60 m cells, the slowest channel between high banks goes from 0.63 to 0.93 of its speed, five fewer cases are missed, a second agent's 260 random cases broke nothing, and the cost is within the budget. The pools get worse and
the valleys of item 1 stay as wrong as they were. Accepting it opens neither the benchmark nor the ensemble, and does not make an arrival time from it fit for a warning.

What stood here before: accept v0.7.0, or keep v0.6.0. The recommendation was to time the benchmark again on a quiet machine first. That is done, and the cost is within the
budget (item 5). So it is now to accept v0.7.0 if the owner can live with item 7. It is better or equal nearly everywhere measured, apart from
points 2, 4, 5, 6 and 7. It does not open the benchmark: G8 and G5 stay `not_met` as
said above, and G3 and G12 stop every event for reasons that are not the solver's.

A next attempt at item 1 would have to treat a sloping bank that the water covers in part. That is a different scheme and not a correction of this one.

## Added on 31 December 2026, after the decision

Four things that were open when v0.7.0 was accepted have been measured (`reports/runout/SOLVER_CHECKS.md`). Nothing above is changed by this section, and neither is the solver. An AI agent did it and a second one checked it; no person has.

- **Item 5: the plain and the compiled step are equal on the corridor bed**, in every depth and velocity after each of 810 steps with made-up water, 600 at 60 m cells and 210 at 30 m. Both new parts were at work there. Long runs were not compared.
- **G5 at 30 m cells:** v0.7.0 runs at 0.97 or more of the analytic speed in ten channels 120 and 240 m wide between high banks. v0.6.0 runs at 0.76 to 1.00.
- **Item 7 has a test now.** Its 20 beds are not stored, and on four new ones with the friction of the other channel tests the error did not show. At friction 0.03 and 800 m/s² it does: 45 % early at 60 m cells on one bed (35 to 49 % by the place of the grid), where v0.6.0 is 38 % early and the same floor along the grid 2 %.
  So it can be larger than the mean of 18 % and the worst of 36 % given above. Two beds are known misses, and a test fails if they get worse (gap 212).
- **The early arrivals over drops are smaller than this page says.** "9 to 43 %" and "6 to 19 %" were measured against a reference that arrives late, because water stuck at the end of its grid. With a wall there they are 9 to 36 % at 60 m cells and 4 to 9 % at 30 m, on the same beds and the same single place
  of the grid. Over four places they are 7 to 46 % and 4 to 22 %, and those are the figures to use (gap 211). They are the same for v0.6.0 and v0.7.0, so the choice between the two does not hang on it.
- **Later the same day** the two misses of item 7 were given to launch condition L2 and to the benchmark's condition G5, and the records behind the drops were made again with a wall in the reference (`reports/runout/DROP_REFERENCE.md`).
