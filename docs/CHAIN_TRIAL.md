# The trial of the whole chain

Written on 1 January 2027 by an AI agent (Claude), before the program of the trial existed and so before its first run. No person has reviewed it. Rules that are changed after a run are changed in the last section, with the reason.

**What it can show:** whether the chain comes back when one of its links is killed, how long a dead link goes unseen, and whether the chain ever says "listening" when it is not, over some days on one computer.
**What it cannot show:** that the chain is reliable, that it meets any delay budget, or that the detector recognises anything. The detector is a stub. Every message is `status: Test`, stays on the bus and in a file, and nobody is told.

## What runs

One command, `serac stream trial`, starts and stops all of it:

- the supervisor of the feed, and of the detector stage and the alert stage;
- every minute, the question for the chain (`serac stream chain-status --json`) as a program of its own, and `serac stream feed-status`.

Nobody touches it while it runs. The bus is a Redis that is already running, and empty.

**At real servers, not before 7 January 2027, 19:12 UTC,** when the week's measurement has ended, and not before its program is seen to have stopped. The twelve main streams of `reports/live_reception/PLAN_WEEK.md` and the two default servers of serac, in their order: `scripts/chain_trial.sh`. It runs for 96 hours.

## The kills, fixed before the start

Each link is killed once with SIGKILL: the feed, the detector stage, the alert stage (each time the program, not its supervisor), and the question for the chain while it asks. The first after 72 hours, then one every 30 minutes, in that order. The times are written into `plan.json` before anything starts.

## What is meant

- A link is **dead** from the moment it is killed until the first sign of life of a new run of it is on the bus. The trial reads the signs itself. The question is dead until the next answer.
- A dead link is **seen** by the first answer, worked out after the kill, that does not count the link as alive. **Unseen** is the time from the kill to that answer. If the link is back before any answer says so, it was **never seen**, and the time for which it was dead is reported.
- The chain **said "listening" when it was not** if an answer says so while a link is dead, or when the bus held no record of an expected stream that ended within the six minutes before (five that the chain allows, and one for the asking).

## Passed, if all of this holds

1. Every kill took place, within a minute of its time.
2. No answer says "listening" more than 60 seconds after a kill while that link is still dead. Every answer that says so within those 60 seconds is listed: the chain may show a dead link as alive for up to a minute, and the report says how often it did.
3. A link that is still dead two minutes after its kill has been seen by then.
4. After each kill an answer says "listening" again within 5 minutes.
5. No answer says "listening" when the bus held no fresh record of an expected stream.
6. No two answers are further apart than 3 minutes. A minute without an answer is a bad one.
7. Every alert on the bus is `status: Test` and has a detection. Every detection that is more than a minute old at the end has exactly one alert.
8. No record is on the bus twice, except at most one for each time that the feed died.
9. No supervisor gave up or ended before the trial did, and no link was started again that the trial had not killed.
10. The trial's own program did not die, and the bus lost nothing before the trial had read it.
11. Each disturbance of a trial with made-up servers (below) was seen in time, and an answer said "listening" again within 5 minutes of its end. At real servers there is none.

One that fails is a fault to be mended, and the trial begins again. **Passed means that it came through this on one computer, and nothing more.** In particular no rule says how much of the time an answer has to say "listening": the report gives the longest time without it, and a trial with a station missing until the first kill could pass.

## If the trial's own program dies

Its supervisors end with it, so nothing listens from then on, and `feed.log`, `detector.log` and `cap.log` say that it was gone. It can go on with the same trial:

```bash
.venv/bin/serac stream trial --out OUT_DIR --resume
```

`SERAC_REDIS_URL` has to name the Redis of the trial, as at the start; on another one it is refused.

Everything the judgement needs was added to files of the folder as it was read, each line with its number on the bus, so the new run reads on from there and neither loses nor doubles a record. A kill whose time passed meanwhile is not made up for. **Such a trial is not passed** (rule 10); the report says for how long nobody watched, and judges the rest as far as it was seen. A trial whose end has passed can be gone on with, too: then nothing is started, and only the report is written. A step of the program that took more than a minute is listed as unwatched, as well.

## What is measured and not judged

The report gives for each stream the delay from the end of a record to its arrival on the bus: median, 95th percentile and worst, by the clocks of the station and of the computer. Restarts and kills are in it. **No bound is set on any of them,** and they say nothing about 180 s.

## The disturbances of the feed's trial

The [feed's trial](UNATTENDED_FEED.md) has seven. What this program can do with them:

| | Disturbance | In this trial |
|---|---|---|
| 1 | everything dies at once | not made. The death of the trial's program comes nearest: all of its programs end |
| 2 | the feed alone is killed | judged: it is one of the four kills, at real servers too |
| 3 | the feed hangs | with made-up servers: `feed-hangs` |
| 4 | the bus is gone for a while | with made-up servers: `bus-gone`, a bus that does not answer. One that has lost its data was tried by hand in the [rehearsal](CHAIN_REHEARSAL.md) |
| 5 | a full disk | not made |
| 6 | the line is lost | with made-up servers: `line-lost`, a server that sends nothing. A connection that breaks was tried by hand in the rehearsal |
| 7 | the clock jumps | not made |

Made-up disturbances are asked for in `tests/unit/streaming/trial_program.py` (`MADE_UP_DISTURB`).

## What the program does not judge

These are rules of the feed's trial in [`UNATTENDED_FEED.md`](UNATTENDED_FEED.md) that somebody has to check by hand with the kept files, or disturbances that this program does not make:

- whether every record that is missing lies in a gap or a hole that `feed-status` counts (`records.csv`, `feed-status.txt`);
- whether a server was asked more than 15 times in an hour (`feed.log`);
- a full disk and a clock that jumps; at real servers also a bus that is gone and a lost line.

No signal is kept: only the stream, start, length and time of arrival of each record.

## Changed afterwards

On 1 January 2027, after the first runs with the made-up server, a second AI agent showed that the program could say "passed" when it should not. All changes make the rules stricter:

- rule 7: an alert without a detection, or one that cannot be read, fails it. A detection that is on the bus twice is one detection;
- rule 9: a link that was started again without being killed by the trial fails it;
- rule 5: a record dated more than a minute ahead of its own arrival does not count as heard;
- the bus has to be empty at the start, so that nothing of an earlier run is counted.

Later on 1 January 2027, before any further run, for gap 302: rules 10 and 11 were added, both stricter, and the delays are reported without a rule. The four kills and their times are as they were.
