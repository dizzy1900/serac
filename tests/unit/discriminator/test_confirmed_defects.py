"""One test per confirmed M1 defect. All waveforms and responses are synthetic."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from obspy import Stream, Trace, UTCDateTime
from obspy.core.inventory import Channel, Inventory, Network, Station
from obspy.core.inventory.response import Response
from tests.conftest import REPO_ROOT

from serac.cli_stream import nearest_site_channels
from serac.domain.seismic import SeismicTrace, Sncl, TraceEncoding, TraceProvenance
from serac.models.discriminator import features as ft
from serac.models.discriminator import streaming as st
from serac.models.discriminator import windows as win
from serac.models.discriminator.catalog import CatalogEntry, ClassLabel
from serac.models.discriminator.dataset import (
    assign_loro,
    assign_time_forward,
    link_shared_sources,
    load_index,
    sources_across_folds,
)
from serac.models.discriminator.regions import HELD_OUT_REGION
from serac.ports.seismic import StationRef
from serac.validation import discriminator as gate
from serac.validation.result import Suite

T0 = datetime(2026, 1, 1, tzinfo=UTC)
RATE = 20.0
GAIN = 1.0e9


def _response(stage_gain: float = GAIN, stated: float | None = None) -> Response:
    response = Response.from_paz(
        zeros=[0j, 0j],
        poles=[-0.037 + 0.037j, -0.037 - 0.037j],
        stage_gain=stage_gain,
        input_units="M/S",
        output_units="COUNTS",
    )
    if stated is not None:
        response.instrument_sensitivity.value = stated
    return response


def _inventory(responses: dict[str, Response]) -> Inventory:
    """`responses` maps net.sta.loc.cha to a response."""
    networks = []
    for key, response in responses.items():
        network, station, location, channel = key.split(".")
        networks.append(
            Network(
                network,
                stations=[
                    Station(
                        station,
                        0.0,
                        0.0,
                        0.0,
                        channels=[
                            Channel(
                                channel,
                                location,
                                0.0,
                                0.0,
                                0.0,
                                0.0,
                                sample_rate=RATE,
                                response=response,
                                start_date=UTCDateTime(2000, 1, 1),
                            )
                        ],
                    )
                ],
            )
        )
    return Inventory(networks=networks, source="synthetic")


def _counts(seed: int, seconds: float, offset: float = 0.0) -> np.ndarray:
    n = int(seconds * RATE)
    noise = np.random.default_rng(seed).standard_normal(n)
    return (np.convolve(noise, np.ones(40) / 40, mode="same") * 1.0e3 + offset).astype("<f4")


def _chunk(key: str, start_s: float, samples: np.ndarray) -> SeismicTrace:
    network, station, location, channel = key.split(".")
    start = T0 + timedelta(seconds=start_s)
    data = np.asarray(samples, dtype="<f4").tobytes()
    return SeismicTrace(
        trace_id=f"{key}@{start_s}",
        sncl=Sncl(network=network, station=station, location=location, channel=channel),
        start_time_utc=start,
        end_time_utc=start + timedelta(seconds=(len(samples) - 1) / RATE),
        sampling_rate_hz=RATE,
        npts=len(samples),
        encoding=TraceEncoding.float32le,
        data=data,
        data_sha256=hashlib.sha256(data).hexdigest(),
        sequence=1,
        provenance=TraceProvenance(source="fixture", retrieved_at=T0, fixture_path="in-test"),
    )


class _Model:
    """Always certain it is a mass movement, and counts how often it was asked."""

    artifact = SimpleNamespace(model_sha256="b" * 64, train_event_groups_sha256="a" * 64)
    calibrator = SimpleNamespace(method="sigmoid", n_fitted=1)

    def __init__(self, probability: float = 0.9) -> None:
        self.probability = probability
        self.asked = 0

    def class_probabilities(self, features: np.ndarray) -> np.ndarray:
        self.asked += 1
        return np.array([[0.9, 0.05, 0.05]])

    def calibrated_probability(self, features: np.ndarray) -> np.ndarray:
        return np.array([self.probability])


def _detector(
    keys: Iterable[str], *, mode: st.Mode = "batch_600s", without_response: Iterable[str] = (), **kw
) -> st.DiscriminatorDetector:
    missing = set(without_response)
    inventory = _inventory({k: _response() for k in keys if k not in missing})
    return st.DiscriminatorDetector(
        model=_Model(**kw),  # type: ignore[arg-type]
        inventory=inventory,
        mode=mode,
    )


def _feed(
    detector: st.DiscriminatorDetector,
    keys: Iterable[str],
    *,
    seconds: float = 620.0,
    skip: tuple[float, float] | None = None,
) -> None:
    for seed, key in enumerate(keys):
        samples = _counts(seed, seconds)
        for start in np.arange(0.0, seconds, 5.0):
            if skip is not None and skip[0] <= start < skip[1]:
                continue
            first = int(start * RATE)
            detector.ingest(_chunk(key, float(start), samples[first : first + int(5 * RATE)]))


THREE = ["AA.ONE..BHZ", "BB.TWO..BHZ", "CC.THR..BHZ"]


# --- M1-2: selection asks which sites have data ------------------------------------------


def _entry() -> CatalogEntry:
    return CatalogEntry(
        entry_id="pos/test",
        event_group="test",
        class_label=ClassLabel.mass_movement,
        origin_utc=T0,
        latitude=30.0,
        longitude=80.0,
        source="esec",
        source_ids=["esec:test"],
        region_id="high_mountain_asia",
        location_basis="synthetic",
    )


def _rows(count: int, *, locations: tuple[str, ...] = ("",)) -> list[dict[str, object]]:
    return [
        {
            "net": "XX",
            "sta": f"S{i:02d}",
            "loc": location,
            "cha": "BHZ",
            "lat": 30.0 + (2.0 + 0.2 * i) * np.cos(np.radians(37.0 * i)),
            "lon": 80.0 + (2.0 + 0.2 * i) * np.sin(np.radians(37.0 * i)),
            "rate": 40.0,
        }
        for i in range(count)
        for location in locations
    ]


def test_m1_2_a_site_without_data_is_replaced_by_the_next_one() -> None:
    ranked = win.rank_stations(_entry(), _rows(21))
    empty = {c.site for c in ranked[:10]}
    selection = win.select_with_data(ranked, lambda c: c.site not in empty)
    assert len(ranked) == 21
    assert len(selection.stations) == 11, "eleven sites had data and every one must be used"
    assert selection.n_offered == 21
    assert set(selection.with_data).isdisjoint(empty)
    assert set(selection.asked) == {c.site for c in ranked}


def test_m1_2_no_more_sites_are_asked_than_needed() -> None:
    ranked = win.rank_stations(_entry(), _rows(30))
    selection = win.select_with_data(ranked, lambda _: True)
    assert selection.asked == [c.site for c in ranked[: win.MAX_STATIONS_PER_EVENT]]


# --- M1-3: the class may not depend on where the event sits ------------------------------


def _shift_result(tmp_path: Path, classes: list[str]) -> bool:
    path = tmp_path / gate.WINDOW_SHIFT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"shift_s": 60 * i, "predicted_class": c} for i, c in enumerate(classes)]
    path.write_text(
        json.dumps({"model_sha256": "m", "shifts_s": [0, 60], "events": {"e": rows}}),
        encoding="utf-8",
    )
    suite = Suite("t", tmp_path)
    gate.check_window_shift(suite, tmp_path, "m")
    return not suite.checks[0].failed


def test_m1_3_the_gate_fails_when_the_class_moves_with_the_window(tmp_path: Path) -> None:
    assert _shift_result(tmp_path, ["tectonic", "tectonic"]) is True
    assert _shift_result(tmp_path, ["tectonic", "mass_movement"]) is False


def test_m1_3_a_missing_record_is_a_failure(tmp_path: Path) -> None:
    suite = Suite("t", tmp_path)
    gate.check_window_shift(suite, tmp_path, "m")
    assert suite.checks[0].failed


# --- M1-4: one earthquake, one fold ------------------------------------------------------


def test_m1_4_linking_leaves_no_earthquake_in_two_folds() -> None:
    index = load_index(REPO_ROOT / gate.DATASET_DIR)
    for assignment in (assign_loro(index, HELD_OUT_REGION), assign_time_forward(index)):
        assert sources_across_folds(index, assignment), "the committed v0 split does leak"
        linked = link_shared_sources(index, assignment)
        assert sources_across_folds(index, linked) == {}
        # Nothing held out before is trained on after.
        order = ["train", "val", "test"]
        for group, fold in assignment.by_group.items():
            assert order.index(linked.by_group[group]) >= order.index(fold)


def test_m1_4_the_gate_reports_the_leak() -> None:
    suite = gate.run_suite(REPO_ROOT)
    shared = [c for c in suite.checks if c.name.startswith("no_source_shared_across_folds")]
    assert len(shared) == 2
    assert all(c.failed for c in shared)


# --- M1-5: a receiver is a site ----------------------------------------------------------


def test_m1_5_two_sensors_at_one_station_are_one_site() -> None:
    ranked = win.rank_stations(_entry(), _rows(4, locations=("00", "10")))
    assert len(ranked) == 4
    assert {c.location for c in ranked} == {"00"}


def test_m1_5_co_located_sensors_do_not_make_up_the_minimum() -> None:
    keys = ["IC.LSA.00.BHZ", "IC.LSA.10.BHZ", "II.NIL.10.BHZ"]
    detector = _detector(keys)
    _feed(detector, keys)
    assert detector.poll(T0 + timedelta(seconds=615)) == []
    assert detector.windows_scored == 0


def test_m1_5_a_receiver_without_a_vertical_is_not_counted() -> None:
    keys = ["AA.ONE..BHZ", "BB.TWO..BHZ", "CC.THR..BHN"]
    detector = _detector(keys)
    _feed(detector, keys)
    assert detector.poll(T0 + timedelta(seconds=615)) == []
    assert detector.windows_scored == 0


# --- M1-6: the live lane survives ordinary telemetry -------------------------------------


def test_m1_6_three_receivers_score_a_window() -> None:
    detector = _detector(THREE)
    _feed(detector, THREE)
    (candidate,) = detector.poll(T0 + timedelta(seconds=615))
    assert candidate.features["n_contributing_receivers"] == 3.0


def test_m1_6_one_lost_chunk_does_not_empty_the_buffer() -> None:
    detector = _detector(THREE)
    _feed(detector, THREE, skip=(300.0, 305.0))
    assert len(detector.poll(T0 + timedelta(seconds=615))) == 1


def test_m1_6_a_quarter_of_the_window_missing_is_refused() -> None:
    detector = _detector(THREE)
    _feed(detector, THREE, skip=(300.0, 450.0))
    assert detector.poll(T0 + timedelta(seconds=615)) == []


def test_m1_6_stations_gone_silent_are_not_scored() -> None:
    detector = _detector(THREE)
    _feed(detector, THREE)
    assert detector.poll(T0 + timedelta(seconds=1180)) == []


def test_m1_6_one_channel_without_a_response_is_dropped_and_named() -> None:
    keys = [*THREE, "DD.FOU..BHZ"]
    detector = _detector(keys, without_response=["DD.FOU..BHZ"])
    _feed(detector, keys)
    (candidate,) = detector.poll(T0 + timedelta(seconds=615))
    assert candidate.features["n_contributing_receivers"] == 3.0
    assert set(detector.channels_without_response) == {"DD.FOU..BHZ"}


def test_a_channel_that_cannot_be_processed_is_dropped_and_named_once(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    keys = [*THREE, "DD.FOU..BHZ"]
    detector = _detector(keys)
    process = detector._process

    def fail_for_one(stream: Stream, start: object, end: object) -> np.ndarray | None:
        if stream[0].stats.station == "FOU":
            raise ValueError("broken trace")
        return process(stream, start, end)

    monkeypatch.setattr(detector, "_process", fail_for_one)
    _feed(detector, keys)
    (candidate,) = detector.poll(T0 + timedelta(seconds=615))
    assert candidate.features["n_contributing_receivers"] == 3.0
    assert detector.channels_that_failed == {"DD.FOU..BHZ": "ValueError: broken trace"}
    assert caplog.text.count("DD.FOU..BHZ could not be processed") == 1


def test_m1_6_no_channel_with_a_response_still_refuses_loudly() -> None:
    detector = _detector(["ZZ.OTH..BHZ"])
    _feed(detector, THREE)
    detector.poll(T0 + timedelta(seconds=615))
    with pytest.raises(st.ResponseRequiredError, match="no buffered channel"):
        detector.poll(T0 + timedelta(seconds=616))


def test_m1_6_the_online_replay_takes_stations_not_channels() -> None:
    refs = [
        StationRef(
            sncl=Sncl(network="XX", station=station, location=location, channel=f"BH{component}"),
            latitude=0.0,
            longitude=0.0,
            distance_km=distance,
            data_centre="https://example.org",
        )
        for distance, station in ((100.0, "A"), (200.0, "B"), (300.0, "C"), (400.0, "D"))
        for location in ("00", "10")
        for component in "ZNE"
    ]
    chosen = nearest_site_channels(refs, max_sites=3)
    assert {s.station for s in chosen} == {"A", "B", "C"}
    assert len(chosen) == 9
    assert {s.location for s in chosen} == {"00"}


def test_m1_6_the_archive_adapter_asks_for_the_response() -> None:
    source = (REPO_ROOT / "src/serac/adapters/seismic/fdsn.py").read_text(encoding="utf-8")
    body = source.split("def _fetch_stationxml", 1)[1].split("\n    def ", 1)[0]
    assert '"level": "response"' in body


# --- M1-7: gaps and responses ------------------------------------------------------------


def test_m1_7_a_gap_on_a_channel_with_an_offset_adds_no_step() -> None:
    clean = _counts(1, 600.0, offset=-76_408.0).astype(np.float64)
    gapped = np.ma.masked_array(clean.copy(), mask=np.zeros(clean.size, dtype=bool))
    gapped.mask[4000:4500] = True
    bridged, fraction = win.bridge_gaps(gapped)
    assert fraction == pytest.approx(500 / clean.size)
    assert np.abs(bridged).max() <= np.abs(clean - clean.mean()).max() * 1.05


def _window(response: Response, *, gap: bool) -> tuple[np.ndarray, np.ndarray]:
    data = _counts(2, 600.0, offset=-76_408.0)
    header = {"network": "XX", "station": "S", "channel": "BHZ", "sampling_rate": RATE}
    start = UTCDateTime(T0.timestamp()) - 60
    trace = Trace(data=data, header=header | {"starttime": start})
    stream = Stream([trace])
    if gap:
        stream = Stream([trace.slice(start, start + 200), trace.slice(start + 225, None)])
    choice = win.rank_stations(_entry(), _rows(1))[0]
    return win.process_station_window(stream, _inventory({"XX.S..BHZ": response}), _entry(), choice)


def test_m1_7_a_short_gap_does_not_change_the_peak_velocity() -> None:
    clean, _ = _window(_response(), gap=False)
    gapped, valid = _window(_response(), gap=True)
    assert bool(valid[0])
    assert np.abs(gapped[0]).max() == pytest.approx(np.abs(clean[0]).max(), rel=0.5)


def test_m1_7_a_response_that_contradicts_its_sensitivity_is_refused() -> None:
    with pytest.raises(win.InconsistentResponseError):
        _window(_response(stage_gain=1.0, stated=GAIN), gap=False)


def test_m1_7_an_impossible_velocity_is_not_valid() -> None:
    _, valid = _window(_response(stage_gain=1.0), gap=False)
    assert not valid.any()


# --- M1-8: cost --------------------------------------------------------------------------


def test_m1_8_features_are_computed_once_per_window(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0
    real = ft.compute_features

    def counted(waveform: np.ndarray, valid: np.ndarray) -> dict[str, float]:
        nonlocal calls
        calls += 1
        return real(waveform, valid)

    monkeypatch.setattr(ft, "compute_features", counted)
    monkeypatch.setattr(st, "compute_features", counted, raising=False)
    detector = _detector(THREE)
    _feed(detector, THREE)
    detector.poll(T0 + timedelta(seconds=615))
    assert detector.windows_scored == 1
    assert calls == 1


@pytest.mark.parametrize("mode", ["batch_600s", "sliding_180s"])
def test_m1_8_both_modes_wait_a_stride_between_windows(mode: st.Mode) -> None:
    detector = _detector(THREE, mode=mode, probability=0.1)
    _feed(detector, THREE)
    for second in (610, 611, 612, 613, 614):
        detector.poll(T0 + timedelta(seconds=second))
    assert detector.windows_scored == 1


# --- the word "synthetic" goes with the detection (ADR-0061) --------------------------------------


@pytest.mark.parametrize("synthetic", [True, False])
def test_a_detection_from_records_made_in_code_says_so(synthetic: bool) -> None:
    detector = _detector(THREE)
    _feed(detector, THREE)
    if synthetic:
        made = TraceProvenance(source="synthetic", notes="made in this test")
        last = _chunk(THREE[0], 620.0, _counts(9, 5.0))
        detector.ingest(last.model_copy(update={"provenance": made}))
    found = detector.poll(T0 + timedelta(seconds=620.0))
    assert found
    assert ("SYNTHETIC INPUT" in (found[0].notes or "")) is synthetic
    detector.reset()
    assert not detector.synthetic_seen
