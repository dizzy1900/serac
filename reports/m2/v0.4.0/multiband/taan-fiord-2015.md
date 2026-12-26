# M2 force-history inversion — Taan Fiord (Tyndall Glacier) rock avalanche, 17 October 2015

- Target id: `taan-fiord-2015` (reproduction)
- Origin: 2015-10-18T05:18:36+00:00
- Nominal source: 60.1737, -141.1822
- Config hash: `18b8da7e5263afeff0f2451024fe32626312e50a23bb234bb0cf678cf5149128`
- Wall clock: 143.8 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is not sealed and has not been validated against events.**

## Station geometry

9 stations / 19 channels, azimuthal gap 120 deg, distance 0.55-6.97 deg, median pre-event SNR 2.89.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `AK.BAGL..LHE` | 0.55 | 305 | 1.07e-05 | 1.74 |
| `AK.BAGL..LHN` | 0.55 | 305 | 7.25e-06 | 0.86 |
| `AK.BAGL..LHZ` | 0.55 | 305 | 2.41e-06 | 1.93 |
| `AK.GRNC..LHE` | 0.63 | 333 | 6.91e-06 | 1.09 |
| `AK.GRNC..LHN` | 0.63 | 333 | 8.34e-06 | 1.32 |
| `AK.GRNC..LHZ` | 0.63 | 333 | 1.46e-06 | 3.11 |
| `AK.LOGN..LHE` | 0.66 | 8 | 7.73e-06 | 3.18 |
| `AK.LOGN..LHN` | 0.66 | 8 | 3.83e-06 | 1.47 |
| `AK.LOGN..LHZ` | 0.66 | 8 | 2.01e-06 | 4.26 |
| `AK.CYK..LHZ` | 0.66 | 263 | 2.49e-06 | 3.23 |
| `AK.BCP..LHZ` | 0.81 | 105 | 5.43e-06 | 1.71 |
| `AT.YKU2..BHZ` | 1.01 | 130 | 3.72e-06 | 2.89 |
| `CN.YUK6..HHE` | 1.59 | 60 | 5.91e-06 | 1.49 |
| `CN.YUK6..HHN` | 1.59 | 60 | 7.84e-06 | 1.91 |
| `CN.YUK6..HHZ` | 1.59 | 60 | 2.78e-06 | 3.83 |
| `CN.YUK4..HHZ` | 1.81 | 44 | 2.16e-06 | 5.07 |
| `AT.OHAK..BHE` | 6.97 | 250 | 2.49e-05 | 7.82 |
| `AT.OHAK..BHN` | 6.97 | 250 | 2.77e-05 | 6.25 |
| `AT.OHAK..BHZ` | 6.97 | 250 | 1.04e-06 | 10.52 |

## Refusal tests (config 0.4)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 9 stations / 19 channels, azimuthal gap 120 deg, distance 0.55-6.97 deg, median pre-event SNR 2.89 |
| R2 fit | pass | variance reduction 0.499 weighted and 0.451 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.438 (floor 0.20) |
| R4 support | pass | 8 station(s) predicted at 0.20 or better, gap 132 deg (need 5 within 200) |
| R5 amplitude | pass | peak force 3.46e+11 N is 10.9 times the median of 13 noise windows (need 5 times, 5 windows) |

11 of 30 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `AT.YKU2` | 0.86 | +0 |
| `AK.BCP` | 0.68 | -1 |
| `AK.GRNC` | 0.58 | +0 |
| `AK.CYK` | 0.57 | -1 |
| `AK.LOGN` | 0.55 | +0 |
| `AK.BAGL` | 0.49 | +0 |
| `CN.YUK6` | 0.37 | +1 |
| `CN.YUK4` | 0.32 | +1 |
| `AT.OHAK` | 0.02 | +3 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate -0.272; peak force at other gate thresholds 1.5: 3.46e+11 N, 3: 3.40e+11 N.

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 2.26e+11 / **3.36e+11** / 5.45e+11 N |
| Impulse | 9.12e+12 / **2.32e+13** / 4.49e+13 N s |
| Duration, 5-95 % of cumulative squared force (**not validated**) | 177 / **189** / 210 s |
| Force azimuth | 102 / **156** / 210 deg from north |
| **Mass** | 4.96e+10 / **1.71e+11** / 4.85e+11 kg |

- Location: 60.1737, -141.1460 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 12.6 km)
- Variance reduction: 0.497
- Azimuthal gap: 120 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, zero net impulse, lambda 55.41 from the largest marginal likelihood

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 8.57e+10 | 1.7e+11 | 4.1e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 4.96e+10 | 1.71e+11 | 4.85e+11 | `assumed_range` |

Consistency ratio (A/B on the medians): **1.00**

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 47 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [8.57e+10, 4.10e+11] kg and seismic_impulse (impulse_over_velocity) gave [4.96e+10, 4.85e+11] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 1.00 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
6. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
7. g = 9.81 m/s^2.
8. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 720 m and runout 1600 m (esec-taan). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
9. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
10. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
11. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
12. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
13. Acceleration phase taken as twice the time the momentum takes from half its peak to its peak: 114 s.
14. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
15. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- AK.BCP..LHE: window is 0.43 times its noise, under 2; dropped
- AK.BCP..LHN: window is 0.24 times its noise, under 2; dropped
- AK.CYK..LHE: window is 0.88 times its noise, under 2; dropped
- AK.CYK..LHN: window is 0.57 times its noise, under 2; dropped
- AT.YKU2..BHE: window is 0.48 times its noise, under 2; dropped
- AT.YKU2..BHN: window is 0.52 times its noise, under 2; dropped
- CN.YUK4..HHE: window is 1.49 times its noise, under 2; dropped
- CN.YUK4..HHN: window is 1.49 times its noise, under 2; dropped
- CN.YUK7..HHE: window is 0.46 times its noise, under 2; dropped
- CN.YUK7..HHN: window is 1.24 times its noise, under 2; dropped
- CN.YUK7..HHZ: window is 1.24 times its noise, under 2; dropped
- Force azimuth 153 deg; the mass moved towards 333 deg, which is the bearing the DEM profile follows.
- No DEM crop is committed for taan-fiord-2015, so the DEM-trajectory mass estimator falls back to a published fall height and runout.

## Timings

| stage | seconds |
|---|---:|
| prepare | 11.29 |
| gridearch | 2.24 |
| final_inversion | 1.03 |
| support | 0.60 |
| diagnostics | 2.44 |
| terrain | 0.00 |
| bootstrap | 126.16 |
| **total wall clock** | **143.77** |

## Disagreement

- higman-2018: "These findings, combined with the seismologically determined force history, further suggested a slide mass of 1–1.5 × 10 11 kg." (1e+11-1.5e+11 kg)

serac's own interval is 4.96e+10 to 4.85e+11 kg (median 1.71e+11 kg).

Against published mass, higman-2018 (1e+11-1.5e+11 kg): the intervals overlap, and serac's median is 1.39 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-taan` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Taan Fjord IRIS/EarthScope Exotic Seismic Events Catalog (ESEC); fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via not resolved
- `higman-2018` — Higman, B. et al. (2018) The 2015 landslide and tsunami in Taan Fiord, Alaska Scientific Reports doi:10.1038/s41598-018-30475-w; fetched 2026-09-03, sha256 `da031fc43b6517c2...`, DOI resolved via crossref

