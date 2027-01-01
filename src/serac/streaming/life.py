"""What one link of the chain says about itself on `serac.life`. Design: docs/SILENCE.md.

A stage speaks from the loop that does its work, so that one that hangs is silent. The feed speaks
from a thread, because its loop may wait for a server for minutes; if that loop hangs, its streams
do not move on, and the sign says for how long.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime

from pydantic import BaseModel

from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.envelope import Envelope
from serac.domain.life import HeardStream, Link, SignOfLife
from serac.domain.seismic import SeismicTrace, TraceSource
from serac.ports.bus import BusError, MessageBus
from serac.streaming.life_numbers import SIGN_EVERY_S

logger = logging.getLogger(__name__)

MAX_TROUBLE_CHARS = 300


class Teller:
    """Puts the signs of life of one link on the bus."""

    def __init__(
        self,
        bus: MessageBus,
        link: Link,
        *,
        check: Callable[[], str | None] = lambda: None,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
        steady: Callable[[], float] = time.monotonic,
    ) -> None:
        """`check` says what keeps the link from its work though it runs, or None."""
        self._bus = bus
        self._link = link
        self._check = check
        self._now = now
        self._steady = steady
        self._run_id = uuid.uuid4().hex
        self._number = 0
        self._told: float | None = None
        self._last_input: datetime | None = None
        self._last_loss: datetime | None = None
        self._streams: dict[str, tuple[datetime | None, float]] = {}
        """For each stream its newest sample, and since when that has not moved on."""

    def took(self, envelope: Envelope[BaseModel]) -> None:
        """The link has finished this message. Of a replay or of made-up signal nothing is noted:
        nobody has heard a station by it."""
        if envelope.replay_run_id is not None:
            return
        self._last_input = self._now()
        chunk = envelope.payload
        if isinstance(chunk, SeismicTrace) and chunk.provenance.source is TraceSource.seedlink:
            self.heard(chunk.sncl.key, chunk.end_time_utc)

    def heard(self, stream: str, newest: datetime | None) -> None:
        """`newest` is the end of the newest record taken, and None if there never was one."""
        known = self._streams.get(stream)
        if known is None or (newest is not None and (known[0] is None or newest > known[0])):
            self._streams[stream] = (newest, self._steady())

    def lost(self) -> None:
        self._last_loss = self._now()

    def tell(self, *, ending: bool = False) -> None:
        """One sign, now."""
        try:
            trouble = self._check()
        except Exception as exc:
            trouble = f"{type(exc).__name__}: {exc}"
        now, steady = self._now(), self._steady()
        self._number += 1
        self._told = steady
        sign = SignOfLife(
            link=self._link,
            run_id=self._run_id,
            number=self._number,
            said_at_utc=now,
            ending=ending,
            trouble=None if trouble is None else trouble[:MAX_TROUBLE_CHARS],
            last_input_at_utc=self._last_input,
            last_loss_at_utc=self._last_loss,
            streams=[
                HeardStream(
                    stream=name, newest_sample_utc=newest, unchanged_s=max(0.0, steady - since)
                )
                for name, (newest, since) in sorted(self._streams.items())
            ],
        )
        self._bus.publish(
            wrap(
                sign,
                topic=topics.LIFE,
                producer=self._link,
                stream_time_utc=now,
                produced_at_utc=now,
            )
        )

    def tell_if_due(self) -> None:
        if self._told is None or self._steady() - self._told >= SIGN_EVERY_S:
            self.tell()

    def end(self) -> None:
        """The last sign, if the bus still takes it. Without it the silence says the same, later."""
        with contextlib.suppress(BusError):
            self.tell(ending=True)


@contextlib.contextmanager
def feed_speaks(
    teller: Teller, newest: Callable[[], Mapping[str, datetime | None]]
) -> Iterator[None]:
    """While the feed runs, say so from a thread. `newest` gives each stream asked for with the end
    of its newest record that was handed over."""
    ended = threading.Event()

    def tell() -> None:
        for stream, when in newest().items():
            teller.heard(stream, when)
        teller.tell()

    def go_on() -> None:
        while not ended.wait(SIGN_EVERY_S):
            try:
                tell()
            except Exception as exc:  # the next sign may come through; the feed itself goes on
                logger.warning("no sign of life on the bus: %s", exc)

    tell()
    thread = threading.Thread(target=go_on, name="feed-sign-of-life", daemon=True)
    thread.start()
    try:
        yield
    finally:
        ended.set()
        thread.join(timeout=SIGN_EVERY_S)
        teller.end()
