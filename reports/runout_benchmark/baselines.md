# Baselines on the real events

Written by `serac benchmark baselines`; do not edit. The numbers are in `baselines.json`.

No runout model was run. These are the scores M4 will have to beat (`PREREGISTRATION.md`, sections 8 and 9). The score is the ranked probability score in natural-log units, and 0 is perfect. B1 and B3 state one number each; B1s and B3s are the same laws with a spread, and M4 has to beat both. B2, B4, B5 and B7, and the spread of B1s, never saw the site they are scored on. "Median off by" is how far the median lies outside the observed interval, in ln units; M4 has to be no further out than the baseline with the best score. "Miss" means the whole observed interval lies outside the forecast's central 90%, which any single number that is not exactly right does.

| Site | Endpoint | Observed | Baseline | Median forecast | Central 90% | Score | Median off by | Miss |
|---|---|---|---|---|---|---|---|---|
| ARU | deposit_area_on_land (primary) | 7.30 to 9.00 km2 | B3 | 1.63 | 1.63 to 1.63 | 1.61 | 1.50 | yes |
| ARU | deposit_area_on_land (primary) | 7.30 to 9.00 km2 | B3s | 1.58 | 0.00 to 11.70 | 0.77 | 1.53 | no |
| ARU | deposit_area_on_land (primary) | 7.30 to 9.00 km2 | B7 | 11.23 | 6.06 to 20.83 | 0.21 | 0.22 | no |
| BLA | reach_down_valley (primary) | 4.74 to 4.77 km | B1 | 5.41 | 5.41 to 5.41 | 0.13 | 0.12 | yes |
| BLA | reach_down_valley (primary) | 4.74 to 4.77 km | B1s | 5.41; 18% ran off the path | 0.04 to 13.33 | 0.23 | 0.13 | no |
| BLA | reach_down_valley (primary) | 4.74 to 4.77 km | B2 | 6.25; 17% ran off the path | 0.19 to 12.55 | 0.21 | 0.27 | no |
| BLA | footprint_area | 2.61 to 2.99 km2 | B3 | 0.89 | 0.89 to 0.89 | 1.15 | 1.08 | yes |
| BLA | footprint_area | 2.61 to 2.99 km2 | B3s | 0.89 | 0.16 to 4.18 | 0.66 | 1.07 | no |
| BLA | footprint_area | 2.61 to 2.99 km2 | B7 | 2.73 | 1.09 to 6.82 | 0.10 | 0.00 | no |
| BLA | arrival_valley_floor | 41.00 to 80.00 s | B4 | 47.62 | 38.91 to never | 0.18 | 0.00 | no |
| BLA | arrival_valley_floor | 41.00 to 80.00 s | B5 | 76.76 | 51.00 to 115 | 0.19 | 0.00 | no |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B1 | 7.73 | 7.73 to 7.73 | 0.85 | 0.82 | yes |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B1s | 7.71; 13% ran off the path | 0.75 to 20.46 | 0.48 | 0.82 | no |
| BON | reach_rock_avalanche (primary) | 3.20 to 3.40 km | B2 | 7.86; 16% ran off the path | 0.00 to 19.59 | 0.49 | 0.84 | no |
| CHA | arrival_T3 (primary) | 279 to 765 s | B4 | 125 | 95.73 to never | 0.80 | 0.80 | no |
| CHA | arrival_T3 (primary) | 279 to 765 s | B5 | 359 | 206 to 627 | 0.27 | 0.00 | no |
| CHA | arrival_T2 | 99.00 to 574 s | B4 | 84.59 | 70.35 to never | 0.86 | 0.16 | no |
| CHA | arrival_T2 | 99.00 to 574 s | B5 | 229 | 131 to 399 | 0.36 | 0.00 | no |
| CHA | arrival_T4 | 879 to 1663 s | B4 | never | 135 to never | 0.84 | 1.61 | no |
| CHA | arrival_T4 | 879 to 1663 s | B5 | 563 | 323 to 980 | 0.62 | 0.44 | no |
| FLA | fan_area_2015 (primary) | 4.75 to 7.27 km2 | B3 | 0.00 | 0.00 to 0.00 | 1.62 | 1.61 | yes |
| FLA | fan_area_2015 (primary) | 4.75 to 7.27 km2 | B3s | 0.00 | 0.00 to 5.08 | 1.33 | 1.61 | no |
| FLA | fan_area_2015 (primary) | 4.75 to 7.27 km2 | B7 | 4.00 | 2.53 to 6.31 | 0.29 | 0.17 | no |
| KOL | reach (primary) | 18.00 to 20.00 km | B1 | 10.96 | 10.96 to 10.96 | 0.55 | 0.50 | yes |
| KOL | reach (primary) | 18.00 to 20.00 km | B1s | 10.96; 6% ran off the path | 0.09 to 48.36 | 0.37 | 0.50 | no |
| KOL | reach (primary) | 18.00 to 20.00 km | B2 | 50.96; 65% ran off the path | 25.05 to 50.96 | 0.77 | 0.94 | yes |

## Read beside the scores

- ARU, deposit_area_on_land: The interval is that of A7 and not of the traced outline (8.26 km2), which lies inside it. One of the two AI agents that traced the outline took the event date from a record that also prints the published 8 to 9 km2, and may have seen that figure before drawing (AMENDMENTS.md, A25).
- FLA, fan_area_2015: The published 8 km2 lies outside this interval. Two AI agents traced the fan separately and neither reached it; no person has checked their lines (AMENDMENTS.md, A24).
- KOL, reach: The sources mix two kinds of distance: 18 and 19.5 km are along the path, 19 km is horizontal, and the kind of the 20 km is not stated. The harness measures along its own path (AMENDMENTS.md, A29).

## Contested observations, one reading at a time

The table above uses the span of all readings. A rule that comes out differently under two of these is reported as inconclusive (`AMENDMENTS.md`, A2).

| Site | Endpoint | Reading | Observed | Scores |
|---|---|---|---|---|
| CHA | arrival_T3 | seismic | 279 to 410 s | B4 0.63, B5 0.09 |
| CHA | arrival_T3 | satellite_image | 602 to 765 s | B4 0.90, B5 0.47 |
| CHA | arrival_T2 | seismic | 99.00 to 230 s | B4 0.44, B5 0.26 |
| CHA | arrival_T2 | satellite_image | 399 to 574 s | B4 1.11, B5 0.57 |
| CHA | arrival_T4 | seismic | 879 to 1010 s | B4 0.84, B5 0.36 |
| CHA | arrival_T4 | satellite_image | 961 to 1663 s | B4 0.84, B5 0.66 |

## What a perfect model could score

Section 6.4 blurs every M4 prediction by a fixed error before scoring it. The last column is the least score left after that blur, for a model centred with the answer in hand. The gap is the most that M4 could win by on the primary endpoint; the best skill is that gap as a share of the baseline's score.

| Site | Primary endpoint | Best baseline | Its score | Least possible | Best skill |
|---|---|---|---|---|---|
| ARU | deposit_area_on_land | B7 | 0.207 | 0.054 | +0.74 |
| BLA | reach_down_valley | B1 | 0.128 | 0.023 | +0.82 |
| BON | reach_rock_avalanche | B1s | 0.479 | 0.025 | +0.95 |
| CHA | arrival_T3 | B5 | 0.269 | 0.174 | +0.35 |
| FLA | fan_area_2015 | B7 | 0.288 | 0.075 | +0.74 |
| KOL | reach | B1s | 0.374 | 0.027 | +0.93 |

## Footprints

Areas and scores marked with a star count only the ground that was traced (`AMENDMENTS.md`, A26). A baseline that floods the valley above it is not penalised for that.

- ARU, B3*: squared error 8.42 km2. Forecasting nothing at all scores 8.24 km2. It covers 1.63 km2 of a mapped 8.25 km2.
- ARU, B3s*: squared error 6.64 km2. Forecasting nothing at all scores 8.24 km2. It covers 3.16 km2 of a mapped 8.25 km2.
- BLA, B3: squared error 2.42 km2. Forecasting nothing at all scores 2.80 km2. It covers 0.89 km2 of a mapped 2.80 km2.
- BLA, B3s: squared error 1.98 km2. Forecasting nothing at all scores 2.80 km2. It covers 1.32 km2 of a mapped 2.80 km2.
- CHA, B3: 0.500 on 423 pairs of points either side of the trimlines, where a coin flip scores 0.25.
- CHA, B3s: 0.376 on 423 pairs of points either side of the trimlines, where a coin flip scores 0.25.
- FLA, B3*: squared error 5.98 km2. Forecasting nothing at all scores 5.98 km2. It covers 0.00 km2 of a mapped 5.98 km2.
- FLA, B3s*: squared error 5.34 km2. Forecasting nothing at all scores 5.98 km2. It covers 0.80 km2 of a mapped 5.98 km2.
- KOL, B3*: squared error 7.22 km2. Forecasting nothing at all scores 7.23 km2. It covers 0.20 km2 of a mapped 7.22 km2.
- KOL, B3s*: squared error 4.27 km2. Forecasting nothing at all scores 7.23 km2. It covers 2.47 km2 of a mapped 7.22 km2.
- ARU, read beside the score: One of the two AI agents that traced the outline took the event date from a record that also prints the published 8 to 9 km2, and may have seen that figure before drawing (AMENDMENTS.md, A25).
- FLA, read beside the score: Where the two tracings differ most, on the braided plain of the White River, at the top of the fan and along an eastern channel, the line runs midway between them and follows no visible edge.
- KOL, read beside the score: Between 4,733.0 and 4,734.3 km N the east side lies in mountain shadow and the line follows no visible edge. It runs up to about 150 m past the last visible debris there, which adds about 0.13 of 7.17 km2.
