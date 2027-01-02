"""Run solver 0.7.0 on the flood from Teton Dam, 5 June 1976, and write what came out.

    nice -n 19 python scripts/long_flood_run.py 120 middle rough smooth early record unfilled river
    nice -n 19 python scripts/long_flood_run.py 60 middle river

Plan, pushed before this file existed: `reports/runout/LONG_FLOOD_PLAN.md`. One record a run, under
`reports/runout/long_flood/`. Everything is read from `data/fixtures/long_flood/`, so no network is
needed. The water comes in by `serac.models.runout.inflow`; the solver itself is used as it ships.

**It is NOT r.avaflow. No Langtang arrival or reach is read or used. Nothing here shows that the
solver is validated.** No number is adjusted to a measured arrival. Written by an AI agent; no
person has reviewed it.
"""

from __future__ import annotations

import json
import math
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from numpy.typing import NDArray
from scipy import ndimage

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from serac.models.runout.inflow import (  # noqa: E402
    Hydrograph,
    InflowResult,
    InflowSolver,
    Source,
    Watch,
)
from serac.models.runout.params import (  # noqa: E402
    SOLVER_VERSION,
    SolverSettings,
    VoellmyParameters,
)
from serac.models.runout.terrain import FILL_EPSILON_M, priority_flood_fill  # noqa: E402

F64 = NDArray[np.float64]
BOOL = NDArray[np.bool_]
CELLS = NDArray[np.intp]
OUT = REPO / "reports" / "runout" / "long_flood"
FIXTURES = REPO / "data" / "fixtures" / "long_flood"
BASE_M, NO_GROUND = 1300.0, 65535
FOOT, MILE, ACRE_FOOT = 0.3048, 1609.344, 1233.4818
CUBIC_FOOT = FOOT**3
WATER_MU = 1.0e-6
DRY_M = 0.02
THRESHOLDS_M = (0.1, 0.5)
HOURS = {120: 60.0, 60: 34.0}
HOURS_RIVER_60M = 28.0
"""The plan said 40 hours for four runs at 60 m. A run cost three times what was estimated, so two
are made, and they end when the front has passed the last gauge (`LONG_FLOOD.md`, section 8)."""
SPIN_UP_H = 72.0
SAMPLE_S = 300.0

PLACES: dict[str, tuple[Any, ...]] = {
    "canyon": ("floor", 453700.0, 4862950.0, 200.0),
    "teton": ("strip", 445900.0, 4863900.0, 4858500.0),
    "sugar_city": ("disc", 439980.0, 4858060.0, 800.0),
    "rexburg": ("disc", 436600.0, 4852880.0, 800.0),
    "henrys_fork": ("disc", 427230.0, 4852950.0, 200.0),
    "menan": ("disc", 421170.0, 4844910.0, 200.0),
    "roberts": ("disc", 409330.0, 4841430.0, 800.0),
    "idaho_falls": ("disc", 415580.0, 4815980.0, 200.0),
    "shelley": ("disc", 408110.0, 4807370.0, 200.0),
    "blackfoot": ("disc", 376440.0, 4775870.0, 200.0),
}
"""Where each place is, in UTM zone 12 N, metres (NAD 83). Towns: the Geographic Names Information
System. Gauges: the USGS site service (13056500, 13057000 for Menan Bridge, 13060000, 13069500).
The bridge at Idaho Falls is the Broadway crossing, 8.2 river miles above the Shelley gauge as the
report has it. The canyon point is on the floor 2.5 miles below the dam; the strip for the town of
Teton runs north and south along the eastern edge of sections 24, 25 and 36, T. 7 N., R. 40 E."""

LINES: dict[str, tuple[str, float, float, float]] = {
    "canyon": ("column", 453700.0, 4800000.0, 4871880.0),
    "teton": ("column", 445900.0, 4854000.0, 4871800.0),
    "above_idaho_falls": ("row", 4826000.0, 406000.0, 422000.0),
    "shelley": ("row", 4807370.0, 370320.0, 456720.0),
    "blackfoot": ("column", 377100.0, 4769000.0, 4783500.0),
}
"""Lines of cells from edge to edge of the corridor, so that the whole flood crosses them: along a
row (west to east) or a column (south to north). What has crossed a line is exact: the water let in
above it less the water that stands above it. The sum of the momentum along the line is kept beside
it, and is too small (`LONG_FLOOD.md`, section 6). The first runs have only that sum (no entry
`passed_m3`), and in six of them the lines at the canyon and near Shelley were too short as well
(no entry `lines`)."""
LINES_NOTE = "every line runs from edge to edge of the corridor"

DAM = (456150.0, 4861600.0)
HENRYS_FORK, SNAKE = (431000.0, 4856000.0), (427500.0, 4843500.0)
XI = {"middle": (0.035, 3.0), "rough": (0.047, 1.5), "smooth": (0.030, 6.0)}


@dataclass(frozen=True)
class Case:
    friction: str = "middle"
    inflow: str = "middle"
    filled: bool = True
    river: bool = False


CASES = {
    "middle": Case(),
    "rough": Case(friction="rough"),
    "smooth": Case(friction="smooth"),
    "early": Case(inflow="early"),
    "record": Case(inflow="record"),
    "unfilled": Case(filled=False),
    "river": Case(river=True),
}


def measured() -> dict[str, Any]:
    out: dict[str, Any] = json.loads((FIXTURES / "teton_1976.json").read_text(encoding="utf-8"))
    return out


def hours_after(breach: str, when: str) -> float:
    return (datetime.fromisoformat(when) - datetime.fromisoformat(breach)).total_seconds() / 3600.0


def xi_of(name: str) -> float:
    """`xi = h^(1/3) / n^2`: the value that equals Manning's `n` at the depth `h`."""
    n, depth = XI[name]
    return float(round(depth ** (1.0 / 3.0) / n**2))


def flood(name: str) -> Hydrograph:
    """The outflow of the reservoir, in seconds after 11:57 and m3/s. It holds 240,000 acre-feet."""
    data = measured()
    volume = data["reservoir"]["drained_acre_ft"] * ACRE_FOOT
    end = 3600.0 * hours_after(data["breach"], "1976-06-05T20:00")
    if name == "record":
        points = data["hec_hydrograph"]["points"]
        times = [3600.0 * hours_after(data["breach"], f"1976-06-05T{t}") for t, _ in points]
        raw = Hydrograph(tuple(times), tuple(q * CUBIC_FOOT for _, q in points))
        scale = volume / raw.volume_m3
        return Hydrograph(raw.times_s, tuple(q * scale for q in raw.discharge_m3_s))
    when = {"middle": "1976-06-05T13:00", "early": "1976-06-05T12:30"}[name]
    peak_s = 3600.0 * hours_after(data["breach"], when)
    peak = data["peaks"][0]["ft3_s"] * CUBIC_FOOT
    after = np.arange(0.0, end - peak_s + 1.0, 60.0)

    def fall(tau: float) -> F64:
        """From the peak to zero at the end, by an exponential that is brought down to zero."""
        last = math.exp(-after[-1] / tau)
        out: F64 = peak * (np.exp(-after / tau) - last) / (1.0 - last)
        return out

    low, high = 60.0, 1.0e5
    for _ in range(80):
        tau = 0.5 * (low + high)
        held = 0.5 * peak * peak_s + float(np.trapezoid(fall(tau), after))
        low, high = (tau, high) if held < volume else (low, tau)
    return Hydrograph(
        (0.0, *(float(t) for t in peak_s + after)), (0.0, *(float(q) for q in fall(tau)))
    )


@dataclass
class Ground:
    raw: F64
    bed: F64
    mask: BOOL
    outflow: BOOL
    dx: float
    west: float
    north: float

    def centres(self) -> tuple[F64, F64]:
        rows, cols = self.bed.shape
        x = self.west + (np.arange(cols) + 0.5) * self.dx
        y = self.north - (np.arange(rows) + 0.5) * self.dx
        return x, y

    def near(self, x: float, y: float, radius: float) -> BOOL:
        """Cells whose centre is within `radius`; always the one that holds the point."""
        cx, cy = self.centres()
        out: BOOL = np.hypot(cx[None, :] - x, cy[:, None] - y) <= radius
        out[int((self.north - y) / self.dx), int((x - self.west) / self.dx)] = True
        return out & self.mask

    def patch(self, place: tuple[Any, ...]) -> BOOL:
        kind = place[0]
        if kind == "strip":
            _, x, top, bottom = place
            cx, cy = self.centres()
            on = (np.abs(cx - x) <= 100.0) | (np.arange(cx.size) == int((x - self.west) / self.dx))
            out: BOOL = ((cy <= top) & (cy >= bottom))[:, None] & on[None, :]
            return out & self.mask
        _, x, y, radius = place
        cells = self.near(x, y, radius)
        if kind == "floor":
            cells &= self.raw <= self.raw[cells].min() + 3.0
        return cells

    def lowest(self, x: float, y: float, radius: float, count: int) -> BOOL:
        """The `count` lowest cells within `radius`."""
        cells = self.near(x, y, radius)
        limit = np.sort(self.bed[cells])[min(count, int(cells.sum())) - 1]
        return cells & (self.bed <= limit)


def ground(cell: int, filled: bool) -> Ground:
    with rasterio.open(FIXTURES / "bed_60m.tif") as source:
        stored = source.read(1)
        west, north = source.transform.c, source.transform.f
    step = cell // 60
    if step * 60 != cell:
        raise ValueError("cells are whole multiples of 60 m")
    rows, cols = stored.shape[0] // step, stored.shape[1] // step
    blocks = stored[: rows * step, : cols * step].reshape(rows, step, cols, step)
    mask = np.asarray((blocks != NO_GROUND).all(axis=(1, 3)))
    raw = np.where(mask, BASE_M + blocks.astype(np.float64).mean(axis=(1, 3)) / 100.0, np.nan)
    outflow = np.zeros_like(mask)
    last = int(np.nonzero(mask.any(axis=1))[0][-1])
    outflow[last] = mask[last]
    bed = np.where(mask, raw, 0.0)
    if filled:
        bed, reached = priority_flood_fill(bed, mask, outflow, FILL_EPSILON_M)
        mask, outflow = mask & reached, outflow & reached
    return Ground(raw, bed, mask, outflow, float(cell), west, north)


@dataclass
class Gauges:
    """What is kept of a run while it goes: first times, and levels and discharges now and then."""

    land: Ground
    start: F64
    sources: list[Source] = field(default_factory=list)
    first: dict[str, list[F64]] = field(default_factory=dict)
    cells: dict[str, tuple[CELLS, CELLS]] = field(default_factory=dict)
    rise: dict[str, F64] = field(default_factory=dict)
    series: list[list[float]] = field(default_factory=list)
    peak: dict[str, list[float]] = field(default_factory=dict)
    above: dict[str, BOOL] = field(default_factory=dict)
    passed: list[list[float]] = field(default_factory=list)
    at_first: dict[str, float] = field(default_factory=dict)
    due: float = 0.0
    told: float = 0.0

    def __post_init__(self) -> None:
        for name, place in PLACES.items():
            r, c = np.nonzero(self.land.patch(place))
            self.cells[name] = (r, c)
            self.first[name] = [np.full(r.size, np.nan) for _ in THRESHOLDS_M]
            self.rise[name] = np.zeros(r.size)
        self.peak = {name: [0.0, 0.0] for name in LINES}
        x, y = self.land.centres()
        self.lines: dict[str, tuple[str, int, int, int]] = {}
        for name, (kind, at, low, high) in LINES.items():
            along, across = (x, self.land.north - at) if kind == "row" else (y, at - self.land.west)
            on = np.nonzero((along >= low) & (along <= high))[0]
            self.lines[name] = (kind, int(across / self.land.dx), int(on[0]), int(on[-1]) + 1)
            self.above[name] = self.upstream(name)

    def upstream(self, name: str) -> BOOL:
        """The cells above a line, without the line: those not joined to the outlet."""
        kind, at, low, high = self.lines[name]
        left = self.land.mask.copy()
        left[(at, slice(low, high)) if kind == "row" else (slice(low, high), at)] = False
        parts, _ = ndimage.label(left)
        below = set(parts[self.land.outflow].tolist())
        out: BOOL = left & ~np.isin(parts, list(below - {0}))
        return out

    def count(self, t: float, window: tuple[slice, slice], h: F64) -> list[float]:
        """What has crossed each line since the first call, m3."""
        out = []
        for name, above in self.above.items():
            stands = float(h[above[window]].sum()) * self.land.dx**2
            let_in = sum(
                s.hydrograph.volume_until(t) * float((s.cells & above).sum()) / float(s.cells.sum())
                for s in self.sources
            )
            self.at_first.setdefault(name, let_in - stands)
            out.append(let_in - stands - self.at_first[name])
        return out

    def discharge(self, name: str, window: tuple[slice, slice], hu: F64, hv: F64) -> float:
        kind, at, low, high = self.lines[name]
        down, over = window[0].start, window[1].start
        if kind == "row":
            r, a, b = at - down, max(low - over, 0), max(high - over, 0)
            inside = 0 <= r < hv.shape[0]
            total = float(hv[r, a:b].sum()) if inside else 0.0
        else:
            c, a, b = at - over, max(low - down, 0), max(high - down, 0)
            inside = 0 <= c < hu.shape[1]
            total = float(hu[a:b, c].sum()) if inside else 0.0
        return abs(total) * self.land.dx

    def watch(self, t: float, window: tuple[slice, slice], h: F64, hu: F64, hv: F64) -> None:
        for name, (r, c) in self.cells.items():
            i, j = r - window[0].start, c - window[1].start
            ok = (i >= 0) & (j >= 0) & (i < h.shape[0]) & (j < h.shape[1])
            if not ok.any():
                continue
            rise = np.zeros(r.size)
            rise[ok] = h[i[ok], j[ok]] - self.start[r[ok], c[ok]]
            self.rise[name] = np.maximum(self.rise[name], rise)
            for limit, first in zip(THRESHOLDS_M, self.first[name], strict=True):
                first[(rise > limit) & np.isnan(first)] = t
        flows = [self.discharge(name, window, hu, hv) for name in LINES]
        for name, q in zip(LINES, flows, strict=True):
            if q > self.peak[name][0]:
                self.peak[name] = [q, t]
        if t >= self.due:
            self.series.append([round(t / 3600.0, 3), *(round(q) for q in flows)])
            self.passed.append(
                [round(t / 3600.0, 4), *(round(v) for v in self.count(t, window, h))]
            )
            self.due += SAMPLE_S
        if t >= self.told:
            sys.stdout.write(f"  {t / 3600.0:.1f} h at {time.strftime('%H:%M')}\n")
            sys.stdout.flush()
            self.told += 7200.0

    def record(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, (r, c) in self.cells.items():
            deepest = int(np.argmin(self.land.bed[r, c]))
            row: dict[str, Any] = {
                "cells": int(r.size),
                "highest_rise_m": round(float(self.rise[name].max()), 2),
            }
            for limit, first in zip(THRESHOLDS_M, self.first[name], strict=True):
                wet = first[np.isfinite(first)] / 3600.0
                at = first[deepest] / 3600.0
                row[f"by_{limit:g}m"] = {
                    "first_h": round(float(wet.min()), 3) if wet.size else None,
                    "median_h": round(float(np.median(wet)), 3) if wet.size else None,
                    "lowest_cell_h": round(float(at), 3) if np.isfinite(at) else None,
                    "cells_reached": int(wet.size),
                }
            out[name] = row
        return out


def peaks_of(passed: list[list[float]]) -> dict[str, dict[str, float]]:
    """The largest mean discharge over one interval of `passed`, and the middle of that interval."""
    table = np.array(passed)
    out = {}
    for column, name in enumerate(LINES, start=1):
        rate = np.diff(table[:, column]) / (np.diff(table[:, 0]) * 3600.0)
        top = int(np.argmax(rate))
        middle = 0.5 * (table[top, 0] + table[top + 1, 0])
        out[name] = {"m3_s": round(float(rate[top])), "h": round(float(middle), 3)}
    return out


def solver(
    land: Ground, sources: list[Source], xi: float, hours: float, watch: Watch | None
) -> InflowSolver:
    return InflowSolver(
        sources=sources,
        watch=watch,
        bed=land.bed,
        domain_mask=land.mask,
        outflow_mask=land.outflow,
        erodible_depth=np.zeros_like(land.bed),
        parameters=VoellmyParameters(
            release_volume_m3=1.0,  # the solver does not read it; the water is the hydrograph's
            ice_fraction=0.0,
            release_elevation_band_m=(0.0, 1.0),
            entrainment_coefficient=0.0,
            mu=WATER_MU,
            xi_m_s2=xi,
        ),
        settings=SolverSettings(
            resolution_m=land.dx,
            max_time_s=hours * 3600.0,
            max_steps=5_000_000,
            dry_depth_m=DRY_M,
            stop_when_dry=False,
            stop_kinetic_fraction=0.0,
        ),
    )


def river_sources(land: Ground, hours: float) -> list[Source]:
    flow = measured()["river_before_the_flood_ft3_s"]
    fork = flow["henrys_fork_near_rexburg"] * CUBIC_FOOT
    snake = flow["shelley"] * CUBIC_FOOT - fork
    steady = (0.0, hours * 3600.0 + 1.0)
    return [
        Source(land.lowest(*HENRYS_FORK, 600.0, 4), Hydrograph(steady, (fork, fork))),
        Source(land.lowest(*SNAKE, 600.0, 4), Hydrograph(steady, (snake, snake))),
    ]


def quarter(box: list[float], name: str) -> tuple[float, float]:
    east, north = {
        "mid": (0.5, 0.5), "SW": (0.25, 0.25), "SE": (0.75, 0.25),
        "NW": (0.25, 0.75), "NE": (0.75, 0.75),
    }[name]  # fmt: skip
    return box[0] + east * (box[2] - box[0]), box[1] + north * (box[3] - box[1])


def high_water(land: Ground, highest: F64) -> list[dict[str, Any]]:
    """The model's highest level along each surveyed cross-section, and today's ground there."""
    from pyproj import Transformer

    grid = json.loads((FIXTURES / "survey_sections.json").read_text(encoding="utf-8"))
    to_map = Transformer.from_crs(4269, 26912, always_xy=True).transform
    bridges = {
        "Pancheri Street bridge": (414990.0, 4814905.0),
        "Highway 26 bridge": (411090.0, 4810200.0),
        "Shelley gauge": (408110.0, 4807370.0),
    }
    level = np.where(highest > THRESHOLDS_M[0], highest + land.bed, np.nan)
    out = []
    for row in measured()["cross_sections"]["rows"]:
        if row["at"] is None:
            continue
        if isinstance(row["at"], str):
            cells = land.near(*bridges[row["at"]], 200.0)
        elif len(row["at"]) == 1:
            t, r, s, q = row["at"][0]
            x, y = to_map(*quarter(grid["boxes"][f"{t},{r},{s}"], q))
            cells = land.near(x, y, 500.0)
            cells &= land.raw <= land.raw[cells].min() + 15.0  # the floor, not the canyon's rim
        else:
            ends = [to_map(*quarter(grid["boxes"][f"{t},{r},{s}"], q)) for t, r, s, q in row["at"]]
            cells = np.zeros_like(land.mask)
            for f in np.linspace(0.0, 1.0, 400):
                x, y = (a + f * (b - a) for a, b in zip(*ends, strict=True))
                cells[int((land.north - y) / land.dx), int((x - land.west) / land.dx)] = True
            cells &= land.mask
        wet = cells & np.isfinite(level)
        out.append(
            {
                "no": row["no"],
                "cells": int(cells.sum()),
                "wet": int(wet.sum()),
                "level_m": round(float(np.median(level[wet])), 2) if wet.any() else None,
                "ground_m": round(float(np.nanmedian(land.raw[cells])), 2),
            }
        )
    return out


def leaned_on_the_edge(land: Ground, highest: F64) -> float:
    """Square kilometres of cells at the closed edge of the corridor with more than 0.1 m."""
    inner = land.mask.copy()
    inner[1:] &= land.mask[:-1]
    inner[:-1] &= land.mask[1:]
    inner[:, 1:] &= land.mask[:, :-1]
    inner[:, :-1] &= land.mask[:, 1:]
    edge = land.mask & ~inner & ~land.outflow
    return float((edge & (highest > THRESHOLDS_M[0])).sum() * land.dx**2 / 1e6)


def facts(result: InflowResult) -> dict[str, Any]:
    return {
        "steps": result.steps,
        "simulated_h": round(result.time_s / 3600.0, 3),
        "wall_s": round(result.wall_time_s),
        "initial_volume_m3": round(result.initial_volume_m3),
        "inflow_m3": round(result.inflow_volume_m3),
        "left_by_the_outlet_m3": round(result.outflow_volume_m3),
        "mass_error_relative": result.flags.mass_error_relative,
        "flags": result.flags.reasons,
    }


def run(cell: int, name: str, hours: float | None = None) -> dict[str, Any]:
    case = CASES[name]
    if hours is None:
        hours = HOURS_RIVER_60M if cell == 60 and case.river else HOURS[cell]
    land = ground(cell, case.filled)
    xi = xi_of(case.friction)
    graph = flood(case.inflow)
    floor = land.near(*DAM, 350.0)
    dam = floor & (land.raw <= land.raw[floor].min() + 12.0)
    sources = [Source(dam, graph)]
    start = np.zeros_like(land.bed)
    momentum: dict[str, Any] = {}
    record: dict[str, Any] = {
        "solver": f"serac-swe-voellmy v{SOLVER_VERSION}",
        "not_ravaflow": True,
        "written_by": "an AI agent; no person has reviewed it",
        "plan": "reports/runout/LONG_FLOOD_PLAN.md",
        "case": name,
        "cell_m": cell,
        "friction": {"name": case.friction, "n_at_depth_m": list(XI[case.friction]), "xi": xi},
        "inflow": {
            "name": case.inflow,
            "volume_m3": round(graph.volume_m3),
            "peak_m3_s": round(max(graph.discharge_m3_s)),
            "cells": int(dam.sum()),
        },
        "filled": case.filled,
        "volume_filled_m3": round(float(np.nansum(land.bed - land.raw) * land.dx**2)),
    }
    if case.river:
        rivers = river_sources(land, SPIN_UP_H)
        kept: dict[str, F64] = {}

        def keep(t: float, window: tuple[slice, slice], h: F64, hu: F64, hv: F64) -> None:
            if t >= SPIN_UP_H * 3600.0:
                for key, part in (("h", h), ("hu", hu), ("hv", hv)):
                    kept[key] = np.zeros_like(land.bed)
                    kept[key][window] = part

        before = solver(land, rivers, xi, SPIN_UP_H, keep).run(start)
        start = kept["h"]
        momentum = {"initial_hu": kept["hu"], "initial_hv": kept["hv"]}
        sources += river_sources(land, hours)
        record["river_before"] = facts(before)
    gauges = Gauges(land, start, sources)
    result = solver(land, sources, xi, hours, gauges.watch).run(start, **momentum)
    rise = result.max_depth - start
    record.update(
        {
            "run": facts(result),
            "places": gauges.record(),
            "peaks": peaks_of(gauges.passed),
            "peaks_by_momentum": {
                k: {"m3_s": round(q), "h": round(t / 3600.0, 3)}
                for k, (q, t) in gauges.peak.items()
            },
            "lines": LINES_NOTE,
            "flooded_km2": round(float((rise > THRESHOLDS_M[0]).sum() * land.dx**2 / 1e6), 1),
            "at_the_closed_edge_km2": round(leaned_on_the_edge(land, rise), 2),
            "cross_sections": high_water(land, result.max_depth),
            "discharge_m3_s": {"columns": ["h", *LINES], "rows": gauges.series},
            "passed_m3": {"columns": ["h", *LINES], "rows": gauges.passed},
        }
    )
    return record


def write(record: dict[str, Any]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{record['cell_m']}m_{record['case']}.json"
    tables = ("discharge_m3_s", "passed_m3")
    text = json.dumps({**record, **dict.fromkeys(tables)}, indent=1)
    for name in tables:
        rows = ",\n   ".join(json.dumps(r) for r in record[name]["rows"])
        columns = json.dumps(record[name]["columns"])
        text = text.replace(
            f'"{name}": null',
            f'"{name}": {{\n  "columns": {columns},\n  "rows": [\n   {rows}\n  ]\n }}',
        )
    path.write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {path.name}\n")
    return path


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in {str(c) for c in HOURS}:
        sys.stderr.write("usage: long_flood_run.py 120|60 case [case ...]\n")
        return 2
    if unknown := [name for name in argv[1:] if name not in CASES]:
        sys.stderr.write(f"no such case: {', '.join(unknown)}\n")
        return 2
    for name in argv[1:]:
        sys.stdout.write(f"{argv[0]} m, {name}\n")
        write(run(int(argv[0]), name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
