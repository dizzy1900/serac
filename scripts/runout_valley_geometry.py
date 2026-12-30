"""How much of the Langtang path lies where the runout solver is slow (gap 109): terrain only.

Reads two files of the Langtang event pack, its path and its 60 m terrain, and nothing else of it.
**No model is run and no arrival, depth or reach is read.** At stations along the path it measures
the valley's direction against the grid, the slope of its floor, the width of the floor in cells and
the steepness of the sides, and applies the rule of `scripts/runout_v_valleys.py` to them:

    a thalweg drawn in cells has false pits where  side * tan(turn) > slope,

`turn` being the angle to the nearest grid axis or diagonal, and where the floor is too narrow to
hold the staircase. It also measures the pits that the terrain has.

The pack is committed on the branch of pull request 39, not here, so give the folder it is in:

    git show origin/claude/langtang-pack-a27f51:PATH > DIR/NAME      # for each of the two files
    python scripts/runout_valley_geometry.py --pack DIR
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray

from serac.models.runout.connectivity import flood

ROOT = Path(__file__).resolve().parents[1]
F64 = NDArray[np.float64]
SHA256 = {
    "path.csv": "275b23c40720863b32bcef6ab7c46e371525791e001edc0664c5dbbc4b6b9fd6",
    "terrain_glo30.tif": "5d0e471c9dbe49eaa38fa4c100f6f04c58fd4dddf79f3c27e903527d5ff6380c",
}
CELL = 60.0
STATION_M = 250.0
LOW_M, HIGH_M = 10.0, 40.0
"""Heights above the floor at which the valley's width is read. The sides are the slope between."""
REACH_M = 1500.0
CHORDS_M = (960.0, 480.0, 1920.0)
"""Length of path that a direction is read over. The first is reported, the others are a check."""
SLOPE_M = 2000.0
"""Length of path that the slope of the floor is read over, on the level that drains."""
PIT_M = 1.0
"""False pits at least this deep make a reach slow: `runout_v_valleys.py` has what they do."""
SECTIONS = ((0.0, 10.0), (10.0, 40.0), (40.0, 70.0), (70.0, 108.1))


def turn(angle: float) -> tuple[float, float]:
    """Angle to the nearest grid axis (0 to 45) and to the nearest axis or diagonal (0 to 22.5)."""
    from_axis = abs((angle + 45.0) % 90.0 - 45.0)
    return from_axis, min(from_axis, 45.0 - from_axis)


def half_width(offsets: F64, heights: F64, level: float) -> float | None:
    """How far from the axis the ground first stands `level` above the floor. None if never."""
    above = np.flatnonzero(heights >= level)
    if above.size == 0:
        return None
    k = int(above[0])
    if k == 0:
        return 0.0
    rise = heights[k] - heights[k - 1]
    return float(offsets[k - 1] + (level - heights[k - 1]) / rise * (offsets[k] - offsets[k - 1]))


INSIDE = (np.arange(6) + 0.5) / 6 - 0.5


@cache
def drawn_pit(from_axis: float, slope: float, side: float, floor: float, dx: float) -> float:
    """Deepest false pit, m, of a straight valley with these numbers, averaged to cells of `dx`.

    The axis runs at one place on the grid only; `scripts/runout_v_valleys.py` moves it.
    """
    c, s = math.cos(math.radians(from_axis)), math.sin(math.radians(from_axis))
    n = 48
    x, y = np.meshgrid((np.arange(n) + 0.5) * dx, (np.arange(-6, n) + 0.37) * dx)
    along, across = x * c + y * s, y * c - x * s
    away = np.abs(across)
    bed = np.zeros_like(x)
    for i in INSIDE:
        for j in INSIDE:
            off = np.abs(across + (j * c - i * s) * dx) - floor / 2.0
            bed += side * np.maximum(off, 0.0) - (along + (i * c + j * s) * dx) * slope
    bed /= INSIDE.size**2
    mask = away < max(4.0 * dx, floor)
    end = along[mask].max()
    seeds = mask & (along > end - 6 * dx) & (away < max(dx, floor / 2.0))
    filled, _ = flood(bed, mask, seeds, 0.0, neighbours=8)
    way = mask & (along > 4 * dx) & (along < end - 10 * dx)
    return float(np.where(way, filled - bed, 0.0).max())


def pit_at(row: dict[str, Any], dx: float, *, narrow: bool, turned: float = 0.0) -> float:
    """`drawn_pit` of a station's valley, `turned` degrees against the grid it was measured on.

    The terrain cannot tell a floor under one of its cells from none. `narrow` takes such a floor
    for none, which is the upper bound; without it the reading is taken as it is.
    """
    from_axis, _ = turn(row["heading_deg"] - turned)
    floor = 0.0 if narrow and row["floor_m"] < CELL else row["floor_m"]
    return drawn_pit(
        float(round(from_axis)),
        max(round(row["slope"] * 500) / 500, 0.0),
        max(round(row["side"] * 20) / 20, 0.05),
        round(floor / 10) * 10.0,
        dx,
    )


def stations(path: F64, terrain: Any, chord: float) -> list[dict[str, Any]]:
    z = terrain.read(1).astype(np.float64)
    west, north = terrain.bounds.left, terrain.bounds.top
    chainage, level, px, py = path[:, 0], path[:, 1], path[:, 2], path[:, 3]

    def ground(x: F64, y: F64) -> F64:
        """The terrain between cell centres, straight from one to the next."""
        c = np.clip((x - west) / CELL - 0.5, 0, z.shape[1] - 1.001)
        r = np.clip((north - y) / CELL - 0.5, 0, z.shape[0] - 1.001)
        i, j = r.astype(int), c.astype(int)
        fr, fc = r - i, c - j
        top = z[i, j] * (1 - fc) + z[i, j + 1] * fc
        low = z[i + 1, j] * (1 - fc) + z[i + 1, j + 1] * fc
        return np.asarray(top * (1 - fr) + low * fr)

    found = []
    for at in np.arange(chord / 2, chainage[-1] - chord / 2, STATION_M):
        ends = np.array([at - chord / 2, at + chord / 2])
        x0, x1 = np.interp(ends, chainage, px)
        y0, y1 = np.interp(ends, chainage, py)
        straight = math.hypot(x1 - x0, y1 - y0)
        e, n = (x1 - x0) / straight, (y1 - y0) / straight
        reach = np.clip([at - SLOPE_M / 2, at + SLOPE_M / 2], chainage[0], chainage[-1])
        ground_run = math.hypot(
            *(float(np.diff(np.interp(reach, chainage, q))[0]) for q in (px, py))
        )
        fall = float(-np.diff(np.interp(reach, chainage, level))[0])
        x, y = np.interp(at, chainage, px), np.interp(at, chainage, py)
        across = np.arange(-REACH_M, REACH_M + 1.0, 10.0)
        section = ground(x - n * across, y + e * across)
        near = np.abs(across) <= 2 * CELL
        middle = int(np.flatnonzero(near)[np.argmin(section[near])])
        offsets = np.arange(across.size) * 10.0
        sides = []
        for part in (section[middle:], section[middle::-1]):
            part = part - section[middle]
            sides.append([half_width(offsets, part, h) for h in (LOW_M, HIGH_M)])
        row: dict[str, Any] = {"chainage_m": float(at)}
        row["heading_deg"] = math.degrees(math.atan2(n, e))
        row["angle_from_axis_deg"], row["turn_deg"] = turn(row["heading_deg"])
        row["slope"] = fall / ground_run
        if None in sides[0] or None in sides[1]:
            raise ValueError(f"no valley side within {REACH_M:.0f} m at {at:.0f} m")
        else:
            low = sides[0][0] + sides[1][0]
            high = sides[0][1] + sides[1][1]
            side = 2.0 * (HIGH_M - LOW_M) / max(high - low, 1.0)
            row |= {"side": side, "width_10m": low, "floor_m": max(low - 2.0 * LOW_M / side, 0.0)}
        found.append(row)
    return found


def share(yes: Any) -> float:
    return round(float(np.mean(yes)), 3)


def spread(values: list[float]) -> list[float]:
    return [round(float(q), 3) for q in np.percentile(values, [10, 50, 90])]


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "stations": len(rows),
        "p10_p50_p90": {
            key: spread([r[key] for r in rows])
            for key in ("angle_from_axis_deg", "turn_deg", "slope", "side", "floor_m", "width_10m")
        },
        "floor_reads_under_one_60m_cell": share([r["floor_m"] < CELL for r in rows]),
        "rule_side_tan_turn_over_slope": share(
            [r["side"] * math.tan(math.radians(r["turn_deg"])) > r["slope"] for r in rows]
        ),
    }
    for dx in (60.0, 30.0):
        floors = [r["floor_m"] / dx for r in rows]
        out[f"cells_{dx:.0f}m"] = {
            "floor_in_cells_p10_p50_p90": spread(floors),
            "floor_under_two_cells": share([f < 2.0 for f in floors]),
            "slow_floor_as_read": share([pit_at(r, dx, narrow=False) >= PIT_M for r in rows]),
            "slow_narrow_floors_as_none": share(
                [pit_at(r, dx, narrow=True) >= PIT_M for r in rows]
            ),
        }
    return out


def hollows(path: F64, z: F64, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The closed hollows of the committed terrain on the path: the draining level less ground."""
    cells = path[:, 4].astype(int), path[:, 5].astype(int)
    depth = path[:, 1] - z[cells]
    step = np.gradient(path[:, 0])
    at = np.array([r["chainage_m"] for r in rows])
    nearest = np.abs(path[:, 0][:, None] - at).argmin(axis=1)
    side = np.interp(path[:, 0], at, [r["side"] for r in rows])
    rule = np.array([r["side"] * math.tan(math.radians(r["turn_deg"])) > r["slope"] for r in rows])[
        np.abs(path[:, 0][:, None] - at).argmin(axis=1)
    ]
    slow = np.array([pit_at(r, CELL, narrow=True) >= PIT_M for r in rows])[nearest]
    far = path[:, 0] >= 10e3
    deep = depth >= PIT_M
    starts = np.flatnonzero(deep & ~np.append(False, deep[:-1]))
    ends = np.flatnonzero(deep & ~np.append(deep[1:], False))
    most = np.array([depth[a : b + 1].max() for a, b in zip(starts, ends, strict=True)])
    could = np.array(
        [0.5 * CELL * side[a : b + 1].max() for a, b in zip(starts, ends, strict=True)]
    )
    return {
        "share_of_path_in_hollows": round(float(step[deep].sum() / step.sum()), 3),
        "by_section_km": {
            f"{lo:g}-{hi:g}": round(float(step[deep & m].sum() / step[m].sum()), 3)
            for lo, hi in SECTIONS
            for m in [(path[:, 0] >= lo * 1e3) & (path[:, 0] < hi * 1e3)]
        },
        "share_where_the_rule_holds": round(float(step[deep & rule].sum() / step[rule].sum()), 3),
        "share_where_it_does_not": round(float(step[deep & ~rule].sum() / step[~rule].sum()), 3),
        "share_where_the_path_is_slow_beyond_10_km": round(
            float(step[deep & slow & far].sum() / step[slow & far].sum()), 3
        ),
        "share_where_it_is_not_beyond_10_km": round(
            float(step[deep & ~slow & far].sum() / step[~slow & far].sum()), 3
        ),
        "hollows": int(starts.size),
        "depth_m_p10_p50_p90": spread(list(most)),
        "deepest_m": round(float(most.max()), 1),
        "deeper_than_a_staircase_can_make": share(most > could),
    }


class Drawn:
    """A straight valley averaged to 60 m cells, read as the terrain file is."""

    def __init__(self, angle: float, slope: float, side: float, floor: float) -> None:
        cells, parts = 170, 10
        fine = (np.arange(cells * parts) + 0.5) * CELL / parts
        x, y = np.meshgrid(fine, cells * CELL - fine)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        away = np.abs((y - 1200) * c - (x - 1200) * s)
        ground = 3000.0 - ((x - 1200) * c + (y - 1200) * s) * slope
        ground += side * np.maximum(away - floor / 2.0, 0.0)
        self.z = ground.reshape(cells, parts, cells, parts).mean(axis=(1, 3))
        self.bounds = rasterio.coords.BoundingBox(0.0, 0.0, cells * CELL, cells * CELL)
        run = np.arange(0.0, 7000.0, CELL)
        self.path = np.c_[run, 3000.0 - run * slope, 1200 + run * c, 1200 + run * s]

    def read(self, band: int) -> F64:
        return self.z


def calibration() -> list[dict[str, Any]]:
    """What the measurement reads in valleys whose floor and sides are known."""
    out = []
    for side in (0.3, 0.6, 1.0):
        for floor in (0.0, 30.0, 60.0, 120.0):
            read = []
            for angle in (0.0, 10.0, 20.0, 30.0, 45.0):
                drawn = Drawn(angle, 0.03, side, floor)
                rows = stations(drawn.path, drawn, CHORDS_M[0])
                read.append([float(np.median([r[k] for r in rows])) for k in ("floor_m", "side")])
            floors, sides = zip(*read, strict=True)
            out.append(
                {
                    "side": side,
                    "floor_m": floor,
                    "floor_read_m": [round(min(floors)), round(max(floors))],
                    "side_read": [round(min(sides), 2), round(max(sides), 2)],
                }
            )
    return out


def read_pack(folder: Path) -> tuple[F64, rasterio.io.DatasetReader]:
    for name, expected in SHA256.items():
        found = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if found != expected:
            raise ValueError(f"{name} is {found[:12]}..., not the file this was measured on")
    with (folder / "path.csv").open(encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    return np.array(rows[1:], dtype=np.float64), rasterio.open(folder / "terrain_glo30.tif")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("--pack", type=Path, required=True)
    path, terrain = read_pack(parser.parse_args().pack)
    if terrain.res != (CELL, CELL):
        raise ValueError(f"the terrain has cells of {terrain.res}, not {CELL} m")
    chords = {chord: stations(path, terrain, chord) for chord in CHORDS_M}
    rows = chords[CHORDS_M[0]]
    turned = {
        t: share([pit_at(r, 60.0, narrow=True, turned=float(t)) >= PIT_M for r in rows])
        for t in range(0, 90, 10)
    }
    report = {
        "provenance": "derived",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "scripts/runout_valley_geometry.py",
        "note": "Terrain geometry only. No model was run; no arrival, depth or reach was read.",
        "inputs_sha256": SHA256,
        "inputs_committed_on": "claude/langtang-pack-a27f51 (pull request 39)",
        "terrain": "Copernicus DEM GLO-30, averaged to 60 m. Produced using Copernicus WorldDEM-30 "
        "(c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under "
        "COPERNICUS by the European Union and ESA; all rights reserved.",
        "station_every_m": STATION_M,
        "direction_read_over_m": CHORDS_M[0],
        "slow_means": f"a straight valley of the station's shape, averaged to cells, has false "
        f"pits of {PIT_M:g} m or more",
        "what_the_measurement_reads_in_known_valleys": calibration(),
        "path": summary(rows),
        "sections_km": {
            f"{lo:g}-{hi:g}": summary([r for r in rows if lo * 1e3 <= r["chainage_m"] < hi * 1e3])
            for lo, hi in SECTIONS
        },
        "with_directions_read_over_m": {
            f"{chord:g}": {k: v for k, v in summary(chords[chord]).items() if k != "p10_p50_p90"}
            for chord in CHORDS_M[1:]
        },
        "slow_if_pits_of_this_depth_count_m": {
            f"{least:g}": {
                f"cells_{dx:.0f}m": [
                    share([pit_at(r, dx, narrow=narrow) >= least for r in rows])
                    for narrow in (False, True)
                ]
                for dx in (60.0, 30.0)
            }
            for least in (0.5, 1.0, 2.0, 5.0)
        },
        "slow_at_60m_if_the_grid_is_turned_by_deg": turned,
        "hollows_in_the_60m_terrain": hollows(path, terrain.read(1).astype(np.float64), rows),
    }
    out = ROOT / "reports" / "v_valleys" / "langtang_geometry.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")  # noqa: T201


if __name__ == "__main__":
    main()
