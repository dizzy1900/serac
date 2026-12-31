# Can anything give a release volume soon enough for the runout forecast?

Design study for the step between detection (L2) and runout (L3), 31 December 2026. No inversion or simulation was run, and no waveform, image
or held-out record was opened. An AI agent wrote it, and a second one refuted parts of it (section 6). No person has reviewed it.

> **For the owner:** this page says, as ratios, how strongly volume moves the model's arrivals. It gives no arrival time and no reach.
> Q6 of `docs/OWNER_DECISIONS.md` had to be answered before reading this. It is answered.

> **Since then:** on 31 December 2026 the owner chose the range 10 to 200 million m³ (Q6) and said yes to the four classes (Q22), each a factor 2.1 wide. The figures on this page are for 10 to 160 unless it says otherwise. Later that day the classes were built and test A was written for the new range: amendment 18 of `reports/runout_v2/PREREGISTRATION.md`.

## The answer

1. **No. Nothing read here gives a volume within hours that is known within a factor 2.** The best way found is a long-period magnitude: about a factor 3.3 either way, for a
   mass, on the slides it was made from. That would leave two thirds of the volumes the forecast already covers.
2. **A volume matters less than it seems.** In stored runs of an old solver, even a perfect one takes away at most a quarter of the spread in arrival. Friction decides the rest.
3. **Recommendation: give the forecast for each of four volume classes, beside the one for the whole range.** This needs no measurement and no extra run. It mends a weakness:
   for large slides the whole-range early bound, meant to fail 5 % of the time, fails an estimated 12 to 19 %.
4. **Days after the slide**, a volume from elevation models can replace the classes. No seismic one should, until it passes test B.

ADR-0035 (Proposed) holds the decision. It needs the owner, and it helps only once an ensemble exists. None has been run.

## 1. What a volume is worth

The registered design (`reports/runout_v2/PREREGISTRATION.md`, 2.3 and 5) draws volumes evenly in their logarithm from 10 to 160 million m³, a factor 16. A forecast uses the runs ("members") inside the
volume window. It widens a window that holds fewer than 128 of the 640.

| Volume known within a factor, either way | Volumes left, average over the range | Arrival spread left, slide in the middle of the range |
|---|---|---|
| exactly | 0 | 77 to 96 % |
| 1.4 (one class of the proposal) | 23 % | 79 to 96 % |
| **2** | **44 %** | 83 to 97 % |
| 3 | 64 % | 92 to 99 % |
| 4 | 75 % | about 100 % |
| 10 | 97 % | 100 % |

- **The line is at a factor 2:** there about half the range goes. This is a judgement. At 4 almost nothing is gained, and better than 1.3 cannot be used without more runs.
- **How sure is the last column?** Not very. It is the standard deviation of the logarithm of arrival time at four places, from 134 runs of the replaced solver v0.2.0 with one repair. Straight lines were fitted, and low and high friction were mixed as the design
  mixes them. The low-friction runs have three volumes only, 27 to 116 million m³. Where few high-friction runs arrive, they were left out. The present solver may differ.

Numbers: `reports/volume_options/study.json`, from `scripts/volume_options_study.py`.

## 2. The published ways

Error is the factor either way that holds 90 % of slides. The appendix has the sources, tests, data and licences.

| Way | Error at 90 % | Ready | Usable in High Mountain Asia? |
|---|---|---|---|
| **Long-period magnitude** (Ekström and Stark 2013) | **3.3, for mass**; a density comes on top | not stated; the waves need minutes, up to about 20 for far stations | **Yes, for large slides**: seen worldwide, and 11 of its 29 slides lie there |
| Long-period amplitude and rise time (Collins et al. 2026) | about 7 | not stated; needs the whole rise of the signal | Doubtful: its stations lie within 300 km. The third live open one there is 899 km away in the median (`docs/DETECTOR_OPTIONS.md`) |
| The same waves, live, in Alaska (Karasözen and West 2024) | not found. At Tracy Arm at least 1.6 times too high | about 3 minutes | No, it needs a dense network |
| Duration and shaking near the slide (Dammeier et al. 2011; Manconi et al. 2016) | 3.6; not given | seconds to minutes | No: Alpine networks, mostly small slides |
| Radiated energy (Deparis et al. 2008) | does not work | minutes | No |
| Infrasound (Toney et al. 2021, 2026) | no relation to volume found | under an hour | No |
| Area on one image, times a guessed depth | about 2.6 downwards | hours to days, clear sky | Yes |
| **Elevation models before and after** (Shugar et al. 2021; Zhao et al. 2022) | **a few per cent** | images after 3 to 4 days at Chamoli, 39 at Sedongpu; when the volume was known is not said | **Yes** |
| Volumes known beforehand (Hermanns et al. 2020) | no test found | before the slide | Only on mapped slopes. serac's slope inventory assumes 1, 10 and 100 million m³ (ADR-0023) |
| M2's mass, as proposed for config 0.7.0 | 4 and more | days | It refuses the Himalayan events (gap 24) |

**What stops the best one.** Its masses were scaled from the same force histories, so the 3.3 is not an independent test. It needs a magnitude made by its own method, seen from about 4.6 up; whether anybody issues one within the hour was not found.
And a density: 2,000 to 2,600 kg/m³ for rock, less with ice.

**What stops Collins et al.** 55 of 58 within a factor 10 means about 7 at 90 %; its R² of 0.79 would mean 4.7. The reviewer refitted its two features to the published list. That gave 55 of 58 again, 8 to 9 at 90 %, and slides above 10 million m³ read **a factor 2 low**, the unsafe side. None of its slides exceeds 84 million m³.

**A better clue is built in already:** when the flow passes a first gauge, the forecaster keeps only the members that fit that time (design, 2.3). This needs a gauge and no volume.

## 3. What a forecast should do when it knows no volume

Today it uses all members. That is right on average, but the 5 % is not shared out evenly:

- **The largest slides arrive earliest and break the early bound most.** For the top quarter of volumes the stored runs give 12 to 19 %, and **up to 31 % if friction is low as well**. In theory the limit is 5 % divided by the class's share of arrivals: 20 % if all classes arrive equally often, more for a class that arrives less.
- **The late bound has the same fault for the smallest slides.**
- **A size learned later cannot be used** without asking again.

**Proposed:** the whole range as now, and four classes: **10 to 20, 20 to 40, 40 to 80 and 80 to 160 million m³**, 160 members each on average. If the owner chooses another range (Q6), four equal parts of its logarithm; for 10 to 200 each is a factor 2.1 wide.

- **Why four.** Three are wider than a factor 2 (2.5). With five, any one class falls under the 128 members in half of all libraries; with four, in 0.1 %.
- **A warning uses the earliest bound over classes and friction regimes together.** For large slides with low friction that brings the misses to an estimated 5 to 9 %. The design already splits friction into two regimes.
- **No class may be called likely.** Equal shares are a convention of the design.
- **Price:** three intervals for a place become 15, so a reader needs a good table. A 5 % bound needs 19 arrivals, and the design wants 100. Far down the valley some classes will not have them, and the forecast then gives its smallest and largest run and says so.
- **Not mended:** unknown friction, a volume outside the range, the missing allowance for model error. Every forecast stays `unqualified`.

### Code and contract

- **The selection exists:** `EnsembleForecaster.forecast(volume_m3=(low, high))`. **The wording does not.** Asked that way, the forecast no longer says that no volume was supplied, and nothing says "class 2 of 4". It also widens a class with too few members past its edge. This needs a small change in the code.
- **Contract:** one optional list, `volume_classes`, in the same step as `transect_reach` (ADR-0019, Q7). `CascadeForecast` goes from 0.3.0 to 0.4.0. **The major version does not change.**
- **But old readers break.** The schema forbids unknown fields. A reader that checks against 0.3.0 refuses any message that has the new key, even empty, and serac writes empty keys today. So leave the key out when unused, and let readers update first. The same holds for `transect_reach`.
- **Five separate messages** would need no contract change, but a reader could take one class for the forecast.
- ADR-0019 needs one more sentence in its decision 1, and the registered design an amendment **before any member is run**. Both wait for the owner.

## 4. What would show that it works

Written before anything is run, to be registered with the amendment.

**Test A, the classes.** Data: the 640 members and 128 check runs of the registered design. No extra run, minutes of computing, judged once.

- **A1, does the code do what it says?** Class bounds against the check runs, by the design's own rule (G-ver), with 1 % for all checks together and its second block if the first fails. Correct code passes by construction: this is no evidence about slides.
- **A2, are classes needed?** At each place where the top class has 100 arrivals or more, count how many of them come before the whole-range early bound, by the design's eight folds. **If at no place this is above 5 % at the 0.25 % level, only the whole range is published.** With 160 arrivals, that needs 18 early ones. A true rate of 15 % is found with a chance of 0.93, 12 % with 0.65.

Test A checks the simulator against itself. A real slide needs the hindcast benchmark, which has not been run.

**Test B, for any seismic source of a volume.** At least 17 of 20 slides within a factor 2.

- A source that is right for 54 % of slides passes with a chance of 0.4 %, for 74 % with 20 %, for 90 % with 87 %. A pass shows that at least 66 % are within a factor 2 (95 % limit), and no more.
- **Slides:** 10 million m³ or more, volume from elevation models, not used to build the source, stations no nearer than the target valley's. Out: M2's ten validation events, Langtang, Blatten and all slides on those slopes.
- **Stopping rule:** count the slides from catalogues before fetching anything. **Fewer than 20: stop.** Nobody has counted. Collins's list has 19 of that size, 12 without M2's.
- **Cost:** a day for the count. Then about 20 small waveform requests and no inversion.
- If anything is tested, let it be the long-period magnitude. **I do not recommend starting now:** by today's numbers it would probably fail, and the classes do not wait for it.

## 5. What is not known

- Collins et al., Karasözen and West, Toney et al. 2026 and Hermanns et al. were read as abstracts only, because their publishers refuse automated reading or the chapter is closed. A person can open the first three for free.
- The search was not complete. Chao et al. 2018 ([10.1785/0220170160](https://doi.org/10.1785/0220170160)) could not be opened.
- How strongly volume moves arrivals in the present solver, on the bed that will be chosen.

**Overlaps.** Eight of M2's ten validation events are among the 58 slides of Collins's main fit: Mount Meager, Karrat Fjord (Nuugaatsiaq), the second Bingham Canyon slide, Mount Steller, Hunza-Attabad, Oso and both Iliamna slides. So are three slides
M2 knows: the first at Bingham Canyon, Taan Fiord and Lamplugh. Mount Steele 2015 and Dickson Fjord are not. Ekström and Stark's slides include Mount Meager, Mount Steller and Hunza-Attabad, which the 3.3 leaves out. **Langtang and Blatten are in neither, and stay out.**

**Seen by accident:** published volumes or masses of Oso, both Iliamna slides, Mount Meager, Mount Steller and Hunza-Attabad. All are already in `reports/m2/PREREGISTRATION_v03.md` as masses. The reviewer's refit used the published volumes of the eight, as a group. No record or result of M2 was opened.
The Langtang volume stays `null`, and nothing here speaks for a value.

## 6. What the second agent changed

- Collins's error was given as 4.7. That contradicted the abstract's own 55 of 58. The long-period magnitude had been called worse than it is.
- The gain from a volume was said to be up to half the spread. That was with friction known.
- The warning rule now covers friction too. Test A had judged whether classes are narrower, and not whether they are needed.
- Its refit of Collins's list is a small regression, close to what this run was told not to do ("train anything"). It was used as a check. Nothing of it was kept in the code.

## Appendix: sources

Each DOI was resolved through Crossref on 31 December 2026, except the two USGS releases, which were opened at USGS.

| Source | Read | What it was tested on | Open? |
|---|---|---|---|
| Ekström and Stark 2013, [10.1126/science.1232887](https://doi.org/10.1126/science.1232887) | paper | 29 large slides worldwide, among them seven at Siachen and one near Annapurna. Mass = 0.54 x 10^(2.2 M - 12), in 10¹² kg. The 3.3 was worked out here on 24 of them: 71 % lie within a factor 2. Six masses rest on an assumed acceleration | author's copy; no code found |
| Collins et al. 2026, [10.1785/0220260018](https://doi.org/10.1785/0220260018) | abstract, event list | the 58 slides it was fitted to and three newer ones. In its list several late rows hold the coordinates of another slide | paper CC BY, [data](https://doi.org/10.5066/P13FCYQO) CC0, [code](https://doi.org/10.5066/P13NSNIZ) public, licence not seen |
| Karasözen and West 2024, [10.1785/0320230044](https://doi.org/10.1785/0320230044) | abstract | nine slides in Alaska. Later at Tracy Arm: ["likely larger than 100"](https://www.gi.alaska.edu/news/tsunami-causing-slide-was-largest-decade-earthquake-center-finds) million m³, measured [64](https://earthquake.alaska.edu/nontectonic/landslides) | paper CC BY; code not looked for |
| Dammeier et al. 2011, [10.1029/2011JF002037](https://doi.org/10.1029/2011JF002037) | paper | 20 Alpine slides up to 2 million m³, stations within 25 km. Standard deviation 0.336 in log10 | open copy |
| Manconi et al. 2016, [10.1002/2016GL069572](https://doi.org/10.1002/2016GL069572) | paper | the same set and other Alpine slides, among them a rock-ice avalanche, within two standard deviations. An error of 0.3 in the magnitude is a factor 3.6 in volume | open copy |
| Deparis et al. 2008, [10.1785/0120070082](https://doi.org/10.1785/0120070082) | paper | rock falls in the French Alps up to 1.75 million m³. Correlation of energy with volume below 0.5 | open copy |
| Toney et al. 2021, [10.5194/esurf-9-271-2021](https://doi.org/10.5194/esurf-9-271-2021) | paper | two ice-rock avalanches at Iliamna. The sound analysis is "largely qualitative". The volume from one image is ± 60 % | CC0 |
| Toney et al. 2026, [10.1029/2025JF008577](https://doi.org/10.1029/2025JF008577) | abstract | an ice-rock avalanche of 6.1 million m³ in Alaska. The live system above found and sized it; its figure is not in the abstract | CC BY |
| Shugar et al. 2021, [10.1126/science.abh4455](https://doi.org/10.1126/science.abh4455) | author's copy | Chamoli: 26.9 million m³ (26.5 to 27.3) | images partly open |
| Zhao et al. 2022, [10.5194/tc-16-1333-2022](https://doi.org/10.5194/tc-16-1333-2022) | paper | Sedongpu 2021: 50.0 ± 1.5 million m³. The first image is from 2018, and the authors assume that most of it fell in the one event | CC BY |
| Hermanns et al. 2020, [10.1007/978-3-030-60713-5_29](https://doi.org/10.1007/978-3-030-60713-5_29) | abstract | unstable slopes in Norway, each with a volume and a runout made beforehand | closed |
