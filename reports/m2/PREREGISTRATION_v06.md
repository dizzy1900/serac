# M2 force-history inversion: pre-registration of config 0.6.0

**This file is committed before 0.6.0 exists in `src/serac/models/lfh/`, before any run of it, and before any record of section 4 is
downloaded.** It fixes the method, every constant, the held-out data and the rules. It is not edited afterwards. A rule that turns out badly
written stays, is reported broken, and that is said. A dated entry in section 12, committed before the run it affects, may only make serac refuse more.

Written 2026-12-30 on branch `claude/m2-v05-plan`. **Whatever the result, 0.6.0 is not sealed in this round**, and the default stays 0.1.0.

**In one paragraph.** 0.6.0 gives a force and a mass and **refuses to give a direction**, because no test found so far tells a reversed solution
from a right one safely. **I expect it not to be accepted**: the mass rule G14 will very probably break at Lamplugh. What M2 may still report then is fixed in section 7.
Whether to run it is the owner's choice (section 10).

## 0. Config 0.5.0 is withdrawn

`PREREGISTRATION_v05.md` was withdrawn on 2026-12-30, **before 0.5.0 was built, before any run of it and before any of its held-out records was fetched**. It stays
in the tree unedited and governs nothing. An independent review found it not ready (`v0.5.0/README.md`, section 8):

- its slope test R6 is wrong about a slide that drops first and then runs level, and would probably have refused Lamplugh wrongly;
- its synthetics held no such slide, so its rules could not have shown that;
- its rule G5 would have held only because of R6, and its bound counted cases that are not independent;
- its rule G12 was loosened for an event already known to fail;
- its earthquake dates hold ten landslides.

Its section 4 records are still unopened, and this plan takes them over.

## 1. What had been seen when this was written

- Everything in `v0.4.0/README.md` and `v0.5.0/README.md`.
- **The exploration in `v0.6.0/README.md`, which chose every new part of this plan**, with a quick solver on noise and events that 0.4.0 had used. All of it is exploratory.
- **The development events under the method below**, with the quick solver at the published place. They are not blind:

| | Peak force, N, multiband / LH | Line, degrees | Median mass over published centre | Estimator A over B |
|---|---|---|---|---|
| Bingham Canyon | 1.4e11 / 1.8e11 | 31 / 9 | 1.46 / 1.64 | 0.96 / 1.31 |
| Taan Fiord (published 96, 2e11 N) | 2.7e11 / 2.4e11 | 100 / 99 | 0.58 / 0.57 | 3.45 / 2.75 |
| Lamplugh (published north, 2.55e11 N at 20-70 s) | 4.9e11 / 5.7e11; at 20-70 s 3.0e11 / 3.6e11 | 171 / 174 | 1.66 / 1.74 | 8.22 / 10.13 |
| Chamoli | refuses | | | |

- Not seen: any record of section 4, any noise window under the new weights (only earthquakes), any case of 30 s or of 5e10 N near field, any synthetic or event with a searched
  location (the earthquakes had a coarse search), any near-field synthetic whose Earth model differs from the kernels', any bootstrap interval of this method.

## 2. Why no direction

Nine tests were compared on synthetics made to break them. The rule that would pick one was committed first (commit 9440720), and none met it.

- **What the physics gives**: a mass that starts high and ends lower has downward momentum all the way. Tests built on that are right about every true slide, and miss 11 to 23 of 36
  reversed solutions. They need the slow part of the motion, and the band ends at 150 s.
- **What the band gives**: the relation between the upward and the level force. That is the old R6. It catches 36 of 36, but it assumes one constant slope and refuses 102 of 263 right
  slides that drop first.
- So **no candidate is clearly better than the old test, and the old one is not good enough**. A reversal needs something the records do not hold: terrain, an image, or longer periods.

## 3. Method, config 0.6.0

Everything not listed is exactly 0.4.0: PREM, 20-150 s two-way, whole kernels, zero end points and zero net impulse, second differences, lambda by marginal likelihood, the noise gate,
R1, R2, R4 and R5, the grid, the bootstrap, the two mass estimators, IN.SHL left out. 0.1.0 to 0.4.0 keep their behaviour and hashes.

1. **Force window**, 2. **weights**, 3. **scale of R2 to R4** and 4. **R3 floor of 0.30**: as in section 3 of `PREREGISTRATION_v05.md`, items 1 to 4, word for word. 210 s from 30 s before the given origin; the inverse
   of each channel's noise covariance, sampled every 5 s, with 0.3 for the Earth model and 1 % white; fits measured with 0.4.0's weights.
5. **There is no R6.** The upward force decides nothing.
6. **R7, length**: solve once more with 0.4.0's window, same weights and place. Refuse the whole result if its peak force is more than 1.25 times the published one.
7. **No direction.** `force_azimuth_deg` is `null`. No runout bearing, no runout arrow and no terrain profile is made, so a terrain file is never used for a mass: estimator A takes a published fall and runout, or
   the assumed range. The published contract requires the north and east force arrays. They stay, and `notes` begins with this sentence, fixed here:
   "serac gives no direction for this slide. The slow part of these forces is not measured, so do not integrate them to get one: the result may point the opposite way."
   The answers of `force`, `velocity` and `either` go to the acceptance results only, never into a force history.
8. **The line**, not the sense: the principal axis of the horizontal force, as one number from 0 to 180, is written in the report with the words "or the opposite way".
9. **Wider intervals.** After 0.4.0's procedure, the published peak force runs at least from the median over 1.5 to 2.5 times the median, and the mass at least from a quarter of the median to four times it.
   Every report says that the force is a lower bound for a slide that drops quickly.
10. **The locks of 0.4.0 cover 0.6.0**: no code path reads Langtang 2026 or Blatten 2025 under it.

| Constant | Value | Reason | Chosen after seeing data? |
|---|---|---|---|
| Window, weights, R3 floor, R7 limit | as 0.5.0's plan | section 3 of that plan | yes, synthetics; Taan Fiord and earthquakes had been seen |
| Force interval | 1/1.5 to 2.5 times | the two sides of the synthetics: none of 3,264 above 1.5, 92 % or more of each family over 0.4 | yes, synthetics |
| Mass interval | a factor 4 | holds 92 % of the worst family; a factor 3 holds 82 % | yes, synthetics |

**Choices made knowing an event's answer.** Named here so that nobody takes them for evidence:

- The window, and R7 on the peak and not on the gain in fit: Taan Fiord's answer was known (`PREREGISTRATION_v05.md`, section 3).
- Dropping R6 lets Lamplugh compute. I knew that from the review. The reason given is the synthetics, and the rule for choosing was committed before they were run.
- `velocity` and `either` would pass Lamplugh as well. They were rejected on synthetics before their value there was computed.
- G13 compares Lamplugh's force at 20-70 s, the band of the published one. I had seen that this turns a ratio of 1.9 to 2.2 into 1.2 to 1.4, and so from broken to held. The reason for it is that a peak depends on the band. The full-band ratio is reported beside it.
- G14 was **not** changed, although I know that Lamplugh breaks it.

## 4. Held-out data

The records of `PREREGISTRATION_v05.md`, section 4, items 1 to 4, with the same stations and dates. None has been downloaded or used by any version of M2.

1. **Near field and Chamoli, 14 days earlier.** 2. **Near-field weeks, 14 days earlier.** 3. **The new network in Utah, 2009.** 4. **New earthquakes** on Lamplugh's stations, 2017-02-15 to 2017-06-16, and
   Bingham Canyon's, 2013-09-02 to 2014-03-15.
5. **Landslides are taken out by this rule**, for every record of items 1 to 4: a window is dropped if an event of `data/fixtures/esec/esec_events_2026-09-03.xml`, anywhere in the world, has its `Starttime`
   between 3 h before the window's record begins and the end of that record. 3 h is more than a surface wave at 2.5 km/s needs to the far side of the Earth. The catalogue is the committed file and no other. Type and size
   do not matter. The list of dropped windows, with the event that dropped each, is committed before any window is inverted, and dropped windows are never inverted.
   The ranges of item 4 hold ten such events, Mount La Perouse of 2014-02-16 among them; item 2 holds one, in Austria on 2015-10-02. Items 1 and 3 hold none. A landslide that is not in the catalogue stays in unseen.
6. **Mount Steele** (known gap 118): until the owner decides, it counts as **not blind and not usable**. No record of it is opened, it is no noise window here, and if the owner asks for the blind test before deciding,
   it is left out of the score and the score says "nine events". Nothing here depends on the answer.
7. **Synthetics**, `provenance: synthetic`, from unfiltered Green's functions, in ten windows per station set, evenly spread over item 1 (near field and Chamoli) and item 3. The place is searched, as for an event.
   - **Plain slides**, for G2 to G4: every combination of 0.4.0's three shapes and lengths of 30, 60, 90, 120, 150 and 210 s, at 5e10 and 2e11 N near field and 5e11, 1e12 and 3e12 N far, on one slope.
   - **Slides that may break it**: the families `drop`, `gentler`, `curved` and `rise` of `v0.6.0/README.md`, section 3, at 60, 90, 120 and 150 s and the two larger forces of each set.
   - The draws are those of `draw` in `scripts/diagnose_lfh_v06.py`: direction, shape for the families, a start 30 s either side of the given origin, slopes, the place where the slope changes and the turn in plan. Seeds
     `default_rng([20261233, set, window, family, length])`, sets in the order of G1, families in the order `straight`, `drop`, `gentler`, `curved`, `rise`, lengths from the shortest. One draw serves every force.
     A plain slide takes its shape from the grid and adds the shape's number to its seed.
   - Truth: PREM near field for the plain slides and ak135f at Chamoli. In Utah, and near field for the families, PREM with 0.4.0's delays of 0.5 s a degree, early at every other station by azimuth. Section 5 of `v0.6.0/README.md` says why: with
     the kernels' own Earth model, one of the two causes of reversals cannot appear.

## 5. Rules

Bounds are 0.4.0's unless the table says otherwise. A rule that finds nothing to measure is broken. "Fits" means 60 to 150 s: such a slide ends inside the window. "Family" is one of the five, `straight` being the plain slides.

| Rule | Requirement | Against 0.4.0 | I expect |
|---|---|---|---|
| G1 whole kernels | At all five sets the true force misses less than 1 % of noise-free data power, for every shape and length on plain slides, with the kernels' Earth model | same | holds |
| G2 near-field force | Plain slides at 2e11 N, each near-field set, every inverted case: median recovered over true peak 0.85-1.15 at each of 60, 90, 120 and 150 s, at most 1.15 at 30 s. At least 15 of 30 inverted each time | same | close: 60 s reads near 0.85 |
| G3 near-field reach | Plain slides at 2e11 N that fit: at least 60 of 120 compute on each near-field set. Of those that compute at either force, none is outside a factor 1.5 from 60 s up, and none is above 1.5 at 30 s | 10 raised to 60 | uncertain: "none" is strict |
| G4 far-range force | Plain slides at 3e12 N: at least 10 of 30 compute at each of 90, 120 and 150 s at both far sets. Of those that compute at any force, none is outside a factor 1.5 from 90 s up, and none is above 1.5 at 30 and 60 s | same | uncertain |
| G5 directions | **Measured, and bounded, although none is given.** See below | new form | **broken** |
| G6 force as a bound | In every family, slides that fit and compute: none above 1.5 times the truth, and at least 90 % at 0.4 or more. At least 100 cases in each family | new | holds; `rise` had 92 % |
| G7 R7 refuses little | Of slides that fit and pass R1 to R5, R7 refuses at most 5 % over all, and at most 15 % on any set and in any family | new | holds; Lamplugh's stations had 10 % |
| G8 slides that outlast the window | Of the 210 s cases that compute, none is outside a factor 1.5. Measured only if at least 100 pass R1 to R5 | new | uncertain |
| G9 mass on synthetics | (a) On each set, plain slides of 90-150 s that compute, at least 10: median impulse mass over that of the true force 0.67-1.5. (b) In every family, slides that fit and compute: the true force's value is within a factor 4 of the median in at least 90 % | (b) is new | (a) holds; (b) close: `drop` had 92 % |
| G10 noise | Of at least 200 usable windows that share no sample (8,100 s apart, items 2 and 3) none computes. Of the windows every 900 s through the same records at most 0.2 % compute. None of 40 windows on each record of item 1 computes | same, new records | not known: never tried with the new weights |
| G11 earthquakes | None of the new windows (at least 100 usable) computes, and the largest leave-one-out fit of any is at most 0.20. None of 0.4.0's 191 windows computes | the margin is new | uncertain: 0.17 before |
| G12 events | **Bingham Canyon, Taan Fiord and Lamplugh all compute on the multiband sets.** Chamoli refuses | **same** (F9 and F8) | holds |
| G13 published forces | On **both** station sets: Taan Fiord's median peak force within a factor 1.5 of 2e11 N, and Lamplugh's, band-passed 20-70 s (4 poles, both ways), within 1.5 of 2.55e11 N (doi:10.1029/2022JF006903) | the LH set and Lamplugh are new | holds; Lamplugh's LH set had 1.4 |
| G14 mass on events | Each of the three: median mass within a factor 2 of the centre of the published interval (7.0e10, 1.25e11 and 1.375e11 kg), and the medians of the two estimators within a factor 3 of each other | same | **broken at Lamplugh (8 to 10), and probably at Taan Fiord (3.45)** |
| G15 station sets | Each of the three: median peak force, LH only over multiband, 0.67-1.5 | same | holds |
| G16 reports | All seven event reports exist, none uses IN.SHL, none holds a bearing, an azimuth (the line of G17 is neither) or a terrain profile, each begins its notes with the sentence of section 3.7, and each that reached an inversion gives the fit over every channel before the gate and the answer of R7 | extended | holds |
| G17 the line | Slides that fit and compute: at least 95 % within 20 degrees of the true line, on every set and in every family. Taan Fiord within 20 degrees of 96, and Lamplugh of 4 (ESEC crown to tip), as lines, on both sets | replaces F10's bearing | holds; Utah had 96 % |

**G5, directions.** Reported for slides that fit, by family, at four stages: every inverted case; those that pass R1 to R5; those that pass R7 as well, **which is before any direction test**; and those that would also
pass each of `force`, `velocity` and `either`. At each stage two numbers count:

- **The share of noise windows with at least one reversed case** (135 degrees or more), with its one-sided 95 % upper bound over the 50 windows. The bound has to be under 10 %, which allows one window. Cases of one window are not independent, so
  the share of cases is given without a bound.
- **The share of right cases that the test refuses**, by family: at most 15 %. This is where a wrong refusal of a slide that drops first shows.

G5 holds if some stage from the third on meets both. Before any test the exploration had 10 of 50 windows. After `force` it had none, but 38 % of the right `drop` cases were refused. **A G5 that holds turns no direction on.** It would be a reason to write
a new plan. A G5 that breaks does not decide on acceptance, because 0.6.0 makes no claim it could contradict. The noise-window bound does not cover reversals that come from a wrong Earth model: for those the count is given per station set.

**What was loosened, and why.** G12 is back to 0.4.0's demand. 0.4.0's F5 (synthetic bearings) and the bearing half of F10 are gone as conditions of acceptance, because no bearing is given. That is a smaller claim and not a passed test. G17 asks for the line instead.
G6 and G9 (b) let a force be 2.5 times too low and a mass a factor 4 off for the new families, and the published intervals say so.

**Which rules can teach something.** G2 to G11 and the first half of G17 are measured on records nobody has seen. G12 to G16 are about events whose answers were known: they can break 0.6.0, and holding them is not evidence.

**Is it fair to ask for Lamplugh?** Yes. Its force history is published, and so is its direction: Luo et al. 2023 (doi:10.1029/2022JF006903) inverted 25 stations, found 2.55e11 N and "primarily slid toward north", and compared that with satellite images. The ESEC catalogue's
crown and tip give 4 degrees. This answer rests on those sources and not on M2's output.

## 6. Verdict

- **Accepted** only if every rule but G5 and G17 holds. One broken rule and 0.6.0 is not accepted, and no force or mass from it feeds M4 or M5.
- If G17 breaks, the line is left out of every report. If G5 breaks, nothing changes.
- Accepted means: ready to be proposed to the owner for a blind test of force and mass on the validation events. It does not open them, makes no seal and does not change the default.
- **I expect "not accepted", because of G14.** Nothing was changed to avoid that.

## 7. What M2 still reports if this fails

Fixed now, so that it is not negotiated afterwards. The first line that applies counts.

| What broke | What M2 may report |
|---|---|
| G1, G10, G11, or Chamoli computes | Nothing. M2 gives refusals only, and the default 0.1.0 stays as it is |
| Any of G2, G3, G4, G6, G8, G12, G13, G15 | Nothing from 0.6.0. The measured errors are written down |
| Only G7 or G16 | Nothing until a new version repairs it, on new held-out records |
| Only G9 or G14, the mass | **A force without a mass**: the peak force with the interval of section 3.9, as a lower bound, and that a slide of that force was seen. No mass, no direction. This is a proposal to the owner and not a release: the contract asks a computed force history for a mass, so until the owner approves a contract change it stays in the results page and nothing is published |
| Nothing | Force and mass as in section 3, no direction |

**In every line: no direction.** This band and these station sets are given up as a source of the sense of the runout. A later version may try again only with a new kind of data, such as terrain along the line, an image, or records good beyond 150 s, and only under a new plan.
The consumer that needs the way a slide went has to take it from the terrain or from a person.

## 8. Stopping rule

1. Each held-out case is run once. A crash may be fixed and the run repeated, and the README says so. A result may not be repeated because of what it was.
2. **If G1 fails, stop**: the code is not the method. Fixing it is allowed once, before any noise window is read.
3. If G6, G10 or G11 breaks, the remaining synthetic and noise runs are finished and reported, and **the events are not run**.
4. No constant is changed after the first held-out run. A new constant means a new version, a new plan and new held-out records. The ones of section 4 are then used up.

## 9. Order of work and cost

1. The exploration, this file and ADR-0033 (Proposed). **Then the owner decides** (section 10).
2. The implementation, unit tests, `acceptance_v06.py` with the limits above, and the scripts. Nothing is run on section 4's data.
3. The downloads, with ledger rows. The lists of earthquake windows and of dropped windows are committed before any is inverted.
4. G1, then the synthetics, noise and earthquakes.
5. The events, once per station set, 200 bootstrap draws, if section 8 allows.
6. `v0.6.0/acceptance_pre_seal.json`, and a results page with every rule.

| Cost | Estimate | From |
|---|---|---|
| Download | about 280 MB, and Green's functions if any is missing. Cap 500 MB; stop above it | the old plan's section 8 |
| Synthetics | 2,160 plain and 1,600 family cases, each solved twice for R7: about 4 core-hours | about 1.7 s a window with a searched place |
| Noise and earthquakes | about 2,900 windows, solved twice: up to 3 core-hours | the same |
| Events | seven runs, under 1 core-hour | 141 to 417 s each before |
| Disk | under 1 GB | |

No paid service, no credentials, no scaled run. Cap: 10 core-hours; past that, stop and say so.

## 10. For the owner, before step 2

1. **Is a force without a mass or a direction worth having?** That is the likeliest outcome. If not, do not run this: it would use up records that cannot be replaced for the same purpose. The mass should then be repaired first, for slides whose slope changes, and a new plan
   written. If yes, run it as it stands.
2. **The other way to go**: give a direction only when the old slope test passes, and leave it empty otherwise, with force and mass either way. On synthetics no reversed case got through, but it stays silent on 38 % of the right slides that drop first, Lamplugh among them, and it
   missed 9 of 55 reversals under 0.4.0's settings. It is not planned here. G5 measures it on new records.
3. Mount Steele: does it still count as blind (section 4.6)?

## 11. Known risks

1. Reversed solutions are not refused. In the exploration 21 of 1,442 were reversed, their force read 0.4 to 0.9 of the truth, and half of their masses were under 0.55 of it.
2. A reader may take the north and east forces for a direction all the same.
3. The slide has to start no more than 30 s before the given origin and be over 180 s after it. Longer ones should be refused by R7; 0.6.0 cannot measure them.
4. The families were invented by the author of the method. A real slide may break it another way.
5. The three near-field sets and their paths are those of every earlier version. Only the dates are new.
6. The noise covariance comes from the 2 h before the event. Noise that changes just before the slide is weighted wrongly. One such window made six of the review's 13 reversals.
7. The new weights let twice as many earthquakes past R5, so R3 and R4 carry the null.
8. "Mass over that of the true force" uses the same estimator twice. It shows what the inversion adds to the error, not that the estimator is right.

## 12. Amendments

**1. 2026-12-30**, the day of the plan, before any code, run or download it governs. Section 7 says "only" in two rows and so leaves out the case where G7 or G16 breaks together with G9 or G14. If G7 or G16 breaks, alone or with the mass rules, its
row applies: nothing is reported until a new version repairs it. This can only make M2 report less.

**2. 2026-12-30**, by an independent review, before any code, run or download it governs. G8 is "measured only if at least 100 pass R1 to R5", and the plan does not say what follows if fewer do. Then G8 counts as **broken**, like every rule that
finds too little to measure. This can only make M2 report less.
