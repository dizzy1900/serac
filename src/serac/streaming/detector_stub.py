"""STUB — replaced in Prompt 2.

A placeholder long-period / short-period energy-ratio filter that stands in for the real
single-force discriminator. It exists to prove that `SeismicTrace` chunks flow through the
bus into `DetectionCandidate`s and on to CAP; it has **no** validated detection performance,
no discriminator, and never emits a source location (`DetectionCandidate.source_location` is
typed `None`).

What it computes, per SNCL: the newest 120 s of samples without a hole are Hann-windowed and
transformed with `numpy.fft.rfft`; the summed power in 0.02-0.1 Hz (long period) is divided by
the summed power in 1-10 Hz (short period, clipped at Nyquist). When the ratio exceeds
`threshold` and the channel is not in cooldown, one candidate is emitted. `threshold = 10.0` is
a stated
placeholder: it was **not** tuned on any event, and whether it fires on the committed Chamoli
or Langtang fixtures is an observation the replay report records, not a target. Synthetic
chunks are refused unless `allow_synthetic` is set, so a plumbing test cannot masquerade as an
observation-driven detection.

Records that come late, twice, overlapping or with a wandering clock (ADR-0056, proposed):

* When a stream has fired is kept apart from its samples, and no record makes it forget that. A
  window that ends within `cooldown_seconds` of a detection, before or after it, does not fire.
* Samples are kept in *runs*, each without a hole. A record is put where its time says, so a late
  one may join two runs. The rule is then applied to every window that it changed.
* Where a record covers time that is held already, equal samples change nothing, and other
  samples replace the held ones: the record that came last is believed.
"""

from __future__ import annotations

import logging
import math
from bisect import bisect_left
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from serac.adapters.seismic.obspy_codec import chunk_to_trace
from serac.domain import topics
from serac.domain.codec import wrap
from serac.domain.detection import DetectionCandidate
from serac.domain.envelope import Envelope
from serac.domain.seismic import SeismicTrace, Sncl, TraceEncoding
from serac.errors import SeracError
from serac.ports.bus import MessageBus, Received
from serac.ports.clock import Clock, WallClock
from serac.streaming.stage import Sent, Stage, UnusableMessageError, all_of

STUB_MARKER = "STUB — replaced in Prompt 2."
DETECTOR_NAME = "lp-sp-ratio-stub"
DETECTOR_VERSION = "0.1.0"

HOLD_S = 600.0
"""Of each run, so many seconds are kept behind its newest sample. A guess: a record that is late
by up to this less the buffer still finds all around it."""
MAX_HELD_S = 3 * HOLD_S
"""Of all runs of a stream together. Beyond it the run that got a record longest ago is dropped."""
MAX_RUNS = 64
MAX_RATES = 4
"""Of each stream, samples of so many sampling rates are held."""
FIRED_KEPT = 1000
"""Of each stream, so many times of detections are kept."""
ANSWERS_KEPT = 1000
"""Messages on which the stub fired, whose answer it gives again if they are handled again."""
HISTORY_KEPT = 10_000
"""Of all streams together. Each takes some 400 bytes, and twelve streams make 180,000 a day."""
GIVEN_UP_LOOK = 10_000
PENDING_AT_MOST = 1000
LOG_EVERY = 100
"""Of each kind of odd record the first is logged, and then each hundredth."""

logger = logging.getLogger(__name__)


class DetectorStubError(SeracError):
    """The stub refused an input."""


class UndecodableChunkError(DetectorStubError, UnusableMessageError):
    """The chunk's bytes are not waveform data. Reading them again will not change that."""


SYNTHETIC_ALLOWED = (
    "SYNTHETIC INPUT IS ALLOWED HERE: this may come from waveforms made in code and not from an "
    "observation."
)
"""Starts the notes of such a detection, and the alert about it repeats the notes."""


class SyntheticInputRefusedError(DetectorStubError, UnusableMessageError):
    """A synthetic chunk reached the detector without `allow_synthetic`. It stays synthetic."""


class NotAChunkError(DetectorStubError, UnusableMessageError):
    """The message is not a waveform chunk at all."""


class DetectorStubConfig(BaseModel):
    """Parameters of the placeholder; every value is a stated assumption, none is tuned."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    buffer_seconds: float = Field(default=120.0, gt=0)
    min_fill_seconds: float = Field(
        default=60.0, gt=0, description="No ratio is computed before this much data is buffered."
    )
    lp_band_hz: tuple[float, float] = (0.02, 0.1)
    sp_band_hz: tuple[float, float] = (1.0, 10.0)
    threshold: float = Field(
        default=10.0, gt=0, description="PLACEHOLDER: untuned; not a calibrated trigger level."
    )
    cooldown_seconds: float = Field(default=300.0, ge=0)
    gap_tolerance_samples: float = Field(
        default=1.5, gt=0, description="A jump larger than this many samples is a hole."
    )
    allow_synthetic: bool = False

    def as_params(self) -> dict[str, float | int | str | bool]:
        return {
            "buffer_seconds": self.buffer_seconds,
            "min_fill_seconds": self.min_fill_seconds,
            "lp_band_hz": f"{self.lp_band_hz[0]}-{self.lp_band_hz[1]}",
            "sp_band_hz": f"{self.sp_band_hz[0]}-{self.sp_band_hz[1]}",
            "threshold": self.threshold,
            "threshold_is_placeholder": True,
            "cooldown_seconds": self.cooldown_seconds,
            "gap_tolerance_samples": self.gap_tolerance_samples,
            "allow_synthetic": self.allow_synthetic,
        }


def _order(message_id: str) -> tuple[int, ...]:
    """The bus numbers its messages `<number>-<number>`, going up."""
    return tuple(int(part) for part in message_id.split("-"))


def _detection_id(stream: str, end_utc: datetime) -> str:
    return f"{DETECTOR_NAME}/{stream}/{end_utc.isoformat()}"


_Said = tuple[str | None, str, datetime]
"""Replay run, stream and the time at which it fired."""


def _said(envelope: Envelope[BaseModel]) -> _Said | None:
    payload = envelope.payload
    if isinstance(payload, DetectionCandidate) and payload.detector == DETECTOR_NAME:
        return envelope.replay_run_id, payload.sncl.key, payload.detected_at_stream_utc
    return None


class _SentDetections(Sent):
    """The stub's detections that are on the bus already."""

    def __init__(self) -> None:
        super().__init__(topics.DETECTIONS, _said)

    def near(
        self, bus: MessageBus, envelope: Envelope[BaseModel], cooldown_seconds: float
    ) -> tuple[str, datetime] | None:
        """The number and time of one of the same stream that fired within the cooldown of
        `envelope`."""
        if (there := self.number(bus, envelope)) is not None and (own := _said(envelope)):
            return there, own[2]
        if (wanted := _said(envelope)) is None:
            return None
        run, stream, when = wanted
        for key, number in self._numbers.items():
            if (
                isinstance(key, tuple)
                and key[:2] == (run, stream)
                and abs((key[2] - when).total_seconds()) < cooldown_seconds
                and not bus.missing(self.topic, [number])
            ):
                return number, key[2]
        return None


@dataclass(frozen=True)
class RatioSample:
    """One computed ratio, kept for the replay report and the golden test."""

    sncl: str
    window_start_utc: datetime
    window_end_utc: datetime
    n_samples: int
    sampling_rate_hz: float
    lp_energy: float
    sp_energy: float
    ratio: float
    fired: bool


@dataclass
class _Piece:
    """Samples of one record that stand side by side in time. A record may be cut into several."""

    start_utc: datetime
    end_utc: datetime
    samples: np.ndarray
    trace_id: str
    record_npts: int
    arrived: int
    """The number of the last record that touched it."""
    since_utc: datetime
    """Of the first sample since the last hole before it."""
    ids: list[str] = field(default_factory=list)
    """The records that the window ending here names."""
    held: int = 0
    """So many samples that window has."""
    joined: bool = False
    """Whether it follows on the piece before it, without a hole."""


@dataclass
class _Stretch:
    """A run of a channel as a new run of the stage works it out, from the headers only."""

    start_utc: datetime
    end_utc: datetime
    touched: int
    records: list[tuple[int, SeismicTrace, str | None]] = field(default_factory=list)
    seen: dict[tuple[datetime, int], str] = field(default_factory=dict)
    """By start and length, the digest of the record that came last."""


def _what_is_held(
    stretches: list[_Stretch],
    order: int,
    chunk: SeismicTrace,
    run: str | None,
    tolerance: float,
) -> None:
    """Take one header into the stretches of its channel, by the rules of `_Channel.trim`. What
    no running stage would hold any more is not read back."""
    sample = timedelta(seconds=1.0 / chunk.sampling_rate_hz)
    start, end = chunk.start_time_utc, chunk.end_time_utc
    slack = (1 + tolerance) * sample
    near = [x for x in stretches if x.start_utc - slack <= end and start <= x.end_utc + slack]
    key = (start, chunk.npts)
    # A repeat is read again, because it may put back what another record replaced in between.
    # Only for which run was used longest ago it does not count.
    repeat = any(x.seen.get(key) == chunk.data_sha256 for x in near)
    into = near[0] if near else _Stretch(start, end, order)
    if not near:
        stretches.append(into)
    for other in near[1:]:
        into.start_utc = min(into.start_utc, other.start_utc)
        into.end_utc = max(into.end_utc, other.end_utc)
        into.records += other.records
        into.seen |= other.seen
        stretches.remove(other)
    into.start_utc, into.end_utc = min(into.start_utc, start), max(into.end_utc, end)
    if not repeat:
        into.touched = order
    into.records.append((order, chunk, run))
    into.seen[key] = chunk.data_sha256
    oldest = into.end_utc - timedelta(seconds=HOLD_S)
    if into.start_utc < oldest:
        into.start_utc = oldest
        into.records = [r for r in into.records if r[1].end_time_utc >= oldest]
        into.seen = {(r[1].start_time_utc, r[1].npts): r[1].data_sha256 for r in into.records}
    held_s = sum((x.end_utc - x.start_utc).total_seconds() for x in stretches)
    while len(stretches) > 1 and (len(stretches) > MAX_RUNS or held_s > MAX_HELD_S):
        gone = min((x for x in stretches if x is not into), key=lambda x: x.touched)
        held_s -= (gone.end_utc - gone.start_utc).total_seconds()
        stretches.remove(gone)


@dataclass
class _Channel:
    """What is held of one stream at one sampling rate."""

    sampling_rate_hz: float
    tolerance: float
    """In samples."""
    pieces: list[_Piece] = field(default_factory=list)
    """In the order of their time. No two share more than `tolerance` of it."""
    touched: int = 0

    def seconds(self, samples: float) -> timedelta:
        return timedelta(seconds=samples / self.sampling_rate_hz)

    def follows(self, before: _Piece, after: _Piece) -> bool:
        jump = (after.start_utc - before.end_utc).total_seconds() * self.sampling_rate_hz - 1
        return abs(jump) <= self.tolerance

    def run_of(self, index: int) -> tuple[int, int]:
        """The first and the last piece of the run that holds piece `index`."""
        first = last = index
        while first > 0 and self.pieces[first].joined:
            first -= 1
        while last + 1 < len(self.pieces) and self.pieces[last + 1].joined:
            last += 1
        return first, last

    def _add(self, piece: _Piece) -> None:
        at = bisect_left(self.pieces, piece.start_utc, key=lambda p: p.start_utc)
        self.pieces.insert(at, piece)

    def _part(self, whole: _Piece, first: int, stop: int) -> _Piece:
        """Samples `first` up to `stop` of `whole`."""
        return _Piece(
            start_utc=whole.start_utc + self.seconds(first),
            end_utc=whole.end_utc
            if stop == whole.samples.size
            else whole.start_utc + self.seconds(stop - 1),
            samples=whole.samples[first:stop],
            trace_id=whole.trace_id,
            record_npts=whole.record_npts,
            arrived=whole.arrived,
            since_utc=whole.since_utc,
        )

    def put(
        self, chunk: SeismicTrace, samples: np.ndarray, number: int
    ) -> tuple[list[_Piece], int]:
        """Take one record. Returns the pieces that it made, or that now end where it ends, and
        how many held samples it replaced by other ones."""
        new = _Piece(
            start_utc=chunk.start_time_utc,
            end_utc=chunk.end_time_utc,
            samples=samples,
            trace_id=chunk.trace_id,
            record_npts=int(samples.size),
            arrived=number,
            since_utc=chunk.start_time_utc,
        )
        n, rate = samples.size, self.sampling_rate_hz
        covered = np.zeros(n, dtype=bool)
        replaced = 0
        margin = self.seconds(1.0)
        for held in list(self.pieces):
            if held.end_utc < new.start_utc - margin or held.start_utc > new.end_utc + margin:
                continue
            offset = round((held.start_utc - new.start_utc).total_seconds() * rate)
            first, stop = max(0, offset), min(n, offset + held.samples.size)
            shared = stop - first
            # As far as one sample a record that begins early only follows on, as it always did.
            # But a held stretch that lies wholly inside it, however short, is not passed over:
            # the record would be added around it, and that cuts the run.
            inside = shared == held.samples.size and (offset == 0 or (first > 0 and stop < n))
            if shared <= 0 or (shared <= self.tolerance and shared < n and not inside):
                continue
            here = held.samples[first - offset : stop - offset]
            if np.array_equal(samples[first:stop], here, equal_nan=True):
                covered[first:stop] = True
                continue
            replaced += shared
            at = self.pieces.index(held)
            del self.pieces[at]
            if at < len(self.pieces):
                self.pieces[at].held = 0  # what follows is worked out anew
            if first > offset:
                self._add(self._part(held, 0, first - offset))
            if stop - offset < held.samples.size:
                self._add(self._part(held, stop - offset, held.samples.size))
        touched: list[_Piece] = []
        edges = np.flatnonzero(np.diff(np.concatenate([[True], covered, [True]]).astype(np.int8)))
        for first, stop in zip(edges[::2], edges[1::2], strict=True):
            # One sample left over beside held ones can be rounding, of a clock that drifts. It
            # would lie inside a held piece and cut its run. Without it there is no hole.
            piece = new if (first, stop) == (0, n) else self._part(new, int(first), int(stop))
            if stop - first <= self.tolerance and covered.any() and self._within(piece.start_utc):
                continue
            self._add(piece)
            touched.append(piece)
        if covered[-1] and (ends_here := self._cut_at(new.end_utc)) is not None:
            touched.append(ends_here)
        touched = self._unnest(touched)
        if touched:
            self.touched = number
            for piece in touched:
                piece.arrived = number
        return touched, replaced

    def _unnest(self, touched: list[_Piece]) -> list[_Piece]:
        """No piece is left lying wholly inside another. Rounding can put a short one there, and
        a piece inside another cuts its run. What it covered is covered still."""
        half = self.seconds(0.5)
        gone: set[int] = set()
        index = 1
        while index < len(self.pieces):
            before, after = self.pieces[index - 1], self.pieces[index]
            if after.end_utc <= before.end_utc + half:
                inner = index
            elif after.start_utc <= before.start_utc + half:
                inner = index - 1
            else:
                index += 1
                continue
            gone.add(id(self.pieces.pop(inner)))
            if inner < len(self.pieces):
                self.pieces[inner].held = 0  # what follows it is worked out anew
            index = max(1, index - 1)
        return [p for p in touched if id(p) not in gone]

    def _within(self, when: datetime) -> bool:
        """Whether something held covers this time, to half a sample."""
        half = self.seconds(0.5)
        return any(p.start_utc - half <= when <= p.end_utc + half for p in self.pieces)

    def _cut_at(self, end_utc: datetime) -> _Piece | None:
        """A window ends with every record that came, also with one whose end lies inside a held
        piece. The piece is cut there, so that the window can be looked at."""
        for index, held in enumerate(self.pieces):
            if not held.start_utc <= end_utc < held.end_utc - self.seconds(self.tolerance):
                continue
            stop = round((end_utc - held.start_utc).total_seconds() * self.sampling_rate_hz) + 1
            if not 0 < stop < held.samples.size:
                return None
            head, tail = self._part(held, 0, stop), self._part(held, stop, held.samples.size)
            head.end_utc = end_utc
            self.pieces[index : index + 1] = [head, tail]
            return head
        return None

    def chain(self, max_samples: int) -> None:
        """Work out anew, for each piece, since when its run holds and what its window names."""
        # A piece that is new has no window yet. All before the first of them stays as it was.
        changed = next((i for i, p in enumerate(self.pieces) if not p.held), len(self.pieces))
        before: _Piece | None = self.pieces[changed - 1] if changed else None
        for piece in self.pieces[changed:]:
            piece.joined = before is not None and self.follows(before, piece)
            if before is not None and piece.joined:
                piece.since_utc = before.since_utc
                ids = before.ids
                if not ids or ids[-1] != piece.trace_id:
                    ids = [*ids, piece.trace_id]
                held = before.held + piece.samples.size
            else:
                # The head of a run that was trimmed keeps the older time.
                piece.since_utc = min(piece.since_utc, piece.start_utc)
                ids, held = [piece.trace_id], piece.samples.size
            if held > max_samples:
                held = max_samples
                # Keep only the ids that can still overlap the window.
                ids = ids[-max(1, math.ceil(max_samples / max(piece.record_npts, 1)) + 1) :]
            piece.ids, piece.held = ids, held
            before = piece

    def window(self, index: int) -> tuple[datetime, np.ndarray]:
        """The start and the samples of the window that ends with piece `index`."""
        left = self.pieces[index].held
        parts: list[np.ndarray] = []
        while True:
            piece = self.pieces[index]
            skip = max(0, piece.samples.size - left)
            parts.append(piece.samples[skip:])
            left -= piece.samples.size - skip
            if left <= 0 or index == 0:
                return piece.start_utc + self.seconds(skip), np.concatenate(parts[::-1])
            index -= 1

    def trim(self) -> float:
        """Forget what is too old or too much. Returns the seconds of runs that were dropped."""
        runs: list[list[_Piece]] = []
        for piece in self.pieces:
            if runs and piece.joined:
                runs[-1].append(piece)
            else:
                runs.append([piece])
        oldest = timedelta(seconds=HOLD_S)
        runs = [[p for p in run if run[-1].end_utc - p.end_utc <= oldest] for run in runs]
        rate = self.sampling_rate_hz
        sizes = [sum(p.samples.size for p in run) / rate for run in runs]
        touched = [max(p.arrived for p in run) for run in runs]
        dropped: set[int] = set()
        held_s, count = sum(sizes), len(runs)
        # Never the run that got a record last.
        for index in sorted(range(len(runs)), key=lambda i: touched[i])[:-1]:
            if count <= MAX_RUNS and held_s <= MAX_HELD_S:
                break
            dropped.add(index)
            held_s, count = held_s - sizes[index], count - 1
        for run in runs:
            run[0].joined = False  # also where its older part was trimmed away
        self.pieces = [p for i, run in enumerate(runs) if i not in dropped for p in run]
        return sum(sizes[i] for i in dropped)

    def held_since(self, newest: datetime) -> datetime | None:
        """Since when it holds, without a hole, what ends at `newest`."""
        half = self.seconds(0.5)
        for piece in reversed(self.pieces):
            if piece.start_utc - half <= newest <= piece.end_utc + half:
                return piece.since_utc
        return None


def band_energy(freqs: np.ndarray, power: np.ndarray, band: tuple[float, float]) -> float:
    lo, hi = band
    mask = (freqs >= lo) & (freqs <= hi)
    return float(power[mask].sum())


def lp_sp_ratio(
    samples: np.ndarray,
    sampling_rate_hz: float,
    *,
    lp_band: tuple[float, float],
    sp_band: tuple[float, float],
) -> tuple[float, float, float]:
    """(lp_energy, sp_energy, ratio) of a Hann-windowed, demeaned window."""
    x = np.asarray(samples, dtype=np.float64)
    x = x - x.mean()
    window = np.hanning(x.size)
    spectrum = np.fft.rfft(x * window)
    power = np.abs(spectrum) ** 2
    freqs = np.fft.rfftfreq(x.size, d=1.0 / sampling_rate_hz)
    lp = band_energy(freqs, power, lp_band)
    sp = band_energy(freqs, power, sp_band)
    ratio = lp / sp if sp > 0 else float("inf") if lp > 0 else 0.0
    return lp, sp, ratio


def decode_samples(chunk: SeismicTrace) -> np.ndarray:
    """The samples of one chunk; `UndecodableChunkError` when its bytes are not what it says."""
    try:
        if chunk.encoding == TraceEncoding.float32le:
            return np.frombuffer(chunk.data, dtype="<f4").astype(np.float64)
        return np.asarray(chunk_to_trace(chunk).data, dtype=np.float64)
    except Exception as exc:  # ObsPy raises whatever its reader happened to hit
        raise UndecodableChunkError(f"{chunk.trace_id}: cannot decode: {exc}") from exc


class DetectorStub(Stage):
    """`serac.waveforms` -> `serac.detections`. See the module docstring: this is a stub."""

    name = "detector-stub"
    input_topic = topics.WAVEFORMS
    group = "detector"
    keeps_signal = True

    def __init__(
        self, config: DetectorStubConfig | None = None, *, clock: Clock | None = None
    ) -> None:
        self.config = config or DetectorStubConfig()
        self.clock = clock or WallClock()
        self._channels: dict[tuple[str | None, str, float], _Channel] = {}
        """By replay run, stream and sampling rate."""
        self._fired: dict[tuple[str | None, str], list[datetime]] = {}
        """By replay run and stream, the ends of the windows that fired, in order of time."""
        self.history: deque[RatioSample] = deque(maxlen=HISTORY_KEPT)
        """The last ratios, oldest first. Only the golden test and a person who looks use them."""
        self.detections = 0
        self.chunks_seen = 0
        self.gap_resets = 0
        """Records that left a hole before them."""
        self.repeated = 0
        """Records of which every sample was held already."""
        self.late = 0
        """Records that were older than the newest held of their stream, and brought samples."""
        self.replaced = 0
        """Records that put other samples where some were held."""
        self.dropped_s = 0.0
        """Seconds of runs that were dropped to make room."""
        self._records = 0
        self._apart: set[tuple[str | None, str]] = set()
        """Streams whose last record fitted on nothing and was not the newest."""
        self._answers: dict[str, DetectionCandidate] = {}
        self._sent = _SentDetections()

    # --- buffer management ----------------------------------------------------------------

    def _note(self, kind: str, count: int, chunk: SeismicTrace) -> None:
        if count == 1 or count % LOG_EVERY == 0:
            logger.warning("%s: a record %s (%d so far)", chunk.sncl.key, kind, count)

    def _remember_fired(self, run: str | None, stream: str, when: datetime) -> None:
        fired = self._fired.setdefault((run, stream), [])
        fired.insert(bisect_left(fired, when), when)
        if len(fired) > FIRED_KEPT:
            del fired[0]

    def _quiet(self, run: str | None, stream: str, end_utc: datetime) -> bool:
        """Whether a detection lies within the cooldown of `end_utc`, before or after it."""
        fired = self._fired.get((run, stream), [])
        at = bisect_left(fired, end_utc)
        return any(
            abs((end_utc - when).total_seconds()) < self.config.cooldown_seconds
            for when in fired[max(0, at - 1) : at + 1]
        )

    def _take(
        self, chunk: SeismicTrace, samples: np.ndarray, run: str | None
    ) -> tuple[_Channel, list[_Piece]]:
        """Put one record where it belongs; say which pieces it made."""
        stream, rate = chunk.sncl.key, chunk.sampling_rate_hz
        ends = [
            c.pieces[-1].end_utc
            for (r, s, _), c in self._channels.items()
            if (r, s) == (run, stream) and c.pieces
        ]
        newest = max(ends, default=None)
        channel = self._channels.get((run, stream, rate))
        if channel is None:
            channel = _Channel(rate, self.config.gap_tolerance_samples)
        self._records += 1
        touched, replaced = channel.put(chunk, samples, self._records)
        self._apart.discard((run, stream))
        if replaced:
            self.replaced += 1
            self._note("had other samples for a time that was held", self.replaced, chunk)
        if not touched:
            self.repeated += 1
            self._note("had nothing new in it", self.repeated, chunk)
            return channel, []
        self._channels[(run, stream, rate)] = channel
        channel.chain(round(self.config.buffer_seconds * rate))
        late = newest is not None and chunk.end_time_utc < newest
        if late:
            self.late += 1
            self._note("was older than the newest held", self.late, chunk)
        index = {id(p): i for i, p in enumerate(channel.pieces)}
        at = min(index[id(p)] for p in touched)
        first, last = channel.run_of(at)
        if newest is not None and first == at and (not late or first == last):
            self.gap_resets += 1
            if late:
                self._apart.add((run, stream))
        return channel, touched

    def held_since(
        self, envelope: Envelope[BaseModel], newest: datetime | None = None
    ) -> datetime | None:
        """None also where the record fitted on nothing and was not the newest: that is a hole."""
        chunk = envelope.payload
        if not isinstance(chunk, SeismicTrace):
            return None
        run, stream = envelope.replay_run_id, chunk.sncl.key
        channel = self._channels.get((run, stream, chunk.sampling_rate_hz))
        if channel is None or (run, stream) in self._apart:
            return None
        return channel.held_since(newest or chunk.end_time_utc)

    def _trim(self, channel: _Channel, run: str | None, stream: str) -> None:
        self.dropped_s += channel.trim()
        same = [k for k in self._channels if k[:2] == (run, stream)]
        for key in sorted(same, key=lambda k: self._channels[k].touched)[:-MAX_RATES]:
            del self._channels[key]

    def recall(self, bus: MessageBus, beat: Callable[[], None]) -> None:
        """Fill the buffers again with the records that an earlier run finished, and take from what
        it published when each stream fired. Nothing is decided here: it only lets a new run
        decide about the record in hand as the old one would have.

        The headers of all that the bus holds are gone through by the rules by which a running
        stage forgets, and only the records that it would still hold are read back. So neither
        another stream, a replay nor a long backfill pushes a live stretch out."""
        delivered = bus.last_delivered(self.input_topic, self.group)
        if delivered is None:
            return
        open_ids = {
            e.message_id
            for e in bus.pending_entries(self.input_topic, self.group, count=PENDING_AT_MOST)
        }
        for stored in all_of(bus, topics.DETECTIONS):
            if stored.envelope is not None:
                payload = stored.envelope.payload
                if isinstance(payload, DetectionCandidate) and payload.detector == DETECTOR_NAME:
                    self._remember_fired(
                        stored.envelope.replay_run_id,
                        payload.sncl.key,
                        payload.detected_at_stream_utc,
                    )
        # A record that was given up may be one that kills whoever reads it.
        given_up = {d.message_id for d in bus.dead_letters(self.input_topic, count=GIVEN_UP_LOOK)}
        left_out = given_up | open_ids
        tolerance = self.config.gap_tolerance_samples
        channels: dict[tuple[str | None, str, float], list[_Stretch]] = {}
        for number, stored in enumerate(all_of(bus, self.input_topic)):
            if number % 100 == 0:
                beat()
            if _order(stored.message_id) > _order(delivered):
                break
            if stored.envelope is None or stored.message_id in left_out:
                continue
            chunk = stored.envelope.payload
            if not isinstance(chunk, SeismicTrace) or (
                chunk.is_synthetic and not self.config.allow_synthetic
            ):
                continue
            run = stored.envelope.replay_run_id
            key = (run, chunk.sncl.key, chunk.sampling_rate_hz)
            _what_is_held(channels.setdefault(key, []), number, chunk, run, tolerance)
        held = sorted(
            (r for stretches in channels.values() for x in stretches for r in x.records),
            key=lambda r: r[0],
        )
        # What was counted of these records was counted by the run that took them.
        counted = self.gap_resets, self.repeated, self.late, self.replaced, self.dropped_s
        for number, (_, chunk, run) in enumerate(held):
            if number % 100 == 0:
                beat()
            try:
                channel, touched = self._take(chunk, decode_samples(chunk), run)
                if touched:
                    self._trim(channel, run, chunk.sncl.key)
            except Exception:  # what one record does must not end every later run, too
                self._channels.pop((run, chunk.sncl.key, chunk.sampling_rate_hz), None)
        self.gap_resets, self.repeated, self.late, self.replaced, self.dropped_s = counted

    def sent_before(self, bus: MessageBus, envelope: Envelope[BaseModel]) -> str | None:
        """Another copy of this stage may have said it: two that run at once do not know what the
        other has fired. The bus does. Two that publish at the same instant are not seen."""
        found = self._sent.near(bus, envelope, self.config.cooldown_seconds)
        if found is None:
            return None
        number, when = found
        if (own := _said(envelope)) is not None and own[2] != when:
            # The quiet runs from what was said, not from what this copy would have said.
            fired = self._fired.get(own[:2], [])
            if own[2] in fired:
                fired.remove(own[2])
            if when not in fired:
                self._remember_fired(own[0], own[1], when)
        return number

    # --- stage ------------------------------------------------------------------------------

    def _look(
        self, channel: _Channel, index: int, chunk: SeismicTrace, run: str | None
    ) -> DetectionCandidate | None:
        """The rule, on the window that ends with piece `index`."""
        piece = channel.pieces[index]
        rate = channel.sampling_rate_hz
        if piece.held / rate < self.config.min_fill_seconds:
            return None
        window_start, samples = channel.window(index)
        lp, sp, ratio = lp_sp_ratio(
            samples, rate, lp_band=self.config.lp_band_hz, sp_band=self.config.sp_band_hz
        )
        stream = chunk.sncl.key
        fired = bool(
            np.isfinite(ratio)
            and ratio > self.config.threshold
            and not self._quiet(run, stream, piece.end_utc)
        )
        self.history.append(
            RatioSample(
                sncl=stream,
                window_start_utc=window_start,
                window_end_utc=piece.end_utc,
                n_samples=int(samples.size),
                sampling_rate_hz=rate,
                lp_energy=lp,
                sp_energy=sp,
                ratio=ratio,
                fired=fired,
            )
        )
        if not fired:
            return None
        self._remember_fired(run, stream, piece.end_utc)
        self.detections += 1
        return DetectionCandidate(
            detection_id=_detection_id(stream, piece.end_utc),
            sncl=Sncl.model_validate(chunk.sncl.model_dump()),
            detector=DETECTOR_NAME,
            detector_version=DETECTOR_VERSION,
            window_start_utc=window_start,
            window_end_utc=piece.end_utc,
            detected_at_stream_utc=piece.end_utc,
            score=ratio,
            threshold=self.config.threshold,
            features={
                "lp_energy": lp,
                "sp_energy": sp,
                "n_samples": float(samples.size),
                "sampling_rate_hz": rate,
                "sp_band_upper_effective_hz": min(self.config.sp_band_hz[1], rate / 2),
            },
            source_location=None,
            is_stub=True,
            input_trace_ids=list(piece.ids),
            notes=(
                (f"{SYNTHETIC_ALLOWED} " if self.config.allow_synthetic else "")
                + f"{STUB_MARKER} Placeholder LP/SP energy ratio with an untuned threshold; "
                "no discriminator, no location, no validated performance."
            ),
        )

    def evaluate(self, chunk: SeismicTrace, run: str | None = None) -> DetectionCandidate | None:
        """Ingest one chunk; return a candidate when the placeholder fires.

        Every window that the record changed is looked at, oldest first, and at most one
        candidate is returned. A second one would need a record longer than the cooldown less
        the buffer, 180 s: then it is not looked for."""
        if chunk.is_synthetic and not self.config.allow_synthetic:
            raise SyntheticInputRefusedError(
                f"chunk {chunk.trace_id} is synthetic; DetectorStub(allow_synthetic=True) "
                "is required to process it"
            )
        self.chunks_seen += 1
        channel, touched = self._take(chunk, decode_samples(chunk), run)
        if not touched:
            return None
        starts = min(p.start_utc for p in touched)
        reach = max(p.end_utc for p in touched) + timedelta(seconds=self.config.buffer_seconds)
        index = next(i for i, p in enumerate(channel.pieces) if p is touched[0])
        first, last = channel.run_of(index)
        found = None
        for i in range(first, last + 1):
            if not starts <= channel.pieces[i].end_utc <= reach:
                continue
            found = self._look(channel, i, chunk, run)
            if found is not None:
                break
        self._trim(channel, run, chunk.sncl.key)
        return found

    def process(self, received: Received) -> list[Envelope[BaseModel]]:
        chunk = received.envelope.payload
        if not isinstance(chunk, SeismicTrace):
            raise NotAChunkError(
                f"expected SeismicTrace on {self.input_topic}, got {type(chunk).__name__}"
            )
        candidate = self._answers.get(received.envelope.message_id) or self.evaluate(
            chunk, received.envelope.replay_run_id
        )
        if candidate is None:
            return []
        self._answers[received.envelope.message_id] = candidate
        if len(self._answers) > ANSWERS_KEPT:
            del self._answers[next(iter(self._answers))]
        return [
            wrap(
                candidate,
                topic=topics.DETECTIONS,
                producer=self.name,
                stream_time_utc=candidate.detected_at_stream_utc,
                causation_id=received.envelope.message_id,
                replay_run_id=received.envelope.replay_run_id,
                produced_at_utc=self.clock.now(),
            )
        ]
