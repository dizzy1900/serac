# M2 force-history inversion — Bingham Canyon Mine rock avalanche 1, 11 April 2013

- Target id: `bingham-canyon-2013-1` (reproduction)
- Origin: 2013-04-11T03:30:24+00:00
- Nominal source: 40.5319, -112.1488
- Config hash: `18b8da7e5263afeff0f2451024fe32626312e50a23bb234bb0cf678cf5149128`
- Wall clock: 136.4 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is not sealed and has not been validated against events.**

## Station geometry

8 stations / 17 channels, azimuthal gap 102 deg, distance 0.61-2.96 deg, median pre-event SNR 2.23.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `US.DUG.00.LH1` | 0.61 | 237 | 6.63e-06 | 3.04 |
| `US.DUG.00.LH2` | 0.61 | 237 | 4.18e-06 | 3.34 |
| `US.DUG.00.LHZ` | 0.61 | 237 | 5.70e-06 | 3.07 |
| `UU.MPU.01.HHE` | 0.65 | 142 | 2.29e-06 | 1.68 |
| `UU.MPU.01.HHN` | 0.65 | 142 | 3.36e-06 | 1.33 |
| `UU.MPU.01.HHZ` | 0.65 | 142 | 2.38e-06 | 8.27 |
| `UU.BGU.01.HHE` | 0.77 | 300 | 5.86e-06 | 0.86 |
| `UU.BGU.01.HHN` | 0.77 | 300 | 4.77e-06 | 1.94 |
| `UU.BGU.01.HHZ` | 0.77 | 300 | 2.80e-06 | 1.30 |
| `UU.SPU.01.HHN` | 0.81 | 344 | 4.15e-06 | 1.10 |
| `UU.SPU.01.HHZ` | 0.81 | 344 | 1.76e-06 | 8.14 |
| `US.HWUT.00.LHE` | 1.16 | 22 | 3.35e-06 | 1.61 |
| `US.HWUT.00.LHN` | 1.16 | 22 | 2.19e-06 | 4.72 |
| `US.HWUT.00.LHZ` | 1.16 | 22 | 2.34e-06 | 1.33 |
| `UU.TCRU.01.HHZ` | 1.93 | 187 | 3.70e-06 | 4.50 |
| `US.ELK.00.LHZ` | 2.36 | 276 | 1.37e-06 | 7.16 |
| `US.BW06.00.LHZ` | 2.96 | 40 | 1.34e-06 | 2.23 |

## Refusal tests (config 0.4)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 8 stations / 17 channels, azimuthal gap 102 deg, distance 0.61-2.96 deg, median pre-event SNR 2.23 |
| R2 fit | pass | variance reduction 0.643 weighted and 0.577 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.452 (floor 0.20) |
| R4 support | pass | 7 station(s) predicted at 0.20 or better, gap 147 deg (need 5 within 200) |
| R5 amplitude | pass | peak force 1.85e+11 N is 5.3 times the median of 13 noise windows (need 5 times, 5 windows) |

13 of 30 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `US.DUG` | 0.78 | +1 |
| `US.ELK` | 0.68 | +2 |
| `US.BW06` | 0.68 | +1 |
| `US.HWUT` | 0.47 | +1 |
| `UU.BGU` | 0.45 | +1 |
| `UU.TCRU` | 0.44 | +4 |
| `UU.SPU` | 0.26 | -2 |
| `UU.MPU` | -0.13 | -2 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.344; peak force at other gate thresholds 1.5: 1.84e+11 N, 3: 2.10e+11 N.

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 1.41e+11 / **1.88e+11** / 2.97e+11 N |
| Impulse | 3.05e+12 / **6.82e+12** / 1.72e+13 N s |
| Duration, 5-95 % of cumulative squared force (**not validated**) | 96.7 / **186** / 217 s |
| Force azimuth | 28 / **137** / 232 deg from north |
| **Mass** | 2.57e+10 / **1.1e+11** / 2.97e+11 kg |

- Location: 40.5319, -112.1961 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 14.1 km)
- Variance reduction: 0.641
- Azimuthal gap: 102 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, zero net impulse, lambda 55.41 from the largest marginal likelihood

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 8.17e+10 | 1.39e+11 | 2.97e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 2.57e+10 | 8.64e+10 | 2.55e+11 | `assumed_range` |

Consistency ratio (A/B on the medians): **1.61**

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 47 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [8.17e+10, 2.97e+11] kg and seismic_impulse (impulse_over_velocity) gave [2.57e+10, 2.55e+11] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 1.61 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
6. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
7. g = 9.81 m/s^2.
8. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 850 m and runout 2950 m (esec-bingham-1). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
9. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
10. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
11. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
12. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
13. Acceleration phase taken as twice the time the momentum takes from half its peak to its peak: 136 s.
14. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
15. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- US.AHID.00.LHE: window is 1.42 times its noise, under 2; dropped
- US.AHID.00.LHN: window is 1.29 times its noise, under 2; dropped
- US.AHID.00.LHZ: window is 1.92 times its noise, under 2; dropped
- US.BW06.00.LHE: window is 0.57 times its noise, under 2; dropped
- US.BW06.00.LHN: window is 0.93 times its noise, under 2; dropped
- US.ELK.00.LH1: window is 1.30 times its noise, under 2; dropped
- US.ELK.00.LH2: window is 1.29 times its noise, under 2; dropped
- UU.SPU.01.HHE: window is 1.98 times its noise, under 2; dropped
- UU.TCRU.01.HHE: window is 0.87 times its noise, under 2; dropped
- UU.TCRU.01.HHN: window is 1.99 times its noise, under 2; dropped
- UU.TCU.01.HHE: window is 1.59 times its noise, under 2; dropped
- UU.TCU.01.HHN: window is 0.90 times its noise, under 2; dropped
- UU.TCU.01.HHZ: window is 1.25 times its noise, under 2; dropped
- Force azimuth 163 deg; the mass moved towards 343 deg, which is the bearing the DEM profile follows.
- Leaving out one station turns the runout bearing by up to 38 deg, more than 30, so no terrain profile was drawn along it.

## Timings

| stage | seconds |
|---|---:|
| prepare | 11.27 |
| gridearch | 2.70 |
| final_inversion | 1.18 |
| support | 0.57 |
| diagnostics | 2.58 |
| terrain | 0.00 |
| bootstrap | 118.06 |
| **total wall clock** | **136.38** |

## Disagreement

- esec-bingham-1: "ESEC event 20 'Bingham Canyon Mine 1 - rock avalanche': Mass 70000000000.00000, MassLow 56000000000.00000, MassHigh 84000000000.00000 kg; Volume 30000000.00000 m3; DOI 10.17611/DP/14768841." (5.6e+10-8.4e+10 kg)

serac's own interval is 2.57e+10 to 2.97e+11 kg (median 1.1e+11 kg).

Against published mass, esec-bingham-1 (5.6e+10-8.4e+10 kg): the intervals overlap, and serac's median is 1.60 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-bingham-1` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Bingham Canyon Mine 1 - rock avalanche IRIS/EarthScope Exotic Seismic Events Catalog (ESEC) doi:10.17611/DP/14768841; fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via datacite

