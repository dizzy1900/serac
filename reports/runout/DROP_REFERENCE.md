# The reference for flow over drops, with a wall and without

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, the solver of this repository. Test beds, not a valley and not an event. AI agents made and checked it; no person has reviewed it.
> The ensemble of this folder came from solver v0.2.0, which is superseded. Nothing here corrects it.

serac's arrivals over level floors broken by drops are compared with an independent one-dimensional scheme (`scripts/runout_independent_1d.py`).
Until 31 December 2026 that scheme had no wall at the end of its grid. On six of the seven beds some water ran back to the upper end, stuck in the
first cell and was missing downstream. So the reference arrived late, and serac looked earlier than it is (gap 211 of `RELEASE_STATUS.md`, `SOLVER_CHECKS.md` section 7).
The scheme now has a wall at both ends. `tests/unit/models/test_runout_independent_1d.py` checks that the water stays whole and that none sticks at an end.

## What changes

How early the flow arrives, in %, smallest to largest over the seven beds. In bold: against the reference with a wall.

- **One place**: the grid as first laid, against the scheme at 7.5 m cells (`independent_1d_*`).
- **Four places**: the grid moved by quarters of a cell, against the scheme at 3.75 m cells (`grid_convergence_*`).

| Rule and cell of the solver | v0.5.0, old | v0.5.0 | v0.6.0, old | v0.6.0 | v0.7.0 |
|---|---|---|---|---|---|
| one place, 60 m | 14 to 47 | **14 to 42** | 9 to 43 | **9 to 36** | **9 to 36** |
| one place, 30 m | 9 to 22 | **7 to 13** | 6 to 19 | **4 to 9** | **4 to 9** |
| one place, 15 m | 4 to 18 | **4 to 7** | 2 to 15 | **2 to 4** | **2 to 4** |
| four places, 60 m | 12 to 54 | **12 to 49** | 7 to 51 | **7 to 46** | **7 to 46** |
| four places, 30 m | 9 to 33 | **8 to 26** | 6 to 30 | **4 to 22** | **4 to 22** |
| four places, 15 m | 4 to 18 | **4 to 8** | 2 to 15 | **2 to 5** | **2 to 5** |
| beds of seven within 10 % at every place, 60 m | 0 | **0** | 1 | **1** | **1** |
| the same, 30 m | 2 | **2** | 4 | **4** | **4** |
| the same, 15 m | 6 | **7** | 6 | **7** | **7** |

v0.6.0 and v0.7.0 give the same arrivals on these beds, so their columns are equal. **Quote four places**: at 30 m the one place is a good one for the highest drops.

Bed by bed, the worst of the four places. The solver's arrivals are the same in "old" and "now"; only the reference moved.

| Drops | Reference, old (s) | Reference, now (s) | 60 m, old (%) | 60 m, now (%) | 30 m, old (%) | 30 m, now (%) |
|---|---|---|---|---|---|---|
| 12 m every 600 m | 1144.3 | 1126.2 | 22.2 | 21.2 | 9.7 | 8.3 |
| 4 m every 240 m | 686.0 | 684.2 | 19.1 | 18.9 | 6.7 | 6.5 |
| 6 m every 600 m | 1043.7 | 1018.7 | 15.5 | 13.5 | 6.9 | 4.6 |
| 40 m every 300 m | 128.4 | 128.4 | 9.6 | 9.6 | 9.3 | 9.3 |
| 30 m every 600 m | 519.4 | 514.7 | 32.3 | 31.8 | 13.6 | 12.8 |
| 60 m every 600 m | 592.5 | 583.9 | 44.7 | 44.1 | 21.8 | 20.8 |
| 100 m every 900 m | 1136.0 | 1011.5 | 51.2 | 46.1 | 30.1 | 21.9 |

The largest change is on drops of 100 m. The old record had them 12 % early even at 5 m cells; with a wall it is 1 %.
The scheme's own error at 60 m cells, against itself at 7.5 m, is now 6 to 26 % early on six beds and 6 % late on the seventh. Before, the largest was 28 %.

## The records

| File | Solver | Reference |
|---|---|---|
| `independent_1d_v0.4.0.json`, `_v0.5.0`, `_v0.6.0`; `grid_convergence_v0.5.0.json`, `_v0.6.0` | as named | **no wall, late**. Kept as they were written; do not quote their errors |
| `independent_1d_walled_v0.5.0.json`, `_walled_v0.6.0`; `grid_convergence_walled_v0.5.0.json`, `_walled_v0.6.0` | as named, run from a checkout of that version | with a wall |
| `independent_1d_v0.7.0.json`, `grid_convergence_v0.7.0.json` | v0.7.0 | with a wall |
| `drop_places_v0.7.0.json`, `arrival_effects_v0.7.0.json` | v0.7.0 | had a wall from the start |

v0.4.0 was not run again. Its stored arrivals, set against the walled scheme at 7.5 m cells, are 16 to 55 % early at 60 m and 14 to 27 % at 30 m at the one place, not 16 to 60 % and 14 to 36 %. `solver.py` still quotes the old figures in a comment, because stored records name the hash of that file.
