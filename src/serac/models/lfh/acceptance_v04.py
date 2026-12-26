"""The pre-seal rules of config 0.4.0, as code (F1-F13 of `reports/m2/PREREGISTRATION_v04.md`).

`acceptance.py` runs the windows and keeps the rules of 0.3.0. This module holds the synthetic
forces 0.4.0 is tried on and its own rules, whose limits are written here once and are not
arguments. A rule that finds nothing to measure is broken: none of them can hold on no evidence.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

from serac.models.lfh.acceptance import (
    HOUR,
    Rule,
    WindowOutcome,
    bearing_difference,
    pre_origins,
    recovered_peak,
    upper_bound_95,
    within_factor,
)
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.mass import seismic_impulse_estimate
from serac.models.lfh.pipeline import Screening
from serac.models.lfh.trajectory import runout_azimuth, runout_bearing_of

NEAR = ("bingham-canyon-2013-1", "taan-fiord-2015", "lamplugh-glacier-2016")
CHAMOLI = "chamoli-2021"
VIRTUAL = "virtual-39n-104w-2012"
FAR = (CHAMOLI, VIRTUAL)
#: A point in Colorado where no landslide is claimed, and the stations around it. Chosen for the
#: distances whose Green's functions are already cached, before any of their data were fetched.
VIRTUAL_LATITUDE, VIRTUAL_LONGITUDE = 39.0, -104.0
VIRTUAL_ORIGIN_UTC = datetime(2012, 2, 8, 6, 0, tzinfo=UTC)
#: Listed by azimuth.
VIRTUAL_STATIONS = (
    "US.AGMN", "TA.J32A", "TA.K39A", "US.JFWS", "TA.O35A", "TA.U35A",
    "TA.Y40A", "IU.HKT", "II.PFO", "US.TPNV", "US.HWUT", "US.EGMT",
)  # fmt: skip
#: The truth there arrives early at every other station by azimuth and late at the rest. PREM's
#: own path error, which the kernels cannot know. A choice, not a measurement.
VIRTUAL_DELAY_S_PER_DEG = 0.5
QUAKES = {"lamplugh-glacier-2016": 134, "bingham-canyon-2013-1": 57}

SHAPES = ("sine", "asym", "double")
DURATIONS_S = (30.0, 60.0, 90.0, 120.0, 150.0)
NEAR_FORCES_N = (5e10, 2e11)
FAR_FORCES_N = (5e11, 1e12, 3e12)
#: Direction in which the force points, by synthetic window number.
FORCE_AZIMUTHS_DEG = (15.0, 135.0, 255.0)
N_SYNTHETIC_WINDOWS = 10

# Section 5 of the plan. Not tunable.
F1_MAX_MISSED = 0.01
F2_RATIO, F2_MIN_INVERTED, F2_FORCE_N = (0.85, 1.15), 15, 2e11
F3_MIN_COMPUTED, FACTOR = 10, 1.5
F4_MIN_COMPUTED, F4_FORCE_N = 10, 3e12
F5_MIN_COMPUTED, F5_MEDIAN_DEG, F5_WIDE_DEG, F5_SHARE = 10, 20.0, 45.0, 0.90
F6_MIN_COMPUTED, F6_RATIO = 10, (0.67, 1.5)
F7_MIN_INDEPENDENT, F7_MAX_RATE = 200, 0.002
F7_PRE = dict.fromkeys(NEAR, 40) | {CHAMOLI: 20}
F10_PEAK_N, F10_BEARING_DEG, F10_TOLERANCE_DEG = 2e11, 96.0, 20.0
F11_MASS_FACTOR, F11_ESTIMATOR_FACTOR = 2.0, 3.0
#: Centres of the published mass intervals, kg.
PUBLISHED_MASS_KG = {
    "bingham-canyon-2013-1": 7.0e10,
    "taan-fiord-2015": 1.25e11,
    "lamplugh-glacier-2016": 1.375e11,
}
F12_RATIO = (0.67, 1.5)

#: Trial origins this far apart share no sample: 7,260 s before one and 840 s after it.
INDEPENDENT_S = 8100.0
#: The exploration used the first 33 h of each week; the first later record starts after them.
HELD_OUT_AFTER_H = 36.0
#: The exploration's last record before Chamoli ends before the one of trial 20 of 40 starts.
CHAMOLI_FIRST_HELD_OUT = 20


def virtual_delay_sign(station_key: str) -> int:
    """-1 early, +1 late: alternating along `VIRTUAL_STATIONS`, so round the compass."""
    return 1 if VIRTUAL_STATIONS.index(station_key) % 2 else -1


# --- held-out windows and synthetic forces ----------------------------------------------------


def held_out_week(event: str, origin: datetime, step_s: float) -> list[datetime]:
    """Trial origins in the week before `origin`, without the hours the exploration used."""
    skip = 0.0 if event == VIRTUAL else HELD_OUT_AFTER_H
    first = origin - timedelta(days=7, hours=6) + timedelta(hours=skip)
    n = int(((7 * 24.0 - skip) * HOUR) // step_s) + 1
    return [first + timedelta(seconds=step_s * k) for k in range(n)]


def held_out_pre(event: str, origin: datetime) -> list[datetime]:
    return pre_origins(origin)[CHAMOLI_FIRST_HELD_OUT if event == CHAMOLI else 0 :]


def synthetic_origins(event: str, origin: datetime) -> list[datetime]:
    """Ten held-out windows, evenly spread, that carry the synthetic forces."""
    if event == VIRTUAL:
        return held_out_week(event, origin, 16 * HOUR)[:N_SYNTHETIC_WINDOWS]
    trials = held_out_pre(event, origin)
    return trials[:: len(trials) // N_SYNTHETIC_WINDOWS][:N_SYNTHETIC_WINDOWS]


def shaped_force(
    kind: str, duration_s: float, peak_n: float, azimuth_deg: float, config: LfhConfig
) -> np.ndarray:
    """SYNTHETIC. A force that starts 20 s after origin and sums to zero.

    `sine` is one push and an equal brake; `asym` a strong push over a third of the time and a
    weak brake over the rest; `double` two pushes, each with its brake.
    """
    t = np.arange(config.n_source_samples) * config.dt_s - config.source_lead_s - 20.0
    x = t / duration_s
    on = (x >= 0) & (x <= 1)
    if kind == "sine":
        shape = np.sin(2 * np.pi * x)
    elif kind == "asym":
        push = 1.0 / 3.0
        shape = np.where(
            x < push,
            np.sin(np.pi * x / push),
            -0.5 * np.sin(np.pi * (x - push) / (1.0 - push)),
        )
    elif kind == "double":
        shape = np.sin(2 * np.pi * x) * np.sin(np.pi * x)
        shape = shape + 0.6 * np.where(x > 0.5, np.sin(4 * np.pi * x), 0.0)
        shape = shape - np.where(on, shape, 0.0).sum() * np.sin(np.pi * x) ** 2 / float(
            np.sum(np.where(on, np.sin(np.pi * x) ** 2, 0.0))
        )
    else:
        raise ValueError(f"unknown shape {kind!r}; known: {SHAPES}")
    shape = np.where(on, shape, 0.0)
    azimuth = math.radians(azimuth_deg)
    force = np.vstack([-0.5 * shape, math.cos(azimuth) * shape, math.sin(azimuth) * shape])
    return np.asarray(force * peak_n / float(np.linalg.norm(force, axis=0).max()))


def score_synthetic(
    outcome: WindowOutcome, result: Screening, force: np.ndarray, config: LfhConfig
) -> dict[str, Any]:
    """What came back of a known force. The mass is estimator B's, over the true force's own."""
    true_peak = float(np.linalg.norm(force, axis=0).max())
    row: dict[str, Any] = {"provenance": "synthetic", "true_peak_n": true_peak, **outcome.as_dict()}
    recovered = recovered_peak(result)
    if recovered is None or result.final is None:
        return row
    found = result.final.forces

    def mass(forces: np.ndarray) -> float:
        return seismic_impulse_estimate(
            forces, dt=config.dt_s, config=config.mass, half_rise=config.repair is not None
        ).mass_kg_p50

    truth = runout_bearing_of(force, config)
    return row | {
        "peak_over_truth": round(recovered / true_peak, 4),
        "axis_bearing_error_deg": round(
            bearing_difference(runout_bearing_of(found, config), truth), 1
        ),
        "displacement_bearing_error_deg": round(
            bearing_difference(
                runout_azimuth(found, dt=config.dt_s), runout_azimuth(force, dt=config.dt_s)
            ),
            1,
        ),
        "seismic_mass_over_truth": round(mass(found) / mass(force), 4),
    }


# --- the rules --------------------------------------------------------------------------------

Row = Mapping[str, Any]


def _choose(
    rows: Sequence[Row], *, durations: tuple[float, ...], computed: bool | None = None
) -> list[Row]:
    return [
        r
        for r in rows
        if r["duration_s"] in durations and (computed is None or bool(r["computed"]) == computed)
    ]


def _peaks(rows: Sequence[Row], force_n: float | None = None) -> list[float]:
    return [
        float(r["peak_over_truth"])
        for r in rows
        if "peak_over_truth" in r and (force_n is None or r["true_peak_n"] == force_n)
    ]


def _short(event: str) -> str:
    return event.split("-")[0]


def rule_f1(missed: Mapping[str, float]) -> Rule:
    """`missed`: the largest share of noise-free data power missed at each geometry."""
    return Rule(
        "F1 whole kernels",
        set(missed) == {*NEAR, *FAR} and all(v < F1_MAX_MISSED for v in missed.values()),
        "largest share of noise-free data power the true force misses (below 1 %): "
        + ", ".join(f"{_short(k)} {v:.2g}" for k, v in missed.items()),
    )


def rule_f2(synthetic: Mapping[str, Sequence[Row]]) -> Rule:
    holds, parts = True, []
    for event in NEAR:
        for duration in DURATIONS_S:
            peaks = _peaks(_choose(synthetic[event], durations=(duration,)), F2_FORCE_N)
            median = float(np.median(peaks)) if peaks else math.nan
            low = 0.0 if duration == 30.0 else F2_RATIO[0]
            good = len(peaks) >= F2_MIN_INVERTED and low <= median <= F2_RATIO[1]
            holds = holds and good
            parts.append(
                f"{_short(event)} {duration:.0f} s {median:.2f} of {len(peaks)}"
                + ("" if good else " (out)")
            )
    return Rule(
        "F2 near-field force",
        holds,
        f"median recovered/true peak at 2e11 N, {F2_RATIO[0]}-{F2_RATIO[1]} from 60 s and at most "
        f"{F2_RATIO[1]} at 30 s, over at least {F2_MIN_INVERTED} inversions: " + ", ".join(parts),
    )


def _outside(rows: Sequence[Row], both_sides: tuple[float, ...]) -> list[float]:
    """Computed peaks more than the factor too high, or too low for a duration in `both_sides`."""
    out = []
    for row in _choose(rows, durations=DURATIONS_S, computed=True):
        ratio = float(row["peak_over_truth"])
        if row["duration_s"] in both_sides:
            wrong = not within_factor(ratio, 1.0, FACTOR)
        else:
            wrong = ratio > FACTOR
        if wrong:
            out.append(ratio)
    return out


def rule_f3(synthetic: Mapping[str, Sequence[Row]]) -> Rule:
    holds, parts = True, []
    for event in NEAR:
        rows = _choose(synthetic[event], durations=DURATIONS_S[1:], computed=True)
        n = len(_peaks(rows, F2_FORCE_N))
        wrong = _outside(synthetic[event], DURATIONS_S[1:])
        holds = holds and n >= F3_MIN_COMPUTED and not wrong
        parts.append(f"{_short(event)} {n} compute, {len(wrong)} outside")
    return Rule(
        "F3 near-field reach",
        holds,
        f"at 2e11 N and 60-150 s at least {F3_MIN_COMPUTED} must compute, and none that computes "
        f"may be outside a factor {FACTOR:g}: " + "; ".join(parts),
    )


def rule_f4(synthetic: Mapping[str, Sequence[Row]]) -> Rule:
    holds, parts = True, []
    for event in FAR:
        counts = [
            len(_peaks(_choose(synthetic[event], durations=(d,), computed=True), F4_FORCE_N))
            for d in DURATIONS_S[2:]
        ]
        wrong = _outside(synthetic[event], DURATIONS_S[2:])
        holds = holds and min(counts) >= F4_MIN_COMPUTED and not wrong
        parts.append(
            f"{_short(event)} {'/'.join(map(str, counts))} compute at 90/120/150 s, "
            f"{len(wrong)} outside"
            + (f" (furthest {max(wrong, key=lambda r: abs(math.log(r))):.2f})" if wrong else "")
        )
    return Rule(
        "F4 far-range force",
        holds,
        f"at 3e12 N at least {F4_MIN_COMPUTED} of 30 must compute at each length, and none that "
        f"computes at any force may be outside a factor {FACTOR:g}: " + "; ".join(parts),
    )


def rule_f5(synthetic: Mapping[str, Sequence[Row]]) -> Rule:
    holds, parts = True, []
    for event in (*NEAR, *FAR):
        errors = [
            float(r["axis_bearing_error_deg"])
            for r in _choose(synthetic[event], durations=DURATIONS_S[1:], computed=True)
        ]
        median = float(np.median(errors)) if errors else math.nan
        share = float(np.mean([e <= F5_WIDE_DEG for e in errors])) if errors else math.nan
        good = len(errors) >= F5_MIN_COMPUTED and median <= F5_MEDIAN_DEG and share >= F5_SHARE
        holds = holds and good
        parts.append(
            f"{_short(event)} {median:.0f} deg, {share:.0%} within 45 of {len(errors)}"
            + ("" if good else " (out)")
        )
    return Rule(
        "F5 runout bearing",
        holds,
        f"computed forces of 60-150 s, at least {F5_MIN_COMPUTED}: median error at most "
        f"{F5_MEDIAN_DEG:.0f} deg and {F5_SHARE:.0%} within {F5_WIDE_DEG:.0f}: " + ", ".join(parts),
    )


def rule_f6(synthetic: Mapping[str, Sequence[Row]]) -> Rule:
    holds, parts = True, []
    for event in (*NEAR, *FAR):
        ratios = [
            float(r["seismic_mass_over_truth"])
            for r in _choose(synthetic[event], durations=DURATIONS_S[2:], computed=True)
        ]
        median = float(np.median(ratios)) if ratios else math.nan
        good = len(ratios) >= F6_MIN_COMPUTED and F6_RATIO[0] <= median <= F6_RATIO[1]
        holds = holds and good
        parts.append(f"{_short(event)} {median:.2f} of {len(ratios)}" + ("" if good else " (out)"))
    return Rule(
        "F6 mass on synthetics",
        holds,
        f"median impulse mass over the mass from the true force, 90-150 s, at least "
        f"{F6_MIN_COMPUTED} computed, {F6_RATIO[0]}-{F6_RATIO[1]}: " + ", ".join(parts),
    )


def rule_f7(
    independent: Sequence[Row], dense: Sequence[Row], pre: Mapping[str, Sequence[Row]]
) -> Rule:
    def count(rows: Sequence[Row]) -> tuple[int, int]:
        usable = [r for r in rows if r["usable"]]
        return sum(bool(r["computed"]) for r in usable), len(usable)

    alone, n_alone = count(independent)
    many, n_many = count(dense)
    before = {k: sum(bool(r["computed"]) for r in rows) for k, rows in pre.items()}
    return Rule(
        "F7 pre-event noise",
        n_alone >= F7_MIN_INDEPENDENT
        and alone == 0
        and many <= F7_MAX_RATE * n_many
        and {k: len(v) for k, v in pre.items()} == F7_PRE
        and not any(before.values()),
        f"{alone} of {n_alone} windows that share no sample compute (none of at least "
        f"{F7_MIN_INDEPENDENT}; 95 % bound {upper_bound_95(alone, n_alone):.1%}); {many} of "
        f"{n_many} overlapping ones (at most {F7_MAX_RATE:.1%}); before the multiband sets "
        + ", ".join(f"{_short(k)} {v} of {len(pre[k])}" for k, v in before.items()),
    )


def rule_f8(quakes: Mapping[str, Sequence[Row]], chamoli: str | None) -> Rule:
    counts = {k: sum(bool(r["computed"]) for r in rows) for k, rows in quakes.items()}
    return Rule(
        "F8 earthquakes",
        not any(counts.values())
        and {k: len(v) for k, v in quakes.items()} == QUAKES
        and chamoli == "failed",
        ", ".join(f"{_short(k)} {v} of {len(quakes[k])} compute" for k, v in counts.items())
        + f" (none may); the Chamoli event window: {chamoli or 'not run'} (must be failed)",
    )


def rule_f9(status: Mapping[str, str]) -> Rule:
    return Rule(
        "F9 reproductions",
        set(status) == set(NEAR) and all(v == "computed" for v in status.values()),
        ", ".join(f"{_short(k)}: {v}" for k, v in status.items()),
    )


def rule_f10(peak_n: float | None, bearing_deg: float | None) -> Rule:
    if peak_n is None or bearing_deg is None:
        return Rule("F10 Taan Fiord", False, "Taan Fiord did not compute")
    off = bearing_difference(bearing_deg, F10_BEARING_DEG)
    return Rule(
        "F10 Taan Fiord",
        within_factor(peak_n, F10_PEAK_N, FACTOR) and off <= F10_TOLERANCE_DEG,
        f"median peak force {peak_n:.3g} N against 2e11 (factor {FACTOR:g}); median runout "
        f"bearing {bearing_deg % 360:.0f} deg against {F10_BEARING_DEG:.0f} ({off:.0f} off, at "
        f"most {F10_TOLERANCE_DEG:.0f})",
    )


def rule_f11(masses: Mapping[str, tuple[float, float, float] | None]) -> Rule:
    """`masses`: published median, estimator A's median and estimator B's, per event."""
    holds, parts = set(masses) == set(NEAR), []
    for event, found in masses.items():
        if found is None:
            holds = False
            parts.append(f"{_short(event)} not computed")
            continue
        both, a, b = found
        good = within_factor(both, PUBLISHED_MASS_KG[event], F11_MASS_FACTOR) and within_factor(
            a, b, F11_ESTIMATOR_FACTOR
        )
        holds = holds and good
        parts.append(
            f"{_short(event)} {both:.3g} kg, {both / PUBLISHED_MASS_KG[event]:.2f} of published, "
            f"A/B {a / b:.2f}" + ("" if good else " (out)")
        )
    return Rule(
        "F11 mass on events",
        holds,
        f"median within a factor {F11_MASS_FACTOR:g} of the published centre and the two "
        f"estimators within a factor {F11_ESTIMATOR_FACTOR:g}: " + "; ".join(parts),
    )


def rule_f12(ratios: Mapping[str, float | None]) -> Rule:
    return Rule(
        "F12 station sets",
        set(ratios) == set(NEAR)
        and all(r is not None and F12_RATIO[0] <= r <= F12_RATIO[1] for r in ratios.values()),
        f"median peak force, LH-only over multiband ({F12_RATIO[0]}-{F12_RATIO[1]}): "
        + ", ".join(
            f"{_short(k)} {'not computed' if r is None else f'{r:.2f}'}" for k, r in ratios.items()
        ),
    )


def rule_f13(n_reports: int, with_shl: Sequence[str], without_fit: Sequence[str]) -> Rule:
    return Rule(
        "F13 stations and fit",
        n_reports == 7 and not with_shl and not without_fit,
        f"{n_reports} event reports (7 expected); IN.SHL used in {len(with_shl)}; the fit on "
        f"every channel before the gate is missing from {len(without_fit)} that were inverted",
    )
