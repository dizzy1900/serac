"""Is M4's short runout its parameter range, its physics, or its numerics?

NOT r.avaflow. Everything here is `serac-swe-voellmy`, run through `runout_range_kernel.py`.

    uv run --with numba python scripts/runout_range_study.py verify FLAG   # kernel vs production
    uv run python scripts/runout_range_study.py freeze                     # write the design
    uv run --with numba python scripts/runout_range_study.py run FLAG      # resume-safe

`verify` and `run` refuse without FLAG, `--run-retired-ensemble-on-refused-bed` (gap 256): this is
part of the retired v0 work, on a bed that is refused, and no forecast.

Writes only under `reports/runout_range/`. It never touches `reports/runout/`, writes nothing
under `data/` and appends nothing to the ledger: member rasters are not kept, only the scalars in
`results.jsonl`. No Langtang arrival time is read here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.corridor import load_frame, transect_chainages
from serac.models.runout.params import (
    GRAVITY,
    NOT_RAVAFLOW,
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
    stable_hash,
)
from serac.models.runout.release import emplace_release
from serac.models.runout.retired import FLAG, NOTICE, RetiredRunRefusedError, require_retired_run
from serac.models.runout.solver import VoellmySolver, terminal_velocity
from serac.models.runout.terrain import CorridorTerrain, corridor_terrain

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "runout_range"
FROZEN = REPO / "reports" / "runout"
AOI = "lhende-khola-trishuli"
DEM_SHA256 = "c00e9032e81ea932b6b6a46a519f7b7da0399b8e559905435c486d9e879fddc3"
KERNEL = Path(__file__).with_name("runout_range_kernel.py")

ARRIVAL_DEPTH_M = 0.5
TRANSECT_HALF_WIDTH_M = 125.0
FROZEN_TIME_LIMIT_S = 3600.0
FROZEN_REPLAY_STRIDE = 3
"""Every third 60 m frozen member: 74 of 222, still spread over the Latin hypercube."""
FROZEN_KINETIC_STOP = 1.0e-3
STEPS_TOLERANCE = 1.0e-3
TIME_TOLERANCE = 5.0e-3
"""How far the kernel may be from a frozen member's step count and end time, as a fraction of the
member's. Reach must be equal. Set after the committed verification was seen: its largest
differences are 0.05 % of steps and 0.21 % of time, in runs whose reach agrees to the metre."""

BASE: dict[str, Any] = {
    "ice_fraction": 0.2,
    "release_elevation_band_m": [3800.0, 4600.0],
    "critical_shear_pa": 500.0,
}
SETTINGS: dict[str, Any] = {
    "resolution_m": 60.0,
    "cfl": 0.45,
    "dry_depth_m": 0.02,
    "max_time_s": 14400.0,
    "stop_kinetic_fraction": 1.0e-6,
}
MU = (0.001, 0.0025, 0.005, 0.01, 0.02)
VOLUME_M3 = (27.0e6, 56.0e6, 116.0e6)
ENTRAINMENT = (0.0, 1.0e-3, 1.0e-2)
XI = (500.0, 3000.0, 6000.0)
CENTRE = {"mu": 0.0025, "release_volume_m3": 56.0e6, "entrainment_coefficient": 1e-3, "xi": 1000.0}


def members() -> list[dict[str, Any]]:
    """Every run, in order. Pure function of this file and the frozen index's parameters."""

    def row(block: str, name: str, flux: str, p: dict[str, Any], s: dict[str, Any]) -> None:
        out.append(
            {
                "id": f"{block}-{name}-{flux}",
                "block": block,
                "flux": flux,
                "parameters": {**BASE, **p},
                "settings": {**SETTINGS, **s},
            }
        )

    def vector(mu: float, volume: float, ce: float, xi: float) -> dict[str, Any]:
        return {
            "mu": mu,
            "release_volume_m3": volume,
            "entrainment_coefficient": ce,
            "xi_m_s2": xi,
        }

    out: list[dict[str, Any]] = []
    c = CENTRE
    centre = vector(c["mu"], c["release_volume_m3"], c["entrainment_coefficient"], c["xi"])
    for flux in ("corrected", "production"):
        for mu in MU:
            for volume in VOLUME_M3:
                for ce in ENTRAINMENT:
                    name = f"mu{mu:g}-v{volume / 1e6:g}-ce{ce:g}"
                    row("A", name, flux, vector(mu, volume, ce, c["xi"]), {})
        for mu in MU:
            for xi in XI:
                p = vector(mu, c["release_volume_m3"], c["entrainment_coefficient"], xi)
                row("X", f"mu{mu:g}-xi{xi:g}", flux, p, {})
        row("N", "cfl0.225", flux, centre, {"cfl": 0.225})
        row("N", "vmax300", flux, centre, {"max_velocity_m_s": 300.0})
        row("N", "dry0.005", flux, centre, {"dry_depth_m": 0.005})
        row("N", "res30", flux, centre, {"resolution_m": 30.0})
    for flux in ("corrected", "production"):
        for r in frozen_rows()[::FROZEN_REPLAY_STRIDE]:
            row("F", r["run_id"], flux, r["parameters"], {})
    return out


def frozen_rows() -> list[dict[str, Any]]:
    lines = (FROZEN / "ensemble_index.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    return sorted((r for r in rows if r["resolution_m"] == 60.0), key=lambda r: r["index"])


def design() -> dict[str, Any]:
    return {
        "solver_version": SOLVER_VERSION,
        "kernel_sha256": hashlib.sha256(KERNEL.read_bytes()).hexdigest(),
        "dem_sha256": DEM_SHA256,
        "arrival_depth_m": ARRIVAL_DEPTH_M,
        "transect_half_width_m": TRANSECT_HALF_WIDTH_M,
        "members": members(),
    }


def terrain(resolution_m: float) -> CorridorTerrain:
    """The corridor terrain on the DEM this study froze, whatever the current default is."""
    ground = corridor_terrain(REPO, aoi_id=AOI, resolution_m=resolution_m, dem_sha256=DEM_SHA256)
    if ground.side_outlet_mask is not None or ground.extension_mask is not None:
        raise ValueError(
            "this study reads reach and arrivals over the whole domain and closes the edge, so it "
            "cannot use a bed with side outlets or added ground"
        )
    return ground


_CACHE: dict[float, CorridorTerrain] = {}


def simulate(member: dict[str, Any]) -> dict[str, Any]:
    import runout_range_kernel as kernel

    p = VoellmyParameters.model_validate(member["parameters"])
    s = SolverSettings.model_validate(member["settings"])
    if s.resolution_m not in _CACHE:
        _CACHE[s.resolution_m] = terrain(s.resolution_m)
    ground = _CACHE[s.resolution_m]
    chainage = np.asarray(ground.chainage_m, dtype=np.float64)
    release = emplace_release(ground, p)
    solver = VoellmySolver(  # used for its derived fields; its `run` is not called
        bed=np.asarray(ground.elevation, dtype=np.float64),
        domain_mask=ground.domain_mask,
        outflow_mask=ground.outflow_mask,
        erodible_depth=np.asarray(ground.erodible_depth, dtype=np.float64),
        parameters=p,
        settings=s,
    )
    started = time.perf_counter()
    (
        depth, max_depth, max_speed, wet_at, deep_at, t_end, steps, reason,
        entrained, outflow, repaired, clip_steps, clip_last, floor_steps, trace,
    ) = kernel.solve(
        np.ascontiguousarray(release.depth, dtype=np.float64), solver.bed, solver.mask,
        solver.outflow, solver.erodible0, solver.cos_theta, chainage, solver.dx, GRAVITY,
        p.mu, p.xi_m_s2, p.entrainment_coefficient, p.critical_shear_pa, p.bulk_density,
        s.cfl, s.dry_depth_m, s.max_time_s, s.max_steps, s.min_dt_s, s.max_velocity_m_s,
        s.stop_kinetic_fraction, ARRIVAL_DEPTH_M, 10.0, member["flux"] == "corrected",
    )  # fmt: skip
    wall = time.perf_counter() - started
    area = solver.cell_area
    supplied = release.emplaced_volume_m3 + entrained + repaired
    accounted = float(depth.sum()) * area + outflow

    def reach(field: Any, until: float) -> float:
        hit = np.isfinite(field) & (field <= until)
        return float(chainage[hit].max()) / 1000.0 if hit.any() else 0.0

    arrivals: dict[str, float | None] = {}
    frame = load_frame(REPO / "data" / "aoi" / AOI, ground.grid.epsg, half_width_m=1500.0)
    for tr in transect_chainages(REPO / "data" / "aoi" / AOI, frame):
        near = np.abs(chainage - tr.frame_chainage_m) <= TRANSECT_HALF_WIDTH_M
        seen = deep_at[ground.domain_mask & near]
        seen = seen[np.isfinite(seen)]
        arrivals[tr.transect_id] = round(float(seen.min()) / 60.0, 3) if seen.size else None

    stop = next((q[0] for q in trace if q[0] > 60.0 and q[2] < FROZEN_KINETIC_STOP * q[3]), None)
    last_hour = [q[1] for q in trace if q[0] >= t_end - 600.0]
    return {
        "id": member["id"],
        "block": member["block"],
        "flux": member["flux"],
        "parameters": member["parameters"],
        "settings": member["settings"],
        "arrival_min": arrivals,
        "reach_km": round(reach(deep_at, math.inf), 3),
        "reach_wet_km": round(reach(wet_at, math.inf), 3),
        "reach_km_at_3600s": round(reach(deep_at, FROZEN_TIME_LIMIT_S), 3),
        "frozen_kinetic_stop_s": None if stop is None else round(stop, 1),
        "reach_km_at_kinetic_stop": None if stop is None else round(reach(deep_at, stop), 3),
        "front_moving_at_end": bool(last_hour and max(last_hour) - last_hour[0] > 60.0),
        "end_time_s": round(t_end, 1),
        "stop_reason": kernel.STOP_REASONS[reason],
        "steps": steps,
        "max_depth_m": round(float(max_depth.max()), 2),
        "max_speed_m_s": round(float(max_speed.max()), 2),
        "velocity_clipped_steps": clip_steps,
        "velocity_clipped_until_s": round(clip_last, 1),
        "dt_floor_steps": floor_steps,
        "entrained_m3": round(entrained, 1),
        "outflow_m3": round(outflow, 1),
        "repaired_m3": repaired,
        "mass_relative_error": (accounted - supplied) / supplied,
        "release_shortfall": release.shortfall_fraction,
        "wall_s": round(wall, 1),
    }


def channel_ratio(width_m: int, dx: float, corrected: bool) -> dict[str, Any]:
    """Uniform flow in a straight 2% channel between 200 m dry banks, against the analytic speed."""
    import runout_range_kernel as kernel

    slope, depth, mu, xi, seconds = 0.02, 10.0, 0.0025, 1000.0, 400.0
    n, cells = int(36000 / dx), round(width_m / dx)
    x = np.arange(n) * dx
    channel = np.zeros(cells + 6, dtype=bool)
    channel[3 : 3 + cells] = True
    bed = np.repeat((3000.0 - slope * x)[None, :], cells + 6, axis=0)
    bed[~channel] += 200.0
    mask = np.ones_like(bed, dtype=bool)
    mask[[0, -1], :] = False
    mask[:, 0] = False
    outflow = np.zeros_like(mask)
    outflow[channel, -2] = True
    h = np.zeros_like(bed)
    h[channel, 1:-1] = depth
    cos = np.full_like(h, 1.0 / math.hypot(1.0, slope))
    result = kernel.solve(
        h, bed, mask, outflow, np.zeros_like(h), cos, np.repeat(x[None, :], cells + 6, axis=0),
        dx, GRAVITY, mu, xi, 0.0, 500.0, 2300.0, 0.45, 0.02, seconds, 400_000, 1e-4, 120.0,
        0.0, ARRIVAL_DEPTH_M, 60.0, corrected,
    )  # fmt: skip
    speed = float(result[2][channel, n // 2].mean())
    analytic = terminal_velocity(depth, math.atan(slope), mu, xi)
    return {
        "width_m": width_m,
        "dx_m": dx,
        "flux": "corrected" if corrected else "production",
        "peak_speed_m_s": round(speed, 3),
        "analytic_m_s": round(analytic, 3),
        "ratio": round(speed / analytic, 3),
    }


def production_channel_ratio(width_m: int, dx: float) -> dict[str, Any]:
    """The same channel through the production `VoellmySolver`, discharge-weighted final speed."""
    slope, depth = 0.02, 10.0
    p = VoellmyParameters(
        release_volume_m3=1.0,
        ice_fraction=0.2,
        release_elevation_band_m=(0.0, 1.0),
        entrainment_coefficient=0.0,
        mu=0.0025,
        xi_m_s2=1000.0,
    )
    n, cells = int(36000 / dx), round(width_m / dx)
    channel = np.zeros(cells + 6, dtype=bool)
    channel[3 : 3 + cells] = True
    bed = np.repeat((3000.0 - slope * dx * np.arange(n))[None, :], cells + 6, axis=0)
    bed[~channel] += 200.0
    mask = np.ones_like(bed, dtype=bool)
    mask[[0, -1], :] = False
    mask[:, 0] = False
    outflow = np.zeros_like(mask)
    outflow[channel, -1] = True
    h = np.zeros_like(bed)
    h[channel, 1:] = depth
    solver = VoellmySolver(
        bed=bed,
        domain_mask=mask,
        outflow_mask=outflow,
        erodible_depth=np.zeros_like(h),
        parameters=p,
        settings=SolverSettings(resolution_m=dx, max_time_s=400.0, stop_kinetic_fraction=0.0),
    )
    # The bank step would otherwise enter the friction angle; the idealised slope is known.
    solver.cos_theta = np.full_like(h, 1.0 / math.hypot(1.0, slope))
    solver.wave_coeff = solver.g * solver.cos_theta
    last: list[float] = [0.0]

    def observe(_t: float, _dt: float, hh: Any, u: Any, _v: Any) -> None:
        j = n // 2
        last[0] = float((hh[channel, j] * u[channel, j]).sum() / hh[channel, j].sum())

    solver.run(h, observers=[observe])
    analytic = terminal_velocity(depth, math.atan(slope), p.mu, p.xi_m_s2)
    return {
        "width_m": width_m,
        "dx_m": dx,
        "final_speed_m_s": round(last[0], 3),
        "analytic_m_s": round(analytic, 3),
        "ratio": round(last[0] / analytic, 3),
    }


def disagreement(row: dict[str, Any]) -> str | None:
    """Why one `[kernel, frozen member]` row of the verification fails, or None."""
    limits = (("reach_km", 0.0), ("steps", STEPS_TOLERANCE), ("simulated_time_s", TIME_TOLERANCE))
    for name, tolerance in limits:
        got, want = row[name]
        if abs(got - want) > tolerance * abs(want):
            return f"kernel does not reproduce {row['run_id']}: {name} {got} against {want}"
    return None


def require_verified_kernel() -> None:
    """Exit unless `kernel_verification.json` covers this kernel and every member in it agrees."""
    path = OUT / "kernel_verification.json"
    if not path.exists():
        raise SystemExit(f"{path} is missing; run `verify` first")
    record = json.loads(path.read_text(encoding="utf-8"))
    kernel_sha256 = hashlib.sha256(KERNEL.read_bytes()).hexdigest()
    if record["kernel_sha256"] != kernel_sha256:
        raise SystemExit(f"{path} verified another kernel than {KERNEL.name}; run `verify` again")
    if not record["frozen_members"]:
        raise SystemExit(f"{path} compares no frozen member")
    for row in record["frozen_members"]:
        if problem := disagreement(row):
            raise SystemExit(problem)


def verify() -> None:
    """Kernel against committed frozen members, then both fluxes against known answers."""
    import runout_range_kernel as kernel

    frozen = frozen_rows()
    by_wall = sorted(frozen, key=lambda r: r["results"]["steps"])
    picks = [by_wall[0], by_wall[60], by_wall[120], by_wall[180], by_wall[-1]]
    picks.append(max(frozen, key=lambda r: r["results"]["reach_m"]))
    template = json.loads((FROZEN / "ensemble_design.json").read_text())["settings_template"]
    rows = []
    for r in picks:
        got = simulate(
            {
                "id": r["run_id"],
                "block": "verify",
                "flux": "production",
                "parameters": r["parameters"],
                "settings": {**template, "resolution_m": 60.0},
            }
        )
        want = r["results"]
        rows.append(
            {
                "run_id": r["run_id"],
                "reach_km": [got["reach_wet_km"], round(want["reach_m"] / 1000.0, 3)],
                "steps": [got["steps"], want["steps"]],
                "simulated_time_s": [got["end_time_s"], round(want["simulated_time_s"], 1)],
                "max_depth_m": [got["max_depth_m"], round(want["max_depth_m"], 2)],
                "entrained_m3": [got["entrained_m3"], round(want["entrained_volume_m3"], 1)],
            }
        )
        if problem := disagreement(rows[-1]):
            raise SystemExit(problem)

    rng = np.random.default_rng(0)
    bed = rng.uniform(0.0, 40.0, (60, 60))
    lake = np.maximum(20.0 - bed, 0.0)
    mask = np.zeros_like(bed, dtype=bool)
    mask[2:-2, 2:-2] = True
    at_rest = {}
    for flux in ("production", "corrected"):
        q = kernel.solve(
            lake, bed, mask, np.zeros_like(mask), np.zeros_like(bed), np.ones_like(bed),
            np.zeros_like(bed), 30.0, GRAVITY, 1e-3, 1000.0, 0.0, 500.0, 2300.0, 0.45, 0.02,
            300.0, 400_000, 1e-4, 120.0, 0.0, ARRIVAL_DEPTH_M, 60.0, flux == "corrected",
        )  # fmt: skip
        volume = float((lake * mask).sum())
        at_rest[flux] = {
            "max_speed_m_s": float(q[2].max()),
            "volume_error": (float(q[0].sum()) - volume) / volume,
        }
    cases = ((60, 60.0), (120, 60.0), (120, 30.0), (300, 60.0), (300, 30.0), (600, 60.0))
    payload = {
        "notice": NOTICE,
        "disclaimer": NOT_RAVAFLOW,
        "kernel_sha256": hashlib.sha256(KERNEL.read_bytes()).hexdigest(),
        "columns": "[kernel, committed frozen member]",
        "frozen_members": rows,
        "lake_at_rest": at_rest,
        "channel_production_solver": [production_channel_ratio(w, dx) for w, dx in cases],
        "channel_kernel_corrected": [channel_ratio(w, dx, True) for w, dx in cases],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "kernel_verification.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))  # noqa: T201


def freeze() -> None:
    path = OUT / "design.json"
    if path.exists():
        raise SystemExit(f"{path} exists; a frozen design is not overwritten")
    payload = design()
    OUT.mkdir(parents=True, exist_ok=True)
    payload["design_hash"] = stable_hash({k: v for k, v in payload.items() if k != "design_hash"})
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    print(payload["design_hash"], len(payload["members"]), "members")  # noqa: T201


def run(workers: int) -> None:
    require_verified_kernel()
    frozen = json.loads((OUT / "design.json").read_text())
    if stable_hash(design()) != frozen["design_hash"]:
        raise SystemExit("the design, the kernel or the solver version moved since the freeze")
    path = OUT / "results.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(line)["id"] for line in path.read_text().splitlines() if line}
    pending = [m for m in frozen["members"] if m["id"] not in done]
    started = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool, path.open("a", encoding="utf-8") as out:
        futures = [pool.submit(simulate, m) for m in pending]
        for i, future in enumerate(as_completed(futures), 1):
            row = {**future.result(), "notice": NOTICE}
            out.write(json.dumps(row, sort_keys=True) + "\n")
            out.flush()
            if i % 10 == 0 or i == len(pending):
                minutes = (time.perf_counter() - started) / 60.0
                print(f"{i}/{len(pending)} {minutes:.1f} min", flush=True)  # noqa: T201


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "freeze", "run"))
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument(
        FLAG, dest="retired", action="store_true", help="Required by `verify` and `run`."
    )
    args = parser.parse_args(argv)
    if args.command == "freeze":  # writes the design and runs no flow
        freeze()
        return
    try:
        require_retired_run(args.retired)
    except RetiredRunRefusedError as exc:
        raise SystemExit(str(exc)) from exc
    if args.command == "run":
        run(args.workers)
    else:
        verify()


if __name__ == "__main__":
    main()
