# Fixtures

Real, small, licence-recorded samples used by offline tests and replay. Every file has a matching `fetched` row in `data/manifest.jsonl`. Nothing synthetic lives here (synthetic doubles are under `tests/fixtures/synthetic/`).

Licence `null` means the data-centre page linked in the ledger's `licence_source_url` carries no licence statement; attribution requirements are recorded in the ledger `notes`.

## Seismic, ComCat and CAP fixtures

| path | source URL | retrieved_at | sha256 | size | licence |
|---|---|---|---|---|---|
| `data/fixtures/seismic/chamoli-2021/NK.KKN..BHZ.mseed` | https://service.earthscope.org/fdsnws/dataselect/1/query?net=NK&sta=KKN&loc=--&cha=BHZ&start=2021-02-07T04:49:00&end=2021-02-07T04:57:00 | 2026-09-03T09:45:06.799582+00:00 | `e64753b990ec74a96aaac4d50e1947aab5fccad6384f9550c097a84370c3f9dc` | 27136 | null |
| `data/fixtures/seismic/chamoli-2021/IC.LSA.00.BHZ.mseed` | https://service.earthscope.org/fdsnws/dataselect/1/query?net=IC&sta=LSA&loc=00&cha=BHZ&start=2021-02-07T04:49:00&end=2021-02-07T04:57:00 | 2026-09-03T09:45:06.799582+00:00 | `23b88f5348d29579fc5b7227eff70cbb2015022990e91c6677024eeb27aa0317` | 21504 | null |
| `data/fixtures/seismic/chamoli-2021/stations.xml` | https://service.earthscope.org/fdsnws/station/1/query?net=IC,NK&sta=KKN,LSA&cha=BHZ&level=channel&start=2021-02-07T04:49:00&end=2021-02-07T04:57:00 | 2026-09-03T09:45:06.799582+00:00 | `a73d5cda0f749abc5118da8bcf68e25f6c25894c800ad54e0c50b9a7239db888` | 4736 | null |
| `data/fixtures/seismic/langtang-2026/NK.KKN..BHZ.mseed` | https://service.earthscope.org/fdsnws/dataselect/1/query?net=NK&sta=KKN&loc=--&cha=BHZ&start=2026-08-26T02:50:00&end=2026-08-26T02:58:00 | 2026-09-03T09:45:07.660615+00:00 | `1f8f359b9f1d6e69ff7543a1b238eba7c9848a07767d2d905f632e06d0047bac` | 55296 | null |
| `data/fixtures/seismic/langtang-2026/IO.EVN..BHZ.mseed` | https://service.earthscope.org/fdsnws/dataselect/1/query?net=IO&sta=EVN&loc=--&cha=BHZ&start=2026-08-26T02:50:00&end=2026-08-26T02:58:00 | 2026-09-03T09:45:07.660615+00:00 | `0c5314e39a1be190233065eee205115e4b80f2afa935cd07ae96416535e279a3` | 22528 | null |
| `data/fixtures/seismic/langtang-2026/stations.xml` | https://service.earthscope.org/fdsnws/station/1/query?net=IO,NK&sta=EVN,KKN&cha=BHZ&level=channel&start=2026-08-26T02:50:00&end=2026-08-26T02:58:00 | 2026-09-03T09:45:07.660615+00:00 | `183ad7bd8516e56b3f7a749d1fe1811234e0a1ff27948b7cc3474f12e5c5e752` | 4091 | null |
| `data/fixtures/usgs_comcat/landslide_2000-01-01_2026-09-03.geojson` | https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&eventtype=landslide&starttime=2000-01-01&endtime=2026-09-03&orderby=time-asc&limit=20000 | 2026-09-03T09:45:08.287760+00:00 | `af33f597f2780787684707f4f5efc594da296584f08b94dab14fdc1716a88e3c` | 41870 | US-PD |
| `data/fixtures/usgs_comcat/us7000tbwb.geojson` | https://earthquake.usgs.gov/fdsnws/event/1/query?eventid=us7000tbwb&format=geojson | 2026-09-03T09:45:08.458851+00:00 | `1d8f20a0d4e183e02fdf2b09b3a2ff38ae0d8dc63da2ae602cd3fb599bfe2073` | 15173 | US-PD |
| `data/fixtures/usgs_comcat/us7000tc90.geojson` | https://earthquake.usgs.gov/fdsnws/event/1/query?eventid=us7000tc90&format=geojson | 2026-09-03T09:45:08.562849+00:00 | `4d66ec1021ed007eae976cf6864c45359e6038a91237dc68f0a460fdfe596c04` | 5790 | US-PD |
| `data/fixtures/usgs_comcat/us20002926.geojson` | https://earthquake.usgs.gov/fdsnws/event/1/query?eventid=us20002926&format=geojson | 2026-09-03T09:45:08.945114+00:00 | `08b5b07faf9056cfd26be0614051e9b23bf880d6db5e2a7b9ef0a1b5ee276bb3` | 113416 | US-PD |
| `contracts/vendor/cap/CAP-v1.2.xsd` | https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.xsd | 2026-09-03T09:45:09.240927+00:00 | `b7798ef25868b068c97b268bda02d067c7d4ba9373adc5638bf37105804ee723` | 10098 | Copyright OASIS Open 2010 All Rights Reserved (OASIS IPR Policy) |
| `contracts/vendor/cap/xmldsig-core-schema.xsd` | http://www.w3.org/TR/xmldsig-core/xmldsig-core-schema.xsd | 2026-09-03T09:45:09.305047+00:00 | `d102ad3df7664c307e0c2c776ba4a90513b1969974d8a940bae1a77f9f21e15d` | 10292 | W3C Software Notice and License (19980720) |
| `data/fixtures/osm/blatten-lotschental_overpass_2026-09-03.json` | https://overpass-api.de/api/interpreter (POST, query in ledger params) | 2026-09-03T10:08:48+00:00 | `572463e35ee4029410b4d7fdd5bddfa90503fb3608a271520b05fa44ea8ab798` | 85044 | ODbL-1.0 (© OpenStreetMap contributors) |
| `data/fixtures/osm/chamoli-rishiganga_overpass_2026-09-03.json` | https://overpass-api.de/api/interpreter (POST, query in ledger params) | 2026-09-03T10:22:41+00:00 | `cbbd382ca9bdd5b6f8aaf0135270ccca918dcf43f26eac71729ff79128bf2e25` | 138783 | ODbL-1.0 (© OpenStreetMap contributors) |
| `data/fixtures/osm/lhende-khola-trishuli_overpass_2026-09-03.json` | https://overpass-api.de/api/interpreter (POST, query in ledger params) | 2026-09-03T10:17:27+00:00 | `10962690511b1706db79bc9a9243b4216ff4d7066b14672204e254093c718c96` | 846118 | ODbL-1.0 (© OpenStreetMap contributors) |
| `data/fixtures/osm/lhende-khola-trishuli_works_as_of_2026-08-25.json` | https://overpass-api.de/api/interpreter (GET, query in ledger params; reduced) | 2027-01-01T21:59:57.310586Z | `1aaf032a93a814b5d445caf3f7237f02a6cc963290fd5cf503d23061b9f8b141` | 18348 | ODbL-1.0 |
| `data/fixtures/geoid/us_nga_egm08_25_window.tif` | https://cdn.proj.org/us_nga_egm08_25.tif (a window of it) | 2027-01-01T07:16:57.768669Z | `1541fdfb50b1cf3c38a2db2d41e89ec93f082a54905510e9c60543eeac751691` | 2894 | Public Domain, as us_nga_README.txt on cdn.proj.org states (read 2026-12-31) |
## ESEC (Exotic Seismic Events Catalog)

| path | source URL | retrieved_at | sha256 | size | licence |
|---|---|---|---|---|---|
| `data/fixtures/esec/esec_events_2026-09-03.xml` | https://ds.iris.edu/spudservice/esec (GET with `Accept: application/xml`) | 2026-09-03T12:19:00+00:00 | `e4d0ef527c9eabbc8de7b70d0d3a64eba74071045ebd916071ae31c34637104c` | 790780 | null |

The IRIS/EarthScope SPUD ESEC data product: **319 events, 1977-2024**, the positive set for
the M1 discriminator. Committed verbatim so the discriminator gate and the dataset build
parse offline exactly what the service returned.

The gate is `serac.validation.discriminator.run_suite`. At the time of writing it is **not**
reachable as `make validate-discriminator` or as a `serac` sub-command: `src/serac/cli_data.py`
and `src/serac/cli_models.py` are not yet wired into `src/serac/cli.py`, and the Makefile has
no target. Wiring both is the orchestrator's change (those files are orchestrator-owned). Until
it lands, run the suite directly:

```python
from pathlib import Path

from serac.validation.discriminator import run_suite

run_suite(Path("."))
```

**The `Accept` header is load-bearing.** With no `Accept` header the same URL returns the
document HTML-escaped inside a `<pre>` block (1,075,875 bytes of `&lt;Results&gt;...`), which
is not parseable XML. `Accept: application/xml` returns the real document (790,780 bytes).
`serac.adapters.seismic.esec.parse_esec_xml` refuses the escaped form and says so.

**Units.** ESEC names a unit only in a handful of tag names (`MaxdisthfKm`, `LocuncertKm`).
`H`, `L`, `Volume`, `Mass`, `AreaTotal`, `PeakDischarge` carry none, and the service publishes
no machine-readable schema, so the parser stores them with `unit: null` rather than assuming
metres and cubic metres. Nothing in M1 consumes them as physical quantities.

Licence: EarthScope Terms of Service state no licence; users must acknowledge EarthScope
Consortium (NSF award 2435260). Product page: https://ds.iris.edu/ds/products/esec/

## EO fixtures

Real bytes read from public services by `scripts/fetch_eo_fixtures.py`; every row has a
matching `data/manifest.jsonl` entry (`adapter: fixture-fetch`) whose sha256 is verified
offline by `tests/unit/test_eo_fixture_integrity.py`. Nothing here is synthetic.

### Design choices (not observations)

Source-zone bounding boxes used for the crops, chosen for this project (W, S, E, N):

- `lhende-khola-trishuli`: 85.51, 28.27, 85.53, 28.29 (cube EPSG:32645); DEM crop buffer 2000 m
- `chamoli-rishiganga`: 79.68, 30.33, 79.8, 30.42 (cube EPSG:32644); DEM crop buffer 0 m
- `blatten-lotschental`: 7.78, 46.39, 7.87, 46.45 (cube EPSG:32632); DEM crop buffer 0 m

Sentinel-2 fixture window: 376680..379240 E, 3359180..3361740 N in EPSG:32644 (2 560 m square on the 20 m grid, 256x256 px at 10 m / 128x128 px at 20 m), centred near Ronti Peak; smaller than the AOI bbox so each band stays under ~150 KB. DEM crops are
the AOI bbox (plus buffer) snapped outward to the GLO-30 1 arc-second grid, EPSG:4326
float32 as delivered. S2 scene selection: reprocessings collapsed to the newest
baseline, ranked by the fraction of SCL classes {3, 8, 9, 10, 11} over the fixture
window; two pre-event and one post-event scene around 2021-02-07
(see `sentinel2/chamoli-rishiganga/candidates.json`).

### Files

| path | source URL | retrieved_at | sha256 | size (B) | licence |
|---|---|---|---|---|---|
| `data/fixtures/asf/chamoli_s1_2021-01-01_2021-02-28.geojson` | https://api.daac.asf.alaska.edu/services/search/param | 2026-09-03T09:51:10.829561+00:00 | `ec6bf8185d218f57421d43c4c75d7609e2902b30b8e2cd83417760dfe9ee0320` | 85863 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/asf/nisar_probe_2026-09-03.json` | https://api.daac.asf.alaska.edu/services/search/param | 2026-09-03T09:51:12.229906+00:00 | `c7af00855c04aa39c2a1252bdb5ac75a3238e516ab1c686ab4f42697f4d22a9a` | 326986 | [NASA Earth science data](https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-information-guidance) |
| `data/fixtures/cdse/chamoli_s2_search_2021-02.json` | https://stac.dataspace.copernicus.eu/v1/search | 2026-09-03T09:51:13.511060+00:00 | `95590ef86ebcc0f5e5bc7aa7e9a601c0076a92a837dd194e6ba9bbccf9be638c` | 469315 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/dem_glo30/blatten-lotschental/glo30_crop.tif` | https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N46_00_E007_00_DEM/Copernicus_DSM_COG_10_N46_00_E007_00_DEM.tif | 2026-09-03T09:50:51.948819+00:00 | `afcf9312b7553350c8022dee416a1f8260718035d9b56ae2180ce3582c16829f` | 170943 | [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) |
| `data/fixtures/dem_glo30/chamoli-rishiganga/glo30_crop.tif` | https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N30_00_E079_00_DEM/Copernicus_DSM_COG_10_N30_00_E079_00_DEM.tif | 2026-09-03T09:50:47.781484+00:00 | `f482f402a2ce74a3fef5a2074b901dd5c6f4c44b0fa23390e23afba0da4d938d` | 327137 | [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) |
| `data/fixtures/dem_glo30/lhende-khola-trishuli/glo30_crop.tif` | https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N28_00_E085_00_DEM/Copernicus_DSM_COG_10_N28_00_E085_00_DEM.tif | 2026-09-03T09:50:44.368925+00:00 | `fd128bf5396017313f42c9adef6c78749a8df46851dfb5e2c4f06932c6ea8011` | 106731 | [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2A_44RLU_20210126_1_L2A/B03.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2A_44RLU_20210126_1_L2A/B03.tif | 2026-09-03T09:51:05.333601+00:00 | `455021315fa3c9bc82c680dc2153785ca49920cfe0933bddf077017ed06855fa` | 109774 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2A_44RLU_20210126_1_L2A/B11.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2A_44RLU_20210126_1_L2A/B11.tif | 2026-09-03T09:51:05.333752+00:00 | `4d16ea3e8e27a7492c29f07f043d3fe7e8ce274e72c8a10c2e4539fff1993a98` | 26548 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2A_44RLU_20210126_1_L2A/SCL.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2A_44RLU_20210126_1_L2A/SCL.tif | 2026-09-03T09:51:05.333395+00:00 | `a962f31f93b4edc8d2fe66b1410ad6bfe321dc48c8d76311d8eba9bf3c72d9c7` | 1822 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2A_44RLU_20210126_1_L2A/item.json` | https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_44RLU_20210126_1_L2A | 2026-09-03T09:51:05.332670+00:00 | `f2884e0613ecc1f123d2f9db7a4ce054ba894dbcc028656e194bbe515fb959f8` | 28711 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210131_1_L2A/B03.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2B_44RLU_20210131_1_L2A/B03.tif | 2026-09-03T09:51:07.371445+00:00 | `ad86f5777c89e518d473ed55e62609e0ff7c1fd99eecc219f1d006f8c24bcac1` | 110151 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210131_1_L2A/B11.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2B_44RLU_20210131_1_L2A/B11.tif | 2026-09-03T09:51:07.371542+00:00 | `8abd920c4b79dfa723406910eb7fa1927ae7b3700f5667ba8224fcfba8ec6c63` | 26748 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210131_1_L2A/SCL.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/1/S2B_44RLU_20210131_1_L2A/SCL.tif | 2026-09-03T09:51:07.371295+00:00 | `b661d2282b2637540d4670a1736379aee787062b3b285b8bfd556ad42e1130f6` | 1830 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210131_1_L2A/item.json` | https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2B_44RLU_20210131_1_L2A | 2026-09-03T09:51:07.371014+00:00 | `21b1308c78c105f716130dc96659721b68182569a51396aed71fe78f7703bf97` | 28706 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210210_1_L2A/B03.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/2/S2B_44RLU_20210210_1_L2A/B03.tif | 2026-09-03T09:51:09.360356+00:00 | `fca70e20bc400d0406194f274453a5f116a0ae266292326443a631a3ea39f761` | 110704 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210210_1_L2A/B11.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/2/S2B_44RLU_20210210_1_L2A/B11.tif | 2026-09-03T09:51:09.361307+00:00 | `1d77ecf67bdacf6b1eb4970a8196ce85d30ec1421badecd9c5cc64cc7e83bf1e` | 26809 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210210_1_L2A/SCL.tif` | https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/R/LU/2021/2/S2B_44RLU_20210210_1_L2A/SCL.tif | 2026-09-03T09:51:09.356717+00:00 | `d535aab842050d65778e810933c4ddc5b69e45b44da77035b84756f5df8e1de1` | 1680 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/S2B_44RLU_20210210_1_L2A/item.json` | https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2B_44RLU_20210210_1_L2A | 2026-09-03T09:51:09.351924+00:00 | `ab2530c8441f65b5093420a74a0694b8a2955d855c99f4e854002df49a366e22` | 28720 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |
| `data/fixtures/sentinel2/chamoli-rishiganga/candidates.json` | https://earth-search.aws.element84.com/v1/search | 2026-09-03T09:51:03.541572+00:00 | `3069ae9a467243db3b27379f7b9c297b3ec88aefdbd38c4cc11bb7c79e056c2c` | 8446 | [Copernicus Sentinel data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) |

### Licences

- Copernicus DEM GLO-30: Copernicus DEM (GLO-30 Public): free for the general public under the Copernicus DEM licence (ESA / Airbus DS); attribution 'Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved'. Terms: https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- Copernicus Sentinel data: Copernicus Sentinel data: free, full and open access under the Legal Notice on the use of Copernicus Sentinel Data and Service Information (attribution 'Contains modified Copernicus Sentinel data [year]'). Legal notice: https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice
- NASA NISAR listing metadata: NASA Earth science data: free and open (NASA data and information policy). Policy: https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-information-guidance
| `data/fixtures/hydro/icimod_trishuli_2026-08-26.json` | https://www.icimod.org/press-release/major-flash-flood-sweeps-through-nepals-rasuwa-district-raising-fears-of-further-downstream-flooding/ | 2026-09-03T10:09:30+00:00 | `d8e9945741f283e26ec4d007936437253efae15dafe7c128a9fea29ef8d80014` | 4159 | ICIMOD (c) 2026. All rights reserved; cited-only (page not stored) |
| `data/fixtures/hydro/geoglows/reach_441020026_retrospectivedaily.json` | https://geoglows.ecmwf.int/api/v2/retrospectivedaily/441020026?format=json | 2026-09-13T07:56:00+00:00 | `a5ce064fce18db03f6a006479716388e184de89c830786b3ae19b22bb8500df5` | 1560 | CC-BY-4.0 (GEOGLOWS ECMWF Streamflow Service Data); ERA5/Copernicus C3S terms for retrospective inputs |
| `data/fixtures/hydro/geoglows/provenance.json` | https://geoglows.ecmwf.int/api/v2/retrospectivedaily/441020026?format=json | 2026-09-13T07:56:00+00:00 | `2120d2ef552eb7c1029fffcbeb409738c10450b46884397f2cc53896534127a3` | 1197 | CC-BY-4.0 (GEOGLOWS ECMWF Streamflow Service Data); ERA5/Copernicus C3S terms for retrospective inputs |

The hydrometric fixture is a hand transcription of figures published on the linked ICIMOD page (page sha256 recorded inside the file and in the ledger `params`), not a gauge record; every observation carries the sentence it was read from. The page is all-rights-reserved and is not stored.

The GEOGLOWS fixture is a **truncated real** retrospective daily JSON for TDX-Hydro reach `441020026` (Trishuli near Galchhi). `provenance.json` records the live URL, `retrieved_at`, and sha256/size of the full payload before cutting. Values are modelled streamflow, not DHM gauge observations.

## Green's-function convention fixtures (`data/fixtures/greens/convention/`)

Modelled Syngine responses, recorded by `scripts/record_greens_convention.py`. They are
**derived**, not observed (ADR-0016): physics evaluated from PREM by EarthScope's Syngine
service. They exist so `tests/unit/adapters/test_greens_convention.py` can prove the force
convention and the azimuthal rotation offline.

| File | What it holds | Why |
|---|---|---|
| `az90_probe.npz` | ZNE responses at 5 deg to four unit forces: vertical, superposed horizontal, pure radial, pure transverse | Pins `sourceforce=Fr,Ft,Fp` with `Ft` southward, and proves the superposed request separates cleanly by component so two requests per distance suffice |
| `rotation.npz` | The five elementary responses plus direct Syngine calls at force bearings 0, 35 and 200 deg | Proves `rotate_to_zne` reproduces what the service returns when asked directly, including the transverse sign |
| `symmetry.npz` | Z response due north of the source, and its equatorial twin computed with and without the geocentric-latitude conversion | Records the trap: a naive great-circle station lookup is **36% off** in the 20-150 s band; the geocentric conversion drives it to 0.0000 |

All three carry `source: iris_syngine`, `provenance: derived`, `params.modelled: true` rows in
`data/manifest.jsonl`.

## M2 force-history fixtures

Everything the force-history gate needs to run with no network. The 20-150 s working band is
why 1 sps LH? channels suffice, and that is what keeps the whole set under a megabyte.

| Path | Bytes | What | Provenance |
|---|---|---|---|
| `lfh/<target>/*.mseed` | ~700 kB total | Real 1 sps LH? records, 9-10 open stations per event, -180 s to +840 s about origin, six events | `real`, `fdsn_waveforms` |
| `lfh/<target>/stations.xml.gz` | ~45 kB each | Response-level StationXML, gzipped (ObsPy reads it transparently; uncompressed it is 20x larger and 90% of the fixture bytes) | `real`, `fdsn_waveforms` |
| `lfh/<target>/manifest.json` | small | Window, station geometry, azimuthal gap, per-file checksums | — |
| `lfh/multiband/<target>/*.mseed` | ~1.1 MB total | What the opt-in configs 0.2.1 and 0.3.0 read (ADR-0018): 1 sps, 10 stations per event. LH? as archived; BH?/HH? low-passed and decimated from 20-100 sps, with the source rate and sample checksum in the manifest and ledger | LH? `real`; decimated BH?/HH? **`derived`** |
| `lfh/multiband/<target>/manifest.json` | small | As above, plus `rejected`: every station tried and not used, with the reason | — |
| `lfh/long/{multiband,lh}/<target>/` | ~4.7 MB total | The same channels from 7,260 s before origin to 840 s after, for config 0.3.0 (ADR-0021), which measures each channel's noise. Four multiband sets and three LH-only ones; Langtang and Blatten are deliberately absent | LH? `real`; decimated BH?/HH? `derived` |
| `lfh/band_equivalence/` | ~290 kB | Raw BH? and archived LH? from the same sensors (II.NIL, KC.MRZ1) over the Langtang window: the evidence that decimated BH? matches LH? | `real`, `fdsn_waveforms` |
| `greens/lfh/prem_a_20s/*.json.gz` | 271 kB | 15 modelled Green's sets for offline re-inversion at a recorded best-fitting location: eight for Taan Fiord under the default config, which `validate-lfh` re-runs, and ten for Bingham Canyon under 0.2.1; three serve both | **`derived`**, `iris_syngine`, `modelled: true` |
| `greens/convention/*.npz` | 106 kB | Syngine responses pinning the force convention, the azimuthal rotation and the geocentric-latitude correction | **`derived`**, `iris_syngine` |
| `greens/convention/tensor_couples.npz` | 95 kB | Syngine moment-tensor responses at one receiver, the time-integrated finite-difference force couples they must equal, one strike/dip/rake response and the ten elementary traces that rebuild them (`tests/unit/adapters/test_syngine_tensor.py`) | **`derived`**, `iris_syngine` |
| `esec/esec_catalogue.xml.gz` | 52 kB | The full 319-entry EarthScope Exotic Seismic Events Catalog, which carries the published Bingham, Taan and Lamplugh masses | `real`, `esec_spud` |

Four notes worth keeping:

- `lfh/<target>/` (LH? only) is what the default config reads. Gaps in those records were filled with
  zeros by the fetcher of the day; the G.WUS files for Langtang hold 260-286 s of such zeros. That
  fetcher is in commit `d1ea116`; the present script fetches the broadband sets.
- The `manifest.json` files beside the records have **no row in `data/manifest.jsonl`**.
  The fetch scripts wrote them to describe the records; they are not downloads. Each record they list has
  its own row with URL, time, sha256 and licence.
- The **full** Green's requirement for a run is 0.8-2.5 MB per event (grid nodes x stations x
  bootstrap depths), which is far too much to commit. Only single-location subsets for two
  events are committed; the rest lives under the gitignored, DVC-tracked `data/interim/greens/`
  and is rebuilt in about 40 s by `serac lfh greens build`.
- The ESEC endpoint is intermittent. It served 1.05 MB and began returning 404 on its own
  trailing-slash redirect within the hour, which is exactly why the bytes are committed here
  and why `scripts/build_lfh_references.py` falls back to this copy while keeping the
  timestamp of the retrieval that actually happened.

## M2 path-calibration catalogue fixtures (`data/fixtures/lfh_paths/`)

What the pre-registration in `reports/lfh_paths/` was written from, and what
`tests/unit/models/lfh/test_path_protocol.py` re-derives its event list from. **No waveform
is in `catalogue/` or `stations/`**: these are catalogue responses and station metadata, fetched on 2026-12-24 before
any earthquake record; the `record/` folder came later and is described last. Every file has a `status: fetched` row in `data/manifest.jsonl`; for
the gzipped ones the row's `sha256` is of the committed file and `params.fetched_sha256` is of
the bytes the service sent.

| Path | Bytes | What | Provenance |
|---|---|---|---|
| `lfh_paths/catalogue/candidates_mt_r6_m5.2.geojson` | 19 kB | ComCat: every M >= 5.2 event with a moment-tensor product within 6 deg of the Langtang source since 2015-04-25 (23 events) | `real`, `usgs_comcat` |
| `lfh_paths/catalogue/regional_m4.5_r12.geojson.gz` | 98 kB | ComCat: every M >= 4.5 event within 12 deg, read by the contamination rule only | `real`, `usgs_comcat` |
| `lfh_paths/catalogue/worldwide_m6.5.geojson.gz` | 59 kB | ComCat: every M >= 6.5 event worldwide, read by the contamination rule only | `real`, `usgs_comcat` |
| `lfh_paths/catalogue/detail/<id>.geojson.gz` | 187 kB, 18 files | ComCat event detail for each tier-A and tier-B earthquake: origins and every moment-tensor product | `real`, `usgs_comcat` |
| `lfh_paths/stations/primary_<id>.txt` | 78 kB, 18 files | EarthScope fdsnws-station (text, channel level): epochs of the ten Langtang stations over each earthquake's window | `real`, `fdsn_waveforms` (metadata only) |
| `lfh_paths/stations/primary_epochs_all_time.txt` | 5.6 kB | EarthScope fdsnws-station: every vertical LH/BH/HH channel epoch of the ten Langtang stations, all time. KC.MRZ1 is absent from it | `real`, `fdsn_waveforms` (metadata only) |
| `lfh_paths/stations/radius15_<date>.txt` | 34 kB, 4 files | Every station with a vertical long-period or broadband channel within 0.5-15 deg of the Langtang source at four epochs | `real`, `fdsn_waveforms` (metadata only) |

| `lfh_paths/record/us6000b26j.II.NIL.LH.mseed` | 45 kB | One earthquake record (M 6.3, 2020-07-22, 11.4 deg), byte for byte as EarthScope sent it | `real`, `fdsn_waveforms` |
| `lfh_paths/record/II.NIL.xml.gz` | 5.9 kB | Its StationXML, gzipped | `real`, `fdsn_waveforms` |
| `lfh_paths/record/us6000b26j.II.NIL.prem_a_20s.npz` | 55 kB | PREM elementary moment-tensor traces at that distance and depth, cut from one Syngine tensor set | `derived`, `iris_syngine` |
| `lfh_paths/record/prem_force_langtang_to_manem.NERT.mseed` | 16 kB | PREM response at TJ.MANEM to a horizontal force at Langtang, as N, E, R and T from Syngine itself: shows the direction waves arrive in | `derived`, `iris_syngine` |

`tests/unit/models/lfh/test_path_real_record.py` runs the whole measurement on `record/`.
`scripts/record_lfh_path_fixture.py` wrote it. The PREM files are computed, not observed.

An open channel epoch in these files is not evidence that data exist: EarthScope's
availability service is retired and has-data filtering returned HTTP 410 on the day.

## Measured flows for the runout solver (`data/fixtures/measured_flows/`)

What `scripts/measured_flows_run.py` compares solver 0.7.0 with, fetched on 2027-01-01 by
`scripts/measured_flows_fetch.py`. Plan: `reports/runout/MEASURED_FLOWS_PLAN.md`. Every file has a
`status: fetched` row in `data/manifest.jsonl`; the row's `sha256` is of the committed file and
`params.fetched_sha256` is of the bytes the server sent.

| Path | Bytes | What | Provenance |
|---|---|---|---|
| `measured_flows/vosoughi_2021/levels_clear_water_dry_bed.csv` | 2 kB | Water level at 20 places and 15 times after a laboratory dam break on a dry bed: table 1 of Vosoughi, Nikoo, Rakhshandehroo and Gandomi, Mendeley Data, doi 10.17632/nc573y67tp.3, CC BY 4.0, copied out value for value | `real`, `source_document` |
| `measured_flows/vosoughi_2021/front_speed_dry_bed.csv` | 0.3 kB | Front speed over four stretches of 1 m, clear water: one row of table 2 of the data paper, doi 10.1016/j.dib.2021.107082, CC BY 4.0 | `real`, `source_document` |
| `measured_flows/usgs_flume_2016/<day>_thickness_100hz.csv` | 1.2 MB, 6 files | Six debris flows in the USGS flume, June 2016 (Iverson and Logan 2017, doi 10.5066/F7N58JKH, public domain): time, gate angle and flow thickness at five stations. **Reduced:** means of ten samples of the 1,000 Hz tables, from 2 s before the gate opens to 40 s after, and no other column. An empty field is a sensor that gave nothing | `real`, `source_document` |

Not here: the published files of the laboratory case and the flume's metadata go to `data/raw`,
because they carry people's email addresses. The six maps of the flume's deposits (PDF, 2.3 MB) go
there too: they are read by eye and no test needs them. **Malpasset's ground is not committed at all**: no
licence was found for it. Its ledger rows give the address and the sha256.

## The Teton Dam flood of 1976 (`data/fixtures/long_flood/`)

What `scripts/long_flood_run.py` compares solver 0.7.0 with, fetched on 2027-01-01 by
`scripts/long_flood_fetch.py`. Plan: `reports/runout/LONG_FLOOD_PLAN.md`. Every file has a
`status: fetched` row in `data/manifest.jsonl`. All of it is the work of U.S. Government agencies and
in the public domain.

| Path | Bytes | What | Provenance |
|---|---|---|---|
| `long_flood/teton_1976.json` | 10 kB | Arrivals, peaks, two gauge records, reservoir stages and 20 cross-sections, **copied out by hand** by an AI agent from page images of USGS Open-File Report 77-765, and one curve **read by eye** from plate 6 of HEC Research Document 5 | `real`, `source_document` |
| `long_flood/bed_60m.tif` | 0.8 MB | Ground of the corridor: the mean of the USGS 1 arc-second elevation over each 60 m cell, in cm above 1,300 m (NAVD 88, UTM zone 12 N). **Reduced**, and it is today's ground, not that of 1976 | `real`, `source_document` |
| `long_flood/survey_sections.json` | 3 kB | The edges of 42 sections of the Public Land Survey (Bureau of Land Management), by which the report says where its cross-sections lie | `real`, `source_document` |
