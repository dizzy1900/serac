"""Stage A of M1 v2: a long-period source scan over continuous 1 Hz vertical records.

A large rock-ice avalanche loads and unloads the ground for a minute or more, so it radiates
20-50 s surface waves far out of proportion to its short-period signal. This module looks for
that: a wave packet that emerges on several sites at the times a surface wave from one place in
the target region would reach them.

Three choices, each made because a simpler one failed on development data:

* **Emergence, not signal over a long-term average.** The score at a site is the packet's peak
  over the peak of the ten minutes before it (or over the hour's median, whichever is larger).
  The coda of a large distant earthquake is loud for hours but does not emerge.
* **The k-th largest site, not the mean.** One glitching site cannot make a trigger.
* **Every source and speed is tried, and none is known.** The scan is given a region, never a
  location, and background and events go through the same code with the same sites rule.

Nothing here is learned. The *score* at step `t` uses samples up to `decision_delay_s` after `t`.
A *trigger* needs more: it is the highest score in the `REFINE_STEPS` steps from the first
crossing, and nobody knows which step that is until the last of them has been scored. So a trigger
is final at `Trigger.last_step_compared` plus the decision delay, up to 290 s later than its own
step suggests, and any latency quoted has to include that wait.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from serac.models.discriminator.lp_sites import KM_PER_DEGREE, Site, degrees_between

LONGPERIOD_VERSION: Final = "2.0.0"

BAND_HZ: Final = (0.02, 0.05)
FILTER_ORDER: Final = 4
STEP_S: Final = 10
RMS_WINDOW_S: Final = 60
SIGNAL_STEPS: Final = 15
PRE_STEPS: Final = 60
GUARD_STEPS: Final = 3
BACKGROUND_STEPS: Final = 360
BACKGROUND_LAG_STEPS: Final = 60
MIN_BACKGROUND_STEPS: Final = 120
SETTLE_S: Final = 600
MAX_GAP_S: Final = 30
GAP_LOOKBACK_S: Final = 300

SURFACE_WAVE_KM_S: Final = (2.7, 3.0, 3.3, 3.6, 3.9)
LATTICE_HALF_WIDTH_DEG: Final = 5.0
LATTICE_STEP_DEG: Final = 1.0

REFINE_STEPS: Final = 30
DEAD_STEPS: Final = 60
NO_SCORE: Final = -9.0


class ScanConfig(BaseModel):
    """The two numbers of stage A that development data may choose."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    emergence_ratio: float = Field(gt=1.0, description="Packet peak over the ten minutes before.")
    site_fraction: float = Field(gt=0.0, le=1.0, description="Share of sites that must show it.")

    def sites_needed(self, n_sites: int) -> int:
        return max(3, int(np.ceil(self.site_fraction * n_sites - 1e-9)))


class Trigger(BaseModel):
    """One stage A trigger: when, how strong, and the best source found."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    step: int = Field(ge=0, description="Step of the packet's onset at the mean site distance.")
    first_step: int = Field(ge=0, description="Step at which the score first passed the ratio.")
    log10_emergence: float
    latitude: float
    longitude: float
    speed_km_s: float

    @property
    def last_step_compared(self) -> int:
        """The last step whose score could still have moved this trigger."""
        return self.first_step + REFINE_STEPS - 1


def step_rms(samples: np.ndarray) -> np.ndarray:
    """Causal 20-50 s RMS of a 1 Hz record, one value per `STEP_S`; NaN where it is not covered."""
    from scipy.signal import butter, sosfilt

    values = np.asarray(samples, dtype=np.float64)
    real = np.isfinite(values)
    n = values.size
    if not real.any():
        return np.full(n // STEP_S, np.nan)
    # Straight lines across gaps, the first and last real values beyond the ends. The offset is
    # taken from the first real sample so nothing later can change it. Spans that lost more than
    # MAX_GAP_S are blanked below, so what is filled over a long gap is never scored.
    where = np.flatnonzero(real)
    held = np.interp(np.arange(n), where, values[where]) - values[where[0]]
    sos = butter(FILTER_ORDER, BAND_HZ, btype="band", fs=1.0, output="sos")
    power = np.cumsum(np.insert(sosfilt(sos, held) ** 2, 0, 0.0))
    rms = np.full(n, np.nan)
    rms[RMS_WINDOW_S - 1 :] = np.sqrt((power[RMS_WINDOW_S:] - power[:-RMS_WINDOW_S]) / RMS_WINDOW_S)
    missing = np.cumsum(np.insert((~real).astype(np.float64), 0, 0.0))
    lost = np.zeros(n)
    lost[GAP_LOOKBACK_S - 1 :] = missing[GAP_LOOKBACK_S:] - missing[:-GAP_LOOKBACK_S]
    rms[lost > MAX_GAP_S] = np.nan
    rms[:SETTLE_S] = np.nan
    return np.asarray(rms[STEP_S - 1 :: STEP_S])


def _forward_max(values: np.ndarray, first: int, count: int) -> np.ndarray:
    """max(values[t+first : t+first+count]) for each t, with zeros outside the record."""
    padded = np.concatenate([np.zeros(count + abs(first)), values, np.zeros(count + abs(first))])
    windows = np.lib.stride_tricks.sliding_window_view(padded, count)
    start = np.arange(values.size) + count + abs(first) + first
    return np.asarray(windows[start].max(axis=1))


def emergence(rms: np.ndarray) -> np.ndarray:
    """log10 of the packet peak from each step over what the site was doing before it."""
    known = np.where(np.isfinite(rms), rms, 0.0)
    packet = _forward_max(known, 0, SIGNAL_STEPS)
    before = _forward_max(known, -PRE_STEPS, PRE_STEPS - GUARD_STEPS)
    background = np.full(rms.size, np.nan)
    for start in range(BACKGROUND_LAG_STEPS + 180, rms.size, 6):
        window = rms[max(0, start - BACKGROUND_STEPS) : start - BACKGROUND_LAG_STEPS]
        window = window[np.isfinite(window)]
        if window.size >= MIN_BACKGROUND_STEPS:
            background[start : start + 6] = np.median(window)
    reference = np.maximum(before, background)
    usable = np.isfinite(reference) & (reference > 0) & (packet > 0)
    out = np.full(rms.size, NO_SCORE)
    out[usable] = np.log10(packet[usable] / reference[usable])
    return out


@dataclass(frozen=True)
class SourceGrid:
    """Delays, in steps relative to the site mean, for every source and speed tried."""

    relative_steps: np.ndarray
    sources: list[tuple[float, float, float]]

    @property
    def decision_delay_s(self) -> float:
        """How long after a step the last sample its score used arrived."""
        return float(self.relative_steps.max() * STEP_S + SIGNAL_STEPS * STEP_S)


def source_grid(sites: Sequence[Site], latitude: float, longitude: float) -> SourceGrid:
    """The region's lattice: `2 * LATTICE_HALF_WIDTH_DEG` on a side, whatever the region."""
    count = round(2 * LATTICE_HALF_WIDTH_DEG / LATTICE_STEP_DEG) + 1
    offsets = [-LATTICE_HALF_WIDTH_DEG + LATTICE_STEP_DEG * i for i in range(count)]
    delays: dict[tuple[int, ...], tuple[float, float, float]] = {}
    for dlat in offsets:
        for dlon in offsets:
            lat, lon = latitude + dlat, longitude + dlon
            km = np.array(
                [degrees_between(lat, lon, s.latitude, s.longitude) * KM_PER_DEGREE for s in sites]
            )
            for speed in SURFACE_WAVE_KM_S:
                travel = km / speed
                steps = np.round((travel - travel.mean()) / STEP_S).astype(int)
                delays.setdefault(tuple(int(v) for v in steps), (lat, lon, speed))
    return SourceGrid(np.array(list(delays), dtype=np.int64), list(delays.values()))


def scan(scores: np.ndarray, grid: SourceGrid, needed: int) -> tuple[np.ndarray, np.ndarray]:
    """(best over sources of the `needed`-th largest site score, index of that source) per step."""
    n_sites, n_steps = scores.shape
    pad = int(np.abs(grid.relative_steps).max()) + 1
    padded = np.pad(scores.astype(np.float32), ((0, 0), (pad, pad)), constant_values=NO_SCORE)
    best = np.full(n_steps, NO_SCORE, dtype=np.float32)
    which = np.zeros(n_steps, dtype=np.int64)
    if n_sites < needed:
        return best, which
    for index, shift in enumerate(grid.relative_steps):
        aligned = np.stack([padded[i, pad + s : pad + s + n_steps] for i, s in enumerate(shift)])
        value = np.partition(aligned, n_sites - needed, axis=0)[n_sites - needed]
        better = value > best
        best[better] = value[better]
        which[better] = index
    return best, which


def triggers(best: np.ndarray, which: np.ndarray, grid: SourceGrid, ratio: float) -> list[Trigger]:
    """First crossings, each moved to its peak within five minutes, then ten minutes dead."""
    out: list[Trigger] = []
    above = np.flatnonzero(best >= np.log10(ratio))
    position = 0
    while position < above.size:
        start = int(above[position])
        peak = start + int(np.argmax(best[start : start + REFINE_STEPS]))
        latitude, longitude, speed = grid.sources[int(which[peak])]
        out.append(
            Trigger(
                step=peak,
                first_step=start,
                log10_emergence=float(best[peak]),
                latitude=latitude,
                longitude=longitude,
                speed_km_s=speed,
            )
        )
        position = int(np.searchsorted(above, peak + DEAD_STEPS))
    return out


def site_scores(records: np.ndarray) -> np.ndarray:
    """Emergence for each row of a (sites, seconds) array at 1 Hz with NaN for gaps."""
    return np.array([emergence(step_rms(row)) for row in records])
