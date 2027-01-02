"""The tables of `reports/runout/VALLEY_MESH.md`, made from its record.

A table stands in the page between `<!-- table NAME -->` and `<!-- end -->`.

    python scripts/runout_valley_mesh_report.py           # writes the tables into the page
    python scripts/runout_valley_mesh_report.py --check   # exit 1 if one is not the record's
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "runout"
RECORD = REPORTS / "valley_mesh_v0.7.0.json"
SECOND = REPORTS / "valley_reference_v0.7.0.json"
THIRD = REPORTS / "valley_third_program.json"
PAGE = REPORTS / "VALLEY_MESH.md"
STRAIGHT = ("A", "B", "C", "D")
NEW = ("R200", "R100", "R50", "WIDE", "SIDE", "BANK", "SILL", "DROP", "POOL")
MESHES = ("60x20", "60x10", "30x10", "30x5", "15x5", "8x2.5")
WORKING = "30x10"
ANGLES = (0, 14, 31, 45)
DECIDED = 0.03


class Record:
    """The runs, and the reference that each bed is held against."""

    def __init__(self, record: dict[str, Any], second: dict[str, Any], third: dict[str, Any]):
        self.all, self.runs = record, record["runs"]
        self.second = {
            r["valley"]: r["arrival_s"]["0.02"][-1]
            for r in sorted(second["reference_runs"], key=lambda r: -float(r["across_m"]))
            if r["form"] == "ground"
        }
        """The stored second program on its finest mesh: the last of each valley in this order."""
        self.third = {
            r["valley"]: r["arrival_s"][-1]
            for r in sorted(third["runs"], key=lambda r: -float(r["across_m"]))
        }

    def mesh(self, bed: str, size: str, mark: str = "0.02") -> float | None:
        value: float | None = self.runs["mesh"][f"{bed} {size}"]["arrival_s"][mark][-1]
        return value

    def solver(self, bed: str, dx: float, angle: float, mark: str = "0.02") -> float | None:
        value: float | None = self.runs["solver"][f"{bed} {dx:g} at {angle:g}"]["arrival_s"][mark][
            -1
        ]
        return value

    def finest(self, bed: str, mark: str = "0.02") -> float:
        return float(self.runs["finest"][bed]["arrival_s"][mark][-1])

    def squares(self, bed: str) -> tuple[float, float, float]:
        """The square-cell scheme on 5, 2.5 and 1.25 m."""
        group, tail = ("calibrate", " at 31") if bed in STRAIGHT else ("square", "")
        a, b, c = (
            float(self.runs[group][f"{bed} {d}{tail}"]["arrival_s"]["0.02"][-1])
            for d in ("5", "2.5", "1.25")
        )
        return a, b, c

    def carried_on(self, bed: str) -> float:
        """The square-cell scheme on endlessly small cells: each halving shrinks the change by the
        same share, which is kept between a quarter and a half (second and first order)."""
        a, b, c = self.squares(bed)
        share = min(max((c - b) / (b - a), 0.25), 0.5) if a != b else 0.5
        return c + (c - b) * share / (1.0 - share)

    def trust(self) -> float:
        """Largest error of the carried-on value on the straight valleys, where two other programs
        have the answer, the map turned by 31 degrees."""
        return max(abs(math.log(self.carried_on(b) / self.second[b])) for b in STRAIGHT)

    def decided(self, bed: str) -> bool:
        if bed in STRAIGHT:
            return True
        apart = abs(math.log(self.finest(bed) / self.carried_on(bed)))
        return apart <= max(DECIDED, self.trust())

    def truth(self, bed: str, judge: str = "mesh") -> float:
        """The stored second program for the straight valleys. Elsewhere the finest mesh, or with
        `judge` "squares" the square-cell scheme carried on."""
        if bed in STRAIGHT:
            return float(self.second[bed])
        return self.finest(bed) if judge == "mesh" else self.carried_on(bed)

    def beds(self) -> list[str]:
        return [b for b in (*STRAIGHT, *NEW) if self.decided(b)]


def off(value: float | None, truth: float) -> float | None:
    """Per cent late (plus) or early (minus)."""
    return None if value is None else 100.0 * (value / truth - 1.0)


def signed(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "none"
    text = f"{value:+.{digits}f}"
    return text if float(text) else f"{0.0:.{digits}f}"


def spread(values: list[float | None]) -> str:
    there = [v for v in values if v is not None]
    never = len(values) - len(there)
    if not there:
        return "none"
    text = f"{signed(min(there))} to {signed(max(there))}"
    return text + (f", {never} none" if never else "")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join([*lines, *("| " + " | ".join(row) + " |" for row in rows)])


def size_of(values: list[float | None]) -> tuple[float, float]:
    """Median and largest error, the log of the ratio times 100. Never counts as endless."""
    sizes = [math.inf if v is None else abs(100.0 * math.log(1.0 + v / 100.0)) for v in values]
    return statistics.median(sizes), max(sizes)


def plain(value: float, digits: int = 1) -> str:
    return "none" if math.isinf(value) else f"{value:.{digits}f}"


def t_checks(r: Record) -> str:
    return table(
        ["", "Case", "Mark", "Result"],
        [
            [name, c["case"], c["mark"], "met" if c["met"] else "**missed**"]
            for name, c in r.all["checks"].items()
        ],
    )


def t_v(r: Record) -> str:
    """C4 and C5 in numbers."""
    rows = [
        [f"C4, sides {c['sides']:g}", f"{c['along_m']:g} x {c['across_m']:g}",
         signed(100 * (c["discharge_over_exact"] - 1), 2), "", ""]
        for c in r.all["checks"]["C4"]["found"]
    ]  # fmt: skip
    rows += [
        [f"C5, sides {c['sides']:g}", f"{c['along_m']:g} x {c['across_m']:g}", "",
         signed(100 * (c["upstream_wave_over_exact"] - 1)),
         signed(100 * (c["place_of_10_percent_depth_over_exact"] - 1))]
        for c in r.all["checks"]["C5"]["found"]
    ]  # fmt: skip
    return table(
        [
            "Case",
            "Cells, m",
            "Discharge, %",
            "Wave up the valley, %",
            "Place of a tenth of depth, %",
        ],
        rows,
    )


def t_trust(r: Record) -> str:
    rows = []
    for b in STRAIGHT:
        along = [r.runs["calibrate"][f"{b} {d} at 0"]["arrival_s"]["0.02"][-1] for d in (5, 2.5)]
        truth = r.second[b]
        rows.append(
            [b, f"{truth:.1f}", signed(off(r.third[b], truth)), signed(off(r.finest(b), truth)),
             ", ".join(signed(off(v, truth)) for v in along),
             ", ".join(signed(off(v, truth)) for v in r.squares(b)),
             signed(off(r.carried_on(b), truth))]
        )  # fmt: skip
    return table(
        ["Valley", "Second program, s", "Third program, %", "Finest mesh, %",
         "Square cells along the grid, 5 and 2.5 m, %", "At 31 degrees, 5, 2.5 and 1.25 m, %",
         "Carried on, %"],
        rows,
    )  # fmt: skip


def t_decided(r: Record) -> str:
    rows = []
    for b in NEW:
        truth = r.finest(b)
        rows.append(
            [b, f"{truth:.1f}", signed(off(r.mesh(b, "8x2.5"), truth)),
             ", ".join(signed(off(v, truth)) for v in r.squares(b)),
             signed(off(r.carried_on(b), truth)), "yes" if r.decided(b) else "**no**"]
        )  # fmt: skip
    return table(
        ["Bed", "Finest mesh, s", "Mesh of 8 x 2.5 m, %", "Square cells, 5, 2.5 and 1.25 m, %",
         "Carried on, %", "Decided"],
        rows,
    )  # fmt: skip


def t_errors(r: Record) -> str:
    rows = []
    for b in (*STRAIGHT, *NEW):
        truth = r.truth(b)
        name = b if r.decided(b) else f"{b} (not decided)"
        rows.append(
            [name]
            + [signed(off(r.mesh(b, z), truth)) for z in MESHES[:-1]]
            + [spread([off(r.solver(b, d, a), truth) for a in ANGLES]) for d in (60, 30)]
            + [spread([off(r.solver(b, 15, a), truth) for a in (0, 31)]),
               signed(off(r.solver(b, 7.5, 31), truth))]
        )  # fmt: skip
    return table(
        ["Bed", *(f"Mesh {z}" for z in MESHES[:-1]), "v0.7.0, 60 m, four angles",
         "30 m, four angles", "15 m, two angles", "7.5 m, 31 degrees"],
        rows,
    )  # fmt: skip


def errors(r: Record, judge: str = "mesh", mark: str = "0.02") -> dict[str, list[float | None]]:
    """Errors over the decided beds, per run."""
    found: dict[str, list[float | None]] = {}
    for b in r.beds():
        truth = r.truth(b, judge) if mark == "0.02" else r.finest(b, mark)
        for z in MESHES:
            found.setdefault(f"mesh {z}", []).append(off(r.mesh(b, z, mark), truth))
        for d, angles in ((60, ANGLES), (30, ANGLES), (15, (0, 31)), (7.5, (31,))):
            for a in angles:
                found.setdefault(f"v0.7.0 {d:g}", []).append(off(r.solver(b, d, a, mark), truth))
    return found


def cost(r: Record, name: str) -> tuple[float, float]:
    """Wet cells times steps, and steps, as a share of v0.7.0 at 30 m: the geometric mean over the
    beds of the means over the angles."""
    kind, size = name.split()
    cells, steps = [], []
    for b in (*STRAIGHT, *NEW):
        base = [r.runs["solver"][f"{b} 30 at {a}"] for a in ANGLES]
        if kind == "mesh":
            runs = [r.runs["mesh"][f"{b} {size}"]]
        else:
            runs = [v for k, v in r.runs["solver"].items()
                    if k.startswith(f"{b} {size} at") and "means" not in k]  # fmt: skip
        for into, key in ((cells, "cell_steps"), (steps, "steps")):
            into.append(
                statistics.mean(x[key] for x in runs) / statistics.mean(x[key] for x in base)
            )
    return statistics.geometric_mean(cells), statistics.geometric_mean(steps)


def seconds(r: Record, name: str) -> str:
    """Processor seconds as a share of v0.7.0 at 30 m, both with nobody watching."""
    kind, size = name.split()
    shares = []
    for run in r.runs["clock"].values():
        took = run["seconds"]
        base = statistics.mean(took[f"v0.7.0 30 m at {a}"] for a in (0, 31))
        if kind == "v0.7.0":
            shares += [1.0] if size == "30" else []
        elif size in took:
            shares.append(took[size] / base)
    if not shares:
        return "not timed"
    return f"{statistics.geometric_mean(shares):.2f}"


def t_summary(r: Record) -> str:
    rows = []
    by_mesh, by_squares = errors(r), errors(r, "squares")
    deep = errors(r, mark="0.5")
    for name in by_mesh:
        (mid, most), (mid2, most2) = size_of(by_mesh[name]), size_of(by_squares[name])
        cells, steps = cost(r, name)
        rows.append(
            [name.replace("mesh", "Mesh") + " m", plain(mid), plain(most), plain(mid2),
             plain(most2), plain(size_of(deep[name])[0]), f"{cells:.2f}", f"{steps:.2f}",
             seconds(r, name)]
        )  # fmt: skip
    return table(
        ["Run", "Median error", "Largest", "Median against square cells", "Largest",
         "Median, mark of 0.5 m", "Wet cells times steps", "Steps", "Seconds"],
        rows,
    )  # fmt: skip


def t_equal_error(r: Record) -> str:
    """The cheapest run of each kind whose errors are within a bound on every decided bed."""
    by = errors(r)
    rows = []
    for bound, what in ((5.0, "median"), (10.0, "median"), (10.0, "largest"), (20.0, "largest")):
        row = [f"{what} within {bound:g}"]
        for kind in ("mesh", "v0.7.0"):
            fit = [
                (cost(r, name)[0], name) for name, v in by.items()
                if name.startswith(kind) and size_of(v)[what == "largest"] <= bound
            ]  # fmt: skip
            best = min(fit) if fit else None
            row.append(f"{best[1].split()[1]} m at {best[0]:.2f}" if best else "none tried")
        rows.append(row)
    return table(
        ["Error over the decided beds", "Mesh, and its cost", "v0.7.0, and its cost"], rows
    )


def t_angles(r: Record) -> str:
    """v0.7.0 by the angle of the map, and how its release differs when heights are read in the
    middle of its cells."""
    rows = []
    for d, angles in ((60, ANGLES), (30, ANGLES), (15, (0, 31)), (7.5, (31,))):
        for a in angles:
            runs = [r.runs["solver"][f"{b} {d:g} at {a}"] for b in r.beds()]
            errs = [off(v["arrival_s"]["0.02"][-1], r.truth(b))
                    for b, v in zip(r.beds(), runs, strict=True)]  # fmt: skip
            volume = [off(v["release_m3"], r.runs["finest"][b]["release_m3"])
                      for b, v in zip(r.beds(), runs, strict=True)]  # fmt: skip
            mid, most = size_of(errs)
            means = "not run"
            if f"A {d:g} at {a}, means" in r.runs["solver"]:
                means = plain(size_of([
                    off(r.runs["solver"][f"{b} {d:g} at {a}, means"]["arrival_s"]["0.02"][-1],
                        r.truth(b)) for b in r.beds()
                ])[0])  # fmt: skip
            early = sum(e is not None and e < 0 for e in errs)
            rows.append([f"{d:g} m, {a} degrees", plain(mid), plain(most), str(early),
                         str(sum(e is None for e in errs)), spread(volume), means])  # fmt: skip
    return table(
        ["v0.7.0", "Median error", "Largest", "Beds on which it is early", "Beds with no arrival",
         "Release against the finest mesh, %", "Median error with means over the cell"],
        rows,
    )  # fmt: skip


def t_sides(r: Record) -> str:
    """Runs of the mesh in which water reached the outer cells."""
    rows = [
        [group, name]
        for group, runs in r.runs.items()
        for name, v in runs.items()
        if v.get("touched_a_side")
    ]
    return table(["Group", "Run"], rows)


def t_extra(r: Record) -> str:
    names = sorted({k.split(" ", 1)[1] for k in r.runs["extra"]})
    rows = []
    for b in (*STRAIGHT, *NEW):
        base = r.mesh(b, WORKING)
        rows.append(
            [b]
            + [
                signed(off(r.runs["extra"][f"{b} {n}"]["arrival_s"]["0.02"][-1], base or math.nan))
                for n in names
            ]
            + [
                spread(
                    [off(r.runs["solver"][f"{b} 30 at {a}, means"]["arrival_s"]["0.02"][-1],
                         r.truth(b)) for a in (0, 31)]
                )
            ]
        )  # fmt: skip
    return table(
        ["Bed", *(f"Mesh 30x10, {n}" for n in names),
         "v0.7.0 at 30 m on ground as means, against the reference"],
        rows,
    )  # fmt: skip


def t_shapes(r: Record) -> str:
    """What an arrival does not show: the bench of BANK, the way up the main valley of SIDE."""
    runs: list[tuple[str, Callable[[str], dict[str, Any]]]] = [
        ("Finest mesh", lambda b: r.runs["finest"][b]),
        *((f"Mesh {z}", lambda b, z=z: r.runs["mesh"][f"{b} {z}"]) for z in MESHES[:-1]),  # type: ignore[misc]
        *((f"Square cells, {d} m", lambda b, d=d: r.runs["square"][f"{b} {d}"])  # type: ignore[misc]
          for d in (2.5, 1.25)),
        *((f"v0.7.0, 30 m, {a} degrees", lambda b, a=a: r.runs["solver"][f"{b} 30 at {a}"])  # type: ignore[misc]
          for a in (0, 31)),
    ]  # fmt: skip
    rows = []
    for name, get in runs:
        bank, side = get("BANK")["at_the_window"], get("SIDE")["at_the_window"]
        share = 100.0 * bank["on_the_bench_m3"] / get("BANK")["release_m3"]
        rows.append([name, f"{share:.1f}", f"{bank['farthest_from_the_line_m']:.0f}",
                     f"{side['farthest_up_the_main_valley_m']:.0f}"])  # fmt: skip
    return table(
        ["Run", "BANK: share of the release on the bench, %", "BANK: farthest from the line, m",
         "SIDE: how far up the main valley, m"],
        rows,
    )  # fmt: skip


def t_long(r: Record) -> str:
    rows = []
    for name, v in r.runs["long"].items():
        size = f"v0.7.0, {v['cells_m']:g} m" if "cells_m" in v else (
            f"mesh {v['along_m']:g}x{v['across_m']:g}"
        )  # fmt: skip
        rows.append(
            [v["case"], size, f"{v['cells'] / 1000:,.0f}", f"{v['steps'] / 1000:,.0f}",
             f"{v['cell_steps'] / 1e9:.2f}", f"{v['nanoseconds_a_cell_step']:,}",
             f"{v['cpu_s'] / 60:.1f}", f"{v['load'][0]:.0f}",
             "not watched" if "cells_m" in v else ("yes" if v["touched_a_side"] else "no")]
        )  # fmt: skip
        del name
    return table(
        ["Release and friction", "Run", "Cells, thousands", "Steps, thousands",
         "Wet cells times steps, 10^9", "Nanoseconds for one", "Processor minutes", "Load",
         "Reached a side"],
        rows,
    )  # fmt: skip


def verdict(r: Record) -> dict[str, tuple[bool, str]]:
    """The limits of the plan, each with what was found."""
    by = errors(r)
    beds = r.beds()
    mid, most = size_of(by[f"mesh {WORKING}"])
    mid0, _ = size_of(by["v0.7.0 30"])
    nearer = 0
    for b in beds:
        mine = size_of([off(r.mesh(b, WORKING), r.truth(b))])[0]
        theirs = size_of([off(r.solver(b, 30, a), r.truth(b)) for a in ANGLES])[0]
        nearer += mine < theirs
    cells = cost(r, f"mesh {WORKING}")[0]
    long = r.runs["long"]
    theirs_run = next(v for v in long.values() if v.get("cells_m") == 30)
    mine_run = next(
        v
        for v in long.values()
        if v["case"] == theirs_run["case"] and (v.get("along_m"), v.get("across_m")) == (30, 10)
    )
    mine_s, theirs_s = mine_run["cpu_s"], theirs_run["cpu_s"]
    checks = r.all["checks"]
    missed = [c for c in ("C1", "C2", "C3", "C4") if not checks[c]["met"]]
    decided = sum(r.decided(b) for b in NEW)
    return {
        "L1 it survives": (
            not missed,
            f"every shape ran to its end; missed: {', '.join(missed) or 'nothing'}",
        ),
        "L2 it is right": (
            mid <= 5.0 and max(abs(v) if v is not None else math.inf
                               for v in by[f"mesh {WORKING}"]) <= 10.0,
            f"median {plain(mid)}, largest {plain(most)}",
        ),
        "L3 it is nearer": (
            mid <= 0.5 * mid0 and nearer >= 0.75 * len(beds),
            f"median {plain(mid)} against {plain(mid0)}; nearer on {nearer} of {len(beds)} beds",
        ),
        "L4 it is cheaper": (
            cells <= 1.0 and mine_s < theirs_s,
            f"{cells:.1f} times the wet cells times steps; over 100 km {mine_s / 60:.0f} minutes "
            f"against {theirs_s / 60:.0f}",
        ),
        "L5 not its own judge": (decided >= 7, f"{decided} of {len(NEW)} new shapes decided"),
    }  # fmt: skip


def t_verdict(r: Record) -> str:
    return table(
        ["Limit", "Found", "Result"],
        [[k, text, "met" if met else "**missed**"] for k, (met, text) in verdict(r).items()],
    )


HELD = ("H1", "H2", "H3", "H4")
COARSE = ("60x20", "30x20", "40x15")


def held(r: Record) -> dict[str, dict[str, Any]]:
    """Errors on the held-back valleys against the finest mesh, and the cost against v0.7.0."""
    found = {}
    runs = r.runs["held back"]

    def last(name: str) -> float | None:
        value: float | None = runs[name]["arrival_s"]["0.02"][-1]
        return value

    for b in HELD:
        truth = float(last(f"{b} finest") or math.nan)
        solver = [runs[f"{b} solver 30 at {a}"] for a in ANGLES]
        base = statistics.mean(v["cell_steps"] for v in solver)
        found[b] = {
            "truth": truth,
            "squares": [off(last(f"{b} squares {d}"), truth) for d in ("2.5", "1.25")],
            "solver": [off(last(f"{b} solver 30 at {a}"), truth) for a in ANGLES],
            "mesh": {z: off(last(f"{b} {z}"), truth) for z in COARSE},
            "cost": {z: runs[f"{b} {z}"]["cell_steps"] / base for z in COARSE},
        }
    return found


def t_held(r: Record) -> str:
    return table(
        ["Bed", "Finest mesh, s", "Square cells, 2.5 and 1.25 m, %",
         *(f"Mesh {z}, %" for z in COARSE),
         "v0.7.0, 30 m, four angles, %", "Wet cells times steps of the three meshes, v0.7.0 = 1"],
        [
            [b, f"{v['truth']:.1f}", ", ".join(signed(x) for x in v["squares"]),
             *(signed(v["mesh"][z]) for z in COARSE), spread(v["solver"]),
             ", ".join(f"{v['cost'][z]:.1f}" for z in COARSE)]
            for b, v in held(r).items()
        ],
    )  # fmt: skip


def held_verdict(r: Record) -> dict[str, tuple[bool, str]]:
    """The limits of the addendum for cells of 60 x 20 m, on the held-back valleys."""
    found = held(r)
    mine = [v["mesh"]["60x20"] for v in found.values()]
    mid, most = size_of(mine)
    mid0, _ = size_of([x for v in found.values() for x in v["solver"]])
    nearer = sum(size_of([v["mesh"]["60x20"]])[0] < size_of(v["solver"])[0] for v in found.values())
    cells = statistics.geometric_mean(v["cost"]["60x20"] for v in found.values())
    within = max(math.inf if v is None else abs(v) for v in mine) <= 10.0
    return {
        "L2 it is right": (mid <= 5.0 and within, f"median {plain(mid)}, largest {plain(most)}"),
        "L3 it is nearer": (
            mid <= 0.5 * mid0 and nearer >= 3,
            f"median {plain(mid)} against {plain(mid0)}; nearer on {nearer} of 4 beds",
        ),
        "L4 it is cheaper": (cells <= 1.0, f"{cells:.2f} times the wet cells times steps"),
    }


def t_held_verdict(r: Record) -> str:
    return table(
        ["Limit", "Found", "Result"],
        [[k, text, "met" if met else "**missed**"] for k, (met, text) in held_verdict(r).items()],
    )


def t_wander(r: Record) -> str:
    rows = []
    for b in (*STRAIGHT, *NEW):
        row = [b]
        for z in ("60x20", WORKING):
            row.append(signed(off(r.mesh(b, z), r.truth(b))))
            for name in (f"{b} {z}, 5 m", f"{b} {z}"):
                value = r.runs["wander"][name]["arrival_s"]["0.02"][-1]
                row.append(signed(off(value, r.truth(b))))
        rows.append(row)
    return table(
        ["Bed", "Mesh 60x20, true line, %", "wanders by 5 m", "by 10 m", "Mesh 30x10, true line, %",
         "wanders by 5 m", "by 10 m"],
        rows,
    )  # fmt: skip


TABLES: dict[str, Callable[[Record], str]] = {
    "verdict": t_verdict, "checks": t_checks, "v": t_v, "trust": t_trust, "decided": t_decided,
    "errors": t_errors, "summary": t_summary, "equal error": t_equal_error, "extra": t_extra,
    "shapes": t_shapes, "long": t_long, "held": t_held, "held verdict": t_held_verdict,
    "wander": t_wander, "angles": t_angles, "sides": t_sides,
}  # fmt: skip


def filled(page: str, r: Record) -> str:
    """The page with every table made again. A table that the page does not show is an error."""
    for name, make in TABLES.items():
        pattern = re.compile(rf"(<!-- table {re.escape(name)} -->\n).*?(<!-- end -->)", re.DOTALL)
        text = make(r) + "\n"
        page, count = pattern.subn(lambda m, t=text: m[1] + t + m[2], page)
        if count != 1:
            raise ValueError(f"the page shows the table {name!r} {count} times")
    return page


def load() -> Record:
    return Record(*(json.loads(path.read_text()) for path in (RECORD, SECOND, THIRD)))


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--show", action="store_true", help="print the tables only")
    args = parser.parse_args()
    record = load()
    if args.show:
        for name, make in TABLES.items():
            sys.stdout.write(f"## {name}\n{make(record)}\n\n")
        return
    page = PAGE.read_text()
    new = filled(page, record)
    if args.check:
        raise SystemExit(int(new != page))
    PAGE.write_text(new)


if __name__ == "__main__":
    main()
