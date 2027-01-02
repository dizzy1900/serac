# A third ten-minute trial with a made-up server

Run on 1 January 2027, 23:19 to 23:29 UTC, by an AI agent (Claude), after the mends of gaps 301 and 302 and of what a second agent found in them. No person has reviewed it.
**No real seismic server was asked. The signal is synthetic, the bus is a made-up Redis, and the computer is a Mac under a load of 13 to 21 from other projects.** Everything else is as in [the first run](MADE_UP_2027-01-01.md): 600 s, the same four kills, a question every 30 s. It is not the trial of the rules, which runs 96 hours and asks every minute.
Again each dead link was back before an answer could show it dead. The delays are those of a made-up server that sends what it kept after a restart.
What follows is the program's own report.

---

# Trial of the chain: PASSED

Written by the program, by the rules of docs/CHAIN_TRIAL.md. Every message was status Test and nobody was told. A pass means that the chain came through this on one computer, and nothing more.

Servers asked: a made-up server in the feed's own process

2 streams, 0.17 hours. 19 answers, 17 of them listening. **Answers that said listening when it was not: 0.** Alerts: 6.

**Nobody watched for 0 s.**

Longest without an answer that said listening: 90 s. **No rule bounds that time:** a trial can pass with a station missing for most of it.

## The kills

- feed, killed 2027-01-01T23:22:03Z: dead for 7 s; never seen to be dead (7 s); listening again after 18 s
- detector, killed 2027-01-01T23:23:53Z: dead for 7 s; never seen to be dead (7 s); listening again after 78 s
- cap, killed 2027-01-01T23:25:43Z: dead for 8 s; never seen to be dead (8 s); listening again after 28 s
- question, killed 2027-01-01T23:27:35Z: dead for 36 s; no answer for 36 s; listening again after 36 s

## The rules

1. held: every kill took place in its time
2. held: no answer said listening more than a minute after a link died
3. held: a link that was dead for two minutes was seen
4. held: listening again within 5 minutes
5. held: never listening without a fresh record of each stream
6. held: never more than 3 minutes without an answer
7. held: every alert is a test and has a detection, and each detection has exactly one
8. held: records twice at most once for each death of the feed
9. held: no supervisor gave up or ended, and nothing was started again that was not killed
10. held: the program of the trial did not die, and nothing was lost to it
11. held: each disturbance was seen in time, and listening came again

## Delay of the records

From the end of a record to its arrival on the bus, in seconds, by the clocks of the station and of this computer. Measured on this run, restarts included; no delay is judged, and this says nothing about 180 s.

| Stream | Records | Median | 95th percentile | Worst |
|---|---|---|---|---|
| NK.KKN..BHZ | 144 | 0.1 | 84.5 | 119.5 |
| IO.EVN..BHZ | 144 | 0.1 | 84.5 | 119.5 |

Not judged by this program: whether missing records lie in gaps that feed-status counts, how often a server was asked, and a bus, disk, line or clock that fails. See docs/CHAIN_TRIAL.md.
