# ADR-0043 — A supervisor of its own keeps the live feed running

- Status: **Proposed.** It is built, and nobody is bound to it. No person has reviewed it.
- Date: 2027-01-01. Written by an AI agent. It adds to ADR-0007 (the bus) and ADR-0014 (one plain image), and changes neither.

## Context

The live feed came back after a lost connection and could go on after a restart, but nothing started it again. A state file older than a day stopped it until a person came. It never went back to its first server. On 1 January 2027 a measurement of another program stopped by its own rule when the disk ran low for a moment, and stayed down for 35 minutes until somebody looked.

## Decision

1. **A small parent process starts the feed and watches its state file.** systemd or Docker alone could start it again, but they see only whether a process exists. They do not see a feed that hangs, they cannot tell a full disk from a fault, and a restart limit of theirs ends in silence.
2. **Causes that pass are waited for without a limit,** and only faults without a name count towards giving up.
3. **Old is not refused any more.** A state file older than a day makes the feed listen from now on, and the file says which time is lost. Under the supervisor the same holds for a damaged file, which is put aside and not deleted, and after an hour for one from the future. A file that is foreign or for other stations is still refused.
4. **A better server is tried on a second connection,** beside the one in use, and has to prove itself for ten minutes.
5. **No fresh sign of life means "not alive".** Nothing has to be written for bad news to be seen.
6. **A record that cannot be read is left out, said and counted,** and no longer ends the program.

The state file keeps its version: the table of holes is added to older files, and an older serac can read a newer file.

## Consequences

- One more process, of about the size of a Python program.
- A hole can be made by a clock that is wrong by more than a day. Then up to what was missed in the restart is not asked for. The hole says so.
- The bus still carries no signs of life, so its readers have to ask `serac stream feed-status` (gap 276). Since later that day it does: ADR-0044.
- The numbers are guesses (gap 275), and nothing was tried at a real server, on Linux, or as an installed service (gap 274).

Design and trial: `docs/UNATTENDED_FEED.md`.
