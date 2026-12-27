"""One benchmark member: from an event's inputs to the grids the scores are taken from.

The solver is asked for one thing it does not report itself. Its arrival time is the first
moment a cell passes its 2 cm dry depth; the protocol's is the first moment at 0.5 m, with 0.1
and 1.0 m as sensitivities. `FirstWet` records those as the run goes.

The domain is the whole terrain window. It is never cut to the path the event took, because that
is an outcome. Every edge is open, and a run that reaches one is counted by rule R1. Where and when
such a run would have stopped is not known, so its reach and its duration are infinite and never
those of the place it left from.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree

from serac.adapters.eo.cog_window import GridWindow, read_grid
from serac.benchmark.emplace import (
    EmplacementError,
    refine,
    scale_to_volume,
    uniform_release,
    vertical_depth,
)
from serac.benchmark.inference import Members
from serac.benchmark.packs import EventInputs, PackError, Quantity
from serac.benchmark.profile import TracedPath, read_path
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.solver import RunResult, VoellmySolver
from serac.models.runout.terrain import (
    EROSION_MAX_DEPTH_M,
    EROSION_OFFSET_SCALE_M,
    EROSION_SLOPE_CUTOFF_DEG,
    slope_degrees,
)

F64 = NDArray[np.float64]
F32 = NDArray[np.float32]
BOOL = NDArray[np.bool_]

WET_DEPTHS_M = (0.5, 0.1, 1.0)
"""The registered threshold first, then the two sensitivities."""
CRITICAL_SHEAR_PA = 500.0
DEFAULT_ICE_FRACTION = 0.5
TRANSECT_READINGS = 5


class FirstWet:
    """Solver observer: when each cell first reached each depth. NaN means never."""

    def __init__(self, initial_depth: F64, thresholds_m: tuple[float, ...] = WET_DEPTHS_M) -> None:
        self.thresholds_m = thresholds_m
        self.times = [np.where(initial_depth >= d, 0.0, np.nan) for d in thresholds_m]

    def __call__(self, t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        # Flow covers little of a grid that is wide enough not to steer it, so only wet cells are
        # looked at.
        deep = np.nonzero(h >= min(self.thresholds_m))
        h_deep = h[deep]
        for depth, times in zip(self.thresholds_m, self.times, strict=True):
            new = np.isnan(times[deep]) & (h_deep >= depth)
            times[deep[0][new], deep[1][new]] = t


@dataclass(frozen=True)
class Site:
    """An event's inputs laid out on the solver grid, ready to run any member."""

    inputs: EventInputs
    window: GridWindow
    bed: F64
    """Ground under the release, no-data cells filled so that they are never the lowest."""
    domain: BOOL
    edge: BOOL
    """Cells at the rim of the terrain, where flow leaves."""
    lake: BOOL
    erodible: F64
    release_shape: F64
    """Vertical depth of the published release, before scaling to a member's volume."""
    chainage_m: F64
    offset_m: F64
    """Distance along and away from the flow path, for every cell."""

    @property
    def cell_m(self) -> float:
        return self.window.cell


def build_site(root: Path, inputs: EventInputs, *, refinement: int = 1) -> Site:
    """Lay out the event on its own grid, or on one `refinement` times finer."""
    if inputs.blockers:
        raise PackError(f"{inputs.event_id} cannot be run: " + "; ".join(inputs.blockers))
    surface, window = read_grid(_checked(root, inputs.terrain.path, inputs.terrain.sha256))
    if refinement > 1:
        surface = _refine_surface(surface, refinement)
        window = GridWindow(
            window.epsg,
            window.west,
            window.north,
            window.cell / refinement,
            window.width * refinement,
            window.height * refinement,
        )
    domain = np.isfinite(surface)
    rim = _next_to(~np.pad(domain, 1))[1:-1, 1:-1] & domain
    filled = np.where(domain, surface, np.nanmax(surface) + 1000.0)
    shape = _release_shape(root, inputs, domain & ~rim, window, refinement)
    if inputs.terrain.includes_release:
        filled = filled - shape
    lake = np.zeros_like(domain)
    if inputs.sink is not None:
        lake = domain & (filled <= inputs.sink.max_elevation_m)
    traced = load_path(root, inputs)
    path_window = _path_window(inputs)
    line = np.stack(
        [
            path_window.west + (traced.x_cells + 0.5) * path_window.cell,
            path_window.north - (traced.y_cells + 0.5) * path_window.cell,
        ],
        axis=1,
    )
    rows, cols = np.indices(filled.shape)
    centres = np.stack(
        [
            window.west + (cols.ravel() + 0.5) * window.cell,
            window.north - (rows.ravel() + 0.5) * window.cell,
        ],
        axis=1,
    )
    offset, chainage = along_path(line, traced.profile.chainage_m, centres)
    offset, chainage = offset.reshape(filled.shape), chainage.reshape(filled.shape)
    slope = slope_degrees(filled, window.cell)
    mantle = (
        EROSION_MAX_DEPTH_M
        * np.clip(1.0 - slope / EROSION_SLOPE_CUTOFF_DEG, 0.0, 1.0)
        * np.exp(-0.5 * (offset / EROSION_OFFSET_SCALE_M) ** 2)
    )
    return Site(
        inputs,
        window,
        filled,
        domain,
        rim,
        lake,
        np.where(domain & ~lake, mantle, 0.0),
        shape,
        chainage,
        offset,
    )


def along_path(line: F64, chainage_m: F64, points: F64) -> tuple[F64, F64]:
    """How far each point is from the path, and the chainage of the nearest place on it.

    That place is found on the line itself and not among its vertices. Vertices are one cell of the
    path's own terrain apart, so on a finer grid whole bands of chainage would belong to no cell,
    and a transect in such a band would never see an arrival.
    """
    _, nearest = cKDTree(line).query(points)
    offset = np.full(points.shape[0], np.inf)
    along = np.zeros(points.shape[0])
    for first in (nearest - 1, nearest):
        a = np.clip(first, 0, line.shape[0] - 2)
        step = line[a + 1] - line[a]
        square = np.maximum((step**2).sum(axis=1), 1e-12)
        share = np.clip(((points - line[a]) * step).sum(axis=1) / square, 0.0, 1.0)
        away = np.hypot(*(points - line[a] - share[:, None] * step).T)
        here = chainage_m[a] + share * (chainage_m[a + 1] - chainage_m[a])
        along = np.where(away < offset, here, along)
        offset = np.minimum(away, offset)
    return offset, along


def load_path(root: Path, inputs: EventInputs) -> TracedPath:
    window = _path_window(inputs)
    file = _checked(root, inputs.flow_path.path, inputs.flow_path.sha256)
    return read_path(file, window.west, window.north, window.cell)


def _path_window(inputs: EventInputs) -> GridWindow:
    terrain = inputs.path_terrain
    west, south, east, north = terrain.bounds
    return GridWindow(
        terrain.epsg,
        west,
        north,
        terrain.cell_m,
        round((east - west) / terrain.cell_m),
        round((north - south) / terrain.cell_m),
    )


def _checked(root: Path, relative: str, sha256: str) -> Path:
    from serac.adapters.storage.manifest_ledger import sha256_of_file

    path = root / relative
    if not path.is_file():
        raise PackError(f"{relative} is not here; see data/benchmark/runout/README.md")
    found = sha256_of_file(path)
    if found != sha256:
        raise PackError(f"{relative} hashes to {found}, not the {sha256} its pack was built on")
    return path


def _next_to(mask: BOOL) -> BOOL:
    out = np.zeros_like(mask)
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def _refine_surface(surface: F64, factor: int) -> F64:
    """Bilinear, so a half-cell rerun has a finer slope and not a staircase."""
    from scipy.ndimage import map_coordinates

    rows, cols = surface.shape
    r = (np.arange(rows * factor) + 0.5) / factor - 0.5
    c = (np.arange(cols * factor) + 0.5) / factor - 0.5
    grid = np.meshgrid(r, c, indexing="ij")
    fine: F64 = map_coordinates(surface, grid, order=1, mode="nearest")
    return fine


def _release_shape(
    root: Path, inputs: EventInputs, open_cells: BOOL, window: GridWindow, refinement: int
) -> F64:
    """The published release as an upright thickness in metres, whichever way it was published.

    `build_site` digs this out of a surface that still holds the release, so it may not be a mask.
    """
    release = inputs.release
    if release.grid is not None:
        depth, grid = read_grid(_checked(root, release.grid.path, release.grid.sha256))
        depth = np.nan_to_num(depth)
        if release.grid.slope_normal:
            surface, _ = read_grid(root / inputs.terrain.path)
            depth = vertical_depth(depth, surface, grid.cell)
        depth = refine(depth, refinement) if refinement > 1 else depth
        if depth.shape != open_cells.shape:
            raise EmplacementError("the release grid and the terrain are on different grids")
        return depth
    if release.outline_path is None or release.outline_sha256 is None:
        raise PackError(f"{inputs.event_id}: {release.missing}")
    import geopandas as gpd
    from rasterio.features import geometry_mask

    outline = _checked(root, release.outline_path, release.outline_sha256)
    shapes = gpd.read_file(outline).to_crs(window.epsg)
    inside = ~geometry_mask(list(shapes.geometry), open_cells.shape, window.transform)
    return uniform_release(inside, release.volume_m3.middle, window.cell, open_cells)


# -- one run ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class MemberResult:
    """What is kept of one run: enough for every score at every wet depth, and no more."""

    max_depth: F32
    final_depth: F32
    first_wet: tuple[F32, ...]
    """One grid per entry of `WET_DEPTHS_M`."""
    end_s: float
    hit_time_limit: bool
    mass_error: float

    def save(self, path: Path, parameters: F64) -> None:
        """Write the run with the parameters it was made from (`Members.parameters`)."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            np.savez_compressed(
                fh,
                max_depth=self.max_depth,
                final_depth=self.final_depth,
                first_wet=np.stack(self.first_wet),
                meta=np.array([self.end_s, float(self.hit_time_limit), self.mass_error]),
                parameters=parameters,
            )

    @classmethod
    def load(cls, path: Path) -> MemberResult:
        with np.load(path, allow_pickle=False) as data:
            meta = data["meta"]
            return cls(
                data["max_depth"],
                data["final_depth"],
                tuple(data["first_wet"]),
                float(meta[0]),
                bool(meta[1]),
                float(meta[2]),
            )


def saved_parameters(path: Path) -> F64:
    """The parameters a run on disk was made from."""
    with np.load(path, allow_pickle=False) as data:
        out: F64 = data["parameters"]
        return out


Simulator = Callable[[Site, Members, int], MemberResult]
"""(site, members, index) -> result. The runner takes one, so tests need not run the solver."""


def prepare(site: Site, members: Members, index: int) -> tuple[VoellmySolver, F64]:
    """The solver and the starting depth of one member, not yet run.

    `scripts/runout_benchmark_cost.py` times this very set-up on synthetic ground.
    """
    volume = site.inputs.release.volume_m3.middle * float(np.exp(members.ln_volume_factor[index]))
    open_cells = site.domain & ~site.edge
    initial = scale_to_volume(site.release_shape, volume, site.cell_m, open_cells)
    rock = site.inputs.release.rock_fraction
    held = site.bed[initial > 0]
    solver = VoellmySolver(
        bed=site.bed,
        domain_mask=site.domain,
        outflow_mask=site.edge | site.lake,
        erodible_depth=site.erodible,
        parameters=VoellmyParameters(
            release_volume_m3=volume,
            ice_fraction=DEFAULT_ICE_FRACTION if rock is None else 1.0 - rock.middle,
            release_elevation_band_m=(float(held.min()), float(held.max()) + 1.0),
            entrainment_coefficient=float(members.entrainment[index]),
            mu=float(np.exp(members.ln_mu[index])),
            xi_m_s2=float(np.exp(members.ln_xi[index])),
            critical_shear_pa=CRITICAL_SHEAR_PA,
        ),
        settings=SolverSettings(resolution_m=site.cell_m, max_time_s=site.inputs.time_limit_s),
    )
    return solver, initial


def simulate(site: Site, members: Members, index: int) -> MemberResult:
    """Run the Voellmy solver for one member."""
    solver, initial = prepare(site, members, index)
    first_wet = FirstWet(initial)
    result: RunResult = solver.run(initial, observers=[first_wet])
    if result.flags.hit_step_limit:
        raise PackError(f"{site.inputs.event_id} member {index} ran out of steps, not of time")
    return MemberResult(
        result.max_depth.astype(np.float32),
        result.final_depth.astype(np.float32),
        tuple(times.astype(np.float32) for times in first_wet.times),
        float(result.time_s),
        bool(result.flags.hit_time_limit),
        float(result.flags.mass_error_relative),
    )


# -- reading endpoints off a run -------------------------------------------------------------------


def predict(
    site: Site,
    result: MemberResult,
    quantity: Quantity,
    *,
    transect_id: str | None = None,
    region_id: str | None = None,
    footprint: bool = False,
    wet_index: int = 0,
    counted: BOOL | None = None,
) -> F64:
    """The member's value of one observed quantity.

    `counted` marks the cells an area may include, where that is less than the whole region.

    An arrival comes back as several equally likely readings, one for each place the transect
    might be. Infinity means it never happened: never arrived, or still moving at the limit. A
    member that left the terrain has infinite reach, which the score reads as "past the window".
    Its end was not seen either, so its duration is infinite and its mean speed zero, as for a
    member still moving at the limit.
    """
    wet_m = WET_DEPTHS_M[wet_index]
    ever = result.max_depth >= wet_m
    if quantity is Quantity.arrival_s:
        if transect_id is None:
            raise ValueError("an arrival needs a transect")
        return _arrival(site, result.first_wet[wet_index], transect_id)
    left = touches_edge(site, result, wet_index)
    if quantity is Quantity.reach_km:
        return np.array([np.inf if left else _reach_km(site, ever)])
    end = np.inf if left or result.hit_time_limit else result.end_s
    if quantity is Quantity.duration_s:
        return np.array([end])
    if quantity is Quantity.speed_m_s:
        return np.array([1000.0 * _reach_km(site, ever) / end])
    if quantity is Quantity.area_km2:
        covered = ever if footprint else result.final_depth >= wet_m
        if counted is not None:
            covered = covered & counted
        return np.array([float((covered & region_cells(site, region_id)).sum()) * _km2(site)])
    raise ValueError(f"no member value is defined for {quantity.value}; it is descriptive")


def _km2(site: Site) -> float:
    return site.cell_m**2 / 1e6


def _reach_km(site: Site, wet: BOOL) -> float:
    on_path = wet & (site.offset_m <= 1.5 * site.cell_m)
    return float(site.chainage_m[on_path].max()) / 1000.0 if on_path.any() else 0.0


def grid_end_km(site: Site) -> float:
    """How far along the path flow can be followed before it leaves the terrain."""
    return _reach_km(site, site.domain & ~site.edge)


def _arrival(site: Site, first_wet: F32, transect_id: str) -> F64:
    transect = site.inputs.transect(transect_id)
    low, high = 1000.0 * transect.chainage_km.low, 1000.0 * transect.chainage_km.high
    at = low + (high - low) * (np.arange(TRANSECT_READINGS) + 0.5) / TRANSECT_READINGS
    near = site.offset_m <= transect.half_width_m
    out = []
    for chainage in at:
        times = first_wet[near & (np.abs(site.chainage_m - chainage) <= 0.75 * site.cell_m)]
        times = times[np.isfinite(times)]
        out.append(float(times.min()) if times.size else np.inf)
    return np.array(out)


def region_cells(site: Site, region_id: str | None) -> BOOL:
    """Land cells of a region; the lake is never land."""
    land = site.domain & ~site.lake
    if region_id is None:
        return land
    ceiling = site.inputs.region(region_id).max_elevation_m
    return land if ceiling is None else land & (site.bed <= ceiling)


def touches_edge(site: Site, result: MemberResult, wet_index: int = 0) -> bool:
    """Whether flow reached the rim of the terrain. The rim itself is emptied every step."""
    beside = _next_to(site.edge) & ~site.edge & site.domain
    return bool((result.max_depth[beside] >= WET_DEPTHS_M[wet_index]).any())


def summary(site: Site, result: MemberResult) -> dict[str, Any]:
    """A few numbers for a log line. None of them is compared with anything."""
    return {
        "end_s": round(result.end_s, 1),
        "hit_time_limit": result.hit_time_limit,
        "mass_error": result.mass_error,
        "touches_edge": touches_edge(site, result),
    }
