"""Redis Streams implementation of the message bus.

One stream per topic; each entry holds the codec bytes under the `envelope` field. Consumer
groups map one-to-one onto Redis consumer groups (created with `MKSTREAM` from id `0` so a
group created after publishing still sees the backlog, which replay relies on). Streams are
capped with `XADD MAXLEN ~ maxlen` so a long-running feed cannot grow without bound.

`read` uses `XREADGROUP ... >`, which never returns an entry twice, so recovery is explicit:
`pending_entries` (XPENDING, extended form) lists what a dead consumer left behind and `claim`
(XCLAIM) redelivers it. Messages the lane gives up on are copied to `<topic>.dead`, uncapped,
before they are acknowledged: a crash between the two leaves a duplicate, never a gap.

Tested offline against `fakeredis`; a live server test is `redis`-marked and skipped here.
The redis-py client annotates every command as `ResponseT = Awaitable[Any] | Any` because the
same signatures serve the async client. `_sync` is the single place that narrows those values
for the synchronous client; nothing else in this module casts or ignores.
"""

from __future__ import annotations

from collections.abc import Awaitable, Sequence
from typing import Any, Self

import redis
from pydantic import BaseModel

from serac.domain import codec, topics
from serac.domain.envelope import Envelope
from serac.ports.bus import (
    BusError,
    DeadLetter,
    EntryTrimmedError,
    MalformedEntryError,
    MessageBus,
    PendingEntry,
    Received,
    Stored,
)

ENVELOPE_FIELD = b"envelope"
DEAD_LETTER_SUFFIX = ".dead"
SIGNS_KEPT = 1000
"""Signs of life on the bus: about an hour of them. They are only worth reading while fresh."""
ASKED_AT_ONCE = 500


def _sync(value: Any) -> Any:
    """Narrow redis-py's `ResponseT` for the synchronous client.

    The sync `redis.Redis` never returns an awaitable; if one appears the client was
    misconfigured, and we fail loudly rather than return a coroutine to the caller.
    """
    if isinstance(value, Awaitable):
        raise BusError("received an awaitable from the synchronous Redis client")
    return value


def _as_str(value: Any) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def _id_key(message_id: Any) -> tuple[int, int]:
    """A stream id, `<ms>-<seq>`, in the order Redis keeps it."""
    ms, _, sequence = _as_str(message_id).partition("-")
    return int(ms), int(sequence or 0)


def _is_missing_group(exc: redis.ResponseError) -> bool:
    """Redis says `NOGROUP ...`; fakeredis says the XGROUP key must exist. Same meaning."""
    text = str(exc)
    return "NOGROUP" in text or "requires the key to exist" in text


class RedisStreamsBus(MessageBus):
    """`MessageBus` over Redis Streams (XADD / XGROUP / XREADGROUP / XACK / XPENDING / XCLAIM)."""

    def __init__(self, client: redis.Redis, *, maxlen: int = 100_000) -> None:
        if maxlen < 1:
            raise BusError("maxlen must be positive")
        self._client = client
        self._maxlen = maxlen
        self._gaps: dict[tuple[str, str], tuple[tuple[int, int], int]] = {}
        """Per topic and group: the last id delivered when we looked, and the gap reported then."""

    @classmethod
    def from_url(cls, url: str, *, maxlen: int = 100_000, timeout_s: float | None = None) -> Self:
        """Connect with `redis.Redis.from_url`; the URL is `SERAC_REDIS_URL` in settings. With
        `timeout_s` a server that takes the connection and does not answer is an error."""
        client = redis.Redis.from_url(
            url, socket_timeout=timeout_s, socket_connect_timeout=timeout_s
        )
        return cls(client, maxlen=maxlen)

    def _kept(self, topic: str) -> int:
        """How many messages a topic keeps at least."""
        return min(self._maxlen, SIGNS_KEPT) if topic == topics.LIFE else self._maxlen

    def publish(self, envelope: Envelope[BaseModel]) -> str:
        raw = codec.encode(envelope)
        try:
            message_id = _sync(
                self._client.xadd(
                    envelope.topic,
                    {ENVELOPE_FIELD: raw},
                    maxlen=self._kept(envelope.topic),
                    approximate=True,
                )
            )
        except redis.RedisError as exc:
            raise BusError(f"XADD {envelope.topic} failed: {exc}") from exc
        return _as_str(message_id)

    def ensure_group(self, topic: str, group: str) -> None:
        try:
            _sync(self._client.xgroup_create(topic, group, id="0", mkstream=True))
        except redis.ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise BusError(f"XGROUP CREATE {topic} {group} failed: {exc}") from exc
        except redis.RedisError as exc:
            raise BusError(f"XGROUP CREATE {topic} {group} failed: {exc}") from exc

    def read(
        self, topic: str, group: str, consumer: str, *, count: int = 10, block_ms: int = 0
    ) -> list[Received]:
        if count < 1:
            raise BusError("count must be positive")
        try:
            response = _sync(
                self._client.xreadgroup(
                    group,
                    consumer,
                    {topic: ">"},
                    count=count,
                    block=block_ms if block_ms > 0 else None,
                )
            )
        except redis.ResponseError as exc:
            if _is_missing_group(exc):
                raise BusError(f"consumer group {group!r} does not exist on {topic!r}") from exc
            raise BusError(f"XREADGROUP {topic} {group} failed: {exc}") from exc
        except redis.RedisError as exc:
            raise BusError(f"XREADGROUP {topic} {group} failed: {exc}") from exc
        out: list[Received] = []
        for _stream, entries in response or []:
            for message_id, fields in entries:
                out.append(self._received(topic, _as_str(message_id), fields, delivery_count=1))
        return out

    @staticmethod
    def _received(topic: str, message_id: str, fields: Any, *, delivery_count: int) -> Received:
        raw = fields.get(ENVELOPE_FIELD)
        if not isinstance(raw, bytes):
            raise MalformedEntryError(f"stream entry {message_id} has no envelope field")
        return Received(
            message_id=message_id,
            topic=topic,
            envelope=codec.decode(raw),
            delivery_count=delivery_count,
        )

    def ack(self, topic: str, group: str, message_ids: Sequence[str]) -> int:
        if not message_ids:
            return 0
        try:
            acked = _sync(self._client.xack(topic, group, *message_ids))
        except redis.RedisError as exc:
            raise BusError(f"XACK {topic} {group} failed: {exc}") from exc
        return int(acked)

    def pending(self, topic: str, group: str) -> int:
        try:
            summary = _sync(self._client.xpending(topic, group))
        except redis.ResponseError as exc:
            if _is_missing_group(exc):
                raise BusError(f"consumer group {group!r} does not exist on {topic!r}") from exc
            raise BusError(f"XPENDING {topic} {group} failed: {exc}") from exc
        except redis.RedisError as exc:
            raise BusError(f"XPENDING {topic} {group} failed: {exc}") from exc
        if isinstance(summary, dict):
            return int(summary.get("pending", 0))
        return int(summary[0]) if summary else 0

    def pending_entries(
        self,
        topic: str,
        group: str,
        *,
        consumer: str | None = None,
        min_idle_ms: int = 0,
        count: int = 100,
    ) -> list[PendingEntry]:
        try:
            rows = _sync(
                self._client.xpending_range(
                    topic,
                    group,
                    min="-",
                    max="+",
                    count=count,
                    consumername=consumer,
                    idle=min_idle_ms if min_idle_ms > 0 else None,
                )
            )
        except redis.ResponseError as exc:
            if _is_missing_group(exc):
                raise BusError(f"consumer group {group!r} does not exist on {topic!r}") from exc
            raise BusError(f"XPENDING {topic} {group} failed: {exc}") from exc
        except redis.RedisError as exc:
            raise BusError(f"XPENDING {topic} {group} failed: {exc}") from exc
        return [
            PendingEntry(
                message_id=_as_str(row["message_id"]),
                consumer=_as_str(row["consumer"]),
                delivery_count=int(row["times_delivered"]),
                idle_ms=int(row["time_since_delivered"]),
            )
            for row in rows
        ]

    def _fields(self, topic: str, message_id: str) -> Any | None:
        """The stored fields of one entry, or None when MAXLEN has trimmed it away."""
        try:
            rows = _sync(self._client.xrange(topic, min=message_id, max=message_id, count=1))
        except redis.RedisError as exc:
            raise BusError(f"XRANGE {topic} {message_id} failed: {exc}") from exc
        return rows[0][1] if rows else None

    def _pending_entry(self, topic: str, group: str, message_id: str) -> Any | None:
        try:
            rows = _sync(
                self._client.xpending_range(topic, group, min=message_id, max=message_id, count=1)
            )
        except redis.RedisError as exc:
            raise BusError(f"XPENDING {topic} {group} failed: {exc}") from exc
        return rows[0] if rows else None

    def claim(
        self, topic: str, group: str, consumer: str, message_id: str, *, min_idle_ms: int = 0
    ) -> Received | None:
        if self._fields(topic, message_id) is None:
            # XCLAIM on Redis 7 deletes a pending id whose entry is gone and says nothing.
            if self._pending_entry(topic, group, message_id) is None:
                return None
            reason = "trimmed from the stream before it was handled"
            self.dead_letter(topic, group, message_id, reason=reason)
            raise EntryTrimmedError(f"{message_id} on {topic}: {reason}")
        try:
            claimed = _sync(self._client.xclaim(topic, group, consumer, min_idle_ms, [message_id]))
        except redis.RedisError as exc:
            raise BusError(f"XCLAIM {topic} {group} failed: {exc}") from exc
        if not claimed or claimed[0][1] is None:
            return None
        entry = self._pending_entry(topic, group, message_id)
        return self._received(
            topic,
            message_id,
            claimed[0][1],
            delivery_count=int(entry["times_delivered"]) if entry is not None else 1,
        )

    def trimmed_unread(self, topic: str, group: str) -> int | None:
        """From XINFO: entries ever added, less those still held, less those the group has read.

        That gap stays open until the group reads on, so what was reported of it before is taken
        off. Needs the counters Redis 7 added; an older server gives None.
        """
        try:
            stream = _sync(self._client.xinfo_stream(topic))
            groups = _sync(self._client.xinfo_groups(topic))
        except redis.RedisError as exc:
            raise BusError(f"XINFO {topic} failed: {exc}") from exc
        info = next((g for g in groups if _as_str(g["name"]) == group), None)
        if info is None:
            raise BusError(f"consumer group {group!r} does not exist on {topic!r}")
        added, read = stream.get("entries-added"), info.get("entries-read")
        delivered = _id_key(info["last-delivered-id"])
        if read is None and delivered == (0, 0):
            read = 0  # Redis reports nothing for a group that has never read
        if added is None or read is None:
            return None
        key = (topic, group)
        if delivered == _id_key(stream["last-generated-id"] or "0-0"):  # as in `unfinished`
            # Everything was read. Whatever the counters still differ by was reported on the way.
            self._gaps[key] = (delivered, max(0, int(added) - int(read)))
            return 0
        oldest = stream.get("first-entry")
        if oldest and _id_key(oldest[0]) <= delivered:
            return 0  # the group is already past the oldest entry held, so the gap is behind it
        gap = max(0, int(added) - int(stream["length"]) - int(read))
        seen_at, reported = self._gaps.get(key, (delivered, 0))
        self._gaps[key] = (delivered, gap)
        # If the group has read on since, this is another gap. Counters that never settled can then
        # make it look too large; it is never too small.
        return max(0, gap - reported) if seen_at == delivered else gap

    def read_after(self, topic: str, message_id: str | None, *, count: int = 1000) -> list[Stored]:
        start = "-" if message_id is None else f"({message_id}"
        try:
            rows = _sync(self._client.xrange(topic, min=start, count=count))
        except redis.RedisError as exc:
            raise BusError(f"XRANGE {topic} failed: {exc}") from exc
        return self._stored(topic, rows)

    def _stored(self, topic: str, rows: Any) -> list[Stored]:
        out: list[Stored] = []
        for stored_id, fields in rows:
            name = _as_str(stored_id)
            try:
                received = self._received(topic, name, fields, delivery_count=1)
            except (MalformedEntryError, codec.CodecError) as exc:
                out.append(Stored(name, None, str(exc)))
            else:
                out.append(Stored(name, received.envelope))
        return out

    def last_delivered(self, topic: str, group: str) -> str | None:
        if self._tail(topic) is None:
            return None
        try:
            groups = _sync(self._client.xinfo_groups(topic))
        except redis.RedisError as exc:
            raise BusError(f"XINFO {topic} failed: {exc}") from exc
        info = next((g for g in groups if _as_str(g["name"]) == group), None)
        if info is None or _id_key(info["last-delivered-id"]) == (0, 0):
            return None
        return _as_str(info["last-delivered-id"])

    def read_tail(self, topic: str, *, count: int, until: str | None = None) -> list[Stored]:
        try:
            rows = _sync(self._client.xrevrange(topic, max=until or "+", count=count))
        except redis.RedisError as exc:
            raise BusError(f"XREVRANGE {topic} failed: {exc}") from exc
        return self._stored(topic, list(reversed(rows)))

    def _tail(self, topic: str) -> Any | None:
        """XINFO of a topic, or None if it does not exist."""
        try:
            if not _sync(self._client.exists(topic)):
                return None
            return _sync(self._client.xinfo_stream(topic))
        except redis.RedisError as exc:
            raise BusError(f"XINFO {topic} failed: {exc}") from exc

    def unfinished(self, topic: str, group: str) -> int | None:
        stream = self._tail(topic)
        if stream is None:
            return None
        try:
            groups = _sync(self._client.xinfo_groups(topic))
        except redis.RedisError as exc:
            raise BusError(f"XINFO {topic} failed: {exc}") from exc
        info = next((g for g in groups if _as_str(g["name"]) == group), None)
        if info is None:
            return None
        newest = stream["last-generated-id"] or "0-0"  # fakeredis has none for an empty topic
        behind = _id_key(info["last-delivered-id"]) < _id_key(newest)
        return int(info["pending"]) + int(behind)

    def missing(self, topic: str, message_ids: Sequence[str]) -> list[str]:
        """A message older than the oldest one held was trimmed only if the topic is full. After a
        crash that emptied it, the topic is short, and everything older is lost."""
        if not message_ids:
            return []
        stream = self._tail(topic)
        if stream is None:
            return list(message_ids)
        oldest = stream.get("first-entry")
        full = int(stream["length"]) >= self._kept(topic) and oldest
        found: list[Any] = []
        try:
            for start in range(0, len(message_ids), ASKED_AT_ONCE):
                pipe = self._client.pipeline(transaction=False)
                for message_id in message_ids[start : start + ASKED_AT_ONCE]:
                    pipe.xrange(topic, min=message_id, max=message_id, count=1)
                found += _sync(pipe.execute())
        except redis.RedisError as exc:
            raise BusError(f"XRANGE {topic} failed: {exc}") from exc
        return [
            message_id
            for message_id, rows in zip(message_ids, found, strict=True)
            if not rows and not (full and oldest and _id_key(message_id) < _id_key(oldest[0]))
        ]

    def dead_letter(self, topic: str, group: str, message_id: str, *, reason: str) -> None:
        if self._pending_entry(topic, group, message_id) is None:
            return
        fields = self._fields(topic, message_id)
        record: dict[Any, Any] = {b"message_id": message_id, b"group": group, b"reason": reason}
        if fields is not None:
            # An entry with no envelope field is kept as whatever it did hold.
            record[ENVELOPE_FIELD] = fields.get(ENVELOPE_FIELD, repr(fields).encode("utf-8"))
        try:
            _sync(self._client.xadd(topic + DEAD_LETTER_SUFFIX, record))
        except redis.RedisError as exc:
            raise BusError(f"XADD {topic}{DEAD_LETTER_SUFFIX} failed: {exc}") from exc
        self.ack(topic, group, [message_id])

    def dead_letters(self, topic: str, *, count: int = 100) -> list[DeadLetter]:
        try:
            rows = _sync(self._client.xrange(topic + DEAD_LETTER_SUFFIX, count=count))
        except redis.RedisError as exc:
            raise BusError(f"XRANGE {topic}{DEAD_LETTER_SUFFIX} failed: {exc}") from exc
        return [
            DeadLetter(
                message_id=_as_str(fields[b"message_id"]),
                topic=topic,
                group=_as_str(fields[b"group"]),
                reason=_as_str(fields[b"reason"]),
                raw=fields.get(ENVELOPE_FIELD),
            )
            for _id, fields in rows
        ]

    def close(self) -> None:
        self._client.close()
