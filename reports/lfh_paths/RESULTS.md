# How wrong is PREM on the paths M2 uses at Langtang?

Measured 2026-12-24 on 18 shallow earthquakes with published moment tensors. No Langtang 2026 or
Blatten 2025 waveform was opened, and nothing in M2 was changed.

**Registered verdict: UNRESOLVED**, for the northwest stations, the southeast stations and overall.
It is the same under protocol 1.0.0, under 1.1.0, and in all seven robustness checks.

**Exploratory finding: PREM is far too fast here at short periods.** Surface waves arrive about
20 to 40 s later than PREM says at 25–40 s period, and within about a second of it for Rayleigh
waves at 75 s and longer. In M2's band PREM explains 3 % of the variance of these records. This
analysis was designed after seeing the delays, so it can guide the next experiment but does not
validate a correction.

## Recommendation to M2 v0.3

1. **Do not adopt a path correction from this study.** Nothing here passed the registered rules.
2. **Do not read a force history inverted with PREM at 20–150 s from these stations as a
   measurement**, whatever its variance reduction. Timing errors of the size found here distort the
   force without triggering the 0.20 floor.
3. **Register one test: GDM52 path delays in the 40–150 s band.** It has no fitted parameter and
   predicted these earthquakes far better than PREM. Test it on events not used here, and make the
   recovered force the criterion, not only the fit.
4. **A longer band alone is not the fix.** At 60–150 s PREM fits well, but half the synthetic forces
   still come back wrong.
5. **Check IN.SHL before using it again**, and rotate with the direction of arrival (gaps 93, 91).

## Why the registered verdict is UNRESOLVED

The protocol needs at least eight earthquakes that each keep three stations with a passing
broadband Rayleigh measurement. **None did.** Of 71 such measurements, 6 passed. The main cause is
the rule that a record must correlate with the PREM synthetic at 0.7 or better: 46 of the 56 records
with a signal-to-noise ratio of 5 or more failed it, and their median ratio was 36.

That is a fault in the protocol. It expected a wrong Earth model to delay a waveform, not to change
its shape. The error here varies so much with period that the shape changes, so the rule throws away
records because the model is wrong. The rule was not changed after the fact.

The northwest sector would have failed regardless: only II.NIL has enough usable records there.
Because the floor was not met, no registered held-out score, winner or near-source test exists.

## Is the measurement itself right?

- **Known delays come back.** Hidden delays added to synthetics on real noise were recovered within
  0.6 s in the broad band, for eight events. Love waves at 75 s and longer were not reliable.
- **An independent model agrees.** GDM52 (Ekström 2011, doi:10.1111/j.1365-246X.2011.05225.x) was
  made from other data and has no free parameter here. It predicts the delays below.
- **The sign is right.** At 60–100 s, II.NIL, MM.NGU, MM.TGI and NK.KKN match the predicted
  polarity in every event, with median correlations of 0.76 to 0.98.

## Delays (exploratory)

Observed minus PREM, median over measurements. Scatter is 1.48 times the median absolute deviation.

| Period | Rayleigh, observed | GDM52 predicts | left over ± scatter | Love, observed | GDM52 predicts | left over ± scatter |
|---|---|---|---|---|---|---|
| 30 s | 25.1 s | 32.4 s | -0.6 ± 14.5 s | 39.5 s | 45.5 s | -4.1 ± 4.8 s |
| 40 s | 20.5 s | 19.5 s | 3.0 ± 2.9 s | 26.8 s | 29.4 s | -0.7 ± 4.0 s |
| 50 s | 10.5 s | 6.8 s | 3.5 ± 2.9 s | 20.4 s | 18.1 s | 2.0 ± 2.2 s |
| 60 s | 5.2 s | 1.8 s | 3.0 ± 3.2 s | 15.6 s | 12.8 s | 2.0 ± 3.4 s |
| 75 s | 0.9 s | -1.6 s | 2.6 ± 4.9 s | 11.1 s | 10.9 s | 0.8 ± 2.0 s |

- Every period and station, with counts: `calibration_table.md` and `calibration_table.json`.
- **Rayleigh waves shorter than about 32 s are not trustworthy.** Their scatter is close to half a
  cycle, so some are probably a whole cycle off.
- **Rayleigh delay per degree depends on direction.** At 40 s it is 3.0 s per degree at II.NIL
  (northwest, 8 events) and 1.1 to 1.2 at MM.NGU and MM.TGI (southeast, 4 and 7 events). Love is 2.6
  at all three. One factor for all stations would be wrong.
- **Amplitude ratios are weak evidence.** Station medians run from 0.70 to 1.79 times PREM, from 1
  to 7 events each, at alignments that often do not match. None should be used as a correction.

## Scores on left-out earthquakes (exploratory)

Median variance reduction over 13 earthquakes and 61 channels, with one time shift and one gain per
event. Brackets give the median gain over PREM for the same event, then its bootstrap 5th
percentile.

| Method | 20–150 s | 40–150 s | 60–150 s |
|---|---|---|---|
| PREM | 0.03 | 0.35 | 0.74 |
| ak135f | 0.03 (0.00, -0.02) | 0.32 (-0.02, -0.06) | 0.72 (-0.02, -0.02) |
| GDM52, reference measured from the synthetics | 0.22 (0.21, 0.07) | 0.62 (0.06, 0.03) | 0.79 (0.01, -0.01) |
| GDM52, reference published with the maps | 0.12 (0.11, 0.05) | 0.65 (0.06, 0.02) | 0.78 (0.00, -0.01) |
| One fitted curve for the region | 0.09 (0.07, 0.01) | 0.48 (0.09, 0.03) | 0.72 (-0.01, -0.07) |
| One fitted curve per sector | 0.04 (0.01, 0.00) | 0.42 (0.05, -0.01) | 0.67 (-0.05, -0.09) |

- Fitted curves are scored here without the event. Without its whole region they score 0.10, 0.45
  and 0.72 (region) and 0.05, 0.45 and 0.69 (sector).
- GDM52 clears the registered margin (0.10, with a positive 5th percentile) at 20–150 s only. At
  40–150 s the median gain is 0.06: a few events improve a lot and the rest a little.
- Even with GDM52, about four fifths of the variance at 20–150 s stays unexplained.
- Curves fitted to this many earthquakes do worse than the published maps. ak135f does not help.
- Not scored: the uniform-slowness, sector-slowness and station-delay methods and every version
  with auxiliary stations. They need broadband delays, which too few records gave.

## What it does to a force (synthetic)

`provenance: synthetic`. A known force at Langtang is recorded through delayed PREM waves at the 28
channels of the sealed run, without noise, then inverted by the sealed M2 code with plain PREM.
Sixteen cases: two durations, eight bearings. With no delay the force comes back exactly.

| Band | Delays applied | Peak force, median (5–95 %) | Bearing error, median / 90 % | Duration | Variance reduction | Wrong* |
|---|---|---|---|---|---|---|
| 20–150 s | GDM52 for Langtang | 0.84 (0.64–0.99) | 4° / 18° | 2.9x | 0.81 | 19 % |
| 20–150 s | what GDM52 leaves, 100 draws | 0.90 (0.72–1.04) | 3° / 10° | 2.2x | 0.77 | 3 % |
| 40–150 s | GDM52 for Langtang | 0.86 (0.60–1.00) | 3° / 13° | 2.9x | 0.84 | 31 % |
| 40–150 s | what GDM52 leaves, 100 draws | 0.89 (0.68–1.03) | 3° / 9° | 2.2x | 0.77 | 4 % |
| 60–150 s | GDM52 for Langtang | 0.79 (0.56–1.01) | 2° / 7° | 2.9x | 0.93 | 50 % |
| 60–150 s | what GDM52 leaves, 100 draws | 0.74 (0.55–1.00) | 3° / 12° | 3.4x | 0.80 | 41 % |

*Peak outside 0.67–1.5 of the truth, or bearing more than 30° off.

- **No case is refused.** Variance reduction stays far above 0.20 while the duration, and so the
  impulse shape, is badly wrong.
- **The location search runs to the edge.** In both cases tried, the best node lay 10 to 14 km from
  the true source, on the boundary of the 10 km grid.
- **Correcting with GDM52 helps the peak and bearing at 20–150 s and 40–150 s**, but the duration
  still doubles.
- **This does not explain why Langtang was refused** at a variance reduction of 0.16. These test
  forces are smooth and long, so they lean on the periods where PREM is best, and there is no noise.
  A shorter pulse would fit worse; that was not tested.

## Stations

- **IN.SHL** arrives 14 to 27 s late on the vertical at 60–100 s, even on a 1.7° path. That is a
  clock or response fault, not the Earth. It was left out of the exploratory analysis. The records
  are from 2015–2020; whether 2026 is affected is unknown.
- **TM.MHIT**: the sensor sat at its mechanical stop for most of 2022–2025.
- **MM.TGI**: dead in four of the events. **NK.KKN**: clipped in 2025.
- **TJ.MANEM, TJ.MURGB, TJ.SAREZ**: at most two usable events each. **KC.MRZ1**: no open metadata.

## M2 rotates with the wrong direction

M2 turns radial and transverse motion into north and east using the azimuth at the source. Waves
arrive along a slightly different direction, 3° to 8° away at the Langtang stations. A Syngine trace
requested for TJ.MANEM confirms it: 304.5°, where M2 uses 312.1°. The effect on a recovered force is
small at 20–150 s: 2 % in peak and 0.5° in bearing. This study used the correct direction.

## Not measured

- Any Langtang or Blatten record. How these numbers apply to them is inference.
- The near-source test: too few stations recorded the two earthquakes close to Langtang well.
- Landslide-type sources on real records. Earthquakes differ in depth and spectrum.
- Structure below one degree, azimuthal anisotropy, multipathing, and attenuation.
- Periods from 20 to 25 s in GDM52, which starts at 25 s. The 25 s value was held.
- Recovery of known delays for the other ten earthquakes.
- Uncertainty from the choice of earthquakes in the station table, where many cells have 1 to 3
  events.

## Changes from the plan

All are in `DEVIATIONS.md`, each saying what had been seen. Amendment 1.1.0 came before any delay was
computed. The exploratory analysis came after. Its rule for faulty stations was changed twice; the
first version kept 8 events and gave 0.01, 0.27 and 0.53 for PREM in the three bands, against 0.22,
0.59 and 0.51 for GDM52. Both versions are in `results.json`.

## Reproduce

`scripts/fetch_lfh_path_data.py`, then `scripts/measure_lfh_paths.py` (`prepare`, `synthetics`,
`recovery`, `measure`), `scripts/analyse_lfh_paths.py scores`, `scripts/explore_lfh_paths.py`
(`delays`, `scores` and `force` at 20, 40 and 60) and `scripts/report_lfh_paths.py`. The force test
also needs M2's own PREM library under `data/interim/greens/`.
