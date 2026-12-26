"""The correction methods, on delay tables whose answer is known. All tables are synthetic."""

from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np
import pytest

from serac.models.lfh.paths.correct import (
    FITTED,
    Delay,
    apply_delay,
    fit,
    great_circle,
    median_polish,
    read_gdm52,
    relative_delays,
    sector_of,
    theil_sen,
)

STATIONS = {
    "NK.KKN": ("near", 3.0),
    "IN.SHL": ("southeast", 6.0),
    "MM.NGU": ("southeast", 11.0),
    "TM.MHIT": ("southeast", 14.5),
    "II.NIL": ("northwest", 12.0),
    "TJ.MANEM": ("northwest", 15.0),
}
PERIODS = (25.0, 50.0, 100.0)


def _table(rate: dict[str, float], *, origin_error: bool = True) -> list[Delay]:
    """Delays growing at `rate[sector]` s/deg, twice as fast at 25 s, with origin-time errors."""
    rng = np.random.default_rng(1)
    out = []
    for e in range(6):
        origin = float(rng.normal(0.0, 5.0)) if origin_error else 0.0
        for station, (sector, base) in STATIONS.items():
            distance = base + float(rng.uniform(-2.0, 2.0))
            for wave, factor in (("rayleigh", 1.0), ("love", 1.5)):
                slow = rate[sector] * factor * distance
                out.append(
                    Delay(
                        f"e{e}", f"r{e % 3}", station, sector, wave, distance, 0.0, slow + origin,
                        narrow={p: slow * 50.0 / p + origin for p in PERIODS},
                    )
                )  # fmt: skip
    return out


SAME = dict.fromkeys(("near", "northwest", "southeast"), 2.0)
SPLIT = {"near": 2.0, "northwest": 1.0, "southeast": 3.0}


def test_uniform_slope_ignores_origin_time() -> None:
    found = fit("uniform_slowness", _table(SAME))
    assert found.broadband("X", "southeast", "rayleigh", 10.0) == pytest.approx(20.0)
    assert found.broadband("X", "southeast", "love", 10.0) == pytest.approx(30.0)


def test_sector_slopes_are_separate_and_fall_back_to_the_uniform_one() -> None:
    found = fit("sector_slowness", _table(SPLIT))
    assert found.broadband("X", "northwest", "rayleigh", 10.0) == pytest.approx(10.0)
    assert found.broadband("X", "southeast", "rayleigh", 10.0) == pytest.approx(30.0)
    # One station in the near sector gives no slope there.
    assert found.parameters["rayleigh/near"] is None
    uniform = found.parameters["rayleigh/all"]
    assert uniform is not None
    assert found.broadband("X", "near", "rayleigh", 10.0) == pytest.approx(10.0 * uniform)


def test_phase_velocity_keeps_the_period_dependence() -> None:
    found = fit("regional_phase_velocity", _table(SAME), PERIODS)
    periods, delays = found.at("X", "southeast", "rayleigh", 10.0)
    np.testing.assert_allclose(periods, PERIODS)
    np.testing.assert_allclose(delays, [40.0, 20.0, 10.0])


def test_station_delay_needs_three_events_then_shares_the_zero() -> None:
    rows = [d for d in _table(SAME) if d.station != "TJ.MANEM" or d.event_id in ("e0", "e1")]
    found = fit("station_delay", rows)
    assert "TJ.MANEM/rayleigh" not in found.parameters
    gap = found.broadband("TJ.MANEM", "northwest", "rayleigh", 15.0) - found.broadband(
        "MM.NGU", "southeast", "rayleigh", 11.0
    )
    assert gap == pytest.approx(8.0, abs=3.0)


def test_auxiliary_stations_enter_only_when_asked() -> None:
    rows = _table(SAME)
    odd = [
        Delay(f"x{e}", "r0", f"A.{i}", "other", "rayleigh", 5.0 + i, 0.0, 9.0 * i, primary=False)
        for e in range(9)
        for i in range(6)
    ]
    plain = fit("uniform_slowness", [*rows, *odd]).parameters["rayleigh/all"]
    more = fit("uniform_slowness+aux", [*rows, *odd]).parameters["rayleigh/all"]
    assert plain == pytest.approx(2.0)
    assert more is not None and more != pytest.approx(2.0)


@pytest.mark.parametrize("method", FITTED)
def test_nothing_to_learn_from_means_no_correction(method: str) -> None:
    assert fit(method, [], PERIODS).broadband("X", "near", "love", 10.0) == 0.0


def test_median_polish_recovers_an_additive_table_with_holes() -> None:
    events, stations = {"a": 5.0, "b": -3.0, "c": 1.0}, {"p": -2.0, "q": 0.0, "r": 4.0}
    table = {(e, s): v + w for e, v in events.items() for s, w in stations.items()}
    del table[("b", "r")]
    got_events, got_stations, residual = median_polish(table)
    assert got_events == pytest.approx(events)
    assert got_stations == pytest.approx(stations)
    assert max(abs(v) for v in residual.values()) < 1e-9


def test_relative_delays_leave_out_events_with_too_few_stations() -> None:
    rows = [d for d in _table(SPLIT) if d.event_id != "e0" or d.station in ("IN.SHL", "II.NIL")]
    found = relative_delays(rows)
    assert {event for event, _, _ in found} == {"e1", "e2", "e3", "e4", "e5"}
    # Separately, each wave type is centred; jointly, Love stays later than Rayleigh.
    joint = relative_delays(rows, joint=True)

    def gap(table: dict[tuple[str, str, str], float]) -> float:
        love = np.median([v for (_, _, w), v in table.items() if w == "love"])
        return float(love - np.median([v for (_, _, w), v in table.items() if w == "rayleigh"]))

    assert abs(gap(found)) < 3.0 < gap(joint)


def test_theil_sen_needs_two_distances() -> None:
    assert theil_sen([1.0, 1.0], [2.0, 5.0]) is None
    assert theil_sen([1.0, 2.0, 3.0, 4.0], [1.0, 2.0, 3.0, 90.0]) == pytest.approx(1.0, abs=30.0)


def test_apply_delay_shifts_and_disperses() -> None:
    t = np.arange(2000.0)
    short, long = np.sin(2 * np.pi * t / 25.0), np.sin(2 * np.pi * t / 100.0)
    window = slice(600, 1400)
    moved = apply_delay(short + long, 1.0, np.array([1.0]), np.array([7.0]))
    want = np.sin(2 * np.pi * (t - 7.0) / 25.0) + np.sin(2 * np.pi * (t - 7.0) / 100.0)
    np.testing.assert_allclose(moved[window], want[window], atol=0.02)
    spread = apply_delay(short + long, 1.0, np.array([25.0, 100.0]), np.array([10.0, 2.0]))
    want = np.sin(2 * np.pi * (t - 10.0) / 25.0) + np.sin(2 * np.pi * (t - 2.0) / 100.0)
    np.testing.assert_allclose(spread[window], want[window], atol=0.05)


def test_sectors_hold_the_stations_the_protocol_lists() -> None:
    assert sector_of(0.51, 204.0) == "near"
    assert sector_of(11.8, 300.06) == "northwest"
    assert sector_of(14.66, 343.19) == "northwest"
    assert sector_of(6.27, 113.99) == "southeast"
    assert sector_of(11.06, 127.41) == "southeast"
    assert sector_of(9.0, 45.0) == "other"


def test_gdm52_reader_and_path_mean(tmp_path: Path) -> None:
    """A made-up map: 1 % fast in the northern hemisphere, 1 % slow in the southern."""
    lines = ["#WHAT: PHASE VELOCITY, PERCENT", "#PVEL0: 4.00000"]
    lines += [
        f"{la - 89.5:9.3f} {lo - 179.5:9.3f} 1.000 {1.0 if la >= 90 else -1.0:.5E}"
        for la in range(180)
        for lo in range(360)
    ]
    blob = gzip.compress("\n".join(lines).encode("ascii"))
    for name in ("R050_1", "L050_0"):
        (tmp_path / f"{name}_GDM52.pix.gz").write_bytes(blob)
    maps = read_gdm52(tmp_path, (50.0,))
    north = maps.path_slowness("rayleigh", 50.0, (10.0, 80.0), (20.0, 95.0))
    assert north == pytest.approx(1 / 4.04)
    across = maps.path_slowness("love", 50.0, (-10.0, 80.0), (10.0, 80.0))
    assert across == pytest.approx(0.5 / 4.04 + 0.5 / 3.96)
    lat, lon = great_circle((0.0, 170.0), (0.0, -170.0), 4)
    np.testing.assert_allclose(lat, 0.0, atol=1e-9)
    np.testing.assert_allclose(np.abs(lon), [172.5, 177.5, 177.5, 172.5])
