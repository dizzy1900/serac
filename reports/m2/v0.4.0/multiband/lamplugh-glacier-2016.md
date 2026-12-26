# M2 force-history inversion — Lamplugh Glacier rock avalanche, 28 June 2016

- Target id: `lamplugh-glacier-2016` (reproduction)
- Origin: 2016-06-28T16:20:48+00:00
- Nominal source: 58.7792, -136.8883
- Config hash: `18b8da7e5263afeff0f2451024fe32626312e50a23bb234bb0cf678cf5149128`
- Wall clock: 136.9 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is not sealed and has not been validated against events.**

## Station geometry

10 stations / 17 channels, azimuthal gap 128 deg, distance 1.06-4.92 deg, median pre-event SNR 6.46.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `AT.SKAG..BHE` | 1.06 | 49 | 7.39e-06 | 1.59 |
| `AT.SKAG..BHN` | 1.06 | 49 | 6.67e-06 | 6.46 |
| `AT.SKAG..BHZ` | 1.06 | 49 | 8.16e-06 | 5.01 |
| `AK.BESE..LHZ` | 1.08 | 100 | 5.69e-06 | 6.13 |
| `TA.P30M..LHN` | 1.35 | 358 | 7.46e-06 | 5.56 |
| `TA.P30M..LHZ` | 1.35 | 358 | 1.02e-05 | 7.14 |
| `AK.JIS..LHZ` | 1.41 | 110 | 4.09e-06 | 9.70 |
| `ZQ.GAGA..HH1` | 1.53 | 102 | 4.43e-05 | 23.45 |
| `AK.PNL..LHE` | 1.57 | 306 | 1.20e-05 | 0.62 |
| `AK.PNL..LHN` | 1.57 | 306 | 9.47e-06 | 1.51 |
| `AK.PNL..LHZ` | 1.57 | 306 | 8.90e-06 | 21.72 |
| `TA.P32M..LHZ` | 1.82 | 62 | 6.27e-06 | 7.32 |
| `AT.SIT..BHZ` | 1.92 | 154 | 2.17e-06 | 8.39 |
| `TA.O30N..LHE` | 2.04 | 11 | 2.09e-06 | 1.88 |
| `TA.O30N..LHN` | 2.04 | 11 | 6.11e-06 | 5.08 |
| `TA.O30N..LHZ` | 2.04 | 11 | 8.17e-06 | 13.41 |
| `AT.MID..BHZ` | 4.92 | 282 | 2.28e-06 | 14.56 |

## Refusal tests (config 0.4)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 10 stations / 17 channels, azimuthal gap 128 deg, distance 1.06-4.92 deg, median pre-event SNR 6.46 |
| R2 fit | pass | variance reduction 0.684 weighted and 0.638 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.630 (floor 0.20) |
| R4 support | pass | 8 station(s) predicted at 0.20 or better, gap 128 deg (need 5 within 200) |
| R5 amplitude | pass | peak force 4.14e+11 N is 6.3 times the median of 13 noise windows (need 5 times, 5 windows) |

11 of 28 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `TA.P32M` | 0.92 | +1 |
| `AK.JIS` | 0.90 | -1 |
| `TA.P30M` | 0.88 | -1 |
| `AK.BESE` | 0.87 | +0 |
| `AT.MID` | 0.77 | +0 |
| `TA.O30N` | 0.77 | +0 |
| `AT.SIT` | 0.76 | +0 |
| `AT.SKAG` | 0.62 | +0 |
| `AK.PNL` | 0.15 | +0 |
| `ZQ.GAGA` | -0.01 | +4 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.483; peak force at other gate thresholds 1.5: 4.14e+11 N, 3: 4.41e+11 N.

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 3.29e+11 / **4.21e+11** / 5.27e+11 N |
| Impulse | 6.29e+12 / **1.02e+13** / 2.04e+13 N s |
| Duration, 5-95 % of cumulative squared force (**not validated**) | 119 / **166** / 192 s |
| Force azimuth | 120 / **217** / 359 deg from north |
| **Mass** | 3.95e+10 / **2.73e+11** / 1.19e+12 kg |

- Location: 58.6892, -136.8883 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 9.0 km)
- Variance reduction: 0.683
- Azimuthal gap: 128 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, zero net impulse, lambda 34.55 from the largest marginal likelihood

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 3.44e+11 | 5.74e+11 | 1.19e+12 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 3.95e+10 | 1.3e+11 | 3.69e+11 | `assumed_range` |

Consistency ratio (A/B on the medians): **4.41** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 48 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [3.44e+11, 1.19e+12] kg and seismic_impulse (impulse_over_velocity) gave [3.95e+10, 3.69e+11] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 4.41 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 4.41). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 1620 m and runout 10500 m (esec-lamplugh). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
10. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
11. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
12. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
13. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
14. Acceleration phase taken as twice the time the momentum takes from half its peak to its peak: 32 s.
15. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
16. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- ZQ.GAGA..HH2: peak amplitude 8.789e-03 m is 1210x the median; dropped as a glitch
- ZQ.GAGA..HHZ: peak amplitude 7.217e-03 m is 993x the median; dropped as a glitch
- AK.BESE..LHE: window is 0.98 times its noise, under 2; dropped
- AK.BESE..LHN: window is 0.96 times its noise, under 2; dropped
- AK.JIS..LHE: window is 0.66 times its noise, under 2; dropped
- AK.JIS..LHN: window is 1.32 times its noise, under 2; dropped
- AT.MID..BHE: window is 1.55 times its noise, under 2; dropped
- AT.MID..BHN: window is 1.41 times its noise, under 2; dropped
- AT.SIT..BHE: window is 1.00 times its noise, under 2; dropped
- AT.SIT..BHN: window is 1.18 times its noise, under 2; dropped
- TA.P30M..LHE: window is 1.18 times its noise, under 2; dropped
- TA.P32M..LHE: window is 1.49 times its noise, under 2; dropped
- TA.P32M..LHN: window is 1.38 times its noise, under 2; dropped
- Force azimuth 155 deg; the mass moved towards 335 deg, which is the bearing the DEM profile follows.
- Leaving out one station turns the runout bearing by up to 179 deg, more than 30, so no terrain profile was drawn along it.

## Timings

| stage | seconds |
|---|---:|
| prepare | 11.25 |
| gridearch | 2.60 |
| final_inversion | 1.26 |
| support | 0.65 |
| diagnostics | 2.21 |
| terrain | 0.00 |
| bootstrap | 118.90 |
| **total wall clock** | **136.90** |

## Disagreement

- esec-lamplugh: "ESEC event 81 'Lamplugh Glacier main - rock avalanche': Mass 141000000000.00000, MassLow 134000000000.00000 kg; Volume 64900000.00000 m3." (1.34e+11-1.41e+11 kg)

serac's own interval is 3.95e+10 to 1.19e+12 kg (median 2.73e+11 kg).

Against published mass, esec-lamplugh (1.34e+11-1.41e+11 kg): the intervals overlap, and serac's median is 1.99 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-lamplugh` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Lamplugh Glacier main IRIS/EarthScope Exotic Seismic Events Catalog (ESEC); fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via not resolved

