"""The compiled step gives the values that the reference gives, with no tolerance.

`solver.py` holds the equations and `solver_kernel.py` the same arithmetic as loops. The acceptance
tests run on the compiled step, which is the default; these tie it to the reference, so that a
change to only one of them fails here.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
import pytest

from serac.models.runout import solver_kernel
from serac.models.runout.params import SolverSettings, VoellmyParameters
from serac.models.runout.solver import F64, RunFlags, RunResult, VoellmySolver

FIELDS = ("max_depth", "max_speed", "arrival_time_s", "final_depth")
NUMBERS = (
    "steps",
    "time_s",
    "initial_volume_m3",
    "entrained_volume_m3",
    "outflow_volume_m3",
    "lateral_outflow_volume_m3",
    "final_volume_m3",
    "flags",
    "history",
)


@dataclass
class Case:
    """A made-up valley, some water in it and the settings to run it with."""

    bed: F64
    mask: Any
    outflow: Any
    depth: F64
    hu: F64
    hv: F64
    mu: float = 0.05
    erosion: float = 1e-3
    erodible: F64 | None = None  # 1.5 m everywhere
    settings: dict[str, float] = field(default_factory=dict)
    side: Any = None  # side outlets

    def solver(self, compiled: bool) -> VoellmySolver:
        return VoellmySolver(
            bed=self.bed,
            domain_mask=self.mask,
            outflow_mask=self.outflow,
            erodible_depth=np.full(self.bed.shape, 1.5) if self.erodible is None else self.erodible,
            parameters=VoellmyParameters(
                release_volume_m3=1e6,
                ice_fraction=0.4,
                release_elevation_band_m=(1.0, 2.0),
                entrainment_coefficient=self.erosion,
                mu=self.mu,
                xi_m_s2=1000.0,
                critical_shear_pa=1000.0,
            ),
            settings=SolverSettings.model_validate(
                {"resolution_m": 30.0, "max_time_s": 100.0, **self.settings}
            ),
            compiled=compiled,
            side_outlet_mask=self.side,
        )

    def run(self, compiled: bool) -> tuple[RunResult, list[tuple[F64, F64]]]:
        seen: list[tuple[F64, F64]] = []
        result = self.solver(compiled).run(
            self.depth,
            initial_hu=self.hu,
            initial_hv=self.hv,
            record_history=True,
            observers=[lambda t, dt, h, u, v: seen.append((u.copy(), v.copy()))],
        )
        return result, seen


def valley(seed: int) -> Case:
    """Rough, stepped or walled ground with holes in the domain, and patches of moving water."""
    draw = np.random.default_rng(seed)
    rows, cols = (int(n) for n in draw.integers(12, 50, 2))
    y, x = np.mgrid[:rows, :cols].astype(np.float64)
    bed = -draw.uniform(0, 20) * (x + draw.uniform(-1, 1) * y)
    bed += draw.uniform(0, 30) * np.abs(y - rows / 2 - 5 * np.sin(x / 5))
    bed += draw.uniform(0, 10) * draw.random(bed.shape)
    if seed % 3 == 0:
        bed = np.round(bed / 5.0) * 5.0
    if seed % 7 == 0:
        bed = np.where(draw.random(bed.shape) < 0.1, 30.0, 0.0)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = seed % 5 != 0
    near = np.hypot(y - rows / 2, x - cols / 3) < 8.0
    depth = np.where(near & (draw.random(bed.shape) < 0.3), draw.uniform(0, 20, bed.shape), 0.0)
    if seed % 4 == 1:
        depth *= draw.choice([1.0, 1e-3, 1e-9], bed.shape)
    return Case(
        bed=bed,
        mask=draw.random(bed.shape) > (0.1 if seed % 2 else 0.0),
        outflow=outflow,
        depth=depth,
        hu=depth * 3.0 * (seed % 2),
        hv=-depth * (seed % 3),
        mu=(0.001, 0.02, 0.2)[seed % 3],
        erosion=(0.0, 1e-3)[seed % 2],
    )


def assert_same(case: Case) -> RunResult:
    (reference, expected), (compiled, seen) = case.run(False), case.run(True)
    for name in FIELDS:
        np.testing.assert_array_equal(getattr(compiled, name), getattr(reference, name), name)
    for name in NUMBERS:
        assert getattr(compiled, name) == getattr(reference, name), name
    assert len(seen) == len(expected) == reference.steps
    for got, wanted in zip(seen, expected, strict=True):
        np.testing.assert_array_equal(got, wanted)
    return reference


@pytest.mark.parametrize("seed", range(24))
def test_the_compiled_step_gives_the_same_values(seed: int) -> None:
    result = assert_same(valley(seed))
    assert result.steps > 10


def with_side_outlets(case: Case, seed: int) -> Case:
    """`case` with a third of the cells at three sides of the grid open sideways."""
    edge = np.zeros(case.bed.shape, dtype=bool)
    edge[0] = edge[-1] = edge[:, 0] = True
    some = np.random.default_rng(1000 + seed).random(edge.shape) < 0.35
    return replace(case, side=edge & some & case.mask & ~case.outflow)


@pytest.mark.parametrize("seed", range(24))
def test_so_it_does_with_side_outlets_which_only_split_the_total(seed: int) -> None:
    """The water moves as if every outlet were in the one mask there was before, and the two
    totals add up to the one that mask gives."""
    case = with_side_outlets(valley(seed), seed)
    split = assert_same(case)
    whole = replace(case, outflow=case.outflow | case.side, side=None).run(True)[0]
    for name in FIELDS:
        np.testing.assert_array_equal(getattr(split, name), getattr(whole, name), name)
    assert (split.steps, split.flags.reasons) == (whole.steps, whole.flags.reasons)
    assert whole.lateral_outflow_volume_m3 is None
    assert split.lateral_outflow_volume_m3 is not None
    both = split.outflow_volume_m3 + split.lateral_outflow_volume_m3
    assert both == pytest.approx(whole.outflow_volume_m3, rel=1e-12)
    assert abs(split.mass_balance["relative_error"]) < 1e-12


def test_those_valleys_let_water_out_both_ways() -> None:
    """Or the test above would compare zeros."""
    runs = [with_side_outlets(valley(seed), seed).run(True)[0] for seed in range(24)]
    assert sum((r.lateral_outflow_volume_m3 or 0.0) > 0.0 for r in runs) > 10
    assert sum(r.outflow_volume_m3 > 0.0 < (r.lateral_outflow_volume_m3 or 0.0) for r in runs) > 3


@pytest.mark.parametrize("seed", [2, 5])
def test_an_empty_side_mask_is_no_side_mask(seed: int) -> None:
    case = valley(seed)
    plain, empty = case.run(True)[0], replace(case, side=np.zeros_like(case.mask)).run(True)[0]
    assert empty.lateral_outflow_volume_m3 is None
    for name in FIELDS:
        np.testing.assert_array_equal(getattr(empty, name), getattr(plain, name), name)
    for name in NUMBERS:
        assert getattr(empty, name) == getattr(plain, name), name


def test_so_it_does_where_speeds_are_capped() -> None:
    case = valley(4)
    case.settings = {"max_velocity_m_s": 5.0}
    assert assert_same(case).flags.velocity_clipped_steps > 0


def test_so_it_does_where_steps_are_too_long(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cells are then asked for more than they hold, and the limiter steps in."""
    case = valley(2)
    case.settings = {"min_dt_s": 4.0}
    limited: list[bool] = []
    total = VoellmySolver._total

    def watched(shape: Any, faces: Any, corners: Any) -> F64:
        out = total(shape, faces, corners)
        if len(limited) % 4 == 0:  # the first of the four sums of a step is what a cell gives away
            limited.append(bool((out * 4.0 / 30.0 > case.depth.max()).any()))
        else:
            limited.append(False)
        return out

    monkeypatch.setattr(VoellmySolver, "_total", staticmethod(watched))
    assert assert_same(case).flags.dt_floor_steps > 0
    assert any(limited)


def test_so_it_does_where_a_depth_comes_out_below_zero() -> None:
    """The limiter keeps `run` from getting there, so this takes one step by hand. The cells are
    walled in, because a depth below zero has no wave speed for a neighbour to use."""
    mask = np.zeros((7, 41), dtype=bool)
    mask[1::2, 1::2] = True
    depth = np.where(mask, -np.random.default_rng(1).random(mask.shape), 0.0)
    depth[3, 3] = 2.0
    zero = np.zeros(mask.shape)
    case = Case(bed=zero, mask=mask, outflow=np.zeros_like(mask), depth=depth, hu=zero, hv=zero)
    solver = case.solver(True)
    ground = solver._ground((slice(0, 7), slice(0, 41)))
    results = []
    for compiled in (False, True):
        state = depth.copy(), zero.copy(), zero.copy(), solver.erodible0.copy()
        flags = RunFlags()
        if compiled:
            records = depth.copy(), zero.copy(), zero.copy()
            work = np.empty((*mask.shape, solver_kernel.WORK_FIELDS))
            window = solver._compiled_window(ground, state, records, work)
            window.fastest(solver.s.dry_depth_m)
            solver._compiled_stage(window, False, 0.1, 0.1, flags)
        else:
            solver._stage(ground, *state, 0.1, flags)
        results.append((state, flags))
    (expected, wanted), (got, counted) = results
    assert counted == wanted
    assert counted.negative_depth_repairs == 59
    for one, other in zip(got, expected, strict=True):
        np.testing.assert_array_equal(one, other)


@pytest.mark.parametrize("bad", [-0.01, np.nan, np.inf])
def test_a_start_that_means_nothing_is_refused(bad: float) -> None:
    """NumPy would carry the NaN into every result; the compiled step could hide it."""
    case = valley(4)
    case = replace(case, erodible=np.full(case.bed.shape, 1.5))
    row, col = np.argwhere(case.mask & (case.depth > 0.0))[0]
    for name in ("depth", "erodible", "bed") if not np.isfinite(bad) else ("depth", "erodible"):
        broken = replace(case, **{name: getattr(case, name).copy()})
        getattr(broken, name)[row, col] = bad
        with pytest.raises(ValueError, match="must be finite"):
            broken.run(True)


def test_what_lies_outside_the_domain_does_not_matter() -> None:
    case = valley(5)
    assert not case.mask.all()
    erodible = np.where(case.mask, 1.5, np.nan)
    assert_same(replace(case, erodible=erodible))


def test_read_only_and_transposed_inputs_are_taken() -> None:
    case = valley(5)
    frozen = {}
    for name in ("bed", "mask", "outflow", "depth", "hu", "hv"):
        frozen[name] = np.asfortranarray(getattr(case, name))
        frozen[name].flags.writeable = False
    result = assert_same(replace(case, **frozen))
    np.testing.assert_array_equal(result.final_depth, case.run(True)[0].final_depth)


def test_an_observer_cannot_change_the_water() -> None:
    def add(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        h += 1.0

    case = valley(4)
    with pytest.raises(ValueError, match="read-only"):
        case.solver(True).run(case.depth, observers=[add])


def test_so_it_does_when_the_window_moves_and_shrinks() -> None:
    """Water that runs down a long slope and drains away: the window follows it at each refresh."""
    bed = np.add.outer(np.abs(np.arange(9) - 4.0) * 20.0, -15.0 * np.arange(200.0))
    depth = np.zeros(bed.shape)
    depth[3:6, 5:9] = 4.0
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = True
    case = Case(
        bed=bed,
        mask=np.ones(bed.shape, dtype=bool),
        outflow=outflow,
        depth=depth,
        hu=np.zeros(bed.shape),
        hv=np.zeros(bed.shape),
        settings={"max_time_s": 400.0, "window_refresh_steps": 3},
    )
    assert assert_same(case).outflow_volume_m3 > 0.0


@pytest.mark.parametrize("tread", [1, 3, 4, 7])
@pytest.mark.parametrize("bank", [6.0, 150.0])
def test_so_it_does_along_staircase_banks(tread: int, bank: float) -> None:
    """Fast water between banks that step up a row every `tread` columns, high and nearly topped."""
    row, col = np.mgrid[:24, :40]
    channel = (row - col // tread >= 2) & (row - col // tread < 5)
    bed = np.where(channel, 0.0, bank) - 1.2 * col - 1.2 * row / tread
    depth = np.where(channel & (col < 12), 8.0, 0.0)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[-1] = outflow[:, -1] = True
    case = Case(
        bed=bed,
        mask=np.ones(bed.shape, dtype=bool),
        outflow=outflow,
        depth=depth,
        hu=depth * 14.0,
        hv=depth * 14.0 / tread,
        mu=0.005,
    )
    for turned in (
        case,
        replace(
            case,
            **{
                name: getattr(case, name)[::-1].T
                for name in ("bed", "mask", "outflow", "depth", "hu")
            },
            hv=-case.hv[::-1].T,
        ),
    ):
        assert assert_same(turned).steps > 10


def test_the_compiled_step_is_the_default() -> None:
    case = valley(1)
    solver = VoellmySolver(
        bed=case.bed,
        domain_mask=case.mask,
        outflow_mask=case.outflow,
        erodible_depth=np.zeros(case.bed.shape),
        parameters=VoellmyParameters(
            release_volume_m3=1e6,
            ice_fraction=0.4,
            release_elevation_band_m=(1.0, 2.0),
            entrainment_coefficient=0.0,
            mu=0.05,
            xi_m_s2=1000.0,
            critical_shear_pa=0.0,
        ),
        settings=SolverSettings(resolution_m=30.0),
    )
    assert solver.compiled


def test_it_compiles_once_for_every_layout_and_works_without_a_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window over the whole grid is contiguous in memory and must not need a second build."""
    assert len(solver_kernel.advance.signatures) == 1  # type: ignore[attr-defined]
    real = solver_kernel.numba.njit

    def nowhere_to_write(*args: Any, **options: Any) -> Any:
        if options.pop("cache", False):
            raise RuntimeError("cannot cache function: no locator available")
        return real(*args, **options)

    monkeypatch.setattr(solver_kernel.numba, "njit", nowhere_to_write)
    twice = solver_kernel._compiled(lambda x: 2.0 * x)
    assert twice(2.0) == 4.0
