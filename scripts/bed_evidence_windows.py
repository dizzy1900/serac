"""Lay finer elevation windows on the river: one reference, tie, copy test, works, verdicts.

`reports/bed_evidence/PLAN.md` with its amendments fixes every rule here. This is the part between
the files that `scripts/bed_evidence_earthdata.py` fetches and the rules in
`scripts/bed_evidence_report.py`, whose stage `heights` calls `run` below.

**No real finer height has been read with it.** It was written and tried on made-up valleys
(`scripts/bed_evidence_trial.py`) before any was held.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

GEOID_FILES = (
    "data/raw/river_levels/geoid/us_nga_egm08_25_window.tif",
    "data/fixtures/geoid/us_nga_egm08_25_window.tif",
)
WORKS_FILE = "data/fixtures/osm/lhende-khola-trishuli_works_as_of_2026-08-25.json"
EVENT_DAY = "2026-08-26"
CELL_M = (7.5, 8.5)
LOWEST_M, HIGHEST_M = 0.0, 9000.0
"""An ellipsoid height outside this is a gap, whatever the file says: 0 and -9999 are common."""
FLM_TANDEMX = 2
HEM_MAX_M = 2.0
OPEN_SLOPE_DEG = 10.0
LASER_NEAR_M = 50.0
CANOPY_MAX_M = 2.0
FIT_SLOPES_DEG = (10.0, 40.0)
TIE_KM_MIN = 3
TIE_REACH_M = 2000.0
FIT_MIN = 200
SCAN_OFF_M = 3.0
SCAN_SPREAD_M = 1.0
SLOPES_AGREE_M = 5.0
LOCAL_MIN = 60
COPY_BOX = 10
COPY_BOX_VALID = 50
HOWS = ("nearest", "bilinear", "cubic", "lanczos", "spline", "b-spline")
LINK_M = 0.05
LINK_CELLS = 12
FLOOR_M = 16.0
FLOOR_PIECE_M = 300.0
OFF_MAX_M = 15.0
STRAIGHT_M = 0.03
STRAIGHT_BOX = 5
STRAIGHT_COUNT = 7
STRAIGHT_ELSEWHERE = 0.05
NEAR_LINE_M = 400.0
WORKS_UP_M, WORKS_DOWN_M = 1000.0, 300.0
WORKS_OFF_M = 600.0
BRIDGE_OFF_M = 120.0


def load_rules() -> ModuleType:
    """The plan's rules as plain functions: `scripts/bed_evidence_report.py`, beside this file."""
    name = "bed_evidence_rules"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).with_name("bed_evidence_report.py")
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


rules: Any = load_rules()


# --- one reference --------------------------------------------------------------------------------


class Geoid:
    """Height of the EGM2008 geoid above the WGS84 ellipsoid, bilinear, as for ICESat-2."""

    def __init__(self, path: Path) -> None:
        import rasterio
        from scipy.interpolate import RegularGridInterpolator

        with rasterio.open(path) as src:
            data, t = src.read(1).astype(np.float64), src.transform
            lon = t.c + t.a * (np.arange(src.width) + 0.5)
            lat = t.f + t.e * (np.arange(src.height) + 0.5)
        self._grid = RegularGridInterpolator((lat[::-1], lon), data[::-1], bounds_error=True)

    @classmethod
    def of(cls, repo: Path) -> Geoid:
        for name in GEOID_FILES:
            if (repo / name).exists():
                return cls(repo / name)
        raise SystemExit(f"no geoid grid: none of {GEOID_FILES} is there")

    def height(self, lat: Any, lon: Any) -> F64:
        lat, lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
        out = np.asarray(self._grid(np.column_stack([lat.ravel(), lon.ravel()])))
        if not np.all((out > -60.0) & (out < -20.0)):
            raise SystemExit("a geoid height outside -60 to -20 m: the frame is mixed up (PLAN 4)")
        return out.reshape(lat.shape)


def to_egm2008(h: F64, reference: str, geoid2008: F64, geoid96: F64 | None = None) -> F64:
    """A height above `reference` as a height above EGM2008.

    The geoid lies some 40 to 50 m *below* the ellipsoid here, so its height N is negative and an
    ellipsoid height h becomes h - N, which is larger.
    """
    if reference == "ellipsoid":
        return h - geoid2008
    if reference == "egm2008":
        return h
    if reference == "egm96" and geoid96 is not None:
        return h + geoid96 - geoid2008
    raise ValueError(f"no conversion from {reference!r}")


@dataclass(frozen=True)
class Window:
    """One piece of one unit: heights above EGM2008, gaps as NaN, and each cell's UTM place."""

    unit: str
    day: str | None
    """The acquisition day; None for a mosaic or anything else without one."""
    km_from: float
    km_to: float
    z: F64
    x: F64
    y: F64
    cell_m: float


def read_window(path: Path, geoid: Geoid, *, epsg: int) -> Window:
    """A window as the account command wrote it. Refuses what does not say where or when it is."""
    import rasterio
    from pyproj import Transformer

    with rasterio.open(path) as src:
        raw, t, crs, nodata, tags = src.read(1), src.transform, src.crs, src.nodata, src.tags()
    if crs is None or t.b or t.d or t.e >= 0 or not CELL_M[0] <= t.a <= CELL_M[1]:
        raise SystemExit(f"{path.name}: not a north-up grid of 8 m cells with a projection")
    unit = tags.get("source_granule") or re.sub(r"_km[\d.]+$", "", path.stem)
    unit = unit.removesuffix(".tif")
    at = re.search(r"_km([\d.]+)$", path.stem)
    if at is None:
        raise SystemExit(f"{path.name}: its name does not say which piece of the river it holds")
    day = re.search(r"HMA_DEM8m_[AC]T_(\d{4})(\d{2})(\d{2})_", unit + "_")
    stated = f"{day[1]}-{day[2]}-{day[3]}" if day else None
    if stated is None and "_MOS_" not in unit:
        raise SystemExit(f"{path.name}: no acquisition day in the name, and not a mosaic")
    for d in (stated, tags.get("day")):
        if d and d >= EVENT_DAY:
            raise SystemExit(f"{path.name}: dated {d}, not before the event")
    z = raw.astype(np.float64)
    gap = ~np.isfinite(z) | (z <= LOWEST_M) | (z >= HIGHEST_M)
    if nodata is not None:
        gap |= raw == nodata
    col, row = np.meshgrid(np.arange(z.shape[1]) + 0.5, np.arange(z.shape[0]) + 0.5)
    east, north = t.c + t.a * col, t.f + t.e * row
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(east, north)
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(lon, lat)
    z = to_egm2008(np.where(gap, np.nan, z), "ellipsoid", geoid.height(lat, lon))
    return Window(
        unit=unit,
        day=stated,
        km_from=float(at[1]),
        km_to=float(tags.get("km_to", float(at[1]) + 5.0)),
        z=z,
        x=np.asarray(x, dtype=np.float64),
        y=np.asarray(y, dtype=np.float64),
        cell_m=float(t.a),
    )


# --- the 30 m ground the tie stands on ------------------------------------------------------------


@dataclass(frozen=True)
class Ground:
    """GLO-30 and its masks on a 30 m UTM grid, and the laser's ground points (EGM2008)."""

    x_min: float
    y_max: float
    res: float
    glo: F64
    flm: NDArray[Any]
    hem: F64
    s: F64
    n: F64
    laser: F64
    """Rows of x, y, height above EGM2008, canopy height."""

    def slopes(self) -> tuple[F64, F64, F64]:
        """East and north gradient of GLO-30, and the slope in degrees."""
        d_row, d_col = np.gradient(self.glo, self.res)
        slope = np.degrees(np.arctan(np.hypot(d_row, d_col)))
        return np.asarray(d_col), np.asarray(-d_row), np.asarray(slope)

    def cell(self, x: F64, y: F64) -> tuple[NDArray[np.int64], BOOL]:
        """Flat index of the 30 m cell under each point, and whether it lies on the grid."""
        col = np.floor((x - self.x_min) / self.res).astype(np.int64)
        row = np.floor((self.y_max - y) / self.res).astype(np.int64)
        h, w = self.glo.shape
        inside = (row >= 0) & (row < h) & (col >= 0) & (col < w)
        return np.where(inside, row * w + col, -1), inside

    def away(self) -> BOOL:
        """Off the river by more than 300 m and below the height where ice and snow lie."""
        with np.errstate(invalid="ignore"):
            far = np.abs(self.n) > rules.OPEN_OFF_RIVER_M
            return np.asarray(far & (self.glo < rules.OPEN_BELOW_M))


def means_under(
    windows: Iterable[Window], ground: Ground, dx: float = 0.0, dy: float = 0.0
) -> tuple[NDArray[np.int64], F64]:
    """The unit's mean in each 30 m cell with at least three quarters of its cells valid.

    `dx`, `dy` is a sideways shift to take off the unit first. Windows of one unit overlap; a
    30 m cell is taken from the first window that holds it.
    """
    found_i, found_v = [], []
    for w in windows:
        ok = np.isfinite(w.z)
        index, inside = ground.cell(w.x[ok] - dx, w.y[ok] - dy)
        cells, back, count = np.unique(index[inside], return_inverse=True, return_counts=True)
        mean = np.bincount(back, weights=w.z[ok][inside]) / count
        full = count >= rules.COARSE_SHARE * (ground.res / w.cell_m) ** 2
        found_i.append(cells[full])
        found_v.append(mean[full])
    if not found_i:
        return np.zeros(0, dtype=np.int64), np.zeros(0)
    cells, first = np.unique(np.concatenate(found_i), return_index=True)
    return cells, np.concatenate(found_v)[first]


def sideways_fit(windows: list[Window], ground: Ground) -> dict[str, float] | None:
    """The unit's shift east and north from how its height difference follows the slope.

    A surface moved by (dx, dy) stands dx times the east gradient plus dy times the north
    gradient *below* the ground that did not move. Measured on radar cells that slope 10 to 40
    degrees, taken off, and measured again until nothing is left. `up_m` is the vertical shift
    that the same slopes give.
    """
    gx, gy, slope = ground.slopes()
    use = (
        ground.away()
        & (ground.flm == FLM_TANDEMX)
        & (ground.hem <= HEM_MAX_M)
        & (slope >= FIT_SLOPES_DEG[0])
        & (slope <= FIT_SLOPES_DEG[1])
    ).ravel()
    dx = dy = up = 0.0
    for _ in range(8):
        cells, mean = means_under(windows, ground, dx, dy)
        keep = use[cells]
        if keep.sum() < FIT_MIN:
            return None
        cells = cells[keep]
        dh = mean[keep] - ground.glo.ravel()[cells]
        design = np.column_stack([-gx.ravel()[cells], -gy.ravel()[cells], np.ones(cells.size)])
        ok = np.ones(cells.size, dtype=bool)
        for _ in range(3):
            coef, *_ = np.linalg.lstsq(design[ok], dh[ok], rcond=None)
            left = dh - design @ coef
            ok = np.abs(left - np.median(left)) <= 3.0 * max(rules.spread(left), 0.1)
        dx, dy, up = dx + float(coef[0]), dy + float(coef[1]), float(coef[2])
        if np.hypot(coef[0], coef[1]) < 0.3:
            break
    return {
        "east_m": round(dx, 1),
        "north_m": round(dy, 1),
        "sideways_m": round(float(np.hypot(dx, dy)), 1),
        "up_m": round(up, 2),
        "cells": int(cells.size),
    }


def open_ground(windows: list[Window], ground: Ground) -> tuple[F64, F64, F64]:
    """Unit minus laser, unit minus radar on open ground, and the river distance of the latter."""
    _, _, slope = ground.slopes()
    gentle = (ground.away() & (slope < OPEN_SLOPE_DEG)).ravel()
    a = []
    for x, y, h, canopy in ground.laser:
        index, inside = ground.cell(np.asarray([x]), np.asarray([y]))
        if not inside[0] or not gentle[index[0]] or not canopy < CANOPY_MAX_M:
            continue
        for w in windows:
            near = (np.hypot(w.x - x, w.y - y) <= LASER_NEAR_M) & np.isfinite(w.z)
            if near.any():
                a.append(float(np.median(w.z[near])) - h)
                break
    radar = gentle & (ground.flm == FLM_TANDEMX).ravel() & (ground.hem <= HEM_MAX_M).ravel()
    cells, mean = means_under(windows, ground)
    keep = radar[cells]
    return (
        np.asarray(a, dtype=np.float64),
        mean[keep] - ground.glo.ravel()[cells[keep]],
        ground.s.ravel()[cells[keep]],
    )


def tie_scan(windows: list[Window], ground: Ground) -> dict[str, Any]:
    """A ground scan was placed by surveyed points, so it is checked and not shifted."""
    fit = sideways_fit(windows, ground)
    out: dict[str, Any] = {"tied_by": "its own survey", "shift_m": 0.0, "sideways": fit}
    why = None
    if fit is None:
        why = "too few radar cells under the scan to check where it lies"
    elif abs(fit["up_m"]) > SCAN_OFF_M or fit["sideways_m"] > rules.SIDEWAYS_MAX_M:
        why = "the scan does not lie where the radar has the slopes"
    if why:
        return {**out, "tied": False, "why": why}
    return {**out, "tied": True, "spread_m": SCAN_SPREAD_M, "left_over_by_5_km": {}}


def tie_unit(windows: list[Window], ground: Ground) -> dict[str, Any]:
    """The unit's vertical shift and every reason to refuse it (PLAN section 4, Amendment 3)."""
    a, b, where = open_ground(windows, ground)
    out: dict[str, Any] = rules.tie(a, b)
    out["river_km_with_open_ground"] = len(np.unique(where // 1000.0))
    fit = sideways_fit(windows, ground)
    out["sideways"] = fit
    if not out["tied"]:
        return out
    why = None
    reach = float(np.ptp(np.percentile(where, [5, 95]))) if where.size else 0.0
    if out["tied_by"] == "radar" and (
        out["river_km_with_open_ground"] < TIE_KM_MIN or reach < TIE_REACH_M
    ):
        why = "the open ground lies in fewer than 3 km of river: one wrong terrace could set it"
    elif fit is None:
        why = "the sideways shift cannot be measured"
    elif fit["sideways_m"] > rules.SIDEWAYS_MAX_M:
        why = "shifted sideways by more than 16 m"
    elif abs(fit["up_m"] - out["shift_m"]) > SLOPES_AGREE_M:
        why = "slopes and open ground give vertical shifts more than 5 m apart"
    if why:
        return {**out, "tied": False, "why": why}
    local = {}
    for k in np.unique(where // 5000.0):
        piece = b[where // 5000.0 == k]
        if piece.size >= LOCAL_MIN:
            local[int(k)] = round(float(np.median(piece)) - out["shift_m"], 2)
    for w in windows:  # where open ground is scarce the slopes say whether the unit leans
        k = int(w.km_from // 5)
        if k not in local:
            here = sideways_fit([w], ground)
            local[k] = None if here is None else round(here["up_m"] - out["shift_m"], 2)
    out["left_over_by_5_km"] = local
    return out


# --- the copy test --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Raster:
    """A raw 30 m model on its own grid, to be brought to any cell in the usual ways."""

    z: F64
    west: float
    north: float
    step_x: float
    step_y: float
    epsg: int

    def at(self, x: F64, y: F64, how: str, *, epsg: int) -> F64:
        from pyproj import Transformer

        if self.epsg != epsg:
            x, y = Transformer.from_crs(epsg, self.epsg, always_xy=True).transform(x, y)
        col = (np.asarray(x) - self.west) / self.step_x - 0.5
        row = (self.north - np.asarray(y)) / self.step_y - 0.5
        if how in ("b-spline", "spline"):
            return self._spline(row, col, smooth=how == "b-spline")
        if how == "nearest":
            return self._take(np.floor(row + 0.5), np.floor(col + 0.5))
        r0, c0 = np.floor(row), np.floor(col)
        out = np.zeros(row.shape)
        for i, wr in enumerate(_weights(row - r0, how)):
            for j, wc in enumerate(_weights(col - c0, how)):
                k = {"cubic": 1, "lanczos": 2}.get(how, 0)
                out = out + wr * wc * self._take(r0 + i - k, c0 + j - k)
        return out

    def _spline(self, row: F64, col: F64, *, smooth: bool) -> F64:
        """A cubic spline through the cells, or GDAL's `cubicspline`, which smooths them."""
        from scipy.ndimage import map_coordinates, spline_filter

        if not row.size:
            return np.zeros(row.shape)
        pad = 12
        rows = slice(max(0, int(row.min()) - pad), int(row.max()) + pad)
        cols = slice(max(0, int(col.min()) - pad), int(col.max()) + pad)
        part = self.z[rows, cols]
        if part.size == 0 or not np.isfinite(part).all():
            return np.full(row.shape, np.nan)
        knots = part if smooth else spline_filter(part, order=3, mode="mirror")
        at = [row - rows.start, col - cols.start]
        out = map_coordinates(knots, at, order=3, prefilter=False, mode="constant", cval=np.nan)
        return np.asarray(out, dtype=np.float64)

    def _take(self, row: F64, col: F64) -> F64:
        r, c = row.astype(np.int64), col.astype(np.int64)
        ok = (r >= 0) & (r < self.z.shape[0]) & (c >= 0) & (c < self.z.shape[1])
        return np.where(ok, self.z[np.where(ok, r, 0), np.where(ok, c, 0)], np.nan)


def _weights(t: F64, how: str) -> list[F64]:
    """Bilinear, Lanczos over six cells, or the cubic convolution of GDAL (a = -0.5)."""
    if how == "lanczos":
        raw = [np.sinc(t - k) * np.sinc((t - k) / 3.0) for k in range(-2, 4)]
        total = np.sum(raw, axis=0)
        return [w / total for w in raw]
    if how == "bilinear":
        return [1.0 - t, t]
    return [
        -0.5 * t**3 + t**2 - 0.5 * t,
        1.5 * t**3 - 2.5 * t**2 + 1.0,
        -1.5 * t**3 + 2.0 * t**2 + 0.5 * t,
        0.5 * t**3 - 0.5 * t**2,
    ]


def _medians(rows: F64) -> F64:
    """The median of each row without its gaps; sorting puts NaN last."""
    ordered = np.sort(rows, axis=1)
    count = np.isfinite(rows).sum(axis=1)
    at = np.arange(len(rows))
    return np.asarray((ordered[at, (count - 1) // 2] + ordered[at, count // 2]) / 2.0)


def even_boxes(d: F64) -> BOOL:
    """Amendment 2: boxes of 10 by 10 cells whose difference to a source spreads under 0.5 m."""
    out = np.zeros(d.shape, dtype=bool)
    if min(d.shape) < COPY_BOX:
        return out
    view = np.lib.stride_tricks.sliding_window_view(d, (COPY_BOX, COPY_BOX))[::2, ::2]
    total = np.pad(np.isfinite(d).astype(np.int64).cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    k = COPY_BOX
    count = total[k:, k:] - total[:-k, k:] - total[k:, :-k] + total[:-k, :-k]
    enough = count[::2, ::2] >= COPY_BOX_VALID
    at = np.argwhere(enough)
    if not at.size:
        return out
    boxes = view[enough].reshape(len(at), -1)
    wide = 1.4826 * _medians(np.abs(boxes - _medians(boxes)[:, None]))
    for r, c in at[wide < rules.COPY_SPREAD_M] * 2:
        out[r : r + COPY_BOX, c : c + COPY_BOX] = True
    return out & np.isfinite(d)


def even_patches(d: F64) -> BOOL:
    """Amendment 3: patches of neighbouring cells whose difference to a source hardly changes.

    Two neighbours are linked when their differences lie within 5 cm. A patch of at least 12
    linked cells repeats the source. It finds a fill three cells wide, which no box sees.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    number = np.arange(d.size).reshape(d.shape)
    pairs = []
    h, w = d.shape
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        here = (slice(0, h - dr), slice(max(0, -dc), w - max(0, dc)))
        there = (slice(dr, h), slice(max(0, dc), w - max(0, -dc)))
        with np.errstate(invalid="ignore"):
            link = np.abs(d[here] - d[there]) <= LINK_M
        pairs.append(np.column_stack([number[here][link], number[there][link]]))
    p = np.vstack(pairs)
    if not len(p):
        return np.zeros(d.shape, dtype=bool)
    graph = coo_matrix((np.ones(len(p)), (p[:, 0], p[:, 1])), shape=(d.size, d.size))
    _, label = connected_components(graph, directed=False)
    size = np.bincount(label)
    return np.asarray((size[label] >= LINK_CELLS).reshape(d.shape) & np.isfinite(d))


def best_offset(
    z: F64, x: F64, y: F64, source: Raster, how: str, *, epsg: int
) -> tuple[float, float]:
    """Where a source would have to be laid for these cells to repeat it, within 15 m."""
    _, dx, dy = _offset_from(z, x, y, source, how, epsg=epsg)
    return dx, dy


def _offset_from(
    z: F64, x: F64, y: F64, source: Raster, how: str, *, epsg: int
) -> tuple[float, float, float]:
    """One descent: what is left over (the 40th percentile: some cells are real), and where."""
    dx = dy = 0.0
    use = np.isfinite(z)
    over = np.inf
    for turn in range(20):
        if use.sum() < LINK_CELLS:
            break
        at = [
            source.at(x[use] - dx + a, y[use] - dy + b, how, epsg=epsg)
            for a, b in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
        ]
        d = z[use] - at[0]
        ok = np.isfinite(d) & np.isfinite(at[1]) & np.isfinite(at[2])
        if ok.sum() < LINK_CELLS:
            break
        design = np.column_stack([at[0] - at[1], at[0] - at[2], np.ones(d.size)])
        weight = np.ones(d.size)
        for _ in range(6):  # the cells that are no copy must not pull the fit
            w = np.where(ok, weight, 0.0)[:, None]
            coef, *_ = np.linalg.lstsq(design[ok] * w[ok], d[ok] * w[ok, 0], rcond=None)
            left = np.abs(d - design @ coef)
            if turn < 6:
                weight = np.sqrt(1.0 / np.maximum(left, 0.02))
            else:  # then only the half that fits best, which are copies if there are any
                weight = (left <= np.median(left[ok])).astype(np.float64)
        dx, dy = (
            float(np.clip(v + np.clip(c, -5.0, 5.0), -OFF_MAX_M, OFF_MAX_M))
            for v, c in ((dx, coef[0]), (dy, coef[1]))
        )
        over = float(np.percentile(left[ok], 40))
        if turn > 6 and (np.hypot(coef[0], coef[1]) < 0.01 or (turn > 8 and over > 0.25)):
            break  # found, or plainly no copy
    return over, dx, dy


def floor_patches(w: Window, s: F64, n: F64, source: Raster, how: str, *, epsg: int) -> BOOL:
    """Even patches at the floor for a source that was laid some metres off its place.

    For each 300 m of river the cells within 16 m of the line say where the source would have to
    lie; then the source is compared there.
    """
    out = np.zeros(w.z.shape, dtype=bool)
    floor = np.abs(n) < FLOOR_M
    for k in np.unique(s[floor] // FLOOR_PIECE_M):
        here = floor & (s // FLOOR_PIECE_M == k)
        r, c = np.nonzero(here)
        box = (slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1))
        dx, dy = best_offset(w.z[here], w.x[here], w.y[here], source, how, epsg=epsg)
        d = w.z[box] - source.at(w.x[box] - dx, w.y[box] - dy, how, epsg=epsg)
        out[box] |= even_patches(d) & (np.abs(n[box]) < rules.BELT_M)
    return out


def straight(z: F64) -> BOOL:
    """Where the surface is made of straight pieces, as one drawn out of coarser cells is.

    A cell counts if it lies within 3 cm of the line between its neighbours along a row or a
    column; a place counts if 7 of 25 cells do. It needs no source, so it also speaks about
    models that are not held, such as ASTER GDEM, and about plain interpolation.
    """
    from scipy.ndimage import maximum_filter, uniform_filter

    bend = np.full((2, *z.shape), np.nan)
    bend[0][:, 1:-1] = z[:, 2:] - 2 * z[:, 1:-1] + z[:, :-2]
    bend[1][1:-1] = z[2:] - 2 * z[1:-1] + z[:-2]
    with np.errstate(invalid="ignore"):
        line = (np.abs(bend) < STRAIGHT_M).any(axis=0)
    share = uniform_filter(line.astype(np.float64), STRAIGHT_BOX, mode="constant")
    dense = share * STRAIGHT_BOX**2 > STRAIGHT_COUNT - 0.5
    return np.asarray(maximum_filter(dense & line, 3) & line | dense) & np.isfinite(z)


def copied_cells(
    w: Window,
    s: F64,
    n: F64,
    sources: dict[str, Raster],
    offsets: list[tuple[float, float]],
    *,
    epsg: int,
) -> tuple[BOOL, dict[str, Any]]:
    """Cells near the river that repeat a 30 m model, or look drawn out of coarser cells."""
    belt, away = np.abs(n) < rules.BELT_M, np.isnan(n) | (np.abs(n) >= NEAR_LINE_M)
    out = np.zeros(w.z.shape, dtype=bool)
    note: dict[str, Any] = {}
    r, c = np.nonzero(belt)
    if not r.size:
        return out, note
    box = (slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1))
    z = np.where(belt, w.z, np.nan)[box]
    near = np.isfinite(z)
    for name, source in sources.items():
        hit = np.zeros(z.shape, dtype=bool)
        for dx, dy in offsets:
            for how in HOWS:
                d = np.full(z.shape, np.nan)
                d[near] = z[near] - source.at(
                    w.x[box][near] - dx, w.y[box][near] - dy, how, epsg=epsg
                )
                hit |= even_boxes(d) | even_patches(d)
        hit |= floor_patches(w, s, n, source, "cubic", epsg=epsg)[box]
        if hit.any():
            note[name] = int(hit.sum())
        out[box] |= hit
    drawn = straight(w.z)
    elsewhere = away & np.isfinite(w.z)
    usual = float(drawn[elsewhere].mean()) if elsewhere.any() else 1.0
    note["straight_share_away_from_the_river"] = round(usual, 4)
    if usual <= STRAIGHT_ELSEWHERE:
        hit = drawn & belt
        if hit.any():
            note["drawn_out_of_coarser_cells"] = int(hit.sum())
        out |= hit
    else:
        note["straight_test"] = "cannot tell: the unit is as smooth on open slopes"
    return out, note


# --- mapped works ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Works:
    """Pieces of the river near a mapped dam, weir or hydropower site, and near a bridge."""

    dam: BOOL
    bridge: BOOL
    names: dict[int, list[str]] = field(default_factory=dict)


def flag_works(found: Iterable[tuple[str, str, float, float]], bins: int, bin_m: float) -> Works:
    """`found` holds name, kind, distance along the river and offset from it."""
    dam, bridge = np.zeros(bins, dtype=bool), np.zeros(bins, dtype=bool)
    names: dict[int, list[str]] = defaultdict(list)
    middle = (np.arange(bins) + 0.5) * bin_m
    for name, kind, s, n in found:
        if kind == "bridge":
            if abs(n) > BRIDGE_OFF_M:
                continue
            hit = np.abs(np.arange(bins) - int(s // bin_m)) <= 1
            bridge |= hit
        else:
            if abs(n) > WORKS_OFF_M:
                continue
            hit = (middle - s >= -WORKS_UP_M) & (middle - s <= WORKS_DOWN_M)
            dam |= hit
        for b in np.flatnonzero(hit):
            names[int(b)].append(name)
    return Works(dam, bridge, dict(names))


def load_works(repo: Path, frame: Any) -> Works:
    """The committed extract the beds use, and the map as it stood before the event."""
    from serac.models.runout import bed_layers

    found = [
        (w.name or w.structure_id, w.kind, w.chainage_m, w.offset_m)
        for w in bed_layers.load_structures(
            repo / bed_layers.OSM_FIXTURE, frame, max_offset_m=WORKS_OFF_M
        )
    ]
    for w in json.loads((repo / WORKS_FILE).read_text())["works"]:
        found.append((f"{w['kind']} {w['osm']}", w["kind"], w["chainage_m"], w["offset_m"]))
    return flag_works(found, rules.BINS, rules.BIN_M)


# --- from windows to readings ---------------------------------------------------------------------


@dataclass
class Unit:
    """One strip, mosaic tile or scan: its day, its tie, and its floor readings."""

    name: str
    day: str | None
    tie: dict[str, Any]
    readings: list[dict[str, Any]] = field(default_factory=list)
    copies: list[dict[str, Any]] = field(default_factory=list)


def along_river(w: Window, frame: Any, tree: Any) -> tuple[F64, F64]:
    """Distance along the river and offset of each cell within 400 m of it; NaN elsewhere."""
    s, n = np.full(w.z.shape, np.nan), np.full(w.z.shape, np.nan)
    far, _ = tree.query(
        np.column_stack([w.x.ravel(), w.y.ravel()]), distance_upper_bound=NEAR_LINE_M
    )
    near = np.isfinite(far).reshape(w.z.shape)
    s[near], n[near] = frame.inverse(w.x[near], w.y[near])
    return s, n


def read_unit(
    windows: list[Window],
    ground: Ground,
    frame: Any,
    sources: dict[str, Raster],
    *,
    epsg: int,
    scan: bool = False,
) -> Unit:
    """Tie a unit on open ground, drop copied cells, then read its floor."""
    from scipy.spatial import cKDTree

    tied = (tie_scan if scan else tie_unit)(windows, ground)
    unit = Unit(windows[0].unit, windows[0].day, tied)
    if unit.tie.get("stop"):
        raise SystemExit(f"{unit.name}: {unit.tie['why']} Nothing was written (PLAN section 4).")
    if not unit.tie["tied"]:
        return unit
    tree = cKDTree(np.asarray(frame.points))
    fit = unit.tie["sideways"]
    offsets = [(0.0, 0.0)]
    if fit["sideways_m"] >= 1.0:
        offsets.append((fit["east_m"], fit["north_m"]))
    for w in windows:
        off = 0.0 if scan else unit.tie["left_over_by_5_km"][int(w.km_from // 5)]
        if off is None or abs(off) > SLOPES_AGREE_M:
            why = "its height cannot be checked here" if off is None else "over 5 m off here"
            unit.copies.append({"km_from": w.km_from, "dropped": why})
            continue
        s, n = along_river(w, frame, tree)
        copied, note = copied_cells(w, s, n, sources, offsets, epsg=epsg)
        unit.copies.append({"km_from": w.km_from, **note})
        z = np.where(copied, np.nan, w.z) - unit.tie["shift_m"]
        rows = lay(replace(w, z=z), s, n, ground, frame)
        unit.readings += [r for r in rows if w.km_from <= r["km"] < w.km_to]
    unit.readings.sort(key=lambda r: int(r["bin"]))
    return unit


def lay(w: Window, s: F64, n: F64, ground: Ground, frame: Any) -> list[dict[str, Any]]:
    """The rules' floor readings of one window that is tied already."""
    r, c = np.nonzero(np.abs(n) < 2 * rules.BELT_M)
    if not r.size:
        return []
    box = (slice(max(0, r.min() - 4), r.max() + 5), slice(max(0, c.min() - 4), c.max() + 5))
    z = w.z[box]
    col = np.floor((w.x[box] - ground.x_min) / ground.res).astype(np.int64)
    row = np.floor((ground.y_max - w.y[box]) / ground.res).astype(np.int64)
    means = rules.coarse_floor(z, col, row, (ground.res / w.cell_m) ** 2)
    coarse = []
    if means:
        key = np.asarray(list(means), dtype=np.float64)
        cs, cn = frame.inverse(
            ground.x_min + (key[:, 0] + 0.5) * ground.res,
            ground.y_max - (key[:, 1] + 0.5) * ground.res,
        )
        coarse = list(zip(cs.tolist(), cn.tolist(), means.values(), strict=True))
    out: list[dict[str, Any]] = rules.read_bins(z, s[box], n[box], w.cell_m, coarse)
    return out


# --- verdicts -------------------------------------------------------------------------------------


def bins_of(place: dict[str, Any]) -> tuple[int, int]:
    """First and last 60 m piece of a place."""
    first = int(np.floor(place["km_from"] * 1000.0 / rules.BIN_M + 1e-6))
    last = int(np.ceil(place["km_to"] * 1000.0 / rules.BIN_M - 1e-6)) - 1
    return first, max(first, last)


def without(readings: list[dict[str, Any]], flagged: BOOL) -> list[dict[str, Any]]:
    return [r for r in readings if not flagged[r["bin"]]]


def judge_bed(
    units: list[Unit], floors: dict[str, F64], bed: str, place: dict[str, Any], works: Works
) -> dict[str, Any]:
    """The finding for one bed at one place, at each grid, without and with mapped works."""
    first, last = bins_of(place)
    days = {u.name: u.day for u in units}
    out: dict[str, Any] = {}
    holes = {}
    for u in units:
        holes[u.name] = np.zeros_like(works.dam)
        around = [r for r in u.readings if first - 30 <= r["bin"] <= last + 30]
        holes[u.name][sorted(rules.in_holes(around))] = True
    for grid in rules.GRIDS:
        floor = floors[f"{bed}_{grid}"]
        for label, flagged in (
            (str(grid), works.dam | works.bridge),
            (f"{grid}_with_works", np.zeros_like(works.dam)),
        ):
            found = {}
            for u in units:
                value = rules.witness(
                    without(u.readings, flagged | holes[u.name]),
                    floor,
                    first,
                    last,
                    u.tie.get("spread_m", 0.0),
                )
                if value is not None:
                    found[u.name] = value
            verdict, reason = rules.verdict_bed(rules.one_per_day(found, days))
            out[label] = {"verdict": verdict, "reason": reason, "witnesses": found}
    said = [out[str(g)]["verdict"] for g in rules.GRIDS]
    same = said[0] == said[1]
    out["verdict"] = said[0] if same else None
    out["reason"] = (
        out[str(rules.GRIDS[0])]["reason"]
        if same
        else "; ".join(f"at {g} m: {v or 'null'}" for g, v in zip(rules.GRIDS, said, strict=True))
    )
    return out


def judge_barrier(units: list[Unit], place: dict[str, Any], works: Works) -> dict[str, Any]:
    """`false`, `real` or `unknown`. Real needs the rise away from every mapped work."""
    first, last = bins_of(place)
    days = {u.name: u.day for u in units}
    found: dict[str, Any] = {}
    said: dict[str, tuple[str, str]] = {}
    for label, flagged in (
        ("no dam", works.dam),
        ("no works", works.dam | works.bridge),
    ):
        rises = {u.name: rules.rise(without(u.readings, flagged), first, last) for u in units}
        rises = {k: v for k, v in rises.items() if v["seen_bins"]}
        said[label] = rules.verdict_barrier(rises, days)
        found[label] = rises
    verdict, reason = said["no works"]
    if said["no dam"][0] == "false":
        verdict, reason = said["no dam"]  # a bridge deck only raises: falling through stands
    out = {"verdict": verdict, "reason": reason, "units": found["no dam"]}
    if verdict == "real":
        out["look_at_it"] = (
            "A roof or deck over 120 m of river that no map shows, or a snow cone that lasts all "
            "year, looks the same. A person should look at a picture of this place."
        )
    return out


def judge(
    places: list[dict[str, Any]], units: list[Unit], floors: dict[str, F64], works: Works
) -> list[dict[str, Any]]:
    """Every place for both beds, and every barrier."""
    out = []
    for place in places:
        first, last = bins_of(place)
        near = sorted({v for b in range(first, last + 1) for v in works.names.get(b, [])})
        row: dict[str, Any] = {k: place[k] for k in ("id", "kind", "km_from", "km_to")}
        row["mapped_works"] = near
        for bed in rules.BEDS:
            row[bed] = judge_bed(units, floors, bed, place, works)
        if place["kind"] == "barrier":
            row["barrier"] = judge_barrier(units, place, works)
        out.append(row)
    return out


def not_r3a(units: list[Unit], floors: dict[str, F64]) -> dict[str, Any]:
    """R3a's statistic on the seen floors, for information: it is **not R3a** (PLAN section 9)."""
    out = {}
    for bed in rules.BEDS:
        for grid in rules.GRIDS:
            per_km: dict[int, list[float]] = defaultdict(list)
            for u in units:
                for r in u.readings:
                    gap = float(floors[f"{bed}_{grid}"][r["bin"]]) - r["fine"]
                    if u.day and r["seen"] and np.isfinite(gap):
                        per_km[int(r["km"])].append(gap)
            a = np.abs([np.median(v) for v in per_km.values()])
            out[f"{bed}_{grid}"] = {
                "km_with_a_seen_floor": int(a.size),
                "median_abs_m": round(float(np.median(a)), 2) if a.size else None,
                "share_within_15_m": round(float((a <= rules.LIMIT_M).mean()), 3)
                if a.size
                else None,
            }
    return out


# --- the real run ---------------------------------------------------------------------------------


def need(path: Path, how: str) -> Path:
    if not path.exists():
        raise SystemExit(f"{path.name} is not there. First run: {how}")
    return path


def real_ground(repo: Path, work: Path, geoid: Geoid) -> Ground:
    """GLO-30, its masks and the ICESat-2 ground points already held."""
    from pyproj import Transformer

    levels = rules.script(repo, "river_levels_report")
    report = rules.script(repo, "runout_bed_report")
    grid, _, _ = report.grid_and_frame(repo, 30.0, corridor_window=False)
    file = need(
        work / "layers_30.npz", "scripts/bed_evidence_answer.py, which runs every step in order"
    )
    layers = np.load(file)
    rows = []
    to_utm = Transformer.from_crs(4326, rules.EPSG, always_xy=True)
    for day, _, _, _, points in levels.atl08_points(repo):
        p = points[points[:, 2] < HIGHEST_M] if len(points) else points
        if not len(p) or day >= EVENT_DAY:
            continue
        x, y = to_utm.transform(p[:, 1], p[:, 0])
        h = to_egm2008(p[:, 2], "ellipsoid", geoid.height(p[:, 0], p[:, 1]))
        rows.append(np.column_stack([x, y, h, p[:, 3]]))
    return Ground(
        x_min=float(grid.x_min),
        y_max=float(grid.y_max),
        res=30.0,
        glo=layers["glo"].astype(np.float64),
        flm=layers["flm"],
        hem=layers["hem"].astype(np.float64),
        s=layers["s"],
        n=layers["n"],
        laser=np.vstack(rows) if rows else np.zeros((0, 4)),
    )


def real_sources(repo: Path, dem: Path, box: tuple[float, float, float, float]) -> dict[str, Any]:
    """GLO-30, SRTM and AW3D30 on their own grids, cut to the corridor's box."""
    import rasterio
    from rasterio.merge import merge

    from serac.domain.manifest import DataSource
    from serac.models.runout import bed_layers

    files = {
        "glo30": [dem / "glo30_crop.tif" if dem.is_dir() else dem],
        "srtm": bed_layers.ledgered_tiles(repo, DataSource.dem_srtm_gl1, rules.AOI),
        "aw3d30": bed_layers.ledgered_tiles(repo, DataSource.dem_aw3d30, rules.AOI),
    }
    out = {}
    for name, paths in files.items():
        opened = [rasterio.open(p) for p in paths]
        try:
            data, t = merge(opened, bounds=box)
            nodata, crs = opened[0].nodata, opened[0].crs
        finally:
            for src in opened:
                src.close()
        z = data[0].astype(np.float64)
        if nodata is not None:
            z[data[0] == nodata] = np.nan
        out[name] = Raster(z, t.c, t.f, t.a, -t.e, int(crs.to_epsg()))
    return out


def run(
    args: Any, paths: list[Path], scans: list[Path], places: list[dict[str, Any]]
) -> dict[str, Any]:
    """Every held window and scan, from the file to a verdict for each place. Writes nothing."""
    from serac.models.runout.corridor import load_frame

    repo: Path = args.repo
    if args.work is None or args.dem is None:
        raise SystemExit("8 m windows are held: `heights` now needs --dem and --work")
    floors = dict(
        np.load(
            need(
                args.work / "bed_evidence_floors.npz",
                "scripts/bed_evidence_answer.py, which runs every step in order",
            )
        )
    )
    geoid = Geoid.of(repo)
    frame = load_frame(repo / "data" / "aoi" / rules.AOI, rules.EPSG)
    ground = real_ground(repo, args.work, geoid)
    sources = real_sources(repo, args.dem, (84.9, 27.73, 85.54, 28.4))
    works = load_works(repo, frame)
    by_unit: dict[str, list[Path]] = defaultdict(list)
    for p in paths:
        by_unit[re.sub(r"_km[\d.]+$", "", p.stem)].append(p)
    units = []
    for name, files in sorted(by_unit.items()):
        windows = [read_window(p, geoid, epsg=rules.EPSG) for p in sorted(files)]
        units.append(read_unit(windows, ground, frame, sources, epsg=rules.EPSG))
        last = units[-1]
        rules.say(name, "tied" if last.tie["tied"] else last.tie["why"], len(last.readings))
    for p in scans:
        spec = importlib.util.spec_from_file_location(
            "bed_evidence_points", Path(__file__).with_name("bed_evidence_points.py")
        )
        assert spec is not None and spec.loader is not None
        sys.modules.setdefault("bed_evidence_windows", sys.modules[__name__])
        points = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(points)
        window = points.scan_window(
            np.loadtxt(p, usecols=(0, 1, 2)), p.stem, geoid, epsg=rules.EPSG
        )
        units.append(read_unit([window], ground, frame, sources, epsg=rules.EPSG, scan=True))
    return {
        "windows_held": len(paths),
        "scans_held": len(scans),
        "units": [
            {"unit": u.name, "day": u.day, "tie": u.tie, "copy_test": u.copies,
             "readings": len(u.readings), "floors_seen": sum(r["seen"] for r in u.readings)}
            for u in units
        ],
        "places": judge(places, units, floors, works),
        "not_r3a": not_r3a(units, floors),
        "recommended_bed": None,
    }  # fmt: skip
