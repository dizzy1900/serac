# M2 force-history inversion — Taan Fiord (Tyndall Glacier) rock avalanche, 17 October 2015

- Target id: `taan-fiord-2015` (reproduction)
- Origin: 2015-10-18T05:18:36+00:00
- Nominal source: 60.1737, -141.1822
- Config hash: `23940c90b4c80612fb1364b097a18c83cad7820e392cef383be21afd1b61276e`
- Wall clock: 89.2 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass damages the Green's functions: what it moves to before t = 0 is dropped, and its edge handling distorts what is kept. How far this shifts the results of recorded events is not known. See known gap 82 in `RELEASE_STATUS.md`.**

## Station geometry

9 stations / 15 channels, azimuthal gap 129 deg, distance 0.55-7.73 deg, median pre-event SNR 2.90.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `AK.BAGL..LHE` | 0.55 | 305 | 1.07e-05 | 1.74 |
| `AK.BAGL..LHN` | 0.55 | 305 | 7.25e-06 | 0.86 |
| `AK.BAGL..LHZ` | 0.55 | 305 | 2.41e-06 | 1.93 |
| `AK.GRNC..LHE` | 0.63 | 333 | 6.91e-06 | 1.09 |
| `AK.GRNC..LHN` | 0.63 | 333 | 8.34e-06 | 1.32 |
| `AK.GRNC..LHZ` | 0.63 | 333 | 1.46e-06 | 3.11 |
| `AK.LOGN..LHE` | 0.66 | 8 | 7.73e-06 | 3.19 |
| `AK.LOGN..LHN` | 0.66 | 8 | 3.83e-06 | 1.47 |
| `AK.LOGN..LHZ` | 0.66 | 8 | 2.01e-06 | 4.26 |
| `AK.CYK..LHZ` | 0.66 | 263 | 2.49e-06 | 3.23 |
| `AK.BCP..LHZ` | 0.81 | 105 | 5.43e-06 | 1.71 |
| `AK.PNL..LHZ` | 1.03 | 119 | 4.25e-06 | 2.96 |
| `TA.N31M..LHZ` | 2.95 | 61 | 1.80e-06 | 7.12 |
| `US.EGAK.00.LHZ` | 4.62 | 0 | 6.39e-07 | 2.90 |
| `AK.SII..LHZ` | 7.73 | 248 | 6.65e-07 | 4.58 |

## Refusal tests (config 0.3)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 9 stations / 15 channels, azimuthal gap 129 deg, distance 0.55-7.73 deg, median pre-event SNR 2.90 |
| R2 fit | pass | variance reduction 0.638 weighted and 0.588 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.550 (floor 0.20) |
| R4 support | pass | 9 station(s) predicted at 0.20 or better, gap 129 deg (need 5 within 200) |
| R5 amplitude | pass | peak force 2.02e+11 N is 27.4 times the median of 13 noise windows (need 5 times, 5 windows) |

12 of 27 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `TA.N31M` | 0.80 | +1 |
| `AK.PNL` | 0.79 | +0 |
| `AK.BCP` | 0.65 | -1 |
| `AK.SII` | 0.56 | +2 |
| `AK.CYK` | 0.56 | -1 |
| `AK.GRNC` | 0.55 | +0 |
| `AK.LOGN` | 0.47 | -2 |
| `AK.BAGL` | 0.46 | +0 |
| `US.EGAK` | 0.31 | +3 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.367; peak force at other gate thresholds 1.5: 2.01e+11 N, 3: 2.02e+11 N.

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 1.45e+11 / **1.94e+11** / 2.44e+11 N |
| Impulse | 1.97e+12 / **2.65e+12** / 4.01e+12 N s |
| Duration, 5-95 % of cumulative squared force (**not validated**) | 182 / **216** / 235 s |
| Force azimuth | 257 / **279** / 295 deg from north |
| **Mass** | 7.43e+09 / **4.62e+10** / 2.01e+11 kg |

- Location: 60.1198, -141.2183 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 15.6 km)
- Variance reduction: 0.642
- Azimuthal gap: 129 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, lambda 55.41 from the L-curve corner

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 5.63e+10 | 9.63e+10 | 2.01e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 7.43e+09 | 2.22e+10 | 5.07e+10 | `assumed_range` |

Consistency ratio (A/B on the medians): **4.34** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 46 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [5.63e+10, 2.01e+11] kg and seismic_impulse (impulse_over_velocity) gave [7.43e+09, 5.07e+10] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 4.34 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 4.34). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 720 m and runout 1600 m (esec-taan). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
10. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
11. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
12. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
13. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
14. Onset threshold 5% of peak force; acceleration phase measured as 101 s.
15. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
16. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- AK.BCP..LHE: window is 0.43 times its noise, under 2; dropped
- AK.BCP..LHN: window is 0.24 times its noise, under 2; dropped
- AK.CYK..LHE: window is 0.88 times its noise, under 2; dropped
- AK.CYK..LHN: window is 0.57 times its noise, under 2; dropped
- AK.PNL..LHE: window is 0.74 times its noise, under 2; dropped
- AK.PNL..LHN: window is 1.73 times its noise, under 2; dropped
- AK.SII..LHE: window is 1.00 times its noise, under 2; dropped
- AK.SII..LHN: window is 1.67 times its noise, under 2; dropped
- TA.N31M..LHE: window is 0.97 times its noise, under 2; dropped
- TA.N31M..LHN: window is 1.30 times its noise, under 2; dropped
- US.EGAK.00.LH1: window is 1.32 times its noise, under 2; dropped
- US.EGAK.00.LH2: window is 1.29 times its noise, under 2; dropped
- Force azimuth 282 deg; the mass moved towards 176 deg, which is the bearing the DEM profile follows.
- No DEM crop is committed for taan-fiord-2015, so the DEM-trajectory mass estimator falls back to a published fall height and runout.

## Timings

| stage | seconds |
|---|---:|
| prepare | 11.67 |
| gridearch | 1.09 |
| final_inversion | 0.92 |
| support | 0.25 |
| diagnostics | 1.31 |
| terrain | 0.00 |
| bootstrap | 73.90 |
| **total wall clock** | **89.16** |

## Disagreement

- higman-2018: "These findings, combined with the seismologically determined force history, further suggested a slide mass of 1–1.5 × 10 11 kg." (1e+11-1.5e+11 kg)

serac's own interval is 7.43e+09 to 2.01e+11 kg (median 4.62e+10 kg).

Against published mass, higman-2018 (1e+11-1.5e+11 kg): the intervals overlap, and serac's median is 0.38 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-taan` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Taan Fjord IRIS/EarthScope Exotic Seismic Events Catalog (ESEC); fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via not resolved
- `higman-2018` — Higman, B. et al. (2018) The 2015 landslide and tsunami in Taan Fiord, Alaska Scientific Reports doi:10.1038/s41598-018-30475-w; fetched 2026-09-03, sha256 `da031fc43b6517c2...`, DOI resolved via crossref

