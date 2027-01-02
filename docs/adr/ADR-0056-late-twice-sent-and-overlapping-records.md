# ADR-0056 — Records that come late, twice, overlapping or with a drifting clock

- Status: **Proposed.** It is built, and nobody is bound to it. No person has reviewed it.
- Date: 2027-01-01. Written by AI agents. It changes point 2 of ADR-0053 and closes part of gap 316.
- **The detector is still a stub.** Nothing here makes it detect anything. Its rule, its bands, its threshold and its cooldown are unchanged.

## Context

The stub kept one unbroken buffer of each stream. A record that did not fit on the end emptied it, and with it the time the stream had last fired. Real feeds send late records: in 3.8 hours of live reception one stream sent 8 records older than one before (`reports/live_reception/summary.json`). A second alert for one event could follow, or a detection could be lost.

## Decision

1. **When a stream has fired is kept apart from its samples,** and no record makes it forget that. A window that ends within the cooldown of a detection, before or after it, does not fire. A new run of the stage reads these times from the detections on the bus.
2. **A record is put where its time says.** Samples are kept in runs, each without a hole. The rule is applied to every window that the record changed, also to later ones that it completed.
3. **For the same time, the record that came last is believed.**
4. **What is on the bus is not said again.** Before a detection is written, the bus is asked for one of the same stream within the cooldown. So two copies of the stage that run at once do not both speak, unless they write at the same instant.
5. **The sign of life claims what the stage holds.** A copy or a late record that the stage put in its place breaks nothing. A record that fits on nothing and is not the newest makes the claim empty until the next record.

## Case by case

| Case | What the stage does | Why, and whether it is a guess |
|---|---|---|
| Exact copy | Nothing; counted | Nothing new |
| Part overlap, equal samples | Takes only the new part; no hole | Nothing is contradicted |
| Part overlap, other samples | The record that came last is believed; counted | **A guess.** "First wins" would throw away all true signal that follows a clock that had jumped ahead |
| Late record that fills a hole | The two sides join | So that nothing is lost that a reader in order would see |
| Late record older than all that is held | A run of its own, looked at once it has 60 s | A backfill is looked at. **It can give a late detection, and so a late alert.** A guess that this is better than silence |
| Gap | A new run; what fired is remembered | As before, except the forgetting |
| Clock drifts by up to 1.5 samples from one record to the next | Follows on | The tolerance of before, unchanged |
| Drifts by more, running slow | The later record is believed for the shared samples; no hole | Follows from point 3 |
| Drifts by more, running fast | A hole each time; the stub never looks; the chain says blind | It cannot be told from lost samples |
| Record from the future | A run of its own; the sign claims nothing by it | The stage keeps no clock |
| Changed sampling rate | Held apart by rate; a hole | Samples of two rates are not joined |

## What is held, all guesses

600 s behind the newest sample of each run; 1,800 s and 64 runs of one stream; 4 sampling rates. A record later than about 480 s finds no longer all around it. A new run of the stage reads back 1,920 s of each stream (before: 420 s).

## Consequences

- On made-up feeds without such records the detections, alerts, ratios and signs of life are the same, byte for byte, as before (120 feeds, compared by an AI agent with a program that is not in the repository). The replays of the two real fixtures differ only in the run's own numbers and clock times.
- Where a station's clock is off by less than the tolerance, the times in a detection are now those of its records. Before they were counted from where the buffer had begun.
- **The counts of odd records are not in the sign of life.** The stage keeps them (`repeated`, `late`, `replaced`, `gap_resets`, `dropped_s`) and logs the first of each kind and then each hundredth. To show them, `sign-of-life` would need a field, such as `records_repeated`, `records_late` and `records_replaced` on each of its `streams`. A contract is not changed here.
- The description of `unbroken_since_utc` in that contract says it is null if the last record did not fit on. A late record that the stage could put in its place counts here as fitting. The wording was not changed.
- What was tried is made-up signal on made-up buses. No real station, server or Redis took part (gap 328).
