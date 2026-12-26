# Check of the benchmark observations: proposed amendments

Written 2026-12-24 for the author of the benchmark harness. **No runout model has been run on any
benchmark event.** Nothing here changes the protocol, a primary endpoint, a score or a rule. These are
proposals, and no person has reviewed them.

> **Adopted on 2026-12-25 UTC as protocol 1.3.0, before any run.** The project lead's delegate, an AI agent and not a person, decided.
> `AMENDMENTS.md` is what counts: P1 is A24, P2 is A25, P3 is A26, P4 and P5 are A28, P6 is A27, and N1
> to N6 are A29. The text below is what was proposed.

**The two tracers were AI agents working separately, not human analysts.** So were the one that froze
the outlines and the one that audited them. No person has checked the lines.

Read against `AMENDMENTS.md` as it stands on `feat/m4-hindcast-benchmark` at commit `333b5ed`. What
that file already settles (A1 to A9, C1 to C9) is not repeated here. That covers most of the
mismatches found by the number check, including the conflict over Chamoli's arrival at T3.

The outlines are in `data/benchmark/observations/`, with a README. The full number check is
`data/benchmark/observations/number_check.csv`.

An independent audit read the outlines and this file later the same day. What it changed is marked
"audit" below. No outline, line, area or status changed.

**P1, P2 and P3 had to be settled in `AMENDMENTS.md` before the first run, and are.** The text drafted
for it is at the end of that section.

## From the frozen outlines

**P1. Flat Creek 2015, fan area (primary).** Section 7 keeps the published 8 km2 "until a blind outline
replaces it", and A8 set 5.0 to 9.6 km2 while waiting for one. It now exists: 5.98 km2, with the two
tracings between 5.47 and 6.59 km2. The published 8 km2 lies outside both tracers' widest lines
(6.70 and 6.52 km2 on the fan). The audit measured the fan again from its own copies of the scenes,
with a vegetation index instead of a drawn line, and got 5.85 to 6.55 km2.

Where the fan starts does not explain the gap. The harness counts ground below 1,263.8 m. The tracers
cut the fan at about 1,268 m (B) and 1,298 m (A), and only 0.12 km2 of the frozen outline lies above
the harness's limit. With the gorge included, A's line covers 8.50 km2 and the audit's measurement
7.3 to 7.5 km2, so the published figure may include part of the gorge. The paper does not say.

Proposal: decide before the freeze which interval is scored, and write down why. The registered text
points to the outline. Its band (5.47 to 6.59) measures only how far two tracers differ. The union of
their own uncertainties, 4.75 to 7.27 km2, is the more honest interval.

**P2. Aru-1, deposit area on land (primary).** A7 set 7.3 to 9.0 km2, and D9 says the outlines should
replace it. The outline gives 8.26 km2, the two tracings span 7.93 to 8.61, and the tracers' own
uncertainties 7.69 to 8.85. All three lie inside A7's interval.

Proposal: keep A7. The audit supports its reasoning. Kääb et al. 2018 print "8-9km2" for the ice
debris and do not mention land. On the scene of 21 July 2016 the audit measured 8.5 to 9.0 km2 in
total, 0.70 to 0.77 km2 of it beyond the shore of 24 June, and 7.8 to 8.2 km2 on land. A second reason
not to narrow the interval to the outline is that tracer A's blindness at Aru is not certain (see "How
blind tracer A was"). That caveat belongs beside any score that uses this outline.

**P3. Score a footprint only on the ground that was traced.** The new outlines cover deposits, or part
of a path. None includes the source, and three of the four leave out most of the path. As written,
`_footprint_score` compares the model's flooded area over the whole grid with the outline, so a correct
model would be penalised for flooding the upper valley. Blatten does not have this problem, because its
polygon includes source and path.

Proposal: leave out cells beyond the limits below. Each upstream limit is midway between the two
tracers' cuts.

| Object | Zone | Score only |
|---|---|---|
| Aru-1 | EPSG:32644 | east of 616,715 m, on land |
| Flat Creek 2013 and 2015 | EPSG:32607 | north of 6,838,532 m |
| Kolka | EPSG:32638 | north of 4,732,785 m and south of 4,746,380 m |

The area endpoint at Aru-1 needs the same upstream limit. The harness has none there, so it would
count any deposit left on the glacier bed. The northern limit at Kolka is the gorge entrance, below
which nobody traced the mudflow. The frozen outlines lie inside these limits, except for 0.0003 km2
at Flat Creek 2015.

At Kolka the line has no visible edge to follow on the shaded east side between 4,733.0 and 4,734.3 km
N. It runs to about 458.1 km E there, while the visible debris ends near 457.95 to 458.0 (audit). That
is about 0.13 km2 of 7.17. It should be stated beside the Kolka footprint score.

**P4. Bondo has no footprint to score.** The tracings of the rock avalanche overlap by 0.68, under the
limit of 0.7, and section 7 gives no published area to fall back on. The primary endpoint, reach, is
not affected. The two lines end 690 m apart, so they cannot sharpen the 3.2 to 3.4 km either.

**P5. Kolka's source is still not traced.** The harness lists "source outline not digitised" as a
blocker. Neither tracer drew the cirque, so the blocker stands.

**P6. How to read the files.** The harness merges every shape in an outline file. Use only
`data/benchmark/observations/outlines/`, where each file holds one line. Files in `lines/` hold
several, and merging them would score the outer edge.

### Text for AMENDMENTS.md

These are drafts for the benchmark workflow to accept, change or refuse. They have no numbers, because
that file is still being edited.

> **Flat Creek 2015, fan area (primary): 4.75 to 7.27 km2, was 5.0 to 9.6.** Section 7 keeps the
> published 8 km2 until a blind outline replaces it. The outline is 5.98 km2. The interval is the
> union of the two tracers' own uncertainties. The published 8 km2 is outside it, and a separate
> measurement from the same scenes gave 5.85 to 6.55 km2. Decided before any run.

> **Footprints, and the area on land at Aru-1, are scored only on the ground that was traced.** Aru-1:
> east of 616,715 m (EPSG:32644), on land. Flat Creek 2013 and 2015: north of 6,838,532 m
> (EPSG:32607). Kolka: from 4,732,785 to 4,746,380 m N (EPSG:32638). Cells outside count neither for
> nor against a model. Each upstream limit is midway between the two tracers' cuts. Without them a
> correct model would be penalised for flooding the upper valley. Bondo has no frozen outline and no
> footprint score.

## From the number check, not covered by the amendments

**N1. Kolka, reach (primary): the figures mix two kinds of distance.** The 18 km and 19.5 km are along
the path and the 19 km is horizontal. The type of the 20 km is not stated. The harness measures
chainage along its own path. Proposal: say so beside the result. The interval need not change.

**N2. Kolka, duration (in the likelihood).** The 385 s joins two parts of the seismogram, 76 s of
"notable" growth and 309 s of "substantial" growth. If the strong phase is only the second part, the
duration is 309 s, outside the 355 to 415 s in use. Proposal: widen the lower end, or state that the
whole signal is meant.

**N3. Chamoli, time zero.** 04:51:10 UTC (Tiwari et al.) is an arrival at a station 12 km away, while
04:51:13 to 04:51:21 (Shugar et al.) is corrected for travel time. They are pooled as if they were the
same quantity. The effect is a few seconds, small beside the interval of A2. Proposal: a note.

**N4. Bondo, first surge at the village (descriptive).** 09:42 to 09:48 local is 702 to 1,062 s after
the collapse at 09:30:18, not 630 to 1,020 s. The share of the debris flow that reached the village in
the first surge was 6 to 9%, not "only a few per cent". Neither is scored.

**N5. Chamoli, 57 to 60 m/s (descriptive).** This is the mean speed down the whole face, not the speed
at section P0.

**N6. Blatten, 92 s (secondary).** A5 corrects the 70 s because it follows the force of the whole mass
and not the front. The 92 s of the second run-up has the same problem. It is not in the pack.

## Differences in the event records

The number check drafted its own records for Bondo and Flat Creek, for comparison only. They are not
added here, because the benchmark branch has these events. Commit `333b5ed` already took over the
clock times, Bondo's magnitude, reach and disputed volume, and the null best reach of Flat Creek 2015.
What still differs:

| Record | Field | Benchmark branch | Draft | Suggestion |
|---|---|---|---|---|
| Bondo | `secondary_surge` | true | null | The later surges were debris flows, not a dam outburst. Decide what the field means |
| Bondo | `source_location` | OpenStreetMap peak | summit printed by Walter et al. | About 0.7 km apart, within both 1 km radii. Check on a map |
| Bondo | `precursors_observed` | no date for the last rockfall | rockfall on 21 August 2017, about 09:30 UTC | Add the time and its source |
| Flat Creek 2015 | `precursors_observed` | empty | loose ice slid 10 km between 18 and 25 July 2015 | Add it |
| Flat Creek 2013 | `precursors_observed` | empty | a bulge of about 70 m, 2011 to 2013 | Add it |
| Flat Creek, both | `source_volume_m3` | 6.8 to 11.2 and 17.6 to 20.1 million m3 | the same, widened by the stated errors | Either |
| Flat Creek, both | `fall_height_m`, `source_elevation_m` | null | ranges without a best value | Keep null: no source gives a fall height for one event alone |
| Flat Creek 2013 | `runout_km` | best 11 | no best, 11 to 12 | Keep 11, and note that the paper puts the river at 12 km |

## What limits this check

- The AI agent that froze the outlines had read the published values and the areas of both tracers. The
  overlap rule was therefore fixed and committed first, and uses no published figure.
- Both tracers knew these events from the literature in a general way. Both said they had read no
  published area before saving their lines. For tracer A at Aru that is not certain, as the next
  section shows.
- Both tracers used mostly the same scenes, so an error caused by a scene would be in both lines.
- The order of events cannot be proved from git. Both tracings and the freeze rule entered in one
  commit (`a7a7611`), and tracer B's retrieval times are file modification times.
- The hashes of the image windows cannot be checked again, because the windows are not kept.

## How blind tracer A was (added 2026-12-24, after the audit)

Tracer A's files say `published_area_seen_before_tracing: false`. The audit pointed out that some of
the files A names as date sources print published areas. The working files A left behind allow a
partial check. Times are Pacific, from file modification times, so they are evidence and not proof.

| Time | What happened |
|---|---|
| 14:59 to 15:01 | A plotted its lines for all objects except Aru-2 |
| 15:01:55 | A's first hash list, for those six files |
| 15:29:02 | A saved the full text of Kääb et al. 2021 (doi:10.5194/tc-15-1751-2021), which prints 8-9 km2 and 6-7 km2 for the Aru deposits |
| 15:34 to 15:43 | A traced Aru-2 |
| 15:42 | A wrote the six files again |
| 15:43:59 | A's final hash list, the one in `tracings/` |

The hashes of the six files differ between the two lists. Each file holds the time it was written, so
that alone proves nothing. To see whether a line had moved, A's final settings were plotted again and
compared pixel by pixel with the plots of 14:59 to 15:01:

| Object | Change after the first plots |
|---|---|
| Aru-1 | none, no pixel differs |
| Kolka | none, no pixel differs |
| Flat Creek 2015 | none, no pixel differs |
| Bondo rock avalanche | none, no pixel differs |
| Flat Creek 2013 | a few cells of the outer line; best and inner lines the same |
| Bondo debris flow | a field south-west of the river moved from the best line to the outer line, and the inner line changed |

What follows:

- **Aru-1 (primary).** The paper did not shape this line. The event record `aru-co-2016-07.json`
  remains a question. It prints the same areas, A took the date from it, and nothing found shows when
  or how much of it A read. A's area on land, 7.99 km2, is just under the published range.
- **Aru-2.** A traced it after the paper was saved, so its statement cannot be relied on for this
  object. A's 4.01 km2 is far from the 6 to 7 km2 printed there. Aru-2 is unresolved and never scored.
- **Flat Creek and Kolka.** The paper prints no deposit area for either.
- **Bondo.** A took the date from section 3 of the pre-registration, whose section 7 has the published
  values. It gives no area for Bondo, and neither Bondo object is resolved.
- **Tracer B.** Its working files hold no paper and no event record. Its script for reading an
  abstract blanks out the numbers.

A's first hash list is not in the frozen folder, which was left as it is. It reads:

```
00207902b702e36b7dd4777152b453d82c13146d06f91cf5449bbf6199c9b272  out/aru-1-2016.geojson
9cd8fc8ba3e6d62f67becffb58b95f181e4b2bb1efe7ac648764647e1af9752a  out/flat-creek-2013.geojson
94d0adfea629472f9c2dafa904800c9c0c5b215b6b58c920edf5e6b483dd2c61  out/flat-creek-2015.geojson
1a589ba68187bde73a89c6803e175a4fb5035c93c2370bcf95c1ffd5f8e0ef8c  out/kolka-karmadon-2002.geojson
454b48b8f14a372980bbb47e9b9085c575dafeec351e10354d99126fa141f0dd  out/piz-cengalo-bondo-2017-debris-flow-to-30aug.geojson
00ab74b1eb866374a1e2298eb55dc0b13aa09b89c342c7f8fdec9448074be491  out/piz-cengalo-bondo-2017-rock-avalanche.geojson
Thu Dec 24 23:01:55 UTC 2026
```

For future tracings: give tracers the event dates in a file that holds no areas, and commit each
tracer's hashes before the lines are compared.

### What was taken over (2026-12-25 UTC)

Only corrections whose source was already in the ledger were made.

| Record | Outcome |
|---|---|
| Flat Creek 2015, precursor | added, from Jacquemart et al. 2020 |
| Flat Creek 2013, precursor | added from the same paper: a bulge 70.2 ± 9.4 m high in 2009, which advanced by up to 100 m between 2011 and June 2013. The "2011 to 2013" above is the advance, not the height |
| Bondo, rockfall of 21 August 2017 | added with its volume, from Walter et al. 2020. The time of day comes only from a report that is not in the ledger, so it stays `null` |
| Bondo, `secondary_surge` | not changed. What the field means has not been decided |
| Bondo, `source_location` | not changed. On the GLO-30 terrain of the event pack, the OpenStreetMap point is within 100 m of the local high point, at 3,190 m. The point printed as the summit lies at 2,792 m, on the flank to the north-east |
| Flat Creek, volumes, fall height and elevation | not changed, as suggested |
| Flat Creek 2013, reach | not changed. The record already notes the 12 km |

## Files changed after the freeze

No outline, line, tracing, image or comparison has changed. `FREEZE_RULE.md` gained a dated note at its
end on 2026-12-25 UTC, saying that the tracers were AI agents. Its rule is the same, byte for byte, and
a test checks that. Its line in `SHA256SUMS` changed with it, and so the pinned hash of that list, from
`03bdd590343b5ff3e7d42b22a6352bad3b6c328979486d4e441e48c2d1fd1986` to
`438da8914c531631228847b707ce1377714fe53302a16be94d91ad0a3d0ddb5e`.

Before that, no file in `SHA256SUMS` had changed, but two things around them had:

- `README.md`, which is not on that list, gained the section on blindness, the Kolka shadow stretch and
  the image credits. Old hash `a13d0b30af7cbfd888af52f594b760e5e8240f1a32016b37f3bfbc489e38b869`, new hash
  `612a583558d9eb04c33328aeb9e6188f2a5aa0a5b60d0c611534dd07541fb67f`.
- The ledger rows of the outlines, lines, tracings and previews named the wrong image sources. All of
  them credited Sentinel-2, although Kolka and Flat Creek come from Landsat alone, and the previews were
  given serac's licence. Corrected rows with the same hashes were appended, and the old rows remain.
