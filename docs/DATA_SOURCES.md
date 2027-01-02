# Data sources

One section per source serac reads, plus the ledger sources serac writes itself. Facts
here come from the founding brief, from the recon of 2026-09-03, or from the fetches of
2026-09-03/04 that the provenance ledger records. Anything not verified is written as "to be
recorded at fetch time". Licence text is copied into `data/manifest.jsonl` (`licence`,
`licence_source_url`) by the adapter at the moment bytes are retrieved; this document does not
restate licences it could not verify.

**This document is checked, not trusted.** `tests/unit/test_data_sources_doc.py` reads
`data/manifest.jsonl` and the tree and fails if a `source` or an `adapter` that has written a
ledger row has no section here, if a host serac fetched bytes from is not named, if an adapter
module under `adapters/eo`, `adapters/seismic` or `adapters/hydro` is undocumented, if a
repository path cited here does not exist, if something already in the tree is still tagged as
future work, or if a sentence claims the environment lacks a package that imports. Every module
and fixture named below exists in the tree today.

Cross-cutting gaps (repeated in `RELEASE_STATUS.md`):

- No calibrated pre-Langtang NISAR series exists (constraints below).
- The USGS ComCat `eventtype=landslide` set is sparse and does not contain Chamoli 2021.
- No open broadband seismic station lies within 300 km of Chamoli.
- No Nepal DHM API exists for the Nepal/China corridor; GEOGLOWS ECMWF streamflow is the
  open modelled global substitute, not a gauge.

## Sentinel-1 SLC/GRD via ASF (search) and Earthdata (download)

| | |
|---|---|
| URL | ASF search via `asf_search` against `api.daac.asf.alaska.edu` (public); downloads via Earthdata-authenticated ASF endpoints |
| Licence | to be recorded at fetch time |
| Cadence | 6–12 d (brief) |
| Latency | to be recorded at fetch time |
| Credentials | search: none; download: `EARTHDATA_USERNAME`/`EARTHDATA_PASSWORD` **or** `EARTHDATA_TOKEN` |
| Adapter | `src/serac/adapters/eo/asf_sentinel1.py` (`Sentinel1AsfAdapter`; `serac ingest s1`) |
| Ledger source | `sentinel1_asf` |
| Fixture | `data/fixtures/asf/chamoli_s1_2021-01-01_2021-02-28.geojson` (real ASF listing, 53 IW granules: 29 SLC / 24 GRD_HD on paths 56, 63, 129, 165) |
| Ledger state | 1 row, `status: listed`. No SLC or GRD bytes have ever been downloaded through this adapter |
| Known gaps | the SLC/GRD download path has never run against live Earthdata: this session did not fetch granules (the 5 GB confirmation gate still applies). The adapter now accepts a bearer `EARTHDATA_TOKEN` as well as username/password. The Sentinel-1 signal serac actually holds is HyP3 burst InSAR (below), not SLC or GRD scenes |

## Sentinel-1 `SLC-BURST` listings via ASF

| | |
|---|---|
| URL | `asf_search.geo_search(dataset="SLC-BURST")` against `api.daac.asf.alaska.edu`; documented at `https://docs.asf.alaska.edu/asf_search/basics/` |
| Licence | Copernicus Sentinel data, free and open under the Sentinel Data Legal Notice; burst extraction and hosting by ASF DAAC |
| Cadence | as Sentinel-1 |
| Latency | search only; no bytes beyond the listing |
| Credentials | none (search is public; only processing needs a credential) |
| Adapter | `src/serac/adapters/eo/asf_bursts.py` (`AsfBurstSearchClient`, `search_in_chunks`, `fetch_listing`); the burst vocabulary the M3 track-selection rule and the HyP3 pair planner both read |
| Ledger source | `sentinel1_asf`, for listings written since 2026-12-31 (their product level is burst-listing); none yet |
| Fixture | none committed; listings are cached under `data/interim/watch/bursts/` (not in git, and nothing else holds them: gap 10) |
| Known gaps | the listings of 2026-09-03 carry **no ledger row**. `serac watch select-track --online` writes one with every new listing (`RELEASE_STATUS.md` known gap 71). No row was written afterwards for the old ones, because it would carry a retrieval time and a checksum for bytes that nobody holds. They are the input to the frozen M3 track-selection rule |

## HyP3 InSAR — full-frame `INSAR_GAMMA`

| | |
|---|---|
| URL | ASF HyP3 via `hyp3-sdk` 7.7 |
| Licence | HyP3 products are derived from Copernicus Sentinel data (Sentinel Data Legal Notice) and distributed by ASF free of charge; attribution "ASF DAAC HyP3 [year]; contains modified Copernicus Sentinel data [year], processed by ESA" |
| Cadence | derived from Sentinel-1 pairs; the pair planner uses 12-day same-orbit pairs |
| Latency | asynchronous job; `status: requested` in the ledger until downloaded |
| Credentials | `EARTHDATA_USERNAME/PASSWORD` |
| Adapter | `src/serac/adapters/eo/hyp3_insar.py` (`Hyp3InsarAdapter`, `InSARPairPlanner`; `serac ingest hyp3 [--poll|--wait]`; jobs ledger `data/raw/hyp3_insar/<aoi>/jobs.jsonl`) |
| Ledger source | `hyp3_insar` |
| Sharing | the burst adapter below writes the same `Ledger source`; the ledger's adapter field separates them |
| Fixture | synthetic 32×32 px (80 m, EPSG:32644) coherence/LOS pair `tests/fixtures/synthetic/hyp3/chamoli-rishiganga/S1_063_20210130_20210211/` (`provenance: synthetic`, adapter `synthetic-fixture`; the pair name is a real ASF-listed pair, the pixels are not observations) |
| Ledger state | 2 rows, both the synthetic fixture pair (`product_level: INSAR_GAMMA`) |
| Known gaps | no full-frame GAMMA product was ever ordered: at 10 credits and 300 MB–1 GB per pair it does not fit the disk or credit budget of this machine, and burst InSAR replaced it (see below) |

## HyP3 burst InSAR — `INSAR_ISCE_MULTI_BURST`

| | |
|---|---|
| URL | HyP3 REST API `https://hyp3-api.asf.alaska.edu`; delivered products are served from the ASF CloudFront distribution `d3gm2hf49xd6jj.cloudfront.net` |
| Licence | HyP3 products are derived from Copernicus Sentinel data (Sentinel Data Legal Notice) and distributed by ASF free of charge; attribution "ASF DAAC HyP3 [year]; contains modified Copernicus Sentinel data [year], processed by ESA" |
| Cadence | one interferogram per Sentinel-1 burst pair; the M3 network is laid out by the frozen track-selection rule |
| Latency | asynchronous job, hours; `status: requested` until the zip is delivered |
| Credentials | `EARTHDATA_TOKEN` (a bearer token, not a username/password — this adapter talks to the HyP3 REST API directly for that reason) |
| Adapter | `src/serac/adapters/eo/hyp3_burst.py` (adapter name `hyp3_burst_insar`; `serac watch submit-insar` / `serac watch poll-insar`), planner `src/serac/models/watch/insar_jobs.py` |
| Ledger source | `hyp3_insar` |
| Fixture | none synthetic of its own; the offline tests drive the adapter with fakes and use the crops under `data/raw/hyp3_burst_insar/` when present |
| Ledger state | 4,136 rows on 2026-09-03: 517 `requested` (260 chamoli-rishiganga, 257 lhende-khola-trishuli), 517 `fetched` product zips with `retention: transient`, and 3,102 `fetched` AOI crops with `retention: retained` under `data/raw/hyp3_burst_insar/<aoi>/<pair>/` (1,560 chamoli-rishiganga, 1,542 lhende-khola-trishuli). **The crops are lost** (no backup, confirmed 2026-12-26); the rows still say what was fetched |
| Known gaps | **the 517 delivered zips were hashed on arrival, cropped to the AOI and deleted** (20.05 GB); those rows carry `retention: transient` and `validate-ingest` reports them as a named warning because they can never be re-hashed. `data/raw/` is not in git and no DVC remote holds it (gap 10), so it is absent from a fresh clone. This session did not re-fetch those interferograms. The cube prefers real burst crops under the cube's `raw_root` when those files are on disk; on a fresh clone the committed synthetic pair still fills `s1_coherence_t` / `s1_los_velocity_t` and stays `status: synthetic` |

## Sentinel-2 L2A via CDSE (production path)

| | |
|---|---|
| URL | Copernicus Data Space Ecosystem STAC (`stac.dataspace.copernicus.eu`) / OData; OAuth at `identity.dataspace.copernicus.eu` |
| Licence | to be recorded at fetch time |
| Cadence | 2–5 d, cloud-permitting (brief) |
| Latency | to be recorded at fetch time |
| Credentials | search: none; download: `CDSE_CLIENT_ID/SECRET` (OAuth client credentials) |
| Adapter | `src/serac/adapters/eo/cdse_sentinel2.py` (`CdseSentinel2Adapter`; `serac ingest s2-cdse`); shares `src/serac/adapters/eo/s2_cloud.py` with the Earth Search adapter |
| Ledger source | `sentinel2_cdse` |
| Fixture | `data/fixtures/cdse/chamoli_s2_search_2021-02.json` (real CDSE STAC search page, 5 items) |
| Ledger state | 1 row, `status: listed` |
| Known gaps | the download path is exercised only with fakes; no CDSE bytes have been fetched. CDSE files keep the -0.1 reflectance offset of processing baseline 04.00+, Earth Search removes it; both adapters record the state per band |

## Sentinel-2 L2A via Earth Search (secondary source, real crops)

| | |
|---|---|
| URL | `https://earth-search.aws.element84.com/v1` (STAC); public COGs from `sentinel-cogs.s3.us-west-2.amazonaws.com` |
| Licence | to be recorded at fetch time |
| Cadence | as Sentinel-2 |
| Latency | to be recorded at fetch time |
| Credentials | none |
| Adapter | `src/serac/adapters/eo/earthsearch_sentinel2.py` (`EarthSearchSentinel2Adapter`, adapter name `sentinel2_earthsearch`; `serac ingest s2-earthsearch`) |
| Ledger source | `sentinel2_earthsearch` |
| Fixture | 3 real Chamoli scene crops of B03/B11/SCL (256×256 px at 10 m / 128×128 px at 20 m) under `data/fixtures/sentinel2/chamoli-rishiganga/` |
| Ledger state | 73 rows: 1 `listed` search page and 72 `fetched` band crops (`data/raw/sentinel2_earthsearch/`, `data/fixtures/sentinel2/`) |
| Known gaps | documented as secondary; CDSE remains the production adapter (ADR-0006) |

## NISAR L-band via asf_search

| | |
|---|---|
| URL | `asf_search`, platform NISAR, against `api.daac.asf.alaska.edu`; downloads via Earthdata |
| Licence | to be recorded at fetch time |
| Cadence | 12 d (brief) |
| Latency | to be recorded at fetch time |
| Credentials | search: none; download: `EARTHDATA_USERNAME/PASSWORD` |
| Adapter | `src/serac/adapters/eo/nisar.py` + `src/serac/adapters/eo/nisar_constraints.py` (`NisarAdapter`, `classify_collection`, `MixedProductLevelError`; `serac ingest nisar [--level beta|provisional]`) |
| Ledger source | `nisar_asf` |
| Fixture | `data/fixtures/asf/nisar_probe_2026-09-03.json` (real `asf_search` probe over Lhende: 159 science granules; per-file URL/size lists stripped) |
| Ledger state | 1 row, `status: listed` |
| Known gaps | calibrated PROVISIONAL products exist only for acquisitions from 17 Jun 2026 (released 20 Jul 2026); BETA products Oct 2025–Jan 2026 are not inter-comparable; permanent instrument gap 27 Jul–10 Aug 2026; the adapter refuses to mix BETA and PROVISIONAL silently. Nothing has been downloaded (no Earthdata Login username/password), so NISAR is `listed` only and **no calibrated pre-Langtang series exists**. The GCOV HDF5 reader has `h5py` 3.16.0 available but has never parsed a real product (`RELEASE_STATUS.md` known gap 13) |

### Product-level rule (verified on the probe, 2026-09-03)

The level discriminator is the CMR **`collectionName`**: `NISAR_L<n>_<LEVEL>_BETA_V1` versus
`NISAR_L<n>_<LEVEL>_PROVISIONAL_V1`. `productionConfiguration` is `"PR"` on all 159 science
granules of the probe and is **not** a discriminator; the probe's own
`serac_probe.by_level_and_production_configuration` bucket (`GCOV/PR: 21`, ...) therefore says
nothing about maturity and must not be read as such (the fixture was not re-fetched to remove
it). `crid` is a consistency check only: `X05009`/`X05010` on BETA, `P05023` on PROVISIONAL.

Probe facts encoded as tests (`tests/unit/adapters/eo/test_nisar.py`): 72 BETA granules,
acquisitions 2025-11-25 .. 2026-01-15; 87 PROVISIONAL granules, acquisitions 2026-06-20 ..
2026-08-31 (consistent with "from 17 Jun 2026"); no acquisition 2026-07-27 .. 2026-08-10
(the instrument gap); science levels present: RSLC, GSLC, GCOV, RIFG, RUNW, GUNW, ROFF, GOFF,
SME2. Raw listings are dominated by ancillary products (`ECMWF_SMST`, `RRSD`, SCLKSCET, orbit
files); `NisarAdapter.search` keeps only `SCIENCE_LEVELS`. A request that matches both BETA
and PROVISIONAL is refused with `MixedProductLevelError` unless `--level` is explicit; a
granule whose level cannot be established (`NisarLevel.unknown`) is always refused.

## Copernicus GLO-30 DEM

| | |
|---|---|
| URL | public COGs on `copernicus-dem-30m.s3.amazonaws.com` |
| Licence | to be recorded at fetch time |
| Cadence | static |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/adapters/eo/dem_glo30.py` (`Glo30DemAdapter`, adapter name `dem_glo30`; windowed reads; `src/serac/ports/dem.py` hook for licensed DEMs; `serac ingest dem`) |
| Ledger source | `dem_glo30` |
| Fixture | real DEM crops for all three AOIs under `data/fixtures/dem_glo30/` |
| Ledger state | 26 rows, all `fetched`: 3 crops under `data/fixtures/dem_glo30/`, 3 under `data/raw/dem_glo30/`, 4 windows under `data/benchmark/runout/` read by `serac.adapters.eo.cog_window`, and 16 whole-tile auxiliary masks (EDM, FLM, WBM, HEM for the four Langtang tiles) under `data/raw/dem_glo30_aux/`, fetched by hand on 2026-12-24 for `reports/runout_bed/DESIGN.md` with adapter name `dem_glo30_aux_manual` (no adapter code yet). The masks are not elevation, and no DEM lookup offers them |
| Known gaps | 30 m only; higher-resolution DEMs need a licence and go through the `DemProvider` hook. The committed Chamoli crop covers the source zone, not the whole corridor AOI, so the cube's terrain layers are `status: partial` there (`RELEASE_STATUS.md` known gap 12). A crop's path names its buffer and the pixels it covers; those fetched before 2026-12-24 name neither (known gap 75) |

## Terrain and release grids for the runout benchmark

| | |
|---|---|
| URL | GLO-30 on `copernicus-dem-30m.s3.amazonaws.com`; ArcticDEM 2 m strips on `pgc-opendata-dems.s3.us-west-2.amazonaws.com`; NASADEM on `nasademeuwest.blob.core.windows.net`; the Blatten and Chamoli model packages on `zenodo.org` (records 21511788 and 4751059) |
| Licence | GLO-30: Copernicus licence with attribution. ArcticDEM and the Blatten package: CC-BY-4.0. **NASADEM: terms not read**, because the policy page refused the request. **Chamoli package: none stated.** The last two are kept out of git |
| Cadence | static |
| Latency | n/a |
| Credentials | none. NASADEM needs an anonymous read token, which `serac.adapters.eo.cog_window` requests |
| Adapter | `src/serac/adapters/eo/cog_window.py` (adapter name `serac.adapters.eo.cog_window`) reads one window of a remote file; `serac benchmark fetch-terrain <event>` repeats a read and compares it with the pack. `scripts/build_benchmark_terrain.py` (adapter name the same) builds the Blatten surface and release and the Chamoli release at 30 m, which are made from archives |
| Ledger source | `dem_glo30`, `source_document` |
| Fixture | made-up rasters written by `tests/unit/benchmark/test_terrain.py` |
| Ledger state | one row for each grid in `data/benchmark/runout/`, and one for each file kept locally under `data/raw/runout_benchmark/` |
| Known gaps | no surface acquired after an event may be used, and `serac.benchmark.packs` refuses one. The Blatten grids and the Chamoli release come from archives and cannot be repeated by `fetch-terrain`. Blatten's `failure_surface.tif` is from after the collapse; it only turns the published thickness upright and no run reads it. The registered IFSAR terrain for Flat Creek 2013 was not fetched |

## SRTM GL1 v3 (OpenTopography mirror) — comparison only

| | |
|---|---|
| URL | `https://opentopography.s3.sdsc.edu/raster/SRTM_GL1/SRTM_GL1_srtm/` (1x1 degree GeoTIFF tiles) |
| Licence | **not verified at source.** Understood to be open NASA data; the NASA Earthdata policy page returned HTTP 403 on 2026-12-24 and the OpenTopography catalogue page lists "Use License: Not Provided". The ledger rows say so |
| Cadence | static (C-band radar, surveyed 2000-02-11 to 2000-02-22 per the OpenTopography catalogue page) |
| Latency | n/a |
| Credentials | none |
| Adapter | none. `scripts/fetch_ledgered.py` fetches the ledgered tiles again. First fetched by hand on 2026-12-24 (adapter name `dem_srtm_gl1_manual`) as a second elevation source for the river-bed diagnosis in `reports/runout_bed/DESIGN.md` |
| Ledger source | `dem_srtm_gl1` |
| Fixture | none |
| Ledger state | 4 rows, all `fetched`, whole tiles N27-28 E084-085 under the gitignored `data/raw/dem_srtm_gl1/` |
| Known gaps | Not independent of GLO-30 where GLO-30 was itself infilled from SRTM (Copernicus FLM classes 4 and 5). Probably not where it was infilled from ASTER either: gaps in SRTM version 3 were filled with ASTER GDEM2, GMTED2010 and NED ([Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003), read 2026-12-26), and between km 4 and 20 of the corridor the ASTER patches follow SRTM as closely as the SRTM patches do (`reports/runout_bed/l11.json`). The layer that says which cells were filled is not held. Heights are EGM96, GLO-30 is EGM2008; no datum conversion is applied, only a median offset is reported. No model output uses this source |

## AW3D30 v3.2 (OpenTopography mirror) — comparison only

| | |
|---|---|
| URL | `https://opentopography.s3.sdsc.edu/raster/AW3D30/AW3D30_global/` (1x1 degree GeoTIFF tiles) |
| Licence | **Used under JAXA's general terms. The project's owner accepted this on 2026-12-27.** Credit JAXA wherever anything made from it is shown, and **tell JAXA before any commercial use**. JAXA's own page for this dataset was never read, because it was offline. What the decision rests on: JAXA's [Terms of Use of Research Data](https://earth.jaxa.jp/en/data/policy/), read on 2026-12-24, allow use, change and distribution, derivatives included, with a credit to JAXA and the dataset name. Commercial use needs notice to JAXA beforehand. They give AW3D as an example. AW3D30's own pages redirected to a service-status page on 2026-12-24 and again on 2026-12-27, and OpenTopography lists "Use License: Not Provided". The Earth Engine catalogue page of this version, read on 2026-12-27, says it is free to use under the terms of the ALOS Global Digital Surface Model and links those same general terms for them. That is a second party's link, not JAXA's own word. That page also says 3.2 is superseded by 4.1. The ledger rows were written before those terms were read |
| Credit | Elevation data: ALOS World 3D-30m (AW3D30) v3.2, original data provided by JAXA |
| Cadence | static (optical stereo, acquired 2006-2011 per the OpenTopography catalogue page) |
| Latency | n/a |
| Credentials | none |
| Adapter | none. `scripts/fetch_ledgered.py` fetches the ledgered tiles again. First fetched by hand on 2026-12-24 (adapter name `dem_aw3d30_manual`) as an elevation source independent of radar for the river-bed diagnosis in `reports/runout_bed/DESIGN.md` |
| Ledger source | `dem_aw3d30` |
| Fixture | none |
| Ledger state | 4 rows, all `fetched`, whole tiles N027-028 E084-085 under the gitignored `data/raw/dem_aw3d30/` |
| Known gaps | Not independent of GLO-30 where GLO-30 was itself infilled from AW3D30 (Copernicus FLM class 9). Its own gaps were filled from SRTM and ASTER among others ([Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/JAXA_ALOS_AW3D30_V3_2), read 2026-12-26); its mask, which says where, is not held. A surface model, like GLO-30: canopy and structures are included. Heights are EGM96. Two optional river beds use its heights (`multi-source` and `lower-of-two`, off by default) and one uses it to decide which basins stay. No model output does. The owner's acceptance covers these beds, the pond depths in `reports/runout_bed/DESIGN.md` section 2.3 and the comparisons in its Amendment 2 |

## ERA5 via cdsapi

| | |
|---|---|
| URL | `https://cds.climate.copernicus.eu/api` (`CDSAPI_URL`) |
| Licence | to be recorded at fetch time (dataset licence accepted on the CDS site) |
| Cadence | reanalysis; product cadence to be recorded at fetch time |
| Latency | to be recorded at fetch time |
| Credentials | `CDSAPI_KEY` |
| Adapter | `src/serac/adapters/eo/era5_cds.py` (`Era5Adapter`; `serac ingest era5`) |
| Ledger source | `era5_cds` |
| Fixture | synthetic regridding sample `tests/fixtures/synthetic/era5/regrid_sample.nc` (NetCDF-3, fictional AOI id `synthetic-regrid-sample`) |
| Ledger state | 1 row, `status: synthetic` — the regridding sample |
| Known gaps | no CDS key; `era5_t2m_t` is `not_fetched` in fixture cubes. CDS delivers NetCDF-4, which needs `h5py`; `h5py` 3.16.0 is in the locked environment (pulled in by `mintpy` and `neuraloperator`), so the reader can run, but it has never been given a real ERA5 file (`RELEASE_STATUS.md` known gap 13) |

## GACOS tropospheric corrections

| | |
|---|---|
| URL | GACOS web form; results delivered by email |
| Licence | to be recorded at fetch time |
| Cadence | on request |
| Latency | request/poll; human-in-the-loop |
| Credentials | `GACOS_EMAIL` |
| Adapter | `src/serac/adapters/eo/gacos.py` (`GacosAdapter.request()` records `status: requested` with the form values and a `request_id`; `serac ingest gacos --poll --request-id ID`; `serac ingest gacos --receive URL --request-id ID` downloads the e-mailed archive and records `fetched`). The GACOS form endpoint is not verified: by default the operator submits the printed form values on the site by hand and the ledger row is the receipt |
| Ledger source | `gacos` |
| Fixture | none real; absent without a request |
| Ledger state | no rows |
| Known gaps | nothing requested and nothing fetched; the request/poll/receive pattern is tested with fakes only |

## FDSN waveforms (EarthScope, GEOFON, RESIF, ORFEUS, INGV)

| | |
|---|---|
| URL | EarthScope `https://service.earthscope.org` (ObsPy 1.5.1 maps the `IRIS` alias here; IRIS DMC services migrated); GEOFON `https://geofon.gfz.de`; RESIF `https://ws.resif.fr`; ORFEUS `https://www.orfeus-eu.org`; INGV `https://webservices.ingv.it` |
| Licence | `null: see licence_source_url`, per data centre — the centres consulted publish terms of service rather than a licence. EarthScope's terms require acknowledging EarthScope Consortium (NSF award 2435260) and citing network DOIs; GEOFON data are served under the GEOFON data policy. Attribution requirements go in the ledger `notes` |
| Cadence | continuous archive |
| Latency | archive; not real-time |
| Credentials | none for open networks |
| Adapter | `src/serac/adapters/seismic/fdsn.py` (`FdsnWaveformArchive`; records the resolved base URL, never the alias — ADR-0015). Bulk fetchers: `scripts/fetch_seismic_fixtures.py` (adapter name `fixture-fetch`), `scripts/fetch_lfh_fixtures.py` (adapter name `fetch_lfh_fixtures`, data centres `EARTHSCOPE, GEOFON, ORFEUS, RESIF, INGV`), `scripts/fetch_lfh_records.py` (adapter name `fetch_lfh_records`: the two-hour records and noise and earthquake windows of LFH config 0.3.0, plus one ComCat row for the earthquake list), `src/serac/pipelines/discriminator_build.py` (`DiscriminatorSetBuilder`), `src/serac/pipelines/m1v2_fetch.py` (`M1v2Fetcher`, continuous LHZ and BHZ/HHZ verticals, which also asks ETH), and `scripts/fetch_lfh_path_data.py` (adapter name `fetch_lfh_path_data`) for the earthquake records of the M2 path calibration, one of which `scripts/record_lfh_path_fixture.py` (adapter name `record_lfh_path_fixture`) copies into `data/fixtures/lfh_paths/record/` |
| Ledger source | `fdsn_waveforms` |
| Fixture | real MiniSEED + StationXML slices under `data/fixtures/seismic/` — `chamoli-2021` (NK.KKN, IC.LSA) and `langtang-2026` (NK.KKN, IO.EVN) — and the M2 LH? sets under `data/fixtures/lfh/` for `bingham-canyon-2013-1`, `taan-fiord-2015`, `lamplugh-glacier-2016`, `chamoli-2021`, `blatten-2025`, `langtang-lhende-2026`. Since 2026-12-24 M2 reads `data/fixtures/lfh/multiband/<target>/` instead: LH? where archived, otherwise BH?/HH? decimated to 1 sps (ADR-0018). `data/fixtures/lfh/band_equivalence/` (adapter name `band_equivalence_fixture`) holds raw BH? beside LH? from the same sensors. Per-file URLs, checksums and sizes are in `data/fixtures/FIXTURES.md` |
| Ledger state | 2,276 rows: 1,710 `fetched` (679 by `fetch_lfh_records`, of which 216 are committed fixtures and the rest sit under `data/interim/lfh_nulls/`, 6 phase-1 fixture files by `fixture-fetch`, 358 M2 LH? and 192 multiband files by `fetch_lfh_fixtures`, 13 by `band_equivalence_fixture`, 28 by `DiscriminatorSetBuilder` — 2 index files and 26 files of 2022 background for v0's false-alarm rate — and 131 M1 v2 development files by `M1v2Fetcher`; for the M2 path calibration, 278 files under `data/raw/lfh_paths/`, their 2 committed copies and 23 fdsnws-station text responses under `data/fixtures/lfh_paths/stations/`, which hold channel epochs and **no waveform**) and 566 `not_fetched`. 300 of those are path-calibration requests for which the data centre had nothing. 265 are M1 windows dataselect returned no data for — **not** substituted, backfilled or replaced by another event; the last records that one M2 StationXML file was superseded by its gzip and is no longer on disk (the ledger is append-only, so its original `fetched` row still stands) |
| Known gaps | open broadband stations verified with data: `NK.KKN` (Kakani, Nepal, 27.8N 85.279E, ~55 km from the Lhende source zone), `IO.EVN` (Everest Pyramid), `IC.LSA` (Lhasa). **No open broadband station lies within 300 km of Chamoli.** The fixture rows of Langtang name the event by another id, which `serac events report` knows (`RELEASE_STATUS.md` known gap 8) |

## SeedLink (real-time waveforms)

| | |
|---|---|
| URL | `SERAC_SEEDLINK_SERVER`, default `geofon.gfz.de:18000,rtserve.earthscope.org:18000`, tried in this order |
| Licence | as FDSN, per network |
| Cadence | real-time records |
| Latency | measured for four hours on 2026-12-31: `docs/LIVE_RECEPTION.md` |
| Credentials | none |
| Adapter | `src/serac/adapters/seismic/seedlink.py`, `src/serac/streaming/seedlink_ingestor.py` |
| Ledger source | `seedlink` |
| Fixture | none (replay uses FDSN fixtures) |
| Ledger state | no rows |
| Known gaps | run once for four hours, on 2026-12-31, keeping times only. The first default server stopped answering after 35 minutes (gaps 193 to 197); since then the feed can turn to a second (gaps 199 and 200 say what is left). The ingestor is tested with a fake client only |

## EarthScope Syngine Green's functions

| | |
|---|---|
| URL | `https://service.iris.edu/irisws/syngine/1/query` |
| Licence | `null: see licence_source_url` → `https://ds.iris.edu/ds/products/syngine/`. Cite Krischer et al. (2017) and the Syngine data product DOI when reusing |
| Cadence | on demand (synthesis, not an archive) |
| Latency | seconds to minutes per request |
| Credentials | none |
| Adapter | `src/serac/adapters/seismic/syngine.py` (`SyngineGreensLibrary` behind the `GreensLibrary` port) for unit forces; `src/serac/adapters/seismic/syngine_tensor.py` (`SyngineTensorLibrary`) for moment-tensor sources, used only by the M2 path calibration; plus `serac lfh fixtures` for the committed convention probes |
| Ledger source | `iris_syngine` |
| Fixture | `data/fixtures/greens/lfh/prem_a_20s/` (the committed, byte-stable library M2 inverts against) and `data/fixtures/greens/convention/` (`az90_probe.npz`, `rotation.npz`, `symmetry.npz` — the per-azimuth probes that pin the force convention in `tests/unit/adapters/test_greens_convention.py` — and `tensor_couples.npz`, which pins the moment-tensor convention against force couples in `tests/unit/adapters/test_syngine_tensor.py`) |
| Ledger state | 1,078 rows, all `fetched`: 917 under `data/interim/greens/` (PREM, and ak135f for the synthetics of LFH config 0.3.0), 137 moment-tensor sets for the path calibration under `data/interim/greens_tensor/` (118 `prem_a_20s`, 18 `ak135f_5s`, 1 `prem_a_5s`) and 24 committed fixtures, 2 of them under `data/fixtures/lfh_paths/record/` |
| Provenance | **`derived`, never `synthetic`** (ADR-0016). Green's functions are physics evaluated from a published 1-D Earth model (PREM, `prem_a_20s`) by AxiSEM/Instaseis — modelled, reproducible from stated inputs, and not a fabricated stand-in. Every row carries `params.modelled = true` |
| Known gaps | the M2 cold-latency figure depends on this third-party service being reachable (`RELEASE_STATUS.md` known gap 29); Green's functions are never published on the bus |

## ESEC — Exotic Seismic Events Catalog (IRIS/EarthScope SPUD)

| | |
|---|---|
| URL | `https://ds.iris.edu/spudservice/esec` — the endpoint content-negotiates, and only `Accept: application/xml` yields the real document (with no `Accept` header it returns the XML HTML-escaped inside a `<pre>` block) |
| Licence | public domain (US federally funded data product); acknowledge EarthScope. `https://ds.iris.edu/ds/products/esec/` |
| Cadence | a published catalogue, revised occasionally; 319 events, 1977–2024 |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/adapters/seismic/esec.py` (`EsecSpudCatalog`), and `scripts/build_lfh_references.py` (adapter name `build_lfh_references`) for the M2 reference set |
| Ledger source | `esec_spud` |
| Fixture | `data/fixtures/esec/esec_events_2026-09-03.xml` (the real document, byte-for-byte) and `data/fixtures/esec/esec_catalogue.xml.gz` |
| Ledger state | 6 rows, all `fetched` |
| Known gaps | ESEC states a unit only in a handful of tag names (`MaxdisthfKm`, `LocuncertKm`); `H`, `L`, `Volume`, `AreaTotal`, `Mass` and `PeakDischarge` carry **no unit** and the service publishes no schema, so those fields are parsed as bare floats with `*_unit: None` rather than a guessed metre or cubic metre. ESEC publishes no magnitude, so the M1 negative set is **not magnitude-matched** (`RELEASE_STATUS.md` known gap 22). 161 of 319 events have a crown location; the rest fall back to the nominal epicentre, recorded in `location_basis` |

## USGS ComCat

| | |
|---|---|
| URL | USGS earthquake catalogue (ComCat) FDSN event service at `earthquake.usgs.gov`, geojson |
| Licence | US-PD |
| Cadence | continuous; events revised over time |
| Latency | minutes to days for revisions |
| Credentials | none |
| Adapter | `src/serac/adapters/seismic/usgs_comcat.py` (`ComCatCatalog`, `eventtype=landslide`). `scripts/fetch_lfh_records.py` (adapter name `fetch_lfh_records`) asks the same service for the earthquakes behind M2's null windows. The path-calibration pre-registration (`reports/lfh_paths/`, adapter name `lfh_paths_preregistration`) recorded three catalogue queries and 18 event details with their moment tensors under `data/fixtures/lfh_paths/catalogue/`; `src/serac/models/lfh/paths/protocol.py` reads them |
| Ledger source | `usgs_comcat` |
| Fixture | the real 57-event landslide response and the `us7000tbwb` / `us7000tc90` / `us20002926` geojson under `data/fixtures/usgs_comcat/`; the earthquake list is `data/references/lfh_null_windows.json` |
| Ledger state | 41 rows, all `fetched`: 4 landslide-catalogue pages, 1 earthquake list, 21 path-calibration files, and 15 M4+ and M5+ earthquake listings for 2021-2025 by `M1v2Fetcher` |
| Known gaps | `eventtype=landslide` returns only **57 events since 2000, mostly Alaska ml 1–2**; **Chamoli 2021 is absent**; the labelled set is small, and zero of those 57 events are in the built M1 store (`RELEASE_STATUS.md` known gap 6). Verified: `us7000tbwb` M5.2 `ms_vx`, type landslide, 2026-08-26T02:52:10Z, 28.271N 85.515E; `us7000tc90` M4.2 `ms_vx` landslide, 2026-08-26T06:00:35Z |

## RGI 7.0 glacier outlines (Bremen mirror)

| | |
|---|---|
| URL | `https://cluster.klima.uni-bremen.de/~fmaussion/misc/rgi7_data/rgi70_official/RGI2000-v7.0-G-global/` |
| Licence | CC-BY-4.0 (Randolph Glacier Inventory 7.0, RGI Consortium); `https://www.glims.org/rgi_user_guide/welcome.html` |
| Cadence | static (a versioned release: `RGI2000-v7.0-G`) |
| Latency | n/a |
| Credentials | none for the mirror |
| Adapter | `src/serac/models/watch/glaciers.py` (adapter name `rgi7_glaciers`); fills `SlopeUnit.glacier_cover`, which is a non-nullable bool |
| Ledger source | `rgi_glaciers` |
| Fixture | none committed; the regional archives go to `data/raw/rgi_glaciers/`, which is not in git (gap 10) |
| Ledger state | 11 rows, all `fetched`: the RGI 7.0 regional archives for regions 13 (Central Asia), 14 (South Asia West) and 15 (South Asia East), plus the per-AOI clipped GeoParquet under `data/interim/watch/` (`provenance: derived`) |
| Known gaps | **this is a mirror, not the NSIDC original.** The authoritative distribution is NSIDC `nsidc0770_rgi_v7`, whose HTTPS endpoint needs an interactive Earthdata OAuth redirect that a bearer token cannot satisfy (it answers 401 to `Authorization: Bearer`). The files fetched are the official RGI 7.0 regional archives re-hosted by the University of Bremen climate group, who produced RGI 7.0, from the `rgi70_official/` path — the released version, not one of the beta levels also on that server. If the outlines cannot be fetched, `GlacierOutlines.available` is False, the slope-unit parquet is written with `glacier_cover = null`, and **no `SlopeUnit` records are emitted**; the contract is not relaxed. Region 11 (Central Europe) is in the lookup table for Blatten but has not been fetched |

## Hydrometric (Nepal DHM not open; ICIMOD public reporting as fixture)

| | |
|---|---|
| URL | Nepal DHM gauges have no stable open API; ICIMOD public reporting (`www.icimod.org`) is used as a fixture source |
| Licence | all-rights-reserved; cited-only, per document |
| Cadence | n/a (reported values, not a feed) |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/ports/seismic.py` (`HydrometricSource`), `src/serac/adapters/hydro/icimod_fixture.py` (`IcimodReportedHydrometric`) |
| Ledger source | `hydrometric_icimod` |
| Fixture | `data/fixtures/hydro/icimod_trishuli_2026-08-26.json`: Galchhi (+9 m in 30 min) and Malekhu (+7 m) stage changes transcribed from the ICIMOD media advisory of 26 Aug 2026, each observation quoting its sentence; no clock time is stated in the source, so `time_utc` is null; the page is all-rights-reserved and cited only |
| Ledger state | 1 row, `fetched` |
| Known gaps | **no Nepal DHM API**; anything not in this fixture is `status: not_fetched` and raises `DatasetNotFetchedError`. GEOGLOWS (next section) is modelled discharge on TDX-Hydro reaches, not a DHM gauge record |

## GEOGLOWS ECMWF streamflow (open modelled hydrometric feed)

Nepal DHM gauges have no stable open API. GEOGLOWS v2 at `https://geoglows.ecmwf.int/api/` is
the honest global substitute: modelled daily discharge on TDX-Hydro reaches, free, no key.
Retrospective values are ERA5-driven simulations, not gauge observations. The adapter fetches
or fails; it never synthesises discharges.

| | |
|---|---|
| URL | `https://geoglows.ecmwf.int/api/v2/` (REST; host `geoglows.ecmwf.int`). Reach identification via `getriverid`; daily series via `retrospectivedaily/<river_id>?format=json` |
| Licence | CC-BY-4.0 as stated at `https://geoglows.ecmwf.int/license` (GEOGLOWS ECMWF Streamflow Service Data). Retrospective is ERA5-driven; ERA5 is a Copernicus C3S product under the Licence to Use Copernicus Products (`https://apps.ecmwf.int/datasets/licences/copernicus/`) |
| Cadence | retrospective daily (ERA5-driven); forecast endpoints exist on the same API and are not the committed fixture |
| Latency | public REST; the committed cut was retrieved 2026-09-13 |
| Credentials | none |
| Adapter | `src/serac/adapters/hydro/geoglows.py` (`GeoglowsHydrometric`, adapter `geoglows_ecmwf`) |
| Ledger source | `geoglows_ecmwf` |
| Fixture | `data/fixtures/hydro/geoglows/reach_441020026_retrospectivedaily.json`: truncated real retrospective daily JSON for TDX-Hydro reach `441020026` (Trishuli near Galchhi query point 27.81°N, 85.00°E), 2026-08-01 .. 2026-09-07 (38 days). `provenance.json` records the live URL, `retrieved_at`, sha256 and size of the **full** payload before cutting, and that the committed file is a cut |
| Ledger state | 2 rows, both `fetched` (the cut JSON and its provenance sidecar) |
| Known gaps | **modelled streamflow, not a DHM gauge**. A `not_fetched` fixture raises `DatasetNotFetchedError` on every call. No Nepal/China real-time gauge API is wired |

## OSM Overpass

| | |
|---|---|
| URL | Overpass API, `https://overpass-api.de/api/interpreter` (POST; the query is stored in the ledger `params`) |
| Licence | ODbL-1.0, © OpenStreetMap contributors (attribution required) |
| Cadence | n/a |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/pipelines/aoi_build.py` (adapter name `aoi-build`; `serac aoi build`) |
| Ledger source | `osm_overpass` |
| Fixture | the raw Overpass responses for all three AOI bboxes under `data/fixtures/osm/`; and `lhende-khola-trishuli_works_as_of_2026-08-25.json`: bridges, weirs and dams within 600 m of the river as the map stood on 25 August 2026, without mappers' names (`scripts/bed_evidence_works.py`) |
| Ledger state | 4 rows, all `fetched` |
| Known gaps | verified 2026-09-03: `waterway=river` ways exist for Lhende Khola / Bhote Koshi / Trishuli; if Overpass is unavailable the fallback is a hand-digitised line flagged `hand_digitised_approximate`. `aoi-build` also writes `source_document` rows for the agency and gazetteer pages it reads (below) |

## GDM52 surface-wave phase-velocity maps (Ekström 2011)

| | |
|---|---|
| URL | `https://www.ldeo.columbia.edu/~ekstrom/Projects/SWP/GDM52/` |
| Licence | `null: see licence_source_url` → `https://www.ldeo.columbia.edu/~ekstrom/Projects/SWP/GDM52/dispersion_maps.html`. The page states none; cite Ekström (2011), doi:10.1111/j.1365-246X.2011.05225.x |
| Cadence | n/a (published model) |
| Latency | n/a |
| Credentials | none |
| Adapter | `scripts/fetch_lfh_path_data.py` fetches; `read_gdm52` in `src/serac/models/lfh/paths/correct.py` reads |
| Ledger source | `source_document` |
| Fixture | none; the unit tests build a small map of their own |
| Ledger state | 26 rows, all `fetched`, under `data/raw/lfh_paths/gdm52/` (gitignored): Rayleigh and Love at 25–150 s |
| Known gaps | nothing shorter than 25 s, while M2's band starts at 20 s; one-degree cells and a global inversion, so it is smooth under the Himalaya |

## Primary literature via Crossref

| | |
|---|---|
| URL | `https://api.crossref.org/works/<doi>`, publisher landing pages, and the agency/press pages the AOI and event libraries cite; the host of each is in its own ledger row |
| Licence | per article; paywalled PDFs are never stored (`licence: all-rights-reserved; cited-only`, sha256 of the landing page). Recorded licences range from CC-BY-4.0 to "No licence stated" |
| Cadence | n/a |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/pipelines/sources.py` (`serac sources fetch`) → `ManifestEntry(source=source_document)` + `SourceRef`; also `aoi-build` and `scripts/build_lfh_references.py`. Five rows of 2026-12-24 (`http get, generic user agent`) list papers fetched outside this command; their hashes are of the bytes received |
| Ledger source | `source_document` |
| Fixture | fetched landing pages under `data/raw/sources/`; the M2 published-reproduction table is `data/references/lfh_published.json` |
| Ledger state | 126 rows (GDM52 has its own section): 42 `fetched`, 84 `listed` (metadata resolved, bytes deliberately not stored). 20 of the fetched rows are benchmark grids and packages, described under "Terrain and release grids for the runout benchmark" |
| Known gaps | DOIs recalled from memory were frequently wrong in recon; a DOI is cited only after it resolved in-session (citation rule in `CLAUDE.md`). Wikipedia, blogs and social media are never sources. Several papers on Langtang 2026 could not be retrieved, and its published source volumes disagree by more than a factor of ten, so that value stays `null` (`RELEASE_STATUS.md` known gap 7) |

## Vendored schemas (OASIS CAP 1.2, W3C XML Signature)

| | |
|---|---|
| URL | `https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.xsd` and the W3C XML Signature core schema from `www.w3.org` |
| Licence | CAP: Copyright OASIS Open 2010 All Rights Reserved (OASIS IPR Policy), which permits verbatim copying with the notice retained. XML Signature: W3C Software Notice and License (19980720) |
| Cadence | static (a published standard) |
| Latency | n/a |
| Credentials | none |
| Adapter | `scripts/fetch_seismic_fixtures.py` (adapter name `fixture-fetch`); the schemas are consumed by `src/serac/adapters/cap/cap12.py` for offline XSD validation |
| Ledger source | `vendored_schema` |
| Fixture | `contracts/vendor/cap/CAP-v1.2.xsd` and `contracts/vendor/cap/xmldsig-core-schema.xsd`, committed verbatim so CAP validation runs with the network blocked |
| Ledger state | 2 rows, both `fetched` |
| Known gaps | none; both files are re-hashed by `tests/unit/test_fixture_integrity.py` |

## Observed outlines for the runout benchmark

| | |
|---|---|
| URL | Landsat Collection 2 Level-2 and Sentinel-2 L2A scenes; each row has its catalogue item and band URLs, also in `data/benchmark/observations/scenes.json` |
| Licence | Landsat: public domain. Sentinel-2: Copernicus terms with attribution. The previews carry the terms of their scenes; the traced lines are Apache-2.0 |
| Cadence | static; frozen on 2026-12-24, before any model run on these events |
| Latency | n/a |
| Credentials | none |
| Adapter | `scripts/ledger_benchmark_observations.py` (adapter name `scripts/ledger_benchmark_observations.py`). The outlines are built by `scripts/freeze_benchmark_observations.py` |
| Ledger source | `source_document` for the image windows, `serac_artefact` for the files kept here |
| Fixture | n/a; `tests/unit/test_benchmark_observations_frozen.py` checks the frozen files themselves |
| Ledger state | 82 `listed` windows, hashed but not kept; 84 `fetched` rows for 43 files under `data/benchmark/observations/`, 41 of them later: corrections of licence or image credit, and new hashes of the README, of `FREEZE_RULE.md` (a note after the rule) and of `SHA256SUMS` |
| Known gaps | the two tracers were AI agents working separately, not human analysts, and no person has checked the lines. Both Bondo objects and Aru-2 have no frozen outline, and Kolka's source area is not traced |

## serac simulation outputs (not an external source)

| | |
|---|---|
| URL | none — these bytes are produced in this repository |
| Licence | Apache-2.0 (serac model output), derived from Copernicus GLO-30 (see the `dem_glo30` rows for the DEM's own licence) and OpenStreetMap corridor geometry (ODbL) |
| Cadence | per model run |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/models/runout/runner.py` (adapter name `runout_swe_voellmy`, versions 0.1.0 and 0.2.0) |
| Ledger source | `simulation_output` |
| Fixture | none; outputs live under `data/interim/runout/<aoi>/<run_id>/` (not in git, gap 10). The v2 ensemble will write under `data/interim/runout_v2/`; none has been run |
| Ledger state | 1,591 rows, all `fetched` / `provenance: derived`: 1,590 M4 runout artifacts for `lhende-khola-trishuli` (210 at solver 0.1.0, 1,380 at 0.2.0) and one mislabelled row, below |
| Known gaps | **NOT r.avaflow.** Flow depths, velocities and arrival times come from `serac-swe-voellmy`, a single-phase depth-averaged Voellmy-Salm solver implemented in this repository; r.avaflow was run here only for a comparison on made-up ground that gave no verdict, and cross-validation against it is outstanding. Every one of the 1,590 runout rows carries a disclaimer in `notes`, and it still says that r.avaflow could not be obtained, which was wrong (gap 160); the ledger is never rewritten. One row is mislabelled: `data/regions/discriminator_regions.geojson` (written by `DiscriminatorSetBuilder`) is a serac-authored artefact, not a simulation output — see the next section |

## serac-authored artefacts

| | |
|---|---|
| URL | none — these bytes are produced in this repository |
| Licence | Apache-2.0 (this repository) |
| Cadence | n/a |
| Latency | n/a |
| Credentials | none |
| Adapter | `src/serac/benchmark/packs.py` (adapter name `serac.benchmark`) |
| Ledger source | `serac_artefact` |
| Fixture | n/a |
| Ledger state | the event packs of the runout benchmark (`inputs.json`, `observations.json` and `path.csv` under `data/benchmark/runout/`), whose figures are quoted from hashed sources, and the files of its observed outlines (section above). The files are serac's |
| Known gaps | one earlier file of that class, `data/regions/discriminator_regions.geojson` — hand-drawn rectangles used to stratify the M1 evaluation, explicitly *not* an authoritative tectonic, physiographic or political boundary — was ledgered as `simulation_output` before this value existed, with a `SOURCE LABEL CAVEAT` in its `notes` saying so. The ledger is append-only and was not rewritten, so the mislabel stands and is recorded rather than hidden |

## Labelled synthetic stand-ins

| | |
|---|---|
| URL | none — a synthetic double stands in for an observation serac could not obtain |
| Licence | Apache-2.0 (this repository) |
| Cadence | n/a |
| Latency | n/a |
| Credentials | none |
| Adapter | `scripts/make_synthetic_fixtures.py` (adapter name `synthetic-fixture`) |
| Ledger source | `synthetic` |
| Fixture | everything under `tests/fixtures/synthetic/`, and nowhere else — `ManifestEntry` rejects a synthetic entry with any other path, and rejects anything synthetic under `data/` |
| Ledger state | a synthetic double is recorded under the source it stands in for, with `status: synthetic` and `provenance: synthetic`; three such rows exist (two HyP3 rasters, one ERA5 regridding sample). The made-up valley under `tests/fixtures/synthetic/runout_benchmark/` stands in for no dataset, so its files carry this source; so do the invented costs under `tests/fixtures/synthetic/asset_values/` (adapter name `asset_value_tests`), and the program and the made-up amendment of the valley under `tests/fixtures/synthetic/runout_rehearsal/` (adapter name `runout_rehearsal`) |
| Known gaps | `synthetic` means a fabricated stand-in and never modelled physics: Syngine Green's functions and runout outputs are `derived` (ADR-0016). Any layer or fixture flagged synthetic must be described as synthetic wherever it is mentioned |

## Published costs of the exposed assets

| | |
|---|---|
| URL | one per document, in `data/aoi/lhende-khola-trishuli/aoi.json`: owners' annual reports, NEA (Internet Archive copies), AIIB, IFC and two press reports |
| Licence | none stated in the owners' and lenders' documents; press is copyright. Figures are cited and no copy is kept |
| Cadence | yearly (accounts) |
| Latency | months after the Nepali fiscal year ends in mid-July |
| Credentials | none |
| Adapter | none: fetched by hand (adapter name `asset_value_search`) |
| Ledger source | `source_document` |
| Ledger state | 12 rows, all `listed`, 2026-12-30 |
| Known gaps | half of the assets have no usable value and none is at today's prices (`docs/ASSET_VALUES.md`, `RELEASE_STATUS.md` known gaps 120 to 123) |

## r.avaflow 4.0G (a program, not data)

| | |
|---|---|
| URL | `https://www.landslidemodels.org/r.avaflow/software/r.avaflow.40G.zip` (revision 7, 2 September 2025) |
| Licence | GNU GPL, version 3 (its `LICENSE` file). It stays a separate program: nothing of it is in this repository, and the image that holds it is never published |
| Cadence | none; a revision now and then |
| Latency | not applicable |
| Credentials | none |
| Adapter | `infra/docker/ravaflow/Dockerfile`, which fetches it and checks its sha256 |
| Ledger source | `source_document`, the nearest kind there is |
| Ledger state | 1 row, `fetched`, 2026-12-31, hashed on arrival and not kept (`transient`) |
| Known gaps | used only for the comparison on made-up ground, `reports/ravaflow_comparison/` |

## Published arrival times of past flows

| | |
|---|---|
| URL | one per document, in `reports/arrival_times/arrivals.json` (`sources`): papers, theses, reports of agencies, and the Himalayan Club's journal |
| Licence | as each states it, from CC BY 4.0 and works of the US government to none stated. Only facts are taken over and no copy is kept |
| Cadence | none: past events |
| Latency | n/a |
| Credentials | none |
| Adapter | none: fetched by hand (adapter name `arrival_time_search`); `scripts/arrival_times.py` checks the table |
| Ledger source | `source_document` |
| Ledger state | 45 rows, all `listed`, 2026-12-31 (6 of them from the second search). Two more documents were already in the ledger from the Chamoli record |
| Known gaps | neither search is complete and many named sources did not open; most sources do not say whether a distance follows the river; no person has checked a row (`docs/ARRIVAL_TIMES.md`, `RELEASE_STATUS.md` known gaps 229 to 233 and 259 to 261) |

## Measured river and ground levels from satellites (ICESat-2, SWOT), and the geoid grids

| | |
|---|---|
| URL | ICESat-2 heights of passes, by box and date: `https://openaltimetry.earthdatacloud.nasa.gov/data/api/icesat2/{atl03,atl08,atl13}`. The list of passes: `https://cmr.earthdata.nasa.gov/search/granules.json`. SWOT river reaches and nodes: `https://soto.podaac.earthdatacloud.nasa.gov/hydrocron/v1/timeseries`; a search by river name at `https://fts.podaac.earthdata.nasa.gov/v1/rivers/`. Geoid grids: `https://cdn.proj.org/us_nga_egm96_15.tif` and `us_nga_egm08_25.tif` |
| Licence | ICESat-2: as the catalogue records of ATL03, ATL08 and ATL13 state it; the ledger rows carry the wording. SWOT river product: **not stated** in its catalogue record, and the ledger says so. Geoid grids: public domain, as the server's own README states |
| Cadence | ICESat-2 repeats a track every 91 days and draws six thin lines; SWOT returns about every 21 days |
| Latency | weeks to months; only data from before 26 August 2026 were asked for |
| Credentials | none for these services. The original ICESat-2 and GEDI files and SlideRule need an Earthdata account, and none was made |
| Adapter | `scripts/river_levels_fetch.py` (stages `passes`, `atl08`, `windows`, `atl03`, `swot`, `geoid`); `scripts/river_levels_report.py` turns the answers into levels |
| Ledger source | `source_document` |
| Ledger state | 1,458 rows on 2027-01-01: 1,080 `fetched` (about 95 MB, kept under `data/raw/river_levels/`, which is not in git) and 378 `failed`. The failed ones are requests that got no usable answer: 364 to Hydrocron, nearly all with node numbers of another version of the river database, 13 to OpenAltimetry during an outage (asked again and answered) and 1 to the feature service |
| Known gaps | OpenAltimetry is a convenience service and does not name the data version in its answers; 360 river crossings were not fetched; SWOT heights in the gorge scatter upward by hundreds of metres; no person has reviewed the levels (`docs/RIVER_LEVELS.md`, `RELEASE_STATUS.md` known gaps 244 to 247) |

## Elevation models finer than 30 m (High Mountain Asia 8 m): lists and preview pictures only

| | |
|---|---|
| URL | The list of files: `https://cmr.earthdata.nasa.gov/search/granules.json` for `HMA_DEM8m_MOS`, `HMA_DEM8m_AT` and `HMA_DEM8m_CT`. Preview pictures: the public browse address that each list entry names. The elevation files themselves: `https://data.nsidc.earthdatacloud.nasa.gov/…`, **not fetched** |
| Licence | as NASA's catalogue record states: use with the recommended citation, and "follow the DigitalGlobe copyright and NGA NextView license guidance … for proper attribution and sharing of all image data". The linked guidance did not answer on 2027-01-01 and was not read |
| Cadence | none: a finished product of 2002 to 2016 |
| Latency | not relevant |
| Credentials | none for the lists and the pictures. The elevation files need `EARTHDATA_TOKEN`; no account was made |
| Adapter | `scripts/bed_evidence_fetch.py` (lists and pictures, no login); `scripts/bed_evidence_earthdata.py` (with a token; never run with one); `scripts/bed_evidence_answer.py` reads what it loads (`scripts/bed_evidence_windows.py`, `bed_evidence_points.py`; tried on made-up ground only) |
| Ledger source | `source_document` |
| Ledger state | 63 rows on 2027-01-01: 3 lists and 30 pictures `fetched` (11 MB, kept under `data/raw/bed_evidence/`, which is not in git), and 30 `failed` rows of a first try at the pictures that did not follow their public redirect. One more row (adapter `bed_evidence_tests`, `provenance: synthetic`) records the made-up answers of the tests |
| Known gaps | no height is held; a picture shows where a file has data, not whether a gorge floor was seen; every other candidate is listed in `reports/bed_evidence/SOURCES.md` and none was fetched (`docs/BED_EVIDENCE.md`, `RELEASE_STATUS.md` known gaps 290 to 293) |

## Laser scans from the ground after the 2015 earthquake: four files, all refused by their rule

| | |
|---|---|
| URL | `https://portal.opentopography.org/dataspace/dataset?opentopoID=OTDS.072024.32645.1`, DOI 10.5069/G9JQ0Z7V (resolved and read at DataCite on 2027-01-01); files under `https://opentopography.s3.sdsc.edu/dataspace/OTDS.072024.32645.1/pointcloud/` |
| Licence | "CC0 1.0" on the page and in the DataCite record; "Use License: Not Provided" in the survey report inside the dataset. No point is committed |
| Cadence | none: July 2015 to May 2016, no day for a file |
| Latency | not relevant |
| Credentials | none |
| Adapter | `scripts/bed_evidence_scan.py` (in memory; only 8 m cells and points near the river are kept); `scripts/bed_evidence_scan_check.py` is a second program |
| Ledger source | `source_document` for the four files (retention: transient), `serac_artefact` for what was made from them |
| Ledger state | 4 files of 986 MB `fetched` and not kept; 7 files made from them |
| Known gaps | none of the four passes its check against the radar; heights are above the WGS84 ellipsoid (`reports/bed_evidence/RESULTS.md` section 14, `RELEASE_STATUS.md` known gaps 292, 321 to 323) |

## Printed levels of the river works

| | |
|---|---|
| URL | one per document, in `reports/river_levels/printed_levels.json`: environmental papers of the Upper Trishuli-1 project held at `ewsdata.rightsindevelopment.org`, the station list of Nepal's Department of Hydrology and Meteorology at `dhm.gov.np`, and a page of `tjvcl.com` |
| Licence | none stated. Figures are cited with page and own wording; the copies under `data/raw/river_levels/documents/` are not in git and are not passed on |
| Cadence | none: documents |
| Latency | n/a |
| Credentials | none |
| Adapter | none: fetched by hand (adapter name `river_levels_documents_manual`) |
| Ledger source | `source_document` |
| Ledger state | 6 rows, all `fetched`, 2026-12-31 |
| Known gaps | no document states its height system or survey; four levels can be placed on the river and none is at a deciding place; several documents could not be obtained (`RELEASE_STATUS.md` known gap 248) |

## Measured flows for the runout solver (Malpasset 1959, a laboratory dam break, the USGS flume of June 2016)

| | |
|---|---|
| URL | Malpasset: the example of TELEMAC-2D, `https://gitlab.pam-retd.fr/otm/telemac-mascaret/-/raw/main/examples/telemac2d/malpasset/` (the mesh `geo_malpasset-small.slf` and the text `doc/malpasset.tex`). Laboratory: Mendeley Data, doi 10.17632/nc573y67tp.3, and the data paper's text at Europe PMC (PMC8134713). Flume: USGS ScienceBase, doi 10.5066/F7N58JKH |
| Licence | Malpasset's mesh: **none found**, so it is not in the repository. Laboratory: CC BY 4.0. Flume: public domain ("no legal restrictions" in its metadata) |
| Cadence | none: finished measurements of 1959 to 1964, 2021 and 2016 |
| Latency | not relevant |
| Credentials | none |
| Adapter | `scripts/measured_flows_fetch.py` (adapter name `scripts/measured_flows_fetch.py`); `scripts/measured_flows_run.py` and `scripts/measured_flows_tables.py` use what it fetched |
| Ledger source | `source_document` |
| Ledger state | 19 rows on 2027-01-01, all `fetched`. Committed under `data/fixtures/measured_flows/`: two laboratory tables copied out value for value and six flume tables reduced from 1,000 to 100 Hz (1.2 MB); their rows hash the committed file and give the hash of the bytes received in `params`. Kept under `data/raw/measured_flows/`, which is not in git: Malpasset's mesh and text, the published laboratory file and paper, the flume's metadata and six maps of deposits. The 1,000 Hz flume tables (107 MB) were reduced as they came and not kept |
| Known gaps | none of the three is a rock-ice avalanche; Malpasset's surveyed flood marks and gauge times were not found in a readable source; the flume's two main papers were refused by their publishers; nobody has compared the reduced flume tables with the full ones (`reports/runout/MEASURED_FLOWS.md`, `RELEASE_STATUS.md` known gaps 312 to 314) |

## The Teton Dam flood of 1976 (USGS, HEC, Bureau of Reclamation, USGS elevation data)

| | |
|---|---|
| URL | USGS Open-File Report 77-765, `https://pubs.usgs.gov/of/1977/0765/report.pdf`; HEC Research Document 5, `https://www.hec.usace.army.mil/publications/ResearchDocuments/RD-5.pdf`; USGS WRI 80-44, `https://pubs.usgs.gov/wri/1980/0044/report.pdf`; the Bureau of Reclamation's panel "Flood travel time"; USGS 3D Elevation Program, 1 arc-second tiles n44w112 and n44w113 under `https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/`; the Bureau of Land Management's survey grid |
| Licence | public domain (works of the U.S. Government) |
| Cadence | none: a finished event. The elevation tiles are renewed from time to time under the same address, so a later fetch may differ; the ledger has the sha256 |
| Latency | not relevant |
| Credentials | none |
| Adapter | `scripts/long_flood_fetch.py`; `scripts/long_flood_run.py` and `scripts/long_flood_tables.py` use what it fetched |
| Ledger source | `source_document` |
| Ledger state | 9 rows on 2027-01-01, all `fetched`. Committed under `data/fixtures/long_flood/`: the measurements copied out by hand, the 60 m ground and the survey grid (0.8 MB). Kept under `data/raw/long_flood/`, which is not in git: four reports and two tiles (115 MB) |
| Known gaps | the ground is today's, with the surface of the river in place of its bed; the sources contradict each other on the outflow at the dam; the report names no time zone (`reports/runout/LONG_FLOOD.md`, `RELEASE_STATUS.md` known gaps 324 to 326) |
