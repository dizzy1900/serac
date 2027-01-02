# Starting the real trial of the chain

For the person who starts it. Written on 1 January 2027 by an AI agent (Claude); no person has reviewed it, and **it was never run at a real server.** The rules are in [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md).

**Not before 7 January 2027, 19:12 UTC,** and not while the week's measurement still runs: `pgrep -fl live_reception` must show nothing.

## What it needs

- **A computer that stays on, awake and online for four days,** with this repository and its environment (`uv sync --all-extras`). On a Mac, `caffeinate -i` below keeps it from sleeping when it is idle, and no more: keep it on power with the lid open.
- **Disk:** 10 GB free.
- **Memory:** the trial keeps the times of every record until the end. How much that takes over four days was not measured.
- **An empty Redis 7 or newer** that writes down what it takes (`appendonly yes`, `appendfsync everysec`) and throws nothing away (`maxmemory-policy noeviction`). Nothing else may use it.

## The commands, in order

```bash
export SERAC_REDIS_URL=redis://localhost:6379/0
redis-cli -u "$SERAC_REDIS_URL" dbsize            # must say 0
redis-cli -u "$SERAC_REDIS_URL" config get appendonly appendfsync maxmemory-policy
                                                  # yes, everysec, noeviction: no program checks it
pgrep -fl live_reception                          # must say nothing
df -h .                                           # 10 GB free
caffeinate -i nohup scripts/chain_trial.sh "$HOME/chain-trial" > "$HOME/chain-trial.out" 2>&1 &
sleep 300; cat "$HOME/chain-trial.out"            # REFUSED means that nothing was started
```

(On Linux leave out `caffeinate -i`.) The kills come by themselves after 72 hours; the report is written after 96.

## What to look at, each day

```bash
T=$HOME/chain-trial
tail -n 1 $T/answers.jsonl | python3 -c 'import json,sys; a=json.load(sys.stdin); print(a["worked_out_at_utc"], a["condition"], *a["why"], sep="\n")'
.venv/bin/serac stream feed-status $T/feed.sqlite; echo "exit $?"     # 0 is good
tail -n 3 $T/feed.log $T/detector.log $T/cap.log
df -h .
```

Missing stations show as `partly_blind` with their names. The first of the two servers may not have all twelve (gap 302): a station that never comes means the trial cannot pass, so stop early and say which. **Look, and touch nothing:** a link that you restart fails the trial.

## If it stops, and how to stop it

- **Its program died** (`pgrep -fl "stream trial"` shows nothing, and there is no `report.md`): `.venv/bin/serac stream trial --out $HOME/chain-trial --resume`, again with `nohup` as above. The trial goes on, but is then not passed.
- **To stop it:** `pkill -TERM -f "stream trial --out"`. It ends the programs that it started, which can take 90 seconds. After two minutes `pgrep -fl "serac.cli_stream"` must show nothing.
- **Keep the folder and the Redis data** until somebody has read `report.md`. Do not use that Redis again without emptying it.

## What not to conclude

- **"PASSED" means that the chain came through four days on one computer, and nothing more.** Not that it is reliable.
- The detector is a **stub**. An alert, or none, says nothing about a slide. Every message is `status: Test`, and nobody is told.
- The delays in the report are measurements of one run. **They say nothing about 180 s.**
- **A pass does not say how much of the time the chain listened.** The report gives the longest time without it; no rule bounds that.
- "listening" means that records arrive and the programs answer. It does not mean that a valley is safe.
- Somebody still has to check by hand what [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md) lists as not judged.
