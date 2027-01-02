# A second program for valleys with sides, and what the solver does against it

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

The plan is [`VALLEY_REFERENCE_PLAN.md`](VALLEY_REFERENCE_PLAN.md); it was committed and pushed before any program existed.
The tables are in [`VALLEY_REFERENCE_TABLES.md`](VALLEY_REFERENCE_TABLES.md), written by a script from the records
`valley_reference_v0.7.0.json` (the comparison) and `valley_reference_checks.json` (cases with known answers). The decision
record is ADR-0050, proposed.

**Read this first.**

- AI agents wrote the plan, the programs and this page. **No person has reviewed any of it, and no specialist has seen it.**
  A second agent that had no part in the work tried to refute it. It found a fault in how arrivals were read, which touched
  every figure; all runs were made again after the correction (section 9).
- Every bed is made up. Nothing was run on real ground, on the Langtang corridor or on an event of the benchmark, and no
  Langtang arrival or reach was read, computed or written.
- `solver.py`, `solver_kernel.py`, `params.py`, every default, contract, bound, stored record and registered plan are as
  they were. The second program is research code beside the solver, and nothing uses it.
- Nothing here was compared with a flow that was measured. "Late" on this page means late against the equations, not late
  against a real flow (section 7).
- By the letter of the plan's own rule the second program may be called a reference in **one** of sixteen cases
  (section 3). This page therefore says "the second program" where the plan said "the reference", and gives what was
  measured in place of the missing condition. Whether that is enough is a person's decision (ADR-0050).

## 1. The answer in short

**How wrong is the solver in a valley with sides?** Against the equations that it means to solve, it is **late** in every
valley tried at cells of 15 m and below, along the grid and across it, and late along the grid at every size. At cells of
60 and 30 m with the valley at 45 degrees to the grid it is **early** in the straight valleys. Arrival 4,500 m along the
valley, 3.3 km below the release, against the second program with the same equations (`ground`):

| Cells | Along the grid | At 14 and 31 degrees | At 45 degrees |
|---|---|---|---|
| 60 m | +22 to +91 %; in two valleys (D, F) it does not reach the last station | +48 to +69 % in the two gentle valleys; in the six others it does not reach the last station | -18 to +30 %; in F it does not reach the last station |
| 30 m | +9 to +100 % | +17 to +92 %; in the two steep V-shaped valleys (B, F) it does not reach the last station | -11 to +13 %; in F it does not reach the last station |
| 15 m | +3.5 to +29 % | +13 to +54 % | +9 to +48 % |
| 7.5 m | +4.4 to +19 % | +9.6 to +32 % | +13.5 to +23 % |
| 3.75 m | +3.7 to +13 % | not run | not run |

Over all four stations the earliest single value is -32 % (60 m, 45 degrees). The largest late values are in the steep V
with gentle bends (F). Valleys A to D have the support of a third program and of a closed answer (section 9, and below);
**E to H rest on the second program alone.**

**Three things were kept apart** (section 5):

1. **The cells.** Along the grid the solver is late by the figures of the first column. It comes towards the second
   program as cells shrink, slowly, and at 3.75 m it is still 4 to 13 % late. On a strip without sides the second program,
   the other independent scheme of the repository and the solver at 7.5 m agree within 0.35 %, on a case with other friction
   than the comparison's. So the lateness needs sides. The solver was also set against a closed answer that needs no second
   program: in a V with sides of 0.3 or 0.6 its discharge is 4 to 15 % low.
2. **The angle.** At 7.5 m cells the solver across the grid is later than itself along the grid in every valley, by up to
   26 %. At 15, 30 and 60 m it is mostly later and often does not arrive, but not everywhere: at 31 degrees the gentle valley
   with bends is earlier across the grid than along it, and at 45 degrees and coarse cells the straight valleys are earlier
   by up to 70 %. The late part was known (gaps 109 and 269); its sizes were measured against the solver at 10 m, which is
   itself 5 to 7 % late.
3. **The factor on gravity.** It does not have one sign. With the drive that ADR-0042 holds right and the friction of
   v0.7.0, the flow arrives **earlier** than with the solver's equations: by 4 % with sides of 0.3 and by 24 % with sides of
   1.0, at the last station. With the same drive and the friction by the area of ground that the same derivation asks for,
   it arrives **later** there: by 2 % and by 18 to 20 %. Which friction holds on a steep side is open (gap 273). So the
   factor moves the right answer by up to a quarter in a steep V, and this work cannot say in which direction.

**So the size and sign of the whole error are these.** In a gentle V (sides 0.3) the solver is late whichever friction
holds: by 3 to 14 % at 7.5 and 3.75 m cells along the grid, by 11 to 26 % at 30 m. In the steep V (valley B, sides 1.0) the
solver at 7.5 m along the grid is between **38 % late and 12 % early**, and nothing here can narrow that. At 30 and 60 m
cells at 14 and 31 degrees it is late by more than either, or does not arrive.

**Why it is late along the grid** is shown in part (section 6): the solver lets HLL average the momentum along a face and
holds one velocity per cell, which trades momentum between the fast columns in the middle of a valley and the slow ones at
its sides. That accounts for about half of the lateness where it was tried.

**Which statements of today stand** is section 8. In short: every statement that the solver is late in V-shaped valleys
stands and grows by 5 to 7 points; "along the grid at 10 m" was never a safe reference; gap 208 is not closed.

## 2. What was built

`src/serac/models/runout/valley_reference.py` is a finite-volume scheme on a mesh of four-sided cells that follows the
valley line, with the line on cell edges. It solves the same equations as the solver (plan, section 2): depth-averaged flow
in map coordinates, the drive `-g k h grad(h + b)`, Voellmy friction `mu g cos(theta) + g |U|^2 / (xi h)`. The factor `k`
has three forms:

| Form | `k` | What it is |
|---|---|---|
| `ground` | cosine of the ground's steepest slope | what solver v0.7.0 means to solve |
| `surface` | `1 / sqrt(1 + max(0, grad s . grad b))` | the factor of ADR-0042, with the friction of v0.7.0 |
| `valley` | cosine of the fall along the mesh lines | a control on `surface` that needs no gradient of the surface |

Three more switches were added after the first runs, all off in every run that is compared as "the second program":
`side_friction` (the friction by the area of ground, section 5), and `contact` and `speed_slopes` (the solver's way with
momentum, section 6).

The scheme is second order (slopes of depth, level and both velocities, limited), keeps water at rest at rest for any `k`
because the pressure is balanced edge by edge, treats wet and dry edges by hydrostatic reconstruction, takes the friction
by the exact solution of `dV/dt = -(A + B V^2)` so that it is stable however thin the flow, and steps by a two-stage
strong-stability scheme. It was written from the literature named in the plan. **Each DOI there was resolved through
Crossref in this session; none of the papers was opened,** so it is the tests below that show the scheme right and not the
citations. No code was copied from anywhere.

**Apart from the solver, in code.** It imports one thing from the solver's package, the constant of gravity. It shares no
function, no mesh, no flux, no rule for friction and no rule for a front with `solver.py`. A test reads its imports and
fails if that changes, and another fails if anything in `src/serac` imports it. **It is not apart in origin:** the valleys,
the friction law, the reading of arrivals and the author are the same for both sides of the comparison, and the fault of
section 9 was such a shared one.

## 3. Is the second program right on its own?

### Cases with known answers

The pass marks were set in the plan before the program existed. None was moved.

| | Case | Found | Mark |
|---|---|---|---|
| T1 | water at rest over a V with dry banks, straight and bent mesh, all forms | largest speed 1e-14 m/s, no mass error | met |
| T2 | dam break on a dry level floor (Ritter) | error falls at first order, as a dry front does; the place of 5 % depth within 0.1 % | met |
| T3 | dam break onto still water (Stoker) | bore speed and height within 0.07 % | met |
| T4 | dam break on a slope of 20 % with Coulomb friction | front within 0.01 % and upper edge within 0.3 % of the distance run (0.07 % on the finest mesh) | met |
| T5 | Thacker's bowl, three periods | orders 1.99 and 1.68 between three meshes, mass kept | met |
| T6 | flow in a V with Voellmy friction, the same all along | discharge within 0.2 % of the exact value, 0.003 % with sides of 0.3 | met, as a transient and not the plan's steady flow |
| T7 | a slug from rest in a V, no friction | speed equal to `g k S t` to rounding, for every form | met; a check of the source term only |
| T8 | a small hump in a V-shaped canal | speed within 0.2 % (sides 0.3) and 0.6 % (sides 1.0) of `sqrt(g k A / B)` on the finest mesh | met on the finest; **missed** by 1.2 % on cells of 2 m with sides 1.0, and by 1.3 % with a hump of 300 m |
| T9 | dam break in a dry level V | upstream wave and depth at the dam within 1.4 % (sides 1.0, after 30 s) and 1 % (sides 0.3, after 120 s) | met; **missed** by 5 % with sides 0.3 after 30 s |
| T10 | mass in every run of the comparison | largest relative change 7e-16; nothing clipped; no side of a mesh touched | met |
| T11 | a smooth wave on a bent mesh | orders 1.91 and 1.98 | met |
| T12 | a straight V on a straight and on a bent mesh | arrival the same within 0.4 % | met |
| T13 | added after the plan: a front on a strip without sides, three programs, `xi = 500`, a mark of 0.3 m, factor 1 | 264.8 s (second program), 265.1 to 265.2 s (the strip scheme of another agent), 264.4 to 266.6 s (solver, 60 to 7.5 m; 265.7 s at 7.5 m) | no mark was set |

**Three tests were designed again after they first missed, and the record holds both** (its list
`designed_again_after_a_miss`, printed in the tables). Nothing was done to the program to meet them; what changed is the
case, not the mark.

- T6 as first written waited for a steady flow. After 160 s the flow was still 1 to 2 % below it and closing slowly, because
  thin columns near the shore take long. The test now compares with the exact solution in time for each column, from half
  the steady speed. That is a transient and not what the plan named.
- T8 with a hump 300 m long in a wide V was 1.3 % slow: the formula is for a wave that is long against the width. With a
  hump of 900 m it is met. With sides of 1.0 it is met at cells of 1 m and missed at 2 m.
- T9 with sides of 0.3 was 5 % off after 30 s, for the same reason, and within 1 % after 120 s. With sides of 1.0 it moves
  slightly **away** from the formula on finer meshes (the upstream wave is 1.004, 0.988 and 0.987 of it). So T9 checks an
  approximation for long waves; it does not show convergence.

A reader may take the second and third as tests that were changed until they passed. The record gives the short cases with
their misses, so that this can be judged.

**What these cases leave out is the state that matters most.** None has a closed answer with both a difference of speed
between columns and water crossing between them, which is the state at a front in a V. In T6 no water crosses; in T5 the
whole bowl has one velocity. So T1 to T12 alone do not show the arrival in a V right. What does is below.

### The arrival on three meshes

Each valley was run with `ground` and `surface` on three meshes, each half the size of the one before (tables, section 1).
Between the two finest the arrival moves by 0.02 to 0.46 % at every station, and all three meshes lie within 0.07 to 0.42 %
of each other at the stations from 2,700 m on. Mass is kept to rounding, nothing was clipped, no water touched a side of a
mesh.

**Condition 2 of the plan is met by its letter in one of the sixteen cases** (valley D, `ground`, order 2.1). It asks that
the three meshes give an order from which the arrival on an endless mesh is within 2 % of the finest. In the fifteen other
cases the three arrivals differ by a few tenths of a per cent and do not close in evenly at every station, so they give no
order. The condition is not relaxed here. By the plan's own rule the page must then say "no reference here" for those
cases, and it does. What it offers in place of the condition is the measured spread: **the second program's arrival moves
by less than 0.5 % between its meshes on these valleys**, a tenth or less of every difference with the solver that this
page reports at cells of 7.5 m and above.

### A third program, by the second agent

The agent that tried to refute the work wrote a scheme of another family (staggered velocities, pressure as a surface
gradient, no Riemann solver and no hydrostatic reconstruction) and ran valleys A to D with it. At the last station it was
within about 0.5 % of the second program and 4 to 6 % before the solver at 3.75 m; at the first station it was 2 to 3 %
earlier than the second program. **Those runs were not made again by me, and the scheme was deleted with the agent's
scratch folder,** as the rules of the run asked. It is the best evidence that the second program is not too early, and it
cannot be inspected.

### A third program that can be inspected, added in review

Added on 1 January 2027 by the AI agent that reviewed this work, **after** it had read this page, because the program above is
gone. `scripts/runout_valley_third.py` is a new one, with its record `valley_third_program.json` and a test. Speeds stand on
the faces of its cells, the drive is the fall of the level from cell to cell, and there is no Riemann solver, no slope in a cell
and no reconstruction of the bed. It imports nothing of the other two; it shares the equations, the valleys and the mark of
0.02 m. It is of first order, so it nears its answer slowly. Arrival at the last station, form `ground`:

| Valley | Third program on three meshes (s) | Carried on to an endless mesh (s) | Second program, finest (s) | Solver along the grid, 3.75 m (s) |
|---|---|---|---|---|
| A | 209.2, 212.6, 214.7 | 217.8 | 217.1 | 226.7 |
| B | 199.9, 201.2, 202.1 | 203.6 | 203.3 | 210.7 |
| C | 198.6, 200.7, 202.1 | 205.0 | 203.9 | 215.7 |
| D | 200.3, 201.7, 202.5 | 203.5 | 203.4 | 214.7 |

On its finest mesh it is 0.5 to 1.1 % earlier than the second program and still closing in; the third column is an estimate
that takes each halving to shrink the change by the same share. At the first station it is 2 to 5 % earlier, and closing in
too. **So three programs of different make put the solver on the late side in A to D.** The reviewer also made 60 of the 136
solver runs and 24 of the 72 runs of the second program again, on another computer: all 672 arrivals are the record's to the last
digit. It does not turn the second program into a reference by the plan's rule, and it did not run E to H, the other forms of
the factor or any angle to the grid.

### Where it fails, and what was not tested

- **No test has a front with friction in a valley with sides and a known answer.** None exists that I know of.
- On a mesh of 2 m a small wave in the steep V is 1.2 % slow (T8). The meshes of the comparison for that valley are 2, 1 and
  0.5 m.
- At the first station, 600 m below the release, the third program differs from it by 2 to 3 %. The figures of this page
  are for the last station unless they say otherwise.
- It has no rule for material that friction holds at rest, so it says nothing about a deposit or about where a flow stops.
- A vertical drop is not in it. Valley G has a ramp of 30 m over 100 m, which the mesh draws.
- The bends are gentle: 60 m to either side every 1,500 m. Nothing was tried in a bend that the mesh could not follow.
- On square cells as coarse as the solver's, the second program is late too: by 20 to 37 % at 30 m in valleys B to D and
  F to H, by 0 to 3 % at 7.5 m (tables, section 3). It is an answer only on meshes that draw the valley.

## 4. The comparison

Eight valleys, each 6 km long with the release at rest from 200 to 1,200 m, `mu = 0.03`, `xi = 800`:

| | Shape | Fall | Depth of the release |
|---|---|---|---|
| A | V, sides 0.3 | 5 % | 24 m |
| B | V, sides 1.0 | 5 % | 36 m |
| C | V, sides 0.6 | 5 % | 30 m |
| D | gorge: floor 20 m wide, sides 1.0 | 6 % | 20 m |
| E | A with bends of 60 m to either side every 1,500 m | | |
| F | B with the same bends | | |
| G | C with a ramp of 30 m over 100 m at 2,400 m | | |
| H | C with a smooth sill 8 m high at 2,400 m | | |

A and B are the two valleys of gap 109. The solver ran as it ships, at 60, 30, 15 and 7.5 m cells with the valley at 0, 14,
31 and 45 degrees to the grid (128 runs), and along the grid at 3.75 m (8 runs, added). The second program made 72 runs on
its own meshes, 24 on square cells and 64 with the switches of section 6. The runs of the record took 5.6 hours of
processor time; they were all made twice, because of the fault of section 9. Arrival is the first time the depth passes
0.02 m, read between columns of cells along the line; the tables give 0.5 m as well.

**What departs from the plan:**

- The meshes are 4, 2, 1 m across in the gentle valleys, 3, 1.5, 0.75 m in the middle ones and 2, 1, 0.5 m in the steep
  ones, for cost. The plan said 2, 1, 0.5 m "where the cost allows".
- The finest mesh was run until 1.05 times its last arrival, the others until 1.5 times. So the largest section of flow is
  taken from the middle mesh.
- The valleys are 6 km long and not 5, so that the last station is not at the end of the mesh.
- Added after the first runs, and marked so wherever used: the second program on square cells, the solver at 3.75 m, the
  stored 10 m runs made again for their seconds, the friction by the area of ground, the switches of section 6, and the
  solver on the plan's case T6.
- At 60 m cells the release of valley D holds no water at all at the cell centres, and that of B holds 57 % of it (tables,
  section 3). Those runs are in the record as they are; a coarse grid that cannot hold the release is part of what the
  solver does there. From 15 m down the release holds 98 to 104 % of its volume.

## 5. The three parts

### The cells: the solver along the grid against `ground`

Both programs solve the same equations here, so the difference is numerical error of one of them. Last station:

| Valley | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|
| A, V 0.3 | +22 % | +13 % | +9 % | +6.3 % | +4.4 % |
| B, V 1.0 | +91 % | +15 % | +3.5 % | +4.4 % | +3.7 % |
| C, V 0.6 | +43 % | +10 % | +11 % | +7.5 % | +5.8 % |
| D, gorge | none | +9 % | +7 % | +7.6 % | +5.5 % |
| E, A with bends | +42 % | +21 % | +14 % | +9.4 % | +6.0 % |
| F, B with bends | none | +100 % | +29 % | +19 % | +13 % |
| G, C with a ramp | +46 % | +17 % | +15 % | +8.3 % | +6.0 % |
| H, C with a sill | +48 % | +13 % | +13 % | +8.9 % | +6.8 % |

The lateness is not a thin film ahead of the second program's front: by a depth of 0.5 m the solver at 7.5 m is 4 to 19 %
late as well (tables, section 7). The speed of the flow where its section is largest is 7 to 18 % below the second program's
at 7.5 m cells (33 % below in F) and 6 to 11 % below at 3.75 m (21 % in F), while the section itself is within 4 % except in
F at 7.5 m (tables, section 8). The water is there; it moves more slowly.

**The solver against a closed answer, without any second program.** The plan's case T6 has an exact solution for each
column. The solver itself on it, after 60 s (tables, section 3; first run by the second agent, made again here):

| Sides | Cells | Discharge over the exact one | Speed of the deepest cell over the exact one for its depth |
|---|---|---|---|
| 0.3 | 15, 7.5, 3.75 m | 0.94, 0.96, 0.96 | 0.84, 0.85, 0.86 |
| 0.6 | 15, 7.5, 3.75 m | 0.85, 0.94, 0.96 | 0.99, 0.87, 0.83 |
| 1.0 | 15, 7.5, 3.75 m | 1.07, 0.98, 0.99 | 1.15, 1.05, 0.85 |

With sides of 0.3 and 0.6 the solver carries 4 to 15 % too little and its deepest column is up to 17 % slow, and that does
not mend between 7.5 and 3.75 m. With sides of 1.0 the discharge is about right while the deepest column goes from too fast
to too slow: the solver's cosine does not count the sides beside the lowest line, which drives the lowest cells too hard
and offsets the loss. **So the small error of valley B (3.5 to 4.4 %) is two errors that offset, and not accuracy.** The
second program is within 0.2 % on this case.

**The solver's own finest runs do not point to one answer.** Its arrivals at 15, 7.5 and 3.75 m do not close in evenly
(in B and D the middle one is the latest), which is gap 208 seen again: the solver on finer cells can neither confirm nor
refute another program to better than several per cent.

### The angle: the solver across the grid against itself along it

At 7.5 m cells the solver across the grid is later than along it by 0 to 26 % (in one valley 2 % earlier at one station).
At 15 m it is later by up to 49 % and in the steep valley with bends up to 12 % earlier at single stations. At 30 and 60 m
at 14 and 31 degrees it often does not arrive, and where it does it is mostly later, at single stations several times as late; the gentle
valley with bends is up to 24 % earlier at 31 degrees. At 45 degrees it is earlier than along the grid at 60 and 30 m in
the straight valleys (by up to 70 % in the steep V at 60 m) and mostly later at 15 and 7.5 m (tables, section 4). The early
runs at 45 degrees and coarse cells are the only early arrivals against `ground` at the last station, and they are early
where the channel that the cells draw at 45 degrees is straight and wide, while along the grid at these sizes the solver is
at its latest. Two errors meet there; it is not a sign that 45 degrees is right.

### The factor on gravity

Both runs by the second program, so that the cells play no part. At the last station:

| Valley | `surface` against `ground` | `surface` with friction by the area of ground, against `ground` |
|---|---|---|
| A, E: sides 0.3 | 4 % earlier | 2 % later |
| C, G, H: sides 0.6 | 12 to 13 % earlier | 6 to 7 % later |
| D: gorge, sides 1.0 | 9 % earlier | 4 % later |
| B, F: sides 1.0 | 24 to 25 % earlier | 18 to 20 % later |

`valley`, the control that needs no gradient of the surface, agrees with `surface` within 0.3 points. The second column is
on the coarse and middle mesh only, was added after the first runs, and no third program has checked either form. **It holds
at the last station and not everywhere:** at the first station the friction by the area of ground is 0.2 to 3 % *earlier*
than `ground` in every valley, and it grows later along the way.

The first column is far larger than the plan predicted (10 to 20 % and 1 to 3 %). The reason is in the friction, not the
drive: `ground` weakens the drive by the cosine of the side and keeps the full Coulomb friction, so with `mu = 0.03` on a
fall of 5 % the net drive in the steep V is `0.707 x 0.05 - 0.03 x 0.707 = 0.014` against `0.05 - 0.03 x 0.707 = 0.029`
for `surface`: twice as much. ADR-0042 said that mending the drive alone makes the flow sooner than either; this is how much.
With the friction taken by the area of ground, as the same derivation has it, the Coulomb part grows by `k^2 / cos` and the
drag by `k / cos`, and the flow is later than `ground` far down the valley. The two stand either side of the open question
of gap 273.

## 6. Why the solver is late along the grid: what is shown, and how much

The second program has two switches that make it treat momentum as `solver.py` does: plain HLL for the momentum along a
face (in place of carrying it with the mass that crosses), and velocities constant in a cell (in place of limited slopes).
Depth and level keep their slopes, as in the solver. On square cells of 7.5 m, late at the last station by:

| Valley | Second program as it is | Constant velocities only | Plain HLL only | Both | Solver v0.7.0 |
|---|---|---|---|---|---|
| A | +0.4 % | +0.7 % | +2.5 % | +5.9 % | +6.3 % |
| B | +2.9 % | +3.2 % | +7.5 % | +8.1 % | +4.4 % |
| C | +1.4 % | +1.7 % | +5.8 % | +7.3 % | +7.5 % |
| D | 0.0 % | +0.2 % | +3.4 % | +3.9 % | +7.6 % |

On the second program's own meshes, which draw the valley, each switch alone does little (at most +0.6 % on the middle
meshes) and both together do much: +3.5 % in A, +6.0 % in B, +5.3 % in C and +3.5 % in D, closing in on zero slowly as the
mesh is refined (A: +4.9, +3.5, +2.3 % at 4, 2 and 1 m; B: +7.1, +6.0, +4.7 % at 2, 1 and 0.5 m).

What this says: across a valley the speed differs strongly from column to column, fast where the flow is deep and slow at
the sides. HLL's averaging of the momentum along a face trades momentum between neighbouring columns wherever the velocity
jumps from cell to cell, and without slopes it always jumps. That slows the deep middle, which carries the front. Constant
velocities alone are nearly harmless; plain HLL alone does harm on coarse square cells, where the limited slopes are flat
too. On a strip there is nothing across to trade with, and the programs agree.

**How much of the solver's lateness this is.** In A and C the switched program lands within half a point of the solver at
7.5 m. In B and D it does not (8.1 against 4.4 %, 3.9 against 7.6 %), and at 15 m it fails in B and D altogether (tables,
section 3). The second agent made the direct test, which this work was not allowed to keep: it changed the real solver in
memory so that the momentum along a face goes with the mass, and switched on the solver's own velocity slopes. At 15 m
cells the lateness fell from 9.0 to 3.7 % in A, from 3.7 to 1.8 % in B, from 11.2 to 6.4 % in C and from 7.2 to 4.7 % in D.
**So this is a main cause in the straight V-shaped valleys, about half of the lateness, a third in the gorge, and it was
not tried in E to H, where the largest error is.** The rest is not explained. Its runs were not made again; `solver.py`
was not edited.

## 7. What "late" means here, and what it does not

The equations of both programs have no stress between neighbouring columns: each column runs at the speed that its own depth
allows. A real flow of debris shears and mixes across the valley, which slows its middle. The solver's numerical exchange
of section 6 acts in that direction, at a size set by the cells and not by any property of debris. So:

- **against its own equations** the solver is late, by the figures of section 1;
- **against a real flow** nothing here says whether it is late. The missing stress across the valley, the open friction on a
  side (section 5) and the Voellmy parameters each move the answer by as much as the errors measured here.

A forecast made with this solver shows a later arrival in a valley with sides than its own equations give. Late is the
dangerous side (ADR-0048). That the equations themselves may be early is no comfort: the two do not cancel by design, and
one of them changes with the cell size.

## 8. Which of today's statements stand

### The rows of `SOLVER_ERRORS.md`

The table of measured errors holds 30 rows for smooth valleys whose reference is "this solver on the same valley along the
grid at 10 m cells: not independent". Twelve of them are valleys A and B of this page. The stored 10 m runs were made again
by the stored script's own function for their seconds (232.4 s and 213.4 s); against the second program they are **7.0 % and
5.0 % late**. Each stored arrival was then set against `ground` (tables, section 9). Nothing stored was changed.

| Rows of `SOLVER_ERRORS.md` | Stored, against the solver at 10 m | Against the second program, `ground` | Verdict |
|---|---|---|---|
| V, sides 0.3, along the grid, 30 m | +5 % | +12 % | sign confirmed; size more than doubles |
| V, sides 0.3, along the grid, 60 m | +13 % | +21 % | sign confirmed; larger |
| V, sides 0.3, at 45 degrees, 30 m | +1 % | +8 % | larger |
| V, sides 0.3, at 45 degrees, 60 m | -6 % | +0 % | **changed**: not early |
| V, sides 0.3, at 6 to 37 degrees, 30 m | +1 to +27 % | +8 to +36 % | confirmed; larger |
| V, sides 0.3, at 6 to 37 degrees, 60 m | +4 to +89 % | +12 to +102 % | confirmed; larger |
| V, sides 1.0, along the grid, 30 m | +9 % | +14 % | confirmed; larger |
| V, sides 1.0, along the grid, 60 m | +80 % | +89 % | confirmed; larger |
| V, sides 1.0, at 45 degrees, 30 m | -16 % | -12 % | sign confirmed; smaller |
| V, sides 1.0, at 45 degrees, 60 m | -22 % | -18 % | sign confirmed; smaller |
| V, sides 1.0, at 6 to 37 degrees, 30 m | +52 to +268 %, two without arrival | +59 to +287 %, two without arrival | confirmed; larger |
| V, sides 1.0, at 6 to 37 degrees, 60 m | no arrival in six | the same | confirmed |

The stored arrival is the earliest cell within one cell of the station, so it is early by up to a cell's travel, about 2 %
at 60 m cells; the new column inherits that. The runs of this page, read between columns, give +13 and +22 % for the first
two rows.

**Cannot be judged here:** the 18 rows for the parabola, the trough 120 m wide and the trough 200 m wide. Those valleys were
not run. Their reference is the same solver at 10 m, and in the valleys that were run that reference is 5 to 7 % late; it is
likely late there too, by an amount nobody has measured. The rows for pools, whose reference is the solver at 7.5 m, are not
touched by this work either.

### Other statements that rest on "the solver on finer cells"

| Statement | Verdict |
|---|---|
| Gap 109: flow in a smooth V-shaped valley that crosses the grid can arrive far too late | **stands**, and is larger by 5 to 7 points; along the grid it is late as well |
| Gap 208: the grid solver has not converged at 2.5 m in three V-shaped valleys, so there is no firm reference there | **stands** for the solver. It is explained in part (section 6) and the second program is offered in its place; gap 208 is not closed by an agent |
| Gap 269: a steep valley across the grid stops or delays the flow at every size tried; "at 7.5 m still 39 % late" against the solver along the grid | **stands**. At 14 degrees and 7.5 m the steep V is 21 to 32 % late against `ground` on this page; the stored figure was at 20 degrees, which was not run here |
| Gap 271: between steep sides the solver's drive is up to 25 % too weak | **stands** as a statement about the drive. What it does to an arrival is now measured: 4 to 24 % at the last station |
| Gap 273: whether that makes flow late depends on the friction on a side | **stands**, and is now the largest unknown on this page: it decides the sign in a steep V |
| `SIDE_SLOPE.md`, section 6: the solver's even 210 to 213 s in the steep V "is two errors that offset" | **stands in its words, with other errors than it named.** 210 to 213 s is 3 to 5 % later than `ground` (203 s) and does not lie between `ground` and `surface` (154 s), as the plan of this work had predicted. Two errors do offset there: the cells, and the solver's cosine along the lowest line (section 5) |
| The plan's prediction 2: the solver at 7.5 m along the grid is earlier than `ground` in the steep V | **wrong**. It is 4.4 % later |
| Gaps 297 and 298, ADR-0048: no "not before" time can be given | **stand**, with one more reason: the reference used there in narrow valleys was the solver on finer cells, which is itself late, so the early bound was too late more often than was counted |
| Any statement that a run at 7.5 m or 10 m along the grid is "the answer" in a valley with sides | **falls**. It is 4 to 19 % late at 7.5 m against its own equations, and where it looks close (the steep V) two errors offset |

## 9. What the independent agent found

One fresh agent (model `opus`) was given the plan, the diff, the records and the rules of the run, and was asked to refute
the work, above all that the second program is right where it disagrees with the solver. It wrote its own programs in a
scratch folder and deleted them, as the rules asked; **what it ran was not made again by me unless this section says so.**
It stopped early because the free disk of the shared machine fell below the floor of the run.

**Its verdict:** it could not refute that the solver along the grid is late against its own equations. It holds the sign
for very sure in A, C and D and fairly sure in B, where two errors offset; E to H rest on the second program alone.

**What it found, most serious first, and what was done:**

1. **The reading of arrivals had a fault, and it made arrivals late.** Cells of one column across the valley were not taken
   together, so a station between two columns could be read from a bank cell of the column before. By its runs the error
   was up to 3 % at the first station on 30 m cells, at most 0.6 points at the last station on 30 m cells and 0.1 at 7.5 m,
   and it touched both programs. *Corrected:* `arrival_at` takes a column as one place, a test holds the agent's case, and
   **every run of the comparison and every check that reads an arrival was made again.** No figure on this page or in the
   tables comes from the faulty reading. The first version of the tables blamed the missing order of convergence on the
   size of one reading; that sentence described this fault and is gone. With the corrected reading the three meshes still
   give an order in one case of sixteen only (section 3).
2. **The cause was half named.** The agent ran the combination that was missing, velocities constant in a cell with the
   momentum along a face still carried by the mass, and found it nearly harmless. So neither switch does the harm alone: it
   is HLL's averaging of the momentum along a face acting on jumps of velocity that have no slopes. *Corrected:* that
   combination is now in the record and the tables, made by me, and section 6 says it so.
3. **The cause explains only part.** The agent changed the real solver in memory, so that the momentum along a face goes
   with the mass, and switched on the solver's own velocity slopes. At 15 m cells that took the lateness at the last station
   from 9.0 to 3.7 % in A, 3.7 to 1.8 % in B, 11.2 to 6.4 % in C and 7.2 to 4.7 % in D: 40 to 60 % of it in A to C and a
   third in D. Its runs; not made again, and `solver.py` was not edited. It also showed that the likeness of section 6
   fails at 15 m in B and D. *Corrected:* section 6 no longer says "why it is late" but how much of it is shown.
4. **Figures in the claims did not match the tables:** the range at 30 m starts at +10 % and not +13 %; "across the grid
   later still" is false in places at 30 and 60 m cells; early arrivals at 45 degrees belong in the first lines.
   *Corrected* in section 1.
5. **The steep V hides two errors that offset.** The agent ran the solver itself on the plan's case T6, which has a closed
   answer and needs no second program: with sides of 0.3 and 0.6 the solver's discharge was 4 to 14 % low and its deepest
   column mostly 12 to 17 % slow, at 15 to 3.75 m cells; with sides of 1.0 the discharge is about right at 7.5 m while the deepest
   column is too fast, because the solver's cosine does not count the sides beside the lowest line. So B's small error is
   not accuracy. *Corrected:* the case was made again by me as a stage of the script and is in the tables (section 3) and in
   section 5; the extrapolation of the solver's own finest runs, which the agent called meaningless, is taken out.
6. **The tests leave out the state that matters:** no case has a closed answer with both a difference of speed between
   columns and water crossing between them, as at a front in a V. *Listed* in section 3. The agent covered it another way,
   below.
7. **The tests that were designed again, and their misses, were not shown where a reader looks,** and T9 moves away from
   its formula on finer meshes, so it checks an approximation and not convergence. *Corrected:* the record has a list of
   what was designed again and why, the tables print it, and section 3 says it.
8. **T13 was misquoted:** the three programs agree within 0.35 % with the solver at 7.5 m and within 0.7 % with the solver
   at 30 m, and the case has another `xi`, another mark and a factor of 1. *Corrected* in sections 1 and 3.
9. **The friction by the area of ground is later than `ground` at the last station only;** at the first station it is
   earlier. It ran on the coarse and middle mesh only. *Corrected* in section 5.
10. **Independence is of code, not of origin.** The valleys, the friction law, the reading of arrivals and the author are
    shared, and finding 1 was such a shared fault. *Said* in sections 2 and 11.

**What it tried to break and could not:**

- **Whether the second program is too early.** It wrote a third scheme of another family (staggered velocities, pressure as
  a surface gradient, no Riemann solver, no hydrostatic reconstruction). At the last station that scheme gave 216.2 s in A,
  202.8 s in B, 203.2 s in C and 202.7 s in D on its finest meshes, within about 0.5 % of the second program and 4 to 6 %
  before the solver at 3.75 m. At the first station it was 2 to 3 % earlier than the second program. An AI agent wrote that
  scheme too, it is deleted, and it was read through the agent's own corrected reading.
- Limiters of 1.0 and 2.0 in place of 1.3, and no velocity slopes at all, move the last arrival by at most 0.4 %. A time
  step three times smaller moves it by 0.01 s.
- The volume of the release on the solver's cells is 98 to 104 % of the true one from 15 m down.
- The arrival by a depth of 0.5 m gives the same lateness.
- It read the factor that differs between cells, the friction step, the ground's gradient and the closed forms of T6, T8
  and T9 and found no error, and it confirmed from `solver.py` that velocities have no slopes there and that the momentum
  along a face is plain HLL.

**Not checked by it:** E to H with its third scheme, the `surface` and side-friction forms with any third program, and the
runs across the grid.

## 10. Predictions against results

| Prediction of the plan | Found |
|---|---|
| 1. `ground` arrives later than `surface` by 10 to 20 % with sides of 1.0 and 1 to 3 % with 0.3 | right in sign, **too small**: 32 % and 4 % (`surface` earlier by 24 % and 4 %) |
| 2. The solver along the grid at 7.5 m is earlier than `ground` in the steep V, and 210 to 213 s lies between the two forms | **wrong** on both counts: it is 4.4 % later than `ground`, and later than both forms |
| 3. Against `surface` the solver at 60 and 30 m across the grid is late everywhere but at 45 degrees | right for the straight valleys; in the valleys with bends it is late at 45 degrees too |

## 11. What this does not show

- Whether debris presses and rubs on a side as these equations say. No measured flow is used anywhere.
- Anything about real ground, pits in elevation data, a corridor of 100 km, entrainment, a dam, a side branch, a vertical
  drop, a deposit or material at rest.
- Valleys narrower than the gorge of 20 m, sides steeper than 1.0, bends sharper than 60 m in 1,500 m, or other friction
  than `mu = 0.03`, `xi = 800`. The factor's effect grows as `mu` nears the fall of the valley.
- That two programs by AI agents of the same make do not share an error of thought. The second program was written by the
  agent that wrote this page.
- That the second program is a reference by the plan's rule: in fifteen of sixteen cases it is not (section 3).
- Valleys E to H with any third program, and the `surface` and side-friction forms with any third program.
