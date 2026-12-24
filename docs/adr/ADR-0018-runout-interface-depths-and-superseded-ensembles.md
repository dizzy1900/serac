# ADR-0018 — Interface depths in every runout flux, and what happens to a superseded ensemble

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
gap 75).

## Decision

**Scheme.** `h*` is used in every advective and viscous term of the flux. Gravity stays a centred
surface-gradient source. `cos(theta)` uses only neighbours that are wet, or no higher than the cell's
own water level. The solver version becomes 0.3.0.

It was chosen on cases with analytic or symmetry-derived answers. Langtang arrivals were not
consulted.

**Superseded results.** The v0.2.0 results stay, unedited, as evidence of what that solver did:

1. A frozen design records the solver version it was frozen for, and its hash is recomputed with
   that version.
2. Anything read back from an artifact names the version recorded there. If it is not the current
   one, it says SUPERSEDED.
3. `SUPERSEDED_SOLVER_VERSIONS` states what was wrong with each version. For a version listed there,
   `validate-runout` reports an unmet criterion (exit 3). Any other mismatch is an error (exit 1).
   Neither passes.
4. The ensemble driver refuses to resume an index from another version.
5. Each solver version writes its own verification record.

## Alternatives considered

- **The full Audusse scheme, pressure included.** It clips the driving force where the bed drops by
  more than the flow depth in one cell, which on a 60 m grid happens on any steep, shallow reach.
- **An HLL or HLLC flux on the same `h*`.** Likely the better scheme: it should reduce the excess mass
  speed v0.3.0 still has (gap 76). Left out to keep this change to the defect.
- **Deleting or re-labelling the old ensemble.** The first loses evidence. The second would be false.
- **Not bumping the version, to keep the gate green.** The version exists to prevent exactly this.

## Consequences

- `validate-runout`, and therefore `validate-serac`, `promote` and CI's gate step, are red until a
  new ensemble exists or the owner decides otherwise.
- Reach and arrival times in the committed reports are not output of the current solver, and the
  claim that single-phase physics limits the reach is withdrawn.
- One existing assertion changed. The terminal-velocity test required an error below 1% at CFL 0.05;
  v0.3.0 takes a 30% longer step at that CFL, because a spurious fast cell is gone, and gives 1.015%.
  The 1% bound is now asserted at the CFL that gives the step v0.2.0 took (0.796%).
- Two criteria are recorded as unmet rather than relaxed (gap 76).
- Before any corridor re-run, the terrain has to be conditioned for flow through four faces.
