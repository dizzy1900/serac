"""Steps 7 and 9: scores, baselines and rules, once the forecasts are on disk and hashed.

This is the only module that opens an observation file. `baseline_table` needs no simulation and
can be run at any time. `evaluate` needs every unblocked event's members and refuses otherwise.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.adapters.eo.cog_window import read_grid
from serac.adapters.storage.manifest_ledger import sha256_of_file
from serac.benchmark import baselines as bl
from serac.benchmark.inference import (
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
    population_posterior,
)
from serac.benchmark.packs import (
    PACKS_DIR,
    AreaOf,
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
from serac.benchmark.rules import (
    ArrivalCheck,
    Outcome,
    Validity,
    Verdict,
    r1_validity,
    r2_calibration,
    r3_skill,
    r4_learning,
    r5_no_late_surprises,
    r6_arrival_accuracy,
    r7_footprint,
    settle,
)
from serac.benchmark.runner import FreezeError, Runner
from serac.benchmark.scoring import (
    Forecast,
    footprint_score_km2,
    interval_probability,
    is_miss,
    outline_probability,
    paired_point_score,
    trimline_pairs,
    windowed_crps,
)
from serac.benchmark.simulate import (
    TRANSECT_READINGS,
    MemberResult,
    Site,
    build_site,
    load_path,
    predict,
    touches_edge,
)

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]

TRIMLINE_SPACING_M = 100.0
FOOTPRINT_CELLS = 2.0
BASELINES = ("B1", "B2", "B3", "B4", "B5")
"""B6 is M4 itself with flat friction, so it is not a competitor in R3."""
ARRIVAL_RULE_ENDPOINTS = {"CHA": "arrival_T3", "BON": "arrival_pra"}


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
        "miss": is_miss(pooled, low, high),
        "probability_of_observed_interval": interval_probability(pooled, low, high),
    }


# -- baselines -------------------------------------------------------------------------------------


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
    root: Path, event: Event, fit: bl.LogLogFit, speeds: F64
) -> dict[str, dict[str, Any]]:
    """Every baseline that applies to every scored endpoint of one event."""
    inputs, observed = event.inputs, event.observed
    traced = load_path(root, inputs)
    path = traced.profile
    volume = inputs.release.volume_m3.middle
    # Reach and arrival need only the path, which is committed even where the terrain may not be.
    mapped = observed.outline is not None
    if mapped or any(obs.quantity is Quantity.area_km2 for obs in observed.endpoints):
        dem, window = read_grid(root / inputs.path_terrain.path)
        flooded = bl.b3_footprint(dem, traced, window.cell, volume)
    out: dict[str, dict[str, Any]] = {}
    for obs in observed.endpoints:
        if obs.role is Role.descriptive or obs.shape is Shape.at_least:
            continue
        forecasts: dict[str, list[Forecast]] = {}
        off_path: dict[str, float] = {}
        if obs.quantity is Quantity.reach_km:
            reach, beyond = bl.b1_reach_km(path, volume)
            b2 = bl.b2_reach_km(path, inputs.release, fit)
            forecasts = {"B1": [Forecast.of(np.array([reach]))], "B2": [b2.forecast]}
            off_path = {"B1": float(beyond), "B2": b2.beyond_path_share}
        elif obs.quantity is Quantity.arrival_s and obs.transect_id is not None:
            at = _transect_readings(inputs, obs.transect_id)
            forecasts = {
                "B4": [bl.b4_arrival_s(path, inputs.release, fit, s) for s in at],
                "B5": [bl.b5_arrival_s(speeds, s) for s in at],
            }
        elif obs.quantity is Quantity.area_km2:
            land = np.isfinite(dem)
            if inputs.sink is not None:
                land &= dem > inputs.sink.max_elevation_m
            if obs.region_id is not None:
                ceiling = inputs.region(obs.region_id).max_elevation_m
                if ceiling is not None:
                    land &= dem <= ceiling
            area = float((flooded & land).sum()) * window.cell**2 / 1e6
            forecasts = {"B3": [Forecast.of(np.array([area]))]}
        if not forecasts:
            continue
        rows: dict[str, Any] = {name: score_scalar(obs, f) for name, f in forecasts.items()}
        for name, share in off_path.items():
            rows[name]["beyond_path_share"] = share
        out[obs.id] = {"observed": [obs.low, obs.high], "quantity": obs.quantity.value, **rows}
        if obs.readings:
            out[obs.id]["by_reading"] = {
                label: {
                    "observed": [one.low, one.high],
                    **{name: score_scalar(one, f) for name, f in forecasts.items()},
                }
                for label, one in obs.alone().items()
            }
    if mapped:
        chance = flooded.astype(np.float64)
        out["footprint"] = {"B3": _footprint_score(root, event, chance, dem.shape, window)}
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


def baseline_scores(rows: Mapping[str, Any]) -> dict[str, float]:
    """The scores of the baselines in one endpoint's entry of the table."""
    return {name: float(rows[name]["score_ln"]) for name in BASELINES if name in rows}


def _transect_readings(inputs: EventInputs, transect_id: str) -> F64:
    span = inputs.transect(transect_id).chainage_km
    share = (np.arange(TRANSECT_READINGS) + 0.5) / TRANSECT_READINGS
    return np.asarray(1000.0 * (span.low + (span.high - span.low) * share), dtype=np.float64)


def baseline_table(
    root: Path, protocol: Mapping[str, Any], packs_dir: Path = PACKS_DIR
) -> dict[str, Any]:
    """B1 to B5 on every site, each fitted without the site it is scored on. No simulation."""
    events = {
        site: load_event(root, event_id, packs_dir)
        for site, event_id in primary_events(protocol).items()
    }
    floors = protocol["structural_error_sigma_ln"]
    sites = {}
    for site, event in sorted(events.items()):
        fit = training_fit(events, site)
        speeds = training_speeds(events, site)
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
            "b5_other_site_speeds_m_s": [round(float(s), 1) for s in speeds],
            "best_possible_score_ln": best_possible_score(
                primary,
                float(floors[primary.family.value]),
                event.inputs.transect(primary.transect_id) if primary.transect_id else None,
            ),
            "endpoints": score_baselines(root, event, fit, speeds),
        }
    return sites


# -- footprints ------------------------------------------------------------------------------------


def _footprint_score(
    root: Path, event: Event, probability: F64, shape: tuple[int, ...], window: Any
) -> dict[str, Any] | None:
    """Score an inundation probability map against the event's outline, if it has one here."""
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
    if shapes.crs is None:
        shapes = shapes.set_crs(outline.epsg)
    shapes = shapes.to_crs(window.epsg)
    if outline.kind is OutlineKind.polygon:
        inside = ~geometry_mask(list(shapes.geometry), shape, window.transform)
        observed = outline_probability(inside, FOOTPRINT_CELLS)
        return {
            "score_km2": footprint_score_km2(probability, observed, window.cell),
            "score_km2_if_nothing_forecast": footprint_score_km2(
                np.zeros(shape), observed, window.cell
            ),
            "observed_km2": float(inside.sum()) * window.cell**2 / 1e6,
            "forecast_km2": float(probability.sum()) * window.cell**2 / 1e6,
        }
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


def _predictions(site: Site, paths: Sequence[Path], obs: Observation, wet_index: int) -> F64:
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
            )
            for path in paths
        ]
    )


def _grid_error(coarse: F64, fine: F64) -> float:
    """Root-mean-square of ln(coarse/fine) over pairs where both are finite and positive."""
    a, b = coarse[: fine.shape[0]].mean(axis=1), fine.mean(axis=1)
    ok = np.isfinite(a) & np.isfinite(b) & (a > 0) & (b > 0)
    if not ok.any():
        return math.inf
    return float(np.sqrt(np.mean(np.log(a[ok] / b[ok]) ** 2)))


@dataclass
class _SiteRun:
    event: Event
    site: Site
    stage1: Members
    forecast_paths: list[Path]
    fine_paths: list[Path]
    fine_site: Site
    sigma: dict[str, float]
    grid_error: dict[str, float]
    predicted: dict[str, F64]


@dataclass(frozen=True)
class _Judged:
    """What rules R2 to R6 are told about one site, under one reading of its observations."""

    model: float | None
    flat: float | None
    miss: bool | None
    baselines: dict[str, float]
    check: ArrivalCheck | None


def _judge(
    event: Event,
    table: Mapping[str, Any],
    forecast: Mapping[str, Any] | None,
    *,
    resolved: bool,
    contested: str = "",
    label: str = "",
) -> _Judged:
    """One site as the rules see it, with `contested` taken at its reading `label`, if given."""

    def of(rows: Mapping[str, Any], endpoint: str) -> Mapping[str, Any]:
        found: Mapping[str, Any] = rows[endpoint]
        return found["by_reading"][label] if endpoint == contested else found

    key, primary = event.inputs.site, event.observed.primary.id
    check = None
    if key in ARRIVAL_RULE_ENDPOINTS:
        obs = event.observed.endpoint(ARRIVAL_RULE_ENDPOINTS[key])
        pooled = None if forecast is None else forecast["_pooled"].get(obs.id)
        seen = obs.alone()[label] if obs.id == contested else obs
        check = ArrivalCheck(f"{key}:{obs.transect_id}", pooled, *seen.plausible())
    scored = resolved and forecast is not None
    return _Judged(
        of(forecast["endpoints"], primary)["score_ln"] if scored and forecast else None,
        of(forecast["flat"], primary)["score_ln"] if scored and forecast else None,
        of(forecast["endpoints"], primary)["miss"] if scored and forecast else None,
        baseline_scores(of(table, primary)),
        check,
    )


def _readings_of_site(
    event: Event, table: Mapping[str, Any], forecast: Mapping[str, Any] | None, *, resolved: bool
) -> dict[str, _Judged]:
    """The site as recorded, under "", and once for each reading of an endpoint the rules use."""
    out = {"": _judge(event, table, forecast, resolved=resolved)}
    used = {event.observed.primary.id, ARRIVAL_RULE_ENDPOINTS.get(event.inputs.site, "")} - {""}
    for endpoint in sorted(used):
        for label in event.observed.endpoint(endpoint).alone():
            out[f"{event.inputs.site}:{endpoint}:{label}"] = _judge(
                event, table, forecast, resolved=resolved, contested=endpoint, label=label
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
        model = {site: j.model for site, j in sites.items()}
        checks = [c for site in ARRIVAL_RULE_ENDPOINTS if (c := sites[site].check) is not None]
        return [
            r2_calibration({site: j.miss for site, j in sites.items()}, protocol),
            r3_skill(model, {site: j.baselines for site, j in sites.items()}, protocol),
            r4_learning(model, {site: j.flat for site, j in sites.items()}, protocol),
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

    def _load(self, site_key: str, event: Event) -> _SiteRun:
        runner, design = self.runner, self.protocol["design"]
        event_id = event.inputs.event_id
        stage1 = design_members(runner.box, design["stage1_members"], design["seed"])
        site = build_site(runner.root, event.inputs)
        fine_site = build_site(runner.root, event.inputs, refinement=2)
        forecast = self._existing(event_id, "forecast", stage1.size)
        fine = self._existing(event_id, "fine", design["fine_pairs"])
        floors = self.protocol["structural_error_sigma_ln"]
        sigma, grid_error, predicted = {}, {}, {}
        for obs in self._scored(site_key, event):
            predicted[obs.id] = _predictions(site, forecast, obs, self.wet_index)
            half = _predictions(fine_site, fine, obs, self.wet_index)
            grid_error[obs.id] = _grid_error(predicted[obs.id], half)
            extra = grid_error[obs.id] if math.isfinite(grid_error[obs.id]) else 0.0
            sigma[obs.id] = math.hypot(floors[obs.family.value], extra)
        return _SiteRun(
            event, site, stage1, forecast, fine, fine_site, sigma, grid_error, predicted
        )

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

    def _existing(self, event_id: str, stage: str, n: int) -> list[Path]:
        from serac.benchmark.runner import MEMBERS_DIR

        folder = (
            self.runner.root / MEMBERS_DIR / f"v{self.runner.solver_version}" / event_id / stage
        )
        paths = [folder / f"{i:04d}.npz" for i in range(n)]
        missing = [p.name for p in paths if not p.is_file()]
        listing = folder.with_suffix(".sha256")
        if missing or not listing.is_file():
            raise FreezeError(
                f"{event_id} {stage}: {len(missing)} of {n} members missing or not hashed; every "
                "unblocked event is forecast before any is scored"
            )
        recorded = dict(line.split("  ")[::-1] for line in listing.read_text().splitlines())
        for path in paths:
            if recorded.get(path.name) != sha256_of_file(path):
                raise FreezeError(f"{path} is not the member that was hashed before scoring")
        return paths

    # -- likelihood ----------------------------------------------------------------------------

    def _ln_like(self, run: _SiteRun, predicted: Mapping[str, F64]) -> F64:
        total = np.zeros(next(iter(predicted.values())).shape[0])
        for obs in run.event.observed.likelihood_endpoints:
            if obs.id in predicted:
                total = total + ln_likelihood(obs, predicted[obs.id], run.sigma[obs.id])
        return total

    def evidence(self) -> dict[str, Evidence]:
        """Each site's members, second stage included, with their likelihoods."""
        out = {}
        for key, run in self.runs.items():
            wanted = [
                obs for obs in run.event.observed.likelihood_endpoints if obs.id in run.predicted
            ]

            def ln_like_at(
                members: Members,
                wet_index: int,
                run: _SiteRun = run,
                wanted: Sequence[Observation] = wanted,
            ) -> F64:
                paths = list(run.forecast_paths)
                if members.size > run.stage1.size:
                    paths += self.runner.run_members(
                        run.event.inputs.event_id, members, "likelihood", start=run.stage1.size
                    )
                x = {obs.id: _predictions(run.site, paths, obs, wet_index) for obs in wanted}
                return self._ln_like(run, x)

            # The primary wet depth chooses the members whatever is being scored, so the depth
            # sensitivities reuse them instead of tripling the runs.
            members, ln_like, _ = likelihood_members(
                self.protocol,
                self.runner.box,
                run.stage1,
                partial(ln_like_at, wet_index=0),
                run.event.inputs.release,
            )
            if self.wet_index != 0:
                ln_like = ln_like_at(members, self.wet_index)
            out[key] = Evidence(members, ln_like, run.event.inputs.release)
        return out

    # -- the report ----------------------------------------------------------------------------

    def report(self, *, scale_multiplier: float = 1.0) -> dict[str, Any]:
        grid = PopulationGrid.from_protocol(self.protocol, self.runner.box, scale_multiplier)
        surfaces = {
            key: ln_site_surface(grid, site, self.tier) for key, site in self.evidence().items()
        }
        sites: dict[str, Any] = {}
        outcomes: list[Outcome] = []
        judged: dict[str, dict[str, _Judged]] = {}
        foot: dict[str, float | None] = {}
        foot_b3: dict[str, float] = {}
        for key, event in sorted(self.events.items()):
            primary = event.observed.primary
            table = score_baselines(
                self.runner.root,
                event,
                training_fit(self.events, key),
                training_speeds(self.events, key),
            )
            for name, column in (("score_km2", "BLA"), ("score_pairs", "CHA")):
                if key == column and "footprint" in table and name in table["footprint"]["B3"]:
                    foot_b3[key] = table["footprint"]["B3"][name]
            entry: dict[str, Any] = {"event_id": event.inputs.event_id, "baselines": table}
            sites[key] = entry
            if key not in self.runs:
                entry["not_run"] = self.blocked[key]
                judged[key] = _readings_of_site(event, table, None, resolved=False)
                continue
            run = self.runs[key]
            posterior = population_posterior(
                grid, [surface for other, surface in surfaces.items() if other != key]
            )
            forecast = self._held_out(run, grid, posterior, f"{scale_multiplier:g}")
            entry.update(forecast)
            validity = Validity(
                forecast["effective_sample_size"],
                forecast["edge_weight"],
                forecast["time_limit_weight"],
                primary.family is not Family.arrival,
                run.grid_error[primary.id],
            )
            r1 = r1_validity(key, validity, self.protocol)
            outcomes.append(r1)
            unresolved = r1.verdict is Verdict.failed and "unresolved" in r1.says
            judged[key] = _readings_of_site(event, table, forecast, resolved=not unresolved)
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
            "sites": sites,
            "rules": [
                {"rule": o.rule, "verdict": o.verdict.value, "says": o.says, **o.detail}
                for o in outcomes
            ],
        }

    def _held_out(
        self, run: _SiteRun, grid: PopulationGrid, posterior: F64, label: str
    ) -> dict[str, Any]:
        """Forecast one site from the others, topping up its members if too few carry weight."""
        release = run.event.inputs.release
        event_id = run.event.inputs.event_id
        members, weights, batches = forecast_members(
            self.protocol, self.runner.box, grid, posterior, run.stage1, release, self.tier
        )
        paths = list(run.forecast_paths)
        if batches:
            # The population depends on what is being scored, so its extra members do too.
            stage = f"top_up_{self.tier.value}_w{self.wet_index}_s{label}"
            paths += self.runner.run_members(event_id, members, stage, start=run.stage1.size)
        flat = flat_weights(self.runner.box, members, release, self.tier)
        out: dict[str, Any] = {
            "effective_sample_size": effective_sample_size(weights),
            "top_up_batches": batches,
            "endpoints": {},
            "flat": {},
            "_pooled": {},
        }
        for obs in self._scored(run.event.inputs.site, run.event):
            x = _predictions(run.site, paths, obs, self.wet_index)
            for name, w in (("endpoints", weights), ("flat", flat)):
                readings = [Forecast.of(x[:, k], w, run.sigma[obs.id]) for k in range(x.shape[1])]
                out[name][obs.id] = score_scalar(obs, readings)
                if obs.readings:
                    out[name][obs.id]["by_reading"] = {
                        label: score_scalar(one, readings) for label, one in obs.alone().items()
                    }
            out["_pooled"][obs.id] = Forecast.of(
                x.ravel(), np.repeat(weights / x.shape[1], x.shape[1]), run.sigma[obs.id]
            )
        edge = limit = 0.0
        probability = np.zeros(run.site.bed.shape)
        from serac.benchmark.simulate import WET_DEPTHS_M

        for w, path in zip(weights, paths, strict=True):
            result = MemberResult.load(path)
            edge += float(w) * touches_edge(run.site, result, self.wet_index)
            limit += float(w) * result.hit_time_limit
            probability += w * (result.max_depth >= WET_DEPTHS_M[self.wet_index])
        out["edge_weight"], out["time_limit_weight"] = edge, limit
        out["footprint"] = _footprint_score(
            self.runner.root, run.event, probability, probability.shape, run.site.window
        )
        return out
