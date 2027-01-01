"""In-process message bus for tests and deterministic replay.

Every `publish` round-trips the envelope through `serac.domain.codec` (encode then decode),
so the in-memory bus rejects exactly what the Redis bus would and consumers receive fresh
objects, never the producer's instance.

Not thread-safe: `Pipeline.drain` runs all stages in one thread by design. Use
`RedisStreamsBus` for anything concurrent.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel

from serac.domain import codec
from serac.domain.envelope import Envelope
from serac.ports.bus import BusError, DeadLetter, MessageBus, PendingEntry, Received, Stored


@dataclass
class _Delivery:
    consumer: str
    count: int
    at: float  # time.monotonic() of the last delivery


@dataclass
class _Group:
    cursor: int = 0  # index into the topic log of the next undelivered message
    pending: dict[str, _Delivery] = field(default_factory=dict)  # by message id, in log order


class InMemoryBus(MessageBus):
    """Append-only per-topic logs with consumer-group cursors."""

    def __init__(self) -> None:
        self._logs: dict[str, list[tuple[str, bytes]]] = {}
        self._groups: dict[tuple[str, str], _Group] = {}
        self._dead: dict[str, list[DeadLetter]] = {}
        self._closed = False

    def _group(self, topic: str, group: str) -> _Group:
        state = self._groups.get((topic, group))
        if state is None:
            raise BusError(f"consumer group {group!r} does not exist on {topic!r}")
        return state

    def _check_open(self) -> None:
        if self._closed:
            raise BusError("bus is closed")

    def publish(self, envelope: Envelope[BaseModel]) -> str:
        self._check_open()
        raw = codec.encode(envelope)
        codec.decode(raw)  # fail here, not at the consumer
        log = self._logs.setdefault(envelope.topic, [])
        message_id = f"{len(log) + 1}-0"
        log.append((message_id, raw))
        return message_id

    def ensure_group(self, topic: str, group: str) -> None:
        self._check_open()
        self._logs.setdefault(topic, [])
        self._groups.setdefault((topic, group), _Group())

    def read(
        self, topic: str, group: str, consumer: str, *, count: int = 10, block_ms: int = 0
    ) -> list[Received]:
        self._check_open()
        if count < 1:
            raise BusError("count must be positive")
        state = self._group(topic, group)
        log = self._logs.get(topic, [])
        out: list[Received] = []
        while state.cursor < len(log) and len(out) < count:
            message_id, raw = log[state.cursor]
            state.cursor += 1
            state.pending[message_id] = _Delivery(consumer, 1, time.monotonic())
            out.append(
                Received(
                    message_id=message_id,
                    topic=topic,
                    envelope=codec.decode(raw),
                )
            )
        return out

    def ack(self, topic: str, group: str, message_ids: Sequence[str]) -> int:
        self._check_open()
        state = self._group(topic, group)
        acked = 0
        for message_id in message_ids:
            if state.pending.pop(message_id, None) is not None:
                acked += 1
        return acked

    def pending(self, topic: str, group: str) -> int:
        self._check_open()
        return len(self._group(topic, group).pending)

    def pending_entries(
        self,
        topic: str,
        group: str,
        *,
        consumer: str | None = None,
        min_idle_ms: int = 0,
        count: int = 100,
    ) -> list[PendingEntry]:
        self._check_open()
        now = time.monotonic()
        entries = [
            PendingEntry(message_id, d.consumer, d.count, int((now - d.at) * 1000))
            for message_id, d in self._group(topic, group).pending.items()
            if consumer is None or d.consumer == consumer
        ]
        return [e for e in entries if e.idle_ms >= min_idle_ms][:count]

    def _raw(self, topic: str, message_id: str) -> bytes:
        return next(raw for i, raw in self._logs[topic] if i == message_id)

    def claim(
        self, topic: str, group: str, consumer: str, message_id: str, *, min_idle_ms: int = 0
    ) -> Received | None:
        self._check_open()
        delivery = self._group(topic, group).pending.get(message_id)
        now = time.monotonic()
        if delivery is None or (now - delivery.at) * 1000 < min_idle_ms:
            return None
        delivery.consumer, delivery.count, delivery.at = consumer, delivery.count + 1, now
        return Received(
            message_id=message_id,
            topic=topic,
            envelope=codec.decode(self._raw(topic, message_id)),
            delivery_count=delivery.count,
        )

    def trimmed_unread(self, topic: str, group: str) -> int | None:
        self._check_open()
        self._group(topic, group)
        return 0  # this log is never trimmed

    def read_after(self, topic: str, message_id: str | None, *, count: int = 1000) -> list[Stored]:
        self._check_open()
        after = 0 if message_id is None else int(message_id.partition("-")[0])
        # Messages are numbered by their place in the log.
        return [
            Stored(i, codec.decode(raw)) for i, raw in self._logs.get(topic, [])[after:][:count]
        ]

    def last_delivered(self, topic: str, group: str) -> str | None:
        self._check_open()
        state = self._groups.get((topic, group))
        if state is None or not state.cursor:
            return None
        return self._logs[topic][state.cursor - 1][0]

    def read_tail(self, topic: str, *, count: int, until: str | None = None) -> list[Stored]:
        self._check_open()
        log = self._logs.get(topic, [])
        if until is not None:
            log = log[: int(until.partition("-")[0])]
        return [Stored(i, codec.decode(raw)) for i, raw in log[-count:]]

    def unfinished(self, topic: str, group: str) -> int | None:
        self._check_open()
        state = self._groups.get((topic, group))
        if state is None:
            return None
        return len(self._logs.get(topic, [])) - state.cursor + len(state.pending)

    def missing(self, topic: str, message_ids: Sequence[str]) -> list[str]:
        self._check_open()
        held = {i for i, _ in self._logs.get(topic, [])}
        return [i for i in message_ids if i not in held]  # this log is never trimmed

    def dead_letter(self, topic: str, group: str, message_id: str, *, reason: str) -> None:
        self._check_open()
        if message_id not in self._group(topic, group).pending:
            return
        self._dead.setdefault(topic, []).append(
            DeadLetter(message_id, topic, group, reason, self._raw(topic, message_id))
        )
        self.ack(topic, group, [message_id])

    def dead_letters(self, topic: str, *, count: int = 100) -> list[DeadLetter]:
        self._check_open()
        return self._dead.get(topic, [])[:count]

    def close(self) -> None:
        self._closed = True

    # --- test helpers -------------------------------------------------------------------

    def log(self, topic: str) -> list[Envelope[BaseModel]]:
        """Every envelope ever published on `topic`, decoded, in order."""
        return [codec.decode(raw) for _, raw in self._logs.get(topic, [])]

    def topics(self) -> list[str]:
        return sorted(self._logs)

    def reset(self) -> None:
        """Drop all logs and groups; the bus stays open."""
        self._logs.clear()
        self._groups.clear()
        self._dead.clear()
