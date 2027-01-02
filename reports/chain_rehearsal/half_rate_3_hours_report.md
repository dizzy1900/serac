# Trial of the chain: PASSED

Written by the program, by the rules of docs/CHAIN_TRIAL.md. Every message was status Test and nobody was told. A pass means that the chain came through this on one computer, and nothing more.

Servers asked: 127.0.0.1:18001,127.0.0.1:18002

12 streams, 3.17 hours. 189 answers, 186 of them listening. **Answers that said listening when it was not: 0.** Alerts: 113.

**Nobody watched for 0 s.**

Longest without an answer that said listening: 130 s. **No rule bounds that time:** a trial can pass with a station missing for most of it.

## The kills

- feed, killed 2027-01-02T13:57:06Z: dead for 14 s; never seen to be dead (14 s); listening again after 25 s
- detector, killed 2027-01-02T14:07:06Z: dead for 13 s; never seen to be dead (13 s); listening again after 86 s
- cap, killed 2027-01-02T14:17:06Z: dead for 13 s; never seen to be dead (13 s); listening again after 26 s
- question, killed 2027-01-02T14:27:25Z: dead for 69 s; no answer for 69 s; listening again after 69 s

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
| NK.KKN..BHZ | 570 | 10.2 | 10.3 | 20.9 |
| IO.EVN..HHZ | 1140 | 10.1 | 10.2 | 20.9 |
| IN.SHL..HHZ | 1390 | 10.1 | 10.2 | 18.5 |
| II.NIL.10.BHZ | 548 | 10.2 | 10.2 | 10.3 |
| II.AAK.00.BHZ | 282 | 10.2 | 10.3 | 10.3 |
| KR.FRU1..BHZ | 1036 | 10.2 | 10.3 | 18.9 |
| KR.ARLS.00.HHZ | 1390 | 10.1 | 10.2 | 18.5 |
| KR.BOOM..BHZ | 407 | 10.2 | 10.3 | 20.9 |
| KR.DRK.00.HHZ | 1390 | 10.1 | 10.2 | 18.5 |
| TJ.MANEM.00.HHZ | 1390 | 10.1 | 10.2 | 18.6 |
| TJ.MURGB.00.HHZ | 1390 | 10.1 | 10.2 | 18.6 |
| QZ.SHLS.00.HHZ | 1390 | 10.1 | 10.2 | 18.6 |

Not judged by this program: whether missing records lie in gaps that feed-status counts, how often a server was asked, and a bus, disk, line or clock that fails. See docs/CHAIN_TRIAL.md.
