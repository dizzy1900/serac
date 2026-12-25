# Pre-registration: how wrong is PREM on the paths M2 uses at Langtang?

- Protocol: `reports/lfh_paths/protocol.json`, version 1.0.0, pinned by hash in
  `tests/unit/models/lfh/test_path_protocol.py`. Where this text and the JSON differ, the JSON
  is the protocol.
- Registered 2026-12-24, **before any earthquake waveform or synthetic seismogram was fetched
  or computed**. What had been read: ComCat catalogue queries and event details, EarthScope
  station metadata, the Syngine model list, the GDM52 web pages (not the model files), three
  Crossref records, and the station list of the sealed Langtang run as committed in
  `reports/m2/langtang-lhende-2026.json`.
- Nothing in this document is a measurement. Every expectation is labelled as one.

## Why

M2 inverts long-period seismograms for a landslide force history using Green's functions
computed in PREM (Dziewonski & Anderson 1981, doi:10.1016/0031-9201(81)90046-7) by Syngine
(Krischer et al. 2017, doi:10.1785/0220160210). At Langtang the ten usable stations lie 0.5 to
14.8 degrees away across Himalayan and Tibetan crust. Two designs for M2 v0.3 named the Earth
model as the largest untested assumption; they *expect* delays of tens of seconds at 20-50 s,
and a synthetic test of theirs passed the fit floors while reading peak force 1.65-2.04 times
too high. Those are expectations and a synthetic result. Nobody has measured the error.

Shallow earthquakes near Langtang with published moment tensors are sources of known mechanism
whose waves reach the same stations. Comparing their records with PREM synthetics measures the
error directly, without touching a landslide record.

## Independence

No Langtang 2026 or Blatten 2025 waveform is fetched, opened, plotted or inverted, and M2 is
not run on either. Both are already scored under the sealed configuration and this study must
not become a second look at them. From those events only the committed station geometry is
read. The M2 configuration, gates and seal are read and never written. The output is a table,
a module and a recommendation.

## 1. What each number answers

| Number | Question it answers | What it does not answer |
|---|---|---|
| Broadband delay (20-150 s, M2's own filter), per event, station, wave type | By how many seconds does the wavetrain M2 fits arrive later than PREM says? | Where along the path the delay accrues |
| Narrow-band delay at 22, 25, 27, 30, 32, 35, 40, 45, 50, 60, 75, 100, 125 s | Is the error a time shift or dispersion? Which periods are safe? | Phase velocity at a point |
| Amplitude ratio, absolute | Is PREM's amplitude level right on these paths? | Only to within the spread of published moments (up to 2.35x for one tier-A event) |
| Amplitude ratio, event-relative | Does one station or one period read high or low against the others? | The level |
| Held-out variance reduction, leave-one-event-out | Does a correction predict waveforms of an earthquake it has not seen? | Whether it holds at another source region |
| Held-out variance reduction, leave-one-region-out | Does it hold at a source region it has not seen? | Whether it holds for a surface force at Langtang |
| Synthetic force test | What does a timing error of the measured size do to peak force, bearing and duration at the Langtang geometry? | What the Langtang records contain |

Rayleigh waves are measured on Z, Love on T. R is measured and reported but decides nothing:
it is the noisier Rayleigh component and the one most exposed to off-great-circle arrival.

The delay is positive when the observation is late. All delays that enter a fit, a score or a
decision are **event-relative**: the event effect of a two-way median polish over events and
stations is removed. Section 2 says why.

## 2. Separating path from source

An earthquake is only a known source to the accuracy of its catalogue entry. The committed
event details show how loose that is: W-phase centroids of these M 5.2-5.9 events sit up to
tens of kilometres from the hypocentre, centroid times differ from origin times by as much as
10 s for tier-A events (18 s for the M 6.3), and two tensor products for the same event differ
in scalar moment by up to a factor 2.35 among tier-A events (us7000incn). Catalogue origins
state horizontal errors of 2.6-8.7 km and origin-time errors of 0.7-2.4 s.

| Source error | What it does | How it is bounded or removed | What remains |
|---|---|---|---|
| Origin time | One delay common to all stations, components and periods of an event | Removed: event-relative delays; each held-out event gets one common time shift for every method alike | A uniform path delay is indistinguishable from an origin-time error. Absolute delays are reported with a floor of 3 s or the catalogue time error, whichever is larger |
| Epicentre | About 2.9 s per 10 km, opposite sign at opposite azimuths | Hypocentre used, not centroid. Bounded per event by the catalogue horizontal error. Averaged down across events at different places. A sensitivity fit adds per-event time and relocation terms with priors of 2 s and 10 km | The north-west and south-east station groups are nearly opposite, so for one event a mislocation along that line is collinear with a NW-minus-SE path difference |
| Depth | Changes Rayleigh excitation and, near a spectral hole, initial phase | Source ensemble: nominal tensor at 5, 10, 15, 25, 35 km. A measurement that moves by more than T/8 in delay or 1.5x in amplitude across the ensemble is *source-dominated* and enters no fit | Depth itself is not estimated |
| Mechanism | Unstable phase and amplitude near radiation nodes | Every alternative tensor product joins the ensemble; a radiation-node rule drops stations under 0.3 of the azimuthal maximum | Errors shared by all tensor products |
| Scalar moment | Scales every amplitude of an event | Event-relative amplitudes; one gain per held-out event for every method alike | The absolute level, to the spread of published moments |

Co-located pairs give an empirical check that needs no model: four pairs of tier-A events lie
within 30 km of each other. The median absolute difference of their delays at a common
station, over the square root of two, is the single-measurement error from source and noise
together. It is reported and set beside every threshold below.

**Not identifiable from these data, stated now so it is not discovered later:**

- a delay common to all stations versus an origin-time error;
- a location bias shared by a cluster (the events were located with the same global network);
- where along a path a delay accrues;
- the excitation of a surface force at Langtang. Every source here is an earthquake at
  5-40 km depth somewhere else. Amplification by structure at the Langtang source is not
  measured at all, and neither is anything specific to a force at 0-1 km depth;
- the absolute amplitude level to better than the moment spread. This study therefore
  **cannot confirm or refute the 1.65-2.04 peak-force over-read through amplitudes**. It can
  only say what the measured *timing* error does to a synthetic force (section 7);
- anything at KC.MRZ1, for which EarthScope returned no channel metadata at any earthquake
  epoch, and anything per-station at TJ.MURGB and TJ.SAREZ, whose channels open in 2024-2025
  and can see at most two tier-A events.

## 3. Transfer

Every source is somewhere other than Langtang. The candidates fall in six regions around it:

| Region | Distance from Langtang | Azimuth | Tier-A events | Tier B |
|---|---|---|---|---|
| near (Gorkha aftershock zone) | 0.87 deg | 145 | us100029rn | us200029bt (M 6.7, 0.67 deg) |
| east (Dingri) | 1.6-2.0 deg | 66-84 | us10005j6b, us70008cld, us7000pyq7 | |
| northeast (Xaitongmoin) | 2.8 deg | 40-41 | us2000gj0i, us2000iws8 | |
| north (Tibetan plateau) | 4.0-5.9 deg | 358-31 | us60008clh, us60008ecp, us6000g7wd, us7000mpe2 | us6000b26j (M 6.3) |
| west (western Nepal) | 3.0-4.0 deg | 282-292 | us7000incn, us6000jivm, us6000lcgj, us7000l8p5 | |
| southeast (Bhutan, Assam) | 3.8-4.5 deg | 100-114 | us2000hd8v, us7000sr9j | |

Three tests, in increasing severity:

1. **Leave one event out.** A correction that fails this is not a correction.
2. **Leave one region out.** Fit on five regions, predict the sixth. If skill here falls more
   than 0.15 in variance reduction below leave-one-event-out, the correction belongs to the
   sampled sources and cannot be carried to a source that was not sampled, which is what
   Langtang is.
3. **The near fold.** The one region within 1 degree of Langtang, predicted from the other
   five. This is the only direct test at Langtang's own source region and it rests on one
   M 5.5 aftershock of May 2015, when four of the ten stations had open channels, plus the
   M 6.7 at 40 s and longer as support. If it cannot be run, a recommendation is issued only
   as "for trial; transfer to Langtang's own source region untested".

Geometry is used to say when transfer should fail, before seeing whether it does. For each
event and station the protocol records the cross-track offset of the event from the
Langtang-to-station great circle. An event within 150 km of that line, on the station's side
of Langtang, sends its waves down the far part of the very path Langtang's waves take: western
Nepal for II.NIL, the near, east and Bhutan-Assam events for the south-east stations.

Transfer is expected to fail when:

- the event and Langtang lie on opposite sides of a strong lateral boundary for that station.
  Paths from Langtang to the south-east stations follow the Himalayan front and foreland;
  paths from plateau events to the same stations cross the plateau and the range;
- the cross-track offset is large. North-region events sit roughly 300-630 km off the Langtang
  paths to the far stations;
- the delay accrues near the source, so that a station term carries other sources' structure;
- the correction is a per-station constant but the delay grows with distance. NK.KKN is the
  plain case: 0.5 degrees from Langtang, 0.7-6.4 degrees from every earthquake here. Nothing
  learned at KKN applies to Langtang.

Reported: skill per held-out region, the Spearman correlation of held-out residual delay with
cross-track offset, and on-path against off-path medians.

## 4. Data

### Events

Chosen by rules that read the catalogue only, and re-derived from the committed ComCat
responses by `serac.models.lfh.paths.protocol.select_events` in a test, so the list below is
the output of the rules and not a selection.

- USGS ComCat, 2015-04-25 to 2026-12-24, within 6 degrees of 28.2710 N 85.5150 E, with a
  moment-tensor product and a moment magnitude (Mww, Mwc, Mwb or Mwr).
- Tier A: 5.2 <= M <= 6.0. Tier B: 6.0 < M <= 6.7, used at 40 s and longer, never to fit.
  Above 6.7: excluded as finite sources. That removes the Mww 7.1 of 2025-01-07
  (us6000pi9w), the Mww 7.8 Gorkha mainshock and the Mww 7.3 of 2015-05-12.
- Catalogue depth at most 40 km.
- Not contaminated: no other event within 12 degrees with magnitude at least M - 0.7 from
  1800 s before to 900 s after the origin, and no M >= 6.5 anywhere from 3 h before.
  This removes us2000292y and us20002ek5, each about half an hour after a great earthquake.
- After fetching, by rule and not by fit: an event is retained when at least three primary
  stations give a passing broadband Rayleigh measurement.

The start date is 2015-04-25, earlier than the June 2015 of the brief, so that Gorkha
aftershocks are candidates. They are the only sources within a degree of Langtang.

Result: **16 tier-A events, 2 tier-B, 5 excluded.** Three tier-A events (us10005j6b,
us2000iws8, us6000lcgj) would be excluded by a stricter contamination rule (M - 1.0, +1500 s).
They are kept, flagged `contamination_margin`, and every decision is recomputed without them.
I chose the 0.7 threshold knowing which events it keeps; that is why the stricter variant is a
registered robustness check and not an afterthought.

Two tier-A events have a single tensor of a different kind (us10005j6b: Mwc only;
us7000l8p5: Mwb only). They are kept and a robustness check drops them.

Source parameters: hypocentral origin time and epicentre; the preferred tensor product's six
components, moment and depth. Not the centroid time or position (section 2).

### Stations

Primary: exactly the ten stations of the sealed Langtang run.

| Station | From Langtang | Sector | Vertical-channel metadata open (`primary_epochs_all_time.txt`, read 2026-12-24) | Tier-A events inside an open epoch |
|---|---|---|---|---|
| NK.KKN | 0.51 deg, az 204 | near | from 2016-05-22 | 15 |
| IN.SHL | 6.27 deg, az 114 | southeast | from 2007 | 16 |
| MM.NGU | 11.06 deg, az 127 | southeast | from 2017-08-10 | 14 |
| II.NIL | 11.80 deg, az 300 | northwest | from 1994-12-18 | 16 |
| MM.TGI | 12.87 deg, az 123 | southeast | from 2017-08-10 | 14 |
| TJ.MURGB | 13.81 deg, az 319 | northwest | from 2025-01-09 | 2 |
| TM.MHIT | 14.46 deg, az 125 | southeast | from 2009 | 16 |
| KC.MRZ1 | 14.66 deg, az 343 | northwest | none returned (HTTP 204) | null |
| TJ.SAREZ | 14.78 deg, az 316 | northwest | from 2024-09-04 | 2 |
| TJ.MANEM | 14.83 deg, az 312 | northwest | 2009 to 2020-08-18, and from 2024-09-07 | 10 |

An open epoch is not evidence that data exist. EarthScope's availability service is retired
(HTTP 404, "This service has been retired") and has-data filtering on the station service
returns HTTP 410, so presence of data is unknown until the fetch. The last column is an upper
bound.

Auxiliary: every other permanent-network station within 0.5-15 degrees of Langtang with a
long-period or broadband channel open over the event window. Measured the same way, reported,
and used in one place only: the "+aux" variants of the regional fits. Never scored.

### Bands, windows, measurement

- Records from 300 s before to 1500 s after the origin, prepared by M2's own
  `usable_traces` and `prepare_channels` under the sealed configuration, so a channel M2 would
  refuse is refused here for the same reason. LH before BH before HH. Rotated to radial and
  transverse with the StationXML azimuths.
- Broadband: M2's 20-150 s band-pass. Narrow: zero-phase Gaussian filters at the 13 periods;
  25-125 s are the periods GDM52 tabulates.
- Signal window from distance/4.6 km/s minus 60 s to distance/2.4 km/s plus 120 s after the
  origin; noise window 280 to 20 s before it.
- Delay: lag of the maximum normalised cross-correlation of observation with synthetic, within
  90 s. Narrow-band delays are unwrapped from long period to short, each searched within half
  a period of the next longer one. The chain is valid only if it starts at 60 s or longer.
- Synthetics: Syngine `prem_a_20s` with a moment-tensor source, requested as M2 requests its
  Green's functions, source-time function included, so the comparison is the one M2
  experiences. They are modelled, `provenance: derived`, never observations.

### Quality rules

All read the record, its metadata or the synthetics. None reads the fit of a correction.

| Rule | Threshold | Treatment |
|---|---|---|
| Signal to noise | at least 5 in the band measured | measurement fails |
| Correlation at the chosen lag | at least 0.7 | measurement fails |
| Cycle-ambiguous | a second correlation maximum at 0.9 of the first | reported, enters no fit |
| Source-dominated | delay half-range over T/8, or amplitude spread over 1.5, across the source ensemble | reported, enters no fit |
| Radiation node | synthetic under 0.3 of the azimuthal maximum | reported, enters no fit |
| Clipped | a raw sample within 1 % of 2^23 counts, or 5 equal samples at the extreme | channel dropped for that event |
| Dead, gappy, bad response | M2's input rules, unchanged | channel dropped for that event |
| Misoriented | Rayleigh polarisation off the metadata by a median over 20 deg on 3 or more events, interquartile range under 15 deg | station's horizontals excluded everywhere; offset **reported, not applied** |
| Reversed | correlation below -0.7 on 3 or more events | component excluded; reported |
| Gain-suspect | station amplitude ratio, event median removed, outside 0.5-2 on 3 or more events | out of amplitude summaries, kept for delays; reported |

Nothing is repaired, re-oriented or re-scaled. Every failing measurement is written to
`measurements.jsonl` with its reason. The station-health flags are a result in their own
right: a misoriented or mis-gained station hurts M2 whatever the Earth model.

## 5. Methods compared

In order of complexity. The simplest that wins on left-out events is preferred.

| Method | What it is | Fitted parameters |
|---|---|---|
| none | PREM as M2 uses it | 0 |
| ak135f | Syngine `ak135f_5s` in place of PREM: a 1-D model with a continental crust | 0 |
| gdm52 | PREM plus the path-integrated phase delay of the GDM52 phase-velocity maps (Ekström 2011, doi:10.1111/j.1365-246X.2011.05225.x), 25-250 s, openly served, about 20 MB | 0 |
| uniform slowness | delay grows with distance, one rate per wave type, same at all periods | 2 |
| sector slowness | the same per station sector | up to 6 |
| station delay | one delay per station and wave type | up to 20 |
| regional phase velocity | delay grows with distance at a rate that depends on period | 26 |
| sector phase velocity | the same per station sector | up to 78 |

Estimators are medians, within-event Theil-Sen slopes and a two-way median polish. There is no
damping, weight or outlier threshold to tune. No method corrects amplitude.

GDM52's reference velocity is not assumed to equal Syngine's PREM: the synthetic model's own
phase velocity is measured from its synthetics at two distances. GDM52 is smooth over
hundreds of kilometres and stops at 25 s; it is included because it is published, small and
has no parameter to fit, not because it is expected to be right in detail.

With at most 16 events the 26- and 78-parameter methods are listed for completeness. I expect
them to be undetermined and say so now.

## 6. Decision rules

Scored on Z and T of primary stations: variance reduction in M2's band over the signal
window, with one time shift (at most 30 s) and one gain per held-out event, the same for every
method. Event score is the median over its channels; the aggregate is the median over events;
uncertainty is a paired bootstrap over events.

**Evidence floor.** At least 8 tier-A events retained, in at least 4 regions, and at least 5
far stations with 3 or more events each, at least 2 of them in each sector. Below the floor
the verdict is *unresolved*, for the sector concerned or overall.

**"PREM is adequate here"** requires all of:

- 90th percentile of |relative delay| at far stations at most **5 s** (a quarter of M2's
  shortest period);
- at every period from 25 s with 20 or more measurements, median |relative delay| at most
  **T/8**;
- no method beats *none* by the win margin;
- leave-one-event-out median variance reduction under *none* at least **0.60**;
- event-relative station amplitudes within **0.67-1.5**;
- synthetic test at the measured delays: median peak-force ratio within **0.85-1.15**, bearing
  error at most **10 deg**, duration ratio within **0.8-1.25**.

**"A correction is recommended"**, for the simplest method meeting all of:

- win margin over *none*, leave-one-event-out: median gain at least **0.10** with the
  bootstrap 5th percentile above zero; and at least **0.05** over the next simpler winner;
- leave-one-region-out: gain at least **0.10**, 5th percentile above zero, median variance
  reduction at least **0.50** and not more than **0.15** below leave-one-event-out;
- residual relative delay after correction, leave-one-region-out: median at most **3 s**,
  90th percentile at most **7.5 s**;
- near fold: at least two thirds of channels improved and median residual at most **5 s**. If
  the near fold cannot be run, the label "transfer to Langtang's own source region untested"
  is attached. If it runs and fails, the verdict is *unresolved*;
- synthetic test at the residual delays: median peak-force ratio within **0.8-1.25**, 90 % of
  draws within **0.67-1.5**, median bearing error at most **15 deg**.

A recommendation is a candidate for M2 v0.3 to adopt and seal under its own gate. It changes
nothing in M2.

**"A Langtang force estimate at this geometry cannot be trusted"** requires all of: the floor
is met; PREM is not adequate and no correction qualifies; median |relative delay| at far
stations at least **10 s** (half M2's shortest period), or at half or more of the far stations
the delay scatters between events by **5 s** or more so that no station term can fix it; and
in the synthetic test at the measured delays at least half the draws put peak force outside
**0.67-1.5** or the bearing off by more than **30 deg** while at least half of those still
pass M2's 0.20 variance-reduction floor. If instead the biased draws fail the floor, the
verdict is *refusal expected*: M2 would decline rather than publish a wrong force, which is a
safe failure and is reported as one.

**"Unresolved"** is every other case, with the reason named: floor not met; a win that does
not survive leaving a region out; a failed near fold; a verdict that changes under any
robustness check (margin events dropped, signal-to-noise 8, single-tensor events dropped,
relocation terms added, Rayleigh only, tier B added); more than 30 % of short-period
measurements cycle-ambiguous.

One verdict per station sector and one overall, the overall being the worse.

## 7. What a timing error does to a force

Tested with **labelled synthetics**, `provenance: synthetic`, never under `data/`.

- Geometry: the 28 channels of the sealed Langtang run and its nominal source.
- True source: 2.0e11 N peak, one sine cycle, 60 s and 120 s long, plunging 30 degrees, at
  eight bearings.
- Data: PREM Green's functions convolved with the true source, noise-free, then delayed per
  station and wave type by the measured table (as time shifts, and separately as
  period-dependent phase shifts), 100 bootstrap draws over events per case.
- Inversion: the sealed M2 code and configuration with unmodified PREM Green's functions.
- Read off: recovered over true peak force, bearing error, duration ratio, variance reduction,
  and whether M2 would refuse.
- Also run, whatever the verdict: delays growing at 0 to 6 s per degree, and the measured
  table scaled by 0 to 2, to show the shape of the dependence.

It is noise-free with a known location, so real records can only do worse. It shows what a
timing error alone does. It says nothing about what the Langtang records contain.

## How little this can show

- At most 16 small earthquakes, fewer after signal-to-noise. Tier-A events below M 5.4 may not
  rise above noise beyond 60 s at 10-15 degrees, and then their narrow-band chains have no
  valid anchor.
- The north-west sector rests on II.NIL and TJ.MANEM. If MANEM returns no data the sector is
  unresolved by rule.
- A station median from three events with a 4 s single-measurement error is uncertain by about
  2.3 s, half the adequacy threshold. Thresholds of 3-5 s are near what these data can resolve.
- Six folds, one of them a single event at four stations, are a thin test of transfer. A
  bootstrap over 16 events cannot certify a small gain; a win here means nearly every event
  agrees. A null result is weak evidence of no effect.
- An earthquake is not a landslide. A correction that predicts earthquake waveforms corrects
  propagation, not excitation by a surface force at Langtang.
- A good outcome here would make the Earth model one fewer untested assumption. It would not
  make the Langtang force history right.

## Budget and conduct

Downloads under 500 MB in total (observed records capped at 400 MB, primary stations first);
stop if free disk falls below 9 GB. Every fetched file gets a `data/manifest.jsonl` row.
Requests carry a generic client name. Deviations from this protocol go in
`reports/lfh_paths/DEVIATIONS.md` with the reason and whether any result had been seen; the
protocol file itself is never edited.
