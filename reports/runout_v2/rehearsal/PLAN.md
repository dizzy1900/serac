# Plan of a dress rehearsal on a made-up valley

Written on 1 January 2027, before the first run of the solver. An AI agent (Claude) wrote it. No person has reviewed it.
**Nothing here is about Langtang.** The ground is invented, and every file of it says so. No run is made on the corridor or on any of its beds, no bed is accepted, and nothing here answers a question of the owner.

## What is rehearsed

The steps of [`docs/FROM_ANSWER_TO_RUN.md`](../../../docs/FROM_ANSWER_TO_RUN.md), from the amendment to the library, then the forecast, the locks on alerts and losses, and the sums of avoided loss.

They are done in a scratch copy of the repository (a git clone without a remote, outside the repository), made by `scripts/runout_rehearsal.py stage`. There the real launcher meets a river bed that nobody has accepted, and refuses until the written steps are done. The launcher, runner, library, forecaster and solver are the real code.

**What differs**, and nowhere else:

| | Real | Here |
|---|---|---|
| Ground | elevation models of the corridor | `tests/fixtures/synthetic/runout_rehearsal/made_up_valley.py` |
| Members | 640 main, 884 in all | 16 main, 32 in all |
| Seeds | registered | 14069 to 14071, chosen so that the first 4, 8 and 16 members fill the plan's ranges of friction and volume evenly |
| Limits that go with the number of members | 100 arrivals, 128 in a window, 10 pairs, steps of 128 | 3, 3, 2, steps of 4 |
| L2 | 38 missed cases, 14 without a number | a made-up list that is empty: **this condition is not rehearsed** |
| L4 | eight members with both steps | made-up evidence: **not rehearsed**, because the plain step takes hours |
| L6 | the event record | a made-up record with the design's own ranges |
| Owner's file | written by the owner | made up, in the scratch copy only, and it says so |

Kept as registered: six simulated hours, both cell sizes, the ranges of all seven parameters, the recorder, the files of a member, and the stops at 40 core-hours and 512 MB.

## The made-up valley

A river of 100 km in a strip 1.5 km to each side, on 1,203,579 cells of 60 m and 4,812,210 of 30 m. These sizes are those of a candidate bed. **No other number comes from the corridor.** It lies in the sea off West Africa. It has:

- an invented course that swings across the grid, and a floor that falls steeply at first and gently later;
- three gorges narrower than a cell of 60 m, and a wide flat stretch near the end;
- four drops of 20 to 60 m, four side valleys that drain in;
- two side valleys that leave for good (side outlets) and a gully that leaves and returns (added ground);
- three false walls 40 to 70 m high across the river, marked as patched, and a low real bump.

The bed is made by the real repair, with the rules of `patch-breach`. Built before this plan was written, without any flow: it meets L11 at both grids, has 21 side outlets and 4,307 added cells at 60 m, and its deepest cut is 96 m.

## What is run

1. The stability run at 60 and 30 m.
2. The timing sweep: five members at 60 m, and as many of the same at 30 m as the budget allows.
3. The pilot (8 members), the library (16), the paired blocks, and the verification block (4). The block `grid30` runs four members at 30 m.
4. `assemble-v2`, the reference forecast with its chance of arrival and four volume classes, and the v2 checks.
5. `serac alerting cap` and `serac cascade avoided-loss` on that forecast. Both must refuse. Then avoided loss on a made-up forecast that is no v2 forecast, with made-up costs.

At most 2 processes and 25 core-hours, all at low priority.

## What counts as a fault

- **Passed over:** something broken, missing, changed or unaccepted goes on without a word.
- **Work lost:** a finished member is lost or run again for no reason, or a run that could not be stored is found out only at its end.
- **Blocked:** a written step cannot be done as written, or ends in an error that does not say what to do.
- **Wrong number:** a cost, size or share that is not what was measured.

A fault of the plumbing is mended, with a test first. A fault in the plan, in a limit, or in a number that the owner set is written down and not touched.

| | What is broken on purpose | Expected |
|---|---|---|
| F1 | the launcher before each step is done | refuses, names what is missing |
| F2 | a run stopped in the middle (Ctrl-C), and one killed (`kill -9`) | the member is run again, finished ones are kept |
| F3 | the results folder, or the ledger, may not be written to | refuses before the member is run |
| F4 | the launcher started twice | the second one refuses |
| F5 | one byte of the elevation file changed, and one height of the bed | refused |
| F6 | one byte of a stored member changed, or a file of it taken away | not used silently |
| F7 | members of another bed in the folder | refused, and kept |
| F8 | the library assembled while a member is missing | refused |
| F9 | the verification block before the library is committed | refused |
| F10 | an alert, and a loss, from the v2 forecast | refused |
| F11 | the disk fills up during the block | stops before the next member |

## What is measured

Of each member: processor time, steps, memory, and the size of each file. Also how busy the machine was.

**How the cost of 640 and 884 members is worked out.** Cost goes with friction and volume, so each measured member gives a point, and a straight line in their logarithms gives the cost of each registered member. The registered draws are used as they are. Runs at half the CFL number count double. The range comes from leaving out and repeating measured members, from the spread about the line, and from how busy the machine was. The ten members of [`CELL_SIZE.md`](../../runout/CELL_SIZE.md) are a check from another valley and are not put into the line.
Money is core-hours times the price that `infra/jobs/runout-ensemble-v2.yaml` already holds.

**No arrival or reach of the made-up valley is reported either**, except where it is needed to show a fault. It would mean nothing.

## Afterwards

Two fresh AI agents: one follows the page alone, one tries to refute the cost and to get a forecast from an incomplete library. The report goes beside this plan.
