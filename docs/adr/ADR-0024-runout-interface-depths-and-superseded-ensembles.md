# ADR-0024 — Interface depths in every runout flux, and what happens to a superseded ensemble

- Status: accepted
- Date: 2026-12-24

## Context

`serac-swe-voellmy` v0.2.0 passed its verification cases and was wrong in narrow channels. Two
causes, both beside high ground:

- The Rusanov flux used the interface depth `h*` (the water standing above the higher of the two
  beds) only in the viscous part of the mass equation. Every other term used the full cell depth, so
  a channel lost momentum into its dry banks.
- `cos(theta)` came from a central difference over all neighbours, so a cell beside a wall was given
  the wall's slope.

A straight channel between dry banks, on a 60 m grid, ran at 0.10 of the analytic Voellmy speed at
60 m wide and 0.83 at 600 m. No verification case had banks, so nothing caught it.

The frozen 230-member ensemble, the surrogate and the Langtang comparison were all built on v0.2.0.
A new ensemble cannot be run yet, and could not be interpreted if it were (`RELEASE_STATUS.md`
gap 83).

## Decision

**Scheme.** `h*` is used in every advective and viscous term of the flux. Gravity stays a centred
surface-gradient source. `cos(theta)` uses only neighbours that are wet, or no higher than the cell's
own water level. The solver version becomes 0.3.0.

An adversarial review of the first draft found that this was not enough. Before anything was run with
0.3.0, and still under that version, four more changes were made:

- The turbulent friction term is implicit. Explicit, it settled `dt g sin(theta)` below the terminal
  speed and stalled thin flow on steep ground.
- A face between two resting cells whose surface is no steeper than `mu` passes nothing. Otherwise a
  pile that friction holds drains through the flux's viscosity: a slab below yield slid 3.7 km in
  30 min.
- A neighbour that stands above a cell's water acts on `min(h_nb, h) / h` of the column, in the
  surface gradient and in `cos(theta)`. Otherwise 3 cm on a cliff throws the channel below it.
- The flux is HLL instead of Rusanov, on the same `h*`. In supercritical flow it adds no mass
  transport of its own. The first draft left this out to keep the change small. It became necessary
  when the friction fix showed that the outlet-discharge case had passed because a speed 2.6% low
  cancelled a mass flux 7% high.

It was chosen on cases with analytic or symmetry-derived answers. Langtang arrivals were not
consulted.

**Superseded results.** The v0.2.0 results stay, unedited, as evidence of what that solver did:

1. A frozen design records the solver version it was frozen for, and its hash is recomputed with
   that version.
2. Anything read back from an artifact names the version recorded there. If it is not the current
   one, it says SUPERSEDED. `validate-runout` requires the word in the model card, `SUMMARY.md`,
   `langtang_sanity.md` and `CASCADE_V0.md`. `ENSEMBLE_FROZEN.md` is exempt: it is a design record,
   says "do not edit", names its solver version, and states no result.
3. `SUPERSEDED_SOLVER_VERSIONS` states what was wrong with each version. For a version listed there,
   `validate-runout` reports an unmet criterion (exit 3). Any other mismatch is an error (exit 1).
   Neither passes. The surrogate's own version is judged in the same way.
4. The ensemble driver refuses to resume an index from another version, and the resolution study
   refuses to write beside one.
5. Each solver version writes its own verification record.

## Alternatives considered

- **The full Audusse scheme, pressure included.** It clips the driving force where the bed drops by
  more than the flow depth in one cell, which on a 60 m grid happens on any steep, shallow reach.
- **Admitting velocity head at a sill (`u^2 / 2g`).** It would raise run-up on adverse ground, which is
  too low (gap 84). Not tried: it touches the rule that makes a bank a wall.
- **Deleting or re-labelling the old ensemble.** The first loses evidence. The second would be false.
- **Not bumping the version, to keep the gate green.** The version exists to prevent exactly this.

## Consequences

- `validate-runout`, and therefore `validate-serac`, `promote` and CI's gate step, are red until a
  new ensemble exists or the owner decides otherwise.
- Reach and arrival times in the committed reports are not output of the current solver, and the
  claim that single-phase physics limits the reach is withdrawn.
- Three existing assertions were restated, each explained in its test. The terminal-velocity test
  required an error of 7 to 10% at the production CFL and now requires under 0.1%. V04 measures
  against the exact speed at the end of the run instead of its limit. V15 checks that the flow stops
  inside the step that contains the analytic stopping time.
- Three criteria are recorded as unmet rather than relaxed, and the sill diagnostic misses its
  tolerance by more than v0.2.0 did (gap 84).
- A step costs about 1.2 to 1.35 times what it did in v0.2.0 on a fully wet grid.
- Before any corridor re-run, the terrain has to be conditioned for flow through four faces.
