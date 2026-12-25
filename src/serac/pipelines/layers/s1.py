"""Sentinel-1 InSAR layers from HyP3 products: `s1_coherence_t` and `s1_los_velocity_t`.

One slice per interferometric pair, timed at the secondary acquisition. Coherence comes from
`*_corr.tif` (INSAR_GAMMA full-frame or INSAR_ISCE_MULTI_BURST crops). LOS velocity is
`*_los_disp.tif` (metres over the pair) divided by the temporal baseline in years, when that
raster exists.

Selection honours the cube's `raw_root` (callers pass the entries `build_cube.select_entries`
already filtered) and then prefers real fetched pairs over labelled synthetic placeholders
when both are present, so a burst crop under `data/raw/hyp3_burst_insar/` is not shadowed by
the Chamoli synthetic pair. Rows whose files are not on disk (DVC not pulled) are skipped.
A cube built from only the committed synthetic pair stays `status: synthetic`.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path

import numpy as np
import xarray as xr
from rasterio.enums import Resampling

from serac.domain.geo import GridSpec
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.pipelines.layers._base import (
    coverage_fraction,
    empty_attrs,
    empty_temporal,
    entry_time,
    latest_retrieved,
    layer_attrs,
    licence_of,
    provenance_of,
    reproject_to_grid,
    resolve_path,
    temporal_array,
    usable,
)

CORR_SUFFIX = "_corr.tif"
LOS_SUFFIX = "_los_disp.tif"
DAYS_PER_YEAR = 365.25
COHERENCE_PROCESSING = (
    "HyP3 coherence (*_corr.tif from INSAR_GAMMA or INSAR_ISCE_MULTI_BURST, 80 m at 20x4 looks) "
    "warped to the grid by bilinear resampling"
)
VELOCITY_PROCESSING = (
    "HyP3 line-of-sight displacement (*_los_disp.tif, m over the pair) divided by "
    "the temporal baseline in years; warped to the grid by bilinear resampling; positive towards "
    "the satellite, as delivered. Burst products often omit this raster."
)
LOS_POSITIVE = "towards the satellite"
"""HyP3's convention for `los_disp` (hyp3-docs, InSAR product guide), and the watch cube's.

The unwrapped phase has the **opposite** sign: positive is away from the satellite. Deriving this
layer from `*_unw_phase.tif` therefore needs a factor of -wavelength / (4 pi), not +."""


def _pair_is_real(files: dict[str, ManifestEntry]) -> bool:
    return any(
        e.status is ManifestStatus.fetched and e.provenance is Provenance.real
        for e in files.values()
    )


def pairs(
    entries: Sequence[ManifestEntry],
    window: tuple[datetime, datetime],
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, dict[str, ManifestEntry]]]:
    """pair_id -> {"corr": entry, "los": entry} for pairs whose secondary date is in window.

    Real fetched pairs win over synthetic placeholders when both exist. Paths that are not on
    disk (a DVC crop that has not been pulled) are skipped so a fresh clone still builds from
    the committed synthetic pair.
    """
    by_pair: dict[str, dict[str, ManifestEntry]] = defaultdict(dict)
    for e in usable(entries):
        if e.source is not DataSource.hyp3_insar or not e.path:
            continue
        if repo_root is not None and not resolve_path(repo_root, e).is_file():
            continue
        when = entry_time(e, prefer_end=True)
        if when is None or not (window[0] <= when <= window[1]):
            continue
        if e.path.endswith(CORR_SUFFIX):
            by_pair[e.product_id]["corr"] = e
        elif e.path.endswith(LOS_SUFFIX):
            by_pair[e.product_id]["los"] = e
    found = [(pid, files) for pid, files in by_pair.items() if "corr" in files]
    real = [(pid, files) for pid, files in found if _pair_is_real(files)]
    chosen = real if real else found
    return sorted(
        chosen, key=lambda kv: (entry_time(kv[1]["corr"], prefer_end=True) or datetime.min, kv[0])
    )


def baseline_days(entry: ManifestEntry) -> float | None:
    raw = entry.params.get("dt_days")
    if raw is not None:
        return float(raw)
    if entry.time_start and entry.time_end:
        return (entry.time_end - entry.time_start).total_seconds() / 86_400.0
    return None


class _S1Builder:
    name: str
    key: str
    units: str
    processing: str
    extra_attrs: Mapping[str, str] = {}

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root

    def _slice(self, entry: ManifestEntry, grid: GridSpec) -> np.ndarray:
        return reproject_to_grid(
            resolve_path(self.repo_root, entry), grid, resampling=Resampling.bilinear
        )

    def build(
        self, grid: GridSpec, entries: Sequence[ManifestEntry], window: tuple[datetime, datetime]
    ) -> xr.DataArray:
        found = [
            (pid, files)
            for pid, files in pairs(entries, window, repo_root=self.repo_root)
            if self.key in files
        ]
        if not found:
            return self.build_empty(grid)
        slices: list[np.ndarray] = []
        times: list[datetime] = []
        used: list[ManifestEntry] = []
        coverage: list[float] = []
        baselines: list[float | None] = []
        for _pid, files in found:
            entry = files[self.key]
            data = self._slice(entry, grid)
            slices.append(data.astype(np.float32))
            when = entry_time(entry, prefer_end=True)
            assert when is not None
            times.append(when)
            used.append(entry)
            coverage.append(coverage_fraction(data))
            baselines.append(baseline_days(entry))
        provenance, status = provenance_of(used)
        attrs = layer_attrs(
            source=DataSource.hyp3_insar.value,
            product_ids=[pid for pid, _ in found],
            manifest_entry_ids=[e.entry_id for e in used],
            retrieved_at=latest_retrieved(used),
            provenance=provenance,
            status=status,
            licence=licence_of(used),
            units=self.units,
            processing=self.processing,
            native_resolution_m=80.0,
            coverage_fraction=coverage,
            temporal_baseline_days=baselines,
            time_convention="secondary acquisition of the pair",
            notes=used[0].notes if provenance.value == "synthetic" else None,
            **self.extra_attrs,
        )
        return temporal_array(grid, np.stack(slices), times, self.name, attrs)

    def build_empty(self, grid: GridSpec) -> xr.DataArray:
        attrs = empty_attrs(DataSource.hyp3_insar.value, self.units, self.processing)
        return empty_temporal(grid, self.name, {**attrs, **self.extra_attrs})


class S1CoherenceLayerBuilder(_S1Builder):
    name = "s1_coherence_t"
    key = "corr"
    units = "1"
    processing = COHERENCE_PROCESSING


class S1LosVelocityLayerBuilder(_S1Builder):
    name = "s1_los_velocity_t"
    key = "los"
    units = "m/yr"
    processing = VELOCITY_PROCESSING
    extra_attrs: Mapping[str, str] = {"positive": LOS_POSITIVE}

    def _slice(self, entry: ManifestEntry, grid: GridSpec) -> np.ndarray:
        disp = super()._slice(entry, grid)
        days = baseline_days(entry)
        if days is None or days <= 0:
            raise ValueError(f"{entry.product_id}: no positive temporal baseline for LOS velocity")
        return disp / (days / DAYS_PER_YEAR)
