# Every small case of the volume search, one line each

Written by `python scripts/ravaflow_volume_study.py table` from `rows.jsonl`.
r.avaflow 4.0G revision 7, one phase, made-up ground. Not part of the registered
comparison;
nothing here is scored. An AI agent made it and no person has reviewed it.

*Worst* and *last*: the volume of an output over the volume given, less 1, in per cent.
*High*: the share of the given volume that stands, at the end, on ground more than 1 m
above
the highest level the water had at the start. *Steps*: r.avaflow's own count.

| Case | What sets it apart | Cells | Result | Worst % | Last % | High % | Steps |
|---|---|---|---|---|---|---|---|
| K0 | the base: level, a block 4 m deep in the middle | 40x40 of 10 m | holds | -0.01 | -0.01 |  | 9 |
| K0-fluid | K0 without friction (both angles 0, third value 0) | 40x40 of 10 m | holds | +0.00 | +0.00 |  | 10 |
| K1-3 | K0 on an even slope of 3 % to the east | 40x40 of 10 m | holds | -0.00 | +0.00 |  | 10 |
| K1-10 | K0 on an even slope of 10 % to the east | 40x40 of 10 m | holds | -0.00 | -0.00 |  | 14 |
| K1-20 | K0 on an even slope of 20 % to the east | 40x40 of 10 m | leaks | -0.24 | -0.24 |  | 18 |
| K1-50 | K0 on an even slope of 50 % to the east | 40x40 of 10 m | breaks | -39.12 | -39.12 |  | 30 |
| K1-10-north | K1-10 turned: falls to the north | 40x40 of 10 m | holds | -0.00 | -0.00 |  | 14 |
| K1-10-west | K1-10 turned: falls to the west | 40x40 of 10 m | holds | -0.00 | +0.00 |  | 14 |
| K1-10-south | K1-10 turned: falls to the south | 40x40 of 10 m | holds | -0.00 | +0.00 |  | 14 |
| K2-0.5 | K0 with one step of 0.5 m down to the east, 6 cells from the block | 40x40 of 10 m | holds | -0.01 | -0.00 |  | 15 |
| K2-2 | K0 with one step of 2 m down to the east, 6 cells from the block | 40x40 of 10 m | holds | -0.05 | -0.05 |  | 17 |
| K2-4 | K0 with one step of 4 m down to the east, 6 cells from the block | 40x40 of 10 m | leaks | -0.10 | -0.10 |  | 18 |
| K2-12 | K0 with one step of 12 m down to the east, 6 cells from the block | 40x40 of 10 m | leaks | -0.86 | -0.86 |  | 24 |
| K2-60 | K0 with one step of 60 m down to the east, 6 cells from the block | 40x40 of 10 m | leaks | -0.85 | -0.85 |  | 39 |
| K2-12-north | K2-12 turned: the step is to the north | 40x40 of 10 m | leaks | -0.86 | -0.86 |  | 24 |
| K2-12-west | K2-12 turned: the step is to the west | 40x40 of 10 m | leaks | -1.29 | -1.29 |  | 25 |
| K2-12-south | K2-12 turned: the step is to the south | 40x40 of 10 m | leaks | -1.29 | -1.29 |  | 25 |
| K3-1 | K0 with a wall 1 m high, 3 cells east of the block | 40x40 of 10 m | holds | -0.01 | -0.00 |  | 15 |
| K3-4 | K0 with a wall 4 m high, 3 cells east of the block | 40x40 of 10 m | holds | -0.02 | -0.02 |  | 17 |
| K3-30 | K0 with a wall 30 m high, 3 cells east of the block | 40x40 of 10 m | leaks | -0.18 | -0.18 |  | 31 |
| K3-100 | K0 with a wall 100 m high, 3 cells east of the block | 40x40 of 10 m | leaks | -0.35 | -0.35 |  | 42 |
| K4-far | K0 with the plan's rim, 2 cells 100 m up, far from the water | 40x40 of 10 m | holds | -0.01 | -0.01 |  | 9 |
| K4-against | K4-far with the block lying against the eastern rim | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| K5 | K0 run for 40 s, so that the water reaches the open edge | 40x40 of 10 m | breaks | -10.42 | -10.42 |  | 22 |
| K6-level | K0 with all the ground under 4 m of water, no rim | 40x40 of 10 m | breaks | -9.75 | -9.75 |  | 2 |
| K6-level-rim | K6-level inside the plan's rim | 40x40 of 10 m | holds | +0.09 | +0.09 |  | 178 |
| K6-3-rim | K6-level-rim on a slope of 3 % | 40x40 of 10 m | breaks | +2.74 | +2.74 |  | 22 |
| K1-20-short | K1-20 for 4 s only, so that no water reaches the edge | 40x40 of 10 m | holds | +0.00 | -0.00 |  | 6 |
| K1-50-short | K1-50 for 4 s only, so that no water reaches the edge | 40x40 of 10 m | holds | -0.00 | -0.00 |  | 9 |
| K4-against-map | K4-against with outputs every 0.25 s and the map | 40x40 of 10 m | breaks | +7.13 | +7.13 |  | 11 |
| MA | A1 of the plan made small: 3 %, all under 8 m of water, the plan's rim | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| MA-rim10 | MA with a rim 10 m high, not 100 | 24x64 of 30 m | breaks | +18.81 | +18.58 |  | 41 |
| MA-norim | MA without a rim: open edges | 20x60 of 30 m | breaks | -17.73 | -17.73 |  | 19 |
| MA-strip | MA with 3 dry cells between the water and the rim | 24x64 of 30 m | breaks | -61.82 | -61.82 |  | 52 |
| MA-level | MA on level ground | 24x64 of 30 m | breaks | +4.78 | +4.09 |  | 162 |
| MA-level-strip | MA-level with 3 dry cells between the water and the rim | 24x64 of 30 m | breaks | -52.63 | -52.63 |  | 33 |
| MB | B1 S of the plan made small: a channel 2 cells wide, banks 30 m, 3 %, full at 14.139 m/s | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| MB-rest | MB starting at rest | 12x64 of 30 m | breaks | -19.03 | -19.03 |  | 80 |
| MB-bank8 | MB with banks 8 m high, as high as the water is deep | 12x64 of 30 m | breaks | -57.27 | -57.27 |  | 109 |
| MB-bank2 | MB with banks 2 m high | 12x64 of 30 m | breaks | -71.57 | -71.57 |  | 105 |
| MB-nobank | MB without banks: the strip is 8 cells wide, the water 2 | 12x64 of 30 m | breaks | -75.58 | -75.58 |  | 104 |
| MB-level | MB on level ground | 12x64 of 30 m | breaks | -11.14 | -10.15 |  | 104 |
| MB-level-rest | MB on level ground, at rest: a long lake between banks | 12x64 of 30 m | breaks | -6.86 | -6.86 |  | 69 |
| MB-norim | MB without a rim: open ends | 8x60 of 30 m | breaks | -89.54 | -89.53 |  | 49 |
| MB-wide | MB with a channel 8 cells wide | 18x64 of 30 m | leaks | -1.77 | -0.31 |  | 125 |
| MD | D2 of the plan made small: floors of 20 cells, 12 m down over 2 cells, banks 150 m, rim | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD-drop4 | MD with drops of 4 m | 18x64 of 30 m | breaks | -58.30 | -58.30 |  | 242 |
| MD-drop1 | MD with drops of 1 m | 18x64 of 30 m | breaks | -58.93 | -58.93 |  | 237 |
| MD-even | MD with an even slope of the same fall, no drop | 18x64 of 30 m | breaks | -44.66 | -44.66 |  | 229 |
| MD-nobanks | MD without banks: the water fills the width inside the rim | 12x64 of 30 m | breaks | +14.31 | +14.31 |  | 206 |
| MD-norim | MD without a rim: open edges behind the banks | 14x60 of 30 m | breaks | -53.88 | -53.35 |  | 228 |
| MD-fluid | MD without friction | 18x64 of 30 m | breaks | -98.48 | -98.48 |  | 909 |
| MD-even-nobanks | MD-even without banks | 12x64 of 30 m | breaks | +18.94 | +18.94 |  | 187 |
| K0-map | K0 with outputs every 0.25 s and the map | 40x40 of 10 m | holds | +0.01 | -0.01 |  | 9 |
| E-full | K6-level for 30 s with outputs every second | 40x40 of 10 m | breaks | -9.75 | -9.75 |  | 5 |
| E-wall1 | E-full with an outer band of 1 cells, 100 m up | 40x40 of 10 m | holds | +0.00 | +0.00 |  | 533 |
| E-wall2 | E-full with an outer band of 2 cells, 100 m up | 40x40 of 10 m | leaks | +0.14 | +0.14 |  | 532 |
| E-wall3 | E-full with an outer band of 3 cells, 100 m up | 40x40 of 10 m | breaks | -42.00 | -42.00 |  | 46 |
| E-wall5 | E-full with an outer band of 5 cells, 100 m up | 40x40 of 10 m | breaks | -10.37 | -10.37 |  | 112 |
| E-dry1 | E-full with an outer band of 1 cells, level with the ground, only dry | 40x40 of 10 m | holds | +0.00 | +0.00 |  | 15 |
| E-dry2 | E-full with an outer band of 2 cells, level with the ground, only dry | 40x40 of 10 m | breaks | -13.03 | -13.03 |  | 15 |
| E-dry3 | E-full with an outer band of 3 cells, level with the ground, only dry | 40x40 of 10 m | breaks | -54.38 | -54.38 |  | 24 |
| E-dry5 | E-full with an outer band of 5 cells, level with the ground, only dry | 40x40 of 10 m | breaks | -47.30 | -47.30 |  | 24 |
| E-inner-wall | a wall 100 m high and 2 cells thick in the middle of the grid, 4 m of water lying against it, 8 cells from every edge | 40x40 of 10 m | breaks | -35.33 | -35.33 |  | 80 |
| K4-against-wide-rim | K4-against with the rim 8 cells wide | 52x52 of 10 m | holds | -0.07 | -0.07 | 3.6 | 29 |
| MA-wide-rim | MA with the rim 8 cells wide, not 2 | 36x76 of 30 m | leaks | -0.28 | -0.28 | 3.6 | 108 |
| MA-level-wide-rim | MA-level with the rim 8 cells wide | 36x76 of 30 m | leaks | -0.16 | -0.16 | 1.1 | 90 |
| MB-wide-rim | MB with the rim 8 cells wide | 24x76 of 30 m | leaks | -0.68 | -0.68 | 7.0 | 98 |
| MB-wide-wide-rim | MB-wide with the rim 8 cells wide | 30x76 of 30 m | leaks | -1.27 | -1.27 | 2.7 | 106 |
| MD-wide-rim | MD with the rim 8 cells wide | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-even-wide-rim | MD-even with the rim 8 cells wide | 30x76 of 30 m | leaks | -1.08 | -1.08 | 6.2 | 308 |
| MD-nobanks-wide-rim | MD-nobanks with the rim 8 cells wide | 24x76 of 30 m | leaks | -1.68 | -1.68 | 2.7 | 253 |
| K4-against-rim4 | K4-against with the rim 4 cells wide, for 60 s | 44x44 of 10 m | breaks | -18.99 | -18.99 | 0.7 | 146 |
| K4-against-rim6 | K4-against with the rim 6 cells wide, for 60 s | 48x48 of 10 m | breaks | -3.25 | -3.25 | 2.4 | 158 |
| K4-against-rim8 | K4-against with the rim 8 cells wide, for 60 s | 52x52 of 10 m | leaks | -0.90 | -0.90 | 3.3 | 160 |
| K4-against-rim14 | K4-against with the rim 14 cells wide, for 60 s | 64x64 of 10 m | holds | -0.05 | -0.05 | 4.1 | 160 |
| K4-against-rim20 | K4-against with the rim 20 cells wide, for 60 s | 76x76 of 10 m | holds | -0.02 | -0.02 | 4.1 | 160 |
| MD-rim3 | MD with the rim 3 cells wide | 20x66 of 30 m | breaks | -49.28 | -49.28 | 1.4 | 298 |
| MD-rim4 | MD with the rim 4 cells wide | 22x68 of 30 m | breaks | -26.44 | -26.44 | 3.7 | 359 |
| MD-rim5 | MD with the rim 5 cells wide | 24x70 of 30 m | breaks | -12.10 | -12.10 | 4.7 | 372 |
| MD-rim6 | MD with the rim 6 cells wide | 26x72 of 30 m | breaks | -5.66 | -5.66 | 5.5 | 375 |
| G-with | a block against a rim 4 cells wide on 80 x 80 cells, with serac's small library | 80x80 of 10 m | breaks | -2.93 | -2.93 | 0.8 | 28 |
| G-without | a block against a rim 4 cells wide on 80 x 80 cells, without serac's small library | 80x80 of 10 m | breaks | -2.93 | -2.93 | 0.8 | 28 |
| K0-finemap | K0 with CFL number 0.05, outputs every 0.1 s and the map | 40x40 of 10 m | holds | -0.02 | -0.00 | 0.0 | 43 |
| MD-wide-rim+limiter2 | MD-wide-rim with limiter 2 (Superbee) | 30x76 of 30 m | leaks | -0.36 | -0.36 | 3.8 | 396 |
| MD-wide-rim+limiter3 | MD-wide-rim with limiter 3 (Woodward) | 30x76 of 30 m | holds | -0.01 | -0.01 | 2.0 | 547 |
| MD-wide-rim+limiter4 | MD-wide-rim with limiter 4 (van Leer) | 30x76 of 30 m | holds | -0.10 | -0.10 | 3.1 | 422 |
| MD-wide-rim+cfl0.2 | MD-wide-rim with CFL number 0.2 | 30x76 of 30 m | breaks | -8.26 | -8.26 | 10.6 | 795 |
| MD-wide-rim+cfl0.1 | MD-wide-rim with CFL number 0.1 | 30x76 of 30 m | breaks | -24.88 | -24.88 | 13.3 | 1496 |
| MD-wide-rim+cfl0.05 | MD-wide-rim with CFL number 0.05 | 30x76 of 30 m | breaks | -51.51 | -51.51 | 11.9 | 2536 |
| MD-wide-rim+first0.0001 | MD-wide-rim with first step 0.0001 s | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+first0.01 | MD-wide-rim with first step 0.01 s | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+least1e-9 | MD-wide-rim with least depth 1e-9 m | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+least1e-3 | MD-wide-rim with least depth 0.001 m | 30x76 of 30 m | leaks | -1.85 | -1.85 | 6.3 | 377 |
| MD-wide-rim+shown1 | MD-wide-rim with speeds shown from 1 m, the default | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+shown-low | MD-wide-rim with the first three thresholds at 0.001, 1, 1 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+deformation0 | MD-wide-rim with deformation 0 | 30x76 of 30 m | leaks | -1.38 | -1.38 | 3.9 | 398 |
| MD-wide-rim+csurface1 | MD-wide-rim with surface control 1 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+csurface2 | MD-wide-rim with surface control 2 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+cdispersion1 | MD-wide-rim with dispersion control 1 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+clayers1 | MD-wide-rim with layer control 1 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+cstopping1 | MD-wide-rim with stopping control 1 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+ctopo1 | MD-wide-rim with depths across the slope, ctopo 1 | 30x76 of 30 m | breaks | +25.19 | +24.13 | 5.4 | 392 |
| MD-wide-rim+defaults | MD-wide-rim with every optional switch left out | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+fluid | MD-wide-rim with no friction: a fluid | 30x76 of 30 m | breaks | -77.88 | -77.88 | 2.8 | 1031 |
| MD-wide-rim+mu0.1 | MD-wide-rim with mu 0.1 | 30x76 of 30 m | breaks | -2.86 | -2.86 | 9.5 | 361 |
| MD-wide-rim+noturb | MD-wide-rim with third friction value 0 | 30x76 of 30 m | breaks | -71.12 | -71.12 | 3.6 | 959 |
| MD-wide-rim+manning | MD-wide-rim with third friction value +0.05 | 30x76 of 30 m | breaks | -2.48 | -2.48 | 8.5 | 483 |
| MD-wide-rim+g9.81 | MD-wide-rim with gravity 9.81 | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+nocellsize | MD-wide-rim with cellsize left out | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+noflag-a | MD-wide-rim with without flag a | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+fcell | MD-wide-rim with the grids imported in single precision | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+3dec | MD-wide-rim with the grids written with 3 decimals | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+lifted | MD-wide-rim with the ground lifted by 5,000 m | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+lifted-fcell | MD-wide-rim with the ground lifted by 5,000 m, single precision | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+turn1 | MD-wide-rim turned by 90 degrees | 76x30 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+turn2 | MD-wide-rim turned by 180 degrees | 30x76 of 30 m | leaks | -1.16 | -1.16 | 5.5 | 310 |
| MD-wide-rim+turn3 | MD-wide-rim turned by 270 degrees | 76x30 of 30 m | leaks | -1.16 | -1.16 | 5.5 | 310 |
| MD-wide-rim+turn4 | MD-wide-rim mirrored north to south | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+out0.25 | MD-wide-rim with outputs every 0.25 s | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| MD-wide-rim+out10 | MD-wide-rim with outputs every 10 s | 30x76 of 30 m | leaks | -1.83 | -1.83 | 6.3 | 377 |
| K4-against-wide-rim+limiter3 | K4-against-wide-rim with limiter 3 (Woodward) | 52x52 of 10 m | holds | -0.01 | -0.01 | 2.7 | 49 |
| MA-wide-rim+limiter3 | MA-wide-rim with limiter 3 (Woodward) | 36x76 of 30 m | holds | -0.00 | +0.00 | 2.7 | 230 |
| MA+limiter3 | MA with limiter 3 (Woodward) | 24x64 of 30 m | breaks | +26.09 | +26.09 | 0.0 | 56 |
| K4-against+limiter3 | K4-against with limiter 3 (Woodward) | 40x40 of 10 m | breaks | +6.27 | +6.27 | 0.0 | 11 |
| MD-wide-rim+fluid+limiter3 | MD-wide-rim with no friction and limiter 3 | | **no output** | | | | |
| MD-wide-rim+noturb+limiter3 | MD-wide-rim with third friction value 0 and limiter 3 | | **no output** | | | | |
| MD-wide-rim+cfl0.1+limiter3 | MD-wide-rim with CFL number 0.1 and limiter 3 | 30x76 of 30 m | leaks | -0.14 | -0.14 | 4.5 | 1630 |
| MD-wide-rim+cfl0.1+limiter4 | MD-wide-rim with CFL number 0.1 and limiter 4 | 30x76 of 30 m | leaks | -1.73 | -1.73 | 7.7 | 1514 |
| MD-bowl25 | MD with a rim 8 cells wide that rises outward by 25 m a cell | 30x76 of 30 m | leaks | -1.06 | -1.06 | 6.2 | 376 |
| MD-bowl100 | MD with a rim 8 cells wide that rises outward by 100 m a cell | 30x76 of 30 m | leaks | -1.63 | -1.63 | 6.3 | 377 |
| MA-bowl100 | MA with a rim 8 cells wide that rises outward by 100 m a cell | 36x76 of 30 m | leaks | -0.65 | -0.65 | 4.5 | 154 |
| MB-bowl100 | MB with a rim 8 cells wide that rises outward by 100 m a cell | 24x76 of 30 m | leaks | -1.20 | -1.20 | 9.6 | 136 |
| K4-against-bowl100-60s | K4-against, rim 8 cells wide rising outward by 100 m a cell, 60 s | 52x52 of 10 m | breaks | -2.10 | -2.10 | 4.0 | 219 |
| K4-against-rim20-300s | K4-against-rim20 for 300 s | 76x76 of 10 m | leaks | -0.22 | -0.22 | 6.6 | 798 |
| S-down4-east | a step of 4 m down to the east, far from any edge | 40x80 of 10 m | holds | -0.01 | -0.01 | 0.0 | 10 |
| S-down12-east | a step of 12 m down to the east, far from any edge | 40x80 of 10 m | holds | -0.01 | -0.00 | 0.0 | 12 |
| S-down60-east | a step of 60 m down to the east, far from any edge | 40x80 of 10 m | holds | -0.01 | +0.01 | 0.0 | 15 |
| S-down12-west | a step of 12 m down to the west, far from any edge | 40x80 of 10 m | holds | +0.00 | +0.00 | 0.0 | 12 |
| S-up4 | a step of 4 m up, 3 cells east of the block, 40 x 80 cells | 40x80 of 10 m | holds | -0.01 | -0.01 | 0.0 | 10 |
| S-up12 | a step of 12 m up, 3 cells east of the block, 40 x 80 cells | 40x80 of 10 m | holds | -0.00 | -0.00 | 0.6 | 13 |
| S-up100 | a step of 100 m up, 3 cells east of the block, 40 x 80 cells | 40x80 of 10 m | holds | -0.01 | -0.01 | 3.5 | 20 |
| S-against100 | the block against a step 100 m up, 55 cells of high ground behind | 40x80 of 10 m | breaks | -26.81 | -26.81 | 1.5 | 140 |
| S-against100+limiter3 | the block against a step 100 m up, 55 cells of high ground behind+limiter3 | 40x80 of 10 m | breaks | -25.59 | -25.59 | 0.4 | 237 |
| S-against100+cfl0.1 | the block against a step 100 m up, 55 cells of high ground behind+cfl0.1 | 40x80 of 10 m | breaks | -32.22 | -32.22 | 4.2 | 512 |
| MD+limiter3 | MD with limiter 3 (Woodward) | 18x64 of 30 m | breaks | -52.79 | -52.79 | 0.5 | 578 |
| MD+limiter4 | MD with limiter 4 (van Leer) | 18x64 of 30 m | breaks | -50.97 | -50.97 | 0.6 | 298 |
| MD+ctopo1 | MD with depths across the slope, ctopo 1 | 18x64 of 30 m | breaks | -47.65 | -47.65 | 0.6 | 262 |
| MD+cfl0.1 | MD with CFL number 0.1 | 18x64 of 30 m | breaks | -89.91 | -89.91 | 0.5 | 715 |
| MD+defaults | MD with every optional switch left out | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD+turn1 | MD turned by 90 degrees | 64x18 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD+turn2 | MD turned by 180 degrees | 18x64 of 30 m | breaks | -54.29 | -54.29 | 1.0 | 219 |
| MD+turn3 | MD turned by 270 degrees | 64x18 of 30 m | breaks | -54.29 | -54.29 | 1.0 | 219 |
| MD+turn4 | MD mirrored north to south | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD+fcell | MD with the grids imported in single precision | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD+lifted | MD with the ground lifted by 5,000 m | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| MD-bowl100+fluid | MD+fluid with a rim 8 cells wide that rises outward by 100 m a cell | 30x76 of 30 m | breaks | -25.51 | -25.51 | 8.9 | 1273 |
| MD+fluid | MD with no friction: a fluid | 18x64 of 30 m | breaks | -98.48 | -98.48 | 0.0 | 909 |
| H-hydrograph | no depth grid: 4,050 m3 fed in as a hydrograph in the middle of level ground | | **no output** | | | | |
| H-hydrograph-2 | H-hydrograph with a puddle of 200 m3 as depth grid and the file named without folder | | **no output** | | | | |
| H-depth | H-hydrograph's water as a depth grid: 4,050 m3 on 12 cells | 60x60 of 10 m | holds | +0.03 | +0.03 | 0.0 | 12 |
| MF-rim2 | F of the plan made small, no friction, rim 2 cells wide | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| MF-rim8 | F of the plan made small, no friction, rim 8 cells wide | 24x56 of 30 m | holds | -0.09 | -0.09 | 2.8 | 192 |
| MF-rim20 | F of the plan made small, no friction, rim 20 cells wide | 48x80 of 30 m | holds | -0.00 | -0.00 | 2.8 | 189 |
| MF-rim20+limiter3 | F of the plan made small, no friction, rim 20 cells wide+limiter3 | | **no output** | | | | |
| MF-rim8+limiter3 | F of the plan made small, no friction, rim 8 cells wide+limiter3 | | **no output** | | | | |
| MF-rim20+friction | MF-rim20 with the friction of A1 | 48x80 of 30 m | holds | -0.01 | -0.01 | 3.3 | 109 |
| MB-wide-rim+limiter3 | MB-wide-rim with limiter 3 (Woodward) | 24x76 of 30 m | holds | -0.03 | -0.03 | 7.2 | 232 |
| MB-wide-rim+limiter4 | MB-wide-rim with limiter 4 (van Leer) | 24x76 of 30 m | holds | -0.09 | -0.09 | 5.5 | 128 |
| MB-wide-rim+cfl0.1 | MB-wide-rim with CFL number 0.1 | 24x76 of 30 m | breaks | -9.37 | -9.37 | 19.5 | 337 |
| MB-wide-rim+turn1 | MB-wide-rim turned by 90 degrees | 76x24 of 30 m | leaks | -0.68 | -0.68 | 7.0 | 98 |
| MB-wide-rim+turn2 | MB-wide-rim turned by 180 degrees | 24x76 of 30 m | leaks | -0.86 | -0.86 | 6.8 | 100 |
| MB-wide-rim+turn3 | MB-wide-rim turned by 270 degrees | 76x24 of 30 m | leaks | -0.86 | -0.86 | 6.8 | 100 |
| MB-wide-rim+turn4 | MB-wide-rim mirrored north to south | 24x76 of 30 m | leaks | -0.68 | -0.68 | 7.0 | 98 |
| MB-wide-rim+fluid | MB-wide-rim with no friction: a fluid | 24x76 of 30 m | breaks | -5.28 | -5.28 | 7.2 | 212 |
| MB-wide-rim+defaults | MB-wide-rim with every optional switch left out | 24x76 of 30 m | leaks | -0.68 | -0.68 | 7.0 | 98 |
| MB-wide-rim+ctopo1 | MB-wide-rim with depths across the slope, ctopo 1 | 24x76 of 30 m | leaks | +1.97 | +1.03 | 6.6 | 102 |
| MG | a valley with sides of 30 % and no cliff, no rim, nothing near the edge | 30x80 of 30 m | breaks | -2.67 | -2.67 | 0.1 | 40 |
| MG-rim | MG inside the plan's rim of 2 cells | 34x84 of 30 m | leaks | -0.81 | -0.81 | 0.1 | 61 |
| MG-long | MG for 150 s: the water reaches the lower edge | 30x80 of 30 m | breaks | -16.36 | -16.36 | 0.1 | 97 |
| MG-far | MG with the pool 25 cells from the upper end, for 40 s | 30x80 of 30 m | holds | -0.00 | -0.00 | 0.1 | 27 |
| MG-far+limiter3 | MG with the pool 25 cells from the upper end, for 40 s+limiter3 | 30x80 of 30 m | holds | +0.00 | +0.00 | 0.0 | 109 |
