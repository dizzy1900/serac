"""Processing stages over the message bus.

A `Stage` consumes one topic through a consumer group and may publish to another. The
`StageRunner` owns the read → process → publish → ack loop. Acknowledgement happens after the
outputs are published, and every step starts by taking back what was delivered and never
acknowledged, so a crash mid-stage redelivers (at-least-once) rather than losing a message. A
message can therefore be processed twice; a stage must tolerate that.

Recovery has two sources. Deliveries pending for this runner's own consumer name are taken back
at once: the runner is single-threaded, so anything still pending between steps is something it,
or the process it replaced, failed to finish. That makes a consumer name the identity of **one**
live process per group. A message that is delivered again may have been processed and its outputs
published, so those that are already on the bus are not published a second time: they are looked for
in all that the topic still holds. What a stage held
in memory it takes back with `recall`. Deliveries held by other consumers are taken over only after
`claim_idle_ms`, when their owner has presumably died.

A message delivered `max_deliveries` times and never acknowledged is dead-lettered: kept, with
the last error this process saw, off the lane. One that no retry can help (it cannot be decoded,
does not satisfy its contract or is of a type the stage does not take) is dead-lettered at the
first failure.

`run_forever` never lets one message hold up another: a failing message is set aside with its own
retry time and the lane carries on. `step` is strict instead, so that a replay stops at the first
failure rather than reporting a run that quietly skipped something.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Hashable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial

from pydantic import BaseModel, ValidationError

from serac.domain.codec import CodecError
from serac.domain.envelope import Envelope
from serac.errors import SeracError
from serac.ports.bus import (
    BusError,
    EntryTrimmedError,
    MalformedEntryError,
    MessageBus,
    Received,
    Stored,
)
from serac.ports.clock import Clock, WallClock
from serac.streaming.life import Teller

logger = logging.getLogger(__name__)

DEFAULT_MAX_DELIVERIES = 5
DEFAULT_CLAIM_IDLE_MS = 60_000
DEFAULT_CONSUMER = "c0"
WRITE_PAUSE_S = 1.0
"""Between two tries to write an output that the bus refuses."""
MAX_REASON_CHARS = 500
PAGE = 1000
"""So many messages are read at once when a whole topic is looked through."""


class UnusableMessageError(SeracError):
    """A stage's verdict that this message can never be processed, so retrying is pointless."""


HOPELESS = (CodecError, MalformedEntryError, ValidationError, UnusableMessageError)
"""Failures that belong to the message itself. Everything else may be transient and is retried."""


def all_of(bus: MessageBus, topic: str) -> Iterator[Stored]:
    """All that a topic holds, oldest first, without taking it from any group. What the bus has
    trimmed is gone, for this as for every reader: that is the only limit."""
    last = None
    while page := bus.read_after(topic, last, count=PAGE):
        yield from page
        last = page[-1].message_id


class Sent:
    """What is on a topic already, by a key of each message. Read once as a whole, then only what
    is new."""

    def __init__(self, topic: str, key: Callable[[Envelope[BaseModel]], Hashable | None]) -> None:
        self.topic = topic
        self._key = key
        self._numbers: dict[Hashable, str] = {}
        self._last: str | None = None

    def number(self, bus: MessageBus, envelope: Envelope[BaseModel]) -> str | None:
        """The number of the message on the bus that has the key of `envelope`, or None."""
        wanted = self._key(envelope)
        if wanted is None:
            return None
        if self._last is not None and bus.missing(self.topic, [self._last]):
            self._numbers, self._last = {}, None  # the bus was emptied or lost its end
        while page := bus.read_after(self.topic, self._last, count=PAGE):
            for stored in page:
                key = None if stored.envelope is None else self._key(stored.envelope)
                if key is not None:
                    self._numbers[key] = stored.message_id
            self._last = page[-1].message_id
        found = self._numbers.get(wanted)
        if found is not None and bus.missing(self.topic, [found]):
            del self._numbers[wanted]
            return None
        return found


@dataclass(frozen=True)
class _Retry:
    """How `run_forever` treats a failure. A strict step has none and lets it propagate."""

    clock: Clock
    base_s: float

    def due(self, deliveries: int) -> datetime:
        """The wait doubles each time: 1, 2, 4, 8 s with the defaults."""
        return self.clock.now() + timedelta(seconds=self.base_s * 2 ** max(0, deliveries - 1))


class Stage(ABC):
    """A pure-ish transformation from received envelopes to envelopes to publish."""

    name: str
    input_topic: str
    group: str

    @abstractmethod
    def process(self, received: Received) -> list[Envelope[BaseModel]]:
        """Handle one delivery; return envelopes to publish (possibly none)."""

    def trouble(self) -> str | None:
        """Why this stage could not do its work if something came now, or None. It is asked with
        every sign of life, because nothing else tells for a stage that waits for days."""
        return None

    keeps_signal: bool = False
    """Whether the stage holds signal and can say since when. The sign of life then claims what
    it says, and no more."""

    def held_since(
        self, envelope: Envelope[BaseModel], newest: datetime | None = None
    ) -> datetime | None:
        """Since when this stage holds, without a hole up to `newest`, the stream of the message
        that it has just taken, or None if it does not hold that."""
        return None

    def sent_before(self, bus: MessageBus, envelope: Envelope[BaseModel]) -> str | None:
        """The number of a message on the bus that says what `envelope` would say again, or None."""
        return None

    def recall(self, bus: MessageBus, beat: Callable[[], None]) -> None:  # noqa: B027
        """Take back from the bus what the stage held in memory before it was started anew. Called
        once, before the first message. `beat` says that it still works, if this takes long."""


class StageRunner:
    """Drives one stage against one bus."""

    def __init__(
        self,
        bus: MessageBus,
        stage: Stage,
        *,
        consumer: str = DEFAULT_CONSUMER,
        batch: int = 100,
        max_deliveries: int = DEFAULT_MAX_DELIVERIES,
        claim_idle_ms: int = DEFAULT_CLAIM_IDLE_MS,
        teller: Teller | None = None,
        beat: Callable[[], None] = lambda: None,
    ) -> None:
        """`teller` puts signs of life on the bus while `run_forever` runs. `beat` is called from
        the loop that does the work, with each turn and each message: one that hangs is silent."""
        if max_deliveries < 1:
            raise ValueError("max_deliveries must be positive")
        self.bus = bus
        self.stage = stage
        self.consumer = consumer
        self.batch = batch
        self.max_deliveries = max_deliveries
        self.claim_idle_ms = claim_idle_ms
        self.processed = 0
        self.published = 0
        self.dead_lettered = 0
        self.lost_unread = 0
        self._teller = teller
        self._beat = beat
        self._patience: Clock | None = None
        """Set while `run_forever` runs: then an output that is refused is tried again."""
        self._retry_at: dict[str, datetime] = {}
        self._last_error: dict[str, str] = {}
        bus.ensure_group(stage.input_topic, stage.group)

    def recall(self) -> None:
        """Once, before the first step of a program that may replace one that died."""
        self.stage.recall(self.bus, self._beat)

    def _not_yet_written(
        self, received: Received, outputs: list[Envelope[BaseModel]]
    ) -> list[Envelope[BaseModel]]:
        """Of a message delivered again, the outputs that are not on the bus. The stage may have
        died between writing one and saying that it was done."""
        cause = received.envelope.message_id
        written: dict[str, int] = {}
        left = []
        for envelope in outputs:
            if envelope.topic not in written:
                found = [
                    s.message_id
                    for s in all_of(self.bus, envelope.topic)
                    if s.envelope is not None and s.envelope.causation_id == cause
                ]
                written[envelope.topic] = len(found)
                if found and self._teller is not None:
                    self._teller.wrote(found[-1])
            if written[envelope.topic]:
                written[envelope.topic] -= 1
            else:
                left.append(envelope)
        return left

    def _handle(self, received: Received, *, again: bool = False) -> bool:
        outputs = self.stage.process(received)
        if again and outputs:
            outputs = self._not_yet_written(received, outputs)
        for envelope in outputs:
            if (there := self.stage.sent_before(self.bus, envelope)) is not None:
                number = there
            else:
                number = self._write(envelope)
                self.published += 1
            if self._teller is not None:
                self._teller.wrote(number)
        self.bus.ack(self.stage.input_topic, self.stage.group, [received.message_id])
        self.processed += 1
        if self._teller is not None:
            held = None
            if self.stage.keeps_signal:
                held = partial(self.stage.held_since, received.envelope)
            self._teller.took(received.envelope, held)
        return True

    def _write(self, envelope: Envelope[BaseModel]) -> str:
        """Publish. A bus that takes signs of life and refuses this is waited for here: else each
        new start would count as a delivery, and after five the message would be given up. A bus
        that is gone refuses the sign, too, and that ends the program as before."""
        while True:
            try:
                number = self.bus.publish(envelope)
            except BusError as exc:
                if self._patience is None or self._teller is None or not _is_bus_failure(exc):
                    raise
                self._teller.cannot_write(f"it cannot write on {envelope.topic}: {exc}")
                self._beat()
                self._teller.tell_if_due()
                self._patience.sleep(WRITE_PAUSE_S)
            else:
                if self._teller is not None:
                    self._teller.cannot_write(None)
                return number

    def _attempt(
        self, message_id: str, deliveries: int, work: Callable[[], bool], retry: _Retry | None
    ) -> bool:
        """Run `work` for one message; return whether that settled it."""
        self._beat()
        if self._teller is not None and retry is not None:
            self._teller.tell_if_due()  # a full batch may take longer than one sign may be late
        try:
            settled = work()
        except EntryTrimmedError as exc:  # the bus has dead-lettered it already
            logger.error("%s: message lost: %s", self.stage.name, exc)
            self.dead_lettered += 1
            self._lost()
            settled = True
        except Exception as exc:
            if _is_bus_failure(exc):
                raise
            cause = f"{type(exc).__name__}: {exc}"
            self._last_error[message_id] = cause
            if retry is None:
                raise
            if isinstance(exc, HOPELESS):
                logger.exception("%s: message %s is unusable", self.stage.name, message_id)
                self._set_aside(message_id, f"unusable: {cause}")
                settled = True
            else:
                logger.exception(
                    "%s: message %s failed and will be retried", self.stage.name, message_id
                )
                self._retry_at[message_id] = retry.due(deliveries)
                return False
        self._forget(message_id)
        return settled

    def _lost(self) -> None:
        if self._teller is not None:
            self._teller.lost()

    def _forget(self, message_id: str) -> None:
        self._retry_at.pop(message_id, None)
        self._last_error.pop(message_id, None)

    def _set_aside(self, message_id: str, reason: str) -> None:
        topic, group = self.stage.input_topic, self.stage.group
        reason = reason[:MAX_REASON_CHARS]
        self.bus.dead_letter(topic, group, message_id, reason=reason)
        logger.error("dead-lettered %s on %s: %s", message_id, topic, reason)
        self.dead_lettered += 1
        self._lost()
        self._forget(message_id)

    def _reclaim(self, message_id: str, min_idle_ms: int) -> bool:
        received = self.bus.claim(
            self.stage.input_topic,
            self.stage.group,
            self.consumer,
            message_id,
            min_idle_ms=min_idle_ms,
        )
        if received is None:
            return False
        self._handle(received, again=True)
        return True

    def _recover(self, retry: _Retry | None) -> int:
        """Redeliver what was left unacknowledged, oldest first; return how many were settled."""
        topic, group = self.stage.input_topic, self.stage.group
        # (message id, idle time a claim must respect, deliveries so far)
        entries = {
            e.message_id: (0, e.delivery_count)
            for e in self.bus.pending_entries(
                topic, group, consumer=self.consumer, count=self.batch
            )
        }
        for e in self.bus.pending_entries(
            topic, group, min_idle_ms=self.claim_idle_ms, count=self.batch
        ):
            entries.setdefault(e.message_id, (self.claim_idle_ms, e.delivery_count))
        settled = 0
        for message_id, (min_idle_ms, deliveries) in entries.items():
            if deliveries >= self.max_deliveries:
                cause = self._last_error.get(
                    message_id, "not seen by this process; look in the log of the one before it"
                )
                self._set_aside(
                    message_id,
                    f"not acknowledged after {deliveries} deliveries to {self.stage.name}; "
                    f"last error: {cause}",
                )
                settled += 1
                continue
            due = self._retry_at.get(message_id)
            if retry is not None and due is not None and due > retry.clock.now():
                continue
            settled += self._attempt(
                message_id,
                deliveries + 1,
                partial(self._reclaim, message_id, min_idle_ms),
                retry,
            )
        return settled

    def _count_unread_losses(self) -> None:
        """A message trimmed before anybody read it leaves no other trace anywhere."""
        lost = self.bus.trimmed_unread(self.stage.input_topic, self.stage.group)
        if lost:
            self.lost_unread += lost
            self._lost()
            logger.error(
                "%s: %d message(s) were trimmed from %s before this stage read them and are lost",
                self.stage.name,
                lost,
                self.stage.input_topic,
            )

    def step(self, *, block_ms: int = 0) -> int:
        """Recover, then process one new batch; return how many deliveries were settled.

        An exception from the stage propagates with the failing message, and everything behind
        it in the batch, still pending. The next step, in this process or its successor, takes
        them back.
        """
        return self._step(block_ms, retry=None)

    def _step(self, block_ms: int, retry: _Retry | None) -> int:
        settled = self._recover(retry)
        self._count_unread_losses()
        try:
            deliveries = self.bus.read(
                self.stage.input_topic,
                self.stage.group,
                self.consumer,
                count=self.batch,
                block_ms=0 if settled else block_ms,
            )
        except HOPELESS:
            if retry is None:
                raise
            # One entry in the batch cannot be decoded. All of it is now pending, so the next
            # step claims them one at a time and finds out which.
            return settled + 1
        for received in deliveries:
            settled += self._attempt(
                received.message_id,
                received.delivery_count,
                partial(self._handle, received),
                retry,
            )
        return settled

    def run_forever(
        self,
        *,
        clock: Clock | None = None,
        idle_sleep_s: float = 0.1,
        retry_sleep_s: float = 1.0,
        block_ms: int = 1000,
        should_stop: Callable[[], bool] | None = None,
    ) -> int:
        """Loop until `should_stop()` is true; return total deliveries processed.

        A message the stage cannot process is logged and tried again after `retry_sleep_s`, then
        twice that, and so on, until the delivery limit dead-letters it. Everything else keeps
        moving meanwhile. A failing bus still raises: that is not something retrying one message
        can fix.
        """
        clock = clock or WallClock()
        retry = _Retry(clock, retry_sleep_s)
        self._patience = clock
        try:
            self._beat()
            self.recall()
            while not (should_stop and should_stop()):
                self._beat()
                if self._teller is not None:
                    self._teller.tell_if_due()
                if self._step(block_ms, retry) == 0:
                    clock.sleep(idle_sleep_s)
        finally:
            self._patience = None
            if self._teller is not None:
                self._teller.end()
        return self.processed


def _is_bus_failure(exc: Exception) -> bool:
    return isinstance(exc, BusError) and not isinstance(exc, MalformedEntryError)
