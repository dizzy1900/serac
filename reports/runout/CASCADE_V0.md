# Cascade rules v0 — damming, breach, secondary surge

> NOT r.avaflow: flow depths, velocities and arrival times come from serac-swe-voellmy v0.2.0, a single-phase depth-averaged Voellmy-Salm solver implemented in this repository. r.avaflow could not be obtained (see infra/docker/ravaflow/README.md); cross-validation against r.avaflow is outstanding.

> **SUPERSEDED: produced by serac-swe-voellmy v0.2.0, not by the current solver (v0.5.0), and not re-run. v0.2.0 leaked momentum into dry banks and took the bed slope across channel walls, so flow in a straight channel between dry banks ran at 0.10 (60 m wide) to 0.83 (600 m) of the analytic speed on a 60 m grid. Its friction also stalled thin flow on steep ground. Against that, mass moved faster than the reported speed on open slopes, and material below its yield slope went on sliding downhill at zero reported speed until the run ended. The errors oppose each other, so neither the size nor the sign of the change in reach or arrival time is known.**

> **These numbers still rest on the uncorrected solver.** The deposit depths come from the frozen ensemble of serac-swe-voellmy v0.2.0, which leaks momentum from a channel into its dry banks. They have not been corrected. The channel depths, lake geometry and breach relation below are corrected, but every damming index, dam height, lake volume, breach peak and surge still rests on those deposits and will change when the ensemble is re-run.

**Read this before using any number below.** 30 m DEM: the Bhote Koshi gorge is under 60 m wide in places, so it spans fewer than two cells. Superelevation, run-up on valley walls and channel blocking are unresolved; damming numbers derived from deposit depth against channel geometry are order-of-magnitude indicators, not engineering estimates.

These are a dimensionless index and a set of parametric relations, not an engineering estimate
of a landslide dam. In particular:

* the damming index is deposit depth over channel depth. Channel depth is the height of the
  lower river bank within 150 m of the river, measured across the valley on
  the 30 m DEM. The valley is V-shaped, so a wider search finds a higher bank; the second table
  shows how much that matters;
* the "probability" in the JSON is that index put through a stated logistic with a midpoint at
  index 1 and a scale of 0.4. It is **not** estimated from data. No inventory of landslide dams
  exists for this corridor, and one event is not a sample;
* the lake is the actual bed upstream filled level to the dam crest;
* Breach hydrograph v0 is a parametric triangular wave: peak discharge from Costa (1985, doi:10.3133/ofr85560) equation 22 for landslide dams, Qmax = 181 (H V)^0.43 with Qmax in m3/s, dam height H in m and lake volume V in 10^6 m3, published as a 90 % prediction interval about a factor of ten either side. Costa offers that equation for reconstructing past peaks; where lives are at risk he recommends the envelope curves of historic failures, and the top of this interval can lie above his envelope for constructed dams. Rise time is one third of the total; no routing, no sediment, no progressive erosion. It is a shape, not a breach model.
* the secondary-surge arrival translates that peak downstream at a constant celerity. It is not
  a solved flood routing, and it ignores attenuation, so it **over-states** the surge downstream.

Deposit depths are the ensemble median and 95th percentile per chainage bin over
230 valid members, read from `reports/runout/superseded/cascade_v0_2026-09-03.json`. A bin's deposit depth is the deepest cell anywhere across the 3 km wide corridor, so it can be debris left on the valley side that never reached the river.
Dam height, lake, breach and surge use the 95th percentile, so they are an upper case rather than
a central one.

## Damming sites

The ensemble's member profiles are not available, and the superseded report holds deposit depths at its own seven sites only. So these are still the seven sites the old rule picked, which favoured steep reaches rather than confined ones. The most confined reaches are listed further down without damming numbers.

Breach peaks are the regression's central value with its 90 % prediction interval, to two
significant figures. The interval covers the scatter of the regression only, not the uncertainty
in the deposit, the dam height or the lake. `p50` and `p95` are the deposit depths and the damming
index at each. `*` marks a peak for a dam and lake smaller or larger than any behind the
regression.

**"At least" marks a lake that reaches the edge of the modelled corridor.** Its volume is a lower
bound, and so are the peak, both ends of the peak's range, and the drain times in the JSON. The top
of that range is not an upper bound.

"Envelope" is Costa's (1985) equation 9, the most that any of 29 constructed dams released for the
same height and volume. Where lives are at risk Costa recommends such envelope curves rather than
the regression. The top of the interval is above the envelope at 7 of 7
sites. It is not cut there, because the nine landslide dams behind it do not support a tighter
bound.

Depths and heights are in m, lakes in 10^6 m3, peaks and envelopes in m3/s.

| km | Channel | p50 | p95 | Index p50 | Index p95 | Dam | Lake | Peak | Envelope |
|---|---|---|---|---|---|---|---|---|---|
| 1.6 | 127 | 2.3 | 6.0 | 0.02 | 0.05 | 6 | 0.00917 | 52 (3 to 850) * | 320 |
| 3.9 | 44 | 44.1 | 61.2 | 1.00 | 1.38 | 61 | 1.8 | 1,400 (130 to 14,000) | 9,100 |
| 7.9 | 52 | 43.5 | 187.1 | 0.84 | 3.60 | 187 | 44.1 (at least) | at least 8,700 (at least 810 to at least 95,000) | 61,000 (at least) |
| 10.1 | 113 | 51.3 | 133.1 | 0.45 | 1.17 | 133 | 22.1 | 5,600 (540 to 59,000) | 39,000 |
| 12.4 | 96 | 20.7 | 98.6 | 0.21 | 1.03 | 99 | 11.9 | 3,800 (370 to 39,000) | 26,000 |
| 15.4 | 36 | 0.0 | 37.1 | 0.00 | 1.03 | 37 | 3.21 | 1,400 (140 to 15,000) | 9,400 |
| 19.4 | 50 | 0.0 | 71.3 | 0.00 | 1.43 | 71 | 8.43 | 2,800 (280 to 29,000) | 19,000 |

## How much the bank search distance matters

Channel depth, and the index at the 95th-percentile deposit, looking for a bank within 150, 300
and 600 m. The dam, lake and breach do not depend on it: a dam is capped only by the valley's
depth within 600 m.

| Chainage (km) | Within 150 m | Within 300 m | Within 600 m |
|---|---|---|---|
| 1.6 | 127 m, 0.05 | 172 m, 0.04 | 478 m, 0.01 |
| 3.9 | 44 m, 1.38 | 108 m, 0.57 | 278 m, 0.22 |
| 7.9 | 52 m, 3.60 | 117 m, 1.60 | 272 m, 0.69 |
| 10.1 | 113 m, 1.17 | 237 m, 0.56 | 465 m, 0.29 |
| 12.4 | 96 m, 1.03 | 222 m, 0.44 | 444 m, 0.22 |
| 15.4 | 36 m, 1.03 | 167 m, 0.22 | 419 m, 0.09 |
| 19.4 | 50 m, 1.43 | 188 m, 0.38 | 346 m, 0.21 |

## The most confined reaches on the corrected measure

| Chainage (km) | Channel (m) |
|---|---|
| 1.4 | 129 |
| 6.1 | 120 |
| 10.4 | 116 |
| 14.6 | 150 |
| 17.1 | 95 |
| 24.6 | 109 |
| 28.1 | 118 |
| 32.6 | 137 |
| 36.9 | 121 |
| 40.1 | 91 |
| 44.6 | 128 |
| 51.1 | 105 |

## Secondary-surge arrivals from the three most upstream sites

Minutes after the breach begins, not after the detachment. Celerity is 1.5 √(g H) with H the dam
height, so a taller dam gives an earlier arrival. "At least" applies to the peak only.

| Dam at (km) | Transect | Travel (min) | Celerity (m/s) | Peak (m3/s) |
|---|---|---|---|---|
| 1.6 | `rasuwagadhi-gyirong` | 22.0 | 11.5 | 52 (3 to 850) * |
| 1.6 | `syabrubesi` | 42.6 | 11.5 | 52 (3 to 850) * |
| 1.6 | `betrawati` | 87.8 | 11.5 | 52 (3 to 850) * |
| 1.6 | `galchhi` | 137.8 | 11.5 | 52 (3 to 850) * |
| 3.9 | `rasuwagadhi-gyirong` | 5.9 | 36.7 | 1,400 (130 to 14,000) |
| 3.9 | `syabrubesi` | 12.4 | 36.7 | 1,400 (130 to 14,000) |
| 3.9 | `betrawati` | 26.5 | 36.7 | 1,400 (130 to 14,000) |
| 3.9 | `galchhi` | 42.2 | 36.7 | 1,400 (130 to 14,000) |
| 7.9 | `rasuwagadhi-gyirong` | 2.3 | 64.3 | at least 8,700 (at least 810 to at least 95,000) |
| 7.9 | `syabrubesi` | 6.0 | 64.3 | at least 8,700 (at least 810 to at least 95,000) |
| 7.9 | `betrawati` | 14.1 | 64.3 | at least 8,700 (at least 810 to at least 95,000) |
| 7.9 | `galchhi` | 23.1 | 64.3 | at least 8,700 (at least 810 to at least 95,000) |

## What changed from the superseded report

The version of 2026-09-03 is kept at `reports/runout/superseded/cascade_v0_2026-09-03.json` and
`reports/runout/superseded/CASCADE_V0_2026-09-03.md`. It measured channel depth as the river's own
descent over the 1.5 km upstream, computed every lake as if the bed sloped at 1 %, and took breach
peaks from two constants that match no published regression. All values are at the 95th-percentile
deposit; the deposits themselves are the same.

Dam height used to be capped at that channel depth and is now capped at the valley's depth within
600 m. The dam is taller than before at km 10.1, 12.4, so secondary surges from
there also travel faster than in the old report.

| Chainage (km) | Channel (m) | Index | Lake (10^6 m3) | Breach peak (m3/s) |
|---|---|---|---|---|
| 1.6 | 823 → 127 | 0.01 → 0.05 | 0.109 → 0.00917 | 100 → 52 |
| 3.9 | 285 → 44 | 0.21 → 1.38 | 11.2 → 1.8 | 25,000 → 1,400 |
| 7.9 | 470 → 52 | 0.40 → 3.60 | 105 → at least 44.1 | 350,000 → at least 8,700 |
| 10.1 | 69 → 113 | 1.94 → 1.17 | 14.2 → 22.1 | 33,000 → 5,600 |
| 12.4 | 83 → 96 | 1.18 → 1.03 | 20.9 → 11.9 | 52,000 → 3,800 |
| 15.4 | 162 → 36 | 0.23 → 1.03 | 4.12 → 3.21 | 7,600 → 1,400 |
| 19.4 | 71 → 50 | 1.01 → 1.43 | 15 → 8.43 | 35,000 → 2,800 |
