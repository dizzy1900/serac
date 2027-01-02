# Elevation data finer than 30 m over the Langtang corridor: what was found

Searched on 1 January 2027 by two AI agents that did not see each other's work, one on satellite
stereo and data published with papers, one on national, hydropower, lidar and drone surveys and data
portals. A third AI agent (the author of the plan) wrote this list from their reports and checked the
points marked "checked again". **No person has reviewed it.** No account was made and no login used.
Nothing about the event of 26 August 2026 was opened; section 4 says what was left closed for that
reason.

"Rules" are U1 to U6 of `PLAN.md` section 3: before the event, independent of the four 30 m
sources, not filled from them, height reference stated, licence read at the source, open without an
account. Places along the river are in km from the top of the committed river line, found by laying
each source's stated outline on that line; an outline says where a source could have data, not
where it has.

A DOI is printed only where its record was resolved in this session through DataCite or Crossref
and the title matched.

## 1. In short

| | |
|---|---|
| Covers the whole corridor, independent, 8 m | **one family**: NASA's High Mountain Asia stereo models, 2002 to 2016. **Needs an account.** No copy of the originals is open anywhere that was tried |
| Open without an account and covers the corridor | **one product**, NepalDTM v2.1, made from those same strips. **Not used**: it fails U1 as written (below), and whether to admit it is the owner's choice |
| Open, independent, but small | four ground-based lidar scans of 2015 to 2016. One lies over a judged stretch of the river (km 45.7 to 49.9). **Not fetched**: it is 427 MB, more than this run had left to write, and one witness gives no verdict |
| Everything else | needs an account or a purchase, lies in the side valley, is not elevation, or is made from one of the four |

## 2. Candidates that touch the corridor

| # | Source | What was measured, and when | Cell | Where on the river | Height reference | Gaps | Licence, as read at its source | Size | Login | By the rules |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **High Mountain Asia 8 m mosaic** (NSIDC, `HMA_DEM8m_MOS` v1), DOI 10.5067/KXOVQ9L172S2 | Weighted mean of stereo models from DigitalGlobe satellites (WorldView-1/2/3, GeoEye-1, QuickBird-2). Catalogue span 2002-01-28 to 2016-11-24; no date per cell | 8 m | tile-675: the whole river line. tile-676: the source mountain | WGS84 ellipsoid (user guide) | not filled: "no interpolation or filling" (user guide) | "available to use provided that you cite the data … and follow the DigitalGlobe copyright and NGA NextView license guidance" (NASA catalogue record) | 348 + 337 MB | **yes**: the data address answers with a redirect to NASA's login page (checked again) | passes U1 to U5; fails U6. Prepared (`docs/BED_EVIDENCE.md`) |
| 2 | **High Mountain Asia 8 m along-track strips** (`HMA_DEM8m_AT` v1), DOI 10.5067/GSACB044M4PK | One stereo pair each, same satellites. 53 strips over the corridor's box, 2002-01-28 to 2016-11-06, most 2014 to 2016; 27 touch the river line | 8 m | together the whole river line (outlines) | WGS84 ellipsoid | not filled | as 1 | 2.1 GB, 4 to 85 MB each | **yes** | as 1. The only source with dated, separate witnesses |
| 3 | **High Mountain Asia 8 m cross-track strips** (`HMA_DEM8m_CT` v1), DOI 10.5067/0MCWJJH5ABYO | Pairs of pictures from different passes. 3 strips over the box, May 2015; 2 touch the river line | 8 m | Syabrubesi to the border, by outline | WGS84 ellipsoid | not filled | as 1 | 15 MB | **yes** | as 1. The guide warns of more bias and tilt |
| 4 | **NepalDTM v2.1** (one author; Zenodo record issued 2026-11-23, DOI 10.5281/zenodo.24327133; described in a preprint, DOI 10.31223/X5B23B, posted 2026-11-18, not peer-reviewed) | All 512 strips of 2 and 3 over Nepal, each shifted and tilted by a plane fitted to ICESat-2 photons and to the other strips, then the median per cell. A surface model, a bare-earth model and a layer that says which cells are stereo and which are fill | 8 m | all of Nepal; five tiles cover the box | EGM2008 | **filled with GLO-30**, shifted to fit; the fill is marked cell by cell. A stereo cell more than 40 m from GLO-30 is dropped unless two strips agree (preprint, section 3.2) | "The NepalDTM tiles are CC BY 4.0 … Input datasets keep their own licences" (DataCite record, checked again) | about 45 MB a tile for the three layers | none | **not used.** U1: the strips are from 2002 to 2016, but neither the record nor the preprint gives the dates of the laser photons that set each strip's plane (checked again, by searching the preprint for them), and the product was made after the event. U2/U3: where GLO-30 is wrong by more than 40 m, which is the case at the false walls, a cell seen by one strip only is replaced by GLO-30; the fill is marked, so U3 holds in the letter. See section 3 |
| 5 | **Ground-based lidar after the 2015 earthquake** (OpenTopography, DOI 10.5069/G9JQ0Z7V) | Static laser scanner, nine scans tied to surveyed points, July 2015 to May 2016, no day per file. Four lie on the corridor: | points, 0.1 to 9 per m² | Trishuli gorge: km 45.7 to 49.9. Betrawati: km 55.0 to 56.0. Syabrubesi 1: a slope 90 m from the river at km 31.4. Syabrubesi 2: a slope 750 m from the river | WGS84 ellipsoid | scan shadows, not filled; the gorge scan has wrong points (its lowest is 1,374 m below sea level) | page: "Use License: CC0 1.0", and CC0 in the DataCite record (checked again); the survey report inside the dataset says "Use License: Not Provided" | 427, 276, 111 and 126 MB | none | passes U1 to U6. **Not fetched.** By its outline the gorge scan lies over one stretch where the two beds differ (km 48.2 to 48.4, by 16 m) and over six cuts of `lower-of-two` and two of `patch-breach`; no barrier and no deciding place. The Betrawati scan begins 40 m below the last cut near it. The gorge scan is 427 MB, and this run may write 500 MB in all and had written about 165 MB. It is one witness without a day, so by section 7 of the plan it could give no verdict; and the plan has no rule for reading a cloud of points with wrong points in it. Left as a gap. **Later that day all four were fetched and refused by their own rule** ([results, section 14](RESULTS.md)). The outline says too much: within 90 m of the river the gorge scan has heights at about km 47.3 to 48.1 only. It lies over seven cuts of `lower-of-two`, not six |
| 6 | **Survey Department of Nepal, contour lines** (National Geoportal, layer `eleva_ln`) | Contours, 20 m apart at Trishuli Bazar, 40 m apart from Dhunche to the border (measured on the service). How and when they were made is not stated | lines | the whole Nepali part | not stated | none between the lines: no river level | not stated. The service says fees "NONE"; the department's price list sells contours by the sheet | small | none to the map service | fails U1, U4 and U5. At 40 m apart they say less about a gorge floor than a 30 m model does |
| 7 | **Pléiades Glacier Observatory**, site "Langtang_ASE" (CNES / LEGOS; data DOI 10.25577/313a-a978; paper DOI 10.5194/tc-18-5551-2024) | Pléiades stereo, 2017-10-22 and 2022-10-16 for the western strip | 2 m and 20 m | km 1.5 to 4.9 by the strip's outline: the source mountain and the top of the Lhende Khola. Ends above the first barrier (km 5.7) | not stated on the pages read; shifted to fit GLO-30 | not stated | CC BY-NC 4.0 (non-commercial) | not read | **yes**: registration with an institutional address and a check by hand | fails U6; U4 open. No barrier in reach |
| 8 | **EarthDEM 2 m** (Polar Geospatial Center) | WorldView / GeoEye stereo, 2009 onwards; six mosaic tiles over the box by the public index | 2 m | the whole corridor, by the index | not read | not read | "Current licensing restrictions limit the release of non-polar DEMs derived from Maxar imagery to federal employees/contractors and federally-funded researchers" | not read | **not open at all** to this project | fails U5 and U6 |
| 9 | **Melamchi Valley Pléiades models** (OpenTopography, DOI 10.5069/G9R78CFK), scene P01 of November 2014 | Pléiades stereo; the pictures were laid on AW3D30 before matching | 1 m | the outline touches the river line only at km 0.1; the rest is the Langtang side valley and the south side of the source mountain | UTM 45N; reference not read | not filled | CC BY 4.0 | 433 MB | none | no judged place; not fetched |

## 3. NepalDTM v2.1: why it is listed as the only open product and still not used

It is the one thing found that is open, 8 m, and along the river mostly made from stereo (a search
agent read 68 to 100 % stereo within about 1 km of eight places on the river, from a coarse overview
of the layer that marks the fill; indicative only). Three things stand against reading it under the
plan as the plan was written before it was found:

1. **The date rule (U1).** "Every measurement in it was taken before 26 August 2026 … A product
   with no stated acquisition date is not used." The stereo is old enough. The laser photons that
   place each strip are undated in the record and in the preprint, and the product is from
   November 2026. A plane per strip, fitted over the whole country, would hardly move with a few
   late photons. But this run may use no observation of the event, and it cannot show that there is
   none in the fit.
2. **It leans on GLO-30 exactly where the question is.** A stereo cell that differs from GLO-30 by
   more than 40 m survives only if two strips agree; otherwise it becomes GLO-30. The false walls
   are places where GLO-30 may be wrong by that much. So "no stereo here" in this product is partly
   GLO-30's own doing.
3. **It is one undated composite.** By section 7 of the plan a composite is one witness without a
   day, and one witness gives no verdict. Read by the plan it could not have decided a place; it
   could only have shown readings "for information".

The agent that wrote this did not loosen the rule after finding the product. **Whether to admit it
is the owner's choice** (`docs/BED_EVIDENCE.md`). Its validation used a 2 m composite at Langtang
that is published inside a record about the event; that record was not opened.

Related and useless: NepalDTM v1.1 (superseded; it dropped stereo that disagreed with GLO-30) and
"NepalDTM-G" at 1 m, whose record says "It is generated, not measured".

## 4. Seen in listings and not opened

Data-registry searches returned records whose titles name the event of 26 August 2026. Several
titles describe elevation models of the source area from before the event: Pléiades models of 2019
and 2022, a composite of EarthDEM strips, and a composite of High Mountain Asia 8 m and 2 m
WorldView models of 2012 to 2016. **None was opened**, because the record around each is about the
event; so their licence, coverage and size are not known, and no DOI is printed. By their titles
they concern the source area, not the gorge. A person who may read records about the event can
decide whether they are worth opening.

## 5. Found and of no use here

| Source | Why not |
|---|---|
| Mirrors of the High Mountain Asia models without login: OpenTopography, the Earth Engine community catalogue, Planetary Computer, the AWS open-data registry, the Polar Geospatial Center's public server, NSIDC's old server | none holds them. Zenodo's own search answered with an error all session; the registry search that replaced it found no copy |
| High Mountain Asia 2 m models of debris-covered glaciers (NSIDC, DOI 10.5067/DARPX4AR2OYO) | Lirung and Langtang glaciers, side valley; needs an account |
| Models of the 2015 earthquake by Ohio State / Polar Geospatial Center (8 m) | the pages are gone (410, 404, a name that no longer resolves). Followed by EarthDEM, row 8 |
| Drone models of Langtang village, October 2015 (Zenodo, DOI 10.5281/zenodo.12799007), 0.5 m, CC BY 4.0 | side valley |
| Yala Glacier models of 1981, 2007 and 2015 (Zenodo, DOI 10.5281/zenodo.7412757), CC BY 4.0 | side valley |
| Drone data of Lirung and Langtang glaciers, 2013 to 2018 (Zenodo, DOI 10.5281/zenodo.3824263) | "Restricted Access"; side valley |
| Lirung drone model of 2013 (ICIMOD data service) | glacier tongue in the side valley; needs registration |
| Contours of central Nepal from the 1950 one-inch map, 500 ft apart (ICIMOD) | far coarser than 30 m; non-commercial, registration |
| ICIMOD data service as a whole | no elevation record for Rasuwa, Nuwakot or the Trishuli basin |
| Nepal's national lidar programme (Survey Department; described in DOI 10.3126/njg.v20i1.39481) | its tiles end at 84.46° E, west of the corridor; sold by the km² |
| Survey Department orthophotos 1:10,000 | pictures, no elevation; sold |
| SPOT 6/7 models of the Langtang valley, 2014 and 2015, and the 1974 to 2015 models of the upper Langtang catchment, both used in papers | no deposit found; side valley |
| Landslide maps of Rasuwa, and fault-scarp drone models north of the border | no elevation model of the corridor |
| OpenAerialMap: 114 records in the box | all pictures. Two drone mosaics of a hydropower engineering company (Rasuwagadhi to Timure; Simle to Betrawati) state acquisition in September 2025 and imply surface models that are not published |
| Hydropower, road and railway surveys (Upper Trishuli-1, Upper Trishuli 3B, Rasuwagadhi, the Kerung to Kathmandu railway) | no survey, long profile or cross-section is published as data. A river profile exists as a figure in a basin assessment; a figure is not data |
| Surveyed river cross-sections or soundings of the Trishuli | none found |
| Copernicus 10 m (EEA-10) | Europe only |
| TanDEM-X 12 m and 30 m (DLR) | the same radar data as GLO-30; by science proposal |
| AW3D at 2.5 and 5 m | commercial; AW3D30 is made from it |
| FABDEM, GEDTM30, NASADEM, SRTM, GLO-90 and other global grids on OpenTopography | made from the four, or not finer |
| GEDI gridded product | about 1 km cells |
| ASTER stereo time series | same sensor as ASTER GDEM; not checked this session |
| Data centre of the Tibetan Plateau (for the Gyirong side) | its catalogue could not be searched by the agents' tools. **Not a true negative** |
| PANGAEA, Figshare, the World Bank's energy data portal, a post-earthquake slope data set (other valley) | nothing on the corridor |

## 6. Not searched

Single searches for Sanjen, Chilime, Mailung and Devighat hydropower, the Galchhi to Rasuwagadhi
road and the dry port at Rasuwagadhi; the Survey Department's topographic page; two papers on the
2015 earthquake's landslides by name. Zenodo's own search was down all session.
