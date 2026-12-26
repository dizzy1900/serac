# Model card — M3 slope watch (kinematic anomaly layer)

**Component**: `src/serac/models/watch/` — serac's L0/L1 layer.
**Version**: 0.2.0. **Status**: v0 baseline, not promoted, **with no current result**.
**Gate**: `make validate-watch`. **Rules**: `reports/watch/PREREGISTRATION.md`, as corrected by
`reports/watch/PREREGISTRATION_v2.md`.

> **The published v1 backtests are superseded.** They were produced by code with defects in the
> track selection, the reference point, the spatial comparison, the coherence mask, the handling
> of gaps, ground in layover and the optical noise floor. The code is fixed; the backtests have not
> been run again. That needs interferograms that have not been ordered: all of them at Chamoli, where
> the corrected rule selects another track, and 19 at Langtang, where v1's track stands.
> Until then this component has no valid statement to make about Chamoli or Langtang.

## What it does

Ranks slope units in an AOI by evidence of kinematic destabilisation, from a Sentinel-1
small-baseline InSAR time series and Sentinel-2 feature tracking, and assigns each unit an
ordinal tier: **Quiet**, **Elevated**, **Watch**, or **insufficient_data**.

## Intended use

- Prioritising where to put money and instruments: which slopes in a valley deserve a ground
  sensor, a repeat survey, or a higher-cadence commercial tasking.
- Producing a defensible, reproducible, timestamped record of what the satellite archive did
  and did not show about a slope before an event.
- Feeding an exposure-prioritisation process on a horizon of months to years.

## Out-of-scope use

- **This is not a time-of-failure predictor.** It does not output a failure date, a failure
  window, or a time-to-failure, and no such field exists in any schema or report it writes.
  `validate-watch` fails the build if one appears.
- **The score is not a calibrated probability.** It is a robust z-score. There is exactly one
  positive event in the archive processed here, so no ROC curve, no calibration curve and no
  precision/recall figure is estimable, and none is reported.
- Not an evacuation trigger. A Watch tier is a reason to look harder, not a reason to move
  people. The layer that saves lives in serac is L2/L3 (seismic detection plus runout), not
  this one.
- Not a substitute for ground instrumentation on a slope already known to be moving.
- Not comparable with ITS_LIVE: the optical tracker is not autoRIFT (see below).

## Data

| Input | Source | Provenance |
|---|---|---|
| Sentinel-1 interferograms | ASF HyP3 `INSAR_ISCE_MULTI_BURST`, 20x4 looks (80 m) | Every product zip hashed on arrival, cropped to the AOI, then deleted (`retention: transient`); crops retained and re-hashable |
| DEM | Copernicus GLO-30 public COGs | Ledgered, windowed reads |
| Glacier outlines | RGI 7.0 official regional archives | **Mirror**, not the NSIDC original: NSIDC's endpoint answers 401 to an Earthdata bearer token and needs an interactive OAuth redirect. Fetched from the University of Bremen `rgi70_official` path, hashed and ledgered with that URL. CC BY 4.0 |
| Sentinel-2 L2A | Earth Search public COGs (B03 10 m, SCL) | Through the existing `EarthSearchSentinel2Adapter` |
| Tropospheric correction | MintPy `height_correlation` | **Not GACOS, not ERA5** — see limitations |

Track selection, the interferogram network, the slope-unit delineation and the MintPy config
are each hashed, and those hashes are carried in the reports and in the zarr attributes.

## Method

This describes the code as it is now. Where v1 did something else, that is said.

1. **Track selection** by a rule frozen in `track_select.SELECTION_RULE` and committed before
   it was ever run: LOS sensitivity to downslope motion over all AOI terrain steeper than 25
   degrees, DEM-simulated layover and shadow fraction over that same mask, scene count and
   largest temporal gap. Eligibility is a hard filter; the score only orders what survives it.
   v1 computed layover and shadow on the wrong sides of the slope. On the same committed
   listings the unchanged rule now selects path 129 for Chamoli (v1: 56). At Langtang it cannot
   separate path 121 (v1's) from path 19: the order depends on which nominal incidence angle is
   used, and with path 121 as delivered they tie. Path 121 is registered for v2. See
   `reports/watch/v2/track_rescore.json`.
2. **Network**: `n_conn = 2`, temporal baseline <= 36 days, plus annual anchors. A disclosed
   budget choice, not a science one.
3. **Slope units**: connected components of (aspect octant, 250 m elevation band) over terrain
   steeper than 15 degrees, with a circular-mean aspect smoother and small components dissolved
   into their longest-shared-boundary neighbour. **Not `r.slopeunits`** and not a hydrological
   half-basin delineation (GRASS containers are amd64-only here). Deterministic and hashed.
4. **Time series**: MintPy `smallbaselineApp`, two passes. Pass 1 is pinned to the pixel of
   highest mean spatial coherence, and pass 2 to the pixel of highest temporal coherence other
   than that one. In v1 pass 1 used a pixel MintPy drew at random, whose coherence MintPy sets to
   1.0, and at Langtang the "rule" returned that pixel.
5. **Aggregation**: median LOS displacement per unit per epoch, each pixel taken relative to its own
   mean level over its last 15 contributing epochs, so that pixels dropping out do not move the
   unit. A pixel contributes when its mean spatial coherence in the trailing 180 days is at least
   0.30, it is not in layover or shadow, and MintPy inverted it. The contributing pixel count is
   stored alongside every value. If the pixels that carried a series are replaced by others, it has no
   value for 180 days and then restarts; only the latest segment is scored. If they return, the series
   goes on however long the gap was. v1 used a coherence fitted over the whole archive and did not
   exclude layover or shadow.
6. **Anomaly model**: harmonic deseasonalisation (annual + semi-annual, fitted on the samples up
   to the step), trailing 180-day velocity and its change, then two robust z-scores — against the
   unit's own history, and against its peers at the same step **along the line of sight** —
   combined by taking the **minimum**. A delay shared by the whole scene cancels in the second and
   a seasonal cycle in the first. In v1 the shared delay did not cancel, because units were
   compared after dividing by their own sensitivity. Tier thresholds 2.0 (Elevated) and 3.0
   (Watch). A velocity needs 8 samples in its window (v1: 3). A unit without one is `insufficient_data`; in v1 it could be Quiet.
7. **Optical**: orientation-correlation NCC on Sentinel-2 B03 pairs, with a stable-ground noise
   floor measured on every pair, over imaged ground only. Reported alongside the InSAR tier; it
   does **not** enter the score, because the two have not been cross-validated.

**What is causal and what is not.** Scoring a step uses only cube values dated up to that step,
and which pixels and units count as measured depends only on interferograms ending by then. Both
are tested by truncating the inputs. The displacements themselves come from one network inversion
over the whole archive, and the reference point and MintPy's fitting mask depend on it, so
**the backtest is not causal end to end**.

## Metrics

There is no accuracy metric here, and that is the honest position, not an omission. What is
reported instead:

- The Chamoli walk-forward (v1, superseded): the labelled unit's tier at every monthly step, the lead time to
  its first Watch, and **the number of other units simultaneously at Watch** — the false-alarm
  burden, which is what decides whether the tier could be acted on.
- The Langtang result (v1, superseded), with observability separated from the absence of a
  precursor.
- Per-pair optical noise floors. The published v1 values are not valid (see below).
- Coverage: how much of each AOI the processed burst footprint actually images.

See `reports/watch/backtest_chamoli.md` and `reports/watch/backtest_langtang.md` for the v1
numbers, kept unedited. They describe what v1's code produced for one event each, not a
performance.

### v1 results: superseded

The table records what v1 reported and whether it still means anything. `PREREGISTRATION_v2.md`
gives the reason for each.

| v1 quantity | chamoli-rishiganga | lhende-khola-trishuli | status |
|---|---|---|---|
| v1 track | 56 ASC IW1 | 121 DESC IW3 | Chamoli wrong: the corrected rule gives 129. Langtang stands: 121 and 19 cannot be separated |
| v1 interferograms succeeded | 260 / 260 | 257 / 257 | stands, for those tracks |
| v1 archive span | 2016-01-08 - 2021-01-29 | 2022-01-05 - 2026-08-19 | stands |
| slope units, v1 and now | 6,541 | 26,935 | stands: no defect touches the delineation |
| v1 units measurable at >= 1 step | 375 | 3,879 | invalid: full-archive coherence mask |
| v1 source-zone units measurable | 0 of 780 | 5 of 48 | invalid: same reason, and at Chamoli the track |
| v1 tiers of those units | none | 1 Elevated, 4 Quiet | invalid: spatial z-score as well |
| v1 labelled unit | `insufficient_data`, LOS sensitivity | `insufficient_data`, too few samples | see below |
| v1 other units at Watch, median / max | 1 / 35 | 0 / 271 | invalid: spatial z-score |
| v1 median temporal coherence, imaged pixels | 0.139 | 0.622 | describes those stacks only |

What can and cannot be said:

- **Chamoli, labelled unit.** `su-05207` faces west (271 degrees). Its sensitivity was -0.074 on path
  56 and is about +0.11 on path 129, both under the 0.30 floor, so this unit cannot be scored on
  either track. That is geometry and does not depend on the defects. It is an observability
  statement, never "no precursor was detected".
- **Chamoli, source zone.** How many of the other units were observable is **not known**. v1's count
  used a mask that erased a pixel's early years if it decorrelated later. By geometry alone, 319
  of the 780 are below the sensitivity floor on path 129.
- **Langtang.** `su-03644` at Elevated and the four Quiet units have no standing. Neither the possible
  signal nor the null may be quoted.
- **Langtang, footprint.** v1's four bursts of path 121 covered 25% of the AOI, and 19,385 units (72%)
  lay outside them. That stands, and v2 is registered on the same bursts. Four bursts of path 19
  would cover about 80%.
- **Langtang, last months.** v1's network used no acquisition from 2026-04-26 to 2026-07-14, a 79-day
  hole ending six weeks before the event, bridged by one annual anchor. v2 closes it with 19 pairs
  (`reports/watch/v2/network_gap.json`).
- **The Chamoli source zone** spans 3,305-6,493 m (median 4,984 m), computed from the DEM. Stands.

**Measurability thresholds.** v1's `MIN_PIXEL_TEMPORAL_COHERENCE = 0.40` and
`MIN_PIXELS_PER_UNIT = 5` were not pre-registered, and decided the v1 result more than any
pre-registered value. v2 drops the first, applies the pre-registered 0.30 to a causal coherence
instead, and registers the 5. An earlier version of this card printed a sweep of the 0.40 cut and
said it was committed in both backtest reports. It is not: both reports say it "could not be
computed", no artefact holds the figures, and they have been removed.

### The optical layer

Four season-matched post-monsoon scenes per AOI, three annual pairs each.

| AOI | v1 stable chips | v1 median floor | v1 p95 floor | status |
|---|---|---|---|---|
| chamoli-rishiganga | 512 | 2.6 - 10.3 m | 54 - 59 m | v1 counted failed matches as zero; re-measure |
| lhende-khola-trishuli | 6,133 | 0.0 m | 1.5 - 2.7 m | v1 counted missing imagery as still ground; invalid |

v1 filled ground outside the Sentinel-2 tile with zeros. About 32% of the Langtang chips lie there.
Each matched itself perfectly at zero displacement, and they were most of the stable sample. This
card used to explain the v1 zeros as a property of well-correlated ground; that was wrong. v1's
significance flag was true of every measured Langtang unit and is void.

Unimaged ground is now skipped and failed matches are dropped. The floors have not been measured
again, so **no noise floor is claimed for either AOI**. The rule is still the median, which says
nothing about the tail: Chamoli's sample is small (512 chips in v1) and heavy-tailed. The optical
layer does not enter the watch score, so none of this affected a tier.

## Failure modes

- **False alarms from atmosphere.** The minimum-of-two-z-scores rule suppresses a delay shared by
  the whole scene but not a *localised* wet-delay cell sitting over one unit, nor a ramp across the
  scene that MintPy's linear deramping leaves behind. With `height_correlation`
  as the only tropospheric correction, this is the most likely source of a spurious Watch.
- **Missed motion under atmosphere.** A delay shared by the scene cancels only against other units,
  and only when they share acquisition dates. It stays in the unit's own history, widens that
  spread, and the smaller of the two z-scores counts. In a simulation (synthetic series, 20 of 300
  units given a downslope rate change, 30 draws; `reports/watch/v2/noise_study.json`), the share that ever
  reached each tier was, as the mean over the draws and in brackets the lowest and highest draw:

  | shared LOS noise per acquisition | tier | 20 mm/yr | 40 mm/yr | 80 mm/yr |
  |---|---|---|---|---|
  | 0 mm | Watch | 100 % (95 to 100) | 100 % | 100 % |
  | 2 mm | Watch | 69 % (10 to 100) | 93 % (45 to 100) | 100 % (95 to 100) |
  | 5 mm | Watch | 41 % (0 to 90) | 67 % (0 to 100) | 89 % (20 to 100) |
  | 10 mm | Watch | 32 % (0 to 95) | 45 % (0 to 100) | 67 % (0 to 100) |
  | 2 mm | Elevated or Watch | 95 % (20 to 100) | 100 % (95 to 100) | 100 % |
  | 5 mm | Elevated or Watch | 82 % (0 to 100) | 94 % (15 to 100) | 99 % (80 to 100) |
  | 10 mm | Elevated or Watch | 71 % (0 to 100) | 83 % (0 to 100) | 94 % (15 to 100) |

  All units in a draw share one history of the noise, so they are missed together. **In the worst
  draws at 5 and 10 mm, no unit moving at 20 mm/yr left Quiet**, and one real archive is one draw. An
  earlier version of this card showed a single draw and said that at least 95 % reached Elevated in every
  case. That was wrong.
- **Units that lose pixels to snow.** In the same study, static units were at Watch in 0.3 % of steps
  when 60 % of their pixels drop out for one to four months each winter, and in about 2 % when 90 % or
  all of them drop out for longer. Units with only a handful of coherent pixels in summer reached 4 %.
  Steady units were at 0.1 to 0.2 %. High source zones are the kind of unit that suffers most. A guard
  on the pixel count was tried and did not help (`PREREGISTRATION_v2.md`, R5).
- **Units under snow are not watched.** A unit that loses all its pixels for months has no score until
  it has 8 samples in 180 days again. In simulation, five months of full cover left 37 % of steps
  scored, and 192 days left 27 %.
- **A tier can be three months old.** The 8 samples need not be recent. If imaging stops, a unit keeps its
  tier, Quiet included, until its last sample is 96 days old at a 12-day revisit, or 138 at a 6-day one.
  `serac watch tiers` prints the date of the last measurement.
- **Units whose coherent pixels change.** If fewer than five pixels carry over from before a gap, the
  unit is `insufficient_data`, reason `pixel_set_changed`, although its ground is coherent, for at least
  180 days and until 24 new samples exist. A unit that never keeps five pixels from one summer to the
  next loses most of its record (36 % of the possible steps scored in simulation). Motion during the gap
  is not seen. Where winters pass 180 days, a few stray pixels just before the real ones return can also
  restart the series and shut the real ones out: with that in half the years, 12 % of the possible steps
  were scored.
- **The first year after a restart, and slow motion for longer.** The seasonal fit then has only the new
  samples, too few to tell a trend from a yearly cycle, and the unit is scored all the same. In simulation, static units were at
  Watch in 5 % of steps until a year after the restart, about ten times the rate for the same gap without one.
  Real motion reads low: units that began to move at 20 mm/yr 300 days after a restart were Quiet in 16 %
  of steps from day 90 to day 400 of the motion, against 2 % without a restart, and took 193 days to reach
  Watch, against 102. Waiting a year before scoring was tried and is not registered: it removes the false
  alarms, not the missed motion (`PREREGISTRATION_v2.md`, R5). Those Quiet steps all fall more than a
  year after the restart. `serac watch tiers` prints the date of a unit's last restart.
- **Partly moving units read low.** The velocity is a lower bound on that of the moving part. The
  shortfall grows as less of the unit moves, and is 55 to 80 % when just under half does. In simulation
  (synthetic, no real slope), in mm/yr:

  | simulated true rate | 45 % of pixels moving | 55 % | 75 % | all |
  |---|---|---|---|---|
  | 80 mm/yr | 16 | 64 | 75 | 80 |
  | 40 mm/yr | 15 | 25 | 35 | 40 |
  | 20 mm/yr | 9 | 12 | 16 | 20 |

  If only the moving pixels drop out, the unit's velocity is unreliable.
- **Units mostly in layover or shadow.** A unit is measured on its clear pixels, down to five of them,
  so it can be Quiet while nearly all of its ground was never seen. Its LOS sensitivity is still
  computed from all its pixels. The tier table prints the share of clear pixels, and a backtest counts
  the scored units with fewer than half. No minimum share is registered.
- **Upslope motion can raise the tier.** The score is the larger of a velocity and an acceleration
  term, so a large upslope velocity that slackens counts as downslope acceleration and can reach
  Watch. This is the registered rule.
- **Unwrapping errors.** A 2-pi cycle slip in a unit's pixels appears as a step in
  displacement and can look like an acceleration. The per-unit median absorbs isolated slips;
  it does not absorb a slip that affects most of a unit.
- **Reference-point contamination.** Every displacement is relative to one pixel. If that pixel
  itself moves, every unit acquires the same spurious LOS trend: the spatial comparison cancels
  it, but the reported velocities do not. The rule picks a coherent, low-slope, non-layover pixel
  to make this unlikely, not impossible. The pixel is chosen from the whole archive.
- **Units compared with too few others.** The spatial z-score needs peers. When nothing else is
  measurable at a step, or the peers have no spread, it is 0 and the unit reads Quiet.
- **Slope units that do not correspond to real failure blocks.** The segmentation follows
  aspect and elevation, so a failure spanning two aspect octants is split across units and each
  half is scored separately, diluting both.
- **Missing units.** A unit outside the burst footprint, below the LOS-sensitivity floor or left with
  fewer than five pixels clear of layover and shadow is reported `insufficient_data` and simply is
  not being watched. It is never reported Quiet, but a reader skimming a tier table can still
  mistake absence for safety.

## Physical limitations

These are properties of the physics and the sensor, not of the implementation, and no amount
of modelling removes them:

- **C-band decorrelation over snow and ice.** Sentinel-1's 5.5 cm wavelength decorrelates
  within days over fresh snow and over an active glacier surface. The exact surfaces most
  relevant to a rock-ice avalanche source zone are the ones this sensor sees worst, and the
  decorrelation is worst in winter and through the monsoon.
- **Layover and shadow.** A slope facing the sensor more steeply than the incidence angle lays
  over; a back slope steeper than 90 minus the incidence angle is in shadow. Sentinel-1 looks
  roughly east or west, so what is lost is ground facing the satellite: west faces on an ascending
  pass and east faces on a descending one. On Chamoli's path 129, 34 % of steep west-facing ground is
  in layover or shadow and 97 % is below the sensitivity floor. On Langtang's path 121 the
  figures for east-facing ground are 15 % and 98 %. North faces are almost never affected (under
  0.1 %); what they lose, they lose to snow. The code excludes flagged pixels, but its test uses
  each pixel's own slope and misses shadow cast by a distant ridge and ground that a neighbouring
  face is laid over onto.
- **LOS blindness by geometry.** For an ascending pass the horizontal and vertical components
  of downslope motion partially cancel on west-facing slopes: at 40 degrees slope and 35
  degrees incidence, an ascending track sees 96 per cent of the motion on an east-facing slope
  and 9 per cent on a west-facing one. A single track cannot watch a whole valley.
- **Brittle failure with little tertiary creep.** The whole premise of a kinematic watch layer
  is that a slope accelerates measurably before it fails. Crystalline bedrock failures —
  including the class of event serac exists for — can occur with little or no resolvable
  precursory displacement. **A Quiet tier on a competent rock slope is weak evidence of
  stability.**
- **Monsoon cloud gaps.** Optical tracking over High Mountain Asia is unusable from roughly
  June to September, exactly the season of greatest hydrological loading.
- **Resolution.** 80 m interferogram pixels cannot resolve a detachment smaller than a few
  hundred metres across, and a 30 m DEM cannot resolve the structure of a headwall.

## Compute

Track selection, slope units, aggregation, the anomaly model and the backtest all run on CPU
in minutes on a laptop. The InSAR processing is external (ASF HyP3) and the binding local cost
is disk and download bandwidth for the transient product zips, which is why the
stream-crop-delete retention exists.

## Reproducibility

`serac watch select-track` -> `plan-network` -> `submit-insar` -> `poll-insar` ->
`slope-units` -> `mintpy` -> `aggregate` -> `optical` -> `backtest`. Every step writes a
report under `reports/watch/v2/` carrying the hash of its inputs, and nothing can write over the v1
reports. The scoring code reads no file, takes no path argument, and transitively imports nothing
that could tell it where or when a failure happened; `tests/unit/watch/test_no_hindsight.py`
enforces that mechanically. `tests/unit/watch/test_anomaly.py` checks that the scoring, and
`tests/unit/watch/test_aggregate.py` that the cube's mask and coherence, do not change when later
data are removed. Neither covers the network inversion.

A v2 run needs 267 HyP3 jobs (11 to 13 GB of transfer) at Chamoli and 275 (about 11.7 GB) at Langtang.
v1's path-121 crops and its job list, which would have cut that to 19 jobs, are lost: there is no backup. `PREREGISTRATION_v2.md` has the details.
Nothing has been ordered.
