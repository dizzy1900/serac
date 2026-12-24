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

No v2 InSAR product has been ordered and no v2 backtest has been run.

## Corrected rules

### R1. Layover and shadow

- **Rule.** With `delta` the apparent dip along the look direction, positive where the ground
  falls away from the satellite, and `i` the incidence angle: layover where `-delta >= i`, shadow
  where `delta >= 90 - i`. The text of the track rule and its sha256 (`d6c159600c5b...`) do not
  change; it always said "layover and shadow".
- **Why.** The code had the two sides of the hill swapped, so it flagged slopes facing *away* from
  the satellite as layover. Its unit tests had the same mistake.
- **Invalidates.** Both v1 track selections, the claim that v1 ran on "the track the frozen rule
  chose", and the layover/shadow mask used when choosing the reference points.

### R2. Track

- **Rule.** R1 applied to the committed v1 candidate lists (scene counts, gaps, headings,
  incidence and coverage unchanged) selects:

| AOI | v1 ran | corrected rule | score, corrected | runner-up |
|---|---|---|---|---|
| chamoli-rishiganga | 56 ASC IW1 | **129 ASC IW3** | 0.3639 | 56, 0.3339 |
| lhende-khola-trishuli | 121 DESC IW3 | **19 DESC IW1+IW2** | 0.4518 | 121, 0.4494 |

  A v2 run uses paths **129** and **19**, given explicitly to `serac watch plan-network`.
  Eligibility does not change: Chamoli 63 and 165 still fail the 90-day gap rule.
- **The Langtang choice is close to a tie.** ASF's catalogue has grown since the v1 listing. The same
  rule on a metadata listing fetched on 2026-12-24 gives path 121 the higher score, 0.4527 against
  0.4518; Chamoli stays 129. Path 19 is fixed here because the v1 listing is the one the rule was
  frozen against. If path 121 is also run, both results are reported, and no Langtang conclusion may
  rest on which of the two was used. All numbers are in `reports/watch/v2/track_rescore.json`.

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
  - A unit needs `MIN_PIXELS_PER_UNIT = 5` contributing pixels, or it has no value at `t`.
  - The unit's coherence at `t` is the median over **all** its imaged pixels, and v1's rule that its
    180-day median must reach 0.30 applies to that.
  - When the set of contributing pixels changes, the unit series is chain-linked: the change since
    the last measured epoch is the change in the median of the pixels contributing now.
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
- **These are new registrations.** 0.30 per pixel and 5 pixels per unit were not in v1's
  pre-registration. They are fixed here having seen the threshold sweep the v1 model card printed,
  which gave 1 of 780 Chamoli source-zone units at 0.30 and 111 at 0.20 on v1's statistic. That
  sweep has no committed artefact behind it: both v1 write-ups say it "could not be computed".
  The two values will not be changed after a v2 run.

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
  56 and a floor of 0.30, so v2's headline for Chamoli will again be `insufficient_data`.
- **More of that source zone is below the floor, not less**: 319 of 780 units on path 129, against
  231 on path 56. The two descending tracks that would see it have acquisition gaps of 96 and 132
  days and are not eligible. A new Chamoli run can change the false-alarm counts and the
  neighbouring units; it cannot answer whether the labelled slope moved.
- **Langtang gains coverage**: four bursts of path 19 cover 80 percent of the AOI, against 25 percent
  for path 121, and both cover the source zone. `su-04418` has a sensitivity of about -0.88.

## Data a v2 run needs

Nothing here has been ordered. The InSAR total exceeds 5 GB, so `CLAUDE.md` requires asking first.

| | chamoli-rishiganga, path 129 | lhende-khola-trishuli, path 19 |
|---|---|---|
| window | 2016-01-01 to 2021-02-07 | 2022-01-01 to 2026-08-26 |
| bursts | 129_275109 to 129_275112, IW3 | 019_039570 to 019_039573, IW1 |
| acquisitions | 138 | 138 |
| pairs (short + annual anchors) | 267 (258 + 9) | 279 (271 + 8) |
| HyP3 credits, 20x4 looks | 267 | 279 |
| product zips, downloaded then deleted | 11 to 13 GB | 12 to 13 GB |
| AOI crops kept | about 0.4 GB | 0.7 to 1.9 GB |

- **Together**: 546 jobs and credits, 23 to 26 GB of transfer, 1.1 to 2.3 GB kept.
- **Pair counts** come from `build_network_plan` on the 2026-12-24 metadata listing and may move by a
  few if the catalogue changes again.
- **Sizes are estimates** from v1's ledger: 35.1 MB per product with three bursts, 42.6 MB with four,
  and 1.6 MB (Chamoli) and 2.4 MB (Langtang) of crops per pair. The upper Langtang figure allows for
  the larger footprint.

Other inputs are the ones v1 used. They are in the ledger but not in git, so a checkout without the
DVC store has to fetch them again: DEM crops (3.6 MB and 26.7 MB), RGI 7.0 archives (336 MB and
118 MB) and Sentinel-2 bands (150 MB and 377 MB). The burst listings (about 6 MB and 12 MB of
metadata) are not in the ledger at all. The optical correction needs no new scene: it can be re-run on
the same four scenes per AOI.
