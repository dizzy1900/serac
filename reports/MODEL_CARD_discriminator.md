# Model card — M1 seismic mass-movement discriminator

Separates long-period single-force mass-movement signals from double-couple tectonic earthquakes and from noise, on regional broadband records. It is the component built to catch the failure that produced the "M4.4 earthquake" misreport of 26 August 2026.

**It does not catch that failure, and it is not a working detector.** With every receiver that has data, six of them, it calls Langtang 2026 `tectonic` at 0.85. On continuous data it raises `mass_movement` alarms before the Chamoli 2021 failure and before ordinary earthquakes. The metrics below apply only to 600 s windows cut with the origin already known, which no live detector has.

## Withdrawn on 2026-12-24

- **Chamoli 2021 detected 210 s (sliding_180s) and 540 s (batch_600s) after origin.** The stream that produced it began 60 s before the origin and stopped at the first alarm, so an earlier alarm could not appear. On continuous data the same detector raises four mass_movement alarms in the hour before the failure. An alarm after the origin cannot be told apart from that background rate. (`reports/m1/superseded/latency_chamoli-2021_from_origin_minus_60s.json`)
- **Langtang 2026: thin coverage, not model skill, is the binding constraint.** Six receivers in range had data; the station selection chose twelve from metadata without asking which had data, and used two. With all six the model says tectonic at 0.85. (`reports/m1/case_study_langtang-lhende-2026.json`)

The waveforms these runs read and the scripts that drove the detector are not committed and have no ledger entry, so the alarm times below cannot be reproduced from a clone.

What the shipped detector does on continuous data (`sliding_180s`, threshold 0.5, 600 s cooldown). Every alarm below is labelled `mass_movement`:

| stream | kind | from | to | alarms before origin | alarms after origin |
|---|---|---|---|---|---|
| `chamoli-2021` | mass_movement | -3600 s | +1000 s | -3360 s, -2550 s, -1920 s, -570 s | +30 s, +630 s |
| `chamoli-2021` | mass_movement | -60 s | +540 s | none | +180 s |
| `us7000gen0` | earthquake | -1000 s | +700 s | -730 s, -40 s | none |
| `us7000fa6y` | earthquake | -1000 s | +700 s | -820 s, -10 s | none |
| `us6000pvwf` | earthquake | -1000 s | +700 s | -730 s, -130 s | none |
| `us7000pmqt` | earthquake | -1000 s | +700 s | none | none |

Also reported by the session that briefed this work: Fed data that ends 5 s before the failure, sliding_180s raises a mass_movement alarm at -580 s, calibrated probability 0.553. The run itself is not in this repository.

Langtang 2026 with the receivers that had data:

| receivers | model | mass_movement | tectonic | noise | calibrated P(mass movement) |
|---|---|---|---|---|---|
| the two the case study used | `loro_hma` | 0.447 | 0.464 | 0.089 | 0.369 |
| all six | `loro_hma` | 0.125 | 0.846 | 0.030 | 0.111 |
| all six | `time_forward` | 0.289 | 0.644 | 0.067 | 0.250 |

The archives were queried on 2026-12-24. data/manifest.jsonl shows long-period II.NIL.10 data for this window were fetched on 2026-09-03, the day of the case study; when the MM and GE data appeared is not known.

**False-alarm rate: 116.0 per day** (29 alarms in 6 h of background, close to the 144 per day its cooldown allows), mode `sliding_180s`. Measured on 2 spans at one time of day with the repaired streaming code (0.2.0) and the shipped model. No interval is given: alarms this near the ceiling are not independent, and two spans say nothing about how the rate varies.

## The replacement, v2, stopped in development

v2 looks for long-period surface waves on continuous records and has no learned classifier. Of 60 threshold settings tried on development data, 30 met the registered false-alarm limits, and the best of those found 2 of 6 landslide groups. The registration asks for half, so the study stopped and its test set was not opened. **v2 has no detection probability and no false-alarm rate**, it is not validated, and nothing in serac uses it. See `reports/m1/v2/REPORT.md`.

## Intended use

- Near-real-time triage of a regional broadband array: *what kind of source made this?*
- A gate in front of M2's force-history inversion, so an inversion is not attempted on an earthquake.

## Out-of-scope use

- **It does not locate.** `source_location` is always null. Locating is M2's job.
- **It does not estimate volume, mass or runout.**
- **It is not a time-of-failure predictor** and says nothing about a slope before it fails.
- **It must not be run on raw counts.** `require_response=True` raises rather than score counts, because the model would return a confident, meaningless probability.
- It has not been evaluated outside the regions in the table below, and High Mountain Asia is represented by a very small number of events.

## Data

- **1,925 windows** over **308 event groups**: mass_movement 297, tectonic 1,332, noise 296
- 600 s windows from origin-60 s, instrument response removed to velocity, 0.005-5.0 Hz, 20 Hz, up to 12 receivers at 100-1500 km, azimuth-binned.
- Requested by the build: 323 positives, 1,544 tectonic negatives, 323 noise windows across 1,062 unique receivers. That positive count is what the join actually produced, and the join was incomplete: see the source table below.
- Written: 1,925 of 2,190 windows; positives 297 of 323. **265 windows recorded `status: not_fetched`** with their reason and excluded — never substituted, backfilled or replaced.
- Bytes fetched: 2.62 GB.
- Store pinned by chunk index sha256 `9564bc6e36b4354bb0ade99512fe957ab7623cf2e41e46776a491c437ed6d4ff` over 1,929 files.

### Where the windows actually came from

| source | windows | of which positives |
|---|---|---|
| `comcat_tectonic` | 1,332 | 0 |
| `esec` | 291 | 291 |
| `event_library` | 6 | 6 |
| `noise_window` | 296 | 0 |

**USGS ComCat `eventtype=landslide` contributed nothing, and that is a defect, not a design choice.** The brief names it as a positive source and `catalog.assemble` supports it, but the CLI never passed the committed fixture into the join, so **zero** of its 57 events are in this dataset. The bug is fixed in `cli_data.py`; the built store predates the fix and was **deliberately not rebuilt**, because those 57 events are mostly Alaska ml 1-2, Chamoli 2021 is absent from them, and a rebuild would cost an hour of compute and force a third scoring of the test set. It is recorded here and in the failure modes as a known gap rather than quietly corrected.

The positives in this dataset therefore come from ESEC (IRIS/EarthScope SPUD, 319 events 1977-2024, committed verbatim as a fixture) and the serac event library, and from nothing else. For the record of what was missed: ComCat's landslide set is 57 events since 2000, only 6 with M>=4, mostly Alaska ml 1-2, and Chamoli 2021 is absent from it, so it could not have carried this component alone.

**The landslide catalogue of Ekström and Stark (2013) was never fetched**, although the brief names it as a positive source. The build's notes do not mention it, so no reason is recorded. How many of its events ESEC holds as well has not been checked.

### Counts by class x region x decade

| region | decade | mass_movement | tectonic | noise |
|---|---|---|---|---|
| Alaska and Yukon | 2000s | 20 | 92 | 20 |
| Alaska and Yukon | 2010s | 42 | 189 | 42 |
| Alaska and Yukon | 2020s | 12 | 69 | 12 |
| Andes | 2010s | 1 | 5 | 1 |
| Caucasus | 2020s | 1 | 5 | 1 |
| Eastern North America | 2020s | 1 | 1 | 1 |
| European Alps | 2000s | 18 | 81 | 18 |
| European Alps | 2010s | 47 | 223 | 47 |
| European Alps | 2020s | 12 | 60 | 12 |
| High Mountain Asia | 2000s | 1 | 6 | 1 |
| High Mountain Asia | 2010s | 7 | 23 | 6 |
| High Mountain Asia | 2020s | 1 | 10 | 1 |
| Mediterranean and Anatolia | 2020s | 1 | 5 | 1 |
| New Zealand | 2010s | 1 | 5 | 1 |
| North American Cordillera | 1990s | 1 | 12 | 0 |
| North American Cordillera | 2000s | 22 | 83 | 22 |
| North American Cordillera | 2010s | 58 | 271 | 58 |
| North American Cordillera | 2020s | 43 | 162 | 44 |
| Other / unassigned | 2000s | 3 | 14 | 3 |
| Other / unassigned | 2010s | 2 | 10 | 2 |
| Other / unassigned | 2020s | 1 | 0 | 1 |
| Scandinavia and Iceland | 2010s | 2 | 6 | 2 |

## Features

79 features, computed **only** from the Zarr `waveform` and `valid` arrays: long-period/short-period energy ratios, envelope duration and emergence, spectral centroid drift, horizontal/vertical energy ratio, long-period rectilinearity and cross-receiver envelope coherence, each aggregated across a window's receivers by median, median absolute deviation and 90th percentile.

**No feature encodes geometry, epoch or identity.** A test fails the build if any feature name contains `lat`, `lon`, `distance`, `azimuth`, `year`, `magnitude`, `depth`, `station`, `network`, `sncl`. No geometry-derived feature is kept, so there is no ablation to report: incidence angle and back-azimuth-corrected polarisation were considered and rejected, because with ~320 positives epicentral distance is close to a primary key and a model given it can identify events rather than physics.

## Metrics

### The test set was scored twice, and why

The first scoring is superseded and is kept at `reports/m1/superseded/eval_loro_hma_baseline_seal1.json`. It was discarded because the finiteness check in `windows.py` ran on the float64 array before the cast to float32, so a value above float32 max became `inf` and one window in 1,925 entered the store as a poisoned trace. Fixing it changed the trained model, which changed the test predictions. `seal_version` was bumped from 1 to 2 to record the re-scoring as a deliberate act.

| metric | first scoring (superseded) | second scoring (reported) | moved |
|---|---|---|---|
| mass_movement F1 (higher is better) | 0.5517 | 0.5161 | **worse** |
| ROC-AUC (higher is better) | 0.8889 | 0.8676 | **worse** |
| Brier (lower is better) | 0.1221 | 0.1294 | **worse** |
| ECE (lower is better) | 0.1565 | 0.1932 | **worse** |

**Every metric moved in the unfavourable direction.** That is the point of disclosing it: a second scoring is only defensible if a reader can see it did not buy a better number, and here it did not. Every figure reported in this card is from the second, worse scoring.

Intervals are 95% percentile bootstrap over **test event groups** (2000 resamples), not over windows: a group contributes one positive plus its matched negatives and noise, all cut at the same receivers, so resampling windows would treat several views of one event as independent observations.

### Leave-one-region-out, High Mountain Asia held out (**headline**)

56 test windows over 9 groups, **9 positives**.

| metric | value [95% CI] |
|---|---|
| mass_movement F1 | 0.516 [0.333, 0.692] |
| mass_movement precision | 0.364 [0.222, 0.529] |
| mass_movement recall | 0.889 [0.625, 1.000] |
| macro F1 | 0.637 [0.473, 0.792] |
| ROC-AUC (mass_movement vs rest) | 0.868 [0.631, 0.991] |
| Brier | 0.1294 |
| ECE | 0.1932 |

Confusion matrix:

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 8 | 1 | 0 |
| tectonic | 11 | 25 | 3 |
| noise | 3 | 0 | 5 |

Per-region confusion matrices (denominators are small; they are printed because hiding them would be worse, not because a region with one positive means anything). The one region below reproduces the matrix above exactly, and must: this scheme holds High Mountain Asia out, so the test fold is that region.

**High Mountain Asia**

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 8 | 1 | 0 |
| tectonic | 11 | 25 | 3 |
| noise | 3 | 0 | 5 |

Forced test groups:

- `chamoli-2021`: {"present_in_test": true, "n_windows": 7, "positive_detected": true, "positive_probability": [0.5295011642057127], "positive_predicted_class": ["mass_movement"]}
- `langtang-lhende-2026`: {"present_in_test": true, "n_windows": 5, "positive_detected": false, "positive_probability": [], "positive_predicted_class": []}
- `us7000tbwb`: {"present_in_test": false}
- `us7000tc90`: {"present_in_test": false}

Reliability bins (mean predicted probability vs observed frequency):

| bin | n | mean p | observed |
|---|---|---|---|
| 0.0-0.1 | 11 | 0.046 | 0.000 |
| 0.1-0.2 | 9 | 0.165 | 0.000 |
| 0.2-0.3 | 9 | 0.250 | 0.111 |
| 0.3-0.4 | 6 | 0.349 | 0.000 |
| 0.4-0.5 | 9 | 0.447 | 0.333 |
| 0.5-0.6 | 7 | 0.543 | 0.143 |
| 0.6-0.7 | 3 | 0.610 | 1.000 |
| 0.7-0.8 | 2 | 0.741 | 0.500 |

### Time-forward (train <2020, val 2020-2023, test 2024-2026)

50 test windows over 8 groups, **7 positives**.

| metric | value [95% CI] |
|---|---|
| mass_movement F1 | 0.375 [0.075, 0.714] |
| mass_movement precision | 0.333 [0.051, 0.833] |
| mass_movement recall | 0.429 [0.122, 0.800] |
| macro F1 | 0.647 [0.463, 0.831] |
| ROC-AUC (mass_movement vs rest) | 0.814 [0.691, 0.912] |
| Brier | 0.1069 |
| ECE | 0.0897 |

Confusion matrix:

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 3 | 0 | 4 |
| tectonic | 4 | 32 | 0 |
| noise | 2 | 0 | 5 |

Per-region confusion matrices (denominators are small; they are printed because hiding them would be worse, not because a region with one positive means anything):

**Alaska and Yukon**

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 0 | 0 | 1 |
| tectonic | 0 | 5 | 0 |
| noise | 0 | 0 | 1 |

**European Alps**

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 0 | 0 | 1 |
| tectonic | 2 | 3 | 0 |
| noise | 1 | 0 | 0 |

**High Mountain Asia**

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 1 | 0 | 0 |
| tectonic | 2 | 8 | 0 |
| noise | 1 | 0 | 0 |

**North American Cordillera**

| actual \\ predicted | mass_movement | tectonic | noise |
|---|---|---|---|
| mass_movement | 2 | 0 | 2 |
| tectonic | 0 | 16 | 0 |
| noise | 0 | 0 | 4 |

Forced test groups:

- `chamoli-2021`: {"present_in_test": true, "n_windows": 7, "positive_detected": true, "positive_probability": [0.5969070753479709], "positive_predicted_class": ["mass_movement"]}
- `langtang-lhende-2026`: {"present_in_test": true, "n_windows": 5, "positive_detected": false, "positive_probability": [], "positive_predicted_class": []}
- `us7000tbwb`: {"present_in_test": false}
- `us7000tc90`: {"present_in_test": false}

Reliability bins (mean predicted probability vs observed frequency):

| bin | n | mean p | observed |
|---|---|---|---|
| 0.0-0.1 | 25 | 0.028 | 0.000 |
| 0.1-0.2 | 6 | 0.179 | 0.333 |
| 0.2-0.3 | 7 | 0.245 | 0.286 |
| 0.3-0.4 | 4 | 0.350 | 0.000 |
| 0.4-0.5 | 4 | 0.460 | 0.250 |
| 0.5-0.6 | 4 | 0.582 | 0.500 |

## Deep model versus baseline

Promotion rule, fixed before either model was trained: The challenger becomes default only if the paired-bootstrap 95% lower bound on delta F1 exceeds 0. Fixed before either model was trained.

- cnn-station-transformer F1 0.500, lgbm-3class F1 0.516
- **delta F1 = -0.016 [-0.205, +0.163]** over 2000 group resamples
- **Default: the lightgbm baseline (retained).**
  The lower bound does not exceed zero, so the comparison is inconclusive rather than negative. At this number of held-out positives it could not have been anything else; that is the finding, not a failure.

Deep model: 120,091 parameters, best epoch 5 of 13, device `mps`, validation macro F1 0.682. No positional encoding on the receiver axis, so it is permutation-invariant and cannot key on slot order.

It differs from the brief in three ways. It reads peak-normalised waveforms (three components, 12,000 samples), not spectrograms. It uses no SeisBench code: the normalisation and the training loop are serac's own. And no setting puts it into the streaming lane: `serac replay --detector` offers the stub and the baseline only.

Deep on the held-out region: mass_movement F1 0.500 [0.300, 0.640], ROC-AUC 0.863 [0.739, 0.954].

## Detection latency

**No detection latency exists.** The figures once given here for Chamoli are withdrawn (see the top of this card); the original reports are kept under `reports/m1/superseded/`. The theoretical floors stand.

The brief's 60 s budget is not reachable for this architecture: the fastest mode cannot decide before its floor of 153 s. The floor is set by travel time to a >=100 km receiver plus the record length a 20-100 s band requires; no amount of compute moves it. Reaching 60 s would need receivers inside 100 km and a shorter-period discriminant, which is a different component with different physics, not a faster version of this one.

These runs were not made with `serac replay`. `serac models measure-latency` fed archived records to the detector, except for Chamoli's `sliding_180s` row. That one comes from the review of 24 December (`reports/m1/streaming_review_2026-12-24.json`), whose scripts and waveforms are not committed. No `serac replay` report with this detector is committed.

### chamoli-2021

| mode | stream from | alarms before origin | clean detection | latency | floor |
|---|---|---|---|---|---|
| `batch_600s` | -60 s | not observed | no | - | 573 s |
| `sliding_180s` | -3600 s | 4 | no | - | 153 s |

**Verdict.** Not a detection. The detector raised 4 alarm(s) before the origin, at -3360 s, -2550 s, -1920 s, -570 s. An alarm after the origin cannot be told apart from that background rate, so no latency is reported.

### langtang-lhende-2026

| mode | stream from | alarms before origin | clean detection | latency | floor |
|---|---|---|---|---|---|
| `batch_600s` | -60 s | not observed | no | - | 573 s |
| `sliding_180s` | -60 s | not observed | no | - | 153 s |

**Verdict.** No mode fired on this event, so no latency was measured. This is reported as the result; it is not a budget pass.

## Case study: Langtang / Lhende Khola, 26 August 2026

This is the event M1 exists for. The build chose 12 receivers from channel metadata, without asking which had data, and only **2** of them did (`IN.SHL..H`, `IO.EVN..B`), against the dataset's minimum of 3. Four more receivers in range had data and were not chosen. The window was therefore **excluded from the dataset** and recorded as `not_fetched` with that reason, so it contributes to no metric above. The nearest open broadband, NK.KKN at ~55 km, is inside the 100 km floor and is excluded by design.

The receiver threshold was **not** lowered to admit it. Moving a data-quality threshold after discovering it excludes the headline event is post-hoc tuning, and it is the kind this component was built to refuse. Instead the already-trained, already-sealed model was applied to the window as it is:

| class | probability |
|---|---|
| mass_movement | 0.447 |
| tectonic | 0.464 |
| noise | 0.089 |

**Predicted class: `tectonic`. Calibrated P(mass movement) = 0.369.**

**M1 would not have prevented the 'M4.4 earthquake' misreport.** The near-tie in the table above is an artefact of using two receivers, which cannot support the cross-receiver coherence and azimuthal spread the feature set leans on. With all six that had data the model says `tectonic` at 0.846 against `mass_movement` at 0.125, and dropping any one receiver leaves it `tectonic`. This card used to say that thin coverage, not model skill, was the constraint. That was wrong: with coverage above the three-receiver bar the model is confidently wrong.

Chamoli 2021 is classified `mass_movement` in the held-out fold under both split schemes, on an origin-aligned window with 7 receiver slots at 5 distinct sites. At a calibrated probability of 0.53 it sits close enough to the threshold that dropping single receivers moves it below. The window was cut around the known origin, so this is not a detection.

## Failure modes

1. **High Mountain Asia is thinly represented.** ESEC holds five HMA events; with the serac event library the held-out fold has **nine positives**. Every HMA number in this card has an interval wide enough to contain a great deal, and no point estimate should be quoted without its interval.
2. **The time-forward test fold is tiny.** ESEC's last event is 2024, so a 2024-2026 test window has a handful of events. Leave-one-region-out is the headline for that reason.
3. **The receiver-count residual is live, not closed.** Positives realise on average **+1.01** more receivers than their own negatives. No feature counts receivers directly (`valid_channel_fraction` was removed for that reason), but the cross-receiver aggregates `*_mad`, `*_p90` and `lp_envelope_coherence` are all functions of how many traces contributed, so the information is not fully excluded. Measured on the built store: corr(`n_stations`, positive) = +0.110 over all windows and +0.145 over positives and tectonics only, and **`n_stations` alone gives ROC-AUC 0.587**, better than chance. Some of the reported skill may therefore be archive density rather than source physics, and this card does not claim otherwise. **A fix exists and this model was not trained under it** (2026-09-10): `serac.models.discriminator.balance` equalises the realised receiver count within each event group and takes the leak metric from ROC-AUC 0.6077 to 0.5083 (0.5008 once the 34 orphaned windows are excluded), at a cost of 8.38 -> 5.72 receivers on a positive. Run `serac models receiver-balance` for the current numbers. Every score in this card predates the rule, so the honest reading is unchanged: how much of this skill is receiver density is still unknown, and now measurable.
4. **Four windows are duplicated, and they are in the held-out fold.** `neg/sedongpu-2017-2018/*` appear twice because two positives share an event group (Sedongpu 2017 and 2018 are one slope) and matched the same earthquakes, while the negative id did not include the parent. Sedongpu is in High Mountain Asia, so the duplicates land in the LORO **test** fold and double-count four tectonic windows. Scoring the same predictions on a de-duplicated fold gives mass_movement F1 **0.533 (n=52)** against the **0.516 (n=56)** reported throughout this card. **The reported number is the lower, conservative one**; no model, threshold or split was changed to obtain either. The id collision is fixed in `catalog.py` for future builds and the store was not rebuilt.
5. **ComCat's 57 landslide events are missing** through the CLI bug described under Data. The positive set is ESEC plus the serac event library and nothing else.
6. **Negatives are not magnitude-matched.** ESEC publishes no magnitude, so negatives are matched on receiver set, epicentral proximity and epoch inside a fixed M4.0-6.5 band. If mass movements systematically differ in size from that band, some of what the model separates may be amplitude rather than mechanism.
7. **The noise class means 'no catalogued source', not 'quiet'.** Uncatalogued sources, small teleseisms and cultural noise are all in it.
8. **A truncated window is out of distribution.** `sliding_180s` asks the model about 180 s of record zero-padded to 600 s, which it never saw in training. Its scores are reported next to the batch scores, not instead of them.
9. **Regional coverage is what the open archives hold.** Alaska, the European Alps and the North American Cordillera dominate the positives because that is where open broadband networks and the ESEC compilers' attention are, not because mass movements are commonest there.
10. **Events with no open coverage are absent, and their absence is recorded.** They are counted above and appear in `data/manifest.jsonl` as `not_fetched` rows with reasons.
11. **It raises alarms all the time.** See the false-alarm rate and the withdrawn detections above. This entry used to say that thin coverage, not model skill, was the constraint at Langtang; that is withdrawn. Every training window has its origin at 60 s, and the features that carry about 43% of the gain are spectral-centroid drifts measured across the window, so a window that is not aligned to an origin is out of distribution. A live stream contains nothing else.
12. **A response gap silently narrows a window.** Receivers whose response could not be read are dropped; a window below three usable receivers is excluded entirely.

## Limitations

- **How often it finds a real event on continuous records is unknown.** Its scores are for windows cut around known origins. All that was measured on continuous records is how often it raises false alarms, and that rate is far too high.
- **It cannot decide within the brief's 60 s**, by the floors above.
- **Nine held-out positives cannot settle its skill** in High Mountain Asia, or show that one model is better than another.
- **It says what kind of source it hears, and nothing about where or how large.**
- **It depends on open stations 100 to 1500 km away**, at least three of them with data and a readable response.

## Provenance and anti-tuning

- Baseline `lgbm-3class` 0.1.0, scheme `loro_hma`, 1,504 training windows over 239 groups, best iteration 60.
- Model sha256 `49e15139d3af4efa706b894cebbb8f5578953c38873dbdf781d0903aeccf009d`.
- Training groups sha256 `222b8b6be979121eb88867355217c09e58643eb54a7b8db9ab2e3696830c572f`; `validate-discriminator` recomputes it from the split, so the shipped model proves what it was trained on.
- Calibration: sigmoid, fitted on `val` only (n=365).
- Anti-tuning seal `b3aa4d1925c401ae65ab777b584151729c0e1f54f77a1abfcec81c6ab9482729` sealed at 2026-09-03T20:37:22.847996Z; schemes evaluated under it: ['loro_hma', 'time_forward']. A test evaluation under a changed configuration is refused.
- **What the seal does not cover.** The fingerprint hashes named constants (feature names, window and catalogue parameters, split rules, LightGBM hyperparameters, bootstrap settings) and **not the code**. The float32 fix above changed behaviour without moving any constant, so `config_hash()` was unchanged and the seal did not trip; the re-seal was a manual version bump, not an automatic detection. Read the seal as protection against hyperparameter tuning between scorings, not against all behavioural change.

Chamoli 2021 and the Langtang 2026 pair are forced into the test fold under both schemes and appear in neither training nor validation, including for early stopping and for the calibrator.

