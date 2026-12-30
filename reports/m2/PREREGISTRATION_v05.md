# M2 force-history inversion: pre-registration of config 0.5.0

**This file is committed before 0.5.0 exists in `src/serac/models/lfh/`, before any run of it, and
before any record of section 4 is downloaded.** It fixes the method, every constant, the held-out data and the
rules. It is not edited afterwards. A rule that turns out badly written stays, is reported broken, and
that is said. A dated entry in section 10, committed before the run it affects, may only make serac refuse
more.

Written 2026-12-30 on branch `claude/m2-v05-plan`. **Whatever the result, 0.5.0 is not sealed in this round**, and
the default stays 0.1.0.

## 1. What had been seen when this was written

- Everything in `v0.4.0/README.md` and its `windows.jsonl`.
- **The exploration in `v0.5.0/README.md`, which chose every new part of this plan.** It ran a quick solver (`scripts/diagnose_lfh_v05.py`), not 0.5.0, on noise,
  earthquakes and events that 0.4.0 had used.
- **The four development events under the method below**, with the quick solver at the published place. They are not blind:

| Event | Bearing, multiband / LH only | Peak force, N | Slope correlation |
|---|---|---|---|
| Bingham Canyon | 211 / 189 | 1.4e11 / 1.8e11 | 0.81 / 0.75 |
| Taan Fiord (published 96, 2e11 N) | 100 / 99 | 2.7e11 / 2.4e11 | 0.59 / 0.60 |
| Lamplugh | 351 / 354 | 4.9e11 / 5.7e11 | **-0.11 / -0.32** |
| Chamoli | refuses | refuses | refuses |

  So Taan Fiord is expected to keep its rule, which shows nothing new, and **Lamplugh is expected to refuse**.
- Not seen: any record of section 4, any mass under this method, any synthetic of 5e10 N near field or of 30 s, any synthetic or
  event with a searched location (the earthquakes had a coarse search).

## 2. Why these changes

| Fault of 0.4.0 | Finding (`v0.5.0/README.md`) | Change |
|---|---|---|
| 57 of 744 bearings reversed | a slow cycle as long as the 300 s force window, outside the band, costs almost no fit | shorter window |
| nothing notices | only the slope of the force tells the two directions apart; the difference in fit does not | R6 |
| a slide longer than the window is read backwards or at half its force | the 300 s window gives a larger peak | R7 |
| earthquakes reach 0.192 of a floor of 0.20 | only 20 of 2,749 synthetic forces predict under 0.30 | R3 floor |
| one weight per channel | noise-following weights remove the last reversals | weights |

## 3. Method, config 0.5.0

Everything not listed is exactly 0.4.0: PREM, 20-150 s two-way, whole kernels, zero end points and zero
net impulse, second differences, lambda by marginal likelihood, the noise gate, R1, R2, R4 and R5, the
grid, the bootstrap, the bearing definition, the mass estimators, IN.SHL left out. 0.1.0 to 0.4.0 keep
their behaviour and hashes.

1. **Force window**: 210 s, from 30 s before the given origin to 180 s after.
2. **Weights**: each channel is weighted by the inverse of a Toeplitz covariance, built from three parts. The mean autocovariance of its
   noise blocks. Plus `0.3^2 x max(rms^2 - n^2, 0)` times the autocorrelation of the two-way band-pass, with `rms` and `n` as in
   0.4.0. Plus 1 % of the zero-lag value on the diagonal. The samples used are every 5 s, for the grid search and the published solution alike.
3. **The scale of R2 to R4 stays**: fit and leave-one-out fit are measured with 0.4.0's one weight per channel, whatever
   weights made the solution, so a floor means what it meant.
4. **R3 floor**: 0.30 instead of 0.20.
5. **R6, slope**: refuse unless the upward force correlates positively with the horizontal force against the runout,
   `-sum(F_up F_along) / (|F_up| |F_along|) > 0`, over the published solution.
6. **R7, length**: solve once more with 0.4.0's window (300 s from -60 s), same weights and place. Refuse if
   its peak force is more than 1.25 times the published one. Record its bearing and its gain in fit, which decide nothing.
7. R6 and R7 refuse the **whole** result. A reversed solution has the wrong mass too (0.53 of the truth in the median under 0.4.0), and
   a computed force history has to carry a mass. All tests are evaluated and reported even when one fails.
8. **The locks of 0.4.0 cover 0.5.0**: no code path reads Langtang 2026 or Blatten 2025 under it.

| Constant | Value | Reason | Chosen after seeing data? |
|---|---|---|---|
| Force window | 210 s from -30 s | fewest reversals of the five tried; ends where 0.4.0's 240 s one would | yes, synthetics; Taan Fiord was known to agree |
| Weights: sampling, white part | 5 s, 1 % | the band ends at 20 s; keeps the matrix invertible outside the band | the first tried |
| Weights: Earth-model part | 0.3 | 0.4.0's | no |
| R3 floor | 0.30 | a round number, half as much again as the old floor and over the 0.192 seen; loses 20 of 2,749 synthetics | yes |
| R6 limit | 0 | the sign itself; no size was tuned. -0.4 and 0.2 do nearly as well on synthetics | yes |
| R7 limit | 1.25 | catches 53 of 53, falsely refuses 1.6 % | yes, synthetics |

**Two choices were made knowing what they do to an event.** A length test on the gain in fit does better on
synthetics (0.6 % false at 0.012), but refuses Taan Fiord; the peak test was taken. An R6 limit of -0.4 would let
Lamplugh through; 0 was kept, because I have no reason other than Lamplugh to move it.

**Not adopted**: choosing the window by evidence, which picks 300 s for Taan Fiord's LH set; pointing the runout at the lower end of the force
axis; the opposed share of posterior draws, the margin of momentum, the turn when a station is left out and the fit lost by
pointing back, each of which misses reversals or refuses 10 % and more of the good cases.

## 4. Held-out data

None of it was used by any version of M2, and none had been downloaded when this was written. Station metadata, ComCat counts and the ESEC
catalogue were looked at to choose it. None of the ten validation events lies in items 1 to 3, and only one slide of the ESEC catalogue does: a rock slide in Austria on
2015-10-02, in item 2. It is some 70 degrees away and stays in.

1. **Near-field and Chamoli records, 14 days earlier.** For each multiband set of the four development events, 10 h ending 14 days before the
   event's origin, and 20 min on: the spans of `fetch_lfh_records.py raw`, shifted by 14 days. Noise only. All 40 stations
   have an open epoch then, by their metadata.
2. **Near-field weeks, 14 days earlier.** The `week` spans of the LH sets of Bingham Canyon, Taan Fiord and Lamplugh, shifted by 14 days
   (2013-03-20, 2015-09-26 and 2016-06-07 on, seven days each).
3. **A new network**: the `week` span of LH data for a made-up origin at 2009-03-07 12:00 UTC (from 2009-02-28 03:59) around 38.0 N, 110.5 W in Utah: TA.A19A, TA.K24A, TA.N26A, US.KSU1, TA.X26A,
   TA.626A, TA.221A, TA.214A, CI.DEV, CI.LRL, BK.HOPS, US.HLID, at 6.3 to 11.4 degrees. The place was picked because its Green's functions
   are cached. No landslide is claimed there. If a station returns nothing it is left out and not replaced.
4. **New earthquakes**: `QUAKE_RULE` of `scripts/fetch_lfh_records.py`, unchanged, for Lamplugh's stations from 2017-02-15 to
   2017-06-16 and Bingham Canyon's from 2013-09-02 to 2014-03-15. ComCat counts 67 and 106 before the data checks.
5. **Synthetics**, `provenance: synthetic`: ten windows per station set, evenly spread over item 1 (near field and Chamoli) and item 3.
   Made from unfiltered Green's functions as in 0.4.0. In each window every combination of the three shapes and six lengths (30, 60, 90,
   120, 150, 210 s) at 5e10 and 2e11 N near field and 5e11, 1e12 and 3e12 N far. Drawn once per window, shape and length with
   `default_rng([20260501, set, window, shape, length])`, sets in the order of G1: the direction, uniform; the start, uniform from 20 s before to 30 s after the given
   origin; the slope, one of 0.25, 0.5, 0.7 falling to 0, and 0.7 falling to -0.2. The vertical force has the sign of a mass that goes down.
   The truth uses PREM near field, ak135f at Chamoli, and in Utah PREM with 0.4.0's delays of 0.5 s a degree. The location is searched, as for an event.

## 5. Rules

Bounds are 0.4.0's unless the table says otherwise. A rule that finds nothing to measure is broken. "Cases of 60 to 150 s" fit the window
by construction (they end at 180 s at the latest), 210 s ones never do.

| Rule | Requirement | Against 0.4.0 |
|---|---|---|
| G1 whole kernels | At Bingham Canyon, Taan Fiord, Lamplugh, Chamoli and Utah the true force misses less than 1 % of noise-free data power, for every shape and length | same |
| G2 near-field force | At 2e11 N on each near-field set, over every inverted case: median recovered over true peak 0.85-1.15 at each of 60, 90, 120 and 150 s, at most 1.15 at 30 s. At least 15 of 30 inverted each time | same |
| G3 near-field reach | At 2e11 N and 60-150 s at least 60 of 120 compute on each near-field set. Of those that compute at either force, none is outside a factor 1.5 from 60 s up, and none is above 1.5 at 30 s | 10 raised to 60 |
| G4 far-range force | At 3e12 N at least 10 of 30 compute at each of 90, 120 and 150 s at both far sets. Of those that compute at any force, none is outside a factor 1.5 from 90 s up, and none is above 1.5 at 30 and 60 s | same |
| G5 bearing | At each of the five sets, over computed cases of 60-150 s, at least 60: median error at most 10 degrees, at least 98 % within 45, and at most 1 % reversed (135 degrees or more). Over all five sets, the one-sided 95 % upper bound on the reversed share is under 2 % | 20 and 90 % tightened; reversals new |
| G6 the slope test works | The same synthetics with 0.4.0's window and weights, judged by R1 to R5 at 0.4.0's floors, give at least 20 reversed cases of 60-150 s. R6 refuses at least 95 % of them | new |
| G7 the new tests refuse little | Of cases of 60-150 s that pass R1 to R5, R6 and R7 together refuse at most 5 % over all sets, and at most 15 % on any one | new |
| G8 slides that outlast the window | Of the 210 s cases that compute, none is reversed and none is outside a factor 1.5. The rule is measured only if at least 100 of them pass R1 to R5 | new |
| G9 mass on synthetics | On each set, over computed cases of 90-150 s, at least 10: median impulse mass over the mass from the true force 0.67-1.5 | same |
| G10 noise | Of at least 200 usable windows that share no sample (8,100 s apart, items 2 and 3) none computes. Of the windows every 900 s through the same records at most 0.2 % compute. None of 40 windows on each record of item 1 computes | same, new records |
| G11 earthquakes | None of the new windows (at least 100 usable) computes, and **the largest leave-one-out fit of any is at most 0.20**, 0.10 under the floor. None of 0.4.0's 191 windows computes either | the margin is new |
| G12 events | Bingham Canyon and Taan Fiord compute on the multiband sets. Chamoli refuses | **looser**: 0.4.0 asked for Lamplugh too |
| G13 Taan Fiord | Median peak force within a factor 1.5 of 2e11 N and median runout bearing within 20 degrees of 96, on **both** station sets | the LH set is new |
| G14 mass on events | Each event of the three that computes: median mass within a factor 2 of the centre of the published interval (7.0e10, 1.25e11 and 1.375e11 kg), and the medians of the two estimators within a factor 3 of each other | only for those that compute |
| G15 station sets | For Bingham Canyon and Taan Fiord, and for Lamplugh if both of its sets compute: median peak force, LH only over multiband, 0.67-1.5, and median bearings within 45 degrees | bearing new; Lamplugh conditional |
| G16 stations and fit | All seven event reports exist, none uses IN.SHL, and every one that reached an inversion gives the fit over every channel before the gate, the answers of R6 and R7, and the bearing under the 300 s window | extended |

**Which rules can teach something.** G5 to G8, G10 and G11 are tested on records nobody has seen. G1 is nearly certain to hold. G12 to G16 are about events whose
answers were known when the method was chosen: they can break 0.5.0, and holding them is not evidence.

**Why the bounds are where they are.**

- G5: the exploration had 0 reversed of 1,583 and a median error of 0.9 degrees with the source at the true place, three directions and no
  R6. The held-out runs search the place and draw directions and starts at random, so 10 degrees and 1 % leave room. Expected: about 1,000 computed cases, where an upper bound of 2 % allows 12 reversed ones.
- G7: 50 of the exploration's 3,148 were refused wrongly, all at Lamplugh's stations, where they were 9 % of its cases. Hence the two limits.
- G11: the old records gave at most 0.17 with the window and weights of section 3. The margin comes from the floor, hardly from them. A new earthquake above 0.20 would mean the margin was luck.
- G3 keeps "none outside a factor 1.5" although one case broke it in 0.4.0. The exploration had one in 1,547 near-field cases, at a fit the new floor refuses.
- G12 is looser because Lamplugh is already known to fail R6. A rule that asks it to compute would be broken before the first run, and one that asks it to
  refuse would reward the test for an answer nobody has checked. **The owner may prefer the stricter wording, which means that 0.5.0 cannot be accepted.**

## 6. Verdict

- **Accepted** only if G1 to G16 all hold. One broken rule and 0.5.0 is not accepted, and no force, mass or bearing from it feeds M4 or
  M5. There is no partial acceptance.
- Accepted means: ready to be proposed to the owner for a blind test on the ten validation events. It does not open them, makes no
  seal and does not change the default.
- Lamplugh is reported either way. If it refuses, the README says that 0.5.0 gives nothing for one of three published slides.

## 7. Stopping rule

1. Each held-out case is run once. A crash may be fixed and the run repeated, and the README says so. A result may not be repeated because of what it was.
2. **If G1 fails, stop**: the code is not the method. Fixing it is allowed once, before any noise window is read.
3. If G5, G6, G8, G10 or G11 breaks, the remaining synthetic and noise runs are finished and reported, and **the events are not run**.
4. No constant is changed after the first held-out run. A new constant means a new version, a new plan and new held-out records. The ones of section 4 are then used up.
5. **If G5 or G6 breaks, M2 stops giving directions**: no further version tries to rescue the bearing from this band and these station sets, unless it brings a new kind of
   data. That is a recommendation to the owner, who decides.

## 8. Order of work and cost

1. This file, the exploration and ADR-0031 (Proposed).
2. The implementation, unit tests, `acceptance_v05.py` with the limits above, and the scripts. Nothing is run on section 4's data.
3. The downloads, with ledger rows. The list of earthquake windows is committed before any is inverted.
4. G1, then the synthetics, noise and earthquakes.
5. The events, once per station set, 200 bootstrap draws, if section 7 allows.
6. `v0.5.0/acceptance_pre_seal.json`, and a results page with every rule.

| Cost | Estimate | From |
|---|---|---|
| Download | about 280 MB: 145 for item 1, 85 for item 2, 40 for item 3, 10 for item 4, and Green's functions if any is missing. Cap 500 MB; stop above it | measured sizes of the same requests for 0.4.0 |
| Synthetics | 2,160 cases, each solved with 0.5.0 and with 0.4.0's settings: 1 to 2 core-hours | about 1.7 s a window with a searched place |
| Noise and earthquakes | about 2,900 windows: 1.5 core-hours | the same |
| Events | seven runs, under 1 core-hour | 141 to 417 s each before |
| Disk | under 1 GB | |

No paid service, no credentials, no scaled run. Cap: 10 core-hours; past that, stop and say so.

## 9. Known risks

1. **R6 needs a vertical force it can trust.** A slide on a gentle slope has little, and a landslide that drops first and then runs far does
   not act along one line. Lamplugh may be such a case. The synthetics have no slope under 0.25 except at the end of a path.
2. **R6 assumes slides go down.** It is a prior, not a measurement: an error that turns the vertical over passes as evidence.
3. The slide has to start no more than 30 s before the given origin and be over 180 s after it. 0.5.0 refuses longer slides or should; it cannot measure them.
4. The cause of the slow signal at Taan Fiord is not known. If it is real motion, a shorter window hides it.
5. The three near-field sets and their paths are those of every earlier version. Only the dates are new.
6. The synthetics share the method's own idea of a slide: one point, one Earth model or nearly.
7. The noise autocovariance comes from the 2 h before the event. Noise that changes just before the slide is weighted wrongly.
8. The new weights let twice as many earthquakes past R5, so R3 and R4 carry the null.
9. Pushes under about 60 s still read low (0.85 of the peak at 60 s), and nothing says so (known gap 102).

## 10. Amendments

None.
