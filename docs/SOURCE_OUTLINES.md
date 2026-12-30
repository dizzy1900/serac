# Drawing the source outlines

You are asked to draw, on satellite images, the area that **broke away** at five sites. Your outlines are
where a landslide model will start. Its answers are then compared with what happened, so your lines
must not be influenced by any model.

**This page shows no model result, and no published area or volume, on purpose.**

## Who may draw

A person who has seen **no output of any runout model** for these events, from this project or from a paper.
Until you have sent your files:

- Do not open anything else of this project. Its front page (`README.md`), `RELEASE_STATUS.md`, `CLAUDE.md`, the pull
  requests, `reports/`, `data/` and the other pages in `docs/` say how far the model ran or how large an event was,
  or lead you to a page that does.
- Do not read papers or news about these events, and do not look at published maps of them.
- Do not ask how large the area should be. If your line looks surprising, leave it and say why.

If you have already seen something, say so before you start. It may not matter for every site.

## What to draw

Draw the edge of the ground or ice that **left its place**. Leave out where it slid, spread or stopped, and
slopes that were only dusted or scraped. Compare an image from before with one from after: the
outline is what is missing in the second one.

There are seven outlines, because Aru and Flat Creek each had two events.

| Event id (use as file name) | Date | Start looking near (N, E) | What broke away |
|---|---|---|---|
| `piz-cengalo-bondo-2017` | 23 Aug 2017 | 46.294, 9.602 | rock on the north-east face of Piz Cengalo, Switzerland |
| `kolka-karmadon-2002` | 20 Sep 2002 | 42.735, 44.44 | **the part of Kolka glacier that left its bed**, Russia. Not the rock and ice that fell onto it from the wall above |
| `aru-co-2016-07` | 17 Jul 2016 | 34.019, 82.249 | the lower part of the northern glacier, Tibet |
| `aru-co-2016-09` | 21 Sep 2016 | 34.000, 82.265 | the lower part of the next glacier south. Used only for a trial run |
| `flat-creek-2013` | 5 Aug 2013 | 61.638, -141.559 | the glacier tongue at the head of Flat Creek, Alaska |
| `flat-creek-2015` | 30 Jul 2015 | 61.634, -141.562 | the same glacier, second event. Draw only what left in 2015 |
| `langtang-lhende-2026` | 26 Aug 2026 | 28.271 to 28.29, 85.515 | rock and the ice on it, north face of Langtang Lirung, Nepal |

The points only show you where to look. They are not on the edge, and may lie outside it.

## Which images

Use open Sentinel-2 (10 m) or Landsat (30 m) images. An AI agent looked at small previews of those below, only
to see whether cloud, snow or shadow hides the place. You may use others of the same two kinds. Write down
every image you used.

| Event | Before | After | Watch out for |
|---|---|---|---|
| Bondo | `S2A_MSIL2A_20170716T102021_R065_T32TNS_20210210T094821` | `S2B_MSIL2A_20170830T102019_R065_T32TNS_20210201T151858`, `S2A_MSIL2A_20180701T102021_R065_T32TNS_20201011T104303` | The steep face is in shadow: brighten the dark parts. By 2018 more rock may have fallen |
| Kolka | `LE07_L2SP_170030_20020819_02_T1` | `LE07_L2SP_170030_20021006_02_T1` | Debris covers the glacier, so ice looks like rock. New snow and shadow in October |
| Aru, July | `LC08_L2SP_144037_20160624_02_T1` | `S2A_MSIL2A_20160721T051652_R062_T44SPC_20210212T063423` | Snow on the upper glacier |
| Aru, September | `S2A_MSIL2A_20160721T051652_R062_T44SPC_20210212T063423` | `S2A_MSIL2A_20161009T051722_R062_T44SPC_20210213T085454`, `LC08_L2SP_144036_20161014_02_T1` | Snow and some cloud after the event. The edge may be unclear |
| Flat Creek 2013 | `LC08_L2SP_064017_20130802_02_T1` | `LC08_L2SP_063017_20130811_02_T1` | Pixels of 30 m on a small glacier |
| Flat Creek 2015 | `LC08_L2SP_064017_20140821_02_T1` | `LC08_L2SP_064017_20150808_02_T1` | The gap left in 2013 is already there before |
| Langtang | `S2C_MSIL2A_20251112T045051_R076_T45RUM_20251112T083114` | `S2B_MSIL2A_20261003T044659_R076_T45RUM_20261003T085523`, `S2C_MSIL2A_20261021T045831_R119_T45RUM_20261021T094504` | Deep shadow and fresh snow on the face |

All of them are free and need no account at Microsoft's Planetary Computer. Put the name at the end of one of these:

- `https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a/items/` for names that start with `S2`
- `https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/` for names that start with `L`

The page that opens lists the files. In QGIS (free), load the red, green, blue and near-infrared bands: `B04`, `B03`,
`B02` and `B08` for Sentinel-2; `red`, `green`, `blue` and `nir08` for Landsat. A link opened
directly is refused. Put `https://planetarycomputer.microsoft.com/api/sas/v1/sign?href=` in front of it: the page that opens
gives a link that works for a short time. If that is too fiddly, ask for the files, or get the same image by its date from
the Copernicus Browser (Sentinel-2) or USGS EarthExplorer (Landsat), which need a free account.

Do not use Google Earth or other commercial images: their terms may not allow us to publish what is traced from them.

## Rules for the line

1. Draw at a scale of about 1:10,000 (Sentinel-2) or 1:25,000 (Landsat).
2. Before drawing, check that a ridge or rock which did not move lies in the same place in both images. If it is
   more than two pixels off, choose another pair or tell us.
3. Where the edge is hidden, draw your best guess and describe that stretch in `unclear`. Do not leave a gap.
4. If you cannot see the source well enough to draw it at all, say so and send no line. That is a useful answer.
5. Finish and send a site before you look up anything about it. Do not change a line afterwards.

## What to send

One file for each event, named `<event id>.geojson`:

- GeoJSON in longitude and latitude (EPSG:4326, the QGIS default for GeoJSON).
- Exactly one feature: one closed `Polygon`, without holes and without crossing itself.
- These properties:

| Property | Content |
|---|---|
| `event_id` | from the table above |
| `drawn_by` | your name or initials, as you want them to be public |
| `drawn_utc` | date and time you finished |
| `images_before`, `images_after` | names of every image you used |
| `unclear` | which stretches are guesses, and why; or `none` |
| `seen_model_output` | `no`, or what you saw |
| `seen_published_figures` | `no`, or what you saw |
| `licence` | `CC-BY-4.0`, if you agree to publish the line under it |

Send the files to the project's owner. The repository is public, so names and notes will be visible.
Someone else checks the format, records the hash of each file and adds it to the event packs. They may
not move your line.
