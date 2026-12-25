# L0 slope inventory: test plan

**Written 2026-12-24, before any L0 code exists and before any factor was computed on a real slope.**
The design is `docs/adr/ADR-0021-slope-inventory.md`. The rules freeze at the commit that adds the test
code; its hash goes in the report. Until then this file may be corrected, with the reason. After
the test has run, nothing here changes.

The question: does relief put slopes that later failed nearer the top than chance does?

The short answer on power: **the only strict test available is small.** It can support relief if the
signal is strong. It cannot show that a combination of factors beats relief, so the product does not
use one. There is no powered test in High Mountain Asia at all.

## What was already known

**No test on these can be blind:** Chamoli 2021, Langtang 2015 and 2026, Blatten 2025, Sedongpu 2017
and 2018, both Aru detachments, Kolka 2002, Marmolada 2022 and South Lhonak 2023. Place, mechanism
and often the failed slope are in this repository, and three AOIs were drawn around failures. They
are excluded from every test. Showing where one ranks is an illustration and must be labelled so.

**The factors are not blind either.** Relief, slope and ice were chosen by an author who knows the
literature on these events, and who had seen a published summary: 86 percent of 60 events in High
Mountain Asia started on slopes over 30 degrees and above 3,000 m, most often facing north-east
(10.1007/s10346-024-02421-7). Neither number, nor aspect or elevation, is used.
The author is also a language model and may have met any of these papers in training.

**The Alaska record is only partly unseen.** The author read how it was made, its abstract, a few
passages of the paper (10.3389/feart.2020.00293), and the date and position of each event, to count
them. Those passages say that failures often recur at the same source. The table also holds slope,
aspect, elevation, fall height and travel distance per event. Those values were **not** read.

**Do not open before the freeze:** the factor sheet of the Asian list
(<https://zenodo.org/records/14209995>); the preprint that checks earlier screenings against the 2026
events (10.22541/essoar.15010904/v1); glacier-level results for the Alaknanda basin
(10.1038/s44304-026-00205-8); the results of the Alaska paper; the Glacier Bay inventory
(10.1016/j.geomorph.2023.108591), which is kept unopened as a possible second test.

## The orders compared

All are computed from GLO-30 and RGI 7.0 only. Percentiles are by area; ties share the middle value.

| Order | Definition | Role |
|---|---|---|
| **Relief** | highest point of the face minus the lowest ground within 1 km of it | the product's order |
| Chance | random within candidate faces, in proportion to area | what relief must beat |
| Slope | mean slope of the face | compared, no verdict |
| Slope with glacier | faces with any ice on them first, then by mean slope | compared, no verdict |
| Challenger | mean of the percentiles of relief, mean slope and ice share, equal weights | mark 2 only |

Distance to the nearest failure mapped **before** 2016 is reported too, for the strict set. History may
beat terrain, and if so the report says it.

## Events and candidate slopes

- **Source.** 220 rock avalanches of at least 0.1 km2, 1984 to 2019, mapped by systematic search of
  3,700 km2 (10.5066/P97JTGDH).
- **Strict set.** Events whose earliest possible date is in 2016 or later, so that the terrain model
  and the glacier outlines both predate them. At most **31 events** qualify, by the year of the image
  that first showed them. They fall at 27 separate sites if points within 300 m are joined, 23 within
  1 km, and in 13 squares of 10 km. GLO-30's acquisition dates over this area must be confirmed from
  its handbook first; if they run past 2015 the cut moves later, never earlier.
- **Wide set.** All **220 events**: 128 sites at 300 m, 84 at 1 km, 25 squares. Most happened before
  the terrain was measured, so their scars may be in it. A scar tens of metres deep changes relief
  over 1 km very little, but it can change slope and ice. The wide set can therefore count against
  relief. On its own it cannot establish it.
- **Repeats.** Several failures on one face count once. 17 of the 31 strict events lie within 300 m of
  an earlier mapped one, so the terrain had often failed already. The strict result is also given for
  the other 14 alone, as description.
- **Search area.** The boundary is not in the data release. Use the convex hull of the mapped
  outlines, less sea (the hull of the headscarps alone is about 2,500 km2). This keeps the comparison
  to ground near known failures, which should make the test harder, not easier.
- **Candidate faces.** Only faces whose descent path meets a glacier at 17 degrees or steeper. The
  authors found deposits mainly on ice, so elsewhere a failure could go unseen.
- **Matching.** Headscarps are good to about 150 m and often sit on a ridge, so the point alone can
  pick the wrong side. The event goes to the face that shares most area with the mapped outline
  within 300 m of the headscarp. If none does, the event **counts as a miss** at the bottom of every
  order. It is not dropped. All matches are written and hashed before any order is
  computed.
- **Nearby faces.** Other faces within 500 m of a headscarp are left out of the comparison ground,
  because the location error cannot rule them out. The result with them kept is also reported.
- **Undetected events.** The other faces are "no recorded failure", never "stable". Snow, shadow and
  icy deposits hide events. If hiding is unrelated to the factors, it weakens all orders alike;
  shadow is related to steepness and aspect. So the test is repeated without faces turned to the
  north-west, north and north-east, and a verdict that changes is reported as not settled.

## Metric and pass marks

**A** = the average, over test events, of the share of candidate area ranked below the event's face.
Chance gives 0.50. It is the usual AUC, weighted by area.

Nothing is fitted, so there is no training set. Space matters for the uncertainty: neighbouring
events are not independent. Intervals come from leaving out one 10 km square at a time (jackknife),
with Student's t on the number of squares less one. A bootstrap is too optimistic with 13 squares.

1. **Beats chance:** A is at least 0.60, the one-sided 95 percent lower bound is above 0.50, and
   both stay true when any single square is removed.
2. **Challenger beats the simple orders:** its A exceeds relief, slope, and slope with glacier by at
   least 0.05 **each**, with the lower bound of each difference above zero.

Also reported: the share of events in the top 10 percent of area, which is what a monitoring budget
sees, and the result under each of the five variations in the ADR.

## Does the test have power?

Checked on made-up scores (synthetic, no real slope): normal scores shifted to give the stated A,
2,000 repeats per case, seed 20261224. Events have correlation 0.3 within groups of three. For mark 2 the
simple order has A = 0.70 and the two orders correlate at 0.5 (first figure) or 0.8 (second). The
script is not committed.

| Independent faces with an event | 20 | 30 | 40 | 60 | 90 |
|---|---|---|---|---|---|
| Lower bound above chance, if true A is 0.60 | 29 % | 42 % | 52 % | 67 % | 84 % |
| Same, if true A is 0.65 | 52 % | 69 % | 80 % | 94 % | 99 % |
| Same, if true A is 0.70 | 72 % | 91 % | 97 % | 100 % | 100 % |
| Mark 2 against one simple order, true gain 0.05 | 16-23 % | | 24-39 % | 32-47 % | 42-51 % |
| Same, true gain 0.10 | 36-60 % | | 63-91 % | 79-97 % | 92-99 % |

These are upper limits: mark 1 also needs A of at least 0.60 and survival of each square's removal,
and mark 2 must hold against three orders at once. A true gain of 0.05 passes at most
about half the time however many events there are, because the observed gain must itself reach 0.05.

What follows for the strict set, at about 25 faces:

- **Mark 1 has power only for a strong signal.** If A is really 0.70 the bound clears chance about 80
  percent of the time; at 0.60, about 35 percent. A pass counts, because the false-alarm rate is
  held near 5 percent at any size. **A miss is "not settled", not "failed"**: calling it a failure
  would need 40 faces or more. With fewer than 20 faces or 10 squares no verdict is given.
- **Mark 2 is not tested.** It needs 60 faces that failed after the terrain was measured. The number
  is reported and the challenger is not adopted, however good it looks, on this set or the wide one.
- **The wide set has power for mark 1**, somewhat less than its size suggests, since it averages
  about nine events per square.

**In High Mountain Asia no available test has power.** The 60-event list has 19 rows from 2016 or
later at 16 sites, with no stated accuracy, no search area and no unfailed slopes. The 502-event
glacier database (10.5194/essd-2026-481) has 30 such events in RGI regions 13 to 15, on 21 glaciers,
mostly placed at the glacier's centre, and leaves out failures that began in bedrock. Neither can be
matched to a face.

## What will be concluded

| Relief in the wide set | Relief in the strict set | What the product does | What may be said |
|---|---|---|---|
| meets mark 1 | meets mark 1 | orders by relief | "Relief put later failures above chance in one area of Alaska. Untested in the Himalaya." |
| meets mark 1 | not settled, or no verdict, with A at 0.50 or above | orders by relief, marked provisional | "Supported only with terrain measured after most of the failures. Untested in the Himalaya." |
| meets mark 1 | A below 0.50 | no plausibility order; lists steep faces by reach and exposure only | "Did not hold for later failures." |
| does not meet mark 1 | any | no plausibility order, as above | "Relief did not work where we could test it." |

Relief was named before any result. Swapping it afterwards for whichever order did best is not
allowed. A failed or unsettled test is published like a passed one. The rules are not adjusted and run
again on the same events.

## What can be claimed without a powered Himalayan test

- What was computed, from which data, by which rule, and how far each face moves when a choice changes.
- That a listed face is steep, high or icy, and that a mapped asset lies within a stated angle of it.
- Which slopes could not be assessed, and why.
- **A forward record.** The first Marsyangdi list is frozen with its hash and date, and later failures
  are checked against it, hit or miss. This is the only blind test in Asia, and it is slow: the
  60-event list shows roughly three events a year from 2016 to 2022 across all of High Mountain Asia,
  so one basin will not give a verdict. A frozen order over the whole region could collect about 40
  in some fifteen years.

## Checks on reach

The Alaska table gives fall height over travel distance for all 220 events. After the main test, report
the share stopping before 17 degrees, between 17 and 6, and beyond 6. If more than 5 percent go beyond
6, the `far` line is wrong for rock avalanches on ice and must be reconsidered before the Marsyangdi
list is published. Rock on Alaskan glaciers may travel unlike a Himalayan cascade, so a good result
here does not validate reach in Nepal. Exposure is a lookup and is checked by hand on 20 random assets.
