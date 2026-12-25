# ADR-0007: Redis Streams behind a synchronous `MessageBus` port with a JSON envelope

Date: 2026-09-03

## Status

Accepted

## Context

The real-time lane is a chain of stages connected by topics `serac.waveforms`,
`serac.detections`, `serac.alerts`. The brief fixes Redis Streams for development and asks
for a port so NATS or Kafka can replace it later. The dev machine has no Redis.

## Decision

- Port `src/serac/ports/bus.py`: synchronous `MessageBus` with `publish`, `ensure_group`,
  `read` (consumer groups), `ack`, `pending`, `close`.
- Recovery (amended 2026-12-24): `read` never returns a message twice, so until this
  amendment nothing read a pending entry back and a crashed stage lost its batch. The port now
  has `pending_entries` and `claim`, and every `StageRunner.step` starts by taking back what its
  own consumer name left pending, plus what other consumers have held idle for 60 s. A consumer
  name therefore belongs to one live process per group. `serac stream run detector` and `cap`
  take it as `--consumer` (default `c0`): a second process on the same bus needs its own name.
  Nothing detects two live processes that share one.
- Dead letters (same amendment): a message delivered 5 times without acknowledgement, or
  trimmed by `MAXLEN` while pending, goes to `<topic>.dead` with its reason (`dead_letter`,
  `dead_letters`). Both limits are assumptions, not measured figures. Nothing consumes that
  stream automatically: the CLI reports the count, exits 1 and an operator has to look.
- Failures wait one by one (same amendment, revised the same day after review): each failed message
  has its own backoff (1, 2, 4, 8 s) and the stage keeps reading meanwhile. A single shared pause
  let two channels that never decode delay every other station. A message the stage knows it can
  never process (`UnusableMessageError`, or an envelope the codec rejects) is dead-lettered at
  once. That includes a payload of a type the stage does not take, an alert that fails the CAP
  schema and a forecast the generator refuses, except when the refusal is that a clock runs ahead,
  which waiting can cure. The dead-letter reason ends with the last error the process saw. A
  process that restarted has not seen it, and the reason then says to look in the earlier log.
- Messages trimmed by `MAXLEN` before a group read them never appear as pending, so nothing used to
  report them. `trimmed_unread` counts them from Redis's own stream counters, the runner logs each
  increase as an error, and `serac stream run` exits 1. They cannot be recovered. A server that
  does not report those counters gives no count, which the port returns as `None`. Each loss is
  reported once per process: a stage looks on every step and an emptied stream stays empty, so the
  count used to grow without end. If more is lost before the counters settle, the count can be too
  high. It is not meant to be too low.
- Wire format: a JSON `Envelope` (`message_id, topic, schema_name, schema_version,
  producer, produced_at_utc, stream_time_utc, causation_id, replay_run_id, payload`), bytes
  base64-encoded, payload validated by schema name through a codec registry that rejects
  major-version mismatches.
- Adapters: `InMemoryBus` (round-trips through the codec on publish; deterministic
  single-thread `Pipeline.drain` for tests and replay) and `RedisStreamsBus`
  (XADD / XREADGROUP / XACK / XPENDING / XCLAIM).
- `RedisStreamsBus` is unit-tested against `fakeredis` so the offline suite covers it. The
  live-server test carries the `redis` marker and is skipped without a reachable
  `SERAC_REDIS_URL`.

## Consequences

- Swapping the broker means one new adapter and no change to stages.
- Delivery is at-least-once, so a stage may see a message twice and may publish twice.
  The CAP stage takes `sent` from the input envelope's `produced_at_utc`, so both copies are the
  same message byte for byte and a consumer can de-duplicate on the `identifier`. The stage does
  not suppress the second copy itself. What follows about forecasts is not in use yet, because
  `CascadeForecast` is not registered with the codec and cannot be published. A forecast handled more than 30 s after it was produced
  (`REPEATABLE_FOR`, an assumption), or after its last arrival window lapsed, is timed from the clock
  instead and gets a new identifier, because its content differs. Until 2026-12-24 that limit was
  5 min, and a forecast that had queued for most of it stated a lead time minutes too long; now the
  error is at most 30 s. The price is that a forecast another consumer takes over after 60 s goes out
  a second time as a separate `Alert`, not an `Update`, if the first copy had already gone out. An input id that needs characters replaced also carries a hash of
  the original, so two different ids cannot collide.
- Live Redis behaviour (blocking reads, XCLAIM recovery, dead-lettering) is **unverified** on the
  dev machine; `RELEASE_STATUS.md` records `tested-online: no` until `make smoke-online`
  runs against `infra/docker/compose.yaml`.
- Synchronous by design: stage code stays simple and replay stays deterministic.
