Scene rule, written 2026-12-24T22:29:49Z before any image of any site was opened (only STAC metadata listings had been read).

1. Archives: Sentinel-2 L2A and Landsat Collection 2 Level-2 (TM/ETM+/OLI) as served by one open STAC catalogue, read as windows.
2. Candidates are walked in time order away from the event date: backwards for "before", forwards for "after". The first usable one in each direction is the rule scene. No later, prettier scene replaces it.
3. Usable = the runout zone (source to toe) is free of cloud and cloud shadow and not snow-covered, and (Landsat 7 after May 2003) no SLC-off gap crosses the deposit margin. A scene acquired on the event day is usable for "before" only if the clock time of the event is sourced and later than the acquisition, or the image itself shows the valley undisturbed; for "after" only if it shows the deposit.
4. Every rejected candidate is logged with the reason.
5. If the rule scene is 30 m Landsat and a 10 m Sentinel-2 scene on the same side of the event is usable within a few days, the Sentinel-2 scene is logged as auxiliary. It may sharpen the position of a line only where the two scenes show no change between them; the rule scene decides what is inside.
6. The boundary is what changed between the before and after rule scenes. Sections are marked clear or unclear; unclear sections get an inner and an outer line.
7. Areas in the local WGS84 UTM zone.
