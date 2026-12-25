# Check of the benchmark observations: proposed amendments

Written 2026-12-24 for the author of the benchmark harness. **No runout model has been run on any
benchmark event.** Nothing here changes the protocol, a primary endpoint, a score or a rule. These are
proposals, and nobody has reviewed them.

Read against `AMENDMENTS.md` as it stands on `feat/m4-hindcast-benchmark` at commit `333b5ed`. What
that file already settles (A1 to A9, C1 to C9) is not repeated here. That covers most of the
mismatches found by the number check, including the conflict over Chamoli's arrival at T3.

The outlines are in `data/benchmark/observations/`, with a README. The full number check is
`data/benchmark/observations/number_check.csv`.

## From the frozen outlines

**P1. Flat Creek 2015, fan area (primary).** Section 7 keeps the published 8 km2 "until a blind outline
replaces it", and A8 set 5.0 to 9.6 km2 while waiting for one. It now exists: 5.98 km2, with the two
tracings between 5.47 and 6.59 km2. The published 8 km2 lies outside both tracers' widest lines
(6.70 and 6.52 km2 on the fan).

Where the fan starts does not explain the gap. The harness counts ground below 1,263.8 m. The tracers
cut the fan at about 1,268 m (B) and 1,298 m (A), and only 0.12 km2 of the frozen outline lies above
the harness's limit. With the gorge included, A's line covers 8.50 km2, so the published figure may
include part of the gorge. The paper does not say.

Proposal: decide before the freeze which interval is scored, and write down why. The registered text
points to the outline. Its band (5.47 to 6.59) measures only how far two tracers differ. The union of
their own uncertainties, 4.75 to 7.27 km2, is the more honest interval.

**P2. Aru-1, deposit area on land (primary).** A7 set 7.3 to 9.0 km2, and D9 says the outlines should
replace it. The outline gives 8.26 km2, the two tracings span 7.93 to 8.61, and the tracers' own
uncertainties 7.69 to 8.85. All three lie inside A7's interval.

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
count any deposit left on the glacier bed. The southern limit at Kolka is the gorge entrance, below
which nobody traced the mudflow.

**P4. Bondo has no footprint to score.** The tracings of the rock avalanche overlap by 0.68, under the
limit of 0.7, and section 7 gives no published area to fall back on. The primary endpoint, reach, is
not affected. The two lines end 690 m apart, so they cannot sharpen the 3.2 to 3.4 km either.

**P5. Kolka's source is still not traced.** The harness lists "source outline not digitised" as a
blocker. Neither tracer drew the cirque, so the blocker stands.

**P6. How to read the files.** The harness merges every shape in an outline file. Use only
`data/benchmark/observations/outlines/`, where each file holds one line. Files in `lines/` hold
several, and merging them would score the outer edge.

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

- The person who froze the outlines had read the published values and the areas of both tracers. The
  overlap rule was therefore fixed and committed first, and uses no published figure.
- Both tracers knew these events from the literature in a general way. Both said they had read no
  published area before saving their lines.
- Both tracers used mostly the same scenes, so an error caused by a scene would be in both lines.
