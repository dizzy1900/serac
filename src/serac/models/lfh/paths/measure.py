"""How late, and how large, is an observed surface wave against its synthetic?

The estimators of `reports/lfh_paths/protocol.json`, and nothing that decides anything. Every
function takes two series on one time axis and returns numbers with the reasons they may not be
used. Delay is observed minus synthetic: positive when the observation is late.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from serac.adapters.seismic.syngine_tensor import ELEMENTARY, tensor_in_path_frame
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.waveforms import bandpass

KM_PER_DEG = 6371.0 * math.pi / 180.0
#: Wave type carried by each rotated component.
WAVE_OF = {"Z": "rayleigh", "R": "rayleigh", "T": "love"}


# --- filters and windows ------------------------------------------------------------------


def narrow_filter(data: np.ndarray, *, dt: float, period_s: float) -> np.ndarray:
    """Zero-phase Gaussian `exp(-((f - f0) / (0.1 f0))^2)` along the last axis."""
    n = data.shape[-1]
    n_fft = 2 ** math.ceil(math.log2(n + 8 * period_s / dt))
    f = np.fft.rfftfreq(n_fft, dt)
    gain = np.exp(-(((f - 1.0 / period_s) * period_s / 0.1) ** 2))
    return np.asarray(np.fft.irfft(np.fft.rfft(data, n_fft) * gain, n_fft)[..., :n], dtype=float)


def band_filter(
    data: np.ndarray, *, dt: float, config: LfhConfig, period_s: float | None
) -> np.ndarray:
    """M2's own band-pass, or the narrow filter at `period_s`; rows are filtered one by one."""
    if period_s is not None:
        return narrow_filter(data, dt=dt, period_s=period_s)
    if data.ndim == 1:
        return bandpass(data, dt=dt, config=config)
    return np.stack([bandpass(row, dt=dt, config=config) for row in data])


def signal_window(distance_deg: float, period_s: float | None = None) -> tuple[float, float]:
    """Seconds after the origin; one period of padding for a narrow band."""
    km = distance_deg * KM_PER_DEG
    pad = period_s or 0.0
    return km / 4.6 - 60.0 - pad, km / 2.4 + 120.0 + pad


@dataclass(frozen=True)
class Axis:
    """Sample `n` of every series is `start_s + n * dt` after the origin."""

    start_s: float
    dt: float
    n: int

    def slice(self, window_s: tuple[float, float]) -> tuple[int, int]:
        low = max(0, round((window_s[0] - self.start_s) / self.dt))
        high = min(self.n, round((window_s[1] - self.start_s) / self.dt) + 1)
        if high - low < 16:
            raise ValueError(f"window {window_s} does not lie on this record")
        return low, high

    def place(self, synthetic: np.ndarray) -> np.ndarray:
        """A series that starts at the origin, on this axis: zeros before, cut or padded after."""
        lead = round(-self.start_s / self.dt)
        out = np.zeros((*synthetic.shape[:-1], self.n))
        m = min(self.n - lead, synthetic.shape[-1])
        out[..., lead : lead + m] = synthetic[..., :m]
        return out


def cosine_taper(n: int, fraction: float = 0.05) -> np.ndarray:
    """Ones with a raised cosine over `fraction` of the length at each end."""
    m = max(1, round(fraction * n))
    out = np.ones(n)
    ramp = 0.5 * (1.0 - np.cos(np.pi * (np.arange(m) + 0.5) / m))
    out[:m], out[n - m :] = ramp, ramp[::-1]
    return out


# --- delay and amplitude ------------------------------------------------------------------


@dataclass(frozen=True)
class Alignment:
    """The best lag, or why there is none (`delay_s` is None then)."""

    delay_s: float | None
    correlation: float
    amplitude: float | None
    second_peak: float
    most_negative: float


def align(
    observed: np.ndarray,
    synthetic: np.ndarray,
    window: tuple[int, int],
    *,
    dt: float,
    centre_s: float = 0.0,
    half_range_s: float = 90.0,
) -> Alignment:
    """Maximum of the normalised cross-correlation inside `window`, with sub-sample refinement.

    The window stays on the observation and the synthetic slides under it, so each lag compares
    equal lengths. `amplitude` is the least-squares scale of the shifted synthetic.
    """
    low, high = window
    taper = cosine_taper(high - low)
    d = observed[low:high] * taper
    lags = np.arange(
        math.floor((centre_s - half_range_s) / dt), math.ceil((centre_s + half_range_s) / dt) + 1
    )
    reach = int(np.abs(lags).max()) + 1
    padded = np.pad(synthetic, reach)
    rows = np.lib.stride_tricks.sliding_window_view(padded, high - low)
    shifted = rows[low + reach - lags] * taper
    cross = shifted @ d
    energy = np.einsum("ij,ij->i", shifted, shifted)
    d_norm = float(np.sqrt(d @ d))
    if d_norm <= 0.0 or not (energy > 0).any():
        return Alignment(None, 0.0, None, 0.0, 0.0)
    cc = cross / np.maximum(np.sqrt(energy) * d_norm, 1e-300)
    peaks = np.nonzero((cc[1:-1] >= cc[:-2]) & (cc[1:-1] > cc[2:]))[0] + 1
    best = int(np.argmax(cc))
    negative = float(cc.min())
    if best not in peaks:
        return Alignment(None, float(cc[best]), None, 0.0, negative)
    others = [float(cc[p]) for p in peaks if p != best]
    left, mid, right = cc[best - 1], cc[best], cc[best + 1]
    curve = left - 2 * mid + right
    offset = float(0.5 * (left - right) / curve) if curve < 0 else 0.0
    step = 1 if offset >= 0 else -1
    scale = cross / np.maximum(energy, 1e-300)
    amplitude = float(scale[best] + abs(offset) * (scale[best + step] - scale[best]))
    return Alignment(
        delay_s=float((lags[best] + offset) * dt),
        correlation=float(mid - 0.25 * (left - right) * offset),
        amplitude=amplitude,
        second_peak=max(others, default=0.0),
        most_negative=negative,
    )


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2)))


def pre_event_noise(
    raw: np.ndarray,
    axis: Axis,
    noise_s: tuple[float, float],
    *,
    config: LfhConfig,
    period_s: float | None,
) -> float:
    """RMS of the pre-event samples in one band, filtered on their own (protocol 1.1.0).

    Filtering the whole record first, as 1.0.0 said, lets a long-period filter smear the
    earthquake back over the noise window: a noise-free synthetic at 8 degrees then reads a
    signal-to-noise of 3 at 100 s and could never pass.
    """
    low, high = axis.slice(noise_s)
    piece = raw[low:high] - raw[low:high].mean()
    taper = cosine_taper(piece.size)
    room = np.zeros(axis.n)
    start = (axis.n - piece.size) // 2
    room[start : start + piece.size] = piece * taper
    filtered = band_filter(room, dt=axis.dt, config=config, period_s=period_s)
    return float(np.sqrt((filtered @ filtered) / (taper @ taper)))


# --- synthetics ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """One member of an event's source ensemble."""

    label: str
    tensor: tuple[float, ...]
    elementary: np.ndarray  # (10, n), seconds after the origin
    #: False for a depth over 10 km from the tensor's own, which only the registered form of the
    #: source-dominated rule read (protocol 1.0.0).
    plausible: bool = True


def combine(elementary: np.ndarray, tensor: Sequence[float], azimuth_deg: float) -> np.ndarray:
    """(Z, R, T) rows of the response to `tensor` at `azimuth_deg`."""
    m = tensor_in_path_frame(tensor, azimuth_deg)
    out = np.zeros((3, elementary.shape[-1]))
    for index, (component, receiver) in enumerate(ELEMENTARY):
        out["ZRT".index(receiver)] += m[component] * elementary[index]
    return out


def node_ratio(
    elementary: np.ndarray, tensor: Sequence[float], azimuth_deg: float, window: tuple[int, int]
) -> np.ndarray:
    """Synthetic RMS at this azimuth over the largest at any azimuth, for Z, R and T."""
    cut = elementary[:, window[0] : window[1]]
    gram = cut @ cut.T
    out = np.zeros(3)
    grid = [azimuth_deg, *np.arange(0.0, 360.0, 5.0)]
    for c, receiver in enumerate("ZRT"):
        index = [i for i, (_, r) in enumerate(ELEMENTARY) if r == receiver]
        sub = gram[np.ix_(index, index)]
        weights = np.array(
            [
                [tensor_in_path_frame(tensor, float(a))[ELEMENTARY[i][0]] for i in index]
                for a in grid
            ]
        )
        rms = np.sqrt(np.maximum(np.einsum("ai,ij,aj->a", weights, sub, weights), 0.0))
        out[c] = rms[0] / rms.max() if rms.max() > 0 else 0.0
    return out


# --- one station and component --------------------------------------------------------------


@dataclass
class Measurement:
    """One delay and amplitude ratio, with every reason it may not be used."""

    event_id: str
    station: str
    component: str
    period_s: float | None  # None is M2's 20-150 s band
    distance_deg: float
    azimuth_deg: float
    delay_s: float | None
    amplitude_ratio: float | None
    correlation: float
    snr: float
    #: Signal to noise as protocol 1.0.0 defined it, kept so its verdict can be given too.
    snr_registered: float
    second_peak: float
    most_negative: float
    node_ratio: float
    #: Over the plausible members of the source ensemble, then over every member. None when
    #: some member has no correlation maximum at all.
    delay_half_range_s: float | None = None
    amplitude_spread: float | None = None
    delay_half_range_all_s: float | None = None
    amplitude_spread_all: float | None = None
    #: Whether the source ensemble leaves the amplitude ratio usable. Says nothing of the delay.
    amplitude_stable: bool = False
    #: A failed measurement has no usable number; an excluded one is reported and never fitted.
    failed: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)

    @property
    def wave(self) -> str:
        return WAVE_OF[self.component]

    @property
    def passing(self) -> bool:
        return not self.failed and not self.excluded


def measure_station(
    *,
    event_id: str,
    station: str,
    observed: Mapping[str, np.ndarray],
    axis: Axis,
    sources: Sequence[Source],
    distance_deg: float,
    azimuth_deg: float,
    protocol: Mapping[str, Any],
    config: LfhConfig,
    periods: Sequence[float] | None = None,
) -> list[Measurement]:
    """Every component of one record, broadband and then down the period chain.

    `sources[0]` is the nominal source; the rest only say how much a number depends on it.
    """
    data = protocol["data"]
    rules = data["quality_rules"]
    noise_s = (data["noise_window_s"]["start"], data["noise_window_s"]["end"])
    if periods is None:
        periods = data["bands"]["narrow"]["centre_periods_s"]
    placed = [axis.place(source.elementary) for source in sources]
    components = [c for c in "ZRT" if c in observed]
    centre = dict.fromkeys(components, 0.0)
    anchored = dict.fromkeys(components, False)
    out: list[Measurement] = []
    for period in (None, *sorted(periods, reverse=True)):
        window = axis.slice(signal_window(distance_deg, period))
        reference = period or rules["source_dominated_when"]["broadband_reference_period_s"]
        filtered = [band_filter(p, dt=axis.dt, config=config, period_s=period) for p in placed]
        synthetic = [
            combine(f, s.tensor, azimuth_deg) for f, s in zip(filtered, sources, strict=True)
        ]
        nodes = node_ratio(filtered[0], sources[0].tensor, azimuth_deg, window)
        for component in components:
            index = "ZRT".index(component)
            d = band_filter(observed[component], dt=axis.dt, config=config, period_s=period)
            half = 90.0 if period is None else period / 2.0
            middle = 0.0 if period is None else centre[component]
            fits = [align(d, synthetic[0][index], window, dt=axis.dt, centre_s=middle,
                          half_range_s=half)]  # fmt: skip
            best = fits[0]
            if best.delay_s is not None:
                again = 0.0 if period is None else best.delay_s
                fits += [
                    align(d, s[index], window, dt=axis.dt, centre_s=again, half_range_s=half)
                    for s in synthetic[1:]
                ]
            signal = _rms(d[window[0] : window[1]])
            noise = pre_event_noise(
                observed[component], axis, noise_s, config=config, period_s=period
            )
            leaky = _rms(d[slice(*axis.slice(noise_s))])
            snr = signal / noise if noise > 0 else 0.0
            snr_registered = signal / leaky if leaky > 0 else 0.0
            m = Measurement(
                event_id, station, component, period, distance_deg, azimuth_deg,
                best.delay_s, best.amplitude, best.correlation, snr, snr_registered,
                best.second_peak, best.most_negative, float(nodes[index]),
            )  # fmt: skip
            if best.delay_s is None:
                m.failed.append("no correlation maximum inside the search window")
            if snr < rules["min_snr"]:
                m.failed.append("signal to noise")
            if best.correlation < rules["min_correlation"]:
                m.failed.append("correlation")
            if best.second_peak >= 0.9 * best.correlation:
                m.excluded.append("cycle ambiguous")
            _judge_source(m, sources, fits, reference, rules["source_dominated_when"])
            if m.node_ratio < 0.3:
                m.excluded.append("radiation node")
            if period is not None:
                if not m.failed and best.delay_s is not None:
                    if not anchored[component] and period >= 60.0:
                        anchored[component] = True
                    if anchored[component]:
                        centre[component] = best.delay_s
                if not anchored[component]:
                    m.excluded.append("chain not anchored at 60 s or longer")
            out.append(m)
    return out


def _spread(fits: Sequence[Alignment]) -> tuple[float | None, float | None]:
    """Half-range of delay and max over min of amplitude; None when any member has no fit."""
    delays = [f.delay_s for f in fits if f.delay_s is not None]
    amplitudes = [f.amplitude for f in fits if f.amplitude is not None and f.amplitude > 0]
    if len(delays) < len(fits) or len(amplitudes) < len(fits):
        return None, None
    return (max(delays) - min(delays)) / 2.0, max(amplitudes) / min(amplitudes)


def _judge_source(
    m: Measurement,
    sources: Sequence[Source],
    fits: Sequence[Alignment],
    reference_s: float,
    rule: Mapping[str, Any],
) -> None:
    """Fill the source sensitivity and exclude a delay the source ensemble decides.

    Protocol 1.1.0 judges the two quantities apart: an unknown depth that changes the size of a
    wave does not make its arrival time unknown.
    """
    if m.delay_s is None:
        return
    plausible = [f for f, s in zip(fits, sources, strict=True) if s.plausible]
    m.delay_half_range_s, m.amplitude_spread = _spread(plausible)
    m.delay_half_range_all_s, m.amplitude_spread_all = _spread(fits)
    limit = rule["delay_half_range_over_period"] * reference_s
    if m.delay_half_range_s is None or m.delay_half_range_s > limit:
        m.excluded.append("source dominated")
    m.amplitude_stable = (
        m.amplitude_spread is not None and m.amplitude_spread <= rule["amplitude_max_over_min"]
    )


# --- station health -----------------------------------------------------------------------


def apparent_radial_offset(
    vertical: np.ndarray, radial: np.ndarray, transverse: np.ndarray
) -> float | None:
    """Degrees clockwise from the stated radial at which the Rayleigh wave really arrives.

    Elliptical retrograde motion makes the radial component, away from the source, match the
    Hilbert transform of the vertical. Inputs are filtered and cut to the signal window.
    """
    from scipy.signal import hilbert

    z = RETROGRADE_SIGN * np.imag(hilbert(vertical))
    # The bearing of largest normalised correlation is the least-squares one.
    horizontal = np.column_stack([radial, transverse])
    weights = np.linalg.lstsq(horizontal, z, rcond=1e-3)[0]
    fitted = horizontal @ weights
    norm = float(np.sqrt((fitted @ fitted) * (z @ z)))
    if norm <= 0.0 or float(fitted @ z) / norm < 0.5:
        return None
    return float(np.degrees(np.arctan2(weights[1], weights[0])))


#: Sign that makes the correlation positive for retrograde motion with R away from the source
#: and Z up; `test_path_measure.py` checks it against a Syngine synthetic.
RETROGRADE_SIGN = -1.0
