"""The full equations in a canal's cross-section, for `reports/runout/SIDE_SLOPE_PLAN.md`, 5.4.

Two small problems, solved by finite elements on triangles that follow the sides. It shares no
line with the solver and imports nothing of serac.

1. **Small waves on still water, in three dimensions.** Water without friction in a level canal of
   any cross-section. A wave `exp(i (k x - sigma t))` along the canal has a potential `phi(y, z)`
   in the cross-section with

       phi_yy + phi_zz = k^2 phi,   no flow through the bed,   phi_z = (sigma^2 / g) phi at z = 0.

   Nothing is assumed about shallow water. The lowest `sigma / k` is the speed of the wave. Long
   waves should run at `sqrt(g A / B)` (area over surface width), whatever the sides. In a rectangle
   the exact speed is `sqrt(g tanh(k H) / k)`, which checks the program.

2. **Steady flow along a channel that falls by `S`.** A fluid of kinematic viscosity `nu` slides on
   the bed by Voellmy's law under the pressure of the flow, whose surface is level across:

       nu (u_yy + u_zz) = -g sin(alpha),   nu du/dn = -(mu g cos(alpha) d + g u^2 / xi) on the bed,

   with `d` the depth of the bed point below the surface, in the section at right angles to the
   valley. With a high viscosity the whole section moves at one speed `U`, and

       U^2 = xi (A sin(alpha) - mu cos(alpha) sum(d dl)) / P

   with `P` the wetted perimeter. This checks the algebra of the plan's section 2.4. It cannot
   check the closure (pressure alike in all directions), which it shares.

Every section is made up. An AI agent wrote this, and no person has reviewed it. It is not
r.avaflow and no line is taken from any other program.

    nice -n 19 python scripts/runout_side_slope_exact.py [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import eigh
from scipy.sparse import coo_matrix, csc_matrix
from scipy.sparse.linalg import splu

F64 = NDArray[np.float64]
I64 = NDArray[np.int64]
G = 9.81

Section = Callable[[F64], F64]
"""Height of the bed above its lowest point, at `y` across the canal."""

SECTIONS: dict[str, tuple[Section, float]] = {
    # name: (bed, power m of the area as depth^m; nan where it is no power)
    "rectangle 120 m": (lambda y: np.where(np.abs(y) <= 60.0, 0.0, 1.0e6), 1.0),
    "V, sides 1.0": (lambda y: 1.0 * np.abs(y), 2.0),
    "V, sides 0.3": (lambda y: 0.3 * np.abs(y), 2.0),
    "parabola": (lambda y: y * y / 160.0, 1.5),
    "trough 60 m, sides 1.0": (lambda y: np.maximum(np.abs(y) - 30.0, 0.0), math.nan),
}


def mesh(bed: Section, depth: float, across: int, down: int) -> tuple[F64, I64, I64, F64]:
    """Nodes `(y, z)`, triangles, the nodes of the surface in order, and the half-width.

    Columns of nodes from the surface `z = 0` down to the bed. Where the water ends at a side the
    column is one point, and the triangles that would be flat are left out.
    """
    wide = np.linspace(-1.0e4, 1.0e4, 2_000_001)
    wet = wide[bed(wide) < depth]
    half = float(wet.max())
    upright = bool(bed(np.array([half + 1.0e-3]))[0] > depth + 1.0)  # a wall, not a shore
    y = np.linspace(-half, half, across + 1)
    deep = np.maximum(depth - bed(y), 0.0)
    if not upright:
        deep[[0, -1]] = 0.0
    number = np.zeros((across + 1, down + 1), dtype=np.int64)
    points: list[tuple[float, float]] = []
    for i in range(across + 1):
        for j in range(down + 1):
            if deep[i] == 0.0 and j > 0:
                number[i, j] = number[i, 0]
                continue
            number[i, j] = len(points)
            points.append((float(y[i]), -deep[i] * j / down))
    triangles = []
    for i in range(across):
        for j in range(down):
            a, b = number[i, j], number[i + 1, j]
            c, d = number[i, j + 1], number[i + 1, j + 1]
            for corners in ((a, b, d), (a, d, c)) if i < across // 2 else ((a, b, c), (b, d, c)):
                if len(set(corners)) == 3:
                    triangles.append(corners)
    return np.array(points), np.array(triangles, dtype=np.int64), number[:, 0].copy(), half


def stiffness_and_mass(points: F64, triangles: I64) -> tuple[csc_matrix, csc_matrix, float]:
    """`sum grad(phi) . grad(psi)` and `sum phi psi` over the section, and its area."""
    p = points[triangles]  # (n, 3, 2)
    edge = np.stack([p[:, 2] - p[:, 1], p[:, 0] - p[:, 2], p[:, 1] - p[:, 0]], axis=1)
    area = 0.5 * np.abs(edge[:, 0, 0] * edge[:, 1, 1] - edge[:, 0, 1] * edge[:, 1, 0])
    local_k = np.einsum("nid,njd->nij", edge, edge) / (4.0 * area[:, None, None])
    local_m = area[:, None, None] / 12.0 * (np.ones((3, 3)) + np.eye(3))
    rows = np.repeat(triangles, 3, axis=1).ravel()
    cols = np.tile(triangles, (1, 3)).ravel()
    n = len(points)
    k = coo_matrix((local_k.ravel(), (rows, cols)), shape=(n, n)).tocsc()
    m = coo_matrix((local_m.ravel(), (rows, cols)), shape=(n, n)).tocsc()
    return k, m, float(area.sum())


def line_mass(points: F64, nodes: I64) -> F64:
    """`sum phi psi` along a line of nodes, as a full matrix over those nodes."""
    length = np.hypot(*(points[nodes[1:]] - points[nodes[:-1]]).T)
    out = np.zeros((len(nodes), len(nodes)))
    for i, each in enumerate(length):
        out[i : i + 2, i : i + 2] += each / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
    return out


def wave_speeds(
    name: str, depth: float, lengths: tuple[float, ...], across: int = 160, down: int = 48
) -> dict[str, Any]:
    """The speed of the lowest wave of each length along the canal, over `sqrt(g A / B)`."""
    bed, _ = SECTIONS[name]
    points, triangles, top, half = mesh(bed, depth, across, down)
    k_full, m_full, area = stiffness_and_mass(points, triangles)
    top = np.unique(top)[np.argsort(points[np.unique(top), 0])]
    inner = np.setdiff1d(np.arange(len(points)), top)
    surface = line_mass(points, top)
    long_wave = math.sqrt(G * area / (2.0 * half))
    found = []
    for length in lengths:
        k = 2.0 * math.pi / length
        a = (k_full + k * k * m_full).tocsc()
        within = splu(a[inner][:, inner].tocsc())
        coupling = a[inner][:, top].toarray()
        onto = a[top][:, top].toarray() - coupling.T @ within.solve(coupling)
        lowest = float(eigh(0.5 * (onto + onto.T), surface, eigvals_only=True)[0])
        found.append(
            {
                "wavelength_m": length,
                "wavelength_over_width": length / (2.0 * half),
                "speed_m_s": math.sqrt(G * lowest) / k,
                "over_long_wave_speed": math.sqrt(G * lowest) / k / long_wave,
            }
        )
    # the modes that swing across the canal, in the limit of a very long wave along it
    k = 2.0 * math.pi / 1.0e7
    a = (k_full + k * k * m_full).tocsc()
    within = splu(a[inner][:, inner].tocsc())
    coupling = a[inner][:, top].toarray()
    onto = a[top][:, top].toarray() - coupling.T @ within.solve(coupling)
    across_modes = eigh(0.5 * (onto + onto.T), surface, eigvals_only=True)[1:3]
    return {
        "depth_m": depth,
        "area_m2": area,
        "surface_width_m": 2.0 * half,
        "long_wave_speed_sqrt_gA_over_B_m_s": long_wave,
        "waves": found,
        "swing_across_sigma2_depth_over_g": [float(v * depth) for v in across_modes],
    }


def rectangle_check(depth: float, lengths: tuple[float, ...]) -> list[dict[str, float]]:
    """The program against the exact `sqrt(g tanh(k H) / k)` in a rectangle."""
    found = wave_speeds("rectangle 120 m", depth, lengths)["waves"]
    out = []
    for row in found:
        k = 2.0 * math.pi / row["wavelength_m"]
        exact = math.sqrt(G * math.tanh(k * depth) / k)
        out.append(
            {
                "wavelength_m": row["wavelength_m"],
                "exact_m_s": exact,
                "found_m_s": row["speed_m_s"],
                "error": row["speed_m_s"] / exact - 1.0,
            }
        )
    return out


def steady_flow(
    name: str, depth: float, fall: float, mu: float, xi: float, nu: float, across: int = 120
) -> dict[str, Any]:
    """Steady flow along the channel with Voellmy's law on the bed; see the head of the file.

    `depth` and the section are taken at right angles to the valley. Newton's method on the square
    of the speed at the bed.
    """
    bed, _ = SECTIONS[name]
    points, triangles, top, _ = mesh(bed, depth, across, 36)
    k_full, m_full, area = stiffness_and_mass(points, triangles)
    sin_a = fall / math.sqrt(1.0 + fall * fall)
    cos_a = 1.0 / math.sqrt(1.0 + fall * fall)
    # the bed: every edge of a triangle that belongs to one triangle only and is not the surface
    edges: dict[tuple[int, int], int] = {}
    for tri in triangles:
        for i in range(3):
            key = tuple(sorted((int(tri[i]), int(tri[(i + 1) % 3]))))
            edges[key] = edges.get(key, 0) + 1
    on_top = set(int(v) for v in top)
    walls = [e for e, count in edges.items() if count == 1 and not (set(e) <= on_top)]
    a_idx = np.array([e[0] for e in walls])
    b_idx = np.array([e[1] for e in walls])
    length = np.hypot(*(points[a_idx] - points[b_idx]).T)
    below = -0.5 * (points[a_idx, 1] + points[b_idx, 1])
    perimeter = float(length.sum())
    pressure_sum = float((below * length).sum())
    n = len(points)
    load = G * sin_a * np.asarray(m_full.sum(axis=1)).ravel()
    # Coulomb friction cannot push: where the drive cannot overcome it nothing moves. Only cases
    # where the whole section slides are run, which the plug speed below having a root shows.
    coulomb = np.zeros(n)
    np.add.at(coulomb, a_idx, 0.5 * mu * G * cos_a * below * length)
    np.add.at(coulomb, b_idx, 0.5 * mu * G * cos_a * below * length)
    lumped = np.zeros(n)
    np.add.at(lumped, a_idx, 0.5 * length)
    np.add.at(lumped, b_idx, 0.5 * length)
    plug_square = xi * (area * sin_a - mu * cos_a * pressure_sum) / perimeter
    if plug_square <= 0.0:
        return {"slides": False, "plug_speed_m_s": None}
    u = np.full(n, math.sqrt(plug_square))
    for _ in range(60):
        drag = G / xi * lumped * u * np.abs(u)
        residual = nu * (k_full @ u) + drag + coulomb - load
        bed_part = coo_matrix((2.0 * G / xi * lumped * np.abs(u), (range(n),) * 2))
        slope = (nu * k_full + bed_part).tocsc()
        step = splu(slope).solve(residual)
        u = u - step
        if float(np.abs(step).max()) < 1.0e-10:
            break
    weights = np.asarray(m_full.sum(axis=1)).ravel()
    mean = float((weights * u).sum() / area)
    bed_drag = float((G / xi * lumped * u * np.abs(u) + coulomb).sum())
    return {
        "slides": True,
        "viscosity_m2_s": nu,
        "area_m2": area,
        "wetted_perimeter_m": perimeter,
        "hydraulic_radius_m": area / perimeter,
        "drive_over_weight_along_valley": bed_drag / (G * sin_a * area),
        "mean_speed_m_s": mean,
        "slowest_m_s": float(u.min()),
        "fastest_m_s": float(u.max()),
        "plug_speed_m_s": math.sqrt(plug_square),
        "mean_over_plug": mean / math.sqrt(plug_square),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=Path("reports/runout/side_slope_exact.json"))
    out = parser.parse_args().out
    lengths = (12000.0, 6000.0, 3000.0, 1200.0, 600.0, 300.0, 150.0)
    record: dict[str, Any] = {
        "what": "small waves in a level canal in three dimensions, and steady flow in a "
        "cross-section, by finite elements; see scripts/runout_side_slope_exact.py",
        "provenance": "computed from made-up cross-sections; no observation, no event, no ground",
        "not": "NOT r.avaflow, and not the solver: no line is shared with either",
        "written_by": "an AI agent; no person has reviewed it",
        "gravity_m_s2": G,
        "check_in_a_rectangle_40_m_deep": rectangle_check(40.0, lengths),
        "small_waves_40_m_deep": {name: wave_speeds(name, 40.0, lengths) for name in SECTIONS},
        "mesh_halved_V_sides_1.0": wave_speeds("V, sides 1.0", 40.0, lengths, 80, 24),
    }
    flows: dict[str, Any] = {}
    for name in ("V, sides 1.0", "V, sides 0.3", "parabola", "trough 60 m, sides 1.0"):
        for mu in (0.0, 0.03):
            for nu in (1.0e5, 50.0):
                flows[f"{name}; mu {mu}; viscosity {nu:g}"] = steady_flow(
                    name, 24.0, 0.05, mu, 800.0, nu
                )
    record["steady_flow_24_m_deep_fall_0.05_xi_800"] = flows
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
