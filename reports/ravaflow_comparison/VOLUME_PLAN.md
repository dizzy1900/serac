# Where r.avaflow's water goes in serac's comparison: plan of the search

**Written on 1 January 2027 by an AI agent, before any run of its own. No person has reviewed it.** It is not part of the registered plan (`PREREGISTRATION.md`) and changes nothing there: no limit, no case, no row. Nothing here is scored, and no result is called for or against serac. Made-up ground only, 20 to 80 cells a side; nothing about any real valley.

## What was seen before this was written

- The registered plan with its three amendments. Amendment 3 says that the volume grew by 3 to 9 % in the probes whose water lay against the rim, and held to 0.01 % in P4, where no water touched it.
- Of the rows of the running comparison (the file is still being written, and was only read), the fields case, kind, cells, status, volume error, steps and command. 152 rows of r.avaflow break the limit of 2 %, 18 hold, 10 crashed. Every failed run is there twice, because the plan repeats it once. Gains: A1 (+38 % at 60 m, +7 % at 30 m), F (+5 to +19 %), most R runs of B (up to +294 %) and C1. Losses: S runs of B and C (−7 to −89 %), C2 to C4 (−13 to −31 %), D (−58 to −98 %, growing as the cells shrink).
- **Not seen:** r.avaflow's source, any reading of speed or arrival in those rows, and any run on small ground other than what amendment 1 mentions.

So the fault is not one thing with one sign. Water appears where it lies or runs against a wall (A1, F, R), and disappears in channels and over drops.

## How a run is judged

Volume is the sum of the depth grid times the cell area. Its error is the sum at an output over the sum of the grid that was given, minus 1, and the worst over all outputs counts. **Holds:** at most 0.1 %. **Breaks:** more than 2 %, the plan's limit. **Leaks:** between. These three words were fixed here, before a run.

Every run: one container from the local image, 1 processor, 3 GB, no network, one at a time; the raw grids are deleted when they are read. Kept for each run: the command, the volume at every output, r.avaflow's own summary table, the number of steps, and where it helps the map below. One thing is changed at a time, and the run beside it that differs in that one thing is named.

**Where the water goes.** With flag `a` r.avaflow writes depth and depth times speed. From two outputs close together the change of depth in a cell, plus what the fluxes of its own grids carry out of it, should be nothing. What is left is water made or lost in that cell in that interval. The map of it by cell, summed over time, and its sum over the cells by time are stored for each broken case. The output interval is made short for this (0.25 s or less), and it is said how short it had to be for the map to add up to the loss.

## The two chains

**Up from a basin that holds (K).** K0: level ground, 40 × 40 cells of 10 m, no rim, a block of 10 × 10 cells 4 m deep in the middle, at rest, the plan's options, friction of A1 (0.2865°, 0.2865°, −1000), 10 s. The water stays 100 m or more from the edge. It is expected to hold, as P4 did. If K0 does not hold, the search starts there: K0 without friction (P4 made small), then fewer options.
Then one thing is added to K0 at a time, each in the smallest form that could break it:

| | Added | Sizes |
|---|---|---|
| K1 | an even slope, no step | 3, 10, 20, 50 % to the east; 10 % to the north, west and south |
| K2 | one step down across the whole grid, one cell long, 6 cells ahead of the block | 0.5, 2, 4, 12, 60 m; to each of the four sides |
| K3 | one step up, a wall that the water reaches | 1, 4 (as high as the water), 30, 100 m |
| K4 | the plan's rim (2 cells, 100 m up) | far from the water; then with the block lying against it |
| K5 | nothing, but run until the water reaches the open edge | 40 s |
| K6 | the whole ground under water, at rest, with and without rim | level; 3 % |

**Down from a case that breaks (M).** Three cases of the plan made small, cells of 30 m:
- **M-A**, A1 small: 3 % slope, 60 × 20 cells, all under 8 m of water, rim. Taken away in turn: the rim's height (100 m → 10 m → none), the water at the rim (a dry strip of 3 cells), the slope.
- **M-B**, B1 S small: a channel 2 cells wide and 60 long, banks 30 m high, 3 %, full at 14.139 m/s, rim. Taken away in turn: the speed at the start, the banks' height (30 → 8 → 2 m → none), the slope, the rim, the narrowness (2 → 8 cells).
- **M-D**, D2 small: level floors 20 cells long, 12 m down over the last 2 cells, 3 floors, channel 8 cells wide, banks and rim as in the plan, 15 m of water on the first floor. Taken away in turn: the drops' height (12 → 4 → 1 m → an even slope of the same fall), the banks, the rim, the friction.

A chain ends when the run holds. The last thing taken away, put back alone into K0, must break it again; if it does not, two things are needed together and the chain goes on from there.

## The suspects, and the smallest case for each

| | Suspect | It is guilty if | It is cleared if |
|---|---|---|---|
| 1 | **A step of one cell, inside the ground** | K2 breaks and K1 at the same mean fall holds; the loss grows with the step and its map lies on the step | K2 holds at 60 m |
| 2 | **The rim** | K4 with water against it breaks where K0 holds; M-A holds with the dry strip | water against the rim holds |
| 3 | **Water leaving over the edge** | K5: the volume falls once water reaches the outer cells, and a rim stops it. Also whether the outermost cells are computed at all | nothing leaves in K5, or the cases lose where no water is near the edge |
| 4 | **Depth: vertical, or across the slope** | with `ctopo=0` the program turns depths by the local slope on the way in, on the way out or both, and beside a step the local slope is huge. Test: K1 to K3 with `ctopo=1` against `ctopo=0`; the very first output against the given grid, cell by cell; a lake at rest beside a wall (K6), where nothing moves and any change is the conversion alone | output 0 equals the input in every cell and a lake at rest keeps its depths |
| 5 | **The slope limiter and the other numerical options** | a broken case holds with `limiter` 2, 3 or 4, or without the option | all four break alike |
| 6 | **The CFL numbers and the longest step** | a broken case holds with `cfl=0.2`, `0.1` or `0.05`, or with another second value (0.0001, 0.01); or the loss follows the longest step in the summary table. Also the output interval: 0.25, 2 and 10 s must give the same water | the loss does not move with any of them |
| 7 | **The thresholds for thin flow** | a broken case holds, or the loss changes by more than a tenth, when one of the five values is changed alone: the fifth (1e-6) to 1e-9 and 1e-3; the fourth (0.02) to the default 1; the first three to their extremes | the loss stays |
| 8 | **Deformation and the other switches** | a broken case holds with another value of `deformation`, with `csurface`, `cdispersion`, `clayers` or `cstopping` set otherwise, or with every optional switch left out so that the defaults rule; or as a fluid (both angles 0) | the loss stays |
| 9 | **Release as depth, against a hydrograph** | the same water fed in through a hydrograph at the upper end of M-B and M-D holds where the depth grid breaks; and whether the program changes a depth grid at the start | both break alike |
| 10 | **The direction of the cells** | the same ground turned by 90, 180 and 270° and mirrored gives another loss than the turned map of the first. That would show a fault with a direction in it, ours (which way is x) or the program's | the loss turns with the ground |
| 11 | **Single against double precision** | importing the grids as FCELL or with 3 decimals changes the loss; or heights far from zero do (the same ground lifted by 5,000 m) | no change |
| 12 | **How serac adds the volume up** | the sum of `hflow` disagrees with the volume in r.avaflow's own summary table; or cells are missing, shifted or doubled in what is read; or the grid read is not the depth (a maximum, another phase); or the sum should have been weighted by the slope. Test: every run stores both volumes; K0 and a broken case are read by a second reader written afresh for this search | both volumes agree and both readers agree |
| 13 | **The friction and gravity values** | the loss changes with mu, with the third value (−1000, 0, +0.05) or with gravity. The rows say that it hardly does | it does not |
| 14 | **Given speeds** | M-B holds at rest and breaks at speed | it breaks alike |
| 15 | **Cell size option and region** | the loss changes when `cellsize` is left out, or the program's copy of the bed is not the given one | no change |
| 16 | **Our own library** (`segment_release_guard.c`) and GRASS | cannot be taken away: without it the program ends in a memory fault on small maps. Test: one case large enough for GRASS to keep its maps on disk, with and without it | the same water both ways |
| 17 | **The revision of the program** | only revision 7 is in the image, and nothing may be built. What can be done: say which revision the files in the image name, and read whether the release notes speak of volume | stays open if the notes are silent |

After the runs r.avaflow's source is read inside the image, to learn what each option above does and where volume can be lost. It is under the GPL: what it does is said in our own words with file and line, no line is copied, and nothing of serac's solver is written from it.

## Besides the runs

- One agent searches what others know: the manual, the release notes, the papers on r.avaflow and r.avalanche and their predecessors, published comparisons, public issue trackers. It runs nothing.
- If r.avaflow cannot serve: one agent compares the other open programs that could be the independent judge. It installs nothing.
- At the end a fresh agent, given this plan, the diff and the rules, tries to refute the verdict, above all by finding a setting with which the volume holds.

## The verdict will be one of three

1. **serac's use is wrong.** Then the mend is shown on the small cases, and an amendment of the registered plan is drafted, not made, which names what was seen before it was written.
2. **r.avaflow cannot conserve on such ground.** Then: for which cases of the plan a comparison still means something, and whether beds without cliffs, which would be a new plan, could carry one.
3. **Not settled,** and what would settle it.

A setting that makes the volume hold is not by itself verdict 1: it must also be a setting that a careful user would have chosen from the manual, and it must not change the physics that the plan compares.
