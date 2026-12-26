"""The path calibration's estimators, on Syngine responses with delays put in by hand.

The synthetic traces come from the committed convention fixture (`provenance: derived`). The
imposed delays and noise are made here and are labelled synthetic by living in a test.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from serac.models.lfh.config import LfhConfig
from serac.models.lfh.paths.measure import (
    KM_PER_DEG,
    Axis,
    Source,
    align,
    apparent_radial_offset,
    band_filter,
    combine,
    measure_station,
    narrow_filter,
    node_ratio,
    pre_event_noise,
    signal_window,
)
from serac.models.lfh.paths.protocol import load_protocol
from serac.models.lfh.paths.records import (
    clipped,
    path_config,
    radial_at_station,
    rotate_horizontals,
)

REPO = Path(__file__).resolve().parents[4]
FIXTURE = REPO / "data/fixtures/greens/convention/tensor_couples.npz"
TENSOR = (2.0e17, -0.5e17, -1.5e17, 0.6e17, 0.9e17, -0.4e17)
AXIS = Axis(-300.0, 1.0, 1801)


@pytest.fixture(scope="module")
def green() -> tuple[np.ndarray, float, float]:
    with np.load(FIXTURE, allow_pickle=False) as payload:
        elementary = np.asarray(payload["elementary"], dtype=float)
        # Any azimuth can be had from the ten traces. This one is clear of a radiation node.
        return elementary, float(payload["distance_deg"]), float(payload["azimuth_deg"]) + 90.0


def _shift(x: np.ndarray, seconds: float) -> np.ndarray:
    n = 4 * x.shape[-1]
    f = np.fft.rfftfreq(n, 1.0)
    moved = np.fft.irfft(np.fft.rfft(x, n) * np.exp(-2j * np.pi * f * seconds), n)
    return np.asarray(moved[..., : x.shape[-1]], dtype=float)


@pytest.mark.parametrize("delay", [-7.3, 0.0, 12.6])
def test_a_late_observation_gives_a_positive_delay_at_every_period(
    green: tuple[np.ndarray, float, float], delay: float
) -> None:
    elementary, distance, azimuth = green
    clean = _shift(AXIS.place(combine(elementary, TENSOR, azimuth)), delay) * 1.4
    noise = np.random.default_rng(7).normal(0.0, 1e-9, clean.shape)
    found = measure_station(
        event_id="synthetic", station="XX.TEST",
        observed=dict(zip("ZRT", clean + noise, strict=True)), axis=AXIS,
        sources=[Source("nominal", TENSOR, elementary)], distance_deg=distance,
        azimuth_deg=azimuth, protocol=load_protocol(REPO), config=LfhConfig(),
        periods=(30.0, 45.0, 75.0),
    )  # fmt: skip
    assert len(found) == 12
    for m in found:
        assert m.passing, (m.component, m.period_s, m.failed, m.excluded)
        assert m.delay_s == pytest.approx(delay, abs=0.15)
        assert m.amplitude_ratio == pytest.approx(1.4, rel=0.03)


def test_sources_that_disagree_exclude_the_measurement(
    green: tuple[np.ndarray, float, float],
) -> None:
    elementary, distance, azimuth = green
    observed = dict(zip("ZRT", AXIS.place(combine(elementary, TENSOR, azimuth)), strict=True))
    for sample in observed.values():
        sample += np.random.default_rng(3).normal(0.0, 1e-9, sample.shape)
    members = [
        Source("nominal", TENSOR, elementary),
        Source("later by 8 s", TENSOR, _shift(elementary, 8.0)),
    ]
    found = measure_station(
        event_id="synthetic", station="XX.TEST", observed=observed, axis=AXIS, sources=members,
        distance_deg=distance, azimuth_deg=azimuth, protocol=load_protocol(REPO),
        config=LfhConfig(), periods=(),
    )  # fmt: skip
    assert {m.component for m in found} == {"Z", "R", "T"}
    for m in found:
        assert m.delay_half_range_s == pytest.approx(4.0, abs=0.1)
        assert m.excluded == ["source dominated"]  # 4 s is over an eighth of 20 s


def test_noise_alone_fails(green: tuple[np.ndarray, float, float]) -> None:
    elementary, distance, azimuth = green
    observed = {"Z": np.random.default_rng(11).normal(0.0, 1e-6, AXIS.n)}
    found = measure_station(
        event_id="synthetic", station="XX.TEST", observed=observed, axis=AXIS,
        sources=[Source("nominal", TENSOR, elementary)], distance_deg=distance,
        azimuth_deg=azimuth, protocol=load_protocol(REPO), config=LfhConfig(), periods=(60.0,),
    )  # fmt: skip
    assert all("signal to noise" in m.failed for m in found)


def test_no_interior_maximum_is_not_a_delay() -> None:
    t = np.arange(400.0)
    pulse = np.exp(-(((t - 200.0) / 40.0) ** 2))
    late = np.exp(-(((t - 260.0) / 40.0) ** 2))
    assert align(late, pulse, (50, 390), dt=1.0, half_range_s=20.0).delay_s is None
    assert align(late, pulse, (50, 390), dt=1.0).delay_s == pytest.approx(60.0, abs=1.0)


def test_polarisation_points_along_the_true_radial(
    green: tuple[np.ndarray, float, float],
) -> None:
    """Fixes the retrograde sign on PREM, then finds a sensor turned by 35 degrees."""
    elementary, distance, _ = green
    config = LfhConfig()
    strike_slip = (0.0, 1e17, -1e17, 0.0, 0.0, 0.0)  # no Love wave towards azimuth 0
    z, r, t = band_filter(
        AXIS.place(combine(elementary, strike_slip, 0.0)), dt=1.0, config=config, period_s=60.0
    )
    low, high = AXIS.slice(signal_window(distance))
    aligned = apparent_radial_offset(z[low:high], r[low:high], t[low:high])
    assert aligned is not None
    assert abs(aligned) < 0.1
    # Metadata 35 deg clockwise of the truth: the wave seems to arrive 35 deg anticlockwise.
    a = math.radians(35.0)
    turned_r, turned_t = r * math.cos(a) + t * math.sin(a), -r * math.sin(a) + t * math.cos(a)
    turned = apparent_radial_offset(z[low:high], turned_r[low:high], turned_t[low:high])
    assert turned is not None
    assert turned - aligned == pytest.approx(-35.0, abs=1.0)


def test_node_ratio_matches_a_direct_search(green: tuple[np.ndarray, float, float]) -> None:
    elementary, _, azimuth = green
    window = (100, 450)

    def rms(a: float) -> np.ndarray:
        rows = combine(elementary, TENSOR, a)[:, window[0] : window[1]]
        return np.asarray(np.sqrt((rows**2).sum(axis=1)))

    largest = np.max([rms(a) for a in np.arange(0.0, 360.0, 5.0)], axis=0)
    want = rms(azimuth) / np.maximum(largest, rms(azimuth))
    np.testing.assert_allclose(node_ratio(elementary, TENSOR, azimuth, window), want, rtol=1e-6)


def test_narrow_filter_keeps_its_period_and_moves_nothing() -> None:
    t = np.arange(2000.0)
    kept = np.sin(2 * np.pi * t / 40.0)
    out = narrow_filter(kept + np.sin(2 * np.pi * t / 60.0), dt=1.0, period_s=40.0)
    np.testing.assert_allclose(out[600:1400], kept[600:1400], atol=0.01)


def test_window_follows_the_registered_group_velocities() -> None:
    km = 10.0 * KM_PER_DEG
    assert signal_window(10.0) == pytest.approx((km / 4.6 - 60.0, km / 2.4 + 120.0))
    assert signal_window(10.0, 50.0) == pytest.approx((km / 4.6 - 110.0, km / 2.4 + 170.0))


def test_radial_is_taken_at_the_station_not_the_source() -> None:
    from serac.adapters.seismic.syngine import geocentric_distance_azimuth

    langtang, manem = (28.271, 85.515), (37.542, 71.68)
    _, source_azimuth = geocentric_distance_azimuth(*langtang, *manem)
    assert source_azimuth - radial_at_station(*langtang, *manem) == pytest.approx(7.6, abs=0.1)
    assert radial_at_station(0.0, 0.0, 0.0, 10.0) == pytest.approx(90.0)


def test_rotation_from_two_odd_bearings() -> None:
    north, east = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    first = math.cos(0.2) * north + math.sin(0.2) * east
    second = math.cos(1.9) * north + math.sin(1.9) * east
    r, t = rotate_horizontals(first, math.degrees(0.2), second, math.degrees(1.9), 30.0)
    np.testing.assert_allclose(r, [math.cos(math.pi / 6), math.sin(math.pi / 6)], atol=1e-12)
    np.testing.assert_allclose(t, [-math.sin(math.pi / 6), math.cos(math.pi / 6)], atol=1e-12)


def test_clipping_and_railed_sensors() -> None:
    wave = 1000.0 * np.sin(np.arange(5000) / 40.0)
    assert not clipped(np.round(wave))
    assert clipped(np.clip(wave, -900.0, 900.0))
    assert clipped(np.full(100, 20_600_000.0) + np.arange(100))  # stuck on a mass stop


def test_only_the_window_differs_from_the_sealed_configuration() -> None:
    sealed = LfhConfig()
    changed = path_config(sealed).model_dump()
    same = sealed.model_dump()
    assert {k for k in same if same[k] != changed[k]} == {"window_before_s", "window_after_s"}


@pytest.mark.parametrize("period", [None, 30.0, 100.0])
def test_noise_is_read_without_the_earthquake(period: float | None) -> None:
    """Same noise with and without a huge arrival after the origin: the same estimate."""
    config = LfhConfig()
    rng = np.random.default_rng(5)
    window = (-280.0, -20.0)
    estimates = []
    for _ in range(40):
        noise = rng.normal(0.0, 1.0, AXIS.n)
        loud = noise.copy()
        loud[350:] += 1e4
        kwargs = {"config": config, "period_s": period}
        quiet = pre_event_noise(noise, AXIS, window, **kwargs)  # type: ignore[arg-type]
        assert pre_event_noise(loud, AXIS, window, **kwargs) == quiet  # type: ignore[arg-type]
        estimates.append(quiet**2)
    long = band_filter(rng.normal(0.0, 1.0, 200_000), dt=1.0, config=config, period_s=period)
    assert math.sqrt(np.mean(estimates)) == pytest.approx(float(long.std()), rel=0.15)
