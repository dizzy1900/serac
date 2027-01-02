# The dress rehearsal on a made-up valley

1 and 2 January 2027. An AI agent (Claude) planned, ran and wrote this. **No person has reviewed it.**
The ground is invented and is no place. Nothing was run on the corridor or on any of its beds, no bed is accepted, and no question of the owner is answered. [The plan](PLAN.md) was committed before the first run.

## In short

- **The chain works.** The real launcher took a repaired bed of the real size from an amendment to a library, a calibration report and a forecast. It ran 32 members in place of 884, in 7.2 core-hours.
- **It costs more than the plan allows.** All 884 registered runs would take about **136 core-hours at 60 m** (80 to 200). The plan stops at 40. With a main grid of 30 m and its check at 15 m they take about **1,100** (540 to 2,000).
- **Faults of the plumbing** were found and mended, each with a test that failed first: five by reading and running, seven more by a second agent that tried to get a forecast out of a damaged library.
- **The operator's page was not enough to follow.** A fresh agent with only the page did not reach the goal. The page is corrected; nobody has tried the new one.

## What it costs

Measured on 27 members at 60 m and 4 at 30 m, all for six simulated hours, on a laptop that other projects kept busy. One member ran at a time. A member at half the CFL number was measured too and is not in the line.

| One member | 60 m (1,203,579 cells) | 30 m (4,812,210 cells) |
|---|---|---|
| Processor time | 91 to 727 s, middle one 365 s | 2,128 to 6,759 s |
| Same member, 30 m over 60 m | | 7.6, 7.9, 8.0 and 12.0 times |
| Files | 174 to 444 kB | 585 to 1,085 kB |
| Most memory | 2.3 GB resident, **4.3 GB** with what the system had swapped or packed (launcher, which builds both beds) | 2.2 and **3.7 GB** (stability run) |

Less friction and more volume cost more. The range of volume and friction is the registered one.

| | 640 runs, 60 m | **884 runs, 60 m** | 640 runs, 30 m | 884 runs, 30 m, and the pairs at 15 m | Plan's stop |
|---|---|---|---|---|---|
| Core-hours | 74 (44 to 106) | **136 (80 to 200)** | 644 (290 to 1,190) | **1,110 (540 to 1,980)** | 40 |
| Days, one process on this laptop | 4 (2.5 to 6) | 8 (4 to 11) | 36 (16 to 67) | 63 (30 to 111) | |
| Files, MB | 200 | 293 | 496 | 689, without the pairs at 15 m | 512 |
| US dollars, rented | 3 (2 to 19) | 5.5 (3 to 36) | 26 (12 to 210) | 45 (22 to 350) | |

- **How.** A straight line in logarithms through the measured costs gives each registered draw its cost. Two other curves gave 133 to 139 for the 136. The 884 hold the registered block of 32 at 30 m. With a main grid of 30 m that block only repeats members, and the check that the plan would need is 32 pairs at 15 m. Those were not measured here: about 200 core-hours by [`CELL_SIZE.md`](../../runout/CELL_SIZE.md).
- **The range.** Drawing the members again 4,000 times gives 118 to 161 at 60 m and 620 to 1,350 at 30 m, where the growth rests on four pairs. The low end is then divided by 1.5, for a quiet machine. That number is from `CELL_SIZE.md`: the plan wanted it from this rehearsal, whose own minutes differ by 1.13 only, against a quietest minute that may have been busy too. The high end is raised by a quarter for another valley. **That quarter is a judgement.**
- **Checks.** `CELL_SIZE.md` found 94 core-hours (88 to 115) on another made-up valley with fewer cells. The launcher's own rule, given the costs of this line, projects 139 core-hours and 308 MB. On the small design it projected 7.33, and 7.24 were spent. Left out one by one, members miss the line by 27 % (one sigma), the worst by 71 %. The 27 members are only 20 different draws.
- **Days** take the 74 % of a processor that a member got here.
- **Dollars** are 0.0408 a core-hour (`infra/jobs/runout-ensemble-v2.yaml`). The high end also has that file's 1.44 for waiting and 3 for slower processors, both assumed. Storage, transfer and tax are left out.
- **Not in any of these:** up to 640 more library members if too few flows arrive (about 74 core-hours more at 60 m), a second verification block (about 15), building the beds, and members run again.
- **The ledger grows too.** Each member adds 6 rows, 7.8 kB, to `data/manifest.jsonl`: 7 MB for 884, in a file of 18 MB that git holds.

## What this does to question Q4

Q4 asks which grid, and how much computing. This is not an answer.

- **As the plan stands, the main run will not start on a bed like this.** The pilot of eight members would project far more than 40 core-hours, and condition L5 refuses. Even the low end of the range is twice the stop.
- So the stop of 40 has to be decided **before** the pilot, whichever grid is chosen, and changing it needs an amendment.
- At 60 m it is about a week of this laptop, or a few dollars of rented machines up to 36. At 30 m with its check it is about two months, or some tens of dollars up to 350. At 30 m the files also pass 512 MB.
- On one laptop, time separates the two grids. On rented machines, money does, and neither figure is large.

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

By reading and running:

1. **Two launchers could run at once**, and the second would delete the folder of the member that the first was running. There is a lock now, on the folder itself. On the old code this was shown by a test only: the try with real members was stopped, because the machine ran out of memory.
2. **A folder or ledger that may not be written to, or a full disk, was noticed only after a member had been run.** Both are checked before each member now.
3. **A changed or missing file of a stored member was not noticed.** `run.json` now holds the hash of each, and one of itself. A changed member is refused and kept.
4. **L5 said "8 of 8 pilot members timed" when none was.** It counted empty rows.
5. **No command carried the pilot's numbers into the evidence.** `serac runout record-pilot-v2` does.

By the second agent, which tried to get a forecast out of a damaged library:

6. **A library that had failed twice could be used again.** With one member of the second verification block missing, `assemble-v2` dropped the block and its verdict. This was the worst one. A block that is half there now stops assembling, and no block is ever taken out of a library.
7. **The same for any other block**: an incomplete one was left out without a word.
8. **The check did not see a table that the library no longer lists**, once the first verification block was there. It does now.
9. **A forecast did not say that its members were not those of the design** (a wrong member, a hole, half an extension). It does now. `serac runout validate` saw this already.
10. **A changed cost in `run.json`** could lift the stop of 40 core-hours, and even a negative one was taken. Both are refused.
11. **Finished members of other code were deleted** and run again. They are refused and kept.
12. **Deleting the lock file** let a second launcher in. There is no lock file any more.

Numbers 6 to 12 were tried in tests. Numbers 10 and 11 were also tried on the rehearsal's own members: the old ones were refused and kept, a changed cost was refused, and a member run again with the mended code gave the same outcome, byte for byte. The library was not assembled again with real members.

On the page: steps 14 to 18 were missing; nothing said that the library may have to grow after its first pass; nothing said what goes into the evidence or the L2 row; step 6 asked for something that holds only after step 11.

## Found and not touched

- **The stop of 40 core-hours** does not fit the registered plan (above, gap 309).
- The budget counts finished members only. Time spent on a killed member is not in it.
- With too few pairs on the second bed, the forecast says that no second bed was tried. Here three pairs were.
- Six hours were too short for the farthest place on this made-up valley: too many members were still on their way (G-horizon). That says nothing about another valley. It does show that the check works.

- **Nothing binds `library.json` to its tables except the check.** Somebody who edits it by hand gets a forecast with the edited values, and the forecast does not say so (gap 311). `serac runout validate` compares most of them.

## What was not rehearsed

- Fetching and checking the elevation tiles, and the page's tests of step 4.
- **L2 and L4.** Their evidence was made up. L2 cannot hold today.
- The timing sweep (step 8) and the comparison of the two steps (step 10).
- The allowances for grid and second bed: they need 10 pairs, and there were 4 and 3. The plan said that 2 would do here. That made `assemble-v2` fail, because its rank needs 9, so the registered 10 was put back.
- The growth of the library, because enough members arrived.
- A second verification block. The launcher refused it, because its gates count nothing below 100 arrivals. Test A was then run with "it will not be run", and it refused to be run twice.
- Several processes at once, a rented machine, and a run that lasts for days.

## The checks of the forecast

`serac runout validate` ended with errors, as it must on a small design: it keeps its own copies of the limits 128 and 100. With those set to the numbers of the rehearsal, its own calculation agrees with the forecast, the four volume classes and the calibration report. What is left are files that the scratch copy does not hold, and a limit on failures that cannot be met with so few members.

## The two agents

- One (`sonnet`) had only the operator's page. It got to L11 and the stability run, and was stopped by the L2 row, which the page did not explain. It named eleven points; all are corrected. **Nobody has followed the corrected page.**
- One (`opus`) tried to refute the cost figures and the library. The central figures held. The ranges, the days, the dollars and the memory did not, and were written again with its reasons. It did not run the solver, and read some of its findings in the code only. Each was looked up in the code before it was mended.

## What the review found

The agent that reviewed this (Claude, `opus`) added the cost up again without a fitted line, from the nearest measured members: 119 to 132 core-hours at 60 m, against the 136 above. It damaged one real member in each of the 28 entries of its record, in three ways, and in each of its files, and started four launchers at once, one of which was killed. One thing was mended: a record whose own hash had been taken out was refused as a member, but its cost still counted in the budget. Its cost is refused too now.

## Files

- `member_cost.json`: cost, friction, volume and file sizes of each member. No arrival and no reach.
- `scripts/runout_rehearsal.py` makes the scratch copy, `scripts/runout_rehearsal_cost.py` the cost figures.
