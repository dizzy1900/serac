# M2 force-history inversion — Lamplugh Glacier rock avalanche, 28 June 2016

- Target id: `lamplugh-glacier-2016` (reproduction)
- Origin: 2016-06-28T16:20:48+00:00
- Nominal source: 58.7792, -136.8883
- Config hash: `0786ff226580597bd3db2014ac4ea3da78c72520cd46aa5e9925d31c69cd2978`
- Wall clock: 40.0 s
- Status: **failed**

## Station geometry

10 stations / 30 channels, azimuthal gap 128 deg, distance 1.06-4.92 deg, median pre-event SNR 3.52.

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
| `ZQ.GAGA..HH2` | 1.53 | 102 | 2.64e-08 | 0.72 |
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

## Refusal

REFUSED: the best-fitting trial location explains only 0.116 of the data variance, below the floor of 0.20; 10 stations / 30 channels, azimuthal gap 128 deg, distance 1.06-4.92 deg, median pre-event SNR 3.52. A least-squares inversion of records that do not contain the signal still returns a smooth force history with a clean envelope, and an amplitude set by noise rather than by the event, so serac reports nothing. serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event.

The geometry was not the problem here. What failed is the fit: the best trial location does not explain enough of the recorded variance for the amplitude to be set by the event rather than by noise. Least squares does not announce this -- it returns a smooth force history with a well-formed envelope either way -- which is why the floor is a hard threshold checked before anything is published.

The contract makes the refusal structural rather than editorial: a `status="failed"` history may not carry a location, a mass or any force samples.

## Disagreement

- esec-lamplugh: "ESEC event 81 'Lamplugh Glacier main - rock avalanche': Mass 141000000000.00000, MassLow 134000000000.00000 kg; Volume 64900000.00000 m3." (1.34e+11-1.41e+11 kg)

serac produced no estimate for this event -- see the refusal above -- so there is no number to compare. A published figure existing does not make serac's silence wrong, and serac's silence does not make the published figure wrong.

