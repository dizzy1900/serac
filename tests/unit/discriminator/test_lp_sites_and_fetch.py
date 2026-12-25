"""Site choice for the long-period stream, and the limits its fetcher enforces. Synthetic only."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import numpy as np
import pytest
from obspy import Stream, Trace, UTCDateTime

from serac.domain.manifest import ManifestStatus
from serac.models.discriminator.lp_sites import (
    TARGET_DISTANCES_DEG,
    Site,
    SitePicker,
    degrees_between,
    unique_sites,
)
from serac.pipelines import m1v2_fetch as mf

T0 = datetime(2022, 1, 1, tzinfo=UTC)


def _site(name: str, latitude: float, longitude: float = 0.0, **kw: object) -> Site:
    return Site(network="XX", station=name, latitude=latitude, longitude=longitude, **kw)  # type: ignore[arg-type]


def _fill(picker: SitePicker) -> list[Site]:
    while (step := picker.next_slot()) is not None:
        picker.accept(*step)
    return picker.sites


def test_distance_is_in_degrees_of_arc() -> None:
    assert degrees_between(0, 0, 0, 90) == pytest.approx(90.0)
    assert degrees_between(10, 20, 10, 20) == pytest.approx(0.0, abs=1e-9)


def test_two_rows_of_one_station_are_one_site() -> None:
    assert len(unique_sites([_site("A", 11.0), _site("A", 11.0)])) == 1


def test_sites_are_chosen_near_the_target_distances_and_not_nearest_first() -> None:
    candidates = [_site(f"S{i:03d}", 5.0 + 0.6 * i) for i in range(26)]
    chosen = _fill(SitePicker(0.0, 0.0, candidates))
    assert len(chosen) == len(TARGET_DISTANCES_DEG)
    assert min(s.latitude for s in chosen) > 9.0, "the nearest sites must not be preferred"


def test_co_located_stations_are_not_both_chosen() -> None:
    chosen = _fill(SitePicker(0.0, 0.0, [_site("A", 11.0), _site("B", 11.1), _site("C", 14.0)]))
    assert {s.station for s in chosen} in ({"A", "C"}, {"B", "C"})


def test_a_rejected_site_is_replaced() -> None:
    picker = SitePicker(0.0, 0.0, [_site("A", 11.0), _site("B", 12.0)], targets_deg=(11.0,))
    step = picker.next_slot()
    assert step is not None and step[1].station == "A"
    picker.reject(step[1])
    step = picker.next_slot()
    assert step is not None and step[1].station == "B"


@pytest.mark.parametrize(
    "site",
    [
        _site("OBS", 12.0, elevation_m=-3000.0),
        _site("SP", 12.0, sensor="HS-1-LT/Quanterra 330 Linear Phase Composite"),
        _site("L22", 12.0, sensor="Mark Products L22/Reftek 130 Datalogger"),
    ],
)
def test_sensors_blind_to_the_band_are_never_offered(site: Site) -> None:
    assert SitePicker(0.0, 0.0, [site]).next_slot() is None


def test_a_broadband_sensor_is_kept() -> None:
    assert _site("BB", 12.0, sensor="Streckeisen STS-2 G3/Quanterra 330HR").records_long_period


# --- fetching ------------------------------------------------------------------------------


def _mseed(station: str, seconds: int) -> bytes:
    header = {
        "network": "XX",
        "station": station,
        "channel": "LHZ",
        "sampling_rate": 1.0,
        "starttime": UTCDateTime(T0.timestamp()),
    }
    data = np.random.default_rng(0).integers(-100, 100, seconds).astype(np.int32)
    buffer = io.BytesIO()
    Stream([Trace(data, header=header)]).write(buffer, format="MSEED")
    return buffer.getvalue()


def _fetcher(repo: Path, *, short: str = "", **kw: int) -> mf.Fetcher:
    lines = ["#Network|Station|..."] + [
        f"XX|{name}|00|LHZ|{latitude}|0.0|100|0|0|-90|STS-2|1|1|M/S|1|2020|"
        for name, latitude in (("A", 11.0), ("B", 13.0), ("C", 15.0), ("D", 17.0))
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if "/station/" in request.url.path:
            if request.url.host != "service.earthscope.org":
                return httpx.Response(204)
            return httpx.Response(200, text="\n".join(lines))
        if request.method == "POST":
            names = [line.split()[1] for line in request.content.decode().splitlines()]
        else:
            names = [request.url.params["station"]]
        records = [_mseed(name, 1000 if name == short else 7200) for name in names]
        return httpx.Response(200, content=b"".join(records))

    fetcher = mf.Fetcher(repo, **kw)
    fetcher.client = httpx.Client(transport=httpx.MockTransport(handler))
    return fetcher


def _spec() -> mf.StreamSpec:
    return mf.StreamSpec(
        stream_id="t",
        split="development",
        kind="background",
        latitude=0.0,
        longitude=0.0,
        start_utc=T0,
        end_utc=T0 + timedelta(hours=2),
    )


def test_a_site_that_returns_too_little_is_refused_and_recorded(tmp_path: Path) -> None:
    fetcher = _fetcher(tmp_path, short="B")
    record = fetcher.fetch_long_period(_spec())
    assert {s.station for s in record.sites} == {"A", "C", "D"}
    assert record.candidates_offered == 4
    assert record.tried_without_enough_data["XX.B"] < 0.2
    assert record.path is not None and (tmp_path / record.path).exists()
    (row,) = list(fetcher.ledger.entries())
    assert row.status is ManifestStatus.fetched
    assert row.sha256 == record.sha256


def test_nothing_is_fetched_below_the_disk_floor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    usage = type("U", (), {"free": mf.MIN_FREE_BYTES - 1})
    monkeypatch.setattr(mf.shutil, "disk_usage", lambda _: usage)
    with pytest.raises(mf.FetchLimitError, match="floor"):
        _fetcher(tmp_path).fetch_long_period(_spec())


def test_nothing_is_fetched_past_the_volume_cap(tmp_path: Path) -> None:
    fetcher = _fetcher(tmp_path, cap_bytes=1)
    fetcher.fetch_long_period(_spec())
    with pytest.raises(mf.FetchLimitError, match="cap"):
        fetcher.fetch_long_period(_spec())
