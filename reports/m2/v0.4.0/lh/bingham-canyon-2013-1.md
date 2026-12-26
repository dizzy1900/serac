# M2 force-history inversion — Bingham Canyon Mine rock avalanche 1, 11 April 2013

- Target id: `bingham-canyon-2013-1` (reproduction)
- Origin: 2013-04-11T03:30:24+00:00
- Nominal source: 40.5319, -112.1488
- Config hash: `18b8da7e5263afeff0f2451024fe32626312e50a23bb234bb0cf678cf5149128`
- Wall clock: 25.3 s
- Status: **failed**

**Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is not sealed and has not been validated against events.**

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

## Refusal tests (config 0.4)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 8 stations / 15 channels, azimuthal gap 76 deg, distance 0.61-5.04 deg, median pre-event SNR 3.07 |
| R2 fit | pass | variance reduction 0.740 weighted and 0.660 with equal channel weights (floor 0.20 for both) |
| R3 prediction | pass | leave-one-station-out variance reduction 0.630 (floor 0.20) |
| R4 support | pass | 8 station(s) predicted at 0.20 or better, gap 76 deg (need 5 within 200) |
| R5 amplitude | **FAIL** | peak force 1.89e+11 N is 4.5 times the median of 13 noise windows (need 5 times, 5 windows) |

12 of 27 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `US.BW06` | 0.83 | -1 |
| `US.DUG` | 0.79 | -1 |
| `TA.O20A` | 0.72 | -1 |
| `US.ELK` | 0.65 | +0 |
| `US.WUAZ` | 0.58 | +4 |
| `XT.D05` | 0.37 | +4 |
| `US.HWUT` | 0.34 | -1 |
| `XT.D01` | 0.34 | +3 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.423; peak force at other gate thresholds 1.5: 1.89e+11 N, 3: 1.92e+11 N.

## Refusal

REFUSED: R5 amplitude: peak force 1.89e+11 N is 4.5 times the median of 13 noise windows (need 5 times, 5 windows). serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event. US.BW06.00.LHE: window is 0.57 times its noise, under 2; dropped US.BW06.00.LHN: window is 0.93 times its noise, under 2; dropped US.ELK.00.LH1: window is 1.30 times its noise, under 2; dropped US.ELK.00.LH2: window is 1.29 times its noise, under 2; dropped US.MVCO.00.LH1: window is 1.32 times its noise, under 2; dropped US.MVCO.00.LH2: window is 0.96 times its noise, under 2; dropped US.MVCO.00.LHZ: window is 1.37 times its noise, under 2; dropped US.WUAZ.00.LH1: window is 1.41 times its noise, under 2; dropped US.WUAZ.00.LH2: window is 1.60 times its noise, under 2; dropped XT.D01..LHN: window is 1.17 times its noise, under 2; dropped XT.D05..LHE: window is 0.81 times its noise, under 2; dropped XT.D05..LHN: window is 1.28 times its noise, under 2; dropped

Every test is evaluated even when one fails; the table above has all of them. A refusal means the records do not support a force history under these tests. It does not say the event was small.

The contract makes the refusal structural rather than editorial: a `status="failed"` history may not carry a location, a mass or any force samples.

## Disagreement

- esec-bingham-1: "ESEC event 20 'Bingham Canyon Mine 1 - rock avalanche': Mass 70000000000.00000, MassLow 56000000000.00000, MassHigh 84000000000.00000 kg; Volume 30000000.00000 m3; DOI 10.17611/DP/14768841." (5.6e+10-8.4e+10 kg)

serac produced no estimate for this event -- see the refusal above -- so there is no number to compare. A published figure existing does not make serac's silence wrong, and serac's silence does not make the published figure wrong.

