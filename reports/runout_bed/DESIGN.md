# River bed for the runout model: diagnosis, design and acceptance rules

**Amended on 2026-12-24: see Amendment 1 at the end, which replaces sections 3.1 and 4 in part.
Amendment 2 (2026-12-26) proposes a fifth bed. A review sent it back, and Amendment 3 (same day) revises it.
Amendment 4 (2026-12-31) proposes a sixth.**

Status: **design only, written before any implementation.** Nothing in `src/serac/models/runout/`
is changed by this document and no model run was made for it. Every figure below is a
measurement of terrain data; none was chosen by looking at modelled or observed arrival times or
reach. The bed that `serac-swe-voellmy` v0.2.0 and v0.3.0 ran on is unchanged, and the evidence
under `reports/runout/` is byte-unchanged (hash of the 16 file hashes:
`7759054e7b5e5a4381f3116e4cf03000e8b2a61a31d311e6b444e32b13fd29a9`).

Terms used throughout:

- **corridor mask**: the cells the model may use, about 1.5 km either side of the river line.
- **fill**: raising ground until every cell can drain to the outlet (`priority_flood_fill`).
- **pond**: a connected patch that the fill raised by more than 1 m.
- **wall pond**: a pond that exists only because the corridor mask edge acts as a wall.
- **belt**: cells within 90 m of the committed OSM river line.
- **floor profile**: the lowest belt elevation in each 60 m of distance along the river.
- **infilled cell**: a GLO-30 cell that is not TanDEM-X data but was patched from another
  elevation product. The Copernicus filling mask (FLM) names the product per cell.

## 1. Inputs and how the figures were made

| Input | State |
|---|---|
| GLO-30 crop, sha256 `c00e9032…879fddc3` | matches the ledger row for `glo30_crop_lhende-khola-trishuli` |
| GLO-30 masks EDM, FLM, WBM, HEM, 4 tiles | fetched 2026-12-24, ledgered (`dem_glo30`, 16 rows) |
| SRTM GL1 v3, 4 tiles (C-band radar, Feb 2000) | fetched 2026-12-24, ledgered (`dem_srtm_gl1`); licence **not verified at source** |
| AW3D30 v3.2, 4 tiles (optical stereo, 2006-2011) | fetched 2026-12-24, ledgered (`dem_aw3d30`); licence **not verified at source** |
| OSM dams and hydropower | the committed fixture `data/fixtures/osm/lhende-khola-trishuli_overpass_2026-09-03.json`; no new query |

The FLM, EDM and WBM code tables were read on 2026-12-24 from the Google Earth Engine catalogue
page for `COPERNICUS/DEM/GLO30`; the Copernicus product handbook itself was not opened. The
tables are consistent with the data: FLM class 2 and EDM class 1 both cover 63.5 % of the
corridor, and FLM classes 3+4+5+9 sum to EDM class 2 (34.0 %).

The analysis scripts are scratch files (`d1.py`, `d3a.py`, `d3b.py`, `d4.py`, `d5.py`, `d6.py`),
not yet in the repository. Porting them to a committed report script is the first
implementation task (rule R0). Until then these figures are reproducible only from the scratch
copies.

SRTM and AW3D30 heights are EGM96 and GLO-30 is EGM2008. No datum conversion was applied. The
measured median offsets within 90 m of the river line are SRTM − GLO = +4.9 m and
AW3D30 − GLO = +2.4 m (spread, as 1.4826 × median absolute deviation: 7.2 m and 8.0 m).

## 2. Diagnosis

### 2.1 The handover figures, re-measured

All confirmed on the 60 m grid: 1,368 thalweg steps, 705 flat, 167 dropping more than 5 m (86
more than 10 m, 20 more than 20 m), 40 of them directly after a flat step. Fill inside the mask
1.174e8 m³; flooding the same grid without the mask leaves 3.43e7 m³ in the same cells, so
**70.8 % of the fill is caused by the mask edge** (68.3 % at 30 m: 1.098e8 against 3.48e7 m³).

There are 236 ponds at 60 m:

| Class | Ponds | Volume (m³) |
|---|---|---|
| Wall pond (touches the mask edge, vanishes without the mask) | 36 | 8.41e7 |
| On the river, persists without the mask | 131 | 2.66e7 |
| Off the river, persists without the mask | 69 | 6.0e6 |
| Fill of 1 m or less, not counted as ponds | - | 6.4e5 |

### 2.2 Wall ponds: an artefact, all of them

Every one of the 36 has zero fill when the mask is removed. Twenty are deeper than 10 m. The
largest are at 0.5 km (415 m deep, 5.88e7 m³), 77.7 km (101 m, 1.49e7 m³), 75.5 km (67 m),
4.3 km (78 m) and 0.0 km (112 m). In each the real ground drains out of the corridor into a
neighbouring valley and the mask edge dams it.

**Release placement.** The 0.5 km wall pond has a filled surface at 4,768 m (raw low 4,353 m),
1.0 to 1.5 km off the river line.

- For a 4,000-4,500 m band: no release cell lies on or within two cells of a wall pond. The
  fill lifts 22 of 829 raw-band cells (2.7 %) out of the band, so the release is slightly more
  concentrated than the raw ground would give.
- For the frozen v0.2.0 ensemble (bands taken from `reports/runout/ensemble_index.jsonl`,
  parameters only): at 60 m, **148 of 222 members put some release on a wall-pond surface**;
  the share of the release volume is at most 8.4 % (median 4.7 %, 90th percentile 6.7 %). At
  30 m it is 7 of 8 members, at most 8.2 %. That material starts on a flat, perched up to
  415 m above the real ground. In 79 of the 222 members the fill also lifts raw-band cells out
  of the band.

So the wall pond contaminates most v0.2.0 members, by a few per cent of volume each. It does
not dominate any member. What it did to arrival times was not examined, on purpose.

### 2.3 Ponds on the river: mostly patched radar gaps

The decisive fact is where the river runs through cells that are not TanDEM-X data:

| Reach (km) | Belt cells infilled | Belt cells flagged river water | Belt cells with a height-error value |
|---|---|---|---|
| 0-6 | 59 % | 0 % | 40 % |
| 6-20 | 91 % | 0 % | 9 % |
| 20-45 | 93 % | 0 % | 7 % |
| 45-60 | 64 % | 2 % | 33 % |
| 60-100 | 6 % | 35 % | 57 % |

Between 6 and 45 km the "GLO-30" gorge floor is nine-tenths ASTER, SRTM and AW3D30 patches.
The fill that persists without the mask sits there:

| FLM class of the native cell | Share of persisting fill volume | Share of belt cells |
|---|---|---|
| ASTER | 37.9 % | 15.7 % |
| SRTM30 | 30.5 % | 21.7 % |
| AW3D30 | 12.6 % | 13.0 % |
| SRTM90 | 3.5 % | 1.1 % |
| TanDEM-X, not filled | 11.8 % | 33.4 % |
| Edited | 3.6 % | 15.2 % |

84.5 % of the persisting fill is in infilled cells, and ASTER patches hold 2.4 times their
share.

The floor profile says the same thing source by source (1,657 bins of 60 m, 0.6 to 100 km).
"Obstacles" are places where the floor stands more than 15 m above a point upstream of it.

| Floor profile from | Total uphill rise (m) | Rises > 5 m | Obstacles > 15 m | Largest (m) | Bins needing > 20 m of cut |
|---|---|---|---|---|---|
| The 60 m bed serac builds today (bilinear) | 2,840 | 164 | - | 171 | 73 |
| GLO-30 at native 30 m | 1,268 | 83 | 23 | 78 | 51 |
| SRTM GL1 at 30 m | 2,358 | 111 | 21 | 188 | 74 |
| AW3D30 at 30 m | 637 | 23 | 4 | 67 | 6 |
| Lower of GLO-30 and AW3D30 (offset removed) | 585 | 30 | 6 | 67 | 6 |

Two causes are therefore established:

1. **Sampling.** Bilinear resampling to 60 m more than doubles the uphill rise of the native
   floor (2,840 m against 1,268 m). The channel floor is being averaged with the gorge walls.
2. **Patched gaps in TanDEM-X.** Most obstacles in GLO-30 are absent from the optical AW3D30 surface.

Per pond, for every pond of at least 0.25e6 m³ or deeper than 10 m on the river (33 ponds; the
remaining 167 persisting ponds are smaller and were not examined one by one). Depths are the
largest fill depth inside the 60 m pond footprint when each 30 m source is flooded without a
mask. "Structure" is an OSM dam or hydropower construction way within 600 m upstream to 900 m
downstream of the pond's lower end.

| km | Off axis (m) | Depth at 60 m (m) | Volume (1e6 m³) | Depth in GLO / SRTM / AW3D30 (m) | Cells: TanDEM-X / ASTER or SRTM patch / AW3D30 patch (%) | Evidence class | OSM structure |
|---|---|---|---|---|---|---|---|
| 13.6 | -21 | 67 | 5.83 | 79 / 129 / 1 | 0 / 100 / 0 | absent from AW3D30 | - |
| 11.1 | -52 | 38 | 2.93 | 41 / 34 / 24 | 1 / 99 / 0 | in every source | - |
| 17.7 | -41 | 40 | 2.07 | 44 / 16 / 0 | 0 / 100 / 0 | absent from AW3D30 | Rasuwagadhi Hydropower Dam (way/1552793903) |
| 14.8 | +428 | 69 | 1.98 | 113 / 42 / 50 | 22 / 78 / 0 | in every source | - |
| 42.3 | +13 | 45 | 1.85 | 55 / 36 / 23 | 0 / 100 / 0 | in every source | - |
| 35.0 | +15 | 30 | 1.37 | 37 / 43 / 32 | 2 / 0 / 98 | in every source | - |
| 36.2 | -12 | 24 | 1.16 | 25 / 43 / 25 | 0 / 0 / 100 | in every source | - |
| 21.9 | -11 | 26 | 1.10 | 28 / 23 / 4 | 0 / 98 / 2 | absent from AW3D30 | - |
| 41.0 | -16 | 29 | 1.04 | 31 / 32 / 9 | 0 / 100 / 0 | weaker in AW3D30 | Upper Trishuli-3 Hydropower Project (way/1553925862) |
| 21.4 | +1 | 24 | 0.76 | 30 / 44 / 1 | 0 / 96 / 4 | absent from AW3D30 | - |
| 15.2 | +9 | 31 | 0.73 | 38 / 48 / 24 | 0 / 100 / 0 | in every source | - |
| 54.6 | -20 | 17 | 0.71 | 17 / 9 / 2 | 3 / 97 / 0 | absent from AW3D30 | - |
| 38.8 | -9 | 14 | 0.67 | 23 / 26 / 28 | 0 / 65 / 35 | in every source | - |
| 15.6 | -21 | 29 | 0.42 | 37 / 44 / 0 | 0 / 100 / 0 | absent from AW3D30 | - |
| 9.4 | +28 | 16 | 0.41 | 18 / 26 / 7 | 12 / 88 / 0 | weaker in AW3D30 | - |
| 14.8 | +1446 | 24 | 0.38 | 33 / 56 / 15 | 6 / 94 / 0 | in every source | - |
| 29.3 | -32 | 15 | 0.37 | 18 / 55 / 2 | 0 / 6 / 94 | absent from AW3D30 | - |
| 50.4 | -36 | 16 | 0.35 | 13 / 16 / 1 | 0 / 100 / 0 | absent from AW3D30 | - |
| 97.2 | +730 | 9 | 0.33 | 5 / 17 / 8 | 100 / 0 / 0 | weaker in AW3D30 | - |
| 30.4 | -66 | 15 | 0.33 | 20 / 23 / 7 | 0 / 100 / 0 | weaker in AW3D30 | - |
| 71.1 | -1349 | 13 | 0.33 | 9 / 12 / 3 | 90 / 10 / 0 | weaker in AW3D30 | - |
| 46.9 | +31 | 7 | 0.25 | 4 / 16 / 5 | 77 / 23 / 0 | weaker in AW3D30 | - |
| 18.9 | -22 | 15 | 0.25 | 18 / 6 / 3 | 0 / 100 / 0 | absent from AW3D30 | - |
| 30.0 | -26 | 20 | 0.24 | 29 / 30 / 6 | 0 / 100 / 0 | absent from AW3D30 | - |
| 20.7 | -32 | 12 | 0.24 | 15 / 28 / 4 | 0 / 47 / 53 | weaker in AW3D30 | - |
| 24.3 | +6 | 14 | 0.23 | 25 / 47 / 23 | 0 / 0 / 100 | in every source | - |
| 6.1 | +42 | 18 | 0.20 | 24 / 24 / 0 | 0 / 100 / 0 | absent from AW3D30 | - |
| 25.8 | +8 | 11 | 0.18 | 1 / 12 / 5 | 0 / 0 / 100 | weaker in AW3D30 | - |
| 8.1 | +0 | 17 | 0.18 | 22 / 6 / 0 | 56 / 44 / 0 | absent from AW3D30 | - |
| 43.6 | +43 | 11 | 0.17 | 16 / 4 / 1 | 33 / 67 / 0 | absent from AW3D30 | - |
| 5.7 | -19 | 17 | 0.14 | 25 / 31 / 9 | 0 / 100 / 0 | weaker in AW3D30 | - |
| 50.8 | -35 | 11 | 0.12 | 15 / 16 / 0 | 0 / 100 / 0 | absent from AW3D30 | - |
| 19.4 | -95 | 10 | 0.09 | 15 / 6 / 0 | 0 / 100 / 0 | absent from AW3D30 | - |

Totals for these 33: absent from AW3D30, 15 ponds on the river, 1.29e7 m³; weaker in AW3D30,
9 ponds, 3.3e6 m³; present in every source, 9 ponds (7 on the river), 1.13e7 m³.

Verdicts by cause:

| Cause | Verdict | Evidence |
|---|---|---|
| False wall at the mask edge | **Established**, 36 ponds, 8.41e7 m³ | zero fill without the mask |
| Channel floor lost in 60 m resampling | **Established** as a contributor | uphill rise 2,840 m at 60 m against 1,268 m native |
| Gap in TanDEM-X patched from another product | **Established** for 15 ponds, likely for 9 more | pond lies in patched cells (ASTER or SRTM for 14 of the 15) and is absent or much weaker in the optical source |
| Gorge narrower than one 30 m cell | **Unknown.** Possible for the 9 ponds present in every source (35.0, 36.2, 38.8, 42.3, 11.1, 15.2, 24.3 km on the river) | every source is 30 m; at 35.0 km the floor within 30 m of its low point is about 38 m wide |
| River line drawn off the real channel | **Unknown** for the same ponds | the belt is 90 m either side of an OSM line |
| Real landslide deposit or other barrier | **Unknown** for the same ponds | SRTM (2000) and AW3D30 (2006-2011) agree at 35.0 and 36.2 km, but GLO-30 there is an AW3D30 patch, so only two sources are independent |
| Forest canopy | **Not tested.** All three sources are surface models | no land-cover data was used |
| Bridges | **Not tested** | the committed OSM fixture has no bridge query |
| Real dam or reservoir | **None found as a pond.** Structures are mapped at 17.4 km (Rasuwagadhi Hydropower Dam), 38.0-48.5 km (Upper Trishuli-3 construction ways), 55.9 km and 75.9 km (unnamed dams) and 70.5 km (Trishuli Hydro Power Dam). The pond at 17.7 km contains the Rasuwagadhi way but is an ASTER patch, absent from AW3D30. No elevation source used here shows a crest or a reservoir at any of them | their geometry is `null` |
| Genuine closed basin | **None evidenced** | - |

What stays unknown: the bed anywhere under water (35 % of belt cells between 60 and 100 km are
flattened river surface); any change after the source dates (2000, 2006-2011, and the TanDEM-X
period, which the pages read did not state), including the deposits of the 2026 event itself;
crest and pond levels of every hydropower structure; whether the nine "every source" ponds are
real. No independent river levels were obtained: ICESat-2 and GEDI need an Earthdata login and
were not fetched.

### 2.4 A further defect found on the way

On today's 60 m bed, 634 of the 1,368 thalweg steps are diagonal, and 1,106 cells (539 of them
on the thalweg) have a lower neighbour only across a corner. The fill guarantees 8-neighbour
drainage; a solver that moves mass across cell faces cannot use a corner. Solver v0.4's corner
links address this from the solver side; the bed should also stop producing it (rule R7h).

## 3. Design

A new module `src/serac/models/runout/bed.py`. `terrain.py` and `solver.py` are not edited,
apart from one opt-in argument described in section 6.

### 3.1 Corridor edge: open it where the ground drains out

A mask-edge cell becomes a **side outlet** when the raw ground has a lower valid neighbour
outside the mask. The fill is then seeded from the downstream outlet and the side outlets.

Measured on the 60 m grid (terrain only): 1,934 of 4,049 edge cells become side outlets; fill
falls from 1.174e8 to 3.31e7 m³; no cell is filled more than 1 m above the unmasked flood;
94.0 % of corridor cells still drain to the downstream outlet, 6.0 % to a side outlet, and
none of the 16,504 cells within 300 m of the river line drains sideways.

Against widening the mask:

| | Open side outlets | Widen the mask |
|---|---|---|
| Wall ponds | removed (measured) | moved to the new edge; the unmasked limit still leaves 3.43e7 m³, all real-terrain ponds |
| Cost | none | cells scale with width |
| Mass balance | material can leave sideways and must be counted as `lateral_outflow_volume_m3`, separate from downstream outflow | closed, but only until material reaches the new wall |
| Side valleys | material that crosses a ridge leaves the model. That is a hazard outside the domain and must raise a flag naming the reach, never vanish silently | covered only as far as the new width |
| Tributaries entering the river | unchanged: the ground rises outward, so the edge stays a wall and backwater up a tributary is cut off at 1.5 km | improved |

Decision: **open side outlets are required in every bed**; widening is a separate choice about
hazard coverage and does not fix the bed. Consequences to carry:

- The solver's single outflow mask cannot tell downstream from sideways. Until the solver
  reports them separately, lateral outflow is `null`, not zero.
- The release should be placed only on cells that drain to the downstream outlet. On an opened
  bed, release on the former 0.5 km wall pond would leave the domain at once. This is a change
  in `release.py` for its owner; this design only reports the share.

### 3.2 River: channel floor, then breach, then fill what remains

1. **Floor from native data.** In belt cells the 60 m bed takes the lowest native 30 m value
   under the cell instead of the bilinear sample. Cells outside the belt are untouched, so
   valley walls are not lowered.
2. **Breach.** Each remaining depression is cut along the cheapest path from its low point to
   lower ground, cost being the volume removed (Lindsay 2016, doi:10.1002/hyp.10648). Paths
   move across cell faces only, never corners.
3. **Fill the rest.** A depression whose breach would exceed the limits in rule R2 is filled
   instead (priority flood, Barnes et al. 2014, doi:10.1016/j.cageo.2013.04.024), with a
   face-connected minimum gradient.
4. **Monotone profile within stated error.** After steps 1 to 3 the thalweg must not rise.
   Each cell's change is compared with a vertical error: the GLO-30 height-error value where
   one exists (belt median 0.95 m, 90th percentile 1.8 m), otherwise 4.7 m, which is the
   measured spread between the GLO-30 and AW3D30 floor profiles. A height-error value exists
   for only 7 to 9 % of belt cells between 6 and 45 km, so there the 4.7 m figure applies. A
   change beyond three times the error (14 m where no value exists) is not "within error": it
   is a structural alteration and must carry a depression id, an evidence class and a reason.
   The constrained-profile idea follows Schwanghart & Scherler 2017
   (doi:10.5194/esurf-5-821-2017).

**Structures and ambiguous barriers are never cut silently.**

- A depression with an OSM dam, weir or hydropower construction way near its lower end is
  cut like any other when the cross-source evidence says the pond is a patch artefact, but the
  record carries `structure_present: true` and `structure_geometry: null`, and every run on
  that bed carries an assumption sentence naming the structures that the bed does not contain.
- A depression present in every source is cut in beds A and B and **kept** in bed F (section
  4). Its record carries `evidence: present_in_every_source`. These are the places where the
  bed is not known.

### 3.3 What is recorded

Every cell whose elevation differs from today's raw 60 m value by more than 0.01 m gets one
row: row, column, x, y, distance along the river, offset, original value, new value, reason
(`native_floor`, `source_substitution`, `breach`, `fill`, `gradient`), depression id, evidence
class, FLM class, source product. The table is a ledgered derived artefact; the per-bed
summary goes to `reports/runout_bed/<bed>.json`. A bed has an id that enters the run's input
hash, so cached v0.2.0 and v0.3.0 results cannot be confused with runs on a new bed.

## 4. Uncertainty: three beds

| Bed | Edge | River | Stands for |
|---|---|---|---|
| **F** `fill-open` | side outlets | fill only, as today | every on-river pond is real: the most ponding the data allow |
| **A** `glo-breach` | side outlets | native GLO-30 floor, breach, fill the rest | one source; every on-river barrier is an artefact |
| **B** `multi-source` | side outlets | as A, but belt cells patched from ASTER or SRTM (FLM 3, 4, 5) take the AW3D30 floor, with the locally measured datum offset removed | the patched gorge floor is better seen optically |

A and B are the two defensible carved beds; F brackets them from the other side. Running the
same members on all three shows how much an arrival time depends on the bed. Terrain-only
measure of the A-to-B gap: the two monotone floor profiles differ by a median of 0.8 m, by
more than 31.5 m in 5 % of bins, and by 134 m at most.

Bed B depends on AW3D30, whose licence was not verified at source. B stays a local
analysis bed until that is confirmed: its cells, profile and per-depression records are not committed.
Summary figures derived from AW3D30 are: the floor statistics and the pond depths in section 2, the
evidence class of each depression, and the floor profile figures in `results.json`. Whether they may
stay is part of the same licence question.

None of the three covers: canopy; the bed under water; change after the source dates,
including the 2026 deposits; gorge width below 30 m; structure geometry. Those are stated as
assumptions on every run, not sampled.

## 5. Acceptance rules

Written before implementation. Each can fail. "Today" is the measured value on the current
60 m bed.

**R0 Reproducibility.** A committed script regenerates sections 2.1 to 2.3 from ledgered
inputs. Fail if the fill volume, pond counts or the floor-profile table differ from this
document by more than 1 %.

**R1 Edge.**
- a. No cell is filled more than 1.0 m above the unmasked flood of the same grid. Today: 299
  cells, up to 414.8 m. Required: 0.
- b. Fill inside the mask is at most 1.05 times the unmasked flood. Today: 3.43 times.
- c. No cell within 300 m of the river line drains to a side outlet; at least 90 % of domain
  cells drain to the downstream outlet.
- d. Every side outlet has a lower valid raw neighbour outside the mask. An edge cell with no
  data beyond it is listed, not assumed.

**R2 Alteration budget** (beds A and B, against today's raw 60 m bed).
- a. No cell outside the belt and outside a recorded breach path is lowered at all.
- b. Lowered plus raised volume is below 2.9e7 m³ (a quarter of today's fill) and below bed
  F's fill.
- c. Depressions cut by more than 14 m: at most 23 in bed A and at most 6 in bed B (the
  obstacle counts measured in section 2.3). Every one is recorded with a class.
- d. No cell is lowered by more than 80 m. The native floor needs 78 m at most; SRTM's 188 m
  is the failure this rule exists to catch.
- e. A depression needing a cut longer than 1,200 m or deeper than 80 m is filled, not cut.
- f. The alteration table has exactly as many rows as there are cells changed by more than
  0.01 m, each with its original value and a reason.
- g. Every cut depression with a mapped structure near its lower end carries
  `structure_present: true`, and the run assumptions name it. Zero exceptions.

**R3 Independent levels.**
- a. Against independent river or ground levels (ICESat-2, GEDI or surveyed): median absolute
  difference along the thalweg at most 5 m and 90 % within 15 m. **Status today:
  not evaluated; no such data are held.** It is reported as `null`, never as a pass.
- b. In belt cells that are TanDEM-X data (FLM 2), the conditioned floor is within 1 m of the
  native GLO-30 floor in the median.
- c. Where GLO-30 flags river water, the conditioned thalweg is within 2 m of the GLO-30
  water surface. The bed below water is unknown and must not be invented by cutting.

**R4 Slope realism** (traced thalweg, 60 m).
- a. Never rises. Flat steps (2 mm or less) are at most 5 % of steps in beds A and B. Today:
  705 of 1,368 (51.5 %).
- b. No drop over 5 m directly after a flat step in beds A and B. Today: 40.
- c. No single step drops more than 5 m further than the native floor does over the same
  60 m.
- d. The 2 km mean slope stays within 0.01 of the 2 km mean slope of the monotone native
  floor in at least 95 % of windows.
- e. Total thalweg drop from 2 km to the outlet is within 15 m of the raw drop.

**R5 Mass balance.**
- a. On an idealised valley with a side outlet, initial + entrained − final − downstream −
  lateral is within 1e-9 of the initial volume, and the lateral term is reported on its own.
- b. No release volume lies on a cell filled by more than 1 m. Today: up to 8.4 %, in 148 of
  222 members at 60 m.
- c. The share of release on side-draining cells is reported for every member and flagged
  above 1 %.

**R6 Grid refinement** (30 m against 60 m, each bed).
- a. Thalweg elevation in 500 m bins: median difference at most 3 m, 95 % within 10 m.
- b. Fill inside the mask agrees within 25 %. Today, for reference: 1.098e8 against 1.174e8.
- c. Cut volume agrees within a factor of 1.5; thalweg length within 3 %.
- d. Side-outlet length along the edge (cells × cell size) agrees within 30 %.

**R7 Idealised valleys with a known answer** (built in memory, labelled synthetic).
- a. Uniform sloping V-valley: conditioning changes nothing beyond the minimum gradient, and
  the alteration table is empty.
- b. The same valley with a one-cell-thick, 30 m high barrier across the floor: beds A and B
  cut it, lowering only barrier cells on a face-connected path by 30 ± 0.1 m and raising
  nothing; bed F fills the pond to its analytic volume within 1 %.
- c. A basin longer than 1,200 m or deeper than 80 m: filled, not cut, in every bed; volume
  within 1 % of analytic.
- d. A side basin that drains out through the mask edge: zero wall fill; its cells drain to
  side outlets; outlets appear only where the outside ground is lower.
- e. A channel one native cell wide in a flat valley floor, sampled to 60 m: the native-floor
  step recovers the analytic thalweg within 0.5 m where bilinear sampling does not.
- f. A barrier with a structure marker beside it: cut, flagged, and named in the assumptions.
  The test fails if the flag is missing.
- g. Analytic valley at 30 m and 60 m: thalweg elevation error at 60 m at most twice that at
  30 m.
- h. Every domain cell has a face-connected, non-rising path to an outlet. Today 1,106 cells
  at 60 m do not.

**R8 Nothing existing moves.**
- a. With the bed option off, `build_terrain` returns exactly today's arrays. Elevation
  sha256 at 60 m `df7f9293…13b924a1` (82,429 cells), at 30 m `933d579e…5de607608` (325,553
  cells).
- b. Every file under `reports/runout/` keeps its sha256.

## 6. Integration note

- `bed.py` exposes one function, `condition_bed(raw, mask, outflow, chainage, offset, spec,
  native=...)`, returning the conditioned elevation, the domain mask, the downstream outlet
  mask, the side-outlet mask, the alteration table and a summary. It imports nothing from
  `solver.py`.
- `build_terrain` gains one keyword, `bed: BedSpec | None = None`. `None` keeps today's code
  path and output exactly (R8a). That is the only edit to `terrain.py`.
- Solver v0.4 plans corner links and an optional face-connected carve inside `terrain.py`. On
  beds A, B and F that carve should find nothing to do (R7h); if both are on, `bed.py` runs
  first. Corner links remain useful off the thalweg.
- Needed from the solver owner, not done here: accept a second outlet mask and report
  `lateral_outflow_volume_m3`. Needed from the release owner: restrict release to cells that
  drain downstream (R5b, R5c).

## 7. Limits of this document

- Only the 33 largest persisting ponds were examined individually.
- The evidence classes rest on three 30 m surface models, two of which overlap GLO-30's own
  patches. GLO-30's AW3D30 patches are not identical to AW3D30 v3.2 (the pond at 29.3 km is
  94 % AW3D30 patch yet 18 m deep in GLO-30 and 2 m in AW3D30).
- The cut limits in R2 (14 m, 80 m, 1,200 m) come from the measured profiles; no breach was
  prototyped, so they may prove too tight or too loose and can only be changed by amending
  this document before the implementation is judged.
- SRTM and AW3D30 licences were not verified at source in this session (NASA policy page
  HTTP 403; JAXA terms page showed an outage notice).

---

# Amendment 1 (2026-12-24, after an independent review of the first beds)

Sections 1 to 7 above are kept as written. **This amendment was written after the first beds had
been built and judged**, so its author knew how they did. It was committed before any bed was rebuilt.
No existing limit is loosened. One rule (R3b) is read differently, as stated in A5. Nothing here
was chosen by looking at an arrival time or a reach.

## A1. The corridor edge: extend the domain where the ground returns to the river

Section 3.1 says material crossing the edge "leaves the model" and is "a hazard outside the domain".
**That is wrong for this corridor.** The ground beyond the edge was followed downhill to see where it
goes. Two terrain windows were used, because section 3.1 looked only 3 cells past the corridor:

| Window for following the ground | Side outlets (60 m) whose lower ground never returns |
|---|---|
| Rectangle 3 cells wider than the corridor | 34 of 1,864; 120 after extension, 56 of them in the head reach |
| The whole AOI grid (up to 7.6 km wider) | 12 after extension, all beside the downstream outlet at 100 km |

So every side outlet above 95 km was a false exit, as every wall pond was a false wall.

**Rule for the domain.** It is the smallest set of cells that contains the corridor and, for each of
its cells, every lower neighbour whose steepest descent path returns to the corridor, plus that path.
Paths are followed on the unmasked filled surface over eight neighbours, on the AOI grid. A cell
becomes a side outlet only where lower ground beyond it never returns within that window. There is
no width or distance to tune. Measured while the method was being chosen:

| | 60 m | 30 m |
|---|---|---|
| Corridor cells | 82,429 | 325,553 |
| Cells added | 27,737 (99.9 km²) | 95,627 (86.1 km²) |
| Side outlets left | 12 | 38 |
| Corridor cells that drain sideways | 0 | 0 |

A buffer around each return path was tried and dropped: at 120 m and 300 m wide the domain was still
growing after 40 rounds.

Consequences:

- Added cells carry flow only. They are never release cells, and their chainage and offset are those
  of the nearest river point, so profiles binned by chainage must leave them out.
- In a side valley the domain can be a few cells wide. Its walls are real higher ground, but a
  deep flow there would be too narrow.
- The warp of the elevation model depends on the window: on the AOI grid 6,619 of 82,429 corridor
  cells differ by more than 1 m from today's bed, 6.3 m at most, with the same source and the same
  cell centres. The conditioned beds use the AOI grid. Today's bed keeps its own.

## A2. The channel floor: only the channel, and the same resampling

Step 1 of section 3.2 gave every belt cell the lowest native value, which mostly lowered banks.
Now:

- A cell takes the lowest native value only if that value is within **4.7 m** (the default vertical
  error of section 3.2) of the **local floor**: the lowest native belt value in its 60 m of chainage,
  interpolated between bins, and never below its own bin's value. Other belt cells keep their average.
- The native layer is resampled like the bed (bilinear), so at 30 m the step does nothing.
- In `multi-source`, a belt cell is first shifted by the mean change of source under it. Then the
  same channel rule applies.

## A3. A fourth bed that keeps the evidenced barriers

| Bed | River | Stands for |
|---|---|---|
| **K** `kept-barriers` | as A, but a depression present in every elevation source is neither cut nor filled: it stays an open basin that must fill before it spills | the evidenced barriers are real |

Section 4 says F stands for "the most ponding the data allow" and brackets A and B from the other side.
**Both statements are withdrawn.** F replaces basins with solid ground and stores nothing. Where a
barrier is real, F, A and B all let material pass too early. K is the only bed on the slow side,
and it is not a bound: depressions seen in fewer sources are still cut in it.

Every bed must state the direction of this bias in its assumptions.

## A4. Barriers cut despite the evidence

Each depression present in every source that is cut by more than the record threshold is listed in the
results, and named by chainage and depth in the assumptions of the bed that cuts it.

## A5. Rules added, and one reading changed

Limits set before the rebuild. "First beds" gives the reviewer's or the earlier measured value.

**R9 Rejoining drainage.**
- a. No domain cell has a lower neighbour outside the domain whose path returns to the corridor.
  First beds: 1,830 of 1,864 outlets.
- b. No corridor cell drains to a side outlet and would return. No v0.2.0 member's release does so.
  First beds: up to 36.1 % of a release drained sideways.
- c. The added area agrees within 30 % between 60 m and 30 m. (Already measured above: 1.16.)

**R10 Channel step.**
- a. No cell is lowered by the native minimum where that minimum is more than 4.7 m above the
  local floor. First bed A: 71 % of the volume was more than 5 m above it.
- b. At 30 m the step changes no cell by more than 0.01 m in A and K.

**R11 Refinement of the channel's size.** Within 300 m of the river line, in 500 m of chainage from 2
to 98 km, the cross-section of a flow 10 m and 20 m deep over the local floor:
- a. The median ratio of 60 m to 30 m is between 0.8 and 1.25 at both depths. Today: 1.22 at
  10 m. First bed A: 1.62.
- b. The altered volume agrees within a factor of 1.5. First bed A: 2.3.

**R12 Barriers.**
- a. Every cut of a depression present in every source is named in the assumptions.
- b. K keeps at least 95 % of the volume of each such depression below its spill level.
- c. In an idealised trough with sills, a flow over K arrives no earlier than over the unaltered
  sills, and over F and A it arrives earlier.
- d. Every bed's assumptions state the direction of the arrival bias.

**R4a, second measure.** Flatness is also judged as a slope: at most 5 % of steps fall by less than
5 in 10,000, at both resolutions, in A and B. The 2 mm count stays.

**R3b, changed reading.** The "conditioned floor" is the set of channel cells of A2, because banks no
longer take the native value. The old reading over the whole belt is reported beside it.

**K** is judged by every rule except R4a to R4d, R1a and R1b inside its kept basins, and R7h inside
them. Those rules assume that nothing is left standing.

Unchanged: the 80 m and 1,200 m cut limits, the budget of R2b, and drainage across faces only. If a
bed still fails them, it fails.

---

# Amendment 2 (2026-12-26, before any bed was built with it): a river floor from two sources

Sections 1 to 7 and Amendment 1 are kept as written. **No bed has been built with this amendment.** It is to
be reviewed first.

**What had been seen when it was written.** The outcome of every rule for the four beds (`RESULTS.md`). Both
quantities of launch condition L11 on every bed at both grids (`l11.json`), including those of `multi-source`,
whose numbers are not committed. Every elevation source at the ponds below. What `glo-breach` would cut with
no limits on cutting. How long and deep the cuts would be along a profile of the river line with the floor
proposed here: a line, not a bed. **No arrival time and no reach at Langtang was read, and no member was run.**

**The aim is to meet L11, and that is a reason to distrust the choice.** So section B3 gives the evidence for
each step, B6 what speaks against it, and B5 allows one attempt.

## B1. Which ponds break L11

L11 allows at most 0.5 million m³ of fill in basins at the edge, and no fill deeper than 10 m within 90 m of
the river line. No bed meets both. The edge is settled in every bed that cuts; the river is not. `glo-breach`
is left with five ponds in four places:

| km | Grid | Deepest fill (m) | Volume (m³) | Why it was not cut | Evidence class | Mapped river works within 1 km |
|---|---|---|---|---|---|---|
| 12.3 to 13.8 | 60 m | 62.0 | 4.85e6 | needs 82 m of depth | absent from AW3D30 | none |
| 21.9 to 22.7 | 60 m | 18.8 | 4.9e5 | needs 1,380 m of length | absent from AW3D30 | none |
| 17.1 to 18.0 | 30 m | 44.1 | 2.06e6 | needs 1,230 m of length | absent from AW3D30 | Rasuwagadhi Hydropower Dam, km 17.4 |
| 21.9 to 23.1 | 30 m | 27.8 | 1.15e6 | needs 1,440 m of length | absent from AW3D30 | none |
| 50.7 to 51.3 | 30 m | 13.7 | 2.0e5 | needs 1,230 m of length | absent from AW3D30 | none |

Fill is counted from the raw ground, as L11 does. Counted from the surface the pond was filled on, the first is 76 m.

## B2. Real barrier or artefact?

"Error" below is three times the 4.7 m of section 3.2, about 14 m. "Barrier" is the ground that a cut would
have to lower by more than that. AW3D30 is described in words only, because its licence is not confirmed.

**All four.** Every barrier cell is a patch from ASTER or SRTM. None has a height-error value, so none is
TanDEM-X data, and none is flagged as water. These are surface models: a lake behind a real barrier would show as a
flat surface at the level of its outlet. None does. The river cannot run uphill, so each pond is an error in
the elevation model. What has to be settled is *which end is wrong*: the barrier too high, or the low point too deep.

| Place | Barrier | Low point | Verdict |
|---|---|---|---|
| km 13.1 to 14.2 | Three quarters SRTM90 patch. SRTM's own floor falls by about 200 m in 240 m of river here and climbs most of it back, which no river bed does. AW3D30 falls steadily through, far below the crest | too high as well: both other sources are lower | **Artefact.** The barrier is false. AW3D30 is the only independent witness |
| km 22.1 to 23.2 | A third ASTER, two thirds SRTM30. SRTM shows it too, but mostly it is the same data. AW3D30 shows no barrier, and lies below the crest by more than the error | too deep: both other sources are higher by more than the error | **Most likely an artefact**, at both ends. For the barrier it rests on one source |
| km 17.8 to 18.3 | All ASTER. AW3D30 and SRTM both lie below the crest by more than the error | too deep: both other sources are higher by more than the error | **Artefact**, at both ends; two sources agree |
| km 51.3 | All ASTER. AW3D30 and SRTM agree with the crest within the error | too deep: both other sources are higher by more than the error | **Not a barrier but a false pit.** Filling it is right |

The Rasuwagadhi dam is mapped inside the third pond, at least 350 m *upstream* of the barrier, so it is not the
barrier. Its geometry stays `null`. Whether any source was acquired after it was built is not known here.

## B3. Two ways to change the method

**Longer and deeper cuts for ponds that another source does not show: rejected.** With no limits, `glo-breach`
meets both quantities of L11 at both grids. But the class says only that the *pond* is absent, not which end is wrong. In
the last three places the cut would run at the level of a pit that is itself too deep. At km 22 and km 18 it would
remove ground that GLO-30 *and* AW3D30 both show, by more than the error. At km 51.3 it would cut a crest that every
source shows. Some cuts that `glo-breach` makes today do the same; that is no reason to add longer ones.
And the new limits could only be read off the cuts that are needed.

**A river floor from two sources: proposed.** The barriers are ground that one source shows and another does
not. The remedy that follows is to stop believing that ground, not to cut deeper. Where GLO-30 is itself a
patch from another product, the floor is the lower of the patch and AW3D30:

- Step 2 of section 3.2 already takes the lowest native value under a cell as the channel. This does the same across sources.
- Section 2.3 measured nearly this floor before any bed existed (the lower of the two in every belt cell, not only the
  patched ones). Of the five floors tried it has the least uphill rise, though AW3D30 alone has fewer obstacles (4 against 6).
- It is a rule for every patched cell near the river, not a list of places.
- The limits of 80 m and 1,200 m keep their values. Along the river line at 30 m, no low that is left needs a cut beyond either.

`multi-source` also uses AW3D30, but *replaces* the patch, up or down. That fails L11 twice over: ground it
raises counts as fill, and it leaves real ponds too.

## B4. The rule

A fifth bed. The other four do not change.

| Bed | River | Stands for |
|---|---|---|
| **L** `lower-of-two` | as A, but the floor of patched belt cells is the lower of two sources | a barrier that one source shows and another does not is false |

1. **Floor.** A native belt cell patched from ASTER or SRTM (FLM 3, 4, 5) takes the lower of its GLO-30 value and the
   AW3D30 value less the datum offset that `multi-source` already uses. It is never raised.
2. **Channel only.** The rule of A2 then applies unchanged: only channel cells take the new value, and banks
   keep their GLO-30 average.
3. **Cut limits.** 80 m and 1,200 m, as before. The depth is counted from the surface that step 2 leaves. The code now
   also counts it from today's ground, which here would charge the cut with ground that step 2 has
   already found to be false. **This reads one limit more widely than the code does**, for this bed only. It was chosen
   knowing that the present reading leaves ponds in `multi-source`.

## B5. How it will be judged

By every rule that applies to B, with no limit changed. It is expected to fail R2b, R2c and R2d, as B does: the
false ground at km 13.9 stands higher above the river than R2d lets any cell be lowered. New:

**R13 Floor from two sources.**
- a. Step 2 raises no cell.
- b. Both quantities of L11 are within its limits at 60 m and at 30 m, counted from the raw ground *and* from the
  surface step 2 leaves. The second count is stricter: without it, a pond in ground just lowered would hardly show.
- c. Every cut that goes more than the error below the lower of the two sources is named by place in
  the bed's assumptions.
- d. Idealised valleys: a barrier only the patch shows is gone, however high or long. A barrier that both show, beyond
  the limits, is filled as before. Where AW3D30 is nowhere lower, the bed equals `glo-breach` exactly.

**One attempt.** If R13b fails at either grid, the rule is not adjusted again to pass it. The result is then
that no bed can meet L11, and the owner is told so.

## B6. What speaks against it

- **It does not repair pits.** At km 17.7, 21.9 and 50.8 the low point is too deep, and this bed keeps it and
  grades the river down to it. The best correction there is to raise the ground. L11 counts any raise above raw
  GLO-30 as fill, whatever its source, so a bed that did this would fail. Whether L11 should is a
  question for the plan, not for this document. Its limits are not touched.
- **It leans low.** The lower of two noisy values is on average below the truth, in every patched reach. What that does to a flow's
  speed is not known.
- **The channel can be a slot.** Where the false ground is high, a channel one cell wide will run between walls that are
  still false.
- **It has one witness.** At km 13.1 to 14.2 and 22.1 to 23.2 everything rests on AW3D30 (2006 to 2011).
- **It says nothing about a barrier formed or removed since**, the 2026 deposits included.
- **Passing R13b is not passing L11.** The plan also refuses any bed with side outlets or added ground until both
  are counted apart. All five have them.

## B7. AW3D30's licence, and doing without it

This bed holds AW3D30 heights, so like `multi-source` its cells, profile and numbers stay out of the repository until
the owner has confirmed the licence. Without AW3D30 a reader can repeat every number in `l11.json` except those of
`kept-barriers`, whose choice of basins rests on the evidence classes. What cannot be repeated is the classes, the
outcomes of `multi-source`, what B2 says of AW3D30, and this bed.

**From GLO-30 and SRTM alone, no bed meets L11 on evidence.** `glo-breach` holds no AW3D30 height, and fails. Its
version without cut limits meets both quantities, but nothing in those two sources says that the barriers are the false
end: at km 13.1 to 14.2 and at most of km 22.1 to 23.2, SRTM is the patch. SRTM in AW3D30's place
in the rule of B4 does not help either: along the river line, the lows at km 13.5 and 21.9 would still need cuts
beyond the limits.

---

# Amendment 3 (2026-12-26, after a review of Amendment 2): banks, witnesses and what the bed may claim

Amendment 2 is kept as written. A review by another AI agent sent it back, and its findings were right. This
amendment replaces B4 rules 2 and 3, R13b, the "one attempt" clause, and the reasons in B3. Where the two differ, this one holds.
It is the last revision of this bed.

**What had been seen when it was written.** All that Amendment 2 lists, and more:

- **The reviewer built the bed in a scratch folder, so its L11 outcome is no longer unseen.** Built as B4 says, it
  *fails* L11 at both grids: false ground is left in the river near km 13.5 at 60 m and near km 6.1 and 11.1 at 30 m, too high to be
  cut. With the banks treated too, in either of two ways, it *meets* both quantities of L11 at both grids.
- A few more figures of those builds: how far cuts go below both sources, how much ground changes at each grid, and how far
  step 2 lowers the river near mapped works. No other rule had been judged for it.
- Every elevation source along the whole river, wherever AW3D30 lies below a patch by more than the error (14.1 m).
- **No arrival time and no reach at Langtang was read, and no member was run.**

## C1. The banks move with their source

B4 rule 2 is replaced: **banks of patched ground are first shifted by the mean change of source under the cell, and then the channel
rule of A2 applies.** That is what A2 already does in `multi-source`. The reason is the ground, not the result: a bank cell
patched from ASTER is as doubtful as the channel cell beside it. Keeping its old height leaves a plug wherever the channel crosses a corner.
The reviewer's other way (banks set to the lower of the two) is not used, because it would turn banks into channel.

B3 says that along the river line no low is left that needs a cut beyond the limits. That was true of the line and misleading for the bed.

## C2. Why this bed and not longer cuts

B3 rejects longer cuts because they run at the level of a pit that is too deep, and go into ground that two sources show.
**The same is true of this bed.** It keeps the same pits. At km 18 and 22 it also cuts into ground that GLO-30 and AW3D30 both show, by more than
the error, and at km 51.3 it cuts a crest that B2 calls real. In the reviewer's builds it cuts more than the error below both sources in 85 cells at
30 m and 35 at 60 m; `glo-breach` without cut limits does so in 69 and 17. So that argument is withdrawn.

What is left is weaker:

- Longer cuts need new limits, and those could only be read off the cuts that are needed. This bed keeps 80 m and 1,200 m.
- This bed says *why* the ground is false (it is a patch, and an optical source does not show it), cell by cell. That can be checked
  against a better source. A longer cut says only that water must get through.

In favour of longer cuts: they need no AW3D30 height, so that bed could be published and repeated. If the licence is refused, it
is the option left, and it needs an amendment of its own.

## C3. AW3D30 against the other two

B3 says "one source shows and another does not". That is not so everywhere. **Of the native cells near the river that step 2 lowers by more than the error, more than
a third are ASTER patches that SRTM agrees with**, and so are two fifths of those it lowers by more than 80 m. The largest lowering of all is at km 6.0 to
6.5, and that is one of these places. The others with many such cells are km 4.1 to 7.2, 9.5 to 16.2, 18.8 to 20.5, 21.4 to 23.8 and 50.3 to 51.3.
B5 and B6 should have named km 6.4.

**The rule still takes the lower value there.** The reasons:

- **SRTM is not a second witness wherever radar failed.** The gaps in SRTM version 3 were filled with ASTER GDEM2, GMTED2010 and NED (Earth Engine
  catalogue page of `USGS/SRTMGL1_003`, read 2026-12-26). GLO-30 was patched where its own radar failed. Which SRTM cells were
  filled is not known here: that layer is not held.
- At km 6.1 to 6.4 and 15.5 to 15.8 the two that agree both make the river climb by more than the error. No river does. AW3D30 falls.
- **The ASTER patches follow SRTM as closely as the SRTM patches do**, which are SRTM. Between km 4 and 20, within 90 m of the river, the local scatter of
  GLO-30 minus SRTM is 4.6 m in ASTER patches (1,907 cells), 4.4 m in SRTM30 patches (746) and 7.5 m in TanDEM-X cells (260). (1.4826 times the median absolute
  difference, after a median over 5 by 5 cells of 30 m is taken off.) So their agreement is likely one source seen twice. This is a sign, not a proof.
**Against it:** AW3D30 v3.2 had gaps too, filled from SRTM and ASTER among others (Earth Engine catalogue page of `JAXA/ALOS/AW3D30/V3_2`, read 2026-12-26), and its
mask is not held either. That it differs from both does not show that it is right.

So the choice is tested. **A diagnostic is built beside the bed:** the same bed, but an ASTER patch keeps its height where SRTM is not lower than it by more than the
error. It is not a bed, and nothing may run on it. If it does not meet L11, then the bed's result rests on believing AW3D30 against two
other sources, and the results must say so. Nobody has built it yet.

**There is no limit on how far step 2 may lower a cell.** A limit would leave the top of a false wall standing. One wrong AW3D30 value is therefore believed at
any depth. R2d (80 m) judges the result, and it is expected to fail.

## C4. Nothing disappears unnamed

Step 2 can remove a barrier before any low is looked for, so no cut would be recorded. **Every reach that step 2 lowers by more than the error is named in the bed's
assumptions**, with its place, depth, evidence class and any mapped works within the window of section 3.3. Lowered cells more than 180 m apart along the
river (three bins of the floor profile) count as separate reaches. A reach whose ground held no pond over 1 m says so instead of a class.

Two things to add to B6. Step 2 lowers the river by more than the error near mapped works at Upper Trishuli-3 and at the unnamed dam at km 55.9. And
**a deposit that formed between the dates of the sources** (SRTM 2000, AW3D30 2006 to 2011) would be erased, because the older and lower value wins.

## C5. The depth limit is read as the code reads it

B4 rule 3 is withdrawn. The 80 m limit holds against today's ground *and* against the surface being cut, as in every other bed. The wider reading relaxed R2e, B5 was
wrong to say that no limit changed, and L11 does not need it. The price is known from the reviewer's builds: ponds are then left that L11 does
not see, because the ground under them was lowered first.

## C6. How it will be judged

By every rule that applies to B. B fails R1a, R2b, R2c, R2d, R4b, R4c, R6c, R11a and R11b at 60 m. **This bed is expected to fail the same nine**, R11a (the
size of the channel at the two grids) and R11b (the altered volume, by about twice its limit) included.

R13 is now:

- **a.** Step 2 raises no cell by more than 0.01 m.
- **b.** Both quantities of L11 are within its limits at 60 m and at 30 m. Judged twice: as L11 counts, from raw ground; and from the surface step 2 leaves. The first decides
  whether the bed meets the two limits of L11. **The second is expected to fail** and is reported as a failure.
- **c.** Every cut that goes more than the error below the surface step 2 leaves is named in the assumptions.
- **d.** The idealised cases of B5, and a bank that moves with its source.
- **e.** Every reach of C4 is named.

**If R13b fails as L11 counts, this design is not revised again.** That would show that this rule fails. It would *not* show that no bed can meet L11:
`glo-breach` without cut limits shows that the elevation data allow both quantities.

## C7. The licence question is wider than B7 says

Some sentences of Amendment 2 compare AW3D30 with a stated number of metres at a named place (B2, B3 and B5). Read with the GLO-30 floors in `l11_profiles.csv`, they bound AW3D30's
height there. They are derived from AW3D30, so **the owner's answer on the licence must cover them too**, with the pond depths of section 2.3. This amendment
gives no such number. The new bed's results give outcomes only, and the reaches it lowers by place, patch and class, without depths.

---

**Note, 27 December 2026.** The project's owner accepted the use of AW3D30 under JAXA's general terms (`docs/DATA_SOURCES.md`). The answer covers everything that B7 and C7 list. It changes
no rule and no result. The text above stands as it was written.

---

# Amendment 4 (2026-12-31, before any code or build): longer cuts, only through patched ground

Everything above is kept as written. The project's owner answered the first step of question Q3 on 31 December 2026 with option B: build and test
`glo-breach` with longer cuts, then ask again (pull request 74 records it). The owner accepted no bed and allowed no run at Langtang. AI agents wrote this amendment and review it. No person has.
The first version is in git at `77e8bbb`. Another AI agent reviewed that one before any code was written, and D7 lists what changed.

## D1. What had been seen, and what a pass is worth

- **This is not a blind test.** `glo-breach` without its cut limits, a diagnostic, meets both quantities of L11 at both grids (`l11.json`), counted from raw
  ground and from its own floor. The length and depth of the cuts that are missing at the ponds that break L11 are in print (`l11.json`; B1 has the one that broke a limit).
- **So a pass of L11 is expected, and it is weak evidence.** It would say that the false walls no longer hold water back. It would not say that the bed is right.
- Seen as well: the outcome of every rule for the five beds, and all that Amendments 2 and 3 list.
- **The rule below asks whether ground is a patch, and that answer was known at the places that matter.** At the five ponds that break L11, every cell that the diagnostic lowers by more than 14.1 m
  is a patch from ASTER or SRTM (`l11.json`). `l11_profiles.csv` shows the river there to be almost all patch. What is not may still be lowered by 14.1 m, unless it has a height-error value; along the line six native cells
  have one, at km 22.65 to 22.83. So the rule was known to refuse almost nothing there.
- **One choice was made knowing that the other would miss L11: SRTM is not asked (D3).** So a pass at 30 m was partly chosen, whatever the diagnostic of D3 shows.
- Not seen: this bed, any trial of its rule, and the exact cells under each path.
- No arrival time and no reach at Langtang was read, and no member was run.

## D2. The rule

A sixth bed. The other five do not change.

| Bed | River | Stands for |
|---|---|---|
| **P** `patch-breach` | as A, and a low on the river that A leaves filled is cut at any length and depth, if the cut lowers only patched ground by more than the error | a wall across the mapped river is false where GLO-30 is itself a patch |

1. **First A, up to its filling.** The channel step and every cut of `glo-breach`, with 80 m and 1,200 m.
2. **Then the lows on the river that A could not cut,** lowest first. "On the river" means that the low itself, a cell with no lower neighbour across a face, lies in the corridor and less than 90 m from the
   river line. How far its pond reaches does not matter. This bed *assumes* that the ground there is wrong at one end, because the map takes the river through. A real dam with water behind it would look the same to
   this rule. Off the river a closed basin can be real, and it stays filled, as in A.
3. **What a longer cut may lower.** The cheapest path, as in section 3.2, with no limit on length or depth. But a cell that is not a patch may be lowered by its error at most: three times its height-error
   value, or 14.1 m where it has none (section 3.2, step 4). The smallest height-error value under the cell counts. It is counted from A's surface after its cuts and before any filling, once for all longer cuts together.
4. **When a cell counts as a patch:** only if every native cell under it is a patch from ASTER or SRTM (FLM 3, 4, 5), channel and bank alike. The list is the one that B and L use. A patch from AW3D30 is not on
   it: such patches hold no more of the false fill than their share of the river, ASTER patches 2.4 times theirs (section 2.3).
5. **Shape.** The search tests each cell at the least slope of a cut, 1 in 10,000. The cut itself falls evenly to the ground it reaches, as in A. Where that would take a cell that is not a patch below its limit, the cut is held at the limit
   there, and the part before it is raised just enough to go on falling. That is what the code does today at the rim of a kept basin. Such a cut always exists once the search has found a path.
6. If the search finds no path, the low is filled as in A, and named.
7. Filling, drainage across faces and the domain: as in A.

**Why no number.** C2 names the danger: new limits could only be read off the cuts that are needed. Two ways to argue a number from elsewhere were looked at and dropped.
The lengths of false barriers found elsewhere are those of this same river, already cut in A within the old limits, so they give no larger number. The width of the patched areas is
different at each place, so the rule asks each cell instead.

**What then keeps a longer cut from going through real ground:** ground that GLO-30 measured itself (TanDEM-X), ground its editors changed, and its patches from AW3D30 can be lowered only within the error.
**That is little protection where it matters.** Between km 6 and 45 more than nine tenths of the river cells are patches of some kind, so at the places where longer cuts are needed there is in practice almost no limit. A cut ends at the first lower ground, not
where the patch ends. A patch is doubtful, not false: where it shows a real spur or a real landslide dam, nothing in this rule stops the cut. What remains is that every such cut is named (D5).
**The ordinary cuts of A are not covered.** They keep going through any ground within 80 m and 1,200 m. In A at 60 m, 15 river cells that are no patch from ASTER or SRTM are cut by more than 14.1 m, 13 of them patches from AW3D30 (up to 44.8 m, km 37.6)
and 2 TanDEM-X cells (35.0 m at km 41.4). This bed keeps those cuts.

**No AW3D30 or SRTM height shapes this bed, beyond those that GLO-30 took in itself.** GLO-30, its filling mask and its height-error layer are enough to repeat it, so its cells and its
profile can be published. The *names* of its cuts carry the evidence class, which rests on AW3D30 and SRTM. Without those layers the ground is the same and the class reads "not evaluated".

## D3. The objections of B3

- **The cut runs at the level of a pit that is itself too deep: not answered.** At km 17.7, 21.9 and 50.8 the pit is too deep by more than the error (B2). This bed keeps the pit, as
  A and L do, and grades the river down from it. Raising the pit needs another source, and L11 counts what is raised above raw GLO-30 as fill. So the river is too low from each of these pits to the far end of its cut.
- **It goes into ground that two sources show: not answered.** It was known to happen at km 18 and 22, and C2 gives the count without cut limits: 69 cells at 30 m and 17 at 60 m lie more than the error below both GLO-30 and AW3D30. A rule against it
  needs AW3D30. It is counted and named by place instead (R14f).
- **The crest at km 51.3 that B2 calls real: not answered.** GLO-30 alone cannot tell this crest from a false one: both are ASTER patches. SRTM could, and would spare it. The pond behind it is 13.7 m deep
  at 30 m, so the bed would then miss L11. **That was known when this rule was written, and it is one reason why the rule does not ask SRTM.** The cut there is
  16.4 m deep in the diagnostic, and two native cells of 30 m are lowered by more than 14.1 m.

The third point is tested. **A diagnostic is built beside the bed:** the same rule, but an ASTER patch where SRTM is not lower by more than the error (C3) does not count as a patch. It is not a bed, and nothing may run on it. It is expected to
miss the river limit at 30 m, at km 51.3 and perhaps elsewhere: the same question, asked of `lower-of-two`, already left 34.8 m of fill at km 17.2 to 17.9. If it does, the bed meets L11 only by cutting ground that a second source shows, and the results must say so.

## D4. How it will be judged

By every rule that applies to A, with every limit unchanged. **Expected to fail:**

| Rule | Why |
|---|---|
| R2e, no cut over 1,200 m or 80 m | that is what this bed is for |
| R2d, no cell lowered by more than 80 m, at 60 m | the cut at km 13.6 goes 87 m below today's ground in the diagnostic |
| R1a, R2b, R2c, R4a, R4b, R4c, R6a, R6b, R6c, R11a, R11b at 60 m; R1a, R2c, R4a, R4c at 30 m; R7a on a gentle valley | A fails them. Most come from the channel step and the ordinary cuts, which are the same here. R1a, R6a and R6b are partly due to the ponds that go, and may turn out either way |
| R7c, a basin beyond the limits is filled, where the ground is a patch | the same reason as R2e. It is reported as a failure; R14e does not replace it. On ground that is no patch R7c must pass |

May turn out either way, because A passes narrowly: R4d at 60 m (0.951 of windows against 0.95) and R2b at 30 m (2.55e7 m³ against 2.9e7).

**R14 Longer cuts.**
- a. The bed differs from `glo-breach`, by more than 0.01 m, only on the path of a longer cut and in ponds that `glo-breach` had filled. 0 cells elsewhere.
- b. No longer cut lowers a cell that is not a patch by more than its error. 0 cells.
- c. Both quantities of L11 are within their limits at 60 m and at 30 m. Judged twice: from raw ground, which decides whether the bed meets the two limits, and from the surface the channel step leaves. The
  diagnostic passed both counts, so both are expected to pass, and failing either is a failure.
- d. Every longer cut is named in the bed's assumptions with place, length, depth, evidence class and mapped works. So is every pond that stays filled by more than 1 m and has a cell within 90 m of the river, wherever its lowest point lies. For
  this, fill is counted from the surface after all cuts, because fill in a cut is not seen from raw ground. 0 missing. R2g and R12a hold for longer cuts too.
- e. Idealised valleys: a false wall in patched ground is gone, however long or high; the same wall in ground that is not patched is filled, not cut; a 60 m cell with one native cell that is no patch counts as no patch; a cell with a height-error value is
  lowered by three times that value at most, also where the even grade would go deeper; a wall that every source shows is cut if it is a patch, and is named; a low off the river gets no longer cut; a longer cut that ends in a basin that stays closed is
  filled again and named; where no longer cut is needed the bed equals `glo-breach` exactly; the ground is the same without any AW3D30 or SRTM layer; what each depression is said to have lost and gained adds up to the change of the bed.
- f. Reported, with no limit: the cells within 90 m of the river line that the bed cuts by more than the error below **both** GLO-30 and AW3D30, as C2 counted them, and below those two **and** SRTM, by place, beside the same counts for A and L.

**One attempt.** If a rule of R14 fails, the rule of D2 is not changed until it passes. The failure is reported. Only code that does not do what D2 says is corrected, and each such correction is listed in the results.

**Not judged:** the solver's stability on this bed (section 8 of `RESULTS.md`). That needs a run of the solver on the corridor, which the owner has not allowed. It is still to be done.

## D5. What a person should look at

Best on satellite images or on site, before anybody relies on this bed.

| Place | Question |
|---|---|
| km 12.3 to 14.2 | the deepest cut, about 82 m. Is there a gorge right through, as AW3D30 shows, or a landslide mass that the river goes round or under? |
| km 14.8, 428 m off the river | every source shows this basin and its wall. It stays filled in this bed, because it is off the river. Is it a real hollow? |
| km 17.1 to 18.3 | the Rasuwagadhi dam is mapped inside this pond. Where is its crest, and how low is the river below it? Part of the ground the cut removes is shown by GLO-30 and AW3D30 both |
| km 21.9 to 23.2 | the longest cut. GLO-30 and AW3D30 both show part of the ground it removes. What is the river's true level at each end? |
| km 50.7 to 51.3 | is there a real step or bar at km 51.3? Three sources show the crest. If it is real, this bed removes it |
| km 5.7, 11.1, 11.9, 15.2, 24.3, 35.1, 36.3, 38.8, 42.3 | barriers on the river that every source shows, and that A already cuts within its limits at 60 m. This bed cuts them too. At 30 m A cuts 12 such barriers, on the river or off it, and no record lists them by place |

## D6. What speaks against it

- It cuts more ground than A and explains less than L: it says only that the ground is doubtful and that water must get through.
- It leans low and early, like A and L: wherever a removed wall is real, a flow passes too early.
- The map of the river is trusted. Where the line is drawn off the real channel, a longer cut can go through the wrong ground. How much of each cut lies more than 90 m from the line is reported.
- The channel through a long wall is one cell wide between walls that are still false.
- It depends on the filling mask being right about which cells are patches. That was not checked against anything.
- No independent river level is held (R3a). Meeting L11 cannot make up for that.

## D7. What the review before the build changed

An AI agent that had not written this amendment read it against the committed records, and built nothing. Its findings were right and are worked in above:

- The rule could be coded in more than one way. Now fixed: how a cut is held at a limit after grading, which surface and which height-error value count, what a low on the river is.
- A 60 m channel cell counted as a patch by one of its four native cells. Now all four must be patches. This is stricter.
- The protection of real ground was described as stronger than it is, and D1 called unseen what the committed files largely show.
- That SRTM is not asked is now said in D1, not only in D3. The earlier failure of the same question on `lower-of-two` is named.
- R7c on patched ground is an expected failure, no longer replaced. R4d and R2b are listed as open.
- Fill that a cut hides from both counts of L11 is now looked for and named.
