# L0 slope inventory: test plan

**Written 2026-12-24, before any L0 code exists and before any factor was computed on a real slope.**
Corrected the same day after a review; the last section lists what changed. The design is
`docs/adr/ADR-0021-slope-inventory.md`. The rules freeze at the commit that adds the test code; its
hash goes in the report. Until then this file may be corrected, with the reason. After the test has
run, nothing here changes.

The question: did slopes that later failed have more relief than the ground where a failure would
have been recorded anyway?

**Expect "not settled".** The only strict test has about 25 slopes. A real but moderate signal passes
about one time in four. A pass would mean something, because a false one is rare. The test cannot
show that a combination of factors beats relief, so the product does not use one. There is no powered
test in High Mountain Asia at all.

## What was already known

**No test on these can be blind:** Chamoli 2021, Langtang 2015 and 2026, Budhi Gandaki 2026, Blatten
2025, Sedongpu 2017 and 2018, both Aru detachments, Kolka 2002, Marmolada 2022 and South Lhonak 2023.
All but Budhi Gandaki are in this repository, with place, mechanism and often the failed slope, and
three AOIs were drawn around failures. All are excluded from every test. Showing where one ranks is an
illustration and must be labelled so.

**The factors are not blind either.** They were chosen after reading:

- the abstract of a study of 60 events in High Mountain Asia (10.1007/s10346-024-02421-7). It says 86
  percent started on slopes over 30 degrees and above 3,000 m, most often facing north-east, and it
  names **height differences, glacier slope and glacier area** among the drivers of cascades. Those are
  close to relief, slope and ice. **Relief was chosen after seeing height differences reported as
  important in Asia**;
- the full text of a study of topographic, geological and ice factors in Alpine rock avalanches
  (10.5194/nhess-12-241-2012), and of a regional hazard analysis in the Pamir
  (10.5194/nhess-13-2779-2013).

Aspect and elevation are not used as factors. The author is also a language model and may have met any
of these papers in training.

**The Alaska record is only partly unseen.** The author read how it was made, its abstract, a few
passages of the paper (10.3389/feart.2020.00293), and the date and position of each event, to count
them. Those passages say that failures often recur at the same source. The table also holds slope,
aspect, elevation, fall height and travel distance per event. Those values were **not** read.

**Do not open before the freeze:** the factor sheet of the Asian list
(<https://zenodo.org/records/14209995>), of which only three column-group titles were seen; the
preprint that checks earlier screenings against the 2026 events (10.22541/essoar.15010904/v1);
glacier-level results for the Alaknanda basin (10.1038/s44304-026-00205-8); the results of the Alaska
paper (its Figure 1, the study area, may be opened); the Glacier Bay inventory
(10.1016/j.geomorph.2023.108591), kept unopened as a possible second test.

## The orders compared

All are computed from GLO-30 and RGI 7.0 only. Ties share the middle value.

| Order | Definition | Role |
|---|---|---|
| **Relief** | elevation of the face's highest cell, minus the lowest elevation within 1 km (horizontal) of **that cell**. If several cells are highest, the first by row, then column | the candidate order |
| Slope | mean slope of the face | can stop relief being the default |
| Slope with glacier | faces with any ice on them first, then by mean slope | compared, no verdict |
| Challenger | mean of the percentiles of relief, mean slope and ice share, equal weights | compared, no verdict |

Large faces still tend to have more relief (correlation with log area about 0.4 on made-up terrain; 0.5
if the 1 km were measured from any cell of the face). The circle can also reach across a ridge. Both
are accepted for simplicity.

Distance to the nearest failure mapped **before** 2016 is reported too, for the strict set. History may
beat terrain, and if so the report says it.

## Events and candidate slopes

- **Source.** 220 rock avalanches, 1984 to 2019, mapped by systematic search of 3,700 km2 (dataset
  10.5066/P97JTGDH, resolved at DataCite; Crossref does not hold it). An event is listed only if source
  plus deposit cover at least 0.1 km2.
- **Strict set.** Events whose earliest possible date is in 2016 or later, so that the terrain model
  and the glacier outlines both predate them: **31 events**, on 25 of the wide set's sites, in 13
  squares of 10 km. GLO-30's acquisition dates over this area must be confirmed from its handbook
  first; if they run past 2015 the cut moves later, never earlier.
- **Wide set.** All **220 events**: 128 sites if points within 300 m are joined, 25 squares. Most
  happened before the terrain was measured, so their scars may be in it. A scar tens of metres deep
  changes relief over 1 km very little, but it can change slope and ice. The wide set can stop relief
  being the default. It can never establish it.
- **Repeats.** Several failures on one face count once. 17 of the 31 strict events lie within 300 m of
  an earlier mapped one, so the terrain had often failed already. The strict result is also given for
  the other 14 alone, as description.
- **Search area.** The boundary is not in the data release. The main area is the convex hull of the
  mapped outlines, less sea (the hull of the headscarps alone is about 2,500 km2). The boundary in
  Figure 1 of the paper is digitised before the freeze as a second area.
- **Candidate faces.** Only faces whose descent path meets a glacier at 17 degrees or steeper. The
  authors found deposits mainly on ice, so elsewhere a failure could go unseen.
- **Matching.** Headscarps are good to about 150 m and often sit on a ridge, so the point alone can
  pick the wrong side. The event goes to the face, candidate or not, that shares most area with the
  mapped outline within 300 m of the headscarp. If none does, **or if that face is not a candidate**,
  the event counts as a miss at the bottom of every order. It is never dropped. All matches are
  written and hashed before any order is computed.
- **Nearby faces.** Other faces within 500 m of a headscarp are left out of the comparison ground,
  because the location error cannot rule them out. The result with them kept is also reported.
- **Undetected events.** The other faces are "no recorded failure", never "stable". Snow, shadow and
  icy deposits hide events, and shadow is related to steepness and aspect. So the test is repeated
  without faces turned to the north-west, north and north-east. The size limit is a separate problem,
  dealt with next.

## The size limit

A failure with more height below it runs further, covers more ground and is more likely to reach 0.1
km2. So **relief looks predictive even when failure has nothing to do with it.** On ten made-up terrains
with failures equally likely everywhere (`scripts/inventory_recording_check.py`, synthetic), relief
scored 0.60 against plain ground, where 0.50 should mean chance.

The comparison ground is therefore weighted by the chance that a failure there would be recorded:

1. From every candidate cell, follow steepest descent on the filled DEM.
2. The failure stops at the last point where drop over horizontal distance is at least the friction.
   Friction is lognormal, log-spread 0.35.
3. Width is lognormal, log-spread 0.5, and does not depend on the slope. The failure is recorded if
   length times width reaches 0.1 km2.
4. Do this for **nine settings**: median friction 0.25, **0.40** or 0.55, with median width 150, **250**
   or 400 m. The central one is in bold.

These values are judgements, not fits, and must not be tuned on the Alaska table. With the right
setting, chance is 0.50 again. With a wrong one it lies between 0.43 and 0.55, which is why a pass must
hold at all nine.

Looking only at larger events does not help. In the same check, keeping events of 0.3 km2 or more made
the false signal **larger** (0.68), because they need a longer run. It is not used.

## Metric and verdicts

**A** = the average, over test events, of the share of weighted candidate ground ranked below the
event's face, with the central setting unless stated. Chance gives 0.50.

Nothing is fitted, so there is no training set. Neighbouring events are not independent, so intervals
come from leaving out one 10 km square at a time (jackknife), with Student's t on the number of squares
less one. Bounds are one-sided, 95 percent. Each set gets one of three verdicts:

- **Supported.** A is at least 0.60 at the central setting, the lower bound is above 0.50 at **all
  nine**, and this stays true when any single square is removed, when north-facing faces are left out,
  and in both search areas.
- **Contradicted.** The upper bound is below 0.60 at all nine settings: any signal is too weak to be
  useful here.
- **Not settled.** Everything else, and always with fewer than 20 faces or 10 squares.

**Does relief add anything to slope?** Beating chance does not show it. In the synthetic check, a
failure rate that followed slope alone still gave relief 0.61, and slope 0.66. So A for relief is also
computed against faces within 2.5 degrees of the event face's mean slope (0.53 in that case), with its
bounds.

Also reported: the share of events in the top 10 percent of ground, A against plain ground, and the
result under each of the five variations in the ADR.

## Does the test have power?

Checked on made-up scores placed on the real layout of sites and squares, with correlation 0.3 inside a
square and all of the "supported" rule except the north-facing and second-area repeats
(`scripts/inventory_test_power.py`, synthetic, 4,000 repeats).

| If true A is | 0.50 | 0.55 | 0.60 | 0.65 | 0.70 | 0.75 |
|---|---|---|---|---|---|---|
| Strict set: supported | 0 % | 2 % | 8 % | 26 % | 53 % | 79 % |
| Strict set: contradicted | 17 % | 5 % | 1 % | 0 % | 0 % | 0 % |
| Wide set: supported | 0 % | 2 % | 14 % | 45 % | 82 % | 97 % |
| Wide set: contradicted | 27 % | 6 % | 0 % | 0 % | 0 % | 0 % |
| For comparison, strict lower bound above 0.50 at the central setting only | 5 % | 18 % | 42 % | 68 % | 89 % | 97 % |

With correlation 0.5 the strict set passes 22, 46 and 71 percent of the time at 0.65, 0.70 and 0.75.
The two untested repeats can only lower these figures. So:

- **Only a strong signal is likely to pass, and a useless factor is usually "not settled" too.** A miss
  must not be read as failure, in either set.
- **The challenger gets no verdict.** To pass, it would have to beat each simple order by 0.05. Against
  just one, a true gain of 0.10 would show 42 to 71 percent of the time with 24 sites and 79 to 97
  percent with 60. Its figure is reported and it is not adopted, however good it looks.

**In High Mountain Asia no available test has power.** The 60-event list has 19 rows from 2016 or
later at 16 sites, with no stated accuracy, no search area and no unfailed slopes. The 502-event
glacier database (10.5194/essd-2026-481) has 30 such events in RGI regions 13 to 15, on 21 glaciers,
mostly placed at the glacier's centre, and leaves out failures that began in bedrock. Neither can be
matched to a face.

## What will be concluded

The strict set decides. The wide set can only take away.

| Strict set | Wide set | What the product does | What may be said |
|---|---|---|---|
| supported | supported or not settled | default order is relief | "In one area of Alaska, later failures large enough to be mapped were on higher-relief faces than the size limit alone explains. Untested in the Himalaya." |
| supported | contradicted | no default order | "The two sets disagree. Not settled." |
| not settled | any | no default order | "Not settled: too few later failures." If the wide set was contradicted, add: "All events together showed at most a weak signal." |
| contradicted | any | no default order | "Relief showed at most a weak signal for later failures." |

"No default order" means relief stays a column that a reader can sort by, and the list is built from
reach and exposure only.

Two rules apply on top of a "supported" row:

- If slope's A is equal to or higher than relief's in the strict set, both orders are published side by
  side, neither is the default, and the word "supported" is not used.
- Unless the lower bound of the same-slope A is above 0.50, the sentence ends: "Not shown to add
  anything to slope."

Relief was named before any result. Making another order the default afterwards is not allowed. An
unsettled or contradicted test is published like a passed one. The rules are not adjusted and run
again on the same events.

## What can be claimed without a powered Himalayan test

- What was computed, from which data, by which rule, and how far each face moves when a choice changes.
- That a listed face is steep, high or icy, and that a mapped asset lies within a stated angle of it.
- Which slopes could not be assessed, and why.
- **A forward record.** The first Marsyangdi list is frozen with its hash and date. When a slope later
  fails, its place in the list is written down. This checks the ranking; the list predicts nothing that
  could come true or not. It is the only blind check in Asia, and it is slow: the 60-event list shows
  roughly three events a year from 2016 to 2022 across all of High Mountain Asia, so one basin will not
  give a verdict. A frozen order over the whole region could collect about 40 in some fifteen years.

## Checks on reach

The Alaska table gives fall height over travel distance for all 220 events. After the main test, report
the share stopping before 17 degrees, between 17 and 6, and beyond 6. If more than 5 percent go beyond
6, the `far` line is wrong for rock avalanches on ice and must be reconsidered before the Marsyangdi
list is published. Rock on Alaskan glaciers may travel unlike a Himalayan cascade, so a good result
here does not validate reach in Nepal. Exposure is a lookup and is checked by hand on 20 random assets.

## What changed on 2026-12-24, after review and before any score

- The comparison ground is weighted by the chance of being recorded. Before, the size limit alone could
  have passed relief.
- Three verdicts replace pass or miss. A miss of the wide set was to be called "did not work", which
  would often have been wrong. The strict set now decides; before, the wide set could ship the order
  almost by itself.
- Slope can now stop relief being the default, and the same-slope check was added.
- Power is given for the whole rule on the real layout, from committed scripts. It is lower than first
  stated.
- Relief, events on non-candidate faces and the search area are defined exactly.
- The reading that came before the choice of factors is disclosed in full, and Budhi Gandaki 2026 is on
  the excluded list.
- **Not adopted:** reporting events of 0.3 km2 or more as a check on the size limit. It makes the bias
  worse.
