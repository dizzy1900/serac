# Decisions for the owner, 1 January 2027

> **If you will draw the source outlines, stop here.** This page says how the model errs, and your lines
> must not be influenced by that. Read `docs/SOURCE_OUTLINES.md` and nothing else.

Most of what is left waits for you and not for code. This page has every open question, in the order that leads to a first
usable runout forecast. AI agents wrote and checked it. No person has reviewed it, and nothing in it is decided.
**In a hurry? Read [the short sheet](OWNER_SHEET.md): every open question on one page, in the order that helps most. The [form](#form-to-copy) is at the end.**

**Even if you answer everything, the first forecast will be labelled `unqualified`.** It will show the spread of the
model's own runs, with no allowance for the model being wrong ([ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md)).

## Summary

| | Question | Recommendation | When | Blind |
|---|---|---|---|---|
| **Q1** | Who reviews this work? | One runout specialist first | **answered** on 31 December 2026: go on without, for now | |
| **Q2** | Accept solver v0.7.0? | Yes | **answered** on 31 December 2026: accepted | |
| **Q3** | Which river bed may carry the runs? | `lower-of-two` with 30 m cells, or wait | **put again and left open** on 1 January 2027: wait for more evidence. No bed is accepted | yes |
| **Q4** | Grid of 30 or 60 m, and how much computing? | Wait for a timing test | after Q3 | yes |
| **Q5** | What evidence is enough for solver faults that have no measured effect? | A stated bound. Nobody is there to sign it (Q1) | after Q4 | yes |
| **Q6** | Which range of release volumes? | 10 to 200 million m³ | **answered** on 31 December 2026: 10 to 200 | yes |
| **Q7** | May a forecast state the chance that the flow arrives at all? | Yes | **answered** on 31 December 2026: yes | |
| **Q22** | With no volume known, may a forecast answer for each of four volume classes? | Yes | **answered** on 31 December 2026: yes | |
| **Q8** | Do two old accuracy targets still guard promotion? | Yes, for now | **answered** on 31 December 2026: yes | |
| **Q9** | Who draws the source outlines? | Find a person now | **answered** on 31 December 2026: nobody, for now | |
| **Q10** | When does the solver meet a benchmark condition? | Wait for a reviewer | when there is one, or when the benchmark goes on (Q9) | yes |
| **Q11** | Fill false pits in the benchmark's ground? | No. State the limit | **now** | yes |
| **Q12a** | Do extra runs count towards the benchmark's budget? | Yes | **now** | yes |
| **Q12b** | How large may that budget be? | Set it to cover the line of the table that you want | **now**, after Q12a | yes |
| **Q13** | Get the source that settles Chamoli's arrival time? | Yes, if it is cheap | **now** | |
| **Q14 to Q19, Q21, Q23, Q24** | Other parts of serac | in the last table | any time: **they block no runout forecast** | |
| **Q26** | Is serac, for now, research that nobody relies on for a warning? | Yes | before the trial of the chain, **7 January 2027** at the earliest | |
| **Q27** | Where the valley floor rises, shall the output warn? | Yes | before Q4's timing test | yes |
| **Q28** | May ground heights be judged beside an underground tunnel? | Yes. Works on the surface still count | **before NASA's heights are fetched** | yes |
| **Q29** | May the comparison with Langtang move off the front page? | Yes | any time | |
| **Q30** | May agents bring serac's own rules up to date, for you to merge? | Yes | any time | |
| **Q31** | What does an alert say of places it does not name, and of a dam nobody can date? | Say that they are unknown; leave the second as it is | any time | |

**Words used.** *Ensemble*: 884 registered simulations of the Langtang corridor. A forecast is read from the 640 main ones, and the rest check them. None has been run.
*Launch condition* (L1 to L11): a rule that must hold before the first one runs. There is no override. *Benchmark*: a test on six past
events, with rules fixed first. *G3, G8 and so on*: conditions the solver must meet before the benchmark may run. *Core-hour*: one processor core busy for an hour.
*Solver*: the program that computes the flow. *River bed*: the ground under the river in the model, repaired from elevation data. *Grid, cell*: the
model cuts the ground into squares, here 30 or 60 m wide. *Amendment*: a dated addition to a registered plan. *Hash*: a fingerprint of a file.
*M2*: the part that estimates force and mass from seismic records.

## Stay blind

*Blind* means: answer without looking at how far or how fast the model's flow went at Langtang, or when the real flow arrived. This page repeats none of it.
Until you have answered the blind questions, **do not open**:

- the front page `README.md`, `RELEASE_STATUS.md`, `docs/HANDOVER.md`, `data/events/langtang-lhende-2026.json` and the map files in `data/fixtures/osm/` (added on 2 January 2027);
- anything in `reports/` that is not linked here, above all `reports/runout_benchmark/AMENDMENTS.md`, `reports/MODEL_CARD_runout.md`, `reports/runout_range/`, `reports/runout_v2/` and `reports/e2e/`;
- the "Files changed" and "Commits" tabs of a pull request, which show parts of those files or speak of them. The descriptions of 40, 42 and 45 are safe;
- the description of pull request 43 and its ADR-0032, until you have answered Q11. They say which way an answer moves the check against Langtang;

Pull request 53, its study `docs/VOLUME_OPTIONS.md` and ADR-0035 were closed to you until you had answered Q6. You may read them now. They give ratios, and no arrival time or reach.

If you have seen or remember some of it, say so in your answer. The plans must state what had been seen.

## What comes before what

1. **Now:** Q11, Q12a and then Q12b, and Q13. They are about the benchmark, which stands still while nobody draws the outlines (Q9).
2. **The second timing of solver v0.7.0 is done**, so Q12b no longer waits, and Q2 is answered. It gave 74 core-hours (36 to 149) against a budget of 120, where the first, on a busy machine, gave 145.
   All 357 runs were timed again under a rule fixed beforehand (D21 in pull request [40](https://github.com/dizzy1900/serac/pull/40)): a run counts only if the machine was quiet before and after it.
3. **Q3** waits for more evidence, by the owner's answer of 1 January 2027. It does not depend on the solver.
4. **Q4**, after Q3. It needs its own timing test, not run yet: a change of solver or bed makes that test start again.
5. **Q5**, after Q4: the solver decides which faults are on the list, and the grid decides which numbers count.
6. **Last, the answer file** `owner_decisions.json`. The launcher reads four answers from it (Q3, Q6, Q7, Q8), with your name and a date. Only you may write it.
   **Do not write it yet.** It names a bed by its hash, and the code still means today's bed (`d33c0ab7…`), which is refused anyway. Answer in words for now.
   An agent then writes the amendments and changes the code, before any run.

The benchmark (Q9 to Q13) does not hold back the ensemble. But only it can say whether a forecast beats simple laws at places it was not fitted to.

**The open pull requests.** [40](https://github.com/dizzy1900/serac/pull/40) is solver v0.7.0: accepted (Q2) and merged on 31 December. Pull request 43 (Q11) is built on it. Merging it accepts the diagnosis, not the step it proposes.
[46](https://github.com/dizzy1900/serac/pull/46) (Q18) and [47](https://github.com/dizzy1900/serac/pull/47) (Q14) are studies. They were merged on 31 December, which runs nothing and decides nothing. The plan of Q14 and the brief of Q1 are merged too.
[50](https://github.com/dizzy1900/serac/pull/50), a newer plan for M2, was merged the same day as a proposal: it is not registered and nothing of it has been run (Q14). Pull request 53 (Q22), a study, was merged as well, which runs nothing and decides nothing. You may read it now that Q6 is answered.

## Up to the ensemble

### Q1. Who reviews this work? (answered)

**Nobody, for now: the project goes on without a review.** The owner's answer of 31 December 2026, against the recommendation below. It can be changed on any day: the invitation and the brief stay ready.

What follows from it, in an agent's words:

- **No person who knows the field has checked the runout model,** and every page, model card and forecast must go on saying so. A review by another AI agent does not replace one.
- Q3 and Q5 are now the owner's to decide without that advice. The recommendations there were changed on the same day.
- Q10 can wait: it is about the benchmark, which stands still (Q9).

What follows is the question as it stood.

AI agents wrote and reviewed everything. Q3, Q5 and Q10 need a person's judgement.

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| One runout specialist now, a seismologist before the force inversion (Q14) is used | their time; no price known | Q3, Q5, Q10 | a delay |
| Go on without | none | nothing new | faults shared by all the agents stay hidden, and computing is spent on them |

**Recommendation:** the first. [`SPECIALIST_INVITATION.md`](SPECIALIST_INVITATION.md) has all you need for it: the steps, an invitation to fill in, a brief of ten minutes, and commands that make the folder of files to send.
Ask for advice on the blind questions first, then for a review of the solver and the benchmark rules: the amendments to those rules give a Langtang result away. It cannot be the person of Q9, because the review shows how the model errs.

### Q2. Accept solver v0.7.0, or keep v0.6.0? (answered)

**Accepted.** On 31 December 2026 the owner told an AI agent to accept it if it is of high quality and serves the project. The agent judged so from the record; no person has reviewed the solver. What follows is the question as it stood.

Evidence: pull request [40](https://github.com/dizzy1900/serac/pull/40) and [ADR-0030](https://github.com/dizzy1900/serac/blob/1cf9e3c1ad0042e65948b30dfe5fdc4c66cd3c7c/docs/adr/ADR-0030-corner-falls-and-staircase-banks.md), all on made-up ground.

| | v0.6.0 | v0.7.0 |
|---|---|---|
| Test cases missed | 41 | 38. Two are pool tests added later, which 0.6.0 would miss too; without them 36 |
| False energy at a 150 m cliff (limit 2 %) | up to 64 % at 60 m cells, 203 % at 15 m | 0.2 % in the same shapes; in one shape added later 3.2 % at 15 m, 4.6 % at finer cells |
| Slowest channel that crosses the grid between high banks (limit 0.90 of the right speed) | 0.63 | 0.93 |
| Early arrival over drops along the grid, 60 m cells | 7 to 46 % over four places of the grid (corrected; it said 9 to 43 %, at one place and against a late reference) | the same |
| Pools in a diagonal channel two cells wide, 60 m cells | 14 % early on average, 25 % at worst | **18 %, and 36 % at worst** |
| Time for one step | 1 | 1.24 to 1.5, timed on a busy machine |
| Cost of the benchmark (budget 120 core-hours) | 65, busy machine | 74, quiet machine |

- **Accept:** longer runs, one case lost that v0.6.0 met, and the worse pools. It settles the solver for Q4, Q5 and the benchmark, but opens none of them by itself.
- **Mend the pools first:** the cause is known, but it means another version, and every measurement again.
- **Keep v0.6.0:** no new measurements, but the false energy and the slow channels stay.

**Recommendation:** accept, if you can live with the worse pools. The second timing, for which this answer waited, puts the benchmark within its budget by the middle value.
**Unknown:** the cost on real ground, and which way the solver's errors add up on a real valley.

### Q3. Which river bed may carry the ensemble? (waits for more evidence)

**Added on 2 January 2027:** answer Q28 before NASA's heights are fetched, since it decides which stretches of river they may be used on. The next evidence still needs the free NASA account.

**The owner's second answer, 1 January 2027: wait for more evidence. No bed is accepted, and no run at Langtang is allowed.** An AI agent had recommended `lower-of-two` together with 30 m cells, and had named its weaknesses: it passes the rule for river levels on one grid only, fails nine of its own rules at 60 m, and the levels hardly test whether it was cut too deep.
An agent now looks for finer elevation data that need no account, and prepares the rest. **What only the owner can add:** a free NASA Earthdata account, for about 360 more laser crossings and a second laser. The question comes back when there is something new.

The first answer, of 31 December 2026:

**B: an agent builds and tests another bed first.** The owner's answer of 31 December 2026. It allows a design, a build and its checks. **It allows no run at Langtang and accepts no bed:** the owner decides that once the result is there. The owner was asked to say
if they had seen how the flow went at Langtang, and mentioned nothing. The two limits of L11 stay as they are; the owner has not been asked to confirm them.

What follows is the question as it stood, with the recommendation of that day.

Elevation data draw false walls across narrow gorges. Launch condition L11 allows at most 0.5 million m³ of false fill at the corridor's edge and 10 m of fill in the river, on both grids.
L9 asks whether you allow the chosen bed although it fails rules of its own design. Evidence: [results](../reports/runout_bed/RESULTS.md) and [`l11.json`](../reports/runout_bed/l11.json).

| Bed | Edge fill, 60 / 30 m grid (million m³) | Deepest river fill, 60 / 30 m grid | |
|---|---|---|---|
| Today's | 85.6 / 76.3 | 67.3 / 78.5 m | refused |
| `glo-breach` | 0.002 / 0 | 62.0 / 44.1 m | refused, like three others |
| `lower-of-two` | 0.002 / 0 | 0 / 0 m | passes. It was the only one when the question was put |
| `patch-breach`, the bed of option B, built on 31 December 2026 | 0.002 / 0 | 0 / 0 m | passes |

`lower-of-two` fails nine of its own rules at 60 m, and a tenth at 30 m. It cuts the river ground by up to 204 m (60 m grid) and 222 m (30 m grid). Counted from its own lowered floor it breaks the river
limit, with 15.3 and 28.0 m. It believes one elevation source, AW3D30, where two others agree against it; if their ground is kept, it fails at 30 m.

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Allow `lower-of-two` | an amendment and a code change | L11, and this part of L9 | arrivals too early wherever a removed barrier is real |
| B. Try `glo-breach` with longer cuts | a new design, written first, and a new build. A trial without its limits on cuts met L11 | the same, if it passes | it cuts more ground, and may break its own rules too |
| C. Get measured river levels first | unknown | a ground for choosing between beds | a long delay |

**Recommendation, changed on 31 December 2026 after the answer to Q1:** B. An agent writes the design first, then builds the bed and reports. It starts no run, and you decide afterwards whether that bed may carry the ensemble. A rests on one elevation source that two others contradict, and nobody is there to judge that.

**What the new bed means for each option.** When you answer, name the bed. An agent wrote this on 31 December 2026, after the build ([results, section 13](../reports/runout_bed/RESULTS.md)). It is no answer, and no bed is accepted.

- **The pass was expected and is weak evidence.** A trial had met L11 before the design was written. It says only that false walls no longer hold water back, not that the river lies where the bed has it.
- **A, `lower-of-two`:** no longer the only bed that passes. It changes about twice as much ground at 60 m and five times as much at 30 m as `patch-breach`, cuts deeper (204 and 222 m against 87 and 79 m), and rests on AW3D30.
- **B, `patch-breach`:** done as far as you allowed. It fails nine of its own rules at 60 m, two of them because its cuts are longer and deeper than the old limits. It can be repeated without AW3D30. It assumes that a wall across the mapped river is false wherever GLO-30 was patched there. If patches that a second source,
  SRTM, also shows are spared, it fails at 30 m, as `lower-of-two` does. River cells cut by more than the error below all three sources, at 60 / 30 m: 13 / 61. For `lower-of-two` it is 22 / 76, and for `glo-breach` 12 / 41. Allowing it needs an amendment and a code change, as A does. The solver's stability on it was **not** checked, because that needs a run at Langtang.
- **C, measured river levels:** still the only thing that could show which of the two is nearer the truth. Both flow early wherever a removed wall is real.

**What measured river levels mean for each option.** An agent wrote this on 1 January 2027 ([plain account](RIVER_LEVELS.md), [results](../reports/river_levels/RESULTS.md)). It is no answer, no bed is accepted, and no person has reviewed it.
Free satellite levels from before 26 August 2026 were found for 89 of the river's 100 km: a laser (ICESat-2, 79 passes) and a radar (SWOT, 102 days, only downstream of km 20). The rules were written down before any level was compared with a bed. No simulation was run.

- **Rule R3a, which was `null`, is now evaluated, and no bed passes it on both grids.** Share of places within 15 m, 60 / 30 m grid, where 90 % is asked: today's bed 65 / 75 %, `glo-breach` 83 / 83 %, `patch-breach` 84 / 84 %, `lower-of-two` 89.9 / 92 %. **So the plan's own test recommends no bed, and none is recommended here.**
- **How this came about, so that you can weigh it yourself.** The radar heights arrived late. The first comparison that the agent read had the laser alone, and there the plan's test names `lower-of-two`. With the radar, which the plan included from the start, it names no bed. The radar heights are the doubtful ones: many lie hundreds of metres above the gorge.
- **A, `lower-of-two`:** nearest to the levels. It misses R3a at 60 m by one place in 89. Five of its nine misses are a cloud and radar heights far above the gorge, which miss every bed alike; two are sound laser levels 16 and 17 m below it. With the five left out it passes on both grids, but that rule was written after a first result was seen and carries no recommendation.
  At 60 m it is still up to 22 m above the measured floor at km 12.3 to 14.2. It follows AW3D30, the source that agrees best with the levels; that is one finding, not a second one. The levels hardly test whether its deep cuts are too deep: a laser shows a bed to be too high far more easily than too low.
- **B, `patch-breach`:** fails R3a on both grids, and in every other reading of the levels but one. Where the two beds differ most (km 12.3 to 14.2) and at the suspected wall at km 11.9, a laser found the floor 21 to 68 m below this bed, on three and on two different days, each along one ground track and in short stretches. At km 39 to 43 the radar has it 16 to 26 m above the water, and at the suspected wall at km 42.3 that speaks against it by the plan's rule. A bed that is too high there holds water back that the real valley lets through.
- **C, measured river levels:** done as far as it can be without an account. What is left would need a free Earthdata account (about 360 more laser crossings and a second laser, GEDI), levels from the hydropower operators, or a survey. Four of the nine suspected barriers have no level at all.
- **What the levels cannot tell you:** whether a wall across the river is real, how deep the water was, and anything about the flow.

**What finer elevation data mean for each option.** An agent wrote this on 1 January 2027, after you answered "wait for more evidence" ([plain account](BED_EVIDENCE.md), [results](../reports/bed_evidence/RESULTS.md)). It is no answer, no bed is accepted, and no person has reviewed it.
Elevation data with cells finer than 30 m, independent of the beds' sources and from before 26 August 2026, were searched for. The rules were written down before anything was compared; a second agent found holes in them, which were mended before any data were read. No simulation was run and no bed was changed.

- **Nothing could be compared with a bed.** One family of such data covers the corridor: NASA's 8 m models of 2002 to 2016. They need a free NASA account, and agents may not make one or log in. So every place is `null`, each of the nine barriers is `unknown`, and **no bed is recommended.**
- **A, `lower-of-two`, and B, `patch-breach`:** nothing new for or against either. What the river levels said stands.
- **C, more evidence:** the next step is yours. With an account, one command fetches windows of the 8 m strips and the original laser data ([what you would have to do](BED_EVIDENCE.md)); it has never run with a token. A second command then lays them on the river and says for each place what they show; it was tried on made-up valleys only. Small public pictures of the strips show some data on at least three days around every judged place: on 9 and 12 days where the beds differ most, on 3 to 6 days between km 12 and km 44. They cannot show whether a strip saw the floor of a gorge. At three barriers (km 35.1, 36.3, 38.8) only one of those days is outside winter, so evidence that a wall there is real would be thin.
- **Even with the 8 m data the plan recommends no bed** while no bed passes R3a on both grids. The data could speak against a bed at a place, or call a barrier false or real.
- **Later the same day: the open laser scan from the ground tells you nothing about which river bed is right: it could not be shown to lie where it says it lies, so by the rules it does not count, and it saw nothing at the one place under it where the two beds differ by more than 15 m. Question Q3 stands exactly where it stood, and the next evidence that could move it still needs the free NASA account.** It is one survey without a day and could have decided no place alone ([plain account](BED_EVIDENCE.md)).
- **Three smaller choices are yours too** and are set out in the plain account: whether an open product made from the same strips in November 2026 may be read, whether records about the event may be opened for their older elevation models, and whether to ask for data that are not public.

Places to look at, for you or anybody who knows the valley: [Amendment 4, section D5](../reports/runout_bed/DESIGN.md).

Before 31 December, the recommendation was to decide nothing until a terrain or runout specialist had looked at the deep cuts and at the four places in [`l11_profiles.csv`](../reports/runout_bed/l11_profiles.csv). That is still the better way if one is found.
Please also confirm the two limits of L11, which were chosen without data. They must not be moved to fit a bed. **Unknown:** the true river level.

### Q4. Grid of 30 or 60 m, and how much computing?

The registered plan runs its main members at 60 m, and stops if a timing pilot projects more than 40 core-hours or if the files pass 512 MB. 30 m is more accurate: in tests, flow over drops arrives
4 to 22 % early, against 7 to 46 % at 60 m, on seven beds with the grid at four places on each, measured against an independent scheme. In drained V-shaped valleys at 45 degrees to the grid it is up to 33 and 59 %, where friction nearly holds the flow.

| Main grid | Core-hours, v0.6.0 | With v0.7.0 | Storage limit |
|---|---|---|---|
| 60 m, as registered | about 50 | about 60 to 75 | kept, on the plan's own figures |
| 30 m | about 350 | about 430 to 530, or three weeks on one core | broken |
| Mixed: low or high friction at 30 m | in between | in between | broken |

**These are rough estimates made for this page**, scaled from one member with one friction, run for four of the six hours on a busy laptop
([record](../reports/runout/compiled_v0.6.0.json)). **They suggest that even the registered plan may break the 40 core-hour stop.** The limit is part of the plan, so a larger one needs an amendment.
A later estimate is in [`FROM_ANSWER_TO_RUN.md`, "Time and disk"](FROM_ANSWER_TO_RUN.md#time-and-disk).

- **60 m:** cheapest. Risk: larger errors. On the beds of Q3 that cut, a channel is also about 1.5 times larger than at 30 m.
- **30 m:** roughly half the error over drops. Risk: a long run, more disk, an open question in Q5, and the bed of Q3 is weakest there.
- **Mixed.** Risk: low and high friction then carry different grid errors.
- **Any of them on a rented machine:** faster, for money. No price is held.

**What was found on 1 January 2027** ([results](../reports/runout/CELL_SIZE.md), [ADR-0041](adr/ADR-0041-which-cell-size-for-the-runout-ensemble.md), proposed). Made-up ground and a made-up valley with the size of the corridor; an AI agent did it and no person has reviewed it. These costs replace the table above.

| Main grid | Arrival error, median and worst | All 884 runs, hours of one core | Disk |
|---|---|---|---|
| 60 m, as registered | 15 %, 47 % early | about 94 (88 to 115); quiet machine about 65 | 160 MB |
| 30 m | 7 %, 26 % early | about 640 (560 to 940), or 815 with a check at 15 m; quiet about 460 | about 500 MB |
| 15 m | 9 %, 32 % early | about 5,600 (5,300 to 8,000) | about 1.6 GB |
| 7.5 m | 8 %, 29 % early | about 50,000, a guess from the growth | about 5 GB |

**What a rehearsal measured on 2 January 2027** (gap 309 in [the short list](KNOWN_GAPS.md)). 32 members ran on another made-up valley, with exactly the cells of a candidate bed of Q3. An AI agent did it and no person has reviewed it. All 884 runs then take about **136 hours of one core at 60 m** (80 to 200), and about **1,110 at 30 m** with its check at 15 m (540 to 1,980). By these figures the first eight members already project more than the plan's stop of 40 hours at either grid, and the program then refuses to go on. **So this question is about the stop as much as about the grid.**

**What those runs would be worth, asked on 2 January 2027** ([results](../reports/runout/FORECAST_WORTH.md), gaps 338 to 340). On made-up valleys with sides or drops, a forecast from today's program would not keep its own promise at either grid. Its early time should be wrong 5 % of the time. At 30 m it is wrong about 15 % of the time where the valley has sides, and at 60 m most runs there do not arrive at all. As a trial of the method and its checks the runs are worth what they were. Two AI agents checked it and no person has. Work on a better program goes on (`claude/solver-candidate`), **so waiting for its result before this question is a fair answer too.**

- **60 m:** breaks the plan's 40-hour stop too, and did not meet the plan's own limit for arrivals on these beds.
- **30 m:** half the error, and **at the limit**: it meets it on valleys with several faults, and misses it on high drops alone, on pools alone, and by a little when the elevation samples lie elsewhere. One laptop with three programs at a time would need about nine days; rented machines about 55 dollars if they are as fast as this laptop, up to about 235 if they are much slower. Nothing was rented.
- **15 m or finer:** no gain with the elevation data as they are, one height every 30 m, when the ground between is drawn in straight lines. Drawn by a curve, the error halves on most made-up beds, and on a few the flow never arrives. That is not ready for use.
- **Fine cells only along the river:** tried small, failed its test and saves little. **Tables inside a cell:** the trial was badly built, so this is open.
- **A mix of 60 m runs corrected by about 128 runs at 30 m:** nearly as good as 30 m on one made-up valley, at about a third of the cost. It gives up the plan's guarantee and would need a new plan.
- **At no size:** a valley that crosses the grid at about 20 degrees, where the flow may come far too late or never.
- **Anything but 60 m with a 40-hour stop needs an amendment** before the first run: main grid, the paired check, the stop, the disk limit and where it runs. ADR-0041 lists it.

**Recommendation:** wait. After Q3, let an agent run the timing test on a quiet machine ([workflow 2](NEXT_WORKFLOWS.md)). Then take 30 m if you can accept the measured time, otherwise 60 m with its
errors stated in every forecast. Avoid the mix, and approve no paid computing before that. **Unknown:** the real cost across the friction range.

### Q5. What evidence is enough for solver faults without a measured effect?

**Added on 2 January 2027:** later work found more faults of the solver than are listed here, among them where the valley floor rises. Q27 asks whether the output should warn about those; a new solver version would change this question's list.

Launch condition L2 wants the effect on arrival time of every test case that the solver misses. For v0.7.0, 24 of 38 have a number at 60 m cells and 22 at 30 m (v0.6.0: 28 and 27 of 41).
Of the 14 without one at 60 m, ten have an arrival error of 6 to 18 % that cannot be pinned on the fault. In three the fault does not touch an arrival, so no number can exist. In the last, a pool in a diagonal channel, the flow of the reference stays too thin to count as arrived. More runs will not help.
Evidence: [arrival effects, v0.6.0](../reports/runout/ARRIVAL_EFFECTS.md) and [v0.7.0](https://github.com/dizzy1900/serac/blob/1cf9e3c1ad0042e65948b30dfe5fdc4c66cd3c7c/reports/runout/ARRIVAL_EFFECTS.md).

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Keep the rule | none | nothing: neither solver can ever launch | no forecast |
| B. Use the whole measured error for the ten, and a written argument for the three | an amendment and a code change | L2, once the other evidence is filled in | a rule is loosened after seeing which cases fail. Where two errors cancel, the whole error is smaller than the fault |
| C. Mend the solver until nothing is left over | unknown, perhaps never done | L2 | endless solver work |

**Only if Q4 says 30 m:** L2 also forbids creep of a cell or more. A layer that friction holds moves 0 cells. A test slab with a steep edge slumps 3 cells in half an hour and then rests. Which counts?

**Found on 31 December 2026, on made-up beds** ([evidence](../reports/runout/L2_EVIDENCE.md), [its plan](../reports/runout/L2_EVIDENCE_PLAN.md), [ADR-0038, proposed](adr/ADR-0038-evidence-for-faults-without-a-measured-effect.md)). AI agents designed it, ran it and checked it. No person has reviewed it. It is not an answer.

- **For A.** Two of the three arguments that B asks for cannot be given. The slab argument holds on a plane and breaks wherever a drop lies next to the slab. The argument for the flow that stops gives no bound. So A is no longer only "more runs will not help": for those cases nothing on paper helps either.
- **For B, the ten.** In seven the whole error is at least as large as the fault's part on the test's own bed. In one it is smaller by 2 to 3 points, in one the methods disagree about the direction, and in one the answer depends on how wide the place is where an arrival is read. When slope, depth, speed and friction were changed, the two parts did not keep their directions. Friction was tried only far below that of real debris. A second agent then broke the seven just beside the tested beds: with a higher pass, with a little more friction, and with a short release.
- **For B, found on the way.** Where a pass is higher than the flow can just climb, the solver crosses it up to 77 % early at every cell size. Eight cases that L2 already takes hold a number smaller than the fault's part. The pool that had no reference has one 105 m further down: 40 to 47 % early at 60 m cells, 27 to 30 % at 30 m.
- **For C.** The pass, the slab beside a drop and the pools are faults that only a change of the solver removes. What that costs is not known.
- **For C, found on 1 January 2027, on made-up beds** ([results](../reports/runout/SOLVER_MEND.md), [their plan](../reports/runout/SOLVER_MEND_PLAN.md), [ADR-0040, proposed](adr/ADR-0040-whether-the-solver-can-be-mended.md)). AI agents designed it, ran it and checked it. No person has reviewed it. It is not an answer. The line above said that only a change of the solver removes these faults. That was tried. A second agent then tried to break the result, and what it found is worked in:
  - **Pools and drops are faults of the cell size, not of any rule that was tried.** Twelve rules were taken out one at a time. None removes them at 60 or 30 m cells. They shrink as the cells shrink and are nearly gone at 7.5 m. How large the fault over drops is at 30 m is uncertain by about as much as it is, because the reference has a choice of its own there.
  - **The slab beside a drop slumps because the ground of a coarse cell is an average across the edge of the drop.** That belongs to how a bed is made (Q3), and no rule for it exists; the one that was tried errs both ways. Whether the solver's rules have a part in it was not tested.
  - **The pass is three things.** The solver lets no thin sheet of water run ahead; that is why its error grew on finer cells. A setting turns that back on cells of 7.5 m and finer, but not at 60, 30 or 15 m, and only if "arrived" means half a metre of flow. Its equations put 10 to 22 % more flow over a steep pass than the reference's, and nobody here knows which is right. The rest is the cell size. On five new passes of other shapes the solver was late at 60 m, as it mostly is there, and drifted to early on finer cells in the same way, by less.
  - **Nothing that was tried mends any of the four at 60 or 30 m cells.** The two changes that helped somewhere each made a test fail that passes today, one of them by 0.2 %, so neither was taken. The other made a flow on a new bed arrive 246 to 392 % late.
  - **Cost.** No extra time per step was seen. A changed solver means measuring three records again, about four hours of processor time, and making the evidence above again. Four mends that the plan named were not built; only one of them has evidence behind it, and it could at most take two fifths of the error on high drops.
  - So no change of a rule that was tried brings C nearer at 60 or 30 m cells on these beds. Four mends were not tried. What was seen to shrink the faults is smaller cells (Q4).
- **Creep at 30 m.** Counted as a held layer: 0 cells. Counted from half an hour on: 0. Counted beyond what a fine grid gives: 1.5. Counted from the start, as L2 does today: 3, and a solver without any fault would give 1.5 and fail too.
- **Adding up.** On a made-up valley with several faults the whole error was earlier than the sum of the separate ones in 12 of 12, by 2 to 13 points. In one more valley, tried by a second agent, they did add up. So no list of separate numbers can be relied on to bound the error of a forecast.
- A rule loosened after its failures were seen is weaker than one fixed before. ADR-0038 holds a draft of such a rule. It is not in force.

**Recommendation:** B, with the argument for each of the three written out and the ten checked for errors that cancel. A specialist was to sign that. Without one (Q1), the forecast has to say that nobody did. For the slab, let the held layer count, and state the slump. **Unknown:** whether these errors add up or cancel on a real valley.

### Q6. Which range of release volumes? (answered)

**10 to 200 million m³**, as recommended. The owner chose it on 31 December 2026. Within the hour before, they had chosen 10 to 490, and named nothing that they had seen or remembered about Langtang. The plan of the ensemble has both answers as amendments, made before any run, with what the owner was told in between. What follows is the question as it stood.

Thirteen public estimates of the Langtang volume run from 10 to 490 million m³. They do not all measure the same thing: some count rock only, some rock and ice, some infer a mass. The design covers 10 to 160,
and a forecast outside the range is refused. Launch condition L6 fails today because one press estimate, 100 to 200, lies partly outside. L9 wants the range from you.

| Range (million m³) | Estimates inside | Cost | Risk |
|---|---|---|---|
| 10 to 160 | 10 of 13 | the press figure must be named as left out | too narrow if the volume was larger |
| **10 to 200** | 11 of 13 | about 7 % fewer runs for each part of the range | small |
| 10 to 490 | 13 of 13 | about 29 % fewer runs for each part of the range; 29 % of the runs above 160 | much weight goes to figures quoted second hand |

Each option unlocks L6 after an amendment. The two estimates above 200 are 200 to 490, a mass inferred from seismic force and quoted second hand, and 233, adopted for a model run and not peer reviewed. The plan already
names both as left out, in [`launch.py`](../src/serac/models/runout/launch.py).

**Recommendation:** 10 to 200. It leaves out nothing new. An older page of the project suggests 10 to 490. **Unknown:** the true volume, and whether the high figures mean detached volume at all.

### Q7. May a forecast state the chance that the flow arrives at all? (answered)

**Yes.** The owner's answer of 31 December 2026. The field is built since then (`transect_reach`) and was filled from made-up runs only. Alerts do not read it: [ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md) lists what they would need, and three of those points will be questions for you. What follows is the question as it stood.

Today's published forecast format has only an arrival time. It cannot say that some runs do not get to a place, and the alert code would treat every listed place as one that will be hit.

- **Yes:** one optional field and a new minor version of the format. Alerts and loss estimates can then use the forecast. Risk: consumers must learn to read it.
- **No:** the chance stays in the notes, and alerting stays cut off from the new forecast.

**Recommendation:** yes. L9 needs an answer either way, and either lets the ensemble start. Evidence: [ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md).

### Q22. With no volume known, may a forecast answer for each of four volume classes? (answered)

**Yes,** the whole range and the four classes beside it. The owner's answer of 31 December 2026. It does not accept the two other rules of ADR-0035, on warnings and on sources of a volume. The classes are built since then and tried on made-up runs only; the two other rules are not built. What follows is the question as it stood.

**The study behind this question** is pull request 53, not linked on purpose. It says how strongly the volume moves the model's arrivals. ADR-0035 also proposes a rule for warnings and one for which sources of a volume count. **A yes here does not accept those two:** read them before you decide on those.

**With your range, 10 to 200,** the four classes are about 10 to 21, 21 to 45, 45 to 95 and 95 to 200 million m³, each a factor 2.1 wide. The study's figures are for 10 to 160.

The study found nothing that gives a release volume within hours and is good enough to use. Without one, a forecast uses all runs of the range you choose in Q6. Its 5 % bounds are then made to hold on average over that range, and nothing makes them hold for each size of slide.
The classes would be four equal parts of the range, on a logarithmic scale. None may be called likely.

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| **Yes:** the whole range, and the four classes beside it | no extra run. One optional field in the forecast format, in the same step as Q7, a small code change, and an amendment to the plan before any run | bounds for each class. A size learned later can be looked up | three intervals for a place become 15. Programs that read the old format refuse the new field until they are updated |
| **No:** the whole range only | none | nothing | if the bounds turn out weaker for some sizes, the forecast does not say so |
| **Separate messages,** one for each class and one for the whole range | a small code change and the amendment, but no change of format | the same bounds | somebody can take one class for the whole forecast |

**The study's recommendation:** yes. It proposes a test, without extra runs, of whether the classes are needed at all; if not, only the whole range is published. An AI agent wrote the study, and a second one corrected it. **Unknown:** the result of that test, because no run of the ensemble exists.

### Q8. Do two old accuracy targets still guard promotion? (answered)

**Yes, both stay.** The owner's answer of 31 December 2026. They can be replaced once there are measured targets that suit a forecast which does not know the friction. Nothing in the code changes. What follows is the question as it stood.

*Promotion* is your formal release of a model. The targets are 70 % overlap of the flooded area, and an average arrival error of at most 90 s. Both were written for a model that is told the friction. The new forecast is not told it, and will very probably miss both for that reason.

- **Yes:** no promotion until they are met or replaced. Safe, but the block may stay for long.
- **No:** promotion gets easier, with nothing measured in their place.

**Recommendation:** yes, until measured replacements exist. Both answers let the ensemble start. Evidence: [ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md), "Consequences". **Unknown:** what a fair target would be.

## The benchmark: is a forecast any good?

No model has been run on it. `uv run serac benchmark status` lists what stops it.

### Q9. Who draws the source outlines? (answered)

**Nobody, for now.** The owner's answer of 31 December 2026, against the recommendation below. It can be changed on any day: the page for the person who draws stays ready.

What follows from it, in an agent's words:

- The benchmark stands still. `serac benchmark freeze` refuses while the outlines are missing, so no test says whether a forecast beats simple laws at places it was not fitted to.
- The check against Langtang is not lost yet. It is lost only if the rules are frozen without its outline, so **do not freeze them without asking the owner again.**
- An agent must still not draw them.
- The ensemble does not wait for this.

What follows is the question as it stood.

Seven outlines at five sites are missing. Without them four of the six test sites cannot run and count as misses, and the check against Langtang is lost for good if the rules are frozen first.

- **A person who has seen no model result** and can read satellite images: costs their time. The images are free. Unlocks condition G12, which stops every event.
- **An agent:** ruled out. Agents that read this project have seen results.
- **Nobody:** no useful benchmark.

**Recommendation:** find someone now. Send [`docs/SOURCE_OUTLINES.md`](SOURCE_OUTLINES.md) **as a file, never as a link**, and tell them nothing else. **Unknown:** whether the source can be seen at Bondo and Aru, because of shadow, snow and cloud.

### Q10. When does the solver meet a benchmark condition?

The rules count a condition as failed if any test behind it is an *expected failure*, even when its registered number is good. Values are for [v0.7.0](https://github.com/dizzy1900/serac/blob/1cf9e3c1ad0042e65948b30dfe5fdc4c66cd3c7c/reports/runout_benchmark/solver_gates.json).

| Condition | Number, and limit | What it stops today |
|---|---|---|
| G3, a slab at rest stays put | centre moves 0.10 cells, limit 1. **Its front spreads up to 11 cells** | every event |
| G8, no false energy at a cliff | **3.2 % at 15 m cells, 4.6 % at finer ones**, limit 2 %, in one flow | every event |
| G5, speed across the grid | 0.93, limit 0.90 | the main scores of Chamoli and Kolka, and the check against Langtang |
| G9, run-up on a slope | 0.95 to 1.00 at the six sites, limit 0.90 | the main score of Blatten |
| G7, slow flow on steps | 0.16 % drift, limit 5 % | the check against Langtang |
| G10, flow over a sill | **17 % too little**, limit 15 % | the check against Langtang |

- **The registered number decides** (for G3, the centre): opens G3, G5, G7 and G9 with an amendment. Risk: a rule gets easier after its results were seen.
- **Keep the strict reading** (for G3, the front too): costs another solver version with no end date. Nothing opens until then.
- **G8 and G10 fail on either reading.** Each needs a solver change, or an amendment that argues why it does not matter. For G8, the largest drop at such a corner is 39 m at the five sites looked at, not 150 m.

**Recommendation:** ask a runout specialist, one condition at a time, once there is one (Q1). Do not relax G8 or G10 without them. **Unknown:** what any of this does to a real runout.

### Q11. Fill false pits in the benchmark's ground?

In V-shaped valleys that cross the grid, the cells form pits that are not there, and flow arrives late or never. The ensemble's beds are already drained; the benchmark's ground is not.
Evidence: [results](https://github.com/dizzy1900/serac/blob/006aa48d69715a5e3d49460b40ec58c1399f9d14/reports/v_valleys/RESULTS.md) of pull request 43, only on made-up valleys. Filling was proposed first.
An independent review found its tests too weak, and they were made stricter on 30 December. A second review found no bound loosened and agrees with the recommendation, on narrower evidence. Both reviewers were AI agents. Nothing is built.

**Q11a. Build the step that fills them?**

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Only state the limit | none | nothing | flow is 27 to 67 % late at 30 m cells where pits are deep, more in steep valleys, or never arrives. Friction fitted there comes out too low. Over real drops flow is still up to 30 % too early in valleys at 45 degrees to the grid |
| B. Allow one build, at 30 and 20 m cells | one small step, nine tests, an amendment | a fairer benchmark at five of the six sites, if every test is met | where friction nearly holds the flow, it arrives too early over real drops, which is the unsafe side: 20 to 23 % at 31 degrees to the grid and 22 to 33 % at 45, where 18 % is allowed. The other valleys tried stay within it. So a miss is likely, and one miss ends it |

**Recommendation:** A. B probably ends there too. If you choose B, Blatten (8 m cells) and Langtang (60 m) stay unfilled while the others are filled: say whether you accept that.

**Q11b. May the check against Langtang run on ground that still has its hollows?** *Yes:* a note in the amendments, written before the freeze, says what the hollows can do to the result. *No:* the check is reported as not evaluated.
**Recommendation:** yes. Other conditions stop this check today anyway (Q9, Q10).

Pull request 40 asks whether this fault should become a benchmark condition. Ask the reviewer of Q1. **Unknown:** the effect on real ground, and on how far a flow runs.

### Q12. Do extra runs count towards the benchmark's budget, and how large may it be?

If the main table costs more than 120 core-hours, every event gets half the runs. The rules do not say whether extra runs, drawn where evidence is thin, count too.
Evidence: "The cost of the benchmark" in pull request [40](https://github.com/dizzy1900/serac/pull/40). The full record is in the amendments file, which is closed until you have answered.

| Core-hours, middle estimate (range) | v0.6.0, busy machine | v0.7.0, quiet machine |
|---|---|---|
| Main table | 65 (32 to 128) | **74** (36 to 149) |
| With the extra runs expected | 100 (50 to 191) | 115 (56 to 218) |
| With all those of the new analyses | 168 (85 to 309) | 195 (97 to 355) |
| Smaller design, main table | 36 (18 to 73) | 42 (20 to 87) |

The first timing of v0.7.0, on a busy machine, gave 145 for the main table; this one replaces it. By the middle value, which the rules go by, the main table is within 120, also with the extra runs expected, but not with all those of the new analyses. The high ends are over it.
All of it was timed on made-up valleys.

**Q12a, now. Do they count?**

- **Yes:** the budget covers what is really spent. Risk: the smaller design, with weaker results, becomes more likely.
- **No:** only the main table has to fit, and the true cost is hidden.

**Recommendation:** yes, as before the second timing. That advice was to answer before its result was known, so that the result could not steer the rule. The result is now in the table above. If you had seen it, say so in your answer.

**Q12b, now, after Q12a. How large may the budget be?** Keep 120, and take half the runs if the cost is over it. Or raise it: more time on your own machine, and the full design.
**Recommendation:** set it to cover the line of the table that you want, before the rules are frozen. If all extra runs count, 120 does not cover the third line. **Unknown:** what the real events cost.

### Q13. Get the source that settles Chamoli's arrival time?

Two sources for one place differ by about five minutes. While they do, no model can pass every rule, however good it is.

- **Get the full text of Cook et al. 2021, or the original PlanetScope images:** neither is open, and no price is held. It may make the strongest result reachable.
- **Leave it:** free. The best possible outcome is then "inconclusive" on one rule.

**Recommendation:** try for the paper through a library or its authors. Do not buy images yet. It must be settled before the rules are frozen. **Unknown:** whether the paper settles it.

## Blocks no runout forecast

**Added on 2 January 2027:** later work has overtaken part (a) of Q14 in the table below. A plan for the mass now exists and advises against running it (the addition of 31 December in the same row), so stopping M2 is an answer too.

| | Question | Options, with cost and risk | Recommendation | Unknown |
|---|---|---|---|---|
| **Q14** | Run the new plan for M2, which infers force and mass from seismic records? Pull request [42](https://github.com/dizzy1900/serac/pull/42), [plan](https://github.com/dizzy1900/serac/blob/c6ba57ea69782ee0c32783ef7ad0b7b75b542a5c/reports/m2/PREREGISTRATION_v06.md), [ADR-0033](https://github.com/dizzy1900/serac/blob/c6ba57ea69782ee0c32783ef7ad0b7b75b542a5c/docs/adr/ADR-0033-force-and-mass-without-a-direction.md) (proposed). **Added on 31 December:** A new plan for a mass (config 0.7.0, [`reports/m2/PREREGISTRATION_v07.md`](../reports/m2/PREREGISTRATION_v07.md)) is written and not registered, and it advises not to run it: the mass needs a height fallen that nobody has in the first days, it feeds nothing in serac, and it would very probably fail its own test; so the question is now whether M2 may rest without a mass, and whether you have a use for a force alone, which only the 0.6.0 plan would test. | The 0.6.0 plan gives no direction, and **is expected to fail its own mass rule**, which leaves a force alone. (a) Is a force alone worth having? Run it: about 280 MB, at most 10 core-hours, and held-out records are used up. Or mend the mass first. If you want it run, ask for the mass rule to be tried first on the three known slides: once the code exists that takes under one core-hour and uses up nothing. (b) Give a direction when an older slope test passes, and none otherwise? On made-up slides it let no reversed case through, but stayed silent on 38 % of the right ones that drop first. With older settings it missed 9 of 55 reversals. (c) The Mount Steele event was in noise data used earlier: still blind, or not? | (a) Mend the mass first, unless you have a use for a force alone: nothing in serac uses one, and publishing it needs a contract change. (b) No. The plan measures it on new records first. (c) Not blind. **A seismologist should check all three** | whether a proposed way to mend the mass holds. The study in [47](https://github.com/dizzy1900/serac/pull/47) says it does on made-up slides if somebody can say how far the slide fell, and advises a new plan instead of this one. A review by another AI agent agrees with that advice, but expects the mass to read low and asks for ten changes first (ADR-0034). A second review, by an AI agent, found no bound of the new plan looser than before and agrees with (a) |
| **Q15** | Delete the records of M2's ten validation events that an earlier design downloaded? | Delete: they are fetched again later. Keep: someone may look | Delete any copy, and say so in the plan | whether a copy exists: nobody has looked, so that they stay unopened |
| **Q16** | How should asset costs be used? Seven of 14 assets now have a published cost ([list](ASSET_VALUES.md); it mentions damage by the real flow, so open it after the blind questions) | (a) Prices from 2003 to 2026: leave them apart, or bring them to one year with a price index? (b) The share at risk, 35/65 between headworks and powerhouse, is a guess: keep it, or cost nothing until there is a source? (c) Keep the rule that derives a value from capacity where nobody has searched? | (a) Leave them apart until there is a sourced index. (b) Keep it marked as a guess, and ask a hydropower engineer. (c) Drop it: such a value has no source for the plant | what share a flood can destroy. No loss can be costed until a forecast gives a depth |
| **Q17** | Order satellite data for the slope watch? | Langtang: 275 jobs, 11.7 GB. Chamoli: 267 jobs, 11 to 13 GB. Free, but over the 5 GB limit. It re-examines a known event and predicts nothing | Not yet. If you do, Langtang first, with the registered settings (coherence 0.30, 5 pixels, 15 dates) unchanged | whether the account's credits cover it |
| **Q18** | Plan a third landslide detector? | The second found at most 2 of 6 landslide groups within its false-alarm limits; 3 were needed. It takes 14 to 18 minutes to decide | Not now, and only with a design that decides within 180 s. A study in [46](https://github.com/dizzy1900/serac/pull/46) says that open live stations in the Himalaya are too far apart for any design. It advises asking for live data from three stations near one valley first, with a draft letter you could send, or testing the idea where such stations exist, as in the Tien Shan. Keep the unopened test set closed | whether closed or national networks would share live data |
| **Q19** | Build part 1 of the slope inventory? [ADR-0023](adr/ADR-0023-slope-inventory.md) (proposed) | Under 400 MB and a few hours; no money. Its own test will probably end "not settled" | Accept the design, build later | whether relief says anything about Himalayan slopes |
| **Q21** | Correct item 2 of "never claim" in `CLAUDE.md`? It says that the placeholder detector fires on background noise in both recordings | On Langtang it first fires 45 s after the origin. Correcting costs one sentence; leaving it keeps a known error | Correct it. It is still not a detector | |
| **Q23** | May the comparison with r.avaflow be given a wider rim and run again? serac's runout solver has never been checked against another program. The comparison was registered and run, and ended as "not done", because 80 of 86 runs of r.avaflow broke its limit on volume. [The cause](../reports/ravaflow_comparison/VOLUME_RESULT.md) is the rim of serac's own grids: it lies where r.avaflow computes nothing | (a) Yes: make the drafted amendment (section 7 there) and run r.avaflow again. No money. The first round took about 20 hours on the Mac mini, and this one would take longer, since its grids are three to ten times as large. (b) No: it stays "not done". (c) Write a new plan with another program, Kestrel first. Against (a): it is a change made after failures were seen, which the plan forbids for settings, and serac's own speeds in every case and r.avaflow's in one have been seen since | (a), after one case of the plan at full size, outside the record, has shown that the volume holds | how wide a rim is enough at full size. Some cases may fail all the same, since water also creeps up walls in r.avaflow |
| **Q24** | What should a forecast say about the error of its own model? An agent tried to give an honest "not before" time and could not: on made-up valleys the earliest time of a run was usually later than that of the same equations on finer cells, and where a flow only just crosses a rise it can be later without any measured limit ([result](../reports/runout/NOT_BEFORE.md), [ADR-0048](adr/ADR-0048-what-a-forecast-says-about-its-solvers-error.md), proposed) | (a) Add one plain sentence to every forecast: the earliest time shown is not an earliest time for a real flow, which may come sooner and may reach a place that is not shown. (b) The same, and a field that names for each place why no limits can be given, such as "the path crosses a rise". That changes a published contract. (c) Change nothing: every forecast is labelled `unqualified` already | (a) now, and (b) when the contract changes next anyway. Whoever reads the time should not have to know what `unqualified` means | how often a real flow is near such a limit |

## Added on 2 January 2027

An agent read the gaps that waited for you without a question and wrote these five. AI agents wrote them; no person has reviewed them. None is answered.

### Q26. Is serac, for now, research that nobody relies on for a warning?

*Blind:* no need. **Before the four-day trial of the whole chain**, which starts on 7 January 2027 at 19:12 UTC at the earliest.

serac can now tell whoever runs it that it is not listening. It tells nobody else, and nothing decides whether it should ([ADR-0044](adr/ADR-0044-who-is-told-that-the-system-is-blind.md), proposed; [how it works](SILENCE.md)). The trial can also pass although serac was "partly blind" most of the time (gap 315).

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **Yes** | The signs for the operator stay as built. serac tells the public nothing. The trial asks for no minimum share of time listening; its report gives the longest time without it. Gaps 286 and 315 stop waiting. This accepts no other part of ADR-0044 | none | somebody uses the public code as a warning although the pages say not to |
| **No, I want somebody to rely on it** | Say what kind of body, and no person's name: the repository is public. The authority that may warn there decides what people are told. A minimum share of listening time must be set before a trial, and a way to people designed | not known | a promise that today's detector cannot keep |

**Recommendation:** yes. The detector is a placeholder that cannot recognise a landslide reliably, and no way to people is built. **Unknown:** whether people act better when told that an alarm is out of order; no study was found.

### Q27. Where the valley floor rises, shall the output warn that an arrival may be wrong?

*Blind:* yes. An agent is trying for a better version of the program on the branch `claude/solver-candidate` since 2 January 2027. Whether you accept one is a question of its own, as Q2 was, and is asked only if there is something to accept. It is better settled before the timing test of Q4, which a new version would make start again.

On made-up valleys the program can show the flow late, or not at all, where it only just gets over a low step in the floor, and too early behind pools and over a ridge across the valley (gaps 298, 252, 318). The cause of the first two is partly known ([ADR-0054](adr/ADR-0054-what-to-do-about-a-rise-in-the-valley-floor.md), proposed). The mend found for them makes twelve of the program's own tests fail, and none is known for the third.

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **No** | The faults stay written down, and nothing beside an arrival says so | none | somebody reads an arrival time, or none, as safe |
| **Yes: warn** | An agent writes and tests a rule that finds places behind a rise, and the output says that an arrival there may be late or missing, or early. Nothing stored changes. Putting it into the published forecast format changes that format, which you would be asked about. Gaps 318, 262, 272 and 295 stay as known faults; a better version may take them up | agents' work | the rule has never been written and may miss places. Every river bed has rises, so the warning may stand almost everywhere and be ignored |

**Recommendation:** yes. The mend found so far loses twelve tests and was tried on made-up strips only, so it is not ready to be asked for, and a warning is needed until something is. **Unknown:** how often a real flow meets such a case, and whether a rule for "behind a rise" works on real ground. An earlier rule that read such places from the model's own squares did not work (gap 299). What a forecast says about itself is Q24.

### Q28. May ground heights be judged beside an underground hydropower tunnel, which now counts as waterworks?

*Blind:* yes. **Before NASA's heights are fetched** (the account of Q3).

When the two river beds are compared with finer heights, river near a dam or other hydropower work is skipped, because a structure looks like ground. The rule was written before any height was read; the code that applies it counts a tunnel too ([plain account](BED_EVIDENCE.md), gap 321). Here the tunnel runs in the rock beside the river, 275 and 456 m away at its two stretches near km 48, and is the only mapped work named for 14 of the 115 places that are judged.

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **Yes: a tunnel does not count;** what stands on the surface still does | A dated change of the rule, before any NASA height. Two mapped things on the river that the code does not count today must then be counted: the weir of the same project, which only the tunnel covers now, and the site of another project (gap 336). Stretches open up, one of them at a suspected false wall | a small change of code | a structure that is on no map is read as ground. And it loosens a rule after it was seen what the rule closes |
| **No: it counts** | Nothing changes. Those stretches say "cannot tell" from finer heights for good | none | the evidence you are waiting for says nothing there |

**Recommendation:** yes. A tunnel in the rock changes no height on the surface. **Unknown:** how many of the 14 places then get a finding; the finer data may see nothing in the gorge. With both things of gap 336 counted, 4 of the 14 stay wholly closed and 10 open at least in part (the code's own flagging was run on the map). **It does not open everything:** where the two beds differ near km 48, the site of the other project still closes the river if it is counted. The place near km 17 that decides most between the beds lies beside a real dam, so neither answer opens it. A laser scan from the ground has been read on another stretch of this tunnel, not at that place.

### Q29. May an agent move the comparison with what happened at Langtang off the front page?

*Blind:* you need not look, and should not open the front page until your blind questions are answered.

The front page of the repository sets the model beside the real event, so the first page a visitor sees is one you may not (gap 278).

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **Yes** | An agent moves it to a page of its own. The front page keeps a sentence that no event has validated the model, and a link. You still do not open the front page until an agent has done it and a second one has checked it | a small change of documents | a visitor misses the comparison |
| **No** | It stays, with the warning that is on top today | none | you, or the person who draws outlines, read it by accident |

**Recommendation:** yes. Nothing is hidden: the comparison stays public, one click away.

### Q30. May agents bring serac's own rules up to date, each as a change that only you merge?

*Blind:* no need.

Two things are known to be wrong or missing and are yours, because they are your rules:

- `CLAUDE.md`, the file every agent obeys, is out of date: one sentence about the placeholder detector (Q21), the roles of helpers it lists (gap 148), and a few counts and lists.
- The check of the landslide detector never asks whether its larger model does better than the simple one, which the brief asks for. It does not (gap 145). Adding the question adds one failed check, and the tests on GitHub stay red until you accept it by name.

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **Yes** | An agent opens one pull request for each. Nothing takes effect until you merge it. A yes also answers Q21 | your reading of two short changes | one more listed failure |
| **No** | Both stay as they are | none | agents keep obeying a wrong sentence, and a miss that is known is not shown by any check |

**Recommendation:** yes. A check that fails honestly is better than none.

### Q31. What does an alert say of places that it does not name, and of a dam that nobody can date?

*Blind:* no need.

An agent attacked serac's alerts on 2 January 2027 ([the audit](ALERT_AUDIT.md)). Two things it found change what people would read, so they are yours. serac sends only test messages today.

**(a) Places that are not named** (gap 344). An alert names every place that the forecast lists. It does not know which other places the valley has, and does not say so. The sentence proposed for every alert: *"Places that are not named here were not assessed or were not reached in the model. That does not mean that they are safe."* The loss table would get the same meaning.

**(b) A surge without a date** (gap 345). When a dam may have formed and nobody can say when it would break, the alert announces the surge for six hours after the forecast was **issued**. A forecast made today about an old event therefore still raises it.

| Answer | What follows | Cost | Risk |
|---|---|---|---|
| **(a) Yes** | Every alert and the loss table carry the sentence | an hour of an agent | alerts get longer |
| **(a) No** | Nothing changes | none | somebody at a place that is not named takes the silence for safety |
| **(b) Leave it** | Nothing changes | none | an alert about an event that is long over |
| **(b) Count from the event** | The surge is announced only for a time after the event, which you would have to choose | an hour of an agent | a real dam is passed over in silence when the forecast comes late |

**Recommendation:** yes to (a), and leave (b) as it is. A warning too many about a dam does less harm than one that is missing.

## Left out because they are settled

- **Q25, three pages on measured flows may say "fitted".** You answered on 1 January 2027: allow it, and merge pull request [104](https://github.com/dizzy1900/serac/pull/104). A check stops every page on the runout model that says "fitted", "tuned" or "calibration", so that nobody fits the model to Langtang unseen. These pages need the words: nobody had measured the friction of the debris flows in a test channel, so it was fitted to one flow and tried on five others. Nothing was fitted to Langtang. The check lets these words through in these three pages and nowhere else. Only you may add a page or a word.
- **Q20, a second copy of the large files.** You decided on 27 December to make none. The recordings and elevation files that git ignores are only in your checkout: `data/raw` (1.2 GB) and `data/interim` (503 MB), seen there on 30 December.
- You decided: AW3D30 elevation data, the CI exceptions, solver v0.6.0, the Numba dependency, and closing the plan for rented computing.
- In force, unless you object: a check case that no stored run explains counts as a miss. The unfinished plant Upper Trishuli-1 carries its finished budget, and Upper Trishuli 3A its weak low figure, each with a note.
- An agent's work, not yours: reading swisstopo's terms before the freeze, and saying whether one extra satellite pair is ordered (if Q17 is yes).

## Form to copy

**A "yes" given from the [short sheet](OWNER_SHEET.md) means the sheet's recommendation.** An agent records it in the words of this form: Q11a state the limit; Q11b yes, with a note; Q14a mend the mass first; Q14b no; Q14c not blind; Q16c drop; Q17 not yet; Q18 only if it decides within 180 s, after asking for live data.

One line for each question that can be answered now. Leave out what you do not want to decide.
**This form is an answer in words. It is not `owner_decisions.json`, starts nothing, and does not replace that file. Only you may write the file, and not yet.**
The repository is public, so think before posting names or prices there.

```text
Decided by, and date:
Seen or remembered about Langtang (model result, or real arrival):  nothing / this:

Q11a False pits:                       state the limit / allow one build
Q11b Langtang check with its hollows:  yes, with a note / no, not evaluated
Q12a Extra runs count in the budget:   yes / no
Q12b Budget in core-hours:              keep 120 / raise it to:
Q13  Chamoli's arrival time:           try for the paper / buy the images / leave it
Q14a M2, a force alone:                run the plan / mend the mass first / stop M2
Q14b M2, direction if the test passes: yes / no
Q14c Mount Steele:                     still blind / not blind
Q15  Old validation records:           delete / keep
Q16a Prices of different years:        leave apart / convert, with this index:
Q16b Split of 35/65:                   keep as a guess / cost nothing until sourced
Q16c Value from capacity:              keep / drop
Q17  Satellite data:                   not yet / Langtang / Langtang and Chamoli
Q18  Third detector:                   only if it decides within 180 s / plan one anyway / no
Q19  Slope inventory:                  accept, build later / build now / no
Q21  Correct CLAUDE.md, item 2:        yes / no
Q23  Wider rim for r.avaflow:          yes, after one full-size trial / no / another program
Q24  A forecast about its own error:   one sentence / sentence and a field / nothing
Q26  Research that nobody relies on:   yes / no, for this kind of body:
Q27  Warn where the floor rises:       yes / no
Q28  Judge heights beside the tunnel:  yes / no
Q29  Comparison off the front page:    yes / no
Q30  Agents bring the rules up to date: yes / no
Q31a Alerts say unnamed is not safe:   yes / no
Q31b Undated surge, six hours:         leave as it is / count from the event
```

**Not in the form, because they wait:** Q3 (waits for more evidence; the owner can take it up at any time, in words), Q10 (a specialist), Q4 (Q3, and its own timing test), Q5 (Q4).
