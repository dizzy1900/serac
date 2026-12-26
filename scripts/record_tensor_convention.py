"""Record `data/fixtures/greens/convention/tensor_couples.npz` from the live Syngine service.

A moment tensor is a set of force couples. This asks Syngine for nine displaced unit forces
(three directions, three displacement axes, both signs), differences them, and records the
result beside the direct moment-tensor responses at the same receiver. The offline test
`tests/unit/adapters/test_syngine_tensor.py` compares the two.

The displaced forces keep the *original* directions: the local basis turns by h/R over the
displacement h, and that turn is removed to first order.

Run once, on purpose: `python scripts/record_tensor_convention.py`. It appends a ledger row.
"""

from __future__ import annotations

import hashlib
import io
import math
from datetime import UTC, datetime
from pathlib import Path

import httpx
import numpy as np
from obspy import read

from serac.adapters.seismic.syngine import (
    LICENCE,
    LICENCE_NOTE,
    LICENCE_SOURCE_URL,
    PROVIDER_URL,
    WGS84_FLATTENING,
    geocentric_distance_azimuth,
)
from serac.adapters.seismic.syngine_tensor import (
    ADAPTER_NAME,
    ADAPTER_VERSION,
    SyngineTensorLibrary,
    TensorRequest,
)
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.domain.manifest import DataSource, ManifestEntry, ManifestStatus, Provenance

REPO = Path(__file__).resolve().parents[1]
OUT = Path("data/fixtures/greens/convention/tensor_couples.npz")
RECEIVER = (6.5, 4.7)
DEPTH_M = 10_000.0
STEP_M = 3_000.0
SCALE = 1.0e18
KEEP = 501
DOUBLE_COUPLE = "295,35,60"
#: Tensor components in Syngine's order, as (force axis, displacement axis) in (r, theta, phi).
PAIRS = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))


def main() -> None:
    client = httpx.Client(follow_redirects=True, timeout=180)
    radius = 6_371_000.0 - DEPTH_M
    to_geographic = 1.0 / (1.0 - WGS84_FLATTENING) ** 2

    def post(latitude: float, longitude: float, depth_m: float, mechanism: str) -> np.ndarray:
        body = "\n".join(
            [
                "model=prem_a_20s",
                "format=miniseed",
                "units=displacement",
                "components=ZNE",
                "dt=1",
                "endtime=1200",
                f"sourcelatitude={latitude:.9f}",
                f"sourcelongitude={longitude:.9f}",
                f"sourcedepthinmeters={depth_m:.3f}",
                mechanism,
                f"{RECEIVER[0]} {RECEIVER[1]} NETCODE=XX STACODE=A1",
                "",
            ]
        )
        response = client.post(PROVIDER_URL, content=body)
        response.raise_for_status()
        traces = {t.stats.channel[-1]: t.data for t in read(io.BytesIO(response.content))}
        return np.vstack([np.asarray(traces[c], dtype=float) for c in "ZNE"])

    def force_at(axis: int, sign: int, direction: int) -> np.ndarray:
        turn = sign * STEP_M / radius
        latitude = longitude = 0.0
        depth = DEPTH_M
        if axis == 0:
            depth = DEPTH_M - sign * STEP_M
        elif axis == 1:
            latitude = -math.degrees(turn) * to_geographic
        else:
            longitude = math.degrees(turn)
        force = np.eye(3)[direction]
        if axis and direction == 0:
            force = force - turn * np.eye(3)[axis]
        elif axis and direction == axis:
            force = force + turn * np.eye(3)[0]
        listed = ",".join(f"{v * SCALE:g}" for v in force)
        return post(latitude, longitude, depth, f"sourceforce={listed}") / SCALE

    slope = {
        (p, q): (force_at(q, 1, p) - force_at(q, -1, p)) / (2 * STEP_M)
        for q in range(3)
        for p in range(3)
    }
    direct, couples = [], []
    for index, (p, q) in enumerate(PAIRS):
        unit = ["0"] * 6
        unit[index] = f"{SCALE:g}"
        direct.append(post(0.0, 0.0, DEPTH_M, "sourcemomenttensor=" + ",".join(unit)) / SCALE)
        rate = slope[(p, q)] if p == q else slope[(p, q)] + slope[(q, p)]
        couples.append(np.cumsum(rate, axis=-1) - 0.5 * rate)  # trapezoid, dt = 1 s
    double_couple = post(0.0, 0.0, DEPTH_M, f"sourcedoublecouple={DOUBLE_COUPLE},{SCALE:g}") / SCALE
    distance, azimuth = geocentric_distance_azimuth(0.0, 0.0, *RECEIVER)
    library = SyngineTensorLibrary(Path("unused"), client=client)
    elementary = library.fetch(TensorRequest("prem_a_20s", DEPTH_M, (distance,)))[0]

    path = REPO / OUT
    np.savez_compressed(
        path,
        direct=np.array(direct)[..., :KEEP].astype("<f4"),
        couples=np.array(couples)[..., :KEEP].astype("<f4"),
        elementary=elementary[..., :KEEP].astype("<f4"),
        double_couple=double_couple[..., :KEEP].astype("<f4"),
        distance_deg=distance,
        azimuth_deg=azimuth,
    )
    blob = path.read_bytes()
    JsonlManifestLedger(REPO / "data/manifest.jsonl").append(
        ManifestEntry(
            source=DataSource.iris_syngine,
            product_id="greens/convention/tensor_couples.npz",
            product_level="greens_convention_fixture",
            path=OUT.as_posix(),
            url=PROVIDER_URL,
            params={
                "modelled": True,
                "earth_model": "prem_a_20s",
                "distance_deg": distance,
                "azimuth_deg": azimuth,
                "receiver": list(RECEIVER),
                "source_depth_m": DEPTH_M,
                "finite_difference_step_m": STEP_M,
                "dt_s": 1.0,
                "double_couple": DOUBLE_COUPLE,
                "request_moment_nm": SCALE,
                "purpose": "pins sourcemomenttensor against time-integrated force couples",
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
    )


if __name__ == "__main__":
    main()
