"""`invert_event(...) -> ForceHistory`: the whole M2 lane, end to end.

The order matters and is not negotiable:

1. prepare the waveforms and select the contributing channels;
2. **check the geometry and refuse if it cannot support a location** -- before any inversion
   runs, so a good-looking fit can never argue the refusal away;
3. grid-search the location on a coarse force basis (gSF);
4. re-invert at full resolution at the chosen node, with lambda from the L-curve (from the
   marginal likelihood under 0.4.0);
5. estimate the mass twice, once against the DEM and once from the waveform alone;
6. bootstrap for the 5-95% envelope and every published interval;
7. assemble a `ForceHistory`, whose validators then check that the envelope really does
   bracket the median and that the mass really is an interval.

The default is config 0.1.0. The opt-in 0.2.1 (ADR-0018) reads other records and checks them, and is
otherwise the same.

The opt-in 0.3.0 (ADR-0021, `reports/m2/PREREGISTRATION_v03.md`) keeps that order and changes what
counts as support: `screen` measures each channel's noise, drops channels without signal, and
holds the solution to five tests instead of one fit floor. It is a separate function because
the noise and earthquake nulls must run exactly the decision an event run does.

Config 0.4.0 (ADR-0027, `reports/m2/PREREGISTRATION_v04.md`) keeps all of that and changes the
kernels, the constraint on the force, the choice of lambda and the definition of the bearing.

A refusal is a first-class outcome, not an error: it returns a `ForceHistory` with
`status="failed"`, the geometry stated in `notes`, and **no location**.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from serac.domain.detection import DetectionLocation
from serac.domain.force_history import (
    BootstrapInfo,
    ForceHistory,
    GreensProvenance,
    Interval,
    MassEstimate,
)
from serac.domain.seismic import Sncl
from serac.errors import SeracError
from serac.models.lfh.bootstrap import (
    BootstrapDraws,
    azimuth_interval,
    force_azimuth,
    interval_of,
    published_mass,
    run_bootstrap,
)
from serac.models.lfh.cache import load as load_prepared
from serac.models.lfh.cache import preparation_key
from serac.models.lfh.cache import store as store_prepared
from serac.models.lfh.config import LFH_CONFIG_VERSION, LfhConfig
from serac.models.lfh.gsf import (
    GreensCache,
    GridSearchResult,
    NodeSystems,
    TrialLocation,
    grid_search,
    kernels_for,
)
from serac.models.lfh.inversion import (
    InversionResult,
    TraceKernel,
    invert,
    predict,
    solve_normal,
)
from serac.models.lfh.mass import (
    EstimatorResult,
    ForceSummary,
    dem_trajectory_estimate,
    seismic_impulse_estimate,
    summarise,
)
from serac.models.lfh.references import LfhTarget
from serac.models.lfh.support import Support, SupportTest, assess, peak_of, station_systems
from serac.models.lfh.trajectory import (
    TerrainProfile,
    TerrainUnavailableError,
    read_terrain_profile,
    runout_bearing_of,
)
from serac.models.lfh.waveforms import (
    Geometry,
    StationChannel,
    cap_stations,
    geometry_of,
    noise_gate,
    noise_weights,
    prepare_channels,
    read_event_waveforms,
    refusal_reason,
    sane_channels,
    select_channels,
    station_weights,
)
from serac.ports.greens import GreensLibrary
from serac.ports.ledger import ManifestLedger

INVERSION_METHOD = "gSF grid search + second-difference Tikhonov single-force least squares"

#: How far along the force azimuth the DEM profile is sampled. Long enough for a Himalayan
#: runout, short enough to stay inside the committed GLO-30 crops.
DEM_PROFILE_LENGTH_M = 20_000.0

#: First in the notes of every force history an opt-in version computes, so that a reader of the
#: JSON alone sees it. Remove it only with the fault it describes (known gap 82).
OPT_IN_WARNING = (
    "EXPLORATORY, NOT VALIDATED: the band-pass damages the Green's functions (RELEASE_STATUS.md "
    "known gap 82), so do not rely on this force, mass or bearing. It must not feed M4 or M5."
)

#: The same for 0.4.0, whose kernels are whole (known gap 100).
REPAIRED_WARNING = (
    "EXPLORATORY, NOT VALIDATED: config 0.4.0 broke five of its own thirteen rules "
    "(RELEASE_STATUS.md known gap 100), so do not rely on this force, mass or bearing. It must not "
    "feed M4 or M5."
)


#: In the notes of every computed run, of any version. Records stored before it do not have it.
KNOWN_LIMITS = (
    "KNOWN LIMITS (RELEASE_STATUS.md known gaps 101, 102, 130, 131): the bearing can come out "
    "reversed without any test noticing, so do not use it. The force of a push of about 30 s or "
    "less comes out too small. The mass assumes one slope, and its interval is too narrow for a "
    "slide whose slope changes."
)


def warning_for(config: LfhConfig) -> str:
    """What opens the notes of a computed run: nothing for 0.1.0, whose records are sealed."""
    if config.config_version == LFH_CONFIG_VERSION:
        return ""
    return f"{OPT_IN_WARNING if config.repair is None else REPAIRED_WARNING} "


#: Where 0.2.1 finds its records, and where 0.3 finds the longer ones it needs, one directory
#: per station set. The LH-only set of 0.2.1 is 0.1.0's own records.
MULTIBAND_RECORDS = Path("data/fixtures/lfh/multiband")
LONG_RECORDS = Path("data/fixtures/lfh/long")
STATION_SETS = ("multiband", "lh")
#: Seconds before and after origin in the records 0.2.1 reads.
SHORT_RECORD_S = (180.0, 840.0)


class EventWithheldError(SeracError):
    """This config may not touch this event yet."""


def station_set_for(config: LfhConfig, station_set: str | None = None) -> str:
    """The station set a run uses: 0.1.0 has only `lh`, later versions default to `multiband`."""
    if station_set is not None and station_set not in STATION_SETS:
        raise ValueError(f"unknown station set {station_set!r}; known: {', '.join(STATION_SETS)}")
    if config.inputs is None:
        if station_set == "multiband":
            raise ValueError(f"config {config.config_version} reads LH? channels only")
        return "lh"
    return station_set or "multiband"


def fixture_dir_for(target: LfhTarget, config: LfhConfig, station_set: str | None = None) -> Path:
    chosen = station_set_for(config, station_set)
    if config.noise is not None:
        return LONG_RECORDS / chosen / target.target_id
    if chosen == "multiband":
        return MULTIBAND_RECORDS / target.target_id
    return Path(target.fixture_dir)


def short_window(stream: Any, origin_utc: datetime) -> Any:
    """The -180 s to +840 s record 0.2.1 was built on, cut from a longer one.

    0.2.1 tapers 5 % of whatever it is given and drops a channel for any gap in it, so it must
    not see the two hours 0.3 needs. Records that already start there are returned untouched.
    """
    from obspy import UTCDateTime

    origin = UTCDateTime(origin_utc.timestamp())
    if min(trace.stats.starttime for trace in stream) >= origin - SHORT_RECORD_S[0] - 1.0:
        return stream
    return stream.slice(origin - SHORT_RECORD_S[0], origin + SHORT_RECORD_S[1])


@dataclass
class Screening:
    """Config 0.3's decision on one set of records, and everything it measured on the way."""

    channels: list[StationChannel]
    pre_gate: list[StationChannel]
    geometry: Geometry | None
    tests: list[SupportTest]
    notes: list[str] = field(default_factory=list)
    weights: dict[str, float] = field(default_factory=dict)
    grid: GridSearchResult | None = None
    kernels: list[TraceKernel] = field(default_factory=list)
    final: InversionResult | None = None
    support: Support | None = None
    pre_gate_variance_reduction: float | None = None
    gate_sensitivity: dict[str, float | None] = field(default_factory=dict)
    timings_s: dict[str, float] = field(default_factory=dict)

    @property
    def refusal(self) -> str | None:
        """Every failed test in one sentence, or None when the solution may be published."""
        failed = [f"{test.name}: {test.detail}" for test in self.tests if not test.passed]
        return "; ".join(failed) or None


def _solve_at(
    channels: list[StationChannel],
    location: TrialLocation,
    config: LfhConfig,
    cache: GreensCache,
) -> InversionResult:
    """Full-resolution solution at one node, with its own weights and L-curve corner."""
    reg = config.regularisation
    return invert(
        kernels_for(channels, location, cache, noise_weights(channels, config)),
        n_basis=config.n_source_samples,
        stride=1,
        shift=config.greens_shift_samples,
        dt=config.dt_s,
        lambda_min=reg.lambda_min,
        lambda_max=reg.lambda_max,
        n_lambda=reg.n_lambda,
        independent_share=config.independent_share,
        **config.constraints,
    )


def screen(
    prepared: list[StationChannel],
    *,
    source_lat: float,
    source_lon: float,
    config: LfhConfig,
    cache: GreensCache,
    systems: NodeSystems | None = None,
    diagnostics: bool = True,
    progress: Callable[[int], None] | None = None,
) -> Screening:
    """Config 0.3 from prepared channels to a decision: gate, geometry, inversion, R1-R5.

    Event runs, noise windows and earthquake windows all go through here. `diagnostics=False`
    skips the numbers section 4.6 of the pre-registration only reports.
    """
    if config.noise is None:
        raise ValueError("screen() needs a config with a noise model (0.3.0 or later)")
    timings: dict[str, float] = {}
    sane, notes = sane_channels(prepared, config)
    gated, gate_notes = noise_gate(sane, config)
    channels, cap_notes = cap_stations(gated, config)
    geometry = geometry_of(channels) if channels else None
    reason = (
        "no channel is clearly above its own noise"
        if geometry is None
        else refusal_reason(geometry, config)
    )
    out = Screening(
        channels=channels,
        pre_gate=sane,
        geometry=geometry,
        tests=[
            SupportTest(
                "R1 geometry",
                reason is None,
                reason or (geometry.describe() if geometry else ""),
            )
        ],
        notes=[*notes, *gate_notes, *cap_notes],
        timings_s=timings,
    )
    if reason is not None:
        return out

    weights = noise_weights(channels, config)
    stride = 5 if systems is None else systems.stride
    with _Timer(timings, "grid_search_s"):
        grid = grid_search(
            channels,
            centre_lat=source_lat,
            centre_lon=source_lon,
            config=config,
            cache=cache,
            weights=weights,
            stride=stride,
            progress=progress,
            systems=systems or NodeSystems(cache, config, stride=stride),
        )
    best = grid.best.location
    reg = config.regularisation
    with _Timer(timings, "final_inversion_s"):
        kernels = kernels_for(channels, best, cache, weights)
        stations = station_systems(
            channels, kernels, n_basis=config.n_source_samples, shift=grid.shift, dt=config.dt_s
        )
        final = solve_normal(
            stations.total,
            stride=1,
            lambda_min=reg.lambda_min,
            lambda_max=reg.lambda_max,
            n_lambda=reg.n_lambda,
            independent_share=config.independent_share,
            **config.constraints,
        )
    with _Timer(timings, "support_s"):
        support = assess(channels, kernels, stations, final, shift=grid.shift, config=config)
    out.weights, out.grid, out.kernels = weights, grid, kernels
    out.final, out.support = final, support
    out.tests = [*out.tests, *support.tests]
    if diagnostics:
        with _Timer(timings, "diagnostics_s"):
            _add_diagnostics(out, best, config, cache)
    return out


def _add_diagnostics(
    out: Screening, location: TrialLocation, config: LfhConfig, cache: GreensCache
) -> None:
    """Reported, never used to pass or refuse."""
    assert config.noise is not None and out.final is not None
    unit = {c.key: 1.0 for c in out.pre_gate}
    reductions = []
    for kernel in kernels_for(out.pre_gate, location, cache, unit):
        model = predict(
            kernel.kernels,
            out.final.forces,
            n_time=kernel.data.size,
            shift=config.greens_shift_samples,
            dt=config.dt_s,
        )
        reductions.append(
            1.0 - float(np.sum((kernel.data - model) ** 2)) / float(kernel.data @ kernel.data)
        )
    out.pre_gate_variance_reduction = float(np.mean(reductions))
    for threshold in config.noise.report_gates:
        kept, _ = noise_gate(out.pre_gate, config, threshold=threshold)
        kept, _ = cap_stations(kept, config)
        refused = not kept or refusal_reason(geometry_of(kept), config) is not None
        out.gate_sensitivity[f"{threshold:g}"] = (
            None if refused else peak_of(_solve_at(kept, location, config, cache).forces)
        )


@dataclass
class InversionRun:
    """Everything the run produced, including the parts that do not fit the contract.

    `ForceHistory` is the published artefact; this carries the diagnostics a report needs --
    the L-curve, the variance-reduction surface, the per-station geometry, the timings and
    every note about a dropped channel.
    """

    force_history: ForceHistory
    target: LfhTarget
    config: LfhConfig
    geometry: Geometry | None = None
    channels: list[StationChannel] = field(default_factory=list)
    grid: GridSearchResult | None = None
    final: InversionResult | None = None
    summary: ForceSummary | None = None
    draws: BootstrapDraws | None = None
    estimator_a: EstimatorResult | None = None
    estimator_b: EstimatorResult | None = None
    terrain: TerrainProfile | None = None
    notes: list[str] = field(default_factory=list)
    timings_s: dict[str, float] = field(default_factory=dict)
    greens_cache_keys: list[str] = field(default_factory=list)
    screening: Screening | None = None
    fixture_dir: str | None = None

    @property
    def refused(self) -> bool:
        return self.force_history.status == "failed"


class _Timer:
    def __init__(self, timings: dict[str, float], name: str) -> None:
        self.timings, self.name = timings, name

    def __enter__(self) -> _Timer:
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        self.timings[self.name] = time.perf_counter() - self.start


def _sncls(channels: list[StationChannel]) -> list[Sncl]:
    seen: dict[str, Sncl] = {}
    for channel in channels:
        if channel.key not in seen:
            seen[channel.key] = Sncl(
                network=channel.network,
                station=channel.station,
                location=channel.location,
                channel=channel.channel,
            )
    return [seen[key] for key in sorted(seen)]


def _terrain_profile(
    target: LfhTarget,
    repo: Path,
    location: TrialLocation,
    azimuth_deg: float,
    max_distance_m: float,
    notes: list[str],
) -> TerrainProfile | None:
    if target.dem_fixture is None:
        notes.append(
            f"No DEM crop is committed for {target.target_id}, so the DEM-trajectory mass "
            "estimator falls back to a published fall height and runout."
        )
        return None
    path = repo / target.dem_fixture
    if not path.exists():
        notes.append(f"DEM fixture {target.dem_fixture} is missing; the terrain solve was skipped.")
        return None
    try:
        return read_terrain_profile(
            path,
            source_lat=location.latitude,
            source_lon=location.longitude,
            azimuth_deg=azimuth_deg,
            max_distance_m=max_distance_m,
        )
    except TerrainUnavailableError as exc:
        notes.append(f"DEM profile unavailable: {exc}")
        return None


def _refusal(
    target: LfhTarget, config: LfhConfig, geometry: Geometry | None, reason: str, notes: list[str]
) -> ForceHistory:
    """A `status='failed'` history: geometry stated, and deliberately no location."""
    detail = (
        f"REFUSED: {reason}. serac does not publish a source location it cannot support. "
        "No location, no mass and no force history are reported for this event."
    )
    return ForceHistory(
        status="failed",
        event_id=target.event_id or target.target_id,
        azimuthal_gap_deg=geometry.azimuthal_gap_deg if geometry else None,
        notes=" ".join([detail, *notes])[:8000],
    )


def invert_event(
    target: LfhTarget,
    *,
    repo: Path,
    library: GreensLibrary,
    ledger: ManifestLedger,
    config: LfhConfig,
    progress: Callable[[int], None] | None = None,
    prepared_cache_dir: Path | None = None,
    station_set: str | None = None,
) -> InversionRun:
    """Run the whole lane for one target and return the published history plus diagnostics.

    `prepared_cache_dir` memoises response removal, which is the slow non-linear-algebra part
    and the difference between the cold and warm latencies in the model card. It is optional
    and the run is identical without it.

    Config 0.3 refuses to open the two new events at all until its validation is accepted and
    the project owner has agreed (section 9 of its pre-registration).
    """
    if config.noise is not None:
        if target.role == "new_event":
            raise EventWithheldError(
                f"config {config.config_version} may not read {target.target_id}: its "
                "pre-registration (reports/m2/PREREGISTRATION_v03.md section 9, which "
                "PREREGISTRATION_v04.md keeps) withholds it until acceptance is recorded for its "
                "range and the project owner gives a separate go-ahead"
            )
        return _invert_with_noise(
            target,
            repo=repo,
            library=library,
            ledger=ledger,
            config=config,
            progress=progress,
            fixture_dir=fixture_dir_for(target, config, station_set),
        )
    fixture_dir = fixture_dir_for(target, config, station_set)
    if (repo / LONG_RECORDS).resolve() in (repo / fixture_dir).resolve().parents:
        prepared_cache_dir = None
    timings: dict[str, float] = {}
    notes: list[str] = []

    with _Timer(timings, "prepare_s"):
        cache_key = None
        prepared = None
        if prepared_cache_dir is not None:
            cache_key = preparation_key(
                repo / fixture_dir,
                origin_iso=target.origin_utc.isoformat(),
                source_lat=target.source_latitude,
                source_lon=target.source_longitude,
                config=config,
            )
            cached = load_prepared(prepared_cache_dir, cache_key)
            if cached is not None:
                prepared = cached
                timings["prepare_cache_hit"] = 1.0
        if prepared is None:
            stream, inventory = read_event_waveforms(repo / fixture_dir)
            if config.inputs is not None:
                stream = short_window(stream, target.origin_utc)
            prepared, prep_notes = prepare_channels(
                stream,
                inventory,
                origin_utc=target.origin_utc,
                source_lat=target.source_latitude,
                source_lon=target.source_longitude,
                config=config,
            )
            notes.extend(prep_notes)
            if prepared_cache_dir is not None and cache_key is not None:
                store_prepared(prepared_cache_dir, cache_key, prepared)
        channels, select_notes = select_channels(prepared, config)
        notes.extend(select_notes)

    geometry = geometry_of(channels) if channels else None
    if geometry is None:
        return InversionRun(
            force_history=_refusal(target, config, None, "no channels survived preparation", notes),
            target=target,
            config=config,
            notes=notes,
            timings_s=timings,
        )
    reason = refusal_reason(geometry, config)
    if reason is not None:
        return InversionRun(
            force_history=_refusal(target, config, geometry, reason, notes),
            target=target,
            config=config,
            geometry=geometry,
            channels=channels,
            notes=notes,
            timings_s=timings,
        )

    weights = station_weights(channels)
    cache = GreensCache(library, ledger, config)

    with _Timer(timings, "grid_search_s"):
        grid = grid_search(
            channels,
            centre_lat=target.source_latitude,
            centre_lon=target.source_longitude,
            config=config,
            cache=cache,
            weights=weights,
            progress=progress,
        )

    if grid.variance_reduction < config.stations.min_variance_reduction:
        return InversionRun(
            force_history=_refusal(
                target,
                config,
                geometry,
                (
                    f"the best-fitting trial location explains only "
                    f"{grid.variance_reduction:.3f} of the data variance, below the floor of "
                    f"{config.stations.min_variance_reduction:.2f}; {geometry.describe()}. "
                    "A least-squares inversion of records that do not contain the signal still "
                    "returns a smooth force history with a clean envelope, and an amplitude set "
                    "by noise rather than by the event, so serac reports nothing"
                ),
                notes,
            ),
            target=target,
            config=config,
            geometry=geometry,
            channels=channels,
            grid=grid,
            notes=notes,
            timings_s=timings,
            greens_cache_keys=cache.used_keys,
        )

    best = grid.best.location
    with _Timer(timings, "final_inversion_s"):
        reg = config.regularisation
        final = invert(
            kernels_for(channels, best, cache, weights),
            n_basis=config.n_source_samples,
            stride=1,
            shift=grid.shift,
            dt=config.dt_s,
            zero_endpoints=reg.zero_endpoints,
            lambda_min=reg.lambda_min,
            lambda_max=reg.lambda_max,
            n_lambda=reg.n_lambda,
        )
    return _publish(
        InversionRun(
            force_history=ForceHistory(),
            target=target,
            config=config,
            geometry=geometry,
            channels=channels,
            grid=grid,
            final=final,
            notes=notes,
            timings_s=timings,
            fixture_dir=str(fixture_dir),
        ),
        repo=repo,
        cache=cache,
        weights=weights,
    )


def _invert_with_noise(
    target: LfhTarget,
    *,
    repo: Path,
    library: GreensLibrary,
    ledger: ManifestLedger,
    config: LfhConfig,
    progress: Callable[[int], None] | None,
    fixture_dir: Path,
) -> InversionRun:
    """The 0.3 lane: `screen`, then the same estimators and bootstrap as before."""
    timings: dict[str, float] = {}
    with _Timer(timings, "prepare_s"):
        stream, inventory = read_event_waveforms(repo / fixture_dir)
        prepared, notes = prepare_channels(
            stream,
            inventory,
            origin_utc=target.origin_utc,
            source_lat=target.source_latitude,
            source_lon=target.source_longitude,
            config=config,
        )
    cache = GreensCache(library, ledger, config)
    screening = screen(
        prepared,
        source_lat=target.source_latitude,
        source_lon=target.source_longitude,
        config=config,
        cache=cache,
        progress=progress,
    )
    notes.extend(screening.notes)
    timings.update(screening.timings_s)
    run = InversionRun(
        force_history=ForceHistory(),
        target=target,
        config=config,
        geometry=screening.geometry,
        channels=screening.channels,
        grid=screening.grid,
        final=screening.final,
        notes=notes,
        timings_s=timings,
        greens_cache_keys=cache.used_keys,
        screening=screening,
        fixture_dir=str(fixture_dir),
    )
    reason = screening.refusal
    if reason is not None:
        run.force_history = _refusal(target, config, screening.geometry, reason, notes)
        return run
    return _publish(run, repo=repo, cache=cache, weights=screening.weights)


def _publish(
    run: InversionRun, *, repo: Path, cache: GreensCache, weights: dict[str, float]
) -> InversionRun:
    """Estimate the mass, bootstrap and assemble: everything after the decision to publish."""
    target, config, channels = run.target, run.config, run.channels
    geometry, grid, final = run.geometry, run.grid, run.final
    notes, timings = run.notes, run.timings_s
    assert geometry is not None and grid is not None and final is not None
    best = grid.best.location
    summary = summarise(final.forces, dt=config.dt_s)
    if final.l_curve is not None:
        chosen = int(np.argmin(np.abs(final.l_curve.lambdas - final.lambda_value)))
        corner = final.l_curve.corner_index if config.repair is None else chosen
        if corner <= 1 or corner >= final.l_curve.lambdas.size - 2:
            notes.append(
                ("The L-curve corner" if config.repair is None else "The most likely lambda")
                + " sits at the edge of the searched lambda range, so the "
                "regularisation weight is not well determined by the data."
            )

    with _Timer(timings, "terrain_s"):
        # The profile follows the direction the mass *moved*, which is opposite the force it
        # exerted: a = -F/M. Sampling along the force azimuth instead points the profile
        # uphill, and the terrain solve then has no solution at all -- which is how this was
        # caught. `read_terrain_profile` truncates at the first sample that leaves the raster,
        # so nothing beyond the committed crop is invented.
        runout_azimuth_deg = runout_bearing_of(final.forces, config)
        notes.append(
            f"Force azimuth {force_azimuth(final.forces, summary, config):.0f} deg; the mass "
            f"moved towards {runout_azimuth_deg:.0f} deg, which is the bearing the DEM profile "
            "follows."
        )
        support = run.screening.support if run.screening is not None else None
        turn = support.bearing_turn_deg if support is not None else 0.0
        if config.repair is not None and turn > config.repair.max_terrain_bearing_turn_deg:
            terrain = None
            notes.append(
                f"Leaving out one station turns the runout bearing by up to {turn:.0f} deg, more "
                f"than {config.repair.max_terrain_bearing_turn_deg:.0f}, so no terrain profile "
                "was drawn along it."
            )
        else:
            terrain = _terrain_profile(
                target,
                repo,
                best,
                runout_azimuth_deg,
                max_distance_m=DEM_PROFILE_LENGTH_M,
                notes=notes,
            )

    estimator_a = dem_trajectory_estimate(
        final.forces,
        dt=config.dt_s,
        config=config.mass,
        profile=terrain,
        published_drop_m=target.fall_height_m,
        published_runout_m=target.runout_m,
        published_source=target.geometry_source_ref,
    )
    estimator_b = seismic_impulse_estimate(
        final.forces, dt=config.dt_s, config=config.mass, half_rise=config.repair is not None
    )

    with _Timer(timings, "bootstrap_s"):
        draws = run_bootstrap(
            channels,
            location=best,
            config=config,
            cache=cache,
            weights=weights,
            lambda_value=final.lambda_value,
            profile=terrain,
            published_drop_m=target.fall_height_m,
            published_runout_m=target.runout_m,
            published_source=target.geometry_source_ref,
        )
    boot_a, boot_b, mass = published_mass(draws, estimator_a, estimator_b)

    force_history = _assemble(
        target=target,
        config=config,
        channels=channels,
        geometry=geometry,
        grid=grid,
        final=final,
        draws=draws,
        mass=mass,
        weights=weights,
        cache=cache,
        notes=notes,
        screening=run.screening,
    )
    run.force_history = force_history
    run.summary, run.draws, run.terrain = summary, draws, terrain
    run.estimator_a, run.estimator_b = boot_a, boot_b
    run.greens_cache_keys = cache.used_keys
    return run


def _assemble(
    *,
    target: LfhTarget,
    config: LfhConfig,
    channels: list[StationChannel],
    geometry: Geometry,
    grid: GridSearchResult,
    final: InversionResult,
    draws: BootstrapDraws,
    mass: MassEstimate,
    weights: dict[str, float],
    cache: GreensCache,
    notes: list[str],
    screening: Screening | None,
) -> ForceHistory:
    p05, p50, p95 = draws.envelope()
    peak = interval_of(draws.peak_force_n)
    impulse = interval_of(draws.impulse_ns)
    support = screening.support if screening is not None else None
    duration = interval_of(draws.energy_duration_s if support is not None else draws.duration_s)
    azimuth = azimuth_interval(draws.azimuth_deg)

    best = grid.best.location
    location = DetectionLocation(
        latitude=best.latitude,
        longitude=best.longitude,
        depth_km=best.depth_m / 1000.0,
        uncertainty_radius_km=max(grid.uncertainty_radius_km(), config.grid.spacing_km),
        method="gsf_grid_search",
        grid_spacing_km=config.grid.spacing_km,
        variance_reduction=float(np.clip(grid.variance_reduction, 0.0, 1.0)),
        azimuthal_gap_deg=geometry.azimuthal_gap_deg,
    )
    start = target.origin_utc - timedelta(seconds=config.source_lead_s)
    summary_note = warning_for(config) + (
        f"gSF over {len(grid.nodes)} trial nodes at {config.grid.spacing_km:g} km spacing; "
        f"best variance reduction {grid.variance_reduction:.3f}. "
        f"{geometry.describe()}. "
        f"Lambda {final.lambda_value:.4g} from the "
        + ("L-curve corner. " if config.repair is None else "largest marginal likelihood. ")
        + "Green's functions are modelled (Syngine, PREM), never observed, and are not "
        "published on the bus."
    )
    if support is not None:
        summary_note += (
            f" Weighted variance reduction {support.variance_reduction:.3f}, equal-weight "
            f"{support.equal_weight_variance_reduction:.3f}, leave-one-station-out "
            f"{support.prediction_variance_reduction:.3f}. Duration is the 5-95 % span of "
            "cumulative squared force and is NOT validated."
        )
    summary_note += f" {KNOWN_LIMITS}"
    return ForceHistory(
        status="computed",
        event_id=target.event_id or target.target_id,
        sncls=_sncls(channels),
        station_weights={key: round(value, 6) for key, value in sorted(weights.items())},
        time_start_utc=start,
        sample_interval_s=config.dt_s,
        n_samples=int(p50.shape[1]),
        force_up_n=p50[0].tolist(),
        force_north_n=p50[1].tolist(),
        force_east_n=p50[2].tolist(),
        force_up_p05_n=p05[0].tolist(),
        force_up_p95_n=p95[0].tolist(),
        force_north_p05_n=p05[1].tolist(),
        force_north_p95_n=p95[1].tolist(),
        force_east_p05_n=p05[2].tolist(),
        force_east_p95_n=p95[2].tolist(),
        source_location=location,
        variance_reduction=location.variance_reduction,
        azimuthal_gap_deg=geometry.azimuthal_gap_deg,
        peak_force_n=Interval(p05=peak[0], p50=peak[1], p95=peak[2], units="N"),
        impulse_ns=Interval(p05=impulse[0], p50=impulse[1], p95=impulse[2], units="N s"),
        duration_s=Interval(p05=duration[0], p50=duration[1], p95=duration[2], units="s"),
        force_azimuth_deg=Interval(
            p05=azimuth[0],
            p50=azimuth[1],
            p95=azimuth[2],
            units="deg from north (unwrapped: an interval spanning north runs past 0 or 360)",
        ),
        mass=mass,
        greens=GreensProvenance(
            earth_model=config.earth_model.value,
            provider="IRIS Syngine",
            provider_url="https://service.iris.edu/irisws/syngine/1/query",
            dt_s=config.dt_s,
            band_s=(config.band.short_period_s, config.band.long_period_s),
            cache_sha256=cache.used_sha256,
        ),
        regularisation=(
            f"second-difference Tikhonov, order {config.regularisation.order}, zero endpoints"
            + (", zero net impulse" if config.constraints["zero_net_impulse"] else "")
        ),
        lambda_value=final.lambda_value,
        bootstrap=BootstrapInfo(
            n_draws=draws.n_draws,
            seed=config.bootstrap.seed,
            resampled=["stations", "band_limits", "lambda", "source_depth", "friction"],
        ),
        inversion_method=INVERSION_METHOD,
        notes=" ".join([summary_note, *notes])[:8000],
    )
