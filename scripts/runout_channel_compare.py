"""The same ideal channels in D-Claw and in the study kernel. A supplement. NOT r.avaflow.

    PYTHONPATH=scripts uv run python scripts/runout_channel_compare.py make <dir>
    # then, for each case folder, in a D-Claw container with the folder mounted at /work:
    #   CASE=water python runout_dclaw_case.py run && xdclaw
    #   (with `tfinal` 600 instead of 3600)
    PYTHONPATH=scripts uv run --with numba python scripts/runout_channel_compare.py read <dir>

Uniform water flow, 10 m deep, Manning 0.03 (`xi` 2394 at that depth), 0.6 m of fall per cell,
200 m dry banks. `straight` channels follow the grid. `stair` channels run diagonally, as a gorge
does on a raster, so the flow turns a corner at every cell.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

from serac.models.runout.params import GRAVITY

DX, DEPTH, FALL, SECONDS = 60.0, 10.0, 0.6, 600.0
XI = DEPTH ** (1.0 / 3.0) / 0.03**2
CASES = (("straight", 1), ("straight", 2), ("straight", 5), ("stair", 1), ("stair", 3))


def geometry(kind: str, cells: int) -> tuple[Any, Any, Any, float]:
    """Bed, channel mask, cells of path from the top, and the slope along the channel."""
    if kind == "straight":
        rows, cols = np.mgrid[0 : cells + 60, 0:400]
        channel = (rows >= 30) & (rows < 30 + cells)
        path, slope = cols * 1.0, FALL / DX
    else:
        rows, cols = np.mgrid[0:300, 0:300]
        channel = (cols - rows >= 0) & (cols - rows <= cells)
        path, slope = (rows + cols) * 1.0, FALL * math.sqrt(2.0) / DX
    bed = 3000.0 - FALL * path
    return np.where(channel, bed, bed + 200.0), channel, path, slope


def make(out: Path) -> None:
    import runout_dclaw_case as dclaw

    def fine(z: Any) -> Any:
        return np.repeat(np.repeat(z, dclaw.FINE, 0), dclaw.FINE, 1)

    d = DX / dclaw.FINE
    for kind, cells in CASES:
        bed, channel, _, _ = geometry(kind, cells)
        folder = out / f"{kind}{cells}"
        folder.mkdir(parents=True, exist_ok=True)
        dclaw.write_tt3(folder / "bed.tt3", fine(dclaw.undo_averaging(bed)), d / 2, d / 2, d)
        depth = fine(np.where(channel, DEPTH, 0.0))
        dclaw.write_tt3(folder / "depth.tt3", depth, d / 2, d / 2, d)
        spec = {"x0": 0.0, "y0": 0.0, "nx": bed.shape[1], "ny": bed.shape[0]}
        (folder / "case.json").write_text(json.dumps(spec))


def dclaw_fields(path: Path, shape: tuple[int, int]) -> Any:
    """Depth and both momenta from D-Claw's ASCII patches, north-up."""
    out = np.zeros((3, *shape))
    lines = [q for q in path.read_text().split("\n") if q.strip()]
    n = 0
    while n < len(lines):
        head = [float(q.split()[0]) for q in lines[n : n + 8]]
        mx, my, i0, j0 = int(head[2]), int(head[3]), round(head[4] / DX), round(head[5] / DX)
        n += 8
        for k in range(mx * my):
            row = shape[0] - 1 - (j0 + k // mx)
            out[:, row, i0 + k % mx] = [float(q) for q in lines[n + k].split()[:3]]
        n += mx * my
    return out


def serac_speed(kind: str, cells: int, corrected: bool) -> float:
    """Mean speed from the volume that leaves the upper 70% of the channel in the last 100 s."""
    import runout_range_kernel as kernel

    bed, channel, path, slope = geometry(kind, cells)
    mask, outflow = np.zeros_like(channel), np.zeros_like(channel)
    mask[1:-1, 1:-1] = True  # the kernel never updates border cells, so they must be walls
    channel = channel & mask
    outflow[:, -2] = channel[:, -2]
    if kind == "stair":
        outflow[-2] = channel[-2]
    cos = np.full_like(bed, 1.0 / math.hypot(1.0, slope))
    cut = 0.7 * path[channel].max()
    volumes = []
    for until in (SECONDS - 100.0, SECONDS):
        result = kernel.solve(
            np.where(channel, DEPTH, 0.0), bed, mask, outflow, np.zeros_like(bed), cos, path * DX,
            DX, GRAVITY, 0.0, XI, 0.0, 500.0, 1000.0, 0.45, 0.02, until, 400_000, 1e-4, 120.0,
            0.0, 0.5, 60.0, corrected,
        )  # fmt: skip
        volumes.append(float(result[0][path <= cut].sum()) * DX * DX)
    depth = float(result[0][channel & (np.abs(path - cut) <= 1.5)].mean())
    if abs(depth - DEPTH) > 1.0:
        return math.nan  # not uniform flow, so there is no speed to compare
    width = cells * DX if kind == "straight" else (cells + 1) * DX / math.sqrt(2.0)
    return (volumes[0] - volumes[1]) / 100.0 / (depth * width)


def read(out: Path) -> None:
    rows = []
    for kind, cells in CASES:
        bed, channel, path, slope = geometry(kind, cells)
        h, hu, hv = dclaw_fields(out / f"{kind}{cells}" / "fort.q0001", bed.shape)
        at = channel & (np.abs(path - 0.7 * path[channel].max()) <= 1.5)
        speeds = {
            "analytic": math.sqrt(XI * DEPTH * math.sin(math.atan(slope))),
            "dclaw": float(np.hypot(hu, hv)[at].sum() / h[at].sum()),
            "corrected": serac_speed(kind, cells, True),
            "production": serac_speed(kind, cells, False),
        }
        clean = {k: None if math.isnan(v) else round(v, 2) for k, v in speeds.items()}
        rows.append({"channel": kind, "cells_wide": cells, "speed_m_s": clean})
    print(json.dumps(rows, indent=1))  # noqa: T201


if __name__ == "__main__":
    {"make": make, "read": read}[sys.argv[1]](Path(sys.argv[2]))
