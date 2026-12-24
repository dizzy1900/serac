"""The moment-tensor convention, proved against forces rather than read off a help page.

A wrong sign on one tensor component would show up as a delay of half a period on some
azimuths and nowhere else: exactly the kind of number the path calibration is meant to
measure. So the convention is pinned three ways, offline, from recorded Syngine responses:

* a moment tensor is a set of force couples, so its response equals the time integral of the
  spatial derivative of the *force* response, whose convention `test_greens_convention.py`
  already established;
* a strike/dip/rake request equals the tensor this module derives for it;
* the ten elementary traces rebuild direct per-azimuth responses.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.adapters.seismic.syngine import SyngineError
from serac.adapters.seismic.syngine_tensor import (
    ELEMENTARY,
    SyngineTensorLibrary,
    TensorRequest,
    double_couple_tensor,
    tensor_in_path_frame,
    tensor_seismogram,
)
from serac.adapters.storage.manifest_ledger import JsonlManifestLedger
from serac.models.lfh.config import LfhConfig
from serac.models.lfh.waveforms import bandpass

FIXTURE = Path(__file__).resolve().parents[3] / "data/fixtures/greens/convention/tensor_couples.npz"


@pytest.fixture(scope="module")
def recorded() -> dict[str, np.ndarray]:
    with np.load(FIXTURE, allow_pickle=False) as payload:
        return {name: np.asarray(payload[name], dtype=float) for name in payload.files}


def _band(data: np.ndarray) -> np.ndarray:
    return bandpass(data, dt=1.0, config=LfhConfig())


def _zne(traces: dict[str, np.ndarray], azimuth_deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(azimuth_deg)), math.sin(math.radians(azimuth_deg))
    return np.vstack(
        [traces["Z"], traces["R"] * c - traces["T"] * s, traces["R"] * s + traces["T"] * c]
    )


@pytest.mark.parametrize("component", range(6))
def test_tensor_equals_force_couples(recorded: dict[str, np.ndarray], component: int) -> None:
    for receiver in range(3):
        direct = _band(recorded["direct"][component, receiver])
        couple = _band(recorded["couples"][component, receiver])
        gain = float(direct @ couple / (couple @ couple))
        assert gain == pytest.approx(1.0, abs=0.04)
        assert np.linalg.norm(direct - couple) < 0.05 * np.linalg.norm(direct)


@pytest.mark.parametrize("component", range(6))
def test_elementary_traces_rebuild_any_azimuth(
    recorded: dict[str, np.ndarray], component: int
) -> None:
    unit = [0.0] * 6
    unit[component] = 1.0
    azimuth = float(recorded["azimuth_deg"])
    rebuilt = _zne(tensor_seismogram(recorded["elementary"], unit, azimuth), azimuth)
    direct = recorded["direct"][component]
    # The elementary distance is rounded to 0.001 deg (up to 0.01 s), which is most of this.
    for got, want in zip(rebuilt, direct, strict=True):
        assert np.linalg.norm(_band(got) - _band(want)) < 0.02 * np.linalg.norm(_band(want))


def test_strike_dip_rake_agrees_with_the_service(recorded: dict[str, np.ndarray]) -> None:
    azimuth = float(recorded["azimuth_deg"])
    tensor = double_couple_tensor(295.0, 35.0, 60.0, 1.0)
    rebuilt = _zne(tensor_seismogram(recorded["elementary"], tensor, azimuth), azimuth)
    for got, want in zip(rebuilt, recorded["double_couple"], strict=True):
        assert np.linalg.norm(_band(got) - _band(want)) < 0.01 * np.linalg.norm(_band(want))


def test_double_couple_matches_aki_and_richards() -> None:
    """Their expanded north/east/down formulas, against the vector form used here."""
    phi, d, lam = (math.radians(v) for v in (37.0, 52.0, -110.0))
    xx = -(
        math.sin(d) * math.cos(lam) * math.sin(2 * phi)
        + math.sin(2 * d) * math.sin(lam) * math.sin(phi) ** 2
    )
    xy = math.sin(d) * math.cos(lam) * math.cos(2 * phi) + 0.5 * math.sin(2 * d) * math.sin(
        lam
    ) * math.sin(2 * phi)
    xz = -(
        math.cos(d) * math.cos(lam) * math.cos(phi)
        + math.cos(2 * d) * math.sin(lam) * math.sin(phi)
    )
    yy = (
        math.sin(d) * math.cos(lam) * math.sin(2 * phi)
        - math.sin(2 * d) * math.sin(lam) * math.cos(phi) ** 2
    )
    yz = -(
        math.cos(d) * math.cos(lam) * math.sin(phi)
        - math.cos(2 * d) * math.sin(lam) * math.cos(phi)
    )
    zz = math.sin(2 * d) * math.sin(lam)
    assert double_couple_tensor(37.0, 52.0, -110.0, 1.0) == pytest.approx(
        (zz, xx, yy, xz, -yz, -xy)
    )


def test_path_frame_is_a_rotation() -> None:
    tensor = (1.0, -3.0, 2.0, 0.5, -0.7, 4.0)
    at_90 = tensor_in_path_frame(tensor, 90.0)
    assert at_90 == pytest.approx(
        {"rr": 1.0, "LL": 2.0, "TT": -3.0, "rL": -0.7, "rT": 0.5, "LT": 4.0}
    )
    for azimuth in (0.0, 33.0, 211.0):
        frame = tensor_in_path_frame(tensor, azimuth)
        assert frame["rr"] + frame["LL"] + frame["TT"] == pytest.approx(0.0)
        opposite = tensor_in_path_frame(tensor, azimuth + 180.0)
        assert opposite["LT"] == pytest.approx(frame["LT"])
        assert opposite["rL"] == pytest.approx(-frame["rL"])


def test_keys_cannot_collide_with_the_force_library() -> None:
    request = TensorRequest("prem_a_20s", 10_000.0, (5.0, 7.1234))
    assert request.cache_key().startswith("mt_prem_a_20s_z10000_")
    assert request.distances_deg == (5.0, 7.123)
    assert request.cache_key() != TensorRequest("prem_a_20s", 10_000.0, (5.0, 7.2)).cache_key()
    with pytest.raises(ValueError, match="distinct"):
        TensorRequest("prem_a_20s", 10_000.0, (5.0, 5.0001))


class _FakeResponse:
    status_code = 200
    text = ""

    def __init__(self, content: bytes) -> None:
        self.content = content


class _FakeClient:
    """Answers each POST with constants that encode which tensor and receiver were asked for."""

    def __init__(self) -> None:
        self.bodies: list[str] = []

    def post(self, url: str, *, content: Any = None, timeout: Any = None) -> Any:
        import io

        from obspy import Stream, Trace

        self.bodies.append(content)
        stream = Stream()
        n_receivers = sum("STACODE" in line for line in content.splitlines())
        for receiver in range(n_receivers):
            for offset, code in enumerate("ZNE"):
                value = 1e18 * (100 * len(self.bodies) + 10 * receiver + offset + 1)
                trace = Trace(np.full(11, value, dtype="float32"))
                trace.stats.station = f"D{receiver:04d}"
                trace.stats.channel = f"LX{code}"
                stream.append(trace)
        buffer = io.BytesIO()
        stream.write(buffer, format="MSEED")
        return _FakeResponse(buffer.getvalue())


def test_library_fetches_once_ledgers_and_maps_components(tmp_path: Path) -> None:
    client = _FakeClient()
    ledger = JsonlManifestLedger(tmp_path / "manifest.jsonl")
    library = SyngineTensorLibrary(tmp_path / "mt", client=client)
    request = TensorRequest("prem_a_20s", 5000.0, (3.0, 4.0), duration_s=10.0)
    greens = library.get(request, ledger)
    assert len(client.bodies) == 4
    assert "sourcemomenttensor=1e+18,0,0,1e+18,0,0" in client.bodies[0]
    second = greens.at(4.0)[:, 0]
    named = dict(zip(ELEMENTARY, second, strict=True))
    assert named[("rr", "Z")] == pytest.approx(111, rel=1e-5)
    assert named[("rT", "T")] == pytest.approx(-112, rel=1e-5)  # T is south, minus N
    assert named[("LL", "R")] == pytest.approx(213, rel=1e-5)
    assert named[("rL", "Z")] == pytest.approx(411, rel=1e-5)

    offline = SyngineTensorLibrary(tmp_path / "mt", allow_network=False)
    np.testing.assert_array_equal(offline.get(request, ledger).samples, greens.samples)
    rows = list(ledger.entries())
    assert len(rows) == 1
    assert rows[0].provenance.value == "derived"
    assert rows[0].params["modelled"] is True
    with pytest.raises(SyngineError, match="allow_network"):
        offline.get(TensorRequest("prem_a_20s", 5000.0, (9.0,)), ledger)
    with pytest.raises(SyngineError, match="not in this tensor set"):
        greens.at(9.0)
