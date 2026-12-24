# Baselines on the real events

Written by `serac benchmark baselines`; do not edit. The numbers are in `baselines.json`.

No runout model was run. These are the scores M4 will have to beat (`PREREGISTRATION.md`, sections 8 and 9). The score is the ranked probability score in natural-log units: 0 is perfect, and for a single-valued forecast 0.10 means about 10% off. B2, B4 and B5 never saw the site they are scored on. "Miss" means the whole observed interval lies outside the forecast's central 90%; B1 and B3 give one value and no interval, so it does not apply to them.

| Site | Endpoint | Observed | Baseline | Median forecast | Central 90% | Score | Miss |
|---|---|---|---|---|---|---|---|
| ARU | deposit_area_on_land (primary) | 8.00 to 9.40 km2 | B3 | 3.42 | - | 0.93 | - |
| BLA | reach_down_valley (primary) | 4.73 to 4.76 km | B1 | 5.49 | - | 0.15 | - |
| BLA | reach_down_valley (primary) | 4.73 to 4.76 km | B2 | 6.33; 6% ran off the path | 0.29 to 25.03 | 0.22 | no |
| BLA | footprint_area | 2.61 to 2.99 km2 | B3 | 0.91 | - | 1.12 | - |
| BLA | arrival_valley_floor | 60.00 to 80.00 s | B4 | 44.83 | 37.24 to never | 0.29 | no |
| BLA | arrival_valley_floor | 60.00 to 80.00 s | B5 | 72.02 | 43.74 to 119 | 0.08 | no |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B1 | 7.75 | - | 0.85 | - |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B2 | 7.85; 16% ran off the path | 0.00 to 19.59 | 0.49 | no |
| BON | arrival_pra | 210 to 300 s | B4 | 85.64 | 57.77 to never | 0.67 | no |
| BON | arrival_pra | 210 to 300 s | B5 | 150 | 91.62 to 244 | 0.38 | no |
| CHA | arrival_T3 (primary) | 279 to 410 s | B4 | 126 | 95.62 to never | 0.63 | no |
| CHA | arrival_T3 (primary) | 279 to 410 s | B5 | 380 | 233 to 619 | 0.10 | no |
| CHA | arrival_T2 | 99.00 to 230 s | B4 | 84.82 | 70.29 to never | 0.44 | no |
| CHA | arrival_T2 | 99.00 to 230 s | B5 | 242 | 148 to 394 | 0.30 | no |
| CHA | arrival_T4 | 879 to 1010 s | B4 | never | 135 to never | 0.85 | no |
| CHA | arrival_T4 | 879 to 1010 s | B5 | 595 | 368 to 963 | 0.32 | no |
| FLA | fan_area_2015 (primary) | 6.40 to 9.60 km2 | B3 | 0.00 | - | 1.62 | - |
| KOL | reach (primary) | 18.00 to 19.50 km | B1 | 10.96 | - | 0.54 | - |
| KOL | reach (primary) | 18.00 to 19.50 km | B2 | 36.28; 86% ran off the path | 24.64 to 36.28 | 0.58 | yes |

## What a perfect model could score

Section 6.4 blurs every M4 prediction by a fixed error before scoring it. The last column is the least score left after that blur, for a model centred with the answer in hand. The gap is the most that M4 could win by on the primary endpoint; the best skill is that gap as a share of the baseline's score.

| Site | Primary endpoint | Best baseline | Its score | Least possible | Best skill |
|---|---|---|---|---|---|
| ARU | deposit_area_on_land | B3 | 0.934 | 0.051 | +0.95 |
| BLA | reach_down_valley | B1 | 0.146 | 0.023 | +0.84 |
| BON | reach_rock_avalanche | B2 | 0.492 | 0.025 | +0.95 |
| CHA | arrival_T3 | B5 | 0.097 | 0.075 | +0.24 |
| FLA | fan_area_2015 | B3 | 1.623 | 0.073 | +0.96 |
| KOL | reach | B1 | 0.537 | 0.025 | +0.95 |

## Footprints, B3 only

- BLA: squared error 2.40 km2. Forecasting nothing at all scores 2.80 km2. B3 covers 0.91 km2 of a mapped 2.80 km2.
- CHA: 0.500 on 423 pairs of points either side of the trimlines, where a coin flip scores 0.25.
