# A second ten-minute trial with a made-up server

Run on 1 January 2027, 12:44 to 12:54 PST, by an AI agent (Claude), after the faults that a second agent found in the restarts and in the trial were mended and its rules made stricter. No person has reviewed it.
**No real seismic server was asked. The signal is synthetic, the bus is a made-up Redis, and the computer is a Mac under a load of 15 to 17 from other projects.** Everything else is as in [the first run](MADE_UP_2027-01-01.md): 600 s, the same four kills, a question every 30 s. It is not the trial of the rules, which runs 96 hours and asks every minute.
Here too each dead link was back before an answer could show it dead, so how long a link that stays dead goes unseen was not measured.
What follows is the program's own report.

---

# Trial of the chain: PASSED

Written by the program, by the rules of docs/CHAIN_TRIAL.md. Every message was status Test and nobody was told. A pass means that the chain came through this on one computer, and nothing more.

Servers asked: a made-up server in the feed's own process

2 streams, 0.17 hours. 19 answers, 14 of them listening. **Answers that said listening when it was not: 0.** Alerts: 4.

## The kills

- feed, killed 2027-01-01T20:46:29Z: dead for 7 s; never seen to be dead (7 s); listening again after 18 s
- detector, killed 2027-01-01T20:48:19Z: dead for 8 s; never seen to be dead (8 s); listening again after 78 s
- cap, killed 2027-01-01T20:50:09Z: dead for 8 s; never seen to be dead (8 s); listening again after 28 s
- question, killed 2027-01-01T20:52:02Z: dead for 36 s; no answer for 36 s; listening again after 36 s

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

Not judged by this program: whether missing records lie in gaps that feed-status counts, how often a server was asked, and a bus, disk, line or clock that fails. See docs/CHAIN_TRIAL.md.
