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
| K2-12 | K0 with a step of 12 m down to the east, 6 cells from the block | 40x40 of 10 m | leaks | -0.86 | -0.86 | 0.0 | 24 |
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
| R-K4-against+csurface1 | K4-against with surface control 1 | 40x40 of 10 m | breaks | +4.11 | +4.11 | 0.0 | 11 |
| R-K4-against+csurface2 | K4-against with surface control 2 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+csurface3 | K4-against with surface control 3, which the source knows and the help does not | 40x40 of 10 m | breaks | +4.11 | +4.11 | 0.0 | 11 |
| R-K4-against+cstopping1 | K4-against with stopping control 1 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+cstopping2 | K4-against with stopping control 2 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+cstopping3 | K4-against with stopping control 3 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+clayers1 | K4-against with layer control 1 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+cdispersion1 | K4-against with dispersion control 1 | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+deformation0 | K4-against with deformation 0 | 40x40 of 10 m | breaks | -4.81 | -4.81 | 0.0 | 584 |
| R-K4-against+limiter2 | K4-against with limiter 2 | 40x40 of 10 m | breaks | +6.60 | +6.60 | 0.0 | 12 |
| R-K4-against+limiter4 | K4-against with limiter 4 | 40x40 of 10 m | breaks | +6.52 | +6.52 | 0.0 | 11 |
| R-K4-against+cfl0.5 | K4-against with CFL number 0.5 | 40x40 of 10 m | breaks | +8.01 | +8.01 | 0.0 | 10 |
| R-K4-against+cfl0.1 | K4-against with CFL number 0.1 | 40x40 of 10 m | breaks | +2.80 | +2.80 | 0.0 | 26 |
| R-K4-against+least1e-2 | K4-against with least depth 0.01 m | 40x40 of 10 m | breaks | +7.20 | +7.20 | 0.0 | 11 |
| R-K4-against+defaults | K4-against with every optional switch left out | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+ctopo1 | K4-against with depths across the slope, ctopo 1 | 40x40 of 10 m | breaks | +169.02 | +169.02 | 0.0 | 16 |
| R-K4-against+flag-k | K4-against with flag k | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+flag-t | K4-against with flag t | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+noflag-a | K4-against with without flag a | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+trelease-bed | K4-against with the bed as release time map (0 s on the ground) | 40x40 of 10 m | breaks | +115.05 | +115.05 | 0.0 | 14 |
| R-K4-against+tslide-bed | K4-against with the bed as map of the time of sliding | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+tstop-bed | K4-against with the bed as map of the stopping time | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+zones-bed | K4-against with the bed as zones map | | **no output** | | | | |
| R-K4-against+impactarea-depth | K4-against with the depth as observed impact area | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-K4-against+phases3 | K4-against with three phases, the water given as phase 1, all material values left out | 40x40 of 10 m | breaks | -100.00 | -100.00 | 0.0 | 37 |
| R-K4-against+phases3-hrelease | K4-against with three phases, the water given as hrelease, all material values left out | | **no output** | | | | |
| R-MF-rim2+csurface1 | MF-rim2 with surface control 1 | 12x44 of 30 m | breaks | +7.31 | +7.31 | 0.0 | 76 |
| R-MF-rim2+csurface2 | MF-rim2 with surface control 2 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+csurface3 | MF-rim2 with surface control 3, which the source knows and the help does not | 12x44 of 30 m | breaks | +7.31 | +7.31 | 0.0 | 76 |
| R-MF-rim2+cstopping1 | MF-rim2 with stopping control 1 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+cstopping2 | MF-rim2 with stopping control 2 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+cstopping3 | MF-rim2 with stopping control 3 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+clayers1 | MF-rim2 with layer control 1 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+cdispersion1 | MF-rim2 with dispersion control 1 | 12x44 of 30 m | breaks | +16.12 | +14.01 | 0.0 | 101 |
| R-MF-rim2+deformation0 | MF-rim2 with deformation 0 | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+limiter2 | MF-rim2 with limiter 2 | 12x44 of 30 m | breaks | +23.26 | +22.80 | 0.0 | 83 |
| R-MF-rim2+limiter4 | MF-rim2 with limiter 4 | 12x44 of 30 m | breaks | +23.16 | +23.16 | 0.0 | 88 |
| R-MF-rim2+cfl0.5 | MF-rim2 with CFL number 0.5 | 12x44 of 30 m | breaks | +23.40 | +23.11 | 0.0 | 67 |
| R-MF-rim2+cfl0.1 | MF-rim2 with CFL number 0.1 | 12x44 of 30 m | breaks | +7.28 | +5.96 | 0.0 | 211 |
| R-MF-rim2+least1e-2 | MF-rim2 with least depth 0.01 m | 12x44 of 30 m | breaks | +20.76 | +19.18 | 0.0 | 79 |
| R-MF-rim2+defaults | MF-rim2 with every optional switch left out | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+ctopo1 | MF-rim2 with depths across the slope, ctopo 1 | 12x44 of 30 m | breaks | +90.40 | +89.91 | 0.0 | 98 |
| R-MF-rim2+flag-k | MF-rim2 with flag k | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+flag-t | MF-rim2 with flag t | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+noflag-a | MF-rim2 with without flag a | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+aoi-same | MF-rim2 with aoicoords naming the raster's own bounds | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+trelease-bed | MF-rim2 with the bed as release time map (0 s on the ground) | 12x44 of 30 m | breaks | +122.73 | +122.73 | 0.0 | 107 |
| R-MF-rim2+tslide-bed | MF-rim2 with the bed as map of the time of sliding | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+tstop-bed | MF-rim2 with the bed as map of the stopping time | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+zones-bed | MF-rim2 with the bed as zones map | | **no output** | | | | |
| R-MF-rim2+impactarea-depth | MF-rim2 with the depth as observed impact area | 12x44 of 30 m | breaks | +20.16 | +19.28 | 0.0 | 79 |
| R-MF-rim2+phases3 | MF-rim2 with three phases, the water given as phase 1, all material values left out | 12x44 of 30 m | breaks | -100.00 | -100.00 | 0.0 | 48 |
| R-MF-rim2+phases3-hrelease | MF-rim2 with three phases, the water given as hrelease, all material values left out | | **no output** | | | | |
| R-MA+csurface1 | MA with surface control 1 | 24x64 of 30 m | leaks | +1.06 | -0.02 | 0.0 | 165 |
| R-MA+csurface2 | MA with surface control 2 | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+csurface3 | MA with surface control 3, which the source knows and the help does not | 24x64 of 30 m | leaks | +1.06 | -0.02 | 0.0 | 165 |
| R-MA+cstopping1 | MA with stopping control 1 | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+cstopping2 | MA with stopping control 2 | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+cstopping3 | MA with stopping control 3 | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+clayers1 | MA with layer control 1 | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+cdispersion1 | MA with dispersion control 1 | 24x64 of 30 m | breaks | +24.31 | +24.31 | 0.0 | 52 |
| R-MA+deformation0 | MA with deformation 0 | 24x64 of 30 m | breaks | +30.15 | +30.15 | 0.0 | 91 |
| R-MA+limiter2 | MA with limiter 2 | 24x64 of 30 m | breaks | +24.51 | +24.51 | 0.0 | 55 |
| R-MA+limiter4 | MA with limiter 4 | 24x64 of 30 m | breaks | +25.28 | +25.28 | 0.0 | 55 |
| R-MA+cfl0.5 | MA with CFL number 0.5 | 24x64 of 30 m | breaks | +27.44 | +27.44 | 0.0 | 50 |
| R-MA+cfl0.1 | MA with CFL number 0.1 | 24x64 of 30 m | breaks | +8.92 | +7.24 | 0.0 | 99 |
| R-MA+least1e-2 | MA with least depth 0.01 m | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+defaults | MA with every optional switch left out | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+ctopo1 | MA with depths across the slope, ctopo 1 | 24x64 of 30 m | breaks | +143.56 | +143.56 | 0.0 | 40 |
| R-MA+flag-k | MA with flag k | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+flag-t | MA with flag t | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+noflag-a | MA with without flag a | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MA+aoi-same | MA with aoicoords naming the raster's own bounds | 24x64 of 30 m | breaks | +24.28 | +24.28 | 0.0 | 52 |
| R-MB+csurface1 | MB with surface control 1 | 12x64 of 30 m | breaks | -33.92 | -33.92 | 12.7 | 125 |
| R-MB+csurface2 | MB with surface control 2 | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+csurface3 | MB with surface control 3, which the source knows and the help does not | 12x64 of 30 m | breaks | -33.92 | -33.92 | 12.7 | 125 |
| R-MB+cstopping1 | MB with stopping control 1 | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+cstopping2 | MB with stopping control 2 | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+cstopping3 | MB with stopping control 3 | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+clayers1 | MB with layer control 1 | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+cdispersion1 | MB with dispersion control 1 | 12x64 of 30 m | breaks | -31.28 | -31.28 | 13.2 | 124 |
| R-MB+deformation0 | MB with deformation 0 | 12x64 of 30 m | breaks | -25.69 | -25.69 | 13.7 | 124 |
| R-MB+limiter2 | MB with limiter 2 | 12x64 of 30 m | breaks | -14.57 | -14.57 | 13.3 | 125 |
| R-MB+limiter4 | MB with limiter 4 | 12x64 of 30 m | breaks | -41.32 | -41.32 | 14.0 | 197 |
| R-MB+cfl0.5 | MB with CFL number 0.5 | 12x64 of 30 m | breaks | -12.22 | -12.10 | 13.5 | 99 |
| R-MB+cfl0.1 | MB with CFL number 0.1 | 12x64 of 30 m | breaks | -88.82 | -88.82 | 2.6 | 506 |
| R-MB+least1e-2 | MB with least depth 0.01 m | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+defaults | MB with every optional switch left out | 12x64 of 30 m | breaks | -31.23 | -31.23 | 13.2 | 124 |
| R-MB+ctopo1 | MB with depths across the slope, ctopo 1 | 12x64 of 30 m | breaks | +23.05 | +23.05 | 14.9 | 80 |
| R-MB+flag-k | MB with flag k | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+flag-t | MB with flag t | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+noflag-a | MB with without flag a | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+aoi-same | MB with aoicoords naming the raster's own bounds | 12x64 of 30 m | breaks | -31.24 | -31.24 | 13.2 | 124 |
| R-MB+limiter3 | MB with limiter 3 | 12x64 of 30 m | breaks | +10.01 | +10.01 | 14.0 | 124 |
| R-MD+csurface1 | MD with surface control 1 | 18x64 of 30 m | breaks | -58.15 | -58.15 | 0.9 | 240 |
| R-MD+csurface2 | MD with surface control 2 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+csurface3 | MD with surface control 3, which the source knows and the help does not | 18x64 of 30 m | breaks | -67.27 | -67.27 | 0.7 | 333 |
| R-MD+cstopping1 | MD with stopping control 1 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+cstopping2 | MD with stopping control 2 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+cstopping3 | MD with stopping control 3 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+clayers1 | MD with layer control 1 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+cdispersion1 | MD with dispersion control 1 | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+deformation0 | MD with deformation 0 | 18x64 of 30 m | breaks | -39.66 | -39.66 | 0.7 | 239 |
| R-MD+limiter2 | MD with limiter 2 | 18x64 of 30 m | breaks | -69.81 | -69.81 | 0.7 | 545 |
| R-MD+limiter4 | MD with limiter 4 | 18x64 of 30 m | breaks | -50.97 | -50.97 | 0.6 | 298 |
| R-MD+cfl0.5 | MD with CFL number 0.5 | 18x64 of 30 m | breaks | -55.23 | -55.23 | 0.8 | 204 |
| R-MD+cfl0.1 | MD with CFL number 0.1 | 18x64 of 30 m | breaks | -89.91 | -89.91 | 0.5 | 715 |
| R-MD+least1e-2 | MD with least depth 0.01 m | 18x64 of 30 m | breaks | -57.99 | -57.99 | 0.9 | 243 |
| R-MD+defaults | MD with every optional switch left out | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+ctopo1 | MD with depths across the slope, ctopo 1 | 18x64 of 30 m | breaks | -47.65 | -47.65 | 0.6 | 262 |
| R-MD+flag-k | MD with flag k | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+flag-t | MD with flag t | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+noflag-a | MD with without flag a | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-MD+aoi-same | MD with aoicoords naming the raster's own bounds | 18x64 of 30 m | breaks | -57.95 | -57.95 | 0.9 | 243 |
| R-rings-30x50 | uneven water on all of a slope, 30 x 50 cells of 10 m | 30x50 of 10 m | breaks | -10.58 | -10.58 | 0.0 | 2 |
| R-rings-50x30 | uneven water on all of a slope, 50 x 30 cells of 10 m | 50x30 of 10 m | breaks | -10.68 | -10.68 | 0.0 | 2 |
| R-rings-fine | uneven water on all of a slope, 30 x 50 cells of 2.5 m | 30x50 of 2.5 m | breaks | -10.49 | -10.49 | 0.0 | 7 |
| R-rings-coarse | uneven water on all of a slope, 30 x 50 cells of 60 m | 30x50 of 60 m | breaks | -10.49 | -10.49 | 0.0 | 2 |
| R-rings-dry6 | R-rings-30x50 with the outer 6 cells dry | 30x50 of 10 m | breaks | -2.55 | -2.55 | 0.0 | 6 |
| MB-wide-rim+csurface1 | MB-wide-rim with surface control 1 | 24x76 of 30 m | leaks | -0.67 | -0.67 | 7.1 | 98 |
| R-K4-against+csurface1+cfl0.1 | K4-against with surface control 1 and CFL number 0.1 | 40x40 of 10 m | breaks | +2.04 | +2.04 | 0.0 | 26 |
| R-K4-against+csurface1+cfl0.5 | K4-against with surface control 1 and CFL number 0.5 | 40x40 of 10 m | breaks | +4.84 | +4.84 | 0.0 | 10 |
| R-K4-against+csurface1+limiter3 | K4-against with surface control 1 and limiter 3 | 40x40 of 10 m | breaks | +3.99 | +3.99 | 0.0 | 12 |
| R-K4-against+csurface1+limiter2 | K4-against with surface control 1 and limiter 2 | 40x40 of 10 m | breaks | +4.40 | +4.40 | 0.0 | 12 |
| R-MA+csurface1+cfl0.1 | MA with surface control 1 and CFL number 0.1 | 24x64 of 30 m | breaks | -3.68 | -3.68 | 0.0 | 205 |
| R-MA+csurface1+cfl0.5 | MA with surface control 1 and CFL number 0.5 | 24x64 of 30 m | leaks | +1.12 | +0.82 | 0.0 | 164 |
| R-MA+csurface1+limiter3 | MA with surface control 1 and limiter 3 | 24x64 of 30 m | leaks | +0.96 | -0.09 | 0.0 | 167 |
| R-MA+csurface1+limiter2 | MA with surface control 1 and limiter 2 | 24x64 of 30 m | leaks | +1.05 | -0.11 | 0.0 | 155 |
| R-MB+csurface1+cfl0.1 | MB with surface control 1 and CFL number 0.1 | 12x64 of 30 m | breaks | -88.88 | -88.88 | 2.6 | 508 |
| R-MB+csurface1+cfl0.5 | MB with surface control 1 and CFL number 0.5 | 12x64 of 30 m | breaks | -14.78 | -14.78 | 13.1 | 99 |
| R-MB+csurface1+limiter3 | MB with surface control 1 and limiter 3 | 12x64 of 30 m | breaks | +4.61 | +4.61 | 15.7 | 142 |
| R-MB+csurface1+limiter2 | MB with surface control 1 and limiter 2 | 12x64 of 30 m | breaks | -16.51 | -16.51 | 13.0 | 125 |
| R-MD+csurface1+cfl0.1 | MD with surface control 1 and CFL number 0.1 | 18x64 of 30 m | breaks | -89.97 | -89.97 | 0.5 | 714 |
| R-MD+csurface1+cfl0.5 | MD with surface control 1 and CFL number 0.5 | 18x64 of 30 m | breaks | -55.41 | -55.41 | 0.8 | 199 |
| R-MD+csurface1+limiter3 | MD with surface control 1 and limiter 3 | 18x64 of 30 m | breaks | -52.85 | -52.85 | 0.6 | 546 |
| R-MD+csurface1+limiter2 | MD with surface control 1 and limiter 2 | 18x64 of 30 m | breaks | -65.93 | -65.93 | 0.7 | 452 |
| R-MF-rim2+csurface1+cfl0.1 | MF-rim2 with surface control 1 and CFL number 0.1 | 12x44 of 30 m | breaks | +2.42 | +2.42 | 0.0 | 204 |
| R-MF-rim2+csurface1+cfl0.5 | MF-rim2 with surface control 1 and CFL number 0.5 | 12x44 of 30 m | breaks | +8.82 | +8.82 | 0.0 | 64 |
| R-MF-rim2+csurface1+limiter3 | MF-rim2 with surface control 1 and limiter 3 | 12x44 of 30 m | breaks | +8.58 | +8.58 | 0.0 | 86 |
| R-MF-rim2+csurface1+limiter2 | MF-rim2 with surface control 1 and limiter 2 | 12x44 of 30 m | breaks | +8.17 | +8.17 | 0.0 | 75 |
| R-MA-wide-rim+csurface1 | MA-wide-rim with surface control 1 | 36x76 of 30 m | leaks | -0.28 | -0.28 | 3.6 | 108 |
| R-MB-wide-rim+csurface1 | MB-wide-rim with surface control 1 | 24x76 of 30 m | leaks | -0.67 | -0.67 | 7.1 | 98 |
| R-K4-against-wide-rim+csurface1 | K4-against-wide-rim with surface control 1 | 52x52 of 10 m | holds | -0.07 | -0.07 | 3.6 | 29 |
| R-MF-rim8+csurface1 | MF-rim8 with surface control 1 | 24x56 of 30 m | leaks | -0.15 | -0.15 | 2.8 | 212 |
| R-step-long | S-down12-east for 24 s | 40x80 of 10 m | leaks | -0.61 | -0.61 | 0.0 | 29 |
| R-step-stairs | twenty steps of 2 m down, one every 2 cells, east of the block, 12 s | 40x80 of 10 m | holds | -0.01 | -0.01 | 0.0 | 13 |
| R-step-stairs-even | R-step-stairs with an even slope of the same fall in place of the steps | 40x80 of 10 m | holds | -0.00 | -0.00 | 0.0 | 13 |
| R-step-thin | a block 0.5 m deep, a step of 12 m down one cell east of it, 12 s | 40x80 of 10 m | holds | -0.05 | -0.03 | 0.0 | 14 |
| R-step-fine | cells of 2.5 m: a block 1 m deep, a step of 3 m down 6 cells east of it, 6 s | 40x80 of 2.5 m | holds | -0.02 | +0.00 | 0.0 | 12 |
| R-step-along | a slope of 10 % to the east, its northern half 12 m higher; the block on the high side beside the step, 10 s | 40x80 of 10 m | leaks | -0.13 | -0.13 | 0.0 | 19 |
| R-step-lake | a lake at rest in a bowl with sides of 10 %, a step of 4 m under water, 60 s | 80x80 of 10 m | holds | -0.00 | -0.00 | 0.0 | 53 |
| R-bowl-lake | R-step-lake without the step | 80x80 of 10 m | leaks | +0.11 | +0.11 | 0.0 | 27 |
| R-step-wide0 | 80 x 80 cells: a block 4 m deep, a step of 0 m down to the east 6 cells from it, 30 s | 80x80 of 10 m | holds | -0.01 | +0.01 | 0.0 | 19 |
| R-step-wide12 | 80 x 80 cells: a block 4 m deep, a step of 12 m down to the east 6 cells from it, 30 s | 80x80 of 10 m | holds | -0.01 | -0.01 | 0.0 | 37 |
| R-step-wide60 | 80 x 80 cells: a block 4 m deep, a step of 60 m down to the east 6 cells from it, 30 s | 80x80 of 10 m | holds | -0.01 | -0.00 | 0.0 | 66 |
| R-step-wide12-thin | 80 x 80 cells: a block 1 m deep, a step of 12 m down to the east 6 cells from it, 30 s | 80x80 of 10 m | holds | +0.02 | -0.01 | 0.0 | 13 |
| R-bowl-lake-300s | R-bowl-lake for 300 s | 80x80 of 10 m | leaks | +0.50 | +0.50 | 0.0 | 133 |
| R-K4-against-rim20+csurface1 | K4-against-rim20 with surface control 1 | 76x76 of 10 m | holds | -0.02 | -0.01 | 4.1 | 160 |
| R-K4-against-rim20+csurface2 | K4-against-rim20 with surface control 2 | 76x76 of 10 m | holds | -0.02 | -0.02 | 4.1 | 160 |
| R-K4-against-rim20+csurface3 | K4-against-rim20 with surface control 3, which the source knows and the help does not | 76x76 of 10 m | holds | -0.02 | -0.01 | 3.1 | 161 |
| R-K4-against-rim20+cstopping2 | K4-against-rim20 with stopping control 2 | 76x76 of 10 m | holds | -0.02 | -0.02 | 4.1 | 160 |
| R-K4-against-rim20+cfl0.5 | K4-against-rim20 with CFL number 0.5 | 76x76 of 10 m | holds | -0.02 | -0.02 | 3.6 | 134 |
| R-K4-against-rim20+least1e-2 | K4-against-rim20 with least depth 0.01 m | 76x76 of 10 m | leaks | -0.28 | -0.28 | 3.4 | 158 |
| R-K4-against-rim20+limiter3 | K4-against-rim20 with limiter 3 | 76x76 of 10 m | holds | -0.01 | -0.01 | 1.0 | 590 |
| R-MA-level-wide-rim+csurface1 | MA-level-wide-rim with surface control 1 | 36x76 of 30 m | leaks | -0.16 | -0.16 | 1.1 | 90 |
| R-MA-level-wide-rim+csurface2 | MA-level-wide-rim with surface control 2 | 36x76 of 30 m | leaks | -0.16 | -0.16 | 1.1 | 90 |
| R-MA-level-wide-rim+csurface3 | MA-level-wide-rim with surface control 3, which the source knows and the help does not | 36x76 of 30 m | leaks | -0.11 | -0.11 | 0.1 | 68 |
| R-MA-level-wide-rim+cstopping2 | MA-level-wide-rim with stopping control 2 | 36x76 of 30 m | leaks | -0.16 | -0.16 | 1.1 | 90 |
| R-MA-level-wide-rim+cfl0.5 | MA-level-wide-rim with CFL number 0.5 | 36x76 of 30 m | leaks | -0.11 | -0.11 | 0.8 | 75 |
| R-MA-level-wide-rim+least1e-2 | MA-level-wide-rim with least depth 0.01 m | 36x76 of 30 m | leaks | -0.16 | -0.16 | 1.1 | 90 |
| R-MA-level-wide-rim+limiter3 | MA-level-wide-rim with limiter 3 | 36x76 of 30 m | holds | -0.00 | -0.00 | 1.4 | 237 |
| R-MD-wide-rim+csurface3 | MD-wide-rim with surface control 3, which the source knows and the help does not | 30x76 of 30 m | breaks | -31.63 | -31.63 | 8.9 | 422 |
| R-MD-wide-rim+cfl0.5 | MD-wide-rim with CFL number 0.5 | 30x76 of 30 m | leaks | -1.19 | -1.19 | 5.2 | 308 |
| R-MD-wide-rim+cfl0.5+limiter3 | MD-wide-rim with CFL number 0.5 and limiter 3 | 30x76 of 30 m | holds | -0.01 | -0.01 | 1.7 | 503 |
| R-K4-against+aoi-same | K4-against with aoicoords naming the raster's own bounds | 40x40 of 10 m | breaks | +7.13 | +7.13 | 0.0 | 11 |
| R-MA+cellsize-1/4 | MA with cellsize 1/4 of the raster's | | **no output** | | | | |
| R-MB+cellsize-1/4 | MB with cellsize 1/4 of the raster's | | **no output** | | | | |
| R-MD+cellsize-1/4 | MD with cellsize 1/4 of the raster's | | **no output** | | | | |
| R-MF-rim2+cellsize-1/4 | MF-rim2 with cellsize 1/4 of the raster's | | **no output** | | | | |
| R-MA-rim10 | MA with the rim 10 cells wide | 40x80 of 30 m | holds | -0.09 | -0.09 | 3.7 | 108 |
| R-MB-rim10 | MB with the rim 10 cells wide | 28x80 of 30 m | leaks | -0.24 | -0.24 | 7.5 | 98 |
| R-MD-rim10 | MD with the rim 10 cells wide | 34x80 of 30 m | leaks | -0.81 | -0.81 | 6.7 | 377 |
