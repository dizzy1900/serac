# A made-up trial with three disturbances

Run on 1 January 2027, 23:29 to 23:51 UTC, by an AI agent (Claude). No person has reviewed it.
**No real seismic server was asked; signal, server and bus are made up, on a Mac under a load of about 20.** 1320 s, the four kills at 60, 100, 140 and 180 s, a question every 15 s. Then a hung feed (`feed-hangs`, 110 s from 260 s), a bus that does not answer (`bus-gone`, 110 s from 480 s) and a server that sends nothing (`line-lost`, 420 s from 690 s). It is not the trial of the rules.
Rule 11 asks that each disturbance was seen in time and that "listening" came again; it held for all three. The delays are mostly those of the lost line and the stopped bus, after which the made-up server sends all that it kept.
What follows is the program's own report.

---

# Trial of the chain: PASSED

Written by the program, by the rules of docs/CHAIN_TRIAL.md. Every message was status Test and nobody was told. A pass means that the chain came through this on one computer, and nothing more.

Servers asked: a made-up server in the feed's own process

2 streams, 0.37 hours. 73 answers, 59 of them listening. **Answers that said listening when it was not: 0.** Alerts: 8.

**Nobody watched for 0 s.**

Longest without an answer that said listening: 140 s. **No rule bounds that time:** a trial can pass with a station missing for most of it.

## The kills

- feed, killed 2027-01-01T23:30:35Z: dead for 8 s; never seen to be dead (8 s); listening again after 18 s
- detector, killed 2027-01-01T23:31:15Z: dead for 8 s; never seen to be dead (8 s); listening again after 68 s
- cap, killed 2027-01-01T23:31:55Z: dead for 8 s; never seen to be dead (8 s); listening again after 28 s
- question, killed 2027-01-01T23:32:45Z: dead for 18 s; no answer for 18 s; listening again after 18 s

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
| NK.KKN..BHZ | 248 | 30.4 | 350.3 | 410.3 |
| IO.EVN..BHZ | 248 | 30.4 | 350.3 | 410.3 |

Not judged by this program: whether missing records lie in gaps that feed-status counts, how often a server was asked, and a bus, disk, line or clock that fails. See docs/CHAIN_TRIAL.md.
