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

One that fails is a fault to be mended, and the trial begins again. **Passed means that it came through this on one computer, and nothing more.**

## What the program does not judge

These are rules of the feed's trial in [`UNATTENDED_FEED.md`](UNATTENDED_FEED.md) that somebody has to check by hand with the kept files, or disturbances that this program does not make:

- whether every record that is missing lies in a gap or a hole that `feed-status` counts (`records.csv`, `feed-status.txt`);
- whether a server was asked more than 15 times in an hour (`feed.log`);
- a bus that is gone, a full disk, a lost line, a clock that jumps.

No signal is kept: only the stream, start, length and time of arrival of each record.

## Changed afterwards

On 1 January 2027, after the first runs with the made-up server, a second AI agent showed that the program could say "passed" when it should not. All changes make the rules stricter:

- rule 7: an alert without a detection, or one that cannot be read, fails it. A detection that is on the bus twice is one detection;
- rule 9: a link that was started again without being killed by the trial fails it;
- rule 5: a record dated more than a minute ahead of its own arrival does not count as heard;
- the bus has to be empty at the start, so that nothing of an earlier run is counted.
