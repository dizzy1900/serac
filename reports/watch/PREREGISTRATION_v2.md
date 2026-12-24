# M3 slope watch: corrected rules for a v2 re-analysis

**Written 2026-12-24, after the v1 outcomes and both events were known.** This is not a blind
pre-registration and nothing in it may be cited as one. It fixes the corrected rules before any v2
backtest exists, so that a v2 run cannot be adjusted to its own result. What it cannot do is undo
the fact that its author knew what v1 reported, which units it labelled, and when and where the
slopes failed. A v2 result is a re-analysis of known events.

`reports/watch/PREREGISTRATION.md` (v1) is unchanged and stays in force for everything not listed
here: the monthly steps, the thresholds 2.0 and 3.0, the 180-day window, the seasonal terms, the
labelling rule and the outcomes it names in advance. The v1 reports in `reports/watch/` are kept
unedited as evidence and are **superseded**: they record what defective code produced. All v2
output goes to `reports/watch/v2/`, and the code has no path to the v1 files.

No v2 InSAR product has been ordered and no v2 backtest has been run. Until one is, this document
may still be corrected; R2, R5 and R8 were changed on 2026-12-24 after review. `validate-watch`
requires the last change to come before the first v2 backtest.

## Corrected rules

### R1. Layover and shadow

- **Rule.** With `delta` the apparent dip along the look direction, positive where the ground
  falls away from the satellite, and `i` the incidence angle: layover where `-delta >= i`, shadow
  where `delta >= 90 - i`. The text of the track rule and its sha256 (`d6c159600c5b...`) do not
  change; it always said "layover and shadow".
- **Why.** The code had the two sides of the hill swapped, so it flagged slopes facing *away* from
  the satellite as layover. Its unit tests had the same mistake.
- **Invalidates.** The scores in both v1 track selections and, at Chamoli, the choice itself; and the
  layover/shadow mask used when choosing the reference points. R2 says what this does and does not
  mean for Langtang.

### R2. Track

Registered track: `chamoli-rishiganga` path **129**

Registered track: `lhende-khola-trishuli` path **121**

`serac watch plan-network` takes these unless told otherwise, and `validate-watch` fails a v2 backtest
that ran on another path. All scores below are in `reports/watch/v2/track_rescore.json`, and the
interferogram networks in `reports/watch/v2/network_gap.json`.

- **Rule.** The frozen rule with R1 applied, at the nominal incidence of the subswaths that would be
  **processed**. v1 averaged every subswath in the listing. One HyP3 job takes four bursts, and for
  Langtang's path 19 all four are in IW1.
- **Chamoli: 129 (ascending, IW3).** It scores 0.3639 against 0.3339 for path 56, which v1 ran. It
  stays ahead if either angle is wrong by 2.7 degrees, and on a listing fetched on 2026-12-24.
  Paths 63 and 165 still fail the 90-day gap rule. v1 ran the wrong track here.
- **The gap rule sees dates, not usable pairs.** It counts a date when any burst was listed; the
  network needs all of them. v1's Chamoli network on path 56 had a 96-day hole (2016-04-13 to
  2016-07-18) where the rule saw at most 48 days. On the two registered tracks the network's
  largest gaps are 48 and 36 days, the same as the rule's. The rule is not changed.
- **Langtang: the rule does not decide between 121 and 19.** The terrain, and each path's scene
  count, are fixed; the viewing angle alone changes the order:

| path | incidence used | score |
|---|---|---|
| 19 | 35.6, mean of IW1 and IW2 as v1 averaged them | 0.4518 |
| 121 | 43.1, nominal IW3 | 0.4494 |
| 19 | 32.9, nominal IW1, the bursts that would be processed | 0.4457 |
| 121 | 45.8, and the heading, as HyP3 delivered them in v1 | 0.4457 |

  At processed subswaths the rule selects **121**, the track v1 ran, on the committed listing and
  on the 2026-12-24 one (0.4527 against 0.4457). With path 121 at its delivered geometry the two
  tie. **v1's Langtang track was not wrong**; its results are invalid for the reasons in R3 to R6
  and R8.
- **How the tie is settled.** Path 121, because almost all of its interferograms already exist. If
  path 19 is ever run as well, both results are reported, and no conclusion about Langtang may rest
  on which one was used. The code keeps one network, cube and report per AOI, so a second track
  needs its own output location first.

### R3. Reference point

- **Rule.** Pass 1 is pinned to the pixel with the highest mean spatial coherence over all pairs,
  among pixels measured in every pair, with slope below 15 degrees and no layover or shadow; ties
  go to the lowest row, then column. The v1 rule (highest temporal coherence of at least 0.85, same
  terrain limits) then picks the pass-2 reference with the pass-1 reference pixel **excluded**.
- **Why.** Pass 1 was left to MintPy, which draws its reference with `random.choice` and then sets
  the temporal coherence of that pixel to exactly 1.0. "The highest temporal coherence" was
  therefore whatever pixel had been drawn, if it was eligible. The Langtang reference (row 414,
  column 608) has coherence exactly 1.0. Chamoli's (149, 218) has 0.9059 and was picked by the rule,
  but from a raster that depended on an unrecorded random pixel and with the R1 mask error.
- **Invalidates.** The statement that the reference point was deterministic, and at Langtang the
  statement that it was chosen by the pre-registered rule. All v1 displacements are relative to
  these pixels.

### R4. Spatial z-score

- **Rule.** `z_s` compares units on line-of-sight velocity and line-of-sight acceleration, and is
  multiplied by the sign of the unit's LOS sensitivity so that downslope motion is positive. `z_t`
  is unchanged. The score is still `max(min(z_t(v), z_s(v)), min(z_t(acc), z_s(acc)))`.
- **Why.** Atmospheric and orbital errors are shared along the line of sight. v1 divided each unit
  by its own sensitivity, 0.30 to about 1 and of either sign, before comparing, so a shared error
  became a different number for every unit and did not cancel. The v1 test of this property added
  a ramp already multiplied by the sensitivity, and gave all units the same one.
- **Invalidates.** Every v1 spatial z-score and so every v1 tier other than `insufficient_data`,
  including `su-03644` at Elevated, the four Quiet source-zone units, and the counts of units at
  Watch (median and maximum 1 and 35 at Chamoli, 0 and 271 at Langtang).

### R5. What counts as measured, using only the past

- **Rule.** The coherence of a pixel at epoch `t` is the mean HyP3 coherence of the pairs whose
  later date is `t`, leaving out pairs longer than 180 days (the annual anchors).
  - A pixel contributes at `t` when the mean of that over `(t - 180 d, t]` is at least
    `MIN_COHERENCE = 0.30`.
  - A pixel whose MintPy series has been exactly zero at every epoch so far does not contribute.
    MintPy writes that where it had nothing to invert. It also drops the reference pixel.
  - A unit needs `MIN_PIXELS_PER_UNIT = 5` contributing pixels, or it has no value at `t`.
  - The unit's coherence at `t` is the median over **all** its imaged pixels that R8 leaves, and v1's
    rule that its 180-day median must reach 0.30 applies to that.
  - The unit's displacement at `t` is the median, over contributing pixels, of the pixel's value less
    its own level. The level is the pixel's mean departure from the unit over its last
    `LEVEL_EPOCHS = 15` contributing epochs, about 180 days. A pixel without a level yet gets one at
    `t` and counts from the next epoch. If no five pixels have a level, the unit has no value.
  - A unit is outside the footprint at a step if none of its pixels was imaged by that step.
  - The displacement used is MintPy's series after troposphere and ramp, without its DEM-error step.
- **Why.** v1 used MintPy's temporal coherence, one number per pixel fitted over the whole archive.
  A slope that decorrelated in the last year was thereby removed from every earlier year, so a
  step in 2023 depended on interferograms from 2026. The number is also constant in time and was
  taken over pixels that had already passed 0.40, so the pre-registered 0.30 coherence rule could
  never act. The DEM-error coefficient is likewise fitted on the whole archive.
- **Invalidates.** Every count of measurable units (375 of 6,541; 3,879 of 26,935), "0 of 780" and
  "5 of 48" source-zone units measurable, the reasons given for units not being measurable where
  they rest on coherence or sample count, and the claim that the backtest used only data available
  at each step.
- **Why levels, and what they cost.** Pixels of a unit sit at different levels, so a plain median jumps
  when one drops out. The first draft of this rule linked each epoch to the previous one, which
  turned dropout into a random walk. `reports/watch/v2/noise_study.json` compares the rules on
  simulated ground (synthetic, assumed noise), where 60 percent of a unit's pixels drop out each
  winter:

| static ground, pixel levels sd 10 mm | first draft (linked) | plain median | adopted |
|---|---|---|---|
| sd of the 180-day velocity (no dropout: 1.6, 1.6, 1.0) | 5.0 mm/yr | 3.6 mm/yr | 1.2 mm/yr |
| steps at Watch, units with dropout | 3.0 % | 1.6 % | 0.4 % |
| steps at Watch, units without | 0.07 % | 0.10 % | 0.15 % |

  Units that lose pixels to snow therefore still raise false alarms about 2.5 times as often as
  steady ones. The rule also reads low when only part of a unit moves: with 75 percent of the pixels
  starting to move at 80 mm/yr it reports 76. When only the moving pixels drop out, no rule tested is
  reliable. Averaging over more epochs lowers the first bias and lags where pixels move at different
  rates; 15 was chosen on these simulations, before any v2 cube existed.
- **These are new registrations.** 0.30 per pixel, 5 pixels per unit and 15 epochs were not in v1's
  pre-registration. The first two are fixed here having seen the threshold sweep the v1 model card printed,
  which gave 1 of 780 Chamoli source-zone units at 0.30 and 111 at 0.20 on v1's statistic. That
  sweep has no committed artefact behind it: both v1 write-ups say it "could not be computed".
  None of the three will be changed after a v2 run.

### R6. Gaps and unmeasured statistics

- **Rule.** A unit with no velocity at a step (fewer than three samples in the trailing 180 days) is
  `insufficient_data`, reason `too_few_samples`. An acceleration that could not be formed, or that
  has fewer than eight earlier values to compare with, is missing; the score is then the velocity
  term alone.
- **Why.** v1 gave an unmeasured statistic a z-score of 0, so a unit in an acquisition gap was
  reported Quiet, which v1's own rule forbids.
- **Invalidates.** v1 Quiet counts at steps following a gap. v1 did not record how many there were.

### R7. Optical noise floor

- **Rule.** Pixels outside the scene and pixels with DN 0 are missing, and a chip touching one is
  not tracked. The stable-ground floor uses only matches with peak quality of at least 0.10, the cut
  already used for the unit medians. It is still the median, and the optical layer still does not
  enter the score.
- **Why.** v1 filled missing pixels with 0, so every chip outside the Sentinel-2 tile matched itself
  at zero displacement, and failed matches also counted as zero.
- **Invalidates.** The Langtang floor of 0.0 m, its count of 6,133 stable chips, its p95 floors, and
  its significance flags, which were true of every measured unit (14,712 of 14,712 in the first
  pair). Also v1's explanation: the zeros were missing imagery, not well-correlated ground. The
  pinned tile (45RUM) covers about 68 percent of the chip grid. The Chamoli floors (2.6 to 10.3 m)
  counted failed matches as zero and have to be measured again.

### R8. Ground in layover or shadow is not measured

- **Rule.** R1's test is applied on the 80 m product grid, with the slope of the delivered DEM, the
  delivered incidence of each pixel and the delivered heading. A flagged pixel does not contribute
  to the unit's displacement or coherence. A unit left with fewer than five pixels by this is
  `insufficient_data`, reason `layover_or_shadow`. The sensitivity floor is tested first, so a unit
  failing both is counted under `low_los_sensitivity`.
- **Why.** In layover the phase mixes returns from different ground. v1, and the first draft of
  these rules, used the mask only to rank tracks and pick the reference. The sensitivity floor does
  not remove such ground: past the layover limit the sensitivity rises above 0.30 again. By nominal
  geometry, 5.2 percent of the steep pixels above the floor are blocked on path 129 and 4.4 percent on
  path 121.
- **Limits.** The test uses each pixel's own slope, so it misses shadow cast by a distant ridge and
  ground laid over by its neighbour, and an 80 m DEM smooths the steepest faces.
- **Invalidates.** v1 tiers of units in layover or shadow. v1 did not record which they were. By its
  mean slope and aspect, Chamoli's `su-05207` lies in layover on path 56.

## What still looks ahead

R5 makes the measurement mask and the scoring causal. The backtest is **not** causal end to end:

- the displacements come from one network inversion over the whole archive;
- MintPy's troposphere and ramp fits use a mask derived from that inversion;
- R3 reads the whole stack.

A v2 report must say this. Removing it needs one inversion per step: 56 at Chamoli and 122 at
Langtang, at most about 5 and 25 hours at v1's pass-2 timings (334 s and 725 s), and no new data.

## What is already known about v2 before running it

- **The labelled Chamoli unit cannot be scored.** `su-05207` faces west (271 degrees) and path 129 is
  also ascending. At the nominal geometry its LOS sensitivity is about +0.11, against -0.06 on path
  56 (-0.07 as delivered) and a floor of 0.30, so v2's headline for Chamoli will again be `insufficient_data`.
- **More of that source zone is below the floor, not less**: 319 of 780 units on path 129, against
  231 on path 56. The two descending tracks that would see it have acquisition gaps of 96 and 132
  days and are not eligible. A new Chamoli run can change the false-alarm counts and the
  neighbouring units; it cannot answer whether the labelled slope moved.
- **Langtang's coverage stays at a quarter of the AOI.** Four bursts of path 121 cover 25 percent of
  it, against 80 percent for path 19. Both cover the source zone. `su-04418` has a sensitivity of
  about -0.90 on path 121; v1 reported it as `too_few_samples` under the mask R5 replaces, so whether
  it can be scored is not known.
- **Shared line-of-sight noise hides motion.** It cancels in `z_s` but stays in `z_t`, and the smaller
  of the two counts. Simulated, with 5 mm of it per acquisition, 30 percent of units given a
  20 mm/yr rate change reach Watch, against 95 percent without it. v1 behaved the same way.
- **A unit moving upslope can reach Watch**, when a large upslope velocity slackens: the score takes the
  larger of the velocity and acceleration terms. This is v1's registered rule and is kept.

## Data a v2 run needs

Nothing here has been ordered. Chamoli exceeds 5 GB, so `CLAUDE.md` requires asking first.

| | chamoli-rishiganga, path 129 | lhende-khola-trishuli, path 121 |
|---|---|---|
| window | 2016-01-01 to 2021-02-07 | 2022-01-01 to 2026-08-26 |
| bursts | 129_275109 to 129_275112, IW3 | 121_258660 to 121_258663, IW3 |
| acquisitions | 138 | 137 |
| pairs used | 267 (258 short, 9 anchors) | 276: 275 planned and 1 left over from v1 |
| **to order** (one HyP3 credit each) | **267** | **19** |
| product zips, downloaded then deleted | 11 to 13 GB | 0.8 GB |
| AOI crops kept | about 0.4 GB | 0.62 GB from v1, 0.05 GB new |

- **Langtang needs v1's crops and its job list.** The crops are 1,542 files, 0.62 GB, and are in the
  ledger with checksums. They are not in git, no DVC remote is configured, and they are not in this
  checkout. If they are lost, the pairs have to be ordered again: 275 credits and about 11.7 GB of
  transfer in all. `submit-insar` decides what is already done from
  `data/raw/hyp3_burst_insar/<aoi>/jobs.jsonl`, which is not in git or the ledger either. **Without that
  file it would order all 275 again**, so its dry run must say 19 before `--yes` is given.
- **The left-over pair** is 2026-02-13 to 2026-03-21. The new date between them displaces it from the
  plan, but the inversion takes every crop on disk for the track. It is a valid pair and stays in.
- **The 19 new pairs close a hole just before the event.** v1's network used no acquisition between
  2026-04-26 and 2026-07-14, 79 days. One annual anchor (2025-07-12 to 2026-07-14) joined the two sides,
  so v1 had no short-term measurement of those eleven weeks. The catalogue now has complete burst sets for
  seven more dates, one on 2026-03-09 and six from 2026-05-08 to 2026-07-02, and the largest gap in the
  whole network falls to 36 days (in 2023).
- **Path 19 is not needed.** If it is wanted as a second track: 279 pairs and credits, 12 to 13 GB of
  transfer, 0.7 to 1.9 GB kept.
- **Pair counts** come from `build_network_plan` on the 2026-12-24 metadata listing and may move by a
  few if the catalogue changes again.
- **Sizes are estimates** from v1's ledger: 35.1 MB per product with three bursts, 42.6 MB with four,
  and 1.6 MB (Chamoli) and 2.4 MB (Langtang) of crops per pair.

Other inputs are the ones v1 used. They are in the ledger but not in git, so a checkout without the
DVC store has to fetch them again: DEM crops (3.6 MB and 26.7 MB), RGI 7.0 archives (336 MB and
118 MB) and Sentinel-2 bands (150 MB and 377 MB). The burst listings (about 6 MB and 12 MB of
metadata) are not in the ledger at all. The optical correction needs no new scene: it can be re-run on
the same four scenes per AOI.
