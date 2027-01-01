"""One D-Claw comparison case on serac's own conditioned bed and release. Not calibration.

D-Claw 1.0.0 (USGS, BSD-3-Clause, doi 10.5066/P13GUXUT) is a two-phase granular-fluid code with
evolving basal pore pressure. It is independent of serac and is **not** r.avaflow.

    uv run python scripts/runout_dclaw_case.py inputs <dir> FLAG     # bed, release, case.json
    CASE=water python runout_dclaw_case.py run                       # inside a D-Claw container
    uv run python scripts/runout_dclaw_case.py read <dir> <case>... FLAG   # transect arrivals

`inputs` and `read` refuse without `--run-retired-ensemble-on-refused-bed` (gap 256): the case is
built on the corridor bed of the retired v0 work, which is refused, and is no forecast.

Cases, all released at rest from the study's centre vector (56 million m3), Manning n 0.03:
`water` is the zero-solids limit, where D-Claw reduces to shallow water: it tests numerics alone.
`liquefied` starts with pore pressure carrying the full weight. `hydrostatic` starts with ordinary
pore pressure. Both use D-Claw's radial-slide example material values, changed only in density.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

REACH_M = 42_000.0
FINE = 3
"""Bed nodes per cell and direction. GeoClaw averages a bilinear bed, which would fill a one-cell
gorge if it were given cell-centre values only."""
SOLIDS = {"water": 0.0, "liquefied": 0.6, "hydrostatic": 0.6}
RHO_F, RHO_S = 1000.0, 2650.0


def write_tt3(path: Path, z: np.ndarray, x0: float, y0: float, dx: float) -> None:
    header = f"{z.shape[1]} mx\n{z.shape[0]} my\n{x0} xlower\n{y0} ylower\n{dx} dx\n-99999 nodata\n"
    with path.open("w") as handle:
        handle.write(header)
        np.savetxt(handle, z, fmt="%.3f")


def undo_averaging(cells: np.ndarray) -> np.ndarray:
    """Values whose GeoClaw cell averages equal `cells`.

    GeoClaw integrates a bilinear surface through the nodes, so with `FINE` equal nodes a cell each
    neighbour still contributes a few per cent of its height. Beside a 150 m gorge wall that raises
    the channel bed by metres. The iteration solves for the input that averages to the intended bed.
    """
    w = 1.0 / (8.0 * FINE)

    def average(z: np.ndarray) -> np.ndarray:
        for axis in (0, 1):
            pad = np.pad(z, [(1, 1) if k == axis else (0, 0) for k in (0, 1)], mode="edge")
            low = np.take(pad, range(0, z.shape[axis]), axis)
            high = np.take(pad, range(2, z.shape[axis] + 2), axis)
            z = (1.0 - 2.0 * w) * z + w * (low + high)
        return z

    guess = cells.copy()
    for _ in range(60):
        guess += cells - average(guess)
    return guess


def require_flag(argv: list[str]) -> list[str]:
    """`argv` without the flag of gap 256. Refuses if it is not there."""
    # imported here: `run` is used inside a D-Claw container, which has no serac
    from serac.models.runout.retired import FLAG, RetiredRunRefusedError, require_retired_run

    try:
        require_retired_run(FLAG in argv)
    except RetiredRunRefusedError as exc:
        raise SystemExit(str(exc)) from exc
    return [a for a in argv if a != FLAG]


def inputs(out: Path) -> None:
    import runout_range_study as study

    from serac.models.runout.params import VoellmyParameters
    from serac.models.runout.release import emplace_release

    ground = study.terrain(60.0)
    chainage = np.asarray(ground.chainage_m, dtype=np.float64)
    keep = ground.domain_mask & (chainage <= REACH_M)
    rows, cols = np.flatnonzero(keep.any(1)), np.flatnonzero(keep.any(0))
    r = slice(max(0, rows[0] - 3), rows[-1] + 4)
    c = slice(max(0, cols[0] - 3), cols[-1] + 4)
    bed = np.asarray(ground.elevation, dtype=np.float64)[r, c]
    inside = keep[r, c]
    bed = np.where(inside, bed, np.nanmax(np.where(inside, bed, np.nan)) + 500.0)
    p = {**study.BASE, "mu": 0.0025, "xi_m_s2": 1000.0, "entrainment_coefficient": 0.0}
    p["release_volume_m3"] = 56.0e6
    depth = emplace_release(ground, VoellmyParameters.model_validate(p)).depth[r, c]
    grid = ground.grid
    x0 = grid.x_min + c.start * 60.0
    y1 = grid.y_max - r.start * 60.0
    ny, nx = bed.shape
    y0 = y1 - ny * 60.0
    d = 60.0 / FINE
    fine_bed = np.repeat(np.repeat(undo_averaging(bed), FINE, 0), FINE, 1)
    fine_depth = np.repeat(np.repeat(depth, FINE, 0), FINE, 1)
    out.mkdir(parents=True, exist_ok=True)
    write_tt3(out / "bed.tt3", fine_bed, x0 + d / 2, y0 + d / 2, d)
    write_tt3(out / "depth.tt3", fine_depth, x0 + d / 2, y0 + d / 2, d)
    np.savez(out / "frame.npz", chainage=chainage[r, c], inside=inside, bed=bed)
    spec = {"x0": x0, "y0": y0, "nx": nx, "ny": ny, "release_m3": float(depth.sum() * 3600.0)}
    from serac.models.runout.retired import NOTICE

    (out / "case.json").write_text(json.dumps({"notice": NOTICE, **spec}))
    print(spec)  # noqa: T201


def setrun(case: str) -> None:
    """Write D-Claw's `.data` files. Runs inside the container."""
    from clawpack.clawutil import data
    from clawpack.geoclaw import fgmax_tools

    spec = json.loads(Path("/work/case.json").read_text())
    solids = SOLIDS[case]
    run = data.ClawRunData("dclaw", 2)
    k = run.clawdata
    k.num_dim = 2
    k.lower[:] = [spec["x0"], spec["y0"]]
    k.upper[:] = [spec["x0"] + 60.0 * spec["nx"], spec["y0"] + 60.0 * spec["ny"]]
    k.num_cells[:] = [spec["nx"], spec["ny"]]
    k.num_eqn, k.num_aux, k.capa_index = 7, 10, 0
    k.output_style, k.num_output_times, k.tfinal = 1, 1, 3600.0
    k.output_t0, k.output_format = False, "ascii"
    k.output_q_components, k.output_aux_components = "all", "none"
    k.dt_variable, k.dt_initial, k.dt_max = True, 0.01, 1.0
    k.cfl_desired, k.cfl_max, k.steps_max = 0.4, 0.5, 1_000_000
    k.order, k.dimensional_split, k.transverse_waves = 2, "unsplit", 2
    k.num_waves, k.limiter, k.use_fwaves = 5, [4] * 5, True
    k.source_split, k.num_ghost, k.verbosity = "godunov", 2, 0
    k.bc_lower[:], k.bc_upper[:] = ["extrap"] * 2, ["extrap"] * 2
    k.checkpt_style = 0
    a = run.amrdata
    a.amr_levels_max = 1
    a.refinement_ratios_x = a.refinement_ratios_y = a.refinement_ratios_t = [2]
    a.aux_type = ["center", "center", "yleft"] + ["center"] * 7
    g = run.geo_data
    g.gravity, g.coordinate_system, g.coriolis_forcing = 9.80665, 1, False
    g.sea_level, g.dry_tolerance = -1.0e4, 0.02
    g.friction_forcing, g.manning_coefficient, g.friction_depth = True, 0.03, 1.0e6
    run.refinement_data.variable_dt_refinement_ratios = True
    run.topo_data.topofiles.append([3, "/work/bed.tt3"])
    # Depth, not surface: D-Claw averages bed and surface differently, which floods steep walls.
    run.qinitdclaw_data.qinitfiles.append([3, 1, "/work/depth.tt3"])
    f = fgmax_tools.FGmaxGrid()
    f.point_style, f.nx, f.ny = 2, spec["nx"], spec["ny"]
    f.x1, f.y1 = k.lower[0] + 30.0, k.lower[1] + 30.0
    f.x2, f.y2 = k.upper[0] - 30.0, k.upper[1] - 30.0
    f.tstart_max, f.dt_check, f.min_level_check = 0.0, 0.0, 1
    f.arrival_tol, f.interp_method = 0.5, 0
    run.fgmax_data.num_fgmax_val = 1
    run.fgmax_data.fgmax_grids.append(f)
    m = run.dclaw_data
    m.rho_f, m.rho_s, m.m_crit, m.m0, m.mref = RHO_F, RHO_S, 0.64, solids, 0.6
    m.kref, m.phi, m.delta, m.mu, m.alpha_c, m.c1, m.sigma_0 = 1e-10, 32.0, 1e-3, 5e-3, 0.01, 1, 1e3
    m.src2method, m.alphamethod, m.segregation, m.beta_seg = 2, 1, 0, 0.0
    m.chi0, m.chie, m.bed_normal, m.theta_input = 0.5, 0.5, 0, 0.0
    m.entrainment, m.entrainment_rate, m.entrainment_method, m.me = 0, 0.0, 1, 0.6
    run.pinitdclaw_data.init_ptype = 3 if case == "liquefied" else 0
    if case == "liquefied":
        run.pinitdclaw_data.init_pratio = (solids * RHO_S + (1 - solids) * RHO_F) / RHO_F
    run.flowgrades_data.flowgrades = []
    run.write()


def read(folder: Path, cases: list[str]) -> None:
    import runout_range_study as study

    from serac.models.runout.corridor import load_frame, transect_chainages

    spec = json.loads((folder / "case.json").read_text())
    frame = np.load(folder / "frame.npz")
    chainage, inside = frame["chainage"], frame["inside"]
    aoi = study.REPO / "data" / "aoi" / study.AOI
    transects = transect_chainages(aoi, load_frame(aoi, 32645, half_width_m=1500.0))
    result = {}
    for case in cases:
        table = np.loadtxt(folder / case / "fgmax0001.txt")
        shape = (spec["ny"], spec["nx"])
        order = np.lexsort((table[:, 0], -table[:, 1]))  # north-up rows, like serac's rasters
        hmax = table[order, 4].reshape(shape)  # columns: x y level bed depth time arrival
        at = table[order, -1].reshape(shape)
        deep = inside & (hmax > 0.5) & (at >= 0.0)
        row: dict[str, object] = {"reach_km_at_3600s": round(float(chainage[deep].max()) / 1e3, 2)}
        for tr in transects:
            near = deep & (np.abs(chainage - tr.frame_chainage_m) <= 125.0)
            row[tr.transect_id] = round(float(at[near].min()) / 60.0, 2) if near.any() else None
        result[case] = row
    from serac.models.runout.retired import NOTICE

    print(json.dumps({"notice": NOTICE, **result}, indent=2))  # noqa: T201


def main(argv: list[str]) -> None:
    if argv[0] == "run":  # inside the container, on the case that `inputs` wrote
        setrun(os.environ["CASE"])
        return
    argv = require_flag(argv)
    if argv[0] == "inputs":
        inputs(Path(argv[1]))
    else:
        read(Path(argv[1]), argv[2:])


if __name__ == "__main__":
    main(sys.argv[1:])
