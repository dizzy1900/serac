"""Why M2's directions come out wrong. Looked at BEFORE config 0.5.0 was planned: not blind.

    python scripts/diagnose_lfh_v05.py synthetic taan-fiord-2015  # 1 to 2 min per geometry
    python scripts/diagnose_lfh_v05.py summary                    # also reads 0.4.0's own rows

`synthetic` repeats the 0.4.0 synthetics (same horizontal forces, noise windows and truth) with the
source at the nominal position and a 5 s force basis, which makes a solution cost milliseconds. It
solves each case under several source windows and smoothness priors, reads the bearing by several
definitions and measures candidate tests for an undecided direction. `curved` does the same on
slopes that change and `timing` on slides that start early or late, or last long. `random` draws the
direction and the start and adds weaker forces; an independent review added it. `quakes` takes the
earthquake windows, `events` the four development events, and `candidates` tries one possible cause
of Taan Fiord's bearing at a time.

Two things differ from 0.4.0's own synthetics on purpose. Their vertical force has the sign of a
mass that slides UPHILL; `PATHS` here gives both signs. And the noise-free record is filtered once
and scaled, which leaves out the tapers of the long record.

SYNTHETIC forces in recorded noise that 0.4.0 has already used. Langtang, Blatten and the ten
validation events are not opened.
"""

# ruff: noqa: T201  (a script; progress goes to stdout)
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import product
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from run_lfh_acceptance import GREENS, NULLS, Rows, _truth_model, read_rows
from run_lfh_acceptance import WINDOWS as QUAKE_LIST
from run_lfh_acceptance_v04 import HeldOut
from scipy.linalg import cho_factor, cho_solve, eigh, solve_triangular, toeplitz

from serac.adapters.seismic.syngine import SyngineGreensLibrary
from serac.models.lfh import acceptance_v04 as v04
from serac.models.lfh.acceptance import bearing_difference
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.gsf import KM_PER_DEGREE, GreensCache, TrialLocation, kernels_for
from serac.models.lfh.inversion import (
    balanced_basis,
    design_matrix,
    predict,
    second_difference_operator,
)
from serac.models.lfh.pipeline import LONG_RECORDS, screen
from serac.models.lfh.trajectory import momentum_axis_bearing, runout_azimuth
from serac.models.lfh.waveforms import (
    StationChannel,
    azimuthal_gap,
    bandpass,
    cap_stations,
    geometry_of,
    noise_gate,
    noise_weights,
    read_event_waveforms,
    refusal_reason,
    sane_channels,
)
from serac.ports.greens import EarthModel

ROWS = Path("reports/m2/v0.4.0/windows.jsonl")
WORK = Path("data/interim/lfh_v05")
OUT = Path("reports/m2/v0.5.0/diagnosis.json")
STRIDE, FULL = 5, 61
LAMBDAS = np.geomspace(1e-4, 1e4, 40)
#: Tangent of the slope where the slide starts and where it stops. Negative is a mass that slides
#: uphill, as 0.4.0's synthetics had it. The curved ones end on the flat or run up the far side.
PATHS = {
    "synthetic": ((-0.5, -0.5), (0.5, 0.5), (0.25, 0.25)),
    "curved": ((0.7, 0.0), (0.7, -0.2)),
}
#: `timing`: length of the slide and when it starts after the given origin, s. The 0.4.0 synthetics
#: all start at 20 s and are over by 170 s, which no force window should be allowed to rely on.
TIMINGS = (
    (120.0, -25.0),
    (120.0, 60.0),
    (180.0, 0.0),
    (180.0, 40.0),
    (210.0, -20.0),
    (210.0, 5.0),
    (240.0, 0.0),
)
PATHS["timing"] = ((0.5, 0.5),)
#: Force window: length and lead before origin, s.
WINDOWS = {
    "300": (300, 60),
    "240": (240, 60),
    "210": (210, 30),
    "180": (180, 30),
    "120": (120, 30),
}
N_DRAWS = 200
#: The methods the summary shows in full.
SHOWN = ("flat 300", "flat 240", "flat 210", "spectral 240", "spectral 210")
#: The window and the weights, each changed alone and together.
EQUAL = ("flat 300", "flat 210", "spectral 300", "spectral 210")


# --- solving on part of the window -------------------------------------------------------------


@dataclass
class Solved:
    """One solution on the 5 s basis, and the posterior it is the middle of."""

    forces: np.ndarray  # (3, FULL), zero outside the window
    lam: float
    evidence: float
    factor: Any
    variance: float
    basis: np.ndarray  # reduced coordinates to 3 * FULL coefficients
    reduced: np.ndarray

    def draws(self, n: int, rng: np.random.Generator) -> np.ndarray:
        """`(n, 3, FULL)` forces from the Gaussian posterior."""
        c, low = self.factor
        z = rng.standard_normal((self.reduced.size, n))
        x = solve_triangular(c, z, lower=low, trans="N" if not low else "T")
        moved = self.reduced[:, None] + math.sqrt(self.variance) * x
        return np.asarray((self.basis @ moved).T.reshape(n, 3, FULL))


def span(window: tuple[int, int]) -> tuple[int, int]:
    """First coefficient of a window in the 300 s basis, and its number of coefficients."""
    length, lead = window
    return (60 - lead) // STRIDE, length // STRIDE + 1


def constraint_basis(window: tuple[int, int], *, zero_impulse: bool = True) -> np.ndarray:
    first, n = span(window)
    inner = balanced_basis(n - 2) if zero_impulse else np.eye(n - 2)
    block = np.zeros((FULL, inner.shape[1]))
    block[first + 1 : first + n - 1] = inner
    return np.kron(np.eye(3), block)


def penalty(window: tuple[int, int], order: int) -> np.ndarray:
    first, n = span(window)
    if order == 2:
        rows = second_difference_operator(n, zero_endpoints=True)
    else:
        rows = np.diff(np.eye(n), axis=0)[:, 1:-1]
    block = np.zeros((FULL, FULL))
    inside = slice(first + 1, first + n - 1)
    block[inside, inside] = rows.T @ rows
    return np.kron(np.eye(3), block)


class Prior:
    """A source window, a smoothness order and the constraint, with their matrices."""

    def __init__(self, window: str, order: int = 2, *, zero_impulse: bool = True) -> None:
        self.basis = constraint_basis(WINDOWS[window], zero_impulse=zero_impulse)
        self.smooth = self.basis.T @ penalty(WINDOWS[window], order) @ self.basis

    def solve(self, normal: Part, share: float, lam: float | None = None) -> Solved:
        gram = self.basis.T @ normal.ata @ self.basis
        right = self.basis.T @ normal.atd
        smooth = self.smooth * float(np.trace(gram) / np.trace(self.smooth))
        n_free = normal.n_data * share
        evidence, misfit, chosen = math.nan, math.nan, lam or 0.0
        if lam is None:
            power, vectors = eigh(gram, smooth)
            power = np.maximum(power, 0.0)
            projected = vectors.T @ right
            damped = power + LAMBDAS[:, None] ** 2
            left = np.maximum(
                normal.dtd - np.sum(projected**2 / damped, axis=1), 1e-12 * normal.dtd
            )
            likely = 0.5 * np.sum(
                np.log(LAMBDAS[:, None] ** 2 / damped), axis=1
            ) - 0.5 * n_free * np.log(left)
            index = int(np.argmax(likely))
            evidence, misfit = float(likely[index]), float(left[index])
            chosen = float(LAMBDAS[index])
        factor = cho_factor(gram + chosen**2 * smooth, lower=True)
        reduced = cho_solve(factor, right)
        return Solved(
            forces=(self.basis @ reduced).reshape(3, FULL),
            lam=chosen,
            evidence=evidence,
            factor=factor,
            variance=misfit / n_free,
            basis=self.basis,
            reduced=reduced,
        )


# --- reading a direction from a force ----------------------------------------------------------


def downhill_bearing(forces: np.ndarray) -> float:
    """The lower end of the line the whole force acts along (its principal axis in 3-D).

    A mass that slides down a slope accelerates and brakes along that slope, so its force lies on
    one inclined line and the lower end of it is where the mass went, whatever the time history.
    """
    _, axes = np.linalg.eigh(forces @ forces.T)
    axis = axes[:, 2] if axes[0, 2] < 0 else -axes[:, 2]
    return float(math.degrees(math.atan2(axis[2], axis[1])) % 360.0)


def downhill_cosine(forces: np.ndarray) -> float:
    """Correlation of the upward force with the force against the runout: 1 is a downhill slide.

    The runout is the momentum bearing of 0.4.0. -1 says that this bearing points uphill.
    """
    bearing = math.radians(momentum_axis_bearing(forces, dt=float(STRIDE)))
    along = math.cos(bearing) * forces[1] + math.sin(bearing) * forces[2]
    size = float(np.linalg.norm(along) * np.linalg.norm(forces[0]))
    return float(-forces[0] @ along) / size if size > 0 else 0.0


def momentum_margin(forces: np.ndarray) -> float:
    """Largest momentum along the runout over the largest against it, capped at 100."""
    bearing = math.radians(momentum_axis_bearing(forces, dt=float(STRIDE)))
    along = math.cos(bearing) * forces[1] + math.sin(bearing) * forces[2]
    momentum = -np.cumsum(along)
    return float(min(momentum.max() / max(-momentum.min(), 1e-9 * momentum.max()), 100.0))


def reversal_cost(solved: Solved, dtd: float) -> float:
    """Share of the weighted data power lost when the largest momentum is forced to zero.

    The fit difference between the two directions: below it lies the solution that points back.
    """
    bearing = math.radians(momentum_axis_bearing(solved.forces, dt=float(STRIDE)))
    along = math.cos(bearing) * solved.forces[1] + math.sin(bearing) * solved.forces[2]
    peak = int(np.argmax(-np.cumsum(along)))
    pick = np.zeros((3, FULL))
    pick[1, : peak + 1], pick[2, : peak + 1] = math.cos(bearing), math.sin(bearing)
    row = solved.basis.T @ pick.reshape(-1)
    value = float(row @ solved.reduced)
    return value**2 / float(row @ cho_solve(solved.factor, row)) / dtd


def opposed(forces: np.ndarray, draws: np.ndarray) -> float:
    """Share of posterior draws whose momentum bearing is more than 90 degrees from this one."""
    bearing = momentum_axis_bearing(forces, dt=float(STRIDE))
    turned = [
        bearing_difference(momentum_axis_bearing(d, dt=float(STRIDE)), bearing) > 90 for d in draws
    ]
    return float(np.mean(turned))


# --- one geometry ------------------------------------------------------------------------------


@dataclass
class Part:
    """One station's weighted system, and what the same operator is given for each noise block."""

    ata: np.ndarray
    atd: np.ndarray
    dtd: float
    noise: np.ndarray  # (3 * FULL, noise blocks)
    n_data: int

    def misfit(self, x: np.ndarray) -> float:
        return max(self.dtd - 2.0 * float(self.atd @ x) + float(x @ self.ata @ x), 0.0)


def pooled(parts: Sequence[Part]) -> Part:
    return Part(
        ata=np.sum([p.ata for p in parts], axis=0),
        atd=np.sum([p.atd for p in parts], axis=0),
        dtd=sum(p.dtd for p in parts),
        noise=np.sum([p.noise for p in parts], axis=0),
        n_data=sum(p.n_data for p in parts),
    )


def autocovariance(blocks: Sequence[np.ndarray]) -> np.ndarray:
    """Mean autocovariance of the noise blocks at lags of 0, 5, 10 ... s (biased, so it fades)."""
    size = blocks[0].size
    power = np.mean([np.abs(np.fft.rfft(b, 2 * size)) ** 2 for b in blocks], axis=0)
    return np.asarray(np.fft.irfft(power)[:size:STRIDE] / size)


class Case:
    """The records of one window on one geometry, and the systems they give at the true place.

    Everything is read every 5 s, which loses nothing: the band ends at 20 s.
    """

    def __init__(
        self,
        bench: HeldOut,
        noise: list[StationChannel],
        *,
        truth: bool,
        north_east_km: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        self.bench, self.config, self.noise = bench, bench.config, noise
        north, east = (km / KM_PER_DEGREE for km in north_east_km)
        place = TrialLocation(
            bench.latitude + north,
            bench.longitude + east / math.cos(math.radians(bench.latitude)),
            1000.0,
        )
        self.truth = bench.truth(noise, _truth_model(bench.event)) if truth else {}
        self.design = {
            k.key: design_matrix(
                k.kernels,
                n_time=self.config.n_window_samples,
                n_basis=FULL,
                stride=STRIDE,
                shift=self.config.greens_shift_samples,
                dt=self.config.dt_s,
            )[::STRIDE]
            for k in kernels_for(noise, place, bench.cache, {})
        }
        count = min(len(c.noise_windows) for c in noise)
        self.blocks = {
            c.key: np.stack([w[::STRIDE] for w in c.noise_windows[:count]], axis=1) for c in noise
        }
        self.covariance = {c.key: autocovariance(c.noise_windows) for c in noise}
        impulse = np.zeros(6001)
        impulse[3000] = 1.0
        shape = bandpass(impulse, dt=1.0, config=self.config)
        whole = np.correlate(shape, shape, mode="same")[3000:]
        self.band_shape = whole[: self.config.n_window_samples : STRIDE] / whole[0]

    def ground(self, channel: StationChannel, force: np.ndarray) -> np.ndarray:
        n, early = self.config.n_window_samples, 900
        raw = predict(
            self.truth[channel.key],
            force,
            n_time=n + 2 * early,
            shift=self.config.unfiltered_shift_samples - early,
            dt=self.config.dt_s,
        )
        return bandpass(raw, dt=self.config.dt_s, config=self.config)[early : early + n]

    def gated(self, signal: dict[str, np.ndarray] | None) -> list[StationChannel] | None:
        loud = self.noise
        if signal is not None:
            loud = [replace(c, data=c.data + signal[c.key]) for c in loud]
        kept, _ = noise_gate(sane_channels(loud, self.config)[0], self.config)
        kept, _ = cap_stations(kept, self.config)
        if not kept or refusal_reason(geometry_of(kept), self.config) is not None:
            return None
        return kept

    def parts(self, channels: list[StationChannel], weighting: str) -> dict[str, Part]:
        """Per station. `flat` is 0.4.0's one number per channel, `spectral` follows its noise.

        Spectral weights are the inverse of the covariance of what a channel cannot explain: the
        autocovariance of its noise, plus 0.4.0's Earth-model error (eps times the signal) with
        the spectrum of the band, plus 1 % white so that periods outside the band count for little.
        """
        assert self.config.noise is not None
        flat = noise_weights(channels, self.config)
        out: dict[str, list[Part]] = defaultdict(list)
        for c in channels:
            design, data = self.design[c.key], c.data[::STRIDE]
            blocks = self.blocks[c.key]
            if weighting == "flat":
                left = design * flat[c.key] ** 2 * STRIDE
                turned = data * flat[c.key] ** 2 * STRIDE
            else:
                extra = self.config.noise.weight_eps**2 * max(c.rms**2 - c.noise_rms**2, 0.0)
                column = self.covariance[c.key] + extra * self.band_shape
                column[0] *= 1.01
                factor = cho_factor(toeplitz(column), lower=True)
                left, turned = cho_solve(factor, design), cho_solve(factor, data)
            out[c.station_key].append(
                Part(
                    design.T @ left,
                    left.T @ data,
                    float(data @ turned),
                    left.T @ blocks,
                    c.data.size,
                )
            )
        return {k: pooled(v) for k, v in sorted(out.items())}


def peak(forces: np.ndarray) -> float:
    return float(np.linalg.norm(forces, axis=0).max())


def judge(
    channels: list[StationChannel],
    parts: dict[str, Part],
    prior: Prior,
    share: float,
    scale: dict[str, Part],
) -> tuple[Solved, dict[str, Any], Part]:
    """Solve, and answer R2 to R5 as 0.4.0 does (its fit with equal weights left out).

    `scale` holds the systems every fit is measured in: 0.4.0's own, whatever the weights, so that
    one floor means the same for every method.
    """
    total = pooled(list(parts.values()))
    solved = prior.solve(total, share)
    bearing = momentum_axis_bearing(solved.forces, dt=float(STRIDE))
    missed, turns, per_station = 0.0, [], {}
    for key, part in parts.items():
        rest = Part(
            total.ata - part.ata,
            total.atd - part.atd,
            total.dtd - part.dtd,
            total.noise,
            total.n_data - part.n_data,
        )
        other = prior.solve(rest, share, solved.lam).forces
        wrong = scale[key].misfit(other.reshape(-1))
        missed += wrong
        per_station[key] = 1.0 - wrong / scale[key].dtd
        turns.append(bearing_difference(momentum_axis_bearing(other, dt=float(STRIDE)), bearing))
    noise = solved.basis @ cho_solve(solved.factor, solved.basis.T @ total.noise)
    noise_peak = float(np.median([peak(row.reshape(3, FULL)) for row in noise.T]))
    supporting = [k for k, v in per_station.items() if v >= 0.2]
    azimuths = {c.station_key: c.azimuth_deg for c in channels}
    whole = pooled(list(scale.values()))
    fit = 1.0 - whole.misfit(solved.forces.reshape(-1)) / whole.dtd
    predicted, ratio = 1.0 - missed / whole.dtd, peak(solved.forces) / noise_peak
    enough = len(supporting) >= 5 and azimuthal_gap([azimuths[k] for k in supporting]) <= 200
    return (
        solved,
        {
            "fit": round(fit, 4),
            "prediction": round(predicted, 4),
            "supporting": len(supporting),
            "peak_to_noise": round(ratio, 3),
            "computed": bool(fit >= 0.2 and predicted >= 0.2 and enough and ratio >= 5),
            "loo_turn_deg": round(max(turns), 1),
            "evidence": round(solved.evidence, 3),
            "lambda": float(f"{solved.lam:.3g}"),
        },
        total,
    )


def readings(solved: Solved) -> dict[str, Any]:
    forces = solved.forces
    return {
        "peak_n": float(f"{peak(forces):.4g}"),
        "momentum_deg": round(momentum_axis_bearing(forces, dt=float(STRIDE)), 1),
        "downhill_deg": round(downhill_bearing(forces), 1),
        "displacement_deg": round(runout_azimuth(forces, dt=float(STRIDE)), 1),
        "downhill_cosine": round(downhill_cosine(forces), 3),
        "momentum_margin": round(momentum_margin(forces), 3),
    }


METHODS = (
    *(("flat", w, 2) for w in ("300", "240", "210", "180", "120")),
    ("flat", "300", 1),
    *(("spectral", w, 2) for w in ("300", "240", "210")),
)


def solve_all(
    case: Case,
    signal: dict[str, np.ndarray] | None,
    priors: dict[tuple[str, int], Prior],
    rng: np.random.Generator,
) -> dict[str, dict[str, Any]] | None:
    """Every method on one set of records, or None when the geometry is refused."""
    channels = case.gated(signal)
    if channels is None:
        return None
    share = case.config.independent_share
    assert share is not None
    out = {}
    systems = {w: case.parts(channels, w) for w in ("flat", "spectral")}
    for weighting, window, order in METHODS:
        solved, row, total = judge(
            channels, systems[weighting], priors[window, order], share, systems["flat"]
        )
        row |= readings(solved)
        if row["computed"] and order == 2:
            row["opposed_share"] = opposed(solved.forces, solved.draws(N_DRAWS, rng))
            row["reversal_cost"] = float(f"{reversal_cost(solved, total.dtd):.3g}")
        out[f"{weighting} {window}" + (" first" if order == 1 else "")] = row
    return out


def make_priors() -> dict[tuple[str, int], Prior]:
    return {(window, order): Prior(window, order) for _, window, order in METHODS}


def in_range(bench: HeldOut, channels: list[StationChannel]) -> list[StationChannel]:
    limits = bench.config.stations
    return [
        c for c in channels if limits.min_distance_deg <= c.distance_deg <= limits.max_distance_deg
    ]


def slide(unit: np.ndarray, azimuth_deg: float, path: tuple[float, float]) -> np.ndarray:
    """SYNTHETIC. The force of a mass that follows `unit`'s horizontal force down a given path.

    The slope goes from its first to its last tangent in proportion to the distance travelled, and
    the mass is at rest before and after in the vertical too. Peak 1.
    """
    azimuth = math.radians(azimuth_deg)
    push = math.cos(azimuth) * unit[1] + math.sin(azimuth) * unit[2]
    momentum = np.cumsum(push)  # of the mass, against the push
    travelled = np.cumsum(momentum)
    tangent = path[0] + (path[1] - path[0]) * travelled / travelled[-1]
    up = np.diff(momentum * tangent, prepend=0.0)
    force = np.vstack([up, unit[1], unit[2]])
    return force / peak(force)


def run_synthetic(event: str, part: tuple[int, int], suite: str = "synthetic") -> None:
    bench = HeldOut(Path(".").resolve(), event)
    config: LfhConfig = bench.config
    peaks = v04.FAR_FORCES_N if event in v04.FAR else (2e11,)
    if suite != "synthetic" and event in v04.FAR:
        peaks = (3e12,)
    priors = make_priors()
    stream, inventory = bench.synthetic_noise()
    rows = Rows(WORK / f"{suite}.{event}.{part[0]}of{part[1]}.jsonl")
    trials = list(enumerate(v04.synthetic_origins(event, bench.origin)))
    for index, trial in trials[part[0] :: part[1]]:
        rng = np.random.default_rng([20261230, index])
        noise = in_range(bench, bench.prepare(stream, inventory, trial))
        case = Case(bench, noise, truth=True)
        azimuth = v04.FORCE_AZIMUTHS_DEG[index % 3]
        for kind in v04.SHAPES:
            for duration, start in (
                TIMINGS if suite == "timing" else [(d, 20.0) for d in v04.DURATIONS_S[1:]]
            ):
                # `shaped_force` starts 20 s after its origin; another lead moves that.
                clock = config.model_copy(update={"source_lead_s": 40.0 + start})
                unit = v04.shaped_force(kind, duration, 1.0, azimuth, clock)
                for path in PATHS[suite]:
                    force = slide(unit, azimuth, path)
                    clean = {c.key: case.ground(c, force) for c in noise}
                    name = f"{path[0]}" if path[0] == path[1] else f"{path[0]} to {path[1]}"
                    for force_n in peaks:
                        # The weakest far force is only needed to repeat 0.4.0's own cases.
                        if force_n < 1e12 and event in v04.FAR and path[0] > 0:
                            continue
                        key = f"{event}/{force_n:.0e}/{kind}/{duration:.0f}/{index}/{name}"
                        if suite == "timing":
                            key += f"/from {start:.0f} s"
                        if key in rows.done:
                            continue
                        signal = {k: force_n * v for k, v in clean.items()}
                        found = solve_all(case, signal, priors, rng)
                        head = {
                            "provenance": "synthetic",
                            "slope": path[0],
                            "slope_at_the_end": path[1],
                            "event": event,
                            "duration_s": duration,
                            "starts_s": start,
                            "true_peak_n": force_n,
                            "true_bearing_deg": (azimuth + 180.0) % 360.0,
                            "kind": kind,
                            "window": index,
                        }
                        rows.add(key, head | {"methods": found})
        print(f"{event} window {index}", flush=True)


def run_curved(event: str, part: tuple[int, int]) -> None:
    run_synthetic(event, part, "curved")


def run_timing(event: str, part: tuple[int, int]) -> None:
    run_synthetic(event, part, "timing")


def run_random(event: str, part: tuple[int, int]) -> None:
    """Drawn directions and starts, as the plan of 0.5.0 draws them, and a weaker force as well.

    Added by the independent review of 30 December 2026, after the plan was written. The other
    parts push in three directions, start at one time and leave the weak forces out.
    """
    bench = HeldOut(Path(".").resolve(), event)
    peaks = (5e11, 3e12) if event in v04.FAR else (1e11, 2e11)
    priors = make_priors()
    stream, inventory = bench.synthetic_noise()
    rows = Rows(WORK / f"random.{event}.{part[0]}of{part[1]}.jsonl")
    trials = list(enumerate(v04.synthetic_origins(event, bench.origin)))
    for index, trial in trials[part[0] :: part[1]]:
        noise = in_range(bench, bench.prepare(stream, inventory, trial))
        case = Case(bench, noise, truth=True)
        for number, (kind, duration) in enumerate(product(v04.SHAPES, v04.DURATIONS_S[1:])):
            rng = np.random.default_rng(
                [20261231, (*v04.NEAR, *v04.FAR).index(event), index, number]
            )
            azimuth, start = float(rng.uniform(0.0, 360.0)), float(rng.uniform(-20.0, 30.0))
            clock = bench.config.model_copy(update={"source_lead_s": 40.0 + start})
            unit = v04.shaped_force(kind, duration, 1.0, azimuth, clock)
            for slope in (0.5, 0.25):
                force = slide(unit, azimuth, (slope, slope))
                clean = {c.key: case.ground(c, force) for c in noise}
                for force_n in peaks:
                    key = f"{event}/{force_n:.0e}/{kind}/{duration:.0f}/{index}/{slope}"
                    if key in rows.done:
                        continue
                    signal = {k: force_n * v for k, v in clean.items()}
                    head = {
                        "provenance": "synthetic",
                        "slope": slope,
                        "event": event,
                        "duration_s": duration,
                        "starts_s": round(start, 1),
                        "true_peak_n": force_n,
                        "true_bearing_deg": (azimuth + 180.0) % 360.0,
                        "kind": kind,
                        "window": index,
                    }
                    rows.add(key, head | {"methods": solve_all(case, signal, priors, rng)})
        print(f"{event} window {index}", flush=True)


def run_quakes(event: str, part: tuple[int, int]) -> None:
    """The earthquake windows of 0.3.0 and 0.4.0. Each method takes the place that fits best.

    0.4.0 searches 121 places within 10 km, and that raises an earthquake's fit. Here there are 25.
    """
    bench = HeldOut(Path(".").resolve(), event)
    listing = json.loads((bench.repo / QUAKE_LIST).read_text(encoding="utf-8"))["sets"][event]
    inventory = bench.inventory(listing["stations_from"])
    rows, priors = Rows(WORK / f"quakes.{event}.{part[0]}of{part[1]}.jsonl"), make_priors()
    for number, window in enumerate([w for w in listing["windows"] if w["usable"]]):
        key = f"{event}/{window['kind']}/{window['comcat_id']}"
        if number % part[1] != part[0] or key in rows.done:
            continue
        stream = bench.stream([bench.repo / NULLS / "quakes" / event / window["file"]])
        trial = datetime.fromisoformat(window["trial_origin_utc"].replace("Z", "+00:00"))
        noise = in_range(bench, bench.prepare(stream, inventory, trial))
        found = None
        if noise:
            for place in product((-10.0, -5.0, 0.0, 5.0, 10.0), repeat=2):
                case = Case(bench, noise, truth=False, north_east_km=place)
                here = solve_all(case, None, priors, np.random.default_rng([20261230, number]))
                if here is None:
                    break
                here = {m: r | {"north_east_km": place} for m, r in here.items()}
                best = found or here
                found = {m: max(best[m], here[m], key=lambda r: r["fit"]) for m in here}
        rows.add(key, {"magnitude": window["magnitude"], "methods": found})


def event_records(bench: HeldOut, station_set: str) -> list[StationChannel]:
    """The committed two-hour records of a development event. None of these four is blind."""
    folder = bench.repo / LONG_RECORDS / station_set / bench.event
    stream, inventory = read_event_waveforms(folder)
    return bench.prepare(stream, inventory, bench.target.origin_utc)


def run_events(event: str, part: tuple[int, int]) -> None:
    """Every method on the recorded event, at its published place."""
    bench, priors = HeldOut(Path(".").resolve(), event), make_priors()
    rows = Rows(WORK / f"events.{event}.0of1.jsonl")
    for station_set in ("multiband",) if event == v04.CHAMOLI else ("multiband", "lh"):
        case = Case(bench, in_range(bench, event_records(bench, station_set)), truth=False)
        found = solve_all(case, None, priors, np.random.default_rng(20261230))
        rows.add(f"{event}/{station_set}", {"methods": found})


def _changed(config: LfhConfig, **blocks: dict[str, Any]) -> LfhConfig:
    return config.model_copy(
        update={
            name: getattr(config, name).model_copy(update=values) for name, values in blocks.items()
        }
    )


def _late(channel: StationChannel, seconds: float) -> StationChannel:
    """The same record read `seconds` later, which is what a slower Earth model would predict."""
    index = np.arange(channel.data.size, dtype=float)
    return replace(channel, data=np.interp(index + seconds, index, channel.data))


def _candidates(
    channels: list[StationChannel], config: LfhConfig, used: list[str]
) -> Iterator[tuple[str, str, list[StationChannel], LfhConfig, tuple[float, float]]]:
    """(candidate, what was changed, records, configuration, shift of the source in km N and E)."""
    here = (0.0, 0.0)
    yield "none", "as it is", channels, config, here
    for key in used:
        flipped = [replace(c, data=-c.data) if c.station_key == key else c for c in channels]
        yield "polarity", f"{key} turned over", flipped, config, here
    for key in used:
        rest = [c for c in channels if c.station_key != key]
        yield "one station", f"without {key}", rest, config, here
    vertical = [c for c in channels if c.component == "Z"]
    yield "sensor azimuth", "verticals only, which have none", vertical, config, here
    level = [c for c in channels if c.component != "Z"]
    yield "sensor azimuth", "horizontals only", level, config, here
    old = _changed(config, repair={"rotate_with_arrival": False})
    yield "rotation", "azimuth at the source, as before 0.4.0", channels, old, here
    for rate in (-2.0, -1.0, 1.0, 2.0):
        moved = [_late(c, rate * c.distance_deg) for c in channels]
        yield "earth model", f"records read {rate:+.0f} s a degree later", moved, config, here
    for seed in range(4):
        rng = np.random.default_rng([20261230, seed])
        delay = {k: rng.normal(0.0, 2.0) for k in sorted({c.station_key for c in channels})}
        moved = [_late(c, delay[c.station_key]) for c in channels]
        yield "earth model", f"random delays of 2 s, draw {seed}", moved, config, here
    other = config.model_copy(update={"earth_model": EarthModel.ak135f_5s})
    yield "earth model", "ak135f instead of PREM", channels, other, here
    for north, east in ((5.0, 0.0), (-5.0, 0.0), (0.0, 5.0), (0.0, -5.0)):
        yield (
            "point source",
            f"moved {north:+.0f} km N, {east:+.0f} km E",
            channels,
            config,
            (
                north,
                east,
            ),
        )
    for depth in (500.0, 2000.0):
        deep = _changed(config, grid={"depths_m": (depth,)})
        yield "point source", f"{depth:.0f} m deep", channels, deep, here
    free = _changed(config, repair={"zero_net_impulse": False})
    yield "zero impulse", "not required", channels, free, here
    calm = [c for c in channels if c.block_rms[0] < 3.0 * c.noise_rms]
    change = "without channels whose last noise block is 3 times their median"
    yield "noise before the slide", change, calm, config, here
    if config.source_duration_s == 300.0:
        for length, lead in ((240, 60), (210, 30), (180, 60), (150, 30), (120, 30)):
            short = config.model_copy(
                update={"source_duration_s": float(length), "source_lead_s": float(lead)}
            )
            yield "force window", f"{length} s from {lead} s before origin", channels, short, here


def run_taan(event: str, part: tuple[int, int]) -> None:
    """One candidate cause at a time, in the 300 s force window of 0.4.0 and in shorter ones.

    Full resolution through `pipeline.screen`, with the location held at the published place.
    """
    bench = HeldOut(Path(".").resolve(), event)
    # The one candidate that needs new Green's functions: ak135f at this event's stations.
    library = SyngineGreensLibrary(
        bench.repo / GREENS,
        repo_root=bench.repo,
        client=httpx.Client(
            follow_redirects=True,
            timeout=180.0,
            headers={"User-Agent": "generic-syngine-client/1.0"},
        ),
    )
    rows = Rows(WORK / f"candidates.{event}.0of1.jsonl")
    fixed = _changed(bench.config, grid={"half_width_km": 0.01, "spacing_km": 2.0})
    for station_set in ("multiband", "lh"):
        channels = event_records(bench, station_set)
        for length, lead in ((300, 60), (180, 30)):
            config = fixed.model_copy(
                update={"source_duration_s": float(length), "source_lead_s": float(lead)}
            )
            used: list[str] = []
            for turn in ("find", "run"):
                for cause, change, records, changed, shift in _candidates(channels, config, used):
                    if turn == "find" and cause != "none":
                        break
                    key = f"{event}/{station_set}/{length}/{cause}/{change}"
                    if turn == "run" and key in rows.done:
                        continue
                    result = screen(
                        records,
                        source_lat=bench.latitude + shift[0] / KM_PER_DEGREE,
                        source_lon=bench.longitude
                        + shift[1] / KM_PER_DEGREE / math.cos(math.radians(bench.latitude)),
                        config=changed,
                        cache=GreensCache(library, bench.ledger, changed),
                        diagnostics=False,
                    )
                    if turn == "find":
                        used = sorted({c.station_key for c in result.channels})
                        continue
                    row: dict[str, Any] = {
                        "station_set": station_set,
                        "window_s": length,
                        "cause": cause,
                        "change": change,
                        "refused": result.refusal,
                    }
                    if result.final is not None and result.support is not None:
                        forces = result.final.forces
                        row |= {
                            "bearing_deg": round(momentum_axis_bearing(forces, dt=1.0), 1),
                            "downhill_deg": round(downhill_bearing(forces), 1),
                            "downhill_cosine": round(downhill_cosine(forces), 3),
                            "peak_n": float(f"{peak(forces):.4g}"),
                            "fit": round(result.support.variance_reduction, 4),
                            "prediction": round(result.support.prediction_variance_reduction, 4),
                        }
                    rows.add(key, row)
            print(f"{event} {station_set} {length} s done", flush=True)


# --- the summary ---------------------------------------------------------------------------------

#: Candidate tests for an undecided direction: name, field, limits tried, and whether low refuses.
CHECKS: tuple[tuple[str, str, tuple[float, ...], bool], ...] = (
    ("posterior draws that point back", "opposed_share", (0.05, 0.1, 0.2), False),
    ("fit lost by pointing back", "reversal_cost", (0.0005, 0.001, 0.002, 0.005), True),
    ("momentum along over against", "momentum_margin", (1.5, 2.0, 3.0, 5.0), True),
    ("turn when a station is left out, deg", "loo_turn_deg", (45.0, 90.0, 135.0), False),
    ("peak over noise", "peak_to_noise", (6.0, 7.0, 8.0, 10.0), True),
    ("fit", "fit", (0.6, 0.7, 0.8), True),
    ("slope test", "downhill_cosine", (-0.4, 0.0, 0.2, 0.3, 0.4, 0.5), True),
)
FLOORS = (0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5)


def _read(suite: str) -> list[dict[str, Any]]:
    return read_rows(list(WORK.glob(f"{suite}.*.jsonl")))


def _computed(rows: list[dict[str, Any]], method: str) -> list[tuple[dict[str, Any], Any]]:
    found = [(r, r["methods"][method]) for r in rows if r["methods"]]
    return [(r, m) for r, m in found if m["computed"]]


def _error(row: dict[str, Any], method: dict[str, Any], name: str) -> float:
    return bearing_difference(method[name], row["true_bearing_deg"])


def committed_rows() -> dict[str, Any]:
    """What separates the 57 reversed cases of 0.4.0 from the rest. No new run."""
    from scipy.stats import rankdata

    lines = ROWS.read_text(encoding="utf-8").splitlines()
    rows = [r for r in map(json.loads, lines) if r["key"].startswith("synthetic/")]
    rows = [r for r in rows if r["computed"] and r["duration_s"] >= 60]
    back = np.array([r["axis_bearing_error_deg"] >= 135 for r in rows])

    def counts(pick: Callable[[dict[str, Any]], Any]) -> dict[str, list[int]]:
        groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r, b in zip(rows, back, strict=True):
            groups[str(pick(r))][0] += int(b)
            groups[str(pick(r))][1] += 1
        return dict(sorted(groups.items()))

    ranks = {}
    for name in (
        "variance_reduction",
        "equal_weight_variance_reduction",
        "prediction_variance_reduction",
        "peak_to_noise",
        "peak_over_truth",
        "n_kept_stations",
        "kept_gap_deg",
        "supporting_gap_deg",
        "duration_s",
    ):
        values = np.array([r[name] for r in rows], dtype=float)
        n = int(back.sum())
        above = (rankdata(values)[back].sum() - n * (n + 1) / 2) / (n * (len(rows) - n))
        ranks[name] = {
            "median_reversed": float(f"{np.median(values[back]):.4g}"),
            "median_rest": float(f"{np.median(values[~back]):.4g}"),
            "chance_that_a_reversed_case_is_higher": round(float(above), 3),
        }
    return {
        "cases": len(rows),
        "reversed": int(back.sum()),
        "between_45_and_135": sum(45 < r["axis_bearing_error_deg"] < 135 for r in rows),
        "reversed_of_cases_by_length_s": counts(lambda r: int(r["duration_s"])),
        "by_shape": counts(lambda r: r["kind"]),
        "by_stations": counts(lambda r: r["key"].split("/")[1]),
        "by_force_n": counts(lambda r: f"{r['true_peak_n']:.0e}"),
        "by_stations_and_noise_window": counts(lambda r: f"{r['key'].split('/')[1]} {r['window']}"),
        "measures": ranks,
    }


def agreement(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Does the quick solver reproduce 0.4.0's own decisions and reversals?"""
    lines = ROWS.read_text(encoding="utf-8").splitlines()
    old = {r["key"]: r for r in map(json.loads, lines) if r["key"].startswith("synthetic/")}
    out: dict[str, int] = defaultdict(int)
    for row in rows:
        if row["slope"] != -0.5:
            continue
        before = old["synthetic/" + row["key"].rsplit("/", 1)[0]]
        now = row["methods"]["flat 300"] if row["methods"] else {"computed": False}
        out["cases"] += 1
        out["same_decision"] += int(before["computed"] == now["computed"])
        if before["computed"] and now["computed"]:
            was = before["axis_bearing_error_deg"] >= 135
            turned = _error(row, now, "momentum_deg") >= 135
            out["both_compute"] += 1
            out["reversed_in_both"] += int(was and turned)
            out["reversed_only_in_0.4.0"] += int(was and not turned)
            out["reversed_only_here"] += int(turned and not was)
    return dict(out)


def method_table(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    done = _computed(rows, method)
    momentum = np.array([_error(r, m, "momentum_deg") for r, m in done])
    lower = np.array([_error(r, m, "downhill_deg") for r, m in done])
    size = np.array([m["peak_n"] / r["true_peak_n"] for r, m in done])
    length = np.array([r["duration_s"] for r, _ in done])
    if not done:
        return {"cases": len(rows), "computed": 0}
    return {
        "cases": len(rows),
        "computed": len(done),
        "momentum_bearing": _bearing(momentum),
        "lower_end_bearing": _bearing(lower),
        "displacement_reversed": sum(_error(r, m, "displacement_deg") >= 135 for r, m in done),
        "median_peak_over_truth_by_length": {
            str(int(d)): round(float(np.median(size[length == d])), 3) for d in np.unique(length)
        },
        "peak_outside_a_factor_1.5": sum(wrong_size(r, m) for r, m in done),
    }


def equal_cases(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Reversals of every method on the same cases, whatever each method lets through.

    A method that refuses more is otherwise counted on easier cases.
    """
    solved = [r for r in rows if r["methods"]]
    shared = [r for r in solved if all(r["methods"][m]["computed"] for m in EQUAL)]

    def reversed_in(some: list[dict[str, Any]]) -> dict[str, int]:
        return {
            m: sum(_error(r, r["methods"][m], "momentum_deg") >= 135 for r in some) for m in EQUAL
        }

    return {
        "computed_by_all": len(shared),
        "reversed_of_these": reversed_in(shared),
        "inverted": len(solved),
        "reversed_before_any_refusal": reversed_in(solved),
    }


def _bearing(errors: np.ndarray) -> dict[str, float]:
    return {
        "median_error_deg": round(float(np.median(errors)), 1),
        "between_45_and_135": int(np.sum((errors > 45) & (errors < 135))),
        "reversed": int(np.sum(errors >= 135)),
    }


def check_table(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    """For each candidate test and limit: reversals caught, and good directions refused."""
    done = _computed(rows, method)
    errors = np.array([_error(r, m, "momentum_deg") for r, m in done])
    back, good = errors >= 135, errors <= 45
    out: dict[str, Any] = {"computed": len(done), "reversed": int(back.sum())}
    for name, field, limits, low in CHECKS:
        if any(field not in m for _, m in done):
            continue
        values = np.array([m[field] for _, m in done], dtype=float)
        out[name] = {
            f"{'under' if low else 'over'} {limit:g}": {
                "caught": int(np.sum(back & hit)),
                "falsely_refused": int(np.sum(good & hit)),
                "false_refusal_rate": round(float(np.mean(hit[good])), 4),
            }
            for limit in limits
            for hit in [(values < limit) if low else (values > limit)]
        }
    return out


def outlasts(row: dict[str, Any]) -> bool:
    """The slide ends after the 210 s window does, 180 s after the given origin."""
    return bool(row["duration_s"] + row.get("starts_s", 20.0) > 180)


def wrong_size(row: dict[str, Any], method: dict[str, Any]) -> bool:
    ratio = method["peak_n"] / row["true_peak_n"]
    return bool(ratio > 1.5 or ratio < 1 / 1.5)


def length_table(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    """Tests for a slide cut off by the window, by what the 300 s window says instead.

    Only cases the slope test lets through. To catch: slides that outlast the window and whose
    peak is out by more than a factor 1.5. False: slides that end inside it.
    """
    longer = method.split()[0] + " 300"
    done = [
        (r, m, r["methods"][longer]) for r, m in _computed(rows, method) if m["downhill_cosine"] > 0
    ]
    inside = np.array([not outlasts(r) for r, _, _ in done])
    cut = np.array([outlasts(r) and wrong_size(r, m) for r, m, _ in done])
    out: dict[str, Any] = {
        "outlast": int(np.sum(~inside)),
        "outlast_and_wrong_by_1.5": int(cut.sum()),
        "end_inside": int(inside.sum()),
    }
    peaks = np.array([b["peak_n"] / a["peak_n"] for _, a, b in done])
    gains = np.array([b["fit"] - a["fit"] for _, a, b in done])
    for name, values, limits in (
        ("peak under 300 s over peak", peaks, (1.1, 1.2, 1.25, 1.3, 1.4)),
        ("fit gained with 300 s", gains, (0.005, 0.01, 0.012, 0.02)),
    ):
        out[name] = {
            f"over {limit:g}": {
                "caught": int(np.sum(cut & (values > limit))),
                "falsely_refused": int(np.sum(inside & (values > limit))),
                "false_refusal_rate": round(float(np.mean(values[inside] > limit)), 4),
            }
            for limit in limits
        }
    return out


def proposed(rows: list[dict[str, Any]], floor: float) -> dict[str, Any]:
    """The settings of the plan of 0.5.0 on every downhill synthetic, by station set."""
    out: dict[str, Any] = {}
    for event in sorted({r["event"] for r in rows}):
        for late in (False, True):
            asked = [r for r in rows if r["event"] == event and outlasts(r) is late]
            old = [(r, m) for r, m in _computed(asked, "spectral 210") if m["prediction"] >= floor]
            passed = [
                (r, m)
                for r, m in old
                if m["downhill_cosine"] > 0
                and r["methods"]["spectral 300"]["peak_n"] <= 1.25 * m["peak_n"]
            ]
            errors = np.array([_error(r, m, "momentum_deg") for r, m in passed])
            out[f"{event}, {'outlasting the window' if late else 'inside the window'}"] = {
                "cases": len(asked),
                "pass_r1_to_r5": len(old),
                "compute": len(passed),
                "median_bearing_error_deg": round(float(np.median(errors)), 1),
                "over_20_deg": int(np.sum(errors > 20)),
                "reversed": int(np.sum(errors >= 135)),
                "peak_outside_a_factor_1.5": sum(wrong_size(r, m) for r, m in passed),
            }
    return out


def quake_table(
    quakes: list[dict[str, Any]], synthetic: list[dict[str, Any]], method: str
) -> dict[str, Any]:
    found = [(r, r["methods"][method]) for r in quakes if r["methods"]]
    best = sorted((m["prediction"] for _, m in found), reverse=True)
    values = np.array([m["prediction"] for _, m in _computed(synthetic, method)])
    return {
        "inverted": len(found),
        "computed": sum(m["computed"] for _, m in found),
        "best_leave_one_out": best[:5],
        "pass_all_but_r3": sum(
            m["fit"] >= 0.2 and m["supporting"] >= 5 and m["peak_to_noise"] >= 5 for _, m in found
        ),
        "synthetics_computed": len(values),
        "synthetics_lost_at_floor": {str(f): int(np.sum(values < f)) for f in FLOORS},
    }


def run_summary(event: str, part: tuple[int, int]) -> None:
    straight, curved, quakes = _read("synthetic"), _read("curved"), _read("quakes")
    timing, drawn = _read("timing"), _read("random")
    weak = [r for r in drawn if r["true_peak_n"] in (1e11, 5e11)]
    strong = [r for r in drawn if r["true_peak_n"] in (2e11, 3e12)]
    downhill = [r for r in straight if r["slope"] > 0]
    methods = [f"{w} {n}" + (" first" if o == 1 else "") for w, n, o in METHODS]
    sets = sorted({r["event"] for r in straight})
    slopes = sorted({(r["slope"], r["slope_at_the_end"]) for r in curved}, reverse=True)
    payload = {
        "what": "Exploratory. Looked at before PREREGISTRATION_v05.md was written; not blind.",
        "script": "scripts/diagnose_lfh_v05.py",
        "provenance": "synthetic forces in recorded noise, except `events`, `candidates`, `quakes`",
        "committed_rows_of_0.4.0": committed_rows(),
        "agreement_with_0.4.0": agreement(straight),
        "uphill_slope_-0.5_as_in_0.4.0": {
            m: method_table([r for r in straight if r["slope"] == -0.5], m) for m in methods
        },
        "downhill_slopes_0.5_and_0.25": {m: method_table(downhill, m) for m in methods},
        "equal_cases": {
            "downhill": equal_cases(downhill),
            "uphill": equal_cases([r for r in straight if r["slope"] < 0]),
            "curved": equal_cases(curved),
            "random, strong": equal_cases(strong),
            "random, weak": equal_cases(weak),
        },
        "random_directions_and_starts": {
            f"{name}: {force}": {m: method_table(some, m) for m in methods}
            for name, force, some in (
                ("strong", "2e11 N near field, 3e12 N far", strong),
                ("weak", "1e11 N near field, 5e11 N far", weak),
            )
        },
        "downhill_by_stations": {
            e: {m: method_table([r for r in downhill if r["event"] == e], m) for m in SHOWN}
            for e in sets
        },
        "curved_slopes": {
            f"{a} to {b}": {
                m: method_table([r for r in curved if r["slope_at_the_end"] == b], m) for m in SHOWN
            }
            for a, b in slopes
        },
        "timing_slope_0.5": {
            f"{d:.0f} s from {b:+.0f} s": {
                m: method_table(
                    [r for r in timing if (r["duration_s"], r["starts_s"]) == (d, b)], m
                )
                for m in SHOWN
            }
            for d, b in TIMINGS
        },
        "tests_for_an_undecided_direction": {
            "downhill": {m: check_table(downhill, m) for m in SHOWN},
            "curved": {m: check_table(curved, m) for m in SHOWN},
            "timing": {m: check_table(timing, m) for m in SHOWN},
            "random": {m: check_table(drawn, m) for m in SHOWN},
        },
        "tests_for_a_slide_that_outlasts_the_window": {
            m: length_table([*downhill, *curved, *timing], m) for m in ("flat 210", "spectral 210")
        },
        "proposed_for_0.5.0": proposed([*downhill, *curved, *timing], 0.3),
        "earthquakes": {m: quake_table(quakes, [*downhill, *curved], m) for m in methods},
        "events": {
            r["key"]: {m: r["methods"][m] for m in SHOWN} for r in _read("events") if r["methods"]
        },
        "candidates_for_taan_fiord": _read("candidates"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1)
    # One line per innermost object keeps the file readable and its diffs short.
    text = re.sub(r"\{[^{}]*\}", lambda m: " ".join(m.group(0).split()), text)
    text = re.sub(r"\[[^\[\]{}]*\]", lambda m: " ".join(m.group(0).split()), text)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"{OUT}: {OUT.stat().st_size / 1e3:.0f} kB")


PARTS = {
    "candidates": run_taan,
    "synthetic": run_synthetic,
    "curved": run_curved,
    "timing": run_timing,
    "random": run_random,
    "quakes": run_quakes,
    "events": run_events,
    "summary": run_summary,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("event", nargs="?", default="")
    parser.add_argument("--part", dest="share", default="0/1", help="i/n: every n-th window")
    args = parser.parse_args()
    index, count = (int(x) for x in args.share.split("/"))
    PARTS[args.part](args.event, (index, count))


if __name__ == "__main__":
    main()
