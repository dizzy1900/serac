# How late live records arrive, and how often they stop

**This is four hours of one day (31 December 2026, 12:33 to 16:33 UTC), at one computer on one internet line.** It says nothing about storms, winters, or a power cut at a mountain
station. It tests no detector, and it does not show that a message within 180 s is possible.

An AI agent (Claude) measured and wrote this, and a second one worked the figures out again from the log. No person has reviewed it. What is measured, and how it is summed up, was written down
first: `reports/live_reception/PLAN.md`. Figures: `reports/live_reception/summary.json`, made by `scripts/live_reception.py`.

## The answer

1. **The 15 s that the 180 s budget allows for the feed hold at 3 of 12 stations** in and near the high mountains of Asia. All three send `HHZ`. None of the five `BHZ` stations keeps to it: there nine in ten samples arrive within 24 to 46 s.
2. **For the three nearest stations of the test valley in Kyrgyzstan, 15 s become 46 s.** The slowest of the three decides. The reach of a first message shrinks from 234 to about 142 km. The valley stays inside it, because its third station is 79 km away.
3. **Live is not the same as steady.** One of three servers, GEOFON's, stopped after 35 minutes and did not answer again in the 3 h 25 min that were left. It is serac's default server. `TJ.MURGB`, which the
   detector study counted as live, arrives almost three minutes late, and a quarter of its data never came.
4. **serac's own client had five faults, all mended.** It still gives up after about a minute without a connection, and nothing in serac starts it again.

## What was found, station by station

Seconds, as **median / 90 % / 99 %**. *Wait for a sample* is the figure to compare with the 15 s: how long after a moment the first record that holds it has arrived. "Never" means that the
sample at that place in the order did not come before the run ended. The window is 3 h 50 min, from 12:43 UTC. Everything but `SSB` came through EarthScope's server.

| Stream | Where | Record length | Delay of a record | Wait for its oldest sample | **Wait for a sample** | Longest gap | Data at most 60 s old | at most 20 s |
|---|---|---|---|---|---|---|---|---|
| `IO.EVN..HHZ` | Nepal | 5 | 10.1 / 14.5 / 30.1 | 15.1 / 19.5 / 35.3 | **12.7 / 17.7 / 43.6** | 70 | 99.6 % | 96.4 % |
| `IN.SHL..HHZ` | north-east India | 4.1 | 1.8 / 2.2 / 2.4 | 5.9 / 6.3 / 6.5 | **3.9 / 5.6 / never** | 62 | 99.8 % | 97.8 % |
| `KR.ARLS.00.HHZ` | Kyrgyzstan | 4.1 | 1.6 / 2.0 / 2.3 | 5.6 / 6.1 / 6.4 | **3.6 / 5.3 / 6.0** | 11 | 100.0 % | 100.0 % |
| `KR.DRK.00.HHZ` | Kyrgyzstan | 4.1 | 1.6 / 2.0 / 2.4 | 5.7 / 6.1 / 6.6 | **3.7 / 5.3 / 6.0** | 13 | 100.0 % | 100.0 % |
| `TJ.MANEM.00.HHZ` | Tajikistan | 4.1 | 10.5 / 15.5 / 18.1 | 14.6 / 19.6 / 22.2 | **12.6 / 17.7 / 21.0** | 23 | 100.0 % | 97.7 % |
| `TJ.MURGB.00.HHZ` | Tajikistan | 4.1 | 160 / 180 / 192 | 165 / 184 / 196 | **172 / never / never** | 159 | 3.9 % | 0.9 % |
| `QZ.SHLS.00.HHZ` | Kazakhstan | 4.1 | 2.3 / 5.6 / 286 | 6.3 / 9.7 / 290 | **4.4 / 16.9 / 290** | 318 | 91.7 % | 90.5 % |
| `IU.ANMO.10.HHZ` | yardstick | 5.3 | 4.2 / 5.4 / 6.3 | 9.5 / 10.7 / 11.6 | **6.9 / 9.2 / 10.7** | 12 | 100.0 % | 100.0 % |
| `G.SSB.10.HHZ` | yardstick | 4.9 | 1.8 / 2.4 / 3.0 | 6.6 / 7.3 / 8.2 | **4.2 / 6.2 / 7.4** | 12 | 100.0 % | 100.0 % |
| `NK.KKN..BHZ` | Nepal | 10 | 15.6 / 21.3 / 24.3 | 25.5 / 31.2 / 34.3 | **21.1 / 27.8 / 32.3** | 22 | 100.0 % | 41.4 % |
| `II.NIL.10.BHZ` | Pakistan | 10.4 | 14.0 / 16.5 / 18.5 | 24.3 / 26.8 / 28.0 | **19.2 / 23.9 / 26.5** | 23 | 100.0 % | 57.6 % |
| `II.AAK.00.BHZ` | Kyrgyzstan | 20.2 | 26.8 / 31.3 / 34.1 | 46.5 / 51.3 / 52.6 | **36.5 / 45.5 / 50.3** | 37 | 100.0 % | 0.1 % |
| `KR.FRU1..BHZ` | Kyrgyzstan | 5.5 | 19.3 / 23.4 / 24.6 | 24.8 / 28.8 / 30.2 | **22.1 / 26.5 / 28.9** | 12 | 100.0 % | 29.3 % |
| `KR.BOOM..BHZ` | Kyrgyzstan | 14 | 13.7 / 21.8 / 24.1 | 27.6 / 35.7 / 37.8 | **20.8 / 30.3 / 35.5** | 22 | 100.0 % | 46.2 % |

- **Late for two reasons.** A long record is late on a fast line: `AAK` waits 20 s to fill one. But `FRU1` sends records of 5 s, and its data are still 19 s old on arrival. Other stations reach the same server within 2 s, so the time is probably lost before it. This measurement cannot say where.
- **Breaks of the four stations that had any.** `SHLS` fell silent four times for about five minutes and then sent everything late: nothing was lost. `SHL` lost 57.7 s of data about every half hour (seven times in the window) and some single records.
  `EVN` lost 60 s in five pieces. `MURGB` is never fresh: its data were older than 60 s for 96 % of the time.
- **`EVN` came through two servers for 35 minutes.** The same records came 0.7 s later through EarthScope than through GEOFON (median of 390). So the choice of server is not what makes them late.

`LHZ`, one sample a second:

| Stream | Where | Record length | Delay of a record | Wait for its oldest sample | **Wait for a sample** | Longest gap | Data at most 60 s old | at most 20 s |
|---|---|---|---|---|---|---|---|---|
| `II.NIL.10.LHZ` | Pakistan | 304 | 562 / 650 / 664 | 856 / 949 / 968 | **702 / 856 / 954** | 481 | 0.0 % | 0.0 % |
| `II.AAK.00.LHZ` | Kyrgyzstan | 241.5 | 554 / 731 / 742 | 794 / 971 / 978 | **694 / 884 / never** | 720 | 0.0 % | 0.0 % |
| `QZ.SHLS.00.LHZ` | Kazakhstan | 52 | 63.8 / 64.9 / 342 | 115 / 116 / 393 | **92.1 / 115 / 377** | 361 | 0.0 % | 0.0 % |
| `G.SSB.10.LHZ` | yardstick | 208 | 22.1 / 22.5 / 22.6 | 229 / 231 / 233 | **126 / 209 / 228** | 212 | 18.4 % | 0.0 % |

## GEOFON's server

The last record came at 13:08 UTC. serac's client waited two minutes, closed the connection, and tried again 572 times until the end. None was answered, nor was a single try after the run. In the plan's terms this is one outage of
the connection, of 3 h 25 min. **Why is not known.** The server may have been down, or it may have refused this computer. The client's many quick tries may have made the second worse. For its streams (`GE.WLF`, `IO.EVN`) only the 25 minutes before that are measured:
`GE.WLF..HHZ` records were 1.0 s late in the median, which is the best of all.

EarthScope's server was slow to accept a connection: 49, 265, 153 and 155 s in the three trials and the run. Once connected, it held for the whole run. **So coming back after a break was not shown live.** It works
against a made-up server in `tests/unit/adapters/seismic/test_seedlink.py`.

## serac's client

Three trials of five minutes came first. The first showed the first fault, and trouble with connecting led to the others in the code. They were mended in `src/serac/adapters/seismic/seedlink.py`, each with a test:

| Fault | Now |
|---|---|
| It asked for a channel only, so a station with two sensors sent both (`II.AAK` 00 and 10) | It asks for the location code too, and leaves out and counts what it did not ask for |
| An error in the code that reads the records was taken for a lost connection, and hidden | It is raised |
| It gave up after three lost connections in its whole life | Only failures in a row count |
| When a server hung up, it noticed after two minutes | At once. A server that only falls silent still takes two minutes |
| It tried only the first address of a server | It tries each |

**Not mended** (gap 194): it gives up for good after four failed tries, about a minute. In the run this happened 144 times, and only the script started it again. It does not wait longer from try to try. And when a new client starts, it asks for the newest record and not for what was missed.

## What this does to the 180 s

The study's arithmetic is `(180 - 60 - 27 - feed) x 3.0 km/s`, with 60 s of signal and 27 s for polling, computing and sending. None of those three was measured.

| Third station within | Feed | First message possible within 180 s up to |
|---|---|---|
| as assumed in `docs/DETECTOR_OPTIONS.md` | 15 s | 234 km |
| northern Kyrgyzstan (`AAK`, `FRU1`, `ARLS`), median | 36.5 s | 170 km |
| the same, 90 % | 45.5 s | 142 km |
| the same, 99 % | 50.3 s | 128 km |
| Nepal (`KKN`, `EVN`, `SHL`), median | 21.6 s | 214 km |
| the same, 90 % | 29.2 s | 191 km |

At 99 % the Nepal three have no figure, because more than 1 % of the samples of `SHL` never came. Its third station is some 700 km from the upper Trishuli, so no delay would make 180 s possible there.

| Figure of the study | Holds here? |
|---|---|
| Feed 15 s | **No**, at 9 of 12 Asian main streams. Yes at `SHL`, `ARLS`, `DRK` and both yardsticks that were measured |
| `HHZ`: newest sample 4 to 8 s old in the median | At 6 of 9 streams (3.6 to 6.9 s). Not at `EVN`, `MANEM` (13 s) and `MURGB` (172 s) |
| Nine in ten live `HHZ` streams at most 20 s old | Roughly. At 90 % of the time 8 of 9 streams meet it. Over all moments and streams the share is 87 %; `MURGB` alone makes the difference |
| `BHZ`: 15 to 17 s | **No.** 19 to 37 s at these five |
| `LHZ`: 154 to 241 s, too late for 180 s | Too late, yes, at 3 of 4 (over 93 s in the median). `SHLS` is at 92 s, which leaves 3 km. The two `II` stations are far worse than the snapshot said: about 700 s |
| Data under 20 s old on 95 % of 30 days, the study's bar for opening the question again | **Not tested.** In these hours five of the twelve reach 95 %: `EVN`, `SHL`, `ARLS`, `DRK`, `MANEM` |

**What follows.** When stations are asked for, ask for `HHZ` in short records, and measure the wait for a sample before counting a station. "Live" as the study used it (younger than ten minutes) is too kind. How many of its stations would fail a stricter rule was not worked out (gap 197).

## How far the figures can be trusted

- **The computer's clock** was read from `time.apple.com` with `sntp` nine times, as a query, and was never more than 2.1 ms off (each reading good to about 9 ms). Nothing was corrected. A station's own clock was not checked.
- **The computer was busy** with other work. A sleep of one second woke up at most 0.6 s late. The script used 0.3 % of one core.
- **Received** means handed over by serac's client, after decoding.
- **15 stations are not a sample.** They were chosen because they looked live twelve hours earlier.
- The log holds times only, no waveform. At 4.1 MB it is too large for the repository, so sums per stream and minute are kept (`reports/live_reception/minutes.csv`) with the checksum of the log. **The percentiles above cannot be worked out again from those sums**, only from the log, which stays on one computer.
