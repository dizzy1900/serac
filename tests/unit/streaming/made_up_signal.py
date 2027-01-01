"""Not a test: made-up signal on which the detector stub fires, at known places.

A large slow swing under a little noise. The stub fires once a stream has 60 s without a hole and
again 300 s of signal later. **It is synthetic.** The records are marked
as SeedLink records, as the live feed marks what it takes, because else the chain would not count
them as heard. They go only to a made-up bus in a temporary folder.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta

import numpy as np

from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.envelope import Envelope
from serac.domain.seismic import (
    SeismicTrace,
    Sncl,
    TraceEncoding,
    TraceProvenance,
    TraceSource,
    sha256_of_bytes,
)

RATE_HZ = 20.0
KEYS = ("NK.KKN..BHZ", "IO.EVN..BHZ")


def samples(first: int, n: int) -> np.ndarray:
    """Sample `first` onwards of a swing of 0.05 Hz with noise that depends on nothing else."""
    index = np.arange(first, first + n, dtype=np.float64)
    noise = np.sin(index * 12.9898) * 43758.5453 % 1.0
    return (1000.0 * np.sin(2 * np.pi * 0.05 * index / RATE_HZ) + noise).astype("<f4")


def envelopes(
    start: datetime,
    n: int,
    *,
    record_s: float = 5.0,
    keys: tuple[str, ...] = KEYS,
    first: int = 0,
) -> Iterator[Envelope[SeismicTrace]]:
    """Records `first` to `first + n` of every stream, in the order of their time."""
    size = round(record_s * RATE_HZ)
    provenance = TraceProvenance(source=TraceSource.seedlink, notes="synthetic: made up for a test")
    for number in range(first, first + n):
        for key in keys:
            begins = start + timedelta(seconds=number * record_s)
            data = samples(number * size, size).tobytes()
            chunk = SeismicTrace(
                trace_id=f"made-up/{key}/{number}",
                sncl=Sncl.from_key(key),
                start_time_utc=begins,
                end_time_utc=begins + timedelta(seconds=(size - 1) / RATE_HZ),
                sampling_rate_hz=RATE_HZ,
                npts=size,
                encoding=TraceEncoding.float32le,
                data=data,
                data_sha256=sha256_of_bytes(data),
                sequence=number,
                provenance=provenance,
            )
            yield wrap(
                chunk,
                topic=topics.WAVEFORMS,
                producer="made-up",
                stream_time_utc=chunk.end_time_utc,
            )
