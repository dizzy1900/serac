# Can the detector work within 180 s, and with which design?

Design study for M1 (layer L2), 30 December 2026. Nothing was trained or scored, no waveform was downloaded, and
the unopened test set stayed closed. An AI agent (Claude) wrote it, and no person has reviewed it.

## The answer

1. **Not in High Mountain Asia with today's open live stations.** Of the high ground there (above 3,500 m), 6 % has a
   third live open station within 200 km and 9 % within 300 km. For half of it the third is 900 km away or more, and the
   waves alone need five minutes for that.
2. **Perhaps in Alaska, the Alps and parts of the Caucasus**, for slides of about a million cubic metres or more with three live stations
   within about 230 km, and **only for a first message** ("a large slide, about here"). A message with a force
   and a flood forecast needs all three within about 25 to 85 km. Nobody has shown either.
3. **Recommendation: do not build a detector now.** What is missing is stations, not a cleverer method. First get live data from at least
   three broadband stations within 200 km of one chosen valley, and ask the Alaska Earthquake Center for its detector.
   Section 5 says what would reopen the question.

The 180 s are not proven anywhere in this document. Every time below is arithmetic from distances and speeds, not a measurement.
Nothing here predicts a collapse.

## 1. Why v0 and v2 failed

From the committed records only: `reports/MODEL_CARD_discriminator.md`, `reports/m1/` and `reports/m1/v2/`.

### What was missed

**v0** scored windows cut around a known origin. It missed 1 of 9 slides in High Mountain Asia, and 4 of 7 in the
time-forward test: 1 in Alaska, 1 in the Alps, 2 in western North America. All four were called noise. The records do not name them, nor give
their distance, size or noise. On continuous data it raised 29 alarms in six hours, close to the 36 its 600 s pause
allows, so its hits on live data mean nothing.

**v2** was run on six development groups. At the best setting that kept the false-alarm limits it found two:

| Group (largest slide) | Volume in ESEC, unit not stated | Median distance of the 8 sites | Stands out by (limit 5) | Long over short period (limit 0) | Best allowed setting | Setting with one alarm too many | Decision after the origin |
|---|---|---|---|---|---|---|---|
| Taan Fiord 2015 | 76 million | 15.9° | 12.1 | +0.02 | found | found | 820 s |
| Mount Steller 2005 | 50 million | 16.7° | 14.7 | +0.41 | found | found | 950 s |
| Lamplugh 2016 | 65 million | 16.3° | 9.6 | -0.05 | **missed, by the ratio** | found | 920 s |
| Bingham Canyon 2013 | 30 million | 15.1° | 5.9 | -0.33 | **missed, by the ratio** | found | 980 s |
| Taku River 2020 | 0.6 million | 15.0° | 5.0 | -0.02 | **missed, by the ratio** | found | 1,070 s |
| West Salt Creek 2014 | 55 million | 14.0° | no trigger in time | none | **missed, no signal** | missed | none |

15° is about 1,670 km. ESEC gives no magnitudes. Noise: during the five slides found the short-period level was 4.2 to 4.9 times the noise floor, against 4.5 at
random times. The limit of 5.5 lies just above that, so this check has little room.

**v2's false alarms.** At the second setting, four in 120 days, all after earthquakes: two of M6.3 more than 120° away, whose
early waves came before the mask opened, and an M5.4 and an M5.1 that were 12 to 13 minutes old when the mask
assumes 20. Without the mask there were ten.

### Which cause did what

| Cause | v0 | v2 |
|---|---|---|
| **Too little data** | Yes. Nine positives in the main test. 207 of the 291 ESEC slides it learned from (71 %) have no long-period signal in the catalogue beyond 100 km, where its receivers began, so many "slides" were noise | In part. Six groups cannot fix three thresholds: one group more or less decides the result |
| **Wrong features** | Yes. About 43 % of the gain came from how the spectrum drifts across the window. That depends on where the origin sits, which a live stream does not know | Not mainly. In development, long-period waves without short-period ones kept slides apart from all 40 earthquake streams. The grid for the ratio was too coarse |
| **Wrong stations** | In part. Nothing nearer than 100 km was allowed, and four Langtang receivers with data were not chosen | **Yes, for the time.** Sites 1,000 to 2,200 km away. The fastest wave used (3.9 km/s) needs over four minutes |
| **Wrong decision rule** | Yes. A 600 s window (or 180 s padded with zeros), no test on continuous data | **Yes, for the time.** After the trigger's onset the rule waited another 410 to 670 s: a five-minute search for the peak, then the short-period check |

**So nearer stations alone would not have rescued v2.** Its own rule takes longer than the whole budget. More training
data would not have rescued v0 either, because its features mean nothing on a live stream.

## 2. What physics allows

Numbers: `reports/detector_options/study.json`, made by `scripts/detector_options_study.py` from public station lists and the
age of the newest sample on four open real-time servers (31 December 2026, 04:18 UTC). It is a snapshot, and no detector ran.

### The clock

| Step | Seconds | Where it comes from |
|---|---|---|
| Waves to the **third** station | distance / 3.0 km/s | v0's assumed speed; v2 used 2.7 to 3.9. Fewer than three stations give no location, and v0 needed three, v2 four |
| Enough signal | **60** (40 to 90) | A made-up push of 40 to 90 s through v2's 20-50 s filter shows half its peak after 34 to 42 s and all of it after 50 to 120 s |
| Feed | 15 | Below. Nine in ten live `HHZ` streams were at most 20 s old |
| Polling | 10 | a choice. The Alaska system runs once a minute, which costs up to 60 |
| Computing | 7 | printed for the Taiwan system (Chao et al. 2017) |
| Bus and CAP | 10 | `docs/ARCHITECTURE.md` |
| **First message** | **travel + 102** | |
| Force and forecast | +70 | `docs/ARCHITECTURE.md`, 40 + 30. Neither is met today (gaps 29, 85) |

This gives the farthest third station that still allows 180 s:

| | 40 s of signal | 60 s | 90 s |
|---|---|---|---|
| First message, 3.0 km/s (3.9 km/s) | 294 km (382) | **234 km (304)** | 144 km (187) |
| Message with force and forecast | 84 km (109) | **24 km (31)** | impossible |

**Data latency.** Median age of the newest sample, live streams only: `HHZ` 4 to 8 s, `BHZ` 15 to 17 s, **`LHZ` 154 to 241 s**. The one-sample-a-second channels
that v2 read, and that M2 reads by default, arrive in long packets. **They cannot be used within 180 s**: a live detector has to
filter `HHZ` or `BHZ` itself.

### Each event of the library

"Then" is the open stations listed for that time; whether they had data was not checked. "Now" is the open stations that were live at the snapshot. Time is a first message with
60 s of signal at 3.0 km/s, and "left" is what remains of 180 s. Langtang 2026 and Blatten 2025 were left out as the brief asks. Langtang 2015 fell during the M7.8
Gorkha earthquake.

| Event | Third station then | First message | Left | Third station now | First message | Left |
|---|---|---|---|---|---|---|
| Piz Cengalo 2017 | 30 km | 112 s | **+68** | 62 km | 123 s | **+57** |
| Marmolada 2022 | 42 km | 116 s | +64, but too small | 168 km | 158 s | +22, but too small |
| Flat Creek 2013, 2015 | 65 km | 124 s | **+56** | 79 km | 128 s | **+52** |
| Kolka 2002 | 288 km | 198 s | -18 | 131 km | 146 s | **+34** |
| South Lhonak 2023 | 236 km | 181 s | -1 | 450 km | 252 s | -72 |
| Sedongpu 2017, 2018 | 373 km | 226 s | -46 | 956 km | 421 s | -241 |
| Aru 2016, both | 657 to 659 km | 321 s | -141 | 830 to 832 km | 379 s | -199 |
| Chamoli 2021 | 733 km | 346 s | -166 | 733 km | 346 s | -166 |

- An M6.0's surface waves were passing when Chamoli failed, so a long-period detector was nearly blind there. A dense network up to 100 km away
  did see it ([Cook et al. 2021](https://doi.org/10.1126/science.abj1227)), but its stations are not in the open lists read here.
- Marmolada (70,400 m³) is far below what long-period methods see.
- The Alps are a lower bound: the Swiss and Italian networks' own real-time servers were not asked, and one German station
  list could not be read.
- Only the date is known for Aru, Kolka and Sedongpu 2018. Distances do not need the time.

### How long the source lasts

| Event | Duration | Kind |
|---|---|---|
| Taan Fiord 2015 | 90 s | force history ([Higman et al. 2018](https://doi.org/10.1038/s41598-018-30475-w)) |
| Piz Cengalo 2017 | 335 s | length of the seismic signal in ESEC |
| Flat Creek 2013 and 2015 | 273 and 315 s | the same |
| Marmolada 2022 | at least 92 s | 2.3 km of runout at its greatest speed, 25 m/s |
| Flat Creek, as a check | at least 220 s | 11 km at 50 m/s |
| Aru, Chamoli, Kolka, Sedongpu, South Lhonak | not found | no duration in the event records |

The signal lengths hold waves and later debris, so they overstate the source. **The 60 s of signal that a first message
can wait for may not hold the whole slide**: Taan Fiord pushed for 90 s, and Flat Creek moved for 220 s or more. Such a message can say that something large
has started, not how large it became.

### Where it is possible

Share of high ground whose third station is near enough:

| Region (height, grid points) | Live stations | Median third live station | Within 100 km | 200 km | 300 km |
|---|---|---|---|---|---|
| High Mountain Asia (above 3,500 m, 249) | 55 | **899 km** | 1 % | 6 % | 9 % |
| Alaska and Yukon (above 1,000 m, 78) | 329 | 142 km | 36 % | 67 % | 87 % |
| Alps (above 1,500 m, 34) | 373 | 86 km | 56 % | 88 % | 100 % |
| Caucasus (above 1,500 m, 37) | 51 | 159 km | 16 % | 76 % | 95 % |

In High Mountain Asia even the **nearest** live station is 640 km away in the median, and one station cannot say where a slide is.
Counting every open station in the lists, live or not, the region reaches 9 % within 200 km and 17 % within 300 km.

**Size.** In the ESEC catalogue (rock, ice and debris avalanches with a volume), long-period waves were noted 300 km away for 25 of 29 slides
of 10 million or more, 19 of 32 of 1 to 10 million, 8 of 38 of 0.1 to 1 million and none of 25 smaller ones. ESEC lists
slides that somebody saw, so the real shares are lower. The Taiwan system asks for more than 1 million m³. The Alaska authors print "well below
1 Mm³", but only with good coverage.

### A realistic budget otherwise

| Where | First message | Why |
|---|---|---|
| Three live stations within 230 km | 3 to 4 min | the arithmetic allows 180 s, but the best system in use looks back over 180 s of data once a minute |
| High Mountain Asia, open stations | **about 7 min** in the middle, 3.5 to 9.5 min for most places | third station at 336 to 1,374 km (10th to 90th percentile) |
| With force and forecast | at least 70 s more | if M2 and M4 worked, which they do not |

Seven minutes can still be worth having: the record of Chamoli quotes a warning time of about 14 minutes at 19.7 km. The 180 s come from serac's own
brief. **Whether a slower message is useful in a given valley is a question about people there, not about physics.**

## 3. What others achieve

All DOIs were resolved through Crossref in this session. "Not printed" means not in the part read. **The full texts of three key papers (Alaska 2024, 2025
and 2026) and of the Alpine catalogue were refused by their publishers, so for them only abstracts and the authors' own web pages were read.**

| Work | Read | Detection | False alarms | Delay | Can serac use it? |
|---|---|---|---|---|---|
| Alaska Earthquake Center, long-period grid search ([2024](https://doi.org/10.1785/0320230044)) | abstract, [EarthScope](https://www.earthscope.org/news/sensing-potentially-tsunamigenic-alaskan-landslides-resulting-from-retreating-glaciers/) and [AEC](https://earthquake.alaska.edu/new-detection-method-aims-warn-landslide-tsunamis) pages | tuned on 9 slides; 7 found live in summer 2023, all confirmed by images. Misses not printed | not printed | looks at the last 180 s every minute; "as little as three minutes" | Article CC BY. No public code was found: ask |
| The same in use ([2025](https://doi.org/10.1029/2025gl115911), [2026](https://doi.org/10.1029/2025jf008577)) | abstracts | 3 slides of 0.5 to 2.3 million m³; a 6.1 million m³ rock-ice avalanche | not printed | "near real-time" | CC BY |
| Taiwan, continuous single-force inversion ([Chao et al. 2017](https://doi.org/10.1038/srep43510)) | full | offline 40 events in one typhoon, 2 of them given the wrong source type; online 1 in another. Misses not printed | no rate. Online, one offshore earthquake was taken for a slide until relocation removed it | **about 6 min**, set by a 5-minute window; computing 7 s | Method, CC BY. Needs volume above 1 million m³, gap below 180°, signal 5 times the noise |
| The same, proposed for Tibet ([Chao and Huang 2025](https://doi.org/10.64862/ajeg.2025.2sp.96.233)) | full, 4 pages | not printed; "large location error" for a 200 million m³ slide | not printed | not printed | A plan by others for serac's own region, on EarthScope data |
| Italy, earthquake picker plus two magnitudes ([Manconi et al. 2016](https://doi.org/10.1002/2016gl069572)) | full | 1 slide, 1 earthquake, played back | not tested | three stations 5 s after the event, eight after 20 s; "few tens of seconds" of processing expected | Idea only |
| Switzerland, hidden Markov models ([Dammeier et al. 2016](https://doi.org/10.1002/2015jf003647)) | full | 16 and 19 of 21 known slides at two stations | **about 1 a day; about 1 a month after removing catalogued earthquakes** | not printed; offline | Idea only |
| Switzerland, random forest near one slope ([Wenner et al. 2021](https://doi.org/10.5194/nhess-21-339-2021)) | full | 176 days, 4 slope failures: 8 events called failures, of which 1 was a rock failure and 2 snow avalanches | the other 5 were earthquakes, all removed with a station 131 km away | 1 min for a 60 s window | Method, CC BY |
| Eastern Alps ([Fuchs et al. 2018](https://doi.org/10.5194/esurf-6-955-2018)) | full | all 19 chosen slides | "did not check" | offline | Method, CC BY |
| Alps, 440 stations ([Groult et al. 2026](https://doi.org/10.1029/2024jf008208)) | abstract | true positive rate up to 88 %; 6 of 7 known slides located | not in the abstract | offline | CC BY-NC-ND: read, do not adapt |
| Pacific Northwest, neural network QuakeXNet ([Kharita et al. 2026](https://doi.org/10.26443/seismica.v5i1.2068)) | [preprint](https://arxiv.org/abs/2510.23795) | accuracy over 92 % on chosen windows | no rate on continuous data | 100 s windows | Code MIT; ships in SeisBench, GPL-3.0. **Trained on ESEC** (below) |
| Japan, sparse surface-wave detector ([Okuwaki et al. 2021](https://doi.org/10.1093/gji/ggab129)) | abstract, parts of the preprint | several slides in one typhoon, one of 1.2 to 1.5 million m³ | not found | offline; signals up to 3,000 km | Method |

**Three things follow.**

- **Nobody prints a detector that works live within 180 s with its misses and false alarms counted.** The best two take about 3 and 6 minutes.
- **Low false-alarm rates lean on an earthquake catalogue.** That catalogue is late: for 15 recent M5+ earthquakes in Asia and Alaska
  that the USGS national centre reported, the oldest solution still listed came after 983 s in the median. For four that the Alaska centre reported it was about a minute.
- **QuakeXNet must not be used on serac's test set.** Its third version learned from 1,866 ESEC waveforms, and serac's test slides come from ESEC. The paper does not list which.

Licences to watch: GPL-3.0 code (SeisBench) cannot be copied into serac, which is Apache-2.0. Running it as a separate program is a question for the owner.

## 4. The designs

Work is in weeks for one person who knows the field. These are guesses.

| | A. Long-period array detector, force check behind it | B. Trigger on single-force waveforms | C. Pre-trained short-period classifier | D. An agency's alerts | E. No detector now |
|---|---|---|---|---|---|
| **What it is** | The Alaska idea: 10 to 50 s waves from `HHZ`/`BHZ` within 230 km on a grid, then "does one force fit better than an earthquake?" | The Taiwan idea: invert for a force every few seconds, everywhere | QuakeXNet or similar at each station, then agreement between stations | Read USGS or GEOFON and react to a "landslide" | Get stations and permissions first |
| **Expected delay** | 3 to 4 min with three near stations; about 7 min in High Mountain Asia | about 6 min as run in Taiwan | about 100 to 150 s of data alone | **USGS: hours to years.** Of 9 slides since 2014, the quickest solution still listed came after 1.5 h (as "other event"), the quickest called a landslide after 1.5 days | none |
| **False alarms** | unknown. v2's in-sample figure at far stations: 4 in 120 days with the mask, 10 without | unknown; no rate in print | about 1 a day without an earthquake catalogue | nearly none, but it names earthquakes: a Taiwan slide of 2025 was first listed as one | none |
| **Data needed** | 3 live stations within 230 km; 120 days of nearby background; development slides recorded near | the same, plus a gap below 180° and sound Green's functions, which **M2 does not have** (gap 82) | training slides outside the test set; stations within 150 km | none | station agreements |
| **Work** | 6 to 10 weeks, less if Alaska shares its code | 10 or more, after M2 is repaired | 4 to 6 | 1 | days, plus waiting |
| **First sign that it fails** | fewer than 3 of the needed stations send data under 20 s old on 95 % of 30 days | a force fits ordinary earthquakes as well as slides | it raises more than 3 alarms in the first 30 background days | already visible: ComCat's time stamps | nobody grants a feed within six months |

- **A is the best design, once stations exist.** It and B are the only ones with a live record, and A is the faster. v2's development data support its idea:
  the quiet-at-short-period check removed every earthquake stream. It must drop what made v2 slow, which is far sites, `LHZ` channels, the five-minute peak search and the mask.
- **B is best used as A's second step.** On its own it needs what M2 cannot give today.
- **C is the fastest and the most likely to cry wolf.** It sees small rockfalls within 150 km, not the large slides serac is about.
- **D does not work as a warning.** It is worth a week only to name events afterwards. GEOFON's delays were not measured, and solutions
  that an agency has deleted do not show, so an earlier automatic one may have existed.

## 5. Recommendation

**Choose E now.** No ADR comes with it, because no design is recommended for building. A third detector for High Mountain Asia on today's open stations
would miss 180 s on more than 90 % of the high ground whatever its method, and would repeat v2 with a different threshold.

**What the owner should do, in this order:**

1. **Name one valley and ask for its stations.** Three broadband stations within 200 km, sending `HHZ` or `BHZ` live, with written permission.
   Three open stations nearest to Sedongpu are listed but were not live. Whether the agencies of Nepal, India and China would share others was not asked. Compare the distances with the script above before anything else.
2. **Write to the Alaska Earthquake Center** for its detector, its false-alarm count and its licence, and to the authors of the plan for Tibet. Joining
   them may be better than a serac detector.
3. **Split the target.** A first message within 180 s where stations allow it, and a separate and longer target for the message with a
   forecast. `docs/ARCHITECTURE.md` gives travel and transport 20 s together, which fits only stations within about 15 km.
4. **Leave the test set closed.**

**What reopens the question.** All of: three such stations at one valley; data under 20 s old on at least 95 % of 30 days; permission
in writing; and a person who knows seismology to review the plan. Then design A, with an ADR and a new registration.

### What that registration must fix before any training

**Rules.** Bands, station choice, grid and decision rule. The decision time counted from the catalogued origin to the last sample used, with the search window and the
measured feed delay included. At most 0.10 false alarms a day at 95 % confidence, which takes 30 days without one, on
background from the same stations. Earthquakes scored **without** a catalogue mask, because none exists in time. A stop rule like v2's. A failure
if fewer than 90 % of detections come within the target.

**Data.** Slides recorded within 230 km, chosen by size and coverage and **not** by having been seen at long period, as v2's main test group (23) was. The second (16, chosen by volume) fits better. Development slides only from v2's six development groups or from outside the
split. Whether enough exist is unknown, and is the first thing to count.

**How the test set stays closed:**

- v2's split, its 23 and 16 test groups and its rule of one scoring stand unchanged. No test waveform is fetched before a seal is committed.
- **No model that learned from ESEC may be scored on it**, QuakeXNet's third version included, unless its authors' list shows no overlap.
- Those groups were picked for far stations. Whether they can test a near-station detector may be checked from station lists alone, and only after the registration
  says how. This study did not check it.
- Langtang 2026 and Blatten 2025 are used for nothing: not for tuning, not for choosing stations, not as proof. If the chosen valley is Langtang's, its stations are chosen by distance and permission.

## 6. What was not done or not verified

- No detector was run. The 60 s of signal, the speeds and the 230 km rest on arithmetic and a synthetic pulse.
- Feed ages are one moment on four servers, read without receiving any record. serac itself has never read a live stream (gap 58).
- Only distance was looked at. Three stations on one side of a slide locate it badly, and that was not counted.
- Station lists say what should exist, not what works. The grid takes the high ground of four boxes, not the places where slides happen.
- The model card, which this study had to read, prints v0's Langtang result. It was not used, and no other result on Langtang or Blatten was opened.
