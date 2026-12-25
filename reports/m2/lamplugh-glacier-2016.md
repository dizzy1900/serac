# M2 force-history inversion — Lamplugh Glacier rock avalanche, 28 June 2016

- Target id: `lamplugh-glacier-2016` (reproduction)
- Origin: 2016-06-28T16:20:48+00:00
- Nominal source: 58.7792, -136.8883
- Config hash: `ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258`
- Wall clock: 152.9 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass damages the Green's functions: what it moves to before t = 0 is dropped, and its edge handling distorts what is kept. How far this shifts the results of recorded events is not known. See known gap 82 in `RELEASE_STATUS.md`.**

## Station geometry

10 stations / 29 channels, azimuthal gap 128 deg, distance 1.06-4.92 deg, median pre-event SNR 3.57.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `AT.SKAG..BHE` | 1.06 | 49 | 7.39e-06 | 1.72 |
| `AT.SKAG..BHN` | 1.06 | 49 | 6.64e-06 | 5.16 |
| `AT.SKAG..BHZ` | 1.06 | 49 | 8.16e-06 | 4.84 |
| `AK.BESE..LHE` | 1.08 | 100 | 8.69e-06 | 2.32 |
| `AK.BESE..LHN` | 1.08 | 100 | 2.58e-05 | 3.46 |
| `AK.BESE..LHZ` | 1.08 | 100 | 5.69e-06 | 5.94 |
| `TA.P30M..LHE` | 1.35 | 358 | 1.34e-06 | 3.57 |
| `TA.P30M..LHN` | 1.35 | 358 | 7.46e-06 | 5.34 |
| `TA.P30M..LHZ` | 1.35 | 358 | 1.02e-05 | 7.11 |
| `AK.JIS..LHE` | 1.41 | 110 | 7.07e-06 | 7.82 |
| `AK.JIS..LHN` | 1.41 | 110 | 5.07e-06 | 2.47 |
| `AK.JIS..LHZ` | 1.41 | 110 | 4.10e-06 | 10.57 |
| `ZQ.GAGA..HH1` | 1.53 | 102 | 1.10e-06 | 0.98 |
| `ZQ.GAGA..HHZ` | 1.53 | 102 | 6.69e-07 | 0.90 |
| `AK.PNL..LHE` | 1.57 | 306 | 1.05e-05 | 0.77 |
| `AK.PNL..LHN` | 1.57 | 306 | 9.59e-06 | 1.18 |
| `AK.PNL..LHZ` | 1.57 | 306 | 6.27e-06 | 9.64 |
| `TA.P32M..LHE` | 1.82 | 62 | 3.20e-06 | 3.05 |
| `TA.P32M..LHN` | 1.82 | 62 | 7.12e-06 | 2.97 |
| `TA.P32M..LHZ` | 1.82 | 62 | 6.27e-06 | 8.63 |
| `AT.SIT..BHE` | 1.92 | 154 | 3.62e-06 | 3.59 |
| `AT.SIT..BHN` | 1.92 | 154 | 4.74e-06 | 2.42 |
| `AT.SIT..BHZ` | 1.92 | 154 | 2.16e-06 | 7.91 |
| `TA.O30N..LHE` | 2.04 | 11 | 2.09e-06 | 1.53 |
| `TA.O30N..LHN` | 2.04 | 11 | 6.11e-06 | 5.07 |
| `TA.O30N..LHZ` | 2.04 | 11 | 8.17e-06 | 13.94 |
| `AT.MID..BHE` | 4.92 | 282 | 1.03e-05 | 0.66 |
| `AT.MID..BHN` | 4.92 | 282 | 8.80e-06 | 0.65 |
| `AT.MID..BHZ` | 4.92 | 282 | 2.28e-06 | 18.43 |

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 1.68e+11 / **2.4e+11** / 3.94e+11 N |
| Impulse | 2.4e+12 / **4.48e+12** / 7.95e+12 N s |
| Duration | 251 / **294** / 298 s |
| Force azimuth | 138 / **165** / 179 deg from north |
| **Mass** | 1.19e+10 / **1.26e+11** / 8.46e+11 kg |

- Location: 58.7252, -136.8536 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 9.0 km)
- Variance reduction: 0.361
- Azimuthal gap: 128 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, lambda 21.54 from the L-curve corner

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 1.8e+11 | 3.52e+11 | 8.46e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 1.19e+10 | 4.48e+10 | 1.38e+11 | `assumed_range` |

Consistency ratio (A/B on the medians): **7.85** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 48 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [1.80e+11, 8.46e+11] kg and seismic_impulse (impulse_over_velocity) gave [1.19e+10, 1.38e+11] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 7.85 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 7.85). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 1620 m and runout 10500 m (esec-lamplugh). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
10. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
11. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
12. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
13. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
14. Onset threshold 5% of peak force; acceleration phase measured as 76 s.
15. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
16. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- ZQ.GAGA..HH2: peak amplitude 2.637e-08 m is 0.0042 of the median; dropped as near-dead
- Force azimuth 159 deg; the mass moved towards 178 deg, which is the bearing the DEM profile follows.
- No DEM crop is committed for lamplugh-glacier-2016, so the DEM-trajectory mass estimator falls back to a published fall height and runout.

## Timings

| stage | seconds |
|---|---:|
| prepare | 1.17 |
| gridearch | 12.40 |
| final_inversion | 1.40 |
| terrain | 0.00 |
| bootstrap | 137.88 |
| **total wall clock** | **152.88** |

## Disagreement

- esec-lamplugh: "ESEC event 81 'Lamplugh Glacier main - rock avalanche': Mass 141000000000.00000, MassLow 134000000000.00000 kg; Volume 64900000.00000 m3." (1.34e+11-1.41e+11 kg)

serac's own interval is 1.19e+10 to 8.46e+11 kg (median 1.26e+11 kg).

Against published mass, esec-lamplugh (1.34e+11-1.41e+11 kg): the intervals overlap, and serac's median is 0.91 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-lamplugh` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Lamplugh Glacier main IRIS/EarthScope Exotic Seismic Events Catalog (ESEC); fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via not resolved

