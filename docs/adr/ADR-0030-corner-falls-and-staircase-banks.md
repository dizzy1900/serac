# ADR-0030: Falls at corners, and banks that run across the grid

- Status: proposed. Diagnosis and design, written before the code
- Date: 2026-12-30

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
