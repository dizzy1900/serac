# How late live records arrive, and how often they stop

**This is four hours of one day (31 December 2026, 12:33 to 16:33 UTC), at one computer on one internet line.** It says nothing about storms, winters, or a power cut at a mountain
station. It tests no detector, and it does not show that a message within 180 s is possible.

An AI agent (Claude) measured and wrote this, and a second one worked the figures out again from the log with its own program. It found every cell of the first two tables right, and corrected explanations and omissions. No person has reviewed it. What is measured, and how it is summed up, was written down
first: `reports/live_reception/PLAN.md`. Figures: `reports/live_reception/summary.json`, made by `scripts/live_reception.py`.

## The answer

1. **The 15 s that the 180 s budget allows for the feed hold at 3 of 12 stations** in and near the high mountains of Asia. All three send `HHZ`. None of the five `BHZ` stations keeps to it: there nine in ten samples arrive within 24 to 46 s.
2. **For the three nearest stations of the test valley in Kyrgyzstan, 15 s become 46 s.** The slowest of the three decides. The reach of a first message shrinks from 234 to about 142 km. The valley stays inside it, because its third station is 79 km away.
3. **Live is not the same as steady.** One of three servers, GEOFON's, stopped after 35 minutes and did not answer again in the 3 h 25 min that were left. It is serac's default server. `TJ.MURGB`, which the
   detector study counted as live, arrives almost three minutes late, and a quarter of its data never came.
4. **Five faults of serac's own client were mended; three weaknesses remain** (gap 194). The worst: it gives up after about a minute without a connection, and nothing in serac starts it again.

**The feed was changed later that day**, after these figures: see "What changed since". The figures are of the client as it was.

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

- **Most of the wait at the `BHZ` stations comes after a record is full.** Their records arrive 14 to 27 s after their own last sample. Filling a record adds about 3 to 10 s in the median. Other stations reach the same server within 2 s, so the time is probably lost before it.
  This measurement cannot say where.
- **Breaks at four `HHZ` stations, none at a `BHZ` station.** `SHLS` fell silent four times for about five minutes and then sent everything late: nothing was lost. `SHL` lost 57.7 s of data about every half hour (seven times in the window) and some single records.
  `EVN` lost 60 s in five pieces. `MURGB` is almost never fresh: its data were older than 60 s for 96 % of the time.
- **`EVN` came through two servers for 35 minutes.** The same records came 0.7 s later through EarthScope than through GEOFON (median of 390). So the choice of server is not what makes them late.

`LHZ`, one sample a second:

| Stream | Where | Record length | Delay of a record | Wait for its oldest sample | **Wait for a sample** | Longest gap | Data at most 60 s old | at most 20 s |
|---|---|---|---|---|---|---|---|---|
| `II.NIL.10.LHZ` | Pakistan | 304 | 562 / 650 / 664 | 856 / 949 / 968 | **702 / 856 / 954** | 481 | 0.0 % | 0.0 % |
| `II.AAK.00.LHZ` | Kyrgyzstan | 241.5 | 554 / 731 / 742 | 794 / 971 / 978 | **694 / 884 / never** | 720 | 0.0 % | 0.0 % |
| `QZ.SHLS.00.LHZ` | Kazakhstan | 52 | 63.8 / 64.9 / 342 | 115 / 116 / 393 | **92.1 / 115 / 377** | 361 | 0.0 % | 0.0 % |
| `G.SSB.10.LHZ` | yardstick | 208 | 22.1 / 22.5 / 22.6 | 229 / 231 / 233 | **126 / 209 / 228** | 212 | 18.4 % | 0.0 % |

Age, breaks and losses. An outage is a stretch in which the newest sample is older than 60 s, or 600 s for `LHZ`. Seconds:

| Stream | Age of the newest sample, median / 90 % | Outages | Longest | Together | Seconds that never came |
|---|---|---|---|---|---|
| `NK.KKN..BHZ` | 21.0 / 27.0 | 0 | 0 | 0 | 0 |
| `IO.EVN..HHZ` | 12.7 / 17.7 | 5 | 20 | 51 | 60 |
| `IN.SHL..HHZ` | 3.9 / 5.7 | 7 | 4 | 25 | 377 |
| `II.NIL.10.BHZ` | 19.2 / 23.9 | 0 | 0 | 0 | 0 |
| `II.NIL.10.LHZ` | 702 / 855 | 33 | 851 | 11081 | 116 |
| `II.AAK.00.BHZ` | 36.6 / 45.6 | 0 | 0 | 0 | 0 |
| `II.AAK.00.LHZ` | 694 / 862 | 42 | 2914 | 10819 | 241 |
| `KR.FRU1..BHZ` | 22.1 / 26.6 | 0 | 0 | 0 | 0 |
| `KR.ARLS.00.HHZ` | 3.6 / 5.3 | 0 | 0 | 0 | 0 |
| `KR.BOOM..BHZ` | 20.8 / 30.3 | 0 | 0 | 0 | 0 |
| `KR.DRK.00.HHZ` | 3.7 / 5.4 | 0 | 0 | 0 | 0 |
| `TJ.MANEM.00.HHZ` | 12.5 / 17.7 | 0 | 0 | 0 | 0 |
| `TJ.MURGB.00.HHZ` | 172 / 193 | 9 | 3059 | 13269 | 3375 |
| `QZ.SHLS.00.HHZ` | 4.5 / 10.7 | 4 | 317 | 1143 | 0 |
| `QZ.SHLS.00.LHZ` | 93.0 / 115 | 0 | 0 | 0 | 0 |
| `IU.ANMO.10.HHZ` | 6.9 / 9.2 | 0 | 0 | 0 | 0 |
| `G.SSB.10.HHZ` | 4.2 / 6.3 | 0 | 0 | 0 | 0 |
| `G.SSB.10.LHZ` | 126 / 209 | 0 | 0 | 0 | 0 |

All of these outages are of the station by the plan's rule: other streams of EarthScope's server went on. `SSB` was alone on its server, where the two could not have been told apart, but it had none. The seconds missing from the `LHZ` of
`AAK` and `NIL` lie at the very end: their data can take 16 minutes, and the plan allowed 10. **So they are not shown to be lost.** Eight records of `EVN` were older than one already received. No record came twice, ended in the future or belonged to a stream that was not asked for.

## GEOFON's server

The last record came at 13:08 UTC. serac's client waited two minutes, closed the connection, and tried again 572 times until the end. None was answered. One more try by hand at 16:35 UTC, which is not in the log, was not answered either. In the plan's terms this is one outage of
the connection, of 3 h 25 min. **Why is not known.** The server may have been down, or it may have refused this computer. The client's many quick tries may have made the second worse. Before that, its streams were measured for 25 minutes of the window:

| Stream | Records in 25 minutes | Record length | Delay of a record | Wait for its oldest sample |
|---|---|---|---|---|
| `IO.EVN..HHZ` | 301 | 4.9 | 10.1 / 16.0 / 33.3 | 15.0 / 20.9 / 38.2 |
| `IO.EVN..BHZ` | 69 | 21.6 | 39.9 / 63.3 / 70.2 | 61.1 / 84.6 / 91.8 |
| `GE.WLF..HHZ` | 323 | 4.5 | 1.0 / 1.4 / 1.5 | 5.5 / 6.0 / 6.3 |
| `GE.WLF..LHZ` | 7 | 209 | 21.1 / 21.2 / 21.2 | 229 / 230 / 231 |

`EVN` shows both kinds from one station: its `BHZ` comes in records four times as long and 30 s later than its `HHZ`. Over the whole window these four streams had data at most 60 s old for 2 to 11 % of the time, because of the outage.

Connecting to EarthScope took 49, 265, 153 and 155 s in the three trials and the run, after repeated time-outs of 10 s, one reset, and in three of the four cases the pause of 30 s after the client had given up. Why is not known either. Once connected, it held for the whole run. **So coming back after a break was not shown live.** It works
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

**Not mended** (gap 194): it gives up for good after four failed tries, about a minute. In the run this happened 143 times with GEOFON and once with EarthScope, at the start. Only the script started it again; without it no Asian station but `EVN` would have been heard. It does not wait longer from try to try. And when a new client starts, it asks for the newest record and not for what was missed.

## What changed since

**31 December 2026, after the measurement.** The three weaknesses above were mended in `src/serac/adapters/seismic/seedlink.py`, which states each rule and where its numbers come from. An AI agent wrote it, a second one tried to break it and found faults, which were corrected. No person has reviewed it.

| Before | Now |
|---|---|
| It gave up after four failures | It goes on until it is stopped. A limit can still be set |
| 5 s between tries, or 30 s when ObsPy tried | 5 s, doubling to 300 s, less up to a fifth by chance. Back to 5 s when records come on a connection that has lasted 120 s. A dead server would be asked about 50 times in 3 h 25 min |
| A new client started at the newest record | It asks by time for what it missed, from five minutes before the last record on, and hands over no record twice. What the server no longer has is counted |
| One server | Several, in order. Two failures in a row, and it turns to the next. A failure is no connection, a break, or 120 s without a byte. One quiet station is none |
| Silence was seen only in the log | `status()` tells since when no new record has come, from which server and for each stream, and counts tries, switches and gaps. `serac stream run seedlink` prints it every five minutes |

The 120 s are ObsPy's limit, with which the four hours ran. The other numbers are an AI agent's judgement.

**Tried live for about six minutes,** at 17:51 and 18:08 UTC, keeping times only:

- **Shown at RESIF's server, with `G.SSB.10.HHZ`:** after a pause of 20 s that serac made itself, a new client got what it had missed. Over two breaks 30 records came, none twice and none missing; 36 repeated ones were left out. After the request, new records took about 15 s to come.
- **A real failure:** EarthScope's server sent 25 records of four stations and then answered none of eight tries at its two addresses, in two trials. The feed turned to the next server by itself, and got the records of the 86 s in which nobody had listened.
- **Not shown live:** two servers that send the same station one after the other, a server that falls silent while connected, a break of hours, and going on at EarthScope after a break. These were tested against made-up servers only. GEOFON's server was looked at once, at 17:54 UTC, and did not answer.

This does not make the feed reliable: six minutes at one computer say nothing about weeks. What is left is in gaps 193, 199 and 200.

## A week is being measured

**From 31 December 2026, 19:12 UTC, to 7 January 2027, 19:12 UTC**, with the same stations and servers and with serac's client as it is now. `reports/live_reception/PLAN_WEEK.md` was written first: what is recorded, how a break of ours is told from one of theirs, why records that were asked for again
do not count as late, a stricter rule for a "live" station, and what would change the 15 s. **There is no result yet.** The program runs on one computer without a supervisor. If it dies, somebody has to start it again; the log then shows the interruption. One command makes the figures when it is over:

```bash
uv run python scripts/live_reception.py week --log LOG.csv --out reports/live_reception/week
```

`look --log LOG.csv` says whether it lives. The place of the log is not in the repository.

A trial of ten minutes, from 19:01 UTC, found one more fault of the client: **every failed try to connect left a socket open.** With a server that is dead for days, a program would run out of them. It is mended in version 0.2.1, with a test. EarthScope's server took four minutes to accept a connection
that evening, and GEOFON's accepted none.

## After a restart of the program

**31 December 2026.** `serac stream run seedlink --state FILE` notes every record it hands over in a small SQLite file (`src/serac/adapters/seismic/feed_memory.py`). A new process reads it and goes on as after a break: it asks each station for what it missed, hands nothing over twice but at most the one record that
was in its hands when it died, and counts what no server has any more. Without `--state` a restart still forgets, and the program says so.

- **It refuses, and does not start,** with a file that is damaged, foreign, written for other servers or streams, from the future (a clock is wrong), in use, or older than a day. `--start-anew` renames the file and begins without it. That is for a person to decide.
- **`serac stream feed-status FILE`** says whether the feed is alive, since when nothing came, and what each stream lost. Exit code 0: alive, and records come. 3: alive, but nothing has come for five minutes. 4: not alive, or whatever takes the records hangs. 5: nobody can tell. A supervisor should start the program again on 4 only.
- **serac still brings no supervisor**, and no message goes to a person (gap 199).
- An AI agent wrote it, and a second one tried to break it: 102 random runs with restarts lost nothing in silence and gave nothing twice but the record in hand. It found faults around wrong clocks and foreign files, which were corrected. No person has reviewed it.
- **Tested against made-up servers only.** The week's measurement holds the one connection that serac allows itself at each server, so a restart was not tried live (gap 221).

**Changed on 1 January 2027,** again on made-up servers only: there is a supervisor now, a file older than a day no longer stops the feed, and `feed-status` has more exit codes. What this section says about those three is history; `docs/UNATTENDED_FEED.md` holds the present rules.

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
| Nine in ten live `HHZ` streams at most 20 s old | **No**, if silence counts: over all moments and the ten main `HHZ` streams the share is 79 %. Without `GE.WLF`, whose server stopped, it is 87 %, and without `MURGB` too 98 %. The study looked only at streams that were live |
| `BHZ`: 15 to 17 s | **No.** 19 to 37 s at these five |
| `LHZ`: 154 to 241 s, too late for 180 s | Too late, yes, at 3 of 4 (over 93 s in the median). `SHLS` is at 92 s, which leaves 3 km. The two `II` stations are far worse than the snapshot said: about 700 s |
| Data under 20 s old on 95 % of 30 days, the study's bar for opening the question again | **Not tested.** In these hours five of the twelve reach 95 %: `EVN`, `SHL`, `ARLS`, `DRK`, `MANEM` |

**What follows.** Prefer `HHZ` with short records, but measure the wait for a sample at each station before counting on it: only three of seven `HHZ` stations here kept within 15 s. "Live" as the study used it (younger than ten minutes) is too kind. The next section applies a stricter rule.

## Which stations are "live" by a stricter rule

**Added on 31 December 2026** (gap 197). The rule was written into `PLAN_WEEK.md` before it was applied to these hours, but by an agent that had seen their figures. A moment is *covered* if the 60 s of signal that begin there have all arrived 60 s after their end. A station is live if at least 95 % of the
moments are covered. For a week the rule also asks for that on all but one of the days. **Four hours give a provisional answer only.**

| Main stream | Moments covered | Live? |
|---|---|---|
| `KKN`, `NIL`, `AAK`, `FRU1`, `ARLS`, `BOOM`, `DRK`, `MANEM` | 100 % each | yes |
| `EVN` | 97.2 % | yes |
| `SHL` | 92.5 % | **no**: it loses almost a minute of signal every half hour |
| `SHLS` | 91.7 % | **no**: four breaks of five minutes |
| `MURGB` | 3.8 % | **no**: almost three minutes late |

The shares come from the log (`scripts/live_reception.py live`, `reports/live_reception/live_rule_four_hours.json`). The committed figures per minute give the same three without it: `MURGB`'s and `SHLS`'s newest sample was too old for 96 % and 8 % of the time, and `SHL`'s seven holes of 58 s, each with the minute before it, are 6 %.

## How far the figures can be trusted

- **The computer's clock** was read from `time.apple.com` with `sntp` nine times, as a query, and was never more than 2.1 ms off (each reading good to about 9 ms). Nothing was corrected. A station's own clock was not checked.
- **The computer was busy** with other work. A sleep of one second woke up at most 0.6 s late. The script used 0.3 % of one core.
- **Received** means handed over by serac's client, after decoding.
- **15 stations are not a sample.** They were chosen because they looked live eight hours earlier.
- The log holds times only, no waveform. At 4.1 MB it is too large for the repository, so sums per stream and minute are kept (`reports/live_reception/minutes.csv`) with the checksum of the log. **The percentiles above cannot be worked out again from those sums**, only from the log, which stays on one computer.
