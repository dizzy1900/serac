"""STUB — replaced in Prompt 2.

A placeholder long-period / short-period energy-ratio filter that stands in for the real
single-force discriminator. It exists to prove that `SeismicTrace` chunks flow through the
bus into `DetectionCandidate`s and on to CAP; it has **no** validated detection performance,
no discriminator, and never emits a source location (`DetectionCandidate.source_location` is
typed `None`).

What it computes, per SNCL: a 120 s ring buffer of samples is Hann-windowed and transformed
with `numpy.fft.rfft`; the summed power in 0.02-0.1 Hz (long period) is divided by the summed
power in 1-10 Hz (short period, clipped at Nyquist). When the ratio exceeds `threshold` and
the channel is not in cooldown, one candidate is emitted. `threshold = 10.0` is a stated
placeholder: it was **not** tuned on any event, and whether it fires on the committed Chamoli
or Langtang fixtures is an observation the replay report records, not a target. Synthetic
chunks are refused unless `allow_synthetic` is set, so a plumbing test cannot masquerade as an
observation-driven detection.
"""

from __future__ import annotations

from collections import Counter, deque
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

REMEMBERED = 5000
"""Of each stream, so many records are known again if they come a second time."""
ANSWERS_KEPT = 1000
"""Messages on which the stub fired, whose answer it gives again if they are handled again."""
GIVEN_UP_LOOK = 10_000
PENDING_AT_MOST = 1000


class DetectorStubError(SeracError):
    """The stub refused an input."""


class UndecodableChunkError(DetectorStubError, UnusableMessageError):
    """The chunk's bytes are not waveform data. Reading them again will not change that."""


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
        default=1.5, gt=0, description="A jump larger than this many samples resets the buffer."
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


_Identity = tuple[datetime, int, float, str, str | None]


def _identity(chunk: SeismicTrace, run: str | None) -> _Identity:
    """A replayed record is another one than the same record as it came live."""
    return chunk.start_time_utc, chunk.npts, chunk.sampling_rate_hz, chunk.data_sha256, run


def _order(message_id: str) -> tuple[int, ...]:
    """The bus numbers its messages `<number>-<number>`, going up."""
    return tuple(int(part) for part in message_id.split("-"))


def _detection_id(stream: str, end_utc: datetime) -> str:
    return f"{DETECTOR_NAME}/{stream}/{end_utc.isoformat()}"


def _said(envelope: Envelope[BaseModel]) -> tuple[str | None, str] | None:
    payload = envelope.payload
    if isinstance(payload, DetectionCandidate):
        return envelope.replay_run_id, payload.detection_id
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
class _ChannelState:
    sampling_rate_hz: float
    start_utc: datetime
    since_utc: datetime
    """Of the first sample since the last hole. The buffer holds only the newest of them."""
    samples: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float64))
    trace_ids: list[str] = field(default_factory=list)
    last_fired_utc: datetime | None = None
    gaps: int = 0

    @property
    def end_utc(self) -> datetime:
        if self.samples.size == 0:
            return self.start_utc
        return self.start_utc + timedelta(seconds=(self.samples.size - 1) / self.sampling_rate_hz)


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

    def __init__(
        self, config: DetectorStubConfig | None = None, *, clock: Clock | None = None
    ) -> None:
        self.config = config or DetectorStubConfig()
        self.clock = clock or WallClock()
        self._channels: dict[str, _ChannelState] = {}
        self.history: list[RatioSample] = []
        self.detections = 0
        self.chunks_seen = 0
        self.gap_resets = 0
        self.repeated = 0
        self._taken: dict[str, dict[_Identity, None]] = {}
        """Of each stream the records taken last, oldest first."""
        self._answers: dict[str, DetectionCandidate] = {}
        self._sent = Sent(topics.DETECTIONS, _said)

    # --- buffer management ----------------------------------------------------------------

    def _remember(self, chunk: SeismicTrace, run: str | None) -> None:
        taken = self._taken.setdefault(chunk.sncl.key, {})
        taken[_identity(chunk, run)] = None
        if len(taken) > REMEMBERED:
            del taken[next(iter(taken))]

    def _knows(self, chunk: SeismicTrace, run: str | None) -> bool:
        """A record that the buffer holds is not taken again: it would not fit on, so the buffer
        would be emptied, and a long one could fire a second time. One that the buffer no longer
        holds is taken as any late record: it may be what joins the two sides of a filled hole."""
        state = self._channels.get(chunk.sncl.key)
        if state is None or _identity(chunk, run) not in self._taken.get(chunk.sncl.key, {}):
            return False
        slack = timedelta(seconds=self.config.gap_tolerance_samples / state.sampling_rate_hz)
        # One that ends where the buffer begins is not in it. A new run would not know it either.
        return state.start_utc <= chunk.end_time_utc <= state.end_utc + slack

    def held_since(self, envelope: Envelope[BaseModel]) -> datetime | None:
        chunk = envelope.payload
        if not isinstance(chunk, SeismicTrace):
            return None
        state = self._channels.get(chunk.sncl.key)
        return None if state is None else state.since_utc

    def _append(self, chunk: SeismicTrace, samples: np.ndarray) -> _ChannelState:
        key = chunk.sncl.key
        state = self._channels.get(key)
        if state is not None:
            expected = state.end_utc + timedelta(seconds=1.0 / state.sampling_rate_hz)
            jump_samples = abs(
                (chunk.start_time_utc - expected).total_seconds() * state.sampling_rate_hz
            )
            if (
                chunk.sampling_rate_hz != state.sampling_rate_hz
                or jump_samples > self.config.gap_tolerance_samples
            ):
                state = None
                self.gap_resets += 1
        if state is None:
            state = _ChannelState(
                sampling_rate_hz=chunk.sampling_rate_hz,
                start_utc=chunk.start_time_utc,
                since_utc=chunk.start_time_utc,
            )
            self._channels[key] = state
        state.samples = np.concatenate([state.samples, samples])
        state.trace_ids.append(chunk.trace_id)
        max_samples = round(self.config.buffer_seconds * state.sampling_rate_hz)
        if state.samples.size > max_samples:
            drop = state.samples.size - max_samples
            state.samples = state.samples[drop:]
            state.start_utc = state.start_utc + timedelta(seconds=drop / state.sampling_rate_hz)
            # keep only the ids that can still overlap the buffer
            keep = max(1, int(np.ceil(max_samples / max(samples.size, 1))) + 1)
            state.trace_ids = state.trace_ids[-keep:]
        return state

    def recall(self, bus: MessageBus, beat: Callable[[], None]) -> None:
        """Fill the buffers again with the records that an earlier run finished, and remember when
        it last fired, from what it published. Nothing is decided here: the rule is untouched. It
        only lets a new run decide about the record in hand as the old one would have.

        All that the bus holds is read, and of each stream the newest records are kept that
        together span the buffer and the cooldown, so no stream can push another out."""
        delivered = bus.last_delivered(self.input_topic, self.group)
        if delivered is None:
            return
        open_ids = {
            e.message_id
            for e in bus.pending_entries(self.input_topic, self.group, count=PENDING_AT_MOST)
        }
        fired: dict[str, DetectionCandidate] = {}
        said: set[tuple[str | None, str]] = set()
        for stored in all_of(bus, topics.DETECTIONS):
            if stored.envelope is not None and stored.envelope.causation_id is not None:
                payload = stored.envelope.payload
                if isinstance(payload, DetectionCandidate) and payload.detector == DETECTOR_NAME:
                    fired[stored.envelope.causation_id] = payload
                    said.add((stored.envelope.replay_run_id, payload.detection_id))
        # A record that was given up may be one that kills whoever reads it.
        given_up = {d.message_id for d in bus.dead_letters(self.input_topic, count=GIVEN_UP_LOOK)}
        keep_s = self.config.buffer_seconds + max(
            self.config.buffer_seconds, self.config.cooldown_seconds
        )
        windows: dict[str, deque[tuple[str, SeismicTrace, str | None]]] = {}
        spans: dict[str, float] = {}
        copies: dict[str, Counter[_Identity]] = {}
        in_hand: list[DetectionCandidate] = []
        for number, stored in enumerate(all_of(bus, self.input_topic)):
            if number % 100 == 0:
                beat()
            if _order(stored.message_id) > _order(delivered):
                break
            if stored.envelope is None or stored.message_id in given_up:
                continue
            chunk = stored.envelope.payload
            if stored.message_id in open_ids:
                if (detection := fired.get(stored.envelope.message_id)) is not None:
                    in_hand.append(detection)
                continue
            if not isinstance(chunk, SeismicTrace) or (
                chunk.is_synthetic and not self.config.allow_synthetic
            ):
                continue
            key = chunk.sncl.key
            window = windows.setdefault(key, deque())
            count = copies.setdefault(key, Counter())
            run = stored.envelope.replay_run_id
            window.append((stored.envelope.message_id, chunk, run))
            # A record that came twice spans its time once, so a burst of copies pushes nothing out.
            ident = _identity(chunk, run)
            count[ident] += 1
            if count[ident] == 1:
                spans[key] = spans.get(key, 0.0) + chunk.npts / chunk.sampling_rate_hz
            while len(window) > 1:
                _, oldest, oldest_run = window[0]
                ident = _identity(oldest, oldest_run)
                alone = oldest.npts / oldest.sampling_rate_hz if count[ident] == 1 else 0.0
                if spans[key] - alone < keep_s:
                    break
                window.popleft()
                count[ident] -= 1
                spans[key] -= alone
        for window in windows.values():
            for number, (cause, chunk, run) in enumerate(window):
                if number % 100 == 0:
                    beat()
                if self._knows(chunk, run):
                    continue
                try:
                    state = self._append(chunk, decode_samples(chunk))
                    self._remember(chunk, run)
                except Exception:  # what one record does must not end every later run, too
                    self._channels.pop(chunk.sncl.key, None)
                    continue
                if (detection := fired.get(cause)) is not None:
                    state.last_fired_utc = detection.detected_at_stream_utc
                elif (run, _detection_id(chunk.sncl.key, state.end_utc)) in said:
                    # Another copy of this record fired. This one may have done so too, unheard,
                    # because its detection was on the bus: only the rule can tell.
                    measured = self._measure(state)
                    if measured is not None and measured[3]:
                        state.last_fired_utc = state.end_utc
        for detection in in_hand:  # published, and not yet acknowledged
            if found := self._channels.get(detection.sncl.key):
                found.last_fired_utc = detection.detected_at_stream_utc

    def sent_before(self, bus: MessageBus, envelope: Envelope[BaseModel]) -> str | None:
        """A copy of a record that is older than what is remembered may fire again where it did:
        that detection is on the bus already."""
        return self._sent.number(bus, envelope)

    # --- stage ------------------------------------------------------------------------------

    def _measure(self, state: _ChannelState) -> tuple[float, float, float, bool] | None:
        """The two energies, their ratio and whether the placeholder fires on this buffer. None
        while the buffer holds too little."""
        if state.samples.size / state.sampling_rate_hz < self.config.min_fill_seconds:
            return None
        lp, sp, ratio = lp_sp_ratio(
            state.samples,
            state.sampling_rate_hz,
            lp_band=self.config.lp_band_hz,
            sp_band=self.config.sp_band_hz,
        )
        in_cooldown = (
            state.last_fired_utc is not None
            and (state.end_utc - state.last_fired_utc).total_seconds()
            < self.config.cooldown_seconds
        )
        fires = bool(np.isfinite(ratio) and ratio > self.config.threshold and not in_cooldown)
        return lp, sp, ratio, fires

    def evaluate(self, chunk: SeismicTrace, run: str | None = None) -> DetectionCandidate | None:
        """Ingest one chunk; return a candidate when the placeholder fires."""
        if chunk.is_synthetic and not self.config.allow_synthetic:
            raise SyntheticInputRefusedError(
                f"chunk {chunk.trace_id} is synthetic; DetectorStub(allow_synthetic=True) "
                "is required to process it"
            )
        self.chunks_seen += 1
        if self._knows(chunk, run):
            self.repeated += 1
            return None
        state = self._append(chunk, decode_samples(chunk))
        self._remember(chunk, run)
        if (measured := self._measure(state)) is None:
            return None
        lp, sp, ratio, fired = measured
        self.history.append(
            RatioSample(
                sncl=chunk.sncl.key,
                window_start_utc=state.start_utc,
                window_end_utc=state.end_utc,
                n_samples=int(state.samples.size),
                sampling_rate_hz=state.sampling_rate_hz,
                lp_energy=lp,
                sp_energy=sp,
                ratio=ratio,
                fired=fired,
            )
        )
        if not fired:
            return None
        state.last_fired_utc = state.end_utc
        self.detections += 1
        nyquist = state.sampling_rate_hz / 2
        return DetectionCandidate(
            detection_id=_detection_id(chunk.sncl.key, state.end_utc),
            sncl=Sncl.model_validate(chunk.sncl.model_dump()),
            detector=DETECTOR_NAME,
            detector_version=DETECTOR_VERSION,
            window_start_utc=state.start_utc,
            window_end_utc=state.end_utc,
            detected_at_stream_utc=state.end_utc,
            score=ratio,
            threshold=self.config.threshold,
            features={
                "lp_energy": lp,
                "sp_energy": sp,
                "n_samples": float(state.samples.size),
                "sampling_rate_hz": state.sampling_rate_hz,
                "sp_band_upper_effective_hz": min(self.config.sp_band_hz[1], nyquist),
            },
            source_location=None,
            is_stub=True,
            input_trace_ids=list(state.trace_ids),
            notes=(
                f"{STUB_MARKER} Placeholder LP/SP energy ratio with an untuned threshold; "
                "no discriminator, no location, no validated performance."
            ),
        )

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
