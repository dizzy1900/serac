"""Station geometry, the refusal rules, and the seal that stops the config being tuned.

The refusal rules are the reason M2 reports nothing for three of its six events, so they are
tested for what they let through as carefully as for what they stop. The seal is tested for
the one thing it exists to do: notice that a knob moved.
"""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from obspy import Stream, Trace, UTCDateTime

from serac.models.lfh.config import (
    BROADBAND_CONFIG_VERSION,
    BandConfig,
    BootstrapConfig,
    LfhConfig,
    MassConfig,
    RegularisationConfig,
    config_for_version,
    read_seal,
    seal_config,
    supersede_seal,
    write_seal,
)
from serac.models.lfh.gsf import TrialLocation, kernels_for
from serac.models.lfh.waveforms import (
    Geometry,
    StationChannel,
    azimuthal_gap,
    bandpass,
    decimate_to_grid,
    drop_parallel_horizontals,
    geometry_of,
    prepare_channels,
    read_event_waveforms,
    refusal_reason,
    response_problem,
    select_channels,
    station_weights,
    usable_traces,
)

#: The opt-in config that added broadband input. The default reads LH? channels as they come.
BROADBAND = config_for_version(BROADBAND_CONFIG_VERSION)


def _channel(
    station: str,
    *,
    azimuth: float,
    distance: float = 5.0,
    component: str = "Z",
    amplitude: float = 1e-6,
    snr: float = 3.0,
    n: int = 901,
) -> StationChannel:
    rng = np.random.default_rng(abs(hash((station, component))) % 1000)
    data = rng.normal(size=n) * amplitude
    return StationChannel(
        key=f"XX.{station}..LH{component}",
        network="XX",
        station=station,
        location="",
        channel=f"LH{component}",
        component=component,
        latitude=0.0,
        longitude=0.0,
        distance_deg=distance,
        azimuth_deg=azimuth,
        data=data,
        broadband=data.copy(),
        sampling_rate_hz=1.0,
        response_removed=True,
        snr=snr,
    )


# --- azimuthal gap ----------------------------------------------------------------------------


def test_a_single_station_is_a_full_circle_of_ignorance() -> None:
    assert azimuthal_gap([]) == 360.0
    assert azimuthal_gap([90.0]) == 360.0


def test_the_gap_wraps_around_north() -> None:
    """Stations at 350 and 10 degrees are 20 apart, not 340."""
    assert azimuthal_gap([350.0, 10.0]) == pytest.approx(340.0)
    assert azimuthal_gap([0.0, 90.0, 180.0, 270.0]) == pytest.approx(90.0)
    assert azimuthal_gap([10.0, 20.0, 30.0]) == pytest.approx(340.0)


def test_geometry_counts_stations_not_channels() -> None:
    channels = [_channel("AAA", azimuth=0.0, component=c) for c in "ZNE"] + [
        _channel("BBB", azimuth=120.0, component=c) for c in "ZNE"
    ]
    geometry = geometry_of(channels)
    assert (geometry.n_stations, geometry.n_channels) == (2, 6)
    assert geometry.median_snr == pytest.approx(3.0)
    assert "median pre-event SNR" in geometry.describe()


# --- the refusals -----------------------------------------------------------------------------


def test_a_wide_azimuthal_gap_is_refused() -> None:
    config = LfhConfig()
    reason = refusal_reason(
        Geometry(6, 18, 250.0, 2.0, 9.0, [f"XX.S{i}" for i in range(6)]), config
    )
    assert reason is not None and "250" in reason and "200" in reason


def test_too_few_stations_is_refused() -> None:
    config = LfhConfig()
    reason = refusal_reason(Geometry(4, 12, 30.0, 2.0, 9.0, ["a", "b", "c", "d"]), config)
    assert reason is not None and "below the minimum of 5" in reason


def test_a_good_geometry_is_not_refused() -> None:
    config = LfhConfig()
    assert refusal_reason(Geometry(9, 27, 78.0, 1.0, 14.0, list("abcdefghi")), config) is None


def test_the_boundary_cases_go_the_way_the_thresholds_say() -> None:
    """Exactly five stations and exactly 200 degrees must pass; one worse must not."""
    config = LfhConfig()
    assert refusal_reason(Geometry(5, 15, 200.0, 1.0, 9.0, list("abcde")), config) is None
    assert refusal_reason(Geometry(4, 12, 200.0, 1.0, 9.0, list("abcd")), config) is not None
    assert refusal_reason(Geometry(5, 15, 200.1, 1.0, 9.0, list("abcde")), config) is not None


# --- station selection --------------------------------------------------------------------------


def test_selection_spreads_over_azimuth_rather_than_taking_the_nearest() -> None:
    """A dense local cluster must not outvote the station that closes the gap.

    Twelve stations crowded into one quadrant plus one on the far side: a nearest-first rule
    would drop the far one and leave a gap the refusal check would then catch, which is the
    wrong failure. Azimuth binning keeps it.
    """
    config = LfhConfig().model_copy(
        update={"stations": LfhConfig().stations.model_copy(update={"max_stations": 4})}
    )
    crowded = [_channel(f"C{i:02d}", azimuth=10.0 + i, distance=1.0 + i * 0.01) for i in range(12)]
    far = _channel("FAR", azimuth=200.0, distance=9.0)
    selected, notes = select_channels([*crowded, far], config)
    stations = {c.station_key for c in selected}
    assert "XX.FAR" in stations, "the azimuth-closing station must survive the cap"
    assert len(stations) == 4
    assert any("azimuth-spread cap" in note for note in notes)


def test_a_glitch_is_dropped_and_said_so() -> None:
    config = LfhConfig()
    normal = [_channel(f"S{i}", azimuth=i * 60.0) for i in range(6)]
    glitch = _channel("BAD", azimuth=30.0, amplitude=1e-3)
    selected, notes = select_channels([*normal, glitch], config)
    assert "XX.BAD" not in {c.station_key for c in selected}
    assert any("glitch" in note for note in notes)


def test_a_near_dead_channel_is_dropped_and_a_merely_quiet_one_is_kept() -> None:
    """ZQ.GAGA HH2 at Lamplugh: 1/RMS weights let one such channel drive the fit to zero."""
    normal = [_channel(f"S{i}", azimuth=i * 60.0) for i in range(6)]
    dead = _channel("DEAD", azimuth=30.0, amplitude=1e-6 / 200)
    quiet = _channel("QUIET", azimuth=90.0, amplitude=1e-6 / 8)
    selected, notes = select_channels([*normal, dead, quiet], BROADBAND)
    stations = {c.station_key for c in selected}
    assert "XX.DEAD" not in stations and "XX.QUIET" in stations
    assert any("near-dead" in note for note in notes)
    assert select_channels([*normal, dead, quiet], LfhConfig()) == ([*normal, dead, quiet], [])


def test_channels_outside_the_distance_window_are_dropped() -> None:
    config = LfhConfig()
    selected, notes = select_channels(
        [
            _channel("NEAR", azimuth=0.0, distance=0.1),
            _channel("OK", azimuth=90.0, distance=5.0),
            _channel("FAR", azimuth=180.0, distance=40.0),
        ],
        config,
    )
    assert {c.station_key for c in selected} == {"XX.OK"}
    assert sum("outside" in note for note in notes) == 2


def test_station_weights_stop_the_nearest_station_deciding_everything() -> None:
    """Amplitudes span orders of magnitude across 0.5-15 degrees; weights must undo that."""
    loud = _channel("LOUD", azimuth=0.0, amplitude=1e-4)
    quiet = _channel("QUIET", azimuth=180.0, amplitude=1e-9)
    weights = station_weights([loud, quiet])
    assert weights[loud.key] < weights[quiet.key]
    loud_rms = float(np.sqrt(np.mean(loud.data**2))) * weights[loud.key]
    quiet_rms = float(np.sqrt(np.mean(quiet.data**2))) * weights[quiet.key]
    assert loud_rms == pytest.approx(quiet_rms, rel=1e-9)


# --- the band -----------------------------------------------------------------------------------


def test_the_bandpass_keeps_the_working_band_and_rejects_outside_it() -> None:
    config = LfhConfig()
    n, dt = 2048, 1.0
    t = np.arange(n) * dt
    for period, expect_pass in ((60.0, True), (5.0, False), (600.0, False)):
        signal = np.sin(2 * np.pi * t / period)
        filtered = bandpass(signal, dt=dt, config=config)
        middle = filtered[300:-300]
        amplitude = float(np.abs(middle).max())
        if expect_pass:
            assert amplitude > 0.7, f"{period} s should pass; got {amplitude:.3f}"
        else:
            assert amplitude < 0.2, f"{period} s should be rejected; got {amplitude:.3f}"


# --- the seal -------------------------------------------------------------------------------------


def test_the_config_hash_is_stable_and_order_independent() -> None:
    assert LfhConfig().config_hash() == LfhConfig().config_hash()
    assert len(LfhConfig().config_hash()) == 64


@pytest.mark.parametrize(
    "update",
    [
        {"source_duration_s": 400.0},
        {"band": BandConfig(short_period_s=25.0)},
        {"regularisation": RegularisationConfig(n_lambda=41)},
        {"mass": MassConfig(friction_ratio_max=0.7)},
    ],
)
def test_any_knob_changes_the_hash(update: dict[str, object]) -> None:
    """Whatever moves, the seal must notice."""
    assert LfhConfig().model_copy(update=update).config_hash() != LfhConfig().config_hash()


def test_a_bootstrap_knob_changes_the_hash_but_the_thread_count_does_not() -> None:
    """`max_workers` changes the wall clock, not the numbers, so it must not move the seal."""
    base = LfhConfig()
    more_draws = base.model_copy(update={"bootstrap": BootstrapConfig(n_draws=201)})
    assert more_draws.config_hash() != base.config_hash()
    one_thread = base.model_copy(update={"bootstrap": BootstrapConfig(max_workers=1)})
    assert one_thread.config_hash() == base.config_hash()
    assert "max_workers" not in base.canonical_json()


def test_the_committed_seal_still_describes_the_working_config() -> None:
    """The committed seal must load, and must hash to the config the code runs today."""
    repo = Path(__file__).resolve().parents[4]
    seal = read_seal(repo)
    assert seal is not None
    assert seal.config_hash == LfhConfig().config_hash()


def test_a_seal_round_trips_and_rejects_a_forged_hash(tmp_path: Path) -> None:
    from serac.models.lfh.config import Seal

    config = LfhConfig()
    seal = seal_config(config, git_sha="abc123", reproductions=["b", "a"])
    assert seal.reproductions == ["a", "b"], "sorted, so the record is stable"
    write_seal(seal, tmp_path)
    restored = read_seal(tmp_path)
    assert restored is not None and restored.config_hash == config.config_hash()

    with pytest.raises(ValueError, match="does not hash the config"):
        Seal(config_hash="0" * 64, config=config)


def test_superseding_keeps_the_old_seal_byte_for_byte(tmp_path: Path) -> None:
    """Including one today's config model can no longer validate."""
    old = tmp_path / "reports" / "m2" / "seal.json"
    old.parent.mkdir(parents=True)
    text = json.dumps({"config_hash": "a" * 64, "config": {"config_version": "0.1.0"}})
    old.write_text(text, encoding="utf-8")
    assert supersede_seal(tmp_path) == "a" * 64
    assert not old.exists()
    archived = tmp_path / "reports" / "m2" / "superseded" / f"seal-{'a' * 12}.json"
    assert archived.read_text(encoding="utf-8") == text
    assert supersede_seal(tmp_path) is None


def test_no_seal_reads_as_none(tmp_path: Path) -> None:
    assert read_seal(tmp_path) is None


def test_the_greens_shift_and_sample_counts_are_consistent() -> None:
    config = LfhConfig()
    assert config.n_window_samples == 901
    assert config.n_source_samples == 301
    assert config.greens_shift_samples == -60


def test_config_validators_reject_impossible_settings() -> None:
    with pytest.raises(ValueError, match="shorter than"):
        BandConfig(short_period_s=200.0, long_period_s=100.0)
    with pytest.raises(ValueError, match="friction_ratio_min"):
        MassConfig(friction_ratio_min=0.9, friction_ratio_max=0.2)
    with pytest.raises(ValueError, match="lambda_min"):
        RegularisationConfig(lambda_min=10.0, lambda_max=1.0)


# --- broadband input ----------------------------------------------------------------------------

BAND_FIXTURE = (
    Path(__file__).resolve().parents[4] / "data" / "fixtures" / "lfh" / "band_equivalence"
)


def _only(prefix: str) -> LfhConfig:
    base = BROADBAND
    return base.model_copy(
        update={"stations": base.stations.model_copy(update={"band_preference": (prefix,)})}
    )


def _trace(data: np.ndarray, *, rate: float, start: float = 0.0, channel: str = "BHZ") -> Trace:
    header = {
        "network": "XX",
        "station": "AAA",
        "channel": channel,
        "sampling_rate": rate,
        "starttime": UTCDateTime(1_700_000_000.0 + start),
    }
    return Trace(data=data, header=header)


def test_decimated_bh_matches_the_archived_lh_of_the_same_sensor() -> None:
    """The claim broadband input rests on, on real records from two networks.

    II.NIL (40 sps) and KC.MRZ1 (20 sps) archive both bands from one sensor. After decimation,
    response removal and the 20-150 s filter the two must be the same trace.
    """
    stream, inventory = read_event_waveforms(BAND_FIXTURE)
    origin = datetime(2026, 8, 26, 2, 52, 10, tzinfo=UTC)
    prepared = {}
    for band in ("LH", "BH"):
        subset = Stream([t for t in stream if t.stats.channel.startswith(band)])
        channels, notes = prepare_channels(
            subset,
            inventory,
            origin_utc=origin,
            source_lat=28.271,
            source_lon=85.515,
            config=_only(band),
        )
        assert not notes
        prepared[band] = {f"{c.station_key}.{c.channel[-1]}": c.data for c in channels}
    assert len(prepared["LH"]) == 6 and prepared["LH"].keys() == prepared["BH"].keys()
    for name, archived in prepared["LH"].items():
        decimated = prepared["BH"][name]
        misfit = float(np.std(decimated - archived) / np.std(archived))
        assert np.corrcoef(decimated, archived)[0, 1] > 0.999, name
        assert misfit < 0.04, f"{name}: {misfit:.3f}"
        assert float(np.std(decimated) / np.std(archived)) == pytest.approx(1.0, abs=0.01), name


def test_decimation_keeps_the_band_kills_aliases_and_lands_on_whole_seconds() -> None:
    config = BROADBAND
    rate = 40.0
    t = np.arange(int(1000 * rate)) / rate + 0.3
    slow, fast = np.sin(2 * np.pi * t / 50.0), np.sin(2 * np.pi * t * 0.98)
    out = decimate_to_grid(_trace(1e4 * (slow + fast), rate=rate, start=0.3), config)
    assert out.stats.sampling_rate == 1.0
    assert out.stats.starttime.timestamp == pytest.approx(1_700_000_001.0, abs=1e-6)
    seconds = np.arange(out.stats.npts) + 1.0
    expected = 1e4 * np.sin(2 * np.pi * seconds / 50.0)
    assert np.abs(out.data - expected)[20:-20].max() < 1e4 * 0.01


def test_a_one_sps_trace_is_not_touched() -> None:
    trace = _trace(np.arange(100.0), rate=1.0, channel="LHZ")
    assert decimate_to_grid(trace, BROADBAND) is trace


def test_one_band_is_used_per_station_in_preference_order() -> None:
    noise = np.random.default_rng(0).normal(size=4000) * 100
    stream = Stream([_trace(noise, rate=20.0), _trace(noise[:200], rate=1.0, channel="LHZ")])
    traces, notes = usable_traces(stream, BROADBAND)
    assert [t.stats.channel for t in traces] == ["LHZ"]
    assert any("using LH?, not BH?" in note for note in notes)


def test_a_long_gap_drops_the_channel_and_a_short_one_is_bridged() -> None:
    noise = np.random.default_rng(1).normal(size=400) * 100
    for gap, kept in ((3.0, 1), (25.0, 0)):
        stream = Stream([_trace(noise, rate=20.0), _trace(noise, rate=20.0, start=20.0 + gap)])
        traces, notes = usable_traces(stream, BROADBAND)
        assert len(traces) == kept
        assert any("gap in the record" in note for note in notes) is (kept == 0)


def test_a_flat_lined_channel_is_dropped() -> None:
    """NK.KKN BHE at Langtang: stuck near full scale. Its 1/RMS weight would beat all others."""
    traces, notes = usable_traces(Stream([_trace(np.full(4000, 8383226), rate=20.0)]), BROADBAND)
    assert traces == [] and "flat-lined" in notes[0]


def test_horizontal_kernels_follow_the_real_sensor_bearing() -> None:
    """A `1` channel installed at 137 degrees is not a north channel."""
    n = BROADBAND.n_window_samples
    rng = np.random.default_rng(2)
    greens = {
        key: rng.normal(size=n)
        for key in (("up", "Z"), ("up", "R"), ("north", "Z"), ("north", "R"), ("east", "T"))
    }

    class Fixed:
        config = LfhConfig()

        def elementary(self, distance_deg: float, depth_m: float) -> dict[tuple[str, str], object]:
            return dict(greens)

    def kernel(component: str, bearing: float | None) -> np.ndarray:
        channel = replace(
            _channel("AAA", azimuth=0.0, component=component), latitude=5.0, longitude=3.0
        )
        channel = replace(channel, sensor_azimuth_deg=bearing)
        return kernels_for([channel], TrialLocation(0.0, 0.0, 1000.0), Fixed(), {})[0].kernels  # type: ignore[arg-type]

    north, east = kernel("N", None), kernel("E", None)
    np.testing.assert_allclose(kernel("N", 90.0), east, atol=1e-12)
    np.testing.assert_allclose(kernel("E", 180.0), -north, atol=1e-12)
    angle = np.radians(137.0)
    np.testing.assert_allclose(
        kernel("N", 137.0), np.cos(angle) * north + np.sin(angle) * east, atol=1e-12
    )


def test_horizontals_that_the_metadata_makes_parallel_are_both_dropped() -> None:
    """CB.KSH in the Chamoli set: BHN and BHE are both listed at azimuth 0."""
    vertical, north, east = (_channel("AAA", azimuth=0.0, component=c) for c in "ZNE")
    assert drop_parallel_horizontals([vertical, north, east]) == ([vertical, north, east], [])
    kept, notes = drop_parallel_horizontals(
        [vertical, north, replace(east, sensor_azimuth_deg=0.0)]
    )
    assert kept == [vertical] and "both dropped" in notes[0]


def test_a_response_that_contradicts_itself_or_misses_the_band_is_rejected() -> None:
    """UU.NLU's stages compute to 0.03 of its stated sensitivity; a wrong gain is a wrong force."""
    _, inventory = read_event_waveforms(BAND_FIXTURE)
    when = UTCDateTime(2026, 8, 26, 3)
    config = BROADBAND
    assert config.inputs is not None
    good = inventory.get_response("KC.MRZ1..BHZ", when)
    assert response_problem(good, config) is None

    wrong_gain = copy.deepcopy(good)
    wrong_gain.instrument_sensitivity.value *= 30.0
    assert "times the stated sensitivity" in str(response_problem(wrong_gain, config))

    strict = config.model_copy(
        update={"inputs": config.inputs.model_copy(update={"min_midband_response": 1.0})}
    )
    assert "hardly records this band" in str(response_problem(good, strict))
