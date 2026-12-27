"""Steps 7 to 9: scores, baselines and rules, once the forecasts are on disk and hashed.

This is the only module that opens an observation file. `baseline_table` needs no simulation and
can be run at any time. `Evaluation` needs every unblocked event's members and refuses otherwise.

`registered_report` is everything the protocol asks for, in its order. The primary result comes
first and rests on the six sites alone. Then come the sensitivities, and last the target, Langtang.
Neither can change a verdict of R1 to R7. An analysis that lacks something it needs says
`not_evaluated` with the reason, and never counts as a pass.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.adapters.eo.cog_window import GridWindow, read_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark import baselines as bl
from serac.benchmark.inference import (
    Box,
    Evidence,
    Members,
    PopulationGrid,
    Tier,
    design_members,
    effective_sample_size,
    flat_weights,
    forecast_members,
    likelihood_members,
    ln_likelihood,
    ln_site_surface,
    ln_volume_prior,
    normalise,
    population_posterior,
)
from serac.benchmark.packs import (
    PACKS_DIR,
    AreaOf,
    DepthRaster,
    EventInputs,
    EventObservations,
    Family,
    Observation,
    OutlineKind,
    PackError,
    Quantity,
    Role,
    Shape,
    load_inputs,
    load_observations,
)
from serac.benchmark.protocol import TARGET_EVENT
from serac.benchmark.rules import (
    ArrivalCheck,
    Graded,
    Outcome,
    Validity,
    Verdict,
    best_baseline,
    r1_validity,
    r2_calibration,
    r3_skill,
    r4_learning,
    r5_no_late_surprises,
    r6_arrival_accuracy,
    r7_footprint,
    r8_target,
    settle,
    wins_over,
)
from serac.benchmark.runner import (
    TARGET_SITE,
    FreezeError,
    Runner,
    check_hashes,
    check_members,
    recorded_hashes,
)
from serac.benchmark.scoring import (
    WINDOW,
    Forecast,
    depth_crps_m,
    footprint_score_km2,
    interval_probability,
    is_miss,
    outline_probability,
    paired_point_score,
    skill,
    trimline_pairs,
    windowed_crps,
)
from serac.benchmark.simulate import (
    TRANSECT_READINGS,
    WET_DEPTHS_M,
    MemberResult,
    Site,
    build_site,
    grid_end_km,
    load_path,
    predict,
    region_cells,
    touches_edge,
)
from serac.benchmark.target import (
    TargetRecord,
    check_target_pack,
    last_transect,
    load_target_record,
    target_box,
)
from serac.models.runout.observed import record_path

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

TRIMLINE_SPACING_M = 100.0
FOOTPRINT_CELLS = 2.0
BASELINES = ("B1", "B1s", "B2", "B3", "B3s", "B4", "B5", "B7")
"""B6 is M4 itself with flat friction. It is the subject of R4 and not a competitor in R3."""
ARRIVAL_RULE_ENDPOINTS = {"CHA": "arrival_T3"}
"""The arrival at Bondo's sensor belongs to a debris flow that began after the avalanche had
stopped, so a model that gets the avalanche right never arrives there (AMENDMENTS.md, A15)."""


@dataclass(frozen=True)
class Event:
    inputs: EventInputs
    observed: EventObservations


def load_event(root: Path, event_id: str, packs_dir: Path = PACKS_DIR) -> Event:
    return Event(
        load_inputs(root / packs_dir, event_id), load_observations(root / packs_dir, event_id)
    )


def primary_events(protocol: Mapping[str, Any]) -> dict[str, str]:
    """Site to the one event that stands for it. A twin shares a site and is not a second vote."""
    return {site: spec["events"][0] for site, spec in protocol["sites"].items()}


# -- scoring one number ----------------------------------------------------------------------------


def score_scalar(observation: Observation, readings: Sequence[Forecast]) -> dict[str, Any]:
    """Score a forecast, averaging over equally likely places the observation might refer to."""
    low, high = observation.plausible()
    centre = math.sqrt(observation.low * observation.high)
    obs = observation.quadrature()
    pooled = Forecast.of(
        np.concatenate([f.values for f in readings]),
        np.concatenate([f.weights for f in readings]),
        readings[0].sigma_ln,
    )
    return {
        "score_ln": float(np.mean([windowed_crps(f, obs, centre) for f in readings])),
        "median": pooled.quantile(0.5),
        "low90": pooled.quantile(0.05),
        "high90": pooled.quantile(0.95),
        "median_error_ln": _median_error(pooled.quantile(0.5), low, high),
        "miss": is_miss(pooled, low, high),
        "probability_of_observed_interval": interval_probability(pooled, low, high),
    }


def _median_error(median: float, low: float, high: float) -> float:
    """Distance in ln units from the median to the observed interval, cut at the score window."""
    limit = math.log(WINDOW[1])
    if median <= 0.0 or math.isinf(median):
        return limit
    return min(max(math.log(low / median), math.log(median / high), 0.0), limit)


# -- baselines -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Learned:
    """What the baselines take from the other sites. The held-out site is in none of it."""

    fit: bl.LogLogFit
    speeds_m_s: F64
    lucas_scatter: float
    sites: int
    area_coefficients: F64
    """Area over V^(2/3) at the other sites that have an area, in m2 and m3."""


def learn(events: Mapping[str, Event], held_out: str) -> Learned:
    others = [e.observed for site, e in sorted(events.items()) if site != held_out]
    volumes = np.array([o.fall.volume_m3.middle for o in others])
    areas = [
        1e6 * area / o.fall.volume_m3.middle ** (2.0 / 3.0)
        for o in others
        if (area := o.area_km2) is not None
    ]
    return Learned(
        training_fit(events, held_out),
        training_speeds(events, held_out),
        bl.lucas_scatter(volumes, np.array([o.fall.tangent for o in others])),
        len(others),
        np.array(areas),
    )


def training_fit(events: Mapping[str, Event], held_out: str) -> bl.LogLogFit:
    """B2's line, fitted to every site but one."""
    used = [e.observed.fall for site, e in sorted(events.items()) if site != held_out]
    return bl.LogLogFit.fit(
        np.array([f.volume_m3.middle for f in used]), np.array([f.tangent for f in used])
    )


def training_speeds(events: Mapping[str, Event], held_out: str) -> F64:
    return np.array(
        [
            e.observed.mean_front_speed_m_s.middle
            for site, e in sorted(events.items())
            if site != held_out
        ]
    )


def score_baselines(
    root: Path, event: Event, learned: Learned, blur: Mapping[str, Any]
) -> dict[str, dict[str, Any]]:
    """Every baseline that applies to every scored endpoint of one event.

    `blur` is the structural error of section 6.4, by family. B1s and B3s get it as the model
    does; B2, B4, B5 and B7 carry a spread measured on whole events, which holds it already.
    """
    inputs, observed = event.inputs, event.observed
    traced = load_path(root, inputs)
    path, release = traced.profile, inputs.release
    # Reach and arrival need only the path, which is committed even where the terrain may not be.
    mapped = observed.outline is not None
    if mapped or any(obs.quantity is Quantity.area_km2 for obs in observed.endpoints):
        dem, window = read_grid(root / inputs.path_terrain.path)
        filling = bl.AreaFilling.on(dem, traced, window.cell, release)
        ground = np.isfinite(dem)
        if inputs.sink is not None:
            ground &= dem > inputs.sink.max_elevation_m
        traced_here = traced_cells(observed, ground, window)
    out: dict[str, dict[str, Any]] = {}
    for obs in observed.endpoints:
        if obs.role is Role.descriptive or obs.shape is Shape.at_least:
            continue
        forecasts: dict[str, list[Forecast]] = {}
        off_path: dict[str, float] = {}
        if obs.quantity is Quantity.reach_km:
            sigma = blur[Family.reach.value]
            reaches = {
                "B1": bl.b1_reach_km(path, release),
                "B1s": bl.b1s_reach_km(path, release, learned.lucas_scatter, learned.sites, sigma),
                "B2": bl.b2_reach_km(path, release, learned.fit),
            }
            forecasts = {name: [r.forecast] for name, r in reaches.items()}
            off_path = {name: r.beyond_path_share for name, r in reaches.items()}
        elif obs.quantity is Quantity.arrival_s and obs.transect_id is not None:
            at = _transect_readings(inputs, obs.transect_id)
            forecasts = {
                "B4": [bl.b4_arrival_s(path, release, learned.fit, s) for s in at],
                "B5": [bl.b5_arrival_s(learned.speeds_m_s, s) for s in at],
            }
        elif obs.quantity is Quantity.area_km2:
            land = ground.copy()
            if obs.on_traced_ground and traced_here is not None:
                land &= traced_here
            if obs.region_id is not None:
                ceiling = inputs.region(obs.region_id).max_elevation_m
                if ceiling is not None:
                    land &= dem <= ceiling
            forecasts = {
                "B3": [filling.b3_area_km2(land)],
                "B3s": [filling.b3s_area_km2(land, blur[Family.area.value])],
                "B7": [bl.b7_area_km2(release, learned.area_coefficients)],
            }
        if not forecasts:
            continue
        rows: dict[str, Any] = {name: score_scalar(obs, f) for name, f in forecasts.items()}
        for name, share in off_path.items():
            rows[name]["beyond_path_share"] = share
        out[obs.id] = {"observed": [obs.low, obs.high], "quantity": obs.quantity.value, **rows}
        if obs.caveat:
            out[obs.id]["caveat"] = obs.caveat
        if obs.readings:
            out[obs.id]["by_reading"] = {
                label: {
                    "observed": [one.low, one.high],
                    **{name: score_scalar(one, f) for name, f in forecasts.items()},
                }
                for label, one in obs.alone().items()
            }
    if mapped:
        maps = {"B3": filling.b3_covered().astype(np.float64), "B3s": filling.b3s_probability()}
        out["footprint"] = {
            name: _footprint_score(root, event, chance, window, traced_here)
            for name, chance in maps.items()
        }
    return out


def best_possible_score(observation: Observation, sigma_ln: float, transect: Any = None) -> float:
    """The least score any forecast can get once the registered blur is applied to it.

    It is reached by putting every member on one value and choosing that value with the answer in
    hand. A baseline that already scores below this cannot be beaten by any model at this site.
    For an arrival the transect's position is uncertain too; a model feels that through its
    speed, so members there move with the chainage at one speed.
    """
    middle = math.sqrt(observation.low * observation.high)
    places = np.ones(1)
    if transect is not None:
        span = transect.chainage_km
        share = (np.arange(TRANSECT_READINGS) + 0.5) / TRANSECT_READINGS
        places = (span.low + (span.high - span.low) * share) / span.middle
    obs = observation.quadrature()
    return min(
        float(
            np.mean(
                [
                    windowed_crps(
                        Forecast.of(np.array([middle * f * p]), None, sigma_ln), obs, middle
                    )
                    for p in places
                ]
            )
        )
        for f in np.exp(np.linspace(-0.3, 0.3, 25))
    )


def _graded(row: Mapping[str, Any]) -> Graded:
    return Graded(float(row["score_ln"]), float(row["median_error_ln"]))


def baseline_scores(rows: Mapping[str, Any]) -> dict[str, Graded]:
    """How the baselines did in one endpoint's entry of the table."""
    return {name: _graded(rows[name]) for name in BASELINES if name in rows}


def _transect_readings(inputs: EventInputs, transect_id: str) -> F64:
    span = inputs.transect(transect_id).chainage_km
    share = (np.arange(TRANSECT_READINGS) + 0.5) / TRANSECT_READINGS
    return np.asarray(1000.0 * (span.low + (span.high - span.low) * share), dtype=np.float64)


def baseline_table(
    root: Path, protocol: Mapping[str, Any], packs_dir: Path = PACKS_DIR
) -> dict[str, Any]:
    """B1 to B5 and B7 on every site, fitted without the site they are scored on. No simulation."""
    events = {
        site: load_event(root, event_id, packs_dir)
        for site, event_id in primary_events(protocol).items()
    }
    floors = protocol["structural_error_sigma_ln"]
    sites = {}
    for site, event in sorted(events.items()):
        learned = learn(events, site)
        fit = learned.fit
        primary = event.observed.primary
        sites[site] = {
            "event_id": event.inputs.event_id,
            "primary_endpoint": event.observed.primary.id,
            "b2_fit": {
                "slope": fit.slope,
                "intercept": fit.intercept,
                "residual_sd_ln": fit.residual_sd,
                "median_tangent": float(
                    np.median(fit.tangent_quantiles(event.inputs.release.volume_m3.middle))
                ),
                "observed_tangent": event.observed.fall.tangent,
            },
            "b1_scatter_ln": learned.lucas_scatter,
            "b5_other_site_speeds_m_s": [round(float(s), 1) for s in learned.speeds_m_s],
            "b7_other_site_coefficients": [round(float(c), 1) for c in learned.area_coefficients],
            "best_possible_score_ln": best_possible_score(
                primary,
                float(floors[primary.family.value]),
                event.inputs.transect(primary.transect_id) if primary.transect_id else None,
            ),
            "endpoints": score_baselines(root, event, learned, floors),
        }
    return sites


# -- footprints ------------------------------------------------------------------------------------


def traced_cells(observed: EventObservations, land: BOOL, window: GridWindow) -> BOOL | None:
    """Cells on the ground the tracers covered, or None where nothing limits the scored ground.

    `land` is every cell of the terrain that is not in the lake.
    """
    ground = observed.traced_ground
    if ground is None:
        return None
    if ground.epsg != window.epsg:
        raise PackError(
            f"{observed.event_id}: the traced ground is in EPSG:{ground.epsg} and the grid in "
            f"EPSG:{window.epsg}"
        )
    rows, cols = land.shape
    east = window.west + (np.arange(cols) + 0.5) * window.cell
    north = window.north - (np.arange(rows) + 0.5) * window.cell
    across, along = np.ones(cols, dtype=bool), np.ones(rows, dtype=bool)
    if ground.min_easting_m is not None:
        across &= east >= ground.min_easting_m
    if ground.min_northing_m is not None:
        along &= north >= ground.min_northing_m
    if ground.max_northing_m is not None:
        along &= north <= ground.max_northing_m
    inside: BOOL = along[:, None] & across[None, :]
    return inside & land if ground.on_land_only else inside


def _footprint_score(
    root: Path, event: Event, probability: F64, window: GridWindow, scored: BOOL | None
) -> dict[str, Any] | None:
    """Score an inundation probability map against the event's outline, if it has one here.

    `scored` comes from `traced_cells`. What a forecast does elsewhere is not looked at.
    """
    outline = event.observed.outline
    if outline is None:
        return None
    path = root / outline.path
    if not path.is_file():
        return {"score": None, "why": f"{outline.path} is not here ({outline.notes})"}
    if sha256_of_file(path) != outline.sha256:
        raise PackError(f"{outline.path} is not the file its pack was built on")
    import geopandas as gpd
    from rasterio.features import geometry_mask

    shapes = gpd.read_file(path)
    if outline.traced and (len(shapes) != 1 or shapes.geom_type.iloc[0] != "Polygon"):
        raise PackError(f"{outline.path} holds more than the one frozen line")
    if shapes.crs is None:
        shapes = shapes.set_crs(outline.epsg)
    shapes = shapes.to_crs(window.epsg)
    if outline.kind is OutlineKind.polygon:
        inside = ~geometry_mask(list(shapes.geometry), probability.shape, window.transform)
        observed = outline_probability(inside, FOOTPRINT_CELLS, scored)
        nothing = np.zeros(probability.shape)
        where = np.ones(probability.shape, dtype=bool) if scored is None else scored
        out = {
            "score_km2": footprint_score_km2(probability, observed, window.cell, scored),
            "score_km2_if_nothing_forecast": footprint_score_km2(
                nothing, observed, window.cell, scored
            ),
            "observed_km2": float(inside[where].sum()) * window.cell**2 / 1e6,
            "forecast_km2": float(probability[where].sum()) * window.cell**2 / 1e6,
            "traced_ground_only": scored is not None,
        }
        return {**out, "caveat": outline.caveat} if outline.caveat else out
    inner, outer = _trimline_points(root, event.inputs, shapes)
    return {
        "score_pairs": paired_point_score(
            _sample(probability, inner, window), _sample(probability, outer, window)
        ),
        "coin_flip": 0.25,
        "pairs": int(inner.shape[0]),
    }


def _trimline_points(root: Path, inputs: EventInputs, shapes: Any) -> tuple[F64, F64]:
    """Pairs of points two cells either side of each trimline, up to the last scored transect."""
    from scipy.spatial import cKDTree

    traced = load_path(root, inputs)
    terrain = inputs.path_terrain
    line = np.stack(
        [
            terrain.bounds[0] + (traced.x_cells + 0.5) * terrain.cell_m,
            terrain.bounds[3] - (traced.y_cells + 0.5) * terrain.cell_m,
        ],
        axis=1,
    )
    tree = cKDTree(line)
    last = 1000.0 * max(t.chainage_km.high for t in inputs.transects)
    offset = FOOTPRINT_CELLS * inputs.terrain.cell_m
    inner, outer = [], []
    for geometry in shapes.geometry:
        for part in getattr(geometry, "geoms", [geometry]):
            xy = np.asarray(part.coords, dtype=np.float64)[:, :2]
            a, b = trimline_pairs(xy, TRIMLINE_SPACING_M, offset)
            if a.size == 0:
                continue
            (da, ka), (db, _) = tree.query(a), tree.query(b)
            scored = traced.profile.chainage_m[ka] <= last
            nearer = (da <= db)[:, None]
            inner.append(np.where(nearer, a, b)[scored])
            outer.append(np.where(nearer, b, a)[scored])
    return np.concatenate(inner), np.concatenate(outer)


def _sample(grid: F64, xy: F64, window: Any) -> F64:
    row = np.floor((window.north - xy[:, 1]) / window.cell).astype(np.int64)
    col = np.floor((xy[:, 0] - window.west) / window.cell).astype(np.int64)
    inside = (row >= 0) & (row < grid.shape[0]) & (col >= 0) & (col < grid.shape[1])
    out = np.zeros(xy.shape[0])
    out[inside] = grid[row[inside], col[inside]]
    return out


# -- the model -------------------------------------------------------------------------------------


def _traced_on(event: Event, site: Site) -> BOOL | None:
    return traced_cells(event.observed, region_cells(site, None), site.window)


def _predictions(
    site: Site,
    paths: Sequence[Path],
    obs: Observation,
    wet_index: int,
    event: Event | None = None,
) -> F64:
    """One row per member. `event` is needed where only the traced ground counts."""
    counted = None
    if obs.on_traced_ground:
        if event is None:
            raise ValueError(f"{obs.id}: without the event nobody knows which ground was traced")
        counted = _traced_on(event, site)
    return np.stack(
        [
            predict(
                site,
                MemberResult.load(path),
                obs.quantity,
                transect_id=obs.transect_id,
                region_id=obs.region_id,
                footprint=obs.area_of is AreaOf.footprint,
                wet_index=wet_index,
                counted=counted,
            )
            for path in paths
        ]
    )


def _grid_error(
    coarse: F64, fine: F64, protocol: Mapping[str, Any], *, edge: float = math.inf
) -> float:
    """Root-mean-square over the pairs of how far coarse and fine runs differ, in ln units.

    A row is a pair and a column one reading of it: an arrival has five, one for each place the
    transect might be, and everything else has one. Readings are compared one by one, and a pair
    differs by its worst reading (AMENDMENTS.md, A30).

    A reading for which only one run gives a number, because the other never arrives or stays at
    zero, differs by the whole score window. For reach, infinity means the run left the terrain, so
    the two differ by at least ln(edge/reach), with `edge` the end of the terrain along the path.
    Zero against infinity is a disagreement of the whole window too. Two zeros or two infinities say
    nothing, and a pair with no other reading is not counted. Infinity comes back when too few
    pairs are left for the error to be called measured.
    """
    a, b = coarse[: fine.shape[0]], fine
    number_a, number_b = np.isfinite(a) & (a > 0), np.isfinite(b) & (b > 0)
    both = number_a & number_b
    compared = both | (np.isinf(a) != np.isinf(b)) | (number_a != number_b)
    pairs = compared.any(axis=1)
    if pairs.sum() < protocol["validity"]["resolution_min_comparable_pairs"]:
        return math.inf
    gap = np.where(compared, math.log(WINDOW[1]), 0.0)
    gap[both] = np.abs(np.log(a[both] / b[both]))
    if math.isfinite(edge):
        left = compared & (np.isinf(a) | np.isinf(b)) & (number_a | number_b)
        gap[left] = np.log(np.maximum(edge / np.minimum(a, b)[left], 1.0))
    return float(np.sqrt(np.mean(gap[pairs].max(axis=1) ** 2)))


CHOOSING_DEPTH = 0
"""Index of the 0.5 m wet depth, which chooses the likelihood members whatever depth is scored."""


@dataclass(frozen=True)
class _Blur:
    """What the coarse and fine runs of one site say about its endpoints, at one wet depth."""

    wet_index: int
    sigma: dict[str, float]
    grid_error: dict[str, float]
    """Infinite where it could not be measured. Such an endpoint is scored with the floor of
    section 6.4 but kept out of the likelihood, and a primary one fails R1."""


def _measure_blur(
    protocol: Mapping[str, Any],
    observations: Sequence[Observation],
    sites: tuple[Site, Site],
    paths: tuple[Sequence[Path], Sequence[Path]],
    wet_index: int,
    event: Event | None = None,
) -> _Blur:
    """Section 6.4 for each endpoint. `sites` and `paths` are the coarse ones, then the fine."""
    floors = protocol["structural_error_sigma_ln"]
    blur = _Blur(wet_index, {}, {})
    coarse_paths = paths[0][: len(paths[1])]
    for obs in observations:
        coarse = _predictions(sites[0], coarse_paths, obs, wet_index, event)
        fine = _predictions(sites[1], paths[1], obs, wet_index, event)
        edge = grid_end_km(sites[0]) if obs.quantity is Quantity.reach_km else math.inf
        error = _grid_error(coarse, fine, protocol, edge=edge)
        blur.grid_error[obs.id] = error
        blur.sigma[obs.id] = _with_floor(floors[obs.family.value], error)
    return blur


def _with_floor(floor: float, grid_error: float) -> float:
    return math.hypot(floor, grid_error if math.isfinite(grid_error) else 0.0)


@dataclass(frozen=True)
class _Run:
    """The members of one event, at the registered settings."""

    inputs: EventInputs
    site: Site
    stage1: Members
    forecast_paths: list[Path]
    fine_paths: list[Path]
    scored: _Blur
    """At the wet depth being scored."""


@dataclass(frozen=True)
class _SiteRun(_Run):
    event: Event
    choosing: _Blur
    """At `CHOOSING_DEPTH`."""

    def likelihood_endpoints(self, blur: _Blur) -> list[Observation]:
        return [
            obs
            for obs in self.event.observed.likelihood_endpoints
            if math.isfinite(blur.grid_error.get(obs.id, math.inf))
        ]


@dataclass(frozen=True)
class _Weighed:
    """The members a forecast rests on, with the weight of each."""

    paths: list[Path]
    weights: F64
    flat: F64
    """The same members with flat friction (B6)."""
    batches: int


def _not_evaluated(why: str) -> dict[str, Any]:
    return {"not_evaluated": why}


def _not_run(reasons: Sequence[str]) -> str:
    return "not run (" + "; ".join(reasons) + ")"


def _mean_deposit_m(final_depth: NDArray[np.float32], wet_m: float) -> float:
    """Mean thickness of what a run left behind, over the cells it left at least `wet_m` on."""
    left = final_depth[final_depth >= wet_m]
    return float(left.mean(dtype=np.float64)) if left.size else 0.0


def _deposit_score(
    root: Path, run: _Run, raster: DepthRaster, weighed: _Weighed, protocol: Mapping[str, Any]
) -> dict[str, Any]:
    """Section 8's score of deposit depth, cell by cell against the surveyed raster.

    Three forecasts are scored on the same cells: the learned one, flat friction, and one that
    leaves nothing anywhere. The mean over cells falls when a member of little weight spreads far,
    because the cells it adds are nearly right, so the sum over cells is given as well.
    """
    path = root / raster.path
    if not path.is_file():
        return _not_evaluated(f"{raster.path} is not here")
    if sha256_of_file(path) != raster.sha256:
        raise PackError(f"{raster.path} is not the file its pack was built on")
    surveyed, window = read_grid(path)
    if window != run.site.window:
        raise PackError(f"{raster.path} is not on the grid of the runs")
    wet_m = WET_DEPTHS_M[run.scored.wet_index]
    known = np.isfinite(surveyed)
    observed = np.where(known, surveyed, 0.0)
    used = (weighed.weights > 0) | (weighed.flat > 0)
    paths = [path for path, use in zip(weighed.paths, used, strict=True) if use]
    cells = observed >= wet_m
    for path in paths:
        cells |= MemberResult.load(path).final_depth >= wet_m
    cells &= known
    if not cells.any():
        return _not_evaluated("neither the survey nor any member has a deposit here")
    depths = [MemberResult.load(path).final_depth[cells].astype(np.float64) for path in paths]
    means = [
        np.array([[_mean_deposit_m(MemberResult.load(p).final_depth, wet_m)] for p in some])
        for some in (run.forecast_paths[: len(run.fine_paths)], run.fine_paths)
    ]
    grid_error = _grid_error(means[0], means[1], protocol)
    sigma = _with_floor(protocol["structural_error_sigma_ln"][Family.thickness.value], grid_error)

    def score(members: list[tuple[float, F64]]) -> float:
        return depth_crps_m(
            members,
            observed[cells],
            error_m=raster.error_m,
            error_share=raster.error_share,
            sigma_ln=sigma,
            cells=np.ones(int(cells.sum()), dtype=bool),
        )

    learned, flat = (
        score([(float(w), d) for w, d in zip(weights[used], depths, strict=True)])
        for weights in (weighed.weights, weighed.flat)
    )
    area_m2 = float(cells.sum()) * window.cell**2
    return {
        "role": "secondary endpoint; no rule uses it",
        "score_m": learned,
        "score_m_flat_friction": flat,
        "score_m_if_nothing_forecast": score([(1.0, np.zeros(int(cells.sum())))]),
        "scored_km2": area_m2 / 1e6,
        "observed_km2": float((observed >= wet_m).sum()) * window.cell**2 / 1e6,
        "summed_score_m3": learned * area_m2,
        "sigma_ln": sigma,
        "grid_error_ln": grid_error,
        "grid_error_measured": math.isfinite(grid_error),
    }


@dataclass(frozen=True)
class _Judged:
    """What rules R2 to R6 are told about one site, under one reading of its observations."""

    usable: bool
    """The site was run and passed R1."""
    miss: bool | None
    ran: tuple[Graded, Graded] | None
    """How the model and flat friction did whenever the site was run, valid or not."""
    baselines: dict[str, Graded]
    check: ArrivalCheck | None


def _judge(
    event: Event,
    table: Mapping[str, Any],
    forecast: Mapping[str, Any] | None,
    usable: bool,
    *,
    contested: str = "",
    label: str = "",
) -> _Judged:
    """One site as the rules see it, with `contested` taken at its reading `label`, if given.

    `forecast` is None when the site was not run, and `usable` false when it failed R1. Every rule
    then counts it against the model.
    """

    def of(rows: Mapping[str, Any], endpoint: str) -> Mapping[str, Any]:
        found: Mapping[str, Any] = rows[endpoint]
        return found["by_reading"][label] if endpoint == contested else found

    key, primary = event.inputs.site, event.observed.primary.id
    ran = None
    if forecast is not None:
        learned, flat = (of(forecast[name], primary) for name in ("endpoints", "flat"))
        ran = _graded(learned), _graded(flat)
    if not usable:
        forecast = None
    check = None
    if key in ARRIVAL_RULE_ENDPOINTS:
        obs = event.observed.endpoint(ARRIVAL_RULE_ENDPOINTS[key])
        pooled = None if forecast is None else forecast["_pooled"].get(obs.id)
        seen = obs.alone()[label] if obs.id == contested else obs
        check = ArrivalCheck(f"{key}:{obs.transect_id}", pooled, *seen.plausible())
    return _Judged(
        forecast is not None,
        of(forecast["endpoints"], primary)["miss"] if forecast else None,
        ran,
        baseline_scores(of(table, primary)),
        check,
    )


def _readings_of_site(
    event: Event, table: Mapping[str, Any], forecast: Mapping[str, Any] | None, usable: bool
) -> dict[str, _Judged]:
    """The site as recorded, under "", and once for each reading of an endpoint the rules use."""
    out = {"": _judge(event, table, forecast, usable)}
    used = {event.observed.primary.id, ARRIVAL_RULE_ENDPOINTS.get(event.inputs.site, "")} - {""}
    for endpoint in sorted(used):
        for label in event.observed.endpoint(endpoint).alone():
            out[f"{event.inputs.site}:{endpoint}:{label}"] = _judge(
                event, table, forecast, usable, contested=endpoint, label=label
            )
    return out


def _settled(
    judged: Mapping[str, Mapping[str, _Judged]], protocol: Mapping[str, Any]
) -> list[Outcome]:
    """R2 to R6 as recorded and with each contested endpoint at each reading, one at a time."""
    recorded = {site: cases[""] for site, cases in judged.items()}
    cases = {"": recorded}
    for site, readings in judged.items():
        cases |= {name: {**recorded, site: one} for name, one in readings.items() if name}

    def rules(sites: Mapping[str, _Judged]) -> list[Outcome]:
        model = {site: j.ran[0] if j.ran else None for site, j in sites.items()}
        flat = {site: j.ran[1] if j.ran else None for site, j in sites.items()}
        invalid = {site for site, j in sites.items() if not j.usable}
        checks = [c for site in ARRIVAL_RULE_ENDPOINTS if (c := sites[site].check) is not None]
        return [
            r2_calibration({site: j.miss for site, j in sites.items()}, protocol),
            r3_skill(
                model,
                {site: j.baselines for site, j in sites.items()},
                protocol,
                invalid=invalid,
            ),
            r4_learning(
                {site: g.score if g else None for site, g in model.items()},
                {site: g.score if g else None for site, g in flat.items()},
                protocol,
                invalid=invalid,
            ),
            r5_no_late_surprises(checks, protocol),
            r6_arrival_accuracy(checks, protocol),
        ]

    by_case = {name: rules(sites) for name, sites in cases.items()}
    return [settle({name: o[k] for name, o in by_case.items()}) for k in range(len(by_case[""]))]


class Evaluation:
    """Everything after the forecast members exist, for one wet depth and one volume tier."""

    def __init__(self, runner: Runner, *, wet_index: int = 0, tier: Tier = Tier.A) -> None:
        self.runner, self.wet_index, self.tier = runner, wet_index, tier
        self.protocol = runner.protocol
        frozen = runner.check_frozen()
        self.events = {
            site: load_event(runner.root, event_id, runner.packs_dir)
            for site, event_id in primary_events(self.protocol).items()
        }
        for event in self.events.values():
            event_id = event.inputs.event_id
            file = runner.root / runner.packs_dir / event_id / "observations.json"
            if frozen.observations_sha256.get(event_id) != sha256_of_file(file):
                raise FreezeError(f"{event_id}: the observations are not the frozen ones")
        self.blocked = {
            site: runner.blocked(event.inputs.event_id) for site, event in self.events.items()
        }
        self.runs = {
            site: self._load(site, event)
            for site, event in self.events.items()
            if not self.blocked[site]
        }
        self._found: dict[str, Evidence] | None = None

    def _load(self, site_key: str, event: Event) -> _SiteRun:
        runner, design = self.runner, self.protocol["design"]
        event_id = event.inputs.event_id
        stage1 = design_members(runner.box, design["stage1_members"], design["seed"])
        site = build_site(runner.root, event.inputs)
        primary = event.observed.primary
        room = self.protocol["definitions"]["min_terrain_beyond_observed_reach_factor"]
        if primary.quantity is Quantity.reach_km and grid_end_km(site) < room * primary.high:
            raise PackError(
                f"{event_id}: the terrain ends {grid_end_km(site):.1f} km down the path, too close "
                f"to the observed {primary.high:.1f} km to show a model that goes too far"
            )
        forecast = self._existing(event_id, "forecast", stage1)
        fine = self._existing(event_id, "fine", stage1.head(design["fine_pairs"]))
        fine_site = build_site(runner.root, event.inputs, refinement=2)

        def blur_at(wet_index: int) -> _Blur:
            return _measure_blur(
                self.protocol,
                self._scored(site_key, event),
                (site, fine_site),
                (forecast, fine),
                wet_index,
                event,
            )

        choosing = blur_at(CHOOSING_DEPTH)
        scored = choosing if self.wet_index == CHOOSING_DEPTH else blur_at(self.wet_index)
        return _SiteRun(event.inputs, site, stage1, forecast, fine, scored, event, choosing)

    def _scored(self, site_key: str, event: Event) -> list[Observation]:
        out = []
        for obs in event.observed.endpoints:
            if obs.role is Role.descriptive or obs.shape is Shape.at_least:
                continue
            if obs.quantity in (Quantity.thickness_m, Quantity.run_up_m):
                continue
            if not self.runner.gates.blocked(site_key, obs.family.value, obs.id):
                out.append(obs)
        return out

    def _existing(self, event_id: str, stage: str, members: Members) -> list[Path]:
        from serac.benchmark.runner import MEMBERS_DIR

        folder = (
            self.runner.root / MEMBERS_DIR / f"v{self.runner.solver_version}" / event_id / stage
        )
        n = members.size
        paths = [folder / f"{i:04d}.npz" for i in range(n)]
        missing = [p.name for p in paths if not p.is_file()]
        recorded = recorded_hashes(folder)
        if missing or any(path.name not in recorded for path in paths):
            raise FreezeError(
                f"{event_id} {stage}: {len(missing)} of {n} members missing or not hashed; every "
                "unblocked event is forecast before any is scored"
            )
        check_hashes(paths, recorded)
        check_members(paths, members)
        return paths

    # -- likelihood ----------------------------------------------------------------------------

    def evidence(self) -> dict[str, Evidence]:
        """Each site's members, second stage included, with their likelihoods.

        The members are chosen with the grid error, blur and endpoints of the 0.5 m wet depth,
        whatever is being scored. So the depth sensitivities use the same runs, which are found on
        disk by number, and do not triple them (AMENDMENTS.md, C8).
        """
        out = {}
        for key, run in self.runs.items():
            release = run.inputs.release

            def ln_like_at(members: Members, blur: _Blur, run: _SiteRun = run) -> F64:
                paths = list(run.forecast_paths)
                if members.size > run.stage1.size:
                    paths += self.runner.run_members(
                        run.inputs.event_id, members, "likelihood", start=run.stage1.size
                    )
                total = np.zeros(members.size)
                for obs in run.likelihood_endpoints(blur):
                    x = _predictions(run.site, paths, obs, blur.wet_index, run.event)
                    total = total + ln_likelihood(obs, x, blur.sigma[obs.id])
                return total

            members, ln_like = run.stage1, np.full(run.stage1.size, -np.inf)
            if run.likelihood_endpoints(run.scored):
                if run.likelihood_endpoints(run.choosing):
                    members, ln_like, _ = likelihood_members(
                        self.protocol,
                        self.runner.box,
                        run.stage1,
                        partial(ln_like_at, blur=run.choosing),
                        release,
                    )
                # Otherwise nothing at 0.5 m can choose a second stage, and the first has to do.
                if run.scored is not run.choosing:
                    ln_like = ln_like_at(members, run.scored)
            # With no measured error at the scored depth, the site informs no other.
            out[key] = Evidence(members, ln_like, release)
        return out

    # -- the report ----------------------------------------------------------------------------

    def _surfaces(self, grid: PopulationGrid) -> dict[str, F64 | None]:
        """What each site that was run says about the population. None says nothing."""
        if self._found is None:
            self._found = self.evidence()
        return {key: ln_site_surface(grid, site, self.tier) for key, site in self._found.items()}

    def report(
        self, *, scale_multiplier: float = 1.0, entrained_only: bool = False
    ) -> dict[str, Any]:
        """Forecast each site from the other five and judge the lot by R1 to R7.

        `entrained_only` leaves out the members without entrainment, a quarter of the design, both
        where the friction is learned and where it is used (section 6.3). The runs and their blur
        are the same.
        """
        box = self.runner.box
        if entrained_only:
            box = replace(box, zero_entrainment_share=0.0)
        grid = PopulationGrid.from_protocol(self.protocol, box, scale_multiplier)
        surfaces = self._surfaces(grid)
        sites: dict[str, Any] = {}
        outcomes: list[Outcome] = []
        judged: dict[str, dict[str, _Judged]] = {}
        foot: dict[str, float | None] = {}
        foot_b3: dict[str, float] = {}
        for key, event in sorted(self.events.items()):
            table = score_baselines(
                self.runner.root,
                event,
                learn(self.events, key),
                self.protocol["structural_error_sigma_ln"],
            )
            for name, column in (("score_km2", "BLA"), ("score_pairs", "CHA")):
                if key == column and name in (table.get("footprint", {}).get("B3") or {}):
                    foot_b3[key] = min(row[name] for row in table["footprint"].values())
            entry: dict[str, Any] = {"event_id": event.inputs.event_id, "baselines": table}
            sites[key] = entry
            if key not in self.runs:
                entry["not_run"] = self.blocked[key]
                entry["usable"] = False
                if event.observed.deposit is not None:
                    entry["deposit_depth"] = _not_evaluated(_not_run(self.blocked[key]))
                judged[key] = _readings_of_site(event, table, None, usable=False)
                continue
            run = self.runs[key]
            posterior = population_posterior(
                grid, [surface for other, surface in surfaces.items() if other != key]
            )
            entry["informs_other_sites"] = surfaces.get(key) is not None
            entry["grid_error_ln"] = dict(run.scored.grid_error)
            entry["grid_error_not_measured"] = sorted(
                name for name, error in run.scored.grid_error.items() if math.isinf(error)
            )
            label = f"{scale_multiplier:g}" + ("_entrained" if entrained_only else "")
            forecast = self._held_out(run, grid, posterior, label)
            entry.update(forecast)
            r1 = self._validity(key, run, forecast)
            outcomes.append(r1)
            usable = r1.verdict is not Verdict.failed
            entry["usable"] = usable
            if "not_evaluated" in forecast:
                judged[key] = _readings_of_site(event, table, None, usable=False)
                continue
            judged[key] = _readings_of_site(event, table, forecast, usable)
            if usable:
                foot[key] = (forecast.get("footprint") or {}).get(
                    "score_km2" if key == "BLA" else "score_pairs"
                )
            entry.pop("_pooled")
        outcomes += _settled(judged, self.protocol)
        outcomes.append(
            r7_footprint(
                foot.get("BLA"),
                foot_b3.get("BLA", math.nan),
                foot.get("CHA"),
                foot_b3.get("CHA", math.nan),
                self.protocol,
            )
        )
        return {
            "solver_version": self.runner.solver_version,
            "tier": self.tier.value,
            "wet_index": self.wet_index,
            "scale_multiplier": scale_multiplier,
            "members_without_entrainment": not entrained_only,
            "sites": sites,
            "rules": [
                {"rule": o.rule, "verdict": o.verdict.value, "says": o.says, **o.detail}
                for o in outcomes
            ],
        }

    def _validity(self, key: str, run: _SiteRun, forecast: Mapping[str, Any]) -> Outcome:
        """R1 for one forecast of one site."""
        primary = run.event.observed.primary
        validity = Validity(
            forecast["effective_sample_size"],
            forecast.get("edge_weight", math.nan),
            forecast.get("time_limit_weight", math.nan),
            primary.family is not Family.arrival,
            run.scored.grid_error[primary.id],
        )
        return r1_validity(key, validity, self.protocol)

    def _weigh(
        self, run: _Run, grid: PopulationGrid, posterior: F64, label: str, tier: Tier, box: Box
    ) -> _Weighed:
        """Weight an event's members, topping them up if too few carry weight."""
        release = run.inputs.release
        members, weights, batches = forecast_members(
            self.protocol, box, grid, posterior, run.stage1, release, tier
        )
        paths = list(run.forecast_paths)
        if batches:
            # The population depends on what is being scored, so its extra members do too.
            stage = f"top_up_{tier.value}_w{self.wet_index}_s{label}"
            paths += self.runner.run_members(
                run.inputs.event_id, members, stage, start=run.stage1.size
            )
        return _Weighed(paths, weights, flat_weights(box, members, release, tier), batches)

    def _held_out(
        self, run: _SiteRun, grid: PopulationGrid, posterior: F64, label: str
    ) -> dict[str, Any]:
        """Forecast one site from friction learned elsewhere, and score it."""
        weighed = self._weigh(run, grid, posterior, label, self.tier, grid.box)
        paths, weights = weighed.paths, weighed.weights
        out = self._endpoints(run, self._scored(run.inputs.site, run.event), weighed, run.event)
        if "not_evaluated" in out:
            return out
        edge = limit = 0.0
        probability = np.zeros(run.site.bed.shape)
        for w, path in zip(weights, paths, strict=True):
            result = MemberResult.load(path)
            edge += float(w) * touches_edge(run.site, result, self.wet_index)
            limit += float(w) * result.hit_time_limit
            probability += w * (result.max_depth >= WET_DEPTHS_M[self.wet_index])
        out["edge_weight"], out["time_limit_weight"] = edge, limit
        out["footprint"] = _footprint_score(
            self.runner.root,
            run.event,
            probability,
            run.site.window,
            _traced_on(run.event, run.site),
        )
        if run.event.observed.deposit is not None:
            out["deposit_depth"] = _deposit_score(
                self.runner.root, run, run.event.observed.deposit, weighed, self.protocol
            )
        return out

    @staticmethod
    def _endpoints(
        run: _Run,
        observations: Sequence[Observation],
        weighed: _Weighed,
        event: Event | None = None,
    ) -> dict[str, Any]:
        """Score each observed number, with the learned weights and with flat friction."""
        paths, weights, flat = weighed.paths, weighed.weights, weighed.flat
        out: dict[str, Any] = {
            "effective_sample_size": effective_sample_size(weights),
            "top_up_batches": weighed.batches,
        }
        if not (weights.any() and flat.any()):
            return {**out, **_not_evaluated("no member carries any weight")}
        out |= {"endpoints": {}, "flat": {}, "_pooled": {}}
        for obs in observations:
            x = _predictions(run.site, paths, obs, run.scored.wet_index, event)
            for name, w in (("endpoints", weights), ("flat", flat)):
                readings = [
                    Forecast.of(x[:, k], w, run.scored.sigma[obs.id]) for k in range(x.shape[1])
                ]
                out[name][obs.id] = score_scalar(obs, readings)
                if obs.readings:
                    out[name][obs.id]["by_reading"] = {
                        label: score_scalar(one, readings) for label, one in obs.alone().items()
                    }
                if obs.caveat:
                    out[name][obs.id]["caveat"] = obs.caveat
            out["_pooled"][obs.id] = Forecast.of(
                x.ravel(), np.repeat(weights / x.shape[1], x.shape[1]), run.scored.sigma[obs.id]
            )
        return out

    # -- friction from somewhere else ----------------------------------------------------------

    def _from_elsewhere(
        self,
        grid: PopulationGrid,
        learned: Mapping[str, F64 | str],
        label: str,
        primary: Mapping[str, Any],
    ) -> dict[str, dict[str, Any]]:
        """Forecast every site with other friction than the primary result, and compare the two.

        `learned[site]` is a posterior on `grid`, or the reason there is none. No rule is applied:
        R2 to R7 need all six sites, and these analyses decide nothing.
        """
        sites: dict[str, dict[str, Any]] = {}
        for key, event in sorted(self.events.items()):
            source = learned[key]
            if key not in self.runs:
                sites[key] = _not_evaluated(_not_run(self.blocked[key]))
                continue
            if isinstance(source, str):
                sites[key] = _not_evaluated(source)
                continue
            run = self.runs[key]
            forecast = self._held_out(run, grid, source, label)
            forecast.pop("_pooled", None)
            sites[key] = forecast
            if "not_evaluated" in forecast:
                continue
            r1 = self._validity(key, run, forecast)
            forecast["usable"] = r1.verdict is not Verdict.failed
            forecast["validity"] = r1.says
            endpoint = event.observed.primary.id
            before = primary["sites"][key].get("endpoints")
            forecast["primary_endpoint"] = {
                **_standing(forecast, primary["sites"][key]["baselines"][endpoint], endpoint),
                "skill_over_primary_forecast": None
                if before is None
                else skill(
                    forecast["endpoints"][endpoint]["score_ln"], before[endpoint]["score_ln"]
                ),
            }
        return sites

    def _primary_standings(self, primary: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        """The primary result in the form of `_from_elsewhere`, so that the two can be tallied."""
        out = {}
        for key, event in sorted(self.events.items()):
            entry, endpoint = primary["sites"][key], event.observed.primary.id
            if "endpoints" not in entry:
                why = entry.get("not_evaluated") or _not_run(entry["not_run"])
                out[key] = _not_evaluated(why)
                continue
            standing = _standing(entry, entry["baselines"][endpoint], endpoint)
            out[key] = {"usable": entry["usable"], "primary_endpoint": standing}
        return out

    def within_class(self, primary: Mapping[str, Any]) -> dict[str, Any]:
        """Section 6.2: each site forecast from the other sites of its own class only."""
        classes = {key: str(spec["class"]) for key, spec in self.protocol["sites"].items()}
        grid = PopulationGrid.from_protocol(self.protocol, self.runner.box)
        surfaces = self._surfaces(grid)
        learned: dict[str, F64 | str] = {}
        taught_by: dict[str, list[str]] = {}
        for key, kind in classes.items():
            peers = sorted(other for other in classes if other != key and classes[other] == kind)
            taught_by[key] = [peer for peer in peers if surfaces.get(peer) is not None]
            if not peers:
                learned[key] = f"no other site is of the class {kind}"
            elif not taught_by[key]:
                learned[key] = f"no other site of the class {kind} says anything: " + ", ".join(
                    f"{peer} {'was not run' if peer not in self.runs else 'fits no member'}"
                    for peer in peers
                )
            else:
                learned[key] = population_posterior(grid, [surfaces[p] for p in taught_by[key]])
        sites = self._from_elsewhere(grid, learned, "1_within_class", primary)
        everyone = self._primary_standings(primary)
        by_class = {}
        for kind in sorted(set(classes.values())):
            members = sorted(key for key in classes if classes[key] == kind)
            by_class[kind] = {
                "sites": members,
                "learned_within_the_class": _tally({key: sites[key] for key in members}),
                "learned_from_every_site": _tally({key: everyone[key] for key in members}),
            }
        for key, entry in sites.items():
            entry |= {"class": classes[key], "learned_from": taught_by[key]}
        return {**_SENSITIVITY, "sites": sites, "by_class": by_class}

    # -- the target ----------------------------------------------------------------------------

    def target(self, primary: Mapping[str, Any]) -> dict[str, Any]:
        """Section 15, last: rule R8, and friction conditioned on Langtang tried on the six sites.

        `primary` is the finished primary result. It is only read here.
        """
        about = {
            "event_id": TARGET_EVENT,
            "blind": False,
            "why_not_blind": "its outcome was known when the protocol was written, and M4 has been "
            "tuned towards it",
        }
        missing, record = self._target_record()
        if missing or record is None:
            why = "; ".join(missing)
            return {
                **about,
                "R8": self._r8_document(_no_r8(why), {}),
                "friction_from_langtang": {**_SENSITIVITY, "blind": False, **_not_evaluated(why)},
            }
        run = self._target_run(record)
        return {
            **about,
            "R8": self._consistency(run, record),
            "friction_from_langtang": self._transfer(run, record, primary),
        }

    def _target_record(self) -> tuple[list[str], TargetRecord | None]:
        """Why the target cannot be judged, or what happened there."""
        missing = self.runner.target_missing()
        path = record_path(self.runner.root, TARGET_EVENT)
        frozen = self.runner.check_frozen().observations_sha256.get(TARGET_EVENT)
        if not path.is_file():
            missing.append(f"{path.name} is not in the event library")
        elif frozen != sha256_of_file(path):
            missing.append(f"{path.name} is not the event record that was frozen")
        if missing:
            return missing, None
        record = load_target_record(self.runner.root)
        found, wanted = len(record.arrivals), self.protocol["target"]["recorded_arrivals"]
        if found != wanted:
            return [f"the event record has {found} arrivals, not {wanted}"], None
        check_target_pack(self.runner.inputs(TARGET_EVENT), record)
        return [], record

    def _target_run(self, record: TargetRecord) -> _Run:
        """The target's own members: the same friction as everywhere, and volumes from its range."""
        runner, design = self.runner, self.protocol["design"]
        inputs = runner.inputs(TARGET_EVENT)
        box = target_box(runner.box, inputs.release)
        stage1 = design_members(box, design["stage1_members"], design["seed"])
        coarse, fine = runner.forecast_target(stage1)
        sites = (
            build_site(runner.root, inputs),
            build_site(runner.root, inputs, refinement=2),
        )
        blur = _measure_blur(self.protocol, record.arrivals, sites, (coarse, fine), self.wet_index)
        return _Run(inputs, sites[0], stage1, coarse, fine, blur)

    def _r8_document(self, outcome: Outcome, found: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "analysis": "consistency check on the target; not validation",
            "decides": "whether serac may publish Langtang-class arrival intervals from the "
            "event-informed prior; nothing about R1 to R7",
            "blind": False,
            "rule": outcome.rule,
            "verdict": outcome.verdict.value,
            "says": outcome.says,
            **found,
        }

    def _consistency(self, run: _Run, record: TargetRecord) -> dict[str, Any]:
        """Rule R8: does the prior learned from all six sites exclude what happened?"""
        absent = [f"{key} {_not_run(why)}" for key, why in sorted(self.blocked.items()) if why]
        if absent:
            why = "the population has to come from all six sites: " + "; ".join(absent)
            return self._r8_document(_no_r8(why), {})
        grid = PopulationGrid.from_protocol(self.protocol, self.runner.box)
        surfaces = self._surfaces(grid)
        telling = sorted(key for key, surface in surfaces.items() if surface is not None)
        if not telling:
            return self._r8_document(_no_r8("no site says anything about the population"), {})
        box = target_box(self.runner.box, run.inputs.release)
        posterior = population_posterior(grid, list(surfaces.values()))
        weighed = self._weigh(run, grid, posterior, "target", Tier.public, box)
        found = self._endpoints(run, record.arrivals, weighed)
        if "not_evaluated" in found:
            return self._r8_document(_no_r8(found["not_evaluated"]), found)
        pooled = found.pop("_pooled")
        last = last_transect(run.inputs, record)
        horizon = self.protocol["target"]["horizon_s"]
        in_time = float(pooled[last.id].cdf(np.array([horizon]))[0])
        # Flow that leaves the terrain past the last transect hides nothing. Flow that leaves
        # before it might have arrived there.
        never = np.isinf(_predictions(run.site, weighed.paths, last, self.wet_index)).any(axis=1)
        lost = sum(
            float(w)
            for w, path, gone in zip(weighed.weights, weighed.paths, never, strict=True)
            if gone and touches_edge(run.site, MemberResult.load(path), self.wet_index)
        )
        validity = Validity(
            found["effective_sample_size"], lost, 0.0, False, max(run.scored.grid_error.values())
        )
        r1 = r1_validity(TARGET_SITE, validity, self.protocol)
        outcome = r8_target(
            in_time,
            [
                ArrivalCheck(f"{TARGET_SITE}:{obs.transect_id}", pooled[obs.id], obs.low, obs.high)
                for obs in record.arrivals
            ],
            [found["endpoints"][obs.id]["miss"] for obs in record.arrivals],
            self.protocol,
            invalid=[r1.says] if r1.verdict is Verdict.failed else [],
        )
        return self._r8_document(
            outcome,
            {
                **found,
                "probability_of_the_last_transect_in_6h": in_time,
                "last_transect": last.transect_id,
                "observed_s": {obs.id: [obs.low, obs.high] for obs in record.arrivals},
                "volume_range_m3": list(record.volume_m3),
                "population_from": telling,
                "says_nothing": sorted(set(surfaces) - set(telling)),
                "edge_weight_before_the_last_transect": lost,
                "grid_error_ln": dict(run.scored.grid_error),
            },
        )

    def _transfer(
        self, run: _Run, record: TargetRecord, primary: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Does friction tuned on Langtang's arrivals carry over to the six sites?"""
        about = {**_SENSITIVITY, "blind": False}
        used = [obs for obs in record.arrivals if math.isfinite(run.scored.grid_error[obs.id])]
        if not used:
            return {**about, **_not_evaluated("no arrival at Langtang has a measured grid error")}
        ln_like = np.zeros(run.stage1.size)
        for obs in used:
            x = _predictions(run.site, run.forecast_paths, obs, self.wet_index)
            ln_like = ln_like + ln_likelihood(obs, x, run.scored.sigma[obs.id])
        release = run.inputs.release
        grid = PopulationGrid.one_friction(self.protocol, self.runner.box)
        surface = ln_site_surface(grid, Evidence(run.stage1, ln_like, release), Tier.public)
        if surface is None:
            return {**about, **_not_evaluated("no member reproduces the arrivals at Langtang")}
        fits = normalise(
            ln_like
            + ln_volume_prior(release, Tier.public, run.stage1.ln_volume_factor)
            - run.stage1.ln_density
        )
        size = effective_sample_size(fits)
        enough = self.protocol["validity"]["min_effective_sample_size_likelihood"]

        def spread(ln_values: F64) -> list[float]:
            found = Forecast.of(np.exp(ln_values), fits)
            return [found.quantile(p) for p in (0.05, 0.5, 0.95)]

        posterior = population_posterior(grid, [surface])
        sites = self._from_elsewhere(
            grid, dict.fromkeys(self.events, posterior), "langtang_friction", primary
        )
        return {
            **about,
            "arrivals_used": [obs.id for obs in used],
            "arrivals_without_a_measured_grid_error": sorted(
                {obs.id for obs in record.arrivals} - {obs.id for obs in used}
            ),
            "langtang_effective_sample_size": size,
            "langtang_rests_on_too_few_members": size < enough,
            "langtang_mu_5_50_95": spread(run.stage1.ln_mu),
            "langtang_xi_m_s2_5_50_95": spread(run.stage1.ln_xi),
            "sites": sites,
            "all_sites": _tally(sites),
            "primary_result": _tally(self._primary_standings(primary)),
        }


_SENSITIVITY = {"analysis": "sensitivity", "decides": "nothing"}


def _no_r8(why: str) -> Outcome:
    return Outcome("R8", Verdict.not_evaluated, why)


def _standing(
    forecast: Mapping[str, Any], baselines: Mapping[str, Any], endpoint: str
) -> dict[str, Any]:
    """How one forecast did on the primary endpoint, in the terms of R2 and R3.

    A contested observation is also judged at each of its readings alone, as the rules do (A2).
    """

    def judged(row: Mapping[str, Any], rows: Mapping[str, Any]) -> dict[str, Any]:
        against = baseline_scores(rows)
        return {
            "miss": row["miss"],
            "score_ln": row["score_ln"],
            "skill_over_best_baseline": skill(row["score_ln"], best_baseline(against).score),
            "beats_every_baseline": wins_over(_graded(row), against),
        }

    row = forecast["endpoints"][endpoint]
    out = judged(row, baselines)
    if "by_reading" in row:
        out["by_reading"] = {
            label: judged(one, baselines["by_reading"][label])
            for label, one in row["by_reading"].items()
        }
    return out


def _at_every_reading(entry: Mapping[str, Any], what: str) -> list[bool]:
    """`miss` or `beats_every_baseline` as recorded and at each reading of the observation."""
    standing = entry["primary_endpoint"]
    return [bool(one[what]) for one in (standing, *standing.get("by_reading", {}).values())]


def _tally(sites: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Counts over the sites that were evaluated. One that failed R1 is a miss and no win (A16).

    A site whose observation is contested is a hit, or a win, only if it is one as recorded and at
    every reading. The wide interval alone is easy to hit (A2). `turns_on_a_reading` names the sites
    where the readings disagree. Skill is that of the recorded interval.
    """
    done = {key: entry for key, entry in sites.items() if "not_evaluated" not in entry}
    gains = [
        entry["primary_endpoint"]["skill_over_best_baseline"]
        if entry["usable"]
        else min(entry["primary_endpoint"]["skill_over_best_baseline"], 0.0)
        for entry in done.values()
    ]
    return {
        "evaluated": sorted(done),
        "not_evaluated": sorted(set(sites) - set(done)),
        "failed_R1": sorted(key for key, entry in done.items() if not entry["usable"]),
        "missed": sorted(
            key
            for key, entry in done.items()
            if any(_at_every_reading(entry, "miss")) or not entry["usable"]
        ),
        "beats_every_baseline": sorted(
            key
            for key, entry in done.items()
            if all(_at_every_reading(entry, "beats_every_baseline")) and entry["usable"]
        ),
        "turns_on_a_reading": sorted(
            key
            for key, entry in done.items()
            if any(
                len(set(_at_every_reading(entry, what))) > 1
                for what in ("miss", "beats_every_baseline")
            )
        ),
        "mean_skill_over_best_baseline": sum(gains) / len(gains) if gains else None,
    }


# -- everything, in order --------------------------------------------------------------------------


def registered_report(
    runner: Runner, save: Callable[[dict[str, Any]], None] = lambda _: None
) -> dict[str, Any]:
    """Every registered analysis. `save` gets the result once before the target is run at all.

    The target's members take hours, and they come last, so what does not depend on them is
    written first.
    """
    main = Evaluation(runner)
    primary = {"analysis": "primary", "decides": "R1 to R7", **main.report()}
    variants: dict[str, dict[str, Any]] = {}
    for factor in runner.protocol["population_model"]["sensitivity_scale_multipliers"]:
        variants[f"spread_x{factor:g}"] = main.report(scale_multiplier=factor)
    variants["without_zero_entrainment_members"] = main.report(entrained_only=True)
    variants["tier_F"] = Evaluation(runner, tier=Tier.F).report()
    for index, depth in enumerate(WET_DEPTHS_M[1:], 1):
        variants[f"wet_{depth:g}_m"] = Evaluation(runner, wet_index=index).report()
    sensitivities: dict[str, Any] = {
        name: {**_SENSITIVITY, "verdicts_that_differ": _differences(primary, report), **report}
        for name, report in variants.items()
    }
    sensitivities["pooled_within_class"] = main.within_class(primary)
    document: dict[str, Any] = {"primary": primary, "sensitivities": sensitivities}
    save(document)
    document["target"] = main.target(primary)
    save(document)
    return document


def _differences(primary: Mapping[str, Any], other: Mapping[str, Any]) -> dict[str, list[str]]:
    """Rules of all six sites that come out otherwise. Section 11 has such a verdict reported as
    dependent on a design choice; the primary one stands."""

    def verdicts(report: Mapping[str, Any]) -> dict[str, str]:
        return {r["rule"]: r["verdict"] for r in report["rules"] if r["rule"] != "R1"}

    ours, theirs = verdicts(primary), verdicts(other)
    return {rule: [ours[rule], theirs[rule]] for rule in ours if ours[rule] != theirs[rule]}
