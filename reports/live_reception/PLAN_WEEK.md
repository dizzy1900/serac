# Plan: how live seismic records arrive over a week

Written on 31 December 2026, before the week begins, by an AI agent (Claude). No person has reviewed it. It is not changed after its own commit: what is learned later goes into the last section, "Changed afterwards".
The agent knew the four hours of `docs/LIVE_RECEPTION.md` when it chose the numbers below, so they are not blind to those. Nothing of the week existed.

**What this can show:** delays, breaks and losses of 15 stations over seven days, for each hour of the day, at one computer on one internet line.
**What it cannot show:** a winter, a storm season, another line, or a power cut that does not happen that week. It tests no detector and does not prove that 180 s can be met.

## What is recorded

- **The same 22 streams from the same three servers** as in `reports/live_reception/PLAN.md`, one connection each, no login, so that the days compare with the four hours. A silent stream stays in the tables. None is replaced.
- **Times only.** For each record: server and stream, when serac's client handed it over, the time of its first sample, the number of samples and the rate. No sample is kept.
- For each server: every try, every connection that opened, every one that was lost and why, and what the client says in its own log.
- Once a second the program compares two clocks of the computer and its own sleep; it writes down only what is wrong. Once a minute a sign of life. Every 30 minutes, and at once after a jump of the clock or a lost connection (then at most once in 5 minutes), one
  question to a public time server. That gives the clock's error, and shows whether the internet line works.
- **Length:** seven days from the start, on the wall clock. The program ends by itself. It also ends if less than 5 GB of disk are free or the log reaches 290 MB, and says which.
- If the program dies, somebody has to start it again with the same command. It goes on in the same log, writes down the interruption, and still ends at the planned time.

The client is serac's own (`SeedLinkFeed`) as it is on the day of the start: it does not give up, waits from 5 up to 300 s from try to try, and asks for what it missed. The four hours ran with an older one that waited less and asked for nothing.
That changes breaks and what follows them, not the delay of a record on an open connection.

## Breaks: what counts, and whose they are

**A break of the connection** begins with the last record that a server sent before its connection was lost, and ends when a new one is open. A server that sends nothing for 120 s is lost by the client's own rule. Breaks have no smallest length.
**A break of the station** is a stretch in which the newest sample is older than 60 s (`LHZ`: 600 s, as before) outside any break of its connection.

**Ours**, second by second, is the time in which one of these held:

1. The program was not running. The log shows it by the last row before a restart.
2. The computer stood still for more than 5 s.
3. The clock was wrong: more than 0.5 s off by the time server, beyond that answer's own uncertainty. A clock that jumped by more than 0.5 s counts as unknown, and so as ours, until the time server has answered after it.
4. The internet line was dead: no server sent anything for 30 s, although at least two had sent within the 10 minutes before.
5. serac's own program failed, and not the connection.

A break of the connection that **begins** in such time is ours to its end, including the client's pause. One that began otherwise is the server's, and only the seconds in which 1 to 5 held are ours.
A break of a server's connection in which no other server sent and the time server did not answer either is **unclear**. It is counted apart, and treated as ours in every figure, because the week must not blame a server without evidence. The page says how much time that is.
After time that is ours, five more minutes from the next open connection are set aside too.

**What a break of the server costs includes up to 300 s that serac's client waits before it tries again.** That is what serac would live through, but not all of it is the server's fault. The page says so.

## Records that were asked for again

After a break the client asks for what it missed, and such records come minutes or hours after their samples. They are not late: nobody was listening. They are told apart by time and not by a mark, because the server gives none:

- **A record is "asked again"** if its last sample is older than the opening of its connection, and that connection is not the first of the program. They are counted.
- That alone would throw away honest late records just after a break, and keep records that queued behind them. So **whole stretches of signal are set aside, whatever arrived in them**: from L before the last record in front of the break until 5 minutes after the connection opened again. L is
  10 minutes for `HHZ` and `BHZ` and 60 minutes for `LHZ`. It is the longest wait that is looked at: **a sample that takes longer counts as "over L", and one that never came counts the same.** So every sample that counts had L undisturbed to arrive in, and slow ones are not thrown out more often than quick ones.
- The delays (figures 1 to 3) use only the rest. The share of time with fresh data (4), the breaks (6) and the rule below do count the servers' breaks, because then a detector really has no data.
- Asked-again records that still come later than those 5 minutes are counted too. If they are more than 1 % of a stream's records, the page says that its delays may be too high.

## Figures

The window begins 10 minutes after the start. Percentiles are linear between sorted values. For each stream, over the week and for each of the seven days (24 h from the beginning of the window):

1. delay of a record, against its last sample; 2. wait for its oldest sample, and the record length; 3. **wait for a sample**, for each whole second; each as median, 90 %, 99 %;
4. age of the newest sample, median and 90 %, and the share of time in which it is at most 60 s and at most 20 s;
5. longest gap between records; 6. breaks of the station and of the connection: number, longest, total, and how much is ours or unclear;
7. seconds that did not come within L; 8. oddities: twice, older than one before, ending in the future, not asked for.

**For each hour of the day (UTC, 0 to 23):** figure 3 (median and 90 %) and the shares of 4. An hour of the day gets a figure only from at least 4 days on which at least half of it counts; otherwise it stays empty.

**Groups of three** (a first message needs the third station): figure 3 for the moment when all three have the sample. *Northern Kyrgyzstan* (`AAK`, `FRU1`, `ARLS`) and *Nepal* (`KKN`, `EVN`, `SHL`) as before. New: *`HHZ` only* (`ARLS`, `DRK`, `SHLS`), to see what
three streams of short records can do; whether they suit one valley is not claimed.

**The week counts** if at least six days of 24 h were recorded and at most 10 % of the window is ours or unclear. Otherwise the figures are printed as "not a week".

## When is a station "live"? (gap 197)

The detector study took "newest sample younger than ten minutes" at one look. The stricter rule starts from what a first message needs: an unbroken 60 s of signal, in time.

> A moment is **covered** by a stream if every one of the 60 s of signal that begin there has arrived 60 s after the last of them, that is within 120 s of the moment.
> A station is **live** if its main stream covers **at least 95 %** of the moments of the whole period **and** at least 95 % on all but one of its days.

- **Why 60 s late at most:** 180 s less 60 s of signal and 27 s for polling, computing and sending leave 93 s. A wave needs 33 s for 100 km at 3.0 km/s. A station later than 60 s helps only within 100 km.
- **Why 95 %:** it is the study's own bar for a steady feed ("on at least 95 % of 30 days"). A judgement, as is "all but one day".
- One hole of 1 s spoils the 60 moments before it, because a detector would see a hole in its window. Breaks of the server count against the station. Time that is ours or unclear, and moments whose 120 s touch it, count neither way.
- The main stream is `HHZ`, or `BHZ` where no `HHZ` is taken; for `EVN` the `HHZ` through EarthScope.
- **Live does not mean in time for the 15 s.** That is the separate question below.
- For less than two days there is only the first half of the rule, and the result is called provisional.

## What would change the 15 s for the feed

`docs/DETECTOR_OPTIONS.md` allows the feed 15 s. Fixed now:

- **The 15 s hold for a station** if figure 3 is at most 15 s at 90 % over the week and on all but one of the days.
- **For a group of three, the feed is the 90 % of figure 3 in the worst of its 24 hours of the day, rounded up to 5 s.** A slide does not choose its hour. If fewer than 20 hours have a figure, there is no number.
- If that is above 15 s for *northern Kyrgyzstan*, the study's 15 s are to be replaced there by it, and the reach becomes `(180 - 60 - 27 - feed) x 3.0 km/s`. If it is 15 s or less, they stay.
- If one of the three is not live by the rule above, the group has no number, and the page names the station.
- The page proposes. The budget of `docs/ARCHITECTURE.md` and every bound of a gate stay as they are: changing them belongs to whoever plans a detector, with the owner (Q18).

Nothing in the result may be called a proof of 180 s or of a reliable feed.

## What is kept

The log stays out of the repository. Committed are its checksum, `summary.json`, and one row for each stream and hour, in a folder of their own beside the four hours. The log's folder is named in no committed file.

## Changed afterwards

**On 31 December 2026, after a trial of ten minutes and before the week began.** No station, figure, number of the rules or length was changed. The trial ran from 19:01 to 19:11 UTC and is no part of the week.

- **The trial found a fault that would have ended the week early.** Each failed try to connect left an open socket behind, and a program may have only so many. It was mended in serac's client (0.2.1) before the start, with a test.
- The program was killed on purpose after 200 s. The log lost its last 19 s, a new process went on in it, and a second one on the same log was refused. EarthScope's server took four minutes to accept a connection, GEOFON's accepted none.
- **Rules made exact while writing the program:** a break of a connection counts as begun in our time if that time began at most 30 s after the server's last record, because the servers' last records do not fall on one second. A connection that opens within the first 10 minutes is "the start" and no break. The clock is judged for each stretch
  between two jumps or starts, by the middle one of its answers; an answer also speaks for the time back to the jump before it. "At most 10 % ours or unclear" is asked of EarthScope's connection, through which all twelve Asian main streams come. Days that are wholly ours are left out of "all but one day". A last day counts in it only if it has at least half a day.

**On 31 December 2026, in the first hour of the week, after a second agent had tried to break the program.** Nobody had made a figure from the week's log; only its signs of life had been looked at. The program that listens was not changed or started again. What makes the figures was, and three rules are sharper than above:

- **Whose a break is depends on what was seen when it began.** Another server's record speaks for the internet line only within 30 s after the break began, and of the time server's answers only the first one within the break counts. Else a line that has come back would clear itself. If that first question got no answer, the break is unclear.
- **A silence of all servers is no dead line if the time server answered** when it was first asked in it. Else a second server that dies within ten minutes of the first would be excused as ours.
- **After a new start of the program, too, the clock counts as unknown** until the time server has answered, and not only after a jump.

Not changed but made to agree with the plan: "all but one of the days" now leaves out only days of which nothing counts and a short last day. A stall in which no connection was lost is ours, but no break of a connection. Records written in the second before a jump was noticed are left out.
