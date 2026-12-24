# M1 v2 — pre-registration of a continuous long-period detector

| | |
|---|---|
| Registration id | `serac-m1-v2-prereg-1` |
| Registered | 2026-12-24, branch `feat/m1-continuous-detector`, on top of `f84ba19` |
| Machine-readable half | `reports/m1/preregistration_v2.json`, derived by `scripts/m1v2_preregister_split.py` (`--check` proves the committed file is the registered derivation) |
| State of the work | **Nothing is implemented, trained, tuned or scored.** This file is committed before any of that. |

This document fixes, in advance, what M1 v2 is, which data it may learn from, which data it
is judged on, and the numbers it has to reach. Every rule below can fail. If a rule fails, the
failure is the result and is reported as such.

**M1 v2 will not be described as validated whatever the outcome.** Passing every rule here
means a retrospective replay of archive data met targets written down beforehand. It is not a
live test, and no latency measured here is a proven latency.

Where this file and the JSON disagree, that is a defect to be reported, and the stricter
reading applies until it is fixed in a new, dated registration.

## 1. Why v0 is being replaced

M1 v0 (`lgbm-3class` 0.1.0, `baselines/discriminator/`) classifies an origin-aligned 600 s
window. A review on 2026-12-24 confirmed eight defects (M1-1 to M1-8). The ones that decide
the design:

- **No false-alarm rate exists, and the published detection is not distinguishable from
  background.** Fed continuous data, `sliding_180s` raises `mass_movement` alarms before the
  Chamoli failure (the reviewer's run: four in the preceding hour) and before ordinary
  M4.0-5.0 earthquakes. The "210 s" detection in the model card cannot be told apart from that
  alarm rate.
- **The decision depends on where the origin sits in the window.** Every training window has
  its origin at 60 s. Spectral-centroid drift carries about 43% of gain (vertical 29.5%,
  horizontal 13.3%) and changes sign when the window slides.
- **Langtang 2026 had six receivers with data, not two.** With six, v0 says `tectonic` at 0.85.
  The model card's "thin coverage, not model skill" is wrong.
- **Earthquakes repeat across folds.** 1,332 tectonic windows are 430 earthquakes; 29 sit in
  both train and validation under `loro_hma`.
- Receivers are counted by channel group, not by site; gaps are zero-filled before the mean is
  removed; an unchecked response puts one receiver at 4,000 m/s; one lost 5 s chunk discards
  the buffer; features are computed 79 times per window.

v0's artefacts, reports and model card stay in the tree as superseded evidence. Nothing here
deletes or rewrites them.

## 2. Goal and scope

An L2 detector for **large rock-ice avalanches recorded at regional distance (5-15 degrees)**,
running on a continuous stream, with a **detection probability stated at a measured
false-alarm rate**.

Out of scope, and never to be claimed: predicting a failure; detecting small rockfalls or
debris flows; locating (the back-projection node is internal and is not published as a
location); volume or mass; the 180 s detachment-to-alert budget, which travel time alone
rules out at these distances (section 7.6).

## 3. Design options and the evidence for the choice

### 3.1 Published practice

DOIs below were resolved on Crossref on 2026-12-24. The one-line descriptions are the
registrant's reading and were not re-read in this session; **no number in this registration
depends on them.**

- Detection by stacking or back-projecting long-period surface waves over trial sources, then
  comparing detections with earthquake catalogues: Ekström (2006), Ekström et al. (2003),
  and, applied to large landslides, Ekström and Stark (2013).
- Regional-network detection of landslides in a long-period band of tens of seconds: Lin et al.
  (2010), Chao et al. (2017), Okuwaki et al. (2021), Fan et al. (2019, 2020).
- Regional real-time characterisation in the Alps with a magnitude-ratio discriminant: Manconi
  et al. (2016). Chamoli seen on a regional network: Cook et al. (2021).
- Classifiers run on continuous records with false detections counted: Dammeier et al. (2016),
  Hibert et al. (2019).
- The catalogue used here: Bahavar et al. (2019). Source dynamics of repeated ice-rock
  avalanches at one site: Toney et al. (2021).
- Intervals: Clopper and Pearson (1934) for proportions, Garwood (1936) for Poisson rates.

### 3.2 Feasibility checks run for this registration

All on data already on disk on 2026-12-24. Scripts and outputs are in the session scratch
directory `m1v2_design/` and are not part of the repository; the numbers are reproduced here
so the registration stands alone. Bands were written into the scripts before they were run.

**F1. Most v0 positives carry no catalogued signal at the distances v0 looked.** From the ESEC
fixture and the committed window index, metadata only: of 291 ESEC positives in the v0 store,
**207 (71%) have no catalogued long-period observation beyond 100 km**, the inner radius of
v0's receivers, and **135 (46%) have neither a long-period nor a high-frequency observation
catalogued beyond 100 km**. Only 50 have long-period energy catalogued to 500 km or more. A
large share of the `mass_movement` class is therefore, on the catalogue's own evidence,
background recorded at the time of a small event. That is a sufficient explanation for a model
that calls background `mass_movement` at about 0.5.

**F2. A teleseism was arriving when Chamoli failed.** On the Chamoli stream cut 5 s before the
failure, the M6.0 Mindanao earthquake of 04:22:56 UTC (1,702 s before the failure) raises the
20-50 s vertical band to **84-750 times its quiet level at all five sites (median 158)**,
peaking 304 to 170 s before the failure. Its body waves appear in the 0.5-2 Hz band about
1,230 to 1,100 s before the failure at 53-170 times quiet level at four of five sites. In the
half hour before that, quiet-against-quiet, the same statistic is 0.8-3.4 (median 2.4). Two
consequences: any long-period detector is close to blind inside a teleseismic surface-wave
train, and teleseisms, not noise, will set its false-alarm rate unless they are handled.

**F3. Moderate regional earthquakes do excite 20-50 s, and a 1 sample-per-second design
cannot veto them.** Ten M4.0-5.0 earthquakes from v0's held-out fold, at 2-4 sites each: the
median-site 20-50 s amplitude ratio (peak after origin over median before) is 3 or more for
**8 of 10** (range 3.0-275). Against a 2.5-8 s band, the only "short" band a 1 Hz channel
offers, the median log10 ratio is positive for 7 of those 8 (-0.15 to +0.72), overlapping the
landslides of F4. Against **0.5-2 Hz it is negative for 8 of 8 (-1.98 to -0.53)**; against
1-5 Hz it is negative for 8 of 8 but the margin shrinks to -0.04. The short-period comparison
therefore needs broadband (BH/HH) data, and 0.5-2 Hz is the band that survives regional paths.

**F4. Large landslides are long-period-rich at 1-8 degrees.** Three development events from
the committed M2 fixtures (LHZ only, 180 s of pre-origin record, so the noise estimate is
crude): median-site 20-50 s amplitude ratio **149 (Lamplugh 2016), 39 (Taan Fiord 2015), 40
(Bingham Canyon 2013)**, falling to 37 at 4.9 degrees and 12 at 7.7 degrees; median log10 ratio
to the 2.5-8 s band +1.02 to +1.29. No broadband record of a development landslide is on disk,
so **the short-period side of a real landslide has not been checked.** That is the largest
untested assumption in this design.

Already published in the tree and not re-scored: M2's reports give median long-period SNR 0.70
for Chamoli (refused) and, for Langtang, 71 and 57 on the vertical at two of three sites.

Disclosure of what F2 and F3 used: the ten earthquakes are v0 test-fold negatives and are now
development material (section 5.4). F2 read the Chamoli file and discarded everything from
5 s before the failure onwards before any computation; no post-origin sample of Chamoli or
Langtang entered any computation in this design.

### 3.3 The options

**(a) v0's features made origin-independent, random window offsets, availability-aware
receivers.** Rejected as the v2 design. Random offsets remove the alignment shortcut but not
F1: the positive class would still be mostly windows with no catalogued signal. Restricting
positives to those with catalogued long-period energy leaves about 50 events for 79 features.
The motivating event is confidently `tectonic` with full coverage, which is a feature problem,
not a coverage problem. And the store cannot be rebuilt here: it is not on disk, it cost
2.62 GB origin-aligned, and offset windows cost more, against 3.5 GB for this whole workflow.
v0 as shipped remains the comparator (section 8).

**(b) A physics-based long-period detector.** Stack 20-50 s vertical energy over a lattice of
trial sources at surface-wave moveout; alarm when the stack exceeds a threshold set on
background. Supported by 3.1 and F4. Alone it fails: F3 says it will trigger on M4+ regional
earthquakes several times a day, and F2 says on every large teleseism.

**(c) A combination. Chosen, in its smallest form.** (b), plus two physical vetoes and one
catalogue mask, and **no learned classifier**:

1. a long-period over short-period ratio test at the same trial source (regional earthquakes);
2. a guard against short-period bursts that precede the candidate (body waves of an
   earthquake whose surface waves are about to arrive);
3. a causal mask from a global earthquake catalogue for M6.0 and above.

Three thresholds are tuned; everything else is fixed here. With a few dozen positives this is
what the sample can support: the thresholds are set mainly on background and earthquakes, of
which there is no shortage, so nearly every eligible positive is left for the test.

What would reopen (a): v2 failing because large landslides turn out short-period-rich at
regional distance (the untested half of F4). A learned combination of the same two band
statistics would then be the next registration, not a silent change to this one.

## 4. The detector, frozen

All constants are in `preregistration_v2.json` under `frozen.detector`. In words:

**Inputs.** One vertical channel per site, where a site is `network.station`; a second sensor
at the same site is never a second receiver. No instrument response is used: every statistic
is an amplitude ratio inside one band on one channel, so a wrong gain cannot enter. Filters
are causal, so nothing at time *t* depends on samples after *t*. The mean is removed over real
samples; gaps up to 30 s are interpolated; longer gaps invalidate the affected values and
nothing else. A lost chunk never resets a buffer.

**Per-site statistics.** `z_LP`: log10 of the 60 s RMS of the 20-50 s band over its own
background, the median of that RMS from 3,600 s to 600 s earlier (at least 1,800 s valid, or
the site is not live). `SP`: the 10 s RMS of the 0.5-2 Hz band at 10 samples per second or
more.

**Stage A, long-period stack.** A 13 x 13 lattice at 0.5 degrees around a centre (section
5.3). For each node and trial origin time (10 s steps over the last 900 s), each live site
contributes the maximum `z_LP` inside its arrival window, from distance/4.2 km/s minus 30 s to
distance/2.6 km/s plus 150 s, truncated at the present. The stack `S` is the k-th largest
contribution with k = ceil(n/2) of n live sites, n at least 4. Stage A triggers when
`S >= log10(tau_S)`.

**Stage B, long-period over short-period.** For the triggering node and time, each of the k
contributing sites gives `a - b`: its long-period contribution minus log10 of its peak `SP`
between the fastest body-wave arrival (distance/8.5 km/s minus 30 s) and the end of its
long-period window, over the median `SP` from 600 s to 60 s before the trial origin. `Q` is the
median. The candidate survives when `Q >= tau_Q`.

**Stage C1, prior short-period burst.** For each live site, log10 of the peak `SP` between
2,700 s and 60 s before the trial origin over the 25th percentile of `SP` in the same span.
The candidate is vetoed when the median over sites reaches `log10(tau_T)`.

**Stage C2, catalogue mask.** A catalogued earthquake of M6.0 or more removes a site from the
live set from its origin plus distance/4.5 km/s to its origin plus distance/2.5 km/s plus a
tail (1,800 s below M7, 3,600 s for M7 to 8, 10,800 s above), **but only from 1,200 s after
its origin**, the assumed delay before a catalogue entry exists. That delay is an assumption,
not a measurement, and the retrospective catalogue is not the real-time one. Results are
therefore also reported with C2 switched off (section 7.7).

**Alarm.** A candidate that passes A, B, C1 and C2 raises an alarm at the stream time at which
it first passes. No new alarm for 1,800 s. Alarms are counted as these episodes.

**Tuned on development data only**, on this grid and no other: `tau_S` in {3, 4, 5, 6, 8, 10},
`tau_Q` in {-0.25, 0, 0.25, 0.5, 0.75}, `tau_T` in {3, 5, 8}.

## 5. Data

Open FDSN data only. Planned download 2.5 GB; hard cap 3.0 GB for everything in this
registration; no download when free disk is below 9 GB. Waveforms go under `data/raw/`
(gitignored), each fetch with a `data/manifest.jsonl` entry. If the projection exceeds the
cap, cuts are made in this order and reported: v0-comparison background to 6 h per region;
development background to three blocks per region; earthquake development strata to 5. **Test
positives, test background and test earthquake strata are never cut.**

### 5.1 Positives

Defined from catalogue metadata that predates any v2 computation:

- **P1, primary:** ESEC "Rock/ice/debris avalanches and slides" with a catalogued long-period
  observation distance of 500 km or more. 47 events.
- **P2, secondary:** the same sub-type with ESEC `Volume` of 1e7 or more (ESEC states no unit
  and none is assumed). Reported, never gated.

P1 is selected on the outcome: these are events someone already saw at long period 500 km
away. **A detection probability on P1 is the probability of detecting events of that kind,
not of detecting rock-ice avalanches of a given size.** P2 is there to show how much that
selection flatters.

### 5.2 Groups and split

Events within 25 km of one another are one group whatever their dates. P1 and P2 together form
34 groups. A group goes wholly to one side:

- **Development** if any member has already been examined at long period by serac (Lamplugh
  2016, Taan Fiord 2015, Bingham Canyon 2013), otherwise if
  `sha256("serac-m1v2-split-v1:" + group_id)` is 0 modulo 4.
- **Test** otherwise, and always for High Mountain Asia.

Result: **P1 has 6 development groups and 23 test groups** (5 of them High Mountain Asia:
Yigong 2000, Hunza-Attabad 2010, Siachen 2010, Xinmo 2017, Baige 2018). The 25 km rule chains
Lituya 2012, La Perouse 2014, Orville-Wilbur 2015 and Lamplugh 2016 and 2022 into one
development group; the rule was fixed before the grouping was seen and is not adjusted. The
full table is in the JSON.

Each test group contributes **one** event to the detection probability: its latest scorable P1
event. Other members are scored and listed, not counted.

In neither side: **Chamoli 2021 and Langtang 2026** (section 9). Scored once and described,
never gated: eight event-library records outside P1 (listed in the JSON). Excluded: Langtang
2015, which is co-seismic with the M7.8 Gorkha mainshock.

### 5.3 Streams and sites

- **Positive stream:** origin minus 7,200 s to origin plus 1,200 s. The first hour warms the
  background; the hour before origin is scored for alarms.
- **Lattice centre:** the catalogued location displaced by up to 1.5 degrees in each direction
  by a hash of the stream id, so the source is never at the centre or on a node by
  construction. Background streams use fixed anchors: 28.5 N 85.0 E (High Mountain Asia) and
  60.5 N 142.5 W (Alaska and Yukon).
- **Site set R, primary:** sites 5-15 degrees from the lattice centre; the nearest available
  site in each of six azimuth bins, then nearest first, to 8; at least 4 or the stream is
  **unscorable**. This is the geometry High Mountain Asia actually has. **Site set N,
  secondary:** 1-15 degrees, up to 10.
- **Availability-aware choice:** a site is eligible only if it returns at least 95% of the
  stream; the ranked list is walked until the quota is met, and candidates offered and
  candidates with data are both recorded. Selection uses coordinates and availability, never
  amplitude.
- **Background sites** must also have an LHZ channel, because continuous broadband data for
  240 days does not fit the budget. If fewer than 4 qualify within 15 degrees of an anchor,
  the outer radius grows in 1 degree steps to at most 20 and the extension is reported.
- **Staged short-period fetch on background:** the long-period stage runs on continuous LHZ;
  broadband data are fetched around Stage A triggers that C2 has not already masked. The
  decision is a logical AND, so the order cannot change it; this is checked on development
  streams (rule G5e).

### 5.4 Background and earthquake streams

- **Background, never used for tuning:** six 10-day blocks per region starting on the 20th of
  January, March, May, July, September and November **2023**: 120 days over two regions.
- **Background for development:** the same in **2022**, starting in February, April, June,
  August, October and December.
- Earthquakes inside a background block stay in it. That is the point: the rate is per day of
  real time, teleseisms, aftershocks and dead time included. A catalogued positive inside a
  block is excised from one hour before to two hours after and listed. An uncatalogued real
  mass movement counts as a false alarm.
- **Earthquake streams**, ordered by a hash of the ComCat id and taken until the quota is
  filled, half per region anchor: **E1** M5.0 or more, 70 km or shallower, 1-15 degrees;
  **E2** M6.0 or more, beyond 15 degrees; **E3** M4.0 to below 5.0, 70 km or shallower, 1-15
  degrees. Development: 10 per stratum from 2021-2022. Test: 30 per stratum from 2023-2025.
  Each stream runs from origin minus 7,200 s to origin plus 3,600 s (E2: plus 7,200 s).
- The ten earthquakes of F3 are development material and may not appear in a test stream.

### 5.5 No shared source between development and test

Checked mechanically before the seal, and again on the scored set (rule G6):

- no development stream of any kind lies within 6 hours of any test stream of any kind,
  anywhere, because a teleseism is recorded in every region at once;
- no catalogue id (ESEC, ComCat or event library) appears on both sides;
- earthquakes within 100 km and 30 days of one another are one connected group and sit on one
  side; none within 30 days of 2023-01-01 is used;
- a conflict is resolved by dropping the **development** stream.

## 6. Procedure

1. Implement, with unit tests on synthetic signals labelled synthetic.
2. Fetch development data only. Fix defects. Choose `tau_S`, `tau_Q`, `tau_T` by this rule:
   among grid points with development background episodes at or below one per 30 days and an
   alarm on at most 1 development earthquake stream, take the one that cleanly detects the
   most development P1 groups on site set R; break ties by the larger `tau_S`, then the larger
   `tau_Q`, then the smaller `tau_T`.
3. **If no grid point is feasible, the study ends there.** v2 has failed in development, that
   is reported, and the test set stays unopened for a later registration.
4. **Seal:** commit `reports/m1/v2/seal.json` with the three thresholds, the hash of the
   frozen constants and the commit of the code.
5. Only then fetch test waveforms. Every test fetch must carry a manifest `retrieved_at`
   later than the seal commit.
6. Score the test set **once**. Any later change to code or constants needs a new seal
   version, and both results are published with the reason.

## 7. Metrics and acceptance rules

Confidence is 95% one-sided throughout. "v2 met its pre-registered targets" is true only if
G1 to G6 all hold. Each is reported by `validate-discriminator` as a criterion. **This
registration does not authorise adding any of them to CI's `--allow-unmet` list.**

**Definitions.** An *alarm* is an episode (section 4). A *clean detection* is a first alarm
between origin and origin plus 900 s with **no alarm in the hour before origin**. An event with
an alarm in that hour is not detected, whatever follows. *Latency* is alarm time minus
catalogued origin, in stream time, and exists only for clean detections. Time in which the
detector is dead (too few live sites, mask, guard) stays in every denominator.

### G1. False alarms per day

On the 2023 background. Requires at least 90 scorable days in total and 30 in High Mountain
Asia, otherwise unmet. With *k* episodes in *T* days: the exact Poisson (Garwood) upper bound
and a day-block bootstrap upper bound (10,000 resamples, seed 20261224) are both computed.

> **Pass if the larger upper bound is at or below 0.10 per day.** At 120 days that is 6
> episodes or fewer.

Reported with it: *k*, *T*, the point estimate, the two-sided interval, each region alone, and
every alarm with its time and node.

### G2. Detection probability at that rate

On test P1 groups, site set R, one event per group, at the sealed thresholds. Requires at
least 15 scorable groups, otherwise unmet.

> **Pass if the Clopper-Pearson lower bound on the clean-detection fraction is at or above
> 0.50.** That is 12 of 15, 13 of 18, 15 of 20, 16 of 22 or 16 of 23.

Reported with it: the two-sided interval; the same on site set N; on P2; High Mountain Asia
alone; the fraction over all test groups with unscorable ones counted as misses; and detection
probability against false-alarm rate as `tau_S` is swept on the test streams, labelled
descriptive, with the sealed point marked.

### G3. Earthquakes

On the 30 test streams of each stratum, an alarm between origin and the end of the stream.

> **Pass if, in each of E1, E2 and E3, at most 2 of 30 streams alarm** (upper bound 0.195).

### G4. The hour before

Across every test positive and test earthquake stream, alarms in the scored hour before
origin (about 110 hours in all).

> **Pass if there are at most 2.** At 0.10 per day, three or more would occur with
> probability 0.013.

### G5. Mechanical rules, on development streams

> a. **Causality.** At 20 cut times, statistics from the stream truncated at *t* equal those
>    from the full stream at *t* to 1e-6.
> b. **Start independence.** Every stream re-run from a start 600 s and 1,200 s later gives
>    the same alarms within 10 s. All must agree.
> c. **Gaps.** Removing one 5 s chunk per channel moves no alarm by more than 10 s.
> d. **Sites.** Every scored stream has at least 4 distinct `network.station` sites.
> e. **Staged fetch.** Staged and continuous short-period evaluation give identical decisions
>    on every development stream.
> f. **Throughput.** One core processes an 8-site stream at 50 times real time or better,
>    sustained over a run that does not alarm.

### G6. Integrity

> The split in the scored set equals `preregistration_v2.json` (`--check` passes); the rules
> of 5.5 hold on the scored set; the seal commit precedes every test fetch; the test set was
> scored once under the current seal version.

### 7.6 Latency

Reported as median, 10th and 90th percentile over clean detections on R and on N, with compute
time per stream second separately. No pass mark is set, because none is reachable: at 5 degrees
the fastest 20-50 s surface wave arrives about 130 s after origin and the rule needs half the
sites. The report states `budget_180s_met: false` unless 90% of clean detections are within
180 s. **No latency is described as proven**: archive data are more complete than telemetry.

### 7.7 Reported without a pass mark

Each stage switched off in turn on the event streams (A alone; A and B; without C2), so the
cost of assuming a 1,200 s catalogue delay is visible; the fraction of pre-origin time in which
C1 or C2 would have blocked an alarm; every miss with its stage of failure.

## 8. Comparison with v0 on the same streams

v0 unchanged (`loro_hma` artefact, `sliding_180s`, threshold 0.5, its own receiver rules with
availability-aware backfill), run on: every test positive stream from one hour before origin
to 900 s after; 12 h of 2023 background per region, the two hours from 00:00 UTC on day 5 of
each test block; and 20 test earthquake streams, the first 7 of E1, 7 of E3 and 6 of E2 in
hash order. Clean detection is defined identically. Budget 8 CPU-hours.

> **G7. v2 may be said to outperform v0 only if both hold:** its alarm count on the shared
> background is lower with exact binomial p at or below 0.05 (equal exposure), **and** it
> cleanly detects at least as many of the shared test positives.

Stated in advance, against v2: v0 was **trained** on most non-HMA test positives, aligned at
origin, so that comparison favours v0; only the five High Mountain Asia groups are unseen by
both. v0's curve with its threshold swept on the same streams is reported as descriptive.

## 9. Chamoli and Langtang are not blind

Scored before: v0 seal 1 and seal 2; the two-receiver Langtang case study; the latency runs;
the 2026-12-24 review (Chamoli streams from three start times, window shifts, receiver and gap
perturbations; Langtang with six receivers under two models and all subsets); M2's inversions
of both. In this design: section 3.2.

Under this registration each is scored **once** by sealed v2 and once by v0 on the same stream,
after the seal. They enter no rule, no threshold and no interval. Any further scoring is added
to this list in the report.

Stated now so they cannot be claimed later:

- **Chamoli: expected not detected.** F2 puts it inside a teleseismic surface-wave train, and
  C1 and C2 are built to go silent there. A miss is the design working as specified and is
  still a miss.
- **Langtang: a detection would not be evidence of skill.** Its long-period visibility was
  known from M2's report before this design was written. Whether Stage B passes it is unknown:
  it was catalogued as M4.4.

## 10. What this sample can and cannot show

- **Detection probability.** With about 20 test groups the gate passes with probability 0.87
  if the truth is 0.8, about 0.5 if it is 0.7, and about 0.2 if it is 0.6. It can show
  "better than a coin toss on P1"; it cannot separate 0.6 from 0.8. A perfect score on 22
  groups gives a lower bound of 0.87, no higher.
- **High Mountain Asia alone.** Five groups. Five of five gives a lower bound of 0.55; four of
  five gives 0.34. **No High Mountain Asia detection probability can be established.** The
  pooled figure rests mostly on Alaska and the Cordillera, with the geometry made to resemble
  High Mountain Asia and its noise, paths and seismicity not.
- **False alarms.** 120 days resolve rates near 0.1 per day: the gate passes with probability
  0.89 at a true rate of one per 30 days, 0.61 at 0.05, and 0.05 at 0.10. Zero alarms would
  bound the rate at 0.025 per day and no lower. Nothing here speaks to rates of one per year.
- **Not shown at all:** performance by volume or mass; events smaller than P1; events with no
  site inside 15 degrees; live telemetry; the short-period signature of large landslides,
  which development data must supply before the seal; the real delay of a real-time catalogue.

## 11. Deviations

Any departure from this file is listed in the report under "Deviations from registration"
with its date, reason and effect, and the affected result is labelled as not pre-registered.
A new idea is a new registration.

## References

- Bahavar, M., et al. (2019). Exotic Seismic Events Catalog (ESEC) data product. *Seismological Research Letters*. doi:10.1785/0220180402
- Chao, W.-A., et al. (2017). A first near real-time seismology-based landquake monitoring system. *Scientific Reports*, 7. doi:10.1038/srep43510
- Clopper, C. J., and Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26, 404-413. doi:10.1093/biomet/26.4.404
- Cook, K. L., et al. (2021). Detection and potential early warning of catastrophic flow events with regional seismic networks. *Science*, 374, 87-92. doi:10.1126/science.abj1227
- Dammeier, F., et al. (2016). Automatic detection of alpine rockslides in continuous seismic data using hidden Markov models. *Journal of Geophysical Research: Earth Surface*, 121, 351-371. doi:10.1002/2015JF003647
- Ekström, G. (2006). Global detection and location of seismic sources by using surface waves. *Bulletin of the Seismological Society of America*, 96, 1201-1212. doi:10.1785/0120050175
- Ekström, G., Nettles, M., and Abers, G. A. (2003). Glacial earthquakes. *Science*, 302, 622-624. doi:10.1126/science.1088057
- Ekström, G., and Stark, C. P. (2013). Simple scaling of catastrophic landslide dynamics. *Science*, 339, 1416-1419. doi:10.1126/science.1232887
- Fan, W., et al. (2019). Stormquakes. *Geophysical Research Letters*, 46, 12909-12918. doi:10.1029/2019GL084217
- Fan, W., et al. (2020). Abundant spontaneous and dynamically triggered submarine landslides in the Gulf of Mexico. *Geophysical Research Letters*, 47. doi:10.1029/2020GL087213
- Garwood, F. (1936). Fiducial limits for the Poisson distribution. *Biometrika*, 28, 437-442. doi:10.1093/biomet/28.3-4.437
- Hibert, C., et al. (2019). Exploration of continuous seismic recordings with a machine learning approach to document 20 yr of landslide activity in Alaska. *Geophysical Journal International*, 219, 1138-1147. doi:10.1093/gji/ggz354
- Lin, C. H., et al. (2010). Detection of landslides and submarine slumps using broadband seismic networks. *Geophysical Research Letters*, 37. doi:10.1029/2010GL044685
- Manconi, A., et al. (2016). Real-time detection, location, and characterization of rockslides using broadband regional seismic networks. *Geophysical Research Letters*, 43, 6960-6967. doi:10.1002/2016GL069572
- Okuwaki, R., et al. (2021). Identifying landslides from continuous seismic surface waves: a case study of multiple small-scale landslides triggered by Typhoon Talas, Japan. *Geophysical Journal International*, 226, 729-741. doi:10.1093/gji/ggab129
- Toney, L., et al. (2021). Reconstructing the dynamics of the highly similar May 2016 and June 2019 Iliamna Volcano (Alaska) ice-rock avalanches from seismoacoustic data. *Earth Surface Dynamics*, 9, 271-293. doi:10.5194/esurf-9-271-2021
