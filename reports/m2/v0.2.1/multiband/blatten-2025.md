# M2 force-history inversion — Blatten / Birch Glacier collapse, 28 May 2025

- Target id: `blatten-2025` (new event)
- Origin: 2025-05-28T13:24:26.162933+00:00
- Nominal source: 46.4042, 7.8362
- Config hash: `ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258`
- Wall clock: 302.2 s
- Status: **computed**

**Do not rely on any force, mass or bearing here. In every M2 version so far the band-pass damages the Green's functions: what it moves to before t = 0 is dropped, and its edge handling distorts what is kept. How far this shifts the results of recorded events is not known. See known gap 82 in `RELEASE_STATUS.md`.**

> **Exploratory, not validated.** Added by hand after the run. The sealed configuration computes
> only two of the three published reproductions its gate requires. The two mass estimators below
> disagree by a factor of 5.9 and the terrain solve failed. This mass must not feed M4 or M5.

## Station geometry

10 stations / 30 channels, azimuthal gap 101 deg, distance 0.61-1.69 deg, median pre-event SNR 1.80.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `9O.DIV07..HHE` | 0.61 | 144 | 1.33e-05 | 1.36 |
| `9O.DIV07..HHN` | 0.61 | 144 | 6.85e-06 | 1.47 |
| `9O.DIV07..HHZ` | 0.61 | 144 | 1.78e-06 | 2.40 |
| `FR.OGVA.00.HHE` | 0.80 | 265 | 1.92e-06 | 2.34 |
| `FR.OGVA.00.HHN` | 0.80 | 265 | 1.40e-06 | 1.50 |
| `FR.OGVA.00.HHZ` | 0.80 | 265 | 1.45e-06 | 2.77 |
| `FR.OGSI.00.HHE` | 0.83 | 245 | 1.59e-06 | 1.98 |
| `FR.OGSI.00.HHN` | 0.83 | 245 | 1.69e-06 | 1.09 |
| `FR.OGSI.00.HHZ` | 0.83 | 245 | 9.20e-07 | 1.20 |
| `CH.MUGIO..LHE` | 0.97 | 120 | 5.41e-06 | 0.84 |
| `CH.MUGIO..LHN` | 0.97 | 120 | 2.37e-05 | 1.73 |
| `CH.MUGIO..LHZ` | 0.97 | 120 | 1.42e-06 | 4.20 |
| `MN.TUE..LHE` | 1.05 | 86 | 1.31e-06 | 1.21 |
| `MN.TUE..LHN` | 1.05 | 86 | 1.19e-06 | 1.28 |
| `MN.TUE..LHZ` | 1.05 | 86 | 1.28e-06 | 8.35 |
| `CH.BRANT..LHE` | 1.08 | 300 | 1.95e-05 | 0.96 |
| `CH.BRANT..LHN` | 1.08 | 300 | 1.14e-05 | 1.26 |
| `CH.BRANT..LHZ` | 1.08 | 300 | 5.76e-06 | 2.19 |
| `FR.OG02.00.HHE` | 1.15 | 258 | 3.63e-06 | 1.01 |
| `FR.OG02.00.HHN` | 1.15 | 258 | 1.67e-06 | 1.87 |
| `FR.OG02.00.HHZ` | 1.15 | 258 | 9.87e-07 | 3.05 |
| `CH.SLE..LHE` | 1.43 | 18 | 3.08e-06 | 2.23 |
| `CH.SLE..LHN` | 1.43 | 18 | 1.28e-05 | 2.75 |
| `CH.SLE..LHZ` | 1.43 | 18 | 8.91e-07 | 4.15 |
| `CH.LIENZ..LHE` | 1.44 | 51 | 1.17e-05 | 1.37 |
| `CH.LIENZ..LHN` | 1.44 | 51 | 1.48e-05 | 1.97 |
| `CH.LIENZ..LHZ` | 1.44 | 51 | 2.33e-06 | 2.13 |
| `CH.FUORN..LHE` | 1.69 | 82 | 1.89e-06 | 0.76 |
| `CH.FUORN..LHN` | 1.69 | 82 | 1.85e-06 | 0.83 |
| `CH.FUORN..LHZ` | 1.69 | 82 | 1.01e-06 | 5.47 |

## Result

| quantity | p05 / **p50** / p95 |
|---|---|
| Peak force | 5.44e+10 / **6.35e+10** / 7.65e+10 N |
| Impulse | 6.22e+11 / **8.51e+11** / 1.72e+12 N s |
| Duration | 270 / **294** / 297 s |
| Force azimuth | 300 / **321** / 345 deg from north |
| **Mass** | 2.12e+09 / **1.99e+10** / 1.23e+11 kg |

- Location: 46.4042, 7.7841 (depth 1.0 km, method `gsf_grid_search`, grid 2 km, resolution radius 11.7 km)
- Variance reduction: 0.388
- Azimuthal gap: 101 deg
- Regularisation: second-difference Tikhonov, order 2, zero endpoints, lambda 34.55 from the L-curve corner

### The two mass estimators

| estimator | method | p05 (kg) | p50 (kg) | p95 (kg) | a_eff basis |
|---|---|---:|---:|---:|---|
| dem_trajectory | `fmax_over_aeff` | 2.08e+10 | 4.84e+10 | 1.23e+11 | `assumed_range` |
| seismic_impulse | `impulse_over_velocity` | 2.12e+09 | 8.17e+09 | 2.78e+10 | `assumed_range` |

Consistency ratio (A/B on the medians): **5.92** — outside [1/3, 3].

The published interval is the **union** of the two, not their average.

### Modelled Green's functions

- Earth model: `prem_a_20s` via IRIS Syngine
- Band: 20-150 s at dt = 1 s
- 43 cached sets, recorded as `provenance: derived` (ADR-0016); they are modelled physics, never observations, and are never published on the bus.

### Uncertainty

200 bootstrap draws (seed 20260903) resampling stations, band_limits, lambda, source_depth, friction.

### Assumptions behind the mass

1. Published interval is the UNION of two estimators, not their average: dem_trajectory (fmax_over_aeff) gave [2.08e+10, 1.23e+11] kg and seismic_impulse (impulse_over_velocity) gave [2.12e+09, 2.78e+10] kg.
2. Consistency ratio M(dem_trajectory) / M(seismic_impulse) = 5.92 on the medians.
3. The two estimators are NOT independent: both divide by an effective acceleration built from the same Coulomb friction range. They differ in the force functional (peak versus integral) and in the source of the path geometry (terrain versus waveform), so agreement is evidence but not proof.
4. The median is the geometric mean of the two estimators' medians, which is a summary of two methods rather than a measurement.
5. The estimators disagree by more than a factor of three (ratio 5.92). This is reported, not reconciled: the union interval is correspondingly wide and the mass should be treated as order-of-magnitude only.
6. M = F_max / a_eff with a_eff = g sin(theta) (1 - phi): a rigid block on a planar slope under Coulomb friction, which ignores internal deformation, entrainment and any change of basal resistance along the path.
7. Basal friction is expressed as phi = mu / tan(theta), sampled uniformly over [0.2, 0.8]. Friction below the apparent (Heim-ratio) friction is what makes the mass accelerate at all; an absolute coefficient is not used because one larger than tan(theta) describes a mass that cannot move. The range is not calibrated to any event in this repository.
8. g = 9.81 m/s^2.
9. DEM trajectory solve failed and was not used: the inverted trajectory neither descends nor travels; no terrain solution exists
10. DEGRADED: neither a usable DEM profile nor a published fall height and runout was available, so the path angle falls back to the force history itself -- the same geometry estimator B uses. The two estimators are then no longer independent in their geometry and their consistency ratio measures only the difference between a peak-force and an impulse functional.
11. M = max|integral F dt| / (a_eff * t_acc): the peak of the running impulse is the slide's peak momentum M*v_max, and v_max is taken as a_eff times the time from onset to that peak.
12. The path angle comes from the force history alone -- theta = atan(|F_vertical| / |F_horizontal|) at the instant of peak horizontal force -- so this estimator uses no DEM, no catalogue and no published geometry.
13. Basal friction as a fraction of tan(theta) sampled uniformly over [0.2, 0.8].
14. Constant a_eff through the acceleration phase, which a real slide on changing terrain does not have.
15. Onset threshold 5% of peak force; acceleration phase measured as 90 s.
16. Intervals are bootstrap percentiles over 200 draws resampling stations, band corners, lambda, source depth and friction; they are a spread over analyst choices, not a posterior.
17. Nothing here resamples the 1-D Earth model: a different model would move the answer by an amount this bootstrap cannot see.

### Notes from the run

- Force azimuth 324 deg; the mass moved towards 360 deg, which is the bearing the DEM profile follows.

## Timings

| stage | seconds |
|---|---:|
| prepare | 7.18 |
| gridearch | 27.70 |
| final_inversion | 2.21 |
| terrain | 77.40 |
| bootstrap | 187.60 |
| **total wall clock** | **302.18** |

## Disagreement

- EGU 2026 abstract egu26-3801: 'buried the village of Blatten under 9 million m3 of ice and rock'.
- EGU 2026 abstract egu26-6599: 'a volume of approximately 10 million cubic meters'.
- Both are conference abstracts, which the serac event library does not treat as qualifying for a best value.

serac's own interval is 2.12e+09 to 1.23e+11 kg (median 1.99e+10 kg).

This section states the numeric relationship and stops there. serac's estimate rests on assumptions listed above that the published figures do not share, and no parameter was adjusted after seeing these numbers.

## Sources

- `sed-blatten-origin` — Swiss Seismological Service (SED) at ETH Zurich (2025) Swiss Seismological Service earthquake catalogue: 28 May 2025 Goppenstein VS landslide, origin 2025-05-28T13:24:26.162933+00:00, event type landslide Swiss Seismological Service (SED) at ETH Zurich, fdsnws-event doi:10.12686/sed/networks/ch; fetched 2026-09-03, sha256 `90319461066b894f...`, DOI resolved via datacite

