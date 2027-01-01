# Which cell size does the runout model need, and what does it cost?

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.** Plan: [`CELL_SIZE_PLAN.md`](CELL_SIZE_PLAN.md), pushed before any run. Record:
[`cell_size_v0.7.0.json`](cell_size_v0.7.0.json). Programs: `scripts/runout_cell_size.py`, `runout_cell_cost.py`, `runout_cell_options.py`, `runout_cell_report.py`.

**Read this first.**

- An AI agent planned, ran and wrote this. No person has reviewed it.
- Every bed is made up. Nothing ran on the Langtang corridor or on an event of the benchmark. The stored ensemble is from solver v0.2.0 and plays no part here.
- It does not answer question Q4. That is the owner's. ADR-0041 makes a recommendation and is only proposed.
- How often each fault occurs on the real path is not known. So no number here is the error of a forecast.

## 1. In short

- **60 m is not enough** on these beds: with 30 m data the median arrival is 15 % off, nearly always early, and the worst is 47 % early. The limit is 10 %.
- **30 m is enough by the plan's limits** (7 % in the median, worst 26 % early), but not where a narrow or steep valley crosses the grid at about 20 degrees: there the flow may never arrive.
- **15 and 7.5 m bring nothing more, as long as the elevation data are 30 m.** What is left is in the data. The one exception is pools.
- **Cost of the 884 registered runs** on this laptop, in hours of one core: about **94** as registered (60 m), **640** with everything at 30 m, **5,600** at 15 m, perhaps 50,000 at 7.5 m. The machine was busy; quiet, about two thirds of that.
- **So the registered 60 m plan is itself above its stop of 40 core-hours**, by this measurement, even on a quiet machine (about 63). The estimate used so far (33) comes from runs that stop when the flow rests. The registered runs do not stop then.
- **No trick makes 15 or 30 m cheap.** Tidier bookkeeping saves about a fifth. Fine cells only along the river save little, because the water already is the river. What helps is that the runs do not depend on each other: on rented machines the 30 m plan would be a matter of roughly 30 to 140 US dollars, if the assumed speed holds.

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

- **From 60 to 30 m the error halves. From 30 to 15 or 7.5 m it does not fall at all**, because what is left is in the data. It was early on all 22 beds: sampling planes off crests and fills pools.
- 30 m looks a little better than 15 m because it errs late where the data err early. That is luck of signs and no merit.
- **The exception is pools.** There 30 m cells are 26 % early, and 15 m cells on the same 30 m data 15 %; the data alone make 13 %.
- With true ground at 15 m the error would be half of what 30 m gives. So finer cells pay only together with finer elevation data, and none are in this project for the corridor.
- **In a gorge finer cells on 30 m data can be worse.** A gorge 20 m wide at 45 degrees is 2 % early at 30 m cells and 390 % late at 7.5 m cells, because the lines between the samples make a row of closed pits. The same at 40 m wide: 5 % early, and 100 % late.
- **This is the least that data can do.** Real data also have noise, holes, trees and water for ground. None of that is in here.
- Part of the "data" error at drops is the reference's: it moves by 6 to 28 % with the length of the ramp that stands for a wall (gap 266), and sampling makes a wall a ramp.

## 4. What it costs

The made-up valley of `scripts/runout_benchmark_cost.py` with the size of the corridor (100 km, 1,024 by 879 cells at 60 m), the registered settings, six simulated hours, with the recorder of the ensemble. Ten members,
two from each fifth of the friction range. Processor time of one process on an Apple M4 laptop.

| | 60 m | 30 m | 15 m | 7.5 m (**not measured**) |
|---|---|---|---|---|
| Cells | 0.9 million | 3.6 million | 14.4 million | 57.6 million |
| One member, `mu` 0.22 to 0.002 | 1.5 to 7 min | 14 min to about 1.2 h | about 1.4 to 10 h | |
| Mean member | **5 min** | **43 min** (38 to 59) | **6.3 h** (6 to 8.3) | about 56 h (38 to 88) |
| **All 884 runs at this size, core-hours** | 74 (70 to 78) | **636** (564 to 876) | **5,600** (5,300 to 7,400) | 50,000 (34,000 to 79,000) |
| With the block of 32 at half the size | **94** (88 to 106), as registered | 815 (734 to 1,110) | 7,200 (6,300 to 10,000) | |
| The bold figures on a quiet machine, about | 63 | 430 | 3,800 | |
| Peak memory of one process | 0.8 GB | 2.1 GB | 5.4 GB | about 20 GB, by cells |
| Rasters of all runs (cap of the plan: 512 MB) | 160 MB | about 500 MB | about 1.6 GB | about 5 GB |

- **How busy the machine was.** Load 9 to 35, 14 in the median, on ten cores. A fixed small run took 0.089 s in the median and takes 0.060 s when the machine is quiet, so everything here is about 1.5 times too slow. "Quiet" divides by that and was not measured.
- **How it was measured.** 60 m: ten whole runs. 30 m: three whole, seven by pieces. 15 m: six by pieces, none whole.
- **The check of the pieces failed in part.** On the three members that ran whole at 30 m, pieces gave 0.85, 1.38 and 1.36 times the true time, 1.31 together: a state taken from coarse cells has too much thin water. So the central figures divide pieces by 1.31; the upper ends leave them as they are.
  At 15 m that the same factor holds is an assumption.
- **Half the cell size costs 8 to 9 times as much** (three whole runs: 7.8, 8.0 and 9.1): four times the cells, twice the steps and some more.
- **The range is narrow because it holds only the choice of members and the check.** It does not hold another machine, another valley, several processes at once or a bed with more cells. A candidate bed of Q3 has 1.34 times the cells; on ground without valley walls one member at 60 m took 3 % less and another 20 % more.
- **Why it is more than was thought.** `cost_v0.7.0.json`, from which `docs/FROM_ANSWER_TO_RUN.md` takes 33 core-hours at 60 m and 264 at 30 m, timed runs that stop at rest, on a quiet machine. The registered runs go on for six hours, and a flow at rest still costs.
- **A sixth to a half of a 60 m member is bookkeeping** and not the flow: the recorder and sums over the dry grid. It is a sixth with low friction and over half with high friction.
- **Left out:** building the bed, a failed member run twice, up to 640 further members if too few arrive, the stability and pilot runs, and whoever watches it. The other files of a member are small and not in the disk figures. Disk at 15 and 7.5 m is by the growth from 60 to 30 m (3.1 to 3.4 times).

## 5. Can the cost come down?

"Possible" means by the plan: a small version ran here, kept arrivals within 2 points of the same cells everywhere and the volume to 1e-9.

| Option | What the small trial gave | Verdict |
|---|---|---|
| a. Fine cells only along the river | In the valley at most 2 % of the wet cells of the whole runs lie more than 240 m from the valley line (on open ground 31 % in one member). **The water is the river**: cells without water cost little today. On valleys B and C, 15 m only at drops and pools, 60 m elsewhere: 69 to 91 % of the cell-steps are left, arrivals up to 4.8 % off. 15 m everywhere but the release: up to 111 % off, and sometimes dearer, because the flow is set off wrongly on coarse cells | **Not shown.** Fails its 2 points, and saves 9 to 31 % of the work |
| b. Bookkeeping only where water is | The same values to the last bit, in 12 of 12 trials. 5 to 23 % less processor time on two members with low and middling friction, 36 to 53 % on one with high friction. It needs a change of `solver.py` and of the recorder, which was not made | **Possible, and worth about a fifth** |
| c. Ground in a cell as a table (subgrid) | At 30 m the median error falls from 16 to 4 (small scheme along the grid, against the same scheme with means). But in 4 of 16 beds at 30 m and 8 of 16 at 60 m **the flow never arrives**: a crest inside the cell stops it, where the real flow would jump or push over. Even at 7.5 m two beds fail | **Not shown.** An earlier trial across the valley line was not taken up either (ADR-0037) |
| d. More processors for one member | Two threads give the same values in 12 of 12 and finish a 30 m member 1.4 to 1.9 times sooner for up to 11 % more processor time (60 m: 1.2 to 1.3 times sooner, 24 to 48 % more). Three threads add little, and **my version with three was not equal in 5 of 12 trials**; the cause was not found | **Possible with two, but it saves nothing**: 884 members can already run side by side |
| e. Few fine members, many coarse ones as a correction | See below | **Possible on one valley, and not within the registered guarantee** |
| f. Rented machines | `infra/jobs/runout-ensemble-v2.yaml`. Nothing was rented. At 30 m with its paired block about 815 core-hours: 30 dollars if a rented processor is as fast as this busy laptop, 136 at the upper end and three times slower. Price read on 1 January 2027, without storage and transfer | **Possible by arithmetic only** |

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
- Option d was timed at 60 and 30 m only.
- About 140 of the short arrival runs and one smoke run of the cost were made at a load above 14, against the rule to wait. Arrivals do not depend on the load.

## 7. What an independent check found

Not done yet when this was written.
