"""One solver run to one table row: when a member arrives, and what it is when it does not."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from tests.unit.models.runout_synthetic import draws

from serac.models.runout.library import LibraryError, MemberTable, Status
from serac.models.runout.member_outcome import (
    CorridorRecorder,
    MemberRun,
    front_is_moving,
    outcome,
    stack,
)
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.solver import VoellmySolver

PARAMETERS = {k: float(v[0]) for k, v in draws(1, [0]).items()}


def _run(**changes: object) -> MemberRun:
    time = np.arange(0.0, 7201.0, 60.0)
    base = MemberRun(
        first_s=np.array([[90.0, 5000.0], [100.0, np.nan], [np.nan, np.nan]]),
        peak_depth_m=np.array([1.5, 0.1]),
        peak_discharge_m3s=np.array([900.0, 2.0]),
        front_s=time,
        front_m=np.minimum(time * 2.0, 4000.0),
        last_clip_s=float("nan"),
        end_time_s=7200.0,
        emptied=False,
        max_depth_bins_m=np.array([5.0, 1.2, 0.4, 0.0]),
        arrival_bins_s=np.array([0.0, 80.0, np.nan, np.nan]),
        deposit_bins_m=np.array([1.0, 0.5, 0.0, 0.0]),
        bin_chainage_m=np.array([125.0, 375.0, 625.0, 875.0]),
        outflow_m3=0.0,
        lateral_outflow_m3=None,
        added_ground_m3=None,
        mass_error=-3e-14,
        release_entry_m=100.0,
    )
    return dataclasses.replace(base, **changes)  # type: ignore[arg-type]


def _row(run: MemberRun | None) -> MemberTable:
    return outcome(
        run,
        seed=1,
        index=0,
        parameters=PARAMETERS,
        horizon_s=7200.0,
        resolution_m=60.0,
        cfl=0.45,
        n_transects=2,
        n_bins=4,
    )


def test_a_member_whose_front_has_stopped_is_stopped_short() -> None:
    row = _row(_run())
    assert row.status.tolist() == [["arrived", "stopped_short"]]
    assert row.arrival_s[0, 0] == 100.0 and np.isnan(row.arrival_s[0, 1])
    assert row.runout_m[0] == 375.0 and not row.runout_open[0]
    assert row.mass_error[0] == 3e-14


def test_a_member_still_moving_at_the_horizon_is_censored_and_its_runout_open() -> None:
    row = _row(_run(front_m=np.arange(0.0, 7201.0, 60.0) * 0.5))
    assert row.status.tolist() == [["arrived", "censored"]]
    assert row.runout_open[0] and row.end_status[0] == "moving"
    assert row.final_advance_m[0] == 900.0 and row.cfl[0] == 0.45


def test_a_film_is_recorded_but_is_not_an_arrival() -> None:
    """2 cm reached the second transect at 5,000 s. v0 called that the arrival."""
    row = _row(_run())
    assert row.first_2cm_s[0, 1] == 5000.0
    assert row.status[0, 1] != Status.arrived


def test_a_run_that_ended_early_while_wet_has_failed_everywhere() -> None:
    for run in (None, _run(end_time_s=4000.0)):
        row = _row(run)
        assert row.failed.all() and np.isnan(row.arrival_s).all() and np.isnan(row.runout_m[0])


@pytest.mark.parametrize("name", ["deposit_bins_m", "mass_error"])
def test_a_run_whose_depths_are_not_numbers_has_failed(name: str) -> None:
    """No comparison with NaN is true, so its corridor looks empty and its front looks stopped."""
    broken = np.full(4, np.nan) if name == "deposit_bins_m" else float("nan")
    row = _row(_run(emptied=True, **{name: broken}))
    assert row.failed.all() and row.end_status[0] == "failed"
    assert np.isnan(row.arrival_bins_s).all()


def test_a_corridor_that_emptied_early_is_complete() -> None:
    row = _row(_run(end_time_s=4000.0, emptied=True, outflow_m3=5.0))
    assert not row.failed[0]
    assert row.end_status[0] == "left_corridor" and row.runout_open[0]
    assert row.final_advance_m[0] == 0.0


def test_water_that_left_sideways_did_not_pass_the_end_of_the_river() -> None:
    row = _row(_run(end_time_s=4000.0, emptied=True, lateral_outflow_m3=5.0, added_ground_m3=0.0))
    assert row.end_status[0] == "stopped" and not row.runout_open[0]
    assert (row.outflow_m3[0], row.lateral_outflow_m3[0], row.added_ground_m3[0]) == (0.0, 5.0, 0.0)
    closed = _row(_run())
    assert np.isnan(closed.lateral_outflow_m3[0]) and np.isnan(closed.added_ground_m3[0])
    assert np.isnan(_row(None).outflow_m3[0])


def test_the_members_of_one_table_share_one_bed() -> None:
    """A null beside a number would be read as a member from which nothing left sideways."""
    closed = _row(_run())
    opened = dataclasses.replace(_row(_run(lateral_outflow_m3=0.0)), index=np.array([1]))
    with pytest.raises(LibraryError, match="lateral_outflow_m3 is null for some members only"):
        stack([closed, opened])
    failed = dataclasses.replace(_row(None), index=np.array([2]))
    assert len(stack([opened, failed])) == 2


def test_the_front_has_stopped_when_it_gains_less_than_a_cell_in_half_an_hour() -> None:
    time = np.arange(0.0, 3601.0, 60.0)
    creep = 5000.0 + np.maximum(time - 1800.0, 0.0) * 59.0 / 1800.0
    assert not front_is_moving(time, creep, 60.0)
    assert front_is_moving(time, creep, 30.0)
    # a front that has drained back is not an advance
    assert not front_is_moving(time, creep[::-1], 60.0)


def test_rows_stack_in_order() -> None:
    first, second = _row(_run()), _row(None)
    second = dataclasses.replace(second, index=np.array([1]))
    both = stack([first, second])
    assert both.index.tolist() == [0, 1]
    assert both.failed.tolist() == [False, True]


def test_the_recorder_agrees_with_the_solver_on_a_real_run() -> None:
    """A slab of water on a synthetic slope: the recorder's 2 cm times are the solver's own."""
    res, rows, cols = 60.0, 3, 80
    chainage = np.tile((np.arange(cols) + 0.5) * res, (rows, 1))
    mask = np.ones((rows, cols), dtype=bool)
    outflow = np.zeros_like(mask)
    outflow[:, -1] = True
    solver = VoellmySolver(
        bed=1000.0 - 0.05 * chainage,
        domain_mask=mask,
        outflow_mask=outflow,
        erodible_depth=np.zeros_like(chainage),
        parameters=VoellmyParameters(
            release_volume_m3=1.0,
            ice_fraction=0.2,
            release_elevation_band_m=(0.0, 1.0),
            entrainment_coefficient=0.0,
            mu=0.01,
            xi_m_s2=1000.0,
        ),
        settings=SolverSettings(resolution_m=res, max_time_s=300.0, stop_kinetic_fraction=0.0),
    )
    release = np.where(chainage < 900.0, 8.0, 0.0)
    recorder = CorridorRecorder(
        chainage, mask, res * res, [1500.0, 2400.0], 120.0, release_depth_m=release, n_bins=16
    )
    deep = [(0.0, release > 0.5)]
    result = solver.run(
        release, observers=[recorder, lambda t, dt, h, u, v: deep.append((t, h > 0.5))]
    )
    for j, at in enumerate((1500.0, 2400.0)):
        slab = np.abs(chainage - at) <= 125.0
        assert recorder.first_s[0, j] == np.nanmin(result.arrival_time_s[slab])
        assert recorder.peak_depth_m[j] == result.max_depth[slab].max()
        assert recorder.first_s[0, j] <= recorder.first_s[1, j] <= recorder.first_s[2, j]
    # nothing can have moved faster than the fastest speed the solver saw
    assert recorder.first_s[1, 1] > (2400.0 - 125.0 - 900.0) / float(result.max_speed.max())
    assert 0.0 < recorder.peak_discharge_m3s[0] < 180.0 * 8.0 * float(result.max_speed.max())
    assert np.isnan(recorder.last_clip_s)
    assert recorder.front_m == sorted(recorder.front_m)

    # each bin of the corridor: the first step on which any of its cells was that deep
    first = np.full(16, np.nan)
    width = chainage.max() / 16
    owner = np.minimum(chainage // width, 15).astype(int)
    for t, where in reversed(deep):
        first[np.unique(owner[where])] = t
    np.testing.assert_array_equal(recorder.bin_first_s, first)
    assert recorder.bin_first_s[0] == 0.0 < recorder.bin_first_s[-1]


def test_a_transect_off_the_corridor_is_refused() -> None:
    chainage = np.arange(10.0)[None, :] * 60.0
    with pytest.raises(ValueError, match="no corridor cell"):
        CorridorRecorder(chainage, np.ones((1, 10), dtype=bool), 3600.0, [5000.0], 120.0)
