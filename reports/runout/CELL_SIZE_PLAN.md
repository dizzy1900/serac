# Which cell size does the runout model need, and what does it cost? The plan

1 January 2027. Solver `serac-swe-voellmy` v0.7.0. **NOT r.avaflow.**

This plan was committed and pushed before any new run for it was made and before the programs for it were written. Its results go to
`reports/runout/CELL_SIZE.md` and to ADR-0041, which will be *proposed* and no more.

**Read this first.**

- An AI agent wrote this plan and will write the programs, the beds and the results. No person has reviewed any of it.
- Every bed is made up. No run is made on the Langtang corridor or on an event of the benchmark. No arrival or reach there, seen
  or computed, is read, computed or written. Of the runs on the made-up valley with the size of the corridor only processor time,
  steps, memory, wet cells and bytes are kept.
- The solver, its defaults, the registered design and every threshold stay as they are. What is tried is a program beside them.
- It does not answer question Q4. Nothing is rented and nothing is paid for.
- This is not blind. The stored errors at 60 and 30 m, and for many beds at 15 and 7.5 m, were known when it was written, and so was
  the finding that they shrink with the cells. "Finer cells do not pay" is an allowed result, and so is "no option helps".

## 1. The questions

1. How large is the error of an arrival at 60, 30, 15 and 7.5 m cells, for each known fault, for V shapes and gorges, and for a
   valley with several faults?
2. How much of it do finer cells cure, and how much is detail that 30 m elevation data do not hold?
3. What do one six-hour member and all 884 registered runs cost at each size, in time, memory and disk?
4. Which ways of paying less work when they are tried small?

## 2. What counts as good enough

No new limit is made up. The registered plan already says when an arrival is "resolved by the grid" (gate G-grid, section 4 of
`reports/runout_v2/PREREGISTRATION.md`): the absolute log ratio of arrivals is at most **0.10 in the median** and at most **0.20 at the
90th percentile**, and at most 3 of 32 pairs disagree on whether the flow arrives. That gate compares 60 with 30 m. Here the same
three numbers are applied to a cell size against the best reference there is, over the beds of section 3. The share of pairs is 3 in 32.

- A cell size is **good enough on these beds** if it meets all three, and is so for the valleys of section 3.3 alone as well.
- The worst bed is always printed beside the median. A median over beds that an agent chose is not a probability of anything.
- A bed counts only if its reference is settled: its two finest cell sizes differ by less than 5 %. Others are listed and not counted.
- Errors are printed in per cent of the reference arrival. Minus is early. Early is the side that looks safe and is not free: it
  says that water comes sooner than it does, and hides faults that make it late.

## 3. The beds

### 3.1 The single faults: from the stored records only

`solver_mend_v0.7.0.json` holds passes (P), pools (W), drops (D) and slabs (S) at all four sizes. `l2_evidence_v0.7.0.json` holds the
valley of several faults at 60 and 30 m. `oblique_channels_v0.7.0.json` and `channel_model.json` hold V shapes. They are
tabulated and not run again.

### 3.2 V shapes and gorges narrower than a cell

- **V shapes**: the two stored ones (sides 0.3 and 1.0, slope 5 %), at 0, 20 and 45 degrees to the grid, now also at 15 and 7.5 m.
  Reference: the stored arrivals of this solver along the grid at 2.5 m cells.
- **Gorges**: a slot 40 m deep and 20 or 40 m wide, in the floor of a valley whose sides rise at 0.6 from the edge of the slot, slope
  6 %, `mu` 0.03, `xi` 800, as the V shapes have. A release 30 m deep fills 1,000 m of the slot, so the right flow stays in it.
  At 0, 20 and 45 degrees; at 0 degrees with the slot on the middle of a row of cells and on the line between two. Arrival 3.3 km
  further down, at 0.5 m. Reference: this solver along the grid at 3.75 m, checked at 7.5 m. **That is the same program and not an
  independent answer.**

### 3.3 Valleys with several faults in a row

Along the grid, so that an independent scheme (`runout_independent_1d.py`, at 3.75 m, checked at 7.5) is the reference. Every valley
is run with the grid at four places, moved by a quarter of a cell.

| Valley | Mean fall | `mu`, `xi` | Drops | Pools | Sill | Orders |
|---|---|---|---|---|---|---|
| A, the stored one | 2 % | 0.004, 500 and 0.004, 200 | 12 m every 600 m | waves of 1.5 m every 240 m | 6 m | DSPE, PDES, SEDP |
| B, steep, rough friction | 8 % | 0.05, 1,000 | 60 m every 750 m | waves of 6 m every 300 m | 12 m | DSPE, PDES |
| C, in between | 4 % | 0.01, 3,000 | 24 m every 600 m | waves of 4 m every 300 m | 10 m | DSPE, PDES |

B and C are new because A has thinner friction than most of the registered range and its errors are known. Arrivals are read after
each of the four stretches.

## 4. Two kinds of error, kept apart

The elevation data of the corridor have one height every 30 m. Cells of 15 m then cut each height in four and add nothing that was
seen. The test:

1. The ground of a made-up valley is known at every point. **Truth** is the reference on that ground.
2. It is sampled to 30 m, each value the mean over its square, as a radar product roughly is. Cells of 15 and 7.5 m get heights drawn
   straight between the 30 m ones; cells of 60 m the mean of four.
3. The solver runs on that ground at 60, 30, 15 and 7.5 m, and the reference runs on it at its finest cells.

- **Error of the data** = reference on the sampled ground against truth. No cell size cures it.
- **Error of the computing** = solver on the sampled ground against the reference on the sampled ground. Finer cells cure it.
- What a user would get is the solver on the sampled ground against truth: both together.

Beds: the valleys of 3.3, the wavy floor and the seven drop beds of `SOLVER_MEND.md`, and the gorges of 3.2 (there the "reference on the
sampled ground" is this solver at 3.75 m). Two places of the 30 m samples each, half a sample apart. Real data also have noise, holes
and trees or water for ground. None of that is in it, so **the error of the data found here is the least it can be**.

## 5. How cost is measured

- **The valley**: the made-up one of `scripts/runout_benchmark_cost.py` with the size of the corridor (1,024 by 879 cells at 60 m,
  100 km, 5,100 m of fall), walls of 30 degrees. It is not the corridor.
- **The members**: the registered design v2 as it stands, `settings` included. So a member runs for the whole six hours and **is not
  stopped when it comes to rest**. The stored cost of a member (`cost_v0.7.0.json`) is of runs that stop then, so it may be too low.
  Ten library members: the two most ordinary of each fifth of the friction range, by the rule of `runout_timing_sweep.py`.
- **60 m**: every member whole. **30 m**: members of two fifths whole, all others by pieces. **15 and 7.5 m**: by pieces.
- **By pieces**: the state of the coarser whole run at seven moments (0, 5, 20 minutes, 1, 2, 4 and 5.75 hours) is laid on the finer
  grid, runs on until it has forgotten the coarse cells (60 simulated seconds or 200 steps), and is then timed for at least 50 steps
  and 5 s. Seconds of processor time per simulated second, joined by straight lines over the six hours, give the member. **The check**:
  the same done from 60 to 30 m has to give the whole 30 m runs. How far it is off widens the range of 15 and 7.5 m.
- **Two parts of a step**: what goes with the wet cells, and what goes with the whole grid (sums, copies and the recorder). They
  are timed apart, because only the first is the flow.
- **The recorder** of the ensemble runs along, on the made-up valley's own distances.
- **Memory**: peak of the process at 60 and 30 m, measured. 15 m measured once for a few steps if 6 GB are free, otherwise by cells.
  7.5 m by cells only.
- **Disk**: the four rasters a member leaves, written the same way, at 60 and 30 m, and for 15 and 7.5 m by the growth between those.
- **The 884 runs**: each block of the design at its own settings (half the CFL number costs double), the mean member by fifths of
  friction. **The range**: members drawn again with replacement, times the error of the check.
- **How busy the machine was**: the load and the fixed small run ("yardstick") of the benchmark before and after each timing. All of
  it runs with `nice -n 19`. Times are processor time of one process unless it says otherwise.

Not in the cost and to be said so: making the bed, a failed member run twice, the extension of the library (up to 640 more), the stability and
pilot runs, and the time of whoever watches it.

## 6. What may bring the cost down

An option is called **possible** only if a small version of it ran here and kept the arrival within 2 points of the same cells everywhere,
and the volume to 1e-9. Otherwise it is "not shown". What is saved is measured and not worked out from cell counts alone.

| Option | Small trial |
|---|---|
| a. Fine cells only along the river | First: what share of the cost lies further than 120, 240 and 480 m from the valley line, counted in the timed members. The solver skips dry cells already, so this may be little. Then, along the grid, 60 m and 15 m cells side by side, the fine ones with four steps to one, the volume at the seam corrected. On valleys B and C: fine everywhere but the release; fine only where drops and pools are |
| b. Bookkeeping only where water is | The same member on a grid cut to the surroundings of the water: the same values, and how much faster |
| c. Ground in a cell as a table (subgrid) | A small scheme along the grid whose cells keep a table of volume against level and whose faces keep the highest ground, beside the same scheme with means, on drops, pools and valleys B and C. For tables across the valley the stored trial of ADR-0037 is read and not repeated |
| d. More processors for one member | The compiled step on strips of the grid with a shared edge, in 1, 2 and 3 threads: equal in every value to one thread, or not; and how much faster, at 60, 30 and 15 m |
| e. Few fine members, many coarse ones as a correction | 200 members with friction and volume of the registered range on valley C, at all four sizes. The chance of arrival and the 5, 50 and 95 % arrivals from n fine ones with and without the correction by coarse ones, for the same cost, over 1,000 draws |
| f. Rented machines | A job file in `infra/jobs/` with core-hours and storage from section 5. A price only if read from the provider's page on the day, with the date. Nothing is rented |

Published practice is looked up for a, c, d and e. A DOI is written down only after Crossref resolved it in this session.

## 7. Limits of this plan

- Made-up beds with one agent's idea of what a valley looks like. How often each fault occurs on the real path is not known here.
- One phase, no bed with erosion in the arrival tests (the cost runs have it, as the design does).
- Arrivals in two dimensions rest on the same program at finer cells.
- Nothing here says anything about the stored ensemble, which is from solver v0.2.0.
- The machine is shared. At most three processes run at a time, and nothing here is a benchmark of hardware.
- If time or disk runs out (less than 7 GB free), what was not run is listed as not run.

## 8. The check

One fresh agent gets this plan, the diff and the rules, and tries to refute the result: a cost that leaves something out, a bed chosen
kindly, detail of the data sold as accuracy. What it finds is corrected and printed in the result page.
