# The rehearsal of the trial of the chain

**The chain is ready for 7 January, as far as made-up servers can show. A computer with less than 10 GB of free disk is not, and the one of this rehearsal had 4.6 to 10.**

Written on 2 January 2027 by an AI agent (Claude), by the [plan](CHAIN_REHEARSAL_PLAN.md) that was committed before the first run. No person has reviewed it. No real seismic server was asked, the signal is synthetic, the detector is a stub and every message is `status: Test`. **Nothing here is a detection or a latency, and nothing says anything about 180 s.**

## What ran

Redis 8.10.3 on one busy Mac, started for this only, with a limit of 200 MB; two made-up SeedLink servers on the same computer; and the programs of the trial as the page starts them.

| | Run | What came of it |
|---|---|---|
| A | The page, word for word | the faults are listed below and mended; the new page was then followed again, block by block in the shell of a Mac, with made-up servers in place of the real two: its rehearsal of twenty minutes passed, and the start, the daily look, a dead program with `--resume`, a second start by mistake and the stop did what the page says |
| B | All twelve streams at half the rate, 3 h 10 min, four kills in the last hour | **passed** by all rules of the trial ([its own report](../reports/chain_rehearsal/half_rate_3_hours_report.md)). 189 answers, 186 of them `listening`, none of them false. 12,323 records, none lost or doubled; 113 detections and 113 alerts. After each kill it was listening again within 86 s. Each of the three killed links was back after 13 to 14 s, before any question could see it dead. No program was left running |
| C | The full rate, 21 min | no record lost or doubled, 12 detections and 12 alerts; not judged, because it was stopped by hand |
| D | Seven harms, in trials of their own, and one of them again after a mend | below |

## The harms

"The chain must never say that somebody listens when nobody does." **In none of the harms did it say so beyond the bounds of the plan.** For six of the seven every answer is kept in [`harms.csv`](../reports/chain_rehearsal/harms.csv); of the double start six answers were read, none of them `listening`, and not kept. Seconds after the harm began:

| Harm | Ended after, s | Last `listening`, s | First answer that was not, s | First `listening` again, s |
|---|---|---|---|---|
| Redis stopped for a minute | 61 | none | 59 | 77 |
| Redis killed, back from its file | 2 | none | 25 | 130 |
| Redis killed, back empty | 2 | none | 35 | none |
| Redis frozen for two minutes | 121 | none | 114 | 122 |
| Redis full for ten minutes | 600 | none | 69 | 846 |
| Both servers cut for seven minutes | 420 | 233 | 294 | 590 |
| Redis full for ten minutes (mended) | 600 | none | 106 | 615 |

What was lost or doubled is noted in [`other_numbers.json`](../reports/chain_rehearsal/other_numbers.json), with every other number of this page that is in no table; the files behind it were not kept.

| | Lost or doubled | Did it need a person? |
|---|---|---|
| Redis stopped for a minute | nothing | no |
| Redis killed, back from its file | nothing here; up to a second of messages may be lost by `everysec` | no |
| Redis killed, back empty | the feed found that 975 records were gone and asked for all of them again. **9 of 12 detections were then made again, and each got a second alert** (gap 341). The chain then said `partly_blind` because of the loss, as it is meant to for an hour; it was watched for four minutes | no |
| Redis full for ten minutes | nothing | no. But the supervisors started the programs again and again with growing pauses, and only after four more minutes did the chain listen again. Mended: they wait until it has room |
| Redis frozen for two minutes | nothing | no |
| Both servers cut for seven minutes | nothing: what was missed was sent afterwards | no |
| A second trial by mistake | refused in the same folder, in another folder and with `--resume`, and the running one was not disturbed. **Two started within a second both ran, and every record came twice.** Mended: the second is refused, on the same computer | no |

**How long it may say `listening` when nothing arrives.** With the servers cut it still said so after 233 s. That is not a fault of this run: the chain allows a stream five minutes of silence, and [`SILENCE.md`](SILENCE.md) says so. Whoever reads `listening` has to know it.

**When Redis does not answer, the answer comes late:** up to 121 s lay between two. So an old answer is a bad answer, whatever it says.

## Memory and disk

Run B until its first kill, from [`half_rate_3_hours.csv`](../reports/chain_rehearsal/half_rate_3_hours.csv), a sample each minute. What came after is in the file and left out here, because a program that was started again takes more from then on (the feed 17 MB, the detector 12).

103 samples over 1.73 h, after the first 30 minutes; 3893 records an hour. Four days of the trial: 734450 records.

| | Samples | First, MB | Last, MB | Growth, MB an hour | Bytes a record | Grown in four days, MB |
|---|---|---|---|---|---|---|
| `trial` | 103 | 199.23 | 202.38 | 2.209 | 568 | 417 |
| `feed` | 103 | 102.76 | 106.95 | 2.835 | 728 | 535 |
| `detector` | 103 | 105.91 | 111.15 | 2.673 | 687 | 504 |
| `cap` | 103 | 100.66 | 100.66 | 0.000 | 0 | 0 |
| `supervise_feed` | 103 | 100.66 | 100.66 | 0.000 | 0 | 0 |
| `supervise_detector` | 103 | 98.57 | 99.61 | 0.474 | 122 | 89 |
| `supervise_cap` | 103 | 99.61 | 99.61 | 0.000 | 0 | 0 |
| `redis` | 103 | 11.53 | 28.31 | 9.441 | 2426 | 1781 |
| `redis_used_memory` | 103 | 7.16 | 23.05 | 8.930 | 2294 | 1685 |
| `serac.waveforms.bytes` | 103 | 3.66 | 16.10 | 7.209 | 1852 | 1360 |
| `serac.detections.bytes` | 103 | 0.04 | 0.17 | 0.073 | 19 | 14 |
| `serac.alerts.bytes` | 103 | 0.13 | 0.59 | 0.260 | 67 | 49 |
| `serac.life.bytes` | 103 | 0.98 | 1.83 | 0.319 | 82 | 60 |
| `redis_files` | 103 | 8.46 | 27.77 | 11.178 | 2872 | 2109 |
| `records.csv` | 103 | 0.26 | 1.14 | 0.511 | 131 | 96 |
| `answers.jsonl` | 103 | 0.03 | 0.12 | 0.050 | 13 | 10 |
| `alerts.jsonl` | 103 | 0.13 | 0.58 | 0.257 | 66 | 49 |
| `alerts_seen.jsonl` | 103 | 0.00 | 0.01 | 0.005 | 1 | 1 |
| `detections.jsonl` | 103 | 0.00 | 0.02 | 0.007 | 2 | 1 |
| `feed.log` | 103 | 0.00 | 0.01 | 0.006 | 2 | 1 |
| `detector.log` | 103 | 0.00 | 0.00 | 0.000 | 0 | 0 |
| `cap.log` | 103 | 0.00 | 0.00 | 0.000 | 0 | 0 |
| `feed.sqlite` | 103 | 0.29 | 1.19 | 0.517 | 133 | 98 |
| `feed.sqlite-wal` | 103 | 4.14 | 4.16 | 0.003 | 1 | 0 |

The last column multiplies the growth with each record by the 734,450 records that four days would bring at the real trial's rate: 29,327 records in 13,800 s, from `reports/live_reception/summary.json`. **For some lines that is too much, because they stop growing:**

| | In four days, MB | Why |
|---|---|---|
| Redis, memory | 210 | measured with a topic filled to its 100,000 records: 181 MB for it, 206 MB in all. At the real rate it is full after 13 hours |
| Redis, memory while it writes its file anew | up to twice that | not measured |
| Redis, files, disk | up to some 600 | **not measured.** The file is written anew when it has doubled: twice some 200 MB, and the new one beside it |
| The trial's own program | 620 | it keeps every record. The straight line, from 202 MB; 734,450 made-up records by themselves took 252 MB, which would make it 450. The judgement of them took 2 s |
| Feed, detector, alert stage and three supervisors | 750 | some 610 at the start. The feed knows 10,000 records of each stream again, at most some 90 MB more by its measured growth; the detector was run apart over 30,000 records and grew no more after 10,000 to 11,000; a restart adds some 30 for both. Before the mend the detector kept a number for each record for ever, some 300 MB in four days |
| The question for the chain, each minute | 100 | not measured; taken to be as large as the others |
| The files of the trial, disk | 260 | `records.csv`, `feed.sqlite`, alerts and logs |
| **In all** | **memory 1,700, and 1,900 while Redis writes its file anew; disk 900** | |

What this assumes: twelve streams, records of the same size as the made-up ones, the rate of the four hours that were measured, a line that is straight, and few detections. How often the stub fires on real noise over days is not known. An alert took 7.3 kB in the trial's file, so a thousand of them take 7 MB.

**A detector that is started again with a full topic** reads it back in 27 s on this busy computer (16 s of processor time), and gives signs of life meanwhile. The trial's first kill, after 72 hours, meets a full topic; the kills of run B did not.

## What was found and mended

1. **Gap 337: a stopped feed could read as alive.** A stop at the moment when the feed began to write in its state file left the file locked against its own last line, so "ended" was never written. A test that stops it at each step fails on the old code. Two short moments are left, of less than a millisecond.
2. Two trials that were started within a second on one Redis both ran.
3. A trial could be gone on with on another Redis than its own, for one the default port 6379 in a new terminal.
4. A supervisor started its program on a full Redis again and again, and then waited up to five minutes longer than it had to.
5. The detector stub kept every ratio for ever.
6. **The page for the start.** Pasted into the shell of a Mac, its `#` comments became arguments. It did not say how to start, empty or stop a Redis, that port 6379 may be another's, or that the limit of memory matters; its expected output was not what Redis prints; a second start overwrote the first one's output; `--resume` in a new terminal went to another Redis; and after a stop by hand nobody was told that there is no report. Closing the terminal ended `caffeinate`, so that the computer could fall asleep. It now begins with a rehearsal of twenty minutes.

## What a second agent found

A fresh agent (Claude Opus) was given the plan, the changes and the rules, and tried to refute them. It found no way to make the chain say `listening` when nobody listens, and could not overturn the mend of gap 337. It did find the following, all corrected:

1. Closing the terminal ends `caffeinate` while the trial goes on. The author had looked at this before and wrongly found it harmless.
2. The lock against a second trial lay in the folder for temporary files, which depends on how a shell was started, and did not know `[::1]` for the same computer.
3. This page said more than its records: numbers that were kept nowhere, and a harm without kept answers.
4. The table of memory hid missing samples, and could mistake a stage of another trial for this one's. The agent's own tests caused four such holes in run B.
5. The test for a Redis that cannot write used a state that a real one never shows.
6. A full Redis with a `volatile-*` policy was not seen as full.
7. A second rehearsal by the page would have been refused, and `--resume` could come before Redis was ready.
8. `CHAIN_TRIAL.md` was out of date on two disturbances.
9. No test looked whether the command line names its bus. Without that, two of the mends do nothing.

## What is left

- **Free disk.** On this computer it fell below 5 GB several times on 2 January, mostly through other projects. The week's measurement of live reception, which runs here too, stopped itself for that reason at 14:42 UTC that day, while this rehearsal ran, which took up to some 60 MB itself. Somebody else started it again; it has run since 15:03. The trial's feed stops only below 200 MB, but a trial of four days on a disk that full is a risk nobody should take.
- Gap 341: a second alert after Redis lost its data. What an alert stage should remember outside Redis is a decision, and was left.
- Gap 342: nothing checks the settings of Redis. The page asks a person to look.
- Gap 343: what no rehearsal on this computer could show.
