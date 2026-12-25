"""Collapse the pixel-level MintPy time series onto slope units: `watch_cube.zarr`.

Dimensions are `(unit, time)`. Every variable carries its own provenance attributes, so a
consumer reading one variable can tell where it came from without reading the report.

Two aggregation choices worth stating:

* **Median of level-referenced pixels, not mean.** A slope unit at 80 m pixels holds a few dozen
  to a few hundred pixels, and an unwrapping error in one of them is a whole 2-pi cycle. The
  median absorbs that; the mean does not. Each pixel is first referred to its own recent level,
  so that pixels coming and going do not move the unit (`level_referenced_median`). Where the
  pixel set is replaced outright the series restarts, and `series_segment` says so.
* **Membership decided at each epoch, from the past.** A pixel contributes at epoch `t` only if
  its mean spatial coherence over the trailing 180 days clears `MIN_COHERENCE`. A unit with too
  few such pixels gets NaN for that epoch rather than a median over three noisy pixels, which
  is why `n_pixels_valid` is stored alongside every value: "no measurement" and "a measurement
  of zero" are different and stay different.

**Why not MintPy's temporal coherence.** v1 used it for both the pixel mask and the unit's
coherence. It is one number per pixel fitted over the *whole* archive, so a slope that
decorrelated in the last year was erased from every earlier year too, and a walk-forward step in
2023 was decided partly by interferograms from 2026. It is also constant in time, so the
pre-registered trailing-window coherence rule never had anything to act on. Everything here now
comes from the coherence of the individual pairs (`epoch_coherence`).

**Layover and shadow** on the processed track are excluded pixel by pixel, whatever their
coherence (`terrain_blocked`).

**What still looks ahead**, and is not fixed by this module: the displacements themselves come
from one network inversion over the whole archive, MintPy's troposphere and ramp fits use a mask
from that inversion, and the reference point was chosen with it. Removing that needs one
inversion per walk-forward step. See `reports/watch/PREREGISTRATION_v2.md`.

`coherence_loss` is the fraction of a unit's imaged pixels whose spatial coherence at that epoch
fell below the anomaly model's `MIN_COHERENCE`. It is a *data-quality* variable, not a
deformation variable.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from serac.errors import SeracError
from serac.models.watch import ANALYSIS, watch_reports_dir
from serac.models.watch.anomaly import MIN_COHERENCE, TRAILING_WINDOW_DAYS

TIMESERIES_PREFERENCE: Final[tuple[str, ...]] = (
    "timeseries_tropHgt_ramp.h5",
    "timeseries_tropHgt.h5",
    "timeseries.h5",
)
"""Most-corrected time series first.

MintPy writes one file per correction stage and leaves the raw `timeseries.h5` in place, so
reading `timeseries.h5` silently discards the tropospheric correction and the ramp removal. The
file actually used is recorded in the cube attributes and in the report.

`timeseries_tropHgt_ramp_demErr.h5` is one stage further and is left out on purpose. The DEM
error is a single coefficient per pixel fitted against the perpendicular baselines of the whole
archive, so subtracting it moves early displacements by an amount learnt from later ones. The
two corrections kept are fitted date by date.
"""

CORRECTIONS_APPLIED: Final[dict[str, str]] = {
    "timeseries.h5": "none (network inversion only)",
    "timeseries_tropHgt.h5": "height-correlation tropospheric delay",
    "timeseries_tropHgt_ramp.h5": "height-correlation troposphere, linear ramp",
}

MIN_PIXEL_TEMPORAL_COHERENCE: Final[float] = 0.40
"""v1's pixel cut. Only the diagnostics `coherence_by_elevation` and
`measurability_sensitivity` still use it; the cube does not."""

MIN_PIXELS_PER_UNIT: Final[int] = 5

LEVEL_EPOCHS: Final[int] = 15
"""Contributing epochs a pixel's level is averaged over: 180 days at the 12-day revisit.

Registered for v2 (PREREGISTRATION_v2.md, R5) from simulated ground, before any v2 run. Fewer
epochs leave more noise in the level; many more let it lag where the pixels of a unit move at
different rates. `reports/watch/v2/noise_study.json` has the comparison."""

EPOCH: Final[datetime] = datetime(2014, 1, 1, tzinfo=UTC)
RADIANS_TO_MM_C_BAND: Final[float] = -55.465763 / (4.0 * np.pi)
"""Sentinel-1 C-band: wavelength 55.465763 mm, and MintPy hands back metres already, so this
constant exists only for the raw-radian path and is not used on a MintPy timeseries."""

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class UnitCube:
    """The aggregated arrays plus the metadata that goes into the zarr attributes."""

    unit_ids: list[str]
    times: list[datetime]
    los_mm: FloatArray
    coherence: FloatArray
    n_pixels_valid: NDArray[np.int32]
    n_pixels_coherent: NDArray[np.int32]
    series_segment: NDArray[np.int32]
    coherence_loss: FloatArray
    los_sensitivity_signed: FloatArray
    inside_footprint: NDArray[np.bool_]
    terrain_blocked: NDArray[np.bool_]
    n_pixels_clear: NDArray[np.int32]
    n_pixels_total: NDArray[np.int32]
    attrs: dict[str, Any]


def watch_cube_path(data_dir: Path, aoi_id: str) -> Path:
    return data_dir / "features" / "watch" / ANALYSIS / aoi_id / "watch_cube.zarr"


def select_timeseries(work_dir: Path) -> Path:
    """The most-corrected MintPy time series present, per `TIMESERIES_PREFERENCE`."""
    for name in TIMESERIES_PREFERENCE:
        candidate = work_dir / name
        if candidate.exists():
            return candidate
    raise SeracError(
        f"no MintPy time series under {work_dir}; run `serac watch mintpy` first "
        f"(looked for {', '.join(TIMESERIES_PREFERENCE)})"
    )


def _read_h5(path: Path, dataset: str) -> Any:
    import h5py  # type: ignore[import-not-found,import-untyped,unused-ignore]

    with h5py.File(path, "r") as fh:
        if dataset not in fh:
            return None
        return np.asarray(fh[dataset][()])


def _read_h5_attrs(path: Path) -> dict[str, Any]:
    import h5py  # type: ignore[import-not-found,import-untyped,unused-ignore]

    with h5py.File(path, "r") as fh:
        return {k: (v.decode() if isinstance(v, bytes) else v) for k, v in fh.attrs.items()}


def _dates(path: Path) -> list[datetime]:
    raw = _read_h5(path, "date")
    if raw is None:
        raise SeracError(f"{path} has no `date` dataset")
    out: list[datetime] = []
    for value in raw:
        text = value.decode() if isinstance(value, bytes) else str(value)
        out.append(datetime.strptime(text, "%Y%m%d").replace(tzinfo=UTC))
    return out


@dataclass(frozen=True)
class EpochCoherence:
    """Spatial coherence of the labelled pixels at each acquisition, `(time, pixel)`."""

    at_epoch: NDArray[np.float32]
    trailing: NDArray[np.float32]
    n_pairs_used: int


def epoch_coherence(
    ifgram_stack_h5: Path, times: Sequence[datetime], pixels: NDArray[np.bool_]
) -> EpochCoherence:
    """Mean `_corr` of the pairs that *end* on each acquisition, and its trailing mean.

    A pair is attributed to its later date, which is when it first exists: nothing at epoch `t`
    can then depend on an acquisition after `t`. Pairs longer than the trailing window (the
    annual anchors) are left out, because a year of decorrelation describes the year and not the
    acquisition. The first acquisition ends no pair and is NaN. Zero is MintPy's fill for ground
    that was not imaged, never a measured coherence.
    """
    import h5py  # type: ignore[import-not-found,import-untyped,unused-ignore]

    index = {t.strftime("%Y%m%d"): i for i, t in enumerate(times)}
    total = np.zeros((len(times), int(pixels.sum())), dtype=np.float32)
    count = np.zeros_like(total, dtype=np.int16)
    n_pairs = 0
    with h5py.File(ifgram_stack_h5, "r") as fh:
        for name in ("coherence", "date"):
            if name not in fh:
                raise SeracError(f"{ifgram_stack_h5} has no `{name}` dataset")
        keep = np.asarray(fh["dropIfgram"][()], dtype=bool) if "dropIfgram" in fh else None
        for k, row in enumerate(fh["date"][()]):
            # MintPy's `dropIfgram` is True for the interferograms that are kept.
            if keep is not None and not keep[k]:
                continue
            first, last = sorted(d.decode() if isinstance(d, bytes) else str(d) for d in row)
            span = datetime.strptime(last, "%Y%m%d") - datetime.strptime(first, "%Y%m%d")
            if span.days > TRAILING_WINDOW_DAYS or last not in index:
                continue
            values = np.asarray(fh["coherence"][k], dtype=np.float32)
            if values.shape != pixels.shape:
                raise SeracError(
                    f"coherence grid {values.shape} does not match the label grid {pixels.shape}"
                )
            values = values[pixels]
            imaged = np.isfinite(values) & (values > 0.0)
            total[index[last]] += np.where(imaged, values, 0.0)
            count[index[last]] += imaged
            n_pairs += 1
    with np.errstate(invalid="ignore"):
        at_epoch = np.where(count > 0, total / count, np.nan).astype(np.float32)
    trailing = np.full_like(at_epoch, np.nan)
    days = np.array([days_since_epoch(t) for t in times])
    for i, day in enumerate(days):
        window = at_epoch[(days > day - TRAILING_WINDOW_DAYS) & (days <= day)]
        seen = np.isfinite(window)
        n = seen.sum(axis=0)
        with np.errstate(invalid="ignore"):
            trailing[i] = np.where(n > 0, np.where(seen, window, 0.0).sum(axis=0) / n, np.nan)
    return EpochCoherence(at_epoch=at_epoch, trailing=trailing, n_pairs_used=n_pairs)


@dataclass(frozen=True)
class LevelledSeries:
    """One unit's displacement, and what it was taken over, per epoch."""

    los_mm: FloatArray
    n_pixels: NDArray[np.int32]
    segment: NDArray[np.int32]
    """How often the series has restarted so far. Values of two segments share no level."""


def level_referenced_median(
    values: FloatArray,
    member: NDArray[np.bool_],
    t_days: FloatArray,
    *,
    level_epochs: int = LEVEL_EPOCHS,
) -> LevelledSeries:
    """Unit displacement at each epoch, how many pixels it was taken over, and its restarts.

    Pixels of one unit sit at different levels, so when one joins or leaves, the plain median
    jumps although nothing moved. Each pixel is therefore compared with its own level: its mean
    departure from the unit over the last `level_epochs` epochs at which it contributed. The
    unit's displacement is the median of `value - level` over the pixels that contribute now and
    already have a level. A pixel that joins gets its level from that epoch and counts from the
    next one.

    Linking each epoch to the one before (what this replaced, before any v2 run) also removes
    the jump, but adds the noise of one epoch for good at every change of the pixel set. That is
    a random walk, and it is largest on slopes that lose pixels to snow every winter. Averaging
    the level over about 180 days, and remembering it while the pixel is away, leaves almost none
    of it: in simulation the level drifts by about 1 mm in 20 years, too slowly to show in a
    180-day velocity.

    Epochs with fewer than `MIN_PIXELS_PER_UNIT` such pixels are NaN. If the pixels with a level
    are lost before others have one, nothing connects the two. The unit then stays unmeasured
    until enough pixels with a level return, or until it has had no value for
    `TRAILING_WINDOW_DAYS` and enough other pixels contribute. In the first case the series goes on
    at its old level, however long the gap was. In the second all levels are forgotten and a new
    segment starts. The two segments cannot be compared, and after such a gap no velocity window
    holds samples of both. Only earlier epochs are used.
    """
    n_time, n_pixels = values.shape
    out = np.full(n_time, np.nan)
    used = np.zeros(n_time, dtype=np.int32)
    segment = np.zeros(n_time, dtype=np.int32)
    recent = np.zeros((level_epochs, n_pixels), dtype=np.float64)
    seen = np.zeros(n_pixels, dtype=np.int64)
    last: int | None = None
    for k in range(n_time):
        segment[k] = segment[k - 1] if k else 0
        now = member[k] & np.isfinite(values[k])
        usable = now if last is None else now & (seen > 0)
        if int(usable.sum()) < MIN_PIXELS_PER_UNIT:
            if (
                last is None
                or int(now.sum()) < MIN_PIXELS_PER_UNIT
                or t_days[k] - t_days[last] < TRAILING_WINDOW_DAYS
            ):
                continue
            segment[k] += 1
            recent[:], seen[:] = 0.0, 0
            usable = now
        level = recent[:, usable].sum(axis=0) / np.clip(seen[usable], 1, level_epochs)
        out[k] = float(np.median(values[k, usable] - level))
        used[k] = int(usable.sum())
        last = k
        joined = np.flatnonzero(now)
        recent[seen[joined] % level_epochs, joined] = values[k, joined] - out[k]
        seen[joined] += 1
    return LevelledSeries(out, used, segment)


def build_unit_cube(
    *,
    timeseries_h5: Path,
    ifgram_stack_h5: Path,
    labels: NDArray[np.int32],
    unit_ids: dict[int, str],
    los_sensitivity_signed: dict[str, float],
    terrain_blocked: NDArray[np.bool_],
) -> UnitCube:
    """Median LOS displacement per unit per epoch, plus coherence and validity counts.

    `terrain_blocked` marks pixels in layover or shadow on the processed track. Their phase mixes
    returns from other ground, so they enter neither the displacement nor the coherence, and a
    unit they leave with too few pixels is flagged. One they leave with few, but enough, is measured
    on those, and `n_pixels_clear` says how many. The sensitivity floor does not do this: past
    the layover limit the sensitivity rises above it again.

    Given the displacements, every value at epoch `t` depends on pairs ending at or before `t`
    only; `test_aggregate.py` checks that by truncating the stack.
    """
    import h5py  # type: ignore[import-not-found,import-untyped,unused-ignore]

    times = _dates(timeseries_h5)
    t_days = np.array([days_since_epoch(t) for t in times], dtype=np.float64)
    n_time = len(times)
    pixels = np.isin(labels, list(unit_ids))
    if terrain_blocked.shape != labels.shape:
        raise SeracError(
            f"layover/shadow mask {terrain_blocked.shape} does not match the label grid "
            f"{labels.shape}"
        )
    # Read epoch by epoch and keep labelled pixels only: the full stacks are gigabytes.
    with h5py.File(timeseries_h5, "r") as fh:
        if "timeseries" not in fh:
            raise SeracError(f"{timeseries_h5} has no `timeseries` dataset")
        series = fh["timeseries"]
        if series.shape[1:] != labels.shape:
            raise SeracError(
                f"timeseries grid {series.shape[1:]} does not match the slope-unit label grid "
                f"{labels.shape}; the crop grid and the AOI grid have diverged"
            )
        series_mm = np.empty((n_time, int(pixels.sum())), dtype=np.float64)
        for i in range(n_time):
            series_mm[i] = np.asarray(series[i], dtype=np.float64)[pixels] * 1000.0  # metres
    coherence = epoch_coherence(ifgram_stack_h5, times, pixels)
    # MintPy writes exact zeros for a pixel it had nothing to invert for, and its tropospheric and
    # ramp corrections keep them. Zero at every epoch so far is therefore "no data", not "still".
    # That also drops the reference pixel, which is zero by definition and not by measurement.
    inverted = np.logical_or.accumulate(np.nan_to_num(series_mm) != 0.0, axis=0)
    with np.errstate(invalid="ignore"):
        member = (coherence.trailing >= MIN_COHERENCE) & inverted & np.isfinite(series_mm)
    clear = ~terrain_blocked[pixels]

    ordered = [unit_ids[k] for k in sorted(unit_ids)]
    n_units = len(ordered)
    los = np.full((n_units, n_time), np.nan, dtype=np.float64)
    coh = np.full((n_units, n_time), np.nan, dtype=np.float64)
    valid = np.zeros((n_units, n_time), dtype=np.int32)
    coherent = np.zeros((n_units, n_time), dtype=np.int32)
    segment = np.zeros((n_units, n_time), dtype=np.int32)
    loss = np.full((n_units, n_time), np.nan, dtype=np.float64)
    totals = np.zeros(n_units, dtype=np.int32)
    n_clear = np.zeros(n_units, dtype=np.int32)
    inside = np.zeros(n_units, dtype=np.bool_)
    blocked = np.zeros(n_units, dtype=np.bool_)

    flat_labels = labels[pixels]
    for i, label in enumerate(sorted(unit_ids)):
        columns = np.flatnonzero(flat_labels == label)
        totals[i] = columns.size
        if columns.size == 0:
            continue
        own = coherence.at_epoch[:, columns]
        # Outside the processed burst footprint the crops are NaN and MintPy writes exact zeros
        # (74% of the Langtang v1 grid). A unit with no imaged pixel at any epoch is outside the
        # footprint, which is a different statement from "decorrelated".
        inside[i] = bool(np.isfinite(own).any())
        columns = columns[clear[columns]]
        n_clear[i] = columns.size
        blocked[i] = columns.size < min(MIN_PIXELS_PER_UNIT, int(totals[i]))
        if blocked[i]:
            continue
        own = coherence.at_epoch[:, columns]
        imaged = np.isfinite(own)
        for k in np.flatnonzero(imaged.any(axis=1)):
            seen = own[k, imaged[k]]
            # Over every imaged pixel clear of layover and shadow, not over the ones that already
            # passed the coherence cut: that is what makes the unit-level MIN_COHERENCE rule able
            # to fail.
            coh[i, k] = float(np.median(seen))
            loss[i, k] = float((seen < MIN_COHERENCE).mean())
        levelled = level_referenced_median(series_mm[:, columns], member[:, columns], t_days)
        los[i], valid[i], segment[i] = levelled.los_mm, levelled.n_pixels, levelled.segment
        coherent[i] = member[:, columns].sum(axis=1)

    sensitivity = np.array(
        [los_sensitivity_signed.get(u, np.nan) for u in ordered], dtype=np.float64
    )
    return UnitCube(
        unit_ids=ordered,
        times=times,
        los_mm=los,
        coherence=coh,
        n_pixels_valid=valid,
        n_pixels_coherent=coherent,
        series_segment=segment,
        coherence_loss=loss,
        los_sensitivity_signed=sensitivity,
        inside_footprint=inside,
        terrain_blocked=blocked,
        n_pixels_clear=n_clear,
        n_pixels_total=totals,
        attrs=_read_h5_attrs(timeseries_h5),
    )


def write_watch_cube(cube: UnitCube, path: Path, *, provenance: dict[str, Any]) -> Path:
    """Write `watch_cube.zarr` with per-variable provenance attributes."""
    import xarray as xr

    common = {
        "source": provenance.get("source", "MintPy smallbaselineApp on HyP3 burst InSAR"),
        "aoi_id": provenance.get("aoi_id"),
        "path_number": provenance.get("path_number"),
        "mintpy_config_sha256": provenance.get("mintpy_config_sha256"),
        "delineation_sha256": provenance.get("delineation_sha256"),
        "network_plan_sha256": provenance.get("network_plan_sha256"),
        "generated_at": datetime.now(tz=UTC).isoformat(),
    }
    dataset = xr.Dataset(
        {
            "los_displacement": (
                ("unit", "time"),
                cube.los_mm,
                {
                    **common,
                    "long_name": "median line-of-sight displacement per slope unit",
                    "units": "mm",
                    "positive": "towards the satellite",
                    "processing": (
                        f"median over unit pixels, each less its mean level over its last "
                        f"{LEVEL_EPOCHS} contributing epochs, among pixels whose trailing "
                        f"{TRAILING_WINDOW_DAYS:.0f}-day mean spatial coherence is >= "
                        f"{MIN_COHERENCE}; NaN where fewer than {MIN_PIXELS_PER_UNIT} qualify"
                    ),
                    "causality": (
                        "pixel membership uses pairs ending at or before each epoch; the "
                        "displacements come from one inversion of the whole archive and do not"
                    ),
                    "tropospheric_correction": provenance.get("tropospheric_correction"),
                    "timeseries_file": provenance.get("timeseries_file"),
                    "corrections_applied": provenance.get("corrections_applied"),
                },
            ),
            "spatial_coherence": (
                ("unit", "time"),
                cube.coherence,
                {
                    **common,
                    "long_name": "median spatial coherence over the unit's imaged pixels",
                    "units": "1",
                    "processing": (
                        "per epoch: mean HyP3 corr of the pairs ending on that date, pairs "
                        f"longer than {TRAILING_WINDOW_DAYS:.0f} days excluded"
                    ),
                },
            ),
            "n_pixels_valid": (
                ("unit", "time"),
                cube.n_pixels_valid,
                {
                    **common,
                    "long_name": "pixels contributing to the median at this epoch",
                    "units": "count",
                    "processing": "zero distinguishes 'not measured' from 'measured as zero'",
                },
            ),
            "n_pixels_coherent": (
                ("unit", "time"),
                cube.n_pixels_coherent,
                {
                    **common,
                    "long_name": "pixels that qualify at this epoch, with or without a level",
                    "units": "count",
                    "processing": (
                        f"{MIN_PIXELS_PER_UNIT} or more here and zero in n_pixels_valid means the "
                        "ground was coherent but nothing ties it to the earlier series"
                    ),
                },
            ),
            "series_segment": (
                ("unit", "time"),
                cube.series_segment,
                {
                    **common,
                    "long_name": "number of times the unit's series has restarted so far",
                    "units": "count",
                    "processing": (
                        f"restarts when, after {TRAILING_WINDOW_DAYS:.0f} days without a value, "
                        f"{MIN_PIXELS_PER_UNIT} pixels contribute but fewer than "
                        f"{MIN_PIXELS_PER_UNIT} of them have a level; if that many return, the "
                        "series goes on however long the gap; displacements of two segments share "
                        "no level and must not be differenced"
                    ),
                },
            ),
            "coherence_loss": (
                ("unit", "time"),
                cube.coherence_loss,
                {
                    **common,
                    "long_name": ("fraction of the unit's imaged pixels below the coherence floor"),
                    "units": "1",
                    "processing": f"per epoch: spatial_coherence < {MIN_COHERENCE}",
                    "note": "a data-quality variable, not a deformation variable",
                },
            ),
            "los_sensitivity_signed": (
                ("unit",),
                cube.los_sensitivity_signed,
                {
                    **common,
                    "long_name": "signed projection of downslope motion onto the line of sight",
                    "units": "1",
                    "processing": "downslope . LOS from the GLO-30 DEM and the track geometry",
                },
            ),
            "inside_footprint": (
                ("unit",),
                cube.inside_footprint,
                {
                    **common,
                    "long_name": "unit has any InSAR coverage at all",
                    "units": "bool",
                    "causality": (
                        "over the whole archive; the scoring decides coverage at each step from "
                        "spatial_coherence instead"
                    ),
                },
            ),
            "terrain_blocked": (
                ("unit",),
                cube.terrain_blocked,
                {
                    **common,
                    "long_name": "too few pixels clear of layover and shadow to measure the unit",
                    "units": "bool",
                    "processing": (
                        "local-slope test on the 80 m product DEM at the delivered per-pixel "
                        "incidence and heading; does not see shadow cast by a distant ridge"
                    ),
                },
            ),
            "n_pixels_clear": (
                ("unit",),
                cube.n_pixels_clear,
                {
                    **common,
                    "long_name": "pixels in the unit clear of layover and shadow",
                    "units": "count",
                    "note": (
                        "the unit is measured on these alone, while los_sensitivity_signed uses "
                        "the mean slope and aspect of all its pixels"
                    ),
                },
            ),
            "n_pixels_total": (
                ("unit",),
                cube.n_pixels_total,
                {**common, "long_name": "pixels in the unit", "units": "count"},
            ),
        },
        coords={
            "unit": np.array(cube.unit_ids, dtype=object),
            "time": np.array([t.replace(tzinfo=None) for t in cube.times], dtype="datetime64[s]"),
        },
        attrs={
            **common,
            "title": f"serac M3 slope-watch cube ({provenance.get('aoi_id')})",
            "tier_disclaimer": (
                "The watch tier derived from this cube is ordinal. It is not a calibrated "
                "failure probability and it is never a prediction of a failure date."
            ),
            "mintpy_attrs": json.dumps({k: str(v) for k, v in cube.attrs.items()}, sort_keys=True)[
                :20000
            ],
        },
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        import shutil

        shutil.rmtree(path)
    dataset.to_zarr(path, mode="w", zarr_format=3, consolidated=False)
    return path


def days_since_epoch(when: datetime) -> float:
    return (when - EPOCH).total_seconds() / 86_400.0


def epoch_plus(days: float) -> datetime:
    return EPOCH + timedelta(days=days)


def build_watch_cube(*, data_dir: Path, reports_dir: Path, aoi_id: str) -> dict[str, Any]:
    """Read MintPy's output and the slope-unit labels, aggregate, and write the zarr."""
    import geopandas as gpd
    import rasterio

    from serac.models.watch.mintpy_run import load_report, mintpy_dir, viewing_terrain
    from serac.models.watch.plan import load_network_plan
    from serac.models.watch.slope_units import labels_path, slope_units_path

    plan = load_network_plan(data_dir, aoi_id)
    mintpy_meta = load_report(reports_dir, aoi_id, plan)
    work = mintpy_dir(data_dir, aoi_id, "pass2")
    timeseries = select_timeseries(work)

    # Slope-unit labels are on the 30 m AOI grid; the InSAR stack is on the 80 m crop grid.
    # Resample the labels by nearest neighbour so a unit keeps its identity exactly.
    with rasterio.open(labels_path(data_dir, aoi_id)) as src:
        labels_30m = src.read(1).astype(np.int32)
        src_transform, src_crs = src.transform, src.crs
    labels = _resample_labels(labels_30m, src_transform, src_crs, plan.watch_grid)

    frame = gpd.read_parquet(slope_units_path(data_dir, aoi_id))
    unit_ids = {int(r.unit_index): str(r.unit_id) for r in frame.itertuples()}
    unit_ids = {k: v for k, v in unit_ids.items() if (labels == k).any()}

    terrain = viewing_terrain(data_dir, aoi_id, plan)
    sensitivity = _unit_sensitivity(
        frame, unit_ids, incidence=terrain.mean_incidence_deg, heading=terrain.heading_deg
    )

    cube = build_unit_cube(
        timeseries_h5=timeseries,
        ifgram_stack_h5=work / "inputs" / "ifgramStack.h5",
        labels=labels,
        unit_ids=unit_ids,
        los_sensitivity_signed=sensitivity,
        terrain_blocked=terrain.blocked,
    )
    out = write_watch_cube(
        cube,
        watch_cube_path(data_dir, aoi_id),
        provenance={
            "aoi_id": aoi_id,
            "path_number": plan.path_number,
            "mintpy_config_sha256": mintpy_meta.get("config_sha256"),
            "delineation_sha256": str(frame["delineation_sha256"].iloc[0]),
            "network_plan_sha256": plan.plan_sha256,
            "tropospheric_correction": mintpy_meta.get("tropospheric_correction"),
            "timeseries_file": timeseries.name,
            "corrections_applied": CORRECTIONS_APPLIED.get(timeseries.name, "unknown"),
        },
    )
    measured = np.isfinite(cube.los_mm).any(axis=1)
    lost = (cube.n_pixels_coherent >= MIN_PIXELS_PER_UNIT) & (cube.n_pixels_valid == 0)
    summary = {
        "aoi_id": aoi_id,
        "cube_path": out.as_posix(),
        "n_units": len(cube.unit_ids),
        "n_epochs": len(cube.times),
        "first_epoch": cube.times[0].isoformat() if cube.times else None,
        "last_epoch": cube.times[-1].isoformat() if cube.times else None,
        "units_with_any_measurement": int(measured.sum()),
        "units_inside_footprint": int(cube.inside_footprint.sum()),
        "units_blocked_by_layover_or_shadow": int(cube.terrain_blocked.sum()),
        "units_measured_with_under_half_their_pixels_clear": int(
            (measured & (2 * cube.n_pixels_clear < cube.n_pixels_total)).sum()
        ),
        "units_with_epochs_lost_to_a_changed_pixel_set": int(lost.any(axis=1).sum()),
        "unit_epochs_lost_to_a_changed_pixel_set": int(lost.sum()),
        "units_whose_series_restarted": int((cube.series_segment[:, -1] > 0).sum())
        if cube.times
        else 0,
        "median_coherence_loss": float(np.nanmedian(cube.coherence_loss))
        if np.isfinite(cube.coherence_loss).any()
        else None,
        "tropospheric_correction": mintpy_meta.get("tropospheric_correction"),
        "timeseries_file": timeseries.name,
        "corrections_applied": CORRECTIONS_APPLIED.get(timeseries.name, "unknown"),
        "mintpy_reference_point": mintpy_meta.get("reference_point"),
    }
    report = watch_reports_dir(reports_dir) / f"watch_cube_{aoi_id}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    return summary


def _resample_labels(
    labels: NDArray[np.int32], transform: Any, crs: Any, grid: Any
) -> NDArray[np.int32]:
    from rasterio.crs import CRS
    from rasterio.enums import Resampling
    from rasterio.warp import reproject

    destination = np.zeros((grid.height, grid.width), dtype=np.int32)
    reproject(
        source=labels,
        destination=destination,
        src_transform=transform,
        src_crs=crs,
        dst_transform=grid.transform,
        dst_crs=CRS.from_epsg(grid.epsg),
        src_nodata=0,
        dst_nodata=0,
        resampling=Resampling.nearest,
    )
    return destination


def _unit_sensitivity(
    frame: Any, unit_ids: dict[int, str], *, incidence: float, heading: float
) -> dict[str, float]:
    """Signed `downslope . LOS` per unit, from the unit's own mean slope and aspect."""
    from serac.models.watch.geometry import downslope_unit_vector, los_unit_vector

    out: dict[str, float] = {}
    wanted = set(unit_ids.values())
    for row in frame.itertuples():
        if str(row.unit_id) not in wanted:
            continue
        de, dn, du = downslope_unit_vector(float(row.mean_slope_deg), float(row.aspect_deg))
        le, ln, lu = los_unit_vector(incidence, heading)
        out[str(row.unit_id)] = float(de * le + dn * ln + du * lu)
    return out


__all__ = [
    "LEVEL_EPOCHS",
    "MIN_PIXELS_PER_UNIT",
    "MIN_PIXEL_TEMPORAL_COHERENCE",
    "LevelledSeries",
    "UnitCube",
    "build_unit_cube",
    "build_watch_cube",
    "days_since_epoch",
    "epoch_plus",
    "watch_cube_path",
    "write_watch_cube",
]


ELEVATION_BANDS: Final[tuple[tuple[float, float], ...]] = (
    (0.0, 3000.0),
    (3000.0, 4000.0),
    (4000.0, 4500.0),
    (4500.0, 5000.0),
    (5000.0, 5500.0),
    (5500.0, 9000.0),
)


def coherence_by_elevation(
    data_dir: Path, aoi_id: str, *, threshold: float = MIN_PIXEL_TEMPORAL_COHERENCE
) -> list[dict[str, Any]]:
    """Median MintPy temporal coherence per elevation band, and the fraction above `threshold`.

    This is the measurement behind the C-band decorrelation limitation. Stating it as a table
    rather than as a sentence is what turns "C-band decorrelates over snow and ice" from a
    caveat into a number a reader can check.

    Only pixels with **strictly positive** coherence are counted: MintPy's zero-fill for
    unimaged pixels is not a coherence measurement, and including it makes the statistic
    describe the burst footprint rather than the ground.
    """
    import rasterio

    from serac.models.watch.mintpy_prep import product_dirs
    from serac.models.watch.mintpy_run import mintpy_dir
    from serac.models.watch.plan import load_network_plan

    work = mintpy_dir(data_dir, aoi_id, "pass2")
    coherence = _read_h5(work / "temporalCoherence.h5", "temporalCoherence")
    if coherence is None:
        return []
    path_number = load_network_plan(data_dir, aoi_id).path_number
    pairs = product_dirs(data_dir, aoi_id, path_number)
    dem_tif = next((t for pair in pairs for t in pair.glob("*_dem.tif")), None)
    if dem_tif is None:
        return []
    with rasterio.open(dem_tif) as src:
        elevation = src.read(1).astype(np.float64)
    if elevation.shape != coherence.shape:
        return []
    # `coherence > 0` matters. Outside the processed burst footprint MintPy writes an exact
    # 0.0 rather than a NaN, and on Langtang that is 74% of the grid. Including those pixels
    # made the median of several bands come out as 0.000 next to a "fraction >= 0.40" of 0.372
    # — a coherence table dominated by pixels that were never imaged, published as the physical
    # explanation of the result. Chamoli was unaffected because its footprint covers the AOI.
    usable = np.isfinite(coherence) & (coherence > 0.0) & np.isfinite(elevation) & (elevation > 0)
    out: list[dict[str, Any]] = []
    for low, high in ELEVATION_BANDS:
        band = usable & (elevation >= low) & (elevation < high)
        n = int(band.sum())
        if n < 50:
            continue
        out.append(
            {
                "elevation_m": [low, high],
                "n_pixels": n,
                "median_temporal_coherence": round(float(np.median(coherence[band])), 4),
                "fraction_above_threshold": round(float((coherence[band] >= threshold).mean()), 4),
            }
        )
    total = usable.sum()
    if total:
        out.append(
            {
                "elevation_m": None,
                "n_pixels": int(total),
                "median_temporal_coherence": round(float(np.median(coherence[usable])), 4),
                "fraction_above_threshold": round(
                    float((coherence[usable] >= threshold).mean()), 4
                ),
            }
        )
    return out


SENSITIVITY_THRESHOLDS: Final[tuple[float, ...]] = (0.20, 0.30, 0.40, 0.50, 0.60)
"""Thresholds of the v1 measurability sweep, bracketing the 0.40 v1 used.

In v1 `MIN_PIXEL_TEMPORAL_COHERENCE` and `MIN_PIXELS_PER_UNIT` decided measurability and neither
was pre-registered. v2 replaces the first with the pre-registered `MIN_COHERENCE` on a causal
statistic and registers the second. The sweep is kept because it is how v1's reported
sensitivity table was made; it does not describe the v2 cube.
"""


def measurability_sensitivity(
    data_dir: Path,
    aoi_id: str,
    *,
    thresholds: Sequence[float] = SENSITIVITY_THRESHOLDS,
    min_pixels: int = MIN_PIXELS_PER_UNIT,
) -> list[dict[str, Any]]:
    """How many units clear `min_pixels` coherent pixels, as the coherence threshold varies.

    Recomputed from the delivered temporal-coherence raster and the slope-unit labels, so it
    costs seconds and does not re-run MintPy. It applies v1's rule (full-archive temporal
    coherence), not the rule the cube uses now.
    """
    import geopandas as gpd
    import rasterio

    from serac.models.watch.backtest import source_zone_units
    from serac.models.watch.mintpy_run import mintpy_dir
    from serac.models.watch.plan import load_network_plan
    from serac.models.watch.slope_units import labels_path, slope_units_path

    work = mintpy_dir(data_dir, aoi_id, "pass2")
    coherence = _read_h5(work / "temporalCoherence.h5", "temporalCoherence")
    if coherence is None:
        return []
    plan = load_network_plan(data_dir, aoi_id)
    with rasterio.open(labels_path(data_dir, aoi_id)) as src:
        labels = _resample_labels(
            src.read(1).astype(np.int32), src.transform, src.crs, plan.watch_grid
        )
    if labels.shape != coherence.shape:
        return []
    frame = gpd.read_parquet(slope_units_path(data_dir, aoi_id))
    index = {int(r.unit_index): str(r.unit_id) for r in frame.itertuples()}
    zone_ids = {str(r["unit_id"]) for r in source_zone_units(data_dir, aoi_id)}
    present = np.unique(labels[labels > 0])

    out: list[dict[str, Any]] = []
    for threshold in thresholds:
        good = np.isfinite(coherence) & (coherence >= threshold)
        measurable = 0
        zone_measurable = 0
        for label in present:
            unit_id = index.get(int(label))
            if unit_id is None:
                continue
            if int((good & (labels == label)).sum()) >= min_pixels:
                measurable += 1
                if unit_id in zone_ids:
                    zone_measurable += 1
        out.append(
            {
                "coherence_threshold": round(float(threshold), 3),
                "min_pixels_per_unit": min_pixels,
                "units_measurable": measurable,
                "units_total": int(present.size),
                "fraction_measurable": round(measurable / max(int(present.size), 1), 4),
                "source_zone_units_measurable": zone_measurable,
                "source_zone_units_total": len(zone_ids),
                "v1_value": bool(abs(threshold - MIN_PIXEL_TEMPORAL_COHERENCE) < 1e-9),
            }
        )
    return out
