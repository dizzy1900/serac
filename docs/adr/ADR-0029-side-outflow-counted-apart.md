# ADR-0029 — Water that leaves sideways is counted apart

- Status: accepted
- Date: 2026-12-26

## Context

The river beds of pull request 14 open the edge of the corridor. At some edge cells water has a way down that never comes
back, so they become **side outlets**. Elsewhere the way down does come back, so that ground is **added** to the domain.

The solver had one outflow mask and one total. Volume lost in side valleys could not be told from volume that passed the
downstream end. Added ground carries the chainage of the nearest river point, so a flow on it would count as an arrival on the
river. That is why no model run may use such a bed (amendment 6 of the plan on pull request 15).

## Decision

**The solver takes an optional `side_outlet_mask`.** A side outlet works exactly as a downstream outlet does: its cell is emptied
at the end of every step, so nothing flows back from it, and it is a way down for the rule that shuts corner links (see Consequences). Only the
counting differs.

- `RunResult.lateral_outflow_volume_m3` is what left sideways. `outflow_volume_m3` is only what left downstream.
  Both are terms of the volume balance, stored apart.
- **Null and zero mean different things.** Null: the bed has no side outlet. Zero: it has some, and nothing left by them.
- The totals are for a whole run, as the one total was. The history does not hold them. The balance also closes when a run is stopped early (tested at
  five times).
- A side mask is refused, not trimmed, if it shares a cell with the downstream outlets, has a cell outside the domain, is not
  boolean or has another shape. An empty mask is the same as none. The terrain also refuses a downstream outlet on added ground: what
  leaves there would count as having passed the downstream end.
- **The compiled step did not have to change.** It already records what each outlet cell let out. It gets both kinds of outlet as
  one mask, and one function adds the two totals up, for both steps. So they cannot drift apart here.

**The terrain carries both masks**: `CorridorTerrain.side_outlet_mask` and `extension_mask`, the added ground. The second has the name that
pull request 14 gives it. The check on pull request 15 looks for that name, so it kept refusing such beds until its own code was ready
(amendment 11 of its plan, 2026-12-27).

**Added ground never speaks for the river.** `CorridorTerrain.river_mask` is the domain without it. The corridor profile, the river-bed
profile, the reach, the wet cells, the largest depth and speed of a member, the cells a release may start from, the river
cell behind a dam, how far up a lake reaches and the counts per 10 km all use it. The rasters still show every cell. A lake
may still stand on added ground, and its volume counts. A lake that would stand over a side outlet is refused, because it would drain there and its
volume is not worked out.

**Records.** `run.json` has `lateral_outflow_volume_m3` in its results and in its balance, the ensemble summary has its spread, and a member's
assumptions say how many cells are open or added. On a bed with side outlets they no longer say that every cell drains to the downstream end. The history
rows of `run.json` cover the whole domain, added ground included, and the assumptions say so. The terrain fingerprint covers both masks only where a bed has them, so
today's fingerprints do not change (a test holds one to its old value). No published contract holds any of these, so none changes.

## Why the solver version stays 0.6.0

Without side outlets every value is the same bit for bit, so stored results keep their meaning. This was compared, not argued: the code of `main` (`0c8f38d`)
and this code each ran the same cases on one machine, and SHA-256 was taken over the bytes of every field and over every total, flag and history row
(in the valleys also over every velocity at every step).

| Cases | Runs | Differ |
|---|---|---|
| 120 random valleys (synthetic), plain step and compiled step | 240 | 0 |
| Corridor bed at 60 m and at 30 m, water 8 m deep put at both ends: 120 s compiled and 15 s plain | 4 | 0 |
| Terrain fingerprint of the corridor bed at 60 m and at 30 m | 2 | 0 |

That is 36,086 steps, and water left downstream in 158 of the 244 runs. The corridor runs are no ensemble members, and nothing was read from them but whether
the two agree.

With side outlets there is nothing older to agree with. The tests check instead that the water moves exactly as if both masks were one, on 24
random valleys, and that the two totals add up to the old one within 1e-12.

## Consequences

- The river beds hand their masks over since pull request 14: `build_terrain` sets both, and the runner takes a bed only if the terrain declares
  its openings. Known gap 104 lists what is left. Nobody has decided whether a release may start on a side outlet.
- **A side outlet level with the river can take the whole river.** A corner link opens only where the upper cell's level ground has no way
  down through a face, and an outlet is such a way. So an outlet level with a reach that goes on across a corner, and joined to it by faces, shuts
  that link. All the water then leaves sideways, where a river that goes on by a face would share it. A test holds an example: with the outlet 1 m
  above the river the link stays open. The rule is the one the downstream outlets always had. Whether it bites on a bed has to be counted
  (known gap 104 d).
- **`solver.py` and `solver_kernel.py` changed, so gates measured on an earlier commit are refused by the benchmark**, though the values are the
  same: it compares the files, not the version. Measure the solver gates after this is merged.
- An AI agent wrote this. No person has reviewed it.

## Alternatives considered

- **Taking side outflow from the difference between two runs.** It costs a second run and is wrong as soon as the two flows differ.
- **A number for each outlet.** Nobody needs it yet. The compiled step records it per cell, so it can be added.
- **Leaving added ground out of the domain.** Water that should come back would then be lost or walled in.
