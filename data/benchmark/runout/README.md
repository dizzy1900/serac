# Event packs for the runout benchmark

One folder per event of the pre-registered hindcast
(`reports/runout_benchmark/PREREGISTRATION.md`). They are read by `serac.benchmark`.

| File | What it holds | Who may read it |
|---|---|---|
| `inputs.json` | Pre-event terrain, release, path, the places scored | the forecast runner |
| `observations.json` | What happened, with the words and the hash each figure rests on | only the scoring step |
| `path.csv` | Steepest-descent path from the top of the release, on pre-event terrain | both |
| `terrain*.tif` | The terrain window, where its licence allows it to be here | both |
| `release.tif` | Released thickness, measured upright, on the same grid | the forecast runner |
| `failure_surface.tif`, `release_normal.tif` | Blatten only: the published grids `release.tif` was made from. The failure surface is from after the collapse and is never run on | `scripts/build_benchmark_terrain.py` |

Every number is marked `published`, `measured` (by this project, from a downloaded open file) or
`design` (a choice of the protocol, evidence of nothing). An unknown is `null`.

## What is missing, and why

| Event | Missing | Reason |
|---|---|---|
| `chamoli-2021` | Release grid, trimlines | The r.avaflow package states no licence. From Zenodo record 4751059, fetch the r.avaflow simulation package. Copy `ch_trimlines.*` from its `PostprocessData.zip` into `data/raw/runout_benchmark/chamoli-2021/`, unpack `chamoli.zip`, and run `scripts/build_benchmark_terrain.py chamoli chamoli/PERMANENT/fcell`. The ledger and `inputs.json` have the hashes. Its corridor terrain is no longer used (A11) |
| `kolka-karmadon-2002` | NASADEM terrain, and the path traced on it | NASA's terms could not be read (the page refused the request), so neither is committed. `serac benchmark fetch-terrain kolka-karmadon-2002` rebuilds both and checks their hashes |
| `piz-cengalo-bondo-2017`, `kolka-karmadon-2002`, `aru-co-2016-*`, `flat-creek-*` | Source outline | None is open as data. It has to be digitised by someone who has not seen model output: `docs/SOURCE_OUTLINES.md` |
| `flat-creek-2013` | The registered IFSAR terrain | Not fetched |
| `langtang-lhende-2026` | Source outline | As above. Rule R8 and the friction conditioned on Langtang are reported as "not evaluated" without it. Its arrivals come from `data/events/langtang-lhende-2026.json`, so it has no `observations.json` |

An event with a blocker is refused by the runner and counts as a miss. `serac benchmark status`
lists them.

## Conventions

- Chainage is horizontal distance along `path.csv`, averaged over 200 m. It is shorter than the
  chainage quoted in the protocol for Chamoli, which came from a staircase line
  (`reports/runout_benchmark/AMENDMENTS.md`, C2).
- An observation with `readings` is contested: its sources disagree and nothing at hand settles it.
  `low` and `high` span all readings, and the rules are checked under each one (A2).
- The outlines of Aru-1, Flat Creek and Kolka come from `data/benchmark/observations/outlines/`. Two AI
  agents traced them separately, not human analysts, and no person has checked them. `traced_ground`
  gives the ground they covered: footprints, and Aru's area on land, are scored only there (A26). The
  source outlines are still missing.
- A `caveat` is printed beside the score it belongs to.
- Terrain windows are on a UTM or national grid, north up, rounded to 1/16 m (1/64 m at Blatten).
- A window is never cut to the path the event took, and where reach is scored it follows the path to
  at least twice the observed reach (A10, A11).
- `aru-co-2016-09` is the shakedown event. It has no observations file, because it is never scored.

## Attribution

Copernicus GLO-30: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights
reserved. Blatten grids and outline: Kang et al. 2026, Zenodo 21511788, CC-BY-4.0, regridded. The
2024 surface in that record is swissALTI3D, source: Federal Office of Topography swisstopo; below
7 km `blatten-2025/terrain.tif` is Copernicus GLO-30.
The four places at Langtang: © OpenStreetMap contributors, ODbL 1.0.
Flat Creek: ArcticDEM strips, Polar Geospatial Center, CC-BY-4.0, averaged to 20 m.
