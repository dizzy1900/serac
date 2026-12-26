"""Does the solution stand on evidence? The refusal tests of config 0.3 (ADR-0021).

A fit is weak evidence on its own. Least squares explains a fifth of the variance of many
earthquake wave trains with a single force at a landslide, and at 5-11 degrees a fit of 0.9 can
carry a peak force that is 1.5 times too large. So 0.3 asks five separate questions, answers
all of them whatever the first ones say, and refuses unless every answer is yes:

R1  geometry      enough stations, small enough gap, among channels above their own noise
R2  fit           weighted, and with equal weight per channel (the 0.2.1 statistic)
R3  prediction    does the force from the other stations predict each station's records?
R4  support       do enough stations, well enough spread, pass that test one by one?
R5  amplitude     is the peak well above what the same operator makes of noise alone?

R1 is checked before the inversion. The rest need its result.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from serac.models.lfh.config import LfhConfig
from serac.models.lfh.inversion import (
    InversionResult,
    NormalEquations,
    TraceKernel,
    accumulate,
    correlate_basis,
    predict,
    regularised_solutions,
    solve_normal,
)
from serac.models.lfh.trajectory import runout_bearing_of
from serac.models.lfh.waveforms import StationChannel, azimuthal_gap


@dataclass(frozen=True)
class SupportTest:
    """One refusal test, with the numbers behind it."""

    name: str
    passed: bool
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


@dataclass
class Support:
    """Everything the refusal tests measured on one solution."""

    variance_reduction: float
    equal_weight_variance_reduction: float
    prediction_variance_reduction: float
    station_prediction: dict[str, float]
    supporting_stations: list[str]
    supporting_gap_deg: float
    peak_force_n: float
    noise_peaks_n: list[float]
    channel_variance_reduction: dict[str, float]
    station_lag_s: dict[str, float]
    #: Furthest the runout bearing turns when one station is left out.
    bearing_turn_deg: float = 0.0
    tests: list[SupportTest] = field(default_factory=list)

    @property
    def noise_peak_n(self) -> float | None:
        return float(np.median(self.noise_peaks_n)) if self.noise_peaks_n else None

    @property
    def peak_to_noise(self) -> float | None:
        noise = self.noise_peak_n
        return self.peak_force_n / noise if noise else None

    @property
    def failures(self) -> list[SupportTest]:
        return [test for test in self.tests if not test.passed]

    def as_dict(self) -> dict[str, object]:
        return {
            "variance_reduction": self.variance_reduction,
            "equal_weight_variance_reduction": self.equal_weight_variance_reduction,
            "prediction_variance_reduction": self.prediction_variance_reduction,
            "station_prediction_variance_reduction": self.station_prediction,
            "supporting_stations": self.supporting_stations,
            "supporting_gap_deg": self.supporting_gap_deg,
            "peak_force_n": self.peak_force_n,
            "noise_window_peaks_n": self.noise_peaks_n,
            "peak_to_noise": self.peak_to_noise,
            "channel_variance_reduction": self.channel_variance_reduction,
            "station_best_lag_s": self.station_lag_s,
            "tests": [test.as_dict() for test in self.tests],
        }


@dataclass
class StationSystems:
    """Fine-basis normal equations, kept per station so one can be left out."""

    by_station: dict[str, NormalEquations]
    total: NormalEquations


def station_systems(
    channels: list[StationChannel],
    kernels: list[TraceKernel],
    *,
    n_basis: int,
    shift: int,
    dt: float,
) -> StationSystems:
    grouped: dict[str, list[TraceKernel]] = {}
    for channel, kernel in zip(channels, kernels, strict=True):
        grouped.setdefault(channel.station_key, []).append(kernel)
    by_station = {
        key: accumulate(group, n_basis=n_basis, stride=1, shift=shift, dt=dt)
        for key, group in sorted(grouped.items())
    }
    parts = list(by_station.values())
    total = NormalEquations(
        ata=np.sum([p.ata for p in parts], axis=0),
        atd=np.sum([p.atd for p in parts], axis=0),
        dtd=sum(p.dtd for p in parts),
        n_data=sum(p.n_data for p in parts),
        n_basis=n_basis,
    )
    return StationSystems(by_station=by_station, total=total)


def _without(total: NormalEquations, part: NormalEquations) -> NormalEquations:
    return NormalEquations(
        ata=total.ata - part.ata,
        atd=total.atd - part.atd,
        dtd=total.dtd - part.dtd,
        n_data=total.n_data - part.n_data,
        n_basis=total.n_basis,
    )


def _unclipped_reduction(misfit: float, power: float) -> float:
    return 1.0 - misfit / power if power > 0 else 0.0


def _misfit(system: NormalEquations, coefficients: np.ndarray) -> float:
    return system.residual_norm_sq(coefficients)


def peak_of(forces: np.ndarray) -> float:
    return float(np.linalg.norm(forces, axis=0).max())


def leave_one_station_out(
    systems: StationSystems,
    *,
    lambda_value: float,
    zero_endpoints: bool,
    zero_net_impulse: bool = False,
    solutions: list[np.ndarray] | None = None,
) -> tuple[float, dict[str, float]]:
    """How well the other stations' force predicts each station. Not clipped at zero.

    Each of those forces is appended to `solutions` when a list is given.
    """
    misfits, powers = 0.0, 0.0
    per_station: dict[str, float] = {}
    for key, part in systems.by_station.items():
        rest = _without(systems.total, part)
        if len(systems.by_station) < 2 or float(np.trace(rest.ata)) <= 0:
            per_station[key] = 0.0
            misfits, powers = misfits + part.dtd, powers + part.dtd
            continue
        solution = solve_normal(
            rest,
            stride=1,
            zero_endpoints=zero_endpoints,
            zero_net_impulse=zero_net_impulse,
            lambda_value=lambda_value,
        )
        if solutions is not None:
            solutions.append(solution.forces)
        misfit = _misfit(part, solution.coefficients)
        per_station[key] = _unclipped_reduction(misfit, part.dtd)
        misfits, powers = misfits + misfit, powers + part.dtd
    return _unclipped_reduction(misfits, powers), per_station


def noise_window_peaks(
    systems: StationSystems,
    channels: list[StationChannel],
    kernels: list[TraceKernel],
    *,
    lambda_value: float,
    shift: int,
    dt: float,
    zero_endpoints: bool,
    zero_net_impulse: bool = False,
) -> list[float]:
    """Peak force the event's own linear operator returns for each pre-event noise window."""
    n_basis = systems.total.n_basis
    n_windows = min((len(c.noise_windows) for c in channels), default=0)
    if n_windows == 0:
        return []
    right = np.zeros((3 * n_basis, n_windows))
    for channel, kernel in zip(channels, kernels, strict=True):
        for index in range(n_windows):
            right[:, index] += kernel.weight**2 * np.concatenate(
                [
                    correlate_basis(
                        row,
                        channel.noise_windows[index],
                        n_basis=n_basis,
                        stride=1,
                        shift=shift,
                        dt=dt,
                    )
                    for row in kernel.kernels
                ]
            )
    solved = regularised_solutions(
        systems.total,
        right,
        lambda_value=lambda_value,
        zero_endpoints=zero_endpoints,
        zero_net_impulse=zero_net_impulse,
    )
    return [peak_of(solved[:, i].reshape(3, n_basis)) for i in range(n_windows)]


def _station_lags(
    channels: list[StationChannel],
    kernels: list[TraceKernel],
    predictions: dict[str, np.ndarray],
    config: LfhConfig,
) -> dict[str, float]:
    """The shift of the records that best matches the prediction. Positive: data arrive late.

    Evidence for a later version. The solution never sees it.
    """
    noise = config.noise
    assert noise is not None
    grouped: dict[str, list[tuple[StationChannel, TraceKernel]]] = {}
    for channel, kernel in zip(channels, kernels, strict=True):
        grouped.setdefault(channel.station_key, []).append((channel, kernel))
    out: dict[str, float] = {}
    for key, members in sorted(grouped.items()):
        distance = members[0][0].distance_deg
        limit = min(noise.lag_base_s + noise.lag_per_degree_s * distance, noise.max_lag_s)
        reach = int(limit / config.dt_s)
        best = (-np.inf, 0)
        for lag in sorted(range(-reach, reach + 1), key=abs):
            score = 0.0
            for channel, kernel in members:
                model, data = predictions[channel.key], channel.data
                if lag >= 0:
                    pair = data[lag:], model[: model.size - lag]
                else:
                    pair = data[:lag], model[-lag:]
                score += kernel.weight**2 * float(pair[0] @ pair[1])
            if score > best[0]:
                best = (score, lag)
        out[key] = best[1] * config.dt_s
    return out


def assess(
    channels: list[StationChannel],
    kernels: list[TraceKernel],
    systems: StationSystems,
    solution: InversionResult,
    *,
    shift: int,
    config: LfhConfig,
) -> Support:
    """Run R2-R5 on a solved force history. Every test is evaluated."""
    noise = config.noise
    assert noise is not None
    predictions = {
        kernel.key: predict(
            kernel.kernels,
            solution.forces,
            n_time=channel.data.size,
            shift=shift,
            dt=config.dt_s,
        )
        for channel, kernel in zip(channels, kernels, strict=True)
    }
    per_channel = {
        c.key: _unclipped_reduction(
            float(np.sum((c.data - predictions[c.key]) ** 2)), float(c.data @ c.data)
        )
        for c in channels
    }
    without: list[np.ndarray] = []
    pooled, per_station = leave_one_station_out(
        systems, lambda_value=solution.lambda_value, solutions=without, **config.constraints
    )
    bearing = runout_bearing_of(solution.forces, config)
    turns = [runout_bearing_of(forces, config) - bearing for forces in without]
    supporting = [k for k, v in per_station.items() if v >= noise.min_station_prediction_vr]
    azimuths = {c.station_key: c.azimuth_deg for c in channels}
    support = Support(
        variance_reduction=_unclipped_reduction(
            _misfit(systems.total, solution.coefficients), systems.total.dtd
        ),
        equal_weight_variance_reduction=float(np.mean(list(per_channel.values()))),
        prediction_variance_reduction=pooled,
        station_prediction=per_station,
        supporting_stations=supporting,
        supporting_gap_deg=azimuthal_gap([azimuths[k] for k in supporting]),
        peak_force_n=peak_of(solution.forces),
        noise_peaks_n=noise_window_peaks(
            systems,
            channels,
            kernels,
            lambda_value=solution.lambda_value,
            shift=shift,
            dt=config.dt_s,
            **config.constraints,
        ),
        channel_variance_reduction=per_channel,
        station_lag_s=_station_lags(channels, kernels, predictions, config),
        bearing_turn_deg=max((abs((t + 180.0) % 360.0 - 180.0) for t in turns), default=180.0),
    )
    support.tests = support_tests(support, config)
    return support


def support_tests(support: Support, config: LfhConfig) -> list[SupportTest]:
    """R2-R5 against their floors. Pure, so each floor can be tested on its own."""
    noise = config.noise
    assert noise is not None
    floor = config.stations.min_variance_reduction
    ratio = support.peak_to_noise
    n_windows = len(support.noise_peaks_n)
    n_support = len(support.supporting_stations)
    return [
        SupportTest(
            "R2 fit",
            support.variance_reduction >= floor
            and support.equal_weight_variance_reduction >= floor,
            f"variance reduction {support.variance_reduction:.3f} weighted and "
            f"{support.equal_weight_variance_reduction:.3f} with equal channel weights "
            f"(floor {floor:.2f} for both)",
        ),
        SupportTest(
            "R3 prediction",
            support.prediction_variance_reduction >= noise.min_prediction_vr,
            f"leave-one-station-out variance reduction "
            f"{support.prediction_variance_reduction:.3f} (floor {noise.min_prediction_vr:.2f})",
        ),
        SupportTest(
            "R4 support",
            n_support >= noise.min_supporting_stations
            and support.supporting_gap_deg <= noise.max_supporting_gap_deg,
            f"{n_support} station(s) predicted at {noise.min_station_prediction_vr:.2f} or "
            f"better, gap {support.supporting_gap_deg:.0f} deg "
            f"(need {noise.min_supporting_stations} within {noise.max_supporting_gap_deg:.0f})",
        ),
        SupportTest(
            "R5 amplitude",
            ratio is not None
            and n_windows >= noise.min_noise_windows
            and ratio >= noise.min_peak_to_noise,
            f"peak force {support.peak_force_n:.2e} N is "
            + (f"{ratio:.1f}" if ratio is not None else "an unknown multiple of")
            + f" times the median of {n_windows} noise windows "
            f"(need {noise.min_peak_to_noise:g} times, {noise.min_noise_windows} windows)",
        ),
    ]
