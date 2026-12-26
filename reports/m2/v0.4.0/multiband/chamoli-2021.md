# M2 force-history inversion — Chamoli rock and ice avalanche, 7 February 2021

- Target id: `chamoli-2021` (reproduction)
- Origin: 2021-02-07T04:51:18+00:00
- Nominal source: 30.3485, 79.7759
- Config hash: `18b8da7e5263afeff0f2451024fe32626312e50a23bb234bb0cf678cf5149128`
- Wall clock: 26.8 s
- Status: **failed**

**Do not rely on any force, mass or bearing here. This is a run of an M2 configuration that is not sealed and has not been validated against events.**

## Station geometry

8 stations / 19 channels, azimuthal gap 178 deg, distance 5.44-11.21 deg, median pre-event SNR 0.85.

| channel | distance (deg) | azimuth (deg) | peak displacement (m) | SNR |
|---|---:|---:|---:|---:|
| `NK.KKN..BHN` | 5.44 | 116 | 1.18e-05 | 0.90 |
| `NK.KKN..BHZ` | 5.44 | 116 | 3.01e-06 | 1.18 |
| `II.NIL.10.LH1` | 6.43 | 302 | 1.12e-05 | 0.58 |
| `II.NIL.10.LH2` | 6.43 | 302 | 8.22e-06 | 0.66 |
| `II.NIL.10.LHZ` | 6.43 | 302 | 5.86e-06 | 1.26 |
| `IC.LSA.00.LH1` | 9.86 | 91 | 3.08e-06 | 0.85 |
| `IC.LSA.00.LH2` | 9.86 | 91 | 2.09e-06 | 0.91 |
| `IC.LSA.00.LHZ` | 9.86 | 91 | 2.47e-06 | 0.66 |
| `IU.KBL..BHE` | 9.98 | 298 | 1.13e-05 | 0.32 |
| `IU.KBL..BHN` | 9.98 | 298 | 1.21e-05 | 0.49 |
| `IU.KBL..BHZ` | 9.98 | 298 | 5.11e-06 | 1.69 |
| `G.WUS.00.LHE` | 10.84 | 358 | 1.07e-05 | 0.49 |
| `G.WUS.00.LHN` | 10.84 | 358 | 1.78e-05 | 0.38 |
| `G.WUS.00.LHZ` | 10.84 | 358 | 7.66e-06 | 0.98 |
| `KC.ASAI..LHE` | 10.87 | 347 | 8.10e-06 | 0.58 |
| `KC.ASAI..LHN` | 10.87 | 347 | 2.22e-05 | 0.32 |
| `KC.ASAI..LHZ` | 10.87 | 347 | 6.13e-06 | 1.35 |
| `KR.SFK..BHZ` | 10.92 | 334 | 7.18e-06 | 2.40 |
| `XR.BN08..LHZ` | 11.21 | 120 | 6.40e-05 | 3.28 |

## Refusal tests (config 0.4)

| test | result | detail |
|---|---|---|
| R1 geometry | pass | 8 stations / 19 channels, azimuthal gap 178 deg, distance 5.44-11.21 deg, median pre-event SNR 0.85 |
| R2 fit | **FAIL** | variance reduction 0.000 weighted and 0.000 with equal channel weights (floor 0.20 for both) |
| R3 prediction | **FAIL** | leave-one-station-out variance reduction 0.000 (floor 0.20) |
| R4 support | **FAIL** | 0 station(s) predicted at 0.20 or better, gap 360 deg (need 5 within 200) |
| R5 amplitude | **FAIL** | peak force 5.30e+09 N is 1.4 times the median of 13 noise windows (need 5 times, 5 windows) |

8 of 27 channels were left out by the noise gate or the station cap.

| station | leave-one-out variance reduction | best lag (s) |
|---|---:|---:|
| `IC.LSA` | 0.00 | +0 |
| `NK.KKN` | 0.00 | +4 |
| `KR.SFK` | 0.00 | +4 |
| `II.NIL` | 0.00 | -2 |
| `KC.ASAI` | 0.00 | +0 |
| `XR.BN08` | 0.00 | -15 |
| `G.WUS` | 0.00 | -14 |
| `IU.KBL` | -0.00 | +7 |

Reported only, never a reason to pass or refuse: equal-weight variance reduction over every channel before the gate 0.000; peak force at other gate thresholds 1.5: 5.38e+09 N, 3: 4.87e+09 N.

## Refusal

REFUSED: R2 fit: variance reduction 0.000 weighted and 0.000 with equal channel weights (floor 0.20 for both); R3 prediction: leave-one-station-out variance reduction 0.000 (floor 0.20); R4 support: 0 station(s) predicted at 0.20 or better, gap 360 deg (need 5 within 200); R5 amplitude: peak force 5.30e+09 N is 1.4 times the median of 13 noise windows (need 5 times, 5 windows). serac does not publish a source location it cannot support. No location, no mass and no force history are reported for this event. G.WUS: using location 00, not 10 IC.LSA: using location 00, not 10 II.NIL: using location 10, not 00 XR.BA19..LHZ: peak amplitude 2.036e-07 m is 0.0199 of the median; dropped as near-dead XR.BA20..LH1: peak amplitude 2.280e-04 m is 22x the median; dropped as a glitch XR.BA20..LH2: peak amplitude 5.178e-04 m is 51x the median; dropped as a glitch KR.SFK..BHE: window is 1.46 times its noise, under 2; dropped KR.SFK..BHN: window is 1.53 times its noise, under 2; dropped NK.KKN..BHE: window is 1.26 times its noise, under 2; dropped XR.BA19..LH1: window is 1.64 times its noise, under 2; dropped XR.BA19..LH2: window is 1.06 times its noise, under 2; dropped XR.BA20..LHZ: window is 0.91 times its noise, under 2; dropped XR.BN08..LH1: window is 1.03 times its noise, under 2; dropped XR.BN08..LH2: window is 0.92 times its noise, under 2; dropped

Every test is evaluated even when one fails; the table above has all of them. A refusal means the records do not support a force history under these tests. It does not say the event was small.

The contract makes the refusal structural rather than editorial: a `status="failed"` history may not carry a location, a mass or any force samples.

## Disagreement

No public mass or force figure was retrieved for this event in-session, so there is nothing to disagree with. That absence is the finding: serac's interval stands alone and has not been cross-checked against anyone else's.

