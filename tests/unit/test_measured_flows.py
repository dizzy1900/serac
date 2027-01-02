"""The parts of `scripts/measured_flows_run.py` and `measured_flows_fetch.py` that can be wrong
without anybody seeing it: where a station lies, how much the release holds, when a flow counts
as arrived, and how the published files are read.

The tables under `data/fixtures/measured_flows/` are real measurements (Vosoughi et al. 2021,
CC BY 4.0; Iverson and Logan 2017, public domain). The mesh and the sensor table that the tests
build are made up here (`provenance: synthetic`) and describe no real ground or flow.
"""

from __future__ import annotations

import importlib.util
import io
import math
import struct
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest


def _script(repo_root: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, repo_root / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def run(repo_root: Path) -> ModuleType:
    return _script(repo_root, "measured_flows_run")


@pytest.fixture(scope="module")
def fetch(repo_root: Path) -> ModuleType:
    return _script(repo_root, "measured_flows_fetch")


def test_arrival_needs_the_flow_to_stay(run: ModuleType) -> None:
    t = np.arange(0.0, 1.0, 0.01)
    thick = np.zeros_like(t)
    thick[10:12] = 0.05  # a splash of 0.02 s
    thick[40:] = 0.05
    assert run.first_lasting(t, thick, 0.02, 0.05) == pytest.approx(0.40)
    assert run.first_lasting(t, np.zeros_like(t), 0.02, 0.05) is None


def test_a_reading_that_lasts_exactly_as_long_as_asked_is_not_lost_to_rounding(
    run: ModuleType,
) -> None:
    """On 16 June the flow at 65.4 m stays thick for six readings of a hundredth of a second."""
    t = np.round(np.arange(8.445, 8.60, 0.01), 4)
    thick = np.where((t > 8.48) & (t < 8.54), 0.03, 0.0)
    assert run.first_lasting(t, thick, 0.02, 0.05) == pytest.approx(8.485)
    assert run.flume_measured()["2016_06_16"]["arrival_by_the_rule_of_the_plan_s"][2] == (
        pytest.approx(8.485, abs=0.005)
    )


@pytest.mark.parametrize("reading", ["map", "slope"])
def test_stations_lie_where_the_reading_puts_them(run: ModuleType, reading: str) -> None:
    profile = run.flume_profile(0.25, reading)
    steep = math.radians(31.0)
    along = 1.0 if reading == "slope" else math.cos(steep)
    assert profile["station_x"][1] == pytest.approx(31.7 * along, abs=1e-3)
    assert profile["station_x"][2] == pytest.approx(65.4 * along, abs=1e-3)
    x, z = profile["x"], profile["z"]
    fall = np.interp(0.0, x, z) - np.interp(78.0 * along, x, z)
    per_metre_of_bed = math.tan(steep) if reading == "slope" else math.sin(steep)
    assert fall == pytest.approx(78.0 * per_metre_of_bed, rel=1e-3)
    # beyond the arc the pad falls at 3 degrees
    last = np.diff(z)[-1] / np.diff(x)[-1]
    assert last == pytest.approx(-math.tan(math.radians(3.0)), rel=1e-2)


@pytest.mark.parametrize("reading", ["map", "slope"])
@pytest.mark.parametrize("volume", [8.0, 10.0])
def test_the_release_holds_its_volume_behind_the_gate(
    run: ModuleType, reading: str, volume: float
) -> None:
    profile = run.flume_profile(0.125, reading)
    depth = run.flume_release(profile, 0.125, volume, reading)
    assert depth.sum() * 0.125 * run.CHANNEL_M == pytest.approx(volume)
    assert (depth[profile["x"] > 0.0] == 0.0).all()
    assert depth.max() < 2.6


def test_a_selafin_file_is_read_with_its_bed(run: ModuleType, tmp_path: Path) -> None:
    def record(data: bytes) -> bytes:
        return struct.pack(">i", len(data)) + data + struct.pack(">i", len(data))

    x = np.array([0.0, 10.0, 10.0, 0.0], dtype=">f4")
    y = np.array([0.0, 0.0, 10.0, 10.0], dtype=">f4")
    bed = np.array([1.0, 2.0, 3.0, 4.0], dtype=">f4")
    triangles = np.array([[1, 2, 3], [1, 3, 4]], dtype=">i4")
    body = record(b"made up".ljust(80))
    body += record(struct.pack(">2i", 2, 0))
    body += record(b"WATER DEPTH     M".ljust(32)) + record(b"BOTTOM          M".ljust(32))
    body += record(struct.pack(">10i", 1, 0, 0, 0, 0, 0, 0, 0, 0, 0))
    body += record(struct.pack(">4i", 2, 4, 3, 1))
    body += record(triangles.tobytes()) + record(np.zeros(4, dtype=">i4").tobytes())
    body += record(x.tobytes()) + record(y.tobytes())
    body += record(struct.pack(">f", 0.0))
    body += record(np.zeros(4, dtype=">f4").tobytes()) + record(bed.tobytes())
    path = tmp_path / "made_up.slf"
    path.write_bytes(body)
    got_x, got_y, got_bed, got_triangles = run.read_selafin(path)
    assert got_bed.tolist() == [1.0, 2.0, 3.0, 4.0]
    assert got_x.tolist() == [0.0, 10.0, 10.0, 0.0] and got_y[2] == 10.0
    assert got_triangles.tolist() == [[0, 1, 2], [0, 2, 3]]


def test_turning_keeps_distances(run: ModuleType) -> None:
    x, y = run.turned(np.array([3.0, 0.0]), np.array([0.0, 4.0]), 30.0, (1.0, 1.0))
    assert math.hypot(x[0] - x[1], y[0] - y[1]) == pytest.approx(5.0)


def test_a_sensor_table_is_reduced_without_inventing_values(fetch: ModuleType) -> None:
    header = (
        "Time(s),GateStatus(v),GateAngle(\xb0),PPa_-2.9m(kPa),"
        "Thickness_2.5m(m),Thickness_80m(m),\r\n"
    )
    rows = "".join(f"{-0.005 + 0.001 * i:.3f},0,{i},9,,{0.1 * i:.1f},stamp\r\n" for i in range(25))
    out = io.StringIO()
    written = fetch.reduce_flume_table(io.StringIO(header + rows), out)
    lines = out.getvalue().splitlines()
    assert written == 2
    assert lines[0] == "Time(s),GateAngle(deg),Thickness_2.5m(m),Thickness_80m(m)"
    # means of ten rows; the sensor that gave nothing stays empty
    assert lines[1] == "-0.0005,4.50,,0.4500"
    assert lines[2] == "0.0095,14.50,,1.4500"


def test_the_laboratory_tables_are_the_published_ones(run: ModuleType) -> None:
    measured = run.lab_measured()
    assert measured["front_speed_m_s"] == [2.36, 2.48, 2.28, 2.17]
    assert len(measured["places_m"]) == 20 and len(measured["times_s"]) == 15
    assert measured["places_m"][7] == pytest.approx(1.52)  # the gate
    assert measured["levels_m"][0][0] == pytest.approx(0.30)
    assert measured["levels_m"][-1][:9] == [0.0] * 9


def test_the_flume_tables_give_an_arrival_where_a_flow_came(run: ModuleType) -> None:
    days = run.flume_measured()
    assert list(days) == list(run.FLUME_DAYS)
    assert days["2016_06_14"]["arrival_s"][0] is None  # no sensor at 2.5 m that day
    for day in days.values():
        on_the_slope = day["arrival_s"][1:4]
        assert all(a is not None for a in on_the_slope)
        assert on_the_slope == sorted(on_the_slope)
        assert 0.0 < day["gate_open_s"] < 3.0
        # the rule of the plan can only be later than the first reading above 2 cm
        for first, lasting in zip(
            day["arrival_s"], day["arrival_by_the_rule_of_the_plan_s"], strict=True
        ):
            assert first is None or lasting is None or lasting >= first
    # three of the four flows of 8 cubic metres never reached the station on the pad
    assert [days[d]["arrival_s"][4] is None for d in days] == [
        False,
        True,
        True,
        True,
        False,
        False,
    ]


def test_the_channel_can_end_where_the_deposit_maps_show_it(run: ModuleType) -> None:
    as_planned = run.flume_profile(0.25, "slope")
    as_mapped = run.flume_profile(0.25, "slope", even_m=75.5)
    assert as_planned["end_x"] == pytest.approx(85.0)
    assert as_mapped["end_x"] == pytest.approx(82.5)
    assert as_mapped["station_x"] == pytest.approx(as_planned["station_x"])


def test_the_scale_of_a_dam_break_does_not_matter(run: ModuleType) -> None:
    small = run.lab_run(0.04, 1000.0)
    large = run.lab_run(0.04, 1000.0, scale=100.0)
    assert small["front_speed_m_s_above_2mm"] == pytest.approx(
        large["front_speed_m_s_above_2mm"], rel=1e-6
    )
    assert abs(small["mass_error_relative"]) < 1e-9


def test_the_pages_are_what_the_records_give(repo_root: Path) -> None:
    tables = _script(repo_root, "measured_flows_tables")
    assert tables.main(["--check"]) == 0
