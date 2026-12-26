"""Config 0.3.0: the noise record, the gate, the weights and the five refusal tests.

The two tests that matter most are the round trip (a known force, in noise, must come back at
the right size) and the noise-only window (nothing may be published from records that hold no
event, even with the gate that would normally stop them switched off).

Everything here that looks like a seismogram is SYNTHETIC and is made in memory: random noise
and a damped oscillation standing in for a Green's function.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from obspy import Stream, Trace, UTCDateTime

from serac.adapters.seismic.syngine import (
    ELEMENTARY,
    geocentric_distance_azimuth,
    nearest_request,
)
from serac.domain.force_history import ForceHistory
from serac.models.lfh.bootstrap import BootstrapDraws, plan_draw
from serac.models.lfh.config import (
    BROADBAND_CONFIG_VERSION,
    CANDIDATE_CONFIG_VERSION,
    LFH_CONFIG_VERSION,
    REPAIRED_CONFIG_VERSION,
    InputConfig,
    LfhConfig,
    NoiseConfig,
    Seal,
    config_for_version,
    seal_config,
)
from serac.models.lfh.gsf import NodeSystems, TrialLocation, kernels_for
from serac.models.lfh.inversion import accumulate, correlate_basis, design_matrix, predict
from serac.models.lfh.pipeline import (
    EventWithheldError,
    InversionRun,
    Screening,
    fixture_dir_for,
    invert_event,
    screen,
    short_window,
)
from serac.models.lfh.references import load_references
from serac.models.lfh.report import runout_bearing
from serac.models.lfh.support import Support, peak_of, support_tests
from serac.models.lfh.waveforms import (
    StationChannel,
    _window_and_noise,
    bandpass,
    noise_block_starts,
    noise_gate,
    noise_weights,
    reband,
    station_weights,
    usable_traces,
)

BROADBAND = config_for_version(BROADBAND_CONFIG_VERSION)
V03 = config_for_version(CANDIDATE_CONFIG_VERSION)
NOISE = V03.noise
assert NOISE is not None
#: The same method on 9 trial nodes instead of 121, to keep the tests quick.
QUICK = V03.model_copy(
    update={"grid": V03.grid.model_copy(update={"half_width_km": 5.0, "spacing_km": 5.0})}
)
SOURCE = (60.0, -141.0)
ORIGIN = datetime(2020, 1, 1, 6, 0, 0, tzinfo=UTC)
SEALED_HASH = "ae7fffbb"


# --- the configuration ------------------------------------------------------------------------


def test_the_broadband_config_and_its_runs_still_match_its_seal(repo_root: Path) -> None:
    folder = repo_root / "reports/m2/v0.2.1"
    seal = Seal.model_validate_json((folder / "seal.json").read_text(encoding="utf-8"))
    assert BROADBAND.config_hash() == seal.config_hash
    assert seal.config_hash.startswith(SEALED_HASH)
    assert "noise" not in json.loads(BROADBAND.model_dump_json())
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("multiband/*.json")]
    assert len(runs) == 6
    assert {run["config_hash"] for run in runs} == {seal.config_hash}


def test_the_candidate_changes_only_the_version_and_the_noise_block() -> None:
    old = json.loads(BROADBAND.canonical_json())
    new = json.loads(V03.canonical_json())
    assert new.pop("noise") is not None
    assert (old.pop("config_version"), new.pop("config_version")) == ("0.2.1", "0.3.0")
    assert old == new
    assert (V03.stations.min_stations, V03.stations.max_azimuthal_gap_deg) == (5, 200.0)
    assert V03.stations.min_variance_reduction == 0.20


def test_the_candidate_constants_are_the_pre_registered_ones() -> None:
    """A change here breaks the pre-registration. That is the point of the test."""
    assert NOISE is not None
    assert (NOISE.record_before_s, NOISE.record_after_s) == (7260.0, 840.0)
    assert (NOISE.block_s, NOISE.block_stride_s) == (900.0, 450.0)
    assert (NOISE.run_in_s, NOISE.guard_before_origin_s, NOISE.min_blocks) == (300.0, 300.0, 5)
    assert (NOISE.min_signal_to_noise, NOISE.weight_eps) == (2.0, 0.3)
    assert (NOISE.min_prediction_vr, NOISE.min_station_prediction_vr) == (0.20, 0.20)
    assert (NOISE.min_supporting_stations, NOISE.max_supporting_gap_deg) == (5, 200.0)
    assert (NOISE.min_peak_to_noise, NOISE.min_noise_windows) == (5.0, 5)


def test_a_version_cannot_be_paired_with_the_other_method() -> None:
    with pytest.raises(ValueError, match="different methods"):
        LfhConfig(noise=NoiseConfig())
    with pytest.raises(ValueError, match="different methods"):
        LfhConfig(config_version=CANDIDATE_CONFIG_VERSION)
    with pytest.raises(ValueError, match="different methods"):
        LfhConfig(inputs=InputConfig())
    with pytest.raises(ValueError, match="different methods"):
        LfhConfig(config_version=BROADBAND_CONFIG_VERSION, inputs=InputConfig())
    with pytest.raises(ValueError, match="unknown LFH config version"):
        config_for_version("9.9.9")
    assert config_for_version(LFH_CONFIG_VERSION) == LfhConfig()


def test_a_candidate_seal_round_trips() -> None:
    seal = seal_config(V03, git_sha=None, reproductions=[])
    assert seal.contract_version == "0.3.0"
    assert type(seal).model_validate_json(seal.model_dump_json()) == seal


@pytest.mark.parametrize("version", [CANDIDATE_CONFIG_VERSION, REPAIRED_CONFIG_VERSION])
@pytest.mark.parametrize("target_id", ["langtang-lhende-2026", "blatten-2025"])
def test_no_candidate_will_open_the_two_new_events(
    repo_root: Path, target_id: str, version: str
) -> None:
    config = config_for_version(version)
    target = load_references(repo_root).target(target_id)
    with pytest.raises(EventWithheldError, match="section 9"):
        invert_event(
            target,
            repo=repo_root,
            library=None,  # type: ignore[arg-type]
            ledger=None,  # type: ignore[arg-type]
            config=config,
        )
    assert not (repo_root / fixture_dir_for(target, config)).exists()
    assert not (repo_root / fixture_dir_for(target, config, "lh")).exists()


# --- the noise record -------------------------------------------------------------------------


def test_a_full_record_gives_thirteen_blocks_clear_of_origin_and_of_the_record_edge() -> None:
    assert NOISE is not None
    before = round(NOISE.record_before_s)
    starts = noise_block_starts(before, NOISE, 1.0)
    assert len(starts) == 13
    assert max(starts) + 900 == before - 300
    assert min(starts) >= 300
    assert set(np.diff(starts)) == {-450}


def test_blocks_are_the_same_stretch_of_time_whatever_the_run_length() -> None:
    """R5 needs windows common to all channels, so blocks are counted back from origin."""
    assert NOISE is not None
    long, short = (noise_block_starts(n, NOISE, 1.0) for n in (7260, 5000))
    assert [s - 5000 for s in short] == [s - 7260 for s in long[: len(short)]]


def _trace(data: np.ndarray, *, key: str = "XX.AAA..LHZ", start: float = 0.0) -> Trace:
    network, station, location, channel = key.split(".")
    trace = Trace(np.asarray(data, dtype=float))
    trace.stats.update(
        {"network": network, "station": station, "location": location, "channel": channel}
    )
    trace.stats.sampling_rate = 1.0
    trace.stats.starttime = UTCDateTime(start)
    return trace


def test_only_the_run_after_the_last_long_gap_is_used() -> None:
    noise = np.random.default_rng(1).normal(size=1000) * 100
    stream = Stream([_trace(noise), _trace(noise, start=1100.0), _trace(noise, start=2103.0)])
    (trace,), notes = usable_traces(stream, V03)
    assert float(trace.stats.starttime.timestamp) == pytest.approx(1100.0)
    assert trace.stats.npts == 2003, "the 3 s gap is bridged, the 100 s one is not"
    assert any("only the record after it" in note for note in notes)
    assert usable_traces(stream, BROADBAND)[0] == [], "0.2.1 drops the channel, as before"


def test_one_sensor_is_kept_per_station() -> None:
    """G.WUS, IC.LSA and II.NIL each entered the Chamoli set twice, as `00` and `10`."""
    noise = np.random.default_rng(2).normal(size=1000) * 100
    keys = ["XX.AAA.00.LH1", "XX.AAA.00.LH2", "XX.AAA.10.LH1", "XX.AAA.10.LH2", "XX.AAA.10.LHZ"]
    keys += ["XX.BBB.10.LHZ", "XX.BBB.00.LHZ"]
    stream = Stream([_trace(noise, key=key) for key in keys])
    kept = {t.id for t in usable_traces(stream, V03)[0]}
    assert kept == {"XX.AAA.10.LH1", "XX.AAA.10.LH2", "XX.AAA.10.LHZ", "XX.BBB.00.LHZ"}
    assert len(usable_traces(stream, BROADBAND)[0]) == 7, "0.2.1 is unchanged"


def test_a_short_or_truncated_record_is_not_measured() -> None:
    start = ORIGIN - timedelta(seconds=V03.window_before_s)
    noise = np.random.default_rng(3).normal(size=8101)
    begin = ORIGIN.timestamp() - 7260.0
    late = _window_and_noise(_trace(noise[4500:], start=begin + 4500), start, V03)
    assert isinstance(late, str) and "noise block(s)" in late
    cut = _window_and_noise(_trace(noise[:8050], start=begin), start, V03)
    assert isinstance(cut, str) and "does not cover the data window" in cut
    assert not isinstance(_window_and_noise(_trace(noise, start=begin), start, V03), str)


def test_the_old_config_sees_only_its_own_window_of_a_long_record() -> None:
    stream = Stream([_trace(np.arange(8101.0), start=ORIGIN.timestamp() - 7260.0)])
    cut = short_window(stream, ORIGIN)[0]
    assert float(cut.stats.starttime.timestamp) == ORIGIN.timestamp() - 180.0
    assert cut.stats.npts == 1021
    already_short = Stream([_trace(np.arange(1021.0), start=ORIGIN.timestamp() - 180.4)])
    assert short_window(already_short, ORIGIN) is already_short


# --- a synthetic network ----------------------------------------------------------------------


class SyntheticGreens:
    """A damped oscillation per elementary response, delayed by distance at 3.5 km/s."""

    def __init__(self, config: LfhConfig) -> None:
        self.config = config
        self.memo: dict[str, dict[tuple[str, str], np.ndarray]] = {}

    def request_for(self, distance_deg: float, depth_m: float) -> object:
        return nearest_request(
            distance_deg,
            model=self.config.earth_model,
            source_depth_m=depth_m,
            dt_s=1.0,
            duration_s=900.0,
            step_deg=0.05,
            min_deg=0.5,
            max_deg=15.0,
        )

    def raw(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], np.ndarray]:
        distance = self.request_for(distance_deg, depth_m).distance_deg  # type: ignore[attr-defined]
        t = np.arange(901.0) - distance * 111.2 / 3.5
        out = {}
        for index, name in enumerate(ELEMENTARY):
            phase = 0.7 * index
            wave = np.exp(-np.clip(t, 0, None) / 40.0) * np.sin(2 * np.pi * t / 38.0 + phase)
            ramp = 1.0 / (1.0 + np.exp(-t / 4.0))
            out[name] = 1e-18 * (1 + 0.2 * index) * wave * ramp / math.sqrt(distance)
        return out

    def elementary(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], np.ndarray]:
        key = self.request_for(distance_deg, depth_m).cache_key()  # type: ignore[attr-defined]
        if key not in self.memo:
            self.memo[key] = {
                name: bandpass(values, dt=1.0, config=self.config)
                for name, values in self.raw(distance_deg, depth_m).items()
            }
        return self.memo[key]

    @property
    def used_sha256(self) -> list[str]:
        return []


class _Unfiltered(SyntheticGreens):
    def elementary(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], np.ndarray]:
        return self.raw(distance_deg, depth_m)


def _force(peak_n: float) -> np.ndarray:
    """One 90 s cycle starting 20 s after origin, mostly horizontal. SYNTHETIC."""
    t = np.arange(301.0) - 80.0
    shape = np.where((t >= 0) & (t <= 90.0), np.sin(2 * np.pi * t / 90.0), 0.0)
    force = np.vstack([-0.5 * shape, 0.3 * shape, 1.0 * shape])
    return force * peak_n / float(np.linalg.norm(force, axis=0).max())


def _network(
    peak_n: float,
    *,
    noise_m: float = 2e-8,
    seed: int = 0,
    n_stations: int = 8,
    scramble: bool = False,
) -> list[StationChannel]:
    """Prepared channels: noise with the event added to the unfiltered record. SYNTHETIC.

    `scramble` gives every channel the event at its own random time and sign: energy well
    above the noise that no single force explains, as an earthquake elsewhere would be.
    """
    rng = np.random.default_rng(seed)
    greens = _Unfiltered(V03)
    place = TrialLocation(*SOURCE, 1000.0)
    out: list[StationChannel] = []
    for index in range(n_stations):
        bearing, reach = math.radians(360.0 / n_stations * index + 7.0), 1.5 + 0.4 * index
        latitude = SOURCE[0] + reach * math.cos(bearing)
        longitude = SOURCE[1] + reach * math.sin(bearing) / math.cos(math.radians(SOURCE[0]))
        distance, azimuth = geocentric_distance_azimuth(*SOURCE, latitude, longitude)
        for component in "ZNE":
            key = f"XX.S{index:02d}..LH{component}"
            bare = StationChannel(
                key=key,
                network="XX",
                station=f"S{index:02d}",
                location="",
                channel=f"LH{component}",
                component=component,
                latitude=latitude,
                longitude=longitude,
                distance_deg=distance,
                azimuth_deg=azimuth,
                data=np.zeros(901),
                broadband=np.zeros(901),
                sampling_rate_hz=1.0,
                response_removed=True,
            )
            kernel = kernels_for([bare], place, greens, {})[0].kernels  # type: ignore[arg-type]
            record = noise_m * rng.normal(size=8101)
            signal = predict(kernel, _force(peak_n), n_time=961, shift=-60, dt=1.0)
            if scramble:
                signal = rng.choice([-1.0, 1.0]) * np.roll(signal, int(rng.integers(0, 600)))
            record[7140:8101] += signal
            measured = _window_and_noise(
                _trace(record, key=key, start=ORIGIN.timestamp() - 7260.0),
                ORIGIN - timedelta(seconds=120.0),
                V03,
            )
            assert not isinstance(measured, str)
            window = measured.pop("window")
            out.append(replace(bare, data=window, broadband=window, **measured))
    return out


def _screen(channels: list[StationChannel], config: LfhConfig = QUICK) -> Screening:
    return screen(
        channels,
        source_lat=SOURCE[0],
        source_lon=SOURCE[1],
        config=config,
        cache=SyntheticGreens(config),  # type: ignore[arg-type]
    )


# --- the operators ----------------------------------------------------------------------------


def test_the_fast_operators_equal_the_design_matrix() -> None:
    rng = np.random.default_rng(4)
    kernels, force, data = (
        rng.normal(size=(3, 700)),
        rng.normal(size=(3, 301)),
        rng.normal(size=901),
    )
    for shift in (-60, 0, 25):
        block = design_matrix(kernels, n_time=901, n_basis=301, stride=1, shift=shift, dt=1.0)
        np.testing.assert_allclose(
            predict(kernels, force, n_time=901, shift=shift, dt=1.0), block @ force.reshape(-1)
        )
        adjoint = np.concatenate(
            [correlate_basis(k, data, n_basis=301, stride=1, shift=shift, dt=1.0) for k in kernels]
        )
        np.testing.assert_allclose(adjoint, block.T @ data, atol=1e-9)


def test_node_systems_equal_the_direct_normal_equations() -> None:
    """The Gram shortcut is an optimisation. It may not change an answer."""
    channels = [
        replace(c, sensor_azimuth_deg=33.0) if c.key.endswith("S02..LHN") else c
        for c in _network(2e11)
    ]
    greens = SyntheticGreens(QUICK)
    weights = noise_weights(channels, QUICK)
    node = TrialLocation(SOURCE[0] + 0.03, SOURCE[1] - 0.05, 1000.0)
    direct = accumulate(
        kernels_for(channels, node, greens, weights),  # type: ignore[arg-type]
        n_basis=61,
        stride=5,
        shift=QUICK.greens_shift_samples,
        dt=1.0,
    )
    fast, azimuths = NodeSystems(greens, QUICK, stride=5).normal(  # type: ignore[arg-type]
        channels, node, weights, {}
    )
    np.testing.assert_allclose(fast.ata, direct.ata, rtol=0, atol=1e-9 * np.abs(direct.ata).max())
    np.testing.assert_allclose(fast.atd, direct.atd, rtol=0, atol=1e-9 * np.abs(direct.atd).max())
    assert fast.dtd == pytest.approx(direct.dtd)
    assert len(azimuths) == 8


# --- the gate and the weights -----------------------------------------------------------------


def test_the_gate_keeps_a_channel_at_twice_its_noise_and_not_below() -> None:
    channel = _network(2e11)[0]
    at = replace(channel, noise_rms=channel.rms / 2.0)
    below = replace(channel, key="XX.LOW..LHZ", noise_rms=channel.rms / 1.99)
    kept, notes = noise_gate([at, below], V03)
    assert kept == [at]
    assert "XX.LOW..LHZ" in notes[0] and "1.99" in notes[0]
    assert noise_gate([at, below], BROADBAND) == ([at, below], [])


def test_weights_follow_the_formula_and_eps_one_is_the_old_weighting() -> None:
    channels = _network(2e11)
    weights = noise_weights(channels, V03)
    a, b = channels[0], channels[-1]

    def expected(c: StationChannel) -> float:
        return float((c.noise_rms**2 + 0.09 * (c.rms**2 - c.noise_rms**2)) ** -0.5)

    assert weights[a.key] / weights[b.key] == pytest.approx(expected(a) / expected(b))
    assert V03.noise is not None
    old = V03.model_copy(update={"noise": V03.noise.model_copy(update={"weight_eps": 1.0})})
    assert noise_weights(channels, old) == pytest.approx(station_weights(channels))


def test_a_quiet_dead_channel_cannot_buy_weight() -> None:
    """Under 1/RMS a channel with no signal and little noise outweighed all the others."""
    channels = _network(2e11)
    dead = replace(channels[0], data=channels[0].noise_windows[0])
    kept, _ = noise_gate([dead, *channels[1:]], V03)
    assert dead.key not in {c.key for c in kept}


def test_a_bootstrap_draw_filters_the_record_before_cutting_it() -> None:
    channel = _network(2e11)[0]
    np.testing.assert_allclose(reband(channel, dt=1.0, config=V03), channel.data)
    draw = plan_draw(0, np.random.default_rng(0), config=V03, n_stations=8)
    band = V03.band.model_copy(update={"short_period_s": draw.short_period_s})
    other = reband(channel, dt=1.0, config=V03.model_copy(update={"band": band}))
    assert other.shape == channel.data.shape and not np.allclose(other, channel.data, atol=0)


# --- the round trip and the nulls -------------------------------------------------------------


def test_a_known_force_in_noise_comes_back_and_passes_every_test() -> None:
    result = _screen(_network(2e11))
    assert result.refusal is None, result.refusal
    assert result.final is not None and result.support is not None
    assert peak_of(result.final.forces) == pytest.approx(2e11, rel=0.15)
    truth = _force(2e11).reshape(-1)
    assert np.corrcoef(result.final.forces[:, :301].reshape(-1), truth)[0, 1] > 0.95
    assert result.support.prediction_variance_reduction <= result.support.variance_reduction
    assert len(result.support.noise_peaks_n) == 13
    assert [t.name.split()[0] for t in result.tests] == ["R1", "R2", "R3", "R4", "R5"]
    assert set(result.gate_sensitivity) == {"1.5", "3"}
    assert all(abs(lag) <= 1.0 for lag in result.support.station_lag_s.values())


@pytest.mark.parametrize("seed", range(4))
def test_pre_event_noise_is_never_published(seed: int) -> None:
    result = _screen(_network(0.0, seed=seed))
    assert result.refusal is not None and "R1 geometry" in result.refusal
    assert result.final is None, "geometry is checked before any inversion"


@pytest.mark.parametrize("seed", range(3))
def test_noise_is_refused_even_when_the_gate_is_switched_off(seed: int) -> None:
    """The gate is one defence. The fit, prediction, support and amplitude tests are the others."""
    assert QUICK.noise is not None
    open_gate = QUICK.model_copy(
        update={"noise": QUICK.noise.model_copy(update={"min_signal_to_noise": 1e-6})}
    )
    result = _screen(_network(0.0, seed=seed), open_gate)
    assert result.support is not None
    failed = {t.name.split()[0] for t in result.tests if not t.passed}
    assert {"R3", "R4", "R5"} <= failed


@pytest.mark.parametrize("seed", range(3))
def test_loud_energy_that_no_single_force_explains_is_refused(seed: int) -> None:
    result = _screen(_network(2e11, seed=seed, scramble=True))
    assert result.support is not None, "the gate must not be what stops this"
    assert {"R3", "R4"} <= {t.name.split()[0] for t in result.tests if not t.passed}


def test_all_tests_are_reported_when_one_fails() -> None:
    result = _screen(_network(2e11, scramble=True))
    assert len(result.tests) == 5
    assert result.refusal is not None and result.refusal.count("R") >= 2


def test_the_runout_bearing_is_opposite_the_first_push() -> None:
    """The mass is thrown east-north-east, so the ground is pushed west-south-west first."""
    draws = BootstrapDraws(forces=np.stack([-_force(2e11), -_force(1e11)]))
    run = InversionRun(
        force_history=ForceHistory(),
        target=None,  # type: ignore[arg-type]
        config=V03,
        draws=draws,
    )
    bearing = runout_bearing(run)
    assert bearing is not None
    assert bearing["p50"] == pytest.approx(math.degrees(math.atan2(1.0, 0.3)), abs=1.0)
    assert runout_bearing(replace(run, draws=None)) is None


# --- the floors, one at a time ----------------------------------------------------------------


def _support(**changes: object) -> Support:
    base = Support(
        variance_reduction=0.20,
        equal_weight_variance_reduction=0.20,
        prediction_variance_reduction=0.20,
        station_prediction={},
        supporting_stations=list("abcde"),
        supporting_gap_deg=200.0,
        peak_force_n=5.0,
        noise_peaks_n=[1.0] * 5,
        channel_variance_reduction={},
        station_lag_s={},
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def test_values_exactly_on_every_floor_pass() -> None:
    assert all(test.passed for test in support_tests(_support(), V03))


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"variance_reduction": 0.199}, "R2 fit"),
        ({"equal_weight_variance_reduction": 0.199}, "R2 fit"),
        ({"prediction_variance_reduction": 0.199}, "R3 prediction"),
        ({"supporting_stations": list("abcd")}, "R4 support"),
        ({"supporting_gap_deg": 200.1}, "R4 support"),
        ({"peak_force_n": 4.99}, "R5 amplitude"),
        ({"noise_peaks_n": [0.1] * 4}, "R5 amplitude"),
        ({"noise_peaks_n": []}, "R5 amplitude"),
    ],
)
def test_each_floor_refuses_on_its_own(changes: dict[str, object], expected: str) -> None:
    failed = [test.name for test in support_tests(_support(**changes), V03) if not test.passed]
    assert failed == [expected]


def test_one_transient_does_not_move_the_noise_amplitude() -> None:
    """US.AHID reads 30-11,000 times its median for half an hour before Bingham Canyon."""
    calm, disturbed = (
        _support(noise_peaks_n=[1.0] * 13),
        _support(noise_peaks_n=[1.0] * 9 + [1e4] * 4),
    )
    assert calm.peak_to_noise == disturbed.peak_to_noise
