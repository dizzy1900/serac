# ADR-0049 — A stage that is started again takes up what was in hand, once

- Status: **Proposed.** It is built, and nobody is bound to it. No person has reviewed it.
- Date: 2027-01-01. Written by an AI agent. It adds to ADR-0007 (the bus) and ADR-0043 (the supervisor).
- Later that day [ADR-0053](ADR-0053-what-a-new-run-knows-and-a-trial-that-goes-on.md) changed what a new run reads back (point 2) and where published outputs are looked for (point 3).

## Context

Nothing started the detector stage or the alert stage again (gap 285). Starting them again is not enough. A message is acknowledged after its outputs are published, so one that was in hand comes again:

- A new detector began with empty buffers. It needs 60 seconds of a stream before it looks at it, so the record in hand gave nothing where the old run would have given a detection. **That detection was lost.**
- A new alert stage that had published its message and not yet acknowledged the detection published it again, with the same identifier. ADR-0007 allowed that. **It was one alert sent twice.**

## Decision

1. **The same supervisor starts a stage again** (`serac stream supervise-stage`), with the same pauses and the same end. A stage says that it lives by writing a byte into a pipe from the loop that does its work. That needs neither the disk, nor the bus, nor a clock, and a stage that hangs is silent. The supervisor waits for a bus that is gone without counting it.
2. **A new run of the detector fills its buffers again from the bus** before its first message: from the newest 50,000 records that an earlier run finished, over all streams together, without those that were given up. When it last fired it takes from what was published. The rule by which it decides is untouched.
3. **A message that is delivered again publishes only what is not there yet.** The runner looks among the newest 1,000 messages of the topic for outputs whose `causation_id` is that message. The alert stage also writes no second message with the identifier of a detection that has one.
4. **A stage that may not write waits and says so.** If the bus takes signs of life and refuses an output, the stage tries again every second and calls itself in trouble. Else each new start would count as a delivery, and after five the message would be given up.

## Consequences

- With one consumer of a name, which the supervisor's lock sees to, each detection gets one alert, also when a stage is killed at any step. Tried with made-up signal on a made-up bus. It does not hold if the bus loses messages, or if a stream has no record among the 50,000 that are read back (gap 301).
- Whoever reads the alerts topic still has to know an alert by its identifier: a bus may give a reader a message twice (gap 277).
- The trained detector has no such memory, and `supervise-stage` does not offer it (gap 301).
- A message that a stage dies on five times is given up, as before. It is counted, and the chain says that one was lost.
