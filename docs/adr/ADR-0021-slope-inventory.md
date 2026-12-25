# ADR-0021: L0 slope inventory: separate columns, no score, relief as the only candidate order

Date: 2026-12-24

## Status

Proposed. Nothing described here is built, and no factor or score has been computed on a real slope.

## Context

L0 should say, years to months ahead, which slopes in a high-mountain corridor deserve monitoring:
where a large bedrock or hanging-glacier failure is plausible **and** would reach people or
infrastructure. Today L0 is only slope-unit delineation (`src/serac/models/watch/slope_units.py`)
and glacier outlines (`src/serac/models/watch/glaciers.py`).

Four facts shape the design:

- **Few known failures, badly located.** The best list for High Mountain Asia has 60 events and
  gives no location accuracy (<https://zenodo.org/records/10458200>). No list of slopes that did not
  fail was found.
- **The three existing AOIs were each drawn around a known failure.** Ranking those slopes highly
  would prove nothing.
- **No available test can justify a clever method.** The best-mapped inventory, in Alaska, has only 31
  events, at about 25 sites, after the terrain data were measured. Showing that a combination beats
  one plain factor takes about 60 sites. Even one plain factor passes only if its signal is strong.
- **The inputs that matter most do not exist openly.** Joints and rock structure have no regional
  source we found. Permafrost comes at 1 km, too coarse to separate neighbouring faces.

## Decision

### Unit: the face

L1's slope units have a median area of 0.11 km2 and are cut every 250 m of elevation, too small for
failures of a million cubic metres or more. A **face** is a set of touching slope units with the same
aspect octant (from each unit's mean aspect) that drain to the same stream, a stream being any
channel with more than 5 km2 above it. Every unit belongs to exactly one face, so a face is also a
list of L1 unit ids. A unit that drains to two streams goes with the one that drains most of its area
(on a tie, the lower stream number); ground that leaves the area before reaching a stream is grouped by
where it leaves. The 5 km2 is a judgement, not a fit; the record shows how much the order moves when it
changes.

### Area

- **Product area: the Marsyangdi basin, Nepal**, about 4,800 km2 (10.3126/jhm.v12i1.72651).
  Chosen because it should have glaciers and hydropower, should drain only Nepal, which avoids the
  missing exposure data on the China side, and holds no event in `data/events/`. The build checks
  the first three from data. If one is false, stop and choose again before computing any factor. It is
  not claimed to be free of past failures: other lists have not been checked. The Budhi Gandaki, whose
  2026 cascade is not in `data/events/` either, is the next basin to the east, so the build must also
  check that its source lies outside.
- **Test area: the Saint Elias Mountains, Alaska**, because it is the only place found where a fixed
  area was searched systematically and the scars were mapped (10.5066/P97JTGDH, a DataCite DOI).
- The Langtang and Chamoli AOIs are not in the first version.
- **An inventory area is not an AOI.** An AOI is a source zone with one river corridor and seven files,
  and `validate-aoi` checks every one under `data/aoi/`. A whole basin has neither. Inventory areas get
  their own folder under `data/` and a small definition (boundary, grid, sources), checked by the
  inventory suite.

### Output: one record per face, columns kept apart

New contract `slope-inventory-entry` v0. `slope-unit` does not change.

| Group | Fields |
|---|---|
| Identity | face id, area id, geometry, member unit ids, DEM and method hashes, source refs |
| Terrain | `relief_m`, `mean_slope_deg`, `ice_share`, each with its rank among steep ground in the area (`relief_rank_percentile` and so on); `relief_rank_range_over_method_choices` |
| Potential size | face surface area; mean depth needed for assumed releases of 1, 10 and 100 million m3. `volume` is always null |
| Reach | for each asset: distance along the path, and the reach angle (drop from the top of the face over that distance) |
| Exposure | asset ids and counts by type in each reach class; population null; `exposure_completeness` |
| Reasons | the terrain values and ranks, in words |
| Unknowns | rock structure, lithology, permafrost at face scale, ice thickness, past failures: null, each with why |
| Test status | the outcome from the test plan, plus "untested in this region" |
| Statement | fixed text, required in every record and export: "Ranks describe terrain among steep ground in this area. Not a probability, forecast or safety statement." |

There is no field for a probability, a date or a total score. The validation suite fails if one appears
or if the statement is missing. The rank range is the spread over five named variations: the 1 km relief radius
changed to 0.5 and 2 km, the 5 km2 stream limit to 2 and 10, and slope units rebuilt from 20 degrees.
It shows sensitivity to our choices. It is **not** a confidence interval.

### Method: no fitted parameter

1. **One candidate order: relief alone**, the elevation of the face's highest cell minus the lowest
   elevation within 1 km of that cell. Fall height is the simplest physical reason for a large,
   far-reaching failure. **It becomes the default order only if the test supports it.** Otherwise it is
   a column that a reader can sort by, like slope and ice share. An equal-weight mean of all three is
   computed in the test as a challenger, but the product does not use it: nothing we have could show
   that it is better.
2. **Reach.** Follow steepest descent from every cell of the face on the filled DEM. An asset is on the
   path if it lies within 500 m of it and less than 100 m above it, a judgement. It is `near` at a
   reach angle of 17 degrees or steeper, `far` between 17 and 6, and `downstream only` below 6. Both
   angles come from the [GAPHAZ 2017 guidance](https://geoclimalp.irpi.cnr.it/wp-content/uploads/2020/08/gaphaz.pdf): 17 is its first-order limit for ice avalanches in the Alps, 6 the lowest angle it
   reports for large rock avalanches. `downstream only` is a drainage link. It says nothing about
   whether a debris flow or flood would arrive.
3. **Exposure.** OpenStreetMap settlements, roads, bridges and hydropower. Nothing mapped means
   "none mapped", never zero.
4. **Priority list.** Faces with a mapped asset in `near` or `far` and, if relief is the default order,
   in the top 10 percent of steep area by it. A second list, `exposure unknown`, holds faces whose
   reach crosses ground where the exposure data are missing, under the same condition. No weighted sum.
   The report states what share of all steep ground is listed. Without an order the list may be long.

### How it feeds the other layers

- **L1.** The list gives member unit ids and the areas where ordering InSAR is worth it. The watch
  still scores every unit, because it compares units with each other, and L0 never changes a tier.
  No watch result is an L0 input: the watch has no valid current result.
- **L3.** Each listed face gives a release request: polygon, top elevation, path, three assumed
  volumes. It is a queue only. The solver and surrogate are tied to the Langtang corridor, so each
  new corridor needs its own terrain and ensemble before a request can run.

### Test

`reports/inventory/PREREGISTRATION.md` fixes it. In Alaska, the relief of slopes that failed after the
terrain was measured is compared with ground weighted by the chance that a failure there would have
been recorded. That weighting matters: the inventory lists only events of 0.1 km2 or more, and on
made-up terrain this limit alone gave relief a score of 0.60 where chance should give 0.50.

A strong signal (A = 0.70) passes about half the time and a moderate one (0.65) about a quarter, so
**the likely outcome is "not settled"**, and then the product has no default order. A pass would not
show that relief beats slope, that a combination beats relief, or anything direct about Himalayan
slopes. No test found has power there.

### Smallest first build, in two parts

Module paths are relative to the serac package. Part 2 starts only when the test has reported.

**Part 1: contract, faces, relief and the Alaska test.**

| File | Purpose |
|---|---|
| `domain/inventory.py` | the record and area contracts, then schema export |
| `adapters/eo/dem_glo30.py` (edit) | warp each tile to the metric grid on its own (bilinear), then mosaic; see below |
| `models/watch/glaciers.py` (edit) | add RGI region 01, accept an inventory area |
| `models/inventory/faces.py`, `flow.py` | group units into faces; trace paths. Filling reuses `priority_flood_fill` in `models/runout/terrain.py` |
| `models/inventory/factors.py`, `order.py` | three factors, the orders, the five variations |
| `models/inventory/recording.py` | the chance that a failure is recorded, nine settings |
| `models/inventory/alaska_test.py` | event matching, intervals, verdicts |
| an event fetch script | download the Alaska release, with rows in `data/manifest.jsonl` for it, the DEM tiles and the outlines |
| the Saint Elias area | boundary (hull and the digitised Figure 1), grid, sources |
| `validation/inventory.py` | forbidden fields, required statement, null rules, area files, frozen-rule hash |
| unit tests | synthetic terrain under the synthetic fixtures folder |
| test report | what was found, whichever way it goes |

**Part 2: reach, exposure and Marsyangdi.**

| File | Purpose |
|---|---|
| `models/inventory/reach.py` | angles to assets, reach classes, priority lists |
| an exposure fetch | OpenStreetMap settlements, roads, bridges and hydropower for a whole basin, with manifest rows. The AOI builder does this only for named corridors |
| the Marsyangdi area | boundary, grid, sources, and the checks listed under Area |
| model card | what the list is, and is not |

**The DEM edit comes before the rules freeze.** GLO-30 tiles are 2,400 columns wide south of 60 degrees
north and 1,800 north of it. The test area crosses that line, with 216 of its 220 headscarps to the
north. `read_window` merges all tiles at the first tile's spacing by nearest neighbour, which on a
made-up ramp left one column step in four flat north of the line. That would distort slope, aspect and
the slope units. It needs a test across a 60 degree tile edge. The three existing AOIs lie south of 50
degrees, where the spacing does not change, so they are not affected.

- **Download:** under 400 MB. DEM tiles 87 MB (Alaska) and about 130 MB for the three Marsyangdi
  tiles checked, RGI regions 01 and 15 109 MB, the event files under 1 MB, OpenStreetMap a few MB.
- **Compute:** one laptop core, no GPU. Not measured. The existing delineation scans the whole raster
  once per unit, so allow a few hours per area or index it first.
- **Cost:** none, and no credentials.

Left out: buildings and population (licences and the China gap), permafrost, ice thickness and
seismic hazard (too coarse, or non-commercial licences), InSAR.

## What L0 will never support

- That a slope will fail, when it might, or how likely it is.
- That a slope low on the list, or not on it, is safe.
- That a volume is known. The three volumes are assumptions.
- That an asset outside `near` and `far` is out of danger. The cascades that motivate serac ran far
  beyond them.
- A count of lives at risk.
- That it was validated by Langtang, Chamoli or any other failure already known when it was written.
- Coverage of detachments of low-angle glaciers (Aru, Kolka, Sedongpu type). Slope units start at 15
  degrees and miss part of them (10.5194/tc-15-1751-2021).

## Consequences

- The first product is close to a relief map joined to a list of what lies below, probably without a
  default order. Its value is in the reach, exposure and unknowns columns, not in predictive skill.
- In Alaska, 17 of the 31 late events lie within 300 m of an earlier one, so past failures may say more
  than terrain. The most useful next data step is probably a mapped inventory of failures in Asia,
  not a better model.
- The GLO-30 licence terms and the ODbL share-alike terms for OpenStreetMap must be read before any
  inventory is published.
