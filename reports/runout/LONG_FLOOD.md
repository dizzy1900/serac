# Solver 0.7.0 against a measured flood as long as the corridor

Written by an AI agent (Claude), 1 and 2 January 2027. No person has reviewed it. Solver:
`serac-swe-voellmy` v0.7.0, as it ships. It is **NOT r.avaflow**. The stored ensemble is from solver
v0.2.0 and plays no part here. Plan, pushed before the program that runs the flood existed:
`LONG_FLOOD_PLAN.md`. Every table is made by `scripts/long_flood_tables.py` from the records in
`long_flood/`; all of them together are in `LONG_FLOOD_TABLES.md`.

> **Nothing here shows that the solver is validated.** It is one flood of water on a broad plain. No
> number of the model was adjusted to a measured arrival. I had seen the measured arrivals before I
> chose the inputs. No Langtang arrival or reach was read or computed.

## 1. In plain words

- **The error of the arrival did not stay the same over the distance, neither in size nor in sign.**
  In the middle run (60 m cells) the front was 0.4 h late after 9 miles, which is 78 %; 0.4 h early
  after 31 miles (7 %); and 7.0 h late after 112 miles (32 %). Whoever had checked only the first 20 km
  would have learnt little about the last 100.
- **What the river bed holds at the start moves the arrival by about three hours.** serac's runs
  start on dry ground. With the Snake River already flowing, the front came 0.2 h late near Shelley
  instead of 2.8 h (120 m cells), and 0.4 h instead of 3.6 h (60 m). Near Blackfoot a rise of 0.5 m came
  0.4 h early instead of 2.2 h late (120 m), and 0.8 h late instead of 3.9 h (60 m). Upstream, at Menan
  Bridge, Roberts and Idaho Falls, the same runs were about 1 h early.
- **One number of the plan's rule is not an arrival of the flood.** On 60 m cells with a flowing river
  the water near Blackfoot had risen by 0.1 m at 13.8 h, before the flood was at Shelley. That was the
  model's own river, which was still filling. It is marked † and explained in section 5.
- **Friction that nobody measured on the spot moves the last arrival by 15 hours.** Over the range of
  the survey's own estimates it was 0.6 to 15.3 h late near Blackfoot.
- **The peak is wrong in a way that the front does not show.** The model's largest discharge passed
  Shelley 14 h and Blackfoot 24 h before the measured one, and was 1.8 to 1.9 times too large (120 m cells).
- **Smaller cells did not settle it.** 60 m cells were later than 120 m cells everywhere, by 1.7 h
  near Blackfoot, and farther from the measurement there.
- No run was inside the error of the measurement at more than 5 of the 10 places.

## 2. What was compared

Teton Dam in Idaho failed on 5 June 1976 at 11:57. The reservoir's 296 million m³ ran through 8 km
of canyon, over a plain up to 10 km wide and down the Snake River. The Geological Survey printed
when the leading edge reached ten places (Ray and Kjelstrom 1978, Open-File Report 77-765). The last
of them, the gauge near Blackfoot, is 112 miles (180 km) from the dam by that report. That counts every
bend of the river: straight lines from place to place add up to 138 km (section 11).

The first four times are marked "estimated" there. The report gives no error for any; the ones used
here are mine and were set before the runs (plan, section 4). The eleventh time, at American Falls
Reservoir, is **not compared**: the gauge stands in a full lake that the ground data do not show.

## 3. The runs

<!-- table:runs -->
| Run | xi, m/s² | Peak let in, m³/s | Hours | Steps | Minutes of computing | Let in, million m³ | Left by the outlet | Lost or gained (relative) | Flooded, km² | Wet at the closed edge, km² |
|---|---|---|---|---|---|---|---|---|---|---|
| middle, 120 m | 1177 | 65,129 | 60 | 38,598 | 52 | 296.0 | 208.2 | -6e-16 | 636.7 | 0.37 |
| rough, 120 m | 518 | 65,129 | 60 | 38,129 | 78 | 296.0 | 133.5 | 1e-15 | 647.8 | 0.37 |
| smooth, 120 m | 2019 | 65,129 | 60 | 38,655 | 73 | 296.0 | 234.8 | -1e-15 | 632.3 | 0.37 |
| early, 120 m | 1177 | 65,129 | 60 | 38,670 | 85 | 296.0 | 207.7 | -3e-15 | 630.5 | 0.37 |
| record, 120 m | 1177 | 50,366 | 60 | 39,146 | 83 | 296.0 | 204.6 | -2e-15 | 627.2 | 0.37 |
| unfilled, 120 m | 1177 | 65,129 | 60 | 43,816 | 79 | 296.0 | 141.5 | -1e-15 | 609.5 | 0.14 |
| river, 120 m | 1177 | 65,129 | 60 | 39,842 | 114 | 367.6 | 301.9 | 1e-15 | 647.8 | 0.39 |
| middle, 60 m | 1177 | 65,129 | 34 | 53,367 | 288 | 296.0 | 26.3 | 0e+00 | 626.1 | 0.14 |
| river, 60 m | 1177 | 65,129 | 28 | 45,479 | 292 | 329.4 | 32.9 | 4e-16 | 636.6 | 0.13 |
<!-- /table -->

`middle` has the friction n = 0.035 at 3 m and the inflow with its peak at 13:00. `rough` and
`smooth` change the friction only, `early` and `record` the inflow only. `unfilled` leaves the closed
hollows in the ground. `river` starts on a river that already flows. Mass is kept to rounding in all.

## 4. Arrivals

Model less measurement. Italics: outside the error allowed, early or late. †: comes before the place
upstream, so it is not the flood (section 5).

<!-- table:arrivals_120 -->
| Place | Miles | Measured, h | Error allowed | middle | rough | smooth | early | record | unfilled | river |
|---|---|---|---|---|---|---|---|---|---|---|
| Teton Canyon | 2.5 | 0.13 | 0.1 h | +0.08 h, +61 % | *+0.10 h, +78 %* | +0.07 h, +52 % | +0.05 h, +36 % | *+0.12 h, +94 %* | *+0.13 h, +95 %* | +0.08 h, +61 % |
| Town of Teton | 8.8 | 0.55 | 0.25 h | *+0.41 h, +74 %* | *+0.59 h, +108 %* | *+0.31 h, +57 %* | *+0.29 h, +52 %* | *+0.65 h, +117 %* | *+0.44 h, +81 %* | *+0.40 h, +74 %* |
| Sugar City | 12.3 | 1.05 | 0.5 h | *+0.66 h, +63 %* | *+1.01 h, +96 %* | +0.48 h, +46 % | +0.46 h, +44 % | *+1.30 h, +124 %* | *+0.70 h, +67 %* | *+0.66 h, +63 %* |
| Rexburg | 15.3 | 1.72 | 0.85 h | +0.63 h, +36 % | *+1.18 h, +69 %* | +0.35 h, +20 % | +0.44 h, +26 % | *+1.38 h, +81 %* | +0.69 h, +40 % | +0.63 h, +36 % |
| Henrys Fork near Rexburg | 22.6 | 3.55 | 0.5 h | +0.03 h, +1 % | *+1.03 h, +29 %* | -0.46 h, -13 % | -0.13 h, -4 % | *+0.86 h, +24 %* | +0.10 h, +3 % | -0.04 h, -1 % |
| Menan Bridge | 30.6 | 6.05 | 0.5 h | *-0.61 h, -10 %* | *+1.05 h, +17 %* | *-1.42 h, -24 %* | *-0.70 h, -12 %* | +0.30 h, +5 % | -0.39 h, -7 % | *-0.91 h, -15 %* |
| Roberts | 43.1 | 9.05 | 1 h | -0.34 h, -4 % | *+2.57 h, +28 %* | *-1.75 h, -19 %* | -0.36 h, -4 % | +0.66 h, +7 % | +0.02 h, +0 % | *-1.24 h, -14 %* |
| Idaho Falls | 63 | 13.05 | 0.5 h | *+1.28 h, +10 %* | *+6.27 h, +48 %* | *-1.11 h, -9 %* | *+1.32 h, +10 %* | *+2.35 h, +18 %* | *+2.50 h, +19 %* | *-0.90 h, -7 %* |
| near Shelley | 71.2 | 14.05 | 0.5 h | *+2.84 h, +20 %* | *+8.78 h, +62 %* | -0.01 h, -0 % | *+2.89 h, +21 %* | *+3.93 h, +28 %* | *+4.26 h, +30 %* | +0.22 h, +2 % |
| near Blackfoot | 112.1 | 22.05 | 0.5 h | *+5.33 h, +24 %* | *+15.30 h, +69 %* | *+0.57 h, +3 %* | *+5.42 h, +25 %* | *+6.47 h, +29 %* | *+8.08 h, +37 %* | *+2.07 h, +9 %* |
| **Within the error allowed** |  |  |  | 4 of 10 | 0 of 10 | 5 of 10 | 5 of 10 | 2 of 10 | 4 of 10 | 4 of 10 |
<!-- /table -->

<!-- table:arrivals_60 -->
| Place | Miles | Measured, h | Error allowed | middle | river |
|---|---|---|---|---|---|
| Teton Canyon | 2.5 | 0.13 | 0.1 h | +0.09 h, +67 % | +0.09 h, +66 % |
| Town of Teton | 8.8 | 0.55 | 0.25 h | *+0.43 h, +78 %* | *+0.43 h, +78 %* |
| Sugar City | 12.3 | 1.05 | 0.5 h | *+0.68 h, +65 %* | *+0.68 h, +65 %* |
| Rexburg | 15.3 | 1.72 | 0.85 h | +0.71 h, +41 % | +0.71 h, +41 % |
| Henrys Fork near Rexburg | 22.6 | 3.55 | 0.5 h | +0.12 h, +3 % | +0.04 h, +1 % |
| Menan Bridge | 30.6 | 6.05 | 0.5 h | -0.41 h, -7 % | *-0.74 h, -12 %* |
| Roberts | 43.1 | 9.05 | 1 h | +0.17 h, +2 % | -0.80 h, -9 % |
| Idaho Falls | 63 | 13.05 | 0.5 h | *+1.88 h, +14 %* | *-0.89 h, -7 %* |
| near Shelley | 71.2 | 14.05 | 0.5 h | *+3.58 h, +26 %* | +0.43 h, +3 % |
| near Blackfoot | 112.1 | 22.05 | 0.5 h | *+7.00 h, +32 %* | *-8.24 h, -37 %* † |
| **Within the error allowed** |  |  |  | 5 of 10 | 5 of 10 |
<!-- /table -->

By other rules of arrival, in hours after 11:57:

<!-- table:depths_120 -->
| Place | Measured, h | middle: 0.1 m, first cell | middle: 0.1 m, median | middle: 0.5 m, first cell | river: 0.1 m, first cell | river: 0.1 m, median | river: 0.5 m, first cell |
|---|---|---|---|---|---|---|---|
| Teton Canyon | 0.13 | 0.21 | 0.23 | 0.22 | 0.21 | 0.23 | 0.22 |
| Town of Teton | 0.55 | 0.96 | 0.99 | 0.98 | 0.95 | 0.99 | 0.98 |
| Sugar City | 1.05 | 1.71 | 1.80 | 1.73 | 1.71 | 1.80 | 1.73 |
| Rexburg | 1.72 | 2.34 | 2.50 | 2.37 | 2.34 | 2.50 | 2.37 |
| Henrys Fork near Rexburg | 3.55 | 3.58 | 3.63 | 3.61 | 3.51 | 3.59 | 3.57 |
| Menan Bridge | 6.05 | 5.44 | 5.47 | 5.48 | 5.14 | 5.18 | 5.34 |
| Roberts | 9.05 | 8.71 | 9.28 | 8.75 | 7.82 | 8.45 | 8.15 |
| Idaho Falls | 13.05 | 14.33 | 14.69 | 14.37 | 12.15 | 12.91 | 13.09 |
| near Shelley | 14.05 | 16.89 | 16.95 | 17.00 | 14.27 | 15.21 | 15.07 |
| near Blackfoot | 22.05 | 27.38 | 27.44 | 27.41 | 24.12 | 24.41 | 24.80 |
<!-- /table -->

<!-- table:depths_60 -->
| Place | Measured, h | middle: 0.1 m, first cell | middle: 0.1 m, median | middle: 0.5 m, first cell | river: 0.1 m, first cell | river: 0.1 m, median | river: 0.5 m, first cell |
|---|---|---|---|---|---|---|---|
| Teton Canyon | 0.13 | 0.22 | 0.23 | 0.23 | 0.22 | 0.23 | 0.23 |
| Town of Teton | 0.55 | 0.98 | 1.02 | 0.99 | 0.98 | 1.02 | 0.99 |
| Sugar City | 1.05 | 1.73 | 1.83 | 1.75 | 1.73 | 1.83 | 1.74 |
| Rexburg | 1.72 | 2.42 | 2.59 | 2.44 | 2.42 | 2.59 | 2.44 |
| Henrys Fork near Rexburg | 3.55 | 3.67 | 3.74 | 3.69 | 3.59 | 3.66 | 3.65 |
| Menan Bridge | 6.05 | 5.64 | 5.70 | 5.66 | 5.31 | 5.35 | 5.51 |
| Roberts | 9.05 | 9.22 | 9.75 | 9.24 | 8.25 | 8.86 | 8.47 |
| Idaho Falls | 13.05 | 14.93 | 16.19 | 14.94 | 12.16 | 14.79 | 12.89 |
| near Shelley | 14.05 | 17.63 | 17.72 | 17.70 | 14.48 | 15.60 | 15.33 |
| near Blackfoot | 22.05 | 29.05 | 29.12 | 29.07 | 13.81 | 20.51 | 26.02 |
<!-- /table -->

The two gauges, by the same rise in the record and in the model:

<!-- table:gauges -->
| Gauge | Rise | Measured, h | middle, 120 m | river, 120 m | middle, 60 m | river, 60 m |
|---|---|---|---|---|---|---|
| near Shelley | 0.1 m | 13.86 | *+3.03 h, +22 %* | +0.41 h, +3 % | *+3.77 h, +27 %* | *+0.62 h, +4 %* |
| near Shelley | 0.5 m | 15.87 | *+1.13 h, +7 %* | *-0.80 h, -5 %* | *+1.84 h, +12 %* | *-0.53 h, -3 %* |
| near Blackfoot | 0.1 m | 22.50 | *+4.89 h, +22 %* | *+1.63 h, +7 %* | *+6.56 h, +29 %* | *-8.69 h, -39 %* † |
| near Blackfoot | 0.5 m | 25.18 | *+2.23 h, +9 %* | -0.38 h, -1 % | *+3.89 h, +15 %* | *+0.84 h, +3 %* |
<!-- /table -->

## 5. How the error grows

The time that the front takes from one place to the next, model over measurement. 1 is right, 2 is
half the speed.

<!-- table:reaches -->
| Reach | Measured, h | middle, 120 m | record, 120 m | river, 120 m | middle, 60 m | river, 60 m |
|---|---|---|---|---|---|---|
| the dam to Teton Canyon | 0.13 | 1.61 | 1.94 | 1.61 | 1.67 | 1.67 |
| Teton Canyon to Town of Teton | 0.42 | 1.78 | 2.25 | 1.78 | 1.82 | 1.82 |
| Town of Teton to Sugar City | 0.50 | 1.51 | 2.32 | 1.51 | 1.51 | 1.51 |
| Sugar City to Rexburg | 0.67 | 0.95 | 1.12 | 0.95 | 1.03 | 1.03 |
| Rexburg to Henrys Fork near Rexburg | 1.83 | 0.67 | 0.71 | 0.64 | 0.68 | 0.64 |
| Henrys Fork near Rexburg to Menan Bridge | 2.50 | 0.74 | 0.78 | 0.65 | 0.79 | 0.69 |
| Menan Bridge to Roberts | 3.00 | 1.09 | 1.12 | 0.89 | 1.19 | 0.98 |
| Roberts to Idaho Falls | 4.00 | 1.41 | 1.42 | 1.08 | 1.43 | 0.98 |
| Idaho Falls to near Shelley | 1.00 | 2.56 | 2.58 | 2.11 | 2.71 | 2.33 |
| near Shelley to near Blackfoot | 8.00 | 1.31 | 1.32 | 1.23 | 1.43 | -0.08 † |
<!-- /table -->

- **Three parts.** In the canyon and on the first plain the front takes 1.5 to 1.8 times as long as it
  did. From Rexburg to Menan Bridge it takes 0.7 to 0.8 of the time. From Roberts down the Snake River it
  takes 1.3 to 1.4 times as long, and more between Idaho Falls and Shelley.
- **The total hides this.** The `smooth` run is on time near Shelley (0.0 h) only because it was 1.8 h
  early at Roberts and lost that again. That is two errors that cancel, not a good run.
- **The reach from Idaho Falls to Shelley is not to be read as a model error alone.** It joins a time
  that somebody saw at a bridge to a time from a gauge. The report gives the front 8.2 miles an hour
  there and about 5 on both sides. If the two gauges ran on standard time, one hour is missing, and the
  factor of 2.6 to 2.7 becomes 1.3 to 1.4. The report does not say. With either clock `middle` is late at both gauges:

<!-- table:clocks -->
| Run | near Shelley, as printed | near Shelley, one hour later | near Blackfoot, as printed | near Blackfoot, one hour later |
|---|---|---|---|---|
| middle, 120 m | *+2.84 h, +20 %* | *+1.84 h, +12 %* | *+5.33 h, +24 %* | *+4.33 h, +19 %* |
| rough, 120 m | *+8.78 h, +62 %* | *+7.78 h, +52 %* | *+15.30 h, +69 %* | *+14.30 h, +62 %* |
| smooth, 120 m | -0.01 h, -0 % | *-1.01 h, -7 %* | *+0.57 h, +3 %* | -0.43 h, -2 % |
| early, 120 m | *+2.89 h, +21 %* | *+1.89 h, +13 %* | *+5.42 h, +25 %* | *+4.42 h, +19 %* |
| record, 120 m | *+3.93 h, +28 %* | *+2.93 h, +19 %* | *+6.47 h, +29 %* | *+5.47 h, +24 %* |
| unfilled, 120 m | *+4.26 h, +30 %* | *+3.26 h, +22 %* | *+8.08 h, +37 %* | *+7.08 h, +31 %* |
| river, 120 m | +0.22 h, +2 % | *-0.78 h, -5 %* | *+2.07 h, +9 %* | *+1.07 h, +5 %* |
| middle, 60 m | *+3.58 h, +26 %* | *+2.58 h, +17 %* | *+7.00 h, +32 %* | *+6.00 h, +26 %* |
| river, 60 m | +0.43 h, +3 % | *-0.57 h, -4 %* | *-8.24 h, -37 %* † | *-9.24 h, -40 %* † |
<!-- /table -->

- **Why late on the Snake River.** Three causes are seen, and their shares are not separated. The bed
  is dry at the start (above). The bed is too high: the ground data show the water of the day they were
  flown, and a mean over 60 or 120 m lifts a narrow channel further; at sections 23 to 26 today's ground
  in the model is 4 to 7 m above that of 1976, so below Idaho Falls the model has almost no channel. And
  one friction holds for plain and river alike.
- **Why late in the canyon.** The middle friction stands for water 3 m deep; the canyon held 15 to 23 m,
  for which the same n gives about twice the `xi`. This was said in the plan. The times there are also
  the weakest: two of them were estimated by the survey, and my point lies 2.1 to 2.3 miles below the
  place where the water goes in, not 2.5. So the verdict "right" on L1 is within that doubt.

**The flowing river was not quite steady when the flood began.** After 72 hours of filling, less water
still crossed the line near Blackfoot than was let in, and the discharge there went on rising:

<!-- table:steady -->
| Run | Let in | Above Idaho Falls, 0 to 1 h | Above Idaho Falls, 8 to 9 h | near Shelley, 0 to 1 h | near Shelley, 8 to 9 h | near Blackfoot, 0 to 1 h | near Blackfoot, 8 to 9 h |
|---|---|---|---|---|---|---|---|
| river, 120 m | 331 | 327 | 328 | 326 | 328 | 306 | 322 |
| river, 60 m | 331 | 324 | 328 | 319 | 326 | 284 | 309 |
<!-- /table -->

On 60 m cells that slow rise alone passed 0.1 m at 13.8 h. The flood itself raised the discharge there
only after 24 h. By the plan's rule the run is 8.2 h early near Blackfoot and L5 is wrong at 60 m; that
verdict stands as the rule gives it, and says something about the rule and the 72 hours, not about the
flood. The rise of 0.5 m is not touched by it. On 120 m cells the discharge jumped within the hour in
which the 0.1 m was passed (24.1 h), so that one is the flood.

## 6. The peak and the high water

<!-- table:peaks -->
| Run | Teton Canyon | Town of Teton | Above Idaho Falls | near Shelley | near Blackfoot |
|---|---|---|---|---|---|
| **Measured** | 65.13 at 0.6 to 1.6 h | 30.02 at 1.1 to 2.0 h | 2.56 at 30.1 h | 1.91 at 35.0 h | 1.51 at 57.0 h |
| middle, 120 m | 61.64 at 1.1 h | 51.47 at 1.5 h | 3.65 at 17.0 h | 3.49 at 20.9 h | 2.86 at 33.0 h |
| rough, 120 m | over 50.70 at 1.1 h | ~44.34 at 1.8 h | ~2.45 at 23.1 h | over 2.15 at 28.9 h | ~2.31 at 45.3 h |
| smooth, 120 m | over 52.99 at 1.1 h | ~51.78 at 1.5 h | ~4.17 at 14.0 h | over 3.71 at 17.5 h | ~3.71 at 27.5 h |
| early, 120 m | over 50.91 at 0.7 h | ~44.64 at 1.3 h | ~3.38 at 17.1 h | over 3.00 at 21.2 h | ~3.11 at 33.3 h |
| record, 120 m | over 41.44 at 2.1 h | ~42.03 at 2.6 h | ~3.38 at 18.1 h | over 2.99 at 22.3 h | ~3.11 at 34.3 h |
| unfilled, 120 m | over 53.17 at 1.1 h | ~49.31 at 1.6 h | ~2.84 at 18.1 h | over 2.57 at 22.2 h | ~2.45 at 35.5 h |
| river, 120 m | 61.57 at 1.1 h | 51.50 at 1.5 h | 4.15 at 16.0 h | 3.99 at 20.1 h | 3.35 at 31.3 h |
| middle, 60 m | ~61.17 at 1.1 h | ~50.26 at 1.6 h | ~3.49 at 17.7 h | ~3.49 at 21.8 h | ~2.65 at 34.0 h (still rising) |
| river, 60 m | 61.35 at 1.1 h | 51.01 at 1.6 h | 3.98 at 16.6 h | 3.81 at 21.0 h | 2.38 at 28.0 h (still rising) |
<!-- /table -->

- **How this is measured.** Discharge is the water let in above a line less the water still standing
  above it, over 5 minutes. Entries with `~` or `over` come from runs that were made before that and
  have only the sum of the momentum along the line. In the runs that have both, that sum is 6 to
  14 % short of the water that passed on 120 m cells, and between 7 % short and 3 % over on 60 m cells. `over` marks lines that were also too short (section 10).
- **Too early and too large.** The measured peak took 21 hours after the front to reach Shelley; the
  model's took 4. The real flood stood in fields, behind banks and in canals, and lost water on the way;
  the model has none of that. Filling the hollows of the ground adds to it: Market Lake beside Roberts
  alone holds 167 million m³ below its rim, and the filled ground cannot store it. On ground that was
  not filled the peak was smaller, and still about as early.
- **The gauges' figure includes the river's own flow,** 331 m³/s near Shelley, and the middle run has
  none. The fair pair is the run `river`.
- **The inflow contradicts the one record with a clock.** The middle inflow has let out far too much by
  14:00, because it follows the survey's estimate of the peak; the two cannot both be right:

<!-- table:outflow -->
| Until | Measured from the stages | middle | early | record |
|---|---|---|---|---|
| 14:00 | 131 | 204 | 199 | 117 |
| 14:20 | 173 | 217 | 211 | 160 |
| 15:55 | 227 | 237 | 234 | 222 |
| 17:00 | 239 | 239 | 238 | 234 |
| 20:00 | 241 | 240 | 240 | 240 |
<!-- /table -->

  With `record`, which follows the reservoir's stages, the front was later at every place and only 2 of
  10 were inside the error.

<!-- table:high_water -->
| Section | Mile | Depth of 1976 by marks less ground | Ground today less 1976 | middle, 120 m | rough, 120 m | smooth, 120 m | record, 120 m | river, 120 m | middle, 60 m | river, 60 m |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.9 | 22.7 | +0.1 | +8.4 | +11.4 | +6.8 | +4.9 | +8.4 | +8.6 | +8.6 |
| 2 | 2.5 | 16.8 | -0.7 | +7.0 | +8.7 | +6.1 | +5.0 | +7.0 | +6.8 | +6.8 |
| 3 | 4.5 | 15.2 | +2.2 | -1.9 | -0.8 | -2.5 | -2.6 | -1.9 | -2.0 | -2.0 |
| 6 | 6.5 | 2.7 | +0.7 | +0.8 | +1.6 | +0.3 | +0.4 | +0.8 | +0.7 | +0.7 |
| 7 | 8.5 | 2.1 | -0.8 | +1.1 | +1.6 | +0.7 | +0.8 | +1.1 | +1.1 | +1.1 |
| 8 | 9.2 | 1.8 | -2.1 | -0.5 | -0.0 | -0.8 | -0.8 | -0.5 | -0.4 | -0.4 |
| 9 | 11.3 | 1.2 | -0.4 | +0.5 | +0.8 | +0.3 | +0.3 | +0.5 | +0.9 | +0.9 |
| 13 | 19.6 | 2.1 | +1.2 | -0.1 | +0.0 | -0.2 | -0.1 | -0.1 | -0.1 | -0.1 |
| 14 | 22.6 | 2.6 | +0.3 | +0.2 | +0.3 | +0.1 | +0.1 | +0.3 | +0.1 | +0.2 |
| 15 | 23.9 | 4.0 | +0.9 | +0.2 | +0.3 | +0.1 | +0.1 | +0.3 | +0.1 | +0.2 |
| 16 | 25.1 | 3.7 | +0.1 | -0.2 | -0.0 | -0.3 | -0.3 | -0.1 | -0.2 | -0.1 |
| 19 | 26.9 | 3.0 | +1.3 | +0.8 | +0.9 | +0.7 | +0.7 | +0.9 | +0.7 | +0.8 |
| 20 | 32.6 | 1.5 | +0.5 | +0.4 | +0.5 | +0.4 | +0.4 | +0.5 | +0.5 | +0.5 |
| 21 | 38.9 | 2.1 | -0.1 | +0.1 | +0.2 | +0.1 | +0.1 | +0.3 | +0.2 | +0.3 |
| 22 | 44.6 | 1.5 | +0.8 | +0.4 | +0.5 | +0.4 | +0.4 | +0.6 | +0.5 | +0.6 |
| 23 | 47.2 | 3.7 | +3.9 | +2.2 | +2.2 | +2.1 | +2.1 | +2.3 | +2.1 | +2.3 |
| 24 | 56.4 | 6.1 | +4.7 | +2.2 | +2.1 | +2.2 | +2.1 | +2.4 | +2.1 | +2.4 |
| 25 | 60.8 | 4.0 | +6.8 | +5.5 | not taken | not taken | not taken | +5.6 | +5.6 | +5.7 |
| 26 | 64.2 | 4.0 | +4.5 | +2.9 | +3.0 | +2.9 | +2.9 | +3.1 | +2.8 | +3.1 |
<!-- /table -->

On the plain (sections 6 to 22) high water is mostly within 1 m of the marks. In the canyon it is 7 to 9 m
too high at two sections and 2 m too low at the third; on the Snake River from section 23 on it is 2 to 6
m too high, as far as the bed there is too high. A mark at the edge of a flood and a median over a
section are not the same thing, so no verdict hangs on this table but L11.

## 7. The predictions of the plan

<!-- table:predictions -->
|  | Prediction | At 120 m | At 60 m |
|---|---|---|---|
| L1 | canyon: 0 to 0.1 h late | right: +0.08 h | right: +0.09 h |
| L2 | Rexburg: within 0.5 h | **wrong**: +0.63 h | **wrong**: +0.71 h |
| L3 | late from Menan Bridge on, and later in hours at each place | **wrong**: -0.6, -0.3, +1.3, +2.8, +5.3 h | **wrong**: -0.4, +0.2, +1.9, +3.6, +7.0 h |
| L4 | Shelley 20 to 60 % late, Blackfoot 30 to 80 % | **wrong**: +20 % and +24 % | right: +26 % and +32 % |
| L5 | on a flowing river within 25 % at both | right: +2 % and +9 % | **wrong**: +3 % and -37 % † |
| L6 | friction moves Blackfoot by 30 points or more | right: 67 points | no run |
| L7 | inflow moves Teton by over 30 points, Shelley by under 10 | right: 65 and 8 points | no run |
| L8 | 120 m later than 60 m at Shelley by over 10 % | **wrong**: -4 % |  |
| L9 | unfilled ground: Idaho Falls later by over 20 % | **wrong**: +8 % | no run |
| L10 | peak at Shelley too large by 10 to 60 % | **wrong**: +83 % (without the river's own flow +122 %) | **wrong**: +83 % (without the river's own flow +121 %) |
| L11 | high water within 1 m at more than half of the sections | right: 11 of 19 | right: 11 of 19 |
<!-- /table -->

## 8. Where this departs from the plan

- **Two runs at 60 m, not four, and shorter.** A run at 120 m cost 0.9 core-hours, not 20 minutes;
  the estimate came from a small made-up plain. In all about 17 core-hours were used, by an estimate from
  the processes' own times and the clock. Four runs at 60 m would have broken the limit of 20
  core-hours. `rough` and `smooth` were dropped at 60 m, and the two that were kept end after 34 and
  28 hours, not 40. So the 60 m runs do not always show the peak near Blackfoot.
- **Discharge by the balance of water,** not by momentum along a line (sections 6 and 10).
- **Section 25** is missing in five runs, because its point was first wrong (section 10). Section 12 could
  not be placed from the start.
- The plan does not say whether L10 counts the river's own flow; both figures are shown.

## 9. What it says about 100 km, and what not

**It says**

- that a check over 10 to 20 km does not foretell the error at 100 km, here neither its size nor its sign;
- that over such a length the friction, the state of the river bed at the start and the shape of the
  channel in the ground data each move the arrival by hours;
- that a front on time does not make the peak right.

**It does not say**

- that the solver is right or wrong for serac's purpose. This was water on a broad plain with a slope of
  about 1 in 1,000, not rock and ice in a gorge. Nothing melted, settled or was picked up;
- how large the error is in a steep valley. The percentages here must not be carried over;
- which of ground, inflow, friction and equations is to blame, beyond what the brackets show;
- that `smooth` or `river` is the better setting. They were not chosen by the arrivals and may not be now.

## 10. What the independent check found

One fresh agent with another model was given the plan, the programs and the records of the first six
runs, and asked to refute them. It compared the copied tables with the page images and found no wrong
number. It found these faults; each was checked again before it was mended. The corrected page was not
reviewed again.

| | Fault | What was done |
|---|---|---|
| 1 | The lines for the discharge at the canyon and near Shelley were too short; more water left by the outlet than had crossed the line above it | lines run from edge to edge, with a test. The lines still did not add up, so discharge now comes from the balance of water. `middle` and `river` were run again at 120 m; five older runs keep the old values, marked |
| 2 | L10 compared a dry-river peak with a gauge that includes the river | both figures are in the table |
| 3 | The gauges may have run one hour behind | table in section 5 |
| 4 | Below Idaho Falls the model has almost no river channel | said in section 5 |
| 5 | Section 25 had been dropped for a reason that was not true: the report does place it, my point was wrong | it is back, in the runs made since |
| 6 | The water goes in 0.3 to 0.6 km below the breach, and L1 is right by less than that is worth | said in section 5 |
| 7 | The middle inflow contradicts the reservoir's stages | table in section 6 |
| 8 | Contradicting times were left out: Henrys Fork "about 4:00 p.m." (HEC, page A-2), Wilford 12:15 (Reclamation). The 1.0 h allowed at Roberts rests on a time for the flooding of the town, which is not a leading edge | the times are in the data file. The errors allowed were set before the runs and stay. With 0.5 h at Roberts only `record` would change its verdict there |
| 9 | The river might not be steady when the flood starts | it was not, near Blackfoot on 60 m cells, and that spoils one number: section 5 |
| 10 | "Roberts" may mean the river beside the town, 3 km east | not settled; first and median cell differ by about 0.5 h there |
| 11 | Small ones: a section's range corrected without saying so, two verdicts that would print wrongly if a place were not reached | mended |

## 11. What the reviewing agent repeated and added

The agent that reviewed the pull request made these checks of its own. Its programs are not in the repository.

- **The copied figures.** It read tables 1, 2 and 3 of the survey's report from the page images: every arrival, mile, gauge reading and
  flow before the flood that is used here is as printed. The report marks five of the **distances** as estimated too, those from Sugar City to
  Roberts; the data file does not say so. No comparison uses a distance.
- **The length.** By straight lines from place to place the path is 11 km to the town of Teton, 43 to Menan Bridge, 93 to the gauge near
  Shelley and 138 to the one near Blackfoot, against 14, 49, 115 and 180 by the report's miles. So this flood is as long as serac's corridor by either count,
  but read "180 km" as river miles.
- **The code that lets water in.** A hydrograph that rises for one hour and falls for three was let into a plane channel with a slope of 0.15 % and the middle
  friction, once by `inflow.py` and once by a scheme of the reviewer's own that shares no line with serac. At 5, 10, 20 and 40 km the arrivals agree within
  0.6 % at 120 and at 60 m cells, and at 5, 10 and 20 km the greatest depths agree to the centimetre. So on plain ground neither the inflow nor the
  solver is the reason for the errors above; what remains is the ground, the friction, the river, the inflow as it was guessed, and what the solver
  does in a channel narrower than a few cells (gap 306), which this check does not touch.
