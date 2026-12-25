# Observed outlines for the runout benchmark

Outlines of past landslides, traced from open Landsat and Sentinel-2 scenes, against which serac's
runout model (M4) will be tested. **No runout model had been run on any of these events when they
were frozen (24 December 2026).** Two AI agents traced them separately, and neither had seen model
output. **The tracers were not human analysts, and no person has checked the lines.**

**Whether the tracers had seen published areas is their own account, and for tracer A at Aru it is
not certain.** See "How blind the tracers were" below.

Four outlines are frozen. Three objects, both Bondo deposits and Aru-2, stay unresolved because the
two tracings differ too much. One object was traced only once.

| Object | Overlap (IoU) | Status | Tracer A, km2 | Tracer B, km2 | Frozen best, km2 | Disagreement band, km2 |
|---|---|---|---|---|---|---|
| Aru-1, on land | 0.92 | resolved | 7.99 | 8.55 | 8.26 | 7.93 to 8.61 |
| Flat Creek 2013, fan | 0.83 | resolved | 1.43 | 1.36 | 1.37 | 1.27 to 1.52 |
| Flat Creek 2015, fan | 0.83 | resolved | 6.38 | 5.68 | 5.98 | 5.47 to 6.59 |
| Kolka, path and deposit | 0.83 | resolved | 6.92 | 7.54 | 7.17 | 6.55 to 7.91 |
| Bondo rock avalanche | 0.68 | unresolved | 1.37 | 1.15 | none | none |
| Aru-2 | 0.61 | unresolved | 4.01 | 6.10 | none | none |
| Bondo debris flow | 0.14 | unresolved | 0.18 | 0.07 | none | none |
| Kolka ice dam at Karmadon | none | one tracing, no independent check | none | 1.89 | none | none |

The limit for "resolved" is an overlap of 0.7. `FREEZE_RULE.md` gives the whole rule. It was
committed (`a7a7611`) before any overlap was computed. No line or status was changed after the
images were viewed.

The band shows only how far the two lines differ. Each tracer's own uncertainty is wider: 4.75 to
7.27 km2 for Flat Creek 2015, for example. It is in `lines/` as `tracers_inner` and `tracers_outer`.

## How they are used

The benchmark reads only `outlines/`, and scores a forecast only on the ground that was traced. The
limits, and the intervals taken from these lines, are in `reports/runout_benchmark/AMENDMENTS.md` (A24
to A29, protocol 1.3.0). The published 8 km2 of Flat Creek 2015 lies outside its interval.

## How blind the tracers were

Neither tracer had model output, because none exists. Published areas are a different matter. Tracer
A's files say none was seen before tracing, but the files they name as sources of dates print some:

- **Aru-1 (primary endpoint).** The event record `aru-co-2016-07.json` states 8 to 9 km2 and 6 to
  7 km2 for the two Aru deposits. A took the date from it, and nothing shows whether A read further.
  A also fetched Kääb et al. 2021, which prints the same areas, but only after drawing Aru-1, and the
  line did not move afterwards.
- **Aru-2 (never scored).** A traced it after fetching that paper.
- **Bondo.** A took the date from section 3 of the pre-registration, whose section 7 has the
  published values. It gives no area for Bondo.

Tracer B says no published area was opened, and its working files show none. The order of events
rests on file times and on the tracers' accounts. Git cannot show it, because the tracings and the
rule entered in one commit. `reports/runout_benchmark/OBSERVATION_CHECK.md` has the evidence.

## Where the tracings differ

**Aru-1.** Almost all of it is at the valley mouth. B starts its line 570 m further up the valley
than A and includes streaked mud and ice beside the main tongue. On the fan the lines agree.

**Flat Creek 2015.** The largest part is at the White River (0.43 km2). There A includes part of the
river's braided plain, which was bare before the event, inside a straight-sided box. The rest is the
start of the fan, where A cuts 265 m further up the valley (0.17 km2), and an eastern channel that
was also partly bare before (0.15 km2). The frozen line runs midway through these places, so it
follows no visible edge there.

**Flat Creek 2013.** The same difference in where the fan starts accounts for half of A's extra area.

**Kolka.** B goes 420 m further up the valley and takes in a wider area below the glacier
(0.61 km2). Much of the rest is on the east side, in mountain shadow. There, between 4,733.0 and
4,734.3 km N, the frozen line runs up to about 150 m beyond the last visible debris. That adds about
0.13 km2, or 2% of the outline, with no edge to support it. The outline leaves out the
glacier cirque where the event began and the mudflow in the gorge below Karmadon.

**Bondo rock avalanche.** A includes dusted or splashed slopes on the north and east sides, and B
does not (0.24 km2). At the lower end A stops at a chosen cut, while B follows the deposit 690 m
further down the channel, into ground that was in cloud shadow on 25 August. Inside the extent both
covered, the overlap is 0.74, but the rule goes by the full lines.

**Aru-2.** A used a scene of 26 September, when cloud hid the eastern part of the fan and snow lay on
the rest. A's line cuts straight through ice that is continuous on the scenes of 9 and 22 October,
which A did not view. B used those scenes, and its line follows the edge visible in them. B's line is
probably close to right, but the rule does not let whoever freezes the outlines choose it. Aru-2
is only a shakedown run and is never scored.

**Bondo debris flow.** The two traced different things: A all flows to 30 August, including the upper
channel, and B only the cone at Bondo, to 25 August.

## Files

- `outlines/`: the frozen best outline, one shape in each file, resolved objects only. Safe to read
  as a footprint.
- `lines/`: everything else. For resolved objects, the edges of the disagreement band and of the
  tracers' own uncertainty. For the others, the tracers' lines. Not to be scored as one shape.
- `comparison.json`: overlap, areas, distances between the lines and the largest differences, with
  coordinates.
- `images/`: the lines over the scenes. The first panel is before the event except for Kolka, where
  the first two are. Red is tracer A, cyan tracer B. For viewing only.
- `tracings/`: both tracers' files, unchanged, with scenes used and rejected, unclear sections and
  the hashes they wrote before reading section 7.
- `scenes.json`: every image window the tracers read, with URLs, time, hash and licence. The windows
  themselves, about 650 MB, are not kept, so their hashes cannot be checked again.
- `number_check.csv`: each published figure of section 7 beside what its source says. Of 79 rows,
  41 agree, 24 partly agree and 14 do not. `reports/runout_benchmark/OBSERVATION_CHECK.md` says what
  follows from it.
- `SHA256SUMS`: the hash of every frozen file. `tests/unit/test_benchmark_observations_frozen.py`
  fails if one changes.

Coordinates are WGS84 longitude and latitude. Areas are in the local UTM zone given in each file.
`scripts/freeze_benchmark_observations.py` rebuilds `outlines/`, `lines/` and `comparison.json`.

Kolka and Flat Creek come from Landsat alone, Bondo from Sentinel-2 alone, and Aru from both. The
previews in `images/` carry the terms of those scenes, not serac's licence. Contains modified
Copernicus Sentinel data 2016-2017 (Aru and Bondo). Landsat images courtesy of the U.S. Geological
Survey (Aru, Kolka and Flat Creek).
