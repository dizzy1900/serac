# ADR-0053 — What a new run knows, a record that comes twice, and a trial that goes on

- Status: **Proposed.** It is built, and nobody is bound to it. No person has reviewed it.
- Date: 2027-01-01. Written by an AI agent. It changes point 2 and point 3 of ADR-0049.
- Later [ADR-0056](ADR-0056-late-twice-sent-and-overlapping-records.md) changed how a record that does not fit on is treated (point 2), and how far a new run reads back.

## Context

A new run of the detector stage read the newest 50,000 records of all streams together, so a burst of late records of one station could push another out. A record that was on the bus twice did not fit on, so the buffer was emptied, and a long one fired a second time. What a stage had published was looked for among the newest 1,000 messages. And if the program of the trial died, nothing was recorded.

## Decision

1. **A new run reads all that the bus holds, and keeps of each stream** the newest records that together span the buffer and the longer of buffer and cooldown (420 s by default). The only limit left is what the bus has trimmed.
2. **A record that the buffer holds is not taken again.** It is known by its start, length, rate, digest and replay. One that the buffer no longer holds is taken as any late record, because it may join the two sides of a filled hole. The rule by which the detector fires is untouched.
3. **A detection that is on the bus is not published again,** also when an older copy of its record fires once more. An alert already was not. Both stages look through all that the topic holds.
4. **The trial can go on after its program died** (`--resume`): what it judges is added to files as it is read, each line with its number on the bus. **Such a trial is not passed** (rule 10 of `docs/CHAIN_TRIAL.md`), because the chain stopped with it and was started again by nobody's rule.

## Consequences

- Reading a full topic of 100,000 records took 4.7 s on the bus in memory, on a loaded computer. With a real Redis it was not measured.
- The sign of life of the detector claims no more than the detector's own buffer holds since its last hole. Before, a station whose clock drifted could be called unbroken while the buffer had just been emptied.
- The first version of point 2 skipped a copy for ever. A second agent showed that this lost a detection that `main` would have made.
- A later review ran 1,200 made-up sequences with late, repeated and missing records through a detector that was started again at random moments and through one that never was. Three differed: a copy can fire again without a new detection being sent, and a new run did not know that it had. After two mends 3,600 sequences gave the same detections. Each fault has a test.
- A record that overlaps another without being the same one is still taken as a hole, as before.
- A stream whose records the bus has trimmed starts with an empty buffer. The chain then calls it blind until a minute of it has come.
- Resuming a trial starts the feed again, which asks its servers for what it missed.
