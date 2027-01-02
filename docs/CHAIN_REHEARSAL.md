# The rehearsal of the trial of the chain

**@@FIRST@@**

Written on 2 January 2027 by an AI agent (Claude), by the [plan](CHAIN_REHEARSAL_PLAN.md) that was committed before the first run. No person has reviewed it. No real seismic server was asked, the signal is synthetic, the detector is a stub and every message is `status: Test`. **Nothing here is a detection or a latency, and nothing says anything about 180 s.**

## What ran

Redis 8.10.3 on one busy Mac, started for this only, with a limit of 200 MB; two made-up SeedLink servers on the same computer; and the programs of the trial as the page starts them.

| | Run | What came of it |
|---|---|---|
| A | The page, word for word | nine faults in the page, all mended; the new page was @@A2@@ |
| B | All twelve streams at half the rate, 3 h 10 min, four kills in the last hour | @@B@@ |
| C | The full rate, 21 min | no record lost or doubled, 12 detections and 12 alerts; not judged, because it was stopped by hand |
| D | Seven harms, in three trials, and one of them again after a mend | below |

## The harms

"The chain must never say that somebody listens when nobody does." **In none of the harms did it say so beyond the bounds of the plan.** For six of the seven every answer is kept in [`harms.csv`](../reports/chain_rehearsal/harms.csv); of the double start six answers were read, none of them `listening`, and not kept. Seconds after the harm began:

@@HARMS@@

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

**When Redis does not answer, the answer comes late:** up to @@LATE@@ s lay between two. So an old answer is a bad answer, whatever it says.

## Memory and disk

Run B, from [`half_rate_3_hours.csv`](../reports/chain_rehearsal/half_rate_3_hours.csv), a sample each minute:

@@TABLE@@

The last column multiplies the growth with each record by the 734,450 records that four days would bring at the real trial's rate: 29,327 records in 13,800 s, from `reports/live_reception/summary.json`. **For some lines that is too much, because they stop growing:**

| | In four days, MB | Why |
|---|---|---|
| Redis, memory | 210 | measured with a topic filled to its 100,000 records: 181 MB for it, 206 MB in all. At the real rate it is full after 13 hours |
| Redis, memory while it writes its file anew | up to twice that | not measured |
| Redis, files | up to some 600 | **not measured.** The file is written anew when it has doubled: twice some 200 MB, and the new one beside it |
| The trial's own program | @@TRIAL@@ | it keeps every record. 734,450 made-up ones took 252 MB, and the judgement of them 2 s |
| Feed, detector, alert stage and three supervisors | @@REST@@ | the detector kept a number for each record for ever, some 300 MB in four days; mended |
| The files of the trial | @@FILES@@ | `records.csv`, `feed.sqlite`, alerts and logs |
| **In all** | **memory @@SUMM@@, disk @@SUMD@@** | |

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

- Gap 341: a second alert after Redis lost its data. What an alert stage should remember outside Redis is a decision, and was left.
- Gap 342: nothing checks the settings of Redis. The page asks a person to look.
- Gap 343: what no rehearsal on this computer could show.
