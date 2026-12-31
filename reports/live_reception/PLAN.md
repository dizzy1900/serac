# Plan: how late live seismic records arrive, and how often they stop

Written on 31 December 2026, before any measurement, by an AI agent (Claude). No person has reviewed it. It is not
changed after its own commit: what is learned later goes into the last section, "Changed afterwards".

**What this can show:** the delay of 15 stations, on four hours of one day, at one computer on one internet line.
**What it cannot show:** storms, winters, power cuts at a mountain station, or a bad week. It tests no detector, and it does not prove that
180 s can be met.

## What is asked

`docs/DETECTOR_OPTIONS.md` allows 15 s for the feed within its 180 s, from one look at four servers. Is that enough, at the stations that matter,
through serac's own client (`SeedLinkFeed`)? Does that client keep running and come back after a break (gap 193)?

## Stations

Chosen from the study's saved lists of 31 December 2026, 04:18 UTC, among streams that were live then. Servers are asked for nothing but these streams.
serac's client also asks each server once per connection what it can do (`INFO CAPABILITIES`); ObsPy does that by itself. All are public and need no login.

| Server, one connection each | Streams |
|---|---|
| `rtserve.earthscope.org:18000` | `NK.KKN..BHZ`, `IO.EVN..HHZ`, `IN.SHL..HHZ`, `II.NIL.10.BHZ`, `II.NIL.10.LHZ`, `II.AAK.00.BHZ`, `II.AAK.00.LHZ`, `KR.FRU1..BHZ`, `KR.ARLS.00.HHZ`, `KR.BOOM..BHZ`, `KR.DRK.00.HHZ`, `TJ.MANEM.00.HHZ`, `TJ.MURGB.00.HHZ`, `QZ.SHLS.00.HHZ`, `QZ.SHLS.00.LHZ`, `IU.ANMO.10.HHZ` |
| `geofon.gfz.de:18000` | `IO.EVN..HHZ`, `IO.EVN..BHZ`, `GE.WLF..HHZ`, `GE.WLF..LHZ` |
| `rtserve.resif.fr:18000` | `G.SSB.10.HHZ`, `G.SSB.10.LHZ` |

- **Twelve in or near the high mountains of Asia:** Nepal (`KKN`, `EVN`), north-east India (`SHL`), Pakistan (`NIL`), Kyrgyzstan (`AAK`, `FRU1`, `ARLS`, `BOOM`, `DRK`),
  Tajikistan (`MANEM`, `MURGB`), and the Tien Shan in Kazakhstan (`SHLS`).
- **Three as a yardstick:** `ANMO` (New Mexico), `WLF` (Luxembourg), `SSB` (France).
- `EVN` comes through two servers, to see how much of the delay is the server's.
- The study's fourth server (`eida.bgr.de`) is not asked: a fourth yardstick would add nothing.
- The **main stream** of a station is its `HHZ`, or `BHZ` where no `HHZ` is taken; for `EVN` the `HHZ` through EarthScope.
- **Two groups of three**, because a first message needs the third station: *northern Kyrgyzstan* (`AAK`, `FRU1`, `ARLS`, the three nearest live ones to the study's test valley) and
  *Nepal* (`KKN`, `EVN`, `SHL`). The second is too far apart for 180 s whatever its delay.

A stream that sends nothing stays in the tables as silent. None is replaced.

## Hours

A trial of five minutes, then one run of four hours that starts as soon as the trial's faults are mended, on 31 December 2026. The first 10 minutes only fill the state;
**the window is the remaining 3 hours 50 minutes.** The run ends by itself.

If the client fails in the trial, the fault is written down, mended if the mend is small, and the trial starts again under a new name. The old log is kept. In the long run the
script starts a feed again 30 s after it stops or raises, and logs that: each one counts as a stop of the client. The long run is repeated only if the client's or the script's fault makes
the log useless, and then both logs are kept and named.

## What is logged

For each record: server, stream, time of its first and last sample, number of samples, rate, and the time at which the feed hands it over. No sample is kept. Also: starts, stops, errors and the
messages of ObsPy's connection, with their times. Once a minute: how late a one-second sleep woke up, and wall clock against monotonic clock. That shows a sleeping, overloaded or re-set computer.

**Clock.** The offset of this computer is read with `sntp` as a query, before, about every 30 minutes, and after, and never set. Delays are not corrected for it. If an offset is above 0.1 s,
the page says by how much every figure may be wrong.

## What is reported, for each stream

"Percentile" means linear interpolation between sorted values.

1. **Delay of a record**: time received minus time of its last sample. Median, 90 %, 99 %, over all records received in the window.
2. **Wait for the oldest sample**: time received minus time of its first sample. The same three figures. And the median length of a record (samples divided by rate).
3. **Wait for a sample**: for each whole second of the window, except its last 10 minutes, the time until the first record that covers it arrived. A second that never came counts as infinitely late.
   Median, 90 %, 99 %. **This is the figure to compare with the 15 s**, because a detector waits for a sample, not for a record.
4. **Age of the newest sample**: at each whole second of the window, now minus the newest sample received so far. Median and 90 %. This is what the study's snapshot looked at.
   From it the **share of time with data no older than 60 s**, and no older than 20 s (the study's own bar).
5. **Longest gap**: the longest time without a new record, the edges of the window included.
6. **Outages.** For `HHZ` and `BHZ`: each unbroken stretch in which the newest sample is older than **60 s**. For `LHZ`, whose records are long, **600 s**. Number, longest, total. An outage in which no stream of
   the same server sent a record for 60 s is called one *of the connection*, otherwise one *of the station*. With one station on a server (`resif.fr`) the two cannot be told apart, and this is said.
7. **Lost data**: seconds of the window, except its last 10 minutes, that no record ever covered.
8. Odd things, counted: records twice, records older than one already received, records that end in the future, records of streams that were not asked for.

For each group of three: figure 3 for the moment when **all three** have the sample.

For the client: how often it stopped, raised or connected again, and how long each took. If no break happens by itself, reconnection is **not** shown live, and none is forced on a public server.
What it does then is tested offline against a made-up server.

## How it bears on the 180 s

- **The 15 s hold for a station** if figure 3 is at most 15 s at 90 %. The page counts the Asian main streams for which it holds, and says so for each group of three.
- The reach of a first message is worked out again with the study's own arithmetic, `(180 - 60 - 27 - feed) x 3.0 km/s`, with the median, 90 % and 99 % in place of 15 s.
- "Nine in ten live `HHZ` streams were at most 20 s old" is compared with figure 4 at 90 %, over the main `HHZ` streams.
- "`LHZ` cannot be used within 180 s" holds for a stream if the median of figure 3 is above 93 s. That is 180 - 60 - 27: nothing is left even beside the slide. Between 15 and 93 s
  the page gives the reach that remains.
- Polling, computing and sending are not measured. Nothing in the result may be called a proof of 180 s.

## What is kept

The log goes under `reports/live_reception/` with its checksum. If it is above 500 kB, sums per stream and minute are committed instead, with the checksum of the log they come from.

## Changed afterwards

Written after the run. No station, hour, rule or figure above was changed.

- **Three trials, not one.** The first showed that a station with two sensors sent both. In the second the client gave up on EarthScope's server, which was slow to accept a connection. The client was mended after each. In the third no unasked stream came, but the client gave up on EarthScope's server once more; the script started it again and it connected after 153 s. That was left as it is (gap 194).
- **GEOFON's server stopped after 35 minutes and did not come back.** The run was not repeated: as far as can be told that is no fault of the client or the script, and a longer silence would only have meant more tries at the same server. Its four streams have
  25 minutes in the window. The page gives their record delays only, for those 25 minutes.
- **The last 10 minutes were too short a margin for `LHZ`** of `AAK` and `NIL`, which can take 16. Their missing seconds at the end are not shown to be lost.
- **The log is 4.1 MB**, so sums per stream and minute are kept, as planned.
- **"Never" was not foreseen as a word.** A percentile that falls on a sample that did not arrive before the run ended is printed as "never" on the page and as `null` in the summary.
- **Added:** a comparison of `EVN` through both servers, record by record, over the 35 minutes in which both sent.
