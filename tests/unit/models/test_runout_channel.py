"""The model along a valley line (`serac.models.runout.channel`), on made-up ground.

The bounds are what the scheme gives with some room, and not the limits of
`reports/runout/CHANNEL_MODEL_PLAN.md`. Those are judged in `reports/runout/channel_model.json`, and
two of its exact cases miss them: the front of a dam break over dry ground in a V and in a parabola.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import runout_channel_model as cases

from serac.models.runout.channel import (
    Channel,
    cut_sections,
    drain_path,
    evenly,
    run_channel,
    valley_line,
)

V = (np.array([-300.0, 0.0, 300.0]), np.array([90.0, 0.0, 90.0]))


def v_channel(bed: np.ndarray, dx: float = 10.0) -> Channel:
    return Channel.build(dx, bed, V[0], np.tile(V[1], (len(bed), 1)))


def test_water_at_rest_stays_at_rest_whatever_the_sections() -> None:
    found = cases.at_rest()
    assert found["fastest_m_s"] < 1e-9
    assert found["depth_moved_m"] < 1e-9


@pytest.mark.parametrize("cells", [100, 300])
def test_no_mass_is_lost_or_made(cells: int) -> None:
    """In the short valley much of the water leaves at the end; in the long one none does."""
    x = (np.arange(cells) + 0.5) * 10.0
    bed = -0.05 * x + 3.0 * np.sin(x / 40.0)
    result = run_channel(v_channel(bed), np.where(x < 400.0, 20.0, 0.0), mu=0.02, xi=800, t_end=60)
    assert result.mass_error < 1e-12
    assert (result.left_m3 > 0.1 * result.start_m3) == (cells == 100)
    assert (result.depth_m >= 0.0).all()


@pytest.mark.parametrize(
    ("shape", "below", "bound"),
    [
        ("rectangle", 0.0, 0.02),
        ("rectangle", 2.0, 0.005),
        ("V", 0.0, 0.20),
        ("parabola", 0.0, 0.11),
    ],
)
def test_a_dam_break_comes_nearer_to_the_exact_one_in_finer_cells(
    shape: str, below: float, bound: float
) -> None:
    coarse, middle, fine = (abs(cases.dam_break(shape, dx, below)["error"]) for dx in (20, 10, 5))
    assert middle < bound
    assert coarse > middle > fine


@pytest.mark.parametrize("shape", ["rectangle", "V", "trough", "parabola"])
@pytest.mark.parametrize("sides", [True, False])
def test_uniform_flow_runs_at_the_speed_of_the_friction_law(shape: str, sides: bool) -> None:
    found = cases.uniform_flow(shape, sides)
    assert abs(found["error"]) < 0.002
    assert abs(found["depth_error"]) < 1e-9


def test_steady_flow_through_a_narrowing_keeps_its_energy() -> None:
    found = cases.narrowing()
    assert found["narrowest_depth_m"] < 9.5
    assert found["error"] < 0.005


def test_a_flow_held_by_friction_stays() -> None:
    x = (np.arange(200) + 0.5) * 10.0
    result = run_channel(v_channel(-0.02 * x), np.full(200, 5.0), mu=0.03, xi=800.0, t_end=20.0)
    assert np.abs(result.speed_m_s[60:140]).max() == 0.0


def test_the_tables_hold_the_exact_integrals() -> None:
    channel = v_channel(np.zeros(3))
    c = 1.0 / math.sqrt(1.0 + 0.3**2)
    for h in (0.004, 0.5, 7.0, 60.0):
        area = channel.of_depth(cases.AREA, np.full(3, h))
        conveyance = channel.of_depth(cases.CONVEYANCE, np.full(3, h))
        assert area == pytest.approx(h**2 / 0.3, rel=1e-9)
        assert conveyance == pytest.approx(0.8 * math.sqrt(c) * h**2.5 / 0.3, rel=1e-9)


@pytest.mark.parametrize("wrong", ["gap", "shape", "lifted", "order"])
def test_sections_that_do_not_fit_are_refused(wrong: str) -> None:
    bed, y, z = np.zeros(4), V[0].copy(), np.tile(V[1], (4, 1))
    if wrong == "gap":
        z[1, 1] = math.nan
    elif wrong == "shape":
        z = z[:3]
    elif wrong == "lifted":
        z = z + 1.0
    else:
        y = y[::-1]
    with pytest.raises(ValueError, match=r"gaps|fit|lowest"):
        Channel.build(10.0, bed, y, z)


def crossing_v(angle: float, dx: float = 30.0) -> tuple[np.ndarray, np.ndarray]:
    """A V with sides 0.5 on 5 %, through (315, 315) at an angle to the grid; and its length."""
    a = math.radians(angle)
    x, y = np.meshgrid((np.arange(80) + 0.5) * dx, (np.arange(80) + 0.5) * dx)
    along = (x - 315.0) * math.cos(a) + (y - 315.0) * math.sin(a)
    across = (y - 315.0) * math.cos(a) - (x - 315.0) * math.sin(a)
    return -0.05 * along + 0.5 * np.abs(across), along


@pytest.mark.parametrize("angle", [0.0, 20.0, 45.0])
def test_a_valley_is_found_again_on_a_coarse_grid(angle: float) -> None:
    ground, along = crossing_v(angle)
    a = math.radians(angle)
    end = (int((315 + 1500 * math.sin(a)) / 30), int((315 + 1500 * math.cos(a)) / 30))
    line = valley_line(ground, 30.0, (10, 10), end)
    cut = cut_sections(ground, 30.0, line, half_m=240.0)
    assert (np.diff(cut.bed) <= 0.0).all()
    assert cut.along[-1] == pytest.approx(along[end], rel=0.06)
    assert cut.z[5:-5][:, np.abs(cut.y) == 120.0] == pytest.approx(60.0, abs=15.0)
    assert np.polyfit(cut.along, cut.bed, 1)[0] == pytest.approx(-0.05, rel=0.1)


def test_the_way_down_leads_through_the_lowest_lip_of_a_hollow() -> None:
    ground = np.full((5, 7), 9.0)
    ground[2] = [6.0, 5.0, 1.0, 1.0, 4.0, 3.0, 0.0]
    path = drain_path(ground, (2, 0), (2, 6))
    assert (path[:, 0] == 2).all()
    with pytest.raises(ValueError, match="no way"):
        drain_path(np.where(np.arange(7) == 3, math.nan, ground), (2, 0), (2, 6))


def test_levelling_the_bed_takes_real_pools_away() -> None:
    """A stated fault of the step from a grid: it cannot tell a pool from a false pit."""
    ground, _ = crossing_v(0.0)
    ground = ground - 12.0 * np.exp(-(((np.arange(80) - 40.0) / 4.0) ** 2))
    line = evenly(np.array([[315.0, 315.0], [2000.0, 315.0]]), 30.0)
    cut = cut_sections(ground, 30.0, line, half_m=240.0)
    assert np.diff(cut.bed_as_read).max() > 0.5
    assert np.diff(cut.bed).max() <= 0.0


def test_flow_over_high_drops_arrives_when_the_independent_scheme_says() -> None:
    """583.9 s in the scheme of `runout_independent_1d.py` at 3.75 m cells."""
    found = cases.flat_flight("60 m every 600 m", "channel", 10.0)
    assert found["arrival_s"] == pytest.approx(583.9, rel=0.05)


@pytest.mark.parametrize("angle", [0.0, 11.0])
def test_a_wide_level_floor_keeps_its_width(angle: float) -> None:
    """Any point of a level floor can be the lowest, so sections must not be centred on it."""
    grid = cases.make_grid("S4 trough 200 m", angle, 30.0, True)
    true = cases.true_line("S4 trough 200 m", angle)[100:5901]
    cut = cut_sections(grid.bed, 30.0, evenly(true - np.array([grid.x0, grid.y0]), 30.0))
    channel = cut.channel(10.0)
    area = channel.of_depth(cases.AREA, np.full(len(channel.bed), 12.0))
    assert np.median(area) == pytest.approx(200.0 * 12.0 + 12.0**2 / 3.0, rel=0.25)
