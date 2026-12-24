# Amendments, readings and disclosures

Section 16 of `PREREGISTRATION.md` requires every departure to be written here before the run it
affects. This harness has not run the solver on any benchmark event, so every entry below comes
before the first run.

These entries were written by the author of the harness while building it (2026-12-24, in the commit
that adds this file). A2 to A9, D8 and D9 were added later the same day by a second session, which
checked the registered numbers against their sources. **Nobody has reviewed the entries of either
session.** They should be accepted or changed before the freeze of section 14, step 5. None changes
a number in `protocol.json`, so its hash stands. Where an entry corrects section 7, the registered
text is left as it was written and the entry is what counts.

## Departures from the protocol

**A1. Flat Creek 2015 uses the ArcticDEM strip of 2014-10-12, not the one of 2015-05-22.**
The registered strip is empty over 54% of the window and covers neither the source nor the fan.
Section 4 says strip coverage had only been checked over boxes placed by eye. The 2014 strip is
empty over 17% of the window and covers the whole path. Both predate the 30 July 2015 detachment.
The cost is a longer gap: the glacier moved between October 2014 and July 2015, and the terrain does
not show it.

### Corrections to the observations of section 7 (2026-12-24, before any run)

**A2. Chamoli's arrival times are contested, and T3 is the primary endpoint.** Section 7 has 04:57
UTC at T3, from seismograms (Tiwari et al. 2022). Two papers place the front near Raini at 05:01
UTC on a satellite image. Shugar et al. 2021 say so in words. Bhardwaj and Sam 2022 give the time as
05:01:51 and show the front "at the exact bend before Raini village". Read off their Fig. 13a, the
tip is near 79.703 E, 30.473 N, at chainage 14.57 km, inside the T3 span of 13.88 to 16.55 km.

| | Registered (seismic) | Image, moved to the transect | Used now |
|---|---|---|---|
| T3 (primary) | 279 to 410 s | 602 to 765 s | 279 to 765 s |
| T2 | 99 to 230 s | 399 to 574 s | 99 to 574 s |
| T4 | 879 to 1010 s | 961 to 1663 s | 879 to 1663 s |

The image was taken 630 to 641 s after release. It was moved to the ends of each span at front
speeds printed by Shugar et al.: 25 and 16 m/s for T3, 25 and 60 m/s back to T2, 25 and 10 m/s on to
T4. The choice of speeds is a design choice.

Nothing at hand settles it. The seismic paper says its times were checked against witnesses and
video. The image shows a dust and debris cloud, whose tip may run ahead of the flow or hide it. The
full text of Cook et al. 2021, which used a denser seismic network, or the original PlanetScope
scenes would probably settle it. Neither is open.

T3 stays primary, because changing the endpoint after seeing the difficulty would be a choice too.
What changes is how it is judged:

- The likelihood and the scores use the whole span.
- Rules R2 to R6 are checked with the span, and again with each reading alone. A rule passes only if
  it passes every time and fails only if it fails every time. Otherwise it is inconclusive, and the
  report says which reading decides it.
- For R5, only a pass lets M4's arrival times drive alert timing. Inconclusive does not.

A wide interval is easy to hit, so using the span alone would have made the test softer. With this
rule R6 can pass at T3 only if the forecast median falls between 456 and 517 s.

**A3. The published Chamoli fit needed 1 degree at the primary endpoint, not "below Tapovan".**
Section 7 says friction of 1 degree and a restart were needed below Tapovan. The authors' script
(r.avaflow package, `ch.avaflow.start.sh`) sets 1 degree below 2,150 m, which the path crosses at
13.7 km, just above T3. It restarts the downstream run from a hydrograph near Raini. So the best
published fit already changed its friction and restarted at T3. A model with one friction for the
whole path should be expected to struggle there. The scoring is unchanged.

**A4. Bondo.** The full text and supplement of Walter et al. 2020 are open and were read.

- Release volume: 2.98 to 3.27 million m3, was 3.15 to 3.27. Walter et al. give 3.00 +/- 0.02 from
  repeated laser scans. This is an input, so it moves the volume prior.
- Time to rest: 60 to 110 s, was 60 to 90. The 60 s is counted from the first impact, not from
  release. Their timeline has 110 s from the collapse to "run-out and deposition".
- First surge at Pra: 240 to 318 s, was 210 to 300. The 210 s is, by the paper that quotes it, more
  likely counted from the start of the debris flow. About 240 s from release comes from a second
  report, and 318 s from the timeline.
- Reach is unchanged. The 3.3 km that is stated as horizontal lies inside 3.2 to 3.4 km.

The timeline is a table read by eye. It puts the surge at the Old Bridge at 10:20, and the text of
the same paper at 09:48; neither is used.

**A5. Blatten, arrival at the valley floor: 41 to 80 s, was 60 to 80.** The 70 s is the time when the
force of the whole moving mass shows the collision. That follows the centre of mass, and the front
arrives no later. The lower end is now the gorge entry (51 s) less 10 s, a design choice. The primary
endpoint is not affected.

**A6. Kolka, reach (primary): 18 to 20 km, was 18 to 19.5.** Huggel et al. 2005 give 20 km to the
same gorge entrance, and there was no good reason to leave it out.

**A7. Aru, deposit area on land (primary): 7.3 to 9.0 km2, was 8 to 9.4.** Neither paper says its area
is on land. On a Sentinel-2 image of 21 July 2016, four days after the collapse, ice debris covers
9.2 to 9.4 km2, which is the published 9.4. Of that, 0.73 km2 lies below the lake level of 4,937 m,
so 8.5 to 8.6 km2 is on land. The new interval runs from 8 less 0.73 to 9. Method: snow index of
bands 3 and 11 at 20 m, thresholds 0.2 to 0.5, the patch connected to the deposit.

**A8. Flat Creek 2015.**

- Fan area (primary): 5.0 to 9.6 km2, was 6.4 to 9.6. An article by the same first author has "almost
  3,700 acres", or 15.0 km2, without saying whether that is the fan. On Landsat 8 images of 14 June
  and 2 September 2015, bare debris covers 5.0 to 6.7 km2 of the fan. That supports the
  published 8 km2 for the fan and not 15, but it is lower than 6.4 at one end, so the interval was
  widened. Method: vegetation index below 0.2 to 0.4 inside a polygon drawn by eye. It misses thin
  debris under standing plants and includes the channel that was bare before.
- Mean speed: 24 to 40 m/s, was 24 to 36. A figure in the supplement shows about 33 and 40 m/s for
  2015.
- Run-up: 76 m is now a lower bound, since the supplement says the flow went over the hill. It is
  still descriptive.

**A9. Smaller errors in section 7.** None affects a score.

- At Chamoli it is the 120 m run-up that includes airborne material. The 220 m is where the mass
  rode up a ridge before it became airborne.
- The "27 minutes" to Tapovan is the gap between two images and starts at Raini, not at the confluence.
- At Kolka the 30 s difference in onset between two papers is not real: 16:08:35 is the start of a
  plotted record. The 385.62 s was fitted to the 385 s of the seismogram, so they are one figure. The
  height difference at the bend is given as 200 to 250 m.
- At Blatten the paper does not say whether the run-up of more than 200 m is vertical.
- At Aru the 2 to 3 minutes covers both avalanches, and the 4 to 5 minutes is to reaching the lake.
- At Flat Creek 12 km is the distance to the river for both events. For 2013 the paper also states
  a travel distance of 11 km and does not reconcile the two.

## Readings, where the protocol leaves a choice

**C1. Solver version.** The protocol asks for "a new solver version" and gives no number. Section 12
records v0.3.0 as failing and section 6 calls v0.2.0 wrong, so the runner admits only versions newer
than 0.3.0, and only with a gate report of their own.

**C2. Chamoli chainages.** Section 7 quotes chainages (T3 at 16.0 to 19.1 km) from the published
profile. That line is a staircase of 2 m steps, which makes it 19.1 km long where the same line
sampled every 200 m is 16.2 km. The harness traces its own path, averaged over 200 m. The transects
stay at the same places on the map and get new chainages: T2 8.8 to 10.5 km, T3 13.9 to 16.6 km,
T4 22.9 to 24.8 km. The phrase "to 29 km" in sections 10 and 11 should read "to about 25 km".

**C3. Middle of an observed interval.** The scoring window of section 8 is anchored on the observed
value. For an interval the harness uses its geometric middle.

**C4. Baseline B2.** It is fitted to all five other sites, although at Chamoli, Aru and Flat Creek
the flow was stopped or changed by a river, a lake or a second process, so their H/L is a bound and
not a stopping angle.

**C5. Gate G14.** An expected failure in the solver's test suite is counted as a failure of the gate
that test belongs to. It then blocks what that gate blocks.

**C6. Time limits.** Section 13 gives costs, not limits. The packs use 1800 s for Chamoli and Bondo,
1200 s for Kolka and Flat Creek, 900 s for Aru and 600 s for Blatten. R1's test for "still moving"
is what shows if one is too short.

**C7. Flat Creek 2013.** The inference has one likelihood for each site, and the protocol does not
say how two events in one valley would share it. Only the 2015 event, which holds the primary
endpoint, enters the likelihood and the rules. The 2013 members are run and hashed with the rest,
but the harness does not score them.

**C8. Which members a likelihood run draws.** The second-stage members are chosen at the 0.5 m wet
depth and tier A, and reused for the depth sensitivities, which would otherwise triple the runs.

**C9. Kolka's H/L.** The baselines use a drop of 3,000 m, from the headwall at about 4,300 m to about
1,300 m at Karmadon, over the 18 to 20 km of A6.

## Disclosures

**D1. The harness and the observations share an author.** Section 14 says the harness is written
without reading an observation file. The same session wrote the harness, read the papers and built
the packs. The code keeps them apart (`serac.benchmark.runner` cannot open `observations.json`, and a
test checks that), but the author was not blind.

**D2. Baselines were scored before the freeze.** They do not use the solver, and running them was
part of this task. Whoever runs the solver can therefore see what M4 has to beat
(`reports/runout_benchmark/baselines.md`).

**D3. Blatten's terrain holds knowledge from after the collapse.** Section 4 leaves open what the
published surface `z.d` contains. It is the failure surface: the released mass is already taken out
of it, and the rockfall that loaded the glacier is in the release grid. So the shape of the scar
comes from a survey made after the event, which section 4 otherwise bars. The corridor below the
scar is the 2024 surface. This should be read with Blatten's result.

**D4. Blatten hashes.** Section 17 says the hashes of the files inside the Blatten archive were in a
ledger. They were not. They are now in `reports/runout_benchmark/evidence/ledger_harness.tsv`.

**D5. The baselines miss what they are meant to describe in some places.** B3 stops at 2.6 km on
Chamoli, before the first trimline at 2.9 km, and at 3.1 km on Flat Creek, before the fan at 6.7 km.
It is applied as registered. Beating it at those two sites says little.

**D6. How much a perfect model could win by.** The error added to every M4 prediction (section 6.4)
leaves a score that no model can go below. With the intervals first registered, Chamoli's best
baseline scored 0.097 and the floor was 0.075, so R3, which needs a win at all six sites, could fail
there for a good model. With the span of A2 the two are 0.268 and 0.174. On the seismic reading alone
the baseline still scores 0.09, so the problem remains and R3 is judged on that reading as well. The
table is in `reports/runout_benchmark/baselines.md`.

**D7. 128 members are too few at every site.** Published volumes are known to a few percent, while
the design spreads volume over a factor of 16, so few members fall near the published value. In a
twin test with volumes known to 10%, the first 128 members had a median effective sample size of 3,
against the 40 that R1 needs. One top-up of 64 brought every forecast above 40, and every likelihood
used both of its permitted top-ups. Section 13 allows this but its cost table leaves it out. With it
a scored event needs 384 members and not 192. The half-cell pairs do not grow, so the upper bound for
the whole run rises from about 90 to about 127 core-hours, before any top-ups for the sensitivities.
That is past the 120 at which section 13 shrinks every event, and should be settled before the
freeze. The protocol also does not say what happens when a likelihood is still under 20 after two
top-ups; the harness goes on with what it has.

**D8. These corrections were made knowing the baseline scores.** The baselines had been run and
published in this folder before A2 to A8 were written. No runout model had been run on any of these
events. Every scored interval was widened, except two that moved: Aru's area went down by 0.4 to 0.7
km2, and Bondo's arrival at Pra went up by 18 to 30 s. On the primary endpoints the best baseline's
score rose at Chamoli, Kolka and Flat Creek, fell at Bondo and Aru, and did not change at Blatten.

**D9. What was read by eye.** The front tip in Bhardwaj and Sam's Fig. 13a, Table S1 of Walter et al.,
the points in Fig. S8 of the Flat Creek supplement, and the polygon around the Flat Creek fan. The
image tip was read twice, by two sessions, and agreed. The outlines still to be digitised (section 14)
should replace the areas of A7 and A8. Sources and hashes are in
`reports/runout_benchmark/evidence/ledger_number_check.tsv`.
