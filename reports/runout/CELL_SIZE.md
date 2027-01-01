# Which cell size does the runout model need, and what does it cost?

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** Plan: [`CELL_SIZE_PLAN.md`](CELL_SIZE_PLAN.md), pushed before any run. Record:
[`cell_size_v0.7.0.json`](cell_size_v0.7.0.json). Programs: `scripts/runout_cell_size.py`, `runout_cell_cost.py`, `runout_cell_options.py`, `runout_cell_report.py`.

**Read this first.**

- An AI agent planned, ran and wrote this. No person has reviewed it.
- Every bed is made up. Nothing ran on the Langtang corridor or on an event of the benchmark. The stored ensemble is from solver v0.2.0 and plays no part here.
- It does not answer question Q4. That is the owner's. ADR-0041 makes a recommendation and is only proposed.
- How often each fault occurs on the real path is not known. So no number here is the error of a forecast.

## 1. In short

- **60 m is not enough** on these beds: with 30 m data the median arrival is 15 % off, too early in two cases of three, and the worst is 47 % early. The limit is 10 %.
- **30 m is at the limit.** It is 7 % off in the median, worst 26 % early. Over two places of the elevation samples it meets the plan's limits; over four it misses one of them by a little (20.9 where 20 is allowed). It meets them on the valleys with several faults, and misses them on drops alone and on pools alone. Where a narrow or steep valley crosses the grid at about 20 degrees the flow may never arrive.
- **15 and 7.5 m bring nothing more if the ground between 30 m samples is drawn in straight lines**, as is usual. Drawn by a curve that keeps every sample, 15 m cells halve the error in the median (to 4 %), but on drops of 60 and 100 m the flow then never arrives in some cases. Nobody has a safe way of drawing it yet.
- **Cost of the 884 registered runs** on this laptop, in hours of one core: about **94** as registered (60 m), **640** with everything at 30 m, **5,600** at 15 m, perhaps 50,000 at 7.5 m. The machine was busy; quiet, about 70 % of that.
- **So the registered 60 m plan is itself above its stop of 40 core-hours**, by this measurement, even on a quiet machine (about 65). The estimate used so far (33) comes from runs that stop when the flow rests. The registered runs do not stop then.
- **No trick that was tried makes 15 or 30 m cheap.** Tidier bookkeeping saves about a fifth at 60 m and a seventh at 30 m. Fine cells only along the river save little, because the water already is the river. Tables inside a cell were tried badly and remain open. What helps is that the runs do not depend on each other: on rented machines the 30 m plan would cost roughly 55 US dollars if they are as fast as this laptop, and up to about 235 if they are three times slower and the upper figure holds.

## 2. How large is the error at each size?

Per cent of the reference arrival. Minus is early.

**Single faults, from stored records** ([`SOLVER_MEND.md`](SOLVER_MEND.md)), least to most over the beds named there:

| Fault | 60 m | 30 m | 15 m | 7.5 m | Finer cells cure it? |
|---|---|---|---|---|---|
| Drops, seven beds | -7.9 to -35.4 | -5.4 to -11.1 | -2.6 to -5.7 | 0.0 to -2.2 | yes |
| Pools, waves of 3 m every 400 m | -46.1 | -25.0 | -6.0 | +0.4 | yes, from 15 m |
| Pass well below the flow's head | +7.5 to +10.3 | +6.4 to +7.2 | +4.1 to +4.6 | +2.2 to +2.7 | yes |
| Pass the flow can just climb (1.05 to 1.2 of its head) | +8.0 to -71.8 | +2.3 to -75.0 | -1.8 to -76.2 | -3.8 to -77.0 | **no, worse** (gaps 252, 262) |
| Slab beside a drop: m² per metre over the edge (30 is an arrival) | 67 to 150 | 5 to 65 | | 0.3 to 14 | mostly |

**Valleys with several faults in a row.** Seven valleys of three kinds, each with two frictions or two releases (14 in all), four places of the grid, four stations:
224 arrivals for each size, which are not independent of each other. The limits are those of gate G-grid in the registered plan.

| Cells | Median error (limit 10) | 90th percentile (limit 20) | Most early | Most late | Within the limits |
|---|---|---|---|---|---|
| 60 m | **9.6** | 17.1 | -25.2 % | +19.0 % | just |
| 30 m | 4.7 | 9.3 | -10.6 % | +14.0 % | yes |
| 15 m | 2.7 | 5.9 | -13.4 % | +16.7 % | yes |
| 7.5 m | 1.6 | 5.7 | -14.5 % | +21.8 % | yes |

- These two columns are absolute log ratios times 100, as in the gate; close to per cent.
- **Errors of both signs hide each other.** Drops and pools make the flow early, coarse cells make it late on thin or slowing flow. 60 m passes partly because of that: on the 2 % valleys arrivals are up to 25 % early and hardly one is late, on the 8 % valleys every one is 2 to 19 % late.
- **With the single beds of drops and pools added (section 3) 60 m does not pass.**
- **The plan wanted the verdict over all beds of its section 3, V shapes and gorges included.** With the 22 beds of section 3 below, the six V shapes and the four cases of the 40 m gorge, all on 30 m data: 60 m 15.1 and 45.3 (fails), 30 m 7.6 and 14.4 with 2 of 32 that never arrive (passes), 15 m 9.1 and 20.5
  (just fails), 7.5 m 9.4 and 19.1 (passes). The V shapes and gorges alone pass at no size.
- On the 8 % valley with the smaller release the solver does *not* come closer to the independent scheme with finer cells: at 7.5 m it is 0 to 14 % late in one order of the faults and 17 to 22 % in the other. There the two programs
  disagree by themselves. Cells do not cure that.

**V shapes that cross the grid** (slope 5 %). Reference: this same solver along the grid on fine cells, so not an independent answer. "never": nothing arrived.

| Shape and angle to the grid | 60 m | 30 m | 15 m | 7.5 m |
|---|---|---|---|---|
| Sides 0.3, 0 degrees | +17 | +9 | +5 | +3 |
| Sides 0.3, 20 degrees | +95 | +32 | +17 | +10 |
| Sides 0.3, 45 degrees | -3 | +5 | +14 | +10 |
| Sides 1.0, 0 degrees | +82 | +11 | 0 | +1 |
| Sides 1.0, 20 degrees | never | never | +60 | +39 |
| Sides 1.0, 45 degrees | -21 | -15 | +5 | +17 |

**A steep valley at 20 degrees to the grid is still 39 % late at 7.5 m.** False pits in the stepped floor hold the flow (gap 208; the bed is question Q3). That is cured by how a bed is made or by a grid that follows the valley, and not by cells that anyone here can pay for.

**Gorges narrower than a cell** (a slot 40 m deep in a wider valley; the true ground). Reference: this solver along the grid at 3.75 m.

| Gorge | 60 m | 30 m | 15 m | 7.5 m |
|---|---|---|---|---|
| 40 m wide, along the grid | +14, or +50 between two rows | +15 | -9 | +4 |
| 40 m wide, 20 degrees | never | never | +33 | +33 |
| 40 m wide, 45 degrees | +28 | -5 | -4 | -4 |
| 20 m wide, along the grid | +52, or +104 between two rows | +53 | +17 | -11 |
| 20 m wide, 20 degrees | never | never | never | +49 |
| 20 m wide, 45 degrees | +70 | -2 | -4 | -7 |

**The reference for the 20 m gorge is not settled**: its two finest sizes differ by 11 %. By the plan it does not count. It is shown because "never" does not depend on it. Those of the 40 m gorge differ by 4 %.

## 3. What finer cells cannot cure: the data

The elevation data have one height every 30 m. A made-up valley was sampled to 30 m and then computed at all four sizes. Cells of 15 and 7.5 m get heights drawn straight between the samples.
22 beds (the 14 valleys, the seven drops, the pools), two places of the samples each, last station:

| | Median | 90th percentile | Most early | Most late |
|---|---|---|---|---|
| **The data alone** (independent scheme on the sampled ground against the true ground) | **9.1** | 18.7 | -28.5 % | -1.4 % |
| The computing alone: 60 m | 10.4 | 32.0 | -39.5 % | +45.7 % |
| 30 m | 4.1 | 16.4 | -15.4 % | +35.1 % |
| 15 m | 2.4 | 5.8 | -5.2 % | +12.4 % |
| 7.5 m | 1.2 | 5.4 | -2.2 % | +11.3 % |
| **What a user gets: 60 m** | **15.1** | 43.6 | -47.3 % | +19.0 % |
| **30 m** | **6.9** | 14.7 | -26.3 % | +12.9 % |
| **15 m** | **8.8** | 19.2 | -31.6 % | +4.4 % |
| **7.5 m** | **8.0** | 17.1 | -29.4 % | +4.0 % |
| For comparison, 15 m cells with true 15 m ground | 3.5 | 6.3 | -13.0 % | +15.5 % |

- **From 60 to 30 m the error halves. From 30 to 15 or 7.5 m it does not fall**, as long as the ground between the samples is drawn in straight lines.
- 30 m looks a little better than 15 m because it errs late where the data err early. That is luck of signs and no merit.
- **The exception is pools.** There 30 m cells are 26 % early, and 15 m cells on the same 30 m data 15 %; the data alone make 13 %.
- With true ground at 15 m the error would be half of what 30 m gives.
- **In a gorge finer cells on 30 m data can be worse.** A gorge 20 m wide at 45 degrees is 2 % early at 30 m cells and 390 % late at 7.5 m cells, because the lines between the samples make a row of closed pits. The same at 40 m wide: 5 % early, and 100 % late.
- Real data also have noise, holes, trees and water for ground. None of that is in here.

**How the ground between the samples is drawn matters as much as the cells** (found by the independent check, run again here). Straight lines do not give the 30 m means back. Two curves that do, 22 beds, two places:

| 15 m cells | Median | 90th percentile | Never arrive | Most late | Pools |
|---|---|---|---|---|---|
| straight lines | 8.8 | 19.2 | 0 of 44 | +4 % | -15 % |
| a curve that never turns back (monotone) | **3.8** | 14.8 | 3 of 44 | +39 % | -6 % |
| a spline | **4.2** | 14.5 | 2 of 44 | +427 % | -6 % |
| for comparison, 30 m cells | 6.9 | 14.7 | 0 of 44 | +13 % | -26 % |

So part of what the table above calls "the data" is the drawing. Both curves overshoot beside high walls, and a dam or pit stands there that is not in the ground. They are no remedy as they are. At 7.5 m it is the same: 2.2 and 2.5 in the median, 3 and 4 that never arrive.

**Where the samples lie matters too.** The same with straight lines at four places of the samples, 7.5 m apart:

| | Median | 90th percentile | Within the limits |
|---|---|---|---|
| 60 m, all 88 | 15.3 | 50.6 | no |
| **30 m, all 88** | 6.8 | **20.9** | **just not** (two places pass, two do not) |
| 15 m, all 88 | 8.8 | 19.0 | yes |
| 7.5 m, all 88 | 8.5 | 17.3 | yes |
| 30 m, valleys with several faults | 5.6 | 10.7 | yes |
| 30 m, drops alone | 9.9 | 24.9 | no; nor does any other size |
| 30 m, pools alone | 29.8 | 30.3 | no; 15 and 7.5 m miss the median too |

**Part of "the data alone" is the reference.** The solver against itself, sampled ground against true ground, moves by 5.3 % in the median at 15 m and 7.2 % at 7.5 m, where the independent scheme says 9.1 %. On one valley (C, drops first, small release) the scheme says 17 % and the solver 2 %. So the data make **5 to 9 %**.

## 4. What it costs

The made-up valley of `scripts/runout_benchmark_cost.py` with the size of the corridor (100 km, 1,024 by 879 cells at 60 m), the registered settings, six simulated hours, with the recorder of the ensemble. Ten members,
two from each fifth of the friction range. Processor time of one process on an Apple M4 laptop.

| | 60 m | 30 m | 15 m | 7.5 m (**not measured**) |
|---|---|---|---|---|
| Cells | 0.9 million | 3.6 million | 14.4 million | 57.6 million |
| One member, `mu` 0.22 to 0.002 | 1.5 to 7 min | 14 min to about 1.2 h | about 1.4 to 10 h | |
| Mean member | **5 min** | **43 min** (38 to 64) | **6.3 h** (6 to 9) | about 56 h (38 to 95) |
| **All 884 runs at this size, core-hours** | 74 (70 to 84) | **636** (564 to 944) | **5,600** (5,300 to 8,000) | 50,000 (34,000 to 85,000) |
| With the block of 32 at half the size | **94** (88 to 115), as registered | 815 (734 to 1,200) | 7,200 (6,300 to 11,000) | |
| The bold figures on a quiet machine, about | 65 | 460 | 4,100 | |
| Peak memory of one process | 0.8 GB | 2.1 GB | 5.4 GB | about 20 GB, by cells |
| Rasters of all runs (cap of the plan: 512 MB) | 160 MB | about 500 MB | about 1.6 GB | about 5 GB |

- **How busy the machine was.** Load 9 to 35, 14 in the median, on ten cores. A fixed small run took 0.089 s in the median and takes 0.060 s when the machine is quiet, so everything here is about 1.5 times too slow. "Quiet" divides each timing by how slow the machine was just then. It was not measured.
- **How it was measured.** 60 m: ten whole runs. 30 m: three whole, seven by pieces. 15 m: six by pieces, none whole.
- **The check of the pieces failed in part.** On the three members that ran whole at 30 m, pieces gave 0.85, 1.38 and 1.36 times the true time, 1.31 together. About a third of the excess is the machine, which was busier during the pieces (1.21 is left when each timing is divided by its own small run). The rest is probably a state from coarse cells with too much thin water; that was not shown. So the central figures divide pieces by 1.31; the upper ends leave them as they are.
  At 15 m that the same factor holds is an assumption.
- **Half the cell size costs 8 to 9 times as much** (three whole runs: 7.8, 8.0 and 9.1): four times the cells, twice the steps and some more.
- **The range** holds the ten members, the check, and at the upper end 8 % because the ten are the most ordinary ones: nine arbitrary members of the library, run whole at 60 m by the independent check, cost 1.08 times what the ten predict, singly 0.7 to 1.7 times. Nine are few. It does not hold another machine, another valley, several processes at once or a bed with more cells. A candidate bed of Q3 has 1.34 times the cells; on ground without valley walls one member at 60 m took 3 % less and another 20 % more.
- **Why it is more than was thought.** `cost_v0.7.0.json`, from which `docs/FROM_ANSWER_TO_RUN.md` takes 33 core-hours at 60 m and 264 at 30 m, timed runs that stop at rest, on a quiet machine. The registered runs go on for six hours, and a flow at rest still costs.
- **A sixth to a half of a 60 m member is bookkeeping** and not the flow: the recorder and sums over the dry grid. It is a sixth with low friction and over half with high friction.
- **Left out:** building the bed, a failed member run twice, up to 640 further members if too few arrive, the stability and pilot runs, and whoever watches it. The other files of a member are small and not in the disk figures. Disk at 15 and 7.5 m is by the growth from 60 to 30 m (3.1 to 3.4 times).

## 5. Can the cost come down?

"Possible" means by the plan: a small version ran here, kept arrivals within 2 points of the same cells everywhere and the volume to 1e-9.

| Option | What the small trial gave | Verdict |
|---|---|---|
| a. Fine cells only along the river | In the valley at most 2 % of the wet cells of the whole runs lie more than 240 m from the valley line (on open ground 31 % in one member). **The water is the river**: cells without water cost little today. On valleys B and C, 15 m only at drops and pools, 60 m elsewhere: 69 to 91 % of the cell-steps are left, arrivals up to 4.8 % off. 15 m everywhere but the release: up to 111 % off, and sometimes dearer, because the flow is set off wrongly on coarse cells | **Not shown.** Fails its 2 points, and saves 9 to 31 % of the work (29 to 39 % on three valleys with less overlap, by the check). About half of each bed is faults, which also limits it |
| b. Bookkeeping only where water is | The same values to the last bit, in 12 of 12 trials. 5 to 23 % less processor time on two members with low and middling friction, 36 to 53 % on one with high friction. It needs a change of `solver.py` and of the recorder, which was not made | **Possible.** Summed over the trials it saves 21 % at 60 m and 14 % at 30 m. The trial's recorder does less than the real one |
| c. Ground in a cell as a table (subgrid) | **The trial was badly built.** It took the top of a cliff that only falls for a dam, so on high drops the flow never arrived (8 of 16 beds at 60 m, 4 at 30 m). Without that false dam every bed arrives, and little gain is left: 15.3 in the median at 30 m against 16.3 with means, 23.5 against 24.9 at 60 m. By then cells on a pure fall have no table at all | **Open.** The trial says nothing for or against it. An earlier one across the valley line was not taken up (ADR-0037) |
| d. More processors for one member | Two threads give the same values in 12 of 12 and finish a 30 m member 1.4 to 1.9 times sooner for up to 11 % more processor time (60 m: 1.2 to 1.3 times sooner, 24 to 48 % more). At 60 m that is the gain of option b and not of the second thread: one thread with the same bookkeeping was as fast in five of six trials. Three threads add little, and **my version with three was not equal in 5 of 12 trials**; the cause was not found | **Possible with two, but it saves nothing**: 884 members can already run side by side |
| e. Few fine members, many coarse ones as a correction | See below | **Possible on one valley, and not within the registered guarantee** |
| f. Rented machines | `infra/jobs/runout-ensemble-v2.yaml`. Nothing was rented. At 30 m with its paired block about 815 core-hours: 33 dollars for the time used, about 55 with processors that wait for the slowest member of their shard, if a rented processor is as fast as this busy laptop; about 235 at the upper end and three times slower. Price read on 1 January 2027, without storage and transfer | **Possible by arithmetic only** |

**Option e.** 200 members with friction and volume of the registered range on valley C, at all four sizes; last station. A library of 640, drawn again 1,000 times, against what all members say at 30 m (root mean square error):

| | Chance of arrival, points | 5 % arrival | Median arrival | 95 % arrival |
|---|---|---|---|---|
| 640 at 60 m | 2.0 | 6.5 % | 8.5 % | 13.3 % |
| 640 at 60 m, corrected by 32 pairs at 30 m (**the runs that are registered already**) | 2.0 | 6.2 % | 6.3 % | 16.9 % |
| 640 at 60 m, corrected by 128 pairs | 2.0 | 5.2 % | 5.0 % | 14.4 % |
| 640 at 30 m | 2.0 | 5.3 % | 5.4 % | 12.4 % |

- The chance of arrival hardly depends on the cells here: 46.5 % at 60 m, 46 % at all finer sizes. Chance draws of members matter more than cells.
- So 128 pairs would give nearly what 640 members at 30 m give, at about a third of their cost. But valley C has small cell errors (4 % at 60 m). On ground with pools and high drops, or in a valley that crosses the grid, this was not tried.
- **It breaks the plan's guarantee.** That rests on bounds that are single members, drawn independently. A corrected share is no such bound.

**Published practice.** Local refinement is standard (Berger et al. 2011, [doi](https://doi.org/10.1016/j.advwatres.2011.02.016)). Tables in a cell come from Casulli 2009 ([doi](https://doi.org/10.1002/fld.1896)) and were carried to river models
by Neal et al. 2012 ([doi](https://doi.org/10.1029/2012wr012514)), for slow floods and not for flow that falls. The small scheme follows Stelling and Duinmeijer 2003 ([doi](https://doi.org/10.1002/fld.537)). Correcting coarse members by few fine ones is Giles 2008
([doi](https://doi.org/10.1287/opre.1070.0496)); Clare et al. 2022 ([doi](https://doi.org/10.5194/nhess-22-2491-2022)) use it for coastal floods. On the size of elevation cells for debris flows: Stolz and Huggel 2008 ([doi](https://doi.org/10.1007/s10346-008-0125-4)). Each DOI was resolved through Crossref on
1 January 2027. **At most an abstract of each was read.**

## 6. Departures from the plan

- **Releases of valleys B and C were changed** before the runs were kept: with 20 and 30 m the independent reference stopped before the last station. The new depths were chosen from the reference alone, but some errors of the solver on the old ones had been seen by then.
- **The pools were first read at the wrong hollow** and run again at the one `SOLVER_MEND.md` uses, after other results were known. They are worse for 60 and 30 m than the first reading.
- **The cost by pieces is divided by what the check found** (section 4). The plan only said that the check widens the range.
- **7.5 m is not measured**: a grid of 58 million cells does not fit in this machine. 15 m: six of the ten members.
- The reference of the V shape with sides of 1.0 is from 5 m cells, not 2.5 m as the plan says.
- **The verdict was first given without the V shapes and gorges**, which the plan includes. Both are now in section 2.
- **Added after the results were known**, because the check asked: two more places of the samples, two curves between samples, tables without the false dam, nine more members.
- Option d was timed at 60 and 30 m only.
- About 140 of the short arrival runs and one smoke run of the cost were made at a load above 14, against the rule to wait. Arrivals do not depend on the load.

## 7. What an independent check found

A second AI agent got the plan, the diff and the rules, and tried to refute the page with its own programs. It is not a person and no specialist. It overturned or weakened eleven points. All are corrected above; the numbers of 1 to 4 and 6 were run again or recomputed here and agree with its own.

1. "Below 30 m nothing is gained, no cell size cures the data": true only for straight lines between samples.
2. "30 m is enough by the plan's limits": it is at the limit, and misses it over four places of the samples, on drops and on pools.
3. The trial of tables in a cell was badly built and said "failed". It is now open.
4. The error of the data is partly that of the reference: 5 to 9 % and not 9 %.
5. V shapes and gorges had been left out of the verdict without saying so.
6. The factor for pieces is partly the load of the machine, and the range left out members that are not ordinary.
7. 815 core-hours cost 33 dollars and not 30, and idle processors were forgotten.
8. Two threads at 60 m gain nothing by themselves.
9. Tidier bookkeeping saves a seventh, not a fifth, at 30 m.
10. Nested cells were charged for overlap that could be smaller. The verdict on them stood.
11. The ADR pointed to this section while it was empty.

**It could not break:** the count of 884 runs and their hours, that 60 m is above 40 core-hours even on a quiet machine, the joining of pieces by straight lines, the seam between 60 and 15 m cells, and that 60 m fails on drops and pools wherever the samples lie.

**It did not check:** memory, the price, the DOIs, the cause of the unequal values with three threads, whole runs at 30 or 15 m, and beds of its own making.
