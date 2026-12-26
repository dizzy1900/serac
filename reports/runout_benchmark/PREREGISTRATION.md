# Pre-registration: hindcast benchmark for the M4 runout model

Registered 2026-12-24 on branch `feat/m4-hindcast-benchmark`, on top of commit `0f49373`.
The registration is the commit that adds this file. Its numbers are repeated in
`protocol.json`, and `tests/unit/test_runout_benchmark_preregistration.py` pins that file's
hash, so a silent edit fails the test suite.

**Status: a protocol only. No runout model, of any version, has been run on any benchmark
event.** Nothing in this file is a result. The solver the benchmark needs does not yet pass
its own preconditions (section 12).

Numbers in this file are of three kinds, and each is marked:

- a **published observation**, followed by a source key in square brackets that resolves in
  section 17 to a URL and the sha256 of the bytes fetched on 2026-12-24;
- **[M]**, measured from downloaded open files by the evidence pass, not a published figure;
- **(design)**, a choice made by this protocol. A design number is not evidence of anything.

## 1. Why this benchmark exists

M4 has been compared with one event, Langtang 2026, and the low friction that the literature
proposes for that event was fitted to that event's arrival times. Agreement with Langtang
therefore shows nothing. The question here is narrower and can fail:

> With every choice fixed in advance, does M4 predict the reach, footprint, depth and arrival
> times of events that had no part in setting its friction, better than a ruler and a scaling
> law do, and are its stated intervals honest?

## 2. What the authors already know (disclosures)

A blind test is only as blind as the people who set it up. These are the leaks.

1. **Langtang arrivals are known.** The event record holds a sourced arrival interval at four
   transects, and `reports/runout_range/REPORT.md` (branch `integrate/evidence-and-runout-study`)
   compares 60 low-friction members with them. This protocol's author has read that report.
   Langtang is therefore never a blind test here (section 15).
2. **Fitted friction is published for most benchmark events**, and the author has read the
   values gathered by the evidence pass: Chamoli (r.avaflow and RAMMS), Blatten (SHALTOP and
   MPM), Piz Cengalo-Bondo (RAMMS and r.avaflow), Aru (seismic inversion), Sedongpu 2018
   (RAMMS, PFC3D). None of these values is used anywhere in this protocol. The friction box
   and hyperpriors in section 6 are round-number bounds wide enough to contain every one of
   them, so they favour none.
3. **The range study's "proposed prior" is not used.** Its ranges came from two Langtang
   preprints that fitted this event's timing.
4. **One code path has touched Langtang with a corrected flux** (the range study's compiled
   kernel). No code path has touched any benchmark event. `reports/e2e/chamoli-2021.md` shows
   the Chamoli replay stopping at detection; M4 was never reached.
5. **The observation table in section 7 was transcribed from the evidence pass.** The author
   re-read twenty of its figures in the fetched texts (Chamoli volume and five clock times;
   Blatten volume, three phase times, run-up and deposit thickness; Bondo rock volume, reach,
   stopping time and sensor times; Aru volumes and areas; Flat Creek run-up and fan area; the
   Kolka reach and timing table). The rest are taken on the evidence pass's word until step 3
   of section 14 re-extracts every one with a page quote.

## 3. Events and their roles

The unit of independence is the **site**, not the event: twin events at one site share bed,
mapping team and process. Six sites take part. Each is held out once while the other five
inform the friction prior ("leave one site out").

| Site | Event(s) | Class | Role | Primary endpoint |
|---|---|---|---|---|
| CHA | Chamoli, 7 Feb 2021 | bedrock rock-ice avalanche, becomes a debris flow | held out in turn; calibrates the other five | arrival at transect T3 |
| BLA | Blatten, 28 May 2025 | rock-ice avalanche, stops in the valley | same | down-valley reach |
| BON | Piz Cengalo-Bondo, 23 Aug 2017 | rock avalanche with glacier ice, then debris flows | same | rock-avalanche reach |
| KOL | Kolka-Karmadon, 20 Sep 2002 | rock-ice failure that mobilised a glacier | same | reach |
| ARU | Aru-1, 17 Jul 2016 | low-angle glacier detachment | same | deposit area on land |
| FLA | Flat Creek, 2015 (and 2013) | low-angle glacier detachment | same | fan area, 2015 |

Events outside the six:

| Event | Role | Why |
|---|---|---|
| Langtang 2026 | **Target. Never calibrates. Scored last, as a consistency check that is not blind.** | Timing known; published friction fitted to it (section 15) |
| Aru-2, 21 Sep 2016 | Shakedown only: the first real event the harness runs, to find plumbing faults. Never scored, never in a likelihood | Two flows about six hours apart, so one release is not what happened; same site as Aru-1 [kaab2018] |
| Sedongpu 2018 | Excluded | Release volume differs by more than ten times between sources (8.5 against 130 million m3) and the accounts describe different processes [gao2026sed, kaabgirod2023]. The open 10 m terrain states no licence |
| Sedongpu 2017 | Excluded | No measured target beyond "it dammed the river" [kaab2021] |
| Marmolada 2022 | Excluded | 70,400 m3 from about 70 x 90 m [francese2025]: two by three cells at 30 m |
| South Lhonak 2023 | Excluded from M4. Stays the negative control for detection | A lake outburst. M4 has no lake and no breach |
| Langtang 2015 | Excluded | No evidence gathered for it |

Two of the six sites, Piz Cengalo-Bondo and Flat Creek, are **not in the event library**. They
enter the benchmark only after `domain-modeller` adds records with fetched citations under
the library's own rules.

Class matters. Aru and Flat Creek are glacier detachments on soft beds. serac's stated scope
is bedrock and hanging-glacier failure. They are kept because four sites cannot support a
population estimate at all, and because a forecast system will not always know the class in
the first minutes. The price is stated in section 11, and every result is also reported
within class.

Because the Aru-2 shakedown exposes how the model behaves on the Aru bed, the Aru-1 result is
less blind than the other five and is labelled so wherever it appears.

## 4. Terrain, and where it postdates the event

A terrain model made after the event contains the scar, the deposit and the channel the flow
cut. Using it does three things at once: it removes the released mass from the slope, it
puts an obstacle where the flow stopped, and it steers the model down the path the event
took. The third favours the model and the second can go either way, so the error has no
known sign. **No benchmark run may use terrain acquired after its event.**

| Site | Terrain to use | Acquired | Postdating traps |
|---|---|---|---|
| CHA | 2 m stereo composite of Aug-Oct 2015, as the `ch_elev` corridor grid inside the r.avaflow package [ravaflow]; 20 m cells (design) | about 5 years 4 months before | The 10-11 Feb 2021 composite and its difference raster [zen4558692] are observations, never inputs. An ice avalanche in Sep-Oct 2016 filled Ronti Gad after the terrain was flown; such deposits went within about 3 years [vwdv], so the bed is close to, not equal to, the 2015 surface |
| BLA | The published 8 m base grid `z.d` with its release grid `m.d` [zen21511788] | swissALTI3D "2024" edition; flight date not found | About 3.5 million m3 of rock fell onto the glacier before 23 May 2025 and is not in the 2024 surface. The 23 and 29 May 2025 surveys are not redistributable. Whether `z.d` includes that rockfall is not known |
| BON | Copernicus GLO-30 | 2011-2015 per the provider [copdem] | **The open swissALTI3D tiles for this valley are 2019 and 2023 [alti-bondasca], both after the event: not to be used.** A rock avalanche in December 2011 changed the path and may or may not be in GLO-30 |
| KOL | NASADEM (SRTM, February 2000) | about 2.6 years before | **GLO-30 (2011-2015) is nine or more years after the event: the glacier is gone and the Karmadon deposit is in it.** NASADEM is the only open surface from before. Ice and debris that loaded the glacier between 2000 and September 2002 are missing |
| ARU | Copernicus GLO-30 | 2011-2015, one to five years before | Pre-event, but the glacier was surging, so the release surface differs from July 2016 |
| FLA | 2013 event: USGS Alaska 5 m IFSAR, reported as Aug-Sep 2012 (unverified, see below). 2015 event: ArcticDEM 2 m strip of 2015-05-22 [arcticdem-flat]. 20 m cells (design) | about 1 year and 10 weeks before | **GLO-30's 2011-2015 window straddles both events, so it is not to be used.** The 2013 deposit is part of the 2015 bed, which is why each event has its own surface. A smaller flow ran 10 km on 18-25 Jul 2015, after the last strip [jacquemart2020] |
| Langtang | Copernicus GLO-30 | 2011-2015, eleven or more years before | Any terrain from after 26 August 2026 is barred |

What stale terrain does to the test. Every surface above is ten weeks to eleven years older than
its event and none shows the bed on the day. A miss can then be the terrain's fault, and
this protocol has no way to separate the two. A pass is still a pass of the thing serac
would operate: a forecast on old terrain. A failure is a failure of model and terrain
together and is reported that way. At 30 m the Bondasca gorge is about one cell wide, and
the Bhote Koshi gorge one or two.

Not yet checked. The ArcticDEM and swissALTI3D dates above are catalogue listings re-queried
for this protocol. No terrain for Bondo, Aru or Flat Creek has been downloaded, Kolka's two
surfaces were only compared over boxes placed by eye, and whether a strip covers a whole path
is unknown. The IFSAR date is the evidence pass's
report: this protocol's own catalogue query matched nothing, so it is unverified. If it
cannot be confirmed at the observation freeze, the 2013 event uses the ArcticDEM strip of
2013-03-28 if it covers the path and that of 2011-10-21 if not [arcticdem-flat], and is
dropped if neither does; it is the auxiliary twin and no rule depends on it.

Two further rules. The Chamoli composite is height above the ellipsoid and is never mixed
with GLO-30. The `ch_elev` grid is a corridor with 82% of its cells empty [M]; if more than
5% of predictive weight touches its edge, the event is rerun for every member on a wider
surface (the full 2015 composite, which needs a download above this session's 600 MB cap, or
GLO-30).

Licences still open: the r.avaflow package states none and DataCite lists it as restricted
although it downloads openly; swissALTI3D is marked proprietary in its catalogue. Until the
owners answer, these files are used locally, ledgered with the licence recorded as unstated,
and never committed.

## 5. Inputs allowed at forecast time

A hindcast is a test only if it uses what a forecast could have had.

**Allowed:** terrain acquired before the event; the outline of the source area; a release
volume distribution (below); the ice share as a single published value; the erodible-bed rule
M4 already uses for Langtang (a parametric mantle of at most 5 m, tapered on steep ground),
applied unchanged; the positions of the scoring transects, which are places and not
outcomes. The profile line supplied with the Chamoli package is used to measure chainage when
scoring, and never as a model input.

**Barred:** terrain, imagery or difference rasters from after the event; deposit maps,
trimlines, flow lines; any observed time, speed or depth; friction or erosion values
published for that event; the outputs of anyone's simulation of that event; a model domain
cut to the path the event took.

**Release geometry.** Where an open thickness grid exists (Chamoli `ch_hrelease`, Blatten
`m.d`) it is used, scaled to the sampled volume. Blatten's grid is slope-normal thickness: it
integrates to 9.358 million m3 after slope correction and to 7.92 million m3 if misread as
vertical depth [M]. Elsewhere the release is the source outline with uniform thickness.
The mass is released at rest.

**Kolka's source is fixed now:** the run starts with the whole mobilised mass on the glacier,
100 to 137 million m3 [huggel2005, kaab2021, drobyshev2006], not with the 18.5 to 27 million
m3 that fell first [huggel2005]. M4's bed-erosion rule cannot pick up a glacier, and a
seismic mass estimate would see the whole moving mass. This tests propagation and says
nothing about entrainment.

**Volume comes in two tiers,** both computed from the same runs by reweighting:

- **Tier A (primary):** the published volume with its published uncertainty. It asks whether
  the model is right given a good release.
- **Tier F:** log-normal about the published value with a factor of 3 at 90% (design). It
  stands in for a seismic mass estimate serac does not yet have: M2 has produced no validated
  mass for any event. It is kinder than operations, because it is centred on the truth and
  assumes the right slope was identified.

## 6. The model under test, and its priors

The model is whatever `serac-swe-voellmy` version passes section 12, with one friction pair
per site, constant along the path. If the corrected solver adds a rheology or a parameter,
that is an amendment (section 16) made before the freeze.

### 6.1 Design distribution

Every event is run at the **same** parameter points, drawn once (scrambled Sobol sequence,
seed 20261224):

| Parameter | Range | Sampling | Basis |
|---|---|---|---|
| `mu` | 0.001 to 0.7 | log-uniform | (design) bounds, from near-frictionless to about tan 35 degrees |
| `xi` | 100 to 10,000 m/s2 | log-uniform | (design) a decade either side of 1,000 |
| entrainment coefficient | zero for a quarter of members, else 1e-4 to 3e-2 log-uniform | | range of `reports/runout/ENSEMBLE_FROZEN.md` |
| volume factor | 0.25 to 4 times the published volume | log-uniform | (design) wide enough for both tiers |

Critical shear stays at 500 Pa. The ice share is not sampled: in a single-phase solver it
only changes density.

### 6.2 Friction: a population of sites

Each site has its own `ln mu` and `ln xi`. Across sites each is drawn from a Student-t
distribution with 4 degrees of freedom, truncated to the box, with unknown centre and
spread. Priors on those (all design): centre uniform over the box; spread half-normal with
scale 1.5 for `ln mu` and 1.0 for `ln xi`, about a quarter of the box width, so the
population is free to span the box. The two are treated as independent. Twin events at one
site share one pair.

These hyperpriors are weak on purpose and will matter, because five sites cannot pin down a
spread. Results are therefore also reported with both scales halved and doubled, and with
pooling within class only.

### 6.3 Entrainment and volume

The entrainment coefficient is a nuisance parameter with the fixed prior of 6.1, not learned
across sites: five sites cannot support a third population. Results are reported with and
without the zero-entrainment members. Volume follows the tiers of section 5.

### 6.4 Solver and structural error

A single friction pair cannot fit every observable of a real event, and the numerics are not
exact. Each predicted quantity is therefore blurred by a log-normal error before it meets an
observation, with standard deviation in natural-log units (all design, fixed before any
run):

| Quantity | Floor | Reasoning |
|---|---|---|
| reach | 0.10 | |
| arrival time | 0.20 | release at rest; no separate fluid front |
| area | 0.20 | |
| deposit thickness | 0.35 | no bulking, no melt |
| run-up | 0.35 | solver v0.3.0 gives 49 m of run-up on 60 m cells where 15 m cells give 71 m [solver-v030] |

To each floor is added, in quadrature, the measured resolution error of that event: the
root-mean-square of ln(coarse/fine) over the 12 members rerun at half the cell size. The
floors cannot be lowered after results are seen.

### 6.5 Inference

For each site, each member gets a likelihood: the probability of that site's primary
endpoint, and of at most one named secondary endpoint from each other family (section 7),
under the member's prediction blurred as in 6.4. A further 64 members per site are then
drawn around that site's own best-fitting region, so the likelihood is not carried by two or
three points: a normal distribution in (`ln mu`, `ln xi`) fitted to the likelihood-weighted
first 128, its covariance multiplied by 4, truncated to the box, with the other parameters
drawn as in 6.1. All 192 are then weighted as one mixture.

For a held-out site, the population's centre and spread are inferred from the other five
sites on a fixed grid of 40 x 30 x 30 x 20 points (design), with no random numbers. The held-out site's forecast is its **first
128 members only**, which were run before its observations were used for anything,
reweighted by the population forecast and the volume tier. Nothing about the held-out site's
observations enters its own forecast.

## 7. Observations, with their uncertainty

Uncertainty is part of the observation. Where a source states none, the assumption used is
marked (design). "L" marks the secondary endpoint allowed into that site's likelihood.

**CHA, Chamoli.** Release 26.9 million m3, 95% interval 26.5 to 27.3, about 80% rock
[shugar]; the open release grid integrates to 26.97 million m3 [M].

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Onset | 04:51:13 to 04:51:21 UTC [shugar]; 04:51:10 [tiwari] | uniform 04:51:10 to 04:51:21 | time zero |
| T3: Rishiganga project and Dhauliganga confluence, between sections P1 and P2, profile chainage 16.0 to 19.1 km [M] | 04:57 UTC [tiwari] | printed to the minute: uniform plus or minus 60 s (design); position uniform over the chainage span | **primary** |
| T2: Ronti Gad-Rishiganga confluence, "11 km from source" | 04:54 UTC [tiwari] | same; position plus or minus 1 km (design) | secondary |
| T4: Tapovan dam, first wave, chainage 26.5 to 28.9 km [M] | 05:07 UTC; the paper's own range is 15 to 17 min [tiwari] | same | secondary |
| Section speeds | 57-60, about 25, about 16, about 12 m/s at P0, P1, P3, P4 [shugar] | none stated | descriptive |
| Trimlines, 117 lines, 50.9 km, chainage 3.1 to 40.8 km [M] | inside or outside | two cells either side | secondary (footprint) |
| Run-up and superelevation | about 120 m, about 220 m, up to about 130 m [shugar] | none stated; the 220 m includes airborne material | descriptive |

Scoring stops at T4. Below Tapovan the published fit itself needed friction of 1 degree, a
forced stop and a restart hydrograph [ravaflow]; a single-phase, single-friction model is
not expected to follow it. Tiwari's times are not fully self-consistent (11 km in the printed
170 s is about 65 m/s against the paper's 55 m/s), and a second paper gives about 27 min
from the confluence to Tapovan against Tiwari's 10 [bhardwaj2022]. T3 is primary because its
place is the least ambiguous.

**BLA, Blatten.** Release about 9.3 million m3, about 3.0 of it ice [kang]. No uncertainty is
stated; plus or minus 10% is used (design). A second paper, read only as an abstract, gives
8.3 million m3; it is not used.

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Down-valley reach along the Lonza | measured from the open boundary polygon (2.80 km2) [M] by the harness, before any run | two cells | **primary** |
| Footprint | the same polygon, source and path included | boundary band of two cells | secondary, L (as its area) |
| Deposit thickness | open 5 m raster: up to 34.2 m, 9.33 million m3, 1.44 km2 [M]; "up to 34 m" [kang] | the larger of 1 m and 20% (design) | secondary |
| Run-up on the Weissenried slope | more than 200 m [kang] | a lower bound: scored as "exceeds 200 m" | descriptive until gate G9 holds |
| Gorge entry, counterslope impact, second run-up | 51, 70 and 92 s after onset [kang] | none stated; plus or minus 10 s (design) | secondary, L (the 70 s impact) |

**BON, Piz Cengalo-Bondo.** Rock release 3.15 to 3.27 million m3, with roughly 0.6 million
m3 of glacier ice taken up [mergili2020].

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Rock-avalanche reach | 3.2 to 3.4 km [mergili2020, walter-abs] | uniform over the interval | **primary** |
| Time to rest | at rest about 60 s after release by one report; seismic signal ended at 90 s [mergili2020] | uniform 60 to 90 s | secondary, L |
| First surge at the Pra sensor | 210 to 300 s after release; sources differ on what the time is counted from [mergili2020] | uniform over the interval | secondary |
| First surge at Bondo | 09:42 to 09:48 local, 630 to 1,020 s [mergili2020] | uniform over the interval | descriptive |

The debris flow began about 30 s after the avalanche stopped and only a few per cent of it
reached Bondo in the first surge. That is a second process. The arrivals at Pra and Bondo
test it only loosely.

**KOL, Kolka-Karmadon.**

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Reach, headwall to the Genaldon gorge entrance | 18 km [haeberli2004], 19 km [kaab2021], 19.5 km [drobyshev2006] | uniform 18 to 19.5 km | **primary** |
| Duration of the strong phase | 385 s [drobyshev2006] | plus or minus 30 s, the spread between that paper's computed and seismogram times | secondary, L |
| Superelevation | up to 200 m, and 250 m at the main bend [huggel2005] | none stated | descriptive |

Drobyshev's timing table is a reconstruction fitted to one seismogram, not arrivals at
places, and the two main sources differ on onset by 30 s. No arrival is scored. Chainage is
counted from the headwall, although the modelled release starts on the glacier.

**ARU, Aru-1.** Release 68 plus or minus 2 million m3 [kaab2018].

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Deposit area on land | 8 to 9 km2 [kaab2018]; 9.4 km2 [tian2016] | uniform 8 to 9.4 km2 | **primary** |
| Reaches Aru Co | yes; 8.2 km total, 0.8 km drop [kaab2018] | none | secondary |
| Duration | 2 to 3 min seismic [kaab2018]; 4 to 5 min eyewitness [tian2016] | uniform 120 to 300 s | secondary, L |
| Margin thickness | 3 m rising to 13 m [tian2016] | none stated | descriptive |

The lake is an absorbing boundary: what enters it leaves the model. Area on land is primary
because "reached the lake" cannot penalise a model that is too mobile.

**FLA, Flat Creek.** Releases 6.8 to 11.2 (2013) and 17.6 to 20.1 (2015) million m3
[jacquemart2020].

| Endpoint | Observed | Uncertainty used | Role |
|---|---|---|---|
| Area of debris on the fan, 2015 | 8 km2 [jacquemart2020] | none stated; plus or minus 20% (design) until a blind outline replaces it | **primary** |
| Reaches the White River, 2013 and 2015 | yes, 11 and 12 km [jacquemart2020] | none | secondary |
| Run-up on West Hill | 76 m on average, both events [jacquemart2020] | none stated | descriptive until gate G9 holds |
| Mean speed | about 30 m/s from seismic duration [jacquemart2020] | none stated | secondary, L |

Outlines for Bondo, Kolka, Aru and Flat Creek exist only as figures. They are to be digitised
from open Landsat and Sentinel-2 scenes by someone with no access to model output, and
committed before any run. A digitised outline then replaces the published scalar for that
site's footprint; it does not change which endpoint is primary.

## 8. Scores

All scores are proper: a forecaster does best by stating what it believes.

**Scalars (reach, area, time).** The continuous ranked probability score, computed on the
natural log of the quantity so that sites of different size can be averaged, and restricted
to a window from 0.2 to 5 times the observed value (design). The window is what lets a member
that never arrives, or never stops, be scored without an infinity: it simply never crosses.
The forecast is the weighted members blurred as in 6.4.

**Observational uncertainty.** An observation given as an interval is treated as uniform over
it, and one with a stated error as normal; the score is averaged over that distribution.
The probability the forecast gives to the observed interval is reported beside it.

**Footprint.** For each cell, the squared difference between the forecast probability of
inundation and the mapped outline, summed as an area (km2). Cells within two cells of the
mapped boundary count as uncertain observations with a linear ramp. For Chamoli, which has
trimlines and no polygon, the same score is taken on pairs of points two cells inside and
two cells outside each trimline, sampled every 100 m.

**Depth.** The ranked probability score per cell of final thickness against the Blatten
deposit raster, averaged over the union of observed and forecast deposit. Elsewhere, scalars.

**Skill** is one minus the model's score over a baseline's. **Calibration** is whether the
whole observed interval of a primary endpoint falls outside the forecast's central 90%
interval.

Definitions fixed now: a cell is wet at 0.5 m (repeated at 0.1 and 1.0 m as a sensitivity);
arrival is the first wet moment anywhere on the transect, counted from release; reach is the
furthest chainage that was ever wet.

## 9. Baselines the model must beat

| | Baseline | For | Source of its numbers |
|---|---|---|---|
| B1 | Energy line with a published volume law: the line falls from the top of the release at slope `V^-0.0774` (V in m3) until it meets the path | reach | Lucas et al. 2014, as quoted in [kang]; the original was not obtained |
| B2 | Energy line refitted: ln(H/L) regressed on ln(V) over the other five sites, with a Student-t forecast | reach | the benchmark's own observations |
| B3 | Area scaling: planimetric area `20 V^(2/3)`, cross-section `0.2 V^(2/3)`, filled down the path from the release | area, footprint | [griswold2008], rock-avalanche coefficients |
| B4 | Sliding block on the B2 energy line: speed from the height of the line above the ground | arrival | the method of [huggel2005] for Kolka |
| B5 | Mean front speed of the other five sites, Student-t in log speed | arrival | the benchmark's own observations |
| B6 | The same M4 members with the flat design weights: no learning from other sites | everything | |

B1 and B3 are point forecasts; their score reduces to absolute error. B2, B4 and B5 never
see the held-out site. B1 to B5 use no simulation.

## 10. Acceptance rules

Each rule is checked on Tier A at the 0.5 m threshold. Tier F and the sensitivities are
reported beside it and cannot rescue a failure.

| Rule | Passes when | Fails when |
|---|---|---|
| **R1 Validity**, per site | effective sample size of the forecast at least 40; under 5% of weight touches the terrain edge; under 10% still moving at the time limit (stopping endpoints); coarse and fine runs agree on the primary endpoint within 0.10 in ln units (up to 0.20 is allowed and widens 6.4) | disagreement above 0.20: the site is **unresolved** and counts as a miss in R2 and a loss in R3. It is not dropped |
| **R2 Calibration** | at most 1 of the 6 primary observations falls outside its 90% interval | 3 or more fall outside. Exactly 2 is inconclusive |
| **R3 Skill** | M4 scores better than every baseline of that family at all 6 sites, and mean skill against the best baseline is at least 0.10 | M4 wins at 2 sites or fewer: baselines are at least as good. 5 wins is "suggestive", 3 or 4 is "not shown" |
| **R4 Learning** | the leave-one-site-out forecast beats B6 at 4 or more sites with mean skill above 0 | otherwise: the other sites are not shown to inform the forecast |
| **R5 No late surprises** | at CHA T3 and at the Bondo Pra sensor, the latest plausible observed arrival is not earlier than the forecast's 5th percentile | either one is: the model warns late |
| **R6 Arrival accuracy** | at the same two transects, the forecast median is within a factor of 1.5 of the middle of the observed interval, and the 95th percentile is at most 4 times the 5th | either condition fails at either transect |
| **R7 Footprint** | at Blatten the footprint score beats B3; on Chamoli's trimlines the paired-point score is below 0.25, what a coin flip scores, and below B3's | otherwise |
| **R8 Target** | section 15 | section 15 |

Why these numbers. R2: if the intervals were honest, 3 or more misses in 6 would happen 1.6%
of the time, and 2 or more 11%. R3: six wins in six has probability 1.6% under a coin flip;
five or more has 11%, which is why five is not a pass. R6: the nearest scored arrival is
known only to about a third of its value, so a tighter demand than 1.5 could not be checked.

**What may be said afterwards.**

- R1 to R7 all pass: "On six sites that had no part in setting its friction, M4's forecasts
  were consistent with honest 90% intervals and beat simple baselines at every site
  (p = 0.016, sign test). Arrival was tested at two sites, to 29 km and 17 minutes." Nothing
  stronger.
- R2 fails: M4's intervals are too narrow, and no interval from this prior may be published.
- R3 fails or is "not shown": the statement that M4 improves on an energy line or an area
  law is withdrawn or not made, by family.
- R5 fails: M4 arrival times may not drive alert timing.
- Never: "validated"; "predicts Langtang"; any statement about arrivals beyond 29 km.

## 11. What six sites can and cannot show

- **A failure is informative; a pass is weak.** Six honest intervals all containing the truth
  only shows coverage is above 61% (one-sided, 95%). If true coverage were 70%, R2 would
  still call it "not rejected" 42% of the time and reject it 26% of the time.
- **R3 is hard to pass even for a good model.** A model that truly beats the baselines at 90%
  of sites wins all six only 53% of the time. Failing to reach six is not evidence the model
  is bad; winning two or fewer is (1.7% if it truly wins 80% of the time).
- **The spread between sites is barely identified.** With five sites the answer leans on the
  hyperprior. If halving or doubling its scale changes a verdict, that verdict is reported as
  dependent on a design choice.
- **Six is really fewer.** Two classes, overlapping author groups behind several sites, and
  friction already published for most. Blindness here is a procedure, not ignorance.
- **Arrival, the thing warnings need, is the thinnest part.** Two sites have arrival times at
  places. The furthest is 29 km and 17 minutes. Nothing tests two hours and 100 km, or flow
  after it has turned into a flood.
- **Every site is a famous long runout.** There is no ordinary rock avalanche that stopped
  where a ruler said it would, so a model biased towards mobility is under-penalised and a
  false-alarm rate cannot be estimated.
- **Constant friction is expected to struggle.** The published fits the evidence pass read
  span more than an order of magnitude in friction coefficient, between a stopping avalanche
  and a flood-like flow. The expected outcome, written here before any run, is wide intervals that pass R2 and lose R3 and R6.
- **A failure cannot be pinned on the rheology,** because terrain age, release geometry and
  remaining solver error fail together.

## 12. Solver conditions that must hold first

No benchmark event is run until these hold at one frozen commit with a new `SOLVER_VERSION`.
"Now" is solver v0.3.0 on branch `feat/m4-solver-bank-flux` [solver-v030] or the range study
[range-report]. A gate that is not met blocks only the endpoint families named. A blocked
primary endpoint is not run, and counts as a miss in R2 and a loss in R3. R2 and R3 can
therefore pass only once every gate except G7, G10 and G11 is met; on today's solver they
cannot.

| | Condition | Now | If unmet, blocks |
|---|---|---|---|
| G1 | Mass closes to 1e-10; a lake at rest stays at rest | met (0.0) | everything |
| G2 | Thin flow settles within 2% of terminal speed at 30, 60 and 90 m cells; fronts within 2% | met (1.0; 0.991 to 1.008) | everything |
| G3 | A slab below yield does not move: under one cell in 30 minutes at every cell size used | met (0, 0, 1.4 m) | everything |
| G4 | Straight confined channel, one to ten cells wide, within 5% of the analytic speed | met (0.998) | everything |
| G5 | Channel oblique to the grid, two or more cells wide, at least 0.90 of the analytic speed | **not met** (0.65 to 0.87) | arrival and reach in confined valleys: CHA, KOL, Langtang |
| G6 | Channel between 150 m banks within 5% of the analytic speed (the bank-slope cosine) | not measured on v0.3.0; 0.77 in the range study | arrival |
| G7 | Subcritical flow on a stepped bed drifts under 5% | **not met** (16 to 45% fast) | CHA T4 and Langtang |
| G8 | Total energy does not rise by more than 2% of what is available going over a 150 m cliff | **not met** (up to 16%) | everything |
| G9 | Run-up at the event's cell size within 10% of the value at half that size | **not met** at 60 m (49 against 71 m at 15 m) | run-up endpoints; BLA reach, which a counterslope controls |
| G10 | Dam break over a sill within 15% at 10 m, and no worse when refined | **not met** (0.78, and worsening) | CHA T4 and Langtang |
| G11 | An independent code (D-Claw) agrees within 10% on the straight idealised channels | met in the range study (15.4 against 16.1 m/s) | reported only |
| G12 | The emplaced release matches the registered volume within 0.5%, slope-normal grids converted | not built | everything |
| G13 | The harness passes a twin test on synthetic terrain: with observations generated by the model itself, 90% intervals cover between 85% and 95% of 200 synthetic benchmarks, and the true model outscores B6 | not built | everything |
| G14 | No test behind G1 to G10 is marked as an expected failure | three are | as above |

The twin test's data are synthetic, labelled `provenance: synthetic`, and live only under
`tests/fixtures/synthetic/`. Solver v0.2.0 is never run on a benchmark event: it is known to
be wrong in confined channels, and a run would show its authors the answer.

## 13. Ensemble size and cost of a local run

| Event | Cell (design) | Members | At half cell | Core-hours |
|---|---|---|---|---|
| Chamoli | 20 m | 192 | 12 | 12.9 |
| Blatten | 8 m | 192 | 12 | 15.2 |
| Piz Cengalo-Bondo | 30 m | 192 | 12 | 2.4 |
| Kolka | 30 m | 192 | 12 | 8.9 |
| Aru-1 | 30 m | 192 | 12 | 2.3 |
| Aru-2 (shakedown) | 30 m | 32 | 4 | 0.5 |
| Flat Creek 2013 | 20 m | 192 | 12 | 12.6 |
| Flat Creek 2015 | 20 m | 192 | 12 | 12.6 |
| Langtang | 60 m, pairs at 30 m | 128 | 12 | 23.0 |
| **Total** | | **1,504 + 100** | | **about 90** |

192 is 128 forecast members plus 64 likelihood members. Langtang has no likelihood members
because it never calibrates.

The core-hours are an **upper bound and an estimate, not a measurement** on these events.
They assume solver v0.2.0's measured cost of 6.1e-8 s per cell per step and its measured
signal speed of 92 m/s on the Langtang corridor [timing], every member running to its time
limit on the whole grid, and domain sizes that are planning guesses. A half-cell member
costs eight times a full one. The range study's compiled kernel was about six times faster
than this rate (34 s against an estimated 207 s for a four-hour 60 m member), which would
put the total near 15 core-hours.

This machine is short of memory, so the run is one worker, in series: at the upper bound
about four days of wall clock, with the compiled rate under one. No cloud is needed. The
corrected solver's cost is measured on the idealised cases before the freeze. If the
measured total exceeds 120 core-hours, every event alike drops to 64 + 32 members and 8
pairs, which are prefixes of the same sequence; no event and no member is dropped
selectively.

If a forecast's effective sample size falls below 40, or a likelihood's below 20, 64 more
members are drawn from the corresponding distribution, at most twice. This rule is
mechanical and is not an amendment.

## 14. Order of work, and what keeps it blind

1. Solver gates of section 12 pass; version and commit are frozen.
2. The harness (release, scoring, baselines, inference) is written in new modules and passes
   the twin test G13. It has never read a benchmark observation file.
3. Observations are frozen: each figure of section 7 re-extracted with a page quote, transect
   and path geometry computed, outlines digitised blind, all committed with hashes. Bondo and
   Flat Creek join the event library.
4. Shakedown on Aru-2. Harness faults may be fixed. Solver, priors, scores and rules may not
   change.
5. A tag fixes solver commit, harness commit, this protocol's hash and the observation
   hashes.
6. The 128 forecast members of every benchmark event are run and their outputs hashed into
   `data/manifest.jsonl` **before** any scoring code is run.
7. Likelihood members, inference, scores, rules R1 to R7.
8. Langtang, last (section 15).
9. The report states every rule's outcome, including the ones that failed, and every
   amendment.

**This is a one-shot test.** There is no sealed reserve of events. Once step 6 has run, any
change to the solver or the priors turns every result already produced into a development
result, and the claims of section 10 can no longer be made from them. Whoever changes the
solver after the freeze must not be shown per-event results.

## 15. Langtang

Langtang is the target and the one event M4 has been tuned towards. It is used three ways.

1. **It never informs the prior.** Not its arrivals, not friction fitted to them, not the
   range study's proposed prior.
2. **It is forecast last, from the six benchmark sites.** The population inferred from all six
   sites, with a release volume drawn from the attributed public range in the event record
   (the record holds no best value), gives a forecast for the four transects in
   `transect_observations` of `data/events/langtang-lhende-2026.json` (sha256 `fba859e3…a5c1`
   at registration; whatever the record holds at the freeze is used).
3. **Rule R8, consistency.** Passes when all three hold: the forecast gives at least 5%
   probability to reaching the last transect within six hours; at most one of the four
   recorded intervals lies wholly outside its 90% forecast interval; none is earlier than the
   5th percentile. If the intervals were honest, two or more misses in four would happen 5%
   of the time.

A pass means only that a prior built from other events does not exclude what happened. It is
not validation, because the outcome was known when this was written and because Langtang's
flow became a flood that section 7 scores nowhere else. A failure means the event-informed
prior does not contain the target, and serac must not publish Langtang-class arrival
intervals from it.

One more analysis is reported and decides nothing: friction conditioned on Langtang's four
arrivals, then used to forecast the six sites. It answers the question that started this
benchmark, whether friction tuned on Langtang transfers. The expectation written here is
that it does not: values that carry a flow 100 km will not stop an avalanche in the
Lötschental.

## 16. Amendments

Any departure from this file is written to `reports/runout_benchmark/AMENDMENTS.md`, with
date, reason and commit, **before** the run it affects, and `protocol.json` and the pinned
hash change in the same commit. Anything decided after seeing a result is reported as
exploratory and cannot move a rule from fail to pass.

## 17. Sources

All fetched on 2026-12-24. The three ledgers in `evidence/` hold every URL, status, byte
count, hash and time, including the fetches that failed. Journal DOIs were resolved through
the Crossref API the same day; Zenodo records through Zenodo's own API. Preprints and press
set no value used above.

| Key | Source | sha256 of the bytes read |
|---|---|---|
| shugar | Shugar et al. 2021, Science, [10.1126/science.abh4455](https://doi.org/10.1126/science.abh4455); accepted manuscript at eprints.whiterose.ac.uk/id/eprint/175202 | `ef58980acc779dd4d2da85d0c29adb2c77a51b305f0eb71a56d081b91597ef71` |
| tiwari | Tiwari et al. 2022, Scientific Reports, [10.1038/s41598-022-07491-y](https://doi.org/10.1038/s41598-022-07491-y); Europe PMC full text PMC8904521 | `a65620d8202834036a497d106b2021011459afb119a288057223a9217475830f` |
| ravaflow | Mergili 2021, r.avaflow package for Chamoli, Zenodo record 4751059 (no licence stated): release grid, trimlines, profile, sections, corridor terrain | `122b8f04556057a40d0b62195ae26a3c5dd84014df8b713685e6e6047f9748cd` |
| zen4558692 | Shean et al. 2021, post-event 2 m terrain and difference, Zenodo record 4558692 (metadata only) | `80a2d43bc6795bc7a13c9ca7813a64ac62dd9d6018bb951f85f1f80c73ff4b3d` |
| vwdv | Van Wyk de Vries et al. 2022, NHESS, [10.5194/nhess-22-3309-2022](https://doi.org/10.5194/nhess-22-3309-2022) | `bc259abc7e6b60fbe598b4cdb9056b0ff44b8bf1dd939505191f52ba6f778930` |
| bhardwaj2022 | Bhardwaj and Sam 2022, Remote Sensing 14, 949, [10.3390/rs14040949](https://doi.org/10.3390/rs14040949) | `73ffe9ead96ba0f047cc4e6ea32ee030619b6f9b04510241dc6b4478c7c0ffc9` |
| kang | Kang et al. 2026, Communications Earth & Environment, [10.1038/s43247-026-03983-1](https://doi.org/10.1038/s43247-026-03983-1); copy at dora.lib4ri.ch/wsl/item/wsl:44242 | `b5e6b5f6332a89f79e4b15052a46321aca3a7858a381dbd5de73fe3fa49dbb96` |
| zen21511788 | Kang et al., dataset, Zenodo record 21511788 (CC-BY-4.0); member hashes in the ledger | record metadata `580f0d879d2f8910696588251219466d1e6415e206d5f6cbc8bd7b819e8e40a6` |
| mergili2020 | Mergili et al. 2020, NHESS, [10.5194/nhess-20-505-2020](https://doi.org/10.5194/nhess-20-505-2020) | `db98097b616407483d165b9f735e8604e633f4a22850989aca60c2d876167dff` |
| walter-abs | Walter et al. 2020, Geomorphology, abstract only through OpenAlex; full text not read | ledger key `oa_10_1016_j_geomorph_2019_106933` |
| huggel2005 | Huggel et al. 2005, NHESS, [10.5194/nhess-5-173-2005](https://doi.org/10.5194/nhess-5-173-2005) | `d468995e0562ccec26376ec851a6c4f688ff7d92bdc9ae859f73a8241424f451` |
| haeberli2004 | Haeberli et al. 2004, Journal of Glaciology, [10.3189/172756504781829710](https://doi.org/10.3189/172756504781829710) | `14cd2c8a571f4930e413763302e7d526201bdd2fbd4d8d8c5cbcfe6c24b051f5` |
| drobyshev2006 | Drobyshev 2006, Russian Journal of Earth Sciences, [10.2205/2006ES000207](https://doi.org/10.2205/2006ES000207) | `74b372464a0a24d5836d7faf95a0aabfe514813ee43ec7f9ce49769801df7f0a` |
| kaab2021 | Kääb et al. 2021, The Cryosphere, [10.5194/tc-15-1751-2021](https://doi.org/10.5194/tc-15-1751-2021) | `e773658abcba2d32b3f9bf9358855ce5327a0322c77555f5d98c7b812961a55b` |
| kaab2018 | Kääb et al. 2018, Nature Geoscience, [10.1038/s41561-017-0039-7](https://doi.org/10.1038/s41561-017-0039-7); accepted manuscript at dora.lib4ri.ch | `82d84359fed0e6d311031c175c1d9fafeaeea1463786de0dfab96373a81fdc1e` |
| tian2016 | Tian et al. 2016, Journal of Glaciology, [10.1017/jog.2016.122](https://doi.org/10.1017/jog.2016.122) | `bac3f49e23887192d79237d37f6fdf87e2bd3ec78b91e73b46e412b165f09341` |
| jacquemart2020 | Jacquemart et al. 2020, Geology, [10.1130/G47211.1](https://doi.org/10.1130/G47211.1); copy at hal.science/hal-02989859 | `df30710ddfc10226d38f04a30498c85d6f513813d9131d9642b5626c532fd13a` |
| kaabgirod2023 | Kääb and Girod 2023, The Cryosphere, [10.5194/tc-17-2533-2023](https://doi.org/10.5194/tc-17-2533-2023) | `af09e892f0610167a33d711dbff99b6ffabf2fc04505899488eb91566e041999` |
| gao2026sed | Gao et al. 2026, JGR Earth Surface, [10.1029/2025JF008750](https://doi.org/10.1029/2025JF008750); copy at dora.lib4ri.ch | `2f5d947fe676d3e605ddd5e45767102bd7a86034c7852abcc9a07e4468dcc538` |
| francese2025 | Francese et al. 2025, NHESS, [10.5194/nhess-25-3027-2025](https://doi.org/10.5194/nhess-25-3027-2025) | `5155d0cdb028076dabebc1a05c39e78cf1a56d2d49ff597c980ed9435e7ef55a` |
| copdem | Copernicus DEM collection description, dataspace.copernicus.eu | `e0bdadcac82ee9ee1a9f825820ea7b8b4263d98b987221e21992c8473a5aa85b` |
| alti-bondasca | swissALTI3D catalogue, items over Val Bondasca (bbox 9.56, 46.29, 9.63, 46.34): 38 dated 2019, 38 dated 2023 | `b0878a8bb80075d1e244a3c2147eaa8591cabece1b3ce68fba0eae56ddaf7f20` |
| arcticdem-flat | Polar Geospatial Center catalogue, ArcticDEM 2 m strips over Flat Creek (bbox -141.70, 61.60, -141.40, 61.72): 38 strips, 2011-10-21 to 2021-10-23 | `ca1810a2fa36e454bbd3906d606280b012b6f3618a0b1006e851cd97d514f5f0` |
| griswold2008 | Griswold and Iverson 2008, USGS Scientific Investigations Report 2007-5276, [10.3133/sir20075276](https://doi.org/10.3133/sir20075276) | `9b05883b22ec8374dec1d2dd2b5648f1744dc05e44474c10ae68f217e0cf0733` |
| solver-v030 | `reports/runout/verification_v0.3.0.json`, branch `feat/m4-solver-bank-flux` at `deb5e57` | `c6db1d94ac02fbb45d7f3812f5c9619bb522e00c6b2f9c42aa1dada669a8652a` |
| range-report | `reports/runout_range/REPORT.md`, branch `integrate/evidence-and-runout-study` at `61c63e2` | `e3b6470c1103ed3bc611887a7e5ec58389ec870a74b9d6cd7729bcf247ba001c` |
| timing | `reports/runout/timing.json`, this branch | `af25a12177d7137111023c988364901568f261da8970635d90a141ac6cc63403` |

Methods, cited for what they are and not for any number: proper scoring rules, Gneiting and
Raftery 2007 ([10.1198/016214506000001437](https://doi.org/10.1198/016214506000001437));
threshold-weighted scores, Gneiting and Ranjan 2011
([10.1198/jbes.2010.08110](https://doi.org/10.1198/jbes.2010.08110)); scoring against
uncertain observations, Ferro 2017 ([10.1002/qj.3115](https://doi.org/10.1002/qj.3115));
spread priors in hierarchical models, Gelman 2006
([10.1214/06-BA117A](https://doi.org/10.1214/06-BA117A)); checking Bayesian software on
simulated data, Cook, Gelman and Rubin 2006
([10.1198/106186006X136976](https://doi.org/10.1198/106186006X136976)); mixture importance
weights, Owen and Zhou 2000
([10.1080/01621459.2000.10473909](https://doi.org/10.1080/01621459.2000.10473909)); the
volume law of B1, Lucas, Mangeney and Ampuero 2014
([10.1038/ncomms4417](https://doi.org/10.1038/ncomms4417), read only as quoted in [kang]).

Not obtained, and so not relied on: Shugar et al.'s supplement with the video timings; Cook
et al. 2021 on seismic front tracking at Chamoli; the report behind Blatten's volume and any
uncertainty on it; Blatten's 23 and 29 May 2025 surveys; the friction values of several
paywalled back-analyses (Zhang 2023, Singh 2023, Gao 2026, Chen 2026, Evans 2009, Bai and He
2020), any of which could change how independent a site is; a river-gauge arrival for any
event; an open outline for Bondo, Kolka, Aru or Flat Creek.
