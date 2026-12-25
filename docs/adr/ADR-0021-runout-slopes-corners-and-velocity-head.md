# ADR-0021 — Runout solver v0.4.0: slopes are not steps, corners pass water, moving water climbs

- Status: accepted; needs an independent review of the corner links before an ensemble is frozen
- Date: 2026-12-24
- Extends ADR-0018. Numbered past 0019 and 0020, which other open branches use.

## Context

v0.3.0 made a dry bank a wall by using the interface depth `h*` everywhere. On a coarse grid that
rule is too strong in three places (`RELEASE_STATUS.md` gaps 75 and 76):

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
cell's water, one-sided beside a wall. `cos(theta)` belongs to the ground alone. The drive never
exceeds `g`.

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

## Alternatives considered

- **`carve` as the default.** It needs 853 cuts at 60 m cells, up to 44 m deep (1,528, up to 32 m, at
  30 m): trenches the ground does not have. The carved channel is also longer: fronts along mixed carved chains run at 0.79 and 0.80 of the analytic
  speed, against 1.04 and 1.02 with links.
- **Filling through four neighbours.** It needs no solver change and turns valley reaches into flats
  on which a Coulomb rheology stops.
- **An eight-neighbour flux everywhere.** It would change every open-water and one-directional
  result, where the four-face scheme is already right.
- **Second order.** It would address the oblique channels' form drag. It is a new scheme with its own
  positivity and well-balancing proofs, and it is not needed to remove the three defects above.
- **Compiling the kernel now.** Left for a later step. `numba` is not a dependency.

## Consequences

- Thirteen acceptance cases and two older criteria are unmet. They are strict expected failures with
  their measured size, listed in gap 76. **No ensemble should be frozen on v0.4.0 until the owner
  accepts them or they are fixed.**
- One quantity is worse than in v0.3.0: total energy rises by up to 25% (was 16%) of what the water
  can release at a one-cell 150 m cliff. The faster wave speeds that improve the sill discharge cause
  it.
- On the 60 m corridor bed it is stable: seven runs of 300 to 1,200 s, `mu` 0.002 to 0.3, on the
  filled, the carved and the raw bed, with mass closed to 3e-16 and no repair, clipped velocity or
  step at the floor of `dt`. Only stability and cost were read.
- A step costs 2.0 to 2.4 times what it did in v0.3.0 on the 60 m corridor grid (measured on a busy
  machine).
- `validate-runout` stays red: there is still no ensemble for the current solver. CI's
  `--allow-unmet` list is unchanged.
- The files under `reports/runout/` that belong to v0.2.0 are left byte for byte as they were. Their
  notice says "not by the current solver (v0.3.0)", which was true when it was written.
  `validate-runout` compares `langtang_sanity.md` with a fresh render, which would name v0.4.0. It now
  accepts the notice naming any solver version this repository has had; every other byte must match.
- A bed's fingerprint covers the connectivity and the carved bed when `carve` is used.
