# Decisions for the owner, 30 December 2026

> **If you will draw the source outlines, stop here.** This page says how the model errs, and your lines
> must not be influenced by that. Read `docs/SOURCE_OUTLINES.md` and nothing else.

Most of what is left waits for you and not for code. This page has every open question, in the order that leads to a first
usable runout forecast. It takes about fifteen minutes. An AI agent wrote it, no person has reviewed it, and nothing in it is decided.

**Even if you answer everything, the first forecast will be labelled `unqualified`.** It will show the spread of the
model's own runs, with no allowance for the model being wrong ([ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md)).

## Summary

*Blind*: answer without looking at how far or how fast the model's flow went at Langtang, or when the real flow arrived. This page repeats none of it.

| | Question | Recommendation | When | Blind |
|---|---|---|---|---|
| **Q1** | Who reviews this work? | One runout specialist first | **now** | |
| **Q2** | Accept solver v0.7.0? | Yes, once its cost is timed again | **after a second timing** | yes |
| **Q3** | Which river bed may carry the runs? | None yet. A terrain specialist looks first | after Q1 | yes |
| **Q4** | Grid of 30 or 60 m, and how much computing? | Wait for a timing test | after Q2 and Q3 | yes |
| **Q5** | What evidence is enough for solver faults that have no measured effect? | Accept a stated bound, signed by a specialist | after Q1, Q2 and Q4 | yes |
| **Q6** | Which range of release volumes? | 10 to 200 million m³ | **now** | yes |
| **Q7** | May a forecast state the chance that the flow arrives at all? | Yes | **now** | |
| **Q8** | Do two old accuracy targets still guard promotion? | Yes, for now | **now** | |
| **Q9** | Who draws the source outlines? | Find a person now | **now** | |
| **Q10** | When does the solver meet a benchmark condition? | Ask the reviewer | after Q1 and Q2 | yes |
| **Q11** | Fill false pits in the benchmark's ground? | Yes | **now** | yes |
| **Q12** | Do extra runs count towards the benchmark's budget? | Yes, and set the budget anew | **after a second timing** | yes |
| **Q13** | Get the source that settles Chamoli's arrival time? | Yes, if it is cheap | **now** | |
| **Q14 to Q21** | Other parts of serac | in the last table | any time: **they block no runout forecast** | |

## What comes before what

1. **Now:** Q1, Q6, Q7, Q8, Q9, Q11, Q13. Finding people takes longest.
2. **When solver v0.7.0 has been timed again on a quiet machine:** Q2 and Q12. The first cost record came in on 30 December (pull request [40](https://github.com/dizzy1900/serac/pull/40)):
   145 core-hours against a budget of 120. The machine was busy, and the figure is probably too high. A fair repeat takes about three hours. **You can help here: leave the machine to it.**
   The record is about the *benchmark* and does not say what the ensemble costs. Q4 needs a separate timing test, which has not been run and needs a quiet machine too.
3. **Q3**, once a specialist has looked. It does not depend on Q2.
4. **Q4**, after Q2 and Q3: a change of solver or bed makes the timing test start again.
5. **Q5**, after Q2 and Q4: the solver decides which faults are on the list, and the grid decides which numbers count.
6. **Last, the answer file.** The launcher reads four answers (Q3, Q6, Q7, Q8), with your name and a date, from `owner_decisions.json`. Only you may write it.
   **Do not write it yet.** It names a bed by its hash, and the code still means today's bed (`d33c0ab7…`), which is refused anyway. A "yes" now
   would approve the wrong one. For now, answer in words. An agent then writes the amendments and changes the code, before any run.

The benchmark (Q9 to Q13) does not hold back the ensemble. It is the only test of whether a forecast beats simple laws at places it was not
fitted to, so without it a forecast exists but nobody knows if it is any good.

**To stay blind**, do not open these while you decide: the front page `README.md`, `RELEASE_STATUS.md`, `reports/MODEL_CARD_runout.md`, `reports/runout_v2/PREREGISTRATION.md`,
`reports/runout_range/`, `reports/e2e/` and `data/events/langtang-lhende-2026.json`. All hold such results, and `docs/HANDOVER.md` hints at them. The evidence linked below for blind questions gives no such figures.
If you remember some, say so in your answer: the amendments must state what had been seen.

**Words used.** *Ensemble*: 884 registered simulations of the Langtang corridor. A forecast is read from the 640 main ones, and the rest check them. None has been run. *Launch condition* (L1 to L11):
a rule that must hold before the first one runs; there is no override ([`launch.py`](../src/serac/models/runout/launch.py)). *Benchmark*: a test on six past
events, with rules fixed first. *G3, G8 and so on*: conditions the solver must meet before the benchmark may run.

## Up to the ensemble

### Q1. Who reviews this work?

AI agents wrote and reviewed everything. Q3, Q5 and Q10 need judgement that no agent here should supply.

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| One runout specialist now, a seismologist before M2 (the force inversion) is used | their time; no price known | Q3, Q5, Q10 | a delay |
| Go on without | none | nothing new | faults shared by all the agents stay hidden, and computing is spent on them |

**Recommendation:** the first. Ask for the benchmark rules and the solver first. Get their advice on the blind questions before they read any Langtang result. It cannot be the person of Q9, because the review shows how the model errs.
**Unknown:** who, and what it costs.

### Q2. Accept solver v0.7.0, or keep v0.6.0?

Evidence: pull request [40](https://github.com/dizzy1900/serac/pull/40) and [ADR-0030](https://github.com/dizzy1900/serac/blob/7685b0c86d344b4d6a13cc7bf826642c8df7b357/docs/adr/ADR-0030-corner-falls-and-staircase-banks.md), all on made-up ground.

| | v0.6.0 | v0.7.0 |
|---|---|---|
| Test cases missed | 41 | 36 |
| False energy at a 150 m cliff (limit 2 %) | up to 64 % at 60 m cells, 203 % at 15 m | 0.2 % in the same shapes; 3.2 % at 15 m in one shape added later |
| Slowest channel that crosses the grid between high banks (limit 0.90 of the right speed) | 0.63 | 0.93 |
| Early arrival over drops along the grid, 60 m cells | 9 to 43 % | the same |
| Pools in a diagonal channel two cells wide, 60 m cells | 14 % early on average, 25 % at worst | **18 %, and 36 % at worst** |
| Time for one step | 1 | 1.24 to 1.5, timed on a busy machine |
| Cost of the benchmark (budget 120 core-hours) | 65 | 145, probably too high: see Q12 |

- **Accept:** costs longer runs, one case that v0.6.0 met, and the worse pools. It unlocks a fixed solver for Q4, Q5 and the benchmark, though it opens neither by itself.
- **Keep v0.6.0:** no new measurements, but the false energy and the slow channels stay.

**Recommendation:** accept, after the second timing, if you can live with the worse pools. If the cost stays over the budget, the benchmark gets fewer runs or needs another budget (Q12). You could accept without waiting, if a
smaller benchmark is fine with you: the ensemble does not depend on this number. **Unknown:** the true cost, and which way its errors add up on a real valley.

### Q3. Which river bed may carry the ensemble?

Elevation data draw false walls across narrow gorges. Launch condition L11 allows at most 0.5 million m³ of false fill at the corridor's edge and 10 m of fill in the river, on both grids.
Launch condition L9 asks whether you allow the chosen bed although it fails rules of its own design. Evidence: [results](../reports/runout_bed/RESULTS.md) and [`l11.json`](../reports/runout_bed/l11.json).

| Bed | Edge fill, 60 / 30 m grid (million m³) | Deepest river fill, 60 / 30 m grid | |
|---|---|---|---|
| Today's | 85.6 / 76.3 | 67.3 / 78.5 m | refused |
| `glo-breach` | 0.002 / 0 | 62.0 / 44.1 m | refused |
| `lower-of-two` | 0.002 / 0 | 0 / 0 m | **the only one that passes** |

`lower-of-two` fails nine of its own rules at 60 m, and a tenth at 30 m. It cuts the river ground by up to 204 m (60 m grid) and 222 m (30 m grid). Counted from its own lowered floor it breaks the river
limit, with 15.3 and 28.0 m. It believes one elevation source, AW3D30, where two others agree against it; if their ground is kept, it fails at 30 m.

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Allow `lower-of-two` | an amendment and a code change | L11, and this part of L9 | arrivals too early wherever a removed barrier is real |
| B. Refuse it, and try `glo-breach` with longer cuts | a new design, written first, and a new build. A trial without its limits on cuts met L11 | the same, if it passes | it cuts more ground, and may break its own rules too |

**Recommendation:** neither A nor B until a terrain or runout specialist has looked at the deep cuts and the four places in `reports/runout_bed/l11_profiles.csv`. If they do not trust AW3D30 there, take B.
Please also confirm the two limits of L11. They were chosen without data, and must not be moved to fit a bed. **Unknown:** the true river level. No survey is held, and one would settle most of this.

### Q4. Grid of 30 or 60 m, and how much computing?

The registered plan runs its main members at 60 m and stops if a timing pilot projects more than 40 core-hours or 512 MB (launch condition L5). 30 m is more accurate: flow over drops arrives
6 to 19 % early in tests, against 9 to 43 % at 60 m.

| Main grid | Core-hours, v0.6.0 | With v0.7.0 | Storage limit |
|---|---|---|---|
| 60 m, as registered | about 50 | about 65 to 75 | kept, on the plan's own figures |
| 30 m | about 350 | about 460 to 530, or three weeks on one core | broken |
| Mixed: low or high friction at 30 m | not worked out | not worked out | broken |

**These are rough estimates made for this page**, scaled from one member with one friction, run for four of the six hours on a busy laptop
([record](../reports/runout/compiled_v0.6.0.json)). **They suggest that even the registered plan may break the 40-hour stop.** The limit is part of the plan, so a larger one needs an amendment.

- **60 m:** cheapest. Risk: larger errors. On the beds of Q3 that cut, a channel is also about 1.5 times larger than at 30 m.
- **30 m:** roughly half the error over drops. Risk: a long run, more disk, an open question in Q5, and the bed of Q3 is weakest there.
- **Mixed:** in between. Risk: low and high friction then carry different grid errors.
- **Any of them on a rented machine:** faster, and it costs money. No current price is held.

**Recommendation:** wait. After Q2 and Q3, let an agent run the timing test on a quiet machine ([workflow 2](NEXT_WORKFLOWS.md)). Then take 30 m if you can accept the measured time, otherwise 60 m with its
errors stated in every forecast. Avoid the mix. Approve no paid computing before that. **Unknown:** the real cost across the friction range.

### Q5. What evidence is enough for solver faults without a measured effect?

Launch condition L2 wants the effect on arrival time of every test case that the solver misses. For v0.7.0, **23 of 36 have a number at 60 m cells and 22 at 30 m** (v0.6.0: 28 and 27 of 41).
Of the 13 without one at 60 m, ten have an arrival error of 6 to 18 % that cannot be pinned on the fault, and in three nothing arrives, so no number can exist. More runs will not help.
Evidence: [arrival effects, v0.6.0](../reports/runout/ARRIVAL_EFFECTS.md) and [v0.7.0](https://github.com/dizzy1900/serac/blob/7685b0c86d344b4d6a13cc7bf826642c8df7b357/reports/runout/ARRIVAL_EFFECTS.md).

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Keep the rule | none | nothing: neither solver can ever launch | no forecast |
| B. Use the whole measured error for the ten, and a written argument for the three | an amendment and a code change | L2, once the other evidence is filled in | a rule is loosened after seeing which cases fail |
| C. Mend the solver until nothing is left over | unknown, perhaps never done | L2 | endless solver work |

**Only if Q4 says 30 m:** L2 also forbids creep of a cell or more. A layer that friction holds moves 0 cells. A test slab with a steep edge slumps 3 cells in half an hour and then rests. Which counts?

**Recommendation:** B, if the specialist signs the argument for each of the three. For the slab, let the held layer count, and state the slump. **Needs a specialist.** **Unknown:** whether these errors add up or cancel on a real valley.

### Q6. Which range of release volumes?

Thirteen public estimates of the Langtang volume run from 10 to 490 million m³. The design covers 10 to 160. A forecast outside the range is refused. Launch condition L6 fails today because
one press estimate, 100 to 200, lies partly outside. L9 wants the range from you.

| Range (million m³) | Estimates inside | Cost | Risk |
|---|---|---|---|
| 10 to 160 | 10 of 13 | the press figure must be named as left out | too narrow if the volume was larger |
| **10 to 200** | 11 of 13 | about 7 % fewer runs for each part of the range | small |
| 10 to 490 | 13 of 13 | about 29 % fewer runs for each part of the range; 29 % of the runs above 160 | most weight goes to figures quoted second hand |

Each option unlocks L6 after an amendment. The two estimates above 200 are 200 to 490, a mass inferred from seismic force and quoted second hand, and 233, adopted for a model run and not peer reviewed. The plan already
names both as left out, in [`launch.py`](../src/serac/models/runout/launch.py).

**Recommendation:** 10 to 200. It leaves out nothing new. This differs from `docs/HANDOVER.md`, which suggests 10 to 490. **Unknown:** the true volume. A landslide specialist could say whether the high figures mean detached volume at all.

### Q7. May a forecast state the chance that the flow arrives at all?

Today's published forecast format has only an arrival time. A time alone hides the runs that never arrive, and the alert code would treat every listed place as one that will be hit.

- **Yes:** one optional field and a new minor version of the format. It lets alerts and loss estimates use the forecast. Risk: consumers must learn to read it.
- **No:** nothing changes, and the chance stays in the notes. Alerting stays cut off from the new forecast.

**Recommendation:** yes. L9 needs an answer either way, and either lets the ensemble start. Evidence: [ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md). **Unknown:** nothing that matters here.

### Q8. Do two old accuracy targets still guard promotion?

*Promotion* is your formal release of a model. The targets are 70 % overlap of the flooded area, and an average arrival error of at most 90 s. Both were written for a model that knows the friction. The new forecast does not, so it will very probably miss both.

- **Yes:** no promotion until they are met or replaced. Safe, but the block may stay for long.
- **No:** promotion gets easier, with nothing measured in their place.

**Recommendation:** yes, until measured replacements exist. Both answers let the ensemble start. Evidence: [ADR-0019](adr/ADR-0019-runout-forecast-from-ensemble-order-statistics.md), "Consequences". **Unknown:** what a fair target would be.

## The benchmark: is a forecast any good?

`uv run serac benchmark status` lists what stops it. No model has been run on it.

### Q9. Who draws the source outlines?

Seven outlines at five sites are missing. Without them four of the six test sites cannot run and count as misses, and the check against Langtang is lost for good if the rules are frozen first.

- **A person who has seen no model result** and can read satellite images: costs their time. The images are free. Unlocks condition G12, which stops every event.
- **An agent:** ruled out. Agents that read this project have seen results.
- **Nobody:** no useful benchmark.

**Recommendation:** find someone now. Send [`docs/SOURCE_OUTLINES.md`](SOURCE_OUTLINES.md) **as a file, never as a link**, and tell them nothing else. **Unknown:** whether the source can be seen at Bondo and Aru, because of shadow, snow and cloud.

### Q10. When does the solver meet a benchmark condition?

The rules count a condition as failed if any test behind it is an *expected failure*, even when its registered number is good. Values are for [v0.7.0](https://github.com/dizzy1900/serac/blob/7685b0c86d344b4d6a13cc7bf826642c8df7b357/reports/runout_benchmark/solver_gates.json).

| Condition | Number, and limit | What it stops today |
|---|---|---|
| G3, a slab at rest stays put | centre moves 0.10 cells, limit 1. **Its front spreads up to 11 cells** | every event |
| G8, no false energy at a cliff | **3.2 % at 15 m cells, 4.6 % at finer ones**, limit 2 %, in one flow | every event |
| G5, speed across the grid | 0.93, limit 0.90 | the main scores of Chamoli and Kolka |
| G9, run-up on a slope | 0.95 to 1.00 at the six sites, limit 0.90 | the main score of Blatten |

- **The registered number decides** (for G3, the centre): opens G3, G5 and G9 with an amendment. Risk: a rule gets easier after its results were seen.
- **Keep the strict reading** (for G3, the front too): costs another solver version with no end date. Nothing opens until then.
- **G8 fails on either reading.** It needs a solver change, or an amendment that argues why that flow does not matter. The largest drop at such a corner on the test sites is 39 m, not 150 m.

**Recommendation:** ask the runout specialist, one condition at a time, with the number and the expected failures side by side. Do not relax G8 without them. **Unknown:** what any of this does to a real runout.

### Q11. Fill false pits in the benchmark's ground?

In V-shaped valleys that cross the grid, the cells form pits that are not there. Flow arrives up to 89 % late at 60 m cells, or never. The ensemble's beds are already drained; the benchmark's ground is not.
Evidence: pull request [43](https://github.com/dizzy1900/serac/pull/43) and [ADR-0032](https://github.com/dizzy1900/serac/blob/664beb4b276d64ae7454b48072d1307b9807c2cc/docs/adr/ADR-0032-false-pits-in-crossing-valleys.md) (proposed).

| Option | Cost | Unlocks | Risk |
|---|---|---|---|
| A. Fill them, with limits and one attempt only | one small step, seven tests, an amendment | a fairer benchmark: 89 % late becomes 38 % | hides small real hollows, and lays bare early arrival over drops: up to 20 % at 30 m, 53 % at 60 m |
| B. Only state the limit | none | nothing | fitted friction makes up for pits that do not exist |

**Recommendation:** A. Its limit at 60 m is 51 %, and the prototype missed it, so it may end up in use at 30 m and finer only. Two smaller answers go with it:

- *May small real hollows be filled too?* Yes, each one listed. The step cannot tell them apart.
- *Is a 60 m run of Langtang worth making?* Decide after the test at 60 m. The valley floor is under two cells wide on 86 % of the path.

Pull request 40 asks whether this fault should become a benchmark condition. If the step is built, its own tests do that job; no separate condition is needed. **Unknown:** the effect on real ground. Only straight made-up valleys were tried.

### Q12. Do extra runs count towards the benchmark's budget?

If the main table costs more than 120 core-hours, every event gets fewer runs. The rules do not say whether extra runs, drawn where evidence is thin, count too. Evidence: items D18 and D20 of the
[amendments](https://github.com/dizzy1900/serac/blob/7685b0c86d344b4d6a13cc7bf826642c8df7b357/reports/runout_benchmark/AMENDMENTS.md) in pull request 40.

| Core-hours, middle estimate (range) | v0.6.0 | v0.7.0, as measured | v0.7.0, if four cut-off runs had finished as with v0.6.0 |
|---|---|---|---|
| Main table | 65 (32 to 128) | **145** (21 to 431) | 95 |
| With the extra runs expected | 100 | 224 | 144 |
| With all those of the new analyses | 168 | 380 | not worked out |
| Smaller design, main table | 36 | 83 | not worked out |

The last column is a calculation made after the total was seen, so nothing may rest on it. As measured, the freeze of the rules refuses v0.7.0.

- **They count, and the budget stays:** v0.7.0 probably gets the smaller design (about half the runs of the main table), with weaker results.
- **They count, and the budget is raised:** more computer time on your own machine, and the full design.
- **They do not count:** only the main table has to fit, and the true cost is hidden.

**Recommendation:** time all 357 runs again, one at a time, on a quiet machine. Then count the extra runs, and set a budget that covers the line you want, before the rules are frozen. **Unknown:** on which side of 120 the main table lies.

### Q13. Get the source that settles Chamoli's arrival time?

Two sources for one place differ by about five minutes. While they do, no model can pass every rule, however good it is (item D10 of the [amendments](../reports/runout_benchmark/AMENDMENTS.md)).

- **Get the full text of Cook et al. 2021, or the original PlanetScope images:** neither is open, and no price is held. It may make the strongest result reachable.
- **Leave it:** free. The best possible outcome is then "inconclusive" on one rule.

**Recommendation:** try for the paper through a library or its authors. Do not buy images yet. It must be settled before the rules are frozen. **Unknown:** whether the paper settles it.

## Blocks no runout forecast

| | Question | Options, with cost and risk | Recommendation | Unknown |
|---|---|---|---|---|
| **Q14** | Run the next plan for M2, which infers force from seismic records? Pull request [42](https://github.com/dizzy1900/serac/pull/42), [ADR-0031](https://github.com/dizzy1900/serac/blob/cc42b93b896c25785d5e9debd5313a32d33b6f0a/docs/adr/ADR-0031-force-direction-from-the-slope.md) (proposed) | Costs about 280 MB and at most 10 core-hours. (a) It may be accepted without the Lamplugh event, or the stricter rule, which it cannot pass. (b) The Mount Steele event was in noise data used earlier: still blind, or not? (c) If directions fail again, stop giving them, or go on? | Run it. (a) The looser rule, said openly. (b) Not blind: leave it out. (c) Stop. **A seismologist should check all three** | why Taan Fiord came out 120° wrong |
| **Q15** | Delete the records of M2's ten validation events that an earlier design downloaded? | Delete: they are fetched again later. Keep: someone may look | Delete, and say so in the plan | whether the files still exist |
| **Q16** | How should asset costs be used? Pull request [41](https://github.com/dizzy1900/serac/pull/41) has published costs for 7 of 14 | (a) Prices from 2003 to 2026: bring to one year, or not? (b) The 35/65 split between headworks and powerhouse is a guess: keep? (c) Keep the rule that derives a value from capacity? (d) Upper Trishuli-1 was unfinished, but has the finished budget. (e) Keep the weak low figure for Upper Trishuli 3A? | Merge it. (a) Only with a sourced index. (b) Keep it marked as a guess, and ask a hydropower engineer. (c) Drop it. (d) and (e) Keep, with the notes | what share a flood can destroy. No loss can be costed until a forecast gives a depth |
| **Q17** | Order satellite data for the slope watch? | Langtang: 275 jobs, 11.7 GB. Chamoli: 267 jobs, 11 to 13 GB. Free, but over the 5 GB limit. It re-examines a known event and predicts nothing | Not yet. If you do, Langtang first, with the registered settings (coherence 0.30, 5 pixels, 15 dates) unchanged | whether the account's credits cover it |
| **Q18** | Plan a third landslide detector? | The second found at most 2 of 6 landslide groups within its false-alarm limits; 3 were needed. It takes 14 to 18 minutes to decide | Only with a design that decides within 180 s. Keep its unopened test set closed | whether such a design exists |
| **Q19** | Build part 1 of the slope inventory? [ADR-0023](adr/ADR-0023-slope-inventory.md) (proposed) | Under 400 MB and a few hours; no money. Its own test will probably end "not settled" | Accept the design, build later | whether relief says anything about Himalayan slopes |
| **Q20** | Where should large files be kept? | About 1.7 GB of recordings and elevation files exist only in your checkout. A bucket or a disk costs a little. The slope watch's files were lost this way | Copy them to a second place now | |
| **Q21** | Correct item 2 of "never claim" in `CLAUDE.md`? It says that the placeholder detector fires on background noise in both recordings | On Langtang it first fires 45 s after the origin. Correcting costs one sentence; leaving it keeps a known error | Correct it. It is still not a detector | |

## Left out because they are settled

- You decided: AW3D30 elevation data, the CI exceptions, solver v0.6.0, the Numba dependency, and closing the plan for rented computing.
- In force already, and you need not act: a check case that no stored run explains counts as a miss. Say so if you disagree.
- An agent's work, not yours: reading swisstopo's terms before the freeze, and saying whether one extra satellite pair is ordered (if Q17 is yes).

**To answer,** write one line for each, such as "Q6: 10 to 200, blind", with your name and the date. A reason helps where you differ from the recommendation.
