# M2 force-history inversion: proposed pre-registration of config 0.7.0

**This is a proposal. It is not registered, nothing in it has been run, and config 0.7.0 does not exist.** The owner decides whether any of it runs. Written 2026-12-31 on branch `claude/m2-mass-plan` by an AI agent. A second AI agent tried to break the first draft, and this text holds the corrections (section 15). No person has reviewed it.

0.7.0 would give a force, and a mass from the largest momentum and the height fallen. It gives no direction.

## 0. Advice first: do not run this, and give M2 no mass

The plan below is complete, so that it can be run if the owner disagrees. My advice is not to run it, not even its first part:

1. **It will very probably fail its own test.** Sums on the numbers of the earlier study say so already: slow slumps read low, and slides that grow many times read high (section 8). Low is the unsafe side. Running part 1 would mostly confirm that.
2. **The mass comes too late.** It needs the height fallen. Somebody has to read that from an image, days after the event (section 4). Relief might give it within minutes, but I expect the test of that to fail.
3. **Nothing in serac can use it.** The runout model needs a volume. A factor 4 either way in mass, with a density range on top, keeps on average about 80 % of the volumes the planned runout library already covers, and more once the fall has an interval too (section 2).
4. **There is a more direct way to look at.** Collins et al. 2026 (doi:10.1785/0220260018) estimate the *volume* from two features of the seismic signal, without a fall and without an inversion. Their abstract says that 55 of 58 events came out within one order of magnitude, and that the method "could be integrated" into monitoring. I read the
   abstract only. It is no better than this mass, but it is a volume. Its 129 training events may include M2's ten validation events, so it could not be tested on those without checking.

**What follows from the advice.** M2 rests. It would then be a method for a force at most, and **that force stays untested**: no version has passed its rules, and the forces of the default must not be used (gap 82). Whoever wants the force tested needs no new plan: `PREREGISTRATION_v06.md` tests it, and its section 7 says what M2 may report when only the
mass fails. Nothing in serac uses a force today.

**If the owner wants the mass tried anyway: part 1 only.** It opens no held-out record and costs 7 to 13 core-hours and 500 MB at most. Part 2 opens the held-out records, and only if part 1 holds.

### Where the ten points of ADR-0034 are met

| | Point | Where | Met? |
|---|---|---|---|
| 1 | The energy share is an assumption with a range, from sources | 3.2 | yes: 0.06 to 1, middle 0.22. The upper end is physics and not an observation |
| 2 | The fall is an interval with a source, and widens the mass | 3.3, 3.4 | yes |
| 3 | Who gives the fall, and when. Relief is tested first | 4, 5 | partly: who and when are said, nobody is named, and the test is still to be run |
| 4 | Another second estimator, or the loss said openly | 3.5 | **both**: replaced by one without friction, and it is still a weak check. What is lost is said there |
| 5 | Slides with drag, spreading, stages, slump, climb, growth; every kind judged alone, with a wrong fall | 6, 8 | yes, but the slides are still blocks or sums of blocks |
| 6 | The whole method | 6, 7 | yes: searched place, full solver, unseen noise in part 2. The bootstrap on 80 of 3,200 cases only |
| 7 | Bound the bias as well as the spread | G18 | yes |
| 8 | Which mass | 3.1 | yes: the mass moving when the momentum is largest. The released one is judged too |
| 9 | The three known slides are no evidence; Taan Fiord against both masses | 1, G14 | yes: they can break the plan and cannot support it |
| 10 | What the mass is for | 2 | yes, and the answer is the main reason for the advice |

## 1. What had been seen when this was written

- Everything in `mass/README.md`, `PREREGISTRATION_v06.md`, `v0.6.0/README.md` and ADR-0034. That includes the published masses, falls and momenta of Bingham Canyon, Taan Fiord and Lamplugh.
- **The effect of the new constants on those three slides.** The study's formula gave 0.56 to 0.75 of their published masses. The constants of section 3 multiply it by 1.71, so 0.96 to 1.28, and 0.79 and 0.89 of Taan Fiord's larger mass. I worked that out from numbers on record. The ranges came from the sources first, but I knew before that a larger value would fit better,
  **and the middles were changed after I had worked out what the first draft's did there and to the rules of section 8** (section 15).
  So the first half of G14 is known to hold on the quick solver's forces. **It is no evidence for the constants.**
- **Two facts about validation events, by accident.** While looking for sources I saw, in a search summary, a published peak speed and energy loss of Oso and a peak speed of the second Bingham Canyon slide. In Ekström and Stark's paper I saw their mass, displacement and duration of Hunza-Attabad. Neither is a result of M2, no record was opened, and none of these
  numbers is used here as a value of one slide. A later plan that uses the ten has to repeat this sentence. Hunza-Attabad is also one of the 29 slides behind the 24 % of section 3.2, and others of the ten may be: the list is in a supplement I could not open.
- The falls of the slides of section 5, as a group: 380 to 2,550 m, median 930 m. One fall for all of them is within a factor 2 for 83 %. The ten validation events, Langtang, Blatten and the four development events were taken out by number or name first. A first count still held other slides on the slopes of validation events; only group figures were printed.
- **The second half of G14 can nearly be worked out from published numbers**, because the momentum cancels in the ratio of the two estimators. I did not do it. Whoever runs this must not take it for a blind test.
- Not seen: any inversion with these constants, the second estimator on any real slide, any record of section 7, any relief around any slide.

## 2. What the mass is for

- **The runout model takes a release volume.** A mass gives one only with a density. For rock debris the sources read here use 2,000 to 2,500 kg/m³ for a deposit (doi:10.1029/2018JB016433) and 2,400 (doi:10.1126/science.1232887); 2,600 follows from the masses and volumes in table 3 of doi:10.1093/gji/ggaa269. So **2,000 to 2,600, for rock only**. Ice is lighter, and M2 does
  not know the share of ice. A slide with an unknown share of ice gets no volume.
- **How much it narrows.** The library spans 10 to 160 million m³, a factor 16. The mass interval spans at least a factor 16 as well, and 21 with density. If the truth lies anywhere in the library with equal chance and M2 is exactly right in the middle, the interval keeps on average **80 %** of it
  (86 % and 89 % for a fall known within a factor 1.5 and 2). These are sums and not measurements. A slide in the middle of the library excludes nothing.
- **What is left**: telling a very large slide from a small one, days later, and comparing with masses that others publish. Force and momentum rank slides without any fall.
- **0.7.0 feeds neither M4 nor M5, whatever the result.** Accepting it does not change that. A step from mass to volume would need its own plan.

## 3. Method, config 0.7.0

The force is that of config 0.6.0: section 3, items 1 to 8 and 10, of `PREREGISTRATION_v06.md`, and the force part of item 9, word for word. Only the mass changes.

### 3.1 The mass

    M = p / sqrt(2 g x 0.22 x H / 2.7)

- **This one number is "the mass" in every rule below**, for every case, with or without a bootstrap. No median of draws is used anywhere.
- `p`: the largest size of the running sum of the published solution's force, as `mass/RULE.md` defines it.
- `H`: the height from crown to toe that somebody gives, the middle of its interval in logarithms. `c`, here 2.7: how much larger that is than the fall of the centre of mass.
- `k`, here 0.22: the share of the energy of the centre of mass's whole fall that is motion when the momentum is largest.
- **M is the mass that moves when the momentum is largest**, taken as constant: all material that has started and not yet stopped at that second. It is not the released mass. A slide that picks up material released less, and one that sets off in stages or loses material released more. Every report says so: "This is the mass in motion at its fastest. It is not the released mass or volume."
- For the moving mass `k` cannot exceed 1, unless the slide climbs at the end or gets a push that is not gravity. For the released mass there is no limit.

### 3.2 The energy share k: middle 0.22, range 0.06 to 1

Each DOI was resolved through Crossref on 2026-12-31, and each number read in the paper itself.

| Source | What it says | k |
|---|---|---|
| Ekström and Stark 2013, doi:10.1126/science.1232887 | 29 slides, force histories: "peak kinetic energy is on average about 24% of potential energy loss" | **0.24, a mean**. The spread is not in the main text |
| Yamada et al. 2018, doi:10.1007/s10346-018-1002-4 | Four slides in Japan, 2.7 to 7.4 million m³: v = 0.45 sqrt(2 g h) at the centre of mass, "about 20% of the total potential energy". One of the four is also in the set above | 0.20. From its tables 1 and 2, worked out here: 0.24, 0.10, 0.16, 0.15 |
| Toney et al. 2026, doi:10.1029/2025JF008577 | Peters Dome, a rock-ice avalanche in Alaska: peak speed of the centre of mass 64 (flow model) and 69 m/s (force), its fall 920 m | 0.23 and 0.26, worked out here |
| Zhao et al. 2020, doi:10.1093/gji/ggaa269, table 3 | Seven parts of the 2017 Maoxian (Xinmo) slide, each with a fall and a largest speed | 0.06, 0.08, 0.09, 0.15, 0.21, 0.28, 0.31, worked out here |

- **Range: 0.06 to 1.** The lower end is the smallest value found. The upper end is what gravity allows. No source read here has a single value above 0.31, but a slide that drops first and then runs level keeps more, and no source rules it out.
- **Middle: 0.22, the geometric mean with one weight for each slide.** Ekström and Stark's 29 count with their mean, Akatani once and with Yamada's value, Peters Dome and Maoxian with the geometric mean of their own values. The six slides with single values alone give 0.16, which would make every mass 1.17 times larger.
- **What these sources cannot carry**, and most of it points to a **lower** share and so to a **larger** mass than M:
  - Ekström and Stark had no runout for six of their 29 slides and set those masses by assuming one acceleration. They also say that their force histories show the phase of the large drop and can miss a long gentle runout after it. Over the whole fall the share is then smaller.
  - Zhao's part 1 went on sliding after the end they could see, the start speed of their part with 0.06 is assumed, and two parts fell only 21 and 29 m.
  - The speeds come from inversions like M2's or from flow models fitted to them, so they share its band and its blind spots. The 920 m at Peters Dome is from a flow model too.
  - 0.06 is the smallest of 13 values from six slides, and no percentile. The synthetic `slump` keeps 0.03 to 0.05.

### 3.3 From crown and toe to the centre of mass: c from 1 to 4.2

- ADR-0034 divides by 1.4, the middle of what the study had drawn. In the sources the ratio is **1.41** at Peters Dome (1,300 m against 920) and **2.4, 2.8, 3.9 and 4.2** for Yamada's four slides. Theirs is the relief of the hillslope, which may be more than crown to toe. These are five slides, and the four are small and short.
- **Middle 2.7, the geometric mean of the five; range 1 to 4.2.** 1 is the least it can be. If Yamada's reliefs are more than crown to toe, 2.7 is too much and the mass reads high, which is the safer side. If somebody gives the fall of the centre of mass itself, `c` is 1, and the source has to say so.
- Lengths in the same sources: 1.5 to 3.3 times the centre's. Range 1 to 3.3, middle 2.3.

### 3.4 The fall, and the interval of the mass

- The fall is an interval, lowest to highest, with a source, a date and the way it was read. `H` is the middle of its logarithms, and `f` the factor from there to either end.
- **No interval, no source, or `f` over 2: no mass.** `f` is set to at least 1.1. A single published value gets the interval of section 4, row B.
- **The interval of the mass is the wider of two**, on each side: (a) the 5 to 95 % range of 2,000 draws of the formula, and (b) M over and times `4 x sqrt(f)`.
- The draws of (a) are independent. The momentum is that of a bootstrap draw where there is one and `p` elsewhere, times an error drawn evenly in its logarithm from 1/1.43 to 1/0.64. The fall is drawn evenly in its logarithm over its interval. `k` and `c` lie below and above their middles half the time each, and evenly in the logarithm on either side.
  Seeds `[20261238, case number]`.
- With these ranges (a) reaches from 0.39 to 2.2 times M at `f` = 1.5, before the bootstrap. So (b) will nearly always decide, and the interval is wider than the known errors ask for. The factor 4 is that of 0.6.0. It stays, because blocks are kinder than slides.
- The momentum error is the middle 95 % of the study's synthetics (0.64 to 1.43 of the truth).

### 3.5 The second estimator, and the check that is lost

    M2nd = p x T / (2 x L / 2.3)

- `L` is the level length from crown to toe, given with the fall. `T` is the time in which the running sum of the size of the momentum goes from 5 to 95 %, divided by 0.684, which makes it the full length of a triangular push.
- It uses no friction and no energy. It assumes that the speed rises and falls evenly.
- **It is still a weak check.** In the review, with a told duration, it missed 78 % of the cases in which the first estimator was more than a factor 2 off on the study's kinds of slide, and 63 % on the review's. It also shares `p`: a wrong momentum moves both by the same factor.
- **What is lost**: before, G14's second half was read as a sign that the mass is right. It is not that any more. Two agreeing values show that fall, length, duration and momentum fit together, and no more. Every report says: "No independent check of this mass exists." Rule G19 measures how much the second estimator sees, and only
  if it holds may that sentence go.
- Without a length there is no second estimator and **no mass**.

### 3.6 Constants

| Constant | Value | From | Chosen after seeing data? |
|---|---|---|---|
| k | 0.22; 0.06 to 1 | section 3.2 | from papers, knowing what the three slides would like |
| c; the same for length | 2.7; 1 to 4.2. 2.3; 1 to 3.3 | section 3.3 | the same |
| Momentum error | 0.64 to 1.43 | the study's synthetics | yes, synthetics |
| Least interval | a factor 4 x sqrt(f) | 0.6.0, and the square root of the fall | yes, synthetics |
| Largest f | 2 | review of the study | yes, synthetics |

No contract changes: the method is `impulse_over_velocity`, and `a_eff` may be left out. The locks of 0.4.0 cover 0.7.0: no code path reads Langtang 2026 or Blatten 2025 under it.

## 4. Who gives the fall, and when

| | Who | When | Condition |
|---|---|---|---|
| A | A person named by the owner reads crown and toe from an image taken after the slide, and the heights from Copernicus GLO-30. Two readings that do not know of each other, and the interval runs from the lowest to the highest fall that both allow within 90 m of the points | days, and longer under cloud | the image and its date are the source |
| B | A published or official report that gives a height from crown to toe | days to years | the report is the source; a single value gets `f` = 1.25 |
| C | Relief around M2's place | minutes | **only if test E of section 5 holds** |

- **In the first hours there is no mass.** There is a force, if M2 computes at all. It still refuses the Himalayan events serac was built for (gap 24).
- A reading by an AI agent is a draft until a person confirms it.
- Whoever reads must not know M2's mass or the momentum.
- The 1.25 of row B is my assumption. The sources read here give no error for such a height.

## 5. Test E: can relief give the fall?

It runs first, needs no seismic record, and is judged before relief is used anywhere.

- **Slides**: `data/fixtures/esec/esec_events_2026-09-03.xml`, entries with crown, tip, `H` and `Volume`, `H` at least 200 m, volume at least 1 million m³, whose type contains "avalanche" or "slide" and none of "lahar", "snow", "outburst", "flow". Out: the ten validation events, Langtang, Blatten and the four development events.
  Out as well: every slide within 0.2 degrees of one of those, because slides repeat on the same slope. One slide for each cell of 0.1 degree, the largest. That leaves **18 slides**. The list is committed before any elevation is fetched.
- **Places**: the crown moved by 2, 5 and 10 km in eight directions, 24 a slide. M2's places were 2 to 10 km off.
- **The recipe, fixed here**: GLO-30 averaged to 90 m. From every cell within 15 km of the place that is steeper than 30 degrees, go to the lowest of the eight neighbours until the line back to the start is flatter than 0.38 or no neighbour is lower. Pits are not filled, and every start cell counts once. Keep falls of 200 m and more. The told interval runs from the 10th to the 90th percentile. 0.38 is height over length at Peters Dome,
  the one value read in a source here. 15 km (so that the slide's own slope lies inside), 30 degrees and the percentiles are my choices.
- **It holds if, over the places 10 km off**, all three are true, counted by slide (a slide counts as held if at least six of its eight places are):

| | Requirement | I expect |
|---|---|---|
| E1 | The interval holds the catalogue's `H` for at least 80 % of the slides | open |
| E2 | The interval is no wider than a factor 4 (`f` of 2) for at least 80 % | **fails**: relief around one place holds small and large slopes |
| E3 | The middle of the interval beats one fall for everybody, taken from the other slides: its median error, as a factor over the places, is at most 1.28, where the one fall has 1.37 (a fifth less in the logarithm) | **fails** |

- Fewer than 15 slides with elevations: E fails. E1 or E2 or E3 broken: E fails. The results at 2 and 5 km are reported and change nothing, because nobody knows M2's error for a new event.
- **If E fails, row C is struck out**, for good under this version number. The mass then exists only through A and B.
- **Weak points**: 18 slides are few, most are in cold mountains with good relief, and GLO-30 may show the ground after the slide.
- The one fall for everybody is not offered as a source: it holds the truth within a factor 2 for 83 % of these 18, but the catalogue mostly holds slides that somebody noticed.

## 6. Part 1: the mass on noise that was used before

Part 1 needs the finished 0.7.0 code, because it tests the whole method: `pipeline.screen`, a searched place, the full solver, R1 to R5 and R7. It uses the ten noise windows of each of the five station sets that the study used. **No held-out record.**

- **Slides**, `provenance: synthetic`, of known mass: the nine kinds of `mass/RULE.md` and the seven of `scripts/review_lfh_mass.py` (`drag`, `spread`, `stages`, `pickup_more`, `slump`, `run_up`, `long`), with their paths, friction and ranges as committed. The code needs three additions: the seeds below, the told values below, and the moving mass of 3.1 for the review's seven kinds, which it does not store. **That script is committed with the registration**, before any slide is drawn. Sixteen kinds, five sets, ten windows, two forces, two slides each: **3,200**.
- Seeds `default_rng([20261235, set, window, kind, force, number])`, sets and kinds in the order of the two scripts, the study's nine first. **None of these draws has been looked at.** The kinds themselves were, with other seeds.
- **What people tell.** Every slide is judged three times, and all three have to hold:

| | Told fall over the centre's | Told length over the centre's | Middle of the told interval |
|---|---|---|---|
| T1 | 1 to 2 (the study) | 1 to 2.5 | right |
| T2 | 1.4 to 4.2 (the sources of 3.3) | 1.5 to 3.3 | right |
| T3 | as T2 | as T2 | off by up to a factor 2 either way, for fall and length apart |

  All drawn evenly in their logarithms. The told interval has `f` = 1.5 each time, so in T3 it often does not hold the true height. Seeds `[20261237, set, window, kind, force, number]`, one generator a slide, drawn in this order: fall and length of T1, fall and length of T2, the two errors of T3.
- **Truth**: PREM with delays near field and in Utah and ak135f at Chamoli, as in the study.
- **Bootstrap**: 200 draws, on the first slide of each kind and set at the larger force that computes, 80 cases. All other cases use the interval without it, which is never wider. The report compares the two.
- **Both masses are judged**: moving when fastest (3.1), and released. In `stages` and `spread` the released one is the sum of all parts, moving or not.
- **Beside it, without a fall**: Ekström and Stark's m = 0.54 x peak force (kg, N), on M2's peak force.

## 7. Part 2: the held-out records

Only if part 1 holds and the owner says yes a second time. The held-out records are those of `PREREGISTRATION_v06.md`, section 4, items 1 to 6, with the same stations, dates and rule for dropping landslides. **None has been opened.** On top:

1. The synthetics of item 7 there, for the rules about force. They prescribe forces and say nothing about a mass.
2. The 3,200 slides of section 6 again, in the ten windows per set of item 7, with seeds 20261236 for the slides and 20261239 for what is told. 80 bootstrap cases, chosen the same way.
3. The seven event reports. **The three known slides get their told falls and lengths from `data/references/lfh_published.json`**, with `f` = 1.25. Chamoli has to refuse. The locks hold for Langtang and Blatten: their reports are refusals without opening a record.

Item 6 stays: Mount Steele is not used until the owner decides.

## 8. Rules

**G1 to G8, G10 to G13, G15 and G17 are those of `PREREGISTRATION_v06.md`**, with its amendments, bounds and expectations. G16 as there, and each report also holds the sentences of 3.1 and 3.5. No registered bound is moved. A rule that finds too little to measure is broken: here fewer than 60 computed cases of a kind, or fewer than 10 of a kind on one set where a rule asks for each set.

All sixteen kinds count, `long` (150 to 240 s) too. "The mass" is the one number of 3.1.

| Rule | Part | Requirement | Against 0.6.0 | I expect |
|---|---|---|---|---|
| G9 (a) | 1, 2 | On **each** set, `straight`: the median of the mass over the known mass 0.67 to 1.5, under T1, T2 and T3. In part 2 also 0.6.0's own form, on plain slides of 90 to 150 s, with the mass from the found force over the mass from the true force | same bounds, asked of the known mass too | holds in all: about 1.06 (T1) and 0.81 (T2, T3). A single set may break it: in the study the sets differed |
| G9 (b) | 1, 2 | In **every kind alone**, under T1, T2 and T3: the known mass within a factor 4 in at least 90 %. For the moving and for the released mass. In part 2 also 0.6.0's own form, on its five families | same bound, more kinds, known mass | **breaks at `pickup_more`** for the released mass: about 88 % under T1. Holds elsewhere |
| G14 | 2 | Each of the three known slides: mass within a factor 2 of the published centre (7.0e10, 1.25e11, 1.375e11 kg), **and Taan Fiord also of 1.8e11**; the two estimators within a factor 3 of each other | same bounds; 1.8e11 is new | first half known to hold (section 1); second half not worked out |
| G18, bias | 1, 2 | For the moving and the released mass, under T1, T2 and T3: (a) in every kind the known mass lies **above** the interval in at most 5 % of the cases; (b) in every kind, **over all sets and on each set**, the median of the mass over the known mass is at least 0.5; (c) in every kind the mass is under 0.4 of the known one in at most 10 % | new | (a) holds, and says little: the interval reaches a factor 4.9. **(b) and (c) break at `slump` under T2 and T3**: median about 0.46, with 23 to 30 % under 0.4. Under T1 about 0.60 |
| G19, second estimator | 1, 2 | Under T1 to T3 together: (a) of the cases in which the mass is more than a factor 2 off, the second estimator is more than a factor 3 from it in at least half; (b) of the cases in which it is within a factor 2, the second is within a factor 3 of it in at least 80 %. At least 60 cases for (a) | new. Does not decide on acceptance, only on the sentence of 3.5 | **(a) breaks**: 22 % on the study's kinds and 37 % on the review's, with a told duration |
| G20, worth of the fall | 1, 2 | Under T3, the number of times off that holds 90 % of the cases, in the worst kind of each formula: at least 20 % smaller than for the mass without a fall | new | open. In the study 2.6 against 5.6, but for other constants and told values |

- **Where the numbers I expect come from**: the 5, 50 and 95 % values of `mass/review.json`, times 1.71 for the new constants under T1 and 1.31 under T2 and T3, taken as bell curves in the logarithm. That is arithmetic and not a run, on the released mass only.
- **The bounds of G18**: 0.5 is the registered factor 2 of G14, asked of the low side. 0.4 and 10 % keep a kind from hiding many low values behind a fair median. I chose them knowing that `slump` will probably break them, and no bound was moved to let it pass or to make it fail.
- **G14 cannot support anything.** Its first half was known before. Holding it is not evidence.
- **What the constants did**: they move every mass up by 1.71 against ADR-0034. So `drop`, `gentle_start` and `run_up` will read about 2.4, 2.0 and 1.9 times too high under T1. That is the safer side for a warning, and still an error.

## 9. Verdict, and what M2 may say

- **Part 1 holds** if G9, G18 and G20 hold there. Otherwise part 2 is not run, the held-out records stay closed, and **M2 gets no mass**: no further formula is tried without a new kind of data, and a use for a mass is no such reason. Its force stays untested unless the owner has the 0.6.0 plan run for it.
- **Accepted** only if in part 2 every rule holds but G5, G17 and G19. Accepted means: ready to be proposed to the owner for a blind test on the validation events. It opens none of them, makes no seal and does not change the default, 0.1.0.
- If something breaks in part 2, section 7 of `PREREGISTRATION_v06.md` applies, with its amendments. G18 and G20 count with G9 and G14: **a force without a mass**, as a proposal to the owner, because publishing it needs a contract change. In every line: no direction.
- If G19 breaks, the sentence of 3.5 stays in every report.

## 10. Order of work and stopping rules

1. The owner decides (section 12). If yes, this file is registered by a commit that says so, together with the script of section 6 and before any other code. **From then on it is not edited.** An amendment is dated, comes before the run it affects, and may only make serac refuse more.
2. Test E. Its result is committed before the code of the mass is written.
3. The implementation of 0.7.0, unit tests, `acceptance_v07.py` with the limits above. G1 on the kernels. If G1 fails, one repair is allowed, and then stop.
4. **Part 1**, once. The result is committed, whatever it is. If G9, G18 or G20 breaks: stop for good.
5. The owner decides again. Then the downloads, with ledger rows. The lists of earthquake windows and dropped windows are committed before any is inverted.
6. The force synthetics, noise and earthquakes, then the 3,200 slides. If G6, G10 or G11 breaks, they are finished and the events are not run.
7. The events, once per station set. Then a results page with every rule.

- Each case is run once. A crash may be mended and the run repeated, and the results page says so. A result is never repeated because of what it was.
- **No constant, recipe, kind or bound changes after step 2 has begun.** A change means a new version, a new plan and, after step 6, new held-out records.
- Part 1 is on old noise and on kinds whose behaviour was known. **Holding it is a condition and no evidence.**

## 11. Cost

| | Download | Core-hours | From |
|---|---|---|---|
| Test E | elevations round 18 slides: cap 500 MB | under 1 | about 20 MB a slide uncompressed |
| Part 1, slides | none | 3 | 3,200 cases, solved twice for R7, about 1.7 s each |
| Part 1, bootstrap | none | 3 to 9 | 80 cases at 141 to 417 s |
| **Part 1 with E** | **500 MB at most** | **7 to 13; cap 15** | |
| Part 2, as 0.6.0 | about 280 MB; cap 500 | 8; cap 10 | its section 9 |
| Part 2, slides and bootstrap | none | 6 to 12; cap 12 | as part 1 |
| **Both parts** | **1 GB at most** | **21 to 33; cap 37** | |

Disk under 2 GB. No paid service and no credentials. Past a cap, stop and say so. The inputs of earlier versions have to be on the machine; `docs/NEXT_WORKFLOWS.md`, section 6, says how to fetch them. The times were measured on another occasion and hold for a quiet machine. Not while a timing run of the runout solver is going (rule D21).

## 12. For the owner

1. **May M2 rest without a mass?** That is the advice. It costs nothing and keeps the held-out records.
2. **Is a force without a mass or a direction of any use to you?** If yes, the 0.6.0 plan is the way to test it, and it uses up the held-out records. If not, nothing has to be run.
3. If you want a mass all the same: **who would give the fall**, and what would the mass be used for? Without a name in row A of section 4 the plan has no input for a new event. Then part 1 only, and decide again.
4. A seismologist should look at sections 3.2 and 3.3 first. The spread of Ekström and Stark's 29 values is in the supplement of their paper, which I could not open. Someone who does not score M2 could read it with the validation events taken out, before registration. **It may only widen the range of `k`. The middle stays 0.22**, so no mass moves.

## 13. The likeliest results

| Result | How likely, by my judgement | What follows |
|---|---|---|
| Relief cannot give the fall | very likely | days until a mass, never minutes |
| Part 1 breaks at `slump`, on G18 (b) and (c) | very likely | no mass, and the held-out records stay closed |
| Part 1 breaks at `pickup_more`, on G9 (b) | about even | the same |
| Part 1 breaks on one station set | possible | the same |
| Part 1 holds, part 2 breaks on a force rule | possible | held-out records are used up and nothing is reported |
| Everything holds | unlikely | a mass within a factor 4 or 5 either way, days late, that feeds nothing |

## 14. Known risks

1. **Every slide is a block or a sum of blocks**, drawn by AI agents who knew the formula. Slides from a flow model would be a better test. serac's own solver is not accepted for that.
2. The study's kinds and the review's were the grounds for the constants of 3.4. New seeds do not make them new.
3. The energy share comes from about 34 slides. Only six of them give single values, and one of those is also among the 29.
4. The factor 4 interval is wide enough to hide a bias. That is why G18 (b) and (c) look at the mass itself.
5. The peak force of a slide that drops quickly is lost below 20 s, and momentum of a slide longer than 150 s is lost above. The momentum error of 3.4 was measured on slides of 60 to 150 s.
6. Risks 1, 2, 3, 5, 6 and 7 of `PREREGISTRATION_v06.md`, section 11, hold here too.

## 15. What a second AI agent found, and what changed

It was asked to break the first draft (commit d957829) and had no part in writing it. It opened the papers and found the quoted words and numbers right. What changed because of it:

1. The first draft called a failure of part 1 "likely" and still offered part 1 as a cheap way out. The advice now covers part 1 too.
2. "The median mass" was not defined, and two rules hung on it. There is now one number, in 3.1.
3. The middles of `k` and `c` were the middles of their ranges, 0.245 and 2.05, which leans to the low side of what the sources show. They now follow from one stated rule, 0.22 and 2.7. **This raises every mass by 1.21, and I knew what that does**: `straight` moves away from the edge of G9 (a), `pickup_more` goes over that of G9 (b), and `slump` still breaks G18.
4. Widening the range of `k` later would have raised every mass. It no longer moves the middle.
5. The check that the truth is not above the interval can hardly fail. G18 (c) and the demand on each set are new.
6. "M2 stops at a force" promised something that no plan had tested. The advice now says so.
7. "Unless a use for the mass appears" was a way round the stopping rule, and is gone.
8. The moving mass, the told values and their seeds were not fixed. They are, and the script has to be committed with the registration.
9. G19 could have been passed by an estimator that always disagrees. Part (b) is new.
10. `long` was not judged, 0.6.0's own form of G9 (b) had been dropped without a word, test E searched a circle that cut off the slide itself and held neighbours of validation events, and the limits of Ekström and Stark's 24 % were not said. All mended.
