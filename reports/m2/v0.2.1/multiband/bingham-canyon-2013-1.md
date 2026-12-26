# M2 force-history inversion — Bingham Canyon Mine rock avalanche 1, 11 April 2013

- Target id: `bingham-canyon-2013-1` (reproduction)
- Origin: 2013-04-11T03:30:24+00:00
- Nominal source: 40.5319, -112.1488
- Config hash: `ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258`
- Wall clock: 140.6 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass damages the Green's functions: what it moves to before t = 0 is dropped, and its edge handling distorts what is kept. How far this shifts the results of recorded events is not known. See known gap 82 in `RELEASE_STATUS.md`.**

## Station geometry

10 stations / 30 channels, azimuthal gap 99 deg, distance 0.61-2.96 deg, median pre-event SNR 2.01.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `US.DUG.00.LH1` | 0.61 | 237 | 6.62e-06 | 2.80 |
| `US.DUG.00.LH2` | 0.61 | 237 | 4.19e-06 | 3.47 |
| `US.DUG.00.LHZ` | 0.61 | 237 | 5.70e-06 | 3.08 |
| `UU.MPU.01.HHE` | 0.65 | 142 | 2.33e-06 | 1.62 |
| `UU.MPU.01.HHN` | 0.65 | 142 | 3.37e-06 | 1.33 |
| `UU.MPU.01.HHZ` | 0.65 | 142 | 2.38e-06 | 7.86 |
| `UU.BGU.01.HHE` | 0.77 | 300 | 5.08e-06 | 0.98 |
| `UU.BGU.01.HHN` | 0.77 | 300 | 4.74e-06 | 2.43 |
| `UU.BGU.01.HHZ` | 0.77 | 300 | 2.82e-06 | 1.44 |
| `UU.SPU.01.HHE` | 0.81 | 344 | 2.94e-06 | 0.89 |
| `UU.SPU.01.HHN` | 0.81 | 344 | 4.14e-06 | 1.05 |
| `UU.SPU.01.HHZ` | 0.81 | 344 | 1.76e-06 | 10.78 |
| `UU.TCU.01.HHE` | 0.81 | 44 | 2.77e-06 | 2.06 |
| `UU.TCU.01.HHN` | 0.81 | 44 | 1.87e-06 | 0.61 |
| `UU.TCU.01.HHZ` | 0.81 | 44 | 1.07e-06 | 1.14 |
| `US.HWUT.00.LHE` | 1.16 | 22 | 3.36e-06 | 1.61 |
| `US.HWUT.00.LHN` | 1.16 | 22 | 2.20e-06 | 4.82 |
| `US.HWUT.00.LHZ` | 1.16 | 22 | 2.35e-06 | 1.52 |
| `UU.TCRU.01.HHE` | 1.93 | 187 | 3.35e-06 | 2.84 |
| `UU.TCRU.01.HHN` | 1.93 | 187 | 4.44e-06 | 0.89 |
| `UU.TCRU.01.HHZ` | 1.93 | 187 | 3.69e-06 | 4.04 |
| `US.ELK.00.LH1` | 2.36 | 276 | 2.10e-06 | 1.16 |
| `US.ELK.00.LH2` | 2.36 | 276 | 1.96e-06 | 6.12 |
| `US.ELK.00.LHZ` | 2.36 | 276 | 1.38e-06 | 6.98 |
| `US.AHID.00.LHE` | 2.37 | 19 | 1.11e-05 | 1.62 |
| `US.AHID.00.LHN` | 2.37 | 19 | 9.92e-06 | 2.76 |
| `US.AHID.00.LHZ` | 2.37 | 19 | 1.69e-06 | 2.26 |
| `US.BW06.00.LHE` | 2.96 | 40 | 3.92e-06 | 1.97 |
| `US.BW06.00.LHN` | 2.96 | 40 | 6.68e-06 | 5.96 |
| `US.BW06.00.LHZ` | 2.96 | 40 | 1.34e-06 | 1.90 |

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 9e+10 / **1.13e+11** / 1.49e+11 N |
| Impulse | 9.81e+11 / **1.51e+12** / 2.51e+12 N s |
| Duration | 179 / **291** / 296 s |
| Force azimuth | 164 / **191** / 223 deg from north |
| **Mass** | 1.14e+10 / **4.64e+10** / 1.87e+11 kg |

- Location: 40.5319, -112.1961 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 14.1 km)
- Variance reduction: 0.379
- Azimuthal gap: 99 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, lambda 55.41 from the L-curve corner

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 5.15e+10 | 8.55e+10 | 1.87e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 1.14e+10 | 2.51e+10 | 5.19e+10 | `assumed_range` |

Consistency ratio (A/B on the medians): **3.40** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 53 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [5.15e+10, 1.87e+11] kg and seismic_impulse (impulse_over_velocity) gave [1.14e+10, 5.19e+10] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 3.40 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 3.40). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 850 m and runout 2950 m (esec-bingham-1). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
10. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
11. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
12. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
13. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
14. Onset threshold 5% of peak force; acceleration phase measured as 90 s.
15. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
16. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- Force azimuth 191 deg; the mass moved towards 353 deg, which is the bearing the DEM profile follows.
- No DEM crop is committed for bingham-canyon-2013-1, so the DEM-trajectory mass estimator falls back to a published fall height and runout.

## Timings

| stage | seconds |
|---|---:|
| prepare | 0.73 |
| gridearch | 13.93 |
| final_inversion | 1.44 |
| terrain | 0.00 |
| bootstrap | 124.48 |
| **total wall clock** | **140.60** |

## Disagreement

- esec-bingham-1: "ESEC event 20 'Bingham Canyon Mine 1 - rock avalanche': Mass 70000000000.00000, MassLow 56000000000.00000, MassHigh 84000000000.00000 kg; Volume 30000000.00000 m3; DOI 10.17611/DP/14768841." (5.6e+10-8.4e+10 kg)

serac's own interval is 1.14e+10 to 1.87e+11 kg (median 4.64e+10 kg).

Against published mass, esec-bingham-1 (5.6e+10-8.4e+10 kg): the intervals overlap, and serac's median is 0.68 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-bingham-1` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Bingham Canyon Mine 1 - rock avalanche IRIS/EarthScope Exotic Seismic Events Catalog (ESEC) doi:10.17611/DP/14768841; fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via datacite

