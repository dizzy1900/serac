"""One real earthquake record through the whole measurement: II.NIL, us6000b26j, 11.4 degrees."""

from __future__ import annotations

import gzip
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from serac.adapters.seismic.syngine import geocentric_distance_azimuth
from serac.models.lfh.config import Seal
from serac.models.lfh.paths.correct import apply_delay
from serac.models.lfh.paths.measure import Source, measure_station
from serac.models.lfh.paths.protocol import AMENDED_PATH, load_protocol
from serac.models.lfh.paths.records import AXIS, path_config, prepare_record, radial_at_station

REPO = Path(__file__).resolve().parents[4]
FOLDER = REPO / "data/fixtures/lfh_paths/record"
PROTOCOL = load_protocol(REPO, AMENDED_PATH)
EVENT = next(e for e in PROTOCOL["events"]["table"] if e["event_id"] == "us6000b26j")
PERIODS = (100.0, 75.0, 60.0, 50.0, 45.0, 40.0)


@pytest.fixture(scope="module")
def prepared() -> tuple[Any, Source, Any]:
    obspy = pytest.importorskip("obspy")
    seal = Seal.model_validate_json((REPO / "reports/m2/v0.2.1/seal.json").read_text("utf-8"))
    config = path_config(seal.config)
    xml = gzip.decompress((FOLDER / "II.NIL.xml.gz").read_bytes())
    record, notes = prepare_record(
        obspy.read(str(FOLDER / "us6000b26j.II.NIL.LH.mseed")),
        obspy.read_inventory(io.BytesIO(xml)),
        event_id="us6000b26j",
        station="II.NIL",
        origin_utc=datetime.fromisoformat(EVENT["origin_time_utc"]),
        source_lat=EVENT["latitude"],
        source_lon=EVENT["longitude"],
        config=config,
    )
    assert record is not None, notes
    nominal = next(
        t for t in EVENT["moment_tensors"] if t["product_code"] == EVENT["nominal_tensor_product"]
    )
    with np.load(FOLDER / "us6000b26j.II.NIL.prem_a_20s.npz", allow_pickle=False) as payload:
        assert float(payload["distance_deg"]) == pytest.approx(record.distance_deg, abs=0.001)
        elementary = np.asarray(payload["elementary"], dtype=float)
    source = Source("nominal", nominal["tensor_nm_rr_tt_pp_rt_rp_tp"], elementary, True)
    return record, source, config


def _measure(record: Any, source: Source, config: Any, observed: dict[str, np.ndarray]) -> Any:
    found = measure_station(
        event_id="us6000b26j", station="II.NIL", observed=observed, axis=AXIS, sources=[source],
        distance_deg=record.distance_deg, azimuth_deg=record.azimuth_deg, protocol=PROTOCOL,
        config=config, periods=PERIODS,
    )  # fmt: skip
    return {(m.component, m.period_s): m for m in found}


def test_prem_is_early_and_more_so_at_shorter_periods(prepared: Any) -> None:
    record, source, config = prepared
    found = _measure(record, source, config, record.data)
    delay = {p: found[("Z", p)].delay_s for p in PERIODS}
    assert all(found[("Z", p)].snr > 5.0 for p in PERIODS)
    assert abs(delay[100.0]) < 10.0
    assert delay[40.0] > delay[50.0] > delay[60.0] > delay[100.0]
    assert delay[40.0] > 15.0
    # In M2's band one shift cannot repair it, on a record far above its noise.
    assert found[("Z", None)].snr > 100.0
    assert "correlation" in found[("Z", None)].failed


def test_a_delay_added_to_the_real_record_is_measured(prepared: Any) -> None:
    record, source, config = prepared
    before = _measure(record, source, config, record.data)
    late = {c: apply_delay(d, 1.0, np.array([1.0]), np.array([4.0]))
            for c, d in record.data.items()}  # fmt: skip
    after = _measure(record, source, config, late)
    for p in (60.0, 50.0, 40.0):
        assert after[("Z", p)].delay_s - before[("Z", p)].delay_s == pytest.approx(4.0, abs=0.3)


def test_ledger_rows_point_at_what_was_fetched() -> None:
    lines = (REPO / "data/manifest.jsonl").read_text().splitlines()
    rows = [json.loads(x) for x in lines if '"path":"data/fixtures/lfh_paths/record/' in x]
    assert {Path(r["path"]).name for r in rows} == {p.name for p in FOLDER.iterdir()}
    assert all(r["status"] == "fetched" and r["params"]["fetched_sha256"] for r in rows)


def test_waves_arrive_along_the_back_azimuth_not_the_azimuth_at_the_source() -> None:
    """Syngine's own N, E, R and T for a force at Langtang, received at TJ.MANEM.

    M2 0.2.x turns R and T into N and E with the azimuth at the source. At this distance and
    latitude the two directions are more than 7 degrees apart (RELEASE_STATUS, Known gaps 91).
    """
    obspy = pytest.importorskip("obspy")
    stream = obspy.read(str(FOLDER / "prem_force_langtang_to_manem.NERT.mseed"))
    n, e, r, t = (np.asarray(stream.select(channel=f"*{c}")[0].data, dtype=float) for c in "NERT")
    # The bearing of Syngine's R axis. It points back at the source, hence the half turn.
    (rn, re), _ = np.linalg.lstsq(np.c_[r, t], np.c_[n, e], rcond=None)[0]
    travel = (np.degrees(np.arctan2(re, rn)) + 180.0) % 360.0
    true = radial_at_station(28.271, 85.515, 37.542, 71.68)
    at_source = geocentric_distance_azimuth(28.271, 85.515, 37.542, 71.68)[1]
    assert travel == pytest.approx(true, abs=0.01)
    assert at_source - travel > 7.0
