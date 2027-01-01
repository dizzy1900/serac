"""What a member of the registered design costs at 60, 30 and 15 m cells, on a made-up valley.

Section 5 of `reports/runout/CELL_SIZE_PLAN.md`. The valley is the made-up one of
`runout_benchmark_cost.py` with the size of the corridor. It is not the corridor: its bends, its
slopes and its walls are invented. The members are those of the registered design with its own
settings, so they run for six hours and are **not** stopped when they come to rest.

**What is kept of a run: processor time, steps, counts of wet cells, memory and bytes.** No map,
depth, arrival or reach is printed or recorded. The states that start the pieces stay in DIR.

    nice -n 19 python scripts/runout_cell_cost.py whole  --work DIR --cells 60 [--form confined]
    nice -n 19 python scripts/runout_cell_cost.py pieces --work DIR --cells 30
    nice -n 19 python scripts/runout_cell_cost.py bytes  --work DIR

`whole` runs members to the end and keeps their state at seven moments. `pieces` lays such a state
on cells half the size, runs on until it has settled, times it, and keeps the new state for the
next size. Both skip what is in DIR already.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import statistics
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parent))

import runout_benchmark_cost as bench
import runout_timing_sweep as sweep

from serac.benchmark.emplace import scale_to_volume
from serac.benchmark.protocol import TARGET_EVENT
from serac.benchmark.simulate import Site
from serac.models.runout import solver_kernel
from serac.models.runout.design_v2 import HORIZON_S, block, block_indices, member, member_values
from serac.models.runout.library import MAIN_BLOCK
from serac.models.runout.member_outcome import CorridorRecorder
from serac.models.runout.solver import VoellmySolver

F64 = NDArray[np.float64]
MOMENTS_S = (0.0, 300.0, 1200.0, 3600.0, 7200.0, 14400.0, 20700.0)
FIFTHS = 5
TO_A_FIFTH = 2
STATIONS_M = (20_000.0, 40_000.0, 60_000.0, 80_000.0)
"""Places where the recorder looks, invented: round distances along the made-up valley."""
CORRIDOR_HALF_WIDTH_M = 1500.0
"""What the recorder looks at: about 9 % of the grid, the share that the real corridor mask has."""
SETTLE_S, SETTLE_STEPS = 60.0, 200
TIMED_STEPS, TIMED_S = 50, 5.0


def chosen() -> list[int]:
    """The two most ordinary library members of each fifth of the friction range: the rule of
    `runout_timing_sweep.chosen_members`, which gives the first of them."""
    which = block(MAIN_BLOCK)
    found: dict[int, list[tuple[float, int]]] = {}
    for index in block_indices(which):
        place = sweep._unit(member_values(which.seed, index))
        within = place.pop("mu") * FIFTHS
        part = min(int(within), FIFTHS - 1)
        away = sum((x - 0.5) ** 2 for x in (within - part, *place.values()))
        found.setdefault(part, []).append((away, index))
    return [i for part in range(FIFTHS) for _, i in sorted(found[part])[:TO_A_FIFTH]]


def corridor(root: Path, cells_m: float, form: str) -> Site:
    inputs = bench.inputs_of(root, TARGET_EVENT)
    return bench.valley(inputs, bench.SHAPES_OF[TARGET_EVENT], form, 60.0 / cells_m)


class Parts:
    """Processor time inside the compiled step, which goes with the water, apart from the rest."""

    def __init__(self) -> None:
        self.kernel = 0.0
        self.recorder = 0.0
        self.aside = 0.0

    def timed(self, function: Any) -> Any:
        def wrapped(*args: Any) -> Any:
            began = time.process_time()
            out = function(*args)
            self.kernel += time.process_time() - began
            return out

        return wrapped


def set_up(site: Site, index: int, seconds: float) -> tuple[VoellmySolver, F64, CorridorRecorder]:
    _, parameters, settings = member(block(MAIN_BLOCK), index)
    settings = settings.model_copy(update={"resolution_m": site.cell_m, "max_time_s": seconds})
    initial = scale_to_volume(
        site.release_shape, parameters.release_volume_m3, site.cell_m, site.domain & ~site.edge
    )
    solver = VoellmySolver(
        bed=site.bed,
        domain_mask=site.domain,
        outflow_mask=site.edge,
        erodible_depth=site.erodible,
        parameters=parameters,
        settings=settings,
    )
    recorder = CorridorRecorder(
        chainage_m=site.chainage_m,
        river_mask=site.offset_m <= CORRIDOR_HALF_WIDTH_M,
        cell_area_m2=site.cell_m**2,
        transect_chainage_m=STATIONS_M,
        velocity_cap_m_s=settings.max_velocity_m_s,
        release_depth_m=initial,
    )
    return solver, initial, recorder


class Enough(Exception):  # noqa: N818
    """The piece has been timed for long enough."""


class Watch:
    """Counts, and cuts a run into the part before `settled` and the part after."""

    def __init__(self, parts: Parts, dry_m: float, site: Site) -> None:
        self.parts, self.dry_m, self.site = parts, dry_m, site
        self.steps = 0
        self.wet: list[int] = []
        self.far: list[list[int]] = []
        """Wet cells further than 120, 240 and 480 m from the valley line."""

    def count(self, h: F64) -> None:
        began = time.process_time()
        wet = np.flatnonzero(h > self.dry_m)
        self.wet.append(int(wet.size))
        offset = self.site.offset_m.ravel()[wet]
        self.far.append([int((offset > far).sum()) for far in (120.0, 240.0, 480.0)])
        self.parts.aside += time.process_time() - began

    def summary(self) -> dict[str, Any]:
        mean = float(np.mean(self.wet)) if self.wet else 0.0
        far = np.mean(self.far, axis=0) / mean if mean else np.zeros(3)
        return {
            "wet_cells_mean": round(mean),
            "share_of_wet_cells_beyond_120_240_480_m": [round(float(x), 4) for x in far],
        }


def save_state(path: Path, h: F64, u: F64, v: F64) -> None:
    at = np.flatnonzero(h > 0.0)
    np.savez_compressed(
        path, shape=h.shape, at=at, h=h.ravel()[at], hu=(h * u).ravel()[at], hv=(h * v).ravel()[at]
    )


def load_state(path: Path) -> tuple[F64, F64, F64]:
    with np.load(path) as stored:
        out = []
        for name in ("h", "hu", "hv"):
            a = np.zeros(tuple(stored["shape"]))
            a.ravel()[stored["at"]] = stored[name]
            out.append(a)
    return out[0], out[1], out[2]


class Yardstick:
    def __init__(self, root: Path) -> None:
        self.site, self.members = bench.small_site(root)
        bench.yardstick(self.site, self.members)

    def __call__(self) -> float:
        return round(
            statistics.median(bench.yardstick(self.site, self.members) for _ in range(3)), 4
        )


def peak_gb() -> float:
    used = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(used / (1e9 if sys.platform == "darwin" else 1e6), 2)


def timed_kernel(parts: Parts) -> Any:
    return mock.patch.multiple(
        solver_kernel,
        advance=parts.timed(solver_kernel.advance),
        fastest_wave=parts.timed(solver_kernel.fastest_wave),
    )


def whole(root: Path, work: Path, cells_m: float, form: str, indices: list[int]) -> None:
    site, yard = corridor(root, cells_m, form), Yardstick(root)
    for index in indices:
        path = work / f"whole_{form}_{cells_m:g}_{index:03d}.json"
        if path.exists():
            continue
        before = yard()
        row = {"how": "whole", "ground": form, "cells_m": cells_m, "member": index}
        row |= whole_one(site, index, work, f"{form}_{cells_m:g}_{index:03d}")
        row |= {
            "peak_memory_gb": peak_gb(),
            "yardstick_before_s": before,
            "yardstick_after_s": yard(),
            "load_average": round(os.getloadavg()[0], 1),
        }
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        say(row, skip=("curve_steps_processor_s_simulated_s",))


def whole_one(site: Site, index: int, work: Path, name: str) -> dict[str, Any]:
    """One member to the end. Its states and rasters go into files, its cost is returned."""
    parts = Parts()
    solver, initial, recorder = set_up(site, index, HORIZON_S)
    watch, due = Watch(parts, solver.s.dry_depth_m, site), list(enumerate(MOMENTS_S))[1:]
    save_state(work / f"state_{name}_0.npz", initial, 0 * initial, 0 * initial)
    curve: list[list[float]] = []
    began = time.process_time()

    def see(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        watch.steps += 1
        entered = time.process_time()
        recorder(t, dt, h, u, v)
        parts.recorder += time.process_time() - entered
        if watch.steps % 50 == 0:
            watch.count(h)
            spent = time.process_time() - began - parts.aside
            curve.append([watch.steps, spent, t, parts.kernel])
        if due and t >= due[0][1]:
            entered = time.process_time()
            save_state(work / f"state_{name}_{due.pop(0)[0]}.npz", h, u, v)
            parts.aside += time.process_time() - entered

    with timed_kernel(parts):
        result = solver.run(initial, observers=[see])
    spent = time.process_time() - began - parts.aside
    fields = (result.max_depth, result.max_speed, result.arrival_time_s, result.final_depth)
    np.savez_compressed(work / f"rasters_{name}.npz", rasters=np.stack(fields).astype(np.float32))
    at = np.linspace(0, len(curve) - 1, min(len(curve), 60)).astype(int) if curve else []
    return {
        "grid_cells": int(site.bed.size),
        "steps": watch.steps,
        "processor_s": round(spent, 2),
        "in_the_compiled_step_s": round(parts.kernel, 2),
        "in_the_recorder_s": round(parts.recorder, 2),
        **watch.summary(),
        "curve_steps_processor_s_simulated_s": [[round(x, 2) for x in curve[i]] for i in at],
    }


def piece(site: Site, index: int, state: tuple[F64, F64, F64], out: Path | None) -> dict[str, Any]:
    """Seconds of processor time per simulated second from a state laid on finer cells."""
    parts = Parts()
    solver, _, recorder = set_up(site, index, HORIZON_S)
    watch = Watch(parts, solver.s.dry_depth_m, site)
    mark: dict[str, float] = {}
    end: dict[str, float] = {}

    def see(t: float, dt: float, h: F64, u: F64, v: F64) -> None:
        watch.steps += 1
        recorder(t, dt, h, u, v)
        now = time.process_time() - parts.aside
        if not mark:
            if t >= SETTLE_S or watch.steps >= SETTLE_STEPS:
                mark.update(t=t, steps=watch.steps, spent=now, kernel=parts.kernel)
            return
        if watch.steps % 10 == 0:
            watch.count(h)
        if watch.steps - mark["steps"] >= TIMED_STEPS and now - mark["spent"] >= TIMED_S:
            end.update(t=t, steps=watch.steps, spent=now, kernel=parts.kernel)
            if out is not None:
                save_state(out, h, u, v)
            raise Enough

    h, hu, hv = state
    with timed_kernel(parts), suppress(Enough):
        solver.run(h, initial_hu=hu, initial_hv=hv, observers=[see])
    steps, simulated = end["steps"] - mark["steps"], end["t"] - mark["t"]
    spent, kernel = end["spent"] - mark["spent"], end["kernel"] - mark["kernel"]
    return {
        "steps": steps,
        "simulated_s": round(simulated, 3),
        "processor_s": round(spent, 3),
        "in_the_compiled_step_s": round(kernel, 3),
        "processor_s_per_simulated_s": spent / simulated,
        "compiled_s_per_simulated_s": kernel / simulated,
        "steps_per_simulated_s": steps / simulated,
        **watch.summary(),
    }


def finer(a: F64, k: int = 2) -> F64:
    return np.repeat(np.repeat(a, k, axis=0), k, axis=1)


def pieces(root: Path, work: Path, cells_m: float, form: str, indices: list[int]) -> None:
    site, yard = corridor(root, cells_m, form), Yardstick(root)
    for index in indices:
        for moment, at_s in enumerate(MOMENTS_S):
            path = work / f"piece_{form}_{cells_m:g}_{index:03d}_{moment}.json"
            if path.exists():
                continue
            before = yard()
            name = f"{form}_{2 * cells_m:g}_{index:03d}_{moment}.npz"
            source = work / f"state_{name}"
            if not source.exists():
                source = work / f"settled_{name}"
            state = tuple(finer(a) for a in load_state(source))
            if at_s == 0.0:  # the start is known on any grid
                _, h, _ = set_up(site, index, HORIZON_S)
                state = (h, 0 * h, 0 * h)
            found = piece(
                site, index, state, work / f"settled_{form}_{cells_m:g}_{index:03d}_{moment}.npz"
            )  # type: ignore[arg-type]
            row = {
                "how": "piece", "ground": form, "cells_m": cells_m, "member": index,
                "from": source.name.split("_")[0], "moment_s": at_s,
                "grid_cells": int(site.bed.size), **found, "peak_memory_gb": peak_gb(),
                "yardstick_before_s": before, "yardstick_after_s": yard(),
                "load_average": round(os.getloadavg()[0], 1),
            }  # fmt: skip
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            say(row)


def bytes_of(root: Path, work: Path) -> None:
    """The four rasters of each whole run, written as the ensemble writes them."""
    from types import SimpleNamespace

    import serac.models.runout.runner as runner

    for stored in sorted(work.glob("rasters_*.npz")):
        path = work / f"bytes_{stored.stem[8:]}.json"
        if path.exists():
            continue
        form, cells, index = stored.stem[8:].split("_")
        with np.load(stored) as data:
            rasters = data["rasters"]
        grid = SimpleNamespace(width=rasters.shape[2], height=rasters.shape[1], epsg=32645)
        from rasterio.transform import from_origin

        place = from_origin(0.0, 0.0, float(cells), float(cells))
        total = 0
        with mock.patch.object(runner, "to_affine", lambda g: place):  # noqa: B023
            for raster in rasters:
                target = work / "raster.tif"
                runner.write_raster(target, raster, SimpleNamespace(grid=grid))  # type: ignore[arg-type]
                total += target.stat().st_size
                target.unlink()
        row = {
            "ground": form,
            "cells_m": float(cells),
            "member": int(index),
            "rasters_bytes": total,
        }
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        say(row)


def say(row: dict[str, Any], skip: tuple[str, ...] = ()) -> None:
    sys.stdout.write(json.dumps({k: v for k, v in row.items() if k not in skip}) + "\n")
    sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("whole", "pieces", "bytes"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--cells", type=float, default=60.0)
    parser.add_argument("--form", choices=bench.SHAPES, default="confined")
    parser.add_argument("--members", default="", help="places in the list of ten, as 0,2,4")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    ten = chosen()
    if args.members:
        ten = [ten[int(i)] for i in args.members.split(",")]
    if args.what == "bytes":
        bytes_of(args.repo, args.work)
    else:
        (whole if args.what == "whole" else pieces)(
            args.repo, args.work, args.cells, args.form, ten
        )


if __name__ == "__main__":
    main()
