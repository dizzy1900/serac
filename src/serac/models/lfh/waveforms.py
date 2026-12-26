"""Turning committed MiniSEED into the displacement traces the inversion consumes.

Everything here is deliberately outside `serac.domain`: instrument response removal produces
displacement in metres, and `SeismicTrace.units` is `Literal["counts"]`, so response-removed
data must never ride the bus (ADR-0009 and the Prompt 1 contract). It lives inside the model.

The band is 20-150 s, which is why 1 sps is enough. The default config 0.1.0 reads LH? channels as
they come. From the opt-in 0.2.1 (ADR-0018) each channel is checked first, and stations that only
have BH? or HH? are decimated to 1 sps by `decimate_to_grid`, **before**
response removal. The order matters: the water level is relative to the peak of the displacement
response, which grows with the Nyquist frequency, so removing the response at 40 or 100 sps
quietly damps the long periods (r = 0.98 against the archived LH? channel instead of 0.9998).

The same filter is applied to the data and to the Green's functions, but the design matrix is not
exact before config 0.4.0. There the filter runs both ways over responses that start at t = 0. What
it moves to earlier times is dropped, and it reflects each response at its first sample, which
distorts what is kept. The loss
grows with the length of the force; `reports/m2/v0.3.0/README.md` has the numbers. 0.4.0 pads the
responses first, and was not accepted either. No M2 force, mass or bearing should be relied on:
`RELEASE_STATUS.md` known gaps 82 and 100,
`tests/unit/models/lfh/test_kernel_filter.py`.

Station selection refuses rather than guesses. Fewer than five contributing stations, or an
azimuthal gap wider than the configured limit, and the caller is told to emit
`status="failed"` with the geometry stated and no location. A location from a 250-degree gap
is a number with no evidence behind it.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from serac.adapters.seismic.syngine import geocentric_distance_azimuth
from serac.errors import SeracError
from serac.models.lfh.config import InputConfig, LfhConfig, NoiseConfig

#: Channel orientation codes mapped onto the (Z, N, E) frame the inversion works in.
_COMPONENT_BY_CODE = {"Z": "Z", "N": "N", "E": "E", "1": "N", "2": "E"}


class WaveformPreparationError(SeracError):
    """Waveforms could not be prepared for inversion."""


@dataclass(frozen=True)
class StationChannel:
    """One prepared channel: displacement in metres, on the inversion's sample grid."""

    key: str
    network: str
    station: str
    location: str
    channel: str
    component: str
    latitude: float
    longitude: float
    distance_deg: float
    azimuth_deg: float
    data: np.ndarray
    #: The same series before the band-pass, so a bootstrap draw can re-filter at a jittered
    #: band instead of filtering an already-filtered trace twice.
    broadband: np.ndarray
    sampling_rate_hz: float
    response_removed: bool
    #: Event-window RMS over pre-event-window RMS, in the working band. Below about 1 there is
    #: nothing to invert, however well-conditioned the geometry looks.
    snr: float = 0.0
    #: Bearing the horizontal sensor really points along, from the StationXML. None for a
    #: vertical, and for a horizontal means the nominal bearing of `component`.
    sensor_azimuth_deg: float | None = None
    #: Config 0.3 only. The whole gap-free record before the band-pass, and the sample in it
    #: where the data window starts, so a re-filtered window is filtered before it is cut.
    record: np.ndarray | None = None
    window_index: int = 0
    #: Config 0.3 only. Band-passed RMS of each pre-event noise block, latest first, the
    #: matching windows of the band-passed record, and the median the gate and weights use.
    block_rms: tuple[float, ...] = ()
    noise_windows: tuple[np.ndarray, ...] = ()
    noise_rms: float = 0.0

    @property
    def rms(self) -> float:
        return float(np.sqrt(np.mean(self.data**2))) if self.data.size else 0.0

    @property
    def signal_to_noise(self) -> float:
        """Data-window RMS over the measured noise: `R_i` of the 0.3 pre-registration."""
        return self.rms / self.noise_rms if self.noise_rms > 0 else 0.0

    @property
    def horizontal_azimuth_deg(self) -> float:
        """The bearing to project horizontal kernels onto."""
        if self.sensor_azimuth_deg is not None:
            return self.sensor_azimuth_deg
        return 90.0 if self.component == "E" else 0.0

    @property
    def station_key(self) -> str:
        return f"{self.network}.{self.station}"

    @property
    def amplitude(self) -> float:
        return float(np.abs(self.data).max()) if self.data.size else 0.0


def azimuthal_gap(azimuths: list[float]) -> float:
    """Largest gap between consecutive station azimuths, in degrees.

    One station is a 360-degree gap; that is the honest answer, not an error.
    """
    if not azimuths:
        return 360.0
    ordered = sorted(a % 360.0 for a in azimuths)
    if len(ordered) == 1:
        return 360.0
    gaps = [ordered[i + 1] - ordered[i] for i in range(len(ordered) - 1)]
    gaps.append(ordered[0] + 360.0 - ordered[-1])
    return float(max(gaps))


@dataclass(frozen=True)
class Geometry:
    """What the contributing station set looks like from the source."""

    n_stations: int
    n_channels: int
    azimuthal_gap_deg: float
    min_distance_deg: float
    max_distance_deg: float
    station_keys: list[str]
    median_snr: float = 0.0

    def describe(self) -> str:
        return (
            f"{self.n_stations} stations / {self.n_channels} channels, "
            f"azimuthal gap {self.azimuthal_gap_deg:.0f} deg, "
            f"distance {self.min_distance_deg:.2f}-{self.max_distance_deg:.2f} deg, "
            f"median pre-event SNR {self.median_snr:.2f}"
        )


def geometry_of(channels: list[StationChannel]) -> Geometry:
    by_station: dict[str, float] = {}
    for channel in channels:
        by_station.setdefault(channel.station_key, channel.azimuth_deg)
    distances = [c.distance_deg for c in channels] or [0.0]
    return Geometry(
        n_stations=len(by_station),
        n_channels=len(channels),
        azimuthal_gap_deg=azimuthal_gap(list(by_station.values())),
        min_distance_deg=min(distances),
        max_distance_deg=max(distances),
        station_keys=sorted(by_station),
        median_snr=float(np.median([c.snr for c in channels])) if channels else 0.0,
    )


def refusal_reason(geometry: Geometry, config: LfhConfig) -> str | None:
    """Why the inversion must not emit a location, or None when it may.

    Both tests are geometric and both are checked before any inversion runs, so a refusal
    costs nothing and cannot be argued away by a good-looking fit.
    """
    limits = config.stations
    if geometry.n_stations < limits.min_stations:
        return (
            f"only {geometry.n_stations} station(s) contributed, below the minimum of "
            f"{limits.min_stations}; {geometry.describe()}"
        )
    if geometry.azimuthal_gap_deg > limits.max_azimuthal_gap_deg:
        return (
            f"azimuthal gap {geometry.azimuthal_gap_deg:.0f} deg exceeds the limit of "
            f"{limits.max_azimuthal_gap_deg:.0f} deg; {geometry.describe()}"
        )
    return None


def _pre_filter(config: LfhConfig, sampling_rate_hz: float) -> tuple[float, float, float, float]:
    """Cosine taper corners for response removal, one octave outside the working band."""
    f_low = 1.0 / config.band.long_period_s
    f_high = 1.0 / config.band.short_period_s
    nyquist = sampling_rate_hz / 2.0
    return (f_low / 2.0, f_low, min(f_high, 0.8 * nyquist), min(f_high * 1.25, 0.9 * nyquist))


def bandpass(data: np.ndarray, *, dt: float, config: LfhConfig) -> np.ndarray:
    """The single filter applied to both data and Green's functions."""
    from scipy.signal import butter, filtfilt, sosfilt, sosfiltfilt, tf2sos

    nyquist = 0.5 / dt
    low = (1.0 / config.band.long_period_s) / nyquist
    high = min((1.0 / config.band.short_period_s) / nyquist, 0.99)
    if low >= high:  # pragma: no cover - guarded by BandConfig
        raise WaveformPreparationError(f"degenerate band at dt={dt}: {low} >= {high}")
    numerator, denominator = butter(config.band.corners, [low, high], btype="band")
    sos = tf2sos(numerator, denominator)
    if config.band.zerophase:
        padlen = min(3 * config.band.corners * 3, max(data.size - 1, 0))
        if padlen <= 0:  # pragma: no cover - guarded by window length
            return np.asarray(filtfilt(numerator, denominator, data), dtype=float)
        return np.asarray(sosfiltfilt(sos, data, padlen=padlen), dtype=float)
    return np.asarray(sosfilt(sos, data), dtype=float)


def _resample_to(data: np.ndarray, *, source_dt: float, target_dt: float) -> np.ndarray:
    """Decimate or interpolate onto the inversion's sample grid.

    The data are already band-limited well below the 1 sps Nyquist by this point, so linear
    interpolation onto the target grid introduces nothing at the periods that matter.
    """
    if abs(source_dt - target_dt) < 1e-9:
        return data
    n_out = math.floor((data.size - 1) * source_dt / target_dt) + 1
    source_times = np.arange(data.size) * source_dt
    target_times = np.arange(n_out) * target_dt
    return np.asarray(np.interp(target_times, source_times, data), dtype=float)


def _inputs(config: LfhConfig) -> InputConfig:
    """The broadband input rules, which config 0.1.0 does not have."""
    if config.inputs is None:
        raise ValueError(f"config {config.config_version} has no broadband input rules")
    return config.inputs


def decimate_to_grid(trace: Any, config: LfhConfig) -> Any:
    """A copy of `trace` low-passed and resampled to `config.dt_s`, or `trace` if already there.

    Output samples fall on whole multiples of `dt_s` in UTC, as archived LH? samples do, so a
    decimated channel lines up with the inversion's window to within half a native sample.
    Counts stay counts: response removal happens afterwards, at the output rate.
    """
    from scipy.signal import firwin, oaconvolve

    rate = float(trace.stats.sampling_rate)
    step = rate * config.dt_s
    if step <= 1.0 + 1e-6:
        return trace
    factor = round(step)
    if abs(step - factor) > 1e-3 * step:
        raise WaveformPreparationError(
            f"{trace.id}: {rate:g} sps is not a whole multiple of {1.0 / config.dt_s:g} sps"
        )
    limits = _inputs(config)
    half = round(limits.half_width_s * rate)
    taps = firwin(2 * half + 1, limits.cutoff_hz / config.dt_s, fs=rate)
    counts = np.asarray(trace.data, dtype=float)
    mean = float(counts.mean())
    padded = np.pad(counts - mean, half, mode="edge")
    smooth = np.asarray(oaconvolve(padded, taps, mode="valid"), dtype=float) + mean

    start = float(trace.stats.starttime.timestamp)
    first = round((math.ceil(start / config.dt_s - 1e-6) * config.dt_s - start) * rate)
    out = trace.copy()
    out.data = smooth[first::factor]
    out.stats.sampling_rate = 1.0 / config.dt_s
    out.stats.starttime = trace.stats.starttime + first / rate
    return out


def response_problem(response: Any, config: LfhConfig) -> str | None:
    """Why a channel's response cannot be trusted in the working band, or None when it can."""
    stated = response.instrument_sensitivity
    if stated is None or not stated.value or not stated.frequency:
        return "no stated sensitivity to check the response against"
    centre_hz = 1.0 / math.sqrt(config.band.short_period_s * config.band.long_period_s)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gains = np.abs(
            response.get_evalresp_response_for_frequencies(
                [float(stated.frequency), centre_hz], output="VEL"
            )
        ) / abs(float(stated.value))
    limits = _inputs(config)
    if not abs(float(gains[0]) - 1.0) <= limits.max_gain_mismatch:
        return f"response stages give {float(gains[0]):.3g} times the stated sensitivity"
    if float(gains[1]) < limits.min_midband_response:
        return (
            f"sensor response is {float(gains[1]):.2f} of its sensitivity at "
            f"{1.0 / centre_hz:.0f} s, so it hardly records this band"
        )
    return None


def _last_gap_free_run(segments: Any, max_gap_s: float) -> tuple[Any, float | None]:
    """The part of a channel after its last gap longer than `max_gap_s`, and that gap."""
    breaks = [gap for gap in segments.get_gaps() if float(gap[6]) > max_gap_s]
    if not breaks:
        return segments, None
    last = max(breaks, key=lambda gap: gap[5])
    return segments.slice(starttime=last[5]), float(last[6])


def one_sensor_per_station(bands: list[Any]) -> tuple[list[Any], list[str]]:
    """One location code: the one with the most channels, ties to the lower code."""
    by_location: dict[str, list[Any]] = {}
    for trace in bands:
        by_location.setdefault(str(trace.stats.location), []).append(trace)
    chosen = min(by_location, key=lambda code: (-len(by_location[code]), code))
    return by_location[chosen], sorted(set(by_location) - {chosen})


def usable_traces(
    stream: Any, config: LfhConfig, inventory: Any | None = None
) -> tuple[list[Any], list[str]]:
    """One continuous, live, 1 sps trace per channel, from one band per station.

    Returns the traces and a note for each channel or band left out. With an inventory, the
    response metadata is checked too.
    """
    from obspy import Stream

    notes: list[str] = []
    by_channel: dict[str, Any] = {}
    for trace in stream:
        by_channel.setdefault(trace.id, Stream()).append(trace.copy())

    limits = _inputs(config)
    noise = config.noise
    good: dict[str, dict[str, list[Any]]] = {}
    for key, segments in by_channel.items():
        code = str(segments[0].stats.channel)
        if code not in config.stations.channels:
            notes.append(f"{key}: channel {code} is not one the inversion uses; dropped")
            continue
        if noise is not None:
            segments, gap = _last_gap_free_run(segments, limits.max_gap_s)
            if gap is not None:
                notes.append(f"{key}: {gap:.0f} s gap; only the record after it is used")
            if len(segments) == 0:
                notes.append(f"{key}: nothing after its last gap; dropped")
                continue
        longest = max((float(gap[6]) for gap in segments.get_gaps()), default=0.0)
        if longest > limits.max_gap_s:
            notes.append(
                f"{key}: {longest:.1f} s gap in the record, over the {limits.max_gap_s:g} s "
                "that can be bridged; dropped"
            )
            continue
        segments.merge(method=1, fill_value="interpolate")
        trace = segments[0]
        spread = float(np.std(trace.copy().detrend("linear").data))
        if spread < limits.min_raw_std_counts:
            notes.append(f"{key}: flat-lined ({spread:.2g} counts of variation); dropped")
            continue
        if inventory is not None:
            try:
                problem = response_problem(
                    inventory.get_response(key, trace.stats.starttime), config
                )
            except Exception as exc:
                problem = f"no usable response ({str(exc).splitlines()[0]})"
            if problem is not None:
                notes.append(f"{key}: {problem}; dropped")
                continue
        station = f"{trace.stats.network}.{trace.stats.station}"
        good.setdefault(station, {}).setdefault(code[:2], []).append(trace)

    kept: list[Any] = []
    for station, bands in good.items():
        chosen = next(band for band in config.stations.band_preference or () if band in bands)
        others = sorted(set(bands) - {chosen})
        if others:
            notes.append(f"{station}: using {chosen}?, not {', '.join(b + '?' for b in others)}")
        if noise is None:
            kept.extend(bands[chosen])
            continue
        sensor, repeated = one_sensor_per_station(bands[chosen])
        if repeated:
            notes.append(
                f"{station}: using location {sensor[0].stats.location or '--'}, not "
                f"{', '.join(code or '--' for code in repeated)}"
            )
        kept.extend(sensor)
    out: list[Any] = []
    for trace in kept:
        try:
            out.append(decimate_to_grid(trace, config))
        except WaveformPreparationError as exc:
            notes.append(f"{exc}; dropped")
    return out, notes


def noise_block_starts(n_before_origin: int, noise: NoiseConfig, dt: float) -> list[int]:
    """Sample index of each noise block in a record, latest first.

    `n_before_origin` samples of the gap-free run precede origin. Blocks are counted back from
    the guard before origin rather than forward from the start of the run, so that block `k`
    is the same stretch of time on every channel whatever its run length: the noise-window
    test needs windows common to all channels.
    """
    block, stride = round(noise.block_s / dt), round(noise.block_stride_s / dt)
    first = round(noise.run_in_s / dt)
    start = n_before_origin - round(noise.guard_before_origin_s / dt) - block
    out: list[int] = []
    while start >= first:
        out.append(start)
        start -= stride
    return out


def prepare_channels(
    stream: Any,
    inventory: Any,
    *,
    origin_utc: datetime,
    source_lat: float,
    source_lon: float,
    config: LfhConfig,
) -> tuple[list[StationChannel], list[str]]:
    """Response-remove, filter, resample and window every usable channel.

    Returns the prepared channels and a list of human-readable notes about what was dropped
    and why -- those notes go into the report, because a silently discarded station is how a
    geometry quietly becomes worse than it looks.
    """
    from obspy import UTCDateTime

    notes: list[str] = []
    prepared: list[StationChannel] = []
    window_start = origin_utc - timedelta(seconds=config.window_before_s)
    window_end = origin_utc + timedelta(seconds=config.window_after_s)

    traces = stream
    if config.inputs is not None:
        traces, selection_notes = usable_traces(stream, config, inventory)
        notes.extend(selection_notes)
    for trace in traces:
        stats = trace.stats
        code = str(stats.channel)[-1].upper()
        component = _COMPONENT_BY_CODE.get(code)
        key = f"{stats.network}.{stats.station}.{stats.location}.{stats.channel}"
        if component is None:
            notes.append(f"{key}: orientation code {code!r} not in the Z/N/E frame; dropped")
            continue
        try:
            when = UTCDateTime(origin_utc.timestamp())
            coordinates = inventory.get_coordinates(key, when)
            # 0.1.0 takes `1` and `2` for north and east, whatever the metadata say.
            orientation = {} if config.inputs is None else inventory.get_orientation(key, when)
        except Exception as exc:
            notes.append(f"{key}: no channel metadata ({exc}); dropped")
            continue
        # A `1`/`2` pair is only nominally north/east: borehole and ocean-bottom sensors point
        # wherever they came to rest. The real bearing is used, and without one the channel
        # says nothing about direction.
        sensor_azimuth = None if component == "Z" else orientation.get("azimuth")
        if config.inputs is not None and sensor_azimuth is None and code in "12":
            notes.append(f"{key}: no sensor azimuth in the metadata; dropped")
            continue
        if component == "Z" and float(orientation.get("dip") or -90.0) > 0:
            notes.append(f"{key}: metadata gives a downward-positive vertical; dropped")
            continue

        work = trace.copy()
        # A pre-event mean and linear trend would otherwise ring through the long-period band.
        work.detrend("linear")
        taper = 0.05
        if config.noise is not None:
            taper = min(config.noise.taper_s * float(stats.sampling_rate) / stats.npts, 0.5)
        work.taper(taper, type="cosine")
        response_removed = True
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                work.remove_response(
                    inventory=inventory,
                    output="DISP",
                    pre_filt=_pre_filter(config, float(stats.sampling_rate)),
                    water_level=60,
                    zero_mean=True,
                    taper=True,
                    taper_fraction=taper,
                )
        except Exception as exc:
            notes.append(f"{key}: response removal failed ({exc}); dropped")
            continue

        if config.noise is not None:
            measured = _window_and_noise(work, window_start, config)
            if isinstance(measured, str):
                notes.append(f"{key}: {measured}; dropped")
                continue
            extra = measured
        else:
            extra = {}
            work.trim(
                UTCDateTime(window_start.timestamp()),
                UTCDateTime(window_end.timestamp()),
                pad=True,
                fill_value=0.0,
            )
        samples = _resample_to(
            np.asarray(work.data, dtype=float),
            source_dt=1.0 / float(work.stats.sampling_rate),
            target_dt=config.dt_s,
        )
        n_target = config.n_window_samples
        if extra:
            record, start = extra["record"], extra["window_index"]
            samples = record[start : start + n_target]
        if samples.size < n_target:
            samples = np.pad(samples, (0, n_target - samples.size))
        samples = samples[:n_target]
        if not np.isfinite(samples).all():
            notes.append(f"{key}: non-finite samples after response removal; dropped")
            continue
        broadband = samples.copy()
        samples = extra.pop("window") if extra else bandpass(samples, dt=config.dt_s, config=config)
        if float(np.abs(samples).max()) <= 0.0:
            notes.append(
                f"{key}: no energy in the {config.band.short_period_s:g}-"
                f"{config.band.long_period_s:g} s band; dropped"
            )
            continue

        distance_deg, azimuth_deg = geocentric_distance_azimuth(
            source_lat, source_lon, float(coordinates["latitude"]), float(coordinates["longitude"])
        )
        lead = round(config.window_before_s / config.dt_s)
        noise_rms = float(np.sqrt(np.mean(samples[:lead] ** 2))) if lead > 1 else 0.0
        signal_rms = float(np.sqrt(np.mean(samples[lead:] ** 2)))
        snr = signal_rms / noise_rms if noise_rms > 0 else 0.0
        prepared.append(
            StationChannel(
                key=key,
                network=str(stats.network),
                station=str(stats.station),
                location=str(stats.location),
                channel=str(stats.channel),
                component=component,
                latitude=float(coordinates["latitude"]),
                longitude=float(coordinates["longitude"]),
                distance_deg=distance_deg,
                azimuth_deg=azimuth_deg,
                data=samples,
                broadband=broadband,
                sampling_rate_hz=1.0 / config.dt_s,
                response_removed=response_removed,
                snr=snr,
                sensor_azimuth_deg=None if sensor_azimuth is None else float(sensor_azimuth),
                **extra,
            )
        )
    if config.inputs is None:
        return prepared, notes
    prepared, orientation_notes = drop_parallel_horizontals(prepared)
    return prepared, [*notes, *orientation_notes]


def _window_and_noise(work: Any, window_start: datetime, config: LfhConfig) -> dict[str, Any] | str:
    """Band-pass the whole record once, then cut the data window and the noise blocks.

    Returns the extra `StationChannel` fields (plus the cut `window`), or why the record
    cannot supply them.
    """
    noise = config.noise
    assert noise is not None
    dt = config.dt_s
    record = _resample_to(
        np.asarray(work.data, dtype=float),
        source_dt=1.0 / float(work.stats.sampling_rate),
        target_dt=dt,
    )
    index = round((window_start.timestamp() - float(work.stats.starttime.timestamp)) / dt)
    n_window = config.n_window_samples
    clear = index + n_window - 1 + round(noise.taper_s / dt)
    if index < 0 or clear > record.size:
        return "the gap-free record does not cover the data window"
    starts = noise_block_starts(index + round(config.window_before_s / dt), noise, dt)
    if len(starts) < noise.min_blocks:
        return (
            f"only {len(starts)} noise block(s) in the gap-free record, "
            f"{noise.min_blocks} are needed"
        )
    filtered = bandpass(record, dt=dt, config=config)
    n_block = round(noise.block_s / dt)
    levels = tuple(float(np.sqrt(np.mean(filtered[i : i + n_block] ** 2))) for i in starts)
    level = float(np.median(levels))
    if not math.isfinite(level) or level <= 0:
        return "no measurable noise in the band"
    return {
        "window": filtered[index : index + n_window].copy(),
        "record": record,
        "window_index": index,
        "block_rms": levels,
        "noise_windows": tuple(filtered[i : i + n_window].copy() for i in starts),
        "noise_rms": level,
    }


def reband(channel: StationChannel, *, dt: float, config: LfhConfig) -> np.ndarray:
    """The data window filtered at `config.band`, from the unfiltered record."""
    if channel.record is None:
        return bandpass(channel.broadband, dt=dt, config=config)
    filtered = bandpass(channel.record, dt=dt, config=config)
    return filtered[channel.window_index : channel.window_index + channel.data.size]


def drop_parallel_horizontals(
    channels: list[StationChannel],
) -> tuple[list[StationChannel], list[str]]:
    """Drop both horizontals of a sensor whose metadata points them the same way.

    Two horizontals of one instrument are perpendicular by construction. When the StationXML
    says otherwise at least one bearing is wrong, and nothing in the record says which.
    """
    sensors: dict[str, list[StationChannel]] = {}
    for channel in channels:
        if channel.component != "Z":
            sensors.setdefault(channel.key[:-1], []).append(channel)
    bad: set[str] = set()
    notes: list[str] = []
    for sensor, pair in sensors.items():
        bearings = [math.radians(c.horizontal_azimuth_deg) for c in pair]
        if len(pair) == 2 and abs(math.sin(bearings[0] - bearings[1])) < 0.5:
            bad.update(c.key for c in pair)
            notes.append(
                f"{sensor}?: metadata points both horizontals at "
                f"{pair[0].horizontal_azimuth_deg:.0f} and {pair[1].horizontal_azimuth_deg:.0f} "
                "deg; both dropped"
            )
    return [c for c in channels if c.key not in bad], notes


def select_channels(
    channels: list[StationChannel], config: LfhConfig
) -> tuple[list[StationChannel], list[str]]:
    """Distance window, glitch rejection, noise gate (0.3), then a cap on station count."""
    sane, notes = sane_channels(channels, config)
    kept, gate_notes = noise_gate(sane, config)
    selected, cap_notes = cap_stations(kept, config)
    return selected, [*notes, *gate_notes, *cap_notes]


def noise_gate(
    channels: list[StationChannel], config: LfhConfig, *, threshold: float | None = None
) -> tuple[list[StationChannel], list[str]]:
    """Drop channels whose data window is not clearly above their own measured noise.

    Selecting on the event window makes this a signal-dependent choice, which 0.2.1 did not
    make (ADR-0021). `threshold` is for the reported sensitivity runs only.
    """
    if config.noise is None:
        return channels, []
    limit = config.noise.min_signal_to_noise if threshold is None else threshold
    kept = [c for c in channels if c.signal_to_noise >= limit]
    return kept, [
        f"{c.key}: window is {c.signal_to_noise:.2f} times its noise, under {limit:g}; dropped"
        for c in channels
        if c.signal_to_noise < limit
    ]


def sane_channels(
    channels: list[StationChannel], config: LfhConfig
) -> tuple[list[StationChannel], list[str]]:
    """The distance window and the amplitude cut, which is two-sided from 0.2.1."""
    notes: list[str] = []
    limits = config.stations

    excluded = () if config.repair is None else config.repair.excluded_stations
    within = []
    for channel in channels:
        if channel.station_key in excluded:
            notes.append(f"{channel.key}: this configuration leaves out {channel.station_key}")
            continue
        if not limits.min_distance_deg <= channel.distance_deg <= limits.max_distance_deg:
            notes.append(
                f"{channel.key}: {channel.distance_deg:.2f} deg outside "
                f"{limits.min_distance_deg}-{limits.max_distance_deg} deg; dropped"
            )
            continue
        within.append(channel)
    if not within:
        return [], notes

    amplitudes = np.array([c.amplitude for c in within])
    median = float(np.median(amplitudes[amplitudes > 0])) if (amplitudes > 0).any() else 0.0
    kept: list[StationChannel] = []
    for channel in within:
        if median > 0 and channel.amplitude > limits.amplitude_outlier_factor * median:
            notes.append(
                f"{channel.key}: peak amplitude {channel.amplitude:.3e} m is "
                f"{channel.amplitude / median:.0f}x the median; dropped as a glitch"
            )
            continue
        quiet = channel.amplitude * limits.amplitude_outlier_factor < median
        if config.inputs is not None and quiet:
            notes.append(
                f"{channel.key}: peak amplitude {channel.amplitude:.3e} m is "
                f"{channel.amplitude / median:.4f} of the median; dropped as near-dead"
            )
            continue
        kept.append(channel)
    return kept, notes


def cap_stations(
    kept: list[StationChannel], config: LfhConfig
) -> tuple[list[StationChannel], list[str]]:
    """An azimuth-spread cap on station count.

    The cap keeps a dense local cluster from outvoting the one station that closes the
    azimuthal gap: stations are sorted into azimuth bins and taken one per bin before any bin
    is revisited.
    """
    notes: list[str] = []
    limits = config.stations
    by_station: dict[str, list[StationChannel]] = {}
    for channel in kept:
        by_station.setdefault(channel.station_key, []).append(channel)
    if len(by_station) <= limits.max_stations:
        return kept, notes

    n_bins = limits.max_stations
    binned: dict[int, list[str]] = {}
    for station, group in by_station.items():
        index = int(group[0].azimuth_deg % 360.0 // (360.0 / n_bins))
        binned.setdefault(index, []).append(station)
    chosen: list[str] = []
    round_index = 0
    while len(chosen) < limits.max_stations:
        added = False
        for index in sorted(binned):
            members = sorted(
                binned[index], key=lambda s: min(c.distance_deg for c in by_station[s])
            )
            if round_index < len(members) and len(chosen) < limits.max_stations:
                chosen.append(members[round_index])
                added = True
        if not added:
            break
        round_index += 1
    dropped = sorted(set(by_station) - set(chosen))
    if dropped:
        notes.append(
            f"azimuth-spread cap at {limits.max_stations} stations dropped {len(dropped)}: "
            + ", ".join(dropped)
        )
    selected = [c for c in kept if c.station_key in set(chosen)]
    return selected, notes


def station_weights(channels: list[StationChannel]) -> dict[str, float]:
    """One over the RMS of each trace, so a near station does not outvote a far one.

    Amplitude falls off by orders of magnitude across 0.5-15 degrees. Without normalisation
    the nearest station would set the answer on its own and the azimuthal coverage that makes
    the force direction resolvable would count for nothing.
    """
    weights: dict[str, float] = {}
    for channel in channels:
        rms = float(np.sqrt(np.mean(channel.data**2)))
        weights[channel.key] = (1.0 / rms) if rms > 0 else 0.0
    total = sum(weights.values())
    if total > 0:
        scale = len(weights) / total
        weights = {key: value * scale for key, value in weights.items()}
    return weights


def noise_weights(channels: list[StationChannel], config: LfhConfig) -> dict[str, float]:
    """One over the misfit expected on each channel: its noise plus an Earth-model error.

    `1 / sqrt(n^2 + eps^2 * max(rms^2 - n^2, 0))`. With `eps = 1` and a signal above the noise
    this is the 0.2.1 weight, one over the trace RMS.
    """
    assert config.noise is not None
    eps = config.noise.weight_eps
    weights: dict[str, float] = {}
    for channel in channels:
        noise_sq = channel.noise_rms**2
        signal_sq = max(channel.rms**2 - noise_sq, 0.0)
        weights[channel.key] = 1.0 / math.sqrt(noise_sq + eps**2 * signal_sq)
    scale = len(weights) / sum(weights.values()) if weights else 1.0
    return {key: value * scale for key, value in weights.items()}


def read_event_waveforms(fixture_dir: Path) -> tuple[Any, Any]:
    """`(Stream, Inventory)` from a committed fixture directory."""
    from obspy import Stream, read, read_inventory

    if not fixture_dir.exists():
        raise WaveformPreparationError(f"no waveform fixtures at {fixture_dir}")
    station_file = fixture_dir / "stations.xml.gz"
    if not station_file.exists():
        station_file = fixture_dir / "stations.xml"
    if not station_file.exists():
        raise WaveformPreparationError(f"no StationXML (or stations.xml.gz) under {fixture_dir}")
    stream = Stream()
    for path in sorted(fixture_dir.glob("*.mseed")):
        stream += read(str(path), format="MSEED")
    if len(stream) == 0:
        raise WaveformPreparationError(f"no MiniSEED under {fixture_dir}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        inventory = read_inventory(str(station_file), format="STATIONXML")
    return stream, inventory
