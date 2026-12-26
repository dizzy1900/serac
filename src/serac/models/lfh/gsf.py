"""gSF: grid search over trial source locations by variance reduction.

The force-history inversion is linear once the location is fixed, but the location itself is
not: it enters through every station's distance and azimuth. The standard remedy is to invert
at each node of a grid of trial locations and keep the one whose fit explains the most data
variance -- "grid search single force", gSF.

Two things this module refuses to do:

* It will not return a location when the geometry cannot support one. The caller checks
  `refusal_reason` first; this module is only reached once the station set has passed.
* It will not report a variance reduction from a different regularisation than the one the
  final answer uses. Every node is solved at the same lambda, chosen once on the nominal
  location, so the comparison between nodes is like for like.

The search runs on a coarse piecewise-constant force basis (`stride > 1`). The location is
insensitive to fine force structure and the coarse basis makes 121 nodes affordable; the
final force history is then re-inverted at full resolution at the chosen node.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from serac.adapters.seismic.syngine import (
    ELEMENTARY,
    as_arrays,
    geocentric_distance_azimuth,
    nearest_request,
    rotate_to_zne,
)
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.inversion import (
    NormalEquations,
    TraceKernel,
    accumulate,
    boxcar_kernels,
    correlate_basis,
    design_matrix,
    solve_normal,
)
from serac.models.lfh.waveforms import StationChannel, azimuthal_gap
from serac.ports.greens import GreensLibrary, GreensRequest
from serac.ports.ledger import ManifestLedger

EARTH_RADIUS_KM = 6371.0088
KM_PER_DEGREE = 2.0 * math.pi * EARTH_RADIUS_KM / 360.0


@dataclass(frozen=True)
class TrialLocation:
    latitude: float
    longitude: float
    depth_m: float


def build_grid(centre_lat: float, centre_lon: float, config: LfhConfig) -> list[TrialLocation]:
    """A square grid of trial locations centred on the nominal source position.

    Spacing is in kilometres and converted to degrees at the centre latitude, so the grid is
    square on the ground rather than in coordinates.
    """
    grid = config.grid
    n = grid.n_per_side
    half = (n - 1) // 2
    dlat = grid.spacing_km / KM_PER_DEGREE
    cos_lat = max(math.cos(math.radians(centre_lat)), 1e-6)
    dlon = grid.spacing_km / (KM_PER_DEGREE * cos_lat)
    out: list[TrialLocation] = []
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            for depth in grid.depths_m:
                out.append(
                    TrialLocation(
                        latitude=centre_lat + i * dlat,
                        longitude=centre_lon + j * dlon,
                        depth_m=depth,
                    )
                )
    return out


class GreensCache:
    """Band-passed elementary Green's functions, memoised by library cache key.

    Under config 0.4.0 each is padded with zeros on both sides before the filter runs and keeps
    them, so it starts `config.kernel_pad_samples` before t = 0. `config.greens_shift_samples`
    allows for that. Earlier configs filter from t = 0, which damages the kernel (known gap 82).

    The grid is far finer than the 0.05 deg Green's lattice, so many nodes snap to the same
    request. Filtering is the expensive part, so the filtered arrays are what is memoised.
    """

    def __init__(
        self,
        library: GreensLibrary,
        ledger: ManifestLedger,
        config: LfhConfig,
    ) -> None:
        self.library = library
        self.ledger = ledger
        self.config = config
        self._filtered: dict[str, dict[tuple[str, str], np.ndarray]] = {}
        self._requests: dict[str, GreensRequest] = {}
        self._sha256: dict[str, str] = {}

    def request_for(self, distance_deg: float, depth_m: float) -> GreensRequest:
        return nearest_request(
            distance_deg,
            model=self.config.earth_model,
            source_depth_m=depth_m,
            dt_s=self.config.dt_s,
            duration_s=self.config.greens_duration_s,
            step_deg=self.config.greens_step_deg,
            min_deg=self.config.stations.min_distance_deg,
            max_deg=self.config.stations.max_distance_deg,
        )

    def elementary(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], np.ndarray]:
        from serac.models.lfh.waveforms import bandpass

        request = self.request_for(distance_deg, depth_m)
        key = request.cache_key()
        cached = self._filtered.get(key)
        if cached is not None:
            return cached
        greens = self.library.get(request, self.ledger)
        raw = as_arrays(greens)
        pad = self.config.kernel_pad_samples
        filtered = {
            name: bandpass(
                np.pad(values, (pad, pad)) if pad else values,
                dt=self.config.dt_s,
                config=self.config,
            )
            for name, values in raw.items()
        }
        self._filtered[key] = filtered
        self._requests[key] = request
        self._sha256[key] = greens.sha256
        return filtered

    def share_provenance_with(self, other: GreensCache) -> None:
        """Let a derived cache record into the same sha256 map, so a bootstrap draw's
        Green's functions are provenance-tracked alongside the main run's."""
        other._sha256 = self._sha256

    @property
    def used_sha256(self) -> list[str]:
        return sorted(set(self._sha256.values()))

    @property
    def used_keys(self) -> list[str]:
        return sorted(self._sha256)


def arrival_turn(channel: StationChannel, location: TrialLocation, config: LfhConfig) -> float:
    """Azimuth at the source minus the direction of travel at the station, in degrees.

    Radial motion points along the second; `rotate_to_zne` lays it along the first. Zero before
    0.4.0, which ignored the difference (known gap 91).
    """
    if config.repair is None or not config.repair.rotate_with_arrival:
        return 0.0
    _, azimuth = geocentric_distance_azimuth(
        location.latitude, location.longitude, channel.latitude, channel.longitude
    )
    _, back = geocentric_distance_azimuth(
        channel.latitude, channel.longitude, location.latitude, location.longitude
    )
    return azimuth - (back + 180.0)


def _channel_kernel(
    elementary: dict[tuple[str, str], np.ndarray],
    channel: StationChannel,
    azimuth_deg: float,
    turn_deg: float = 0.0,
) -> np.ndarray:
    """`(3, L)` response of one channel to a unit force along (up, north, east).

    `turn_deg` is `arrival_turn`: turning the sensor by it is the same as turning the wave back.
    """
    columns = rotate_to_zne(elementary, azimuth_deg)
    if channel.component == "Z":
        return columns["Z"]
    if channel.sensor_azimuth_deg is None and turn_deg == 0.0:
        return columns[channel.component]
    bearing = math.radians(channel.horizontal_azimuth_deg + turn_deg)
    return np.asarray(math.cos(bearing) * columns["N"] + math.sin(bearing) * columns["E"])


def kernels_for(
    channels: list[StationChannel],
    location: TrialLocation,
    cache: GreensCache,
    weights: dict[str, float],
) -> list[TraceKernel]:
    """One `TraceKernel` per channel, with the Green's functions rotated to this node."""
    out: list[TraceKernel] = []
    for channel in channels:
        distance_deg, azimuth_deg = geocentric_distance_azimuth(
            location.latitude, location.longitude, channel.latitude, channel.longitude
        )
        elementary = cache.elementary(distance_deg, location.depth_m)
        turn = arrival_turn(channel, location, cache.config)
        kernel = _channel_kernel(elementary, channel, azimuth_deg, turn)
        out.append(
            TraceKernel(
                key=channel.key,
                component=channel.component,
                data=channel.data,
                kernels=kernel,
                weight=weights.get(channel.key, 1.0),
                distance_deg=distance_deg,
                azimuth_deg=azimuth_deg,
            )
        )
    return out


class NodeSystems:
    """Normal equations at any trial node, from per-distance Gram blocks (config 0.3).

    A station's design matrix is a linear mix of five elementary responses that depend on
    distance and depth alone, so their 5 x 5 Gram blocks are computed once per lattice
    distance and mixed by azimuth and sensor bearing at each node. The result equals
    `accumulate(kernels_for(...))` to rounding (`tests/unit/models/lfh/test_noise_config.py`).
    It is what makes thousands of noise windows on one station set affordable.
    """

    def __init__(self, cache: GreensCache, config: LfhConfig, *, stride: int) -> None:
        self.cache = cache
        self.config = config
        self.stride = stride
        self.n_basis = max(math.ceil(config.n_source_samples / stride), 4)
        self._blocks: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def _elementary(
        self, distance_deg: float, depth_m: float
    ) -> tuple[str, np.ndarray, np.ndarray]:
        key = self.cache.request_for(distance_deg, depth_m).cache_key()
        found = self._blocks.get(key)
        if found is None:
            filtered = self.cache.elementary(distance_deg, depth_m)
            series = np.vstack([filtered[name] for name in ELEMENTARY])
            summed = boxcar_kernels(series, self.stride)
            block = design_matrix(
                series,
                n_time=self.config.n_window_samples,
                n_basis=self.n_basis,
                stride=self.stride,
                shift=self.config.greens_shift_samples,
                dt=self.config.dt_s,
            )
            size, n = len(ELEMENTARY), self.n_basis
            gram = (block.T @ block).reshape(size, n, size, n)
            found = (summed, gram)
            self._blocks[key] = found
        return key, found[0], found[1]

    def normal(
        self,
        channels: list[StationChannel],
        location: TrialLocation,
        weights: dict[str, float],
        memo: dict[tuple[str, str], np.ndarray],
    ) -> tuple[NormalEquations, dict[str, float]]:
        """The weighted system at one node, and each station's azimuth from it.

        `memo` holds data-kernel correlations. It belongs to one set of records, so the caller
        makes a new one per search.
        """
        n = self.n_basis
        ata, atd = np.zeros((3 * n, 3 * n)), np.zeros(3 * n)
        dtd, n_data = 0.0, 0
        azimuths: dict[str, float] = {}
        for channel in channels:
            distance_deg, azimuth_deg = geocentric_distance_azimuth(
                location.latitude, location.longitude, channel.latitude, channel.longitude
            )
            azimuths[channel.station_key] = azimuth_deg
            key, summed, gram = self._elementary(distance_deg, location.depth_m)
            projected = memo.get((channel.key, key))
            if projected is None:
                projected = np.vstack(
                    [
                        correlate_basis(
                            kernel,
                            channel.data,
                            n_basis=n,
                            stride=self.stride,
                            shift=self.config.greens_shift_samples,
                            dt=self.config.dt_s,
                        )
                        for kernel in summed
                    ]
                )
                memo[(channel.key, key)] = projected
            turn = arrival_turn(channel, location, self.config)
            mix = _channel_kernel(_UNIT_ELEMENTARY, channel, azimuth_deg, turn)
            power = weights.get(channel.key, 1.0) ** 2
            half = np.tensordot(mix, gram, axes=(1, 0))
            ata += power * np.einsum("kisj,ls->kilj", half, mix).reshape(3 * n, 3 * n)
            atd += power * (mix @ projected).reshape(-1)
            dtd += power * float(channel.data @ channel.data)
            n_data += channel.data.size
        return NormalEquations(ata=ata, atd=atd, dtd=dtd, n_data=n_data, n_basis=n), azimuths


#: The elementary responses replaced by unit vectors, so rotating them yields the mixing matrix.
_UNIT_ELEMENTARY = {
    name: row for name, row in zip(ELEMENTARY, np.eye(len(ELEMENTARY)), strict=True)
}


@dataclass
class GridNodeResult:
    location: TrialLocation
    variance_reduction: float
    lambda_value: float
    azimuthal_gap_deg: float


@dataclass
class GridSearchResult:
    """What the search found, and enough of the surface to see how peaked it was."""

    best: GridNodeResult
    nodes: list[GridNodeResult]
    grid_spacing_km: float
    lambda_value: float
    stride: int
    n_basis: int
    shift: int
    greens_sha256: list[str]

    @property
    def variance_reduction(self) -> float:
        return self.best.variance_reduction

    def uncertainty_radius_km(self, drop: float = 0.02) -> float:
        """Radius containing every node within `drop` of the best variance reduction.

        This is a resolution statement about the grid search, not a formal confidence
        interval: it says how far the location can move before the fit visibly degrades.
        """
        threshold = self.best.variance_reduction - drop
        radii = [
            _distance_km(self.best.location, node.location)
            for node in self.nodes
            if node.variance_reduction >= threshold
        ]
        return float(max(radii)) if radii else 0.0

    def surface(self) -> list[dict[str, float]]:
        return [
            {
                "latitude": node.location.latitude,
                "longitude": node.location.longitude,
                "depth_m": node.location.depth_m,
                "variance_reduction": node.variance_reduction,
            }
            for node in self.nodes
        ]


def _distance_km(a: TrialLocation, b: TrialLocation) -> float:
    dlat = (b.latitude - a.latitude) * KM_PER_DEGREE
    dlon = (b.longitude - a.longitude) * KM_PER_DEGREE * math.cos(math.radians(a.latitude))
    return math.hypot(dlat, dlon)


def grid_search(
    channels: list[StationChannel],
    *,
    centre_lat: float,
    centre_lon: float,
    config: LfhConfig,
    cache: GreensCache,
    weights: dict[str, float],
    stride: int = 5,
    progress: Callable[[int], None] | None = None,
    systems: NodeSystems | None = None,
) -> GridSearchResult:
    """Invert at every trial location and keep the best variance reduction.

    Lambda is chosen once, by L-curve, at the nominal centre, and then held fixed across the
    grid. Re-choosing it per node would let the regularisation absorb location error and make
    the variance-reduction surface flatter than the data warrant.
    """
    n_fine = config.n_source_samples
    n_basis = max(math.ceil(n_fine / stride), 4)
    shift = config.greens_shift_samples

    memo: dict[tuple[str, str], np.ndarray] = {}

    def assemble(location: TrialLocation) -> tuple[NormalEquations, dict[str, float]]:
        if systems is not None:
            return systems.normal(channels, location, weights, memo)
        kernels = kernels_for(channels, location, cache, weights)
        equations = accumulate(kernels, n_basis=n_basis, stride=stride, shift=shift, dt=config.dt_s)
        return equations, {k.key.rsplit(".", 2)[0]: k.azimuth_deg for k in kernels}

    if systems is not None and (systems.stride, systems.n_basis) != (stride, n_basis):
        raise ValueError("the shared node systems were built for a different force basis")
    centre = TrialLocation(centre_lat, centre_lon, config.grid.depths_m[0])
    normal, _ = assemble(centre)
    reg = config.regularisation
    seed = solve_normal(
        normal,
        stride=stride,
        lambda_min=reg.lambda_min,
        lambda_max=reg.lambda_max,
        n_lambda=reg.n_lambda,
        independent_share=config.independent_share,
        **config.constraints,
    )
    lambda_value = seed.lambda_value

    nodes: list[GridNodeResult] = []
    for location in build_grid(centre_lat, centre_lon, config):
        equations, station_azimuths = assemble(location)
        result = solve_normal(
            equations,
            stride=stride,
            lambda_value=lambda_value,
            **config.constraints,
        )
        nodes.append(
            GridNodeResult(
                location=location,
                variance_reduction=result.variance_reduction,
                lambda_value=lambda_value,
                azimuthal_gap_deg=azimuthal_gap(list(station_azimuths.values())),
            )
        )
        if progress is not None:
            progress(len(nodes))

    best = max(nodes, key=lambda node: node.variance_reduction)
    return GridSearchResult(
        best=best,
        nodes=nodes,
        grid_spacing_km=config.grid.spacing_km,
        lambda_value=lambda_value,
        stride=stride,
        n_basis=n_basis,
        shift=shift,
        greens_sha256=cache.used_sha256,
    )


def write_surface(result: GridSearchResult, path: Path) -> Path:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.surface(), indent=2) + "\n", encoding="utf-8")
    return path
