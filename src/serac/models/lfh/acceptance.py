"""The pre-seal rules of config 0.3.0, as code (P1-P6 of `PREREGISTRATION_v03.md` section 8.1).

Two halves. The first runs windows that hold no landslide, or a synthetic one, through exactly
the decision an event gets (`pipeline.screen`). The second is pure: it takes the recorded
outcomes and says which rule holds. The limits are written here once and are not arguments, so
a run cannot be scored against a softer rule than the one that was committed.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from typing import Any

import numpy as np

from serac.models.lfh.config import LfhConfig
from serac.models.lfh.gsf import GreensCache, NodeSystems
from serac.models.lfh.inversion import predict
from serac.models.lfh.pipeline import Screening, screen
from serac.models.lfh.support import peak_of
from serac.models.lfh.waveforms import (
    StationChannel,
    _window_and_noise,
    geometry_of,
    prepare_channels,
    refusal_reason,
)

TESTS = ("R1", "R2", "R3", "R4", "R5")

# Section 8.1. Not tunable.
P1_MIN_USABLE, P1_MAX_RATE, P1_PRE_WINDOWS = 1500, 0.002, 40
P2_MIN_BINGHAM = 40
P4_PEAK_N, P4_PEAK_FACTOR, P4_BEARING_DEG, P4_BEARING_TOLERANCE_DEG = 2e11, 1.5, 96.0, 20.0
P5_NEAR_FORCES_N, P5_NEAR_RATIO = (2e11, 5e10), (0.85, 1.15)
P5_FAR_FORCES_N, P5_FAR_FACTOR = (5e11, 1e12, 3e12), 1.5
P6_RATIO = (0.67, 1.5)

HOUR = 3600.0


@dataclass(frozen=True)
class WindowOutcome:
    """One window's result. `passed` lists the tests that held; None means never evaluated."""

    trial_origin_utc: str
    usable: bool
    n_prepared_stations: int
    n_kept_stations: int
    kept_gap_deg: float | None
    passed: list[str]
    computed: bool
    variance_reduction: float | None = None
    equal_weight_variance_reduction: float | None = None
    prediction_variance_reduction: float | None = None
    n_supporting: int | None = None
    supporting_gap_deg: float | None = None
    peak_force_n: float | None = None
    peak_to_noise: float | None = None

    @property
    def inverted(self) -> bool:
        return self.variance_reduction is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            k: round(v, 4) if isinstance(v, float) and abs(v) < 1e6 else v
            for k, v in asdict(self).items()
            if v is not None
        }


def week_origins(origin: datetime) -> list[datetime]:
    """Trial origins every 900 s through the 7 days ending 6 h before the event."""
    last = origin - timedelta(hours=6)
    return [last - timedelta(seconds=900.0 * k) for k in range(7 * 24 * 4)]


def pre_origins(origin: datetime, n: int = P1_PRE_WINDOWS) -> list[datetime]:
    """`n` trial origins evenly spaced from 8 h to 1 h before the event, to the second."""
    return [origin - timedelta(seconds=round(8 * HOUR - 7 * HOUR * k / (n - 1))) for k in range(n)]


def prepare_window(
    stream: Any,
    inventory: Any,
    *,
    trial_origin: datetime,
    source_lat: float,
    source_lon: float,
    config: LfhConfig,
) -> list[StationChannel]:
    """Cut the event-length record around a trial origin and prepare it as an event's is."""
    from obspy import UTCDateTime

    assert config.noise is not None
    when = UTCDateTime(trial_origin.timestamp())
    cut = stream.slice(when - config.noise.record_before_s, when + config.noise.record_after_s)
    channels, _ = prepare_channels(
        cut,
        inventory,
        origin_utc=trial_origin,
        source_lat=source_lat,
        source_lon=source_lon,
        config=config,
    )
    return channels


def outcome_of(result: Screening, trial_origin: datetime, config: LfhConfig) -> WindowOutcome:
    before = geometry_of(result.pre_gate) if result.pre_gate else None
    support = result.support
    return WindowOutcome(
        trial_origin_utc=trial_origin.isoformat(),
        # Usable: the records alone could have supported a location, had there been a signal.
        usable=before is not None and refusal_reason(before, config) is None,
        n_prepared_stations=before.n_stations if before else 0,
        n_kept_stations=result.geometry.n_stations if result.geometry else 0,
        kept_gap_deg=result.geometry.azimuthal_gap_deg if result.geometry else None,
        passed=[test.name.split()[0] for test in result.tests if test.passed],
        computed=result.refusal is None,
        variance_reduction=support.variance_reduction if support else None,
        equal_weight_variance_reduction=(
            support.equal_weight_variance_reduction if support else None
        ),
        prediction_variance_reduction=support.prediction_variance_reduction if support else None,
        n_supporting=len(support.supporting_stations) if support else None,
        supporting_gap_deg=support.supporting_gap_deg if support else None,
        peak_force_n=support.peak_force_n if support else None,
        peak_to_noise=support.peak_to_noise if support else None,
    )


def run_window(
    channels: list[StationChannel],
    *,
    trial_origin: datetime,
    source_lat: float,
    source_lon: float,
    config: LfhConfig,
    cache: GreensCache,
    systems: NodeSystems,
) -> tuple[WindowOutcome, Screening]:
    result = screen(
        channels,
        source_lat=source_lat,
        source_lon=source_lon,
        config=config,
        cache=cache,
        systems=systems,
        diagnostics=False,
    )
    return outcome_of(result, trial_origin, config), result


def synthetic_force(peak_n: float, config: LfhConfig) -> np.ndarray:
    """SYNTHETIC. One 90 s cycle starting 20 s after origin, mostly horizontal."""
    t = np.arange(config.n_source_samples) * config.dt_s - config.source_lead_s - 20.0
    shape = np.where((t >= 0) & (t <= 90.0), np.sin(2 * np.pi * t / 90.0), 0.0)
    force = np.vstack([-0.5 * shape, 0.3 * shape, 1.0 * shape])
    return np.asarray(force * peak_n / float(np.linalg.norm(force, axis=0).max()))


def add_synthetic(
    channel: StationChannel, kernel: np.ndarray, force: np.ndarray, config: LfhConfig
) -> StationChannel:
    """SYNTHETIC signal in recorded noise: added before the band-pass, then measured again.

    `kernel` is the `(3, L)` unfiltered response of this channel, in whichever Earth model the
    truth is meant to live in.
    """
    from obspy import Trace, UTCDateTime

    assert channel.record is not None
    record = channel.record.copy()
    tail = record.size - channel.window_index
    record[channel.window_index :] += predict(
        kernel, force, n_time=tail, shift=config.unfiltered_shift_samples, dt=config.dt_s
    )
    trace = Trace(record)
    trace.stats.sampling_rate = 1.0 / config.dt_s
    trace.stats.starttime = UTCDateTime(0)
    start = datetime.fromisoformat("1970-01-01T00:00:00+00:00") + timedelta(
        seconds=channel.window_index * config.dt_s
    )
    measured = _window_and_noise(trace, start, config)
    if isinstance(measured, str):  # pragma: no cover - the record was measurable before
        raise ValueError(measured)
    window = measured.pop("window")
    broadband = measured["record"][channel.window_index :][: channel.data.size]
    return replace(channel, data=window, broadband=broadband.copy(), **measured)


def recovered_peak(result: Screening) -> float | None:
    return peak_of(result.final.forces) if result.final is not None else None


# --- the rules --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    name: str
    holds: bool
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {"rule": self.name, "holds": self.holds, "detail": self.detail}


def upper_bound_95(k: int, n: int) -> float:
    """One-sided 95 % Clopper-Pearson bound. Overlapping windows are not independent."""
    from scipy.stats import beta

    return 1.0 if n == 0 or k >= n else float(beta.ppf(0.95, k + 1, n - k))


def tally(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Counts per test. R2-R5 are counted over the windows that reached an inversion."""
    kept = [r for r in rows if r["usable"]]
    inverted = [r for r in kept if "variance_reduction" in r]
    computed = sum(bool(r["computed"]) for r in kept)
    return {
        "usable": len(kept),
        "inverted": len(inverted),
        "computed": computed,
        "computed_rate_upper_95": upper_bound_95(computed, len(kept)),
        "passes": {
            test: sum(test in r["passed"] for r in (kept if test == "R1" else inverted))
            for test in TESTS
        },
        "highest_prediction_variance_reduction": max(
            (r["prediction_variance_reduction"] for r in inverted), default=None
        ),
    }


def rule_p1(week: Sequence[dict[str, Any]], pre: dict[str, Sequence[dict[str, Any]]]) -> Rule:
    counts = tally(week)
    usable, computed = counts["usable"], counts["computed"]
    before = {name: sum(bool(r["computed"]) for r in rows) for name, rows in pre.items()}
    holds = (
        usable >= P1_MIN_USABLE
        and computed <= P1_MAX_RATE * usable
        and len(pre) == 4
        and all(len(rows) == P1_PRE_WINDOWS for rows in pre.values())
        and not any(before.values())
    )
    return Rule(
        "P1 pre-event noise",
        holds,
        f"{computed} of {usable} usable week-long windows compute (at most "
        f"{P1_MAX_RATE:.1%} of at least {P1_MIN_USABLE}); before the multiband sets "
        + ", ".join(f"{k}: {v} of {len(pre[k])}" for k, v in sorted(before.items())),
    )


def rule_p2(
    lamplugh: Sequence[dict[str, Any]], bingham: Sequence[dict[str, Any]], chamoli_refused: bool
) -> Rule:
    counts = [sum(bool(r["computed"]) for r in rows) for rows in (lamplugh, bingham)]
    return Rule(
        "P2 earthquakes",
        not any(counts)
        and len(lamplugh) >= 134
        and len(bingham) >= P2_MIN_BINGHAM
        and chamoli_refused,
        f"Lamplugh {counts[0]} of {len(lamplugh)} compute, Bingham Canyon {counts[1]} of "
        f"{len(bingham)}; the Chamoli event window "
        f"{'refuses' if chamoli_refused else 'COMPUTES'}",
    )


def rule_p3(status: dict[str, str]) -> Rule:
    return Rule(
        "P3 reproductions",
        len(status) == 3 and all(s == "computed" for s in status.values()),
        ", ".join(f"{k}: {v}" for k, v in sorted(status.items())),
    )


def within_factor(value: float, reference: float, factor: float) -> bool:
    return value > 0 and abs(math.log(value / reference)) <= math.log(factor) * (1 + 1e-12)


def bearing_difference(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def rule_p4(peak_n: float | None, runout_bearing_deg: float | None) -> Rule:
    if peak_n is None or runout_bearing_deg is None:
        return Rule("P4 Taan Fiord", False, "Taan Fiord did not compute")
    off = bearing_difference(runout_bearing_deg, P4_BEARING_DEG)
    return Rule(
        "P4 Taan Fiord",
        within_factor(peak_n, P4_PEAK_N, P4_PEAK_FACTOR) and off <= P4_BEARING_TOLERANCE_DEG,
        f"median peak force {peak_n:.3g} N against {P4_PEAK_N:.0e} (factor "
        f"{P4_PEAK_FACTOR:g}); median runout bearing {runout_bearing_deg % 360:.0f} deg against "
        f"{P4_BEARING_DEG:.0f} ({off:.0f} deg off, at most {P4_BEARING_TOLERANCE_DEG:.0f})",
    )


def rule_p5(
    near: dict[tuple[str, float], Sequence[float]], far_computed: Sequence[float], n_far: int
) -> Rule:
    """`near` maps (station set, true peak) to peak/truth of every realisation inverted."""
    medians = {key: float(np.median(v)) if len(v) else None for key, v in near.items()}
    near_ok = all(
        m is not None and P5_NEAR_RATIO[0] <= m <= P5_NEAR_RATIO[1] for m in medians.values()
    )
    far_ok = all(within_factor(r, 1.0, P5_FAR_FACTOR) for r in far_computed)
    listed = ", ".join(
        f"{event} {force:.0e} N: {'none inverted' if m is None else f'{m:.2f}'}"
        for (event, force), m in sorted(medians.items())
    )
    worst = max(far_computed, key=lambda r: abs(math.log(r)), default=None)
    return Rule(
        "P5 synthetics",
        near_ok and far_ok and len(near) == 6 and n_far > 0,
        f"median recovered/true peak {listed} (0.85-1.15); at the Chamoli geometry "
        f"{len(far_computed)} of {n_far} compute"
        + ("" if worst is None else f", furthest from truth {worst:.2f}")
        + f" (factor {P5_FAR_FACTOR:g})",
    )


def rule_p6(ratios: dict[str, float | None]) -> Rule:
    return Rule(
        "P6 station sets",
        len(ratios) == 3
        and all(r is not None and P6_RATIO[0] <= r <= P6_RATIO[1] for r in ratios.values()),
        "median peak force, LH-only over multiband: "
        + ", ".join(
            f"{k} {'not computed' if r is None else f'{r:.2f}'}" for k, r in sorted(ratios.items())
        ),
    )
