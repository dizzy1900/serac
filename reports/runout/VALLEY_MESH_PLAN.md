# Plan: should the runout be computed on a mesh that follows the valley?

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** Written by an AI agent before any program or run of this
work existed; no person has reviewed it.

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

Every bed is made up and given by a formula. Nothing is run on real ground, on the Langtang corridor or on an event of the
benchmark, and no Langtang arrival or reach is read, computed or written. `solver.py`, `solver_kernel.py`, `params.py`,
`valley_reference.py`, every bound, default, stored record and registered plan stay as they are. The prototype is a new module
that nothing uses. Whether serac gets another solver is the owner's to decide.

## 1. The question

v0.7.0 on square cells is late against its own equations in every valley with sides that was tried (gaps 306, 208, 269).
`valley_reference.py` has no such fault on its mesh along the valley, but was tried on straight valleys and gentle bends, with
cells 2 to 16 m long. Would cells that are **long along the valley and short across it** be (a) right on the shapes that real
valleys have, (b) nearer than v0.7.0, and (c) cheaper over 100 km?

What is **not** built again: the model on a single line (ADR-0037). It held one speed for a whole cross-section and missed the
front of a dam break in a V by 17 %, because there the middle runs ahead of the sides. Here every column across the valley has
its own depth and its own two speeds. The same dam break in a V is therefore one of the checks (C5).

## 2. The prototype

Equations and friction of v0.7.0 without entrainment: drive `-g k h grad(h + b)`, `k` the cosine of the ground's steepest slope;
Voellmy friction `mu g cos(theta) + g U^2 / (xi h)`; friction holds what it can hold (a cell at rest stays at rest while
the drive is below the Coulomb part). `valley_reference.py` lacks that last rule.

**The mesh.** Cells are polygons and the program works on a list of edges, so a cell may have any number of neighbours.

1. The valley line is a chain of straight pieces, one per cell length. Rows are parallel to it at fixed distances.
2. Two neighbouring pieces are parted by the line that halves the angle between them. On the inside of a bend such lines
   meet. Where two meet, the strip between them has run out: it ends there in a point, and its two neighbours touch from there on
   along their own halving line. So cells never overlap and leave no hole, in a bend of any sharpness up to a half turn.
3. The cells near such an end are short. Each that is below half the normal area is joined to its neighbour along the valley.
4. Where the valley is wide and even, rows may be joined in the same way.
5. A side valley has its own line and its own cells. They are cut off at the edge of the main valley's mesh and joined to it edge
   by edge; an edge there need not match one cell to one cell.

**Water at rest and mass.** What crosses an edge leaves one cell and enters the other, so mass is exact on any mesh. Each
edge is in balance by itself when the level is even (as in `valley_reference.py`), so rest is exact on any mesh as well.
Both are to be shown by runs on the sharpest bend and on the side valley, not argued only.

## 3. The made-up valleys

Ground: `z(X) = min over the pieces of every line of [ floor(s) + side(distance, s) ]`, with `s` the place on the piece that is
nearest to `X`. That is continuous everywhere, also on the spur inside a bend and at a side valley. Fall 5 %, `mu = 0.03`, `xi = 800`,
release at rest 20 m deep over 700 m unless said otherwise. The normal section has a floor 40 m wide and sides of 0.7, so the
release is about 100 m wide: **one "valley width" is 100 m**.

| | Shape | What it tests |
|---|---|---|
| A, B, C, D | the four straight valleys of `VALLEY_REFERENCE.md` | known answers of two other programs |
| R200 | four bends of 90 degrees, alternately left and right, radius 200 m | two valley widths |
| R100 | the same, 120 degrees, radius 100 m | one valley width |
| R50 | the same, 150 degrees, radius 50 m | half a valley width: the lines across the valley cross above the inner bank |
| WIDE | floor 20 m wide, then 200 m, then 20 m, sides 1.0 | gorge to flat and back |
| SIDE | a side valley joins at 60 degrees; the release is in the side valley | a join; flow that also turns up the main valley |
| BANK | one bend of 90 degrees, radius 150 m, whose outer bank is only 6 m high with a flat bench behind it | flow that leaves its floor and its valley |
| SILL | a rise of 6 m in the floor | |
| DROP | 30 m lost over 30 m | |
| POOL | a hollow 10 m deep and 400 m long | |

Stations: four along the line below the release; arrival is the first depth above 0.02 m, and above 0.5 m, read as in
`VALLEY_REFERENCE.md`. For BANK also how high and how much water stands on the bench; for SIDE also how far the flow goes up the main
valley.

**For each shape the page will say plainly whether the method can do it at all.**

## 4. The references: the method is not its own judge

1. **The finest mesh** of the prototype (its own judge, so never alone).
2. **Straight valleys:** the stored results of `valley_reference.py` and of `scripts/runout_valley_third.py`.
3. **Bends and every other shape: the scheme of `runout_valley_third.py` on fine square cells.** It is of another family (speeds on
   the faces, no Riemann solver, no slopes), and square cells in map directions know nothing of the valley. It is of first order.
   It is run on cells of 5, 2.5 and where it is cheap 1.25 m and carried on to an endless grid. **How far to trust it** is
   measured first: on A to D, along the grid and at 31 degrees to it, where two other programs have the answer. Its error there is
   the uncertainty given to it elsewhere. It shares the equations, the ground and the reading of arrivals, so a fault in those would not
   show.
4. A bed is **decided** if the finest mesh and the square-cell scheme agree within 3 % at the last station, or within its measured
   uncertainty if that is larger. Otherwise both are shown and the bed counts for no limit.

## 5. Checks with known answers (before any comparison)

C1 rest on R50, WIDE, SIDE and POOL with dry banks: speeds below 1e-10 m/s. C2 mass within 1e-12 in every run, nothing clipped.
C3 a deposit below its angle of friction stays where it is. C4 flow in a V that is the same all along, against the closed answer: 1 %.
C5 dam break in a dry V without friction, front and upstream wave, against a fine run of the same and the closed form for the
upstream wave. C6 a closed bowl (Thacker) on square cells: order above 1.5. C7 a straight V on a straight and on a winding mesh: 1 %.

## 6. What is compared

- **Prototype** at 60 x 10, 30 x 10, 30 x 5, 15 x 5 m (along x across) and a finest mesh of about 8 x 2.5 m or finer.
  **The working mesh, named now, is 30 x 10 m.** The limits below are judged on it alone.
- **v0.7.0** at 60 and 30 m with the map turned by 0, 14, 31 and 45 degrees, at 15 m by 0 and 31, at 7.5 m by 31 where that is cheap.
- **Cost**: wet cells times steps (summed over the run), steps, and seconds of processor time. Seconds are soft because the machine is shared.
- **Equal cost**: errors of the two at about the same wet cells times steps. **Equal error**: the cost of the cheapest run
  of each that is within 5 % and within 10 %.

## 7. Limits, fixed now

| | Limit |
|---|---|
| L1 it survives | C1 to C4 met, and every shape of section 3 runs to its end with mass exact |
| L2 it is right | working mesh: last station within 10 % on every decided bed, median at most 5 % |
| L3 it is nearer | median error over the decided beds at most half that of v0.7.0 at 30 m (over its four angles), and nearer on at least three quarters of the beds |
| L4 it is cheaper | no more wet cells times steps than v0.7.0 at 30 m, and the seconds of a run over 100 km below those of v0.7.0 at 30 m |
| L5 not its own judge | at least seven of the nine new shapes are decided |

**Go on with the mesh** only if all five hold. **Keep it as a judge** if L1 and L5 hold and L2, L3 or L4 fails.
**Drop it** if L1 fails on a bend, or if the finest mesh is wrong on the bends. What would also make me say no, whatever the numbers:
if the mesh needs a hand-made choice at every bend, or if flow that leaves the valley cannot be followed.

## 8. The cost of 100 km

A made-up valley of 100 km with bends is run for six simulated hours, or in parts if the machine is too busy, and cells, steps and time
per cell are counted. The range covers the meshes of section 6, the spread of time per cell, and two releases. It is set beside the stored
figures of `CELL_SIZE.md` for v0.7.0, which come from another made-up valley of that length.

## 9. Predictions

- P1. Rest and mass hold on every mesh, R50 and SIDE included.
- P2. Working mesh: 1 to 6 % late on the straight valleys and wide bends; later than 10 % on WIDE, where the gorge has only two cells across.
- P3. v0.7.0 at 30 m: 10 to 40 % late on the bends, not much different between angles because a bend has all directions.
- P4. The step is set by the cells across, not along. So 60 x 10 costs half of 30 x 10 and no less, and the working mesh takes **more** steps than v0.7.0 at 30 m,
  about twice, with a third to a half of its wet cells. Cheaper by 1.5 to 3 times in cells times steps, and not by ten.
- P5. R50 is where the finest mesh and the square cells part most, because the flow crosses the spur and no mesh along the valley fits it.
- P6. On BANK the mesh is no better than square cells of the same area, because the flow leaves across long cells.
- P7. The side valley works, with an error of a few per cent at the join.
- P8. A run over 100 km costs between 2 and 20 minutes.
- P9. The recommendation will be "go on, not yet on real ground": drawing the line and the edge of the mesh will be the open part, not the scheme.

## 10. Bounds of the work

At most 2 processes, 15 core-hours, 60 MB. A second agent that had no part in it gets this plan and the change, and tries to refute it.
Everything that departs from this plan is listed in the result page, `VALLEY_MESH.md`.

## Addendum, 2 January 2027, after the runs of section 6 and before the runs named here

The plan above is as it was. The first results were seen: the working mesh of 30 x 10 m is near the references but takes some
4 to 6 times the wet cells times steps of v0.7.0 at 30 m, so L4 will be missed. The coarsest mesh, 60 x 20 m, takes less than v0.7.0 at 30 m and is
nearer on most beds. That choice is made **after** the results, so it proves nothing on those beds. It gets four valleys that no
program has run yet:

| | Shape |
|---|---|
| H1 | a gorge, floor 20 m wide, sides 1.0, fall 8 %, four bends of 110 degrees with a radius of 80 m, release 15 m deep |
| H2 | a wide valley, floor 80 m, sides 0.4, fall 4 %, four bends of 100 degrees with a radius of 250 m, release 25 m deep |
| H3 | the normal section with four bends of 90 degrees and 150 m radius, and between them a rise of 5 m, a drop of 20 m and a hollow 6 m deep |
| H4 | floor 30 m, then 120 m, then 30 m wide, sides 0.8, with two bends of 90 degrees and 120 m radius in the wide part |

Meshes of 60 x 20, 30 x 20 and 40 x 15 m, and the finest; v0.7.0 at 30 m at four angles; square cells of 2.5 and 1.25 m. **Limits for
60 x 20 m:** last station within 10 % on all four and 5 % in the median (L2), at most half the median error of v0.7.0 at 30 m and nearer on three of
four (L3), no more wet cells times steps (L4). Prediction: it misses L2 on H1, whose release is 50 m wide, and meets L3 and L4.

Also, on all beds of section 3: a line that wanders by 10 m to either side every 350 m, as a line drawn by hand might, with cells of 30 x 10 and 60 x 20 m.
Prediction: less than 3 % on floors 40 m wide, up to 10 % in the steep V.
