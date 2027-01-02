# Plan: rehearsing the trial of the chain on a real Redis

Written on 2 January 2027 by an AI agent (Claude), before the first run. No person has reviewed it. What is changed after a run is changed in the last section, with the reason.

**What for.** The trial of [`CHAIN_TRIAL_START.md`](CHAIN_TRIAL_START.md) is to begin on 7 January at the earliest. Until now all of it ran on a made-up bus. A fault that an hour can show must not cost four days.

**What it cannot show.** Nothing about real servers, the detector (a stub), any delay or 180 s. No real seismic server is asked. The signal is synthetic, every message is `status: Test`, and nobody is told.

## What runs

- **Redis 8.10.3**, started for this only: port 6399 on 127.0.0.1, a folder of its own, `appendonly yes`, `appendfsync everysec`, `noeviction`, and a limit of 200 MB. Port 6379 is not touched.
- **Two made-up SeedLink servers** on 127.0.0.1 (`tests/unit/streaming/made_up_seedlink.py`) with the twelve streams of the trial, records of 512 bytes and about the lengths that were measured on 31 December. They send each record 10 s after its last sample. So the whole command line, ObsPy's client and the socket are the real ones.
- **The commands of the page,** with these servers in place of the real two.

Everything is done on a shared, busy Mac (load about 20 on ten cores) with `nice -n 19`, and with at most 60 MB on the disk. For that reason the long run has half of the real number of records; a short one has all of them, and the estimate for four days keeps what grows with each record apart from what grows with time.

## The runs

| | Run | Length |
|---|---|---|
| A | The page, word for word, as it stands today | as far as it goes, then mended and again |
| B | The whole trial, all twelve streams at half the rate, with its four kills in the last hour | 3 h 10 min |
| C | The same at the full rate, without waiting for a pass | 20 min |
| D | The harms, in trials of their own | about 2 h |

**Measured in B and C, every minute:** resident memory of each program and of Redis, `used_memory`, the length and memory of each topic, the size of every file. From B the growth in an hour after the first half hour.

**Apart from the runs,** because three hours cannot show them: the memory of Redis with a full topic of 100,000 records, and of the lists that grow with each record, at the number of records of four days.

## The harms of D

1. Redis is stopped in order and started a minute later.
2. Redis is killed with SIGKILL and comes back from its file.
3. Redis is killed and comes back **empty**.
4. Redis is filled to its limit, and the limit is lifted ten minutes later.
5. Redis is frozen with SIGSTOP for two minutes.
6. Both made-up servers are cut: killed, and after seven minutes started again.
7. A second trial is started by mistake: in the same folder, in another folder on the same Redis, and with `--resume`.

For each: what `chain-status` said and when, what was lost or doubled, whether anything needed a person. A count of the records is made from what the made-up server must have sent, the trial's `records.csv` and the topic.

## What counts as a fault

- **The worst: an answer "listening" when nobody listens.** The bounds are those of the trial: more than 60 s after a link died; more than 90 s into a freeze or a stop of Redis; more than 375 s after the last record of a stream.
- Run B is not passed by the trial's own rules, apart from a cause that lies in this computer's load and is shown to do so.
- A record, a detection or an alert that is lost without being counted, or two alerts for one detection.
- Anything that needs a person and does not say so, or a program that does not come back within 5 minutes after the harm has ended.
- A program that is left running after the trial's end.
- Anything that grows so that four days would take more than 10 GB of disk or 2 GB of memory in all.
- Every place of the page that is wrong, unclear, or a command that fails.

A fault is mended if that is small, with a test that fails before. What needs a decision is written down and left.

## Changed afterwards

On 2 January 2027, while the runs went on:

- The harms were done in three trials and not in one, because mends came between them. The third harm, an emptied Redis, left the chain `partly_blind` for an hour, which would have hidden what came after it.
- The harm "full" was done a second time, with the mended supervisor.
- A double start within a second was added to harm 7.
