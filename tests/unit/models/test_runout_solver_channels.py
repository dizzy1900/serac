"""Confined-channel verification of `serac-swe-voellmy`: banks, walls, gorges, conservation.

The original verification cases (`test_runout_solver.py`) are all open sheets or lakes at rest, and
v0.2.0 passed every one while losing most of its speed in any channel with dry banks. The cases
here put a flow *beside* something it cannot enter, which is the corridor's normal situation.

Expected values are derived from the governing equations in the solver docstring, not from the
solver, and were fixed (with their tolerances) before the corrected scheme was written. `Vnn` is
the case number in that specification. Only the coefficient of the O(dx/W) staircase allowance in
V05 is empirical, and it says so.

A case the scheme does not meet is a **strict** xfail carrying the measured number: it is an
unmet criterion on record, not a loosened tolerance, and it turns the suite red if it ever starts
passing without anyone noticing.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

from serac.models.runout.params import GRAVITY, SolverSettings, VoellmyParameters
from serac.models.runout.solver import (
    RunResult,
    VoellmySolver,
    _reconstructed_depths,
    _rusanov_flux,
    ritter_solution,
    terminal_velocity,
)

SLOPE = 0.03
DEPTH = 8.0
MU = 0.005
XI = 1000.0
THETA = math.atan(SLOPE)
U_T = terminal_velocity(DEPTH, THETA, MU, XI)
"""14.139 m/s: the Voellmy terminal speed of the reference channel."""
TAU = U_T / (GRAVITY * (math.sin(THETA) - MU * math.cos(THETA)))
"""57.7 s: `U(t) = U_T tanh(t / TAU)` from rest."""

FRICTIONLESS = {"mu": 1e-9, "xi": 1e12}
WIDTHS = (1, 2, 4, 10)

Probe = Callable[[float, float, np.ndarray, np.ndarray, np.ndarray], Any]


def march(
    bed: np.ndarray,
    h0: np.ndarray,
    *,
    t_end: float,
    dx: float = 60.0,
    mask: np.ndarray | None = None,
    outflow: np.ndarray | None = None,
    hu: np.ndarray | None = None,
    hv: np.ndarray | None = None,
    mu: float = MU,
    xi: float = XI,
    cfl: float = 0.45,
    dry: float = 0.02,
    probe: Probe | None = None,
) -> tuple[RunResult, np.ndarray, np.ndarray, list[Any]]:
    """Run to `t_end` with every stopping criterion off; return the result, final u, v, probes."""
    shape = bed.shape
    solver = VoellmySolver(
        bed=bed,
        domain_mask=np.ones(shape, dtype=bool) if mask is None else mask,
        outflow_mask=np.zeros(shape, dtype=bool) if outflow is None else outflow,
        erodible_depth=np.zeros(shape),
        parameters=VoellmyParameters(
            release_volume_m3=1.0e7,
            ice_fraction=0.4,
            release_elevation_band_m=(4000.0, 4500.0),
            entrainment_coefficient=0.0,
            mu=mu,
            xi_m_s2=xi,
            critical_shear_pa=0.0,
        ),
        settings=SolverSettings(
            resolution_m=dx,
            cfl=cfl,
            max_time_s=t_end,
            dry_depth_m=dry,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )
    last: dict[str, np.ndarray] = {}
    probes: list[Any] = []

    def observe(t: float, dt: float, h: np.ndarray, u: np.ndarray, v: np.ndarray) -> None:
        last["u"], last["v"] = u, v
        if probe is not None:
            probes.append(probe(t, dt, h, u, v))

    result = solver.run(h0, initial_hu=hu, initial_hv=hv, observers=[observe])
    return result, last["u"], last["v"], probes


# -- straight channels ------------------------------------------------------------------------


def channel_speed(
    cells: int,
    kind: str,
    *,
    dx: float = 60.0,
    bank: float = 150.0,
    film: float = 0.0,
    t_end: float = 200.0,
) -> float:
    """Depth-weighted section-mean speed over `U_T` at 0.72 L, from rest, 3.5 TAU later.

    `kind` is `wall` (cells outside the channel are masked) or `open` (they are dry ground in the
    domain). Both raise the outside bed by `bank`. The sample point sits below the reach of the
    upstream rarefaction and the flow is supercritical, so neither end has touched it.
    """
    length = 9000.0
    nx = int(length / dx)
    x = (np.arange(nx) + 0.5) * dx
    channel = np.zeros((cells + 4, nx), dtype=bool)
    channel[2 : 2 + cells] = True
    bed = np.where(channel, 0.0, bank) + ((length - x) * SLOPE)[None, :]
    outflow = np.zeros_like(channel)
    if kind == "wall":
        outflow[:, -1] = channel[:, -1]
        h0 = np.where(channel, DEPTH, 0.0)
        mask = channel
    else:
        outflow[:, -1] = True
        h0 = np.where(channel, DEPTH, film)
        mask = None
    result, u, _, _ = march(bed, h0, dx=dx, t_end=t_end, mask=mask, outflow=outflow)
    section = (slice(2, 2 + cells), int(0.72 * nx))
    h = result.final_depth[section]
    return float((h * u[section]).sum() / h.sum() / U_T)


@pytest.mark.parametrize("cells", WIDTHS)
def test_v01_walled_channel_reaches_the_terminal_speed(cells: int) -> None:
    """Uniform flow between free-slip walls has no width dependence."""
    assert channel_speed(cells, "wall", bank=0.0) == pytest.approx(1.0, abs=0.05)


@pytest.mark.parametrize("cells", WIDTHS)
def test_v02_channel_between_dry_banks_reaches_the_terminal_speed(cells: int) -> None:
    """A dry bank above the total head (18 m) is a wall: same speed, whatever the width."""
    speed = channel_speed(cells, "open")
    assert speed == pytest.approx(1.0, abs=0.05)
    assert speed == pytest.approx(channel_speed(cells, "wall", bank=0.0), abs=0.02)


def test_v03_spin_up_follows_the_analytic_tanh() -> None:
    """`dU/dt = G (1 - (U/U_T)^2)`: the history, not just the end point it relaxes to."""
    nx, dx = 150, 60.0
    bed = np.repeat((((nx - np.arange(nx)) - 0.5) * dx * SLOPE)[None, :], 3, axis=0)
    _, _, _, trace = march(
        bed,
        np.full((3, nx), DEPTH),
        t_end=3.2 * TAU,
        probe=lambda t, dt, h, u, v: (t, float(u[1, 108])),
    )
    for multiple in (0.5, 1.0, 2.0, 3.0):
        t, speed = next(row for row in trace if row[0] >= multiple * TAU)
        assert speed == pytest.approx(U_T * math.tanh(t / TAU), rel=0.04), f"t = {multiple} tau"


@pytest.mark.parametrize("kind", ["wall", "open"])
def test_v04_terminal_speed_converges_at_fixed_channel_width(kind: str) -> None:
    """240 m wide at 120, 60, 30 m cells: the error is time-step truncation, so it halves."""
    bank = 0.0 if kind == "wall" else 150.0
    errors = [1.0 - channel_speed(int(240 / dx), kind, dx=dx, bank=bank) for dx in (120, 60, 30)]
    for coarse, fine in itertools.pairwise(errors):
        assert coarse / fine > 1.5, errors
    assert errors[-1] < 0.03, errors


def test_v06_bank_height_does_not_matter_once_it_is_above_the_head() -> None:
    speeds = [channel_speed(4, "open", bank=bank) for bank in (20.0, 50.0, 150.0)]
    assert np.ptp(speeds) < 1e-3, speeds


def test_v07_a_sub_threshold_film_on_the_banks_changes_nothing() -> None:
    """The bank rule must turn on whether mass can cross, not on whether `h == 0`."""
    clean, filmed = (channel_speed(4, "open", film=film) for film in (0.0, 0.01))
    assert filmed == pytest.approx(clean, abs=0.02)


def _masked_bed_run(outside: Callable[[np.ndarray], np.ndarray]) -> tuple[np.ndarray, ...]:
    nx, cells = 80, 2
    x = (np.arange(nx) + 0.5) * 60.0
    plane = np.repeat(((nx * 60.0 - x) * SLOPE)[None, :], cells + 4, axis=0)
    mask = np.zeros(plane.shape, dtype=bool)
    mask[2 : 2 + cells] = True
    outflow = np.zeros_like(mask)
    outflow[:, -1] = mask[:, -1]
    h0 = np.where(mask, DEPTH, 0.0)
    h0[:, nx // 2 :] = 0.0
    bed = np.where(mask, plane, outside(plane))
    result, u, v, _ = march(bed, h0, t_end=60.0, mask=mask, outflow=outflow)
    return result.final_depth, u, v


@pytest.mark.parametrize("outside", ["+150", "-150", "random"])
def test_v08_the_bed_outside_the_mask_cannot_enter_the_solution(outside: str) -> None:
    """Bit for bit. v0.2.0 read cos(theta) straight across the wall and lost sqrt(cos) of speed."""
    rng = np.random.default_rng(0)
    raise_by: dict[str, Callable[[np.ndarray], np.ndarray]] = {
        "+150": lambda bed: bed + 150.0,
        "-150": lambda bed: bed - 150.0,
        "random": lambda bed: bed + rng.uniform(-200.0, 200.0, bed.shape),
    }
    for got, reference in zip(
        _masked_bed_run(raise_by[outside]), _masked_bed_run(lambda bed: bed), strict=True
    ):
        assert np.array_equal(got, reference)


def test_v09_a_genuinely_steep_slope_keeps_its_cos_theta() -> None:
    """30 degrees. Guards against 'fixing' V08 by dropping cos(theta): that errs by +7%."""
    theta, dx, nx = math.radians(30.0), 20.0, 120
    depth, mu, xi = 2.0, 0.2, 800.0
    expected = terminal_velocity(depth, theta, mu, xi)
    x = (np.arange(nx) + 0.5) * dx
    bed = np.repeat(((nx * dx - x) * math.tan(theta))[None, :], 3, axis=0)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = True
    h0 = np.full(bed.shape, depth)
    _, u, _, _ = march(
        bed, h0, t_end=30.0, dx=dx, hu=h0 * expected, mu=mu, xi=xi, cfl=0.05, outflow=outflow
    )
    assert u[1, 90] == pytest.approx(expected, rel=0.02)


# -- channels oblique to the grid --------------------------------------------------------------


def oblique_channel(
    angle_deg: float, width: float, kind: str, dx: float = 60.0
) -> tuple[float, float]:
    """`(axis-projected section speed / U_T, peak share of the release standing on a bank)`."""
    length, t_end = 6000.0, 150.0
    angle = math.radians(angle_deg)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    pad = width / 2.0 + 3.0 * dx
    nx = int((length * cos_a + 2.0 * pad * sin_a + 2.0 * dx) / dx)
    ny = int((length * sin_a + 2.0 * pad * cos_a + 2.0 * dx) / dx)
    x, y = np.meshgrid((np.arange(nx) + 0.5) * dx, (np.arange(ny) + 0.5) * dx)
    x, y = x - pad * sin_a, y - pad * cos_a
    along, across = x * cos_a + y * sin_a, -x * sin_a + y * cos_a
    channel = (np.abs(across) < width / 2.0 - 1e-6) & (along > 0.0)
    bed = (length - along) * SLOPE + np.where(channel | (kind == "wall"), 0.0, 150.0)
    outflow = np.zeros_like(channel)
    outflow[-1] = True
    outflow[:, -1] = True
    if kind == "wall":
        outflow &= channel
    h0 = np.where(channel, DEPTH, 0.0)
    bank = ~channel & (along > 600.0) & (along < length - 900.0)
    result, u, v, on_bank = march(
        bed,
        h0,
        dx=dx,
        t_end=t_end,
        mask=channel if kind == "wall" else None,
        outflow=outflow,
        hu=h0 * U_T * cos_a,
        hv=h0 * U_T * sin_a,
        probe=lambda t, dt, h, u, v: float(h[bank].sum()),
    )
    section = channel & (np.abs(along - 0.75 * length) < 1.5 * dx)
    h = result.final_depth[section]
    speed = (h * (u[section] * cos_a + v[section] * sin_a)).sum() / h.sum() / U_T
    return float(speed), max(on_bank) / float(h0.sum())


@pytest.mark.parametrize("angle_deg", [45.0, 26.565])
def test_v05_oblique_walled_channel(angle_deg: float) -> None:
    """Rotation invariance, less one boundary layer of staircase drag.

    The floor is `1 - 1.5 dt/tau - 1.0 dx/W`. The `dx/W` coefficient is empirical (measured wall
    deficits were 0.45-1.0 dx/W), and says nothing about channels two cells wide or less.
    """
    speed, _ = oblique_channel(angle_deg, 240.0, "wall")
    assert speed > 0.71


@pytest.mark.parametrize("angle_deg", [45.0, 26.565])
def test_v05_oblique_channel_between_dry_banks(angle_deg: float) -> None:
    """Same speed as walls, and nothing stands on a bank 150 m above an 18 m head.

    This is the case that rejects a correction to the momentum viscosity alone: with the centred
    mass flux left open, water climbs a bank of any height wherever the flow has a component into
    it, which is at every step of a staircase.
    """
    open_speed, on_bank = oblique_channel(angle_deg, 240.0, "open")
    wall_speed, _ = oblique_channel(angle_deg, 240.0, "wall")
    assert open_speed > 0.71
    assert open_speed == pytest.approx(wall_speed, abs=0.05)
    assert on_bank < 1e-6


def test_a_narrow_oblique_channel_keeps_its_water() -> None:
    """120 m at 26.6 degrees on 60 m cells. Too narrow to assert a speed; not too narrow to leak."""
    _, on_bank = oblique_channel(26.565, 120.0, "open")
    assert on_bank < 1e-6


def test_an_oblique_channel_converges_at_fixed_width() -> None:
    """170 m at 45 degrees between dry banks, 60, 30 and 15 m cells."""
    errors = [1.0 - oblique_channel(45.0, 170.0, "open", dx=dx)[0] for dx in (60.0, 30.0, 15.0)]
    for coarse, fine in itertools.pairwise(errors):
        assert coarse / fine > 1.3, errors


@pytest.mark.parametrize("side_slope", [0.2, 0.45, 0.7])
def test_a_v_shaped_gorge_carries_at_least_the_fully_mixed_speed(side_slope: float) -> None:
    """Level water 30 m deep in a V, the shape the corridor is actually made of.

    Integrating the momentum balance over the section, the bulk speed is lowest when lateral
    mixing is complete: `U = K sqrt(mean h)`, with `K^2 = xi (sin - mu cos)`; without mixing each
    column runs at `K sqrt(h)`, which is faster in bulk. `cos(theta)` of the wetted sides costs
    another `sqrt(cos)`, and 5% is allowed for the time step.
    """
    nx, ny, dx, middle = 150, 12, 60.0, 30.0
    offset = (np.abs(np.arange(ny) - 5.5) - 0.5) * dx
    x = (np.arange(nx) + 0.5) * dx
    bed = (offset * side_slope)[:, None] + ((nx * dx - x) * SLOPE)[None, :]
    h0 = np.maximum(middle - offset * side_slope, 0.0)[:, None] * np.ones((1, nx))
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = True
    result, u, _, _ = march(bed, h0, t_end=200.0, outflow=outflow)
    h, speed = result.final_depth[:, 100], u[:, 100]
    wet = h > 0.02
    mixed = terminal_velocity(float(h[wet].mean()), THETA, MU, XI)
    side_cos = 1.0 / math.sqrt(1.0 + side_slope**2)
    bulk = float((h * speed).sum() / h.sum())
    assert bulk > 0.95 * math.sqrt(side_cos) * mixed, f"{bulk / mixed:.3f} of the mixed speed"


# -- lakes ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["gorge", "rough", "island"])
def test_v10_lake_at_rest_beside_high_ground(name: str) -> None:
    rng = np.random.default_rng(0)
    shape, level = (16, 30), 6.0
    bed = rng.uniform(0.0, 4.0, shape)
    mask = np.ones(shape, dtype=bool)
    if name == "gorge":
        bed[:5] += 150.0
        bed[9:] += 150.0
        bed[:, -3:] += 80.0
    elif name == "rough":
        bed = rng.uniform(0.0, 40.0, shape)
    else:
        bed[6:9, 10:13] += 60.0
        mask[:, :2] = False
        bed[:, :2] = rng.uniform(-300.0, 300.0, (shape[0], 2))
    h0 = np.where(mask, np.maximum(level - bed, 0.0), 0.0)
    result, _, _, _ = march(bed, h0, t_end=100.0, dx=25.0, mask=mask, **FRICTIONLESS)
    wet = h0 > 0.0
    assert result.steps > 20
    assert np.abs((result.final_depth + bed)[wet] - level).max() < 1e-10
    assert result.max_speed.max() < 1e-10
    assert result.final_depth[~wet].max() < 1e-10


# -- momentum and mass budgets ------------------------------------------------------------------


@pytest.mark.parametrize("cells", [1, 4])
@pytest.mark.parametrize("kind", ["wall", "open"])
def test_v11_a_bank_no_mass_crosses_takes_no_momentum(kind: str, cells: int) -> None:
    """Frictionless, flat, no end reached: the x-momentum integral cannot change.

    No friction law enters, so this isolates the bank leak from every balance it could hide in.
    """
    nx, dx, speed = 100, 40.0, 10.0
    x = (np.arange(nx) + 0.5) * dx
    channel = np.zeros((cells + 4, nx), dtype=bool)
    channel[2 : 2 + cells] = True
    bed = np.where(channel | (kind == "wall"), 0.0, 50.0)
    mask = channel if kind == "wall" else None

    slug = np.where(channel & (x > 1000.0) & (x < 2000.0), DEPTH, 0.0)
    result, u, _, _ = march(
        bed, slug, t_end=40.0, dx=dx, mask=mask, hu=slug * speed, dry=1e-3, **FRICTIONLESS
    )
    momentum = float((result.final_depth * u).sum())
    assert momentum == pytest.approx(float(slug.sum()) * speed, rel=1e-3)

    sheet = np.where(channel, DEPTH, 0.0)
    _, u, _, _ = march(
        bed, sheet, t_end=40.0, dx=dx, mask=mask, hu=sheet * speed, dry=1e-3, **FRICTIONLESS
    )
    assert u[2 : 2 + cells, 55] == pytest.approx(speed, rel=1e-6)


REFLECTED_DEPTH = 18.689
"""`h*`: the depth a bore leaves behind when 8 m at 10 m/s is brought to rest, from
`U = (h* - h) sqrt(g (h* + h) / (2 h h*))`."""


def bore_against_a_step(step: float, dx: float) -> tuple[float, float, float]:
    """`(share of the inflow on the step, foot depth / h*, bore speed / analytic)` after 40 s."""
    nx, t_end = int(2000 / dx), 40.0
    x = (np.arange(nx) + 0.5) * dx
    high = x > 1600.0
    bed = np.where(high, step, 0.0) * np.ones((3, 1))
    h0 = np.where(high, 0.0, DEPTH) * np.ones((3, 1))
    result, _, _, on_step = march(
        bed,
        h0,
        t_end=t_end,
        dx=dx,
        hu=h0 * 10.0,
        probe=lambda t, dt, h, u, v: float(h[1, high].sum() * dx),
        **FRICTIONLESS,
    )
    h = result.final_depth[1]
    foot = int(np.flatnonzero(~high)[-1])
    behind_bore = ~high & (h > 0.5 * (DEPTH + REFLECTED_DEPTH))
    bore_speed = (1600.0 - x[behind_bore][0] + dx / 2.0) / t_end
    analytic = 10.0 * DEPTH / (REFLECTED_DEPTH - DEPTH)
    share = max(on_step) / (DEPTH * 10.0 * t_end)
    return share, float(h[foot]) / REFLECTED_DEPTH, float(bore_speed / analytic)


@pytest.mark.parametrize("dx", [20.0, 10.0])
def test_v12_a_bore_reflects_off_a_step_higher_than_it_can_reach(dx: float) -> None:
    climbed, foot_depth, bore_speed = bore_against_a_step(1.4 * REFLECTED_DEPTH, dx)
    assert climbed < 1e-6
    assert foot_depth == pytest.approx(1.0, abs=0.05)
    assert bore_speed == pytest.approx(1.0, abs=0.05)


def test_v12_a_bore_overtops_a_step_it_can_reach() -> None:
    """The other half: a rule that walls off every higher dry cell would fail here."""
    climbed, _, _ = bore_against_a_step(0.7 * REFLECTED_DEPTH, 20.0)
    assert climbed > 0.05


# -- Ritter inside a gorge ------------------------------------------------------------------------


def ritter_in_a_channel(kind: str, outside: float, n: int = 200, axis: str = "x") -> float:
    """Relative L1 depth error of a dry-bed dam break in a 3-cell channel."""
    dx, t_end, h_left = 1000.0 / n, 12.0, 10.0
    x = (np.arange(n) + 0.5) * dx - 500.0
    channel = np.zeros((5, n), dtype=bool)
    channel[1:-1] = True
    bed = np.where(channel, 0.0, outside)
    h0 = np.where(channel & (x < 0.0), h_left, 0.0)
    mask = channel if kind == "wall" else None
    if axis == "y":
        bed, h0, mask = bed.T, h0.T, None if mask is None else mask.T
    result, _, _, _ = march(bed, h0, t_end=t_end, dx=dx, mask=mask, dry=1e-4, **FRICTIONLESS)
    depth = result.final_depth if axis == "x" else result.final_depth.T
    analytic, _ = ritter_solution(x, t_end, h_left)
    c0 = math.sqrt(GRAVITY * h_left)
    fan = (x > -0.9 * c0 * t_end) & (x < 2.2 * c0 * t_end)
    error = np.abs(depth[1:-1].mean(axis=0) - analytic)[fan].sum()
    return float(error / analytic[fan].sum())


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize(
    ("kind", "outside"),
    [
        ("wall", 0.0),
        ("wall", 50.0),
        ("open", 50.0),
    ],
)
def test_v14_ritter_dam_break_inside_a_gorge(kind: str, outside: float, axis: str) -> None:
    """Side walls exert no streamwise force, so the 1-D solution is exact at any width."""
    assert ritter_in_a_channel(kind, outside, axis=axis) < 0.10


def test_v14_ritter_in_a_channel_converges() -> None:
    errors = [ritter_in_a_channel("wall", 0.0, n=n) for n in (100, 200, 400)]
    assert errors[0] < 0.13 and errors[1] < 0.10 and errors[2] < 0.07, errors
    for coarse, fine in itertools.pairwise(errors):
        assert coarse / fine > 1.3, errors


# -- Coulomb friction ----------------------------------------------------------------------------


@pytest.mark.parametrize("diagonal", [False, True])
def test_v15_coulomb_stopping_time_and_distance(diagonal: bool) -> None:
    """Constant deceleration to rest, then rest; on the diagonal too, where friction must oppose
    the velocity vector and not each component."""
    slope, mu, speed, dx = 0.05, 0.15, 20.0, 20.0
    theta = math.atan(slope)
    decel = GRAVITY * (mu * math.cos(theta) - math.sin(theta))
    if diagonal:
        n = 70
        x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(n) + 0.5) * dx)
        along = (x + y) / math.sqrt(2.0)
        cell = (50, 50)
    else:
        along = np.repeat(((np.arange(90) + 0.5) * dx)[None, :], 3, axis=0)
        cell = (1, 60)
    h0 = np.full(along.shape, 2.0)
    component = speed / math.sqrt(2.0) if diagonal else speed
    _, _, _, trace = march(
        (along.max() - along) * slope,
        h0,
        t_end=40.0,
        dx=dx,
        hu=h0 * component,
        hv=h0 * component if diagonal else None,
        mu=mu,
        xi=1e12,
        probe=lambda t, dt, h, u, v: (t, dt, float(np.hypot(u[cell], v[cell]))),
    )
    t, dt, speeds = (np.array(column) for column in zip(*trace, strict=True))
    distance = (0.5 * (speeds + np.r_[speed, speeds[:-1]]) * dt).sum()
    assert t[speeds > 1e-9][-1] == pytest.approx(speed / decel, rel=0.03)
    assert distance == pytest.approx(speed**2 / (2.0 * decel), rel=0.03)
    assert speeds[-1] == 0.0


# -- does mass move at the speed the solver reports? ----------------------------------------------


def centroid_drift(slope: float, dx: float) -> float:
    """Centroid displacement over the time integral of `sum(hu) / sum(h)`, minus one."""
    nx = int(6000 / dx)
    x = (np.arange(nx) + 0.5) * dx
    bed = np.repeat(((6000.0 - x) * slope)[None, :], 3, axis=0)
    h0 = np.where((x > 1200.0) & (x < 2700.0), DEPTH, 0.0) * np.ones((3, 1))
    _, _, _, trace = march(
        bed,
        h0,
        t_end=60.0,
        dx=dx,
        hu=h0 * U_T,
        probe=lambda t, dt, h, u, v: (
            dt,
            float((h * x).sum() / h.sum()),
            float((h * u).sum() / h.sum()),
        ),
    )
    dt, centroid, speed = (np.array(column) for column in zip(*trace, strict=True))
    travelled = (0.5 * (np.r_[U_T, speed[:-1]] + speed) * dt).sum()
    return float((centroid[-1] - (h0 * x).sum() / h0.sum()) / travelled - 1.0)


@pytest.mark.parametrize(
    "slope",
    [
        0.0,
        pytest.param(
            SLOPE,
            marks=pytest.mark.xfail(
                strict=True,
                reason="unmet: mass outruns h u by 9.3% at 60 m and 4.6% at 30 m on a 3% slope "
                "(v0.2.0: 21.4% and 10.8%)",
            ),
        ),
    ],
)
def test_v16_the_centre_of_mass_moves_at_momentum_over_mass(slope: float) -> None:
    """Exact for a compact slug on any bed. On a slope the viscous mass flux adds to `h u`."""
    drifts = [centroid_drift(slope, dx) for dx in (60.0, 30.0)]
    assert abs(drifts[0]) < 0.05, drifts
    assert abs(drifts[1]) < 0.65 * abs(drifts[0]), drifts


def outflow_rate(slope: float) -> tuple[float, float]:
    """`(discharge through the outlet / h U W, mass-balance closure)` for uniform inflow."""
    nx, dx = 100, 60.0
    x = (np.arange(nx) + 0.5) * dx
    bed = np.repeat(((nx * dx - x) * slope)[None, :], 3, axis=0)
    outflow = np.zeros(bed.shape, dtype=bool)
    outflow[:, -1] = True
    h0 = np.full(bed.shape, DEPTH)
    speed = U_T if slope else 20.0
    friction = {"mu": MU, "xi": XI} if slope else FRICTIONLESS
    result, _, _, trace = march(
        bed,
        h0,
        t_end=120.0 if slope else 60.0,
        dx=dx,
        hu=h0 * speed,
        outflow=outflow,
        probe=lambda t, dt, h, u, v: (t, float(h.sum()) * dx * dx),
        **friction,
    )
    half = len(trace) // 2
    (t0, v0), (t1, v1) = trace[half], trace[-1]
    rate = (v0 - v1) / (t1 - t0) / (DEPTH * speed * 3 * dx)
    return rate, abs(result.mass_balance["relative_error"])


@pytest.mark.parametrize("slope", [0.0, SLOPE])
def test_v17_the_outlet_passes_the_uniform_flow_discharge(slope: float) -> None:
    """Closure is an identity and cannot see a wrong flux; the rate can."""
    rate, _ = outflow_rate(slope)
    assert rate == pytest.approx(1.0, abs=0.05)


@pytest.mark.parametrize("slope", [0.0, SLOPE])
def test_v17_the_mass_balance_closes(slope: float) -> None:
    _, closure = outflow_rate(slope)
    assert closure < 1e-10


@pytest.mark.xfail(
    strict=True,
    reason="unmet: depth changes by 51% of the pile height at 20 m and 43% at 10 m, at zero "
    "reported speed; identical on v0.2.0",
)
def test_v18_a_pile_below_yield_stays_put() -> None:
    """Surface slope 0.05 under mu = 0.15 cannot move, so the depth cannot change."""
    changes = []
    for dx in (20.0, 10.0):
        n = int(400 / dx)
        x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(n) + 0.5) * dx)
        h0 = np.maximum(8.0 - 0.05 * np.hypot(x - 200.0, y - 200.0), 0.0)
        result, _, _, _ = march(np.zeros((n, n)), h0, t_end=60.0, dx=dx, mu=0.15)
        changes.append(float(np.abs(result.final_depth - h0).max()) / 8.0)
    assert changes[0] < 0.05, changes
    assert changes[1] <= 0.5 * changes[0], changes


def test_no_flux_crosses_a_face_with_a_dry_bank_above_the_water() -> None:
    """Mass, normal momentum and transverse momentum, whichever way the water is moving."""
    h = np.array([[8.0, 0.0]])
    bed = np.array([[0.0, 8.0]])  # level with the water: the lowest bank that must hold
    left, right = _reconstructed_depths(h, h + bed, bed, np.ones((1, 1), dtype=bool), axis=1)
    zero = np.zeros((1, 1))
    for normal, transverse in itertools.product((-12.0, 0.0, 12.0), repeat=2):
        flux = _rusanov_flux(left, zero + normal, zero + transverse, right, zero, zero, zero + 25.0)
        assert all(float(component[0, 0]) == 0.0 for component in flux)

    # one centimetre lower and the same face is open again
    bed = np.array([[0.0, 7.99]])
    left, _ = _reconstructed_depths(h, h + bed, bed, np.ones((1, 1), dtype=bool), axis=1)
    assert float(left[0, 0]) == pytest.approx(0.01)


def test_the_flux_cannot_drain_a_cell_at_half_the_cfl_limit() -> None:
    """The positivity bound itself, so the limiter is a backstop rather than part of the scheme.

    One axis drains at most `s h dt / dx`, so two axes at CFL 0.5 drain at most `h`.
    """
    rng = np.random.default_rng(2)
    n = 20_000
    h, bed = rng.uniform(0.0, 20.0, (n, 3)), rng.uniform(-15.0, 15.0, (n, 3))
    un, ut = rng.uniform(-30.0, 30.0, (n, 3)), rng.uniform(-30.0, 30.0, (n, 3))
    h[rng.random((n, 3)) < 0.3] = 0.0
    un[h == 0.0] = 0.0
    signal = np.hypot(un, ut) + np.sqrt(GRAVITY * h)
    left, right = _reconstructed_depths(h, h + bed, bed, np.ones((n, 2), dtype=bool), axis=1)
    f_h, _, _ = _rusanov_flux(
        left,
        un[:, :2],
        ut[:, :2],
        right,
        un[:, 1:],
        ut[:, 1:],
        np.maximum(signal[:, :2], signal[:, 1:]),
    )
    drained = np.maximum(f_h[:, 1], 0.0) + np.maximum(-f_h[:, 0], 0.0)
    assert np.all(drained <= signal.max(axis=1) * h[:, 1] * (1.0 + 1e-12))


def test_depth_stays_non_negative_on_rough_steep_ground() -> None:
    """A 5-40 m release collapsing over 0-60 m of cell-to-cell relief creates no mass."""
    rng = np.random.default_rng(5)
    bed = rng.uniform(0.0, 60.0, (40, 40)) + 10.0 * np.arange(40)[None, :]
    h0 = np.zeros((40, 40))
    h0[10:30, 25:36] = rng.uniform(5.0, 40.0, (20, 11))
    result, _, _, _ = march(bed, h0, t_end=200.0, dx=30.0, mu=0.05, xi=800.0)
    assert result.final_depth.min() >= 0.0
    assert result.flags.repaired_volume_m3 / float(h0.sum() * 900.0) < 1e-12
    assert abs(result.mass_balance["relative_error"]) < 1e-12


# -- symmetry --------------------------------------------------------------------------------------


@pytest.mark.parametrize("image", ["fliplr", "flipud", "transpose", "rot90"])
def test_v19_mirror_images_give_mirror_solutions(image: str) -> None:
    rng = np.random.default_rng(5)
    n = 28
    x, y = np.meshgrid(np.arange(n) * 1.0, np.arange(n) * 1.0)
    bed = rng.uniform(0.0, 3.0, (n, n)) + x + 0.4 * y
    bed[4:9, 15:22] += 60.0
    mask = np.ones((n, n), dtype=bool)
    mask[20:, :5] = False
    bed[20:, :5] = 99.0
    middle = (np.abs(x - 12) < 5) & (np.abs(y - 14) < 5) & mask
    h0 = np.where(middle, rng.uniform(4.0, 8.0, (n, n)), 0.0)
    hu, hv = (h0 * rng.uniform(-5.0, 5.0, (n, n)) for _ in range(2))

    # each image maps the grid with `field` and the (x, y) velocity components with `vector`
    images: dict[str, tuple[Callable[..., np.ndarray], Callable[..., Any]]] = {
        "fliplr": (np.fliplr, lambda a, b: (-a, b)),
        "flipud": (np.flipud, lambda a, b: (a, -b)),
        "transpose": (np.transpose, lambda a, b: (b, a)),
        "rot90": (np.rot90, lambda a, b: (b, -a)),
    }
    field, vector = images[image]
    options: dict[str, Any] = {"t_end": 25.0, "dx": 20.0, "mu": 0.05, "xi": 800.0}
    result, u, v, _ = march(bed, h0, mask=mask, hu=hu, hv=hv, **options)
    hu_i, hv_i = vector(field(hu), field(hv))
    result_i, u_i, v_i, _ = march(
        field(bed).copy(), field(h0).copy(), mask=field(mask).copy(), hu=hu_i, hv=hv_i, **options
    )
    expected_u, expected_v = vector(field(u), field(v))
    assert np.abs(result_i.final_depth - field(result.final_depth)).max() < 1e-9
    assert np.abs(u_i - expected_u).max() < 1e-9
    assert np.abs(v_i - expected_v).max() < 1e-9
