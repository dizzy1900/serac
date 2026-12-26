# M2 force-history inversion — Langtang / Lhende Khola cascade, 26 August 2026

- Target id: `langtang-lhende-2026` (new event)
- Origin: 2026-08-26T02:52:10+00:00
- Nominal source: 28.2710, 85.5150
- Config hash: `ae7fffbba166f01f2a925184a607b35108a428ff0c4699169a1821e3b1043258`
- Wall clock: 24.7 s
- Status: **failed**

## Station geometry

10 stations / 28 channels, azimuthal gap 131 deg, distance 0.51-14.83 deg, median pre-event SNR 7.50.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `NK.KKN..BHN` | 0.51 | 204 | 6.84e-05 | 5.73 |
| `NK.KKN..BHZ` | 0.51 | 204 | 8.91e-05 | 7.45 |
| `IN.SHL..HHE` | 6.27 | 114 | 1.88e-05 | 9.01 |
| `IN.SHL..HHN` | 6.27 | 114 | 8.97e-06 | 3.72 |
| `IN.SHL..HHZ` | 6.27 | 114 | 1.12e-05 | 24.52 |
| `MM.NGU..HHE` | 11.06 | 127 | 1.20e-05 | 3.96 |
| `MM.NGU..HHN` | 11.06 | 127 | 1.47e-05 | 8.07 |
| `MM.NGU..HHZ` | 11.06 | 127 | 4.53e-06 | 41.13 |
| `II.NIL.10.LH1` | 11.80 | 300 | 1.28e-05 | 3.34 |
| `II.NIL.10.LH2` | 11.80 | 300 | 8.04e-06 | 6.47 |
| `II.NIL.10.LHZ` | 11.80 | 300 | 7.42e-06 | 71.24 |
| `MM.TGI..HHE` | 12.87 | 123 | 7.19e-06 | 6.05 |
| `MM.TGI..HHN` | 12.87 | 123 | 8.82e-06 | 2.63 |
| `MM.TGI..HHZ` | 12.87 | 123 | 4.01e-06 | 29.34 |
| `TJ.MURGB.00.HHN` | 13.81 | 319 | 5.90e-05 | 1.38 |
| `TJ.MURGB.00.HHZ` | 13.81 | 319 | 1.27e-05 | 2.17 |
| `TM.MHIT.00.HHE` | 14.46 | 125 | 6.07e-06 | 2.71 |
| `TM.MHIT.00.HHN` | 14.46 | 125 | 6.18e-06 | 1.65 |
| `TM.MHIT.00.HHZ` | 14.46 | 125 | 3.01e-06 | 15.77 |
| `KC.MRZ1..LHE` | 14.66 | 343 | 3.38e-06 | 23.09 |
| `KC.MRZ1..LHN` | 14.66 | 343 | 1.38e-06 | 22.35 |
| `KC.MRZ1..LHZ` | 14.66 | 343 | 2.77e-06 | 57.28 |
| `TJ.SAREZ.00.HHE` | 14.78 | 316 | 1.51e-05 | 36.23 |
| `TJ.SAREZ.00.HHN` | 14.78 | 316 | 2.13e-05 | 2.97 |
| `TJ.SAREZ.00.HHZ` | 14.78 | 316 | 1.54e-05 | 1.58 |
| `TJ.MANEM.00.HHE` | 14.83 | 312 | 9.76e-06 | 81.11 |
| `TJ.MANEM.00.HHN` | 14.83 | 312 | 1.00e-05 | 31.25 |
| `TJ.MANEM.00.HHZ` | 14.83 | 312 | 5.83e-06 | 7.55 |

## Refusal

REFUSED: the best-fitting trial location explains only 0.164 of the data variance, below the floor of 0.20; 10 stations / 28 channels, azimuthal gap 131 deg, distance 0.51-14.83 deg, median pre-event SNR 7.50. A least-squares inversion of records that do not contain the signal still returns a smooth force history with a clean envelope, and an amplitude set by noise rather than by the event, so serac reports nothing. serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event.

The geometry was not the problem here. What failed is the fit: the best trial location does not explain enough of the recorded variance for the amplitude to be set by the event rather than by noise. Least squares does not announce this -- it returns a smooth force history with a well-formed envelope either way -- which is why the floor is a hard threshold checked before anything is published.

**This is a marginal refusal**: 0.164 against a floor of 0.20. The floor was fixed before this run and has not been moved. It is stated plainly because a threshold that gets relaxed when a particular event falls just below it is not a threshold.

The contract makes the refusal structural rather than editorial: a `status="failed"` history may not carry a location, a mass or any force samples.

## Disagreement

- Mohd. Farooq Azam (ICIMOD), quoted by the Kathmandu Post (2026-08-28), gave a preliminary source volume of 100-200 million m3.
- The same report cites Planet Labs imagery analysis for a fall height of about 1200 m, and Azam for about 1000 m.
- These are press-attributed preliminary figures. No peer-reviewed volume or mass existed for this event as of September 2026.

serac produced no estimate for this event -- see the refusal above -- so there is no number to compare. A published figure existing does not make serac's silence wrong, and serac's silence does not make the published figure wrong.

