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
