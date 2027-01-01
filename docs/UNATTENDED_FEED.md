# The live feed without a person beside it

Design, 1 January 2027, written by an AI agent (Claude) before the code. No person has reviewed it. **No real server was asked for any of this, and it does not show that the feed is reliable or on time.**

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
| It hangs: on one record, or in its own code | The supervisor kills it and starts it again: after about two minutes on one record, 15 minutes elsewhere | the same times |
| The disk is full | The feed stops, because a restart would not know what it had handed over. The supervisor looks every 10 s and starts it once 200 MB are free. **It never gives up for this** | 90 s |
| The bus is gone, or refuses | The same: it waits as long as it takes | 90 s |
| The line is lost, or a server is | As before: it tries for ever, at two servers in turn | 5 minutes without a record |
| A server takes the connection and is silent | A failure after 120 s, as before | 5 minutes |
| A server sends, but nothing new: old records, chatter | A failure after 15 minutes | 5 minutes; for old records that look new 30 minutes |
| A server sends garbage | A failure after 10 bad packets in a row. A single record that cannot be read is left out, said and counted as a gap | 5 minutes |
| Some stations fall silent, others go on | Nothing to mend here. But they are named | 1 hour, with a code of its own |
| The first server is away | The second takes over. After 30 minutes the feed looks at the first **beside** the connection in use. If it sends the same streams as fresh for 10 minutes, the feed goes back. If not, it looks again after twice the time, up to 6 hours | not a fault |
| The clock jumps | Waiting is counted by what does not jump. Times in the state file are checked against it | up to 5 minutes of false alarm |
| The computer sleeps | On waking the connection is dead; the feed comes back and asks for what was missed. The supervisor does not take the sleep for a hang | on waking |
| The state file is older than a day | **The feed listens from now on,** and writes the hole down: from when to when, and why | the hole stays in `feed-status` |
| The state file is damaged | Under the supervisor: it is put aside, not deleted, and a new one begins with a hole of unknown beginning | as above |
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
- **Not solved:** who reads the bus cannot tell a quiet hour from a dead feed. The bus carries records and no signs of life, and the detector is a stub and stays as it is. Whoever builds on the bus has to ask `feed-status` too.

Every number here is a guess of an AI agent unless the code says otherwise. They stand in one file.
