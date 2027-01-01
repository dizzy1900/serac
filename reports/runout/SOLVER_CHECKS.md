# Four checks of solver v0.7.0 that were left open when it was accepted

> **NOT r.avaflow.** Everything here is about `serac-swe-voellmy`, on water that is made up. AI agents wrote the solver and these checks.
> No person has reviewed any of it. No arrival and no reach at Langtang was read, computed for a report or written down.
>
> **Not about the stored ensemble.** The ensemble, its surrogate and the pages about them (`ENSEMBLE_FROZEN.md`, `SUMMARY.md`, `CASCADE_V0.md`, `langtang_sanity.md`) came from solver v0.2.0, which is superseded.
> The other records of this folder are newer: one with a version in its name is from the solver of that version. The numbers here are from v0.7.0 and v0.6.0 and cannot be used to correct the runs of v0.2.0.

`scripts/runout_solver_checks.py` makes the measurements. **Sections 1 to 4 were committed before any of them was run.** Only the
program's plumbing had been tried: that it starts, how long a step takes, and the names of its fields. The solver, its kernel, its parameters and all bounds stay as they are.
A fault that shows up is described and not mended here.

**What was known beforehand**, so none of this is blind: the arrivals over drops at 0, 15, 30 and 45 m; the speeds at 60 m cells; and item 7 of ADR-0030, that
pools in diagonal channels are crossed too early. While planning, one more thing was seen: the speeds in the channel **120 m** wide at 30 m cells are
already stored, as "4 cells of 30 m" in `reports/runout_benchmark/evidence/solver_gates_v*.json`. Gap 180 says that no speed at 30 m is. Only those at 240 m are missing.

## 1. The plain and the compiled step on the ground of the corridor

**Measured.** Both versions start from the same made-up state on the corridor's elevation (sha256 `c00e9032…`, links mode) and go side by side. After every step the depth and both velocities
of every cell are compared, with the time and the length of the step. At the end also the greatest depth and speed, the volumes and the flags. Each solver has the other's step taken away from it.

| Water | 60 m cells | 30 m cells | What it is for |
|---|---|---|---|
| 400 patches of moving debris all over the domain, 1 to 32 m deep, up to 25 m/s, friction 0.05, eroding | 200 steps | 30 | every kind of ground at once |
| The same patches as water, friction 0.005, two in five of them films of 1 mm to 0.3 m, no erosion | 200 | 30 | thin water, fast water |
| One mass at rest, as in `compiled_v0.6.0.json` | 200 | 150 | a window that moves and grows |

The number of steps is what a few minutes allow: the plain step takes about a second on the whole grid at 60 m and several at 30 m. The patches make up for it, because they cover many places from the first step.
Beside each run stands how many wet cells the new rule for banks acts on, and at how many wet corners the fall is uneven, so that nobody has to assume that the new code was used.

**Judged.** Equal means equal in every value at every step, with no tolerance. One difference anywhere is a fault, and is reported with its step and size, without its place. As a check of the check, a start that differs in the last
digit of one depth must be found unequal. The arrival field is not opened. **Not covered:** side outlets, `carve` mode, other beds, long runs.

## 2. Speed in slanting channels at 30 m cells (gap 180)

**Measured.** `oblique_channel()` of the solver's tests, between banks of 150 m, for five angles, two widths and both cell sizes, with v0.7.0 and with v0.6.0. The solver of v0.6.0 comes from commit `917f30d`, unpacked outside the repository.

**Judged.** The 60 m values must agree with those stored in `verification_v*.json` to the four digits stored there, and the 120 m channel at 30 m with the benchmark's evidence. Otherwise the measurement is wrong and is not used.
Each speed is set beside the tests' bound of 5 % and G5's of 0.90. For the comparison with r.avaflow: would its limit of 5 % on speed catch v0.6.0 at 30 m in its three slanting channels? Yes only if all three are more than 5 % off.

## 3. Beds with drops, moved by quarters of a cell (gap 186)

**Measured.** The seven beds, each moved by 0, 7.5, 15 and 22.5 m at 30 m cells and by 0, 15, 30 and 45 m at 60 m, and the four old places at 30 m again. Each place has its own reference, the independent scheme at 3.75 m cells. Two rules for "arrived": that of
`ARRIVAL_EFFECTS.md`, and that of the tests and `grid_convergence_v0.6.0.json`. Both solvers, because ADR-0030 says that these arrivals are the same to the last digit, and the new places have not been tried.

**Judged.** The old places must give the stored numbers to within 0.002. Then the median and the worst of the four places, old and new side by side, minus is early. The median is the mean of the middle two. It is said for how many beds
the worst place gets worse or better by more than one point, and how many of the 28 places are within 10 %. No bound hangs on this.

## 4. Pools in a channel that runs diagonally (ADR-0030, item 7)

**Measured.** Four floors that fall 4 % and carry waves of 2 m by 250 m, 3 by 400, 4 by 560 and 4 by 250 (height above and below the slope, by wavelength). They span the range of the review that found this. 8 m of water, 720 m long, starts at rest in a channel two cells wide at 45 degrees and has to
arrive 2.1 km on. The reference is this solver on the same floor along the grid at 7.5 m cells. The independent scheme at 3.75 m stands beside it, and so do the floor without waves and the floor along the grid at the same cells. The beds were not tried before they were chosen.

**Judged.** By the 10 % that the other arrival tests have, at 60 m cells. A bed that misses becomes a strict expected failure with its number in `UNMET`, like the other known misses. Such a failure is blind to getting worse, so each bed also gets a test that passes today and fails if
the error grows by more than one point. If no bed misses, that is said, and only the second kind is added. If the independent scheme and the reference differ by more than 5 %, the reference is called unsettled.

### 4a. Added after the four beds had been run (31 December 2026)

At 60 m cells the four beds of section 4 are 2 % early to 6 % late with v0.7.0, so none misses 10 %, and **the error that ADR-0030 reports did not show**. v0.7.0 is earlier than v0.6.0 on all four, as the ADR says, by 1 to 2 points.
Its 20 beds are not stored, and it does not name their friction. A search over 48 made-up runs then found what matters: with friction 0.03 and 800 m/s² in place of 0.005 and 1,000 the flow is slow enough for pools to hold it up, and the diagonal channel is
22 to 54 % early in every one of them that has a reference (v0.7.0, against the grid at 15 m cells). That search is not stored. It chose the case below, so **what follows is made to show a fault that was seen first**. It says how large the fault is there, not how often it occurs.

**Measured.** The same four floors and the floor without waves, the same channel, water, station and reference, with friction 0.03 and 800 m/s², beside the runs of section 4. "Never" means not within 1,500 s.
**Judged** as in section 4. A bed whose reference never arrives has no error in per cent, and it is said whether the diagonal channel lets water arrive there.

# Results (31 December 2026)

## 5. The two steps are equal on the corridor

**No value differed, in any of the six runs, at any step.** That is 810 steps and 3.87 billion compared values: 600 steps at 60 m cells and 210 at 30 m. The greatest depth and speed, the volumes and the flags at the end are equal too.
The start with one depth moved by its last digit was found unequal at the first step. Data: `step_equality_v0.7.0.json`.

| Water | Cells | Steps | Wet cells, mean | Of these, the bank rule acts on | Wet corners with an uneven fall |
|---|---|---|---|---|---|
| Scattered debris | 60 m | 200 | 67,505 | 11,388 | 1,315 |
| Scattered water | 60 m | 200 | 68,521 | 7,441 | 1,383 |
| One mass | 60 m | 200 | 2,954 | 269 | 74 |
| Scattered debris | 30 m | 30 | 213,246 | 73,426 | 2,395 |
| Scattered water | 30 m | 30 | 215,318 | 45,002 | 2,426 |
| One mass | 30 m | 150 | 7,925 | 2,361 | 97 |

So both new parts of v0.7.0 were at work. This closes the open point in item 5 of ADR-0030 for these runs. It says that two programs agree, not that either is right. It is a few hundred steps, not the tens of thousands of a member of the ensemble,
and it does not replace launch condition L4.

## 6. Speeds at 30 m cells

Share of the analytic speed, banks of 150 m. Data: `oblique_speeds_v0.6.0.json` and `oblique_speeds_v0.7.0.json`. All 60 m values, and those of the 120 m channel at 30 m, agree with the stored ones, so the measurement counts.

| Angle | Width | 60 m: v0.6.0 | 60 m: v0.7.0 | 30 m: v0.6.0 | 30 m: v0.7.0 |
|---|---|---|---|---|---|
| 45 | 240 m | 1.000 | 1.000 | 1.000 | 1.000 |
| 36.87 | 240 m | 0.955 | 0.986 | 0.949 | 0.985 |
| 26.565 | 240 m | 1.000 | 1.000 | 1.000 | 1.000 |
| 14.036 | 240 m | 0.894 | 0.986 | **0.898** | 0.994 |
| 5.711 | 240 m | 0.818 | 0.969 | 0.927 | 0.994 |
| 45 | 120 m | 1.000 | 1.000 | 1.000 | 1.000 |
| 36.87 | 120 m | 0.864 | 0.953 | 0.902 | 0.973 |
| 26.565 | 120 m | 1.000 | 1.000 | 1.000 | 1.000 |
| 14.036 | 120 m | 0.808 | 0.961 | **0.764** | 0.984 |
| 5.711 | 120 m | 0.840 | 0.960 | **0.839** | 0.979 |

- v0.7.0 is within 5 % in all ten channels at both sizes. v0.6.0 misses 5 % in six of ten at 30 m and G5's 0.90 in three (bold).
- **For the comparison with r.avaflow:** v0.6.0 is 7.3, 10.3 and 23.6 % slow in its three slanting channels (C1 to C3) at 30 m. All are over its limit of 5 % on speed, so that limit would catch the fault at 30 m too. In C1 the margin is small.
- These channels have high banks. Gap 109 has what happens without them, and it is not better at 30 m.

## 7. Drops at four places of the grid

By the rule of `ARRIVAL_EFFECTS.md`, in per cent, minus is early. "Old" is moved by 0, 15, 30 and 45 m, "new" by quarters of a cell. At 60 m the two are the same places. Data, with the second rule: `drop_places_v0.7.0.json`.

| Bed | 60 m: median | 60 m: worst | 30 m: median, old | 30 m: median, new | 30 m: worst, old | 30 m: worst, new |
|---|---|---|---|---|---|---|
| 12 m every 600 m | -17.7 | -21.6 | -8.5 | -8.5 | -9.6 | -9.8 |
| 4 m every 240 m | -19.1 | -19.2 | -6.7 | -6.7 | -7.3 | -7.3 |
| 6 m every 600 m | -12.6 | -13.8 | -5.6 | -5.5 | -5.7 | -6.5 |
| 40 m every 300 m | -8.0 | -8.9 | -7.6 | -7.7 | -9.3 | -9.3 |
| 30 m every 600 m | -26.1 | -31.3 | -12.0 | -12.3 | -14.6 | -14.6 |
| 60 m every 600 m | -34.0 | -43.3 | -16.4 | **-19.4** | -22.4 | -22.4 |
| 100 m every 900 m | -33.6 | -46.5 | -17.4 | **-22.3** | -24.1 | -24.3 |

- **No bed's worst place moves by more than one point.** The medians of the two highest drops get 3 and 5 points earlier: with two different places the median was the middle of a good and a bad one.
- 17 of the 28 new places are within 10 % at 30 m; of the old it was 18. At 60 m it is 4. Four beds of seven are within 10 % at every place at 30 m, as before.
- v0.6.0 gives the same errors in all 70 runs, to the four digits stored (`drop_places_v0.6.0.json`).
- **Checked against the old records.** `arrival_effects_v0.7.0.json` is reproduced. `grid_convergence_v0.6.0.json` is **not**: it differs by up to 10 points, where 0.2 were allowed.

**Why: the reference in that file is late.** The independent scheme of `scripts/runout_independent_1d.py` has no wall at the end of its grid. On six of the seven beds some of the water runs back to the upper end and stays in the first cell, up to 107 m deep and up to 5.6 % of all the water. What is left arrives later.
`ARRIVAL_EFFECTS.md` knew that and put a wall there; the two older records were never made again. With the wall, at the first place of the grid (`drop_reference_wall_v0.7.0.json`; this check was not planned):

| Bed | Reference, stored | With a wall | Error at 60 m, stored and mended | At 30 m | At 5 m |
|---|---|---|---|---|---|
| 12 m every 600 m | 1144 s | 1126 s | -15.2, -13.8 | -7.5, -6.0 | -2.5, -0.9 |
| 4 m every 240 m | 686 s | 684 s | -19.1, -18.9 | -6.7, -6.5 | -0.5, -0.2 |
| 6 m every 600 m | 1044 s | 1019 s | -13.8, -11.7 | -6.6, -4.3 | -2.8, -0.4 |
| 40 m every 300 m | 128 s | 128 s | -9.1, -9.1 | -9.3, -9.3 | +1.1, +1.1 |
| 30 m every 600 m | 519 s | 515 s | -18.2, -17.5 | -8.6, -7.8 | -1.5, -0.6 |
| 60 m every 600 m | 592 s | 584 s | -37.1, -36.2 | -10.4, -9.1 | -1.9, -0.5 |
| 100 m every 900 m | 1136 s | 1011 s | -42.8, -35.8 | -19.0, -9.0 | **-11.8, -0.9** |

**Over four places of the grid the solver is 7 to 46 % early at 60 m cells and 4 to 22 % at 30 m**, by the rule of the tests, where the old record has 7 to 51 % and 6 to 30 %. "9 to 43 %" and "6 to 19 %", which many pages quote, are for one place only and become 9 to 36 % and 4 to 9 %. At 30 m that place is a good one for the highest drops, so 4 to 9 % must not be quoted alone. The bed with drops of 100 m, which was 12 % early even at 5 m "for a reason not known", is 1 % early there.
The solver is still early at every place of every bed at 60 and 30 m cells (gap 211).

*Added later on 31 December 2026:* the independent scheme has a wall now, and both older records were made again with it: `independent_1d_v0.7.0.json` and `grid_convergence_v0.7.0.json`. They give the figures of this section.
`DROP_REFERENCE.md` has old and new side by side, also for v0.6.0 and v0.5.0.

## 8. Pools in a diagonal channel

Error of the arrival at 60 / 30 / 15 m cells in per cent, minus is early. Data: `diagonal_pools_v0.6.0.json` and `diagonal_pools_v0.7.0.json`.

| Friction | Waves | Diagonal, v0.6.0 | Diagonal, v0.7.0 | Along the grid, both | Independent scheme |
|---|---|---|---|---|---|
| 0.005, 1000 | 2 m, 250 m | -1.4 / +10.7 / +16.1 | -2.3 / +10.7 / +16.0 | -0.5 / +0.2 / +0.3 | -0.8 |
| | 3 m, 400 m | +6.5 / +7.4 / +2.5 | +4.7 / +6.7 / +2.4 | -2.3 / -0.4 / 0.0 | -0.5 |
| | 4 m, 560 m | +8.1 / +7.2 / +2.0 | +6.0 / +6.4 / +1.9 | -1.1 / +0.9 / +0.5 | -0.6 |
| | 4 m, 250 m | +8.5 / +2.9 / +6.2 | +6.2 / +0.4 / +5.1 | +11.2 / +15.8 / +3.0 | -6.4, unsettled |
| | none | -0.4 / -0.6 / -0.8 | -0.1 / -0.5 / -0.7 | +2.4 / +1.4 / +0.6 | -0.7 |
| 0.03, 800 | 2 m, 250 m | -38.5 / -0.2 / +1.1 | **-44.8** / -2.3 / +0.6 | -1.7 / +2.0 / +2.4 | -3.6 |
| | 3 m, 400 m | -34.3 / -21.9 / -15.1 | **-35.8** / -23.6 / -15.7 | -36.3 / -20.0 / -5.6 | -3.1 |
| | 4 m, 560 m | within 1,500 s at 60 m only | within 1,500 s at 60 m only | within 1,500 s at 60 m only | not in 6,000 s |
| | 4 m, 250 m | not in 1,500 s | not in 1,500 s | not in 1,500 s | not in 1,500 s |
| | none | -5.7 / -4.0 / -2.9 | -7.2 / -4.4 / -2.9 | +1.6 / +0.6 / +0.3 | -0.3 |

- **At low friction three beds are within 10 % at 60 m. The fourth is 6 or 13 % late, depending on the reference,** which is unsettled. Item 7 of ADR-0030 does not show there, except that v0.7.0 is 1 to 2 points earlier than v0.6.0.
- **At higher friction it shows.** On the first bed the diagonal channel is 45 % early at 60 m cells, where the same floor along the grid is 2 % early. So it is the diagonal channel at 60 m cells; at 30 m it is 2 % early too. v0.6.0 was 38 % early. This is one place of the grid: at three others v0.7.0 is 35 to 49 % early, and 35 to 42 % on the second bed.
  v0.7.0 is earlier than v0.6.0 at all eight (`diagonal_pools_more_v*.json`). On the second bed the floor along the grid is as early, so there most of it is the cells.
- **The third bed has no settled reference, and may be the worst.** The independent scheme lets nothing through in 6,000 s. This solver does at every cell size, and later as the cells shrink: along the grid after 1,011 s at 60 m cells and 4,165 s at 7.5 m, in the diagonal channel after 1,303 s at 60 m. Against its own finest run 60 m cells are 76 and 69 % early.
- Two misses at 60 m are larger with v0.7.0 than with v0.6.0, by 6 and 2 points.
- **Seen beside it:** at low friction the first bed is 11 % late at 30 m and 16 % at 15 m, in both versions, at one place of the grid. It gets worse as the cells get smaller, while the channel stays two cells wide and so gets narrower. No test has that, and its cause was not looked for.

`tests/unit/models/test_runout_solver_pools.py` holds the two misses as strict expected failures, six tests that fail if an error at 60 m grows by more than a point or changes its sign by more than that, and one that fails if water crosses the third bed sooner than now. Had they been there before v0.7.0, at least three of the seven would have failed. They look at one place of the grid and at 60 m cells only, and take about 2 seconds.

## 9. What was not done

The solver was not changed, and no bound was moved. The older records that carry the late reference were not made again, and the pages that quote them are listed in gap 211. The 20 beds of ADR-0030's reviewer were not found in the repository, so
its 18 % and 14 % are neither confirmed nor refuted.

    python scripts/runout_solver_checks.py step|speeds|places|walls|pools|more --workers 3

*Added later on 31 December 2026:* the records have been made again and the pages corrected (`DROP_REFERENCE.md`). The two missed pools are now read by launch condition L2 and by the benchmark's condition G5.

## 10. The check by a second agent

An AI agent that had not made these measurements was given the changes and the rules. With code of its own it recomputed the late reference on all seven beds, both pool misses with both versions, two of the drop medians, three speeds at 30 m and 80 steps of the comparison on the corridor at 60 m, with other water. **All agreed.**
It also ran the bed with drops of 100 m on a grid that goes on upstream, where no wall is needed: 1,012 s, as with the wall. It did not repeat the runs at 30 m on the corridor.
It found faults in the wording, which are corrected above: "never" had only meant 1,500 s; the drop errors were quoted for one favourable place; and the pool errors were given without saying that they are for one place. The runs in `diagonal_pools_more_v*.json` were made because of it. Sections 1 to 4a were not touched.
