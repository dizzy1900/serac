# Amendments, readings and disclosures

Section 16 of `PREREGISTRATION.md` requires every departure to be written here before the run it
affects. This harness has not run the solver on any benchmark event, so every entry below comes
before the first run.

These entries were written by the author of the harness while building it (2026-12-24, in the commit
that adds this file). A2 to A9, D8 and D9 were added later the same day by a second session, which
checked the registered numbers against their sources. **Nobody has reviewed the entries of either
session.** They should be accepted or changed before the freeze of section 14, step 5. Neither of
those sessions changed a number in `protocol.json`.

A10 to A16, C10 to C14, D10 and D11 were added on 2026-12-25 UTC by a third session, after an
automated review of the first two found one blocker and six major faults. They do change
`protocol.json`, which became version 1.1.0 with a new pinned hash. **No runout model had been run
on any benchmark event when they were written**, and the harness still refuses to run one. No person
has reviewed them either. Where an entry corrects section 7, the registered
text is left as it was written and the entry is what counts.

A17 to A23, D12 and D13 were added later on 2026-12-25 UTC by a fourth session, after an independent
automated review of the harness found five more major faults. `protocol.json` became version 1.2.0
with a new pinned hash. **Still no runout model had been run on any benchmark event, and the scores
of the baselines were already known.** No person has reviewed these entries.

A24 to A29, C15, D14 and D15 were added on 2026-12-25 UTC by a fifth session. They take up the
proposals of `OBSERVATION_CHECK.md`, which followed from outlines traced in the meantime. The project
lead's delegate, an AI agent and not a person, decided on the proposals. `protocol.json` is now version 1.3.0 with a new pinned
hash; 1.2.0 was already taken by A17 to A23. **No runout model had been run on any benchmark event,
and the scores of the baselines were already known.** No person has reviewed these entries.

A30 to A35 and D16 were added on 2026-12-25 UTC by a sixth session, after another automated review
found two major faults and several smaller ones in the harness. `protocol.json` is now version 1.4.0
with a new pinned hash. **No runout model had been run on any benchmark event, and the scores of the
baselines were already known.** AI agents wrote these entries and the review that led to them. No
person has reviewed either.

A36 to A41, C16 and D17 were added on 2026-12-27 UTC by a seventh session, an AI agent. They register the
choices behind the five analyses that D12 listed as missing, which now exist. `protocol.json` is now
version 1.5.0 with a new pinned hash. **No runout model had been run on any benchmark event or, for this
benchmark, on Langtang, and the scores of the baselines were already known.** No person has reviewed them.

C17 and D19 were added on 2026-12-30 UTC by an AI agent that made Langtang's event pack. `protocol.json` did not
change. **No runout model was run.** No person has reviewed them.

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

Added 2026-12-25 UTC:

- Chamoli has a third published clock time. Sati et al. 2022 put the flood at Rishi Ganga at 10:30
  local time (05:00 UTC) and at Tapovan at 10:45 (05:15). They give the same 10:30 for the collapse
  itself, which seismometers have at 04:51, so these are rounded times of the event and not
  arrivals. They are not used as a reading of A2.
- Chamoli's onset of 04:51:10 (Tiwari et al.) is when the signal reached a station about 12 km away,
  not corrected for travel time. The true onset is a few seconds earlier on that reading. The
  interval 04:51:10 to 04:51:21 therefore mixes two quantities. The error is a few seconds in 279.
- Chamoli's 57 to 60 m/s is the mean speed down the whole face, not the speed at section P0.
  Descriptive.
- At Bondo the clock times 09:42 to 09:48 are 702 to 1,062 s after the collapse at 09:30:18. The 630
  to 1,020 s beside them in section 7 is a different interval, and is counted from two different
  starts. Descriptive.
- At Bondo the first surge carried 6 to 9% of the debris to the village, not "a few per cent".
  Descriptive.

### Changes after review (2026-12-25 UTC, before any run)

**A10. The ground now goes on well past the observed reach, and leaving it is not stopping.**
Blatten's grid ended at 5.2 km on the path, 0.46 km past the observed reach. A model that never
stops would have been scored as 5.2 km, about 10% too far, which looks like a good forecast.

- Blatten's grid now follows the Lonza to 12.6 km. Kolka's window was extended north, from 36 to 51
  km. Bondo's already went to 19.6 km.
- Every site scored on reach must have ground to at least twice the observed reach. The harness
  refuses to score a site that does not, and a test checks the packs.
- A member that touches the edge has reached "at least the edge". Its reach is scored as infinite,
  which section 8 cuts at the end of the score window. It is never scored as a stop at the edge.
- Baselines are still stopped at the end of the path, which can only help them.

**A11. Chamoli runs on the whole GLO-30 window, not on the corridor.** The registered terrain,
`ch_elev` of the r.avaflow package, has data in only 18% of its window: a corridor drawn around the
path the flow took. Section 5 bars that, and a flow held in by missing cells cannot go wrong
sideways. The model now runs on the GLO-30 window already in the repository.

- Cells are 30 m, not 20 m, and the half-cell pairs are 15 m. The release grid is averaged to 30 m
  and keeps its volume (26,966,893 m3).
- The points either side of the trimlines are two cells away, so 60 m and not 40 m.
- GLO-30 dates from 2011 to 2015 and is smoother than the 2 m survey. Narrow parts of the gorge will
  be less well drawn. That is the price of not telling the model where to go.
- This replaces an earlier plan to rerun Chamoli on a wider window if the flow touched the corridor.

**A12. Blatten runs on the surface from before the collapse.** The registered bed `z.d` is the
failure surface, surveyed after the event (D3). The bed is now the 2024 swissALTI3D crop from the
same archive, averaged to 8 m, with Copernicus GLO-30 further down the valley. The release is laid on
top of it.

- GLO-30 is lowered by 1.27 m to match, with 3.8 m (NMAD) of scatter left, and mixed in over 160 m.
  The seam is at about 7 km, past the observed reach.
- The 2024 surface still carries the glacier, and the release contains that ice too. So the ice is
  counted twice in height, and the release starts on average 20 m too high. That is 1.6% of the drop
  to the valley floor. Taking the ice out would need the survey this entry removes.
- The shape and thickness of the release still come from surveys after the event. Section 5 allows
  that for every site. Blatten is still **not fully blind**, and its result must say so.
- Distances were measured again on the new path. Reach (primary): 4.742 to 4.774 km, was 4.732 to
  4.764. Valley floor: 2.86 to 3.16 km, was 2.78 to 3.08. Drop: 1,540.5 m, was 1,563.9. Mean front
  speed: 35.8 to 77.1 m/s, was 34.8 to 75.1.

**A13. A baseline that states one number is also scored with a spread, and the median counts.** B1
and B3 gave one number each. Under the ranked probability score a vague forecast beats one number
with the same centre, so M4 could have won by being vague. Two additions:

- **B1s** and **B3s** are the same laws with a spread, and the blur of section 6.4 that M4 gets.
  B3s uses the standard error the authors print for the 2/3 law: 0.45 in log10, 141 degrees of
  freedom (table 4). B1's source gives no scatter in its text, so B1s uses the root-mean-square
  residual about the law at the other five sites, Student-t with 5 degrees of freedom. B1 and B3 stay
  as registered. M4 has to beat all of them.
- R3 now also looks at the median. A site is won only if M4's score beats every baseline of the
  family **and** M4's median is no further from the observed interval, in ln units, than the median
  of the best-scoring baseline. The report prints both.

**A14. New baseline B7, an area law fitted to the other sites.** B3 is a law for rock avalanches with
a fixed cross-section, and it stops before the fan at Flat Creek. Beating it there shows nothing
(D5). B7 is `c V^(2/3)`, with `c` and its scatter taken from the other sites, Student-t. It gives an
area without saying where, so it applies directly to each kind of area: the deposit on land at Aru,
the fan at Flat Creek and the footprint at Blatten. It does not enter R7, which scores maps.

Its sites are Aru, Flat Creek, Blatten and Kolka, less the one being forecast. Chamoli and Bondo have
no area on record. Kolka's is 12.7 km2 (Petrakov et al. 2008) to 15.7 km2 (Drobyshev 2006), the whole
zone affected including the mudflow. These areas are not all the same quantity, and the scatter
absorbs that.

**A15. Arrival is judged at one place, Chamoli T3.** Bondo's sensor is at 5.5 to 6.5 km, and Bondo's
primary endpoint is that the avalanche stopped at 3.2 to 3.4 km. The surge that reached the sensor
was a debris flow that began afterwards. A model that gets the primary endpoint right never arrives
at the sensor, so R5 and R6 demanded what R2 and R3 penalised. The arrival at Pra is now descriptive.
R5 and R6 use Chamoli T3 alone.

What may be said is narrower. This replaces the first bullet of "What may be said afterwards" in
section 10:

- R1 to R7 all pass: "On six sites that had no part in setting its friction, M4's forecasts were
  consistent with honest 90% intervals and beat simple baselines at every site. Arrival was tested
  at one place, about 14 to 17 km from the source and 5 to 13 minutes after release." Nothing
  stronger. The p-value and the words "sign test" are dropped: the sites are few and share authors,
  and the wins are not independent coin flips.
- M4's arrival times may drive alert timing only if **R5 and R6 both pass at the same transect**. R5
  alone permits nothing, because a forecast that is wide enough always passes it.
- "Never" now covers any statement about arrivals beyond Chamoli T3, not beyond 29 km.

**A16. Any failure of R1 loses the site.** The harness counted a site as lost only when the coarse
and fine runs disagreed. A site with too few effective members, too much weight at the terrain edge
or too many members still moving could still count as a hit and a win. Now any failure of R1 makes the
site a miss in R2, a loss in R3, no win in R4, and a failure of R5, R6 and R7 where the site enters
them. The harness reads this from a flag and not from the wording of a message.

### Changes after the second review (2026-12-25 UTC, before any run)

**A17. Failing R1 cannot help R4.** R4 averages skill over the six sites. A site that failed R1 was
left out of the sum, so its bad score vanished and a failed R4 could turn into a pass. Now:

- A site that ran and failed R1 adds the lesser of its real skill and 0. It can lower the mean, never
  raise it, and it cannot count as a win.
- A site that was never run has no skill to add. It adds 0 and cannot win. That leaves the sign of the
  mean, which is all R4 looks at, to the sites that ran.

**A18. A flow that arrives at one cell size and never at the other is a disagreement.** This replaces
C12. The coarse and fine runs were compared only where both gave a number, and one such pair was
enough. Eleven pairs of twelve could disagree completely and R1 would pass. Now:

- If one run of a pair gives a number and the other gives none (never arrives, never stops, or covers
  nothing), the pair differs by ln 5 = 1.61. That is the upper end of the score window of section 8.
- For reach, no number means that the run left the terrain. It went at least to the edge, so the pair
  differs by at least ln(end of the terrain / reach of the other run), and that figure is used.
- If neither run gives a number the pair says nothing. It is not counted, so it cannot dilute an error.
  *Corrected by A31: this holds only if neither gives one for the same reason.*
- At least 3 pairs must be left. Below that the error is not measured, and a primary endpoint fails R1.

One pair of twelve with a one-sided "never" gives an error of 0.46, which is over R1's limit of 0.20.
So a single such pair makes a site unresolved, and members whose flow only just reaches a transect
will cause that by chance. This is strict on purpose and makes the test harder to pass. The 3 is a
design choice. Half of the pairs was considered and not used: the design goes down to a friction of
0.001, and members with little friction are expected to leave the terrain at both cell sizes, so a
site could have failed whatever the model did. *A30 says how this applies to an arrival, which is read
at five places.*

**A19. Places along the path are read on the line, not at its vertices.** Each cell took the chainage
of the nearest vertex of the path. Vertices are one coarse cell apart, so on the half-cell grid some
readings of a transect belonged to no cell, and flow that covered them was reported as never arriving.
That happened at Blatten's valley floor and at Chamoli's T2 and T4. Chainage is now interpolated along
the line. Two consequences are fixed at the same time:

- The harness used the floor of section 6.4 when a grid error could not be measured, and said nothing.
  Such an endpoint is now left out of the likelihood, so the site does not inform the others through
  it. It is still scored with the floor, because leaving it out would hide a bad score. The report
  lists it under `grid_error_not_measured`, and prints every measured error.
- Distance from the path is now measured to the line as well. It is never larger than before.

**A20. A member that leaves the terrain has no duration and no speed.** A10 made its reach infinite,
but its mean speed was still its reach at the edge over the length of the run, and its duration was
the time at which the grid had emptied. Neither says anything about where the flow would have stopped.
Its duration is now infinite and its mean speed zero, as for a member still moving at the time limit.
As in C14, such a member gives those endpoints no likelihood.

**A21. A release given as an outline is dug out of the terrain at its real thickness.** Where the
surface still holds the released mass, the harness lowers the ground by the release before laying the
release on it. For an outline it lowered the ground by 1 m, whatever the thickness, so the mass stood
on top of itself. It now lowers it by the uniform thickness that gives the published middle volume.
Bondo, Kolka, Aru and Flat Creek are waiting for outlines and would all have been affected. An
outline must also come with its sha256, which is checked before use.

**A22. The freeze is checked against the code, not only against a version number.** The run now
refuses to start, to resume or to score unless all of these hold:

- The solver and harness files that are running are the same as in the frozen commits, and those
  commits exist. The commit named by the gate report has the same solver files.
- The gate report has not changed since the freeze.
- Every registered event has its inputs and its observations in the freeze record.

A second freeze is refused once forecast members of that solver version are on disk. *A35 adds
`uv.lock`.*

**A23. Blatten's 2024 surface is in the repository.** Section 4 calls swissALTI3D proprietary and says
such files are never committed until the owners answer. `blatten-2025/terrain.tif` contains a crop of
it, averaged to 8 m. A12 brought it in without saying that this departs from section 4. The basis is
the licence of the archive the crop was taken from: Zenodo record 21511788 is CC-BY-4.0 (record
metadata `580f0d87...40a6`, in `reports/runout_benchmark/evidence/ledger_chamoli_blatten.txt`), and
the README of the packs names swisstopo as the source. swisstopo's own catalogue entry still says "proprietary" (`f2e87449...ff5b`,
same ledger). The review reports that swisstopo's terms of use allow redistribution with the source
named. This project has not fetched and hashed that page, and it should before the freeze.

### Changes after the outlines were traced (2026-12-25 UTC, before any run)

Section 7 says that outlines digitised blind replace published figures. They now exist, in
`data/benchmark/observations/`. **The two tracers were AI agents working separately, not human
analysts.** The one that froze the lines was an AI agent too, and no person has checked them (D15).

**A24. Flat Creek 2015, fan area (primary): 4.75 to 7.27 km2, was 5.0 to 9.6.** Section 7 keeps the
published 8 km2 until a blind outline replaces it, and A8 set a wide interval while waiting. The
frozen outline covers 5.98 km2. The interval runs from the ground inside both tracers' inner lines to
the ground inside either one's outer line, so it holds their own uncertainty and not only the
difference between them (5.47 to 6.59).

**The published 8 km2 lies outside this interval.** Neither tracer reached it, and a separate
measurement from the same scenes gave 5.85 to 6.55 km2. The paper does not say where its 8 km2
begins, and it may include part of the gorge. The report prints this beside the score. The harness
counts ground below 1,263.8 m, as before, and 0.12 km2 of the frozen outline lies above that.
The interval was measured without that height limit. Below it, on the pack's grid, the same two lines
enclose 4.73 and 7.02 km2, so the registered upper end is about 0.25 km2 (3.5%) generous. It is kept,
and a person should settle it before the freeze.

**A25. Aru, deposit area on land (primary): 7.3 to 9.0 km2 is kept.** The outline gives 8.26 km2, and
the tracers' own uncertainty, 7.69 to 8.85, lies inside the interval of A7. It is not narrowed to the
outline, because tracer A's blindness is not certain at Aru. A took the event date from a record that
also prints the published 8 to 9 km2, and nothing shows how much of it A read. The report prints that
beside the area score and the footprint score.

**A26. Traced footprints, and Aru's area on land, are scored only on the ground that was traced.** The
outlines leave out the source, and most of the path at three of the four events. As the harness was
written, a correct model would have been penalised for flooding the upper valley.

| Event | Zone | Scored cells |
|---|---|---|
| Aru, July 2016 | EPSG:32644 | east of 616,715 m, on land |
| Flat Creek 2013 and 2015 | EPSG:32607 | north of 6,838,532 m |
| Kolka | EPSG:32638 | north of 4,732,785 m and south of 4,746,380 m |

Each upstream limit is midway between the two tracers' cuts. The northern limit at Kolka is the gorge
entrance, below which nobody traced the mudflow. A cell is scored if its centre is inside. Cells
outside count neither for nor against a forecast, whether it comes from M4 or from a baseline.

- The limit at Aru also applies to the area on land, for M4 and for the area-filling baselines B3 and
  B3s. B7 states an area without saying where it lies, so no limit can apply to it.
- Flat Creek's fan area keeps the region it had. Reach, arrival, duration and speed have no limits,
  and neither do Blatten and Chamoli.
- The outline is good to two cells either side of its edge (section 8). The limit is not an edge of
  the deposit, so the outline does not fade there.
- The limits are observations. They are in `observations.json`, which the forecast runner cannot
  open, and in `protocol.json`.

On the real grids, a forecast equal to the outline gets the same score whether or not it also floods
every cell outside the limits. Without them that flood would add 187 km2 of error at Flat Creek 2015,
363 at Aru and 690 at Kolka. The frozen outlines lie inside the limits, except for 0.003 km2 at Flat
Creek 2015 (cells of 20 m).

**A27. The harness scores only the frozen outlines.** It merges every shape in an outline file, and
the files in `data/benchmark/observations/lines/` hold several lines each. A pack that names any
traced file outside `data/benchmark/observations/outlines/` is now refused, as is a frozen file with
more than one shape. The hashes in the packs are those of `SHA256SUMS`.

**A28. What the outlines do not settle.**

- Bondo has no footprint score. The two tracings of the rock avalanche overlap by 0.68, under the
  limit of 0.7 fixed beforehand, and no area is published. The two lines end 690 m apart, so they do
  not sharpen the reach of 3.2 to 3.4 km either. That endpoint does not change.
- Kolka's source is still not traced, because neither tracer drew the cirque. The missing source
  outline goes on blocking the event. So do those of Bondo, Aru and Flat Creek.

**A29. Notes on figures that do not change.** No interval in this entry moved.

- *Kolka, reach (primary).* The figures mix two kinds of distance. 18 and 19.5 km are along the path,
  19 km is horizontal, and the kind of the 20 km is not stated. The harness measures along its own
  path. The report says so beside the score.
- *Kolka, duration (in the likelihood).* **The whole motion is meant, not the strong phase alone.**
  Section 7 calls the 385 s the "strong phase"; that label is wrong. Drobyshev 2006 reads 16:09:05 as
  the start of the movement. The next 76 s, of "notable" growth, are the acceleration, and the 309 s
  after them are the "substantial" part. Its table counts 385.62 s "from the motion onset" over
  19,500 m. The paper calls this reading a hypothesis. The model's duration also starts at release, so
  the two are the same quantity, and 355 to 415 s stays. It was not widened to take in 309 s.
- *Chamoli, time zero.* 04:51:10 UTC is an arrival at a station about 12 km away, and 04:51:13 to
  04:51:21 is corrected for travel time. They are pooled as if they were one quantity (A9). The
  difference is a few seconds, small beside the interval of A2.
- *Bondo, first surge at the village (not scored).* 702 to 1,062 s after the collapse, with 6 to 9% of
  the debris flow (A9).
- *Chamoli, 57 to 60 m/s (not scored).* This is the mean speed down the whole face, not the speed at
  section P0 (A9).
- *Blatten, 92 s (not scored).* The time of the second run-up follows the force of the whole mass and
  not the front, like the 70 s of A5.
- *Kolka, footprint.* Between 4,733.0 and 4,734.3 km N the east side lies in shadow, and about 0.13 of
  the outline's 7.17 km2 follows no visible edge there. The report says so beside the score.

### Changes after another review of the harness (2026-12-25 UTC, before any run)

**A30. An arrival is compared place by place between the coarse and the fine run.** A transect's
position is uncertain, so an arrival is read at five places. The grid check took the mean of the five
first. That mean is infinite as soon as one place stays dry, so a flow that reached four places of five
looked like one that never came. If the other run also missed a place, the pair counted as "neither
gives a number" and was left out. Two cases gave an error of 0:

- the coarse run reaches four places and the fine run none;
- both reach four places, and one of them three times later.

Now each place is compared by itself, by the rules of A18, and **the pair differs by its worst place**.
A pair is left out only if no place can be compared. So one pair of twelve in which one run reaches a
place and the other does not gives at least 0.46 and fails the site, as A18 meant.

What this does to the error:

- The figure for a pair that was already compared can go up and cannot go down. The worst of five ratios
  is never smaller than the ratio of the means. (No transect lies inside a release, so arrival times
  are above zero.)
- Pairs that used to be left out now count, and also count towards the 3 that A18 needs. If such pairs
  agree well, the error over all pairs can come out lower than before, or be measured where it was not.
  They are real comparisons, so this is accepted.
- The error also widens the blur of section 6.4. A larger error that stays within R1's limit therefore
  gives a wider forecast, which makes a miss in R2 less likely. It also lowers the 5th percentile, so
  **R5, the rule on late warnings, is easier to pass**, and it can improve the score that R3 and R4 use
  when a forecast is off centre. The widening is as registered; what is new is the larger error.
- **A site that failed R1 under 1.3.0 can pass it now**, if its partial pairs agree well enough to
  bring the error down or to reach the 3 pairs. A reviewer built such a case. In 2,666 random sets with
  partial pairs none went that way, and 1,534 went from passing R1 to failing it.

The limits of 0.10 and 0.20 and the 3 pairs are unchanged. Only arrivals have more than one reading.
Reach, area, duration and speed are compared as before.

**A31. Covering nothing and leaving the terrain are opposite results.** A18 and `protocol.json` said
that a pair says nothing if neither run gives a number. The harness was stricter: if one run covers
nothing, so its reach is 0, and the other leaves the terrain, so its reach is infinite, it counts a
difference of ln 5. The harness is right and the text was wrong. A pair says nothing only if both runs
fail to give a number for the same reason. The code did not change.

**A32. The 0.5 m wet depth really does choose the likelihood members.** C8 says so, and the harness did
not do it. It read the runs at 0.5 m, but used the grid error, the blur and the list of usable
endpoints of the depth being scored. Where the grid error differs between depths, the evaluations at
0.1 and 1.0 m therefore drew other members. They were looked for on disk by number, and the runs made
for the 0.5 m members were found and used instead, with the wrong friction beside them. This touched
only the sensitivities at the two other depths. Now:

- The 0.5 m depth supplies everything that goes into the choice.
- If no endpoint has a measured grid error at 0.5 m but one has at the depth being scored, there is
  nothing to choose more members with. The site then informs the others through its first stage alone.
- Every run is saved with its friction, entrainment and volume. A file whose values are not those of the
  member it is wanted for is refused, and so is one that does not say. This is checked whenever a run is
  reused and when the forecast members are scored.

**A33. R1 fails on an input that is not a number.** The checks asked whether a limit was broken. Any
comparison with "not a number" is false, so a site with such an effective sample size, edge weight,
time-limit weight or grid error passed. They now ask whether the limit is kept. The limits are the same.

**A34. R3 reports the bad score of a site that failed R1.** The mean skill printed with R3 counted such
a site as 0, which hid how bad it was. It now adds the lesser of its skill and 0, as in R4 (A17). A site
that was never run adds 0. The verdict cannot change: the mean is only looked at when all six sites are
won, and a site that failed R1 cannot be won.

**A35. The freeze covers `uv.lock`.** The file names the version of every package the harness uses. Its
hash is now in the freeze record, and a run or a score is refused if the file has changed. The check
does not look at what is really installed, so whoever runs the benchmark has to install from the lock
file.

### The five analyses that were missing (2026-12-27 UTC, before any run)

All five are part of `serac benchmark evaluate`. Each result says whether it is primary or a sensitivity,
and **none can change a verdict of R1 to R7**. The registered text leaves choices open in each. The
choices are below, and all of them are design choices. What lacks an input is reported as "not
evaluated" with the reason, and never as a pass.

**A36. Pooling within one class (section 6.2). A sensitivity.** Each site is forecast from the other sites
of its own class, with the registered hyperpriors, tier A and the 0.5 m depth.

- The classes are those in `protocol.json`: Chamoli, Blatten and Bondo; Aru and Flat Creek; and **Kolka
  alone**. Section 11 speaks of two classes and section 3 describes Kolka as neither of the other two.
  The two documents did not agree, and the label in `protocol.json` is kept because it needs no new
  judgement. Kolka is therefore not evaluated here.
- A site with no other site in its class, or none that was run and says something, is not evaluated.
  Otherwise the forecast would only show the hyperprior.
- Aru and Flat Creek each learn from one site. Such a forecast is close to the hyperprior too, and should
  be read that way.
- R2 to R7 need six sites, so no rule is applied. The report gives misses, wins over the baselines and
  mean skill for each class, and the same counts for the primary result. This is also the report "within
  class" that section 3 promises. A site that fails R1 is a miss and no win, as in A16.
- Chamoli counts as a hit, or as a win, only if it is one on the recorded interval and again on each reading of
  A2 alone. A2 calls the recorded interval easy to hit. The report gives both readings and names Chamoli under
  `turns_on_a_reading` if they disagree. Skill is taken on the recorded interval, as A2 says of scores. (Added
  later the same day, after a review by an AI agent found that these counts used the recorded interval alone.
  No verdict was affected, and there was still no M4 result.)

**A37. Without the members that have no entrainment (section 6.3). A sensitivity.** "With" is the primary
result. "Without" gives those members, a quarter of the design, no weight anywhere: not where friction is
learned, not in the forecast, and not in flat friction (B6). The runs, the likelihood members and the
blur stay the same. If a forecast needs more members, only members that entrain are drawn. All six sites
take part, so the rules are applied and any verdict that differs is listed.

**A38. The depth of Blatten's deposit (section 8). A secondary endpoint; no rule uses it.** Thickness at
the end of each run is scored cell by cell against the surveyed raster.

- *Union of observed and forecast deposit*: cells where the survey, or any member with weight, has at
  least the wet depth. A member of little weight that spreads far adds many cells that are nearly right,
  and that lowers the mean. So the report also gives the score summed over the cells, which does not
  fall that way.
- *Blur*: the floor of 0.35 with, in quadrature, the grid error of section 6.4. That error needs one
  number for each run. It is the mean thickness of what the run left, over cells with at least the wet
  depth. If it cannot be measured the floor is used and the report says so, as in A19. It does not enter R1.
- Section 9 names no baseline for depth. The score is printed beside flat friction and beside a forecast
  that leaves nothing, on the same cells.

**A39. Rule R8, the consistency check on Langtang (section 15). Not blind, and not validation.** Its three
conditions and their limits are as registered.

- *Observed*: the arrival intervals of the event record at the freeze, which count from the origin time
  that USGS gives. The model counts from release. The two are taken as the same moment.
- *Volume*: the record gives a public range and no best value. The lowest figure in it on 2026-12-27 is 10
  million m3 and the highest 490. Volumes are drawn log-uniformly over the range in the record at the
  freeze, on the design's own points. The registered factor of 0.25 to 4 is too narrow for a range of 49
  times. A uniform draw would put three quarters of the weight above 130 million m3, more than most of
  the published figures. Larger volumes tend to go further, so that choice would have made the first
  condition easier.
- *Population*: all six sites, tier A, registered spread. If any site was not run, R8 is not evaluated. A
  site that ran and fits no member is passed over, as in C14, and the report names it.
- *Runs that fail R1 cannot pass R8*, in line with A16. This makes R8 harder than section 15 says. The
  limits are those of R1, with two readings. The grid error is the worst of the four arrivals. Weight at the
  edge of the terrain counts only for a member that had not yet reached every reading of the last
  transect: a flow that passes the last transect and then leaves hides nothing. A failure for one of
  these reasons is a failure of the runs, and the report says which it was.
- The probability of arrival within six hours comes from the blurred forecast, like every other. Runs
  must last at least six hours.
- *Not evaluated* also if a gate blocks arrival at Langtang, or if the event pack, the terrain or one of
  the four arrivals is missing, or if the record is not the frozen one.
- Langtang is run by `serac benchmark evaluate` itself, after the primary result and the sensitivities
  are complete and written. `serac benchmark run` still refuses it.

**A40. Friction conditioned on Langtang and tried on the six sites (section 15). A sensitivity that is not
blind and decides nothing.** The question is whether friction tuned on Langtang transfers.

- *The friction itself is carried over*, as if Langtang and the site shared one. Treating Langtang as one
  site of the population was not chosen: the registered spread between sites would widen the forecast
  until it could hardly miss, and that would answer another question.
- A finite set of members cannot carry one exact value. The site's friction may differ from Langtang's by
  one spacing of the 128 members, root-mean-square: 0.58 in ln mu and 0.41 in ln xi.
- All four arrivals enter together. They come from one flow and are not independent, so the friction found
  is narrower than it should be. An arrival whose grid error could not be measured is left out and named (A19).
- Langtang gets no members beyond its 128 (section 13). The report gives their effective sample size and
  says if it is under 20. If no member explains the arrivals, the analysis is not evaluated.
- The report sets misses, wins and skill at the six sites beside those of the primary result. Chamoli is counted
  as in A36.

**A41. The freeze covers what A39 and A40 read.** The hash of Langtang's event record is now in the freeze
record, and so is the code that reads event records. An event pack for Langtang that is added after the
freeze is not used. `serac benchmark status` says if there is none.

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
depth and tier A, and reused for the depth sensitivities, which would otherwise triple the runs. *The
harness did not do this until A32.*

**C9. Kolka's H/L.** The baselines use a drop of 3,000 m, from the headwall at about 4,300 m to about
1,300 m at Karmadon, over the 18 to 20 km of A6.

**C10. B6 is not one of the baselines in R3 (2026-12-25 UTC).** Section 9 lists B6 under "everything",
and R3 says "every baseline of that family". B6 is M4 with nothing learned from other sites, so it is
the same model. Whether learning helps is what R4 asks, with a limit of its own (4 of 6). Requiring
it in R3 as well would turn that limit into 6 of 6. The report still prints B6's score at each site.

**C11. What B1's law is a law of (2026-12-25 UTC).** The original of Lucas et al. 2014 has now been
read. `V^-0.0774` is their fit to an effective friction, which they distinguish from the ratio of drop
to length. For that ratio they give `1.2 V^-0.089`. B1 uses the first as an energy line, as
registered. For the volumes here the two differ by at most 3.4%, so B1 is kept.

**C12. Pairs in which one run leaves the terrain (2026-12-25 UTC).** *Replaced by A18.* The coarse and fine runs are
compared where both give a finite answer. A pair in which either run leaves the terrain is not
compared for reach. The weight of such members is limited by the 5% rule of R1.

**C13. What the grid check covers.** "Twice the observed reach" is measured along the path. Flow that
leaves the window sideways is caught by R1 and by A10.

**C14. A site no member can explain (2026-12-25 UTC).** Since A10, a member that runs off the terrain
gives the observed reach no likelihood. If that is true of every member, the site prefers no friction
over another and is left out of the population for the other sites. The report says so. The site is
still judged itself, and its forecast can hardly contain the observation.

**C15. A deposit is not the same as a flooded area (2026-12-25 UTC).** Section 8 compares the
probability of inundation with the mapped outline. The outlines at Aru and Flat Creek show debris left
behind, and Kolka's shows path and deposit. Flow that crosses traced ground and leaves nothing visible
therefore counts as an error. The registered comparison is kept. These footprints are secondary, and
no rule uses them: R7 is judged at Blatten and Chamoli.

**C16. Verdicts that turn on a design choice (2026-12-27 UTC).** Section 11 says that a verdict which changes
when the spread is halved or doubled is reported as dependent on a design choice. The report now lists, for
every sensitivity that applies the rules, which of R2 to R7 come out otherwise. The primary verdict stands.

**C17. Langtang's event pack (2026-12-30 UTC).** The protocol fixes GLO-30, 60 m cells and the four transects.
The rest are choices:

- *Terrain*: averaged to 60 m, as Flat Creek's was to 20 m. The window is the grid of the project's area
  `lhende-khola-trishuli`, 63 by 69 km, which existed before the benchmark. It goes about 9 km past the last transect.
- *Path*: from the cell at or above 5,200 m nearest the published position, the rule used at Aru and Kolka. That cell
  is at 5,577 m, because the published position lies that high on this terrain. Where the path starts shifts every
  chainage alike and moves no transect on the ground.
- *Transects*: the points of the project's area, 9 to 42 m from the path. Each span is plus or minus 0.5 km, as at
  Bondo's sensor, and the 69 to 535 m between the mapped place and the point.
- *Rock share*: 0.65 to 0.9, the range of the event record. The harness uses the middle, and only for density.
- *Hollows in the gorge* are up to 51 m deep on the path and are kept, as in the other packs. They can hold back a
  flow and delay arrivals. Along much of the first 45 km GLO-30 is itself filled from older products.

## Disclosures

**D1. The harness and the observations share an author.** Section 14 says the harness is written
without reading an observation file. The same session wrote the harness, read the papers and built
the packs. The code keeps them apart (`serac.benchmark.runner` cannot open `observations.json`, and a
test checks that), but the author was not blind. *Since 2026-12-27 a freeze asks `packs.py` for the names and hashes of
the files an event is scored with, and `target.py` whether Langtang's pack fits its event record. It gets no outcome
from either.*

**D2. Baselines were scored before the freeze.** They do not use the solver, and running them was
part of this task. Whoever runs the solver can therefore see what M4 has to beat
(`reports/runout_benchmark/baselines.md`).

**D3. Blatten's terrain holds knowledge from after the collapse.** Section 4 leaves open what the
published surface `z.d` contains. It is the failure surface: the released mass is already taken out
of it, and the rockfall that loaded the glacier is in the release grid. So the shape of the scar
comes from a survey made after the event, which section 4 otherwise bars. The corridor below the
scar is the 2024 surface. This should be read with Blatten's result. *Since A12 no
run uses `z.d`; what remains is the outline and thickness of the release.*

**D4. Blatten hashes.** Section 17 says the hashes of the files inside the Blatten archive were in a
ledger. They were not. They are now in `reports/runout_benchmark/evidence/ledger_harness.tsv`.

**D5. The baselines miss what they are meant to describe in some places.** B3 stops at 2.6 km on
Chamoli, before the first trimline at 2.9 km, and at 3.1 km on Flat Creek, before the fan at 6.7 km.
It is applied as registered. Beating it at those two sites says little. *A14 adds a baseline that can
compete there.*

**D6. How much a perfect model could win by.** The error added to every M4 prediction (section 6.4)
leaves a score that no model can go below. With the intervals first registered, Chamoli's best
baseline scored 0.097 and the floor was 0.075, so R3, which needs a win at all six sites, could fail
there for a good model. With the span of A2 the two are 0.268 and 0.174. On the seismic reading alone
the baseline still scores 0.09, so the problem remains and R3 is judged on that reading as well. The
table is in `reports/runout_benchmark/baselines.md`. *After A10 to A14 the best baseline and the floor
are: Aru 0.235 and 0.054, Blatten 0.128 and 0.023, Bondo 0.479 and 0.025, Chamoli 0.269 and 0.174,
Flat Creek 0.456 and 0.108, Kolka 0.374 and 0.027. D14 has the later changes.*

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

*Corrected 2026-12-25 UTC.* Section 13 used guesses for the grid sizes. With the grids now in the
packs, the same formula gives 344 core-hours for the six sites at 192 members each and 574 at 384,
without Langtang and the shakedown. (Flat Creek 2013 and 2015 are both counted.) It assumes that every
cell is stepped to the time limit. The solver only steps the wet part of the grid, so the true cost is
lower, by an amount nobody has measured. Section 13 already says the cost is to be measured before
the freeze and that above 120 core-hours every event shrinks alike. That measurement is now needed,
not optional. A pair at half cell size on Blatten also needs an estimated 1.3 GB of memory.

*Measured 2026-12-27 UTC: see D18.*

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

**D10. The strongest claim cannot be reached until Chamoli's T3 time is settled.** R3 needs a win at
all six sites under both readings of A2. On the seismic reading B5 scores 0.092. A forecast with only
the 0.20 blur beats that only if its median is near 310 to 380 s. R6, checked under both readings,
needs a median of 456 to 517 s. No forecast does both. So "R1 to R7 all pass" is out of reach however
good the model is, and the best possible outcome is "inconclusive" for R3 or R6. This was true from
A2 on and was not said. The way out is to settle the time (Cook et al. 2021 in full, or the original
PlanetScope scenes) before the freeze, not to choose a reading.

**D11. A10 to A16 were written knowing the baseline scores, and no M4 result.** Nobody could know an M4
result, because none exists. A13, A14 and A16 make the test harder for M4. A10 and A11 remove ways to
look right by accident. A15 removes a demand that contradicted another, and narrows the claim to match.
A12 moves Blatten's observed reach by 10 m. The best baseline's score on the primary endpoint fell at
Aru (0.868 to 0.235), Flat Creek (1.645 to 0.456), Kolka (0.550 to 0.374) and Blatten (0.146 to
0.128), and hardly moved at Bondo and Chamoli. Sources and hashes are in
`reports/runout_benchmark/evidence/ledger_amendment_v1_1.tsv`.

**D12. Some registered analyses are not written yet.** `serac benchmark evaluate` used to say that it
reports every sensitivity. It reports the spread halved and doubled, tier F, and the wet depths of 0.1
and 1.0 m. These are registered and missing:

- pooling within one class of event only (section 6.2);
- results with and without the members that have no entrainment (section 6.3);
- the score of deposit depth at Blatten (section 8);
- rule R8, the consistency check on Langtang (section 15);
- friction conditioned on Langtang's arrivals and used at the six sites (section 15).

They have to be written before the freeze, because A22 stops the harness from changing after it.

*Closed 2026-12-27 UTC: all five are written and tested on synthetic outcomes (A36 to A40). D17 says what
two of them still need before they can give a result.*

**D13. A17 to A23 were written knowing the baseline scores, and no M4 result.** No M4 result exists.
A17 and A18 make the test harder for M4, and A22 makes it harder to change anything afterwards. A19 and
A21 correct what a run would have reported or started from, and A20 removes likelihood a member had not
earned; none of the three has a known direction. No threshold was loosened, and no baseline score
changed.

**D14. A24 to A29 were written knowing the baseline scores, and no M4 result.** No M4 result exists.
The best baseline improved at both sites whose primary score moved, so M4 has more to beat there.

| Primary endpoint | Baseline | Score before | Score now | Why |
|---|---|---|---|---|
| Aru, area on land | B3 | 0.868 | 1.609 | ground above the limit no longer counts: median 3.42 to 1.63 km2 |
| | B3s | 0.502 | 0.766 | the same: median 3.37 to 1.58 km2 |
| | B7 (best) | 0.235 | 0.207 | refitted: median 11.87 to 11.23 km2 |
| Flat Creek, fan area | B3 | 1.645 | 1.624 | new interval |
| | B3s | 1.382 | 1.328 | new interval |
| | B7 (best) | 0.456 | 0.288 | new interval; the forecast is the same 4.00 km2 |

B7 is fitted to the other sites' areas, and the middle of Flat Creek's interval fell from 6.93 to 5.88
km2. Its coefficient elsewhere went from 97.8 to 83.0, and its secondary score at Blatten from 0.128 to
0.098. The floor below which no M4 score can go fell at Flat Creek from 0.108 to 0.075. The best skill
M4 could reach there went from 0.76 to 0.74, and at Aru from 0.77 to 0.74. Primary scores at Blatten,
Bondo, Chamoli and Kolka did not change. Footprint scores for Aru, Flat Creek and Kolka are new. No
threshold or rule changed.

A26 helps any forecast that floods the upper valley, and a correct one has to. A24 narrows an interval
around an area below the published one, which favours a model that spreads less. That direction was
known when it was decided, but not what any runout model would give.

**D15. Who traced the outlines.** Two AI agents working separately, not human analysts. A third froze
the lines by a rule committed before any overlap was computed (`FREEZE_RULE.md`), and another audited
them. All of these agents may share the same habits, so their agreement is weaker evidence than that of
two people would be. Their blindness to published areas is their own account. The evidence, including what
is uncertain about tracer A, is in `OBSERVATION_CHECK.md`. No person has checked a line.

**D16. A30 to A35 were written knowing the baseline scores, and no M4 result.** No M4 result exists. AI
agents found the faults and wrote the changes, every review so far was by AI agents too, and no person
has reviewed them. No threshold was loosened. A33 can only make the test harder to pass. A30 does so in the cases it was written for,
and can go the other way as it says: it can make R1, R2 and R5 easier to pass. A31 and A35 change no result, and A34 changes a printed figure and no
verdict. A32 changes only the sensitivities at 0.1 and 1.0 m. The baselines were computed again and no
score changed. A review by another AI agent then led to two more refusals, which change no rule: a
second freeze over any scored run left on disk, and any run that changed after it was hashed.

**D17. A36 to A41 were written knowing the baseline scores and Langtang's outcome, and no M4 result.** No
M4 result on this benchmark exists. The author, an AI agent, has read the arrival intervals and the public
volumes at Langtang, and what this file and the protocol say about the range study there. Every test uses
synthetic outcomes. No threshold was loosened, and no baseline score changed.

- **R8 and the Langtang friction cannot give a result yet.** No event pack for Langtang exists. It needs
  terrain, a source outline, the traced path and the four transects on it. The outline has to come from
  someone who has seen no model output, like the others. If the freeze is made without the pack, both stay
  "not evaluated" for good.
- **R8 needs all six sites**, so everything that blocks a site blocks R8 too. Gates G5, G6, G7 and G10
  block it as well.
- **These analyses can add many runs.** Three of them draw extra members of their own where weight is
  thin: up to 128 for each of six sites without zero entrainment, six with Langtang's friction and five within
  class. That is at most 2,176 runs, next to 2,304 for six sites at the 384 members of D7. Langtang adds 128
  members, 12 pairs and up to 128 more. This belongs in the cost that D7 wants measured before the freeze.

**D18. The cost was measured on made-up valleys, for solver v0.6.0 (2026-12-27 UTC, before any run).**
Section 13 asks for "the idealised cases", and section 12 bars any benchmark event until the gates hold. So no
event's terrain or release was opened, and the timing kept processor time, steps and counts of cells only. Each
valley has an event's grid, cell size, time limit and volume, and the ends, length and drop of its path. The
rest is invented. How much of the grid gets wet comes from the made-up flow; at the real event nobody can know it
without running the model. The record is `reports/runout_benchmark/cost_v0.6.0.json`, written by
`scripts/runout_benchmark_cost.py`.

| Core-hours, all events, shakedown and Langtang | Runs + pairs | Low | Central | High |
|---|---|---|---|---|
| Table of section 13, no top-ups | 1,504 + 100 | 32 | **65** | 128 |
| With the top-ups D7 expects | 2,656 + 100 | 50 | **100** | 191 |
| With every top-up of the new analyses (D17) | 4,960 + 100 | 85 | **168** | 309 |
| With every top-up the harness can draw | 9,184 + 100 | 151 | **298** | 540 |

- **The registered design stays.** The measured total of section 13's table is under 120, and so it is with the
  top-ups D7 expects. The high end of both is over. If a new measurement goes over, every event drops to 64 + 32
  members and 8 pairs: 36 core-hours (18 to 73) on the first line.
- **Section 13 does not say whether top-ups count towards the 120.** That matters only from the third line on. It is
  left open here. The smaller design would not solve it: with every top-up of the new analyses it still needs 139.
- Blatten, with 8 m cells, is about 40% of the first line, and Kolka about a quarter. The 100 pairs are a third.
- *How it was extrapolated.* A run was stopped after about 90 s of processor time, or 120 s at twice the cell size.
  33 of 357 were: 20 at the event's cell size, 12 at half of it and one at twice. For the first 32 the same member at
  twice the cell size, which finished, says how many steps are left and what they cost. The last one is taken to
  go on to its time limit.
- **The rule comes out too low in the mean.** It was tried on 57 runs that did finish. The middle case is right to
  within 4%, but the actual cost is 1.18 to 1.27 times the extrapolated one in the mean, because one member at Bondo's size,
  on two grounds, came to rest at the larger cells and went on at the smaller. It cost 6 to 8 times what was
  expected. A total is a sum, so the mean counts. **The central values above are therefore raised by the mean error, and
  a freeze goes by them.** Without that they are 54, 85, 143 and 256. Weighted by cost the error is only 1.04 to 1.08.
- *What the trial cannot show.* Only runs that finished can be tried, and the rule is used on the long ones that did
  not. Of the 57, 52 were at the event's cell size and 5 at half of it, where 12 of the stopped runs are.
- *The range* adds everything up in one direction: two standard errors over 32 members, two standard errors of the
  extrapolation, and the dearer ground. The correction of the central values does not move it.
- *Not covered.* Members drawn later gather around the friction that fits, which may cost more or less than the
  design's mean. Laying out a site, saving a run and scoring are not timed. The laptop had a load of 5 to 59 on 10
  cores, and the same small run took from 0.05 to 0.12 s.

*What changed after a first measurement.* The first one, earlier the same day, was made before side outflow was
merged. That changed the solver's code and not its version. It gave 60, 93, 160 and 284 core-hours, without the
correction above. All 357 runs were timed again with the merged code; every run that finished both times took the same
number of steps. Two choices about the method were made after seeing numbers. In the first round the range had multiplied every stopped run by the
worst error seen (1,321 core-hours at the high end), and that was replaced because a sum does not go wrong by its worst
member. In the second, the mean error was at first also applied to the one run without a guide, and it entered the ends of
the range through the ratios between cell sizes. That gave 65, 101, 169 and 301, with a high end of 123 on the first
line. A run cannot be expected to cost more than going on to its limit, and a correction upwards must not lower the high
end, so both were undone. The decision is the same in every version.

**What a freeze checks since then.** `serac benchmark freeze` also refuses in these cases:

- a registered analysis is not written;
- the cost record is missing, was made with other solver code, or is over the budget. The totals are added up again from the
  cost of a member, with the protocol's own design and budget. A record whose totals differ is refused, for example after
  an amendment to the smaller design. The record holds every run, so `report` can add it up again without timing anything;
- a scored event's pack is incomplete, or a file it names is missing or is not the hashed one. That includes the outline and the
  deposit raster it is scored with. They are hashed and not read;
- Langtang has a pack that contradicts its event record, lacks one of the four transects, or stops its runs before
  six hours. Before this, such a pack passed, and the fault came out only after all six sites had been run.

It goes ahead, and says so, without the 2013 twin at Flat Creek, which section 4 lets be dropped, without a Langtang pack
or record (A41), and where a gate stops a site's primary endpoint or Langtang's arrivals. This changes no rule and no
score. AI agents wrote it and reviewed it, and no person has reviewed it.

**D19. Langtang's pack was made knowing its outcome (2026-12-30 UTC).** The author, an AI agent, had read the arrival
intervals in the event record, and statements in this repository that earlier runs of the runout model stop short
there. It could not have drawn the source outline and did not. The path is computed by the registered tracer. Paths
from other starts nearby and on two other grids run down the same valley. D17 says that no pack exists; now only the
source outline is missing. The cost of D18 was measured on a window of 1024 by 879 cells. The pack has 1143 by 1053,
a third more, and the cost was not measured again.

**D20. With solver v0.7.0 the measured cost is over the budget (2026-12-30 UTC, before any run).** Timed as in D18, on the same made-up valleys. No
event's terrain or release was opened. The record is `reports/runout_benchmark/cost_v0.7.0.json`. v0.7.0 is proposed and the owner has not accepted it.

| Core-hours, all events, shakedown and Langtang | v0.6.0 (D18) | v0.7.0, low | Central | High |
|---|---|---|---|---|
| Table of section 13, no top-ups | 65 | 21 | **145** | 431 |
| With the top-ups D7 expects | 100 | 30 | **224** | 629 |
| With every top-up of the new analyses (D17) | 168 | 49 | **380** | 1,023 |
| With every top-up the harness can draw | 298 | 84 | **668** | 1,749 |

- **The budget is not moved.** Section 13 says what follows if this measurement stands: every event drops to 64 + 32 members and 8 pairs. That design costs 83 (12 to 252)
  without top-ups and 161 with those D7 expects. The protocol still has the larger design, so `serac benchmark freeze` refuses v0.7.0. Changing it, or timing again, is the owner's choice.
- **How busy the machine was.** It has 10 cores and other projects were running. The load was 5.9 to 32.1, median 11.3 (D18: 4.8 to 59.3, median 6.9). The first
  117 runs were timed four at a time by this project itself, at a load of up to 32. The other 240 were timed one at a time, at a load of 6 to 18. The fixed small run took
  0.058 to 0.162 s, median 0.091 (D18: 0.054 to 0.123, median 0.073).
- **The figure is probably too high for that reason, and by more than the slower clock.** A run at twice the cell size is stopped after 120 s. Four of Blatten's (members 4, 6, 12
  and 24) reached that, where v0.6.0 finished them in 67 to 100 s. A run of that size that does not finish has nothing to be compared with, so the rule takes it to go on to its time limit, and Blatten's mean
  member goes from 354 to 1,154 s. That alone is more than half of the excess, and why the range is so wide.
- **What it might be on a quiet machine.** These are calculations and not measurements, made after the total had been seen, and no decision may rest on them. If those four runs finish at the number of steps they had with
  v0.6.0, at their own pace (125 to 160 s): 95 core-hours, and 144 with the expected top-ups. If also every run is scaled to the fastest of the small runs: 69 and 107. By the same scaling v0.6.0 would need 44 and 67.
- **So nobody knows yet on which side of 120 the first line lies.** With the expected top-ups it is above in two of the three readings. v0.7.0 is dearer in any case: in 310 runs that finished with both, with the
  same number of steps, it used 1.24 times the processor time in the median and 1.38 times in the sum, part of which is the busier machine.
- No run was timed again after the total was known, because choosing which to repeat would choose the answer. A fair repeat times all 357, one at a time, on a machine doing nothing else.
- As in D19, Langtang's pack has a third more cells than the window timed here.

**D21. The cost of solver v0.7.0 is timed again, and this says beforehand which runs count (2026-12-31 UTC, before any run of the repeat).** The owner asked for the repeat
after seeing D20's total and its rough corrections. So this is not blind to the first answer, and the rule below leaves no choice open once the timing starts.

- **All 357 runs are timed again**, one at a time, into a new folder. None of D20's is reused. Members, valleys and caps are unchanged.
- **A run counts if the machine was quiet just before and just after it**: the median of five fixed small runs is at most **0.067 s** both times. The fastest small run of D20 took 0.058 s.
  The bound was chosen from the small runs alone. A run that does not count is timed again, whatever its own time was, and is kept in the folder `not_quiet`.
- **No cost is printed or added up before all 357 count.** The script is `scripts/runout_benchmark_cost_quiet.py`.
- **The result replaces D20's as the measurement, whichever way it comes out**, and D20 stays here as it is. If it is over 120 core-hours, what section 13 says follows.
- **It stops after 72 hours.** If runs are still missing then, D20 stands and the repeat is reported as unfinished.
- **What the rule does not see:** a burst of other work in the middle of a run. That can only make a run look dearer. Other projects still use the machine, so quiet means quiet by the
  small run and not idle. No other run of this project may use the machine heavily meanwhile.

**D22. Timed again by the rule of D21, solver v0.7.0 is under the budget (2026-12-31 UTC, before any run of an event).** All 357 runs count, 17.5 hours after the start, so D21's limit of 72 hours was not
reached. This replaces D20's figures as the measurement. The record is `reports/runout_benchmark/cost_v0.7.0.json`; D20's is in the git history. The solver files are the same as in D20, by their hash.

| Core-hours, all events, shakedown and Langtang | v0.7.0 in D20 | v0.7.0 now, low | Central | High | Central against 120 |
|---|---|---|---|---|---|
| Table of section 13, no top-ups | 145 | 36 | **74** | 149 | under |
| With the top-ups D7 expects | 224 | 56 | **115** | 218 | under, by 5 |
| With every top-up of the new analyses (D17) | 380 | 97 | **195** | 355 | over |
| With every top-up the harness can draw | 668 | 172 | **343** | 607 | over |

- **The registered design stays.** A freeze goes by the central value of the first line, and the cost no longer stops one. Other things still do: conditions G3, G8 and G12, and the missing source outlines. The smaller design would cost 42 (20 to 87).
- **The range still crosses the budget.** On the first two lines the high end is over 120, as it was for v0.6.0 in D18. Whether top-ups count is still open, and it matters: with the expected ones the total just fits, with all those of the new analyses it does not.
- **How many runs did not count: 159**, of 70 different members. One was timed 18 times until it counted. Six of the 159 show 0.067 s in their file, which is the bound: the rule used the figure before rounding, and it was above. No run was repeated, dropped or replaced for any other reason.
- **Whether repeating favours cheap runs.** 105 of the 159 finished. They took 1.08 times as long as the run that counted, in the median (0.67 to 1.71). So the rule leaves out slower attempts, as it was meant to, and the figure is for a quiet machine. On a busy one the benchmark costs more.
- **Against D20.** In the 310 runs that finished both times, every number of steps is the same, and the processor time is 0.64 times D20's in the median and 0.62 times in the sum. The small run took 0.056 to 0.067 s, median 0.060 (D20: 0.058 to 0.162, median 0.091). 33 runs were
  stopped, against 47. Blatten's four (members 4, 6, 12 and 24) finished, in 76 to 105 s. D20's rough calculation for a quiet machine, 69 and 107, was a little low.
- **What still limits the figure.** Blatten is 57% of the first line, and the 100 pairs are 38%. Of the 33 stopped runs 20 are at the event's cell size and 13 at half of it, where the rule for the rest of a run could be tried on only 4 runs.
  The central values are raised by the mean error of that rule, as in D18; without that the first two lines are 58 and 91.
- **v0.6.0 is not compared here.** Its 65 and 100 (D18) were timed on a busy machine, so 74 against 65 says too little about how much dearer v0.7.0 is.
- **A correction to D20**, which stays as written. It says that 310 runs finished with both versions "with the same number of steps". Exactly the same number holds for 107 of them; in the others it differs by up to 8.5%. In those 107, v0.7.0 used 1.16 times the processor time in the
  median and 1.33 times in the sum. The 1.24 and 1.38 are right for all 310.
- The load was 4.9 to 13.1 on 10 cores, so the machine was quiet by the small run and not idle. A burst of other work in the middle of a run is not seen, as D21 says, and could only make the figure too high.
- As in D19 and D20, Langtang's pack has a third more cells than the window timed here. All the ground is made up: what an event really costs is not known. An AI agent added this up and wrote it, and no person has reviewed it.
