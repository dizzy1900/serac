# M2 force-history inversion — Taan Fiord (Tyndall Glacier) rock avalanche, 17 October 2015

- Target id: `taan-fiord-2015` (reproduction)
- Origin: 2015-10-18T05:18:36+00:00
- Nominal source: 60.1737, -141.1822
- Config hash: `ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258`
- Wall clock: 15.5 s
- Status: **failed**

## Station geometry

10 stations / 30 channels, azimuthal gap 120 deg, distance 0.55-6.97 deg, median pre-event SNR 1.77.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `AK.BAGL..LHE` | 0.55 | 305 | 1.10e-05 | 1.77 |
| `AK.BAGL..LHN` | 0.55 | 305 | 7.24e-06 | 0.88 |
| `AK.BAGL..LHZ` | 0.55 | 305 | 2.41e-06 | 1.99 |
| `AK.GRNC..LHE` | 0.63 | 333 | 6.86e-06 | 1.01 |
| `AK.GRNC..LHN` | 0.63 | 333 | 8.31e-06 | 1.32 |
| `AK.GRNC..LHZ` | 0.63 | 333 | 1.46e-06 | 3.25 |
| `AK.LOGN..LHE` | 0.66 | 8 | 7.62e-06 | 3.98 |
| `AK.LOGN..LHN` | 0.66 | 8 | 3.63e-06 | 2.35 |
| `AK.LOGN..LHZ` | 0.66 | 8 | 2.01e-06 | 4.03 |
| `AK.CYK..LHE` | 0.66 | 263 | 9.37e-06 | 0.83 |
| `AK.CYK..LHN` | 0.66 | 263 | 7.86e-06 | 1.39 |
| `AK.CYK..LHZ` | 0.66 | 263 | 2.47e-06 | 3.45 |
| `AK.BCP..LHE` | 0.81 | 105 | 4.29e-06 | 1.40 |
| `AK.BCP..LHN` | 0.81 | 105 | 1.47e-06 | 0.82 |
| `AK.BCP..LHZ` | 0.81 | 105 | 5.41e-06 | 1.77 |
| `AT.YKU2..BHE` | 1.01 | 130 | 2.78e-06 | 0.80 |
| `AT.YKU2..BHN` | 1.01 | 130 | 4.07e-06 | 1.19 |
| `AT.YKU2..BHZ` | 1.01 | 130 | 3.72e-06 | 2.96 |
| `CN.YUK7..HHE` | 1.55 | 75 | 1.76e-05 | 0.69 |
| `CN.YUK7..HHN` | 1.55 | 75 | 3.21e-05 | 0.53 |
| `CN.YUK7..HHZ` | 1.55 | 75 | 2.86e-06 | 2.57 |
| `CN.YUK6..HHE` | 1.59 | 60 | 5.88e-06 | 1.77 |
| `CN.YUK6..HHN` | 1.59 | 60 | 7.82e-06 | 1.96 |
| `CN.YUK6..HHZ` | 1.59 | 60 | 2.78e-06 | 4.46 |
| `CN.YUK4..HHE` | 1.81 | 44 | 3.06e-07 | 1.72 |
| `CN.YUK4..HHN` | 1.81 | 44 | 2.67e-07 | 1.66 |
| `CN.YUK4..HHZ` | 1.81 | 44 | 2.20e-06 | 5.58 |
| `AT.OHAK..BHE` | 6.97 | 250 | 2.45e-05 | 22.94 |
| `AT.OHAK..BHN` | 6.97 | 250 | 2.72e-05 | 8.66 |
| `AT.OHAK..BHZ` | 6.97 | 250 | 1.03e-06 | 10.96 |

## Refusal

REFUSED: the best-fitting trial location explains only 0.169 of the data variance, below the floor of 0.20; 10 stations / 30 channels, azimuthal gap 120 deg, distance 0.55-6.97 deg, median pre-event SNR 1.77. A least-squares inversion of records that do not contain the signal still returns a smooth force history with a clean envelope, and an amplitude set by noise rather than by the event, so serac reports nothing. serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event.

The geometry was not the problem here. What failed is the fit: the best trial location does not explain enough of the recorded variance for the amplitude to be set by the event rather than by noise. Least squares does not announce this -- it returns a smooth force history with a well-formed envelope either way -- which is why the floor is a hard threshold checked before anything is published.

**This is a marginal refusal**: 0.169 against a floor of 0.20. The floor was fixed before this run and has not been moved. It is stated plainly because a threshold that gets relaxed when a particular event falls just below it is not a threshold.

The contract makes the refusal structural rather than editorial: a `status="failed"` history may not carry a location, a mass or any force samples.

## Disagreement

- higman-2018: "These findings, combined with the seismologically determined force history, further suggested a slide mass of 1–1.5 × 10 11 kg." (1e+11-1.5e+11 kg)

serac produced no estimate for this event -- see the refusal above -- so there is no number to compare. A published figure existing does not make serac's silence wrong, and serac's silence does not make the published figure wrong.

