# Starting the real trial of the chain

For the person who starts it. Written on 1 January 2027 by an AI agent (Claude), and mended on 2 January after an AI agent had followed it with made-up servers and a real Redis ([`CHAIN_REHEARSAL.md`](CHAIN_REHEARSAL.md)). No person has reviewed it, and **it was never run at a real server.** The rules are in [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md).

**Not before 7 January 2027, 19:12 UTC,** and not while the week's measurement still runs: `pgrep -f scripts/live_reception` must show no number. No number alone does not mean that the week is over: the measurement also stops when the disk is nearly full, and is then started again.

## What it needs

- **A computer that stays on, awake and online for four days,** with this repository and its environment (`uv sync --all-extras`). On a Mac, `caffeinate -i` below keeps it from sleeping when it is idle, and no more: keep it on power with the lid open.
- **Disk:** 10 GB free. The trial and its Redis take less than 1 GB by an estimate; the rest is for what else the computer does, because the feed stops below 200 MB.
- **Memory:** 3 GB free. All programs and Redis together take some 1.8 GB at the end, by an [estimate](CHAIN_REHEARSAL.md). Give Redis no limit below 1 GB: its largest topic alone holds some 190 MB after half a day.
- **An empty Redis 7 or newer that only this trial uses,** and that writes down what it takes. Start one of its own as below. **Port 6379 may belong to another program:** never use a Redis that you did not start.

## The commands, in order

Each block can be pasted as it is, from the folder of this repository. Use one terminal, or repeat the first line in a new one: without it every command goes to port 6379.

**1. A Redis of its own,** on port 6399, in a folder of its own:

```bash
export SERAC_REDIS_URL=redis://127.0.0.1:6399/0
mkdir -p "$HOME/chain-redis"
nohup redis-server --port 6399 --bind 127.0.0.1 --dir "$HOME/chain-redis" --appendonly yes --appendfsync everysec --maxmemory 0 --maxmemory-policy noeviction --save '' >> "$HOME/chain-redis.log" 2>&1 &
```

**2. Look at it.** No program checks the settings:

```bash
redis-cli -u "$SERAC_REDIS_URL" config get dir
redis-cli -u "$SERAC_REDIS_URL" config get 'append*'
redis-cli -u "$SERAC_REDIS_URL" config get 'maxmemory*'
redis-cli -u "$SERAC_REDIS_URL" dbsize
pgrep -f scripts/live_reception
df -h .
```

It has to say: `dir` is the folder `chain-redis` of your home folder; `appendonly yes` and `appendfsync everysec`; `maxmemory 0` and `maxmemory-policy noeviction`, among others; 0 messages; no number of a process; 10 GB or more available.

**3. Start, once:**

```bash
nohup caffeinate -i scripts/chain_trial.sh "$HOME/chain-trial" >> "$HOME/chain-trial.out" 2>&1 &
```

On Linux leave out `caffeinate -i`. **After five minutes** look at it as below. `cat "$HOME/chain-trial.out"` shows nothing if all is well, and `REFUSED`, with the reason, if nothing was started. The kills come by themselves after 72 hours; the report is written after 96.

## What to look at, each day

```bash
T="$HOME/chain-trial"
tail -n 1 "$T/answers.jsonl" | python3 -c 'import json,sys; a=json.load(sys.stdin); print(a["worked_out_at_utc"], a["condition"], *a["why"], sep="\n")'
.venv/bin/serac stream feed-status "$T/feed.sqlite"; echo "exit $?"
tail -n 3 "$T/feed.log" "$T/detector.log" "$T/cap.log"
date -u; df -h .
```

Good is: an answer that is at most three minutes older than `date` says, `listening`, and `exit 0`. **An old answer that says `listening` says nothing:** then the program of the trial has died.

Missing stations show as `partly_blind` with their names. The first of the two servers may not have all twelve (gap 302): a station that never comes means the trial cannot pass, so stop early and say which. Wait two hours before that, because the feed looks at the other server only after a station was silent for an hour. **Look, and touch nothing:** a link that you restart fails the trial.

## If it stops, and how to stop it

- **Its program died** (`pgrep -f "stream trial --out"` shows no number, and there is no `report.md`). The trial goes on, but is then not passed:

```bash
export SERAC_REDIS_URL=redis://127.0.0.1:6399/0
nohup caffeinate -i .venv/bin/serac stream trial --out "$HOME/chain-trial" --resume >> "$HOME/chain-trial.out" 2>&1 &
```

- **Redis died, or the computer was started again:** start Redis with the third line of block 1, in the same folder. It reads back what it had written. Wait until `redis-cli -u "$SERAC_REDIS_URL" ping` answers `PONG`. The stages wait for it. If the program of the trial is gone, too, go on as above.
- **To stop it:** `pkill -TERM -f "stream trial --out"`. It ends the programs that it started, which can take 90 seconds, and writes **no report**. After two minutes `pgrep -f serac.cli_stream` must show no number.
- **Keep the folder and the Redis data** until somebody has read `report.md`. Then stop Redis with `redis-cli -u "$SERAC_REDIS_URL" shutdown`. For another trial take two new folders.

## First a rehearsal of twenty minutes

With made-up servers on this computer, so it may be done at any time. It shows that this computer, this Redis and this page work together, before four days depend on it. After block 1:

```bash
for port in 18001 18002; do nohup .venv/bin/python tests/unit/streaming/made_up_seedlink.py $port > /dev/null 2>&1 & done
SERAC_TRIAL_SERVERS=127.0.0.1:18001,127.0.0.1:18002 scripts/chain_trial.sh "$HOME/chain-rehearsal" --duration 20m --first-kill 6m --between 3m
```

It has to end with `PASSED`; else read which rule failed. Then put all of it away, under other names if there was a rehearsal before, and begin again with block 1:

```bash
pkill -f made_up_seedlink.py
redis-cli -u "$SERAC_REDIS_URL" shutdown
mv "$HOME/chain-redis" "$HOME/chain-redis-of-the-rehearsal"
mv "$HOME/chain-rehearsal" "$HOME/chain-rehearsal-done"
```

## What not to conclude

- **"PASSED" means that the chain came through four days on one computer, and nothing more.** Not that it is reliable.
- The detector is a **stub**. An alert, or none, says nothing about a slide. Every message is `status: Test`, and nobody is told.
- The delays in the report are measurements of one run. **They say nothing about 180 s.**
- **A pass does not say how much of the time the chain listened.** The report gives the longest time without it; no rule bounds that.
- "listening" means that records arrive and the programs answer. It does not mean that a valley is safe.
- Somebody still has to check by hand what [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md) lists as not judged.
