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
  name therefore belongs to one live process per group.
- Dead letters (same amendment): a message delivered 5 times without acknowledgement, or
  trimmed by `MAXLEN` while pending, goes to `<topic>.dead` with its reason (`dead_letter`,
  `dead_letters`). Both limits are assumptions, not measured figures. Nothing consumes that
  stream automatically: the CLI reports the count and an operator has to look.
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
  The CAP stage derives the CAP `identifier` from the detection or forecast (and the replay run,
  if any), not from the send time, so both copies carry the same one and a consumer can
  de-duplicate on it. Their `sent` times still differ, and the CAP stage does not suppress the
  second copy itself.
- Live Redis behaviour (blocking reads, XCLAIM recovery, dead-lettering) is **unverified** on the
  dev machine; `RELEASE_STATUS.md` records `tested-online: no` until `make smoke-online`
  runs against `infra/docker/compose.yaml`.
- Synchronous by design: stage code stays simple and replay stays deterministic.
