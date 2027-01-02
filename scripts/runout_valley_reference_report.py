"""The tables of the valley reference, from its records.

Writes `reports/runout/VALLEY_REFERENCE_TABLES.md` from `valley_reference_v<version>.json`,
`valley_reference_checks.json` and the stored `oblique_channels_v<version>.json`. It runs nothing.
**Every bed is made up; no Langtang arrival or reach is read; nothing is r.avaflow.**

    python scripts/runout_valley_reference_report.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serac.models.runout.params import SOLVER_VERSION

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "runout"
MARK = "0.02"
LAST = -1
STEADY = 0.0005
"""A change between two meshes below this share of the arrival is taken as none."""

HEAD = f"""# Valleys with sides: the tables

Written by `scripts/runout_valley_reference_report.py` from
`valley_reference_v{SOLVER_VERSION}.json` and `valley_reference_checks.json`; do not edit it by
hand. What the tables mean, and what they do not show, is in
[`VALLEY_REFERENCE.md`](VALLEY_REFERENCE.md).

> **Every bed is made up.** Nothing was run on real ground or on any bed of the Langtang corridor,
> and no Langtang arrival or reach was read or written. The solver is `serac-swe-voellmy`
> v{SOLVER_VERSION}, as it ships. "Reference" is a second program by an AI agent,
> `serac.models.runout.valley_reference`, which nothing uses. **No person has reviewed the
> programs, the records or this page.** It is **NOT r.avaflow**. The stored ensemble is from solver
> v0.2.0 and plays no part here.

Times are seconds on these made-up valleys. Per cent is against the reference named in the
heading; minus is early. "none" means that nothing came within the window of the run.
"""


def pct(found: float | None, against: float | None) -> str:
    if found is None:
        return "none"
    if against is None:
        return "no ref."
    return f"{100.0 * (found / against - 1.0):+.1f}"


def span(values: list[str]) -> str:
    numbers = [float(v) for v in values if v not in ("none", "no ref.")]
    missing = sum(v == "none" for v in values)
    if not numbers:
        return "none"
    low, high = min(numbers), max(numbers)
    text = f"{low:+.1f}" if low == high else f"{low:+.1f} to {high:+.1f}"
    return text + (f" ({missing} none)" if missing else "")


def order_of(coarse: float, middle: float, fine: float) -> tuple[float | None, float]:
    """The order from three meshes, and the arrival on an endless mesh over the finest, less 1."""
    first, second = middle - coarse, fine - middle
    if abs(second) <= STEADY * fine:
        return None, second / fine
    if first * second <= 0.0 or abs(second) >= abs(first):
        return None, math.nan
    p = math.log2(first / second)
    return p, second / (2.0**p - 1.0) / fine


class Record:
    def __init__(self) -> None:
        self.data = json.loads(
            (REPORTS / f"valley_reference_v{SOLVER_VERSION}.json").read_text(encoding="utf-8")
        )
        self.valleys: dict[str, str] = self.data["setup"]["valleys"]
        self.stations: list[float] = self.data["setup"]["stations_m"]
        self.reference: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for run in self.data["reference_runs"]:
            self.reference.setdefault((run["valley"], run["form"]), []).append(run)
        for runs in self.reference.values():
            runs.sort(key=lambda run: -run["across_m"])
        self.solver = {
            (run["valley"], run["angle_deg"], run["cells_m"]): run
            for run in self.data["solver_runs"]
        }
        self.square = {
            (run["valley"], run["across_m"]): run for run in self.data["reference_on_square_cells"]
        }
        self.mixing = {
            (
                run["valley"],
                run["across_m"],
                run["along_m"] == run["across_m"],
                run["velocities_constant_in_a_cell"],
            ): run
            for run in self.data["second_program_with_plain_hll"]
        }
        self.true_volume: dict[str, float] = self.data["setup"]["release_volume_m3"]
        self.cells = sorted({key[2] for key in self.solver}, reverse=True)
        self.angles = sorted({key[1] for key in self.solver})

    def finest(self, valley: str, form: str, mark: str = MARK) -> list[float | None]:
        return list(self.reference[valley, form][-1]["arrival_s"][mark])

    def middle(self, valley: str, form: str) -> dict[str, Any]:
        return self.reference[valley, form][1]


def own_meshes(r: Record) -> tuple[list[str], dict[tuple[str, str], bool]]:
    lines = [
        "## 1. The reference on its own three meshes",
        "",
        "Arrival (depth 0.02 m) at the four stations on the coarse, middle and fine mesh. "
        '"Moves" is the change from the middle to the fine mesh, the largest of the four '
        'stations. "Order" is what the three meshes give at the last station; "left" is how '
        "far the arrival on an endless mesh would then be from the fine one. A dash for the order "
        'means that the change was below 0.05 % (then "left" is that change) or that the three '
        'did not close in on a value (then "left" is "no order"). "All three within" is the '
        "largest distance between any two of the three meshes at the three stations from 2,700 m "
        "on. The last column is condition 2 of the plan's section 5 by its letter: moves below "
        "1 %, and an order that leaves less than 2 %, at every station.",
        "",
        "| Valley | Form | Cells across, m | Coarse | Middle | Fine | Moves, % | Order | Left, % "
        "| All three within, % | Mass error | Clipped, m3 | Touched a side | Condition 2 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    verdicts: dict[tuple[str, str], bool] = {}
    for (valley, form), runs in sorted(r.reference.items()):
        if len(runs) < 3:
            continue
        rows = [run["arrival_s"][MARK] for run in runs]
        moves, lefts, orders = [], [], []
        for n in range(len(r.stations)):
            c, m, f = (row[n] for row in rows)
            moves.append(abs(f / m - 1.0))
            p, left = order_of(c, m, f)
            orders.append(p)
            lefts.append(left)
        met = max(moves) < 0.01 and all(not math.isnan(v) and abs(v) < 0.02 for v in lefts)
        verdicts[valley, form] = met
        left_text = "no order" if math.isnan(lefts[LAST]) else f"{100.0 * lefts[LAST]:+.2f}"
        within = max(
            (max(row[n] for row in rows) - min(row[n] for row in rows)) / rows[-1][n]
            for n in range(1, len(r.stations))
        )
        lines.append(
            f"| {valley} | {form} | {', '.join(f'{run["across_m"]:g}' for run in runs)} | "
            + " | ".join(", ".join(f"{v:.1f}" for v in row) for row in rows)
            + f" | {100.0 * max(moves):.2f} | "
            + ("-" if orders[LAST] is None else f"{orders[LAST]:.1f}")
            + f" | {left_text} | {100.0 * within:.2f} | "
            f"{max(abs(run['mass_error']) for run in runs):.0e} | "
            f"{max(run['clipped_m3'] for run in runs):g} | "
            f"{'yes' if any(run['touched_a_side'] for run in runs) else 'no'} | "
            f"{'met' if met else '**not met**'} |"
        )
    return lines, verdicts


BY_AREA = "surface, side friction"


def factor(r: Record) -> list[str]:
    lines = [
        "## 2. The factor on gravity, and the friction on a side, both by the reference",
        "",
        "`ground` is what the solver means to solve. `surface` has the drive that the derivation "
        "of ADR-0042 holds right and the friction of v0.7.0, which is weaker on a side. `surface, "
        "side friction` has the same drive and the friction by the area of ground that the same "
        "derivation asks for, which is stronger on a side; it was added after the first runs, on "
        "the coarse and the middle mesh only, and is a control and not a reference. Which "
        "friction holds is open (gap 273). Per cent of the `ground` arrival on the same mesh, at "
        "the four stations; minus is earlier than `ground`.",
        "",
        "| Valley | What | `ground`, s at the last station, fine mesh | `surface`, fine mesh, % "
        "| `valley`, middle mesh, % | `surface, side friction`, middle mesh, % |",
        "|---|---|---|---|---|---|",
    ]

    def against(run: dict[str, Any] | None, base: list[float | None]) -> str:
        if run is None:
            return "not run"
        return ", ".join(pct(a, b) for a, b in zip(run["arrival_s"][MARK], base, strict=True))

    for valley, what in r.valleys.items():
        if (valley, "surface") not in r.reference or (valley, "ground") not in r.reference:
            continue
        ground = r.finest(valley, "ground")
        middle = r.middle(valley, "ground")["arrival_s"][MARK]
        control = r.reference.get((valley, "valley"), [None])[0]
        by_area = r.reference.get((valley, BY_AREA), [None])[-1]
        lines.append(
            f"| {valley} | {what} | {ground[LAST]:.1f} | "
            f"{against(r.reference[valley, 'surface'][-1], ground)} | "
            f"{against(control, middle)} | {against(by_area, middle)} |"
        )
    return lines


def cells(r: Record) -> list[str]:
    lines = [
        "## 3. The cells: the solver along the grid against `ground`",
        "",
        "Both solve the same equations here, so this is the solver's own numerical error. Per "
        'cent of the reference (`ground`, fine mesh) at the four stations. The rows "second '
        "program, square cells\" are the reference's own scheme on square cells as coarse as the "
        "solver's, with the valley line on cell edges as the solver has it at this angle: what a "
        "plain scheme loses on such cells.",
        "",
        "| Valley | Program | " + " | ".join(f"{dx:g} m" for dx in r.cells) + " |",
        "|---|---|" + "---|" * len(r.cells),
    ]
    for valley in r.valleys:
        if (valley, "ground") not in r.reference:
            continue
        ref = r.finest(valley, "ground")
        row = []
        for dx in r.cells:
            run = r.solver.get((valley, 0.0, dx))
            row.append(
                "not run"
                if run is None
                else ", ".join(pct(a, b) for a, b in zip(run["arrival_s"][MARK], ref, strict=True))
            )
        lines.append(f"| {valley} | solver v{SOLVER_VERSION} | " + " | ".join(row) + " |")
        row = []
        for dx in r.cells:
            run = r.square.get((valley, dx))
            row.append(
                ""
                if run is None
                else ", ".join(pct(a, b) for a, b in zip(run["arrival_s"][MARK], ref, strict=True))
            )
        lines.append(f"| {valley} | second program, square cells | " + " | ".join(row) + " |")
        for flat, name in (
            (False, "the same with plain HLL"),
            (True, "the same with plain HLL and velocities constant in a cell"),
        ):
            row = []
            for dx in r.cells:
                run = r.mixing.get((valley, dx, True, flat))
                row.append(
                    ""
                    if run is None
                    else ", ".join(
                        pct(a, b) for a, b in zip(run["arrival_s"][MARK], ref, strict=True)
                    )
                )
            if any(row):
                lines.append(f"| {valley} | {name} | " + " | ".join(row) + " |")
        row = []
        for dx in r.cells:
            run = r.solver.get((valley, 0.0, dx))
            row.append(
                ""
                if run is None
                else f"{100.0 * run['release_volume_m3'] / r.true_volume[valley]:.0f} %"
            )
        lines.append(
            f"| {valley} | volume of the release on the solver's cells, of the true | "
            + " | ".join(row)
            + " |"
        )
    finest_cells = r.cells[-3:]
    lines += [
        "",
        "**Where the solver's own three finest runs along the grid point.** Arrival at the last "
        f"station at {', '.join(f'{dx:g}' for dx in finest_cells)} m, the order that the three "
        "give, and the arrival on endlessly fine cells that this order points to, against the "
        "reference (`ground`, fine mesh). If the solver and the second program solve the same "
        "equations, the last column is near zero.",
        "",
        "| Valley | " + " | ".join(f"{dx:g} m, s" for dx in finest_cells) + " | Order "
        "| Endless cells, s | Reference, s | Endless cells against the reference, % |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for valley in r.valleys:
        runs = [r.solver.get((valley, 0.0, dx)) for dx in finest_cells]
        if (valley, "ground") not in r.reference or any(run is None for run in runs):
            continue
        ref = r.finest(valley, "ground")[LAST]
        times = [run["arrival_s"][MARK][LAST] for run in runs if run is not None]
        if ref is None or any(t is None for t in times):
            continue
        p, left = order_of(times[0], times[1], times[2])
        if p is None or math.isnan(left):
            end = "| no order | | " + f"{ref:.1f} | |"
        else:
            limit = times[2] * (1.0 + left)
            end = f"| {p:.1f} | {limit:.1f} | {ref:.1f} | {pct(limit, ref)} |"
        lines.append(f"| {valley} | " + " | ".join(f"{t:.1f}" for t in times) + " " + end)
    lines += [
        "",
        "**The second program on its own meshes, with the momentum treated as the solver treats "
        "it.** Arrival at the last station against the reference (`ground`, fine mesh), per cent: "
        "as it is; with plain HLL, which lets columns drag each other where no water crosses; "
        "and with the velocities constant in a cell as well, which is how `solver.py` takes "
        "them. A diagnostic, added after the first runs; none of these runs is called a "
        "reference. If the last column closes in on zero as the cells shrink, a scheme of the "
        "solver's kind reaches the reference's answer from the late side.",
        "",
        "| Valley | Cells across, m | As it is | Plain HLL | Plain HLL, velocities constant |",
        "|---|---|---|---|---|",
    ]
    for valley in r.valleys:
        if (valley, "ground") not in r.reference:
            continue
        ref = r.finest(valley, "ground")[LAST]
        for run in r.reference[valley, "ground"]:
            across = run["across_m"]
            plain = r.mixing.get((valley, across, False, False))
            flat = r.mixing.get((valley, across, False, True))
            if plain is None and flat is None:
                continue
            lines.append(
                f"| {valley} | {across:g} | {pct(run['arrival_s'][MARK][LAST], ref)} | "
                + ("" if plain is None else pct(plain["arrival_s"][MARK][LAST], ref))
                + " | "
                + ("" if flat is None else pct(flat["arrival_s"][MARK][LAST], ref))
                + " |"
            )
    return lines


def angle(r: Record) -> list[str]:
    lines = [
        "## 4. The angle: the solver across the grid against itself along the grid",
        "",
        "Same cells, same solver; per cent of its own arrival along the grid, the smallest and "
        'largest of the four stations. "none" counts stations that the flow did not reach '
        "within the window though it did along the grid.",
        "",
        "| Valley | Cells | " + " | ".join(f"{a:g} degrees" for a in r.angles if a) + " |",
        "|---|---|" + "---|" * (len(r.angles) - 1),
    ]
    for valley in r.valleys:
        for dx in r.cells:
            base = r.solver.get((valley, 0.0, dx))
            if base is None or all((valley, a, dx) not in r.solver for a in r.angles if a):
                continue
            row = []
            for a in r.angles:
                if not a:
                    continue
                run = r.solver.get((valley, a, dx))
                row.append(
                    "not run"
                    if run is None
                    else span(
                        [
                            pct(x, y)
                            for x, y in zip(
                                run["arrival_s"][MARK], base["arrival_s"][MARK], strict=True
                            )
                            if y is not None
                        ]
                    )
                )
            lines.append(f"| {valley} | {dx:g} m | " + " | ".join(row) + " |")
    return lines


def total(r: Record, form: str, mark: str, title: str, text: str) -> list[str]:
    lines = [
        title,
        "",
        text,
        "",
        "| Valley | Cells | " + " | ".join(f"{a:g} degrees" for a in r.angles) + " |",
        "|---|---|" + "---|" * len(r.angles),
    ]
    for valley in r.valleys:
        if (valley, form) not in r.reference:
            continue
        ref = r.finest(valley, form, mark)
        for dx in r.cells:
            row = []
            for a in r.angles:
                run = r.solver.get((valley, a, dx))
                row.append(
                    ""
                    if run is None
                    else span([pct(x, y) for x, y in zip(run["arrival_s"][mark], ref, strict=True)])
                )
            lines.append(f"| {valley} | {dx:g} m | " + " | ".join(row) + " |")
    return lines


def sections(r: Record) -> list[str]:
    lines = [
        "## 8. The largest section of flow and its speed",
        "",
        "The largest volume in a band of 120 m along the line, over 120 m, at the second and the "
        "last station, and the mean speed in the band at that time: the solver over the reference "
        "(`ground`, middle mesh), as a ratio. A depth in a cell of 60 m is not a depth in a V, so "
        'sections are compared. "-" where the flow did not come, or where the largest value '
        "was still rising when the window ended. The last column is the reference's own largest "
        "depth in a cell at the last station, in metres.",
        "",
        "| Valley | Cells | Angle | Section, 2,700 m | Speed, 2,700 m | Section, 4,500 m "
        "| Speed, 4,500 m | Reference depth, m |",
        "|---|---|---|---|---|---|---|---|",
    ]

    def ratio(run: dict[str, Any], ref: dict[str, Any], n: int, what: str) -> str:
        a, b = run["peaks"][n], ref["peaks"][n]
        if a["at_the_end_of_the_window"] or b["at_the_end_of_the_window"] or not b[what]:
            return "-"
        if run["arrival_s"][MARK][n] is None:
            return "-"
        return f"{a[what] / b[what]:.2f}"

    for valley in r.valleys:
        if (valley, "ground") not in r.reference:
            continue
        ref = r.middle(valley, "ground")
        for dx in r.cells:
            for a in r.angles:
                run = r.solver.get((valley, a, dx))
                if run is None or not run["peaks"]:
                    continue
                lines.append(
                    f"| {valley} | {dx:g} m | {a:g} | {ratio(run, ref, 1, 'section_m2')} | "
                    f"{ratio(run, ref, 1, 'speed_m_s')} | {ratio(run, ref, 3, 'section_m2')} | "
                    f"{ratio(run, ref, 3, 'speed_m_s')} | {ref['largest_cell_depth_m'][3]:.1f} |"
                )
    return lines


def stored(r: Record) -> list[str]:
    path = REPORTS / f"oblique_channels_v{SOLVER_VERSION}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["valleys_arrival_effect"]
    lines = [
        "## 9. The stored rows of `SOLVER_ERRORS.md` for these two valleys, read again",
        "",
        "The stored record holds each arrival as a ratio to the solver along the grid at 10 m "
        "cells. That run was made again here by the stored script's own function, for its "
        "seconds; nothing stored was changed. Each stored arrival is then set against the "
        "reference at the same place, 4,500 m. The stored arrival is the earliest cell within one "
        "cell of the station, so it is early by up to a cell's length of travel (about 2 % at "
        "60 m cells), which the new columns inherit.",
        "",
        "| Valley | Cells | Angle | Stored: against the solver at 10 m, % | Against `ground`, % "
        "| Against `surface`, % |",
        "|---|---|---|---|---|---|",
    ]
    for base in r.data["stored_references"]:
        valley, seconds = base["valley"], base["solver_along_the_grid_at_10_m_s"]
        if (valley, "ground") not in r.reference:
            continue
        ground, surface = r.finest(valley, "ground")[LAST], r.finest(valley, "surface")[LAST]
        lines.append(
            f"| {valley} | 10 m | 0 | the stored reference itself: {seconds:.1f} s | "
            f"{pct(seconds, ground)} | {pct(seconds, surface)} |"
        )
        for row in rows:
            if row["valley"] != base["stored_name"]:
                continue
            found = None if row["effect"] is None else seconds * (1.0 + row["effect"])
            lines.append(
                f"| {valley} | {row['cells_m']:g} m | {row['angle_deg']:g} | "
                + ("none" if row["effect"] is None else f"{100.0 * row['effect']:+.1f}")
                + f" | {pct(found, ground)} | {pct(found, surface)} |"
            )
    return lines


def checks() -> list[str]:
    record = json.loads((REPORTS / "valley_reference_checks.json").read_text(encoding="utf-8"))
    lines = [
        "## 10. The second program against cases with known answers",
        "",
        "From `valley_reference_checks.json`. The pass marks are those of the plan's section 4.",
        "",
        "| | Case | Pass mark | Met |",
        "|---|---|---|---|",
    ]
    for name, check in record["checks"].items():
        met = check.get("met")
        lines.append(
            f"| {name} | {check['case']} | {check['pass_mark']} | "
            f"{'no mark' if met is None else 'yes' if met else '**no**'} |"
        )
    strip = record["checks"].get("T13, added after the plan")
    if strip:
        lines += ["", "T13, seconds to the station: "]
        lines += [
            f"- {name}: {value:.1f}"
            for name, value in strip["found"].items()
            if isinstance(value, float) and "m" in name and "," in name
        ]
    return lines


def render() -> str:
    r = Record()
    first, verdicts = own_meshes(r)
    held = sorted(f"{valley} `{form}`" for (valley, form), met in verdicts.items() if met)
    fell = sorted(f"{valley} `{form}`" for (valley, form), met in verdicts.items() if not met)
    parts = [
        HEAD.rstrip().split("\n"),
        [
            *first,
            "",
            f"Condition 2 met: {', '.join(held) or 'none'}. Not met: {', '.join(fell) or 'none'}.",
        ],
        factor(r),
        cells(r),
        angle(r),
        total(
            r,
            "ground",
            MARK,
            "## 5. Cells and angle together: the solver against `ground`",
            "The solver's whole numerical error against its own equations: per cent of the "
            "reference (`ground`, fine mesh), the smallest and largest of the four stations.",
        ),
        total(
            r,
            "surface",
            MARK,
            "## 6. With the factor as well: the solver against `surface`",
            "Cells, angle and factor together: per cent of the reference with the drive that the "
            "derivation holds right and the friction of v0.7.0. Section 2 shows that the friction "
            "of the same derivation moves this reference to the other side of `ground`, so this "
            "table is the largest that the solver's lateness can be on these valleys, not its "
            "lateness.",
        ),
        total(
            r,
            "ground",
            "0.5",
            "## 7. Against `ground` again, by a depth of 0.5 m",
            "The arrival of half a metre of depth in a cell, against the reference's, both with "
            "the ground's cosine. In a cell of 60 m half a metre is far more water than in a cell "
            "of the reference, so this measure is hard on coarse cells; it is here to show that "
            "the lateness is not a thin film ahead of the reference's front.",
        ),
        sections(r),
        stored(r),
        checks(),
    ]
    return "\n\n".join("\n".join(part) for part in parts) + "\n"


def main() -> None:
    path = REPORTS / "VALLEY_REFERENCE_TABLES.md"
    path.write_text(render(), encoding="utf-8")
    sys.stdout.write(f"wrote {path.relative_to(ROOT)}\n")


if __name__ == "__main__":
    main()
