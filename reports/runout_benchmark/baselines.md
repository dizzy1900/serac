# Baselines on the real events

Written by `serac benchmark baselines`; do not edit. The numbers are in `baselines.json`.

No runout model was run. These are the scores M4 will have to beat (`PREREGISTRATION.md`, sections 8 and 9). The score is the ranked probability score in natural-log units: 0 is perfect, and for a single-valued forecast 0.10 means about 10% off. B2, B4 and B5 never saw the site they are scored on. "Miss" means the whole observed interval lies outside the forecast's central 90%; B1 and B3 give one value and no interval, so it does not apply to them.

| Site | Endpoint | Observed | Baseline | Median forecast | Central 90% | Score | Miss |
|---|---|---|---|---|---|---|---|
| ARU | deposit_area_on_land (primary) | 7.30 to 9.00 km2 | B3 | 3.42 | - | 0.87 | - |
| BLA | reach_down_valley (primary) | 4.73 to 4.76 km | B1 | 5.49 | - | 0.15 | - |
| BLA | reach_down_valley (primary) | 4.73 to 4.76 km | B2 | 6.36; 6% ran off the path | 0.32 to 25.03 | 0.22 | no |
| BLA | footprint_area | 2.61 to 2.99 km2 | B3 | 0.91 | - | 1.12 | - |
| BLA | arrival_valley_floor | 41.00 to 80.00 s | B4 | 44.80 | 37.29 to never | 0.20 | no |
| BLA | arrival_valley_floor | 41.00 to 80.00 s | B5 | 74.69 | 49.59 to 112 | 0.18 | no |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B1 | 7.73 | - | 0.85 | - |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B2 | 7.73; 16% ran off the path | 0.00 to 19.59 | 0.48 | no |
| BON | arrival_pra | 240 to 318 s | B4 | 86.65 | 57.90 to never | 0.70 | no |
| BON | arrival_pra | 240 to 318 s | B5 | 146 | 84.57 to 250 | 0.48 | no |
| CHA | arrival_T3 (primary) | 279 to 765 s | B4 | 126 | 95.70 to never | 0.80 | no |
| CHA | arrival_T3 (primary) | 279 to 765 s | B5 | 361 | 211 to 619 | 0.27 | no |
| CHA | arrival_T2 | 99.00 to 574 s | B4 | 84.67 | 70.34 to never | 0.86 | no |
| CHA | arrival_T2 | 99.00 to 574 s | B5 | 230 | 134 to 394 | 0.36 | no |
| CHA | arrival_T4 | 879 to 1663 s | B4 | never | 135 to never | 0.84 | no |
| CHA | arrival_T4 | 879 to 1663 s | B5 | 566 | 331 to 968 | 0.62 | no |
| FLA | fan_area_2015 (primary) | 5.00 to 9.60 km2 | B3 | 0.00 | - | 1.64 | - |
| KOL | reach (primary) | 18.00 to 20.00 km | B1 | 10.96 | - | 0.55 | - |
| KOL | reach (primary) | 18.00 to 20.00 km | B2 | 36.28; 86% ran off the path | 24.53 to 36.28 | 0.56 | yes |

## Contested observations, one reading at a time

The table above uses the span of all readings. A rule that comes out differently under two of these is reported as inconclusive (`AMENDMENTS.md`, A2).

| Site | Endpoint | Reading | Observed | Scores |
|---|---|---|---|---|
| CHA | arrival_T3 | seismic | 279 to 410 s | B4 0.63, B5 0.09 |
| CHA | arrival_T3 | satellite_image | 602 to 765 s | B4 0.90, B5 0.47 |
| CHA | arrival_T2 | seismic | 99.00 to 230 s | B4 0.44, B5 0.26 |
| CHA | arrival_T2 | satellite_image | 399 to 574 s | B4 1.11, B5 0.57 |
| CHA | arrival_T4 | seismic | 879 to 1010 s | B4 0.85, B5 0.36 |
| CHA | arrival_T4 | satellite_image | 961 to 1663 s | B4 0.84, B5 0.66 |

## What a perfect model could score

Section 6.4 blurs every M4 prediction by a fixed error before scoring it. The last column is the least score left after that blur, for a model centred with the answer in hand. The gap is the most that M4 could win by on the primary endpoint; the best skill is that gap as a share of the baseline's score.

| Site | Primary endpoint | Best baseline | Its score | Least possible | Best skill |
|---|---|---|---|---|---|
| ARU | deposit_area_on_land | B3 | 0.868 | 0.054 | +0.94 |
| BLA | reach_down_valley | B1 | 0.146 | 0.023 | +0.84 |
| BON | reach_rock_avalanche | B2 | 0.481 | 0.025 | +0.95 |
| CHA | arrival_T3 | B5 | 0.268 | 0.174 | +0.35 |
| FLA | fan_area_2015 | B3 | 1.645 | 0.108 | +0.93 |
| KOL | reach | B1 | 0.550 | 0.027 | +0.95 |

## Footprints, B3 only

- BLA: squared error 2.40 km2. Forecasting nothing at all scores 2.80 km2. B3 covers 0.91 km2 of a mapped 2.80 km2.
- CHA: 0.500 on 423 pairs of points either side of the trimlines, where a coin flip scores 0.25.
