# ADR-0058 — A mesh that follows the valley

- Status: **Proposed.** Nothing of it is decided. It accepts no solver and answers no question of `docs/OWNER_DECISIONS.md`. Both are the owner's.
- Date: 2027-01-02. It follows ADR-0037 (a model on one line, not taken up) and ADR-0050 (what stands as the answer in a valley with sides, proposed).
- Written by an AI agent from a plan, programs and runs of its own. A second agent tried to refute them; what it found is in section 10 of the result page. No person has reviewed any of it.

> `solver.py`, `solver_kernel.py`, `params.py`, every default, version number, bound, stored record and registered plan are as they were. Solver v0.7.0 is the default.

## Context

Solver v0.7.0 computes on square cells. In valleys with sides it is late against its own equations at every cell size tried (gaps 306, 208, 269). A program whose cells follow the valley does better, but it could only do straight valleys. The question was whether such a mesh survives a real valley's shapes, and at what cost. The plan is `reports/runout/VALLEY_MESH_PLAN.md`, pushed before any program. The results are `reports/runout/VALLEY_MESH.md` and its record. All ground was made up and smooth.

## What was found

1. **Bends are not the obstacle.** Where lines across the valley would cross, the cells of the inner side end at the line that halves the bend. Water at rest and mass stay exact, with bends down to half a valley width. A join, a widening, a rise, a drop, a pool and a climb over the bank work as well. A valley that loops back on itself is refused.
2. **The finest mesh is right about these equations.** A program on square cells, with no mesh along the valley, agrees within 1 % on all nine new shapes, and within 0.5 % with the earlier second program on four straight valleys once carried on to small cells.
3. **It is nearer than v0.7.0.** Cells of 30 x 10 m have a median error of 0.3 % and at most 5 %. v0.7.0 has a median of 10 % at 30 m, and at 31 degrees still 8 % at 7.5 m.
4. **It misses two of the plan's limits.** The working mesh takes 4.5 times the wet cells times steps of v0.7.0 at 30 m, where 1 was allowed. Steady flow in a steep V is 2.5 % too little on it, where 1 % was allowed. Cells of 60 x 20 m are cheaper than v0.7.0 on short valleys and nearer, and miss by 15 % in a narrow gorge that was held back.
5. **The line decides.** If it wanders by 10 m to either side, cells of 60 x 20 m are 7 to 22 % late, about as v0.7.0 is. No way is known to draw such a line from heights every 30 m.
6. **100 km are affordable.** Six simulated hours over a made-up valley of 100 km took 2 to 6 processor minutes on cells of 60 x 20 m and 4 to 29 on 60 x 10 m. On 30 x 10 m one case took 25; v0.7.0 at 30 m took 19 for the same case. That is without entrainment and on a busy machine. In wet cells times steps the mesh is dearer over 100 km, by 2.7 times at 60 x 20 m and 21 times at 30 x 10 m; v0.7.0 loses its lead in seconds to the way it keeps its books.

## Options

- **A. Drop it.** v0.7.0 stays with its error and with no judge in winding valleys.
- **B. Keep it as a judge.** The fine mesh gives the right answer of the equations on made-up winding valleys, for v0.7.0 and for any candidate that follows it. No forecast uses it.
- **C. Go on towards a solver.** First a trial of drawing the line and of heights on the mesh, on made-up valleys sampled every 30 m; then a rule for the width of cells; then what the prototype lacks.

## Recommendation

**B now.** The plan allowed "go on" only if all five limits held, and two do not. The rule for "judge" asked for the first limit too, which the working mesh misses in one check. That check is met on the cells of 5 m and less that a judge uses, so B rests on a reading of the rule and not on its letter. **If the owner wants a better solver in valleys, C is worth one more step, and only one:** can a line be drawn well enough from heights every 30 m? If it cannot, the mesh has no use on real ground, whatever it does here.

## What this does not decide

Whether a solver is replaced; whether C is started; which cell size a forecast uses; any question of `docs/OWNER_DECISIONS.md`. It closes no gap.

## Consequences if B is taken

- `valley_mesh.py` and its cases stay, used by nothing but tests and studies.
- A candidate for the next solver can be judged in bends, joins and pools, and not only in straight valleys.
- Nothing may be said from it about a real valley.
