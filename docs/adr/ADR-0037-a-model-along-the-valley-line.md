# ADR-0037: A fast model along the valley line is not taken up

- Status: **proposed.** The owner has not decided
- Date: 2026-12-31
- Written by an AI agent (Claude). A second AI agent tried to break it, and its findings are worked in. **No person has reviewed it**
- Plan, committed before the code: `reports/runout/CHANNEL_MODEL_PLAN.md`. Record: `reports/runout/channel_model.json`. Code: `src/serac/models/runout/channel.py`, called by nothing

## Question

The grid solver is far too late, or nothing arrives, in V-shaped valleys that cross the grid (gap 109). Can a model along the valley line, with a cross-section in each cell, give arrival times there?

All ground here is made up. No event was run, and nothing was read or computed for Langtang.

## Answer

**By the plan: it does not help.** The plan asks for every exact case to be met, and two are not. When a dam breaks over dry ground without friction, the front comes 17 % late in a V and 10 % late in a parabola, at 10 m cells. The limit is 3 %. Finer cells bring it nearer (10 and 4 % at 5 m).

That was known before the valleys were run. The limit was not moved. What the rest gave:

| | Limit | Result | |
|---|---|---|---|
| L1 | 11 exact cases | 9 met | **missed** |
| L2 | 5 smooth straight valleys within 10 % | 5 met, 0.5 to 2.8 % early | met |
| L3 | 21 valleys with bends, drops, pools or widenings within 15 % | 18 met, 3 not decided, because their reference has not converged | **not met** |
| L4 | 40 valleys read from a 30 m grid within 20 % | 40 met, at most 15 % early | met |
| L5 | nearer than the grid solver in 12 of 14 crossing V shapes | 13 | met |
| L6 | 100 km and 3 h of flow in under 10 minutes | 199 s on a busy machine | met |

## The bad results first

1. **The dry front in a V**, above. It is the shape the model was made for.
2. **Three cases are not decided.** V shapes with drops (D8, D10) and a steep V with gentle bends (B3) still move by 3.7 to 7.4 % in the grid solver between 5 and 2.5 m cells. The model is 6, 9 and 11 % early against them.
3. **It is early nearly everywhere**, by 0.4 to 11 % in 24 of 26 cases. Early is the side on which a model passes for safer than it is. Part of it is the reference, which still gets earlier as its cells shrink.
   In valleys with many sharp bends it grows: 13 % early with eight, in a cheap test by the second agent.
4. **Over drops the good numbers are partly luck.** Cells of 10 m fit the drops. At other cells from 7.5 to 15 m the 60 and 100 m drops come up to 7 and 8 % early, not 1 and 0.4 %.
5. **Depth is worse than arrival**: 34 % too deep to 26 % too shallow at the station.
6. **The first full run missed six cases through two faults in the code**: steeper slopes than planned, and sections moved before averaging. Both were mended after the results were seen, by going back to the plan. That record is kept in `channel_model_first.json`.

## Beside the grid solver

Error in arrival, both models on the same grids, whose cells hold the mean of the ground, at eight angles:

| Valley | Grid solver, 30 m | Model along the line, read from that grid | The same, with the true volume of water |
|---|---|---|---|
| V, sides 0.3 | 6 to 21 % late | 5 to 7 % early | 2 to 3 % late |
| V, sides 1.0 | 1 to 147 % late | 11 to 15 % early | 1 to 5 % late |
| trough 120 m | 1 to 9 % late | 1 to 2 % early | 5 to 6 % early |
| trough 200 m | 6 % early to 1 % late | 0 to 1 % early | 7 to 8 % early |
| parabola | 4 to 15 % late | 1 % early | 1 % early |

A 6 km valley takes it 1 to 2 s. So does the grid solver at 30 m, in up to 2 s; at 5 m it takes minutes.

## From an elevation grid to sections

- **Finding the line costs little**: at most 1 point of error at 30 m in these smooth valleys.
- **The sections cost more**, mostly because they hold the wrong amount of water. A release of given depth holds 1.3 to 1.8 times too much in a V, whose bottom the grid fills up, and 12 to 17 % too little in a trough.
  With true sections every straight valley is within 3 %.
- **At 60 m cells the good numbers are errors that cancel.** The steep V is 9 to 16 % early as read, and 10 to 105 % late once it holds the true volume.
- **Real pools are levelled away with the false pits.** Only one valley with pools was tried this way.
- Real valleys with terraces, side valleys, gorges under a cell wide and a wandering river were not tried.

## Recommendation

**Drop it: build nothing on it and do not put it in the pipeline.** That is what the plan said would follow. The code stays as research code with its tests.

It would be wrong to read this as "a model along the valley cannot work". The miss is in a front without friction, and with friction the same V is 3 % early. But that is an argument made after the results, and the plan did not allow for it.

If the owner wants to go on, the honest way is a **new plan with valleys not run here**: a limit for fronts with friction, a release given by volume, cells that do not fit the drops, and V shapes with converged references. Until then gap 109 stands as it is.

## What this cannot show

- **Nothing here was tested against an event.** The references are another program of this project, apart from the exact cases and an independent scheme for D1 to D7. Both programs have the same friction, one phase, and a cosine with the sides of the valley in it.
  Without that cosine the model would be 18 to 25 % early against the grid solver in steep V shapes. Which is right is not known (gap 206).
- Spreading over fans, run-up and superelevation at bends, flow that leaves its valley, the start of the slide, and deposits are outside the model.

Gaps 204 to 208 hold what is open.
