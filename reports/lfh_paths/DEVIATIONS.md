# Deviations from, and readings of, the registered protocol

`protocol.json` (1.0.0) is never edited. This file records, with dates, every place where the
protocol had to be read one way or another, was changed, or could not be carried out.

## 2026-12-24: readings fixed before any record was opened

Written after the primary-station files had been downloaded and before any of them, or any
earthquake synthetic, had been opened. All that was known was which requests returned data and how
many bytes. None of these changes a threshold.

1. **Window.** M2's sealed configuration trims a record to 120 s before and 780 s after the
   origin. The protocol asks for 300 s before to 1500 s after. The records are prepared by M2's
   own functions with a copy of the sealed configuration in which only those two lengths differ.
2. **Radial direction.** Horizontals are rotated with the back-azimuth *at the station*. The
   source-to-station azimuth is not the same direction there; at Langtang the two differ by 3 to 8
   degrees. M2 uses the source azimuth, which is reported separately as a finding about M2.
3. **One sensor per station.** Where a station returns several location codes, the one in the
   sealed Langtang run is used, else the first in sorted order that has a vertical and two
   horizontals, else the first with a vertical.
4. **No interior maximum.** A correlation that is still rising at the edge of the search window
   has no maximum there, and the measurement fails.
5. **Ensemble delays.** For the source ensemble the broadband delay is searched over the full
   +/- 90 s, so a cycle skip between source models counts as source sensitivity. The narrow-band
   delay is searched within half a period of the nominal one.
6. **Reversed stations.** The lag of the *maximum* correlation is by definition rarely negative
   there. A component counts as reversed in an event when the most negative correlation within
   +/- 90 s is below -0.7 and larger in size than the most positive one.
7. **Event effect.** The grand level of the median polish belongs to the event effect: a delay
   common to every station cannot be told from an origin-time error. An event's relative delays
   for a wave type count only when at least three primary stations measured that wave type;
   with one or two, the polish returns zero or half a difference by construction, which would
   make PREM look better than it is.
8. **Held-out event effect.** For an event that was not in the fit, the event effect of the
   residual delays (measured minus predicted) is their median over that event's primary
   stations, per wave type.
9. **Fallbacks of the fitted methods.** A slope needs two stations at different distances in the
   same event. A sector with no training slope takes the uniform slope. A station delay that is
   not available takes the sector prediction plus the median offset between the station effects
   and the sector prediction at the other training stations, so the two kinds of number share one
   zero.
10. **What the event's shift and gain minimise.** The sum over the event's scored channels of
    misfit energy over data energy, on a 0.5 s grid of shifts within +/- 30 s, the same for every
    method. The channels scored for an event are those whose broadband measurement passes every
    rule against the unmodified PREM synthetic, the same channels for every method.
11. **Tier B.** Scored in a 40-150 s band with otherwise the same filter.
12. **Delay table for the synthetic force test.** Love and Rayleigh waves enter one inversion, so
    their difference matters there and one event effect is removed for both wave types together.
    The per-wave-type version is run as well and reported beside it.
13. **Noise window.** M2's preparation tapers the first 90 s of the 1800 s record, inside the
    noise window. That lowers the noise estimate somewhat and so raises signal-to-noise; the
    registered check at a threshold of 8 instead of 5 covers it.

## 2026-12-24: amendment 1.1.0, part one: how pre-event noise is estimated

*Results seen when this was written: none. No delay, amplitude or correlation of any earthquake
record had been computed. The records had been prepared and their station lists and raw count
ranges read. The problem was found on a noise-free PREM synthetic in a unit test.*

The registered rule filters the whole record and then compares the signal window with the
window 280 to 20 s before the origin. The narrow filters are so long at long periods that they
smear the earthquake back into that window. A noise-free PREM synthetic at 8 degrees cannot
read more than:

| Period | Z | R | T |
|---|---|---|---|
| 60 s | 7.0 | 5.4 | 7.7 |
| 75 s | 4.8 | 9.1 | 3.6 |
| 100 s | 3.3 | 2.0 | 2.2 |
| 125 s | 2.0 | 1.7 | 1.6 |

The floor is 5, so no record at that distance could pass at 75 s and longer, and the period
chain, which must start at 60 s or longer, would mostly have no start.

`protocol-1.1.0.json` changes one definition: the pre-event samples are cut out first and
filtered on their own. The threshold of 5 stays. The largest effect is on narrow bands. The
broadband measurements, which carry the verdict, are nearly unaffected (the leakage cap there is
80 to 400). Both ratios are stored with every measurement, and the verdict is also computed with
the registered one.

The polarisation check maximises a *normalised* correlation, which is flat when there is no
transverse motion at all. It is computed as the equivalent least-squares direction, which has a
definite answer there. This is a method of computing it, not a change of rule.

## 2026-12-24: amendment 1.1.0, part two: what the source ensemble may exclude

*Results seen when this was written: still none from an earthquake record. What had been seen: a
labelled synthetic recovery test (PREM with hidden delays on real pre-event noise), and the
sensitivity of the synthetics themselves to the source model at the stations that have data. The
counts below were known when the new rule was chosen.*

The registered rule excludes a measurement from everything when, across the source ensemble, its
delay moves by more than an eighth of a period **or its amplitude moves by more than 1.5x**. The
ensemble includes the nominal tensor at 5, 10, 15, 25 and 35 km whatever depth the tensor was
estimated at. Moving any of these sources from 5 to 35 km changes amplitude by more than 1.5x at
nearly every station. Computed from synthetics alone, of 160 station-components (Z and T, primary
stations with data) the registered rule passes **1**. No earthquake could be retained, and the only
possible verdict would have been "insufficient data" for a reason unrelated to the data.

Two changes, neither touching a threshold:

- **Each quantity is judged by its own sensitivity.** An unstable delay excludes the delay and
  removes the channel from scoring. An unstable amplitude excludes the amplitude ratio from the
  amplitude summaries only.
- **Depths within 10 km of the tensor's own.** Independent depth estimates of the same event (the
  other tensor products in the committed event details) differ from the nominal one by at most
  8.1 km. Testing a tensor fitted at 11.5 km at a depth of 35 km asks about an error the catalogue
  gives no reason to expect.

With both, 62 of 80 Z and 71 of 80 T components pass this rule, and 12 of 18 events could have the
three Rayleigh stations retention needs, before any signal-to-noise or correlation rule.

This loosens a quality rule, so it can only admit measurements the registered protocol would have
thrown away; it cannot remove one. The sensitivity over the full ensemble is stored with every
measurement. Under protocol 1.0.0 as registered the verdict is UNRESOLVED (evidence floor not
met), and that is reported beside the amended one.

## 2026-12-24: what the recovery test showed, before the records were measured

`recovery.json`, `provenance: synthetic`. Hidden delays and gains were put into raw counts on real
noise for eight events. Broadband delays came back within 0.6 s and gains within 5 % on Z and T.
From 22 to 60 s, 95 % of delays came back within 0.5 s. **Love-wave delays at 75 s and longer did
not** (median error 2.4 s, up to 24 s, on measurements that passed every rule): there the noise
comes from the 260 s before the event, too short to judge a 100 s wave. No rule is changed for
this. Those periods are reported as registered and marked unreliable, and no conclusion is drawn
from them.

Not carried out: recovery for the other ten events, stopped to free a shared processor.

## 2026-12-24: the registered analysis stops at its floor, and an exploratory one replaces nothing

*Results seen when this was written: every broadband measurement; the narrow-band delays beside
the GDM52 prediction for the same path; and the best broadband correlation of each channel with
plain PREM, GDM52-corrected PREM and ak135f. Not seen: any held-out score, any force recovered
from delayed synthetics.*

**The registered verdict is UNRESOLVED.** No event keeps three primary stations with a passing
broadband Rayleigh measurement, under protocol 1.1.0 or 1.0.0. The rule that removes them is
correlation of at least 0.7 with the PREM synthetic, and it removes records with a signal-to-noise
ratio over 100. The protocol assumed a wrong model would show up as a *delay* of an otherwise
similar waveform. On these paths the error differs so much between 25 s and 60 s that the waveform
itself changes. The rule therefore discards the evidence in proportion to how wrong the model is.
That is a fault in the protocol, found after looking, so the rule is not changed and the verdict
stands.

What follows is **exploratory**. It was designed after seeing the results listed above and cannot
return any of the registered verdicts.

- *Channels*: Z and T at primary stations of tier-A events, signal to noise at least 5, radiation
  ratio at least 0.3, station not flagged. Similarity to any model plays no part. An event needs
  three stations.
- *Delays*: narrow-band only, each passing its own registered rules, whether or not the broadband
  measurement did.
- *Score*: as registered (one shift and one gain per event, median over channels, median over
  events, bootstrap over events), in 20-150 s and in 40-150 s.
- *Methods*: those that need no broadband delay: none, ak135f, gdm52, regional_phase_velocity and
  sector_phase_velocity, the last two fitted without the scored event, then without its region.
- *GDM52 reference*: the registered definition needs the phase velocity of the synthetics. Measured
  between two distances, as planned, it is not smooth in period (Rayleigh 3.99, 4.11 and 3.99 km/s
  at 45, 50 and 60 s), which no PREM is. The PREM velocities printed in the GDM52 files are used as
  a second version. Both are reported.
- *Force test*: the registered synthetic test, with the GDM52 prediction for the Langtang paths in
  place of the measured table, and event-to-event scatter from the narrow-band residuals.

## 2026-12-24: the polarity flag misreads a wrong model as a reversed sensor

*Results seen when this was written: everything, including the exploratory scores and the force
test. This is a change after the fact.*

The registered flag calls a component reversed when, in three events or more, the largest negative
correlation with PREM is below -0.7 and beats the positive one. It flagged the verticals of MM.NGU,
NK.KKN and IN.SHL and the transverse of IN.SHL. The flag assumes PREM is right to within half a
cycle. It is not: with the GDM52 dispersion applied, the verticals of MM.NGU and NK.KKN for the
strongest event (us6000b26j) correlate at +0.90 and +0.95.

- The registered verdict does not depend on it. Ignoring the flag, no event has more than two
  primary stations with a passing broadband Rayleigh measurement.
- The exploratory analysis was first run with the flag, as planned.
- It was then run with the same rule read against GDM52-corrected PREM. That was no better: it
  flagged the transverse of II.NIL in ten events, and changed with the band, because the positive
  and negative peaks of a long wavetrain are nearly equal. Those results are not reported.
- The final version uses the sign of the correlation at the predicted time, at 60, 75 and 100 s
  only, where PREM and GDM52 agree to a small part of a cycle. A channel is left out when the
  median over three or more values is negative. Only IN.SHL fails, on both components; II.NIL,
  MM.NGU, MM.TGI and NK.KKN are positive in every event.
- `results.json` holds the first and the final version; the final one is quoted. Each change was
  made for a stated fault in the rule, but knowing the scores that came before it.

## 2026-12-24: after review

*Results seen when this was written: everything above, and an independent review that recomputed the
delays, the scores and the force test. Every change here is after the fact. The registered verdict
does not read any of it and stays **UNRESOLVED**.*

**What GDM52 is compared with.** GDM52 gives a velocity as a difference from PREM, and a delay needs
the velocity of the synthetics. Both references used before were wrong for Syngine's `prem_a_20s`:

- The registered definition (two distances) is noisy, as already noted.
- The PREM printed in the GDM52 files has a 3 km ocean. Syngine's has rock there, which slows Love
  waves by 3 % at 25 s. `prem_modes.py` solves both: with the ocean it matches all 24 printed
  velocities within 0.0015 km/s.
- `prem_a_20s` also differs from PREM. Syngine's `prem_a_5s`, fitted over 30 to 60 degrees, follows
  the exact modes within 0.15 % from 25 to 60 s and 0.45 % at 125 s, for both wave types.
  `prem_a_20s` runs ahead of it by up to 4.6 s over 12 degrees, growing linearly with distance. The
  cause was not established.

The reference is now the exact PREM without an ocean plus that measured difference
(`synthetic_reference.json`, `scripts/reference_lfh_paths.py`). The two older references stay in
`results.json` as named methods. For this, two Syngine tensor sets (14 MB) were fetched.

The review measured the same thing by fitting phase against distance over 6 to 17.5 degrees. For
Rayleigh waves the two agree within 0.007 km/s up to 75 s and 0.013 beyond. For Love waves at 50 s
and longer that fit is not reliable: it depends on which tensor component is used (4.45 or 4.49 km/s
at 60 s) and changes when the distances go out to 36 degrees (4.52). The 5 to 6 s Love residual the
review reported at 50 to 75 s came from it; with the reference used here the residual there is 3.1 s
or less.

**Faulty channels.** The rule "median correlation below zero at 60, 75 and 100 s" misses a channel
that is a quarter of a cycle out, whose correlation is near zero. With the corrected reference
IN.SHL's vertical reads +0.02. The threshold is now 0.5, a sixth of a cycle. It leaves out IN.SHL and
nothing else, so the scored set is the same 13 events and 61 channels as before.

**Competitors added to the scores.** One curve, GDM52 averaged over all scored paths, to test
whether its geography helps; and GDM52 with its sign reversed, as a control.

**Force test.** Rows are now separate for each source duration, because the error depends mainly on
it. Added: 30 s sources, noise, zero-delay rows with noise, the duration at half peak and between 5
and 95 % of the energy, and the correlation of the recovered with the true force. The sweep over a
uniform delay per degree was dropped and the draws are 48 per duration. The noise is random noise in
M2's band, its RMS a share of the signal's, which is kinder than station noise. The first version of
the table is kept in `results.json` as superseded.
