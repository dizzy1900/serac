# Should the runout be computed on a mesh that follows the valley?

2 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

> Nothing here comes from the stored ensemble or its surrogate, which were made with solver v0.2.0 and are superseded.

The plan is [`VALLEY_MESH_PLAN.md`](VALLEY_MESH_PLAN.md), pushed before any program or run; its addendum was pushed before the
runs that it names. The record is `valley_mesh_v0.7.0.json`. Every table is made from it by
`scripts/runout_valley_mesh_report.py`, and a test fails if one is not. The decision record is ADR-0058, proposed.

**Read this first.**

- AI agents wrote the plan, the programs, the runs and this page. **No person has reviewed any of it.** What a second agent found
  when it tried to refute it is in section 10.
- Every bed is made up and smooth, and given by a formula. Nothing was run on real ground, on the Langtang corridor or on an
  event of the benchmark, and no Langtang arrival or reach was read, computed or written.
- `solver.py`, `solver_kernel.py`, `params.py`, `valley_reference.py`, every default, bound, stored record and registered plan are
  as they were. The prototype `src/serac/models/runout/valley_mesh.py` is used by nothing.
- "Late" and "error" mean against the same equations solved finely, and never against a flow that somebody measured. One pair
  of friction values was used in the comparison (`mu = 0.03`, `xi = 800`).

## 1. The answer in short

**Keep it as a judge. It is not ready to become the solver, and bends are not the reason.**

1. **Sharp bends can be done.** Cells on the inside end where they would cross. Water at rest and mass stay exact, down to a radius of half the width of the valley. So do a widening, a side valley, a climb over the outer bank, a rise, a drop and a pool.
2. **It is right where v0.7.0 is not.** On 13 made-up valleys cells of 30 x 10 m are within 5 % at the last station (median 0.3). v0.7.0 at 30 m has a median error of 10 % and at worst takes more than four times the right time. Finer square cells hardly help it.
3. **It misses two limits of the plan.** The working mesh takes 4.5 times the wet cells times steps of v0.7.0 at 30 m, and in a steep V it carries 2.5 % too little.
4. **What decides is the line.** If the drawn line wanders by 10 m to each side, a coarse mesh is 7 to 22 % late, about as v0.7.0 is. Nobody knows how to draw it better than that from heights every 30 m.
5. **100 km are affordable.** Six simulated hours over a made-up valley of 100 km took 2 to 6 processor minutes on cells of 60 x 20 m and 4 to 29 on 60 x 10 m. On 30 x 10 m one case took 25; v0.7.0 at 30 m took 19 for the same case. That is without entrainment and on a busy machine.

## 2. What was built

Cells are polygons and the scheme works on a list of edges, so a cell may have any number of neighbours. Equations and friction are
those of v0.7.0 without entrainment. The scheme is that of `valley_reference.py`, written again for such a list, with the
rule that a cell at rest stays so while friction can hold it.

**How lines across the valley are kept from crossing in a bend.** The valley line is a chain of straight pieces. Two pieces are
parted by the line that halves the angle between them. Where two such lines meet on the inside of a bend, the strip between them
has run out. It ends there in a point, and its neighbours touch from there on along their own halving line. So no two cells overlap and
no ground is left out. A cell that is left with less than half its normal area is joined to a neighbour up or down the valley.
In 699 random chains of four bends (radius 25 to 300 m, turns of 30 to 178 degrees, mesh up to 160 m to each side) the builder failed none and one, at
174 degrees, overlapped by less than 0.1 %. That count is from a trial that is not in the record; a test in the suite repeats 25 of this kind up to 170 degrees.
**A valley that comes back on itself, so that the mesh would cover ground twice, is refused with an error.** At first it was built wrongly and silently; the second agent found that (section 10).

**A side valley** has its own line and cells. They are cut at the edge of the main valley's mesh and joined to it edge by edge.
The first version failed at one cell size of six, because a corner of a cell was left without its cell. That was mended, every run with the side valley was made
again, and 113 random joins (30 to 110 degrees, cells of 12 to 70 by 5 to 25 m) then ran with mass exact. This count is not in the record either; a test covers three sizes.

**Water at rest and mass** do not depend on the mesh. What crosses an edge leaves one cell and enters the other, and each edge is in
balance by itself when the level is even. The checks show both on the sharpest bend and on the side valley.

## 3. Checks with known answers

<!-- table checks -->
|  | Case | Mark | Result |
|---|---|---|---|
| C1 | water at rest with dry banks | speeds below 1e-10 m/s | met |
| C2 | mass in every run of the prototype | relative change within 1e-12, nothing clipped | met |
| C3 | a heap that friction holds, in a winding valley | nothing moves | met |
| C4 | flow in a V, the same all along, after 60 s, on every size tried | discharge within 1 % | **missed** |
| C4, fine | the same, on cells 5 m across or less | discharge within 1 % | met |
| C5 | dam break in a dry level V without friction | no mark in the plan; 3 % is the limit that the model along a line missed (ADR-0037). Judged on cells 2.5 m across | met |
| C6 | Thacker's bowl on square cells | order above 1.5 | met |
| C7 | a straight V on a straight and on a winding mesh | arrival the same within 1 % | met |
<!-- end -->

<!-- table v -->
| Case | Cells, m | Discharge, % | Wave up the valley, % | Place of a tenth of depth, % |
|---|---|---|---|---|
| C4, sides 0.3 | 60 x 10 | -0.38 |  |  |
| C4, sides 0.3 | 30 x 10 | -0.38 |  |  |
| C4, sides 0.3 | 30 x 5 | -0.07 |  |  |
| C4, sides 0.3 | 15 x 5 | -0.07 |  |  |
| C4, sides 0.3 | 10 x 2.5 | -0.02 |  |  |
| C4, sides 1 | 60 x 10 | -2.47 |  |  |
| C4, sides 1 | 30 x 10 | -2.47 |  |  |
| C4, sides 1 | 30 x 5 | -0.69 |  |  |
| C4, sides 1 | 15 x 5 | -0.69 |  |  |
| C4, sides 1 | 10 x 2.5 | -0.19 |  |  |
| C5, sides 0.3 | 30 x 10 |  | +0.3 | -0.6 |
| C5, sides 0.3 | 15 x 5 |  | -1.1 | -1.7 |
| C5, sides 0.3 | 10 x 2.5 |  | -1.6 | -1.1 |
| C5, sides 1 | 30 x 10 |  | -7.2 | -5.9 |
| C5, sides 1 | 15 x 5 |  | -4.3 | +10.3 |
| C5, sides 1 | 10 x 2.5 |  | +1.3 | +0.8 |
<!-- end -->

- **C4 is missed as the plan has it.** The plan asked for 1 % and named no cell size. Cells of 5 m and less meet it; on cells 10 m across, as the working mesh has, the steep V (sides 1.0) carries 2.5 % too little. A first draft judged C4 on the fine cells only and called it met.
- C5 has the dam break that the model on one line missed by 17 % (ADR-0037). The formula holds for a wave long against the width, and with sides of
  1.0 the numbers on cells of 10 and 5 m across scatter by up to 10 %, because a depth of 2 m is less than the rise of the ground within a cell. So they show no
  trend, and C5 is weak evidence there.
- C3 was designed again after it first missed: the first heap had upright sides 4 m high, which no friction of that size holds. It then showed a real
  fault, a slow seeping of a held heap, which was mended in the program.
- The time step (0.8 of the sum over both directions) was chosen on these cases and not on the comparison. Halving it moves no arrival by more than 0.1 %.

## 4. Is the answer known, apart from the mesh?

**Straight valleys.** Two other programs have them. The scheme on square cells, the judge for everything else, was set against them first.
Per cent late (+) or early (-) at the last station, against the second program:

<!-- table trust -->
| Valley | Second program, s | Third program, % | Finest mesh, % | Square cells along the grid, 5 and 2.5 m, % | At 31 degrees, 5, 2.5 and 1.25 m, % | Carried on, % |
|---|---|---|---|---|---|---|
| A | 217.1 | -1.1 | 0.0 | -1.5, -0.9 | +3.9, +1.5, +0.5 | 0.0 |
| B | 203.3 | -0.6 | +0.1 | -6.3, -4.5 | +25.5, +9.0, +3.0 | -0.5 |
| C | 203.9 | -0.8 | 0.0 | -2.9, -1.9 | +11.4, +4.1, +1.4 | -0.2 |
| D | 203.4 | -0.4 | -0.1 | -1.5, -0.9 | +20.5, +6.1, +1.7 | -0.1 |
<!-- end -->

On square cells at 31 degrees to the valley that scheme is far too late at 5 m and closes in quickly. Carried on to endlessly small cells it is within
0.5 % of the second program in all four. "Carried on" takes each halving to shrink the change by the share just seen, kept between a quarter and a half. It is an estimate.
**One departure:** the plan said that this scheme is of first order. Plain, it was still 22 % late in valley B on 2.5 m cells, which is useless as a judge, so the speeds were given a limited slope before any bed of section 5 was run.

**Bends and the other shapes:**

<!-- table decided -->
| Bed | Finest mesh, s | Mesh of 8 x 2.5 m, % | Square cells, 5, 2.5 and 1.25 m, % | Carried on, % | Decided |
|---|---|---|---|---|---|
| R200 | 158.1 | -0.1 | +2.6, +0.5, +0.1 | 0.0 | yes |
| R100 | 139.8 | -0.1 | +1.9, +0.4, +0.2 | +0.1 | yes |
| R50 | 132.3 | 0.0 | +0.3, -0.1, -0.1 | -0.1 | yes |
| WIDE | 220.4 | +0.5 | -1.1, -0.9, -0.8 | -0.6 | yes |
| SIDE | 153.3 | 0.0 | +1.7, +0.2, -0.1 | -0.2 | yes |
| BANK | 155.0 | +0.1 | +1.2, +0.8, +0.6 | +0.3 | yes |
| SILL | 130.5 | -0.2 | -1.7, -1.0, -0.5 | 0.0 | yes |
| DROP | 121.5 | -0.2 | -1.8, -1.0, -0.5 | 0.0 | yes |
| POOL | 133.1 | 0.0 | -1.6, -0.9, -0.5 | -0.1 | yes |
<!-- end -->

On every new bed square cells of 1.25 m are within 0.8 % of the finest mesh, before anything is carried on. So the finest mesh is right about these equations on
bends, joins and rises, as far as two programs can show that.
**What the two share, and what would therefore not show:** the equations, the formula of the ground, the reading of arrivals and the author.

## 5. How near is each, and at what cost?

Error of the arrival at the last station, in per cent:

<!-- table errors -->
| Bed | Mesh 60x20 | Mesh 60x10 | Mesh 30x10 | Mesh 30x5 | Mesh 15x5 | v0.7.0, 60 m, four angles | 30 m, four angles | 15 m, two angles | 7.5 m, 31 degrees |
|---|---|---|---|---|---|---|---|---|---|
| A | +2.1 | 0.0 | +0.4 | -0.3 | 0.0 | +4.0 to +57.4 | +9.1 to +30.0 | +8.0 to +12.5 | +12.7 |
| B | +14.8 | +3.5 | +3.8 | +1.0 | +1.3 | -14.8 to +29.1, 2 none | -11.2 to +338.6 | +2.9 to +56.2 | +20.2 |
| C | +4.9 | +1.6 | +1.9 | +0.2 | +0.5 | -11.7 to +20.6, 2 none | +4.8 to +78.1 | +9.3 to +20.4 | +14.9 |
| D | +4.1 | +0.1 | +0.3 | -0.3 | -0.1 | -5.7 to +28.1, 2 none | +2.5 to +69.0 | +8.2 to +15.9 | +13.2 |
| R200 | +3.1 | +1.2 | +0.3 | -0.1 | +0.1 | +4.1 to +69.4 | +3.5 to +13.7 | +8.4 to +9.3 | +7.8 |
| R100 | +7.9 | +5.1 | +2.0 | +1.1 | +0.4 | +25.2 to +123.5 | +14.3 to +17.2 | +9.6 to +10.3 | +7.6 |
| R50 | +12.4 | +10.9 | +4.7 | +3.2 | +1.1 | -5.2 to +42.7 | +10.6 to +17.7 | +11.5 to +12.1 | +9.3 |
| WIDE | +4.3 | +1.4 | +0.1 | -0.2 | +0.6 | -7.8 to +69.9, 2 none | -11.8 to +61.3 | -0.5 to +1.9 | +3.5 |
| SIDE | -0.1 | +2.5 | +1.3 | +0.8 | +0.2 | -3.3 to +31.0 | +5.6 to +8.7 | +7.5 to +8.6 | +7.5 |
| BANK | +0.3 | +2.6 | -0.1 | +0.9 | +1.2 | -3.4 to +88.9 | +0.4 to +9.6 | +6.1 to +6.6 | +6.8 |
| SILL | -2.2 | +0.2 | -0.1 | -0.5 | 0.0 | -8.5 to +113.7 | -2.4 to +17.5 | +6.0 to +9.1 | +7.3 |
| DROP | -2.5 | -0.7 | +0.3 | +0.1 | 0.0 | -6.5 to +97.6 | +0.6 to +18.2 | +7.9 to +8.8 | +6.1 |
| POOL | -0.9 | +1.0 | +0.2 | 0.0 | +0.3 | -5.0 to +162.9 | -0.3 to +19.6 | +7.6 to +10.8 | +9.0 |
<!-- end -->

Over all beds. Errors are the log of the ratio times 100, close to per cent. Cost is set against v0.7.0 at 30 m:

<!-- table summary -->
| Run | Median error | Largest | Median against square cells | Largest | Median, mark of 0.5 m | Wet cells times steps | Steps | Seconds |
|---|---|---|---|---|---|---|---|---|
| Mesh 60x20 m | 3.0 | 13.8 | 3.0 | 13.8 | 4.2 | 0.62 | 0.77 | 0.14 |
| Mesh 60x10 m | 1.4 | 10.3 | 1.6 | 10.4 | 2.4 | 1.86 | 1.28 | 0.51 |
| Mesh 30x10 m | 0.3 | 4.5 | 0.5 | 4.6 | 1.0 | 4.54 | 1.60 | 1.38 |
| Mesh 30x5 m | 0.3 | 3.2 | 0.4 | 3.2 | 0.8 | 14.76 | 2.62 | not timed |
| Mesh 15x5 m | 0.3 | 1.3 | 0.4 | 1.3 | 0.7 | 36.21 | 3.25 | not timed |
| Mesh 8x2.5 m | 0.1 | 0.5 | 0.2 | 1.1 | 0.1 | 265.54 | 6.40 | not timed |
| v0.7.0 60 m | 25.6 | none | 25.6 | none | 28.7 | 0.12 | 0.45 | not timed |
| v0.7.0 30 m | 10.0 | 147.8 | 10.1 | 147.8 | 11.3 | 1.00 | 1.00 | 1.00 |
| v0.7.0 15 m | 8.3 | 44.6 | 8.4 | 44.6 | 9.6 | 8.08 | 2.10 | not timed |
| v0.7.0 7.5 m | 7.6 | 18.4 | 7.5 | 18.4 | 8.3 | 63.54 | 4.30 | not timed |
<!-- end -->

<!-- table equal error -->
| Error over the decided beds | Mesh, and its cost | v0.7.0, and its cost |
|---|---|---|
| median within 5 | 60x20 m at 0.62 | none tried |
| median within 10 | 60x20 m at 0.62 | 15 m at 8.08 |
| largest within 10 | 30x10 m at 4.54 | none tried |
| largest within 20 | 60x20 m at 0.62 | 7.5 m at 63.54 |
<!-- end -->

- **v0.7.0 does not become right with finer cells.** At 31 degrees its median error is 12 at 30 m, 9 at 15 m and 8 at 7.5 m, for 60 times the work. That
  is gap 306 again, now also in bends and with a second judge that is no mesh along the valley.
- v0.7.0's error depends on the angle of the map (table below): at 30 m the median is 5 at 45 degrees, with four beds early, and 17 at 14 degrees, with none early.
  The mesh has next to none. An angle does remain, which the reviewing agent found (section 10b): the scheme limits the slopes of the speed
  in the directions of the map and not of the valley, so turning the map moves an arrival by up to 0.3 points on 30 x 10 m cells and 0.9 on 60 x 20 m.
- A flow of v0.7.0 that had not come by twice the reference time was followed to eight times it. At 30 m all came, the latest at more than four times the right time. At 60 m
  eight of 52 runs still had none; the tables say "none" for these.
- One step of the mesh is two sweeps over its cells and one of v0.7.0 is one, so wet cells times steps are not quite the same unit. Seconds are beside them: processor time to the end of the window, best of
  five, over these short valleys, with v0.7.0 not watched. They are parts of a second on a busy machine and soft.
- v0.7.0 reads its release in the middle of its cells, and at 60 m starts with up to 29 % less than it should. With means over the cell the volume is right and the error no smaller.
- All three programs note an arrival when the mean depth of a cell passes the mark, and put it at the middle of the cell. Long cells therefore read a little early: about 0.8 % for 60 m against 7.5 m in valley A (found by
  the second agent). That flatters the coarse runs of all of them.

<!-- table angles -->
| v0.7.0 | Median error | Largest | Beds on which it is early | Beds with no arrival | Release against the finest mesh, % | Median error with means over the cell |
|---|---|---|---|---|---|---|
| 60 m, 0 degrees | 8.7 | 53.0 | 2 | 0 | -29.3 to +7.3 | 14.6 |
| 60 m, 14 degrees | 75.9 | none | 0 | 4 | -8.6 to +2.7 | not run |
| 60 m, 31 degrees | 29.5 | none | 0 | 4 | -5.0 to +0.8 | 37.8 |
| 60 m, 45 degrees | 6.7 | 32.1 | 10 | 0 | -11.0 to +10.0 | not run |
| 30 m, 0 degrees | 6.9 | 13.6 | 2 | 0 | -7.2 to +3.5 | 8.1 |
| 30 m, 14 degrees | 16.7 | 147.8 | 0 | 0 | -1.1 to +2.9 | not run |
| 30 m, 31 degrees | 12.0 | 134.4 | 0 | 0 | -0.4 to +0.2 | 11.3 |
| 30 m, 45 degrees | 4.7 | 13.8 | 4 | 0 | -0.6 to +7.2 | not run |
| 15 m, 0 degrees | 7.6 | 11.4 | 1 | 0 | -3.0 to +1.8 | not run |
| 15 m, 31 degrees | 9.1 | 44.6 | 0 | 0 | -0.5 to +0.1 | not run |
| 7.5 m, 31 degrees | 7.6 | 18.4 | 0 | 0 | -0.1 to 0.0 | not run |
<!-- end -->

- "Wet cells" are cells deeper than 0.02 m for v0.7.0, and than a thousandth of a millimetre for the mesh. That counts a little against the mesh.

**The limits of the plan, judged on the working mesh of 30 x 10 m named there:**

<!-- table verdict -->
| Limit | Found | Result |
|---|---|---|
| L1 it survives | every shape ran to its end; missed: C4 | **missed** |
| L2 it is right | median 0.3, largest 4.5 | met |
| L3 it is nearer | median 0.3 against 10.0; nearer on 13 of 13 beds | met |
| L4 it is cheaper | 4.5 times the wet cells times steps; over 100 km 25 minutes against 19 | **missed** |
| L5 not its own judge | 9 of 9 new shapes decided | met |
<!-- end -->

**By the rule of the plan "go on" is out**, because L1 and L4 are missed. "Keep it as a judge" asks for L1 and L5. L1 is missed through C4 alone, in the steep V on cells 10 m across, and holds on the cells of 5 m and less
that a judge would use. "Drop it" asks for a failure on a bend, and there is none. So no line of the rule fits exactly. "Judge" is my reading of it, and a person may read it otherwise.

## 6. The coarse mesh, and four valleys held back for it

Cells of 60 x 20 m take less work than v0.7.0 at 30 m on these short valleys (not in wet cells times steps over 100 km, section 9) and are nearer on most beds. That was seen after the results. So four valleys that no program
had run, and limits for them, were written down and pushed first:

<!-- table held -->
| Bed | Finest mesh, s | Square cells, 2.5 and 1.25 m, % | Mesh 60x20, % | Mesh 30x20, % | Mesh 40x15, % | v0.7.0, 30 m, four angles, % | Wet cells times steps of the three meshes, v0.7.0 = 1 |
|---|---|---|---|---|---|---|---|
| H1 | 108.4 | +1.5, +0.5 | +15.7 | +10.0 | +6.1 | +17.8 to +39.8 | 0.8, 1.9, 1.9 |
| H2 | 203.5 | -0.4, -0.1 | +0.2 | -0.2 | -0.7 | +4.9 to +7.2 | 0.6, 1.6, 1.7 |
| H3 | 203.2 | +1.7, +0.5 | +3.3 | +3.2 | +4.3 | +8.3 to +21.7 | 0.7, 1.8, 1.7 |
| H4 | 166.2 | -0.7, -0.4 | +1.4 | +0.9 | -1.5 | -4.6 to +1.9 | 0.6, 1.7, 1.7 |
<!-- end -->

<!-- table held verdict -->
| Limit | Found | Result |
|---|---|---|
| L2 it is right | median 2.3, largest 14.6 | **missed** |
| L3 it is nearer | median 2.3 against 7.5; nearer on 4 of 4 beds | met |
| L4 it is cheaper | 0.65 times the wet cells times steps | met |
<!-- end -->

**The coarse mesh misses its limit in the narrow gorge (H1),** as it does in the steep V (B) and in the sharpest bends (R50). There the
release is 50 to 100 m wide, two to five cells. It is nearer than the median of v0.7.0's four angles on all four, though on H4 only just, and there two of the angles are nearer than the mesh. So the width of a cell has to follow the width of the
valley. No rule for that was tested.

## 7. Each shape: can the method do it at all?

| Shape | Can it? | What to know |
|---|---|---|
| Bends down to a radius of half a valley width | **yes** | At 60 m long cells the chain cuts the bend and R50 is 11 to 12 % late; at 30 m 5 % |
| Gorge to flat and back | **yes** | The same rows run through both, so a gorge needs narrow rows everywhere, or rows that join where it is wide (done here with a hand-set stretch) |
| A side valley that joins | **yes** | Water also turns up the main valley, 7 to 9 % less far than on the finest mesh. One join at a time, each with a line of its own |
| Flow that climbs the outer bank and leaves the valley | **yes, as far as the mesh reaches** | Half of BANK's release ends on the bench, on every mesh within 4 points. Beyond the mesh there is a wall. Flow that leaves altogether is lost to the method |
| A rise, a drop, a pool | **yes** | Within 3 % on every mesh |
| A valley that loops back on itself; flow over a fan or a plain with no line | **no** | The first is refused, and for the second a line has no meaning |

<!-- table shapes -->
| Run | BANK: share of the release on the bench, % | BANK: farthest from the line, m | SIDE: how far up the main valley, m |
|---|---|---|---|
| Finest mesh | 48.6 | 201 | 238 |
| Mesh 60x20 | 52.1 | 190 | 218 |
| Mesh 60x10 | 50.4 | 187 | 218 |
| Mesh 30x10 | 49.8 | 195 | 221 |
| Mesh 30x5 | 49.1 | 196 | 221 |
| Mesh 15x5 | 49.0 | 192 | 219 |
| Square cells, 2.5 m | 48.8 | 201 | 239 |
| Square cells, 1.25 m | 48.6 | 202 | 241 |
| v0.7.0, 30 m, 0 degrees | 52.8 | 190 | 205 |
| v0.7.0, 30 m, 31 degrees | 51.3 | 203 | 194 |
<!-- end -->

In these runs the water reached the outer cells, where the wall could hold it up. In no run of the prototype did mass get lost or need clipping:

<!-- table sides -->
| Group | Run |
|---|---|
| mesh | SIDE 30x5 |
| mesh | SIDE 8x2.5 |
| extra | D line 12 m beside |
| wander | B 60x20 |
<!-- end -->

## 8. What the mesh depends on: the line

The line was given by the formula of the valley. On real ground somebody or something has to draw it. Two trials on all beds:

**A line beside the true one** by 7 or 12 m moves the arrival by at most 2 % where the floor is flat, and makes it 3 to 9 % earlier in B and C, which have no flat floor. In the other runs the lowest line of the valley lies exactly on an edge between two rows, which no drawn line would do. Against the working mesh with the true line:

<!-- table extra -->
| Bed | Mesh 30x10, ground in the middle | Mesh 30x10, half step | Mesh 30x10, line 12 m beside | Mesh 30x10, line 7 m beside | v0.7.0 at 30 m on ground as means, against the reference |
|---|---|---|---|---|---|
| A | 0.0 | 0.0 | -0.8 | -1.0 | +11.9 to +12.2 |
| B | +0.5 | 0.0 | -6.1 | -8.8 | -2.8 to +190.5 |
| C | +0.1 | 0.0 | -2.7 | -3.6 | +10.7 to +35.4 |
| D | 0.0 | -0.1 | -0.7 | -1.0 | +3.3 to +107.8 |
| R200 | +1.5 | 0.0 | 0.0 | -0.3 | +10.5 to +10.7 |
| R100 | +1.4 | +0.1 | -0.3 | -0.3 | +13.4 to +13.6 |
| R50 | +2.6 | +0.1 | -0.3 | -0.5 | +12.9 to +14.6 |
| WIDE | +6.0 | 0.0 | +0.7 | +1.2 | -8.3 to +106.0 |
| SIDE | +0.7 | +0.1 | -0.3 | -0.5 | +4.8 to +5.1 |
| BANK | -2.4 | -0.1 | +2.0 | +1.2 | +3.7 to +5.5 |
| SILL | +1.0 | -0.1 | -0.3 | -0.6 | +2.8 to +5.4 |
| DROP | +4.4 | 0.0 | -0.1 | -0.4 | +2.9 to +8.4 |
| POOL | +1.4 | +0.1 | -0.1 | -0.3 | +6.6 to +7.5 |
<!-- end -->

**A line that wanders** to either side every 350 m, as one drawn by hand or read from coarse heights would. Error against the reference (the 5 m were added after the 10 m were seen):

<!-- table wander -->
| Bed | Mesh 60x20, true line, % | wanders by 5 m | by 10 m | Mesh 30x10, true line, % | wanders by 5 m | by 10 m |
|---|---|---|---|---|---|---|
| A | +2.1 | +4.5 | +7.7 | +0.4 | +0.9 | +2.1 |
| B | +14.8 | +14.7 | +21.6 | +3.8 | +2.4 | +11.4 |
| C | +4.9 | +8.7 | +15.3 | +1.9 | +2.3 | +6.8 |
| D | +4.1 | +6.9 | +15.0 | +0.3 | +3.8 | +8.7 |
| R200 | +3.1 | +5.1 | +9.0 | +0.3 | +1.2 | +2.7 |
| R100 | +7.9 | +9.8 | +12.2 | +2.0 | +3.7 | +4.9 |
| R50 | +12.4 | +13.0 | +16.9 | +4.7 | +4.5 | +6.6 |
| WIDE | +4.3 | +6.3 | +10.5 | +0.1 | +2.7 | +6.0 |
| SIDE | -0.1 | +5.4 | +10.1 | +1.3 | +2.4 | +3.5 |
| BANK | +0.3 | +1.4 | +9.5 | -0.1 | +2.5 | +5.8 |
| SILL | -2.2 | +2.5 | +7.6 | -0.1 | +1.3 | +2.7 |
| DROP | -2.5 | +1.6 | +7.1 | +0.3 | +1.6 | +2.9 |
| POOL | -0.9 | +4.0 | +9.3 | +0.2 | +2.0 | +3.4 |
<!-- end -->

**A wander of 10 m takes most of the gain of the coarse mesh away: it is then 7 to 22 % late, like v0.7.0 on 30 m cells.** On 30 x 10 m cells it
costs 2 to 11 %. The rows then cross the lowest line of the valley, and the floor of a row goes up and down: the same false steps that stop v0.7.0 across its grid, only
smaller. My prediction (under 3 % on floors of 40 m) was wrong. So the mesh does not do away with the fault of the grid. It moves it to the drawing of the line.

## 9. What would 100 km cost?

A made-up valley of 100 km (4,000 m of fall, steep above and nearly level below, floor 60 to 120 m wide, some hundred bends of 120 to 600 m radius, the mesh 600 m wide to each
side), six simulated hours, at low priority on a busy machine. Only the cost was kept and no arrival. v0.7.0 was timed with nobody watching and its wet cells were counted in a second run:

<!-- table long -->
| Release and friction | Run | Cells, thousands | Steps, thousands | Wet cells times steps, 10^9 | Nanoseconds for one | Processor minutes | Load | Reached a side |
|---|---|---|---|---|---|---|---|---|
| 30 million m3, mu 0.005 | mesh 60x10 | 164 | 81 | 2.62 | 664 | 29.0 | 18 | no |
| 30 million m3, mu 0.005 | mesh 60x20 | 82 | 31 | 0.48 | 703 | 5.6 | 19 | no |
| 30 million m3, mu 0.005 | v0.7.0, 60 m | 451 | 14 | 0.03 | 18,433 | 8.4 | 12 | not watched |
| 30 million m3, mu 0.03 | mesh 30x10 | 327 | 71 | 2.56 | 583 | 24.9 | 12 | no |
| 30 million m3, mu 0.03 | mesh 60x10 | 164 | 78 | 1.49 | 659 | 16.3 | 14 | no |
| 30 million m3, mu 0.03 | mesh 60x20 | 82 | 35 | 0.33 | 669 | 3.7 | 18 | no |
| 30 million m3, mu 0.03 | v0.7.0, 30 m | 1,802 | 31 | 0.12 | 9,571 | 19.4 | 10 | not watched |
| 30 million m3, mu 0.03 | v0.7.0, 60 m | 451 | 15 | 0.02 | 7,675 | 2.1 | 16 | not watched |
| 5 million m3, mu 0.005 | mesh 60x10 | 164 | 26 | 0.32 | 822 | 4.4 | 9 | no |
| 5 million m3, mu 0.005 | mesh 60x20 | 82 | 17 | 0.10 | 1,016 | 1.7 | 13 | no |
| 5 million m3, mu 0.005 | v0.7.0, 60 m | 451 | 9 | 0.01 | 17,610 | 3.5 | 13 | not watched |
<!-- end -->

- **As a range: 2 to 6 minutes on cells of 60 x 20 m, 4 to 29 on 60 x 10 m, and about 7 to 45 on 30 x 10 m.** For 30 x 10 m only one case was measured, at 25 minutes. The rest is scaled by the ratio of seconds between the two finer meshes in that case.
- v0.7.0 at 30 m was run on one case: 19 minutes. So the working mesh is dearer there too, by a quarter, which is no more than such a shared clock can be off. The coarse mesh is five times cheaper than v0.7.0 at 30 m, and dearer than it at 60 m in one case of three.
- For each wet cell and step v0.7.0 spends some 10 to 30 times the time of the mesh here. Its window is one box round all wet cells, and a winding valley fills little of a box. That is how the program keeps its books and not what its scheme must cost. A v0.7.0 that
  kept a list of wet cells would be far cheaper. **So seconds flatter the mesh on a long valley.** In wet cells times steps the working mesh takes 21 times more than v0.7.0 at 30 m there, and the coarse mesh, cheaper on the short valleys, 2.7 times more. Why the ratio grows with the length was not looked into.
- Each figure is one run. The load of the machine stands beside it. Water reached no side of the mesh in these runs.
- **Left out of the cost:** entrainment, the recording an ensemble needs, and the time to read real heights onto the mesh. Building the mesh is not in the table: 1 to 4 minutes, once for a valley.

**What is missing before it could run on real ground.** None of this was tried.

1. **Who draws the line?** Nobody yet. ADR-0037 found a line from smooth made-up heights at little cost. By section 8 it would have to lie within about 5 m and not wander, which is a sixth
   of a cell of the 30 m heights there are. Real heights have pits, trees, bridges and water for ground.
2. **How do heights get onto the mesh?** The mean over each cell, read at many places in it. Cells 10 or 20 m across ask for more than heights every 30 m hold:
   what lies between them has to be drawn, and no safe way is known (gap 268). A narrow gorge that the heights do not show is not there on the mesh either.
3. **Where do bends and sides overlap?** Within one line they do not, or the mesh is refused. Two limbs of a loop, or two side valleys that join at one place, would.
4. **How wide should the mesh be?** Set by hand here. A flow that reaches its side meets a wall. A run has to report that (the prototype does), and then be made again wider.
5. **Width of the rows.** It should follow the valley. By hand here.
6. **The release.** A failure high on a side does not start along a valley line. That part needs a grid as now, and a hand-over that nobody has built.
7. **Entrainment, the recorder of an ensemble, maps of depth, the rules for a flow at rest, a compiled step checked against a plain one:** all there in v0.7.0 and not in the prototype.

## 10. What a second agent found

One fresh agent of another model (Claude Fable) was given the plan, the changes and the rules, and asked to refute them. **What stood:** a bend of its own design, run with its own first-order program, agrees with the prototype within 1 %; eight
cases with other frictions, falls and releases, in all of which the mesh of 60 x 20 m was nearer than the median of v0.7.0 at 30 m, though 13 % late in one; eight recorded runs and parts of four checks repeated to the last digit. None of its own runs is in the record. **What it
found, all put right or said here:**

1. "Never" for v0.7.0 meant "not by twice the reference time". Nine of the 17 such runs arrived when followed longer; all at 30 m did.
2. C4 had been judged on fine cells only, against the plan, and was not listed as a departure. It is missed (section 3).
3. A valley that turns back on itself was meshed twice over without a word, though this page said it was "not built". It is refused now, and a test holds that.
4. In the first runs over 100 km the flow stood against the side of the mesh, and the clock of v0.7.0 counted some 25 % that the watching program caused. Both runs were thrown away and made again, wider and unwatched.
5. Wet cells times steps are not the same unit for both programs. Seconds were added.
6. v0.7.0 at 60 m began with up to 29 % less volume. Runs with means were added, and the table of angles.
7. Sentences that said more than the record: on angles, on finer cells, on H4, on the line drawn beside. Put right. The test of the tables and the decision record did not exist yet when it looked.
8. Arrivals are read early by long cells. Said in section 5.
9. Runs that touched a side were not named. Listed in section 7.

It did not check the corrections, the runs over 100 km, or the counts of random trials in section 2.

## 10b. What the reviewing agent found

The agent that reviewed the pull request tried the prototype against laws that hold on any mesh, on a winding valley of its own with an uneven floor.
None of its runs is in the record. Water at rest, mass, moving the map by 3,000 km and making everything larger or smaller (with the time by the
root of it) all held, the last but for the two thin-film depths that the program fixes in metres. **Turning the map did not:** the meshes were the same to 1e-8 m, and the flows were not after three steps.

The cause is in `_rates`: the slopes of the speed are limited for its two parts in the directions of the map. With the two parts taken along and across
the valley, nothing depends on the angle any more. On the 13 valleys here, each mesh turned as a whole by 14, 31, 45 and 120 degrees, the arrival at the last
station moved by at most 0.3 points on 30 x 10 m cells and 0.9 on 60 x 20 m (the sharp bends and the side valley), and by nothing or under 0.3 on the rest. **No limit
and no conclusion changes.** The scheme was left as it is, since a change would mean making every record again; whoever goes on with the prototype should
make this change first. A test holds the size of the effect. The runs that were not turned gave the record's errors on all 13 valleys at both sizes.

## 11. Predictions, and what departs from the plan

| | Predicted | Found |
|---|---|---|
| P1 | rest and mass hold everywhere | right, after the join of the side valley was mended |
| P2 | working mesh 1 to 6 % late on straight valleys and wide bends, over 10 % on WIDE | mostly better (0 to 5 %); wrong on WIDE (0.1 %) |
| P3 | v0.7.0 at 30 m 10 to 40 % late on bends, angles matter little there | late by 4 to 18 % on the bends; the angle matters less there than in straight valleys |
| P4 | the working mesh 1.5 to 3 times cheaper | **wrong**: 4.5 times dearer in wet cells times steps, 1.4 times in seconds on short valleys, 1.3 times over 100 km |
| P5 | the references part most on R50 | wrong: on WIDE, by 0.8 % |
| P6 | no better than squares once the flow is on the bench | wrong: 0 to 3 % on BANK, v0.7.0 0 to 10 % |
| P7 | the side valley works, a few per cent off | right |
| P8 | 2 to 20 minutes for 100 km | right for 60 x 20 m (2 to 6); 60 x 10 m took up to 29 and the working mesh 25 |
| P9 | go on, but not yet on real ground | wrong |

**Departures.** C4 judged on fine cells only, put right (section 3). Limited slopes in the square-cell scheme (section 4). Extra runs after the results: the held-back valleys, the wander, each
marked. The mesh of 60 x 20 m on the beds of section 3, v0.7.0 with means, the seconds, and the longer look at late runs are not in the plan. The mark of C5 (3 %) was set after the plan. Largest step from check cases. The plan asked for how high the flow stands on the bank; what was kept is how much water is on the bench and how far from the line.
Square cells of 1.25 m were run on all nine beds. The cells of 8 x 2.5 m and the finest, 4 x 1.25 m, are two sizes and not one.

**How it was run.** The kept runs took 3.6 processor hours; runs thrown away come on top and were not added up. At most two processes were planned. For a few minutes there were three, and small tests ran beside two long runs. The load of the machine was often above 14, so seconds are soft.

## 12. Recommendation

**Keep the mesh as a judge.** Use the fine mesh to say what the right answer of the equations is in made-up winding valleys, for v0.7.0 and for any candidate after it. Do not build it into a forecast.

If the owner wants to go further, one question comes before all others and needs no real ground: **can a program draw the line of a winding made-up valley within a few metres, from heights sampled every 30 m with the noise of the real ones?** If not, the mesh should be dropped as
a solver, because a wandering line brings the error of the grid back. Whether to ask it is the owner's decision (ADR-0058).
