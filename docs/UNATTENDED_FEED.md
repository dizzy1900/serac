# The live feed without a person beside it

Design of 1 January 2027, written by an AI agent (Claude) before the code, and brought in line with it afterwards. No person has reviewed design or code. **No real server was asked for any of this, and it does not show that the feed is reliable or on time.**

**What must never happen: a silence that looks like "nothing was detected".** So everything that watches the feed assumes the worst: no fresh sign of life means *not alive*. Nothing has to be written for that, so a full disk cannot hide it.

## Who does what

1. **The feed** listens. It handles what a server or the line does: it tries again, turns to the next server, and comes back.
2. **The supervisor** is a small program of its own that starts the feed, watches it and starts it again. It listens to nothing itself.
3. **The host** (systemd, or Docker) starts the supervisor again. It knows nothing about earthquakes.
4. **`serac stream feed-status`** tells any other program by its exit code how things stand.
5. **A person** is told by whatever the operator connects to 3 and 4. serac sends no mail and no message to a phone.

## Every way to stop or go quiet

"Seen" is when `feed-status` says something other than 0. A program that asks every minute adds up to a minute. The figures are design, by made-up clocks, and not measured.

| What happens | What the feed does | Seen after |
|---|---|---|
| The feed crashes or is killed | The supervisor starts it again after 5 s, doubling to 300 s. It asks for what was missed | 90 s, if it is still away |
| It crashes again and again | After 40 failures in a row (about three hours) the supervisor gives up, says so and ends. A run of 10 minutes starts the count anew | 90 s; then a code of its own: *needs a person* |
| It hangs: on one record, or in its own code | The supervisor kills it and starts it again: after about two minutes on one record, 15 minutes elsewhere, and then at the next server | the same times |
| The disk is full | The feed stops, because a restart would not know what it had handed over. The supervisor looks every 10 s and starts it once 200 MB are free. **It never gives up for this** | 90 s |
| The bus is gone, or refuses | The same: it waits as long as it takes | 90 s |
| The line is lost, or a server is | As before: it tries for ever, at two servers in turn | 5 minutes without a record |
| A server takes the connection and is silent | A failure after 120 s, as before | 5 minutes |
| A server sends, but nothing that helps: known records, chatter, signal older than half an hour, or dated in the future | After 15 minutes the feed turns to the next server. If that is no better, it waits twice as long each time, up to 6 hours | 5 minutes; for old signal 30 minutes |
| A server answers very slowly when it is asked for the stations | A failure after 3 minutes for all of them together | 5 minutes |
| A server sends garbage | A failure after 10 bad packets in a row. A single record that cannot be read is left out, said and counted as a gap | 5 minutes |
| Some stations fall silent, or lose half of an hour, while others go on | They are named. After an hour of silence the feed looks at the other servers, and goes to one that has them and all the rest | 1 hour, with a code of its own |
| The first server is away | The second takes over. After 30 minutes the feed looks at the first **beside** the connection in use. If it sends the same streams as fresh for 10 minutes, the feed goes back. If not, it looks again after twice the time, up to 6 hours | not a fault |
| The clock jumps | Waits are counted in steps that a jump cannot stretch. Times in the state file are checked against it | up to 5 minutes of false alarm |
| The computer sleeps | On waking the connection is dead; the feed comes back and asks for what was missed. The supervisor does not take the sleep for a hang | on waking |
| The state file is older than a day | **The feed listens from now on,** and writes the hole down: from when to when, and why | the hole stays in `feed-status` |
| The state file is damaged | Under the supervisor: it is put aside, not deleted, and a new one begins with a hole of unknown beginning | as above |
| The state file is gone, empty, or has lost its beginning | If this feed had worked on it before, the same: a new one, with a hole | as above |
| The bus loses records that it had accepted | The feed asks it at each start and every 10 s, takes back what is gone and asks the server for it again. What no server has is a gap | not a fault; `feed-status` counts it |
| The state file is from the future | A clock is wrong. The supervisor waits an hour for it to be put right, then listens from now on and writes a hole | 90 s |
| The state file is foreign, or for other streams | Somebody gave the wrong file. Nothing is touched; the supervisor gives up at once | at once, *needs a person* |
| The supervisor dies | The feed ends with it, so that no two run at once. The host starts the supervisor again | 90 s |
| The supervisor hangs | systemd sees that it no longer reports, and starts it again. Docker alone does not | 2 minutes |
| The whole computer is off | **Nothing on it can say so.** A watcher on another computer is needed | never, from here |

## Choices

- **Passing causes never use up the limit.** A full disk, a bus that is gone, a wrong clock: these end without serac, so serac waits. Only a fault that nobody can name counts.
- **A look at the first server costs a second connection for ten minutes,** to another server than the one in use. Breaking off to try would make the feed deaf on purpose, each time.
- **The limit stops the supervisor for good.** A program that dies 40 times in three hours has a fault that the 41st start will not mend, and each start burdens a server.
- **Giving up, a hole and a wait are said on the error output at once,** and again every ten minutes while they last.
- **A stop that Python swallowed.** Until later that day a feed that was told to stop at an unlucky moment went on until it was killed after 20 seconds, and its file did not say that it had stopped. It is now told again every 3 seconds until it begins to end.
- **Who reads the bus** could not tell a quiet hour from a dead feed. Since later on 1 January 2027 the feed and each stage after it put signs of life on it: [`SILENCE.md`](SILENCE.md). `feed-status` asks about the feed alone and says more about it; `serac stream chain-status` asks about the whole chain.

The detector stage and the alert stage have the same supervisor since later on 1 January 2027 (`serac stream supervise-stage`, ADR-0049, proposed). The trial of the whole chain, which kills each link once, has rules and a command of its own: [`CHAIN_TRIAL.md`](CHAIN_TRIAL.md). The trial below remains the one for the disturbances of the feed that the command does not make.

Every number here is a guess of an AI agent, unless the file that holds them all says where it was measured: `src/serac/adapters/seismic/feed_numbers.py`.

## How to use it

```bash
serac stream supervise --stream NK.KKN..BHZ --stream IO.EVN..HHZ --state FILE   # runs until it is stopped
serac stream feed-status FILE
```

| Exit code of `feed-status` | Meaning | What to do |
|---|---|---|
| 0 | alive, and every stream brings records | nothing |
| 3 | alive, but nothing new comes, or only old signal | look at the line and the servers; the feed goes on trying |
| 4 | not alive, or it hangs | the supervisor is at work on it, if there is one; the second line says why |
| 5 | nobody can tell: no file, a damaged or foreign one, or a wrong clock | look |
| 6 | the supervisor gave up | **a person has to look; nobody listens until then** |
| 7 | alive, but the supervisor is not | start the supervisor again |
| 8 | alive, but some streams have been silent for an hour | look at those stations. `--may-be-quiet 1` accepts one |

Any other code is bad, too. As a service: `infra/systemd/README.md`, or `infra/docker/compose.feed.yaml`. **Neither was ever installed or started.**

## What was tried, and what is not known

**Tried, with made-up servers, clocks and disks only** (`tests/unit/streaming/test_supervisor.py`, `tests/unit/adapters/seismic/test_feed_unattended.py`):

- Real processes killed nine times with SIGKILL, at eight places, among them while a record is handed over and while it is written down: no record lost, and no more than the one in hand came twice. Then the supervisor was killed, and the feed ended with it.
- SQLite's own "disk is full", in eight runs with a little room left each time: the feed stopped, and after that it lost nothing.
- Servers that repeat themselves, send only chatter, old signal or garbage. Clocks that jump by an hour or five days, both ways, with and without coming back.
- 46 mends were taken out one by one, and each time a test failed. For one mend there is no such test: a signal that comes in the same microseconds in which the supervisor begins to wait.

**A second agent, which had not seen the work, then tried to make the feed die in silence,** and found 15 faults. The worst: each orderly ending of the real program arrived as a crash, so that a cause that passes did use up the limit. The tests had a made-up feed at that place. And a slow first server kept the feed from ever asking the second one. Fourteen are mended, or for two of them the instructions are; the fifteenth was gap 277, mended later that day.

**Not known:**

- **No real server was asked.** The week's measurement holds the one connection for each server until 7 January 2027.
- Whether the numbers are right. Too short, and it turns away from good servers; too long, and it is deaf for longer.
- Whether a real server behaves as the made-up ones do when it is asked for a time that it no longer has, or for one to come.
- Linux: everything was run on a Mac. systemd, Docker and a live Redis were never part of a test.
- Anything about delay. The feed's budget of 15 s does not hold at most stations (gap 196), and nothing here changes that.

## The trial, for after 7 January 2027

Not before the week's measurement has ended (19:12 UTC) and its program is seen to have stopped. One connection for each server, and a second one only while the feed looks at the first. On a Linux computer with systemd, Redis and 10 GB free, installed as `infra/systemd/README.md` says.

**Stations:** the twelve main streams in and near the high mountains of Asia of `reports/live_reception/PLAN_WEEK.md`. **Servers:** the two defaults of serac, in their order.

**Length:** 72 hours without a hand on it, then the seven disturbances, one each half hour, then 24 hours more.

```bash
F=/var/lib/serac/feed.sqlite
sudo systemctl start serac-feed.service serac-feed-check.timer
# every minute, from ANOTHER computer, into a file there (HOST is the feed's computer):
while sleep 60; do ssh HOST serac stream feed-status $F >/dev/null 2>&1; echo "$(date -u +%FT%TZ) $?"; done >> status.log
# after 72 hours, half an hour apart:
sudo systemctl kill --kill-whom=all --signal=KILL serac-feed.service        # 1 everything dies
sudo pkill -KILL -f 'serac.cli_stream run seedlink'                         # 2 the feed alone
sudo pkill -STOP -f 'serac.cli_stream run seedlink'                         # 3 the feed hangs
sudo systemctl stop redis; sleep 600; sudo systemctl start redis            # 4 the bus is gone for 10 minutes
sudo fallocate -l $(( $(df --output=avail -B1 /var/lib/serac | tail -1) - 100000000 )) /var/lib/serac/filler; sleep 600; sudo rm /var/lib/serac/filler   # 5 the disk
sudo iptables -I OUTPUT -p tcp --dport 18000 -j DROP; sleep 1200; sudo iptables -D OUTPUT -p tcp --dport 18000 -j DROP   # 6 the line
sudo systemctl stop serac-feed.service; sudo date -s '+2 days'; sudo systemctl start serac-feed.service; sleep 600; sudo systemctl restart systemd-timesyncd   # 7 the clock
# at the end:
redis-cli --raw XLEN serac.waveforms; serac stream feed-status $F; journalctl -u serac-feed --since -5d > journal.txt
```

Redis keeps the last 100,000 messages, some ten hours of twelve streams. So copy the start time, length and stream of each record into a table every six hours, and nothing of the signal.

**Passed, if all of this holds:**

1. No minute in which the feed was not listening has a 0 in `status.log` more than 2 minutes after it began, 6 minutes if the line or a server was at fault. Minutes without an answer count as bad ones.
2. After each of the disturbances 1 to 6 the feed listens again by itself within 5 minutes of its end; after the line within 10.
3. After 7 there is one hole in `feed-status`, and the feed goes on. The hole's length is wrong by the two days.
4. Every record that is missing in the table lies in a gap or a hole that `feed-status` counts.
5. No record is in the table twice, except at most one for each time that the feed died.
6. No server was asked more than 15 times in any hour (`journal.txt`).
7. If the first server was lost and came back for more than 90 minutes, the feed went back to it.

One that fails is a fault to be mended, and the trial begins again. **Passed means that it came through these four days on one computer, and nothing more:** not that it is reliable, and nothing about 180 s. Look at the log and the file after each disturbance, not at any waveform.
