# Can anything give a release volume soon enough for the runout forecast?

Design study for the step between detection (L2) and runout (L3), 31 December 2026. Nothing was run, trained or scored, and no waveform, image
or held-out record was opened. An AI agent wrote it and a second one tried to refute it. No person has reviewed it.

> **For the owner:** this page says how strongly volume moves the model's arrivals, as ratios. It gives no arrival time and no reach.
> To answer Q6 of `docs/OWNER_DECISIONS.md` blind, answer it first and read this afterwards.

## The answer

1. **No. No published way read here gives a volume in minutes or hours that is worth having for High Mountain Asia.**
   The best general one, Collins et al. 2026, has an error of about a factor 4.7 either way (worked out here). It would leave on average 77 % of the volumes the forecast already covers.
2. **A volume is worth having if it is known within a factor 2 either way.** Within 4 it is hardly better than nothing. Below 1.3 the library cannot use it.
3. **Recommendation: publish the forecast for each of four volume classes, beside the one for the whole range.** This needs no measurement and no extra run,
   and it mends a weakness: if the slide was large, the whole-range early bound can be wrong up to 20 % of the time and not 5 %.
4. **Later, days after the slide**, a volume from elevation models can pick the class. Nothing seismic should.

ADR-0035 (Proposed) holds the decision. It needs the owner, and it helps only once an ensemble exists. None has been run.

## 1. What a volume is worth

The registered design (`reports/runout_v2/PREREGISTRATION.md`, 2.3 and 5) draws the volume evenly in its logarithm from 10 to 160 million m³, a factor 16. A forecast uses the members inside the
volume window, and widens a window that holds fewer than 128 of the 640. Numbers: `reports/volume_options/study.json`, made by `scripts/volume_options_study.py`.

| Volume known within a factor, either way | Volumes left, on average | Arrival spread left, where friction is low | Arrival spread left, where it is high |
|---|---|---|---|
| exactly | 0 | 53 to 95 % | 89 % |
| 1.4 (a class of factor 2, seen from its middle) | 23 % | 57 to 95 % | 90 % |
| **2** | **44 %** | 68 to 96 % | 92 % |
| 3 | 64 % | 86 to 98 % | 96 % |
| 4 | 75 % | about 100 % | about 100 % |
| 10 | 97 % | 100 % | 100 % |

- **Volumes left** is exact arithmetic for a window centred on the truth.
- **Arrival spread left** compares standard deviations of the logarithm of the arrival time, for a volume in the middle of the range. It comes from 134 stored runs of the superseded solver v0.2.0 with a corrected flux. They were laid out on a
  grid and not drawn from the design's range, and a straight line was fitted. The range is over transects. Read it as "volume matters a lot near the source and little far away, and friction decides the rest". The present solver may differ.
- **So even a perfect volume does not make the forecast narrow.** It takes away between a twentieth and a half of the spread.
- **Why 2.** It is where about half of the range goes, and where a quarter to a third of the spread goes at the transects that volume moves most. The line is a judgement.
- **The floor of 128 members** is reached at a factor of about 1.3 either way. A better volume needs more runs.

## 2. The published ways

"Read" says what was opened: the paper, or its abstract only (A). Several publishers refuse automated reading, and this was not worked around. Every DOI was resolved through Crossref on 31 December 2026, except the two
USGS data releases, which are registered elsewhere and were opened at USGS.

| Way | Needs | Ready | Reported error | Tested on | Like serac's events? | Open? | Read |
|---|---|---|---|---|---|---|---|
| **Long-period amplitude and rise time**, no inversion. Collins et al. 2026, [10.1785/0220260018](https://doi.org/10.1785/0220260018) | a place, long-period (20-100 s) amplitude, and the 1-5 Hz rise time | not stated in the abstract; minutes after the waves | 55 of 58 within a factor 10; R² 0.79. **Factor 2.5 at one standard deviation, 4.7 at 90 %**, worked out here | the 58 it was fitted to, and three newer ones | **Barely.** Stations within 300 km. One event in High Mountain Asia. None above 84 million m³ | paper CC BY; [data](https://doi.org/10.5066/P13FCYQO) CC0; [code](https://doi.org/10.5066/P13NSNIZ) public, licence not seen | A, data list read |
| **Long-period amplitude alone, live**. Karasözen and West 2024, [10.1785/0320230044](https://doi.org/10.1785/0320230044) | a dense network | within about 3 min of records | none in the abstract ("approximate volume"). At Tracy Arm 2025 it said ["more than 100"](https://www.gi.alaska.edu/news/tsunami-causing-slide-was-largest-decade-earthquake-center-finds) million m³, and [64](https://earthquake.alaska.edu/nontectonic/landslides) were measured | 9 slides in southern Alaska | Ice and rock yes, network no | paper CC BY; code not looked for | A, and two news pages |
| **Long-period magnitude or peak force**. Ekström and Stark 2013, [10.1126/science.1232887](https://doi.org/10.1126/science.1232887) | a magnitude, or an inversion as in M2; then a density | minutes to an hour | peak force from magnitude "within a factor of two"; the step to mass adds more, spread not given | 29 slides, large, worldwide | **The nearest:** seen from anywhere on Earth, and seven at Siachen. But six of the masses were set by an assumption | author's copy; no code found | paper |
| **Duration, peak speed and envelope at the nearest station**. Dammeier et al. 2011, [10.1029/2011JF002037](https://doi.org/10.1029/2011JF002037) | a station within about 25 km | "minutes" | factor 2.2 at one standard deviation (0.336 in log10); 3.6 at 90 % | 20 Alpine slides up to 2 million m³, then a few new ones | No: too small, too near | author's copy | paper |
| **Duration magnitude**. Manconi et al. 2016, [10.1002/2016GL069572](https://doi.org/10.1002/2016GL069572) | a regional network | tens of seconds after the end | no factor given. An error of 0.3 in the magnitude is a factor 3.6 in volume | Alpine slides, 10³ to 10⁷ m³; one new one | Mostly no | author's copy | paper |
| **Radiated energy**. Deparis et al. 2008, [10.1785/0120070082](https://doi.org/10.1785/0120070082) | near stations | minutes | **Does not work:** correlation with volume below 0.5. Energy "can not characterize rock-falls" | 10 falls in the French Alps, up to 1.75 million m³ | No | author's copy | paper |
| **Infrasound**. Toney et al. 2021, [10.5194/esurf-9-271-2021](https://doi.org/10.5194/esurf-9-271-2021), and Toney et al. 2026, [10.1029/2025JF008577](https://doi.org/10.1029/2025JF008577) | arrays; sound takes 15 to 17 min for 300 km | under an hour | **No relation to volume found.** The 2021 authors call their sound analysis "largely qualitative" | ice-rock avalanches in Alaska | the slides yes, the arrays not checked | both CC0 or CC BY | paper; A |
| **Elevation models before and after**. Shugar et al. 2021, [10.1126/science.abh4455](https://doi.org/10.1126/science.abh4455); Zhao et al. 2022, [10.5194/tc-16-1333-2022](https://doi.org/10.5194/tc-16-1333-2022) | stereo images, clear sky, a specialist | **3 to 4 days** for the images at Chamoli; 39 at Sedongpu | **a few per cent** (50.0 ± 1.5 million m³) | Chamoli 2021, Sedongpu 2021 | **Yes** | images bought or released case by case | papers |
| **Area on one image, times a depth** | a clear image and an assumed thickness | hours to days | about ± 60 % in Toney et al. 2021, a factor 2.6 downwards | two slides at Iliamna | in part | yes | paper |
| **Volumes known beforehand**. Norway's practice: Hermanns et al. 2020, [10.1007/978-3-030-60713-5_29](https://doi.org/10.1007/978-3-030-60713-5_29) | a mapped, instrumented slope | before the slide | none found: no comparison of foreseen and real volumes | Norwegian slopes | the slope must have been mapped; at most Himalayan slopes it has not | chapter closed | A |

### What stops the best seismic one

- **Its error.** R² 0.79 over the spread of its own 58 volumes leaves 0.41 in log10. This assumes that R² is of the logarithm and unweighted, and the abstract does not say so. It is an error on the events it was fitted to: new ones will do no better. Only 54 % of volumes would come out within a factor 2.
- **Its stations.** The data hold stations within 300 km. In High Mountain Asia the third live open station is 899 km away in the median (`docs/DETECTOR_OPTIONS.md`). Whether a 1-5 Hz rise time survives that distance is not shown.
- **Its sizes.** 19 of the 58 hold 10 million m³ or more, and the largest 84. The upper half of serac's range lies outside what it has seen.
- **Overlap.** Eight of M2's ten validation events are among the 129: Mount Meager, Karrat Fjord (Nuugaatsiaq), the second Bingham Canyon slide, Mount Steller, Hunza-Attabad, Oso and both Iliamna slides. So are three known to M2: the first Bingham Canyon slide,
  Taan Fiord and Lamplugh. Mount Steele 2015 and Dickson Fjord are not. **Langtang and Blatten are not in the list either, and stay out.**
- **Its event list has a fault.** In several late rows the coordinates belong to the event in the next row (Hunza has Sichuan's, Xinmo has Taiwan's). Volumes were not checked. Anyone who uses it has to look first.

M2's own mass (`reports/m2/PREREGISTRATION_v07.md`, section 2) keeps about 80 % and comes days later. It is no way out.

**An idea that is already built:** when the flow passes a first gauge, the forecaster keeps only members that fit the time (design, 2.3). That drops volumes, frictions and releases that do not fit, all together. It needs a gauge and not a volume.

## 3. What a forecast should do when it knows no volume

Today it uses all members. That is honest on average over the range, but hides two things:

- **The early bound fails where it matters.** A 5 % miss over the whole range may all fall in one class. A class with a quarter of the range can then miss up to 20 % (exact, the design's own rule in 3.2). In the stored runs larger slides
  arrive earlier, so the class at risk is the largest.
- **A reader who later learns the size cannot use it** without asking again.

**Proposed:** the whole range as now, and four classes: **10 to 20, 20 to 40, 40 to 80 and 80 to 160 million m³.** If the owner chooses another range (Q6), four equal parts of its logarithm.

| Classes | Width | Members expected in each | Chance that a given class falls under 128 |
|---|---|---|---|
| 3 | factor 2.5 | 213 | none |
| **4** | **factor 2** | **160** | **0.1 %** |
| 5 | factor 1.7 | 128 | 48 % |

- **Each class carries the same 5 % rule** and its own chance of arrival. The code can already do it: `EnsembleForecaster.forecast(volume_m3=(low, high))`, four times.
- **A warning uses the earliest early bound of all classes**, not that of the whole range, as long as no volume is known. No class may be called likely: the equal shares are a convention of the design.
- **Price:** fewer arrivals for each class. A 5 % bound needs 19, and the design's own check (G-size) wants 100. Far down the valley some classes will not have them, and high friction has hardly any. Then the forecast gives the smallest and largest run and says so.
- **It does not fix** friction, which is as unknown as before, nor a volume outside the range, nor the missing allowance for model error. Every forecast stays `unqualified`.

### Contract

| | How | Version |
|---|---|---|
| Without a change | five `CascadeForecast` messages. `source_volume_m3` holds the window, a note says "class 2 of 4, volume not known" | none. Risk: a reader takes one class for the forecast |
| **With one optional list**, `volume_classes`: the window, runout, arrivals and chance of arrival of each | together with `transect_reach`, which ADR-0019 already asks for (Q7) | 0.3.0 to 0.4.0, **a minor version** |

**The major version does not change, so the ask-first rule is not touched.** But the published schema forbids unknown fields, so a reader that checks against 0.3.0 will refuse a 0.4.0 message that uses the list. Readers have to update first. This is
true of `transect_reach` as well. ADR-0019 needs one more sentence in its decision 1, and the registered design one more amendment **before any member is run**. Both wait for the owner.

## 4. What would show that it works

Written before anything is run. To be registered as an amendment with the rest.

**Test A, the classes.** Data: the library (640) and the verification block (128) that the design plans anyway. No extra run, minutes of computing. Judged once.

| | Rule | If it fails |
|---|---|---|
| A1 | In each class with at least 19 arrivals, verification members miss each bound no more often than the design's exact 99 % region allows (its G-ver, by class) | the classes are not published |
| A2 | Early bound of the whole range: the share of the top class's verification members that arrive before it is reported, with the 5 % and the 20 % beside it | nothing; it says whether the reason in section 3 was real |
| A3 | **At one transect or more**, the arrival spread inside a class, averaged over the four, is at most 80 % of the whole range's, or the chance of arrival in the top and bottom class differs by more than both sampling limits | only the whole range is published: the classes would be clutter |

About 32 verification members fall in each class, so A1 finds only gross faults. This tests the simulator against itself and **says nothing about a real slide**. That needs the hindcast benchmark, which has not been run.

**Test B, any source of a volume, if somebody proposes one.** At least 17 of 20 slides within a factor 2. A source with Collins's error passes with a chance of 0.4 %, one that is right 90 % of the time with 87 %.

- **Slides:** 10 million m³ or more, volume from elevation models, not used to build the source, stations no nearer than the target valley's. Out: M2's ten, Langtang, Blatten, and everything on those slopes.
- **Stopping rule:** count the slides before fetching anything. **Fewer than 20: stop.** Collins's list has 19 of that size, all used in its own fit, so today the test cannot be held.
- Cost: a day of reading for the count. After that about 20 small waveform requests, no inversion.

**Cheaper first look, for a person:** open Collins et al. in a browser, and read its error on slides above 10 million m³ and its residuals by distance. If the error at 90 % is above a factor 2, the row is closed. I expect that.

## 5. What is not known

- Collins et al., Karasözen and West and Toney et al. 2026 were read as abstracts only. Their own error for large slides may be better or worse than what is worked out here.
- The search was not complete. Chao et al. 2018 ([10.1785/0220170160](https://doi.org/10.1785/0220170160)) relate magnitude to force for Taiwan and Greenland and could not be opened.
- How strongly volume moves the arrival in the present solver, on the bed that will be chosen.
- While reading, the author saw published volumes of three of M2's validation events (Oso and both Iliamna slides). All three are already in `reports/m2/PREREGISTRATION_v03.md` as masses. Of Collins's list only names, dates, places and group figures were looked at. The Langtang volume stays `null`, and nothing here speaks for a value.
