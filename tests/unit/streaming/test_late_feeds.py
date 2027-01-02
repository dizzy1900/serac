"""Made-up feeds in a random state of disorder, against a plain reference (gap 316, ADR-0056).

The reference knows which samples were sent, puts them in order and applies the stub's rule at the
end of every record. For each feed:

1. no two detections of one stream lie within the cooldown of each other;
2. where the samples are the same however often they were sent, and their stamps agree, every detection of the reference
   has one of the stage within the cooldown of it;
3. a stage that is started again at random points, also with a record in hand, publishes what
   one that never stopped does;
4. two copies of the stage that read by turns publish no two detections of one event;
5. the sign of life claims no time of which a sample was never sent.

**The signal is made up and the detector is a stub.** Nothing here says that it detects anything.
A few seeds run with the tests; `SERAC_LATE_FEEDS` and `SERAC_LATE_SEED` run more.
"""

from __future__ import annotations

import contextlib
import os
import random
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import pairwise
from typing import Any

import numpy as np
import pytest
from made_up_signal import KEYS, RATE_HZ, envelopes
from test_stage_restart import T0, Died, kill_at, run

from serac.adapters.bus.in_memory import InMemoryBus
from serac.domain import topics
from serac.domain.detection import DetectionCandidate
from serac.domain.seismic import sha256_of_bytes
from serac.streaming.detector_stub import DetectorStub, lp_sp_ratio
from serac.streaming.life import Teller
from serac.streaming.stage import StageRunner

ONE = timedelta(seconds=1 / RATE_HZ)
BUFFER = round(120 * RATE_HZ)
FILL = round(60 * RATE_HZ)
COOLDOWN_S = 300.0
LATE_AT_MOST_S = 400.0
"""Less than what the stage keeps behind the newest sample, less its buffer."""


def signal(swings: list[tuple[int, int]], first: int, n: int, gain: float) -> bytes:
    """Noise everywhere, and a large slow swing where the made-up world has one."""
    index = np.arange(first, first + n, dtype=np.float64)
    data = np.sin(index * 12.9898) * 43758.5453 % 1.0
    swing = 1000.0 * np.sin(2 * np.pi * 0.05 * index / RATE_HZ)
    for begins, ends in swings:
        data = data + np.where((index >= begins) & (index < ends), swing, 0.0)
    return (data * gain).astype("<f4").tobytes()


@dataclass
class Record:
    stream: str
    first: int
    n: int
    gain: float = 1.0
    shift: float = 0.0
    """By so many samples the station's clock is off."""
    replayed: bool = False


@dataclass
class Feed:
    records: list[Record]
    """In the order of arrival."""
    swings: dict[str, list[tuple[int, int]]]
    same_samples: bool = True
    """False where a reference that reads in order cannot be had: other samples for the same
    time, or stamps that disagree by more than the tolerance."""
    kinds: list[str] = field(default_factory=list)


def make_feed(rng: random.Random) -> Feed:
    streams = list(KEYS[: rng.choice([1, 1, 2])])
    feed = Feed([], {})
    queues: list[list[Record]] = []
    kinds = rng.sample(
        [
            "copies",
            "late",
            "overlap",
            "jitter",
            "drift",
            "other",
            "lost",
            "resent",
            "ones",
            "backfill",
            "replay",
        ],
        rng.randint(1, 4),
    )
    feed.kinds = kinds
    for stream in streams:
        usual = rng.choice([5, 5, 10, 10, 90]) * int(RATE_HZ)
        records: list[Record] = []
        at = 0
        for _ in range(rng.randint(1, 4)):
            for _ in range(rng.randint(3, 40 if usual < 1000 else 10)):
                n = usual if rng.random() < 0.8 else rng.randint(20, usual)
                records.append(Record(stream, at, n))
                at += n
            at += rng.choice([0, 0, 2, 40, 600, 4000, 8000])
        swings, begins = [], 0
        while begins < at:
            ends = begins + rng.randint(200, 12_000)
            if rng.random() < 0.7:
                swings.append((begins, ends))
            begins = ends + rng.randint(100, 8000)
        feed.swings[stream] = swings
        if "lost" in kinds:
            records = [r for r in records if rng.random() > 0.08] or records[:1]
        if "drift" in kinds:  # less than a sample from one record to the next
            per_record = rng.choice([-0.45, -0.2, 0.2, 0.45])
            for number, record in enumerate(records):
                record.shift = per_record * number
        elif "jitter" in kinds:
            for record in records:
                record.shift = rng.uniform(-0.25, 0.25)
        queue = list(records)
        if "overlap" in kinds or "other" in kinds:
            for _ in range(rng.randint(1, 6)):
                place = rng.randrange(len(queue))
                here = queue[place]
                # Never beyond what the records beside it cover, so that it brings nothing new.
                begins = here.first + rng.randrange(here.n)
                ends = here.first + here.n
                for neighbour in records:
                    if neighbour.first == ends and rng.random() < 0.7:
                        ends = neighbour.first + rng.randint(1, neighbour.n)
                extra = Record(stream, begins, rng.randint(1, ends - begins), shift=here.shift)
                if "other" in kinds and rng.random() < 0.6:
                    extra.gain = 0.5
                    feed.same_samples = False
                queue.insert(min(len(queue), place + rng.choice([0, 1, 2, 8])), extra)
        if "resent" in kinds:  # the same record again, its time corrected
            for _ in range(rng.randint(1, 12)):
                place = rng.randrange(len(queue))
                here = queue[place]
                by = rng.choice([-1.4, -1.0, -0.51, 0.51, 1.0, 1.4, 2.0])
                if abs(by) > 0.7 or "drift" in kinds or "jitter" in kinds:
                    feed.same_samples = False  # stamps then disagree by more than the tolerance
                moved = Record(stream, here.first, here.n, here.gain, here.shift + by)
                queue.insert(min(len(queue), place + rng.choice([1, 2, 5])), moved)
                if rng.random() < 0.5:
                    queue.insert(min(len(queue), place + rng.choice([2, 6])), here)
        if "ones" in kinds:  # records of one sample, often ahead of the record that holds them
            for _ in range(rng.randint(1, 8)):
                place = rng.randrange(len(queue))
                here = queue[place]
                one = Record(stream, here.first + rng.randrange(here.n), 1, shift=here.shift)
                queue.insert(max(0, place - rng.choice([0, 1, 3])), one)
        if "copies" in kinds:
            for _ in range(rng.randint(1, 8)):
                place = rng.randrange(len(queue))
                later = place + rng.choice([1, 2, 5, 30, 500])
                queue.insert(min(len(queue), later), queue[place])
        if "late" in kinds:
            for _ in range(rng.randint(1, 8)):
                place = rng.randrange(len(queue))
                record = queue.pop(place)
                back = place
                while (
                    back < len(queue)
                    and (queue[back].first - record.first) / RATE_HZ < LATE_AT_MOST_S
                    and rng.random() < 0.85
                ):
                    back += 1
                queue.insert(back, record)
        queues.append(queue)
    while any(queues):
        feed.records.append(rng.choice([q for q in queues if q]).pop(0))
    extra_kind = [k for k in ("backfill", "replay") if k in kinds]
    for kind in extra_kind:  # a long burst of one other, quiet stretch, somewhere in the feed
        stream = rng.choice(streams)
        begins = 400_000 if kind == "backfill" else 0
        if kind == "backfill":  # older than all: the live feed is moved up to make room
            for record in feed.records:
                if not record.replayed:
                    record.first += 100_000
            feed.swings = {
                k: [(a + 100_000, b + 100_000) for a, b in v] for k, v in feed.swings.items()
            }
            begins = 0
        burst = [
            Record(stream, begins + i * 1000, 1000, replayed=kind == "replay")
            for i in range(rng.choice([10, 45, 60]))
        ]
        at = rng.randrange(len(feed.records) + 1)
        feed.records[at:at] = burst
    return feed


def published(feed: Feed, record: Record, number: int) -> Any:
    (envelope,) = envelopes(T0, 1, keys=(record.stream,))
    data = signal(feed.swings[record.stream], record.first, record.n, record.gain)
    begins = T0 + (record.first + record.shift) * ONE
    chunk = envelope.payload.model_copy(
        update={
            "trace_id": f"made-up/{record.stream}/{record.first}+{record.n}x{record.gain}",
            "start_time_utc": begins,
            "end_time_utc": begins + (record.n - 1) * ONE,
            "npts": record.n,
            "data": data,
            "data_sha256": sha256_of_bytes(data),
        }
    )
    return envelope.model_copy(
        update={
            "payload": chunk,
            "message_id": f"m{number}",
            "replay_run_id": "made-up" if record.replayed else None,
        }
    )


def bridged(sent: np.ndarray) -> np.ndarray:
    """One sample that is missing is no hole: the stub's tolerance is a sample and a half."""
    sent = sent.copy()
    sent[1:-1] |= sent[:-2] & sent[2:]
    return sent


def reference(feed: Feed, stream: str) -> list[float]:
    """The stub's rule for one who has all the records and reads them in order."""
    records = [r for r in feed.records if r.stream == stream and r.gain == 1.0 and not r.replayed]
    size = max(r.first + r.n for r in records)
    sent = np.zeros(size, dtype=bool)
    for record in records:
        sent[record.first : record.first + record.n] = True
    data = np.frombuffer(signal(feed.swings[stream], 0, size, 1.0), dtype="<f4")
    holes = np.flatnonzero(~bridged(sent))
    fired: list[float] = []
    for end in sorted({r.first + r.n for r in records}):
        before = holes[holes < end]
        begins = max(int(before[-1]) + 1 if before.size else 0, end - BUFFER)
        if end - begins < FILL:
            continue
        when = (end - 1) / RATE_HZ
        if any(abs(when - other) < COOLDOWN_S for other in fired):
            continue
        _, _, ratio = lp_sp_ratio(
            data[begins:end].astype(np.float64), RATE_HZ, lp_band=(0.02, 0.1), sp_band=(1.0, 10.0)
        )
        if ratio > 10.0:
            fired.append(when)
    return fired


def detections(bus: InMemoryBus) -> dict[str, list[float]]:
    """Of what came live."""
    found: dict[str, list[float]] = {}
    for stored in bus.read_after(topics.DETECTIONS, None, count=10_000):
        assert stored.envelope is not None
        if stored.envelope.replay_run_id is not None:
            continue
        d = stored.envelope.payload
        assert isinstance(d, DetectionCandidate)
        found.setdefault(d.sncl.key, []).append((d.detected_at_stream_utc - T0).total_seconds())
    return found


def sent_seconds(feed: Feed, upto: int, stream: str) -> np.ndarray:
    """By the times that the station gave, which need not be where the samples were measured."""
    records = [r for r in feed.records[:upto] if r.stream == stream and not r.replayed]
    sent = np.zeros(max(r.first + r.n for r in records) + 1000, dtype=bool)
    for r in records:
        sent[max(0, int(r.first + r.shift)) : int(r.first + r.n + r.shift) + 1] = True
    return sent


def two_copies(rng: random.Random, sent: list[Any], say: str) -> None:
    """As when a new stage is started and the old one is not dead: each gets a part."""
    bus = InMemoryBus()
    copies = [StageRunner(bus, DetectorStub(), consumer=name, batch=7) for name in ("c0", "c1")]
    at = 0
    while at < len(sent):
        step = rng.choice([1, 5, 20, 60])
        for envelope in sent[at : at + step]:
            bus.publish(envelope)
        runner = rng.choice(copies)
        while runner.step():
            pass
        at += step
    for stream, found in detections(bus).items():
        mine = sorted(found)
        assert all(b - a >= COOLDOWN_S - 0.1 for a, b in pairwise(mine)), (
            f"{say}: two copies, two detections of one event of {stream} {mine}"
        )


def check(seed: int) -> tuple[int, int]:
    """One feed. Returns how many detections the reference and the stage have of it."""
    rng = random.Random(seed)
    feed = make_feed(rng)
    say = f"seed {seed} {feed.kinds}"
    sent = [published(feed, record, number) for number, record in enumerate(feed.records)]

    steady = InMemoryBus()
    stage = DetectorStub()
    teller = Teller(steady, "detector", now=lambda: T0 + timedelta(days=1))
    runner = StageRunner(steady, stage, teller=teller)
    for number, envelope in enumerate(sent):
        steady.publish(envelope)
        while runner.step():
            pass
        if number % 7 and number != len(sent) - 1:
            continue
        teller.tell()
        for heard in steady.log(topics.LIFE)[-1].payload.streams:  # type: ignore[attr-defined]
            if heard.unbroken_since_utc is None:
                continue
            ever = sent_seconds(feed, number + 1, heard.stream)
            begins = round((heard.unbroken_since_utc - T0) / ONE) + 2
            ends = round((heard.newest_sample_utc - T0) / ONE) - 1
            if "drift" not in feed.kinds:  # there the station's times are not the samples'
                claimed = bridged(ever)[max(begins, 0) : ends]
                assert claimed.all(), f"{say}: claims what was never sent"
    told = detections(steady)

    again = InMemoryBus()
    at = 0
    while at < len(sent):
        step = rng.choice([1, 2, 5, 20, 60, 200])
        for envelope in sent[at : at + step]:
            again.publish(envelope)
        batch = rng.choice([1, 7, 30])
        if rng.random() < 0.5:  # it dies at a step of the bus, and another finishes
            with pytest.MonkeyPatch.context() as patch:
                name = rng.choice(["after-read", "after-publish", "before-ack", "after-ack"])
                kill_at(again, patch, name, rng.choice([1, 2, 9]))
                with contextlib.suppress(Died):
                    run(again, DetectorStub(), batch=batch)
        run(again, DetectorStub(), batch=batch)
        at += step
    assert detections(again) == told, f"{say}: a new run decides otherwise"
    two_copies(rng, sent, say)

    counts = [0, 0]
    for stream in {r.stream for r in feed.records if not r.replayed}:
        mine = sorted(told.get(stream, []))
        counts[1] += len(mine)
        assert all(b - a >= COOLDOWN_S - 0.1 for a, b in pairwise(mine)), (
            f"{say}: two detections of one event {mine}"
        )
        if not feed.same_samples:
            continue
        for when in reference(feed, stream):
            counts[0] += 1
            assert any(abs(when - other) < COOLDOWN_S + 2 for other in mine), (
                f"{say}: lost {when} of {stream}, has {mine}"
            )
    return counts[0], counts[1]


def test_made_up_feeds_against_the_plain_reference() -> None:
    first = int(os.environ.get("SERAC_LATE_SEED", "0"))
    many = int(os.environ.get("SERAC_LATE_FEEDS", "25"))
    totals = [check(seed) for seed in range(first, first + many)]
    assert sum(a for a, _ in totals) > many / 5, "the feeds have to say something"
    print(f"\nfeeds {many} from {first}: reference {sum(a for a, _ in totals)}, ", end="")
    print(f"stage {sum(b for _, b in totals)} detections")
