"""Small made-up cases that ask where r.avaflow's water goes.

The plan of the search is `reports/ravaflow_comparison/VOLUME_PLAN.md`.

Not part of the registered comparison: it reads none of its rows and writes none. Each case is a
grid of 20 to 80 cells a side; one container from the local image is started for it, with 1
processor, 3 GB and no network, and its raw grids are deleted once they are read. What is kept is
one row in `reports/ravaflow_comparison/volume/rows.jsonl`, and a map where one is asked for.

    python scripts/ravaflow_volume_study.py list
    python scripts/ravaflow_volume_study.py run --work FOLDER NAME [NAME ...]

Nothing here comes from r.avaflow's package (GNU GPL v3). An AI agent wrote it and no person has
reviewed it.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from numpy.typing import NDArray

from serac.models.runout.comparison_cases import to_grass_ascii
from serac.models.runout.comparison_ravaflow import read_ascii

F64 = NDArray[np.float64]
IMAGE = "serac-ravaflow:local"
CONTAINER = "serac-ravaflow-volume"
OUT = Path("reports/ravaflow_comparison/volume")
HOLDS, BREAKS = 1e-3, 2e-2
GRAVITY = 9.80665
FULL_SPEED = 14.139

PLAN_OPTIONS: dict[str, str | None] = {
    "-e": "",
    "cellsize": "",  # filled in
    "phases": "1",
    "ctopo": "0",
    "elevation": "bed",
    "hrelease": "depth",
    "friction": "0.28647651,0.28647651,-1000",
    "gravity": f"{GRAVITY}",
    "cohesion": "0",
    "deformation": "1",
    "ambient": "0",
    "shearing": "0",
    "fragmentation": "0,0",
    "clayers": "0",
    "cdispersion": "0",
    "csurface": "0",
    "centrainment": "0",
    "cstopping": "0",
    "cmelt": "0",
    "limiter": "1",
    "cfl": "0.4,0.001",
    "thresholds": "0.1,10000,10000,0.02,0.000001",
    "time": "",  # filled in
    "-a": "",
}
"""What the registered plan tells r.avaflow, with the friction of its case A1."""


@dataclass
class Case:
    name: str
    differs: str
    """The one thing that sets it apart, and from which case."""
    bed: F64
    depth: F64
    dx: float = 10.0
    end_s: float = 10.0
    every_s: float = 2.0
    speed_x: F64 | None = None
    speed_y: F64 | None = None
    options: dict[str, str | None] = field(default_factory=dict)
    """Changes to `PLAN_OPTIONS`; None takes an option away."""
    cell_type: str = "DCELL"
    decimals: int = 6
    want_map: bool = False
    extra_files: dict[str, str] = field(default_factory=dict)
    preload: bool = True
    limit_s: int = 420
    given_m3: float | None = None
    """The volume to compare with, where the water does not come from the depth grid."""

    def command(self) -> list[str]:
        told = dict(PLAN_OPTIONS) | {
            "cellsize": f"{self.dx:g}",
            "time": f"{self.every_s:g},{self.end_s:g}",
        }
        told |= {"prefix": "v"}
        for key, value in self.options.items():
            if value is None:
                told.pop(key, None)
            else:
                told[key] = value
        if self.speed_x is not None:
            told |= {"vinx1": "speed_x", "viny1": "speed_y"}
        return ["r.avaflow.40G", *(f"{k}={v}" if v else k for k, v in told.items())]


# -- the ground ------------------------------------------------------------------------------------


def level(rows: int = 40, columns: int = 40) -> F64:
    return np.zeros((rows, columns))


def block(shape: tuple[int, int], rows: slice, columns: slice, deep: float) -> F64:
    out = np.zeros(shape)
    out[rows, columns] = deep
    return out


def turned(a: F64, quarter_turns: int) -> F64:
    return np.ascontiguousarray(np.rot90(a, quarter_turns))


def with_rim(bed: F64, depth: F64, above: float = 100.0, cells: int = 2) -> tuple[F64, F64]:
    top = float(bed.max()) + above
    return np.pad(bed, cells, constant_values=top), np.pad(depth, cells, constant_values=0.0)


MID = (slice(15, 25), slice(15, 25))


def k0(**given: Any) -> Case:
    base: dict[str, Any] = {
        "name": "K0",
        "differs": "the base: level, a block 4 m deep in the middle",
        "bed": level(),
        "depth": block((40, 40), *MID, 4.0),
    }
    return Case(**(base | given))


def sloping(percent: float, quarter_turns: int = 0) -> F64:
    """Falls to the east by `percent`; each turn is a quarter to the right, seen from above.

    Row 0 is the southern row, so one turn makes the ground fall to the south. The cases named
    `-north` and `-south` carry each other's names: a fresh agent found it after they were run.
    """
    x = (np.arange(40) + 0.5) * 10.0
    bed = np.tile((x[-1] - x) * percent / 100.0, (40, 1))
    return turned(bed, quarter_turns)


def stepped(height: float, quarter_turns: int = 0, at: int = 31) -> F64:
    """Level, and lower by `height` from column `at` on: one step, 6 cells east of the block."""
    bed = np.full((40, 40), height)
    bed[:, at:] = 0.0
    return turned(bed, quarter_turns)


def walled(height: float, at: int = 28) -> F64:
    bed = np.zeros((40, 40))
    bed[:, at:] = height
    return bed


# -- the cases -------------------------------------------------------------------------------------

CASES: dict[str, Callable[[], Case]] = {}


def case(make: Callable[[], Case]) -> Callable[[], Case]:
    CASES[make().name] = make
    return make


def add(one: Case) -> None:
    CASES[one.name] = lambda: copy.deepcopy(one)


def _register() -> None:
    add(k0())
    add(
        k0(
            name="K0-fluid",
            differs="K0 without friction (both angles 0, third value 0)",
            options={"friction": "0,0,0"},
        )
    )
    fine = {"cfl": "0.05,0.001"}
    add(
        k0(
            name="K0-finemap",
            differs="K0 with CFL number 0.05, outputs every 0.1 s and the map",
            every_s=0.1,
            want_map=True,
            options=fine,
        )
    )
    add(
        k0(
            name="K0-map",
            differs="K0 with outputs every 0.25 s and the map",
            every_s=0.25,
            want_map=True,
        )
    )
    for percent in (3, 10, 20, 50):
        add(
            k0(
                name=f"K1-{percent}",
                differs=f"K0 on an even slope of {percent} % to the east",
                bed=sloping(percent),
            )
        )
    for turns, side, truly in ((1, "north", "south"), (2, "west", "west"), (3, "south", "north")):
        add(
            k0(
                name=f"K1-10-{side}",
                differs=f"K1-10 turned: falls to the {truly}",
                bed=sloping(10, turns),
            )
        )
    for height in (0.5, 2, 4, 12, 60):
        add(
            k0(
                name=f"K2-{height:g}",
                differs=f"K0 with a step of {height:g} m down to the east, 6 cells from the block",
                bed=stepped(height),
                end_s=20.0,
            )
        )
    for turns, side, truly in ((1, "north", "south"), (2, "west", "west"), (3, "south", "north")):
        add(
            k0(
                name=f"K2-12-{side}",
                differs=f"K2-12 turned: the step is to the {truly}",
                bed=stepped(12, turns),
                end_s=20.0,
            )
        )
    for height in (1, 4, 30, 100):
        add(
            k0(
                name=f"K3-{height}",
                differs=f"K0 with a wall {height} m high, 3 cells east of the block",
                bed=walled(height),
                end_s=20.0,
            )
        )
    bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(13, 23), 4.0))
    add(
        k0(
            name="K4-far",
            differs="K0 with the plan's rim, 2 cells 100 m up, far from the water",
            bed=bed,
            depth=depth,
        )
    )
    bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0))
    add(
        k0(
            name="K4-against",
            differs="K4-far with the block lying against the eastern rim",
            bed=bed,
            depth=depth,
        )
    )
    add(
        k0(
            name="K5",
            differs="K0 run for 40 s, so that the water reaches the open edge",
            end_s=40.0,
        )
    )
    add(
        k0(
            name="K6-level",
            differs="K0 with all the ground under 4 m of water, no rim",
            depth=np.full((40, 40), 4.0),
        )
    )
    bed, depth = with_rim(level(36, 36), np.full((36, 36), 4.0))
    add(k0(name="K6-level-rim", differs="K6-level inside the plan's rim", bed=bed, depth=depth))
    bed, depth = with_rim(sloping(3)[2:-2, 2:-2], np.full((36, 36), 4.0))
    add(k0(name="K6-3-rim", differs="K6-level-rim on a slope of 3 %", bed=bed, depth=depth))


_register()


def small_a(rim: float | None = 100.0, strip: int = 0, percent: float = 3.0) -> tuple[F64, F64]:
    """A1 made small: 60 x 20 cells, all under 8 m of water, but for a dry strip along the sides."""
    x = (np.arange(60) + 0.5) * 30.0
    bed = np.tile((x[-1] - x) * percent / 100.0, (20, 1))
    depth = np.full(bed.shape, 8.0)
    if strip:
        depth[:strip], depth[-strip:], depth[:, :strip], depth[:, -strip:] = 0.0, 0.0, 0.0, 0.0
    return (bed, depth) if rim is None else with_rim(bed, depth, rim)


def small_b(
    bank: float = 30.0, percent: float = 3.0, wide: int = 2, rim: float | None = 100.0
) -> tuple[F64, F64, F64]:
    """B1 S made small: a channel `wide` cells across and 60 long, full, with 3 cells of bank."""
    x = (np.arange(60) + 0.5) * 30.0
    floor = np.tile((x[-1] - x) * percent / 100.0, (wide + 6, 1))
    channel = np.zeros(floor.shape, dtype=bool)
    channel[3:-3] = True
    bed = np.where(channel, floor, floor + bank)
    depth = np.where(channel, 8.0, 0.0)
    if rim is not None:
        bed, depth = with_rim(bed, depth, rim)
    return bed, depth, np.where(depth > 0.0, FULL_SPEED, 0.0)


def small_d(
    drop: float = 12.0, even: bool = False, banks: bool = True, rim: float | None = 100.0
) -> tuple[F64, F64]:
    """D2 made small: three level floors of 20 cells, `drop` down over the last 2 cells of each."""
    i = np.arange(60)
    if even:
        line = (59 - i) * drop / 20.0
    else:
        on_ramp = np.clip((i % 20) - 17, 0, 2) / 2.0
        line = (2 - i // 20) * drop + (1.0 - on_ramp) * drop
        line = line - line.min()
    rows = 14 if banks else 8
    bed = np.tile(line, (rows, 1))
    depth = np.zeros(bed.shape)
    depth[:, 2:16] = 15.0
    if banks:
        bed[:3] += 150.0
        bed[-3:] += 150.0
        depth[:3], depth[-3:] = 0.0, 0.0
    return (bed, depth) if rim is None else with_rim(bed, depth, rim)


D_FRICTION = {"friction": "0.2291819,0.2291819,-500"}


def _register_small() -> None:
    def a(name: str, differs: str, **given: Any) -> None:
        bed, depth = small_a(**given)
        add(Case(name, differs, bed, depth, dx=30.0, end_s=60.0))

    a("MA", "A1 of the plan made small: 3 %, all under 8 m of water, the plan's rim")
    a("MA-rim10", "MA with a rim 10 m high, not 100", rim=10.0)
    a("MA-norim", "MA without a rim: open edges", rim=None)
    a("MA-strip", "MA with 3 dry cells between the water and the rim", strip=3)
    a("MA-level", "MA on level ground", percent=0.0)
    a(
        "MA-level-strip",
        "MA-level with 3 dry cells between the water and the rim",
        percent=0.0,
        strip=3,
    )

    def b(name: str, differs: str, rest: bool = False, **given: Any) -> None:
        bed, depth, speed = small_b(**given)
        speeds = {} if rest else {"speed_x": speed, "speed_y": np.zeros(speed.shape)}
        add(Case(name, differs, bed, depth, dx=30.0, end_s=60.0, **speeds))

    b(
        "MB",
        "B1 S of the plan made small: a channel 2 cells wide, banks 30 m, 3 %, full at 14.139 m/s",
    )
    b("MB-rest", "MB starting at rest", rest=True)
    b("MB-bank8", "MB with banks 8 m high, as high as the water is deep", bank=8.0)
    b("MB-bank2", "MB with banks 2 m high", bank=2.0)
    b("MB-nobank", "MB without banks: the strip is 8 cells wide, the water 2", bank=0.0)
    b("MB-level", "MB on level ground", percent=0.0)
    b(
        "MB-level-rest",
        "MB on level ground, at rest: a long lake between banks",
        percent=0.0,
        rest=True,
    )
    b("MB-norim", "MB without a rim: open ends", rim=None)
    b("MB-wide", "MB with a channel 8 cells wide", wide=8)

    def d(
        name: str, differs: str, options: dict[str, str | None] | None = None, **given: Any
    ) -> None:
        bed, depth = small_d(**given)
        add(Case(name, differs, bed, depth, dx=30.0, end_s=200.0, options=options or D_FRICTION))

    d(
        "MD",
        "D2 of the plan made small: floors of 20 cells, 12 m down over 2 cells, banks 150 m, rim",
    )
    d("MD-drop4", "MD with drops of 4 m", drop=4.0)
    d("MD-drop1", "MD with drops of 1 m", drop=1.0)
    d("MD-even", "MD with an even slope of the same fall, no drop", even=True)
    d("MD-nobanks", "MD without banks: the water fills the width inside the rim", banks=False)
    d("MD-norim", "MD without a rim: open edges behind the banks", rim=None)
    d("MD-fluid", "MD without friction", options={"friction": "0,0,0"})
    d("MD-even-nobanks", "MD-even without banks", even=True, banks=False)
    for percent in (20, 50):
        add(
            k0(
                name=f"K1-{percent}-short",
                differs=f"K1-{percent} for 4 s only, so that no water reaches the edge",
                bed=sloping(percent),
                end_s=4.0,
                every_s=1.0,
            )
        )
    bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0))
    add(
        k0(
            name="K4-against-map",
            differs="K4-against with outputs every 0.25 s and the map",
            bed=bed,
            depth=depth,
            every_s=0.25,
            want_map=True,
        )
    )


_register_small()


def _register_edge() -> None:
    """What the cells near the edge of the grid do, with and without a wall there."""
    full = np.full((40, 40), 4.0)
    add(
        k0(
            name="E-full",
            differs="K6-level for 30 s with outputs every second",
            depth=full,
            end_s=30.0,
            every_s=1.0,
        )
    )
    for cells in (1, 2, 3, 5):
        inner = 40 - 2 * cells
        for above, word in ((100.0, "100 m up"), (0.0, "level with the ground, only dry")):
            bed, depth = with_rim(level(inner, inner), np.full((inner, inner), 4.0), above, cells)
            tag = "wall" if above else "dry"
            add(
                k0(
                    name=f"E-{tag}{cells}",
                    differs=f"E-full with an outer band of {cells} cells, {word}",
                    bed=bed,
                    depth=depth,
                    end_s=30.0,
                    every_s=1.0,
                )
            )
    bed = np.zeros((40, 40))
    bed[:, 24:26] = 100.0
    depth = np.zeros((40, 40))
    depth[8:32, 8:24] = 4.0
    add(
        k0(
            name="E-inner-wall",
            differs="a wall 100 m high, 2 cells thick, inside the grid; 4 m of water against it",
            bed=bed,
            depth=depth,
            end_s=30.0,
            every_s=1.0,
        )
    )


_register_edge()


def widened(bed: F64, depth: F64, speed: F64 | None, cells: int) -> tuple[F64, F64, F64 | None]:
    """The plan's rim of 2 cells made `cells` wide, at the same height."""
    more = cells - 2
    return (
        np.pad(bed, more, mode="edge"),
        np.pad(depth, more),
        None if speed is None else np.pad(speed, more),
    )


def _register_wide() -> None:
    """The three small cases with the rim 8 cells wide: no ground lies in a held ring."""
    bed, depth, _ = widened(*small_a(), None, 8)
    add(Case("MA-wide-rim", "MA with the rim 8 cells wide, not 2", bed, depth, dx=30.0, end_s=60.0))
    bed, depth, _ = widened(*small_a(percent=0.0), None, 8)
    add(
        Case(
            "MA-level-wide-rim",
            "MA-level with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=60.0,
        )
    )
    b, d, v = small_b()
    bed, depth, speed = widened(b, d, v, 8)
    assert speed is not None
    add(
        Case(
            "MB-wide-rim",
            "MB with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=60.0,
            speed_x=speed,
            speed_y=np.zeros(speed.shape),
        )
    )
    b, d, v = small_b(wide=8)
    bed, depth, speed = widened(b, d, v, 8)
    assert speed is not None
    add(
        Case(
            "MB-wide-wide-rim",
            "MB-wide with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=60.0,
            speed_x=speed,
            speed_y=np.zeros(speed.shape),
        )
    )
    bed, depth, _ = widened(*small_d(), None, 8)
    add(
        Case(
            "MD-wide-rim",
            "MD with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=200.0,
            options=D_FRICTION,
        )
    )
    bed, depth, _ = widened(*small_d(even=True), None, 8)
    add(
        Case(
            "MD-even-wide-rim",
            "MD-even with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=200.0,
            options=D_FRICTION,
        )
    )
    bed, depth, _ = widened(*small_d(banks=False), None, 8)
    add(
        Case(
            "MD-nobanks-wide-rim",
            "MD-nobanks with the rim 8 cells wide",
            bed,
            depth,
            dx=30.0,
            end_s=200.0,
            options=D_FRICTION,
        )
    )
    bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0))
    bed, depth, _ = widened(bed, depth, None, 8)
    add(
        k0(
            name="K4-against-wide-rim",
            differs="K4-against with the rim 8 cells wide",
            bed=bed,
            depth=depth,
        )
    )


_register_wide()


OPTION_TRIALS: dict[str, tuple[str, dict[str, str | None]]] = {
    "limiter2": ("limiter 2 (Superbee)", {"limiter": "2"}),
    "limiter3": ("limiter 3 (Woodward)", {"limiter": "3"}),
    "limiter4": ("limiter 4 (van Leer)", {"limiter": "4"}),
    "cfl0.2": ("CFL number 0.2", {"cfl": "0.2,0.001"}),
    "cfl0.1": ("CFL number 0.1", {"cfl": "0.1,0.001"}),
    "cfl0.05": ("CFL number 0.05", {"cfl": "0.05,0.001"}),
    "first0.0001": ("first step 0.0001 s", {"cfl": "0.4,0.0001"}),
    "first0.01": ("first step 0.01 s", {"cfl": "0.4,0.01"}),
    "least1e-9": ("least depth 1e-9 m", {"thresholds": "0.1,10000,10000,0.02,0.000000001"}),
    "least1e-3": ("least depth 0.001 m", {"thresholds": "0.1,10000,10000,0.02,0.001"}),
    "shown1": ("speeds shown from 1 m, the default", {"thresholds": "0.1,10000,10000,1,0.000001"}),
    "shown-low": (
        "the first three thresholds at 0.001, 1, 1",
        {"thresholds": "0.001,1,1,0.02,0.000001"},
    ),
    "deformation0": ("deformation 0", {"deformation": "0"}),
    "csurface1": ("surface control 1", {"csurface": "1"}),
    "csurface2": ("surface control 2", {"csurface": "2"}),
    "cdispersion1": ("dispersion control 1", {"cdispersion": "1"}),
    "clayers1": ("layer control 1", {"clayers": "1"}),
    "cstopping1": ("stopping control 1", {"cstopping": "1"}),
    "ctopo1": ("depths across the slope, ctopo 1", {"ctopo": "1"}),
    "defaults": (
        "every optional switch left out",
        dict.fromkeys(
            [
                "ctopo",
                "gravity",
                "cohesion",
                "deformation",
                "ambient",
                "shearing",
                "fragmentation",
                "clayers",
                "cdispersion",
                "csurface",
                "centrainment",
                "cstopping",
                "cmelt",
                "limiter",
                "cfl",
                "thresholds",
            ]
        ),
    ),
    "fluid": ("no friction: a fluid", {"friction": "0,0,0"}),
    "mu0.1": ("mu 0.1", {"friction": "5.7105931,5.7105931,-500"}),
    "noturb": ("third friction value 0", {"friction": "0.2291819,0.2291819,0"}),
    "manning": ("third friction value +0.05", {"friction": "0.2291819,0.2291819,0.05"}),
    "g9.81": ("gravity 9.81", {"gravity": "9.81"}),
    "nocellsize": ("cellsize left out", {"cellsize": None}),
    "noflag-a": ("without flag a", {"-a": None}),
}


def down_the_bed(bed: F64, depth: F64) -> tuple[F64, F64]:
    """Full speed down the mean slope of the wet ground, for a case that was turned."""
    north, east = np.gradient(bed)
    wet = depth > 0.0
    way = np.array([-east[wet].mean(), -north[wet].mean()])
    way = way / np.linalg.norm(way)
    return np.where(wet, FULL_SPEED * way[0], 0.0), np.where(wet, FULL_SPEED * way[1], 0.0)


def _register_trials() -> None:
    def base(name: str) -> Case:
        return copy.deepcopy(CASES[name]())

    for name in ("MD", "MD-wide-rim", "MB-wide-rim"):
        for tag, (words, options) in OPTION_TRIALS.items():
            one = base(name)
            one.name, one.differs = f"{name}+{tag}", f"{name} with {words}"
            one.options = one.options | options
            add(one)
        for tag, words, cell_type, decimals, lift in (
            ("fcell", "the grids imported in single precision", "FCELL", 6, 0.0),
            ("3dec", "the grids written with 3 decimals", "DCELL", 3, 0.0),
            ("lifted", "the ground lifted by 5,000 m", "DCELL", 6, 5000.0),
            ("lifted-fcell", "the ground lifted by 5,000 m, single precision", "FCELL", 6, 5000.0),
        ):
            one = base(name)
            one.name, one.differs = f"{name}+{tag}", f"{name} with {words}"
            one.cell_type, one.decimals, one.bed = cell_type, decimals, one.bed + lift
            add(one)
        for turns in (1, 2, 3, 4):
            one = base(name)
            words = (
                "mirrored north to south" if turns == 4 else f"turned right by {90 * turns} degrees"
            )
            one.name, one.differs = f"{name}+turn{turns}", f"{name} {words}"
            change = (
                (lambda a: np.ascontiguousarray(a[::-1]))
                if turns == 4
                else (lambda a, t=turns: turned(a, t))
            )
            one.bed, one.depth = change(one.bed), change(one.depth)
            if one.speed_x is not None:
                one.speed_x, one.speed_y = down_the_bed(one.bed, one.depth)
            add(one)
        for every in (0.25, 10.0):
            one = base(name)
            one.name, one.differs, one.every_s = (
                f"{name}+out{every:g}",
                f"{name} with outputs every {every:g} s",
                every,
            )
            add(one)
    for cells in (4, 6, 8, 14, 20):
        bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0))
        bed, depth, _ = widened(bed, depth, None, cells)
        add(
            k0(
                name=f"K4-against-rim{cells}",
                differs=f"K4-against with the rim {cells} cells wide, for 60 s",
                bed=bed,
                depth=depth,
                end_s=60.0,
            )
        )
    for cells in (3, 4, 5, 6):
        bed, depth, _ = widened(*small_d(), None, cells)
        add(
            Case(
                f"MD-rim{cells}",
                f"MD with the rim {cells} cells wide",
                bed,
                depth,
                dx=30.0,
                end_s=200.0,
                options=D_FRICTION,
            )
        )
    for preload in (True, False):
        bed, depth = with_rim(
            level(72, 72), block((72, 72), slice(26, 46), slice(52, 72), 4.0), cells=4
        )
        tag = "with" if preload else "without"
        add(
            k0(
                name=f"G-{tag}",
                differs=f"a block against a rim 4 cells wide, 80 x 80 cells, {tag} serac's library",
                bed=bed,
                depth=depth,
                preload=preload,
            )
        )


_register_trials()


def bowl(bed: F64, depth: F64, cells: int, rise: float) -> tuple[F64, F64]:
    """A rim that goes on rising outward by `rise` metres a cell, in place of a level one."""
    top = float(bed.max()) + 100.0
    rows, columns = bed.shape
    y, x = np.mgrid[-cells : rows + cells, -cells : columns + cells]
    out = np.maximum.reduce([-x, x - (columns - 1), -y, y - (rows - 1)])
    high = top + (out - 1) * rise
    padded = np.pad(bed, cells, constant_values=0.0)
    return np.where(out > 0, high, padded), np.pad(depth, cells)


def _register_mend() -> None:
    three = {"limiter": "3"}
    for name in ("K4-against-wide-rim", "MA-wide-rim", "MA", "K4-against"):
        one = copy.deepcopy(CASES[name]())
        one.name, one.differs = f"{name}+limiter3", f"{name} with limiter 3 (Woodward)"
        one.options = one.options | three
        add(one)
    for tag, words, options in (
        ("fluid+limiter3", "no friction and limiter 3", {"friction": "0,0,0", "limiter": "3"}),
        (
            "noturb+limiter3",
            "third friction value 0 and limiter 3",
            {"friction": "0.2291819,0.2291819,0", "limiter": "3"},
        ),
        ("cfl0.1+limiter3", "CFL number 0.1 and limiter 3", {"cfl": "0.1,0.001", "limiter": "3"}),
        ("cfl0.1+limiter4", "CFL number 0.1 and limiter 4", {"cfl": "0.1,0.001", "limiter": "4"}),
    ):
        one = copy.deepcopy(CASES["MD-wide-rim"]())
        one.name, one.differs = f"MD-wide-rim+{tag}", f"MD-wide-rim with {words}"
        one.options = one.options | options
        add(one)
    inner_bed, inner_depth = small_d(rim=None)
    for rise in (25.0, 100.0):
        bed, depth = bowl(inner_bed, inner_depth, 8, rise)
        for tag, options in (("", D_FRICTION), ("+fluid", {"friction": "0,0,0"})):
            add(
                Case(
                    f"MD-bowl{rise:g}{tag}",
                    f"MD{tag} with a rim 8 cells wide that rises outward by {rise:g} m a cell",
                    bed,
                    depth,
                    dx=30.0,
                    end_s=200.0,
                    options=options,
                )
            )
    bed, depth = bowl(*small_a(rim=None), 8, 100.0)
    add(
        Case(
            "MA-bowl100",
            "MA with a rim 8 cells wide that rises outward by 100 m a cell",
            bed,
            depth,
            dx=30.0,
            end_s=60.0,
        )
    )
    b, d, v = small_b(rim=None)
    bed, depth = bowl(b, d, 8, 100.0)
    speed = np.pad(v, 8)
    add(
        Case(
            "MB-bowl100",
            "MB with a rim 8 cells wide that rises outward by 100 m a cell",
            bed,
            depth,
            dx=30.0,
            end_s=60.0,
            speed_x=speed,
            speed_y=np.zeros(speed.shape),
        )
    )
    bed, depth = with_rim(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0))
    bed, depth, _ = widened(bed, depth, None, 20)
    for end in (300.0, 1200.0):
        add(
            k0(
                name=f"K4-against-rim20-{end:g}s",
                differs=f"K4-against-rim20 for {end:g} s",
                bed=bed,
                depth=depth,
                end_s=end,
                every_s=end / 30,
            )
        )
    bed, depth = bowl(level(36, 36), block((36, 36), slice(13, 23), slice(26, 36), 4.0), 8, 100.0)
    for end in (60.0, 1200.0):
        add(
            k0(
                name=f"K4-against-bowl100-{end:g}s",
                differs=f"K4-against, rim 8 cells wide rising outward by 100 m a cell, {end:g} s",
                bed=bed,
                depth=depth,
                end_s=end,
                every_s=end / 30,
            )
        )


_register_mend()


def _register_steps() -> None:
    """Steps and walls with so much ground round them that no water comes near the edge."""
    depth = block((40, 80), slice(15, 25), slice(15, 25), 4.0)
    for height in (4.0, 12.0, 60.0):
        bed = np.full((40, 80), height)
        bed[:, 31:] = 0.0
        for tag, turns in (("east", 0), ("west", 2)):
            add(
                k0(
                    name=f"S-down{height:g}-{tag}",
                    differs=f"a step of {height:g} m down to the {tag}, far from any edge",
                    bed=turned(bed, turns),
                    depth=turned(depth, turns),
                    end_s=12.0,
                )
            )
    for height in (4.0, 12.0, 100.0):
        bed = np.zeros((40, 80))
        bed[:, 28:] = height
        add(
            k0(
                name=f"S-up{height:g}",
                differs=f"a step of {height:g} m up, 3 cells east of the block, 40 x 80 cells",
                bed=bed,
                depth=depth,
                end_s=12.0,
            )
        )
    bed = np.zeros((40, 80))
    bed[:, 25:] = 100.0
    for tag, options in (
        ("", {}),
        ("+limiter3", {"limiter": "3"}),
        ("+cfl0.1", {"cfl": "0.1,0.001"}),
    ):
        add(
            k0(
                name=f"S-against100{tag}",
                differs=f"the block against a step 100 m up, 55 cells of high ground behind{tag}",
                bed=bed,
                depth=depth,
                end_s=60.0,
                every_s=5.0,
                options=options,
            )
        )


_register_steps()


def _register_hydrograph() -> None:
    """The same water as a hydrograph: 200 m3/s for 20 s at 5 m/s, in the middle of level ground.

    The file's form is inferred from what the program reads: a header line, then time, discharge
    and speed in each row. Four numbers place it: x, y, the length of its line and its direction.
    """
    text = "T\tQ\tV\n0\t200\t5\n20\t200\t5\n20.5\t0\t0\n1000\t0\t0\n"
    options: dict[str, str | None] = {
        "hrelease": None,
        "hydrograph": "/work/hyd.txt",
        "hydrocoords": "300,300,60,90",
    }
    add(
        k0(
            name="H-hydrograph",
            differs="no depth grid: 4,050 m3 fed in as a hydrograph in the middle of level ground",
            bed=level(60, 60),
            depth=np.zeros((60, 60)),
            end_s=30.0,
            options=options,
            extra_files={"hyd.txt": text},
            given_m3=4050.0,
            limit_s=120,
        )
    )
    puddle = np.zeros((60, 60))
    puddle[5:7, 5:7] = 0.5
    add(
        k0(
            name="H-hydrograph-2",
            differs="H-hydrograph with a puddle of 200 m3 as depth grid, file without folder",
            bed=level(60, 60),
            depth=puddle,
            end_s=30.0,
            options={"hydrograph": "hyd.txt", "hydrocoords": "300,300,60,90"},
            extra_files={"hyd.txt": text},
            given_m3=4250.0,
            limit_s=120,
        )
    )
    depth = np.zeros((60, 60))
    depth[27:33, 29:31] = 4050.0 / 1200.0
    add(
        k0(
            name="H-depth",
            differs="H-hydrograph's water as a depth grid: 4,050 m3 on 12 cells",
            bed=level(60, 60),
            depth=depth,
            end_s=30.0,
        )
    )


_register_hydrograph()


def _register_dam() -> None:
    """F of the plan made small: level, 40 x 8 cells of 30 m, 10 m of water in the upper half."""
    depth = np.zeros((8, 40))
    depth[:, :20] = 10.0
    fluid: dict[str, str | None] = {"friction": "0,0,0"}
    for cells in (2, 8, 20):
        bed, water = with_rim(np.zeros((8, 40)), depth)
        bed, water, _ = widened(bed, water, None, cells)
        for tag, options in (("", fluid), ("+limiter3", fluid | {"limiter": "3"})):
            add(
                Case(
                    f"MF-rim{cells}{tag}",
                    f"F of the plan made small, no friction, rim {cells} cells wide{tag}",
                    bed,
                    water,
                    dx=30.0,
                    end_s=72.0,
                    options=options,
                )
            )
    bed, water = with_rim(np.zeros((8, 40)), depth)
    bed, water, _ = widened(bed, water, None, 20)
    add(
        Case(
            "MF-rim20+friction", "MF-rim20 with the friction of A1", bed, water, dx=30.0, end_s=72.0
        )
    )


_register_dam()


def _register_valley() -> None:
    """A valley without a cliff: sides of 30 %, falling 5 %, a pool on its axis (G of the plan).

    80 x 30 cells of 30 m. The sides go on rising to the edge of the grid, 135 m above the axis,
    and the water is still 300 m from the lower end when the run stops.
    """
    x = (np.arange(80) + 0.5) * 30.0
    y = (np.arange(30) + 0.5) * 30.0 - 450.0
    along, across = np.meshgrid(x, y)
    bed = 0.05 * (x[-1] - along) + 0.3 * np.abs(across)
    pool = np.where(
        (along > 200.0) & (along < 800.0), np.maximum(0.0, 24.0 - 0.3 * np.abs(across)), 0.0
    )
    friction: dict[str, str | None] = {"friction": "1.7183580,1.7183580,-800"}
    add(
        Case(
            "MG",
            "a valley with sides of 30 % and no cliff, no rim, nothing near the edge",
            bed,
            pool,
            dx=30.0,
            end_s=60.0,
            options=friction,
        )
    )
    rimmed_bed, rimmed_pool = with_rim(bed, pool)
    add(
        Case(
            "MG-rim",
            "MG inside the plan's rim of 2 cells",
            rimmed_bed,
            rimmed_pool,
            dx=30.0,
            end_s=60.0,
            options=friction,
        )
    )
    add(
        Case(
            "MG-long",
            "MG for 150 s: the water reaches the lower edge",
            bed,
            pool,
            dx=30.0,
            end_s=150.0,
            options=friction,
        )
    )


_register_valley()


def _register_valley_far() -> None:
    """The valley again with its pool 25 cells from the upper end, so that no edge is near."""
    x = (np.arange(80) + 0.5) * 30.0
    y = (np.arange(30) + 0.5) * 30.0 - 450.0
    along, across = np.meshgrid(x, y)
    bed = 0.05 * (x[-1] - along) + 0.3 * np.abs(across)
    deep = np.maximum(0.0, 24.0 - 0.3 * np.abs(across))
    far = np.where((along > 750.0) & (along < 1350.0), deep, 0.0)
    friction: dict[str, str | None] = {"friction": "1.7183580,1.7183580,-800"}
    for tag, options in (("", friction), ("+limiter3", friction | {"limiter": "3"})):
        add(
            Case(
                f"MG-far{tag}",
                f"MG with the pool 25 cells from the upper end, for 40 s{tag}",
                bed,
                far,
                dx=30.0,
                end_s=40.0,
                options=options,
            )
        )


_register_valley_far()


def _register_refuter() -> None:
    """Cases of the agent that tried to refute the verdict. Every name starts with `R-`."""

    def trial(name: str, tag: str, words: str, options: dict[str, str | None]) -> None:
        one = copy.deepcopy(CASES[name]())
        one.name, one.differs = f"R-{name}+{tag}", f"{name} with {words}"
        one.options = one.options | options
        one.limit_s = 240
        add(one)

    # A. The plan's rim of two cells, and every option that could make its held cells harmless.
    everywhere: dict[str, tuple[str, dict[str, str | None]]] = {
        "csurface1": ("surface control 1", {"csurface": "1"}),
        "csurface2": ("surface control 2", {"csurface": "2"}),
        "csurface3": (
            "surface control 3, which the source knows and the help does not",
            {"csurface": "3"},
        ),
        "cstopping1": ("stopping control 1", {"cstopping": "1"}),
        "cstopping2": ("stopping control 2", {"cstopping": "2"}),
        "cstopping3": ("stopping control 3", {"cstopping": "3"}),
        "clayers1": ("layer control 1", {"clayers": "1"}),
        "cdispersion1": ("dispersion control 1", {"cdispersion": "1"}),
        "deformation0": ("deformation 0", {"deformation": "0"}),
        "limiter2": ("limiter 2", {"limiter": "2"}),
        "limiter4": ("limiter 4", {"limiter": "4"}),
        "cfl0.5": ("CFL number 0.5", {"cfl": "0.5,0.001"}),
        "cfl0.1": ("CFL number 0.1", {"cfl": "0.1,0.001"}),
        "least1e-2": ("least depth 0.01 m", {"thresholds": "0.1,10000,10000,0.02,0.01"}),
        "defaults": OPTION_TRIALS["defaults"],
        "ctopo1": ("depths across the slope, ctopo 1", {"ctopo": "1"}),
        "flag-k": ("flag k", {"-k": ""}),
        "flag-t": ("flag t", {"-t": ""}),
        "noflag-a": ("without flag a", {"-a": None}),
        "aoi-same": ("aoicoords naming the raster's own bounds", {}),
    }
    for name in ("K4-against", "MA", "MB", "MD", "MF-rim2"):
        base = CASES[name]()
        rows, columns = base.bed.shape
        for tag, (words, options) in everywhere.items():
            if tag == "aoi-same":
                options = {"aoicoords": f"{rows * base.dx:g},0,0,{columns * base.dx:g}"}
            trial(name, tag, words, options)
    trial("MB", "limiter3", "limiter 3", {"limiter": "3"})
    # Surface control 1 moved every one of the five; tried with the settings that moved them too.
    for name in ("K4-against", "MA", "MB", "MD", "MF-rim2"):
        for tag, words, options in (
            ("cfl0.1", "CFL number 0.1", {"cfl": "0.1,0.001"}),
            ("cfl0.5", "CFL number 0.5", {"cfl": "0.5,0.001"}),
            ("limiter3", "limiter 3", {"limiter": "3"}),
            ("limiter2", "limiter 2", {"limiter": "2"}),
        ):
            trial(
                name,
                f"csurface1+{tag}",
                f"surface control 1 and {words}",
                {"csurface": "1"} | options,
            )
    for name in ("MA-wide-rim", "MB-wide-rim", "K4-against-wide-rim", "MF-rim8"):
        trial(name, "csurface1", "surface control 1", {"csurface": "1"})
    # Maps that the program takes, given a grid that is already there.
    for name in ("K4-against", "MF-rim2"):
        trial(
            name,
            "trelease-bed",
            "the bed as release time map (0 s on the ground)",
            {"trelease": "bed"},
        )
        trial(name, "tslide-bed", "the bed as map of the time of sliding", {"tslide": "bed"})
        trial(name, "tstop-bed", "the bed as map of the stopping time", {"tstop": "bed"})
        trial(name, "zones-bed", "the bed as zones map", {"zones": "bed"})
        trial(
            name, "impactarea-depth", "the depth as observed impact area", {"impactarea": "depth"}
        )
        trial(name, "slomo10", "slomo 10,1,1", {"slomo": "10,1,1"})
        trial(
            name,
            "phases3",
            "three phases, the water given as phase 1, all material values left out",
            {
                "phases": "3",
                "hrelease": None,
                "hrelease1": "depth",
                "friction": None,
                "cohesion": None,
                "deformation": None,
                "ambient": None,
                "shearing": None,
                "fragmentation": None,
            },
        )
        trial(
            name,
            "phases3-hrelease",
            "three phases, the water given as hrelease, all material values left out",
            {
                "phases": "3",
                "friction": None,
                "cohesion": None,
                "deformation": None,
                "ambient": None,
                "shearing": None,
                "fragmentation": None,
            },
        )
    # The wrapper takes aoicoords as north, south, west, east (its line 1942); its help says
    # N,S,E,W. Given in the help's order the run ends with an error of g.region.
    # Region and cell size other than the raster's: the program writes other grids than it was
    # given, so the script's reader refuses them and no row is written; run with --keep.
    for name in ("K4-against", "MA", "MB", "MD", "MF-rim2"):
        base = CASES[name]()
        rows, columns = base.bed.shape
        for more in (1, 6):
            north, east = (rows + more) * base.dx, (columns + more) * base.dx
            trial(
                name,
                f"aoi-grown{more}",
                f"aoicoords {more} cells wider than the raster on every side: empty cells outside",
                {"aoicoords": f"{north:g},{-more * base.dx:g},{-more * base.dx:g},{east:g}"},
            )
        for part in (2, 4):
            trial(
                name,
                f"cellsize-1/{part}",
                f"cellsize 1/{part} of the raster's",
                {"cellsize": f"{base.dx / part:g}"},
            )

    # B. Which cells are never computed: uneven water over all of a sloping ground, no rim.
    def uneven(rows: int, columns: int, dx: float) -> tuple[F64, F64]:
        y, x = np.mgrid[0:rows, 0:columns]
        bed = 0.03 * dx * (columns - 1 - x) + 0.02 * dx * y
        return bed, 4.0 + np.sin(1.3 * x + 0.4) * np.cos(0.9 * y + 0.2)

    for tag, rows, columns, dx in (
        ("30x50", 30, 50, 10.0),
        ("50x30", 50, 30, 10.0),
        ("fine", 30, 50, 2.5),
        ("coarse", 30, 50, 60.0),
    ):
        bed, depth = uneven(rows, columns, dx)
        add(
            k0(
                name=f"R-rings-{tag}",
                differs=f"uneven water on all of a slope, {rows} x {columns} cells of {dx:g} m",
                bed=bed,
                depth=depth,
                dx=dx,
                end_s=2.0,
                every_s=0.5,
            )
        )
    bed, depth = uneven(30, 50, 10.0)
    add(
        k0(
            name="R-rings-grown",
            differs="R-rings-30x50 with aoicoords 2 cells wider than the raster: no row",
            bed=bed,
            depth=depth,
            end_s=2.0,
            every_s=0.5,
            options={"aoicoords": "320,-20,-20,520"},
        )
    )
    bed, depth = uneven(30, 50, 10.0)
    depth[:6], depth[-6:], depth[:, :6], depth[:, -6:] = 0.0, 0.0, 0.0, 0.0
    add(
        k0(
            name="R-rings-dry6",
            differs="R-rings-30x50 with the outer 6 cells dry",
            bed=bed,
            depth=depth,
            end_s=6.0,
            every_s=0.5,
        )
    )

    # C. Steps far from any edge.
    wide = (40, 80)
    depth = block(wide, slice(15, 25), slice(15, 25), 4.0)
    bed = np.full(wide, 12.0)
    bed[:, 31:] = 0.0
    add(
        k0(
            name="R-step-long",
            differs="S-down12-east for 24 s",
            bed=bed,
            depth=depth,
            end_s=24.0,
        )
    )
    column = np.arange(80)
    stairs = 2.0 * (20 - np.clip((column - 25) // 2, 0, 20))
    add(
        k0(
            name="R-step-stairs",
            differs="twenty steps of 2 m down, one every 2 cells, east of the block, 12 s",
            bed=np.tile(stairs.astype(float), (40, 1)),
            depth=depth,
            end_s=12.0,
        )
    )
    add(
        k0(
            name="R-step-stairs-even",
            differs="R-step-stairs with an even slope of the same fall in place of the steps",
            bed=np.tile(np.clip(65 - column, 0, 40).astype(float), (40, 1)),
            depth=depth,
            end_s=12.0,
        )
    )
    bed = np.full(wide, 12.0)
    bed[:, 26:] = 0.0
    add(
        k0(
            name="R-step-thin",
            differs="a block 0.5 m deep, a step of 12 m down one cell east of it, 12 s",
            bed=bed,
            depth=block(wide, slice(15, 25), slice(15, 25), 0.5),
            end_s=12.0,
        )
    )
    bed = np.full(wide, 3.0)
    bed[:, 31:] = 0.0
    add(
        k0(
            name="R-step-fine",
            differs="cells of 2.5 m: a block 1 m deep, a step of 3 m down 6 cells east of it, 6 s",
            bed=bed,
            depth=block(wide, slice(15, 25), slice(15, 25), 1.0),
            dx=2.5,
            end_s=6.0,
            every_s=1.0,
        )
    )
    bed = np.tile(0.1 * 10.0 * (79 - column).astype(float), (40, 1))
    bed[20:] += 12.0
    add(
        k0(
            name="R-step-along",
            differs="a slope of 10 % to the east, its northern half 12 m higher; the block on the "
            "high side beside the step, 10 s",
            bed=bed,
            depth=block(wide, slice(20, 30), slice(10, 20), 4.0),
            end_s=10.0,
        )
    )
    y, x = np.mgrid[0:80, 0:80]
    cone = 0.1 * 10.0 * np.hypot(x - 39.5, y - 39.5)
    cone[:, :40] -= 4.0
    add(
        k0(
            name="R-step-lake",
            differs="a lake at rest in a bowl with sides of 10 %, a step of 4 m under water, 60 s",
            bed=cone - cone.min(),
            depth=np.maximum(0.0, 10.0 - cone),
            end_s=60.0,
            every_s=5.0,
        )
    )
    add(
        k0(
            name="R-bowl-lake",
            differs="R-step-lake without the step",
            bed=0.1 * 10.0 * np.hypot(x - 39.5, y - 39.5),
            depth=np.maximum(0.0, 10.0 - 0.1 * 10.0 * np.hypot(x - 39.5, y - 39.5)),
            end_s=60.0,
            every_s=5.0,
        )
    )

    # The steps above let little water over them, or let it reach the edge. Here 80 x 80 cells.
    big = (80, 80)
    for tag, height, deep, end in (
        ("0", 0.0, 4.0, 30.0),
        ("12", 12.0, 4.0, 30.0),
        ("60", 60.0, 4.0, 30.0),
        ("12-thin", 12.0, 1.0, 30.0),
    ):
        bed = np.full(big, height)
        bed[:, 41:] = 0.0
        add(
            k0(
                name=f"R-step-wide{tag}",
                differs=f"80 x 80 cells: a block {deep:g} m deep, a step of {height:g} m down to "
                f"the east 6 cells from it, {end:g} s",
                bed=bed,
                depth=block(big, slice(35, 45), slice(25, 35), deep),
                end_s=end,
                every_s=3.0,
            )
        )
    plain = 0.1 * 10.0 * np.hypot(x - 39.5, y - 39.5)
    add(
        k0(
            name="R-bowl-lake-300s",
            differs="R-bowl-lake for 300 s",
            bed=plain,
            depth=np.maximum(0.0, 10.0 - plain),
            end_s=300.0,
            every_s=20.0,
        )
    )

    # The draft amendment names 20 cells; of the small copies only K4 and MF were run that wide.
    for name in ("MA", "MB", "MD"):
        one = copy.deepcopy(CASES[name]())
        one.bed, one.depth, one.speed_x = widened(one.bed, one.depth, one.speed_x, 10)
        if one.speed_x is not None:
            one.speed_y = np.zeros(one.speed_x.shape)
        one.name, one.differs = f"R-{name}-rim10", f"{name} with the rim 10 cells wide"
        add(one)

    # D. Water on top of walls: does any option keep it down?
    for name in ("K4-against-rim20", "MA-level-wide-rim"):
        for tag in ("csurface1", "csurface2", "csurface3", "cstopping2", "cfl0.5", "least1e-2"):
            trial(name, tag, *everywhere[tag])
        trial(name, "limiter3", "limiter 3", {"limiter": "3"})
    trial("MD-wide-rim", "csurface3", *everywhere["csurface3"])
    trial("MD-wide-rim", "cfl0.5", *everywhere["cfl0.5"])
    trial(
        "MD-wide-rim",
        "cfl0.5+limiter3",
        "CFL number 0.5 and limiter 3",
        {"cfl": "0.5,0.001", "limiter": "3"},
    )


_register_refuter()


DEPTHS_KEPT = (
    "K4-against",
    "K4-against-wide-rim",
    "MA",
    "MA-wide-rim",
    "MB",
    "MB-wide-rim",
    "MD",
    "MD-wide-rim",
)
"""Pairs that differ in the width of the rim only: nine of their depth grids are kept, so that the
water missing or added by the held rings can be mapped by cell and by time."""


# -- one run ---------------------------------------------------------------------------------------


def write_work(one: Case, folder: Path) -> None:
    (folder / "in").mkdir(parents=True)
    grids = {"bed": one.bed, "depth": one.depth}
    if one.speed_x is not None and one.speed_y is not None:
        grids |= {"speed_x": one.speed_x, "speed_y": one.speed_y}
    stop = " || exit 90"
    inner = ["#!/bin/sh", f"cd /work{stop}"]
    for name, grid in grids.items():
        (folder / "in" / f"{name}.asc").write_bytes(
            to_grass_ascii(np.round(grid, one.decimals), one.dx)
        )
        inner.append(
            f"r.in.ascii input=/work/in/{name}.asc output={name} type={one.cell_type}{stop}"
        )
    for name, text in one.extra_files.items():
        (folder / name).write_text(text, encoding="ascii")
    inner += [
        f"g.region -s raster=bed{stop}",
        f"timeout -k 30 {one.limit_s} {shlex.join(one.command())} > run.log 2>&1",
        "echo $? > exit.txt",
    ]
    outer = ["#!/bin/sh", f"cd /work{stop}", f"grass -c XY -e /work/grass{stop}"]
    if not one.preload:
        outer.append("unset LD_PRELOAD")
    outer.append("exec grass /work/grass/PERMANENT --exec sh /work/inside.sh")
    (folder / "inside.sh").write_text("\n".join(inner) + "\n", encoding="ascii")
    (folder / "run.sh").write_text("\n".join(outer) + "\n", encoding="ascii")


def start(folder: Path) -> float:
    began = time.monotonic()
    argv = ["docker", "run", "--rm", "--init", "--name", CONTAINER, "--network", "none"]
    argv += ["--cpus", "1", "--memory", "3g", "-v", f"{folder.resolve()}:/work", "-w", "/work"]
    argv += [IMAGE, "nice", "-n", "19", "sh", "/work/run.sh"]
    subprocess.run(argv, check=False, capture_output=True, timeout=1800)
    return time.monotonic() - began


def second_reader(path: Path) -> F64:
    """Written afresh for this search, to check the comparison's own reader: southern row first."""
    lines = path.read_text(encoding="ascii").splitlines()
    body = [
        line for line in lines if re.match(r"\s*-?[\d.]", line) or line.lstrip().startswith("nan")
    ]
    return np.array([[float(v) for v in line.split()] for line in body])[::-1]


def summary(folder: Path) -> tuple[list[str], list[list[float]]]:
    path = folder / "v_results" / "v_files" / "v_summary.txt"
    if not path.exists():
        return [], []
    head: list[str] = []
    rows: list[list[float]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = line.split()
        if "nout" in cells:
            head = cells
        elif head and len(cells) == len(head):
            try:
                rows.append([float(c) for c in cells])
            except ValueError:
                continue
    return head, rows


def numbered(folder: Path, what: str) -> dict[int, Path]:
    out: dict[int, Path] = {}
    for path in sorted((folder / "v_results" / "v_ascii").glob(f"v_{what}*.asc")):
        number = path.name.removeprefix(f"v_{what}").removesuffix(".asc")
        if number.isdecimal():
            out[int(number)] = path
    return out


def loss_map(
    one: Case, frames: list[F64], fx: list[F64], fy: list[F64], times: list[float]
) -> dict[str, Any]:
    """Water made (+) or lost (-) in each cell, in metres of depth, from r.avaflow's own grids.

    Between two outputs the depth of a cell changes by what flows in less what flows out. The flux
    through a face is taken as the mean of depth times speed in the two cells beside it, and in time
    as the mean of the two outputs. What is left is the residual. `fx`: depth times speed to the
    east, `fy` to the north (amendment 3 of the registered plan says which grid is which).
    """
    total = np.zeros_like(frames[0])
    by_time: list[float] = []
    for i in range(1, len(frames)):
        dt = times[i] - times[i - 1]
        qx, qy = 0.5 * (fx[i] + fx[i - 1]), 0.5 * (fy[i] + fy[i - 1])
        east = np.zeros((qx.shape[0], qx.shape[1] + 1))
        east[:, 1:-1] = 0.5 * (qx[:, 1:] + qx[:, :-1])
        north = np.zeros((qy.shape[0] + 1, qy.shape[1]))
        north[1:-1, :] = 0.5 * (qy[1:, :] + qy[:-1, :])
        out = (east[:, 1:] - east[:, :-1] + north[1:, :] - north[:-1, :]) * dt / one.dx
        left = frames[i] - frames[i - 1] + out
        total += left
        by_time.append(round(float(left.sum()), 6))
    return {
        "metres_by_cell_southern_row_first": np.round(total, 4).tolist(),
        "metres_summed_over_cells_by_interval": by_time,
        "times_s": times,
        "sum_m": round(float(total.sum()), 4),
        "true_change_m": round(float(frames[-1].sum() - frames[0].sum()), 4),
    }


def read(one: Case, folder: Path, clock_s: float) -> dict[str, Any]:
    row: dict[str, Any] = {
        "case": one.name,
        "differs": one.differs,
        "cells": list(one.bed.shape),
        "cells_m": one.dx,
        "command": one.command(),
        "import": f"{one.cell_type}, {one.decimals} decimals",
        "clock_s": round(clock_s, 1),
        "program": "r.avaflow 4.0G revision 7, one phase, made-up ground",
    }
    code = folder / "exit.txt"
    row["exit"] = int(code.read_text()) if code.exists() else None
    log = folder / "run.log"
    tail = (
        log.read_text(encoding="utf-8", errors="replace").splitlines()[-6:] if log.exists() else []
    )
    depths = numbered(folder, "hflow")
    if row["exit"] != 0 or len(depths) < 2:
        return row | {"status": "no output", "log": tail}
    shape = SimpleNamespace(bed=one.bed, dx=one.dx)
    frames = {n: read_ascii(p, shape) for n, p in depths.items()}  # type: ignore[arg-type]
    other = second_reader(depths[max(depths)])
    head, rows = summary(folder)
    times = (
        {int(r[head.index("nout")]): r[head.index("tsum")] for r in rows} if "tsum" in head else {}
    )
    given = float(one.depth.sum()) if one.given_m3 is None else one.given_m3 / one.dx**2
    numbers = sorted(frames)
    errors = [float(np.nansum(frames[n])) / given - 1.0 for n in numbers]
    worst = max(errors, key=abs)
    first = frames[numbers[0]]
    row |= {
        "status": "holds" if abs(worst) <= HOLDS else "breaks" if abs(worst) > BREAKS else "leaks",
        "volume_error_worst": round(worst, 6),
        "volume_error_last": round(errors[-1], 6),
        "volume_error_by_output": [round(e, 5) for e in errors],
        "times_s": [times.get(n, 0.0 if n == 0 else None) for n in numbers],
        "first_output_number": numbers[0],
        "first_output_differs_from_given_by_m": round(
            float(np.nanmax(np.abs(first - one.depth))), 6
        ),
        "empty_cells": int(sum(np.isnan(f).sum() for f in frames.values())),
        "second_reader_differs_by_m": round(
            float(np.nanmax(np.abs(other - frames[numbers[-1]]))), 9
        ),
        "summary_head": head,
        "summary_last": rows[-1] if rows else None,
        "steps": int(rows[-1][head.index("nsum")]) if rows and "nsum" in head else None,
        "deepest_m": round(float(np.nanmax(frames[numbers[-1]])), 3),
    }
    if rows and "volume" in head:
        own = [r[head.index("volume")] for r in rows]
        cells = given * one.dx**2
        row["its_own_volume_error_by_output"] = [round(v / cells - 1.0, 5) for v in own]
        row["longest_step_s"] = round(
            max(b[head.index("tsum")] - a[head.index("tsum")] for a, b in pairwise(rows)),
            2,
        )
    last = np.nan_to_num(frames[numbers[-1]])
    wet = one.depth > 0 if one.depth.any() else np.ones(one.depth.shape, dtype=bool)
    lowest_wet = float(one.bed[wet].max()) + float(one.depth.max())
    high = one.bed > lowest_wet + 1.0
    rings = np.ones(one.bed.shape, dtype=bool)
    rings[3:-3, 3:-3] = False
    row["share_of_given_volume_at_the_end"] = {
        "on ground higher than the water ever stood": round(float(last[high].sum()) / given, 5),
        "in the three outer rings": round(float(last[rings].sum()) / given, 5),
        "given in the three outer rings": round(float(one.depth[rings].sum()) / given, 5),
    }
    bed = folder / "v_results" / "v_ascii" / "v_elev.asc"
    if bed.exists():
        row["its_bed_differs_by_m"] = round(
            float(np.abs(read_ascii(bed, shape) - one.bed).max()), 4
        )  # type: ignore[arg-type]
    if one.name in DEPTHS_KEPT:
        chosen = [numbers[round(k * (len(numbers) - 1) / 8)] for k in range(9)]
        kept = {
            "times_s": [times.get(n, 0.0) for n in chosen],
            "depth_m_southern_row_first": [np.round(frames[n], 3).tolist() for n in chosen],
            "bed_m": np.round(one.bed, 3).tolist(),
        }
        (OUT / "maps").mkdir(parents=True, exist_ok=True)
        (OUT / "maps" / f"{one.name}.depths.json").write_text(json.dumps(kept) + "\n")
    if one.want_map:
        x, y = numbered(folder, "vflowx"), numbered(folder, "vflowy")
        if all(n in x and n in y for n in numbers) and all(
            times.get(n) is not None for n in numbers[1:]
        ):
            south = [read_ascii(x[n], shape) for n in numbers]  # type: ignore[arg-type]
            east = [read_ascii(y[n], shape) for n in numbers]  # type: ignore[arg-type]
            instants = [times.get(n, 0.0) for n in numbers]
            found = loss_map(one, [frames[n] for n in numbers], east, [-s for s in south], instants)
            found["last_depth_m"] = np.round(frames[numbers[-1]], 3).tolist()
            found["bed_m"] = np.round(one.bed, 3).tolist()
            (OUT / "maps").mkdir(parents=True, exist_ok=True)
            (OUT / "maps" / f"{one.name}.json").write_text(json.dumps(found) + "\n")
            row["map"] = {k: found[k] for k in ("sum_m", "true_change_m")}
        else:
            row["map"] = "no grids of depth times speed, or no times"
    return row


def run(one: Case, work: Path, keep: bool) -> dict[str, Any]:
    folder = work / one.name
    if folder.exists():
        shutil.rmtree(folder)
    write_work(one, folder)
    clock = start(folder)
    try:
        row = read(one, folder, clock)
    finally:
        if not keep:
            shutil.rmtree(folder, ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "rows.jsonl").open("a") as rows:
        rows.write(json.dumps(row) + "\n")
    return row


def deficit(name: str, cells: int = 8) -> dict[str, Any]:
    """Where a case with the plan's rim has more (+) or less (-) water than its wide-rim twin.

    Both were given the same ground and water; the twin only has more rim round it, and keeps its
    volume to within 2 %. So the difference, cell by cell on the cells that both have, shows where
    the plan's rim made or took water, at each of the times that both runs wrote.
    """
    own, twin = (
        json.loads((OUT / "maps" / f"{n}.depths.json").read_text())
        for n in (name, f"{name}-wide-rim")
    )
    more = cells - 2
    out: dict[str, Any] = {"case": name, "twin": f"{name}-wide-rim", "at": []}
    for t, depth in zip(own["times_s"], own["depth_m_southern_row_first"], strict=True):
        nearest = min(range(len(twin["times_s"])), key=lambda k: abs(twin["times_s"][k] - t))
        other = np.array(twin["depth_m_southern_row_first"][nearest])[more:-more, more:-more]
        left = np.array(depth) - other
        ring = np.zeros(left.shape, dtype=bool)
        ring[2, 2:-2], ring[-3, 2:-2], ring[2:-2, 2], ring[2:-2, -3] = True, True, True, True
        beside = np.zeros(left.shape, dtype=bool)
        beside[3:6, 3:-3], beside[-6:-3, 3:-3], beside[3:-3, 3:6], beside[3:-3, -6:-3] = (True,) * 4
        out["at"].append(
            {
                "time_s": t,
                "time_of_twin_s": twin["times_s"][nearest],
                "sum_m": round(float(left.sum()), 2),
                "in the held ring of ground cells": round(float(left[ring].sum()), 2),
                "in the three cells beside it": round(float(left[beside].sum()), 2),
                "farther in": round(float(left[~ring & ~beside].sum()), 2),
                "by_column_m": np.round(left.sum(axis=0), 2).tolist(),
                "by_row_m": np.round(left.sum(axis=1), 2).tolist(),
            }
        )
    return out


def table() -> str:
    """Every case that was run, one line each, from the rows; the last run of a name counts."""
    rows: dict[str, dict[str, Any]] = {}
    for line in (OUT / "rows.jsonl").read_text().splitlines():
        row = json.loads(line)
        rows[row["case"]] = row
    out = [
        "# Every small case of the volume search, one line each",
        "",
        "Written by `python scripts/ravaflow_volume_study.py table` from `rows.jsonl`.",
        "r.avaflow 4.0G revision 7, one phase, made-up ground. Not part of the registered",
        "comparison;",
        "nothing here is scored. An AI agent made it and no person has reviewed it.",
        "",
        "*Worst* and *last*: the volume of an output over the volume given, less 1, in per cent.",
        "*High*: the share of the given volume that stands, at the end, on ground more than 1 m",
        "above",
        "the highest level the water had at the start. *Steps*: r.avaflow's own count.",
        "",
        "| Case | What sets it apart | Cells | Result | Worst % | Last % | High % | Steps |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, row in rows.items():
        if "volume_error_worst" not in row:
            out.append(f"| {name} | {row['differs']} | | **no output** | | | | |")
            continue
        share = row.get("share_of_given_volume_at_the_end", {})
        high = share.get("on ground higher than the water ever stood")
        shape = "x".join(str(n) for n in row["cells"])
        out.append(
            f"| {name} | {row['differs']} | {shape} of {row['cells_m']:g} m | {row['status']} "
            f"| {100 * row['volume_error_worst']:+.2f} | {100 * row['volume_error_last']:+.2f} "
            f"| {'' if high is None else f'{100 * high:.1f}'} | {row['steps']} |"
        )
    return "\n".join(out) + "\n"


def say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="what", required=True)
    commands.add_parser("list")
    running = commands.add_parser("run")
    running.add_argument("names", nargs="+")
    running.add_argument("--work", type=Path, required=True)
    running.add_argument("--keep", action="store_true", help="leave the raw files of the run")
    commands.add_parser("deficit")
    commands.add_parser("table")
    given = parser.parse_args()
    if given.what == "table":
        (OUT / "TABLE.md").write_text(table())
        return 0
    if given.what == "deficit":
        for name in DEPTHS_KEPT[::2]:
            found = deficit(name)
            (OUT / "maps" / f"{name}.deficit.json").write_text(json.dumps(found) + "\n")
            for at in found["at"]:
                say(
                    f"{name} {json.dumps({k: v for k, v in at.items() if not k.startswith('by_')})}"
                )
        return 0
    if given.what == "list":
        for name, make in CASES.items():
            say(f"{name:28} {make().differs}")
        return 0
    for name in given.names:
        row = run(CASES[name](), given.work, given.keep)
        shown = {
            k: row.get(k)
            for k in (
                "status",
                "volume_error_worst",
                "volume_error_last",
                "steps",
                "first_output_differs_from_given_by_m",
                "map",
            )
        }
        say(f"{name} {json.dumps(shown)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
