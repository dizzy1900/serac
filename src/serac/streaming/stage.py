"""Processing stages over the message bus.

A `Stage` consumes one topic through a consumer group and may publish to another. The
`StageRunner` owns the read → process → publish → ack loop. Acknowledgement happens after the
outputs are published, and every step starts by taking back what was delivered and never
acknowledged, so a crash mid-stage redelivers (at-least-once) rather than losing a message. A
message can therefore be processed twice; a stage must tolerate that.

Recovery has two sources. Deliveries pending for this runner's own consumer name are taken back
at once: the runner is single-threaded, so anything still pending between steps is something it,
or the process it replaced, failed to finish. That makes a consumer name the identity of **one**
live process per group. Deliveries held by other consumers are taken over only after
`claim_idle_ms`, when their owner has presumably died.

A message delivered `max_deliveries` times and never acknowledged is dead-lettered: kept, with
the reason, off the lane. Without a limit one message that always fails would stop every message
behind it.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable

from pydantic import BaseModel

from serac.domain.envelope import Envelope
from serac.ports.bus import BusError, MalformedEntryError, MessageBus, Received
from serac.ports.clock import Clock, WallClock

logger = logging.getLogger(__name__)

DEFAULT_MAX_DELIVERIES = 5
DEFAULT_CLAIM_IDLE_MS = 60_000


class Stage(ABC):
    """A pure-ish transformation from received envelopes to envelopes to publish."""

    name: str
    input_topic: str
    group: str

    @abstractmethod
    def process(self, received: Received) -> list[Envelope[BaseModel]]:
        """Handle one delivery; return envelopes to publish (possibly none)."""


class StageRunner:
    """Drives one stage against one bus."""

    def __init__(
        self,
        bus: MessageBus,
        stage: Stage,
        *,
        consumer: str = "c0",
        batch: int = 100,
        max_deliveries: int = DEFAULT_MAX_DELIVERIES,
        claim_idle_ms: int = DEFAULT_CLAIM_IDLE_MS,
    ) -> None:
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
        bus.ensure_group(stage.input_topic, stage.group)

    def _handle(self, received: Received) -> None:
        outputs = self.stage.process(received)
        for envelope in outputs:
            self.bus.publish(envelope)
        self.published += len(outputs)
        self.bus.ack(self.stage.input_topic, self.stage.group, [received.message_id])
        self.processed += 1

    def _recover(self) -> int:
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
                reason = f"not acknowledged after {deliveries} deliveries to {self.stage.name}"
                self.bus.dead_letter(topic, group, message_id, reason=reason)
                logger.error("dead-lettered %s on %s: %s", message_id, topic, reason)
                self.dead_lettered += 1
                settled += 1
                continue
            received = self.bus.claim(
                topic, group, self.consumer, message_id, min_idle_ms=min_idle_ms
            )
            if received is not None:
                self._handle(received)
                settled += 1
        return settled

    def step(self, *, block_ms: int = 0) -> int:
        """Recover, then process one new batch; return how many deliveries were settled.

        An exception from the stage propagates with the failing message, and everything behind
        it in the batch, still pending. The next step, in this process or its successor, takes
        them back.
        """
        settled = self._recover()
        deliveries = self.bus.read(
            self.stage.input_topic,
            self.stage.group,
            self.consumer,
            count=self.batch,
            block_ms=0 if settled else block_ms,
        )
        for received in deliveries:
            self._handle(received)
        return settled + len(deliveries)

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

        A message the stage cannot process is logged, retried after `retry_sleep_s`, and
        dead-lettered at the delivery limit, so it delays the lane rather than stopping it. A
        failing bus still raises: that is not something retrying one message can fix.
        """
        clock = clock or WallClock()
        while not (should_stop and should_stop()):
            try:
                settled = self.step(block_ms=block_ms)
            except Exception as exc:
                if isinstance(exc, BusError) and not isinstance(exc, MalformedEntryError):
                    raise
                logger.exception("%s: a message failed and will be retried", self.stage.name)
                clock.sleep(retry_sleep_s)
                continue
            if settled == 0:
                clock.sleep(idle_sleep_s)
        return self.processed
