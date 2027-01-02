# Plan: solver 0.7.0 against a measured flood as long as the corridor

1 January 2027. Written by an AI agent (Claude) **before any run of the solver on this ground**, and
committed and pushed before the program that runs it exists. No person has reviewed it.
Solver: `serac-swe-voellmy` v0.7.0, as it ships. It is **NOT r.avaflow**. The stored ensemble is
from solver v0.2.0 and plays no part here.

> Nothing here runs on the Langtang corridor or on an event of the hindcast benchmark, and no
> Langtang arrival or reach is read or written. `solver.py`, `solver_kernel.py`, `params.py`, every
> bound, default and registered plan stay as they are. Nothing here can show that the solver is
> validated, whatever comes out. **No number of the model is adjusted to a measured arrival.**

## 1. The question

The longest measured path so far was 12 km (`MEASURED_FLOWS.md`, gap 312). serac works at about
100 km. Does an error of arrival grow, shrink or change sign over such a length?

## 2. The flood, and why this one

Teton Dam, Idaho, failed on 5 June 1976 at 11:57. About 240,000 acre-feet (296 million m³) ran
down 8 km of canyon, over a plain up to 10 km wide, and then down the Snake River. The Geological
Survey printed a time of arrival at ten places over 250 km, two gauge records through the flood,
five peak discharges, the stages of the reservoir as it emptied, and high-water marks at 25
surveyed cross-sections (Ray and Kjelstrom 1978, Open-File Report 77-765, read in this session).

St. Francis Dam, California, 1928 (about 87 km to the sea) was looked at too. I found no agency
table of its arrival times in the search, and its flood is shorter. Teton stays.

## 3. What I have already seen

**I have seen every measured arrival and peak**, because they stand in the report that had to be
read for the rest. I have also seen what other programs gave for the first 50 km: HEC's own model
of 1977 and the GeoClaw and HEC-RAS runs of arXiv 2206.00766. I have seen no model result below
50 km. So nothing below is blind. What protects the comparison is that every number that goes into
a run is fixed here, with its source, before the first run.

## 4. What was measured, and how well

| Place | Miles by the report | Arrival, 5 or 6 June | Hours after 11:57 | Error I allow | Why |
|---|---|---|---|---|---|
| Teton Canyon | 2.5 | 12:05, "estimated" | 0.13 | 0.1 h | printed to 5 minutes |
| Town of Teton (a line over the plain) | 8.8 | 12:30, "estimated" | 0.55 | 0.25 h | printed to the half hour |
| Sugar City | 12.3 | 13:00, "estimated" | 1.05 | 0.5 h | a later summary says "about 1:30" |
| Rexburg | 15.3 | 13:40, "estimated" | 1.72 | 0.85 h | the Bureau of Reclamation says 14:30 |
| Henrys Fork near Rexburg | 22.6 | 15:30 | 3.55 | 0.5 h | printed to the half hour |
| Menan Bridge | 30.6 | 18:00 | 6.05 | 0.5 h | the same |
| Roberts | 43.1 | 21:00 | 9.05 | 1.0 h | Reclamation: flooded in the "early morning hours" of the 6th |
| Idaho Falls, U.S. 91 bridge | 63.0 | 01:00 | 13.05 | 0.5 h | printed to the hour |
| Snake River near Shelley | 71.2 | 02:00 | 14.05 | 0.5 h | gauge, read every 45 to 135 minutes |
| Snake River near Blackfoot | 112.1 | 10:00 | 22.05 | 0.5 h | gauge, read every 60 to 180 minutes |
| American Falls Reservoir | 155.9 | 00:30 on the 7th | 36.55 | **not compared** | the gauge stands in a full lake 30 km long, which is not in the ground data |

- **These are times of the leading edge, not of the peak.** The peak passed Shelley 21 hours after
  the first rise, and Blackfoot 35 hours after.
- **The clock.** The report names no time zone. Its table and its gauge records agree with each
  other. Idaho kept daylight time; if the two recorders ran on standard time and nobody corrected
  it, Shelley and Blackfoot were reached one hour later than printed. That cannot be settled from
  the report, and it is not in the error I allow.
- **The two gauges give more than one number.** From the record (table 3), by straight lines between
  the readings, the river had risen by 0.1 m at 13.9 h and by 0.5 m at 15.9 h near Shelley, and at
  22.5 and 25.2 h near Blackfoot. Those are compared with the same rise in the model.
- **Distances.** The report's table 1 and its cross-sections disagree by 7 miles at the same gauge
  near Shelley (71.2 and 64.2). Places are compared by where they are, never by a distance; the
  miles are only labels and the axis of "how the error grows".
- Peak discharge, by indirect measurement or rating: 2.3 and 1.06 million ft³/s (canyon, Teton),
  90,500, 67,300 and 53,500 (above Idaho Falls, Shelley, Blackfoot).

## 5. What goes in

### 5.1 Ground
USGS 3D Elevation Program, 1 arc-second, public domain, two tiles, 95 MB. Each 60 m cell holds the
mean height; 120 m cells are means of four of those. The corridor is drawn by hand, wide of the
flooded area; its edge is a closed wall, except the south-western end, which lets water out. The
bed is committed (0.8 MB).

- **It is today's ground.** The flood scoured and filled it, and fifty years of farming, roads,
  levees and canals came after. A check made before this plan: along ten of the surveyed
  cross-sections the median height of 1976 and of today differ by 1 to 7 feet once the datum is
  shifted by 1.0 to 1.1 m (the report uses the datum of 1929, the tiles NAVD 88; the shift is from
  NOAA's converter).
- **The river bed is not in it.** The tiles show the water surface of the day they were flown. So
  the channel is too shallow by the depth of that water.
- **Levees and canal banks are narrower than a cell,** so a mean lowers them. The real ones were
  overtopped or broke; the sandbag levees in Idaho Falls held. None of that is modelled.
- **Closed basins.** serac fills its own corridor so that every cell drains to the outlet
  (`priority_flood_fill`), and I do the same. It matters here: Market Lake beside Roberts holds
  167 million m³ below its rim, more than half the flood. One run leaves the ground as it is.

### 5.2 Inflow
Water is added by `serac.models.runout.inflow` in the canyon just below the dam, without speed.
The sources contradict each other. The indirect measurement gives a peak of 2.3 million ft³/s
"probably" between 12:30 and 13:30. The reservoir stages give 131,000 acre-feet by 14:00 and at
most about 1.8 million ft³/s near 13:55 (HEC 1977, plate 6). Both cannot be right. So three:

| Name | Shape | Peak |
|---|---|---|
| **middle** | straight rise from 11:57, then an exponential fall to 20:00 | 2.3 million ft³/s at 13:00 |
| early | the same | 2.3 million ft³/s at 12:30 |
| record | HEC's curve from the observed stages, read off the plate | 1.8 million ft³/s at 13:55 |

Each carries 240,000 acre-feet.

### 5.3 Friction
The report prints Manning's n for each cross-section, as the survey estimated it from the look of
the ground: 0.030 to 0.047, median 0.035 on the 20 sections of the path. It names no use of arrival
times in them. The solver has no Manning law; its `xi` equals one at a single depth,
`xi = h^(1/3) / n²`. One value holds for the whole path.

| Name | n | depth | xi, m/s² |
|---|---|---|---|
| **middle** | 0.035 | 3 m (the plain) | 1,177 |
| rough | 0.047 | 1.5 m | 518 |
| smooth | 0.030 | 6 m (the river in flood) | 2,019 |

The depths are my choice. In the canyon, 15 to 23 m deep, the middle value is rougher than the
report's n there by a factor of about 2 in `xi`, so 1.4 in speed. `mu` is 1e-6, because the
parameter model refuses zero. No entrainment.

### 5.4 The river
The Snake carried 11,700 ft³/s before the flood. serac's corridor runs start on dry ground, and so
does the middle run here. A wave on a flowing river runs ahead of one that has to wet its bed, so
one variant, **river**, first runs 3,460 ft³/s into Henrys Fork and 8,240 ft³/s into the Snake above
their confluence (11,700 together) for 72 hours, and starts the flood on that. Because the ground
already shows a water surface, this river stands too high.

### 5.5 Cells and runs

| Cells | Runs | Hours of flow |
|---|---|---|
| 120 m | middle; rough; smooth; early; record; unfilled; river | 60 |
| 60 m | middle; rough; smooth; river | 40 |

If time is left: 60 m with the record inflow. The dry depth is 0.02 m and the CFL number 0.45, the
defaults. A trial on a made-up plain cost about 2.4 µs of processor time per wet cell and step. That makes
about 20 minutes for a run at 120 m and 2 to 3 hours at 60 m: 14 core-hours in all. 30 m would
cost 20 or more for one run and is out of reach.

## 6. What counts as an arrival, and as agreement

- **Arrival:** the first time that the water at a place has risen by **0.1 m** above what lay there at
  the start; beside it the same with **0.5 m**. A place is a patch: 200 m about a point at a bridge, a
  gauge or the canyon floor, 800 m about the centre of a town, and for the town of Teton a strip
  through the three sections that the report names. The leading edge is the first cell of the patch.
  The median over the cells that get wet is given beside it, and for the deepest cell as well.
- **Agreement: the model's time lies within the error of section 4, early or late alike.** No
  interval up to the peak is used: that rule accepted nearly any early run at Malpasset
  (`MEASURED_FLOWS.md`, section 10). Beside it the plain error in hours and per cent, at every
  place in every run. A place that is not reached is "not reached", never left out.
- **How the error grows:** in hours and per cent against the report's miles, and reach by reach: the
  time that the front takes from one place to the next, model against measurement. An early error
  upstream and a late one downstream cancel in the total and show in the reaches.
- **High water:** the median of the model's highest level along a surveyed cross-section against the
  mean of its two marks, in metres, for the 19 sections that could be placed. Section 12 could not.
  No verdict is given on them: a mark at the edge and a median over the section are not the same thing.
- **Cells:** each size is judged by its own runs, and no coarse run is excused by a fine one.

## 7. Predictions

| | Prediction | Wrong if |
|---|---|---|
| L1 | In the canyon the middle run is 0 to 0.1 h late | outside |
| L2 | At Rexburg it is within 0.5 h of 13:40 | outside |
| L3 | From Menan Bridge on, the middle run is late, and later in hours at each place | early anywhere, or not growing |
| L4 | At Shelley it is 20 to 60 % late, at Blackfoot 30 to 80 % | outside |
| L5 | The run on a flowing river is within 25 % at Shelley and Blackfoot | outside |
| L6 | The bracket of friction moves the arrival at Blackfoot by at least 30 points | less |
| L7 | The bracket of inflow moves the arrival at Teton by more than 30 points and at Shelley by less than 10 | otherwise |
| L8 | 120 m is later than 60 m at Shelley by more than 10 % | otherwise |
| L9 | On ground that is not filled the front comes later at Idaho Falls by more than 20 % | less |
| L10 | The model's peak at Shelley is too large by 10 to 60 %, since no water is lost to fields and canals | outside |
| L11 | High water on the plain is within 1 m at more than half of the sections | fewer |

## 8. What this cannot show

It is water with almost no steep ground, on a plain and in a broad river. It says nothing about
rock, ice, melt, entrainment, a dam that forms, or a gorge. Errors of ground, inflow and friction
cannot be told apart from errors of the equations, except where a bracket is narrower than the
error.

## 9. Sources read in this session

- Ray and Kjelstrom (1978), USGS Open-File Report 77-765, with plates 1 and 2.
- Gundlach and Thomas (1977), HEC Research Document 5.
- Land (1980), USGS Water-Resources Investigations 80-44.
- Bureau of Reclamation, display panel "Flood travel time" and fact sheet on Teton Dam.
- damfailures.org, "The Teton Dam Failure", table 2 (a summary of the first).
- arXiv 2206.00766 (GeoClaw and HEC-RAS for the first 54 km).
- USGS site service for the places and datums of the gauges; the Geographic Names Information System
  for the towns; the Bureau of Land Management's survey grid for the cross-sections; NOAA's NCAT for
  the datum.
