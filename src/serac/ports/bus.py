"""Message-bus port.

A synchronous, consumer-group style bus modelled on Redis Streams: messages are appended to a
topic, consumer groups track their own cursor, and a delivery stays *pending* until the
consumer acknowledges it. `read` only ever returns messages nobody in the group has seen, so a
consumer that died holding a batch must have it recovered through `pending_entries` and `claim`;
a message that keeps failing is set aside with `dead_letter`.

Adapters: `serac.adapters.bus.in_memory.InMemoryBus` (tests,
deterministic replay) and `serac.adapters.bus.redis_streams.RedisStreamsBus` (dev/prod).

Every payload crosses the bus through `serac.domain.codec`, so an adapter never sees an
unvalidated envelope and an unknown schema name is rejected at publish time.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel

from serac.domain.envelope import Envelope
from serac.errors import SeracError


class BusError(SeracError):
    """The bus could not complete an operation."""


class MalformedEntryError(BusError):
    """One stored entry cannot be read. The bus is healthy; the message is not."""


class EntryTrimmedError(BusError):
    """A pending message was trimmed from the topic before anybody finished it. It is gone."""


@dataclass(frozen=True)
class Received:
    """One delivery to a consumer. `message_id` is the bus's own id, used for `ack`."""

    message_id: str
    topic: str
    envelope: Envelope[BaseModel]
    delivery_count: int = 1


@dataclass(frozen=True)
class Stored:
    """One message on a topic, for somebody who only looks. `envelope` is None if it cannot be
    read, and `problem` then says why."""

    message_id: str
    envelope: Envelope[BaseModel] | None
    problem: str = ""


@dataclass(frozen=True)
class PendingEntry:
    """A delivery somebody was handed and has not acknowledged. Carries no payload."""

    message_id: str
    consumer: str
    delivery_count: int
    idle_ms: int


@dataclass(frozen=True)
class DeadLetter:
    """A message the lane gave up on, with why. `raw` is None when its bytes were already gone."""

    message_id: str
    topic: str
    group: str
    reason: str
    raw: bytes | None


class MessageBus(ABC):
    """Publish/subscribe with consumer groups and explicit acknowledgement."""

    @abstractmethod
    def publish(self, envelope: Envelope[BaseModel]) -> str:
        """Append `envelope` to its topic; return the bus message id.

        Raises `serac.domain.codec.CodecError` when the envelope's schema is unknown, its
        payload does not match the registered model, or its major version disagrees.
        """

    @abstractmethod
    def ensure_group(self, topic: str, group: str) -> None:
        """Create the consumer group if missing; idempotent. Existing groups keep their cursor."""

    @abstractmethod
    def read(
        self, topic: str, group: str, consumer: str, *, count: int = 10, block_ms: int = 0
    ) -> list[Received]:
        """Deliver up to `count` new messages to `consumer` in `group`.

        Delivered messages become pending for the group until acknowledged. `block_ms` is a
        hint for adapters that can wait; `0` returns immediately.
        """

    @abstractmethod
    def ack(self, topic: str, group: str, message_ids: Sequence[str]) -> int:
        """Acknowledge deliveries; return how many were actually pending."""

    @abstractmethod
    def pending(self, topic: str, group: str) -> int:
        """Number of delivered-but-unacknowledged messages for the group."""

    @abstractmethod
    def pending_entries(
        self,
        topic: str,
        group: str,
        *,
        consumer: str | None = None,
        min_idle_ms: int = 0,
        count: int = 100,
    ) -> list[PendingEntry]:
        """Up to `count` unacknowledged deliveries, oldest first; delivers nothing.

        `consumer` keeps only that consumer's; `min_idle_ms` keeps only those last delivered at
        least that long ago.
        """

    @abstractmethod
    def claim(
        self, topic: str, group: str, consumer: str, message_id: str, *, min_idle_ms: int = 0
    ) -> Received | None:
        """Redeliver one pending message to `consumer`, incrementing its delivery count.

        One at a time on purpose: claiming a whole batch would charge every message in it with
        an attempt that only the first of them got. Returns None when the message is no longer
        pending or was delivered to somebody within `min_idle_ms`. Raises `EntryTrimmedError` when
        it has been trimmed from the topic, after dead-lettering it so the loss is on record.
        """

    @abstractmethod
    def trimmed_unread(self, topic: str, group: str) -> int | None:
        """How many messages were trimmed from `topic` before `group` was ever handed them.

        Counts only what this instance has not reported before, so a caller may add the answers up.
        A new instance reports a gap that is still open once more. None when the broker cannot say.
        """

    @abstractmethod
    def read_after(self, topic: str, message_id: str | None, *, count: int = 1000) -> list[Stored]:
        """Up to `count` messages that came after `message_id`, or from the oldest one on, without
        taking them from any group. Empty for a topic that does not exist."""

    @abstractmethod
    def last_delivered(self, topic: str, group: str) -> str | None:
        """The id of the newest message that `group` was ever handed, acknowledged or not. None if
        there is no such group or it was never handed one."""

    @abstractmethod
    def read_tail(self, topic: str, *, count: int, until: str | None = None) -> list[Stored]:
        """Up to `count` of the newest messages, or of the newest up to and with `until`, oldest
        first, without taking them from any group. Empty for a topic that does not exist."""

    @abstractmethod
    def unfinished(self, topic: str, group: str) -> int | None:
        """How many messages `group` has not finished: those not handed out yet and those not
        acknowledged. 0 is exact; anything else may be too low. None if there is no such group."""

    @abstractmethod
    def missing(self, topic: str, message_ids: Sequence[str]) -> list[str]:
        """Which of these messages, all accepted by `publish` before, the bus has lost.

        One that was trimmed because the topic was full is not lost. If that cannot be told from a
        loss, it counts as lost.
        """

    @abstractmethod
    def dead_letter(self, topic: str, group: str, message_id: str, *, reason: str) -> None:
        """Set a pending message aside with `reason`, then acknowledge it for `group`."""

    @abstractmethod
    def dead_letters(self, topic: str, *, count: int = 100) -> list[DeadLetter]:
        """Up to `count` messages set aside from `topic`, oldest first."""

    @abstractmethod
    def close(self) -> None:
        """Release any connection; the bus must not be used afterwards."""
