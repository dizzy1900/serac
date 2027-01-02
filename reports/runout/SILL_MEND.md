# Flow that meets a rise in the valley floor: the causes, and a mend that is not yet one

**Solver `serac-swe-voellmy` v0.7.0. NOT r.avaflow. Every bed here is made up. AI agents wrote the plan, the programs, the
runs and this page, and no person has reviewed any of it.** No run was made on the Langtang corridor or on an event of the
benchmark, and no arrival or reach there was read, computed or written. Nothing of `solver.py`, `solver_kernel.py` or
`params.py` was changed, no bound and no default. The switches are experiments in `solver_mend.py`, all off unless asked for.

The plan is `SILL_MEND_PLAN.md`, committed before any program. The record is `sill_mend_v0.7.0.json`. Every table below is
made from that record by `scripts/runout_sill_mend_report.py`, and a test fails if one is not.

## 1. In short

1. **Sill (gap 298, the late side): the cause is found.** The surge loses its height on the way to the sill, not at the sill.
   The solver carries the speed of the flow from cell to cell without a slope (first order), and that flattens a surge a
   little at every step. Handing the coarse solver the fine state when the front is at the foot of the sill removes the
   whole error; handing it over after 5 s leaves it. Giving the speed a limited slope (`velocity slopes`) removes most of it.
2. **Pools (gaps 212, 264, 294, the early side): the cause is found.** The same smearing, acting the other way. The flux's
   own diffusion carries thin, slow water over a crest it cannot climb. Scaling that diffusion to a quarter almost removes
   the error. The length of the time step is a small part on these beds.
3. **Pass (gap 252): the fault is not shown to be one.** Where a formula exists (how high water of a given depth climbs an
   endless slope without friction), v0.7.0 on fine cells reaches the exact height and the independent scheme, which was
   the reference of gap 252, does not settle on it. Against the exact value v0.7.0 on 60 and 30 m cells climbs **too little**,
   which is the late side. Whether a pass is crossed too early is therefore not known, and no mend was found.
4. **One setting follows from the causes**: `velocity slopes` + `slopes at rest` + `wide slopes`. With the grid at four places
   it brings all four sills inside the plan's limit at both cell sizes, and the pools inside or near it at 30 m. At 60 m the
   pools stay wrong by up to a quarter of the depth, and just above the limit a sill is still crossed up to 87 % late.
5. **It is not a mend as it stands.** It loses twelve of the solver's own tests that v0.7.0 meets and gains eight (section 8):
   noise on a fast flow decays much more slowly, a stopped deposit creeps, and flow that is not along the grid gets worse in
   two cases. On one of five beds with a slab beside a drop it sends much more over than v0.7.0 does (section 7).
6. **Recommendation (ADR-0054, proposed): a warning at places behind a rise now, and no new solver version from this work.**
   The setting is the best-founded start for a next version, which the owner would have to ask for.

## 2. What was measured

Arrival is read as before (mean depth over 60 m above 0.5 m; on the wavy floors 0.3 m in a cell at or beyond the station).
Where the flow only just crosses, a time is a poor measure: a small error in depth gives any error in time, or "never". So the
main measure is **the limit**: the depth of the release, or for a pass its height as a share of the head of the flow, at
which the flow only just arrives. The error of a limit is given in per cent of the depth, or in hundredths of the head, and
**plus is the late side**: the run needs more water, or a lower pass, than the reference.

The beds are P1 to P3 (passes), S1 to S4 (sills), W1 to W3 (wavy floors with hollows), all strips along the grid. Limits on
60 and 30 m cells are found to 1 % (0.01 of a share), so an error of 0.9 in the tables is one step of the search and means
"none seen".

## 3. The reference was checked first

The reference is the independent scheme of `scripts/runout_independent_1d.py` on 3.75 m cells.

**Steady flow over a rise, critical on the crest.** Discharge over the exact value `(2/3)^(3/2) sqrt(g) H^(3/2)`:

<!-- table critical -->
| Rise | Run | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|---|
| ramp of 150 m | independent scheme | 0.87 | 0.90 | 0.95 | 0.98 | 0.99 |
| ramp of 150 m | v0.7.0 | 0.94 | 0.89 | 0.94 | 0.95 | 0.97 |
| ramp of 150 m | velocity, at rest, wide | 1.12 | 0.98 |  |  |  |
| smooth hump | independent scheme | 0.85 | 0.98 | 1.00 | 1.00 | 1.00 |
| smooth hump | v0.7.0 | 1.04 | 0.99 | 0.97 | 0.98 | 0.99 |
| smooth hump | velocity, at rest, wide | 1.25 | 1.02 |  |  |  |
| wall | independent scheme | 0.82 | 0.75 | 0.75 | 0.75 | 0.75 |
| wall | v0.7.0 | 0.84 | 0.82 | 0.82 | 0.82 | 0.82 |
| wall | velocity, at rest, wide | 0.88 | 0.91 |  |  |  |
<!-- end -->

On a ramp and on a smooth hump both schemes come to the formula as the cells get smaller. At a wall they do not: they settle on
two different values, 0.75 and 0.82. The formula assumes no loss of energy, a wall has one, and the equations do not say how
much. **At a wall there is no reference.**

**A sheet sent up a slope to half its head.** Depth and discharge on the level top against the exact values, in per cent:

<!-- table climb -->
| Run | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|
| independent scheme | -6.9, -12.3 | +7.6, +3.1 | +1.0, +0.2 | +0.2, 0.0 | 0.0, 0.0 |
| v0.7.0 | -9.1, -6.6 | -4.3, -2.9 | -2.2, -1.3 | -0.8, -0.5 | -0.1, -0.1 |
| velocity, at rest, wide | +1.6, +1.1 | +1.9, +1.2 |  |  |  |
<!-- end -->

**How high water of a given depth climbs** (added after the plan; departure 6). A block sent up an endless even slope without
friction has an exact answer, because on an even slope the equations are those of a level floor seen from a frame that is
slowed down. The table gives the height reached by water at least so deep, as a share of the head, against the height of one
cell (`slope * dx`; on such a slope nothing else counts):

<!-- table tip -->
| Run | Water at least | 12 m | 6 m | 3 m | 1.5 m | 0.75 m | 0.375 m |
|---|---|---|---|---|---|---|---|
| **exact** | 0.5 m | **1.32** | **1.32** | **1.32** | **1.32** | **1.32** | **1.32** |
| independent scheme | 0.5 m | 0.35 | 0.80 | 1.09 | 1.27 | 1.41 | 1.48 |
| v0.7.0 with `cos(theta)` = 1 | 0.5 m | 1.04 | 1.14 | 1.23 | 1.27 | 1.32 | 1.31 |
| v0.7.0 | 0.5 m | 1.18 | 1.14 | 1.23 | 1.27 and 1.29 | 1.31 and 1.33 | 1.32 |
| velocity, at rest, wide | 0.5 m | 1.04 | 1.14 | 1.33 |  |  |  |
| **exact** | 1 m | **1.17** | **1.17** | **1.17** | **1.17** | **1.17** | **1.17** |
| independent scheme | 1 m | 0.35 | 0.80 | 1.09 | 1.27 | 1.37 | 1.18 |
| v0.7.0 with `cos(theta)` = 1 | 1 m | 1.04 | 1.14 | 1.20 | 1.20 | 1.21 | 1.22 |
| v0.7.0 | 1 m | 1.18 | 1.14 | 1.20 and 1.23 | 1.22 and 1.24 | 1.22 and 1.23 | 1.22 |
| velocity, at rest, wide | 1 m | 1.04 | 1.14 | 1.23 |  |  |  |
| **exact** | 0.1 m | **1.53** | **1.53** | **1.53** | **1.53** | **1.53** | **1.53** |
| independent scheme | 0.1 m | 0.35 | 0.80 | 1.13 | 1.27 | 1.41 | 1.50 |
| v0.7.0 with `cos(theta)` = 1 | 0.1 m | 1.04 | 1.14 | 1.23 | 1.27 | 1.32 | 1.34 |
| v0.7.0 | 0.1 m | 1.18 | 1.14 | 1.23 | 1.29 and 1.31 | 1.33 and 1.35 | 1.35 |
| velocity, at rest, wide | 0.1 m | 1.04 | 1.14 | 1.33 |  |  |  |
<!-- end -->

v0.7.0 comes to the exact share for water 0.5 m deep and is 0.05 to 0.07 above it for 1 m; the thinnest tip, 0.1 m, it
does not carry as high as the formula. The independent scheme does not come to the exact share: it is far
too low on coarse cells and passes the exact value on fine ones, without settling. Its way of balancing the bed is known to
lose the pull of gravity where the water is thinner than the step between two cells, which is the case at a thin front on a
steep slope. **So at a pass the independent scheme is not a reference, and this solver on fine cells is the better one.** The
formula is for an endless slope; a pass has a toe and a crest, so this is a strong hint and not a proof.

**What rests must pass nothing.** Volume over the crest from a wedge at rest, in m² per metre of width, within 6,000 s:

<!-- table wedge -->
| Surface falls by | Run | 60 m | 30 m | 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|---|
| 0.8 of `mu` | independent scheme | 11.98 | 17.98 | 13.88 | 4.12 | 0.62 |
| 0.8 of `mu` | v0.7.0 | 0.00 | 0.00 | 0.00 | 0.00 |  |
| 0.5 of `mu` | independent scheme | 1.72 | 11.07 | 7.97 | 2.06 | 0.28 |
| 0.5 of `mu` | v0.7.0 | 0.00 | 0.00 | 0.00 | 0.00 |  |
<!-- end -->

The reference has no rule for rest and creeps, less on finer cells; on 3.75 m cells it stays below the 3 m² that the plan
allowed.

**The limits as the cells get smaller.** The independent scheme on six cell sizes, and v0.7.0 on fine cells:

<!-- table reference -->
| Bed | 60 m | 30 m | 15 m | 7.5 m | 3.75 m | 1.875 m | Settled | v0.7.0, 15 m | 7.5 m | 3.75 m |
|---|---|---|---|---|---|---|---|---|---|---|
| P1, first surge | 1.106 | 1.106 | 1.146 | 1.163 | 1.172 | 1.174 | yes | 1.228 | 1.256 | 1.275 |
| P1 | 1.125 | 1.200 | 1.221 | 1.240 | 1.256 | 1.263 | yes | 1.247 | 1.256 | 1.275 |
| P2, first surge | 0.909 | 1.041 | 1.064 | 1.092 | 1.109 | 1.113 | yes | 1.228 | 1.247 | 1.266 |
| P2 | 0.938 | 1.097 | 1.153 | 1.167 | 1.184 | 1.191 | yes | 1.228 | 1.247 | 1.266 |
| P3, first surge | 1.134 | 1.125 | 1.177 | 1.200 | 1.209 | 1.205 | yes | 1.266 | 1.303 | 1.331 |
| P3 | 1.163 | 1.228 | 1.259 | 1.291 | 1.296 | 1.296 | yes | 1.294 | 1.303 | 1.331 |
| P4, first surge | -0.912 | -0.912 | -0.891 | -0.884 | -0.884 | -0.884 | yes | -0.884 | -0.884 | -0.884 |
| P4 | -0.542 | -0.627 | -0.656 | -0.670 | -0.670 | -0.670 | yes | -0.656 | -0.684 | -0.684 |
| S1 | 31.50 | 31.01 | 31.18 | 32.14 | 32.47 | 32.47 | yes | 33.43 | 33.11 |  |
| S2 | 42.27 | 41.83 | 43.03 | 44.88 | 45.09 | 45.09 | yes | 45.97 | 45.97 |  |
| S3 | 76.01 | 75.30 | 74.59 | 74.24 | 73.89 | 73.89 | yes | 75.30 | 75.30 |  |
| S4 | 59.14 | 59.14 | 58.86 | 58.58 | 58.58 | 58.58 | yes | 59.70 | 59.14 |  |
| W1 | 8.29 | 8.51 | 8.57 | 8.57 | 8.57 | 8.51 | yes | 7.39 | 7.56 |  |
| W2 | 6.04 | 6.54 | 6.60 | 6.66 | 6.60 | 6.60 | yes | 5.76 | 5.81 |  |
| W3 | 3.77 | 4.49 | 4.68 | 4.72 | 4.76 | 4.76 | yes | 4.04 | 4.14 |  |
<!-- end -->

Every limit of the reference moves by less than 1 % (0.01) from 3.75 to 1.875 m. v0.7.0 on 7.5 m cells is within about 2 %
of it on the sills and still about 12 to 13 % below it on the pools. On the passes the two schemes **move apart** as the
cells get smaller. P4 is not used: its flow does not reach the station over any pass (departure 1).

## 4. The causes

One thing was switched at a time, on P2, S1 and W2, with the grid at one place, at amounts just beyond the reference's limit
and well beyond it. Each cell of the three tables gives the arrival in seconds, then a measure that needs no threshold: the
volume beyond the crest of the pass, the greatest mean depth at the station of the sill, or how many of seven marks on the
wavy floor the water passed.

### 4.1 Sill: it arises on the way, by the smearing of the speed

<!-- table cause S1 -->
| Run | 1.05: 60 m | 1.05: 30 m | 1.25: 60 m | 1.25: 30 m |
|---|---|---|---|---|
| independent scheme, 3.75 m | 214; 0.70 m | 214; 0.70 m | 153; 2.23 m | 153; 2.23 m |
| independent scheme, same cells | 311; 0.55 m | 226; 0.69 m | 160; 2.25 m | 156; 2.24 m |
| v0.7.0 | never; 0.28 m | 342; 0.36 m | 177; 1.75 m | 165; 1.86 m |
| CFL number 0.3 |  |  |  |  |
| CFL number 0.2 | never; 0.26 m | 356; 0.33 m | 177; 1.71 m | 165; 1.85 m |
| CFL number 0.1 | never; 0.25 m | 368; 0.31 m | 177; 1.69 m | 165; 1.84 m |
| CFL number 0.05 |  |  |  |  |
| ground of a cell by its centre | never; 0.16 m | 342; 0.36 m | 180; 1.67 m | 165; 1.86 m |
| ground of a cell by its top | never; 0.13 m | 636; 0.34 m | 181; 1.83 m | 166; 1.99 m |
| `all slope` | never; 0.32 m | 293; 0.41 m | 177; 1.74 m | 164; 1.89 m |
| `dry 0.001` | never; 0.29 m | 340; 0.36 m | 177; 1.76 m | 164; 1.86 m |
| `exact friction`, `centred drive` | never; 0.25 m | 363; 0.33 m | 177; 1.72 m | 165; 1.84 m |
| `first order` | never; 0.09 m | never; 0.18 m | 170; 1.30 m | 161; 1.47 m |
| `no bare step` | never; 0.28 m | 342; 0.37 m | 177; 1.77 m | 165; 1.86 m |
| `no cosine` | never; 0.28 m | 343; 0.36 m | 177; 1.75 m | 165; 1.86 m |
| `no fall gain` | never; 0.29 m | 350; 0.38 m | 178; 1.80 m | 165; 1.86 m |
| `no hold` | 470; 0.35 m | 317; 0.35 m | 177; 1.75 m | 165; 1.86 m |
| `no lift` | never; 0.28 m | 339; 0.38 m | 185; 1.66 m | 167; 1.80 m |
| `no pressure left out` | never; 0.23 m | 337; 0.41 m | 178; 1.87 m | 165; 1.92 m |
| `no slope part` | never; 0.22 m | 364; 0.33 m | 177; 1.76 m | 164; 1.86 m |
| `no toll` | never; 0.28 m | 339; 0.36 m | 176; 1.77 m | 164; 1.86 m |
| `plain` | never; 0.28 m | 342; 0.36 m | 177; 1.75 m | 165; 1.86 m |
| `slopes at rest` | never; 0.17 m | 371; 0.36 m | 176; 1.79 m | 164; 1.86 m |
| `toll always` | never; 0.05 m | never; 0.07 m | 206; 1.25 m | 173; 1.51 m |
| `two stages` | never; 0.06 m | never; 0.17 m | 189; 1.37 m | 170; 1.64 m |
| `velocity slopes` | 348; 0.53 m | 216; 0.77 m | 160; 2.24 m | 154; 2.07 m |
| `viscosity 0.25` | 326; 0.58 m | 264; 0.57 m | 165; 2.32 m | 160; 2.15 m |
| `viscosity 0.5` | 489; 0.45 m | 285; 0.50 m | 168; 2.14 m | 161; 2.06 m |
| `wide slopes` | never; 0.28 m | 335; 0.40 m | 178; 1.91 m | 165; 1.90 m |
<!-- end -->

The fine run of the reference up to a moment, then the coarse scheme from its state:

<!-- table handed -->
| Bed | Handed over | At, s | v0.7.0, 60 m | Independent, 60 m | v0.7.0, 30 m | Independent, 30 m |
|---|---|---|---|---|---|---|
| P2 | never handed over: the reference |  | 308; 634 m² |  |  |  |
| P2 | from the release: the whole run | 0 | 87; 890 m² | never; 0 m² | 78; 853 m² | never; 276 m² |
| P2 | after 5 s | 5 | 85; 912 m² | never; 0 m² | 77; 862 m² | never; 282 m² |
| P2 | after 30 s | 30 | 103; 691 m² | 341; 554 m² | 101; 689 m² | 315; 607 m² |
| P2 | after 40 s | 40 | 337; 596 m² | 321; 605 m² | 318; 604 m² | 311; 620 m² |
| P2 | after 50 s | 50 | 332; 624 m² | 320; 623 m² | 317; 627 m² | 310; 627 m² |
| P2 | after 60 s | 60 | 331; 626 m² | 320; 626 m² | 316; 634 m² | 310; 630 m² |
| P2 | front: toe | 6 | 85; 915 m² | never; 0 m² | 77; 866 m² | never; 283 m² |
| P2 | front: crest | 21 | 86; 948 m² | never; 200 m² | 78; 865 m² | 341; 441 m² |
| S1 | never handed over: the reference |  | 214; 0.70 m |  |  |  |
| S1 | from the release: the whole run | 0 | never; 0.28 m | 311; 0.55 m | 342; 0.36 m | 226; 0.69 m |
| S1 | after 5 s | 5 | 854; 0.34 m | 281; 0.62 m | 309; 0.43 m | 220; 0.74 m |
| S1 | after 10 s | 10 | 548; 0.39 m | 276; 0.64 m | 296; 0.46 m | 220; 0.75 m |
| S1 | after 20 s | 20 | 432; 0.46 m | 279; 0.63 m | 280; 0.51 m | 221; 0.73 m |
| S1 | after 30 s | 30 | 378; 0.51 m | 276; 0.63 m | 265; 0.56 m | 221; 0.73 m |
| S1 | after 45 s | 45 | 320; 0.64 m | 275; 0.64 m | 239; 0.65 m | 221; 0.73 m |
| S1 | front: 500 m before the foot | 65 | 270; 0.73 m | 277; 0.63 m | 228; 0.71 m | 221; 0.73 m |
| S1 | front: foot | 111 | 245; 0.80 m | 266; 0.66 m | 223; 0.74 m | 221; 0.73 m |
| S1 | front: crest | 131 | 238; 0.84 m | 263; 0.66 m | 222; 0.76 m | 220; 0.72 m |
<!-- end -->

- Handed the fine state when the front is 500 m before the foot, at the foot or at the crest, the coarse solver has no
  deficit left. Handed it after 5, 10, 20, 30 or 45 s, it has less and less of one. **The error is gathered along the whole
  way, most of it early, and none of it at the rise.** My guess in the plan gave "at the rise" two chances in five; it was
  wrong.
- Of the single switches only two reduce it: `velocity slopes`, and the flux's diffusion scaled down (`viscosity 0.5`,
  `0.25`). Both act on the same thing. `first order` makes it much worse, which is the same finding from the other side.
- Not a cause, each within a few hundredths of a metre: the height of the face (ground by centre or top, `all slope`, `no slope
  part`), the cut at a dry cell, the losses at a step (`no toll`, `no lift`, `no pressure left out`), and friction split from
  the fluxes.
- Shorter steps make it slightly worse (CFL numbers 0.2 and 0.1), and `two stages` makes it clearly worse. A reading of that,
  not measured apart: the error of a single forward step works against the smearing of the flux and hides a part of it;
  a shorter or a better step takes that away.
- The independent scheme on the same 60 m cells is late as well, by less.

By the plan's rule a cause is proved when switching it removes two thirds of the error of the limit at both cell sizes at
three of four places, and the hand-over agrees. `velocity slopes` alone was run with the grid at one place only (section 5):
there it takes the error of the limit on S1 from 6.6 to 1.9 % at 60 m and from 3.7 % to under 1 % at 30 m, and the same on
S2. The full setting of section 6, at four places, takes S1 from 5.6 to 6.6 % down to 0 to 2.8 % at 60 m. The hand-over
agrees. **So the cause is shown, and by the letter of the plan's rule it is proved at one place of the grid, not at three.**

### 4.2 Pools: the flux's diffusion carries water over crests

<!-- table cause W2 -->
| Run | 1.05: 60 m | 1.05: 30 m | 1.25: 60 m | 1.25: 30 m |
|---|---|---|---|---|
| independent scheme, 3.75 m | 2646; 7 of 7 | 2646; 7 of 7 | 1097; 7 of 7 | 1097; 7 of 7 |
| independent scheme, same cells | 1984; 7 of 7 | 2644; 7 of 7 | 1091; 7 of 7 | 1134; 7 of 7 |
| v0.7.0 | 863; 7 of 7 | 1256; 7 of 7 | 740; 7 of 7 | 932; 7 of 7 |
| CFL number 0.3 |  |  |  |  |
| CFL number 0.2 | 887; 7 of 7 | 1296; 7 of 7 | 741; 7 of 7 | 938; 7 of 7 |
| CFL number 0.1 | 894; 7 of 7 | 1303; 7 of 7 | 740; 7 of 7 | 938; 7 of 7 |
| CFL number 0.05 |  |  |  |  |
| ground of a cell by its centre | 932; 7 of 7 | 1284; 7 of 7 | 779; 7 of 7 | 945; 7 of 7 |
| ground of a cell by its top | 906; 7 of 7 | 1257; 7 of 7 | 769; 7 of 7 | 947; 7 of 7 |
| `all slope` | 862; 7 of 7 | 1250; 7 of 7 | 740; 7 of 7 | 932; 7 of 7 |
| `dry 0.001` | 862; 7 of 7 | 1252; 7 of 7 | 736; 7 of 7 | 928; 7 of 7 |
| `exact friction`, `centred drive` | 868; 7 of 7 | 1252; 7 of 7 | 743; 7 of 7 | 922; 7 of 7 |
| `first order` | 798; 7 of 7 | 1105; 7 of 7 | 639; 7 of 7 | 815; 7 of 7 |
| `no bare step` | 870; 7 of 7 | 1259; 7 of 7 | 735; 7 of 7 | 930; 7 of 7 |
| `no cosine` | 862; 7 of 7 | 1260; 7 of 7 | 736; 7 of 7 | 925; 7 of 7 |
| `no fall gain` | 950; 7 of 7 | 1282; 7 of 7 | 781; 7 of 7 | 948; 7 of 7 |
| `no hold` | 698; 7 of 7 | 1009; 7 of 7 | 621; 7 of 7 | 836; 7 of 7 |
| `no lift` | 858; 7 of 7 | 1250; 7 of 7 | 738; 7 of 7 | 932; 7 of 7 |
| `no pressure left out` | 883; 7 of 7 | 1273; 7 of 7 | 722; 7 of 7 | 919; 7 of 7 |
| `no slope part` | 854; 7 of 7 | 1232; 7 of 7 | 748; 7 of 7 | 932; 7 of 7 |
| `no toll` | 863; 7 of 7 | 1256; 7 of 7 | 740; 7 of 7 | 932; 7 of 7 |
| `plain` | 863; 7 of 7 | 1256; 7 of 7 | 740; 7 of 7 | 932; 7 of 7 |
| `slopes at rest` | 1341; 7 of 7 | 1534; 7 of 7 | 993; 7 of 7 | 1009; 7 of 7 |
| `toll always` | 867; 7 of 7 | 1285; 7 of 7 | 748; 7 of 7 | 973; 7 of 7 |
| `two stages` | 873; 7 of 7 | 1267; 7 of 7 | 743; 7 of 7 | 933; 7 of 7 |
| `velocity slopes` | 871; 7 of 7 | 1256; 7 of 7 | 751; 7 of 7 | 908; 7 of 7 |
| `viscosity 0.25` | 2480; 7 of 7 | 2463; 7 of 7 | 1703; 7 of 7 | 1291; 7 of 7 |
| `viscosity 0.5` | 1460; 7 of 7 | 1729; 7 of 7 | 1153; 7 of 7 | 1097; 7 of 7 |
| `wide slopes` | 879; 7 of 7 | 1322; 7 of 7 | 770; 7 of 7 | 978; 7 of 7 |
<!-- end -->

- `viscosity 0.25` brings the arrival from 863 and 1,256 s to 2,480 and 2,463 s against 2,646 s of the reference. With the
  diffusion at zero nothing arrived in a trial that is not in the record. **The water that arrives early is carried by the
  diffusion of the flux.** That is not a switch to keep: a flux with a quarter of its diffusion has no proof that it stays
  stable.
- `slopes at rest` removes a quarter to a half of the error of the limit (section 5). The solver gives the depth a slope only
  in and beside moving cells; in a pool at rest the depth is flat in each cell, the jumps between cells are large, and the
  diffusion acts on those jumps.
- The rule that holds cells at rest is not the cause: without it (`no hold`) water comes earlier still.
- The length of the step is a small part here: CFL numbers 0.2 and 0.1 move the arrival by at most 4 %. `two stages` moves
  it by 1 %. Gap 294 measured 14 to 85 % in the diagonal channel, which these beds along the grid do not have.
- The independent scheme on 60 m cells lets water through early as well (1,984 s against 2,646 s), and on 30 m cells it does
  not. So at 60 m part of it is the cells.

A twin run without friction loses energy and never gains more than 0.05 % of it, so the step does not feed the flow:

<!-- table energy -->
| Bed | Cells | CFL number | Step | Greatest gain, % | At the end, % |
|---|---|---|---|---|---|
| W1 | 30 m | 0.1 | two stages | -0.019 | -89.9 |
| W1 | 30 m | 0.1 | v0.7.0 | -0.023 | -89.9 |
| W1 | 60 m | 0.1 | two stages | -0.048 | -90.0 |
| W1 | 60 m | 0.1 | v0.7.0 | -0.060 | -90.1 |
| W1 | 30 m | 0.45 | two stages | -0.055 | -89.9 |
| W1 | 30 m | 0.45 | v0.7.0 | +0.042 | -89.9 |
| W1 | 60 m | 0.45 | two stages | -0.106 | -90.0 |
| W1 | 60 m | 0.45 | v0.7.0 | +0.024 | -90.1 |
| W2 | 30 m | 0.1 | two stages | -0.018 | -91.6 |
| W2 | 30 m | 0.1 | v0.7.0 | -0.021 | -91.7 |
| W2 | 60 m | 0.1 | two stages | -0.043 | -92.3 |
| W2 | 60 m | 0.1 | v0.7.0 | -0.047 | -92.3 |
| W2 | 30 m | 0.45 | two stages | -0.051 | -91.6 |
| W2 | 30 m | 0.45 | v0.7.0 | -0.055 | -91.7 |
| W2 | 60 m | 0.45 | two stages | -0.093 | -92.2 |
| W2 | 60 m | 0.45 | v0.7.0 | -0.097 | -92.2 |
<!-- end -->

Shorter steps at 1.10 times the reference's limit. Each cell: arrival at CFL numbers 0.45, 0.225 and 0.1:

<!-- table steps -->
| Bed | Cells | Setting | Grid at 0 | Grid at 1/2 |
|---|---|---|---|---|
| S1 | 60 m | v0.7.0 | 344, 351, 355 | 348, 356, 361 |
| S1 | 60 m | velocity, at rest, wide | 218, 226, 231 | 203, 211, 215 |
| S1 | 30 m | v0.7.0 | 222, 224, 226 | 224, 227, 230 |
| S1 | 30 m | velocity, at rest, wide | 190, 192, 194 | 189, 192, 193 |
| W1 | 60 m | v0.7.0 | 841, 821, 828 | 801, 819, 817 |
| W1 | 60 m | velocity, at rest, wide | 1642, 1712, 1739 | 1619, 1634, 1630 |
| W1 | 30 m | v0.7.0 | 1202, 1231, 1254 | 1205, 1236, 1246 |
| W1 | 30 m | velocity, at rest, wide | 1537, 1555, 1558 | 1545, 1555, 1559 |
| W2 | 60 m | v0.7.0 | 823, 833, 829 | 834, 844, 850 |
| W2 | 60 m | velocity, at rest, wide | 2093, 2358, 2562 | 1968, 2216, 2334 |
| W2 | 30 m | v0.7.0 | 1168, 1188, 1202 | 1161, 1177, 1188 |
| W2 | 30 m | velocity, at rest, wide | 1573, 1590, 1599 | 1555, 1578, 1583 |
| W3 | 60 m | v0.7.0 | 915, 901, 905 | 811, 816, 814 |
| W3 | 60 m | velocity, at rest, wide | 1716, 1845, 1982 | 1406, 1512, 1596 |
| W3 | 30 m | v0.7.0 | 1237, 1243, 1249 | 1215, 1230, 1236 |
| W3 | 30 m | velocity, at rest, wide | 2354, 2361, 2379 | 2320, 2377, 2394 |
<!-- end -->

### 4.3 Pass: it arises while the body of the surge goes over the crest, and it may be no fault

<!-- table cause P2 -->
| Run | -0.05: 60 m | -0.05: 30 m | +0.05: 60 m | +0.05: 30 m |
|---|---|---|---|---|
| independent scheme, 3.75 m | 308; 634 m² | 308; 634 m² | never; 236 m² | never; 236 m² |
| independent scheme, same cells | never; 0 m² | never; 276 m² | never; 0 m² | never; 63 m² |
| v0.7.0 | 87; 890 m² | 78; 853 m² | never; 358 m² | 99; 399 m² |
| CFL number 0.3 |  |  |  |  |
| CFL number 0.2 | 81; 990 m² | 77; 895 m² | 109; 468 m² | 96; 435 m² |
| CFL number 0.1 | 80; 1021 m² | 76; 914 m² | 104; 502 m² | 95; 450 m² |
| CFL number 0.05 |  |  |  |  |
| ground of a cell by its centre | 87; 886 m² | 78; 863 m² | never; 356 m² | 99; 400 m² |
| ground of a cell by its top | 88; 817 m² | 79; 845 m² | never; 329 m² | never; 395 m² |
| `all slope` | 87; 890 m² | 78; 857 m² | never; 359 m² | 99; 400 m² |
| `dry 0.001` | 85; 902 m² | 76; 865 m² | never; 384 m² | 374; 415 m² |
| `exact friction`, `centred drive` | 87; 874 m² | 78; 843 m² | never; 349 m² | 99; 395 m² |
| `first order` | 68; 974 m² | 69; 944 m² | never; 525 m² | 90; 521 m² |
| `no bare step` | 87; 890 m² | 78; 853 m² | never; 358 m² | 99; 399 m² |
| `no cosine` | 90; 786 m² | 80; 747 m² | never; 276 m² | never; 331 m² |
| `no fall gain` | 87; 890 m² | 78; 853 m² | never; 358 m² | 99; 399 m² |
| `no hold` | 87; 890 m² | 78; 853 m² | never; 358 m² | 99; 399 m² |
| `no lift` | never; 0 m² | 100; 322 m² | never; 0 m² | never; 23 m² |
| `no pressure left out` | 88; 892 m² | 78; 861 m² | never; 360 m² | 100; 402 m² |
| `no slope part` | never; 5 m² | 106; 436 m² | never; 0 m² | never; 37 m² |
| `no toll` | 75; 983 m² | 76; 861 m² | 91; 497 m² | 94; 408 m² |
| `plain` | 87; 890 m² | 78; 853 m² | never; 358 m² | 99; 399 m² |
| `slopes at rest` | 86; 892 m² | 78; 848 m² | never; 363 m² | 99; 395 m² |
| `toll always` | 104; 644 m² | 88; 671 m² | never; 143 m² | never; 203 m² |
| `two stages` | 97; 723 m² | 83; 767 m² | never; 161 m² | never; 309 m² |
| `velocity slopes` | 107; 478 m² | 77; 672 m² | never; 4 m² | never; 250 m² |
| `viscosity 0.25` | 86; 955 m² | 78; 921 m² | never; 397 m² | 99; 435 m² |
| `viscosity 0.5` | 86; 944 m² | 78; 900 m² | never; 392 m² | 99; 420 m² |
| `wide slopes` | 91; 842 m² | 80; 816 m² | never; 304 m² | 102; 367 m² |
<!-- end -->

- At a pass 0.05 of the head below the reference's limit, v0.7.0 puts 890 and 853 m² beyond the crest where the reference puts
  634 m², and arrives in the first surge where the reference arrives only when water has gathered, after 308 s.
- Handed the fine state after 30 s the coarse solver still arrives early; after 40 s it does not (table of section 4.1). The
  front of the fine run is at the crest after 21 s. **So it arises in the ten seconds in which the body of the surge goes over
  the crest**, not on the level reach beyond, which is what I had expected, and not in the run-up.
- The term that carries the water over is the lift by the flow's own speed at a face (`no lift`: 0 and 322 m²; `no slope part`:
  5 and 436 m²). Without it too little crosses on coarse cells.
- No single switch brings both cell sizes to the reference.

Read against the reference, v0.7.0 crosses passes that are too high. But section 3 found that the reference is not one at a
pass. Against this solver's own limit on 3.75 m cells the picture turns round. In hundredths of the head, plus is the late side:

<!-- table pass own -->
| Bed | v0.7.0 on 3.75 m cells | The reference against it | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|---|---|
| P1, first surge | 1.275 | +10.3 | 60 m | +5.6 | +7.5 to +8.4 |
| P1, first surge | 1.275 | +10.3 | 30 m | +2.8 to +3.7 | +9.4 to +10.3 |
| P1 | 1.275 | +1.9 | 60 m | +2.8 to +3.8 | +4.7 |
| P1 | 1.275 | +1.9 | 30 m | +2.8 | +3.8 to +4.7 |
| P2, first surge | 1.266 | +15.7 | 60 m | +11.0 to +12.0 | +17.6 to +18.5 |
| P2, first surge | 1.266 | +15.7 | 30 m | +6.3 | +7.3 to +8.2 |
| P2 | 1.266 | +8.2 | 60 m | +4.5 to +5.4 | +10.1 to +11.0 |
| P2 | 1.266 | +8.2 | 30 m | +2.6 to +3.5 | +6.3 |
| P3, first surge | 1.331 | +12.2 | 60 m | +2.8 to +3.7 | +4.7 to +6.6 |
| P3, first surge | 1.331 | +12.2 | 30 m | +3.7 | +8.4 to +11.2 |
| P3 | 1.331 | +3.5 | 60 m | +2.6 to +3.5 | +5.4 to +6.3 |
| P3 | 1.331 | +3.5 | 30 m | +3.5 | +3.5 |
<!-- end -->

Two things are not settled and are said plainly: the solver's own limit still rises by about 0.02 for each halving of the
cells, so it is not settled either; and the exact check is for an endless slope. **What can be said: gap 252 ("crossed up to
77 % too early at every cell size") rests on a reference that fails the one exact check there is, and against the exact
value the coarse solver climbs too little.**

The arrival read at other depths, for completeness:

<!-- table by depth -->
| Bed | Amount | Arrival read at | Reference | v0.7.0, 60 m | 30 m |
|---|---|---|---|---|---|
| P2 | -0.05 | 0.1 m | 58 | 80 | 75 |
| P2 | -0.05 | 0.5 m | 308 | 87 | 78 |
| P2 | -0.05 | 1 m | never | 315 | 290 |
| P2 | +0.05 | 0.1 m | 65 | 107 | 92 |
| P2 | +0.05 | 0.5 m | never | never | 99 |
| P2 | +0.05 | 1 m | never | never | never |
| S1 | 1.05 | 0.1 m | 203 | 313 | 251 |
| S1 | 1.05 | 0.5 m | 214 | never | 342 |
| S1 | 1.05 | 1 m | never | never | never |
| S1 | 1.25 | 0.1 m | 151 | 167 | 160 |
| S1 | 1.25 | 0.5 m | 153 | 177 | 165 |
| S1 | 1.25 | 1 m | 156 | 187 | 168 |
| W2 | 1.05 | 0.1 m | 2542 | 843 | 1211 |
| W2 | 1.05 | 0.3 m | 2646 | 863 | 1256 |
| W2 | 1.05 | 1 m | 3137 | 917 | 1313 |
| W2 | 1.25 | 0.1 m | 1062 | 719 | 912 |
| W2 | 1.25 | 0.3 m | 1097 | 740 | 932 |
| W2 | 1.25 | 1 m | 1167 | 785 | 986 |
<!-- end -->

## 5. The settings that were tried

All are switches of `src/serac/models/runout/solver_mend.py`, off unless asked for, working on the reference step only.

| Setting | What it does |
|---|---|
| `velocity slopes` (existed) | the speed gets a limited slope in each cell, as the depth has. Tried before on pools and passes, not on sills |
| `slopes at rest` (new) | the depth keeps its slope in cells at rest; it is flat only in and beside a cell without water |
| `wide slopes` (new) | the limiter of those slopes is van Leer's monotonized central one instead of minmod: still no new peak |
| `two stages` (new) | Heun's two stages a step; what friction stopped stays stopped |
| `viscosity f`, `no hold` (new) | only for finding causes: the flux's diffusion scaled by `f`; no cell held at rest |

None of the mends that the plan named beforehand was built: two stages a step did not help, and the height of the face,
the rule for rest and the number of steps are not causes. **The setting below was thought of after the causes were seen.** The
plan forbids a mend invented to suit a result, so this one counts only as far as the held-back beds of section 9 bear it out.
It holds no number that was chosen: the limiter is a standard one.

A screen with the grid at one place, errors of the limit:

<!-- table limits at one place -->
| Bed | Cells | v0.7.0 | velocity | at rest | wide | velocity, at rest | velocity, at rest, wide | velocity, at rest, wide, two stages |
|---|---|---|---|---|---|---|---|---|
| P1, first surge | 60 m | -4.7 | -3.8 | -4.7 | none | -2.8 | -1.9 | +5.6 |
| P1, first surge | 30 m | -7.5 | -2.8 | -7.5 | none | -2.8 | 0.0 | 0.0 |
| P1 | 60 m | +0.9 | +2.8 | +0.9 | none | +2.8 | +2.8 | +10.3 |
| P1 | 30 m | +0.9 | +2.8 | +0.9 | none | +2.8 | +2.8 | +6.6 |
| P2, first surge | 60 m | -3.8 | +1.9 | -3.8 | none | +2.8 | +1.9 | +7.5 |
| P2, first surge | 30 m | -9.4 | -7.5 | -9.4 | none | -8.4 | -8.4 | -0.9 |
| P2 | 60 m | -2.8 | +3.7 | -3.8 | none | +3.7 | +2.8 | +8.4 |
| P2 | 30 m | -5.6 | 0.0 | -5.6 | none | -1.9 | -1.9 | +2.8 |
| P3, first surge | 60 m | -8.4 | -5.6 | -9.4 | none | -5.6 | -5.6 | +1.9 |
| P3, first surge | 30 m | -8.4 | -3.8 | -10.3 | none | -6.6 | -3.8 | +0.9 |
| P3 | 60 m | 0.0 | +3.7 | -0.9 | none | +2.8 | +2.8 | +11.2 |
| P3 | 30 m | 0.0 | +1.9 | -0.9 | none | +1.9 | 0.0 | +7.5 |
| S1 | 60 m | +6.6 | +1.9 | +7.5 | none | +3.7 | +2.8 | +7.5 |
| S1 | 30 m | +3.7 | -0.9 | +3.7 | none | -0.9 | -0.9 | +3.7 |
| S2 | 60 m | +4.7 | +0.9 | +4.7 | none | +0.9 | +0.9 | +7.5 |
| S2 | 30 m | +2.8 | -0.9 | +2.8 | none | -0.9 | -0.9 | +3.7 |
| S3 | 60 m | +1.9 | -0.9 | +3.7 | none | 0.0 | 0.0 | +5.6 |
| S3 | 30 m | +2.8 | -0.9 | +2.8 | none | 0.0 | 0.0 | +2.8 |
| S4 | 60 m | -0.9 | -4.7 | +1.9 | none | -2.8 | -2.8 | +2.8 |
| S4 | 30 m | +1.9 | -0.9 | +1.9 | none | 0.0 | -0.9 | +1.9 |
| W1 | 60 m | -24.0 | -22.6 | -14.5 | none | -15.0 | -6.6 | -4.7 |
| W1 | 30 m | -17.1 | -18.5 | -8.0 | none | -8.0 | -4.7 | -3.8 |
| W2 | 60 m | -28.5 | -25.4 | -20.5 | none | -21.9 | -8.9 | -7.0 |
| W2 | 30 m | -18.5 | -18.5 | -8.9 | none | -8.9 | -5.6 | -4.7 |
| W3 | 60 m | -38.9 | -39.9 | -35.1 | none | -35.7 | -23.3 | -18.5 |
| W3 | 30 m | -24.7 | -22.6 | -15.7 | none | -15.7 | -5.6 | -4.7 |
<!-- end -->

`wide` alone was not run. `two stages` on top of the setting moves the sills and the passes to the late side and was dropped.
`velocity, at rest, wide` is at least as good as its parts on nearly every bed, and was measured in full.

## 6. The setting at four places of the grid

Errors of the limit, least to greatest over the four places:

<!-- table limits -->
| Bed | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|
| P1, first surge | 60 m | -4.7 | -2.8 to -1.9 |
| P1, first surge | 30 m | -7.5 to -6.6 | -0.9 to 0.0 |
| P1 | 60 m | +0.9 to +1.9 | +2.8 |
| P1 | 30 m | +0.9 | +1.9 to +2.8 |
| P2, first surge | 60 m | -4.7 to -3.8 | +1.9 to +2.8 |
| P2, first surge | 30 m | -9.4 | -8.4 to -7.5 |
| P2 | 60 m | -3.8 to -2.8 | +1.9 to +2.8 |
| P2 | 30 m | -5.6 to -4.7 | -1.9 |
| P3, first surge | 60 m | -9.4 to -8.4 | -7.5 to -5.6 |
| P3, first surge | 30 m | -8.4 | -3.8 to -0.9 |
| P3 | 60 m | -0.9 to 0.0 | +1.9 to +2.8 |
| P3 | 30 m | 0.0 | 0.0 |
| S1 | 60 m | +5.6 to +6.6 | 0.0 to +2.8 |
| S1 | 30 m | +3.7 to +4.7 | -0.9 to 0.0 |
| S2 | 60 m | +4.7 | +0.9 to +2.8 |
| S2 | 30 m | +2.8 | -0.9 to 0.0 |
| S3 | 60 m | +1.9 to +2.8 | 0.0 to +0.9 |
| S3 | 30 m | +2.8 to +3.7 | 0.0 |
| S4 | 60 m | -0.9 to +2.8 | -2.8 to -0.9 |
| S4 | 30 m | +1.9 to +2.8 | -0.9 to 0.0 |
| W1 | 60 m | -26.1 to -24.0 | -8.0 to -5.6 |
| W1 | 30 m | -19.2 to -17.1 | -4.7 |
| W2 | 60 m | -30.3 to -22.6 | -13.1 to -7.5 |
| W2 | 30 m | -18.5 to -17.8 | -5.6 to -4.7 |
| W3 | 60 m | -40.4 to -38.9 | -26.7 to -23.3 |
| W3 | 30 m | -24.7 to -21.9 | -8.0 to -5.6 |
<!-- end -->

The same against the plan's limits (5 % at 60 m and 3 % at 30 m; for a pass 0.05 and 0.03 of the head):

<!-- table verdict -->
| Rise | Setting | Settled beds | Worst at 60 m | at 30 m | Runs without a limit | Within the limit at 60 m | at 30 m | Beds with the error halved at 60 m | at 30 m |
|---|---|---|---|---|---|---|---|---|---|
| pass | v0.7.0 | 6 | 9.4 | 9.4 | 0 | no | no | 0 of 6 | 0 of 6 |
| pass | velocity, at rest, wide | 6 | 7.5 | 8.4 | 0 | no | no | 0 of 6 | 3 of 6 |
| sill | v0.7.0 | 4 | 6.6 | 4.7 | 0 | no | no | 0 of 4 | 0 of 4 |
| sill | velocity, at rest, wide | 4 | 2.8 | 0.9 | 0 | yes | yes | 2 of 4 | 4 of 4 |
| pools | v0.7.0 | 3 | 40.4 | 24.7 | 0 | no | no | 0 of 3 | 0 of 3 |
| pools | velocity, at rest, wide | 3 | 26.7 | 8.0 | 0 | no | no | 2 of 3 | 3 of 3 |
<!-- end -->

Arrival over the reference's, least to greatest over the four places, just beyond the limit (1.05 and 1.10 times; a pass 0.05
and 0.10 lower, and 0.05 higher where nothing should arrive) and far from it (1.25 times; a pass at half the head):

<!-- table at -->
| Bed | Amount | Reference, s | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|---|---|
| P1 | half the head | 44 | 60 m | 1.07 to 1.08 | 1.06 to 1.06 |
| P1 | half the head | 44 | 30 m | 1.07 to 1.07 | 1.00 to 1.01 |
| P1 | -0.10 | 103 | 60 m | 0.97 to 0.98 | 0.98 to 1.00 |
| P1 | -0.10 | 103 | 30 m | 0.92 to 0.92 | 0.96 to 0.96 |
| P1 | -0.05 | 357 | 60 m | 0.32 to 0.32 | 0.33 to 0.34 |
| P1 | -0.05 | 357 | 30 m | 0.29 to 0.30 | 0.99 to 1.02 |
| P1 | +0.05 | never | 60 m | 0 of 4 arrive | 0 of 4 arrive |
| P1 | +0.05 | never | 30 m | 0 of 4 arrive | 0 of 4 arrive |
| P2 | half the head | 39 | 60 m | 1.08 to 1.08 | 1.09 to 1.10 |
| P2 | half the head | 39 | 30 m | 1.06 to 1.07 | 1.00 to 1.01 |
| P2 | -0.10 | 79 | 60 m | 0.97 to 0.98 | 1.08 to 1.11 |
| P2 | -0.10 | 79 | 30 m | 0.91 to 0.91 | 0.88 to 0.90 |
| P2 | -0.05 | 308 | 60 m | 0.27 to 0.28 | 0.33 to 0.34 |
| P2 | -0.05 | 308 | 30 m | 0.25 to 0.25 | 0.25 to 0.25 |
| P2 | +0.05 | never | 60 m | 0 of 4 arrive | 0 of 4 arrive |
| P2 | +0.05 | never | 30 m | 4 of 4 arrive | 0 of 4 arrive |
| P3 | half the head | 55 | 60 m | 1.10 to 1.10 | 1.05 to 1.06 |
| P3 | half the head | 55 | 30 m | 1.07 to 1.07 | 0.99 to 1.00 |
| P3 | -0.10 | 115 | 60 m | 0.94 to 0.95 | 0.92 to 0.95 |
| P3 | -0.10 | 115 | 30 m | 0.88 to 0.89 | 0.83 to 0.91 |
| P3 | -0.05 | 358 | 60 m | 0.33 to 0.33 | 0.33 to 0.34 |
| P3 | -0.05 | 358 | 30 m | 0.30 to 0.31 | 0.29 to 1.03 |
| P3 | +0.05 | never | 60 m | 0 of 4 arrive | 0 of 4 arrive |
| P3 | +0.05 | never | 30 m | 0 of 4 arrive | 0 of 4 arrive |
| S1 | 1.05 | 214 | 60 m | 6.28 to 6.28, **3 never** | 1.44 to 1.87 |
| S1 | 1.05 | 214 | 30 m | 1.60 to 1.88 | 1.00 to 1.05 |
| S1 | 1.10 | 189 | 60 m | 1.82 to 1.84 | 1.07 to 1.15 |
| S1 | 1.10 | 189 | 30 m | 1.17 to 1.19 | 1.00 to 1.02 |
| S1 | 1.25 | 153 | 60 m | 1.15 to 1.16 | 1.03 to 1.05 |
| S1 | 1.25 | 153 | 30 m | 1.07 to 1.07 | 1.00 to 1.01 |
| S2 | 1.05 | 177 | 60 m | 1.83 to 2.08 | 1.15 to 1.34 |
| S2 | 1.05 | 177 | 30 m | 1.25 to 1.32 | 0.99 to 1.02 |
| S2 | 1.10 | 153 | 60 m | 1.30 to 1.34 | 1.04 to 1.08 |
| S2 | 1.10 | 153 | 30 m | 1.11 to 1.12 | 1.01 to 1.01 |
| S2 | 1.25 | 123 | 60 m | 1.08 to 1.10 | 1.02 to 1.03 |
| S2 | 1.25 | 123 | 30 m | 1.04 to 1.04 | 1.01 to 1.02 |
| S3 | 1.05 | 127 | 60 m | 1.14 to 1.20 | 1.00 to 1.02 |
| S3 | 1.05 | 127 | 30 m | 1.09 to 1.12 | 1.01 to 1.02 |
| S3 | 1.10 | 117 | 60 m | 1.08 to 1.09 | 0.99 to 1.01 |
| S3 | 1.10 | 117 | 30 m | 1.05 to 1.05 | 1.01 to 1.02 |
| S3 | 1.25 | 97 | 60 m | 1.04 to 1.05 | 1.00 to 1.01 |
| S3 | 1.25 | 97 | 30 m | 1.02 to 1.02 | 1.00 to 1.01 |
| S4 | 1.05 | 153 | 60 m | 1.13 to 1.18 | 0.97 to 1.01 |
| S4 | 1.05 | 153 | 30 m | 1.07 to 1.11 | 0.99 to 1.00 |
| S4 | 1.10 | 141 | 60 m | 1.10 to 1.13 | 0.99 to 1.01 |
| S4 | 1.10 | 141 | 30 m | 1.05 to 1.07 | 0.99 to 1.00 |
| S4 | 1.25 | 119 | 60 m | 1.05 to 1.06 | 1.00 to 1.01 |
| S4 | 1.25 | 119 | 30 m | 1.03 to 1.03 | 1.00 to 1.00 |
| W1 | 1.05 | 2469 | 60 m | 0.33 to 0.35 | 0.78 to 0.82 |
| W1 | 1.05 | 2469 | 30 m | 0.53 to 0.54 | 0.76 to 0.77 |
| W1 | 1.10 | 1767 | 60 m | 0.45 to 0.48 | 0.92 to 0.94 |
| W1 | 1.10 | 1767 | 30 m | 0.68 to 0.69 | 0.87 to 0.88 |
| W1 | 1.25 | 1035 | 60 m | 0.66 to 0.69 | 0.94 to 0.97 |
| W1 | 1.25 | 1035 | 30 m | 0.89 to 0.90 | 0.97 to 0.99 |
| W2 | 1.05 | 2646 | 60 m | 0.32 to 0.33 | 0.88 to 0.93 |
| W2 | 1.05 | 2646 | 30 m | 0.47 to 0.48 | 0.72 to 0.73 |
| W2 | 1.10 | 1866 | 60 m | 0.43 to 0.45 | 1.01 to 1.12 |
| W2 | 1.10 | 1866 | 30 m | 0.62 to 0.63 | 0.83 to 0.84 |
| W2 | 1.25 | 1097 | 60 m | 0.67 to 0.69 | 1.14 to 1.27 |
| W2 | 1.25 | 1097 | 30 m | 0.85 to 0.85 | 0.95 to 0.97 |
| W3 | 1.05 | 2875 | 60 m | 0.30 to 0.33 | 0.54 to 0.70 |
| W3 | 1.05 | 2875 | 30 m | 0.45 to 0.45 | 0.94 to 1.04 |
| W3 | 1.10 | 2099 | 60 m | 0.39 to 0.44 | 0.67 to 0.82 |
| W3 | 1.10 | 2099 | 30 m | 0.58 to 0.59 | 1.06 to 1.14 |
| W3 | 1.25 | 1266 | 60 m | 0.57 to 0.67 | 0.88 to 0.98 |
| W3 | 1.25 | 1266 | 30 m | 0.82 to 0.83 | 1.01 to 1.04 |
<!-- end -->

Against the plan's limits:

- **Sill.** Limit: met at both cell sizes on all four beds. Halved against v0.7.0: on all four at 30 m, on two of four at 60 m
  (on S4 v0.7.0 had no error to halve at one place, and the setting is 2.8 % early there). Arrival at 1.05 times the limit: at
  30 m within 5 %; **at 60 m up to 87 % late on S1 and 34 % on S2**, where the plan allows 25 %. At 1.10 times: within 15 %.
  v0.7.0 does not arrive at all at three of four places on S1. **Mended at 30 m, partly at 60 m.**
- **Pools.** Limit: not met at 60 m (up to 27 % early on W3, whose waves are four cells long), not met at 30 m by a little (up
  to 8 % where 3 % is allowed). Halved against v0.7.0 on every bed at 30 m and on two of three at 60 m. Arrival where the
  reference arrives: from 46 % early to 27 % late at 60 m, from 28 % early to 14 % late at 30 m. At 60 m the step counts for
  more than with v0.7.0: between CFL numbers 0.45 and 0.1 the arrival on W2 moves by 22 % (table of section 4.2), where the
  plan allows 10 %. **Partly mended; at 60 m the sign of the error is no longer known.**
- **Pass.** Not mended against either reference. Against the independent scheme some limits get better and the crossing of P2
  where nothing should arrive stops at 30 m. Against this solver on fine cells no limit gets better, and most get worse by 1
  to 7 hundredths.

## 7. Harm

**Rest.** Greatest speed and greatest change of depth in an hour:

<!-- table rest -->
| At rest | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|
| lake | 60 m | 0 m/s, 0 m | 0 m/s, 0 m |
| lake | 30 m | 0 m/s, 0 m | 0 m/s, 0 m |
| sheet at 0.5 | 60 m | 0 m/s, 0 m | 0 m/s, 0 m |
| sheet at 0.5 | 30 m | 0 m/s, 0 m | 0 m/s, 0 m |
| sheet at 0.99 | 60 m | 0 m/s, 0 m | 0 m/s, 0 m |
| sheet at 0.99 | 30 m | 0 m/s, 0 m | 0 m/s, 0 m |
| slab at 0.5 | 60 m | 0 m/s, 0 m | 0 m/s, 0 m |
| slab at 0.5 | 30 m | 0 m/s, 0 m | 0 m/s, 0 m |
<!-- end -->

**Smooth valleys.** Arrival against v0.7.0 at 2, 5 and 10 km, in per cent:

<!-- table valleys -->
| Valley | Cells | v0.7.0 at 2, 5 and 10 km, s | velocity, at rest, wide |
|---|---|---|---|
| 10 % | 60 m | 113.4, 299.0, 694.5 | -0.05, -0.23, -0.40 |
| 10 % | 30 m | 113.5, 297.9, 691.0 | -0.33, -0.17, -0.22 |
| 20 % | 60 m | 83.6, 207.9, 482.4 | +0.15, -0.37, -0.54 |
| 20 % | 30 m | 83.7, 206.7, 479.6 | -0.30, -0.31, -0.27 |
| 20 % flattening to 2.5 % | 60 m | 67.4, 180.1, 636.2 | +0.39, -0.38, -0.05 |
| 20 % flattening to 2.5 % | 30 m | 67.5, 178.6, 633.2 | -0.20, -0.27, -0.03 |
| 3 % | 60 m | 164.2, 484.1, 1147.1 | -0.01, +0.06, -0.11 |
| 3 % | 30 m | 164.3, 484.4, 1146.0 | -0.34, +0.03, -0.06 |
| 5 % | 60 m | 140.3, 391.4, 916.7 | +0.08, -0.04, -0.31 |
| 5 % | 30 m | 140.4, 391.1, 914.5 | -0.33, -0.03, -0.09 |
<!-- end -->

**Flights of drops** (the fault of gap 84). Error against the reference in per cent, over four places:

<!-- table flights -->
| Drops | Reference, s | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|---|
| 100 m every 900 m | 1058 | 60 m | -49 to -32 | -47 to -29 |
| 100 m every 900 m | 1058 | 30 m | -25 to -11 | -23 to -9 |
| 12 m every 600 m | 1140 | 60 m | -22 to -14 | -20 to -12 |
| 12 m every 600 m | 1140 | 30 m | -10 to -7 | -9 to -6 |
| 30 m every 600 m | 523 | 60 m | -32 to -17 | -29 to -13 |
| 30 m every 600 m | 523 | 30 m | -15 to -10 | -14 to -8 |
| 4 m every 240 m | 688 | 60 m | -20 to -19 | -18 to -15 |
| 4 m every 240 m | 688 | 30 m | -7 to -6 | -7 to -5 |
| 40 m every 300 m | 127 | 60 m | -9 to -8 | -10 to -5 |
| 40 m every 300 m | 127 | 30 m | -9 to -7 | -6 to -2 |
| 6 m every 600 m | 1028 | 60 m | -14 to -12 | -12 to -10 |
| 6 m every 600 m | 1028 | 30 m | -7 to -5 | -6 to -4 |
| 60 m every 600 m | 595 | 60 m | -44 to -30 | -40 to -25 |
| 60 m every 600 m | 595 | 30 m | -23 to -11 | -21 to -8 |
<!-- end -->

**The slab beside a drop.** What collects below the drop in m² per metre on 60 and 30 m cells, for two placings of the drop;
the right value is near zero:

<!-- table traps -->
| Bed | v0.7.0 | velocity, at rest, wide |
|---|---|---|
| 20 m slab, slope 0.2, drop moved 0 m, 1 in a row | 72, 5, 66, 5 | 14, 0, 14, 0 |
| 5 m slab, slope 0.2, drop moved -15 m, 1 in a row | 150, 62, 150, 62 | 150, 63, 131, 61 |
| 5 m slab, slope 0.2, drop moved 0 m, 1 in a row | 123, 65, 123, 65 | 130, 69, 244, 69 |
| 5 m slab, slope 0.29, drop moved 0 m, 1 in a row | 67, 14, 72, 15 | 0, 0, 0, 0 |
| 5 m slab, slope 0.2, drop moved 0 m, 4 in a row | 123, 65, 123, 65 | 130, 69, 244, 69 |
<!-- end -->

**Cost of a step**, median of five, measured while other work ran on the machine:

<!-- table time -->
| Field | Plain step, ms | velocity, at rest, wide |
|---|---|---|
| 60 cells a side | 10.1 | 10.2 ms, 1.01 times |
| 200 cells a side | 58.8 | 60.8 ms, 1.04 times |
<!-- end -->

**Mass**, over every run of the record that reports it:

<!-- table mass -->
| Setting | Runs | Greatest change of volume | Runs that count mended depths | Depths mended |
|---|---|---|---|---|
| v0.7.0 | 436 | 8.9e-16 | 192 | 0 |
| velocity, at rest, wide | 296 | 1.6e-15 | 72 | 0 |
<!-- end -->

| Limit of harm | Result |
|---|---|
| 1. A test that v0.7.0 meets is missed | **passed: twelve are missed** (section 8) |
| 2. Rest | none in the runs above: nothing moves. But one of the lost tests is a deposit that creeps |
| 3. Mass | none |
| 4. Smooth valleys | none: at most 0.54 % where 1 % is allowed |
| 5. The slab beside a drop | **passed on one bed of five**: 244 m² against 123 m² at 60 m for one placing of the drop. On two other beds far less goes over than with v0.7.0 |
| 6. Other faults | none: the drops change by at most 4 points, nearly all towards the reference; far from the limit every sill and pass is closer to the reference, and no arrival appears or vanishes. W2 at 60 m is up to 27 % late at 1.25 times the limit |
| 7. The other side | **passed for the pass**, if this solver on fine cells is the reference: most limits 1 to 7 hundredths further to the late side. S4 at 60 m: 2.8 % early where v0.7.0 had -0.9 to +2.8 % |
| 8. Cost | none per step (1.01 and 1.04 times). It has no compiled form: as a switch it runs at the speed of the reference step |

## 8. The solver's own tests

<!-- table tests -->
| Setting | Tests | Missed | Lost (met by v0.7.0) | Gained |
|---|---|---|---|---|
| v0.7.0 compiled | 663 | 38 | 0 | 0 |
| v0.7.0 by the reference step | 663 | 39 | 0 | 0 |
| velocity, at rest, wide | 663 | 45 | 14 | 8 |
<!-- end -->

<!-- table lost -->
|  | Test | With |
|---|---|---|
| lost | `test_runout_solver_acceptance::test_corners_do_not_lower_a_dam[20.0-0.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_acceptance::test_corners_do_not_lower_a_dam[20.0-15.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_acceptance::test_corners_do_not_lower_a_dam[20.0-30.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_a_film_ahead_does_not_change_a_front_going_uphill[30.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_a_film_ahead_does_not_change_a_front_going_uphill[60.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[0.6]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[1.2]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[2.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_noise_on_a_uniform_flow_decays[4.0]` | velocity, at rest, wide |
| lost | `test_runout_solver_channels::test_the_deposit_of_a_stopped_flow_does_not_creep` | velocity, at rest, wide |
| lost | `test_runout_solver_mend::test_slopes_at_rest_are_zero_only_beside_a_cell_without_water` | velocity, at rest, wide |
| lost | `test_runout_solver_mend::test_the_wide_slope_is_van_leers_and_never_more_than_twice_a_difference` | velocity, at rest, wide |
| lost | `test_runout_solver_pools::test_pools_in_a_diagonal_channel_are_no_worse_than_with_v0_7_0[low-4 m every 250 m]` | velocity, at rest, wide |
| lost | `test_runout_solver_pools::test_water_crosses_pools_in_a_diagonal_channel_on_time[low-4 m every 250 m]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_a_front_follows_a_channel_carved_through_faces[EED]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_a_front_follows_a_channel_carved_through_faces[EEEED]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_climbing_an_even_slope_never_adds_energy[0.1]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_climbing_an_even_slope_never_adds_energy[0.2]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_flow_down_a_flight_of_flats_arrives_on_time[12 m every 600 m-60.0]` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_subcritical_flow_down_a_stepped_bed_moves_at_its_own_speed` | velocity, at rest, wide |
| gained | `test_runout_solver_acceptance::test_v13_discharge_over_a_sill_does_not_fall_under_refinement` | velocity, at rest, wide |
| gained | `test_runout_solver_channels::test_v16_in_subcritical_flow_down_a_stepped_bed` | velocity, at rest, wide |
<!-- end -->

The tests are those of `tests/unit/models/test_runout_solver*.py`, run with `--runxfail` so that a test marked as a known miss
counts as missed. "Lost" is met by v0.7.0 with its compiled step and missed here.

**The setting loses twelve tests that v0.7.0 meets, and gains eight.** Two more of the fourteen in the table are this work's
own tests of the two new limiters, which cannot hold while the limiters are switched on for every test; they say nothing.
What the twelve mean:

- **Noise on a uniform flow decays more slowly** (four tests). After the time of the test 12 % of the noise is left at a Froude
  number of 0.6, 15 % at 1.2, 32 % at 2 and 53 % at 4, where the test allows 10 %. It still decays. A scheme with less
  smearing damps less; that is the price of the cause that was removed, and in fast flow it is a high one. These figures are
  from the test's own messages and are not in the record.
- **The deposit of a stopped flow creeps** (one test). The test asks that a stopped deposit does not change at all. The runs
  at rest of section 7 did not move; this deposit, which stopped by itself, does.
- **A film of water ahead changes a front that goes uphill** (two tests): the run-up is 14 and 31 % longer with a film.
- **Corners lower a dam** (three tests), and in the diagonal channel one bed with pools is crossed 24 % late where v0.7.0 was
  6 % late (two tests). Both are flow that is not along the grid, which the beds of this work do not have.

Gained: the front follows a channel carved through faces (two), climbing an even slope never adds energy (two), one flight of
drops on time, flow down a stepped bed at its own speed (two), and the discharge over a sill under refinement.

**By the plan's first limit of harm this refuses the setting as it stands.**

## 9. The held-back beds

(To come: the runs on the held-back beds are under way.)

<!-- table held limits -->
| Bed | Cells | v0.7.0 | velocity, at rest, wide |
|---|---|---|---|
| HP1, first surge (reference not settled) | 60 m | none | none |
| HP1, first surge (reference not settled) | 30 m | none | none |
| HP1 (reference not settled) | 60 m | none | none |
| HP1 (reference not settled) | 30 m | none | none |
| HP2, first surge (reference not settled) | 60 m | none | none |
| HP2, first surge (reference not settled) | 30 m | none | none |
| HP2 (reference not settled) | 60 m | none | none |
| HP2 (reference not settled) | 30 m | none | none |
| HP3, first surge (reference not settled) | 60 m | none | none |
| HP3, first surge (reference not settled) | 30 m | none | none |
| HP3 (reference not settled) | 60 m | none | none |
| HP3 (reference not settled) | 30 m | none | none |
| HP4, first surge (reference not settled) | 60 m | none | none |
| HP4, first surge (reference not settled) | 30 m | none | none |
| HP4 (reference not settled) | 60 m | none | none |
| HP4 (reference not settled) | 30 m | none | none |
| HS1 | 60 m | none | none |
| HS1 | 30 m | none | none |
| HS2 (reference not settled) | 60 m | none | none |
| HS2 (reference not settled) | 30 m | none | none |
| HS3 (reference not settled) | 60 m | none | none |
| HS3 (reference not settled) | 30 m | none | none |
| HS4 | 60 m | none | none |
| HS4 | 30 m | none | none |
| HS5 (reference not settled) | 60 m | none | none |
| HS5 (reference not settled) | 30 m | none | none |
| HS6 (reference not settled) | 60 m | none | none |
| HS6 (reference not settled) | 30 m | none | none |
| HW1 (reference not settled) | 60 m | none | none |
| HW1 (reference not settled) | 30 m | none | none |
| HW2 (reference not settled) | 60 m | none | none |
| HW2 (reference not settled) | 30 m | none | none |
| HW3 (reference not settled) | 60 m | none | none |
| HW3 (reference not settled) | 30 m | none | none |
| HW4 (reference not settled) | 60 m | none | none |
| HW4 (reference not settled) | 30 m | none | none |
<!-- end -->

<!-- table held verdict -->
| Rise | Setting | Settled beds | Worst at 60 m | at 30 m | Runs without a limit | Within the limit at 60 m | at 30 m | Beds with the error halved at 60 m | at 30 m |
|---|---|---|---|---|---|---|---|---|---|
| sill | v0.7.0 | 2 | none | none | 0 | no | no | 0 of 2 | 0 of 2 |
| sill | velocity, at rest, wide | 2 | none | none | 0 | no | no | 0 of 2 | 0 of 2 |
<!-- end -->

## 10. What a second agent found

(To come.)

## 11. What I expected, and what came

| | Expected in the plan | Came |
|---|---|---|
| 1 | The reference's limits settle on S1, S2 and the passes; an even chance on the rest; it creeps less than 3 m² | **Right** as far as it goes: all settle. **But it is no reference at a pass**, which I did not expect |
| 2 | Pass: handing over at the crest leaves four fifths of the early arrival; it arises on the level reach beyond | **Wrong.** It arises while the body of the surge crosses the crest; handed over after 40 s nothing is left |
| 2 | The first-surge limit of v0.7.0 is within 0.05 of the reference's at every cell size | **Wrong**: up to 0.094 away, and further on finer cells |
| 2 | No mend for the pass at 60 and 30 m | **Right** |
| 3 | Sill: the limit of v0.7.0 is 4 to 10 % too high at 60 m, 2 to 6 % at 30 m, at every place | **Right for S1 and S2** (4.7 to 6.6 %, 2.8 to 4.7 %); on the drawn valleys S3 and S4 it is smaller |
| 3 | The independent scheme on 60 m cells is late too, by less than half as much | **Half right**: its peak at the station is lower and its arrival later, by less; its limit on 60 m cells is 3 % *below* its own fine one on S1 |
| 3 | "At the rise" and "on the way" two chances in five each | **On the way** |
| 4 | Pools: the error grows wave by wave | **Not measured as such**: the water passes all seven marks in every run; the marks' times are in the record and on no table |
| 4 | Two stages take away two thirds of what the CFL number does; a twin without friction gains energy | **Wrong** twice: two stages change nothing, and no energy is gained |
| 4 | The independent scheme on 60 m cells lets water through too | **Right** at 60 m, not at 30 m |
| 5 | Three chances in five that no mend meets its limit at four places at 60 m | **That is what came** for pools and pass; the sill's limit is met, its arrival just above the limit is not |

## 12. Where this departs from the plan

1. **P4 is not used.** As the plan describes it, its flow does not reach the station over any pass, even a pass of no height: the
   reference's limit is below zero. So there is no bed for a pass with friction, and the late side of a pass with friction was
   not measured.
2. **The setting that was measured is none of the mends the plan named** (section 5).
3. **Four places of the grid only for v0.7.0 and one setting.** The others were screened at one place. `wide` alone was not run.
4. **Limits on 60 and 30 m cells are found to 1 %**, not 0.5 %; the reference's to 0.5 % as planned.
5. **A pass run gives up after 400 s**, not 6,000 s: its ground beyond the crest is level and without friction.
6. **The exact check of how high water climbs was added after the plan**, when the two schemes were seen to move apart at a
   pass. The steady climb of the plan was run as well. The stop of a sheet under friction was run and is in the record, not on
   this page.
7. **Not measured**: the head and the discharge at foot and crest over time; the length of the front; arrivals at 1.02 and 0.95
   times the limit; W4, the diagonal channel (the solver's own pool tests of section 8 run in it).
8. **Causes were switched on P2, S1 and W2 only**, with the grid at one place; CFL numbers 0.3 and 0.05 were left out.
9. **The held-back beds** were run with the grid at two places, not four, and without arrivals at fixed amounts (section 9).
10. **The cost of a step** was measured while the machine was busy with other work, not alone.
11. Before the long runs the load of the machine was above 14 for the whole hour I waited; the runs then went ahead at the
    lowest priority.

## 13. What is not verified

- Everything is one-dimensional flow along the grid on made-up beds. A real river bed is neither.
- The setting runs only as a switch on the reference step. It has no compiled form and was never run on a real valley or an
  event, so nothing is known about its cost or its effect on the benchmark.
- Whether v0.7.0 crosses a pass too early or too late is open (section 4.3).
- The hand-over runs and the single switches were made with the grid at one place.
- No person has reviewed the plan, the programs, the record or this page.

## 14. To repeat it

```
python scripts/runout_sill_mend.py run --work DIR --workers 3 --only ref      # then exact, tip, cause, handed,
                                                                              # screen, mend, at, far, steps, harm
python scripts/runout_sill_mend.py run --work DIR --workers 3 --only "held ref"   # then held
python scripts/runout_sill_mend_report.py record --work DIR --tests JUNIT_FOLDER
python scripts/runout_sill_mend_report.py page
python scripts/runout_sill_mend_report.py check
```

The parts have to run in that order: the later ones start from the reference's limits.
