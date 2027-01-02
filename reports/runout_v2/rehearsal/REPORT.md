# The dress rehearsal on a made-up valley

1 and 2 January 2027. An AI agent (Claude) planned, ran and wrote this. **No person has reviewed it.**
The ground is invented and is no place. Nothing was run on the corridor or on any of its beds, no bed is accepted, and no question of the owner is answered. [The plan](PLAN.md) was committed before the first run.

## In short

- **The chain works.** The real launcher took a repaired bed of the real size from an amendment to a library, a calibration report and a forecast. It ran 32 members in place of 884.
- **It costs more than the plan allows.** All 884 registered runs would take about **136 core-hours at 60 m** (80 to 160). The plan stops at 40. With a main grid of 30 m they take about **910** (500 to 1,170).
- **Five faults of the plumbing** were found and mended, each with a test that failed first.
- **The operator's page was not enough to follow.** A fresh agent with only the page did not reach the goal. The page is corrected; nobody has tried the new one.

## What it costs

Measured on 27 members at 60 m and 4 at 30 m, all for six simulated hours, on a laptop that other projects kept busy. One member ran at a time. A member at half the CFL number was measured too and is not in the line.

| One member | 60 m (1,203,579 cells) | 30 m (4,812,210 cells) |
|---|---|---|
| Processor time | 91 to 727 s, middle one 365 s | 2,128 to 6,759 s |
| Same member, 30 m over 60 m | | 7.6, 7.9, 8.0 and 12.0 times |
| Files | 174 to 444 kB | 585 to 1,085 kB |
| Most memory | 2.3 GB for the launcher, which builds both beds | 2.2 GB in the stability run |

Less friction and more volume cost more. The range of volume and friction is the registered one.

| | 640 runs, 60 m | 884 runs, 60 m | 640 runs, 30 m | 884 runs, 30 m | Plan's stop |
|---|---|---|---|---|---|
| Core-hours, central | 74 | **136** | 644 | **912** | 40 |
| from the spread of the members | 66 to 84 | 120 to 157 | 531 to 823 | 752 to 1,167 | |
| **range to plan with** | 45 to 85 | **80 to 160** | 350 to 830 | **500 to 1,170** | |
| Days, one process on this laptop | 4 | 8 | 38 | 54 | |
| Files, MB | 200 | 293 | 496 | 689 | 512 |
| US dollars | 3 to 13 | 5 to 24 | 26 to 114 | 37 to 161 | |

- **How.** A straight line in logarithms through the measured costs gives each registered draw its cost. The registered block of 32 at 30 m is in the 884. The last column of runs puts every block at 30 m; the plan would also need its paired block at 15 m, which was not measured here.
- **The spread** comes from repeating the sum 4,000 times with members drawn again. Left out one by one, members miss the line by 27 % (one sigma), the worst by 71 %.
- **The range to plan with** is wider. Its low end allows for a quiet machine, 1.5 times as fast, as [`CELL_SIZE.md`](../../runout/CELL_SIZE.md) measured. That page found 94 core-hours (88 to 115) on another made-up valley with fewer cells. The 30 m figures rest on four members, one of which cost half as much again as the others suggest.
- **A check.** The launcher's own rule, given the costs of this line, projects 139 core-hours and 308 MB for the registered plan. On the small design it projected 7.3, and 7.24 were spent.
- **Days** take the 70 % of a processor that a member got here.
- **Dollars** are 0.0408 a core-hour (`infra/jobs/runout-ensemble-v2.yaml`). Low: every processor busy, and as fast as this laptop. High: times 1.44 for waiting and 3 for slower processors, both assumed. Storage, transfer and tax are left out.
- **The ledger grows too.** Each member adds 6 rows, 7.8 kB, to `data/manifest.jsonl`: 7 MB for 884, in a file of 18 MB that git holds.

## What this does to question Q4

Q4 asks which grid, and how much computing. This is not an answer.

- **As the plan stands, the main run will not start on a bed like this.** The pilot of eight members would project far more than 40 core-hours, and condition L5 refuses. Even the low end of the range is twice the stop.
- So the stop of 40 is a decision to take **before** the pilot and not after it. It needs an amendment, whichever grid is chosen.
- At 60 m it is a week of this laptop, or a few dollars of rented machines. At 30 m it is nearly eight weeks, or some tens of dollars up to about 160. At 30 m the files also pass 512 MB.
- Money is not what separates the two. Time on one laptop is.

## What was broken on purpose

| | What | Result |
|---|---|---|
| F1 | stability run and launcher before each step was done | refused, each time with what was missing |
| F2 | `kill -9` in the second member; Ctrl-C in a member | that member ran again from its start. The finished one kept every byte |
| F3 | folder or ledger that may not be written to | refused before the member was run, after the mend |
| F4 | a second launcher | refused, after the mend |
| F5 | one byte of the elevation file; one height of the bed | refused, both |
| F6 | one byte of a stored member | refused and kept, after the mend. The same for one byte of `library.parquet` |
| F7 | a member of another bed in the folder | refused, and kept |
| F8 | assembling with a member missing | refused |
| F9 | the verification block before the library was committed | refused |
| F10 | an alert, and a loss, from the v2 forecast | both refused (exit 2). On a made-up forecast of the older kind, with made-up costs, the sums ran: 4 of 5 assets were costed, and the one without a cost was "undetermined" and not zero |
| F11 | the disk fills up | tried in a test only |

## Faults found and mended

1. **Two launchers could run at once**, and the second would delete the folder of the member that the first was running. There is a lock now. On the old code this was shown by a test only: the try with real members was stopped, because the machine ran out of memory.
2. **A folder or ledger that may not be written to, or a full disk, was noticed only after a member had been run.** Both are checked before each member now.
3. **A changed or missing file of a stored member was not noticed.** `run.json` now holds the hash of each, and a changed member is refused and kept.
4. **L5 said "8 of 8 pilot members timed" when none was.** It counted empty rows.
5. **No command carried the pilot's numbers into the evidence.** `serac runout record-pilot-v2` does.

On the page: steps 14 to 18 were missing; nothing said that the library may have to grow after its first pass; nothing said what goes into the evidence or the L2 row; step 6 asked for something that holds only after step 11.

## Found and not touched

- **The stop of 40 core-hours** does not fit the registered plan (above, gap 309).
- The budget counts finished members only. Time spent on a killed member is not in it.
- With too few pairs on the second bed, the forecast says that no second bed was tried. Here three pairs were.
- Six hours were too short for the farthest place on this made-up valley: too many members were still on their way (G-horizon). That says nothing about another valley. It does show that the check works.

## What was not rehearsed

- Fetching and checking the elevation tiles, and the page's tests of step 4.
- **L2 and L4.** Their evidence was made up. L2 cannot hold today.
- The timing sweep (step 8) and the comparison of the two steps (step 10).
- The allowances for grid and second bed: they need 10 pairs, and there were 4 and 3. The plan said that 2 would do here. That made `assemble-v2` fail, because its rank needs 9, so the registered 10 was put back.
- The growth of the library, because enough members arrived, and a second verification block after a failure.
- Several processes at once, a rented machine, and a run that lasts for days.

## The checks of the forecast

`serac runout validate` ended with errors, as it must on a small design: it keeps its own copies of the limits 128 and 100. With those set to the numbers of the rehearsal, its own calculation agrees with the forecast, the four volume classes and the calibration report. What is left are files that the scratch copy does not hold, and a limit on failures that cannot be met with so few members.

## Files

- `member_cost.json`: cost, friction, volume and file sizes of each member. No arrival and no reach.
- `scripts/runout_rehearsal.py` makes the scratch copy, `scripts/runout_rehearsal_cost.py` the cost figures.
