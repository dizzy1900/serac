# ADR-0018: Force-history inversion accepts broadband channels decimated to 1 sps

Date: 2026-12-24

## Status

Accepted

## Context

M2 read LH? channels only. For the motivating event that left too few stations to pass the
geometry limits, although BH? and HH? records from ten more stations within 15 degrees were
open. The working band is 20-150 s, so nothing in a broadband record above 0.4 Hz is needed.

Problems that came to light while adding them:

- The fetcher merged gaps with zeros. The committed LH? records of G.WUS for Langtang contain
  260-286 s of zeros, so the "3 stations" in the published refusal were 2 with usable data.
- `1`/`2` channels were treated as north/east whatever their StationXML azimuth. In the
  Blatten set FR.RIVEL LH1 points to 137 degrees and OE.CONA LH1 to 284.
- Channel weights are one over the trace RMS, so a flat-lined channel would outvote every live
  one. NK.KKN BHE is flat-lined at Langtang.
- Some open broadband metadata contradicts itself: the response stages of UU.NLU compute to
  about 0.03 of its stated sensitivity, and those of CB.GOM to 0.5.
- BH? and HH? name a sampling rate, not a sensor. Several are 5-30 s instruments.

## Decision

- One band per station: LH?, else BH?, else HH?.
- BH? and HH? are low-passed with a zero-phase FIR (0.4 Hz) and sampled on whole seconds
  **before** response removal. At the native rate the 60 dB water level damps long periods.
- A channel is dropped, with a note in the report, for a gap over 5 s, for a flat line, for a
  missing azimuth on a `1`/`2` channel, when metadata makes a sensor's horizontals parallel,
  when the response stages and the stated sensitivity differ by over 10 %, or when the sensor's
  response at the band centre (55 s) is under half its sensitivity.
- Horizontal kernels are projected onto the sensor's real bearing.
- All six events are fetched under one station-choice rule, into
  `data/fixtures/lfh/multiband/`. The LH-only sets stay as the regression baseline.
- `min_stations`, `max_azimuthal_gap_deg` and `min_variance_reduction` are unchanged, and no
  signal-to-noise cut is added.
- `serac lfh seal --supersede` keeps the earlier seal unchanged beside the new one, and the new
  one records the hash it replaced.

## Amendment, 2026-12-24: the amplitude cut works in both directions

This rule was added **after seeing the reproductions fail**. It was not fixed in advance.

On the multiband inputs Bingham Canyon computed, but Taan Fiord (variance reduction 0.169) and
Lamplugh (0.116), which had both computed on LH-only inputs, refused on the 0.20 floor. Adding
stations one at a time showed why. Decimated stations in general cost little. ZQ.GAGA, whose HH2
peaks at a few thousandths of the median, took Lamplugh from 0.60 to 0.12. `amplitude_outlier_factor`
(20) dropped channels that were too loud and kept ones that were too quiet, and 1/RMS weighting
hands a near-dead channel control of the fit.

The same factor and the same peak-amplitude measure now apply in both directions. No new number
was introduced. CN.YUK4, whose horizontals hold Taan Fiord down in the same way at about 0.07 of
the median, is **not** caught, and the factor was not moved to catch it. The four reproductions
were re-run once under the change, and the failed runs are kept beside the superseded seal.

The underlying weakness is the 1/RMS weighting itself. It is left for a later version.

## Consequences

Decimated BH? matches archived LH? from the same sensor at r > 0.999 with under 4 % misfit at
II.NIL and KC.MRZ1 (`tests/unit/models/lfh/test_waveforms_and_config.py`). Results sealed
before this date came from different inputs and are not comparable station for station.
