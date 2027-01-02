# Solver 0.7.0 against three measured flows: every table

Written by `scripts/measured_flows_tables.py` from the records in `measured_flows/`; do not edit it by hand. What the tables mean is in `MEASURED_FLOWS.md`. Values in italics are outside the plan's bound of agreement. Written by an AI agent; no person has reviewed it. **Nothing here shows that the solver is validated.** The solver is `serac-swe-voellmy` v0.7.0; it is **NOT r.avaflow**. The stored ensemble is from solver v0.2.0 and plays no part here.

## Malpasset: the three transformers

| Cells | Friction | Grid | Dry depth | Arrives at A (measured 100 s) | A to B, arrivals (measured 1,140 s) | the same with 0.5 m | A to B, to highest level | Agrees | A to C, arrivals (measured 1,320 s) | the same with 0.5 m | A to C, to highest level | Agrees |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 m | K 30 at 10 m, xi 1,939 | as the map | 0.002 m | 93 s (-7 %) | 1,173 s (+3 %) | 1,405 s (+23 %) | 1,987 s | no | 1,218 s (-8 %) | 1,222 s (-7 %) | 2,090 s | yes |
| 30 m | K 40 at 30 m, xi 4,972 | as the map | 0.02 m | 94 s (-6 %) | 929 s (-19 %) | 1,275 s (+12 %) | 1,508 s | yes | 945 s (-28 %) | 922 s (-30 %) | 1,809 s | yes |
| 60 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 82 s (-18 %) | 911 s (-20 %) | 1,280 s (+12 %) | 1,802 s | yes | 1,031 s (-22 %) | 1,059 s (-20 %) | 1,856 s | yes |
| 30 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 94 s (-6 %) | 1,027 s (-10 %) | 1,385 s (+22 %) | 1,763 s | yes | 1,039 s (-21 %) | 1,024 s (-22 %) | 1,884 s | yes |
| 20 m | K 40 at 10 m, xi 3,447 | as the map | 0.02 m | 163 s (+63 %) | 970 s (-15 %) | 1,527 s (+34 %) | 1,654 s | yes | 960 s (-27 %) | 963 s (-27 %) | 1,730 s | yes |
| 60 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 84 s (-16 %) | 1,102 s (-3 %) | 1,360 s (+19 %) | 1,998 s | yes | 1,226 s (-7 %) | 1,237 s (-6 %) | 2,103 s | yes |
| 30 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 93 s (-7 %) | 1,172 s (+3 %) | 1,404 s (+23 %) | 1,985 s | no | 1,218 s (-8 %) | 1,222 s (-7 %) | 2,101 s | yes |
| 20 m | K 30 at 10 m, xi 1,939 | as the map | 0.02 m | 156 s (+56 %) | 1,102 s (-3 %) | 1,340 s (+18 %) | 1,958 s | yes | 1,151 s (-13 %) | 1,154 s (-13 %) | 1,975 s | yes |
| 30 m | K 30 at 3 m, xi 1,298 | as the map | 0.02 m | 94 s (-6 %) | 1,276 s (+12 %) | 1,459 s (+28 %) | 2,218 s | no | 1,370 s (+4 %) | 1,379 s (+5 %) | 2,264 s | no |
| 60 m | K 30 at 10 m, xi 1,939 | turned 30° | 0.02 m | 84 s (-16 %) | 997 s (-13 %) | 1,072 s (-6 %) | 1,992 s | yes | 1,194 s (-10 %) | 1,206 s (-9 %) | 1,891 s | yes |
| 30 m | K 30 at 10 m, xi 1,939 | turned 30° | 0.02 m | 73 s (-27 %) | 1,105 s (-3 %) | 1,290 s (+13 %) | 2,042 s | yes | 1,236 s (-6 %) | 1,223 s (-7 %) | 2,074 s | yes |

## Malpasset: arrival after the break at B and C, and the time from B to C

| Cells | Friction | Grid | At B by 0.1 m (measured 1,240 s) | At B by 0.5 m | At C by 0.1 m (measured 1,420 s) | At C by 0.5 m | B to C by 0.1 m (measured 180 s) |
|---|---|---|---|---|---|---|---|
| 30 m | K 30 at 10 m | as the map | 1,266 s (+2 %) | 1,511 s (+22 %) | 1,312 s (-8 %) | 1,328 s (-6 %) | 46 s |
| 30 m | K 40 at 30 m | as the map | 1,023 s (-18 %) | 1,407 s (+13 %) | 1,039 s (-27 %) | 1,054 s (-26 %) | 16 s |
| 60 m | K 40 at 10 m | as the map | 993 s (-20 %) | 1,368 s (+10 %) | 1,114 s (-22 %) | 1,147 s (-19 %) | 120 s |
| 30 m | K 40 at 10 m | as the map | 1,120 s (-10 %) | 1,510 s (+22 %) | 1,133 s (-20 %) | 1,148 s (-19 %) | 12 s |
| 20 m | K 40 at 10 m | as the map | 1,134 s (-9 %) | 1,697 s (+37 %) | 1,124 s (-21 %) | 1,134 s (-20 %) | -10 s |
| 60 m | K 30 at 10 m | as the map | 1,186 s (-4 %) | 1,449 s (+17 %) | 1,310 s (-8 %) | 1,326 s (-7 %) | 124 s |
| 30 m | K 30 at 10 m | as the map | 1,265 s (+2 %) | 1,511 s (+22 %) | 1,312 s (-8 %) | 1,328 s (-6 %) | 47 s |
| 20 m | K 30 at 10 m | as the map | 1,258 s (+1 %) | 1,506 s (+21 %) | 1,307 s (-8 %) | 1,319 s (-7 %) | 49 s |
| 30 m | K 30 at 3 m | as the map | 1,370 s (+10 %) | 1,558 s (+26 %) | 1,463 s (+3 %) | 1,479 s (+4 %) | 94 s |
| 60 m | K 30 at 10 m | turned 30° | 1,080 s (-13 %) | 1,161 s (-6 %) | 1,277 s (-10 %) | 1,295 s (-9 %) | 197 s |
| 30 m | K 30 at 10 m | turned 30° | 1,178 s (-5 %) | 1,392 s (+12 %) | 1,309 s (-8 %) | 1,325 s (-7 %) | 130 s |

## Malpasset: highest depth at the nine gauges of the 1:400 model, in metres

| Cells | Friction | Grid | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 | Within 20 % or 1 m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **measured** | | | **40.3** | **14.6** | **24** | **12.8** | **11.8** | **8.3** | **10.1** | **6.8** | **5.4** | |
| 30 m | K 30 at 10 m | as the map | 37.1 | *22.7* | 21.8 | *18.9* | 13.8 | 8.5 | *6.2* | *10.6* | 4.4 | 5 of 9 |
| 30 m | K 40 at 30 m | as the map | 37.1 | *21.4* | 21.6 | *19.1* | 13.8 | 7.2 | *5.5* | *10.6* | *4.3* | 4 of 9 |
| 60 m | K 40 at 10 m | as the map | *30.4* | *21.9* | *18.6* | 14.7 | 13.8 | *6.3* | *5.2* | *8.7* | *4.2* | 2 of 9 |
| 30 m | K 40 at 10 m | as the map | 37.1 | *21.9* | 21.7 | *19.1* | 13.8 | 8.3 | *5.6* | *10.6* | *4.1* | 4 of 9 |
| 20 m | K 40 at 10 m | as the map | 38.0 | *21.0* | 22.6 | *20.0* | *16.4* | 7.9 | *5.8* | *13.3* | 4.4 | 4 of 9 |
| 60 m | K 30 at 10 m | as the map | *30.5* | *22.2* | *18.9* | 14.8 | 13.8 | *6.6* | *5.9* | *8.8* | 4.5 | 3 of 9 |
| 30 m | K 30 at 10 m | as the map | 37.1 | *22.7* | 21.7 | *18.9* | 13.8 | 8.5 | *6.2* | *10.6* | 4.4 | 5 of 9 |
| 20 m | K 30 at 10 m | as the map | 38.0 | *22.5* | 22.5 | *19.9* | *16.2* | 8.0 | *6.4* | *13.4* | 4.7 | 4 of 9 |
| 30 m | K 30 at 3 m | as the map | 37.0 | *23.3* | 22.1 | *18.9* | 13.9 | 9.0 | *7.4* | *10.6* | 4.7 | 5 of 9 |
| 60 m | K 30 at 10 m | turned 30° | *26.4* | *21.7* | 22.2 | 15.3 | 13.8 | 7.3 | *5.3* | *10.0* | *4.1* | 4 of 9 |
| 30 m | K 30 at 10 m | turned 30° | 37.4 | *23.3* | 22.1 | *19.0* | *15.7* | 8.2 | *5.6* | *13.2* | 4.7 | 4 of 9 |

## Malpasset, not in the plan: highest water level at the gauges, model less measured, in metres

| Cells | Friction | Grid | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **measured level: published depth and the mesh's ground** | | | **84.3** | **48.8** | **54.1** | **41.8** | **33.4** | **26.4** | **21.7** | **9.9** | **13.5** |
| 30 m | K 30 at 10 m | as the map | -1.9 | +8.3 | -2.2 | +6.2 | +3.2 | -1.0 | -3.7 | +6.8 | -0.9 |
| 30 m | K 40 at 30 m | as the map | -1.8 | +7.0 | -2.3 | +6.3 | +3.1 | -2.3 | -4.4 | +6.8 | -1.0 |
| 60 m | K 40 at 10 m | as the map | -7.1 | +7.6 | -4.3 | +3.6 | +2.2 | -1.7 | -4.2 | +6.6 | -1.5 |
| 30 m | K 40 at 10 m | as the map | -1.8 | +7.5 | -2.3 | +6.3 | +3.1 | -1.2 | -4.3 | +6.8 | -1.2 |
| 20 m | K 40 at 10 m | as the map | -2.0 | +6.3 | -1.6 | +6.8 | +3.8 | -0.8 | -3.9 | +7.2 | -1.1 |
| 60 m | K 30 at 10 m | as the map | -7.1 | +7.9 | -4.0 | +3.8 | +2.2 | -1.5 | -3.5 | +6.7 | -1.2 |
| 30 m | K 30 at 10 m | as the map | -1.9 | +8.3 | -2.2 | +6.2 | +3.2 | -1.0 | -3.7 | +6.8 | -0.9 |
| 20 m | K 30 at 10 m | as the map | -2.0 | +7.8 | -1.6 | +6.7 | +3.7 | -0.7 | -3.3 | +7.4 | -0.8 |
| 30 m | K 30 at 3 m | as the map | -1.9 | +8.9 | -1.9 | +6.2 | +3.2 | -0.6 | -2.5 | +6.9 | -0.6 |
| 60 m | K 30 at 10 m | turned 30° | -4.7 | +8.6 | -0.1 | +4.1 | +2.5 | -1.5 | -4.0 | +6.1 | -1.2 |
| 30 m | K 30 at 10 m | turned 30° | -0.6 | +8.8 | -1.3 | +6.1 | +3.1 | -1.0 | -4.2 | +7.1 | -0.8 |

## Malpasset: the ground under each point, cell against mesh, in metres

| Cells | Grid | A | B | C | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mesh | | 38.5 | 12.8 | 7.2 | 44.0 | 34.2 | 30.1 | 28.9 | 21.6 | 18.1 | 11.6 | 3.1 | 8.1 |
| 30 m | as the map | 37.1 | 13.0 | 7.1 | 45.4 | 34.3 | 30.1 | 29.0 | 22.8 | 16.9 | 11.8 | 6.1 | 8.2 |
| 60 m | as the map | 38.4 | 13.2 | 7.2 | 46.7 | 34.5 | 31.2 | 30.7 | 21.8 | 18.4 | 12.3 | 7.7 | 7.8 |
| 20 m | as the map | 38.7 | 12.6 | 7.1 | 44.3 | 34.1 | 29.9 | 28.5 | 20.9 | 17.7 | 12.0 | 3.8 | 8.0 |
| 60 m | turned 30° | 39.4 | 12.1 | 7.8 | 53.3 | 35.7 | 31.8 | 30.5 | 22.1 | 17.6 | 12.4 | 6.0 | 8.2 |
| 30 m | turned 30° | 38.1 | 12.4 | 7.0 | 46.3 | 34.3 | 30.6 | 28.9 | 20.8 | 17.2 | 11.9 | 3.8 | 8.0 |

## Malpasset: what each run cost

| Cells | Friction | Grid | Cells in the valley | Steps | Seconds of computing | Mass error | Reservoir, million m³ |
|---|---|---|---|---|---|---|---|
| 30 m | K 30 at 10 m | as the map | 57,597 | 4,704 | 274 | 0.0e+00 | 48.99 |
| 30 m | K 40 at 30 m | as the map | 57,597 | 4,775 | 252 | 0.0e+00 | 48.99 |
| 60 m | K 40 at 10 m | as the map | 14,408 | 2,179 | 22 | 1.5e-16 | 48.87 |
| 30 m | K 40 at 10 m | as the map | 57,597 | 4,752 | 256 | 3.1e-16 | 48.99 |
| 20 m | K 40 at 10 m | as the map | 129,636 | 7,417 | 1,073 | -1.5e-16 | 48.98 |
| 60 m | K 30 at 10 m | as the map | 14,408 | 2,175 | 20 | 0.0e+00 | 48.87 |
| 30 m | K 30 at 10 m | as the map | 57,597 | 4,705 | 251 | 0.0e+00 | 48.99 |
| 20 m | K 30 at 10 m | as the map | 129,636 | 7,312 | 830 | 0.0e+00 | 48.98 |
| 30 m | K 30 at 3 m | as the map | 57,597 | 4,658 | 201 | 3.1e-16 | 48.99 |
| 60 m | K 30 at 10 m | turned 30° | 14,392 | 2,024 | 16 | 1.5e-16 | 49.18 |
| 30 m | K 30 at 10 m | turned 30° | 57,609 | 4,581 | 150 | -1.5e-16 | 49.02 |

## Laboratory dam break: front speed over four stretches of 1 m, in m/s

| Run | Cells | Dry depth | 0 to 1 m | 1 to 2 m | 2 to 3 m | 3 to 4 m | Within 10 % |
|---|---|---|---|---|---|---|---|
| **measured** | | | **2.36** | **2.48** | **2.28** | **2.17** | |
| Ritter, no friction, no cells | | | 3.43 | same | same | same | 0 of 4 |
| no friction to speak of (xi 1,000,000) | 4 cm | 1 mm | 2.22 | 2.45 | 2.50 | *2.49* | 3 of 4 |
| no friction to speak of (xi 1,000,000) | 2 cm | 1 mm | 2.33 | 2.49 | *2.51* | *2.47* | 2 of 4 |
| no friction to speak of (xi 1,000,000) | 1 cm | 1 mm | 2.41 | 2.49 | 2.50 | *2.50* | 3 of 4 |
| xi 4,000 | 4 cm | 1 mm | 2.17 | 2.29 | 2.19 | 2.09 | 4 of 4 |
| xi 4,000 | 2 cm | 1 mm | 2.28 | 2.31 | 2.18 | 2.10 | 4 of 4 |
| xi 4,000 | 1 cm | 1 mm | 2.35 | 2.30 | 2.19 | 2.09 | 4 of 4 |
| xi 1,000 | 4 cm | 1 mm | *2.06* | *1.96* | *1.76* | *1.62* | 0 of 4 |
| xi 1,000 | 2 cm | 1 mm | 2.13 | *1.94* | *1.74* | *1.61* | 1 of 4 |
| xi 1,000 | 1 cm | 1 mm | 2.18 | *1.93* | *1.74* | *1.61* | 1 of 4 |
| no friction, everything 100 times larger, speed divided by 10 | 2 cm | 1 mm | 2.33 | 2.49 | *2.51* | *2.47* | 2 of 4 |
| xi 1,000, everything 100 times larger, speed divided by 10 | 2 cm | 1 mm | 2.13 | *1.94* | *1.74* | *1.61* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 2 cm | 0.1 mm | 2.40 | *2.78* | *2.84* | *2.86* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 2 cm | 0.01 mm | 2.43 | *2.81* | *2.95* | *2.99* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 1 cm | 0.1 mm | 2.58 | *2.85* | *2.87* | *2.86* | 1 of 4 |
| not in the plan: no friction, thinner dry depth | 1 cm | 0.01 mm | *2.60* | *2.97* | *3.03* | *3.06* | 0 of 4 |

## Laboratory dam break: water level at 20 places and 15 times (300 values)

| Run | Cells | Within 5 mm or 10 %, all times | The same up to 2 s | Up to 2 s, only where the measured level has left its first value | Root mean square difference | Largest difference |
|---|---|---|---|---|---|---|
| no friction to speak of | 4 cm | 239 of 300 | 176 of 220 | 101 of 140 | 1.9 cm | 18.0 cm |
| no friction to speak of | 2 cm | 223 of 300 | 176 of 220 | 101 of 140 | 1.9 cm | 14.5 cm |
| no friction to speak of | 1 cm | 218 of 300 | 175 of 220 | 100 of 140 | 2.0 cm | 14.6 cm |
| xi 4,000 | 4 cm | 253 of 300 | 173 of 220 | 98 of 140 | 1.9 cm | 18.0 cm |
| xi 4,000 | 2 cm | 252 of 300 | 172 of 220 | 97 of 140 | 1.9 cm | 14.5 cm |
| xi 4,000 | 1 cm | 250 of 300 | 170 of 220 | 95 of 140 | 2.0 cm | 14.6 cm |
| xi 1,000 | 4 cm | 228 of 300 | 166 of 220 | 91 of 140 | 1.9 cm | 18.0 cm |
| xi 1,000 | 2 cm | 233 of 300 | 166 of 220 | 91 of 140 | 1.9 cm | 14.5 cm |
| xi 1,000 | 1 cm | 229 of 300 | 161 of 220 | 86 of 140 | 2.0 cm | 14.6 cm |

## Flume: what was measured

| Day | Volume | Gate open after | Arrival at 2.5 m | Arrival at 31.7 m | Arrival at 65.4 m | Arrival at 80 m | Arrival at 89.8 m | Highest at 2.5 m | Highest at 31.7 m | Highest at 65.4 m | Highest at 80 m | Highest at 89.8 m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2016-06-14 | 8 m³ | 0.80 s | none | 3.72 s | 7.15 s | 9.87 s | 18.83 s | none | 26 cm | 20 cm | 22 cm | 3 cm |
| 2016-06-15 | 8 m³ | 0.78 s | 0.84 s | 3.83 s | 7.27 s | 19.52 s | none | 42 cm | 25 cm | 18 cm | 21 cm | 0 cm |
| 2016-06-16 | 8 m³ | 0.78 s | 0.84 s | 3.83 s | 7.27 s | 9.20 s | none | 40 cm | 28 cm | 32 cm | 32 cm | 0 cm |
| 2016-06-21 | 8 m³ | 0.79 s | 0.86 s | 3.96 s | 7.61 s | 12.09 s | none | 67 cm | 22 cm | 25 cm | 30 cm | 0 cm |
| 2016-06-22 | 10 m³ | 0.77 s | 0.82 s | 3.69 s | 6.54 s | 8.61 s | 12.60 s | 80 cm | 22 cm | 22 cm | 23 cm | 15 cm |
| 2016-06-23 | 10 m³ | 0.80 s | 0.88 s | 3.81 s | 6.80 s | 9.41 s | 13.74 s | 54 cm | 22 cm | 25 cm | 26 cm | 70 cm |
| error allowed, 8 m³ | | | ± 0.41 s | ± 0.52 s | ± 0.63 s | ± 5.56 s | ± 0.40 s | | | | | |
| error allowed, 10 m³ | | | ± 0.43 s | ± 0.46 s | ± 0.53 s | ± 0.80 s | ± 0.97 s | | | | | |

## Flume: the arrival by the rule of the plan (above 2 cm for 0.05 s)

| Day | 2.5 m | 31.7 m | 65.4 m | 80 m | 89.8 m |
|---|---|---|---|---|---|
| 2016-06-14 | none | 3.76 | 7.86 | 16.59 | none |
| 2016-06-15 | 0.84 | 3.88 | 12.65 | 19.57 | none |
| 2016-06-16 | 0.84 | 3.92 | 11.82 | 15.04 | none |
| 2016-06-21 | 0.86 | 3.99 | 8.74 | 19.91 | none |
| 2016-06-22 | 0.82 | 3.69 | 6.81 | 10.55 | none |
| 2016-06-23 | 0.88 | 3.88 | 7.89 | 10.68 | 13.82 |
| error allowed, 8 m³ | ± 0.41 s | ± 0.52 s | ± 2.80 s | ± 2.84 s | none |
| error allowed, 10 m³ | ± 0.43 s | ± 0.50 s | ± 0.94 s | ± 0.47 s | ± 0.40 s |

## Flume: the fit

| Reading | mu | xi | Left over at 31.7 and 65.4 m | Runs of the search |
|---|---|---|---|---|
| map | 0.2566 | 1,277 | +0.000 s, +0.000 s | 37 |
| slope | 0.0052 | 806 | +0.017 s, -0.001 s | 35 |

## Flume: model arrivals, and model less measured on each day

| Friction | Reading | Cells | Volume | Day | 2.5 m | 31.7 m | 65.4 m | 80 m | 89.8 m | Judged arrivals that agree |
|---|---|---|---|---|---|---|---|---|---|---|
| of the map reading | map | 0.5 m | 8 m³ | model | 0.40 s | 3.82 s | 7.20 s | 8.72 s | 10.24 s | |
| of the map reading | map | 0.5 m | 8 m³ | 2016-06-14 | no sensor | +0.10 s (fitted) | +0.05 s (fitted) | -1.15 s | *-8.60 s* | 1 of 2 |
| of the map reading | map | 0.5 m | 8 m³ | 2016-06-15 | *-0.45 s* | -0.00 s | -0.07 s | *-10.79 s* | model arrives, flow did not | 2 of 4 |
| of the map reading | map | 0.5 m | 8 m³ | 2016-06-16 | *-0.45 s* | -0.00 s | -0.07 s | -0.48 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.5 m | 8 m³ | 2016-06-21 | *-0.47 s* | -0.14 s | -0.41 s | -3.36 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m | 8 m³ | model | 0.40 s | 3.72 s | 7.15 s | 8.68 s | 10.25 s | |
| of the map reading | map | 0.25 m | 8 m³ | 2016-06-14 | no sensor | +0.00 s (fitted) | +0.00 s (fitted) | -1.20 s | *-8.58 s* | 1 of 2 |
| of the map reading | map | 0.25 m | 8 m³ | 2016-06-15 | *-0.44 s* | -0.10 s | -0.12 s | *-10.84 s* | model arrives, flow did not | 2 of 4 |
| of the map reading | map | 0.25 m | 8 m³ | 2016-06-16 | *-0.44 s* | -0.10 s | -0.12 s | -0.53 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m | 8 m³ | 2016-06-21 | *-0.46 s* | -0.24 s | -0.46 s | -3.41 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.125 m | 8 m³ | model | 0.39 s | 3.69 s | 7.14 s | 8.67 s | 10.24 s | |
| of the map reading | map | 0.125 m | 8 m³ | 2016-06-14 | no sensor | -0.03 s (fitted) | -0.01 s (fitted) | -1.20 s | *-8.59 s* | 1 of 2 |
| of the map reading | map | 0.125 m | 8 m³ | 2016-06-15 | *-0.45 s* | -0.13 s | -0.13 s | *-10.84 s* | model arrives, flow did not | 2 of 4 |
| of the map reading | map | 0.125 m | 8 m³ | 2016-06-16 | *-0.45 s* | -0.13 s | -0.13 s | -0.53 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.125 m | 8 m³ | 2016-06-21 | *-0.47 s* | -0.27 s | -0.47 s | -3.41 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.5 m | 10 m³ | model | 0.34 s | 3.66 s | 6.88 s | 8.29 s | 9.57 s | |
| of the map reading | map | 0.5 m | 10 m³ | 2016-06-22 | *-0.48 s* | -0.04 s | +0.33 s | -0.33 s | *-3.03 s* | 3 of 4 |
| of the map reading | map | 0.5 m | 10 m³ | 2016-06-23 | *-0.53 s* | -0.16 s | +0.07 s | *-1.13 s* | *-4.17 s* | 2 of 4 |
| of the map reading | map | 0.25 m | 10 m³ | model | 0.38 s | 3.56 s | 6.81 s | 8.22 s | 9.60 s | |
| of the map reading | map | 0.25 m | 10 m³ | 2016-06-22 | *-0.44 s* | -0.13 s | +0.26 s | -0.39 s | *-3.01 s* | 3 of 4 |
| of the map reading | map | 0.25 m | 10 m³ | 2016-06-23 | *-0.49 s* | -0.25 s | +0.01 s | *-1.19 s* | *-4.15 s* | 2 of 4 |
| of the map reading | map | 0.125 m | 10 m³ | model | 0.37 s | 3.53 s | 6.80 s | 8.21 s | 9.59 s | |
| of the map reading | map | 0.125 m | 10 m³ | 2016-06-22 | *-0.46 s* | -0.17 s | +0.25 s | -0.40 s | *-3.02 s* | 3 of 4 |
| of the map reading | map | 0.125 m | 10 m³ | 2016-06-23 | *-0.51 s* | -0.29 s | -0.00 s | *-1.20 s* | *-4.16 s* | 2 of 4 |
| of the slope reading | slope | 0.5 m | 8 m³ | model | 0.36 s | 3.75 s | 7.12 s | 8.79 s | 10.27 s | |
| of the slope reading | slope | 0.5 m | 8 m³ | 2016-06-14 | no sensor | +0.02 s (fitted) | -0.03 s (fitted) | -1.08 s | *-8.56 s* | 1 of 2 |
| of the slope reading | slope | 0.5 m | 8 m³ | 2016-06-15 | *-0.48 s* | -0.08 s | -0.15 s | *-10.72 s* | model arrives, flow did not | 2 of 4 |
| of the slope reading | slope | 0.5 m | 8 m³ | 2016-06-16 | *-0.48 s* | -0.08 s | -0.15 s | -0.41 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.5 m | 8 m³ | 2016-06-21 | *-0.50 s* | -0.22 s | -0.49 s | -3.29 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m | 8 m³ | model | 0.45 s | 3.74 s | 7.15 s | 8.81 s | 10.31 s | |
| of the slope reading | slope | 0.25 m | 8 m³ | 2016-06-14 | no sensor | +0.02 s (fitted) | -0.00 s (fitted) | -1.06 s | *-8.53 s* | 1 of 2 |
| of the slope reading | slope | 0.25 m | 8 m³ | 2016-06-15 | -0.39 s | -0.08 s | -0.12 s | *-10.70 s* | model arrives, flow did not | 2 of 4 |
| of the slope reading | slope | 0.25 m | 8 m³ | 2016-06-16 | -0.39 s | -0.08 s | -0.12 s | -0.39 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m | 8 m³ | 2016-06-21 | *-0.41 s* | -0.22 s | -0.46 s | -3.27 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.125 m | 8 m³ | model | 0.46 s | 3.75 s | 7.16 s | 8.83 s | 10.30 s | |
| of the slope reading | slope | 0.125 m | 8 m³ | 2016-06-14 | no sensor | +0.02 s (fitted) | +0.01 s (fitted) | -1.04 s | *-8.53 s* | 1 of 2 |
| of the slope reading | slope | 0.125 m | 8 m³ | 2016-06-15 | -0.39 s | -0.08 s | -0.11 s | *-10.68 s* | model arrives, flow did not | 2 of 4 |
| of the slope reading | slope | 0.125 m | 8 m³ | 2016-06-16 | -0.39 s | -0.08 s | -0.11 s | -0.37 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.125 m | 8 m³ | 2016-06-21 | -0.41 s | -0.22 s | -0.45 s | -3.25 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.5 m | 10 m³ | model | 0.34 s | 3.62 s | 6.76 s | 8.26 s | 9.50 s | |
| of the slope reading | slope | 0.5 m | 10 m³ | 2016-06-22 | *-0.48 s* | -0.07 s | +0.21 s | -0.36 s | *-3.10 s* | 3 of 4 |
| of the slope reading | slope | 0.5 m | 10 m³ | 2016-06-23 | *-0.53 s* | -0.19 s | -0.04 s | *-1.16 s* | *-4.24 s* | 2 of 4 |
| of the slope reading | slope | 0.25 m | 10 m³ | model | 0.43 s | 3.61 s | 6.78 s | 8.28 s | 9.54 s | |
| of the slope reading | slope | 0.25 m | 10 m³ | 2016-06-22 | -0.39 s | -0.09 s | +0.23 s | -0.34 s | *-3.06 s* | 3 of 4 |
| of the slope reading | slope | 0.25 m | 10 m³ | 2016-06-23 | *-0.44 s* | -0.21 s | -0.03 s | *-1.14 s* | *-4.21 s* | 2 of 4 |
| of the slope reading | slope | 0.125 m | 10 m³ | model | 0.43 s | 3.61 s | 6.79 s | 8.29 s | 9.55 s | |
| of the slope reading | slope | 0.125 m | 10 m³ | 2016-06-22 | -0.39 s | -0.09 s | +0.25 s | -0.33 s | *-3.05 s* | 3 of 4 |
| of the slope reading | slope | 0.125 m | 10 m³ | 2016-06-23 | *-0.44 s* | -0.21 s | -0.01 s | *-1.13 s* | *-4.19 s* | 2 of 4 |
| of the slope reading | map | 0.25 m | 8 m³ | model | 0.38 s | 3.25 s | 6.19 s | 7.57 s | 8.90 s | |
| of the slope reading | map | 0.25 m | 8 m³ | 2016-06-14 | no sensor | -0.48 s (fitted) | *-0.97 s* (fitted) | -2.31 s | *-9.94 s* | 1 of 2 |
| of the slope reading | map | 0.25 m | 8 m³ | 2016-06-15 | *-0.46 s* | *-0.58 s* | *-1.09 s* | *-11.95 s* | model arrives, flow did not | 0 of 4 |
| of the slope reading | map | 0.25 m | 8 m³ | 2016-06-16 | *-0.46 s* | *-0.58 s* | *-1.09 s* | -1.64 s | model arrives, flow did not | 1 of 4 |
| of the slope reading | map | 0.25 m | 8 m³ | 2016-06-21 | *-0.48 s* | *-0.72 s* | *-1.43 s* | -4.52 s | model arrives, flow did not | 1 of 4 |
| of the slope reading | map | 0.25 m | 10 m³ | model | 0.36 s | 3.12 s | 5.89 s | 7.14 s | 8.31 s | |
| of the slope reading | map | 0.25 m | 10 m³ | 2016-06-22 | *-0.46 s* | *-0.58 s* | *-0.65 s* | *-1.47 s* | *-4.29 s* | 0 of 4 |
| of the slope reading | map | 0.25 m | 10 m³ | 2016-06-23 | *-0.51 s* | *-0.70 s* | *-0.91 s* | *-2.27 s* | *-5.43 s* | 0 of 4 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | model | 0.40 s | 3.71 s | 7.14 s | 8.66 s | 10.25 s | |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-14 | no sensor | -0.01 s (fitted) | -0.02 s (fitted) | -1.21 s | *-8.58 s* | 1 of 2 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-15 | *-0.44 s* | -0.11 s | -0.14 s | *-10.86 s* | model arrives, flow did not | 2 of 4 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-16 | *-0.44 s* | -0.11 s | -0.14 s | -0.54 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-21 | *-0.46 s* | -0.25 s | -0.48 s | -3.43 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | model | 0.45 s | 3.73 s | 7.15 s | 8.81 s | 10.30 s | |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-14 | no sensor | +0.01 s (fitted) | -0.01 s (fitted) | -1.06 s | *-8.54 s* | 1 of 2 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-15 | -0.39 s | -0.09 s | -0.13 s | *-10.70 s* | model arrives, flow did not | 2 of 4 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-16 | -0.39 s | -0.09 s | -0.13 s | -0.39 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 2016-06-21 | *-0.41 s* | -0.23 s | -0.47 s | -3.27 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | model | 0.40 s | 3.72 s | 7.15 s | 8.72 s | 10.70 s | |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-14 | no sensor | +0.00 s (fitted) | +0.00 s (fitted) | -1.16 s | *-8.13 s* | 1 of 2 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-15 | *-0.44 s* | -0.10 s | -0.12 s | *-10.80 s* | model arrives, flow did not | 2 of 4 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-16 | *-0.44 s* | -0.10 s | -0.12 s | -0.49 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-21 | *-0.46 s* | -0.24 s | -0.46 s | -3.37 s | model arrives, flow did not | 3 of 4 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | model | 0.38 s | 3.56 s | 6.81 s | 8.25 s | 9.86 s | |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 2016-06-22 | *-0.44 s* | -0.13 s | +0.26 s | -0.36 s | *-2.74 s* | 3 of 4 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 2016-06-23 | *-0.49 s* | -0.25 s | +0.01 s | *-1.16 s* | *-3.88 s* | 2 of 4 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | model | 0.45 s | 3.74 s | 7.15 s | 8.83 s | 10.49 s | |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-14 | no sensor | +0.02 s (fitted) | -0.00 s (fitted) | -1.05 s | *-8.34 s* | 1 of 2 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-15 | -0.39 s | -0.08 s | -0.12 s | *-10.69 s* | model arrives, flow did not | 2 of 4 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-16 | -0.39 s | -0.08 s | -0.12 s | -0.38 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 2016-06-21 | *-0.41 s* | -0.22 s | -0.46 s | -3.26 s | model arrives, flow did not | 3 of 4 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | model | 0.43 s | 3.61 s | 6.78 s | 8.28 s | 9.67 s | |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 2016-06-22 | -0.39 s | -0.09 s | +0.23 s | -0.34 s | *-2.94 s* | 3 of 4 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 2016-06-23 | *-0.44 s* | -0.21 s | -0.03 s | *-1.14 s* | *-4.08 s* | 2 of 4 |
| no model: the measured times of 14 June as the prediction | none | none | 8 m³ | model | none s | 3.72 s | 7.15 s | 9.87 s | 18.83 s | |
| no model: the measured times of 14 June as the prediction | none | none | 8 m³ | 2016-06-15 | flow arrived, model does not | -0.10 s | -0.12 s | *-9.64 s* | model arrives, flow did not | 2 of 4 |
| no model: the measured times of 14 June as the prediction | none | none | 8 m³ | 2016-06-16 | flow arrived, model does not | -0.10 s | -0.12 s | +0.67 s | model arrives, flow did not | 3 of 4 |
| no model: the measured times of 14 June as the prediction | none | none | 8 m³ | 2016-06-21 | flow arrived, model does not | -0.24 s | -0.46 s | -2.21 s | model arrives, flow did not | 3 of 4 |
| no model: the measured times of 14 June as the prediction | none | none | 10 m³ | model | none s | 3.72 s | 7.15 s | 9.87 s | 18.83 s | |
| no model: the measured times of 14 June as the prediction | none | none | 10 m³ | 2016-06-22 | flow arrived, model does not | +0.03 s | *+0.61 s* | *+1.26 s* | *+6.23 s* | 1 of 4 |
| no model: the measured times of 14 June as the prediction | none | none | 10 m³ | 2016-06-23 | flow arrived, model does not | -0.09 s | +0.35 s | +0.46 s | *+5.09 s* | 3 of 4 |

## Flume: judged arrivals that agree, all days of the run's volumes together

| Friction | Reading | Cells | 31.7 m | 65.4 m | 80 m | 89.8 m | All |
|---|---|---|---|---|---|---|---|
| of the map reading | map | 0.5 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the map reading | map | 0.25 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the map reading | map | 0.125 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.5 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.25 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.125 m | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | map | 0.25 m | 0 of 5 | 0 of 5 | 3 of 6 | 0 of 6 | 3 of 22 |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 3 of 3 | 3 of 3 | 3 of 4 | 0 of 4 | 9 of 14 |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 3 of 3 | 3 of 3 | 3 of 4 | 0 of 4 | 9 of 14 |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 5 of 5 | 5 of 5 | 4 of 6 | 0 of 6 | 14 of 22 |
| no model: the measured times of 14 June as the prediction | none | none | 5 of 5 | 4 of 5 | 3 of 5 | 0 of 5 | 12 of 20 |

## Flume: highest thickness at right angles to the bed, in centimetres

| Friction | Reading | Cells | Volume | 2.5 m | 31.7 m | 65.4 m | 80 m | 89.8 m | Deposit reaches | Left by the outlet |
|---|---|---|---|---|---|---|---|---|---|---|
| **measured, lowest to highest day** | | | 8 m³ | **40 to 67** | **22 to 28** | **18 to 32** | **21 to 32** | **0 to 3** | see the text | none |
| of the map reading | map | 0.5 m | 8 m³ | 39 | 20 | 17 | *17* | *19* | 93.7 m | 0.0 m³ |
| of the map reading | map | 0.25 m | 8 m³ | 36 | 19 | 17 | *17* | *19* | 93.8 m | 0.0 m³ |
| of the map reading | map | 0.125 m | 8 m³ | 35 | *18* | *16* | *17* | *19* | 93.8 m | 0.0 m³ |
| of the slope reading | slope | 0.5 m | 8 m³ | 49 | 30 | 21 | *17* | *12* | 109.2 m | 5.3 m³ |
| of the slope reading | slope | 0.25 m | 8 m³ | 45 | 29 | 21 | *18* | *14* | 109.6 m | 5.4 m³ |
| of the slope reading | slope | 0.125 m | 8 m³ | 42 | 27 | 21 | *18* | *14* | 109.8 m | 5.4 m³ |
| of the slope reading | map | 0.25 m | 8 m³ | 40 | 24 | 20 | *18* | *15* | 109.6 m | 5.8 m³ |
| of the map reading | map | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 36 | *18* | *16* | *16* | *19* | 93.8 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, dry 1 mm, not in the plan | 8 m³ | 45 | 28 | 21 | *17* | *14* | 109.6 m | 5.4 m³ |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 36 | 19 | 17 | 21 | *11* | 91.5 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 8 m³ | 45 | 29 | 21 | *18* | *11* | 107.1 m | 5.5 m³ |
| **measured, lowest to highest day** | | | 10 m³ | **54 to 80** | **22 to 22** | **22 to 25** | **23 to 26** | **15 to 70** | see the text | none |
| of the map reading | map | 0.5 m | 10 m³ | *44* | 22 | 20 | 20 | 22 | 95.7 m | 0.0 m³ |
| of the map reading | map | 0.25 m | 10 m³ | *42* | 20 | 19 | 19 | 21 | 95.6 m | 0.0 m³ |
| of the map reading | map | 0.125 m | 10 m³ | *41* | 19 | 19 | 19 | 21 | 95.6 m | 0.0 m³ |
| of the slope reading | slope | 0.5 m | 10 m³ | 56 | *34* | 26 | 22 | 16 | 109.2 m | 7.3 m³ |
| of the slope reading | slope | 0.25 m | 10 m³ | 51 | *32* | 26 | 22 | 17 | 109.6 m | 7.3 m³ |
| of the slope reading | slope | 0.125 m | 10 m³ | 49 | *30* | 25 | 22 | 17 | 109.8 m | 7.4 m³ |
| of the slope reading | map | 0.25 m | 10 m³ | *46* | 26 | 23 | 22 | 19 | 109.6 m | 7.8 m³ |
| of the map reading | map | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | *42* | 20 | 19 | 21 | 17 | 93.5 m | 0.0 m³ |
| of the slope reading | slope | 0.25 m, channel ends at 82.5 m, not in the plan | 10 m³ | 51 | *32* | 26 | 22 | *14* | 107.1 m | 7.4 m³ |

## Flume, not in the plan: mu held, xi fitted to the arrival at 65.4 m

| Reading | mu | xi | Arrival at 31.7 m (measured 3.72 s) | at 65.4 m (fitted, 7.15 s) | at 80 m | at 89.8 m, 8 m³ | at 89.8 m, 10 m³ | Deposit reaches, 8 m³ | 10 m³ | Left by the outlet, 8 m³ | 10 m³ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| map | 0.01 | 506 | 3.55 s | 7.16 s | 8.94 s | 10.82 s | 9.95 s | 109.6 m | 109.6 m | 4.2 m³ | 6.1 m³ |
| map | 0.05 | 565 | 3.58 s | 7.15 s | 8.89 s | 10.76 s | 9.91 s | 109.6 m | 109.6 m | 0.1 m³ | 0.9 m³ |
| map | 0.1 | 659 | 3.61 s | 7.16 s | 8.85 s | 10.67 s | 9.86 s | 97.3 m | 99.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.15 | 786 | 3.64 s | 7.16 s | 8.79 s | 10.56 s | 9.78 s | 95.3 m | 97.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.2 | 964 | 3.68 s | 7.16 s | 8.74 s | 10.44 s | 9.70 s | 94.3 m | 96.1 m | 0.0 m³ | 0.0 m³ |
| map | 0.25 | 1,229 | 3.72 s | 7.15 s | 8.69 s | 10.29 s | 9.62 s | 93.8 m | 95.6 m | 0.0 m³ | 0.0 m³ |
| map | 0.3 | 1,653 | 3.76 s | 7.16 s | 8.64 s | 10.14 s | 9.54 s | 93.6 m | 95.3 m | 0.0 m³ | 0.0 m³ |
| map | 0.35 | 2,432 | 3.79 s | 7.15 s | 8.58 s | 9.97 s | 9.44 s | 93.8 m | 95.6 m | 0.0 m³ | 0.0 m³ |
| slope | 0.01 | 816 | 3.75 s | 7.16 s | 8.82 s | 10.31 s | 9.55 s | 109.6 m | 109.6 m | 5.2 m³ | 7.2 m³ |
| slope | 0.05 | 939 | 3.78 s | 7.16 s | 8.76 s | 10.18 s | 9.47 s | 109.6 m | 109.6 m | 1.6 m³ | 3.2 m³ |
| slope | 0.1 | 1,146 | 3.83 s | 7.15 s | 8.69 s | 10.02 s | 9.39 s | 102.4 m | 105.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.15 | 1,449 | 3.87 s | 7.16 s | 8.62 s | 9.86 s | 9.30 s | 100.9 m | 103.9 m | 0.0 m³ | 0.0 m³ |
| slope | 0.2 | 1,880 | 3.91 s | 7.16 s | 8.56 s | 9.72 s | 9.22 s | 100.4 m | 103.1 m | 0.0 m³ | 0.0 m³ |
| slope | 0.25 | 2,600 | 3.96 s | 7.15 s | 8.49 s | 9.56 s | 9.13 s | 100.9 m | 103.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.3 | 3,919 | 4.02 s | 7.16 s | 8.44 s | 9.42 s | 9.05 s | 101.9 m | 104.4 m | 0.0 m³ | 0.0 m³ |
| slope | 0.35 | 7,137 | 4.08 s | 7.15 s | 8.37 s | 9.27 s | 8.95 s | 103.6 m | 105.9 m | 0.0 m³ | 0.0 m³ |

## Flume, fitted and judged by the rule of the plan: the fit

| Reading | mu | xi | Left over at 31.7 and 65.4 m | Runs of the search |
|---|---|---|---|---|
| map | 0.006 | 383 | +0.004 s, -0.014 s | 23 |
| slope | 0.005 | 610 | +0.178 s, -0.055 s | 24 |

## Flume, fitted and judged by the rule of the plan: judged arrivals that agree, all days of the run's volumes together

| Friction | Reading | Cells | 31.7 m | 65.4 m | 80 m | 89.8 m | All |
|---|---|---|---|---|---|---|---|
| of the map reading | map | 0.5 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the map reading | map | 0.25 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the map reading | map | 0.125 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the slope reading | slope | 0.5 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the slope reading | slope | 0.25 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the slope reading | slope | 0.125 m | 5 of 5 | 3 of 5 | 0 of 6 | 0 of 6 | 8 of 22 |
| of the slope reading | map | 0.25 m | 3 of 5 | 2 of 5 | 0 of 6 | 0 of 6 | 5 of 22 |
| no model: the measured times of 14 June as the prediction | none | none | 5 of 5 | 2 of 5 | 1 of 5 | 4 of 5 | 12 of 20 |
