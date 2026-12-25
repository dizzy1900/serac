# M2 force-history inversion — Bingham Canyon Mine rock avalanche 1, 11 April 2013

- Target id: `bingham-canyon-2013-1` (reproduction)
- Origin: 2013-04-11T03:30:24+00:00
- Nominal source: 40.5319, -112.1488
- Config hash: `23940c90b4c80612fb1364b097a18c83cad7820e392cef383be21afd1b61276e`
- Wall clock: 83.3 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass damages the Green's functions: what it moves to before t = 0 is dropped, and its edge handling distorts what is kept. How far this shifts the results of recorded events is not known. See known gap 82 in `RELEASE_STATUS.md`.**

## Station geometry

8 stations / 15 channels, azimuthal gap 76 deg, distance 0.61-5.04 deg, median pre-event SNR 3.07.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `US.DUG.00.LH1` | 0.61 | 237 | 6.63e-06 | 3.04 |
| `US.DUG.00.LH2` | 0.61 | 237 | 4.18e-06 | 3.34 |
| `US.DUG.00.LHZ` | 0.61 | 237 | 5.70e-06 | 3.07 |
| `US.HWUT.00.LHE` | 1.16 | 22 | 3.35e-06 | 1.61 |
| `US.HWUT.00.LHN` | 1.16 | 22 | 2.19e-06 | 4.72 |
| `US.HWUT.00.LHZ` | 1.16 | 22 | 2.34e-06 | 1.33 |
| `US.ELK.00.LHZ` | 2.36 | 276 | 1.37e-06 | 7.16 |
| `US.BW06.00.LHZ` | 2.96 | 40 | 1.34e-06 | 2.23 |
| `TA.O20A..LHE` | 3.01 | 96 | 2.16e-06 | 2.14 |
| `TA.O20A..LHN` | 3.01 | 96 | 2.44e-06 | 1.80 |
| `TA.O20A..LHZ` | 3.01 | 96 | 1.82e-06 | 8.54 |
| `XT.D01..LHE` | 3.32 | 340 | 3.49e-06 | 0.82 |
| `XT.D01..LHZ` | 3.32 | 340 | 1.42e-06 | 5.34 |
| `XT.D05..LHZ` | 3.97 | 324 | 1.19e-06 | 3.27 |
| `US.WUAZ.00.LHZ` | 5.04 | 173 | 2.15e-06 | 10.04 |

## Refusal tests (config 0.3)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 8 stations / 15 channels, azimuthal gap 76 deg, distance 0.61-5.04 deg, median pre-event SNR 3.07 |
| R2 fit | pass | variance reduction 0.739 weighted and 0.657 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.629 (floor 0.20) |
| R4 support | pass | 8 station(s) predicted at 0.20 or better, gap 76 deg (need 5 within 200) |
| R5 amplitude | pass | peak force 1.60e+11 N is 17.6 times the median of 13 noise windows (need 5 times, 5 windows) |

12 of 27 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `US.BW06` | 0.82 | -1 |
| `US.DUG` | 0.77 | -1 |
| `TA.O20A` | 0.71 | -1 |
| `US.ELK` | 0.64 | +0 |
| `US.WUAZ` | 0.58 | +4 |
| `US.HWUT` | 0.39 | -1 |
| `XT.D05` | 0.37 | +4 |
| `XT.D01` | 0.33 | +3 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.419; peak force at other gate thresholds 1.5: 1.60e+11 N, 3: 1.63e+11 N.

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 1.37e+11 / **1.61e+11** / 2.09e+11 N |
| Impulse | 1.36e+12 / **1.93e+12** / 7.83e+12 N s |
| Duration, 5-95 % of cumulative squared force (**not validated**) | 54 / **59** / 142 s |
| Force azimuth | 103 / **202** / 302 deg from north |
| **Mass** | 1.33e+10 / **5.63e+10** / 2.46e+11 kg |

- Location: 40.5679, -112.2435 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 13.4 km)
- Variance reduction: 0.738
- Azimuthal gap: 76 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, lambda 55.41 from the L-curve corner

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 7.74e+10 | 1.14e+11 | 2.46e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 1.33e+10 | 2.77e+10 | 7.59e+10 | `assumed_range` |

Consistency ratio (A/B on the medians): **4.13** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 57 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [7.74e+10, 2.46e+11] kg and seismic_impulse (impulse_over_velocity) gave [1.33e+10, 7.59e+10] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 4.13 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 4.13). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. No DEM crop covers this runout, so the path angle is atan(H/L) from a published fall height 850 m and runout 2950 m (esec-bingham-1). This is a weaker input than a terrain profile and AEff.basis records it as assumed_range rather than dem_trajectory.
10. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
11. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
12. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
13. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
14. Onset threshold 5% of peak force; acceleration phase measured as 94 s.
15. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
16. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- US.BW06.00.LHE: window is 0.57 times its noise, under 2; dropped
- US.BW06.00.LHN: window is 0.93 times its noise, under 2; dropped
- US.ELK.00.LH1: window is 1.30 times its noise, under 2; dropped
- US.ELK.00.LH2: window is 1.29 times its noise, under 2; dropped
- US.MVCO.00.LH1: window is 1.32 times its noise, under 2; dropped
- US.MVCO.00.LH2: window is 0.96 times its noise, under 2; dropped
- US.MVCO.00.LHZ: window is 1.37 times its noise, under 2; dropped
- US.WUAZ.00.LH1: window is 1.41 times its noise, under 2; dropped
- US.WUAZ.00.LH2: window is 1.60 times its noise, under 2; dropped
- XT.D01..LHN: window is 1.17 times its noise, under 2; dropped
- XT.D05..LHE: window is 0.81 times its noise, under 2; dropped
- XT.D05..LHN: window is 1.28 times its noise, under 2; dropped
- Force azimuth 196 deg; the mass moved towards 58 deg, which is the bearing the DEM profile follows.
- No DEM crop is committed for bingham-canyon-2013-1, so the DEM-trajectory mass estimator falls back to a published fall height and runout.

## Timings

| stage | seconds |
|---|---:|
| prepare | 12.87 |
| gridearch | 1.88 |
| final_inversion | 1.00 |
| support | 0.20 |
| diagnostics | 1.62 |
| terrain | 0.00 |
| bootstrap | 65.74 |
| **total wall clock** | **83.33** |

## Disagreement

- esec-bingham-1: "ESEC event 20 'Bingham Canyon Mine 1 - rock avalanche': Mass 70000000000.00000, MassLow 56000000000.00000, MassHigh 84000000000.00000 kg; Volume 30000000.00000 m3; DOI 10.17611/DP/14768841." (5.6e+10-8.4e+10 kg)

serac's own interval is 1.33e+10 to 2.46e+11 kg (median 5.63e+10 kg).

Against published mass, esec-bingham-1 (5.6e+10-8.4e+10 kg): the intervals overlap, and serac's median is 0.82 times the geometric centre of the published interval.

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `esec-bingham-1` — EarthScope Data Products (2025) Exotic Seismic Events Catalog entry: Bingham Canyon Mine 1 - rock avalanche IRIS/EarthScope Exotic Seismic Events Catalog (ESEC) doi:10.17611/DP/14768841; fetched 2026-09-03, sha256 `f4e107f36118481f...`, DOI resolved via datacite

