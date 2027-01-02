# Valleys with sides: the tables

Written by `scripts/runout_valley_reference_report.py` from
`valley_reference_v0.7.0.json` and `valley_reference_checks.json`; do not edit it by
hand. What the tables mean, and what they do not show, is in
[`VALLEY_REFERENCE.md`](VALLEY_REFERENCE.md).

> **Every bed is made up.** Nothing was run on real ground or on any bed of the Langtang corridor,
> and no Langtang arrival or reach was read or written. The solver is `serac-swe-voellmy`
> v0.7.0, as it ships. "Reference" is a second program by an AI agent,
> `serac.models.runout.valley_reference`, which nothing uses. **No person has reviewed the
> programs, the records or this page.** It is **NOT r.avaflow**. The stored ensemble is from solver
> v0.2.0 and plays no part here.

Times are seconds on these made-up valleys. Per cent is against the reference named in the
heading; minus is early. "none" means that nothing came within the window of the run.

## 1. The reference on its own three meshes

Arrival (depth 0.02 m) at the four stations on the coarse, middle and fine mesh. "Moves" is the change from the middle to the fine mesh, the largest of the four stations. "Order" is what the three meshes give at the last station; "left" is how far the arrival on an endless mesh would then be from the fine one. A dash for the order means that the change was below 0.05 % (then "left" is that change) or that the three did not close in on a value (then "left" is "no order"). "All three within" is the largest distance between any two of the three meshes at the three stations from 2,700 m on. The last column is condition 2 of the plan's section 5 by its letter: the arrival moves by less than 1 % at every station, and the three meshes give an order at every station that leaves less than 2 %. It is judged as written and not relaxed.

| Valley | Form | Cells across, m | Coarse | Middle | Fine | Moves, % | Order | Left, % | All three within, % | Mass error | Clipped, m3 | Touched a side | Condition 2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | ground | 4, 2, 1 | 33.2, 94.3, 155.1, 217.0 | 33.4, 94.5, 155.3, 217.0 | 33.5, 94.6, 155.4, 217.1 | 0.39 | - | no order | 0.29 | 2e-16 | 0 | no | **no order**: moves met |
| A | surface | 4, 2, 1 | 32.5, 91.2, 149.2, 208.2 | 32.6, 91.4, 149.4, 208.2 | 32.8, 91.5, 149.6, 208.3 | 0.44 | - | no order | 0.31 | 2e-16 | 0 | no | **no order**: moves met |
| B | ground | 2, 1, 0.5 | 29.7, 86.5, 145.3, 203.6 | 29.7, 86.3, 145.1, 203.3 | 29.7, 86.3, 145.1, 203.3 | 0.07 | - | -0.01 | 0.22 | 4e-16 | 0 | no | **no order**: moves met |
| B | surface | 2, 1, 0.5 | 24.7, 68.6, 112.0, 154.1 | 24.7, 68.5, 112.0, 154.0 | 24.8, 68.6, 112.0, 154.0 | 0.23 | - | +0.02 | 0.07 | 4e-16 | 0 | no | **no order**: moves met |
| C | ground | 3, 1.5, 0.75 | 30.4, 87.7, 145.9, 204.0 | 30.5, 87.7, 145.9, 203.9 | 30.5, 87.7, 145.9, 203.9 | 0.02 | - | -0.01 | 0.09 | 3e-16 | 0 | no | **no order**: moves met |
| C | surface | 3, 1.5, 0.75 | 27.9, 78.4, 128.6, 178.0 | 28.1, 78.5, 128.6, 177.9 | 28.1, 78.5, 128.6, 178.0 | 0.16 | - | +0.01 | 0.13 | 5e-16 | 0 | no | **no order**: moves met |
| D | ground | 2, 1, 0.5 | 37.3, 94.6, 147.4, 202.8 | 37.6, 94.9, 147.8, 203.3 | 37.7, 95.0, 147.9, 203.4 | 0.20 | 2.1 | +0.02 | 0.42 | 0e+00 | 0 | no | met |
| D | surface | 2, 1, 0.5 | 35.7, 88.2, 135.6, 185.6 | 35.9, 88.2, 135.5, 185.4 | 36.0, 88.3, 135.6, 185.4 | 0.26 | - | +0.03 | 0.16 | 3e-16 | 0 | no | **no order**: moves met |
| E | ground | 4, 2, 1 | 34.1, 96.5, 159.4, 223.7 | 34.3, 96.7, 159.6, 223.7 | 34.4, 96.8, 159.8, 223.9 | 0.35 | - | no order | 0.33 | 1e-16 | 0 | no | **no order**: moves met |
| E | surface | 4, 2, 1 | 33.3, 93.3, 153.3, 214.4 | 33.5, 93.4, 153.5, 214.4 | 33.6, 93.6, 153.6, 214.5 | 0.46 | - | no order | 0.36 | 4e-16 | 0 | no | **no order**: moves met |
| F | ground | 2, 1, 0.5 | 30.5, 88.5, 149.2, 209.7 | 30.4, 88.3, 149.0, 209.4 | 30.5, 88.3, 149.0, 209.4 | 0.07 | - | -0.01 | 0.20 | 2e-16 | 0 | no | **no order**: moves met |
| F | surface | 2, 1, 0.5 | 25.3, 69.9, 114.6, 158.0 | 25.3, 69.9, 114.6, 157.9 | 25.4, 70.0, 114.6, 157.9 | 0.25 | - | +0.02 | 0.07 | 2e-16 | 0 | no | **no order**: moves met |
| G | ground | 3, 1.5, 0.75 | 30.4, 84.0, 137.5, 192.6 | 30.5, 84.0, 137.5, 192.5 | 30.5, 84.0, 137.5, 192.4 | 0.02 | - | -0.01 | 0.08 | 0e+00 | 0 | no | **no order**: moves met |
| G | surface | 3, 1.5, 0.75 | 27.9, 75.5, 122.0, 169.2 | 28.1, 75.5, 122.0, 169.2 | 28.1, 75.6, 122.0, 169.2 | 0.16 | - | +0.01 | 0.12 | 2e-16 | 0 | no | **no order**: moves met |
| H | ground | 3, 1.5, 0.75 | 30.4, 88.4, 147.2, 206.3 | 30.5, 88.3, 147.0, 205.9 | 30.5, 88.3, 147.0, 205.9 | 0.03 | - | -0.03 | 0.19 | 0e+00 | 0 | no | **no order**: moves met |
| H | surface | 3, 1.5, 0.75 | 27.9, 79.0, 129.4, 179.4 | 28.1, 79.0, 129.4, 179.2 | 28.1, 79.0, 129.4, 179.2 | 0.16 | - | -0.01 | 0.12 | 2e-16 | 0 | no | **no order**: moves met |

Condition 2 met by its letter: D `ground`. Not met: A `ground`, A `surface`, B `ground`, B `surface`, C `ground`, C `surface`, D `surface`, E `ground`, E `surface`, F `ground`, F `surface`, G `ground`, G `surface`, H `ground`, H `surface`.

## 2. The factor on gravity, and the friction on a side, both by the reference

`ground` is what the solver means to solve. `surface` has the drive that the derivation of ADR-0042 holds right and the friction of v0.7.0, which is weaker on a side. `surface, side friction` has the same drive and the friction by the area of ground that the same derivation asks for, which is stronger on a side; it was added after the first runs, on the coarse and the middle mesh only, and is a control and not a reference. Which friction holds is open (gap 273). Per cent of the `ground` arrival on the same mesh, at the four stations; minus is earlier than `ground`.

| Valley | What | `ground`, s at the last station, fine mesh | `surface`, fine mesh, % | `valley`, middle mesh, % | `surface, side friction`, middle mesh, % |
|---|---|---|---|---|---|
| A | V, sides 0.3, fall 5 % | 217.1 | -2.3, -3.3, -3.8, -4.1 | -2.7, -3.4, -3.8, -4.1 | -0.2, +0.6, +1.1, +1.7 |
| B | V, sides 1.0, fall 5 % | 203.3 | -16.5, -20.5, -22.8, -24.2 | -18.1, -21.0, -23.0, -24.3 | -3.1, +5.0, +11.7, +18.5 |
| C | V, sides 0.6, fall 5 % | 203.9 | -7.9, -10.5, -11.8, -12.7 | -8.9, -10.7, -11.9, -12.8 | -1.3, +1.8, +3.9, +6.2 |
| D | gorge, floor 20 m wide, sides 1.0, fall 6 % | 203.4 | -4.5, -7.0, -8.3, -8.9 | -5.1, -7.2, -8.3, -8.9 | -0.7, +1.1, +2.4, +3.8 |
| E | V, sides 0.3, fall 5 %, bends of 60 m | 223.9 | -2.3, -3.3, -3.9, -4.2 | -2.8, -3.5, -4.0, -4.3 | -0.2, +0.6, +1.2, +1.8 |
| F | V, sides 1.0, fall 5 %, bends of 60 m | 209.4 | -16.7, -20.8, -23.1, -24.6 | -18.4, -21.4, -23.5, -24.9 | -2.9, +5.7, +13.0, +20.4 |
| G | V, sides 0.6, fall 5 %, a ramp of 30 m in 100 m | 192.4 | -7.9, -10.0, -11.2, -12.1 | -8.9, -10.4, -11.4, -12.2 | -1.3, +1.4, +3.5, +5.6 |
| H | V, sides 0.6, fall 5 %, a sill of 8 m | 205.9 | -7.9, -10.5, -12.0, -13.0 | -8.9, -10.8, -12.1, -13.1 | -1.3, +2.1, +4.6, +7.3 |

**The solver along the grid against each of the three, at the last station.** Per cent; the three entries are against `ground` (fine mesh), `surface` (fine mesh) and `surface, side friction` (middle mesh). Where the first is plus and the last is minus, whether the solver is late or early depends on the friction on a side, which is open.

| Valley | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|
| A | +22.1, +27.3, +20.2 | +13.0, +17.8, +11.2 | +8.8, +13.4, +7.1 | +6.3, +10.8, +4.6 | +4.4, +8.8, +2.8 |
| B | +90.9, +151.9, +61.1 | +15.1, +51.8, -2.9 | +3.5, +36.6, -12.7 | +4.4, +37.8, -11.9 | +3.7, +36.8, -12.5 |
| C | +42.5, +63.2, +34.1 | +10.2, +26.3, +3.8 | +11.0, +27.2, +4.5 | +7.5, +23.1, +1.2 | +5.8, +21.2, -0.4 |
| D | none, none, none | +9.3, +20.0, +5.4 | +6.9, +17.3, +3.1 | +7.6, +18.0, +3.7 | +5.5, +15.8, +1.7 |
| E | +41.8, +48.0, +39.5 | +21.1, +26.3, +19.0 | +14.2, +19.2, +12.3 | +9.4, +14.2, +7.6 | +6.0, +10.6, +4.2 |
| F | none, none, none | +99.9, +165.0, +66.0 | +29.2, +71.4, +7.3 | +18.9, +57.6, -1.3 | +13.4, +50.3, -5.9 |
| G | +45.9, +66.0, +38.2 | +17.0, +33.1, +10.9 | +14.6, +30.3, +8.5 | +8.3, +23.2, +2.6 | +6.0, +20.5, +0.4 |
| H | +47.5, +69.4, +37.4 | +13.3, +30.2, +5.6 | +13.0, +29.9, +5.4 | +8.9, +25.2, +1.5 | +6.8, +22.7, -0.5 |

## 3. The cells: the solver along the grid against `ground`

Both solve the same equations here, so this is the solver's own numerical error. Per cent of the reference (`ground`, fine mesh) at the four stations. The rows "second program, square cells" are the reference's own scheme on square cells as coarse as the solver's, with the valley line on cell edges as the solver has it at this angle: what a plain scheme loses on such cells.

| Valley | Program | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|---|
| A | solver v0.7.0 | +31.0, +20.5, +19.6, +22.1 | +16.4, +11.7, +12.0, +13.0 | +10.2, +7.4, +7.4, +8.8 | +6.9, +5.5, +5.4, +6.3 | +4.4, +4.0, +3.9, +4.4 |
| A | second program, square cells |  | +13.7, +6.1, +4.6, +4.9 | +3.9, +2.4, +1.6, +1.6 | +1.2, +0.7, +0.4, +0.4 |  |
| A | the same with plain HLL |  | +14.2, +7.2, +6.4, +7.5 | +5.8, +5.1, +4.8, +5.2 | +3.3, +2.9, +2.3, +2.5 |  |
| A | the same with constant velocities only |  | +18.6, +6.9, +5.0, +5.3 | +7.3, +2.4, +1.6, +1.8 | +2.5, +0.7, +0.5, +0.7 |  |
| A | the same with plain HLL and constant velocities |  | +20.1, +8.8, +7.4, +8.3 | +10.3, +6.1, +5.8, +6.7 | +6.2, +5.1, +5.1, +5.9 |  |
| A | volume of the release on the solver's cells, of the true | 96 % | 97 % | 100 % | 100 % | 100 % |
| B | solver v0.7.0 | +123.2, +91.7, +86.7, +90.9 | +29.3, +16.6, +12.6, +15.1 | +8.8, +3.6, +2.6, +3.5 | +5.2, +3.4, +3.2, +4.4 | +2.8, +2.7, +2.7, +3.7 |
| B | second program, square cells |  | +55.9, +39.5, +34.0, +37.1 | +18.8, +10.4, +6.8, +6.3 | +6.5, +4.8, +3.3, +2.9 |  |
| B | the same with plain HLL |  | +55.9, +39.5, +34.0, +37.1 | +19.1, +11.4, +8.2, +8.6 | +8.0, +7.5, +6.9, +7.5 |  |
| B | the same with constant velocities only |  | +59.9, +39.9, +34.9, +37.6 | +22.9, +11.1, +6.9, +6.7 | +9.3, +4.8, +3.3, +3.2 |  |
| B | the same with plain HLL and constant velocities |  | +59.9, +39.9, +34.9, +37.6 | +23.2, +12.4, +8.8, +9.3 | +11.7, +8.0, +7.2, +8.1 |  |
| B | volume of the release on the solver's cells, of the true | 57 % | 96 % | 98 % | 100 % | 100 % |
| C | solver v0.7.0 | +60.8, +43.0, +39.4, +42.5 | +23.9, +12.3, +9.1, +10.2 | +15.1, +10.5, +9.6, +11.0 | +8.2, +6.4, +6.2, +7.5 | +5.5, +5.1, +5.0, +5.8 |
| C | second program, square cells |  | +47.1, +31.4, +27.3, +30.4 | +11.4, +6.1, +4.7, +4.5 | +3.6, +2.3, +1.5, +1.4 |  |
| C | the same with plain HLL |  | +47.1, +31.4, +27.3, +30.4 | +12.1, +7.7, +7.3, +8.1 | +5.5, +5.7, +5.5, +5.8 |  |
| C | the same with constant velocities only |  | +50.0, +31.8, +28.2, +30.8 | +15.3, +6.4, +4.6, +4.8 | +5.3, +2.4, +1.5, +1.7 |  |
| C | the same with plain HLL and constant velocities |  | +50.0, +31.8, +28.2, +30.8 | +16.8, +8.8, +7.7, +8.6 | +8.6, +6.6, +6.4, +7.3 |  |
| C | volume of the release on the solver's cells, of the true | 98 % | 95 % | 99 % | 100 % | 100 % |
| D | solver v0.7.0 | none, none, none, none | +12.8, +7.1, +7.6, +9.3 | -1.4, +2.7, +6.1, +6.9 | +4.4, +4.8, +6.1, +7.6 | +2.8, +3.8, +4.7, +5.5 |
| D | second program, square cells |  | +26.1, +18.4, +18.2, +20.2 | -0.9, -3.6, -4.8, -5.7 | +0.5, -0.2, +0.1, -0.0 |  |
| D | the same with plain HLL |  | +26.1, +18.4, +18.2, +20.2 | -0.5, -2.7, -3.3, -3.9 | +1.8, +1.7, +3.2, +3.4 |  |
| D | the same with constant velocities only |  | +27.8, +18.6, +19.0, +20.6 | +0.6, -3.4, -4.5, -5.4 | +1.1, -0.2, +0.3, +0.2 |  |
| D | the same with plain HLL and constant velocities |  | +27.8, +18.6, +19.0, +20.6 | +1.2, -2.2, -2.5, -3.1 | +3.0, +2.1, +3.6, +3.9 |  |
| D | volume of the release on the solver's cells, of the true | 0 % | 111 % | 104 % | 101 % | 100 % |
| E | solver v0.7.0 | +25.6, +25.0, +33.5, +41.8 | +20.4, +15.8, +17.6, +21.1 | +12.4, +10.5, +11.4, +14.2 | +8.0, +7.1, +7.7, +9.4 | +5.5, +4.9, +5.1, +6.0 |
| E | second program, square cells |  | +13.0, +6.1, +4.4, +5.0 | +3.9, +2.2, +1.4, +1.5 | +1.1, +0.6, +0.3, +0.4 |  |
| E | volume of the release on the solver's cells, of the true | 100 % | 99 % | 100 % | 100 % | 100 % |
| F | solver v0.7.0 | +893.0, none, none, none | +44.7, +44.1, +61.6, +99.9 | +26.3, +21.7, +22.2, +29.2 | +15.4, +13.8, +14.4, +18.9 | +9.4, +9.5, +10.4, +13.4 |
| F | second program, square cells |  | +55.3, +39.9, +34.0, +37.4 | +18.7, +10.4, +6.9, +6.5 | +6.6, +4.7, +3.3, +2.9 |  |
| F | volume of the release on the solver's cells, of the true | 86 % | 98 % | 100 % | 100 % | 100 % |
| G | solver v0.7.0 | +60.8, +44.8, +42.0, +45.9 | +23.9, +15.9, +15.7, +17.0 | +15.1, +13.7, +13.6, +14.6 | +8.2, +8.0, +7.3, +8.3 | +5.5, +5.4, +5.3, +6.0 |
| G | second program, square cells |  | +47.1, +32.5, +27.6, +31.4 | +11.4, +6.1, +4.7, +4.9 | +3.6, +2.0, +1.7, +1.4 |  |
| G | volume of the release on the solver's cells, of the true | 98 % | 95 % | 99 % | 100 % | 100 % |
| H | solver v0.7.0 | +60.8, +45.7, +42.5, +47.5 | +23.9, +12.4, +10.5, +13.3 | +15.1, +11.8, +11.3, +13.0 | +8.2, +6.9, +6.9, +8.9 | +5.5, +5.1, +5.4, +6.8 |
| H | second program, square cells |  | +47.1, +32.5, +31.3, +37.2 | +11.4, +6.4, +5.1, +5.2 | +3.6, +2.2, +1.7, +1.6 |  |
| H | volume of the release on the solver's cells, of the true | 98 % | 95 % | 99 % | 100 % | 100 % |

**The second program on its own meshes, with the momentum treated in other ways.** Arrival at the last station against the second program as it is on its fine mesh, per cent. Plain HLL averages the momentum along a face, where the program as it is carries it with the mass that crosses; constant velocities are velocities without slopes in a cell. `solver.py` has both. Diagnostics, added after the first runs; the column "constant velocities only" was asked for by the second agent.

| Valley | Cells across, m | As it is | plain HLL | constant velocities only | plain HLL and constant velocities |
|---|---|---|---|---|---|
| A | 4 | -0.0 | +0.6 | +0.2 | +4.9 |
| A | 2 | -0.1 | +0.2 | +0.1 | +3.5 |
| A | 1 | +0.0 |  |  | +2.3 |
| B | 2 | +0.2 | +2.3 | +0.5 | +7.1 |
| B | 1 | +0.0 | +0.6 | +0.2 | +6.0 |
| B | 0.5 | +0.0 |  |  | +4.7 |
| C | 3 | +0.1 | +1.7 | +0.4 | +6.5 |
| C | 1.5 | +0.0 | +0.5 | +0.2 | +5.3 |
| C | 0.75 | +0.0 |  |  | +3.9 |
| D | 2 | -0.3 | +0.5 | -0.1 | +4.1 |
| D | 1 | -0.1 | +0.1 | +0.1 | +3.5 |
| D | 0.5 | +0.0 |  |  | +2.5 |

**The solver against a closed answer, with no second program.** The plan's case T6: flow 20 m deep in a V that falls by 5 %, the same all along, 60 s from half its steady speed, where each column has an exact solution. Added after the second agent ran it. The second program is within 0.2 % on this case.

| Sides | Cells, m | Wet cells across | Section on these cells / true | Discharge / exact | Speed of the deepest cell / exact for its depth |
|---|---|---|---|---|---|
| 0.3 | 15 | 8 | 0.990 | 0.944 | 0.843 |
| 0.3 | 7.5 | 18 | 1.000 | 0.964 | 0.847 |
| 0.3 | 3.75 | 36 | 1.000 | 0.960 | 0.858 |
| 0.6 | 15 | 4 | 0.990 | 0.847 | 0.994 |
| 0.6 | 7.5 | 8 | 0.990 | 0.941 | 0.873 |
| 0.6 | 3.75 | 18 | 1.000 | 0.960 | 0.834 |
| 1 | 15 | 2 | 0.938 | 1.066 | 1.148 |
| 1 | 7.5 | 6 | 0.984 | 0.984 | 1.046 |
| 1 | 3.75 | 10 | 0.996 | 0.988 | 0.847 |

## 4. The angle: the solver across the grid against itself along the grid

Same cells, same solver; per cent of its own arrival along the grid, the smallest and largest of the four stations. "none" counts stations that the flow did not reach within the window though it did along the grid.

| Valley | Cells | 14 degrees | 31 degrees | 45 degrees |
|---|---|---|---|---|
| A | 60 m | +9.2 to +38.1 | -11.2 to +30.2 | -40.4 to -16.5 |
| A | 30 m | +6.2 to +13.6 | -1.2 to +5.0 | -15.2 to -2.7 |
| A | 15 m | +3.5 to +9.5 | +3.5 to +4.1 | +7.7 to +9.6 |
| A | 7.5 m | +1.0 to +5.3 | +6.0 to +8.6 | +6.8 to +8.5 |
| B | 60 m | none | none | -69.6 to -57.1 |
| B | 30 m | +35.3 to +118.2 (1 none) | +74.4 to +181.4 (2 none) | -38.0 to -22.2 |
| B | 15 m | +28.7 to +46.6 | +22.1 to +48.9 | -1.8 to +5.1 |
| B | 7.5 m | +15.1 to +26.0 | +12.7 to +15.5 | +16.3 to +18.5 |
| C | 60 m | +30.9 (3 none) | +74.3 to +297.7 (2 none) | -53.2 to -39.4 |
| C | 30 m | +21.5 to +59.3 | +20.0 to +65.0 | -27.2 to -4.4 |
| C | 15 m | +9.4 to +18.5 | +8.1 to +9.3 | +1.4 to +4.5 |
| C | 7.5 m | +6.0 to +14.7 | +6.7 to +10.0 | +11.8 to +13.3 |
| D | 60 m | none | none | none |
| D | 30 m | +25.2 to +50.2 | -5.4 to +23.2 | -23.6 to +0.9 |
| D | 15 m | +12.8 to +19.3 | +4.6 to +7.8 | -0.2 to +3.8 |
| D | 7.5 m | +3.9 to +10.6 | +2.8 to +5.1 | +6.9 to +9.8 |
| E | 60 m | +4.2 to +28.2 | -23.7 to +17.8 | -11.7 to -6.8 |
| E | 30 m | +0.5 to +5.8 | -18.1 to -0.6 | -10.0 to -6.6 |
| E | 15 m | +1.7 to +4.3 | +2.7 to +5.0 | -3.5 to +1.7 |
| E | 7.5 m | +0.2 to +4.5 | +4.0 to +7.6 | +3.7 to +6.8 |
| F | 60 m | none | none | -37.3 |
| F | 30 m | +9.5 to +46.0 (1 none) | -18.7 to +62.1 (1 none) | +20.1 to +91.2 (1 none) |
| F | 15 m | +3.8 to +13.1 | -12.4 to +9.8 | -3.7 to +14.8 |
| F | 7.5 m | +4.2 to +8.9 | +6.0 to +8.0 | -1.6 to +2.6 |
| G | 60 m | +30.9 (3 none) | +74.3 to +256.5 (2 none) | -53.2 to -36.6 |
| G | 30 m | +20.9 to +54.2 | +20.0 to +56.2 | -27.2 to -5.5 |
| G | 15 m | +9.4 to +17.2 | +5.3 to +9.2 | +1.4 to +4.1 |
| G | 7.5 m | +6.0 to +13.3 | +7.1 to +10.0 | +11.7 to +13.3 |
| H | 60 m | +30.9 (3 none) | +74.3 to +195.2 (2 none) | -53.2 to -40.8 |
| H | 30 m | +21.5 to +65.4 | +20.0 to +69.2 | -27.2 to -5.9 |
| H | 15 m | +9.4 to +20.2 | +6.9 to +11.4 | +1.4 to +2.8 |
| H | 7.5 m | +6.0 to +16.3 | +7.4 to +10.0 | +11.8 to +13.3 |

## 5. Cells and angle together: the solver against `ground`

The solver's whole numerical error against its own equations: per cent of the reference (`ground`, fine mesh), the smallest and largest of the four stations.

| Valley | Cells | 0 degrees | 14 degrees | 31 degrees | 45 degrees |
|---|---|---|---|---|---|
| A | 60 m | +19.6 to +31.0 | +43.1 to +68.6 | +16.4 to +59.0 | -21.9 to +2.0 |
| A | 30 m | +11.7 to +16.4 | +21.4 to +28.4 | +15.0 to +18.7 | -1.3 to +9.7 |
| A | 15 m | +7.4 to +10.2 | +13.7 to +19.1 | +11.5 to +14.1 | +17.0 to +18.9 |
| A | 7.5 m | +5.4 to +6.9 | +8.0 to +12.0 | +11.7 to +16.1 | +12.6 to +16.0 |
| A | 3.75 m | +3.9 to +4.4 |  |  |  |
| B | 60 m | +86.7 to +123.2 | none | none | -32.3 to -18.1 |
| B | 30 m | +12.6 to +29.3 | +75.0 to +145.7 (1 none) | +125.6 to +228.0 (2 none) | -19.8 to -10.5 |
| B | 15 m | +2.6 to +8.8 | +35.9 to +51.7 | +26.5 to +54.1 | +6.9 to +8.7 |
| B | 7.5 m | +3.2 to +5.2 | +21.1 to +31.6 | +16.3 to +21.5 | +20.7 to +24.7 |
| B | 3.75 m | +2.7 to +3.7 |  |  |  |
| C | 60 m | +39.4 to +60.8 | +110.5 (3 none) | +180.3 to +468.6 (2 none) | -24.8 to -13.7 |
| C | 30 m | +9.1 to +23.9 | +47.7 to +75.6 | +43.6 to +81.9 | -9.8 to +5.4 |
| C | 15 m | +9.6 to +15.1 | +24.7 to +31.6 | +18.9 to +25.7 | +14.5 to +16.7 |
| C | 7.5 m | +6.2 to +8.2 | +14.8 to +23.3 | +13.3 to +19.1 | +18.7 to +22.6 |
| C | 3.75 m | +5.0 to +5.8 |  |  |  |
| D | 60 m | none | none | none | -31.5 to -9.5 |
| D | 30 m | +7.1 to +12.8 | +41.3 to +64.2 | +6.7 to +34.7 | -13.8 to +10.4 |
| D | 15 m | -1.4 to +6.9 | +11.6 to +27.6 | +3.2 to +15.2 | -1.6 to +11.0 |
| D | 7.5 m | +4.4 to +7.6 | +8.5 to +19.0 | +7.3 to +13.1 | +11.6 to +18.1 |
| D | 3.75 m | +2.8 to +5.5 |  |  |  |
| E | 60 m | +25.0 to +41.8 | +38.6 to +61.0 | -4.1 to +64.1 | +10.9 to +30.4 |
| E | 30 m | +15.8 to +21.1 | +19.0 to +27.4 | -1.4 to +17.2 | +8.2 to +12.9 |
| E | 15 m | +10.5 to +14.2 | +12.4 to +17.3 | +13.8 to +18.1 | +8.5 to +14.2 |
| E | 7.5 m | +7.1 to +9.4 | +7.8 to +12.9 | +11.8 to +16.2 | +12.3 to +15.4 |
| E | 3.75 m | +4.9 to +6.0 |  |  |  |
| F | 60 m | +893.0 (3 none) | none | none | +522.8 (3 none) |
| F | 30 m | +44.1 to +99.9 | +57.8 to +116.1 (1 none) | +17.6 to +161.9 (1 none) | +73.7 to +209.0 (1 none) |
| F | 15 m | +21.7 to +29.2 | +26.4 to +42.8 | +10.6 to +40.3 | +20.9 to +48.4 |
| F | 7.5 m | +13.8 to +18.9 | +18.6 to +25.7 | +22.5 to +26.1 | +14.2 to +18.4 |
| F | 3.75 m | +9.4 to +13.4 |  |  |  |
| G | 60 m | +42.0 to +60.8 | +110.5 (3 none) | +180.3 to +416.1 (2 none) | -24.8 to -8.7 |
| G | 30 m | +15.7 to +23.9 | +48.3 to +80.4 | +45.1 to +82.8 | -9.8 to +10.6 |
| G | 15 m | +13.6 to +15.1 | +25.2 to +34.3 | +19.6 to +25.7 | +16.7 to +18.6 |
| G | 7.5 m | +7.3 to +8.3 | +14.7 to +22.7 | +15.0 to +19.1 | +19.9 to +22.6 |
| G | 3.75 m | +5.3 to +6.0 |  |  |  |
| H | 60 m | +42.5 to +60.8 | +110.5 (3 none) | +180.3 to +330.3 (2 none) | -24.8 to -14.4 |
| H | 30 m | +10.5 to +23.9 | +50.5 to +87.4 | +45.7 to +91.6 | -9.8 to +6.0 |
| H | 15 m | +11.3 to +15.1 | +25.3 to +35.9 | +19.5 to +25.9 | +14.0 to +16.7 |
| H | 7.5 m | +6.9 to +8.9 | +14.8 to +26.7 | +14.8 to +19.1 | +19.6 to +22.8 |
| H | 3.75 m | +5.1 to +6.8 |  |  |  |

## 6. With the factor as well: the solver against `surface`

Cells, angle and factor together: per cent of the reference with the drive that the derivation holds right and the friction of v0.7.0. Section 2 shows that the friction of the same derivation moves this reference to the other side of `ground`, so this table is the largest that the solver's lateness can be on these valleys, not its lateness.

| Valley | Cells | 0 degrees | 14 degrees | 31 degrees | 45 degrees |
|---|---|---|---|---|---|
| A | 60 m | +24.3 to +34.1 | +46.5 to +75.8 | +19.2 to +65.7 | -20.1 to +6.3 |
| A | 30 m | +15.5 to +19.2 | +25.5 to +33.8 | +17.7 to +23.8 | +1.1 to +14.3 |
| A | 15 m | +11.1 to +13.4 | +16.7 to +24.2 | +15.6 to +17.6 | +21.0 to +23.9 |
| A | 7.5 m | +9.1 to +10.8 | +10.5 to +16.7 | +16.0 to +18.8 | +17.0 to +18.8 |
| A | 3.75 m | +6.8 to +8.8 |  |  |  |
| B | 60 m | +141.3 to +167.3 | none | none | -18.8 to +8.1 |
| B | 30 m | +45.8 to +55.0 | +109.7 to +218.1 (1 none) | +170.2 to +312.8 (2 none) | -3.9 to +18.2 |
| B | 15 m | +30.3 to +36.6 | +67.7 to +100.1 | +59.2 to +103.3 | +28.0 to +43.4 |
| B | 7.5 m | +26.0 to +37.8 | +45.0 to +73.6 | +45.5 to +58.4 | +49.3 to +60.2 |
| B | 3.75 m | +23.1 to +36.8 |  |  |  |
| C | 60 m | +58.1 to +74.7 | +128.7 (3 none) | +204.4 to +535.0 (2 none) | -18.3 to -1.2 |
| C | 30 m | +23.7 to +34.6 | +63.5 to +101.1 | +60.3 to +108.3 | -2.0 to +20.7 |
| C | 15 m | +23.4 to +27.2 | +36.8 to +50.7 | +33.3 to +39.0 | +26.8 to +31.6 |
| C | 7.5 m | +17.6 to +23.1 | +24.7 to +41.3 | +27.9 to +31.7 | +33.2 to +38.9 |
| C | 3.75 m | +14.6 to +21.2 |  |  |  |
| D | 60 m | none | none | none | -28.3 to -0.7 |
| D | 30 m | +15.2 to +20.0 | +47.9 to +80.2 | +11.8 to +47.8 | -9.7 to +21.1 |
| D | 15 m | +3.3 to +17.3 | +16.8 to +40.0 | +8.1 to +26.4 | +3.0 to +21.8 |
| D | 7.5 m | +9.3 to +18.0 | +13.6 to +30.6 | +12.3 to +24.1 | +16.8 to +29.6 |
| D | 3.75 m | +7.6 to +15.8 |  |  |  |
| E | 60 m | +28.6 to +48.0 | +43.4 to +64.8 | -1.9 to +71.2 | +13.5 to +36.0 |
| E | 30 m | +19.8 to +26.3 | +23.1 to +30.4 | +0.9 to +22.3 | +10.9 to +17.9 |
| E | 15 m | +14.3 to +19.2 | +16.3 to +21.2 | +17.7 to +22.4 | +11.1 to +19.2 |
| E | 7.5 m | +10.6 to +14.2 | +11.6 to +15.6 | +15.7 to +19.0 | +16.8 to +18.4 |
| E | 3.75 m | +8.0 to +10.6 |  |  |  |
| F | 60 m | +1091.8 (3 none) | none | none | +647.4 (3 none) |
| F | 30 m | +73.6 to +165.0 | +99.1 to +180.9 (1 none) | +41.1 to +240.5 (1 none) | +108.5 to +301.7 (1 none) |
| F | 15 m | +51.5 to +71.4 | +59.5 to +84.5 | +32.8 to +86.0 | +45.9 to +96.7 |
| F | 7.5 m | +38.5 to +57.6 | +49.7 to +66.0 | +49.6 to +67.1 | +42.1 to +55.1 |
| F | 3.75 m | +31.3 to +50.3 |  |  |  |
| G | 60 m | +59.9 to +74.7 | +128.7 (3 none) | +204.4 to +473.7 (2 none) | -18.3 to +3.8 |
| G | 30 m | +28.8 to +34.6 | +62.7 to +105.2 | +61.3 to +108.0 | -2.0 to +25.8 |
| G | 15 m | +25.0 to +30.3 | +36.8 to +52.8 | +33.6 to +38.9 | +26.8 to +34.9 |
| G | 7.5 m | +17.6 to +23.2 | +24.6 to +39.6 | +28.7 to +32.4 | +33.2 to +39.0 |
| G | 3.75 m | +14.6 to +20.5 |  |  |  |
| H | 60 m | +61.9 to +74.7 | +128.7 (3 none) | +204.4 to +380.9 (2 none) | -18.3 to -1.7 |
| H | 30 m | +25.5 to +34.6 | +63.5 to +115.4 | +61.4 to +120.2 | -2.0 to +21.8 |
| H | 15 m | +25.0 to +29.9 | +36.8 to +56.1 | +33.5 to +44.7 | +26.8 to +32.2 |
| H | 7.5 m | +17.6 to +25.2 | +24.7 to +45.5 | +28.3 to +35.6 | +33.2 to +41.1 |
| H | 3.75 m | +14.6 to +22.7 |  |  |  |

## 7. Against `ground` again, by a depth of 0.5 m

The arrival of half a metre of depth in a cell, against the reference's, both with the ground's cosine. In a cell of 60 m half a metre is far more water than in a cell of the reference, so this measure is hard on coarse cells; it is here to show that the lateness is not a thin film ahead of the reference's front.

| Valley | Cells | 0 degrees | 14 degrees | 31 degrees | 45 degrees |
|---|---|---|---|---|---|
| A | 60 m | +23.4 to +48.5 | +53.4 to +70.5 | +33.5 to +64.0 | -4.2 to +6.2 |
| A | 30 m | +13.6 to +24.7 | +23.6 to +31.2 | +19.0 to +25.1 | +11.5 to +11.7 |
| A | 15 m | +8.3 to +14.1 | +15.2 to +20.0 | +13.0 to +20.5 | +19.1 to +24.9 |
| A | 7.5 m | +5.8 to +8.8 | +9.9 to +12.5 | +12.6 to +18.7 | +13.2 to +19.0 |
| A | 3.75 m | +4.0 to +5.1 |  |  |  |
| B | 60 m | +93.3 to +155.9 | none | none | -19.5 to -15.0 |
| B | 30 m | +14.6 to +38.1 | +80.6 to +150.1 (1 none) | +134.9 to +231.0 (2 none) | -11.8 to -8.8 |
| B | 15 m | +3.5 to +12.9 | +37.6 to +51.9 | +27.6 to +55.3 | +9.4 to +14.0 |
| B | 7.5 m | +3.7 to +7.3 | +22.6 to +32.0 | +16.9 to +25.2 | +21.5 to +28.7 |
| B | 3.75 m | +3.0 to +3.8 |  |  |  |
| C | 60 m | +44.4 to +81.6 | +120.6 (3 none) | +188.1 (3 none) | -13.0 to -8.5 |
| C | 30 m | +10.7 to +32.0 | +51.7 to +76.4 | +45.8 to +84.7 | +1.9 to +7.4 |
| C | 15 m | +10.6 to +19.4 | +26.1 to +32.2 | +20.1 to +30.1 | +16.0 to +23.6 |
| C | 7.5 m | +6.6 to +10.2 | +16.6 to +23.8 | +14.4 to +22.5 | +19.6 to +26.4 |
| C | 3.75 m | +5.1 to +6.4 |  |  |  |
| D | 60 m | none | none | none | -15.6 to -6.2 |
| D | 30 m | +9.5 to +19.7 | +48.6 to +66.6 | +16.3 to +36.9 | -4.8 to +12.6 |
| D | 15 m | +1.7 to +7.5 | +17.4 to +28.7 | +8.6 to +16.0 | +3.0 to +11.8 |
| D | 7.5 m | +5.5 to +8.0 | +10.9 to +19.7 | +9.7 to +13.6 | +13.9 to +18.7 |
| D | 3.75 m | +3.7 to +5.7 |  |  |  |
| E | 60 m | +31.2 to +42.9 | +45.2 to +69.8 | +6.4 to +68.5 | +25.8 to +34.2 |
| E | 30 m | +18.4 to +26.0 | +22.0 to +34.8 | +15.1 to +19.7 | +11.7 to +20.8 |
| E | 15 m | +12.0 to +15.9 | +14.0 to +21.3 | +17.0 to +23.7 | +14.8 to +17.2 |
| E | 7.5 m | +7.9 to +9.9 | +8.6 to +15.5 | +13.2 to +18.4 | +13.0 to +18.3 |
| E | 3.75 m | +5.2 to +6.3 |  |  |  |
| F | 60 m | +927.2 (3 none) | none | none | +558.6 (3 none) |
| F | 30 m | +48.4 to +103.5 | +59.5 to +119.1 (1 none) | +22.6 to +166.6 (1 none) | +88.3 to +212.3 (1 none) |
| F | 15 m | +23.6 to +30.5 | +27.4 to +44.8 | +16.3 to +41.3 | +23.5 to +49.7 |
| F | 7.5 m | +14.8 to +19.3 | +19.5 to +28.0 | +22.9 to +27.0 | +15.2 to +21.6 |
| F | 3.75 m | +9.9 to +13.6 |  |  |  |
| G | 60 m | +46.9 to +81.6 | +120.6 (3 none) | +188.1 to +432.4 (2 none) | -9.1 to -5.6 |
| G | 30 m | +17.6 to +32.0 | +54.0 to +81.0 | +47.3 to +85.4 | +1.9 to +12.8 |
| G | 15 m | +14.5 to +19.4 | +26.7 to +35.0 | +21.0 to +30.1 | +19.8 to +23.6 |
| G | 7.5 m | +7.8 to +10.2 | +16.6 to +23.2 | +16.1 to +22.5 | +20.6 to +26.4 |
| G | 3.75 m | +5.5 to +6.4 |  |  |  |
| H | 60 m | +47.4 to +81.6 | +120.6 (3 none) | +188.1 to +343.2 (2 none) | -12.6 to -8.5 |
| H | 30 m | +12.3 to +32.0 | +55.9 to +88.3 | +48.0 to +94.9 | +1.9 to +8.1 |
| H | 15 m | +12.2 to +19.4 | +27.0 to +36.5 | +21.4 to +30.1 | +16.1 to +23.6 |
| H | 7.5 m | +7.4 to +10.2 | +16.6 to +27.2 | +15.7 to +22.5 | +20.4 to +26.4 |
| H | 3.75 m | +5.4 to +6.9 |  |  |  |

## 8. The largest section of flow and its speed

The largest volume in a band of 120 m along the line, over 120 m, at the second and the last station, and the mean speed in the band at that time: the solver over the reference (`ground`, middle mesh), as a ratio. A depth in a cell of 60 m is not a depth in a V, so sections are compared. "-" where the flow did not come, or where the largest value was still rising when the window ended. The last column is the reference's own largest depth in a cell at the last station, in metres.

| Valley | Cells | Angle | Section, 2,700 m | Speed, 2,700 m | Section, 4,500 m | Speed, 4,500 m | Reference depth, m |
|---|---|---|---|---|---|---|---|
| A | 60 m | 0 | 1.12 | 0.90 | 1.10 | 0.84 | 13.5 |
| A | 60 m | 14 | 1.21 | 0.47 | 1.18 | 0.54 | 13.5 |
| A | 60 m | 31 | 0.83 | 0.65 | 1.22 | 0.34 | 13.5 |
| A | 60 m | 45 | 1.04 | 0.65 | - | - | 13.5 |
| A | 30 m | 0 | 1.06 | 0.92 | 1.06 | 0.91 | 13.5 |
| A | 30 m | 14 | 1.08 | 0.68 | 1.02 | 0.67 | 13.5 |
| A | 30 m | 31 | 1.14 | 0.78 | 1.09 | 0.77 | 13.5 |
| A | 30 m | 45 | 1.25 | 0.93 | 1.24 | 0.89 | 13.5 |
| A | 15 m | 0 | 1.05 | 0.90 | 1.02 | 0.86 | 13.5 |
| A | 15 m | 14 | 1.02 | 0.75 | 0.97 | 0.72 | 13.5 |
| A | 15 m | 31 | 1.05 | 0.86 | 1.09 | 0.80 | 13.5 |
| A | 15 m | 45 | 1.13 | 0.89 | 1.24 | 0.89 | 13.5 |
| A | 7.5 m | 0 | 1.04 | 0.94 | 1.01 | 0.90 | 13.5 |
| A | 7.5 m | 14 | 1.01 | 0.86 | 0.98 | 0.80 | 13.5 |
| A | 7.5 m | 31 | 1.07 | 0.92 | 1.08 | 0.91 | 13.5 |
| A | 7.5 m | 45 | 1.05 | 0.92 | 1.08 | 0.91 | 13.5 |
| A | 3.75 m | 0 | 1.02 | 0.96 | 1.00 | 0.94 | 13.5 |
| B | 60 m | 0 | 1.06 | 0.63 | - | - | 18.5 |
| B | 60 m | 14 | - | - | - | - | 18.5 |
| B | 60 m | 31 | - | - | - | - | 18.5 |
| B | 60 m | 45 | 0.87 | 1.21 | - | - | 18.5 |
| B | 30 m | 0 | 1.22 | 0.99 | - | - | 18.5 |
| B | 30 m | 14 | 1.38 | 0.53 | - | - | 18.5 |
| B | 30 m | 31 | 1.04 | 0.30 | - | - | 18.5 |
| B | 30 m | 45 | 0.90 | 0.89 | - | - | 18.5 |
| B | 15 m | 0 | 1.18 | 1.00 | - | - | 18.5 |
| B | 15 m | 14 | 1.12 | 0.62 | - | - | 18.5 |
| B | 15 m | 31 | 1.25 | 0.43 | - | - | 18.5 |
| B | 15 m | 45 | 1.21 | 0.87 | - | - | 18.5 |
| B | 7.5 m | 0 | 1.09 | 0.90 | - | - | 18.5 |
| B | 7.5 m | 14 | 1.06 | 0.67 | - | - | 18.5 |
| B | 7.5 m | 31 | 1.03 | 0.80 | - | - | 18.5 |
| B | 7.5 m | 45 | 1.20 | 0.88 | - | - | 18.5 |
| B | 3.75 m | 0 | 1.05 | 0.94 | - | - | 18.5 |
| C | 60 m | 0 | 1.38 | 0.80 | 1.32 | 0.74 | 16.0 |
| C | 60 m | 14 | - | - | - | - | 16.0 |
| C | 60 m | 31 | - | - | - | - | 16.0 |
| C | 60 m | 45 | 0.72 | 1.18 | 0.73 | 1.13 | 16.0 |
| C | 30 m | 0 | 1.07 | 1.03 | 1.06 | 0.95 | 16.0 |
| C | 30 m | 14 | 1.22 | 0.58 | 1.16 | 0.55 | 16.0 |
| C | 30 m | 31 | 0.99 | 0.57 | 0.90 | 0.36 | 16.0 |
| C | 30 m | 45 | 1.33 | 0.93 | 1.36 | 0.91 | 16.0 |
| C | 15 m | 0 | 1.12 | 0.86 | 1.02 | 0.93 | 16.0 |
| C | 15 m | 14 | 1.07 | 0.69 | 1.03 | 0.65 | 16.0 |
| C | 15 m | 31 | 1.12 | 0.73 | 1.00 | 0.72 | 16.0 |
| C | 15 m | 45 | 1.17 | 0.86 | 1.22 | 0.87 | 16.0 |
| C | 7.5 m | 0 | 1.05 | 0.89 | 1.02 | 0.89 | 16.0 |
| C | 7.5 m | 14 | 1.03 | 0.74 | 0.98 | 0.70 | 16.0 |
| C | 7.5 m | 31 | 1.05 | 0.85 | 1.02 | 0.83 | 16.0 |
| C | 7.5 m | 45 | 1.13 | 0.88 | 1.18 | 0.87 | 16.0 |
| C | 3.75 m | 0 | 1.04 | 0.95 | - | - | 16.0 |
| D | 60 m | 14 | - | - | - | - | 10.1 |
| D | 60 m | 31 | - | - | - | - | 10.1 |
| D | 60 m | 45 | 0.78 | 1.03 | 0.75 | 0.98 | 10.1 |
| D | 30 m | 0 | 1.33 | 0.95 | 1.27 | 0.90 | 10.1 |
| D | 30 m | 14 | 1.21 | 0.59 | 0.47 | 0.43 | 10.1 |
| D | 30 m | 31 | 1.01 | 0.61 | 1.18 | 0.64 | 10.1 |
| D | 30 m | 45 | 1.21 | 0.63 | - | - | 10.1 |
| D | 15 m | 0 | 1.26 | 0.94 | - | - | 10.1 |
| D | 15 m | 14 | 1.16 | 0.70 | 1.08 | 0.63 | 10.1 |
| D | 15 m | 31 | 1.28 | 0.74 | 1.14 | 0.73 | 10.1 |
| D | 15 m | 45 | 1.25 | 0.83 | - | - | 10.1 |
| D | 7.5 m | 0 | 1.09 | 0.89 | 1.02 | 0.92 | 10.1 |
| D | 7.5 m | 14 | 1.04 | 0.76 | 1.00 | 0.76 | 10.1 |
| D | 7.5 m | 31 | 1.11 | 0.81 | 1.08 | 0.80 | 10.1 |
| D | 7.5 m | 45 | 1.15 | 0.82 | 1.23 | 0.83 | 10.1 |
| D | 3.75 m | 0 | 1.07 | 0.93 | 1.03 | 0.93 | 10.1 |
| E | 60 m | 0 | 0.92 | 0.77 | 1.28 | 0.55 | 13.7 |
| E | 60 m | 14 | 1.42 | 0.44 | 1.00 | 0.48 | 13.7 |
| E | 60 m | 31 | 0.72 | 0.46 | 0.69 | 0.73 | 13.7 |
| E | 60 m | 45 | 1.09 | 0.63 | 1.61 | 0.46 | 13.7 |
| E | 30 m | 0 | 0.98 | 0.84 | 1.03 | 0.69 | 13.7 |
| E | 30 m | 14 | 1.10 | 0.72 | 1.07 | 0.71 | 13.7 |
| E | 30 m | 31 | 1.04 | 0.76 | 0.98 | 0.82 | 13.7 |
| E | 30 m | 45 | 1.22 | 0.83 | 1.20 | 0.80 | 13.7 |
| E | 15 m | 0 | 0.98 | 0.88 | 1.03 | 0.75 | 13.7 |
| E | 15 m | 14 | 1.03 | 0.82 | 1.03 | 0.74 | 13.7 |
| E | 15 m | 31 | 1.03 | 0.80 | 1.03 | 0.84 | 13.7 |
| E | 15 m | 45 | 1.10 | 0.89 | 1.15 | 0.84 | 13.7 |
| E | 7.5 m | 0 | 0.99 | 0.91 | 1.01 | 0.82 | 13.7 |
| E | 7.5 m | 14 | 1.04 | 0.88 | 0.95 | 0.87 | 13.7 |
| E | 7.5 m | 31 | 1.05 | 0.87 | 1.02 | 0.89 | 13.7 |
| E | 7.5 m | 45 | 1.04 | 0.92 | 1.06 | 0.91 | 13.7 |
| E | 3.75 m | 0 | 1.00 | 0.95 | - | - | 13.7 |
| F | 60 m | 0 | - | - | - | - | 18.7 |
| F | 60 m | 14 | - | - | - | - | 18.7 |
| F | 60 m | 31 | - | - | - | - | 18.7 |
| F | 60 m | 45 | - | - | - | - | 18.7 |
| F | 30 m | 0 | 1.00 | 0.74 | - | - | 18.7 |
| F | 30 m | 14 | 1.53 | 0.54 | - | - | 18.7 |
| F | 30 m | 31 | 0.82 | 0.40 | - | - | 18.7 |
| F | 30 m | 45 | 1.31 | 0.17 | - | - | 18.7 |
| F | 15 m | 0 | 0.97 | 0.89 | - | - | 18.7 |
| F | 15 m | 14 | 1.27 | 0.49 | - | - | 18.7 |
| F | 15 m | 31 | 0.99 | 0.60 | - | - | 18.7 |
| F | 15 m | 45 | 1.00 | 0.46 | - | - | 18.7 |
| F | 7.5 m | 0 | 0.94 | 0.90 | - | - | 18.7 |
| F | 7.5 m | 14 | 1.16 | 0.63 | - | - | 18.7 |
| F | 7.5 m | 31 | 1.02 | 0.73 | - | - | 18.7 |
| F | 7.5 m | 45 | 1.09 | 0.88 | - | - | 18.7 |
| F | 3.75 m | 0 | 0.99 | 0.90 | - | - | 18.7 |
| G | 60 m | 0 | 1.66 | 0.61 | 1.29 | 0.74 | 16.4 |
| G | 60 m | 14 | - | - | - | - | 16.4 |
| G | 60 m | 31 | - | - | - | - | 16.4 |
| G | 60 m | 45 | 1.19 | 0.66 | 0.70 | 1.10 | 16.4 |
| G | 30 m | 0 | 1.51 | 0.65 | 1.03 | 0.93 | 16.4 |
| G | 30 m | 14 | 1.57 | 0.39 | 1.13 | 0.53 | 16.4 |
| G | 30 m | 31 | 1.32 | 0.42 | 0.86 | 0.35 | 16.4 |
| G | 30 m | 45 | 1.81 | 0.60 | 1.30 | 0.89 | 16.4 |
| G | 15 m | 0 | 1.45 | 0.66 | 0.99 | 0.92 | 16.4 |
| G | 15 m | 14 | 1.44 | 0.49 | 1.00 | 0.63 | 16.4 |
| G | 15 m | 31 | 1.28 | 0.67 | 0.99 | 0.70 | 16.4 |
| G | 15 m | 45 | 1.43 | 0.73 | 1.21 | 0.88 | 16.4 |
| G | 7.5 m | 0 | 1.11 | 0.89 | 0.99 | 0.89 | 16.4 |
| G | 7.5 m | 14 | 1.06 | 0.75 | 0.96 | 0.69 | 16.4 |
| G | 7.5 m | 31 | 1.17 | 0.82 | 1.02 | 0.82 | 16.4 |
| G | 7.5 m | 45 | 1.20 | 0.81 | 1.15 | 0.86 | 16.4 |
| G | 3.75 m | 0 | 1.03 | 0.96 | - | - | 16.4 |
| H | 60 m | 0 | 1.32 | 0.73 | 1.26 | 0.70 | 15.2 |
| H | 60 m | 14 | - | - | - | - | 15.2 |
| H | 60 m | 31 | - | - | - | - | 15.2 |
| H | 60 m | 45 | 0.81 | 1.10 | 0.80 | 1.16 | 15.2 |
| H | 30 m | 0 | 1.05 | 0.95 | 1.03 | 0.91 | 15.2 |
| H | 30 m | 14 | 1.21 | 0.47 | 1.12 | 0.56 | 15.2 |
| H | 30 m | 31 | 1.12 | 0.49 | - | - | 15.2 |
| H | 30 m | 45 | 1.52 | 0.76 | 1.40 | 0.90 | 15.2 |
| H | 15 m | 0 | 1.09 | 0.80 | 1.00 | 0.92 | 15.2 |
| H | 15 m | 14 | 1.13 | 0.59 | 1.03 | 0.64 | 15.2 |
| H | 15 m | 31 | 1.06 | 0.63 | 0.96 | 0.66 | 15.2 |
| H | 15 m | 45 | 1.15 | 0.84 | 1.19 | 0.90 | 15.2 |
| H | 7.5 m | 0 | 0.97 | 0.89 | 0.99 | 0.88 | 15.2 |
| H | 7.5 m | 14 | 0.96 | 0.71 | - | - | 15.2 |
| H | 7.5 m | 31 | 0.94 | 0.81 | 0.95 | 0.80 | 15.2 |
| H | 7.5 m | 45 | 1.08 | 0.82 | 1.16 | 0.87 | 15.2 |
| H | 3.75 m | 0 | 0.95 | 0.96 | - | - | 15.2 |

## 9. The stored rows of `SOLVER_ERRORS.md` for these two valleys, read again

The stored record holds each arrival as a ratio to the solver along the grid at 10 m cells. That run was made again here by the stored script's own function, for its seconds; nothing stored was changed. Each stored arrival is then set against the reference at the same place, 4,500 m. The stored arrival is the earliest cell within one cell of the station, so it is early by up to a cell's length of travel (about 2 % at 60 m cells), which the new columns inherit.

| Valley | Cells | Angle | Stored: against the solver at 10 m, % | Against `ground`, % | Against `surface`, % |
|---|---|---|---|---|---|
| A | 10 m | 0 | the stored reference itself: 232.4 s | +7.0 | +11.6 |
| A | 60 m | 0 | +12.8 | +20.8 | +25.9 |
| A | 60 m | 6 | +12.8 | +20.7 | +25.8 |
| A | 60 m | 11 | +34.1 | +43.5 | +49.6 |
| A | 60 m | 14 | +46.9 | +57.3 | +63.9 |
| A | 60 m | 20 | +88.7 | +102.0 | +110.5 |
| A | 60 m | 31 | +37.4 | +47.1 | +53.3 |
| A | 60 m | 37 | +4.5 | +11.8 | +16.5 |
| A | 60 m | 45 | -6.4 | +0.2 | +4.4 |
| A | 30 m | 0 | +5.1 | +12.5 | +17.2 |
| A | 30 m | 6 | +8.4 | +16.0 | +21.0 |
| A | 30 m | 11 | +13.8 | +21.8 | +27.0 |
| A | 30 m | 14 | +20.5 | +29.0 | +34.5 |
| A | 30 m | 20 | +27.4 | +36.3 | +42.1 |
| A | 30 m | 31 | +8.6 | +16.2 | +21.1 |
| A | 30 m | 37 | +1.3 | +8.5 | +13.1 |
| A | 30 m | 45 | +1.2 | +8.3 | +12.9 |
| B | 10 m | 0 | the stored reference itself: 213.4 s | +5.0 | +38.5 |
| B | 60 m | 0 | +79.8 | +88.8 | +149.1 |
| B | 60 m | 6 | none | none | none |
| B | 60 m | 11 | none | none | none |
| B | 60 m | 14 | none | none | none |
| B | 60 m | 20 | none | none | none |
| B | 60 m | 31 | none | none | none |
| B | 60 m | 37 | none | none | none |
| B | 60 m | 45 | -22.3 | -18.5 | +7.6 |
| B | 30 m | 0 | +9.0 | +14.4 | +51.0 |
| B | 30 m | 6 | +51.9 | +59.4 | +110.4 |
| B | 30 m | 11 | +155.5 | +168.3 | +254.0 |
| B | 30 m | 14 | +268.3 | +286.6 | +410.2 |
| B | 30 m | 20 | none | none | none |
| B | 30 m | 31 | none | none | none |
| B | 30 m | 37 | +138.9 | +150.8 | +231.0 |
| B | 30 m | 45 | -16.2 | -12.0 | +16.2 |

## 10. The second program against cases with known answers

From `valley_reference_checks.json`. The pass marks are those of the plan's section 4.

- No pass mark was moved and the program was not changed to meet a test. Three cases were designed again after they first missed; the misses are kept under 'found' and do not count in 'met'.
- T6: the plan asked for uniform flow. After 160 s the flow was still 1 to 2 % below the steady value, so the case compares with the exact solution in time for each column after 60 s, from half the steady speed. That is a transient, not the plan's steady flow.
- T8: a hump 300 m long is 1.3 % slow in the gentle V, because the formula is for a wave long against the width; 'met' is judged on a hump of 900 m. With sides of 1.0 it misses on cells of 2 m (1.2 %) and is met on 1 m.
- T9: with sides of 0.3 after 30 s the depth at the dam is 5 % high and the upstream wave 5 % short, which misses the mark of 2 %; 'met' is judged after 120 s. With sides of 1.0 the result does not come nearer on finer meshes: the formula is an approximation for long waves, so this case checks an approximation and not convergence.
- No case has a closed answer with both a difference of speed between columns and water crossing between them, which is the state at a front in a V.

| | Case | Pass mark | Met |
|---|---|---|---|
| T1 | water at rest over a V, dry banks | speed below 1e-10 m/s | yes |
| T2 | dam break on a level dry floor (Ritter) | L1 falls with the mesh; 5 % depth within 1 % on the finest | yes |
| T3 | dam break onto still water (Stoker) | bore speed and height within 1 % | yes |
| T4 | dam break on a 20 % plane with Coulomb friction | front and upper edge within 1 % of the run | yes |
| T5 | Thacker's bowl, three periods | L1 falls at an order above 1; mass kept | yes |
| T6 | flow in a V, the same all along, 60 s from half its steady speed | discharge within 1 % of the exact one on the finest mesh | yes |
| T7 | a slug from rest in a V, no friction | speed within 1 % of g k S t | yes |
| T8 | a small hump, long against the width, in a level V-shaped canal | speed within 1 % of sqrt(g k A / B), on the finest mesh | yes |
| T9 | dam break in a dry level V | upstream wave and depth at the dam within 2 % | yes |
| T11 | a smooth wave over a smooth bed on a bent mesh | order above 1.5 in L1 | yes |
| T12 | a straight V on a straight and on a bent mesh | arrival within 1 % | yes |
| T13, added after the plan | the front on an even strip of 5 %, three programs | none was set beforehand | no mark |

T13 has `xi` = 500, a mark of 0.3 m and a factor of 1, so it is not the set-up of the comparison. Seconds to the station:
- second program, 4 m: 264.8
- strip scheme, 4 m: 265.2
- second program, 2 m: 264.8
- strip scheme, 2 m: 265.2
- second program, 1 m: 264.8
- strip scheme, 1 m: 265.1
- solver, 60 m: 264.4
- solver, 30 m: 266.6
- solver, 15 m: 265.6
- solver, 7.5 m: 265.7
