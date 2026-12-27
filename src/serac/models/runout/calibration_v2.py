"""The calibration report of the v2 forecast: numbers, and no verdicts.

`build` scores the forecast path that is shipped, `EnsembleForecaster` with its defaults, against
members it did not use. `serac.validation.runout_v2` recomputes every number here from the tables
with code of its own and does the judging. Nothing in the file says whether anything passed.

Misses are counted against the bounds **before** the allowances. The members that play the truth are
60 m runs on the same bed, and the allowances are there for the difference to 30 m and to another
bed, so counting after them would hide a bound that is wrong.

`reports/runout_v2/PREREGISTRATION.md`, sections 3.5 and 4, and amendments 2, 4, 5, 6 and 10.
"""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.domain.forecast import CascadeForecast
from serac.models.runout.calibration_page import RENDERED_FILENAME, render
from serac.models.runout.design_v2 import REGIME_SPLIT_MU
from serac.models.runout.ensemble_forecast import (
    CALIBRATION_FILENAME,
    SECOND_BLOCK,
    VERIFICATION_BLOCK,
    ArrivalObservation,
    EnsembleForecast,
    EnsembleForecaster,
)
from serac.models.runout.library import (
    MAIN_BLOCK,
    RUNOUT_DEPTH_M,
    Library,
    MemberTable,
    Status,
    load_block,
)
from serac.models.runout.orderstats import (
    arrival_region,
    clopper_pearson,
    miss_limit,
    miss_region,
    order_bounds,
)

BOOL = NDArray[np.bool_]

REFERENCE_FILENAME = "reference_forecast.json"
NO_ENTRAINMENT_BLOCK = "no_entrainment"
FOLDS = 8
TWIN_VOLUME_HALF_WIDTH = math.log(1.5)
TWIN_ARRIVAL_HALF_WIDTH = 0.13
"""Half the log width of the recorded Rasuwagadhi window."""

REFERENCE_ORIGIN = datetime(2026, 1, 1, tzinfo=UTC)
"""Of no event. The reference forecast exists to be rebuilt byte for byte."""


def reference_forecast(forecaster: EnsembleForecaster) -> CascadeForecast:
    """The forecast `validate-runout` rebuilds from disk: `predict` with every default."""
    return forecaster.predict(
        forecast_id="reference", origin_time_utc=REFERENCE_ORIGIN, issued_utc=REFERENCE_ORIGIN
    )


def twin_errors(fresh: MemberTable, i: int) -> tuple[float, float]:
    """The seeded log errors of a pretend observation of volume and of the first arrival."""
    seed, index = int(fresh.seed[i]), int(fresh.index[i])
    rng = np.random.default_rng(np.random.SeedSequence([seed, index, 1]))
    volume, arrival = rng.uniform(-1.0, 1.0, size=2)
    return float(volume) * TWIN_VOLUME_HALF_WIDTH, float(arrival) * TWIN_ARRIVAL_HALF_WIDTH


def build(directory: Path, *, allow_superseded: bool = False) -> dict[str, Any]:
    """Every number of section 3.5 for the library in `directory`."""
    # without the report: it is what this writes, and an older one may be about other tables
    forecaster = EnsembleForecaster(Library.load(directory), allow_superseded=allow_superseded)
    manifest = forecaster.library.manifest
    fresh = load_block(directory, manifest, VERIFICATION_BLOCK)
    default = _forecast(forecaster)
    return {
        "provenance": str(manifest.provenance),
        "solver_version": manifest.solver_version,
        "solver_source_sha256": manifest.solver_source_sha256,
        "library_sha256": manifest.blocks[MAIN_BLOCK].sha256,
        "verification_sha256": manifest.blocks[VERIFICATION_BLOCK].sha256,
        "selection": "whole prior: predict() with its defaults",
        "rows": _rows(forecaster, default, fresh),
        "unreached": _unreached(forecaster, fresh),
        "twins": _twins(forecaster, fresh),
        "scores": _scores(forecaster, default, fresh),
        "entrainment": _entrainment(directory, forecaster),
        "definition": _definition(forecaster),
        "second": _second(directory, forecaster, default),
    }


def _entrainment(directory: Path, forecaster: EnsembleForecaster) -> list[dict[str, Any]] | None:
    """What the entrainment closure does: the paired members with it, against those without.

    Ratios are with over without, so a positive median says that entrainment makes the flow arrive
    later, or deeper. No forecast uses this (amendment 5).
    """
    library = forecaster.library
    if NO_ENTRAINMENT_BLOCK not in library.manifest.blocks:
        return None
    without = load_block(directory, library.manifest, NO_ENTRAINMENT_BLOCK)
    position = {int(i): row for row, i in enumerate(library.members.index)}
    pairs = library.members.take(np.asarray([position[int(i)] for i in without.index]))
    ran = ~(pairs.failed | without.failed)
    out = []
    for j, tid in enumerate(library.manifest.transect_ids):
        here = ran & (pairs.status[:, j] == Status.arrived)
        there = ran & (without.status[:, j] == Status.arrived)
        both = here & there
        out.append(
            {
                "transect": tid,
                "pairs": int(ran.sum()),
                "both_arrive": int(both.sum()),
                "only_with": int((here & ~there).sum()),
                "only_without": int((there & ~here).sum()),
                **_ratio("arrival", pairs.arrival_s[both, j], without.arrival_s[both, j]),
                **_ratio("depth", pairs.peak_depth_m[both, j], without.peak_depth_m[both, j]),
            }
        )
    return out


def _definition(forecaster: EnsembleForecaster) -> list[dict[str, Any]]:
    """How much the depth that defines arrival matters (section 5.4), over the library.

    Ratios are against the definition in use, over the members that pass both depths, so a negative
    median says that the flow passes the other depth sooner.
    """
    members = forecaster.library.members
    out = []
    for j, tid in enumerate(forecaster.library.manifest.transect_ids):
        used = members.arrival_s[:, j]
        row: dict[str, Any] = {"transect": tid, "arrived": int(np.isfinite(used).sum())}
        for name, times in (("2cm", members.first_2cm_s), ("2m", members.first_2m_s)):
            both = np.isfinite(times[:, j]) & np.isfinite(used)
            row[f"reach_{name}"] = int(np.isfinite(times[:, j]).sum())
            ratio = np.log(times[both, j] / used[both])
            row[f"{name}_median_log_ratio"] = float(np.median(ratio)) if both.any() else None
        out.append(row)
    return out


def _ratio(
    name: str, ours: NDArray[np.float64], theirs: NDArray[np.float64]
) -> dict[str, float | None]:
    """The median of `ln(ours / theirs)`, and the 90th percentile of its size by rank."""
    n = len(ours)
    ratio = np.log(ours / theirs)
    rank = min(-(-9 * (n + 1) // 10), n)
    return {
        f"{name}_median_log_ratio": float(np.median(ratio)) if n else None,
        f"{name}_p90_abs_log_ratio": float(np.sort(np.abs(ratio))[rank - 1]) if n else None,
    }


def _second(
    directory: Path, forecaster: EnsembleForecaster, default: EnsembleForecast
) -> dict[str, Any] | None:
    """The same counts for the second verification block, if there is one."""
    entry = forecaster.library.manifest.blocks.get(SECOND_BLOCK)
    if entry is None:
        return None
    fresh = load_block(directory, forecaster.library.manifest, SECOND_BLOCK)
    return {
        "verification_sha256": entry.sha256,
        "rows": _rows(forecaster, default, fresh),
        "unreached": _unreached(forecaster, fresh),
        "twins": _twins(forecaster, fresh),
    }


def write(directory: Path) -> dict[str, Any]:
    """Write the report beside the library, as numbers and as a page made from them. Returns it."""
    path = directory / CALIBRATION_FILENAME
    report = build(directory)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (directory / RENDERED_FILENAME).write_text(render(report), encoding="utf-8")
    return report


def write_reference(forecaster: EnsembleForecaster, directory: Path) -> Path:
    """Write the reference forecast. Call it with the library in memory, not one read back."""
    path = directory / REFERENCE_FILENAME
    path.write_text(
        reference_forecast(forecaster).model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return path


def _forecast(forecaster: EnsembleForecaster, **known: Any) -> EnsembleForecast:
    return forecaster.forecast(
        forecast_id="calibration",
        origin_time_utc=REFERENCE_ORIGIN,
        issued_utc=REFERENCE_ORIGIN,
        **known,
    )


def _split(table: MemberTable) -> dict[str, BOOL]:
    in_a = table.parameters["mu"] < REGIME_SPLIT_MU
    return {"all": np.ones(len(table), dtype=bool), "A": in_a, "B": ~in_a}


def _rows(
    forecaster: EnsembleForecaster, default: EnsembleForecast, fresh: MemberTable
) -> list[dict[str, Any]]:
    members = forecaster.library.members
    ours, theirs = _split(members), _split(fresh)
    out = []
    for population in default.populations:
        j = forecaster.library.manifest.transect_ids.index(population.transect_id)
        which, new = ours[population.population], theirs[population.population]
        bounds = population.arrival_s
        status = members.status[which, j]
        arrived = int((status == Status.arrived).sum())
        truth = fresh.arrival_s[new & (fresh.status[:, j] == Status.arrived), j]
        effective = max(bounds.rank, 1) - bounds.failed
        row: dict[str, Any] = {
            "transect": population.transect_id,
            "population": population.population,
            "selected": int(which.sum()),
            **{str(s): int((status == s).sum()) for s in Status},
            "rank": bounds.rank,
            "low_s": bounds.low,
            "best_s": bounds.best,
            "high_s": bounds.high,
            "cut_off": population.cut_off,
            "published_low_min": population.published_min[0],
            "published_high_min": population.published_min[2],
            "miss_limit": miss_limit(bounds.known, max(bounds.rank, 1)),
            "folds": _fold_misses(members, which, j),
            "verification": {
                "members": int(new.sum()),
                "arrived": len(truth),
                "below_low": _count(truth, bounds.low, below=True),
                "above_high": _count(truth, bounds.high, below=False),
                "miss_region": (
                    list(miss_region(bounds.known, effective, len(truth)))
                    if effective >= 1
                    else None
                ),
                "arrived_region": list(
                    arrival_region(arrived, int(which.sum()), len(truth), int(new.sum()))
                ),
            },
        }
        if population.population == "all":
            reach = next(r for r in default.reach if r.transect_id == population.transect_id)
            p = reach.probability
            row["reach"] = [p.low, p.best, p.high]
            row["reach_sampling"] = [reach.sampling_low, reach.sampling_high]
        else:
            n, failed = int(which.sum()), int((status == Status.failed).sum())
            row["reach"] = [
                clopper_pearson(arrived, n)[0],
                arrived / n,
                clopper_pearson(arrived + failed, n)[1],
            ]
        out.append(row)
    return out


def _unreached(forecaster: EnsembleForecaster, fresh: MemberTable) -> list[dict[str, Any]]:
    """The transects that no library member reaches, and how many fresh members do.

    There is no bound to miss there, so they have no row. The number of arrivals can still disagree.
    """
    members = forecaster.library.members
    out = []
    for j, tid in enumerate(forecaster.library.manifest.transect_ids):
        if (members.status[:, j] == Status.arrived).any():
            continue
        found = int((fresh.status[:, j] == Status.arrived).sum())
        out.append(
            {
                "transect": tid,
                "selected": len(members),
                "members": len(fresh),
                "arrived": found,
                "arrived_region": list(arrival_region(0, len(members), found, len(fresh))),
            }
        )
    return out


def _count(truth: NDArray[np.float64], bound: float | None, *, below: bool) -> int:
    if bound is None:
        return 0
    return int((truth < bound).sum() if below else (truth > bound).sum())


def _fold_misses(members: MemberTable, which: BOOL, j: int) -> dict[str, int]:
    """Bounds from seven eighths of the members, misses counted on the rest, eight times."""
    arrived = members.status[:, j] == Status.arrived
    fold = members.index % FOLDS
    low = high = scored = 0
    for held in range(FOLDS):
        kept = which & (fold != held)
        bounds = order_bounds(
            members.arrival_s[kept & arrived, j], int((kept & members.failed).sum())
        )
        if bounds is None:
            continue
        truth = members.arrival_s[which & (fold == held) & arrived, j]
        scored += len(truth)
        low += _count(truth, bounds.low, below=True)
        high += _count(truth, bounds.high, below=False)
    return {"arrived": scored, "below_low": low, "above_high": high}


def _twins(forecaster: EnsembleForecaster, fresh: MemberTable) -> list[dict[str, Any]]:
    """Each fresh member as the truth, seen through a noisy volume and a noisy first arrival.

    The selections differ from twin to twin and so do their ranks. The region is taken at the median
    member count and rank, as if every twin shared one bound. That is wider than the truth, where
    windows only partly overlap. `expected_misses` adds up what each forecast stated.

    A twin that arrives where none of the members selected for it does has no bound to be judged by.
    It is counted in `no_member_arrives` and in the region, and the gate counts it as a miss on each
    side (amendment 10).
    """
    ids = forecaster.library.manifest.transect_ids
    tally: dict[str, list[tuple[int, int, float, bool, bool]]] = {tid: [] for tid in ids[1:]}
    none_arrive = dict.fromkeys(ids[1:], 0)
    for i in np.flatnonzero(fresh.status[:, 0] == Status.arrived):
        volume_error, arrival_error = twin_errors(fresh, int(i))
        volume = float(fresh.parameters["release_volume_m3"][i]) * math.exp(volume_error)
        forecast = _forecast(
            forecaster,
            volume_m3=(
                volume * math.exp(-TWIN_VOLUME_HALF_WIDTH),
                volume * math.exp(TWIN_VOLUME_HALF_WIDTH),
            ),
            observations=[_seen(fresh, int(i), ids[0], arrival_error)],
        )
        found = {p.transect_id: p.arrival_s for p in forecast.populations if p.population == "all"}
        for j, tid in enumerate(ids[1:], start=1):
            if fresh.status[i, j] != Status.arrived:
                continue
            bounds = found.get(tid)
            if bounds is None:
                none_arrive[tid] += 1
            elif bounds.low is not None and bounds.high is not None:
                truth = float(fresh.arrival_s[i, j])
                tally[tid].append(
                    (
                        bounds.known,
                        max(bounds.rank, 1) - bounds.failed,
                        bounds.miss_probability,
                        truth < bounds.low,
                        truth > bounds.high,
                    )
                )
    out = []
    for tid, scored in tally.items():
        middle = (len(scored) - 1) // 2
        known = sorted(row[0] for row in scored)[middle] if scored else None
        rank = sorted(row[1] for row in scored)[middle] if scored else None
        out.append(
            {
                "transect": tid,
                "twins": len(scored),
                "no_member_arrives": none_arrive[tid],
                "expected_misses": math.fsum(row[2] for row in scored),
                "below_low": sum(row[3] for row in scored),
                "above_high": sum(row[4] for row in scored),
                "median_arrived": known,
                "median_rank": rank,
                "miss_region": (
                    list(miss_region(known, rank, len(scored) + none_arrive[tid]))
                    if known and rank
                    else None
                ),
            }
        )
    return out


def _seen(fresh: MemberTable, i: int, transect: str, error: float) -> ArrivalObservation:
    at = float(fresh.arrival_s[i, 0]) * math.exp(error)
    return ArrivalObservation(
        transect,
        at * math.exp(-TWIN_ARRIVAL_HALF_WIDTH),
        at * math.exp(TWIN_ARRIVAL_HALF_WIDTH),
    )


def _scores(
    forecaster: EnsembleForecaster, default: EnsembleForecast, fresh: MemberTable
) -> dict[str, Any]:
    """The brief's overlap and arrival error, for the default forecast and for a conditioned one."""
    ids = forecaster.library.manifest.transect_ids
    results: dict[str, Any] = {}
    for name in ("default", "after_first_arrival"):
        overlaps: list[float] = []
        errors: dict[str, list[float]] = {tid: [] for tid in ids}
        for i in np.flatnonzero(~fresh.failed):
            forecast = default
            if name != "default":
                if fresh.status[i, 0] != Status.arrived:
                    continue
                seen = _seen(fresh, int(i), ids[0], twin_errors(fresh, int(i))[1])
                forecast = _forecast(forecaster, observations=[seen])
            wet = fresh.max_depth_bins_m[i] > RUNOUT_DEPTH_M
            union = int((wet | forecast.inundated_bins).sum())
            if union:
                overlaps.append(int((wet & forecast.inundated_bins).sum()) / union)
            for p in forecast.populations:
                j = ids.index(p.transect_id)
                if (
                    p.population == "all"
                    and p.arrival_s.best is not None
                    and fresh.status[i, j] == Status.arrived
                ):
                    errors[p.transect_id].append(
                        abs(p.arrival_s.best - float(fresh.arrival_s[i, j]))
                    )
        results[name] = {
            "median_iou": float(np.median(overlaps)) if overlaps else None,
            "members": len(overlaps),
            "arrival_mae_s": {t: float(np.mean(e)) if e else None for t, e in errors.items()},
        }
    return results


def forecast_latency_s(directory: Path, repeats: int = 20) -> list[float]:
    """Seconds to load the library from disk and forecast from it, `repeats` times."""
    out = []
    for _ in range(repeats):
        start = time.perf_counter()
        reference_forecast(EnsembleForecaster.load(directory, allow_superseded=True))
        out.append(time.perf_counter() - start)
    return out
