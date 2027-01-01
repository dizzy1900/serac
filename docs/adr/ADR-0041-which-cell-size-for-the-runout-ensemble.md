# ADR-0041 — Which cell size the runout ensemble should have, and how it could be paid for

- Status: **Proposed.** Nothing of it is decided. It does not answer Q4 of `docs/OWNER_DECISIONS.md`. That is the owner's.
- Date: 2027-01-01. It follows ADR-0040, also only proposed, which moved pools, drops and slabs from "the solver" to "the cells".
- Written by an AI agent from runs that the same agent planned and made. A second agent tried to refute the results; what it found is in section 7 of the result page. No person has reviewed any of it.

> The solver, its defaults, the registered design and every threshold are as they were. Nothing ran on the corridor or on an event.

## Context

The registered plan runs its main members on 60 m cells and stops if a timing pilot projects more than 40 core-hours. Q4 offered 60 and 30 m with costs scaled from one member. Nobody had said what 15 m costs, where it helps, or where it cannot because the elevation data have one height every 30 m.

Plan: `reports/runout/CELL_SIZE_PLAN.md`, pushed before any run. Results: `reports/runout/CELL_SIZE.md` and `cell_size_v0.7.0.json`.

## What was found, on made-up beds

| Main cells | Median arrival error with 30 m data | Worst | Within the plan's limits | 884 runs, core-hours on a busy laptop |
|---|---|---|---|---|
| 60 m | 15 % | 47 % early | **no** | 94, with the registered block of 32 at 30 m |
| 30 m | 7 % | 26 % early | yes | 636, or 815 with a block of 32 at 15 m |
| 15 m | 9 % | 32 % early | yes | 5,600 |
| 7.5 m | 8 % | 29 % early | yes | about 50,000, not measured |

1. **Below 30 m nothing is gained while the data are 30 m.** The data alone make 9 % in the median. With true 15 m ground, 15 m cells would be 3.5 % off.
2. **No size cures three things:** a pass the flow can just climb (gap 252), a steep or narrow valley at about 20 degrees to the grid (gap 269), and the disagreement with the reference on thin slowing flow.
3. **The registered 60 m plan is above its own stop of 40 core-hours** (gap 267), also on a quiet machine by estimate.
4. **Ways of paying less.** Tidier bookkeeping: about a fifth. Nested cells and tables in a cell: not shown, each failed its test. Threads for one member: no saving. Few fine members as a correction: promising on one valley, and outside the plan's guarantee. Rented machines: about 30 to 140 dollars for the 30 m plan, by arithmetic.

## Recommendation

**Take 30 m for every main block, and nothing finer until there are finer elevation data. Run it as independent single-processor jobs, on rented machines if the owner agrees to pay, otherwise for one to four weeks on a laptop.**

- It is the coarsest size that met the limits here, and the finest that the data support.
- Time five members on the machine that will be used, before anything is promised. The cost here is from a made-up valley on a busy machine.
- It does not make the model validated. At 30 m the errors above remain and have to be stated in every forecast.

If 30 m is refused, 60 m still needs a higher stop than 40 core-hours, and its forecasts would carry about twice the error.

## What an amendment of the registered plan would have to change

It can be made, because no member has run. It has to be committed before any does.

1. **Main grid** of the blocks library, verification, no entrainment, half CFL, 5 mm and repeat: 60 to 30 m (sections 5.3 and 5.5; `design_v2.py`).
2. **The paired blocks.** G-grid compares the main grid with half of it, in `grid30` and for the other river bed in `bed_alt`. Either `grid30` goes to 15 m (about 180 core-hours, 5.4 GB a process, on a bed that nobody has built at 15 m), or 60 m stays as the other half, which then says what 60 m would have done and not whether 30 m is enough. The thresholds stay.
3. **The budget stop** in 5.5 and L5: 40 core-hours cannot hold. A new figure is the owner's.
4. **The storage cap** of 512 MB: about 500 MB of rasters alone are expected at 30 m.
5. **Where it runs.** 5.5 says one member at a time on one Mac. L4 (compiled against plain step) and G-repeat would have to hold on the rented processor too.
6. **L2 and L11** are judged at the grid of the ensemble: L2 has 22 of 38 cases with a number at 30 m, and both beds of Q3 are weakest there.
7. **Only if option e were wanted**, the corrected library: the forecast method itself. Its bounds are single members drawn independently, and a corrected share is not. That would be a new plan and not an amendment.

## Consequences

- If accepted: an amendment as above, the job file `infra/jobs/runout-ensemble-v2.yaml` with a pilot first, and no work on nesting, tables or threads.
- If refused: nothing changes, except that the 40-hour stop will probably stop the registered plan.
- Gaps 267 to 270 stay open either way.

## Not shown

- How often drops, pools, gorges or slanting reaches occur on the real path. So no error here is the error of a forecast.
- Any cost on the corridor, on a rented processor, or of several processes at once.
- Real elevation data: noise, holes, trees and water for ground are not in the made-up samples, so the data error is the least it can be.
