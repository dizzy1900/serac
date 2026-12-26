"""Syngine synthetics for moment-tensor sources, beside the force library and not inside it.

`syngine.py` serves unit *forces* for the inversion and its cache keys are recorded in sealed
runs, so nothing there changes. This module asks the same service for *earthquake* sources, for
the path calibration (`serac.models.lfh.paths`). Responses are modelled physics,
`provenance: derived` (ADR-0016), never observations.

## Ten elementary traces per distance and depth

In a 1-D Earth the response to any tensor at any azimuth follows from ten traces. With L the
horizontal direction from source to receiver, T the horizontal direction 90 degrees clockwise
of it (the same transverse as `syngine.rotate_to_zne`) and r up:

    Z and R   from  M_rr, M_LL, M_TT, M_rL
    T         from  M_rT, M_LT

No tensor component reaches both T and (Z, R), so the T pair rides on two of the four requests:
four requests serve every azimuth and every tensor. One POST carries all the distances.

## Geometry and convention

Source at (0, 0), receivers on the equator due east, as in `syngine.py`: the geographic to
geocentric conversion is the identity there and the distance is exact. At azimuth 90, L is east
(phi) and T is south (theta), so M_LL = Mpp, M_TT = Mtt, M_LT = Mtp, M_rL = Mrp, M_rT = Mrt and
the T trace is minus the N trace.

`sourcemomenttensor=Mrr,Mtt,Mpp,Mrt,Mrp,Mtp` in N m, r up, theta south, phi east: the order and
frame ComCat and the Global CMT project publish. `tests/unit/adapters/test_syngine_tensor.py`
checks it against finite-difference force couples built from the independently verified force
responses, and against strike/dip/rake.
"""

from __future__ import annotations

import hashlib
import io
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

import httpx
import numpy as np

from serac.adapters.seismic.syngine import (
    LICENCE,
    LICENCE_NOTE,
    LICENCE_SOURCE_URL,
    PROVIDER_URL,
    SyngineError,
)
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance
from serac.ports.ledger import ManifestLedger

ADAPTER_NAME = "SyngineTensorLibrary"
ADAPTER_VERSION = "0.1.0"

TensorModel = Literal["prem_a_20s", "prem_a_5s", "ak135f_5s"]

#: Moment each elementary request carries; the stored traces are divided by it.
_REQUEST_MOMENT_NM = 1.0e18

#: Order of the ten stored traces: (tensor component in the r, L, T frame, receiver component).
ELEMENTARY: tuple[tuple[str, str], ...] = (
    ("rr", "Z"),
    ("rr", "R"),
    ("LL", "Z"),
    ("LL", "R"),
    ("TT", "Z"),
    ("TT", "R"),
    ("rL", "Z"),
    ("rL", "R"),
    ("rT", "T"),
    ("LT", "T"),
)

#: The four requests as (Mrr, Mtt, Mpp, Mrt, Mrp, Mtp), and which component each one feeds to
#: (Z, R) and to T.
_REQUESTS: tuple[tuple[tuple[int, ...], str, str | None], ...] = (
    ((1, 0, 0, 1, 0, 0), "rr", "rT"),
    ((0, 0, 1, 0, 0, 1), "LL", "LT"),
    ((0, 1, 0, 0, 0, 0), "TT", None),
    ((0, 0, 0, 0, 1, 0), "rL", None),
)


class PostClientLike(Protocol):
    """The subset of `httpx.Client` used here (tests inject a fake)."""

    def post(self, url: str, *, content: Any = ..., timeout: Any = ...) -> httpx.Response: ...


@dataclass(frozen=True)
class TensorRequest:
    """Elementary tensor responses at several distances for one source depth."""

    model: TensorModel
    source_depth_m: float
    distances_deg: tuple[float, ...]
    dt_s: float = 1.0
    duration_s: float = 1200.0

    def __post_init__(self) -> None:
        if not self.distances_deg:
            raise ValueError("a tensor request needs at least one distance")
        rounded = tuple(round(d, 3) for d in self.distances_deg)
        if len(set(rounded)) != len(rounded):
            raise ValueError("distances must be distinct at 0.001 deg")
        object.__setattr__(self, "distances_deg", rounded)

    def cache_key(self) -> str:
        """`mt_` prefix: can never collide with a force-library key."""
        listed = ",".join(f"{d:.3f}" for d in self.distances_deg)
        digest = hashlib.sha256(listed.encode("ascii")).hexdigest()[:12]
        return (
            f"mt_{self.model}_z{self.source_depth_m:.0f}_dt{self.dt_s:g}"
            f"_T{self.duration_s:g}_n{len(self.distances_deg)}_{digest}"
        )


@dataclass(frozen=True)
class TensorGreens:
    """`samples[i, j]` is trace `ELEMENTARY[j]` at `request.distances_deg[i]`, metres per N m."""

    request: TensorRequest
    samples: np.ndarray
    sha256: str

    def at(self, distance_deg: float) -> np.ndarray:
        try:
            index = self.request.distances_deg.index(round(distance_deg, 3))
        except ValueError as exc:
            raise SyngineError(f"{distance_deg:.3f} deg is not in this tensor set") from exc
        return np.asarray(self.samples[index], dtype=float)


def tensor_in_path_frame(
    tensor_rr_tt_pp_rt_rp_tp: Sequence[float], azimuth_deg: float
) -> dict[str, float]:
    """Components of an (r, theta, phi) tensor in the (r, L, T) frame of one azimuth.

    L = north cos(az) + east sin(az) and T = -north sin(az) + east cos(az), with
    north = -theta and east = phi.
    """
    rr, tt, pp, rt, rp, tp = (float(v) for v in tensor_rr_tt_pp_rt_rp_tp)
    c, s = math.cos(math.radians(azimuth_deg)), math.sin(math.radians(azimuth_deg))
    matrix = np.array([[rr, rt, rp], [rt, tt, tp], [rp, tp, pp]])
    # Rows: r, L, T expressed in (r, theta, phi).
    basis = np.array([[1.0, 0.0, 0.0], [0.0, -c, s], [0.0, s, c]])
    m = basis @ matrix @ basis.T
    return {
        "rr": float(m[0, 0]),
        "LL": float(m[1, 1]),
        "TT": float(m[2, 2]),
        "rL": float(m[0, 1]),
        "rT": float(m[0, 2]),
        "LT": float(m[1, 2]),
    }


def tensor_seismogram(
    elementary: np.ndarray, tensor_rr_tt_pp_rt_rp_tp: Sequence[float], azimuth_deg: float
) -> dict[str, np.ndarray]:
    """Z (up), R (away from the source) and T (clockwise of R) displacement in metres."""
    m = tensor_in_path_frame(tensor_rr_tt_pp_rt_rp_tp, azimuth_deg)
    out = {c: np.zeros(elementary.shape[1]) for c in ("Z", "R", "T")}
    for index, (component, receiver) in enumerate(ELEMENTARY):
        out[receiver] += m[component] * elementary[index]
    return out


def double_couple_tensor(
    strike_deg: float, dip_deg: float, rake_deg: float, moment_nm: float
) -> tuple[float, float, float, float, float, float]:
    """(Mrr, Mtt, Mpp, Mrt, Mrp, Mtp) of a double couple, from slip and normal vectors.

    Aki & Richards' definitions of strike, dip and rake, written as `M0 (s n + n s)` in
    (north, east, down) rather than copied from their expanded formulas.
    """
    phi, delta, lam = (math.radians(v) for v in (strike_deg, dip_deg, rake_deg))
    along_strike = np.array([math.cos(phi), math.sin(phi), 0.0])
    down_dip = np.array(
        [-math.sin(phi) * math.cos(delta), math.cos(phi) * math.cos(delta), math.sin(delta)]
    )
    # Hanging-wall slip: rake is measured from strike towards up-dip.
    slip = math.cos(lam) * along_strike - math.sin(lam) * down_dip
    # Normal of the foot wall pointing into the hanging wall (upwards for a dipping fault).
    normal = np.array(
        [-math.sin(phi) * math.sin(delta), math.cos(phi) * math.sin(delta), -math.cos(delta)]
    )
    m = moment_nm * (np.outer(slip, normal) + np.outer(normal, slip))
    # r = -down, theta = -north, phi = east.
    return (
        float(m[2, 2]),
        float(m[0, 0]),
        float(m[1, 1]),
        float(m[2, 0]),
        float(-m[2, 1]),
        float(-m[0, 1]),
    )


class SyngineTensorLibrary:
    """On-disk cache of `TensorGreens`; each new file gets one ledger row."""

    def __init__(
        self,
        cache_root: Path,
        *,
        client: PostClientLike | None = None,
        repo_root: Path | None = None,
        timeout: float = 180.0,
        provider_url: str = PROVIDER_URL,
        allow_network: bool = True,
    ) -> None:
        self.cache_root = cache_root
        self.repo_root = repo_root
        self.timeout = timeout
        self.provider_url = provider_url
        self.allow_network = allow_network
        self.bytes_received = 0
        self._client = client

    @property
    def client(self) -> PostClientLike:
        if self._client is None:
            if not self.allow_network:
                raise SyngineError("tensor response not cached and allow_network=False")
            self._client = httpx.Client(follow_redirects=True, timeout=self.timeout)
        return self._client

    def cache_path(self, request: TensorRequest) -> Path:
        return self.cache_root / request.model / f"{request.cache_key()}.npz"

    def body(self, request: TensorRequest, tensor: Sequence[int]) -> str:
        """The POST body: `key=value` lines, then one line per receiver."""
        lines = [
            f"model={request.model}",
            "format=miniseed",
            "units=displacement",
            "components=ZNE",
            f"dt={request.dt_s:g}",
            f"endtime={request.duration_s:g}",
            "sourcelatitude=0",
            "sourcelongitude=0",
            f"sourcedepthinmeters={request.source_depth_m:g}",
            "sourcemomenttensor=" + ",".join(f"{v * _REQUEST_MOMENT_NM:g}" for v in tensor),
        ]
        lines += [
            f"0 {distance:.3f} NETCODE=XX STACODE=D{index:04d}"
            for index, distance in enumerate(request.distances_deg)
        ]
        return "\n".join(lines) + "\n"

    def _call(self, request: TensorRequest, tensor: Sequence[int]) -> dict[str, np.ndarray]:
        from obspy import read

        try:
            response = self.client.post(
                self.provider_url, content=self.body(request, tensor), timeout=self.timeout
            )
        except httpx.HTTPError as exc:
            raise SyngineError(f"Syngine request failed for {request.cache_key()}: {exc}") from exc
        if response.status_code != 200:
            raise SyngineError(
                f"Syngine returned HTTP {response.status_code} for {request.cache_key()}: "
                f"{response.text[:200]}"
            )
        self.bytes_received += len(response.content)
        n_samples = round(request.duration_s / request.dt_s) + 1
        out = {c: np.full((len(request.distances_deg), n_samples), np.nan) for c in ("Z", "N", "E")}
        for trace in read(io.BytesIO(response.content), format="MSEED"):
            data = np.asarray(trace.data, dtype=float)
            if data.size != n_samples:
                raise SyngineError(f"expected {n_samples} samples, Syngine sent {data.size}")
            out[str(trace.stats.channel)[-1]][int(str(trace.stats.station)[1:])] = data
        if any(np.isnan(block).any() for block in out.values()):
            raise SyngineError(f"Syngine left out a receiver for {request.cache_key()}")
        return out

    def fetch(self, request: TensorRequest) -> np.ndarray:
        """Four POSTs, split into the ten elementary traces."""
        index = {name: i for i, name in enumerate(ELEMENTARY)}
        n_samples = round(request.duration_s / request.dt_s) + 1
        samples = np.zeros((len(request.distances_deg), len(ELEMENTARY), n_samples))
        for tensor, vertical_radial, transverse in _REQUESTS:
            block = self._call(request, tensor)
            samples[:, index[(vertical_radial, "Z")]] = block["Z"] / _REQUEST_MOMENT_NM
            samples[:, index[(vertical_radial, "R")]] = block["E"] / _REQUEST_MOMENT_NM
            if transverse is not None:
                samples[:, index[(transverse, "T")]] = -block["N"] / _REQUEST_MOMENT_NM
        return samples

    def get(self, request: TensorRequest, ledger: ManifestLedger) -> TensorGreens:
        path = self.cache_path(request)
        if not path.exists():
            samples = self.fetch(request)
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(".part.npz")
            np.savez_compressed(
                partial,
                samples=samples.astype("<f4"),
                distances_deg=np.asarray(request.distances_deg),
            )
            partial.replace(path)
            ledger.append(self._entry(request, path))
        blob = path.read_bytes()
        with np.load(io.BytesIO(blob), allow_pickle=False) as payload:
            samples = np.asarray(payload["samples"], dtype=float)
            stored = tuple(round(float(d), 3) for d in payload["distances_deg"])
        if stored != request.distances_deg:
            raise SyngineError(f"cached tensor set {path} holds other distances")
        return TensorGreens(request, samples, hashlib.sha256(blob).hexdigest())

    def _entry(self, request: TensorRequest, path: Path) -> ManifestEntry:
        blob = path.read_bytes()
        shown = path.as_posix()
        if self.repo_root is not None and path.resolve().is_relative_to(self.repo_root.resolve()):
            shown = path.resolve().relative_to(self.repo_root.resolve()).as_posix()
        return ManifestEntry(
            source=DataSource.iris_syngine,
            product_id=f"greens-tensor/{request.model}/{request.cache_key()}",
            product_level="greens_function",
            path=shown,
            url=self.provider_url,
            params={
                "modelled": True,
                "earth_model": request.model,
                "distances_deg": list(request.distances_deg),
                "source_depth_m": request.source_depth_m,
                "dt_s": request.dt_s,
                "duration_s": request.duration_s,
                "units": "displacement per N m",
                "method": "POST",
                "sourcemomenttensor_requests": [list(t) for t, _, _ in _REQUESTS],
                "request_moment_nm": _REQUEST_MOMENT_NM,
                "elementary_traces": [f"{m}->{r}" for m, r in ELEMENTARY],
                "geometry": "source (0,0), receivers (0,distance_deg); equatorial, azimuth 90",
            },
            sha256=hashlib.sha256(blob).hexdigest(),
            size_bytes=len(blob),
            retrieved_at=datetime.now(tz=UTC),
            licence=LICENCE,
            licence_source_url=LICENCE_SOURCE_URL,
            provenance=Provenance.derived,
            status=ManifestStatus.fetched,
            adapter=ADAPTER_NAME,
            adapter_version=ADAPTER_VERSION,
            notes=LICENCE_NOTE,
        )
