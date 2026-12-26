# How wrong is PREM on the paths M2 uses at Langtang?

*Note, 26 December 2026: "sealed" here means M2's config 0.2.1, which was the default when this was written. It is now opt-in, and its
seal and runs are in `reports/m2/v0.2.1/`. No figure below changes.*

Measured 2026-12-24 on 18 shallow earthquakes with published moment tensors. No Langtang 2026 or
Blatten 2025 waveform was opened, and nothing in M2 was changed.

**Registered verdict: UNRESOLVED**, for the northwest stations, the southeast stations and overall.
It is the same under protocol 1.0.0, under 1.1.0, and in all seven robustness checks.

**Exploratory finding: PREM is far too fast here at short periods.** At 40 s, Rayleigh waves arrive
about 20 s later than PREM says and Love waves about 27 s. For Rayleigh waves at 75 s and longer the
error is near zero on average and up to about 8 s in a single record. In M2's band PREM explains 3 %
of the variance of these records. This analysis was designed after seeing the delays, and corrected
after a review, so it can guide the next experiment but does not validate a correction.

**How little of this reaches Langtang.** Five of the ten stations of the sealed Langtang run have no
usable calibration: TJ.MANEM, TJ.MURGB, TJ.SAREZ and KC.MRZ1 have too few records or none, and IN.SHL
is faulty. The northwest side rests on II.NIL alone. None of the 13 scored earthquakes is close to
Langtang's source, so nothing was tested there.

## Recommendation to M2 v0.3

1. **Do not adopt a path correction from this study.** Nothing here passed the registered rules.
2. **Do not read a force history inverted with PREM at 20–150 s from these stations as a
   measurement**, whatever its variance reduction. In a synthetic test a 30 s force came back at a
   third of its true peak and still passed the 0.20 floor.
3. **State the shortest pulse the band can resolve, and publish nothing shorter.** Even in a perfect
   Earth, a 30 s force is lost at 40–150 s and longer once there is 10 % noise. Only the 120 s force
   came back well in every band.
4. **Replace the variance-reduction gate with a synthetic one**: forces of 30, 60 and 120 s sent
   through plausible path delays with realistic noise. Measure duration at half the peak, not at 5 %.
5. **Leave out IN.SHL** until an earthquake recorded near August 2026 shows a normal phase (gap 93),
   and rotate with the direction of arrival (gap 91).
6. **Check the synthetics themselves.** Syngine's `prem_a_20s`, which M2 uses, is up to 4.6 s ahead of
   PREM over 12 degrees. `prem_a_5s` is not (gap 90).
7. **One trial is worth registering**: a dispersion correction at 40–150 s, on earthquakes not used
   here and at least one source with an independently known force. GDM52 has to beat a single average
   curve, and similarity should be judged after correction, never against uncorrected PREM.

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
- **A separate calculation agrees.** The review recomputed the delays of seven of the events from
  raw counts with separate code. Where both have a passing value, Rayleigh delays at 40 s and longer
  and Love delays at 30–75 s agree within 0.5 s in the median and 2.5 s at most.
- **The sign is right.** Reversing GDM52's correction makes the fit worse than PREM in every band. At
  60–100 s, II.NIL, MM.NGU, MM.TGI and NK.KKN match the predicted polarity.

## Delays (exploratory)

Observed minus PREM, median over measurements. **No absolute delay is known to better than 3 s**,
because the earthquakes' origin times are not. Scatter is 1.48 times the median absolute deviation.

| Period | Rayleigh, observed (90 % of single delays) | GDM52 predicts | left over ± scatter | Love, observed (90 %) | GDM52 predicts | left over ± scatter |
|---|---|---|---|---|---|---|
| 30 s | 25.1 s (54 s) | 33.0 s | -1.6 ± 15.2 s | 39.5 s (56 s) | 38.3 s | 2.5 ± 5.6 s |
| 40 s | 20.5 s (39 s) | 20.6 s | 1.6 ± 3.5 s | 26.8 s (44 s) | 26.3 s | 1.9 ± 4.4 s |
| 50 s | 10.5 s (20 s) | 9.6 s | 1.5 ± 2.4 s | 20.4 s (33 s) | 17.1 s | 3.1 ± 2.0 s |
| 60 s | 5.2 s (12 s) | 4.3 s | 0.5 ± 2.7 s | 15.6 s (25 s) | 12.9 s | 1.9 ± 3.5 s |
| 75 s | 0.9 s (8 s) | 1.6 s | 0.4 ± 5.1 s | 11.1 s (17 s) | 12.0 s | -0.4 ± 1.7 s |

- Every period and station, with counts and event-relative scatter: `calibration_table.md` and
  `calibration_table.json`.
- **What GDM52 is compared with matters.** The PREM printed in its files has an ocean and Syngine's
  does not, and `prem_a_20s` itself departs from PREM. The reference is now the synthetics' own
  velocity, solved and measured (`synthetic_reference.json`). With the printed one, Rayleigh residuals
  sat near 3 s at every period from 40 to 60 s and Love residuals near -4 s at 30 s.
- **Rayleigh waves shorter than about 32 s are not trustworthy.** Their scatter is close to half a
  cycle, so some are probably a whole cycle off.
- **Rayleigh delay per degree differs by direction.** At 40 s it is 3.0 s per degree at II.NIL
  (northwest, 8 events) and 1.1 to 1.2 at MM.NGU and MM.TGI (southeast, 4 and 7 events). Love is 2.6
  at all three. A correction that knows the path did not clearly outscore a single average curve, so
  the held-out records do not show that resolving this difference helps.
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
| **GDM52, path by path** | 0.23 (0.18, 0.07) | 0.70 (0.13, 0.08) | 0.82 (0.02, 0.00) |
| GDM52 averaged to one curve | 0.15 (0.12, 0.08) | 0.68 (0.13, 0.03) | 0.81 (0.01, 0.00) |
| GDM52 with its sign reversed (control) | 0.01 (-0.01, -0.02) | 0.16 (-0.07, -0.13) | 0.66 (-0.04, -0.12) |
| One fitted curve for the region | 0.09 (0.07, 0.01) | 0.48 (0.09, 0.03) | 0.72 (-0.01, -0.07) |
| One fitted curve per sector | 0.04 (0.01, 0.00) | 0.42 (0.05, -0.01) | 0.67 (-0.05, -0.09) |
| *GDM52, printed PREM (superseded)* | 0.12 (0.11, 0.05) | 0.65 (0.06, 0.02) | 0.78 (0.00, -0.02) |
| *GDM52, two-distance PREM (superseded)* | 0.22 (0.21, 0.06) | 0.62 (0.06, 0.03) | 0.79 (0.00, -0.01) |

- **Thick-crust dispersion is real; GDM52's detail is not shown to matter.** Its median gain over its
  own average is 0.04, 0.03 and 0.00 in the three bands, with a 5th percentile below zero in each.
- GDM52 clears the registered margin (0.10, with a positive 5th percentile) at 20–150 s and
  40–150 s. That is not a registered result. At 40–150 s it depends on the reference: with either
  superseded one the median gain is 0.06.
- **It also depends on the channel rule.** With the rule first planned (8 events, 32 channels), PREM
  scores 0.01, 0.27 and 0.53, and GDM52 gains 0.22, 0.22 and 0.06. There the average curve gains 0.24,
  0.25 and 0.08.
- Even with GDM52, over three quarters of the variance at 20–150 s stays unexplained.
- Fitted curves are scored here without the event. Without its whole region they score 0.10, 0.45
  and 0.72 (region) and 0.05, 0.45 and 0.69 (sector).
- Not scored: the uniform-slowness, sector-slowness and station-delay methods and every version
  with auxiliary stations. They need broadband delays, which too few records gave.

## What it does to a force (synthetic)

`provenance: synthetic`. A known force at Langtang is recorded through delayed PREM waves at the 28
channels of the sealed run, then inverted by the sealed M2 code with plain PREM. **The delays are
what GDM52 predicts for Langtang, not measurements**: at half of these stations the prediction was
never checked. Eight bearings per row. "Wrong" means a peak outside 0.67–1.5 of the truth, or a
bearing more than 30° off.

| Source | Condition | 20–150 s: peak, wrong | 40–150 s: peak, wrong | 60–150 s: peak, wrong |
|---|---|---|---|---|
| 30 s | no delay, 10 % noise | 0.99, 0/8 | 0.58, 8/8 | 0.30, 8/8 |
| 30 s | GDM52 delays | 0.34, 8/8 | 0.26, 8/8 | 0.21, 8/8 |
| 30 s | GDM52 delays, 10 % noise | 0.34, 8/8 | 0.26, 8/8 | 0.21, 8/8 |
| 30 s | what GDM52 leaves, 48 draws | 0.67, 27/48 | 0.40, 48/48 | 0.22, 48/48 |
| 60 s | no delay, 10 % noise | 1.03, 0/8 | 0.98, 0/8 | 0.77, 0/8 |
| 60 s | GDM52 delays | 0.70, 1/8 | 0.70, 2/8 | 0.63, 8/8 |
| 60 s | GDM52 delays, 10 % noise | 0.70, 1/8 | 0.71, 0/8 | 0.64, 8/8 |
| 60 s | what GDM52 leaves, 48 draws | 0.84, 3/48 | 0.80, 7/48 | 0.61, 40/48 |
| 120 s | no delay, 10 % noise | 1.00, 0/8 | 1.02, 0/8 | 1.01, 0/8 |
| 120 s | GDM52 delays | 1.00, 0/8 | 0.98, 0/8 | 0.98, 0/8 |
| 120 s | GDM52 delays, 10 % noise | 0.98, 0/8 | 0.97, 0/8 | 0.97, 0/8 |
| 120 s | what GDM52 leaves, 48 draws | 0.97, 0/48 | 0.98, 1/48 | 0.96, 2/48 |

- **The error depends mainly on how long the source lasts.** Quoting one number for all is
  misleading, and the first version of this report did.
- **Two causes are mixed.** At 20–150 s the loss is the path: without delays every pulse comes back.
  At 60–150 s a 30 s pulse is lost in a perfect Earth (0.32 without noise), and 10 % noise takes a
  60 s pulse to 0.77.
- **Most 60 s "wrong" counts are near misses** of the 0.67 limit, so they move with small changes in
  the delays. With the printed PREM reference they are 3, 5 and 8 of 8.
- **No case is refused.** Variance reduction with GDM52 delays at 20–150 s is 0.31, 0.63 and 0.92 for
  30, 60 and 120 s; the lowest single case is 0.28.
- **Duration is less damaged than first reported.** M2 measures it above 5 % of the peak, so a small
  tail counts: a 60 s force with no delay and 30 % noise already reads 3.5 times too long. At half
  the peak, GDM52 delays at 20–150 s give 1.35 times the truth for 60 s and 1.00 for 120 s. For 30 s
  the shape is lost (6.3 times; correlation with the true force 0.31).
- **A residual correction does not rescue short pulses.** After GDM52, 27 of 48 draws at 30 s are
  still wrong at 20–150 s.
- **The location search runs to the edge.** In both cases tried, in every band, the best node lay 10
  to 14 km from the true source, on the boundary of the 10 km grid.
- **Langtang's refusal at 0.16.** Long pulses do not explain it. Path error with a short pulse might:
  0.31 without noise is the closest this test comes, and 30 % noise brings it to 0.29. That is a
  possibility, not a finding.
- **The over-read that motivated this study** (1.65 to 2.04 times the true peak, in a synthetic test)
  was neither confirmed nor explained. With delays applied, no median here is above 1.02.
- The noise is random noise in M2's band. Real noise is stronger at long periods and shared between
  channels, so it will do more damage.

## Stations

- **IN.SHL is a quarter of a cycle out.** After the GDM52 delay is removed, its vertical lags by 97,
  90, 78, 90 and 92 degrees at 40, 50, 60, 75 and 100 s (four events; two at 100 s). In seconds that
  grows from 11 to 26, so it is **not a clock error**, which would be the same at every period. The
  transverse lags by 91 to 104 degrees (two events). The verticals of MM.NGU, MM.TGI and NK.KKN stay
  within 17 degrees from 45 to 100 s. The cause is unknown: a wrong response or a channel that does
  not carry the motion its name says. Comparing its three channels with the three predicted motions did not
  settle it. The metadata has one epoch, open since 2007-10-14, so the 2026 records that M2 used (3 of
  its 28 channels) were corrected with the same response.
- **TM.MHIT**: the sensor sat at its mechanical stop for most of 2022–2025.
- **MM.TGI**: dead in four of the events. **NK.KKN**: clipped in 2025.
- **TJ.MANEM, TJ.MURGB, TJ.SAREZ**: at most two usable events each. **KC.MRZ1**: no open metadata.

## M2 rotates with the wrong direction

M2 turns radial and transverse motion into north and east using the azimuth at the source. Waves
arrive along a slightly different direction, 3° to 8° away at the Langtang stations. A Syngine trace
requested for TJ.MANEM confirms it: 304.5°, where M2 uses 312.1°. The effect on a recovered force is
small at 20–150 s: 3 % in peak and about 1° in bearing at most in the median. At 60–150 s, where
the inversion is less stable, it takes a 60 s force to 0.82 of its peak. This study used the correct direction.

## Not measured

- Any Langtang or Blatten record. How these numbers apply to them is inference.
- The near-source test: too few stations recorded the two earthquakes close to Langtang well.
- Landslide-type sources on real records. Earthquakes differ in depth and spectrum.
- Structure below one degree, azimuthal anisotropy, multipathing, and attenuation.
- Periods from 20 to 25 s in GDM52, which starts at 25 s. The 25 s value was held.
- Recovery of known delays for the other ten earthquakes.
- Why `prem_a_20s` runs ahead of PREM.
- Uncertainty from the choice of earthquakes in the station table, where many cells have 1 to 3
  events.

## Changes from the plan

All are in `DEVIATIONS.md`, each saying what had been seen. Amendment 1.1.0 came before any delay was
computed. The exploratory analysis came after. A review then found that the GDM52 reference was
wrong, that the force test hid its dependence on source duration, and that the duration measure was
misleading. All three were corrected, and the first version is kept in `results.json`. The
registered verdict reads none of this.

## Reproduce

`scripts/fetch_lfh_path_data.py`, then `scripts/measure_lfh_paths.py` (`prepare`, `synthetics`,
`recovery`, `measure`), `scripts/analyse_lfh_paths.py scores`, `scripts/reference_lfh_paths.py`
(`fetch`, `table`), `scripts/explore_lfh_paths.py` (`delays` and `scores`, each also with
`--as-planned`, `phase`, and `force` at 20, 40 and 60) and `scripts/report_lfh_paths.py`. The force test
also needs M2's own PREM library under `data/interim/greens/`.
