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
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import numpy as np
from pydantic import BaseModel

from serac.adapters.seismic.obspy_codec import chunk_to_trace
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.envelope import Envelope
from serac.domain.life import HeardStream, Link, SignOfLife
from serac.domain.seismic import SeismicTrace, TraceEncoding, TraceSource
from serac.ports.bus import BusError, MessageBus
from serac.streaming.life_numbers import CLOCKS_APART_S, SIGN_EVERY_S

logger = logging.getLogger(__name__)

MAX_TROUBLE_CHARS = 300
FLAT_KEPT = 64
"""Of each stream, so many flat records are kept in mind."""


GAP_SAMPLES = 1.5
"""A record that begins further than this from the end of the last one leaves a hole, as for the
detector stub."""


@dataclass
class _Taken:
    """What a link has of one stream."""

    newest: datetime | None
    moved: float
    """Since when `newest` has not moved on, by the steady clock."""
    end: datetime | None = None
    """Of the last record, which need not be the newest."""
    since: datetime | None = None
    first: datetime | None = None
    """Start of the first record of this run of the link. It claims nothing older."""
    flat: list[tuple[datetime, datetime]] = field(default_factory=list)
    """Start and end of the records that were flat, also of any dated ahead. Nothing is claimed
    over them."""


def _is_flat(chunk: SeismicTrace) -> bool:
    """A sensor that is unplugged sends one value for ever. What cannot be read is no signal."""
    try:
        if chunk.encoding == TraceEncoding.float32le:
            samples = np.frombuffer(chunk.data, dtype="<f4")
        else:
            samples = np.asarray(chunk_to_trace(chunk).data)
        return not samples.size or not np.ptp(samples) > 0
    except Exception:
        return True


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
        self._last_output: str | None = None
        self._streams: dict[str, _Taken] = {}
        self._stuck: str | None = None

    def took(
        self,
        envelope: Envelope[BaseModel],
        held: Callable[[datetime], datetime | None] | None = None,
    ) -> None:
        """The link has finished this message. `held` is given by a stage that holds signal: since
        when it holds the stream without a hole up to a time. Then that is what is claimed, so
        that a copy or a late record that the stage put in its place breaks nothing. Of a replay
        or of made-up signal nothing is noted: nobody has heard a station by it."""
        if envelope.replay_run_id is not None:
            return
        self._last_input = self._now()
        chunk = envelope.payload
        if isinstance(chunk, SeismicTrace) and chunk.provenance.source is TraceSource.seedlink:
            self._took_signal(chunk, held)

    def _took_signal(
        self, chunk: SeismicTrace, held: Callable[[datetime], datetime | None] | None
    ) -> None:
        taken = self._streams.setdefault(chunk.sncl.key, _Taken(None, self._steady()))
        start, end = chunk.start_time_utc, chunk.end_time_utc
        sample = timedelta(seconds=1 / chunk.sampling_rate_hz)
        future = end > self._now() + timedelta(seconds=CLOCKS_APART_S)
        flat = _is_flat(chunk)
        if flat:
            taken.flat = [*taken.flat[-(FLAT_KEPT - 1) :], (start, end)]
        if future or flat:
            taken.end = taken.since = None
            return
        if held is None:
            if taken.end is None or abs(start - taken.end - sample) > GAP_SAMPLES * sample:
                taken.since = None
            taken.end = end
            if taken.newest is None or end > taken.newest:
                taken.since = taken.since or start
            self.heard(chunk.sncl.key, end)
            return
        taken.first = taken.first or start
        self.heard(chunk.sncl.key, end)
        newest = taken.newest or end
        since = held(newest)
        if since is not None:
            since = max(since, taken.first)
            for flat_start, flat_end in taken.flat:
                if flat_start <= newest:
                    since = max(since, flat_end + sample)
        taken.since = None if since is None or since > newest else since

    def heard(self, stream: str, newest: datetime | None) -> None:
        """`newest` is the end of the newest record taken, and None if there never was one."""
        known = self._streams.get(stream)
        if known is None:
            self._streams[stream] = _Taken(newest, self._steady())
        elif newest is not None and (known.newest is None or newest > known.newest):
            known.newest, known.moved = newest, self._steady()

    def wrote(self, message_id: str) -> None:
        self._last_output = message_id

    def cannot_write(self, why: str | None) -> None:
        """The link runs and cannot write what it has to, or can again. Said at once."""
        if (why is None) != (self._stuck is None):
            self._told = None
        self._stuck = why

    def lost(self) -> None:
        """Said with the next sign, which is due at once: the link may not live for another."""
        self._last_loss = self._now()
        self._told = None

    def tell(self, *, ending: bool = False) -> None:
        """One sign, now."""
        try:
            trouble = self._stuck or self._check()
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
            last_output_id=self._last_output,
            streams=[
                HeardStream(
                    stream=name,
                    newest_sample_utc=taken.newest,
                    unchanged_s=max(0.0, steady - taken.moved),
                    unbroken_since_utc=taken.since,
                )
                for name, taken in sorted(self._streams.items())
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
    teller: Teller,
    newest: Callable[[], Mapping[str, datetime | None]],
    lost: Callable[[], int] = lambda: 0,
) -> Iterator[None]:
    """While the feed runs, say so from a thread. `newest` gives each stream asked for with the end
    of its newest record that was handed over, `lost` how many the bus has lost in this run."""
    ended = threading.Event()
    told = 0

    def tell() -> None:
        nonlocal told
        if (count := lost()) > told:
            told = count
            teller.lost()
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
